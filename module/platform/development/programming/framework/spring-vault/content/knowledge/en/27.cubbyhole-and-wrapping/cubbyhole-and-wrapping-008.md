# Delivering Bootstrap Credentials Across Deployment Boundaries

> **Spring Vault — Cubbyhole and wrapping.** A newly deployed Java application must authenticate to HashiCorp Vault before fetching secrets, yet authenticating sometimes requires receiving a sensitive bootstrap credential. This lesson builds a mechanism to deliver that credential from CI/CD or an orchestrator to runtime using **Vault response wrapping**, verifying the token before opening it and integrating with Spring Vault. The goal is to avoid passing the **raw secret value** through intermediary systems, limit its usable window, and detect cases where the credential was intercepted and read early.

## 1. The Deployment Boundary Problem

Suppose an `orders-api` service is deployed into Kubernetes or onto a fresh VM. The service needs to read configuration from KV, use Transit to encrypt data, or request certificates from PKI. It must have a **Vault identity** suited to the workload and least-privilege policies.

There are three roles in the bootstrap flow:

| Role | What does it hold and what can it do? | What should it avoid? |
|---|---|---|
| **Issuer/provisioner**: CI/CD, deploy controller, operator | Authorized to create a bootstrap credential for the specific workload; can ask Vault to wrap the response | Putting SecretIDs, long-lived Vault tokens, or private keys into logs/pipeline artifacts |
| **Delivery channel**: manifest, orchestrator, temporary secret store, runner, deploy API | Delivers the **wrapping token** to the right target workload | Reading or decrypting the inner secret; storing tokens indefinitely |
| **Consumer**: `orders-api` at startup | Receives wrapping token, verifies metadata, unwraps **once**, uses credential to log into Vault | Treating the wrapping token as a long-lived app token; logging credentials |

In the AppRole example, `role_id` acts as the role identifier and `secret_id` acts as the additional authentication factor. `role_id` still needs a controlled delivery channel; `secret_id` should be protected even more strictly. After unwrapping `secret_id`, the app combines it with `role_id` to log in at `auth/approle/login` and receives a **new client token** with its own policy/TTL.

When your platform already supports native identities such as Kubernetes auth, JWT/OIDC, or cloud IAM, evaluate using that identity directly to avoid distributing SecretIDs altogether. Response wrapping is most valuable when a bootstrap secret **must** traverse an intermediary system; it does not replace workload authentication design.

## 2. How Cubbyhole, Response Wrapping, and Application Tokens Differ

**Cubbyhole** is Vault's always-available secrets engine. Data written under `cubbyhole/` is **isolated per token**: token A cannot access token B's cubbyhole. When a token expires or is revoked, its associated cubbyhole ceases to exist. Cubbyhole entries do not carry per-key TTLs like a secret lease.

**Response wrapping** is Vault's mechanism using a *single-use wrapping token* with a short TTL to hold an entire original response. Vault stores the wrapped response in the temporary token's private cubbyhole and returns **wrap_info**, rather than returning the plaintext secret to the provisioner. The consumer uses that token to call `sys/wrapping/lookup`, then `sys/wrapping/unwrap`.

Comparing three easily confused artifacts:

| Component | Purpose | Lifecycle | Used to access KV/Transit/PKI? |
|---|---|---|---|
| **Wrapping token** | **Single-use** voucher to open a wrapped response | Independent TTL; invalidated after unwrap or expiry | **No**: never replaces the application's client token |
| **Inner credential** (e.g., AppRole SecretID) | Input to an authentication method | Governed by AppRole policy: TTL, usage count, other constraints | **Not directly**: must log in to obtain a client token |
| **Post-login client token** | Authenticates Spring Vault requests as the workload | TTL/renewability/max TTL and policies governed by Vault | **Yes**, within the workload's policy bounds |

**Wrapping token TTL differs from the credential's and client token's TTLs.** For instance, the wrapping token may live 5 minutes, the SecretID 30 minutes, and the client token 1 hour; these TTLs do not automatically synchronize. If a wrapping token expires before the consumer boots, your workflow must issue a fresh wrapped response rather than trying to reuse it.

## 3. Standard Flow: Create at Vault, Deliver via CI/CD, Open at Runtime

