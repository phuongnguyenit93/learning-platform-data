# ClientAuthentication and Obtaining a VaultToken

When a Java application accesses HashiCorp Vault via Spring Vault, the first question is not “which method reads a secret?” but **“how does the application prove its identity to Vault and where does it obtain a token?”**. `ClientAuthentication` defines that token-acquisition step; `VaultToken` represents the token used to invoke the Vault API. From there, `SessionManager` supplies tokens to `VaultTemplate` requests.

This lesson belongs to the **Client Architecture** chapter of Spring Vault. It is the foundation for reading KV secrets, calling Transit encryption, issuing PKI certificates, managing token and lease lifecycles, enforcing workload-based authorization, observing authentication failures, and writing controlled integration tests.

After this lesson, you can:

- Distinguish **workload identity**, **initial login credentials**, **`VaultToken`**, and **policies**.
- Explain the `ClientAuthentication.login()` contract, the role of `SessionManager`, and how `VaultTemplate` sends tokens in requests.
- Choose between pre-issued tokens, Kubernetes, or AppRole authentication based on deployment context.
- Recognize the limits of static tokens, TTL-bound tokens, renewable tokens, and session-management mechanisms.
- Diagnose login failures, expired tokens, missing permissions, and infrastructure issues without leaking secrets.

## 1. Where does ClientAuthentication fit?

The `org.springframework.vault.authentication.ClientAuthentication` interface has the core contract:

```java
VaultToken login();
```

In other words, a `ClientAuthentication` implementation knows **how to obtain a Vault token** for a specific identity. Internal behavior depends on the authentication method:

- With a **pre-issued token** (`TokenAuthentication`), `login()` may simply return the supplied token without necessarily making an HTTP request to a login endpoint.
- With **Kubernetes/AppRole and other login mechanisms**, the implementation uses workload evidence to call Vault's auth endpoint and obtain a token from the login response.
- With infrastructure-identity mechanisms (such as cloud IAM), login proof is constructed according to a specific protocol before being sent to Vault.

`ClientAuthentication` does **not** define secret-reading APIs, evaluate policies in place of Vault, or act as the token itself. The returned token is the credential the client attaches to subsequent Vault requests.

```mermaid
sequenceDiagram
    autonumber
    participant App as Java application
    participant Ops as VaultTemplate
    participant Session as SessionManager
    participant Auth as ClientAuthentication
    participant Vault as Vault auth backend
    participant Engine as KV / Transit / PKI
    App->>Ops: read / write / encrypt / issue
    Ops->>Session: getSessionToken()
    alt No token available per session policy
        Session->>Auth: login()
        Auth->>Vault: workload proof / auth request
        Vault-->>Auth: client_token + metadata
        Auth-->>Session: VaultToken
    end
    Session-->>Ops: VaultToken
    Ops->>Engine: HTTPS request + X-Vault-Token
    Engine-->>Ops: response or error
    Ops-->>App: data or exception
```

This diagram illustrates **logical responsibilities**, not a rule that every business call triggers `login()`. How often login runs, how tokens are retained, and whether refresh occurs depend on `SessionManager` and actual configuration.

| Component | Responsible for | Not responsible for |
|---|---|---|
| `ClientAuthentication` | Producing or obtaining a Vault token via the chosen auth method | Managing business requests and dynamic secret lifecycles |
| `VaultToken` | Encapsulating the token sent in requests | Sending HTTP requests, renewing itself, or granting permissions |
| `SessionManager` | Supplying session tokens when `VaultTemplate` needs them | Guaranteeing that every token type is renewable |
| `VaultTemplate` / `VaultOperations` | Calling synchronous Vault APIs with session tokens | Deciding workload identity or bypassing policies |
| Vault auth backend | Verifying login proof and issuing tokens per config | Granting default access across all secrets engines |
| Vault policy | Defining token capabilities per API path | Replacing identity authentication |

## 2. Distinguishing login credentials from VaultToken

