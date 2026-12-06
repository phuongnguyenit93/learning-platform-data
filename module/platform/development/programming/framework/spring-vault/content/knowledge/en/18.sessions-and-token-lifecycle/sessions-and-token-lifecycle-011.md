# Distinguishing Client-Initiated Tokens from Externally Managed Tokens

## 1. Problem statement and learning objectives

In **Spring Vault**, a Java application uses a **Vault token** to send authenticated requests to **HashiCorp Vault** via `VaultTemplate` / `VaultOperations`. However, **having a token to use** and **being responsible for managing that token's lifecycle** are two separate concerns.

Two common models:

- **Client-initiated login:** Java invokes AppRole, Kubernetes, AWS IAM, JWT, certificate auth, etc. Vault verifies the identity and **issues a new token**. Spring Vault can manage renewal, re-login, and token revocation when the session closes.
- **Externally managed token:** Vault Agent, a service broker, a deployment tool, or an administrator supplies an **existing Vault token** to Java, or a local Vault Agent proxy attaches the token to requests automatically. Responsibility for rotation, renewal, and revocation may belong to the external component.

In this title, "client-created token" means **a token issued by Vault after the client initiates login**. **Java itself never generates a random string into a valid Vault token**: only the Vault server authenticates credentials, issues tokens, and assigns policies and TTLs.

This lesson belongs to the **Sessions and Token Lifecycle** chapter of the **SPRING_VAULT** module. You will learn how to distinguish **`VaultToken` / `LoginToken`**, **`SimpleSessionManager` / `LifecycleAwareSessionManager`**, and choose the right model when reading KV secrets, using Transit encryption, PKI, or dynamic-lease secrets.

**Expected outcomes:** identify who issues, renews, rotates, and revokes tokens; configure both models in Spring Vault; understand behavior when TTL expires or Java restarts; and design observability and integration tests.

## 2. Comparing the two models by responsibility

| Question | Client-initiated login | Externally managed token |
| --- | --- | --- |
| Who **issues** the token? | Vault when the client calls auth login | Vault issued it earlier upon request from broker/agent/operator |
| What does Java receive? | Token from Vault's login response | Injected token string, or no visible token when using Agent proxy |
| Typical `ClientAuthentication` | `AppRoleAuthentication`, `KubernetesAuthentication`, `AwsIamAuthentication`... | `TokenAuthentication` for static tokens |
| Java token type typically received | `LoginToken` with TTL/renewability | `VaultToken` wrapping the token string, without TTL |
| Who renews? | `LifecycleAwareSessionManager` when eligible | Broker/agent; **or** Spring Vault if explicitly enabled and delegated |
| When token TTL expires | Re-login via auth method if valid credentials remain | Receive a new token from external source; a static token in Java does not change on its own |
| Shutdown | Lifecycle manager may revoke usable service `LoginToken` | Pre-supplied `VaultToken` is not automatically revoked when manager closes |
| Management risk | Loss of re-login ability; expired role/credentials | Both sides renewing/revoking; Java holding stale token after rotation |
| Common pattern | Services authenticating by workload identity | Broker-supplied tokens; Vault Agent auto-auth |

There is no rule saying "Spring Vault **never renews** an external token." If Java uses `LifecycleAwareSessionManager`, an external token can be self-looked-up and renewed. **Token provisioning source** and **lifecycle owner** are two independent axes to decide separately.

### Flow diagram

```mermaid
flowchart TB
    subgraph A["Client-initiated login"]
      A1["Java ClientAuthentication"] -->|"AppRole / IAM / JWT..."| A2["Vault auth login"]
      A2 -->|"LoginToken + TTL"| A3["LifecycleAwareSessionManager"]
      A3 -->|"Token for requests"| A4["VaultTemplate"]
      A3 -->|"Renew / re-login when needed"| A2
    end
    subgraph B["External token: Java receives directly"]
      B1["Broker / operator"] -->|"Pre-issued Vault token"| B2["TokenAuthentication"]
      B2 --> B3["SessionManager"]
      B3 --> B4["VaultTemplate"]
      B1 -->|"Renew / rotate / revoke"| B5["Vault Server"]
    end
    subgraph C["Vault Agent proxy"]
      C1["Java calls local proxy without token header"] --> C2["Vault Agent"]
      C2 -->|"Agent auto-auth and forward"| C3["Vault Server"]
    end
```

