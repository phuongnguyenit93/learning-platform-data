# Login Timing and Token Reuse in Spring Vault

## 1. Why Must You Distinguish Login Timing from Each Vault Access?

In Java applications using **Spring Vault**, `VaultTemplate` is the main entry point for reading KV secrets, calling Transit encryption, requesting certificates via PKI, or performing other Vault operations. Those calls require a Vault-accepted identity, typically represented as a **Vault token**. However, **each secret-read request does not correspond to a new login**.

A workload such as `order-service` can log in using a Kubernetes ServiceAccount JWT or AppRole, receive a policy-bound token, and reuse that token across hundreds of Vault requests. Holding and reusing the token is the job of Spring Vault's session management layer. If an application re-logs in for every operation, load on the auth backend increases, latency rises, excess tokens are minted, and token lifecycles become hard to control.

This lesson focuses on four questions:

1. **When** does Spring Vault actually acquire a token or send a login request?
2. **Which component** reuses the token across `VaultTemplate` calls?
3. **What happens** when a token nears expiration, is revoked, or the workload restarts?
4. **How do you choose and verify** a token-management strategy that is both resilient and policy-compliant?

Within the **Authentication Foundations** chapter, this topic bridges workload authentication mechanisms and upcoming lessons on token lifecycles, leases, authorization, errors, and observability.

## 2. Three Components to Understand Clearly

| Component | Role | Example |
| --- | --- | --- |
| `ClientAuthentication` | Supplies a method to acquire a token from workload identity; may perform an actual login request or return a pre-existing token | `TokenAuthentication`, `AppRoleAuthentication`, `KubernetesAuthentication` |
| `SessionManager` | Decides when to acquire a token, reuses it, and—depending on implementation—renews/revokes it | `SimpleSessionManager`, `LifecycleAwareSessionManager` |
| `VaultTemplate` / `VaultOperations` | Uses the authenticated session to send API calls to KV, Transit, PKI, and policy-permitted endpoints | `read(...)`, `opsForKeyValue(...)`, `opsForTransit()` |

Keep these two actions separate:

- **Login**: sends initial identity proof to an auth method—such as `POST /v1/auth/approle/login` or `POST /v1/auth/kubernetes/login`—and receives a Vault token.
- **Using the token**: sends business requests with the active token, typically via the `X-Vault-Token` header, such as `GET /v1/secret/data/orders`. Vault validates the token and ACL policies on **every request**; Vault does not mint a new token per read.

There is one important exception: `TokenAuthentication` receives an **externally issued token**. It returns that token to `SessionManager`, so calling `ClientAuthentication.login()` itself does not mint a new token through an auth login endpoint. `ClientAuthentication.login()` is a Java method name, not proof that an HTTP login always occurs.

## 3. Timeline: When Does Login Occur?

Creating `VaultTemplate`, initializing Spring beans, first secret access, and token renewal happen at different points in time. Never deduce login timing solely from the fact that the service just started.

| Event | Impact on authentication |
| --- | --- |
| App creates Spring Vault configuration beans | Client and session manager are wired. Depending on config and initialization hooks, a session may be acquired right here. |
| App loads config/secrets from Vault at startup | An actual access can trigger token acquisition very early, even before the app is ready for HTTP traffic. |
| First `SessionManager.getSessionToken()` when no token exists yet | Session manager calls `ClientAuthentication`; AppRole/Kubernetes auth can issue an HTTP login. |
| Subsequent `VaultTemplate` calls in the same session | Typically reuses the managed token; does not create a new login session per request. |
| Token nears expiration | A lifecycle-aware session manager can proactively renew; when renewal is no longer possible, a new token must be obtained via the appropriate auth mechanism. |
| Token is revoked or app restarts | Old token becomes unusable; in-memory process cache is lost on restart and the session must be re-established. |

