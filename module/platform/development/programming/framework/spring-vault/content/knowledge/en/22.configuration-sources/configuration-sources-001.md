# VaultPropertySource and Spring Environment

In a Java application using **Spring Vault** to access **HashiCorp Vault**, configuration is typically pulled from many places: `application.yml` files, environment variables, system properties, command-line arguments, and secrets stored in Vault. **Spring `Environment`** unifies these sources into an ordered chain of `PropertySource` instances with precedence. **`VaultPropertySource`** is the bridge that lets Spring read key/value pairs stored in Vault via `VaultTemplate` and place them into that configuration lookup chain.

This lesson belongs to the **Configuration Sources** chapter and explains how KV data becomes Spring properties, how to choose precedence order, how to use `@VaultPropertySource` and the programmatic registration API, how Spring Vault differs from Spring Cloud Vault Config Data, and how to handle bootstrap, rotation, least-privilege policies, and integration testing. These rules matter when an application simultaneously uses KV secrets, tokens/leases, Transit encryption, and PKI.

## 1. Why do we need VaultPropertySource?

Suppose `orders-api` needs the following values:

~~~properties
app.mode=staging
http.timeout=3000
database.password=<secret-provided-by-vault>
~~~

Putting passwords into a repository or container image creates multiple copies that are hard to control. Conversely, having every component in the application call `VaultTemplate.read(...)` directly and parse key/value pairs couples business code to Vault's format, makes precedence hard to enforce, and makes it difficult to configure Spring beans that expect properties from `Environment`.

`VaultPropertySource` brings those values into the proper Spring abstraction:

~~~mermaid
flowchart LR
    A["Vault KV<br/>secret/orders-api"] --> B["VaultTemplate / VaultOperations"]
    B --> C["VaultPropertySource"]
    C --> D["MutablePropertySources<br/>in Spring Environment"]
    E["application.yml / env / system properties"] --> D
    D --> F["getProperty / @Value / Bean binding"]
    F --> G["HTTP client / DataSource / feature config"]
~~~

The main benefit is that components use **property names**, not Vault endpoint names. However, loading data into `Environment` **does not automatically guarantee that all consumers receive new configuration when Vault changes**. How beans are created and hold values determines whether updated data is reapplied.

### Core concepts

| Concept | Role | Common misconception |
| --- | --- | --- |
| `Environment` | API for querying properties and profiles of a Spring application. | Not responsible for issuing tokens or managing leases. |
| `PropertySource<?>` | A source of values by key, with a name and an order in the lookup chain. | Multiple sources can contain the same key. |
| `ConfigurableEnvironment` | Allows manipulating the `PropertySource` chain. | Changing the order affects which value is selected. |
| `MutablePropertySources` | APIs `addFirst`, `addLast`, `addBefore`, `addAfter`, `replace`, `remove`. | `addFirst` gives highest priority within the current set. |
| `VaultTemplate` / `VaultOperations` | Authenticated client calling Vault over HTTP/TLS. | Does not automatically create a `VaultPropertySource` bean in every setup. |
| `VaultPropertySource` (class) | Reads a Vault secret path and exposes it as Spring properties. | Reading/providing data is different from `SessionManager` token renewal. |
| `@VaultPropertySource` (annotation) | Declaratively registers a source on a `@Configuration` class. | Precedence across multiple annotations can be hard to predict. |
| `LeaseAwareVaultPropertySource` | A property source that receives updates from `SecretLeaseContainer`. | A property source change does not guarantee consumer beans are updated. |

The names match, yet they belong to **two different Java packages**:

- Class: `org.springframework.vault.core.env.VaultPropertySource`.
- Annotation: `org.springframework.vault.annotation.VaultPropertySource`.

For `@VaultPropertySource`, Spring Vault also uses annotation registration components to add sources into `Environment` during context configuration.

## 2. How does Spring Environment look up a property?

When calling:

~~~java
String mode = environment.getProperty("app.mode");
~~~

