# Restricting Allowed Key Versions in Vault Transit

## 1. Context: Transit Keys Have Multiple Versions

In the **SPRING_VAULT** module, Java applications access HashiCorp Vault via `VaultTemplate` or `VaultTransitOperations` to encrypt, decrypt, and manage ciphertexts. The Transit secrets engine performs cryptographic operations on demand; applications typically **store ciphertexts in their own data systems** (databases, messages, or object storage), rather than asking Transit to store encrypted content on their behalf.

A Transit key can be **rotated** through versions `v1`, `v2`, `v3`, etc. The version is embedded in the returned ciphertext, typically formatted as:

~~~text
vault:v1:<encrypted-data>
vault:v2:<encrypted-data>
~~~

The `vault:vN:` prefix identifies the key version used to create the ciphertext and tells Vault which version to use during decryption. However, the fact that a **key version still exists** does not mean Vault **allows** using that version for every operation.

For example, a payment service used `transit/keys/payment-data` at version 1 for several months. After rotating to version 2, new data should be encrypted with `v2`, while older records still carry `vault:v1:...`. If version 1 decryption is disallowed before migrating historical data, the service will fail to read those records.

This lesson focuses on **restricting allowed key versions**, an aspect of Transit key lifecycle governance. This topic connects directly to workload authorization, `encrypt` / `decrypt` / `rewrap` operations, error monitoring, and integration testing with Java applications.

## 2. Two Version-Control Thresholds: Encryption and Decryption

Transit lets you configure minimum version thresholds per key via the key configuration API:

~~~http
POST /v1/transit/keys/:name/config
~~~

Here `transit` is an illustrative mount name; if the engine is mounted elsewhere, adjust the prefix accordingly.

| Config Field | Controls | Effect When Set to `2` |
|---|---|---|
| `min_encryption_version` | Lowest version allowed for **new encryptions** | Requests passing `key_version=1` for new encryption are rejected |
| `min_decryption_version` | Lowest version allowed to **decrypt ciphertext** | `vault:v1:...` ciphertexts cannot be decrypted through standard APIs |
| `latest_version` | Latest available key version (Vault-managed state, **not an arbitrary input threshold**) | When `latest_version=2`, default encryptions typically produce `vault:v2:...` |

Distinguish two behaviors:

- **Default encryption:** if the client does not specify a `key_version`, Transit selects the latest usable key version. After rotation, new default encryption requests move to the new version; `rotate` **does not automatically re-encrypt old ciphertexts**.
- **Specifying an old version:** some encryption requests explicitly supply `key_version`. `min_encryption_version` acts as a guardrail preventing workloads from continuing to create new data with overly old versions.

When the decryption threshold rises, ciphertexts carrying a version below the threshold **are no longer accepted by the decrypt API**, even though the ciphertext still exists in the database. This change directly impacts historical data availability.

Do not assume that raising `min_decryption_version` automatically deletes all old key material, or that lowering the threshold guarantees data recovery. Recoverability depends on whether Vault still retains key material or whether it was trimmed/deleted, backups, and related configurations and permissions. Production operations must treat raising the decryption threshold as a high-risk change with an explicit recovery plan.

## 3. Key Lifecycle Example: v1 → v2

Assume key `orders-key` on mount `transit` created two ciphertexts before rotation:

~~~text
C1 = vault:v1:...   # Record A
C2 = vault:v1:...   # Record B
~~~

After rotating to `v2`, to keep the application operating reliably, operators must distinguish three stages:

| Stage | `latest_version` | `min_encryption_version` | `min_decryption_version` | Key Behavior |
|---|---:|---:|---:|---|
| Before rotate | 1 | 1 | 1 | Encrypt and decrypt using `v1` |
| After rotate, during transition window | 2 | 2 | 1 | New encryptions must use `v2`+; `v1` ciphertexts remain decryptable and rewrappable |
| After transition completes | 2 | 2 | 2 | New encryptions use `v2`; decrypting `v1` ciphertexts is rejected |

These are **explicitly configured illustrative values**, not a guarantee of defaults across all Vault versions.

Setting `min_encryption_version=2` before raising the decryption threshold stops clients from continuing to create new ciphertexts with `v1`. Keeping `min_decryption_version=1` during the transition gives you a window to read or **rewrap** all old data.