## 3. `VaultToken`, `LoginToken`, and service/batch tokens

### 3.1. Spring Vault's `VaultToken`

`org.springframework.vault.support.VaultToken` wraps **the token string value**. It does not carry TTL, `renewable`, accessor, or expiration timestamp. `TokenAuthentication` is designed to supply a **pre-existing** token, so its `login()` returns a `VaultToken` without **logging in to issue a new token**.

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

ClientAuthentication authentication =
    new TokenAuthentication(System.getenv("EXTERNAL_VAULT_TOKEN"));

VaultToken supplied = authentication.login();
// Object holds the externally issued token; never log supplied.getToken().
```

In real code, validate that the environment variable is non-blank before constructing `TokenAuthentication`. `login()` on the `ClientAuthentication` interface may either **perform a real login** or **return a cached/configured token**, depending on implementation; the method name does not prove a token-creation call occurred.

### 3.2. Spring Vault's `LoginToken`

`org.springframework.vault.support.LoginToken` carries metadata about a token received from login, including TTL and renewable state. Auth methods that log into Vault typically populate this from the response's `auth` object.

Redacted example response:

```json
{
  "auth": {
    "client_token": "<REDACTED>",
    "accessor": "<REDACTED>",
    "policies": ["default", "app-read"],
    "lease_duration": 1800,
    "renewable": true
  }
}
```

`lease_duration=1800` corresponds to roughly 30 minutes of initial TTL, **not a guarantee of infinite renewal**. The token remains subject to TTL/max TTL limits, `explicit_max_ttl` if present, Vault policies, and auth method status.

### 3.3. Do not conflate Java types with Vault server token types

| Concept | Layer | Meaning |
| --- | --- | --- |
| `VaultToken` | Java type | Token string for authenticating requests, without TTL/renewability. |
| `LoginToken` | Java type | Token with lifecycle metadata from login. |
| **Service token** | Vault server | Renewable and revocable when eligible; has an accessor and supports child tokens. |
| **Batch token** | Vault server | Lightweight token, fixed TTL, **no manual renewal or revocation** like service tokens. |

**`LoginToken` does not mean "service token."** If the server issues a batch token, Spring Vault knowing its TTL does not make the batch token renewable. Conversely, an externally supplied `VaultToken` can still be a **renewable service token**.

## 4. SessionManager and lifecycle responsibilities

`VaultTemplate` asks a `SessionManager` for a token via `getSessionToken()`. It reuses tokens across requests, avoiding a separate login for every KV read.

### 4.1. `SimpleSessionManager`

`SimpleSessionManager` calls `ClientAuthentication.login()` once on demand, **caches the token**, and reuses it. It:

- Does not schedule `renew-self`.
- Does not auto-revoke tokens on stop.
- Does not automatically detect that a static token was replaced externally.
- Does not guarantee recovery if the token is revoked or expires while Java keeps running.

Appropriate when lifecycle management belongs to a broker, **provided** there is a restart/reload plan or session swap when the external token changes; also useful for finite tasks whose token outlives the job.

### 4.2. `LifecycleAwareSessionManager`

This is the **default session manager of `AbstractVaultConfiguration`**:

- Obtains tokens via `ClientAuthentication` and manages the session thread-safely.
- Schedules **renewal** before expiration if the token is eligible and TTL metadata is available.
- Can **re-login** to obtain a different token when the old one can no longer be sustained.
- **Auto-revokes the managed `LoginToken` on session close**, provided it is a service token and the revoke request succeeds.
- For pre-supplied `VaultToken`s, can call `auth/token/lookup-self` to learn TTL/renewability (self-lookup is enabled by default) and **can renew**; **does not auto-revoke this token on shutdown**.

Self-lookup uses the token itself to query Vault. If denied by ACL, Spring Vault may proceed without enough metadata to auto-renew. For limited-use tokens, lookup can also consume one use.

**Understanding re-login for external tokens properly:** if `ClientAuthentication` is `new TokenAuthentication("old-token")`, the next `login()` call still returns **`old-token`**. Java cannot replace an expired token on its own without a fresh token source.

### 4.3. Behavior matrix

| Authentication | Session manager | New token from Vault on login? | Renew | Revoke on close |
| --- | --- | --- | --- | --- |
| AppRole/Kubernetes/IAM login | LifecycleAware | Yes, when login/re-login succeeds | Yes if server permits | Manager-owned service `LoginToken` |
| AppRole/Kubernetes/IAM login | Simple | Yes on initial login | Not automatic | No |
| `TokenAuthentication` | LifecycleAware | **No**, returns configured string | May renew after self-lookup | Does not auto-revoke `VaultToken` |
| `TokenAuthentication` | Simple | **No**, static token | No | No |
| Vault Agent proxy | No `ClientAuthentication` needed in Java | Handled by Agent | Handled by Agent | Per Agent and Vault policy |

Never call `LifecycleAwareSessionManager.revoke()` on an external token while **the owning broker still needs it**. Not auto-revoking on shutdown differs from an admin or program triggering **explicit revocation** via API.

## 5. Model A: Java logs in itself with AppRole

Example using **Spring Vault 4.1.x / Java 17+**. The application reads RoleId/SecretId from the deployment environment and calls AppRole login; **Vault** issues a token per role. Spring Vault's `LifecycleAwareSessionManager` manages the session by default.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class AppRoleVaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AppRoleAuthenticationOptions options =
            AppRoleAuthenticationOptions.builder()
                .roleId(RoleId.provided(required("VAULT_ROLE_ID")))
                .secretId(SecretId.provided(required("VAULT_SECRET_ID")))
                .build();

        return new AppRoleAuthentication(options, vaultClient());
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
```

