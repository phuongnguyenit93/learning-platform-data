# Boundaries with Loading Configuration via Spring Cloud Vault

## 1. Problem: Configuration Loading vs. Active Vault Calls?

In the **Configuration Sources** chapter of **Spring Vault**, Java applications interact with **HashiCorp Vault** along two common paths:

1. **Configuration loading:** **Spring Cloud Vault** exposes KV data and enabled secret backends as `PropertySource` entries in Spring `Environment`. Beans then consume values via `@ConfigurationProperties`, `@Value`, or `Environment.getProperty(...)`.
2. **Runtime Vault calls:** **Spring Vault** lets applications use `VaultTemplate` / `VaultOperations` to read/write KV, request dynamic credentials, encrypt with Transit, or issue PKI certificates at the exact moment business logic needs them.

Both paths share Vault authentication, Vault tokens, leases, and policies, yet differ in **timing**, **scope**, **API contract**, and **how active values update**. An application can use both; what matters is deciding clearly which component owns each secret type and who is responsible for refreshing consumers.

After this lesson, you will be able to:

- Distinguish `ConfigData → PropertySource → Environment → bean` from `use case → VaultOperations → secrets engine`.
- Configure Spring Cloud Vault to load KV v2 by application name, profile, or explicit context.
- Choose among `@ConfigurationProperties`, `@VaultPropertySource`, and adapters using `VaultOperations`.
- Design boundaries for bootstrap, runtime refresh, token/lease lifecycle, and consumer rotation.
- Verify Vault policies, `PropertySource` precedence, and behavior when secrets are replaced.

> **Principle:** Spring Cloud Vault integrates Vault with Spring Boot configuration. Spring Vault is the client API for Java to interact with Vault. Loading a property into `Environment` is not equivalent to executing a fresh Vault operation every time the property is used.

## 2. Three Architectural Layers and Each Layer's Role

```mermaid
flowchart TB
  subgraph Vault["Data source and authorization"]
    V["HashiCorp Vault<br/>KV / Database / Transit / PKI"]
    ID["Workload authentication<br/>Vault roles + policies"] --> V
  end
  subgraph Config["Configuration loading path"]
    C["Spring Cloud Vault<br/>Config Data loader"]
    E["Spring Environment<br/>Vault PropertySources"]
    B["@ConfigurationProperties<br/>@Value"]
    C --> E --> B
  end
  subgraph Runtime["Business access path"]
    S["SecretProvider / PaymentService"]
    T["Spring Vault<br/>VaultOperations / VaultTemplate"]
    S --> T
  end
  V --> C
  T --> V
```

**Plain Spring Vault** provides authentication, token/session management, KV operations, Transit/PKI/Database APIs, and dynamic lease-management components. It **also provides** `VaultPropertySource` and `@VaultPropertySource` if you need to feed Vault data into `Environment` declaratively or programmatically.

**Spring Cloud Vault** builds on Spring Vault while integrating with Spring Boot Config Data, loading contexts by application name/profile, creating `PropertySource` entries, and supporting several backends through configuration integration. Once Spring Cloud Vault initializes the Spring Vault infrastructure, applications can generally inject `VaultOperations` to perform active Vault calls as well.

| Criterion | Spring Cloud Vault Config Data | Spring Vault `VaultOperations` |
|---|---|---|
| Purpose | Supplies **properties** for application configuration | Performs **operations** against Vault per use case |
| Primary timing | Before many beans are created, during Config Data/bootstrap | When Java methods actively invoke it |
| Returned data | Key/value pairs in a `PropertySource` | `VaultResponse`, business payloads, ciphertexts, certificates... |
| Consumers | `Environment`, `@Value`, `@ConfigurationProperties` | Infrastructure repositories/services/providers |
| Where paths are determined | Config locations, backends, application name, profiles | Mount/path/engine determined by adapter |
| Failure impact | Can affect overall application startup | Can affect an individual operation/runtime request |
| Post-startup changes | Requires verifying refresh and bean rebinding | Can re-read and apply caching/rotation per policy |
| Dynamic leases | Cloud Vault integrates lifecycles for certain backends | Application can orchestrate via `SecretLeaseContainer` |

