# SessionManager and Why Not to Log In Again for Each Read

## 1. Context: what steps does a single secret read require?

When a Java application uses **Spring Vault** to access HashiCorp Vault, a `VaultTemplate.read(...)` or `VaultOperations.opsForKeyValue(...)` call requires a valid **Vault client token**. The token represents the workload's identity and carries policies that decide which APIs and paths are allowed. Except for a few special endpoints such as login, Vault normally requires the token in the `X-Vault-Token` header.

The application may obtain a token via Kubernetes auth, AppRole, AWS/GCP/Azure auth, or another preconfigured method. Logging in typically has a cost: obtaining identity evidence from the platform, making an HTTP request to the auth endpoint, checking roles/policies, and generating a token. If those steps are performed **for every secret read**, the application creates extra load and faces unnecessary authentication error risks.

In the **Sessions and Token Lifecycle** chapter, `VaultSessionManager` is the mechanism that manages token acquisition for Vault operations. It separates two responsibilities:

- **ClientAuthentication:** knows *how to prove identity and log in*.
- **VaultSessionManager:** knows *how to provide a session token for Vault operations to use*, and depending on the implementation, may manage renewal or re-authentication.

Business services should depend only on `VaultOperations`/`VaultTemplate`, focusing on KV secrets, Transit encryption, or PKI. They should not manually trigger login inside each read method.

### Processing flow with SessionManager

```mermaid
sequenceDiagram
    autonumber
    participant App as Java service
    participant VT as VaultTemplate
    participant SM as VaultSessionManager
    participant Auth as ClientAuthentication
    participant Vault as HashiCorp Vault

    App->>VT: Read KV v2
    VT->>SM: Get client token
    alt No valid session / login required
        SM->>Auth: Workload login
        Auth->>Vault: Auth request
        Vault-->>Auth: Client token + TTL metadata
        Auth-->>SM: Login token
    else Usable session exists
        SM-->>SM: Use managed token info
    end
    SM-->>VT: Client token
    VT->>Vault: GET KV (X-Vault-Token)
    Vault-->>VT: Data or policy error
    VT-->>App: Read result
```

The diagram describes *logical responsibilities*. With a lifecycle-aware implementation, renew/re-auth operations may be scheduled in the background; with a simple implementation, the token may only be acquired once without automatic renewal. Do not infer from sharing a `VaultTemplate` that every token will always be refreshed.

## 2. Why not log in again for each read?

Suppose an API receives 100 requests per second, and each request reads configuration from KV. If an endpoint calls auth login itself and then reads Vault, within one minute it can generate up to **6,000 logins**, in addition to 6,000 data reads. The actual number of logins also depends on caching, request flow, and how the code is written.

Common drawbacks:

| Issue | Logging in on every read | Using SessionManager with proper lifecycle |
| --- | --- | --- |
| Request latency | Each call adds one or more HTTP/auth steps | Most operations reuse an existing token |
| Load on Vault | Many logins, tokens, audit events, and identity verification queries | Centralizes logins around issuance/renewal/re-authentication needs |
| During transient auth backend failures | Can break reads even when the old token is still valid | A still-valid session can continue to be used |
| Token control | Many scattered tokens, hard to revoke and track | A clear lifecycle per identity/session |
| Concurrency | Easily causes a "login storm" during traffic spikes | Session-managing implementations can reduce duplicate authentications |
| Revocation/permissions | A new token does not fix a misconfigured policy | Separately handles session errors, permission errors, and business errors |

Example code that **should not be used**:

```java
// Anti-pattern: conceptual example, omitting dependency initialization.
public VaultResponse readConfig() {
    ClientAuthentication authentication = createAuthenticationForWorkload();
    VaultTemplate template = new VaultTemplate(vaultEndpoint, authentication);
    return template.read("secret/example");
}
```