**Flow:** first time `VaultTemplate` needs a token → `AppRoleAuthentication.login()` → Vault `POST /v1/auth/approle/login` → receives `LoginToken` → manager renews or re-logs in per TTL and Vault rules.

**Real-world risk:** a SecretId with a short TTL or low use count may suffice for the initial login yet **fail on re-login** hours later. Design RoleId/SecretId delivery, response wrapping/rotation, or choose a suitable workload identity. Never place RoleId/SecretId in source code, logs, or container images.

### Spring Cloud Vault equivalent

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: APPROLE
      app-role:
        role-id: ${VAULT_ROLE_ID}
        secret-id: ${VAULT_SECRET_ID}
      session:
        lifecycle:
          enabled: true
          refresh-before-expiry: 10s
          expiry-threshold: 20s
```

`refresh-before-expiry` and `expiry-threshold` tune lifecycle timing. `expiry-threshold` should exceed `refresh-before-expiry`; tune according to actual TTL and latency. Spring Cloud Vault enables lifecycle by default, though you should verify your exact project version and configuration.

## 6. Model B: application receives a broker-supplied Vault token

Suppose a broker supplies a **Vault service token** to Java and takes responsibility for renewing, rotating, and revoking it. Java must use it without interfering outside the agreed scope.

### 6.1. `TokenAuthentication` + `SimpleSessionManager`

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.authentication.SimpleSessionManager;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class ExternalTokenVaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.internal.example:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("EXTERNAL_VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing external Vault token");
        }
        return new TokenAuthentication(token);
    }

    @Override
    public SessionManager sessionManager() {
        return new SimpleSessionManager(clientAuthentication());
    }
}
```

Behavior:

1. `TokenAuthentication.login()` supplies the **existing token**; it never calls auth login to mint a different token.
2. `SimpleSessionManager` caches the token and **does not renew/revoke**.
3. The broker must monitor expiration, issue replacement tokens, and actively revoke when appropriate.
4. Java **does not automatically notice new values** when the broker updates an environment variable or token file. A restart/reload or custom safe session-update mechanism is needed.

When a broker rotates tokens frequently while Java keeps running, this `SimpleSessionManager` setup **is insufficient**. Integrate an updatable token source or switch to a Vault Agent proxy.

### 6.2. What if you use a lifecycle manager with a pre-issued token?

Overriding only `clientAuthentication()` to return `TokenAuthentication` while **leaving the default session manager unchanged** causes Spring Vault to:

- Call `auth/token/lookup-self` to obtain TTL/renewability (self-lookup is enabled by default).
- Renew the external token if Vault permits, which may conflict with the broker.
- When the token expires, invoke `login()` only to receive the same old static token.
- Skip automatic revocation of `VaultToken` at shutdown.

In some setups an organization **intentionally delegates renewal to Spring Vault** even though the token was created externally: that works if token re-issuance and ownership are well defined. Align renewal/revocation/rotation with the broker so neither side uses a token already revoked by the other.

### 6.3. Spring Cloud Vault with an external token

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: TOKEN
      token: ${EXTERNAL_VAULT_TOKEN}
      session:
        lifecycle:
          enabled: false
```

Disabling lifecycle stops Java from auto-managing renewal by default. **Do not treat this as rotation**: if the token hits TTL without a newly provisioned token, Vault requests will still fail. With only a static token, enabling lifecycle still cannot make Java fetch a brand-new token on its own.

## 7. Model C: Vault Agent manages and injects the token

**Vault Agent Auto-Auth** can authenticate itself, maintain the token, and act as a **local HTTP proxy** for the application. If the Agent is configured to inject `X-Vault-Token` while forwarding, Java **never needs to hold the Vault token string**.

```mermaid
sequenceDiagram
    participant Java as Java / Spring Cloud Vault
    participant Agent as Vault Agent proxy
    participant Vault as HashiCorp Vault
    Java->>Agent: GET /v1/secret/data/apps/payment/config (no token header)
    Agent->>Vault: Forward + Agent-managed Vault token
    Vault-->>Agent: Secret response / status
    Agent-->>Java: Response
    Note over Agent,Vault: Agent manages auto-auth, TTL, and token
```

Illustrative Spring Cloud Vault configuration:

```yaml
spring:
  cloud:
    vault:
      uri: http://127.0.0.1:8200
      authentication: NONE
```

Use `authentication: NONE` only when the endpoint is a **Vault Agent proxy** configured with auto-auth, a proxy listener, and proper token injection. Here `127.0.0.1:8200` is a restricted local listener; the connection from the Agent to the Vault server must still verify TLS. Pointing `NONE` directly at a policy-enforcing Vault server will be rejected whenever requests require a token.

**Agent writing tokens to a file differs from Agent proxy:** if the Agent only updates a token file, Java still has to read the file and refresh the session token. Updating a file on disk does not magically replace client authentication behavior.

## 8. Renew, re-login, revoke, and secret leases

### 8.1. Conditional renewal

A Vault token with `renewable=true` still obeys constraints: token type, TTL, max TTL, explicit max TTL, token role, policies, and parent/child state. A regular **service token** can renew before hitting its limit; a **batch token** cannot renew. A **periodic token** can renew per period, yet still obeys `explicit_max_ttl` if set.

```text
Client login:
  login -> Vault issues token -> use -> renew -> max TTL -> re-login -> new token

External token:
  broker issues token -> Java uses -> broker renews/rotates -> Java receives new token
  (if Java holds a static token, must reload/restart or swap session)
