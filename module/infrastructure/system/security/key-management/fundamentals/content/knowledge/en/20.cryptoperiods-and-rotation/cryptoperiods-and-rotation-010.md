# Re-encryption — Re-Encrypting Data During Key Rotation

> **Chapter:** Cryptoperiods and rotation  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, distribution, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **re-encryption** and distinguish it from **key rotation**, **re-wrapping**, **KMS key re-encryption APIs**, changing aliases, updating metadata, and deleting keys.
2. Explain why re-encryption is needed when a **DEK leaks, a cryptoperiod expires, an algorithm/mode becomes obsolete, data scope changes**, or policy requires it.
3. Describe ciphertext versions during transition: from **old DEK + old ciphertext** to **new DEK + new ciphertext + new nonce/tag + envelope**.
4. Analyze risks during **concurrent reads and writes**, including lost updates, stale writers, moving key aliases, retries, crashes, and rollbacks.
5. Design a **state machine** for re-encryption covering preparation, inventory, migration, reconciliation, cutover, retaining old keys for reads, and destroying them once dependencies close.
6. Design versioned envelope schemas, **CAS/optimistic locking**, idempotent migration jobs, and recovery checkpoints.
7. Apply **AES-GCM with nonce uniqueness, authentication tags, and AAD** during re-encryption, including across object/tenant/version transitions.
8. Understand the role of **KMS/HSM**, KEK/DEK, plaintext exposure, IAM, and auditing in re-encryption workflows.
9. Plan **backup/DR, retention, multi-region, multi-tenant**, and evaluate data previously copied by attackers.
10. Read illustrative Java 17/SQL examples, compile checklists/negative tests, and answer real-world scenarios.

## 2. What Is Re-encryption?

**Re-encryption** is the process of creating **new ciphertext for data** by decrypting an existing ciphertext inside an authorized environment and then **encrypting the data again** under a newly approved **key, algorithm, parameter set, or cryptographic profile**.

In key management, the typical case is:

```text
Before state:
    Plaintext data P
      -> AES-GCM Encrypt(DEK-v1, nonce-v1, AAD-v1)
      -> ciphertext-v1, tag-v1

Migration:
    AEAD Decrypt(DEK-v1, nonce-v1, AAD-v1, CT-v1)
      -> plaintext P (exists only inside trusted runtime)
    AEAD Encrypt(DEK-v2, nonce-v2, AAD-v2, P)
      -> ciphertext-v2, tag-v2

After state:
    Data record references DEK-v2 and holds CT-v2 + nonce-v2/tag-v2
```

This operation directly touches **business data**. It differs from operations that only change the KEK wrapping layer around a key.

### 2.1. Before and After Diagram

```mermaid
flowchart LR
    subgraph OLD["Before migration"]
      K1["DEK v1"] --> C1["AES-GCM ciphertext v1"]
      W1["Wrapped DEK v1"] --> K1
    end
    C1 --> V["Verify tag + Decrypt in trusted runtime"]
    V --> P["Short-lived plaintext"]
    P --> E["Encrypt with DEK v2 + fresh nonce"]
    subgraph NEW["After migration"]
      E --> C2["AES-GCM ciphertext v2"]
      K2["DEK v2"] --> E
      K2 --> W2["Wrapped DEK v2"]
    end
```

A safe migration must ensure **plaintext P never leaks** into logs, queues, or unauthorized temporary files, and **new data ciphertext is never paired with the wrong wrapped DEK or key reference**.

### 2.2. Re-encryption Does Not Always Mean Changing Only the Key

Common cases include:

- Replacing the **DEK** while keeping the AES-GCM profile.
- Migrating mode/algorithm from a legacy profile to an **approved AEAD** cipher.
- Changing data format or AAD schemas during a semantics-preserving migration.
- Changing cryptographic boundaries, such as moving encryption from a legacy app to a better-managed service.
- Transferring owner/tenant/scope requiring a new key and updated authorization.
- Migrating away from an unauthenticated encryption scheme to authenticated encryption with risk-mitigating verification procedures.

**Never label every metadata rewrite as re-encryption.** If data ciphertext stays intact and only the wrapped key changes, that is typically **rewrap**, not re-encrypt.

## 3. Distinguishing Rotate, Rewrap, Re-encrypt, and Rekey

Four terms are frequently conflated:

| Activity | Does DEK change? | Does data ciphertext change? | Does wrapped DEK / key reference change? |
| --- | --- | --- | --- |
| **Choose new KEK for new writes** | New DEK for new objects | Only new objects | New objects wrap under new KEK |
| **Rotate KEK** | Not necessarily | Not necessarily | Old EDKs may need rewrapping |
| **Rewrap DEK** | **No** | **No** | **Yes** — moves to new wrapping layer |
| **Re-encrypt with new DEK** | **Yes** | **Yes** | **Yes** if using envelope encryption |
| **Change data algorithm/mode** | Usually needs new key/profile per policy | **Yes** | Metadata/EDK may change |
| **Switch KMS alias** | Not automatically | Not automatically | May merely repoint future usage |
| **Revoke KMS grant** | No | No | Not directly |
| **Disable/destroy key** | Generates no new keys | No | May render data undecryptable |
| **Cryptographic erasure** | Aims to eliminate key recoverability | Ciphertext may remain | Requires checking all key copies/wrappers |

### 3.1. KEK and DEK Operate at Two Layers

- **Data Encryption Key (DEK):** directly protects application data.
- **Key Encryption Key (KEK):** wraps the DEK, usually managed inside KMS/HSM.
- **Encrypted Data Key (EDK):** the wrapped DEK often stored alongside data ciphertext.

For instance, a file is encrypted with `DEK-X`, and `DEK-X` is wrapped under `KEK-A`. Rewrapping `DEK-X` from `KEK-A` to `KEK-B` **does not alter the file's ciphertext**.

Conversely, generating `DEK-Y` and re-encrypting the file **replaces the data ciphertext**, and under envelope encryption, `DEK-Y` must be wrapped under the appropriate KEK.

### 3.2. KMS `ReEncrypt` Is Not Necessarily Data Re-encryption

Some KMS offerings provide an API called **ReEncrypt/Rewrap**. Depending on the provider, that API takes the **ciphertext of a data key** and converts it from a source KEK to a destination KEK **without returning the plaintext DEK to the app**.

Never assume from the API name that **multi-gigabyte object ciphertexts were decrypted and re-encrypted under a new DEK**. Read the provider contract and distinguish:

```text
KMS ReEncrypt(wrapped DEK under KEK-A -> KEK-B)
    ≠
Application/Data Re-encrypt(ciphertext under DEK-X -> DEK-Y)
```

### 3.3. "Rekey" Is Ambiguous

In documentation and products, `rekey` sometimes means changing a master KEK, sometimes replacing session keys or data DEKs, and sometimes generating a new key material version. In runbooks, always specify the **exact object**: `rotate KEK`, `rewrap EDK`, `replace DEK and re-encrypt data`, or `rotate TLS traffic keys`.

## 4. Cryptoperiods and Triggers for Re-encryption

A **cryptoperiod** is the period during which key usage is permitted under policy for defined purposes. There is no single **universal day count** across all keys and workloads.

Distinguish:

- **Originator-usage period:** time during which a key may create new ciphertexts/signatures/MACs per its purpose.
- **Recipient/historical usage:** time during which the key is needed to decrypt/verify historical data per policy.
- **Retention:** how long the organization must retain data, backups, or evidence.
- **Destruction eligibility:** when a key may be destroyed once dependencies close and approvals pass.

### 4.1. Key Triggers

| Trigger | Why re-encrypt? | Suggested priority |
| --- | --- | --- |
| **Plaintext DEK may be exposed** | Attackers can decrypt old/current ciphertexts using that DEK | Emergency investigation; assess DEK replacement and migration |
| **AES-GCM nonce reuse under same DEK** | Confidentiality/integrity guarantees broken | Stop new usage, replace DEK, assess impact |
| **Key exceeds cryptoperiod/usage limit** | New-use policy no longer valid | Cut over writes to new key; migrate historical data if policy requires |
| **Algorithm/mode deprecated** | Current profile fails security standards | Select new algorithm/format and migrate |
| **Data classification elevated** | Key scope/assurance insufficient | Re-encrypt within new boundary |
| **Tenant/key owner transfer** | Data isolation or custody transfer needed | Evaluate re-encryption alongside authz/retention |
| **HSM/KMS/domain migration** | Material or trust boundary changes | Rewrap may suffice, or re-encrypt per threat model |
| **Key material lost** | Old ciphertexts undecryptable | Cannot re-encrypt without authorized recovery |
| **Customer revokes BYOK/CMEK** | Trust/rights obligations change | Never bypass; follow contract/policy |
| **Format/AAD scheme changes** | Updated metadata/protocol | Migrate with integrity and semantic checks |
| **Shared DEK scope too broad** | One DEK protects too many objects | Split into narrower-scoped DEKs |

### 4.2. Cryptoperiod Expiration Does Not Always Require Immediate Full Re-encryption

A key may pass its **new-encryption expiration** while historical data still requires decryption throughout retention. Based on policy and risk, the system can:

1. **Stop using the old key for new encryption.**
2. Keep the old key **decrypt-only** until dependencies finish.
3. Re-encrypt old data gradually or before a deadline.
4. Destroy the old key after reconciliation and approvals.

Never destroy an old DEK/KEK immediately upon switching an alias if backups or older ciphertexts still depend on it.

### 4.3. Key Exposure Is Not Cured by "Rewrap"

If an attacker already obtained **plaintext DEK-v1**, rewrapping that same DEK under a new KEK **does not stop the attacker from decrypting v1-encrypted ciphertexts** they hold. Evaluate generating a **new DEK-v2**, re-encrypting data still under control, and assessing historical disclosure.

Re-encryption **does not erase old plaintexts or ciphertexts already copied by an attacker**.

## 5. Threat Model for a Re-encryption Project

Re-encryption projects are **high-sensitivity** operations because plaintext may materialize in processing memory, read permissions may temporarily span both old and new keys, and millions of data objects are touched.

### 5.1. Adversaries and Failure Modes

- **Database/object-store reader:** holds ciphertexts, wrapped DEKs, and metadata without matching KMS access.
- **DB admin/writer:** can alter/delete/replay rows or desynchronize metadata during migration.
- **Compromised migration worker:** can inspect plaintext or unwrap far more DEKs than normal app instances.
- **KMS credential compromise:** attacker gains `Decrypt/Unwrap` on old keys or privileges to mint new keys.
- **Insider/key custodian misuse:** unauthorized modifications to key lifecycle or policy.
- **Network/queue operator:** observes event payloads or error logs leaking raw DEKs.
- **Concurrency race:** migration overwrites records just updated by a user.
- **DR rollback:** old metadata snapshots reappear after rotation.
- **Format downgrade:** app accepts unauthenticated legacy ciphertext to "rescue" data.
- **Data integrity attack:** old valid AEAD blobs get replayed.

### 5.2. Security Posture During Transition Can Be Weaker Than Steady State

A migration worker may simultaneously need:

- Decrypt access to the **old key**.
- Encrypt/wrap access to the **new key**.
- Read access across all encrypted objects in scope.
- Write access to update ciphertexts, EDKs, and metadata.
- Write access for audit/progress/checkpoints.

This is a **powerful privilege bundle** and an attractive target. Constrain it by tenant, batch, and purpose; use time-bound credentials, approvals, workload isolation, rate limits, strong auditing, and break-glass policies.

### 5.3. Never Let a Migration Service Decrypt Arbitrary Tenants

A `--migrate-all` flag running under a service role with company-wide KMS `Decrypt` creates a massive blast radius. Scope jobs strictly by:

```text
tenant
data classification
source key identity/version
target key identity/version
object range
migration plan ID
approved schedule/window
checkpoint/progress
```

**Never trust `sourceKeyRef` or `targetKeyRef` values inside a mutable DB row** without validating against a trusted registry and IAM policy.

