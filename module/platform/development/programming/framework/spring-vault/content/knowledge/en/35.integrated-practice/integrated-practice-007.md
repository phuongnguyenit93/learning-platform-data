# Loading Configuration with VaultPropertySource

## 1. Goals and Practice Scenario

In a Java application using **Spring Vault**, certain configuration values should be fetched from **HashiCorp Vault** rather than placed in `application.yml`, shared environment variables, or source code. For example, the `orders-api` service needs a payment gateway API key, a connection timeout, and a feature flag. This group of values can live at a KV path that only the intended workload is permitted to read.

Spring Framework uses **`PropertySource`** to aggregate property sources into **`Environment`**. Spring Vault provides **`org.springframework.vault.core.env.VaultPropertySource`** to read data from Vault via `VaultOperations`/`VaultTemplate` and expose keys as standard Spring properties. Code can then consume those values via `Environment`, placeholders, or `@ConfigurationProperties` binding.

This lesson, **"Loading Configuration with VaultPropertySource,"** belongs to the **Integrated Practice** chapter of the **SPRING_VAULT** module. Alongside configuration loading, the module covers workload authentication, policy permissions, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. This exercise uses **KV v2** to illustrate the configuration loading flow and distinguish it from dynamic operations such as Transit and PKI.

**Expected outcome:** A Java service observes KV v2 data at `secret/orders-api` as properties `orders.payment.gateway.api-key` and `orders.payment.gateway.timeout`; if a required field is missing, the application refuses traffic, and real tokens never enter code or logs.

After this lesson, you will be able to:

- Explain the differences between **Vault KV**, **VaultPropertySource**, **Spring Environment**, **`VaultTemplate`**, and **Spring Cloud Vault Config Data**.
- Create and read a KV v2 path with the Vault CLI and grant least-privilege ACLs to a workload.
- Load configuration via `@VaultPropertySource` or programmatically with `VaultPropertySource`, controlling precedence via `MutablePropertySources`.
- Understand that the constructor reads secrets eagerly, KV v2 paths **omit** `data/`, and how mount discovery works.
- Bind typed properties, validate required fields, handle errors, and prevent data leaks.
- Distinguish static property sources from `LeaseAwareVaultPropertySource` for dynamic secrets and design realistic tests.

## 2. Data Flow from Vault to Spring Environment

```mermaid
sequenceDiagram
    participant Ops as Operator / provisioning
    participant V as HashiCorp Vault KV v2
    participant VP as VaultPropertySource
    participant E as Spring Environment
    participant B as Configuration Bean

    Ops->>V: Write secret/orders-api (KV v2)
    VP->>V: Read secret via VaultOperations and workload token
    V-->>VP: Secret key/value data
    VP->>VP: Flatten map, apply prefix if configured
    VP->>E: Register PropertySource by precedence
    E->>B: Bind properties / resolve placeholders
    B-->>B: Use values in business logic
```

These are four separate layers:

| Component | Responsibility | What not to confuse it with |
| --- | --- | --- |
| **KV v2 secrets engine** | Stores versioned secrets protected by Vault policies/ACLs. | Does not automatically become Spring's `Environment`. |
| **`VaultOperations`** | Sends Vault requests over TLS using an authorized token. | Does not decide Spring property precedence order. |
| **`VaultPropertySource`** | Loads a secret from one path and exposes it as a property map. | Not a dynamic polling service or auto-refresh mechanism for all beans. |
| **`MutablePropertySources` / `Environment`** | Holds ordered sources and resolves properties by precedence. | Does not guarantee a secret is still valid or freshly rotated. |

A standard `VaultPropertySource` **reads secrets immediately when its constructor runs**. If Vault is unreachable or the token lacks permissions, configuration loading fails at that moment. This affects startup placement and bean initialization order. With `@VaultPropertySource`, Spring processes registration before the application consumes those properties during configuration. <sup>See Javadoc references at the end.</sup>

### 2.1. What PropertySource Solves and Does Not Solve

`VaultPropertySource` exposes Vault key/values to Spring, but **does not automatically**:

- Build a Vault client, provision policies, or set up Kubernetes/AppRole authentication.
- Guarantee TLS/hostname verification if `VaultOperations` is misconfigured.
- Schedule re-reads of KV whenever an operator runs `vault kv put`.
- Immediately swap passwords inside already-initialized datasources or HTTP clients.
- Execute Transit encryption, PKI issuance/signing, or token/lease renewals for business code.

You must pair it with proper transport, workload authentication, and corresponding lifecycle mechanisms.

## 3. Preparing Vault KV v2 for the Lab

Assume a test Vault running over HTTPS, with a lab admin authorized to enable KV and create policies. Use the values below **strictly as test fixtures**; never commit real keys or leave them in shell history.

### 3.1. Mount KV v2 and Write Configuration

```bash
# Run only if mount secret/ does not already exist.
vault secrets enable -path=secret kv-v2

# Sample data. "demo-only-not-a-secret" is NOT a production credential.
vault kv put secret/orders-api \
  payment.gateway.api-key=demo-only-not-a-secret \
  payment.gateway.timeout=2s \
  feature.invoices.enabled=true

# Read back using an authorized identity in the lab.
vault kv get secret/orders-api
```

Logically, the KV data looks like:

```json
{
  "payment.gateway.api-key": "demo-only-not-a-secret",
  "payment.gateway.timeout": "2s",
  "feature.invoices.enabled": "true"
}
```

If using nested JSON structures instead of dotted keys, `VaultPropertySource` **flattens the map** into dotted property names along the nested path. This exercise uses flat keys so values are easy to trace from CLI to Spring.

### 3.2. Distinguishing Paths Across CLI, PropertySource, and Vault HTTP API

| Context | Path in example | Meaning |
| --- | --- | --- |
| KV CLI | `vault kv get secret/orders-api` | CLI command resolves the backend automatically. |
| `@VaultPropertySource` | `secret/orders-api` | Logical secret path, **without `data/`**. |
| `new VaultPropertySource(...)` | `secret/orders-api` | Logical path, matching the annotation. |
| KV v2 HTTP API | `GET /v1/secret/data/orders-api` | Low-level path; `data/` is part of the KV v2 protocol. |
| KV v2 read ACL | `secret/data/orders-api` | Path where Vault evaluates the `read` capability. |

**Common mistake:** Writing `secret/data/orders-api` in `@VaultPropertySource` after seeing it in `curl`. Spring Vault's PropertySource performs mount/backend discovery to detect the version; for KV v2, the documentation states **not to include `data/`** in the declared path.

During mount discovery, Spring Vault may call **`sys/internal/ui/mounts/...`**. If the workload lacks permission or access to mount information in your Vault version, loading the property source can fail even when the KV read ACL appears correct. Verify mount lookup behavior and environment policies; never resolve it by granting `root` or `sudo` to the app. Adjust table paths when the KV mount is not `secret/`.

### 3.3. Read-Only Policy and Workload Auth

Minimal HCL policy strictly for the needed data:

```hcl
path "secret/data/orders-api" {
  capabilities = ["read"]
}
```

This is the KV v2 policy **for secret content**. Additional permissions needed for auth and mount lookup must be assessed for your Vault version, mount layout, and auth method. Never grant `secret/data/*` to an app needing a single path; never grant `list`, `update`, `delete`, or admin capabilities when the flow only reads configuration.

In Kubernetes, the Vault role should bind the exact **service account** and **namespace** of `orders-api`. The app uses a pre-configured `ClientAuthentication` and `SessionManager` to acquire or renew tokens; never store long-lived Vault tokens in Java source or `application.yml`. If using AppRole, distribute `role_id`/`secret_id` through a protected mechanism such as response wrapping for the SecretID.

## 4. Option 1: Using the @VaultPropertySource Annotation

This is a concise option when using **Spring Vault Core** with a registered `VaultTemplate` bean named `vaultTemplate`. Import the annotation from `org.springframework.vault.annotation.VaultPropertySource`, a **different package** from the class `org.springframework.vault.core.env.VaultPropertySource`.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration(proxyBeanMethods = false)
@VaultPropertySource(
        value = "secret/orders-api",
        propertyNamePrefix = "orders.",
        ignoreSecretNotFound = false)
