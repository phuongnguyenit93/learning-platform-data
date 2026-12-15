# Re-wrapping DEK When Rotating KEK – Replacing the Data Key Protection Layer in Envelope Encryption

**Re-wrapping a DEK when rotating a KEK** is the process of **removing the current wrapping layer of a Data Encryption Key (DEK) using the old Key Encryption Key (KEK), then wrapping *that same DEK* again with the new KEK**, under appropriate protection and auditing conditions. In a pure re-wrap, **the DEK value does not change** and **the business data ciphertext also does not change**; only **the wrapped DEK and wrapping-related metadata** are updated.

This is an important technique in the **Envelope encryption** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module. It connects the key lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction** with KMS/HSM, symmetric cryptography, digital signatures, version management, access control, backup/DR, and auditing.

> **First distinction to remember:** **Rotating a KEK** means replacing the key that protects the DEK; **re-wrapping a DEK** means migrating the DEK's protection layer to the new KEK; whereas **rotating a DEK and re-encrypting data** means replacing the key that actually encrypts the data. Re-wrapping does not fix the case where **the DEK itself has been compromised**.

## 1. Why Do We Have DEK, KEK, and Re-wrap?

Suppose Billing Service encrypts one million invoices using AES-GCM. Each invoice or data group is encrypted with a **DEK**, while the DEK is encrypted or wrapped with a **KEK** managed by KMS/HSM.

If all data were encrypted with a single key, changing the key could force the system to decrypt and re-encrypt a large volume of data. **Envelope encryption** splits this into two layers:

- **DEK:** used for encrypting/decrypting data; for example, an AES-256-GCM key, usually existing in plaintext only in application memory when needed.
- **KEK:** used to **wrap/unwrap the DEK**; it can be a symmetric key protected inside KMS/HSM and not exported in plaintext to the application.
- **Wrapped DEK:** a representation of the DEK protected by the KEK, typically stored alongside the ciphertext.
- **Metadata:** key reference, version/format, encryption context, nonce/tag/AAD, and the relevant owner/tenant.

When the organization must move from **KEK v3 → KEK v4**, the old DEK may still remain an appropriate key for stored data. Re-wrapping allows replacing the DEK's protection layer without touching large ciphertexts.

### 1.1. Model Before and After Re-wrap

~~~mermaid
flowchart LR
    K3["KEK v3: old"] --> W3["Wrapped DEK-A (under v3)"]
    W3 -. "Secure unwrap / re-wrap" .-> W4["Wrapped DEK-A (under v4)"]
    K4["KEK v4: new"] --> W4
    DEK["DEK-A: unchanged"] --> DATA["AES-GCM ciphertext: unchanged"]
    W3 -. "Same DEK-A" .-> DEK
    W4 -. "Same DEK-A" .-> DEK
~~~

**What changes:** the wrapped DEK blob, KEK reference/version, rotation event, and possibly the encryption context used for the wrap operation.

**What does not change in a pure re-wrap:** the DEK bytes, the algorithm used to encrypt the data, the ciphertext, the nonce, and the data authentication tag.

**Important exception:** if the application has included **the KEK reference or old wrapped DEK inside the ciphertext's AAD**, changing that metadata can cause data authentication to fail. In that case, an appropriate AAD/migration design is required; do not modify fields arbitrarily and assume the ciphertext can still be decrypted.

## 2. How Do Re-wrap, Rotate KEK, Rotate DEK, and Re-encrypt Differ?

| Operation | Key Material Changes? | Data Ciphertext Changes? | Main Impact |
| --- | --- | --- | --- |
| **Rotate KEK** | New KEK; DEK may stay the same. | Does not change automatically. | Provides a new wrapping key for subsequent operations. |
| **Re-wrap DEK** | Protecting KEK changes; **DEK stays the same**. | Usually **no**. | Updates the wrapped DEK and wrapping-layer metadata. |
| **Rotate DEK** | **New DEK**. | Old data does not change automatically. | Requires rules for using the new DEK and how old data is read. |
| **Re-encrypt data** | May use a different DEK or a new scheme. | **Yes**, ciphertext/tag/nonce usually change. | Moves data to a new key/mode/format. |
| **Change KEK alias** | Does not necessarily change key material or DEK. | No. | Changes the pointer for new calls; does not prove old data has been migrated. |
| **Provider-managed key material rotation** | May replace internal KEK generations. | Depends on the service; usually already-encrypted data does not need to change. | The provider handles historical key versions under the API contract. |

**It is not the case that every KEK rotation mandates a re-wrap.** Some KMS services support rotating internal material within the same key object and can still read old encrypted data keys without requiring the application to update every blob. Re-wrapping is usually needed when **you want to stop depending on the old KEK object/version**, move to a new KEK in another scope, or meet specific operational/compliance goals.

### 2.1. Why Doesn't Re-wrap Solve a DEK Compromise?

Suppose an attacker has obtained **plaintext DEK-A**. When re-wrapping:

~~~text
Before:  WrappedDEK-A-v3 = Wrap(KEK-v3, DEK-A)
After:   WrappedDEK-A-v4 = Wrap(KEK-v4, DEK-A)

Data:    Ciphertext-A = AES-GCM-Encrypt(DEK-A, plaintext, ...)
~~~

If the attacker already knows **DEK-A**, replacing `Wrap(KEK-v3, DEK-A)` with `Wrap(KEK-v4, DEK-A)` **does not restore the confidentiality** of ciphertext protected by DEK-A. You must evaluate **generating a new DEK, re-encrypting data that still requires confidentiality**, and the impact of data copies or backups that may already have been read.

Similarly, if KEK v3 was compromised, you must evaluate **the wrapped DEKs under v3 that the attacker could access and unwrap**, rather than merely changing the KEK reference.

## 3. Two Ways to Perform Re-wrap and Trust Boundaries

Conceptually, re-wrapping consists of two steps: **unwrapping the DEK** from the old wrapping layer and **wrapping the same DEK** under the new wrapping layer.

### 3.1. Preferred Approach: Re-wrap or Re-encrypt Inside KMS/HSM

If the provider supports an appropriate operation, the application or migration worker sends the **old wrapped DEK**, source key/context, and destination key/context to KMS/HSM. The service transfers the protection layer within its trust boundary and returns the **new wrapped DEK**, without returning the **plaintext DEK** to the application.

~~~mermaid
sequenceDiagram
    participant W as Migration worker
    participant K as KMS/HSM
    participant D as Metadata store
    W->>D: Read wrapped DEK + old KEK ref/version
    W->>K: Rewrap(source, destination, blob, contexts)
    Note over K: Unwrap and wrap inside provider boundary
    K-->>W: New wrapped DEK + destination key ref
    W->>D: CAS update wrapped DEK + key ref/version
    D-->>W: Success or conflict
    Note over W: No need to receive plaintext DEK or decrypt ciphertext
