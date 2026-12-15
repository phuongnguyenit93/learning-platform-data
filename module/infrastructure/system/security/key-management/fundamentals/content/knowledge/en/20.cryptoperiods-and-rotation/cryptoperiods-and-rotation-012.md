# Retaining Old Keys to Decrypt Legacy Data

> **Chapter:** Cryptoperiods and rotation  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. Why Retain Old Keys After Rotation?

In a system that encrypts data, **rotating the key used for new data does not automatically move older ciphertexts to the new key**. Whatever key material encrypted a ciphertext, decryption—directly or across wrapping layers—still requires **that exact key material and cryptographic context**.

**Retaining old keys to decrypt legacy data** is a lifecycle strategy where old key versions **stop being selected to protect new data**, yet remain **safely retained, narrowly authorized, and monitored** to read previously encrypted data. Depending on key class, the historical operation may be **Decrypt**, **Unwrap**, **Verify**, or an equivalent operation; those operations must not be conflated.

Example: an invoicing service encrypts 2 million records using **DEKs** protected by **KEK** `billing-kek/v4`. On 2027-03-01, the system cuts over to `billing-kek/v5` to wrap new DEKs. Existing records still carry `wrappedDek` under `v4`. Deleting `v4` immediately without rewrapping can render the app **unable to unwrap the DEK** and therefore **unable to decrypt the records**, even while ciphertexts and database backups remain intact.

Conversely, keeping old keys **forever with broad Encrypt/Decrypt access across every service** enlarges misuse risk and largely defeats rotation. The proper goal is **maintaining authorized readability during a governed period**, while **blocking new usage, narrowing privileges, inventorying dependencies, and planning retirement**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **originator-usage period** and **recipient-usage period** within a cryptoperiod.
- Design an **old-key decrypt-only/unwrap-only policy**, understanding the difference between application policy and real KMS/HSM key states.
- Persist **key ID/version**, algorithm, nonce/tag, AAD, and wrapped DEK to route accurately to historical keys.
- Compare **controlled old-key retention** versus **migrating data to new keys**; distinguish **rewrap** from **re-encrypt**.
- Audit dependencies across **databases, backups, snapshots, CDC, archives, and DR** before retiring/destroying keys.
- Handle **key compromise, KMS outages, revoked keys, expired recipient periods, and tenant authorization**.
- Apply a **Java 17** example, diagrams, checklists, and self-check questions.

## 2. Two Usage Periods of a Key Version

A **cryptoperiod** defines the span during which a key may be used for specific operations. Common lifecycle partitioning distinguishes:

1. **Originator-usage period:** permission to use the key to **create new cryptographic protection**, such as new Encrypt, Wrap, MAC generation, or Sign.
2. **Recipient-usage period:** permission to use the key to **process previously protected information**, such as Decrypt, Unwrap, or Verify when policy and key class permit.

Example for KEK `orders-kek/v4`:

| Illustrative UTC milestone | Business state | `WRAP_NEW` | `UNWRAP_OLD` |
| --- | --- | --- | --- |
| Before 2026-12-01 | PRE_ACTIVE | Forbidden | Forbidden |
| 2026-12-01 – before 2027-03-01 | ACTIVE | Allowed per IAM and usage limits | Allowed per IAM |
| 2027-03-01 – before 2027-09-01 | RETIRED_FOR_NEW_USE | **Forbidden** | Permitted under controls |
| From 2027-09-01 | OLD_USE_ENDED | Forbidden | Forbidden absent approved exception workflow |
| Any time confirmed compromised | COMPROMISED | Forbidden | Never auto-allowed |

Dates are **design illustrations**, not a mandate that "KEKs must rotate every 90 days." Real timelines must account for algorithms, volume, data retention obligations, risk, and organizational policy.

### 2.1. Half-Open Time Intervals

An easily testable convention:

\[
\operatorname{newUseAllowed}(t) \Rightarrow
  activationAt \le t < newUseUntil
\]

\[
\operatorname{oldUseAllowed}(t) \Rightarrow
  activationAt \le t < oldUseUntil
\]

The \(\Rightarrow\) arrow stresses **this is only a necessary time condition**, not sufficient to authorize execution. You must still check **key state, principal privileges, tenant/resource scope, operation, provider state, cryptographic usage limits, and compromise status**.

At exact `newUseUntil`, the old key is **forbidden for new encrypt/wrap operations**. At exact `oldUseUntil`, legacy usage is blocked by rule absent an approved override decision.

### 2.2. Why Does `createdAt` Differ from `activationAt`?

A KEK may be generated ahead of rollout and held inside KMS/HSM in **PRE_ACTIVE** state to validate permissions and restore readiness. It must not start protecting production writes merely because key bytes exist.

**Never compute cryptoperiods mechanically as `createdAt + 90 days`** when policy counts from `activationAt` or another lifecycle milestone.

### 2.3. End of New-Use Differs from Key Destruction

**Retirement** can merely stop new `Encrypt/Wrap/Sign` operations. **Destruction** eliminates key material per provider semantics, potentially irreversibly. **Revocation** withdraws authority or trust due to an incident or policy decision. These three actions are **not synonymous**.

## 3. Diagram: Retaining Old Keys While Rotating Primary Key

~~~mermaid
flowchart TD
    Owner[Key owner approves cryptoperiod/rotation] --> NewKey[Create KEK v5 in KMS/HSM]
    NewKey --> Prepare[PRE_ACTIVE: IAM + backup/DR + canary]
    Prepare --> Cutover[Switch primary for WRAP_NEW to v5]
    Cutover --> NewWrite[New ciphertext: DEK wrapped under v5]
    Cutover --> OldRead[Old ciphertext: wrapped DEK under v4]
    OldRead --> OldPolicy[Check read permission + UNWRAP_OLD v4]
    OldPolicy --> OldKek[KEK v4 retained in protected boundary]
    OldKek --> DecryptOld[Unwrap DEK + AEAD Decrypt legacy data]
    OldRead --> Migration[Background rewrap/re-encrypt where appropriate]
    Migration --> Backup[Scan backups/archives/DR and test restores]
    Backup --> Ready{v4 dependencies remain?}
    Ready -->|Yes| OldPolicy
    Ready -->|No| Retire[Close old use and destroy with approval]
~~~

**Not every system keeps `v4` online.** Some move older keys into controlled archival/recovery custody, granting unwrap rights strictly for migration or DR. The choice depends on historical read SLAs, risk posture, and exact KMS/HSM capabilities.

### 3.1. Primary Key Differs from Old Key Versions

An alias like `current` or `primary` typically serves to **select material for new writes**. It does not identify how to unlock every historical ciphertext. When the alias moves from `v4` to `v5`, a record carrying `wrappedDek` under `v4` must still route to `v4` or use a provider ciphertext blob with internal version binding per vendor design.

### 3.2. Can You Retain Old Keys for Decryption Without Allowing New Encryption?

**Yes, when architecture and authorization enforce it.** At the application/key-broker layer, write paths can forbid selecting `v4` while read paths resolve the exact key version from the ciphertext. However, this **does not automatically block direct KMS API calls**. Inspect IAM, grants, and provider-specific operation controls, narrow principals, and monitor bypass attempts.

### 3.3. Never Assume KMS `Disabled` Equals `DecryptOnly`

In many KMS services, marking a key **Disabled** blocks both `Encrypt` and `Decrypt` (or `Wrap` and `Unwrap`). **Inventory state `RETIRED_FOR_NEW_USE` is not equivalent to provider state `Disabled`**. If old data still requires decryption, align policy enforcement with **actual provider APIs and key states**.

## 4. Key Classes That May Require Legacy Retention

| Key class | Historical data/artifacts | Historical operation potentially needed | Checks required |
| --- | --- | --- | --- |
| **Symmetric DEK** | Record/file ciphertext | `DECRYPT_OLD` | Exact DEK, AEAD tag, nonce/AAD, usage limits |
| **KEK / wrapping key** | Wrapped DEKs, backup key objects | `UNWRAP_OLD` | Wrapped blob, exact KEK version, provider, permissions |
| **Private asymmetric decryption key** | Data or DEKs encrypted to old public key | `DECRYPT_OLD` | Key transport scheme, certificate/key binding, custody |
| **Private signing key** | Old signatures | Private key **unneeded** to verify; can retire/destroy after policy review | Public key/certificate/trust validation history |
| **Public verification key** | Old digital signatures / JWTs | `VERIFY_OLD` | `kid`, certificate/issuer/audience/revocation, timestamps |
| **Authentication HMAC/PSK** | Legacy MACs/tokens or protocol messages | `VERIFY_OLD` / protocol-specific use | Token TTL, anti-replay, key ID, compromise state |
| **Session traffic key** | Active session packets | Decrypt for matching session/epoch | Protocol bounds, sequence/rekey, no arbitrary archiving |

**The lesson title says "decrypt legacy data" in a business sense**, whereas exact cryptography depends on key class: for KEKs it means **unwrap DEK**, and for signatures it means **verify with the public key** rather than "decrypting signatures with a private key."

### 4.1. Old DEKs and Old KEKs Have Separate Lifecycles

A DEK `D1` might encrypt one record once and never encrypt again. When KEK `K4` reaches new-use expiration, the system can **rewrap `D1` under KEK `K5`** without altering `D1` or data ciphertext. Once every dependent wrapped DEK, backup, and archive is updated, `K4` no longer needs to stay online.

