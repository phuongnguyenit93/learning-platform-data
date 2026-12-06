# Timing of Fetching Secrets Before Dependent Bean Creation

## 1. Problem: A Bean Needs a Password at Initialization Time

A Java Spring Boot application creates a `DataSource` or HTTP client at startup. The bean's constructor requires a password stored in **HashiCorp Vault**:

```java
public PaymentGatewayClient(String apiKey) {
    if (apiKey == null || apiKey.isBlank()) {
        throw new IllegalArgumentException("Missing API key");
    }
    // Initialize the client with the provided key.
}
```

If the application constructs the bean **before** loading the key from Vault, the bean can fail, initialize with an empty string, or pick up a wrong default value. This failure is frequently misdiagnosed as "Vault did not return the secret," when in fact Vault may return the exact data **just too late**.

The topic **"Timing of Fetching Secrets Before Dependent Bean Creation"** belongs to the **Configuration Sources** chapter of the **SPRING_VAULT** module. Spring Vault lets Java access Vault via `VaultTemplate`, while Spring Cloud Vault integrates secrets into Spring `Environment` so beans can use `@Value`, `@ConfigurationProperties`, and auto-configuration. Both must solve the **proper initialization ordering** problem.

**Objectives:**

- Distinguish **configuration source initialization time** from **dependent bean initialization time**.
- Understand the **Spring Boot ConfigData** phase and how `spring.config.import=vault://` loads secrets early.
- Know how to use `@VaultPropertySource` or register `VaultPropertySource` manually **before `refresh()`**.
- Identify the bootstrap boundary: calling Vault requires the endpoint, TLS trust, and workload identity **from outside Vault**.
- Avoid circular dependencies, missing placeholders, wrong PropertySource ordering, and dangerous config fallbacks.
- Test initialization order, fail-fast behavior, Vault outages, and the difference between startup secret fetching and runtime rotation.

**Key message:** secrets must be present in the proper `PropertySource`/`Environment` **before Spring resolves constructor arguments or binds configuration beans that need the secret**. Fetching a secret accurately after the bean has already been created cannot retroactively fix failed initialization.

## 2. Spring Boot Startup Timeline

A Spring Boot application using the **ConfigData API** passes through these high-level phases:

```mermaid
sequenceDiagram
    participant Boot as SpringApplication
    participant Config as ConfigData / Spring Cloud Vault
    participant Vault as Vault Server
    participant Ctx as ApplicationContext
    participant Bean as Secret-dependent Bean

    Boot->>Boot: Prepare initial Environment
    Boot->>Config: Process spring.config.import=vault://
    Config->>Vault: Authenticate workload and read secrets
    Vault-->>Config: PropertySources from KV / leased secrets
    Config-->>Boot: Append PropertySources
    Boot->>Ctx: Create ApplicationContext
    Ctx->>Ctx: Process config and bean definitions
    Ctx->>Bean: Resolve @Value / bind ConfigurationProperties
    Bean-->>Ctx: Bean receives configuration
    Ctx-->>Boot: Context refresh completes
```

This diagram shows only the **critical logical ordering**, not every internal Spring Boot hook. Per the Spring Cloud Vault documentation, **ConfigData is processed before the application's ApplicationContext is ready**; the infrastructure needed to call Vault during this phase must be bootstrapped separately.

| Phase | Component / example | Does the Vault secret need to be ready yet? |
| --- | --- | --- |
| **0 — Bootstrap infrastructure** | Reading `spring.config.import`, Vault URI, CA trust, authentication method | Needs information **to reach Vault**; cannot yet demand application secrets from Vault itself. |
| **1 — ConfigData resolution/loading** | `VaultConfigDataLoader` authenticates and reads Vault paths | **Yes**, if upcoming beans need keys from Vault. |
| **2 — Bean definition/configuration processing** | `@Configuration`, `@VaultPropertySource`, import registrars | Must register sources before dependent beans; some mechanisms have timing constraints. |
| **3 — Bean instantiation/injection** | `@Bean`, constructors, `@Value`, `@ConfigurationProperties` binding, auto-configured DataSource | **Keys must already resolve** if they are essential secrets. |
| **4 — Bean initialization** | `@PostConstruct`, `InitializingBean` | Too late to supply constructor arguments of already-created beans. |
| **5 — Application ready** | `ApplicationRunner`, `CommandLineRunner`, `ApplicationReadyEvent` | Too late for essential startup beans; use only for post-startup work. |

