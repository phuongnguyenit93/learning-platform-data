# Listing Keys with `list()` and Handling Results in Spring Vault

When a Java application needs to display keys inside a secret directory, inspect configuration structure, or explore subpaths in HashiCorp Vault, `VaultTemplate.list(path)` is the right operation. This method returns **key/branch names**, not secret values. Most importantly, **the listing path depends on the KV engine type**: KV v1 lists directly under the mount, whereas KV v2 lists through the `metadata` branch.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module, which covers accessing HashiCorp Vault from Java with `VaultTemplate`, workload authentication and authorization policies, KV secrets, tokens/leases, Transit encryption, PKI, error handling, monitoring, and integration testing. Within this scope, we focus on **listing keys with `list()`, interpreting the results, and protecting secret structure information**. Read/write/delete operations and token management are mentioned when distinguishing the permissions and effects of `list()`.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain `VaultTemplate.list(String path)`, Vault's listing API mechanism, and the returned `List<String>`.
2. Choose the right path for KV v1 and KV v2, including distinguishing the `metadata` branch from `data`.
3. Handle empty lists, elements ending with `/`, and directory hierarchies.
4. Build a service that returns structured results, validates input paths, and does not infer read permissions from listing permissions.
5. Grant minimal `list` permissions, handle 403/404 errors, monitor, and run integration tests.

## 1. What Does `VaultTemplate.list()` Return?

`VaultTemplate` implements `VaultOperations`. The commonly used API looks like this:

```java
List<String> keys = vaultTemplate.list("secret/metadata/app");
```

Here `"secret/metadata/app"` is the **relative API path** after `/v1/`, not a full URL and without `/v1/` in the parameter. The method invokes Vault's **list API** on the specified path. Over HTTP, Vault supports `LIST /v1/secret/metadata/app` semantics or the equivalent `GET /v1/secret/metadata/app?list=true` variant; how the client translates the request to HTTP depends on the library version/implementation. The invariant is that the endpoint must support the **list** operation.

Vault typically returns simplified JSON like this:

```json
{
  "data": {
    "keys": ["cache", "db", "services/"]
  }
}
```

Spring Vault extracts the `data.keys` field from the list response and returns a list of strings. Therefore you work directly with `List<String>` and **do not access `VaultResponse.getData()`** as you would with `read()`. The string `services/` represents **a sub-branch that can be listed further**, while `cache` and `db` are key names at the current level.

Characteristics to remember:

- The result contains **direct child names** under the requested prefix; `list()` **does not automatically recurse** through all levels.
- An item ending in `/` typically indicates a **directory/prefix branch**. Do not strip the trailing `/` before classifying it.
- **Key names are not secret values.** Listing `db` does not automatically grant permission to read `username` or `password` at that key.
- Do not assume the returned order is meaningful; sort at the Java layer for a stable UI.
- Do not use `list()` as a way to inspect secret values or check whether a secret is still valid; those are separate tasks.

```mermaid
flowchart LR
    A["Java Application"] --> B["VaultTemplate.list(path)"]
    B --> C["Vault LIST API"]
    C --> D["Policy: list capability"]
    D --> E["KV engine"]
    E --> F["data.keys"]
    F --> G["List<String>"]
    G --> H["Distinguish keys and / branches"]
```

## 2. KV v1 vs. KV v2 Paths

Suppose two **separate** mounts have been configured on a test Vault instance:

- `legacy` uses KV **v1**.
- `secret` uses KV **v2**.

Both have logical keys `app/db`, `app/cache`, and `app/services/api`. Listing keys under `app` works differently:

| Aspect | KV v1 (`legacy`) | KV v2 (`secret`) |
|---|---|---|
| Mount | `legacy` | `secret` |
| Logical prefix to list | `app` | `app` |
| `vaultTemplate.list(...)` | `list("legacy/app")` | `list("secret/metadata/app")` |
| Corresponding Vault endpoint | `LIST /v1/legacy/app` | `LIST /v1/secret/metadata/app` |
| Returned field | `data.keys` | `data.keys` |
| Policy for listing | `list` on `legacy/app` | `list` on `secret/metadata/app` |
| Path to read value of `app/db` | `legacy/app/db` | `secret/data/app/db` |