### 4.2. Key Material May Exist Outside KMS

If raw DEKs/KEKs were ever exported, logged, captured in heap dumps, stored in VM backups, or shared with recipients, deleting a key version inside KMS **does not claw back those copies**. Cryptographic erasure and compromise assessments must cover the full data lineage.

## 5. Legacy Data Must Carry Sufficient Key-Routing Metadata

Ciphertexts meant to remain decryptable for years require an **envelope format** or external metadata identifying the exact material and cipher. Never store only a mutable `activeKey` label while omitting version information.

### 5.1. Example Record Schema

~~~json
{
  "formatVersion": 2,
  "tenantId": "tenant-42",
  "recordId": "invoice-000812",
  "dataAlgorithm": "AES-256-GCM",
  "nonceB64": "<12-byte-nonce-encoded>",
  "ciphertextAndTagB64": "<ciphertext-and-authentication-tag>",
  "keyScope": "PER_RECORD",
  "wrappedDekB64": "<wrapped-dek>",
  "wrappingMechanism": "KMS_PROVIDER_BLOB",
  "kekKeyId": "billing-kek",
  "kekVersion": "v4",
  "kekProviderRef": "kms://example/billing-kek/v4",
  "aadContextVersion": 1,
  "recordRevision": 7,
  "encryptedAt": "2026-12-21T06:00:00Z"
}
~~~

This is **illustrative JSON**; `kms://example/...` and bracketed strings are placeholders, **not real decryptable data**. Real KMS providers may embed version metadata inside opaque ciphertext blobs; verify provider semantics to ensure blobs still unwrap under older keys.

| Field | Why is it required? |
| --- | --- |
| `formatVersion` | Selects approved legacy decoder |
| `dataAlgorithm` | Enforces exact AEAD/mode and blocks downgrade |
| `nonce`, `tag` | Verifies integrity and decrypts AES-GCM |
| `wrappedDek` | Recovers DEK from KEK layer |
| `kekKeyId/version` | Routes directly to **exact historical KEK material** |
| `tenantId/recordId` | Binds AAD context and resource authorization |
| `aadContextVersion` | Reconstructs exact historical AAD bytes |
| `recordRevision` | Guards update concurrency (does not stop crypto rollback alone) |

### 5.2. Metadata May Not Be Fully Trustworthy

Databases, queues, and object stores can be tampered with. Never trust `tenantId`, `keyVersion`, or `algorithm` from untrusted rows blindly while skipping policy. Applications must:

- Obtain **tenant/resource identity** from trusted authorization sources and verify against the record.
- Permit only **approved algorithms, profiles, and format versions**.
- Verify the key reference belongs to the right tenant and purpose.
- Reconstruct **exact AAD bytes** used during encryption, then verify the tag.
- Never iterate across arbitrary KEKs or ciphers on unwrap error just to "find one that unlocks."

### 5.3. Does AAD Change When Moving a Record?

If AAD binds `tenantId` and `recordId`, changing either field without touching ciphertext/tag breaks **authentication**. Transferring tenants or renaming record IDs normally requires **authorized re-encryption under the new context**; rewrapping the DEK under another KEK alone will not fix data AAD.

### 5.4. Integrity Alone Does Not Prevent Whole-Record Rollback

AEAD detects byte-level tampering, yet an attacker replacing an **entire record with a previously valid older version carrying matching AAD** still passes tag verification. When anti-rollback is required, enforce **monotonic counters, revisions, or immutable logs outside attacker write scope**, rather than relying solely on a `recordRevision` column inside the same mutable DB.

## 6. Legacy Data Read Flow After Rotation

~~~mermaid
sequenceDiagram
    participant Caller as Caller
    participant App as Data service
    participant Auth as Resource/IAM policy
    participant DB as Database
    participant Broker as Cryptoperiod + key broker
    participant KMS as KMS/HSM
    Caller->>App: Read invoice belonging to tenant A
    App->>Auth: Verify caller, tenant, record, purpose
    Auth-->>App: Permit / deny
    App->>DB: SELECT tenant + record ID
    DB-->>App: Ciphertext + nonce/tag + wrapped DEK + KEK v4
    App->>Broker: Request UNWRAP_OLD v4, verified context
    Broker->>Broker: State, oldUseUntil, IAM, owner/purpose, usage
    Broker->>KMS: Unwrap using exact key version and policy
    KMS-->>Broker: Ephemeral DEK or protected operation
    Broker-->>App: DEK/operation result per approved API
    App->>App: AEAD decrypt + verify tag/AAD
    App-->>Caller: Only authorized plaintext
~~~

### 6.1. Authorize Before Decrypting

**KMS permitting an unwrap does not authorize a user to read data.** A service granted broad DEK `Unwrap` rights must never unwrap arbitrary client-submitted blobs as an oracle. Before invoking KMS, enforce **caller → tenant → record → purpose/field**.

### 6.2. Route by Key Version, Not Current Alias

Readers must use `kekVersion=v4` from the validated record rather than substituting alias `current=v5`. If that version is missing or revoked, fail cleanly under controls rather than falling back to plaintext files or raw KEKs.

### 6.3. Separate Legacy Errors from Authorization Errors

Errors such as **missing key version, disabled KMS key, expired old-use period, bad AEAD tag, and unauthorized caller** must be classified distinctly in audit/monitoring logs. External callers should not receive detailed internal error breakdowns that act as a **key-ID or cross-tenant oracle**.

### 6.4. Minimize Raw DEK Lifetime in Memory

When KMS returns a plaintext DEK, it briefly resides in application RAM. Scope usage narrowly, never write it to distributed caches, logs, or crash reports, perform best-effort zeroization, and minimize TTLs. **Because full erasure of `SecretKey` copies in Java heaps or native providers cannot be guaranteed**, memory residency belongs in your threat model.

## 7. How Are Old Keys Held in KMS/HSM?

Multiple architectures exist; there is no single universal "old-decrypt-only" key state across vendors.

| Option | How it works | Trade-offs / limits |
| --- | --- | --- |
| **Keep old key version active in provider; deny new-use in broker** | Readers unwrap history; writers always select new version | Direct provider credentials can bypass broker unless IAM blocks them |
| **Operation-scoped provider grants/policies** | Separate new `Wrap` from legacy `Unwrap` permissions where API allows | Vendor semantics vary; misconfiguration can block everything or over-grant |
| **Dedicated read/migration principal** | Only reader or migration roles can call old keys | Compromised principal risk; requires tight scope, TTLs, and monitoring |
| **Controlled archival/recovery path** | Old key restored only for rare historical/DR requests | Latency and availability overhead; restore/quorum drills needed |
| **Full rewrap of DEKs to new KEK** | Eliminates dependency on old KEK while DEKs stay trusted | Must cover backups/archives, concurrency, and data integrity |
| **Re-encrypt under new DEK** | Removes old DEK dependency from active data | I/O and CPU cost, transient plaintext, strict migration controls |

### 7.1. Provider State Is Not Policy State

A KMS may offer `Enabled`, `Disabled`, and `PendingDeletion` while lacking **`RETIRED_BUT_DECRYPT_ONLY`**. If disabling a key blocks every crypto call, the business cannot read legacy data simply because an inventory database holds `allowDecryptOld=true`.

**Test against real staging providers:** can the old key in its planned state still unwrap? Which principals can call Wrap? Who is permitted to re-enable `Encrypt` permissions or alter key policies?

### 7.2. Non-Extractable KMS/HSM Keys Still Carry API Risk

A KEK that never exports raw bytes can still be abused via `Decrypt/Unwrap` APIs if a service principal is compromised. Retaining an old key retains **sensitive cryptographic capability**, requiring least-privilege IAM, tenant/purpose checks, quotas, auditing, and incident response.

### 7.3. Archived Does Not Mean Deleted

If an old KEK moves into protected archive/backup custody, the organization must track **recoverability, custody, recovery approvals, retention, and effective exposure**. Never log `DESTROYED` in inventory when state is merely `ARCHIVED` or `DISABLED`.

## 8. "Decrypt-Only" Is Not an Unconditional Pass

In this lesson, **Decrypt-only** is a business policy label: prohibit new cryptographic creation with an old key, allowing historical operations only when **key version, caller privilege, data scope, time window, and provider state all align**.

### 8.1. Operation Matrix

| Business key state | New Encrypt/Wrap | Historical Decrypt/Unwrap | Export raw key | Destroy |
| --- | --- | --- | --- | --- |
| PRE_ACTIVE | Deny | Deny | Per policy; usually deny | Authorized workflow only |
| ACTIVE | May allow | May allow | Never inferred from ACTIVE | Sensitive workflow only |
| RETIRED_FOR_NEW_USE | **Deny** | Permitted until `oldUseUntil` | **No**; retired | After dependency preflight |
| SUSPENDED | Deny | Usually denied/pending review | Deny | Never auto-destroy mid-incident |
| COMPROMISED/REVOKED | Deny | **Never auto-permitted** | Deny | Per incident/recovery runbook |
| DESTROYED | Impossible | Impossible | Impossible | Finalized |

**This matrix is an illustrative policy**, not a unified vendor standard. Assess backup/recovery impact when `COMPROMISED`, since incident response often isolates the key first before deciding how to process affected data.

### 8.2. Why Forbid Writers from Selecting Old Key Versions?

If clients can pass `kekVersion=v4` in write requests, a buggy writer or attacker can keep creating **new ciphertexts wrapped under expired originator keys**. Write paths must pick the active key from a **trusted primary-key registry/broker** and reject old versions rather than honoring caller-supplied aliases or key IDs.

