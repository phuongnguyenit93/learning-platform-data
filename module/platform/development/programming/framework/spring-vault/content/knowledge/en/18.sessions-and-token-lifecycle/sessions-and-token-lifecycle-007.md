# Re-Logging In After a Token Becomes Unusable

A Java application using Spring Vault should not treat a **Vault token** as a fixed string valid indefinitely. A token can exceed its TTL, hit its maximum lifetime limit, get revoked, or become invalid when Vault changes state. When that happens, the application must **re-login using its workload identity** to acquire a new token—but only if the underlying identity source remains valid and is accepted by Vault.

This lesson belongs to the **Sessions and Token Lifecycle** chapter of the `SPRING_VAULT` module. The focus is on how `VaultTemplate`, `ClientAuthentication`, `SessionManager`, and specifically `LifecycleAwareSessionManager` coordinate to sustain sessions when accessing KV secrets, Transit encryption, or PKI. It also distinguishes unusable-token errors from **ACL policy** errors: both can return HTTP `403`, yet their remediation is completely different.

## 1. What does it mean when a token is no longer usable?

After a workload successfully authenticates with Vault via Kubernetes, AppRole, AWS IAM, TLS certificate, or another method, Vault returns a client token. Subsequent calls pass the token in the `X-Vault-Token` header.

```mermaid
sequenceDiagram
    participant App as Spring Vault application
    participant Auth as Vault auth backend
    participant KV as Vault KV/Transit/PKI
    App->>Auth: Login with workload credentials
    Auth-->>App: Vault client token, TTL, policies
    App->>KV: Request with X-Vault-Token
    KV-->>App: Data according to policy
    Note over App,KV: Token may expire, be revoked, or fail renewal
    App->>Auth: Re-login when old session cannot continue
    Auth-->>App: New token if credentials/role remain valid
    App->>KV: Subsequent requests use the new token
```

Easily confused concepts:

| Concept | Meaning | Consequence for re-login |
| --- | --- | --- |
| **Token TTL** | Remaining validity duration of the Vault token | Once expired, the old token cannot be used; a new token is needed |
| **Renewable** | Vault permits extending the token when conditions are met | Can renew before TTL expiry without necessarily creating a new token |
| **Max TTL / terminal TTL** | Final ceiling Vault allows the token to live | Once further renewal is disallowed, must re-login if the auth method supports it |
| **Revocation** | Revoking a token or related token chain | Old token loses validity immediately, even if TTL is still positive |
| **Vault ACL policy** | Capability set permitting which paths a token may call | Token may still be valid yet receive `403 permission denied` on a path |
| **Dynamic secret lease** | TTL/lease ID of a dynamic secret, e.g., database credentials | Separate lifecycle; replacing the Vault token does not extend already issued secrets |
| **Login credential** | ServiceAccount JWT, IAM identity, AppRole secret ID, client certificate... | Re-login requires a currently valid credential with sufficient permissions |

**Renew** and **re-login** are two distinct operations. Renewal uses the current token and token renewal endpoints; re-login calls the auth backend (such as `auth/kubernetes/login`) to request a different token.

Vault also has **service tokens** and **batch tokens**. Service tokens can be renewed if eligible and managed/revoked via appropriate APIs; batch tokens do not support service-token renewal. Check the real token type instead of relying on a `renewable` field in a fixture or assuming every authentication method shares the same lifecycle.

## 2. Distinguishing `VaultToken`, `LoginToken`, and `SessionManager`

In Spring Vault:

- `ClientAuthentication` handles acquiring a token through an **authentication method**; depending on the type, the result may be a `VaultToken` or a `LoginToken`.
- `VaultToken` represents the token value without necessarily holding TTL/renewability metadata.
- `LoginToken` adds lifecycle metadata such as TTL and renewability.
- `SessionManager` supplies the current token for `VaultTemplate` requests, deciding how to hold, re-acquire, or renew tokens.