## 6. What Defines a Successful Outcome?

A successful re-encryption project is more than reporting "100% rows updated." It requires:

1. **Data correctness:** post-migration plaintext matches authorized pre-migration business data unless an explicit transformation was specified.
2. **Cryptographic correctness:** new ciphertexts are produced with approved AEAD, fresh DEKs/material, unique nonces, and valid AAD/tags.
3. **Authorization:** only authorized jobs/principals decrypt/migrate; readers cannot bypass tenant/object permissions.
4. **Version consistency:** each ciphertext travels with the matching key ID/version, nonce/tag, algorithm/format/AAD schema, and wrapped DEK.
5. **Concurrency safety:** migration never loses concurrent updates or resurrects older revisions illegally.
6. **Recoverability:** rollback/retry plans, backup/old-key availability, and tested restores exist.
7. **Key retirement readiness:** old keys no longer perform new encrypts; remaining dependencies are inventoried.
8. **Observability:** metrics, audits, exceptions, retry counts, and owner sign-off evidence are complete.
9. **Data minimization:** no redundant plaintext copies exist in databases, logs, or temporary files.
10. **Incident containment:** if triggered by compromise, historical exposure/scope is evaluated rather than declaring safety from completion counts alone.

### 6.1. Coverage Needs an Independent Denominator

Reporting:

```text
migratedRows / rowsCurrentlyVisibleInCurrentTable = 100%
```

can **miss** archived objects, backups, replicas, older schemas, search indexes, orphan blobs, exported data, or unindexed ciphertexts.

Build an **inventory across data assets and key dependencies** from trustworthy sources, explicitly documenting coverage boundaries and unresolved exceptions.

### 6.2. Targets Must Be Specifiable and Testable

Example:

```text
Target:
- New invoice payloads: AES-256-GCM with per-object DEK.
- New DEKs: generated via approved KMS/CSPRNG.
- New DEKs wrapped under tenant-approved KEK v2.
- New envelope version: 2, with trusted AAD binding.
- Old key v1: historical Decrypt-only until all dependencies closed.
- New writes cannot use v1 after cutover fence.
- Archives/DR: tested restore for v1 and v2 until retention expiry.
```

Writing "upgrade everything to AES-256" is insufficient without specifying **key scope, nonces, AAD, permissions, rotation, and historical data**.

## 7. End-to-End Flow: From Inventory to Retirement

```mermaid
flowchart TD
    A["Trigger: cryptoperiod, compromise or algorithm migration"] --> B["Create plan + key/data inventory"]
    B --> C["Risk review, owner approval, new key/profile"]
    C --> D["Canary and restore/negative tests"]
    D --> E["Cutover new writes to approved key"]
    E --> F["Migrate historical ciphertext in batches"]
    F --> G["CAS commit + verify readback"]
    G --> H{"Coverage and exceptions meet criteria?"}
    H -->|"Not yet"| F
    H -->|"Met"| I["Reconcile replicas, archives, backups and data dependencies"]
    I --> J["Keep old keys decrypt-only per retention"]
    J --> K["Retire/destroy when eligible with approval"]
```

### 7.1. Phase 0 — Plan Approval

The plan document must capture:

- Owner and approver.
- Reason/trigger, key risk, cryptoperiod deadline.
- Source/target key resources and algorithms.
- Data assets, tenants, and retention rules.
- Privileges and lifetime of migration workers.
- Failure, retry, stop-the-world, and incident thresholds.
- Cutover semantics, change windows, canaries, and checkpoints.
- SLO, throughput, KMS quota, and DB load budgets.
- Coordinating teams: app, DB, KMS/HSM, SOC, data owners, compliance.

### 7.2. Phase 1 — Create and Validate the Target Key

- Generate DEK/KEK per policy/entropy rules.
- Verify key usage, strength, and algorithm profile.
- Confirm key material version/reference and key custody.
- Provision **least-privilege IAM grants** for writers/migrators/readers.
- Verify permissions separating historical decrypt from new encrypt.
- Exercise encrypted envelope round-trips using synthetic data.
- Block logging of plaintext DEKs and KMS responses.
- Define target rotation, backup, and DR plans upfront.

### 7.3. Phase 2 — Cut Over New Writes

Once the target key/profile is ready:

- Switch **new writes** to the target key per cutover policy.
- Persist exact key ref/version alongside every ciphertext.
- Block stale writers from continuing to use the old key improperly.
- Guarantee non-reused nonce allocation on the target key.
- Monitor alerts, error rates, and latency.
- Keep older ciphertexts readable during migration.

### 7.4. Phase 3 — Migrate Historical Data

- Read an **immutable source snapshot/row revision**.
- Authorize source and target keys against the trusted plan.
- Decrypt + verify the old ciphertext; **fail closed** on invalid tags.
- Encrypt plaintext using the new DEK/nonce/profile.
- Persist new ciphertext + wrapped DEK + metadata in **one logical transaction/version**.
- Use CAS so concurrent writes are never overwritten.
- Audit progress, retry idempotently, and classify errors.
- Do not delete old ciphertexts/keys until verified and eligible.

### 7.5. Phase 4 — Reconcile and Close

- Review coverage, unknown dependencies, and exceptions.
- Test reads and restores across multiple versions.
- Reconcile backups, archives, replicas, WALs, and CDC streams.
- Revoke temporary migrator access and excess privileges.
- Keep old keys decrypt-only while dependencies persist.
- Destroy old keys once retention, legal holds, custody, and DR checks clear.

## 8. Migration State Machine and Statuses

An explicit state machine enables long-running migrations to resume, audit progress, and block premature destructive actions.

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> APPROVED: owner/security sign-off
    APPROVED --> CANARY: target key ready
    CANARY --> CUTOVER: validated
    CANARY --> PAUSED: failure
    CUTOVER --> MIGRATING: new writes on target
    MIGRATING --> PAUSED: throttle/error/incident
    PAUSED --> MIGRATING: issue resolved and approved
    MIGRATING --> RECONCILING: active objects migrated
    RECONCILING --> HISTORICAL_READ: backup/retention dependencies remain
    RECONCILING --> RETIREMENT_READY: all prerequisites met
    HISTORICAL_READ --> RETIREMENT_READY: dependencies closed
    RETIREMENT_READY --> COMPLETE: owner sign-off
    COMPLETE --> [*]
```

### 8.1. Never Overload a Single `rotated=true` Flag

A single boolean might be misread as:

- New writes use the new key.
- KEK alias moved.
- All DEKs were rewrapped.
- All ciphertexts were re-encrypted.
- All backups migrated.
- Old key is safe to destroy.

Those are **six distinct facts**. Record migration phase, migrated scope, source/target, coverage, and evidence explicitly.

### 8.2. Per-Object States

| Object state | Meaning | Reader/writer behavior |
| --- | --- | --- |
| `SOURCE` | Old ciphertext/key | Reader uses historical key if still permitted |
| `CLAIMED` | Worker leased item with lease/fencing | Concurrent writes require CAS |
| `PREPARED` | Target envelope built but unpublished | Readers must never observe partial data |
| `MIGRATED` | New envelope committed | Readers select target key |
| `VERIFIED` | Readback/integrity check passed | Eligible to mark complete within scope |
| `RETRYABLE_ERROR` | Transient KMS/DB failure | Retry with backoff and idempotency |
| `QUARANTINED` | Corruption/policy mismatch/unknown key | Halt and investigate; never fall back |
| `EXEMPTED` | Approved exception; dependency persists | Must not count as fully migrated |

You do not have to store every status in the main row; an immutable migration journal/checkpoint table may fit better. What matters is **never promoting a partial target envelope to active status**.

## 9. Three Common Migration Strategies

### 9.1. Offline / Maintenance Window

- Halt writers.
- Take a consistent snapshot/backup and verify key availability.
- Migrate the entire dataset.
- Verify, cut over, and resume writers.
- Retain the old key per policy/backup dependencies.

**Pros:** eliminates write races and simplifies consistency. **Cons:** requires downtime; hard for huge datasets or 24/7 SLAs.

### 9.2. Online Migration with Dual-Read, Single-Write

A manageable online pattern:

- **New writes:** produce only the target ciphertext format/key.
- **Reads:** accept both old and new formats per allowlist.
- **Background migrator:** converts old objects to target.
- **Updates:** always emit target ciphertext, never rewriting old formats.
- **Old key:** decrypt-only for historical data.
- **Retirement:** occurs after dependencies close.

```mermaid
flowchart LR
    N["New writes"] --> E["Encrypt with target DEK / target format"]
    E --> S[("Versioned storage")]
    R["Read request"] --> D{"Envelope version?"}
    D -->|"Old approved"| O["Historical decrypt"]
    D -->|"New"| T["Target decrypt"]
    O --> R2["Return authorized plaintext"]
    T --> R2
    M["Background migrator"] --> O
    M --> E
    E --> S
```

**Dual-writing two ciphertexts is unnecessary** when single target writes plus dual reads meet requirements; dual-writing adds complexity and divergence risk.

### 9.3. Read Repair / Lazy Re-encryption

When a reader opens an old ciphertext, the app can **re-encrypt immediately or enqueue a migration job**.

Benefits: migrates hot data early and reduces backfill spikes. Risks:

- Increases read latency.
- Readers either need write/migrate privileges or must enqueue to a privileged worker.
- Two concurrent readers may attempt migration together.
- A user update can occur between read and re-encrypt.
- Cold objects remain untouched and **never reach 100% coverage automatically**.
- Unauthenticated reads must never touch keys or produce new ciphertexts.

**Read repair still requires CAS/version checks and idempotency.**

### 9.4. Choosing a Strategy Based on Data Characteristics

| Criterion | Offline | Online background | Read repair |
| --- | --- | --- | --- |
| Downtime | Potentially required | Usually minimized | Not required |
| Write races | Lower when frozen | Must be handled | Must be handled |
| Very large datasets | Window may grow long | Fits batching well | Depends on access patterns |
| Read SLO | Unaffected during maintenance | Depends on contention | Can raise latency |
| Guarantees cold data migration | Yes | Yes with complete inventory | **No** if relying on reads alone |
| Complexity | Lower | Medium/high | Medium/high |
| KMS load control | Via maintenance schedule | Via rate limits/batches | Coupled directly to read traffic |
| Rollback/DR | Snapshot + switch | Versioned formats + checkpoints | Checkpoints and mixed versions |

## 10. Concurrent Reads and Writes: Lost Updates and Stale Migrations

### 10.1. Lost Update Scenario

```mermaid
sequenceDiagram
    autonumber
    participant U as User write
    participant M as Migration worker
    participant DB as Database
    M->>DB: Read old object at revision=7
    DB-->>M: ciphertext v1, revision=7
    U->>DB: Update object data -> revision=8 under target key
    DB-->>U: Commit revision=8
    M->>M: Re-encrypt stale revision=7
    M->>DB: Blind UPDATE ciphertext v2
    Note over M,DB: Without CAS, newer revision=8 data is overwritten
```

A worker must never assume a row remained unchanged simply because it read that row earlier.

### 10.2. Compare-and-Swap

One approach uses `record_revision`:

```text
read row at revision R
decrypt and encrypt in worker
UPDATE ... WHERE id=? AND record_revision=R
if updated=1:
    target envelope published
else:
    discard staged result and reload current row
