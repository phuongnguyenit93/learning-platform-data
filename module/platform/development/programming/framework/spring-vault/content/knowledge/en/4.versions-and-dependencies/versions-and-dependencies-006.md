# Dependencies for Reactor and Non-Blocking Clients

In **SPRING_VAULT**, Java applications can read KV secrets, encrypt with Transit, work with PKI, and track tokens/leases via `VaultTemplate`. For services handling high concurrency, Spring Vault also provides a **reactive** API to send HTTP requests to HashiCorp Vault without holding a Java thread waiting on network I/O. To use this model properly, adding Reactor to `pom.xml` is not enough; the application needs Spring WebFlux, JSON codecs, a non-blocking HTTP connector, and a compatible token-provisioning flow.

**Chapter:** Versions and Dependencies. This lesson answers **"which libraries are needed to use Reactor and non-blocking clients in Spring Vault?"** while detailing APIs, configuration, error handling, and integration testing against Vault Server. After this lesson, you will be able to:

- Select compatible `spring-vault-core`, `spring-webflux`, Reactor, and JSON mapper versions.
- Distinguish `ReactiveVaultTemplate` (domain API) from `ReactiveVaultClient` (fluent HTTP), `WebClient`, and the underlying transport.
- Configure reactive beans with `ReactiveSessionManager`/`VaultTokenSupplier` and workload authentication.
- Write `Mono`/`Flux` flows for KV and Transit, handling empty results, timeouts, Vault errors, and backpressure.
- Inspect the runtime classpath and run tests with Reactor Test / Testcontainers without exposing secrets.

> **Version baseline: 2026-11-25.** Examples use **Spring Vault 4.1.2** on **Java 17+** and Spring Framework **7.0.11+**. `ReactiveVaultTemplate` existed prior to 4.1; **`ReactiveVaultClient` was added in 4.1**. APIs, artifacts, and related versions are checked against the 4.1.2 documentation. If your project is on Spring Framework 6.x, use a compatible Spring Vault 3.x line and consult its matching Javadoc.

## 1. What Do Reactive and Non-Blocking Mean for Vault?

A synchronous call such as `VaultOperations.read(...)` returns only after the request finishes (or fails). In the reactive API, `ReactiveVaultOperations.read(...)` returns `Mono<VaultResponse>`: a description of work to be executed when subscribed. In non-blocking network I/O, while a socket waits for Vault's response, the event loop can continue serving other tasks instead of parking a thread solely on I/O.

| Concept | Meaning | In Spring Vault |
| --- | --- | --- |
| `Publisher<T>` | Contract emitting data/error/completion signals | Foundation of Reactive Streams |
| `Mono<T>` | Emits **0 or 1** result, then completes or errors | Reading a secret, encrypting a payload, logging in for a token |
| `Flux<T>` | Emits **0 to many** items | Listing keys, batch Transit calls, or multiple requests |
| `WebClient` | Reactive HTTP client in Spring WebFlux | HTTP layer used by reactive Vault clients |
| `ReactiveVaultClient` | Fluent API aware of Vault requests/responses; added in 4.1 | Calling Vault endpoints without a domain API |
| `ReactiveVaultTemplate` / `ReactiveVaultOperations` | High-level API for KV, Transit, sys, and mapping | Business code working with Vault |
| `ReactiveSessionManager` | Supplies, reuses, and optionally renews tokens under a reactive contract | Avoids re-logging in on every request |

```text
Application HTTP request
         │
         ▼
Service returns Mono / Flux
         │
         ▼
ReactiveVaultOperations / ReactiveVaultTemplate
         │  KV/Transit paths, VaultResponse mapping
         ▼
ReactiveVaultClient (4.1+)
         │  token, namespace, error mapping
         ▼
Spring WebFlux WebClient + JSON codecs
         │
         ▼
ClientHttpConnector (JDK/Netty/Apache/Jetty)
         │
         ▼
HTTPS ──── Vault Server
           auth role + Vault policy + KV/Transit/PKI
```

