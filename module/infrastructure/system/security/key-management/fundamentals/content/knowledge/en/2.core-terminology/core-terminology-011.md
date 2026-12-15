# Cryptoperiod

> **Chapter:** Core Terminology  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is Cryptoperiod?

A **cryptoperiod** is the **time span during which a specific cryptographic key is authorized for use for one or more defined cryptographic purposes**. Purposes may include encrypting new data, decrypting encrypted data, creating digital signatures, verifying signatures, or computing and checking Message Authentication Codes (MACs).

This term is an important part of **key management** because a key should not be used indefinitely merely because it still exists in a KMS, HSM, or database. The longer a key is used, the larger the volume of data and number of operations depending on that single key can grow; if the key is compromised, the blast radius is usually larger as well.

However, **reaching the end of the period for protecting new data does not necessarily mean the key must be destroyed immediately**. Previously created data, backups, or signatures may need decryption or verification for much longer.

Example: a payment service uses AES key version `v1` to encrypt transactions from January through the end of March. From April onward, the service encrypts new data only with `v2`; yet it still needs a way to decrypt January–March transactions with `v1` during reconciliation. This is why cryptoperiods must be designed by **usage purpose**, rather than simply setting one general expiration date and deleting the key.

### Key Points

- **Cryptoperiod is the time a key is permitted for use**, not synonymous with the entire time the key remains stored.
- The same key may have different **periods for creating new protection** and **periods for processing already-protected data**.
- When a cryptoperiod ends, the system must change behavior accordingly: select a new key, stop forbidden operations, restrict access, and destroy the key when no dependencies remain.
- Appropriate duration depends on key type, algorithm, data sensitivity, usage volume, threat model, and retention requirements; **there is no single number safe for every key**.

## 2. Two Important Periods: Originator and Recipient

In key management, two phases can be distinguished by the role of the cryptographic operation.

| Period | Meaning | Example for AES-GCM | Example for Digital Signatures |
| --- | --- | --- | --- |
| **Originator-usage period** | Key is permitted to **apply new cryptographic protection** | Encrypting a new record | Private key creating a new signature |
| **Recipient-usage period** | Key is permitted to **process or check already-protected data** | Decrypting an old record | Verifying a previously created signature |

The names of these two periods reflect **roles in cryptographic operations**, not necessarily two separate organizations: the same backend may both encrypt when writing data and decrypt when reading data.

In many storage systems, the time permitted to decrypt old data will be longer than the time permitted to encrypt new data. For digital signatures, a private key may only sign for a short window, while verifying historical signatures still requires the public key, certificate, and appropriate trust evidence afterward.

### Timeline Example

The dates below are for **policy illustration only**, not recommended standard durations:

~~~text
01/01/2027            01/04/2027                       01/04/2028
    |----------------------|----------------------------------|
    | v1 may encrypt new   | v1 may only decrypt old data     |
    | and decrypt data     |                                  |
    |----------------------|----------------------------------|
                         ↑                                  ↑
                 Start using v2                   End v1 decrypt permission
                                                  (if dependencies resolved)
~~~

A backup created in February may still depend on `v1`. Therefore, the end date for decryption permission must be decided together with **backup retention periods, recovery needs, and data migration plans**. If backups still need reading in 2029, the illustrative schedule above must be adjusted or data must be migrated to a valid key before disabling `v1`.

> **Design principle:** Separate operations that *create new protection* (encrypt/sign/MAC generate) from operations that *process old protection* (decrypt/verify). Both must have explicit limits and permissions.

## 3. How Does Cryptoperiod Differ from Key Lifecycle and Rotation?

These concepts are closely related yet solve different questions.