A rarely changing service URL or timeout suits configuration loading. Conversely, calling `Transit.encrypt(...)` per payment or requesting PKI certificates per request requires a runtime API and cannot be replaced by a startup property string.

## 3. When Does Spring Cloud Vault Load Configuration?

Spring Boot introduced the **Config Data API** in version 2.4. Starting with Spring Cloud Vault 3.0, the standard way to import Vault data is `spring.config.import`. Previously, many applications used a bootstrap context with `bootstrap.yml`. Modern versions still support re-enabling the legacy bootstrap context when truly necessary, yet Config Data is usually preferred.

```mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Cloud as Spring Cloud Vault
    participant Vault as HashiCorp Vault
    participant Env as Spring Environment
    participant Bean as Application beans
    Boot->>Cloud: Detect spring.config.import
    Cloud->>Vault: Log in using workload identity
    Vault-->>Cloud: Vault token + policies
    Cloud->>Vault: Read configured contexts
    Vault-->>Cloud: KV/secret backend data
    Cloud->>Env: Register PropertySources
    Boot->>Bean: Instantiate and bind properties
    Note over Bean: Initial values are read from Environment
```

### Two import location styles

| Config Data location | Meaning |
|---|---|
| `vault://` | Default location: loads enabled secret backends using Spring Cloud Vault's context rules |
| `vault:///<context-path>` | Contextual location: adds the specified Vault context as a PropertySource |
| `optional:vault://` | Marks the location optional per Spring Cloud Vault semantics; **not** a way to ignore all network/auth errors |

You can combine contextual locations with the default location, or use `prefix` to separate identically named keys. These are **Config Data locations**, not Vault REST API HTTP URLs like `https://vault/v1/secret/data/...`. Never mechanically insert KV v2's `data/` segment into contextual paths.

### Why can't you fetch all bootstrap parameters from Vault?

Config Data loads **before the Spring ApplicationContext has all business beans**. To fetch Vault data, the application already needs the Vault URI, TLS trust, and authentication method. Therefore:

- Vault URL, auth method, service account token location, and CA trust must come from trusted bootstrap sources (deployment config, Kubernetes/cloud workload identity, trust stores).
- Never create a circular dependency of "must read Vault to learn the address/token for the first Vault connection."
- If you need to customize the HTTP client or authentication during the Config Data phase, you may need `BootstrapRegistryInitializer` or your Spring Cloud Vault version's bootstrap mechanism. A configuration bean created **after** bootstrap does not necessarily participate in that earlier import.
- Never assume placing `bootstrap.yml` works in every Boot version. Confirm whether the project uses Config Data or legacy bootstrap before making changes.

## 4. Configuring a Spring Boot Application with KV v2

Suppose `orders-api` needs partner details at startup. Vault has a KV v2 mount at `secret`, and data is organized by context:

| Logical KV path | Sample property | Scope |
|---|---|---|
| `secret/application` | `partner.connect-timeout=3s` | Shared values if organization policy permits |
| `secret/orders-api` | `partner.base-url=https://partner.test.example` | Defaults for `orders-api` |
| `secret/orders-api/prod` | `partner.api-key=<sensitive-value>` | Production profile only |

These are **logical paths**. In the KV v2 HTTP API and Vault HCL policies, context `orders-api/prod` maps to `secret/data/orders-api/prod`. Spring Cloud Vault detects KV v2 and inserts the `data` segment automatically when needed.

### 4.1. Dependency

In a Spring Boot project already managing versions with a compatible Spring Cloud BOM, declare the starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-vault-config</artifactId>
</dependency>
```

Starter versions are normally managed by the Spring Cloud BOM. Use compatible Spring Boot/Spring Cloud release trains; copying the dependency without version alignment can cause class/method errors and bootstrap behavior differing from the documentation you are reading.

### 4.2. `application.yml`

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: orders-api
      kv:
        enabled: true
        backend: secret
        default-context: application
        profile-separator: "/"
      fail-fast: true
```

