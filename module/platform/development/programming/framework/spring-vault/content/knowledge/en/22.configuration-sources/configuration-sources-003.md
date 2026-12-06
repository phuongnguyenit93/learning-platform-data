# @VaultPropertySource on Configuration Classes

In the **SPRING_VAULT** module, Java applications use Spring Vault to access HashiCorp Vault through `VaultTemplate`, authenticate with a workload identity, and perform operations authorized by Vault policies. Not every piece of data retrieved from Vault requires a call on every request: some values, such as internal service endpoints, database usernames, or integration configuration keys, are used as soon as Spring beans are created.

**`@VaultPropertySource`** allows feeding values retrieved from Vault into **Spring's `Environment`/`PropertySource` system**. A `@Configuration` class can declare a Vault source; beans can then read values via `@Value`, `Environment.getProperty(...)`, or an appropriate configuration binding mechanism. This lesson belongs to the **Configuration Sources** chapter and explains how to declare the annotation, configure the client, grant read permissions, handle configuration precedence, distinguish KV v1 from KV v2, and evaluate secret lifecycle for long-running applications.

> The content below uses an explicit **KV v1** example to illustrate how the annotation loads flat keys. For KV v2, dynamic secrets, or Spring Cloud Vault Config Data, verify support and configuration against the exact Spring Vault version you are deploying.

## 1. What problem does @VaultPropertySource solve?

Normally, a Spring application receives configuration from `application.yml`, environment variables, command-line arguments, or a centralized configuration system. These sources participate together in an `Environment`; `PropertySource` entries store key–value pairs so Spring can resolve placeholders such as `${orders.db.username}`.

When secrets reside in Vault, you have two main options:

1. **Read directly at execution time** using `VaultOperations`/`VaultTemplate`: the service knows the exact timing and operation and can handle results, errors, TTLs, and rotation per business requirements.
2. **Add a configuration source** via `@VaultPropertySource`: beans access values like standard Spring configuration without needing to know Vault HTTP path details.

```mermaid
flowchart LR
    A["@Configuration + @VaultPropertySource"] --> B[Vault property source registrar]
    B --> C[Vault client / authentication]
    C --> D[Vault KV path]
    D --> E[Spring Environment]
    F[application.yml / env variables] --> E
    E --> G["@Value"]
    E --> H["Environment.getProperty"]
    E --> I["ConfigurationProperties binding"]
    G --> J[Business beans]
    H --> J
    I --> J
```

The diagram illustrates **dependency flow and responsibilities**, not a claim that Spring always reads configuration files before or after Vault in a fixed order. Actual load order and source precedence must be verified in the specific application.

### Four concepts not to confuse

| Concept | Function | Lifecycle |
| --- | --- | --- |
| `@VaultPropertySource` | Declares a Vault data source on a configuration class | Processed when Spring loads the `@Configuration` class |
| `VaultPropertySource` | `PropertySource` holding values fetched from Vault | Contributes to `Environment`; may have its own update strategy if configured |
| `VaultTemplate` / `VaultOperations` | Client performing HTTP requests to Vault | Shared client bean/object, dependent on authentication and session |
| `SessionManager` | Supplies tokens, optionally handling renewal/re-login | Token lifecycle is separate from when values are loaded into beans |

One distinction is especially important: **renewing a Vault token does not mean a Java variable already injected with `@Value` will automatically change**. Property source mechanisms, bean binding, and secret rotation are separate responsibilities.

## 2. Prerequisites before declaring the annotation

Suppose the `orders-service` application needs two properties:

- `orders.db.username`: test database username;
- `orders.db.password`: test database password.

In this lab, Vault has mount `demo-kv/` as **KV version 1** and a secret at path `orders`; the application will read `demo-kv/orders`.

### 2.1. Creating KV v1 and test data

The commands below are for an **isolated dev/test Vault**, run by an operator with configuration privileges:

```bash
vault secrets enable -path=demo-kv -version=1 kv

vault kv put demo-kv/orders \
  orders.db.username=orders_reader \
  orders.db.password=example-only-password

vault kv get demo-kv/orders
```

In real environments, secrets must be provisioned through a secure secret management workflow; never use example passwords, store production values in scripts, or re-enable an existing mount. `vault kv get` can display secrets, so run it only in test environments and never post raw output to logs or public tickets.

### 2.2. Granting Vault ACL for the exact path

Create an HCL policy permitting reads on a single secret:

```hcl
# orders-config-reader.hcl
path "demo-kv/orders" {
  capabilities = ["read"]
}
```

An operator with policy administration permissions can apply it:

```bash
vault policy write orders-config-reader orders-config-reader.hcl
```

The policy must be attached to the **token/role actually used to log in** for `orders-service`. Creating a policy in Vault does not by itself grant access to the application. Verify the binding between the Kubernetes/AppRole/cloud auth role and `token_policies`, then verify read requests using that exact workload identity.

### 2.3. Configuring the Vault client

`@VaultPropertySource` requires a Vault client configured with the proper endpoint, TLS, and authentication. With **Spring Vault core**, an application can use `AbstractVaultConfiguration`. The snippet below intentionally uses an environment token for **this lab** and does not represent production configuration:

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class LabVaultClientConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create(requiredEnv("VAULT_ADDR"))
        );
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        return new TokenAuthentication(requiredEnv("VAULT_TOKEN"));
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing required Vault setting: " + name
            );
        }
        return value;
    }
}
```

The example requires `VAULT_ADDR`, a validly issued `VAULT_TOKEN`, and a valid TLS trust chain. The test token must carry the `orders-config-reader` policy; never use the Vault dev root token for the service under test. In production, choose workload authentication such as Kubernetes, AppRole, or cloud IAM and ensure identity credentials are rotated per policy.

**If your project uses Spring Cloud Vault**, auto-configuration may already create the client, session manager, and property sources; check existing mechanisms before adding `AbstractVaultConfiguration` to avoid duplicate client or property source registration.

## 3. Adding @VaultPropertySource to a @Configuration class

The following Java 17+ example registers the `demo-kv/orders` source and uses placeholders to build an immutable bean:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration(proxyBeanMethods = false)
@VaultPropertySource("demo-kv/orders")
public class OrdersVaultPropertiesConfiguration {

    @Bean
    OrdersDatabaseSettings ordersDatabaseSettings(
            @Value("${orders.db.username}") String username,
            @Value("${orders.db.password}") String password) {

        if (username.isBlank() || password.isBlank()) {
            throw new IllegalStateException(
                "Required orders database configuration is empty"
            );
        }
        return new OrdersDatabaseSettings(username, password);
    }
}

record OrdersDatabaseSettings(String username, String password) {
}
```

In this example:

1. `@Configuration` tells Spring to process the class as a source of bean definitions.
2. `@VaultPropertySource("demo-kv/orders")` declares the Vault path to add to configuration sources.
3. Spring Vault accesses that path using the configured client/session and exposes the keys in `Environment` via the property source mechanism.
4. `@Value("${orders.db.username}")` and `@Value("${orders.db.password}")` retrieve the values for the two existing keys.
5. The `OrdersDatabaseSettings` bean holds the values supplied **at bean creation time**.

With Spring Boot, standard placeholder resolution is already set up. If using plain Spring Framework, ensure the context is configured to resolve `${...}` placeholders, such as via `PropertySourcesPlaceholderConfigurer` when needed; do not assume every minimal context supports `@Value` the same way Spring Boot does.

**Security limitation of this example:** a bean holding a password in a `String` keeps sensitive data in memory for the bean's entire lifetime. Do not add `@Data`/`toString()`, print the record to logs, or expose values via Actuator. When passwords must rotate at runtime, design a dedicated credential consumer rather than expecting the record to update itself.

### When does the annotation actually take effect?