public class VaultBackedPropertiesConfiguration {
    // No need to call vault.read(...) manually here.
}
```

**Explanation:**

- `value`: logical path in Vault, e.g., `secret/orders-api` for KV v2.
- `propertyNamePrefix="orders."`: prepends `orders.` to **each key**, turning `payment.gateway.timeout` into `orders.payment.gateway.timeout`. The trailing dot is intentional.
- `ignoreSecretNotFound=false`: a mandatory context must exist; never silently treat an essential secret as optional.
- `vaultTemplateRef`: bean name of `VaultTemplate` used by the annotation, defaulting to `vaultTemplate`. If your project names the bean differently, specify it explicitly.
- `renewal`: defaults to `Renewal.OFF`; here KV config loads as an ordinary property source, **without enabling lease/rotation handling**.

Some versions of `@VaultPropertySource` default `ignoreSecretNotFound` to **`true`**. Thus, when data is mandatory configuration, setting `false` and adding validation is essential. This flag applies only to a **missing secret**, not to ignoring 403s, timeouts, TLS errors, bad tokens, or malformed data.

### 4.1. Binding Key/Values into a Typed Bean

With Java 17+ and Spring Boot `@ConfigurationPropertiesScan`, create a properties record:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.payment.gateway")
public record PaymentGatewayProperties(
        String apiKey,
        Duration timeout) {

    public PaymentGatewayProperties {
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException(
                "Gateway API key must be configured");
        }
        if (timeout == null || timeout.isNegative()
                || timeout.isZero()) {
            throw new IllegalArgumentException(
                "Gateway timeout must be positive");
        }
    }

    @Override
    public String toString() {
        return "PaymentGatewayProperties[REDACTED]";
    }
}
```

Enable configuration scanning:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApiApplication.class, args);
    }
}
```

Thanks to the `orders.` prefix, Spring binds:

| Key stored in Vault | Key visible in Spring `Environment` | Record field |
| --- | --- | --- |
| `payment.gateway.api-key` | `orders.payment.gateway.api-key` | `apiKey` |
| `payment.gateway.timeout` | `orders.payment.gateway.timeout` | `timeout` |
| `feature.invoices.enabled` | `orders.feature.invoices.enabled` | Not in the bean above; can bind in another bean. |

Binding converts `"2s"` into `Duration`; if a mandatory key is missing or malformed, compact-constructor validation **fails startup** instead of building a misconfigured HTTP client. To use Bean Validation, add `@Validated` and Jakarta Validation when a compatible validation starter is present.

Beware of a record's generated `toString()`: by default it includes **`apiKey`**, so this example explicitly overrides it to redact. Never log `Environment`, `PaymentGatewayProperties`, or full HTTP request headers containing the key.

### 4.2. VaultTemplate Bean Name and Initialization Order

`@VaultPropertySource` is processed during Spring's configuration phase. The `vaultTemplate` bean must already be constructible from **bootstrap values available prior to reading Vault**, such as URL, TLS trust, and workload auth. Creating a circular dependency like "read the Vault URI from VaultPropertySource, then use that URI to create VaultTemplate" will prevent the app from bootstrapping.

For declarative Spring Vault infrastructure, use mechanisms like `AbstractVaultConfiguration` or your project's supported auto-configuration and verify it produces `VaultTemplate`. **Do not create two independent client beans** that might accidentally use different tokens, namespaces, or truststores.

If `@VaultPropertySource` is placed on multiple component-scanned `@Configuration` classes, property source registration order can become unpredictable. When deterministic precedence is required, use the programmatic approach in the next section.

## 5. Option 2: Creating VaultPropertySource Programmatically in Java

The programmatic approach lets you control **name**, **path**, **transformer**, missing-context behavior, and **position in the PropertySource chain**. Spring Vault provides this constructor:

```java
new VaultPropertySource(
    String name,
    VaultOperations vaultOperations,
    String path,
    PropertyTransformer propertyTransformer,
    boolean ignoreSecretNotFound);