~~~

**Benefits:** reduces the risk of the DEK appearing in application memory, crash dumps, profilers, or logs, while letting KMS/HSM enforce permissions and audit the operation.

**Limitations:** not every KMS has a direct re-wrap API; some APIs only support a subset of sources/destinations, key types, encryption contexts, regions, or accounts. You must check **the API contract, IAM conditions, and cross-provider portability**, and never assume every service can call `ReEncrypt` or `Rewrap` the same way.

### 3.2. Alternative Approach: Unwrap Then Wrap Inside a Controlled Process

If no suitable KMS-native re-wrap exists, the architecture may consider an authorized worker:

1. Call KMS/HSM to **unwrap/decrypt the wrapped DEK** using the old KEK.
2. Receive the **plaintext DEK in temporary memory** within an approved boundary.
3. Call the mechanism to **wrap/encrypt the key material** using the new KEK via a supported API.
4. Do not persist or log the plaintext DEK; minimize its lifetime in memory and restrict the worker's permissions.
5. Verify and update metadata atomically.

**Higher risk:** the DEK passes through the worker's runtime; you must control memory dumps, host permissions, debug logging, transport, credentials, and zeroization as far as feasible. For keys required **never to leave the HSM**, this approach is **invalid**; you must use secure HSM migration or redesign the approach.

Do not build a custom wrapping protocol based on an arbitrary AES chain. Use **an approved key-wrapping algorithm/API** (such as the KMS/HSM wrap mechanism) and understand the integrity properties of the wrapped key properly.

### 3.3. When Direct Re-wrap Is Not Possible

Certain situations require a different strategy:

- Migrating from **KMS A to KMS B** with no shared secure re-wrap path.
- The old KEK is **non-exportable**, and the provider does not support cross-provider unwrap/wrap inside an HSM.
- Key type, size, or algorithm is not permitted as source/destination for the same API.
- The old encryption context can no longer be reconstructed.
- The old KEK has been disabled/destroyed, making it impossible to unwrap dependent DEKs.
- The data AAD model binds directly to the wrapped DEK or key reference that needs to change.

In those cases, you may have to use an **approved HSM intermediary system, secure import/export**, or **re-encrypt data under a new DEK** according to an actionable recovery plan. **Do not assume "losing the old KEK" can be fixed by creating a new KEK**; if no path remains to decrypt the DEK, the ciphertext may become permanently unreadable.

## 4. Data Model for Safe Re-wrapping

An envelope record may have the conceptual structure:

~~~yaml
schemaVersion: "invoice-envelope-v1"
tenantRef: "tenant-A"
objectRef: "invoice-123"
dekRef: "dek-invoice-123"
dataAlgorithm: "AES-256-GCM"
nonce: "<encoded-96-bit-nonce>"
ciphertextWithTag: "<encoded-ciphertext-and-authentication-tag>"
wrapping:
  kekRef: "kms://prod/billing/kek-v3"
  kekVersionRef: "v3"
  wrappedDek: "<encoded-wrapped-data-key>"
  wrapContextVersion: "billing-wrap-context-v1"
recordRevision: 41
~~~

This is an **illustrative schema, not a standard schema of any KMS**. `wrappedDek` is the ciphertext of the **DEK**, not a plaintext key. `kekVersionRef` may be an internal governance version if the provider does not expose material versions.

When moving to v4, a new record may contain:

~~~yaml
wrapping:
  kekRef: "kms://prod/billing/kek-v4"
  kekVersionRef: "v4"
  wrappedDek: "<new-wrapped-dek-for-the-same-data-key>"
  wrapContextVersion: "billing-wrap-context-v1"
recordRevision: 42
~~~

**Do not change `ciphertextWithTag` and `nonce` in a pure re-wrap.** If they change, it is a larger migration and must clarify whether the DEK/ciphertext also changed.

### 4.1. Key Reference, Material Version, Alias, and Predecessor

| Concept | Example | Key Property to Remember |
| --- | --- | --- |
| **Logical key family** | billing-invoice-kek | Set of keys sharing the same purpose/owner. |
| **Provider key object** | kms://prod/billing/kek-v4 | Object provisioned by the provider. |
| **Material version** | v4 or provider version ID | Key material generation or verified logical identifier. |
| **Current alias** | billing-kek-current | Mutable pointer, not an immutable history. |
| **Predecessor** | v4 has predecessor v3 | Version replacement relationship, not a wrapping relationship. |
| **WRAPS edge** | KEK v4 wraps DEK-A | Protection relationship for a specific DEK. |
| **ENCRYPTS edge** | DEK-A encrypts invoice-123 | Relationship between the DEK and data ciphertext. |

**The predecessor of KEK v4 is KEK v3; the predecessor of DEK-A does not change because only re-wrap occurred.** DEK-A was not newly generated, so you should not pretend to create "DEK-A v2" if the actual key value remained the same.

### 4.2. Do Not Store Only the Current Alias

If an old record used KEK v3 while the application always calls `billing-kek-current` already pointing to v4, decryption capability depends on the KMS contract. Some providers automatically identify the key from the encrypted blob; others require the exact key object.

Therefore, **you must store the exact reference/version or a provider encrypted blob guaranteed to carry sufficient information**, and historical data read paths must be tested with **both old and new KEKs**.

### 4.3. Binding Metadata to Data

To prevent swapping a wrapped DEK into another record:

- The data's AEAD should bind **tenant, object ID, purpose, format, and DEK reference** into the AAD when the protocol allows.
- The KMS wrap context should bind **tenant/object/purpose** according to provider capabilities.
- The application layer must still check **authorization before Decrypt/Unwrap**, not rely solely on ciphertext.
- Context-sensitive metadata requires **integrity** by design; do not trust fields submitted freely by clients.

**Important:** ciphertext AAD should use identifiers **stable across KEK rotation**. If AAD includes `kekRef` or the current `wrappedDek` bytes, re-wrapping updates those fields and may render the data's AES-GCM tag **invalid**. In that case, you need schema versioning, an AAD/re-encryption migration, or another evaluated binding mechanism.

## 5. How Do Encryption Context, AAD, and Key Wrapping Differ?

These three concepts can interact, but must not be conflated:

| Component | Where Used? | Role |
| --- | --- | --- |
| **Data AES-GCM AAD** | When encrypting/decrypting application ciphertext with DEK. | Authenticates data context; AAD is not encrypted. |
| **KMS encryption context** | When calling KMS wrap/unwrap/re-encrypt APIs, if supported. | Binds KMS operations to contextual data and policies. |
| **Key reference/version** | In the registry, provider key object, or blob. | Indicates which KEK/DEK is being used, supporting rotation and audit. |

Example:

~~~text
Data AEAD AAD (stable per object):
  purpose = invoice-data-v1
  tenant  = A
  object  = invoice-123
  dekRef  = dek-invoice-123

KMS wrap context:
  purpose = invoice-dek-wrap-v1
  tenant  = A
  object  = invoice-123
  dekRef  = dek-invoice-123

Old KEK reference: kek-v3
New KEK reference: kek-v4
~~~

In this case, **the data AAD does not change**, and the context during re-wrap can remain unchanged if the provider requires it. **Some KMS services allow different source and destination contexts**, but you must verify the actual API, compatibility, and semantics.

**Do not put PII/secrets into the context just for debugging**: many providers may include the encryption context in audit logs. The context should typically use classified identifiers, not sensitive plaintext business data.

### 5.1. Data Authentication Must Remain Intact

When reading a record after re-wrap:

1. Check that the principal has permission for the object/tenant.
2. Look up metadata and identify the wrapped DEK, KEK reference/context according to format.
3. KMS/HSM unwraps the DEK using a key that is still permitted.
4. The application uses the **actual DEK** and exact AAD to **verify the AES-GCM tag**.
5. Return data only when both authentication and authorization are valid.

**A successful KMS Unwrap does not prove the end user has permission to read the invoice.** IAM controls the workload calling KMS; data authorization is a shared responsibility of the application and data owner.

## 6. Safe Process for Rotating KEK and Re-wrapping DEK

A **rotation runbook** should separate **preparation, switching new writes, migrating old data, reconciliation, retirement, and destruction**.

~~~mermaid
flowchart TD
    PLAN["Planning: scope, owner, inventory, risk"] --> PREP["Create KEK v4 in KMS, policy/backup/DR"]
    PREP --> READY["Verify API, permissions, region, consumer readiness"]
    READY --> SWITCH["Switch new writes to KEK v4"]
    SWITCH --> DUAL["Maintain reads via v3/v4 per policy"]
    DUAL --> REWRAP["Re-wrap old DEKs via approved KMS/HSM"]
    REWRAP --> CAS["Atomically CAS-update wrapped DEK + version"]
    CAS --> RECON["Reconcile DB, archive, snapshots, and failures"]
    RECON --> DECIDE{"Any valid dependencies on KEK v3 left?"}
    DECIDE -->|Yes| DUAL
    DECIDE -->|No| RETIRE["Retire/disable upon approval"]
    RETIRE --> DESTROY["Destroy when retention/recovery conditions allow"]
~~~

### 6.1. Phase A – Preparation

1. Identify the **KEK family/owner**, key IDs, versions, tenant/environment, and **reason for rotation**.
2. Query the **key inventory**: which wrapped DEKs, ciphertexts/backups, consumers, and archives still depend on the old KEK.
3. Create the **new KEK from an approved cryptographic random source** in KMS/HSM and record its version/predecessor.
4. Assign permissions to the migration worker: **source unwrap/re-encrypt-from** and **destination wrap/re-encrypt-to** per provider API; avoid admin, export, or delete permissions.
5. Verify the **backup/recovery** plan, restore tests, and the status of the new KMS key.
6. Check compatibility of **encryption context, schema, AAD, and SDK** with old/new data paths.
7. Configure **metrics and audit events** measuring progress, errors, success rates, and sensitive operations.

**Do not disable/delete the old KEK before starting migration**, unless an approved incident response plan requires emergency isolation and has accounted for losing data readability.

### 6.2. Phase B – Switch New Writes

Once KEK v4 is ready, move operations that **wrap new DEKs** to v4. New data should not continue depending on v3 just because an application has not updated its configuration.

During this phase:

- **Single-write (v4):** new writes use KEK v4.
- **Multi-version read:** read old records via v3 and new records via v4 according to verified key reference/format.
- **Metrics:** monitor whether any service is still creating wrapped DEKs under v3.
- **Consumer readiness:** every reader/restore path must understand the new format and key reference.

**Switching the current alias does not mean old DEKs have already been re-wrapped.** Re-wrapping the backlog is a separate task.

### 6.3. Phase C – Controlled Batch Re-wrapping

For each record belonging to v3:

1. Read the record along with its **revision** and verified key reference, wrap context, and tenant/object mapping.
2. Ensure the caller/migration worker is authorized to process the corresponding object/key family.
3. Call **KMS/HSM re-wrap** with source v3 and destination v4, keeping the DEK unchanged.
4. Validate the **response destination key identity**, blob format, status, and appropriate length; do not log the blob or DEK.
5. Update **wrapped DEK + KEK reference/version + record revision** in one atomic change.
6. If there is a version conflict, **do not overwrite** the record just modified by another worker; re-read and handle idempotently.
7. Write classified audit result/record ref without logging secrets; track failed records for retry.

For very large record sets, use **batches with rate/concurrency limits**, durable checkpoints, backoff, and controlled retries tailored to KMS API characteristics. Do not increase parallelism unboundedly just to finish quickly, because KMS has quotas, costs, and latency constraints.

### 6.4. Phase D – Reconciliation and Retirement

Do not rely solely on a process reporting "100% completed". Reconcile across:

- **Live DB:** are any wrapped DEKs still under v3 only?
- **Snapshots and backups:** do older backups need v3 to restore?
- **Archive/cold storage:** are there old records not in active tables?
- **Queues, caches, replicas:** do any consumers hold old versions?
- **Current write paths:** are any services still creating new wrapped DEKs under v3?
- **DR drills:** does restoring a historical backup using the right key/format succeed?
- **Policy/retention:** how long must old data be retained; are there legal holds or exceptions?
- **Audit:** what remains unreconciled, and who approved retire/disable/destroy?

**Retire/disable** is an operational state, whereas **destroy** permanently eliminates the ability to recover key material according to provider mechanisms. Only proceed to destruction when permissions, dependencies, and backups truly allow it.

## 7. Idempotency, Optimistic Concurrency, and Atomic Updates

Migration can run concurrently with an active read/write system. A re-wrap task may be retried due to a timeout **after KMS has already performed the operation** or after the DB write succeeded. You must design so that **retries do not corrupt records**.

### 7.1. Why Is Compare-and-Swap (CAS) Needed?

Suppose two migration workers simultaneously observe:

~~~text
recordId = invoice-123
kekRef = kek-v3
revision = 41
wrappedDek = W3
~~~

Worker A re-wraps into `W4a`, and worker B re-wraps into `W4b`. Although both blobs may wrap the same DEK, they are not necessarily byte-for-byte identical because wrapping mechanisms can use randomness.

If worker B unconditionally overwrites worker A's result, audit logs and metadata can easily drift; worse, if the application is simultaneously **re-encrypting data with a new DEK**, overwriting could cause the ciphertext and wrapped DEK **to no longer belong to the same DEK**.

