# Deleting by Path with `delete()` in Spring Vault

In **Spring Vault**, `VaultTemplate.delete(path)` is the direct way for a Java application to invoke a delete operation on a HashiCorp Vault API endpoint. The easily confused part is that **the same `delete()` call has different deletion semantics depending on the secrets engine and API path**: KV v1 removes the data at the key, whereas KV v2 typically only soft-deletes the latest version so it can be recovered. Understanding this prevents accidental deletion, enforces proper access control, and ensures accurate verification of results.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module. The overall module covers accessing Vault from Java using `VaultTemplate`, workload authentication and authorization policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. Here, the focus is on **deleting by path with `delete()`**, using KV v1/v2 as examples and placing the operation in an operationally safe context.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the `path` argument, HTTP request, and return value of `VaultTemplate.delete()`.
2. Distinguish deleting KV v1 data from soft-deleting the current version in KV v2.
3. Know when to use APIs to delete specific versions, undelete versions, or permanently destroy data in KV v2.
4. Write a Java service that only deletes permitted keys and applies minimal ACL policies.
5. Handle errors, monitor, and test delete operations without exposing secrets.

## 1. How Does `VaultTemplate.delete(path)` Work?

`VaultTemplate` implements the `VaultOperations` interface and provides a path-based delete operation:

```java
vaultTemplate.delete("legacy/app/db");
```

With a `VaultTemplate` configured with a connection, the call above corresponds to the HTTP request:

```http
DELETE /v1/legacy/app/db
```

Key points to remember:

- `path` is the **relative Vault API path**, without the server URL and without the `/v1/` prefix. The exact path is defined by the secrets engine.
- `delete()` **takes no request body**. Therefore, deleting specific versions in KV v2 requires a different endpoint with an appropriate body.
- The `delete(String path)` method returns **`void`**. If it completes without throwing an exception, the caller knows the request was processed according to the endpoint's semantics, rather than receiving an object proving exactly what data disappeared.
- Vault validates the token/identity and policy on the **actual API path**. Successful authentication does not mean the workload is allowed to delete.
- Deletion semantics are determined by the **endpoint**; do not assume all Vault `DELETE` calls share the same reversibility properties.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant VT as VaultTemplate
    participant Vault as Vault API
    participant Engine as Secrets engine
    App->>VT: delete("secret/data/app/db")
    VT->>Vault: DELETE /v1/secret/data/app/db
    Vault->>Vault: Authenticate and check ACL
    Vault->>Engine: Delete per endpoint semantics
    Engine-->>Vault: Result
    Vault-->>VT: HTTP success or error
    VT-->>App: void or exception
```

Examples assume Spring Vault is already configured with an HTTPS endpoint, proper TLS, and workload authentication (such as Kubernetes Auth or AppRole). Never put real tokens into example code or logs.

## 2. How Do KV v1 and KV v2 Differ When Deleting?

Suppose the application stores the logical key `app/db` in two **separate** test mounts: `legacy` is KV v1 and `secret` is KV v2. The same mount cannot be configured as both KV v1 and KV v2.

| Aspect | KV v1 — mount `legacy` | KV v2 — mount `secret` |
|---|---|---|
| Java call | `delete("legacy/app/db")` | `delete("secret/data/app/db")` |
| Equivalent HTTP | `DELETE /v1/legacy/app/db` | `DELETE /v1/secret/data/app/db` |
| Deleted target | Secret at key `app/db` | **Latest version** of the secret |
| Historical versions | No versioning support | Older versions may still exist |
| Recovery via KV API | No KV v2-style undelete operation | Soft-deleted versions can be `undelete`d |
| Version metadata | No KV v2 version metadata | Metadata/versions are typically retained |
| Required ACL for the call above | `delete` at `legacy/app/db` | `delete` at `secret/data/app/db` |

### KV v1: Deleting the Secret at the Path

```java
vaultTemplate.delete("legacy/app/db");
```

Vault removes the data stored under key `app/db` in the `legacy` mount. KV v1 lacks KV v2's versioning/undelete features. If recovery after deletion is needed, the organization must rely on backups or an independent recovery procedure prepared beforehand; you cannot "roll back to a previous version" in KV v1.

### KV v2: Soft-Deleting the Current Version

```java
vaultTemplate.delete("secret/data/app/db");
```

In KV v2, the path `secret/data/app/db` is used to **soft-delete the latest version**. Vault records a deleted state for that version; its contents can be recovered via the `undelete` API if it has not been destroyed/metadata-deleted and remains within the configured retention window. Previous versions are not automatically deleted along with it.

Example sequence of events:

1. Workload writes `app/db` for the first time: version 1.
2. Workload updates the secret: version 2.
3. Application calls `delete("secret/data/app/db")`.
4. Version 2 transitions to the soft-deleted state; version 1 is not deleted by this command.
5. Default reads of the key no longer return version 2's contents as before; a client with permission to read older versions can still access version 1 if it remains available.
6. With appropriate permissions, version 2 can be restored using the `undelete` endpoint.

```mermaid
flowchart TD
    A["KV v2: version 1 has data"] --> B["New write: version 2 is current"]
    B --> C["DELETE secret/data/app/db"]
    C --> D["Version 2: soft-deleted"]
    D --> E{"Next step?"}
    E --> F["Undelete version 2: restored"]
    E --> G["Destroy version 2: permanently remove content"]
    E --> H["No action: keep deleted state"]