### 8.3. Why Forbid Readers from Trying Every Old Key?

Readers should access only the **exact key/version required by the ciphertext** within the authorized tenant and resource. Never loop through all historical versions returning the first decryption that passes, which causes cross-tenant access, key confusion, and excessive KMS traffic.

## 9. How Long Should Old Keys Be Retained?

No universal retention duration fits all data. Balance **data retention, historical access frequency, risk exposure, migration capacity, backup lifecycles, and legal holds**.

### 9.1. Questions Governing `oldUseUntil`

1. How many ciphertexts/wrapped DEKs still rely on this key?
2. Is data read daily, rarely, or strictly during investigations/DR?
3. Do backups, snapshots, and archives outlive the primary database?
4. Can DEKs be **rewrapped** or data **re-encrypted** prior to that deadline?
5. Are **legal holds, retention mandates**, or historical signature verification active?
6. Are there signs of key compromise, or algorithm/provider deprecation?
7. What are the operational cost and security risk of extending `Unwrap/Decrypt` capability?

### 9.2. Key Lifetime Differs from Data Lifetime

Records might be retained for **7 years**, while policy caps a KEK's **new-Wrap window at a few months**. By rewrapping DEKs periodically, old data stays readable through newer KEKs without keeping every historical KEK online for 7 years.

### 9.3. Never Extend `oldUseUntil` Indefinitely on Autopilot

If migration lags behind schedule, do not silently push out the date as business-as-usual. Report **backlog, root cause, owner sign-off, exception expiry, risk acceptance, and audit logs**. For a compromised key, calendar extensions **never legitimize continued normal usage**.

## 10. KEK Rotation: Keeping Legacy Data Readable via Rewrap

When a **KEK** rotates on schedule while **DEKs stay uncompromised**, rewrapping cleanly drops old KEK dependencies **without re-encrypting bulk data**.

~~~text
Before rotation:
  ciphertext = AEAD_Encrypt(DEK_A, data, nonce_A, aad_A)
  wrappedDEK = Wrap(KEK_v4, DEK_A)

After rewrap:
  ciphertext = AEAD_Encrypt(DEK_A, data, nonce_A, aad_A)  // unchanged
  wrappedDEK = Wrap(KEK_v5, DEK_A)                       // new wrapper
~~~

### 10.1. Controlled Rewrap Workflow

1. Generate the successor KEK using approved CSPRNG/KMS/HSM and policy.
2. Assign **key ID/version, owner, purpose, cryptoperiod, grants, and auditing**.
3. Activate the new KEK for `WRAP_NEW`; stop primary wrapping under the old KEK.
4. Scan old wrapped DEKs matching the exact old KEK version across DBs, object stores, and backups.
5. Use provider `ReEncrypt`/rewrap if supported **without exporting DEKs to the app**; otherwise unwrap in a hardened, least-privilege, short-lived runtime.
6. Atomically update `wrappedDek`, `kekVersion`, and `providerRef` via transaction/CAS.
7. Test decrypting migrated records and restoring backups.
8. Restrict old-key access, then retire/destroy only when zero valid dependencies remain.

### 10.2. Rewrap Leaves Data Ciphertext `AAD` Unchanged

If AAD binds tenant/record IDs, rewrapping changes only the wrapped DEK wrapper; **data ciphertext, tags, nonces, and AAD stay intact**. Changing authenticated tenant/record IDs usually requires data-layer re-encryption rather than mutating metadata and rewrapping.

### 10.3. Rewrap with KMS APIs

Some managed KMS offerings convert wrapped key blobs between KMS keys **without returning plaintext DEKs to callers**. Other KMS/HSMs require separate unwrap/wrap steps or restrict regions, key types, and contexts. **Never assume uniform behavior across providers**; confirm API semantics, quotas, and audit logs.

## 11. DEK Rotation: When Must Data Be Re-encrypted?

**Re-encryption** mints new data ciphertext, typically using a **new DEK**, and updates the envelope:

~~~text
Before:
  ciphertext_v1 = AEAD_Encrypt(DEK_v1, data, nonce_v1, aad_v1)
  wrappedDEK_v1 = Wrap(KEK_old, DEK_v1)

After:
  DEK_v2 <- CSPRNG or KMS GenerateDataKey
  ciphertext_v2 = AEAD_Encrypt(DEK_v2, data, nonce_v2, aad_v2)
  wrappedDEK_v2 = Wrap(KEK_active, DEK_v2)
~~~

### 11.1. When Re-encryption Is Required

- **DEK exposed** or generated with weak entropy.
- **(Key, nonce)** pair reused under AEAD or cryptographic usage limits exceeded.
- Legacy algorithm, mode, or format deprecated.
- Tenant, resource, or AAD bindings changed, invalidating old ciphertexts under the new context.
- **Old raw KEK plus old wrapped DEKs** may have fallen into attacker hands, rendering old DEKs untrusted.

### 11.2. Rewrap Does Not Remediate DEK Compromise

If an attacker captured `DEK_v1`, converting `Wrap(KEK_v4, DEK_v1)` into `Wrap(KEK_v5, DEK_v1)` **leaves the exposed DEK unchanged**. When risk demands, mint a fresh DEK, re-encrypt records, purge transient copies, and restrict access.

### 11.3. What Re-encryption Cannot Undo Either

If plaintext was already read by an adversary, re-encrypting **does not erase their memory of that plaintext**. Investigate, close leaks, and fulfill notification rules rather than equating key rotation with undoing data theft.

## 12. Zero-Downtime Transition from Old KEK to New KEK

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant P as Primary key policy
    participant DB as Database
    participant R as Reader
    participant K as KMS/HSM
    participant M as Rewrap worker
    W->>P: Request key for WRAP_NEW
    P-->>W: KEK v5 ACTIVE
    W->>K: Wrap new DEK using v5
    W->>DB: Persist new record + v5
    R->>DB: Read old record + v4
    R->>P: Check UNWRAP_OLD v4 and record permissions
    P-->>R: Allow per recipient period
    R->>K: Unwrap old DEK using v4
    K-->>R: DEK/operation result per API
    M->>DB: Batch-read wrapped DEKs under v4
    M->>K: Rewrap v4 -> v5
    K-->>M: Wrapped DEK v5
    M->>DB: CAS update blob + version + revision
    M->>P: Report backlog, audit, and restore status
~~~

### 12.1. Dual-Read, Single-New-Write

Common transition strategy:

- **Writer:** uses only the new KEK for DEKs created past cutover.
- **Reader:** routes across both **old and new KEK versions** to read historical data.
- **Migration:** gradually rewraps/backfills while traffic stays online.
- **Cleanup:** drops old-version support only after data and backup dependencies close.

Never "dual-write raw secrets" to simplify rollbacks; extra copies complicate key lifecycle and expand plaintext risk.

### 12.2. Transactions and Concurrency

KMS calls rarely join the same **ACID transaction** as your database. If KMS rewrap succeeds while the DB update fails, **retry/reconcile** against live record revisions and key versions. Use **idempotency/operation IDs** and optimistic concurrency to avoid overwriting concurrent user edits.

### 12.3. CAS Update Pattern

~~~sql
UPDATE encrypted_record
SET wrapped_dek = :new_wrapped_dek,
    kek_version = :new_kek_version,
    provider_key_ref = :new_provider_ref,
    row_revision = row_revision + 1
WHERE tenant_id = :tenant_id
  AND record_id = :record_id
  AND row_revision = :expected_revision
  AND kek_version = :old_kek_version;
~~~

Only **update count = 1** confirms the exact revision/version transition committed. On count = 0, the row changed; reload and decide whether to retry or skip—**never overwrite blindly**. This SQL illustrates compare-and-swap semantics rather than tying to one DBMS/ORM.

### 12.4. Never Close the Old Key Before Cutover Completes

If some writers still run `v4` config, prematurely cutting off old-key privileges breaks writes; if readers still serve `v4` records, mistimed `Disabled` states cause read outages. Coordinate **deployments, canaries, compatibility checks, rollback guards, and monitoring**.

## 13. Java 17: Reading Legacy Data with a Retired Key

The sample below demonstrates:

1. Creating a 256-bit AES DEK, encrypting data with **AES-GCM**, and wrapping the DEK using **AES Key Wrap** under KEK `v4`.
2. After cutover, **`v4` sits in `RETIRED`** yet allows `UNWRAP_OLD` within its old-use window while `v5` becomes active for new writes.
3. Attempting to write new ciphertext under `v4` **is rejected**.
4. Reading legacy records under `v4` **still succeeds** when tenant, resource, and time window match.
5. Past `oldUseUntil`, or once `v4` becomes **REVOKED**, reads fail.
6. Swapping the envelope's `recordId` is caught by **GCM AAD and tag verification**.

**Scope disclaimer:** For self-contained teaching, `DemoRegistry` holds **raw KEK `SecretKey` objects in the JVM**, which does not model KMS/HSM non-extractability. Production must back wrap/unwrap with an **approved KMS/HSM**, provider IAM, key states, and auditing. It also skips real databases and cannot guarantee full memory zeroization.

