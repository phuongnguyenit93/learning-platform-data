# Meaning of `delete` on a Versioned KV Engine

When a Java application uses **Spring Vault** to read or write secrets in **HashiCorp Vault**, an operation named `delete` can easily be misunderstood: does deleting a secret mean the data vanishes permanently? With the **KV secrets engine version 2 (KV v2)**, the answer is **no**. Most `delete` operations simply *mark a version as deleted*, retaining the data so it can be restored. To genuinely destroy data, you must invoke a different operation with separate permissions.

This lesson belongs to the **Vault Repository** chapter and explains the full meaning of `delete` on a versioned KV store, how it affects application reads, how to invoke it via `VaultTemplate`, as well as implications for authorization, error handling, and operations.

## 1. First: How Do KV v1 and KV v2 Differ?

Vault has two KV engine versions to distinguish:

| Attribute | KV v1 | KV v2 |
|---|---|---|
| Stores prior versions | No: overwriting replaces the value | Yes: every write creates a new version |
| Standard `delete` | Deletes the secret from the key; no versioned `undelete` | Soft delete; marks the version unreadable |
| Restoring a soft-deleted version | Not supported | Yes, via `undelete` if not destroyed/pruned |
| Permanently erasing a version | No version concept | `destroy` |
| Deleting all history of a key | Deletes the key | `metadata delete` |
| Data API path | `secret/<path>` | `secret/data/<path>` |

Throughout this lesson, assume KV v2 is mounted at `secret/` and the application's secret resides at relative path `apps/payments`. Therefore:

- **Mount:** `secret` — KV engine name.
- **Secret path:** `apps/payments` — key inside the engine.
- **Data read/write API:** `/v1/secret/data/apps/payments`.
- **History management APIs:** separate endpoints such as `/v1/secret/metadata/apps/payments`.

In Spring Vault's `VaultVersionedKeyValueOperations`, pass `secret` as the mount name and `apps/payments` as the path. Never prepend `data/` manually, because Spring Vault's API handles that prefix automatically.

## 2. What Is a Version and What Happens After Delete?

Suppose an application writes three values for `apps/payments`:

| Version | Illustrative Value | Initial State |
|---|---|---|
| 1 | `api-key=demo-01` | Readable |
| 2 | `api-key=demo-02` | Readable |
| 3 | `api-key=demo-03` | Readable; latest version |

When executing:

```bash
vault kv delete -mount=secret apps/payments
```

Vault **soft-deletes version 3**, which is the latest version at the time the request is processed. Version 3's data is not wiped from KV v2; it is only marked deleted:

| Version | After `delete` | Direct Read by Version |
|---|---|---|
| 1 | Active | Readable |
| 2 | Active | Readable |
| 3 | Soft deleted | Fails unless undeleted |

Four common misconceptions:

1. **`delete` does not automatically promote version 2 to the new `latest`.** Metadata still records version 3 as `current_version`. A default read does not silently fall back to version 2: because the latest version is deleted, reading `latest` returns nothing.
2. **Older versions remain subject to retention policy.** If a caller knows the version number and holds read permission, it can still request version 1 or 2. That does not mean older versions replace the deleted latest version automatically.
3. **Restoring does not create a new version.** Running `undelete` on version 3 makes version 3 itself readable again; the version number does not increment for that operation.
4. **Subsequent writes create a new version.** After version 3 is soft-deleted, a valid `put` creates version 4. Version 3 remains marked deleted until restored or destroyed.

### Lifecycle of a version

```mermaid
flowchart LR
    A["Version N: readable"] -->|"delete"| B["Version N: soft deleted"]
    B -->|"undelete"| A
    A -->|"destroy"| C["Version N: destroyed"]
    B -->|"destroy"| C
    A -->|"metadata delete of key"| D["Key and all history deleted"]
    B -->|"metadata delete of key"| D
    C -->|"metadata delete of key"| D
```

