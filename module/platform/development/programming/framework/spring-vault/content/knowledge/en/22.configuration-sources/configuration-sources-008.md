# Mapping Nested Values to Application Properties in Spring Vault

Java applications using **Spring Vault** to access HashiCorp Vault can place sensitive configuration inside the KV secrets engine instead of putting passwords, API keys, or connection details into `application.yml`. When a secret contains nested JSON, how does Spring understand `gateway.tls.enabled`, `payments.retry.delays[0]`, or map them into a typed Java record?

This lesson belongs to the **Configuration Sources** chapter of the **SPRING_VAULT** module. Its goal is to distinguish KV v1/v2 response envelopes from actual secret data, understand how `VaultPropertySource` flattens maps and lists, configure prefixes and source precedence, use Spring `Environment` and Spring Boot `@ConfigurationProperties`, handle tricky cases (lists, special maps, name collisions), and understand configuration update limits during Vault rotation.

> **Principle:** Spring Vault **loads** secrets and exposes property keys; the Spring Boot Binder **converts** those key/value pairs into Java objects. Updating data in Vault does not mean already-initialized Spring beans automatically change.

## 1. Three data layers of KV v2

Suppose mount `secret/` is **KV v2**, with logical path `secret/payments/runtime`. The Vault HTTP API actually reads the secret via `GET /v1/secret/data/payments/runtime`. Example response (secret redacted):

~~~json
{
  "request_id": "f2e3...",
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "data": {
      "gateway": {
        "url": "https://gateway.internal.example",
        "connect-timeout": "3s",
        "tls": {"enabled": true}
      },
      "retry": {
        "max-attempts": 3,
        "delays": ["200ms", "1s"]
      },
      "credentials": {
        "api-key": "<REDACTED>"
      }
    },
    "metadata": {
      "version": 4,
      "created_time": "2026-11-25T00:00:00Z"
    }
  }
}
~~~

There are three groups of fields:

| Data region | Contents | Is it business config? |
| --- | --- | --- |
| `response.data.data` | Application-stored maps `gateway`, `retry`, `credentials`. | **Yes.** This is the data to feed into the property source. |
| `response.data.metadata` | Version, creation timestamp, and KV v2 metadata. | **No** for typical configuration binding. |
| `request_id`, `lease_id`, `lease_duration` | Vault HTTP response envelope. | Not application settings like timeouts or retries. |

`VaultPropertySource` and Spring Vault's KV mechanism know how to extract the **secret payload**, rather than forcing callers to query `data.data.gateway.url`. After flattening, the property becomes `gateway.url`, or `payments.gateway.url` if the application adds a prefix.

**Path reminder:** when creating `VaultPropertySource` or `@VaultPropertySource` for **KV v2**, pass the **logical path** `secret/payments/runtime`—**do not manually insert `data/`**. In the Vault ACL policy, the actual path still requires `read` capability on `secret/data/payments/runtime`. These two rules do not conflict because one is the path Spring Vault manages, and the other is Vault's REST API path.

## 2. Flattening maps and lists into property names

Spring Vault provides `org.springframework.vault.support.JsonMapFlattener`. It converts nested `Map<String,Object>` structures into a flat map whose keys are **paths to values**.

Input is the business map (excluding the envelope):

~~~json
{
  "gateway": {
    "url": "https://gateway.internal.example",
    "connect-timeout": "3s",
    "tls": {"enabled": true}
  },
  "retry": {
    "max-attempts": 3,
    "delays": ["200ms", "1s"]
  },
  "credentials": {"api-key": "<REDACTED>"}
}
~~~

Equivalent flattened output:

~~~properties
gateway.url=https://gateway.internal.example
gateway.connect-timeout=3s
gateway.tls.enabled=true
retry.max-attempts=3
retry.delays[0]=200ms
retry.delays[1]=1s
credentials.api-key=<REDACTED>
~~~