```

The CAS predicate must verify **tenant/object identity** and critical fields such as the expected existing envelope/key version. Never transplant ciphertext from one row onto another upon a key mismatch.

### 10.3. CAS Failure Is Never a Reason to Reuse a Nonce

If migration encrypted with `DEK-new + nonce=N` and the CAS commit fails, **that key+nonce pair was already spent on one cryptographic invocation**. Never return `N` to a pool to encrypt different plaintext or AAD.

Building another candidate encryption requires a **fresh nonce** under that DEK, or a **new DEK**, matching the cipher mode, scope, and usage policy.

### 10.4. Stale Writers at Cutover

A writer caching DEK-v1 can continue emitting v1 ciphertexts after an alias switches to v2. If policy enforces a **strict cutoff**, apply:

- Authoritative new-write admission gates.
- Key version pinning and per-operation policy checks.
- Cache invalidation/expiry.
- Stale worker fencing or KMS/HSM-enforced key constraints.
- Monitoring for late writes, retries, and rollbacks.
- Never merely set `alias=current -> v2` and declare v1 unused.

### 10.5. Migration Revisions Differ from Business Revisions

An **encryption revision** versions the envelope; a **business revision** versions domain content. You can separate them:

```text
businessRevision=20   # invoice contents
encryptionRevision=5  # current protection layer
```

However, migration must never overwrite updates when `businessRevision` advances. If CAS checks only `encryptionRevision` while business edits mutate payload fields without incrementing it, lost updates still occur. Pick an invariant **covering every plaintext-affecting change** or include both revisions in CAS.

## 11. AES-GCM During Re-encryption: New Key, Nonce, AAD, and Tag

### 11.1. Decrypt-Then-Encrypt Flow

Rules:

1. Load the source envelope and validate format/key reference against policy.
2. Load the right **historical DEK** or unwrap the old wrapped DEK.
3. Decrypt using the exact **old nonce, old AAD, and authentication tag**.
4. Release plaintext **only after authentication passes**.
5. Obtain/generate the **new DEK** within approved cryptoperiod/scope.
6. Allocate a valid **new nonce/IV** per target AEAD/key-use policy.
7. Build **new AAD** from trusted metadata, identity, and format version.
8. Encrypt and generate the new ciphertext/tag.
9. Persist **new key ID/EDK + nonce/tag + AAD schema + format** within one transaction/version.

### 11.2. Invalid Old Tags Must Halt Processing

If an AES-GCM source tag fails, the cause may be:

- Corrupted or tampered data.
- Wrong old DEK/KEK version.
- Wrong old AAD or object ID.
- Wrong nonce, tag, or serialization.
- A prior migration or backup bug.

**Never ignore tag failures** to push records onto the new key. Without successful source authentication, you have no trustworthy plaintext to re-encrypt. Quarantine the object, investigate, and use approved recovery paths if available.

### 11.3. Nonce Reuse Remains Dangerous During Migration

- Re-encrypting with an **independent new DEK** starts a fresh nonce domain.
- If multiple objects share a **single new DEK**, every encryption under that DEK requires a unique nonce.
- **One-time per-object DEKs** simplify nonce allocation, though profile rules still apply.
- Retrying encryption under the same DEK with an **old nonce** for different inputs/AAD is hazardous.
- Parallel workers and multiple regions must coordinate/partition nonce domains whenever sharing a key.

### 11.4. New AAD Can Break Decryption of Old Ciphertexts If Applied Blindly

Suppose v1 data AAD is:

```text
AAD-v1 = canonical(tenant, documentId)
```

Target v2 AAD is:

```text
AAD-v2 = canonical(tenant, documentId, businessRevision, formatVersion)
```

When decrypting source data, pass **AAD-v1**. When encrypting target data, build **AAD-v2** from trusted data and declared versions. Never try opening v1 ciphertexts with AAD-v2, and never overwrite the AAD schema header in the DB while skipping re-encryption.

### 11.5. AEAD Does Not Prevent Rollback

If an attacker restores an entire old ciphertext+nonce+tag+metadata tuple, a previously valid old envelope still decrypts. Successful re-encryption does not prevent rollback if storage lets attackers restore **valid prior versions**.

When freshness matters, use **monotonic revisions/trusted state**, append-only logs, or integrity controls outside attacker write reach. A mutable `updatedAt` timestamp can also be rolled back alongside the blob.

### 11.6. Sensitive Data in Memory

During migration, plaintext passes through:

- Key unwrap path.
- AEAD decrypt buffer.
- Transform code (if any).
- AEAD encrypt buffer.
- Misconfigured error-handling or logging paths.

Minimize lifetime and footprint of plaintext in memory, avoid unnecessary `String` copies, avoid plaintext staging tables, never log KMS responses, and never send raw keys/payloads over general queues. Best-effort clear buffers afterward, recognizing **JVM/provider copies cannot be guaranteed strictly zeroized**.

## 12. Versioned Encrypted Record Model

A record should retain enough metadata to decrypt independently of mutable aliases or migration state:

```json
{
  "tenantId": "tenant-42",
  "objectId": "invoice-2026-0018",
  "businessRevision": 15,
  "encryptionRevision": 4,
  "cryptoFormat": 2,
  "dataAlgorithm": "AES-256-GCM",
  "nonce": "<base64-target-nonce>",
  "ciphertextAndTag": "<base64-target-ciphertext>",
  "wrappedDek": "<base64-target-edk>",
  "wrappingKekRef": "kms://prod/keys/billing-kek-v2",
  "aadSchema": "invoice-aad-v2",
  "migrationPlanId": "plan-2026-rotation-04",
  "updatedAt": "2026-11-28T08:30:00Z"
}
```

This is an **illustrative schema**, not a specific KMS API contract. `<base64-...>` values are placeholders. Never store plaintext DEKs inside the record.

### 12.1. Versions That Must Stay Separate

| Version | Meaning | Changes automatically on re-encrypt? |
| --- | --- | --- |
| **Business revision** | Domain payload version | Usually **no**, when only crypto changes |
| **Encryption revision** | Stored envelope/protection version | **Yes** |
| **Crypto format version** | Schema, encoding, algorithm/AAD profile | Yes if switching profiles |
| **Actual DEK material identity** | Key encrypting data directly | **Yes** when rotating DEK |
| **KEK material identity/version** | Key wrapping the DEK | Potentially per policy/provider |
| **KMS alias** | Pointer to current active key | Never rely on it as sole historical identity |
| **Migration plan revision** | Approved migration configuration version | Per change management |

### 12.2. Storing the Wrapped DEK Alongside Ciphertext

In envelope encryption, storage commonly co-locates:

```text
data ciphertext
AES-GCM nonce + tag
wrapped DEK
wrapping KEK reference
algorithm / AAD schema / format
object/tenant identity
```

This is sound provided the **KEK stays protected in KMS/HSM** and only authorized services may unwrap it. Placing a **plaintext DEK** next to ciphertext lets any DB dump decrypt the data.

### 12.3. Never Trust a DB Row's Key Reference for Authorization

When a worker reads `wrappingKekRef`, validate it against a trusted key registry/owner policy and the active plan scope. Never let a row or client input cause a worker to invoke KMS Decrypt against arbitrary keys.

### 12.4. Validate Headers Prior to Decryption

Key checks:

- Tenant/object ID matches authenticated context.
- Crypto format and algorithm belong to the allowlist.
- Key reference sits inside approved source keys.
- Nonce/tag/wrapped key sizes are valid.
- AAD schema matches trusted sources.
- Business and encryption revisions are valid.
- Target migration plan matches owner/environment/region.

**Never fall back automatically** to AES-ECB, unauthenticated CBC, or arbitrary keys "just to recover plaintext."

## 13. PostgreSQL: Schema Preserving Ciphertext and Metadata Integrity During Migration

Conceptual schema for encrypted records:

```sql
CREATE TABLE encrypted_invoice (
    tenant_id            TEXT NOT NULL,
    invoice_id           UUID NOT NULL,
    business_revision    BIGINT NOT NULL,
    encryption_revision  BIGINT NOT NULL,
    crypto_format        SMALLINT NOT NULL,
    data_algorithm       TEXT NOT NULL,
    nonce                BYTEA NOT NULL,
    ciphertext_and_tag   BYTEA NOT NULL,
    wrapped_dek          BYTEA NOT NULL,
    wrapping_kek_ref     TEXT NOT NULL,
    aad_schema           TEXT NOT NULL,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, invoice_id),
    CHECK (business_revision >= 0),
    CHECK (encryption_revision > 0),
    CHECK (crypto_format IN (1, 2)),
    CHECK (data_algorithm IN ('AES-256-GCM')),
    CHECK (octet_length(nonce) = 12),
    CHECK (octet_length(ciphertext_and_tag) >= 16),
    CHECK (octet_length(wrapped_dek) > 0)
);
```

This illustrates PostgreSQL with a 128-bit AES-GCM tag appended to `ciphertext_and_tag`. **Constraints do not prove nonce uniqueness, key entropy, AEAD tag validity, or IAM authorization.**

### 13.1. Atomic Compare-and-Swap

Suppose a worker read and verified:

```text
tenantId = T
invoiceId = I
businessRevision = 27
encryptionRevision = 6
cryptoFormat = 1
wrappingKekRef = KEK-v1
```

After generating the target envelope, the worker executes:

```sql
-- :parameters are SQL client bindings, not runnable directly in psql.
UPDATE encrypted_invoice
SET crypto_format = 2,
    data_algorithm = 'AES-256-GCM',
    nonce = :new_nonce,
    ciphertext_and_tag = :new_ciphertext_and_tag,
    wrapped_dek = :new_wrapped_dek,
    wrapping_kek_ref = :new_kek_ref,
    aad_schema = 'invoice-aad-v2',
    encryption_revision = encryption_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND invoice_id = :invoice_id
  AND business_revision = :expected_business_revision
  AND encryption_revision = :expected_encryption_revision
  AND crypto_format = 1
  AND wrapping_kek_ref = :expected_old_kek_ref
RETURNING business_revision, encryption_revision;
```

**Returning 0 rows** means the row changed state or disappeared. The worker must **re-read** and classify: already migrated, concurrent business edit, deleted, ownership/policy change, or other conflict. Never overwrite blindly.

### 13.2. Never Hold Transactions Open Across KMS Calls

Anti-pattern:

```text
BEGIN
SELECT ... FOR UPDATE (holds row lock)
KMS Decrypt / network retries (potentially slow)
AES Decrypt
KMS GenerateDataKey
AES Encrypt
UPDATE ...
COMMIT
```

This holds DB locks across remote cryptographic calls, causing contention and deadlocks/thrashing under load.

Prefer:

```text
READ row snapshot + revision
VALIDATE & AUTHORIZE
DECRYPT/ENCRYPT outside short DB transaction
BEGIN
  CAS UPDATE with expected revisions
COMMIT
on conflict: discard staged result and reload
```

Race conditions are handled by **CAS and published revisions**. If another isolation level is needed, analyze transaction semantics, consistency, and KMS latency together.

### 13.3. Critical Invariant

When an update succeeds, these fields:

```text
target nonce
target ciphertext+tag
target wrapped DEK
target KEK ref
target format + AAD schema
encryption revision
```

must all belong to **one target envelope creation**. Never split `wrapped_dek` and `ciphertext_and_tag` updates across two separate commits observable independently by readers.

### 13.4. Store Migration Progress Separately

```sql
CREATE TABLE encryption_migration_task (
    plan_id              TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    invoice_id           UUID NOT NULL,
    source_business_rev  BIGINT NOT NULL,
    source_encryption_rev BIGINT NOT NULL,
    task_state           TEXT NOT NULL DEFAULT 'PENDING',
    attempt_count        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at      TIMESTAMPTZ,
    lease_owner          TEXT,
    lease_expires_at     TIMESTAMPTZ,
    last_error_code      TEXT,
    completed_at         TIMESTAMPTZ,
    PRIMARY KEY (plan_id, tenant_id, invoice_id),
    CHECK (task_state IN (
        'PENDING', 'RUNNING', 'RETRYABLE_ERROR',
        'COMPLETED', 'QUARANTINED', 'EXEMPTED'
    )),
    CHECK (attempt_count >= 0)
);
```

Task state tracks orchestration/auditing and **does not replace atomicity on the encrypted invoice row**. If a task reads `COMPLETED` while the encrypted row never committed, reconciliation must catch that bug.

### 13.5. Claiming Work Does Not Mean Absolute Exclusivity

Queues, leases, or `FOR UPDATE SKIP LOCKED` in short transactions work well for claiming tasks, yet a stalled worker may wake up past lease expiry. **CAS at publish time remains the final safeguard**; add monotonic fencing tokens validated at storage if strict ownership is needed.

### 13.6. Chunked/Large-Object Migration

For huge files in object storage, everything cannot fit inside one DB transaction. Pattern:

1. Read an **immutable old object version**.
2. Stream verified decryption under a suitable protocol.
3. Encrypt the new object into an **unpublished temporary version**.
4. Verify object integrity and manifest.
5. Atomically swap the **active pointer/manifest** via CAS.
6. Clean up staging/old objects only once retention and rollback conditions allow.

Never emit unauthenticated plaintext chunks to consumers. If using **per-chunk AEAD**, authenticate chunk ordering, sequence numbers, and nonces to prevent reordering, truncation, and mix-ups.

## 14. Java 17: Example Re-encrypting an AES-256-GCM Object

The sample below depicts **re-encryption from format v1 to v2 with a fresh per-object DEK**. KMS and repository interfaces are **abstract contracts** to be backed by real providers, databases, and policies.

No single Java class enforces KMS IAM, tenant authorization, key generation entropy, DB atomicity, and anti-rollback on its own. This illustrates **data flow and control placement**.

### 14.1. Data Contracts and Interfaces

```java
import java.util.UUID;

