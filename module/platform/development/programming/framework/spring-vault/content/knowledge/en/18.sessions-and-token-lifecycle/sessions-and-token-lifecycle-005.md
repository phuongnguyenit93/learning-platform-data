# Service Tokens, Batch Tokens, and Lifecycle Management in Spring Vault

## 1. Why distinguish these two Vault token types?

When a Java application uses **Spring Vault** and `VaultTemplate` to read KV secrets, encrypt with Transit, or request certificates from PKI, every request runs under the permissions of a **Vault token**. A token may be issued after the workload logs in using Kubernetes Auth, AppRole, TLS Certificate Authentication, or another auth method. In some testing scenarios, tokens can also be created directly via the **Token auth method**.

HashiCorp Vault has two primary token types:

- **Service token:** stateful and managed by Vault in the token store, suitable when tracking, renewal, revocation, and parent-child token relationships are needed.
- **Batch token:** a token that carries the necessary authentication data directly as cryptographically protected payload without creating a separate entry in the token store. It fits high-volume short-lived tasks, but does not support individual renewal or revocation like service tokens.

Here **service token** refers to the *Vault token type*, not "a token dedicated to microservices." A microservice can use either a service token or a batch token; the choice must be based on the required lifecycle management capabilities.

Objectives of this lesson in the **Sessions and Token Lifecycle** chapter:

1. Identify differences between service tokens and batch tokens, especially around `renew`, `revoke`, TTL, accessors, and parent-child relationships.
2. Understand how tokens are issued, placed into a session, used, expired, and revoked.
3. Configure a Java workload using **Spring Vault** to access KV v2 with least-privilege ACL policies.
4. Test behavior when a token is valid, nearing expiration, non-renewable, revoked, or when the Vault backend fails.
5. Choose the appropriate token type for KV, Transit, PKI, and lease management needs without assuming all token types share the same lifecycle API.

## 2. Where do tokens appear in the Spring Vault flow?

```mermaid
sequenceDiagram
    participant Workload as Java application
    participant Auth as ClientAuthentication
    participant Vault as HashiCorp Vault
    participant Session as SessionManager
    participant KV as KV v2 / Transit / PKI
    Workload->>Session: VaultTemplate requests Vault token
    Session->>Auth: Login required if no usable token exists
    Auth->>Vault: Login via AppRole / Kubernetes / cert / ...
    Vault-->>Auth: client_token, token_type, TTL, renewable, policies
    Auth-->>Session: VaultToken and authentication metadata
    Session-->>Workload: Token for the request
    Workload->>KV: Call API with X-Vault-Token
    KV-->>Workload: Return data or ACL error
    Note over Session,Vault: Service tokens can be renewed if still valid and renewable
    Note over Session,Vault: Batch tokens past TTL require a new login for a different token
```

Components to distinguish:

| Component | Responsibility | Do not confuse with |
|---|---|---|
| **Auth method** | Verifies workload identity and issues service/batch tokens per configuration | The issued token |
| `ClientAuthentication` | Executes the login process from Java; e.g., AppRole/Kubernetes/cert | Secret read permissions |
| `SessionManager` | Supplies tokens for requests; depending on implementation, may cache, renew, or re-authenticate | Vault token store |
| **Vault token** | Represents the authorization session, carrying policies and TTL | Login credentials (SecretID, certificate, service account JWT, etc.) |
| **ACL policy** | Defines which APIs/secret engines may be accessed | Token type |
| **Secret lease** | Lifetime of a dynamic secret issued by Vault | Login token TTL |

**A successful login does not mean requests can read every secret.** For example, a token with a policy to read `kv-lab/data/app/config` can still be denied at `transit/decrypt/orders` or `pki/issue/service`.

## 3. Comparing service tokens and batch tokens

| Criterion | Service token | Batch token |
|---|---|---|
| Stores token state in Vault | Has an entry in the token store | No separate token store record; token carries protected auth data directly |
| Typical sweet spot | Sessions requiring lifecycle management and relatively long operation | High volume of short-lived tokens to minimize storage and lookup cost |
| TTL at issuance | Yes | Yes |
| Renewal via `renew` / `renew-self` | **Possible**, if token is valid, `renewable=true`, and within TTL limits | **No** |
| Targeted token revocation via `revoke` | **Yes**, when permitted | **No** individual token revocation mechanism |
| Token accessor | Yes, for lookup/revoke and operations | No token store accessor |
| Child tokens / parent-child tree | Supported depending on permissions and issuance method | Does not support creating child tokens via service-token tree mechanics |
| Periodic token | Configurable for service tokens | Not supported |
| Token usage count (`use limit`) | Can be capped by configuration | No token-store-backed usage counter |
| Private cubbyhole / stateful token features | Supported where applicable | Features relying on a token record are not supported |
| Handling upon expiration | Can renew or re-login if conditions allow | Re-login / be issued a new token |