Spring traverses the `PropertySource` entries in `Environment` in **current precedence order**. The first source providing a matching key determines the value returned. If no key is present, `getProperty` can return `null`; `getRequiredProperty` throws an exception when a required key does not exist.

As an illustration, suppose the source order has been deliberately arranged as follows:

| Search order | PropertySource | `app.mode` | `http.timeout` |
| --- | --- | --- | --- |
| 1 – highest | `vaultOrders` | `production` | Absent |
| 2 | `operatorOverrides` | `staging` | `2000` |
| 3 | `applicationConfig` | `local` | `3000` |

Result:

~~~text
environment.getProperty("app.mode")      -> "production"
environment.getProperty("http.timeout")  -> "2000"
~~~

The first source only wins **for the keys it actually contains**; remaining keys continue to be searched in later sources. This is an example of manually arranged ordering, **not a claim that Spring Boot by default always prioritizes Vault over command-line arguments or environment variables**. With Spring Boot, Config Data, profiles, command-line arguments, environment variables, and other mechanisms all participate in the final order.

### Rules for handling duplicate keys

Do not decide precedence by guesswork. Before choosing `addFirst` or configuring imports, determine:

1. Should environment variables or command-line arguments be allowed to **override** secrets from Vault?
2. Are there keys that must **only come from Vault**, avoiding fallback to stale test values?
3. Which keys are ordinary, non-sensitive configuration that can live in `application.yml`?
4. What is the emergency behavior when Vault is temporarily unavailable: fail-fast or use bounded values? If falling back, who governs its lifecycle and alerting?
5. Are there multiple sources from the same Vault mount/profile leading to duplicate property names?

For passwords or sensitive signing material, letting an uncontrolled source override Vault can leak secrets or connect to the wrong environment. For non-sensitive feature flags or timeouts, environment overrides can be a reasonable operational requirement.

## 3. Preparing secrets in Vault KV

This example uses KV version 2 mounted at `secret/`. To separate configuration demos from sensitive data, you can write non-password keys:

~~~bash
# In a test Vault with appropriate auth/policy:
vault kv put -mount=secret orders-api \
  app.mode=staging \
  http.timeout=3000 \
  feature.checkout=true

# Verify by logical KV name:
vault kv get -mount=secret orders-api
~~~

The `vault kv get` command prints the data; only use it in test environments or with non-sensitive data. If a real secret contains a password, do not print the entire response into logs, shared terminals, CI artifacts, or screenshots.

The logical data stored by Vault may look like this:

~~~json
{
  "app.mode": "staging",
  "http.timeout": "3000",
  "feature.checkout": "true"
}
~~~

The logical secret path is `secret/orders-api`. With KV v2, the actual HTTP API may go through `/v1/secret/data/orders-api`, but the Spring Vault documentation explicitly states that when using `@VaultPropertySource` with versioned KV, **do not include the `data/` segment in the annotation path**. Spring Vault resolves the mount/engine version when processing the property source. To call `VaultTemplate.opsForKeyValue(..., KV_2)` directly, the client also provides a dedicated abstraction for KV v2.

### Nested documents and property names

If a secret map contains:

~~~json
{
  "database": {
    "pool": {
      "max-size": 8
    }
  },
  "app.mode": "staging"
}
~~~

`VaultPropertySource` can flatten structures into dotted keys such as `database.pool.max-size` alongside `app.mode`. Type mapping, dots, hyphens, and consumer type conversion should be tested with concrete data; do not assume every nested YAML/JSON object or list automatically matches every Spring Boot configuration property.

## 4. Registering VaultPropertySource in Java code

The programmatic approach provides direct control over source names and precedence order. The example below assumes the application **already has a valid `VaultOperations`**, authenticated using a workload identity and verifying Vault's TLS:

~~~java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.env.VaultPropertySource;

public final class VaultSourceRegistration {

    private VaultSourceRegistration() {}