**Login credentials** are what a workload uses to prove who it is: a Kubernetes service account JWT, an AppRole role ID/secret ID pair, an IAM signed request, or a pre-provisioned token. A **Vault token** is the credential Vault accepts in the `X-Vault-Token` header on authenticated requests.

These two may look similar as strings under static-token setups, but they are distinct under workload-based auth:

```mermaid
flowchart LR
    ID["Workload identity"] --> EVIDENCE["Credentials/proof: JWT, AppRole, IAM..."]
    EVIDENCE --> LOGIN["Vault auth method"]
    LOGIN --> V_TOKEN["VaultToken"]
    V_TOKEN --> REQUEST["X-Vault-Token in request"]
    REQUEST --> POLICY["Vault checks policy per API path"]
    POLICY --> ENGINE["KV / Transit / PKI / database"]
```

For example, a Vault login response may include an `auth` section conceptually structured as:

```json
{
  "auth": {
    "client_token": "<redacted>",
    "accessor": "<redacted>",
    "policies": ["payments-read"],
    "lease_duration": 1800,
    "renewable": true
  }
}
```

Interpretation:

- `client_token`: **the secret carrying access rights**. Anyone holding this token can execute Vault operations permitted by its policies while it remains valid.
- `lease_duration`: token validity duration expressed in seconds in the response; do not treat this as an absolute wall-clock deadline without accounting for receipt time and renewal policy.
- `renewable`: Vault indicates the token may be renewed under token/auth method rules; it does **not** mean the application automatically renews it.
- `policies`: the policy set attached to the token; effective permissions still depend on policy contents, identity entities, and other Vault rules.
- `accessor`: an identifier for looking up or managing the token where permitted; it does not replace `client_token` for request authentication and should not be logged carelessly.

In Spring Vault, `VaultToken` (in package `org.springframework.vault.support`) represents the token. Depending on the auth method and library version, a login token may carry extra TTL/renewal metadata, such as `LoginToken`. **Never assume an arbitrary `VaultToken` always contains full renewal metadata or permission to renew.**

### A token can be valid yet lack permission to read a secret

Vault separates **authentication** (who is calling) from **authorization** (what they are allowed to do):

1. The workload proves its identity and receives a token.
2. `VaultTemplate` uses that token to call `secret/data/payments/db`.
3. Vault checks the `read` capability on the actual path; missing permission causes an access error even though login succeeded.

Therefore, do not treat obtaining a `VaultToken` as proof of access to KV, Transit, or PKI. You must still verify policies, mounts, namespaces (if any), and engine paths.

## 3. Basic example: TokenAuthentication

`TokenAuthentication` is a simple `ClientAuthentication` implementation when **a Vault token is already available**. The following example reads a token from an environment variable to simulate local development; never embed tokens in source code, public test fixtures, or configuration files pushed to Git.

```java
import java.util.Objects;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

public final class LocalVaultClientFactory {

    public static VaultOperations create() {
        String rawToken = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"),
            "Missing VAULT_TOKEN for lab environment"
        );

        VaultEndpoint endpoint = VaultEndpoint.create("127.0.0.1", 8200);
        endpoint.setScheme("http"); // Only for dev Vault on loopback

        ClientAuthentication authentication =
            new TokenAuthentication(rawToken);

        return new VaultTemplate(endpoint, authentication);
    }
}
```

Key takeaways from this example:

- `TokenAuthentication` receives an existing token; calling `login()` does not send a role ID or JWT to an auth backend to mint a new token.
- `VaultTemplate` can accept `ClientAuthentication` in its constructor; business code only depends on `VaultOperations`.
- `127.0.0.1` and HTTP are strictly for **isolated dev Vault on loopback**. Deployed environments must use TLS, verify server certificates, and restrict network access.
- Reading a token from an environment variable only demonstrates keeping secrets out of source code; it is not a universal token distribution pattern for all production platforms.

To see the `login()` contract directly, you can write:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.support.VaultToken;

ClientAuthentication authentication =
    new TokenAuthentication(System.getenv("VAULT_TOKEN"));

