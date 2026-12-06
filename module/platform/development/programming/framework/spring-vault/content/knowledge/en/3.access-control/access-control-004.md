# KV Version 2 `data/` and `metadata/` Paths in Spring Vault

When a Java application uses **Spring Vault** to read secrets from **HashiCorp Vault KV v2**, a simple key name like `payments/prod/database` maps to **two distinct API path groups**: `data/` for working with *versioned secret values* and `metadata/` for working with *key management settings, versions, and key-name listings*. This distinction is crucial when designing **ACL policies** under the principle of least privilege.

If an application has `read` on `secret/data/payments/prod/database`, that does **not automatically** allow calling `secret/metadata/payments/prod/database` or listing the `secret/metadata/payments/prod` directory. Conversely, permission to view metadata does **not equate** to permission to view secret values. Understanding this difference prevents `403 permission denied` errors, grants only the permissions `VaultTemplate` actually needs, and reduces information leakage.

This lesson belongs to the **Access Control** chapter of the **SPRING_VAULT** module. Beyond KV secrets, the material also connects to workload-based authentication, token/lease lifecycle, Transit encryption, PKI, error handling, monitoring, and integration testing so you can establish clear permission boundaries across components of a real Java system.

## 1. Learning Objectives

After this lesson, you can:

- Explain why **KV v2** separates `data/` and `metadata/` endpoints, whereas **KV v1** has no such split.
- Combine **mount path**, **KV v2 endpoint**, and **logical key path** accurately into API and ACL policy paths.
- Distinguish `read`/`create`/`update`/`delete` on `data/` from `read`/`list` and management capabilities on `metadata/`.
- Recognize `delete/`, `undelete/`, and `destroy/` as dedicated KV v2 endpoints with distinct version-deletion/recovery capabilities.
- Use `VaultKeyValueOperations` in Spring Vault to read/write/list keys, and identify when direct metadata API calls are needed.
- Write and test separate policies for **runtime services**, **secret-writing jobs**, and **version-inventory tasks**.
- Troubleshoot errors caused by wrong mounts, wrong endpoints, missing capabilities, unavailable versions, or expired tokens.

## 2. One Logical Key, Multiple API Paths

Suppose the operations team has enabled **KV version 2** at mount `secret/`. The key is stored under the logical name:

```text
payments/prod/database
```

Path concepts:

| Component | Illustrative value | Meaning |
| --- | --- | --- |
| **Mount path** | `secret/` | Where KV v2 is mounted in Vault |
| **Logical key path** | `payments/prod/database` | Secret identifier inside the mount |
| **Data API path** | `secret/data/payments/prod/database` | Endpoint for reading/writing values and versions |
| **Metadata API path** | `secret/metadata/payments/prod/database` | Endpoint for viewing/managing a key's metadata |
| **List API path** | `secret/metadata/payments/prod` | Endpoint for listing key names under a prefix |

A full HTTP request includes the `/v1/` prefix. In an ACL policy, however, `path` **does not contain `/v1/`**:

```text
Read value:
  GET  /v1/secret/data/payments/prod/database
  ACL: path "secret/data/payments/prod/database"

Read metadata:
  GET  /v1/secret/metadata/payments/prod/database
  ACL: path "secret/metadata/payments/prod/database"

List keys:
  LIST /v1/secret/metadata/payments/prod
  ACL: path "secret/metadata/payments/prod"
```

```mermaid
flowchart TB
    A["KV v2 mount: secret/"] --> B["Logical key: payments/prod/database"]
    B --> C["data/payments/prod/database"]
    B --> D["metadata/payments/prod/database"]
    C --> E["Secret values by version"]
    D --> F["Versions, timestamps, key config"]
    A --> G["metadata/payments/prod [LIST]"]
    G --> H["Key names and sub-prefixes"]
```

**Remember:** `data` and `metadata` here are **API path segments defined by the KV v2 engine**. They are not two folders users must pre-create in Vault, nor segments to inject into the key when calling Spring Vault's KV utility API.

