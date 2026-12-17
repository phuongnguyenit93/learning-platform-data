# Spring Cloud Release Train Compatibility with Spring Boot

A project may build cleanly with `spring-cloud-starter-openfeign` yet fail to start because it pairs **Spring Boot 4.2** with a **Spring Cloud release train that only supports Boot 4.0/4.1**, or combines Spring Boot 3.5 with an OpenFeign version built for Spring Framework 7. Errors such as `NoSuchMethodError`, `ClassNotFoundException`, `BeanCreationException`, or a *Spring Cloud Compatibility Verifier* warning usually reflect an **incompatible dependency set**, not a wrong Feign client URL.

In the **Spring Cloud OpenFeign** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, we design reliable integration HTTP clients covering URIs, headers, requests/responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing. This lesson focuses on choosing **Spring Boot ↔ Spring Cloud release train ↔ Spring Cloud OpenFeign**, managing versions with a BOM, diagnosing dependency conflicts, and upgrading without unintended changes to HTTP client behavior.

> **Principle:** Choose the Spring Boot version first, verify which Spring Cloud release train **officially declares support** for that Boot version, and let the **Spring Cloud BOM** select the OpenFeign starter version. Do not pair versions just because they have high numbers or share a release year.

Details on specific releases are aligned up to **December 11, 2026** per Spring announcements. For any new upgrade, always verify the [Spring Cloud project](https://spring.io/projects/spring-cloud/), [release notes](https://github.com/spring-cloud/spring-cloud-release/releases), and [supported versions list](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions), as support status and service releases can change.

## 1. Three Version Layers: Boot, Cloud Release Train, and OpenFeign

| Layer | Examples | Role | Version Management |
| --- | --- | --- | --- |
| **Spring Boot** | `4.2.0`, `4.1.3`, `3.5.x` | Spring Framework baseline, auto-configuration, starters, and transitive libraries | Boot parent/plugin or Boot BOM |
| **Spring Cloud release train** | `2026.0.0` (Paddington), `2025.1.5` (Oakwood) | Coordinated set of Spring Cloud versions tested and released together | Import `spring-cloud-dependencies` BOM |
| **Spring Cloud OpenFeign** | `5.1.x`, `5.0.x`, `4.3.x` | Feign integration, Spring MVC annotations, encoder/decoder, client config, load balancer | Use `spring-cloud-starter-openfeign` **without specifying a version** |
| **Feign core and transport** | `feign-core`, `feign-hc5`, `feign-okhttp` | HTTP proxy, encoder/decoder, connection transport | Prefer versions managed by the dependency set |

A **release train** is not a single library. It groups versions of Spring Cloud Commons, LoadBalancer, CircuitBreaker, Config, OpenFeign, and related projects. Even an application that only uses OpenFeign must respect compatibility across **the Cloud artifacts loaded onto the classpath**, Spring Boot, and Spring Framework.

Codenames like *Oakwood* or *Paddington* distinguish trains; in actual dependency declarations, BOM version numbers are used. **Do not assume** Boot 4.2 is compatible with Cloud 2025.1 simply because both names belong to the 2025–2026 era.

### How Does a BOM Differ from a Starter?

- **Boot BOM** manages core Spring Boot dependencies and common libraries.
- **Cloud BOM** manages Spring Cloud artifacts belonging to a release train, including OpenFeign and collaborating components.
- **OpenFeign starter** is a functional dependency; it is **not a BOM** and does not manage versions for the entire Spring Cloud train.

Importing a BOM alone does not enable Feign. Conversely, adding a starter with a manually specified version without aligning the Cloud BOM can load Cloud artifacts from mismatched generations.

## 2. Published Compatibility Matrix

Summary table from [Spring Cloud](https://spring.io/projects/spring-cloud), [Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions), and the GA announcements on November 20, 2026:

| Spring Boot | Spring Cloud train | Spring Cloud OpenFeign line | Notes |
| --- | --- | --- | --- |
| **4.2.x** | **2026.0.x — Paddington** | **5.1.x** | `2026.0.0` GA based on Boot `4.2.0` |
| **4.1.x** | **2025.1.x — Oakwood** | **5.0.x** | Boot 4.1 support added in Cloud `2025.1.2`; `2025.1.5` continues support |
| **4.0.x** | **2025.1.x — Oakwood** | **5.0.x** | Pick a Cloud patch matching the actual Boot patch |
| 3.5.x | 2025.0.x — Northfields | 4.3.x | Older line; check support/EOL status |
| 3.4.x | 2024.0.x — Moorgate | 4.2.x | Older line; do not pair with Boot 4 |
| 3.2.x/3.3.x | 2023.0.x — Leyton | 4.1.x | Boot 3.3 supported from Cloud `2023.0.2` |
| 3.0.x/3.1.x | 2022.0.x — Kilburn | 4.0.x | Boot 3.1 supported from Cloud `2022.0.3` |
| 2.6.x/2.7.x | 2021.0.x — Jubilee | 3.1.x | Historical line |

**Two separate conditions:** *having once been compatible* does not mean *still receiving OSS security support*. Older release trains may be EOL; the Spring Cloud page marks unsupported trains. Before production deployment, check both the **technical matrix and support schedule**. An extended/commercial support contract, if present, does not automatically turn an unpublished version pair into a tested combination.

### Late-2026 Release Milestones

- **11/19/2026:** Spring Boot `4.2.0` released.
- **11/20/2026:** Spring Cloud `2026.0.0` (*Paddington*) GA, based on Boot `4.2.0`.
- **11/20/2026:** Spring Cloud `2025.1.5` (*Oakwood*) GA, compatible with Boot `4.0.x` and `4.1.x`.

Examples of two grounded combinations:
**Boot 4.2.0 + Cloud 2026.0.0 + OpenFeign 5.1.x**; or
**Boot 4.1.3 + Cloud 2025.1.5 + OpenFeign 5.0.x**.
In each case, let the Cloud BOM resolve the exact OpenFeign version; **do not hardcode it on the starter dependency**.

Sources: [Paddington 2026.0.0 announcement](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/), [Oakwood 2025.1.5 announcement](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/).

### Why Must Cloud Patch Versions Also Be Checked?

The same train can add support for a newer Boot minor in a subsequent service release:

- Cloud `2023.0.x` supports Boot `3.3.x` starting from `2023.0.2`.
- Cloud `2025.1.x` supports Boot `4.1.x` starting from `2025.1.2`.
- Changes in Boot `4.0.1` and later 4.0 releases required Cloud `2025.1.1` to add compatibility fixes. Do not assume `2025.1.0` automatically works with every Boot 4.0 patch.

Thus, "right major/minor" is not enough: **too old a Cloud service release** can still fail. When troubleshooting, identify the exact Boot patch, Cloud patch, and actual JAR versions on the classpath.

## 3. A Repeatable Version-Selection Process

```mermaid
flowchart TD
    A["Determine actual Spring Boot version"] --> B["Check official Spring Cloud matrix"]
    B --> C{"Does Cloud train support Boot line?"}
    C -->|No| D["Change Boot or Cloud train"]
    C -->|Yes| E["Select Cloud service release matching Boot patch"]
    E --> F["Check support/EOL and security status"]
    F --> G["Import Cloud BOM and add starter"]
    G --> H["Inspect resolved dependency tree"]
    H --> I["Run context startup and contract tests"]
    I --> J["Test timeout/retry/transport and lock version combo"]
```

1. **Pin the Spring Boot version** in the Maven parent, Boot BOM, or Gradle plugin and verify the resolved version.
2. **Consult official Spring Cloud documentation**, selecting the train matching the Boot minor, not blindly picking the newest train.
3. **Select a service release** that supports the exact Boot patch and remains within its maintenance window.
4. **Import the Cloud BOM** so starter, Cloud Commons, OpenFeign, and LoadBalancer versions are managed together.
5. **Inspect the dependency graph** for overrides in `spring-cloud-*`, `spring-web`, Jackson, Feign, and HTTP transport.
6. **Verify application context startup and a real HTTP call**; a green build does not prove runtime compatibility.
7. **Lock versions** in CI, monitor release notes, and re-run integration tests before upgrading Boot or Cloud.

When bootstrapping a new project, [Spring Initializr](https://start.spring.io/) is usually a good starting point for selecting matching Boot/Cloud BOMs. Even so, after adding third-party starters and overrides, verify the actual resolved versions rather than trusting only the initial generated file.


## 4. Maven: Declaring Boot, Cloud BOM, and OpenFeign Starter

An illustrative Maven configuration for **Spring Boot 4.2.0 + Spring Cloud 2026.0.0**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example.integration</groupId>
    <artifactId>inventory-gateway</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2026.0.0</spring-cloud.version>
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
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-openfeign</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Keep four points accurate:

1. **Spring Boot parent** defines the Boot baseline, including plugin versions and dependency management.
2. **Spring Cloud BOM** is declared in `dependencyManagement` with `type=pom` and `scope=import`.
3. **OpenFeign starter** is a normal dependency **without a `<version>`** so the BOM governs it.
4. Choose **one verified Boot/Cloud combination**, rather than changing Boot while mechanically keeping the old Cloud BOM.

For **Boot 4.1.3 + Cloud 2025.1.5** using the same structure: change `<parent><version>` to `4.1.3` and `<spring-cloud.version>` to `2025.1.5`. Do not change only the Cloud version while Boot stays on 4.2.

### Error-Prone Configuration Pattern

```xml
<!-- Anti-pattern example, DO NOT follow -->
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
    <version>5.1.0</version>
</dependency>
```

If Boot and other Spring Cloud libraries belong to the 2025.1 train, forcing only the starter to `5.1.0` can pull APIs from the 2026.0 generation or skew core libraries away from the BOM. Similarly, pinning arbitrary versions on `spring-cloud-commons`, `spring-cloud-loadbalancer`, and `spring-cloud-openfeign-core` can create an untested mixed-generation classpath.

A BOM is **not** an executable library; importing a BOM without declaring the starter does not enable OpenFeign. Conversely, adding the starter with an arbitrary version does not ensure a compatible dependency graph.

## 5. Gradle: Using the Spring Cloud BOM Consistently

With Gradle Groovy DSL and the dependency management plugin, the corresponding configuration for Boot 4.2 + Cloud 2026.0 is:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example.integration'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

ext {
    springCloudVersion = '2026.0.0'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

In this example, the Spring Cloud BOM manages Cloud module versions, so `implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'` requires no version suffix. The snippet uses `io.spring.dependency-management`, which is not mandatory for every project; Gradle also offers native `platform(...)` and `enforcedPlatform(...)`, but **choose one explicit dependency management strategy** and inspect the actual resolution results if combining multiple BOMs.

With Kotlin DSL, you can use the plugin and `dependencyManagement { imports { mavenBom(...) } }` analogously, or use Gradle native platform BOMs per project conventions. Do not mix overrides without documenting precedence; resolution order and strategy can cause an artifact to resolve to an unexpected version.

### Multi-Module Builds

In multi-module projects:

- A module defining Feign interfaces may need the OpenFeign starter/API dependency; the runnable application module must carry the required auto-configurations.
- Modules should **share a single version catalog/BOM strategy**—never declare Boot 4.2/Cloud 2026.0 in module A while module B uses Boot 4.1/Cloud 2025.1 and then combine both at runtime.
- Never place two different versions of `spring-cloud-commons` or `spring-web` onto the classpath in a "whichever JAR loads first wins" manner.
- Inspect the **`runtimeClasspath`** of the final application module, not only the compile classpath of the module containing the Feign interfaces.

A green compile in a library module does not mean the application runtime loads the same JAR set. Inspect the final dependency graph and run tests in the module that actually boots Spring Boot.

## 6. Enabling Spring Cloud OpenFeign and Smoke-Testing Startup

After adding the matching starter, the application can declare Feign interfaces via annotations. Illustrative example:

```java
package com.example.integration;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients
public class InventoryGatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryGatewayApplication.class, args);
    }
}
```

And the Feign interface:

```java
package com.example.integration;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "inventory",
        url = "${clients.inventory.base-url}")
public interface InventoryClient {

    @GetMapping("/v1/stock/{sku}")
    StockDto getStock(@PathVariable("sku") String sku);
}

record StockDto(String sku, int available) {}
```

Upstream URL configuration:

```yaml
clients:
  inventory:
    base-url: https://inventory.example

spring:
  cloud:
    openfeign:
      client:
        config:
          inventory:
            connectTimeout: 2000
            readTimeout: 3000
```

Here `inventory.example` is only an illustrative endpoint, not a live service for running demos. When testing, substitute a local/test server URL via environment or dynamic properties without editing source code.

**Startup verification steps:**

1. Does the application context create the `InventoryClient` bean?
2. Does `@EnableFeignClients` scan the right packages/interfaces? If interfaces are outside the default package, configure `basePackages` or `clients` with the proper scope.
3. Does `clients.inventory.base-url` resolve to a URL with the expected scheme/host/port?
4. Does the client pick up the expected Jackson/encoder/decoder, request interceptors, and transport?
5. Are `FeignClientFactoryBean`, `FeignClientsConfiguration`, and `LoadBalancer` (if used) initialized cleanly?
6. Can a GET request be sent to a mock HTTP endpoint and deserialize the response into `StockDto`?

Creating the Feign bean successfully **does not prove** that DNS/TCP, TLS, authentication, timeouts, retries, connection pooling, and JSON mapping are all correct. Add integration tests that actually send HTTP requests to a test server.

### Do Not Confuse `@FeignClient(name=...)` with an Automatically Assigned URL

If `url` is omitted, the client typically expects resolution via service discovery or Spring Cloud LoadBalancer based on `name`. When `url` is specified explicitly, requests go to that URL and do not use service-name load balancing in the same way. When migrating release trains, re-verify how URLs or service discovery are configured; a "No instances available" error may indicate a missing registry/LoadBalancer or wrong `name` configuration, **not necessarily** a Boot/Cloud mismatch.

## 7. Spring Cloud Compatibility Verifier: Understanding and Handling

Spring Cloud Commons includes a **Compatibility Verifier** to check the Spring Boot version against the Spring Cloud release train requirements. When enabled in the active version set, an invalid Boot/Cloud combination can **prevent the application from starting**, printing a message indicating the current Boot version and supported lines.

Illustrative example message:

```text
APPLICATION FAILED TO START

Your project setup is incompatible with our requirements.
Spring Boot [4.2.x] is not compatible with this
Spring Cloud release train.

Action:
Choose a Spring Cloud release train supporting Boot 4.2.x,
or align Spring Boot with the selected Cloud train.
```

The message above is only a conceptual sketch, not guaranteed verbatim output across all versions. Depending on the Spring Cloud generation, `spring.cloud.compatibility-verifier.enabled` may have different defaults; check the configuration metadata and startup behavior of the **exact release** in use rather than assuming identical verifier rules across all versions.

Properties documented by Spring Cloud Commons:

```yaml
spring:
  cloud:
    compatibility-verifier:
      enabled: true
      # compatible-boot-versions: 4.2.x
```

- `enabled`: enables/disables compatibility verification if supported by the version.
- `compatible-boot-versions`: list of version patterns accepted by the verifier per configuration.
- **Do not use overrides to "fix" a genuinely incompatible classpath.**

For example, setting `enabled: false` may silence the verifier, **but it cannot fix ABI errors** such as `NoSuchMethodError`, `ClassNotFoundException`, Spring Framework/Jackson differences, or auto-configuration breakages. Likewise, forcing `compatible-boot-versions: 4.2.x` while running Cloud train 2025.1 does not make that combination supported.

**Standard resolution:** read the diagnostic, inspect the BOM/resolved dependencies, choose a valid Boot/Cloud pair from the official table, then restart and run tests. Only modify verifier properties for specific, well-understood cases backed by independent compatibility evidence—never as a product upgrade strategy.


## 8. Inspecting **Resolved** Versions, Not Just Declared Versions

A project may have a clean-looking `pom.xml` while its runtime classpath is still wrong because another dependency pulls in an incompatible artifact, a BOM is overridden, or a plugin/configuration selects a different version. Inspect the resolved dependency graph **on the module that actually runs the application**.

### Maven

```powershell
# Inspect Cloud artifacts and resolved versions.
mvn dependency:tree "-Dincludes=org.springframework.cloud"

# OpenFeign core and transports.
mvn dependency:tree "-Dincludes=io.github.openfeign"

# Spring Boot and Framework.
mvn dependency:tree "-Dincludes=org.springframework"

# View effective POM after inheritance/dependencyManagement.
mvn help:effective-pom

# Execute project tests.
mvn test
```

For multi-module applications, run against the right module or use appropriate `-pl`/`-am` flags. `effective-pom` shows the result of inheritance/dependency management; `dependency:tree` shows the selected modules. When CI uses a different Maven profile than local dev, inspect the dependency graph for that profile too.

### Gradle

On Windows, use the Gradle Wrapper:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency spring-cloud-openfeign-core --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency spring-cloud-commons --configuration runtimeClasspath

.\gradlew.bat test
```

On Linux/macOS, use `./gradlew`. `dependencyInsight` explains why a version was chosen based on version constraints, platforms, rules, or conflict resolution. Inspect the application's `runtimeClasspath`, not just the compile classpath of the module defining the Feign interfaces.

| Group | Artifacts to Watch | Why It Matters |
| --- | --- | --- |
| Spring Boot | `spring-boot`, `spring-boot-autoconfigure` | Runtime baseline and auto-configuration |
| Spring Framework | `spring-core`, `spring-context`, `spring-web` | API/ABI that Cloud/OpenFeign interact with |
| Spring Cloud | `spring-cloud-commons`, `spring-cloud-context`, `spring-cloud-loadbalancer` | Must belong to the same Cloud generation |
| OpenFeign integration | `spring-cloud-openfeign-core`, `spring-cloud-starter-openfeign` | Starter and bean/config integration |
| Feign core | `feign-core`, `feign-hc5`, `feign-okhttp` | Proxy, encoder/decoder, and HTTP transport |
| Serialization | Jackson modules/HTTP message converters | JSON contract, date/time, monetary amounts |
| Observability/resilience | Micrometer, CircuitBreaker, and related dependencies | Instrumentation, retry/fallback |

**Do not expect every JAR to share the same version number:** Spring Framework, Spring Cloud, Feign, and Jackson have independent versioning schemes. What must be verified is that the versions work together as published by the BOM and release notes.

Checklist when reviewing the dependency graph: Which Boot plugin/parent version is active? Which Cloud BOM is imported? Are `spring-cloud-openfeign-core` or `spring-cloud-commons` forced from another train? Are Feign core/HTTP client versions overridden? Do dev and production runtime classpaths differ? Does another BOM govern the same artifacts?

**Do not fix failures by adding arbitrary version overrides.** An override may hide the immediate error while introducing subtler bugs elsewhere. Confirm the root cause via the resolved tree and release notes.

## 9. Symptoms Easily Mistaken for Feign Configuration Bugs

| Symptom | Causes to Check | Diagnostic Approach |
| --- | --- | --- |
| Startup reports Boot incompatible with Cloud release train | Boot minor not supported by train, or Cloud patch too old | Read Compatibility Verifier; switch to a published Boot/Cloud pair |
| `NoSuchMethodError` in Spring Framework or Cloud | Runtime JAR differs from compile version; API generation mismatch | Inspect runtime dependency tree; remove overrides |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing module, Framework/Cloud generation mismatch, incompatible third-party lib | Identify missing class and starter/transitive dependencies |
| Feign bean not created | `@EnableFeignClients` missing or scanning wrong package | Check annotations, packages, and bean conditions |
| URL placeholder unresolved | Missing property or different active profile | Check configuration, environment, and property keys |
| Bean exists but no service instance found | Using `name` without `url`/service discovery | Check LoadBalancer/registry and architecture |
| HTTP `401`/`403` | Incorrect credentials/token/headers | Check auth policy, interceptors, and secrets |
| HTTP `404` | Wrong path/method/URI template or upstream contract mismatch | Compare actual wire request against contract |
| `DecodeException`/JSON mapping error | DTO, media type, or converter/Jackson changed | Run contract test against real response |
| Timeouts, resets, or pool exhaustion | Slow dependency, proxy, or timeout/pool config | Check connect/read timeouts, metrics, and traces |
| Fails only in CI/prod | Different JDK, profile, dependency lock, proxy, or TLS | Reproduce environment and compare resolved versions |

Not every `NoSuchMethodError` can be blamed on Spring Cloud; a third-party SDK might also call an API that changed. Not every HTTP `404` can be blamed on the BOM; the request may have reached the right server on the wrong path. Start from the **stack trace and failure phase**: context startup, bean creation, or HTTP call execution.

```mermaid
flowchart TD
    A["Feign client not working"] --> B{"Does Spring context start?"}
    B -->|No| C["Check verifier, classpath, auto-configuration"]
    B -->|Yes| D{"Does Feign bean exist?"}
    D -->|No| E["Check annotations, package scan, URL config"]
    D -->|Yes| F{"Does network request succeed?"}
    F -->|No| G["Check DNS/TLS, service discovery, auth, timeouts"]
    F -->|Yes| H["Check decoding, status handling, retries, business contract"]
```

An application starting cleanly does not guarantee the Feign client was ever invoked. Startup tests are necessary but **do not replace** integration tests against a test HTTP server, especially when a migration alters encoders/decoders, retry policies, or transport.


## 10. Upgrading Boot 3 → Boot 4 Is Upgrading **an Entire Integration Generation**

Spring Boot 4 is built on Spring Framework 7, whereas Boot 3.x is built on Spring Framework 6.x. Moving from Boot 3 to 4 is therefore not just bumping a version number in `pom.xml`: many auto-configurations, starters, APIs, and third-party libraries change across generations.

Examples of valid upgrade paths by release train:

| Initial State | Upgrade Target | Items to Cross-Check |
| --- | --- | --- |
| Boot 3.4 + Cloud 2024.0 + OpenFeign 4.2.x | Boot 4.1 + Cloud 2025.1 + OpenFeign 5.0.x | Boot/Framework major, Cloud train, Feign encoder/decoder, transports |
| Boot 3.5 + Cloud 2025.0 + OpenFeign 4.3.x | Boot 4.1 + Cloud 2025.1 + OpenFeign 5.0.x | Auto-configuration, Jakarta, logging, resilience, HTTP contracts |
| Boot 3.5 + Cloud 2025.0 + OpenFeign 4.3.x | Boot 4.2 + Cloud 2026.0 + OpenFeign 5.1.x | Larger delta; test Boot 4.2/Cloud 2026.0 thoroughly |
| Boot 4.0 + Cloud 2025.1 + OpenFeign 5.0.x | Boot 4.2 + Cloud 2026.0 + OpenFeign 5.1.x | Boot minor compatibility and newer-generation Cloud APIs |

You do not necessarily have to **deploy every intermediate version** if the application has strong test coverage, but you must read breaking changes and thoroughly test across all skipped steps.

### Layered Migration Checklist

1. **Build/runtime:** use a JDK supported by the target Boot version, update Maven/Gradle plugins, and verify dependency locks and Jakarta libraries.
2. **Spring Framework:** verify imports, annotations, Spring MVC types, `HttpMessageConverter`s, exception hierarchies, and removed/deprecated APIs.
3. **Cloud Commons:** verify service discovery, load balancing, property binding, and compatibility verification.
4. **OpenFeign:** verify `@FeignClient`, `@EnableFeignClients`, `SpringMvcContract`, request interceptors, encoders/decoders, error decoders, and fallbacks.
5. **Jackson:** test real JSON requests/responses, dates/times, `BigDecimal`, null/omitted fields, and unknown fields; Boot 4 has serialization baseline changes relative to Boot 3 depending on dependencies.
6. **Transport:** verify whether Apache HttpClient 5, OkHttp, or another Feign client is used; do not assume connection pool/timeout configs carry over unchanged.
7. **Resilience:** verify retries, circuit breakers, time limiters, and behavior when upstream returns 429/503 or resets connections.
8. **Observability:** verify metrics for call counts, attempts, request IDs, connection wait times, and network errors.
9. **Security:** verify TLS, proxies, OAuth2/credential propagation, and log redaction.
10. **Deployment rollout:** canary or controlled rollout, monitor latency/error rates, and prepare a rollback plan.

**Do not equate "application starts" with "HTTP client is fully compatible."** A Feign client may initialize cleanly yet fail only when executing a `POST` with a body, receiving an error JSON, following a redirect, or handling concurrent connections.

### A Migration Pitfall Requiring Special Attention

Before an upgrade, a payment adapter sent only one `POST` per logical operation. After the upgrade, an altered retry or transport configuration might emit an additional HTTP attempt upon disconnect. If the client generates a **new idempotency key per attempt**, a single order could trigger two charges. The Boot/Cloud compatibility matrix addresses **version compatibility**, not **business semantics**. Every retry path needs an idempotency contract and reconciliation for `UNKNOWN` states.

## 11. Right BOM Is Not Enough: Verifying Feign HTTP Behavior

A compatible release train provides a stable foundation, but lower layers still require contract tests:

| Component | What to Verify After Changing Versions |
| --- | --- |
| URL, URI template | Path variables, query encoding, service discovery, and proxies |
| Headers | `Authorization`, `Accept`, `Content-Type`, correlation ID |
| Serialization | JSON property names, enums, time formats, null/omitted values, monetary amounts |
| Error handling | Distinguishing 400/404/409/429/500/503/504; parsing error bodies per schema |
| Timeouts | Connect timeout, read/response timeout, connection acquisition, and total deadline |
| Retries | Attempt count, backoff/jitter, `Retry-After`, body replayability, idempotency |
| Connection management | HTTP/1.1 vs HTTP/2, pooling, idle/TTL, proxies, and TLS |
| Observability | Tracing, metrics, logs free of tokens/sensitive payloads |
| Fallback | Does not turn unknown failures into fake business successes |
| Concurrency | Feign client used concurrently; thread-safe configs and interceptors |

Spring Cloud OpenFeign does not automatically become a **reactive HTTP client** simply because the application uses WebFlux. If a service requires end-to-end reactive pipelines, large data streaming, or backpressure, choose the appropriate API rather than relying on the Spring Cloud name on Feign.

### Spring Cloud OpenFeign Is Feature-Complete

The [Spring Cloud OpenFeign documentation](https://docs.spring.io/spring-cloud-openfeign/reference/index.html) states that the project is considered **feature-complete**, focusing on maintenance and bug fixes rather than major new features. Spring encourages considering **Spring HTTP Service Clients** for long-term direction. This **does not mean** OpenFeign has been immediately removed from release trains: it remains present in the 2025.1 and 2026.0 lines at the time of writing.

When deciding for a project:

- **Applications running stably on OpenFeign:** choose a compatible, supported train and upgrade with testing; avoid rewrites without clear benefit.
- **New systems or reactive requirements:** evaluate Spring HTTP Interface Clients over `RestClient`/`WebClient` against actual needs.
- **During a Boot major migration:** weigh the cost of changing HTTP client abstractions alongside the platform upgrade, but avoid mixing a major platform jump with broad business changes unless test coverage and rollback are solid.

Choosing an HTTP client library and choosing a release train are related but distinct decisions. Even an ideal technology choice requires an accurate BOM, timeouts, retries, and full observability.

## 12. Testing Compatibility from Startup to Real Responses

A test suite should be split into at least three layers:

**Layer 1 — Dependency resolution (build):** verify a supported Boot/Cloud pair, no unexpected overrides, and all artifacts resolved from expected repositories.

**Layer 2 — Spring application context:** boot the context, scan Feign beans, resolve URLs, inject interceptors/decoders, and load auto-configuration.

**Layer 3 — HTTP behavior:** use a local MockWebServer/WireMock or test server to actually send requests and verify request headers/bodies, response mapping, error statuses, timeouts, connection resets, and retries.

### Example Spring Boot Context Smoke Test

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "clients.inventory.base-url=http://127.0.0.1:18080")
class FeignContextSmokeTest {

    @Autowired
    private InventoryClient inventoryClient;

    @Test
    void createsFeignClientBean() {
        assertNotNull(inventoryClient);
    }
}
```

The test above only verifies that the context boots and the Feign bean is created. It **does not call** `127.0.0.1:18080`, so no server is needed on that port unless the Feign configuration contains eager beans or performs startup connectivity checks, in which case test setup must be adjusted. Do not claim network integration tests pass based solely on this smoke test.

### Testing HTTP Contracts Against a Local Server

Use MockWebServer or WireMock to simulate:

1. Return HTTP 200 and JSON `{"sku":"SKU-42","available":5}`; assert Feign decodes into `StockDto` accurately.
2. Verify encoded URL path, `Accept`, and authentication headers sent per contract.
3. Return HTTP 404, 409, 429, 500; assert `ErrorDecoder` and domain error policies distinguish them properly.
4. Hold a response past the timeout; assert timeout handling, attempt recording, and that network errors are not faked as HTTP 500.
5. Simulate the server **receiving a POST and dropping the response**; verify the client does not generate a new operation ID to retry.
6. Send concurrent requests to verify interceptors are thread-safe and pool/transport does not leak connections.
7. With OAuth2 or proxies, verify tokens/sensitive headers are neither logged nor sent to the wrong host.
8. Run tests using the target Boot/Cloud/transport versions, not the old module's classpath.

### Minimum Regression Matrix

| Checkpoint | Expectation |
| --- | --- |
| Resolve dependency graph | Boot/Cloud/OpenFeign belong to a published version set |
| Startup with `@EnableFeignClients` | Beans created cleanly with no verifier/version linkage errors |
| Valid GET | URL, query, headers, JSON decode accurate |
| POST JSON with null/omitted fields | Request body matches contract; Jackson does not alter semantics unexpectedly |
| HTTP 202 | Client records in-progress status, does not report completion |
| HTTP 404/409 | Mapped according to exact contract |
| HTTP 429/503 | Retries controlled by deadline, `Retry-After`, and idempotency |
| Read timeout with server commit | Client records `UNKNOWN` and reconciles using operation ID |
| Connection reset/proxy/TLS | Accurate error category, no connection leaks |
| Load test | Latency, pool, retry attempts, memory, and error rate within thresholds |
| AOT/native if used | Registered hints, proxies, and decoding work in packaged runtime |

**Do not use a single test to prove everything.** A clean dependency graph, successful startup, and one HTTP 200 GET are distinct levels of evidence. Production requires testing abnormal network scenarios and business semantics of write commands.


## 13. Release Train, Support Lifecycle, and Operational Policy

There are two distinct questions when selecting dependencies:

1. **Compatibility:** Which Boot minor/patch versions is a Cloud train published to run with?
2. **Supportability:** Are the train and each module still receiving patches under the support policy your organization relies on?

A pairing that worked in 2024 may still boot in late 2026, but if its OSS support window has expired, keeping it carries higher security and operational risk. Conversely, the latest train is not automatically supported on **older Boot lines**.

Guiding principles:

- Choose a train based on both Boot version **and** support window; do not blindly pick the highest patch of every project.
- Monitor official security advisories and release notes, especially changes in Spring Cloud Commons, OpenFeign, Config, Gateway, and the HTTP transport actually in use.
- When a new **service release** arrives within the same train, evaluate updates through change management and run regression tests even for patches.
- Check the **Java runtime lifecycle**, Spring Boot, Spring Framework, Feign core, and third-party libraries; a supported train does not guarantee every auxiliary dependency remains supported.
- In commercially supported environments, verify the **exact products, patches, and terms** applicable; never extrapolate one library's support status to the whole classpath.

Per [Spring Cloud Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions), a release train comprises multiple projects; the support status of underlying components affects the overall window. Therefore, check the **Support** section and official guides rather than relying solely on whether an artifact remains available on Maven Central.

### Checks When an Organization Cannot Yet Upgrade Boot Major

Some applications must remain on Boot 3.5 temporarily because Java/ORM/security dependencies are not ready for Boot 4. In that case:

1. Do not attach Cloud 2026.0/OpenFeign 5.1 to Boot 3.5.
2. Stay on a **train aligned with Boot 3.5** (e.g., `2025.0.x`) in the short term while verifying EOL status and real support options.
3. Mitigate risk via least-privilege access, security policies, dependency scanning, and a time-bound upgrade plan.
4. Prioritize Boot 4 compatibility testing for the third-party components blocking the upgrade.
5. Never disable Compatibility Verifier to convince yourself that an unsupported combination has become safe.

Staying on an older version can be a transitional decision, but it cannot serve as an indefinite security maintenance strategy.

## 14. Case Study: Selecting an Upgrade Pair for Inventory Gateway

A team operates the Inventory Gateway system:

- Spring Boot `3.5.x`; Spring Cloud `2025.0.x`; OpenFeign selected by BOM in `4.3.x`.
- The application defines Feign clients to inventory, payment, and customer APIs.
- Configured with OAuth2, Apache HttpClient 5, and per-service timeouts and retries.
- Planned upgrade to Spring Boot `4.2.0` to adopt the new framework generation.
- One team member proposes changing only the Boot parent to `4.2.0` while keeping Cloud BOM `2025.0.x` because the code still compiles. Another proposes forcing `spring-cloud-starter-openfeign:5.1.0` while keeping the old Cloud BOM.

### Analyzing the Options

| Proposal | Assessment | Why |
| --- | --- | --- |
| Boot 4.2 + Cloud 2025.0 | **Unsuitable** | Cloud 2025.0 is the train for Boot 3.5, not Boot 4.2 |
| Boot 4.2 + Cloud 2025.1 | **Not a published combination for Boot 4.2** | Cloud 2025.1 supports Boot 4.0/4.1 per release notes |
| Boot 4.2 + Cloud 2025.0 + forced starter OpenFeign 5.1 | **High risk, avoid** | Starter alone does not align all Cloud/Framework artifacts |
| **Boot 4.2.0 + Cloud 2026.0.0, OpenFeign chosen by BOM** | **Officially grounded combination** | Paddington 2026.0.0 was released based on Boot 4.2.0 |
| Boot 4.1.3 + Cloud 2025.1.5 | **Another valid option** | Oakwood 2025.1.5 supports Boot 4.0.x/4.1.x |

The final choice also depends on project goals, support status, testing bandwidth, and other dependencies. The table does not claim a compatible combination will meet production SLAs without integration and load testing.

### Execution Plan for the Boot 4.2 Option

1. Lock Boot `4.2.0` + Cloud BOM `2026.0.0`; remove any Spring Cloud/OpenFeign overrides added during earlier upgrade attempts.
2. Review release notes for Boot 4.2, Cloud 2026.0, and security, codec, and transport libraries.
3. Run Maven `dependency:tree` / Gradle `dependencyInsight`, exporting the final resolved versions.
4. Run startup smoke tests: Feign client initialization, injection, properties, and LoadBalancer if used.
5. For **inventory GET**: test URI/query encoding, JSON responses, and GET retries on transient errors.
6. For **payment POST**: test idempotency keys, null/omitted body fields, `409`/`429`/`503`, timeouts, and lost responses after commit.
7. For **customer API**: test 404 per contract, token authentication, and fallback when the dependency is unavailable.
8. Run load tests: connection pool, latency, HTTP attempt counts, and timeouts; compare pre- and post-upgrade behavior.
9. Canary deploy partially, monitor, and roll back if error rates or latency climb; do not continue rollout solely because initial health checks are green.

### Self-Check Questions

1. Why can't the latest Cloud train be used with every Spring Boot version?
2. How does the Spring Cloud BOM differ from `spring-cloud-starter-openfeign`?
3. When the Feign starter omits a version, where do Maven/Gradle get the version from?
4. Why doesn't Cloud `2025.1.0` automatically guarantee compatibility with every Boot 4.0 patch?
5. When encountering `NoSuchMethodError`, why should you inspect the runtime dependency tree?
6. Why does disabling `spring.cloud.compatibility-verifier.enabled` not fix an ABI mismatch?
7. Does a successful application startup prove that `Retryer`, JSON decoder, and TLS are properly configured?
8. Before upgrading Boot 3.5 to 4.2, which third-party libraries need checking?
9. Why might a payment POST timeout after an upgrade require business reconciliation?
10. When should you evaluate Spring HTTP Service Clients instead of continuing with OpenFeign?

**Suggested Answers:**

1. Each release train is built and tested against a specific Boot line; APIs/ABIs, auto-config, and dependencies can change across generations.
2. A BOM manages versions; a starter brings functionality onto the classpath.
3. From the Cloud BOM's dependency management combined with the build tool's resolution mechanism.
4. Support for newer Boot patches may be added in a later service release of the Cloud train.
5. The runtime may load a different version than compile time, or another library may invoke a changed API.
6. The verifier only detects/warns about mismatches; disabling it does not add missing classes or methods.
7. Not yet; HTTP/contract/network tests are still required.
8. Security, Jackson/serialization, servlet/Jakarta libraries, persistence, HTTP transport, monitoring, circuit breakers, and custom starters.
9. The server may have committed despite the client losing the response; blindly retrying can cause duplicate side effects.
10. When building new APIs, requiring a reactive HTTP client, or when modernization plans align with Spring's recommendations.

## 15. Pre-Release Version Selection Checklist

- [ ] Verify the **actual Spring Boot version** from parent/plugin/BOM and runtime.
- [ ] Consult the official Spring Cloud table; never guess from names or release years.
- [ ] Select a Cloud release train and **service release** declared to support the exact Boot minor/patch.
- [ ] Check support/EOL and security advisories for Boot, Cloud, and related libraries.
- [ ] Import the `spring-cloud-dependencies` BOM; do not set arbitrary versions on `spring-cloud-starter-openfeign`.
- [ ] Do not force `spring-cloud-commons`, `spring-cloud-openfeign-core`, or Feign dependencies against the BOM without tested justification.
- [ ] Inspect Maven `dependency:tree` or Gradle `runtimeClasspath`/`dependencyInsight` on the **final application module**.
- [ ] Do not use disabling Compatibility Verifier as proof that a combination is supported.
- [ ] Ensure `@EnableFeignClients`, package scans, `@FeignClient`, URLs/service discovery, and properties are accurate.
- [ ] Run Spring Boot context tests and real HTTP tests against a local server.
- [ ] Verify JSON encoder/decoder, date/time, null/omitted fields, and media types against the contract.
- [ ] Verify timeouts, retries, backoff, HTTP status handling, idempotency, and connection pooling after upgrading.
- [ ] Keep logs, traces, metrics, and correlation IDs complete without exposing tokens/PII.
- [ ] For major Boot migrations, review changes in Spring Framework, Jakarta, Spring Security, and third-party starters.
- [ ] Have regression tests, load tests, canary rollout, and a rollback plan ready.
- [ ] Record the exact tested version combination so build environments remain reproducible.

## 16. References

The following sources help verify versions at the time of documentation and when preparing future upgrades:

- [Spring Cloud project — Compatibility/Release Trains](https://spring.io/projects/spring-cloud) — official Spring Boot and Cloud release train compatibility matrix.
- [Spring Cloud release — Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions) — trains, component versions, support policy, and lifecycle status.
- [Spring Cloud 2026.0.0 (Paddington) GA, Nov 20, 2026](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/) — Cloud 2026.0.0 based on Spring Boot 4.2.0.
- [Spring Cloud 2025.1.5 (Oakwood) GA, Nov 20, 2026](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/) — Cloud 2025.1.5 supporting Boot 4.0.x and 4.1.x.
- [Spring Cloud 2025.1.2 (Oakwood) GA, Jun 11, 2026](https://spring.io/blog/2026/06/11/spring-cloud-2025-1-2-aka-oakwood-has-been-released/) — step adding support for Spring Boot 4.1.
- [Spring Cloud 2025.1.1 GA, Jan 29, 2026](https://spring.io/blog/2026/01/29/spring-cloud-2025-1-1-aka-oakwood-has-been-released/) — compatibility with later Boot 4.0 patches.
- [Spring Cloud Release — GitHub Releases](https://github.com/spring-cloud/spring-cloud-release/releases) — service releases and changelogs by train.
- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html) — `@FeignClient`, starter, encoder/decoder, configuration, Spring integration.
- [Spring Cloud OpenFeign — Project Overview](https://docs.spring.io/spring-cloud-openfeign/reference/index.html) — feature-complete notice and Spring HTTP Service Clients direction.
- [Spring Cloud Commons — Compatibility Verification](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html) — Compatibility Verifier mechanism and properties.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — Java, Spring Framework, and build tool requirements for current Boot.
- [Spring Initializr](https://start.spring.io/) — bootstrapping projects with initially compatible dependency management.