**Note on revoking batch tokens:** there is no API to *individually* revoke a batch token like a service token. Certain actions at the **issuer/parent relationship or backend** level may affect token validity depending on how it was issued; do not design an emergency access-kill workflow assuming you can run `vault token revoke <batch-token>` as with service tokens. If immediate targeted revocation is mandatory, choose a **service token**.

A batch token is neither "a token with no permissions" nor "a single-use token": it still has policies and can be used across multiple requests **within its validity period**, as long as its permissions allow. Repeatable requests are distinct from `num_uses` enforcement.

### 3.1. How do TTL, renewal, and expiration differ?

- **TTL (`ttl`):** how long the token remains valid from issuance or its last valid renewal.
- **`renewable`:** whether the token can request renewal. A service token is **not automatically renewable by default**.
- **`max_ttl` / `explicit_max_ttl`:** limits applied at issuance, renewal, and by auth mount, role, or system configuration. Renewal cannot bypass active constraints.
- **Expiration:** once the token expires, Vault stops accepting it. The application needs another valid token.
- **Reauthentication:** re-running the workload's auth flow to obtain a new token. This is a **different** operation from renewing the current token.

With a renewable service token, renewal typically extends the lifetime of the **exact current token** without creating a new one. With a batch token, expiration requires **re-issuance** (usually by having the workload log in again via an auth method configured to issue batch tokens).

## 4. Lifecycle of each token type

### 4.1. Service token

```mermaid
flowchart TD
  A["Workload logs in / receives token"] --> B["Service token with store record and TTL"]
  B --> C{"In use and still valid?"}
  C -- "Yes" --> D["Request to KV / Transit / PKI"]
  D --> E{"Near expiration?"}
  E -- "No" --> C
  E -- "Yes" --> F{"renewable and within TTL limits?"}
  F -- "Yes" --> G["renew-self / managed renewal"]
  G --> C
  F -- "No" --> H["Re-login for a new token"]
  C -- "Expired or revoked" --> H
  B --> I["Controlled revoke or revoke-self"]
  I --> J["Token invalidated"]
```

A service token can be linked to a **parent token** unless issued as an orphan or governed otherwise by a specific auth mechanism. Parent-child relationships can affect cascading revocation. **Periodic** tokens are also service tokens, renewed periodically while still subject to applicable config limits. Inspect the actual token-issuance setup before designing a renewal strategy.

Operating via a **token accessor** lets operations teams identify and revoke service tokens without keeping the secret token value itself. Accessors must also be protected and restricted to authorized scopes.

### 4.2. Batch token

```mermaid
flowchart LR
  A["Login / issue batch token"] --> B["Batch token with fixed TTL"]
  B --> C["Call KV / policy-allowed APIs"]
  C --> D{"Token still valid?"}
  D -- "Yes" --> C
  D -- "Expired" --> E["Re-login / acquire new batch token"]
  E --> B
```

A batch token **cannot extend its own TTL**. If a workload needs to make requests after a batch token expires, it needs the ability to **re-authenticate** or obtain a new batch token from an issuer. An application given a single static batch token and expected to run indefinitely will fail when the token expires.

### 4.3. Token lifecycle differs from lease lifecycle

When an application calls **database dynamic secrets**, PKI, or a lease-backed secret engine, Vault may return `lease_id`, `lease_duration`, and `renewable` for the **issued secret**. Those values do not necessarily match the TTL of the token used to make the API call.

```text
Vault token (authentication/authorization)
  ├─ Token's TTL and renewable flag
  ├─ Policies deciding API permissions
  └─ Request to create/read secret
       └─ Separate secret lease (if endpoint is leased)
            ├─ lease_id
            ├─ lease_duration
            └─ Lease renewable flag (depends on engine/role)
```

Service tokens have richer token/lease management and revocation semantics. With batch tokens, creating, renewing, or revoking dynamic secrets can be constrained by **token type, secret engine, and lease mode**. Therefore, if a workload needs lease management or dynamic credential revocation, test the **token + engine + policy** behavior explicitly before switching to batch tokens; never take a successful KV read as proof that all lease features are supported.