Each call constructs a template and an authentication object. With certain authentication configurations, this can lead to repeated logins. The snippet also calls `read` with a raw Vault path, does not distinguish between KV v1/v2, and does not handle a null result. This is only an example of **incorrect lifecycle management**.

The proper approach is to create/inject a `VaultOperations` bean through the Spring context so that the authentication/session components are managed according to the application lifecycle. Sharing a template **does not mean caching secrets**: each `get(...)` can still execute a KV read request, while the token used to authenticate the request is reused or refreshed according to session policy.

## 3. Components in Spring Vault

| Component | Role | Should it be placed in business services? |
| --- | --- | --- |
| `ClientAuthentication` | Performs the login process and obtains a `LoginToken`/token from the auth method | No; configure in the infrastructure layer |
| `VaultSessionManager` | Supplies a session token to `VaultTemplate` and manages session state depending on implementation | No; inject/configure alongside the Vault client |
| `SimpleSessionManager` | Supplies a token via simple authentication; **not** a solution for automatically renewing long-lived tokens | Suitable only when token lifecycle is handled externally or for specific use cases |
| `LifecycleAwareSessionManager` | Manages session lifecycle and supports renew/re-auth mechanisms depending on token and auth method capabilities | Use in the configuration layer when appropriate for the workload |
| `VaultTemplate` / `VaultOperations` | Executes KV, Transit, PKI, and HTTP APIs against Vault using the provided token | Inject and reuse in services |
| `VaultKeyValueOperations` | KV API bound to a selected mount/version | Can be kept as a dependency if the mount/version is fixed |

These class names belong to Spring Vault; how the framework initializes default beans depends on the version, Spring Boot/Spring Cloud Vault integration, and existing configuration. Do not manually create a parallel session manager alongside a framework-managed bean without understanding the difference.

### 3.1. ClientAuthentication is not SessionManager

`ClientAuthentication` answers the question: **what credentials/evidence are used to log in?**

- Kubernetes auth: reads a service account JWT and logs in against a Vault Kubernetes role.
- AppRole: submits `role_id`/`secret_id`.
- Cloud auth: uses AWS IAM, GCP, or Azure evidence generated from the workload's identity.
- Token authentication: supplies a pre-existing token, suitable for externally managed cases or testing.

`VaultSessionManager` answers the question: **when a request needs a token, where does it come from, is the current token still usable, and how is its lifecycle handled?** For a session with a TTL, it must coordinate with renewal or re-authentication capabilities. The session manager does not grant extra permissions to a token: permissions to read KV, Transit, or PKI are still determined by Vault policies.

### 3.2. SimpleSessionManager and LifecycleAwareSessionManager

**SimpleSessionManager** fits simple flows and typically does not implement scheduled renewal or re-login mechanisms. If the initial token expires or is revoked, keeping the same manager does not automatically make that token valid again.

**LifecycleAwareSessionManager** is intended for long-running flows that need more active session management. It can use TTL/renewable metadata to schedule renewals and perform re-login in supported scenarios. Effectiveness depends on the token type, how `ClientAuthentication` generates evidence, and the specific Spring Vault configuration. A non-renewable token cannot be renewed simply because the manager supports renewal.

Do not assume that every `403` error will be automatically retried and cured by the manager. A `403` can be a **policy denial** even when the token is completely valid. Turning every permission error into a re-login easily causes useless login loops and hides authorization mistakes.

### 3.3. Concurrency and reuse scope

In a Spring application, one `VaultOperations` bean is typically used per identity/workload. Concurrent requests share the configured client and the session token supplied by the session manager. Do not store `VaultToken` in a global variable updated manually by business code, and do not mutate role, auth path, Vault namespace, or endpoint across active threads.

If an application needs to access **two Vault clusters** or **two independent identities with different policies**, configure distinct named clients/beans and inject them with `@Qualifier`. Do not switch identities per request on a singleton template.

## 4. Understanding token lifecycle properly

A Vault token is not a string that remains valid forever. Properties to observe:

| Property | Meaning |
| --- | --- |
| **TTL** | How long the token remains valid as evaluated by Vault |
| **Renewable** | Whether Vault allows requests to renew the token |
| **Max TTL / explicit max TTL** | Lifetime upper bound for token types/roles with corresponding constraints |
| **Periodic token** | Can be renewed periodically if it satisfies policy and remaining constraints |
| **Revocation** | A token can be invalidated before its TTL; child tokens/leases may be affected according to Vault's hierarchy |
| **Token policies** | Permission set for APIs and paths; does not change simply through renewal |

TTL is a property determined by the **Vault server** and may be influenced by the auth mount, role, policy, token type, and system limits. Do not assume that setting `token_ttl=1h` on the client guarantees a token always lives for exactly one hour.

### State diagram

```mermaid
stateDiagram-v2
    [*] --> NoToken: Workload starts
    NoToken --> Active: ClientAuthentication login
    Active --> Active: Renew succeeds
    Active --> NeedsReauth: Near/at TTL, cannot renew
    NeedsReauth --> Active: New login if evidence is sufficient
    Active --> Invalid: Vault revokes or expires
    Invalid --> NeedsReauth: Recover per auth strategy
    NeedsReauth --> Error: No new evidence / auth backend failure
    Active --> [*]: Shutdown, revoke if policy requires
```

The states in this diagram represent a model for design and testing, not the exact internal state machine of every `LifecycleAwareSessionManager` version.

### How does renew differ from re-auth?

- **Renew:** asks Vault to extend the **current token** if it is still eligible. Does not reuse input credentials and does not elevate policies.
- **Re-auth:** uses `ClientAuthentication` to perform a **new login** to obtain a new token. This requires identity evidence to still be valid.
- **Re-bootstrap:** if old evidence is no longer usable, the workload must receive **new evidence** from the identity issuer before re-authenticating.

For example: an AppRole has `secret_id_num_uses=1`. The SecretID is consumed on the very first login. When the token expires past its renewal limit, simply calling AppRole login again with the same SecretID will fail. A **flow to issue a new SecretID** or a workload restart with valid bootstrap credentials is required. The session manager does not become a SecretID issuer by itself.

With Kubernetes auth, the service account JWT can be rotated by the platform. To log in again, the authentication implementation must be able to read the current JWT via a mechanism supported by its version; if it holds onto an expired JWT snapshot, re-auth can also fail.

With AWS/GCP/Azure, the SDK/metadata client must be able to generate **fresh cloud identity evidence**, and the cloud principal's permissions must still be valid. Refreshing a Vault token and refreshing cloud credentials are related but not identical.

## 5. Configuring a Spring application to use a framework-managed SessionManager

If the application already uses Spring Cloud Vault, it is generally best to let the framework configure the Vault client and session components from supported properties. For example, a workload running in Kubernetes with the default Vault auth mount `kubernetes`:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: KUBERNETES
      kubernetes:
        role: order-service
        kubernetes-path: kubernetes

app:
  vault:
    kv-mount: kv
    secret-path: apps/order-service
```

`${VAULT_URI}` is a deployment configuration variable, such as `https://vault.example.internal:8200`, not a hardcoded endpoint in source code. Valid TLS trust, Vault-side role binding, and a service account JWT that the workload is permitted to use must be configured. Property names and bootstrap mechanisms must also be verified against the exact Spring Cloud Vault version; when the application loads Spring configuration from Vault Config Data, `spring.config.import` may need to be declared.

