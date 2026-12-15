# Reading with an Old Key: Safely Reading Historical Data After Rotation

Suppose the **Customer Data Service** encrypts records using AES-256-GCM. Last month, the service used **DEK-v3**; this month, under the rotation policy, all new data is encrypted with **DEK-v4**. Users still need permission to read a record created last month. If the application only knows the alias **current-key → v4** and tries to decrypt v3 ciphertext using v4, the operation will fail. If the operations team deletes v3 immediately after rotation, old records can become **permanently unrecoverable**.

The solution is not to **keep using v3 for new encryptions forever**. We need to separate two permissions:

- **New Write/Encrypt:** only the currently approved key version that is still within its **originator-usage cryptoperiod**.
- **Historical Read/Decrypt:** the key version that actually protects the old data, still permitted for use within its **recipient-usage period** and under access policy.

This is the meaning of **Reading with an old key** in the **Cryptoperiods and Rotation** chapter: the system **switches to a new key for new data** while still maintaining a **controlled, bounded, and auditable read path** for valid ciphertexts created under old keys.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this knowledge directly connects the key lifecycle—from **generation, distribution, storage, usage, rotation, and revocation to destruction**—with **AES-GCM, KEK/DEK, envelope encryption, KMS/HSM, IAM, digital signatures, auditing, and backup/DR**. The most critical problem is balancing **availability of valid data** against **not continuing to create more data dependent on a key whose new-use period has expired**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **rotation does not mean deleting the old key**, and distinguish **Encrypt with a new key** from **Decrypt with a historical key version**.
2. Distinguish **the cryptoperiod for protecting new data** from **the key usage period for processing historical data**, without confusing them with ciphertext retention.
3. Design a **single-write / multi-read** architecture (also called dual-read when two versions exist) along with an **immutable key ID/version** in the envelope.
4. Distinguish **read-only old key**, **retired key**, **disabled/suspended key**, **compromised key**, and **destroyed key**, avoiding turning read-only into unrestricted data access.
5. Design the read path for **DEK rotation, KEK rotation, rewrap, and re-encrypt**, including AAD, nonce, authentication tag, and encryption context.
6. Understand **KMS/HSM** behavior when key aliases or key material rotation change, as well as the limits of provider-defined key versions.
7. Manage **IAM, tenant/resource authorization, key caching, auditing, retention, restore, and migration** for data encrypted long ago.
8. Run a **Java 17** example that allows reading old ciphertext with the right v1 key, writing new data with v2, rejecting writes with v1, and rejecting tampered or cross-tenant data.

## 2. The Problem: Why Is Reading with an Old Key Necessary?

### 2.1. A Realistic Timeline

~~~text
Day 01:
  DEK-v1 ACTIVE
  Record A is Encrypted with DEK-v1

Day 30 (rotation):
  DEK-v2 ACTIVE for new Encrypt
  DEK-v1 READ_ONLY for Decrypt of historical records
  Record B is Encrypted with DEK-v2

Day 45:
  Read Record A -> resolve DEK-v1 -> Decrypt + verify tag
  Read Record B -> resolve DEK-v2 -> Decrypt + verify tag
  Write Record C -> DEK-v2 only

Day 90 (after migration, if applicable):
  Record A has been re-encrypted to DEK-v2
  No data/backups still need DEK-v1? Must be verified.
  Only when retention, backups, and policy permit can destroying v1 be considered.
~~~

The milestones above are **illustrative only**, not a mandatory recommendation to rotate keys every 30 or 90 days. A **cryptoperiod** must be determined from the algorithm, invocation volume, data sensitivity, operating environment, regulatory requirements, and organizational policy.

### 2.2. Three Pieces of Information That Determine the Key to Use

To open a historical ciphertext, the application needs to know:

1. **Under what material was the ciphertext created?** Key ID/version (or a provider ciphertext blob containing sufficient equivalent information).
2. **Is that material still available and permitted for Decrypt?** Key state, cryptoperiod, IAM/grants, and retention.
3. **Does the decryption context still match?** Algorithm, nonce/IV, authentication tag, AAD/encryption context, format version, and tenant/record scope.

If any of these groups of information is missing, the read operation may fail. **A single current alias string** cannot replace all historical metadata.

### 2.3. What Happens If Only the Current Key Is Stored?

~~~mermaid
flowchart TD
    D["Read historical record"] --> M["Load ciphertext + metadata"]
    M --> Q{"Has immutable keyRef/version?"}
    Q -->|"Yes"| R["Resolve exact historical key material"]
    Q -->|"No"| A["Only current-key alias exists"]
    A --> X["Alias already points to new key version"]
    X --> F["Authentication failure / loss of decryption capability"]
    R --> P{"Key permitted for historical Decrypt?"}
    P -->|"No"| N["DENY / incident / recovery workflow"]
    P -->|"Yes"| V["AEAD verify + Decrypt with exact context"]
    V --> O["Return plaintext to authorized caller"]
~~~

**Do not "try all keys"** to compensate for missing metadata: doing so incurs high cost, turns the service into a **key enumeration/decryption oracle**, and makes auditing difficult. The system should store a **key reference determined from the persisted data**, with a separate migration policy for legacy records lacking a version.

## 3. Cryptoperiod: Write Period Differs from Read Period

### 3.1. Originator-Usage and Recipient-Usage

In key management, two perspectives must be separated:

- **Originator-usage period:** the time span during which a key is used to **create new cryptographic protection** (e.g., Encrypt new data, Generate new MAC, or Sign new content).
- **Recipient-usage period:** the time span during which a key or associated object is used to **process previously protected information** (e.g., Decrypt old ciphertext, Verify historical MAC/signatures), depending on algorithm design and trust policy.

These intervals can **differ**, especially when an organization retains archives longer than its rotation cycle. For public-key signatures, the **public verification key and trust evidence** may need to be maintained beyond the time the **private key is permitted to sign new content**.

### 3.2. Cryptoperiod Does Not Mean Retention

| Concept | Question | Example |
|---|---|---|
| **New-use cryptoperiod** | Until when is the key allowed to perform new Encrypt/Sign? | DEK-v1 stops Encrypt after v2 becomes Active |
| **Historical-use period** | Until when is it allowed to Decrypt/Verify old data? | Reading old records while within retention |
| **Data retention** | How long must the ciphertext/record exist? | Invoices retained per business policy |
| **Key retention** | Which material/backups must be kept to open data? | Retaining DEK/KEK versions linked to archives |
| **IAM grant/session TTL** | How long does a principal have permission to use the key? | Short-lived service token |
| **Cache/lease TTL** | How long does a temporary plaintext DEK stay in memory? | Lease for a single request/batch |
| **Provider deletion waiting period** | When does a destroy command actually take effect? | Per provider lifecycle |

**You cannot decide a key's destruction date solely from the expiration date of new Encrypt operations.** You must also inspect existing ciphertexts, EDKs, backups, legal holds, Verify requirements, key escrow, and all recovery paths.

### 3.3. Key States: Conceptual Model

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Generate/import key
    PRE_ACTIVE --> ACTIVE: Approve, provision
    ACTIVE --> READ_ONLY: Rotate new-use key
    ACTIVE --> SUSPENDED: Pause/key incident
    READ_ONLY --> SUSPENDED: Risk review
    SUSPENDED --> READ_ONLY: Approved historical use
    SUSPENDED --> COMPROMISED: Confirm material exposure
    READ_ONLY --> DESTROYED: Dependencies cleared
    COMPROMISED --> DESTROYED: Remediation + retention review
    DESTROYED --> [*]
~~~

**This is not the state table of a specific KMS.** Some providers do not have a native **READ_ONLY** state per key version. Applications may have to enforce **no new Encrypt** at the policy/gateway layer, while the provider only offers enabled/disabled states or distinct IAM permissions. Once **COMPROMISED**, you do not simply "allow reads because old data is still needed": you need incident response, exposure assessment, and a safe recovery path.

### 3.4. Operation Permission Matrix

| Logical key state | New Encrypt/Sign/Wrap | Historical Decrypt/Verify/Unwrap | Notes |
|---|---|---|---|
| **PRE_ACTIVE** | No | No, except controlled testing | Not yet approved |
| **ACTIVE** | Allowed if purpose, IAM, and cryptoperiod match | Allowed if authorized | Does not mean every principal can use it |
| **READ_ONLY / RETIRED** | **No** | **Possible**, per retention and policy | Requires immutable keyRef/version |
| **SUSPENDED / DISABLED** | No | Usually blocked or heavily restricted per provider/incident | Do not bypass for availability |
| **COMPROMISED** | No | Per incident/trust policy, not auto-allowed | May require rotate/re-encrypt |
| **DESTROYED** | No | No using destroyed material | Backups/escrow may still exist |

Importantly, **a service must not infer authorization from state alone**. Historical Decrypt also requires the right **principal, tenant, record ownership, key purpose, and key version**.

## 4. Single-Write / Multi-Read Architecture

### 4.1. Only One Write Key, Multiple Historical Read Keys

~~~mermaid
flowchart TD
    W["New write / Encrypt request"] --> AW["Resolve ACTIVE write-key version"]
    AW --> WV["Validate IAM, purpose, tenant, cryptoperiod"]
    WV --> ENC["Encrypt AES-GCM, fresh nonce, content AAD"]
    ENC --> P[("Persist ciphertext + immutable keyRef/version")]
    R["Read existing record"] --> LOAD[("Load ciphertext + keyRef/version")]
    LOAD --> KR["Resolve historical key from trusted registry"]
    KR --> AUTH["Authorize principal, tenant, record, historical-use state"]
    AUTH --> DEC["AEAD Verify + Decrypt"]
    DEC --> OUT["Return plaintext by business policy"]
~~~

A two-version rotation cycle can work as follows:

~~~text
writeKey = DEK-v4       // new Encrypt only
readKeys = {DEK-v3, DEK-v4}  // Decrypt exact version of the record

Encrypt(newData):
    version = writeKey.version
    Encrypt(newData, writeKey, uniqueNonce, AAD)
    Persist(version, nonce, ciphertext/tag)

Decrypt(existingRecord):
    version = existingRecord.keyVersion
    key = ResolveTrustedKey(version)
    CheckHistoricalUse(key, principal, tenant, record)
    AEAD_Decrypt(key, nonce, ciphertext/tag, AAD)
~~~

**"Multi-read" does not mean one request tries v3, v4, v5 in sequence.** It means the system has **the capability to decrypt data across multiple versions**, while **each record selects only the exact key version recorded for it**.

### 4.2. Write Path and Read Path Should Separate Permissions

| Principal | Typical new permissions needed | Permissions not granted by default |
|---|---|---|
| **Customer Data Writer** | Encrypt/GenerateDataKey/Wrap under active key per tenant | Unwrap all historical EDKs |
| **Customer Data Reader** | Decrypt/Unwrap valid key versions for authorized records | New Encrypt with retired key |
| **Migration worker** | Historical Decrypt + new Encrypt/Rewrap per approved job | Arbitrary cross-tenant Decrypt, Export root key |
| **Key administrator** | Rotate/UpdatePolicy/Disable with approval | Reading business plaintext solely due to key management |
| **Independent auditor** | View key ID/version, usage, state, policy revisions | Raw DEK/KEK, Sign/Decrypt |