public interface MigrationKms {
    // Open the old DEK with the right KEK/context; caller must already be authorized.
    byte[] unwrapOldDek(
        String authorizedKekRef,
        byte[] wrappedDek,
        String tenantId,
        UUID objectId) throws Exception;

    // Generate a new DEK via CSPRNG/KMS; returns plaintext + EDK.
    // Reference is a stable approved KEK identity, not just a dynamic alias.
    DataKey generateNewDek(
        String authorizedKekRef,
        String tenantId,
        UUID objectId) throws Exception;

    record DataKey(
        byte[] plaintextDek,
        byte[] wrappedDek,
        String canonicalKekRef) {}
}

public interface MigrationRepository {
    StoredEnvelope load(String tenantId, UUID objectId) throws Exception;

    // Atomic compare-and-swap of the ENTIRE envelope.
    // Returns true when committing target version succeeds.
    boolean replaceIfUnchanged(
        StoredEnvelope source,
        StoredEnvelope target) throws Exception;

    record StoredEnvelope(
        String tenantId,
        UUID objectId,
        long businessRevision,
        long encryptionRevision,
        int cryptoFormat,
        String dataAlgorithm,
        byte[] nonce,
        byte[] ciphertextAndTag,
        byte[] wrappedDek,
        String wrappingKekRef,
        String aadSchema) {}
}

public interface MigrationAuthorization {
    // Assumes operator/workload identity is already authenticated.
    void requireMigrate(String tenantId, UUID objectId, String planId);

    // Verify existing KEK matches tenant/plan/source policy.
    void requireApprovedSourceKey(
        String tenantId, String planId, String kekRef);

    // Resolve target KEK from trusted plan, not row/client.
    String approvedTargetKek(String tenantId, String planId);
}
```

### 14.2. Re-encryption Service

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;
import java.util.UUID;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class ObjectReEncryptionService {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int DEK_BYTES = 32;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String AES_GCM = "AES-256-GCM";
    private static final String AAD_V1 = "invoice-aad-v1";
    private static final String AAD_V2 = "invoice-aad-v2";

    private final MigrationKms kms;
    private final MigrationRepository repo;
    private final MigrationAuthorization auth;

    public ObjectReEncryptionService(
            MigrationKms kms,
            MigrationRepository repo,
            MigrationAuthorization auth) {
        this.kms = Objects.requireNonNull(kms);
        this.repo = Objects.requireNonNull(repo);
        this.auth = Objects.requireNonNull(auth);
    }

    // Invoke with tenantId sourced from authenticated identity / job policy.
    public boolean migrate(
            String tenantId, UUID objectId, String planId)
            throws Exception {

        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(objectId);
        Objects.requireNonNull(planId);

        auth.requireMigrate(tenantId, objectId, planId);
        MigrationRepository.StoredEnvelope old = repo.load(
            tenantId, objectId);

        if (old == null) {
            throw new GeneralSecurityException("Object missing");
        }

        // Idempotency: target format already completed needs no re-encryption.
        if (old.cryptoFormat() == 2 && AAD_V2.equals(old.aadSchema())) {
            return true;
        }

        if (!tenantId.equals(old.tenantId())
                || !objectId.equals(old.objectId())
                || old.cryptoFormat() != 1
                || !AES_GCM.equals(old.dataAlgorithm())
                || !AAD_V1.equals(old.aadSchema())
                || old.nonce() == null
                || old.nonce().length != NONCE_BYTES
                || old.ciphertextAndTag() == null
                || old.ciphertextAndTag().length < TAG_BITS / 8
                || old.wrappedDek() == null
                || old.wrappedDek().length == 0) {
            throw new GeneralSecurityException(
                "Invalid source envelope");
        }

        auth.requireApprovedSourceKey(
            tenantId, planId, old.wrappingKekRef());

        // Target key ref sourced from approved plan.
        String targetKekRef = auth.approvedTargetKek(
            tenantId, planId);

        byte[] oldDek = kms.unwrapOldDek(
            old.wrappingKekRef(), old.wrappedDek(),
            tenantId, objectId);
        byte[] plain = null;
        byte[] newDek = null;

        try {
            if (oldDek == null || oldDek.length != DEK_BYTES) {
                throw new GeneralSecurityException(
                    "Source DEK is not 256-bit AES");
            }

            // Open old ciphertext and MUST verify tag.
            Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
            decrypt.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(oldDek, "AES"),
                new GCMParameterSpec(TAG_BITS, old.nonce()));
            decrypt.updateAAD(aad(1, tenantId, objectId,
                old.businessRevision()));

            plain = decrypt.doFinal(old.ciphertextAndTag());

            MigrationKms.DataKey generated =
                kms.generateNewDek(targetKekRef, tenantId, objectId);
            newDek = Objects.requireNonNull(generated.plaintextDek());

            if (newDek.length != DEK_BYTES
                    || generated.wrappedDek() == null
                    || generated.wrappedDek().length == 0
                    || !targetKekRef.equals(generated.canonicalKekRef())) {
                throw new GeneralSecurityException(
                    "Invalid target DEK/KEK binding");
            }

            // One independent new DEK per object, one encryption.
            byte[] newNonce = new byte[NONCE_BYTES];
            RNG.nextBytes(newNonce);

            Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
            encrypt.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(newDek, "AES"),
                new GCMParameterSpec(TAG_BITS, newNonce));
            encrypt.updateAAD(aad(2, tenantId, objectId,
                old.businessRevision()));

            byte[] newCiphertextAndTag = encrypt.doFinal(plain);

            MigrationRepository.StoredEnvelope target =
                new MigrationRepository.StoredEnvelope(
                    tenantId,
                    objectId,
                    old.businessRevision(),
                    old.encryptionRevision() + 1,
                    2,
                    AES_GCM,
                    newNonce,
                    newCiphertextAndTag,
                    generated.wrappedDek(),
                    generated.canonicalKekRef(),
                    AAD_V2);

            // Never hold DB locks while invoking KMS/crypto.
            // CAS must compare business+encryption revisions and old state.
            return repo.replaceIfUnchanged(old, target);

        } finally {
            if (oldDek != null) {
                Arrays.fill(oldDek, (byte) 0);
            }
            if (newDek != null) {
                Arrays.fill(newDek, (byte) 0);
            }
            if (plain != null) {
                Arrays.fill(plain, (byte) 0);
            }
        }
    }

    private static byte[] aad(
            int format, String tenantId, UUID id, long businessRev) {
        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);

        // Canonical byte encoding with version + length prefix.
        ByteBuffer buffer = ByteBuffer.allocate(
            4 + 4 + tenant.length + 16 + 8);
        buffer.putInt(format);
        buffer.putInt(tenant.length);
        buffer.put(tenant);
        buffer.putLong(id.getMostSignificantBits());
        buffer.putLong(id.getLeastSignificantBits());
        buffer.putLong(businessRev);
        return buffer.array();
    }
}
```

### 14.3. What the Example Demonstrates Properly

- **Source and target are distinct envelopes** with old/new AAD formats.
- **Old decryption** happens first, verifying the AEAD tag inside `doFinal`.
- **A new DEK** comes from the KMS adapter rather than reusing old plaintext DEKs.
- Wrapped DEK and canonical target KEK reference travel atomically with target ciphertext.
- **A fresh nonce** is generated under the new per-object DEK without reusing key+IV pairs.
- **Business revision stays intact** because only the protection layer changes.
- **Encryption revision increments** and repo requires CAS to prevent overwriting concurrent business edits.
- No DEKs, plaintext, or KMS responses are logged.
- Buffers are best-effort cleared inside `finally`.
- If CAS fails, target envelopes remain unpublished and migration reloads state.

### 14.4. Limitations and Unimplemented Parts

This is a **learning sample**, not a production library:

1. `MigrationKms`, `MigrationRepository`, and `MigrationAuthorization` are interfaces lacking real IAM/DB/KMS implementations.
2. `StoredEnvelope` contains mutable `byte[]` arrays; production needs defensive copies and protection against post-validation mutation.
3. `DataKey` in the KMS abstraction must genuinely supply **independent random DEKs**; code does not enforce provider contracts.
4. KMS adapters must check canonical source/target key material identities and wrapping contexts; DB key refs alone **never constitute authorization**.
5. `migrate` returns `true` upon seeing format 2 without **verifying target key provenance or plan semantics**. Production must assert target key/plan compliance and independent verification.
6. No max object/EDK size limits, streaming/chunking protocol, backpressure, or memory budgets.
7. No cryptoperiod checks, quotas, KMS outage handling, retry/throttling, or auditing.
8. No backup/DR, anti-rollback, checkpoints/leases/fencing, or quarantine workflow.
9. `Arrays.fill` does not clear every key/plaintext copy in JVM/provider caches or dumps; it is best-effort only on caller-owned arrays.
10. `repo.replaceIfUnchanged` must implement **atomic CAS** spanning business revisions and encryption metadata; an interface signature does not enforce this.
11. No security proof of nonce uniqueness if KMS/DRBG bugs ever reuse new DEKs; platform/provider must ensure entropy and independence.
12. Read paths must handle historical v1 and target v2 per migration policy, which cannot be inferred from this class alone.

### 14.5. Why Never Share `Cipher` Instances Across Worker Threads?

`Cipher` holds mutable per-invocation state. If multiple workers concurrently call `init`, `updateAAD`, and `doFinal` on **one shared mutable instance**, state interleaves and breaks encryption/decryption. Use a **dedicated instance per operation** initialized with exact key/nonce/AAD.

**Sharing key material under policy differs from sharing mutable cryptographic operation state.**

### 14.6. Never Solve Re-encryption by Updating `keyRef` in the DB

```sql
-- WRONG if old ciphertext is still encrypted under old DEK:
UPDATE encrypted_invoice
SET wrapping_kek_ref = 'new-kek'
WHERE wrapping_kek_ref = 'old-kek';
```

This only **corrupts metadata**, creates no target ciphertext, generates no new DEK, and performs no EDK rewrap. Data can become **undecryptable**.

## 15. Verifying Correctness Without Retaining Plaintext Long

### 15.1. Verify Encryption Round-Trip

Inside an authorized runtime, right after producing the target ciphertext you can:

1. Decrypt target using the new DEK and target AAD/nonce.
2. Compare bytes against source plaintext **in memory**.
3. If identical, publish via CAS/atomic pointer.
4. Best-effort zeroize buffers and clear temporary plaintext/copies per policy.
5. Emit outcome events **containing zero raw data or keys**.

In production, balance this verification against CPU/memory overhead appropriate for integrity assurance and business risk. **AEAD tag verification and storage consistency are mandatory** and must never be skipped for speed.