This assumes Vault already configures Kubernetes auth and role `orders-api` bound to the appropriate service account/namespace, the app has valid TLS trust, and the Pod can read its service-account JWT. Enable the `prod` profile from controlled deployment config such as `SPRING_PROFILES_ACTIVE=prod`; never hardcode the production profile across all environments.

With application name `orders-api` and profile `prod`, Spring Cloud Vault may consider these KV contexts:

```text
secret/orders-api/prod
secret/orders-api
secret/application/prod
secret/application
```

This list shows **contexts that may be queried**, not a guarantee of final precedence across all PropertySources when other configs or import orders exist. When multiple sources share a key, verify which source wins in your actual version and runtime environment.

### 4.3. Binding from `Environment` into Java types

Spring Boot 3 / Java 17 example:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "partner")
public record PartnerProperties(
        URI baseUrl,
        String apiKey,
        Duration connectTimeout) {
}
```

Registering the bean with `@EnableConfigurationProperties`:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(PartnerProperties.class)
public class PartnerConfiguration {
}
```

The service simply accepts the configuration object:

```java
public final class PartnerService {
    private final PartnerProperties properties;

    public PartnerService(PartnerProperties properties) {
        this.properties = properties;
    }

    public void checkReady() {
        if (properties.apiKey() == null
                || properties.apiKey().isBlank()) {
            throw new IllegalStateException(
                    "Missing partner credential");
        }
        // Never log properties or apiKey.
    }
}
```

For real execution, add validation for URL/timeout/credentials and construct the HTTP client bean with proper lifecycle; this snippet illustrates the binding contract. Typed `@ConfigurationProperties` catches configuration errors early, yet **does not automatically update injected objects when a new KV version is written**.

## 5. When Should You Access Vault Directly via `VaultOperations`?

Suppose `orders-api` also has a use case needing an integration's API key only when a specific call runs. Or it must perform Transit encryption and PKI certificate issuance at runtime. Those operations fit an adapter calling Vault directly much better.

Example adapter reading KV v2 by trusted logical path:

```java
import java.util.Map;
import org.springframework.stereotype.Repository;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Repository
public final class PartnerSecretRepository {
    private final VaultOperations vault;

    public PartnerSecretRepository(VaultOperations vault) {
        this.vault = vault;
    }

    public String currentApiKey() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders-api/partner");

        Map<String, Object> fields = response == null
                ? null : response.getData();
        Object value = fields == null ? null : fields.get("apiKey");
        if (!(value instanceof String)
                || ((String) value).isBlank()) {
            throw new IllegalStateException(
                    "Partner API key missing or invalid type");
        }
        return (String) value;
    }
}
```

`"secret"` is the KV mount, and `"orders-api/partner"` is the logical path. `opsForKeyValue(..., KV_2)` handles the `data/` API path. Never pass a full HTTP path into `get(...)`.

This adapter calls Vault when `currentApiKey()` runs; if caching is needed, TTL/refresh must align with the partner's rotation window. Multi-tenant APIs must authenticate the tenant and map to an allowlisted path set rather than accepting arbitrary `vaultPath` values from HTTP requests.

**Other use cases:** Transit consists of `encrypt/decrypt/sign` operations and cryptographic policies, not properties. PKI handles certificate issuance, expiration, and TLS reloads. Dynamic database secrets have leases and require replacing datasources/connection pools. These cases require dedicated contracts like `EncryptionService`, `CertificateIssuer`, or `DatabaseCredentialProvider`.

### Can Spring Cloud Vault and `VaultOperations` be used together?

**Yes**, provided that:

- Each secret has **one clear owner policy** for caching, refresh, and rotation. Avoid importing the same key into `Environment` while also reading it through an adapter without specifying the authoritative source.
- You do not create duplicate `VaultTemplate`/`SessionManager` instances with conflicting tokens and lifecycles once Cloud Vault already configured the infrastructure, unless deliberate and tested.
- The Vault workload token's permissions cover the **combined set of required paths/operations**. Java module boundaries do not replace Vault policies.
- Runtime operations keep secrets inside the infrastructure layer; controllers/use cases never choose arbitrary Vault paths.

