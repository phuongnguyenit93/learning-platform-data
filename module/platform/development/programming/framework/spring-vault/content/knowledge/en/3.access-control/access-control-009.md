# Mount Discovery Permissions and Internal APIs That Abstractions May Call in Spring Vault

A Java service using **Spring Vault** only needs to read KV secret `orders-api/runtime`. The development team writes a `read` policy for that secret, yet when running the CLI or a KV-backend auto-detecting integration layer, the very first request targets `sys/internal/ui/mounts/...` instead of `data/...`. Some environments return mount info normally; others return `403` or a *preflight capability check* error. Without understanding this flow, operators are tempted to grant `sys/*` or `sudo` to the application to "fix the error"—an unnecessary and potentially dangerous change.

This lesson belongs to the **Access Control** chapter in the **SPRING_VAULT** module. Its focus is distinguishing **business APIs** from **mount discovery APIs**, **mount administration APIs**, and **auxiliary client/abstraction APIs**. We examine how `VaultTemplate`, CLI tools, and certain Spring Cloud Vault integration mechanisms can determine the KV version, bind ACL permissions to real paths, restrict token/session lookup permissions, and accurately test the requests a Java workload emits.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish **mount path**, **logical key**, **HTTP API path**, and **ACL policy path**.
- State the purpose of `sys/internal/ui/mounts` and how it differs from the administrative `sys/mounts` API.
- Explain why a mount-discovery request can appear **before** a secret GET and why you should not grant `read`/`sudo` across `sys/*` by default.
- Recognize auxiliary APIs a client/session may call: `auth/token/lookup-self`, `renew-self`, `sys/capabilities-self`, and health/metadata endpoints when configured by the application.
- Write ACLs for KV v2, Transit, and PKI without giving workloads secrets-engine administration permissions.
- Use explicit Spring Vault configuration to avoid backend auto-guessing; understand limits when swapping libraries or using Spring Cloud Vault.
- Test the full **mount discovery → business call** flow, pinpoint `403` requests accurately, and observe safely via audit/telemetry.

## 2. Four Path Layers When Reading a KV v2 Secret

Suppose Vault mounts **KV version 2** at `app-kv/` and the logical key is `orders-api/runtime`.

| Layer | Value | Meaning |
| --- | --- | --- |
| Mount path | `app-kv/` | Where Vault routes requests to the KV secrets engine |
| Logical key | `orders-api/runtime` | Secret name inside the mount, used by KV utility APIs |
| HTTP API path | `GET /v1/app-kv/data/orders-api/runtime` | Request KV v2 receives when reading a value |
| ACL policy path | `app-kv/data/orders-api/runtime` | Rule granting `read`, **without `/v1/`** |

```hcl
# Policy for orders-api when it only needs to read one KV v2 key.
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

For KV v2, reading/writing values uses `data/`, while inspecting metadata and listing keys use `metadata/`. **Mount discovery** is something else: it answers *"Which engine owns this path, where is it mounted, and what version options does it have?"*, rather than directly returning passwords or secret configurations.

```mermaid
flowchart TD
    A["Application / CLI needs orders-api/runtime"] --> B{"Mount and KV version already known?"}
    B -->|"Yes, explicitly configured"| D["GET /v1/app-kv/data/orders-api/runtime"]
    B -->|"Needs auto-detection"| C["May call GET /v1/sys/internal/ui/mounts/<path>"]
    C --> E["Mount info / engine type / options when visible"]
    E --> D
    D --> F{"Token has read on data path?"}
    F -->|"Yes"| G["KV v2 processes secret/version"]
    F -->|"No"| H["403 permission denied"]