Solution: update only when **the current revision still equals 41** and **the source KEK is still v3**. If CAS fails, discard the stale result and re-read the record before deciding next steps.

### 7.2. Example Conditional Update in the Database

~~~sql
-- Illustrative SQL only; parameters are bound, not string-concatenated.
UPDATE encrypted_object
SET wrapped_dek = :new_wrapped_dek,
    kek_ref = :new_kek_ref,
    kek_version = :new_kek_version,
    revision = revision + 1,
    rewrapped_at = :now
WHERE id = :record_id
  AND tenant_ref = :trusted_tenant_ref
  AND revision = :expected_revision
  AND kek_ref = :expected_old_kek_ref;
~~~

**Consider the operation complete only if the number of updated rows equals exactly 1.** When it is 0, the record may have been migrated by another worker, the key reference may no longer match the source, or the object may have changed; re-query metadata and handle per policy rather than **retrying blindly**.

**Do not update the wrapped DEK and KEK reference in two separate transactions**: the gap between them can cause a reader to use the wrong KEK to unwrap.

### 7.3. Cannot Execute a Single Atomic Transaction Across Both KMS and Database

KMS re-wrap and DB CAS are usually two separate systems without a shared distributed transaction. If KMS has already succeeded in re-wrapping but the DB write fails, the worker can **discard the new blob and retry from the old source**, provided KMS operation/retry policies permit it and the old KEK remains valid.

Record the **migration request/job ID**, checkpoint, attempts, and outcome; use retry backoff for transient errors, and distinguish **AccessDenied, context mismatch, key disabled, invalid ciphertext, quota, and DB conflict** errors.

**Do not treat every error as retryable.** A modified ciphertext or missing context should not be tried infinitely against different keys; quarantine the record and investigate.

## 8. Java 17: Coordinator Performing Re-wrap via KMS and CAS Metadata

The following example expresses a **safe orchestration path** for re-wrapping. It **does not wrap keys itself and does not receive a plaintext DEK**. The `KmsRewrapper` adapter only exposes `rewrap()` supported by the provider; if the provider lacks this operation, the architecture must choose another evaluated approach, **not pretend the API exists**.

`EnvelopeStore` is responsible for DB access and **atomic CAS**. The KMS adapter, store, and authorization checks are all **interfaces** that must be implemented by trusted systems in production.

~~~java
import java.util.Map;
import java.util.Objects;

public final class RewrapDekCoordinator {
    enum Result {
        MIGRATED, ALREADY_TARGET, SOURCE_MISMATCH, CONFLICT
    }

    // Object metadata; ciphertext and DEK remain unchanged.
    // Byte arrays require defensive copies in production.
    record EnvelopeRecord(
            String recordId,
            String tenantRef,
            String objectRef,
            String dekRef,
            String kekRef,
            String wrapContextVersion,
            byte[] wrappedDek,
            long revision) {}

    record WrappedKeyResult(
            String destinationKekRef,
            byte[] wrappedDek) {}

    interface KmsRewrapper {
        // Provider performs unwrap+wrap inside trust boundary
        // and does NOT return plaintext DEK to the worker.
        WrappedKeyResult rewrap(
                String sourceKekRef,
                String destinationKekRef,
                byte[] oldWrappedDek,
                Map<String, String> sourceContext,
                Map<String, String> destinationContext) throws Exception;
    }

    interface EnvelopeStore {
        EnvelopeRecord load(String recordId);

        // Durable CAS: atomically update wrappedDek, kekRef, revision
        // if ID/tenant, old revision, and old KEK still match.
        // Does not alter ciphertext, nonce, authentication tag, or DEK.
        boolean compareAndSwapWrap(
                EnvelopeRecord observed,
                String newKekRef,
                byte[] newWrappedDek);
    }

    interface Authorization {
        // Use authenticated workload identity/actor; do not trust
        // tenantRef/keyRef arbitrarily chosen by caller.
        void requireRewrapPermission(
                String actorRef, String tenantRef,
                String sourceKekRef, String targetKekRef);
    }

    private final KmsRewrapper kms;
    private final EnvelopeStore store;
    private final Authorization authorization;
    private final String sourceKekRef;
    private final String targetKekRef;

    // These refs must be approved by server configuration/registry.
    public RewrapDekCoordinator(
            KmsRewrapper kms, EnvelopeStore store,
            Authorization authorization,
            String sourceKekRef, String targetKekRef) {
        this.kms = Objects.requireNonNull(kms);
        this.store = Objects.requireNonNull(store);
        this.authorization = Objects.requireNonNull(authorization);
        if (sourceKekRef == null || sourceKekRef.isBlank()
                || targetKekRef == null || targetKekRef.isBlank()
                || sourceKekRef.equals(targetKekRef)) {
            throw new IllegalArgumentException("Invalid KEK migration pair");
        }
        this.sourceKekRef = sourceKekRef;
        this.targetKekRef = targetKekRef;
    }

    private static Map<String, String> wrapContext(EnvelopeRecord r) {
        // Follow the KMS context schema used during initial wrap.
        // These fields must be sufficiently stable and verified.
        return Map.of(
                "purpose", "billing-dek-wrap-v1",
                "tenant", r.tenantRef(),
                "object", r.objectRef(),
                "dekRef", r.dekRef());
    }

    public Result migrateOne(String actorRef, String trustedRecordId)
            throws Exception {
        EnvelopeRecord row = store.load(trustedRecordId);
        if (row == null) {
            throw new IllegalArgumentException("Unknown record");
        }

        authorization.requireRewrapPermission(
                actorRef, row.tenantRef(), sourceKekRef, targetKekRef);

        if (targetKekRef.equals(row.kekRef())) {
            return Result.ALREADY_TARGET; // Safe retry.
        }
        if (!sourceKekRef.equals(row.kekRef())) {
            return Result.SOURCE_MISMATCH; // Do not try arbitrary KEKs.
        }
        if (row.wrappedDek() == null || row.wrappedDek().length == 0
                || row.tenantRef() == null || row.tenantRef().isBlank()
                || row.objectRef() == null || row.objectRef().isBlank()
                || row.dekRef() == null || row.dekRef().isBlank()
                || !"billing-wrap-context-v1".equals(
                        row.wrapContextVersion())) {
            throw new SecurityException("Invalid envelope metadata");
        }

        Map<String, String> context = wrapContext(row);
        WrappedKeyResult result = kms.rewrap(
                sourceKekRef, targetKekRef,
                row.wrappedDek().clone(),
                context, context);

        if (result == null
                || !targetKekRef.equals(result.destinationKekRef())
                || result.wrappedDek() == null
                || result.wrappedDek().length == 0) {
            throw new SecurityException("Invalid KMS rewrap result");
        }

        // Store implementation must clone/check byte arrays
        // and guarantee true DB-level CAS, not check-then-put.
        boolean changed = store.compareAndSwapWrap(
                row, targetKekRef, result.wrappedDek().clone());

        return changed ? Result.MIGRATED : Result.CONFLICT;
    }