### 13.1. Java 17 Code

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class OldKeyDecryptDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final int FORMAT = 1;

    enum State { PRE_ACTIVE, ACTIVE, RETIRED, REVOKED, DESTROYED }
    enum Use { WRAP_NEW, UNWRAP_OLD }

    record KekVersion(
            String keyId, String version, String tenant,
            Instant activeFrom, Instant newUseUntil,
            Instant oldUseUntil, State state,
            boolean providerEnabled, SecretKey material) {
        KekVersion {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(version);
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(activeFrom);
            Objects.requireNonNull(newUseUntil);
            Objects.requireNonNull(oldUseUntil);
            Objects.requireNonNull(state);
            Objects.requireNonNull(material);
            if (!activeFrom.isBefore(newUseUntil)
                    || oldUseUntil.isBefore(newUseUntil)
                    || !"AES".equalsIgnoreCase(material.getAlgorithm())) {
                throw new IllegalArgumentException("Invalid KEK metadata");
            }
        }
    }

    record Envelope(
            String tenant, String recordId, int format,
            String kekId, String kekVersion,
            byte[] nonce, byte[] wrappedDek, byte[] ciphertextAndTag) {
        Envelope {
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(recordId);
            Objects.requireNonNull(kekId);
            Objects.requireNonNull(kekVersion);
            nonce = Objects.requireNonNull(nonce).clone();
            wrappedDek = Objects.requireNonNull(wrappedDek).clone();
            ciphertextAndTag =
                    Objects.requireNonNull(ciphertextAndTag).clone();
        }
        @Override public byte[] nonce() { return nonce.clone(); }
        @Override public byte[] wrappedDek() { return wrappedDek.clone(); }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    static final class DemoRegistry {
        // DEMO: production must use KMS/HSM provider references.
        private final Map<String, KekVersion> versions = new HashMap<>();

        void put(KekVersion key) {
            versions.put(key.keyId() + "/" + key.version(), key);
        }

        KekVersion require(String id, String version) {
            KekVersion key = versions.get(id + "/" + version);
            if (key == null) {
                throw new SecurityException("KEK version unavailable");
            }
            return key;
        }
    }

    static void requireUse(
            KekVersion key, Use use, String tenant, Instant now) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(use);
        Objects.requireNonNull(now);
        if (!key.tenant().equals(tenant)
                || !key.providerEnabled()
                || key.state() == State.PRE_ACTIVE
                || key.state() == State.REVOKED
                || key.state() == State.DESTROYED
                || now.isBefore(key.activeFrom())) {
            throw new SecurityException("Key unavailable or out of scope");
        }
        if (use == Use.WRAP_NEW) {
            if (key.state() != State.ACTIVE
                    || !now.isBefore(key.newUseUntil())) {
                throw new SecurityException("New-use period ended");
            }
        } else {
            // ACTIVE or RETIRED can still unwrap old data,
            // provided real provider and policy both permit it.
            if (!now.isBefore(key.oldUseUntil())) {
                throw new SecurityException("Old-use period ended");
            }
        }
    }

    static SecretKey newDek() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static void field(DataOutputStream out, String value)
            throws Exception {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] aad(String tenant, String recordId, int format)
            throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        field(out, "OLD-KEY-DECRYPT/AEAD");
        field(out, tenant);
        field(out, recordId);
        out.writeInt(format);
        out.flush();
        return bytes.toByteArray();
    }

    static Envelope encryptNew(
            DemoRegistry registry, String kekId, String kekVersion,
            String trustedTenant, String trustedRecordId,
            byte[] plaintext, Instant now) throws Exception {
        Objects.requireNonNull(registry);
        Objects.requireNonNull(plaintext);
        Objects.requireNonNull(trustedRecordId);
        KekVersion kek = registry.require(kekId, kekVersion);
        requireUse(kek, Use.WRAP_NEW, trustedTenant, now);

        // Generate a fresh DEK per record; encrypt exactly one payload.
        SecretKey dek = newDek();
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        Cipher aead = Cipher.getInstance("AES/GCM/NoPadding");
        aead.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(GCM_TAG_BITS, nonce));
        aead.updateAAD(aad(trustedTenant, trustedRecordId, FORMAT));
        byte[] ciphertext = aead.doFinal(plaintext);

        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.WRAP_MODE, kek.material());
        byte[] wrappedDek = wrapper.wrap(dek);
        return new Envelope(
                trustedTenant, trustedRecordId, FORMAT,
                kek.keyId(), kek.version(),
                nonce, wrappedDek, ciphertext);
    }

    static byte[] decryptOld(
            DemoRegistry registry, Envelope row,
            String authorizedTenant, String authorizedRecordId,
            Instant now) throws Exception {
        Objects.requireNonNull(registry);
        Objects.requireNonNull(row);
        // Business AuthN/AuthZ must be verified INDEPENDENTLY before calling this.
        if (!row.tenant().equals(authorizedTenant)
                || !row.recordId().equals(authorizedRecordId)
                || row.format() != FORMAT
                || row.nonce().length != NONCE_BYTES
                || row.wrappedDek().length == 0
                || row.wrappedDek().length > 1024
                || row.ciphertextAndTag().length < 16) {
            throw new SecurityException("Envelope not authorized/valid");
        }
        KekVersion kek = registry.require(
                row.kekId(), row.kekVersion());
        requireUse(kek, Use.UNWRAP_OLD, authorizedTenant, now);

        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.UNWRAP_MODE, kek.material());
        SecretKey dek = (SecretKey) wrapper.unwrap(
                row.wrappedDek(), "AES", Cipher.SECRET_KEY);

        Cipher aead = Cipher.getInstance("AES/GCM/NoPadding");
        aead.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(GCM_TAG_BITS, row.nonce()));
        aead.updateAAD(aad(
                authorizedTenant, authorizedRecordId, FORMAT));
        return aead.doFinal(row.ciphertextAndTag()); // Verify tag.
    }

    static void expectDenied(RunnableChecked action) throws Exception {
        try {
            action.run();
        } catch (SecurityException expected) {
            return;
        }
        throw new AssertionError("Operation should have been denied");
    }

    @FunctionalInterface
    interface RunnableChecked { void run() throws Exception; }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        SecretKey keyV4 = generator.generateKey();
        SecretKey keyV5 = generator.generateKey();

        Instant oldActive = Instant.parse("2026-12-01T00:00:00Z");
        Instant oldStopNew = Instant.parse("2027-03-01T00:00:00Z");
        Instant oldStopRead = Instant.parse("2027-09-01T00:00:00Z");
        Instant newActive = Instant.parse("2027-03-01T00:00:00Z");

        DemoRegistry registry = new DemoRegistry();
        registry.put(new KekVersion(
                "billing-kek", "v4", "tenant-42",
                oldActive, oldStopNew, oldStopRead,
                State.ACTIVE, true, keyV4));

        byte[] original = "A historical invoice"
                .getBytes(StandardCharsets.UTF_8);
        Envelope historical = encryptNew(
                registry, "billing-kek", "v4", "tenant-42",
                "invoice-081", original,
                Instant.parse("2027-02-10T00:00:00Z"));

        // Cutover: retain v4 material, permitting only legacy reads.
        registry.put(new KekVersion(
                "billing-kek", "v4", "tenant-42",
                oldActive, oldStopNew, oldStopRead,
                State.RETIRED, true, keyV4));
        registry.put(new KekVersion(
                "billing-kek", "v5", "tenant-42",
                newActive,
                Instant.parse("2027-12-01T00:00:00Z"),
                Instant.parse("2028-06-01T00:00:00Z"),
                State.ACTIVE, true, keyV5));

        Instant afterCutover = Instant.parse("2027-04-01T00:00:00Z");
        expectDenied(() -> encryptNew(
                registry, "billing-kek", "v4", "tenant-42",
                "invoice-new", original, afterCutover));

        byte[] restored = decryptOld(
                registry, historical, "tenant-42",
                "invoice-081", afterCutover);
        if (!Arrays.equals(original, restored)) {
            throw new AssertionError("Historical decryption failed");
        }

        Envelope newlyEncrypted = encryptNew(
                registry, "billing-kek", "v5", "tenant-42",
                "invoice-082", original, afterCutover);
        if (!Arrays.equals(original, decryptOld(
                registry, newlyEncrypted, "tenant-42",
                "invoice-082", afterCutover))) {
            throw new AssertionError("New version failed");
        }

        // At oldUseUntil, v4 is no longer permitted to decrypt.
        expectDenied(() -> decryptOld(
                registry, historical, "tenant-42",
                "invoice-081", oldStopRead));

        // Wrong tenant is blocked even with a valid wrapped DEK.
        expectDenied(() -> decryptOld(
                registry, historical, "tenant-99",
                "invoice-081", afterCutover));

        // Modifying recordId metadata while keeping the blob triggers AAD failure.
        Envelope swapped = new Envelope(
                historical.tenant(), "invoice-099",
                historical.format(), historical.kekId(),
                historical.kekVersion(), historical.nonce(),
                historical.wrappedDek(), historical.ciphertextAndTag());
        boolean integrityRejected = false;
        try {
            decryptOld(
                    registry, swapped, "tenant-42",
                    "invoice-099", afterCutover);
        } catch (AEADBadTagException expected) {
            integrityRejected = true;
        }
        if (!integrityRejected) {
            throw new AssertionError("AAD swap was not detected");
        }

        // Compromise/revocation blocks immediately, even before oldUseUntil.
        registry.put(new KekVersion(
                "billing-kek", "v4", "tenant-42",
                oldActive, oldStopNew, oldStopRead,
                State.REVOKED, true, keyV4));
        expectDenied(() -> decryptOld(
                registry, historical, "tenant-42",
                "invoice-081", afterCutover));

        Arrays.fill(restored, (byte) 0); // Best-effort only in Java.
        System.out.println("Old key decrypt policy: PASS");
    }
}
~~~