```

**Distinction:** An expired or revoked token does not automatically delete a KV secret. KV v2 soft deletion is not the same as dynamic secret lease expiry. Token, lease, and KV version lifecycles are distinct mechanisms, even though all operate through Vault.

## 3. Reading KV v2 Delete Paths Correctly

KV v2 has several deletion-related endpoints; they are **not interchangeable**. The table below uses mount `secret` and logical key `app/db`:

| Purpose | Relative API Endpoint | HTTP | Spring Vault Hint |
|---|---|---|---|
| Soft-delete the **latest version** | `secret/data/app/db` | `DELETE` | `delete("secret/data/app/db")` |
| Soft-delete **specified versions** | `secret/delete/app/db` | `POST` | `write("secret/delete/app/db", body)` |
| Restore soft-deleted versions | `secret/undelete/app/db` | `POST` | `write("secret/undelete/app/db", body)` |
| Permanently destroy data of specific versions | `secret/destroy/app/db` | `POST` | `write("secret/destroy/app/db", body)` |
| Delete metadata **and entire version history** | `secret/metadata/app/db` | `DELETE` | `delete("secret/metadata/app/db")` |

The body parameter for soft-deleting/restoring/destroying specific versions is a list of versions:

```json
{
  "versions": [2, 3]
}
```

Example request to soft-delete **only version 2** (without calling `delete()`):

```java
import java.util.List;
import java.util.Map;

// POST /v1/secret/delete/app/db
vaultTemplate.write(
        "secret/delete/app/db",
        Map.of("versions", List.of(2)));
```

`VaultTemplate.write()` fits here because the endpoint accepts `POST` with a JSON body, whereas `delete()` accepts no body to specify versions. To restore, change the path to `secret/undelete/app/db` with the same `versions` structure. To destroy, the path is `secret/destroy/app/db`; **destroy has no `undelete` operation** for destroyed data.

### Why Is Deleting Metadata More Dangerous?

```java
// Use only in explicitly approved workflows.
// This command deletes all versions and metadata of the KV v2 key.
vaultTemplate.delete("secret/metadata/app/db");
```

This operation removes the KV v2 key along with **its entire version history**. Even though it uses the same `delete()` call, it is fundamentally different from soft-deleting the latest version at `secret/data/app/db`. You should restrict the metadata endpoint to special identities/workflows, separate from routine soft-delete permissions. Before applying it to critical data, ensure appropriate backup, approval, and recovery procedures are in place.

**Do not misplace `data`:** `secret/data/app/db` is the API path for reading/writing/soft-deleting the latest version; `secret/delete/app/db` is the API for deleting the versions **listed in the body**. Omitting `/data/` does not make `delete()` automatically mean "delete the whole key".

## 4. Java Implementation: A Service That Deletes by Controlled Path

A service should express **deletion intent** clearly in its method names and only allow paths within the application's scope. If a path is built from external input, validate every segment to avoid accidentally deleting another secret.

```java
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;

@Service
public class VaultSecretDeletionService {

    private static final Pattern TENANT_ID =
            Pattern.compile("[a-z0-9][a-z0-9-]{0,62}");

    private final VaultTemplate vaultTemplate;

    public VaultSecretDeletionService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    // KV v1: permanently remove the secret at key app/db in mount legacy.
    public void deleteLegacyDatabaseSecret() {
        vaultTemplate.delete("legacy/app/db");
    }

    // KV v2: soft-delete the latest version at key app/db.
    public void softDeleteLatestDatabaseSecret() {
        vaultTemplate.delete("secret/data/app/db");
    }

