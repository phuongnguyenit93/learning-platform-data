# The `spring-vault-core` Dependency and Optional Components

In the **SPRING_VAULT** module, Java applications use Spring Vault to access HashiCorp Vault via `VaultTemplate`, authenticating by workload identity and Vault policies; common operations include KV secrets, tokens/leases, Transit encryption, PKI, error handling, and integration testing. **Dependency questions** do not stop at finding an artifact that compiles: you need to know which features are built into Core, which require optional libraries, which BOM controls versions, and whether the final runtime classpath is right.

**Chapter:** Versions and Dependencies. After this lesson, you will be able to:

1. Declare `org.springframework.vault:spring-vault-core` in Maven or Gradle.
2. Add libraries for JSON, reactive, Spring Data repositories, cloud workload authentication, HTTP transports, Spring Cloud Vault, observability, and testing only when actually used.
3. Distinguish between **Java libraries**, **starters/auto-configuration**, **version-managing BOMs**, and **server-side Vault secrets engines**.
4. Detect conflicts or missing optional dependencies via the dependency tree and integration tests.

> **Reference baseline: 2026-11-25.** Examples use Spring Vault **4.1.2**, a stable release published on 2026-11-19. The 4.x line is based on Spring Framework 7 and requires Java 17 or higher. When a project uses Spring Framework 6.x / Boot 3.x, choose the matching Spring Vault 3.x line rather than copying version 4.1.2. Re-check release notes and BOMs before the product release date.

## 1. One Core JAR, Many Integration Choices

Per official guidance, the core artifact is:

```text
org.springframework.vault:spring-vault-core
```

Common Vault APIs are packaged inside this library: `VaultOperations`/`VaultTemplate`, `VaultKeyValueOperations`, `VaultTransitOperations`, `VaultPkiOperations`, `ClientAuthentication`, `SessionManager`, and token/lease lifecycle APIs. You **do not need to search for separate artifacts** like `spring-vault-kv`, `spring-vault-transit`, or `spring-vault-pki` just to use those secrets engines.

An application's configuration can be viewed in layers:

```text
Java Application
  │
  ├─ spring-vault-core ────────► VaultTemplate, VaultClient, KV, Transit, PKI,
  │                              authentication, token/lease lifecycle
  │      │
  │      ├─ Jackson 3 or Jackson 2     [choose JSON mapper]
  │      ├─ spring-webflux/Reactor     [when using reactive APIs]
  │      ├─ spring-data-keyvalue       [when using Vault repositories]
  │      ├─ AWS/GCP SDK                [some cloud auth mechanisms]
  │      └─ Non-JDK HTTP client        [when special transport/TLS is needed]
  │
  ├─ Spring Cloud Vault starter        [when Config Data vault:// is needed]
  ├─ Boot Actuator/Micrometer          [if observability is needed]
  └─ Testcontainers Vault              [test scope]
                 │
                 ▼
          Vault Server (HTTPS)
         KV / Transit / PKI / Auth
          + Vault ACL policies
```

**Understanding "optional" in technical terms:** `spring-vault-core`'s POM may declare several dependencies with `optional=true`. Maven normally **does not transitively pass** them to consuming projects just because the project adds Core. Thus, a Java type belonging to an optional library can appear in Core's API while lacking the classes needed to run unless the corresponding dependency is added. There are also **independent components** such as the Spring Cloud Vault starter or Testcontainers Vault, which are not "sub-modules" of the Spring Vault Core artifact.

