# Reusing `VaultTemplate` and Keeping Configuration Stable

`VaultTemplate` is Spring Vault's primary entry point when a Java application needs to read/write secrets, call Transit, or use other HashiCorp Vault APIs. In a long-running application, the standard practice is to configure a single `VaultTemplate` (or `VaultOperations` interface) as a Spring bean and inject it into services that access Vault. Requests reuse the configured client, while authentication and session management are handled by their dedicated components.

This lesson focuses on **reusing the template with the proper lifecycle** and **keeping endpoints, authentication methods, TLS, KV mounts, and secret paths consistent** across calls. This forms the baseline to avoid creating redundant clients, losing track of tokens, and introducing environment configuration drift.

## 1. What Should Be Reused?

Distinguish three layers of responsibility:

| Component | Responsibility | Sound Management Approach |
| --- | --- | --- |
| `VaultTemplate` / `VaultOperations` | Provides Vault operations, coordinates HTTP and authentication via configured components | Share across the Spring application context lifecycle |
| `ClientAuthentication` / `VaultSessionManager` | Authenticates the workload and supplies tokens for calling Vault; depending on configuration, may support renewal or re-authentication | Create alongside application configuration and let the session manager handle token lifecycles |
| `VaultKeyValueOperations` | KV operations interface bound to a chosen mount and engine version | Can be held as a service dependency when mount and version are fixed |

For example, a service reading secrets across many HTTP requests does not need to instantiate `new VaultTemplate(...)` per request. Repeatedly creating templates duplicates HTTP, session, and auth configuration, making troubleshooting harder. **Reusing the template does not mean caching secret contents**: calling `get(...)` is still a Vault access operation unless the application explicitly designs a separate cache layer.

`VaultTemplate` is typically used as a singleton bean across concurrent tasks. The prerequisite is that its companion HTTP, authentication, and session manager components are configured properly; never mutate shared configuration objects while requests are running. Never store the current token or secret data in mutable service fields just to "speed things up".

## 2. Flow When Multiple Services Share a Template

```mermaid
flowchart LR
    A[REST Controller] --> B[OrderService]
    C[Scheduled Job] --> D[CredentialReader]
    B --> E[VaultOperations bean]
    D --> E
    E --> F[Auth / Session Manager]
    E --> G[HTTP Client]
    G --> H[HashiCorp Vault]
    F -. provides token .-> E
```

Each business component depends on `VaultOperations` rather than constructing endpoints and tokens itself. When you need to change the Vault URI, trusted CA, or auth mechanism for an environment, you update initialization configuration and redeploy through change control. Business code does not need to know whether tokens came from Kubernetes, AppRole, or another method.

If different groups of tasks genuinely require **different policies, namespaces, or Vault clusters**, define clearly named beans and inject them with `@Qualifier`. Never take a single template and mutate its endpoint, namespace, or token per request to "switch identities" on a shared client.

## 3. Consistent Configuration from a Single Source

### 3.1. Prefer Framework-Managed Beans

When an application integrates **Spring Cloud Vault**, take advantage of the configuration and Vault beans the framework provides. The example below illustrates a workload running in Kubernetes; environment variables must be supplied at deployment time:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: KUBERNETES
      kubernetes:
        role: ${VAULT_K8S_ROLE}

app:
  vault:
    kv-mount: ${VAULT_KV_MOUNT:secret}
    config-path: ${VAULT_CONFIG_PATH:apps/order-service}
```

The `spring.cloud.vault` block applies only when the application includes the corresponding Spring Cloud Vault integration. Kubernetes authentication also requires Vault Kubernetes auth to be configured properly, the Pod's service account token to be readable, and policies attached to the role. In practice, you also need TLS/truststore settings, HTTP timeouts, and configuration initialization matching your library version.

When using **plain Spring Vault**, you can define a configuration class extending `AbstractVaultConfiguration`. The minimal example below reads a token from the environment for local practice and **does not represent a production token issuance and renewal strategy**:

```java
import java.net.URI;
import java.util.Objects;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultClientConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(URI.create(requiredEnv("VAULT_URI")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        return new TokenAuthentication(requiredEnv("VAULT_TOKEN"));
    }

    private static String requiredEnv(String name) {
        String value = Objects.requireNonNull(
                System.getenv(name), name + " is missing");
        if (value.isBlank()) {
            throw new IllegalStateException(name + " is blank");
        }
        return value;
    }
}
```

The configuration class creates beans bound to the Spring context lifecycle; business code simply injects `VaultOperations`. In real workloads, replace static `TokenAuthentication` with a suitable authentication mechanism like Kubernetes/AppRole paired with a `VaultSessionManager` configured for re-authentication/renewal. If the framework already creates `VaultTemplate`, avoid registering a duplicate bean for the same role just to "reuse" it—stick to a single primary configuration source.

### 3.2. Encapsulating KV Operations Inside a Service

Suppose a KV **v2** secrets engine is mounted at `secret/`, and the application stores config at key `apps/order-service`. A service can hold a KV operations handle for that fixed mount:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrderSecretReader {

    private final VaultKeyValueOperations kv;
    private final String secretPath;

    public OrderSecretReader(
            VaultOperations vault,
            @Value("${app.vault.kv-mount}") String mount,
            @Value("${app.vault.config-path}") String secretPath) {

        this.kv = vault.opsForKeyValue(
                mount,
                VaultKeyValueOperationsSupport.KeyValueBackend.KV_2);
        this.secretPath = secretPath;
    }

    public String readWebhookSigningKey() {
        VaultResponse response = kv.get(secretPath);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault configuration is unavailable");
        }

        Object value = response.getData().get("webhookSigningKey");
        if (!(value instanceof String key) || key.isBlank()) {
            throw new IllegalStateException("Required Vault key is missing");
        }

        return key;
    }
}
```