**Note:** `@VaultPropertySource` on `@Configuration` is processed while Spring configuration is registered, before regular beans consume properties; however, it is **not the same as ConfigData in the earliest phase**. Configuration properties read by Spring Boot before context refresh (such as certain `logging.*` or `spring.main.*` settings) should not depend on PropertySources added late during configuration class processing.

## 3. Data Layers and Initialization Invariants

```mermaid
flowchart TB
  A["Vault KV / Database secret"] --> B["VaultPropertySource / ConfigData"]
  B --> C["Spring Environment and precedence"]
  C --> D["Resolver / Binder"]
  D --> E["Bean @Value / ConfigurationProperties"]
  E --> F["DataSource / HTTP Client / SSLContext"]
  G["Vault endpoint, workload identity, CA trust"] --> B
  E -.->|"Cannot turn back time"| B
```

At the time a dependent bean is created, you should ensure:

1. **The source has been read:** path, mount, namespace, and profile are right, and Vault returned the expected keys.
2. **The source is attached to Environment:** even if Vault returned valid data, Spring cannot see it unless the source is registered.
3. **Keys resolve accurately:** they are not shadowed by identically named keys in higher-priority sources.
4. **Secrets have valid format:** non-empty strings, sufficient credential lifetime, and valid TLS material.
5. **No dangerous fallback sources exist:** a missing secret must never silently fall back to a hardcoded password or dev token.
6. **Beans are created only after these checks pass:** or else the application fails startup with a clear reason.

### Distinguishing "secret exists" from "bean uses secret"

| Check | What it proves | What it does NOT prove |
| --- | --- | --- |
| Vault API read succeeds on path | Vault can return the secret | Whether `Environment` sees the key yet. |
| `Environment.getProperty("payment.api-key")` returns a value | Configuration source resolved | Whether beans were created after loading; whether client credentials are valid. |
| `@Value` constructor receives a string | Dependency received a value | Whether permissions / format / TTL were validated. |
| HTTP client or pool constructs cleanly | Object exists | Whether downstream actually authenticates with the credential. |
| Test connection succeeds | Secret works at test time | Whether rotation works when the secret expires. |

This is why you must test **layer by layer**, rather than running `vault kv get` and assuming Spring initializes cleanly.

## 4. Preferred Approach on Spring Boot: Spring Cloud Vault ConfigData

Spring Boot 2.4+ supports the **ConfigData API**; Spring Cloud Vault 3.0+ integrates `vault://` to fetch property sources from Vault **before creating application beans**. With modern Spring Boot versions and compatible dependencies, this generally carries lower initialization-order risk than manually adding a property source inside a late-starting bean.

### 4.1. Adding a compatible starter

With Spring Boot/Spring Cloud, use **Spring Cloud dependency management (BOM)** and the starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-vault-config</artifactId>
</dependency>
```

This dependency snippet only shows the required artifact. Never pick random versions of Spring Boot, Spring Cloud, and Spring Vault; use your project's compatible BOM. If using Bean Validation such as `@NotBlank`, also include `spring-boot-starter-validation`.

### 4.2. Configuring an early-loaded Vault source

Suppose the `invoice-api` application runs **in Kubernetes** and already has a Vault Kubernetes auth role and matching service account. `application.yml` configuration:

```yaml
spring:
  application:
    name: invoice-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      fail-fast: true
      kubernetes:
        role: invoice-api
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: true
        backend: secret
```

With KV v2 mount `secret/`, Spring Cloud Vault derives the KV context from `spring.application.name` by default—here **`secret/invoice-api`** (along with profile-specific contexts when active profiles are used, per version/configuration). Logical data in Vault should contain example keys such as:

```json
{
  "payment.gateway.api-key": "<REDACTED_TEST_API_KEY>",
  "payment.gateway.base-url": "https://sandbox.gateway.example"
}
```

Step-by-step order:

1. Boot learns it must import `vault://` from local configuration.
2. Spring Cloud Vault uses **Vault URI + Kubernetes service account JWT** from the runtime environment to log in.
3. Vault returns KV data for the matching context; Spring Cloud Vault wraps it as a `PropertySource`.
4. When Boot creates a bean needing `payment.gateway.api-key`, the value is already in `Environment` provided the import succeeded and no higher-priority source shadowed it.
5. The bean receives configuration, or startup fails if the secret is missing and validation code requires input.

**Prerequisite:** the Kubernetes auth method and `invoice-api` role have already been configured by an administrator to bind the right service account/namespace and grant a Vault policy to read keys at the target path. The example cannot run successfully on a laptop just by copying YAML if no service account JWT is present.