| Concept | Question Answered | Common Confusion |
| --- | --- | --- |
| **Cryptoperiod** | **Which operations, and in what timeframe**, is a key allowed to perform? | Ending new-encryption time does not mean all operations must stop |
| **Key lifetime / retention** | How long does the key **exist or remain retained**? | A key may still exist to decrypt old data after stopping new encryption |
| **Key rotation** | **When and how do we switch to a new key**? | Rotation does not automatically re-encrypt all old ciphertexts |
| **Key expiration / policy cutoff** | **When does usage permission or status expire**? | A single `expiresAt` field may fail to represent both operation groups |
| **Key revocation / disable** | **When must trust cease or usage be blocked**? | A compromised key may need revocation before its scheduled date |
| **Key destruction** | **When may key material be destroyed**? | Deleting a key too early can render backups unrecoverable |
| **Certificate validity** | **In what timeframe is the certificate binding public key to identity valid**? | Certificate validity does not define the entire private key cryptoperiod |

A practical lifecycle usually consists of **generation → provisioning → activation → usage → rotation/retirement → controlled retention → destruction**. Cryptoperiod sets usage boundaries within that lifecycle.

~~~mermaid
flowchart LR
    A[Generate key] --> B[Pending activation]
    B --> C[Permitted to protect new data]
    C --> D[Process old data only]
    D --> E[Stop all usage]
    E --> F[Destroy when no dependencies remain]
    C -->|Key leak / severe risk| X[Emergency disablement]
    D -->|Key leak / severe risk| X
    X --> Y[Investigate, switch key, process data]
~~~

Not every KMS platform offers a built-in "decrypt-only" state for each key or key material version. When the KMS service does not directly support it, design a **key-selection and policy-enforcement layer in the application**, combined with IAM/KMS policies and operational workflows. Simply turning the old key completely off in KMS can simultaneously block decryption of valid data.

## 4. Why Must Cryptoperiods Be Bounded?

### 4.1. Limiting Scope When a Key Is Compromised

An AES key used for many years can protect a huge volume of data. If that key is copied without authorization, an attacker can decrypt every ciphertext they obtain under that key, including ciphertexts stored years earlier.

Switching to a new key per cryptoperiod helps **reduce the amount of new data continuing to depend on the old key**. However, **rotation does not retroactively make old ciphertexts safe if the old key was already compromised**. During an incident, determine which ciphertexts are affected and potentially re-encrypt them with a new key.

### 4.2. Limiting Operation Volume and Algorithmic Constraints

Some cryptographic modes have security limits tied to key usage count, volume of data processed, ciphertext length, or nonce generation. For instance, **AES-GCM requires never reusing a (key, nonce) pair**. Even before rotation day arrives, the system must replace the key or stop using it if nonce uniqueness can no longer be guaranteed or the designed usage limit is reached.

Therefore, practical policies can combine:

~~~text
End new-encryption permission when:
    time limit reached
    OR operation / data quota reached
    OR suspected key compromise, misconfiguration, or incident
    OR standard or policy mandates key replacement.
~~~

**Cryptoperiod is a time-based limit**, whereas limits on usage count and data volume are **supplementary constraints**; both must be evaluated when deciding whether to continue using a key.

### 4.3. Reducing How Long Access Permissions Persist

When a key lives long, old service accounts, staff, application versions, and environments may retain unneeded usage permissions. Governing cryptoperiods forces systems to periodically review **owners, encrypt/decrypt/sign permissions, IAM/KMS policies, and old-data needs**.

### 4.4. Ensuring Operability and Auditability

Defining clear timeframes helps organizations schedule creating new keys, migrating data, notifying dependent systems, storing approval records, testing backups, and producing audit evidence.

The goal is not merely "changing keys frequently," but changing **at the right time, with the right scope, and without losing valid data**.

## 5. What Factors Determine a Cryptoperiod?

There is no single rule like "every key must rotate every 30/90/365 days" usable verbatim across all systems. Start from the threat model and concrete requirements.