```

Example helper accepting a `VaultOperations` **already validly configured before context refresh**:

```java
import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.env.VaultPropertySource;
import org.springframework.vault.core.util.PropertyTransformers;

public final class VaultPropertySourceRegistration {

    private VaultPropertySourceRegistration() {}

    public static void registerBeforeRefresh(
            GenericApplicationContext context,
            VaultOperations readyVaultOperations) {

        VaultPropertySource source = new VaultPropertySource(
                "vault:orders-api",
                readyVaultOperations,
                "secret/orders-api",
                PropertyTransformers.propertyNamePrefix("orders."),
                false);

        MutablePropertySources sources =
                context.getEnvironment().getPropertySources();

        // Highest precedence: Vault keys come ahead of
        // other property sources in the same Environment.
        sources.addFirst(source);
    }
}
```

At the call site, assuming `readyVaultOperations` was initialized outside the context and does not depend on the properties being added:

```java
GenericApplicationContext context = new GenericApplicationContext();
VaultPropertySourceRegistration.registerBeforeRefresh(
        context, readyVaultOperations);
context.refresh();

String timeout = context.getEnvironment()
        .getRequiredProperty("orders.payment.gateway.timeout");

// Verify timeout in lab; never print real API keys.
context.close();
```

**This example demonstrates the registration API**, not a drop-in replacement for the entire Spring Boot app lifecycle. In Spring Boot, attach `PropertySource` registration during `Environment` preparation **before** dependent beans are created. Never instantiate `new VaultPropertySource(...)` inside a service's `@PostConstruct` expecting already-bound `@ConfigurationProperties` beans to update automatically.

### 5.1. Choosing Precedence by Purpose

`MutablePropertySources` offers these methods:

| Method | Meaning | When to use |
| --- | --- | --- |
| `addFirst(source)` | Places source at the head, highest precedence at insertion time. | Vault config should override matching keys from existing sources. |
| `addLast(source)` | Places source at the tail, lowest precedence. | Using Vault intentionally as a fallback source. |
| `addBefore(name, source)` | Inserts before the named source. | Need explicit precedence relative to a known named source. |
| `addAfter(name, source)` | Inserts after the named source. | Want another startup source to take precedence over Vault. |

For instance, if `application.yml` has `orders.payment.gateway.timeout=5s`, Vault has `2s`, and `VaultPropertySource` is added via `addFirst`, `Environment` typically resolves `2s`. However, **Spring Boot includes higher-precedence sources** like command-line arguments, system properties, and profile/config imports; final precedence depends on *when* the PropertySource is added and subsequent post-processing. Verify actual resolution instead of assuming Vault always wins under every setup.

When multiple contexts define `payment.gateway.timeout`, using `propertyNamePrefix` avoids unexpected collisions. Clearly delineate shared config, per-environment config, and service-specific config; avoid dumping all secrets into a flat key namespace.

### 5.2. PropertyTransformer and Nested Data

`VaultPropertySource` supports **`PropertyTransformer`**, and Spring Vault supplies utilities like `PropertyTransformers.propertyNamePrefix(...)`, `noop()`, and `removeNullProperties()`. A transformer can rename keys, strip nulls, or normalize a map to a contract. Keep custom transformers simple and unit-tested; in particular, avoid accidentally renaming two distinct keys to the same name.

For nested JSON KV data:

```json
{
  "payment": {
    "gateway": {
      "timeout": "2s"
    }
  }
}
```

PropertySource flattens nested maps so keys become accessible via dotted paths like `payment.gateway.timeout`. Adding prefix `orders.` yields `orders.payment.gateway.timeout`.

Never turn a transformer into a place that decrypts, prints, or ships secrets to a logging service. If cryptographic operations are needed, use the Transit engine with dedicated permissions at execution time.

## 6. Verifying After Loading: Confirm Values Without Leaking Secrets

Once the app boots and the source is registered, you can verify **non-sensitive keys**:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class LoadedConfigurationVerifier {
    private final Environment environment;

    public LoadedConfigurationVerifier(Environment environment) {
        this.environment = environment;
    }

    public void verify() {
        String timeout = environment.getRequiredProperty(
                "orders.payment.gateway.timeout");

        if (timeout.isBlank()) {
            throw new IllegalStateException(
                    "Required timeout is missing");
        }

        // Never log orders.payment.gateway.api-key.
        // Required values should be bound and validated at startup.
    }
}
```