| Source type | Key rule | Example |
| --- | --- | --- |
| Scalar (String, number, boolean) | Keeps path to leaf. | `gateway.url`, `retry.max-attempts`, `gateway.tls.enabled`. |
| Map containing Map | Joins branches with dots. | `gateway.tls.enabled`. |
| List of values | Uses indices `[0]`, `[1]`… | `retry.delays[0]`, `retry.delays[1]`. |
| List of Maps | Uses index followed by field name. | `clients[0].name`, `clients[1].timeout`. |
| Key already containing dots | Risk of colliding with flattened paths. | `"gateway.url"` vs. `{"gateway":{"url":...}}`. |

### 2.1. Java example using JsonMapFlattener

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.vault.support.JsonMapFlattener;

public final class FlattenExample {

    public static void main(String[] args) {
        Map<String, Object> data = Map.of(
                "gateway", Map.of(
                        "url", "https://gateway.internal.example",
                        "tls", Map.of("enabled", true)),
                "retry", Map.of(
                        "max-attempts", 3,
                        "delays", List.of("200ms", "1s")));

        Map<String, Object> properties = JsonMapFlattener.flatten(data);

        System.out.println(properties.get("gateway.url"));      // Illustrative URL.
        System.out.println(properties.get("gateway.tls.enabled")); // true
        System.out.println(properties.get("retry.delays[0]"));   // 200ms
    }
}
~~~

`flatten(...)` preserves leaf values as appropriate `Object` instances; `flattenToStringMap(...)` returns `Map<String,String>`. This is a **key-restructuring** step, not password decryption or automatic conversion of `"3s"` into a `Duration`. Type conversion occurs when the Binder or conversion service consumes the properties.

In real applications, **never log the entire** `properties` or input map because they may contain bearer tokens and passwords.

### 2.2. Avoiding name collisions

Here is JSON with two ways of representing the same flat key:

~~~json
{
  "gateway.url": "https://a.example",
  "gateway": {
    "url": "https://b.example"
  }
}
~~~

When flattened, both become `gateway.url`. Never rely on map iteration order to decide which value wins. Choose **one consistent schema**: store either nested objects or flat keys, never both overlapping.

## 3. VaultPropertySource reads secrets and feeds Environment

`VaultPropertySource` lives in package `org.springframework.vault.core.env` and extends `EnumerablePropertySource`. Spring Vault provides constructors reading secrets via `VaultOperations`/`VaultTemplate`:

~~~java
import org.springframework.vault.core.env.VaultPropertySource;

// vaultTemplate is already configured with Vault URL, TLS, and ClientAuthentication.
VaultPropertySource source =
        new VaultPropertySource(
                vaultTemplate, "secret/payments/runtime");
~~~

The property source reads data upon **initialization**, flattening nested maps into keys such as `gateway.url` and `retry.delays[0]`. It does not automatically add keys to Spring `Environment` until it is **registered**.

To access Vault KV v2, Spring Vault may need to inspect mount metadata via `sys/internal/ui/mounts/...`. Therefore, the workload token needs access to the actual secret path and the Vault environment must allow mount detection. Do not widen ACLs indiscriminately when an error occurs; identify which specific request was denied.

### 3.1. Registering with @VaultPropertySource

Concise declaration on a `@Configuration` class:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
        value = "secret/payments/runtime",
        propertyNamePrefix = "payments.",
        ignoreSecretNotFound = false)
public class PaymentVaultConfiguration {
}
~~~

The annotation contributes the property source to Spring `Environment`. `propertyNamePrefix` is **concatenated verbatim** onto flattened property names; with `"payments."` you get:

~~~properties
payments.gateway.url=https://gateway.internal.example
payments.gateway.connect-timeout=3s
payments.gateway.tls.enabled=true
payments.retry.max-attempts=3
payments.retry.delays[0]=200ms
payments.retry.delays[1]=1s
payments.credentials.api-key=<REDACTED>
~~~

**The prefix does not change the Vault path.** `payments.` merely organizes property names. If you write `propertyNamePrefix="payments"` (without a trailing dot), the key becomes `paymentsgateway.url` and will not match the prefix the Binder looks for.

`ignoreSecretNotFound` defaults to **true** on the annotation. When this secret is mandatory, set it to `false` and handle startup failures. Never substitute empty values for credentials just to let the application keep running.

### 3.2. Reading via Environment