## 5. Hands-on: creating both token types on a test Vault

Use an isolated **dev/test** Vault, least-privilege policies, and dummy secrets. The example assumes a KV v2 mount named `kv-lab` does not exist yet. Mount-creation commands run only once; never run them on a production mount serving workloads.

```bash
# Set up fixtures with test Vault admin privileges.
vault secrets enable -path=kv-lab -version=2 kv
vault kv put -mount=kv-lab app/config feature=demo
```

Policy `token-lab-read.hcl`:

```hcl
path "kv-lab/data/app/config" {
  capabilities = ["read"]
}
```

```bash
vault policy write token-lab-read token-lab-read.hcl
```

Create tokens directly via CLI in the lab using a token authorized to issue tokens:

```bash
# Test service token; output includes the secret token value.
vault token create -type=service -policy=token-lab-read -ttl=15m

# Test batch token; output also includes the secret token value.
vault token create -type=batch -policy=token-lab-read -ttl=5m
```

**Do not paste token output into documentation or CI logs.** Use a secure credential injection mechanism in tests to attach each token to its corresponding request. In some environments, the issued token's policies may include the `default` policy or inherit parent/auth method constraints; inspect actual effective permissions instead of assuming from a single CLI flag.

With the token to verify, run `vault kv get`:

```bash
# Shell/runner has VAULT_TOKEN injected as a valid service token.
vault kv get -mount=kv-lab app/config

# Swap in the batch token in a separate test run and execute the same command.
vault kv get -mount=kv-lab app/config
```

If both tokens carry the KV read policy, both return `feature=demo`. This check only proves **secret read permission**, not lifecycle differences.

### 5.1. Comparing renewal directly

With a runner-injected **service token** that has renewal capability/permissions:

```bash
vault token lookup
vault token renew
vault token lookup
```

Running `vault token lookup` without passing another token inspects the current CLI session's token. Observe `type`, `ttl`, `renewable`, policies, and accessor (if displayed by the tool) using a method that does not log secret values.

If a token was created with `renewable=false`, has already expired, or hits max TTL, **renewal can be rejected even for a service token**. With a **batch token**, renewal is unsupported. Keep renewal tests separate from read-permission tests so an ACL or network failure is not misdiagnosed as a "batch token."

### 5.2. Comparing revocation directly

With a **lab-only** service token, an operator can revoke it:

```bash
# Run using the test token itself to self-revoke:
vault token revoke -self
```

Once revocation succeeds, any subsequent request using that token must fail. Never run this against an admin token or a production workload token. If you need to keep your admin token to continue the lab, run revocation using the test token and matching policies.

For batch tokens, there is no per-token revocation via `revoke-self`/accessor as with service tokens. Tests should verify the **absence of equivalent lifecycle revocation** rather than trying a revoke command and relying solely on one HTTP status code. With batch tokens, short TTLs and least-privilege permissions are two essential risk-reduction layers.

## 6. HTTP APIs related to token lifecycle

The APIs below are commonly used to inspect service tokens. All examples assume TLS is verified and the token is injected into headers securely by the workload.

| API | Method | Purpose | Notes |
|---|---|---|---|
| `/v1/auth/token/lookup-self` | `GET` | Look up metadata of the current token | Useful for service tokens; never log tokens or sensitive responses |
| `/v1/auth/token/renew-self` | `POST` | Request renewal of the current token | Meaningful only for renewable service tokens |
| `/v1/auth/token/revoke-self` | `POST` | Revoke the current service token | Destructive session action; use in controlled scenarios only |
| `/v1/auth/token/lookup-accessor` | `POST` | Look up via accessor | Requires accessor + appropriate permissions; not for individual batch token management |
| `/v1/auth/token/revoke-accessor` | `POST` | Revoke a token via accessor | Applies to service tokens when permitted |
| `/<secret-mount>/data/<key>` | `GET` | Read KV v2 data | Success depends on ACL, does not imply the token is renewable |

HTTP `renew-self` example for a service token:

```http
POST /v1/auth/token/renew-self
X-Vault-Token: <SERVICE_TOKEN>
Content-Type: application/json

{"increment": "5m"}
```

`increment` is a renewal **request**, not a guarantee that Vault adds exactly 5 minutes. The actual TTL is bounded by token, role, auth mount, and system settings. After a successful renewal, inspect the new lifetime from the response or a lookup; do not guess based on request success counts.

`revoke-self` example:

```http
POST /v1/auth/token/revoke-self
X-Vault-Token: <SERVICE_TOKEN>
```

Self-revoking the token currently used by `VaultTemplate` causes subsequent requests to fail unless the application has a **mechanism to acquire a new token**. Child tokens/leases may suffer cascading revocation depending on how they were issued and linked; verify relationships before revoking a parent token.

## 7. How Spring Vault manages tokens in a session

In Spring Vault, `VaultTemplate` needs a `SessionManager` to supply a token for each request. Common components:

- `ClientAuthentication`: how a token is obtained, such as `AppRoleAuthentication`, Kubernetes authentication, `ClientCertificateAuthentication`, or `TokenAuthentication`.
- `SimpleSessionManager`: a simple way to fetch/cache a token for requests; does not implement full renewal and revocation cycles.
- `LifecycleAwareSessionManager`: higher-level token lifecycle management, including renewal/re-login behavior appropriate for `ClientAuthentication` and token attributes; verify the configuration/version in use.
- `VaultTemplate`: calls data APIs using the token from the session, without itself deciding whether a service or batch token is issued.

**The token type issued by Vault determines which lifecycle operations Vault allows.** Even if an application instantiates `LifecycleAwareSessionManager`, it cannot make a batch token renewable. When a token cannot be renewed, recovery requires **re-authenticating or receiving another token**; this only works if the workload still holds valid credentials and the session/application is configured to obtain a new token.

### 7.1. Java example reading KV v2 via an injected token

To illustrate the independence of **data permissions** and **token type**, the following example uses a Spring-configured `VaultTemplate`. The token can be either service or batch as long as the session uses a valid token permitted to read that key:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class TokenLabKvReader {

    private final VaultTemplate vaultTemplate;

    public TokenLabKvReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String readFeature() {
        VaultResponse response =
                vaultTemplate.read("kv-lab/data/app/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("KV data is missing");
        }

        // For KV v2, response.data contains a "data" key holding the payload map.
        Object raw = response.getData().get("data");
        if (!(raw instanceof Map<?, ?> payload)) {
            throw new IllegalStateException("Invalid KV v2 payload");
        }

        Object value = payload.get("feature");
        if (!(value instanceof String feature)) {
            throw new IllegalStateException("Feature missing");
        }

        return feature;
    }
}
```

Spring Vault configuration will supply `VaultTemplate` and a session matching the selected auth method. The example avoids putting tokens in source code or logs, does not manually trigger renewal, and does not assume the secret engine creates leases. For real business code, you can choose `opsForVersionedKeyValue(...)` to use the higher-level KV v2 API.

### 7.2. `TokenAuthentication` using a pre-issued token

A workload may receive a **static Vault token** externally. The corresponding Spring Vault setup uses `TokenAuthentication`:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;

public ClientAuthentication clientAuthentication() {
    String token = System.getenv("VAULT_TOKEN");
    if (token == null || token.isBlank()) {
        throw new IllegalStateException("VAULT_TOKEN is not provided");
    }
    return new TokenAuthentication(token);
}
```

`TokenAuthentication` **is not a login method for obtaining a fresh token from Vault**; it returns the existing token supplied to the application. If that token is a **batch token** whose TTL expires, without AppRole/Kubernetes/cert credentials the session cannot "re-login" on its own to create a replacement token. If it is a renewable service token, renewal still depends on the session manager, token policies, and Vault caps.

Therefore, for long-running applications, prefer **workload auth** with a well-designed re-login mechanism instead of assuming a `VAULT_TOKEN` environment variable stays valid forever. Changing an environment variable or token file **does not automatically update** an already constructed `TokenAuthentication` instance.

### 7.3. Running with AppRole, Kubernetes, or cert auth

When a workload logs in via a real auth method, Vault determines the token type from the role/mount configuration. Some roles support a `token_type` option to request service or batch tokens. Check the **specific auth method and Vault version** when selecting token types; do not assume all roles support the same set of options.

For applications using `LifecycleAwareSessionManager`, explicitly verify:

1. Whether the returned token is `service` or `batch`.
2. Whether it has `renewable=true`.
3. Near TTL expiration, whether the session renews or must re-login.
4. At re-login time, whether bootstrap credentials are still valid (AppRole SecretIDs may exhaust uses/TTL; Kubernetes JWTs or certificates may have rotated).
5. Whether in-flight and new requests use the right session token during transitions.

If you need **immediate targeted revocation of a specific session**, a batch token is not the right choice. If you only need short-lived API calls with a small TTL, the workload can easily acquire new tokens, and you do not use stateful token features, a batch token is worth considering.