**Reactive does not make Vault Server itself faster**; it helps the JVM utilize threads efficiently while waiting on I/O. Reading one secret at startup in a small batch job probably does not need reactive. Conversely, an HTTP API serving thousands of concurrent requests that already uses WebFlux can keep the asynchronous pipeline unbroken all the way to Vault. **Blocking** calls from other libraries (large file reads, JDBC, older cloud SDKs) will still block the event loop if placed directly inside `map`/`flatMap` callbacks.

## 2. Which Dependencies Are Actually Required?

Spring Vault packages its reactive layer inside **`org.springframework.vault:spring-vault-core`**. There are no separate artifacts named `spring-vault-reactor`, `spring-vault-webclient`, or `spring-vault-reactive-core` to add when using `ReactiveVaultTemplate`. However, Core **does not automatically ensure** every optional component is present at runtime.

| Level | Artifact / Component | Why |
| --- | --- | --- |
| **Required** | `org.springframework.vault:spring-vault-core` | `ReactiveVaultOperations`, `ReactiveVaultTemplate`, `ReactiveVaultClient`, reactive KV/Transit, auth |
| **Required for reactive client** | `org.springframework:spring-webflux` | `WebClient`, `ClientHttpConnector`, codecs, reactive request/response types |
| **Required transitively** | `io.projectreactor:reactor-core` and `org.reactivestreams:reactive-streams` | `Mono`, `Flux`, Reactive Streams; normally pulled in by WebFlux |
| **JSON for 4.x** | `tools.jackson.core:jackson-databind` (Jackson 3) | Reading/writing Vault JSON; Jackson is **not** pulled in transitively by Spring Vault Core |
| **HTTP transport** | JDK `HttpClient` **or** `io.projectreactor.netty:reactor-netty`, matching Apache/Jetty | Non-blocking network transport; **Reactor Netty is not mandatory** if choosing the JDK connector |
| **Publisher testing** | `io.projectreactor:reactor-test`, test scope | `StepVerifier`, `TestPublisher`, virtual time |
| **Real Vault testing** | `org.testcontainers:testcontainers-vault`, test scope | Starts a Vault test container with mounts/policies for integration tests |
| **App-dependent optional** | `spring-boot-starter-webflux` or Spring Cloud Vault starter | WebFlux/Boot auto-configuration or importing `vault://` into Environment; separate responsibility from Core |

### Separating Three Commonly Confused Roles

**Reactor Core** orchestrates `Mono`/`Flux` pipelines, yet **does not create an HTTP client on its own**. **Spring WebFlux** provides `WebClient`, codecs, and connector APIs; it **does not require running a web server** when used only as a client. **Reactor Netty** is one HTTP transport implementation choice, not a mandatory prerequisite of Reactive Streams. Adding `reactor-core` without `spring-webflux` still leaves you without the classes needed for `ReactiveVaultTemplate` infrastructure.

With Spring Boot, `spring-boot-starter-webflux` normally brings in WebFlux and Reactor Netty, which is convenient when the app also serves HTTP traffic via WebFlux. If you only want a Vault client inside another service, declaring WebFlux and the chosen connector may be leaner; inspect your actual application's auto-configuration.

**Do not mix generations:** Spring Vault 4.1.x requires Spring Framework 7.0.11+, while Spring Vault 3.x lines target Spring Framework 6.x. A dependency tree combining WebFlux 6.x with `spring-vault-core` 4.1.2 can fail with binary errors before a single request is sent.

Sources: [Spring Vault 4.1.2 – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html), [Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html).

## 3. Maven: Configuration for Spring Boot 4.1.x