```

This diagram shows **one possible behavior of a tool or abstraction**. There is no rule that "every `VaultTemplate` call always queries `sys/internal/ui/mounts` first". The actual path depends on the Spring Vault/Spring Cloud Vault version, how you declare the backend, startup sequence, and which integration libraries actually execute.

## 3. Why Do Abstractions Need Mount Discovery?

A client receiving a string like `app-kv/orders-api/runtime` may need to decide:

1. Which portion is the **mount path**? A mount could be `app-kv/` or deeper like `teams/orders/kv/`.
2. Is the secrets engine there **KV v1, KV v2, Transit, PKI**, or another type?
3. If it is KV v2, does the target endpoint need `data/` or `metadata/`?
4. Within the current namespace, can the token see the mount or relevant path?

Some tools offering convenience operations like `vault kv get` or auto-configuration layers aim to relieve developers of that work. They may perform a **preflight mount lookup** before calling the secret endpoint.

Example:

```text
Input at utility layer:
  mount = app-kv
  key   = orders-api/runtime

Possible emitted requests:
  GET /v1/sys/internal/ui/mounts/app-kv
  GET /v1/app-kv/data/orders-api/runtime
```

This illustrates a **request pattern**, not a guaranteed sequence across every library/version. When mount and KV version are explicitly supplied to the API, a client can build the `/data/` request directly without asking Vault to infer the version.

### Mount Discovery Is Not Secret Listing

Compare three requests that all seem to "list/inspect info":

| Request | Purpose | Returns KV secret values? |
| --- | --- | --- |
| `GET sys/internal/ui/mounts/<path>` | Discover accessible mount details | No |
| `LIST app-kv/metadata/orders-api` | List **key names** under a KV v2 prefix | No |
| `GET app-kv/data/orders-api/runtime` | Read KV v2 secret **contents** | Yes, if policy and backend allow |

Thus, `list` on `app-kv/metadata/orders-api` **is not** mount discovery permission. Conversely, seeing a mount does not mean the token can list names or read all secrets inside that mount.

## 4. `sys/internal/ui/mounts`: API Supporting UI and Mount Discovery

HashiCorp Vault provides endpoints under `sys/internal/ui/mounts` for displaying/discovering mount metadata within the token's context. Common requests:

```text
GET /v1/sys/internal/ui/mounts
GET /v1/sys/internal/ui/mounts/app-kv
GET /v1/sys/internal/ui/mounts/app-kv/data/orders-api/runtime
```

Depending on the API and Vault version, the trailing path segment can be a **mount point** or a path inside a mount for Vault to resolve to its owning mount. Tools may use whichever variant suits mount inference. Always **observe actual requests** rather than assuming only one variant is ever called.

Response details can tell the client the engine `type`, mount `path`, and `options` (such as `version=2` for KV). **Responses are filtered/scoped by the token's visibility or associated permissions**; this is not a full administrative catalog letting every service read every mount.

### 4.1. Special Access Rules

A common source of confusion is that `sys/internal/ui/mounts` endpoints do not behave like a simple KV endpoint where adding `path "sys/internal/ui/mounts" { capabilities = ["read"] }` solves everything.

Depending on the endpoint and Vault version, seeing mounts in this API group depends on **accessibility of the target mount/path** and UI-oriented visibility logic, not just ACLs on the internal endpoint name alone. In some cases, mount metadata access is handled differently from standard capability checks. Therefore:

- **Do not** open `sys/internal/ui/mounts/*` by default to "fix" preflight errors.
- **Do not** assume a missing entry in the list means the mount does not exist: the list can be filtered by permissions/namespace.
- **Do not** treat an endpoint containing `internal` as a public, permanently stable admin contract for custom business logic.
- **Do not** rely on being able to view mount metadata as proof the token can read `app-kv/data/orders-api/runtime`.

When preflight returns `403`, inspect the **target path the client is trying to resolve**, the actual token, namespace, mount version, and business ACL first. If real mount-administration privileges are needed, handle them via a separate operations identity; never hand admin rights to applications.

### 4.2. Example Policy Reading a Secret at the Right Path

```hcl
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

If the client wants to read this secret yet the policy says:

```hcl
# ANTI-PATTERN for KV v2: missing data/.
path "app-kv/orders-api/runtime" {
  capabilities = ["read"]
}
```

then the token lacks permission on the **actual KV v2 API path**. Fix the policy to `app-kv/data/...` and check how the client builds the path. Never fix it with `path "sys/*"` or by letting the service inspect all mounts.

### 4.3. A Mount Can Be Hidden from the UI

Mounts can carry visibility/listing settings and are also subject to namespace boundaries. Output from UI-facing APIs can vary with mount configuration, token accessibility, and Vault version. Thus, checking this API is useful for **diagnosing a specific client**, not as a replacement for the Vault configuration inventory maintained by operations.

## 5. `sys/mounts`: Secrets Engine Admin API, Not How Services Read KV

The `sys/mounts` family manages **mounts**: listing/inspecting configs, enabling/disabling secrets engines, or tuning settings via dedicated endpoints. This is Vault's administrative surface, carrying sensitive privileges and in some endpoints special protection like `sudo`.

Example administrative paths:

```text
GET    /v1/sys/mounts
POST   /v1/sys/mounts/<mount>
DELETE /v1/sys/mounts/<mount>
POST   /v1/sys/mounts/<mount>/tune
```

There is no reason for a Spring Boot service that merely reads secrets to receive admin permissions on these endpoints.

| API group | Appropriate user | Why not grant broadly? |
| --- | --- | --- |
| `sys/internal/ui/mounts[/<path>]` | Tools/UI needing mount awareness under Vault's access logic | Not secret-read permission, nor a default admin API to grant |
| `sys/mounts[/<mount>]` | Operators/IaC managing secrets engines | Can alter the secrets surface and Vault configuration |
| `app-kv/data/<key>` | Business workloads granted appropriate `read`/`create`/`update`/`delete` | Scoped only to approved keys |
| `app-kv/metadata/<prefix>` | Tools genuinely needing metadata reads or key-name listing | Can reveal key structure; does not imply value read access |

An administrator authorized to inspect inventory can run:

```bash
# Run only with an operations identity granted appropriate permissions.
vault secrets list -detailed
```

This command verifies **mount path, engine type, and KV version options**, yet should never be treated as an operation runtime apps must perform. If a workload token cannot read the admin mount list, that is usually **working as intended under least privilege**.

### Why `sudo` Is Not the Fix

Some system APIs carry elevated protection. Granting `sudo` to an application token to "make sure it can read mounts" raises privilege levels without **addressing the root cause** of a wrong KV v2 path, wrong mount, or wrong namespace. Identify the exact request returning `403`, then fix configuration or policy at the right layer.

## 6. Spring Vault: Configure the Backend Explicitly to Avoid Guessing

With the KV utility API, Spring Vault lets you specify both the mount and backend version explicitly. Example:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersRuntimeSecrets {

    private final VaultKeyValueOperations kv;

    public OrdersRuntimeSecrets(VaultTemplate vaultTemplate) {
        // Mount and KV version are explicitly defined by config/deployment.
        this.kv = vaultTemplate.opsForKeyValue(
                "app-kv", KeyValueBackend.KV_2);
    }

    public Map<String, Object> readRuntime() {
        // Logical key: do not prepend mount or data/.
        VaultResponse response = kv.get("orders-api/runtime");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Missing secret orders-api/runtime");
        }
        return response.getData();
    }
}
```

The read call in this example maps to:

```text
GET /v1/app-kv/data/orders-api/runtime
```

With `KeyValueBackend.KV_2` chosen explicitly, the KV API in this example **already knows** to insert `data/`; it does not need to probe the KV version just to decide whether to add that segment. Still, **do not claim the entire application never calls mount-discovery APIs**: another starter, diagnostic CLI command, actuator/custom health check, or auto-configuration hook could still issue auxiliary requests.

### When Using `VaultTemplate.read(...)` Directly

```java
// Low-level API: caller passes the exact API path, already including KV v2's data/.
VaultResponse response = vaultTemplate.read(
        "app-kv/data/orders-api/runtime");
```

Unlike `opsForKeyValue(..., KV_2).get(...)`, the low-level call does not take a logical key and infer the KV version for you. The developer is responsible for building the path and handling the KV v2 response structure.

### Three Common Mistakes

```java
// CORRECT: mount = app-kv, key = orders-api/runtime.
vaultTemplate.opsForKeyValue("app-kv", KeyValueBackend.KV_2)
             .get("orders-api/runtime");

// WRONG: duplicating data/ inside the KV_2 logical key.
vaultTemplate.opsForKeyValue("app-kv", KeyValueBackend.KV_2)
             .get("data/orders-api/runtime");

// WRONG: duplicating mount inside the logical key.
vaultTemplate.opsForKeyValue("app-kv", KeyValueBackend.KV_2)
             .get("app-kv/orders-api/runtime");
```

Never add policies to legitimize malformed paths constructed by Java bugs.

## 7. Spring Cloud Vault and Integrations That May Call APIs Before Loading Secrets

**Spring Vault** is the Vault access library for Java applications. **Spring Cloud Vault** adds configuration loading from Vault into the Spring Environment. In a system using Spring Cloud Vault, startup may need to:

1. Initialize the Vault connection.
2. Authenticate the workload to obtain a token.
3. Determine backends/contexts/profiles to load; depending on config and version, it may inspect metadata or mount info.
4. GET one or more corresponding KV API paths.
5. Renew or re-login per session lifecycle as needed.

Illustrative configuration—check the Spring Cloud Vault version in use:

```yaml
spring:
  cloud:
    vault:
      kv:
        enabled: true
        backend: app-kv
        backend-version: 2
```

This config expresses the intent to use KV v2 mount `app-kv`. Context/profile properties, config-import behavior, and auxiliary requests can differ across Spring Cloud Vault/Spring Boot versions. Therefore, when startup hits `403`, inspect **every context and endpoint the integration requested**, not just a single `VaultTemplate.get()` call in application code.

### Example of Reading Multiple Contexts

Suppose the application is configured to read:

```text
app-kv/data/application
app-kv/data/orders-api
app-kv/data/orders-api/production
```

These are **illustrative paths**: actual paths depend on how the system composes backend, application name, profile separator, and contexts. Policies must match the API paths **actually emitted**. If the workload is only permitted to read `app-kv/data/orders-api` while the integration also tries to read `app-kv/data/application`, the startup error may stem from **an extra context** rather than a mount-discovery endpoint.

To resolve it, verify which contexts are genuinely needed, disable unused contexts, or grant `read` on the exact approved paths. **Never open `app-kv/data/*`** just because you are unsure which contexts the client queries.

### Other Auxiliary APIs That May Appear

| API path | Why a client/tool might call it | Common capability/control |
| --- | --- | --- |
| `auth/kubernetes/login` or `auth/approle/login` | Workload logs into Vault | Evaluated by auth method/role; not permission to read auth role config |
| `auth/token/lookup-self` | Inspect current token info/TTL | Typically `read`, often granted by `default` policy |
| `auth/token/renew-self` | Session manager requests token renewal | Typically `update`, also subject to renewable/max TTL |
| `sys/capabilities-self` | Tool checks effective capabilities on requested paths | Typically `update`; does not grant rights on the checked paths |
| `sys/internal/ui/mounts/<path>` | UI/CLI/abstraction discovers mount when needed | Specific discovery/visibility logic; not mount-admin permission |
| `sys/health` | Health check if configured by app/monitor | Controlled per endpoint/deployment; does not prove secret-read access |
| `sys/mounts` | Secrets engine inventory or administration | Separate admin permission, not for KV runtime |

**This table shows possibilities, not a list every Spring Vault client always calls.** Grant only auxiliary permissions that your actual stack needs and approves. If the `default` policy is disabled, a session manager or diagnostic tool that previously worked may suddenly lack `lookup-self`/`renew-self`/`capabilities-self`; inspect the exact failing request before changing anything.

## 8. Sample Policy: Business Rights and Auxiliary Rights Kept Separate

Suppose `orders-api` needs to read KV v2 and call Transit encrypt, while its session manager needs to look up and renew its own token.

```hcl
# orders-api-runtime.hcl

# Read exactly one KV v2 secret.
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}

# Encrypt only; cannot decrypt or manage keys.
path "crypto/encrypt/orders-pii" {
  capabilities = ["update"]
}

# Only if session management genuinely needs these and lacks them via default.
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

This policy does not grant:

```text
sys/mounts
sys/mounts/*
auth/kubernetes/role/*
sys/policies/acl/*
app-kv/metadata/*
app-kv/data/payroll-api/*
crypto/keys/*
crypto/decrypt/orders-pii
```

A token with the policy above cannot call endpoints in the "not granted" list. In real systems, verify **all effective policies** so a second policy does not accidentally open broad paths.

### Should You Add an ACL for `sys/internal/ui/mounts/*`?

Do not add it reflexively. If a mount-discovery tool returns `403`:

1. Confirm the token holds the **business capability** on the exact path whose mount is being resolved, e.g., `app-kv/data/orders-api/runtime`.
2. Confirm the exact mount and namespace.
3. Verify the backend is truly KV v2 and the client is not building a malformed path.
4. Determine whether your client version/config can avoid preflight via explicit mount/backend-version settings.
5. If a specific Vault version/policy requires distinct permissions for that API, have operations verify official docs and keep scope tight before altering ACLs.

The goal is not "make every internal API return 200", but to ensure **required business requests** succeed under the right identity and least-privilege policy.

## 9. Transit, PKI, and Database: API Paths Depend on the Secrets Engine

Another mistake is thinking every engine uses `data/`, or that knowing a mount grants access to every endpoint under that mount.

| Engine/mount | Business request | Typical ACL capability | Admin endpoints to separate |
| --- | --- | --- | --- |
| KV v2 `app-kv/` | GET `app-kv/data/orders-api/runtime` | `read` | `sys/mounts/app-kv`, metadata edits/version deletion |
| Transit `crypto/` | POST `crypto/encrypt/orders-pii` | `update` | `crypto/keys/orders-pii` |
| PKI `pki-int/` | POST `pki-int/issue/orders-client` | `update` | `pki-int/roles/orders-client`, CA/issuer management |
| Database `db-prod/` | GET `db-prod/creds/orders-ro` | `read` | `db-prod/roles/orders-ro`, `db-prod/config/...` |

Example separate business policies—**do not merge unless the same workload owns both responsibilities**:

```hcl
path "pki-int/issue/orders-client" {
  capabilities = ["update"]
}

path "db-prod/creds/orders-ro" {
  capabilities = ["read"]
}
```

A PKI role still constrains domains/SANs/TTLs after Vault ACLs allow calling `issue/`. A database role still runs user-creation and lease logic. **Discovering a mount** or **holding a valid token** does not prove every certificate or DB credential request will succeed.

## 10. CLI Checks: Same Goal, Different Auxiliary Requests

Suppose a developer runs:

```bash
# KV CLI utilities may need to identify the mount and KV version.
vault kv get -mount=app-kv orders-api/runtime
```

In certain versions/configs, the CLI may call a preflight API like `sys/internal/ui/mounts/<path>` to decide how to construct the request. Thus, **a CLI error does not automatically mean Java `VaultTemplate` issues the exact same request sequence**.

To check capabilities at the actual path:

```bash
# Run with the test workload token (not root).
vault token capabilities app-kv/data/orders-api/runtime
vault token capabilities app-kv/metadata/orders-api
vault token capabilities crypto/encrypt/orders-pii

# Mount-admin endpoint is not a permission runtime needs.
vault token capabilities sys/mounts
```

Expected output for our example application token: `read` on the data key, `update` on Transit encrypt, and `deny` on metadata LIST/`sys/mounts` if no other policy grants them. `vault token capabilities` itself calls `sys/capabilities-self`; if the token lacks inspection rights, that diagnostic step can fail without proving the secret-read ACL is broken.

Operators can inspect policies and inventory using an administrative identity:

```bash
# For authorized operators only.
vault policy read orders-api-runtime
vault secrets list -detailed
```

Never grant these administrative permissions to the application token just because diagnostic CLI commands are run inside a Pod.

### When Observing Actual HTTP Requests

In a test environment, operators can cross-reference utility commands against endpoints:

```text
GET /v1/sys/internal/ui/mounts/app-kv
GET /v1/app-kv/data/orders-api/runtime
```

Verify requests via audits/traces in a way that **never leaks tokens or secrets**. Calling internal APIs directly is only for diagnostics and verification on the active Vault version; do not build long-term business dependencies on internal endpoints without an explicit support contract.

## 11. Diagnosing `403` and Preflight Errors by Exact Request

A `permission denied` message is not enough to conclude KV lacks `read`. Pinpoint **which request** returned the error:

| Failing request | Causes to examine | Resolution |
| --- | --- | --- |
| `auth/kubernetes/login` | Wrong JWT, ServiceAccount, Vault auth role, audience, or auth mount | Fix identity/auth config; not a secret ACL issue yet |
| `sys/internal/ui/mounts/<path>` | Token cannot see target path/mount, wrong namespace, wrong mount, backend detection, or preflight logic | Check target API path, mounts/options, effective policies; avoid opening `sys/*` |
| `sys/mounts` | Runtime token lacks mount-admin rights | Usually expected; remove inventory calls from runtime |
| `app-kv/data/orders-api/runtime` | Missing `read` on data path, wrong mount, or invalid token | Verify KV v2 path and ACL |
| `app-kv/metadata/orders-api` (LIST) | Has `read` on data but lacks `list` on metadata prefix | Grant `list` only if business logic genuinely needs it |
| `auth/token/lookup-self` | Missing self-lookup permission or expired token | Inspect session/default policy and token |
| `auth/token/renew-self` | Missing `update` or non-renewable/maxed-out token | Use the right renew/re-login strategy |
| `sys/capabilities-self` | Self-check tool lacks auxiliary permission | Use an admin-approved check method; do not assume KV GET is broken |
| `pki-int/issue/orders-client` | Missing `update` or PKI role rejects payload | Separate ACL errors from domain/SAN/TTL rules |
| `db-prod/creds/orders-ro` | Missing `read` or database role/backend failure | Separate policy issues from credential issuance |

Besides `403`, a `404` on a discovery endpoint can stem from a non-existent path/mount, wrong namespace, or visibility restrictions. A `404` on KV GET can also mean a missing key/version. Never use **a single status code** alone to declare a policy right or wrong; combine API path, HTTP code, Vault audit, backend state, and client config.

### Ordered Troubleshooting Workflow

1. **Capture the request trace:** which endpoint actually failed—discovery, token self API, or KV GET?
2. **Check connectivity:** Vault address, cluster, namespace, auth mount, and exact workload token.
3. **Confirm the mount:** does `app-kv/` actually exist as KV v2 in that namespace/cluster?
4. **Inspect how the abstraction builds paths:** SDK version, backend config, context/profile, and preflight calls.
5. **Inspect the ACL on the target path:** `app-kv/data/orders-api/runtime`, not just `app-kv/orders-api/runtime`.
6. **Check auxiliary permissions when needed:** self lookup/renew/capabilities and status of the `default` policy.
7. **Test positive/negative cases:** token reads the right key cleanly, fails on other keys and admin operations.
8. **Fix only the right layer:** client path bug → code/config, ACL error → policy, wrong mount → deployment config, auth error → identity.

## 12. Integration Testing: Verify Auxiliary Calls and Least Privilege

Set up a dedicated Vault test instance or integration namespace with:

- KV v2 mount `app-kv/`, containing test key `orders-api/runtime`.
- A Kubernetes/AppRole auth role issuing tokens with the narrow `orders-api-runtime` policy.
- Test Transit mount `crypto/` with key `orders-pii` if needed.
- Spring Vault `VaultTemplate` explicitly using `KeyValueBackend.KV_2`.
- An independent Spring Cloud Vault/CLI test config to observe cases where mount preflight occurs.
- A test operations account for provisioning mounts, policies, and fixtures, separate from the runtime token.

| Test | Expected result | What to observe |
| --- | --- | --- |
| Valid workload login | Succeeds | Auth method/role issues the right token |
| `VaultTemplate.opsForKeyValue("app-kv", KV_2).get(...)` | Reads test data successfully | Data API path and `read` capability |
| Self-check/mount discovery when client requires it | Behaves consistently with permissions and Vault config | Actual preflight paths emitted, not assumptions |
| Runtime token accesses `sys/mounts` | Denied by ACL | No mount inventory/admin permissions |
| Runtime LIST `app-kv/metadata/orders-api` | Denied | No `list` granted when reading a fixed key |
| Runtime GET `app-kv/data/payroll-api/runtime` | Denied | Secret isolation across workloads |
| Runtime POST `crypto/encrypt/orders-pii` | Succeeds if needed | Only required Transit capability |
| Runtime POST `crypto/decrypt/orders-pii` | Denied if unnecessary | No excess decrypt permission |
| Disable self-check helper rights in test | Capability command may fail while KV GET still passes | Do not confuse auxiliary APIs with data permissions |
| Intentional wrong mount or `KV_1`/`KV_2` in test | Fails with clear diagnostics | Catches config bugs instead of widening policies |

In particular, negative tests must target **valid mounts and keys**; a `404` from a missing resource cannot substitute for an ACL denial test. Tests should verify specific authorization error codes and operation context, not merely assert "an exception occurred".

### How to Inspect Requests Emitted by Java

In integration tests using a Vault test container or isolated environment, capture HTTP paths via HTTP client instrumentation or securely configured Vault audits. Compare actual traffic:

```text
Expected for explicit KV_2 read:
  GET /v1/app-kv/data/orders-api/runtime

Possible preflight from another component:
  GET /v1/sys/internal/ui/mounts/<path>

Possible session call:
  GET  /v1/auth/token/lookup-self
  POST /v1/auth/token/renew-self
```

Do not write tests asserting every Spring Vault version must always call (or never call) `sys/internal/ui/mounts`. Verify the **behavior of the selected version/component** and update expectations under controlled SDK upgrades.

## 13. Monitoring and Protecting Mount Metadata

Even though discovery APIs do not return secret contents, **mount names, engine types, paths, and options** still reveal system architecture. Therefore:

1. Grant discovery/inventory access strictly as needed; never enable Vault-wide admin APIs for runtime.
2. Separate application identities from operations/IaC identities allowed to modify mounts, auth methods, and ACL policies.
3. Protect Vault audit logs; request paths, token accessors, and workload details can still be sensitive even when secret values are redacted.
4. Never log Vault tokens, SecretIDs, ServiceAccount JWTs, private keys, DB passwords, or secret payloads while debugging preflight calls.
5. Track `403` errors separately by **endpoint category**: auth, discovery, KV data, KV metadata, Transit, PKI, and token self-service.
6. Alert on sudden spikes in `sys/mounts` or `sys/internal/ui/mounts` requests from workloads not designed to perform mount discovery.
7. When upgrading Spring Vault/Spring Cloud Vault or Vault server, re-run integration tests to catch changes in auxiliary calls, loaded contexts, and KV backend detection.

The most useful monitoring tells you **which request occurred and why**, rather than reporting "Vault unreachable" for every error. When a new preflight call appears after an upgrade, you can fix the configuration accurately instead of leaving a broad policy permanently open.

## 14. Practice Exercises

### Exercise 1 — KV v2 GET Returns `403` Even Though Policy Has "Right Secret Name"

Vault mounts KV v2 at `config-kv/`. Code calls:

```java
vaultTemplate.opsForKeyValue("config-kv", KeyValueBackend.KV_2)
             .get("checkout-api/payment");
```

The current policy has `path "config-kv/checkout-api/payment" { capabilities = ["read"] }`. Should `sys/mounts/*` be granted to fix it?

<details>
<summary>Suggested answer</summary>

No. The actual KV v2 API is `GET /v1/config-kv/data/checkout-api/payment`. Fix the policy to:

```hcl
path "config-kv/data/checkout-api/payment" {
  capabilities = ["read"]
}
```

No mount-admin permissions are needed. Verify using the workload token and an existing key.

</details>

### Exercise 2 — Error at `sys/internal/ui/mounts`

The CLI or integration layer returns a preflight error when querying `sys/internal/ui/mounts/config-kv`. Should the first step be adding `read` on `sys/internal/ui/mounts/*`?

<details>
<summary>Suggested answer</summary>

No. First verify mount/namespace, workload token, policy on the **business API path**, and how the client builds requests. Discovery APIs have specific visibility/permission rules; opening internal wildcards is not the default solution. Where applicable, configure backend/version explicitly and inspect emitted requests via audit logs.

</details>

### Exercise 3 — Does `list` Reveal the KV Version?

A token has `list` at `config-kv/metadata/checkout-api`. Can you conclude the token is allowed to inspect the full mount inventory or read KV values under that prefix?

<details>
<summary>Suggested answer</summary>

No. `list` on KV v2 metadata only lists **key names** under the prefix; it does not grant `sys/mounts`, does not grant read access to `data/<key>`, and is unrelated to mount-discovery APIs.

</details>

### Exercise 4 — Spring Cloud Vault Tries to Load Extra Contexts

A runtime app needs `app-kv/data/orders-api`, yet the configuration loader also calls `app-kv/data/application` and gets `403`. Must you open `app-kv/data/*`?

<details>
<summary>Suggested answer</summary>

No. Check which contexts are genuinely needed. Disable or adjust unnecessary contexts, or grant `read` only on approved paths. Never open wildcards simply because an abstraction composes multiple contexts automatically.

</details>

### Exercise 5 — Mount Inventory vs. Runtime

An operator runs `vault secrets list -detailed` successfully, yet the `orders-api` token cannot call `GET /v1/sys/mounts`. Is this an ACL bug for the service?

<details>
<summary>Suggested answer</summary>

No. This is the intended separation of duties: inventory and secrets-engine management belong to operator identities, while the application only holds rights to call business endpoints like `app-kv/data/orders-api/runtime`. The two tokens carry different policies.

</details>

### Exercise 6 — CLI Capability Check Fails While Java GET Works

A token is denied when running `vault token capabilities ...`, while `VaultTemplate` successfully reads its permitted secret. Can this happen?

<details>
<summary>Suggested answer</summary>

Yes. The capability-lookup tool may require access to `sys/capabilities-self`, an auxiliary endpoint distinct from KV GET. If the token omits `default` or lacks that permission, the tool can fail. Do not treat the tool failure as proof the token lacks KV rights; use an administrator-approved inspection method.

</details>

## 15. Checklist Before Granting Permissions to "Internal" APIs

1. **Do you know the actual request?** Distinguish login, mount discovery, KV GET, metadata LIST, token self APIs, and admin APIs.
2. **Are mount and namespace right?** Mount names can be custom and multi-segment; never guess from example names like `secret/`.
3. **Is the backend version right?** KV v2 uses `data/`/`metadata/`, while KV v1 maps paths differently.
4. **Which abstraction emitted the request?** `VaultTemplate`, Spring Cloud Vault, CLI, health check, or custom code?
5. **Can mount/version/context be configured explicitly?** Avoid unnecessary discovery when the system already manages that configuration.
6. **Is the business ACL accurate?** `read` on `app-kv/data/<key>`; Transit encrypt `update` on `crypto/encrypt/<key>`; PKI issue `update` on `pki-int/issue/<role>`.
7. **Are auxiliary permissions genuinely needed?** Only add token lookup/renew/capability checks required by the deployed session/tooling and current policies.
8. **Are UI APIs confused with admin APIs?** `sys/internal/ui/mounts` is not `sys/mounts`; never grant `sys/*` or `sudo` to runtime by reflex.
9. **Were boundaries tested?** Runtime reads its exact secret yet cannot manage mounts, read other secrets, or list metadata.
10. **Is auditing safe enough?** Log request types and status codes for diagnosis, never tokens, secrets, private keys, or sensitive data.

**Remember:** Abstractions may call **auxiliary APIs before fetching a secret**, yet that does not turn every auxiliary API into a permission applications must hold. In Spring Vault, align **actual requests – mount and engine version – token effective policies – capabilities on the exact API path**. Doing so resolves preflight/`403` errors accurately, preserves least privilege for workloads, and keeps secret access cleanly separated from Vault administration.