```mermaid
sequenceDiagram
    participant P as Provisioner / CI
    participant V as Vault
    participant D as Delivery channel
    participant A as Java orders-api
    P->>V: Generate AppRole SecretID + X-Vault-Wrap-TTL: 5m
    V->>V: Serialize response, store in temporary token's cubbyhole
    V-->>P: wrap_info.token, ttl, creation_path
    P->>D: Pass wrapping token (secret handling)
    D->>A: Deliver token to exact target workload identity
    A->>V: sys/wrapping/lookup(wrapping token)
    V-->>A: creation_path, creation_time, ttl
    A->>A: Verify exact origin and timing
    A->>V: sys/wrapping/unwrap(wrapping token)
    V-->>A: data.secret_id; wrapping token consumed
    A->>V: POST auth/approle/login(role_id, secret_id)
    V-->>A: client_token + lease/TTL/policies
    A->>V: VaultTemplate reads KV/Transit/PKI per policy
```

Separate the boundaries carefully:

1. **Provisioner privilege:** create SecretIDs for the specific application's AppRole. The provisioner **never needs to see the plaintext SecretID** when requesting wrapping directly from Vault.
2. **Delivery channel privilege:** transports the wrapping token string. Because this token is a **bearer credential**, anyone holding it can unwrap before the consumer; therefore still protect transport, storage, and recipient identity.
3. **Consumer privilege before login:** needs only secure communication with Vault and a valid wrapping token to unwrap. It has no KV/Transit/PKI access prior to AppRole login.
4. **Consumer privilege after login:** the Vault client token carries least-privilege application policies; the wrapper does not grant equivalent rights.

Response wrapping enables **early-use detection**; it does not by itself prevent every form of theft. If an attacker unwraps first, the token cannot be opened a second time; the consumer must alert and inspect audit logs. It does not guarantee safety if the receiving host is compromised or the secret leaks after unwrapping.

## 4. Step 1 — Provisioner Creates a Response-Wrapped SecretID

Assume an administrator configured AppRole `orders-api`, set the application policy, and allowed the provisioner to create SecretIDs for that role. The command below runs in an **authorized lab/CI environment** on the provisioner side:

```bash
export VAULT_ADDR="https://vault.example.internal"

# Provisioner's VAULT_TOKEN comes from workload identity / separate login.
# Requires permission only to create SecretID for the orders-api role.
vault write -wrap-ttl=5m -force \
  auth/approle/role/orders-api/secret-id
```

Illustrative output:

```text
Key                              Value
---                              -----
wrapping_token                   [opaque-single-use-token]
wrapping_accessor                [accessor-for-audit]
wrapping_token_ttl               5m
wrapping_token_creation_time     2026-11-25T10:00:00Z
wrapping_token_creation_path     auth/approle/role/orders-api/secret-id
```

**Crucial detail:** the output contains no plaintext `secret_id`. If the SecretID creation command omits `-wrap-ttl`, Vault may return the sensitive value directly to the provisioner. When Vault wraps matters: **wrapping directly at the source** carries different security guarantees than fetching plaintext first and calling `sys/wrapping/wrap`.

Over the HTTP API, the provisioner sends the same SecretID creation request with `X-Vault-Wrap-TTL: 5m`:

```http
POST /v1/auth/approle/role/orders-api/secret-id HTTP/1.1
Host: vault.example.internal
X-Vault-Token: <provisioner-token>
X-Vault-Wrap-TTL: 5m
Content-Type: application/json

{}
```

Wrapped response envelope:

```json
{
  "data": null,
  "wrap_info": {
    "token": "<opaque-single-use-token>",
    "ttl": 300,
    "creation_path": "auth/approle/role/orders-api/secret-id",
    "creation_time": "2026-11-25T10:00:00Z"
  }
}
```

The sample payload omits other HTTP response fields. Never write real tokens to logs. For audit/correlation, prefer request IDs and non-secret metadata; assess the sensitivity of `wrapping_accessor` under your organization's policy.

### Can Arbitrary Data Be Wrapped?

Yes. `POST /v1/sys/wrapping/wrap` combined with `X-Vault-Wrap-TTL` wraps caller-supplied JSON, for example:

```bash
curl --request POST \
  --header "X-Vault-Token: $PROVISIONER_TOKEN" \
  --header "X-Vault-Wrap-TTL: 2m" \
  --header "Content-Type: application/json" \
  --data '{"configRef":"orders-api/bootstrap/v2"}' \
  "$VAULT_ADDR/v1/sys/wrapping/wrap"
```

This is useful for **pre-existing data**, yet `creation_path` will be `sys/wrapping/wrap`, which does not prove the secret was issued directly by `auth/approle/role/orders-api/secret-id`. When proof of **credential origin** is required, wrap the **credential issuance response directly** and verify the exact creation path.

## 5. Step 2 — Deliver the Wrapping Token Across the Deployment Channel

A typical deployment flow looks like:

```mermaid
flowchart LR
    A["Vault auth/approle/.../secret-id"] -->|"Returns wrap token"| B["CI/CD provisioner"]
    B -->|"Passes token over controlled channel"| C["Orchestrator / Secret delivery"]
    C -->|"Grants only to target workload"| D["Java process (bootstrap)"]
    D -->|"lookup + single unwrap"| E["Vault"]
    E -->|"SecretID"| D
    D -->|"AppRole login"| E
    E -->|"Client token"| D
```

Delivery mechanisms may include encrypted orchestrator secrets with strict RBAC, a read-only projected volume for the target Pod, an mTLS channel between the provisioner and a bootstrap agent, or a Vault Agent setup configured to unwrap SecretIDs. All of these must enforce read access controls, auditing, bounded retention, and cleanup after consumption.

**Never treat a wrapping token as non-sensitive data:** to anyone holding it within its TTL, it is a key to open the secret. Avoid baking tokens into Docker images, Git, version-controlled manifests, URL query strings, build logs, or command-line arguments visible in process listings. If you must use an environment variable, restrict access to host process environments and scrub it after bootstrap; a temporary mounted file with minimal permissions is often easier to manage across its lifecycle.

Example delivery contract sent by CI over a secret channel to runtime:

```json
{
  "target_workload": "orders-api",
  "expected_creation_path": "auth/approle/role/orders-api/secret-id",
  "delivery_expires_at": "2026-11-25T10:05:00Z",
  "wrapping_token": "<single-use-token>"
}
```

This is an **application contract sample**, not a Vault API schema. `expected_creation_path` must be established in deployment/configuration **independently** of the token supplied by the sender; if the consumer trusts both the token and the claimed origin from the same untrusted actor, the check provides no security value.

A common practice is delivering `role_id` and the wrapped `secret_id` over **two separate channels** or contexts with distinct access controls. The channel delivering `role_id` must also be authenticated. Never write `role_id` alongside the wrapping token into a readable log.

## 6. Step 3 — Consumer Lookup, Verification, and Unwrap

### 6.1. Lookup Does Not Consume the Wrapping Token

Vault provides:

| Operation | HTTP | What is returned | Consumes token? |
|---|---|---|---|
| **Lookup** | `POST /v1/sys/wrapping/lookup` | `creation_path`, `creation_time`, `creation_ttl` | **No** |
| **Unwrap** | `POST /v1/sys/wrapping/unwrap` | Original response containing `secret_id` | **Yes**, single-use |
| **Rewrap** | `POST /v1/sys/wrapping/rewrap` | New wrapping token holding the original data | **Invalidates** old token |
| **Wrap** | `POST /v1/sys/wrapping/wrap` | New token holding caller-supplied JSON | Creates new token |

**Verify lookup checks before unwrapping**, at minimum:

1. The token is valid and neither unwrapped nor revoked; if lookup cannot find it, never bypass verification.
2. `creation_path` **matches strictly** `auth/approle/role/orders-api/secret-id` — do not just check the `auth/approle/` prefix.
3. Creation timestamp, issuance TTL, and elapsed time fit the allowed bootstrap window. Ensure clocks are NTP-synchronized.
4. A deployment/nonce/correlation record matches the right target workload in your orchestrator (this lives in your own control channel, not automatically inside the wrapping token).
5. The HTTPS/TLS channel points to the Vault cluster, namespace, and mount configured for that environment.

Operators practicing in a lab can run the CLI, **without printing real wrapping tokens into shell history**:

```bash
# VAULT_ADDR points to dev/test Vault.
# WRAP_TOKEN is loaded via secret input, never typed raw into the command.
vault write -format=json sys/wrapping/lookup token="$WRAP_TOKEN"
```

Abbreviated response:

```json
{
  "data": {
    "creation_path": "auth/approle/role/orders-api/secret-id",
    "creation_time": "2026-11-25T10:00:00Z",
    "creation_ttl": 300
  }
}
```

`lookup` is a **metadata** check; it does not return the SecretID. When lookup reports invalid, several causes are possible: expired token, already unwrapped, revoked, or wrong cluster/namespace. Treat it as an investigation signal, **not automatic proof of theft**.

### 6.2. Unwrap Must Pass the Token in Only One Place

Vault supports two HTTP forms:

**Method A — wrapping token in header, not repeated in body:**

```bash
curl --silent --show-error --fail-with-body \
  --header "X-Vault-Token: $WRAP_TOKEN" \
  --request POST \
  "$VAULT_ADDR/v1/sys/wrapping/unwrap"
```

**Method B — another Vault access token in header; wrapping token in body:**

```bash
curl --silent --show-error --fail-with-body \
  --header "X-Vault-Token: $AUTHORIZED_TOKEN" \
  --header "Content-Type: application/json" \
  --request POST \
  --data "{\"token\":\"$WRAP_TOKEN\"}" \
  "$VAULT_ADDR/v1/sys/wrapping/unwrap"
```

**Never pass the same wrapping token in both the header and the body.** Vault warns this can consume the token without returning the payload. For bootstrapping without an existing client token, **Method A** is usually the most direct. You do not need a root token to unwrap a response when you hold a valid wrapping token.

In the CLI, the equivalent using the wrapping token as the active token:

```bash
VAULT_TOKEN="$WRAP_TOKEN" vault unwrap -format=json
```

Scope the `VAULT_TOKEN` variable strictly to that test command; do not simultaneously pass `vault unwrap "$WRAP_TOKEN"` as an argument, which supplies the token in both auth and parameter positions.

The original SecretID issuance response looks similar to:

```json
{
  "data": {
    "secret_id": "<secret-id-for-orders-api>",
    "secret_id_accessor": "<accessor>",
    "secret_id_ttl": 1800,
    "secret_id_num_uses": 1
  }
}
```

The TTL/use counts above are **illustrative only**; actual values come from the AppRole configuration. `secret_id` is sensitive data and should remain in memory for the shortest time possible. After a successful unwrap, the wrapping token has no further validity for another unwrap.

## 7. Spring Vault Integration: Reading Wrapped Responses in Java

Spring Vault provides `VaultOperations.opsForWrapping()` since **Spring Vault 2.1**, returning `VaultWrappingOperations`. Related operations:

```java
VaultWrappingOperations wrapping = vaultOperations.opsForWrapping();

WrappedMetadata metadata = wrapping.lookup(VaultToken.of(wrappingToken));
VaultResponse result = wrapping.read(VaultToken.of(wrappingToken));
WrappedMetadata rotated = wrapping.rewrap(VaultToken.of(wrappingToken));
WrappedMetadata issued = wrapping.wrap(body, Duration.ofMinutes(2));
```

These lines show **distinct operations**—never call `rewrap` after `read` on the same token, because `read` has already unwrapped and consumed it. `wrap(body, Duration)` wraps a new payload via `sys/wrapping/wrap`; to wrap the SecretID issuance response directly, the provisioner should call the AppRole endpoint with `X-Vault-Wrap-TTL`.

### 7.1. Java Consumer Example Verifying Origin Before Unwrapping

This example assumes the project has constructed a `VaultOperations` configured to call the cluster's wrapping API. **This is a bootstrap step** and does not require a pre-existing application client token; configure the bootstrap client so it does not attempt to read application secrets before logging in.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

public final class WrappedSecretIdBootstrap {

    private static final String EXPECTED_PATH =
            "auth/approle/role/orders-api/secret-id";

    private final VaultWrappingOperations wrapping;

    public WrappedSecretIdBootstrap(VaultOperations vaultOperations) {
        this.wrapping = vaultOperations.opsForWrapping();
    }