### What If the Mount Is Not Named `secret`?

The mount path is chosen during Vault configuration, with no mandatory default name:

| Actual mount | Logical key | ACL to read value | ACL to read metadata |
| --- | --- | --- | --- |
| `secret/` | `payments/prod/database` | `secret/data/payments/prod/database` | `secret/metadata/payments/prod/database` |
| `kv-prod/` | `payments/prod/database` | `kv-prod/data/payments/prod/database` | `kv-prod/metadata/payments/prod/database` |
| `apps/team-a/kv/` | `payments/prod/database` | `apps/team-a/kv/data/payments/prod/database` | `apps/team-a/kv/metadata/payments/prod/database` |

The rule is:

```text
<mount> + "/data/"     + <key>       → KV v2 value operations
<mount> + "/metadata/" + <key>       → metadata for a single key
<mount> + "/metadata/" + <prefix>    → list key names under a prefix
```

Apply this formula only when the **mount is KV v2**. With KV v1, the normal path to read values is `<mount>/<key>`, with no `data/` segment required.

## 3. The `data/` Branch: Versioned Secret Values

The KV v2 `data/<key>` path is where applications read, create, update, or soft-delete a key's value. Each successful write creates a new **version**, such as version 1, 2, or 3.

| Request | API path (without `/v1/`) | Typical ACL capability | Outcome |
| --- | --- | --- | --- |
| GET | `secret/data/payments/prod/database` | `read` | Reads the current version (if not deleted/destroyed); does not automatically fall back to older versions |
| GET with `?version=2` | `secret/data/payments/prod/database` | `read` | Reads version 2 if still available |
| POST (create new key) | `secret/data/payments/prod/database` | `create` | Creates the secret and its first version |
| POST (update existing key) | `secret/data/payments/prod/database` | `update` | Creates a new version |
| DELETE | `secret/data/payments/prod/database` | `delete` | Soft-deletes the latest version |

Note that **`create`/`update` depend on operation semantics**. A job that needs to create initially and update later is usually granted both `create` and `update`, but only for the specific key. Never grant write capabilities to a Java service that only reads configuration.

### Different Response Structure from KV v1

An illustrative KV v2 HTTP response looks like:

```json
{
  "data": {
    "data": {
      "username": "billing_service",
      "password": "<secret-redacted>"
    },
    "metadata": {
      "created_time": "2026-01-01T10:00:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 3
    }
  }
}
```

The JSON above is abbreviated for structural clarity; real responses may include extra fields such as `request_id` or `custom_metadata`.

- `data.data` holds the **secret values**.
- `data.metadata` holds metadata about the **version just read**, such as version number and whether it has been soft-deleted or destroyed.
- Do not mistake `data.metadata` inside a value-read response for the client having called the separate `/metadata/<key>` endpoint.

If querying a version that has been soft-deleted or destroyed, readable content may no longer be returned; the `read` capability does not recover or bypass version state.

### A `read` Permission Is Not Limited to Only the Latest Version

When a policy says:

```hcl
path "secret/data/payments/prod/database" {
  capabilities = ["read"]
}
```

That rule matches the **key's read path**; version selection is sent via the `?version=n` query parameter. Therefore, **do not assume** an ACL on `data/<key>` only allows reading the latest version. If older versions remain available and the token can read the data endpoint, the application can request them.

To govern historical data, establish appropriate version-retention/deletion workflows rather than relying solely on the word `read` in HCL.

## 4. The `metadata/` Branch: Key Details and Version History

The `metadata/` endpoint serves **two main kinds of operations**:

1. **Single-key metadata:** reading or managing settings and version history for that key.
2. **Listing keys under a prefix:** returning **key names**, without returning any secret values.

### 4.1. Reading Metadata for a Key

Request:

```text
GET /v1/secret/metadata/payments/prod/database
```