Sources: [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html), [Maven Central – spring-vault-core](https://central.sonatype.com/artifact/org.springframework.vault/spring-vault-core).

## 2. Component Selection Table by Need

| Need | Dependency to Consider | Required Beyond Core? | Practical Conditions |
| --- | --- | --- | --- |
| KV v1/v2, `VaultTemplate`, Transit, PKI, tokens, leases | `spring-vault-core` | **No** per-engine JAR needed | Vault server must enable the right engines, mounts, and policies |
| JSON serialization/deserialization with Spring Vault 4.x | `tools.jackson.core:jackson-databind` **or** Jackson 2 `com.fasterxml.jackson.core:jackson-databind` | **Yes**, if not already provided by the app/BOM | Prefer Jackson 3 on Framework 7 |
| `ReactiveVaultTemplate`, `ReactiveVaultClient` | `org.springframework:spring-webflux` with Reactor (pulled in by WebFlux) | **Yes**, if WebFlux/Reactor is not yet present | Uses a reactive HTTP client; do not block the event loop |
| `@EnableVaultRepositories`, `CrudRepository` for KV | `org.springframework.data:spring-data-keyvalue` (and Commons) | **Yes** | Repositories depend on Spring Data and KV mount discovery |
| AWS IAM login to Vault | `com.amazonaws:aws-java-sdk-core` | **Yes** for `AwsIamAuthentication` per API docs | AWS source credentials and Vault role/policy must be valid |
| GCP IAM Credentials login | `com.google.cloud:google-cloud-iamcredentials` | **Yes** for the documented IAM Credentials API | Enable IAM Credentials API and JWT signing permission |
| Optional HTTP transport, pooling/TLS | `org.apache.httpcomponents.client5:httpclient5`, `io.projectreactor.netty:reactor-netty`, or matching Jetty | **No** if JDK HTTP client suffices | Verify the intended HTTP client is actually used |
| Loading secrets into Spring `Environment`/`vault://` | `org.springframework.cloud:spring-cloud-starter-vault-config` | **Yes** if Spring Cloud Config Data is needed | Use a Spring Cloud BOM compatible with Boot |
| Health/metrics observability for Boot apps | `org.springframework.boot:spring-boot-starter-actuator` | **Yes** if Actuator is needed | Choose safe metrics; never expose plaintext secrets |
| Integration tests against real Vault in a container | `org.testcontainers:testcontainers-vault` | **Yes** in `test` scope when using Testcontainers | Container runtime and test policies |

**Do not misread the table:** the Spring Cloud Vault starter can **pull in** Spring Vault Core. Do not declare both the starter and Core with mismatched versions just to get KV/Transit/PKI. Conversely, adding Core alone **does not automatically enable** Spring Cloud's `spring.config.import: vault://` feature.

## 3. Maven: Minimal Managed Configuration

### 3.1. Using Spring Vault Core Directly in a Spring Boot App

Example POM for a project already on **Spring Boot 4.1.3** (Spring Framework 7 generation), using Core **4.1.2** and Jackson 3. Declaring the Boot parent BOM keeps baseline libraries like Jackson on consistent versions.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
            https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.1.3</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>vault-core-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.vault</groupId>
            <artifactId>spring-vault-core</artifactId>
            <version>4.1.2</version>
        </dependency>
        <dependency>
            <groupId>tools.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <!-- Version managed by the Spring Boot BOM -->
        </dependency>
    </dependencies>
</project>
```

This is a **POM illustrating the dependency set for Vault Core operations**, not a complete application: you still need beans for `VaultTemplate`/`VaultOperations`, `VaultEndpoint`, TLS, and an appropriate workload authentication method. If you omit the Boot parent/BOM, you must specify or import version management for Jackson, Spring Framework, and other dependencies. Never copy a dependency missing `<version>` into a Maven POM without dependency management.

Example KV operation check once the application has a `VaultOperations` bean:

```java
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

public class FeatureFlagReader {
    private final VaultOperations vault;

    public FeatureFlagReader(VaultOperations vault) {
        this.vault = vault;
    }

    public Map<String, Object> readFlags() {
        VaultResponse response = vault
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("orders/feature-flags");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing feature-flags secret");
        }
        return response.getData();
    }
}
```

In this example, `secret` is the **KV mount** and `orders/feature-flags` is the **relative** path within the mount. `opsForKeyValue(..., KV_2)` handles the KV v2 API path segment; do not prepend `secret/data/` to the `get` argument. The example does not log the retrieved data and assumes the Vault policy permits reading that exact path.

### 3.2. Without Spring Boot

For a plain Spring Framework application, a minimal Maven snippet can declare versions directly:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
        <version>4.1.2</version>
    </dependency>
    <dependency>
        <groupId>tools.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>3.1.8</version>
    </dependency>
</dependencies>
```

This is only a **dependency snippet**. The Jackson version is illustrative as of the time of writing; manage Spring Framework 7, Spring Web, the HTTP client, and other modules consistently using a BOM or dependency management. Spring Vault does not create a Spring Boot application automatically; you declare the Spring context/configuration to construct `VaultTemplate` and the lifecycle manager.

## 4. Gradle Kotlin DSL: Two Integration Styles

