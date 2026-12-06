# Placeholders in Paths and Data Availability Requirements

## 1. Context and Goal

In the **SPRING_VAULT** module, Java applications use Spring Vault and `VaultTemplate` to access HashiCorp Vault according to workload identity and authorization policies. Besides reading KV secrets directly, applications can bring Vault data into **Spring Environment** as configuration sources for beans. One integration mechanism is `@VaultPropertySource`.

For example, the `orders-api` application uses environment-specific secrets:

| Environment | Logical path in Vault |
| --- | --- |
| Development | `secret/apps/orders-api/dev` |
| Staging | `secret/apps/orders-api/staging` |
| Production | `secret/apps/orders-api/prod` |

To avoid repeating configuration, Spring Vault supports **placeholders** such as `${app.name}` or `${app.stage:dev}` directly inside the `@VaultPropertySource` path. Two key requirements apply:

1. Properties used to **build the path** must already exist in `Environment` **before the annotation is processed**.
2. **The secret at the resolved path must contain data** if business logic requires it; individual keys inside it must also be verified separately.

Resolving a placeholder successfully **does not mean** Vault has a secret stored at that path, and finding a secret **does not guarantee** every key the application needs is present.

After this lesson in the **Configuration Sources** chapter, you will be able to distinguish path placeholders from value placeholders; configure `ignoreSecretNotFound`; prepare KV v2 and Vault policies; validate required fields individually; handle 404, 403, and bootstrap loops; and differentiate this from Spring Cloud Vault ConfigData.

> Examples use only a dev Vault and dummy data. Never put Vault tokens, passwords, private keys, or sensitive secret contents into logs, HTTP responses, or repositories.

## 2. Relationship Between `Environment` and `VaultPropertySource`

Spring `Environment` holds `PropertySource` entries in precedence order, such as system properties, environment variables, configuration files, and library-registered PropertySources. Spring Vault can read a secret via `VaultTemplate` and expose its key/value pairs as a `VaultPropertySource`.

```mermaid
flowchart TD
    A["Existing PropertySources: app.name, app.stage"] --> B["Resolve @VaultPropertySource placeholder"]
    B --> C["Path: secret/apps/orders-api/dev"]
    C --> D["VaultTemplate calls Vault and reads secret"]
    D --> E["VaultPropertySource adds properties"]
    E --> F["Bean consumes properties from Environment"]
```

The startup cycle depends on **order**:

- First, `app.name` and `app.stage` must be known to **determine where to read**.
- Next, `VaultPropertySource` loads `feature.enabled`, `api.base-url`, or other settings from Vault.
- Finally, beans can receive `orders.feature.enabled` or `orders.api.base-url`.

Therefore, you cannot place `app.stage=prod` **only inside the `secret/apps/orders-api/prod` secret itself** and rely on that secret to resolve the path-selecting placeholder. That is a dependency cycle: reading the secret requires knowing the stage, yet knowing the stage requires reading the secret.

### Three easily confused expressions

| Location | Example | Meaning |
| --- | --- | --- |
| In annotation | `secret/apps/${app.name}/${app.stage}` | Selects the source to read before loading from Vault |
| Key in Environment | `orders.feature.enabled` | Configuration key name provided by Vault |
| In `@Value` | `@Value("${orders.feature.enabled:false}")` | Retrieves a property for a bean, optionally with a fallback |

Both placeholders use Spring's `${...}` syntax, yet they operate at **two different times**.

## 3. Placeholder Syntax and Fallbacks

The annotation is imported from `org.springframework.vault.annotation.VaultPropertySource`. Example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "secret/apps/${app.name}/${app.stage:dev}",
    propertyNamePrefix = "orders.",
    ignoreSecretNotFound = false
)
public class OrdersVaultSourceConfiguration {
}
```

When `app.name=orders-api` and `app.stage=staging`, the resolved path is `secret/apps/orders-api/staging`. When `app.name=orders-api` but `app.stage` is missing, the fallback makes the path `secret/apps/orders-api/dev`.

| Element | Role |
| --- | --- |
| `secret` | KV secrets engine mount |
| `apps` | Fixed path segment |
| `${app.name}` | Placeholder with no default; must resolve |
| `${app.stage:dev}` | Placeholder with default value `dev` |
| `propertyNamePrefix="orders."` | Adds prefix to property names read from Vault |
| `ignoreSecretNotFound=false` | Fails when a required secret path does not exist |

If `app.name` is absent from all previously registered PropertySources and has no fallback, Spring Vault throws **`IllegalArgumentException`** during placeholder resolution. This is distinct from an HTTP 404 caused by a missing Vault path.

The `:dev` fallback only produces a **path string**; it does not create a secret in Vault, write keys, grant read permissions, or ensure the default environment is appropriate. In production, require `app.stage` to be declared explicitly to avoid silently using another environment's configuration.

## 4. First Requirement: Path-Selecting Variables Must Exist First

The Spring Vault documentation specifies that placeholders in `@VaultPropertySource` are resolved from **PropertySources already registered** in Spring `Environment`.

Spring Boot configuration example:

```yaml
# application.yml holds only non-sensitive values used to select the path.
app:
  name: orders-api
  stage: dev
