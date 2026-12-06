# Cubbyhole and Token-Scoped Data in HashiCorp Vault

> **Chapter:** Cubbyhole and wrapping  
> **Topic:** Cubbyhole and token-scoped data  
> **Application:** Spring Vault enables Java applications to interact with Vault via `VaultTemplate`, workload-based authentication, and policies. This lesson explains a special data area in Vault whose lifecycle is tied to the **token used for access**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain what the Cubbyhole secrets engine is, how Vault isolates data per **individual token**, and the implications for Java workloads.
2. Distinguish Cubbyhole from KV v1/KV v2, dynamic secret leases, and response wrapping.
3. Perform create, read, list, overwrite, and delete operations at `cubbyhole/<path>` using the Vault CLI, HTTP API, and `VaultTemplate`.
4. Predict what happens when a token is renewed, expires, is revoked, or is replaced.
5. Design policies, authentication flows, and integration tests that ensure token A's data cannot be read by token B.
6. Recognize scenarios where Cubbyhole should not be used to store data that needs to persist independently of a token.

## 2. What is Cubbyhole?

**Cubbyhole** is a built-in secrets engine in HashiCorp Vault for storing arbitrary key-value pairs in Vault's storage, where paths are **namespaced per service token**. Each token has its own Cubbyhole space. Two different tokens calling `cubbyhole/demo` will access **two separate data spaces**.

```mermaid
flowchart TD
    A["Vault Cubbyhole mount"] --> B["Service token A"]
    A --> C["Service token B"]
    B --> D["cubbyhole/bootstrap = alpha"]
    C --> E["cubbyhole/bootstrap = beta"]
    D -. "B cannot read A's data" .- E
```

The diagram above represents the **logical** model: the API URL remains `cubbyhole/bootstrap`, and Vault automatically selects the storage area using the request's authentication token. Do not construct paths like `cubbyhole/<token-id>/bootstrap` and do not include the token ID in the path.

Core characteristics:

- Cubbyhole is **enabled by default** and mounted at `cubbyhole/`; it cannot be disabled, moved, or mounted multiple times.
- Data is written to Vault's configured physical storage, but isolated per token. Another token, even knowing the **exact same path name**, cannot access the first token's data.
- **There is no independent TTL/lease per Cubbyhole value**. The data lifecycle depends on the lifecycle of the owning token.
- Writing again to the same path **replaces the entire** previous data at that path; there is no automatic merge mechanism for updating individual fields.
- Cubbyhole is not a shared database or a place to store long-lived application secrets across multiple instances.
- **Response wrapping** uses Cubbyhole internally, but manually writing data to Cubbyhole does not automatically create a single-use wrapping token.

For example, an `invoice-worker` service stores a temporary marker in `cubbyhole/init-state` while authenticated with token A. If the pod restarts and receives a new token B, a `read` request at the same path will not see token A's marker. This holds true even when both tokens share the same policy and workload name.

## 3. Why Is Data Said to Be Tied to a Token?

### 3.1. The Data-Reading Identity Is a *Specific Token*

The accurate mental model is:

```text
request = (Vault namespace, token, path, operation)
cubbyhole storage scope ~ token identity
```

Vault authenticates the token, checks capabilities on the path, and uses that token to select the Cubbyhole area. ACL permissions only answer **whether the operation is allowed**; they do not allow token B to read token A's Cubbyhole.

| Scenario | Same path `cubbyhole/boot` | Observed behavior |
| --- | --- | --- |
| Same service token A, with `read` permission | A writes then A reads | A's data is read |
| Token B different from A, with `read` permission | A wrote, B reads | A's data is not visible; B only has B's space |
| Token B writes to the same path | B writes B's value, A reads again | A still sees A's value |
| Token A has `write` permission but lacks `read` | A writes then A reads | The read is denied by policy |
| Token A expires/is revoked | Data previously stored under A | A's Cubbyhole space is destroyed |
| Token A is validly renewed | Token remains A | Data remains tied to A while the token is valid |

