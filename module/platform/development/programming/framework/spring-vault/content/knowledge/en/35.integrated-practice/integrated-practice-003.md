# Managing Versioned KV with Concurrent Updates

Suppose two instances of a Spring Boot application edit configuration in HashiCorp Vault at the same time. Instance A reads the current configuration and changes `routing_mode` to `safe`; Instance B also reads that same version but changes `max_attempts` from `3` to `5`. If both write back the entire document without checking the version, the second write can **accidentally erase the first write's change**. This is the classic *lost update* bug.

In the **Integrated Practice** chapter of the `SPRING_VAULT` module, this exercise uses **Spring Vault**, `VaultTemplate`/`VaultOperations`, and the **KV secrets engine version 2 (KV v2)** to implement **optimistic concurrency control using Check-and-Set (CAS)**. It also practices reading version history, handling conflicts, checking Vault permissions, operating tokens, and observing errors without putting real secrets into code or logs.

> **Target outcome:** Every update to existing data must be based on the **current version read by the client**. If another client wrote in the meantime, Vault rejects the stale update; the application must never silently overwrite someone else's changes.

Values in this guide such as `routing_mode`, `max_attempts`, and `FAKE_ONLY_...` are test data. Operate only on a dev/lab Vault, mount, and dedicated token; **never run metadata-altering/overwrite/destroy commands on a production Vault**.

## 1. Problem: Two Writers Editing the Same KV Key

The `order-router` application manages a document in KV v2:

```text
Vault mount: secret/                 (KV v2)
Relative key: apps/order-routing
HTTP endpoint: /v1/secret/data/apps/order-routing
```

Initial payload:

```json
{
  "routing_mode": "normal",
  "max_attempts": 3,
  "owner": "orders-team",
  "audit_note": "FAKE_ONLY_INITIAL_CONFIGURATION"
}
```

This is a **multi-field document**, not a single scalar value. At version `8`, two processes work concurrently:

| Time | Writer A | Writer B | Vault |
|---|---|---|---|
| t0 | Reads version 8 | Reads version 8 | `routing_mode=normal`, `max_attempts=3` |
| t1 | Changes `routing_mode=safe` locally | Changes `max_attempts=5` locally | Version is still 8 |
| t2 | Writes full document based on version 8 | — | Creates version 9 |
| t3 | — | Writes full document based on version 8 | **Rejected due to CAS mismatch** |
| t4 | — | Re-reads version 9, computes intended change | No version 10 yet |
| t5 | — | Writes again with CAS version 9 | Creates version 10, preserving both changes |

Without CAS, at t3 B would write a document containing `routing_mode=normal` from its stale read, causing A's `safe` change to be lost even though B only meant to update `max_attempts`.

### Why Is KV v2 Suitable?

KV v2 has two related features that are **not synonymous**:

- **Versioning:** each successful write creates a new version; you can inspect metadata and read old versions as long as they are retained and have not been destroyed or pruned by retention policy.
- **CAS (Check-and-Set):** accepts a write request only if the version number in the request **matches the current version on the server**. This prevents conflicts before data is lost.

**Version history does not prevent lost updates on its own.** Without enabling and using CAS, history simply records accidentally overwritten versions. To prevent overwrites at write time, clients must supply a CAS condition.

## 2. Understanding Vault KV v2 `cas` Rules Precisely

KV v2 write API:

```http
POST /v1/secret/data/apps/order-routing
X-Vault-Token: <workload-token>
Content-Type: application/json

{
  "options": { "cas": 8 },
  "data": {
    "routing_mode": "safe",
    "max_attempts": 3,
    "owner": "orders-team",
    "audit_note": "FAKE_ONLY_CHANGE_A"
  }
}
```

`options.cas` is the **expected version at write time**. It is not the version you want Vault to create.

| `cas` value | Vault checks | Scenario |
|---|---|---|
| `0` | Key **has no versions yet** | Create a new key in *create-only* mode |
| `N > 0` | Current version of key equals `N` | Update based on the snapshot just read |
| Omitted `cas` | Writes without version check **if** CAS is not required | Risk of lost update |
| Omitted `cas` when `cas_required=true` | Vault rejects the write | Enforces CAS compliance across all writers |
| Stale `cas` sent | Vault rejects the write, usually HTTP `400` with CAS mismatch message | Catch conflict, re-read, and resolve |

**Avoid these misconceptions:**

1. `cas=0` means **write only if the key has never had any version**, not "overwrite any version."
2. When the current version is `9`, a writer holding stale version `8` must send `cas=8` and will be rejected. Never blindly increment `cas=9` without re-reading the corresponding document.
3. Soft delete **does not reset metadata or the version counter**. A key whose latest version is soft-deleted may read as having no data, yet `cas=0` is still invalid because the key already has history.
4. `cas_required` can be configured at the **mount** or **per-key** level, so never assume every environment permits non-CAS writes.
5. KV v2 CAS guards **a single key**; it does not create atomic transactions across multiple KV keys or external databases/APIs.

By API design, `POST /data/...` writes the **entire `data` map of the new version**. Do not treat `put` like JSON Merge Patch updating only a few fields. If you send only `max_attempts`, other existing fields may vanish in the new version.

