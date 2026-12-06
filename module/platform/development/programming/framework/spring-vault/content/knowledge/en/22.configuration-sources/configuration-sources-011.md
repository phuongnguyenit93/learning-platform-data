# Re-reading Environment and Limits of Values Already Bound to Beans

When Spring Vault or Spring Cloud Vault brings secrets from HashiCorp Vault into **Spring `Environment`**, an application can retrieve properties via `Environment.getProperty(...)`, `@Value`, or `@ConfigurationProperties`. However, these three approaches **do not share the same update behavior**. If a value in Vault changes while the program is running, a fresh read from `Environment` *can* return the new value once the `PropertySource` is refreshed; meanwhile, a field assigned at bean creation time or a client built with the old configuration typically retains the old value.

This is the topic of the **Configuration Sources** chapter in the `SPRING_VAULT` module: Java applications using `VaultTemplate` and workload authentication to access KV secrets, manage tokens and leases, Transit encryption, PKI, and secure operations. This lesson focuses on the **boundary between a changing configuration source and state already assigned to application objects**. Understanding that boundary prevents incidents when rotating database passwords, API keys, certificates, or changing configuration at runtime.

## 1. Three data layers never to confuse

Suppose the `orders-service` application fetches `gateway.url` and `gateway.api-key` from KV v2. Separate the three layers:

| Layer | Component | Where is data held? | What happens when Vault changes? |
| --- | --- | --- | --- |
| **Vault storage** | KV v2 or dynamic secrets engine | On the Vault server, by mount, path, version, or lease | New version exists on Vault, though clients may not have received it yet |
| **Spring PropertySource / Environment** | `VaultPropertySource`, `LeaseAwareVaultPropertySource`, Spring Cloud Vault Config Data | In `Environment`'s `PropertySource` collection and its caching mechanics | Holds new data only when that source is actually updated/reloaded and not shadowed by a higher-priority source |
| **Bean / created resource** | `@Value` fields, `@ConfigurationProperties`, HTTP clients, HikariCP, TLS `SSLContext` | In Java fields, object snapshots, or open connections | Does not change automatically merely because `Environment` has a new value |

```mermaid
flowchart LR
    A["Vault KV v2 or dynamic secret"] --> B["Vault PropertySource / Config Data"]
    B --> C["Spring Environment"]
    C --> D["getProperty() at call time"]
    C --> E["@Value / constructor assignment at bean creation"]
    C --> F["@ConfigurationProperties at bind time"]
    E --> G["Initialized Client / DataSource"]
    F --> G
    A -. "New version does not automatically propagate across all layers" .-> G
```

The term **"re-read"** requires context: `Environment.getProperty` only looks up values in existing `PropertySource` entries in precedence order. It **does not mean sending a fresh HTTP GET to Vault on every call**. To see a new secret, first verify that the Vault source in `Environment` has been updated via refresh, rotation, or an explicit reload operation.

## 2. Initializing Vault configuration in Spring Boot

Example of Spring Cloud Vault using Config Data (on a supporting Spring Boot/Spring Cloud Vault version):

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-config-reader
        kubernetes-path: kubernetes
      kv:
        enabled: true
        backend: secret
        backend-version: 2
        application-name: orders-service
```

In a test environment, Vault might store a KV v2 secret at logical key `orders-service` under mount `secret`:

```http
GET /v1/secret/data/orders-service HTTP/1.1
Host: vault.internal.example:8200
X-Vault-Token: <VALID_VAULT_TOKEN>
```

```json
{
  "data": {
    "data": {
      "gateway.url": "https://gateway-v1.internal.example",
      "gateway.api-key": "example-value-do-not-use"
    },
    "metadata": {
      "version": 1
    }
  }
}
```

`secret` is the **mount**, `orders-service` is the **KV logical key**, and `gateway.url` is the **property name** exposed to `Environment`. When calling KV v2 directly, the HTTP path includes `data/`; with `VaultOperations.opsForKeyValue("secret", KV_2).get("orders-service")`, the library builds the proper KV v2 path automatically. Do not confuse configuration paths with the login path `/v1/auth/kubernetes/login`.

Spring Cloud Vault may also load the default context, application-name context, and profile contexts per configuration. Having multiple sources containing `gateway.url` makes the observed value depend on **precedence order**; never assume a newly edited Vault value automatically beats environment variables, command-line arguments, or another property source.

## 3. Reading `Environment` at point of use

A bean holding an `Environment` reference can read the current value whenever called:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
class GatewaySettingsReader {
    private final Environment environment;

    GatewaySettingsReader(Environment environment) {
        this.environment = environment;
    }

    String currentEndpoint() {
        return environment.getRequiredProperty("gateway.url");
    }
}
```