### 15.2. Plaintext Hashes Are Not Absolute Security Proof

A plain digest like SHA-256 can help **detect accidental corruption** during byte comparisons if computed and protected inside a trusted runtime. However:

- Plaintext digests can leak patterns or allow dictionary guessing when plaintext entropy is low.
- If an attacker can overwrite both digest and ciphertext, an unkeyed hash in the same DB **offers zero independent authentication**.
- Hashes prove neither key provenance nor authorization.
- Avoid persisting plaintext digests long-term in the DB just as "checkpoints" if doing so raises exposure risk.

If independent integrity proof is needed, consider **MACs, digital signatures, or append-only audits** using separate keys/purposes per the threat model.

### 15.3. Never Compare Old and New Ciphertexts

Under AEAD, different keys/nonces normally yield different ciphertexts even for identical plaintexts. `oldCiphertext != newCiphertext` **does not prove** migration worked; conversely, `oldCiphertext == newCiphertext` is an alarm demanding investigation when an independent DEK/nonce was expected.

### 15.4. Post-Commit Storage Readback Verification

To verify disk framing, serialization, and EDK correctness, read back the committed envelope from storage, unwrap its DEK, and verify the AEAD tag. This catches commit/framing bugs, provided you control:

- KMS call budgets and latency.
- Proper read authorization and environment boundaries.
- Zero plaintext logging.
- Distinguishing corrupted data from temporary provider key unavailability.
- Never losing objects by deleting source keys prematurely.

## 16. Resilience and Idempotency

### 16.1. Two Types of Retries

**Storage retry:** target ciphertext is built; retry only publishing/committing with idempotency keys and expected revisions.

**Crypto retry:** failed before commit and must decrypt/encrypt again. If reusing the same DEK, generate a fresh valid nonce; with a **fresh DEK per attempt**, each retry uses independent key material and a newly wrapped DEK per policy.

Never conflate an HTTP idempotency token with an AES-GCM nonce. Idempotency tokens deduplicate workflows; nonces guarantee cryptographic uniqueness.

### 16.2. KMS Succeeded, DB Failed

Suppose KMS `GenerateDataKey` succeeded, then DB commit failed:

- Plaintext DEK encrypted target ciphertext in RAM.
- Wrapped DEK was minted but remains uncommitted.
- Retries must check whether a **target envelope was already published**.
- Never swap only the wrapped DEK inside an existing persisted record.
- Never log the KMS response for debugging.
- Discard the unpublished target envelope and restart with a fresh DEK/nonce—treating it as a **fresh cryptographic invocation**.

### 16.3. Batch Job Restarts

Every task needs a composite identity:

```text
(planId, tenantId, objectId, sourceBusinessRevision, sourceEncryptionRevision)
```

On restart:

1. Check task status and the **actual current DB row**.
2. Re-verify source/target key policy still allows work.
3. If already migrated under the target plan, mark completed based on evidence.
4. If the row changed from concurrent writes, re-evaluate current state.
5. On retryable KMS/DB errors, apply backoff within an attempt budget.
6. On integrity or key provenance mismatches, transition to **quarantine** rather than retrying forever.
7. Never silently ignore orphaned objects or exceptions.

### 16.4. Crash-Safe Checkpoints

A checkpoint should only become `COMPLETED` after target data is published and verified per contract. Updating checkpoints before committing data means a crash leaves the system **reporting migrated while data still relies on the old key**.

Use transactions, outbox patterns, or reconciliation workflows to keep task journals synchronized with active envelopes. Never assume an implicit distributed transaction spanning KMS, DB, and object storage.

### 16.5. Never Count CAS Conflicts as Cryptographic Failures

CAS conflicts represent **expected concurrency contention** from application writes. Do not classify them as corruption or fire critical pages; track conflict rates and retry cleanly. However, repeated starvation conflicts require owner triage and bounds.

## 17. KMS/HSM and Permissions During Re-encryption

### 17.1. Key Operations

A migration may involve:

| Operation | Purpose | Permissions to review |
| --- | --- | --- |
| `Decrypt/Unwrap old DEK` | Recover old plaintext DEK | Historical source key grants |
| `GenerateDataKey` | Mint fresh DEK | Target KEK / approved RNG |
| `Wrap new DEK` | Protect target DEK | Target KEK `Wrap/Encrypt` |
| `ReEncrypt wrapped DEK` | Swap wrapping layer only via provider API | **Not equivalent** to data re-encryption |
| `Encrypt/Decrypt data` | AEAD data operations in app or HSM | Key usage, nonce/AAD, session rules |
| `Update key policy` | Adjust permissions/cryptoperiods | Key custodian approval and audit |
| `Disable/destroy old key` | End-of-lifecycle retirement | Dependency and retention gates |

### 17.2. Where Plaintext DEKs Flow Matters

A **non-exportable KEK inside an HSM** does not guarantee plaintext DEKs never enter application RAM during migration. `GenerateDataKey` APIs often return plaintext DEKs alongside EDKs. Verify **which key material exits KMS/HSM, into which process, and for how long**.

### 17.3. Constraining Migrator Privileges

Restrict:

- Source KEK identities to **Decrypt-only**.
- Target KEK identities to **Wrap/GenerateDataKey**.
- Explicit allowed tenants and data assets.
- Object ranges/batches belonging to the migration plan.
- Credential lifetimes, concurrency, and quotas.
- Logs excluding raw keys and plaintext.
- KMS network paths and role boundaries.
- **Revoke temporary privileges** upon completion.

Never leave permanent **full KMS administration** attached to a batch worker just to run re-encryption.

### 17.4. KMS Quotas and Outages

Large migrations produce heavy KMS call volume:

- Throttle within provider quotas.
- Size batches and use backoff with jitter.
- Never retry indefinitely or amplify calls on timeout.
- Apply bounded queues, cancellation, and circuit breakers.
- Classify permission denials, disabled keys, wrong contexts, and transient outages distinctly.
- Keep tested DR plans ready.
- **Never fall back to hardcoded KEKs or weak keys** if KMS goes offline.

### 17.5. HSM Sessions and Key Handles

When using PKCS#11/HSMs:

- Obey provider session and thread-safety guarantees.
- Never share mutable session operation states illegally.
- Pool sessions and cap in-flight operations.
- Separate key handles from raw key bytes.
- Never export old private keys/KEKs merely for migration convenience.
- Track key resource versions and audit provenance.

## 18. Multi-Tenancy and Scope Transfers

### 18.1. Per-Tenant Re-encryption

A SaaS may combine **per-tenant KEKs + per-object DEKs**. When rotating only tenant A:

- Resolve A from an authenticated trusted registry.
- Identify every object, backup, and archive belonging to A.
- Scope worker KMS grants solely to A.
- Never let a tampered `tenantId` DB column grant access elsewhere.
- Read/update only A's objects with strict CAS.
- Never blindly mix tenant A's AAD with tenant B.
- Verify tenant A's coverage independently of global platform counts.

### 18.2. Ownership Transfer from Tenant A to Tenant B

Transferring ownership may justify re-encryption to isolate key scope, alongside resolving **business semantics**:

- Who may read the object mid-transfer?
- Who retains rights to older copies and backups?
- Must legal holds or retention rules persist?
- Which tenant/owner does data AAD encode before vs. after?
- Do B's KMS keys/KEKs allow import or decryption?
- Are access logs and authorization history preserved?
- Tenant A previously saw plaintext; re-encryption cannot erase A's prior knowledge.

Never merely mutate `tenant_id=B` in the DB while keeping the old ciphertext, AAD, and DEK and claim safe transfer.

### 18.3. BYOK/CMEK and External Keys

When customers control KEKs:

- Never unilaterally override a customer-revoked key.
- Align migration steps with **contracts, owner approvals, and shared responsibility**.
- If a disabled customer key blocks unwrap, re-encryption may be **impossible** without authorized recovery.
- Cross-provider key migration must verify import/export rules.
- Customer notifications and availability SLAs may apply.

### 18.4. Multi-Region

When regions A and B store encrypted data:

- Identical aliases do not guarantee identical key material.
- Re-encrypting in region A does not rotate keys in region B.
- AAD and object identity must stay consistent across replicas.
- Migration traffic impacts regional KMS quotas and latencies differently.
- Active-active writes require CAS or trusted consistency mechanisms.
- DR restores must support **mixed ciphertext versions**.
- Never destroy an old KEK/DEK while another region or backup depends on it.

## 19. Backups, Snapshots, WALs, CDC, and DR

### 19.1. Re-encrypting Active Rows Does Not Remove Old Ciphertexts from Backups

Even once production rows run on DEK-v2, pre-migration backups still hold:

```text
ciphertext-v1
nonce-v1 / tag-v1
wrapped DEK-v1
old key references / AAD format
```

Destroying the old key prematurely leaves backups **undecryptable** upon restore unless a tested migration/recovery strategy handles them.

### 19.2. Two Distinct DR Questions

1. **Can we recover historical data?** Requires old ciphertexts, metadata, key versions, KMS permissions, and exact AAD/algorithms.
2. **Can we safely continue new encryptions after restore?** Requires proper key/nonce generation states, active key policy/identity, and avoiding counter/cache rollbacks.

A passing DB snapshot restore alone does not prove both.

### 19.3. Copies Frequently Forgotten

- Database snapshots and retained backups.
- Write-ahead logs / redo logs.
- Change Data Capture (CDC) streams.
- Read replicas and caches.
- Object versions, cold archives, and CDNs.
- ETL exports, search indexes, and analytics lakes.
- QA/test datasets cloned from production.
- Service logs, diagnostic artifacts, and core/heap dumps.
- Offline archives and partner transfers.

Re-encrypting one DB column does not mean **every copy of plaintext or ciphertext** migrated.

### 19.4. Backup Strategies

Depending on retention, risk, and platform capabilities:

- Keep **old keys decrypt-only** until older backups expire under policy.
- Re-encrypt backup payloads or backup envelopes via verified workflows.
- Take fresh snapshots and let older snapshots age out per retention.
- Maintain recovery key material in KMS/HSM per approved DR procedures.
- Block restoring historical data into environments lacking proper IAM/KEKs.
- Check legal holds and forensic preservation prior to deletion.

Never delete backups merely to hide key dependencies or sidestep retention rules.

### 19.5. Key Destruction Requires a Dependency Graph

Key inventory should link:

```text
DEK / KEK resource + material version
  -> encrypted objects / object versions
  -> wrapped DEKs
  -> backups / archives / DR replicas
  -> tenant / data owner / retention / legal hold
```

Observing `0 active rows` in the primary DB is **insufficient** to approve destroying the old key.

### 19.6. Restoring from a Pre-Migration Snapshot

When restoring a snapshot holding only v1 data:

- Confirm old DEKs/KEKs stay available per retention.
- Application read paths must still permit v1 **under authorization and control**.
- Never spin up an old v1 worker allowing **new encrypts** under a retired key.
- Reconcile migration checkpoints against restored data state.
- Separate v1 historical decryption from v2 new writes.
- Obtain owner/audit sign-off before reopening service traffic.

## 20. Multi-Version Read and Compatibility Strategy

### 20.1. Readers Should Not Rely Solely on "System Active Version"

While mixed versions coexist, readers must inspect **authenticated validated envelope metadata** on each object and choose the exact historical key/profile allowed by policy.

```mermaid
flowchart TD
    A["Authorized read object"] --> B["Load envelope + validate size/identity"]
    B --> C{"cryptoFormat?"}
    C -->|"v1 approved"| D["Select historical key + old AAD parser"]
    C -->|"v2 approved"| E["Select target key + new AAD parser"]
    C -->|"unknown"| F["Reject/quarantine"]
    D --> G["AEAD Decrypt/Verify"]
    E --> G
    G --> H["Return plaintext if authorized and tag valid"]
```

Do not write:

```java
// WRONG: resolves alias 'current' for every ciphertext despite mixed v1/v2 history.
String kekRef = kms.resolveAlias("current");
```