Policy:

```hcl
path "secret/metadata/payments/prod/database" {
  capabilities = ["read"]
}
```

An abbreviated metadata response:

```json
{
  "data": {
    "current_version": 3,
    "oldest_version": 1,
    "max_versions": 0,
    "cas_required": false,
    "delete_version_after": "0s",
    "versions": {
      "1": { "destroyed": false, "deletion_time": "" },
      "2": { "destroyed": false, "deletion_time": "" },
      "3": { "destroyed": false, "deletion_time": "" }
    }
  }
}
```

Depending on version and configuration, the response may also include `created_time`, `updated_time`, or `custom_metadata`. Key fields:

| Field | Meaning |
| --- | --- |
| `current_version` | Highest version number created for the key |
| `oldest_version` | Oldest version still retained within retention limits |
| `versions` | Per-version details, such as creation/deletion timestamps and destroyed status |
| `max_versions` | Version retention limit configured on metadata/config; `0` typically means use the default setting |
| `cas_required` | Whether CAS is mandatory on writes |
| `delete_version_after` | Lifecycle setting to automatically soft-delete versions after a duration |
| `custom_metadata` | Organization-defined metadata attached to the key, if used |

**Reading metadata does not expose passwords or API keys** stored in `data.data`. Even so, metadata can reveal environment names, secret age, rotation cadence, or business labels. Thus, metadata requires its own authorization policy.

### 4.2. Listing Key Names

To see the keys directly under prefix `payments/prod`, Vault receives:

```text
LIST /v1/secret/metadata/payments/prod
```

Some HTTP clients represent a LIST operation as a GET with `?list=true`; the ACL capability is still `list`. Example name response:

```json
{
  "data": {
    "keys": [
      "database",
      "service-a/",
      "service-b/"
    ]
  }
}
```

A trailing `/` typically indicates a child prefix, but this is a **list of names**, not secret values. An appropriate policy for a single-level listing:

```hcl
path "secret/metadata/payments/prod" {
  capabilities = ["list"]
}
```

If a tool needs to descend into child prefixes, consider:

```hcl
# Add only for tools that genuinely must traverse multiple levels.
path "secret/metadata/payments/prod/*" {
  capabilities = ["list"]
}
```

**Important:** LIST results are **not filtered by `read` permissions on individual child keys**. A token can see many secret names via `list` even if it cannot read any values. Never grant `list` on a broad parent prefix to a workload that only needs one known key.

### 4.3. Managing Metadata Is a Separate Permission

Beyond GET and LIST, KV v2 provides APIs to create/update key metadata or settings, a PATCH metadata API on supported versions, and DELETE metadata. These operations **are not equivalent to merely viewing metadata**:

| API at `secret/metadata/<key>` | Relevant capability | Effect |
| --- | --- | --- |
| GET | `read` | View key history and configuration |
| LIST at `metadata/<prefix>` | `list` | View key names under a prefix |
| POST | `create` or `update` as applicable | Configure key metadata, such as CAS or version policies |
| PATCH on supported APIs | `patch` | Partially update metadata fields |
| DELETE | `delete` | Deletes **metadata and all versions** of the key |

Be especially careful with **DELETE `metadata/<key>`**: it wipes out all versioned data for that key, far stronger than DELETE `data/<key>` which only soft-deletes the latest version. Normal runtime applications **never need** `delete` on metadata.

A view-only inventory policy without modification rights:

```hcl
# Read metadata of a specific key.
path "secret/metadata/payments/prod/database" {
  capabilities = ["read"]
}

# List only the exact prefix needed for inventory.
path "secret/metadata/payments/prod" {
  capabilities = ["list"]
}
```

The policy above **does not grant** `read` on `secret/data/payments/prod/database`, so it does not allow reading secret values unless the token carries another policy granting it.

## 5. `delete/`, `undelete/`, `destroy/`: Distinct from `data/` and `metadata/`

