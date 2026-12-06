# Rewrapping Ciphertext to a New Key Version in Spring Vault

## 1. The Problem: Key Is Rotated, Old Data Remains on the Old Version

In HashiCorp Vault's **Transit Encryption**, a Java application sends data to the Transit secrets engine for encryption/decryption while Vault manages the keys. The application persists **ciphertext** in its own database; Vault does not store that ciphertext itself. Each Transit key can have multiple versions, such as `customer-pii` version 1 (`v1`), 2 (`v2`), and 3 (`v3`).

When an administrator **rotates** the `customer-pii` key from `v1` to `v2`:

- New encryption requests default to `v2`.
- Ciphertexts already stored with `v1` **do not automatically transform** into `v2` ciphertexts.
- As long as the old version remains permitted for decryption, Vault can still read `v1` ciphertexts using the corresponding keyring entry.
- To upgrade stored ciphertexts to `v2` without bringing plaintext outside Vault, the application calls **Transit rewrap**.

Illustrative example (portion after `:` omitted):

```text
Before rotate: database.secret = vault:v1:...
Rotate key:    customer-pii has latest_version = 2
After rotate:  database.secret is still vault:v1:...
Call rewrap:   vault:v1:...  ->  Vault Transit  ->  vault:v2:...
Update DB:     database.secret = vault:v2:...
```

`vault:v1:...` is the ciphertext format returned by Transit; `v1` indicates the key version used. **You cannot safely upgrade versions by string-replacing `v1` with `v2`**: the entire ciphertext must be decrypted inside Vault's engine and re-encrypted with the target key version.

### Lesson Objectives

After this lesson, you will be able to distinguish rotate from rewrap; invoke rewrap via `VaultTemplate`/`VaultTransitOperations`; handle `context` for derived keys; design least-privilege permissions; and migrate a large ciphertext dataset in a resumable, verifiable, and fault-tolerant way.

## 2. How Do Rotate, Rewrap, and Decrypt Differ?

| Operation | Primary Effect | Plaintext Returned to Caller? | Does Stored DB Data Auto-Update? |
| --- | --- | --- | --- |
| `encrypt` | Encrypts plaintext with the specified or latest key version | No | No; caller must persist the output |
| `decrypt` | Returns plaintext from the corresponding ciphertext | **Yes** | No |
| `rotate` | Creates a new version in the keyring of the **same key** | No | No |
| `rewrap` | Internally decrypts then re-encrypts ciphertext under the chosen key version, defaulting to latest | **No** | No; caller must persist the updated result |

Logically, a single rewrap performs:

```text
plaintext = decrypt_internal(key_old_version, old_ciphertext)
new_ciphertext = encrypt_internal(key_target_version, plaintext)
return new_ciphertext
```

Both `*_internal` operations happen inside Vault: the rewrap API only accepts input ciphertext and returns output ciphertext. This is why a maintenance process can be granted `rewrap` permission alone **without being granted `transit/decrypt` permission**.

Scope note: `transit/rewrap/customer-pii` transitions data across **versions of the same `customer-pii` key**. It is not an API to move ciphertext directly to a different Transit key, such as from `customer-pii` to `archive-key`.

```mermaid
flowchart LR
    DB[(Database<br/>vault:v1:...)] -->|Read record| W[Rewrap worker<br/>Spring Vault]
    W -->|POST transit/rewrap/customer-pii| V[Vault Transit<br/>keyring v1, v2]
    V -->|vault:v2:...| W
    W -->|Version-checked write| DB
```

## 3. Transit Rewrap Preconditions and Contract

Assume Transit is mounted at `transit` and an encryption key named `customer-pii` already exists. The corresponding API is:

```http
POST /v1/transit/rewrap/customer-pii
Content-Type: application/json
X-Vault-Token: <workload-token>

{
  "ciphertext": "vault:v1:..."
}
```

A successful response contains `data.ciphertext`, e.g., `vault:v2:...` (content after the prefix differs per encryption). Never put real tokens in source code, log output, or committed configuration files.