**Separating permissions between writers and readers** reduces blast radius and clarifies auditing. In smaller applications, the same service may both read and write, but the service must still **block operations with retired keys** at the call boundary.

### 4.3. Reading by Immutable Key Reference

An encrypted record needs at minimum:

~~~json
{
  "envelopeVersion": 1,
  "tenantId": "tenant-42",
  "recordId": "invoice-2026-001",
  "contentAlgorithm": "AES-256-GCM",
  "contentKeyRef": {
    "keyId": "tenant-42-invoice-dek",
    "keyVersion": 3
  },
  "contentNonce": "<BASE64_12_BYTES>",
  "ciphertextWithTag": "<BASE64_CIPHERTEXT_AND_TAG>",
  "contentAadSchema": "invoice-v1"
}
~~~

**This is only a schema example.** A real-world envelope using a KMS may store a **wrapped DEK, KEK resource/version, KMS ciphertext blob, wrapping algorithm/context** rather than plaintext DEKs or version names in the exact same format. Content in angle brackets is a placeholder, not real data; **Base64 is not encryption**.

The key version must be the **version actually bound to the material used**, not the **current-key** alias at read time. If the provider handles material versioning internally inside a ciphertext blob, use the **provider-defined reference/blob** rather than inferring versions from alias names.

### 4.4. Metadata from Storage Is Untrusted Data

Do not do this:

~~~text
record.keyVersion = 2  // modified by caller
service:
    fetch key material v2
    decrypt or return data
~~~

Before calling KMS/JCA, you must:

1. **Authenticate the caller** and verify read permission on the record/tenant from a trusted source.
2. **Validate schema/size/algorithm allowlist**, key ID, version, and key purpose.
3. **Resolve from a trusted key registry** and verify tenant/purpose/owner/state, rather than trusting client-supplied fields alone.
4. **Bind AAD/encryption context** to the appropriate record, tenant, and key ID/version.
5. **Verify the authentication tag** before using plaintext; do not leak key enumeration details in error messages.

**An AEAD tag does not replace IAM**: if a role has permission to Unwrap another tenant's data, tag verification passing still does not prove the user is authorized to read it.

## 5. Reading with an Old Key in Envelope Encryption: Separating DEK and KEK

In envelope encryption, there are at least **two key layers**:

- **DEK (Data Encryption Key)** directly protects the payload.
- **KEK (Key Encryption Key)** wraps/encrypts the DEK. KMS/HSM systems typically manage KEKs and can keep KEKs non-exportable.

If data is encrypted over many years, a record can have its own **DEK version/identifier** and its own **KEK version**. Historical reads need to know **which key is used at which layer**.

### 5.1. Data Flow When Writing a Record

~~~mermaid
sequenceDiagram
    participant App as Customer Data Writer
    participant KMS as KMS/HSM holding KEK
    participant DB as Encrypted storage
    App->>App: Authenticate tenant and Write authorization
    App->>KMS: GenerateDataKey / Wrap using current KEK
    KMS-->>App: Ephemeral DEK in RAM + encrypted DEK (per API)
    App->>App: AES-GCM Encrypt with DEK, unique nonce + content AAD
    App->>DB: Content ciphertext/tag, EDK, key references/versions
    App->>App: Best-effort cleanup of plaintext DEK
~~~

Some KMS services return a temporary plaintext DEK to the application for local encryption; other providers offer Wrap/Unwrap APIs or crypto services holding key handles. **There is no universal API** requiring every KMS to return a DEK the same way.

### 5.2. Reading Old Data After KEK Rotation

~~~text
Record A:
    Content = AES-GCM(DEK-A, payload-A, nonce-A, aad-A)
    EDK-A-v3 = Wrap(KEK-v3, DEK-A, wrapContext-A)

After rotation:
    KEK-v4 ACTIVE for new EDKs
    KEK-v3 historical Unwrap if permitted

Read Record A:
    Load EDK-A-v3 + KEK-v3 reference + context
    Authorized Unwrap(KEK-v3, EDK-A-v3)
    -> Temporary plaintext DEK-A (if returned by API)
    -> AES-GCM Decrypt(payload-A, DEK-A, nonce-A, aad-A)
~~~

Notes:

1. **Rotating the KEK does not automatically change the DEK.** If EDKs under KEK-v3 still exist, they must be **Unwrapped with the right key version/provider ciphertext blob**.
2. **A new KEK cannot necessarily open old EDKs**; only if the provider supports version handling under its contract or the EDK has been rewrapped.
3. A KMS **non-exportable KEK** does not mean plaintext DEKs never existed inside the JVM.
4. **KMS encryption context** may serve as AAD or policy input; it must be stored/reconstructed accurately and not treated as arbitrarily mutable.
5. **Provider key rotation** may keep old material versions under a single logical key ID. Do not assume APIs always take an explicit version parameter; follow the provider's **ciphertext blob/key version semantics**.

### 5.3. Rewrapping EDKs: Reducing Dependency on Old KEKs

**Rewrap** means changing the protection layer of the **same DEK**:

~~~text
DEK-A = Unwrap(KEK-v3, EDK-A-v3, context-v3)
EDK-A-v4 = Wrap(KEK-v4, DEK-A, context-v4)

Content ciphertext unchanged
Content DEK unchanged
Wrapped DEK + KEK reference/wrap metadata updated
~~~

If the provider supports **server-side re-encryption/rewrap**, evaluate options that **do not export raw DEKs to the application**. Some providers only support rewrapping **blobs generated by the provider itself**; do not assume the API converts every AES-KW/AES-GCM-wrapped DEK.

Rewrapping requires:

- Checking **key state/purpose/tenant/IAM** of both the old and new KEKs.
- Using the **exact wrap algorithm, wrapping AAD/context, and provider reference**.
- Generating a **fresh wrap nonce** when required by the AEAD mechanism, especially AES-GCM under the new KEK.
- Writing the new EDK and KEK reference **atomically** alongside related metadata.
- Verifying readability before revoking access to the old KEK.
- Reconciling EDKs across **primary DBs, backups, archives, replicas, and delayed queues**.

**Rewrapping is not content re-encryption.** If the **DEK was leaked**, changing the KEK does not make the attacker forget the DEK.

### 5.4. Historical Reads After DEK Rotation

If data encryption genuinely switches from **DEK-v3** to **DEK-v4**, v3 ciphertexts **cannot be opened using v4 alone**. Available strategies include:

| Strategy | How old ciphertext is read | Advantages | Risks/costs |
|---|---|---|---|
| **Lazy re-encrypt** | Open with DEK-v3 per metadata; optionally re-encrypt with v4 on read/write per policy | Splits migration load, avoids large batches | Requires CAS, write amplification, old backups |
| **Batch/background re-encrypt** | Worker reads with v3 and writes new ciphertext with v4; subsequent reads use v4 | Measurable progress, shrinks old dependencies | System load, plaintext in transit, retries and transactions |
| **Keep v3 read-only until retention expires** | Old records continue Decrypting with v3 | Minimal data modification | Extends v3 key exposure and DR burden |

**It is not always necessary to re-encrypt all data after every KEK rotation**; however, when the **DEK itself must change**, rewrapping the same DEK does not meet that goal. Depending on the data, cryptoperiod, and threat model, an organization may choose to retain the old key as read-only or schedule re-encryption.

### 5.5. Content AAD and Wrapping Metadata Should Not Be Arbitrarily Mixed

If content ciphertext stays unchanged during a rewrap, **content AAD must also stay unchanged** matching how the ciphertext/tag was created:

~~~text
contentAAD = encode(
    formatVersion,
    tenantId,
    recordId,
    contentAlgorithm,
    contentDekRef
)

wrapContext = encode(
    tenantId,
    recordId,
    kekRef/version,
    wrappedDekPurpose
)
~~~

If **KEK-v3** was included in **content AAD** and migration changes it to **KEK-v4**, GCM tag verification of old ciphertexts can fail. You must separate **metadata bound to the immutable payload** from **metadata bound to the rewrappable EDK**.

**AAD is authenticated data, not necessarily secret**, and is not proof of user authorization. An attacker altering tenant/record to select a key before authorization still poses a risk even if AES-GCM later reports a tag failure.

## 6. End-to-End Secure Historical Record Read Flow

### 6.1. Sequence Diagram

~~~mermaid
sequenceDiagram
    participant U as Caller
    participant API as Data API
    participant DB as Storage
    participant REG as Key Registry/Policy
    participant KMS as KMS/HSM
    participant LOG as Secure Audit
    U->>API: Read recordId belonging to tenant
    API->>API: Verify identity and resource authorization
    API->>DB: Load envelope for verified recordId
    DB-->>API: Ciphertext, nonce/tag, EDK, keyRef/version, formats
    API->>API: Validate structure/size/algorithm allowlist
    API->>REG: Resolve immutable key reference + state/purpose/tenant
    REG-->>API: Historical-use policy + provider key
    alt Historical key not permitted
        API->>LOG: Denied, metadata-only
        API-->>U: Controlled denial
    else Authorized and valid state
        API->>KMS: Unwrap exact EDK/context (if needed)
        KMS-->>API: DEK or authorized crypto result
        API->>API: AEAD Verify tag + Decrypt content
        API->>LOG: keyRef/version, principal, operation, outcome
        API-->>U: Authorized plaintext
        API->>API: Best-effort DEK cleanup
    end
~~~

### 6.2. Architectural Read-Path Algorithm

~~~text
ReadEncryptedRecord(authenticatedCaller, recordId):
    1. Load trusted resource ownership -> authorize read.
    2. Load encrypted envelope -> parse with size bounds.
    3. Compare envelope tenant/record to trusted ownership.
    4. Validate contentAlgorithm/format/schema allowlist.
    5. Resolve exact keyRef/version -> trusted registry/provider.
    6. Check:
           purpose == CONTENT_ENCRYPTION
           keyState permits historical Decrypt
           authenticatedCaller/workload has Decrypt/Unwrap scope
           recordKey metadata belongs to tenant/environment
    7. Unwrap encrypted DEK if using envelope encryption.
    8. Rebuild exact content AAD; verify AEAD tag and decrypt.
    9. Optionally migrate via CAS to new DEK/KEK by approved job.
   10. Cleanup plaintext DEK, audit result (no raw key/plaintext).
~~~

### 6.3. Do Not Turn Missing Metadata into Key Guessing

A legacy system might only store:

~~~text
record.createdAt = 2024-06-10
record.ciphertext = ...
~~~

Do not guess the key version from `createdAt` and blindly try multiple keys in production requests. If **key assignment took effect at specific timestamps**, the mapping must be verified using **change-controlled migration records, inventories, provider logs, or trustworthy historical metadata**.