Beyond the two main branches, KV v2 provides dedicated endpoints for version lifecycle management. All actions involve "deleting" or "restoring", yet their ACL paths differ:

```mermaid
flowchart LR
    A["Version 3 readable"] -->|"DELETE data/<key> or POST delete/<key>"| B["Soft-deleted"]
    B -->|"POST undelete/<key>"| A
    A -->|"POST destroy/<key>"| C["Destroyed"]
    B -->|"POST destroy/<key>"| C
    C --> D["Value unrecoverable"]
```

| Operation | KV v2 endpoint | HTTP | ACL capability |
| --- | --- | --- | --- |
| Soft-delete **latest version** | `secret/data/<key>` | DELETE | `delete` |
| Soft-delete **specified versions** | `secret/delete/<key>` | POST | `update` |
| Undelete soft-deleted versions | `secret/undelete/<key>` | POST | `update` |
| Permanently destroy specific versions | `secret/destroy/<key>` | POST | `update` |
| Delete metadata and all versions | `secret/metadata/<key>` | DELETE | `delete` |

Example of a cleanup job allowed only to soft-delete specific versions:

```hcl
path "secret/delete/payments/prod/temporary" {
  capabilities = ["update"]
}
```

This **does not grant permission** to permanently destroy versions at `secret/destroy/payments/prod/temporary`. Conversely, having `delete` on `secret/data/payments/prod/temporary` does not automatically grant `update` on the `delete/` endpoint.

A **KV version** is a historical data revision. It differs from a **dynamic secret lease** (such as database credentials) and from a **Vault token TTL**. When a token expires, KV versions are not deleted; when a KV version is soft-deleted, a token with read permission cannot restore its contents on its own.

## 6. Designing Policies Across Three Workloads

Suppose an enterprise runs:

- `payments-api` that only reads its secret configuration at runtime.
- `payments-rotation-job` that writes new secrets when rotating credentials.
- `payments-audit-tool` that inspects version history, and only lists key names if an inventory feature requires it.

Separating policies by responsibility limits what can be abused if a single process is compromised.

### 6.1. Runtime Service: Read Values Only

```hcl
# payments-api-runtime.hcl
path "secret/data/payments/prod/database" {
  capabilities = ["read"]
}
```

A token with this policy **does not automatically receive** `list`, `read` on metadata, `update` on data, or `destroy`. If the service already knows the key to read, this is usually sufficient for KV v2.

### 6.2. Rotation Job: Write a Single Key Only

```hcl
# payments-rotation-job.hcl
path "secret/data/payments/prod/database" {
  capabilities = ["create", "update"]
}
```

A writer that must create the secret on its first run and update it thereafter needs both capabilities. It **does not inherently need** `read`/`list` or version-deletion permissions.

When KV v2 **check-and-set (CAS)** is enabled, the job must also supply a version precondition on writes. CAS prevents concurrent overwrites; **CAS is not an ACL capability**. If the job needs the current version to compute CAS, identify the exact source of the version and evaluate granting the corresponding metadata/value read permission per business needs, rather than opening the entire mount.

Example KV v2 write payload with CAS (values below are illustrative):

```json
{
  "options": { "cas": 3 },
  "data": {
    "username": "billing_service",
    "password": "<test-value>"
  }
}
```

`cas: 3` requires the write to match current version 3; `cas: 0` is used when requiring that the key must not yet exist. If CAS fails to match, Vault rejects the write even when the token has full ACL rights.

### 6.3. Audit/Inventory Tool: Read Metadata, Optionally List

```hcl
# payments-audit-tool.hcl
path "secret/metadata/payments/prod/database" {
  capabilities = ["read"]
}

# Only when the tool needs to browse key names under the prefix:
path "secret/metadata/payments/prod" {
  capabilities = ["list"]
}
```

For a tool monitoring **one known key**, omit `list`. If it must browse child prefixes, add the required `list` paths at each level. Remember that anyone with `list` sees key names, even without permission to read secret contents.