### 13.2. What Part Is Policy vs. Cryptography?

**Policy:** `requireUse(...)` acts as the gate blocking `WRAP_NEW` on retired versions or past `newUseUntil`. `UNWRAP_OLD` runs strictly before `oldUseUntil`, matching tenant, enabled provider flag, and permissible key state.

**Cryptography:** `AESWrap` protects the DEK under the KEK; `AES/GCM/NoPadding` encrypts payload data under the DEK and verifies AAD/tags on read.

**Data binding:** `tenant` and `recordId` enter AAD with **length-prefixed encoding** to avoid string concatenation ambiguities. Mutating record IDs without re-encrypting triggers a tag mismatch.

**Key version:** Readers select `kekId/version` from the envelope instead of testing primary `v5` against a `v4` blob.

### 13.3. Production Warnings

- **Key material:** `DemoRegistry` holds KEKs inside the JVM; production relies on KMS/HSMs and proper operation grants. Never call `SecretKey.getEncoded()` to export a KEK just to inspect it.
- **Resource authorization:** strings `authorizedTenant`/`authorizedRecordId` hold trust only when **verified server-side from identity/DB access policies**, never blindly from client input.
- **Time:** `Instant` here serves deterministic tests; production uses trusted server/provider clocks with drift controls rather than user-supplied timestamps.
- **State:** `DemoRegistry` updates only simulate metadata; they do not mutate real provider key states. A KMS `Disabled` key may block every operation.
- **Distributed concurrency:** lacks transactions/counters, IAM revocation propagation, CAS, cache invalidation, and idempotency; production requires all of these.
- **Input validation:** the demo verifies basic lengths, omitting full quotas for ciphertext/AAD/record sizes and banned algorithms.
- **Provider compatibility:** `AESWrap` and `AES/GCM/NoPadding` must be provider-approved and tested; never fall back to unauthenticated ECB/CBC.
- **Secret cleanup:** `SecretKey` and native providers may retain secret bytes on the heap/RAM; zeroing one output array with `Arrays.fill` cannot purge every copy.

**This sample tests policy invariants**, not STEP Content QA, formal verification, or a real deployment security audit.

## 14. What Happens If Old Keys Are Not Retained?

An application can appear healthy post-rotation **until the first read of very old data**. That is why verifying "new encryption passed" never proves rotation succeeded.

| How the old key vanishes | Symptom at reader | Likely outcome |
| --- | --- | --- |
| Old key version deleted in KMS | `KeyNotFound` or equivalent | Cannot unwrap legacy DEKs |
| Old key disabled prior to migration | `Disabled` / operation denied | Swaths of historical data unreadable |
| `current` alias changed, version metadata lost | Reader calls `v5` by mistake | Unwrap errors or misrouting |
| Old key resides in another region with no DR route | KMS endpoint unreachable | Restore/DR outage |
| Old data AAD format removed | AEAD tag fails despite exact DEK | Old records undecryptable |
| Backup root/recovery credentials destroyed | Cannot restore HSM key backup | Widespread recovery loss |
| Private recipient key destroyed prematurely | Cannot unwrap old key-transport blobs | Lost historical files/exports |

### 14.1. Never "Guess Keys" on Error

When legacy decryption fails, never loop across all KEK versions, change algorithms speculatively, drop AAD, or revert to unauthenticated AES-CBC to "rescue" data. Those shortcuts enable **oracles, key confusion, downgrades, or garbage plaintext**. Investigate using **exact key ID/version and verified metadata** under an approved runbook.

### 14.2. Recovery Differs from Enabling System-Wide Old Access

If the business occasionally needs a rare old archive unlocked, prefer a **controlled restoration workflow** granting scoped, short-lived sessions to recovery staff backed by approvals, provenance, and auditing—rather than leaving broad `Unwrap` active in production forever.

## 15. Backups, Snapshots, and DR: The Easiest Legacy Data to Overlook

To decide whether an old key may be destroyed, account for **both online records and historical copies**.

### 15.1. Dependency Map

~~~mermaid
flowchart TD
    Key[KEK v4 in KMS/HSM] --> Main[Primary DB: wrapped DEK v4]
    Key --> Replica[Read replica / object version]
    Key --> Backup[Daily backups / snapshots]
    Key --> Archive[Legal archive / cold storage]
    Key --> CDC[CDC / ETL / data lake copy]
    Key --> DR[Cross-region disaster recovery]
    Key --> Jobs[Offline exports / queued migration jobs]
    Main --> Inventory[Dependency inventory]
    Replica --> Inventory
    Backup --> Inventory
    Archive --> Inventory
    CDC --> Inventory
    DR --> Inventory
    Jobs --> Inventory
    Inventory --> Decision{Copies still needing KEK v4?}
    Decision -->|Yes| Keep[Keep approved old-use/recovery policy]
    Decision -->|No| Retire[Destroy after verification + approval]
~~~

**This diagram is a checklist map rather than claiming every CDC/ETL holds wrapped DEKs.** If data was decrypted before entering downstream pipelines, risk is even higher because plaintext copies may exist outside KEK retention controls.

### 15.2. Two Strategies for Legacy Backups

**Keep old keys for backup recovery:** keep old KEK versions recoverable inside approved security boundaries with IAM and DR drills. Pros: avoids rewriting snapshots. Cons: extends key retention lifespan.

**Migrate/age out old backups:** rewrap/re-encrypt or let backups expire under retention policy before destroying the KEK. Immutable backups often disallow in-place edits; you may need **replacement backups** proven restorable.

### 15.3. Restore Drills Must Not Create New Vulnerabilities

During DR rehearsals, never export raw KEKs to plain files and copy them into test clusters. Use **vendor-supported restore/key transfer**, least privilege, and approved environments. Verify:

1. Exact **key ID/version** matches historical wrapped DEKs.
2. Post-restore key states and privileges.
3. AEAD tags, AAD builders, and format decoders still match.
4. Key material in the DR region shares approved protection semantics.
5. Audit/owners/custodians confirm **actual decryption succeeded**, not merely "the backup file restored."

### 15.4. Retaining Old Keys Carries Operational Debt

Every retained old key demands monitoring, IAM rules, backup coverage, incident runbooks, policy approvals, and restore paths. Thus **prompt rewrapping and backlog management** keep long-lived key sprawl small instead of hoarding hundreds of unretirable versions.

## 16. Data Retention Does Not Equal Online Key Lifetime

A policy requiring 7-year invoice retention **does not force** keeping old KEKs online for live `Wrap/Unwrap` across 7 years.

Options include:

- **Continuous rewrapping:** shift wrapped DEKs onto successor KEKs ahead of old-use closure, eliminating old-KEK dependencies.
- **Data re-encryption:** rotate DEKs/ciphertexts when security profiles require, aligned with format upgrades.
- **Recovery-only custody:** store old keys inside vendor-supported backup/archive custody unlocked solely for approved DR or historical audits.
- **Deliberate deletion/crypto-erasure:** once retention ends and legal holds clear, purge data and keys per policy.

Each option trades off **latency, cost, exposure, and accessibility**. No single approach dominates everywhere.

### 16.1. Multi-Region / Multi-Tenant Systems

If region B still depends on `KEK_v4` while region A finished moving to `v5`, deleting `v4` based on region A metrics causes outages in B. Dependency inventories must slice by **tenant, environment, region, object versions, backups, and consumers**. Never rely on `100% migrated` in a single database as sufficient authorization to destroy keys.

### 16.2. Immutable Backups and Legal Holds

Immutable backups or legal holds can require preserving historical ciphertexts and metadata until expiration. Eliminating a KEK dependency must factor in **restores from those exact backups**, not merely live reads. If backups sit indefinitely without owners, fix data governance rather than stretching secret lifetimes forever.

## 17. Who Is Permitted to Use Old Keys to Decrypt?

Retaining an old key **must not automatically grant historical reads to everyone who held prior access**. Entitlements shift across people, workloads, tenants, purposes, deadlines, and incidents.

| Role | Reasonable privileges | Should NOT have by default |
| --- | --- | --- |
| **Data owner** | Sets retention, business justification, and who may read legacy data | Raw DEK/KEK or key policy administration |
| **Key owner** | Governs old-use windows, rotation, exceptions, revocation | Unrestricted business data decryption |
| **Data reader service** | Decrypts authorized records/tenants | New encrypts under retired keys, KEK export |
| **Migration worker** | Rewraps specific key versions/partitions in approved batches | Arbitrary full plaintext views or `DeleteKey` |
| **KMS/HSM custodian** | Executes approved backup/restore/key-state changes | Broad reading of application payloads |
| **Security approver** | Reviews IAM, incidents, cryptoperiod exceptions | Deleting audit trails or bypassing dual control |
| **Auditor** | Reads controlled metadata and evidence | Unwrapping/Decrypting raw secrets solely to audit |

### 17.1. Scoping by Operation and Purpose

Where providers support separating **`Wrap`** from **`Unwrap`**, isolate writer and reader principals and scope by KEK/tenant. Otherwise enforce separation at the key broker and **lock down direct provider access**—never claim the provider enforces decrypt-only natively without proving it.

### 17.2. Quorums for Sensitive Decisions

