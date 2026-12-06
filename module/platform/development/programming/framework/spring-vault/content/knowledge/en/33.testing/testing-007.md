# Testing Soft Delete, Undelete, and Destroy in a Test Environment

> **Spring Vault — Testing.** HashiCorp Vault's KV secrets engine version 2 stores multiple versions of a secret and clearly distinguishes **soft delete** (marking a version as deleted), **undelete** (restoring a soft-deleted version), and **destroy** (permanently destroying a version's data). For Java applications accessing Vault via `VaultTemplate`, this distinction directly affects reading secrets, rotation operations, authorization policies, error handling, and integration testing. This lesson builds verifiable checks backed by real metadata and APIs, executed strictly in an **isolated test Vault**.

## 1. Objectives and Safety Principles

After completing this lesson, you will be able to:

1. Explain the differences between `DELETE /data/:path`, `POST /delete/:path`, `POST /undelete/:path`, `PUT /destroy/:path`, and `DELETE /metadata/:path`.
2. Create at least two *dummy* data versions in KV v2, record the **actual version numbers returned by Vault**, and verify state before/after each operation.
3. Prove a soft-deleted version has `deletion_time`, `destroyed=false`, and is recoverable; a destroyed version has `destroyed=true` and **cannot be undeleted to retrieve its payload**.
4. Use `VaultOperations.opsForVersionedKeyValue(mount)`, `Versioned.Version.from(n)`, and Spring Vault's metadata API in Java/JUnit tests.
5. Separate "data unreadable" from "key never existed", `403` errors, wrong mount, wrong KV version, or destroyed versions.
6. Design least-privilege ACLs and gating conditions for tests performing **destructive operations**.
7. Verify cleanup touches only owned test keys, then report clear results to CI.

**Mandatory boundary:** this lesson provides example commands and test code; **never run delete, destroy, or metadata delete commands against a Vault holding real secrets**. Examples assume mount `kv-it/` belongs to a dedicated dev/test Vault (or a disposable test namespace), the test token has a restricted policy, keys are prefixed with `it/lifecycle/`, and test values are non-sensitive.

## 2. KV v1 and KV v2: Why Do Their Lifecycles Differ?

KV v1 stores a single current value per key; overwriting or deleting retains no KV v2-style history. KV v2 stores versioned entries with metadata, supporting CAS, soft delete, undelete, and destroy per version.

| Capability | KV v1 | KV v2 |
|---|---|---|
| Store multiple versions per key | No | Yes, up to configured `max_versions` |
| Read specific version | No | `GET /<mount>/data/<key>?version=N` |
| Delete value | Deletes key/value via KV v1 API | Soft-deletes latest or selected versions |
| Restore soft-deleted version | No | `undelete` if data has not been destroyed |
| Destroy one version's payload | No concept of versioned destroy | `destroy` data of selected versions |
| Delete both metadata and history | Deletes key | KV v2 metadata delete (distinct from per-version destroy) |
| Read deleted/destroyed state | No version history | `GET /<mount>/metadata/<key>` |

Lifecycle diagram **of one KV v2 version**:

```mermaid
stateDiagram-v2
    [*] --> Active: put creates version N
    Active --> SoftDeleted: delete version N
    SoftDeleted --> Active: undelete version N
    Active --> Destroyed: destroy version N
    SoftDeleted --> Destroyed: destroy version N
    Destroyed --> [*]: payload unrecoverable
```

In practice, after destroy, **the version's metadata may still exist with `destroyed=true`**. The final transition in the diagram means **the payload cannot be recovered**, not that Vault automatically erases all metadata of the key.

### 2.1. Do not confuse secret versions, token TTLs, and leases

Three lifecycles are commonly mixed up:

- **KV v2 version:** sequence of revisions at a path; `delete`/`undelete`/`destroy` act on versions.
- **Vault authentication token:** authenticates a workload, with its own TTL, `renew`, and `revoke` policies; cannot be "undeleted" like KV.
- **Dynamic secret lease:** TTL/renew/revoke of an engine-issued credential, such as the database secrets engine. It does not behave like KV v2 version history.

In Spring Vault, `LifecycleAwareSessionManager` manages auth token lifecycles; `SecretLeaseContainer` manages certain dynamic/static secrets under its own contract; **neither will `undelete` a KV v2 version just because the application needs to re-read a secret**.

## 3. Exact Definitions of KV v2 Operations

Assume mount `kv-it/` and relative key `it/lifecycle/example-id`. The table below uses routes **without the `/v1/` prefix** for brevity.