```

Or supplied via JVM system properties:

```bash
java -Dapp.name=orders-api -Dapp.stage=staging -jar orders-api.jar
```

In plain Spring, you can also add a `MapPropertySource` to `ConfigurableEnvironment` **before `ApplicationContext.refresh()`**. Do not wait for a `@PostConstruct` bean to set `app.stage`: by that point the annotation may have already been processed.

Failure flow:

```text
T0 Spring begins processing @Configuration.
T1 @VaultPropertySource needs app.name to build the path.
T2 app.name is not yet in Environment.
T3 No default -> IllegalArgumentException.
T4 Context does not finish starting; no Vault read request is ever sent.
```

During bootstrap, the sources setting these variables are typically controlled deployment configs, environment variables, or system properties. **Never take path segments directly from client-supplied headers, query parameters, or tenant inputs** and concatenate them onto a root mount, as this could steer the application toward out-of-scope secrets. If dynamic segments are truly required, enforce an allowlist, normalize paths, and restrict Vault ACLs by workload identity.

When multiple `@Configuration` classes are component-scanned and multiple annotation-based sources are registered, ordering can be hard to predict precisely; when precedence matters, use the programmatic API to control order or load path-selecting values from an authoritative bootstrap source.

## 5. Second Requirement: Vault Must Contain a Secret at the Resolved Path

Once placeholders resolve, `VaultPropertySource` reads data from Vault; it **does not provision secrets automatically**. With `app.name=orders-api` and `app.stage=dev`, keys must exist under mount `secret` at path `apps/orders-api/dev`.

### 5.1. Preparing KV v2 in a dev Vault

```bash
# Run only if mount secret/ does not yet exist.
vault secrets enable -path=secret -version=2 kv

# Dummy values; never use production credentials.
vault kv put -mount=secret apps/orders-api/dev \
  feature.enabled=true \
  api.base-url=https://api.dev.example.invalid \
  request.timeout-ms=1500