~~~java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class PaymentEndpoint {

    private final String url;

    public PaymentEndpoint(Environment env) {
        String configured = env.getRequiredProperty(
                "payments.gateway.url");

        if (!configured.startsWith("https://")) {
            throw new IllegalStateException("Endpoint must use HTTPS");
        }

        this.url = configured;
    }

    public String url() {
        return url;
    }
}
~~~

You can use `@Value("${payments.gateway.url}")` if the source is already registered when the bean initializes. For multi-branch configuration, prefer `@ConfigurationProperties` rather than creating dozens of `@Value` annotations.

### 3.3. Placeholders in paths

~~~java
@Configuration
@VaultPropertySource(
        value = "secret/${my.vault.context:payments}/runtime",
        propertyNamePrefix = "payments.",
        ignoreSecretNotFound = false)
class ContextualVaultProperties {
}
~~~

`my.vault.context` must come from a **previously registered** property source, such as environment variables or system properties. If absent, the path falls back to `secret/payments/runtime`. Do not expect to use a property inside this very Vault secret to compute its own path: that causes a bootstrap circular dependency.

## 4. Binding nested JSON to Spring Boot @ConfigurationProperties

`Environment` lets you retrieve individual properties as Strings/Objects, whereas the Spring Boot **Binder** turns them into structured Java objects. Example with **Spring Boot 3.x and Java 17+**, using a record:

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payments")
public record PaymentProperties(
        Gateway gateway,
        Retry retry,
        Credentials credentials) {

    public record Gateway(URI url, Duration connectTimeout, Tls tls) {
    }

    public record Tls(boolean enabled) {
    }

    public record Retry(int maxAttempts, List<Duration> delays) {
    }

    public record Credentials(String apiKey) {
    }
}
~~~

Registering the configuration bean:

~~~java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
class PaymentPropertiesRegistration {
}
~~~

Using it in a service:

~~~java
import org.springframework.stereotype.Service;

@Service
public final class PaymentService {

    private final PaymentProperties properties;

    public PaymentService(PaymentProperties properties) {
        this.properties = properties;
    }

    public void printSafeSettings() {
        System.out.println(properties.gateway().url().getScheme());
        System.out.println(properties.gateway().connectTimeout());
        System.out.println(properties.retry().maxAttempts());
        System.out.println(properties.retry().delays().get(0));

        // Do not log properties.credentials().apiKey().
    }
}
~~~

Mapping result:

| Flattened and prefixed property | Record field | Type conversion |
| --- | --- | --- |
| `payments.gateway.url` | `gateway.url` | URL String → `URI`. |
| `payments.gateway.connect-timeout` | `gateway.connectTimeout` | `"3s"` → 3-second `Duration`. |
| `payments.gateway.tls.enabled` | `gateway.tls.enabled` | `true` → `boolean`. |
| `payments.retry.max-attempts` | `retry.maxAttempts` | Integer → `int`. |
| `payments.retry.delays[0]` | `retry.delays.get(0)` | `"200ms"` → `Duration`. |
| `payments.retry.delays[1]` | `retry.delays.get(1)` | `"1s"` → `Duration`. |
| `payments.credentials.api-key` | `credentials.apiKey` | Credential → `String` (sensitive). |

`JsonMapFlattener` does not convert kebab-case to camelCase itself. **Spring Boot relaxed binding** is what matches `connect-timeout` with `connectTimeout`.

Never call `toString()` on `PaymentProperties` in logs: the record contains `apiKey` and the default `toString()` can expose it. For production credentials, consider isolating the secret object and passing it directly to consumers.

### 4.1. Validation and missing data

A secret might lack `gateway.url`, contain a malformed timeout, or have an empty `retry.delays`. After binding, validate required invariants and fail startup if mandatory configuration is invalid. You can use `@Validated` + Jakarta Bean Validation if the project configures the corresponding dependencies and annotations.

`@ConfigurationProperties` belongs to **Spring Boot**, not Spring Vault core. If you use plain Spring Framework with only `VaultTemplate`, you can read via `Environment` and convert manually, or integrate the Binder separately. Do not assume adding only the `spring-vault-core` dependency enables Spring Boot-style record binding.

## 5. Controlling source order with MutablePropertySources