    public static void register(
            ConfigurableEnvironment environment,
            VaultOperations vaultOperations) {

        VaultPropertySource vaultSource =
                new VaultPropertySource(
                        "vaultOrders",
                        vaultOperations,
                        "secret/orders-api"
                );

        MutablePropertySources sources = environment.getPropertySources();

        // Intentionally prioritize Vault for keys present in this source.
        sources.addFirst(vaultSource);
    }
}
~~~

After registration and before consumers read properties:

~~~java
String mode = environment.getRequiredProperty("app.mode");

Integer timeoutMillis =
        environment.getRequiredProperty("http.timeout", Integer.class);
~~~

With the sample data, `mode` is `staging` and `timeoutMillis` is `3000` if no higher-priority source overrides them. `getRequiredProperty(key, type)` uses `Environment`'s type conversion mechanism; if the value cannot be converted to an integer, the consumer must handle the configuration error rather than silently using a wrong timeout.

**Important note on timing:** the `VaultPropertySource` constructor reads data from Vault upon instantiation. Therefore, `register(...)` must be called during bootstrap **before beans that need the properties are constructed**. Calling it after beans have been created and resolved `@Value` will not retroactively update already-injected fields. The example above is a **registration helper**, not a complete Spring Boot initializer: in practice, you need to design a place where the Vault client can be created before the context needs the secrets.

### addFirst, addLast, and relative positioning

~~~java
MutablePropertySources sources = environment.getPropertySources();

sources.addFirst(vaultSource);     // this source has highest priority at call time
// Or:
// sources.addLast(vaultSource);   // fallback after existing sources
// sources.addBefore("knownSourceName", vaultSource);
// sources.addAfter("knownSourceName", vaultSource);
~~~

These choices are mutually exclusive for a single addition, not executed simultaneously. When using `addBefore`/`addAfter`, the target source name must **exist in the actual Environment**. Inspect the list of source names before applying and write tests for the chosen ordering.

When replacing a source:

~~~java
sources.replace("vaultOrders", refreshedSource);
~~~

`refreshedSource` is a validly constructed `PropertySource`. `replace` swaps the entry in the lookup chain, but **does not automatically reinitialize beans** that already consumed the old value. You should not use repeated source rebuilding as a dynamic credential rotation mechanism when `SecretLeaseContainer`/`ManagedSecret` are available for that purpose.

## 5. Declaring @VaultPropertySource on @Configuration

For annotation-configured Spring applications, a more concise option is:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration(proxyBeanMethods = false)
@VaultPropertySource(
        value = "secret/orders-api",
        propertyNamePrefix = "orders.",
        ignoreSecretNotFound = false
)
public class OrdersVaultPropertiesConfig {

    @Bean
    OrdersSettings ordersSettings(Environment environment) {
        String mode = environment.getRequiredProperty("orders.app.mode");
        int timeout = environment.getRequiredProperty(
                "orders.http.timeout", Integer.class);
        return new OrdersSettings(mode, timeout);
    }

    public record OrdersSettings(String mode, int timeoutMillis) {}
}
~~~

The `app.mode` and `http.timeout` properties are exposed in `Environment` with the `orders.` prefix, so the code reads `orders.app.mode` and `orders.http.timeout`. Prefixes are useful when multiple secret groups share key names such as `username`, `password`, and `url`.

**Execution prerequisites:** Spring must have a valid `VaultTemplate` bean (by default the annotation looks for a bean named `vaultTemplate`), and the sources used to build the Vault client must already be available before annotation processing runs. Java `record` requires a compatible Java version. This snippet assumes Spring Vault/Context is already configured; simply adding the annotation without Vault connectivity will not be sufficient to run.

### Notable annotation attributes

| Attribute | Purpose | Default/notes |
| --- | --- | --- |
| `value` | One or more Vault secret paths. | Required; each path becomes a source. |
| `propertyNamePrefix` | Prefix applied to all keys retrieved from the source. | Empty string if omitted. |
| `vaultTemplateRef` | Bean name of the `VaultTemplate` to use. | `vaultTemplate`. |
| `ignoreSecretNotFound` | Whether missing secrets are ignored. | `true` per Javadoc; consider setting `false` for required config. |
| `renewal` | Lease management mode for the read secret. | `VaultPropertySource.Renewal.OFF`. |