**How to verify accurately in your environment:** inspect Vault audit logs to distinguish `auth/<method>/login`, `auth/token/lookup-self`, and `auth/token/renew-self` requests from secret-reading requests, while observing bean initialization timing, readiness checks, and `VaultTemplate` calls. Avoid logging actual token values.

### Typical Flow with Workload Authentication

```mermaid
sequenceDiagram
    participant App as Java workload
    participant SM as SessionManager
    participant Auth as Vault auth method
    participant API as Vault secret API

    App->>SM: Need token for VaultTemplate
    alt No active session yet
        SM->>Auth: Log in via AppRole / Kubernetes JWT
        Auth-->>SM: LoginToken + TTL / renewable / policies
    else Current token is still managed
        SM-->>SM: Reuse session token
    end
    SM-->>App: Active token
    App->>API: Read secret + X-Vault-Token
    API-->>App: Result or ACL error

    opt Token is renewable
        SM->>Auth: renew-self before expiration
        Auth-->>SM: New TTL
    end
    opt Cannot renew and re-login credential exists
        SM->>Auth: Fresh login when needed
        Auth-->>SM: Next token
    end
```

The diagram shows the **logical flow**, not a guarantee that every implementation sends the exact same number of requests. For example, `TokenAuthentication` skips the login step; if static token lookup is enabled, a `lookup-self` request occurs instead. Network errors can also cause a login/renewal attempt to fail despite valid configuration.

### Proactive Startup Check vs. Lazy Login on First Access?

- **Proactive check at startup**: executes a permitted Vault operation during initialization/readiness. Advantage: detects bad credentials, missing policies, or unreachable Vault early; trade-off: increases startup dependency on Vault.
- **Login on first actual access**: reduces startup work, though auth failures and login latency hit the first request. Exact behavior depends on bean configuration and lifecycle.
- **Loading secrets into application config** via Spring Cloud Vault: the system may reach Vault during ConfigData loading, earlier than `VaultTemplate` calls made by business code. Distinguish Spring Cloud Vault timing from plain Spring Vault core timing.

If readiness depends on Vault, use a purposeful, time-bounded, least-privilege probe; never accidentally turn every health probe into a brand-new login.

## 4. Comparing Two Token Session Managers

| Criterion | `SimpleSessionManager` | `LifecycleAwareSessionManager` |
| --- | --- | --- |
| Initial token acquisition | Calls `ClientAuthentication` and retains the token | Calls `ClientAuthentication` when a session is needed, synchronized across concurrent threads |
| Reuse | Yes, uses the same token for the session manager's lifetime | Yes, uses the session-managed token |
| TTL-based renewal | **Does not auto-refresh** | Can schedule renewal when the token carries lease/TTL info and Vault allows it |
| Token expiration | Does not repair session state via refresh; app may keep sending the stale token and fail | Can drop the invalid token state and renew or re-login per auth mechanism |
| Revocation on shutdown | Does not manage revocation | Can revoke **eligible `LoginToken`s**, depending on the auth-issued token type |
| When to use | Short demos, fixed tokens managed/rotated externally in a controlled manner | Long-running workloads requiring session lifecycle management |

`SimpleSessionManager` synchronizes initial token acquisition and retains the result; **do not expect** it to automatically notice a new token written to a secret volume or environment variable after initialization.

`LifecycleAwareSessionManager` is lifetime-aware and renews tokens within Vault's actual capabilities. For tokens from login-based methods like AppRole or Kubernetes, Spring Vault receives a `LoginToken` with TTL and `renewable` info. When the session manager closes, eligible login-issued tokens can be revoked. With `TokenAuthentication`, the client returns a plain `VaultToken`: the session manager can run **self-lookup** to discover TTL and renew if permitted, yet it **does not automatically revoke** that static token on shutdown and does not automatically pick up externally rotated token values.

When extending `AbstractVaultConfiguration`, Spring Vault configures `LifecycleAwareSessionManager` by default. Therefore, do not assume every app uses `SimpleSessionManager` merely because you see `TokenAuthentication`.

