# CubbyholeAuthentication and Initial Tokens Used to Obtain Another Token

A Java application running with **Spring Vault** needs a way to obtain its **first Vault token** in order to call `VaultTemplate`. When you do not want to hand an operational token directly to an application server, a deployment system can deliver only a **short-lived initial token**. The application uses this token to retrieve a **second token** from HashiCorp Vault and then uses the second token to read KV secrets, invoke Transit encryption, or issue PKI certificates according to granted permissions.

Spring Vault provides `CubbyholeAuthentication` for this kind of handoff. It is a `ClientAuthentication` implementation built around Vault tokens and **cubbyhole**, a private storage area attached to each Vault token. There are **two ways** to obtain the target token:

1. Use a single-use **response-wrapping token** to **unwrap** a response containing the target token.
2. Use a **bootstrap token** to read a path inside that token's own cubbyhole where the target token has been stored.

The key takeaway for the **Certificates and Accounts** chapter is understanding **which token is used for initialization, which token is used at runtime, which expires first**, and how the token issuance mechanism affects restarts, renewal/re-login, and incident response when credentials are leaked. This also connects across the full **SPRING_VAULT** curriculum: workload authentication, authorization policies, token/lease lifecycles, error handling, monitoring, and integration testing.

## 1. Objectives

After this lesson, you can:

- Explain the roles of `CubbyholeAuthentication`, `CubbyholeAuthenticationOptions`, `VaultToken`, and `SessionManager`.
- Distinguish **bootstrap tokens**, **wrapping tokens**, **runtime/login tokens**, and **token accessors**.
- Generate a response-wrapped token issuance payload, deliver the wrapping token to Spring Vault, and consume it exactly once.
- Understand stored-token mode at `cubbyhole/token`, as opposed to response wrapping.
- Configure token lifecycles and identify situations where re-login is impossible after the bootstrap token is consumed.
- Build least-privilege policies, testing workflows, monitoring, and troubleshooting procedures.

## 2. Foundational Concepts

### 2.1. Vault Tokens and Cubbyhole

A Vault token is a credential that authorizes calls to endpoints permitted by the token's **ACL policies**. It may have a TTL, renewability, parent–child relationships, a usage limit, or be revoked.

The **Cubbyhole secrets engine** is a private storage space scoped to **each individual token**. Two different tokens cannot automatically see each other's data in cubbyhole. Data in cubbyhole is tied to the owning token's lifecycle; when that token is revoked or expires, its data becomes inaccessible. Never use cubbyhole as a shared KV database across workloads.

**Response wrapping** is a mechanism where Vault places a sensitive response inside the cubbyhole of a **short-lived, single-use wrapping token**, returning only the wrapping token to the requester. The recipient must **unwrap** it to retrieve the actual response.

### 2.2. Commonly Confused Terms

| Term | Who Holds It? | When Is It Used? | Permissions or Lifetime |
| --- | --- | --- | --- |
| **Bootstrap token** | Client at startup | Only to locate and retrieve the target token from Vault | Should have minimal permissions and short lifetime |
| **Response-wrapping token** | Delivery system passes to client | One call to `sys/wrapping/unwrap` | Special wrapping token, separate TTL, **single-use** |
| **Runtime/login token** | Spring Vault after completing `login()` | Calling KV, Transit, PKI, and authorized APIs | TTL, renewability, and ACLs of the actual token |
| **Token accessor** | Operations tooling with proper permissions | Indirect lookup or revocation via accessor | **Not** a bearer token for directly reading secrets |
| **Secret lease** | Issued by Vault with dynamic secrets | Renewing/revoking dynamic secrets | Separate lifecycle from the Vault login token |

A bootstrap token in **wrapped** mode is a **wrapping token**. In **stored-token** mode, the bootstrap token is a regular Vault token granted access to **its own cubbyhole**. Both produce a second token, but their read mechanics and single-use semantics are **not the same**.

## 3. Two-Token Bootstrap Architecture Overview