Because `ignoreSecretNotFound=true` can leave a source empty when a path is missing, **do not rely on that silence to skip required production secrets**. Set `ignoreSecretNotFound=false` when the system must fail-fast if the source does not exist; note that network, authentication, and policy errors also need to be classified separately.

### Selecting a different VaultTemplate

~~~java
@Configuration
@VaultPropertySource(
        value = "secret/orders-api",
        vaultTemplateRef = "ordersVaultTemplate",
        ignoreSecretNotFound = false
)
class CustomVaultTemplateConfig {
    // ordersVaultTemplate must be a validly configured VaultTemplate bean.
}
~~~

This configuration is used when an application has multiple Vault clients targeting different mounts/namespaces or endpoints. Using multiple clients requires managing separate roles/policies, TLS, and sessions; do not reuse a single broad-privilege Vault token for every source just for convenience.

## 6. Placeholders in secret paths and bootstrap dependencies

`@VaultPropertySource` supports placeholders in paths, resolved from **already-registered property sources**:

~~~java
@Configuration
@VaultPropertySource(
        value = "secret/${spring.application.name:orders-api}",
        propertyNamePrefix = "appVault."
)
class VaultPathByApplicationName {
}
~~~

If `spring.application.name=payments-api` is present in `Environment` when the annotation is processed, the path can resolve to `secret/payments-api`. If missing, the fallback value in this example is `orders-api`. A placeholder without a default value that cannot be resolved will fail.

Do not use a path placeholder that depends on a key **that can only come from the very Vault property source being created**. That creates a bootstrap circular dependency:

~~~mermaid
flowchart TD
    A["Need URI/auth and secret path to create VaultTemplate"] --> B["Need to read VaultPropertySource"]
    B --> C{"Are URI/auth/path available from existing sources?"}
    C -- "Yes" --> D["Create VaultTemplate, read secret, register source"]
    C -- "No: only inside the Vault source being read" --> E["Bootstrap circular dependency / startup failure"]
~~~

Minimum bootstrap information must come from independent, protected sources: Vault URI, CA/truststore, workload authentication method, auth mount/role, path to read, and basic timeouts. On Kubernetes, the service account JWT can come from a mounted volume; on GCE, identity comes from the metadata server. You should never put a Vault root token or password into the repository to solve bootstrap.

### Interaction with @Value and @ConfigurationProperties

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class CheckoutSettings {
    private final boolean enabled;

    public CheckoutSettings(@Value("${orders.feature.checkout:false}") boolean enabled) {
        this.enabled = enabled;
    }

    public boolean enabled() {
        return enabled;
    }
}
~~~

This example reads the value **only when the bean is created**. If the Vault secret changes later, `enabled` is a `final` field and will not change automatically. Similarly, `@ConfigurationProperties` binds to beans according to the binder's lifecycle; do not assume every `Environment` update automatically triggers rebinding.

If you need to observe the current value, you can call `environment.getProperty(...)` at point of use. However, reading a new property **still does not guarantee** that a JDBC pool, TLS `SSLContext`, or HTTP client replaces credentials loaded at startup; an appropriate reload/reconfiguration mechanism is required.

## 7. Precedence order of @VaultPropertySource

When there are multiple `@VaultPropertySource` annotations or multiple `@Configuration` classes discovered via component scanning, the order in which sources are added may not be predictable enough to rely on for override policies. The Spring Vault documentation itself recommends using the programmatic `PropertySource` API when strict ordering control is needed.

Example with two sources:

~~~java
@Configuration
@VaultPropertySource(
        value = {
                "secret/orders-api",
                "secret/orders-api/region-apac"
        },
        propertyNamePrefix = "orders."
)
class RegionalProperties {
}
~~~