**Never store** JWTs, Vault tokens, SecretIDs, or real passwords in `application.yml`. Only the URI, mount, auth method, role name, and non-secret bootstrap settings belong in configuration; still protect sensitive infrastructure details.

### 4.3. How does the secret bind into dependent beans?

Java 17+, Spring Boot 3.x example:

```java
import java.net.URI;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
        @NotBlank String apiKey,
        @NotNull URI baseUrl) {
}
```

Scanning and declaring the dependent bean:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
@ConfigurationPropertiesScan
public class InvoiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(InvoiceApplication.class, args);
    }

    @Bean
    PaymentGatewayClient paymentGatewayClient(
            PaymentGatewayProperties properties) {
        return new PaymentGatewayClient(
            properties.baseUrl(), properties.apiKey());
    }
}
```

In this example, `PaymentGatewayClient` is an application business class accepting a `URI` and a key; no third-party library constructor is assumed. When Spring instantiates the bean, `PaymentGatewayProperties` must bind and validate from `Environment`. If the key is missing, `@NotBlank` forces a failure instead of silently using an empty string.

**Two things to verify:**

- Importing the right Vault path while naming keys inconsistently (e.g., `payment.gateway.apiKey` differing from expected binding format) can prevent the binder from matching values.
- `@NotBlank` requires Bean Validation infrastructure and does not replace Vault permissions. Ensure `spring-boot-starter-validation` and a compatible Spring Cloud Vault BOM are present.

### 4.4. Explicit contexts and source ordering

Spring Cloud Vault also supports explicit contexts:

```yaml
spring:
  config:
    import: "vault:///team/invoice-api?prefix=invoice."
```

This **example explicitly selects a specific source** and applies a prefix; the context path must match the designed Vault path. If the secret has key `api-key` and prefix `invoice.`, the property name becomes `invoice.api-key`. Prefixes are prepended **verbatim**, so include a trailing dot if you want key separation.

Multiple `vault://` locations and other configuration sources can be combined, yet **precedence depends on import order and the actual property source hierarchy**. If the same key appears in multiple sources, inspect `Environment.getPropertySources()` to identify the winning source instead of guessing from filenames. Never log passwords or tokens to check precedence.

## 5. Fail-Fast and the Meaning of `optional:vault://`

**By default, a payment service or production database client should never initialize with missing credentials.** When a bean requires a secret to function, choose a **fail-closed / fail-startup** strategy.

Spring Cloud Vault provides `spring.cloud.vault.fail-fast`; setting it to `true` causes startup to fail when mandatory data cannot be fetched per client configuration.

Distinguish these scenarios:

| Scenario | Severity | Expected behavior |
| --- | --- | --- |
| Vault unreachable due to TLS/DNS/outage | Critical if secret is required | Fail startup or use bounded retries before marking the pod ready. |
| Workload auth fails with `403` | Critical | Never bypass permissions; fix identity/role/policy. |
| KV context returns `404` | May be skipped depending on ConfigData fail-fast | Validate keys with `@NotBlank` / `getRequiredProperty`; enforce clear fail-fast policy. |
| Context marked `optional:vault://` | Does not promise ignoring every error type | Per docs, `optional` relates to when Vault support is disabled; 404 cases have separate handling. |
| Key exists with wrong type | Critical for dependent beans | Binding/validation fails; never construct client with arbitrary values. |
| Property key collides with environment variable | Depends on precedence | Verify which source actually wins; do not treat "Vault was read" as sufficient. |

**Important note:** Spring Cloud Vault ConfigData handles `404` specially: a nonexistent context may be skipped even if `spring.config.import` omits `optional:`; the documentation instructs configuring **fail-fast** to stop startup when a required context is missing. Do not assume **merely omitting `optional:`** guarantees failure for every missing secret or path.

You can add a startup guard bean:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class PaymentSecretGuard {

    public PaymentSecretGuard(Environment environment) {
        String key = environment.getRequiredProperty(
            "payment.gateway.api-key");
        if (key.isBlank()) {
            throw new IllegalStateException(
                "Mandatory payment gateway configuration is empty");
        }
    }
}
```

A guard is an extra check running during bean creation, **not a substitute for ConfigData**. If another bean initializes before `PaymentSecretGuard` and consumes an invalid key, the damage is already done. It is better to validate inside the **dependent bean itself** or via typed configuration injected directly as its dependency.

## 6. Plain Spring Vault with `@VaultPropertySource`

If not using Spring Cloud Vault ConfigData, Spring Vault provides an annotation to feed secrets into `Environment`.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "secret/invoice-api",
    ignoreSecretNotFound = false
)
public class InvoiceVaultPropertyConfiguration {
}
```