## 5. Java Example: Fixed Token and Reusing `VaultTemplate`

The following example uses a pre-issued token to **illustrate token reuse**, without AppRole/Kubernetes HTTP logins. The sample setup is based on Spring Vault core:

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.config.AbstractVaultConfiguration;
import org.springframework.vault.client.VaultEndpoint;

@Configuration
public class VaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create("https://vault.example.internal:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing VAULT_TOKEN");
        }
        return new TokenAuthentication(token);
    }
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderSecretReader {

    private final VaultOperations vault;

    public OrderSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public void checkSecretAccess() {
        // KV v2 API path when the mount is "secret".
        VaultResponse first = vault.read("secret/data/orders");
        VaultResponse second = vault.read("secret/data/orders");

        if (first == null || second == null) {
            throw new IllegalStateException("Secret not found");
        }
        // Never print secret contents or the Vault token to logs.
    }
}
```

Key observations:

1. Spring manages a shared `VaultOperations`/`VaultTemplate` instance; two `read` calls are **two KV requests**, not automatically two logins.
2. `TokenAuthentication` already holds the input token; no `auth/approle/login` or `auth/kubernetes/login` request happens for these two reads.
3. `AbstractVaultConfiguration` uses a lifecycle-capable session manager; if lookup is configured and Vault policies permit, you may see `auth/token/lookup-self` or `renew-self` requests.
4. `secret/data/orders` is the **KV version 2** API path for mount `secret`. For KV-only operations you can use `opsForKeyValue("secret", KV_2)`; the choice of client API does not alter token session principles.
5. The example uses an environment variable for brevity; production should use **workload identity** (Kubernetes, AppRole with proper secret-id lifecycle, or infrastructure-trusted mechanisms), minimal policies, and protected initial identity inputs.

When replacing `clientAuthentication()` with an AppRole/Kubernetes implementation, the first session acquisition asks Vault to issue a new token. Keep a single shared `SessionManager` so KV, Transit, and PKI calls within **the same identity scope** reuse that session.

## 6. TTL, Renew, Re-Login, and Revoke Are Four Different Things

Suppose a workload logs in at 09:00 and receives a token with a 30-minute TTL (illustrative value). At 09:15, all requests still use the current token. Approaching 09:30, the session manager may call Vault to renew. **Renew keeps the current token and extends its validity by the TTL Vault returns**; conversely, **re-login reuses the initial identity to request a different token**. If a token is revoked, only valid credentials and an appropriate auth method allow re-authenticating.

| Concept | Meaning | Consequence for the application |
| --- | --- | --- |
| `TTL` | Remaining validity time of the token | Once expired, the token is no longer accepted by Vault |
| `renewable` | Whether the token permits renewal requests | This flag **does not guarantee** renewal always succeeds or runs indefinitely |
| `max_ttl` / `explicit_max_ttl` | Maximum lifetime limits enforced by Vault | The token can hit a ceiling forcing a fresh login |
| Periodic token | Token issued with a `period`, sustainable via timely renewals | Still bounded by `explicit_max_ttl` if set, or revocation |
| Revoke | Explicitly invalidates a token/lease | A revoked token cannot be recovered by retrying KV requests |
| `LoginToken` and `VaultToken` | Spring Vault object types holding tokens and lifecycle metadata | Affects renewal scheduling and shutdown revocation behavior |

Do not equate **token TTL** with **dynamic secret lease**:

- A token authenticates Vault operations. If the token expires, subsequent Vault requests fail.
- Dynamic secrets such as database/PKI credentials carry **their own lease** (if the engine issues leases), renewed or rotated separately per engine contract and application usage.
- Ordinary KV secrets **do not issue dynamic leases** like database credentials; reading KV repeatedly does not renew a secret lease.
- For service tokens, token expiration or revocation can cause leases owned by that token to be revoked under Vault's parent/lease relationship. Never assume renewing a token automatically renews every secret lease.
- Batch tokens have distinct limits: **not renewable**, and lacking full service-token revocation/lease capabilities.

A `renew` rejected by Vault for exceeding max TTL does not automatically mean the system is misconfigured. The normal recovery is performing a fresh login with still-valid credentials, aligned with authentication and workload lifecycles.

## 7. What Scope Should Share a Token?

A properly configured `VaultTemplate` is thread-safe and reusable across many operations within an application. Threads sharing one workload `SessionManager` share the session token, avoiding unnecessary concurrent logins.

**The reuse boundary must be workload identity and access rights**, not programming convenience:

- Multiple instances of the same service across pods/containers should generally log in using **each instance's own** workload identity. Never distribute a shared token through uncontrolled files, logs, distributed caches, or shared environment variables.
- Never let multiple tenants or end-users with different policies share a session manager backed by a broadly privileged token. If each user needs distinct policies, design separate delegation and session flows.
- Vault evaluates token policies per **API path**. Being able to read `secret/data/orders` does not prove permission to call `transit/encrypt/orders` or `pki/issue/orders`.
- If dedicated Vault namespaces or identity scopes apply, configure the exact namespace context and mount path before sharing a client/session.

Minimal policy example for a workload needing KV read and Transit encrypt:

```hcl
path "secret/data/orders" {
  capabilities = ["read"]
}