`Destroyed` is irreversible via `undelete`. `Metadata delete` is even broader: it deletes the key's metadata and every version belonging to it. This diagram describes *logical data state inside KV v2*, not copies already stored externally by applications, backups, or other systems.

## 3. Four Operations That Must Be Distinguished

### 3.1. `delete`: soft-deleting the latest or specified versions

**Delete the latest version**:

```http
DELETE /v1/secret/data/apps/payments
X-Vault-Token: <token>
```

CLI equivalent:

```bash
vault kv delete -mount=secret apps/payments
```

**Delete specific versions 1 and 3**:

```http
POST /v1/secret/delete/apps/payments
X-Vault-Token: <token>
Content-Type: application/json

{"versions":[1,3]}
```

CLI:

```bash
vault kv delete -mount=secret -versions=1,3 apps/payments
```

These two endpoints have distinct meanings. `DELETE .../data/...` targets **the latest version at processing time**, whereas `POST .../delete/...` targets **an explicit list of version numbers**. Both are soft deletes; data is not permanently destroyed.

### 3.2. `undelete`: restoring one or more versions

```http
POST /v1/secret/undelete/apps/payments
X-Vault-Token: <token>
Content-Type: application/json

{"versions":[3]}
```

CLI:

```bash
vault kv undelete -mount=secret -versions=3 apps/payments
```

This command restores only **soft-deleted** data still retained in KV v2. It cannot restore `destroy`ed versions, versions evicted by retention limits, or keys whose metadata was deleted. Calling `undelete` on an older version does not make it the latest version either.

### 3.3. `destroy`: permanently erasing data of selected versions

```http
PUT /v1/secret/destroy/apps/payments
X-Vault-Token: <token>
Content-Type: application/json

{"versions":[1,2]}
```

CLI:

```bash
vault kv destroy -mount=secret -versions=1,2 apps/payments
```

After this operation, data for versions 1 and 2 can no longer be recovered through the KV v2 API. Metadata history may still list those versions with `destroyed=true`; other versions of the same key are unaffected.

### 3.4. `metadata delete`: deleting the entire key and all versions

```http
DELETE /v1/secret/metadata/apps/payments
X-Vault-Token: <token>
```

CLI:

```bash
vault kv metadata delete -mount=secret apps/payments
```

This is the broadest operation: it deletes metadata, history, and data for **all versions** of `apps/payments`. Afterward, neither metadata nor any prior version of the key can be read. If the key is recreated later, it starts a fresh version sequence; `undelete` cannot restore deleted history.

### Comparison table to choose the right operation

| Goal | CLI | KV v2 API | Reversible? |
|---|---|---|---|
| Temporarily hide latest | `vault kv delete` | `DELETE /data/:path` | Yes, `undelete` that version |
| Temporarily hide versions 2, 3 | `vault kv delete -versions=2,3` | `POST /delete/:path` | Yes, if not destroyed/pruned |
| Restore version 2 | `vault kv undelete -versions=2` | `POST /undelete/:path` | Applies to soft-deleted versions |
| Destroy version 2 data | `vault kv destroy -versions=2` | `PUT /destroy/:path` | No |
| Delete entire key and history | `vault kv metadata delete` | `DELETE /metadata/:path` | Not via KV v2 |

In the API column, abbreviated paths all live under `/v1/secret/`. `:path` is the relative path `apps/payments`. Never confuse `vault kv delete` with `vault kv metadata delete` just because both contain the word `delete`.

## 4. Hands-On Verification with the Vault CLI

Run this lab only on a **dedicated test KV v2** with an appropriately scoped token. All values below are dummy data; never use real access keys.

If the `secret/` mount does not exist yet on your test Vault:

```bash
vault secrets enable -path=secret -version=2 kv
```

If the mount already exists, do not run `enable` again; inspect the mount configuration first. Next, create two versions:

```bash
vault kv put -mount=secret apps/payments api-key=demo-01
vault kv put -mount=secret apps/payments api-key=demo-02

# Inspect latest and both specific versions
vault kv get -mount=secret apps/payments
vault kv get -mount=secret -version=1 apps/payments
vault kv get -mount=secret -version=2 apps/payments
vault kv metadata get -mount=secret apps/payments
```

Expected output: `current_version` is 2; both version 1 and version 2 are readable before deletion.

**Step 1 — Soft-delete latest (version 2)**:

```bash
vault kv delete -mount=secret apps/payments

# This command can no longer retrieve latest v2
vault kv get -mount=secret apps/payments

# Version 1 can still be read by explicit version number
vault kv get -mount=secret -version=1 apps/payments

# Inspect deletion_time and destroyed on v2
vault kv metadata get -mount=secret apps/payments
```

Expected result: reading `latest` fails, yet version 1 remains intact. Version 2 metadata shows a `deletion_time`, while `destroyed` remains `false`.

**Step 2 — Restore version 2**:

```bash
vault kv undelete -mount=secret -versions=2 apps/payments
vault kv get -mount=secret apps/payments
vault kv metadata get -mount=secret apps/payments
```

Expected result: reading `latest` returns `demo-02` again, `deletion_time` on version 2 is cleared, and no version 3 is created.

**Step 3 — Destroy only version 1**:

```bash
vault kv destroy -mount=secret -versions=1 apps/payments
vault kv metadata get -mount=secret apps/payments
vault kv get -mount=secret -version=1 apps/payments
```

Expected result: version 1 metadata shows `destroyed=true`; reading version 1 fails. Version 2 remains intact.

**Step 4 — Delete the entire key and history**:

```bash
vault kv metadata delete -mount=secret apps/payments
vault kv metadata get -mount=secret apps/payments
vault kv get -mount=secret apps/payments
```

Expected result: neither metadata nor data remains for the key. The final two verification commands return an error status because the key no longer exists. This deletion cannot be undone with `undelete`.

> **Effective inspection tip:** Always compare `vault kv get` against `vault kv metadata get`. A failing `get` **is not enough** to conclude data was destroyed: it also occurs when `latest` is only soft-deleted or the token lacks read permission.

## 5. Performing the Same Operations with Spring Vault

In Java, use `VaultOperations`/`VaultTemplate` with **`VaultVersionedKeyValueOperations`** to act explicitly by version number. The following pattern applies to Spring Vault versions providing the versioned KV API:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

@Service
public class PaymentSecretHistoryService {

    private static final String PATH = "apps/payments";

    private final VaultVersionedKeyValueOperations kv;

    public PaymentSecretHistoryService(VaultOperations vaultOperations) {
        // "secret" is the KV v2 mount; PATH does not include "data/".
        this.kv = vaultOperations.opsForVersionedKeyValue("secret");
    }

    public int writeDemoValue(String value) {
        Versioned.Metadata metadata =
                kv.put(PATH, Map.of("api-key", value));
        return metadata.getVersion().getVersion();
    }

    public Versioned<Map<String, Object>> readLatest() {
        return kv.get(PATH);
    }

    public Versioned<Map<String, Object>> readVersion(int number) {
        return kv.get(PATH, Versioned.Version.from(number));
    }

    public void softDeleteLatest() {
        // Inherited method: soft-deletes the latest version.
        kv.delete(PATH);
    }

    public void softDeleteVersion(int number) {
        kv.delete(PATH, Versioned.Version.from(number));
    }

    public void restoreVersion(int number) {
        kv.undelete(PATH, Versioned.Version.from(number));
    }

    public void permanentlyDestroyVersion(int number) {
        kv.destroy(PATH, Versioned.Version.from(number));
    }

