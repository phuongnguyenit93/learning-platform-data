# CAS Mismatches and Handling Concurrent Updates

## 1. Context and Objectives

In a Java application using **Spring Vault**, multiple instances, deployment pipelines, or admin tools may read and update the same secret in **HashiCorp Vault KV version 2**. For example, two workers concurrently read the Orders service configuration: A wants to increase the connection timeout, while B wants to enable a new feature. If both write back modified copies of the stale data, the second write can overwrite the first write's change. This phenomenon is called a **lost update**.

**CAS (Compare-and-Set)** in KV v2 is a version-based optimistic concurrency control mechanism. A writer is only allowed to write when the secret's current version still matches the version that the writer read. If the version has changed, Vault rejects the write and the application must re-read, evaluate conflicts, and decide how to proceed.

This lesson belongs to the **Errors and Resilience** chapter of the **SPRING_VAULT** module. Its scope covers KV v2, integration via `VaultTemplate` or `VaultOperations`, workload authentication, Vault policies, and error/retry handling. Tokens, dynamic secret leases, Transit key versions, and PKI certificates have different lifecycles from KV secret versions; do not mechanically apply KV v2 CAS rules to those engines.

After this lesson, you will be able to explain CAS 0 and versioned CAS, read metadata accurately, send CAS requests via CLI/API/Java, classify conflict errors, implement bounded retries, and test real concurrent updates.

## 2. Lost Updates Without CAS

Suppose secret `secret/orders/runtime` is currently at version 7:

~~~json
{
  "apiTimeoutMs": 1500,
  "featureEnabled": false
}
~~~

Two workers run concurrently:

| Time | Worker A | Worker B | Latest Version |
| --- | --- | --- | --- |
| T0 | Reads version 7 | Reads version 7 | 7 |
| T1 | Updates timeout to 3000 | Updates featureEnabled to true | 7 |
| T2 | Writes full document, no CAS | Has not written yet | 8 |
| T3 | Completed | Writes stale modified document, no CAS | 9 |

Data at version 9 may end up as `apiTimeoutMs=1500` and `featureEnabled=true`. B inadvertently restored the old timeout, losing A's update. KV v2 retains version history per its retention settings, but history **does not prevent the current version from being overwritten**.

With CAS, both read version 7. A writes with CAS 7, succeeds, and creates version 8; B writes with CAS 7 and fails because the current version is already 8. B must re-read and recompute the new document on top of version 8.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Worker A
    participant B as Worker B
    participant V as Vault KV v2
    A->>V: Read orders/runtime
    V-->>A: version=7, data=old
    B->>V: Read orders/runtime
    V-->>B: version=7, data=old
    A->>V: Write options.cas=7 + document A
    V-->>A: Success; new version=8
    B->>V: Write options.cas=7 + document B
    V-->>B: CAS mismatch; write rejected
    B->>V: Read latest
    V-->>B: version=8, document A
    B->>B: Apply change onto new data
    B->>V: Write options.cas=8 + merged document
    V-->>B: Success; version=9
~~~

CAS is **optimistic concurrency control** per secret path. Vault validates the version condition on write; the application still must decide **how to merge**. CAS does not automatically merge two documents and does not create transactions across multiple secret paths.

## 3. Versions and CAS Parameters in KV v2

### 3.1. KV v2 Paths

Suppose the KV v2 mount is `secret`, and the business path is `orders/runtime`:

| Task | Vault HTTP API |
| --- | --- |
| Read latest data and version | `GET /v1/secret/data/orders/runtime` |
| Create/update secret with CAS | `POST /v1/secret/data/orders/runtime` |
| View key metadata | `GET /v1/secret/metadata/orders/runtime` |
| Modify key metadata/config | `POST /v1/secret/metadata/orders/runtime` |

Do not confuse the KV v2 `/data/` endpoint with KV v1 access patterns. When using `VaultOperations.read()` or `write()`, pass the logical path `secret/data/orders/runtime`, without adding the `/v1/` prefix.

A KV v2 read response typically has this structure:

~~~json
{
  "data": {
    "data": {
      "apiTimeoutMs": 1500,
      "featureEnabled": false
    },
    "metadata": {
      "version": 7,
      "created_time": "2026-11-25T10:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
~~~

**Pay attention to the two `data` layers**: `response.data.data` is the secret content, while `response.data.metadata.version` is the version used for CAS. Metadata from a different path, or a dynamic secret's lease ID/TTL, cannot be used as a CAS condition.

### 3.2. Zero CAS and Positive CAS

| Parameter | Meaning | Scenario |
| --- | --- | --- |
| `cas=0` | Create only if the key has no existing versions | One-time config initialization; prevents duplicate creation by two producers |
| `cas=n` with n greater than 0 | Write only if **current version = n** | Updating data derived from snapshot version n |
| CAS omitted, `cas_required=false` | Can write without comparing versions | Risk of lost updates with multiple writers |
| CAS omitted, `cas_required=true` | Write rejected due to missing CAS | Forces writers to use concurrency control |

**Soft delete does not reset the version to zero.** If a secret previously had versions and was soft-deleted, metadata still records the current version. CAS 0 is not a way to recreate a soft-deleted secret. For restore or post-delete rewrite workflows, inspect the actual current version and business policy.

Every successful write creates a new version even if the new content equals the old content. CAS compares the **version of the entire path**, not individual JSON fields. Thus, two writers modifying different fields can still conflict.

### 3.3. Enforcing CAS at the Mount or Key Level

Administrators can enable mandatory CAS in a test environment:

~~~bash
# Applies to the KV v2 mount; affects writers under that mount.
vault write secret/config cas_required=true

# Or require CAS for a specific path.
vault kv metadata put -mount=secret \
  -cas-required orders/runtime
~~~

Do not apply mount-wide changes in production without inventorying existing writers first: CI scripts, Spring applications, manual CLI operations, and admin tools must all send CAS once configuration requires it. Metadata update commands must also preserve or verify existing retention/config options before applying.

## 4. Practicing CAS with the Vault CLI

### 4.1. Creating with CAS 0

~~~bash
vault kv put -mount=secret -cas=0 orders/runtime \
  apiTimeoutMs=1500 featureEnabled=false
~~~

If two processes run this concurrently, only one can create the path when it does not exist yet. The second process receives a CAS error. Never place real passwords, API keys, or tokens into command-line examples, because command history and process inspection tools can expose those values.

### 4.2. Reading and Updating at the Right Version

~~~bash
# Read data along with metadata version.
vault kv get -mount=secret orders/runtime

# Only after verifying that the current version of this path is 7:
vault kv put -mount=secret -cas=7 orders/runtime \
  apiTimeoutMs=3000 featureEnabled=false
~~~

**Do not pass only the modified field when using put/POST**: a put request writes **the entire new data document**, not an automatic patch. To preserve `featureEnabled` and other fields, build the document from the latest data or use the PATCH endpoint under the proper PATCH contract/policy.

If CAS 7 mismatches, do not simply change the command to CAS 8 while sending the same document computed from version 7: that reintroduces a lost update at the business layer.

## 5. HTTP API and Classifying CAS Mismatches

A conditional write request:

~~~http
POST /v1/secret/data/orders/runtime
X-Vault-Token: <WORKLOAD_TOKEN>
Content-Type: application/json

{
  "options": {
    "cas": 7
  },
  "data": {
    "apiTimeoutMs": 3000,
    "featureEnabled": false
  }
}
~~~

If the current version is exactly 7, Vault accepts it and returns metadata with the new version, such as 8. If the version has changed, Vault rejects it and may return HTTP 400 with a message about **check-and-set parameter did not match current version**. No new write is committed for that mismatched CAS request.

Do not treat **every HTTP 400 as a CAS mismatch**:

| Signal | Possible Cause | Action |
| --- | --- | --- |
| 400 with CAS mismatch evidence | Stale version | Re-read snapshot, merge, or return conflict |
| 400 due to missing CAS | Mount/key requires CAS | Fix client; do not retry infinitely |
| 400 due to invalid payload | `options`/`data` violates schema | Fix request |
| 403 | Expired token, missing policy permission, or auth error | Check workload identity, session/policy |
| 404 or missing read data | Wrong path, nonexistent, or deleted version | Inspect metadata and path state |
| 429/5xx | Overload, Vault/network outage | Bounded retry for transient errors |
| POST timeout | Unknown whether Vault committed the write | Reconcile before resending |

Exact exceptions depend on the Spring Vault client/HTTP adapter and version. Do not hardcode a rule like "if the exception is 400, retry CAS"; accurately distinguish the cause from the response and reliable signals.

### 5.1. POST vs. PATCH

KV v2 supports **JSON Merge Patch** at `PATCH /v1/secret/data/orders/runtime` when the key is suitable and the token has `patch` capability. PATCH modifies part of the document using Content-Type `application/merge-patch+json`; it also supports CAS when version control is needed. PATCH requires the path to already have a secret with a current version greater than 0.

This lesson uses **POST with the full document** to illustrate lost updates and CAS. `VaultOperations.write()` invokes POST; do not confuse it with PATCH, since parameters and policies differ.

## 6. Spring Vault: Reading and Writing with Versions

Spring Vault provides `VaultVersionedKeyValueOperations` specifically for KV v2, supporting `Versioned` objects when writing with CAS. The general `VaultKeyValueOperations` interface does not cover KV v2 CAS operations. To make the HTTP structure explicit, the example below uses `VaultOperations` (implemented by `VaultTemplate`) with the exact paths.

### 6.1. Java 17+ Adapter for a Secret Path

~~~java
package com.example.orders.vault;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class VersionedConfigStore {
    private static final String PATH = "secret/data/orders/runtime";
    private final VaultOperations vault;

    public VersionedConfigStore(VaultOperations vault) {
        this.vault = vault;
    }

    public Snapshot readLatest() {
        VaultResponse response = vault.read(PATH);
        Map<String, Object> outer = requireData(response);

        Map<String, Object> values =
                requireMap(outer.get("data"), "data");
        Map<String, Object> metadata =
                requireMap(outer.get("metadata"), "metadata");

        Object rawVersion = metadata.get("version");
        if (!(rawVersion instanceof Number number)
                || number.intValue() <= 0) {
            throw new IllegalStateException("Invalid KV v2 version");
        }

        // Shallow copy: nested maps/objects still need to be controlled.
        Map<String, Object> copy =
                Collections.unmodifiableMap(
                        new LinkedHashMap<>(values));

        return new Snapshot(copy, number.intValue());
    }

    /**
     * Writes the entire data map only if the version has not changed.
     * CAS is checked on Vault, not compared in the JVM.
     */
    public int replaceAtVersion(
            int expectedVersion,
            Map<String, Object> completeData) {

        if (expectedVersion <= 0) {
            throw new IllegalArgumentException("Expected version > 0");
        }
        Objects.requireNonNull(completeData, "completeData");

        Map<String, Object> payload = Map.of(
                "options", Map.of("cas", expectedVersion),
                "data", new LinkedHashMap<>(completeData));

        VaultResponse response = vault.write(PATH, payload);
        Map<String, Object> result = requireData(response);

        Object rawVersion = result.get("version");
        if (!(rawVersion instanceof Number number)
                || number.intValue() <= 0) {
            throw new IllegalStateException("Missing write version");
        }

        return number.intValue();
    }

    private static Map<String, Object> requireData(
            VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Vault data");
        }
        return response.getData();
    }

    private static Map<String, Object> requireMap(
            Object raw, String field) {
        if (!(raw instanceof Map<?, ?> value)) {
            throw new IllegalStateException("Missing " + field);
        }
        Map<String, Object> result = new LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : value.entrySet()) {
            if (!(entry.getKey() instanceof String key)) {
                throw new IllegalStateException("Invalid map key");
            }
            result.put(key, entry.getValue());
        }
        return result;
    }

    public record Snapshot(
            Map<String, Object> data, int version) {}
}
~~~

Key points:

- `readLatest()` reads **data and version from the same response**, avoiding pairing data from one version with metadata from another.
- `replaceAtVersion()` sends `options.cas` to Vault. Vault itself decides whether the write is valid.
- The replacement payload is the **entire map**; the reader must preserve fields it does not intend to change.
- The map copy is only a shallow copy; nested maps/lists must be protected separately if mutable in the JVM.
- `PATH` is fixed by workload policy; never accept arbitrary secret paths from HTTP clients.
- Never print `VaultResponse.getData()` to logs, since it may contain secrets.

This sample demonstrates reading/writing and response validation; it does not catch CAS mismatches, 403s, or timeouts by itself. The orchestration layer must handle exceptions by error type. Depending on your Spring Vault version, you can also use `VaultVersionedKeyValueOperations` with `Versioned`; verify the exact API of your pinned dependency when implementing.

### 6.2. An Update Operation

~~~java
VersionedConfigStore.Snapshot current = configStore.readLatest();

Map<String, Object> updated =
        new LinkedHashMap<>(current.data());

updated.put("apiTimeoutMs", 3000);

int newVersion = configStore.replaceAtVersion(
        current.version(), updated);

// Consider the operation successful only upon receiving a valid write result.
~~~

With two JVMs reading the same version, one write can succeed while the other receives a mismatch. A `synchronized` block in one JVM does not protect across Pods; Vault's server-side CAS is what prevents stale-version writes.

## 7. Handling CAS Mismatches Properly

### 7.1. Re-read, Recompute, Then Conditionally Write

If worker B receives a CAS mismatch:

1. Confirm it is genuinely a **version mismatch**, not a network or token error.
2. Re-read data and the current version of the **same key**.
3. Identify the **intended change**: which field is being edited, what the expected value is, and whether it is still valid against the new data.
4. Recompute the entire document from the new snapshot, preserving valid changes from the other writer.
5. Write with CAS using the new version; bound attempts and use backoff/jitter under contention.
6. If a valid merge is impossible, return a business conflict or escalate for manual approval.

Example:

~~~text
v7 = { timeout: 1500, enabled: false }

A wants timeout=3000.
B wants enabled=true.

A writes CAS(7): v8 = { timeout: 3000, enabled: false }.
B writes CAS(7) -> mismatch.
B reads v8 and updates only enabled.
B writes CAS(8): v9 = { timeout: 3000, enabled: true }.
~~~

Do not bump CAS to 8 and resend B's entire document computed from v7, because that recreates a lost update even with CAS.

### 7.2. Do Not Blindly Auto-Merge Every Change

If A and B both edit `paymentProvider` with conflicting choices, or one worker disables a feature due to an incident while another enables it from an older snapshot, deciding which value wins is a **business decision**. CAS does not make decisions on behalf of operators.

If no defensible merge is possible, the application can map this to HTTP 409 Conflict in its own API, with a message instructing the caller to reload the latest state. HTTP 409 is a **Java-layer decision**, not a code Vault guarantees to return on CAS errors.

### 7.3. Bounded Retries

~~~java
// Pseudocode: application-built exception classifier and backoff helpers,
// not built-in Spring Vault APIs.
for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
    var snapshot = configStore.readLatest();
    var newDocument = applyBusinessChange(snapshot.data());

    try {
        configStore.replaceAtVersion(
                snapshot.version(), newDocument);
        return;
    } catch (RuntimeException error) {
        if (!isVerifiedCasMismatch(error)) {
            throw error; // 403, timeout, config errors ... handle separately
        }

        if (attempt == MAX_ATTEMPTS - 1) {
            throw new ConcurrentUpdateException(
                    "Cannot update after repeated conflicts");
        }
        boundedBackoffWithJitter(attempt);
    }
}
~~~