### 20.2. Version Parsers Accept Approved Legacy Formats Only

Supporting legacy formats **does not mean accepting weak ciphers forever**:

- Maintain an explicit allowlist of required legacy formats.
- Track telemetry and retention boundaries per active format.
- Never fall back from AES-GCM to unauthenticated AES-ECB/CBC.
- Reject unknown algorithms or attacker-injected key references.
- Schedule parser retirement once dependencies close.
- For unauthenticated legacy formats, design recovery with extra compensating controls and risk sign-off rather than trusting decrypted plaintext unconditionally.

### 20.3. Separate Privileges in Read Repair

A read API may **enqueue migration work** upon encountering old objects without holding KMS `GenerateDataKey` or direct DB overwrite permissions itself. Delegate execution to an isolated worker with its own audited, scoped role to preserve least privilege on the read path.

### 20.4. Deleting Legacy Decoders Too Early Breaks Restores

Even when active DBs hit 100% v2, v1 backups persist. Stripping the v1 decoder completely can leave DR teams unable to read archived backups even if the old key remains intact in KMS.

Depending on policy, isolate a **recovery-only decoder/service** rather than keeping legacy decryption exposed on everyday production endpoints.

## 21. Large-File and Streaming Re-encryption

Huge objects should not always be buffered entirely in RAM, yet AEAD streaming requires careful design.

### 21.1. Risk of Unauthenticated Plaintext

Some streaming decrypt APIs yield plaintext chunks **before the final full-message authentication tag is verified**.

Never:

- Deliver unverified chunks to end users.
- Trigger irreversible downstream side effects from them.
- Publish them as official objects.
- Base business decisions on chunks before the trailing tag validates.

Buffer inside controlled **trusted temporary storage** or use an audited authenticated-chunking scheme, publishing only after tag verification succeeds.

### 21.2. Per-Chunk AEAD

When encrypting each chunk individually under AEAD:

- Nonces must stay unique per actual DEK.
- Chunk sequence/ordering must be authenticated.
- Bind object ID, chunk index, and total length properly.
- Defend against truncation, duplication, reordering, and cross-object splicing.
- Changing chunk layouts may require a new key/nonce schedule and manifest version.
- Retrying a chunk encryption must never reuse a key+nonce for different data.

**Never simply loop `Cipher.doFinal` with the same GCM nonce across chunks.**

### 21.3. Object Versioning and Atomic Publication

Example:

```text
source: s3://bucket/invoice/123?versionId=old
staging target: s3://bucket/migration/plan-4/123?versionId=new
manifest:
  businessRevision=17
  encryptionRevision=2
  ciphertextHash/size (integrity metadata per policy)
  wrappedDEK + keyRef + AAD schema
active pointer CAS: oldVersion -> newVersion
```

Path names are illustrative rather than literal bucket mandates. **Verify and reconcile both manifest and new object** prior to publication; govern staging and old-version cleanup safely per retention.

### 21.4. Cost/Throughput

Re-encrypting large files typically incurs:

- Double read + write I/O.
- KMS Decrypt/GenerateDataKey calls.
- CPU or hardware crypto capacity.
- Cross-region network bandwidth.
- Sufficient staging capacity.
- Scheduling to protect production SLOs.
- Checkpointing, idempotency, and rate limiting.

Never cut costs by **skipping tag checks or hardcoding keys**, as doing so breaks foundational security guarantees.

## 22. Performance, Batching, and Capacity Planning

### 22.1. Throughput Estimation

A simple estimate:

\[
T_{\mathrm{migration}}
\approx
\frac{\text{Total bytes to process}}{\text{Effective throughput}}
\]

However, effective throughput is constrained by multiple bottlenecks:

```text
KMS unwrap/generate rate
database read/write and locks
object store IOPS + bandwidth
AEAD CPU capacity
network regions
migration worker memory/queue
audit/log pipeline capacity
production traffic and SLO budget
```

Never extrapolate solely from raw AES CPU throughput while ignoring KMS quotas and storage limits.

### 22.2. Batch Size

Oversized batches:

- Prolong plaintext and key residency in memory.
- Hold more locks and staging artifacts.
- Complicate partial retries and fault isolation.
- Enlarge blast radius if one worker compromises.
- Risk overwhelming KMS/DB and causing outages.

Undersized batches:

- Inflate orchestration overhead.
- Raise per-object latency and cost.
- Generate excessive checkpoint/retry chatter.
- Slow completion timelines excessively.

Tune batch size based on **data classification, KMS limits, SLOs, load tests, and blast radius**, rather than a single fixed number.

### 22.3. Concurrency and Fairness

Consider per-tenant caps:

- Max concurrent workers.
- KMS `Decrypt`/`GenerateDataKey` rates.
- DB transactions per second.
- Object store bandwidth.
- Maintenance window schedules.
- Prioritizing high-risk assets while not starving cold datasets.
- Backpressure throttling when production latency exceeds budgets.

If one tenant saturates shared KMS quotas, sibling tenants can face read outages. Resource isolation and fairness belong in the design.

### 22.4. Canaries

Before launching across millions of objects, run migration on a **representative sample**:

- Diverse object sizes.
- Multiple key versions and AAD formats.
- Unicode, binary, and empty payloads.
- Multiple tenants and regions.
- Concurrent reads and writes.
- Objects under backups or legal holds.
- KMS failures and disabled-key paths.
- Unknown/orphan key references.
- Tampered ciphertexts and bad tags.

Proceed only once evidence proves security, correctness, latency, and restore behavior meet requirements.

### 22.5. Calculating Completion

Track distinct counters:

```text
planned_objects
discovered_objects
eligible_objects
migrated_objects
verified_objects
conflict_retry_objects
quarantined_objects
exempted_objects
unknown_dependencies
legacy_key_use_after_cutover
backup_restore_tests_passed
```

Any `migrated_objects / eligible_objects` metric requires a **transparent denominator**, never hiding missing inventories or exceptions.

## 23. Auditing, Key Inventories, and Completion Evidence

### 23.1. Key Inventories Must Track Actual Dependencies

A minimal key registry tracks:

| Attribute | Example | Meaning |
| --- | --- | --- |
| `keyRef` / provider key ID | `billing-kek-v1` | Canonical key reference |
| `keyKind` | DEK/KEK | Separates data keys from wrapping keys |
| `keyMaterialVersion` | `v1`/provider-defined | Identifies exact material |
| `purpose` | Encrypt, Decrypt, Wrap | Key usage allowlist |
| `ownerTeamId` | Billing Platform | Business accountability |
| `custodianTeamId` | Key Platform | KMS/HSM operations |
| `cryptoperiod` | Policy-defined | New-use and historical-use windows |
| `keyState` | Encrypt-new, Decrypt-only, Disabled | Operation enforcement |
| `dependentDataAssets` | Invoice table, archive | Required inventory |
| `dependentBackups` | Retention backup set | Prevents premature deletion |
| `migrationPlanId` | `rotation-2026-04` | Change traceability |
| `lastReviewAt` | Per policy | Periodic entitlement/state review |

### 23.2. Migration Audit Event

```json
{
  "eventType": "RE_ENCRYPT_OBJECT",
  "planId": "rotation-2026-04",
  "tenantRef": "tenant-42",
  "objectRef": "invoice-123",
  "sourceCryptoFormat": 1,
  "targetCryptoFormat": 2,
  "sourceKeyRef": "approved-old-key-ref",
  "targetKeyRef": "approved-target-key-ref",
  "expectedBusinessRevision": 27,
  "expectedEncryptionRevision": 6,
  "outcome": "COMMITTED_AND_VERIFIED",
  "attempt": 2,
  "actor": "migration-worker-prod",
  "correlationId": "migration-event-1829",
  "eventTime": "2026-11-28T08:30:00Z"
}
```

This is illustrative metadata, not a universal standard. **Never log raw DEKs/KEKs, KMS plaintext responses, plaintext records, or full ciphertexts** into audit logs.

### 23.3. Essential Metrics

- Count of **verified objects** vs. objects still under old keys.
- Count of **quarantined objects** due to tag/format/key mismatches.
- CAS conflict and retry rates.
- KMS `Throttle`, `AccessDenied`, `KeyDisabled`, and `ContextMismatch` errors.
- New writes using old keys past cutover.
- Latency and DB/object-store throughput.
- KMS grant changes outside the approved plan.
- Assets lacking owners, key references, or inventory records.
- Backup and DR restore test coverage.
- Residual old-key references across active and cold tiers.
- Findings from migration worker plaintext memory/trace hygiene reviews.

### 23.4. Dashboards Must Not Leak Sensitive Data

Dashboards may show canonical key references, policy-allowed tenant IDs, event counts, and error codes. Never display:

```text
raw DEK
plaintext KEK
KMS credentials
customer document contents
full data ciphertext
full KMS GenerateDataKey response
password/pepper
HSM PIN
```

### 23.5. Reconciling Across Multiple Sources

A system audit might report:

```text
SQL active rows: 100% target
Object store historical versions: uninventoried
Backups: still retaining 2 years of v1
CDC: one downstream consumer retains v1
KMS: v1 showing unexpected Decrypt calls
```

Here **overall retirement is incomplete**, even though the live SQL DB reads 100%. Report clearly **what migrated, what remains under retention, and what is unknown**.

## 24. Rollback Plans Do Not Mean Restoring Old Keys for New Writes

### 24.1. Code Rollback vs. Ciphertext Rollback

Deployments can revert application binaries, yet:

- v2 data has already committed.
- Older app binaries may not parse `cryptoFormat=2`.
- Key v1 may already be decrypt-only.
- Target key v2 policies may prohibit reversal.
- Backups and counters may have diverged.
- Users updated business data during migration.

You cannot assume **rolling back a binary automatically restores pre-migration DB, key, and cipher states**.

### 24.2. Forward-Fix Strategy

In online migrations, **fixing forward** is often safer than rolling back ciphertexts:

- Pause migration and halt corrupted writes.
- Keep readers compatible with already-validated formats.
- Patch worker code/plan and deploy a canary.
- Resume from actual object state and known checkpoints.
- Quarantine unrecoverable objects for triage.
- Do not re-enable old writes unless explicitly approved and compliant with policy.

### 24.3. When Business State Must Roll Back

If a migration release introduces serious data bugs, execute an explicit plan:

1. Scope affected object revisions.
2. Determine recoverability from immutable older versions.
3. Account for business writes occurring after migration.
4. Generate new approved envelopes/versions if restoring content—**never blindly copy old rows over newer ones**.
5. Keep accurate key references on restored records.
6. Record audit/incident evidence.
7. Secure data-owner and security approvals.

Never replay an old valid ciphertext as a "safe rollback" if doing so erases newer business updates.

### 24.4. Emergency Stop

Every migration needs a **kill switch**:

- Stop dispatching new tasks.
- Abort/drain unpublished tasks.
- Preserve tracking for tasks already committed.
- Hold off deleting staging artifacts while publication status is uncertain.
- Keep readers running under the mixed-version policy.
- Narrow or revoke temporary KMS grants if compromise is suspected.
- Never destroy old or new keys to "halt a migration."

## 25. Incident Response Around Re-encryption

### 25.1. Compromised DEK-v1 Scenario

If evidence shows plaintext DEK-v1 leaked:

- **Contain:** halt new encryption with DEK-v1 and restrict related access.
- **Scope:** list every ciphertext, object version, backup, and recipient tied to DEK-v1.
- **Assess:** did attackers access ciphertexts, was exfiltration likely, how many key copies existed?
- **Remediate:** mint fresh DEKs and re-encrypt based on risk exposure.
- **Protect:** verify migration workers do not continue logging raw DEKs.
- **Validate:** test readbacks, restores, key versioning, and IAM.
- **Report:** notify owners, SOC, and meet regulatory/contractual reporting duties.

**Never claim data previously stolen by an attacker becomes secret again** once new ciphertext is written.