### 6.4. Permissions That Must Always Be Reviewed Separately

```hcl
# ANTI-PATTERN: overly broad scope for a service reading a single secret.
path "secret/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

A broad policy like this can span `data/`, `metadata/`, `delete/`, `undelete/`, `destroy/`, and related endpoints. "Granting enough permissions to stop seeing 403" undermines least privilege and makes incident investigation harder.

## 7. From Spring Vault to `data/` and `metadata/` Endpoints

In Spring Vault, the `VaultKeyValueOperations` utility API understands the KV v1/KV v2 distinction. When selecting `KeyValueBackend.KV_2`, **do not manually prepend `data/` or `metadata/`** to the logical key.

### 7.1. Reading Data with `VaultKeyValueOperations`

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentsSecrets {

    private final VaultKeyValueOperations kv;

    public PaymentsSecrets(VaultTemplate vaultTemplate) {
        // "secret" is the actual KV v2 mount.
        kv = vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Map<String, Object> loadDatabaseConfig() {
        // Key is passed relative to the mount; Spring Vault adds data/.
        VaultResponse response = kv.get("payments/prod/database");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Database secret not found");
        }
        return response.getData();
    }
}
```

The corresponding HTTP path is:

```text
GET /v1/secret/data/payments/prod/database
```

The runtime policy only needs:

```hcl
path "secret/data/payments/prod/database" {
  capabilities = ["read"]
}
```

If code writes `kv.get("data/payments/prod/database")` while `KV_2` is selected, Spring Vault can prepend another `data/` to the key. That is a code bug, not a reason to add permissions for the malformed path.

### 7.2. Listing Names with `list(...)`

An inventory tool might call:

```java
VaultKeyValueOperations kv = vaultTemplate.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

// Use only in a tool granted inventory permissions.
java.util.List<String> names = kv.list("payments/prod");
```

Spring Vault uses the `metadata/` endpoint for KV v2 listing, so `list` is required at `secret/metadata/payments/prod`. It **does not** retrieve secret contents and does not use `read` on `data/`.

### 7.3. Reading Single-Key Metadata via the Direct API

If a tool genuinely needs version history, it can use the lower-level Vault API:

```java
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class PaymentsMetadataReader {

    private final VaultTemplate vaultTemplate;

    public PaymentsMetadataReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public VaultResponse loadVersionMetadata() {
        return vaultTemplate.read(
                "secret/metadata/payments/prod/database");
    }
}
```

The HTTP path is:

```text
GET /v1/secret/metadata/payments/prod/database
```

This requires `read` **on the metadata path**, not `read` on the data path. When calling `VaultTemplate.read(...)` directly, the developer supplies the **actual endpoint**; there is no `KeyValueBackend.KV_2` layer automatically inserting segments.

### 7.4. Differences Across `put(...)` and `delete(...)` Operations

Common operations:

| Spring Vault usage | Target KV v2 API path | Capability to evaluate |
| --- | --- | --- |
| `kv.get("payments/prod/database")` | `secret/data/payments/prod/database` | `read` |
| `kv.put("payments/prod/database", values)` | `secret/data/payments/prod/database` | `create`/`update` depending on state |
| `kv.delete("payments/prod/database")` | `secret/data/payments/prod/database` via DELETE | `delete` |
| `kv.list("payments/prod")` | `secret/metadata/payments/prod` | `list` |
| `vaultTemplate.read("secret/metadata/payments/prod/database")` | `secret/metadata/payments/prod/database` | `read` |

Technically, a single `VaultTemplate` can invoke multiple endpoints, yet **that is no reason to grant all permissions to one token**. In real systems, runtime services, writers, and inventory tools should each have dedicated auth roles/tokens.

## 8. Connecting to Workload Authentication, Tokens, and Leases

A token carrying `payments-api-runtime` only matters when **the actual workload receives that token** from authentication. For example:

1. Pod `payments-api` logs into Vault using a Kubernetes auth role bound to an approved ServiceAccount and namespace.
2. Vault issues a token with a policy to read a single KV v2 data key.
3. Spring Vault sends `GET secret/data/payments/prod/database` with that token.
4. Vault evaluates ACLs and returns the data when permissions match; no secret is returned if the policy or token is invalid.

Similarly, AppRole or another auth method can be used for batch jobs. **Never embed a root token in a Java service**, and never share a token between runtime and a secret-writing job just because both access the same mount.

Distinguish three concepts:

| Concept | Characteristic | Relation to `data/`/`metadata/` |
| --- | --- | --- |
| **Token TTL** | Duration a token may authenticate requests; renewable per rules | An expired token causes requests to fail even when path/capability are right |
| **KV v2 version** | Content revision created by writes | `data/` reads/writes versions; `metadata/` exposes history |
| **Dynamic-secret lease** | Lifecycle of dynamic credentials from engines like database | A lease is not a KV version and is not automatically renewed by a KV read policy |

If a token expires, inspect session management, renewal capability, or re-login logic; **do not open `secret/*` ACLs** to try to fix it. If a version is soft-deleted, inspect the proper `undelete/` recovery workflow and approved permissions; renewing a token does not restore that version.

Transit and PKI have **their own endpoints**, such as `transit/encrypt/<key>` or `pki_int/issue/<role>` when mounted under those names. Those two engines **do not use KV v2's `data/`/`metadata/` layout**. A token using Transit or PKI must have policies matching its specific endpoints and business goals, without reusing KV v2 path rules.

## 9. Verifying via CLI: Do Not Confuse Logical Keys with API Paths

With KV v2 mount `secret/`, the Vault CLI operates on **logical keys**:

```bash
# Read data; CLI maps automatically to data/.
vault kv get -mount=secret payments/prod/database

# View key history/metadata settings; CLI uses metadata/.
vault kv metadata get -mount=secret payments/prod/database

# List key names under a prefix; CLI uses metadata/ with LIST.
vault kv list -mount=secret payments/prod
```

Conversely, when checking capabilities, pass the **exact post-mapping API path**:

```bash
# Run with a narrowly scoped test workload token.
vault token capabilities secret/data/payments/prod/database
vault token capabilities secret/metadata/payments/prod/database
vault token capabilities secret/metadata/payments/prod
vault token capabilities secret/destroy/payments/prod/database
```

Expected results for a data-read-only runtime service token:

| Path checked | Expected result |
| --- | --- |
| `secret/data/payments/prod/database` | `read` |
| `secret/metadata/payments/prod/database` | `deny` |
| `secret/metadata/payments/prod` | `deny` |
| `secret/destroy/payments/prod/database` | `deny` |

If the token carries additional policies, results may be broader than expected. Inspect **all effective policies**, not just a single HCL file in Git.

`vault token capabilities` itself calls a permission-inspection API; in some configurations, a token lacking self-inspection permissions cannot execute the command. In those cases, use a diagnostic tool or identity authorized by an administrator; **do not add unnecessary admin permissions to runtime**.

## 10. Diagnosing `403`, `404`, and Version Errors

Suppose `kv.get("payments/prod/database")` fails. Follow this order:

1. **Identify the mount:** does the real environment have `secret/`, `kv-prod/`, or another name? Is the engine KV v2 or KV v1?
2. **Identify the HTTP API path:** `kv.get()` with `KV_2` reads `<mount>/data/<key>`; `kv.list()` uses `<mount>/metadata/<prefix>`.
3. **Inspect the token:** which policies is the auth role issuing; has the token exceeded TTL or been revoked?
4. **Inspect ACLs:** is the capability granted on the **full API path** or only on the logical key?
5. **Inspect data state:** does the key exist, is the version active, and is there a CAS constraint?
6. **Inspect the actual request:** separate authorization failures from data, payload, or secrets-engine errors.