**Distinguish a token from a user:** the same user, the same Kubernetes role, or the same AppRole can log in multiple times and receive **different tokens**. Each token gets its own Cubbyhole space. Obtaining a new token after the old one is revoked does not migrate data into the new Cubbyhole.

**Distinguish parent/child tokens:** when creating a child service token, the child has a separate Cubbyhole space from the parent. The child does not inherit the parent's Cubbyhole data even if policies overlap. If the parent is revoked, non-orphan children are typically revoked as well, and their corresponding Cubbyhole spaces are destroyed.

### 3.2. Service Tokens vs. Batch Tokens

This is a critical technical constraint when deploying workloads:

| Token type | Has its own Cubbyhole? | Notes |
| --- | --- | --- |
| **Service token** | **Yes** | Tracked by Vault; supports renewal/revocation per policy |
| **Batch token** | **No** | Lightweight token without an accessor or Cubbyhole; cannot be used for workflows that store data in Cubbyhole |
| **Response-wrapping token** | Uses Cubbyhole internally for the wrapped response | Single-use token with a short TTL; handled via wrapping APIs |

You must verify which token type an auth method/role actually issues. A policy containing `cubbyhole/*` does not turn a batch token into a service token. If a workload uses batch tokens, choose another mechanism or adjust the authentication design to fit your requirements.

### 3.3. How Long Does Data Persist?

Example timeline:

```mermaid
sequenceDiagram
    participant W as Workload A
    participant V as Vault
    W->>V: Login -> receives service token A (TTL 15m)
    W->>V: Write cubbyhole/boot = marker
    W->>V: Read cubbyhole/boot
    V-->>W: marker
    W->>V: Renew token A (if permitted)
    Note over V: Cubbyhole A persists while token A remains valid
    W->>V: Revoke token A
    Note over V: A's Cubbyhole is destroyed
    W->>V: Login -> token B
    W->>V: Read cubbyhole/boot
    V-->>W: No marker from A
```

- **Token TTL** is the time limit of the token. Values inside Cubbyhole do not have their own TTL to renew.
- **Token renewal** can extend the lifetime of the same token within policy limits; therefore, Cubbyhole data remains intact while the token stays valid.
- **Token revocation/expiration** causes the corresponding Cubbyhole to be destroyed; do not place data here that needs to be recovered afterward.
- **Switching tokens** in Spring Vault/`SessionManager` switches the Cubbyhole space being accessed. This is by design, not a caching bug.

In long-running Java systems, be clear about whether the token is being **renewed** or the application is **re-authenticating to obtain a new token**. These two cases have completely different consequences for Cubbyhole data.

## 4. Comparing Cubbyhole, KV, and Response Wrapping

| Characteristic | Cubbyhole | KV v1 / KV v2 | Response wrapping |
| --- | --- | --- | --- |
| Purpose | Temporary private data for **one token** | Store secrets by path and policy for multiple authorized workloads | Hand off **one response** via a wrapping token |
| Scope | Isolated per token | Per mount/path and policy | Per wrapping token created for the response |
| Lifecycle | Follows the owning token | Follows record, policy, and KV management; not lost just because a reading token expires | Follows the wrapping token's own TTL; unwrapped once |
| Sharing across tokens | Cubbyhole spaces are not shared | Path permissions can be granted to multiple tokens | Anyone holding a valid wrapping token can unwrap it |
| Versioning | No KV v2-style versioning | KV v2 supports versioning | Not a versioned storage engine |
| Overwriting the same key | Replaces the entire value at the path | Depends on KV version/write method | Not written directly via the wrapping mechanism |
| Suitable use cases | Temporary markers/metadata for an auth session | Application config/secrets that must survive multiple logins | Bootstrapping, passing secrets/credentials through an intermediary |