### 25.2. Compromised KEK-v1 Scenario

A leaked KEK lets attackers unwrap **numerous DEKs** from copied EDKs. Assess:

- Key hierarchy and EDK dependencies.
- KMS Decrypt/Unwrap audit history, grant policies, and DB access.
- Which DEKs could have been recovered.
- Whether **KEK rewrap suffices** or **DEK replacement + data re-encryption** is required given compromise depth.
- Copied EDKs/ciphertexts across backups and archives.

If attackers could have recovered plaintext DEKs, rewrapping alone **is insufficient**.

### 25.3. Tag Failure During Migration

When a source AEAD tag fails:

- **Quarantine the object** instead of guessing other keys.
- Preserve evidence and correlation IDs.
- Determine whether the cause is wrong key/nonce/AAD or corruption/tampering.
- Cross-check backups or immutable older object versions where permitted.
- Never return unauthenticated plaintext.
- Never emit a "migrated" target ciphertext built from untrusted data.

### 25.4. New Ciphertext Written with Wrong Metadata

If `ciphertext-v2` gets committed alongside `wrappedDEK-v1`:

- Halt publication of affected objects.
- Scope the buggy migration version/worker batch.
- Recover from immutable source versions or target staging if valid under policy.
- Fix atomic commit/CAS and readback validation.
- Exercise DR and reconciliation before resuming.
- Never tweak `keyRef` artificially to make mismatched key material look valid.

### 25.5. Incident Response Flow

```mermaid
flowchart TD
    A["Detect compromise / corruption / migration error"] --> B["Pause affected jobs + preserve evidence"]
    B --> C["Scope: DEK/KEK, objects, tenants, backups"]
    C --> D{"Could key material be exposed?"}
    D -->|"DEK exposed"| E["Generate new DEK + risk-based re-encrypt"]
    D -->|"KEK risk only"| F["Review EDKs, unwrap history, possible rewrap/re-encrypt"]
    D -->|"Unclear"| G["Investigate KMS/DB/app logs and access paths"]
    E --> H["Atomic migration + verify data"]
    F --> H
    G --> H
    H --> I["Restore exercises, key inventory, IAM changes"]
    I --> J["Owner/SOC sign-off + notifications if required"]
```

### 25.6. What Never to Do During an Incident

- Never hardcode a DEK to "rescue data."
- Never bypass AEAD tags or AAD just to finish a batch.
- Never destroy keys hastily before addressing backups and legal holds.
- Never build plaintext staging tables to "make debugging easier."
- Never waive tenant/object authorization for workers.
- Never mark `migration_completed=true` on unverified objects.
- Never force providers to export private keys/KEKs against policy.

## 26. Case Study: Re-encrypting 10 Million Live Production Invoices

### 26.1. Context

A multi-tenant SaaS invoicing platform comprises:

- **InvoiceAPI:** creates/updates invoices.
- **InvoiceReader:** enforces tenant/object read permissions.
- **PostgreSQL:** persists encrypted rows and business revisions.
- **KMS:** manages KEKs and mints data keys.
- **ObjectArchive:** holds retention history and backups.
- **MigrationWorkers:** batch jobs with scoped KMS grants.
- **SOC/KeyPlatform:** monitors IAM, rotation, and key inventories.

Older versions shared **one overly broad DEK** across many invoices. After a security review, the team mandates **per-invoice DEKs** and AES-256-GCM v2 binding AAD to tenant, invoice ID, and `businessRevision`.

### 26.2. Objectives

- New writes post-cutover immediately follow the target format and key scope.
- Existing 10 million records re-encrypt gradually.
- Zero lost updates while customers edit invoices concurrently.
- Zero raw DEKs or plaintext in DBs or logs.
- Mixed old/new reads continue seamlessly through transition.
- Each object gets a fresh wrapped DEK adhering to tenant/KEK policy.
- Old keys stay decrypt-only for backup retention.
- Completion reports use independent evidence rather than row counts alone.

### 26.3. Design

```mermaid
flowchart TD
    W["InvoiceAPI: new writes"] --> V2["AES-GCM v2 / DEK per invoice"]
    V2 --> DB[("Encrypted storage")]
    R["Authorized reader"] --> F{"Record crypto format?"}
    F -->|"v1"| OLD["Historical decrypt via approved v1"]
    F -->|"v2"| NEW["Decrypt target v2"]
    OLD --> P["Business plaintext for authorized use"]
    NEW --> P
    M["Scoped Migration Worker"] --> DB
    M --> C["Read old row + pinned business revision"]
    C --> D["Verify old AEAD + generate new DEK"]
    D --> E["Encrypt v2 + new AAD/nonce"]
    E --> CAS["CAS publish target envelope"]
    CAS --> DB
```

### 26.4. Race Condition Caught in Canary

A worker read an invoice at revision 14. A user updated billing details to revision 15 encrypted under v2. Lacking CAS, the worker overwrote the row with a new v2 ciphertext built from **revision 14 plaintext**.

Outcome: the cryptographic tag checked out valid, yet **business data silently rolled back**.

Fix:

- Workers capture `expectedBusinessRevision=14` and `expectedEncryptionRevision`.
- Atomic SQL updates require both revisions to match.
- On conflict, discard the staged envelope and reload fresh state.
- Never reuse any nonce spent on a discarded invocation.
- Readers/writers consistently advance business revisions per contract.

### 26.5. Mismatched Key Reference Incident

One build encrypted target ciphertext with a new DEK while updating only `ciphertext_and_tag`, omitting `wrapped_dek`.

Readers fetched v2 ciphertext alongside v1 EDK and failed decryption. That was a **schema/transaction consistency bug**, not an AES-GCM flaw.

Fix: update all envelope fields in **one transaction**, run readback unwrap/tag verification, and add crash tests around pre- and post-commit boundaries.

### 26.6. KMS Throttling

Initially, 100 workers fired `UnwrapOld + GenerateDataKey` concurrently, hitting quota errors and elevating read latency.

The team:

1. Introduced a bounded work queue.
2. Enforced per-tenant concurrency limits.
3. Added retries with exponential backoff/jitter and max attempts.
4. Refused to export KEKs to the app "to save KMS latency."
5. Prioritized higher-risk data first.
6. Monitored production read SLOs with auto-pause guardrails.

### 26.7. Backup/DR Catch

Even at 100% v2 in active DB rows, the team prepared to delete KEK-v1 until noticing last month's snapshot and ObjectArchive records still carried v1 EDKs.

Decision:

- Keep old keys in **historical decrypt-only** state under policy.
- Revoke new-write grants.
- Rehearse restoring v1 and v2 snapshots in an isolated staging environment.
- Reconcile archives and retention expirations.
- Seek deletion approval only after every dependency resolves.

### 26.8. Post-Implementation Verification and Expected State

- All new encrypted objects conform to target policy.
- Zero stale writers or alias/key-version confusion.
- Active objects verified via AEAD/readback checks.
- Retries and CAS conflicts introduce zero lost updates.
- Zero plaintext key/data leaks in migration logs.
- Old keys continue serving historical decrypts per retention.
- Inventories and audits document coverage, exceptions, and owners.
- Prior key exposure risks are assessed independently rather than assuming "re-encryption erased historical exposure."

## 27. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Updating `kekRef` alone and calling it re-encryption | Ciphertext unchanged; may break decryption | Execute proper DEK/data re-encryption |
| Treating KMS `ReEncrypt` as proving data uses a new DEK | Confuses rewrap with data migration | Inspect provider API contract |
| Re-encrypting under **same DEK+nonce** with new input | Risks breaking AES-GCM security | Fresh DEK/nonce per profile |
| Ignoring source AEAD tags | Migrates corrupted or forged data | Verify tag prior to encrypting target |
| Writing old plaintext to SQL staging tables | DB dumps/logs leak plaintext | Use trusted RAM or controlled staging |
| Logging raw DEKs | Key compromise | Secret-safe logging and redaction |
| Using alias `current` as historical key ID | Breaks key lookup post-rotation | Store canonical key/material version |
| Updating ciphertext and EDK in separate transactions | Desynchronized envelope | Atomic versioned commit |
| Migrating online without CAS | Lost updates | Check both business and encryption revisions |
| Retrying infinitely on wrong key/tag | Masks corruption or triggers DoS | Quarantine + triage |
| Letting stale cached keys write past strict cutoff | New data violates cryptoperiod | Admission/fencing/cache invalidation |
| Destroying old key at 100% active DB migration | Backups/archives become unrecoverable | Dependency/retention gate |
| Testing only 1-byte synthetic payloads | Misses encoding, chunking, and large-file bugs | Representative canary and negative tests |
| Decrypting old data using new AAD parser | Tag fails | Versioned AAD handling |
| DB-only inventory | Misses archives, CDC, and backups | Multi-source reconciliation |
| Re-encrypting entire tenant fleet under one admin key | Huge blast radius | Per-tenant/per-object scoping |
| Weakening keys to evade KMS throttling | Security collapse | Backoff, capacity planning, fail closed |
| Claiming re-encryption deletes attacker-stolen data | False security claim | Scope incident exposure and notify |
| Mutating tenant ID while keeping old key/AAD | Cross-tenant confusion | Trusted ownership-transfer protocol |
| Rolling back app binary alongside key/counter state | Nonce reuse and key confusion | Versioned compatibility and forward-fix |
| Skipping audits due to high event volume | Zero evidence | Policy-driven aggregation + immutable traces |
| Never testing restores of older formats | DR fails on backups | Maintain isolated recovery decoders/paths |
| Purging old data prior to verification | Unrecoverable loss | Verify + retention + owner sign-off |
| Marking task done before DB commit | False completion | Atomic/reconciled checkpoints |
| Leaving migration KMS grants active indefinitely | Lingering broad privileges | Time-bound IAM and post-migration revocation |

## 28. Re-encryption Implementation Checklist

| Item | Question | Evidence needed |
| --- | --- | --- |
| **Trigger** | Why is re-encryption needed? | Threat model, cryptoperiod, or key incident |
| **Owner approval** | Who owns the data and keys? | Change/exception approval |
| **DEK vs KEK** | Is rewrap sufficient or must DEK change? | Key hierarchy analysis |
| **Algorithm/profile** | Is the target AEAD profile approved? | Crypto profile and provider test |
| **Key generation** | Are new DEKs from CSPRNG/KMS? | Assured generation and permissions |
| **Key scope** | Per-object, per-tenant, or per-batch? | Blast-radius justification |
| **Source validity** | Are old cipher/nonce/AAD/tags valid? | Validated parser |
| **Target nonce** | Zero reuse under actual new DEKs? | Key/nonce allocation policy |
| **AAD/version** | Canonical trusted context? | Versioned AAD schema |
| **Key identity** | Canonical material/version stored? | Key registry mapping |
| **Data inventory** | Rows, object versions, archives, CDC covered? | Coverage reconciliation |
| **New-write cutoff** | Are stale writers blocked? | Admission/fencing tests |
| **Read compatibility** | Can old/new formats both be read? | Dual-read tests |
| **Transaction** | Are envelope commits atomic? | SQL CAS / object pointer checks |
| **Business revision** | Protected against lost updates? | Concurrency tests |
| **Idempotency** | Crash/retry safe from corruption? | Task/runbook tests |
| **Worker privileges** | Scoped and time-bound IAM? | Grants review |
| **KMS/HSM** | Quotas, sessions, audits, failure handling set? | Load/fault tests |
| **Secret hygiene** | Zero raw DEKs/plaintext in logs? | Log/trace review |
| **Resource budget** | Production SLOs protected? | Canary/capacity evidence |
| **Backup/DR** | Can old and new data restore? | Verified restore tests |
| **Key retirement** | Dependencies and legal holds cleared? | Inventory + sign-off |
| **Incident handling** | Past DEK/KEK exposure assessed? | SOC evidence |
| **Monitoring** | Quarantines, conflicts, late writes tracked? | Metrics/dashboards |
| **Completion** | Coverage and exceptions verified? | Independent data scan |