`Environment.getRequiredProperty(...)` checks presence, but **does not guarantee** valid formatting or a safe environment. Enforce explicit format validation for `Duration`, URLs, booleans, numbers, and secrets; prefer typed binding via `@ConfigurationProperties`.

In a lab environment, you can inspect source names and precedence without printing values:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

for (PropertySource<?> source :
        configurableEnvironment.getPropertySources()) {

    // Print source names only in an authorized lab environment.
    System.out.println(source.getName());
}
```

This snippet assumes `configurableEnvironment` is injected/supplied in real code. In production, avoid printing the full list if source names contain paths or tenant identifiers. Never enumerate `getPropertyNames()` and log `getProperty(key)`, as that can dump secrets into logs.

## 7. When to Choose @VaultPropertySource, VaultPropertySource, or Config Data?

| Approach | Best suited when | Controls required |
| --- | --- | --- |
| **`@VaultPropertySource`** | Spring Vault Core app has a few stable paths and wants declarative `@Configuration` setup. | Ready `VaultTemplate` bean, annotation ordering, ignore-not-found, config lifecycle. |
| **`new VaultPropertySource(...)`** | Need custom source name, transformer, explicit precedence, or integration into a custom context. | Reads eagerly in constructor, bootstrap order, `addFirst/addAfter`, no auto hot-reload. |
| **Spring Cloud Vault Config Data** | Modern Spring Boot app loading multiple KV/context/profile paths via `spring.config.import=vault://` or contextual locations. | Starter/BOM alignment, profile precedence, auth setup, startup failure policy. |
| **`VaultOperations` at runtime** | Need KV on demand, Transit, PKI, dynamic secret issuance, or per-request updates. | Timeouts, retry/idempotency, response validation, per-endpoint ACLs. |
| **`LeaseAwareVaultPropertySource`** | Need leased/rotating secrets exposed in `Environment` with lifecycle tracking. | `SecretLeaseContainer`, renewal/rotation events, app must react to updates. |

Do not declare the same path in both `spring.config.import=vault://` and `@VaultPropertySource` without clear intent. Overlapping sources with identical keys can cause unexpected overrides or double reads at startup.

**Distinguish two look-alike names:** the `@VaultPropertySource` annotation and the `VaultPropertySource` Java class are related APIs in **different packages**. The annotation can register one or more property sources; the Java class can be instantiated and inserted programmatically.

## 8. Mandatory Data, Optional Data, and Loading Errors

Not every secret is mandatory at startup. Classify by business impact:

| Scenario | Recommended approach | What never to do |
| --- | --- | --- |
| Mandatory API key to accept transactions | `ignoreSecretNotFound=false` and validation before READY. | Substitute a demo string if the real secret is missing. |
| Toggleable feature flag | Can use a safe contract default; use an optional path when needed. | Uncontrolled toggling on 403 or TLS failure. |
| Secondary webhook token not yet ready | Load lazily via `VaultOperations` and defer/outbox if business permits. | Fail every startup or report "sent" when nothing was sent. |
| Token/KV missing permissions | Fix workload role, namespace, and exact ACLs. | Switch to root token or catch all exceptions and continue. |
| Vault unreachable | Fail startup for mandatory secrets; bounded retries per SLO. | Disable TLS verification or retry infinitely. |

Initializing a `VaultPropertySource` while Vault is unreachable can **block startup**. This is desirable when the secret is mandatory, but do not turn optional configuration into a startup blocker through careless placement of annotations or constructors.

`ignoreSecretNotFound=true` only ignores **missing secrets at the path** when supported by the API; it does not turn connection, auth, or permission errors into safe fallbacks. If a key inside an existing secret is missing, the constructor still creates the PropertySource; the binding/validation layer must catch it.

### 8.1. Boundary Between Config Loading and Workload Authentication

