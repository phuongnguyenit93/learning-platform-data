# Mount Discovery Permissions Required by Repositories

## 1. Why Does Vault Repository Need Mount Detection?

In Spring Vault, Java applications commonly access HashiCorp Vault via `VaultTemplate`, KV operations (`VaultKeyValueOperations`), or repository layers storing objects by key. Before reading, writing, or listing data, the client must know **where the secrets engine is mounted** and **which API format that engine expects**. This is especially important between KV v1 and KV v2: identical logical paths translate to different HTTP paths, metadata endpoints, and authorization rules.

For example, an order-management application stores data at:

- **Mount:** `kv/`, where Vault attaches the KV secrets engine.
- **Application data path:** `apps/orders/`.
- **Object key:** `order-001`.
- **Logical path inside the application:** `apps/orders/order-001`.

On KV v2, reading values maps to `GET /v1/kv/data/apps/orders/order-001`, whereas listing key names uses `LIST /v1/kv/metadata/apps/orders`. `kv` is the mount, while `apps/orders/...` is the path inside the engine. Mixing these two parts leads to misconfiguration and broken permissions.

**Mount discovery** is the process by which a client or integration component determines which secrets engine serves a requested path, sometimes reading engine type and KV version metadata. Not every repository operation has to call a discovery API: when the backend and version are configured explicitly, some flows talk straight to the data API. Verify actual behavior based on your Spring Vault version, repository setup, and runtime configuration.

## 2. Three Permission Layers to Distinguish

| Layer | Path / Target | Purpose | Authorization Principle |
|---|---|---|---|
| Mount detection | Engine info at `kv/`, potentially via `sys/internal/ui/mounts/<path>` | Identify engine and select the proper API | Depends on client discovery mechanics and Vault's permission checks; never grant system-admin rights by default |
| Value access | KV v2: `kv/data/apps/orders/*` | Read, create, update, and delete values | Grant exact capabilities for the repository actions required |
| Metadata / listing access | KV v2: `kv/metadata/apps/orders` and needed subpaths | List keys, inspect version metadata if needed | Grant `list` or `read` intentionally; avoid broadening listing scope |

Understand two easily confused endpoints clearly:

**`sys/internal/ui/mounts/<path>`:** some Vault versions and clients query this internal path to detect the mount covering a specific secrets path. Vault evaluates access using permissions on the corresponding secrets path; writing ACLs directly against the internal endpoint is **not the default fix** for preflight errors. Nor should internal APIs be treated as stable contracts for regular business calls. When encountering 403s, check permissions on the real data path, how the client constructs URLs, and the Vault version first.

**`sys/mounts` and mount-administration endpoints:** reserved for listing, enabling/disabling, or configuring secrets engines. Those privileges generally belong to the Vault operations team. A repository storing application objects does not need to enable engines, list every mount, or alter mount settings just to execute CRUD.

A token that successfully reads `kv/data/apps/orders/order-001` yet cannot run `vault secrets list` is typically **properly following the principle of least privilege**, not suffering from a bug needing admin permissions.

## 3. How Do KV v1 and KV v2 Change ACL Paths?

Assume mount `kv/` and object key `apps/orders/order-001`.

| Operation | KV v1 | KV v2 | Capabilities Typically Needed |
|---|---|---|---|
| Read secret | `GET /v1/kv/apps/orders/order-001` | `GET /v1/kv/data/apps/orders/order-001` | `read` |
| Write new / update secret | `POST /v1/kv/apps/orders/order-001` | `POST /v1/kv/data/apps/orders/order-001` | `create` / `update` per case |
| List keys | `LIST /v1/kv/apps/orders` | `LIST /v1/kv/metadata/apps/orders` | `list` on listed path |
| Delete value | `DELETE /v1/kv/apps/orders/order-001` | `DELETE /v1/kv/data/apps/orders/order-001` | `delete` |
| Read version metadata | No KV v2 equivalent | `GET /v1/kv/metadata/apps/orders/order-001` | `read`, if actually used |