| Factor | Design Question | Direction of Impact |
| --- | --- | --- |
| **Data sensitivity** | Does the key protect ordinary data or data with severe exposure consequences? | High-risk data may need shorter new-protection periods or smaller-scope keys |
| **Data volume / operation count** | How many records, bytes, signing requests, or MACs does the key process? | High volume may require quotas and earlier rotation |
| **Algorithm and mode** | Are there specific message, nonce, block limits, or standard mandates? | Must never exceed safety limits even while time remains |
| **Sharing scope** | Does one key protect one record, one tenant, one service, or an entire platform? | Broader scope means greater potential damage upon compromise |
| **Exposure likelihood** | Does the key stay in HSM/KMS or get exported frequently to RAM across many hosts? | Higher exposure requires tighter controls and matching durations |
| **Data/backup lifetime** | How long must data be decrypted or evidence verified? | Old-data processing and key retention may outlast new-protection periods |
| **Environment and permissions** | Is production isolated from dev/staging? Who uses which operations? | Policies should separate by environment, identity, and task |
| **Legal/standard requirements** | Are industry regulations or internal policies applicable? | Check limits and recordkeeping mandated by actual applicable policies |
| **Recoverability** | Can keys, backups, and data be recovered after an incident? | Never destroy or disable old data access without migration/recovery plans |

Record the **rationale for choosing durations** in an architectural decision with an accountable owner, rather than simply setting a `KEY_TTL_DAYS` environment variable and calling it done.

## 6. Cryptoperiod by Key Type

### 6.1. Symmetric Encryption Keys (AES, ChaCha20)

Encryption keys are used directly for new data during the originator period. Once that period ends, the old key may only be used to **decrypt old ciphertexts** during the recipient period if policy permits.

Example: an application creates a new AES key version quarterly; the application encrypts with the current version and stores the key identifier alongside the ciphertext. When reading, the application determines the right old version to decrypt. Version-based key selection must be compatible with the KMS mechanism or cryptographic library in use.

In a **one DEK per object** design, the time a DEK is used to encrypt may be very short, yet permission to decrypt with that DEK remains needed until the object is deleted or re-encrypted. Meanwhile, the plaintext DEK in RAM should only exist for the brief span required for the operation. These are **three different timeframes**.

### 6.2. KEK and Envelope Encryption

With **envelope encryption**, the **Data Encryption Key (DEK)** performs direct encryption; the **Key Encryption Key (KEK)** protects the DEK, usually residing in KMS/HSM.

~~~mermaid
flowchart TD
    APP[Application] -->|Use current DEK| ENC[Encrypt new data]
    ENC --> STORE[(Ciphertext and metadata)]
    APP -->|Send DEK to wrap / receive wrapped DEK| KMS[KMS / HSM holding KEK]
    KMS --> WDEK[Wrapped DEK]
    WDEK --> STORE
    STORE -->|Read old data| DEC[Decrypt by appropriate key ID / version]
    DEC -->|Authorized unwrap| KMS
~~~

When a **KEK's cryptoperiod for wrapping new keys** ends, the system can switch to a new KEK for subsequent DEKs. Old wrapped DEKs still need unwrapping capability for as long as the data remains valid.

**Rewrapping a DEK** replaces the DEK's protection layer with a new KEK (if architecture and KMS support it) without re-encrypting all data. **Re-encrypting data** decrypts and re-encrypts data with a different DEK. The two operations differ in cost and security impact.

Some KMSs manage key material versions and automatically select the version to decrypt from metadata in the ciphertext; others require applications to store or supply version identifiers. Follow the specific KMS's API contract. **Automatic KMS rotation does not inherently block old key usage, change access policies, or re-encrypt old data.**

### 6.3. Digital Signature Private Keys

A **private key** creating signatures must have a clear period during which **new signing is permitted**. When that period ends, workflows must switch to a new private key. Systems may still need to verify old signatures with the corresponding **public key**.

Long-term signature verification is not as simple as checking the mathematical signature: depending on business needs, you may also need to know **whether the certificate was trusted at signing time, when the certificate was revoked, and whether trustworthy timestamp evidence exists**. A digital certificate's expiration date does not automatically prove signatures created earlier are invalid; nor should old signatures be blindly assumed valid while ignoring certificate status and verification policies.

Never export a private key from HSM/KMS merely to support historical verification: **verification uses the public key**, along with appropriate evidence and trust policies.

### 6.4. HMAC Keys

HMAC keys can generate MACs for webhooks or inter-service messages. When replacing a key, the recipient may need to accept MACs created from the old key within a **bounded transition window** to handle in-flight requests or valid retries.