    public void permanentlyDeleteEntireKey() {
        kv.opsForKeyValueMetadata().delete(PATH);
    }
}
```

The most important aspect of this example is not the `delete` syntax itself, but **which API you choose to invoke**:

- `kv.delete(PATH)`: acts on latest, corresponding to KV v2 soft delete.
- `kv.delete(PATH, Version.from(n))`: soft-deletes **specific version n**.
- `kv.undelete(PATH, Version.from(n))`: restores soft-deleted version n.
- `kv.destroy(PATH, Version.from(n))`: destroys data of version n.
- `kv.opsForKeyValueMetadata().delete(PATH)`: deletes **the entire** key history.

When only simple CRUD is needed, `vaultOperations.opsForKeyValue("secret", KeyValueBackend.KV_2)` also provides `delete(path)`. However, whenever specifying version numbers, restoring, or destroying, `VaultVersionedKeyValueOperations` expresses intent far more accurately.

### Avoid two false assumptions in application code

**First:** after calling `softDeleteLatest()`, never assume `readLatest()` will fall back to an older active version. It may return `null` or throw depending on Vault's response and client handling; applications should handle having no readable current version.

**Second:** never infer which version number to delete from a stale earlier read. If two processes update the secret concurrently, deleting `latest` may hit a version written by the other process. For operational actions requiring strict precision, record and pass **the explicit version number**, enforce write access controls, and use CAS for concurrent data updates.

### When is an error expected?

| Scenario | Interpretation and Handling |
|---|---|
| Reading latest after soft delete | Treat as secret currently unavailable; never silently use an old key |
| Reading a destroyed version | Data for that version is gone from KV; do not loop `undelete` |
| HTTP `403` / permission denied | Check Vault policy and active token; do not conclude the key does not exist |
| HTTP `404` / version not found | Verify path, mount, version number, and metadata if authorized |
| `destroy` or metadata delete fails | Record error and verify state in Vault; never mark the action succeeded before confirming |

Version-management operations are governed by Vault tokens/sessions and their policies. This is **not** the same concept as token revocation or lease expiration: deleting a static KV secret version does not automatically invalidate values an application already retrieved, and vice versa.

## 6. ACLs: Why Delete, Undelete, and Destroy Need Separate Permissions

KV v2 HTTP paths use prefixes `data/`, `delete/`, `undelete/`, `destroy/`, and `metadata/`. Policies must therefore target **the actual endpoint** rather than just the logical key name.

Sample HCL policy for an operations role allowed to read, write, and soft-delete, while **prohibited** from destroying or deleting metadata:

```hcl
path "secret/data/apps/payments" {
  capabilities = ["create", "read", "update", "delete"]
}

path "secret/delete/apps/payments" {
  capabilities = ["update"]
}

path "secret/undelete/apps/payments" {
  capabilities = ["update"]
}

path "secret/metadata/apps/payments" {
  capabilities = ["read"]
}
```

This policy intentionally **omits** `update` on `secret/destroy/apps/payments` and `delete` on `secret/metadata/apps/payments`. If permanent erasure privileges are required, isolate them into a separate administrative role:

```hcl
# Reserved strictly for roles approved to destroy data
path "secret/destroy/apps/payments" {
  capabilities = ["update"]
}