The class must be **scanned or imported** by Spring. Merely creating a Java file with `@VaultPropertySource` outside component scanning/imports will not add the Vault source to `Environment`. If the class is annotated with `@Profile("prod")`, the Vault source only exists when that profile is active.

When the container initializes, it must be able to resolve the beans needed to create the property source and fetch data. If Vault is unavailable during configuration, the application may fail startup or miss properties depending on execution path and version options. Do not design systems assuming every Vault source is lazy-loaded on the first request.

## 4. Reading data via Environment and @ConfigurationProperties

`@Value` is convenient for a few properties, but when managing multiple related settings you can use `Environment` or `@ConfigurationProperties` binding.

### 4.1. Environment.getProperty

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Service;

@Service
public class OrdersConfigurationLookup {
    private final Environment environment;

    public OrdersConfigurationLookup(Environment environment) {
        this.environment = environment;
    }

    public String databaseUsername() {
        String username =
            environment.getProperty("orders.db.username");

        if (username == null || username.isBlank()) {
            throw new IllegalStateException(
                "Missing required orders.db.username"
            );
        }
        return username;
    }
}
```

`Environment` looks up keys across property sources in **precedence order**; code has no guarantee that the returned value definitely came from Vault if the same key also exists in another source. Therefore, establish key naming conventions, precedence rules, and conflict tests.

### 4.2. Using @ConfigurationProperties in Spring Boot

Example in Spring Boot with `@EnableConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@ConfigurationProperties(prefix = "orders.db")
public record OrdersDbProperties(String username, String password) {
}

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(OrdersDbProperties.class)
class OrdersDbPropertiesBindingConfiguration {
}
```

If `OrdersDbProperties` needs properties from the annotation, ensure **the `@VaultPropertySource` class is loaded in the same context, at the right phase**, and keys have shapes the binder can map. This is a Spring Boot binding mechanism; `@VaultPropertySource` is not responsible for creating or updating `@ConfigurationProperties` beans.

Note: the binding configuration above does not automatically refresh an already-built record when the underlying source changes. Secret rotation may allow `Environment.getProperty` to read new data (if the source is properly updated), while existing records and beans still keep their initial credentials.

## 5. Distinguishing KV v1 and KV v2 paths

Getting the KV version wrong is a common mistake when using property sources. Both may be called "KV secrets", yet their API paths and response structures differ.

| Aspect | KV v1 | KV v2 |
| --- | --- | --- |
| Example mount | `demo-kv/` | `secret/` |
| Logical secret | `orders` | `orders` |
| Read API | `GET /v1/demo-kv/orders` | `GET /v1/secret/data/orders` |
| Read policy | `path "demo-kv/orders" { capabilities = ["read"] }` | `path "secret/data/orders" { capabilities = ["read"] }` |
| Response payload | `data` holds key–value pairs directly | `data.data` holds key–value pairs, plus `data.metadata` |
| Updates/versions | No KV v2 versioning | Versioning, soft delete, and separate metadata |
| Usage with `@VaultPropertySource` | Simple path in this lab | **Must verify property source API and KV v2 support** for your version |

This lesson's source example uses KV v1 to avoid ambiguity. With KV v2, **do not assume** that inserting `/data/` into the annotation string always yields the expected flat keys: response flattening depends on the property source implementation and client behavior. You can choose KV v2 source integration supported by Spring Cloud Vault, or read via `opsForKeyValue("secret", KeyValueBackend.KV_2)` and handle the data yourself.

Spring Vault example reading **KV v2 via the operations API**:

```java
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

VaultResponse response = vaultOperations
    .opsForKeyValue("secret", KeyValueBackend.KV_2)
    .get("orders");

