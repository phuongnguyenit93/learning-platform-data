# Combining Spring Cloud Vault for Config Data Integration

## 1. Why Does a Spring Boot Application Need Spring Cloud Vault?

In Java applications, working with HashiCorp Vault splits into two distinct needs:

1. **Reading configuration at application startup**: fetching API keys, partner URLs, connection parameters, or configuration values from Vault into Spring `Environment` so Spring Boot can bind them via `@ConfigurationProperties` or `@Value`.
2. **Actively calling Vault at runtime**: reading/writing KV, generating dynamic secrets, renewing leases, invoking Transit encrypt/decrypt, PKI, or System APIs on demand.

**Spring Cloud Vault** solves the first need by wiring Vault into Spring Boot's **Config Data API**. **Spring Vault** provides `VaultTemplate`, `VaultOperations`, and direct APIs for the second need. Both mechanisms can coexist in one application, sharing connection and authentication infrastructure when configured properly.

This belongs to the **Application Integration** chapter of the **SPRING_VAULT** module: Java applications accessing Vault via `VaultTemplate` with workload auth and policies, practicing KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. This lesson focuses on **when to combine Spring Cloud Vault to load config via Config Data**, rather than writing manual Vault calls solely to populate initial properties.

After this lesson, you will be able to:

- Choose among **Config Data**, direct `VaultOperations`, and dynamic lease management.
- Declare the Spring Cloud Vault dependency, `spring.config.import=vault://`, KV v2 paths, and workload authentication.
- Understand how contexts resolve from application name, active profiles, default context, and explicit import paths.
- Bind Vault properties safely into Java, restrict access, and prevent secret leaks.
- Explain accurately how `optional:vault://`, `fail-fast`, application startup, and post-startup secret changes interact.
- Design integration tests, failure scenarios, and secret-rotation plans.

## 2. Two Integration Layers and Where Config Data Fits

```mermaid
flowchart TB
    A["Spring Boot startup"] --> B["Config Data loader"]
    B --> C["Spring Cloud Vault"]
    C --> D["Vault KV / enabled backends"]
    D --> E["Spring Environment / PropertySource"]
    E --> F["@ConfigurationProperties / @Value"]
    F --> G["Application beans"]

    H["Runtime business operation"] --> I["VaultOperations / VaultTemplate"]
    I --> J["Vault KV / Transit / PKI / lease APIs"]

    K["Workload identity, Vault ACL, TLS"] -.-> C
    K -.-> I
```

| Criterion | Spring Cloud Vault Config Data | Spring Vault via `VaultTemplate` |
| --- | --- | --- |
| Timing | During Spring Boot configuration initialization, before most application beans are created. | When application code explicitly calls Vault as needed. |
| App-level APIs | `spring.config.import`, `Environment`, `@ConfigurationProperties`, `@Value`. | `VaultOperations`, `VaultKeyValueOperations`, specialized operations. |
| Best-suited data | Startup properties, secrets needed to construct beans and initial connections. | On-demand KV reads, Transit, PKI, leases, workflows requiring targeted Vault calls. |
| Updates | Values load into `PropertySource` during config import; does not automatically push new values into running beans. | Can re-query Vault for current state; application owns data lifecycle. |
| Error handling | Can determine whether the application starts up successfully. | Affects the invoking business operation; categorized and handled by app code. |
| Security | Secrets enter Spring `Environment` properties; must guard Actuator/logs and property access. | Secrets flow through API response objects; must guard objects, logs, and memory lifetime. |

**Selection rule:** If a value initializes bean configuration and changes relatively infrequently, Config Data cuts boilerplate. If the app needs to sign, encrypt, issue certificates, fetch fresh secrets per request, or manage dynamic leases, use Spring Vault APIs / appropriate lease lifecycle managers. Some architectures combine both: Config Data loads baseline configuration while `VaultOperations` handles dynamic operations.

Spring Boot introduced the Config Data API in **2.4**, and Spring Cloud Vault **3.0+** supports it. In modern projects, prefer `spring.config.import` over legacy `bootstrap.yml`, unless a project has special bootstrap requirements with verified version compatibility.

## 3. What Happens When Declaring `spring.config.import=vault://`