Extending a root KEK's old-use period, restoring HSM backups, loosening export policies, or destroying multi-tenant KEKs may demand **M-of-N approvals** per risk tier. Quorums must enforce **on the execution path**, not just two clicks in a UI easily bypassed by one admin.

### 17.3. Break-Glass Differs from Permanent Access

During incidents, you need to **cut off unauthorized `Unwrap` immediately** via principal/grant revocation, workload quarantine, or provider controls. Break-glass privileges carry strict TTLs, tight scope, logging, and post-event review; **never use emergencies as an excuse to export raw KEKs or arbitrarily destroy data**.

## 18. KMS/HSM Outages and Retaining Old Keys for Reading

**Availability of legacy read paths** becomes a business dependency whenever systems still query historical ciphertexts.

### 18.1. KMS Fails While Old Keys Still Exist

Applications may fail DEK unwraps due to unavailable KMS endpoints, throttling, or un-replicated partitions. An undestroyed key **does not automatically meet read SLAs**.

Operational mitigations include:

- HA/DR routing and key replication within **verified provider capabilities**.
- Retries with **backoff/jitter, circuit breakers, and rate limits**.
- Restore/credential/IAM drills across every region/partition.
- Very short-lived DEK caching **only if approved by threat model**, with bounded scope, TTL, and best-effort zeroization.
- Explicit degraded statuses when historical reads fail; fail closed on sensitive data.

### 18.2. Never Fall Back to Raw KEKs in Environment Variables

Using a **hex KEK in a `.env` file** during KMS outages collapses your security boundary and risks mass decryption if a host is compromised. Use only **approved DR paths** rather than ad hoc key extraction.

### 18.3. Caches Delay Revocation

If readers cache DEKs, decryption continues even after KEK revocation in KMS until cached DEKs expire. This is a real **availability vs. instant-revocation trade-off**; key owners must define TTLs, invalidation hooks, and incident cache-flush triggers.

## 19. PKI, JWTs, and "Legacy" Data Do Not Always Need Private Keys

Retaining old keys also touches **verification**, requiring technical precision.

### 19.1. Private Signing Keys

When rotating `signing-key/v4` to `v5`, you rarely need **private key v4** to verify old signatures. Verification uses **public key/certificate v4**, while private key v4 stops new signing and retires/destroys per policy.

### 19.2. JWTs and HMAC

For asymmetric JWTs, verifiers keep old public keys in **JWKS** long enough to cover token TTLs and trust policies, still validating **issuer, audience, `kid`, certificate/key revocation, and clock skew**. For **HMAC JWTs**, verifiers hold the **old HMAC secret**, extending key-exposure risk; restrict token lifetimes and verifier scope carefully.

### 19.3. Expired Certificates Do Not Automatically Invalidate Historical Signatures

`Signature.verify()==true` proves only the math; historical validity may depend on **certificate chains, revocation history, trusted timestamps, key usage extensions, and archival validation policies**. Never cite historical signature verification as an excuse to leave a private signing key open for `Sign` forever.

### 19.4. Data Encrypted to a Recipient Public Key

When recipients rotate **encryption key pairs**, old ciphertexts/DEKs encrypted under **public key v4** require **private decryption key v4** to unlock. Track identity bindings, key versions, secure custody, and retention. If private key v4 leaks, issuing a new certificate **never protects old ciphertexts/DEKs already captured by attackers**.

## 20. When Old Keys Leak: Should Historical Decrypt Stay Enabled?

This is the **major exception** to legacy key retention. If raw keys or key privileges are compromised, you cannot blindly honor `oldUseUntil` and leave normal unwrap/decrypt running.

### 20.1. Separating Incident Types

| Incident | What can an adversary do? | Actions to weigh |
| --- | --- | --- |
| **Raw KEK v4 leaked** | Unwrap captured v4 wrapped DEKs offline | Block usage, scope copied blobs, replace DEKs/re-encrypt as needed; rewrap alone is insufficient |
| **KMS principal holding Unwrap compromised** | Call KMS API for DEKs without knowing raw KEK | Revoke credentials/grants, audit KMS logs, list exposed DEKs |
| **Record raw DEK leaked** | Read data encrypted with that DEK | Mint fresh DEK and re-encrypt still-sensitive data |
| **Ciphertext/wrapped DEK tampered** | Break operations or swap records | Verify AEAD/AAD, key bindings, and data authz |
| **Reader service compromised** | Read plaintexts/DEKs within IAM/app scope | Isolate host, cut privileges, audit caches/logs/exfiltration |
| **Only key ID/version metadata leaked** | Learns structural/usage info | Not raw key compromise; check metadata exposure and permissions |
| **Old key deleted accidentally** | Material gone for backup recovery | Verify recoverability, DR paths, dependencies; never reconstruct from weak seeds |

### 20.2. Why Rewrap Does Not Revoke Stolen Keys

Suppose an attacker copied:

~~~text
rawKEK_v4
wrappedDEK_v4 = Wrap(KEK_v4, DEK_A)
ciphertext_A = AEAD_Encrypt(DEK_A, record_A)
~~~

The app mints `KEK_v5` and stores `Wrap(KEK_v5, DEK_A)`. Yet the attacker still possesses **old rawKEK_v4 and wrappedDEK_v4**. They can recover `DEK_A` offline and decrypt their copy of `ciphertext_A`. Rewrapping production records **never erases copies held by an attacker**.

Whenever DEKs may be compromised, evaluate **new DEKs + re-encryption**, eliminate unneeded plaintext copies, inspect data/backup logs, and address downstream exposure. Once plaintext is read, no rotation wipes the recipient's copy.

### 20.3. Recovering Historical Data After a Compromise

Occasionally an organization must perform **controlled decryption solely to migrate/re-encrypt** records still locked under a compromised key. Do not leave general `Unwrap` active for production readers; build an approved **incident-only recovery path** using isolated compute, least privilege, tight monitoring, quorums where appropriate, volatile temp storage, and full audit trails. That is a **specialized containment workflow**, not a routine extension of the old cryptoperiod.

### 20.4. Never Cite Unexpired Cryptoperiods to Delay Revocation

**Revocation and compromise override scheduled calendars.** A compromised key might temporarily survive for forensics or emergency migration under locked-down recovery custody, never under normal legacy-read grants.

## 21. Key Inventories, Dependency Mapping, and Auditing

Safe retention requires tracking **exactly which material still unlocks which assets**, not merely storing an `expired=false` column.

### 21.1. Metadata to Maintain

| Category | Attributes | Purpose |
| --- | --- | --- |
| Identity | `keyId`, `version`, `providerRef` | Exact material and routing |
| Origin | `generatedAt`, `importedAt`, `generationMethod` | Provenance and protection boundary |
| Owner | `keyOwner`, `dataOwner`, `custodian` | Accountability and approvals |
| Purpose | `keyClass`, `allowedOperations`, `tenantScope` | Prevents cross-purpose/cross-tenant misuse |
| Period | `activationAt`, `newUseUntil`, `oldUseUntil` | New-use vs. legacy-use bounds |
| State | `ACTIVE`, `RETIRED`, `SUSPENDED`, `COMPROMISED`, `DESTROYED` | Lifecycle status |
| Provider | KMS/HSM state/grants, partition, region | True availability and enforcement |
| Dependencies | `wrappedDekCount`, `backupRefs`, `archives` | Pre-migration/pre-destruction gates |
| Usage | `unwrapCount`, `lastOldUseAt`, `readerPrincipals` | Anomaly detection |
| Governance | `policyRevision`, `approvalRef`, `rotationPlanRef` | Change evidence |
| Audit | `providerAuditRef`, `migrationJobId` | Investigations and reconciliation |

### 21.2. Illustrative Inventory JSON

~~~json
{
  "keyId": "billing-kek",
  "keyVersion": "v4",
  "keyClass": "KEY_ENCRYPTION_KEY",
  "ownerTeam": "billing-security",
  "tenantScope": "production/tenant-42",
  "providerRef": "kms://example/billing-kek/v4",
  "lifecycleState": "RETIRED_FOR_NEW_USE",
  "providerState": "ENABLED",
  "allowedNewOperations": [],
  "allowedOldOperations": ["UNWRAP_OLD"],
  "activationAt": "2026-12-01T00:00:00Z",
  "newUseUntil": "2027-03-01T00:00:00Z",
  "oldUseUntil": "2027-09-01T00:00:00Z",
  "policyRevision": 19,
  "dependentRecords": 126300,
  "backupRefs": ["backup-2027-02", "archive-2026-Q4"],
  "migrationJobId": "rewrap-tenant-42-v4-to-v5",
  "approvalRef": "KEY-ROTATION-1081"
}
~~~

This is a **custom schema example**, not a standard KMS API. Showing `ENABLED` alongside `RETIRED_FOR_NEW_USE` **does not mean the provider enforces decrypt-only**; blocking new wraps must be enforced at the broker/IAM/provider layers per design and verified with bypass tests.

### 21.3. Example Operation Audit Event

~~~json
{
  "eventType": "OLD_KEY_UNWRAP",
  "keyId": "billing-kek",
  "keyVersion": "v4",
  "operation": "UNWRAP_OLD",
  "principal": "billing-reader",
  "tenantScope": "production/tenant-42",
  "recordRef": "invoice-000812",
  "policyRevision": 19,
  "providerOperationId": "kms-unwrap-001281",
  "result": "SUCCESS",
  "recordedAt": "2027-04-01T08:00:00Z"
}
~~~