Example POM for an **application that already has a Spring Boot parent**. The reference version set is Spring Boot **4.1.3** and Spring Vault **4.1.2**; Boot manages Spring Framework, WebFlux, Reactor, and Jackson 3 versions:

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
    <artifactId>reactive-vault-client-demo</artifactId>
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

        <!-- Provides WebClient, Reactor Core, and codecs -->
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-webflux</artifactId>
        </dependency>

        <!-- Spring Vault 4.x lets the app choose its JSON mapper -->
        <dependency>
            <groupId>tools.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </dependency>

        <dependency>
            <groupId>io.projectreactor</groupId>
            <artifactId>reactor-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

**This is a dependency example** and does not connect to Vault by itself. HTTP connector beans, TLS, `VaultTokenSupplier`/`ReactiveSessionManager`, roles, and policies must be configured by the application. Because JDK `HttpClient` is a supported option in Spring Vault, the POM above **does not strictly require** `reactor-netty` just to use the reactive API.

If using plain Spring Framework without a Boot BOM, manage **Spring Framework 7**, Reactor, Jackson 3, the connector, and companion dependencies together consistently. Never copy dependencies missing `<version>` into a POM without a BOM.

### When You Specifically Want Reactor Netty

Add the following transport choice to `dependencies` above:

```xml
<dependency>
    <groupId>io.projectreactor.netty</groupId>
    <artifactId>reactor-netty</artifactId>
    <!-- Version managed by the Boot/Reactor BOM -->
</dependency>
```

Simply having the JAR on the classpath **does not prove** the client is using Reactor Netty: verify the `ClientHttpConnector` selected or configured. Never add all transports (JDK, Netty, Jetty, Apache) at once assuming all of them are active.

## 4. Gradle Kotlin DSL: Version Management and Test Scope

Example Java application using Gradle native `platform` to import the Spring Boot BOM without needing a web server plugin:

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
    implementation("org.springframework:spring-webflux")
    implementation("tools.jackson.core:jackson-databind")

    testImplementation("io.projectreactor:reactor-test")
}
```

If you want Netty, add `implementation("io.projectreactor.netty:reactor-netty")` in the same `dependencies` block. If replacing `spring-webflux` with `spring-boot-starter-webflux`, inspect the dependency tree to avoid duplicate declarations; the starter brings additional Spring Boot application components.

With **other Gradle dependency management** approaches (Boot plugin, version catalogs, constraints, `io.spring.dependency-management`), standardize on one version source and inspect `runtimeClasspath`. In particular, keep `reactor-test` in **test scope**—never ship it to production runtime.

**Spring Cloud Vault starter is a separate track:** use it when loading KV secrets into Spring `Environment`/Config Data (`spring.config.import: "vault://"`). It requires a Spring Cloud BOM compatible with Spring Boot. The Cloud Vault starter **does not turn every Vault operation into a reactive API**; to call `Mono`/`Flux` directly, use `ReactiveVaultOperations` and configure reactive beans.

## 5. Which HTTP Connectors Are Truly Non-Blocking?

Spring Vault 4.1.2 provides `ClientHttpConnectorFactory` to construct a `ClientHttpConnector` from the available transports; JDK `HttpClient` is built in without extra JARs beyond the JDK. Other options:

| Connector | Sample Dependency | Suitable When |
| --- | --- | --- |
| **JDK reactive `HttpClient`** | Built into Java 17, no extra JAR | Simple clients, JVM truststore TLS, minimal tuning |
| **Reactor Netty** | `io.projectreactor.netty:reactor-netty` | App wants explicit control over Netty connection pools, event loops, TLS/timeouts |
| **Apache HTTP Components reactive** | `org.apache.httpcomponents.core5:httpcore5-reactive` | Organization standardizes on Apache reactive transport |
| **Jetty reactive** | `org.eclipse.jetty:jetty-reactive-httpclient` | Project uses Jetty reactive client with matching dependencies |

To **select a connector explicitly**, use the Spring Vault API rather than hoping classpath auto-detection picks what you expect.

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ClientHttpConnector;
import org.springframework.vault.client.ClientHttpConnectorFactory;
import org.springframework.vault.support.ClientOptions;
import org.springframework.vault.support.SslConfiguration;

ClientOptions options = new ClientOptions(
        Duration.ofSeconds(3), Duration.ofSeconds(12));

ClientHttpConnector connector = ClientHttpConnectorFactory.create(
        options, SslConfiguration.unconfigured());
```