## 8. Designing integration tests: service vs. batch

Create token/secret fixtures in an isolated test Vault, never using a production root token. In CI, inject credentials in memory or via a secure secret provider; **never print `client_token`, secret payloads, token accessors, or Authorization headers** into logs.

| Test ID | Condition | Expected verification |
|---|---|---|
| S1 | Service token has `read` on `kv-lab/data/app/config` | `VaultTemplate` reads KV v2 successfully |
| S2 | Service token `renewable=true`, valid and within TTL limits | `renew-self` is accepted and the token stays usable |
| S3 | Service token is non-renewable or hit its limit | Renewal is rejected; workload must re-authenticate |
| S4 | Revoke test service token via `revoke-self` / valid accessor | Requests using the old token fail after revocation |
| B1 | Batch token has the same `read` policy | `VaultTemplate` reads KV v2 successfully within TTL |
| B2 | Batch token enters the renewal path | Cannot renew; requires a new token |
| B3 | Batch token exceeds TTL | Requests are rejected; re-login/new token restores access |
| B4 | Attempt management via batch token accessor | No service-token accessor exists for individual lookup/revoke |
| A1 | Token has KV read permission but no Transit permission | KV read succeeds; `transit/decrypt` is denied |
| A2 | Authenticated token whose policy lacks `read` on KV | KV read returns 403, distinct from expired token error |
| L1 | Workload rotates login credential while session caches old token | KV may still succeed; not proof that re-login happened |
| L2 | Vault returns 5xx, timeout, or TLS error during renewal/re-login | Distinguish infra errors from token rejection; bounded retries |

TTL tests can be slow and flaky if they just `sleep` waiting for expiry. Instead:

- Use short token TTLs **that are still large enough** so requests do not expire mid-step; when testing expiry, use bounded waits or test-controlled clocks/fixtures.
- Separate renewal, revocation, expiration, and ACL tests into independent cases, each owning its own token/role.
- Read auth/token metadata from an appropriately authorized side; never include sensitive data in assertion messages.
- Verify **an actual request after the change**, because a successful prior call does not prove the current session is still valid.

### 8.1. Verifying KV permissions with Spring Test

With JUnit 5 and Spring Test (`@SpringBootTest` or `@SpringJUnitConfig`), build a context containing `TokenLabKvReader` and `VaultTemplate`, then verify `assertEquals("demo", reader.readFeature())`. Run two separate passes injecting `VAULT_TOKEN` for a **service** token and a **batch** token with identical policies; keep tokens out of test reports. Renewal and revocation tests should be independent tests using dedicated fixtures.

### 8.2. Fault-tolerance testing for long-running sessions

Suppose an application processes a job lasting longer than the batch token TTL. The test should start from valid login credentials, acquire batch token 1, wait/drive it past TTL expiration, and verify:

- Requests using token 1 are rejected by Vault.
- The system actually re-logs in to receive a **different token**.
- New requests succeed with token 2, provided credentials and policies remain valid.
- Backoff limits and error reporting work when the auth backend is unreachable; no infinite login loop.
- Neither old nor new tokens appear in logged metrics, traces, or exceptions.

For **service tokens**, the corresponding tests cover proactive renewal, re-login when renewal hits its limit, mid-session revocation, and safe session transitions. Never rely on a single successful KV read to claim renewal was tested.

## 9. Choosing token type by operational requirements

| Scenario | Suitable type to consider | Reason |
|---|---|---|
| Long-running Java API server needing renewal and incident revocation | **Service token** | Supports renewal, revocation, accessors, and tracking |
| Short-lived, high-volume workers/jobs that easily fetch fresh tokens | **Batch token** | Lightweight, reduces token state stored in Vault |
| System requiring immediate kill of a single leaked token | **Service token** | Supports targeted revocation |
| Use case needing child token tracking or complex token lifecycles | **Service token** | Supports token trees and stateful operations |
| Task reading a single KV secret for a few minutes | **Batch token** may fit | If ACLs and re-issuance mechanisms meet requirements |
| App needing dynamic secrets/lease renewal or complex PKI lifecycles | **Evaluate per engine**, usually prefer service | Must verify lease/token support and revocation semantics |
| Service calling Transit `encrypt`/`decrypt` continuously | Depends on TTL, re-issuance, revocation needs | Transit permissions come from policy; token type governs lifecycle |