Notable points:

- `VaultOperations` is injected by Spring into the constructor, not created inside `readWebhookSigningKey()`.
- `opsForKeyValue(mount, KV_2)` fixes the **mount path** and KV v2 backend once for the service. `secretPath` is the **logical path inside the mount**; do not manually insert `data/` when using this KV v2 API.
- Each call to `kv.get(...)` reads the corresponding data from Vault. Use the retrieved data only within its required scope; never write secret values into logs, metric labels, or error messages.
- The example assumes the key contains a string `webhookSigningKey`. Confirm the real format against your application's secret schema.

For applications using multiple backend types, create specialized services (`OrderSecretReader`, `TransitCryptoService`, `CertificateIssuer`) that all share `VaultOperations`. Each service owns only the business operations and path configurations it genuinely needs.

## 4. What Does "Stable" Configuration Mean?

Stable does not mean tokens or secrets never change. It means **configuration sources and responsibility boundaries are explicit**, so no request arbitrarily mutates the client identity or active backend.

| Configuration | Where Should It Live? | Operational Rule |
| --- | --- | --- |
| Vault URI and TLS trust | Deployment / application configuration | Consistent per environment; use HTTPS and verify server certificates |
| Auth method and role | Workload configuration | Enforce least privilege; avoid hardcoding tokens in source |
| KV mount and KV v1/v2 | Application properties | Match the mount enabled on Vault; do not confuse `secret/data/foo` with KV v2 logical path `foo` |
| Logical secret path | Properties or business config layer | Stable naming with clear ownership; avoid building paths from untrusted input |
| Timeouts and retry policy | HTTP/client policy configuration | Bound duration and attempt counts; measure errors |
| Token TTL, renewal, and re-auth | Session/authentication mechanism | Allow tokens to rotate without recreating templates per request |
| Dynamic secret TTL/lease | Lease/secret management component | Track renew/revoke separately; do not assume the template manages every lease automatically |

A maintainable deployment strategy keeps configuration variable names fixed across `dev`, `staging`, and `production`, varying only **values** via secret stores or deployment config. For example, the same service code can use mount `secret` in dev and mount `kv-apps` in production when configured explicitly. Never "guess" KV v1/v2 from mount names.

If endpoints, roles, or CAs must change at runtime, use a tested application context refresh or rolling Pod replacement. Never invoke setters on shared objects while threads are actively accessing Vault.

## 5. Token and Lease Lifecycles When the Template Is Reused

`VaultTemplate` is the operations layer; creating and renewing tokens belongs to how you configure the authentication/session manager. For long-running workloads, verify:

1. **Bootstrap:** the application acquires its initial identity via Kubernetes auth, AppRole, or a Vault-approved method; never bake root tokens into images.
2. **Session:** when a token nears expiration or becomes invalid, the session manager must have a renewal or re-authentication strategy aligned with the auth method and token policy.
3. **Revocation:** tokens can be revoked before TTL; the application must handle errors and allow the auth mechanism to recover where appropriate.
4. **Dynamic secret leases:** dynamically issued database credentials or certificates carry their own lease/TTL. Reusing the template **does not automatically refresh** previously returned secrets; use a lease-management component and an appropriate credential replacement plan.

With static `TokenAuthentication` in local examples, do not assume a new token is fetched automatically once the token expires. Sharing a template only eliminates repeated client initialization; session continuity depends on the specific auth/session design.

