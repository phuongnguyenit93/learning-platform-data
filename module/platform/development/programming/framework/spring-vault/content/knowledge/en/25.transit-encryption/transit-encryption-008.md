# Key Version Rotation and Reading Old Data

When a Java application uses **Spring Vault** to call **HashiCorp Vault Transit**, sensitive data is encrypted in Vault and the resulting ciphertext is stored in a database or business system. An important operational requirement is **periodic key rotation** while still being able to read records encrypted months or years earlier. This lesson explains how Transit manages key versions, the conditions required to decrypt old data, how to upgrade ciphertexts with `rewrap`, and how to structure a safe deployment workflow with `VaultTemplate`.

## 1. The Problem: Rotating Keys While Old Data Must Remain Readable

Suppose an order management service encrypts reference numbers with the Transit key `orders`. Over time, the operations team rotates the key so new data is encrypted under newer versions:

- January: record A is encrypted with key version **v1**.
- March: `rotate` is performed; record B is encrypted with **v2**.
- June: `rotate` is performed again; record C is encrypted with **v3**.

In July, the application still needs to look up A, B, and C. If old key versions are deleted or disallowed before updating stored data, those records may become undecryptable.

**Core principle:** `rotate` creates a **new key version** for subsequent encryptions; this operation **does not automatically decrypt and re-encrypt stored ciphertexts**. Transit preserves the ability to decrypt using the corresponding key version as long as that version still exists, remains permitted, and the application has access permission.

## 2. How Does Transit Store and Select Key Versions?

Transit is a **secrets engine providing cryptographic services**: Vault holds the key material, while the application sends Base64-encoded plaintext, receives ciphertext, and stores the ciphertext in its own datastore. Transit does not act as a repository of business plaintext/ciphertext records.

In Transit's standard ciphertext format, the prefix has the form:

```text
vault:v1:<encrypted-data>
vault:v2:<encrypted-data>
vault:v3:<encrypted-data>
```

The `vault:vN:` prefix contains the version information Vault needs to route to the appropriate key. It is **not** plaintext; do not use the prefix to decrypt yourself or infer data values.

```mermaid
flowchart LR
    A["Java Application"] -->|"encrypt: Base64 plaintext"| T["Vault Transit: orders"]
    T -->|"Uses latest_version = 3"| C3["Ciphertext vault:v3:..."]
    A -->|"decrypt: vault:v1:..."| T
    T -->|"Selects v1 key material if permitted"| P["Base64 Plaintext"]
    C3 --> D[("App Database")]
    D -->|"Fetches old ciphertext"| A
```

| Concept | Role | Key Point to Remember |
| --- | --- | --- |
| `latest_version` | Latest version of the key | `encrypt` uses the latest version by default. |
| `rotate` | Generates a new version of the same logical key | Does not change the key name and does not auto-update old ciphertexts. |
| `min_encryption_version` | Minimum version allowed for **encryption** | Restricts requests attempting to encrypt with older versions. |
| `min_decryption_version` | Minimum version allowed for **decryption** | If raised to 3, ciphertexts using v1/v2 are denied decryption. |
| `rewrap` | Upgrades ciphertext to the current version inside Vault | Ideal when upgrading stored data without sending plaintext to the application. |

**Distinguishing two conditions:** a `vault:v1:...` ciphertext does not automatically become invalid when `latest_version` increments to v2/v3. It remains decryptable as long as version v1 is still available and not blocked by minimum version settings or access policies.

## 3. Practicing Key Rotation, Then Reading Old Ciphertext

The examples below assume Vault is running, the CLI is logged in with an appropriate auth mechanism, and the `transit/` secrets engine is enabled. Commands run in a shell supporting `base64`; **never use a Vault dev token in real environments**.

### Step 1: Create the Key and Encrypt Data with v1

```bash
# Run once if the key does not exist yet:
vault write -f transit/keys/orders

# The Transit API expects plaintext as Base64.
PLAINTEXT_B64="$(printf '%s' 'order-2026-001' | base64 | tr -d '\n')"

# Save v1 ciphertext to verify after rotation.
CIPHER_V1="$(vault write -field=ciphertext \
  transit/encrypt/orders plaintext="$PLAINTEXT_B64")"
printf '%s\n' "$CIPHER_V1"  # vault:v1:...
```