If the `PropertySource` holding `gateway.url` has moved from V1 to V2 **and no higher-priority source shadows it**, the next call to `currentEndpoint()` can return the V2 endpoint. That is **reading a new value**, not a guarantee that **every already-created client updates**. Another bean may still hold the old URL because it copied the string into a field earlier.

Similarly, Spring `Environment` provides `getProperty(key, Type.class)`, `getRequiredProperty(key)`, and `getProperty(key, defaultValue)`. For mandatory secrets, avoid empty default strings that mask missing secrets or expired leases. `getRequiredProperty` fails fast if the key disappears—behavior that is usually far safer than silently running with missing configuration.

### Property source precedence

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;
import org.springframework.stereotype.Component;

@Component
class ConfigurationSourceInspector {
    private final ConfigurableEnvironment environment;

    ConfigurationSourceInspector(ConfigurableEnvironment environment) {
        this.environment = environment;
    }

    void inspectPresence(String propertyName) {
        for (PropertySource<?> source : environment.getPropertySources()) {
            if (source.containsProperty(propertyName)) {
                // Log only the source name; never log values or raw JSON.
                System.out.println("source=" + source.getName());
            }
        }
    }
}
```

This inspection helper is for investigating configuration and **should not expose sensitive property names or internal source lists on public endpoints**. When multiple sources share the same key, `Environment` selects the higher-priority source; a Vault source updated to V2 can still be shadowed by a fixed V1 system property. If the top source **removes a key**, lookups may fall through to a lower-priority source rather than automatically returning `null`.

## 4. Why do `@Value` and constructors still hold old values?

When Spring instantiates a bean, `@Value` is typically resolved and **assigned to a field or constructor parameter at initialization time**:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
class GatewayClientConfigSnapshot {
    private final String endpoint;

    GatewayClientConfigSnapshot(@Value("${gateway.url}") String endpoint) {
        this.endpoint = endpoint;
    }

    String endpoint() {
        return endpoint;
    }
}
```

Illustrative timeline:

| Time | Vault / PropertySource | `Environment.getProperty("gateway.url")` | `GatewayClientConfigSnapshot.endpoint()` |
| --- | --- | --- | --- |
| T0: startup | V1 | V1 | V1 |
| T1: Vault stores V2 but source has not reloaded | Still V1 on client side | V1 | V1 |
| T2: source updates with proper precedence | V2 | V2 | **V1** |
| T3: a new snapshot bean is built from current source | V2 | V2 | V2 in the **new bean** |

This is why **you should not treat `@Value` as a live view**. If a `@Bean` is constructed via `new GatewayClient(environment.getProperty("gateway.url"))`, that object also does not mutate when `Environment` updates. The distinction lies in **when and how the value is used**, not just the annotation.

A `static final` field assigned from configuration, a cached string, a `RestClient` with a fixed base URL, an already-opened database pool, or an `SSLContext` built from a keystore all share the same limitation. Re-reading `Environment` does not force HTTP clients, JDBC drivers, or TLS engines to rebuild their underlying resources.

## 5. `@ConfigurationProperties`: binding is not a Vault listener

Spring Boot supports mapping groups of properties into beans:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "gateway")
public class GatewayProperties {
    private String url;
    private String apiKey;