When multiple sources supply `payments.gateway.url` (Vault, YAML, environment variables), **precedence order** determines which value wins.

Example programmatic registration during an appropriate bootstrap phase:

~~~java
import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.env.MutablePropertySources;
import org.springframework.vault.core.env.VaultPropertySource;

GenericApplicationContext context = new GenericApplicationContext();
MutablePropertySources sources =
        context.getEnvironment().getPropertySources();

// vaultTemplate is already created and authenticated beforehand, without
// depending on the very secret waiting to be loaded.
VaultPropertySource vaultSource = new VaultPropertySource(
        "vault-payments",
        vaultTemplate,
        "secret/payments/runtime");

// The Vault source is searched first in this example.
sources.addFirst(vaultSource);

String url = context.getEnvironment()
        .getRequiredProperty("gateway.url");

// This only illustrates property source ordering; production requires
// registration before context.refresh() and bean binding.
~~~

| `MutablePropertySources` API | Meaning |
| --- | --- |
| `addFirst(source)` | Gives the new source highest priority. |
| `addLast(source)` | Gives the new source lower priority than existing sources. |
| `addBefore(name, source)` | Inserts the source before the named source. |
| `addAfter(name, source)` | Inserts the source after the named source. |
| `replace(name, source)` | Replaces a source with another. |

Given:

~~~properties
# Vault source (higher priority)
gateway.url=https://vault.example

# YAML source (lower priority)
gateway.url=https://yaml.example
~~~

`Environment.getProperty("gateway.url")` returns `https://vault.example`. However, this **does not mean** Spring merges two JSON objects before binding. Keys are resolved individually by property name and Binder rules.

### 5.1. Lists generally replace wholly, not element-by-element

A subtle trap:

~~~properties
# application.yml expressed in flat form:
payments.retry.delays[0]=200ms
payments.retry.delays[1]=1s
~~~

A higher-priority source defines only:

~~~properties
payments.retry.delays[0]=500ms
~~~

When the Binder binds `List<Duration>`, Spring Boot normally uses **the list from the higher-priority source**, without merging `[1]` from the lower-priority source. With `Map`, distinct keys from multiple sources can combine, while **for the same key** the higher-priority source wins. Therefore, whenever changing precedence, test both **values** and **resulting object shapes**.

### 5.2. Annotation order can be unpredictable

When using multiple `@VaultPropertySource` annotations across component-scanned `@Configuration` classes, registration order is not always easy to control. When strict precedence is required, prefer `MutablePropertySources` explicitly or Spring Cloud Vault ConfigData during bootstrap.

Do not blindly call `addFirst` in every application: some systems need environment overrides for emergency handling, while others require Vault to be the authoritative source for credentials. Choose the rule to fit operational policy.

## 6. Spring Vault core vs. Spring Cloud Vault ConfigData

Both Spring Vault core and Spring Cloud Vault can feed secrets into `Environment`, at different levels of integration:

| Option | Advantage | Caveat |
| --- | --- | --- |
| `@VaultPropertySource` | Used directly in Spring configuration; fits apps that already have `VaultTemplate`. | Requires proper initialization ordering of sources and consumers. |
| `new VaultPropertySource(...)` | Explicit control over path and position in `MutablePropertySources`. | Must ensure Vault client/TLS/auth are ready at bootstrap time. |
| Spring Cloud Vault `spring.config.import` | Spring Boot imports Vault contexts via ConfigData early. | Requires compatible Spring Boot/Cloud starters and versions. |
| `VaultTemplate.opsForKeyValue(...)` | Business code receives secret objects, metadata, and versions directly. | Does not feed maps into `Environment` or the binder automatically. |

Spring Cloud Vault example with the matching dependency present:

~~~yaml
spring:
  application:
    name: payments-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      kv:
        enabled: true
        backend: secret
~~~

`vault://` loads default context paths by application/profile. You can specify contextual paths and prefixes via ConfigData features:

~~~yaml
spring:
  config:
    import: "vault:///secret/payments/runtime?prefix=payments."
~~~

This is **Spring Cloud Vault configuration**, not a Spring Vault core annotation. Verify the actual context path, KV backend, version, and auth setup in deployment. Never manually insert `data/` into the logical path just because the Vault KV v2 REST API uses that segment.