## 3. Safe Read–Modify–Write Flow Model

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant V as Vault KV v2
    A->>V: GET data/apps/order-routing
    V-->>A: data + version 8
    B->>V: GET data/apps/order-routing
    V-->>B: data + version 8
    A->>A: Modify routing_mode
    B->>B: Modify max_attempts
    A->>V: POST data, cas=8
    V-->>A: 200, new version 9
    B->>V: POST data, cas=8
    V-->>B: 400, CAS mismatch
    B->>V: GET latest
    V-->>B: data + version 9
    B->>B: Re-evaluate change intent
    B->>V: POST updated data, cas=9
    V-->>B: 200, new version 10
```

If after B re-reads version 9, the user actually intended to **replace the whole configuration** rather than just changing `max_attempts`, do not auto-merge. Return a conflict to the client or ask for re-confirmation. In this lab, A and B intend to modify **independent fields**, so B can merge according to defined business rules.

**CAS is the final server-side safeguard.** Any business logic executed prior to the write (reading, validating, computing the payload) still needs sufficient consistency and must not blindly act on stale data.

## 4. Preparing a Test Vault

The steps below assume:

- A **dev/test Vault** with a KV v2 mount at `secret/`.
- Appropriate permissions to write data and change metadata in the lab environment.
- The `vault` CLI points to the lab `VAULT_ADDR` and is authenticated with a test token.
- The key `apps/order-routing` **does not exist yet**; if it collides, pick a new lab path instead of deleting someone else's metadata.
- The terminal host does not capture stdout containing real secrets into shared artifacts.

### 4.1. Checking Mount and KV v2 Configuration

An operator on the lab Vault can inspect:

```bash
# Inspect current mounts; avoid printing sensitive auth configuration details.
vault secrets list -detailed

# On KV v2, this reads the engine configuration.
vault read secret/config
```

For mount `secret`, Vault must report type `kv` and version `2`. If it is KV v1, the `data/`, `metadata/`, and CAS APIs **do not apply** as shown in this lesson. Never upgrade a production KV v1 mount to v2 without a migration plan.

### 4.2. Enabling CAS Requirement on the **Lab Key**

In a shared test environment, avoid changing mount-wide `secret/config` if other teams use it:

```bash
# Create/update metadata only for the demo key, requiring cas on every write.
vault kv metadata put -mount=secret \
  -cas-required=true \
  apps/order-routing

# Verify current_version and cas_required.
vault kv metadata get -mount=secret apps/order-routing
```

`vault kv metadata put` can **create metadata even before any data version exists**. From a data perspective it is still a new key; when writing version 1 for the first time, use CAS 0. The CAS requirement is enforced on the server so both operator CLI commands and all applications must respect it.

### 4.3. Creating the First Version with `cas=0`

```bash
vault kv put -mount=secret -cas=0 apps/order-routing \
  routing_mode=normal \
  max_attempts=3 \
  owner=orders-team \
  audit_note=FAKE_ONLY_INITIAL_CONFIGURATION

vault kv get -mount=secret apps/order-routing
```

Expected outcome: version `1`, with all fields present. **The `vault kv put` CLI typically converts argument values to strings**, so `max_attempts=3` may be stored as JSON string `"3"` rather than integer `3`. The Java examples below use real integers; to keep types consistent in the lab, write JSON via the HTTP API or Spring Vault instead of CLI arguments, or handle types appropriately.

Re-running the exact `-cas=0` command once the key already has a version must be rejected. This is the simplest check proving *create-only* enforcement works.

### 4.4. Reading Data and History

```bash
vault kv get -mount=secret apps/order-routing

# Specify a version; replace 1 with an existing version.
vault kv get -mount=secret -version=1 apps/order-routing

vault kv metadata get -mount=secret apps/order-routing
```

Check `current_version`, `oldest_version`, `max_versions`, `cas_required`, and version states. If a version retention cap is configured, older versions may have been pruned from storage; **versioning does not mean infinite retention**.

## 5. Simulating Concurrent Conflicts with Two Terminals

After step 4, assume the key is at version `1`. Otherwise, read the current version and substitute the appropriate CAS numbers.

Both **Terminal A** and **Terminal B** read version 1:

```bash
# Run in both terminals before either writer writes.
vault kv get -mount=secret apps/order-routing
```

In A, update `routing_mode` and send the **complete payload**:

```bash
# Terminal A: succeeds if current_version is still 1.
vault kv put -mount=secret -cas=1 apps/order-routing \
  routing_mode=safe \
  max_attempts=3 \
  owner=orders-team \
  audit_note=FAKE_ONLY_CHANGE_A
```

Vault creates version `2`. B also holds stale snapshot version 1 and only wants to increase `max_attempts`:

```bash
# Terminal B: must fail because -cas=1 is stale.
vault kv put -mount=secret -cas=1 apps/order-routing \
  routing_mode=normal \
  max_attempts=5 \
  owner=orders-team \
  audit_note=FAKE_ONLY_CHANGE_B
```

**Expected result for B:** Vault returns a CAS mismatch error (typically HTTP `400`). No new version is created from the failed write. Verify again:

```bash
vault kv get -mount=secret apps/order-routing
vault kv metadata get -mount=secret apps/order-routing
```

The current version is still `2`, with `routing_mode=safe`. B re-reads version 2, merges both changes according to business logic, and uses CAS 2:

```bash
# Terminal B after re-reading and deciding on a valid merge.
vault kv put -mount=secret -cas=2 apps/order-routing \
  routing_mode=safe \
  max_attempts=5 \
  owner=orders-team \
  audit_note=FAKE_ONLY_MERGED_CHANGE