## 6. Plain Spring Vault Also Supports PropertySource

Do not say "Spring Vault cannot load configuration." Spring Vault provides:

- `VaultPropertySource` to add a Vault source to `ConfigurableEnvironment` in Java.
- `@VaultPropertySource` to declare a Vault path on a `@Configuration` class. It can support refresh/renewal per backend semantics and annotation attributes.

Example declaration with Spring Vault (requiring configured Vault infrastructure):

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource("secret/orders-api")
class OrdersVaultPropertiesConfiguration {
}
```

Key difference from Spring Cloud Vault: this annotation does not automatically apply all Config Data `spring.config.import=vault://` rules for application name, profiles, and backends. Developers must register paths at the right time, govern precedence, ensure the client is ready, and avoid bootstrap circular dependencies.

Spring Vault docs also note that mount detection for `VaultPropertySource` may query `sys/internal/ui/mounts/...`; verify Vault policies allow access to required paths. When Boot already uses Spring Cloud Vault, typically keep Config Data as the primary configuration source while `VaultOperations` serves runtime operations.

| Aspect | `@VaultPropertySource` | `spring.config.import` |
|---|---|---|
| Declaration | Annotation or Java API | Config Data location |
| Initialization lifecycle | Tied to bean / property source registration | Integrated into Spring Boot bootstrap |
| App + profile contexts | Must be declared manually if desired | Automatic context calculation by app/profile |
| Renewal/rotation | Supported per annotation/backend | Integrated lifecycle per enabled backend |
| Precedence | Must govern `MutablePropertySources` and ordering | Interacts with import order and other Boot sources |

## 7. The Most Important Boundary: Vault Changes Do Not Automatically Update Beans

There are **three independent state layers**:

1. **Vault:** current KV version, database credential lease, certificate, or Transit key version.
2. **Spring Environment/PropertySource:** data loaded at boot, or updated later if an appropriate refresh/lifecycle mechanism exists.
3. **Consumers:** injected `@Value`, bound `@ConfigurationProperties`, HTTP clients holding API keys, datasources holding usernames/passwords, or TLS contexts holding certs/keys.

A change at (1) **does not automatically keep** (2) and (3) synchronized immediately.

```mermaid
sequenceDiagram
    participant Ops as Rotation job
    participant Vault as Vault KV v2
    participant Env as Spring Environment
    participant Client as Consumer bean
    Ops->>Vault: Write new API key version
    Note over Env,Client: May still hold old value
    Ops->>Env: Trigger designed reload
    Env->>Vault: Read new KV version
    Vault-->>Env: Update property
    Note over Client: Bound bean does not update automatically
    Ops->>Client: Rebind/recreate or swap consumer
    Note over Client: Consumer actually uses new key
```

| Scenario | What must happen | What never to assume |
|---|---|---|
| New KV v2 version written | Refresh/restart or runtime provider re-reads | Vault pushes updates to all JVMs automatically |
| `@Value` injected a `String` | Explicit bean update/recreate strategy | Field mutates when `Environment` changes |
| `@ConfigurationProperties` bound | Appropriate refresh/rebind or restart | Every object rebinds without a trigger |
| Database credential lease rotates | Replace connection pool/client using credentials | New `spring.datasource.password` property fixes open connections |
| New PKI certificate issued | Reload key/cert/TLS context | Existing TLS sessions swap certificates automatically |
| Transit key rotates | Manage key version and ciphertext in Vault | Loading properties replaces encrypt/decrypt calls |

`@RefreshScope` (when Spring Cloud Context is present) solves only part of bean lifecycle management. You must define **who triggers refresh**, which beans can be recreated, side effects of rebuilding clients/pools, and how management endpoints are secured. Never assume Spring Cloud Vault broadcasts a refresh event to every app whenever someone writes a new KV version.

For **dynamic leased secrets**, Spring Cloud Vault provides lease/rotation management for integrated backends, yet **does not guarantee** all consumers have been recreated or physical connections replaced. Database pools need warm-up of the new generation, atomic swaps, draining of the old pool, and error monitoring.