| Intent | Vault HTTP API | Actual Effect | Recoverable? |
|---|---|---|---|
| Read latest or version N | `GET kv-it/data/it/lifecycle/example-id?version=N` | Reads payload if version is available | Does not alter state |
| Read metadata/version history | `GET kv-it/metadata/it/lifecycle/example-id` | Returns status of each version | Does not alter state |
| Soft-delete latest | `DELETE kv-it/data/it/lifecycle/example-id` | Marks current version as deleted | Can undelete if not destroyed |
| Soft-delete version N | `POST kv-it/delete/it/lifecycle/example-id` with `{"versions":[N]}` | Marks **only selected versions** | Can undelete |
| Restore version N | `POST kv-it/undelete/it/lifecycle/example-id` with `{"versions":[N]}` | Clears soft-delete state of N | Only if not destroyed |
| Destroy payload of version N | `PUT kv-it/destroy/it/lifecycle/example-id` with `{"versions":[N]}` | **Permanently erases data** of N | **No** |
| Delete key metadata and all versions | `DELETE kv-it/metadata/it/lifecycle/example-id` | **Erases full history/key metadata** | **No** |

**Critical distinction:** `vault kv delete` and `vault kv destroy` both make data unreadable, yet only `destroy` removes the payload permanently. `kv metadata delete` goes even further: it deletes the entire history/metadata, so use it strictly for cleaning up fixtures you completely own.

In KV v2, `delete_version_after` can automatically soft-delete over time and `max_versions` limits retained versions. For predictable test results, **do not use keys with unknown history**, do not let retention rules auto-delete versions mid-test, and never assume version numbers always start at 1 if prior data exists.

## 4. Preparing an Isolated Lab and Execution Conditions

### 4.1. Preconditions to verify before writing tests

| Precondition Check | Required Outcome |
|---|---|
| Vault address | Points to a dev/test cluster or container authorized for data deletion |
| Namespace | Test namespace matching Spring Vault configuration |
| Mount path | Dedicated KV v2 named `kv-it/`; confirmed `options.version=2` |
| Owner | Key under `it/lifecycle/` tagged with a dedicated UUID/test run |
| Test credentials | Token scoped solely to test mount/keyspace; never use root token to run JUnit |
| Content | Dummy strings such as `dummy-v1`, `dummy-v2`; never use real secrets |
| Cleanup | Deletes only newly created keys; if cleanup fails, report the test key name to operators |
| CI gate | Destructive tests disabled by default; must require explicit opt-in |

A compliant test environment can be a pipeline-provisioned Vault dev server or an ephemeral instance orchestrated by Testcontainers/automation. Running in a Docker container does not inherently guarantee safety: verify it does not mount volumes, namespaces, or tokens pointing to production Vault.

### 4.2. Creating a test mount

The administrative commands below run **once in test Vault**, using a provisioner identity authorized to manage mounts:

```bash
# Your VAULT_ADDR and auth already point to test Vault.
vault status
vault secrets enable -path=kv-it -version=2 kv
vault secrets list -detailed
```

If `kv-it/` already exists, **do not re-enable or reset it**. Verify it is KV **version 2** and belongs to the right lab. A mount named `kv-it` in production is still **unsafe** for deleting data just because its name ends in "-it".

Never run tests with an operator token having cluster-wide permissions. The operator provisions mounts/policies; JUnit uses a narrow test identity scoped to the exact keyspace.

### 4.3. Creating a fresh key per test run

Manual bash example against test Vault:

```bash
# Pick a unique ID for this run; never reuse someone else's key.
TEST_KEY="it/lifecycle/demo-$(date +%s)-$RANDOM"
printf 'Test key (metadata only): %s\n' "$TEST_KEY"

# Two dummy values to distinguish versions.
vault kv put -mount=kv-it "$TEST_KEY" marker=dummy-v1
vault kv put -mount=kv-it "$TEST_KEY" marker=dummy-v2

vault kv metadata get -mount=kv-it "$TEST_KEY"
```

**Read metadata to obtain exact version numbers** from Vault. On a brand-new key, two puts normally produce versions 1 and 2, but tests should **capture the returned versions** instead of hardcoding `1` and `2`. The steps below denote `V1` and `V2` as the two verified numbers; when running via CLI, substitute the actual numbers:

```bash
# Example ONLY when metadata confirms the two actual versions are 1 and 2.
V1=1
V2=2

vault kv get -mount=kv-it -version="$V1" "$TEST_KEY"
vault kv get -mount=kv-it -version="$V2" "$TEST_KEY"
```