This sets connect/read timeouts and lets the factory choose a transport **from present dependencies**. To force Reactor Netty when the right artifact is installed:

```java
ClientHttpConnector nettyConnector =
        ClientHttpConnectorFactory.ReactorNetty.usingReactorNetty(
                options, SslConfiguration.unconfigured());
```

These two Java blocks represent consecutive lines in the same method with imports and variables in scope. Never use `nettyConnector` unless Reactor Netty is installed. For factory-created clients, verify the transport through bean configuration and connectivity tests, not merely JAR presence.

**TLS/mTLS:** never disable hostname verification just to make tests pass. Configure trusted CAs, truststores, and client certificates as supported by your specific connector. Spring Vault 4.1 docs note that Vault's scoped `SslConfiguration` mechanism applies only when **Apache HttpComponents** is configured as documented; with JDK or Netty, verify the actual SSL context. When relying on the JVM default truststore, `SslConfiguration.unconfigured()` supplies no custom CA for the system.

Sources: [HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html), [ClientHttpConnectorFactory Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ClientHttpConnectorFactory.html).

## 6. Initializing `ReactiveVaultTemplate` with Session Management

In Spring Vault 4.1+, `ReactiveVaultTemplate` takes a `ReactiveVaultClient` and a `VaultTokenSupplier` (which `ReactiveSessionManager` implements). The bean example below illustrates wiring a client with an explicit endpoint and connector to a **reactive session manager configured elsewhere**:

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ClientHttpConnector;
import org.springframework.vault.authentication.ReactiveSessionManager;
import org.springframework.vault.client.ClientHttpConnectorFactory;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTemplate;
import org.springframework.vault.support.ClientOptions;
import org.springframework.vault.support.SslConfiguration;

@Configuration(proxyBeanMethods = false)
public class ReactiveVaultClientConfiguration {

    @Bean
    ReactiveVaultOperations reactiveVaultOperations(
            ReactiveSessionManager sessionManager) {

        ClientHttpConnector connector = ClientHttpConnectorFactory.create(
                new ClientOptions(Duration.ofSeconds(3), Duration.ofSeconds(12)),
                SslConfiguration.unconfigured());

        ReactiveVaultClient client = ReactiveVaultClient.builder()
                .endpoint(org.springframework.vault.client.VaultEndpoint.from(
                        java.net.URI.create("https://vault.internal.example:8200")))
                .clientConnector(connector)
                .build();

        return new ReactiveVaultTemplate(client, sessionManager);
    }
}
```

**Scope limitations of this example:** `vault.internal.example` is a placeholder hostname; you need real CA/TLS, DNS, Vault role/policy, and a **working `ReactiveSessionManager` bean**. This sample explicitly defines a `ReactiveVaultOperations` bean; if using `AbstractReactiveVaultConfiguration` or a starter that already creates `ReactiveVaultTemplate`, **do not define a competing bean for the same purpose**.

### 6.1. Letting Spring Vault Provide Reactive Infrastructure

`AbstractReactiveVaultConfiguration` is a built-in Spring support class. An application extending it provides `vaultEndpoint()` and `clientAuthentication()`, allowing the framework to create `ReactiveVaultClient`, `ReactiveVaultTemplate`, `ReactiveSessionManager`, and companion components. `ReactiveVaultClientCustomizer` beans can tune the builder when the configuration detects them. This suits applications wanting bean/session lifecycles managed by the Spring context.

**Not every `ClientAuthentication` is non-blocking.** Reactive configuration derives `VaultTokenSupplier` from authentication via `AuthenticationStepsFactory`; auth methods backed by cloud/IAM/metadata SDKs may contain blocking calls or lack matching reactive steps. Always verify the specific auth method (Kubernetes, JWT, AppRole, AWS, GCP) against documentation for your exact version.

### 6.2. The Session Manager Must Reuse Tokens

`ReactiveSessionManager` supplies tokens as `Mono<VaultToken>` via `getVaultToken()`. `ReactiveLifecycleAwareSessionManager` manages token acquisition and renewal/re-login, emits auth failure/expiration events, and revokes/cleans up the session when the Spring context closes. **Never re-login on every KV secret read**: that increases Vault load and exposes expiration/race conditions under concurrent requests.

Likewise, returning a `Mono` from a method that synchronously calls `VaultTemplate.read()` **does not make that call non-blocking**. Use `ReactiveVaultOperations` with a reactive connector and token supplier instead.

Sources: [AbstractReactiveVaultConfiguration Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html), [ReactiveLifecycleAwareSessionManager Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html).

## 7. Reading KV v2 with `Mono` and Handling Empty Results

Assume a KV v2 mount named `secret`, a readable secret path `orders/config`, and an injected `ReactiveVaultOperations`:

```java
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