if (response == null || response.getData() == null) {
    throw new IllegalStateException("KV v2 secret not found");
}
```

`vaultOperations` in this example is an already configured and injected dependency. This data lives outside `Environment` unless the application explicitly exposes it in a property source. If other beans need to consume KV v2 keys as properties, use the appropriate integration and test response structure, key binding, and `secret/data/orders` permissions together.

## 6. Precedence among Vault, application.yml, and environment variables

Spring `Environment` contains multiple `PropertySource` entries that may share **the same key name**. On lookup, the **higher-precedence source** typically wins; however, the exact position of a Vault source depends on registration style, Spring version, and how Spring Boot/Cloud Vault is used.

Suppose all three sources contain the key `orders.db.username`:

```yaml
# application.yml: non-sensitive fallback config in test environment
orders:
  db:
    username: local_reader
```

```text
# Vault: demo-kv/orders
orders.db.username = vault_reader

# Environment: ORDERS_DB_USERNAME
ORDERS_DB_USERNAME=env_reader
```

You cannot conclude the final result is `vault_reader` solely because a class has `@VaultPropertySource`. With Spring Boot, externalized configuration, command-line arguments, and system property sources have their own ordering; when Spring Cloud Vault also participates via Config Data, the order can differ from plain Spring Vault core.

A safe way to investigate is inspecting **property source names and order** without printing values:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class PropertySourceInspector {
    public static void printNames(ConfigurableEnvironment environment) {
        for (PropertySource<?> source : environment.getPropertySources()) {
            System.out.println("propertySource=" + source.getName());
        }
    }
}
```

The snippet above is for discovering sources in test environments; in production, use controlled logging. Never call `System.out.println(environment.getProperty("orders.db.password"))` or dump the entire `Environment`/Actuator `/env`, as this can expose secrets.

### Practical rules

- **Namespace keys clearly** by application and purpose (for example `orders.db.*`), avoiding generic keys like `username` or `password`.
- **Never put plaintext default secrets** in placeholders like `${orders.db.password:changeme}`; missing secrets should be detected rather than silently falling back to weak credentials.
- **Test when two sources share the same key** to verify which wins; if implicit overrides are undesirable, enforce conventions or validation.
- **Verify under the right profiles** (`dev`, `test`, `prod`), since profile configurations and file imports can alter the source list.
- **Do not alter precedence by arbitrarily prepending a PropertySource** without understanding the impact on other configuration properties.

## 7. How does @VaultPropertySource differ from Spring Cloud Vault Config Data?

Both can bring Vault secrets into Spring configuration, but they use different integration mechanisms.

| Criterion | `@VaultPropertySource` | Spring Cloud Vault Config Data |
| --- | --- | --- |
| Where declared | On `@Configuration` (or imported configuration class) | Via Spring Boot Config Data mechanism, typically `spring.config.import=vault://` |
| Scope | Sources/paths declared in the annotation | Contexts/config backends managed by Spring Cloud Vault |
| Timing | While the container processes configuration classes | Can occur very early while preparing `Environment` |
| Best fit | Spring Vault core apps needing a few explicit sources | Spring Boot apps consuming Vault configuration systematically |
| Needs VaultTemplate/auto-config? | Requires suitable Spring Vault client components | Spring Cloud Vault creates or coordinates the client via its starter |
| Rotation | Depends on property source type/reload strategy and consumers | Depends on Cloud Vault features and configured refresh; does not automatically guarantee bound beans update |

Example Spring Cloud Vault style configuration in a Boot app with the corresponding starter:

```yaml
spring:
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-service
```

This is an **illustration of the authentication method**: you still need to configure auth mount, JWT projection, TLS, KV backend, namespace, and fail-fast options per deployment/version. Having `spring.config.import=vault://` in YAML does not guarantee you automatically have a Vault role/policy or access to the secret.

**Avoid registering the same path twice** using both `@VaultPropertySource` and Config Data unless explicitly required. Doing so makes precedence unpredictable, increases Vault requests, and creates false expectations around refresh behavior. When a project adopts Spring Cloud Vault, use its mechanism consistently instead of scattering annotations.

## 8. Bean, token, and configuration refresh lifecycle

A configuration source read from Vault may hold **static** secrets or **leased** secrets. To operate reliably, distinguish the following phases:

```mermaid
sequenceDiagram
    participant Spring as Spring Context
    participant Source as Vault PropertySource
    participant Session as SessionManager
    participant Vault as Vault Server
    participant Bean as OrdersDatabaseSettings
    Spring->>Source: Process @VaultPropertySource
    Source->>Session: Request token
    Session->>Vault: Login when needed
    Vault-->>Session: Vault token and policies
    Source->>Vault: Read KV path
    Vault-->>Source: orders.db.username / password
    Spring->>Bean: Resolve @Value and create bean
    Note over Bean: Bean retains value from initialization time
    opt Secret in Vault changes later
        Vault-->>Source: Does not push changes to app by default
        Note over Source: Requires dedicated refresh/rotation mechanism
        Note over Bean: Does not automatically re-inject @Value
    end
```

### 8.1. With static KV secrets

Updating KV v1 or creating a new version in KV v2 **does not automatically emit events** to every Java instance. If runtime rotation is required, define who re-reads data, when refreshes occur, cache duration, how beans synchronize, and when old connections are drained.

### 8.2. With dynamic leased secrets

Spring Vault provides `SecretLeaseContainer` and `LeaseListener` to manage leased secrets; events can notify on creation, renewal, expiration, and rotation. Some versions/configurations of Vault property sources support integrated renewal or rotation. Even so, **updating the property source** and **updating already-initialized beans** are two separate steps. Verify actual behavior on `Environment`, `@ConfigurationProperties`/`@Value` beans, and consumers such as JDBC pools after every rotation.

For example, suppose database credentials issued by Vault have a 15-minute TTL: if `OrdersDatabaseSettings` holds username/password injected at startup, once the lease expires the bean's credentials can stop working even if the Vault token was renewed. A proper rotation flow obtains fresh credentials, safely builds or reconfigures the connection pool, and closes the old pool cleanly—never relying merely on the fact that the `PropertySource` value changed.

### 8.3. With tokens and policies

`SessionManager` supplies tokens to read from Vault. **Renewing a token does not refresh KV values**, nor does it automatically renew dynamic database secret leases. Successful login is not enough for read access: the token must have `read` on the **exact path**. For example, reading KV v1 `demo-kv/orders` differs from KV v2 `secret/data/orders`.

## 9. Designing behavior when Vault is unavailable

Failure impact depends on when the secret is used:

| Phase | Possible failure | Decision required |
| --- | --- | --- |
| Processing `@VaultPropertySource` | Vault unavailable, missing authentication, TLS error, `403` policy | Choose fail-fast or allow missing config per version capabilities; fail explicitly for required secrets |
| Bean creation via `@Value` | Unresolved placeholder, blank value, or type mismatch | Validation to prevent serving traffic without required configuration |
| Runtime with already-injected static secret | Vault unreachable while bean retains old value | Define validity window/trust bounds for cached values; do not assume secrets remain valid indefinitely |
| Runtime with dynamic secret | Lease TTL expires, renew/rotate fails | Manage readiness and consumers; stop using expired credentials |
| Runtime after policy change | Valid token but Vault returns `403` on re-read | Fix Vault policy/capability; never retry infinitely or escalate privileges automatically |

For required secrets used to open database connections, the safest rule is usually **never report READY without valid secrets**. You can fail startup or separate readiness from background retries with a deadline, depending on operational requirements. Liveness probes should not call Vault on every check, as a brief outage could trigger a restart loop. These policies must be designed outside the annotation: `@VaultPropertySource` itself does not define application-wide recovery behavior.

## 10. Diagnosing common failures