A legacy handling path should:

1. Place records missing `keyRef` into a **quarantine/migration queue**, rather than performing unbounded trials in the API.
2. Approve old-format → key-reference mapping rules backed by evidence.
3. Read within a tightly scoped worker, **never printing plaintext to logs**.
4. Re-encrypt or attach verified metadata, persisting a new envelope revision.
5. Reconcile remaining records missing `keyRef` and report for audit.

### 6.4. Distinguish Errors for Handling Without Leaking Information to the Caller

| Internal error | External behavior | Internal investigation/audit |
|---|---|---|
| No permission/tenant mismatch | Denied, no plaintext returned | caller, resource ref, policy decision |
| Unknown key version | Controlled failure | key ID/version, migration/registry mismatch |
| Key disabled/suspended | Denied/unavailable per policy | state, provider outcome, incident ID |
| KMS timeout/region outage | Bounded retry/DR/fail closed | latency, provider request ID, affected dependencies |
| AEADBadTagException | Invalid encrypted record, no data returned | integrity category, keyRef, schema, request ID |
| Missing/wrong AAD encoding | Controlled data/format error | format version, canonicalization discrepancy |
| Key material destroyed | Recovery failure, no blind fallback | backup/restore policy, key lifecycle records |

**An AEAD tag error does not prove attacker tampering**; the wrong key version, nonce, context, storage corruption, or a migration bug can also cause it. Nevertheless, never return details such as **"key v3 exists and the tag matched, but the tenant is wrong"** to untrusted clients, as that can become a key-enumeration oracle.

## 7. Key State and IAM: Where Must Read-Only Be Enforced?

### 7.1. At Least Three Control Layers

| Layer | What does it block? | Limitations |
|---|---|---|
| **Application/key registry** | Blocks Encrypt with v1, selects v1 for historical reads, checks record | Can be bypassed if workload has permission to call provider directly |
| **KMS/HSM IAM/usage constraints** | Principal/action/key scope, non-exportability, provider-enforced key state | May not understand record ownership or per-key-version read-only |
| **Business authorization** | Which user can view which tenant's records | Does not automatically block key reuse if KMS/API lacks purpose separation |

**READ_ONLY** is often **policy logic**, not a guarantee natively supported by every provider for each material version. If a KMS rotates key material automatically under the same logical key ID, **Encrypt** on the logical key may automatically use the current material, while **Decrypt** reads old data based on the ciphertext blob. You must read the provider contract to know the exact mechanism.

### 7.2. Do Not Grant "Historical Decrypt All" Unnecessarily

A **data reader** permitted to open old data should:

- Only be allowed to call **Decrypt/Unwrap** for keys within its key family/tenant/record scope.
- Have no permission for **ExportRawKEK**, **ManageKeyPolicy**, **DestroyKey**, or Sign.
- Enforce **resource authorization** before calling KMS.
- Apply **rate limits, auditing, and load controls** to mitigate oracle abuse.
- Not receive indefinite tokens or hold raw DEKs in unbounded caches.

A migration worker needs broader privileges than a regular reader, but should use **temporary grants**, key version/dataset allowlists, approvals, and monitoring. **An admin allowed to change key state** should not implicitly gain permission to read plaintext.

### 7.3. When an Old Key Is Compromised

If **raw DEK-v1 was leaked**, an adversary can decrypt v1-encrypted ciphertexts if they possess those ciphertexts, even after rotating to v2. **Do not keep granting normal v1 reads** merely for archival requirements; launch the incident workflow:

1. Scope **records/objects/backups** using v1.
2. Assess who accessed v1 or whether v1 could appear in dumps/logs/hosts.
3. **Stop new Encrypt with v1** (if not already stopped).
4. Revoke related access/credentials and restrict v1 Decrypt under an approved recovery plan.
5. Consider **re-encrypting under v2/v3**, deleting/retiring old copies per policy.
6. Verify historical data and backups; document the incident alongside the limitation that **"copied data cannot be recalled."**

If **KEK-v1 was leaked**, impact can exceed a single DEK: many old EDKs may have been unwrapped. **Rewrapping EDKs under a new KEK alone does not undo prior DEK decryption.** Assess **DEK exposure** and re-encrypt based on risk.

**If only KMS credentials were compromised while the KEK material remained non-exportable**, investigate **Unwrap/Decrypt API calls** that occurred rather than assuming raw KEK bytes were extracted; however, do not treat the incident as harmless either.

### 7.4. Revocation and Stale Caches

Disabling a KEK in KMS can stop **new Unwraps**, yet a DEK already decrypted and cached in the JVM **can still Encrypt/Decrypt offline** until its lifetime/cache invalidation expires or the workload terminates. Therefore:

- Enforce explicit **DEK leases, TTL, cache size, and scope**.
- Do not cache keys under **current-key** if the underlying material can change versions.
- Track effective times for key state, IAM grants, and session TTLs.
- Handle **stale state** across instances/regions using policy and revisions.
- Recognize that **`Arrays.fill(byte[])`** is only best-effort cleanup and does not erase every copy in JCA/provider/native memory.

**A KMS API returning "AccessDenied" does not automatically prove every process holding a raw DEK has stopped using it.**

## 8. Migration: Keep Old Keys for Reading or Migrate Data to New Keys?

Three goals can conflict:

1. **Historical data must remain readable** for the required business retention period.
2. **Old keys must stop creating new ciphertexts** outside the new-use cryptoperiod.
3. **Dependencies on old keys should decrease over time** when required by risk, cost, or policy.

A good migration has measurable goals: **how many records remain under key v1, how many moved to v2, how many failed, how many replicas/backups remain unmigrated, and when the old key may be destroyed**.

### 8.1. Three Safe Phases

~~~mermaid
flowchart LR
    P1["Phase A: v1 ACTIVE"] --> P2["Phase B: v2 ACTIVE, v1 READ_ONLY"]
    P2 --> P3["Phase C: Migration / retention"]
    P3 --> C{"v1 dependencies remain?"}
    C -->|"Yes"| R["Retain historical Read v1 per policy"]
    C -->|"No"| V["Verify restore, backups, and legal hold"]
    V --> D["Retire/destroy v1 per approval"]
    R --> P3
~~~

In **Phase B**, new data must be written with v2, even while some readers still read v1. If writers keep encrypting with v1 past rotation, **the count of records depending on v1 may never drop**.

### 8.2. Lazy Re-Encrypt on Read

Flow:

~~~text
Read record revision=10, DEK-v1
    |
    +-- Authorize + Decrypt with v1
    |      -> return plaintext to authorized caller
    |
    +-- If policy permits migration:
           Generate fresh nonce
           Encrypt plaintext with DEK-v2 + new AAD
           CAS update only if revision == 10
           Audit migration result
~~~

The advantage is migrating only data that is actually read. Disadvantages:

- **Rarely accessed** records still depend on v1 until retention expires.
- A read request can turn into a **write request**, requiring clear permissions and transaction boundaries.
- Two concurrent reads may both attempt re-encryption; use **compare-and-swap** or a separate migration worker.
- If a user can read a record but **is not allowed to modify it**, the business API should not write unilaterally without an explicit migration policy.
- A migration failure must not corrupt the original record or return plaintext to an unauthorized principal.

For sensitive systems, prefer enqueueing migration tasks onto a **bounded queue** processed by an **approved worker**, rather than writing directly from every read path.

### 8.3. Background Migration and Atomicity

Race scenario:

~~~text
T0 Worker A reads record revision 17, key v1
T1 API Writer B updates record revision 18 using key v2
T2 Worker A re-encrypts stale plaintext from revision 17
T3 Worker A overwrites record revision 18

=> Lost recent update, even though both ciphertexts are valid.
~~~

Solution: **optimistic locking / compare-and-swap** on revision/ETag, or an appropriate DB transaction.

~~~sql
-- Illustrative pseudo-SQL; column names depend on actual schema.
UPDATE encrypted_record
SET
    envelope_blob = :new_envelope,
    revision = revision + 1
WHERE
    record_id = :record_id
    AND revision = :expected_revision
    AND key_version = :expected_old_key_version;
~~~

If the updated row count is 0, the record changed; the worker **must not overwrite**, and instead reloads/evaluates a retry. **Never reuse an AES-GCM nonce from a previous Encrypt attempt** when retrying a fresh encryption under the same key, and do not build a deduplication mechanism that causes nonce reuse with different payloads.

### 8.4. Migration Does Not Mean Updating Metadata Without Changing Ciphertext

Wrong:

~~~text
record.keyVersion = 1
record.ciphertext = AES-GCM(DEK-v1, plaintext)

UPDATE record SET keyVersion = 2;

Result: AEAD decrypt with DEK-v2 fails.
~~~

Correct when changing DEK:

~~~text
plaintext = AEAD_Decrypt(DEK-v1, oldCiphertext, oldNonce, oldAAD)
newCiphertext = AEAD_Encrypt(DEK-v2, plaintext, newNonce, newAAD)
atomicPersist(newCiphertext, keyRef=v2, newNonce, newTag, newRevision)
~~~

**When changing the KEK while keeping the DEK**, you can rewrap only the EDK and update the wrapping layer if content AAD remains unchanged. Do not mix the two migration types to avoid hard-to-diagnose failures.

### 8.5. Planning by Volume and Risk

For millions of records:

- **Inventory dependencies** by key ID/version, tenant, data classification, and retention.
- **Batch work** with throughput limits, KMS quotas, and retry/backoff.
- Maintain **checkpoints**, idempotency keys, envelope revisions, and audits.
- Do not pass **bulk plaintext** through untrusted queues or CSV exports.
- Keep a controlled **rollback** path: restore record revisions with their key references, not destroyed keys.
- Test **representative samples** from archives and backups, including the oldest versions.
- Measure **rates of integrity errors, key unavailable, and format mismatches** along with root causes.

**The goal is not merely 100% of records converted in the primary DB.** Snapshots, backups, object replication, delayed events, and external encrypted exports may still depend on the old key.

## 9. Backups, Archives, and Restoring Historical Data

### 9.1. Components That Must Coexist

To restore an old ciphertext, you need:

| Component | What can happen if missing |
|---|---|
| **Ciphertext + authentication tag** | No protected content or inability to verify integrity |
| **Algorithm-appropriate Nonce/IV** | Cannot decrypt accurately or verify the AEAD tag |
| **Content keyRef/version** | Unknown which material performed Encrypt |
| **Wrapped DEK (if using envelope)** | Loss of recovery path for plaintext DEK |
| **KEK provider key ID/version/blob** | Cannot Unwrap EDK under the right key |
| **AAD/encryption context schema** | Tag/MAC verification can fail |
| **Provider key material/backup and Restore rights** | Metadata exists without valid material |
| **Tenant/record ownership metadata** | Cannot validate permissions and scope |
| **Format/algorithm version** | Cannot reconstruct exact crypto operation |