~~~mermaid
flowchart TD
    A["Key v1: old ciphertexts use v1"] --> B["Rotate: latest_version = 2"]
    B --> C["Set min_encryption_version = 2"]
    C --> D["Keep min_decryption_version = 1"]
    D --> E["Rewrap v1 ciphertexts to v2"]
    E --> F{"Checked all historical data, replicas, and consumers?"}
    F -->|Not yet| E
    F -->|Complete| G["Raise min_decryption_version = 2"]
    G --> H["v2 ciphertexts decrypt; v1 is rejected"]
~~~

**Principle:** Never raise the decryption threshold before ensuring all ciphertexts still needed have been migrated to an allowed version. Even if the main application currently reads only recent records, batch jobs, backups, old queues, or another consumer may still depend on `v1` ciphertexts.

## 4. How Does Rewrap Differ from Decrypt Then Encrypt?

Transit provides the **rewrap** operation to create new ciphertext from old ciphertext using the current key version **without returning plaintext to the application**:

~~~http
POST /v1/transit/rewrap/:name
Content-Type: application/json

{
  "ciphertext": "vault:v1:..."
}
~~~

When the key has rotated to `v2` and source version `v1` is still allowed for decryption, the response looks like:

~~~json
{
  "data": {
    "ciphertext": "vault:v2:..."
  }
}
~~~

The string after `vault:v2:` is an illustrative output; never guess or manually craft real ciphertexts.

Comparison:

| Migration Approach | Does Plaintext Pass Through App? | Purpose | Notes |
|---|---|---|---|
| `decrypt` then `encrypt` | Yes | When the app needs to reprocess plaintext content | Increases plaintext exposure surface and processing steps |
| `rewrap` | Not returned to client | Upgrading ciphertext to a new key version | Still requires rewrap permission and ability to decrypt the source ciphertext version |
| `rotate` | No | Creating a new key version | **Does not** alter stored ciphertexts |

An important precondition: to rewrap a `vault:v1:...` ciphertext, version `v1` must still be accepted as a source. If `min_decryption_version=2` has already been set, rewrapping a `v1` source ciphertext will normally fail too; rewrap cannot be treated as a bypass around the decryption threshold.

For derived keys or cryptographic setups requiring `context`, `encrypt`, `decrypt`, and `rewrap` requests must supply the matching context. Missing or wrong context can fail requests even when version numbers are valid.

## 5. Configuration Walkthrough with Vault CLI

The example assumes Vault is running, the Transit engine is mounted at `transit/`, and the operator has admin permissions for the key in a **test environment**. Commands below use the illustrative key `orders-key`.

### Step 1: Create the Key and Generate Version 1 Ciphertext

~~~bash
# Run once if the key does not exist yet.
vault write -f transit/keys/orders-key

# Inspect key metadata.
vault read transit/keys/orders-key

# "invoice-123" represented in Base64.
vault write transit/encrypt/orders-key plaintext=aW52b2ljZS0xMjM=
~~~

Record the actual `data.ciphertext` returned by Vault, e.g. starting with `vault:v1:`. You must use the **real Vault-generated ciphertext** in subsequent steps rather than placeholder strings.

### Step 2: Rotate and Block Encryption with Older Versions

~~~bash
# Rotate key from v1 to v2.
vault write -f transit/keys/orders-key/rotate

# During transition window: allow encryption only from v2+,
# while still allowing decryption of v1 data.
vault write transit/keys/orders-key/config \
  min_encryption_version=2 \
  min_decryption_version=1

vault read transit/keys/orders-key
~~~

After this step, `latest_version` should reflect the newly rotated version. Verify actual thresholds with `vault read`, because a successful config write is only part of verification.

Test the behavior:

~~~bash
# Without specifying version: encrypts using latest version.
vault write transit/encrypt/orders-key plaintext=aW52b2ljZS0xMjM=

# Attempting to force v1: must be rejected by encryption threshold.
vault write transit/encrypt/orders-key \
  plaintext=aW52b2ljZS0xMjM= key_version=1
~~~

### Step 3: Rewrap All Old Data