This is pseudocode with unimplemented helpers solely to illustrate **retry rules**. Do not implement `isVerifiedCasMismatch` crudely by treating every `VaultException` or HTTP 400 as a conflict. If the exception lacks sufficient evidence, route it to the unclassified error branch.

**`applyBusinessChange` should be data-pure:** do not generate credentials, send emails, update databases, or issue tokens inside a function that runs multiple times. If business logic has side effects, use idempotency keys and separate transaction boundaries.

## 8. CAS on Creation, Soft Delete, and Metadata

### 8.1. Safe Create-Only with CAS 0

~~~json
{
  "options": { "cas": 0 },
  "data": {
    "apiTimeoutMs": 1500,
    "featureEnabled": false
  }
}
~~~

If the key does not exist yet, Vault creates version 1. If another writer already created a version, CAS 0 fails instead of overwriting.

### 8.2. Soft Delete vs. Deleting All History

KV v2 supports soft delete, undelete, and destroy with distinct semantics. If the latest version was soft-deleted, `GET data` may return no content, while metadata still holds the current version. Therefore:

- Do not conclude a key never existed simply because reading data failed.
- Do not use CAS 0 to recreate a secret that already has version history.
- If restoration or subsequent writes are allowed, inspect metadata and the true current version and follow policy.
- Key deletion/restoration requires separate permissions and auditing, not an automatic mismatch retry branch.