This annotation uses `VaultTemplate` (default bean name `vaultTemplate`) to load the declared path and register a `PropertySource` while Spring processes `@Configuration`. Per Javadoc, `ignoreSecretNotFound` defaults to `true`, so for required secrets consider setting `false` or adding validation on dependent beans.

A dependent configuration class can read from `Environment`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class PaymentClientConfiguration {

    @Bean
    public PaymentGatewayClient paymentGatewayClient(Environment env) {
        String key = env.getRequiredProperty(
            "payment.gateway.api-key");
        String endpoint = env.getRequiredProperty(
            "payment.gateway.base-url");
        return new PaymentGatewayClient(
            java.net.URI.create(endpoint), key);
    }
}
```

When Spring processes configuration in the proper order, the source must be registered before beans needing the keys. `@VaultPropertySource` is convenient for plain Spring Vault apps, but keep in mind:

- **Vault infrastructure must already exist when the registrar processes the annotation**, including `VaultTemplate`, authentication, TLS/network, and secret read permissions.
- Ordering among multiple `@VaultPropertySource` annotations discovered via component scanning is **hard to control**; when property overrides matter, programmatic registration may be required.
- KV v2 paths in `@VaultPropertySource` **do not include `data/`** in the logical path (Spring Vault handles KV v2 differences internally).
- The annotation runs during context processing and **does not automatically replace ConfigData** for properties Boot reads very early.
- When integrating with Spring Vault 4.1.x, check `VaultTemplate`, bean dependencies, and configuration so no circular bean creation occurs.

### Anti-pattern: VaultTemplate's own secret comes from the very source it must open

Do not configure `VaultTemplate` to depend on `payment.gateway.api-key` if `@VaultPropertySource` must use **that same `VaultTemplate`** to load the key. The flow becomes:

```mermaid
flowchart LR
  A["Create VaultTemplate"] -->|"Needs property in Vault"| B["VaultPropertySource"]
  B -->|"Needs VaultTemplate to read secret"| A
```

This is a bootstrap circular dependency (chicken-and-egg). To break the cycle, obtain the **Vault endpoint, auth type, workload credentials, and TLS trust** from external configuration outside Vault first; only then load business secrets. **Never place Vault authentication keys solely inside the Vault path that those keys are needed to read.**

## 7. Plain Spring Vault: Registering PropertySource Before `refresh()`

The following Spring Vault 4.x and Spring Framework 6+ example illustrates **reading secrets early before dependent beans are created**.

Example setup: a **Vault Agent proxy** runs on the same host, listening on `http://127.0.0.1:8200`, configured with auto-auth and injecting tokens into Vault HTTP requests. Java **uses no static token** and access to the local endpoint is restricted.

```java
import java.net.URI;

import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.env.VaultPropertySource;

public final class EarlyVaultPropertyBootstrap {

    public static void main(String[] args) {

        VaultTemplate vault = new VaultTemplate(
            VaultEndpoint.from(
                URI.create("http://127.0.0.1:8200")));

        try (GenericApplicationContext context =
                 new GenericApplicationContext()) {

            // The VaultPropertySource constructor reads Vault IMMEDIATELY on creation.
            VaultPropertySource source =
                new VaultPropertySource(vault, "secret/invoice-api");

            MutablePropertySources sources =
                context.getEnvironment().getPropertySources();

            // Add before refresh so Environment already holds the keys when beans are created.
            sources.addFirst(source);

            context.registerBean(PaymentGatewayClient.class, () -> {
                String token = context.getEnvironment()
                    .getRequiredProperty("payment.gateway.api-key");
                String uri = context.getEnvironment()
                    .getRequiredProperty("payment.gateway.base-url");
                return new PaymentGatewayClient(
                    URI.create(uri), token);
            });

            context.refresh();
            PaymentGatewayClient client =
                context.getBean(PaymentGatewayClient.class);

            // Use client; never log tokens or secret contents.
        }
    }
}
```

`PaymentGatewayClient` is an application class with constructor `(URI, String)`; the example focuses on container ordering rather than concrete HTTP logic.

**Why this works:** `VaultPropertySource` loads data from Vault **inside its constructor** per Javadoc, and is added via `addFirst` before `context.refresh()`. When Spring registers/instantiates `PaymentGatewayClient`, `getRequiredProperty` can already resolve the keys.

