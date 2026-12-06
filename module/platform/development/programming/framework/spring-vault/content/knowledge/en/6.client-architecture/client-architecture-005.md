# SessionManager and Authentication Session Reuse

In Spring Vault, a Java application may call HashiCorp Vault hundreds of times per minute to read KV secrets, invoke Transit encryption, issue PKI certificates, or acquire dynamic credentials. If every call logged in again using a Kubernetes JWT or AppRole, the application would incur extra network round trips, generate unnecessary tokens, and place heavy load on Vault's auth backend. **`SessionManager` solves this problem by supplying and reusing a Vault token across requests within a client session.**

This lesson belongs to the **Client Architecture** chapter of the **SPRING_VAULT** module. The focus is on **authentication session lifecycle**: when a token is obtained, how it is reused, when it must be renewed or re-acquired via login, what happens at shutdown, and why a token session differs from a secret lease. Understanding this contract helps you build safer applications when working with `VaultTemplate`, distinct workload identities, least-privilege policies, and observability/integration testing.

After this lesson, you can:

- Distinguish `ClientAuthentication`, `VaultToken`, `SessionManager`, and `VaultTemplate`.
- Explain why multiple requests can reuse **the same session token** without logging in each time.
- Compare `SimpleSessionManager` with `LifecycleAwareSessionManager`, including conditional renewal and revocation.
- Structure client scope, concurrency, and lifecycle in a Spring application.
- Design responses for expired tokens, revoked tokens, policy failures, timeouts, or invalidated workload credentials.
- Write unit tests for session reuse and integration tests for token lifecycles.

## 1. Position of SessionManager in the client architecture

`SessionManager` is an interface in the `org.springframework.vault.authentication` package. Its core contract is minimal:

```java
public interface SessionManager {
    VaultToken getSessionToken();
}
```

`getSessionToken()` returns the token used to authenticate Vault requests. This interface **does not require** every implementation to refresh or renew tokens; those behaviors are determined by the concrete `SessionManager` implementation.

Relationships among components:

```mermaid
flowchart TD
    APP["Java service / repository"] --> OPS["VaultOperations"]
    OPS -. "implements" .-> TEMPLATE["VaultTemplate"]
    TEMPLATE --> SESSION["SessionManager"]
    SESSION --> AUTH["ClientAuthentication"]
    AUTH -->|"login / obtain token"| VAULT_AUTH["Vault auth method"]
    VAULT_AUTH -->|"VaultToken"| SESSION
    SESSION -->|"reused token"| TEMPLATE
    TEMPLATE -->|"HTTPS + X-Vault-Token"| VAULT_API["Vault API: KV / Transit / PKI"]
    VAULT_API --> POLICY["Vault checks policy"]
```

| Component | Question it answers | Primary responsibility |
|---|---|---|
| `ClientAuthentication` | “How does the workload prove its identity?” | Executes `login()` to obtain a token, or returns a pre-issued token |
| `VaultToken` / `LoginToken` | “Which token is used for the request?” | Represents the token value; `LoginToken` adds TTL/renewability metadata from login |
| `SessionManager` | “Which token should the current request use, and can it be reused?” | Supplies session tokens; concrete implementations may coordinate renewal and revocation |
| `VaultTemplate` | “Which operation is sent to Vault?” | Executes synchronous requests and attaches the token when required |
| Vault server | “Is the token valid and authorized for this API path?” | Validates tokens, enforces policies, and runs engines |

A KV v2 read request might flow as follows:

```mermaid
sequenceDiagram
    autonumber
    participant App as Java service
    participant T as VaultTemplate
    participant S as SessionManager
    participant A as ClientAuthentication
    participant V as HashiCorp Vault
    App->>T: get("payments/db")
    T->>S: getSessionToken()
    alt No usable session/token yet
        S->>A: login()
        A->>V: Workload proof / auth request
        V-->>A: VaultToken
        A-->>S: VaultToken
    else Session token already present
        Note over S: Reuse managed token
    end
    S-->>T: VaultToken
    T->>V: GET /v1/secret/data/payments/db + token
    V-->>T: HTTP response or error
    T-->>App: VaultResponse / null / exception
```