## 8. PropertySource Precedence and Profile Isolation

For example, `partner.base-url` could come from multiple sources:

```text
Vault secret/application           -> https://shared.test.example
Vault secret/orders-api           -> https://orders.test.example
Vault secret/orders-api/prod      -> https://orders.prod.example
application.yml                   -> https://fallback.test.example
Environment variable              -> PARTNER_BASE_URL=...
```

Spring Boot and Spring Cloud Vault follow ordering rules; import positions and active profiles also affect outcomes. Therefore **never guess** which property wins solely because a path looks more specific. In integration tests, verify both the final value of `Environment.getProperty("partner.base-url")` and its actual source, especially ensuring the `prod` profile never picks up `dev` secrets.

If two contextual locations both define `api-key`, use `prefix` to separate them:

```yaml
spring:
  config:
    import:
      - "vault:///secret/orders-api/payments?prefix=payments."
      - "vault:///secret/orders-api/notifications?prefix=notifications."
```

These locations are **syntax examples**. Provision the matching contexts, verify Cloud Vault resolves them in your version, and never manually add KV v2 `/data/`. Prefixes with trailing dots yield keys like `payments.api-key` and `notifications.api-key`.

Never print `Environment` to debug precedence. When a key is a secret, its plaintext resides in JVM memory; code with access to `Environment` can read that value.

## 9. Authentication, Vault Policies, and Startup Failures

### 9.1. Workload auth and TLS must be ready before import

Spring Cloud Vault also needs a Vault token. On Kubernetes, use service-account JWTs and Vault Kubernetes auth; on cloud platforms, use cloud workload identities; on VMs/CI, consider AppRole or JWT auth per environment. Never hardcode Vault root tokens or service-account private keys in source code or artifacts.

Vault URI, certificate trust, and auth bootstrap must exist before Config Data accesses Vault. Distinguish **login** errors from **config-path read** errors; both return HTTP 403, yet their causes differ. Never disable TLS verification to work around certificate errors.

### 9.2. Policies for KV v2 contexts

If an application loads `application`, `orders-api`, and `orders-api/prod`, an example policy is:

```hcl
path "secret/data/application" {
  capabilities = ["read"]
}

path "secret/data/orders-api" {
  capabilities = ["read"]
}

path "secret/data/orders-api/prod" {
  capabilities = ["read"]
}
```

If `secret/application/prod` actually exists and must be imported, grant explicit read permission for it. Never grant wildcard `secret/data/*` just to get startup working easily. Every additional context imported brings **more plaintext secrets** into application memory.

Runtime adapters reading `secret/data/orders-api/partner` via logical path `orders-api/partner` require their **own** policy evaluation. Workloads that only read KV should never hold write/delete or `sudo` capabilities.

### 9.3. `optional:vault://` does not mean fail-open for every error

```yaml
spring:
  config:
    import: "optional:vault://"
```