There is no universal rule that "batch is always better" or "every Java workload must use service tokens." Choose based on runtime duration, kill/revoke requirements, credential source for re-login, token creation cost, observability, and secret engine characteristics.

### 9.1. Protecting tokens in real systems

A token is a **bearer credential**: anyone holding a valid token can perform whatever its policies allow. Therefore:

- Use TLS, verify CA/hostname, and avoid passing tokens in URLs or logs.
- Never hardcode tokens in Java/YAML under version control; never save CLI output containing tokens into artifacts.
- Apply **least-privilege** policies and appropriate TTLs; batch tokens usually need short TTLs because they are hard to revoke individually.
- Design rotation/re-auth for the workload's bootstrap credentials, not just the issued token.
- Grant `auth/token/lookup*`, `renew*`, and `revoke*` permissions strictly within required operational scope.
- Monitor token lifetimes and 403/5xx errors without storing raw tokens/accessors in logs or metrics.
- If a token leak is detected, respond according to token capabilities: service tokens can be revoked; batch tokens require minimizing exposure via short TTLs, narrow policies, and issuer-side controls.

## 10. Common errors and root-cause troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| `renew-self` fails | Batch token, non-renewable service token, expired, or hit TTL cap | Check token type, `renewable`, TTL config; re-login when needed |
| `revoke-self` unsupported on current token | Batch token has no individual revocation record | Do not rely on per-token revoke; use short TTLs or switch to service tokens if required |
| New token works, yet KV returns 403 | Policy lacks `read` or ACL path is wrong | Inspect `kv-lab/data/app/config`, token policies, and namespace |
| Old token still reads KV after rotating AppRole/cert credentials | Session's cached token has not expired yet | Check fresh login requests and session replacement behavior |
| Service token revoked, yet requests retry infinitely | Invalid-token errors are not distinguished from network errors | Classify 403 vs. 5xx, bounded re-login if credentials exist; fail fast on misconfig |
| Batch token expires mid-job | Job outlives TTL with no new-token issuance path | Design re-login at safe checkpoints or use a service token |
| Token renewal succeeds, yet dynamic secret expired | Token TTL differs from lease TTL | Manage token lifecycle and lease lifecycle independently |
| Batch token lookup lacks an accessor | Batch tokens do not create token store records | Do not depend on accessors for batch tokens |
| Logs contain tokens from CLI or login responses | Tool/app prints raw auth response | Redact sensitive fields, rotate test fixtures, and treat as credential exposure |

When investigating errors in Java, identify which endpoint is failing: **login**, **token renewal/revocation**, or **secret engine API**. The same HTTP status can have multiple causes; combine token type, TTL, ACLs, and sanitized error details.

## 11. Self-check questions

**Question 1.** A batch token has 2 minutes of TTL left and reads KV v2 successfully. Can `auth/token/renew-self` be used to extend its lifetime to 30 minutes?

**Answer:** No. Batch tokens do not support renewal. The workload must obtain a new token via an authentication/issuance flow designed for it.

**Question 2.** A service token has `renewable=false`. Can it be renewed merely because it is a service token?

**Answer:** No. The service token type supports the renewal mechanism, but the **specific token** must also be renewable, valid, and within TTL limits.

**Question 3.** A workload holds service token T1. The AppRole SecretID is rotated, yet `VaultTemplate.read` still succeeds. Does that prove T2 has been issued?

**Answer:** Not yet. The session may still be using T1. You must observe a fresh login using the current credential and requests executing with the token issued from that login.

**Question 4.** If you must immediately revoke a single compromised token, which type should be preferred?

**Answer:** Service token, because it supports revocation by token/accessor. Do not design individual batch token revocation the same way.

## 12. References and next practice steps

- [HashiCorp Vault: Tokens – Service and batch tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault: Token auth method](https://developer.hashicorp.com/vault/docs/auth/token)
- [HashiCorp Vault API: Token](https://developer.hashicorp.com/vault/api-docs/auth/token)
- [HashiCorp Vault: Lease, renew and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [Spring Vault Reference: Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault Reference: Session management](https://docs.spring.io/spring-vault/reference/vault/session-management.html)

**Key takeaway:** service tokens fit sessions requiring lifecycle management via renewal/revocation and the token store; batch tokens fit short-lived, high-volume issuance with minimal state. In **Spring Vault**, `VaultTemplate` simply uses whatever token `SessionManager` provides: renewal, re-login, and revocation must be designed around the **token type Vault actually issues**, together with ACLs and secret engine lease lifecycles.