| Manager | Main behavior | When appropriate? |
| --- | --- | --- |
| `SimpleSessionManager` | Obtains a token from `ClientAuthentication`; **does not manage renewal/revocation automatically** | Simple cases or when lifecycle is orchestrated externally |
| `LifecycleAwareSessionManager` | Tracks TTL, schedules renewal if possible; re-logs in when needed; revokes eligible `LoginToken` on session shutdown | Most long-running apps needing token recovery |
| `ReactiveLifecycleAwareSessionManager` | Equivalent role for reactive APIs | Apps using `ReactiveVaultTemplate`/reactive authentication |

`LifecycleAwareSessionManager` obtains the initial token from `ClientAuthentication`, synchronizes competing threads during token acquisition, and schedules renewals if the token has suitable TTL/renewability. When renewal encounters a client error indicating the token is no longer valid, the manager **clears the stale token state** so the next session token fetch can re-login.

With `TokenAuthentication` holding a static token, calling `login()` again **merely returns the exact same configured token**. If that static token was revoked, nothing can derive a new credential automatically. Hence choosing proper workload authentication matters more than merely enabling a scheduler.

Per Spring Vault documentation, login auth methods producing a `LoginToken` let the lifecycle manager handle renewal and revocation when appropriate. Conversely, a plain `VaultToken` may be inspected via token self-lookup by default, but is not automatically revoked by the manager like a `LoginToken`.

## 3. Normal cycle: login → use → renew → re-login

Suppose a Kubernetes workload logs into Vault with a token having a 60-second TTL:

```text
t=00s   First secret needed -> POST auth/kubernetes/login -> token A (TTL 60s)
t=05s   GET secret/data/payments using token A
t=45s   Session manager schedules renewal of token A (per configuration)
t=45s   If renew succeeds -> continue using token A with extended TTL
...
t=n     If token can no longer renew, manager must re-login
t=n+    POST auth/kubernetes/login -> token B -> subsequent requests use token B
```

The `45s` mark only illustrates `refresh-before-expiry=15s`, not a hardcoded Spring Vault schedule. Actual timing depends on refresh trigger config, the TTL Vault returns, latency, and the minimum TTL threshold for considering a token usable.

### When renewal fails

```mermaid
flowchart TD
    A["Vault call needs a session token"] --> B{"Token still usable per session manager?"}
    B -- "None / past threshold" --> C["ClientAuthentication.login()"]
    B -- "Yes" --> D["Use current token"]
    C --> E{"Login succeeded?"}
    E -- "Yes" --> F["Store new token, use for request"]
    E -- "No" --> G["Return error; fix auth/network"]
    D --> H["On schedule: try renew if renewable"]
    H --> I{"Renew succeeded?"}
    I -- "Yes" --> J["Update TTL and continue session"]
    I -- "Old token invalid" --> K["Discard old token state"]
    K --> A
```

Do not interpret this diagram to mean **every** `403` from Vault re-triggers the login branch. The token manager detects failed renewal or self-lookup, whereas when a **business request** gets `403`, the application must classify the error before deciding. Re-authenticating indiscriminately can mask policy bugs or trigger a login storm.

### An important case: token revoked externally

If an administrator revokes token A while the TTL tracked in application memory has not elapsed, the next KV request can get `403` **before the scheduler attempts renewal**. Do not claim `VaultTemplate` automatically detects this and immediately retries every operation with token B. Only after the manager detects the invalidated token via renewal or a corresponding check does the next token acquisition have grounds to re-login. If immediate recovery is required, you must design higher-level recovery with concurrency control, idempotency, and retry limits.

## 4. Configuring Spring Cloud Vault for session lifecycle

Spring Cloud Vault enables session lifecycle management by default in versions exposing the properties below. Example configuration for a workload running in Kubernetes:

```yaml
spring:
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        role: payments-reader
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      session:
        lifecycle:
          enabled: true
          refresh-before-expiry: 15s
          expiry-threshold: 30s
```

Explanation:

| Property | Purpose |
| --- | --- |
| `authentication: KUBERNETES` | Uses the Kubernetes workload's JWT to log into Vault |
| `kubernetes.role` | Vault Kubernetes auth role matching the ServiceAccount/workload |
| `session.lifecycle.enabled` | Enables token management; keep `true` for long-running services |
| `refresh-before-expiry` | Window before expiration to proactively renew |
| `expiry-threshold` | Minimum TTL threshold to consider a token still usable; should be **greater than** `refresh-before-expiry` |