Do not keep old HMAC keys capable of generating valid messages indefinitely. Combine **timestamps, event ID/nonce, acceptance time windows, and replay protection**; rotating while still accepting old HMAC keys forever undermines the goal of retiring old keys.

### 6.5. TLS Keys and Digital Certificates

Private keys used for TLS authentication and associated certificates have their own replacement schedules. **Certificate validity**, **private key cryptoperiod**, and **session key lifetime** are distinct concepts. Modern TLS protocols typically establish ephemeral session secrets; do not equate session key lifetimes with the server's private key rotation cycle.

## 7. Designing Cryptoperiod Policies in Systems

A key management record should describe at least:

| Field | Purpose | Illustrative Value |
| --- | --- | --- |
| `keyId` / `version` | Identify key or version | `payment-dek-v4` |
| `purpose` | Permitted tasks | `ENCRYPT_DECRYPT` |
| `activatedAt` | Start allowing usage | `2027-01-01T00:00:00Z` |
| `protectUntil` | Cutoff to stop **creating new protection** | `2027-04-01T00:00:00Z` |
| `processOldUntil` | Cutoff to stop **processing old data** per policy | `2028-04-01T00:00:00Z` |
| `status` | Operational state | `ACTIVE`, `RETIRED`, `SUSPENDED`, etc. |
| `owner` | Accountable team or service | `payments-security` |
| `usageLimit` / `usageCount` | Supplementary quotas per algorithm and risk | Limit set by design |
| `retentionDependencies` | Backups/data needing key retention | Dependency list or policy ID |

The fields above are an **illustrative model**, not a mandatory schema across all KMSs. Systems should use timestamps with explicit timezones (typically UTC), clearly define **inclusive/exclusive** bounds, synchronize clocks, and log policy changes.

### Separating "May Encrypt" and "May Decrypt" Checks

The Java 17 example below shows two distinct decisions. The code demonstrates a **policy-checking layer**, not performing cryptographic operations:

~~~java
import java.time.Instant;

enum KeyState {
    ACTIVE, RETIRED, SUSPENDED, COMPROMISED, DESTROYED
}

record KeyCryptoperiod(
    String keyId,
    Instant activatedAt,
    Instant protectUntil,
    Instant processOldUntil,
    KeyState state
) {
    KeyCryptoperiod {
        if (keyId == null || keyId.isBlank()
                || activatedAt == null
                || protectUntil == null
                || processOldUntil == null
                || state == null
                || !activatedAt.isBefore(protectUntil)
                || processOldUntil.isBefore(protectUntil)) {
            throw new IllegalArgumentException("Invalid key policy");
        }
    }

    boolean mayEncryptNew(Instant now) {
        return state == KeyState.ACTIVE
                && !now.isBefore(activatedAt)
                && now.isBefore(protectUntil);
    }

    boolean mayDecryptOld(Instant now) {
        return (state == KeyState.ACTIVE
                    || state == KeyState.RETIRED)
                && !now.isBefore(activatedAt)
                && now.isBefore(processOldUntil);
    }
}

// New encryption:
// if (!currentKey.mayEncryptNew(Instant.now())) {
//     throw new SecurityException("Key not authorized for encryption");
// }
//
// Decrypting old ciphertext:
// KeyCryptoperiod historicalKey = lookupByKeyId(ciphertext.keyId());
// if (!historicalKey.mayDecryptOld(Instant.now())) {
//     throw new SecurityException("Key not authorized for decryption");
// }
~~~

Bounds are interpreted as half-open intervals **[start, end)**: at the exact instant `protectUntil`, the system **must no longer encrypt new data** with that key. `RETIRED` in this example means **stop new encryption yet may decrypt old data**; it is not equivalent to the `DISABLED` state of every KMS provider.

**Limitations of the example:**

- Final decisions must also weigh **IAM/KMS permissions, business data access permissions, operation quotas, incident state, and tenant policies**.
- Never trust `keyId`, `now`, or metadata supplied by external clients to decide permissions; use system clocks and authenticated metadata.
- When a private key/DEK is suspected of compromise, **decryption may also need blocking**, entering a controlled recovery workflow and evaluating related data.
- If KMS rejects an operation, the application must never "bypass" the check using an out-of-band key copy.
- When multiple instances encrypt concurrently, **key cutover must be consistent**, managing nonces and updating state without creating an overdue key usage window.