Note: `DELETE` on KV v2's `data` endpoint normally performs a **soft delete of the latest version**; erasing history uses different endpoints and permissions. Never grant `destroy`, `undelete`, or version-management permissions when the repository has no matching business need.

With KV v2, ACLs govern the **actual API path** (`data` / `metadata`), whereas in Spring Vault you typically pass the **logical path** without those segments. Manually inserting `data/` into logical keys or applying KV v1 policies to KV v2 causes confusing 403 or 404 errors.

## 4. Minimal Policies for a KV v2 Repository

Suppose Spring Vault explicitly targets mount `kv` and the application owns only keys under `apps/orders/`. A policy for a **read-only-by-ID** repository might start as:

~~~hcl
# orders-repository-read.hcl
path "kv/data/apps/orders/*" {
  capabilities = ["read"]
}
~~~

If the repository must create and update objects:

~~~hcl
# orders-repository-write.hcl
path "kv/data/apps/orders/*" {
  capabilities = ["create", "read", "update"]
}
~~~

If the application calls `deleteById` or equivalent deletion, add `delete` **on the exact `data` scope**. If executing `findAll` or listing key names, add `list` separately on metadata:

~~~hcl
# Add only when the repository genuinely needs to list keys.
# Includes both the directory path and child paths if nested traversal is needed.
path "kv/metadata/apps/orders" {
  capabilities = ["list"]
}

path "kv/metadata/apps/orders/*" {
  capabilities = ["list"]
}
~~~

Some libraries need to read metadata for **a specific key** to support version handling. Only in that case add `read` on `kv/metadata/apps/orders/*`; do not assume metadata `read` is mandatory for every KV v2 `get`.

A key consideration with `list`: listing returns **key names**, and Vault does not filter lists down to individual keys according to value-read ACLs. Partition paths by workload/tenant and restrict `list` on shared directories. Value-read access and key-name visibility are two independent security decisions.

Never use overly broad policies such as:

~~~hcl
# Never apply to ordinary workloads.
path "sys/*" {
  capabilities = ["read", "list", "sudo"]
}

path "kv/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
~~~

These permissions dramatically expand token scope beyond what a single repository needs.

## 5. Path from VaultRepository to the Mount

The diagram below shows possible execution paths. **The discovery branch depends on configuration and client version**, not a mandatory HTTP sequence for every repository.

~~~mermaid
flowchart TD
    A["Java service / repository"] --> B["Spring Vault: VaultTemplate / KV operations"]
    B --> C{"Mount and KV version already known?"}
    C -->|Yes| D["Build KV v1 or KV v2 URL"]
    C -->|No| E["Mount discovery / backend detection (if client supports it)"]
    E --> D
    D --> F{"Repository operation"}
    F -->|Read / write| G["Data API: KV v2 /data/..."]
    F -->|List| H["Metadata API: KV v2 /metadata/..."]
    G --> I["Vault evaluates token ACLs"]
    H --> I
    I --> J["Result or 403 / 404 error"]
~~~

Java example performing KV v2 operations with an explicit backend (for flows using `VaultTemplate`):

~~~java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

public class OrderSecretStore {

    private final VaultKeyValueOperations ordersKv;