**Expected result:** V1 has `marker=dummy-v1`, V2 has `marker=dummy-v2`; metadata shows `current_version=V2`, with both having `destroyed=false` and empty `deletion_time`. Only then proceed to soft-delete operations.

## 5. Test D01 — Soft-Deleting the Latest Version

Operating with V2 as latest while V1 remains intact:

```bash
# Use only the TEST_KEY you created in test Vault.
vault kv delete -mount=kv-it "$TEST_KEY"

# Read metadata safely without needing to print payload.
vault kv metadata get -mount=kv-it "$TEST_KEY"
```

Comparison:

| Observation | Before delete | After deleting latest |
|---|---|---|
| `current_version` | V2 | V2 (version counter does not roll back) |
| V2 `deletion_time` | Empty | Populated with deletion timestamp |
| V2 `destroyed` | `false` | `false` |
| Reading V2 | Succeeds | Does not return normal payload |
| Reading V1 by explicit version | Succeeds | Still succeeds |
| Ability to undelete V2 | Not needed yet | **Yes**, if not destroyed |

Vault **does not automatically promote V1 as the "active latest"** just because V2 was soft-deleted. When an application calls `get(path)` without a version and can no longer read data, that is the expected behavior when latest is soft-deleted. Automatically falling back to an older version could accidentally reuse a revoked credential.

Try two read commands as the test identity:

```bash
# Latest is soft-deleted: command may fail / return no data.
vault kv get -mount=kv-it "$TEST_KEY"

# V1 remains explicitly readable when requesting this version.
vault kv get -mount=kv-it -version="$V1" "$TEST_KEY"
```

**Do not interpret HTTP 404 on the latest read as "key never existed".** Metadata still retains the version and `deleted` state; a token granted `read data` without `read metadata` cannot inspect that state.

### 5.1. Soft-deleting a specific version

To delete only V1 without affecting live V2, use:

```bash
vault kv delete -mount=kv-it -versions="$V1" "$TEST_KEY"
```

The corresponding API is `POST /v1/kv-it/delete/<key>` with `{"versions":[V1]}`. This differs from `DELETE /v1/kv-it/data/<key>` (deleting latest). Tests should confirm V2 remains readable if V2 was not deleted.

When running sequential checks on the same key, explicitly track which version was deleted/undeleted to avoid state confusion. In CI, it is usually better to use **one dedicated key per test case**.

## 6. Test D02 — Undelete and Verifying Payload Integrity

Given V2 is soft-deleted with `destroyed=false`:

```bash
vault kv undelete -mount=kv-it -versions="$V2" "$TEST_KEY"
vault kv metadata get -mount=kv-it "$TEST_KEY"
vault kv get -mount=kv-it -version="$V2" "$TEST_KEY"
```

Expectations across three independent axes:

1. **Metadata:** V2 has empty `deletion_time` and `destroyed=false`.
2. **Data:** reading V2 returns exact `marker=dummy-v2`, not V1 and no auto-generated value.
3. **Version:** `current_version` remains V2; undelete **does not create a V3**. If the version number increases, check whether another process wrote to the same key.

Restoring a soft-deleted version differs from **business rollback**. When rolling back a secret, many organizations read the approved old version's content and create **a new version** via put with CAS to preserve change history. Undelete does not verify that an old credential is still safe or accepted by downstream systems.

### 6.1. Verifying usability after undelete

A thorough test checks both explicit version reads **and** the expected application flow:

- `vault kv get -version=V2` or `kv.get(key, Versioned.Version.from(V2))` returns the right payload.
- Consumers calling `kv.get(key)` receive latest as expected when V2 is indeed latest.
- If an API key was revoked on a partner side or an external database credential is no longer valid, **KV undelete does not reactivate that credential**.
- If the application caches secrets, verify cache refresh/invalidation so the Java client actually receives the restored secret.

Do not declare the system fully recovered solely because `undelete` returned an HTTP success status.

## 7. Test D03 — Destroying a Version and Proving Irrecoverability

This is an **irreversible destructive** step: execute strictly on **dummy data under a test key created by the test itself**. To keep tests readable, create a separate key, put one or two dummy versions, record the version number, and destroy that exact version:

```bash
# Use a dedicated key for the destroy test case.
DESTROY_KEY="it/lifecycle/destroy-demo-$(date +%s)-$RANDOM"
vault kv put -mount=kv-it "$DESTROY_KEY" marker=dummy-destroy-only

# Read metadata and record the actual version, e.g. DVER=1
vault kv metadata get -mount=kv-it "$DESTROY_KEY"
DVER=1

# ONLY run when DVER matches metadata of the newly created test key.
vault kv destroy -mount=kv-it -versions="$DVER" "$DESTROY_KEY"
vault kv metadata get -mount=kv-it "$DESTROY_KEY"
```

Metadata for version `DVER` must show:

```json
{
  "created_time": "2026-11-25T10:00:00Z",
  "deletion_time": "",
  "destroyed": true
}
```

The JSON above is a **partial version metadata example**. Exact timestamps and fields depend on the server. `destroyed=true` is far stronger direct proof than merely observing `kv get` failing, because both soft delete and destroy prevent reading the payload.

**Key behaviors:**

- `destroy` erases the **payload of the selected versions**, usually keeping key/version metadata.
- `undelete` **cannot recover a destroyed payload**; calling it may fail or restore nothing depending on API/server handling.
- Does not automatically delete V1/V3 if only `DVER=V2` was selected; other versions must be evaluated independently.
- Never call destroy on real data "just to be sure": this test must have its own fixtures and narrow permissions.

A proper test combines two assertions: **metadata for `DVER` has `isDestroyed=true`** and **the `DVER` payload cannot be read back**. With Spring Vault, reading a destroyed version may yield `null` or throw an exception on HTTP 404 depending on library/client versions; do not write a test that only catches a generic exception and accidentally marks a 403 error as passing.

### 7.1. Destroy differs from deleting all metadata

The two actions affect **different** scopes:

```text
vault kv destroy -mount=kv-it -versions=N <key>
  -> Destroys payload of version N.
  -> Key metadata and other versions may remain.

vault kv metadata delete -mount=kv-it <key>
  -> Deletes all metadata and all data/versions of the key.
  -> Cannot be undeleted via the KV v2 API.
```

`metadata delete` should appear only in **isolated fixture cleanup with verified ownership**, not as routine setup for soft-delete tests. If you want to test that endpoint itself, write a dedicated test with a disposable key and explicit guards.

## 8. Comparing CLI Commands, APIs, and Java Typed Operations

An API diagram highlights that these operations are not interchangeable:

```mermaid
flowchart LR
    A["Vault KV v2: kv-it/"] --> B["data/<key>"]
    A --> C["delete/<key>"]
    A --> D["undelete/<key>"]
    A --> E["destroy/<key>"]
    A --> F["metadata/<key>"]
    B --> G["GET/POST data; DELETE latest"]
    C --> H["POST soft delete versions"]
    D --> I["POST restore versions"]
    E --> J["PUT permanently destroy version data"]
    F --> K["GET metadata; DELETE full key history"]
```

| Use Case | CLI | Raw HTTP (after `/v1/`) | Spring Vault 2.1+ |
|---|---|---|---|
| Create version | `vault kv put -mount=kv-it ...` | `POST kv-it/data/<key>` | `kv.put(relativePath, body)` |
| Read version | `vault kv get -mount=kv-it -version=N ...` | `GET kv-it/data/<key>?version=N` | `kv.get(relativePath, Version.from(N))` |
| Soft-delete latest | `vault kv delete -mount=kv-it ...` | `DELETE kv-it/data/<key>` | Basic API `VaultKeyValueOperations.delete(path)` |
| Soft-delete version N | `vault kv delete -mount=kv-it -versions=N ...` | `POST kv-it/delete/<key>` | `kv.delete(path, Version.from(N))` |
| Undelete N | `vault kv undelete -mount=kv-it -versions=N ...` | `POST kv-it/undelete/<key>` | `kv.undelete(path, Version.from(N))` |
| Destroy N | `vault kv destroy -mount=kv-it -versions=N ...` | `PUT kv-it/destroy/<key>` | `kv.destroy(path, Version.from(N))` |
| Metadata | `vault kv metadata get -mount=kv-it ...` | `GET kv-it/metadata/<key>` | `kv.opsForKeyValueMetadata().get(path)` |
| Delete entire key & history | `vault kv metadata delete -mount=kv-it ...` | `DELETE kv-it/metadata/<key>` | `kv.opsForKeyValueMetadata().delete(path)` |

In the Java column, `kv` is `VaultVersionedKeyValueOperations` from `vaultOperations.opsForVersionedKeyValue("kv-it")`. Every `relativePath` parameter **excludes** the mount prefix, `data/`, `delete/`, or `metadata/`. Spring Vault selects the underlying route based on the method called.