public final class OrderConfigService {
    private final ReactiveVaultOperations vault;

    public OrderConfigService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<OrderConfig> load() {
        return vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/config", OrderConfig.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Required Vault config is missing")))
                .flatMap(response -> Mono.justOrEmpty(response.getData()))
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Vault config has no data")));
    }

    public record OrderConfig(String baseUrl, int retryLimit) { }
}
```

`ReactiveVaultKeyValueOperations.get(path, Class<T>)` returns `Mono<VaultResponseSupport<T>>`. When a secret is missing, the publisher can **complete empty**, so `switchIfEmpty` clearly expresses "required secret." On Vault auth/ACL or JSON conversion failures, the publisher emits `onError`; **never** attach `onErrorResume(e -> Mono.empty())` across all exceptions, as that turns a 403 or TLS failure into "secret not found" and masks security incidents.

KV v2 has an HTTP path like `secret/data/orders/config`; when calling the domain API `opsForKeyValue("secret", KV_2).get("orders/config")`, **do not** add `data/` to the path yourself. To target specific versions or CAS, inspect `opsForVersionedKeyValue`. None of this grants extra permissions: the token still needs `read` on the matching KV path.

**DTO note:** this example illustrates value types only; real applications must validate fields after deserialization. Jackson 3 is chosen intentionally for the Framework 7 stack; if Jackson is missing or a custom codec fails, the HTTPS connection may succeed while POJO mapping still fails.

## 8. Calling Transit and Specialized Endpoints

Reactive Spring Vault provides a Transit domain API. Example encrypting a value with Transit key `orders-key`:

```java
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;

class PaymentCipherService {
    private final ReactiveVaultOperations vault;

    PaymentCipherService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    Mono<String> encrypt(String plaintext) {
        return vault.opsForTransit("transit")
                .encrypt("orders-key", plaintext);
    }
}
```

`encrypt(String keyName, String plaintext)` returns `Mono<String>` holding the Vault-generated ciphertext; TLS, a valid token, and a Transit `update` policy are still required. Never log plaintext or sensitive ciphertext inside `doOnNext` callbacks for reactive debugging.

For Vault endpoints without a domain API, `ReactiveVaultClient` offers fluent HTTP:

```java
import reactor.core.publisher.Mono;
import org.springframework.vault.authentication.ReactiveSessionManager;
import org.springframework.vault.client.ReactiveVaultClient;
import org.springframework.vault.support.VaultResponse;

class RawSecretReader {
    private final ReactiveVaultClient client;
    private final ReactiveSessionManager sessionManager;

    RawSecretReader(ReactiveVaultClient client,
                    ReactiveSessionManager sessionManager) {
        this.client = client;
        this.sessionManager = sessionManager;
    }