Each path is added as a source, and paths within the same annotation are registered in the declared order. However, when combining multiple `@Configuration` classes, Config Data sources, and Spring Boot overrides, inspect `Environment` at runtime to verify **which source actually wins for each key**. Never assume absolute priority based solely on folder names or declaration order in code.

### How to inspect without leaking values

You can log `PropertySource` names in order to aid operations:

~~~java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class PropertySourceDiagnostics {

    public static void printSourceNames(ConfigurableEnvironment environment) {
        for (PropertySource<?> source : environment.getPropertySources()) {
            System.out.println(source.getName());
        }
    }
}
~~~

This snippet prints **only source names**, not keys or values. In real systems, path names themselves can sometimes reveal internal details; filter them before writing to public logs. Never call `environment.getProperty("database.password")` and log the value to see which source won. For sensitive keys, use dummy test values or authorized internal tools that display only "present/absent/source".

## 8. How does Spring Vault differ from Spring Cloud Vault Config Data?

Both approaches bring Vault data into `Environment`, but at different levels of automation.

| Criterion | Spring Vault `VaultPropertySource` | Spring Cloud Vault Config Data |
| --- | --- | --- |
| Library/role | `spring-vault-core` with Spring context; declared explicitly via class or annotation. | Spring Cloud Vault integrating with the Spring Boot Config Data API. |
| Typical declaration | `@VaultPropertySource("secret/orders-api")`. | `spring.config.import: "vault://"`. |
| Path selection | Explicitly lists each path, with placeholders and prefixes. | Context paths configured by application/profile/backends or contextual imports. |
| Ordering | Follows `MutablePropertySources` and annotation registration. | Follows Config Data/import/order and Spring Boot configuration rules. |
| Bootstrap | Needs `VaultTemplate`/auth ready when the source is initialized. | Spring Cloud Vault provides integrated bootstrapping, still needing initial URI/auth/CA. |
| Token/lease | Uses session configuration and the property source's renewal mode. | Spring Cloud Vault provides integrated lifecycle/session/secret management per version/config. |
| Best fit | Applications wanting intentional source control using Spring Vault directly. | Boot applications needing Vault configuration early during startup. |

Example `application.yml` for a **Spring Boot + Spring Cloud Vault** application (without also declaring `@VaultPropertySource` for the same path):

~~~yaml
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
        role: orders-api
      kv:
        enabled: true
        backend: secret
        application-name: orders-api
~~~

In Spring Cloud Vault versions supporting Spring Boot Config Data, `vault://` imports enabled sources; default contexts typically include application name and profiles (depending on configuration). If you want to import a specific path, Spring Cloud Vault supports contextual locations according to the corresponding version's documentation.

**Do not assume `spring.config.import` is a feature of `spring-vault-core`.** It is handled by Spring Boot together with the Spring Cloud Vault integration. If your project lacks the appropriate Spring Cloud Vault dependency, merely writing `vault://` will not create a `VaultPropertySource`.

## 9. Renewal, KV changes, and updating values in Environment

### 9.1. Standard VaultPropertySource

The `VaultPropertySource` class loads data upon initialization and serves keys through `getProperty(...)`. Do not assume that every `getProperty` call opens a new HTTP request to Vault. For configuration that rarely changes, startup loading can be appropriate.

If an administrator writes a new KV version, **beans that already received the old value** via `@Value` or binding will not rotate automatically. You must decide whether to implement a config refresh and bean rebinding mechanism. With KV v2, `@VaultPropertySource` uses the logical path without `data/` to read the active version at read time.

### 9.2. LeaseAwareVaultPropertySource

`LeaseAwareVaultPropertySource` integrates with `SecretLeaseContainer` and `RequestedSecret`. Source values can be updated on a background thread when a secret lease is renewed/rotated and removed when expired or revoked. This is a change **at the property source level**, not a guarantee that every open connection pool swaps credentials.