### 8.1. Two ways to read even for the same version

A common pitfall: the standard typed API `opsForKeyValue("kv-it", KV_2).get(path)` reads the **current version** and returns `VaultResponse` (map), whereas `opsForVersionedKeyValue("kv-it").get(path, Version.from(N))` returns `Versioned<T>` containing data for a specific version. Do not mix response types or double-unwrap `data.data`.

To test delete/undelete/destroy, use the versioned API because it exposes explicit version control and `Versioned.Metadata`.

## 9. Java Spring Vault: Managing Versions with VaultTemplate

The code below assumes a `VaultOperations` bean (usually `VaultTemplate`) configured against a **test** Vault with a test workload identity.

```java
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import org.springframework.vault.support.VaultMetadataResponse;

public final class KvLifecycleClient {

    private final VaultVersionedKeyValueOperations kv;

    public KvLifecycleClient(VaultOperations vaultOperations) {
        // KV v2 mount dedicated strictly to integration tests.
        this.kv = vaultOperations.opsForVersionedKeyValue("kv-it");
    }

    public int createVersion(String relativePath, String marker) {
        Versioned.Metadata metadata = kv.put(
                relativePath, Map.of("marker", marker));
        return metadata.getVersion().getVersion();
    }

    public void softDelete(String relativePath, int version) {
        kv.delete(relativePath, Versioned.Version.from(version));
    }

    public void restore(String relativePath, int version) {
        kv.undelete(relativePath, Versioned.Version.from(version));
    }

    public void destroy(String relativePath, int version) {
        kv.destroy(relativePath, Versioned.Version.from(version));
    }

    public VaultMetadataResponse metadata(String relativePath) {
        return kv.opsForKeyValueMetadata().get(relativePath);
    }

    public Versioned<Map<String, Object>> read(
            String relativePath, int version) {
        return kv.get(relativePath, Versioned.Version.from(version));
    }
}
```

**Important library version notes:** `VaultVersionedKeyValueOperations` and `Versioned.Version` were introduced in Spring Vault 2.1; metadata operations were introduced in Spring Vault 2.3. Verify dependencies/Javadoc for your project's actual version. `read(path, version)` may return `null` when no data is present; reading deleted/destroyed versions may throw HTTP exceptions. Tests must never default to treating 403 as "destroyed".

This is an illustrative client for **testing**; never expose `destroy` as a public application endpoint. If building a real administrative service, enforce explicit ownership checks, authorization, and auditing.

## 10. JUnit 5 — Repeatable Soft-Delete and Undelete Tests

This test requires a Spring Boot test context with `VaultOperations` connected to a **Vault lab**, and requires opt-in `-Dvault.it.destructive=true`. Each run creates a **unique UUID** under `kv-it/it/lifecycle/`; if test config points to the wrong cluster, the test must be blocked at environment preparation.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import org.springframework.vault.support.VaultMetadataResponse;

@SpringBootTest
class KvV2LifecycleIT {

    @Autowired VaultOperations vault;

    @Test
    void softDeleteThenUndeletePreservesExactVersion() {
        // Run only when the pipeline has verified the test cluster/mount.
        Assumptions.assumeTrue(
                Boolean.getBoolean("vault.it.destructive"),
                "Destructive KV v2 integration tests are opt-in");

        VaultVersionedKeyValueOperations kv =
                vault.opsForVersionedKeyValue("kv-it");
        String path = "it/lifecycle/" + UUID.randomUUID();

        try {
            Versioned.Metadata first =
                    kv.put(path, Map.of("marker", "dummy-v1"));
            Versioned.Metadata second =
                    kv.put(path, Map.of("marker", "dummy-v2"));

            int v1 = first.getVersion().getVersion();
            int v2 = second.getVersion().getVersion();
            assertTrue(v2 > v1);

            Versioned<Map<String, Object>> before =
                    kv.get(path, Versioned.Version.from(v2));
            assertNotNull(before);
            assertEquals("dummy-v2", before.getData().get("marker"));

            kv.delete(path, Versioned.Version.from(v2));
            Versioned.Metadata deleted = versionMetadata(kv, path, v2);
            assertTrue(deleted.isDeleted());
            assertFalse(deleted.isDestroyed());

            // V1 stays live; soft-deleting V2 does not delete V1.
            Versioned<Map<String, Object>> older =
                    kv.get(path, Versioned.Version.from(v1));
            assertNotNull(older);
            assertEquals("dummy-v1", older.getData().get("marker"));

            kv.undelete(path, Versioned.Version.from(v2));
            Versioned.Metadata restored = versionMetadata(kv, path, v2);
            assertFalse(restored.isDeleted());
            assertFalse(restored.isDestroyed());

            Versioned<Map<String, Object>> after =
                    kv.get(path, Versioned.Version.from(v2));
            assertNotNull(after);
            assertEquals("dummy-v2", after.getData().get("marker"));
        } finally {
            // ONLY the UUID key created by this test in the test mount.
            // Cleanup failures must be reported by CI, never reset the mount.
            kv.opsForKeyValueMetadata().delete(path);
        }
    }