**Backing up ciphertext alone is insufficient** if the keys and metadata needed to open it are not preserved. Conversely, placing raw KEKs next to ciphertext in a backup breaks the security boundary.

### 9.2. KMS/HSM Recovery Varies Across Providers

One KMS may support **automatic rotation** where old key material is kept internally to Decrypt ciphertext blobs. An HSM may support **secure backup/replication** for non-exportable key objects under policy. Another provider may require **material import** or not guarantee identical key IDs when restoring to another region.

Therefore, verify:

1. Which **Key IDs/versions** are preserved after restore or import?
2. Can **historical material** still Decrypt/Unwrap in the DR environment?
3. Are **ciphertext blobs carrying key versions** and provider context needed?
4. Do **IAM/key policies** and key states allow post-incident recovery?
5. Do backups meet **recovery shares, quorum/approvals, and data residency** requirements?
6. Have you **tested restoring** from old ciphertexts, not just testing new Encrypts?

**Never export raw KEKs** into temporary files just to create a DR path. If sensitive material must be backed up, use provider-approved procedures protected by split knowledge/dual control if required by policy.

### 9.3. Old Keys in Backups Complicate Crypto-Erasure

Suppose you re-encrypted all records in the primary DB to DEK-v2 and deleted DEK-v1 from the registry:

~~~text
Primary DB: all ciphertexts use DEK-v2
Last month's backup: still has ciphertexts using DEK-v1
External archive: holds EDKs under KEK-v1
DR image: contains historical key material/credentials
~~~

If legal hold/retention requires reading old backups, **key v1 may still need to be retained**. If the objective is **crypto-erasure**, you must prove every access path to the material has been eliminated per policy, not just dropping references in the primary DB. This may involve legal/retention decisions outside the application team's unilateral control.

### 9.4. KMS Outage and "Read Old Key"

If KMS is unavailable:

- Do not fall back to a **hardcoded KEK** or an uncontrolled "emergency master key."
- Use **approved HA/multi-region KMS** or DR per the provider contract.
- If a local **DEK cache still holds a valid lease**, reads may proceed under approved policy; **do not extend TTL indefinitely** during an outage.
- If an old key requires KMS Unwrap and no recovery path exists, **fail closed** or enqueue with a clear status; do not try decrypting with random or current keys.
- Bound retries, backoff, quotas, and auditing; a KMS error must not create a request storm against historical key archives.

**Availability matters, but never justifies bypassing IAM or breaking key boundaries.** RTO/RPO targets must be balanced with security policy before an outage occurs.

## 10. "Reading with an Old Key" in Digital Signatures, MACs, and JWTs

**Historical use is not limited to Decrypt.** For some primitives, handling old data means **Verify** rather than decryption.

### 10.1. Private Signing Key Stops Signing, Public Key Continues Verifying

Example:

~~~text
Month 1: private-sign-v3 Signs invoice-001
Month 2: private-sign-v4 ACTIVE
         private-sign-v3 does not Sign new items
         public-verify-v3 may remain in trust store for historical Verify

Verify invoice-001:
    resolve issuer + trusted key ID v3
    verify signature using public key v3
    check trust status, timestamp, and policy
~~~

**Mathematical verification succeeding does not mean the signature is trusted** if the private key was compromised, the certificate was revoked, or required timestamps/evidence are missing. Long-term signatures may require **certificate chains, trusted timestamps, revocation evidence, and validation policies**.

Do not preserve **Sign permission on an old private key** just to continue verifying old signatures; the public key suffices for Verify in appropriate asymmetric schemes.

### 10.2. JWT/JWS: Accepting Tokens with an Old `kid` Under Bounds

When a JWT signing key rotates:

- The issuer signs new tokens with the new private key.
- Verifiers may retain the old public key in a **trusted JWKS/trust store** long enough to Verify non-expired tokens per policy.
- The JWT header **`kid`** helps select the key, but must never turn header URLs/keyIds into arbitrary trust sources.
- Validate **signature, algorithm allowlist, issuer, audience, expiry, token type, and replay/session policy**.
- When an old key is compromised, handle trust/tokens immediately per incident policy rather than waiting out the default grace period.

Do not use "read old key" as an excuse to accept **expired tokens indefinitely**. **Key rotation grace windows** and **token validity** are separate conditions.

### 10.3. HMAC: Verifying with an Old Secret Differs from Public-Key Verification

In HMAC webhooks, **both sender and receiver share the secret**:

~~~text
Sender switched to HMAC-key-v2.
Receiver allows Verify with v1 and v2 during the migration window.
After window ends: reject v1.
~~~

Do not keep an old HMAC secret indefinitely once all involved parties have migrated. Every party knowing the HMAC secret can **forge new MACs**, so "verify-only" with the same raw secret requires strict policy and **replay protection** using timestamps, nonces/message IDs, or protocol semantics. A verifier holding raw HMAC secret v1 possesses **the cryptographic capability to generate v1 tags**, even if application policy forbids it.

### 10.4. Password Hashing and Pepper Rotation Are a Different Problem

Password hashes are **one-way**, not Decrypted with an old key. If a **pepper** (server-side secret) or auxiliary key material helps protect password hashes, version migration plans may require:

- Identifying **hash algorithm/cost/salt/pepper version** per policy.
- Verifying valid logins via the old path within an approved window.
- **Rehashing** with new parameters/pepper when a user supplies the plaintext password during a successful authentication, or triggering credential resets when needed.
- Never storing plaintext passwords solely to perform batch migrations.

Do not mechanically apply the AES Decrypt/Encrypt model to password hashes; this is a different primitive with a different lifecycle and threat model.

## 11. Java 17: Reading with DEK-v1, Writing with DEK-v2, and Migrating with Revisions

This self-contained example uses **JDK 17+** with no external SDK dependencies. Its goal is to **separate key state/cryptoperiod from per-record key versions**, not to simulate a full KMS/HSM.

Demonstrated principles:

- Initially **AES-256-GCM key v1** is ACTIVE and Encrypts record A.
- Rotation creates **independent material v2**, transitions v1 to READ_ONLY, and sets v2 as the active write key.
- Record A remains readable with **v1**, while new record B is Encrypted with **v2**.
- Attempting a new Encrypt with v1 is **rejected**, even though key object v1 still exists for Decrypt.
- **Identity/tenant/record authorization** is checked before cryptographic operations.
- A fresh 96-bit nonce is used for every Encrypt; AAD encodes version, purpose, tenant, record, and immutable keyRef.
- Tampering with ciphertext causes **AES-GCM tag verification to fail**.
- Migration decrypts A with v1, re-encrypts with v2, and persists only via **revision-based compare-and-swap**, not by merely mutating the version field.
- Once v1 is SUSPENDED, reads of ciphertexts still depending on v1 are rejected.