## 8. Executing Rotation as a Cryptoperiod Nears Its End

Reference workflow for systems using KMS/HSM and envelope encryption:

1. **Inventory:** identify key, purpose, owner, protected data volume, backups, and dependent systems.
2. **Policy review:** check end dates, usage levels, standard requirements, risk changes, and recoverability.
3. **Create successor key/version:** use a secure cryptographic source; configure least-privilege KMS permissions, test encryption and decryption capability.
4. **Switch write flows:** applications select the new key for all data requiring protection from the effective timestamp, storing metadata sufficient to locate the right key on read.
5. **Maintain needed read flows:** retain decryption capability for old ciphertexts during the approved period, limiting permissions and monitoring access.
6. **Migrate dependencies:** rewrap DEKs or re-encrypt data if needed; test backup restores, multi-region data, and integrated systems.
7. **Retire and destroy:** delete old key material only once proven no dependencies remain or valid retention has expired; record approver and verification evidence.

~~~mermaid
sequenceDiagram
    participant Ops as Key management team
    participant KMS as KMS/HSM
    participant App as Application
    participant Store as Data store
    Ops->>KMS: Create version v2, configure permissions
    Ops->>App: Switch new encryption key to v2
    App->>KMS: Generate / wrap DEK under v2
    App->>Store: Write new ciphertext with key metadata
    App->>Store: Read historical v1 ciphertext
    Store-->>App: Ciphertext + old wrapped DEK
    App->>KMS: Unwrap using appropriate version
    KMS-->>App: Result if still permitted
    Ops->>Ops: Verify backups, migration, and audits
    Ops->>KMS: Retire / destroy v1 once criteria met
~~~

**Emergency case:** if a key is compromised, do not wait for the cryptoperiod to end. Respond immediately: isolate compromised identities, restrict or disable the key per risk level, identify ciphertexts that may have been read, switch keys, and re-encrypt appropriate data. Incidents may require accepting a controlled service disruption to stop ongoing data leakage.

## 9. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Setting a single `expiresAt` and using it for both encrypt and decrypt | Write expiration also loses the ability to read old ciphertexts | Separate new-protection policy from old-data processing |
| Changing key alias without checking old data | Decryption/recovery flows can fail | Verify versions, metadata, and decryption capability before rollout |
| Allowing old keys to encrypt indefinitely | New data continues depending on a key that should retire | Enforce end cutoff in the new-protection creation path |
| Setting only a time limit while ignoring AES-GCM/nonce limits | Cryptographic risk can rise before time expires | Manage nonces, usage counts, and algorithm limits |
| Treating KMS rotation as a complete fix upon key compromise | Previously collected old ciphertexts can still be decrypted | Investigate incident, evaluate rewrap/re-encrypt |
| Disabling/deleting KEK while backups still depend on it | Cannot decrypt or recover data | Inventory wrapped DEKs, rehearse restores, schedule destruction |
| Believing certificate expiration invalidates historical signatures | Wrong conclusions about signed records | Verify by signing time, certificate status, and trust evidence |
| Keeping old private keys to "verify signatures" | Increases signing key exposure risk | Use public keys along with historical verification evidence |
| Having no owner, monitoring, or pre-expiry alerts | Delayed key changes, outages during cutover | Assign owner, alert schedule, runbooks, and audits |
| Letting clients supply timestamps/key IDs to bypass checks | Expired or wrong-tenant keys could be used | Use trusted metadata, permission checks, and system clocks |

## 10. Real-World Scenario: Customer Data Requiring Two-Year Retention

Suppose a customer record storage service uses AES-GCM to encrypt data; **DEKs are wrapped by a KEK in KMS**. Business regulations require retaining data for two years. Engineering specifies that the key used to **wrap new DEKs** must change periodically; old keys may still need to unwrap data remaining within the retention period.