    public String getUrl() { return url; }
    public void setUrl(String url) { this.url = url; }
    public String getApiKey() { return apiKey; }
    public void setApiKey(String apiKey) { this.apiKey = apiKey; }
}
```

To register the class, use `@EnableConfigurationProperties(GatewayProperties.class)` or `@ConfigurationPropertiesScan` in an appropriate Spring Boot configuration. Normally, the binder populates values when the context starts. **Merely editing KV in Vault does not re-run setters.**

Spring Cloud Context can **rebind** `@ConfigurationProperties` beans when receiving an `EnvironmentChangeEvent` or when an appropriate refresh workflow runs, given matching dependencies/versions. That is separate from Spring Vault updating a `PropertySource` on a background thread: **never assume those two events are the same**.

Remaining risk: if a class is rebound and `url` and `apiKey` update across multiple fields, concurrent reader threads can observe an **inconsistent pair of values** mid-binding. Even once `GatewayProperties.getUrl()` returns V2, a `GatewayClient` constructed from the V1 URL at startup can keep calling V1.

With immutable/constructor-bound `@ConfigurationProperties` or records, refresh behavior varies by Spring Boot/Spring Cloud Context version and bean setup. Do not blindly apply mutable-bean patterns; in particular, proxy-based `@RefreshScope` cannot directly wrap every `record` or `final` class.

## 6. Role of Spring Vault `PropertySource` and lease rotation

Spring Vault has two related abstractions:

- `VaultPropertySource` feeds Vault data into the property source collection for application configuration. With `@VaultPropertySource`, Spring Vault can configure the secret path and renewal/rotation mode; it must be initialized early enough before beans needing those values are created.
- `LeaseAwareVaultPropertySource` integrates with `SecretLeaseContainer` to manage leased or rotating secrets. Its contents can **update from background threads** when Vault re-issues secrets; when a lease expires or is revoked, associated properties can be removed.

```mermaid
sequenceDiagram
    participant Vault as HashiCorp Vault
    participant Lease as SecretLeaseContainer
    participant PS as LeaseAwareVaultPropertySource
    participant Env as Spring Environment
    participant Bean as Initialized Bean
    Vault-->>Lease: Secret A, lease A
    Lease-->>PS: Secret A
    PS-->>Env: Value A on lookup
    Env-->>Bean: Inject A at startup
    Note over Vault,PS: Renewal/rotation after some time
    Vault-->>Lease: Secret B, lease B
    Lease-->>PS: Update to B
    Env-->>Env: Subsequent reads may see B
    Note over Bean: Bean retains A unless rebound/recreated
```

However, **not every KV v2 key is continuously polled automatically**. Reading a new KV version depends on the mechanism the application actually uses: Config Data refresh, `@VaultPropertySource` with compatible renewal/rotation, or an explicit re-read flow using `VaultTemplate`. In particular, renewing a database lease may only **extend the lifetime of the same credentials**, without changing the username/password values in the source.

Plain Spring Vault Core example reading KV v2 **directly**:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

record GatewaySecret(String url, String apiKey) {}

class GatewaySecretReader {
    private final VaultOperations vault;

    GatewaySecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    GatewaySecret load() {
        VaultResponseSupport<GatewaySecret> response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders-gateway", GatewaySecret.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Gateway secret not found");
        }
        GatewaySecret secret = response.getData();
        if (secret.url() == null || secret.apiKey() == null) {
            throw new IllegalStateException("Gateway secret incomplete");
        }
        return secret;
    }
}
```

`GatewaySecretReader.load()` sends a read operation **to Vault when called** via `VaultOperations`, unlike `Environment.getProperty()` which only reads property sources. `orders-gateway` in this snippet is a different KV key from `orders-service` in the earlier YAML. This approach is helpful when you need an explicit application-controlled validate-and-swap workflow, while still requiring timeouts, bounded retries, ACL policies, and safe logging.

## 7. Refreshing beans explicitly

If your project uses **Spring Cloud Context**, `@RefreshScope` allows a bean to be recreated when refresh scope is triggered. Example:

```java
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
class GatewayClientConfiguration {

    @Bean
    @RefreshScope
    GatewayClient gatewayClient(Environment env) {
        return new GatewayClient(env.getRequiredProperty("gateway.url"));
    }
}
```

Here `GatewayClient` is an **application-defined class** taking the URL at construction time. A refresh-scoped bean is exposed through a proxy: when a refresh occurs, the old target is evicted from cache and a fresh target is constructed on next use. This is not "check Vault on every method call"; and **a `PropertySource` changing does not automatically invoke `RefreshScope.refreshAll()`** unless the system wires up the proper event/refresh mechanism.

In Spring Cloud Context, refreshes can be triggered via protected management endpoints or code calling `RefreshScope`. This operation can cause partial unavailability while beans rebuild; measure the impact on in-flight requests. Putting `@RefreshScope` on a `@Configuration` class **does not guarantee every `@Bean` defined inside is refresh-scoped**.