**Important limitation:** This is a test harness where **raw `SecretKey` instances are generated and kept in the JVM**. There is no non-exportable KMS/HSM key, no real IdP/IAM, and every principal in the demo is constructed in code. **Do not deploy this class to production or mistake metadata checks for provider enforcement.**

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class ReadWithOldKeyDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String PURPOSE = "CONTENT_ENCRYPTION";
    private static final String ALGORITHM = "AES-256-GCM";
    private static final int FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    enum State {
        ACTIVE, READ_ONLY, SUSPENDED
    }

    record KeyRef(String id, int version) {
        KeyRef {
            if (id == null || id.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid key reference");
            }
        }
    }

    record KeyEntry(
            KeyRef ref,
            String tenant,
            String purpose,
            State state,
            SecretKey material) {
        KeyEntry {
            Objects.requireNonNull(ref);
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(state);
            Objects.requireNonNull(material);
        }

        KeyEntry withState(State next) {
            return new KeyEntry(ref, tenant, purpose, next, material);
        }
    }

    static final class Registry {
        private final Map<KeyRef, KeyEntry> keys = new HashMap<>();
        private KeyRef activeWriteRef;

        synchronized void initialize(KeyEntry initial) {
            if (!keys.isEmpty() || initial.state() != State.ACTIVE) {
                throw new IllegalStateException("Invalid initialization");
            }
            keys.put(initial.ref(), initial);
            activeWriteRef = initial.ref();
        }

        synchronized void rotate(KeyEntry next) {
            KeyEntry current = keys.get(activeWriteRef);
            if (current == null || current.state() != State.ACTIVE
                    || next.state() != State.ACTIVE
                    || !next.ref().id().equals(current.ref().id())
                    || next.ref().version() <= current.ref().version()
                    || !next.tenant().equals(current.tenant())
                    || !next.purpose().equals(current.purpose())
                    || keys.containsKey(next.ref())) {
                throw new IllegalArgumentException("Invalid rotation");
            }
            keys.put(current.ref(), current.withState(State.READ_ONLY));
            keys.put(next.ref(), next);
            activeWriteRef = next.ref();
        }

        synchronized void suspend(KeyRef ref) {
            KeyEntry old = keys.get(ref);
            if (old == null) {
                throw new IllegalArgumentException("Unknown key");
            }
            keys.put(ref, old.withState(State.SUSPENDED));
        }

        synchronized KeyEntry get(KeyRef ref) {
            KeyEntry key = keys.get(ref);
            if (key == null) {
                throw new SecurityException("Unknown key reference");
            }
            return key;
        }

        synchronized KeyRef activeWriteRef() {
            return activeWriteRef;
        }
    }

    record Identity(
            String service,
            String tenant,
            boolean authenticated,
            Set<String> authorizedRecords) {
        Identity {
            Objects.requireNonNull(service);
            Objects.requireNonNull(tenant);
            authorizedRecords = Set.copyOf(authorizedRecords);
        }
    }

    record Envelope(
            int formatVersion,
            String algorithm,
            String tenant,
            String recordId,
            KeyRef keyRef,
            long revision,
            byte[] nonce,
            byte[] ciphertextWithTag) {
        Envelope {
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(recordId);
            Objects.requireNonNull(keyRef);
            nonce = Objects.requireNonNull(nonce).clone();
            ciphertextWithTag =
                    Objects.requireNonNull(ciphertextWithTag).clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertextWithTag() {
            return ciphertextWithTag.clone();
        }
    }

    static final class Store {
        private final Map<String, Envelope> records = new HashMap<>();

        synchronized void insert(Envelope envelope) {
            if (records.putIfAbsent(
                    envelope.recordId(), envelope) != null) {
                throw new IllegalStateException("Record already exists");
            }
        }

        synchronized boolean compareAndSet(
                String recordId, long expectedRevision,
                Envelope replacement) {
            Envelope current = records.get(recordId);
            if (current == null || current.revision() != expectedRevision
                    || !current.recordId().equals(replacement.recordId())
                    || !current.tenant().equals(replacement.tenant())
                    || replacement.revision() != expectedRevision + 1) {
                return false;
            }
            records.put(recordId, replacement);
            return true;
        }

        synchronized Envelope load(String recordId) {
            return records.get(recordId);
        }
    }

    private static SecretKey newAesKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    private static void putString(
            DataOutputStream out, String field) throws Exception {
        byte[] encoded = field.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    // Unambiguous AAD bound to the exact material version.
    private static byte[] contentAad(
            String tenant, String recordId, KeyRef ref) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(FORMAT_VERSION);
            putString(out, PURPOSE);
            putString(out, ALGORITHM);
            putString(out, tenant);
            putString(out, recordId);
            putString(out, ref.id());
            out.writeInt(ref.version());
        }
        return bytes.toByteArray();
    }

    // In production: identity and record permissions must come from a trusted
    // IdP/authorization layer, not the request body.
    private static void requireResource(
            Identity caller, String tenant, String recordId,
            boolean write) {
        if (caller == null || !caller.authenticated()
                || !caller.tenant().equals(tenant)
                || !caller.authorizedRecords().contains(recordId)) {
            throw new SecurityException("Resource access denied");
        }
        if (write
                && !Set.of("writer", "migration").contains(
                        caller.service())) {
            throw new SecurityException("Write not allowed");
        }
        if (!write
                && !Set.of("reader", "migration").contains(
                        caller.service())) {
            throw new SecurityException("Read not allowed");
        }
    }

    private static void requireKeyScope(
            KeyEntry key, String tenant) {
        if (!key.tenant().equals(tenant)
                || !PURPOSE.equals(key.purpose())) {
            throw new SecurityException("Key scope denied");
        }
    }

    // Public Write API selects the active version; never accepts arbitrary keyRef.
    static Envelope encryptNew(
            Registry registry, Identity caller, String recordId,
            byte[] plaintext) throws Exception {
        return encryptWithRef(registry, caller, recordId,
                plaintext, registry.activeWriteRef(), 1);
    }

    // Internal helper used in the demo only for migration/negative tests.
    private static Envelope encryptWithRef(
            Registry registry, Identity caller, String recordId,
            byte[] plaintext, KeyRef ref, long revision)
            throws Exception {
        Objects.requireNonNull(plaintext);
        requireResource(caller, caller.tenant(), recordId, true);
        KeyEntry key = registry.get(ref);
        requireKeyScope(key, caller.tenant());
        if (key.state() != State.ACTIVE
                || !ref.equals(registry.activeWriteRef())) {
            throw new SecurityException("Key not valid for new Encrypt");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key.material(),
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(contentAad(caller.tenant(), recordId, ref));
        byte[] ciphertext = cipher.doFinal(plaintext);

        return new Envelope(
                FORMAT_VERSION, ALGORITHM, caller.tenant(), recordId,
                ref, revision, nonce, ciphertext);
    }

    static byte[] readHistorical(
            Registry registry, Identity caller, String recordId,
            Envelope envelope) throws Exception {
        Objects.requireNonNull(envelope);
        requireResource(caller, envelope.tenant(), recordId, false);
        if (envelope.formatVersion() != FORMAT_VERSION
                || !ALGORITHM.equals(envelope.algorithm())
                || !recordId.equals(envelope.recordId())
                || envelope.revision() < 1
                || envelope.nonce().length != NONCE_BYTES
                || envelope.ciphertextWithTag().length < TAG_BITS / 8) {
            throw new SecurityException("Invalid envelope");
        }
        KeyEntry key = registry.get(envelope.keyRef());
        requireKeyScope(key, envelope.tenant());
        if (key.state() != State.ACTIVE
                && key.state() != State.READ_ONLY) {
            throw new SecurityException("Historical key not usable");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key.material(),
                new GCMParameterSpec(TAG_BITS, envelope.nonce()));
        cipher.updateAAD(contentAad(
                envelope.tenant(), envelope.recordId(),
                envelope.keyRef()));
        // doFinal verifies the authentication tag before returning plaintext.
        return cipher.doFinal(envelope.ciphertextWithTag());
    }

    static Envelope migrateToCurrent(
            Registry registry, Identity migrationIdentity,
            String recordId, Envelope old) throws Exception {
        requireResource(
                migrationIdentity, old.tenant(), recordId, true);
        byte[] plaintext = readHistorical(
                registry, migrationIdentity, recordId, old);
        try {
            // Fresh nonce + current active key. Never change keyRef alone!
            return encryptWithRef(
                    registry, migrationIdentity, recordId, plaintext,
                    registry.activeWriteRef(), old.revision() + 1);
        } finally {
            Arrays.fill(plaintext, (byte) 0); // Best effort.
        }
    }

    public static void main(String[] args) throws Exception {
        Registry registry = new Registry();
        KeyRef v1 = new KeyRef("tenant-42-content-key", 1);
        KeyRef v2 = new KeyRef("tenant-42-content-key", 2);
        registry.initialize(new KeyEntry(
                v1, "tenant-42", PURPOSE, State.ACTIVE, newAesKey()));

        Identity writer = new Identity(
                "writer", "tenant-42", true,
                Set.of("invoice-A", "invoice-B"));
        Identity reader = new Identity(
                "reader", "tenant-42", true,
                Set.of("invoice-A", "invoice-B"));
        Identity migrator = new Identity(
                "migration", "tenant-42", true,
                Set.of("invoice-A"));
        Identity wrongTenant = new Identity(
                "reader", "tenant-OTHER", true,
                Set.of("invoice-A"));

        byte[] payload = "Example only; no customer data"
                .getBytes(StandardCharsets.UTF_8);
        Store store = new Store();
        try {
            Envelope old = encryptNew(
                    registry, writer, "invoice-A", payload);
            store.insert(old);

            // Rotation: v1 READ_ONLY; v2 ACTIVE.
            registry.rotate(new KeyEntry(
                    v2, "tenant-42", PURPOSE, State.ACTIVE, newAesKey()));
            Envelope newer = encryptNew(
                    registry, writer, "invoice-B", payload);
            store.insert(newer);

            System.out.println("New writes use v2: "
                    + (newer.keyRef().version() == 2));

            byte[] restoredOld = readHistorical(
                    registry, reader, "invoice-A", store.load("invoice-A"));
            try {
                System.out.println("Old v1 remains readable: "
                        + Arrays.equals(payload, restoredOld));
            } finally {
                Arrays.fill(restoredOld, (byte) 0);
            }

            try {
                encryptWithRef(
                        registry, writer, "invoice-A",
                        payload, v1, 2);
                throw new AssertionError("Old key used for Encrypt");
            } catch (SecurityException expected) {
                System.out.println("Old v1 cannot Encrypt: true");
            }

            try {
                readHistorical(registry, wrongTenant, "invoice-A", old);
                throw new AssertionError("Cross-tenant read allowed");
            } catch (SecurityException expected) {
                System.out.println("Cross-tenant read denied: true");
            }

            byte[] changed = old.ciphertextWithTag();
            changed[0] ^= 1;
            Envelope tampered = new Envelope(
                    old.formatVersion(), old.algorithm(), old.tenant(),
                    old.recordId(), old.keyRef(), old.revision(),
                    old.nonce(), changed);
            try {
                readHistorical(registry, reader, "invoice-A", tampered);
                throw new AssertionError("Tampered content accepted");
            } catch (AEADBadTagException expected) {
                System.out.println("Tampered ciphertext rejected: true");
            }

            Envelope migrated = migrateToCurrent(
                    registry, migrator, "invoice-A", old);
            boolean updated = store.compareAndSet(
                    "invoice-A", old.revision(), migrated);
            System.out.println("CAS migration committed: " + updated);
            System.out.println("Migrated uses v2: "
                    + (store.load("invoice-A").keyRef().version() == 2));

            // Retry based on stale revision is rejected.
            boolean staleUpdate = store.compareAndSet(
                    "invoice-A", old.revision(), migrated);
            System.out.println("Stale CAS rejected: " + !staleUpdate);

            registry.suspend(v1);
            try {
                readHistorical(registry, reader, "invoice-A", old);
                throw new AssertionError("Suspended key still usable");
            } catch (SecurityException expected) {
                System.out.println("Suspended v1 read denied: true");
            }

            byte[] migratedPlaintext = readHistorical(
                    registry, reader, "invoice-A",
                    store.load("invoice-A"));
            try {
                System.out.println("Migrated v2 decrypt succeeds: "
                        + Arrays.equals(payload, migratedPlaintext));
            } finally {
                Arrays.fill(migratedPlaintext, (byte) 0);
            }
        } finally {
            Arrays.fill(payload, (byte) 0);
        }
    }
}
~~~

Save as **ReadWithOldKeyDemo.java** and run with JDK 17+:

~~~bash
javac ReadWithOldKeyDemo.java
java ReadWithOldKeyDemo
~~~

Expected logical output:

~~~text
New writes use v2: true
Old v1 remains readable: true
Old v1 cannot Encrypt: true
Cross-tenant read denied: true
Tampered ciphertext rejected: true
CAS migration committed: true
Migrated uses v2: true
Stale CAS rejected: true
Suspended v1 read denied: true
Migrated v2 decrypt succeeds: true
~~~

### 11.1. Why Doesn't Read Use the Current Key?

In **`readHistorical`**, the key is looked up via **`envelope.keyRef()`**; **nothing silently substitutes v2 for v1**. That is why old ciphertexts remain readable after rotation.

In **`encryptNew`**, the system always chooses **`registry.activeWriteRef()`**, and the internal helper verifies **`key.state == ACTIVE`** and that the ref matches active. Thus **no new ciphertexts are created under v1** once v1 is `READ_ONLY`.

### 11.2. Why Does AAD Include Key ID/Version?

AAD encodes **purpose, algorithm, tenant, record, and immutable keyRef/version**, so changing any of this metadata without regenerating the ciphertext/tag causes an authentication failure. Meanwhile, **IAM/resource authorization** must still be checked before using the key, because AAD does not prove caller privileges.

### 11.3. Why Is CAS Needed During Migration?

If a writer updates `invoice-A` right after a migration worker reads an old revision, the worker must not overwrite the newer payload with stale plaintext. **Revision-based CAS** rejects stale updates. In production, real transaction/storage semantics, idempotent retries, and checks across database/queue/backup copies are required.

### 11.4. Limitations of the Java Demo