```mermaid
flowchart LR
    O["Trusted provisioner"] -->|"Creates runtime token R"| V["HashiCorp Vault"]
    V -->|"Wraps R, issues wrapping token W"| O
    O -->|"Sends W over secure channel"| A["Java application"]
    A -->|"CubbyholeAuthentication: unwraps W"| V
    V -->|"Returns runtime token R"| A
    A -->|"VaultTemplate uses R"| S["KV / Transit / PKI"]
```

In this model:

- The **provisioner** has permission to issue tokens for workloads according to pre-designed policies. The provisioner does not need to pass the target token directly through the delivery pipeline.
- The **application** is handed a short-lived token `W` that must be consumed promptly before its TTL expires.
- **Vault** verifies the wrapping token has not been consumed, unwraps it exactly once, and returns the response containing runtime token `R`.
- **Spring Vault** uses `R` to establish its session; `VaultTemplate` receives `R` through the session manager.

This is a **safer token handoff pattern in certain architectures**, not an auth method that verifies AWS IAM, Kubernetes ServiceAccounts, or client certificates. Vault still requires an authorized party to mint and distribute the initial bootstrap token.

## 4. Approach 1: Obtaining a Token via Response Wrapping

### 4.1. Provisioner Creates a Wrapped Runtime Token

Suppose `payment-service` needs to read a secret at `secret/data/payment/runtime`. An administrator prepares the policy:

```hcl
# payment-runtime.hcl
path "secret/data/payment/runtime" {
  capabilities = ["read"]
}
```

In a test environment, a provisioner authorized to create tokens runs:

```bash
vault policy write payment-runtime payment-runtime.hcl

# Returns only wrapping token W; operational token R is inside the wrapped response.
vault token create \
  -policy=payment-runtime \
  -ttl=1h \
  -renewable=true \
  -wrap-ttl=5m \
  -format=json
```

Illustrative output with real token redacted:

```json
{
  "wrap_info": {
    "token": "<wrapping-token-W>",
    "ttl": 300,
    "creation_path": "auth/token/create",
    "creation_time": "2026-01-01T00:00:00Z"
  }
}
```

In this case:

- `-ttl=1h` belongs to **runtime token R** (actual limits may be bounded by policy/mount/max TTL).
- `-wrap-ttl=5m` belongs to **wrapping token W**: the application must receive and unwrap it within this short window.
- A successful unwrap of `W` returns the **token-creation response for R**; `W` is consumed and cannot be used a second time.
- `R`'s TTL starts when the token is **created in Vault**, not when the Java process calls `login()`.

**Separation of duties:** output containing `W` must travel only over an authenticated, protected channel with restricted readership. Never store it in Git, Docker images, tickets, CI logs, or environment variables shared across multiple workloads.

### 4.2. Spring Vault Uses W to Obtain R

In Spring Vault configuration, `CubbyholeAuthenticationOptions` accepts `W` as `initialToken` and calls `wrapped()` to select the unwrapping mechanism.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.CubbyholeAuthentication;
import org.springframework.vault.authentication.CubbyholeAuthenticationOptions;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.config.AbstractVaultConfiguration;

// Illustrative snippet inside a configuration class implementing Vault connection methods
// (such as vaultEndpoint()) per AbstractVaultConfiguration.
@Configuration
class VaultBootstrapAuthenticationConfig extends AbstractVaultConfiguration {

    @Override
    public ClientAuthentication clientAuthentication() {
        String wrappingToken = System.getenv("VAULT_WRAPPING_TOKEN");
        if (wrappingToken == null || wrappingToken.isBlank()) {
            throw new IllegalStateException("Missing VAULT_WRAPPING_TOKEN");
        }

        CubbyholeAuthenticationOptions options =
                CubbyholeAuthenticationOptions.builder()
                        .initialToken(VaultToken.of(wrappingToken))
                        .wrapped()
                        .build();

        return new CubbyholeAuthentication(options, vaultClient());
    }