# Verify data before running the application.
vault kv get -mount=secret apps/orders-api/dev
```

Do not re-enable an existing mount. If the mount already exists, check its engine type and KV version before using it.

With KV v2, the actual HTTP read API is `GET /v1/secret/data/apps/orders-api/dev`, whereas the annotation uses the **logical path** `secret/apps/orders-api/dev` without inserting `data/`. Spring Vault identifies the backend and handles the version-appropriate API segment.

### 5.2. Minimal policy

```hcl
path "secret/data/apps/orders-api/dev" {
  capabilities = ["read"]
}
```

The workload needs a Vault token from Kubernetes/JWT, AppRole, or an appropriate auth method with a policy allowing reads on that exact endpoint. Even if the secret exists, a token lacking permission still receives HTTP 403. The Spring Vault documentation also notes that access to the mount-discovery endpoint `sys/internal/ui/mounts/...` may be needed depending on how Vault inspects mounts/paths; inspect audit logs and actual configuration if denied.

### 5.3. Path having data is not enough to guarantee required fields

Suppose Vault contains:

```json
{
  "feature.enabled": "true",
  "request.timeout-ms": "1500"
}
```

The secret **exists**, yet the key `api.base-url` is missing. If code requires `orders.api.base-url`, check it explicitly:

```java
String url = environment.getRequiredProperty("orders.api.base-url");
```

If the key is missing from all PropertySources, `getRequiredProperty` throws `IllegalStateException`. If another configuration source also defines the key, the value may be returned from that source instead; to guarantee Vault provenance, verify the specific PropertySource or precedence rules separately.

## 6. `ignoreSecretNotFound` and Three Layers of Validation

According to the Spring Vault Javadoc, the annotation attribute defaults to:

```java
boolean ignoreSecretNotFound() default true;
```

The `true` default suits **optional** secrets. For required secrets, set `ignoreSecretNotFound=false`.

| Situation | When `true` | When `false` |
| --- | --- | --- |
| Secret exists and is readable | Loads properties | Loads properties |
| Secret path returns 404 | Can ignore missing path | Fails reading required source |
| Unresolved placeholder | `IllegalArgumentException` | Still `IllegalArgumentException` |
| Path exists but field missing | Does not check fields | Still does not check fields |
| Vault returns 403 | Not a "not found" error | Not a "not found" error |
| TLS/timeout error | Not an optional 404 | Not an optional 404 |

The three validation layers are:

1. **Required placeholder:** path selectors must exist before resolution.
2. **Required secret path:** the secret must exist for mandatory config, using `ignoreSecretNotFound=false`.
3. **Required field:** each key must have a valid type and semantic value; use `getRequiredProperty`, typed binding, and validation.

Never treat `ignoreSecretNotFound=true` as "ignore all Vault errors." It does not bypass policy denials or TLS/network failures.

## 7. Java: Reading and Validating Properties from Vault

Assume the application already has a `VaultTemplate`/`VaultOperations` bean and appropriate Vault authentication. The annotation can be placed on a `@Configuration` class:

```java
package example.orders.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "secret/apps/${app.name}/${app.stage}",
    propertyNamePrefix = "orders.",
    ignoreSecretNotFound = false
)
public class OrdersVaultSourceConfig {
}
```

At the resolved path, Vault KV v2 holds these keys:

```json
{
  "feature.enabled": "true",
  "api.base-url": "https://api.dev.example.invalid",
  "request.timeout-ms": "1500"
}
```

After adding the `orders.` prefix, the property names the application reads are:

| Key in Vault | Key in `Environment` |
| --- | --- |
| `feature.enabled` | `orders.feature.enabled` |
| `api.base-url` | `orders.api.base-url` |
| `request.timeout-ms` | `orders.request.timeout-ms` |

The trailing dot on the prefix is part of the string passed in; if you write `propertyNamePrefix="orders"`, do not assume the library automatically inserts a dot.

### 7.1. Creating beans with explicit validation

```java
package example.orders.config;

import java.net.URI;
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

record OrdersRemoteSettings(
        boolean enabled,
        URI apiBaseUrl,
        Duration timeout
) {}

@Configuration
class OrdersRemoteSettingsConfig {

    @Bean
    OrdersRemoteSettings ordersRemoteSettings(Environment env) {
        String rawEnabled = env.getRequiredProperty(
                "orders.feature.enabled");
        String rawUrl = env.getRequiredProperty(
                "orders.api.base-url");
        String rawTimeout = env.getRequiredProperty(
                "orders.request.timeout-ms");

        if (!rawEnabled.equalsIgnoreCase("true")
                && !rawEnabled.equalsIgnoreCase("false")) {
            throw new IllegalArgumentException(
                    "Invalid feature.enabled value");
        }

        URI uri = URI.create(rawUrl);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                    "API base URL must be HTTPS");
        }

        long timeoutMillis = Long.parseLong(rawTimeout);
        if (timeoutMillis <= 0 || timeoutMillis > 30000) {
            throw new IllegalArgumentException(
                    "Invalid request timeout");
        }

        return new OrdersRemoteSettings(
                Boolean.parseBoolean(rawEnabled),
                uri,
                Duration.ofMillis(timeoutMillis));
    }
}
```

This example deliberately **provides no fallbacks** for the three required fields. Missing data fails clearly via `getRequiredProperty`; malformed data is rejected by validation. If you used `@Value("${orders.feature.enabled:false}")` instead, the `false` fallback could hide the fact that a mandatory value was missing from Vault.

Note on data origin: `getRequiredProperty` searches the **entire Environment**, so if `application.yml` or another source defines the same key, a value may still be returned. When policy requires proving the key came from Vault, inspect the specific PropertySource, source name, or precedence rules; calling `getRequiredProperty` alone does not verify provenance.

For sensitive secrets such as database passwords, never print the whole record, object, map, exception, or `Environment` to logs or HTTP responses. Configuring the right path does not replace data protection rules.

## 8. Precedence When Multiple Configuration Sources Contain the Same Key

Spring `MutablePropertySources` lets you control PropertySource placement. Per the Spring Vault documentation, the programmatic API fits cases where multiple `@Configuration` classes are component-scanned, annotation order is hard to predict, or you must guarantee which source wins.

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.env.VaultPropertySource;

public final class VaultSourceRegistrar {

    private VaultSourceRegistrar() {}

    public static void register(
            ConfigurableEnvironment env,
            VaultOperations operations) {

        String appName = env.getRequiredProperty("app.name");
        String stage = env.getRequiredProperty("app.stage");

        if (!appName.matches("[a-z0-9][a-z0-9-]{1,40}")
                || !stage.matches("dev|staging|prod")) {
            throw new IllegalArgumentException(
                    "Invalid Vault path segments");
        }

        String path = "secret/apps/" + appName + "/" + stage;
        VaultPropertySource source =
                new VaultPropertySource(operations, path);

        env.getPropertySources().addFirst(source);
    }
}
```