path "secret/metadata/apps/payments" {
  capabilities = ["read", "delete"]
}
```

Runtime applications that only read secrets should usually hold only `read` on `secret/data/apps/payments`. Granting `destroy` or `metadata delete` to ordinary services dramatically widens the blast radius of coding bugs or leaked tokens.

Note: `list` permissions on the `metadata/` tree, if needed, must be granted separately based on key-browsing needs. Never grant a blanket `secret/*` wildcard just to operate on one secret.

## 7. What Does Metadata Reveal About Deletion State?

KV v2 stores metadata for version management. Common fields seen when reading metadata include:

| Field | Practical Meaning |
|---|---|
| `current_version` | Highest version number created for the key; **does not decrement** when latest is soft-deleted |
| `versions[n].deletion_time` | Timestamp when version n was marked deleted; empty if not soft-deleted or after undelete |
| `versions[n].destroyed` | `true` if version n's data was destroyed and cannot be restored via undelete |
| `oldest_version` | Info about the oldest retained version boundary currently kept in history |
| `max_versions` | Cap on retained versions (may be governed by engine-level configuration) |
| `delete_version_after` | Duration after which new versions are automatically soft-deleted per config |

Two lifecycle settings stand out:

1. **`delete_version_after`** can transition a version into soft-deleted state automatically after the configured duration. It does **not** mean data is destroyed immediately upon expiration.
2. **`max_versions`** caps retained history; older versions beyond the limit can be permanently evicted. Therefore, never promise that a soft-deleted version can *always* be recovered later.

From an application perspective, metadata answers three separate questions: **was the version ever created, is it currently readable, and has it been destroyed?** Distinguishing them requires appropriate metadata permissions and error handling.

## 8. Designing Delete Behavior in a Java Application

In a configuration or secrets management system, expected behaviors generally fall into these cases:

| Business Need | Recommended Operation | Reason |
|---|---|---|
| Temporarily disable a config while keeping rollback possible | `delete` specific version | Can `undelete` while the version remains retained |
| Recover from accidental deletion | `undelete` exact version | Restores original data without creating a new version |
| Remove a key holding secrets no longer permitted to be retained | `destroy` affected versions or `metadata delete` per scope | Destroys data instead of merely hiding it from `get` |
| Remove all history of a secret | `metadata delete` | Removes the entire key and history in KV v2 |
| Replace a secret value while preserving history | `put` creates a new version, paired with CAS when appropriate | `delete` is not a value-update mechanism |

For internal APIs, avoid exposing a vague `DELETE /secrets/{path}` endpoint that arbitrarily performs either soft delete or metadata deletion. Design explicit contracts—such as "disable version," "restore version," "destroy version," and "delete full history"—each with tailored authorization, audit logging, and confirmation checks.

When verifying integration behavior:

1. Write two versions and record the returned version numbers.
2. Soft-delete latest; verify `latest` reads fail while the older version remains directly readable.
3. Undelete latest; verify the old data returns and `current_version` does not increment.
4. Destroy one version; verify `destroyed=true` and `undelete` fails on that version.
5. In a test environment only, run `metadata delete` and confirm the entire key is gone.
6. Execute scenarios with two tokens: an authorized token and a restricted token, distinguishing data-state outcomes from `403` errors.

**Important boundary:** `destroy` and `metadata delete` describe data destruction in KV v2's API and logical storage. They do not automatically purge secrets already loaded by applications into memory, logs, caches, or independent backups/snapshots. If responding to a key compromise, you must also rotate or revoke the credential at its issuing system and audit external storage paths.

## 9. Self-Check Questions

1. A key has versions 1, 2, and 3. After `delete` on latest, why doesn't `get` automatically return version 2?
2. If you run `vault kv delete -versions=1,3`, is version 2 affected? Are versions 1 and 3 permanently destroyed?
3. Why can't `undelete` rescue a `destroy`ed version?
4. What is the difference between `kv.destroy(PATH, Version.from(2))` and `kv.opsForKeyValueMetadata().delete(PATH)`?
5. Which permissions on `secret/data/...` should a Java service that only reads latest hold? Does it need `destroy`?
6. After latest is soft-deleted, does writing a new version automatically undelete the old version?

**Reference summary:** `delete` marks a version unreadable; `undelete` clears that mark; `destroy` erases the selected version's payload; `metadata delete` removes the entire key and its history. Each operation has its own endpoint, ACL permissions, and recoverability guarantees.

## Official Documentation

- [HashiCorp Vault — KV secrets engine, comparing KV v1/v2](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — `kv delete` CLI](https://developer.hashicorp.com/vault/docs/commands/kv/delete)
- [HashiCorp Vault — `kv destroy` CLI](https://developer.hashicorp.com/vault/docs/commands/kv/destroy)
- [Spring Vault — `VaultVersionedKeyValueOperations`](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
- [Spring Vault — `VaultKeyValueMetadataOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueMetadataOperations.html)