    // Do not call main with mock KMS/hard-coded keys; a real adapter
    // must only be implemented using an approved and tested KMS/HSM SDK.
}
~~~

### 8.1. What Does the Example Above Protect?

1. **No touching plaintext DEK:** the worker passes the **wrapped DEK** through KMS and does not encrypt data itself.
2. **Planned source/target KEKs fixed:** never takes an arbitrary key ID from a client payload.
3. **Authorization before KMS:** verifies that the actor has re-wrap permission for the tenant/source/destination; KMS IAM must also check independently.
4. **Stable context:** uses `tenantRef`, `objectRef`, `dekRef`, and `purpose` according to the defined format.
5. **No guessing across multiple keys:** accepts only records with the expected source KEK; other records are skipped or routed to another workflow.
6. **Provider result validation:** accepts only the expected destination key reference.
7. **CAS protects consistency:** if metadata changes between KMS re-wrap and DB write, does not overwrite blindly.
8. **Idempotency:** a record already at the target KEK is treated as needing no further migration.
9. **No ciphertext modification:** the Store interface only provides an operation to update wrap fields and revision.

### 8.2. What Is Still Missing Before Production

- **Real KMS adapter:** source/destination permissions, provider encryption context semantics, API quotas, retries, and response validation; no two providers can be assumed to share the same `rewrap()`.
- **Real Store:** schema, locking/CAS, transactions, immutable/copy-safe byte arrays, audit/event history, backup/restore, and record ownership.
- **Connection to data:** the code contains no ciphertext/tag to avoid confusing re-wrap with re-encrypt; the Store must ensure **DEK and ciphertext remain unchanged**.
- **Key material/version validation:** `targetKekRef` is assumed to be authoritative; if the provider returns version or other metadata, verify that as well.
- **Incidents and errors:** retry/backoff, dead-letter queue, classification, disabled target key, context mismatch, KMS outage, and rollback.
- **Data read testing:** unit tests or KMS re-wrap checks alone do not prove real data can be decrypted; perform decrypt/AEAD verification using authorized samples.
- **Monitoring:** progress metrics, principal/operation audits, and anomaly alerts without logging DEKs, KEKs, raw wrapped DEKs, or plaintext.
- **Security properties of wrap:** the adapter must guarantee rewrap **preserves the same DEK**; if it returns a new data key, that is a different operation incompatible with the code's assumptions.
- **Multi-tenant:** `recordId` lookup must be bound to verified permissions and tenant; never trust client-modified metadata.

**Security note:** Java `record` types containing `byte[]` **do not automatically provide deep immutability**. A real implementation needs cloning on input/output boundaries to prevent modification between validation and persistence; those bytes are wrapped keys and should not be logged.

## 9. How to Organize Migration on Large Datasets

Re-wrapping can involve **millions of wrapped DEKs**; each KMS call has its own latency, quota, cost, and access policy.

### 9.1. Separating Inventory, Coordinator, and Workers

~~~mermaid
flowchart LR
    INV["Key inventory: old key dependencies"] --> PLAN["Migration plan: source/target KEK, scope"]
    PLAN --> QUEUE["Job queue + checkpoint"]
    QUEUE --> W1["Worker A"]
    QUEUE --> W2["Worker B"]
    W1 --> KMS["KMS/HSM rewrap"]
    W2 --> KMS
    KMS --> CAS["CAS metadata update"]
    CAS --> METRICS["Progress, errors, audit"]
    METRICS --> RECON["Reconciliation and release of old KEK"]
~~~

**Some operational principles:**

- **Partition work** by tenant/key family/record ranges for easier tracking.
- **Limit concurrency** so you do not exhaust KMS quotas or degrade online system decryption capacity.
- **Durable checkpoints** so workers can resume after a restart.
- **Idempotency by record/source/target key**; re-running the same job must not corrupt data.
- **Backoff for transient errors**; route crypto/context/permission errors to a separate handling flow.
- **Remaining backlog metrics** broken down by source KEK/version and backup category, not only total tasks executed.
- **Event auditing** with owner, actor, reason/approvalRef, source/target key refs, and outcome.
- **Canary** a small dataset and verify the read path before scaling out.

Do not log full wrapped DEKs or plaintext into an error queue to "make retries easier". The queue only needs **record reference, migration plan ID, and classified metadata**; workers read blobs from controlled storage.

### 9.2. Statuses and Outcomes to Distinguish

| Result | Meaning | Action |
| --- | --- | --- |
| **MIGRATED** | CAS successfully wrote the new wrapped DEK. | Record audit, increment counter, continue. |
| **ALREADY_TARGET** | Record already uses the new KEK. | Idempotent success; do not call KMS again. |
| **CONFLICT** | Record changed between read and CAS. | Re-read, inspect lineage, then decide on retry. |
| **SOURCE_MISMATCH** | Does not belong to the plan's source KEK. | Do not try arbitrary KEKs; classify separately. |
| **CONTEXT_MISMATCH** | Cannot unwrap because context differs. | Quarantine record, verify original schema/context. |
| **ACCESS_DENIED** | IAM/key policy denied the call. | Fix permissions via process; do not fall back to another secret. |
| **SOURCE_KEY_DISABLED** | Old KEK cannot be used to unwrap. | Assess incident state and recovery path; do not re-enable automatically. |
| **KMS_UNAVAILABLE/THROTTLED** | Transient/quota error. | Retry with backoff and limits. |
| **INVALID_WRAPPED_DEK** | Blob invalid, tampered, or malformed. | Investigate integrity; do not write guessed results. |
| **RESTORE_DEPENDENCY_PENDING** | Backups/archives still need the old KEK. | Do not destroy yet; handle per retention/DR. |

**The goal is not 0 errors at all costs.** Some records **cannot be migrated automatically** because data or metadata is already corrupted. Publish the backlog and impact level before retiring/destroying the old key.

## 10. Variants and Tricky Edge Cases

### 10.1. Automatic KEK Rotation Inside the Same Key Object

If the provider automatically rotates material within the same key object and can still decrypt old blobs, **the application may not need to replace wrapped DEKs**. Application-level re-wrapping may still be required to limit dependency on historical ciphertexts/versions, but that must be **supported and observable via the provider**.

Do not invent a material version ID when KMS does not expose one. Inventory should record **the key object, rotation information exposed by the provider**, and unobservable limitations.

### 10.2. Suspected Compromise of KEK v3

This is not a routine scheduled rotation:

- Security teams may need to **immediately restrict operations on v3**.
- Migration workers may need permission to use v3 for re-wrapping; this is an **availability-vs-security conflict** requiring authoritative approval.
- If an attacker had **plaintext KEK v3** and old wrapped DEKs, they may already have extracted the DEK; moving blobs to KEK v4 **does not revoke the attacker's existing access** to old DEKs/ciphertexts.
- If only **KMS API permissions** were leaked rather than key material, investigate which `Decrypt/Unwrap` calls occurred and which data was actually accessed.
- If the scope includes DEK compromise, **rotate the DEK + re-encrypt** or take other measures based on damage assessment.

**Do not design a runbook stating "re-wrap = handles any compromise".** Response level must depend on **what secret was exposed, when, logs, inventory, and the attacker's access to ciphertext**.

### 10.3. Multiple Wrapped Copies of the Same DEK

A DEK may be wrapped under **multiple KEKs** for DR or multi-region purposes. If both `W3` and `W4` are kept simultaneously, policy must clarify:

- Which copy is **active** for reading?
- Is the old copy still needed for backup/restore?
- Who is allowed to add another recipient/wrapping key?
- When crypto-shredding is required, which wrapping paths must all be destroyed?
- Could one copy be re-wrapped while another copy in a different archive is forgotten?

**A new wrapped DEK does not invalidate old wrapped DEKs.** As long as KEK v3 still exists and blobs under v3 remain, the DEK can still be unwrapped through that path.

### 10.4. Multi-Region and Cross-Account

KMS key resources and wrapped blobs may depend on **region, account, provider, or protection domain**. If migrating to v4 elsewhere:

- Check whether source/target APIs allow **cross-region/cross-account** transfers.
- Verify **workload identity, network boundaries, key policies, and grants** on both sides.
- Distinguish a **replicated key** from a **different key object**: identical names do not prove identical material.
- Verify the DR plan has data copies and wrapped DEKs **compatible with the recovery region's KEK**.
- Never export a plaintext DEK over an unapproved channel to compensate for a missing API.

### 10.5. Changing the Key-Wrapping Algorithm

If changing from one wrapping mechanism to another, metadata must record the **algorithm/format version and necessary parameters**. Do not assume all wrapped DEKs share the same structure. KMS/HSM APIs must ensure **authentication/integrity** of the wrapping layer and enforce key usage restrictions.

Do not treat re-wrap as "re-encrypting arbitrary bytes": the wrapped payload must be valid **DEK material** per the protocol. If key size, purpose, or provider restrictions are incompatible, you cannot simply overwrite `algorithm=...` in metadata to make it valid.

### 10.6. AAD Including the Old KEK Reference

This is a critical scenario: AES-GCM ciphertext was created with AAD containing `kekRef=kek-v3`. Re-wrapping the blob and updating metadata to `kek-v4` causes the recomputed AAD to differ, and **tag verification will fail**.

Possible handling approaches include:

- **Preserve the original AAD** in a field independent of the current KEK, following a pre-designed schema.
- **Define a new format version** separating stable AAD and wrapping metadata; migration must accurately verify old data.
- When AEAD-protected AAD must change, **decrypt and re-encrypt the data with the new AAD** under an approved process.

**Do not skip the GCM tag** just to "push through" a migration. A tag error is an integrity protection failure, not a minor warning.

## 11. Backup, Restore, Retention, and Destroying Old KEK

A live record may already be re-wrapped to use v4, while a **snapshot from last month** still contains wrapped DEKs under v3. Deleting v3 could render that snapshot **unrecoverable**.

### 11.1. What Must Be Reconciled

| Data Source | Question to Answer |
| --- | --- |
| **Primary database** | Are any records still referencing source KEK v3? |
| **Read replicas/cache** | Are any old records or application versions using v3? |
| **Object storage/cold archive** | Are there wrapped DEKs in long-lived files not covered by migration? |
| **Snapshots/backup** | After restore, are there enough KEK/material versions to open the DEKs? |
| **Recovery region** | Does KEK v4 or a valid recovery path exist? |
| **KMS/HSM backups** | Does the provider retain v3; what are the permissions/retention/destruction rules? |
| **Audit/event history** | Is there evidence of who re-wrapped and which failures remain unresolved? |
| **Legal hold/retention** | How long must old data be kept; are there exceptions? |

**Backup policy** must follow **data recoverability**, not just key registry state. If retention requires restoring v3 snapshots, you may need to keep protecting v3 or proactively **migrate snapshots** before destruction.

### 11.2. RPO/RTO During Migration

**RPO** is the amount of state that can be lost; **RTO** is the recovery time objective. Consider a recovery point consisting of **consistent data and key metadata**:

- Data snapshot has wrapped DEK v4, while recovery KMS only has v3: unreadable.
- Data snapshot has wrapped DEK v3, while KEK v3 is destroyed: unreadable.
- DB record is updated to v4 while `wrappedDek` is still the v3 blob due to non-atomic write: unwrap may fail.
- Restoring current alias while omitting key version: may call the wrong key.

**DR drills must test authorized real data or representative samples with old/new key versions**, not merely check that the KMS endpoint returns API health OK.

### 11.3. Re-wrap vs. Crypto-Shredding

**Crypto-shredding** requires that no valid decryption path remain for the data. Re-wrapping merely changes how the **same DEK** is protected and does not make data unreadable; on the contrary, it can increase read paths if both W3 and W4 are retained.

When **destroying KEK v3** is requested, the organization must inventory copies and dependencies still using it; when **destroying a DEK to make data unreadable** is requested, examine **all DEK copies, wrapped copies, escrow, plaintext exports, and KMS backups** within control scope.

**Do not claim crypto-shredding is complete** merely because an alias, a wrapped DEK blob, or an inventory record was deleted.

## 12. IAM, KMS Policy, Separation of Duties, and Audit

Migration workers need special but bounded permissions.

### 12.1. Recommended Permission Separation

| Role | Necessary Permissions | Should Not Have by Default |
| --- | --- | --- |
| **Application writer** | Generate/wrap new DEKs under KEK v4. | Access to all keys or policy modification. |
| **Application reader** | Unwrap/Decrypt with permitted key versions for authenticated data. | Bulk re-wrap permissions or DeleteKey. |
| **Re-wrap worker** | Source unwrap/re-encrypt-from and destination wrap/re-encrypt-to scoped to specific API, key IDs, and context. | Export KEK, Sign, modify key policy, delete key, read all tenants. |
| **Security approver** | Approve version transition plans, revoke/retire/destruction. | Execute the entire flow unilaterally without operations. |
| **KMS/HSM operator** | Administer key states/availability/backup within scope. | Unnecessary access to business plaintext data. |
| **Auditor** | View filtered events, policies, and evidence. | Plaintext DEK/KEK or KMS cryptographic permissions. |

Migration worker permissions can be **JIT, scheduled, and scoped** if supported by the platform. Once migration completes, revoke grants/sessions and verify no overly broad key policies remain inadvertently.