**Never log raw KEKs/DEKs, PINs, plaintext, bearer tokens, or HSM secrets.** Restrict read access to audit metadata as well; key IDs, tenants, and record access patterns remain sensitive.

### 21.4. Audit Logs Must Reflect True Enforcement

Application policy logs might emit "`ALLOW`" while KMS actually returns `Disabled`, `AccessDenied`, or timeouts. Separate **application decisions** from **provider outcomes**. Include correlation IDs to join logs, policy revisions to detect stale caches, and immutable/tamper-evident storage for high-risk tiers.

## 22. Monitoring: When Is Closing an Old Key Permitted?

An old key must not be closed merely because "it looks idle." Base closure on hard telemetry and **restore evidence**:

| Metric / alert | Meaning |
| --- | --- |
| `legacyWrappedDekCount` | How many wrapped DEKs still rely on old versions |
| `legacyCiphertextReadRate` | Access frequency against legacy records |
| `oldKeyUnexpectedWrapCount` | Are writers still wrapping under retired keys? |
| `unwrapByUnexpectedPrincipal` | Potential privilege abuse |
| `crossTenantKeyUse` | Tenant isolation failure |
| `oldKeyOldUseDeadlineSoon` | Recipient window expiring while dependencies remain |
| `rewrapBacklog` | Unfinished migration queue |
| `rewrapCasConflicts` | Concurrent write/update contention |
| `backupRestoreFailure` | DR cannot unlock old backups |
| `unknownKekVersion` | Reader/version metadata bug |
| `providerDisabledWhileRequired` | KMS state diverges from business requirements |
| `keyPolicyRevisionDrift` | Nodes/brokers out of sync |
| `aeadTagFailure` | Corrupted data, wrong AAD, or tampering |
| `keyCacheStale` | DEK/permission cache survived revocation |

### 22.1. Decision Gates Must Span Beyond the Primary DB

Even with `legacyWrappedDekCount=0` in the primary DB, immutable backups can hold `v4`. Even after backups rotate out, offline consumers may still read older archives under valid obligations.

### 22.2. "Zero Requests in 30 Days" Is Insufficient for Destruction

Legal documents may sit unread for years. Zero reads prove nothing about **retention mandates, legal holds, or recoverability**. Destruction gates demand policy verification, complete inventories, migration/restore drills, and formal approvals.

## 23. Runbook Prior to Disabling Historical Decryption

### Step 1 — Identify Material and State

Document exact **`keyId`, version, `providerRef`, tenant, purpose, `createdAt`/`activationAt`, `newUseUntil`, `oldUseUntil`, owner, and policy revision**. Verify aliases do not mask actual key versions.

### Step 2 — Assess Dependencies

Scan DBs, object stores, object versions, backups, snapshots, archives, DR replicas, CDC/ETL, and consumers. Check `wrappedDek` and key references—not just recent records.

### Step 3 — Complete Migration or Confirm Retention Plan

If DEKs remain trustworthy, **rewrap** onto the new KEK. If DEKs leaked, nonces collided, algorithms deprecated, or data AAD must change, **re-encrypt** per plan. Once retention ends, follow deletion/crypto-erasure procedures.

### Step 4 — Verification and Restore Rehearsals

Test decrypting legacy and current records; run negative tests on key versions and tenants; restore historical backups verifying keys, grants, schemas, and AAD contexts. Include KMS node/region outage drills.

### Step 5 — Block New-Use and Narrow Old-Use

Confirm the old key can no longer perform new `Encrypt/Wrap`. Constrain legacy-read scope, quotas, principal TTLs, and direct-KMS bypass routes.

### Step 6 — Closure Approvals

**Data owner, Key owner, Security, and custodians** confirm per policy that zero readable dependencies remain or approve intentional crypto-erasure. Multi-tenant root KEKs may demand **quorum approvals**.

### Step 7 — Destroy or Archive Using Exact Provider Semantics

Transition the key cleanly using vendor-supported destruction or backup decommission processes. **Never mark `DESTROYED` when merely `DISABLED` or `ARCHIVED`.** Retain audit evidence while keeping raw keys out of tickets.

### Step 8 — Post-Change Verification

Confirm zero unauthorized legacy decrypts, zero new ciphertexts minted under retired versions, intact audit trails, and zero errors across retained backups or valid consumers.

~~~mermaid
flowchart TD
    Scan[Inventory old key + dependencies] --> Migrate[Rewrap/re-encrypt or process retention]
    Migrate --> Verify[Canary decrypt + restore test]
    Verify --> Decision{Valid dependencies remain?}
    Decision -->|Yes| Keep[Keep controlled old-use / drain backlog]
    Keep --> Scan
    Decision -->|No| Approve[Data/Key owner + Security approval]
    Approve --> Close[Block old-use and destroy/archive per semantics]
    Close --> Audit[Final audit + monitoring]
~~~

## 24. Case Study: 7-Year Invoice Archiving with KEK Rotation

### Context

A SaaS platform archives invoices for **150 tenants** under multi-year retention. Each record uses a **per-record AES-GCM DEK** wrapped by a KMS KEK. Security wants shorter KEK new-use lifetimes, while Ops must still unlock historical invoices for customers and auditors.

### Phase A — Unprepared Rotation

Initially, storage held:

~~~text
invoice-01: wrapped DEK under tenant-A/KEK-v4
invoice-02: wrapped DEK under tenant-A/KEK-v4
invoice-03: wrapped DEK under tenant-A/KEK-v4

Alias: tenant-A/current -> KEK-v4
~~~

Infrastructure minted `KEK-v5`, pointed `current` to v5, and immediately **disabled v4**. Writers wrapped new DEKs cleanly, yet readers hitting v4-wrapped DEKs received KMS errors.

**Root cause:** the team conflated "stop encrypting new data with v4" with "v4 is no longer needed," overlooking **recipient-usage, metadata, and backup dependencies**.

### Phase B — Corrected Architecture

The key owner defined:

- `v5` as **primary for new wraps**.
- `v4` as **`RETIRED_FOR_NEW_USE`** in inventory/broker.
- Readers permitted **`UNWRAP_OLD`** on v4 strictly with **tenant/record authorization** within approved timeframe and KMS region.
- IAM/KMS grants narrowed to exact principals, verified **unable to bypass write policies**.
- Records carry immutable `kekVersion` instead of routing reads via the mutable current alias.

**Note:** if the KMS cannot separate wrap and unwrap permissions natively, enforce via broker/grants and evaluate direct-access risks—never claim native provider decrypt-only enforcement falsely.

### Phase C — Gradual Rewrap

Workers scan records per tenant in bounded batches, call supported KMS `ReEncrypt`/rewrap APIs, persist new `wrappedDek` under v5 alongside updated `kekVersion` in one transaction, and reload `rowRevision` on conflicts to avoid overwriting edits.

Teams tracked:

- Declining `legacyWrappedDekCount`.
- Old-key unwrap traffic matching expected historical reads.
- Zero `Wrap New` under v4 post-cutover.
- Passing AEAD decryption/tags across migrated rows.
- Passing backup/DR restores.

### Phase D — Archive Dependency Caught Late

Primary DB hit zero v4 rows, yet **last year's cold archives still held v4 wrapped DEKs**. The key owner faced two valid options matching policy and provider limits:

1. Retain v4 **inside controlled recovery custody** until archives age out or migrate cleanly.
2. Build new archive copies with DEKs rewrapped under v5, test restores, and retire older copies per retention.

They refused to destroy v4 based solely on 100% primary DB completion.

### Phase E — Abused Unwrap Principal

Later, Security detected compromise of tenant A's reader principal. Responders **did not merely rotate the KEK**—they audited KMS logs to list every DEK potentially returned in plaintext and scoped affected records. Wherever DEKs could have leaked, they **re-encrypted records with fresh DEKs**, revoked the principal, and purged cached secrets.

### Case Study Takeaway

Proper old-key retention anchors **controlled rotation**: explicit versions, scoped legacy read privileges, deadlines, dependency inventories, migration, and recoverability. **Leaving all keys online forever** and **deleting old keys right at cutover** are both unsafe extremes.