Crucially, **the application call remains synchronous**. When login or an HTTP request is needed, the thread calling `VaultTemplate` waits for the result. Background token renewal, if supported by the implementation, is an auxiliary session lifecycle mechanism; it does not turn `VaultOperations` methods into a reactive API.

## 2. Why not log in on every request?

Suppose the `payments-api` service calls Vault to read configuration every time it initializes a database connection. If every access invoked `auth/kubernetes/login`, auth requests would scale directly with Vault usage:

```text
Without reuse:
  Request 1 → Login A → Token A → Read KV
  Request 2 → Login B → Token B → Read KV
  Request 3 → Login C → Token C → Read KV

With reuse:
  Request 1 → Login A → Token A → Read KV
  Request 2 ──────────→ Token A → Read KV
  Request 3 ──────────→ Token A → Read KV
                       (until session needs replacement)
```

Reusing an active token helps:

1. **Reduce logins:** eliminates an auth backend round trip across many requests.
2. **Reduce issued tokens:** avoids minting numerous short-lived tokens just to read the same secret.
3. **Reduce contention when multiple threads need a token:** the session manager can coordinate initial acquisition and prevent redundant logins.
4. **Centralize auth lifecycle:** consumers of KV, Transit, and PKI do not track token TTLs individually.

However, reusing a token does **not** mean **caching secret data**. Each `kv.get(...)` call may still make an HTTP request to Vault; the token is merely the credential attached to the request. Retaining a token also does not guarantee it stays valid forever: Vault can revoke tokens or policies may change while the application is running.

## 3. SimpleSessionManager: one token for a simple session

Spring Vault provides `SimpleSessionManager`, which takes a `ClientAuthentication` in its constructor, **logs in synchronously, and retains the acquired token for reuse** over the manager's lifetime. Concurrent calls during initialization are synchronized so each thread does not trigger a separate login.

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

ClientAuthentication auth =
    new TokenAuthentication(System.getenv("VAULT_TOKEN"));

SessionManager sessions = new SimpleSessionManager(auth);

VaultToken first  = sessions.getSessionToken();
VaultToken second = sessions.getSessionToken();

// Both calls reuse the token held by the manager.
// Never print tokens to the console or logs.
```

In this example, `TokenAuthentication` uses an existing token from the test environment. With authentication methods such as Kubernetes or AppRole, `ClientAuthentication.login()` performs an HTTP login and receives a newly issued token from Vault.

### 3.1. Limitations to keep in mind

`SimpleSessionManager` **does not perform refresh/renewal or revocation** on the acquired token. This has several consequences:

- If using a static token created and renewed by an external system, lifecycle management stays outside; if the external value is rotated while the manager still holds the old token, it must be handled at the client/session management level.
- If `ClientAuthentication` produces a short-TTL token, the simple manager does not replace the token before expiration. The application may keep sending an expired token.
- If Vault revokes the token due to a risk event, the manager will not automatically swap the old token for a new one.
- On application shutdown, `SimpleSessionManager` does not revoke the token simply because the object is destroyed.

Therefore, it fits labs, short-lived processes, or deployments where an external mechanism manages token lifecycle. For long-running workloads with TTL-bound auth tokens, consider a lifecycle-aware mechanism.

## 4. LifecycleAwareSessionManager: tracking TTL, renewing, and closing sessions

`LifecycleAwareSessionManager` extends reuse: besides holding the token, it **tracks token expiration, schedules renewals when permitted, and manages session termination**. Exact behavior also depends on token type, policies, Vault auth method, and Spring Vault configuration.

Per Spring Vault documentation, this manager:

- Coordinates concurrent threads requesting a token to avoid duplicate initial logins.
- Schedules **renewals** using a scheduler when the token carries lifecycle metadata and meets renewal conditions.
- When a token reaches its TTL limit or cannot be renewed, can acquire a new token by re-logging in if workload credentials remain valid.
- Supports **revoking login-originated tokens** when the manager is destroyed, in cases allowed by the token and auth method; do not assume every `VaultToken` is revoked on shutdown.
- Can emit authentication and error events for application observability.

```mermaid
stateDiagram-v2
    [*] --> NoSession
    NoSession --> LoggingIn: getSessionToken()
    LoggingIn --> HasToken: login succeeds
    LoggingIn --> AuthError: login fails
    HasToken --> HasToken: multiple requests reuse
    HasToken --> NeedsRenewal: approaching TTL
    NeedsRenewal --> HasToken: renew succeeds
    NeedsRenewal --> LoggingIn: renewal exhausted / need new token
    NeedsRenewal --> AuthError: renew and re-login fail
    HasToken --> Terminated: app shutdown / conditional revoke
    Terminated --> [*]
    AuthError --> LoggingIn: bounded retry after remediation