When the framework manages the session, business services should not register another `VaultTemplate` with its own token. A Java service reading KV v2:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrderConfigService {

    private final VaultKeyValueOperations kv;
    private final String path;

    public OrderConfigService(
            VaultOperations vault,
            @Value("${app.vault.kv-mount}") String mount,
            @Value("${app.vault.secret-path}") String path) {
        this.kv = vault.opsForKeyValue(mount, KeyValueBackend.KV_2);
        this.path = path;
    }

    public String requireFeatureMode() {
        VaultResponse response = kv.get(path);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault configuration is unavailable");
        }

        Object rawValue = response.getData().get("featureMode");
        if (!(rawValue instanceof String)) {
            throw new IllegalStateException("Vault feature mode is invalid");
        }
        String mode = (String) rawValue;
        if (mode.isBlank()) {
            throw new IllegalStateException("Vault feature mode is blank");
        }
        return mode;
    }
}
```

This service knows only **the KV mount, logical secret path, and `VaultOperations`**. It does not need `role_id`, JWT, AWS credentials, session tokens, or admin policies. For KV v2, `opsForKeyValue(mount, KV_2)` accepts the logical path `apps/order-service`; do not insert `data/` into the `secret-path` property.

The example above does not cache the secret value and does not log the token. If a key holds sensitive data, limit how long it stays in memory and how the value is passed into business logic.

### When using plain Spring Vault

If not using Spring Cloud Vault, you can extend `AbstractVaultConfiguration` to provide `VaultEndpoint` and `ClientAuthentication`. Spring Vault creates the runtime components appropriate for the configured version. For complex lifecycles, configure a dedicated session manager instead of having each service log in on its own.

The example below uses a static token **only to illustrate configuration**, not as a standard choice for automatic token refresh in production:

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultClientConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(URI.create(require("VAULT_URI")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        return new TokenAuthentication(require("VAULT_TOKEN"));
    }

    private static String require(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(key + " is required");
        }
        return value;
    }
}
```

With `TokenAuthentication`, when the token is revoked or expires, the same token string cannot provide a new identity. If you want long-lived session management, use an authentication method that allows re-acquiring evidence or have a system issue a new token, and verify that the session manager is configured properly.

## 6. Operational scenarios to distinguish

### 6.1. Token nears TTL expiration and is renewable

A lifecycle-aware session manager can schedule a renewal before the TTL reaches 0. A successful renewal allows subsequent requests to continue using the token. The exact timing, safety margin, and reaction to renewal errors depend on the implementation/configuration; do not rely on an assumed fixed threshold.

If it is non-renewable or has reached its max TTL, Vault may reject renewal. Re-auth is then needed if the login method is still usable. If re-auth is unavailable, the application should report a degraded/failed state in a controlled manner rather than using an expired token or retrying login continuously.

### 6.2. Token is revoked prematurely

A Vault admin may revoke the token, or the token may be invalidated by policy or parent token lifecycle. Requests using the old token will be rejected by Vault. Review audit logs and re-auth capability, and handle failed requests according to the application's error-handling mechanism. Do not assume every `403` means the token was revoked.

### 6.3. Policy lacks permissions

A valid token that lacks permission to read `kv/data/apps/order-service` will still cause KV to return `403 permission denied`. Logging in again with the same role typically issues a token with the same policies and **does not resolve the root cause**. Compare the actual policies, KV v1/v2 mount, path, and Vault role capabilities.

### 6.4. Auth backend is temporarily unavailable

If the current token is still valid, a properly configured application can continue reading KV while the auth backend is failing, as long as KV requests and Vault connectivity remain healthy. However, once the token expires and re-auth is required, an auth outage can disrupt the service. Measure login/renew failure rates and set alerts before tokens expire widely.

### 6.5. Horizontal scaling and rolling deployments

Each replica should have a controlled identity and session lifecycle. When 100 Pods start simultaneously, a high login spike can occur during bootstrap, even when each Pod uses a SessionManager. Consider readiness probes, rollout rate, TTL, rate limits, and initialization time.

Do not arbitrarily share a single application token across all replicas just to reduce logins. Doing so expands the blast radius if one replica is compromised and complicates revocation. Each replica can have its own token while reusing that token across requests within that replica.

## 7. Session token and dynamic secret lease are two separate lifecycles

Suppose an application reads static configuration secrets from KV while simultaneously requesting dynamic database credentials from the Vault database engine.