This is a **helper**, not a full Spring Boot application. Call it at a bootstrap point where `VaultOperations` is valid and **before consumer beans are created**. Never wait until `@PostConstruct` and expect already-bound beans to update automatically.

`VaultPropertySource` loads data upon initialization per its Javadoc. The constructor in this snippet does not express a "required secret" policy; when required semantics are needed, use the overload with `ignoreSecretNotFound` appropriate for your library version or verify data explicitly.

| Situation | Possible outcome |
| --- | --- |
| `application.yml` defines `orders.feature.enabled=false`, Vault defines `true` | Result depends on source precedence |
| `addFirst(vaultSource)` | Vault source is searched before existing sources |
| `addLast(vaultSource)` | Existing sources can shadow Vault values |
| Multiple annotations/component-scan | Order can be hard to predict; inspect the actual `Environment` |

If Vault data must be the single source of truth for critical settings, establish explicit ordering decisions and test which source is selected.

## 9. Spring Cloud Vault `spring.config.import`: An Alternative Integration

Spring Cloud Vault supports the Spring Boot **ConfigData API** (Boot 2.4+, Spring Cloud Vault 3.0+) to automatically load Vault PropertySources during bootstrap. A fixed contextual location looks like:

```yaml
spring:
  config:
    import: "vault:///secret/apps/orders-api/dev"
  cloud:
    vault:
      kv:
        enabled: true
        backend: secret
```

Common location forms described by Spring Cloud Vault:

| Location | Meaning |
| --- | --- |
| `vault://` | Loads default configuration sources from enabled secret backends |
| `vault:///secret/apps/orders-api/dev` | Specifies an explicit contextual path |
| `optional:vault://` | Optional variant of the default location |
| `optional:vault:///secret/apps/orders-api/dev` | Optional variant of a contextual path |
| `vault:///secret/apps/orders-api/dev?prefix=orders.` | Adds a prefix to returned keys |

When using the default `vault://` location, Spring Cloud Vault can derive contexts from application name and active profiles. For KV v2, the framework constructs the API request with the appropriate `data/` segment. To customize contexts, use official properties such as `spring.cloud.vault.kv.application-name`, `spring.cloud.vault.kv.profiles`, and `spring.application.name`.

**Do not assume placeholders in `@VaultPropertySource` and placeholders inside `spring.config.import` share the same resolution order.** ConfigData runs through its own bootstrap pipeline. Before parameterizing an import string, verify what your exact Spring Boot/Spring Cloud Vault version supports.

### 9.1. Why is `optional:` not the inverse of `ignoreSecretNotFound=false`?

Per the Spring Cloud Vault ConfigData documentation, a contextual Vault path returning HTTP **404 is skipped regardless of whether the location has the `optional:` prefix**. When startup must fail if the secret is missing, enable Vault Client Fail Fast, for example:

```yaml
spring:
  config:
    import: "vault:///secret/apps/orders-api/prod"
  cloud:
    vault:
      fail-fast: true
```

This is a key difference between the two APIs:

| Integration | How to fail if a required secret path is missing |
| --- | --- |
| Spring Vault `@VaultPropertySource` | `ignoreSecretNotFound = false` |
| Direct Spring Vault `VaultPropertySource` | Use the matching required overload/behavior |
| Spring Cloud Vault ConfigData | `spring.cloud.vault.fail-fast = true` for 404 per docs/version |

`fail-fast` still does not inspect individual fields inside an existing secret. Therefore, you still need bean-level validation as shown in Section 7. Never treat `optional:` as a signal that "all connection and permission errors will be ignored."

### 9.2. Which approach should you choose?