### Step 2: Rotate the Key to v2

```bash
vault write -f transit/keys/orders/rotate
vault read transit/keys/orders

CIPHER_V2="$(vault write -field=ciphertext \
  transit/encrypt/orders plaintext="$PLAINTEXT_B64")"
printf '%s\n' "$CIPHER_V2"  # vault:v2:...
```

What to verify is that `latest_version` increases from 1 to 2 and the new ciphertext carries version v2, while the already stored `CIPHER_V1` value **remains unchanged**.

### Step 3: Decrypt Both v1 and v2

```bash
vault write -field=plaintext transit/decrypt/orders \
  ciphertext="$CIPHER_V1" | base64 --decode

vault write -field=plaintext transit/decrypt/orders \
  ciphertext="$CIPHER_V2" | base64 --decode
```

Both commands must return `order-2026-001` provided there is no version restriction, the key remains available, and the token has `update` permission on the `transit/decrypt/orders` endpoint. **You do not specify `key_version` when decrypting:** Vault reads the version from the ciphertext.

> In exercises, record **version**, command status, and plaintext match outcome; avoid writing real ciphertexts or plaintexts to operational logs, reports, and monitoring systems.

## 4. `rewrap`: Upgrading Ciphertext Without Returning Plaintext to the Application

After rotating a key, historical data remains in `vault:v1:...` format. If security policy requires retiring decryption under v1, the application must **transition stored ciphertexts to the new version** before raising the minimum decryption threshold.

The `transit/rewrap/:name` endpoint accepts old ciphertext, Vault decrypts and re-encrypts **inside Vault**, and returns the new ciphertext. The API does not return plaintext to the client:

```bash
CIPHER_REWRAPPED="$(vault write -field=ciphertext \
  transit/rewrap/orders ciphertext="$CIPHER_V1")"
printf '%s\n' "$CIPHER_REWRAPPED"  # vault:v2:...

vault write -field=plaintext transit/decrypt/orders \
  ciphertext="$CIPHER_REWRAPPED" | base64 --decode
```

```mermaid
sequenceDiagram
    participant App as Java / Spring Vault
    participant Vault as Vault Transit
    participant DB as Database
    App->>DB: Read ciphertext vault:v1:...
    DB-->>App: Old ciphertext
    App->>Vault: POST transit/rewrap/orders
    Note over Vault: Decrypts v1 and encrypts with latest_version
    Vault-->>App: Ciphertext vault:v2:...
    App->>DB: Conditionally update new ciphertext
```

Comparing the operations:

| Operation | Changes Key? | Changes Ciphertext in DB? | Returns Plaintext to Application? |
| --- | --- | --- | --- |
| `rotate` | Creates a new key version | No | No |
| `decrypt` | No | No | Yes, as Base64 over TLS |
| `rewrap` | Does not create a version | Only when the app **writes back the returned result** | No |
| `min_decryption_version` | Changes allowed version policy | No | No |

**Note:** `rewrap` only returns new ciphertext; stored records do not update themselves. For datasets with many records, run a batch conversion job with progress checkpointing, error checks, atomic updates, and protection against overwriting concurrent changes. If the key uses *derived* mode, you must pass the exact `context` during these operations; missing or altered context will cause the operation to fail.

## 5. Restricting Decryption with Older Versions

Once you have verified that all retained ciphertexts have been `rewrap`ped to at least v2, an administrator can update the key configuration:

```bash
# Run ONLY after inventorying and migrating all old data is complete.
vault write transit/keys/orders/config min_decryption_version=2
vault read transit/keys/orders
```

At this point:

- `CIPHER_REWRAPPED` and `CIPHER_V2` use v2: still decryptable.
- `CIPHER_V1` uses v1: rejected by `min_decryption_version=2`.
- After subsequent rotations, newer keys will be used for encryption, while v2 remains decryptable until the threshold is raised again.