**Do not use Cubbyhole as a shared KV:** if service A writes and service B needs to read, Cubbyhole will not work, even if both use the exact same policy. Use KV or an appropriate backend with clear permissions and lifecycle management.

**Do not treat Cubbyhole as a lease:** KV has its own data structure and metadata; dynamic secrets (database credentials, cloud credentials, etc.) have leases and engine-specific renew/revoke APIs. A Cubbyhole value has no `lease_id`, lease duration, or independent TTL counter to track.

## 5. Cubbyhole Operations via Vault CLI and HTTP API

The hands-on examples assume Vault is running, configured with HTTPS or a dedicated Vault dev server for learning, and that you have a **service token** with the appropriate Cubbyhole permissions. Cubbyhole is already available; **do not run** `vault secrets enable cubbyhole`.

### 5.1. Write, Read, Overwrite, List, and Delete

```bash
# Run with token A; data consists of placeholder strings only:
vault write cubbyhole/workflow/boot step=started owner=invoice-worker

# Read the value at the exact path in A's cubbyhole:
vault read cubbyhole/workflow/boot

# Write again to the same path: the entire previous object is replaced.
vault write cubbyhole/workflow/boot step=validated

# Read again: the old owner field is gone.
vault read cubbyhole/workflow/boot

# List key names inside a folder, if ACL permits list:
vault list cubbyhole/workflow

# Delete the exact path in A's cubbyhole:
vault delete cubbyhole/workflow/boot
```

When the second `vault write` sends only `step`, the old `owner` field disappears. This is a **replace** write, not a patch/merge. `vault list` returns only key names, not contents; key names can still leak information if named carelessly.

Corresponding HTTP API calls:

```http
POST /v1/cubbyhole/workflow/boot
X-Vault-Token: <service-token-A>
Content-Type: application/json

{"step":"started","owner":"invoice-worker"}
```

```http
GET /v1/cubbyhole/workflow/boot
X-Vault-Token: <service-token-A>
```

```http
DELETE /v1/cubbyhole/workflow/boot
X-Vault-Token: <service-token-A>
```

On the `GET` endpoint, the data usually resides in the `data` field of the JSON response. `LIST /v1/cubbyhole/workflow` uses the `list` capability, or the `vault list` command. To operate on B's Cubbyhole, you must authenticate with **token B**; there is no valid API parameter for selecting A's Cubbyhole from token B.

### 5.2. Two-Token Experiment to Prove Isolation

Perform this in a **dev/lab** Vault, and never use a root token in a real application. Use a lab admin token to install a policy and issue **two different service tokens**:

```hcl
# File cubby-lab.hcl: permissions to operate on Cubbyhole paths.
path "cubbyhole/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

```bash
# The commands below are run by the lab administrator account:
vault policy write cubby-lab cubby-lab.hcl

vault token create -type=service -policy=cubby-lab -ttl=15m
vault token create -type=service -policy=cubby-lab -ttl=15m
```

Save the two returned tokens as **token A** and **token B** in an isolated practice environment. When working via the CLI, ensure each terminal actually uses the intended token, for example by setting `VAULT_TOKEN` through a secure method in your lab environment. Never paste real tokens into Markdown or commit them to Git.

| Step | Terminal/token | Command | Expected result |
| --- | --- | --- | --- |
| 1 | A | `vault write cubbyhole/demo value=from-A` | Succeeds |
| 2 | A | `vault read cubbyhole/demo` | `value=from-A` |
| 3 | B | `vault read cubbyhole/demo` | Does not find A's data |
| 4 | B | `vault write cubbyhole/demo value=from-B` | Succeeds in B's space |
| 5 | B | `vault read cubbyhole/demo` | `value=from-B` |
| 6 | A | `vault read cubbyhole/demo` | Still `value=from-A` |
| 7 | Lab admin | Revoke token A | Token A is invalidated; A's space is destroyed |
| 8 | B | `vault read cubbyhole/demo` | Still `value=from-B` if B remains valid |

**Distinguishing observations:** reading a path with no data and being denied by policy are two different outcomes. Testing should verify the actual token, capabilities, and error codes to confirm partitioning was tested properly. If token B has not written yet, B's read returns no result; it **does not read A's data**.

Never inject a token ID into the path yourself. You can inspect current token details with `vault token lookup`, if policy permits, and revoke tokens in the lab with `vault token revoke` using appropriate privileges. Make sure to revoke test tokens when finished.

## 6. ACL Policies and Execution Permissions

Vault uses path- and capability-based HCL policies. **By default**, the `default` policy usually grants some Cubbyhole permissions, though operators can modify its contents; tokens can also be issued without attaching `default`. Therefore, never assume every token has permission to operate on Cubbyhole.

```bash
# Read the default policy using an identity permitted to view policies:
vault policy read default
```

A policy restricting permissions to a specific path:

```hcl
# Service may only write/read markers at its own path in its Cubbyhole.
path "cubbyhole/workflow/boot" {
  capabilities = ["create", "read", "update", "delete"]
}
```

If listing paths inside a folder is required:

```hcl
path "cubbyhole/workflow" {
  capabilities = ["list"]
}