    Mono<VaultResponse> read() {
        return sessionManager.getVaultToken()
                .flatMap(token -> client.get()
                        .path("secret/data/orders/config")
                        .token(token)
                        .retrieve()
                        .body());
    }
}
```

Here `body()` is a **`Mono<VaultResponse>`**, and the HTTP request runs when the publisher is subscribed. The fluent client reads the **KV v2 HTTP JSON response**, with nested `data` and metadata; if you only need the secret payload, prefer `ReactiveVaultOperations` as shown in Section 7. Never pass user-supplied absolute URIs or traversal strings into `path(...)`. Spring Vault 4.0.5/4.1.2 patched CVE-2026-41698 for secret paths, but applications must still validate path inputs.

## 9. Concurrency Limits, Timeouts, Retries, and Common Reactor Pitfalls

### 9.1. Non-Blocking Alone Does Not Guarantee Load Control

Each KV `Mono` typically returns one result. When processing many orders, avoid launching thousands of unbounded Vault requests via default `flatMap` or manual `subscribe()` inside loops. Enforce a **concurrency limit**, watch for 429/5xx errors, and consider TTL-bounded safe caching when many requests read the same value:

```java
Flux.fromIterable(orderIds)
    .flatMap(id -> fetchMetadataThenUseSecret(id), 8)
    .collectList();
```

This snippet illustrates Reactor orchestration only: `fetchMetadataThenUseSecret` and `orderIds` are application methods/data. A concurrency of 8 is illustrative and must be tuned to Vault capacity, latency, and pod count. Avoid re-fetching the same secret per request when short-term caching with explicit invalidation/rotation makes sense.

**Backpressure does not replace rate limits or concurrency limits.** Reactor can request fewer items from upstream, yet a pipeline with wide `flatMap` fan-outs and independent HTTP calls can still overwhelm Vault if left unbounded.

### 9.2. Layered Timeouts

Distinguish **HTTP connector timeouts** from **Reactor pipeline deadlines**:

- `ClientOptions`/connector configures transport connect/read timeouts, tuned to network infrastructure and Vault HA.
- `Mono.timeout(Duration)` imposes a deadline on the **entire chain**, potentially covering login wait, queueing, or other work; it does not fix a misconfigured TCP timeout.
- `retryWhen(Retry.backoff(...))` is only for **classified** transient errors. 401/403 requires checking auth/policy; 404 usually points to path/mount; never retry secret-writing POSTs or Transit/PKI without idempotency/CAS checks.
- `onErrorResume` must have explicit conditions (e.g., an authorized read-only fallback) and must never swallow every error into a default secret.

Do not set overly aggressive timeouts combined with unlimited retries: that amplifies load when Vault is degraded. Never put full requests/responses or token values into logs, metric tags, or traces.

### 9.3. Avoiding Event Loop Blocking

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| `vaultMono.block()` inside a WebFlux handler | Blocks the request thread; risks deadlocks and latency spikes | Return `Mono` from handler/service and let the framework subscribe |
| `Mono.just(blockingVaultTemplate.read(...))` | Synchronous call executes **immediately** before creating the Mono | Use `ReactiveVaultOperations`; if forced to wrap blocking code, isolate via `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` |
| Calling `subscribe()` in a service and returning `void` | Breaks error propagation, cancellation, deadlines, and tracing | Return the publisher to the caller; subscribe only at intentional boundaries |
| Running a blocking auth SDK inside `map` | Blocks the event loop even when Vault HTTP is reactive | Use auth with reactive steps; otherwise isolate blocking steps on an appropriate scheduler and test |
| `onErrorResume(err -> Mono.empty())` on all errors | Masks 403/TLS/JSON errors, making the app assume no secret exists | Classify errors and preserve `onError` for real failures |
| Unbounded `flatMap` | Triggers Vault request storms and 429/timeouts | Enforce concurrency limits, timeouts, and metrics |

### 9.4. Sessions and Leases Do Not Auto-Refresh Simply by Using `Mono`

**Tokens** must be issued and reused via `ReactiveSessionManager`; **dynamic credential leases** have their own lifecycle. A pipeline that reads a username/password via `Mono` once and feeds it into a connection pool will **not automatically update the pool's password** after Vault rotates credentials. Design credential/connection refresh, lease renewal, expiration handling, and outage tests explicitly.

Lifecycle/lease and PKI management APIs may run internal tasks or callbacks requiring separate threads. Do not infer from a caller receiving a `Mono` that **every** auth step, cloud SDK, scheduler, and rotation hook in the app is non-blocking.

## 10. Checking the Runtime Classpath and Testing Reactive Flows

### Maven

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

Look for at least `spring-vault-core`, `spring-webflux`, `reactor-core`, `reactive-streams`, `jackson-databind`, and the active connector. If using Spring Boot, verify what the BOM actually resolves rather than trusting versions written on direct dependencies alone.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webflux
./gradlew dependencyInsight --configuration runtimeClasspath --dependency reactor-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jackson-databind
```