`min_encryption_version` is a **different** setting: it restricts selecting old versions for **encryption**. Raising `min_encryption_version` does not substitute for inventorying and `rewrap`ping old data. `trim` (purging key material for older versions) is a separate decision that can permanently render data unrecoverable; never execute it without full verification of backups, dependencies, and retention periods.

A sound rollout sequence is **rotate → maintain reading old ciphertexts → rewrap historical data → audit all storage locations → raise the decryption threshold**. Account for ciphertexts in backups, queues, unprocessed messages, and auxiliary systems—not only the primary database table.

## 6. Calling Transit with Spring Vault and `VaultTemplate`

With Spring Vault, `VaultOperations` (typically implemented by `VaultTemplate`) can call Transit endpoints directly. The following example uses the `orders` key and default `transit/` path; workload authentication/TLS configuration is managed by Spring Vault outside the business service:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderTransitService {
    private static final String KEY_PATH = "orders";
    private final VaultOperations vault;

    public OrderTransitService(VaultOperations vault) {
        this.vault = vault;
    }

    public String encrypt(String value) {
        String plaintextB64 = Base64.getEncoder()
                .encodeToString(value.getBytes(StandardCharsets.UTF_8));
        VaultResponse response = vault.write(
                "transit/encrypt/" + KEY_PATH,
                Map.of("plaintext", plaintextB64));
        return requiredData(response, "ciphertext");
    }

    public String decrypt(String ciphertext) {
        VaultResponse response = vault.write(
                "transit/decrypt/" + KEY_PATH,
                Map.of("ciphertext", ciphertext));
        String plaintextB64 = requiredData(response, "plaintext");
        return new String(Base64.getDecoder().decode(plaintextB64),
                StandardCharsets.UTF_8);
    }

    public String rewrap(String oldCiphertext) {
        VaultResponse response = vault.write(
                "transit/rewrap/" + KEY_PATH,
                Map.of("ciphertext", oldCiphertext));
        return requiredData(response, "ciphertext");
    }

    private static String requiredData(VaultResponse response, String field) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault response has no data");
        }
        Object value = response.getData().get(field);
        if (!(value instanceof String) || ((String) value).isEmpty()) {
            throw new IllegalStateException("Vault response missing: " + field);
        }
        return (String) value;
    }
}
```

Explanation:

1. `encrypt` sends Base64-encoded plaintext over HTTPS to Vault; the result is ciphertext carrying version metadata.
2. `decrypt` takes the full ciphertext and receives Base64-encoded plaintext back. Only decode to a UTF-8 string when the business logic genuinely needs to use it.
3. `rewrap` takes and returns ciphertext; plaintext never enters the Java process.
4. `requiredData` validates response structure rather than assuming Vault always returns valid data.

**Separate operational permissions from business permissions.** Normal applications using Transit should only have the permissions they need, for example:

```hcl
# Policy for application workload, tailored to actual needs:
path "transit/encrypt/orders" {
  capabilities = ["update"]
}
path "transit/decrypt/orders" {
  capabilities = ["update"]
}
path "transit/rewrap/orders" {
  capabilities = ["update"]
}
```

Key rotation belongs to a separate operational task:

```hcl
# Dedicated policy for key rotation automation/operations:
path "transit/keys/orders/rotate" {
  capabilities = ["update"]
}
path "transit/keys/orders" {
  capabilities = ["read"]
}
path "transit/keys/orders/config" {
  capabilities = ["update"]
}
```

For example, Java can invoke `vault.write("transit/keys/orders/rotate", Map.of())` from an appropriately authorized admin service. Never expose a key-rotation endpoint to arbitrary business application requests. If Transit is mounted at a path other than `transit/`, update the paths accordingly.

## 7. Migration Planning in Production Systems

Imagine an `orders` table with an `encrypted_reference` column storing values like `vault:v1:...` and `vault:v2:...`. A safe workflow must account for **new data, old data, and concurrent updates**.

| Phase | Action | Verification Criterion |
| --- | --- | --- |
| Inventory | Identify ciphertext stores, versions, backup retention requirements, and data lifetime | Know every source that may still hold v1 |
| Rotate | Call `rotate`; inspect metadata and new encryptions | `latest_version` increments; new encrypts produce v2 |
| Compatibility | Test reading old and new ciphertexts using the real workload | Both v1 and v2 data decrypt |
| Transition | In batches: read v1 → `rewrap` → conditionally update DB | No lost updates and resumable after errors |
| Reconciliation | Audit remaining v1 records, queues, caches, backups, delayed write streams | No data requiring access still depends on v1 |
| Tighten policy | Raise `min_decryption_version` per approved change | v2 readable, v1 rejected as expected |

To avoid overwriting concurrent updates, the `rewrap` job can update using *compare-and-swap*:

```sql
-- old_ciphertext is the value read when starting to process the record.
UPDATE orders
SET encrypted_reference = :new_ciphertext
WHERE id = :id
  AND encrypted_reference = :old_ciphertext;