```

This is a **conceptual diagram** of the session lifecycle, not a promise that every failure maps cleanly to a single state transition. Scheduler timing, refresh/re-login behavior, and network-error handling must be verified against the Spring Vault version in use.

### 4.1. How VaultToken and LoginToken differ in lifecycle metadata

`VaultToken` is the general token representation. `LoginToken` represents a token obtained from a login call and can carry metadata used to determine TTL and renewability.

| Token source | Typical result | Lifecycle implication |
|---|---|---|
| `TokenAuthentication` with pre-issued token | `VaultToken` | May not carry built-in TTL/renewability metadata in the object |
| Kubernetes/AppRole authentication login response | Usually `LoginToken` | Can carry metadata to schedule renew/re-login |
| Token issued per Vault policy | TTL, renewable, max TTL governed by Vault | Vault ultimately decides whether the token remains valid and renewable |

`LifecycleAwareSessionManager` includes a **self-lookup** mechanism for plain `VaultToken` instances to discover TTL and renewability metadata when enabled. Still, lookup permissions, auth method constraints, and specific configuration must be considered. A manager named “lifecycle-aware” cannot renew a revoked token or override Vault's TTL rules.

**Do not equate “renew” with “re-login”:**

- **Renew:** asks Vault to extend the current token's TTL if allowed, typically keeping the same token value for authenticating requests.
- **Re-login:** submits fresh or still-valid authentication proof so Vault issues a different session token. The previous token may have expired or become unusable.
- **Revoke:** invalidates a token prior to natural expiration, if permitted by caller and Vault policy. Revocation can affect resources tied to the token, so consider shutdown and rotation impacts.

### 4.2. Configuration in a Spring application

When using default configuration based on `AbstractVaultConfiguration`, Spring Vault provides a lifecycle-aware `SessionManager`. Session-managing beans participate in the Spring container lifecycle, enabling cleanup when the context closes.

Example **minimal lab configuration** using a token from an environment variable:

```java
import java.util.Objects;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultLabConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        VaultEndpoint endpoint =
            VaultEndpoint.create("127.0.0.1", 8200);
        endpoint.setScheme("http");
        return endpoint;
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "VAULT_TOKEN is required"
        );
        return new TokenAuthentication(token);
    }
}
```

Here `AbstractVaultConfiguration` wires the `VaultTemplate` bean together with Spring Vault's default `SessionManager`. The example uses dev Vault over HTTP on loopback; production requires HTTPS, server certificate verification, protected bootstrap credentials, and workload-appropriate auth methods (Kubernetes, AppRole, IAM, etc.). **A static token does not automatically become capable of re-login** merely by being passed to a lifecycle-aware manager.

With **Spring Cloud Vault**, prefer auto-configuration and the authentication/URI properties already used by the project. Avoid creating an extra `VaultTemplate` with a separate session manager unintentionally, as this can create multiple auth sessions and independent tokens.

### 4.3. Can one SessionManager be shared across multiple VaultTemplates?

You can reuse the same session manager when designed for the same **workload identity, trust boundary, and Vault cluster**. Spring Vault offers constructors or configuration hooks accepting a `SessionManager` for a template. In Spring Vault 3.x, an explicit wiring looks like:

```java
import java.util.Objects;