Vault infrastructure requires `VaultEndpoint`, CA trust, client authentication, and `SessionManager` before loading data. A 401/403 may stem from a wrong Kubernetes JWT audience, an AppRole lacking policies, a wrong mount, or an expired token. Never assume data is missing just because the client failed to read.

If using Vault namespaces, verify the workload's namespace and target path before blaming ACLs. Surface these errors as startup status or filtered warnings, **never exposing tokens or sensitive response bodies**.

## 9. KV v2 Modified After Startup: Does PropertySource Update Automatically?

**Not by default.** A standard `VaultPropertySource` loads key/values at initialization time. If an operator updates `secret/orders-api` with a new KV v2 version, loaded properties do not update merely because Vault recorded a new version. Nor is there any guarantee that `@Value` fields or singleton `@ConfigurationProperties` beans will rebind automatically.

Depending on requirements, choose among three approaches:

1. **Controlled restart/rollout** to load new values at startup, typically suitable for static bootstrap config.
2. **Explicit refresh/rebind mechanism**, thoroughly tested to prevent races between old and new values; never assume replacing a `PropertySource` alone updates all beans.
3. **Runtime KV reads** via `VaultKeyValueOperations` when business logic requires fresh values per operation, paired with bounded cache TTLs and error handling.

For revoked secrets, never rely on "last known good" indefinitely. Still having the old string in JVM memory does not mean the credential remains valid or authorized.

### 9.1. Dynamic Credentials: Use LeaseAwareVaultPropertySource

If a secret comes from `database/creds/orders-readonly` and carries a **lease**, do not treat it like a static KV secret. Spring Vault provides **`LeaseAwareVaultPropertySource`**, backed by `SecretLeaseContainer`, to fetch leased secrets, renew or rotate them, and update PropertySource data on events. When a lease expires or is revoked, those properties may be removed.

The annotation supports specifying renewal mode:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;
import org.springframework.vault.annotation.VaultPropertySource.Renewal;

@Configuration(proxyBeanMethods = false)
@VaultPropertySource(
        value = "database/creds/orders-readonly",
        propertyNamePrefix = "orders.db.",
        renewal = Renewal.ROTATE,
        ignoreSecretNotFound = false)