**Limitation:** this fits when you manage the context/Vault infrastructure directly. In a Spring Boot project relying heavily on auto-configuration, creating a separate `GenericApplicationContext` and expecting configuration beans to appear in Boot's context is **wrong**: two distinct contexts do not share PropertySources automatically. In Spring Boot, prefer `spring.config.import=vault://` or a dedicated infrastructure hook designed to run before context refresh.

If writing a custom `EnvironmentPostProcessor` to read Vault early, carefully manage ordering, bootstrap clients, and TLS/identity without depending on beans that do not yet exist. Never try to pull `VaultTemplate` from `ApplicationContext` when the context does not even exist yet.

## 8. Approaches That Are Usually Too Late

### 8.1. `@PostConstruct` / `ApplicationReadyEvent`

```java
import jakarta.annotation.PostConstruct;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;

@Component
class LateVaultLoader {

    private final VaultOperations vaultOperations;

    LateVaultLoader(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    @PostConstruct
    void fetchTooLateForOtherConstructors() {
        // Even if Vault is callable here, another bean's constructor
        // may already have received missing configuration earlier.
        var response = vaultOperations.read("secret/data/invoice-api");
        // DO NOT use the result to silently mutate global state.
    }
}
```

This code is an **anti-pattern example**, not recommended configuration. `@PostConstruct` runs **after this bean initializes** and does not guarantee running before every other bean's constructor. `ApplicationRunner` / `ApplicationReadyEvent` fire **after refresh**, far too late to fix already-created beans.

### 8.2. `@DependsOn`, `@Order`, and `@Lazy`

- `@DependsOn("vaultTemplate")` only forces **bean creation order**; it does not prove a **PropertySource has loaded secrets**. Creating `VaultTemplate` does not mean every data path has been read.
- `@Order` is not a general mechanism for ordering all singleton instantiation or guaranteeing placeholder availability.
- `@Lazy` merely **delays when** a bean is created. It can mask startup failures or push errors onto the first user request. It does not guarantee secrets will load properly without an earlier hook.
- `@Bean(initMethod="...")`, constructor logging, or a post-startup scheduled job cannot fix values already injected into other singletons.

**The solution is handling loading at the proper configuration-loading layer**, not scattering arbitrary ordering annotations across business beans.

### 8.3. Reading Vault directly inside a bean constructor

```java
public PaymentService(VaultOperations vault) {
    // Discouraged pattern for startup configuration:
    // introduces network side effects during bean creation,
    // makes controlled fail-fast harder, and complicates ordering tests.
    var secret = vault.read("secret/data/invoice-api");
}
```

This may work in small apps, yet it couples bean creation to network calls, complicates retry/timeout handling, and easily forms cycles between `VaultOperations` and Vault-configured beans. When the goal is **PropertySources available before beans**, use ConfigData or early source registration instead of having every bean fetch secrets itself.

## 9. Bootstrap Identity: Which Secrets Must Exist Before Vault?

Logging into Vault **itself** requires details the system must supply before any business secrets can be read.

| Data | Recommended source | Should it live only inside Vault requiring itself to access? |
| --- | --- | --- |
| Vault HTTPS URI/port/namespace | Deployment config / cluster service discovery | No. |
| CA trust, TLS trust store | OS/JVM trust store or secret mounted **before bootstrap** | No. |
| Kubernetes service account JWT | Kubernetes projected service account token | No. |
| AWS IAM role/web identity | AWS credential provider, instance/pod workload identity | No. |
| AppRole RoleId/SecretId | Secure broker/wrapping/secret injection with bounded TTL | No, if it is the sole source and Vault is not yet reachable. |
| Business secrets (payment API key, DB credentials) | Vault KV/Database/PKI after authentication | Yes; these are what Vault is meant to deliver. |
| Vault client token after login | Issued by Vault, held by Spring Vault/session manager | Never hardcode in images or repositories. |

**Security boundary:** bootstrap parameters exist to **reach Vault**, whereas business secrets are governed by Vault policies. Allowing an application to fall back to loading everything from an uncontrolled local file risks leaking credentials or running dev configs in production.

## 10. PropertySource Precedence, Profiles, and Namespaces

A secret existing in Vault does not guarantee it wins during value resolution:

- `command-line arguments` and system properties follow Spring Boot precedence rules and can override ConfigData.
- A `PropertySource` inserted via `addFirst` has top priority at registration time, yet another source added later can still precede it.
- With multiple `@VaultPropertySource` classes found via component scanning, ordering can be hard to predict; when differences matter, manage order via `MutablePropertySources`.
- `spring.application.name` and active profiles influence KV paths selected by Spring Cloud Vault; wrong app names or profiles read the wrong context.
- With Vault Enterprise, namespaces alter how logical mounts/policies resolve; configure `spring.cloud.vault.namespace` and matching permissions accurately.
- Identically named keys in Vault and local config easily cause shadowing; choose clear key namespaces and avoid default passwords in production files.

### Checking source order without exposing secrets

In dev/test environments, you can print **PropertySource names** and a boolean indicating whether a key exists, **never printing values**:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class PropertySourceDiagnostics {

    public static void printPresence(
            ConfigurableEnvironment env, String requiredKey) {

        for (PropertySource<?> source : env.getPropertySources()) {
            boolean present = source.containsProperty(requiredKey);
            System.out.println(source.getName() + " -> present=" + present);
        }
    }
}
```

This snippet writes to console purely to inspect **source names / presence**; restrict even source names if they reveal internal paths and keep this disabled in production. Never expose unprotected `/actuator/env` or `/actuator/configprops`: endpoints can leak configuration metadata or secret origins even when sanitization is active.

## 11. Fetching Secrets Before Beans vs. Post-Startup Rotation

This lesson focuses on **initial secret fetching**. After beans are created, secrets can continue changing—for example:

- KV v2 gets a new version.
- Dynamic database credentials reach lease expiration and rotate.
- PKI certificates/private keys are re-issued.
- Vault login tokens reach TTL and re-authenticate.

**ConfigData loading early before beans does not mean `@Value` or `DataSource` automatically updates at runtime.** Already-created beans may retain a snapshot of old values; swapping credentials at runtime requires dedicated **refresh/rebind** or **resource replacement**, managing deadlines and readiness.

Separate the two questions:

| Question | Phase | Solution |
| --- | --- | --- |
| "How do newly created beans already have keys?" | **Startup** | ConfigData or PropertySource initialized before beans, fail-fast/validation. |
| "How do running beans use new keys?" | **Runtime** | Lease events/reload, refresh/rebind, or atomic client/pool swap. |

Never rely on a background `SecretLeaseContainer` as the sole way to supply credentials to startup beans if those beans **strictly need keys immediately**. Block initialization until initial data is ready, or construct resources asynchronously with readiness kept false until ready.

## 12. Testing Ordering Without a Real Vault

The Java 17+ / Spring Framework 6+ example below **reproduces the pre-`refresh()` rule** using a dummy PropertySource without real passwords.

```java
import java.util.Map;

import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.Environment;

public final class EarlyPropertySourceDemo {

    record GatewayClient(String apiKey) {
        GatewayClient {
            if (apiKey == null || apiKey.isBlank()) {
                throw new IllegalArgumentException("Missing API key");
            }
        }
    }

    @Configuration
    static class GatewayConfiguration {
        @Bean
        GatewayClient gatewayClient(Environment env) {
            return new GatewayClient(env.getRequiredProperty(
                "payment.gateway.api-key"));
        }
    }

    public static void main(String[] args) {

        try (AnnotationConfigApplicationContext ctx =
                 new AnnotationConfigApplicationContext()) {

            // Dummy secret registered BEFORE refresh / bean creation.
            ctx.getEnvironment().getPropertySources().addFirst(
                new MapPropertySource(
                    "fake-vault-config",
                    Map.of("payment.gateway.api-key", "test-only-key")));

            ctx.register(GatewayConfiguration.class);
            ctx.refresh();

            if (!"test-only-key".equals(
                    ctx.getBean(GatewayClient.class).apiKey())) {
                throw new AssertionError("Secret was not bound");
            }
        }
    }
}
```

Expected result: context refresh succeeds because the PropertySource already supplied `payment.gateway.api-key` when the bean was created. **Control check:** remove the `addFirst` line while leaving all other code unchanged; `getRequiredProperty` fails during bean creation. Adding the source **after `ctx.refresh()`** is too late to rescue the failed initialization.

This example proves **ordering**, not Vault authentication, leases, or permissions. To test real Vault flows, write integration tests with a dev/Testcontainers Vault and a dedicated auth role.

## 13. Integration Scenarios Against a Real Vault

Prepare a test Vault with KV v2 mount `secret/` and a role scoped to the workload; never use a root token for the application. Initialize logical KV path `invoice-api` containing `payment.gateway.api-key` and `payment.gateway.base-url` using appropriate admin tooling and dummy test credentials. With the Vault CLI:

```bash
# Run in a TEST environment; all values are dummy.
vault kv put -mount=secret invoice-api \
  payment.gateway.api-key="test-api-key" \
  payment.gateway.base-url="https://sandbox.gateway.example"