    public OrderSecretStore(VaultTemplate vaultTemplate) {
        this.ordersKv = vaultTemplate.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public void save(String orderId, String state) {
        ordersKv.put("apps/orders/" + orderId, Map.of("state", state));
    }

    public VaultResponse find(String orderId) {
        return ordersKv.get("apps/orders/" + orderId);
    }
}
~~~

In this example:

1. `kv` is the mount name. `KV_2` specifies the API style explicitly.
2. `apps/orders/` is the data prefix, **not** a separate mount.
3. Policies for `save` require `create` or `update` on `kv/data/apps/orders/*`; `find` requires `read`.
4. The code illustrates KV operations matching repository behavior; when using repository interfaces / entity mapping, verify backend configuration and which methods the implementation actually calls.

**Data safety:** validate `orderId` formatting (e.g., alphanumeric characters and hyphens only) before concatenating into Vault paths. Never pass arbitrary user strings into prefixes that could reach outside the intended scope.

## 6. Proving Exact Permissions Needed by a Workload

Test using **the workload's token and namespace** (e.g., a token issued via Kubernetes auth or AppRole) instead of an operator root token. In a test environment, an admin enables the KV v2 mount once:

~~~bash
# Only an authorized operator account runs this setup.
vault secrets enable -path=kv -version=2 kv

vault policy write orders-repository-write orders-repository-write.hcl
~~~

Once the workload authenticates through its real auth method with matching `VAULT_ADDR` and `VAULT_TOKEN`:

~~~bash
# Using the exact workload token under test.
vault token capabilities kv/data/apps/orders/order-001
vault token capabilities kv/metadata/apps/orders

# Test with logical paths; Vault CLI maps KV v2 automatically.
vault kv put -mount=kv apps/orders/order-001 state=CREATED
vault kv get -mount=kv apps/orders/order-001

# Run only if business logic needs list and policy grants list.
vault kv list -mount=kv apps/orders/
~~~

Expected result: `data` capabilities match read/write needs; `metadata/apps/orders` shows `list` only if intentionally granted. `vault token capabilities` verifies path permissions, while `vault kv` verifies permissions, mount, version, and API invocation together. If the key does not exist yet, a read returning not-found is expected behavior; write a test record before evaluating the read path.

If a workload is read-only, do not test write access with its token and treat rejection as a failure: **a 403 error on an unauthorized operation is a successful authorization test**.

An admin token can inspect mount configuration via `vault secrets list -detailed`. That is an operational diagnostic step; its output is never a reason to grant `sys/mounts` to applications.

## 7. When Mount Preflight Returns 403: Step-by-Step Root Cause Analysis

Errors typically show `permission denied` during client mount detection or `permission denied` during KV operations. Do not jump from the exception message straight to concluding permissions are missing on `sys/internal/ui/mounts`.

| Symptom | Likely Possibilities to Check | Verification and Fix |
|---|---|---|
| 403 at mount preflight | Token lacks rights on target secrets path, wrong token/namespace, or incompatible client discovery mode | Compare actual HTTP request against token capabilities on `kv/data/...`; check namespace, mount, and version |
| 403 on GET `.../data/...` | Missing `read` on KV v2 data or policy written for KV v1 | Run `vault token capabilities` on the actual URL path; fix `data` ACL |
| 403 on LIST `.../metadata/...` | Missing `list` on listed directory | Grant `list` only on the needed prefix; confirm repository genuinely needs listing |
| 404 / no handler for route | Wrong mount name, KV version, path, or API route | Confirm `kv` is an actual mount; compare KV v1 `/<key>` vs. KV v2 `/data/<key>` |
| CLI works as root, Java fails | CLI and service use different tokens, namespaces, or URLs | Test both with the same workload identity, namespace, and backend |
| Access worked then suddenly failed | Token revoked or TTL expired; auth role or Vault policy changed | Check token lifecycle/renewal, role policies, and failure timestamp; never widen permissions to fix expiry |

Practical troubleshooting workflow:

1. **Identify the caller:** Which auth method did the workload use (Kubernetes, AppRole, etc.), which namespace does the token belong to, and which policies are attached? Never print tokens into logs.
2. **Identify the target:** Is the mount `kv` or something else? KV v1 or v2? Which key under which prefix is the repository accessing?
3. **Inspect the actual request:** Capture the HTTP method, sanitized path, status code, and Vault request ID; check Vault audit logs if you hold operator access.
4. **Verify capabilities:** Match the exact path against each policy, especially KV v2's `data` / `metadata` pair.
5. **Fix at the right layer:** Fix path/backend if the client hit the wrong URL; add minimal data permissions if genuinely missing; fix token TTL/auth if the token expired.
6. **Retest required operations:** `get`, `put`, `list`, and `delete` per repository role, while confirming out-of-scope operations remain denied.

A 403 from a discovery endpoint may intentionally hide whether a mount exists. Never conclude with certainty that a mount does not exist solely from that status code.

## 8. Separating Discovery Permissions, Data Permissions, and Token Lifecycle

Spring Vault can obtain tokens through a workload authentication method such as Kubernetes auth or AppRole. **Policies decide what a workload can do; the login method decides how the workload obtains a token.** Both are distinct from whether the client performs mount discovery.

For long-running Java services:

- Attach scoped policies to workload roles; never hardcode root tokens in configs or source code.
- Keep token TTLs and renewals aligned with runtime duration; test token re-issuance on restarts and revocation behavior.
- Distinguish static KV secrets from dynamic credentials with leases. KV reads/writes do not create dynamic leases requiring renewal.
- When using Vault Enterprise namespaces, compare the exact namespace across Spring Vault configuration, tokens, and test commands; identical mount names in different namespaces point to separate engines.
- Minimize secret exposure in the application: log sanitized paths, statuses, and correlation IDs; never log secret values, tokens, AppRole SecretIDs, or sensitive response bodies.

These practices govern repository stability and security, and **are never solved by granting blanket `sys/*` ACLs**.

## 9. Practice: Permission Matrix by Repository Behavior

Suppose a repository manages keys under `kv/apps/orders/` (mount `kv`, internal prefix `apps/orders/`). Build and verify three roles:

| Workload Role | Permitted Business Actions | Required KV v2 Policy | Negative Checks |
|---|---|---|---|
| Reader | Look up objects by ID | `read` on `kv/data/apps/orders/*` | `put` and `delete` must be denied |
| Writer | Create, update, read objects by ID | `create`, `update`, `read` on `kv/data/apps/orders/*` | `list` on `kv/metadata/apps/orders` must be denied unless granted |
| Browser | Read and list objects | `read` on `kv/data/apps/orders/*`, `list` on prefix metadata | Cannot read `apps/payments/*` |

Follow the sequence: create policies, attach them to test auth roles, log in to obtain scoped tokens, run corresponding CLI commands and Java flows, and then verify denied operations. Use an integration Vault instance or isolated dev environment.

A thorough integration test verifies **both sides of the permission boundary**: authorized actions succeed and out-of-scope actions fail. For instance, after Reader reads `apps/orders/order-001`, reading `apps/payments/payment-001` must fail. When testing LIST, target the metadata prefix directly rather than inferring from GET access. Whenever switching backends between KV v1 and KV v2, update both Java configuration and ACL paths before re-running.

## 10. Pre-Production Checklist for Vault Repository

- [ ] Document the workload's mount (`kv`), KV version, and repository logical prefix.
- [ ] Verify Spring Vault's behavior: explicit backend configuration vs. mount discovery step.
- [ ] Inventory actual repository operations used: read, write, delete, list, and metadata read.
- [ ] Grant `read/create/update/delete` strictly on `data` and `list/read` strictly on `metadata` for KV v2.
- [ ] Never grant `sys/mounts` or `sys/*` to workloads just to silence preflight errors.
- [ ] Test with tokens issued by real auth roles, matching namespace and realistic TTLs.
- [ ] Test both permitted requests and denied requests; inspect audit logs when investigating 403s.
- [ ] Never write tokens, secret values, or sensitive response payloads into logs.

## 11. Conclusion

For Spring Vault Repository, the permissions required to work with a mount depend on **how the client identifies the engine** and **which data operations the repository executes**. On KV v2, nearly all business permissions live on `<mount>/data/<prefix>` and `<mount>/metadata/<prefix>`. Internal discovery endpoints and `sys/mounts` admin rights belong to separate mechanisms; `read` on `sys/*` should never be treated as a default prerequisite for repository CRUD.

The soundest design configures mounts and engine versions accurately, tests policies under real workload identities, grants capabilities matching actual operations, and validates both allowed and denied actions in tests. That lets Java access Vault cleanly via `VaultTemplate` or repositories while preserving the principle of least privilege.