path "transit/encrypt/orders" {
  capabilities = ["update"]
}
```

The policy permits only those two specific operations. Paths assume KV v2 mount `secret` and Transit mount `transit`; never use a root token for testing convenience.

## 8. Diagnosing Errors: Do Not Blindly Retry Login

Suppose `VaultTemplate.read(...)` reports HTTP 403. There are at least two crucial possibilities:

- **Invalid, expired, or revoked token**: Vault may return `invalid token` alongside `permission denied`; inspect renewal/re-login capability and credential sources.
- **Valid token, yet ACL forbids the path**: Vault typically returns `permission denied`; re-logging in with the same role/policy will **not** grant extra permissions.

Other symptoms to distinguish:

| Symptom | Diagnostic direction |
| --- | --- |
| First request is slow, subsequent ones are fast | Check cold login, self-lookup, connection setup, and startup Vault calls |
| Works initially, starts returning 403 after a long uptime | Check TTL, renewability, token type, max TTL, revocation, and workload credential rotation |
| Concurrent requests trigger multiple logins | Check if `VaultTemplate`/`SessionManager` is accidentally created per request or multiple independent managers exist |
| Renewal fails, yet KV reads briefly still succeed | Observe actual token state and retry counts; failed renewal does not mean every call fails instantaneously |
| External token rotated, yet app still uses the old token | Inspect how `TokenAuthentication` was initialized and when the session/client is rebuilt |
| TLS, DNS, or timeout errors | Fix connectivity first; do not blame every network error on bad credentials |

With `LifecycleAwareSessionManager`, certain client-side renewal errors can cause the session manager to discard the current token and attempt a fresh acquisition on the next need. That behavior is no substitute for finding the real cause of a 403, because a policy-related 403 is not fixed by renewing tokens.

### Operational Signals to Track

- Login counts by auth method and workload; login success/failure rates.
- Renewal counts, renewal errors, remaining validity if safely obtainable, and re-login counts.
- HTTP 403, 5xx, and timeout rates when calling Vault, separating auth/token endpoints from KV/Transit/PKI.
- Startup/readiness duration and first-request latency after workload start.
- Alerts when renewals repeatedly fail, TTL approaches expiration without re-login capability, or the workload's JWT/SecretId source becomes invalid.

Use Spring Vault authentication events/listeners or HTTP-layer/Vault audit log metrics for measurement; **never** put tokens, JWTs, SecretIds, KV data, or `X-Vault-Token` headers into logs, traces, or metric labels.

## 9. Verifiable Hands-On Practice in a Test Environment

Prepare a dev or isolated test Vault, a policy granting read-only access to `secret/data/orders`, and a simple Spring Vault application. Never use a root token in production-style examples.

### Exercise A — Distinguishing Login from KV Access

1. Configure `TokenAuthentication` with a valid test token and initialize `VaultTemplate` once.
2. Read `secret/data/orders` twice consecutively.
3. Inspect the audit log: there are **two KV calls**, and zero AppRole/Kubernetes login requests generated by this code. A `self-lookup` may appear depending on the session manager.
4. Repeat with AppRole/Kubernetes and verify that the first token acquisition triggers an auth login request. Verify subsequent KV requests reuse the session token instead of re-logging in for every read.

**Expected outcome:** distinguish token-issuing auth requests, token-management requests, and KV requests; verify token reuse through observed server behavior rather than Java method-call counts.

### Exercise B — Token Expiration and Renewal Limits

1. Mint a test token with a short TTL and matching policy; inspect expiration and `renewable` via `vault token lookup`.
2. Have the application issue multiple requests while the token is valid; identify which session manager is active.
3. Observe renewal (if the token supports it and the manager is configured appropriately), then test revoking the token in the test environment.
4. Compare `SimpleSessionManager` and `LifecycleAwareSessionManager`, noting error timestamps, renewals, or re-logins if the auth method supports re-authentication.
5. Clean up test tokens and shut down the test workload; never invalidate live service tokens.

**Expected outcome:** explain why a fixed token paired with `SimpleSessionManager` easily goes stale, why renewal is bounded, and why a revoked token cannot be salvaged by retrying KV reads.

### Exercise C — Startup and Concurrency

1. Place a Vault read inside a time-bounded readiness check or test startup hook.
2. Run two cases: Vault available and Vault temporarily unreachable; record when the application reports ready.
3. Send many concurrent requests sharing one session manager and observe login counts; compare against intentionally creating a new session manager per request in the test environment.
4. Ensure on application shutdown that the Spring container manages the session manager lifecycle so cleanup runs as configured.

**Expected outcome:** design an appropriate fail-fast or lazy strategy matching app availability requirements and prevent login storms from mis-scoped client creation.

## 10. Self-Check Questions

1. Why does calling `VaultTemplate.read(...)` 100 times not mean Vault must issue 100 tokens?
2. What is the difference between `TokenAuthentication` and `AppRoleAuthentication` on the very first token acquisition?
3. How does `SimpleSessionManager` reuse tokens, and what capability does it lack when a token hits its TTL?
4. Why can a static token used with `LifecycleAwareSessionManager` still **potentially** be renewed, yet not be automatically revoked when the session manager shuts down?
5. If a token can read KV but fails to call Transit, should you inspect policy paths or re-login first?
6. When would you choose to probe Vault at startup versus handling auth on first access?
7. How does renewing a token differ from renewing a dynamic secret lease?
8. Why should multiple pods of the same workload manage identity/tokens independently even when they share the same policy?

## 11. Takeaways to Keep in Mind

- `ClientAuthentication` describes **how to obtain a token**; `SessionManager` describes **when to acquire, reuse, and manage its lifecycle**; `VaultTemplate` executes **business requests** under that session.
- Never assume every `login()` call issues an HTTP login: `TokenAuthentication` merely supplies a pre-existing token.
- Never treat a reused token as infinitely valid. Account for TTL, renewability, max TTL, revocation, and the workload's ability to re-authenticate.
- Scope `VaultTemplate`/`SessionManager` properly by bean and identity; grant policies only for the KV, Transit, and PKI endpoints the service truly needs.
- Measure login timing and failures using audit logs and metrics rather than guessing from constructors, and never expose token values.

### References

- [Spring Vault — Introduction to VaultTemplate and Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