# Verify data with an authorized CLI session.
# Never send secret-bearing output to CI logs.
vault kv get -mount=secret invoice-api
```

**Note:** passing values inline on the command line is done here only because these are dummy keys; in production avoid placing real secrets in shell history or process arguments. Authentication settings in YAML must fit the real runtime environment; test with real workload identities or an equivalent Vault Agent test setup.

| Test case | Setup | What to verify |
| --- | --- | --- |
| A — Valid ConfigData | `spring.config.import=vault://`, valid path and permissions | `PaymentGatewayProperties` binds before `PaymentGatewayClient` initializes. |
| B — Missing import | Omit `spring.config.import` while keeping Spring Cloud Vault starter | Never assume KV loaded automatically; startup guard fails on missing key. |
| C — Missing key | Delete `payment.gateway.api-key` from test KV | `@NotBlank` / `getRequiredProperty` fails startup instead of using empty string. |
| D — Wrong role | Kubernetes role not bound to service account/namespace | Vault login is denied; dependent bean is never created. |
| E — Wrong policy | Role obtains Vault token without read on `secret/data/invoice-api` | Vault returns `403`; never falls back to hardcoded keys. |
| F — KV path 404 | Change app name or mount so path does not exist | Verify fail-fast/skip behavior; validation stops startup if required keys are missing. |
| G — Vault outage | Vault unreachable at startup | Per fail-fast policy, app never reports ready when secrets are required. |
| H — Wrong TLS | Untrusted CA or expired cert | Never disable verification; fix trust chain before bean creation. |
| I — Precedence | Define same key in a higher-priority source | Identify the exact winning source without logging values. |
| J — Wrong profile | Activate a profile differing from expected Vault context | Verify path/profile and fail if required secrets are absent. |
| K — Plain Spring Vault | Register `VaultPropertySource` before `refresh()` | Bean reads key from `Environment` at creation time. |
| L — Late loading | Fetch secret only inside `@PostConstruct` | Essential bean constructor fails earlier or captures wrong value. |
| M — Circular bootstrap | `VaultTemplate` needs a property only present in the source it loads | Context fails to initialize; separate bootstrap identity from app secrets. |
| N — Runtime rotation | New KV version/lease rotation after beans exist | Old bean does not auto-update; test refresh/resource replacement separately. |

### Measuring milestones in integration tests

```text
t0  SpringApplication starts
t1  ConfigData Vault loader begins auth and secret read
t2  Vault PropertySource is registered in Environment
t3  Spring begins creating dependent beans
t4  Beans and downstream clients are validated
t5  Application ready

Ordering requirement: t1 <= t2 < t3 <= t4 <= t5
```

This timeline captures **logical ordering**, not millisecond latency guarantees. Instrument using available lifecycle hooks, mock Vault APIs in unit tests, or Vault audit logs in tests—**never log credentials**.

## 14. Diagnosing Startup Failures by Phase

| Symptom | Likely failing phase | Resolution |
| --- | --- | --- |
| `Could not resolve placeholder` injecting `@Value` | Bean creation; key missing from Environment | Check `spring.config.import`, Vault path, source order, and key name. |
| `BindException` / validation failure | `@ConfigurationProperties` binding | Check key structure, data types, blank values, and validation rules. |
| `Connection refused` / DNS / TLS handshake | ConfigData loader or `VaultPropertySource` init | Check endpoint, network, trust store, and timeouts; keep TLS validation enabled. |
| Vault login `403` | Auth/bootstrap | Check workload identity, auth mount, role, and policies. |
| Secret read `403` after login | Vault secret path/policy | KV v2 policies need the API path `secret/data/...`. |
| Secret read `404` | Wrong mount/app name/profile or unprovisioned secret | Do not confuse with token errors; configure fail-fast and key guards. |
| Bean succeeds yet uses dev key | PropertySource overridden/fallback | Inspect precedence and remove dangerous default secrets. |
| Circular dependency creating `VaultTemplate` | Bootstrap source depends on `VaultTemplate` or business beans | Separate bootstrap infra; use ConfigData/Agent and external config. |
| Unusually slow startup | Auth/Vault latency, retries, and network timeouts | Measure time-to-config; set bounded timeouts and retries. |
| New secret in Vault yet old bean unchanged | Runtime refresh, not startup | Implement refresh/rebind or dedicated resource rotation. |
| App reports ready before testing downstream | Readiness lacks real validation | Verify essential service connectivity before serving traffic. |