**At the time of transitioning KEK from `v1` to `v2`:**

- The write service instructs KMS to use `v2` for subsequently created wrapped DEKs.
- Old records continue carrying metadata needed for KMS to unwrap using the appropriate version.
- The read path may only decrypt records the caller is authorized to access; permission to use the KEK does not replace business authorization checks.
- Operations evaluates whether old wrapped DEKs need **rewrapping**, especially if key compromise is suspected or to end dependencies on `v1`.
- Before disabling `v1`, the team tests restoring from backups, aged data, and deployment regions. If valid data cannot be unwrapped after turning off `v1`, the plan must be adjusted.

**If `v1` reaches its cutoff yet `v2` is not ready:** never silently allow all requests to keep using `v1` indefinitely. Trigger an approved exception process weighing risk and alerts, or pause new protection operations per the system's fail-safe design.

**If `v1` is compromised:** assess the likelihood an attacker obtained wrapped DEKs and ciphertexts, determine data scope, restrict permissions, rotate keys, and rewrap/re-encrypt when needed. Simply changing the KEK for new records cannot remove exposure of previously collected old data.

This scenario shows **cryptoperiods must go hand in hand with retention policies, access permissions, auditing, and recoverability**, because when an operation stops and when a key is destroyed are usually different times.

## 11. Pre-Production Checklist

- [ ] Clearly defined whether the key is for encryption, decryption, signing, verification, HMAC, or key wrapping?
- [ ] Defined timeframes for **creating new protection** and **processing old data** per purpose?
- [ ] Documented rationale for duration choices based on risk, key type, throughput, and applicable requirements?
- [ ] Accounted for algorithm limits, usage counts, and nonce rules alongside time-based schedules?
- [ ] Included key ID/version or metadata sufficient to read old data after rotation?
- [ ] Separated KMS permissions for encrypt/decrypt/sign from admin permissions under least privilege?
- [ ] Configured pre-expiry alerts, accountable owner, and fallback workflow if the new key fails?
- [ ] Tested reading old data, opening backups, and restoring after rotation?
- [ ] Distinguished DEK rewrapping from data re-encryption, and evaluated key compromise scenarios?
- [ ] Defined criteria for retirement, revocation, retention, key destruction, and audit evidence?
- [ ] Implemented a way to prevent using expired keys even when multiple apps or instances run concurrently?

## 12. Self-Check Questions

**1. Is cryptoperiod the time from key generation to key deletion?**  
No. Cryptoperiod is the period a key is authorized for a purpose. A key may be generated before taking effect and may be retained to process old data after stopping new data protection.

**2. Why separate the originator-usage period and recipient-usage period?**  
Because a key may need to stop new encryption/signing while old data/signatures still need decryption or verification. Separating the two avoids both extending unneeded permissions and losing data readability.

**3. When a KEK is rotated, are all DEKs and ciphertexts automatically re-encrypted?**  
No. That depends on the KMS product and architecture. The system may need to rewrap DEKs; if a DEK is compromised or data must change its direct encryption key, re-encryption may be needed.

**4. Why might a key need to be replaced early before its cryptoperiod end date?**  
Because the key may be compromised, policies may change, operation quotas may be reached, or nonce-reuse risk may arise so safety conditions can no longer be guaranteed.

**5. Does an expired signing certificate invalidate all signatures created earlier?**  
Not automatically. Historical signature verification must consider trust policy, trusted signing time, certificate status, and related evidence.

**6. Can an old key version be deleted right after switching to a new key?**  
Only after verifying no valid data, wrapped DEKs, backups, or workflows still need it. Otherwise, dependencies must be migrated or the key retained under controlled permissions.

## Remember

**Cryptoperiod defines when and for what purposes a cryptographic key remains authorized for use.** In key management, the timeframe for **creating new protection** usually differs from the timeframe for **processing already-protected data**. Effective cryptoperiod design must align with key type and algorithm, usage limits, KMS/HSM, envelope encryption, rotation, access control, auditing, data retention, recoverability, and revocation/destruction workflows. Setting an expiration date is only a small part of managing key usage duration safely.