On Windows, use `gradlew.bat`. When failures happen in CI/containers but pass on developer machines, inspect the JDK, packaged runtime dependencies, SSL truststore, and DNS inside the **actual container**.

### Testing Signal Streams with Reactor Test

`io.projectreactor:reactor-test` in `test` scope provides `StepVerifier`. Example verifying that a Transit encryption publisher emits properly formatted ciphertext and completes:

```java
import reactor.test.StepVerifier;
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultOperations;

class TransitIntegrationTest {
    private final ReactiveVaultOperations vault;

    // Assumes the test framework injects Vault and configures
    // transit/orders-key on the test Vault server.
    TransitIntegrationTest(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    @Test
    void encryptsWithTransit() {
        StepVerifier.create(vault.opsForTransit("transit")
                .encrypt("orders-key", "non-sensitive-test-payload"))
            .expectNextMatches(value -> value.startsWith("vault:v"))
            .verifyComplete();
    }
}
```

This is an **illustrative test method body**: for JUnit to execute it, configure the appropriate test engine/extension to instantiate the test class and inject `ReactiveVaultOperations`. Do not copy constructor injection verbatim without extension/constructor autowiring setup. This test has real integration value only when connected to a test Vault authorized for the key; mocks help test Reactor operators but do not verify TLS, auth, or policies.

For business-logic tests involving `Mono`/`Flux`, `StepVerifier` verifies `onNext`/`onComplete`/`onError` sequences. For time-dependent retry/timeout flows, use `StepVerifier.withVirtualTime(...)`, keeping in mind **virtual time does not replace network timeouts on the connector** nor make a real Vault respond faster.

If using Testcontainers Vault, declare `testImplementation("org.testcontainers:testcontainers-vault")` and manage versions with a matching Testcontainers BOM. Enable KV v2/Transit/PKI and create auth roles and policies **strictly in the test environment** to test happy paths alongside 403, 404, token expiration, retries, and zero secret leakage.