### 8.3. CAS Does Not Create Cross-Path Transactions

One CAS guards **one secret path, one write**. If you need to update `secret/orders/runtime` and `secret/payments/runtime` together, single-path CAS does not make both succeed atomically. Likewise, CAS does not merge a Vault operation and a JDBC transaction into a single atomic transaction.

## 9. Workload Authentication and Least-Privilege Policies

A writer that reads and updates an existing path can use a Vault policy:

~~~hcl
path "secret/data/orders/runtime" {
  capabilities = ["read", "update"]
}
~~~

If the service must create new paths, it may also need `create`:

~~~hcl
path "secret/data/orders/runtime" {
  capabilities = ["create", "read", "update"]
}
~~~

If the service needs to read metadata of soft-deleted paths, grant it separately:

~~~hcl
path "secret/metadata/orders/runtime" {
  capabilities = ["read"]
}
~~~

Do not grant wildcard `secret/*`, engine-configuration permissions, or a Vault root token just so an application can edit one secret. Enabling `cas_required` is a controlled administrative action. Use `ClientAuthentication` tied to workload identity such as Kubernetes ServiceAccount, AppRole, or JWT depending on infrastructure; manage Vault token TTL and re-authentication independently of KV versions.

In addition to Vault ACLs, the Java API must enforce which fields end users are permitted to update. Never let callers assemble paths freely or submit an unvalidated full map under a writer's secret-editing permissions.