path "cubbyhole/workflow/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

**Two control layers operate simultaneously:**

1. **Token scope:** only the current token's data is mapped.
2. **ACL capabilities:** whether that token is allowed to `read`, `update`, `delete`, or `list` on the path.

For example, a token with `read` but without `create/update` can read data it has access to, but cannot create or overwrite it. Another token granted broader permissions on the same path **still cannot read the first token's space**.

If the `default` policy already grants broad Cubbyhole permissions, merely **adding** a narrower policy will not shrink existing rights; Vault merges capabilities across attached policies. To enforce restrictions, inspect the effective policies and design the role/token accordingly. Avoid accidentally using the `root` policy during permission testing.

## 7. Java Integration with `VaultTemplate`

The example below uses only a `VaultTemplate` configured by Spring Vault with HTTPS, `ClientAuthentication`, and an appropriate `SessionManager`. The path does not include any token; Spring Vault attaches the authentication token to each request automatically.

```java
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CubbyholeMarkerService {

    private static final String PATH = "cubbyhole/workflow/boot";

    private final VaultTemplate vaultTemplate;

    public CubbyholeMarkerService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public void markStarted(String jobId) {
        // Use illustrative data; do not log real credentials.
        vaultTemplate.write(PATH, Map.of(
                "phase", "started",
                "jobId", jobId
        ));
    }

    public Optional<String> currentPhase() {
        VaultResponse response = vaultTemplate.read(PATH);
        if (response == null || response.getData() == null) {
            return Optional.empty();
        }
        Object phase = response.getData().get("phase");
        return phase instanceof String
                ? Optional.of((String) phase)
                : Optional.empty();
    }

    public void clearMarker() {
        vaultTemplate.delete(PATH);
    }
}
```

**What to control in Java:**

- A `VaultTemplate` sharing a single session/token will read the same Cubbyhole for all requests passing through it while that token remains valid. This is data **per Vault token**, not automatically per HTTP user or per thread.
- If the application logs in again and obtains a new token, `read(PATH)` calls will no longer see data written under the old token. Do not build business logic that depends on Cubbyhole surviving re-authentication.
- If using **multiple** `VaultTemplate`/session instances with different tokens in tests, each instance must use an independent authentication identity. Do not use a singleton holding tokens for multiple tenants or end users.
- `VaultTemplate.write` returns a response or throws an exception based on the API response. Calls must happen inside an appropriate error-handling flow; if Vault is unreachable, do not fall back to writing sensitive data to logs or temporary files.
- For data passed between processes/workloads, use an appropriate engine or mechanism; Cubbyhole does not automatically transfer data across tokens.