**Security principle:** workload tokens should carry policies permitting only needed paths/methods, appropriate lifetimes, mandatory TLS, and rotation/revocation procedures. Separate roles for KV reads, Transit encryption, and PKI issuance when they require distinct privileges.

## 6. Common Issues When Sharing `VaultTemplate`

| Symptom | Likely Cause to Check | Fix |
| --- | --- | --- |
| Works intermittently, then auth fails | Token expired/revoked; session manager failed to renew or re-authenticate | Inspect auth config and token lifetime; verify re-auth flow |
| `403 permission denied` | Policy forbids path or operation; wrong workload role | Verify mount, policy, and identity; never retry permission errors infinitely |
| Key missing / empty data | Wrong logical path, mount, KV v1/v2, or key not provisioned | Confirm mount/version/path; handle missing data explicitly |
| TLS or connection errors | Endpoint/CA/hostname/timeout mismatch | Fix trust config, URI, and network connectivity |
| Intermittent `429` or `5xx` | Rate limiting or transient Vault outage | Bounded retries with appropriate backoff; verify idempotency |
| Stale secret values used | Application caches or retains secrets too long | Define TTL/cache invalidation and refresh on rotation |
| Excessive connections/auth calls under load | Creating `VaultTemplate` inside loops/requests or misconfigured session | Share bean, review HTTP client/session manager, and measure auth call counts |

Example of what **not** to do:

```java
// Anti-pattern: constructing a new client on every request.
String readSecretForRequest() {
    VaultTemplate template = new VaultTemplate(endpoint, clientAuthentication);
    return String.valueOf(template.read("secret/example"));
}
```

This snippet also relies on unshown `endpoint`/`clientAuthentication` fields, uses the raw path API, and lacks null handling. It exists solely to illustrate the **client lifecycle** anti-pattern. The standard approach is injecting a configured `VaultOperations` into the handler class and using the matching backend API.

Regarding retries, only automate retries for operations that can be safely retried; certificate issuance, credential creation, or side-effecting calls require separate evaluation. Never retry all errors with one generic mechanism because `403` and misconfigurations cannot self-heal via retries.

## 7. Observing and Testing Shared Configuration

To verify that reuse is working well, collect **response latency, error rates by operation/backend, re-authentication counts, and session/lease health**. Label metrics with operation name, backend name, and HTTP status where appropriate; never put tokens, ciphertext, sensitive secret paths, or secret values into logs or metric labels. Distinguish connection errors, access errors, and missing data.

Test at two levels:

- **Unit tests:** mock `VaultOperations`/`VaultKeyValueOperations` to verify how the service handles missing secrets, mistyped data, and Vault exceptions.
- **Integration tests:** run an isolated Vault test instance (e.g., Testcontainers), enable KV v2, attach minimal policies, and authenticate just as the workload will. Test reading the same key across multiple requests, concurrent reads, `403` errors, non-existent keys, expired/revoked tokens, TLS, and invalid paths. Never use a root token as proof that production policies work.
- **Configuration tests:** verify the app context contains the expected number of Vault beans, services share the dependency, and properties specify the right mount/version/URI. If multiple Vault clusters exist, verify `@Qualifier` wires the right client into each service.

A short hands-on exercise:

1. Create a KV v2 secret at `secret/apps/order-service` with field `webhookSigningKey` in a test Vault.
2. Configure Vault URI, workload auth, and `app.vault.*` properties; call `readWebhookSigningKey()` multiple times on the same service instance.
3. Update the key's value in Vault and read again to observe the difference between **calling Vault** and **application-side caching**.
4. Revoke read permission on the path and try again; observe how the application handles `403` without exposing secret contents.
5. Restore the policy, then inspect concurrent calls and session/auth creation counts in safe metrics/logs.

## 8. Pre-Deployment Checklist

- One explicit configuration source builds `VaultOperations`/`VaultTemplate`; services use constructor injection and never instantiate clients per request.
- URI, TLS, timeouts, workload role, namespace (if used), KV mount, and version are environment-specific and validated at startup.
- Vault identities hold minimal policies; tokens and auth credentials are never hardcoded, logged, or unnecessarily shared.
- Token/re-auth lifecycles and **dynamic secret lease** lifecycles are designed, monitored, and tested separately.
- Retries apply only to transient errors and safe operations, with timeouts, backoff, and observability metrics.
- KV read flows explicitly handle missing/malformed data without exposing secrets in errors or unauthorized responses.
- Concurrency, per-environment configs, and rotation/revocation scenarios are tested against a test Vault.

**Takeaway:** Reusing `VaultTemplate` keeps business code consistent and avoids client recreation; real operational stability comes from centralized configuration, proper authentication/session lifecycles, least-privilege policies, and operational failure testing.