## 29. Negative Tests and Fault Injection

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Source bad tag | Flip bit in source ciphertext/tag | Quarantine; never publish target |
| Wrong old DEK | Open source EDK with wrong key | Fail closed |
| Wrong old AAD | Mutate tenant/object/revision | AEAD failure |
| Target wrong AAD | Encrypt target with wrong metadata | Readback fails; never publish |
| Target wrong EDK | v2 ciphertext paired with mismatched wrapped DEK | Refuses commit or verification fails |
| Nonce reuse | Attempt reusing same DEK/nonce pair | Detected/blocked per policy |
| Concurrent business write | User edits between worker read and CAS | CAS fails; zero lost updates |
| Concurrent rewrap | Another worker alters envelope first | No overwrite; reloads state |
| Worker crash pre-publish | Target envelope only in RAM | Active source untouched |
| Worker crash post-commit | Task journal not yet updated | Reconciles and resumes idempotently |
| KMS GenerateDataKey passes, DB fails | New key unattached to row | Zero raw key logged; retries cleanly |
| KMS unavailable | Outage or throttling | Backoff/pause/fail closed |
| IAM denied | Worker reaches outside scope | Denied, alerted, audited |
| Key disabled | Old key refuses unwrap | Incident/DR path; zero fallback |
| Unknown algorithm | Metadata asks for ECB or legacy mode | Rejected |
| KeyRef substitution | DB ref altered to another tenant | Trusted policy rejects |
| Stale writer | Cached v1 key encrypts past cutoff | Strict admission/fencing blocks |
| Backup restore | Snapshot still holds v1 | Restores per retention |
| DR key mismatch | Identical alias points to different material | Detected; never misapplied |
| Active-active conflict | Two regions update same object | Revision conflict; no silent overwrite |
| AAD format switch | v1 vs. v2 encoding differs | Decoder parses matching version |
| Duplicate retry request | Queue delivers job twice | At most one active published version |
| Oversized data | File exceeds RAM cap | Safe streaming/chunking protocol |
| Oversized EDK | Malformed/bloated blob | Resource limit rejects |
| Logging errors | Debug mode during KMS errors | Zero raw keys or plaintext logged |
| Completion false positive | Task says done while row stays v1 | Reconciliation catches discrepancy |
| Old key destruction | Backups still depend on it | Retirement gate denies |
| Rollback old object | AEAD-valid v1 replay | Freshness policy flags if configured |
| Mixed-version reader | v1 and v2 objects coexist | Reads each via matching algorithm/key/AAD |
| Cryptoperiod limit | Old key past new-use window | Blocks new encrypt; allows historical decrypt per policy |

### 29.1. Happy Path Is Not Enough

Testing a single row decrypt-and-re-encrypt proves little; it never confirms:

- Zero lost updates.
- Proper tenant/purpose KMS permissions.
- Genuinely independent new DEKs per generation contract.
- Nonce uniqueness across retries and regions.
- Backup restorability.
- App rollback compatibility.
- Absence of plaintext in logs or caches.
- Inclusion of cold assets in completion metrics.

### 29.2. Never Inject Faults Using Production Secrets

Use test keys and synthetic payloads inside isolated test environments. Never induce nonce reuse on a production DEK "just to check for leakage," as the test itself causes a security incident.

## 30. Self-Check Exercises

**Question 1.** How does re-encryption differ from rewrapping a DEK?

**Hint:** Re-encryption generates fresh data ciphertext, usually with a new DEK; rewrapping preserves the DEK and data ciphertext while swapping the wrapping layer.

**Question 2.** Does a KMS API named `ReEncrypt` guarantee data ciphertext was rebuilt under a new DEK?

**Hint:** No; it may only rewrap encrypted key blobs. Inspect the provider contract.

**Question 3.** Does ending the new-encrypt cryptoperiod force immediate key destruction?

**Hint:** No. Historical data and backups still require decryption throughout retention.

**Question 4.** If a raw DEK leaked, does rotating the KEK and rewrapping the DEK fix it?

**Hint:** No. Attackers still hold the old DEK; evaluate minting a new DEK, re-encrypting, and scoping historical exposure.

**Question 5.** When an AES-GCM source tag fails, should workers ignore the tag and re-encrypt anyway?

**Hint:** No. Fail closed, quarantine, and investigate wrong keys, AAD mismatches, or corruption.

**Question 6.** Can source AAD-v1 and target AAD-v2 differ?

**Hint:** Yes, provided source decryption uses v1 and target encryption builds v2 from trusted metadata.

**Question 7.** Why must new ciphertext persist alongside wrapped DEK, nonce/tag, and key reference?

**Hint:** A desynchronized envelope breaks decryption/verification; atomic updates are mandatory.

**Question 8.** A user updates a row after a worker reads it but before commit. How are lost updates prevented?

**Hint:** Compare-and-swap checking expected business and encryption revisions, reloading on conflict.

**Question 9.** CAS fails after a worker already encrypted with DEK+nonce. Can that nonce be reused for another input?

**Hint:** No; an invocation occurred, so allocate a new nonce/DEK per policy.

**Question 10.** Does switching alias `current` to v2 guarantee all writers stopped using v1?

**Hint:** No. Cached keys and stale workers require admission gates, fencing, and cache controls.

**Question 11.** Does read repair automatically migrate 100% of cold data?

**Hint:** No; unread objects stay in old formats without background backfills.

**Question 12.** Why avoid holding DB row locks during slow KMS calls?

**Hint:** It drives lock contention and hurts production availability; perform crypto outside and commit via CAS.

**Question 13.** Should business revision change when re-encrypting an invoice whose plaintext did not change?

**Hint:** Usually no, though encryption revision increments and concurrency checks must cover any business changes.

**Question 14.** Why is `migrated=true` insufficient proof of project completion?

**Hint:** It omits backups/archives, verification outcomes, key versions, and exceptions.

**Question 15.** Does per-object DEK guarantee nonce uniqueness if objects encrypt across multiple chunks?

**Hint:** No; multiple encryptions under one DEK still require a per-chunk nonce strategy.

**Question 16.** Can a v1 DB snapshot decrypt once production is 100% on v2?

**Hint:** Only if old keys, formats, metadata, and historical decrypt rights remain intact.

**Question 17.** If a BYOK customer disables an old KEK, may admins bypass it with another privilege?

**Hint:** No; abide by contracts, policy, and authorized recovery processes if any.

**Question 18.** Why doesn't KMS `GenerateDataKey` guarantee plaintext DEKs never left KMS?

**Hint:** Many APIs return both the plaintext DEK and the EDK to the caller.

**Question 19.** Does re-encryption automatically delete plaintext copies an attacker already stole?

**Hint:** No. Independent incident assessment and exposure response are needed.

**Question 20.** Can you mark retirement complete when the active DB is 100% v2 while archives remain uninventoried?

**Hint:** No; document coverage boundaries and unknown dependencies explicitly.

**Question 21.** Why doesn't a plain SHA-256 checksum inside the same DB prove integrity against malicious writers?

**Hint:** Writers could alter both ciphertext and checksum; rely on authenticated crypto and trusted evidence.

**Question 22.** Should raw DEKs be converted to `String` and logged to compare pre- vs. post-migration keys?

**Hint:** No. Prevent key exposure; rely on secure testing and metadata evidence.

**Question 23.** A migration job finishes crypto work, then DB commit times out. What should happen?

**Hint:** Inspect actual row state, idempotency, and revisions rather than blindly assuming failure or reusing nonces.

**Question 24.** Under strict post-rotation cutoffs, why are cached DEK-v1 instances dangerous?

**Hint:** Apps can encrypt locally even after KMS grants or aliases changed.

**Question 25.** When re-encrypting large files, can plaintext chunks be published before verifying the final AEAD tag?

**Hint:** No; use trusted staging or an authenticated chunking protocol.

**Question 26.** A legacy format uses unauthenticated AES-CBC. Can decrypted plaintext be treated as fully authenticated?

**Hint:** No. Apply risk reviews and compensating controls when handling unauthenticated legacy data.

**Question 27.** Once new DEKs wrap under KEK-v2, can KEK-v1 be destroyed immediately?

**Hint:** Not necessarily; historical ciphertexts, backups, and EDKs may still depend on it.

**Question 28.** What advantage does server-side EDK rewrap have over application-level unwrap-then-wrap?

**Hint:** It can keep plaintext DEKs out of migration worker memory where supported by the provider.

**Question 29.** A task marks completed prior to committing the row. What bug occurred?

**Hint:** False completion; transaction/checkpoint reconciliation is broken.

**Question 30.** What minimum evidence is required before retiring old DEKs/KEKs?

**Hint:** Complete key/data inventory, new-write cutoff, verified active migration, backup/DR/archive reconciliation, retention/legal hold clearance, owner approval, and audit logs.

## 31. Key Takeaways

1. **Re-encryption creates new data ciphertext**, typically under a **new DEK**, rather than merely swapping aliases or rewrapping.
2. **KEK rotation, DEK rewrap, and DEK/data re-encryption are distinct actions** with different security and data implications.
3. **New-use cryptoperiods differ from historical-decrypt timelines.** Never destroy old keys while backups or retention still rely on them.
4. **Source ciphertexts must authenticate first:** exact old key, valid old nonce/AAD/tag before producing target ciphertext.
5. **Target encryption requires exact key/nonce/AAD/format/key references**, especially unique nonces per target DEK and authenticated metadata.
6. **Online migrations must defeat lost updates** using object/business revisions, atomic envelopes, and CAS alongside safe retries.
7. **KMS/HSMs enforce custody, not application authorization.** Keep migration workers least-privileged, audited, and tightly bounded.
8. **Backups, DR, and legacy formats belong in upfront design**, never as an afterthought at 100% live DB migration.
9. **Re-encryption does not claw back attacker-stolen data** and does not inherently stop valid-tag replay or rollback.
10. **Completion requires evidence:** verified data, key inventories, documented exceptions, restore drills, zero stale writers, owner sign-off, and retirement gates.

### References and Further Reading

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** cryptoperiods, key states, compromise, rotation, key backups, and destruction.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** governance, key owners/custodians, procedures, and responsibilities.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** CKMS, key hierarchies, lifecycles, and security boundaries.
- **NIST SP 800-133 — Recommendation for Cryptographic Key Generation:** entropy and key generation.
- **NIST SP 800-38D — Galois/Counter Mode (GCM):** IV/nonces, authentication tags, usage limits, and key lifetime considerations.
- **FIPS 197 — Advanced Encryption Standard (AES):** AES-128/192/256.
- **NIST SP 800-90A/90B:** DRBGs and entropy sources.
- **RFC 5116 — An Interface and Algorithms for Authenticated Encryption:** AEAD interfaces and nonce constraints.
- **RFC 3394 / RFC 5649 — AES Key Wrap / Key Wrap with Padding:** key wrapping versus data encryption.
- **RFC 5869 — HKDF:** key derivation and context-based domain separation where appropriate.
- **OWASP Key Management Cheat Sheet:** key generation, storage, rotation, revocation, recovery, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEK/KEK, authenticated encryption, and protecting data at rest.
- **Java Platform SE JCA/JCE Documentation:** `Cipher`, `GCMParameterSpec`, `SecretKeySpec`, `SecureRandom`.
- **PostgreSQL transaction/isolation/locking documentation:** foundations for CAS, optimistic concurrency, and migration journals.
- **Production KMS/HSM and DB/object storage provider docs:** key material versions, ReEncrypt/Rewrap semantics, IAM grants, backup/DR, aliases, and quotas.

**Note:** All Java/SQL snippets, diagrams, key IDs, timestamps, and workflows in this lesson are educational; they are **not vetted production libraries or playbooks**. Production adoption must align with cryptographic policies, data classification, provider APIs, threat models, availability/retention targets, and legal obligations. This is STEP 4 content; domain QA and integration testing occur in the following phase.