    /**
     * Call once only for a token received over a protected delivery channel.
     * The returned string is a real secret: NEVER log or serialize it.
     */
    public String unwrapSecretId(String wrappingToken) {
        Objects.requireNonNull(wrappingToken, "wrappingToken");
        VaultToken token = VaultToken.of(wrappingToken);

        // 1) Inspect metadata without consuming the token.
        WrappedMetadata metadata = wrapping.lookup(token);
        if (metadata == null) {
            throw new IllegalStateException(
                    "Wrapping token invalid, expired or already used");
        }

        // 2) Ensure provenance matches deployment contract.
        if (!EXPECTED_PATH.equals(metadata.getPath())) {
            throw new SecurityException(
                    "Unexpected wrapping creation path");
        }

        // 3) Check creation time and TTL (5 minutes per policy).
        Duration maxAge = Duration.ofMinutes(5);
        Instant now = Instant.now();
        if (metadata.getTtl().compareTo(maxAge) > 0
                || metadata.getCreationTime().isAfter(now.plusSeconds(30))
                || !now.isBefore(
                        metadata.getCreationTime().plus(metadata.getTtl()))) {
            throw new SecurityException("Invalid wrapping lifetime");
        }

        // 4) Unwrap once, after metadata is verified.
        VaultResponse response = wrapping.read(token);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Unwrap returned no data");
        }

        Map<String, Object> data = response.getData();
        Object value = data.get("secret_id");
        if (!(value instanceof String) || ((String) value).isBlank()) {
            throw new SecurityException(
                    "Wrapped AppRole response has no SecretID");
        }

        return (String) value;
    }
}
```

**Illustration limits:** real deployments should add clock-skew policies, maximum elapsed time from token receipt, workload/deployment ID binding, and audit error handling. Even when lookup succeeds, a token can be consumed **between lookup and unwrap** by another party (*race condition*); treat unwrap failure as a security/operational signal. Never blindly retry unwrap.

`getPath()`, `getTtl()`, and `getCreationTime()` are wrapping token metadata. `getTtl()` reflects the **creation TTL** in response wrapping metadata, not necessarily remaining time. That is why the code checks `creationTime + ttl` against a trusted clock; Vault makes the final validity determination upon unwrap.

### 7.2. AppRole Login After Obtaining SecretID

Once the valid SecretID is unwrapped, the consumer sends `role_id` and `secret_id` to the AppRole API:

```http
POST /v1/auth/approle/login HTTP/1.1
Host: vault.example.internal
Content-Type: application/json

{
  "role_id": "<role-id-provisioned-separately>",
  "secret_id": "<unwrapped-secret-id>"
}
```

The response returns `auth.client_token`, `auth.lease_duration`, `auth.renewable`, and policies. In Spring Vault, use **`AppRoleAuthentication`** and `AppRoleAuthenticationOptions` to manage login; consider **`CubbyholeAuthentication`** or Vault Agent auto-auth when the real bootstrap flow demands a wrapping token. Verify exact class names and constructors against your project's Spring Vault version documentation.

After login, the application uses `VaultTemplate` with its workload client token to read KV, invoke Transit/PKI per policy, and configure `LifecycleAwareSessionManager` if token renewal is needed. **Never pass the wrapping token into a long-lived session manager**, since it is revoked upon unwrapping.

### 7.3. Rewrap in Appropriate Scenarios

`rewrap` swaps the wrapping token when the payload has not yet been unwrapped:

```java
WrappedMetadata rotated = wrapping.rewrap(
        VaultToken.of(oldWrappedToken));