If ConfigData already loads a path, adding a separate `@VaultPropertySource` for the same path can create duplicate sources and confusing precedence; choose one coherent strategy.

## 7. Nested data patterns requiring dedicated testing

### 7.1. Lists of objects

~~~json
{
  "gateway": {
    "endpoints": [
      {"name": "primary", "url": "https://primary.internal"},
      {"name": "backup", "url": "https://backup.internal"}
    ]
  }
}
~~~

After flattening:

~~~properties
gateway.endpoints[0].name=primary
gateway.endpoints[0].url=https://primary.internal
gateway.endpoints[1].name=backup
gateway.endpoints[1].url=https://backup.internal
~~~

This can bind to `List<Endpoint>` given the right Java model. Missing required fields or non-contiguous indices should be validated; never treat an empty list as valid configuration by default.

### 7.2. Maps with keys containing dots

~~~json
{
  "limits": {
    "api.v1": {"requests": 100}
  }
}
~~~

Standard flattening produces `limits.api.v1.requests`; the Binder may interpret `api.v1` as nested levels rather than a literal `Map` key. If business keys must keep dots, check Spring Boot's bracket map syntax or normalize the schema to safe keys (`api-v1`) before loading.

### 7.3. Nulls, empty maps, and empty lists

Flat properties do not preserve every distinction among `null`, absent branches, empty maps, and empty lists. `Environment.getProperty(...) == null` is not always enough to tell why. When full JSON fidelity must be preserved, read directly via `VaultTemplate`/`VaultKeyValueOperations` and parse according to your own schema instead of forcing everything into application properties.

### 7.4. One key appearing in multiple forms

Avoid having both:

~~~json
{
  "gateway.url": "https://flat.example",
  "gateway": {"url": "https://nested.example"}
}
~~~

Both branches flatten to `gateway.url`; the final value can depend on map iteration order. Never rely on accidental behavior: define naming conventions and test colliding fixtures.

## 8. Secret changes: does the property source update beans?

A common misconception: updating KV v2 in Vault immediately updates `@Value` or `@ConfigurationProperties` fields in running beans.

In reality, there are multiple layers:

1. Vault KV v2 creates a **new data version**.
2. Standard `VaultPropertySource` **reads data upon creation** and does not automatically receive real-time KV changes.
3. `LeaseAwareVaultPropertySource` or renewal/rotation mechanisms can update the **active property source** when handling events, depending on backend and configuration.
4. Standard `@Value` injects a value when the bean initializes; it does not automatically re-inject.
5. `@ConfigurationProperties` typically binds at bean creation; it does not rebind merely because a property source changed.
6. If consumers need runtime updates, implement corresponding **refresh/rebinding or rotation callbacks** and verify connections actually switch to new credentials.

### 8.1. Renewal/rotation on @VaultPropertySource

`@VaultPropertySource` has a `renewal` attribute, defaulting to `Renewal.OFF`. For dynamic database secrets, e.g.:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;
import org.springframework.vault.annotation.VaultPropertySource.Renewal;

@Configuration
@VaultPropertySource(
        value = "database/creds/reporting",
        propertyNamePrefix = "reporting.",
        renewal = Renewal.ROTATE)
class ReportingVaultPropertySource {
}
~~~

This example involves **leased dynamic secrets**, not static KV v2 (which does not always have a `lease_id`). When credentials rotate, the property source can receive new values; an already-open JDBC pool does not automatically replace usernames/passwords on existing connections.

If pools or clients must update along with secret lifecycles, consider `SecretLeaseContainer` and listeners/`ManagedSecret` (where version-supported), verify consumers connect cleanly with new credentials before reporting `readiness=READY`, and avoid blocking renewal threads with long-running JDBC work.