1. **No KMS/HSM:** AES keys are generated/held in the JVM; key versions in the `HashMap` are not real provider versions.
2. **No IAM/IdP:** `Identity` holds a boolean `authenticated` and a `Set` of record IDs constructed in source; production must use real authenticated workload/user identities and resource authorization.
3. **No encrypted DEK/KEK:** the demo simulates direct data-key rotation only. Envelope encryption requires adding wrapped DEKs, KEK references, and appropriate contexts.
4. **No hard cryptoperiod deadline:** `READ_ONLY` is set upon rotation, whereas a real provider needs policy enforcement for originator usage period and IAM.
5. **No durable persistence:** the `HashMap` `Store` resets on process restart. Production needs databases/backups preserving `keyRef/version` and transactional migration.
6. **No RCE-resistant trust boundary:** a process controlling the registry can read `SecretKey` or invoke JCA directly; provider enforcement or a crypto gateway is needed.
7. **Random 96-bit nonces do not offer an absolute zero-collision guarantee:** total Encrypt calls per key and multi-replica strategies must be evaluated; the demo performs only a handful of calls.
8. **Key material is not strictly zeroized:** `SecretKey`/Cipher/provider internals may retain copies; `Arrays.fill` only clears the payload `byte[]` owned by our code.
9. **No complete ciphertext size/DoS controls:** the demo checks only minimal GCM tag/nonce lengths; production needs bounds, quotas, and schema validation.
10. **No rollback protection via AEAD:** a valid older envelope could be replayed; store revision is meaningful only when protected and compared against a trusted source.
11. **No backup/DR, multi-region state propagation, policy revisions, or durable auditing.**
12. **No cryptographic assurance/provider compliance testing:** this only illustrates Java 17 JCA APIs and the read-old/write-new architecture.
13. **No compromise investigation:** `SUSPENDED` is toggled manually in the demo; in practice decisions must follow incident response, approvals, and retention.
14. **No KMS/key-rotation concurrency control:** `Registry` uses `synchronized` within one JVM, offering no protection across replicas or regions.

**Core takeaway of the example:** Rotation must **preserve the exact key mapping for old data**, **stop creating new data with old keys**, and **genuinely change ciphertext/material during migration**, rather than merely changing a name or version number.

## 12. Threat Model: Common Mistakes When Reading Data with Old Keys

| Mistake / Threat | Consequence | Control direction |
|---|---|---|
| **Using only current-key alias to Decrypt** | Invokes v2 material on v1 ciphertext; authentication fails | Store exact immutable keyRef/version or provider ciphertext blob |
| **Deleting v1 as soon as v2 activates** | v1 records/archives/backups become unreadable | Key dependency inventory, restore drills, retirement policy |
| **Allowing v1 to keep encrypting new data** | Dependency on old key grows, originator cryptoperiod broken | Single-write active-key policy, provider enforcement when supported |
| **Sharing old key across all tenants** | Reader may Unwrap/Decrypt cross-tenant | Tenant-scoped key policies and resource authorization |
| **Trusting keyVersion from request body** | Attacker forces service to choose out-of-scope keys | Resolve from trusted stored envelope and authenticated record |
| **Trying every key when Decrypt fails** | Key enumeration/oracle, DoS, ambiguous audits | Deterministic key lookup, quarantine legacy data |
| **Changing only the version field on migration** | Ciphertext/tag mismatches new key material | Decrypt + fresh Encrypt or valid server-side rewrap |
| **Rewrapping KEK and assuming DEK rotated** | Leaked DEK still decrypts content | Separate DEK/KEK; re-encrypt when replacing DEK |
| **Putting KEK version into content AAD then rewrapping** | Authentication tag fails when KEK metadata changes | Separate content AAD from wrapping context |
| **Reusing GCM nonces after restore/retry** | Can break confidentiality and integrity | Unique nonce per key across replicas/restarts |
| **Migration overwriting newer record revisions** | Lost valid updates, inconsistency | CAS/ETag/transactions and idempotency |
| **Caching plaintext DEK v1 indefinitely** | Disabling KMS does not stop offline decryption | TTL/lease/capacity limits, key state reconciliation |
| **Wildcard KMS role "Decrypt all" for legacy support** | RCE or confused deputy can read across tenants | Purpose/key scope, least-privilege IAM, auditing |
| **Rotating signing key and deleting old public key** | Cannot verify valid signatures within retention | Historical trust/public-key retention per protocol |
| **Keeping old private signing key just to Verify** | Unnecessary; increases risk of unauthorized signing | Verifiers keep public key; retire private signing key |
| **Allowing HMAC v1 Verify indefinitely** | Old shared secret can still forge MACs; replay risk | Bounded grace window, anti-replay, and true rotation |
| **Accepting old JWTs just because kid is in JWKS** | May accept expired/revoked tokens | Verify issuer/audience/exp/trust and token policy |
| **Reusing compromised key due to archive needs** | Ongoing exposure, misplaced trust | Incident-approved recovery and migration |
| **Assuming KMS revocation kills all cached DEKs** | Unwrapped DEKs remain usable offline | Workload controls, cache invalidation, session/lease policy |
| **Backups missing EDKs or key versions** | DR cannot open historical data | Restore tests verifying complete crypto metadata/material |
| **Guessing ambiguous legacy metadata from createdAt** | Key resolution errors or wrong-key usage | Evidence-based mapping and controlled migration |
| **Logging raw DEK/KEK when debugging tag errors** | Creates uncontrolled copies of secrets | Metadata-only logging, secure diagnostic artifacts |
| **Treating AEAD tag as rollback protection** | Valid old ciphertext replayed over newer record | Trusted revisions/anti-rollback policy |
| **Leaving migration worker v1 Decrypt grants forever** | Increases abuse risk for historical keys | Temporary grants, allowlisted batches, approvals |
| **Misassuming provider state/version behavior** | Historical reads fail or expose new crypto rights | Verify provider semantics and negative tests |

### 12.1. Key-Confusion from Untrusted Metadata

~~~text
Caller wants to read a tenant-B record.
Caller supplies:
    tenantId = tenant-B
    keyId = tenant-B-KEK
    keyVersion = 2

Service checks only its own workload JWT identity:
    KMS role allows Unwrap on all KEKs
    does not check caller permission on the record
    calls KMS Unwrap before resource authorization

=> Service risks becoming a confused deputy.
~~~

**Solution:** Before calling KMS Unwrap, authenticate the **caller/record ownership**, then resolve the key version from the trusted envelope/registry, checking tenant, purpose, and provider IAM. **Content AAD detects metadata mismatched with ciphertext**, but does not replace authorization.

### 12.2. Key Compromise Has No Magic Rollback

If an attacker already obtained **DEK-v1** and copies of ciphertext-v1, having the organization:

1. Generate DEK-v2;
2. Re-encrypt the primary DB under v2;
3. Delete DEK-v1 from production;

does **not revoke the attacker's ability to read the copied v1 ciphertext**. Rotation/re-encryption limits **newly stored data and future attack scope**, and cannot recall already-exfiltrated information. Assess exposure and execute notifications/remediation per applicable procedures.

## 13. Testing Reading with Old Keys and Rotation

### 13.1. Test Matrix

| Test case | Expected result | Verification target |
|---|---|---|
| Encrypt record A with v1 before rotation | Ciphertext carries keyRef v1 | Initial material and metadata |
| Rotate v1 → v2 | v1 historical read, v2 new write | Key state transition |
| New Encrypt after rotation | **v2 only**, never v1 | Single-write policy |
| Decrypt old record A with v1 | **Succeeds** with valid permissions | Multi-read historical version |
| Decrypt new record B with v2 | **Succeeds** | Current key path |
| Attempt Encrypt with READ_ONLY v1 | **DENY** | No extension of originator cryptoperiod |
| Reader accesses tenant B's v1 key | **DENY** | Tenant/IAM isolation |
| Caller knows key ID without record permission | **DENY before Unwrap** | Resource authorization |
| Mutate keyVersion in envelope from v1 to v2 | **DENY/tag failure**, no plaintext returned | Immutable reference + AAD |
| Mutate nonce, ciphertext, or AAD | **AEAD authentication failure** | Integrity |
| Key v1 SUSPENDED | **DENY historical decrypt** per policy | Key state |
| KMS key Disabled while local DEK cache active | Cache obeys lease/invalidation policy | Revocation lag |
| Rewrap EDK from KEK-v3 to KEK-v4 | Content DEK still Decrypts; payload unchanged | KEK rotation |
| Re-encrypt record from DEK-v1 to DEK-v2 | New ciphertext/nonce/tag/keyRef, matching plaintext | DEK rotation |
| CAS migration hits newer revision | **No overwrite**, retry/reload | Concurrency |
| Worker retries after timeout | No dangerous nonce reuse or wrong record edit | Idempotency, nonce usage |
| Legacy record missing version | Controlled quarantine/migration | No arbitrary key brute-forcing |
| Backup from one month before rotation | Restores full v1 material, EDK, metadata, and rights | DR |
| Signing key v1 retired | No new Sign; public key verifies history per trust | Asymmetric lifecycle |
| HMAC secret v1 past grace window | No v1 MAC Generate/Verify outside policy | Shared secret lifecycle |
| JWT v1 key exists but token expired | **DENY** | Token validity independent of rotation |
| KMS outage during old record read | Fail closed/approved DR/bounded lease | Availability vs security |
| Legacy key officially compromised | Incident path, do not auto-enable reads | Risk response |

### 13.2. Negative Tests Matter More Than a Single Round-Trip

A passing **Encrypt v1 → Decrypt v1** test proves only the basic happy path. After rotation, you must test:

- **Denying Encrypt v1** at the application and **provider boundary when enforceable**.
- **Denying Unwrap/Decrypt** when tenant, record, identity, or key purpose is wrong.
- **Denying Disabled/Suspended old keys** per actual state.
- **Preventing key ID/version substitution via untrusted payloads.**
- **Catching `AEADBadTagException`** without leaking partial plaintext.
- **Rejecting older stored ciphertext revisions** if business policy requires anti-rollback.
- **Not leaking key-existence details** in external error messages.

If you only test Java application policy while the KMS role still lets callers **Decrypt the old key directly**, an RCE can bypass it. Test the **direct API path** in staging and verify against the provider contract.

### 13.3. Testing Restores Instead of Blindly Trusting Backups

A DR drill should include:

1. An **un-re-encrypted** v1 record.
2. A v1 record whose **EDK was rewrapped** to a new KEK.
3. A record **re-encrypted under DEK-v2**.
4. An old signature requiring **public-key Verify**.
5. A **retired** key with historical-use policy.
6. A **disabled** key that must reject operations.
7. A backup in another region/partition with approved access policies.

Measure **RTO, key restore availability, integrity verification, and the ability to deny unauthorized callers**. Never treat a backup tool reporting "success" as proof that historical Decrypt actually works.

## 14. Auditing and Monitoring When Multiple Key Versions Coexist

### 14.1. Fields to Include in Audit Events

| Field | Why it is needed |
|---|---|
| Principal/service identity | Who performed the historical read |
| Tenant, resourceRef, requestId | Ties the operation to data permissions |
| Key family and **immutable key version** | Proves v1/v2 usage matches intent |
| Algorithm, key purpose, envelope format | Detects key/algorithm confusion |
| Operation ENCRYPT/DECRYPT/WRAP/UNWRAP | Separates new-use from historical-use |
| Key state/cryptoperiod decision | Spots retired-key usage for new Encrypt |
| Policy revision and effectiveAt | Investigates stale permissions |
| KMS provider request ID/outcome | Correlates application with data plane |
| Migration revision/batch/checkpoint | Prevents data overwrites and tracks progress |
| Reason/outcome of integrity errors | Detects tampering or format bugs |