| Symptom | Likely check | Resolution |
| --- | --- | --- |
| `403` on GET data | Policy only has `read` on `secret/payments/...` or `secret/metadata/...` | Move read permission to the exact `secret/data/<key>` path |
| `403` on LIST | Only has `read` on data, lacks `list` on metadata prefix | Grant `list` only when browsing names is truly needed |
| `403` on GET metadata | Has `read` on data, not on metadata | Verify version-history requirement, then grant on `metadata/<key>` |
| `403` on POST metadata | Token only has metadata read, lacks management permission | Split metadata management into an approved identity |
| `403` on DELETE metadata | Lacks `delete` on metadata | Default denial is right; this deletes all key data |
| `404` on GET data | Wrong key/mount, secret does not exist yet, or version deleted | Verify mount name, key, and version state using an appropriate identity |
| Write fails with `400` or CAS error | Wrong `cas`, `cas_required` enabled, invalid payload | Check current version and CAS policy; do not widen ACLs |
| Works with root token, fails with service token | Root token masks wrong workload policy | Re-test with the real auth role/token |
| Works initially, fails later | Token expired, renew/re-login failed | Inspect token lifecycle and session management |

Some endpoints return different status codes depending on Vault version, request type, or client layer. Never rely on **a single status code** alone to conclude the root cause; combine application logs and Vault audit records within authorized bounds.

### Safe Monitoring

- Enable an audit device and track denied requests by **workload**, endpoint, and operation type.
- Never log `data.data` values, tokens, SecretIDs, private keys, or password-bearing payloads.
- Key names and `custom_metadata` can also expose environment/business details; restrict broad visibility and protect logs.
- Monitor token renew/re-login failures, unusual version updates, and unexpected attempts to LIST or DELETE metadata.
- Review every HCL policy change and mount/version backend change before deploying to production.

## 11. Minimal Integration Testing for Spring Vault

Set up an isolated Vault test instance or integration environment:

- Mount KV v2 at `secret/`.
- Provision key `payments/prod/database` with **test data** and multiple versions if testing history.
- Create an auth role/token `runtime` with only `read` on `secret/data/payments/prod/database`.
- Create an auth role/token `metadata-reader` with only `read` on `secret/metadata/payments/prod/database`; consider a separate token for `list`.
- Run Spring Vault with each role's token, verifying both **allowed** operations and operations that **must be denied**.

| Case | Data-reading runtime token | Metadata-reader token |
| --- | --- | --- |
| GET `secret/data/payments/prod/database` | Succeeds | Denied |
| GET `secret/metadata/payments/prod/database` | Denied | Succeeds |
| LIST `secret/metadata/payments/prod` | Denied | Denied if only granted metadata `read` |
| POST `secret/data/payments/prod/database` | Denied | Denied |
| DELETE `secret/data/payments/prod/database` | Denied | Denied |
| DELETE `secret/metadata/payments/prod/database` | Denied | Denied |
| POST `secret/destroy/payments/prod/database` | Denied | Denied |

For denial tests to be meaningful, **a valid mount, key, and version** must already exist; a "key not found" result does not prove the ACL blocked the call. Never run write/delete tests against production secrets. If the system uses Kubernetes auth, AppRole, or another workload mechanism, verify the policies attached to **each role's actual identity**, not just static HCL files.

## 12. Practice Exercises

### Exercise 1 — Read Values Only, Not History

The KV v2 mount is `config-kv/`. Service `email-api` only needs to read `email-api/smtp` and must not see key lists or version history. Write the policy.

<details>
<summary>Suggested answer</summary>

```hcl
path "config-kv/data/email-api/smtp" {
  capabilities = ["read"]
}
```

Do not grant `read`/`list` on `config-kv/metadata/...`. Use the service token to verify GET data succeeds and GET metadata/LIST are denied.

</details>

### Exercise 2 — Check Versions Only, Without Reading Passwords