- Use **Spring Vault core and `@VaultPropertySource`** when you want to explicitly declare which paths are loaded in Java config and already have `VaultTemplate` infrastructure.
- Use the **direct `VaultPropertySource` API** when you need precise control over source ordering or registration timing.
- Use **Spring Cloud Vault ConfigData** when the application already uses the Spring Boot starter and you want the framework to manage imports, application/profile contexts, and automatic bootstrap.

Do not register the same secret twice via both the annotation and ConfigData without defining precedence; data becomes hard to trace and can behave differently on fail-fast, refresh, or version changes.

## 10. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `IllegalArgumentException` for unresolved placeholder | Path variable missing from Environment before annotation runs | Move path selector into bootstrap source; verify key name |
| Production reads dev secret | `:dev` fallback triggered when stage is missing | Require explicit stage; remove unsafe fallbacks |
| HTTP 404 reading PropertySource | Secret path not provisioned, typo in path, or wrong mount | Inspect resolved path and test `vault kv get` in lab |
| `ignoreSecretNotFound=true` yet bean still fails | Missing secret ignored, but bean still requires mandatory key | Review business contract; separate optional vs. required |
| Secret exists yet `getRequiredProperty` still reports missing | Wrong prefix, wrong key, or property source not registered | Check `propertyNamePrefix` and load timing |
| HTTP 403 `permission denied` | Token lacks `read` at `secret/data/...` | Check ACL, auth role, and Vault audit logs |
| Wrong KV v2 path | Added `data/` to the annotation's logical path | Remove `data/` and let Spring Vault handle it |
| Value differs from Vault contents | Shadowed by another source due to precedence | Inspect PropertySource or ConfigData order |
| TLS/timeout errors | CA, hostname, network, or Vault unavailable | Fix connectivity while keeping TLS verification enabled |
| Secret updated in Vault yet app uses old data | PropertySource/beans loaded at startup | Use appropriate refresh/rotation or safe restart |
| ConfigData 404 skipped even without `optional:` | Spring Cloud Vault skip behavior | Check `spring.cloud.vault.fail-fast` for your version |
| Path controlled by HTTP input | Path selector lacks validation/allowlist | Use deployment configuration and restrictive Vault ACLs |

Never fix a `403` by switching to a root token, and never disable TLS certificate verification to bypass connection errors. Classify every error under **path resolution**, **missing data**, **policy**, **network/TLS**, or **validation**.

## 11. Deployment Preflight Checklist

1. Ensure path-selecting variables (application name, stage, region) come from trusted sources present **before annotation/ConfigData processing**.
2. Compute the actual Vault path from permitted variables; block unexpected segments or path traversal.
3. Verify the KV v2 mount and logical path; never manually insert `data/` into the annotation.
4. Provision mandatory secrets before deploying workloads into the runtime environment.
5. Attach an exact `read` policy to the workload identity without granting unnecessary broad permissions.
6. Configure required behavior: `ignoreSecretNotFound=false` or ConfigData `fail-fast` matching your integration.
7. Validate required keys and data types inside beans.
8. Confirm precedence if keys appear in multiple PropertySources.
9. Block logs, traces, Actuator, and HTTP responses from exposing tokens or secret data.
10. Test startup with missing placeholders, missing paths, missing keys, and insufficient ACLs.

```mermaid
flowchart TD
    A["Startup"] --> B{"Path variables available?"}
    B -->|No, no fallback| C["Unresolved placeholder error"]
    B -->|Yes| D["Resolve path"]
    D --> E{"Secret exists and readable?"}
    E -->|404 + required| F["Startup fails"]
    E -->|404 + optional| G["Ignore if business rules allow"]
    E -->|403 / TLS / timeout| H["Permission/connection error"]
    E -->|Yes| I["Add PropertySource"]
    I --> J{"All keys present and valid types?"}
    J -->|No| K["Validation error"]
    J -->|Yes| L["Beans initialize successfully"]
```

## 12. Integration Testing

Use an isolated dev/Testcontainers Vault, a KV v2 mount `secret`, and dummy data per environment. You need **integration tests that build a real Spring `ApplicationContext`**, because placeholder errors often occur before business beans run.