## 25. Common Mistakes

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| Deleting KEK right after moving alias `current` | Legacy DEKs fail Unwrap | Retain legacy reads until dependencies close |
| Assuming `Disabled` keys still decrypt | Read outage as provider blocks all calls | Verify real provider states and behavior |
| Wrapping new data under retired KEKs | Expands old-key dependency; violates policy | Fence writers by key/version/`newUseUntil` |
| Storing alias without key version | Readers resolve wrong material | Persist exact key ID/version or vetted provider blobs |
| Omitting nonce/tag/AAD format | Legacy decryption breaks | Record envelope version and integrity context |
| Checking KMS IAM alone, skipping record authz | Cross-tenant decryption oracle | Enforce resource authorization before Unwrap |
| Letting readers brute-force all key versions | Key probing, confusion, metadata leaks | Route strictly via verified key reference |
| Leaving Export/Encrypt/Delete active on old keys | Enlarged blast radius | Least privilege, SoD, old-use-only bounds |
| Treating inventory `RETIRED` as provider decrypt-only | Direct KMS calls bypass app policy | Enforce across broker, IAM, and provider |
| Rewrapping primary DB while ignoring backups/archives | Historical backups unrecoverable | Full dependency scan and restore drills |
| Destroying keys after "30 days idle" | Rarely accessed legal records become lost | Check retention, legal holds, and approvals |
| Rewrapping an exposed DEK | Attacker keeps using leaked DEK | Mint new DEK + re-encrypt when required |
| Moving current wrapped DEKs after raw KEK leak | Copied old wrapped DEKs still decrypt | Assess incident scope and remediate data |
| Assuming revocation deletes attacker-held secrets | Adversary retains stolen keys/plaintext | Scope copies/caches; re-encrypt future-protected copies |
| Storing backup raw KEK inside `.env` | Exposes key material outside KMS/HSM | Approved vendor DR; zero ad hoc fallbacks |
| Treating KMS call + DB commit as atomic | Failed retries corrupt state | Idempotency, CAS, reconciliation |
| Rewrap worker rewriting payload from stale snapshot | Lost user updates | Update only blob/version with revision guards |
| Changing tenant/record ID without updating AAD | GCM tag fails | Authorized re-encryption under new context |
| Treating valid AEAD tags as anti-rollback | Valid old records replay cleanly | Trusted revision ledgers where needed |
| Conflating signing keys and encryption keys | Keeping private signing key just to verify | Keep public verification keys and PKI evidence |
| Ignoring KMS logs and compromised principals | Silent oracle abuse of `Unwrap` | Monitor real operations and contain rapidly |
| Unbounded DEK caching | Revoked keys keep decrypting locally | Bounded TTLs, scoping, flushing, incident plans |
| Logging raw DEKs/KEKs during migration | Introduces new leak channels | Log IDs, versions, outcomes—never secrets |
| Extending `oldUseUntil` indefinitely unapproved | Prolonged key exposure | Documented risk exceptions, owners, TTLs, backlog reduction |

## 26. Safe Implementation Checklist

- [ ] Separated **new-use** and **old-use** windows for every key class/version?
- [ ] Defined `activationAt`, `newUseUntil`, and `oldUseUntil` in UTC as half-open intervals?
- [ ] Blocked `WRAP_NEW/ENCRYPT_NEW/SIGN_NEW` on retired keys, including direct provider calls where supported?
- [ ] Avoided assuming provider `Disabled` means decrypt-only?
- [ ] Readers load only the ciphertext's exact key version strictly within valid **tenant/record/purpose** scope?
- [ ] Enforced IAM/authorization per principal, operation, key, tenant, environment, and region?
- [ ] Prevented legacy decrypt paths from acting as an unrestricted `decrypt any blob` oracle?
- [ ] DEKs/KEKs generated and stored in approved boundaries with documented provenance and export rules?
- [ ] Envelopes persist **wrapped DEK, exact KEK key/version, AEAD nonce/tag, algorithm, and AAD context version**?
- [ ] AAD binds tenant/record from trusted sources, blocking un-re-encrypted context mutations?
- [ ] Distinguished **KEK rewrap** from **new DEK + re-encrypt** per threat model?
- [ ] Successor generated/activated and primary writers cut over ahead of deadline?
- [ ] Proven **dual-read/single-new-write** or equivalent cutover strategy?
- [ ] Rewrap jobs implement **CAS, transactions, idempotency, checkpoints, retries, and auditing**?
- [ ] Blocked deleting old keys solely because aliases moved or primary DB hit 100%?
- [ ] Inventoried **DBs, object stores, backups, immutable snapshots, archives, DR, CDC/ETL, and offline consumers**?
- [ ] Passed **restore rehearsals** with legacy data against real target providers/regions?
- [ ] Reconciled real provider states/IAM/grants against inventory/lifecycle policies?
- [ ] Approved old-use deadlines with governed extension exceptions and audit trails?
- [ ] Isolated least-privilege legacy-read principals with quotas, alerts, and zero raw KEK exports?
- [ ] KMS outage paths fail safe with approved HA/DR—**zero fallback** to raw KEKs in env configs?
- [ ] DEK caches (if enabled) enforce TTLs, tenant isolation, and revocation/flush triggers?
- [ ] Negative tests cover writers hitting old keys, wrong key versions, wrong tenants, bad tags/AAD, disabled keys, expired `oldUseUntil`, and revoked keys?
- [ ] Tested exact boundary timestamps around `oldUseUntil` using trusted server time?
- [ ] Separated **raw-key compromise** from **KMS API abuse** and resulting DEK/ciphertext exposure?
- [ ] For signing/JWTs, retained **public keys/trust histories** rather than private signing keys where verification suffices?
- [ ] Destruction gated by dependency scans, key/data owner sign-offs, quorums if required, and provider verification?
- [ ] Audited zero raw keys, plaintext, credentials, tokens, or DEKs in traces, metrics, or backups?

## 27. Self-Check Questions

**1. Why are old keys still needed after rotation?**  
Ciphertexts and wrapped DEKs produced under older versions **do not transform automatically**. Until records rewrap/re-encrypt or read needs expire, decrypting/unwrapping requires the historical versions.

**2. Does keeping an old key mean continuing to encrypt new data with it?**  
No. Policies normally **prohibit new cryptographic protection** with retired keys while allowing **historical decrypt/unwrap** under strict scope and cryptoperiod limits.

**3. How do originator-usage and recipient-usage differ?**  
Originator covers generating new protection; recipient covers processing previously protected artifacts, with rules varying by key class.

**4. Can you set a KMS KEK to `Disabled` and assume old records still unwrap?**  
Never assume that. Many providers block both Wrap and Unwrap when `Disabled`. Verify real API/state semantics.

**5. Which KEK must a reader select when a record specifies `kekVersion=v4` while alias `current=v5`?**  
Use **`v4`** (or the matching version-aware provider blob) to unwrap that record's DEK—never substitute `v5`.

**6. Why disallow clients from passing arbitrary `kekKeyId` values to decrypt data?**  
It turns the service into a **decryption oracle** wielding backend KMS rights. Require resource/tenant authorization and trusted mappings.

**7. Does rewrapping a DEK change data ciphertext?**  
Typically no: DEK and data ciphertext stay unchanged while the KEK wrapper updates. Changing data, AAD, or DEKs requires re-encryption.

**8. When a DEK leaks, is swapping KEKs via rewrap enough?**  
No. Attackers hold the old DEK; evaluate generating new DEKs and re-encrypting exposed assets.

**9. If raw KEK v4 and old wrapped DEKs were copied by an attacker, does current rewrapping make them forget?**  
No. Their captured copies still unwrap DEKs offline.

**10. Even when the primary DB is 100% migrated, why wait before deleting KEK v4?**  
Backups, snapshots, archives, DR replicas, and offline consumers may still need `v4`. Run inventories and restore tests first.

**11. When `now == oldUseUntil`, is historical decrypt still allowed?**  
Under the half-open rule `now < oldUseUntil`, **no**. At the boundary timestamp, old-use ends.

**12. If a key is `COMPROMISED` prior to `oldUseUntil`, can scheduled old-use simply continue?**  
Not routinely. Execute containment and incident response, using only isolated approved recovery/migration workflows if needed.

**13. Must an old private signing key be kept just to verify historical signatures?**  
Usually **no**; verification relies on public keys, certificates, and trust history. Retire private signing keys rather than keeping signing rights alive.

**14. Why can renaming `recordId` break decryption even with the right DEK?**  
If `recordId` sits in AEAD AAD, the altered context mismatches the stored tag. Authorized re-encryption is required.

**15. How does CAS/optimistic locking help rewrap jobs?**  
It blocks workers from clobbering records modified concurrently; mismatched revisions trigger clean reload/reconciliation.

**16. Are non-exportable KMS keys immune to misuse?**  
No. Compromised credentials holding `Unwrap/Decrypt` can still abuse the API; enforce IAM, monitoring, and app authz.

**17. Should you stash a raw KEK copy in a file in case KMS goes offline?**  
No if prohibited by custody policy. Rely on approved provider HA/DR and backup/restore flows.

**18. Does 7-year data retention force 7 years of live online decrypt permissions?**  
Not necessarily. Periodic rewrap, recovery-only custody, or archival workflows balance risk and read needs.

**19. When can old-use close and v4 be destroyed?**  
After **zero valid dependencies remain** (or deliberate crypto-erasure is approved), backed by backup/restore drills, sign-offs, and audits.

**20. Why do safe old-key retention decisions require both Key Owners and Data Owners?**  
Key owners govern key protection and operations; Data owners govern business access, sharing, and retention mandates. Both views prevent premature destruction or endless key hoarding.

## Key Takeaways

**Retaining old keys to decrypt legacy data is foundational to safe cryptoperiods and rotation**: older key versions **stop protecting new data** while continuing **authorized historical decryption/unwrapping throughout their recipient-usage window**. Doing so safely requires **exact key IDs/versions, right algorithms, valid nonces/tags/AAD, tenant and record authorization, IAM/KMS/HSM operation controls, audits, and clear expiration**. Never assume KMS `Disabled` implies decrypt-only, never cache raw keys in app configs as emergency fallbacks, and never delete keys solely because aliases switched. To shorten old-key retention, **rewrap DEKs under newer KEKs when DEKs remain trustworthy**, or **replace DEKs and re-encrypt** on compromise, deprecated profiles, or AAD changes. Retire and destroy only after verifying **databases, backups, archives, DR, and all valid dependencies** with tested restores and formal approvals. Guiding rule: **never let old keys generate new exposure, never break required access to historical records, and never mistake key rotation for erasing already-leaked secrets**.