VaultToken token = authentication.login();
// Pass to a session-management component if needed.
// Never System.out.println(token), write it to logs, or expose it in responses.
```

In real applications, let `SessionManager` and auto-configuration supply tokens to `VaultTemplate`. Avoid calling `login()` arbitrarily on every application HTTP request or caching extra token copies across services.

## 4. Workload authentication: Kubernetes and AppRole

An application deployed across multiple replicas should authenticate using **workload identity**, rather than sharing a manually copied static token.

### 4.1. Kubernetes authentication

With the Kubernetes auth method, a pod uses its Kubernetes-issued service account JWT to log into Vault. Vault validates the proof against the auth method and role configuration, then issues a Vault token with the appropriate TTL and policies.

```mermaid
sequenceDiagram
    autonumber
    participant Pod as Java pod
    participant JWT as ServiceAccount JWT
    participant Auth as KubernetesAuthentication
    participant Vault as Vault auth/kubernetes/login
    participant KV as KV v2 secret engine
    Pod->>JWT: read JWT from projected token file
    JWT-->>Pod: service account JWT
    Pod->>Auth: login(role, JWT)
    Auth->>Vault: role + jwt
    Vault-->>Auth: Vault token + metadata
    Auth-->>Pod: VaultToken
    Pod->>KV: GET secret/data/payments/db + X-Vault-Token
    KV-->>Pod: secret or policy error
```

Concise configuration example when using **Spring Cloud Vault**:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.service.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: payments-service
```

Assumptions: Vault has the Kubernetes auth method enabled and configured; the `payments-service` role is bound to the service account name/namespace and appropriate policy; the application can read a valid service account JWT; TLS trust is configured. Token file paths and auth mounts may require additional settings depending on platform and Spring Cloud Vault version.

For a pod, **the Kubernetes JWT is not a Vault token**. The JWT is used only at login (per the auth method contract); the returned Vault token is what accesses secrets engines. When the JWT rotates or expires, the authentication mechanism must read a fresh JWT when re-logging in; avoid reading the file once and holding an outdated JWT forever.

### 4.2. AppRole authentication

AppRole fits workloads running outside Kubernetes, especially when the platform provides secure bootstrap credential distribution. It uses:

- **Role ID**: identifies the AppRole, generally insufficient to log in alone when the role requires a secret ID.
- **Secret ID**: additional proof that must be distributed securely, bounded by TTL/use count, and protected like a secret.
- **Vault token**: the login result after Vault validates role ID and secret ID.

Basic flow:

```text
Workload
  ├─ role_id ───────┐
  └─ secret_id ─────┴─> POST auth/approle/login
                              │
                         Vault verifies
                              │
                         client_token
                              │
                       SessionManager
                              │
                        VaultTemplate
```

Role ID and secret ID are **never** sent in place of `X-Vault-Token` on KV/Transit/PKI requests. When a secret ID has limited uses, re-logging in after token expiration also depends on obtaining a **new secret ID**. Even a session manager that supports token refresh cannot recover if bootstrap credentials are no longer valid.

### 4.3. Choosing an authentication method

| Environment | Typical fit | Controls required |
|---|---|---|
| Isolated local dev/test | Short-lived token issued specifically for testing | Never use root tokens for services; never commit tokens |
| Kubernetes | Kubernetes auth bound to service account and role | Bound service account/namespace, JWT rotation, TLS |
| Non-Kubernetes workloads | AppRole or corresponding infrastructure identity method | Secret ID distribution/rotation, login permissions, TTL |
| Cloud workloads with IAM identity | Cloud-identity auth method | Role/identity trust, request signing, least-privilege bounds |
| Workloads with Vault Agent/sidecar managing login | Integration via deployed token sink/agent | Token file permissions, rotation updates, token protection |

Pick an auth method based on **where the workload runs and which identity it can prove**, not which method is easiest to mint a token with. In all cases, policies must follow least privilege.

## 5. VaultToken, SessionManager, and session lifecycle

A single `ClientAuthentication.login()` call producing a token **does not solve the full session lifecycle**. Tokens can expire, be revoked, exhaust use limits, or lack required permissions.