| Case | Setup | Expected |
| --- | --- | --- |
| Complete placeholders | `app.name=orders-api`, `app.stage=dev` | Secret reads cleanly; keys appear in Environment |
| Fallback active | Missing stage with `:dev` | Dev path selected |
| Missing required path selector | Missing `app.name` | `IllegalArgumentException` |
| Missing required secret path | `ignoreSecretNotFound=false` and 404 | Context fails |
| Missing optional secret path | `ignoreSecretNotFound=true` and 404 | No keys from Vault source |
| Secret exists but missing field | Omit `api.base-url` | `getRequiredProperty`/validation fails |
| Wrong key type | `request.timeout-ms=abc` | Parsing/validation reports error |
| Insufficient permission | Policy lacks `read` | Vault returns 403; not treated as optional |
| Wrong KV v2 path | Add `data/` in annotation | Test catches wrong logical path read |
| Property name collision | Config file and Vault share a key | Precedence is verified |
| Spring Cloud Vault fail-fast off | Contextual path 404 | Skip behavior verified for version |
| Spring Cloud Vault fail-fast on | Contextual path 404 | Startup fails |
| Invalid path segment | `app.stage=../../prod` | Validation rejects it |

### Additional unit tests for required fields

Tests using `MockEnvironment` only check bean validation **and do not prove Vault was called**:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.junit.jupiter.api.Test;
import org.springframework.mock.env.MockEnvironment;

class OrdersRemoteSettingsConfigTest {

    @Test
    void missingRequiredFieldFails() {
        MockEnvironment env = new MockEnvironment()
                .withProperty("orders.feature.enabled", "true")
                .withProperty("orders.request.timeout-ms", "1500");

        OrdersRemoteSettingsConfig config =
                new OrdersRemoteSettingsConfig();

        assertThatThrownBy(() -> config.ordersRemoteSettings(env))
                .isInstanceOf(IllegalStateException.class);
        // Missing orders.api.base-url.
    }

    @Test
    void invalidTimeoutFails() {
        MockEnvironment env = new MockEnvironment()
                .withProperty("orders.feature.enabled", "true")
                .withProperty("orders.api.base-url",
                        "https://api.dev.example.invalid")
                .withProperty("orders.request.timeout-ms", "-10");

        OrdersRemoteSettingsConfig config =
                new OrdersRemoteSettingsConfig();

        assertThatThrownBy(() -> config.ordersRemoteSettings(env))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

Add real bootstrap-phase tests verifying the resolved path, Vault token permissions, KV v2 state, and missing-secret policy. Never print raw secrets into CI artifacts; use dummy sentinels and least-privilege test accounts.

### Self-practice exercises

1. Create a KV v2 mount `secret` in a lab Vault and write secret `apps/orders-api/dev`.
2. Use `@VaultPropertySource` with `${app.name}`, `${app.stage:dev}` and supply `app.name` before startup.
3. Add `propertyNamePrefix="orders."` and read the prefixed properties.
4. Remove `app.name` from configuration to observe the resolution error.
5. Temporarily point to a nonexistent secret, testing `ignoreSecretNotFound=true` and then `false`.
6. Recreate the secret while omitting a required key and verify bean startup fails.
7. Compare `spring.config.import` with `spring.cloud.vault.fail-fast` enabled and disabled.
8. Explain why path-selecting values must never be stored solely inside the secret being accessed.

## 13. Key Takeaways

- `${...}` in `@VaultPropertySource` is only resolved from **previously registered** `PropertySource` entries; missing variables without fallbacks throw `IllegalArgumentException`.
- Fallbacks choose a path; **they do not create secrets** or grant Vault policies.
- Mandatory configuration requires three validation layers: **placeholder**, **secret path**, and **key/value**.
- `ignoreSecretNotFound` defaults to `true`; set `false` for secrets that must never be missing, and validate essential fields explicitly.
- `@VaultPropertySource` for KV v2 uses logical paths—do not insert `data/` manually.
- Precedence among PropertySources can let another source shadow Vault data; verify ordering on the real context.
- Spring Cloud Vault ConfigData has its own 404 handling policy, so use `spring.cloud.vault.fail-fast` when startup must fail.
- Always govern path selectors, Vault policies, TLS errors, and secret logging.

## References

- [Spring Vault — Property Sources and placeholders](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault — @VaultPropertySource API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/annotation/VaultPropertySource.html)
- [Spring Vault — VaultPropertySource API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html)
- [Spring Framework — Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html)
- [Spring Cloud Vault — ConfigData API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault — Secret Backends](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [Spring Cloud Vault — Reference on fail-fast](https://docs.spring.io/spring-cloud-vault/docs/current/reference/html/index.html)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