The annotation supports three values for the `renewal` attribute:

| Value | Meaning |
| --- | --- |
| `VaultPropertySource.Renewal.OFF` | Does not automatically renew leases; default. |
| `VaultPropertySource.Renewal.RENEW` | Periodically attempts to renew the lease per server conditions. |
| `VaultPropertySource.Renewal.ROTATE` | Renews when appropriate and requests a new secret when the old lease expires. |

Example fetching dynamic database credentials with Spring Vault:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;
import org.springframework.vault.annotation.VaultPropertySource.Renewal;

@Configuration
@VaultPropertySource(
        value = "database/creds/orders-reader",
        propertyNamePrefix = "ordersDb.",
        renewal = Renewal.ROTATE,
        ignoreSecretNotFound = false
)
class RotatingDatabaseCredentialSource {
}
~~~

Assuming the engine returns `username` and `password`, the property names are `ordersDb.username` and `ordersDb.password`. On rotation, the property source data may change, **however** `@Value` already injected into a singleton field or a `DataSource` holding the old password will not automatically switch to the new account. For applications needing runtime credential rotation, design consumers around events/callbacks such as `ManagedSecret` (Spring Vault 4.1+) or dedicated pool-update mechanisms.

### 9.3. Do not confuse dynamic secret leases with KV versions

| Source | How it changes | Notes |
| --- | --- | --- |
| KV v2 static secret | Writing a new version at the path. | Does not issue dynamic leases by default; requires a refresh/reload strategy. |
| Database dynamic credentials | Has `lease_id`/`lease_duration`, renewable or rotatable. | Pool must replace user/password and connections when the old account expires. |
| Vault client token | Renewed/re-authenticated via `SessionManager`. | Renewing the token does not automatically refresh configuration sources. |
| Transit key | Key rotated inside the Transit engine by policy. | Do not load Transit key material into `Environment` for encryption. |
| PKI certificate/private key | Issued/rotated and TLS consumer reloaded. | String properties in `Environment` do not replace keystores, CSRs, or `SSLContext`. |

## 10. Policies, permissions, and configuration data security

Example minimal policy when an application only reads `orders-api` from KV v2:

~~~hcl
path "secret/data/orders-api" {
  capabilities = ["read"]
}
~~~

With Vault KV v2, the **policy/API** path contains `data` whereas the **logical secret** path passed to `@VaultPropertySource` is `secret/orders-api`. Distinguish the two paths to avoid `403` errors.

In addition to reading the secret, Spring Vault may need to detect mount/version metadata via `sys/internal/ui/mounts/...`. If the application is denied during mount discovery, inspect filtered audit logs/responses and grant policies for the specific API paths actually required; never grant `sys/*` or `secret/*` indiscriminately just to make errors go away.

### Potential leak points

- `Environment` can be queried by beans, diagnostics, and test helpers. Do not print all properties or `@ConfigurationProperties` objects containing secrets.
- Spring Boot Actuator `/env`, `/configprops`, debug endpoints, and error payloads need strict access control and masking policies. Do not treat automatic masking as the sole safeguard.
- Do not place Vault tokens, workload JWTs, or private keys into property sources when dedicated, safer credential-handling mechanisms exist.
- Scope roles/policies by service and environment. Never use root tokens in applications or CI/CD pipelines.
- When a secret is rotated, check for stale copies in the JVM heap, logs, caches, pools, and temp files; deleting a KV version does not automatically revoke already-copied credentials.
- Protect Vault HTTPS with a valid CA/truststore; never disable certificate or hostname verification just to make property reading succeed.

**Data principle:** a secret placed into `Environment` can be distributed to many consumers in the process. Import only the values required and restrict which components can view, use, or log them.

## 11. Common failure scenarios