Sources: [Reactor Test – StepVerifier](https://docs.spring.io/projectreactor/reactor-core/docs/current/reference/html/#testing), [Testcontainers – Vault Module](https://java.testcontainers.org/modules/vault/).

## 11. Troubleshooting Table

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| `NoClassDefFoundError: WebClient` or `ClientHttpConnector` | Missing `spring-webflux` or wrong Spring generation | Runtime classpath, Framework 7 with Vault 4.1 |
| `ClassNotFoundException: Mono` / `Flux` | Reactor Core excluded or conflicting | Reactor and WebFlux dependency tree |
| JSON mapping/codec failure | Missing Jackson, mixed Jackson generations, wrong DTO | Jackson 3/2, WebClient codecs, response shape |
| No HTTP call made despite creating `Mono` | Publisher never subscribed, or network/connection failure | Subscription at framework boundary, safe logs, DNS/TLS |
| `block()` fails on event loop | Blocking API called inside a non-blocking thread | Return the publisher; replace synchronous `VaultTemplate` |
| `SSLHandshakeException` / `PKIX` | Wrong connector truststore or client cert | CA, hostname, mTLS, and actual connector |
| HTTP 401/403 | Auth, role, expired token, or Vault policy missing capability | `ReactiveSessionManager`, namespace, Vault ACLs |
| `Mono.empty()` when reading KV | Missing secret or domain API absent semantics | Mount/version/path; use `switchIfEmpty` intentionally |
| 429/5xx and timeouts under load | High concurrency, no request cap, Vault overloaded | `flatMap` concurrency, metrics, bounded backoff |
| Credentials rotate but old connections keep old password | Rotation/lease not propagated to client/pool | Token/lease lifecycle, datasource/client refresh |

## 12. Project Adoption Roadmap

A WebFlux service reading KV v2 configuration, encrypting a field via Transit, and running on Kubernetes can follow this sequence:

1. **Choose the version set:** Java 17+, Spring Framework 7.0.11+, Spring Vault 4.1.2. Declare Core + WebFlux + Jackson 3, and Reactor Netty **only if** choosing the Netty connector. Use the Spring Boot BOM if Boot-based.
2. **Configure HTTPS:** endpoint, CA/truststore, and timeouts. Select the connector explicitly, avoid wire logging, and verify inside a real pod.
3. **Set up workload auth:** ServiceAccount JWT / Kubernetes role with `ReactiveSessionManager`/`VaultTokenSupplier`; never hard-code root tokens or store tokens in static fields.
4. **Design Vault policies:** restrict `read` to required KV v2 paths and `update` to the matching Transit encrypt path. Never grant broad wildcards as a quick fix.
5. **Return `Mono`/`Flux`:** from services and WebFlux handlers, distinguish `Mono.empty()` from errors, and never call `subscribe()`/`block()` on the event loop.
6. **Bound concurrency, set timeouts,** and configure conditional retries; never log secrets, tokens, or Transit plaintext.
7. **Test** with `StepVerifier`, a Vault container, and production-like policies; confirm the app never keeps using expired credentials after rotation.
8. **Verify the dependency tree and security patches** before release. Spring published fixes for CVE-2026-41698 in Spring Vault 4.0.5 and 4.1.2 on 2026-11-19; still validate secret paths coming from external inputs.

**Key takeaway:** **`spring-vault-core` provides the reactive APIs**, **`spring-webflux` and Reactor provide `WebClient`/`Mono`/`Flux`**, **`ClientHttpConnector` performs non-blocking HTTP**, **Jackson handles JSON**, and **`ReactiveSessionManager` maintains tokens safely**. A reactive pipeline only pays off when I/O and critical callbacks avoid blocking the event loop while concurrency and secret lifecycles remain controlled.

### Official References

1. [Spring Vault 4.1.2 – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
2. [Spring Vault – Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
3. [Spring Vault – HTTP Client Support](https://docs.spring.io/spring-vault/reference/vault/client-support.html)
4. [Spring Vault – VaultClient and ReactiveVaultClient](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
5. [ReactiveVaultOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
6. [ReactiveVaultTemplate Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTemplate.html)
7. [ReactiveVaultClient Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.html)
8. [ReactiveVaultClient.Builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ReactiveVaultClient.Builder.html)
9. [ClientHttpConnectorFactory Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/ClientHttpConnectorFactory.html)
10. [AbstractReactiveVaultConfiguration Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html)
11. [ReactiveLifecycleAwareSessionManager Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ReactiveLifecycleAwareSessionManager.html)
12. [Reactor – Testing with StepVerifier](https://docs.spring.io/projectreactor/reactor-core/docs/current/reference/html/#testing)
13. [Testcontainers – Vault Module](https://java.testcontainers.org/modules/vault/)
14. [Spring Vault 4.0.5/4.1.2 – security fixes, 2026-11-19](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