Per the Spring Cloud Vault documentation, an optional location can be skipped when Vault support is disabled via `spring.cloud.vault.enabled=false`. **Do not** treat `optional` as ignoring all network errors, 403 tokens, or authentication failures. Contexts returning 404 may be skipped even for non-optional locations; when startup must fail if a mandatory context is absent, configure `spring.cloud.vault.fail-fast` and bean validation.

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      fail-fast: true
```

For mandatory payment secrets, the policy should normally **fail closed** when valid keys cannot be loaded/bound. For configuration serving optional features, you may allow startup and disable that feature per business contract. Never silently fall back to dummy API keys or insecure defaults.

### Diagnostic indicators

| Symptom | Layer to check |
|---|---|
| Vault PropertySource missing at startup | Starter, Spring Cloud BOM, `spring.config.import`, bootstrap |
| Vault login `403` | Workload identity, auth method, auth role, token policy |
| KV path `403` or `404` | KV mount v1/v2, API path, application/profile context, policy |
| Bean null / missing property | Key, prefix, profile, precedence, validation |
| New secret in Vault yet bean stays stale | PropertySource reload and bean/consumer lifecycle |
| DB login fails after rotation | Connection pool still using old credentials or lease revoked |
| Runtime request `403` after some time | Token renewal/re-login, session, or policy change |

## 10. Choosing the Boundary for Each Use Case

| Need | Usually appropriate choice | Additional design requirements |
|---|---|---|
| URLs, timeouts, feature flags, rarely changing config | Spring Cloud Vault Config Data + typed binding | Validation, precedence, profile isolation |
| API key read at startup and rotated on schedule | Config Data if restarts/reloads exist; otherwise runtime provider | Freshness SLA, caching, coordinating old/new keys |
| Per-tenant or authenticated-request secrets | Business interface + `VaultOperations` | Tenant authorization, path allowlist, fetch & cache |
| Dynamic database credentials | Lease-aware manager and pool rotation | Renewal/rotation, token lifecycle, pool generations |
| Transit encryption/decryption/signing | Runtime Vault API | Key/operation permissions, errors, latency |
| PKI issuance/renewal | PKI API or `CertificateContainer` | Cert/key lifecycle and TLS reloads |
| Config needed before bean creation | Config Data or bootstrap-safe config | Avoid dependency cycles |

Practical rule: if you only need **values when beans are created**, evaluate Config Data; if you must **perform Vault actions in business logic**, use the API; if values **must change while the JVM stays running**, prove the refresh path all the way to consumers.

## 11. Testing to Prove Both Paths Work Correctly

### 11.1. Unit testing binding and adapters

For `@ConfigurationProperties`, unit tests can supply dummy properties and verify URLs, durations, missing keys, and validation. That **does not test** Vault auth, KV v2 paths, or permissions.

For `VaultOperations`, mock `VaultKeyValueOperations` to verify logical paths, schemas, null responses, permission errors, and refresh/caching behavior. Avoid deep HTTP transport mocking for an adapter that simply maps responses.

### 11.2. Integration testing with a Vault sandbox

Run a test Vault with a KV v2 mount, isolated roles/policies, and dummy data:

1. **Config Data startup:** configure `spring.config.import=vault://`; verify `PartnerProperties` binds properly with profile `prod` active.
2. **Isolation:** switch profiles and workload auth roles; verify contexts from other environments cannot be read.
3. **Precedence:** place a non-sensitive property in multiple sources; assert the designed winner wins.
4. **Fail fast and validation:** simulate Vault unavailable, auth 403, and missing mandatory keys; verify explicit bootstrap failure without printing secrets.
5. **Runtime API:** `PartnerSecretRepository` reads `orders-api/partner` cleanly; out-of-policy paths are denied.
6. **KV rotation:** write a new KV version; distinguish values across Vault, Environment, and consumers, then trigger the designed refresh/restart mechanism and verify consumers actually use the new key.
7. **Token lifecycle:** revoke a test token and verify renewal/re-login and in-flight request behavior.
8. **If using dynamic credentials:** database engine issues a new lease, new pool opens physical connections cleanly, and old pool drains/closes.

| Scenario | PASS criteria |
|---|---|
| KV boot with proper policy | Beans bind accurately without leaking plaintext |
| Wrong role/profile | Out-of-scope data cannot be retrieved |
| New KV version | Refresh reaches consumers within designed bounds |
| Token revocation | Session and errors handled cleanly without reusing old token |
| Database lease rotation | New connections actually use rotated credentials |
| Transit/PKI runtime | Proper operations and policies without exposing private keys |

Unit tests verify only Java behavior; integration tests with Testcontainers or equivalent prove Vault auth/paths/policies actually work. Never put Vault root tokens or production secrets into CI.

## 12. Data Safety and Operational Observability

Because loaded configuration sits as **plaintext in the JVM**, treat it like any active application secret:

- Never log `Environment.getProperty(...)`, entire `PropertySource` instances, or secret-bearing Vault responses.
- Restrict Actuator endpoints such as `/env` and `/configprops`; verify sanitization and admin endpoint access controls.
- Never place passwords, tokens, API keys, or signed JWTs into metric labels, traces, URLs, crash dumps, or exception responses.
- Scope workload auth roles with narrow policies over verified TLS; never use long-lived admin tokens.
- For dynamic credentials, monitor lease renewal/rotation and consumer generations; a successful PropertySource refresh event alone does not prove the datasource switched.
- Emit bounded-cardinality metrics such as `config_import_total{result}`, `vault_auth_failure_total`, `secret_refresh_age_seconds`, and `consumer_generation`. These are **illustrative application metric names**, not guaranteed default metrics in Spring Cloud Vault.
- When rotating secrets for incident response, never allow unbounded stale caches; enforce maximum SLAs and revoke old values at the issuing system.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating Spring Vault and Spring Cloud Vault as one API | Mixes bootstrap config and runtime operations | Separate PropertySources from `VaultOperations` |
| Using Boot Config Data without `spring.config.import` | Fails to load Vault config under the modern model | Declare default or contextual location |
| Fetching Vault connection settings from Vault itself | Bootstrap dependency loop | Use bootstrap-safe sources for URL, identity, and trust |
| Assuming `optional:vault://` ignores all errors | Unpredictable startup and fail-fast behavior | Verify documented semantics and bean validation |
| Manually adding `/data/` to KV v2 logical paths | Wrong reads / 404s | Separate logical paths from HTTP/policy paths |
| Assuming a new KV version updates `@Value` automatically | Consumers keep stale credentials | Implement deliberate refresh/rebind/restart |
| Assuming changing PropertySource password updates all HikariCP connections | DB auth failures after rotation | Build/warm up/swap pools |
| Importing and directly reading the same secret with no owner | Value/caching drift | Establish one clear rotation/refresh contract |
| Multiple contexts sharing keys without precedence tests | Wrong dev/prod overrides | Test per environment and use prefixes when needed |
| Granting `secret/data/*` just to make Config Data start easily | Exposes unnecessary secrets | Enforce least privilege per context |
| Debugging by printing all Vault properties | Plaintext leaks into logs/CI | Log only source names, stages, and filtered error codes |

## 14. Applied Exercises

**Exercise A — Startup configuration.** `payment-api` has `partner.base-url`, `partner.connect-timeout`, and `partner.api-key` in KV v2. Design contexts `application`, `payment-api`, and `payment-api/prod`; write the Config Data import, typed binding, Vault policy, and precedence tests.

**Exercise B — New values never reach beans.** After rotating an API key, Vault has the new version yet the HTTP client keeps using the old key for hours. Describe the three layers Vault–Environment–consumer and design a refresh/restart or runtime provider with bounded staleness verified by integration tests.

**Exercise C — Dynamic database credentials.** Spring Cloud Vault populates dynamic username/password into a PropertySource. The lease rotates cleanly yet the pool fails to connect to the DB. Explain why config updates alone are insufficient and how to warm up, swap, and drain pool generations.

**Exercise D — Transit + PKI.** A service needs Transit encryption per request, periodic PKI certificate issuance, and URL/timeout loading at bootstrap. Divide responsibilities across Config Data, `VaultOperations`, and certificate lifecycle, and design least-privilege Vault policies.

**Exercise E — Bootstrap dependency loop.** `orders-api` wants to read `vault.uri` from a Vault key, yet needs the URI to reach Vault. Identify the dependency cycle and pick bootstrap-safe sources.

Every solution must answer six questions: **where does the value come from, when is it read, who uses it, what permissions allow reading it, how do updates reach consumers, and which tests prove that behavior?**

## 15. Official References

- [Spring Cloud Vault — ConfigData API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html): `vault://`, contextual locations, `optional:`, and bootstrap customization.
- [Spring Cloud Vault — Secret Backends](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html): KV v1/v2, contexts and profiles, backend configuration.
- [Spring Cloud Vault — Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html): starter, `spring.config.import`, connection settings.
- [Spring Cloud Vault — Advanced Topics](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html): `fail-fast`, namespaces, and TLS.
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): workload authentication modes.
- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html): `VaultPropertySource`, `@VaultPropertySource`.
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, lease events, token/session lifecycle.
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): KV API paths, versions, and policies.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): Config Data, property precedence, and typed binding.
