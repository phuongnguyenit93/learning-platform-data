# Matching Policy Paths with Actual Mount Paths in Spring Vault

In **HashiCorp Vault**, an ACL policy does not grant permissions based on the "secret name" a developer sees in the UI or CLI. It grants permissions based on the **actual API path** Vault receives when the application calls it. As a result, a Java service using **Spring Vault** can authenticate successfully, hold the `read` capability, and still receive `403 permission denied` if the policy points to the wrong **mount path**, the wrong secrets-engine subpath, or the wrong namespace.

This lesson belongs to the **Access Control** chapter and focuses on accurately mapping the mount path configured in Vault, the logical path used by the application, the actual HTTP endpoint, and the `path` in the policy. We will practice with `VaultTemplate` and KV v1/KV v2, then extend to Transit encryption, PKI, dynamic secrets, tokens, and leases. The goal is to find *the exact path that needs permission*, verify access using the workload identity, and resolve errors without broadening permissions "just to make it work".

## 1. Learning Outcomes

After this lesson, you can:

- Clearly distinguish **mount path**, **logical key path**, **API path**, and **ACL policy path**.
- Look up the exact mount name and KV version instead of assuming every mount is named `secret` or runs KV v2.
- Derive KV v2 endpoints `data/`, `metadata/`, `delete/`, `undelete/`, and `destroy/` from specific operations.
- Map `opsForKeyValue(...)` arguments in Spring Vault to the path Vault receives.
- Write policies for Transit, PKI, or database secrets engines mounted under custom names.
- Spot errors caused by wrong mount, wrong namespace, wrong engine version, bad wildcards, or missing capabilities.
- Design positive and negative tests using the actual token issued to the workload.

## 2. Four Paths That Are Easily Confused

Suppose the operations team mounts KV v2 at `platform-kv/`. A service `orders-api` needs to read the logical secret `orders-api/runtime`.

| Concept | Value in example | Who uses it? |
| --- | --- | --- |
| **Mount path** | `platform-kv/` | Used by Vault to route requests to the secrets engine |
| **Logical key path** | `orders-api/runtime` | Used by the CLI and Spring Vault KV utility APIs to identify the secret |
| **HTTP API path** | `/v1/platform-kv/data/orders-api/runtime` | The request Vault actually receives when reading KV v2 |
| **ACL policy path** | `platform-kv/data/orders-api/runtime` | The `path` block in a policy, without the `/v1/` prefix |

The mental formula for KV v2 is:

```text
HTTP path = /v1/ + <mount path> + /data/ + <logical key path>

Example:
  Mount:     platform-kv/
  Key:       orders-api/runtime
  API:       GET /v1/platform-kv/data/orders-api/runtime
  Policy:    path "platform-kv/data/orders-api/runtime"
```

With **KV v1**, the path has no `data/` segment; with **Transit**, **PKI**, and other engines, the portion after the mount follows its own API rules. Therefore, the formula above **applies only to reading/writing KV v2 values**, not as a universal rule for every Vault endpoint.

```mermaid
flowchart TD
    A["Java: get('orders-api/runtime')"] --> B["Spring Vault: backend='platform-kv', KV_2"]
    B --> C["GET /v1/platform-kv/data/orders-api/runtime"]
    C --> D{"Vault ACL"}
    E["path 'platform-kv/data/orders-api/runtime': read"] --> D
    D -->|Allowed| F["KV v2 mount: platform-kv/"]
    D -->|Wrong path or missing read| G["403 permission denied"]
```

Key point: the string `platform-kv` has no special meaning; it is simply the name chosen by the administrator when **enabling** the secrets engine. If the real environment mounts it at `kv-prod/`, a policy using `platform-kv/...` will not match even though the application still calls the same KV v2 engine type.

## 3. How Is the Mount Path Determined?

When enabling a secrets engine, an administrator chooses a mount path. Two systems running the same engine type with different mount names will have different API paths.

Examples:

| Engine type | Actual mount | Illustrative API path | Requirement |
| --- | --- | --- | --- |
| KV v2 | `platform-kv/` | `platform-kv/data/orders-api/runtime` | Read configuration |
| KV v1 | `legacy-secrets/` | `legacy-secrets/orders-api/runtime` | Read KV v1-style secret |
| Transit | `crypto/` | `crypto/encrypt/orders-pii` | Encrypt data |
| PKI | `pki-apps/` | `pki-apps/issue/orders-client` | Request certificates |
| Database | `db-prod/` | `db-prod/creds/orders-ro` | Request dynamic credentials |