| Symptom | Layer to inspect | Troubleshooting direction |
| --- | --- | --- |
| `Could not resolve placeholder 'orders.db.username'` | Config class not scanned/imported, source unregistered, wrong key, unexpected precedence | Verify configuration bean is in context and check key name in Vault |
| `403 permission denied` at initialization | Vault token ACL wrong path/capability | Check auth role and token policies; KV v1 `demo-kv/orders` needs `read` |
| `404` or no data | Wrong mount, path, KV version, or secret not created | Check mount version and use matching API/path |
| `BeanCreationException` related to Vault client | Missing `VaultOperations`/auth/endpoint, duplicate config, or missing env vars | Check client bean graph, startup phase, and dependency versions |
| `SSLHandshakeException` or timeout | CA/hostname, network, Vault sealed/HA | Check truststore and timeouts; never disable TLS verification |
| Bean gets value from `application.yml` instead of Vault | Property source precedence/duplicate key | Inspect source names and ordering without logging secret values |
| Secret changed but bean still uses old password | `@Value` captured value when bean was created | Design refresh/rotation consumer; do not assume beans re-inject |
| Readable in KV v2 via `VaultTemplate` but annotation lacks expected keys | `data.data` structure, API support, and path/backend semantics differ | Use version-appropriate KV v2 property source integration or operations API |
| Actuator/exception accidentally leaks secret | Logging, `toString()`, config endpoints, or raw HTTP payloads | Redaction, access restriction, and disabling unnecessary outputs |

To investigate, first determine **whether the request reached Vault**; then check authentication/tokens and policies; finally check Spring mapping/binding/precedence. A `403` from a Vault secret engine does not mean Spring failed to scan your `@Configuration` class.

## 11. Writing meaningful @VaultPropertySource tests

For this lesson, a real test should verify both the **Vault source** and **Spring Environment**. A unit test mocking `Environment` only verifies property lookup logic, not that the annotation works.

### 11.1. Integration test with an isolated Vault

Prepare Vault dev/Testcontainers or a dedicated test Vault instance, create KV v1 `demo-kv` and secret `orders` with dummy keys, and register a least-privilege token with the `orders-config-reader` policy. Boot the application using `@VaultPropertySource("demo-kv/orders")`.

Example test asserting only non-sensitive values:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;

@SpringBootTest
class OrdersVaultPropertiesIntegrationTest {

    @Autowired
    Environment environment;

    @Autowired
    OrdersDatabaseSettings settings;