public class DatabaseCredentialsFromVaultConfiguration {
}
```

Here, dynamic credential fields such as `username` and `password` are exposed under `orders.db.`, and Spring Vault can request fresh credentials per lease rules. However, **a JDBC datasource already built with the initial username/password will not swap credentials automatically just because PropertySource updated**. You need listeners/rotation hooks for the connection pool, lease TTL checks, revocation handling, and application token lifecycle tracking. If using Spring Cloud Vault alongside automated DB credential management, avoid running two competing lifecycles.

**Do not confuse them:** `SessionManager` renews or re-authenticates the **Vault client token**; `SecretLeaseContainer` manages **dynamic secret leases**; updating a KV value in Vault does not emit events refreshing all beans.

## 10. Observability, Auditing, and Protecting Secrets in Environment

Once loaded, secrets reside in JVM memory and **Spring `Environment`**. Protect the application layer too, not just Vault policies.

- Never log the full `Environment`, `PropertySource`, or secret-bearing `@ConfigurationProperties` objects.
- Secure Actuator `/env`, `/configprops`, `/heapdump`, and management endpoints; default value masking does not replace authorization.
- Never put secret values into health endpoints, exceptions, metric tags, or trace attributes.
- Record metrics for **load successes/failures**, 403/404/network error categories, load latency, and logical path names where policy permits; **never** log response bodies or Vault tokens.
- Isolate service accounts/roles between `orders-api` and other services; policies grant `read` only on required paths.
- For credentials with TTL/leases, monitor last rotation/renewal times, credential-swap failures, and pool state.
- During incident response, correlate Vault audit logs with correlation IDs to trace workload identity, mount, operation, and timestamp without copying sensitive payloads.

Note that `VaultPropertySource.getPropertyNames()` enumerates key names; while key names are usually not secrets themselves, they can reveal system structure, tenants, or credential types. Avoid broadcasting key lists to public log streams.

## 11. End-to-End Integration Testing

Unit tests can verify `PaymentGatewayProperties` with dummy values, but proving **`VaultPropertySource` reads KV v2 accurately, discovers mounts, and respects tokens/ACLs** requires testing against a real isolated Vault. Dev Vault or Testcontainers Vault works well for basic KV v2. Never use a root token in production code; in CI, use narrowly scoped test tokens.

### 11.1. Test Cases to Cover

| Case | Setup | Expected outcome |
| --- | --- | --- |
| **Valid KV v2** | Mount `secret/`, create `secret/orders-api`, grant read. | `@VaultPropertySource` registers properties; `orders.payment.gateway.timeout` binds to `Duration`. |
| **Missing path, mandatory** | `ignoreSecretNotFound=false`, remove context. | Startup/registration fails; never falls back to dummy values. |
| **Missing path, optional** | `ignoreSecretNotFound=true`, context absent. | Loads no properties from source; feature supplies its own safe fallback. |
| **Missing key in context** | Context exists without API key. | Binding validator rejects; never treated as valid secret. |
| **Insufficient ACL** | Token lacks read or mount lookup denied. | Distinguished from missing path; never widens permissions automatically. |
| **Wrong KV v2 path** | Pass `secret/data/orders-api` as PropertySource path. | Test catches version contract mismatch. |
| **Precedence** | Same key in Vault and another source. | Resolved value matches designed `addFirst`/`addAfter` order. |
| **Prefix transformer** | `propertyNamePrefix="orders."` | Keys carry expected prefix without leaking into unintended key namespaces. |
| **Different mount/profile** | Change workload mount/namespace. | Cannot read wrong environment; right config binds in target context. |
| **Vault unreachable at startup** | Stop Vault or block endpoint before creating PropertySource. | Fail-fast/degraded policy enforced per data classification. |
| **KV changed after startup** | Run `vault kv put` with new version after beans initialize. | Already-bound values do not change automatically without refresh/restart. |
| **Dynamic credentials** | Create lease on suitable test backend. | Renewal/rotation and pool updates tested independently. |
| **Log redaction** | Trigger binding/HTTP error and inspect test logs. | No Vault token, real API key, or response body appears. |

### 11.2. Unit Testing Binding Without Vault

To verify **key mapping and validation** of `@ConfigurationProperties`, you do not always need a running Vault:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;

class PaymentGatewayPropertiesBindingTest {

    @Test
    void bindsPrefixedSettings() {
        MapConfigurationPropertySource properties =
                new MapConfigurationPropertySource(Map.of(
                    "orders.payment.gateway.api-key", "fake-test-key",
                    "orders.payment.gateway.timeout", "2s"));

        PaymentGatewayProperties actual = new Binder(properties)
                .bind("orders.payment.gateway",
                      PaymentGatewayProperties.class)
                .orElseThrow();

        assertEquals("fake-test-key", actual.apiKey());
        assertEquals(Duration.ofSeconds(2), actual.timeout());
    }
}
```

The test above verifies record binding and validation, **not** Vault permissions or `VaultPropertySource` behavior. It should run fast on every commit. Integration tests against a real Vault remain necessary to verify URLs, TLS, workload auth, KV v2, mount discovery, and how Spring registers the PropertySource.

### 11.3. Hands-On Exercise

Design `orders-api` using two contexts:

```text
secret/orders-api/common
secret/orders-api/dev
```

Requirements:

1. Write `payment.gateway.timeout` and `payment.gateway.api-key` into `common`, and a safe override value in `dev`.
2. Register **two `VaultPropertySource` instances** with distinct names and `propertyNamePrefix="orders."`.
3. Order `addFirst`/`addAfter` so that when running `dev`, `dev` overrides `common`, and prove it with a test.
4. Grant the workload read access only to the two KV v2 paths, distinguishing ACL paths from PropertySource paths.
5. Test missing required key, Vault HTTP 403, and Vault unreachable; describe the startup failure policy.
6. Update KV after startup and explain why already-bound values do not auto-update.
7. Compare this setup against `spring.config.import=vault://` when an application already uses Spring Cloud Vault.