### KV v1 Example

```java
List<String> children = vaultTemplate.list("legacy/app");
```

With the keys mentioned above, the result may be:

```text
["cache", "db", "services/"]
```

In KV v1, the listing path corresponds directly to the secret prefix. To step into a sub-branch:

```java
List<String> serviceKeys = vaultTemplate.list("legacy/app/services");
// Example: ["api"]
```

### KV v2 Example

```java
List<String> children = vaultTemplate.list("secret/metadata/app");
```

The `List<String>` result has a similar shape to KV v1, but the API path uses **`metadata`**:

```text
["cache", "db", "services/"]
```

If you need to list the `services/` branch:

```java
List<String> serviceKeys =
        vaultTemplate.list("secret/metadata/app/services");
// Example: ["api"]
```

**Easy mistake:** `secret/data/app/db` is the KV v2 path for **reading, writing, and soft-deleting the current version**. Listing key names must use `secret/metadata/app`. Calling `list("secret/data/app")` is not equivalent to KV v2 listing.

When using the Vault CLI, also distinguish **logical keys** from **API paths**. For example:

```bash
# The CLI takes the mount and logical prefix, without requiring manual /metadata/.
vault kv list -mount=legacy app/
vault kv list -mount=secret app/
```

The CLI can route automatically according to the KV mount version; `VaultTemplate.list()` uses whatever API path the developer supplies.

## 3. Interpreting Child Entries and the Trailing `/`

Vault uses prefix paths to organize keys. Suppose we have these logical keys:

```text
app/
├── cache
├── db
└── services/
    ├── api
    └── worker
```

Listing `app` typically returns three entries: `cache`, `db`, and `services/`. Only when calling `list()` again on `app/services` do `api` and `worker` become visible.

| Returned Value | Meaning | Recommended Handling |
|---|---|---|
| `db` | Key name at current prefix | Display as a key; only read contents if separate `read` permission exists |
| `cache` | Key name at current prefix | Display as a key without assuming its data schema |
| `services/` | Prefix containing child keys | Display as a directory; call `list()` deeper on user request |
| `[]` or result with no keys | No child names returned | Display empty state; distinguish from exceptions |
| Error 403 | No permission to list | Show permission error; do not treat as an empty directory |

**Naming note:** A namespace can contain both a key at a prefix and keys beneath that prefix. Do not trim `/` to collapse all entries into identical names if doing so causes the application to lose the distinction between a **key** and a **branch**.

### Listing and Reading Are Independent Permissions

An application may see the name `app/db` via `list` without **having** `read` permission on that key's content. Conversely, a workload with only `read` permission on `secret/data/app/db` can still read that specific secret if it knows the path, yet **cannot automatically** list other keys under `app`. UI design should distinguish "can see the name" from "can open the value".

Soft-deleting the latest version in KV v2 via `DELETE secret/data/app/db` also **does not mean the key's metadata has disappeared**. The key may still appear in metadata listings after soft-deleting or destroying some versions because the metadata remains. Therefore, do not use `list()` alone to claim that a secret has readable current content. Only when the key's entire metadata is deleted does listing behavior change according to the KV engine's storage state.

## 4. Writing a Java Service to Process `list()` Results