    // Vault endpoint/TLS configuration methods must be added by the project.
}
```

`CubbyholeAuthentication` implements `ClientAuthentication`. When `login()` executes, it uses the initial token to **unwrap** and return the target token to Spring Vault's session manager. Spring Vault supports `wrapped()`, `initialToken(...)`, and the `CubbyholeAuthentication(options, vaultClient())` constructor per official documentation; verify signatures for your exact dependency version.

**Design note:** this illustrative class is not a standalone runnable app; it requires Vault endpoint configuration, TLS setup, and matching `spring-vault-core`/Spring dependencies. Never place real tokens inside `VaultToken.of("...")` in source code.

### 4.3. Underlying Vault API

Unwrapping should use the Vault-supported endpoint:

```http
POST /v1/sys/wrapping/unwrap
X-Vault-Token: <wrapping-token-W>
```

Vault uses `W` to fetch the response from cubbyhole and consumes the wrapping token. **Do not call `GET /v1/cubbyhole/response` directly** for response wrapping, as that legacy approach is discouraged in favor of `sys/wrapping/unwrap`, which performs proper validation and auditing.

Never pass `W` **simultaneously** in `X-Vault-Token` and in the JSON `token` field of the same unwrap request: Vault warns that doing so can consume the wrapping token without properly returning the data.

### 4.4. Checking Provenance Before Unwrapping

Response wrapping provides an additional tamper-detection mechanism:

1. If you expect `W` and the delivery pipeline fails to deliver it, treat it as an anomaly requiring investigation.
2. You can call `sys/wrapping/lookup` to inspect creation time, remaining TTL, and **`creation_path`** without unwrapping.
3. Compare `creation_path` against the expected endpoint—for example `auth/token/create`—to avoid accepting a response wrapped by an unexpected source.
4. Only after verifying provenance should you unwrap once; if the token is already consumed or expired, never ignore the error.

Example:

```bash
# Do not record real wrapping tokens in shell command history.
# VAULT_WRAPPING_TOKEN is delivered by the distribution system over a trusted channel.
VAULT_TOKEN="$VAULT_WRAPPING_TOKEN" vault write -force sys/wrapping/lookup
```

The CLI lookup example above only illustrates inspecting an existing token; request syntax may vary by CLI/Vault version. **Do not run `unwrap` outside the application and then pass the same `W` to Spring Vault**: a wrapping token is single-use.

## 5. Approach 2: Bootstrap Token Reads a Token Stored in Cubbyhole

`CubbyholeAuthentication` also has a **stored-token** mode. The provisioner creates:

- Token **B**: a regular, short-lived/use-limited bootstrap token.
- Token **R**: a runtime token with the required policies.
- Writes a record `{"token":"<runtime-token-R>"}` into **B's cubbyhole** at `cubbyhole/token`.

Once the Java process holds `B`, it can read `cubbyhole/token` using `B` to retrieve `R`:

```mermaid
sequenceDiagram
    participant P as Provisioner
    participant V as Vault
    participant A as Spring Vault
    P->>V: Create runtime token R
    P->>V: Create bootstrap token B
    P->>V: Write token=R at cubbyhole/token using B
    P-->>A: Deliver B over secure channel
    A->>V: GET cubbyhole/token (X-Vault-Token: B)
    V-->>A: data.token = R
    A->>V: Use R to read secrets
```

Key point: **the cubbyhole belongs to token B**, so the provisioner must write using `B` itself (or an equivalent Vault workflow). You cannot write the record with an admin token `P` and expect `B` to see it automatically because every token has an isolated cubbyhole.

### 5.1. Lab Command Example

Official documentation illustrates an orphan bootstrap token with no default policy, a small use limit, and a pre-created runtime token:

```bash
# Run in a test environment using a token-issuing account.
vault token create -policy=payment-runtime -ttl=1h
vault token create -orphan -no-default-policy -policy=none -ttl=10m -use-limit=3