**Never log** raw DEKs/KEKs, HMAC secrets, private keys, plaintext records, KMS Decrypt responses, or tokens. **Key IDs** may reveal topology/tenants; audit logs still require access controls and retention.

### 14.2. Useful Metrics

- **Percentage of new Encrypts using the active key** — goal is zero new Encrypts under retired versions.
- **Count of ciphertexts/EDKs still depending on each old key version** by tenant, storage, and backup.
- **Historical Decrypt/Unwrap count** by principal, key version, and resource scope.
- **Migration CAS conflicts**, retries, failures, and remaining records.
- **KMS Unwrap errors** and AEAD authentication failure rates after rotation.
- **Stale key-state cache age/propagation lag** across instances/regions.
- **Grants still allowing Encrypt with retired keys** or overly broad Decrypt scopes.
- **Restore drill coverage** for retired key versions.
- **Active raw DEK leases** and lifetimes exceeding policy.
- **Key dependency count prior to Destroy**, including archives/backups.
- **JWTs/verifiers needing old public keys** and HMAC consumers still accepting old secrets.

A metric showing **zero old-key reads for 30 days** does not prove destruction is safe. Archival data may be read only once every few years or be under legal hold.

### 14.3. Preventing "Read-Only" from Becoming a Permanent Backdoor

Each old key should document:

- **Owner and justification for continued historical use.**
- **Expected remaining dependencies** and next review deadline.
- **Audited allowed operations/principals.**
- **Retention/legal constraints.**
- **Migration plan** if risk reduction is required.
- **Backup/restore references** and audit evidence.
- **Incident flag** if the key shows signs of compromise or tampering.

A key left `READ_ONLY` indefinitely **is not inherently a vulnerability** if archives require long-term storage and protective policies are solid; however, lacking an owner, periodic review, IAM scoping, or restore capability is a major operational risk.

## 15. Case Study: Customer Data Platform After Three Rotations

### 15.1. Context

A company retains customer records, invoices, and backups across multiple years:

~~~text
2024: DEK-v1 for a set of records
2025: DEK-v2 for new records
2026: DEK-v3 for new records

KEK:
  tenant-a-kek-v5 protects many old EDKs
  tenant-a-kek-v6 is ACTIVE for new EDKs

Storage:
  Primary DB, object archive, nightly backups, DR replica

Service:
  Java Customer API, background migration worker, KMS/HSM
~~~

Everyone agreed to move **writes** to DEK-v3. However, a migration script simply changed config `CURRENT_DEK_VERSION=3` and deleted DEK-v1 from the secret store. Old records with ciphertexts under v1 could no longer Decrypt. The operations team tried changing key IDs in the database to v3, causing GCM tag checks to still fail.

**The root mistake** was treating rotation as **changing the current config value**, ignoring **historical ciphertext dependencies and key material**.

### 15.2. Remediation Design

**Step 1 — Inventory by material/version.** Count all records holding content DEK-v1/v2/v3 and all EDKs under KEK-v5/v6. Classify archives, backups, replicas, and legal holds as well.

**Step 2 — New-use policy.** Only ACTIVE DEK-v3 is permitted to Encrypt new payloads. v1/v2 allow historical Decrypt per principal/tenant/record policy, except any compromised or suspended keys.

**Step 3 — Metadata format.** Each envelope stores format/algorithm, immutable content `keyRef/version`, nonce/tag, wrapping `keyRef/blob`, and AAD schema. Never use a current alias as a historical reference.

**Step 4 — Key resolver.** The crypto service receives key ID/version from a validated envelope; the registry and KMS resolve the right material and usage state. IAM/authorization blocks cross-tenant and unauthorized reads.

**Step 5 — Rewrap old KEKs if needed.** EDKs under KEK-v5 can be rewrapped to KEK-v6 under the provider contract without changing DEKs. Content ciphertexts and content AAD stay unchanged.

**Step 6 — Re-encrypt legacy DEKs if needed.** Workers read with v1/v2, re-encrypt with v3 and fresh nonces, and atomically update envelopes via CAS. Audit migration outcomes with bounded retries.

**Step 7 — Validate.** Perform test reads across representative old and new versions; test wrong-tenant, tampered ciphertext, disabled key, KMS outage, and concurrent updates.

**Step 8 — DR and retention.** Old backups needing KEK-v5/DEK-v1 must not be dropped prior to restore tests and dependency reviews. Records moved to v3 in the primary DB do not imply old backups no longer need v1.

**Step 9 — Decommission.** Once all paths needing historical Decrypt have migrated, owners/security approvers evaluate disabling/destroying v1/v2 per retention laws and policy; retain required tombstones/audits.

### 15.3. A Special Read Request

Suppose an auditor has permission to inspect **2024 `invoice-A`**, without access to tenant B's invoices. The right read path:

~~~text
Auditor identity -> role + tenant A + invoice-A read authorization
        |
        v
Load envelope(invoice-A) -> contentKeyRef DEK-v1
        |
        v
Check DEK-v1 historical usage state
        |
        v
KMS Unwrap EDK with exact KEK reference and context
        |
        v
AES-GCM Decrypt with DEK-v1 + nonce + content AAD
        |
        v
Return invoice-A, audit purpose = AUTHORIZED_ARCHIVE_READ
~~~

**Never grant an auditor raw KEKs or private keys** merely to view a document. If the user only needs to inspect the invoice via the application, the service can execute crypto inside its boundary and return business-authorized content.

### 15.4. What If DEK-v1 Is Confirmed Compromised?

When v1 is **COMPROMISED**, the organization must not continue normal historical reads and merely turn up auditing. It must:

1. Lock down key v1's scope, affected users/services/hosts, and dependent records.
2. Isolate credentials/processes and inspect logs/dumps/storage access per incident procedures.
3. Determine which ciphertexts the attacker may possess.
4. Prioritize migrating to new material based on risk, without claiming attacker-copied ciphertexts are "re-protected."
5. Audit all KEK/EDK backups and provider key usage.
6. Adjust archive access/trust policies as needed with approvals and documentation.

**Core distinction:** A **RETIRED yet trusted** v1 can be used for historical Decrypt. A **COMPROMISED** v1 requires its own risk workflow and must not be treated as "safely read-only."

## 16. Operations Runbook for Reading with Old Keys

### 16.1. Before Rotation

1. **Define scope:** Key family, algorithm, owner, tenant, purpose, current material version, and all producers/consumers.
2. **Identify rotation type:** DEK, KEK, signing key, HMAC, KDF root, certificate, or credential?
3. **List dependencies:** ciphertexts, EDKs, backups, archives, snapshots, JWKS/verifiers, and recipients where applicable.
4. **Define new-use cryptoperiod:** when Encrypt/Sign stops using the old material.
5. **Define historical-use policy:** which principals still need Decrypt/Verify, until when, and under which states?
6. **Confirm provider semantics:** Key ID/version APIs, aliases, automatic rotation, ciphertext blobs, grace periods, deletion/restore behavior.
7. **Plan for failures:** metadata-safe rollback, KMS outages, key-state propagation, migration concurrency.
8. **Ensure backup/DR:** test restoring a representative record with the old key before transitioning states.

### 16.2. During Rotation

~~~text
T0: Create/activate new material vNext.
T1: Verify new key algorithm/purpose/IAM and positive tests.
T2: Switch new encryption/signing to vNext.
T3: Mark old material READ_ONLY under approved policy.
T4: Verify:
    - New Encrypt selects vNext
    - Old Decrypt still selects vOld
    - Old Encrypt denied
    - Wrong tenant/principal denied
    - KMS provider/audit decisions aligned
T5: Record effectiveAt, policy revision, key IDs and owner.
~~~

**T2 and T3 require a consistency plan.** In multi-instance systems, a pod holding stale config might continue encrypting with vOld. Use controlled rollouts, desired-state reconciliation, and provider-level restrictions when dictated by risk.

### 16.3. After Rotation

- Monitor for **zero new Encrypts with the old key** and valid old-key Decrypt volumes.
- Track **ciphertext/EDK dependency counts** across primary storage, archives, and backups.
- Manage **migration** in batches with CAS, error handling, and checkpoints.
- Bound **cache TTLs** for historical DEKs; check revoke/disable behavior.
- Watch for **KMS API denials, stale aliases, unknown versions, and wrong AAD**.
- Exercise **reads/restores** of old records across required environments.
- Only once dependencies are resolved should Destruction be proposed with approvals and evidence.

### 16.4. Before Destroying an Old Key

A Destroy approval ticket should contain:

~~~text
keyRef/version:
keyOwner:
reason/approval/ticket:
cryptoperiod end:
new-use stopped evidence:
remaining primary ciphertext count:
remaining archive/backup/snapshot dependencies:
rewrap/re-encrypt migration result:
provider backup/escrow/replica checks:
DR restore drill result:
legal hold / retention decision:
planned destroy effective time:
rollback/recovery limitations:
independent reviewer:
~~~

**Do not destroy a key simply because `lastUsedAt` is old or the primary DB EDK count is 0.** Historical backups, external encrypted exports, or rarely read data may still need the old key.

### 16.5. Responding When Historical Decrypt Suddenly Fails

Short runbook:

1. **Do not flip the current key to guess.** Pause automated migration on the affected dataset.
2. Identify **key ID/version, provider, tenant, record, algorithm, schema, and state** from protected sources.
3. Cross-check **KMS audits, key inventory, policy revisions, and key rotation events**.
4. Inspect **EDK/wrap context, AAD canonicalization, nonce/tag**, and ciphertext integrity.
5. Distinguish **key not found/disabled**, **permission denied**, **KMS outage**, and **AEAD tag failure**.
6. Use only **approved restore/fallback routes**; never import raw KEKs into a JVM ad hoc.
7. Test representative old and new records to confirm fixes do not break other versions.
8. Record audit evidence and root cause; never attach raw keys or plaintext to tickets.

## 17. Implementation Checklist: Reading with an Old Key