The documented Spring Cloud Vault defaults are `enabled=true`, `refresh-before-expiry=5s`, and `expiry-threshold=7s`. The `15s/30s` values in the example are illustrative choices giving the application extra headroom on slower networks; tune according to actual TTL and Vault latency. **No configuration guarantees a token lives past limits imposed by the Vault server.**

These properties belong to **Spring Cloud Vault**. If an application uses plain Spring Vault Core, wire an appropriate `LifecycleAwareSessionManager`; if extending `AbstractVaultConfiguration`, Spring Vault typically provides the lifecycle manager by default. Check your dependency version and active beans to avoid creating two independent session managers.

## 5. Using `VaultTemplate` without manually holding tokens

In a Spring Boot application with `VaultOperations` and authentication configured via Spring Vault/Spring Cloud Vault, business services should focus solely on secrets and business logic:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

record PaymentCredentials(String username, String password) {}

@Service
class PaymentCredentialService {

    private final VaultOperations vault;

    PaymentCredentialService(VaultOperations vault) {
        this.vault = vault;
    }

    PaymentCredentials load() {
        VaultResponseSupport<PaymentCredentials> response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("payments", PaymentCredentials.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required payment secret is absent");
        }
        PaymentCredentials credentials = response.getData();
        if (credentials.username() == null || credentials.password() == null) {
            throw new IllegalArgumentException("Payment secret is incomplete");
        }
        return credentials;
    }
}
```

The class above requires Java 17+ and Jackson support for `record`. The example only illustrates reading KV v2 and validation; authentication/session management lives in the injected `VaultOperations` configuration. When the session manager obtains a new token, subsequent requests use the current token without the service storing `X-Vault-Token` in a field or custom cache.

**Do not store tokens in static fields or attach tokens to a manually created `RestTemplate`** if your goal is Spring Vault-managed lifecycles. Passing an old token outside `SessionManager` means successful re-login still leaves those custom requests using the stale token.

## 6. When does re-login actually work?

Acquiring a new token only succeeds if the **input credentials for the auth method remain usable**:

| Auth method | Identity source for re-login | Risks to check |
| --- | --- | --- |
| Kubernetes | ServiceAccount JWT with right mount/role/audience | JWT rotated/deleted, ServiceAccount/namespace no longer matches policy or Vault auth role |
| AppRole | Valid Role ID and Secret ID | Secret ID expired or exhausted uses; must have a way to issue a new Secret ID |
| AWS IAM | AWS credentials/signature for STS `GetCallerIdentity` | Workload lost IAM role, AWS credential provider stopped refreshing, wrong ARN binding |
| AWS EC2 | Identity document/PKCS#7 and nonce if role requires it | Restart lost nonce, incorrect identity/EC2 binding |
| Azure / GCP | Managed identity/JWT or corresponding credential API | Metadata connectivity lost, mismatched role binding, expired identity token |
| TLS certificate | Client cert and private key loaded properly by TLS client | Cert expired/revoked, Vault cert role no longer trusts it, `SSLContext` not reloaded |
| Static token | Preconfigured token string | **No mechanism to mint a new token** once the source token becomes invalid |

For Kubernetes, distinguish the **Vault token** from the **ServiceAccount JWT**. Kubernetes refreshing the JWT file does not automatically mean Spring Vault re-reads the file on every login; verify how your auth client version loads the JWT and test rotation directly.

For AppRole, `secret_id_num_uses=1` means the Secret ID may log in only once. Initial login succeeding does not guarantee a subsequent login will succeed. If re-login is needed, design a secure Secret ID re-issuance workflow or choose a fitting workload identity.

## 7. Distinguishing token errors from authorization errors

HashiCorp Vault often returns HTTP `403` in multiple situations:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"errors":["invalid token","permission denied"]}
```