import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

VaultEndpoint endpoint = VaultEndpoint.create("127.0.0.1", 8200);
endpoint.setScheme("http"); // Dev Vault only

ClientAuthentication authentication =
    new TokenAuthentication(Objects.requireNonNull(System.getenv("VAULT_TOKEN")));
SessionManager sessions = new SimpleSessionManager(authentication);

SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000);
factory.setReadTimeout(5_000);

ClientHttpRequestFactory requestFactory = factory;
VaultTemplate vault = new VaultTemplate(endpoint, requestFactory, sessions);
```

This example uses `SimpleSessionManager` to illustrate **injecting a session manager into a template** and configuring basic timeouts. In production, select a session manager with an appropriate lifecycle policy, and configure the HTTP client, TLS trust, connection pooling, and timeouts for real-world traffic. Constructors and HTTP client APIs can change across Spring Vault major versions, so align with your project's dependency version.

## 5. Concurrency and scope: one token reused across multiple threads

Spring services are typically singletons invoked concurrently by many request threads. `VaultTemplate` is designed for reuse once configured; `SimpleSessionManager` synchronizes initial login, while `LifecycleAwareSessionManager` coordinates concurrent token acquisition.

This addresses **login thundering herds within a single instance**, but three scopes must be distinguished:

| Scope | Reuse behavior | What must NOT be assumed |
|---|---|---|
| Multiple requests in one instance sharing a manager | Requests can share the session token | Requests skip network waits; Vault calls remain blocking |
| Multiple `VaultTemplate` instances sharing a manager | Can share the token if sharing identity config | Templates targeting different namespaces/clusters/policies should share tokens |
| Multiple pods/containers of the same service | Each instance typically holds its own session/token | Tokens automatically synchronize and renew centrally across pods |

Typical architecture:

```text
payments-api pod A
  ├── PaymentSecretsRepository ──┐
  ├── PaymentFieldCipher ────────┤
  └── CertificateClient ────────┤
                                ▼
                         VaultOperations
                                │
                         VaultTemplate
                                │
                   SessionManager [token A]

payments-api pod B
  └── VaultTemplate ── SessionManager [token B]
```

If every request constructs `new VaultTemplate(...)` with `new SimpleSessionManager(...)`, the application defeats session reuse. Manage clients and sessions as appropriately scoped beans, creating multiple clients only when separating **identities, Vault environments, namespaces, or policies**.

Never use a singleton session manager to share a token across workloads that ought to hold different permissions. For example, a service allowed only `transit/encrypt` should not share a token with a service allowed `transit/decrypt`.

## 6. Renewal, TTL limits, and workload proof

Token renewal schedules cannot be separated from Vault policies:

- **Current TTL:** remaining validity window of the token, adjustable upon renewal.
- **Renewability:** whether the token is permitted to renew.
- **Lifecycle limits:** tokens may be subject to max TTLs, periodic token rules, or auth-method constraints.
- **Revocation:** Vault can revoke a token early, invalidating it immediately even if the client still holds the same string.

Suppose a token is issued at 08:00 with a 20-minute TTL and is renewable. A lifecycle-aware manager may schedule renewal before 08:20 if Vault permits it. When a token hits its ceiling and can no longer renew, the manager may need to re-login. **These timestamps are illustrative examples, not Spring Vault defaults.**

### 6.1. Kubernetes

In Kubernetes auth, the login proof is the service account JWT supplied to the workload. When re-login is needed, the JWT must still be valid and match the role/bound service account/namespace; an expired JWT or mismatched Vault config causes re-login to fail.

Flow to keep in mind:

```text
Kubernetes projected JWT
   ↓ used for login / re-login