// Deliver rotated.getToken() over a secure channel,
// invalidate oldWrappedToken immediately after success.
```

Vault creates a new token with the **same creation TTL as the old token** and invalidates the old token. Avoid treating rewrap as an infinite extension mechanism for bootstrap credentials: the new TTL follows the rewrap contract, while the underlying secret retains its own TTL/rules. Rewrap must be authorized and audited; once unwrapped, no token remains to rewrap.

## 8. Access Policies and Protections on Both Sides

Never share a single Vault root token across CI, consumers, and test tasks. Separate privileges:

| Identity | Intended permissions | Scope |
|---|---|---|
| CI/provisioner | `update` or minimal AppRole API rights on `auth/approle/role/orders-api/secret-id` | Creates SecretIDs for **one role** only |
| `orders-api` AppRole | `read` required KV paths, `update` specific Transit decrypt/encrypt, `read` PKI if needed | Service paths only |
| Pre-login consumer | Inspect and unwrap the received wrapping token | `sys/wrapping/lookup` and `sys/wrapping/unwrap` per wrapping token rules |
| Security operator | Read audit logs and manage AppRole/policy/rotation configs | Isolated from application runtime |

Illustrative policy for a SecretID-issuing provisioner:

```hcl
path "auth/approle/role/orders-api/secret-id" {
  capabilities = ["update"]
}
```

Meanwhile, the post-login application policy must be designed by operations around **actual endpoints** (for example `secret/data/orders-api/*` for KV v2). Never grant `sudo` or AppRole management rights to an application just so it can log itself in.

Useful AppRole constraints include `secret_id_ttl`, `secret_id_num_uses`, source CIDR bindings when topology fits, token policies, and token TTLs. Do not blindly set `num_uses=1` if your app's re-authentication or restart mechanism expects the SecretID to stay valid; instead choose re-issuance or a different auth method. For application tokens, let Spring Vault handle renewal/re-authentication per token lifecycle and server bounds.

Beyond Vault ACLs, enforce:

- **TLS and server identity:** never disable certificate verification during bootstrap.
- **CI/CD → runtime channel:** restrict who can read the wrapping token, encrypt temporary storage, and bound retention time.
- **Target identity:** bind tokens to specific deployments via orchestration metadata; `creation_path` only proves the response's source API, not the recipient's identity.
- **Logs/telemetry:** never log `wrap_info.token`, `secret_id`, `client_token`, unwrap bodies, or process environments.
- **Cleanup:** remove files/variables holding wrappers after unwrap; exclude them from artifacts, backups, and snapshots.
- **Rotation and incidents:** if a token was consumed early, revoke related issued credentials and distribute a new bootstrap via a vetted channel.

## 9. Error Handling at Each Boundary

| Symptom | Likely cause | Appropriate response |
|---|---|---|
| CI receives no `wrap_info` | Missing header/`-wrap-ttl`, unsupported endpoint, or wrap TTL policy blocked it | Halt deployment; never fall back to sending plaintext responses |
| Consumer misses wrapper deadline | Broken delivery channel or slow startup | Alert and issue a new token per workflow; do not arbitrarily inflate TTL |
| `lookup` returns invalid/404 | TTL expired, already unwrapped, revoked, or wrong cluster/namespace | Log event, inspect Vault audit, investigate before reissuing |
| Wrong `creation_path` | Sender re-wrapped data, picked wrong role, or tampered with origin | Reject unwrap; investigate delivery channel |
| `unwrap` fails after lookup PASSED | Race, expired between commands, or Vault/network failure | Do not retry unconditionally; check audit and token state |
| Unwrap succeeds yet `secret_id` is missing | Wrong source API or response schema | Abort login; classify payload error |
| `auth/approle/login` returns 403 | Wrong RoleID/SecretID, SecretID expired/exhausted, or CIDR mismatch | Do not guess new tokens; inspect role config and audit logs |
| Vault returns 5xx/timeout | Cluster unavailable, failover, network | Bounded backoff and monitoring; distinguish timeouts from consumed tokens |
| Login succeeds yet KV read returns 403 | Workload policy has wrong path or missing capability | Fix policy path for KV version; do not widen permissions globally |
| Repeated startup after success | Consumer kept an already-consumed wrapper | Design idempotent bootstrap state; require fresh identity/credentials on restart |

An unwrap failure **does not confirm** someone else read the data; the token may simply have expired during slow startup. Still, to catch replay or theft, alert by severity, review audit events, and correlate requests with deployments.

### Crucial "Double-Use" Warning

The `sys/wrapping/unwrap` endpoint lets you pass the wrapper in the **header** *or* in the **body with another token in the header**. Never pass the same wrapper in both places. Vault explicitly warns that double-use can revoke the token without retrieving the payload properly. The safest bootstrap pattern is one wrapping token in `X-Vault-Token` with an empty body.

## 10. Java Integration Testing and Deployment Verification

Because response wrapping is a **Vault server** mechanism, mocking repositories or checking JSON strings cannot prove single-use enforcement. Use an independent dev/test Vault instance; create dedicated AppRoles, policies, roles, and SecretIDs for testing.

Suggested integration matrix:

| ID | Test | Key assertion |
|---|---|---|
| B01 | Provisioner wraps AppRole SecretID | Response contains `wrap_info.token` and **never exposes** `data.secret_id` |
| B02 | Lookup live wrapper | Returns exact `creation_path` without consuming token |
| B03 | First unwrap | Receives valid `data.secret_id`; AppRole login succeeds when policy matches |
| B04 | Second unwrap of same token | Fails; never returns SecretID again |
| B05 | Rewrap before unwrap | Old token invalid; new token unwraps once |
| B06 | Wrong creation path | Consumer stops **before unwrapping** |
| B07 | Token TTL expired | Lookup/unwrap invalid; never falls back to stale secrets |
| B08 | Wrong cluster/namespace | Rejects out-of-scope metadata |
| B09 | AppRole lacks downstream rights | Login may succeed, yet `VaultTemplate` gets 403 on unauthorized KV/Transit |
| B10 | Pod restart | Does not reuse consumed wrapper; receives fresh identity/credential safely |
| B11 | Two concurrent consumers race on one wrapper | At **most one** unwrap succeeds |
| B12 | Audit | Logs request IDs/operations without wrapping tokens or plaintext SecretIDs |

JUnit 5 example assuming a test fixture **generates a fresh wrapping token per test** against a test Vault and wires a configured `VaultOperations`:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.WrappedMetadata;

@SpringBootTest
class ResponseWrappingIT {

    @Autowired VaultOperations vaultOperations;

    @Test
    void wrappingTokenCanBeConsumedOnlyOnce() {
        VaultWrappingOperations wrapping =
                vaultOperations.opsForWrapping();

        // In real tests, the fixture calls Vault server to create a fresh wrapper.
        WrappedMetadata created = wrapping.wrap(
                java.util.Map.of("bootstrapRef", "fixture-only"),
                java.time.Duration.ofMinutes(2));

        VaultToken token = created.getToken();
        assertNotNull(wrapping.lookup(token));

        VaultResponse first = wrapping.read(token);
        assertNotNull(first);
        assertEquals("fixture-only",
                first.getData().get("bootstrapRef"));

        // Second attempt returns null or throws a Vault exception depending
        // on version and HTTP handling, but must never return the secret.
        assertThrowsOrReturnsNoData(wrapping, token);
    }

    private void assertThrowsOrReturnsNoData(
            VaultWrappingOperations wrapping, VaultToken token) {

        try {
            VaultResponse second = wrapping.read(token);
            assertTrue(second == null || second.getData() == null,
                    "Wrapped payload must never be delivered twice");
        } catch (org.springframework.vault.VaultException expected) {
            // Token already consumed: valid behavior.
        }
    }
}
```

Testing `wrapping.wrap(...)` proves the server's **single-use** semantics, though its `creation_path` is `sys/wrapping/wrap`. To test the **real SecretID origin**, the fixture should wrap via `auth/approle/role/orders-api/secret-id` with a wrap TTL, assert the exact path, and unwrap to receive `secret_id`.

Another useful test spawns **two threads racing to unwrap one real wrapping token**. At most one thread receives the payload; the other must record an invalid/consumed token. Never clean up by calling `unwrap` "just to be sure", as that itself consumes the token.

In CI, avoid multi-minute waits for TTLs: create few-second TTLs in dedicated tests, or test expiry with short fixtures and bounded synchronization. Run concurrency/expiry tests in isolated environments to avoid interfering with other secrets. If CI lacks Vault, clearly mark integration tests as skipped rather than treating mock tests as equivalents.

## 11. Design Decisions for Real Java Systems

When handing an **initial SecretID** from a pipeline to a VM, wrapping directly on the AppRole SecretID endpoint is a strong fit when combined with a dedicated receiving channel and verification workflow. If your app runs on Kubernetes with audience-scoped service account tokens or cloud workload identity, consider authenticating directly with **Kubernetes/JWT/IAM auth**: eliminating separate credential distribution often simplifies architecture.

When using wrapping, write down an explicit **deployment contract** covering:

1. **Who creates it:** provisioner identity, exact role/policy, exact Vault cluster/namespace.
2. **What is created:** exact source API; `creation_path` must match.
3. **Who receives it:** workload identity/deployment ID; read-only delivery path, short TTL, audited.
4. **Who verifies it:** consumer looks up metadata and checks against independently configured expectations.
5. **When to unwrap:** after TLS and provenance checks pass, once only, without leaking responses.
6. **After unwrap:** log into Vault, obtain a policy-bound client token, discard the wrapper, and manage tokens/leases/rotation.
7. **On failure:** halt bootstrap, alert, inspect audit logs, and reissue credentials only after root-cause analysis.

**Flow to remember:** Provisioner asks **Vault to wrap at source** → deployment system transfers only the **wrapping token** → consumer **looks up and verifies origin** → **unwraps once** → uses inner credential to **log in as workload** → **`VaultTemplate`** uses the new client token to call KV/Transit/PKI.

## 12. Practice Questions

1. Even though both are Vault tokens, why should a wrapping token not be used inside `VaultTemplate` to read KV after startup? How does it differ from a login client token?
2. If CI generates a plaintext `secret_id` and then calls `sys/wrapping/wrap`, what origin does the consumer's `creation_path` check reveal? Why does that differ from wrapping the SecretID creation endpoint directly?
3. A consumer receives a token with `creation_path = auth/approle/role/admin/secret-id` when it expected `orders-api`. Should it unwrap just to "inspect what's inside"?
4. Token lookup PASSES yet unwrap fails. Name at least three possible causes and how to investigate them.
5. Can you place a wrapped SecretID and RoleID together inside a cluster-wide public ConfigMap? Why or why not?
6. When a Pod restarts after a successful unwrap, can it reuse the old wrapper? What recovery design fits?
7. Two applications receive the same wrapping token. Can both retrieve the same SecretID? What test verifies the answer?
8. Why should you not pass the same wrapping token in both `X-Vault-Token` and the `token` parameter of `sys/wrapping/unwrap`?

**Hints:** (1) a wrapper is single-use for fetching one payload, whereas an application token carries TTL/policies for secrets engines; (2) `sys/wrapping/wrap` proves only that a caller wrapped supplied data, not original SecretID issuance; (3) reject before unwrapping; (4) expired TTL, used early, revoked, race condition, network/cluster failure; (5) no, a bearer token remains highly sensitive; (6) requires a new credential or an auth method independent of the old wrapper; (7) at most one consumer succeeds; (8) risks double-use and losing the payload.

## 13. Official Documentation

- [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping): single-use token model, independent TTLs, creation path, lookup/unwrap/rewrap, tampering validation.
- [HashiCorp Vault — Cubbyhole secrets engine](https://developer.hashicorp.com/vault/docs/secrets/cubbyhole): per-token namespaced storage and cubbyhole lifecycle.
- [HashiCorp Vault API — Wrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-wrap): `POST /sys/wrapping/wrap`.
- [HashiCorp Vault API — Lookup](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup): `POST /sys/wrapping/lookup`.
- [HashiCorp Vault API — Unwrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap): `POST /sys/wrapping/unwrap`; double-use warning.
- [HashiCorp Vault API — Rewrap](https://developer.hashicorp.com/vault/api-docs/system/wrapping-rewrap): rotate wrapper and invalidate old token.
- [HashiCorp Vault — AppRole best practices](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern): delivering SecretID via response wrapping.
- [Spring Vault — VaultWrappingOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultWrappingOperations.html): `lookup`, `read`, `rewrap`, `wrap`, and Java contract since Spring Vault 2.1.
- [Spring Vault — Authentication methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): AppRole/Cubbyhole authentication and application token lifecycle management.

> **Key takeaway:** during bootstrap, the deployment pipeline **transports only a short-TTL wrapper**; the Java consumer checks `creation_path`, unwraps **exactly once**, and then logs into Vault using the appropriate workload identity and policies. Any already-consumed or wrong-origin token must trigger investigation, never silent fallback.