```

If the updated row count is **0**, another process may have modified the value; re-read the record and re-evaluate rather than blindly overwriting. If using transactions, define transaction boundaries and retry behavior suited to your database. Do not treat the `vault:v2:` prefix as sole proof of correctness: still verify decryption results and business integrity against controlled test data.

## 8. Easily Confused Failure Scenarios

| Symptom | Cause to Check | Handling Approach |
| --- | --- | --- |
| v1 ciphertexts fail after raising `min_decryption_version` | Config disallowed v1 decryption; rewrap job missed records | Re-inventory data sources, evaluate recovery options per ops policy |
| HTTP 403 received | Token/workload lacks policy on `decrypt`, `rewrap`, or `rotate` | Check capability on the exact path and workload auth mechanism |
| HTTP 400 on decrypt | Truncated/malformed ciphertext, wrong key, blocked version, or missing `context` for derived key | Verify input data, key, version threshold, and context |
| HTTP 404 received | Wrong mount path, wrong key name, or non-existent endpoint | Check mount configuration and corresponding path |
| `rewrap` succeeds but DB still holds v1 | Failed to persist new ciphertext or write failed | Check DB update step and retry logic |
| Network errors, 429, or 5xx | Vault overloaded, rate-limited, or transient outage | Bounded retry with backoff, record remaining failed records |
| Cannot read data in backups | Decryption threshold raised while snapshots still contain old versions | Plan restoration and retention policies before locking out old versions |

For observability, track Transit error rates per endpoint, latency, rewrap success/failure counts, ciphertext counts per version, and configuration change history. Use Vault audit logs according to security policy; **never write tokens, plaintext, or sensitive ciphertexts** to application logs. When seeing authentication/authorization errors, inspect token lifecycle and workload policies before concluding that encryption keys are corrupted.

## 9. Self-Verification via Hands-on Lab

With an isolated test Vault environment, run these steps sequentially:

1. Create key `orders`, encrypt plaintext A; keep ciphertext A at v1.
2. Rotate the key; encrypt plaintext B and confirm ciphertext B is at v2.
3. Decrypt A and B; compare each result with the original plaintext.
4. `rewrap` A; verify the new ciphertext is at v2 and decrypts to A.
5. Save the new ciphertext A into the test record, then set `min_decryption_version=2`.
6. Attempt to decrypt old ciphertext A (v1) to observe the error, while confirming rewrapped A and B (v2) remain readable.
7. Verify a token with only `encrypt/decrypt/rewrap` cannot call the `rotate` endpoint for the same key.

**Passing criteria:** data encrypted before rotation remains readable while old versions are allowed; after rewrap and raising the threshold, the application only needs the new ciphertext to keep reading historical data. This properly reflects Spring Vault's role: the application invokes cryptographic operations using granted permissions, while Vault manages keys and key versions.

## 10. Key Takeaways

- `rotate` adds a key version to encrypt new data; **it does not automatically modify old data**.
- Transit identifies which version to decrypt from the ciphertext; decryption success also depends on key version existence, `min_decryption_version`, key, and access permissions.
- `rewrap` upgrades old ciphertext to a newer version **without returning plaintext to the application**; the application must persist the result.
- Raise `min_decryption_version` only after proving all data still needing access has been fully transitioned, including auxiliary stores and backups that may require restoration.
- With Spring Vault, separate workload `encrypt/decrypt/rewrap` permissions from operational `rotate/config` permissions, while protecting sensitive content in transit and in logs.