Important parameters:

| Field | When Used? | Rule to Remember |
| --- | --- | --- |
| `ciphertext` | Always required on single requests | Send the **exact value** created by Transit; do not Base64-encode `vault:vN:...` again |
| `context` | Transit key created with `derived=true` | Pass context as Base64 of the **exact bytes** used during encrypt |
| `key_version` | When explicitly choosing target version | Omit to use latest version; chosen version must exist and satisfy `min_encryption_version` |
| `nonce` | Legacy convergent encryption requiring client-supplied nonce | Follow original config; newer convergent keys typically do not require caller-supplied nonces |

If mounted at a different path, e.g., `cryptography`, the endpoint becomes `cryptography/rewrap/customer-pii`. The key must be of a type supporting both encrypt and decrypt; signing-only keys are unsuitable for ciphertext rewrap.

**Distinguishing the two Base64 expectations:** the `transit/encrypt` API takes Base64-encoded `plaintext`; the `transit/rewrap` API takes a pre-existing `vault:vN:...` ciphertext string. Mixing up the two formats is a very common error.

## 4. Hands-on with Vault CLI

The following example uses Vault running in a learning environment with the CLI logged in using a token that has key-administration permissions. In real systems, key creation/rotation lives in admin workflows separated from application permissions.

### Step 1: Create Key and Encrypt Data

```bash
# Run once if Transit is not mounted at this path yet.
vault secrets enable -path=transit transit

# Create key; Transit's default encryption type is aes256-gcm96.
vault write -f transit/keys/customer-pii

# Base64 applies only to plaintext sent to the encrypt API.
PLAIN_B64=$(printf '%s' 'customer-42@example.test' | base64 | tr -d '\r\n')
OLD_CIPHERTEXT=$(vault write -field=ciphertext \
  transit/encrypt/customer-pii plaintext="$PLAIN_B64")

# In a fresh Vault environment, ciphertext will start with vault:v1:...
```

Assume `OLD_CIPHERTEXT` starts with `vault:v1:`. This ciphertext is stored in the application's DB. The `v1` value is part of the output format, not a metadata field to edit manually.

### Step 2: Rotate and Rewrap

```bash
# Admin permission; do not run with the rewrap worker's token.
vault write -f transit/keys/customer-pii/rotate

# Verify latest_version is now 2 in the example environment.
vault read -field=latest_version transit/keys/customer-pii

# Send only old ciphertext; no plaintext needed.
NEW_CIPHERTEXT=$(vault write -field=ciphertext \
  transit/rewrap/customer-pii ciphertext="$OLD_CIPHERTEXT")

# NEW_CIPHERTEXT has prefix vault:v2:... in this example.
# The application must persist NEW_CIPHERTEXT to the DB itself.
```

Calling `vault read transit/keys/customer-pii` afterward and seeing a new version **does not prove** all ciphertexts in the DB have been upgraded. Data migration is only confirmed when the application persists and verifies the corresponding records.

To verify data integrity in a *test environment with decrypt permission*, you can decrypt both old and new ciphertexts and compare plaintexts. Production workers only need rewrap permission and should not be granted decrypt permission just for this verification.

## 5. Calling Rewrap with Spring Vault

Spring Vault provides `VaultOperations` (implemented by `VaultTemplate`) and the `opsForTransit()` API. When integrating Spring Boot/Spring Cloud Vault, configure `VaultOperations` to obtain workload-scoped credentials, such as Kubernetes auth or AppRole, along with TLS and the appropriate namespace/mount for your system.

### 5.1. Service for a Standard Transit Key

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;

@Service
public class CustomerCiphertextRewrapService {

    private static final String TRANSIT_KEY = "customer-pii";

    private final VaultOperations vaultOperations;