In Spring Vault, `SessionManager` supplies the token used by the client:

```java
import org.springframework.vault.authentication.SessionManager;
import org.springframework.vault.support.VaultToken;

// sessionManager is configured in the infrastructure layer.
VaultToken currentToken = sessionManager.getSessionToken();
// Never place currentToken into logs, metrics, or error messages.
```

This snippet shows how the API is called, not a complete Java class: `sessionManager` is an already-configured dependency. Depending on configuration, Spring Vault offers simple session mechanisms as well as lifecycle-aware implementations such as `LifecycleAwareSessionManager`.

Keep these roles distinct:

| Capability | `ClientAuthentication` | `SessionManager` | Vault server |
|---|---|---|---|
| Present proof to obtain a token | Executes login or returns pre-issued token | Invokes login when needed per implementation | Validates proof and issues token |
| Supply token for requests | Returns token from `login()` | Supplies via `getSessionToken()` | Verifies token on incoming requests |
| Rotate/renew token | Not a universal interface obligation | May manage per implementation/config | Decides whether token is renewable and allows renewal |
| Handle revoked token | Can re-login if proof remains valid | Session policy may acquire a new token | Rejects revoked tokens |
| Manage dynamic secret leases | No | Not by default | Manages TTL/renew/revoke of secret engine leases |

### 5.1. Static tokens vs. lifecycle-managed tokens

With `TokenAuthentication` holding a static token, the client cannot derive another root credential to log in for a fresh token. Once that token expires or is revoked, recreating the object from **the same expired string** will not restore service.

By contrast, workload authentication can re-login using fresh or still-valid proof if the Vault auth method permits it. A lifecycle-aware session manager can monitor TTL metadata and perform renew/re-login when properly configured. However:

- The token must be **renewable** and satisfy Vault policies for renewal to succeed.
- Periodic tokens, max TTL ceilings, revoked tokens, and policy changes each have distinct rules; do not assume every token near expiration can be renewed.
- Re-login can fail if bootstrap JWT/secret IDs expired, were revoked, or the auth backend is unreachable.
- When an application runs multiple instances, each instance typically maintains its own session lifecycle; do not assume a token obtained by one instance syncs across all others.

```mermaid
stateDiagram-v2
    [*] --> NoToken
    NoToken --> LoggingIn: ClientAuthentication.login()
    LoggingIn --> Active: Valid token
    LoggingIn --> LoginError: Bad credential / backend error
    Active --> NearExpiry: TTL decreases
    NearExpiry --> Active: Renew succeeds if allowed
    NearExpiry --> LoggingIn: Re-login when needed and possible
    Active --> AccessError: Token revoked / policy denied
    AccessError --> LoggingIn: Need fresh token if token invalidated
    LoginError --> NoToken: Remediate root cause
```

This diagram is a conceptual model; **it is not a guarantee** that every `SessionManager` implementation performs all state transitions automatically.

### 5.2. Dynamic secret leases are a separate clock

Suppose a service has:

- A Vault token issued via Kubernetes auth: 30-minute TTL.
- Database credentials from `database/creds/reporting`: 15-minute lease TTL.
- A PKI certificate: 1-hour validity.

These three lifetimes **are not interchangeable**. Renewing the Vault token does not automatically extend the database password; renewing a dynamic credential lease does not extend the token; an expired token does not automatically invalidate already-issued certificates. If you use dynamic secrets, manage leases with an appropriate Spring Vault mechanism such as `SecretLeaseContainer` and rotate credentials in consumers at the right time.

## 6. Successful authentication does not replace policies

Suppose the `payments-api` workload only needs to read configuration from KV v2 at mount `secret`. A minimal Vault policy might be:

```hcl
path "secret/data/payments/db" {
  capabilities = ["read"]
}
```

The auth method role (such as a Kubernetes role) must attach this policy when issuing tokens. However, the policy above does **not** grant permission to:

- Read `secret/data/other-service/...`.
- Write `secret/data/payments/db`.
- List KV v2 `secret/metadata/payments/...`.
- Call `transit/decrypt/...`, `pki/issue/...`, or `sys/...` admin endpoints.

If the same workload needs to encrypt a field via Transit or issue a PKI certificate, add the exact capability on the exact required path and role. Avoid assigning `root` or overly broad policies just to silence a `403`.

When access is denied, distinguish **login denied** from **login succeeded but secrets engine request denied**. These occur at different endpoints and processing stages.

## 7. Handling token-acquisition and token-usage errors

Do not wrap all Vault access in `catch (Exception) { return null; }`. That hides authentication failures and misleads the system into thinking an optional secret is absent.

| Symptom | Likely location | Causes to check | Appropriate response |
|---|---|---|---|
| Login rejected (`400`/`403` per auth method) | `ClientAuthentication.login()` | Role ID/secret ID, JWT, bound role, auth mount, or auth policy | Report config/identity error; do not retry indefinitely |
| Cannot obtain token due to timeout/TLS | Login or HTTP client | Endpoint, DNS, CA trust, network, Vault unavailable | Bounded timeout, bounded backoff for transient errors |
| Login succeeds, KV read gets `403` | `VaultTemplate` calling engine | Token missing `read`, wrong namespace/path, or invalidated token | Check Vault policy, path, and token lifecycle |
| Token expires/revoked at runtime | Token usage or renew/re-login | TTL, renewal limit, revocation, expired bootstrap credential | Acquire new valid session if supported; surface error otherwise |
| Secret returns `null` via high-level KV API | KV read operation | Secret/key/version has no data per API contract | Distinguish from auth errors; check whether config is required |
| `429`/`5xx` | Auth backend or engine | Overload, failover, Vault unavailable | Bounded retry, measure latency, avoid load spikes |

Retry guidelines:

1. Retrying **login** will not fix a wrong role, rejected JWT, or exhausted secret ID.
2. **KV reads** may retry briefly on transient network errors with bounded wait time and attempt count.
3. **Issuing certificates/tokens**, generating dynamic credentials, or operations with side effects may already have succeeded on Vault despite a client timeout. Avoid blind retries that create duplicate resources.
4. Never fall back to a privileged token, another workload's token, or a root token when the current token lacks permissions.

### Safe logging and monitoring

Metrics should track: login successes/failures, error rates by auth method (never by credential value), token acquisition latency, renewal failures, `403` counts by operation, and Vault latency. Tracing may use safe correlation/request IDs. Never include tokens, JWTs, AppRole secret IDs, PKI private keys, Transit plaintext, or full auth response bodies in logs or traces.

Do not treat a `403` error as a generic “Vault down” signal. It may indicate Vault is healthy and **enforcing policy properly**.

## 8. Application structure and responsibility boundaries

A maintainable architecture keeps identity, endpoint, and session configuration in the infrastructure layer, while business repositories/services work against `VaultOperations`:

```text
Spring application
├── Infrastructure / Vault configuration
│   ├── VaultEndpoint / VaultEndpointProvider
│   ├── ClientAuthentication (Kubernetes, AppRole, Token...)
│   ├── SessionManager (token lifecycle config)
│   └── VaultTemplate implements VaultOperations
│
├── PaymentSecretsRepository
│   └── VaultOperations → opsForKeyValue("secret", KV_2)
├── PaymentFieldCipher
│   └── VaultOperations → opsForTransit()
└── CertificateProvider
    └── VaultOperations → opsForPki(...)
```

Business services should not read JWTs, call `auth/kubernetes/login`, hold raw `String` tokens, or instantiate `VaultTemplate` per request. Leave that to the configuration layer and chosen lifecycle mechanism.

When using **Spring Cloud Vault**, most connection and authentication settings can be handled via properties and auto-configuration. When using standalone **Spring Vault**, the application assembles `ClientAuthentication`, `SessionManager`, and `VaultTemplate`. Do not create a second client with a static token if an auto-configured client already exists, unless an explicit, separate privilege boundary is designed.