| Object | Issued by? | What must be handled? |
| --- | --- | --- |
| **Vault client token** | Auth method at `auth/.../login` | Login, TTL, renew, re-auth, revoke |
| **KV secret value** | KV secrets engine | Value rotation, caching if any, read access control; usually has no lease renewal like dynamic credentials |
| **Dynamic database credentials** | Database secrets engine | Lease ID, credential TTL, renew/revoke lease, and replacing credentials upon expiration |
| **PKI certificate** | PKI secrets engine | Certificate validity period, renewal/reissue per policy, updating keystore/TLS client |
| **Transit encryption result** | Transit secrets engine | Key version, ciphertext, and API call permissions; not a session token |

`VaultSessionManager` manages the Vault client's **session token**. It **does not automatically manage every lease** for secrets the application has retrieved. For dynamic secrets, Spring Vault provides components to help manage secret/lease lifecycles depending on version and usage; an application may also need to design rotation, connection pool replacement, and revocation handling itself.

A live token does not mean an already issued database credential or certificate is still valid. Conversely, when a token is revoked, the parent token/lease relationship may affect dynamic secrets depending on how Vault issued them. Always check the lifecycle of each type of data in use.

## 8. Systematic session error diagnosis

| Symptom | Check first | Action |
| --- | --- | --- |
| Every request triggers an auth login | `VaultTemplate`/`VaultSessionManager` created per request or per operation; custom auth called directly | Move to an application-context-managed bean and inspect lifecycle |
| Application fails right after a TTL period | Token expired, non-renewable, or unable to re-auth | Check TTL/max TTL, session manager, and bootstrap credentials |
| Renew fails while a fresh login succeeds | Token reached renewal limit or was revoked; auth method is still valid | Inspect re-auth strategy and impact on in-flight requests during session transition |
| AppRole re-auth fails | `secret_id_num_uses=1` or SecretID expired | Design fresh SecretID issuance via issuer/bootstrap |
| Kubernetes auth fails after JWT rotation | Auth component holds stale JWT or role binding changed | Verify how the current token file is read and check Kubernetes role |
| Vault returns `403` even with a new token | Wrong policy/path/mount; workload IAM is not necessarily the cause | Check Vault token policies and operation capabilities |
| Multiple replicas fail simultaneously during deploy | Auth backend, network, rate limit, or identity provisioner overloaded | Throttle rollout rate, monitor login/renew, and retry with backoff |
| SSL/TLS or timeout errors | Wrong Vault URI, trust, DNS/proxy, or HTTP client configuration | Fix connectivity, CA trust, and timeouts; do not rotate tokens needlessly |
| Metrics expose tokens | Instrumentation captures auth headers/bodies or overly broad audit log access | Redact `X-Vault-Token` and payloads; restrict log viewing permissions |

When retrying, classify the error first: transient network timeouts or `5xx` errors may warrant bounded backoff; `403` due to misconfigured policy requires fixing the policy; an expired token requires a session/auth strategy; a missing secret path requires handling missing values. Do not retry indefinitely lest a single failure turn into an auth storm.

## 9. Security and monitoring

### Protecting tokens

- Never write `X-Vault-Token`, `client_token`, SecretID, JWT, or signed cloud requests into logs, tracing spans, exceptions, HTTP responses, or metric labels.
- Never store a root token in images/containers or committed configuration. Workloads should use least-privilege policies, separating KV, Transit, and PKI permissions as needed.
- Use HTTPS and verify the Vault server certificate. Never disable TLS verification to "fix" login errors.
- Limit the lifetime of bootstrap credentials, protect the refresh path, and revoke unneeded tokens when appropriate.
- Do not expose the session manager or token supplier through an application debug endpoint.

### Useful metrics

Observe, without exposing secrets:

- Success/failure rates for **login**, **renew**, and **re-auth**.
- Login duration, KV read latency, and `401/403/429/5xx` rates grouped by operation.
- Number of sessions/tokens created per workload and auth rate per unit of time.
- Alerts when consecutive renewals fail or a token approaches expiration without successful re-authentication.
- Request failure rate after restarts/scaling and during Vault/auth backend incidents.

Vault-side audit logs can help distinguish successful logins, policy denials, and revocations. Configure audit log access permissions carefully because paths and metadata can reveal operational structure; do not copy audit entries containing sensitive data into application logs.

## 10. Hands-on: proving session reuse

Prepare an isolated test Vault instance with a KV v2 mount `kv` and a workload auth method. Create a read-only policy for `kv/data/apps/order-service` and issue a role with a short TTL for observation. Do not use a root token as the application identity in permission tests.

1. Create a Spring application with `OrderConfigService` as in the example, injecting `VaultOperations` from the container.
2. Call `requireFeatureMode()` multiple times sequentially and concurrently; verify KV reads succeed while the token remains valid.
3. Measure the number of **logins** from Vault audit/metrics. With a properly shared session, the login count is typically much smaller than the KV read count. Do not assert "exactly one login" because renewals, re-auth, and bootstrap can occur.
4. Shorten the TTL in the test environment or wait until near expiration; observe renewal if the token permits it, and how the application behaves when renewal is not possible.
5. Revoke the test session token using an authorized administrative identity, and observe the HTTP error and re-auth path if supported by the configuration.
6. Change the policy to deny reading a KV path, confirming that login can succeed while the KV operation fails with `403`; do not treat re-login as a way to fix policies.
7. Start multiple instances and observe the load on the auth backend. Ensure instances do not unintentionally share a token or a single-use bootstrap secret unexpectedly.
8. Verify that logs and metrics do not contain tokens, KV data, JWTs, or SecretIDs.

### Recommended tests

**Unit test:** mock `VaultOperations`/`VaultKeyValueOperations` to verify that the service returns the expected result or throws when the secret is missing, has the wrong type, or Vault throws an exception. This does not prove the session manager works properly, but isolates business code bugs.

**Integration test:** run a test Vault instance (for example Testcontainers) with an appropriate auth method and role. Use a short TTL, least-privilege policy, and a revocation flow to test renew/re-auth. If authenticating with Kubernetes/AWS/GCP/Azure, simulate or provide compatible identity evidence; mocking metadata alone does not prove Vault verifies a real principal.

**Load test:** run concurrent reads and compare the login-to-KV-request ratio between creating a client per request and sharing a bean. Observe latency, connection limits, and login spikes on app restart. Run load tests only in authorized environments.

## 11. SessionManager design checklist

- The application has **one clear authentication/session configuration** per Vault identity; services only inject `VaultOperations`.
- No login or `VaultTemplate` creation inside individual KV/Transit/PKI read calls.
- Understand which session manager implementation is used: simple or lifecycle-aware; do not assume automatic renewal unless configured and verified.
- Know the actual TTL, renewable flag, max TTL, and revocation conditions of the Vault role/token.
- Have a **re-auth** path with fresh evidence; pay special attention to single-use AppRole SecretIDs, Kubernetes JWT rotation, and short-lived cloud credentials.
- Distinguish `403` permission errors, expired token errors, connectivity errors, and missing secrets.
- Monitor login/renew/re-auth, and test restart, scaling, revocation, and auth backend failures.
- Manage **dynamic secret leases/TTLs**, PKI certificates, and KV configuration lifecycles separately; the session token does not replace those mechanisms.
- Keep tokens/credentials out of logs, metrics, source code, and debug endpoints; enforce TLS and restrict Vault policies.

**Key takeaway:** `VaultSessionManager` keeps the application's token lifecycle in one place so `VaultTemplate` uses it consistently. **Logging in is an identity-issuance operation**, while **reading a secret is a business operation**. Separating these two reduces Vault load, limits failure blast radius, and makes renew, re-auth, and revoke strategies manageable and testable.