`spring.config.import` tells Spring Boot to load additional configuration from a source outside `application.yml`. When importing Vault, Spring Cloud Vault runs through these steps:

1. Reads Vault connection properties from startup config or environment variables: Vault URI, TLS settings, auth method, app name, and secret backend.
2. Authenticates to Vault as the workload (e.g., Kubernetes Auth or AppRole) and obtains/applies the Vault token via client mechanisms.
3. Computes contexts to read, such as `secret/application`, `secret/orders-api`, and active profile contexts.
4. Calls Vault per KV v1/v2 settings to retrieve authorized key/value entries.
5. Registers entries as Spring `Environment` `PropertySource`s, where binders consume them while constructing beans.
6. If the app also needs Vault at runtime, exposes the auto-configured or custom Spring Vault beans.

```mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant SCV as Spring Cloud Vault Config Data
    participant V as HashiCorp Vault
    participant Bean as Application bean

    Boot->>Boot: Read application.yml and config imports
    Boot->>SCV: Resolve vault://
    SCV->>V: Authenticate workload over TLS
    V-->>SCV: Token per role/policy
    SCV->>V: Read KV contexts by app/profile
    V-->>SCV: Permitted key/value entries
    SCV-->>Boot: PropertySources
    Boot->>Bean: Bind @ConfigurationProperties
    Bean->>Bean: Use configuration
```

**The bootstrap problem:** Never store information required just to *connect to Vault*—such as `spring.cloud.vault.uri`, Kubernetes auth role, or CA trust settings—**exclusively inside Vault itself**. When Spring needs those properties to load Config Data, it cannot yet read from Vault. Keep those infrastructure properties in the base `application.yml`, environment variables, launch arguments, or an already-available bootstrap source.

## 4. Declaring Dependencies for Spring Cloud Vault

In a Spring Boot/Gradle project, add the **`spring-cloud-starter-vault-config`** starter and align Spring Cloud versions via a BOM from the **release train compatible with your Spring Boot version**.

```groovy
// build.gradle (Groovy DSL) - replace placeholder with your chosen compatible version.
dependencies {
    implementation platform(
        "org.springframework.cloud:spring-cloud-dependencies:YOUR_COMPATIBLE_CLOUD_VERSION"
    )
    implementation "org.springframework.cloud:spring-cloud-starter-vault-config"
    implementation "org.springframework.boot:spring-boot-starter"
}
```

`YOUR_COMPATIBLE_CLOUD_VERSION` is a placeholder, **not a literal version to run**. Pick from the official Spring Cloud / Spring Boot compatibility matrix. If the project already imports the Spring Cloud BOM elsewhere, declare only the starter dependency to avoid conflicting BOMs. In Maven, import `spring-cloud-dependencies` under `dependencyManagement` and declare `spring-cloud-starter-vault-config` without an explicit version.

Adding `spring-vault-core` alone does not enable automatic Vault Config Data importing. Conversely, adding the Config Data starter does not automatically enable every secret engine: each backend must still be enabled and configured, with matching workload ACLs.

## 5. Preparing Vault KV v2 and Read Permissions

Suppose we use **KV v2** mounted at `secret/` for application **`orders-api`**, with sample settings for an internal payment gateway. Setup commands are run by an **administrator or infrastructure pipeline** in a test environment:

```bash
# Enable only if the secret mount does not already exist.
vault secrets enable -path=secret kv-v2

# Shared config across apps (contains no real secrets).
vault kv put secret/application \
  payment.gateway.timeout=3s

# App-specific config. api-key value is a test placeholder only.
vault kv put secret/orders-api \
  payment.gateway.base-url=https://sandbox-payments.example.test \
  payment.gateway.api-key=demo-only-replace-me \
  payment.gateway.timeout=2s

# Example overrides for the dev profile.
vault kv put secret/application/dev \
  payment.gateway.timeout=5s

vault kv put secret/orders-api/dev \
  payment.gateway.api-key=demo-dev-only

# Verify with an identity authorized to read lab secrets.
vault kv get secret/orders-api
```

**Never put real keys in shell history or logged terminals.** In production, ingest secrets via controlled provisioning pipelines, separate Vault namespaces/mounts/roles by environment, and avoid sharing secrets across unrelated applications.

### 5.1. KV v2: Friendly Path vs. Actual HTTP Path