The response above indicates the token may be revoked, expired, or invalid. Meanwhile:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"errors":["permission denied"]}
```

Usually indicates the token lacks the proper capability on that path or action. Never rely on the **HTTP status code alone** to tell them apart. In practice, inspect the endpoint called, Vault's error payload, and the latest authentication state.

| Observation | Likely cause | Appropriate action |
| --- | --- | --- |
| Renewal returns expired/revoked token error | Old session token is unusable | Let lifecycle manager discard old token and attempt re-login when needed |
| KV v2 GET `secret/data/payments` returns `403 permission denied` | ACL policy lacks `read` permission | Check policy, KV v2 path, and mount; re-logging in will not fix policies |
| `auth/kubernetes/login` returns `403` | Workload credential/role binding rejected | Check JWT, Vault auth role, namespace/SA/audience |
| `auth/approle/login` fails | Wrong Role ID/Secret ID, expired TTL/exhausted uses | Fix credential source / issue new Secret ID per process |
| Vault returns `429` or `5xx` | Rate limiting or transient/service error | Retry with backoff, max attempts, alert if prolonged |
| Cannot connect to Vault | DNS, TLS, network, timeout | Investigate infrastructure; do not conclude token expired |
| Re-login succeeds with new token, yet KV still returns `403` | Role/policy/token type mismatch | Review policies attached to the **new token** |

Even when a business request receives `403` because a token was just revoked, do not write an interceptor performing an infinite `login → retry` loop for every `403`. That amplifies Vault load and causes serious bugs for non-idempotent operations like writing secrets, rotating Transit keys, or issuing PKI certificates.

## 8. Handling retries, concurrency, and side-effecting operations

For read-only APIs, a single retry can be safer once there is evidence the old token is invalid and the session state has been refreshed. Still, distinguish two kinds of retries:

1. **Token renewal/login retry:** primarily the responsibility of the lifecycle manager and auth subsystem.
2. **Business request retry:** responsibility of the Vault-calling layer; must enforce timeouts, max attempts, and idempotency checks.

Never allow 20 concurrent requests to simultaneously call `auth/*/login` with the same workload credentials. `LifecycleAwareSessionManager` synchronizes token acquisition requests when needed; share one properly scoped session manager to reduce login-storm risk. If building custom recovery outside Spring Vault, use a single-flight or proper synchronization lock and distinguish token errors from ACL errors.

For write operations:

- **KV v2 write:** if the client loses the response, you cannot tell whether Vault wrote it; retrying can create an extra version or overwrite unintended data. Use CAS appropriately and verify versions before/after retrying.
- **Transit encrypt:** many modes produce different ciphertexts for identical plaintext, so do not compare ciphertexts to assume a retry was identical.
- **PKI issue:** retrying when the issuance result is ambiguous can mint multiple certificates/serials. Require application-level idempotency or check existing results before re-issuing.
- **Dynamic credentials:** acquiring a new token does not renew leases of previously issued database credentials. Manage leases separately to avoid using revoked credentials.

If proactive session revocation is needed (such as app shutdown or security operations), `LifecycleAwareSessionManager` exposes a `revoke()` API in corresponding versions. **Never call `revoke` to "fix" every `403` error**: it can revoke a still-valid token and disrupt every in-flight request sharing that session.

## 9. Monitoring token lifecycle without exposing secrets

Events worth tracking include:

| Metric/log | What to record | Never record |
| --- | --- | --- |
| Login count and success rate | Auth method, outcome, environment, sanitized role | Vault token, Secret ID, JWT, IAM signed request |
| Renew count and renew errors | Counts, categorized failure reason, latency | `X-Vault-Token` header |
| Re-login after token expiry | Recovery time, attempt count, affected requests | Old/new tokens, credentials |
| Observed token TTL | Remaining TTL in buckets, alert threshold | Token value, raw auth response |
| KV/Transit/PKI errors | HTTP status, sanitized Vault path | Secret plaintext, private keys, Transit input |

Spring Vault provides `AuthenticationListener` and `AuthenticationErrorListener` to observe logins, renewals, or revocations. Attach listeners to the session manager per your version's API and emit only secret-free metrics. Error events may fire from scheduler threads; never assume every callback runs on an HTTP request thread.

Critical alerts:

- Consecutive re-login failures leaving the application unable to read secrets.
- Token TTL remaining too low relative to minimum renewal time.
- Login count spiking abruptly after rollouts or Vault instability.
- Continuous `403` on KV access **despite successful logins**, signaling wrong policies or permission changes.
- Underlying credentials (Kubernetes JWT, AppRole Secret ID, client cert) nearing expiration or failing to refresh.

Avoid placing tokens into URLs, query strings, exception messages, traces, or metric labels. Only print sanitized metadata compliant with your organization's security policy.

## 10. Testing the re-login process

Combine **unit tests** of the business layer, **HTTP contract tests** against a mock server, and **integration tests** against a test Vault. Each answers a different question.

### 10.1. Mocking the login and renewal sequence

The mock server must distinguish auth endpoints from token management endpoints and secret endpoints:

```text
POST /v1/auth/kubernetes/login   -> Vault token A, renewable=true, TTL=60s
GET  /v1/secret/data/payments   -> 200 when X-Vault-Token=token-A
POST /v1/auth/token/renew-self  -> 403 invalid token
POST /v1/auth/kubernetes/login   -> Vault token B, renewable=true, TTL=60s
GET  /v1/secret/data/payments   -> 200 when X-Vault-Token=token-B
```

Minimal mock login response (swap `token-A` for `token-B` on the second login):

```json
{
  "auth": {
    "client_token": "token-A-for-test",
    "policies": ["payments-read"],
    "lease_duration": 60,
    "renewable": true,
    "token_type": "service"
  }
}
```

Rejected renew response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"errors":["invalid token","permission denied"]}
```

These strings are **fixtures only**, not real Vault tokens. When testing `LifecycleAwareSessionManager`, you may need a controllable scheduler/clock and enough test time for renewal to execute; stubbing alone does not prove a second login occurred. Tests must assert call counts, request ordering, and the token sent on subsequent requests.

### 10.2. Recommended test case matrix

| Case | Precondition / simulation | Expected behavior |
| --- | --- | --- |
| Initial login | No session token yet | Mints token A; KV access succeeds |
| Successful renewal | Token A is renewable and permitted | Token A is extended; no unnecessary re-login |
| Max TTL hit or renew denied | Renewal cannot continue | Discards token A; next token fetch logs in for token B |
| External revocation | Token A invalidated before renewal schedule | First request may see error; do not claim instant auto-retry of all ops |
| Re-login fails | Underlying JWT/Secret ID/cert invalid | Emits error, metrics/alerts; never invents fake token |
| Missing ACL permission | Token A valid, KV returns `403 permission denied` | No infinite login; investigate wrong policy/path |
| Vault timeout | Auth backend unresponsive | Bounded timeout, backoff retry with limits |
| Concurrent requests | Many threads need a new token simultaneously | No login storm; requests after recovery use B |
| Shutdown | Service `LoginToken` still active | Manager handles revocation appropriately and shuts down scheduler |
| Dynamic secrets | Dynamic credentials issued before token B | Do not assume old leases survive revocation |

### 10.3. Example testing the business layer decoupled from raw tokens

The snippet below only proves the service processes Vault results via `VaultOperations`. This is a **unit test** and does not replace re-login tests on `SessionManager`.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

class PaymentCredentialServiceTest {
    @Test
    @SuppressWarnings("unchecked")
    void readsSecretThroughManagedVaultOperations() {
        VaultOperations vault = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        VaultResponseSupport<PaymentCredentials> response =
                mock(VaultResponseSupport.class);
        when(vault.opsForKeyValue("secret", KeyValueBackend.KV_2)).thenReturn(kv);
        when(kv.get("payments", PaymentCredentials.class)).thenReturn(response);
        when(response.getData())
                .thenReturn(new PaymentCredentials("readonly", "fake-only"));

        PaymentCredentials result = new PaymentCredentialService(vault).load();

        assertEquals("readonly", result.username());
        verify(kv).get("payments", PaymentCredentials.class);
    }
}
```

To prove re-login, write a separate test constructing a real `ClientAuthentication`/session manager with a mock server returning two distinct tokens and inspect the request header after simulating renewal failure. Never mock `getSessionToken()` to always return token B and claim you tested session refresh.

### 10.4. Testing against a real Vault in an isolated environment

1. Start a test Vault instance with a dedicated test auth method; create policy `payments-read`.
2. Log in with test workload credentials and call `VaultTemplate` to read KV v2.
3. Revoke the **test token** and verify requests with the old token are rejected.
4. Observe how the manager reacts at renewal / next token fetch and confirm a fresh login mints a different token.
5. Revoke role permissions or invalidate the underlying credential, confirming re-login fails as expected.
6. Restore the role and confirm the system acquires a valid session; clean up test tokens/secrets/mounts.

To test quickly, configure short TTLs in the Vault test role, but avoid ultra-low TTLs where scheduler jitter and CI latency consume most of the token's lifetime. For time-sensitive tests, prefer controllable clocks/schedulers or generous bounds to avoid flaky tests.

## 11. Isolation workflow when the application cannot re-login

When Vault access errors appear after an application has been running for a while:

1. **Identify the failing endpoint:** KV/Transit/PKI request, token renewal, or auth login endpoint? Record the sanitized path and error code.
2. **Check Vault health:** TLS connectivity, network, readiness, rate limiting, `5xx` errors; do not default to "token expired."
3. **Classify `403`:** invalid/revoked token or ACL `permission denied` on a valid path? Inspect the new token's policies if re-login succeeded.
4. **Verify underlying auth credentials:** are the ServiceAccount JWT, IAM identity, AppRole Secret ID, or client certificate still usable?
5. **Inspect session manager:** is lifecycle enabled, are TTL/thresholds sensible, is the scheduler running, and do all Vault calls go through the same manager?
6. **Check downstream effects:** if dynamic credentials/leases were issued, see which resources expired/revoked and re-issue per contract.
7. **Controlled recovery:** fix the exact root cause in role/credential/policy/network; allow re-login and watch success rate before increasing traffic.

Common pitfall example:

> A service read `secret/data/payments` smoothly for 30 minutes. Then requests started returning `403`. The ops team increased login frequency, yet the error persisted. Inspection revealed the new token was valid, but the policy had been modified to remove the `read` capability on that path. Re-logging in cannot repair granted permissions; restore the policy or adjust the role per governance.

## 12. Practice exercise

**Scenario:** a Spring Boot application running on Kubernetes uses Spring Cloud Vault to fetch KV v2 configuration and perform Transit encryption. The Vault Kubernetes auth role issues renewable service tokens with a 60-second TTL. After running smoothly, a token is revoked while the application is still active.

1. Sketch the flow for initial login, successful renewal, failed renewal, and re-login; mark clearly where token B is minted.
2. Configure `spring.cloud.vault.session.lifecycle` with `refresh-before-expiry=15s` and `expiry-threshold=30s`; explain why these two thresholds are ordered that way.
3. Build a fake HTTP server handling `auth/kubernetes/login`, `auth/token/renew-self`, and KV v2; verify requests after session replacement use token B.
4. Create three `403` scenarios: revoked token, auth login rejected by Vault, and KV path missing `read` capability. Write distinct expectations for each.
5. Revoke the test token in a test Vault instance; observe behavior after the manager detects the invalid token. Explain why an error on a business request may appear before re-login occurs.
6. Set `secret_id_num_uses=1` on a separate test AppRole and explain why an AppRole workflow may fail to re-login unless a fresh Secret ID is issued.
7. Record metrics for login, renew, re-login, and error counts, ensuring no JWT, Vault token, password, Transit plaintext, or private key is ever printed.

**Completion criteria:** can distinguish renewal from re-login, recognize expired/revoked tokens vs. ACL errors, configure the lifecycle manager properly, prove requests use the new token after recovery, and explain the limits of each workload authentication method.

## References

- Spring Vault — [Authentication Methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- Spring Vault — [`LifecycleAwareSessionManager` JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html).
- Spring Vault — [`VaultTemplate` Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html).
- Spring Cloud Vault — [Session Token Lifecycle Management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html).
- Spring Cloud Vault — [Application Properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html).
- HashiCorp Vault — [Tokens: TTL, service/batch token, invalid token and permission denied](https://developer.hashicorp.com/vault/docs/concepts/tokens).
- HashiCorp Vault — [Token Auth Method HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/token).