```

Never confuse **renew** (extending the active token) with **re-login** (Vault re-authenticating and issuing a different token). For re-login to succeed, the auth method must retain valid credentials/workload identity; with static `TokenAuthentication`, there is no step to request a new token.

### 8.2. Revocation impacts resources

Revoking a **service token** can cut off access, revoke child tokens, and invalidate related dynamic secret leases depending on lineage. If two Java pods share one token, one pod self-revoking on shutdown strips access from the other pod. Issue independent tokens per workload and define clear ownership to avoid cross-impact.

Always distinguish **Vault token TTL** from **Database/PKI secret leases**:

- The token governs **permission to call Vault APIs**.
- Leases for database credentials or PKI secrets are managed by their secrets engines and lease APIs.
- Renewing a Vault token **does not automatically** extend all secret leases. Revoking a token can indirectly revoke linked leases.
- Transit encryption is a cryptographic API service and has no per-request lease like dynamic database credentials.

### 8.3. APIs to recognize

| Vault API | Meaning | Typical caller |
| --- | --- | --- |
| `POST auth/approle/login` | Log in and receive a new token | Java using AppRole auth |
| `GET auth/token/lookup-self` | Inspect current TTL/renewability | Spring Vault lifecycle or token owner |
| `POST auth/token/renew-self` | Renew current token | Designated **renewal owner** |
| `POST auth/token/revoke-self` | Revoke current token | Entity owning session termination |
| `POST auth/token/revoke-accessor` | Revoke by accessor | Broker/admin with appropriate permissions |
| `GET secret/data/apps/payment/config` | Read KV v2 with token | `VaultTemplate` / `VaultOperations` |

Never use a root token in application code to self-renew; configure token roles and `default`/custom policies to permit the required APIs.

## 9. Shared business example reading KV v2

Whether you choose AppRole login or an external token, business code receives the exact same `VaultOperations`:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSettingsReader {

    private final VaultKeyValueOperations kv;

    public PaymentSettingsReader(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public String endpoint() {
        VaultResponse response = kv.get("apps/payment/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Payment config not found");
        }
        Object value = response.getData().get("endpoint");
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalStateException("Invalid endpoint field");
        }
        return s;
    }
}
```

Least-privilege Vault read policy:

```hcl
path "secret/data/apps/payment/config" {
  capabilities = ["read"]
}
```

Spring Vault adds `data/` for KV v2 when using `opsForKeyValue("secret", KV_2)`. If the token is revoked, past TTL, or missing `read` on the path, Vault can return `403`, which **must not be treated as a missing secret**.

## 10. Hands-on: distinguishing both models with the Vault CLI

Run the commands below only on a **test Vault**; the generated tokens are real credentials, so never send stdout to logs or commit them.

```bash
# Admin defines a narrow read policy.
vault policy write app-read - <<'HCL'
path "secret/data/apps/payment/config" {
  capabilities = ["read"]
}
HCL

# Admin creates a service token before Java runs.
vault token create \
  -type=service \
  -policy=app-read \
  -ttl=15m \
  -renewable=true

# In a CLI session using the token to inspect (configured securely):
vault token lookup
vault token renew

# Comparison: batch tokens cannot renew like service tokens.
vault token create \
  -type=batch \
  -policy=app-read \
  -ttl=15m
```

Even when `vault token create` runs from an admin's machine, **the Vault server is still the token issuer**. To Java receiving the credential via `EXTERNAL_VAULT_TOKEN`, it is an **external token**, distinct from a Vault token created when Java itself executes an AppRole login.

`vault token lookup` or `vault token renew` operates on the CLI's current token, governed by `VAULT_TOKEN` and token helpers. Verify you are using the intended test token; never accidentally renew or revoke an admin/root token.

### Signals worth observing

```text
authentication_mode = APPROLE | EXTERNAL_TOKEN | AGENT_PROXY
token_source        = VAULT_LOGIN | BROKER | AGENT
session_manager     = LIFECYCLE_AWARE | SIMPLE | NONE
token_type          = service | batch | unknown
renewable           = true | false | unknown
remaining_ttl_s     = duration, if permissions allow
renew_success       = true | false
relogin_attempts    = counter
vault_http_status   = 200 | 403 | 429 | 5xx
```