Spring Cloud Context can expose `POST /actuator/refresh` when appropriate dependencies and Actuator settings are enabled. This management endpoint **must never be exposed publicly on the Internet**, never carry secrets in URLs, and requires strict authorization and auditing. Never invoke it from end-user requests on every secret read, and never assume the endpoint exists identically across all versions.

**DataSource note:** some Spring Cloud Context versions treat `HikariDataSource` as `never-refreshable`. Simply adding `@RefreshScope` to a `DataSource` does not automatically replace open connections. For rotating database credentials, explicitly design building pool B, verifying connectivity, shifting traffic, and draining pool A—or use a rotation integration supported by your framework version.

**Spring AOT/native image note:** Spring Cloud Context branches have limitations or do not support context refresh under AOT/native; check your exact version's documentation before picking refresh scope as a default solution.

## 8. Changing data is a set of values, not a single string

Suppose Vault updates `gateway.url` and `gateway.api-key` simultaneously. A request reading both properties via two separate `Environment.getProperty` calls could observe **URL V1 paired with API key V2** if the `PropertySource` updates between the two reads or one key is shadowed by another source.

When you need a consistent credential/config pair, capture a **snapshot from the same secret version/event**, validate all fields, probe connectivity, and only then publish an immutable object:

```java
import java.net.URI;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record GatewayConfig(URI endpoint, String apiKey) {}

final class GatewayConfigHolder {
    private final AtomicReference<GatewayConfig> active = new AtomicReference<>();

    void applyCandidate(String endpoint, String apiKey) {
        URI uri = URI.create(Objects.requireNonNull(endpoint));
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("Invalid gateway configuration");
        }
        // Verify candidate against a temporary resource before using in production.
        GatewayConfig candidate = new GatewayConfig(uri, apiKey);
        active.set(candidate); // Single swap avoids mixing two fields.
    }

    GatewayConfig snapshot() {
        GatewayConfig result = active.get();
        if (result == null) {
            throw new IllegalStateException("Gateway configuration not ready");
        }
        return result;
    }
}
```

`GatewayConfigHolder` illustrates **atomic publication**—it does not construct a new HTTP client, read Vault itself, or validate the API key against the remote server. In production systems, `applyCandidate` should receive a **coherent snapshot supplied by a Vault response or lease event**, run validation/probes, and prevent out-of-order late events from overwriting a newer generation. A `record` holding a secret can accidentally leak data via `toString()`; never log the whole object.

If the new secret is invalid, continue using the old secret only while TTL/lease and policy legitimately permit it. Once the old secret expires or is revoked, mark dependent functionality unavailable rather than allowing an empty default API key to act as fallback credentials.

## 9. Testing by mutating an in-memory `PropertySource`

You do not need a real Vault to demonstrate that **`Environment` changes while a bean snapshot does not**. The unit test below uses `StandardEnvironment` and `MapPropertySource` to simulate a source whose contents update:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;

class EnvironmentSnapshotTest {