    private static Versioned.Metadata versionMetadata(
            VaultVersionedKeyValueOperations kv,
            String path,
            int number) {

        VaultMetadataResponse response = Objects.requireNonNull(
                kv.opsForKeyValueMetadata().get(path),
                "Expected key metadata to exist");

        return response.getVersions().stream()
                .filter(m -> m.getVersion().getVersion() == number)
                .findFirst()
                .orElseThrow();
    }
}
```

Three key aspects of this test:

- Does not assume versions `1` and `2` by name; it uses the version numbers returned by `put`.
- Does not merely assert `get` fails: metadata `isDeleted` and `isDestroyed` establish the actual state.
- Cleanup uses `metadata.delete(path)` **strictly on the fixture's UUID path**; since this irreversibly erases full history, keep it inside the test mount and verify ownership.

**Limitations of opt-in:** a JVM flag is only **one layer of defense** and does not replace pipeline checks verifying the Vault address, namespace, v2 mount, and token scope before running. If any condition is unverified, do not enable the flag.

## 11. JUnit 5 — Testing Irreversible Destroy

To test destroy, use a fresh key. You can place this second test in the class above and reuse the `versionMetadata` helper:

```java
@Test
void destroyMarksVersionIrrecoverable() {
    Assumptions.assumeTrue(
            Boolean.getBoolean("vault.it.destructive"),
            "Destructive KV v2 integration tests are opt-in");

    VaultVersionedKeyValueOperations kv =
            vault.opsForVersionedKeyValue("kv-it");
    String path = "it/lifecycle/" + UUID.randomUUID();

    try {
        Versioned.Metadata written =
                kv.put(path, Map.of("marker", "dummy-to-destroy"));
        int version = written.getVersion().getVersion();

        kv.destroy(path, Versioned.Version.from(version));

        Versioned.Metadata destroyed =
                versionMetadata(kv, path, version);

        assertTrue(destroyed.isDestroyed(),
                "Vault metadata must mark the version destroyed");

        // Reading a destroyed version must not return a payload.
        // Depending on Vault/Spring Vault version, read may return null
        // or throw on HTTP 404. Metadata is the primary proof;
        // dedicated read-error tests must distinguish 404 from 403.

    } finally {
        kv.opsForKeyValueMetadata().delete(path);
    }
}
```

To complete a full integration suite: call `undelete(path, version)` after destroy, handle the HTTP/server status appropriately (it may be rejected or restore nothing), then re-read metadata to confirm `isDestroyed() == true` and data remains unretrievable. **Never treat an opaque 403, timeout, or network error as proof that destroy succeeded.**

A well-written test avoids coupling to how the client maps HTTP 404: check `metadata.isDestroyed()` before/after, plus a dedicated HTTP test asserting no payload is returned while distinguishing auth/network errors.

## 12. ACL Permissions: Separating Read, Soft Delete, Undelete, and Destroy

KV v2 policies must match the technical routes. Example test role executing the full lesson:

```hcl
path "kv-it/data/it/lifecycle/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "kv-it/delete/it/lifecycle/*" {
  capabilities = ["update"]
}

path "kv-it/undelete/it/lifecycle/*" {
  capabilities = ["update"]
}

path "kv-it/destroy/it/lifecycle/*" {
  capabilities = ["update"]
}

path "kv-it/metadata/it/lifecycle/*" {
  capabilities = ["read", "delete"]
}
```

**This policy is strictly for destructive tests**, never for production workloads. Maintain at least two identities:

| Identity | Scope | Used to Test |
|---|---|---|
| `app-reader-it` | `read` on `data/it/lifecycle/*` (and metadata if contract requires) | Proves the application only reads, cannot delete/undelete/destroy |
| `kv-lifecycle-admin-it` | `create/update/read/delete` data, `update` delete/undelete/destroy, `read/delete` metadata | Creates and manages fixtures within the test namespace |

Negative permission testing is crucial: a read-only token must fail when calling `kv.destroy(...)` or `metadata.delete(...)`. With a token lacking `read metadata`, an application can read data without viewing history. **Do not grant admin privileges to the application just because tests need to inspect metadata**; the test suite can use a separate verification identity to assert post-operation state.

ACLs must be evaluated alongside namespaces, `deny` policies, and auth systems. Receiving `403` does not prove a secret was destroyed.

## 13. Pitfalls and Interpreting Results Correctly

### 13.1. Latest deleted while older versions remain

When V2 is soft-deleted and V1 stays active, default `GET /data/<key>` may return no data even though `GET /data/<key>?version=1` succeeds. Never automatically fall back to an older version in business code reading required secrets: V2 may have been deleted due to key compromise or rotation revoking old credentials.

### 13.2. Metadata persists after destroy

This is normal behavior: metadata can keep `destroyed=true` for audit/history while the payload is gone. If a test's goal is **erasing all metadata and history**, use the distinct endpoint `DELETE /metadata/<key>`, strictly in an authorized lab on a fully owned test key.

### 13.3. Writing a new version after delete is not undelete

`kv.put(path, body)` creates a new version per KV v2 semantics; it **does not restore the same version** that was soft-deleted. Undelete tests must prove the version number stays unchanged and the payload matches before/after. Seeing a new V3 after `put` is a distinct write behavior, not restoring V2.

### 13.4. Automatic retention makes tests unpredictable

`max_versions` caps retained versions; `delete_version_after` can soft-delete versions over time. If a test creates too many versions or runs past the TTL, assertions can fail even when application code is bug-free. In fixtures, verify engine/key config and isolate automatic deletion/retention into dedicated tests.

### 13.5. Request success does not guarantee downstream recovery

The undelete API may succeed and restore data, yet an API key may already be revoked by a partner, a client token may be expired, or a Java service may hold stale caches. In Spring Vault, `VaultTemplate`'s auth token and KV version lifecycles are **two separate layers**; testing data restoration does not replace testing that clients pick up active credentials.

### 13.6. Cleanup deleting out-of-scope data

Never run `vault kv metadata delete -mount=secret prod/payment` to "clean up tests" and never call `deleteAll()` or reset an entire mount. Each test creates its own UUID-keyed path, cleans up via the exact path, and reports errors if cleanup fails. Never let two workers share ownership of one test key; parallel tests require unique UUIDs.

## 14. Complete Test Matrix and Acceptance Criteria

| Test | Setup | Primary Assertions |
|---|---|---|
| T01 — Create two versions | Write dummy-v1, dummy-v2 on a new key | Version increments; each version reads back exact data |
| T02 — Soft-delete latest | `DELETE /data/<key>` | Latest no longer active; metadata deleted=true, destroyed=false |
| T03 — Soft-delete specific version | `POST /delete/<key>` version V1 | Only V1 soft-deleted; V2 unchanged |
| T04 — Undelete | `POST /undelete/<key>` on deleted version | Same version regains original payload; no new version created |
| T05 — Destroy | `PUT /destroy/<key>` on dummy version | Metadata destroyed=true; payload unreadable |
| T06 — Undelete after destroy | Attempt on destroyed version | Payload unrecoverable; do not confuse 403/network error with valid result |
| T07 — Metadata delete | Separate disposable key | Full key metadata/history disappears |
| T08 — Read-only ACL | Read-only token | Get passes; delete/undelete/destroy fail by policy |
| T09 — Metadata ACL | Token missing `read metadata` | Can read data but cannot inspect metadata |
| T10 — Wrong mount/engine | KV v1 mount or wrong mount | Config/route error, not interpreted as soft-delete |
| T11 — Non-existent version | Choose never-created N | Creates no data and does not "auto-fallback" |
| T12 — Concurrent write/CAS | Two writers using stale version | Check-and-set prevents lost updates per config |
| T13 — Retention | Small `max_versions` fixture | Oldest version pruned; distinct from manual soft-delete |
| T14 — Audit/log | Test with token/dummy values | Logs contain no secret/token; include request ID/operation |
| T15 — Cleanup | Random unique key, exact path | Key metadata gone; data outside fixture untouched |

Criteria to report **PASS** for a lifecycle test:

- Exact KV v2 mount and relative path verified, along with namespace and identity.
- Each operation captures version numbers and **metadata state before/after**.
- Payload readback uses the **same version** when verifying undelete.
- Destroy is verified by `destroyed=true` and unreadable payload, not merely an ambiguous 404.
- 403 errors, timeouts, or wrong mounts are **never counted as PASS** for deletion scenarios.
- Cleanup deletes only test keys; real secrets remain untouched.
- Reports record test environment, operation, version number, and timestamp; never log payloads or auth tokens.

## 15. Hands-On Exercises

1. Given a new key with V1, V2: after `vault kv delete` on latest V2, does `current_version` automatically drop back to V1? Where do you inspect to confirm V2 is soft-deleted?
2. Compare `vault kv delete -versions=2` and `vault kv destroy -versions=2` in terms of recoverability.
3. A test gets 404 when reading V2. Why can you not yet conclude V2 was destroyed? List at least three alternative causes.
4. A soft-deleted version is successfully undeleted, yet the application still gets 401 from the downstream gateway. What would you check?
5. What role do `deletion_time` and `destroyed` metadata play when asserting test correctness?
6. Why is `VaultVersionedKeyValueOperations` better suited than `VaultKeyValueOperations` for testing specific versions?
7. When CI runs in parallel, why must each test generate its own UUID key?
8. Is a policy with only `read` on `kv-it/data/...` enough to call `undelete` or `destroy`? Write the additional route capabilities needed for the test identity.
9. When `max_versions=2`, what can creating V3 do to V1? How does that differ from `soft-delete`?
10. Should `metadata.delete(key)` be used for cleanup on a key shared by two teams? Why or why not?
11. Why must end-of-test cleanup fail loudly if incomplete, and why should cleanup not run with the root token?
12. If you want to test deleting all metadata/history, how should you isolate that test so it does not break concurrently running undelete tests?

**Hints:** (1) no; inspect KV v2 metadata, V2's `deletion_time`; (2) delete preserves recoverable payload, destroy erases permanently; (3) wrong path, wrong mount, missing permissions, soft-deleted version, non-existent version; (4) credential revoked by partner, Java cache, app policy/auth; (5) establish actual state rather than just get outcome; (6) API operates by `Version.from(N)` and metadata; (7) prevent races/overwrites; (8) no, requires `update` on `undelete/` and `destroy/`; (9) V1 may be permanently pruned by retention; (10) no, metadata delete wipes all versions; (11) catch leaked fixtures and avoid over-privilege; (12) dedicated key and test identity.

## 16. Official References

- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): exact definitions of `DELETE /data`, `POST /delete`, `POST /undelete`, `PUT /destroy`, and `DELETE /metadata`.
- [HashiCorp Vault — KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv): KV v1/v2 differences, versioning, soft delete, undelete, and destroy.
- [HashiCorp Vault CLI — kv delete](https://developer.hashicorp.com/vault/docs/commands/kv/delete): soft-deleting latest or selected versions.
- [HashiCorp Vault CLI — kv undelete](https://developer.hashicorp.com/vault/docs/commands/kv/undelete): restoring non-destroyed versions.
- [HashiCorp Vault CLI — kv destroy](https://developer.hashicorp.com/vault/docs/commands/kv/destroy): permanently destroying payloads of specific versions.
- [HashiCorp Vault CLI — kv metadata](https://developer.hashicorp.com/vault/docs/commands/kv/metadata): viewing version history and deleting all metadata/history.
- [Spring Vault — `VaultVersionedKeyValueOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html): `put`, versioned `get`, `delete`, `undelete`, `destroy`.
- [Spring Vault — `VaultKeyValueMetadataOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueMetadataOperations.html): reading metadata and full-key deletion.
- [Spring Vault — `Versioned.Version`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.Version.html): creating versions via `Version.from(n)`.
- [Spring Vault — `Versioned.Metadata`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.Metadata.html): `isDeleted()`, `isDestroyed()`, and version numbers.
- [Spring Vault — `VaultMetadataResponse`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultMetadataResponse.html): list of version metadata entries.
- [HashiCorp Vault — Policy concepts](https://developer.hashicorp.com/vault/docs/concepts/policies): per-route capabilities and least privilege.

> **Takeaway:** **soft delete** makes a KV v2 version temporarily unreadable yet recoverable; **undelete** restores that exact version if not destroyed; **destroy** permanently erases the version's payload; **metadata delete** erases the key's entire history. Test evidence must include **version numbers, metadata state, and readback data**, always in an isolated test Vault with clear permission boundaries.