A tool needs `current_version`, `oldest_version`, and version states of key `apps/runtime` on mount `kv-prod/`, without reading the values. Which permission should be granted?

<details>
<summary>Suggested answer</summary>

```hcl
path "kv-prod/metadata/apps/runtime" {
  capabilities = ["read"]
}
```

The GET API is `/v1/kv-prod/metadata/apps/runtime`. Do not grant `read` on `kv-prod/data/apps/runtime`. Since the tool already knows the key, `list` is unnecessary.

</details>

### Exercise 3 — Listing Names Without Reading Contents

Someone with a `list` policy at `secret/metadata/payments/prod` sees the name `database`, yet `vault kv get -mount=secret payments/prod/database` returns `403`. Is the configuration broken?

<details>
<summary>Suggested answer</summary>

No. `list` on a metadata prefix only allows viewing **names**, while `vault kv get` requires `read` on `secret/data/payments/prod/database`. Denying value reads is correct if the user is only tasked with inventorying key names.

</details>

### Exercise 4 — Soft-Delete vs. Permanent Destruction

A job has `delete` on `secret/data/apps/temp`. Can it call `POST /v1/secret/destroy/apps/temp` or `DELETE /v1/secret/metadata/apps/temp`?

<details>
<summary>Suggested answer</summary>

No. Permanently destroying versions goes through `secret/destroy/apps/temp` and requires `update` on that endpoint. Deleting metadata and all versions goes through `secret/metadata/apps/temp` and requires `delete` on the **metadata path itself**. Capabilities on `data/` do not extend to those two endpoints.

</details>

### Exercise 5 — Misconstructing the Logical Key in Spring Vault

Code declares `opsForKeyValue("secret", KeyValueBackend.KV_2)` and then calls `get("data/payments/prod/database")`. Why should you not "fix" the policy to match the generated request?

<details>
<summary>Suggested answer</summary>

Because `VaultKeyValueOperations` already handles the `data/` branch when KV v2 is selected. The `get(...)` argument should be `payments/prod/database`. Fix the code to call the right API and keep the policy allowing only `secret/data/payments/prod/database`; granting access for a duplicated `data/` path masks an implementation bug.

</details>

## 13. KV v2 Policy Review Checklist

Before deploying, confirm:

1. **Right mount:** `secret`, `kv-prod`, or a custom mount comes from real Vault configuration, not from an example.
2. **Right version:** the engine is KV v2; for KV v1, the `data/`/`metadata/` split does not apply.
3. **Right API path:** `data/<key>` for values; `metadata/<key>` for viewing/configuring history; `metadata/<prefix>` for LIST.
4. **Right capabilities:** runtime only `read` on data, writer `create`/`update` on data, inventory only `read`/`list` on metadata when needed.
5. **Deletions distinguished:** DELETE `data/`, POST `delete/`, POST `destroy/`, and DELETE `metadata/` are not the same permission.
6. **Version-read scope understood:** `read` on data can permit reading older surviving versions; define retention and `destroy` workflows where needed.
7. **CAS independent of ACL:** writers must still satisfy CAS/version requirements even when write capability is granted.
8. **Spring Vault composes paths properly:** `opsForKeyValue("<mount>", KV_2)` takes the logical key without repeating `data/` or the mount inside `get(...)`/`list(...)`.
9. **Right workload identity:** policies are attached to the corresponding service/job token, with TTL/renewal and re-login managed properly.
10. **Tests include blocked cases:** verify GET data, GET metadata, LIST, write, delete, and destroy on test fixtures with a restricted token.

**Remember:** In KV version 2, `data/` answers *"Who can do what with the secret value?"*, while `metadata/` answers *"Who can view/manage information about the key and its versions?"*. Separating these two endpoint groups lets Spring Vault use `VaultTemplate` and workload authentication safely, control secret lifecycles clearly, and pinpoint access errors at their root cause.