## 9. Troubleshooting: schema, path, prefix, and order errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `getProperty("data.data.gateway.url")` is null | Confusing KV v2 envelope with business data already unwrapped by the property source. | Look up `gateway.url`, or `payments.gateway.url` if prefixed. |
| `payments.gateway.url` is null | Prefix missing trailing dot, wrong path, source not added, or key missing. | Check `propertyNamePrefix="payments."` and bootstrap timing. |
| HTTP 403 creating VaultPropertySource | Token lacks ACL, wrong namespace/mount, or mount lookup denied. | Check Vault ACLs on `secret/data/...` and mount lookup; never use root as a quick fix. |
| HTTP 404 / secret not found | Wrong path/mount or key not written. | Check logical path, KV version, and `ignoreSecretNotFound`. |
| Bean record has null fields | Binder did not run, wrong model/prefix, or missing field. | Check `@EnableConfigurationProperties`, property keys, and validation. |
| `Duration` fails to parse | String does not match duration syntax or unexpected data type. | Use `3s`, `200ms`, `1m` per Binder format. |
| List loses elements | Higher-priority source replaces the entire list. | Declare the full list and test precedence. |
| API key logged to console | Printing `Map`/`Environment` or record `toString()`. | Redact and avoid exposing Actuator env values. |
| Vault rotated but bean retains old password | Source and bean lifecycles differ; missing rebind/consumer update. | Implement callbacks/reload and perform controlled pool replacement. |
| App starts even though required secret is missing | `ignoreSecretNotFound` defaults to true with no validation. | Set `false` and validate required config at startup. |
| Config valid yet unexpected precedence | Multiple Vault paths/YAML/config imports share property names. | Check `PropertySources` order; use prefixes or explicit insertion order. |

### 9.1. Inspecting property names only

`VaultPropertySource` provides `getPropertyNames()`. When checking, verify only key existence without printing sensitive values:

~~~java
import java.util.Arrays;
import org.springframework.vault.core.env.VaultPropertySource;

// source is a VaultPropertySource already created with VaultTemplate.
String[] names = source.getPropertyNames();

if (!Arrays.asList(names).contains("gateway.url")) {
    throw new IllegalStateException("Missing gateway.url");
}
~~~

Never print the whole `source`, secret `Map`s, or exceptions containing HTTP bodies/tokens when debugging.

## 10. Integration testing against Vault

Use an isolated test Vault environment with KV v2 mount `secret/` and a policy allowing reads only on `secret/data/payments/runtime`. Test using the workload token, not only the Vault root token.

| Test case | Input data | Expected outcome |
| --- | --- | --- |
| Nested map | `gateway.tls.enabled = true` inside nested map. | `payments.gateway.tls.enabled` exists and binds as boolean. |
| List | `retry.delays = ["200ms","1s"]`. | Has `[0]`/`[1]` and binds to `List<Duration>`. |
| Scalar conversion | `"connect-timeout": "3s"`. | Binds to `Duration.ofSeconds(3)`. |
| Wrong prefix | Use `"payments"` instead of `"payments."`. | Test catches wrong key; fix prefix. |
| KV2 API path | Annotation logical path differs from ACL REST path. | Source reads cleanly when ACL is right; no manual `data/` in annotation. |
| Source priority | Same key in Vault and application YAML. | Environment receives value from the higher-priority source. |
| List override | Higher-priority source sets only `delays[0]`. | Binder applies list replacement rule without silent merging. |
| Missing secret | `ignoreSecretNotFound=false`, nonexistent key. | Initialization fails per policy; never silently uses null credentials. |
| Secret refresh | Modify Vault value after beans are created. | Verify whether source and beans change; implement refresh if needed. |
| Collision | Flat key and nested key collide after flattening. | Test suite detects ambiguous data and rejects schema. |

### 10.1. Scenario exercises

**A.** Vault KV v2 returns:

~~~json
{
  "data": {
    "data": {
      "service": {
        "port": 8443,
        "tls": {"enabled": true}
      }
    },
    "metadata": {"version": 2}
  }
}
~~~

The annotation sets `propertyNamePrefix="internal."`. What are the property names?

**Answer:** `internal.service.port` and `internal.service.tls.enabled`; not `internal.data.data.service.port` or `internal.metadata.version`.

**B.** Vault contains `{"retry":{"delays":["100ms","500ms"]}}`. Why is `retry.delays.0` not found?

**Answer:** Lists flatten to `retry.delays[0]` and `retry.delays[1]`; use bracket notation.