**Passing criteria:** Specify exact KV v2 paths, property source/annotation registration code, least-privilege policy, typed binding results, and security failure cases. Do not merely show the app reading secrets with a lab root token.

## 12. Common Implementation Pitfalls

| Error | Cause | Fix |
| --- | --- | --- |
| `VaultPropertySource` cannot find path | Wrong mount, unnecessary `data/`, missing secret, or wrong namespace. | Check logical path `secret/orders-api` and KV version. |
| 403 even though CLI reads fine | CLI uses admin token instead of workload token, missing KV v2 policy, or blocked mount lookup. | Compare actual identity/policy and `sys/internal/ui/mounts` if needed. |
| `@VaultPropertySource` does nothing | Missing `vaultTemplate` bean, config class not scanned, or wrong bean timing. | Register Vault infrastructure earlier; verify `vaultTemplateRef`. |
| Property exists in `Environment` but bean gets null | PropertySource added after binding, wrong prefix, or key mismatch. | Load before bean initialization; check binding prefix and precedence. |
| Vault value overridden by another source | PropertySource order differs from expectations. | Use `MutablePropertySources` with explicit ordering and tests. |
| Secret missing yet app still starts | Annotation defaults to ignoring missing secrets or bean lacks key validation. | Set `ignoreSecretNotFound=false` for mandatory paths; validate each key. |
| App fails startup on brief Vault blip | PropertySource reads eagerly on creation and secret is treated as mandatory. | Add HA/timeouts or move optional config to lazy loading. |
| KV rotated yet HTTP client uses old key | PropertySource is static and beans do not auto-refresh. | Controlled restart/rebind, or runtime reads per contract. |
| New DB password yet pool unchanged | PropertySource updates do not reconfigure JDBC pools. | Wire lease container listener/rotation hooks to the datasource. |
| Secret appears in Actuator/logs | Exposed `Environment`, record `toString()`, or debug logging. | Lock down endpoints, redact, log safe metadata only. |

## 13. Production Deployment Checklist

- [ ] Clear decision on which config is mandatory at startup vs. allowed to load lazily.
- [ ] Vault runs over HTTPS with verified CA/hostname, workload client auth, and proper token lifecycle.
- [ ] KV v2 mounted at the expected path; paths passed to `VaultPropertySource` **omit** `data/`.
- [ ] Workload has only `read` on `secret/data/<context>`; mount discovery is verified.
- [ ] Single proper `VaultTemplate` bean exists without duplicate clients using mismatched TLS/namespaces.
- [ ] Annotation vs. programmatic registration chosen to match precedence and bootstrap requirements.
- [ ] Mandatory keys have validation; `ignoreSecretNotFound` is configured intentionally.
- [ ] Avoid overlapping sources if Spring Cloud Vault Config Data already loads the same properties.
- [ ] Property names/prefixes and profiles tested so wrong-environment secrets cannot leak across profiles.
- [ ] KV/dynamic lease rotation has an actual refresh/restart or listener path updating consumer beans.
- [ ] Secrets/tokens never appear in logs, Actuator, metrics, exceptions, or test fixtures.
- [ ] Unit tests cover binding, integration tests cover KV v2/ACLs, and outage tests cover unavailable Vault.

**Key takeaway:** `VaultPropertySource` **brings Vault data into Spring's `Environment`** without turning every Vault capability into static properties. Success in practice means: **using the right logical path, recognizing KV v2 properly, enforcing workload-scoped ACLs, registering the PropertySource at the right time and precedence, binding and validating values, and managing secret refresh according to real lifecycles.**

### Official References

- Spring Vault — Property Sources: https://docs.spring.io/spring-vault/reference/vault/propertysource.html
- Spring Vault — `VaultPropertySource` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html
- Spring Vault — `@VaultPropertySource` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html
- Spring Vault — `LeaseAwareVaultPropertySource` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html
- Spring Vault — `PropertyTransformers` Javadoc: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/util/PropertyTransformers.html
- Spring Vault — Authentication: https://docs.spring.io/spring-vault/reference/vault/authentication.html
- Spring Cloud Vault — Config Data: https://docs.spring.io/spring-cloud-vault/reference/config-data.html