    @Test
    void loadsVaultPropertiesIntoSpringConfiguration() {
        assertThat(environment.getProperty("orders.db.username"))
            .isEqualTo("orders_reader");

        assertThat(settings.username())
            .isEqualTo("orders_reader");

        assertThat(settings.password())
            .isNotBlank();
        // Do not assert by printing or writing secrets to reports.
    }
}
```

**Execution prerequisites:** the test must provision the Vault fixture, `VAULT_ADDR`/`VAULT_TOKEN`, and TLS/auth client before creating the Spring context. `@SpringBootTest` does not automatically start Vault or create KV mounts. `OrdersDatabaseSettings` in this test is the record created by `OrdersVaultPropertiesConfiguration` shown earlier.

### 11.2. Recommended test matrix

| Test | Setup | Expected outcome |
| --- | --- | --- |
| KV v1 happy path | Flat keys in `demo-kv/orders`, `read` policy | `Environment` and beans read the expected values |
| Config class not scanned | Do not import `OrdersVaultPropertiesConfiguration` | No corresponding Vault source; placeholder missing per config |
| Insufficient policy | Token without `read` | Vault ACL error is observed with no bypass |
| Wrong path | Annotation points to nonexistent secret | Startup/binding reflects missing data per configured behavior |
| Same key in two sources | `application.yml` and Vault both have `orders.db.username` | Precedence outcome is explicitly asserted |
| KV v2 | KV v2 mount with version-appropriate path/adapter | Proper data flattening and `secret/data/orders` policy |
| Vault temporarily unavailable | Block test network before startup | Fail-fast/NOT_READY as required, no secret leaks |
| Secret updated after startup | Update value in Vault | Explicitly verify behavior of `Environment`, bound beans, and consumers |
| Token TTL expires | Short-TTL test token or revocation | Session/re-login mechanism works or fails in a controlled way |
| Shutdown | Close context after injection | App-owned resources stop with no background job leaks |

Testing precedence and runtime rotation is more valuable than merely checking that a bean exists. For KV v2, tests must verify real version/backend semantics; for dynamic secrets, tests should verify the connection pool or consumer switched credentials, not only that the property source changed.

## 12. Security when using secrets as configuration

Once `@VaultPropertySource` loads secrets into `Environment`, the data becomes part of **in-JVM configuration state**. Read access must be protected by Vault policies and application-level controls.

- **Do not log all key–value pairs in `Environment`**. Key names themselves may be harmless, while values are secrets that can end up in debug dumps.
- **Do not put secrets in URLs, annotation literals, or Git.** Annotations should only contain **Vault paths**; auth credentials must be supplied via workload runtime.
- **Apply least privilege**: grant `read` only to paths the app needs; never use root tokens, wildcard policies, or `sudo` capabilities.
- **Lock down Actuator**: endpoints like `/env` or `/configprops` must be secured and properly sanitized; do not rely solely on default value masking.
- **Never supply weak default passwords** to avoid startup failures. Detect missing data and report errors by key name, never by secret content.
- **Define secret lifecycle at design time**: static KV changes via operators; dynamic database credentials have leases; PKI certificates expire; Transit keys stay server-side without loading private keys into `Environment`.
- **Do not confuse login with authorization**: a workload identity can authenticate successfully while Vault policies still deny reading a configuration source.

If the application genuinely needs password rotation at runtime, injecting into a record via `@Value` is not enough. You need a dedicated mechanism coordinating Vault leases/rotation, swapping credentials in consumers, avoiding mixed old/new state, and planning recovery if Vault is temporarily unavailable.

## 13. Self-check

**Question 1.** A class has `@VaultPropertySource("demo-kv/orders")` but is excluded from component scanning/imports. Does `Environment` still load data from Vault automatically?  
**Answer:** No. Spring must process the configuration class to register the property source.

**Question 2.** Why can `@Value("${orders.db.password}")` still hold the old password after an operator updates the secret in Vault?  
**Answer:** The value is resolved when the bean is created; there is no guarantee an already-created bean gets re-injected merely because Vault data changed.

**Question 3.** For KV v1 mount `demo-kv`, path `orders`, what capability is needed to read?  
**Answer:** `read` on Vault ACL path `demo-kv/orders`, and the application token must actually carry that policy.

**Question 4.** When an application uses KV v2, is a `read` policy on `secret/orders` sufficient?  
**Answer:** No. With KV v2, the data-reading API typically uses `secret/data/orders`; check mount/version and how your client/property source handles KV v2.

**Question 5.** The same key `orders.db.username` exists in Vault and `application.yml`. Is the final value guaranteed to come from Vault?  
**Answer:** No. You must inspect the actual precedence of `PropertySource` entries in the context.

**Question 6.** Are Spring Cloud Vault Config Data and `@VaultPropertySource` identical in load timing?  
**Answer:** No. Config Data can load very early while preparing `Environment`; the annotation is processed when loading configuration classes.

**Question 7.** Does successfully renewing a Vault token automatically extend a dynamic database credential held in an already-injected bean?  
**Answer:** No. Tokens, dynamic secret leases, and values inside beans have independent lifecycles.

**Question 8.** Why should you avoid printing every property from `Environment` while debugging?  
**Answer:** Because it can expose passwords, tokens, or sensitive configuration; inspect only source names and filtered error signals.

**Conclusion:** `@VaultPropertySource` lets Vault secrets participate in Spring's standard configuration mechanism, which is useful when beans need a few values at startup. Using it properly requires understanding **Vault paths and KV versions, auth/policies, load timing, property source precedence, and bean refresh limits**. When secrets have dynamic lifecycles, design consumer rotation mechanisms rather than assuming the annotation handles every change automatically.

### References

- [Spring Vault Reference](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault API – VaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html)
- [Spring Framework – Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html)
- [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/)
- [HashiCorp Vault – KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