Never log token values, SecretIds, PKI private keys, KV data, or details that expose credentials. Accessors should also be handled as sensitive operational metadata per organizational policy.

## 11. Diagnosing issues by token model

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| AppRole login fails | Expired/exhausted RoleId/SecretId, wrong auth mount or role | Inspect credential source and auth policies; never log SecretId. |
| `403 invalid token` with external token | Broker failed to rotate, token revoked, or `SimpleSessionManager` still caches old token | Obtain new token and update/restart/reload session. |
| `403 permission denied` | Valid token lacking Vault ACL, or wrong KV v2 path | Inspect `secret/data/...` and token policies. |
| `lookup-self` denied | Missing permission or invalid token | Check ACL and self-lookup; do not assume an external token automatically becomes managed. |
| Renewal rejected | Non-renewable/batch token, hit max TTL, parent lost, or revoked | Client-login: attempt re-login; external token: ask issuer to replace. |
| Java restart gets a new token | Fresh login performed; prior session gone or not revoked | Check audit/TTL; never rely solely on shutdown hooks during crashes. |
| One pod stops and breaks another pod | Pods shared one token that got revoked | Issue dedicated tokens per workload with clear revocation ownership. |
| Vault timeout/`429`/`5xx` | Network, server, or rate limit issue | Bounded retry with backoff; never discard tokens arbitrarily. |
| Token renewal succeeds, yet database secret expires | Dynamic secrets have their own leases | Manage Database/PKI leases independently. |

Never `catch (Exception)` and return "secret not found." Authentication errors, permission errors, missing secrets, and Vault outages must remain distinct for proper operations.

## 12. Verification matrix and test cases

| Case | Setup / action | Expected outcome |
| --- | --- | --- |
| A — Client login | Java AppRole + lifecycle, valid role | Vault issues `LoginToken`; Java reads KV per policy. |
| B — Renew login token | Renewable service token, short TTL | Spring Vault renews when eligible. |
| C — Re-login | Hits max TTL, AppRole credentials still valid | Java re-logs in and gets a new token. |
| D — Re-login failure | SecretId exhausted use count | Java cannot acquire another token; clear authentication error. |
| E — External + Simple | Broker-supplied token, `SimpleSessionManager` | No automatic renewal/revocation by Spring Vault. |
| F — External + Lifecycle | Renewable token with `lookup-self` permission | Can look up/renew; **does not revoke `VaultToken` on shutdown**. |
| G — Broker rotation | Broker updates token in file/env mid-run | Static `SessionManager` keeps old token until updated. |
| H — Token revoked | Admin revokes test token | KV requests return `403`; owner replaces token. |
| I — Batch token | Try renewing a batch token | Cannot renew like a service token. |
| J — Graceful shutdown | Compare AppRole `LoginToken` vs. external `VaultToken` | Login service token is revoked; external token is not auto-revoked. |
| K — Vault Agent proxy | Agent auto-auth, Java `authentication: NONE` | Java holds no Vault token; Agent forwards requests with credentials. |
| L — Dynamic leases | Create test database credential or PKI secret | Lease is independent of token renewal; test lifecycle separately. |

**Unit tests:** mock `ClientAuthentication` and Vault HTTP calls to inspect `login()` call counts, `SimpleSessionManager` caching, conditional renew/revoke, and handling of new tokens or exceptions. Never put real tokens in fixtures.

**Integration tests:** isolated dev/Testcontainers Vault, dedicated policies, and short token TTLs; test renewal, shutdown, restart, revocation, races between rotation and requests, KV v2 paths, and audit logs. Systems using Vault Agent must test real Agent auto-auth/proxy rather than mocking Java alone.

## 13. Operational checklist and misconceptions to avoid