## 9. Testing ClientAuthentication and token lifecycle

### 9.1. Unit testing

At the unit level, verify auth-method selection logic and how the application reacts to token acquisition success or failure. Mock `ClientAuthentication` to verify the session component receives a token; mock `VaultOperations` to test secret-reading services.

Example illustrating the contract of an authentication stub:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.support.VaultToken;

final class StubAuthentication implements ClientAuthentication {

    @Override
    public VaultToken login() {
        // Dummy value for unit tests only; never calls real Vault.
        return VaultToken.of("test-token-only");
    }
}
```

This test only proves that the component receives a `VaultToken`. It does **not** prove Vault accepts the token, assigns a specific TTL, or grants policy access to secrets.

### 9.2. Integration testing

Using an isolated dev/test Vault instance, create an auth role and dummy KV v2 data. Scenarios to cover:

1. **Successful login:** workload receives a Vault token and reads the authorized secret.
2. **Invalid bootstrap proof:** invalid JWT or wrong/revoked AppRole secret ID is rejected at login.
3. **Missing policy:** login succeeds, but `get("payments/db")` is denied on the actual KV v2 path.
4. **Expired token:** verify how the session manager reacts; distinguish successful renewal, valid re-login, and unrecoverable failure.
5. **Revoked token:** revoke the test token and verify subsequent requests cannot keep using stale permissions.
6. **Network/TLS failures:** disconnect the Vault endpoint or present an untrusted certificate; verify timeouts and exceptions are handled cleanly.
7. **Dynamic secret with lease:** obtain test credentials, track the lease, and verify its lifecycle is independent of the token session.

Never use a root token as the default identity across authorization tests: root bypasses capability checks and masks missing permissions. Each scenario should use a least-privilege token/role with a short TTL and clean up resources afterward.

## 10. Practice exercise: from workload to KV read

**Scenario:** `payments-api` runs on Kubernetes and needs to read database configuration in KV v2 at mount `secret`, logical path `payments/db`. Vault is exposed over an internal HTTPS endpoint.

**Step 1 — Establish identity:** create a service account for `payments-api` in a dedicated namespace; configure a Vault Kubernetes auth role accepting only that service account and namespace. Attach a `read` policy on `secret/data/payments/db`.

**Step 2 — Configure the client:** configure Kubernetes authentication and lifecycle-appropriate session management; set Vault URI, TLS trust, and role. Keep static `VAULT_TOKEN` and root tokens out of deployment manifests.

**Step 3 — Call KV v2:** in the repository, inject `VaultOperations` and call `opsForKeyValue("secret", KV_2).get("payments/db")`. Read only required fields, validate the schema, and never log passwords.

**Step 4 — Verify boundaries:** remove `read` from the policy to observe a token-usage failure, then test an invalid JWT/role to observe a failure at `login()`. Distinguish these two cases in internal diagnostics and metrics.

**Step 5 — Verify TTL handling:** use a short-TTL test token to verify the session manager and renew/re-login strategy. Never assume one successful KV read means the token remains valid forever.

### Self-check questions

1. Why is a Kubernetes JWT used to log in to Vault instead of being sent as `X-Vault-Token` on every KV request?
2. How do `ClientAuthentication.login()` and `SessionManager.getSessionToken()` differ in purpose?
3. With `TokenAuthentication` holding an expired static token, does calling `login()` again produce a fresh valid token?
4. Why can login succeed while a request to `secret/data/payments/db` still returns `403`?
5. Does a Vault token valid for 30 minutes guarantee that database credentials with a 15-minute lease remain usable for 30 minutes?

**Key takeaway:** `ClientAuthentication` produces or obtains a **`VaultToken`** for a workload identity; `SessionManager` supplies tokens according to session lifecycle; `VaultTemplate` uses that token to invoke synchronous Vault APIs. The Vault server enforces **policies and TTLs** on each request. Separating these three responsibilities cleanly is the foundation for secure, observable, and testable access to KV, Transit, PKI, and dynamic secrets.