```

Vault creates version `3`. Now you can inspect `-version=1`, `-version=2`, and `-version=3` to compare contents, provided retention allows.

**Experiment conclusion:** CAS **does not auto-merge**. It only prevents overwrites when the version has changed. The application itself must define what can be merged, what must return a conflict, and when user confirmation is needed.

## 6. Spring Vault: Choosing the Right Operations for KV v2

There is no need to manually assemble `data.data` JSON when `VaultVersionedKeyValueOperations` is available:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;

// VaultOperations bean configured with workload authentication.
VaultVersionedKeyValueOperations kv =
        vaultOperations.opsForVersionedKeyValue("secret");
```

The path passed to these operations is **relative to the mount**, e.g. `apps/order-routing`. Spring Vault inserts `data/` or `metadata/` for the corresponding KV v2 endpoint. Do not pass `secret/data/apps/order-routing` to `kv.get(...)`: doing so duplicates the path and produces errors.

### 6.1. Three Spring Vault Types Used

| Java type | Meaning | API |
|---|---|---|
| `Versioned<T>` | Data `T` plus version/metadata attached to the secret | `kv.get(path, T.class)` or `Versioned.create(...)` |
| `Versioned.Version` | Version number, e.g. `Version.from(8)` | `getVersion()`; used as the CAS expectation |
| `Versioned.Metadata` | Metadata of the read/written version (version, timestamps/status) | Returned by `kv.put(path, ...)` |
| `VaultVersionedKeyValueOperations` | Versioned KV v2 API for get, put, delete/undelete/destroy | `vault.opsForVersionedKeyValue(mount)` |
| `VaultKeyValueMetadataOperations` | Key metadata, retention, and CAS configuration API | `kv.opsForKeyValueMetadata()` |

**Note:** `VaultKeyValueOperations` can operate on KV v2, but it **does not provide CAS the way `VaultVersionedKeyValueOperations` does**. To guard read-modify-write flows, choose the versioned interface and pass `Versioned<T>` to `put`.

### 6.2. Reading the Current Version via Java API

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

class KvVersionReader {
    private final VaultVersionedKeyValueOperations kv;

    KvVersionReader(VaultOperations vault) {
        this.kv = vault.opsForVersionedKeyValue("secret");
    }

    Versioned<Map<String, Object>> readLatest() {
        Versioned<Map<String, Object>> current =
                Objects.requireNonNull(
                        kv.get("apps/order-routing"),
                        "KV v2 secret is absent or unreadable"
                );
        Objects.requireNonNull(
                current.getData(), "KV v2 version has no readable data"
        );
        return current;
    }
}
```

When a key does not exist yet, or its latest version was soft-deleted/destroyed, `get` may return no readable data. Do not assume this guarantees `current_version=0`; distinguish between "key was never created" and "key has metadata but latest is deleted."

## 7. Java Code: Safe Concurrent Updates with CAS

Suppose a business request only changes **`routing_mode`**, keeping other fields unchanged, and the caller supplies `expectedMode` as the value the client believes is current. The adapter will:

1. Read the latest version.
2. Verify the payload is a valid document.
3. Verify the current `routing_mode` equals `expectedMode`.
4. Copy the full map and update only `routing_mode`.
5. Write using `Versioned.create(newData, current.getVersion())`.
6. Receive the new version's metadata if Vault accepts the write.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

public final class OrderRoutingConfigService {

    static final String KEY = "apps/order-routing";
    private static final Set<String> ALLOWED_MODES =
            Set.of("normal", "safe", "disabled");

    private final VaultVersionedKeyValueOperations kv;

    public OrderRoutingConfigService(VaultOperations vault) {
        this.kv = vault.opsForVersionedKeyValue("secret");
    }

    public int changeRoutingMode(
            String expectedMode, String requestedMode) {

        if (!ALLOWED_MODES.contains(requestedMode)) {
            throw new IllegalArgumentException("Unsupported routing mode");
        }

        Versioned<Map<String, Object>> current =
                Objects.requireNonNull(
                        kv.get(KEY), "Routing configuration unavailable"
                );
        Map<String, Object> oldData = Objects.requireNonNull(
                current.getData(), "Current KV version has no data"
        );

        Object mode = oldData.get("routing_mode");
        if (!(mode instanceof String actualMode)) {
            throw new IllegalStateException(
                    "Invalid routing configuration schema"
            );
        }
        if (!Objects.equals(actualMode, expectedMode)) {
            throw new IllegalStateException(
                    "Business precondition no longer holds"
            );
        }

        // PUT creates a new document version: preserve unmodified fields.
        Map<String, Object> updated = new LinkedHashMap<>(oldData);
        updated.put("routing_mode", requestedMode);
        updated.put("audit_note", "FAKE_ONLY_CHANGE_FROM_APP");

        // Crucial step: pass the expected KV version, not a plain Map.
        Versioned<Map<String, Object>> writeWithCas =
                Versioned.create(updated, current.getVersion());

        Versioned.Metadata written = kv.put(KEY, writeWithCas);
        return written.getVersion().getVersion();
    }
}
```