| Symptom | Possible cause | Targeted check |
| --- | --- | --- |
| `getProperty("orders.app.mode")` returns null | Wrong prefix, wrong path, source not registered, or missing key. | Check source name, `propertyNamePrefix`, KV key, and initialization order. |
| Application startup fails due to missing `vaultTemplate` bean | `@VaultPropertySource` looks for the default template bean which is absent. | Check bean name, `VaultTemplate` configuration, and `vaultTemplateRef`. |
| Vault returns `403` when loading source | Insufficient token permissions, wrong KV v2 path, or mount discovery denied. | Check auth role, `secret/data/...` policy, API path, and audit logs. |
| Vault returns `404` | Secret path does not exist, wrong mount, or engine not enabled. | Check logical KV path, KV v1/v2, and `ignoreSecretNotFound`. |
| Vault times out or TLS handshake fails | DNS, network, CA/SAN certificate, or HTTP client issue. | Check `VaultTemplate` URI/truststore and the Java root cause. |
| Property from `application.yml` overrides Vault | Precedence/import order differs from expectations. | Inspect `MutablePropertySources` order using a duplicate test key with dummy values. |
| Annotation path contains `data/` for KV v2 | Confusing API path with logical path. | Remove `data/` in `@VaultPropertySource` per Spring Vault docs. |
| KV changes but `@Value` remains stale | Bean injected the value at creation time. | Design refresh/rebind or read `Environment` on use. |
| New dynamic password in source but JDBC returns 403/auth failed | Connection pool has not replaced credentials. | Check pool lifecycle and open new connections using rotated credentials. |
| Lease tasks still running after context shutdown | Container/registry lifecycle not properly managed. | Check bean ownership and scheduler/`SecretLeaseContainer` stop/destroy. |

When investigating, separate **failures before an HTTP response** (DNS/TCP/TLS), **Vault auth errors**, **secret read policy errors**, and **Spring Environment mapping/precedence issues**. The same "property is null" symptom can stem from the default `ignoreSecretNotFound=true` or a consumer using the wrong key, so verify signals at each layer.

## 12. Unit testing: proving precedence without calling Vault

You can verify Spring `Environment` lookup behavior before configuring a real Vault using `MockEnvironment` and `MapPropertySource`. JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.core.env.MapPropertySource;
import org.springframework.mock.env.MockEnvironment;

class PropertySourcePriorityTest {

    @Test
    void earlierPropertySourceWinsForMatchingKey() {
        MockEnvironment environment = new MockEnvironment();

        environment.getPropertySources().addLast(
                new MapPropertySource("local-fallback",
                        Map.of("app.mode", "local",
                               "http.timeout", "5000")));

        environment.getPropertySources().addFirst(
                new MapPropertySource("vault-test",
                        Map.of("app.mode", "staging")));

        assertEquals("staging", environment.getProperty("app.mode"));
        assertEquals("5000", environment.getProperty("http.timeout"));
    }
}
~~~

This test requires `spring-test` and JUnit 5 in test scope. It proves `PropertySource` ordering and fallback for missing keys, **not that `VaultTemplate` reads real KV data or that template bootstrapping succeeds**. Do not add tests that merely assert behavior mocked by the test itself while skipping end-to-end verification.

## 13. Integration testing: from Vault to Spring beans

Use an isolated test Vault instance with a KV v2 mount `secret/` (for example, Vault dev/Testcontainers with a project-pinned image version). An integration test suite should cover:

1. **Arrange:** create a test-dedicated auth role/token with `read` capability on `secret/data/orders-api`; write `app.mode=staging` and `http.timeout=3000` with dummy data.
2. **Bootstrap:** configure `VaultTemplate` pointing to the test Vault and register `@VaultPropertySource` or a manual source **before consumer beans are created**.
3. **Readback:** fetch `Environment.getRequiredProperty("app.mode")` or `orders.app.mode` depending on prefix and assert against the written value.
4. **Precedence:** add a `MapPropertySource` containing the same key at higher/lower positions with dummy values and verify reads follow the expected order.
5. **Missing required secret:** use `ignoreSecretNotFound=false`, delete a test path, and verify startup fails explicitly instead of silently falling back to a production password.
6. **Policy denial:** use a token missing `read` and confirm `403` is classified properly rather than treated as a missing secret.
7. **KV v2 semantics:** verify the logical path in the annotation is `secret/orders-api`, while the policy uses `secret/data/orders-api`.
8. **Rotation:** write a new version; verify which sources refresh, which beans retain old values, and what reload behavior must be implemented. If using dynamic secrets, verify the consumer actually switches credentials.
9. **Shutdown:** close `ApplicationContext` cleanly and verify containers/schedulers and client resources owned by the context stop.
10. **Cleanup:** revoke test tokens/leases and clean up test resources per ownership, never touching production Vault.