- [ ] Know that the **Vault server** issues tokens; Java only initiates login or consumes an existing token.
- [ ] Explicitly define **who issues, who renews, who rotates, and who revokes** for every workload.
- [ ] Distinguish `VaultToken` / `LoginToken` (Java) from service/batch tokens (Vault).
- [ ] Never let two independent components renew/revoke the same token without a coordination contract.
- [ ] External token + `TokenAuthentication` is a **static** value; plan how updates reach the session on rotation.
- [ ] Check default self-lookup behavior when using `LifecycleAwareSessionManager` with an external token.
- [ ] Set TTL, max TTL, token policies, and `renew-self` permissions according to actual needs.
- [ ] Avoid sharing tokens across pods whenever possible; revocation can break sibling pods.
- [ ] Monitor tokens and dynamic secret leases **separately**.
- [ ] Never log Vault tokens, RoleId/SecretId, or secret payloads; enforce HTTPS and a valid trust store.

Misconceptions to avoid:

1. "`ClientAuthentication.login()` always mints a new token" — **false** for `TokenAuthentication`.
2. "External tokens are never renewed by Spring Vault" — **false** when using the lifecycle manager and self-lookup succeeds.
3. "`SimpleSessionManager` automatically re-reads the token when a file changes" — **false**, it caches the token.
4. "`LoginToken` is always a Vault service token" — **false**, it is a Java type carrying login metadata.
5. "Renewing a Vault token also renews PKI certificates and database credentials" — **false**, secret leases have independent lifecycles.
6. "Shutdown revocation always succeeds" — **not guaranteed** on process crashes or network outages; rely on TTLs and server-side revocation.

## 14. Self-check questions

1. Does Java actually "create" Vault tokens, or only submit login requests? Who issues tokens?
2. Does `TokenAuthentication.login()` call `auth/approle/login` to obtain a new token?
3. State the differences among `VaultToken`, `LoginToken`, service tokens, and batch tokens.
4. Why can a pre-supplied token still be renewed by `LifecycleAwareSessionManager`?
5. What happens if a static token expires and the manager tries to log in again?
6. Why can one pod revoking a shared token cause other pods to lose access?
7. How does Vault Agent proxy differ from an Agent that only writes tokens to a file?
8. Why must Vault token TTL and dynamic secret leases be monitored separately?
9. What categories can a `403` error when reading KV v2 belong to?

**Key takeaway:** Separate **token issuance source** from **token lifecycle owner** before choosing a `SessionManager`. Java-initiated login can yield a `LoginToken` for Spring Vault to renew/re-login/revoke per session; externally supplied tokens can be wrapped in `VaultToken` and usually rely on a broker/agent for rotation. Both still run through `VaultTemplate` and must obey Vault ACL policies.

## References

- [Spring Vault — Authentication Methods: Token Authentication and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `VaultToken`, `LoginToken`, self-lookup, renew, and revoke.
- [Spring Vault — VaultTemplate Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `SimpleSessionManager` and `LifecycleAwareSessionManager`.
- [Spring Vault Javadoc — LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): renew, re-login, revoke on shutdown.
- [Spring Vault Javadoc — SimpleSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/SimpleSessionManager.html): token caching.
- [Spring Vault Javadoc — TokenAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/TokenAuthentication.html): static/external token.
- [Spring Vault Javadoc — LifecycleAwareSessionManagerSupport](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManagerSupport.html): self-lookup and `LeaseStrategy`.
- [Spring Cloud Vault — Authentication methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): `TOKEN` and Vault Agent `NONE`.
- [Spring Cloud Vault — Session lifecycle](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html): `spring.cloud.vault.session.lifecycle`.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): service/batch tokens, TTL, renew, revoke, and parent-child relationships.
- [HashiCorp Vault — Token API](https://developer.hashicorp.com/vault/api-docs/auth/token): `lookup-self`, `renew-self`, `revoke-self`, `revoke-accessor`.
- [HashiCorp Vault — Agent Auto-Auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth): Agent auto-login, credential management, and proxy.