ClientAuthentication
   ↓ yields VaultToken
SessionManager
   ↓ reuses / renews as capable
VaultTemplate
   ↓ X-Vault-Token
KV / Transit / PKI requests
```

The Kubernetes JWT and the Vault token are **two different credentials** with separate TTLs and revocation rules. Log neither of them, and never place the JWT directly into the `X-Vault-Token` header on KV requests.

### 6.2. AppRole

In AppRole auth, `role_id` and `secret_id` are used at login. A secret ID may limit its use count or TTL. When the Vault token expires, a manager supporting re-login still requires **fresh or still-valid AppRole credentials**.

For example, if `secret_id` is single-use, the manager succeeds on initial login, yet without a process to supply a new secret ID, a subsequent re-login will be rejected. Successfully renewing a token for some period **does not solve** bootstrap credential exhaustion when a new token must be minted.

### 6.3. TokenAuthentication

`TokenAuthentication` returns the pre-supplied token; it carries no alternate identity proof for Vault to issue a new token. If the token is renewable and the manager is configured accordingly, self-lookup/renewal may still work. However, a revoked or expired token cannot be “fixed” by calling `TokenAuthentication.login()` again with the same old string.

## 7. Separating auth sessions from secret leases

One of the most dangerous mistakes is treating **Vault token TTL** as equivalent to **dynamic credential TTL**.

Suppose a workload holds:

| Resource | Source | Illustrative TTL | Who manages the lifecycle? |
|---|---|---|---|
| Vault token | Kubernetes auth | 30 minutes | `SessionManager` together with Vault auth |
| Database credentials | `database/creds/reporting` | 10 minutes | Secret lease/rotation mechanism and consumer |
| PKI certificate | PKI engine | 1 hour | Certificate consumer must manage expiry/re-issuance |
| KV v2 secret | KV secrets engine | Not coupled to token TTL | Update workflow, versioning, and KV read policy |

Renewing the Vault token **does not automatically renew** database credential leases. Likewise, renewing a database lease does not extend the token; an issued certificate has its own validity period. Spring Vault provides `SecretLeaseContainer` to register and track supported secrets/leases; connect credential update callbacks to the components actually using them.

```mermaid
flowchart LR
    AUTH["ClientAuthentication"] --> SESSION["SessionManager"]
    SESSION --> TOKEN["Vault token TTL"]
    TOKEN --> REQUEST["Read database/creds/reporting"]
    REQUEST --> LEASE["Dynamic secret lease TTL"]
    REQUEST --> CREDS["Username/password"]
    LEASE --> ROTATE["Lease tracking / renew / rotate"]
    ROTATE --> CONSUMER["Database connection pool"]
    CREDS --> CONSUMER