Spring Vault also provides **`CubbyholeAuthentication`** for a different *bootstrap* workflow: a temporary token retrieves the actual login Vault token from Cubbyhole or from a wrapped response. This is a specialized authentication mechanism; do not confuse it with using `VaultTemplate.read/write` to store markers. When configuring bootstrap, never hardcode the initial token in source code and handle expired/already-unwrapped tokens properly.

### 7.1. Distinguishing Renewal from a New Login in Applications

```text
Token A -> write cubbyhole/workflow/boot
       -> renew token A itself     -> read: still in A's space
       -> token A expires/revoked  -> A's space is destroyed
       -> re-login receives token B -> read: B's space, A's marker not visible
```

If a session manager refreshes a token by performing a new login instead of renewing the same token, losing access to the old marker **matches Cubbyhole semantics**. Monitor how authentication behaves in production and treat markers as data scoped to **one token's** lifetime.

## 8. How Does Cubbyhole Relate to Response Wrapping?

Response wrapping leverages Cubbyhole to pass a Vault response through an intermediary without exposing the underlying secret to that intermediary. When a client requests wrapping (for example `-wrap-ttl=5m` or header `X-Vault-Wrap-TTL: 5m`), Vault creates a **single-use wrapping token**, places the response into that token's Cubbyhole, and returns the wrapping token metadata.

```mermaid
sequenceDiagram
    participant P as Provisioner
    participant V as Vault
    participant W as Secret-receiving workload
    P->>V: Create credential (wrap TTL 5m)
    V-->>P: wrapping token + metadata
    P->>W: Deliver wrapping token over a controlled channel
    W->>V: Lookup wrapping token, verify creation_path and TTL
    W->>V: Unwrap token
    V-->>W: Original response (once)
    Note over V,W: The unwrapped token can no longer be reused
```

Illustrative example with lab data:

```bash
# Issued using a credential permitted to read the source path:
vault read -wrap-ttl=5m secret/demo

# The receiver uses the actual returned wrapping token, not an example token:
vault unwrap <wrapping-token>
```

The sample `secret/demo` command depends on the actual KV path and engine version: for KV v2, the logical API path may be `secret/data/demo`. What matters here is the `-wrap-ttl` parameter, not the KV schema.

**Key distinction to remember:** `vault write cubbyhole/demo key=value` stores data in the **current token's cubbyhole**. In contrast, `vault read -wrap-ttl=...` asks Vault to create a **new token solely to hand off the response**; the receiver calls `sys/wrapping/unwrap` or `vault unwrap` to retrieve the response. Do not read `cubbyhole/response` directly as a wrapping workflow, because the `unwrap` API performs additional validation and writes proper audit entries.

A wrapping token is itself a sensitive credential: any party holding a valid, unused wrapping token can retrieve the response. Before unwrapping, verify the creation path and creation time/TTL; if it has already been unwrapped or expired unexpectedly, investigate the incident. The **wrapping token's TTL** is distinct from the TTL/lease of the underlying secret inside the response.

## 9. Error Handling, Observability, and Safe Practices

| Symptom | Common cause | Verification/remediation |
| --- | --- | --- |
| `permission denied` / HTTP 403 | Invalid token, expired token, or missing ACL | Inspect role/auth, token TTL, path, and effective policy |
| Token B reads `cubbyhole/demo` and sees nothing | B has its own data space; A wrote in A's space | Verify the right token is used; this may be the expected behavior |
| Application restarts and no longer sees the marker | Session created a new token, or the old token expired/was revoked | Do not use Cubbyhole as persistent state; review authentication strategy |
| Old fields vanish after `write` | The new write replaced the entire object at the path | Send all fields you want to retain; do not expect partial updates |
| `vault list` is denied | Missing `list` capability on the folder path | Grant least-privilege permissions; avoid overly broad wildcards |
| Inaccessible from a batch token | Batch tokens do not have a Cubbyhole | Switch to a service token or use a different design |
| Vault calls time out / return 5xx | Network, TLS, backend, or Vault unavailability | Use bounded retries for transient errors; monitor health and metrics |
| Wrapping token cannot be unwrapped | Already used, expired, revoked, or wrong token | Check metadata/audit logs, do not retry blindly, investigate possible prior access |