    // KV v2: soft-delete the key of an authenticated tenant.
    public void softDeleteTenantDatabaseSecret(String tenantId) {
        if (tenantId == null
                || !TENANT_ID.matcher(tenantId).matches()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        String apiPath = "secret/data/tenants/" + tenantId + "/db";
        vaultTemplate.delete(apiPath);
    }
}
```

Design notes in this example:

- The methods `deleteLegacyDatabaseSecret()` and `softDeleteLatestDatabaseSecret()` make the action type explicit for each mount.
- Only the `tenantId` portion varies with input; the method fixes the mount, the `tenants/` prefix, and the `/db` suffix. The regex constrains the segment, blocking `/`, `..`, control characters, and invalid path forms.
- **Syntax validation does not replace business authorization checks**. Before invoking the method for a tenant, the application must verify the caller is permitted to manage that tenant; Vault policies must also restrict the workload to its required scope.
- `VaultTemplate` is an injected dependency; the example code does not build a client with a hardcoded token.
- `delete()` is `void`; the example does not call `getData()` or interpret `null` as a deletion outcome.

### No CAS on `VaultTemplate.delete(path)`

KV v2 supports **Check-And-Set** when writing versions via the request body, but soft-deleting the latest version via `DELETE secret/data/app/db` **does not accept an expected version in a body**. If two concurrent tasks read metadata and one writes a new version before the other calls `delete()`, the delete call may affect the latest version present at the moment Vault processes the request.

When business requirements call for deleting **the exact selected version**, use `POST secret/delete/app/db` with `{"versions":[N]}` and an appropriate verification workflow. If coordination with concurrent writers is required, enforce concurrency control at the business layer; do not assume "read metadata then call `delete()`" is atomic.

## 5. Policy: Granting Delete Permissions on the Right Endpoint

Example of granting a workload permission to **soft-delete** only the KV v2 key `app/db`:

```hcl
path "secret/data/app/db" {
  capabilities = ["delete"]
}
```

For KV v1 at `legacy`:

```hcl
path "legacy/app/db" {
  capabilities = ["delete"]
}
```

Vault evaluates capabilities on the actual API path. Do not grant `delete` on `secret/metadata/app/db` if the workload only needs to soft-delete the latest version. Depending on the workflow, the following separate permissions may be needed:

| KV v2 Endpoint | Typical Capability Needed | Reason for Separation |
|---|---|---|
| `secret/data/app/db` | `delete` | Soft-delete the latest version |
| `secret/delete/app/db` | `update` | Soft-delete specific versions in JSON body |
| `secret/undelete/app/db` | `update` | Restore soft-deleted versions |
| `secret/destroy/app/db` | `update` | Permanently destroy contents of specific versions |
| `secret/metadata/app/db` | `delete` | Delete all versions/metadata of the key |

For **post-delete state verification**, a test workload may also need `read` on `secret/data/app/db` or `secret/metadata/app/db`. Verification is not a reason to grant broad permissions to production workloads: you can separate verification permissions into a read-only operational identity. For version-specific delete APIs, the `update` capability differs from `delete` on `secret/data/...`.

In real deployments, identities and tokens should be issued per workload (e.g., Kubernetes Auth/AppRole) with appropriate TTLs and policies. Token revocation removes the ability to make new API calls, but **does not reverse delete operations already executed**.

## 6. Handling Errors and Verifying Outcomes

`delete()` is an operation with side effects; merely "no exception thrown" is not enough to prove **the right secret and right version** were deleted as expected. To confirm what content was affected, you need to understand endpoint semantics and check before/after state in an authorized testing or reconciliation workflow.

| Situation | Possible Symptom | Recommended Handling |
|---|---|---|
| Wrong path or non-existent mount | HTTP 404, exception, or error-handler-specific behavior | Check mount name and API path; do not default to treating as delete success |
| Key already missing or version already deleted | Re-reading may return no content; error behavior depends on endpoint | Use metadata/version and business rules to classify |
| Token lacks `delete` permission | Vault typically rejects with HTTP 403 | Check policy on the exact API path; do not broaden permissions to "fix" the error |
| Token expired or authentication failed | Authentication/permission error | Check workload authentication and token lifecycle |
| Vault unavailable, TLS error, timeout | Connection exception or service error | Enforce timeouts, monitor status, and retry conditionally |
| Request errors after reaching Vault | Uncertain whether the operation was applied | Reconcile metadata/state before retrying |

**Be cautious with retries:** If a DELETE call times out after Vault has already processed the deletion, calling it again may have no additional effect if there are no concurrent changes. But in KV v2, if another writer created a new version between two DELETE attempts, a retry may delete **the new version** that the caller did not intend to remove. Never retry blindly in flows with multiple writers; consider deleting specific versions or coordinating operations.

**Re-reading after deletion does not always tell the full story:** `read("secret/data/app/db")` after soft-deleting the latest version may return no usable content; this does not prove metadata and all versions are gone. To inspect version history, use the metadata API with appropriate permissions. Also distinguish among "not found", "not authorized to read", and "Vault temporarily errored".

### Observing Without Leaking Secrets

Record actions such as `vault.kv.delete_latest`, outcome, execution duration, identity/workload, and non-sensitive correlation IDs when an appropriate audit system exists. Avoid logging full paths if they contain tenant details or sensitive key names; in particular, never log request headers, tokens, read/write request bodies, or secret contents. Vault audit devices can assist with server-side request tracing, though audit log configuration and access must be controlled separately.

## 7. Hands-On Practice in a Test Vault

Perform the operations below **only on an isolated test Vault**, without real secrets. Use two separate mounts to observe the difference; omit `secrets enable` if the mounts already exist. The `secret` mount may already exist in a Vault dev server.

```bash
# Set up if the mounts do not already exist.
vault secrets enable -path=legacy -version=1 kv
vault secrets enable -path=secret -version=2 kv

# KV v1: create demo data.
vault kv put -mount=legacy app/db username=demo_user password=demo-only

# KV v2: create two distinct versions.
vault kv put -mount=secret app/db username=demo_user password=first-demo
vault kv put -mount=secret app/db username=demo_user password=second-demo

# Call the Java service here: deleteLegacyDatabaseSecret()
# and softDeleteLatestDatabaseSecret().

# Check KV v1 after deletion; the key may no longer exist.
vault kv get -mount=legacy app/db

# Check KV v2 status and versions after soft deletion.
vault kv metadata get -mount=secret app/db
vault kv get -mount=secret -version=1 app/db

# To restore version 2 via CLI in the test environment:
vault kv undelete -mount=secret -versions=2 app/db
vault kv get -mount=secret app/db
```

The `kv get` and `metadata get` commands require separate read permissions; if using a delete-only token, test with a dedicated read identity. Values `demo-only`, `first-demo`, and `second-demo` are dummy data. Avoid entering real secrets into shell commands because they may remain in command history.

### Suggested Test Matrix

| Scenario | Result to Verify |
|---|---|
| KV v1 has key, call `delete("legacy/app/db")` | Secret at that key is no longer readable via KV v1 |
| KV v2 has versions 1 and 2, call `delete("secret/data/app/db")` | Version 2 is soft-deleted; metadata remains, version 1 remains available if not deleted/destroyed |
| Restore version 2 using `undelete` API | Version 2 is readable again if still eligible for recovery |
| Deliberately delete version 1 via `POST secret/delete/app/db` | Only the specified version is soft-deleted |
| Call `delete()` without `delete` ACL | Receives authorization error; not treated as success |
| Construct path from `tenantId` containing `../` or `/` | Validation rejects input before calling Vault |
| Timeout during deletion | Application does not retry blindly; has state check to prevent accidentally deleting a newer version |
| Inspect metrics and audit logs | Proper operation trail exists without leaking secret values or tokens |

Unit tests mocking `VaultTemplate` can verify **the exact path passed** and that invalid inputs are rejected. However, unit tests do not verify KV v2 deletion semantics, ACLs, or timeouts. To verify those behaviors, run integration tests against a dedicated test Vault or isolated Vault container. For multi-writer scenarios, test the sequence "read version → another writer creates version → delete" to define safeguards against accidental deletion.

## 8. Common Misconceptions

**"`delete()` permanently deletes all KV v2 versions."** False. `DELETE secret/data/...` soft-deletes the latest version; deleting all versions and metadata requires the separate `secret/metadata/...` endpoint, while destroying specific versions uses `secret/destroy/...`.

**"You can pass versions into `delete()`."** No. The method accepts a path, not a body. Deleting specific KV v2 versions uses `write()` to `secret/delete/...` with `versions`.

**"A successful delete means re-reading returns nothing across all history."** No. KV v2 has versioning and metadata; default reads do not represent every version.

**"Having read permission lets you delete a secret."** False. The `read` and `delete` capabilities are independent; `update` for version delete/undelete endpoints is also managed separately.

**"Retrying DELETE is always completely safe."** No. KV v2 delete-latest can affect a newly created version between attempts if there are concurrent writers.

**"Deleting a KV secret also revokes tokens or leases used to read it."** No. KV deletion and Vault token/lease lifecycles are separate mechanisms. If a credential was leaked, a separate rotate/revoke process may be needed beyond deleting the key from Vault.

## Self-Check Questions

1. What does `vaultTemplate.delete("secret/data/app/db")` delete in KV v2? Why can't you conclude all versions have been removed?
2. How do KV v1 and KV v2 delete calls differ in API path when both use the logical key `app/db`?
3. If you only need to soft-delete version 3 while version 4 was just written, which endpoint should you choose? Why should you not call `delete()` to delete "latest"?
4. Which capability must be granted on `secret/data/app/db` to soft-delete latest? Which capability is used for `secret/delete/app/db`?
5. When a timeout occurs after a KV v2 delete command, why can immediate retry accidentally delete newer data?

**Reference Hints:** `delete(path)` sends HTTP DELETE and returns `void`; KV v1 removes the secret at the key, KV v2 soft-deletes the latest version; deleting specific versions uses `POST secret/delete/...` with a `versions` list; ACLs must match the API path; consider concurrency and post-error state before retrying. This forms the foundation for building controlled secret-management operations in Java applications.