    @Test
    void environmentReadsNewValueButSnapshotKeepsOldValue() {
        var backing = new ConcurrentHashMap<String, Object>(
                Map.of("gateway.url", "https://gateway-v1.example"));
        var env = new StandardEnvironment();
        env.getPropertySources().addFirst(new MapPropertySource("mock-vault", backing));

        String createdAtStartup = env.getRequiredProperty("gateway.url");
        assertEquals("https://gateway-v1.example", createdAtStartup);

        // Simulate a refreshed PropertySource; not a Vault network call.
        backing.put("gateway.url", "https://gateway-v2.example");

        assertEquals("https://gateway-v2.example",
                env.getRequiredProperty("gateway.url"));
        assertEquals("https://gateway-v1.example", createdAtStartup);
    }
}
```

This result only proves Spring's `Environment` + object snapshot mechanics. To test Spring Vault end-to-end, wire a real `VaultPropertySource`/Config Data into the context, write secret A, replace it with B, and **explicitly trigger the update/refresh mechanism supported by your version**.

Integration tests should also verify:

| Case | Action | Expected outcome |
| --- | --- | --- |
| Vault has V2 but client has not refreshed | Write V2 to KV v2 without triggering reload | Must not claim `Environment` has V2 yet |
| PropertySource loaded B | Trigger refresh/rotation successfully | `Environment.getProperty` returns B if unshadowed |
| `@Value` snapshot created with A | Do not rebuild bean | Bean continues holding A |
| Mutable `@ConfigurationProperties` | Trigger valid rebind | Getters can return B; test concurrency consistency |
| `@RefreshScope` | Refresh target then invoke bean via proxy | New bean reads B when recreated |
| Two property sources share key | Higher-priority source still holds A | Environment keeps returning A |
| Key disappears on lease expiry | Remove property from Vault source | May return null, fail required property, or fall back to lower source |
| Consumer holds old connections | Only update `Environment` | Connections still carry old credentials unless updated explicitly |
| Secret refreshed without enough ACL | Mock Vault returns `403` | Never treat empty result as valid B; investigate policy |
| Late-arriving rotation | V3 arrives after V2 already applied | Do not let stale callbacks overwrite newer generations |

## 10. Isolating why a bean still uses stale configuration

When Vault already stores V2 while a client still uses V1, do not rush to restart the entire application. Inspect in order:

1. **Is the Vault path right?** Verify KV mount, version, application context, profiles, and namespace. KV v2 REST paths include `/data/`, while logical keys in `VaultOperations` do not.
2. **Does the PropertySource have V2 yet?** Check source name, load/rotation timestamp, and renewal errors; a new `Environment.getProperty` call does not send a GET to Vault.
3. **Is another source shadowing V2?** Check precedence from environment variables, system properties, or other imported contexts, logging only source names.
4. **Which object holds A?** `@Value`, constructor arguments, caches, `@ConfigurationProperties`, HTTP client, `DataSource`, or `SSLContext`?
5. **Does refresh/rebind actually run?** Verify events and handlers; never assume background rotation recreates every bean automatically.
6. **Have downstream resources switched?** Probe connectivity with the new credentials and confirm live requests use the new client/pool.
7. **Is the failure related to tokens or leases?** Vault login tokens and dynamic secret leases have independent lifecycles; failing to read Vault due to an expired token differs from an unrefreshed key.
8. **Keep secrets private while observing:** never log `gateway.api-key`, database passwords, Vault tokens, ServiceAccount JWTs, or raw HTTP responses. Emit only status, source names, public version metadata, and check outcomes.

Connections to other APIs: Transit encryption operates through `/v1/transit/encrypt/<key>` and keeps cryptographic keys inside Vault, so there is no reason to copy Transit keys into `Environment`. For PKI certificates, issuing a new certificate and changing a file-path property does not mean the TLS `SSLContext` has loaded the new private key/certificate. For static KV v2 secrets, a version bump is not a renewable database lease.

## 11. Practice exercise

**Scenario:** `orders-service` uses Spring Cloud Vault to load `gateway.url` and `gateway.api-key` from KV v2 `secret/orders-service`. At startup both are V1. After deployment, Vault updates to V2, yet an HTTP client bean still sends requests to V1.

1. Diagram the three layers **Vault → PropertySource/Environment → bean/client**; pinpoint at which layer V2 is observed.
2. Write one bean reading `Environment.getRequiredProperty("gateway.url")` on every call and one bean capturing `@Value` in its constructor; explain expected results at T0–T3.
3. Use a `MapPropertySource` unit test to prove mutating the backing map does not alter an already-captured `String` snapshot.
4. Test source precedence when the same key exists in a system property and the Vault source; explain why updating Vault does not change the `Environment` output.
5. Implement an explicit refresh flow via Spring Cloud Context (if supported by your project) or a snapshot manager calling `VaultOperations`, without relying on unguaranteed side effects.
6. Design an atomic cutover for URL and API key: validation, HTTP probe, publication, and safe rollback, avoiding mixed-version reads.
7. Test secret deletion, lease expiry, Vault `403`, refresh failure, and late callbacks; define `READY`/`DEGRADED`/`BLOCKED` states for the secret-dependent feature.
8. Emit metrics for `property_source_updated`, `bean_refreshed`, and `downstream_cutover_success` without placing secrets in logs or metric labels.

**Completion criteria:** learners can distinguish refreshing a `PropertySource`, re-reading `Environment`, rebinding `@ConfigurationProperties`, refreshing beans, and updating downstream resources; verify source precedence; and write tests showing stale values remain in beans after Vault changes.

## References

- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault — LeaseAwareVaultPropertySource JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html)
- [Spring Vault — Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Cloud Vault — Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault — Secret Backends](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [Spring Cloud Commons — Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Developer — Reload Vault secrets in Spring applications](https://developer.hashicorp.com/vault/tutorials/app-integration/spring-reload-secrets)