~~~bash
# Replace <ACTUAL_V1_CIPHERTEXT> with the value received from Vault.
vault write transit/rewrap/orders-key \
  ciphertext="<ACTUAL_V1_CIPHERTEXT>"
~~~

Persist the new `data.ciphertext` back to the matching database record after verifying the output and safe update mechanism. Never overwrite a record with an illustrative ciphertext or a string containing ellipses.

For large systems, process in resumable batches tracking versions and progress, updating atomically or using optimistic locking. Pay particular attention to records updated concurrently by the application. After each batch, verify data now uses `vault:v2:` and still decrypts.

### Step 4: Raise Decryption Threshold After Verification

~~~bash
# Run ONLY once all retained data has been fully rewrapped.
vault write transit/keys/orders-key/config min_decryption_version=2

vault read transit/keys/orders-key
~~~

Verify both directions:

- `decrypt` with a `vault:v1:...` source ciphertext must be rejected.
- `decrypt` with the new `vault:v2:...` ciphertext must succeed when the token has the right permissions and context.

CLI commands illustrating both checks:

~~~bash
vault write transit/decrypt/orders-key \
  ciphertext="<ACTUAL_V1_CIPHERTEXT>"

vault write transit/decrypt/orders-key \
  ciphertext="<V2_CIPHERTEXT_AFTER_REWRAP>"
~~~

The `plaintext` returned by `decrypt` is Base64; decode back to the original string only where genuinely needed and never print sensitive data to application logs.

## 6. Spring Vault Example: Calling via VaultTemplate

In Java, `VaultTemplate` can call Transit endpoints at the corresponding Vault path. The sample below shows the **data path**: encrypt, decrypt, and rewrap. Changing version thresholds belongs in a separate administrative flow.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class OrderTransitService {

    private static final String KEY = "orders-key";
    private final VaultTemplate vault;

    public OrderTransitService(VaultTemplate vault) {
        this.vault = Objects.requireNonNull(vault);
    }

    public String encrypt(String plaintext) {
        String encoded = Base64.getEncoder().encodeToString(
            plaintext.getBytes(StandardCharsets.UTF_8)
        );
        VaultResponse result = vault.write(
            "transit/encrypt/" + KEY,
            Map.of("plaintext", encoded)
        );
        return field(result, "ciphertext");
    }

    public String rewrap(String oldCiphertext) {
        VaultResponse result = vault.write(
            "transit/rewrap/" + KEY,
            Map.of("ciphertext", oldCiphertext)
        );
        return field(result, "ciphertext");
    }

    public String decrypt(String ciphertext) {
        VaultResponse result = vault.write(
            "transit/decrypt/" + KEY,
            Map.of("ciphertext", ciphertext)
        );
        byte[] decoded = Base64.getDecoder().decode(
            field(result, "plaintext")
        );
        return new String(decoded, StandardCharsets.UTF_8);
    }

    private static String field(VaultResponse response, String name) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Transit response data");
        }
        Object value = response.getData().get(name);
        if (!(value instanceof String)) {
            throw new IllegalStateException("Missing Transit field: " + name);
        }
        return (String) value;
    }
}
~~~

Explanation:

1. `encrypt` Base64-encodes input per Transit's contract. Output is Vault-provided ciphertext prefixed with `vault:vN:`.
2. `rewrap` takes ciphertext and returns new-version ciphertext without requiring the application to decrypt plaintext during migration.
3. `decrypt` takes ciphertext and Base64-decodes the returned `plaintext` field.
4. The example uses direct request/response calls via `VaultTemplate` to make the API explicit. Applications can use Spring Vault's `VaultTransitOperations` for higher-level operations when appropriate.
5. Do not write logic to **force** a version by editing the `vault:vN:` prefix. Version is part of Vault-authenticated ciphertext format and must be managed using proper APIs.

The code above omits full input validation, retry policies, network error handling, and sensitive-data governance; this example focuses on version mechanics. In production, avoid passing plaintext through logs, exceptions, and telemetry; test timeouts, blocked versions, and token rotation as well.

## 7. Authorization: Workloads and Operators Have Distinct Roles

Managing key versions requires broader permissions than routine encryption. A Java application whose job is encryption/decryption does not need permission to adjust `min_decryption_version` or rotate keys.