### 12.2. What Should Audit Record?

Example of a filtered event:

~~~json
{
  "eventType": "DEK_REWRAP_COMPLETED",
  "migrationPlanRef": "billing-kek-v3-to-v4",
  "recordRef": "opaque-invoice-ref",
  "sourceKekRef": "billing-kek-v3",
  "destinationKekRef": "billing-kek-v4",
  "actorRef": "approved-migration-worker",
  "operation": "REWRAP",
  "outcome": "MIGRATED",
  "policyVersion": "billing-key-policy-v6",
  "correlationId": "opaque-request-id"
}
~~~

**Do not log plaintext DEKs, KEKs, full wrapped DEKs, KMS import tokens, data ciphertexts, or HSM recovery shares.** Even key IDs and record IDs are metadata requiring permission classification.

### 12.3. Why Must Operation and Provenance Be Controlled?

Someone with `Decrypt`/`Unwrap` permissions can compromise data confidentiality if abused. KMS-native re-wrap limits **returning plaintext DEKs to applications**, but **re-wrap permission itself** can also be abused to re-wrap a DEK under a destination key controlled by an attacker.

Therefore, source/destination **must not be supplied arbitrarily by clients**; they must come from an approved plan/authoritative registry. KMS policy must constrain **source key, destination key, principal, and conditions genuinely supported by the provider**.

## 13. Migration Testing and Acceptance Criteria

A plan is not considered complete merely because one KMS call reported success.

### 13.1. Required Tests

| Scenario | Expected Outcome |
| --- | --- |
| Record under KEK v3, valid AES-GCM data | Re-wrap to v4, ciphertext/nonce/tag unchanged, decrypts properly. |
| Record already at v4 | Do not call KMS again, report `ALREADY_TARGET`. |
| Record belongs to another KEK | Do not try other keys, report `SOURCE_MISMATCH`. |
| CAS conflict with another worker | Do not overwrite metadata, reload and evaluate. |
| Consumer writing new data | New writes use v4; old data remains readable per policy. |
| Wrong source encryption context | KMS rejects, blob/metadata unchanged. |
| No permission on target KEK | AccessDenied, no fallback to hard-coded key. |
| Modified wrapped DEK blob | KMS rejects via integrity check, record quarantined. |
| Modified ciphertext/AAD | AES-GCM tag verification fails; never skipped. |
| KEK v3 disabled before full migration | Worker reports blocker, restore plan reviewed. |
| KMS timeout after re-wrap succeeded | Idempotent retry; does not corrupt active record. |
| DB write fails after KMS success | New blob not committed; v3 record remains readable per policy. |
| Pre-rotation snapshot | Restorable under old KEK per retention or migrated snapshot. |
| Compromised DEK | Do not claim re-wrap completion means data is safe. |
| Signing key rotated | Do not confuse with DEK re-wrap; verifier trust handled separately. |
| Multi-tenant tampered record | Never re-wrapped or unwrapped outside permitted scope. |
| Logs and traces inspected | Contain no raw DEK/KEK, private keys, or unnecessary blobs. |

### 13.2. Suggested Completion Criteria

- All **new writes** switched to KEK v4 and monitored.
- The v3 migration backlog processed, with **exceptions explicitly listed**.
- Counts across DB, archives, snapshots, and inventory **reconciled**.
- Decrypt/AEAD verification tested with representative data across key versions.
- Restore drills and recovery paths meet RPO/RTO policy.
- Key v3 only retired/disabled after owner/security approval; **destruction is a separate decision**.
- Temporary KMS IAM grants revoked; audits and evidence retained per retention rules.
- If a compromise incident occurred, consequences of **DEK/KEK exposure** are assessed outside the scope of re-wrap.

## 14. Real-World Scenario: Billing Migrating KEK v3 to v4

A payment platform has:

- **Billing Service:** encrypts invoices using AES-GCM with DEKs.
- **Payment Service:** signs events using an Ed25519 private signing key in KMS/HSM.
- **Ledger Service:** verifies signatures based on trusted public keys and business rules.

Only the **Billing KEK** is in scope for re-wrap in this scenario; Payment's Ed25519 signing key belongs to a different family and **has no predecessor or WRAPS relationship with Billing DEKs**.

### 14.1. State Before Rotation

~~~text
Billing:
  1,200,000 invoice records
  live records: 1,000,000
  archive records: 200,000

KEK: billing-kek-v3
DEK: per-invoice or partitioned per policy
Data: AES-GCM ciphertext + nonce/tag + wrapped DEK(v3)
Backup: historical snapshots still need v3
~~~

Numbers are for **scenario illustration only**, not real system metrics. Inventory must verify numbers through authoritative sources.

### 14.2. Migration Plan

1. Security and Billing owner confirm the rotation is **scheduled**, not a DEK compromise.
2. KMS/HSM creates KEK v4, attaches predecessor v3 in the key registry, and applies least-privilege IAM.
3. Billing switches **new writes to v4**, while still reading old data via v3.
4. Migration worker fetches v3 records in batches, calls KMS-native re-wrap, and CAS-stores v4 blobs.
5. On authorized samples, Billing decrypts data before/after and verifies ciphertext/tag did not change.
6. Reconcile live database and archives, and run a restore drill for backups with key v3.
7. If backups must retain v3 per retention, **do not destroy v3 yet**, even though live records already use v4.
8. Revoke temporary re-wrap permissions, store audits, and schedule follow-up reconciliation.

### 14.3. What If KEK v3 Is Later Discovered to Be Compromised?

Reclassify from **scheduled rotation** to **incident response**:

- Investigate whether an attacker accessed wrapped DEK v3 and corresponding ciphertexts.
- Distinguish **key material exposure** from **credential with KMS API permissions exposure**.
- Identify which DEKs may have been unwrapped/read and which data needs **DEK rotation/re-encryption**.
- Do not conclude ciphertexts are safe again merely because wrapped DEKs are now under v4.
- Restrict permissions on v3 and handle copies/backups per authoritative security decision.

### 14.4. Comparison with Payment Signing Key Rotation

When Payment rotates signing key **S1 → S2**, what must be done is publish public key S2, update verifier trust, sign new events with S2, and evaluate S1 signatures per policy. **Do not call that a DEK re-wrap.** Both rotation types require separate inventories and audits to avoid confusion between **protecting data confidentiality** and **authentic provenance of digital signatures**.