1. **Cryptoperiod:** Are new Encrypt/Sign periods separated from historical Decrypt/Verify periods?
2. **Owner:** Does every old key version still have an owner, usage purpose, and retention justification?
3. **Key references:** Do ciphertexts store an immutable key ID/version or provider blob with enough data to select old material?
4. **Algorithms:** Are format/algorithm/nonce/tag and AAD schemas stored or deterministically reconstructed?
5. **Purpose:** Is DEK restricted to Content Encrypt/Decrypt, KEK to Wrap/Unwrap, and signing key to Sign/Verify?
6. **No key guessing:** Does the API avoid iterating over old keys to unlock metadata-less records?
7. **Single-write:** Does new Encrypt use only current ACTIVE material, never READ_ONLY keys?
8. **Multi-read:** Do historical version Decrypts execute only when state and policy permit, rather than assuming all old keys stay active?
9. **Provider behavior:** Have automatic rotation, key versions, aliases, ciphertext blobs, and disabled-state semantics been verified?
10. **IAM:** Do principals hold Decrypt/Unwrap scoped by key family, tenant, environment, and purpose—without Export/Destroy by default?
11. **Business authorization:** Is caller permission on the record checked before calling KMS?
12. **Metadata trust:** Are tenant, record ID, keyRef, and state verified from trusted sources rather than arbitrary HTTP bodies/envelopes?
13. **AAD:** Does content AAD bind immutable context so it does not inadvertently break during a KEK-only rewrap?
14. **Nonce:** Do new AES-GCM Encrypts use unique nonces per DEK; and if wrapping with GCM, unique wrap nonces per KEK?
15. **Tag:** Does Decrypt always verify the AEAD authentication tag before returning plaintext?
16. **Key rotation:** Are KEK rewrap, DEK re-encrypt, and post-rotation public-key signature verification separated?
17. **Migration:** Do batch/lazy migrations enforce revisions/CAS, bounded retries, auditing, and controlled rollbacks?
18. **Atomicity:** Are ciphertext + keyRef/version + nonce/tag + metadata written consistently?
19. **Old-key permissions:** Are READ_ONLY keys blocked from new Encrypts; and if the provider lacks native state support, do gateways/IAM block bypasses?
20. **Compromise:** Are normal reads disabled for compromised material, backed by an incident-approved recovery workflow?
21. **Cache:** Do cached old plaintext DEKs enforce TTL/size/scope limits to avoid indefinite retention or post-revocation use?
22. **Drift:** Do key-state and policy events carry revisions/effective times to prevent stale events from re-enabling permissions?
23. **Backups:** Do historical ciphertexts have EDKs, KEK versions/material, AAD, and valid restore paths?
24. **DR:** Has opening real records in a test/recovery environment been tested with old versions and proper authorization?
25. **Retention:** Were primary DBs, backups, archives, and legal holds reconciled prior to Destroy?
26. **Audit:** Are keyRef/version, principal, action, result, and migration revision logged without raw keys or plaintext?
27. **Monitoring:** Are old-key read counts, remaining dependent records, AEAD/KMS errors, and migration progress visible?
28. **Concurrency:** Does re-encryption avoid overwriting newer updates, with explicit CAS conflict handling?
29. **Resilience:** Do KMS outages have bounded retries/approved DR without hardcoded fallback KEKs?
30. **JWT/Sign:** Can old public keys verify within trust/expiry bounds while retired private keys are blocked from new signing?
31. **HMAC:** Are old shared secrets accepted for Verify only during a finite grace window with anti-replay protections?
32. **Password hashes:** If rotating peppers, are Verify/Rehash separated from AES Decrypt without storing plaintext passwords?
33. **Destruction:** Are approvals, dependent-key inventories, backup/escrow reviews, and restore tests verified prior to destruction?
34. **Negative tests:** Are old Encrypt denied, cross-tenant denied, tamper rejected, disabled key denied, and stale CAS rejected all tested?
35. **Final acceptance:** Is there evidence of both **successfully reading valid ciphertexts** and **blocking out-of-scope access** in the data plane?

## 18. Self-Check Questions

**Question 1.** Why might DEK-v1 still be needed after DEK-v2 becomes ACTIVE?

**Answer:** Because ciphertexts encrypted under v1 cannot automatically be decrypted with v2. You must keep v1 for policy-governed historical Decrypt or re-encrypt old data under v2 before retiring/destroying v1.

**Question 2.** What does `READ_ONLY` mean for an old key?

**Answer:** It is a logical state/policy that **forbids creating new ciphertexts** with the old key while **permitting authorized historical Decrypt**. Not every KMS/HSM natively offers `READ_ONLY` per material version.

**Question 3.** Why shouldn't you use only the `current-key` alias when reading ciphertexts?

**Answer:** An alias can change target after rotation. Historical ciphertexts require the exact immutable key reference/version or provider ciphertext blob capable of selecting the material used during Encrypt.

**Question 4.** Are the cryptoperiod for new Encrypts and the ciphertext retention period the same?

**Answer:** **No.** A key can stop creating new ciphertexts long before the multi-year retention period of the data it encrypted expires. New-use periods, historical-use policies, and data retention must be managed separately.

**Question 5.** If KEK-v3 rotates to KEK-v4, must content ciphertexts always be re-encrypted?

**Answer:** **Not necessarily.** You can rewrap the same DEK under the new KEK while keeping content ciphertexts unchanged if content AAD/format permits; the EDK and wrapping metadata must be updated consistently.

**Question 6.** Does rewrapping DEK-v1 under a new KEK change raw DEK-v1?

**Answer:** **No.** Rewrapping changes only the DEK's protection layer. Changing the DEK for existing payloads at rest requires re-encryption with a new DEK or an approved equivalent mechanism.

**Question 7.** If raw DEK-v1 was leaked, is rewrapping all EDKs under KEK-v4 enough?

**Answer:** **No.** An attacker holding DEK-v1 can still decrypt the corresponding ciphertexts; you must evaluate re-encryption and the scope of data that could have been copied.

**Question 8.** How does a service know which key version to use to Decrypt an old record?

**Answer:** From the **immutable `keyRef/version` in the validated envelope**, or a provider-defined ciphertext blob/reference, resolved via a trusted registry/KMS according to permitted scope and state.

**Question 9.** Should you try all keys v1, v2, v3 when `AEADBadTagException` occurs?

**Answer:** **No.** Investigate the root cause across keyRef/AAD/nonce/tag/context, and handle legacy metadata via approved migrations instead of building a key-enumeration oracle.

**Question 10.** Can AAD replace checking whether a user has permission to read a record?

**Answer:** **No.** AAD protects context integrity under AEAD, whereas user/tenant authorization must be checked from identity and resource permissions prior to calling KMS/Decrypt.

**Question 11.** When KMS Disables KEK-v1, do all plaintext DEK-v1 copies cached in the JVM become invalid immediately?

**Answer:** **No.** Caches may still hold raw DEKs and Decrypt offline. You need leases/TTLs/invalidation, workload/session controls, and dedicated key-compromise handling.

**Question 12.** Why must migration use compare-and-swap?

**Answer:** Because a writer can update the record after the migration worker reads an old revision. CAS prevents the worker from overwriting newer ciphertext with stale plaintext.

**Question 13.** When retrying an AES-GCM migration, can you reuse the nonce under the same key for different plaintext?

**Answer:** **No.** Nonces must be unique across Encrypt calls sharing a key. Retries require state/idempotency design and nonce generation that prevents reuse even across replicas and restores.

**Question 14.** Does an old record with a valid GCM tag prove it is the latest revision?

**Answer:** **No.** AEAD does not inherently prevent rollback; record revisions and anti-rollback policies must be protected and enforced at the storage/business layers.

**Question 15.** If DEK-v1 is deleted from the primary KMS while a backup still holds a copy of the material, is the data guaranteed crypto-erased?

**Answer:** **No.** You must account for all backups/escrows/replicas/cached copies and EDK unwrap paths; dropping metadata alone does not prove key destruction.

**Question 16.** If a KMS supports automatic rotation, must the application always specify the material version during Decrypt?

**Answer:** **There is no single rule.** Some providers embed material version info inside an opaque ciphertext blob and select the right version automatically. Follow the provider contract rather than fabricating versions.

**Question 17.** When signing key v1 expires for new Sign operations, might verifiers still need v1?

**Answer:** **They may need public verification key v1** and trust evidence to Verify old signatures. You do not need to keep the private key enabled for Sign in order to Verify.

**Question 18.** If a JWT carries an old `kid` still present in JWKS, should an expired old token be accepted?

**Answer:** **No.** You must check token expiry, issuer, audience, signature, algorithm, and session/trust policies. Keeping an old public key never extends token validity.

**Question 19.** Does marking an old HMAC secret as Verify-only in application config guarantee a receiver cannot forge a new tag?

**Answer:** **Not cryptographically**, as long as the receiver still holds the raw secret. HMAC is a shared-key MAC; enforce grant limits, finite acceptance windows, anti-replay, and real rotation.

**Question 20.** Can an old password hash be "Decrypted with pepper v1 and Encrypted with pepper v2"?

**Answer:** **No.** Password hashing is one-way. You verify per version and rehash when the user supplies a valid password, or require a reset if needed; never store plaintext passwords to migrate.

**Question 21.** Why should a `RETIRED` key and a `COMPROMISED` key not be treated identically?

**Answer:** A `RETIRED` key may be past its new-use period yet still trusted for policy-governed historical Decrypt. `COMPROMISED` means material/trust may have been exposed or abused, demanding incident response rather than normal historical reads.

**Question 22.** If an admin has permission to manage a KEK, should they implicitly be able to read every record encrypted under it?

**Answer:** **No.** Key administration, KMS Unwrap, and business record authorization should be separate duties requiring least privilege, separation of duties, and auditing.

**Question 23.** How do you know it is safe to destroy an old key?

**Answer:** You must prove every ciphertext/EDK/backup/archive/recipient still needing the material has been handled per retention, backed by owner approval, a key dependency inventory review, and restore tests. Checking `lastUsedAt` alone is insufficient.

**Question 24.** Why do old-key reads need dedicated auditing?

**Answer:** To detect cross-tenant access, post-cryptoperiod key usage, abuse of historical Decrypt, and migration failures, as well as to map old-key dependencies prior to rotation, revocation, or destruction.

## 19. Summary

**Reading with an old key** is essential so that **rotation does not break historical data**. Proper design is not "let every service keep using v1," but rather **using only the current key for new data protection**, while **reading old ciphertexts with the exact material/version that created them**, under appropriate IAM and business authorization.

Key points to remember:

- **Cryptoperiods are multi-faceted:** stopping new Encrypt/Sign does not mean immediately destroying old key versions; retention and historical Decrypt/Verify need separate governance.
- **Immutable key references:** ciphertexts/EDKs must capture key ID/version, algorithm, nonce/tag, AAD/context, and provider metadata to select the exact material.
- **DEK rotation differs from KEK rotation:** rewrapping an EDK does not rotate the DEK; replacing an old DEK for data at rest requires re-encryption.
- **Historical reads have boundaries:** only authorized principals, tenants, records, key purposes, and valid states; disabled/compromised keys must not get automatic archival exemptions.
- **Migration must be consistent:** CAS/transactions, fresh nonces, audits, and dependency counts prevent overwriting updates or losing data.
- **DR and crypto-erasure must account for every copy:** primary DBs, backups, archives, HSM recovery, local DEK caches, and consumer trust.
- **Verify differs from Decrypt:** signature public verification keys, shared HMAC secrets, and JWT token validity each have distinct lifecycles; never apply one policy blindly across primitives.

**Bottom line:** After rotation, **Encrypt new data with the new key; Decrypt old data with the exact old key when permitted; migrate under control; and destroy only when no valid dependencies remain**. Combining **immutable key versions, KMS/HSM, authorization, AEAD verification, auditing, and DR** enables the system to protect keys while continuing to access historical data safely.