### A critical negative test

Suppose `app.mode` exists in Vault while `application.yml` also defines `app.mode=local`. If operational rules require Vault to win, the test **must not only assert mode=staging**. It should assert that the Vault source has higher precedence and verify the winning `PropertySource` name for that key; this catches accidental import-order reversals during Spring upgrades.

For dynamic credentials with short TTLs, use deadline-based polling rather than fixed sleeps; verify lease renewal and consumer reload separately. When writing a new KV v2 version, never assume a standard source updates automatically or that every bean refreshes on its own.

## 14. Implementation checklist and exercises

Before using `VaultPropertySource` in a Java service, the development team should answer:

1. **Sources:** which keys belong in Vault, and which belong in `application.yml` or environment variables? Are any secrets stored in the repo/image?
2. **Bootstrap:** are the Vault URI, truststore, workload identity, and secret path available before the property source is created?
3. **Registration:** are you using the `VaultPropertySource` class, `@VaultPropertySource` annotation, or Spring Cloud Vault `vault://`? Is there any duplicate registration?
4. **KV path:** is the logical path `secret/orders-api` or the API path `secret/data/orders-api`? Does the policy match the engine version?
5. **Ordering:** when two sources share a key, which must win and which test proves it?
6. **Prefixes and placeholders:** are property names and path placeholders resolved against an already-present `Environment`?
7. **Missing secrets:** does required configuration fail-fast, or is `ignoreSecretNotFound` silently ignoring missing paths?
8. **Dynamic vs. static:** is lease renewal/rotation needed, or only loading a KV version at startup? Can consumer beans reload?
9. **Permissions:** does the Vault token have a read-only policy scoped to the exact path, and are logs/Actuator filtered for secrets?
10. **Testing:** have you run unit precedence tests, integration tests against a real Vault, negative policy tests, invalid-path tests, and shutdown checks?

### Self-assessment questions

- Why can `Environment.getProperty("app.mode")` return a different value than an injected `@Value` if the property source changes after startup?
- If you add a `VaultPropertySource` using `addFirst` and Spring Boot later loads another source, can you assume Vault still has highest priority?
- Why is `@VaultPropertySource("secret/data/orders-api")` prone to error when reading KV v2?
- If a secret in use must never be missing, how should you govern `ignoreSecretNotFound` and startup tests?
- `LeaseAwareVaultPropertySource` can receive new secrets, yet why does a connection pool still need rotation logic?
- When an application uses Spring Cloud Vault `spring.config.import: "vault://"`, how does that differ from creating `VaultTemplate` and adding a source manually?

**Key takeaway:** `VaultPropertySource` brings Vault data into the **Spring Environment configuration source chain**, while `PropertySource` ordering determines each key's value. Loading secrets at the right time, using the right logical KV path, authenticating by workload, keeping policies minimal, and designing refresh all the way to consumers lets applications use Spring Vault safely without hardcoding credentials in source code.

## Official references

- [Spring Vault – Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html).
- [Spring Vault – VaultPropertySource annotation API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html).
- [Spring Vault – VaultPropertySource class API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html).
- [Spring Vault – LeaseAwareVaultPropertySource API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html).
- [Spring Cloud Vault – ConfigData API](https://docs.spring.io/spring-cloud-vault/docs/current/reference/html/config-data.html).