Suppose the call read version `8`:

```java
Versioned<Map<String, Object>> current = kv.get("apps/order-routing");
int expectedVersion = current.getVersion().getVersion(); // 8

Map<String, Object> updated = new LinkedHashMap<>(current.getData());
updated.put("routing_mode", "safe");

// Correct: embed expected version inside Versioned.
kv.put("apps/order-routing",
    Versioned.create(updated, current.getVersion()));
```

In both snippets above, `put` is **not an application database transaction**. It only guarantees an atomic version check + write on **one** KV key in Vault. If before calling `put` you already charged a payment, sent an email, or wrote to a database, a subsequent CAS conflict will not automatically roll back actions outside Vault.

### 7.1. Dangerous Incorrect Patterns

```java
// WRONG for preventing lost updates:
kv.put("apps/order-routing", updated);     // No expected version attached.

// WRONG: guessing currentVersion incremented without re-reading payload.
kv.put("apps/order-routing",
    Versioned.create(updated, Versioned.Version.from(9)));

// WRONG: writing a partial map with PUT can drop other fields.
kv.put("apps/order-routing", Map.of("max_attempts", 5));
```

If `cas_required=true`, the plain Map calls will **be rejected by Vault** instead of overwriting. That is the benefit of the policy engine. However, the code is still wrong in its concurrency intent and will break wherever CAS is enforced.

### 7.2. When Business Rules Require User-Driven Conflict Resolution

Each editor reads data and version at their own moment. If both want to edit the **same field**, automatic merging can lose one person's intent. An application API might accept a request such as:

```json
{
  "expectedVersion": 8,
  "change": {
    "routing_mode": "safe"
  }
}
```

If the server sees that the current version is no longer `8`, return **HTTP 409 Conflict** from the business API with a fixed error code, such as `CONFIG_VERSION_CONFLICT`. Never return the raw Vault response or full secret data/metadata to the caller.

**Distinguish HTTP statuses:** Vault KV v2 may respond with **HTTP 400** for a CAS mismatch; your application's API layer **can map** this scenario to HTTP 409. Do not claim Vault itself always returns HTTP 409.

## 8. Initializing a New Key with CAS 0

To ensure a *create-if-absent* operation does not overwrite a key created concurrently by another instance:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.vault.support.Versioned;

Map<String, Object> initial = new LinkedHashMap<>();
initial.put("routing_mode", "normal");
initial.put("max_attempts", 3);
initial.put("owner", "orders-team");
initial.put("audit_note", "FAKE_ONLY_CREATED_FROM_APP");

Versioned<Map<String, Object>> createOnly =
        Versioned.create(initial, Versioned.Version.from(0));

Versioned.Metadata result =
        kv.put("apps/order-routing", createOnly);
```

Here `Versioned.Version.from(0)` expresses **CAS 0 on write**. If the key already has a version, Vault rejects it. Do not replace `Versioned.Version.from(0)` with `Versioned.create(initial)` assuming the server will infer *create-only*: the versionless form has different semantics and will be rejected when CAS is required.

**Important detail:** If a key already existed, its latest version was soft-deleted, and `kv.get(path)` returns no data, do not immediately invoke create-only. Check existing metadata if permitted or treat it as an intentional deletion; CAS 0 is not a tool for resurrecting an old key.

## 9. Reading a Specific Version and Managing History

Spring Vault allows selecting a specific version to review changes:

```java
import java.util.Map;
import org.springframework.vault.support.Versioned;

Versioned<Map<String, Object>> oldSnapshot = kv.get(
    "apps/order-routing",
    Versioned.Version.from(2)
);

if (oldSnapshot == null || oldSnapshot.getData() == null) {
    throw new IllegalStateException(
        "Requested historical version cannot be read"
    );
}
```

Reading older versions is suitable for **audits, comparisons, and operational support**, if policy and retention allow. However, never use an old version as the CAS value for an update when the current version is higher.

To create a new version carrying old contents (*restore by copying*), you must:

1. Read the historical version to restore.
2. Read the **actual current version** and check deleted/destroyed status.
3. Obtain operator/owner approval for the change.
4. Write the old contents back as a **new version**, using **CAS against the current version**.

This differs from **`undelete`**: `undelete` only clears the soft-delete marker on the specified version; it does not make that old version the latest or rewind newer version history.

### 9.1. Soft Delete, Undelete, and Destroy

| Operation | KV v2 behavior | Recoverable? |
|---|---|---|
| `delete(path, version)` | Marks a version as logically deleted | Usually yes via `undelete` before destroy/prune |
| `undelete(path, version)` | Removes the deleted marker for that version | Restores read access to that version; creates no new version |
| `destroy(path, version)` | Permanently erases data for that version | **No** |
| Delete key metadata | Deletes metadata and entire version history of the key | Do not treat as soft delete |
| Write new version with CAS | Creates a new record with updated contents | Older versions follow retention rules |

Java API example **for reading comprehension only**—do not execute blindly in production:

```java
import org.springframework.vault.support.Versioned;

// These operations should only be run in a Vault lab.
kv.delete("apps/order-routing", Versioned.Version.from(2));
kv.undelete("apps/order-routing", Versioned.Version.from(2));