## 15. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Assuming KEK rotation automatically re-wrapped all DEKs | Old wrapped DEKs remain in DB/backups. | Separate inventory and migration; check provider semantics. |
| Treating re-wrap as data re-encryption | Miscalculates effort, security, and ciphertext state. | Distinguish unchanged DEK from DEK rotation. |
| Only changing `kekRef` field to v4 | DEK blob is still under v3; unwrap fails. | Atomically update blob and key ref. |
| Moving an old wrapped DEK into another record | Tenant/object/dek context mismatch, record-swapping risk. | AAD/context binding and authorization. |
| Data AAD includes old `kekRef` updated inconsistently | AES-GCM tag validation fails. | Stable AAD or re-encryption via schema migration. |
| Disabling/destroying KEK v3 before reconciliation | Cannot unwrap old DEKs. | Check read compatibility, backups, and retention before retirement. |
| Re-wrapping by exporting raw KEK | Breaks KMS/HSM boundary and increases exposure risk. | KMS-native re-wrap or approved secure workflow. |
| Calling re-wrap to a client-supplied destination | DEK could be wrapped with an attacker-controlled key. | Target key allowlist and IAM policy at provider. |
| Granting worker `*` permissions on KMS | Workload can Sign/Decrypt/Delete out of scope. | Least privilege and JIT scoped grants. |
| Logging plaintext DEK or full KMS response | Secret leakage through observability. | Typed audit events, no raw key/blob. |
| No CAS when two workers migrate concurrently | Metadata overwritten, possibly mismatched with DEK/ciphertext. | Optimistic concurrency and atomic updates. |
| Infinite retries on context mismatch | Increases cost and masks corruption. | Classify errors, quarantine, investigate original schema. |
| Trusting KMS ReEncrypt supports every source/target | API fails cross-provider/region/key type. | Verify capabilities and test adapter. |
| Re-wrapping a compromised DEK and declaring data safe | Attacker holding the DEK can decrypt old ciphertexts. | Assess DEK rotation/re-encryption, incident response. |
| Scanning only live DB, forgetting archives/snapshots | Cannot restore once old KEK is destroyed. | Dependency graph and restore drills. |
| Failing to close old new-write paths | New records under v3 continue appearing after migration. | Single-write v4 and alert on legacy writers. |
| Using alias as the sole material version | Wrong rotation history, unable to locate old keys. | Record trusted key references and version metadata. |
| Treating `MIGRATED` status as data verification | Has not checked AAD/tag and read compatibility. | Negative tests and representative decrypt checks. |
| Assuming non-exportable prevents abuse | An actor with API permissions can still unwrap/re-wrap. | Scoped policies, workflow approvals, audit. |
| Deleting old wrapped DEK and claiming crypto-shredding | Copies of DEK/KEK and plaintext may still exist. | Inventory all recovery paths and dependencies. |

## 16. DEK Re-wrap Design Checklist

Before performing rotation, verify:

1. **Goal:** why is the KEK changing and is re-wrapping individual DEKs genuinely required?
2. **Compromise status:** is there evidence the DEK or KEK was exposed? Does pure re-wrap meet security objectives?
3. **Provider API:** within what boundary does KMS/HSM support re-wrap; are there source/target restrictions?
4. **Source/target trust:** do key references, versions, and the migration plan come from an approved registry?
5. **Identity/IAM:** does the migration worker have least privilege without ExportKey/Destroy permissions?
6. **DEK handling:** is returning plaintext DEKs to the application avoided when the provider supports native re-wrap?
7. **Schema:** are wrapped DEK, key reference/version, record revision, and context completely stored?
8. **AAD:** does AES-GCM data bind KEK ref or old wrapped blobs into AAD? If so, how does migration handle it?
9. **Authorization:** does the application/worker verify tenant and object before the KMS operation?
10. **New writes:** have all writers switched to the new KEK before backlog migration runs?
11. **Read path:** can it read v3 and v4 per policy and handle disabled/revoked keys properly?
12. **Concurrency:** are wrapped DEK and key ref/version updated in one CAS/transaction?
13. **Idempotency:** do retries after timeout or conflict keep data consistent?
14. **Batching:** are KMS quotas, concurrency, cost, and error-based backoff bounded?
15. **Observability:** are migration audits, error codes, and metrics recorded without logging raw DEK/KEK/blobs?
16. **Dependencies:** have databases, archives, snapshots, queues, replicas, consumers, and backups been inventoried?
17. **DR:** do restore points synchronize data snapshots with key/material versions?
18. **Verification:** is sample decrypt/AEAD verification tested with unchanged DEK and unchanged ciphertext?
19. **Retirement:** are conditions to retire/disable/destroy v3 approved by owner/security?
20. **Cleanup:** have temporary grants been revoked, absence of new v3 writes verified, and evidence archived?

## 17. Self-Check Questions

1. How do **DEK** and **KEK** differ in their roles within envelope encryption?
2. When re-wrapping a DEK from KEK v3 to v4, which bytes change and which bytes stay the same?
3. Why is re-wrap not always necessary when a provider rotates key material internally?
4. What advantage does KMS-native re-wrap have over unwrap+wrap in the application?
5. If KMS does not support cross-provider rewrap, can you export raw KEKs yourself to complete it?
6. How does **re-wrapping a DEK** differ from **rotating a DEK / re-encrypting ciphertext** in cost and risk?
7. Why does re-wrapping the same DEK fail to protect ciphertexts when the DEK has already been compromised?
8. How does `predecessor` between KEK v3/v4 differ from the `WRAPS` relationship between KEK v4 and DEK-A?
9. If AES-GCM data AAD contains `kekRef=v3`, what happens when only metadata is updated to v4?
10. Why must clients never choose the destination KEK for re-wrap themselves?
11. Why must the application still check tenant authorization before KMS Decrypt/Unwrap?
12. If two workers re-wrap the same record concurrently, what problem does CAS solve?
13. What should be done if KMS re-wrap succeeds but DB CAS fails?
14. Should `context mismatch`, `AccessDenied`, and `KMS throttling` errors use the same retry strategy?
15. Why might an old backup snapshot still need KEK v3 even though the live DB already uses v4?
16. Does deleting the current alias mean all old key material is destroyed?
17. Does a non-exportable key guarantee a principal cannot abuse ReEncrypt/Decrypt permissions?
18. Is a migration marked completed sufficient to prove AES-GCM ciphertexts still verify?
19. Why is changing signing key S1 to S2 not called a DEK re-wrap?
20. What information should KMS audit logs record to investigate re-wrap without exposing secrets?

**Key takeaway:** **Re-wrapping a DEK when rotating a KEK** moves **the same DEK** under the protection of **a new KEK**, typically **without touching data ciphertext**. Executing it safely requires combining **supported KMS/HSM APIs, clear key references/versions and predecessors, stable encryption context/AAD, authorization and auditing, idempotency + CAS, new-write cutover, inventory/backup reconciliation, and restore drills**. If **the DEK has been compromised**, re-wrap is **not enough**: evaluate **DEK rotation, re-encryption, and incident response**. Only retire or destroy the old KEK when no dependencies truly require a recovery path and key lifecycle approval has been obtained.