## 10. Timeouts and Uncertain State

A **confirmed CAS mismatch** means the write request was rejected by Vault due to a version difference. A **timeout** after sending POST leaves it unknown whether Vault accepted, rejected, or never received the request.

Three outcomes are possible:

1. Vault never received the request; no write occurred.
2. Vault received the request but CAS already failed; no write occurred.
3. Vault accepted CAS and wrote the new version, but the response never reached Java.

After a timeout, resending the same CAS may be rejected. However, a CAS mismatch on the second attempt **does not prove your first attempt succeeded**; another writer could also have created the new version.

Reconciliation workflow:

- Record request ID, permitted secret identifier, expectedVersion, and intended update in a business audit log **without plaintext**.
- Read the latest data/version and verify whether the expected change is present.
- Correlate application and Vault logs/audits if authorized.
- If evidence is insufficient, keep the state `UNKNOWN`; never declare success merely because the version incremented.
- Retry only after confirming business preconditions and side effects; keep CAS explicit and retries bounded.

In multi-replica deployments, rely on Vault's server-side CAS rather than per-JVM `synchronized` blocks.

## 11. Monitoring and Operations

A healthy system distinguishes **contention** from policy and infrastructure failures.

| Suggested Metric | Purpose |
| --- | --- |
| `vault_kv_cas_conflicts_total` | Confirmed CAS mismatch count |
| `vault_kv_cas_retry_total` | Retry count after reading latest version |
| `vault_kv_cas_retry_exhausted_total` | Updates that failed due to sustained contention |
| `vault_kv_write_timeout_total` | Write requests with unknown outcome |
| `vault_kv_auth_errors_total` | Token/policy failures, separated from mismatches |
| `vault_kv_write_latency_seconds` | p50/p95/p99 latency |
| `vault_kv_unknown_reconciliations_total` | Reconciliations triggered after timeouts |

These are **application-side suggested metrics**, not default Vault metric names. Avoid placing plaintext, tokens, data maps, secret responses, or high-cardinality paths into metric labels or logs.

When CAS conflicts spike, multiple writers may be contending on one key: consider splitting into smaller keys, reducing direct writers, or routing updates through a coordinator service. When 403s spike, inspect token TTL, auth role, and policies. When timeouts spike, check Vault HA, networking, and retries—do not disable CAS to "reduce errors".

Vault audit logs can help correlate submitted requests, but access to audit logs, retention, and sensitive content must be strictly controlled.

## 12. Integration Testing Against Real Vault

Use an isolated test Vault with a dedicated KV v2 mount and test policy; never test writes against production secrets. Unit tests can verify merge logic, while integration tests prove Vault's version/CAS semantics.

Scenarios to test:

1. **Create-only:** CAS 0 creates a new path; a second CAS 0 is rejected.
2. **Version-matched update:** read n, write CAS n, receive version n+1.
3. **Stale update:** A and B read n, A writes successfully, B using n is rejected without overwriting A.
4. **Independent merge:** B re-reads and edits only its target field, preserving A's change.
5. **Business conflict:** two writers edit the same field incompatibly; application returns conflict instead of blindly merging.
6. **Mandatory CAS:** enable `cas_required` on the test key; writes without CAS are rejected.
7. **Soft delete:** do not recreate a key with history using CAS 0.
8. **Insufficient permissions:** read-only token fails to write; classified differently from CAS mismatch.
9. **Post-write timeout:** simulate lost response, preserve UNKNOWN state, and reconcile.
10. **Concurrency:** use a barrier to force two workers to read the same version before writing, avoiding flaky timing races.

Example JUnit 5 + AssertJ test, assuming a fixture created the test secret and `configStore` bean:

~~~java
@Test
void staleCasMustNotOverwriteNewerVersion() {
    var a = configStore.readLatest();
    var b = configStore.readLatest();

    var byA = new LinkedHashMap<>(a.data());
    byA.put("apiTimeoutMs", 3000);
    int writtenVersion =
            configStore.replaceAtVersion(a.version(), byA);

    var staleByB = new LinkedHashMap<>(b.data());
    staleByB.put("featureEnabled", true);

    assertThatThrownBy(() ->
            configStore.replaceAtVersion(b.version(), staleByB))
            .isInstanceOf(RuntimeException.class);

    var latest = configStore.readLatest();
    assertThat(latest.version()).isEqualTo(writtenVersion);
    assertThat(latest.data().get("apiTimeoutMs")).isEqualTo(3000);
}
~~~

This is a test skeleton. In real tests, assert the **exact CAS error**, not just generic `RuntimeException`, and verify that post-retry data preserves both changes. Use a countdown barrier or controlled orchestration to force both writers to read the same snapshot instead of hoping the OS scheduler triggers a race.

## 13. Lab Exercise: Orders Configuration with Two Writers

**Scenario:** a rollout tool wants to increase timeout; a feature-flag tool wants to enable a new feature. Both manage `secret/orders/runtime`.

1. Enable KV v2 on a test mount and create the secret with CAS 0.
2. Read the version and enable `cas_required` for the test key using admin privileges.
3. Provision two workload identities allowed only to read/update the target data path.
4. Have A and B both read version n; A writes CAS n, B tries CAS n and confirms mismatch.
5. B re-reads n+1, recomputes the document changing only the feature flag, and writes CAS n+1.
6. Verify the latest version contains both the new timeout and the feature flag.
7. Have two writers modify a critical shared field and handle the business conflict.
8. Simulate 403, timeout, and soft delete; ensure each case has an appropriate response.
9. Measure conflict/retry counts without logging secret values.

**Self-check questions:**

1. KV v2 already keeps version history, so why can lost updates still occur?
2. What does CAS 0 mean, and why is it not used to revive a soft-deleted secret?
3. Does CAS n compare field versions or the entire path's version?
4. Why is retrying the old document with a new CAS still wrong?
5. When can changes be merged automatically, and when must users resolve conflicts?
6. Why must 403 or timeouts never be treated as a CAS mismatch?
7. Does a mismatch on a post-timeout retry prove the initial write succeeded?
8. Why do we need integration tests with two writers reading the same version?

## 14. Conclusion

**CAS in Vault KV v2** protects secrets against concurrent updates: `options.cas=0` creates only when no version exists, while positive CAS writes only when the current version matches the snapshot. On mismatch, Java must **re-read, recompute changes per business intent, write with the new CAS, or return a conflict**. CAS does not auto-merge JSON, replace workload permissions, or create atomic transactions across multiple secrets/paths or databases.

With **Spring Vault**, use `VaultVersionedKeyValueOperations` or `VaultTemplate`/`VaultOperations` with explicit CAS payloads. Combine workload tokens, least-privilege policies, bounded retries, timeout reconciliation, audits/metrics, and integration tests to prevent lost updates verifiably.

**References:** [HashiCorp KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2), [KV v2 Check-and-Set tutorial](https://developer.hashicorp.com/vault/tutorials/secrets-management/versioned-kv), [Spring Vault versioned KV operations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html). Verify behavior against the Vault and Spring Vault versions in use.