// Permanently destroy version data: unrecoverable.
// kv.destroy("apps/order-routing", Versioned.Version.from(2));
```

Do not confuse deleting a version with deleting key metadata. If an old version has been destroyed or pruned, reading that historical version is no longer possible even though historical metadata may still display partial state.

## 10. CAS Conflicts: Error Handling and Semantics-Safe Retries

When two writers both submit `cas=8`, the later writer receives an error. Crucially, **do not turn every Vault error into a CAS conflict**.

| Result | Possible meaning | Handling |
|---|---|---|
| HTTP `400` mentioning `check-and-set` mismatch | Stale data, current version changed | Classify as conflict, reload, merge per business rules, or return 409 |
| HTTP `400` due to invalid schema/fields | Invalid payload | Fix input; **do not** retry as CAS |
| HTTP `403` | Token lacks `create/update/read` | Check ACL, role, namespace; never escalate permissions indiscriminately |
| HTTP `404` on GET | Key missing, wrong mount/path, latest deleted | Inspect metadata and history; never blindly assume CAS 0 |
| HTTP `429`/`5xx` or network timeout | Transient Vault/transport error | Bounded retry; on write timeout, verify whether commit occurred before retrying |
| `put` succeeds with new version | CAS matched at write time | Return new version; do not assume other versions were updated |

In Spring Vault, a CAS mismatch request may be surfaced as an exception from the Vault/HTTP client layer. **Never catch every `RuntimeException` and return HTTP 409**; classify by status code and safe error details exposed by the connector/adapter. Spring Vault versions may differ in exception classes; build an error-translating adapter and integration-test it against your exact dependency version.

### 10.1. Bounded Retry Strategy

For operations that are pure and safely auto-mergeable:

```text
attempt = 1
while attempt <= MAX_RETRIES:
    current = readLatest()
    if current unavailable / deleted: fail safely
    next = applyBusinessIntent(current.data)
    try:
        put(next, cas = current.version)
        return newVersion
    catch CAS_CONFLICT:
        if attempt == MAX_RETRIES: return CONFLICT
        wait(backoff_with_jitter(attempt))
        attempt += 1