```

Especially with connection pools, receiving a new set of credentials does not automatically update connections already opened with old credentials. The application must have a plan to transition pools or sessions accordingly.

## 8. Common pitfalls when reusing sessions

| Symptom | Likely failing step | Possible cause | Resolution |
|---|---|---|---|
| Initial login succeeds, later all requests fail | Session/token | `SimpleSessionManager` keeps serving an expired/revoked token | Check TTL, lifecycle manager, and re-login capability |
| Many new tokens minted despite low traffic | Client initialization | Creating `VaultTemplate`/manager per request or excessive instances | Use properly scoped beans; check scope and instance count |
| Login spike on service startup | Session acquisition | Not sharing a manager, or all instances logging in simultaneously | Scope manager properly; apply retry/backoff and size Vault capacity |
| Renewal fails | Token lifecycle | Non-renewable token, max TTL hit, missing permissions, or Vault error | Inspect metadata/lease, classify error, re-login if possible |
| AppRole re-login fails after a few hours | Bootstrap credential | Secret ID TTL expired or use count exhausted | Implement secure retrieval of fresh bootstrap credentials |
| Kubernetes re-login denied | Workload identity | Stale JWT, mismatched bound role/service account/namespace | Verify active JWT source and auth mount/role |
| Login succeeds, `get(...)` returns `403` | Secrets engine request | Missing policy on path, or wrong namespace/mount | Inspect policy; never swap in a root token |
| KV `get(...)` returns `null` | Secret data | Secret missing per KV contract | Distinguish from token/network failures |
| Vault timeout or TLS failure | Network/client | Wrong endpoint, broken trust store, Vault unavailable | Bounded timeouts; diagnose TLS and networking |

### 8.1. Do not swallow auth errors as “secret not found”

Never write:

```java
try {
    return kv.get("payments/db");
} catch (Exception ignored) {
    return null; // Wrong: hides 403, timeout, TLS errors...
}
```

Instead, distinguish:

1. **Missing secret**: high-level KV API returns no data per contract, e.g., `null`.
2. **Authentication/authorization error**: login or token rejected; preserve the error and inspect policy/identity.
3. **Transient failure**: Vault overloaded, network blip, or failover; apply bounded retries, timeouts, and backoff.
4. **Invalid configuration**: wrong mount, endpoint, TLS CA, or namespace; retrying blindly will not fix it.

A KV read may retry briefly on transient network errors; token creation, PKI certificate issuance, dynamic credential generation, or other operations with side effects require careful evaluation before replaying after a timeout. **A timeout does not prove the prior request was not processed by Vault.**

### 8.2. Log only safe metadata

Useful signals to observe:

- Login count vs. Vault request count: a rising login-to-request ratio may indicate lost session reuse.
- Renewal successes/failures, remaining time until token expiry (when metadata exists), re-login and revocation events.
- `getSessionToken()` latency, KV/Transit/PKI latency, HTTP status codes, and retry counts.
- Counts of instances/clients/session managers, thread queues, and connection limits when Vault is unavailable.

Never log **`VaultToken.getToken()`**, `X-Vault-Token`, Kubernetes JWTs, AppRole secret IDs, full login responses, KV secrets, Transit plaintext, or PKI private keys. When using `AuthenticationListener`/`AuthenticationErrorListener` events, record only non-sensitive metadata and scrub fields that may carry credentials.

## 9. Unit testing token reuse

Because `SessionManager` has a small contract, unit tests should verify **observable behavior** rather than merely confirming a constructor runs. This JUnit 5 example shows `SimpleSessionManager` calling `ClientAuthentication.login()` once across sequential requests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.support.VaultToken;

class SessionReuseTest {

    @Test
    void reusesTokenWithoutLoggingInAgain() {
        AtomicInteger loginCalls = new AtomicInteger();
        ClientAuthentication authentication = () -> {
            loginCalls.incrementAndGet();
            return VaultToken.of("fake-token-for-unit-test");
        };

        SessionManager manager = new SimpleSessionManager(authentication);

        VaultToken first = manager.getSessionToken();
        VaultToken second = manager.getSessionToken();

        assertSame(first, second);
        assertEquals(1, loginCalls.get());
    }
}
```

This test makes **no HTTP requests** and uses a dummy token. It proves token reuse inside the manager, **not** that Vault accepts the token or allows renewal. You can expand it into a multithreaded concurrency test verifying `loginCalls` remains one during initialization.

For `LifecycleAwareSessionManager`, test scheduling, renewable vs. non-renewable tokens, self-lookup, and shutdown using controlled mock schedulers/HTTP layers. Avoid arbitrary sleeps waiting for token expiry in unit tests; swap the clock/scheduler or run a dedicated integration test with short TTLs.

## 10. Integration testing and operational scenarios

Set up an isolated dev/test Vault instance with the auth method enabled and a KV v2 mount holding dummy data. Then build scenarios for:

1. **Session reuse:** read `payments/db` repeatedly through the same `VaultTemplate` bean; inspect login counts via audit logs/test metrics to confirm no per-read logins occur.
2. **Renewable token:** use an auth role issuing short-lived renewable tokens; keep the app running past the initial TTL and verify requests remain valid while lifecycle renewal runs.
3. **Non-renewable or max-TTL token:** verify that when re-login is required, bootstrap credentials are valid to acquire a new token; observe clear errors when they are not.
4. **Token revocation:** revoke a test token and verify the app handles rejected requests without falling back to a privileged token.
5. **Exhausted AppRole secret ID:** after initial login, force a re-login and verify the mechanism for supplying fresh bootstrap credentials.
6. **Missing KV permissions:** login succeeds, yet `secret/data/payments/db` returns `403`; the system accurately classifies the policy error.
7. **Network failures:** stop Vault or simulate `5xx`/timeouts; measure retry counts, latency, thread queuing, and logs.
8. **Independent leases:** read dynamic credentials with a shorter TTL than the token; confirm separate lease tracking and consumer credential rotation.
9. **Shutdown:** stop the lifecycle-managed Spring context and observe cleanup/revocation behavior for eligible tokens; check Vault audit logs rather than inferring from class names.

Note: some token types are not eligible for revocation on shutdown per implementation policy—for instance, pre-existing tokens not created via manager login. Never assert that **every token** is revoked when the application stops.

## 11. Practice exercise: designing SessionManager for payments-api

**Scenario:** `payments-api` runs three Kubernetes pods. Each pod reads a KV v2 secret at `secret/data/payments/db` at startup and calls Transit `transit/encrypt/payments` during transaction processing. The application must run continuously; tokens have TTLs and permissions restricted by workload identity.

**Task:** choose how to configure the session, ensure no per-transaction logins occur, and handle cases where Vault cannot renew a token.

### Implementation requirements

1. Configure one Spring-managed `VaultTemplate`/`VaultOperations` bean per pod. Use Kubernetes authentication tied to the workload's service account and role.
2. Choose a `SessionManager` with appropriate token lifecycle handling, or configure Spring Cloud Vault/`AbstractVaultConfiguration` to use the framework-provided mechanism. Never instantiate managers inside individual repositories.
3. Restrict the policy to `read` on `secret/data/payments/db` and `update` on `transit/encrypt/payments`. Do not grant decrypt rights if unnecessary.
4. Record login/renew/re-login counts and per-operation errors using safe metrics. Never log tokens, JWTs, or secrets.
5. Set HTTP client timeouts and configure backoff when the auth backend or Vault is temporarily unavailable.
6. Use a test Vault with short token TTLs to prove requests continue succeeding past the initial TTL via renew/re-login, and verify behavior when bootstrap credentials become invalid.

### Self-check questions

1. Why does `SimpleSessionManager` cut down logins yet still risk failures after the token expires?
2. Does `LifecycleAwareSessionManager` guarantee renewing every token, including revoked ones? Why or why not?
3. Why do three `payments-api` pods typically have three separate token lifecycles even when sharing one Kubernetes role?
4. Does extending a Vault token by 30 minutes automatically extend a database credential lease by 30 minutes?
5. When login succeeds but `opsForKeyValue("secret", KV_2).get("payments/db")` returns `403`, should you inspect the session or the policy/path first?
6. When a service shuts down, why can you not assume every `VaultToken` will be revoked?

**Key takeaway:** `ClientAuthentication` provides how to obtain a token, `SessionManager` controls which token is used and reused across a **client session**, and `VaultTemplate` attaches that token to synchronous Vault calls. `SimpleSessionManager` favors simple reuse; `LifecycleAwareSessionManager` adds TTL/renewal management and conditional cleanup. Choose based on workload lifecycle, without neglecting policies or per-engine secret lease TTLs.

## References

- [Spring Vault — Introduction to VaultTemplate, Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html).
- [Spring Vault — Authentication Methods, Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- [Spring Vault API — SessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SessionManager.html).
- [Spring Vault API — SimpleSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SimpleSessionManager.html).
- [Spring Vault API — LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html).