When invoking the Vault CLI:

```text
vault kv get secret/orders-api
```

Vault KV v2 uses an HTTP API with an intermediate `data/` segment:

```text
GET /v1/secret/data/orders-api
```

In Spring Cloud Vault, set `backend: secret` and `application-name: orders-api`; **never add `data/` manually to the backend name**. Spring Cloud Vault recognizes versioned KV and constructs the right HTTP path.

A Vault policy for `orders-api` reading only the contexts above:

```hcl
path "secret/data/application" {
  capabilities = ["read"]
}

path "secret/data/orders-api" {
  capabilities = ["read"]
}

path "secret/data/application/dev" {
  capabilities = ["read"]
}

path "secret/data/orders-api/dev" {
  capabilities = ["read"]
}
```

A `read` policy on `secret/data/...` suffices for reading known secrets over KV v2; `list` on `secret/metadata/...` is usually unnecessary. Grant metadata rights only when explicitly required. **Never grant `secret/data/*`** across an entire environment if the app only needs those contexts.

In production, pair workload policies with an auth method such as Kubernetes Auth: bind the Vault role to a specific service account and namespace, cap token TTLs, and never use admin tokens to load configuration.

## 6. `application.yml`: Importing Vault into Spring Boot

The example below uses **Kubernetes Auth**. Assume Vault is mounted/configured and an administrator has bound role `orders-api` to the permitted service account in the target Kubernetes namespace.

```yaml
spring:
  application:
    name: orders-api

  config:
    import: "vault://"

  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES

      kubernetes:
        kubernetes-path: kubernetes
        role: orders-api
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token

      kv:
        enabled: true
        backend: secret
        backend-version: 2
        default-context: application
        application-name: orders-api
        profile-separator: /

      fail-fast: true
```

Property breakdown:

| Property | Meaning |
| --- | --- |
| `spring.config.import: "vault://"` | Uses the **default location**, importing all enabled/configured Spring Cloud Vault secret backends; KV is normally enabled by default. |
| `spring.cloud.vault.uri` | Vault endpoint; use HTTPS with a CA chain trusted by the JVM or Vault client. |
| `authentication: KUBERNETES` | Client reads the service account JWT and logs in via Vault Kubernetes Auth. |
| `kubernetes.role` | **Vault Kubernetes Auth** role—distinct from secrets engine roles. |
| `kv.backend: secret` | KV mount. Effective Vault paths derive from context, profile, and KV version. |
| `kv.default-context: application` | Shared default configuration context across applications. |
| `kv.application-name: orders-api` | App-specific context. If omitted, defaults to `spring.application.name`. |
| `kv.profile-separator: /` | Joins context and profile name, e.g., `orders-api/dev`. |
| `fail-fast: true` | Stops startup early when Spring Cloud Vault cannot fetch config per fail-fast rules; consider missing profile contexts carefully. |

This example embeds no passwords or Vault tokens in source code. The Vault URI is illustrative; substitute your real endpoint, CA trust, and network policies before deployment. The service account JWT file path can vary by Kubernetes distribution/setup, so verify the pod's actual path.

### 6.1. Do You Need `bootstrap.yml`?

With modern Spring Boot and Config Data-capable Spring Cloud Vault, **`spring.config.import` is the preferred integration**. Enable legacy bootstrap contexts only for legacy architectures or verified special requirements. Never configure the same Vault location in both Config Data and legacy bootstrap, as duplicate `PropertySource`s make precedence confusing.

### 6.2. Running Outside Kubernetes

In local development, switch to an appropriate auth method such as AppRole, a short-lived lab token, or platform auth. If you must use `authentication: TOKEN` in a lab, pass the token via **environment variables or out-of-repo secret injection** such as `SPRING_CLOUD_VAULT_TOKEN`. Avoid committing `application.yml` files with real tokens, even in files labeled dev-only.

AppRole requires `role_id` and `secret_id`; delivering `secret_id` securely is its own identity-bootstrapping problem. Use **response wrapping** to hand off `secret_id` safely rather than baking static secrets into container images.

## 7. How Spring Cloud Vault Resolves Contexts and Profiles

Using the default `vault://`, KV contexts are derived from the application name and active profiles. With the config above and profile `dev`, the resolved locations are:

| Context type | Logical KV path | Purpose |
| --- | --- | --- |
| Shared | `secret/application` | Values shared across multiple services. |
| Shared per profile | `secret/application/dev` | Shared values for the dev environment. |
| App-specific | `secret/orders-api` | Application configuration independent of profile. |
| App-specific per profile | `secret/orders-api/dev` | Overrides specifically for `orders-api` in dev. |

With KV v2, Spring Cloud Vault maps these logical contexts to `secret/data/...` API paths automatically. When no profile is active, profile-suffixed contexts are skipped.

When multiple `PropertySource`s define the same key name, **the winning value depends on Config Data, location, and profile precedence**. Normally app/profile-specific contexts override shared contexts; nevertheless, verify exact precedence on your Spring Boot / Spring Cloud release—especially with multiple imports or environment-variable overrides. Never assume "Vault always beats every other config source."

For instance, `payment.gateway.timeout` appears in `application`, `orders-api`, and profile `dev`. Under `dev`, verify expected binding via tests without printing API keys. Avoid placing the same sensitive key across multiple uncontrolled sources where a wrong environment value could win.

### 7.1. Importing Only Explicit Contexts

Default `vault://` can load multiple enabled backends/contexts. To pin exact data sources, use **contextual locations**:

```yaml
spring:
  config:
    import: "vault:///secret/orders-api"
```

`vault:///<context-path>` points to **a single Vault context**. For instance, `vault:///secret/orders-api` selects logical path `secret/orders-api`, whereas `vault://` triggers default app/profile resolution across enabled backends. Multiple contextual locations can be combined in an import list:

```yaml
spring:
  config:
    import:
      - "vault:///secret/application"
      - "vault:///secret/orders-api"
```

With this style, **profile contexts must be listed explicitly if wanted**, rather than relying on Cloud Vault to generate every location. Stick to one consistent import strategy per environment to avoid confusion.

### 7.2. Avoiding Property Name Collisions

You can add prefixes when importing multiple contexts that share key names:

```yaml
spring:
  config:
    import:
      - "vault:///secret/team-a?prefix=team-a."
      - "vault:///secret/team-b?prefix=team-b."
```

If `team-a` defines `api-key`, the app reads `team-a.api-key`; the prefix is concatenated **verbatim** onto keys, so the trailing dot in `prefix=team-a.` is intentional. Before production use, test allowed characters and property-source precedence on your exact library version.

## 8. Binding Vault Configuration into Java

Spring Cloud Vault places KV key/value entries into `Environment` like standard properties. Code does not need `VaultOperations.read(...)` just to fetch an already-imported key.

Suppose Vault stores:

```properties
payment.gateway.base-url=https://sandbox-payments.example.test
payment.gateway.api-key=demo-only-replace-me
payment.gateway.timeout=2s
```

With Spring Boot 3 and Java 17+, use `@ConfigurationProperties` for typed binding:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewaySettings(
        URI baseUrl,
        String apiKey,
        Duration timeout) {

    public PaymentGatewaySettings {
        if (baseUrl == null || !baseUrl.isAbsolute()) {
            throw new IllegalArgumentException(
                    "payment.gateway.base-url must be an absolute URI");
        }
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException(
                    "payment.gateway.api-key is required");
        }
        if (timeout == null || timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException(
                    "payment.gateway.timeout must be positive");
        }
    }
}
```

Enable scanning for `@ConfigurationProperties` classes:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

A service consuming the bound settings:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Service;

@Service
public class PaymentAuthorizationHeaders {

    private final PaymentGatewaySettings settings;

    public PaymentAuthorizationHeaders(PaymentGatewaySettings settings) {
        this.settings = settings;
    }

    public HttpHeaders forGatewayRequest() {
        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(settings.apiKey());
        return headers;
    }
}
```

You can also use `settings.baseUrl()` and `settings.timeout()` when configuring the partner HTTP client. Never log `settings`, call `toString()` on a secret-holding record, or log raw HTTP headers—because Java records generate a `toString()` including all fields unless overridden. If safe fields must be logged, explicitly allowlist non-sensitive fields.