# After issuing B and R, switch to token B's context to write:
# VAULT_TOKEN=<bootstrap-token-B> vault write cubbyhole/token token=<runtime-token-R>
```

**This describes the provisioning workflow, not a production script**: the last line uses placeholders, and real token values must never be passed as command-line arguments where history or process inspection can expose them. A real provisioner should use a secure client API/secret channel, bound TTL/use-limit, and record audit events. The use limit on `B` must cover both the **setup write** and the **token read** (plus any lookup), never set so low that the application exhausts uses before retrieving `R`.

### 5.2. Spring Vault Reading the Cubbyhole Path

Once `B` has been issued:

```java
CubbyholeAuthenticationOptions options =
        CubbyholeAuthenticationOptions.builder()
                .initialToken(VaultToken.of(bootstrapToken))
                .path("cubbyhole/token")
                .build();

ClientAuthentication authentication =
        new CubbyholeAuthentication(options, vaultClient);
```

Here `bootstrapToken` and `vaultClient` are application variables supplied via configuration/DI, not global API names. **Do not call `wrapped()`** in this mode; Spring Vault extracts the token from the `data.token` response field rather than unwrapping a wrapped response.

### 5.3. Comparing the Two Token Retrieval Approaches

| Attribute | **Response wrapping** | **Stored token in cubbyhole** |
| --- | --- | --- |
| Initial token | `W`: single-use wrapping token | `B`: Vault token owning its cubbyhole |
| Spring options | `.initialToken(W).wrapped()` | `.initialToken(B).path("cubbyhole/token")` |
| API route | `POST sys/wrapping/unwrap` | Read `cubbyhole/token` |
| Retrieved data | Original response of token creation, containing R | `token` field stored by provisioner, containing R |
| Reusing initial token | No: successful unwrap **consumes W** | Depends on B's TTL, use-limit, permissions, and lifecycle |
| Security properties | Single-use, short TTL, `creation_path` check | Cubbyhole isolated to token B; provisioner manages data inside |
| Best fit | Single-use token distribution for app boot | Bootstrap token with custom storage flow and read-count control |

These two styles **should not be mixed**. A wrapping token produced by `vault token create -wrap-ttl=...` is not a bootstrap token pre-populated with an arbitrary `cubbyhole/token` field.

## 6. Spring Cloud Vault Config: CUBBYHOLE Mode

When a project uses **Spring Cloud Vault**, you can select this authentication mode via configuration:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: CUBBYHOLE
      token: "<securely-injected-wrapping-token-W>"
```

This is a **structural example**; the token is a placeholder and must be injected at runtime from a trusted distribution system. Spring Cloud Vault uses **response wrapping** mode for `CUBBYHOLE`. If you need **stored-token** mode with a custom path, configure Spring Vault's `ClientAuthentication` using `CubbyholeAuthenticationOptions.path(...)`.

The `spring.cloud.vault.token` value here is the **initial token W**, **not** the operational token R; once Spring Cloud Vault unwraps successfully, subsequent Vault requests use R.

Do not confuse `authentication: TOKEN` (using an existing token directly) with `authentication: CUBBYHOLE` (exchanging an initial token for another token).

## 7. Integrating with VaultTemplate and Least-Privilege Policies

`CubbyholeAuthentication` only solves how to obtain **operational token R**; permission to call secrets engines depends on R's policies:

```hcl
path "secret/data/payment/runtime" {
  capabilities = ["read"]
}

path "transit/encrypt/payment-key" {
  capabilities = ["update"]
}

# If the workload must also request PKI certs, grant only the specific issue role:
# path "pki/issue/payment-service" { capabilities = ["update"] }
```

Never grant `root` or `sudo` to a runtime token just to read one secret. Likewise, there is no need to grant the wrapping token permissions on `secret/data/...`, `transit/...`, or `pki/...`: the wrapping token's job is **unwrapping**, not business operations.

Example Java service once Spring Vault has configured its session:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.support.VaultResponse;