**C.** `@VaultPropertySource("secret/payments/runtime")` has no prefix, while the bean binds `@ConfigurationProperties(prefix="payments")`. What happens?

**Answer:** The source supplies `gateway.*` while the binder looks for `payments.gateway.*`, causing missing configuration. Add `propertyNamePrefix="payments."` or adjust schema/binding accordingly.

**D.** The Vault property source updated its password, yet the `PaymentProperties` bean still holds the initial password. Why?

**Answer:** Binding usually happens when beans are initialized; updating a property source does not automatically rebind beans. You need a refresh or rotation callback to deliver new credentials to consumers.

**E.** Two sources set `payments.retry.delays`: the higher-priority source has only index 0, while the lower-priority source has indices 0 and 1. Can you assume the Binder concatenates both lists?

**Answer:** No. Lists are normally replaced wholesale by the higher-priority source; test and declare complete lists in the authoritative source.

**F.** A secret contains both `"service.url"` and `{"service":{"url":...}}`. What is the risk?

**Answer:** Both branches can flatten to the same flat key, causing a collision. Standardize naming and avoid duplicate representations.

## 11. Security and operations

When bringing Vault data into `Environment`, secrets reside in application memory, flow through property binding, and can leak into error reports or monitoring if misconfigured.

- Grant Vault tokens **read permission only on the exact required API paths**; never use root tokens or wildcard policies for convenience.
- Keep `VaultTemplate` communicating over valid TLS; never disable certificate verification.
- Never commit tokens, passwords, SecretIDs, or credential JSON into Git; use proper workload authentication (AppRole, Kubernetes, GCP, AWS...).
- Never log raw Vault responses, property maps, record `toString()` outputs containing API keys, or `Environment` dumps.
- Secure Actuator endpoints such as `/actuator/env` and `/actuator/configprops` safely; never expose secret values.
- During rotation, track both **Vault state** and **which credentials consumers currently use**; do not treat source refresh alone as end-to-end success.
- Avoid circular dependencies: creating the Vault client requires bootstrap properties present **before** reading secrets; Vault cannot provide the exact information needed to reach Vault without an independent bootstrap mechanism.
- If a secret is mandatory configuration, fail startup or keep `readiness=false` rather than substituting empty strings or dummy values as credentials.

## 12. Summary and official references

- `VaultPropertySource` loads secret data into Spring `Environment`; for KV v2, use the **logical path** without manually inserting `data/`.
- `JsonMapFlattener` converts nested maps into **dot notation** (`gateway.tls.enabled`) and lists into **bracket notation** (`retry.delays[0]`).
- `propertyNamePrefix` prepends strings **verbatim**; to create dot hierarchies use `"payments."` rather than `"payments"`.
- **Spring Boot** `@ConfigurationProperties` binds flat keys to Java records/objects and converts types including `Duration`, `URI`, `boolean`, and lists.
- **Precedence** determines the value of colliding property keys; lists across sources typically do **not** merge by index.
- **Binding and refreshing are distinct**: changing a secret in Vault does not update already-bound Java beans without a reload/rotation strategy.
- Test schema, paths, types, prefixes, precedence, and consumer rotation using a least-privilege workload token.

Official documentation:

1. [Spring Vault – Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html): `VaultPropertySource`, `@VaultPropertySource`, logical KV paths, and precedence.
2. [Spring Vault – VaultPropertySource API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html): constructors, `flattenMap`, `getPropertyNames()`.
3. [Spring Vault – JsonMapFlattener API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/JsonMapFlattener.html): nested maps/lists and flattening syntax.
4. [Spring Vault – @VaultPropertySource API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html): prefix, renewal, ignoreSecretNotFound.
5. [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): Binder, relaxed binding, list/map precedence.
6. [Spring Cloud Vault – ConfigData](https://docs.spring.io/spring-cloud-vault/reference/config-data.html): ConfigData imports and contextual locations.
7. [HashiCorp Vault – KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versioned KV and metadata.

Understanding **Vault data layers**, **flattening rules**, **Spring property naming**, and **bean lifecycles** helps applications map nested configuration accurately, reduce runtime errors, and manage secrets securely.