### 4.1. Core-Only with Gradle Native BOM

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.1.3"))
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("tools.jackson.core:jackson-databind")
}
```

`platform(...)` is Gradle's native mechanism for using a BOM to choose versions for BOM-managed artifacts; importing the BOM **does not automatically install** the Spring Boot runtime. If the project already uses the Boot plugin and `io.spring.dependency-management`, keep a single consistent version-management policy and avoid forcing different versions through catalogs, constraints, or `resolutionStrategy` without justification.

### 4.2. Spring Cloud Vault in a Spring Boot App

When the application needs to load secrets into `Environment`/Config Data, use **Spring Cloud Vault**. Example selecting Boot **4.2.0** with Spring Cloud release train **2026.0.0**, corresponding to the Cloud Vault **5.1.x** generation:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.2.0"))
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:2026.0.0"))
    implementation("org.springframework.cloud:spring-cloud-starter-vault-config")
}
```

This is a dependency example for a **Spring Boot application**, not a complete Vault configuration. In `application.yml`, you still need `spring.config.import: "vault://"`, Vault address, TLS, workload auth, and the right role. Notice **no version is written on the starter**: the Cloud BOM handles selecting it, and `spring-vault-core` is not added a second time with an arbitrary version.

References: [Spring Cloud Vault Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html), [Spring Cloud – Release train compatibility](https://spring.io/projects/spring-cloud/).

## 5. Optional Dependencies to Understand Deeply

### 5.1. Jackson 3 / Jackson 2: JSON Support, Not a Separate Vault API

Spring Vault 4.x **does not pull Jackson in transitively**, leaving the choice of JSON generation to the application. The recommended setup on Spring Framework 7 is **Jackson 3**:

```xml
<dependency>
    <groupId>tools.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

This snippet assumes a BOM manages the version. If a system requires Jackson 2, evaluate `com.fasterxml.jackson.core:jackson-databind` together with its matching mappers/converters; Spring Vault 4.x retains Jackson 2 compatibility. **When both Jackson 2 and 3 are present, Spring Vault prefers Jackson 3**, so custom serializers, Kotlin modules, and domain types must be re-tested.

Common failure: an application has `spring-vault-core` but lacks a JSON library, causing message conversion failures when sending/receiving Vault responses. Errors can also happen when the Spring Boot BOM manages Jackson 3 while the app forces `jackson-databind` 2.x or a plugin pulls in both generations with incompatible custom modules. Inspect `dependency:tree` or `dependencyInsight` to be certain.

Source: [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html).

### 5.2. Reactive: `spring-webflux` and Reactor

`spring-vault-core` includes `ReactiveVaultTemplate`/`ReactiveVaultOperations`, while reactive execution relies on **Spring WebFlux/WebClient and Project Reactor**. If the application already uses `spring-boot-starter-webflux`, they are usually already present. If the application only needs a reactive client without starting a web server, you can add only:

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("org.springframework:spring-webflux")
    implementation("tools.jackson.core:jackson-databind")
}
```

This assumes the block sits inside a build that imports a compatible Spring BOM. `spring-webflux` pulls in Reactor via its dependencies; if you use a specific transport like Reactor Netty, add and configure that transport. You do not have to run a Spring WebFlux HTTP server to call Vault with the reactive client.

`ReactiveVaultTemplate` returns `Mono`/`Flux` and uses a `ReactiveSessionManager` to reuse tokens across their lifecycle; avoid calling `block()` inside reactive event loops. Test reauthentication, timeouts, and cancellation too, because compiling cleanly does not confirm the HTTP client and token supplier are configured.

Source: [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html).

### 5.3. Spring Data Repositories: `spring-data-keyvalue`

You can work with KV directly via `VaultTemplate` **without Spring Data**. Only when you want a `CrudRepository`-style interface, entity mapping, and ID-based queries should you add `spring-data-keyvalue` (plus `spring-data-commons`, usually brought in transitively). The Vault repository integration classes are already inside Core; **there is no separate `spring-vault-repositories` JAR to install**.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
        <version>4.1.2</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
        <!-- Version from compatible Spring Data / Spring Boot BOM -->
    </dependency>
</dependencies>
```

Then enable repositories with `@EnableVaultRepositories` and provide a `VaultTemplate` bean. Repository mount discovery calls `sys/internal/ui/mounts/...`, so policies must allow mount inspection; having `read` access to secrets alone does not guarantee all repository operations succeed. For KV v2, `CrudRepository.delete()` performs a logical delete following versioned KV API semantics; **it is not equivalent to permanently destroying all versions**.

Do not treat Vault repositories as an arbitrary query database: KV has limited query semantics, so when you only need a few infrastructure secrets, `VaultTemplate` is simpler and easier to control.

Source: [Spring Vault – Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html).

### 5.4. Workload Authentication: Add Cloud SDKs Only for Mechanisms That Require Them

Spring Vault Core supports multiple `ClientAuthentication` mechanisms: AppRole, Kubernetes, JWT, token, cert, AWS, Azure, GCP, etc. However, **support in Core does not mean all cloud SDKs are bundled**.

| Workload / Auth Method | Identity Source Needed | Extra Dependency Commonly Needed |
| --- | --- | --- |
| Kubernetes | ServiceAccount JWT mounted in the pod, Vault Kubernetes role | Usually **no** Kubernetes Java client needed |
| JWT | Workload-provided JWT / JWT supplier, Vault JWT role | Usually **no** cloud SDK needed |
| AppRole | Provisioned/unwrapped Role ID and Secret ID | Does not necessarily need an external SDK |
| AWS IAM | IAM credentials from metadata/credential provider and AWS V4 signature | `com.amazonaws:aws-java-sdk-core` per `AwsIamAuthentication` docs |
| GCP IAM Credentials | Account with `signJwt` permission, Vault GCP role | `com.google.cloud:google-cloud-iamcredentials` per `GcpIamCredentialsAuthentication` docs |
| TLS certificate | Client cert + private key in keystore and truststore | Does not require a cloud SDK; requires SSL configuration |

Example only when choosing **AWS IAM authentication**:

```xml
<dependency>
    <groupId>com.amazonaws</groupId>
    <artifactId>aws-java-sdk-core</artifactId>
    <!-- Version chosen per supported dependency management -->
</dependency>
```

**Do not add the AWS SDK or GCP SDK if you only use Kubernetes/JWT/AppRole.** With AWS/GCP, verify the exact auth API for your Spring Vault version, credential providers, IAM permissions, and Vault role; having the SDK on the classpath never replaces Vault ACLs. Some mechanisms only support synchronous flows or have reactive limitations, so do not assume every auth implementation behaves identically with `ReactiveVaultTemplate`.

Source: [Spring Vault – Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html).

### 5.5. HTTP Client: JDK Default, External Transports When Needed

Spring Vault 4.1 uses **JDK `HttpClient`** as the default option when no other suitable HTTP client is present. If you need specific transport capabilities, you can choose:

```xml
<!-- Option 1: Apache HttpComponents 5, e.g., when specialized
     SslConfiguration/keystore handling is needed -->
<dependency>
    <groupId>org.apache.httpcomponents.client5</groupId>
    <artifactId>httpclient5</artifactId>
</dependency>
```

```kotlin
// Option 2: Reactor Netty when already on a reactive stack
dependencies {
    implementation("io.projectreactor.netty:reactor-netty")
}
```

These examples **require a BOM** or managed versions. Spring Vault docs also describe Jetty and Apache reactive transports, but you should not add every transport to the same app just because they exist. Notably, Spring Vault docs warn that Vault-client-specific `SslConfiguration` only applies when **Apache HttpComponents** is on the classpath in the documented configuration; verify the active client when you need mTLS, custom CAs, timeouts, or proxies.

Do not enable **wire logging** for HTTP clients in production without strict controls: Vault token headers and secret-bearing bodies can leak into logs. When upgrading from 3.x, remember Spring Vault 4.0 **dropped OkHttp support**, so bumping the version alone is not enough—you must update the request factory if you used OkHttp.

Sources: [Spring Vault – HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html), [Spring Vault 4.0 GA](https://spring.io/blog/2025/11/18/spring-vault-4-0-goes-ga/).

### 5.6. Spring Cloud Vault Starter: When Application Configuration Is Needed

Core lets code **explicitly call** `VaultTemplate`. The Spring Cloud Vault starter uses the **Config Data API** to pull secrets from Vault into Spring `Environment` by application/profile. For a Spring Boot application:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>2026.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-vault-config</artifactId>
    </dependency>
</dependencies>
```

This example assumes the project already uses **Boot 4.2.0** and its matching Boot BOM. If using Boot 4.0/4.1, look up the matching Cloud release train (for example, the `2025.1.x` line) rather than picking `2026.0.0` just because it is the newest. The starter pulls in Core; inspect the dependency tree before adding or overriding Core.

Illustrative `application.yml` for a Kubernetes workload:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-read
      kv:
        enabled: true
        backend: secret
```

Hostnames, roles, and mounts are illustrative only. The workload needs a ServiceAccount JWT, a Vault Kubernetes auth role, a least-privilege Vault policy, and trusted TLS connectivity. This configuration **does not automatically replace** a dynamic credential rotation process for JDBC or TLS/PKI after the application has started.

Sources: [Spring Cloud Vault – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html), [Spring Cloud Vault – Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html).

### 5.7. Observability and Testing: Keep Separate from Core Runtime

With Spring Boot, add `spring-boot-starter-actuator` when you need application health checks and Micrometer metrics; this belongs to **application observability**, not a mandatory requirement for `VaultTemplate` to work. Choose metrics such as auth errors, timeouts, token/lease renew and rotation failures, response latency, and connection state; **never** put tokens, sensitive paths, or secret values into labels, logs, or traces.

If you want integration tests against a real Vault instead of mocks, Testcontainers provides a dedicated module:

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-vault</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
```

```kotlin
dependencies {
    testImplementation("org.testcontainers:testcontainers-vault:2.0.5")
}
```

The version above is an example published in Testcontainers docs at the reference date; you may replace it with a compatible BOM/test dependency manager. Testcontainers is **for testing only**—never place it in `implementation`/production runtime. Tests should start the container, enable the right KV/Transit/PKI mounts, configure realistic workload authentication, and grant least-privilege policies, verifying both happy paths and 403, 404, and timeout/lease-expiration cases.

Mocking `VaultOperations` only unit-tests business logic; it does **not** prove Vault roles, mount paths, TLS, KV v1/v2, or HTTP client versions are right.

Source: [Testcontainers – HashiCorp Vault Module](https://java.testcontainers.org/modules/vault/).

## 6. Separating Java Dependencies from Vault Server Configuration

The following capabilities are **already built into Spring Vault Core**, yet only work when the Vault server is configured:

| Capability | Spring Vault API | Required Vault Server Configuration |
| --- | --- | --- |
| KV secret | `opsForKeyValue(mount, KV_1/KV_2)`, `opsForVersionedKeyValue(mount)` | KV v1/v2 mount, `read`/`create`/`update` policies per operation |
| Transit encrypt/decrypt | `opsForTransit(mount)` | Transit engine, key, and policies on `encrypt/decrypt` |
| PKI issue/revoke | `opsForPki(mount)` | PKI engine, CA/role, TTL/CN constraints, issue/revoke policies |
| Token/session lifecycle | `ClientAuthentication`, `SessionManager` | Auth mount, role/workload binding, token policy and TTL |
| Dynamic secret lease | `SecretLeaseContainer` and management APIs | Lease-issuing secrets engine, renew/revoke policies as needed |

For example: adding `spring-vault-core` does **not** create the Transit key `orders-key` on the Vault server, nor does it grant `update` capability on `transit/encrypt/orders-key`. Similarly, adding `spring-cloud-starter-vault-config` does not guarantee the Kubernetes role has access to the KV mount. Diagnosing `403 Forbidden` should start from token/policy/path, not by assuming a missing JAR.

## 7. Inspecting the Dependency Tree and Catching Errors

**Maven:**

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

**Gradle:**

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webflux
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jackson-databind
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-data-keyvalue
```

On Windows, you can use `gradlew.bat`. Check both `compileClasspath` and `runtimeClasspath` when outputs differ. `optional`, `exclude`, BOMs, and dependency overrides can all cause requested versions to differ from what is actually loaded.

| Symptom | Likely Dependency Cause | What to Check |
| --- | --- | --- |
| `NoClassDefFoundError` for Jackson converter/mapper | Missing mapper or inconsistent mixing of two Jackson generations | JSON dependency tree, BOM, custom modules |
| Errors involving `WebClient`/`Mono` | Missing `spring-webflux`/Reactor or excluded | Reactive runtime classpath and HTTP connector |
| Errors when enabling `@EnableVaultRepositories` | Missing Spring Data KeyValue/Commons or wrong generation | Spring Data BOM; then mount discovery policy |
| AWS credentials / GCP IAM class errors | Missing SDK/cloud identity or wrong API version | Optional SDK in POM and workload credential retrieval |
| `NoSuchMethodError` in Spring Framework | Spring Vault 4.x paired with Spring Framework 6.x or forced patch | `spring-core`, `spring-web`, BOM/Cloud train |
| Missing `VaultTemplate` bean | Core does not auto-create all beans in every app type | Manual `@Configuration` or starter/auto-configuration |
| `403` from Vault on KV/Transit/PKI | Usually ACL/auth/namespace, not a missing JAR | Token policies, paths, mounts, and capabilities |
| KV returns empty data / `404` | KV v1/v2 and API path mismatch | Mount version, `secret/data/...`, and domain API |

In Spring Vault **4.0.x/4.1.x**, watch out for **CVE-2026-41698** involving path traversal via secret paths. Spring published fixes in **4.0.5 and 4.1.2** on **2026-11-19**. A BOM/release train managing dependencies does not guarantee Core resolves to the patched release: inspect the final classpath and cross-check the [patch announcement](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/).

## 8. Dependency Selection Scenarios

**Scenario A — Java API needing KV v2 reads and Transit calls:** pick `spring-vault-core` with a compatible Jackson and the default HTTP client. Create a `VaultOperations` bean, configure workload auth and KV/Transit ACLs, and test connectivity. **Do not** add Spring Data repositories, the Cloud Vault starter, or the AWS SDK if unused.

**Scenario B — Spring Boot reading DB credentials from Vault at startup:** pick the Cloud Vault starter aligned with Boot + Cloud BOMs, enable Config Data, and configure the secrets backend. If credentials carry a TTL/lease and need runtime rotation, design explicit lifecycle/refresh handling; loading properties once does not make every connection pool adopt new passwords automatically.

**Scenario C — Reactive service on Kubernetes:** pick Core + WebFlux/Reactor and a reactive client, authenticating with the ServiceAccount JWT. You do not need the Kubernetes Java SDK just to send the token to log in to Vault; verify `ReactiveSessionManager` and token expiration.

**Scenario D — Storing entities as a KV repository:** pick Core + Spring Data KeyValue and enable `@EnableVaultRepositories`. Grant policies for mount discovery and verify KV v2 delete semantics; do not use Vault repositories as a general-purpose query database.

**Scenario E — Testing Transit/PKI and ACL errors:** add Testcontainers Vault in **test scope**, enable engines, and create policies inside the container. Test success cases, missing permissions, expired tokens, and TLS/timeouts without exposing secrets in test reports.

## 9. Checklist Before Locking the Dependency Set

- [ ] Java runtime/JDK and Spring Framework are compatible with the chosen Spring Vault line.
- [ ] `spring-vault-core` resolves to a single exact version; no BOM pulls in another generation.
- [ ] A compatible Jackson library is present; it is clear whether Jackson 2 or Jackson 3 is active.
- [ ] WebFlux/Reactor is added only if using reactive; Spring Data KeyValue only if using repositories; cloud SDKs only if required by the auth method.
- [ ] You have decided explicitly between direct Core and the Cloud Vault starter; if using Cloud Vault, the matching Spring Cloud release train is selected.
- [ ] HTTP client/TLS/timeouts are verified and logging that could expose secrets/tokens is removed.
- [ ] Vault mounts, roles, policies, KV version, Transit keys/PKI roles, and token/lease lifecycles are tested.
- [ ] Unit/integration tests are scoped properly, with Testcontainers dependencies strictly in test scope.
- [ ] Security patches and the final dependency tree are verified before release.

**Key takeaway:** `spring-vault-core` is the starting point for Vault APIs; **JSON/reactive/repositories/cloud SDKs/HTTP clients** are feature-driven additions; **Spring Cloud Vault** handles configuration import; and **Vault Server + policies** govern runtime permissions and behavior. Having the right JARs is the initial technical prerequisite; verifying runtime behavior and workload permissions proves the integration works.

### References

1. [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
2. [Spring Vault – Getting Started](https://docs.spring.io/spring-vault/reference/introduction/getting-started.html)
3. [Spring Vault – Vault Template](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
4. [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
5. [Spring Vault – Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
6. [Spring Vault – Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
7. [Spring Vault – HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html)
8. [Spring Cloud Vault – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
9. [Spring Cloud – Release Train Compatibility](https://spring.io/projects/spring-cloud/)
10. [Testcontainers – HashiCorp Vault Module](https://java.testcontainers.org/modules/vault/)
11. [Spring Vault 4.0.5/4.1.2 – Security Fixes, 2026-11-19](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