**Example policy for regular applications:**

~~~hcl
# transit-workload.hcl
path "transit/encrypt/orders-key" {
  capabilities = ["update"]
}

path "transit/decrypt/orders-key" {
  capabilities = ["update"]
}

# Grant only to ciphertext migration jobs requiring rewrap.
path "transit/rewrap/orders-key" {
  capabilities = ["update"]
}
~~~

**Example policy for the key operations team:**

~~~hcl
# transit-operator.hcl
path "transit/keys/orders-key" {
  capabilities = ["read"]
}

path "transit/keys/orders-key/rotate" {
  capabilities = ["update"]
}

path "transit/keys/orders-key/config" {
  capabilities = ["update"]
}
~~~

These two policies illustrate independent roles; in production, assign capabilities matching each workload and operational workflow. `update` on `transit/keys/orders-key/config` can alter other sensitive key parameters, so protect it strictly. If workloads authenticate via Kubernetes auth or AppRole, bind the matching role to the exact required policy.

A key version blocked by a threshold is a **Transit rule**, not a missing per-version ACL capability. You cannot fix a `decrypt vault:v1` failure merely by adding `update` on `transit/decrypt/orders-key` while `min_decryption_version` is `2`.

Tokens must also remain valid in TTL/renewal and target the right Vault namespace. When requests are rejected, distinguish **403 due to token/policy** from **request errors due to disallowed key version**; never modify policies solely based on a generic error message string.

## 8. Designing Safe Transitions in Real Applications

For a system where multiple services share a Transit key, changing version limits should be orchestrated as a data migration.

**Preparation phase**

- Inventory ciphertext locations: databases, object storage, queues, caches, snapshots, and backups still needing reads.
- Identify the key and mount for each data category; do not confuse Transit keys with encryption keys outside Vault.
- Check active `latest_version`, `min_encryption_version`, and `min_decryption_version`; assess multi-consumer shared key usage.
- Verify whether clients use default APIs or pass fixed `key_version`; if a legacy client hardcodes `v1`, update it before blocking `v1` encryption.
- Plan error handling and data protection if the migration job stops partway through.

**Transition phase**

1. Rotate to get a new version and set the encryption threshold to block writing more data with old versions.
2. Keep old-version reads enabled during the transition window so consumers continue accessing data.
3. Rewrap old ciphertexts and persist results safely; track unmigrated record counts.
4. Re-check historical data sources and slow or asynchronous jobs.
5. Raise the decryption threshold only after proving active data no longer depends on the old version.
6. Test consumers after the change; monitor decryption errors and maintain an incident rollback procedure.

**Completion phase**

- Record key, key version, change timestamp, approver, and verification evidence.
- Confirm no component still creates old-version ciphertexts or retains unmigrated old data.
- Review retention policies and retire old key-version material via a separate workflow with independent risk review.

Do not treat raising `min_decryption_version` as an automatic "cleanup" step on every rotation. You may need to preserve decryption capability for older versions across multiple operational cycles to satisfy data retention and recovery time requirements.

## 9. Integration Testing: Version Boundaries Must Be Proven

A meaningful test should use a test Vault instance, a restricted token matching real workloads, and a dedicated key for the test suite. Never use a root token to prove runtime ACLs.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Default encrypt after rotate | `latest_version=2` | New ciphertext carries `vault:v2:` prefix |
| Encrypt forcing old version | `min_encryption_version=2`, request `key_version=1` | Request rejected |
| Decrypt v1 during transition window | `min_decryption_version=1`, valid `vault:v1:...` ciphertext | Decryption succeeds |
| Rewrap v1 → v2 | Has rewrap permission; v1 still allowed as source | New ciphertext has `vault:v2:` prefix and decrypts to original content |
| Decrypt v1 after threshold lock | `min_decryption_version=2` | Request rejected |
| Decrypt v2 after threshold lock | `min_decryption_version=2` | Decryption succeeds |
| Workload tries modifying key config | Token only has `encrypt`/`decrypt` permissions | Rejected by ACL |
| Access with expired token | Token revoked or TTL expired | Authentication fails; must not be misclassified as version error |