    public CustomerCiphertextRewrapService(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public String rewrapToLatestVersion(String storedCiphertext) {
        if (storedCiphertext == null || storedCiphertext.isBlank()) {
            throw new IllegalArgumentException("Ciphertext must not be empty");
        }

        // Result is new ciphertext; API does not return plaintext.
        return vaultOperations.opsForTransit()
                .rewrap(TRANSIT_KEY, storedCiphertext);
    }
}
```

`opsForTransit()` defaults to the `transit` mount. If the engine is mounted at `cryptography`, call `vaultOperations.opsForTransit("cryptography")`. Spring Vault provides `rewrap(String keyName, String ciphertext)` as well as an overload accepting `VaultTransitContext`.

The rewrap call **does not automatically update the database**. The service above only handles the Vault call; the persistence layer must take the new ciphertext and write it back with conflict/overwrite protection.

### 5.2. Rewrapping When the Key Uses Key Derivation (`derived=true`)

If data was encrypted with a per-tenant context, rewrap must pass those **exact context bytes**. Using the wrong tenant, differing character normalization, or changing encoding will cause the request to fail.

```java
import java.nio.charset.StandardCharsets;
import org.springframework.vault.support.VaultTransitContext;

// Example is valid only if original encrypt also used exact "tenant:acme".
byte[] contextBytes = "tenant:acme".getBytes(StandardCharsets.UTF_8);
VaultTransitContext context = VaultTransitContext.fromContext(contextBytes);

String upgradedCiphertext = vaultOperations.opsForTransit()
        .rewrap("customer-pii", oldCiphertext, context);
```

`VaultTransitContext.fromContext(byte[])` takes **raw bytes**; Spring Vault handles serializing context as required by Vault. If calling the HTTP API directly, `context` in JSON must be a Base64 string. Do not invent a new context merely because you want to change key versions; changing context alters the key-derivation input, which differs from regular rewrap.

### 5.3. Specifying an Explicit Target Version

For most maintenance jobs, let Vault pick `latest_version`. If you need to pin a specific target version during a rollout, the Transit HTTP API lets you pass `key_version`. You can invoke it via `VaultOperations.write`:

```java
import java.util.HashMap;
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

Map<String, Object> request = new HashMap<>();
request.put("ciphertext", oldCiphertext);
request.put("key_version", 2); // Example: existing target version.

VaultResponse response = vaultOperations.write(
        "transit/rewrap/customer-pii", request);

if (response == null || response.getData() == null
        || !(response.getData().get("ciphertext") instanceof String)) {
    throw new IllegalStateException("Vault did not return ciphertext");
}

String upgradedCiphertext = (String) response.getData().get("ciphertext");
```

`key_version` does not create or rotate keys. Do not pick a version lower than `min_encryption_version`. In practice, align rotation timing and target version with the key management team to prevent some workers from writing `v2` and others `v3` unexpectedly.

## 6. Least-Privilege Permissions for a Rewrap Worker

A major strength of rewrap is granting a workload a very narrow capability: **upgrading ciphertexts of one named key to a new version**, without receiving plaintext, rotating, or modifying key configuration.

Example HCL policy for a migration worker:

```hcl
path "transit/rewrap/customer-pii" {
  capabilities = ["update"]
}
```

Administrators apply this policy through infrastructure workflows and bind it to the proper auth role. With Kubernetes auth, Vault validates the service account and role before issuing a token; with AppRole, protect `secret_id` according to the environment's provisioning mechanism. Either way, never use a root token for a rewrap job.

Separate three identities/permission sets:

| Role | Required Permissions |
| --- | --- |
| Key administrator | Create, rotate, configure keyring under approved workflow |
| Rewrap worker | `update` on `transit/rewrap/customer-pii`, plus read/write access strictly to assigned application data |
| Workload reading actual content | Separate decrypt permission if required by business logic; never implied by rewrap permission |

If a policy only allows `rewrap`, calls to `transit/decrypt/customer-pii` with that token must be rejected by Vault. Rewrap permission still allows submitting arbitrary ciphertexts to the granted endpoint, so scope the job's target dataset, prevent API abuse, and monitor activity in audit logs.

Tokens/leases can expire or be revoked during long migrations. Configure Spring Vault's workload authentication and renewal/re-login behavior according to token type; never store static tokens in application files, and never print tokens in exceptions or logs.

## 7. Safely Migrating Ciphertexts in a Database

For a single record, the standard flow is **read old ciphertext → call rewrap → save new ciphertext → confirm persistence**. For millions of records, add checkpointing, batching, concurrency control, and resumability from where execution stopped.

### 7.1. Using Optimistic Locking to Prevent Overwrites

Suppose table `customer_secret` has columns `id`, `ciphertext`, and `row_version` (*DB record* version, not Vault key version). After rewrapping a record with `row_version = 7`, execute:

```sql
UPDATE customer_secret
SET ciphertext = :newCiphertext,
    row_version = row_version + 1
WHERE id = :id
  AND row_version = :oldRowVersion;
```

- If updated row count is `1`, persistence succeeded.
- If updated row count is `0`, the record changed or no longer exists; reload the record and decide whether rewrap is still needed.
- Avoid holding a database transaction open across a long HTTP call to Vault when separable; perform compare-and-set on write to avoid holding unnecessary row locks.

Concurrency scenario example: the worker reads `vault:v1:...` while a live business request updates the secret to `vault:v2:...`. If the worker executes an unconditional `UPDATE`, the newer business ciphertext could be overwritten with a rewrapped ciphertext of the stale value. Optimistic locking prevents that lost update.

### 7.2. A Resumable Migration Workflow

1. Administrators rotate the key and record the target version, e.g., `v2`; new encryption requests use the new version.
2. The worker selects a small batch by stable `id`/cursor, reading ciphertext, `row_version`, and context (if applicable).
3. If the ciphertext is already at the target version or newer per migration policy, skip; otherwise call `rewrap`.
4. Verify the result has valid Transit ciphertext format and target version, then write with optimistic locking.
5. Record batch progress, success/failure counts, and categorized error reasons; repeat until the dataset scan completes.
6. Run follow-up passes for unmigrated records while reconciling backups and older write paths before locking down old version decryption.

A rewrap process may re-run after timeouts. **Do not assume the new ciphertext will be string-identical to an earlier attempt**, even when rewrapping to the same key version: standard encryption is randomized. Correctness means plaintext is preserved and the target key version is valid; job idempotency rests on state checks and conditional writes.

When running multiple workers in parallel, partition ID ranges cleanly or use a queue claim/lease mechanism. Bound concurrency so Vault, database, and network layers are not overloaded. If Vault completes rewrap but the response is lost, you can retry safely against the ciphertext still in the DB, since the earlier attempt never mutated the DB.

### 7.3. Be Careful with `min_decryption_version`

Vault lets you set `min_decryption_version` to block decrypting ciphertexts from versions that are too old. **Rewrapping old ciphertext also requires Vault to decrypt the source version internally**, so raising the threshold past `v1` while `v1` ciphertexts remain in the DB will cause rewrap on those records to fail.

```text
Recommended sequence:
  rotate v1 -> v2
  -> rewrap v1 data and persist v2
  -> verify DB, backup/restore, and active write paths
  -> only then consider raising min_decryption_version to 2
```

Setting the decryption threshold is an operational decision that can affect backups or unmigrated systems. Change it only after confirming recovery plans and legacy data retention policies. Reaching 100% on one active table does not prove every ciphertext in backups or related systems has been processed.

## 8. Error Handling and Monitoring

| Symptom | Possible Cause | Handling Approach |
| --- | --- | --- |
| HTTP `403` | Token lacks `update` on endpoint, token revoked, or wrong policy/namespace | Check role, policy, mount, and workload auth; do not escalate privileges |
| HTTP `400` | Invalid ciphertext, wrong key name, missing/wrong `context`, disallowed version | Flag data/config error, inspect one redacted case |
| Error due to old ciphertext version | `min_decryption_version` excluded source version or wrong keyring | Pause job and align deployment order with key admin team |
| HTTP `429`/`5xx` or timeout | Rate limits, Vault busy, network or backend outage | Bounded retry with exponential backoff and jitter; record attempt counts |
| Rewrap succeeds but DB updates `0` rows | Record mutated between read and write | Reload, check current version, and conditionally reprocess |
| Record shows `vault:v2:` yet app still fails | Wrong context on decrypt, mismatched key/mount, or missing permission | Verify config and context from original encrypt; never edit prefix manually |

In production, monitor at least rewrap success/failure counts, Vault latency, retry counts, percentage of ciphertexts still on old versions, DB update conflict counts, and age of incomplete records. Only use low-cardinality metric labels; avoid putting customer `id`, secret context, or ciphertext into logs/metrics.

Avoid infinite retries on `400`/`403` errors: they usually require fixing data, permissions, or configuration. For network or `5xx` errors, bound retries and keep the job resumable. On auth failures, let Spring Vault's auth mechanism manage token lifecycle per configuration; never mint an over-privileged token as a temporary workaround.

## 9. Integration Testing and Acceptance Criteria

Test against a real Vault in an isolated environment, such as Vault dev in CI/Testcontainers or a dedicated test instance. Do not run the entire workflow using a root token in the application; the environment setup principal and the rewrap worker token must be separate.

| Scenario | Expected Verification |
| --- | --- |
| Ciphertext created at `v1`, rotated to `v2`, rewrapped | Output has prefix `vault:v2:`; a test principal with decrypt permission confirms plaintext before/after matches |
| Rotated only, not yet rewrapped | Stored DB value remains `vault:v1:...`; new encryption requests use `v2` |
| Token with rewrap permission only | Rewrap succeeds; calling decrypt or rotate with that token is denied |
| Derived key, exact old context supplied | Rewrap succeeds; data still decrypts with the same context |
| Derived key, wrong context supplied | Request rejected/cannot decrypt; nothing written to DB |
| Worker collides with record just updated by app | Optimistic lock updates `0` rows; worker does not overwrite newer data |
| Timeout after Vault processed request | Job retries safely and only marks success after DB save and verification |
| `min_decryption_version` raised too early | Records on blocked version fail to rewrap; rollout checks catch this beforehand |

A minimal integration test creates a key in test Vault, encrypts a known plaintext on the initial version, rotates, calls the Java service `rewrapToLatestVersion`, decrypts **using a separate test principal with decrypt permission**, then compares plaintext bytes and verifies the ciphertext version. Policy tests use the worker's principal to prove `rewrap` is allowed while `decrypt` and `rotate` are denied.

### Pitfalls to Avoid

- **Rotate does not update old data:** you always need a job updating stored ciphertexts if you want to upgrade historical data versions.
- **Rewrap does not convert between two different key names:** the target version belongs to the same named key.
- **Rewrap does not return plaintext to the caller:** yet Vault still processes plaintext internally; transport to Vault still needs TLS and proper auditing.
- **A new prefix alone is insufficient to confirm complete migration:** you need DB verification metrics, write-path checks, and verified recoverability.
- **Context is not disposable after encryption:** you must preserve the exact context bytes used with a derived key.
- **Do not lock out old versions before migration completes:** `min_decryption_version` can make un-rewrapped records unrecoverable via normal APIs.

## 10. References

- [HashiCorp Vault — Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit): keyrings, rotation, ciphertext format, and rewrap examples.
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit): `rewrap`, `rotate`, `key_version`, `context`, `min_decryption_version` endpoints.
- [Spring Vault — VaultTransitOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html): `rewrap`, `rotate` signatures and overloads.
- [Spring Vault — VaultTransitContext](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTransitContext.html): passing context/nonce/key version in Java applications.

**Key takeaway:** rotate creates a new key version; rewrap transitions existing ciphertext to that version without returning plaintext to the application; Spring Vault executes the Vault call, while the application remains responsible for updating data, enforcing least privilege, and tracking migration progress.