public final class PaymentSecrets {
    private final VaultOperations vault;

    public PaymentSecrets(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse currentRuntimeConfig() {
        return vault.opsForKeyValue(
                "secret",
                VaultKeyValueOperationsSupport.KeyValueBackend.KV_2)
                .get("payment/runtime");
    }
}
```

`VaultTemplate`/`VaultOperations` executes requests with **token R held by the session manager**, never sending W or B directly to read KV. The `VaultResponse` result may contain secrets; avoid printing the response in logs.

## 8. TTL, Self-Lookup, Renewal, and Re-Login

### 8.1. Two Independent TTL Clocks

Suppose the provisioner creates token R at 09:00 with a 60-minute TTL and wraps the response in W with a 5-minute TTL:

| Time | W | R |
| --- | --- | --- |
| 09:00 | Newly created, 5 minutes left | Newly created, ~60 minutes left |
| 09:04 | Nearly expired, not yet unwrapped | 4 minutes of R's TTL already elapsed |
| 09:04:30 | Unwrap succeeds, W consumed | ~55 minutes 30 seconds left, barring other limits |
| 09:05 | W no longer valid | R remains usable per its own TTL/policies |

**Unwrapping does not reset token R's TTL.** If the application starts just as W expires, unwrapping may fail even though R still had TTL left. If R already expired before being unwrapped, a successful unwrap alone does not make R valid again.

### 8.2. Spring Vault Needs to Know R's Remaining TTL

A token retrieved from cubbyhole does not necessarily include complete `ttl`/`renewable` metadata. `CubbyholeAuthentication` supports **self-lookup** on the target token to determine remaining lifetime and renewability (`selfLookup(boolean)` builder option, enabled by default). Because token TTLs start counting **at creation time**, self-lookup avoids miscalculating remaining time spent inside wrapping or transit.

Do not arbitrarily disable `selfLookup` just to silence a permission error, as the session manager may then lack the information needed to renew properly. For tokens without a TTL, Spring Vault follows specific lookup behavior; verify the token type and metadata returned by Vault.

### 8.3. LifecycleAwareSessionManager and One-Time Bootstrapping

Spring Vault's `LifecycleAwareSessionManager` can **renew R** if R is renewable and policies/limits allow it. When R expires or can no longer be renewed, the session manager may call `ClientAuthentication.login()` again.

Here lies the main risk of **wrapped-token mode**: if `CubbyholeAuthentication.login()` is called again with the previously unwrapped W, Vault rejects it because **W is single-use**. Therefore:

- Design timely delivery of a **fresh W** when re-bootstrapping is required; this may entail an app restart or a deliberate mechanism to reload a new bootstrap credential.
- Choose TTL/max TTL/renewability for R suited to the workload lifetime, without turning R into an infinitely lived token just to avoid re-login.
- Or choose an auth method better suited to long-lived workloads (Kubernetes, AppRole, AWS IAM, certificate...) that can **mint fresh tokens using a credential with its own managed lifecycle**.
- Never retry unwrapping the same W indefinitely once it is consumed or expired.

```mermaid
flowchart TD
    A["Spring Vault is using token R"] --> B{"Is R still valid?"}
    B -- Yes --> C["VaultTemplate continues working"]
    B -- Nearing expiry --> D{"Is R renewable?"}
    D -- Yes --> E["Renew R per policy"] --> C
    D -- No --> F["Re-login required"]
    F --> G{"Valid new bootstrap token available?"}
    G -- Yes --> H["Unwrap new W, obtain new R"] --> C
    G -- No --> I["Alert; reissue W via secure channel"]
```

Note: the diagram above is an **operational strategy**. Replacing W at runtime depends on how the application configures `ClientAuthentication`; Spring Vault does not automatically call a provisioner to create a new wrapping token.

### 8.4. Independence from Secret Leases

Runtime token R is used to call Vault. When Vault issues **dynamic database credentials** or a **PKI certificate**, the response may carry its **own lease** (with TTL/renew/revoke governed by the secrets engine). Renewing **R** does not automatically renew every **lease** for dynamic secrets. These are two separate lifecycles to track independently.

## 9. Provisioning Workflow and Provenance Verification

A sound deployment workflow:

1. The **provisioner** identifies the exact workload, policy, token TTL, and target identity/environment.
2. Create runtime token R with least-privilege ACLs, wrap the response immediately at Vault, and transfer only **W**.
3. Bind W to a single specific **boot event**; set its TTL long enough for delivery transit yet shorter than R's normal lifetime.
4. The recipient verifies **W is present, unexpired, and has the expected `creation_path`**. Any wrapper from `sys/wrapping/wrap` or an unexpected path must be scrutinized.
5. Spring Vault unwraps W, receives R, and establishes the session without leaking R into logs.
6. Revoke tokens per procedure when a deployment ends or an incident occurs. Retaining `wrapped_accessor` can help operations without exposing R's token ID.

Do not rely solely on W being single-use to guarantee delivery integrity: an attacker who intercepts W before the application can unwrap it first, causing the application to fail afterward. **Detecting an already-consumed unwrap error** is a signal requiring investigation.

## 10. Common Errors and Remediation

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `login()` reports invalid unwrap token | W was already used once or its TTL expired | Check `sys/wrapping/lookup`, creation time, and audits; request new W, investigate if pre-consumed |
| App restart with same W fails | Single-use W was consumed during the previous boot | Provision a **new** bootstrap token for the new boot |
| W is unexpired, but response is unexpected | Provisioner wrapped the wrong endpoint or payload | Check `creation_path` before unwrapping and fix provisioner config |
| Self-lookup of R fails | R was revoked/expired or lacks lookup permission | Check TTL/revocation, token creation method, and `selfLookup` config |
| Token R gets 403 reading KV | R's policy lacks `read` on the exact KV v2 `data/` path | Fix R's ACLs; do not expand W's permissions |
| `VaultTemplate` fails after several hours | R hit max TTL, cannot renew, and no new W exists | Design rotation/re-bootstrapping and improve session monitoring |
| Stored mode fails to read `cubbyhole/token` | Written by a different token, or B hit TTL/use-limit | Verify the token **owning** the cubbyhole and remaining use count |
| Stored mode receives response missing `token` | Provisioner wrote wrong schema/path | Rewrite the `token` field accurately in B's cubbyhole |
| Differences between local and production | Different Vault URL/TLS, namespace, policy, or Spring Vault version | Check environment config, request path, and library versions |
| W leaked in CI logs | Bootstrap token printed by provisioning job | Halt rollout, revoke/rotate tokens, audit logs, and remove leak source |

### Inspecting Without Exposing Tokens

- Log at the level of **error type, endpoint, request ID, timestamp, and status**; never log `X-Vault-Token` values or JSON containing secrets.
- Track counts of **unwrap successes/failures**, **token renewal failures**, remaining TTL, **re-bootstrap** events, and KV 403 errors.
- Distinguish HTTP errors on **unwrap**, **self-lookup of R**, and **R's ACLs**; all three have different root causes and permissions.
- Vault audit logs are valuable for finding token accessors, creation paths, and operation timestamps, though audit logs themselves require access control.

## 11. Integration Testing

Run the following scenarios in a **Vault test environment** with test tokens, least-privilege policies, and non-sensitive secrets. You can use Vault dev mode to learn the API, but never use dev mode for production.

| Case | Setup / Action | Expected Outcome |
| --- | --- | --- |
| 1. Successful wrapped boot | Create R, wrap to get W, start Spring Vault with W | `login()` retrieves R, `VaultTemplate` reads expected KV |
| 2. Single-use wrapped token | Unwrap W successfully, then retry W | Second request is rejected |
| 3. Wrapped TTL expired | Hold W past its TTL | Cannot unwrap; new W required |
| 4. Unexpected `creation_path` | Use W from another endpoint | Lookup detects out-of-policy path before unwrap |
| 5. Runtime token lacks ACL | R lacks `read` on KV v2 | Login may still succeed, KV request is denied |
| 6. R's TTL runs from creation | Wait a few minutes before unwrapping | R's remaining TTL is lower than initial TTL |
| 7. Renew R | R is renewable and eligible | Session renews successfully without needing new W |
| 8. Re-login after max TTL | R can no longer renew, only consumed W remains | New login fails; fresh bootstrap required |
| 9. Restart with same W | Boot app again using old W | Cannot unwrap again |
| 10. Stored-token boot | B owns `cubbyhole/token` containing R | `path("cubbyhole/token")` reads R successfully |
| 11. Stored-token wrong owner | Write token via B1's cubbyhole, read via B2 | B2 cannot see B1's data |
| 12. Stored-token use limit | B has tight TTL/use-limit | Once limit is exceeded, read fails; do not reuse exhausted B |
| 13. Token R revoked | Revoke R after login | Requests using R fail even though W was previously valid |

In every test, verify **which token is used on each request**, TTL/renewability status, permissions, and unwrap counts. Tests for replay and expired tokens must be isolated so they do not consume tokens needed by other test cases.

## 12. Architectural Choices to Consider

| Scenario | Suitable Approach | Accompanying Conditions |
| --- | --- | --- |
| Deliver token to a new deployment, single boot | `CubbyholeAuthentication` with W from response wrapping | Requires a provisioner and trusted token delivery channel |
| Read token R from B's private cubbyhole | Stored-token mode | Provisioner writes using B and manages TTL/use-limit |
| Long-lived application needing repeated automatic re-logins | Kubernetes/AppRole/IAM/cert auth per environment | Auth mechanism can mint fresh tokens when old ones expire |
| Operational token already available externally and renewable | `TokenAuthentication` | No two-token bootstrap needed |
| Deliver another secret via response wrapping | HTTP `sys/wrapping/unwrap` or suitable API | `CubbyholeAuthentication` is for **obtaining a login token**, not arbitrary payloads |

Do not confuse **token handoff via cubbyhole** with **user account authentication**: `CubbyholeAuthentication` is a **secure introduction** pattern built on an existing token. Final security depends on the token issuer, the W/B delivery channel, R's policies, and session lifecycle handling.

## 13. Self-Check Questions

1. If the client receives only W, which token is used in `VaultTemplate.opsForKeyValue(...)` calls after login?
2. Why can W not be used a second time after an application restart?
3. In stored-token mode, why can B2 not read `cubbyhole/token` that the provisioner wrote using B1?
4. With W TTL of 5 minutes and R TTL of 1 hour, does unwrapping at minute 4 give R a fresh full hour?
5. When R reaches its terminal TTL, can `LifecycleAwareSessionManager` automatically create a new W?
6. How does `wrapped_accessor` differ from the token ID used for Vault requests?
7. If unwrap succeeds yet reading a KV secret returns 403, should you update the policy of W or R?

**Key point to remember:** `CubbyholeAuthentication` takes an **initial token** to obtain a **second Vault token**. `wrapped()` mode consumes a **single-use wrapping token**; `path(...)` mode reads **`data.token` in the bootstrap token's cubbyhole**. After bootstrapping, the application lives on target token R and its own TTL/renewability/ACL limits. Designing re-login and fresh W/B distribution is essential for safe operations.

## References

- [Spring Vault – Authentication Methods: Cubbyhole authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault – CubbyholeAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/CubbyholeAuthentication.html)
- [Spring Vault – CubbyholeAuthenticationOptions Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/CubbyholeAuthenticationOptions.html)
- [Spring Cloud Vault – Authentication Methods: CUBBYHOLE](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [HashiCorp Vault – Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault – HTTP API: sys/wrapping/unwrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap)
- [HashiCorp Vault – Cubbyhole secrets engine](https://developer.hashicorp.com/vault/docs/secrets/cubbyhole)