Track Cubbyhole error rates, 403/404 counts, timeouts, token authentication/renewal durations, and re-login frequency. Never include secret values, raw tokens, or sensitive payloads in logs, traces, exception text, or metric labels. Vault audit logs are valuable for verifying access, but must be configured and stored securely.

**Security boundary:** Cubbyhole guarantees per-token isolation inside Vault, yet an application can still leak contents after reading them. TLS, least-privilege policies, OS-level permissions, and credential secrecy remain mandatory. Never treat identical path names as evidence that two services share the same data.

## 10. Self-Verification Lab

**Scenario:** Two Java workers process the same job type but log into Vault with two different tokens. Each worker needs a temporary marker to track its bootstrap phase.

1. In dev/test Vault, create a Cubbyhole policy granting `create`, `read`, `update`, and `delete` on the exact path.
2. Create **two service tokens** A and B with that policy and a short TTL so you can observe their lifecycle.
3. Have A write `cubbyhole/workflow/boot` with `phase=waiting-A`; have B read the same path. Confirm B does not see A's marker.
4. Have B write `phase=waiting-B`; verify A still reads `waiting-A` and B reads `waiting-B`.
5. Have A overwrite the path with only `phase=ready-A`; verify the old data is completely replaced.
6. Renew token A if the role permits; verify A can still read its marker. Using the lab admin identity, revoke A; verify A can no longer be used.
7. Log in again to obtain token C with the same policy; verify C cannot read A's previous marker.
8. Use `CubbyholeMarkerService` with separate `VaultTemplate` configurations for A and B in an integration test, verifying the same results and a 403 error when read permission is removed.
9. Separately test response wrapping with a short TTL; confirm unwrapping succeeds once and fails on the second attempt.

**Acceptance criteria:** different tokens do not share a Cubbyhole even when path and policy match; a new write replaces the entire object; expired/revoked tokens do not retain data; Java code accurately reflects token lifecycle; logs contain no credentials.

For automated testing, use a Vault dev/test instance or Testcontainers Vault with dedicated policy/role configuration. Test behavior through the API rather than accessing physical storage directly. Keep test tokens A and B clearly separated; verify token state after renewal, revocation, and re-authentication; use dummy data and revoke test tokens upon completion.

## 11. Key Principles to Remember

- [ ] Cubbyhole should always be understood as **private storage per service token**, not global data keyed by path name.
- [ ] Same policy does not mean same Cubbyhole; child tokens also have their own space.
- [ ] Individual values do not have independent TTLs or leases; while the token lives, the space exists, and when the token expires/is revoked, the space is destroyed.
- [ ] Writing again to the same path drops all fields not resent.
- [ ] Batch tokens do not support Cubbyhole; choose the right token type before designing a workflow.
- [ ] Policy governs capabilities while token identity selects the data space; verify both.
- [ ] Data that must survive logout, restart, or re-authentication should use KV or storage designed for persistence.
- [ ] Response wrapping uses Cubbyhole internally but has its own API and lifecycle; wrapping tokens are secrets that must be protected.
- [ ] Spring Vault must manage tokens per workload securely; explicitly test both renewal and new-token issuance cases.

## References

1. [HashiCorp Vault — Cubbyhole secrets engine](https://developer.hashicorp.com/vault/docs/secrets/cubbyhole)
2. [HashiCorp Vault — Cubbyhole HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/cubbyhole)
3. [HashiCorp Vault — Tokens: service vs batch](https://developer.hashicorp.com/vault/docs/concepts/tokens)
4. [HashiCorp Vault — Policies and default policy](https://developer.hashicorp.com/vault/docs/concepts/policies)
5. [HashiCorp Vault — Response wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
6. [Spring Vault — Authentication methods, Cubbyhole authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
7. [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