**Benefit of typed binding:** catches bad URLs, blank API keys, and invalid timeouts immediately at startup instead of failing on the first partner call. Combine with `@Validated` and Bean Validation annotations when the validation dependency is present.

### 8.1. When to Use `VaultTemplate` Directly Even with Config Data Imported

Example service calling KV v2 at runtime:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class RuntimeVaultReader {

    private final VaultKeyValueOperations kv;

    public RuntimeVaultReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String currentApiKey() {
        VaultResponse response = kv.get("orders-api");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault KV secret not available");
        }
        Object raw = response.getData().get("payment.gateway.api-key");
        if (!(raw instanceof String value) || value.isBlank()) {
            throw new IllegalStateException("API key missing in Vault KV");
        }
        return value;
    }
}
```

This is a **direct runtime call**, independent of values bound into `PaymentGatewaySettings`. If the same secret is read through both mechanisms, define which source is authoritative and when refreshes occur. Never create two competing paths without a consistent process for updating HTTP clients.

## 9. `optional:vault://`, `fail-fast`, and Behavior During Vault Failures

A common mistake is thinking `optional:vault://` means "keep running no matter what Vault error happens." Spring Cloud Vault documentation describes a stricter mechanism:

- `vault://` is a normal Vault location and **must not be declared optional** by default.
- `optional:vault://` allows skipping Vault Config Data **when Vault is explicitly disabled via `spring.cloud.vault.enabled=false`**—intended for profiles/tests designed to run without Vault.
- Missing Vault contexts (HTTP 404) can be skipped **even when the location is not optional**; `spring.cloud.vault.fail-fast` tells startup to fail when data cannot be fetched per client rules.
- Network errors, TLS failures, 403s, or Vault auth failures **should never be treated as safe fallback triggers**. Exact behavior depends on version and `fail-fast` configuration; test thoroughly for production.

Example configuration **explicitly permitting running without Vault** in a test environment:

```yaml
spring:
  config:
    import: "optional:vault://"
  cloud:
    vault:
      enabled: false
```

In that setup, supply dummy test values from another source and ensure main config does not simultaneously import a mandatory Vault location. **Never use optional to silently fall back to default strings for production secrets.** Mandatory secrets require binding validation and explicit failure policies.

| Symptom | Cause | Control |
| --- | --- | --- |
| Spring says `vault://` is unrecognized | Missing `spring-cloud-starter-vault-config`, incompatible Spring Cloud version, or bad import syntax. | Check dependencies/BOM, `spring.config.import`, and sanitized startup logs. |
| 403 loading KV | Workload token lacks `read` on `secret/data/<context>`, or wrong namespace/role. | Check policy, auth, mount, and KV v2 path. |
| 404 on context | Missing key/path, uncreated profile path, or wrong mount. | Verify context/profile naming; enable `fail-fast` if missing config must abort startup. |
| TLS handshake failure | App doesn't trust Vault CA, hostname mismatch, incomplete chain. | Configure truststore and proper Vault URI; never disable TLS verification. |
| No token / 401 | Wrong Kubernetes JWT role/audience, unauthorized service account, expired token. | Inspect auth method and workload renewal config. |
| Property empty despite key in Vault | Wrong `application-name`, profile separator, context, key, or precedence order. | Inspect mapping logic, test property binding, and verify active sources. |
| Vault disconnects mid-run | Values already bound into beans may remain in memory; runtime Vault calls can fail. | Distinguish startup-loaded values from runtime calls and re-auth/rotation strategy. |
| Secret rotated but app keeps old value | Config Data does not hot-reload all beans by default. | Design refresh/restart or explicit credential update mechanics. |

For critical systems, `fail-fast: true` prevents booting with missing mandatory config. Still account for optional contexts, restart loops, rolling deployments, and recovery during Vault outages. A pod unable to boot when Vault is briefly down impacts availability—tune orchestrator startup probes, timeouts, and retries accordingly.

## 10. Updating Configuration, Secret Rotation, and Token Lifecycles

**Config Data is a startup config-loading mechanism**, not an event bus pushing live updates to every bean. Distinguish three lifecycles:

| Subject | Lifecycle | Appropriate mechanism |
| --- | --- | --- |
| **KV secret** used as config | New KV version written by operator/pipeline. | Config Data loads at startup; explicit refresh/restart applies updates. |
| **Vault client token** | Has TTL, role/policy, and may require re-auth/renewal. | `SessionManager` / workload authentication. |
| **Dynamic credentials** | Have lease, TTL, renewal, or revocation from secrets engine. | `SecretLeaseContainer`, listeners, rotation, and datasource/HTTP client updates. |

If using **dynamic database credentials**, the app needs real lease management and connection-pool switching. Loading a password into `Environment` at startup **does not guarantee** the pool swaps credentials when the lease expires. Spring Vault offers `SecretLeaseContainer` to track secrets/leases and emit events; your application or data layer still must apply new credentials to live resources.

For **Transit encryption**, `VaultTemplate`/`VaultOperations` or Spring Vault Transit APIs fit because encryption is a per-request cryptographic operation, not a startup property. For **PKI**, certificate re-issuance and safe chain/private-key installation differ from loading a static key/value.

### 10.1. Scaling Across Secrets Engines Without Conflicts

An application can combine Config Data KV imports with runtime dynamic backend calls:

```text
Spring Cloud Vault: vault://
  → secret/orders-api (service URLs, feature flags, bootstrap secrets)

Spring Vault: VaultOperations / specialized operations
  → database/creds/orders-readonly (dynamic username/password + lease)
  → transit/encrypt/orders-key (runtime data encryption)
  → pki_int/sign/orders-service (CSR signing when authorized)
```

Do not automatically mount every backend as a property source if the app doesn't need it. Separating layers by purpose minimizes Vault token privileges, prevents property shadowing, and clarifies rotation ownership.

## 11. Security and Production Operations

### 11.1. Workload Authentication and Policies

With Kubernetes Auth, bind the Vault Kubernetes role to the exact service account and namespace (plus any required constraints) so another pod cannot assume `orders-api`'s policy. Grant only the KV paths the app requires. For AppRole, deliver `secret_id` over protected channels with bounded lifetimes; for cloud auth, bind identities to IAM/service identities.

Vault endpoints must use TLS with certificate and CA trust verification. Configure a Spring Cloud Vault truststore where supported by your HTTP client/environment, or manage trust at the JVM truststore level. Never use "skip TLS verification" to bypass connection failures.

### 11.2. Secrets Inside Spring Environment Still Need Protection

Once KV loads into `Environment`, any internal bean permitted to read the property can access the key. Therefore:

- Never log the full `Environment`, secret-bearing `@ConfigurationProperties`, request headers, or raw Vault payloads.
- Secure and restrict Actuator `/env`, `/configprops`, `/heapdump`, thread dumps, and admin endpoints. Never rely solely on Actuator's automatic sanitization.
- Never return secrets through `@RestController`, exception messages, or health check responses.
- Scope Vault permissions per workload; never use root tokens or `secret/data/*` policies.
- Separate `dev`/`staging`/`production` via distinct paths, policies, roles, and—where available—namespaces/mounts.
- Apply allowlist-based masking/sanitization when inspecting property sources; log **key names and status**, never values.

### 11.3. Health and Observability

With Spring Boot Actuator enabled, Spring Cloud Vault can register a Vault health indicator. A healthy indicator showing Vault responds **does not** prove every secret or config context exists and is valid. Also monitor:

- Vault connectivity/auth health, config-read failures, HTTP 403/404/5xx counts, and startup latency.
- TLS certificate and Vault auth token status; alert on re-auth/renewal failures.
- Rollouts picking up updated configs, KV versions, or non-sensitive config version metadata.
- Anomalous access events in Vault audit logs per organizational policy.
- Binding failures due to missing mandatory config after ACL or path edits.

Tag metrics with app name, profile, mount, and error category—never secret values or tokens. Correlate telemetry on both Vault and the app to distinguish network failures from wrong context names.

## 12. Integration Testing Config Data

Unit tests on Java binding classes can use plain test values, but verifying how `vault://` constructs `PropertySource`s requires **booting the Spring application context** against a running Vault. Use a dedicated dev Vault or Testcontainers Vault for CI (never production tokens or data).

Test setup:

1. Enable KV v2 at `secret/`, seeding `secret/application` and `secret/orders-api`.
2. Create a test identity with `read` only on `secret/data/application` and `secret/data/orders-api`; a protected CI-only TOKEN auth may be used if isolated.
3. Point to the test Vault's real host/port and supply the test token via environment variable.
4. Boot Spring Boot with `spring.config.import=vault://` and assert `PaymentGatewaySettings` binds the seeded data.
5. Tear down or disable the test Vault afterward; never leave tokens or passwords in build logs.

Recommended test matrix:

| Case | Setup | Expected |
| --- | --- | --- |
| Working KV v2 | `secret/orders-api` exists with `read` policy. | Bean binds expected key and `Duration` without calling `VaultTemplate` manually. |
| `dev` profile | Profile contexts exist; `spring.profiles.active=dev`. | Profile values bind according to verified precedence. |
| Wrong context name | Different `application-name` or mount. | Startup/binding reports missing config per failure policy without reading the wrong secret. |
| Missing ACL | Identity lacks `secret/data/orders-api`. | Vault returns permission error; startup follows `fail-fast`; API key not logged. |
| Vault stopped | Stop Vault before startup. | Verifies halt/recovery behavior per `fail-fast`/`optional`. |
| Vault explicitly disabled | Test uses `optional:vault://` + `spring.cloud.vault.enabled=false`. | App boots with full dummy config without contacting Vault. |
| Config Data does not auto-refresh | Rotate key in KV v2 after context starts. | Existing beans do not update automatically without explicit refresh/restart. |
| Direct `VaultTemplate` | Read KV at runtime and verify policy. | Reads current value independently of startup-bound Config Data. |
| Bad TLS | JVM does not trust CA or hostname mismatch. | Connection fails cleanly without skipping certificate verification. |
| Invalid data | Missing `api-key`, `timeout` of `0s`, invalid URL. | Bean validation rejects config rather than running with invalid values. |

**Exercise:** Design `orders-api` running in Kubernetes namespace `shop-dev`. The service must read `payment.gateway.api-key` from `secret/orders-api/dev` and timeout from `secret/application/dev`, with a Kubernetes Auth role allowing only service account `orders-api`. Write the KV v2 policy, configure `application.yml`, and describe how to verify which property source wins if the same key appears twice. Then rotate the API key in Vault and demonstrate that the app needs an explicit reload/restart mechanism before beans pick up the new value.

## 13. Implementation Checklist

- [ ] Classify which data needs **Config Data at startup** vs. **runtime `VaultOperations`**.
- [ ] Pick compatible Spring Boot / Spring Cloud BOMs and add `spring-cloud-starter-vault-config`.
- [ ] Configure `spring.config.import: "vault://"` or contextual locations consistently.
- [ ] Place Vault URI, TLS, and workload auth in bootstrap sources reachable before loading Vault Config Data.
- [ ] Verify exact KV v2 mount, `application-name`, default context, profile separator, and resolved contexts.
- [ ] Grant least-privilege `read` on `secret/data/<context>`; avoid write/admin permissions.
- [ ] Bind secrets with typed `@ConfigurationProperties` validating required fields; never log secret-bearing objects.
- [ ] Design startup behavior on Vault errors using `optional:vault://` properly and intentional `fail-fast`.
- [ ] Provide refresh/restart handling for static KV secrets and dedicated lease lifecycles for dynamic credentials.
- [ ] Lock down Actuator, audit/logging, health indicators, and run integration tests against a real test Vault.

**Remember:** **Spring Cloud Vault + Config Data** brings authorized key/value pairs from Vault into Spring Boot configuration at startup via `spring.config.import=vault://`. **Spring Vault + `VaultTemplate`** remains the right tool when actively invoking KV, Transit, PKI, or System APIs at runtime. Using both together works best when configuration sources, permissions, refresh timing, and secret lifecycles are clearly separated.

### References

- Spring Cloud Vault — ConfigData API: https://docs.spring.io/spring-cloud-vault/reference/config-data.html
- Spring Cloud Vault — Key-Value Secret Backend: https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html
- Spring Cloud Vault — Quick Start: https://docs.spring.io/spring-cloud-vault/reference/quickstart.html
- Spring Cloud Vault — Common Application Properties: https://docs.spring.io/spring-cloud-vault/reference/appendix.html
- Spring Vault — Reference Documentation: https://docs.spring.io/spring-vault/reference/