Do not assume that:

- All KV engines live at `secret/`.
- All Transit engines live at `transit/`.
- All PKI engines live at `pki/` or `pki_int/`.
- The key name in the CLI already contains every segment required in the policy.

A mount name can be a **multi-segment path**, such as `teams/finance/kv/`. In that case, for a KV v2 secret `orders-api/runtime`:

```hcl
path "teams/finance/kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

Never split the mount at the first `/` to take `teams/`, and never repeat part of the mount inside the logical key. The mount boundary lives in **Vault configuration**, not in guessing directory names.

### Verify the Mount Instead of Guessing

An administrator or diagnostic account with appropriate permissions can inspect mounts via the CLI:

```bash
# Run with an operations identity permitted to list mounts.
vault secrets list -detailed
```

The output includes fields such as **Path**, **Type**, and **Options**. For KV, options typically show the backend version (for example `version:2`). Cross-check:

1. **Path:** is the actual mount named `platform-kv/`, `secret/`, or something else?
2. **Type:** is it actually `kv`, `transit`, `pki`, `database`, or another engine?
3. **Options:** is KV version 1 or version 2?
4. **Namespace:** are you listing mounts in the exact namespace the application accesses?

Application workloads **do not necessarily have permission to list mounts**; that is completely normal. When you cannot run the command above, obtain mount details from administrator-verified deployment configs or ask the operations team to check. Do not grant `sys/mounts/*` just so an application can read a secret.

## 4. KV v1 and KV v2: Same Key, Different Policy Paths

This is the most common mismatch when deploying Spring Vault. Suppose the logical key is `orders-api/runtime`.

### KV v1

If mount `legacy-secrets/` is KV v1, reading the secret uses the API:

```text
GET /v1/legacy-secrets/orders-api/runtime
```

Corresponding policy:

```hcl
path "legacy-secrets/orders-api/runtime" {
  capabilities = ["read"]
}
```

With this KV v1 API, **do not add** `data/`. Inserting a `data/` segment because you saw a KV v2 example can point the request to a different key or the wrong expected API.

### KV v2

If mount `platform-kv/` is KV v2, reading the same logical key uses the API:

```text
GET /v1/platform-kv/data/orders-api/runtime
```

Corresponding policy:

```hcl
path "platform-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

It is **incorrect** to write only:

```hcl
# ANTI-PATTERN: missing the data/ segment for KV v2.
path "platform-kv/orders-api/runtime" {
  capabilities = ["read"]
}
```

Or:

```hcl
# ANTI-PATTERN: manually adding /v1/ to the ACL path.
path "/v1/platform-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

Paths in an ACL `path` block are written **relative to the API root**, so there is no `/v1/` and usually no leading `/`.

### KV v2 Operations Reference Table

| Operation | HTTP API path (omitting `/v1/`) | Typical capability needed |
| --- | --- | --- |
| Read a version's value | `platform-kv/data/orders-api/runtime` | `read` |
| Create a new secret | `platform-kv/data/orders-api/runtime` | `create` |
| Update an existing secret's value | `platform-kv/data/orders-api/runtime` | `update` |
| Soft-delete the latest version | `platform-kv/data/orders-api/runtime` via DELETE | `delete` |
| Read metadata/version history | `platform-kv/metadata/orders-api/runtime` | `read` |
| List key names under a prefix | `platform-kv/metadata/orders-api` | `list` |
| Soft-delete specified versions | `platform-kv/delete/orders-api/runtime` | `update` |
| Undelete soft-deleted versions | `platform-kv/undelete/orders-api/runtime` | `update` |
| Permanently destroy specified versions | `platform-kv/destroy/orders-api/runtime` | `update` |
| Delete metadata and all versions | `platform-kv/metadata/orders-api/runtime` via DELETE | `delete` |

Two points require special care:

- `list` for KV v2 is evaluated on the **`metadata/`** branch, not `data/`. Having `read` on a secret does not allow listing keys in the directory.
- "Delete" operations use **different endpoints** and can require different capabilities. `delete` on `data/` does not include `update` on `destroy/`.

### Three Independent Policies for Three Requirements

Configuration-reading service only:

```hcl
# orders-api-read.hcl
path "platform-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

Rotation job that can create or update this secret:

```hcl
# orders-config-writer.hcl
path "platform-kv/data/orders-api/runtime" {
  capabilities = ["create", "update"]
}
```

Directory secret-name inventory tool, **only if genuinely needed**:

```hcl
# orders-secret-inventory.hcl
path "platform-kv/metadata/orders-api" {
  capabilities = ["list"]
}

# If the tool must list across nested levels underneath.
path "platform-kv/metadata/orders-api/*" {
  capabilities = ["list"]
}
```

These three policies should not be merged into the runtime token of `orders-api` when the service only needs `read`. Unnecessary permissions both enlarge the blast radius and make it harder to analyze why a request is allowed.

## 5. How Does Spring Vault Map Mount Paths?

In Spring Vault, `VaultTemplate` supports operations using full API paths or via the dedicated KV API. This difference determines how paths are written in Java.

### Recommended Approach for KV v2: `VaultKeyValueOperations`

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
        // "platform-kv" is the MOUNT, not the key name.
        // KV_2 tells Spring Vault to use the KV v2 data/ API.
        this.kv = vaultTemplate.opsForKeyValue(
                "platform-kv",
                KeyValueBackend.KV_2);
    }

    public Map<String, Object> loadRuntime() {
        // "orders-api/runtime" is the KEY inside the mount.
        VaultResponse response = kv.get("orders-api/runtime");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing configuration orders-api/runtime");
        }
        return response.getData();
    }
}
```

Spring Vault sends the read request to the corresponding path:

```text
GET /v1/platform-kv/data/orders-api/runtime
```

Therefore, the policy must match **`platform-kv/data/orders-api/runtime`**. You pass the mount name once in `opsForKeyValue(...)` and pass the relative key in `get(...)`.

### Three Common Mistakes in Code

```java
// CORRECT: backend is the mount, key is the relative path inside KV v2.
vaultTemplate.opsForKeyValue("platform-kv", KeyValueBackend.KV_2)
             .get("orders-api/runtime");

// WRONG: repeating the mount name inside the key.
vaultTemplate.opsForKeyValue("platform-kv", KeyValueBackend.KV_2)
             .get("platform-kv/orders-api/runtime");

// WRONG: manually adding data/ inside the key when KV_2 is already selected.
vaultTemplate.opsForKeyValue("platform-kv", KeyValueBackend.KV_2)
             .get("data/orders-api/runtime");
```

The two incorrect calls result in API paths with a **duplicated mount** or **duplicated `data/`**. ACLs must never be granted to "legitimize" paths misconstructed in code; fix how the request is built immediately.

### When Calling `VaultTemplate.read(...)` Directly

```java
// Low-level call: pass the API path already including KV v2's data/.
VaultResponse raw = vaultTemplate.read(
        "platform-kv/data/orders-api/runtime");
```

With the low-level API, the developer chooses the exact endpoint and handles the KV v2 response structure (including backend data/metadata nesting). Do not confuse `raw.getData()` from a low-level call with the unwrapped data returned by `VaultKeyValueOperations`.

With **KV v1**, the utility API must be declared accordingly:

```java
VaultKeyValueOperations legacyKv = vaultTemplate.opsForKeyValue(
        "legacy-secrets",
        KeyValueBackend.KV_1);

VaultResponse legacy = legacyKv.get("orders-api/runtime");
```

Correspondingly, the KV v1 ACL matches `legacy-secrets/orders-api/runtime`. Using `KV_2` against a KV v1 mount (or vice versa) cannot be fixed merely by changing policies; the right backend version must be selected.

### Spring Vault and Spring Cloud Vault

The two libraries are related, but their configuration mechanisms should not be conflated:

- **Spring Vault** provides `VaultTemplate`/`VaultOperations`; the KV mount is passed into `opsForKeyValue("platform-kv", ...)` or direct paths.
- **Spring Cloud Vault** has an integration layer that loads configuration from Vault into the Spring environment and defines its own backend/context properties. If a system uses automatic configuration loading, check the **actually configured backend** and the **context/profile appended to the key**, rather than inferring paths solely from code calling `VaultTemplate`.

For example, if an application changes its backend from `secret` to `platform-kv`, while the deployed policy still reads `secret/data/orders-api/runtime`: even though the key name did not change, requests to the new mount will no longer match the old ACL.

## 6. Custom Mounts in Transit, PKI, and Dynamic Secrets

The `data/` segment is not a universal Vault prefix. Each secrets engine defines its own set of endpoints **after the mount**.

### Transit Mounted at `crypto/`

If a service calls the encryption endpoint using key `orders-pii`:

```text
POST /v1/crypto/encrypt/orders-pii
```

Policy for encryption only:

```hcl
path "crypto/encrypt/orders-pii" {
  capabilities = ["update"]
}
```

If the same Transit engine were mounted at `transit/`, the policy would be `transit/encrypt/orders-pii`; when mounted at `crypto/`, `transit/encrypt/...` will not match. Never add `data/` or grant `crypto/*` to solve this error. Performing an encrypt operation also does not require administrative rights on `crypto/keys/orders-pii`.

### PKI Mounted at `pki-apps/`

A job requesting certificates using role `orders-client` calls:

```text
POST /v1/pki-apps/issue/orders-client
```

Policy:

```hcl
path "pki-apps/issue/orders-client" {
  capabilities = ["update"]
}
```

The ACL limits which endpoint can be called, while the **PKI role** further constrains domains, SANs, TTL, and certificate attributes. A policy on the right path still does not guarantee Vault will issue every certificate request; the request must also satisfy the role's rules.

### Database Dynamic Secrets Mounted at `db-prod/`

An application fetches short-lived credentials through:

```text
GET /v1/db-prod/creds/orders-ro
```

Policy:

```hcl
path "db-prod/creds/orders-ro" {
  capabilities = ["read"]
}
```

The response may include a **lease ID** and the credential's lifetime. A lease is not part of the mount name or logical key; it is a dynamic output issued by the backend. When designing renewal/revocation, check dedicated lease endpoints and permissions—do not assume `read` on `db-prod/creds/...` authorizes managing all leases.

### Auth Mounts Also Have Their Own Paths

Authentication methods like Kubernetes usually live under the `auth/` path namespace, e.g., `auth/kubernetes/login`. Some deployments register an auth method under a custom name such as `auth/aks-prod/`. That is an **auth mount**, not a KV secrets engine; a policy for `platform-kv/data/...` does not govern whether an application may configure `auth/aks-prod/role/...`.

Once Spring Vault logs in with the workload identity, the resulting token is used for subsequent requests. The path for the **login** step and the path for the **KV read** step must be diagnosed separately.

## 7. Namespace, Cluster, and Environment: Three Factors Affecting the Real Path

### Vault Namespace

In deployments supporting **Vault namespaces**, requests may carry a namespace in client configuration or headers. For example, suppose the workload operates in namespace `org/payments`, where `platform-kv/` is mounted.

The KV v2 path **relative within the namespace** remains:

```hcl
path "platform-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

Do not prepend `org/payments/platform-kv/data/...` inside a policy defined in that namespace just because the namespace is `org/payments`. Verify how the client sets the namespace, where the policy is defined, and the actual mount within that same namespace scope. A namespace is not an arbitrary folder prefixed onto secret keys.

### Right Cluster and Right Environment

An organization may run multiple Vault clusters or environments with different mount names:

| Where it runs | KV v2 mount | Logical key | Policy path to use |
| --- | --- | --- | --- |
| Dev | `kv-dev/` | `orders-api/runtime` | `kv-dev/data/orders-api/runtime` |
| Staging | `kv-stage/` | `orders-api/runtime` | `kv-stage/data/orders-api/runtime` |
| Production | `platform-kv/` | `orders-api/runtime` | `platform-kv/data/orders-api/runtime` |

These names are purely illustrative; **there is no default convention** forcing every system to name mounts this way. If sharing an HCL template and substituting mount variables per environment, review the final rendered output before loading the policy. The Vault client config variable, actual mount path, and policy for **that exact environment** must stay consistent.

### Mount Paths Can Change During System Migrations

If a secrets engine is moved or re-mounted at a different path, **all three** may need updating:

1. The backend/mount called by the application.
2. The `path` entries in ACL policies and permissions assigned to workloads.
3. Tests and operational runbooks using CLI/API paths.

Changing only the Spring Vault config can redirect requests to a different mount while the token still carries policies for the old mount. Never patch around it with `path "*"`; keep mount names synchronized according to the deployment design.

## 8. Wildcards Only Work After Writing the Right API Prefix

Vault ACLs support path patterns with `*` (suffix glob) and `+` (single path segment). These patterns **are not regular expressions**, nor do they automatically know that KV v2 requires `data/`.

Examples:

```hcl
# Valid for multiple KV v2 keys under orders-api; review the scope carefully.
path "platform-kv/data/orders-api/*" {
  capabilities = ["read"]
}

# The + sign represents a single path segment.
path "platform-kv/data/+/runtime" {
  capabilities = ["read"]
}
```

The first pattern allows reading multiple keys under `orders-api/`; the second can match both `orders-api/runtime` **and** `other-api/runtime`. Do not use the second pattern if a workload should only access its own secret.

Anti-pattern:

```hcl
# Wrong if the intent is to read all KV v2 secrets under orders-api:
# missing the data/ segment between mount and key.
path "platform-kv/orders-api/*" {
  capabilities = ["read"]
}
```

Especially avoid policies like:

```hcl
# VERY BROAD: covers many APIs across the entire mount,
# potentially including data, metadata, and version-management endpoints.
path "platform-kv/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

Not only does it grant access across configuration keys, it risks exposing auxiliary KV v2 endpoints. Such a policy lets overly broad permissions mask the original mount/path mistake.

### What If Path Patterns Overlap?

Vault applies precedence rules to select the higher-priority path when multiple wildcard patterns match. When several policies contribute permissions for an effective path, permissions are evaluated according to combination rules and matching `deny` entries. **Do not assume** every matching prefix `path` simply adds permissions equally, or that inspecting one HCL file reveals a token's full permissions.

Instead of reasoning visually across many wildcards, check the **token's effective capabilities** on each protected path. For sensitive cases, using exact paths makes policies easier to audit and less error-prone.

## 9. Diagnosing `403` and `404` Errors in Order

Suppose the code:

```java
vaultTemplate.opsForKeyValue("platform-kv", KeyValueBackend.KV_2)
             .get("orders-api/runtime");
```

receives `403 permission denied`. Start by asking **what request Vault is actually receiving**, rather than adding capabilities in HCL.

| Symptom | Likely possibility | Focused check |
| --- | --- | --- |
| `403` even though policy has `read` | Policy targets `secret/data/...` while actual mount is `platform-kv/` | Compare mount name in code, Vault config, and `path` block |
| `403` with KV v2 | Has `read` on `platform-kv/orders-api/runtime` while request hits `platform-kv/data/...` | Add `data/` **in the policy**, not in the logical key passed to KV_2 |
| `403` on `list()` | Has permissions on `data/`, missing `list` on `metadata/` | Check the actual LIST endpoint |
| `403` only in production | Mount differs across environments, token bound to wrong policy, or different namespace | Compare client endpoint, namespace, auth role, and prod mount |
| `404` or no data found | Key/version does not exist, wrong mount, wrong path, or soft-deleted | Verify existence with an appropriate operations identity |
| `400`/backend error when switching KV_1–KV_2 | Client calls an endpoint mismatched with KV version | Check mount type/options and `KeyValueBackend` configuration |
| Transit `403` | Policy has `transit/encrypt/...` while actual mount is `crypto/` | Fix path to match current mount |
| PKI issuance fails | Wrong `issue/<role>` or request rejected by PKI role | Separate ACL errors from PKI role validation errors |
| Works with root token, fails with service token | Root token masks wrong workload policy | Test with token from the application's auth role |

A `403` result can also be caused by an expired/revoked token or another authorization-layer issue. Likewise, a `404` **does not prove** the policy is right. Examine mount, namespace, path, request method, identity, and backend state together.

Recommended diagnostic workflow:

1. **Read client configuration:** Vault address, namespace (if any), auth method/role, and backend name in Java.
2. **Identify the actual mount:** mount name and backend version from operations or an authorized mount listing.
3. **Reconstruct the API request:** HTTP method, path without `/v1/`, and KV v2 `data/`/`metadata/` segments.
4. **Cross-check attached policies:** do not look only at policy names in Git; verify effective policies on the workload identity.
5. **Test positive and negative requests:** the right endpoint must succeed; another workload's endpoint must be denied.
6. **Analyze remaining errors:** backend version, secret version, CAS, PKI role, token TTL, and lease state.

In logs/telemetry, record operation type, error code, correlation ID, and sufficient path context for diagnosis according to organizational security policy; **never log secret contents, tokens, or private keys**. Secret names themselves can also be sensitive, so consider redacting them in centralized logging systems.

## 10. Verifying Capabilities on the Right API Path

The following commands use a test environment that already has the KV v2 mount `platform-kv/`, key `orders-api/runtime`, and a token for `orders-api`. To load policies, the administrator uses an identity with policy-management rights:

```bash
# Run with an operations identity permitted to manage policies.
vault policy write orders-api-read orders-api-read.hcl
vault policy read orders-api-read
```

Once the auth role has the policy attached, log in as the workload or an equivalent test identity. Never print real tokens into logs or commit them to repositories. You can run:

```bash
# Requires the CLI to be using the test workload token.
# Expected: read.
vault token capabilities platform-kv/data/orders-api/runtime

# Expected: deny; the service does not need listing.
vault token capabilities platform-kv/metadata/orders-api

# Expected: deny; no access to another workload.
vault token capabilities platform-kv/data/payroll-api/runtime

# Expected: deny; cannot permanently destroy versions.
vault token capabilities platform-kv/destroy/orders-api/runtime

# Perform a real read request using the CLI with the right KV v2 mount.
vault kv get -mount=platform-kv orders-api/runtime
```

Note: `vault token capabilities` calls a self-inspection capability API; if the `default` policy is disabled and the token lacks permission to call that inspection endpoint, the check command can fail. In that case, use an administrator-authorized inspection method. **Do not grant overly broad runtime permissions just to make a diagnostic tool run.**

### Do Not Confuse CLI Paths with ACL Paths

These two commands illustrate the two path layers:

```bash
# The CLI works with the logical key under the mount.
vault kv get -mount=platform-kv orders-api/runtime

# The ACL checks the actual API path.
vault token capabilities platform-kv/data/orders-api/runtime
```

To test `list` capability, only when the workload needs that feature:

```bash
# LIST request maps to KV v2's metadata/.
vault kv list -mount=platform-kv orders-api
```

If the runtime token only has `read` on one key, this list command **should be denied**. That is a successful least-privilege test, not a bug to "fix" by granting `list`.

## 11. Designing Java Integration Tests

To accurately test `VaultTemplate` policy paths, an integration test suite should spin up a dedicated Vault test instance (or use a pre-provisioned integration Vault environment) with:

- A KV v2 mount **literally named `platform-kv/`**; pre-populate a test key `orders-api/runtime` with sample data.
- Policy `orders-api-read` granting only `read` on `platform-kv/data/orders-api/runtime`.
- A test auth role/token carrying that exact policy and no extra KV permissions.
- A Spring Vault client using `opsForKeyValue("platform-kv", KV_2)` and authenticating as the test identity.
- Test cases checking both **allowed paths** and **forbidden paths**.

| Test case | Request via Spring Vault/API | Expected |
| --- | --- | --- |
| Read exact key | GET `platform-kv/data/orders-api/runtime` | Succeeds, data readable |
| Read out-of-scope key | GET `platform-kv/data/payroll-api/runtime` | Denied by ACL |
| List keys | LIST `platform-kv/metadata/orders-api` | Denied by ACL |
| Overwrite runtime key | POST `platform-kv/data/orders-api/runtime` | Denied by ACL |
| Soft-delete key | DELETE `platform-kv/data/orders-api/runtime` | Denied by ACL |
| Destroy version | POST `platform-kv/destroy/orders-api/runtime` | Denied by ACL |
| Access with wrong mount config | GET `secret/data/orders-api/runtime` | Fails; flags misconfigured mount |

Run write/delete tests only on **dedicated fixtures**, avoiding real data. If a key or mount does not exist, a `404` does not replace a test confirming ACL denial. For negative cases, first ensure the resource and endpoint are properly provisioned, then assert the denial error returned to the restricted token.

When a mount is renamed, the test suite should fail if Java still calls the old mount or the policy has not been updated. That catches errors in CI instead of in production.

## 12. Practice Exercises: Finding the Right Path

### Exercise 1 — KV v2 with a Custom Mount

Vault has a KV v2 mount `apps-config/`. Service `checkout-api` needs to read key `checkout-api/payment-gateway` via `VaultKeyValueOperations`. Write the Java call and an ACL block.

<details>
<summary>Suggested answer</summary>

```java
VaultKeyValueOperations kv = vaultTemplate.opsForKeyValue(
        "apps-config", KeyValueBackend.KV_2);
VaultResponse response = kv.get("checkout-api/payment-gateway");
```

```hcl
path "apps-config/data/checkout-api/payment-gateway" {
  capabilities = ["read"]
}
```

Actual API: `GET /v1/apps-config/data/checkout-api/payment-gateway`. Do not add `apps-config/` or `data/` to the `get(...)` argument.

</details>

### Exercise 2 — Wrong KV Version

A legacy system has a KV v1 mount `old-secrets/`. A developer writes `opsForKeyValue("old-secrets", KV_2)` and policy `old-secrets/data/email/config`. Should that policy be kept?

<details>
<summary>Suggested answer</summary>

No. Verify that the mount is KV v1, choose `KeyValueBackend.KV_1`, and use policy `path "old-secrets/email/config"` with `read` for read access. If planning a **migration to KV v2**, switching the backend and policy requires a dedicated migration plan and test; never assume the engine already changed versions.

</details>

### Exercise 3 — Transit Mounted Under a Non-Default Name

An application needs to encrypt PII using key `customer-pii`, while Transit is mounted at `security-crypto/`. Which pattern fits: `transit/encrypt/customer-pii`, `security-crypto/data/customer-pii`, or `security-crypto/encrypt/customer-pii`?

<details>
<summary>Suggested answer</summary>

`path "security-crypto/encrypt/customer-pii" { capabilities = ["update"] }`. The endpoint is `POST /v1/security-crypto/encrypt/customer-pii`. Transit does not add `data/` like KV v2, and the mount name is not the default `transit/`.

</details>

### Exercise 4 — Listing in KV v2

A service has `read` at `apps-config/data/checkout-api/payment-gateway`, yet `vault kv list -mount=apps-config checkout-api` is denied. Is the policy wrong?

<details>
<summary>Suggested answer</summary>

Not necessarily. Reading a secret does not require `list`; listing calls `apps-config/metadata/checkout-api` and requires `list` there. If the service has no key-browsing feature, keep it denied. If there is a real requirement, add `list` on the appropriate `metadata/` prefix after review.

</details>

### Exercise 5 — Namespace and Nested Mount

Inside namespace `org/sales`, Vault mounts KV v2 at `teams/checkout/kv/`. The logical key is `checkout-api/runtime`. What is the right ACL path inside this namespace?

<details>
<summary>Suggested answer</summary>

`teams/checkout/kv/data/checkout-api/runtime`. The `org/sales` portion is handled through the Vault access namespace/context, not prepended to paths in policies defined within that namespace itself. The multi-segment mount must still be kept intact.

</details>

## 13. Checklist for Reviewing Mount Paths and Policies

Before deploying or fixing a `403` error, answer:

1. **Right place:** have the Vault address/cluster, environment, and client namespace been confirmed?
2. **Right mount:** was the mount name taken from actual configuration rather than habit (`secret`, `transit`, `pki`)?
3. **Right engine/version:** is it KV v1 or KV v2? What API paths do Transit, PKI, or database use?
4. **Right API path:** does KV v2 use `data/` for GET/POST, `metadata/` for list, and `destroy/` for destroying versions where appropriate?
5. **Right composition point:** is the key passed to `opsForKeyValue(..., KV_2)` truly the logical key, without repeating the mount or `data/`?
6. **Right policy path:** does the `path` block omit `/v1/`, use the right mount, and avoid overly broad wildcards?
7. **Right capabilities:** do `read`, `list`, `create`, `update`, `delete`, or special capabilities closely match the called endpoint?
8. **Right identity:** which policies does the workload token receive, does it have a valid TTL, and are there any unexpected policies?
9. **Right tests:** have both allowed requests and requests that must be denied been tested with a restricted token on test data?
10. **Right operational observability:** do audits/monitoring capture enough diagnostic context without exposing tokens, secrets, or private keys?

**Remember:** in Spring Vault, the `mount path` is where Vault begins routing the path, while the `ACL policy path` must match the **final API endpoint**. Once you align all four layers — **mount**, **logical key**, **HTTP API**, and **policy** — you can resolve authorization errors at their root cause and manage KV secrets, Transit encryption, PKI, and secret/token lifecycles more reliably while upholding the principle of least privilege.