// Pseudocode only. Never retry with stale data without re-reading.
```

Retry only if:

- The re-transformation is deterministic and causes no side effects outside Vault.
- Re-reading allows business preconditions to be re-evaluated.
- There is a **bounded attempt limit** (e.g. 2–3 times in the lab), backoff/jitter, and a timeout.
- CAS conflicts are distinguished from permission denied, invalid payload, and ambiguous timeouts.
- Metrics track conflicts/retries, and tight retry loops cannot overload Vault.

**Especially on network timeouts after POST:** the client cannot know whether Vault committed the new version. Never automatically send a CAS-less overwrite; re-read state, compare intended changes and version before deciding to retry. CAS prevents overwrites, but it does not provide end-to-end exactly-once semantics across multiple systems.

### 10.2. Do Not Misuse `@Transactional` as a Solution

Spring's `@Transactional` typically coordinates transactions on a single resource such as a database. It **does not make HTTP KV v2 operations part of a database transaction**. For instance, a DB `UPDATE` that succeeds followed by a failed KV CAS write is not automatically rolled back by Vault, nor vice versa.

For flows spanning Vault plus databases or APIs, use explicit patterns such as outbox, saga, idempotent commands, or reconciliation jobs. CAS guarantees contention safety per individual KV key, while cross-system consistency must be designed separately.

## 11. Vault Permissions by Role

Assume `order-router` at runtime only reads the key, while an approved provisioner holds write rights:

```hcl
# Runtime: read-only access to one KV v2 key.
path "secret/data/apps/order-routing" {
  capabilities = ["read"]
}
```

Policy for the lab writer (needing both key creation and updates to existing keys):

```hcl
path "secret/data/apps/order-routing" {
  capabilities = ["create", "read", "update"]
}
```

If an operator or tool needs to view or modify key metadata, grant it separately as narrowly as needed:

```hcl
path "secret/metadata/apps/order-routing" {
  capabilities = ["read"]
}
```

ACL notes:

- `create`: required when creating a key that has no data yet.
- `update`: required when updating an existing key.
- `read` on `secret/data/...`: reads the secret to retrieve data and the version required for CAS.
- `read` on `secret/metadata/...`: inspects metadata; does not automatically grant read access to data.
- `update` on `secret/metadata/...`, `delete` on delete/destroy/metadata endpoints: grant only to specialized admin tooling; **do not grant to regular writers**.
- Never use wildcard `secret/*` or root tokens just to run the CAS lab.

Never put client tokens, `VAULT_TOKEN`, AppRole SecretIDs, or JWTs in source code, logs, or metrics. Workloads should authenticate via Kubernetes/JWT/AppRole or an approved method, with `SessionManager` maintaining token lifecycle for `VaultTemplate`.

### 11.1. KV v2 Paths Require Exact Suffixes

| Goal | Vault API path | Common capability |
|---|---|---|
| Read KV data | `secret/data/apps/order-routing` | `read` |
| Create KV data | `secret/data/apps/order-routing` | `create` |
| Update KV data | `secret/data/apps/order-routing` | `update` |
| Read metadata/version list | `secret/metadata/apps/order-routing` | `read` |
| Soft-delete specific version | `secret/delete/apps/order-routing` | `update` |
| Undelete version | `secret/undelete/apps/order-routing` | `update` |
| Destroy version | `secret/destroy/apps/order-routing` | `update` |
| Delete entire key metadata | `secret/metadata/apps/order-routing` | `delete` |

These are distinct KV v2 endpoints; the `secret/` mount is only an example. Tailor policies and tests to your actual mount, namespace, and least-privilege workload permissions.

## 12. Unit Testing: Verifying the Adapter Always Sends Expected Version

With JUnit 5 and Mockito, you can verify call behavior **without a running Vault server**:

```java
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class OrderRoutingConfigServiceTest {

    @Test
    void updateUsesPreviouslyReadVersionForCas() {
        VaultOperations vault = mock(VaultOperations.class);
        VaultVersionedKeyValueOperations kv =
                mock(VaultVersionedKeyValueOperations.class);
        when(vault.opsForVersionedKeyValue("secret")).thenReturn(kv);

        Versioned<Map<String, Object>> existing = Versioned.create(
                Map.of("routing_mode", "normal", "max_attempts", 3,
                       "owner", "orders-team"),
                Versioned.Version.from(4));
        when(kv.get("apps/order-routing")).thenReturn(existing);

        Versioned.Metadata metadata = mock(Versioned.Metadata.class);
        when(metadata.getVersion()).thenReturn(Versioned.Version.from(5));
        when(kv.put(eq("apps/order-routing"), any())).thenReturn(metadata);

        OrderRoutingConfigService service =
                new OrderRoutingConfigService(vault);
        int writtenVersion = service.changeRoutingMode("normal", "safe");

        assertEquals(5, writtenVersion);

        ArgumentCaptor<Object> body = ArgumentCaptor.forClass(Object.class);
        verify(kv).put(eq("apps/order-routing"), body.capture());

        assertInstanceOf(Versioned.class, body.getValue());
        Versioned<?> submitted = (Versioned<?>) body.getValue();
        assertEquals(4, submitted.getVersion().getVersion()); // CAS=4

        Map<?, ?> data = (Map<?, ?>) submitted.getData();
        assertEquals("safe", data.get("routing_mode"));
        assertEquals(3, data.get("max_attempts"));  // Preserves other fields.
        assertEquals("orders-team", data.get("owner"));
    }
}
```

This test proves **the adapter submits a `Versioned` payload with version 4**, and the new payload preserves unmodified fields. It **does not prove Vault actually enforces CAS** because the mocked `kv.put(...)` always returns fake metadata. Proving server enforcement requires an integration test against a lab Vault.

### Important Negative Unit Tests

| Scenario | Expected result |
|---|---|
| `kv.get(KEY)` returns `null` | Do not call `put`; report key unreadable |
| `getData()` is `null` | Do not treat as empty document to write CAS 0 |
| `routing_mode` missing or not a `String` | Reject invalid schema |
| `requestedMode` not in allowed enum | Do not call Vault write |
| `expectedMode` does not match current data | Business error, do not call `put` |
| `kv.put` throws CAS error | Do not retry with a plain Map |
| `kv.put` throws `403` | Do not misclassify as conflict or auto-escalate |
| Payload contains dummy secret marker | Logs/exceptions never contain that marker |

When designing production tests, use a separate `CasConflictClassifier` adapter to map Vault exceptions by type instead of letting controllers parse raw Vault error strings. Never embed tokens or raw payloads into exceptions.

## 13. Integration Testing: Two Writers on the Same Version, Only One Succeeds

Use an isolated dev/test Vault, a role scoped strictly to test keys, and synthetic data. The goal is to prove **CAS is enforced by Vault itself**, not just Mockito assertions.

### 13.1. Repeatable Java Test

Principle:

1. Create a new key with CAS 0 (using a randomized key inside a dedicated lab namespace).
2. Both writers fetch the **same snapshot** (e.g., version 1).
3. Both workers concurrently submit `kv.put(PATH, Versioned.create(newData, snapshot.getVersion()))`.
4. Assert exactly **one** succeeds and **one** is rejected due to a stale version.
5. Re-read latest and verify version 2 matches the winning writer's content.
6. After the experiment, clean up test data using tooling with appropriate permissions.

The JUnit example below is an **integration skeleton**; `kv` must be a real instance connected to the lab Vault:

```java
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

import static org.junit.jupiter.api.Assertions.*;

class CasAgainstVaultLabTest {

    private final VaultVersionedKeyValueOperations kv;

    CasAgainstVaultLabTest(VaultVersionedKeyValueOperations kv) {
        this.kv = kv; // Injected from the lab Vault test context.
    }

    @Test
    void twoWritersCannotBothOverwriteSameSnapshot() throws Exception {
        String key = "lab/order-routing-" + java.util.UUID.randomUUID();
        kv.put(key, Versioned.create(
                Map.of("routing_mode", "normal"),
                Versioned.Version.from(0)));

        Versioned<Map<String, Object>> snapshot = kv.get(key);
        assertNotNull(snapshot);

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Callable<Boolean> writerA = () -> {
                start.await();
                kv.put(key, Versioned.create(
                        Map.of("routing_mode", "safe"),
                        snapshot.getVersion()));
                return true;
            };
            Callable<Boolean> writerB = () -> {
                start.await();
                kv.put(key, Versioned.create(
                        Map.of("routing_mode", "disabled"),
                        snapshot.getVersion()));
                return true;
            };

            Future<Boolean> a = executor.submit(writerA);
            Future<Boolean> b = executor.submit(writerB);
            start.countDown();

            int succeeded = 0;
            int failed = 0;
            for (Future<Boolean> future : java.util.List.of(a, b)) {
                try {
                    if (future.get()) succeeded++;
                } catch (java.util.concurrent.ExecutionException ex) {
                    failed++;
                    // In real tests: assert the cause is a CAS mismatch,
                    // not permission, network, or timeout.
                }
            }
            assertEquals(1, succeeded);
            assertEquals(1, failed);

            Versioned<Map<String, Object>> latest = kv.get(key);
            assertNotNull(latest);
            assertEquals(snapshot.getVersion().getVersion() + 1,
                    latest.getVersion().getVersion());
        } finally {
            executor.shutdownNow();
            // Clean up metadata using a separate test-admin identity.
            // Never delete keys belonging to other users or production.
        }
    }
}
```

Test setup note: `CasAgainstVaultLabTest` above **does not** bootstrap Vault or register beans itself; the real suite needs JUnit/Spring Test configuration to inject `kv`. For isolation, place the test in a dedicated Vault test container context with minimal auth/role. Keys should have random prefixes/names to avoid colliding with other workloads.

Asserting `failed=1` is **insufficient if the failure could be a network error**: real tests must verify the exception indicates a *CAS mismatch* and safely check Vault audit logs when needed. Never treat a `403` caused by missing policy as proof that CAS works.

### 13.2. Testing High-Contention Scenarios

You can scale from two writers to N writers all reading the initial version. Under single-attempt CAS, **only one** request is accepted by Vault per expected version. With valid retries, writers will re-read latest and create sequential versions, though there is **no fairness guarantee** or winner ordering.

Measure:

- Ratio of `CAS_CONFLICT` to total updates.
- Retry counts and backoff wait times.
- `kv.get` and `kv.put` latencies, p95/p99 by operation.
- Counts of `403`, `404`, `429`, and timeouts — **do not** lump these into CAS conflicts.
- Rate of requests completing with accurate business intent.

Never put secret values, tokens, lease IDs, tenant/customer names, or document contents into metric labels. Categorize with enums like `operation=kv_cas_update`, `outcome=success/conflict/permission/error`.

## 14. When to Use `PATCH` Instead of `PUT`?

KV v2 provides HTTP `PATCH /data/<path>` using JSON Merge Patch in supported Vault versions. It updates selected fields rather than replacing the entire document. However:

- PATCH **does not replace CAS** for concurrency protection. If multiple writers edit the **same field**, you still need a conflict policy.
- With `cas_required=true`, PATCH must still include `options.cas` matching the **current version**, and the key must already exist.
- PATCH follows JSON Merge Patch semantics (for example, `null` may delete a key), which differs from Java `Map.put(...)`.
- Spring Vault's `VaultVersionedKeyValueOperations.put(...)` uses **Spring API PUT semantics** to write the full document via Vault's write endpoint, **not** an implicit JSON Merge Patch.

Raw HTTP example for illustration only:

```http
PATCH /v1/secret/data/apps/order-routing
X-Vault-Token: <authorized-lab-token>
Content-Type: application/merge-patch+json

{
  "options": {"cas": 9},
  "data": {"max_attempts": 5}
}
```

For Spring Vault applications, prefer the existing versioned API managing the whole snapshot unless the project explicitly builds a tested PATCH adapter with a defined contract. Never mix single-field PATCH updates with a non-CAS PUT writer and expect consistency.

## 15. Data Safety, Tokens, and Version Lifecycle

### 15.1. Secret Values Remain Sensitive Regardless of Versioning

Version numbers like `3`, `8`, or `9` are not login tokens directly, though KV paths can reveal system or tenant names. Never log raw `Versioned<Map<String,Object>>` or `kv.get(...).getData()`; you may log the operation, new version, Vault request correlation ID, and error category if policy permits.

### 15.2. A KV Version Is Not a Vault Lease

KV v2 tracks versions, but **does not issue dynamic leases for individual KV secrets** like the Database secrets engine does. Never interpret `version=10` as "10 seconds TTL remaining" or treat `lease_duration=0` as missing info on a static KV secret.

Authentication token lifecycle is separate: the client needs a valid, authorized token to call `kv.get/put`; `LifecycleAwareSessionManager` can renew or re-authenticate when configured properly. A CAS conflict caused by a stale version should never be "resolved" by requesting a root token or changing auth roles.

### 15.3. Version Retention and Rollback Capability

`max_versions` caps how much KV history is retained. Once older versions are pruned or destroyed, there is no longer enough data to recover an exact past snapshot. If data has long-term audit or rollback requirements, use approved backups, retention controls, and access governance; KV v2 versioning alone does not satisfy every backup objective.

### 15.4. Policies Must Guard Every Writer

If only Application A uses CAS while Application B or an ops script is still allowed to write **without CAS**, B can still overwrite and lose changes. Therefore, setting `cas_required=true` on the key or mount is a valuable **server-side guardrail**, and operational scripts must pass CAS too. Do not rely solely on every developer remembering to call the right Java overload.

## 16. Failure Matrix and Operational Decisions

| Scenario | Correct goal | What never to do |
|---|---|---|
| A/B edit two independent fields | Losing writer reloads, merges per rules, writes with latest CAS | Switch to plain Map `put` |
| A/B set different `routing_mode` values | Report conflict for owner decision | Unconditionally auto-pick last writer |
| Key does not exist | Create with CAS 0 (`create` capability) | Write without CAS when engine requires it |
| Key is soft-deleted | Inspect metadata and follow approved recovery procedure | Pretend key never existed and run CAS 0 |
| Write gets `403` | Inspect auth/policy on exact path | Switch to root token to "get past the error" |
| Write times out after POST | Safely read back, compare state/intent | Blindly retry without CAS |
| Historical version destroyed | Report data unrecoverable from KV | Claim it can be undeleted |
| Need atomic update across two KV keys | Store together in one document or use external coordination | Run two CAS calls and claim an ACID transaction |
| Multiple processes retrying | Backoff, cap attempts, recompute intent | Spin in a tight loop without sleeping |
| Audit metrics | Label operation/outcome/version if allowed | Log secrets, tokens, or raw responses |

## 17. Lab Completion Checklist

- [ ] Lab Vault has a **KV v2** mount, proper namespace, and auth method.
- [ ] Test key has `cas_required=true`; production mounts are untouched.
- [ ] Created version 1 with CAS 0, re-attempted CAS 0, and verified rejection.
- [ ] Two writers read the same version; only one stale-CAS request succeeds.
- [ ] Losing writer re-reads the new version, validates intent, then merges.
- [ ] After merging, the latest payload preserves valid changes from both writers.
- [ ] Java uses `opsForVersionedKeyValue("secret")` with relative paths.
- [ ] `put` passes `Versioned.create(updated, current.getVersion())`.
- [ ] Does not confuse KV versions with token TTL/leases or Transit key versions.
- [ ] Distinguishes CAS mismatch, `403`, `404`, validation errors, and network timeouts.
- [ ] Never commits real tokens/secrets into code, CLI history, fixtures, or logs.
- [ ] Mockito test verifies version sent to `put`; integration test verifies Vault enforces CAS.
- [ ] Retry limits and backoff are present; external side effects are never retried blindly.
- [ ] Strategy exists for handling deleted/destroyed versions and retention.
- [ ] `metadata/delete/destroy` permissions are restricted to dedicated admin roles.

## 18. Self-Check Questions

1. Given KV v2 already has version history, why is CAS still needed to prevent lost updates?
2. In `POST /v1/secret/data/apps/order-routing`, does `options.cas=8` represent the old version read or the desired new version?
3. If two writers both read version 4 and send `cas=4`, how many writes will Vault accept?
4. Why should you avoid `kv.put(path, plainMap)` when concurrency protection is required?
5. In what scenario is `Versioned.create(data, Versioned.Version.from(0))` used?
6. A key has historical metadata, but its latest version is soft-deleted: can it be treated as never existing for CAS 0?
7. If you only want to change one field via `put`, why must you copy the remaining fields from the snapshot?
8. Why must you never blindly increment CAS from 8 to 9 after a failure without re-reading version 9?
9. Vault returns HTTP `400`: what other failures besides CAS mismatch fall under this status?
10. If a business API returns HTTP `409 Conflict`, does that mean the Vault backend itself always returns `409`?
11. How does `undelete` differ from reading an old version and writing it back as a new version?
12. Does Spring's `@Transactional` make KV + database writes a single atomic transaction?
13. Why is enabling `cas_required` on the server often more important than just writing CAS code in one application?
14. If a write times out after being sent, how do you assess whether it committed before retrying?
15. Can Mockito alone prove that Vault actually prevents two writers from overwriting the same stale version?

**Key takeaway:** KV v2 **versioning** records history, while **CAS** protects the current value from being overwritten by a writer with stale data. The right workflow is always **read current version → compute new document → write with expected version → handle conflicts intentionally**, and all writers must respect CAS policy enforced directly at Vault.

## Official Documentation

- [Spring Vault — VaultVersionedKeyValueOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
- [Spring Vault — Versioned<T> Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.html)
- [Spring Vault — Versioned.Version Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.Version.html)
- [Spring Vault — VaultKeyValueMetadataOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueMetadataOperations.html)
- [Spring Vault — Versioned Key/Value secrets engine](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — Hands on with Spring Vault 2.1: KV versioning and CAS](https://spring.io/blog/2018/09/24/hands-on-with-spring-vault-2-1/)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Versioned KV Secrets Management](https://developer.hashicorp.com/vault/tutorials/secrets-management/versioned-kv)
- [HashiCorp Vault — kv put CLI, -cas parameter](https://developer.hashicorp.com/vault/docs/commands/kv/put)
- [HashiCorp Vault — kv metadata CLI, cas-required](https://developer.hashicorp.com/vault/docs/commands/kv/metadata)
- [HashiCorp Vault — KV v2 lifecycle and destroying data](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2/cookbook/destroy-data)