The example below uses **Java 17+**, Spring, and a configured `VaultTemplate` bean. The service returns a list of DTOs with a directory flag, preserves original names, and sorts them for consistent rendering. It handles `null`/**empty** results safely; exact behavior when a prefix does not exist can vary by endpoint and library version.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;

@Service
public class SecretKeyBrowser {

    private static final Pattern SAFE_TENANT =
            Pattern.compile("[a-z0-9][a-z0-9-]{0,62}");

    private final VaultTemplate vaultTemplate;

    public SecretKeyBrowser(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    // List direct children of the app prefix in KV v1.
    public List<Entry> listLegacyApp() {
        return listEntries("legacy/app");
    }

    // List direct children of the app prefix in KV v2.
    public List<Entry> listSecretApp() {
        return listEntries("secret/metadata/app");
    }

    // Prefix stays within an authenticated tenants/<tenantId> area.
    public List<Entry> listTenant(String tenantId) {
        if (tenantId == null || !SAFE_TENANT.matcher(tenantId).matches()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        // tenantId must also be checked for business authorization
        // against the caller before invoking this method.
        return listEntries("secret/metadata/tenants/" + tenantId);
    }

    private List<Entry> listEntries(String apiPath) {
        List<String> names = vaultTemplate.list(apiPath);
        if (names == null || names.isEmpty()) {
            return List.of();
        }

        return names.stream()
                .filter(Objects::nonNull)
                .filter(name -> !name.isBlank() && !name.equals("/"))
                .map(name -> new Entry(name, name.endsWith("/")))
                .sorted(Comparator.comparing(Entry::name))
                .toList();
    }

    // Preserve "/" in branch names so callers retain full context.
    public record Entry(String name, boolean directory) {}
}
```

For example, `listSecretApp()` might return (shown as JSON representation of the DTO):

```json
[
  {"name": "cache", "directory": false},
  {"name": "db", "directory": false},
  {"name": "services/", "directory": true}
]
```

Design choices in this example:

1. **Null-safe:** `null` or empty lists become `List.of()` to prevent `NullPointerException` in the UI. However, **permission/connection exceptions are still propagated** so upper layers handle them properly.
2. **Preserve classification metadata:** `directory` is determined via `endsWith("/")`; the original name is retained so delimiter information is never lost.
3. **Explicit sorting:** `sorted(...)` guarantees stable display order without relying on Vault's ordering.
4. **Path control:** `tenantId` is restricted to a safe character set; inputs cannot switch mounts or inject `/` or `..`. This does not replace checking **whether the caller belongs to the tenant** and Vault-side policies.
5. **No secret reading:** The service only lists names. `directory=false` does not imply the workload has permission or ability to read the content; reading requires a separate step on the KV v2 `data` path.

### Multi-Level Traversal: Only When Truly Needed

`VaultTemplate.list()` **is not recursive**. If a UI needs to browse `app/services/`, take the `services/` entry and call `list("secret/metadata/app/services")` with an appropriate policy. Do not run unbounded recursive listings to "scan" all of Vault.

If multi-level traversal is necessary, enforce depth limits, request budgets, rate limits, timeouts, and cancellation support. Validate paths for every branch, treat results strictly as a list of names rather than automatically reading every secret, and avoid escalating permissions to dive into unnecessary subtrees. In multi-tenant systems, browsing authorization and scope boundaries must be enforced in both Java and Vault ACLs.

## 5. Granting `list` Permissions for KV v1 and KV v2

Vault allows or denies listing based on the token's **`list` capability** on the corresponding path. Example minimal policy to list **one level** under `app` in KV v2:

```hcl
path "secret/metadata/app" {
  capabilities = ["list"]
}
```

To list one level under `app` in KV v1:

```hcl
path "legacy/app" {
  capabilities = ["list"]
}
```

If the workload is allowed to open sub-branches under `app`, you must add policies on the **actual listing paths needed**, for example:

```hcl
path "secret/metadata/app/services" {
  capabilities = ["list"]
}
```

In environments where the library or canonical path includes a trailing `/`, verify the exact path recorded in Vault audit logs and actual policy-matching rules. Do not assume `list` on one prefix automatically covers all sub-prefixes; also do not grant broad wildcards just to work around 403 errors.

`read` permission to retrieve KV v2 contents is an independent capability:

```hcl
# Add only if the workload truly needs to read this secret.
path "secret/data/app/db" {
  capabilities = ["read"]
}
```

**Protecting secret names:** Vault has no mechanism to filter keys returned in a listing based on per-key read permissions. A listing may contain names whose values the workload is **not permitted to read**. Thus, the `list` capability itself can reveal structure, application names, environments, tenants, or secret purposes. Never put sensitive values into path names; separate mounts/prefixes by appropriate scope and restrict which identities may list.

Tokens and policies should be bound to a **workload identity** (such as Kubernetes Auth/AppRole) and managed with their own lifecycle. Token expiration does not mean KV key names are deleted; token/lease lifecycles and KV data are independent mechanisms.

## 6. Classifying Empty Results and Errors

A `list()` call may succeed and return names, return an empty list, or fail with a Vault/HTTP error. Depending on the endpoint and client version, a non-existent prefix may cause Vault to return 404, which the library translates to `null`/empty list or an exception. **Do not treat every empty result as proof that a directory exists and is empty.**

| Situation | Common Observation | How to Handle |
|---|---|---|
| Prefix has child keys | `List<String>` contains items | Normalize display while preserving `directory` distinction |
| Prefix returns no keys | `null` or `[]`, depending on API/client | Show no-items state; if business logic needs to distinguish "does not exist", verify further |
| Wrong KV v2 path (used `data` instead of `metadata`) | Empty list or endpoint error | Verify mount and correct listing API |
| Missing `list` capability | Typically HTTP 403, authorization exception | Do not turn 403 errors into "no keys" |
| Missing/expired token | Authentication/permission error | Check authentication method and session lifecycle |
| TLS error, network, timeout, or Vault 5xx | Connection/service exception | Apply timeouts, backoff, and bounded retries for transient errors |
| Key name visible, but reading key fails | `list` and `read` have separate permissions/paths; or version unavailable | Classify read error independently without guessing to hide the name |

Java service layers should return distinct statuses for "no items", "insufficient permissions", and "service temporarily unavailable". The `SecretKeyBrowser` example above intentionally handles only `null`/empty lists; translating exceptions into business error codes belongs to higher layers so root causes are not obscured.

### Monitoring Without Leaking Information

You can record task metrics such as `vault.kv.list`, success/failure outcome, latency, and error category. Avoid logging key names or full paths in application logs, especially when paths contain tenant names, environments, or customer details. Never log tokens, response bodies from other Vault operations, or secret values. Vault audit logs must also be protected according to internal policy.

Listing many prefixes in a loop can generate significant load on Vault; apply query limits, short-lived caching if business rules permit, and protection against continuous polling. Since secret state can change between two calls, treat `list()` results as **a point-in-time snapshot**, not a transactionally consistent manifest across subsequent reads/writes.

## 7. Hands-On Practice on a Test Vault

The commands below use an **isolated test Vault** with completely dummy data. The `secret` mount may already exist, such as in a Vault dev server; if so, skip the duplicate mount creation command.

```bash
# Run enable only if the two mounts do not already exist.
vault secrets enable -path=legacy -version=1 kv
vault secrets enable -path=secret -version=2 kv

# Create keys to observe both direct keys and sub-branches.
vault kv put -mount=legacy app/db username=demo_user password=demo-only
vault kv put -mount=legacy app/cache type=redis
vault kv put -mount=legacy app/services/api enabled=true

vault kv put -mount=secret app/db username=demo_user password=demo-only
vault kv put -mount=secret app/cache type=redis
vault kv put -mount=secret app/services/api enabled=true
vault kv put -mount=secret app/services/worker enabled=true

# CLI lists the logical prefix without needing /metadata/.
vault kv list -mount=legacy app/
vault kv list -mount=secret app/
vault kv list -mount=secret app/services/
```

Then in the Java application configured with `VaultTemplate`:

```java
List<String> v1Names = vaultTemplate.list("legacy/app");
List<String> v2Names = vaultTemplate.list("secret/metadata/app");
List<String> nested = vaultTemplate.list("secret/metadata/app/services");
```

Verify that the first two lists both contain names like `db`, `cache`, and `services/`, while only the `nested` list contains `api` and `worker` for the KV v2 mount. Do not rely on element order. If using a `list`-only token, run test read/write CLI commands under a separate test admin identity; never elevate a production token just to set up test data.

### Test Matrix

| Scenario | What to Verify |
|---|---|
| KV v1 has direct keys and branches | `list("legacy/app")` returns direct key names and branch names with `/` |
| KV v2 has direct keys and branches | `list("secret/metadata/app")` returns correct names without `data` in path |
| Call `list("secret/metadata/app/services")` | Returns child keys `api` and `worker`; does not auto-recurse deeper |
| No keys under test prefix | Java layer handles `null`/`[]` safely without `NullPointerException` |
| Token only has `read` on `secret/data/app/db` | Cannot automatically list `secret/metadata/app` |
| Token has `list` but no `read` | Can see names, but cannot read secret values |
| Soft-delete latest version of `app/db` in KV v2 | Name may still appear because key metadata still exists |
| Tenant ID contains `../` or `/` | Validation rejects input before calling Vault |
| Vault timeout/403 | Exception is classified rather than turned into an empty list |
| Monitoring/logs | Contains no tokens, secret values, or sensitive path names |

In unit tests, mock `VaultTemplate.list(path)` to test `null`, `[]`, `services/` entries, and arbitrary ordering. Integration tests require a real test Vault or isolated container to verify **the exact metadata endpoint, `list` policy, 404 behavior, and KV v2 soft-delete effects**. Mocks cannot prove that server-side ACLs are configured properly.

## 8. Common Pitfalls

**Listing KV v2 via `data`.** The `secret/data/...` API serves reading/writing/soft-deleting secret versions; retrieving key names requires `secret/metadata/...`.

**Confusing logical keys with API paths.** `vault kv list -mount=secret app/` is routed by the CLI. Calling `vaultTemplate.list("secret/metadata/app")` requires spelling out the proper API path.

**Treating `services/` as a key holding values.** The trailing `/` indicates a prefix with children. Call `list()` again on that prefix to discover child names when permitted.

**Treating `list` permission as `read` permission.** Listings contain only names; reading values requires a `read` policy on the proper path, and `list` results are never filtered by per-key read permissions.

**Assuming a name in the listing is a readable secret.** In KV v2, metadata and versions have separate lifecycles. Soft-deleting the current version does not necessarily make the key name disappear.

**Turning every error into an empty list.** 403, authentication errors, or infrastructure failures must not become "no keys"; handle them distinctly to avoid hiding issues.

**Unbounded recursive traversal.** `list()` returns one level; calling it repeatedly can expose structure and create heavy load. Traverse only needed branches, cap query budgets, and enforce matching ACLs.

## Self-Check Questions

1. Why is `vaultTemplate.list("secret/data/app")` not the correct path to list keys in the KV v2 mount `secret`?
2. How does the result `["db", "services/"]` differ from a list of two regular keys? How do you view child names under `services`?
3. Can a token with only `read` capability on `secret/data/app/db` automatically list `secret/metadata/app`? Why or why not?
4. After soft-deleting the latest version of `app/db` in KV v2, why can the name `db` still appear in the listing?
5. Why must empty results be distinguished from HTTP 403, and how should `list` operations be monitored without leaking sensitive information?

**Reference Hints:** `VaultTemplate.list()` returns key/branch names under a prefix; KV v2 uses the `metadata` path, KV v1 uses the prefix directly; trailing `/` indicates a sub-branch; `list` is independent of `read`; metadata can remain after soft deletion; permission and service errors are not empty lists. These rules help build secure secret-browsing tools on top of Spring Vault.