To verify real configuration, read key metadata from Vault using an **operator identity**, then run encryption and decryption operations using a **workload identity**. Tests must verify ciphertext version **and decrypted plaintext content**, not just HTTP status codes.

With Spring Boot, configure integration tests against an ephemeral Vault instance, enable Transit once during setup, create keys, and rotate at controlled checkpoints. Isolate key namespaces/test keys so tests do not interfere with each other. A complete test suite must prove both directions: allowed versions work, while blocked versions are rejected.

Note: test assertions should verify error types based on **actual API context and responses**; HTTP status codes and Spring Vault exceptions can depend on auth state, request structure, and library version.

## 10. Common Pitfalls When Setting Version Limits

| Symptom | Common Cause | Handling Approach |
|---|---|---|
| Old ciphertexts suddenly fail to decrypt | Raised `min_decryption_version` before rewrapping data | Check source version; evaluate recovery options using key material, backups, and approved procedures |
| Rotate succeeded yet DB still contains `vault:v1:` | Rotate only creates a new key version | Run rewrap migration for stored ciphertexts |
| Encrypt specifying `key_version=1` fails | `min_encryption_version` is already higher than 1 | Drop forced old-version parameter or upgrade client to valid version |
| Rewrapping v1 source ciphertext fails | v1 already below decrypt threshold, wrong context, or missing permission | Check threshold, context, and ACL for that exact request |
| Only a subset of services report errors | Legacy consumer passes fixed version, uses different token, or reads unmigrated records | Check each pipeline and data version; avoid generalizing from one healthy service |
| Seeing 403 error from Spring Vault | Invalid token, missing policy, wrong namespace, or expired token | Check workload identity, capabilities, and TTL; distinguish from version rules |
| Ciphertext is `vault:v2:` yet decrypt fails | Wrong key/mount, wrong context, or corrupted ciphertext | Check key metadata, inputs, and proper API; never manually edit version prefix |

Two especially dangerous misconceptions:

**Misconception 1: "Rotate means all old data is now protected under the new key."** Rotate only affects the version used for new operations. Stored ciphertexts retain old versions until rewrapped or re-encrypted.

**Misconception 2: "We can raise the decrypt threshold immediately because the application was upgraded."** An upgraded application version does not prove all old data has been migrated. You must gather counts and verify **actual stored data**, including replicas and consumers.

## 11. Operational Checklist and Review Questions

Before modifying key version thresholds:

- [ ] Identified the exact Vault namespace, Transit mount, key name, and operating token.
- [ ] Re-read `latest_version`, `min_encryption_version`, and `min_decryption_version`.
- [ ] Identified ciphertext stores, historical datasets, and consumers still needing decryption.
- [ ] Rotated and blocked **new encryptions** with older versions when aligned with rollout plan.
- [ ] Rewrapped ciphertexts still needing reads while the source version remains allowed.
- [ ] Verified data after rewrap still decrypts to exact original content.
- [ ] Tested both permitted version behavior and expected rejection of blocked versions.
- [ ] Changed `min_decryption_version` only after verifying migration completion.
- [ ] Restricted `config`/`rotate` admin ACLs and monitored post-deployment errors.

Answer these three questions to check your understanding:

1. Why is setting `min_encryption_version=2` while keeping `min_decryption_version=1` a sensible configuration during a transition period?
2. When `latest_version=3`, why can the database still contain `vault:v1:...` ciphertexts?
3. If `min_decryption_version=2` and a user requests reading a `vault:v1:...` record, is granting additional `transit/decrypt/*` permissions enough to resolve the error?

## 12. Summary

In Transit, version limits define **which key versions remain permitted for new operations and historical data**. `min_encryption_version` prevents creating new ciphertexts with versions below the threshold; `min_decryption_version` blocks decrypting ciphertexts below the threshold. `latest_version` advances on rotation, whereas historical ciphertexts only change when rewrapped or re-encrypted.

For Java applications using Spring Vault, the safe operational sequence is **rotate → block old-version encryption → rewrap historical data → verify → raise decryption threshold**. Combining this sequence with workload authentication, least-privilege ACLs, error monitoring, and integration tests minimizes the risk of losing data access during key lifecycle upgrades.