Do not lump every startup failure under "secret not found." Separate **failed to load source**, **loaded source but failed to resolve key**, **bean validation failure**, and **downstream authentication failure**.

## 15. Security and Operations

- [ ] Choose **ConfigData** when using modern Spring Boot + Spring Cloud Vault and secrets are needed for startup beans.
- [ ] Put `spring.config.import` in a source read by Boot **before context refresh**.
- [ ] Supply endpoints, TLS trust, and workload identity from the bootstrap environment; avoid self-referential loops.
- [ ] Ensure Vault policies permit reading only the KV/Database/PKI paths actually required.
- [ ] **Fail startup** when critical secrets are missing; never accept empty keys or fall back to dev passwords.
- [ ] Validate `@ConfigurationProperties` / constructors; never defer validation to `ApplicationReadyEvent`.
- [ ] Control `PropertySource` precedence and key names, avoiding collisions across sources.
- [ ] Use `@VaultPropertySource(ignoreSecretNotFound=false)` when secrets are mandatory in plain Spring Vault setups.
- [ ] Test paths, profiles, permissions, TLS, outages, `BeanCreationException`, and 404 cases thoroughly.
- [ ] Never log Vault tokens, passwords, PEM keys, secret values, or ConfigData payloads.
- [ ] Manage **Vault token** and **dynamic secret lease** lifecycles independently; initial import does not guarantee runtime rotation.
- [ ] Secure Actuator endpoints, metrics, and traces; record only controlled source names and key presence/absence.

## 16. Self-Check Questions

1. Why does `spring.config.import=vault://` fit secrets needed immediately in a bean's `@Value` constructor?
2. Can `@PostConstruct` or `ApplicationReadyEvent` rescue a bean instantiation that already failed due to a missing key?
3. Why must Vault URI, CA trust, and workload identity be known **before** reading business secrets?
4. How do Spring Boot **ConfigData** and `@VaultPropertySource` differ in when they register sources?
5. Does `@VaultPropertySource` automatically guarantee override ordering across multiple component-scanned configuration classes?
6. When a Vault KV context returns 404, why is **omitting `optional:`** insufficient to ensure every missing secret fails startup?
7. In `EarlyPropertySourceDemo`, why does `getRequiredProperty` fail if the source is not added before `refresh()`?
8. What signals distinguish an authentication error (403), a binding error (`@NotBlank`), and a downstream client failure?
9. Why can a properly loaded property source still be shadowed by a value from a higher-priority source?
10. If a secret rotates after startup, what must happen for an already-created `DataSource` to use the new credentials?

**Key takeaway:** Dependent beans can initialize safely with Vault secrets only when **secrets are fetched, placed into the right `PropertySource`, and resolved before bean instantiation**. In modern Spring Boot, `spring.config.import=vault://` handles this early via ConfigData; in plain Spring Vault, `@VaultPropertySource` or programmatic registration must be set up before beans needing the secrets. Always separate **bootstrap configuration to reach Vault** from **business secrets fetched from Vault**, fail closed on missing keys, and handle post-startup rotation as a distinct problem.

## 17. References

- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html): warnings about bootstrap beans needing Vault data; registering `VaultPropertySource` and using `@VaultPropertySource`.
- [Spring Vault Javadoc — VaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html): constructor loads properties from Vault immediately upon source creation.
- [Spring Vault Javadoc — @VaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html): `ignoreSecretNotFound`, `vaultTemplateRef`, source ordering, and default renewal.
- [Spring Cloud Vault — ConfigData API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html): `vault://`, explicit contexts, `optional:`, and bootstrap infrastructure.
- [Spring Cloud Vault — Authentication methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): Kubernetes auth configuration and workload credentials.
- [Spring Cloud Vault — Advanced topics / Fail Fast](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html): `spring.cloud.vault.fail-fast` and Vault connectivity.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property source ordering and limitations of late-registered `@PropertySource`.
- [Spring Boot — ConfigurationProperties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): type-safe binding and validation.
- [HashiCorp Vault — KV Version 2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): secret paths, versions, and policies.
- [HashiCorp Vault — Auth methods](https://developer.hashicorp.com/vault/docs/auth): workload identity, policies, tokens, and authorization.
