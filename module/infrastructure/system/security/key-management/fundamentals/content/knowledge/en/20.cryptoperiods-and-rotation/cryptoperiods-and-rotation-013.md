# Determining When to Destroy an Old Key in Cryptoperiods and Rotation

> **Chapter:** Cryptoperiods and rotation  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A service uses **KEK v1** in KMS to wrap millions of **DEKs**. After rotation, new records use **KEK v2** and the system no longer needs new encryptions under v1. Operators might assume v1 is obsolete and schedule it for destruction. Three months later, the organization needs to restore an old snapshot for an incident investigation: the snapshot still contains **wrapped DEKs under KEK v1**. If v1 was destroyed without an approved recovery path, the ciphertexts remain intact yet permanently undecryptable. Conversely, retaining every old key indefinitely drives up cost, attack surface, and the risk of a compromised principal unlocking expired data.

**Determining when to destroy an old key** is an evidence-backed decision on **when key material or key-usage capability can be permanently deleted/destroyed** without breaking protection goals, retention mandates, historical read/verification needs, or recovery capabilities. It is **not synonymous** with the expiration date for creating new ciphertexts, the date an alias switched, a cryptographic rotation date, or the date a key-using account was disabled.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this decision closes the lifecycle **generation → distribution → storage → usage → rotation → revocation → destruction**, connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSMs, envelope encryption, access control, and auditing. A sound destruction policy must answer both the **security question** ("why retire and drop this key?") and the **recoverability question** ("what still depends on this key?").

After this lesson, you will be able to:

- Distinguish **cryptoperiod**, *originator-use*, *recipient-use*, *retire*, *disable*, *revoke*, *schedule deletion*, and **irreversible key destruction**.
- Trace the **key dependency graph** from KEK → wrapped DEK → ciphertext → backups/DR/queues/consumers, and from signing key → verifiers/trust/archives.
- Define sufficient criteria to permit destruction without relying solely on **key age** or "0 live database records still using key v1."
- Distinguish **DEK rewrap**, **data re-encryption**, signing/MAC key replacement, and changes to verifier rights/trust.
- Implement **writer fencing, version/epoch gates, and CAS**, handling retries and delayed jobs before fully closing new-use.
- Understand KMS/HSM provider limits: a provider may **not support deleting a single material version**, and `DisableKey` may block legacy Decrypt too.
- Evaluate **backup retention, legal holds, DR, timestamped signatures, JWT/HMAC, escrow, and key copies**.
- Apply **approvals, auditing, evidence bundles, destruction ceremonies, and negative tests** aligned with the threat model.
- Read a **Java 17** example of a **simulated decision engine** outputting `BLOCK / READY_FOR_HUMAN_REVIEW` from inventory data without connecting to or deleting live keys.

## 1. The Core Question: In What Sense Is an "Old Key" Old?

In key management, "old" can mean many different things:

1. A **key object** created long ago.
2. A **material version** no longer active for creating new ciphertexts or signatures.
3. An **alias/current pointer** repointed to another resource.
4. Its **new-use cryptoperiod** ended.
5. The key no longer appears in the **live database**, yet remains inside backups.
6. The key is still needed to **Decrypt, Unwrap, Verify, or Decapsulate historical data**.
7. The key was **compromised or suspected compromised**, requiring incident handling.
8. The key is **disabled**, pending deletion, or already destroyed.

These conditions are not equivalent.

### 1.1. An Illustrative Timeline

```text
2026-01-01: Key KEK-v1 created, begins wrapping new DEKs.
2026-04-01: KEK-v2 active, v1 stops new wraps.
2026-04-02: Millions of old records still carry DEKs wrapped under v1.
2026-05-01: Live records rewrapped to v2, yet March backups retain v1.
2026-07-01: Old backups hit retention expiry; check delayed jobs/DR/legal holds.
2026-07-10: Owner and Security confirm zero dependencies remain, approve destroy.
2026-07-...: Provider executes destruction per its exact states/features.
```

These dates are **illustrative examples**, not mandatory schedules. There is no universal rule that "destroying 90 days post-rotation" is safe for every key.

### 1.2. Key Age Alone Reveals Too Little About Material History

**KMS resource `createdAt`** can differ from **material `generatedAt`**, **`importedAt`**, **`activatedAt`**, or **key-version `createdAt`**. A key imported yesterday may contain key material generated years earlier. A logical key created last year may hold newer material versions via provider-managed rotation.

Track at minimum:

```text
keyResourceId
materialVersionId / provider-managed material generation (if present)
materialGeneratedAt / importedAt / createdAt
activatedAt
stopNewUseAt
lastKnownLegacyUseAt
dataDependencyClearanceAt
destroyApprovedAt
destroyRequestedAt
destroyEffectiveAt
```

If true material generation dates are missing, mark **UNKNOWN** and verify provenance; never treat import dates as material creation dates.

## 2. Lifecycle Terms That Must Stay Distinct

| Term | Meaning | Can still open historical data? |
| --- | --- | --- |
| **Cryptoperiod** | Time span allowing key usage for a defined purpose per policy | Depends on phase and usage |
| **Originator-use period** | Period permitted to create new ciphertexts, wraps, MACs, or signatures | Does not govern historical reading |
| **Recipient-use period** | Period permitted to Decrypt, Unwrap, Verify, or consume received artifacts | May persist past new-use |
| **Rotation** | Transitioning to new keys/material per plan | Old keys may still need retention |
| **Retire from new use** | Blocking old key for new Encrypt/Sign/Wrap | May permit legacy Decrypt/Verify |
| **Revoke grant / access** | Withdrawing a principal's rights or trust path | Does not necessarily delete key material |
| **Disable / suspend** | Temporarily blocking key usage per provider/policy | Some providers block Decrypt too |
| **Schedule deletion** | Entering pending deletion state; often includes a waiting period | Depends on provider and state |
| **Destroy key material** | Deleting/destroying key material or usability via verified process | Typically no if no copies/recovery exist |
| **Crypto-erasure** | Rendering ciphertexts practically undecryptable by destroying keys | Valid only when copy assumptions hold |

**Never treat "revoke key," "disable key," and "destroy key" as synonyms.** A JWT signing key may stop minting tokens while its public verification key must survive to validate historical tokens/records. A KEK may stop wrapping new DEKs while remaining needed to unwrap DEKs inside legacy backups.

### 2.1. Logical States vs. Provider States

```mermaid
stateDiagram-v2
    [*] --> PreActive: KeyGen/import + validation
    PreActive --> Active: Owner approval
    Active --> RetiredNewUse: Stop originator-use
    Active --> Suspended: Suspected compromise
    Suspended --> RetiredNewUse: Containment + reviewed recovery
    RetiredNewUse --> LegacyRead: Recipient-use permitted
    LegacyRead --> DestroyReview: All dependencies cleared
    RetiredNewUse --> DestroyReview: No legacy-use remains
    DestroyReview --> PendingDestroy: Approval + provider request
    PendingDestroy --> Destroyed: Destruction verified
    PendingDestroy --> DestroyReview: Cancellation if supported + authorized
    Destroyed --> [*]
```

This diagram shows a **conceptual governance state machine**, not literal API states of one KMS. Providers may lack native **legacy-decrypt-only** key states; if `DisableKey` blocks Decrypt/Unwrap as well, enforce "stop new-use" via **writer routing, IAM/grants/broker policies, and testing** instead of prematurely disabling the key.

## 3. Conditions Enabling Destruction: Never Start from a Calendar Date

Instead of asking "has it been 90 days?", prove all of the following first:

**A. Zero unauthorized new-use.** No writer or producer still mints ciphertexts, wrapped DEKs, MACs, or signatures under the old key; queues, delayed jobs, caches, and fallback paths are fenced and monitored.

**B. Zero remaining valid dependencies on that material.** Every object, backup, replica, DR copy, and archive requiring reading or verification has been **migrated** or legitimately aged past retention.

**C. Authority and obligations satisfied.** Data owners, key custodians, and security/compliance approvers confirm retention, legal holds, audits, contracts, and ongoing investigations.

**D. Proven recoverability.** Retained datasets have already restored, decrypted, and verified under newer keys/schemes during a scoped **restore drill**.

**E. Verified destruction scope.** Real provider APIs destroy **only the intended key object/version** without breaking sibling keys or active material generations.

**F. Verified outcome.** Change records, approvals, pre-destroy evidence, execution actions, and post-destroy verification exist without logging raw keys or marking destroyed merely when a request enters pending state.

### 3.1. A Logical Pre-Destruction Gate

```text
destroyEligible(key) =
    NewUseFenced(key)
AND LiveDependenciesCleared(key)
AND BackupAndArchiveDependenciesCleared(key)
AND DRRecoveryVerified(key)
AND NoActiveLegalHoldOrRetentionConflict(key)
AND NoOtherValidUsePurpose(key)
AND KeyVersionAndProviderScopeVerified(key)
AND ApprovalsComplete(key)
AND EvidenceFreshAndConsistent(key)
```

This is a **policy expression**, not a flag function populated by user self-attestation. Each predicate requires **evidence from trustworthy sources** with explicit freshness timestamps.

### 3.2. Why Simple Date Arithmetic Fails

If policy says "key v1 stops Encrypting on April 1," a backup taken March 30 might stay retained until October 1. A legal hold could freeze records for years. A delayed job lacking a writer fence could mint fresh v1 ciphertexts on April 2.

Even writing:

\[
t_{\text{earliest review}} \geq
\max(t_{\text{stop-new-use}}, t_{\text{last-valid-retention}}, t_{\text{last-backup-expiry}})
\]

only marks the **earliest timestamp to open review once data and policies are fully known**—never an automatic deletion timestamp. You must still verify **dependencies, legal holds, cross-region states, grant status, and effective key use** at decision time.

## 4. Dependency Graph: Knowing Who Still Needs the Key

Keys rarely live alone. In envelope encryption:

```mermaid
flowchart TD
    KEK["KMS KEK-v1"] --> WD1["Wrapped DEK-R1"]
    KEK --> WD2["Wrapped DEK-R2"]
    KEK --> WD3["Wrapped DEK backup snapshot"]
    WD1 --> CT1["Ciphertext record R1"]
    WD2 --> CT2["Ciphertext object R2"]
    WD3 --> CT3["Backup / archive ciphertext"]
    CT1 --> API["Online read service"]
    CT2 --> BATCH["Batch/ETL/reports"]
    CT3 --> DR["Restore / legal hold / forensics"]
    KEK --> KEYREC["Key inventory + legacy read policy"]
```

If any branch remains valid, **destroying KEK-v1 can permanently break that branch**, even if `currentKeyAlias` already moved to v3.

### 4.1. Locations Where Dependencies Hide

| Area to inventory | Related artifacts |
| --- | --- |
| **Live DB** | Wrapped DEKs, `keyRef`/version, ciphertext metadata |
| **Object storage** | Encrypted files, manifests, historical object versions |
| **Backups/snapshots** | Historical wrapped DEKs, metadata, backup catalogs |
| **Archives** | Long-term records, audit/forensic datasets |
| **Event queues** | Unprocessed messages or replayable event streams |
| **Caches/sidecars** | DEKs, credentials, or key refs in memory/disk |
| **DR/multi-region** | Replicated ciphertexts and key versions/policies |
| **Batch/ETL** | Periodic jobs referencing older DEKs or key versions |
| **External recipients** | Partners holding wrapped DEKs/packages or verification keys |
| **Signing/verifier systems** | Public key trust stores, issued signatures, tokens |
| **Dev/test artifacts** | Evaluated only if real data/keys leaked; enforce policy prohibiting real copies |

**A key inventory is not a vault dump of all raw keys.** It tracks **key identities/material versions, purposes, owners, dependencies, and lifecycle states**.

### 4.2. "Zero Live Records Under This Version" Does Not Equal "Zero Dependencies"

A query on production tables might return zero while these copies persist:

- Database backups from 70 days ago.
- Versioned object storage snapshots with prior versions.
- Queues carrying events encrypted under the old key.
- Lagging or detached DR replicas.
- Legal archives frozen under litigation hold.
- External partners holding encrypted packages under active SLA obligations.

Inventory must span **full data lineage and storage lifecycles**, not just current rows.

### 4.3. Preserve Immutable Version Mapping

An alias `orders-kek-current` can shift from KEK-v1 to KEK-v2 while historical data still needs **immutable keyRef/version**. Under provider-managed material rotation, **opaque ciphertext blobs may self-describe** which material generation to invoke; verify the API contract.

Crucially, **never assume you can delete individual material generations** when a provider only deletes whole logical keys. Deleting a multi-generation logical key wipes **decryption across every generation** bound to that resource.

## 5. Classify Dependencies by Key Purpose

One retention formula cannot fit every key class.

| Key type / purpose | What "still needed" means | Consequence of premature destruction |
| --- | --- | --- |
| **AES-GCM DEK** | Unopened ciphertexts or recoverable snapshots remain | Permanent loss of object decryption |
| **DEK-wrapping KEK** | Wrapped DEKs exist referencing that KEK material/version | Cannot recover DEKs even with intact data ciphertexts |
| **RSA private decrypt / KEM decapsulation key** | Recipient envelopes/ciphertexts encrypted to it remain | Historical packages become unreadable |
| **Private signing key** | Whether new Sign calls exist; what historical signatures need | Stops new signing; Verify typically relies on public key |
| **Public verification key** | Signed artifacts/tokens still requiring Verify | Verification breaks or trust evidence vanishes |
| **HMAC shared secret** | Historical MAC checks or active producers remain | Breaks webhooks/integrity checks, or extends secret risk |
| **JWT signing/verification key** | Unexpired tokens, offline verifiers, JWKS caches | Valid tokens rejected or old tokens accepted unintentionally |
| **Root/intermediate CA private key** | Active issuance, key ceremonies, PKI rules | Requires checking cert status, revocation, historical trust |
| **KDF root/master secret** | Derived child keys needing re-derivation or decryption | Destroying root can orphan all descendants |
| **Backup/DR recovery key** | Stored archives awaiting potential recovery | Breaks DR even while live systems run smoothly |

### 5.1. Public Keys Are Not Secret, Yet Require Authentic Retention

Destroying a **private signing key** when new signing ends does not authorize erasing **public verification keys**, certificates, chains, trust anchors, or key ID history. Old digital signatures may need verification years later, relying on **signing timestamps, validity/revocation policies, trusted timestamps, audit records, and verification rules**.

### 5.2. Shared Secrets Both Create and Verify

HMAC keys held in raw form by both producers and verifiers behave differently from asymmetric signatures. If verifiers must validate legacy MACs, the secret must persist or the protocol must store separate verification evidence. Yet **extending shared-key lifetime extends MAC forgery risk** if exposed; balance cryptoperiods, replay/timestamp defenses, and retention.

## 6. Envelope Encryption: KEK and DEK Have Different Destruction Criteria

In **envelope encryption**, DEKs encrypt payloads directly (e.g., AES-GCM) while KEKs wrap DEKs. Destroying either produces distinct outcomes:

```text
Record R:
  ciphertext = AES-GCM_Encrypt(DEK-R, plaintext, nonce, AAD)
  wrappedDEK = KMS_Wrap(KEK-v1, DEK-R, wrapContext)

At decryption time:
  DEK-R = KMS_Unwrap(KEK-v1, wrappedDEK, wrapContext)
  plaintext = AES-GCM_Decrypt(DEK-R, ciphertext, nonce, AAD)
```

If KEK-v1 becomes unusable and **no alternative wrapped copy of DEK-R exists**, DEK-R cannot be unwrapped cleanly from v1. Conversely, if a **plaintext copy of DEK-R leaked elsewhere**, data stays readable there—making it a **key-copy risk inside your threat model**, meaning missing KEKs do not automatically prove crypto-erasure.

### 6.1. When Can KEK-v1 Be Destroyed Post-Rotation?

Confirm every step:

1. **New DEKs wrap under KEK-v2** and old writers are fenced.
2. All readable encrypted records either **rewrapped DEKs** onto active KEKs or re-encrypted under new DEKs/KEKs.
3. Zero backups, snapshots, archives, queues, exports, or DR blobs depend on **v1 material**, or explicit retention/migration plans cover them.
4. **Key inventories and live KMS usage** show zero unresolved dependencies (quiet API logs are one signal, **never sole proof**).
5. A restore drill using a **key-v1-era snapshot** passes per retention requirements.
6. Policies, legal holds, owners, and security approvers sign off on destruction and impact.
7. Verified that the provider destroys **exact targeted key material** without collateral damage to active versions.

### 6.2. Rewrap Can Preserve Data Ciphertexts

```mermaid
sequenceDiagram
    participant M as Migration worker
    participant DB as Encrypted DB
    participant K as KMS/HSM
    M->>DB: Read record + wrappedDEK-v1 + revision
    DB-->>M: data ciphertext + keyRef=v1
    M->>K: Authorized rewrap / decrypt old wrapped DEK
    K-->>M: new wrappedDEK under KEK-v2
    M->>DB: CAS update wrappedDEK + keyRef=v2
    DB-->>M: Commit result
    M->>M: Verify decrypt/AEAD with exact context
```

When providers support **server-side rewrap/`ReEncrypt`** on data keys, plaintext DEKs need not leave provider boundaries. Otherwise workers handle plaintext DEKs transiently inside hardened runtimes under least privilege. **Never assume uniform APIs or semantics across KMS vendors.**

### 6.3. Rewrap Does Not Replace Re-encryption After DEK Compromise

Rotating KEK-v1 to KEK-v2 swaps only the **outer wrapper** around the **same raw DEK**. If an attacker captured DEK-R, they still decrypt old ciphertexts without KEK-v1. Confirmed DEK exposure demands **fresh DEKs, payload re-encryption, scrubbing stray copies, and tightening privileges**.

### 6.4. Never Delete v1 Merely Upon Moving an Alias

Pointing `orders/kek-current` to v2 never migrates existing wrapped DEKs to v2. Inspect **actual wrapping key references/material versions** on stored objects; for opaque provider blobs, verify **logical-key migration compatibility** per vendor contracts.

## 7. Digital Signatures: Destroying Private Keys Differs from Public Trust Material

For asymmetric digital signatures:

- **Private signing keys** generate new signatures.
- **Public verification keys** validate signatures and are typically non-secret.
- **Certificates/PKI chains, issuer trust, revocation states, and timestamps** often require longer retention than private signing keys.

Suppose reports from 2024 were signed with key-v1 before switching to key-v2 in 2025. In 2028, verifying 2024 reports requires no **private key v1**—trusted public key v1 plus required validation evidence suffices per protocol/policy.

### 7.1. When Can an Old Private Signing Key Be Destroyed?

- **All new Sign operations** under v1 have ceased, including batch pipelines, retries, and legacy release signing.
- Zero valid workflows still require **private key v1** to issue signatures.
- If the private key ever served **Decrypt/Unwrap** outside signing (an anti-pattern to avoid), those dependencies are closed.
- Complete **public verification/trust material** exists for historical records.
- Required **timestamp, revocation, and validation evidence** is archived per retention (public keys alone do not always prove historical validity forever).
- Contractual, certificate, and revocation policies are met.

### 7.2. Deletion Alone Cannot Remediate Private-Key Compromise

If a private signing key leaked, attackers may have forged signatures. Deleting it from KMS/HSM **does not destroy copies held by attackers**, nor does it revoke issued certificates/tokens automatically. Execute **trust/certificate revocation, timestamp analysis, incident forensics, replacement keys**, and signature disposition rules.

### 7.3. Code-Signing and Long-Lived Signed Documents

Signed releases or contracts may need verification for years. Separate private-key destruction from preserving:

1. **Public key/certificate archives.**
2. **Trusted timestamps and chain validation status** if applicable.
3. **Artifact inventories** linking key IDs/versions to releases.
4. **Client/verifier compatibility** (older clients may pin certificates/keys).

Never wipe all key metadata or trust archives merely because the private key was destroyed.

## 8. HMAC, JWTs, and Tokens: When Can Old Keys Be Dropped?

### 8.1. HMAC Keys Power Both GenerateMac and VerifyMac

Because HMAC relies on a **symmetric shared secret**, any verifier holding the raw key can mint valid MACs. Post-rotation:

- Producers mint MACs with key-v2.
- Verifiers may accept v1 and v2 across a **defined grace period**.
- Past that window, verifiers must reject v1 per protocol/trust.
- Historical messages still needing verification may rely on v1 unless **alternative authenticity records** were persisted.

Never extend HMAC grace periods indefinitely just to dodge proper versioning. If an HMAC secret leaks, slash acceptance windows immediately during incident response despite disruption.

### 8.2. JWT Signing Keys and `kid`

With asymmetric JWTs, old public keys stay in JWKS/trust registries until the **last valid token** issued under them expires and cache propagation finishes (or longer if archived JWTs require verification).

With HMAC JWTs, verifiers hold shared secrets, shifting lifetime and compromise risk. Check:

- Timestamp of the **last Sign/Issue** under v1.
- Token `exp`, `nbf`, clock skew, and actual maximum lifetimes under **enforced issuer policy**.
- Revocation lists, offline verifiers, and JWKS cache TTLs.
- Issuer/audience scope and trust rules—never treat `kid` alone as sufficient trust proof.
- Whether audited/stored tokens still require verification.

### 8.3. Sample Decision Timeline

```text
2026-06-01: stop issuing JWTs with signing key v1
2026-06-02: last v1 token expires per issuer policy
2026-06-03: expected verifier cache refresh completes
2026-06-...: audit/offline-verifier checks completed

Private signing key v1:
  eligible to review destruction once Sign ceases and approvals pass.
Public key v1:
  may remain inside trust archives for historical signed tokens/artifacts.
```

Dates are illustrative. If a security incident demands **immediate v1 distrust**, prioritize containment over waiting out nominal grace windows.

### 8.4. HMAC Webhooks and Replay Risk

Checking MACs with an old key **does not prevent replay**. Protocols must validate message IDs, timestamps/nonces, and idempotency/expiry. If verifiers accept v1 indefinitely, an attacker possessing key v1 can forge brand-new valid MACs long after producers moved to v2.

## 9. RSA Private Decryption Keys, KEMs, and TLS

Encrypted packages wrapped under **recipient public key v1** require matching private key v1 to decapsulate/decrypt. When recipients rotate to v2:

1. New packages target verified public key v2.
2. Old packages **never automatically migrate** to v2.
3. Retain private key v1 for policy-governed legacy reads or **rewrap/re-encrypt** retained packages.
4. Prior to destroying v1, inventory **archives, offline recipients, backups, and protocol dependencies**.

### 9.1. KEMs Do Not Automatically Grant Forward Secrecy for Long-Lived Stored Data

If recipients rely on **static private keys** and adversaries captured older ciphertexts/encapsulations, future exposure of that static private key can expose historical payloads depending on the scheme. Never assume KEM/HPKE adds forward secrecy automatically where protocols use static keys.

### 9.2. TLS Termination Keys Differ from Session Secrets

Server certificate private keys often rotate upon certificate renewal. Whether **past TLS traffic** can be decrypted depends on key exchange and protocol semantics—not merely retaining or deleting the cert key. Under proper TLS 1.3 ephemeral key exchange, the identity signing key **is not the session traffic decryption key**, yet session tickets, resumption secrets, exported keying material, and app DEKs follow independent lifecycles.

Always verify **exact TLS key purposes** before deletion rather than conflating cert signing keys, session tickets, and application DEKs.

### 9.3. Root/Intermediate CA Keys Demand Dedicated Ceremonies

Destroying CA private keys is a formal PKI/ceremony act touching issuance, CRL/OCSP revocation, trust anchors, cross-signatures, and compliance archives. Never apply generic KEK deletion runbooks to root CA keys without **PKI impact assessments and formal ceremony procedures**.

## 10. Backups and DR: Most Frequently Forgotten Before Key Destruction

Backups rarely rewrap at live-DB pace. A snapshot may retain:

```text
snapshot-2026-02:
  object A: wrappedDEK under KEK-v1
  object B: wrappedDEK under KEK-v1

live-db-2026-08:
  object A: wrappedDEK under KEK-v3
  object B: wrappedDEK under KEK-v3
```

Destroying KEK-v1 leaves live DB intact while rendering **`snapshot-2026-02` unrecoverable** without v1 material.

### 10.1. Four Backup Handling Options

| Option | Benefits | Risks / prerequisites |
| --- | --- | --- |
| **Keep KEK-v1 until backups expire** | Simple; preserves legacy restores | Old key persists; needs IAM, monitoring, retention |
| **Migrate backups to rewrap DEKs** | Allows retiring v1 earlier | Immutable backups resist edits; need new tested snapshots |
| **Re-encrypt / restore-and-resnapshot under new key** | Moves payloads onto new versions | Cost, plaintext exposure, consistency, residency |
| **Let backups age out and delete per policy** | Avoids migrating expiring records | Confirm zero legal holds and full copy deletion |

Choose based on **storage immutability, vendor features, RPO/RTO, sensitivity, and cost**; no single option fits every system.

### 10.2. Restore Drills Must Exercise Historical Ciphertexts

A meaningful drill:

1. Picks an actual snapshot created **prior to KEK rotation**.
2. Provisions a recovery environment with scoped identity, IAM, and key registry.
3. Loads records carrying legacy **wrapped DEKs, `keyRef`, nonces, tags, and AAD schemas**.
4. Executes valid Unwrap and AEAD Decrypt.
5. Verifies applications boot, query, and recover accurate business data.
6. Runs **negative authorization checks** confirming unauthorized callers still block.
7. Captures evidence, version mappings, and cross-region costs/limits.

**File/database-level restore "success" does not prove encrypted records unlock cleanly.**

### 10.3. DR Across Regions or Accounts

A key ID in region B does not inherently share material with region A. Multi-region key features vary by cloud and often restrict imported or HSM-backed keys. Verify:

- Can the provider restore **exact historical material generations**?
- Does replication/restore preserve **older material versions** on logical keys?
- Are DR IAM/key policies independently governed?
- If the primary region fails, does DR stay functional without calling back to the lost source KMS?
- Does protection comply with **data residency/custody rules**?

Never export raw KEKs from HSMs into unguarded files as a "quick DR backup."

## 11. Retention, Legal Holds, Audits, and the Right to Erasure

Key destruction spans both cryptography and **data governance**:

- **Retention:** how long data must remain readable, by whom, and within what scope?
- **Legal holds / eDiscovery:** must records be preserved for active inquiries?
- **Contractual obligations:** do customers/partners retain retrieval or recovery rights?
- **Data-subject deletion / privacy mandates:** must both records and linked keys be deleted?
- **Audits / forensics:** must historical payloads or signatures remain verifiable?
- **Disaster recovery:** which objects/keys fall under RPO/RTO and backup schedules?

### 11.1. Right to Deletion Does Not Authorize Destroying Shared KEKs Immediately

When one shared KEK wraps DEKs for millions of objects, deleting **one** object must not destroy the shared KEK and break everyone else's data. Valid approaches:

- Delete the record per policy from active stores and govern backups per retention.
- With **per-object DEKs** and zero lingering raw/wrapped copies, apply object-granular crypto-erasure per design.
- Protect availability for sibling records sharing a KEK; never destroy shared KEKs for single-record deletion.

### 11.2. Legal Holds Block Destruction While Retrieval Duties Apply

A legal hold often requires preserving *both* encrypted records *and* decrypt/verify paths. Never satisfy a hold by keeping unreadable ciphertext while destroying all keys. Conversely, lock down hold access with auditing rather than opening plaintext to all operators.

### 11.3. Never Infer Retention or Holds from Untrusted Record Labels

Seeing `retentionDays=30` in JSON does not clear deletion after 30 days if compliance mandates 7 years. Pull **effective retention policies** from trusted governance sources and cross-check active legal holds first.

## 12. KMS/HSM Providers: "Destroy Key Version" May Not Exist

An internal policy saying "destroy KEK-v1" fails if the provider cannot **delete one specific material version independently**. Distinguish:

| Model | How rotation works | Destruction verification needed |
| --- | --- | --- |
| **Provider-managed automatic material rotation** | Logical key ID stays constant; provider uses new material generation for new writes while decrypting history | API may delete only the **entire logical key**, not single generations |
| **Manual rotation to distinct key objects** | `key-A-v1` and `key-A-v2` are separate resources | Deleting `v1` works once dependencies close |
| **Imported / external key material** | Key bytes imported/reimported under specific lifecycle rules | Deleting material, deleting resource, disabling, and material expiry behave distinctly |
| **HSM key objects / partitions** | Key handles, labels, and attributes shift per HSM API | Check backups, replicated partitions, session objects, key copies, ceremonies |
| **Application-owned raw keys** | App stores raw material in vaults/DBs/files | Logical delete fails to prove snapshots, dumps, and replicas are cleared |

**Never assume a "delete version" call is scoped safely** unless vendor docs guarantee version isolation. Deleting a logical key carrying multiple generations can destroy **decryption for all ciphertexts** tied to that logical key.

### 12.1. Disable vs. Schedule Deletion

Providers commonly support:

- Setting keys to **disabled**, halting cryptographic operations.
- **Scheduling deletion** with a mandatory provider waiting period.
- **Canceling deletion** before final purge if permitted.
- Auditing deletion requests and confirmed effective destruction timestamps.

Capabilities vary widely **by provider, key class, region, and origin (generated vs. imported)**—there is no identical waiting period or API semantics across AWS KMS, Google Cloud KMS, Azure Key Vault / Managed HSM, and on-prem HSMs. Validate **provider contracts and integration tests** before executing live changes.

### 12.2. Never Treat Aliases as Material Identities

```text
alias/orders-kek-current -> kms/key-2026-v3
legacy record A         -> kms/key-2024-v1
legacy record B         -> kms/key-2025-v2
```

Deleting `alias/orders-kek-current` never destroys keys v1/v2/v3. Moving an alias to v4 never rewraps old records. Inventories must track **immutable resource IDs, material versions, and real dependencies**.

### 12.3. Multi-Region Replicas and Imported Copies

Where material replicates across HSM partitions or cloud regions, "destroyed in region A" does not automatically prove **DR/backup copies** vanished unless provider custody assurances guarantee it. Check **vendor destruction semantics** rather than attempting illicit raw-key extraction for verification.

### 12.4. Deletion Can Be Irreversible

Once effective deletion completes, material loss is often **permanent**. Never test deletion outcomes in production "just to see." Verify with **matching test keys**, restore drills, and contract checks before approval.

## 13. Truly Stopping New-Use: Writer Fencing and Policy Epochs

Before safely deciding to destroy an old key, prove **no new data is still minted under it**. Switching one alias is rarely enough:

```text
At rotation time:
  Worker A caches active KEK-v2 (epoch 42).
  Worker B offline, caching active KEK-v1 (epoch 41).
  Queue holds a week-old message requesting Encrypt.

If Worker B wakes up and is still allowed to WrapNew under v1:
  -> fresh wrapped DEKs under v1 appear after inventory claimed "zero."
```

### 13.1. Epoch / Cutover Gate

Implement a versioned **write selector**:

```text
KeyPurpose: tenant-A / orders / DATA_KEY_WRAP

epoch = 42
activeNewWrapKey = KEK-v2
legacyUnwrapAllowed = [KEK-v1, KEK-v2]

Writer request:
  expectedEpoch = 42
  wrapNew(DEK) only under KEK-v2

If writer uses epoch 41:
  reject stale write / refresh policy / retry safely
```

Under hard cutovers, stale-cached writers must **fail safely**, never falling back to wrapping under v1. During controlled overlap windows, measure **exactly when every writer ceased v1 calls** before counting eligibility.

### 13.2. Where Must Fencing Enforce?

- **Application layer:** every writer validates current policy and `expectedEpoch`.
- **KMS policy / broker:** drop or block new-wrap permissions on old keys where operation splitting exists.
- **Deployment:** drain old replicas, roll out new builds, check long-running batch jobs.
- **Queues:** define how stale retry messages behave—never deserialize an expired v1 `keyRef` and run a new Encrypt.
- **Database:** persist actual `keyRef` and ciphertext in one atomic transaction with CAS.

No single fence works alone if **alternative write paths** bypass it.

### 13.3. TOCTOU Before Destruction

Suppose an inventory scan at 10:00 finds zero dependencies, at 10:05 a lagging writer creates a v1 record, and at 10:10 ops destroys v1. That is a classic **time-of-check/time-of-use** race.

Mitigate via:

1. **Enforcing writer fencing** ahead of scans.
2. Tracking **effective key usage** and producer build versions.
3. Keeping inventories **fresh** relative to cutover epochs.
4. Serializing lifecycle mutations via a single controller lock.
5. Running a **last-second dependency recheck** immediately before sending delete.
6. On any change or `UNKNOWN` status, **BLOCK** rather than "wait a few seconds and proceed anyway."

### 13.4. Zero Write Traffic Today Does Not Prove Zero Future Writes

A quarterly batch job might make zero KEK-v1 calls for 30 days yet still carry v1 hardcoded or configured for its next run. Inventory **consumers, images/configs, CronJobs, delayed queues, and grants**, not merely recent `lastUsedAt` metrics.

## 14. Rewrap, Re-encrypt, Rekey, and Proving Zero Dependencies

| Action | DEK | Wrapped DEK / KEK | Data ciphertext | Old-KEK destroy readiness |
| --- | --- | --- | --- | --- |
| **Switch `current` alias** | Unchanged | Old wrapped DEKs intact | Unchanged | **Unproven** |
| **Rewrap DEK v1→v2** | May stay same | Fresh wrapped DEK, new `keyRef` | May stay intact | Still verify backups/other copies |
| **Re-encrypt with new DEK** | Changes | New DEK wrapped under target KEK | New nonce/ciphertext/tag | Still inventory older copies |
| **Revoke Unwrap grant** | Unchanged | Material still exists | Unchanged | Not destruction |
| **Delete old ciphertext/backup per retention** | Other objects unaffected | Drops dependency | Deletes those records | Needs evidence and legal clearance |
| **Destroy KEK material** | May orphan DEK recovery | Material unusable | Ciphertexts may persist | Often irreversible |

### 14.1. Rewrap Must Perform Real Cryptography, Never Metadata Edits

Counter-example:

```sql
-- WRONG: renaming keyRef does not rewrap raw DEKs under the new KEK.
UPDATE encrypted_objects
SET wrapping_key_ref = 'KEK-v2'
WHERE wrapping_key_ref = 'KEK-v1';
```

Proper rewrapping executes provider-supported **Unwrap/ReEncrypt/Wrap**, stores the **new wrapped DEK**, and commits **`wrappedDEK + keyRef + wrapContext + recordRevision`** atomically.

### 14.2. Idempotency and CAS

```text
Read record revision=17, wrapped under KEK-v1
Prepare new wrappedDEK under KEK-v2
CAS update:
    expected revision=17
    expected keyRef=KEK-v1
    new keyRef=KEK-v2
    new wrappedDEK=...

On CONFLICT:
    reload record
    if already migrated -> verify, do not overwrite
    if data revision changed -> run fresh plan, never use stale snapshot
```

KMS rewrap outputs often include randomness and **differ byte-for-byte across retries**. Drive idempotency from operation IDs, record revisions, and states—**not byte-equality of wrapped blobs**.

### 14.3. Cryptographic Verification Post-Rewrap

Collect solid evidence:

- New wrapped DEKs unwrap under KEK-v2 with exact IAM and context.
- Unwrapped DEKs decrypt original data ciphertexts with valid **nonces/AAD/tags**.
- Business data reads back accurately per verification strategy (without dumping plaintext to audits).
- Zero v1 `keyRef` entries remain in migrated scopes.
- Backups/DR copies are migrated or covered under retention rules.

A column stating `migrationStatus=SUCCESS` alone is metadata, not cryptographic proof.

### 14.4. When Must You Re-encrypt Instead of Rewrap?

If a **DEK leaked**, **AES-GCM nonces collided**, cipher profiles deprecated, or data AAD/context changed, rewrapping the old raw DEK fails to eliminate risk. Instead:

1. Generate an **independent new DEK** with approved entropy/purpose.
2. Decrypt old data via authorized paths checking tags.
3. Re-encrypt with fresh nonce/AAD/tag per schema.
4. Wrap the new DEK under the scoped target KEK.
5. Commit atomically with object revision without clobbering concurrent writes.
6. Inventory older copies (backups, exports, replicas) and assess data exposure.

## 15. When Keys Leak: Should Destruction Happen Immediately?

**Compromise** adds urgency to halt abuse, yet panicked deletion **never replaces containment** and can cripple forensics or recovery.

### 15.1. Raw-Material Compromise of a KEK

If attackers hold **raw KEK-v1** plus wrapped DEKs, they can unwrap DEKs and decrypt ciphertexts offline. **Deleting KEK-v1 inside KMS does not delete the attacker's copy.**

Appropriate steps:

1. Stop new-use and lock down compromised operations/identities.
2. Preserve evidence; scope collected material, wrapped DEKs, and ciphertexts.
3. Create a replacement KEK; evaluate rewrapping to cut operational dependencies.
4. If DEKs/plaintexts may have leaked, schedule **DEK rotation/re-encryption** alongside required notifications/risk sign-off.
5. Verify backups/DR/retention and recovery routes prior to irreversible destruction.
6. Never claim "rotating keys re-secures historical data" when attackers already copied those ciphertexts.

### 15.2. Non-Exportable KMS Key with Abused Decrypt Rights

A compromised principal can abuse KMS/HSM as a **decryption oracle**, harvesting plaintext DEKs or payloads via APIs without extracting the raw KEK. Revoking IAM/grants stops **future calls**, though never recalls already-harvested keys/data. Audits separate:

- **Material compromise:** raw key bytes copied.
- **Usage compromise:** unauthorized API calls to key services.
- **Data compromise:** DEKs/plaintext/ciphertext read or exfiltrated.

Immediate key destruction may be unnecessary once containment and rotation succeed; let incident commanders and key owners decide from evidence.

### 15.3. Preserve Forensic Evidence Without Prolonging Attacks

If abuse is active, prioritize **disabling/restricting APIs, revoking principals, and blocking new-use** per vendor features and availability impact. Keeping a key for forensic or emergency migration should route through an **isolated, approved, monitored, TTL-bounded recovery path**, never open to general production traffic.

### 15.4. Destroying Keys to Crypto-Erase a Dataset

When intentionally rendering a dataset **practically undecryptable**, plan destruction of a **per-object DEK or single-scope key** assuming:

- Zero usable copies of the DEK, KEK, or private key exist elsewhere.
- Zero plaintext caches, copies, or exports preserve access.
- Ciphertext and backup lineage share the exact verified scope.
- Deletion passed retention/legal clearance with audit evidence.

Where one KEK protects sibling tenants' valid data, **never destroy a shared KEK to erase a single record**.

## 16. Crypto-Erasure: What Assumptions Must Hold?

**Crypto-erasure** renders encrypted data practically unrecoverable by destroying required key material. It is a **conditional guarantee**, not magic.

```mermaid
flowchart TD
    PLAN["Crypto-erasure target: object R"] --> KEY["Identify DEK-R and all wrapping keys/copies"]
    KEY --> COPIES{"Any DEK/plaintext/backup/other unwrap paths remain?"}
    COPIES -->|"Yes or UNKNOWN"| BLOCK["Cannot declare erased"]
    COPIES -->|"No within proven scope"| APPROVE["Retention + legal + owner approval"]
    APPROVE --> DESTROY["Destroy exact key material per provider"]
    DESTROY --> VERIFY["Verify state, log evidence, test decrypt denied"]
    VERIFY --> CLAIM["Scope claim strictly to proven boundary"]
```

### 16.1. Why Shared KEKs Complicate Crypto-Erasure

If KEK-v1 shields 1,000,000 DEKs, destroying KEK-v1 wipes access to a million objects. If only one record must vanish, **per-object DEKs** paired with scrubbing wrapped copies beat destroying shared root keys.

### 16.2. Erasure Cannot Recall Already-Exposed Data

If an adversary already captured plaintext, dropping the storage DEK achieves nothing for that copy. If they captured raw DEK plus data ciphertext, deleting wrapped DEKs from the DB never stops offline decryption. Erasure reports must state **verified custody scope and external-copy limits** candidly.

### 16.3. Separate Backup Retention from Erasure Rights

Immutable backups often freeze historical data under policy; deleting keys prematurely can render backups unreadable ahead of retention expiry, **violating recoverability or legal holds**. Conversely, if policy mandates record-level erasure, prove zero usable unwrap/decrypt paths persist in backups.

### 16.4. Confirming Destruction Requires Technical Verification, Not Guesswork

An HTTP 200 from "schedule delete" confirms **request acceptance**, not finished material destruction. Read back **effective provider state** once complete and store evidence. Never probe production decryption blindly—use designated test fixtures/canaries.

## 17. Owners, Approvals, Separation of Duties, and Change Control

Destroying a root/KEK can be irreversible, so no single app principal or operator should simultaneously:

- Certify zero dependencies exist.
- Self-approve destruction.
- Call the key deletion API.
- Edit audit logs to mark `COMPLETED`.

### 17.1. Reference Role Matrix

| Role | Responsibility | Should NOT hold by default |
| --- | --- | --- |
| **Data owner** | Certifies retention duties and ongoing read needs | Raw HSM key deletion |
| **Key custodian / KMS operator** | Manages key states, cryptoperiods, vendor APIs, backups, destruction | Unilateral authority to declare data past retention |
| **Security approver** | Reviews threat model, compromise risk, grants, exceptions | Broad access to decrypt plaintext |
| **Compliance / legal** | Clears retention, legal holds, contractual duties | Modifying KMS policies or using DEKs |
| **Service owner** | Proves writer cutover and safe reader/migration behavior | `ScheduleDeletion` on root keys |
| **Auditor** | Verifies provenance, sign-offs, logs, evidence | Raw KEKs/DEKs "for comparison" |
| **Incident commander** | Directs compromise containment | Ad hoc out-of-policy destruction outside approved emergencies |

Exact duties depend on organization and vendor. **Approvals remain valid only when pinned to exact key IDs, material generations, scopes, dependencies, justifications, and timestamps**—never generic "delete old keys" tickets.

### 17.2. Two Phases: Authorize → Execute

```text
Phase 1 — Review:
  latest inventory + writer fence + restore evidence
  data owner + key custodian + security/compliance approvals
  immutable plan identifier and exact keyRef

Phase 2 — Execute:
  re-check state/dependencies near execution
  schedule deletion or destroy (provider-specific)
  monitor provider state and allow cancellation only if authorized
  verify effective destruction + issue audit certificate
```

Any change to `keyRef`, affected records, legal holds, or vendor behavior post-approval requires **re-evaluation**, invalidating stale approvals.

### 17.3. Restrict Key Deletion Privileges

Key deletion/destruction is a **highly privileged operation**. Enforce least privilege, JIT access, MFA/dual control, change tickets, 2-person approval across distinct identities, session auditing, and real-time alerts to prevent compromised workloads from silently wiping root KEKs.

### 17.4. Emergency Paths Still Demand Evidence

Severe compromises may demand swift containment ahead of standard review cycles. Yet **urgency never authorizes reckless root deletion**; incident flows require clear authority, auditing, post-incident review, and conscious security-vs.-availability trade-offs.

## 18. Evidence Bundles and Metrics Proving "Destroy-Ready"

Auditable decisions need at minimum an **evidence bundle** holding:

| Evidence | Details captured |
| --- | --- |
| **Key identity** | Immutable resource ID, material version, provider, region/account, purpose |
| **Cryptoperiod record** | KeyGen/import, activation, final new-use, retirement timestamps |
| **Writer fencing** | Cutover epoch, checked producers, deployments, scheduled jobs |
| **Dependency inventory** | Counts across live DB, object store, backups, queues, archives, DR |
| **Migration results** | Rewrap/re-encrypt passes, failures, CAS conflicts, readbacks |
| **Restore drill** | Historical backup samples, decrypt/verify tests, failures |
| **Retention/legal** | Effective retention rules, legal hold clearance, signed approvals |
| **KMS/HSM state** | Effective ops/grants, version deletion scope, vendor API semantics |
| **Security posture** | Compromise status, last anomalous usage, open incidents |
| **Execution plan** | Exact `keyRef`, approval expiry, cancel/rollback plan if supported |
| **Post-destroy** | Final provider status, operation IDs, test results, audit digest |

### 18.1. Metrics Never Trusted Alone

| Metric | Meaning | Blind spot |
| --- | --- | --- |
| `liveRecordsUsingV1 = 0` | Zero known v1 rows in live DB | Ignores backups, archives, missed partitions |
| `kmsDecryptLastSeen = 90d` | Zero KMS Decrypt v1 calls over 90 days | Cached DEKs, annual jobs, unrestored backups |
| `successfulMigration = 100%` | Jobs reported success | Retries, lost updates, unindexed snapshots |
| `backupOldestAge = 60d` | Reported backup retention age | Legal holds or offline exports outside catalog |
| `allWritersOnV2 = true` | Deployment inventory reads v2 | CronJobs, zombie pods, direct API bypasses |
| `deleteRequestAccepted = true` | Vendor accepted delete call | Material may still sit pending deletion |

Aim for **triangulation**: independent evidence streams aligning within exact scopes and **fresh at execution time**.

### 18.2. Essential Alerts

- New `Wrap/Encrypt/Sign` calls hitting a retired key.
- Unscheduled legacy `Decrypt/Unwrap` traffic on retired keys.
- Key nearing scheduled deletion while `legacyDependencies > 0` or `UNKNOWN`.
- Restore drill failing on legacy snapshots.
- KMS policy/grants widening just prior to destruction.
- New legal holds added post-approval.
- Pending deletion canceled or re-scoped irregularly.
- Destroy requests targeting multi-generation logical keys.
- Inventory mismatches across storage or DR catalogs.

### 18.3. Evidence That Must NEVER Be Logged

Keep **raw DEKs, KEKs, private keys, HMAC secrets, and customer plaintext** out of audits, dashboards, and evidence bundles. Key IDs, hashes of non-secret artifacts (never hashes of low-entropy secrets), request IDs, counts, and signed change logs provide complete traceability safely.

## 19. Java 17: Decision Engine Illustrating Destroy-Ready Gates

This demo **makes no KMS/HSM connections, runs zero destroy APIs, and exports zero key material**. It models a **pre-destruction decision gate** consuming evidence reports from inventory, backup/DR, IAM, legal, and change control.

Core design rules:

1. Evidence requires an **immutable `keyRef`**, observation timestamp, and **scope**.
2. **`UNKNOWN` or missing metrics always block**—never default to zero.
3. Stopping writer new-use requires verified **policy epochs and fencing**.
4. Any lingering dependency, legal hold, open incident, or missing approval **BLOCKS**.
5. The highest outcome emitted is **`READY_FOR_HUMAN_REVIEW`**, never automatic destruction.

### 19.1. Standalone Java 17 Model (Zero External Dependencies)

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class OldKeyDestructionDecisionDemo {
    enum KeyState {
        ACTIVE,
        RETIRED_NEW_USE,
        SUSPENDED,
        DESTROY_PENDING,
        DESTROYED
    }

    enum Verdict {
        BLOCK,
        READY_FOR_HUMAN_REVIEW
    }

    // -1 means UNKNOWN: never treat missing counts as zero.
    record Dependencies(
            long liveWrappedDeks,
            long objectStoreReferences,
            long archivedReferences,
            long backupReferences,
            long drReferences,
            long queuedOrDelayedJobs) {}

    // These booleans simulate evidence attested by trusted sources.
    // Production must verify signatures, authority, scope, and freshness.
    record Evidence(
            String immutableKeyRef,
            KeyState keyState,
            Instant stoppedNewUseAt,
            Instant observedAt,
            boolean writerFenceConfirmed,
            long requiredEpoch,
            long observedWriterEpoch,
            Dependencies dependencies,
            boolean restoreDrillPassed,
            boolean retentionCleared,
            boolean legalHoldActive,
            boolean correctProviderDeletionScopeVerified,
            boolean unresolvedMigrationFailures,
            boolean securityIncidentOpen,
            boolean objectOwnerApproved,
            boolean securityApproved,
            boolean keyCustodianApproved,
            boolean effectiveAccessReviewed) {}

    record Decision(Verdict verdict, List<String> blockers) {
        Decision {
            blockers = List.copyOf(blockers);
        }
    }

    static final Duration MAX_INVENTORY_AGE =
            Duration.ofHours(24); // ILLUSTRATIVE demo policy threshold only.

    static void zeroOrBlock(
            List<String> blockers, String label, long value) {
        if (value < 0) {
            blockers.add(label + ": UNKNOWN");
        } else if (value != 0) {
            blockers.add(label + ": " + value + " dependencies remain");
        }
    }

    static Decision review(Evidence e, Clock clock) {
        List<String> blockers = new ArrayList<>();
        Instant now = clock.instant();

        if (e.immutableKeyRef() == null
                || e.immutableKeyRef().isBlank()) {
            blockers.add("Missing immutable key reference");
        }
        if (e.keyState() != KeyState.RETIRED_NEW_USE) {
            blockers.add("Key not confirmed retired from new use");
        }
        if (e.stoppedNewUseAt() == null
                || e.stoppedNewUseAt().isAfter(now)) {
            blockers.add("No trustworthy stop-new-use evidence");
        }

        if (e.observedAt() == null
                || e.observedAt().isAfter(now)
                || Duration.between(
                        e.observedAt(), now).compareTo(
                        MAX_INVENTORY_AGE) > 0) {
            blockers.add("Inventory missing, future-dated, or stale");
        }
        if (!e.writerFenceConfirmed()) {
            blockers.add("New-use writer fence not confirmed");
        }
        if (e.requiredEpoch() < 0
                || e.observedWriterEpoch() < e.requiredEpoch()) {
            blockers.add("Stale/unknown writer policy epoch");
        }

        Dependencies d = e.dependencies();
        if (d == null) {
            blockers.add("Dependency inventory unavailable");
        } else {
            zeroOrBlock(
                    blockers, "liveWrappedDeks", d.liveWrappedDeks());
            zeroOrBlock(
                    blockers, "objectStoreReferences",
                    d.objectStoreReferences());
            zeroOrBlock(
                    blockers, "archivedReferences",
                    d.archivedReferences());
            zeroOrBlock(
                    blockers, "backupReferences", d.backupReferences());
            zeroOrBlock(
                    blockers, "drReferences", d.drReferences());
            zeroOrBlock(
                    blockers, "queuedOrDelayedJobs",
                    d.queuedOrDelayedJobs());
        }

        if (!e.restoreDrillPassed()) {
            blockers.add("Restore drill not verified");
        }
        if (!e.retentionCleared()) {
            blockers.add("Retention/contract obligation remains");
        }
        if (e.legalHoldActive()) {
            blockers.add("Active legal hold");
        }
        if (!e.correctProviderDeletionScopeVerified()) {
            blockers.add("Provider version/deletion scope unverified");
        }
        if (e.unresolvedMigrationFailures()) {
            blockers.add("Migration failures unresolved");
        }
        if (e.securityIncidentOpen()) {
            blockers.add("Incident requires separate review");
        }
        if (!e.objectOwnerApproved()
                || !e.securityApproved()
                || !e.keyCustodianApproved()) {
            blockers.add("Required independent approvals missing");
        }
        if (!e.effectiveAccessReviewed()) {
            blockers.add("Effective IAM/key-use not reviewed");
        }

        if (!blockers.isEmpty()) {
            return new Decision(Verdict.BLOCK, blockers);
        }
        return new Decision(
                Verdict.READY_FOR_HUMAN_REVIEW, List.of());
    }

    // Demo helper: immutable records require building fresh instances.
    static Evidence withDependencies(
            Evidence e, Dependencies d) {
        return new Evidence(
                e.immutableKeyRef(), e.keyState(),
                e.stoppedNewUseAt(), e.observedAt(),
                e.writerFenceConfirmed(), e.requiredEpoch(),
                e.observedWriterEpoch(), d,
                e.restoreDrillPassed(), e.retentionCleared(),
                e.legalHoldActive(),
                e.correctProviderDeletionScopeVerified(),
                e.unresolvedMigrationFailures(),
                e.securityIncidentOpen(),
                e.objectOwnerApproved(), e.securityApproved(),
                e.keyCustodianApproved(),
                e.effectiveAccessReviewed());
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T03:00:00Z"),
                ZoneOffset.UTC);
        Instant now = clock.instant();

        // Case 1: zero live data remains, yet backups still use v1.
        Evidence oldBackup = new Evidence(
                "kms://test/orders/KEK-v1",
                KeyState.RETIRED_NEW_USE,
                now.minus(Duration.ofDays(60)),
                now.minus(Duration.ofHours(2)),
                true,
                42,
                42,
                new Dependencies(0, 0, 0, 12, 0, 0),
                true, true, false, true,
                false, false,
                true, true, true, true);

        Decision blocked = review(oldBackup, clock);
        System.out.println("Old backup: " + blocked.verdict());
        System.out.println("Reasons: " + blocked.blockers());

        // Case 2: backups cleared, yet restore proof missing.
        Evidence noRestoreEvidence = new Evidence(
                oldBackup.immutableKeyRef(),
                oldBackup.keyState(),
                oldBackup.stoppedNewUseAt(),
                oldBackup.observedAt(),
                oldBackup.writerFenceConfirmed(),
                oldBackup.requiredEpoch(),
                oldBackup.observedWriterEpoch(),
                new Dependencies(0, 0, 0, 0, 0, 0),
                false,
                oldBackup.retentionCleared(),
                oldBackup.legalHoldActive(),
                oldBackup.correctProviderDeletionScopeVerified(),
                oldBackup.unresolvedMigrationFailures(),
                oldBackup.securityIncidentOpen(),
                oldBackup.objectOwnerApproved(),
                oldBackup.securityApproved(),
                oldBackup.keyCustodianApproved(),
                oldBackup.effectiveAccessReviewed());
        System.out.println(
                "Missing restore proof: "
                        + review(noRestoreEvidence, clock).verdict());

        // Case 3: simulated gates pass.
        Evidence candidate = withDependencies(
                oldBackup, new Dependencies(0, 0, 0, 0, 0, 0));
        Decision ready = review(candidate, clock);
        System.out.println("Candidate: " + ready.verdict());
        System.out.println("No blockers: "
                + ready.blockers().isEmpty());
    }
}
```

### 19.2. Expected Logical Output

```text
Old backup: BLOCK
Reasons: [backupReferences: 12 dependencies remain]
Missing restore proof: BLOCK
Candidate: READY_FOR_HUMAN_REVIEW
No blockers: true
```

**Important:** This reflects *simulated demo inputs*, never certifying any live production key for deletion. `READY_FOR_HUMAN_REVIEW` means only that basic demo checks passed; teams must still **verify underlying evidence, provider semantics, and run final pre-execution checks**.

### 19.3. Limits Preventing Using This Demo as Destructive Automation

- `Evidence` takes plain booleans any caller could fake; production needs **signed/attested evidence** from trusted sources with explicit scope, owner, timestamp, and freshness.
- Sources can remain **incomplete** even when counters read 0; prove scan coverage across accounts, regions, and lineage.
- The 24-hour window is **purely illustrative**, not a universal standard.
- `observedWriterEpoch` alone does not prove CronJobs, offline nodes, or batch writers are fenced.
- Does not inspect real KMS/HSM policies, material versions, vendor deletion states, replicas, or imported copies.
- Omits legal systems, identity/SoD validation, signature verification, tamper-evident audits, and evidence expiration.
- Omits dedicated **signing/HMAC/PKI** semantics; flags assume upstream policy coordination.
- Lacks transaction locks / TOCTOU guards at execution; **re-evaluate right before any destructive API call**.
- Contains no calls to `ScheduleKeyDeletion`, `DeleteKey`, or HSM destruction. **Never wire destructive APIs into this demo for production.**

### 19.4. Scaling the Design to Production Architecture

In production, replace raw booleans with attested **evidence objects** holding `sourceId`, `snapshotEpoch`, `observedAt`, `signature/attestation`, and `scope`. Separate inventory collectors from the **policy engine**, and feed approved decisions into an independent **approval workflow** executing destruction against pinned key IDs and expected states.

### 19.5. Never Make a Review Table the Sole Source of Truth

Storing `destroyEligible=true` in a DB while letting operators invoke KMS delete manually invites bypasses and stale checks. Execution workflows must re-validate **effective provider states, active legal holds, and last-second dependencies**, strictly guarded by a **least-privileged deletion role**.

## 20. Policy-as-Code: Destruction Intent Must Pin Material and Retention

An illustrative **declarative policy**:

```yaml
# Illustrative YAML, NOT real provider/KMS policy syntax.
schemaVersion: 1
policyId: "prod-orders-kek-destruction-v3"

keyIdentity:
  environment: "production"
  ownerService: "orders-service"
  keyPurpose: "DATA_KEY_WRAP"
  logicalKeyId: "orders-kek"
  immutableKeyRef: "kms://production/orders/kek-2024-v1"
  materialVersion: "provider-verified-v1"
  providerVersionDeletionSupported: "REQUIRES_VERIFICATION"

cryptoperiod:
  allowNewWrap: false
  stopNewUseEvidenceRequired: true
  legacyUnwrapAllowedUntilDependenciesCleared: true

dependencySources:
  - "live-database-index"
  - "versioned-object-storage"
  - "message-queues-and-replay"
  - "backup-catalog-and-snapshots"
  - "archive-and-legal-hold-register"
  - "multi-region-dr-inventory"
  - "client-and-batch-deployment-inventory"

gates:
  requireWriterFence: true
  requirePolicyEpochMatch: true
  requireZeroKnownDependencies: true
  rejectUnknownCounts: true
  requireMigrationReadback: true
  requireHistoricalRestoreDrill: true
  requireRetentionClearance: true
  rejectActiveLegalHold: true
  requireProviderDeletionScopeReview: true
  requireFreshEvidenceAtExecution: true
  rejectOpenSecurityIncidentWithoutIncidentApproval: true

approvals:
  - "data-owner"
  - "key-custodian"
  - "security-approver"
  - "compliance-if-applicable"
  requireSeparationOfDuties: true
  requireChangeTicket: true

execution:
  allowAutomaticDestruction: false
  requestAction: "PROVIDER_SPECIFIC_PENDING_DELETION"
  verifyEffectiveDestruction: true
  auditKeyMaterial: false
  auditFields:
    - "immutableKeyRef"
    - "materialVersion"
    - "keyPurpose"
    - "policyEpoch"
    - "inventoryEvidenceIds"
    - "approverIdentities"
    - "changeTicket"
    - "providerOperationId"
    - "effectiveState"
```

### 20.1. Why Policies Must Specify `keyPurpose`

Deletion prerequisites for a **DEK-wrapping KEK** differ sharply from **private signing keys** or **HMAC secrets**. Attach purpose-specific **dependency adapters**:

- `DATA_KEY_WRAP` → wrapped DEKs, backups/archives/DR, KMS Unwrap rights.
- `DATA_ENCRYPT` → data ciphertexts, DEK versions/nonce histories, retention.
- `SIGN` → signed artifacts, pending signing jobs, certificate/public verifier continuity.
- `MAC` → producer cutover, verifier grace periods, replay risk, historical verification.
- `KEY_AGREEMENT/KEM` → recipient envelopes, private decapsulation keys, offline packages.
- `DERIVE` → child keys, salts/contexts/versions, inability to re-derive without root.

### 20.2. YAML Declares Intent, Not Proof

Lines like `requireZeroKnownDependencies: true` or `requireWriterFence: true` **prove nothing by themselves**. Back them with real connectors and signed attestations checking completeness and freshness into an evidence bundle.

### 20.3. Keep Raw Keys Out of Audits

Setting `auditKeyMaterial: false` states intent without automatically blocking debug loggers. Verify runtime logging, crash dumps, CI artifacts, and audit access controls.

## 21. Pre-Destruction Test Matrix

Before deleting live keys, exercise workflows with **test keys and synthetic records**, then inspect production controls per policy. Every uncertain condition must **BLOCK**.

| Scenario | Expected verdict |
| --- | --- |
| Key still ACTIVE for new Encrypt/Wrap | **BLOCK** |
| Alias points to v2 while v1 writers survive | **BLOCK** |
| Stale writer epoch and undrained queues | **BLOCK** |
| Live DB reads zero while object store retains v1 | **BLOCK** |
| Live DB zero while immutable backups carry v1 wrapped DEKs | **BLOCK** |
| Backups passed retention while legal hold remains active | **BLOCK** |
| Restore drill omitted or failed | **BLOCK** |
| Material version unknown; only current alias tracked | **BLOCK** |
| Provider deletes entire logical key while inventory checked only v1 | **BLOCK** |
| Migration shows unresolved CAS conflicts or partial commits | **BLOCK** |
| Key served both signing and encryption; inventory scanned Wrap only | **BLOCK** |
| Key logs silent for 90 days while quarterly job remains unchecked | **BLOCK** |
| IAM key-delete role carries unapproved wildcards | **BLOCK** |
| DR regions or replicated HSM partitions unverified | **BLOCK** |
| Any inventory source returns UNKNOWN or incomplete | **BLOCK** |
| Inventory snapshot stale past policy threshold | **BLOCK** |
| Two approvals come from one person violating SoD | **BLOCK** |
| Key compromise under active inquiry; routine plan stale | **BLOCK / incident-specific review** |
| Zero dependencies, fenced writers, verified DR, full sign-offs | **READY_FOR_HUMAN_REVIEW**, never auto-delete |
| Provider accepted scheduled deletion, waiting period active | **PENDING**, never mark DESTROYED |
| Pending deletion canceled under approved flow | **CANCELED**, re-verify policy and key state |
| Provider confirms effective destruction with valid evidence | Mark **DESTROYED_VERIFIED** per attestation capability |

### 21.1. Negative Tests Count More Than Happy Paths

Watching a test key delete cleanly proves little for production. Deliberately inject:

- A forgotten encrypted fixture inside archives.
- A **delayed write** firing under key v1 post-cutover.
- A logical key holding multiple material generations.
- A legal hold added **after approval yet before execution**.
- An alias repointed between inventory scan and deletion request.
- Direct IAM access bypassing application gateways.
- Backup restores requiring KEK v1 availability.

The gate must **catch, halt, and log blockers**, never silently rewriting metadata or loosening access just to pass.

### 21.2. Testing Cancellation Is Not Testing Undelete of Destroyed Material

Some vendors let you **cancel pending deletion** during a grace window. That does not mean genuinely destroyed keys have an "undo" button. Separate:

- Rolling back **policies or aliases**.
- Re-enabling a `Disabled` key (when safe and permitted).
- Canceling **scheduled deletion** while pending.
- **Impossibility of recovering** truly destroyed material absent approved key backups.

### 21.3. Post-Destruction Verification

Verify post-conditions using vendor features:

- Exact immutable `keyRef`/material scope affected.
- Provider reports **effective destruction**, not merely "request accepted."
- Safe **canary probes** confirm the old key fails cleanly—never hammer production records blindly.
- Active versions and valid recovery paths remain **unaffected**.
- Persist tombstones, provider operation IDs, approvals, timestamps, and incident links.

Never export raw key bytes pre- or post-destruction as proof. HSMs may issue **ceremony attestations/logs** under separate governance.

## 22. Case Study A: Order System KEK-v1 and 90-Day Backups

An order platform encrypts millions of records using **per-object DEKs** wrapped by KMS KEK-v1. On April 1, new writes cut over to KEK-v2 and ops starts rewrapping live DB rows.

### 22.1. When Migration Reports "100%"

```text
Live database:
  wrappedDEK under KEK-v1 = 0
  wrappedDEK under KEK-v2 = 2,600,000

Other storage:
  backup-2026-03-15 = wrapped DEKs under KEK-v1
  backup-2026-03-31 = wrapped DEKs under KEK-v1
  DR replica snapshot = unknown last sync state
```

The live DB dashboard prints **0 old-key records**, which holds true for **one inventory slice only**. Destroying v1 now permanently breaks `backup-2026-03-15` and uncertain DR snapshots.

### 22.2. Wrong Approach

An operator assumes "rotation done means delete old keys" and schedules v1 deletion without checking backups/DR. One month later, an outage demands historical restore, returning **`KEY_VERSION_UNAVAILABLE`**. Once material permanently vanishes, zero valid paths exist to unwrap DEK-v1.

### 22.3. Safe Approach

1. Mark v1 **`RETIRED_NEW_USE`**, blocking new DEK wraps.
2. Verify writer epochs, queues, and batch jobs cannot mint v1 wrapped DEKs.
3. Inventory backups, snapshots, actual retention dates, and legal holds.
4. Decide to **keep v1 for legacy restores** until backups age out or migrate cleanly.
5. Rehearse restoring an old backup, testing **actual decryption**, not just DB mounts.
6. Verify DR region keys and IAM policies at recovery targets.
7. Reconcile remaining dependencies and any migration errors.
8. Approve destruction only with a complete evidence bundle targeting the exact key version.

### 22.4. What Constitutes Completion?

Not "100% live rows rewrapped," but rather:

- Writers using v1 fenced.
- Live, backup, queue, archive, and DR dependencies resolved per retention.
- Restore and active read paths tested against retained keys.
- Provider deletion scope verified.
- Owner, security, and compliance sign-offs recorded.
- Post-destruction provider state confirmed and audited.

### 22.5. Handling Immutable Backups

Where backups prohibit in-place edits, either **retain v1 until backup retention expires** or execute a controlled **restore/re-encrypt/resnapshot** if cost and policy justify it. Never hack opaque KMS blobs to fake `keyRef=v2`.

## 23. Case Study B: Leaked Private Signing Key Alongside Long-Term Contract Archives

An e-contract signing service uses private key v1. Security spots anomalous signing activity under a service principal and suspects key usage compromise. The company still holds thousands of **legitimate contracts signed before the incident**.

### 23.1. Common Misconception

"Destroy v1 immediately and delete its public keys/certificates too—that way nobody can verify forged signatures."

Why that fails on multiple fronts:

- If attackers copied raw private key v1, deleting KMS copies does not erase theirs.
- If attackers abused the Sign API only, responders still must audit **which signatures were issued**.
- Deleting public verification keys renders **legitimate historical contracts unverifiable**.
- Revocation/trusted-timestamp rules govern how pre- vs. post-compromise signatures evaluate.

### 23.2. Proper Response Plan

1. **Contain:** revoke grants/credentials, block new signing under v1, isolate compromised principals.
2. Inventory signed artifacts, signing requests, issued certs, KMS/HSM Sign logs, and trusted timestamps.
3. Mint key v2 and distribute trust/public keys per protocol.
4. Per PKI scheme, **revoke v1 certificates/trust** appropriately—never conflate trust revocation with destroying private keys.
5. Retain public verification keys, certificate chains, revocation records, and timestamps to evaluate legacy signatures.
6. Determine when private v1 has zero legitimate signing needs and can be destroyed **with authorization**.
7. Record evidence of suspect signatures, compromise windows, and notification obligations.

### 23.3. Contrasting Destruction Decisions: Private vs. Public

| Artifact | Decision |
| --- | --- |
| **Private key v1** | Stop signing rapidly; destroy after incident/evidence/owner reviews once valid signing ends |
| **Public key / cert v1** | Retain in trust/verification archives as needed; never wipe automatically alongside private key |
| **Revocation / timestamp evidence** | Retain per policy to judge signatures across time windows |
| **Pending unsigned jobs** | Route to v2 or cancel/re-approve; never sign under v1 |
| **KMS audits / signature inventories** | Preserve with strict access control; zero private key bytes |

**Takeaway:** Private-key destruction cannot rely on age alone; understand **Sign/Verify purposes, trust semantics, incident boundaries, and record retention**.

## 24. Runbook for Deciding and Executing Old-Key Destruction

This **multi-phase governance workflow** must adapt concrete KMS/HSM APIs and wait durations to each provider, key type, and risk policy. Never convert it into an unattended auto-delete script.

### Phase A — Register Exact Key and Destruction Scope

1. Confirm **immutable key resource ID** and **material version** (if supported).
2. Document provider, account/project, region, HSM partition, algorithm, and purpose.
3. Distinguish **manual separate-resource rotation** from **provider-managed material rotation** within one logical key.
4. Record owner, custodian, services, environments, tenants, and key hierarchy.
5. Clarify whether the planned action is **disable, grant revoke, schedule deletion, destroy material, or destroy logical key**.
6. Verify precisely which key material versions the vendor call affects.

**Gate A:** If key/version identity or vendor API blast radius is unclear, **BLOCK**.

### Phase B — Block All New-Use of Old Keys

7. Transition key to logical state **`RETIRED_NEW_USE`** per policy.
8. Point write selectors/aliases for writers to **explicit new `keyRef`s**.
9. Update IAM/broker policies blocking new `Encrypt/Wrap/Sign` where providers allow without breaking legacy reads.
10. Drain or update workers, CronJobs, queues, delayed jobs, and sidecars holding old references.
11. Record the **cutover epoch**, check effective grants, and watch key telemetry post-cutover.
12. For hard cutovers, configure stale writers to **fail closed** rather than falling back to v1.

**Gate B:** If any uncontrolled path can mint ciphertexts or signatures under v1, **BLOCK**.

### Phase C — Locate and Resolve Every Dependency

13. Scan live DBs and object stores by immutable `keyRef`/material version, not alias alone.
14. Inventory backups/snapshots, archives, DR regions, replay queues, delayed workflows, and offline recipients.
15. For KEKs, count **wrapped DEKs still needing Unwrap**; for DEKs, count ciphertexts relying on them.
16. For signing/HMAC/KEM keys, run **purpose-specific checks** covering verifiers, trust archives, and recipient packages.
17. Cross-check retention rules, legal holds, contracts, inquiries, and data-owner policies.
18. Choose **rewrap, re-encrypt, archive/migrate, await retention expiry, or intentional deletion** per dependency.
19. Record failures and unknown counts explicitly without turning `UNKNOWN` into zero.

**Gate C:** If any obligated dependency persists or inventory lacks complete coverage, **BLOCK**.

### Phase D — Verified Migration

20. Provision new keys/material and purpose-scoped grants without exporting raw KEKs illicitly.
21. Rewrap DEKs or re-encrypt data per threat model using idempotency, CAS, and transactions.
22. Read back records checking **AEAD tags, AAD, nonces, and key references**.
23. Resolve all failed items, partial commits, and stale writes rather than trusting job success counters.
24. Restore historical snapshots/backups via the new path inside approved DR staging.
25. Run negative tests confirming unauthorized principals and unrelated tenants/objects still deny.
26. Reconcile inventories across **all sources and regions**, saving snapshot evidence + epoch.

**Gate D:** If required retained records cannot Decrypt/Verify/restore per policy, **BLOCK**.

### Phase E — Independent Review and Sign-Off

27. Assemble the evidence bundle: inventories, writer fences, migration results, restore drills, retention/legal clearance, vendor semantics.
28. Confirm no active incident/investigation invalidates the current plan.
29. Data owners, key custodians, Security, and Compliance (as required) sign off on the **exact `keyRef`/version**.
30. Verify approval validity: expiry windows, scopes, SoD, change tickets, and pending-cancel plans.
31. Re-verify **live state immediately before execution** to defeat TOCTOU, late legal holds, or fresh writes.

**Gate E:** If approvals, freshness, or scope fail validation, **BLOCK**.

### Phase F — Destruction Request and Pending State

32. Grant execution only to a JIT, least-privileged role—never an everyday application identity.
33. Execute the vendor-specific API **only after Gates A–E pass**, targeting pinned key IDs.
34. Log vendor operation ID, action type, and **`REQUESTED/PENDING`** state—never mark `DESTROYED` early.
35. Monitor waiting periods or HSM ceremonies per contract; permit cancellation **only when authorized and justified**.
36. Block accidental alias/grant re-bindings as key states transition.

**Gate F:** Until the provider confirms effective destruction, status remains **`PENDING`**, never `DONE`.

### Phase G — Verification, Tombstone, and Post-Check

37. Confirm **effective destroyed state** or vendor/HSM destruction attestation.
38. Run a **safe canary check** confirming old keys reject calls—never bulk-probe live prod payloads.
39. Confirm sibling versions and active recovery paths stayed **unharmed**.
40. Close the change ticket with audit evidence and create an immutable tombstone for the destroyed key resource.
41. Update inventories/trust records while **preserving historical key ID, owner, and purpose metadata**.
42. Audit post-change IAM/grants, dashboards, alerts, runbooks, and lessons learned.

**Gate G:** Mark **`DESTROYED_VERIFIED`** solely upon scoped proof of effective destruction.

### 24.1. Monitoring State Machine

```text
RETIRED_NEW_USE
  -> DEPENDENCY_REVIEW
  -> MIGRATION_PENDING (if needed)
  -> REVIEW_READY
  -> APPROVED_FOR_REQUEST
  -> DELETION_REQUESTED
  -> PROVIDER_PENDING
  -> DESTROYED_VERIFIED

Any step:
  BLOCKED (unknown dependencies, restore failure, legal hold...)
  INCIDENT_REVIEW (compromise/unauthorized access)

Provider pending:
  CANCELED / RETURN_TO_REVIEW if vendor supports and authorized
```

Never set `status: DESTROYED` when workflows have only reached `REQUESTED`.

### 24.2. What Counts as a Real Blocker?

No tool may "auto-clear blockers" by:

- Disabling legal-hold checks.
- Purging backups prior to retention just to hit zero.
- Overwriting `keyRef` metadata without rewrapping.
- Granting wildcard Decrypt to force restore tests green.
- Coercing `UNKNOWN` counts to 0.
- Deleting public verification keys/certs merely to "tidy inventories."

Every blocker requires an **owner, remediation plan, evidence, and review deadline**.

## 25. Anti-Patterns When Determining Destruction Timing

| Anti-pattern | Why it fails | Proper practice |
| --- | --- | --- |
| "Key hit 90 days old, delete it" | Age says nothing about remaining ciphertexts/dependencies | Risk-based cryptoperiods + dependency gates |
| Point `current` alias to v2, then destroy v1 | Old wrapped DEKs do not auto-migrate | Rewrap/re-encrypt, verify, scan backups |
| Count only live DB wrapped DEKs | Archives/DR/snapshots keep older keyRefs | Full-lifecycle dependency graphs |
| Mark migration SUCCESS on KMS Wrap HTTP 200 | DB commit or readbacks may fail | Atomic CAS updates + cryptographic verification |
| Stale pods keep encrypting under v1 past retirement | New dependencies appear after scans | Writer fencing, policy epochs, monitoring |
| Trust quiet KMS logs alone | Cached/offline usage emits zero KMS calls | Scan consumers, jobs, records, app telemetry |
| Destroy shared KEK to crypto-erase one record | Breaks all sibling tenants/records sharing that KEK | Per-object DEKs / scoped erasure per policy |
| Rewrap leaked DEK and declare compromise solved | Raw DEK copy stays exposed | Replace DEK and re-encrypt where needed |
| Destroy keys immediately to hide incidents pre-forensics | Destroys evidence and recovery paths | Containment + authorized evidence preservation |
| Equate vendor `DisableKey` with Decrypt-only | May block legacy reads too | Verify vendor semantics; isolate new-use via routing/policy |
| Delete logical KMS key thinking only v1 drops | May wipe every generation under that key | Verify exact provider deletion scope |
| Delete public verification archives alongside private signing keys | Breaks historical verification | Separate private destruction from public/cert/timestamp retention |
| Use JWT token expiry to retire every signing key | Offline artifacts and archives outlast tokens | Purpose-specific verifier inventories |
| Keep HMAC v1 infinitely just in case | Shared secret extends forgery exposure | Bounded grace windows + separate proof records |
| Treat imported key `createdAt` as generation time | Key material could be years older | Track material provenance or `UNKNOWN` |
| Delete in region A and claim all copies vanished | DR, HSM backups, and imported copies persist | Track custody/replicas and vendor assurances |
| Destroy keys under active legal hold | Violates preservation duties and breaks reads | Mandatory legal hold clearance |
| Backup restore drill checks only DB mount | Encrypted rows may fail decryption | Decrypt/verify legacy test fixtures |
| Stash raw KEK backups in unguarded files | Creates severe key leakage exposure | HSM-backed/approved recovery custody |
| Same admin scans, approves, destroys, and edits audits | Easy error concealment or sabotage | Separation of duties, JIT, dual control |
| Declare DESTROYED on Delete HTTP 200 | Provider may sit in pending deletion | Verify effective vendor destruction state |
| Delete entire key registry row after destruction | Loses provenance and risks key-ID reuse | Retain immutable tombstones and audits |
| Retry failed delete APIs indefinitely | Risks acting out of scope or post-expiry | Idempotent, bounded retries with reconciliation |
| Convert `UNKNOWN` dependency count to 0 | Unsafe premature destruction | Fail closed and investigate coverage |
| Purge audit logs to "minimize footprint" | Destroys chain of custody and evidence | Protect metadata logs; exclude raw secrets |
| Destroy misused key to avoid investigation | May hold derived/signed dependencies | Full-purpose inventory and incident review |
| Force one deletion policy across all key classes | Signing, MAC, KEK, and DEK lifecycles differ | Purpose-specific policies |
| Mark `delete eligible` once without pre-execution recheck | TOCTOU and stale approvals | Re-evaluate immediately prior to execution |
| Claim "crypto-erased" after sharing plaintext with partners | External copies survive untouched | Restrict claims strictly to proven custody boundaries |

## 26. Pre-Destruction Checklist

**A. Identity and Semantics**

- [ ] Recorded exact **immutable `keyRef`, material version, logical key ID, provider/account/region**.
- [ ] Verified exact provider call: revoke, disable, schedule deletion, destroy material, or destroy logical key.
- [ ] Verified auto-rotation vs. separate resources and exact per-generation deletion scope.
- [ ] Classified exact key purpose: DEK, KEK, Sign, Verify, HMAC, KEM, KDF root, backup/DR.
- [ ] Checked true provenance (`createdAt`/`importedAt`/material generation) without false assumptions.

**B. Originator-Use / New-Use**

- [ ] Key stopped performing new Encrypt/Wrap/Sign per policy.
- [ ] Writer fences / policy epochs cover all services, CronJobs, batches, queues, and sidecars.
- [ ] Zero legacy writers can fall back to key v1.
- [ ] KMS/broker effective IAM operations and grants audited.
- [ ] All newly persisted records show approved active key references.

**C. Full-Storage Dependencies**

- [ ] Zero wrapped DEKs or ciphertexts in live DBs and object stores rely on v1.
- [ ] Inventoried historical object versions, snapshots, and archives.
- [ ] Retained backups migrated cleanly or old keys legitimately held until expiry.
- [ ] DR/multi-region key materials, replicas, and permissions reconciled.
- [ ] Queues, delayed workflows, and replay streams emit zero new v1 artifacts.
- [ ] Offline recipients, partner packages, and derived keys assessed.
- [ ] KDF descendants, HMAC verifiers, and signing records checked per purpose.
- [ ] Zero `UNKNOWN`/incomplete inventories—or backed by an authorized **documented risk exception** rather than assuming zero.

**D. Data Migration and Recovery**

- [ ] Rewraps/re-encrypts ran real cryptography rather than hollow metadata edits.
- [ ] Wrapped DEKs, `keyRef`, AAD, and versions committed atomically via transactions/CAS.
- [ ] AEAD tag verification and readback correctness checks pass per test strategy.
- [ ] Migration errors, retries, stale writers, and CAS conflicts resolved cleanly.
- [ ] Historical backup restore drills cleanly Decrypt/Verify retained data.
- [ ] Data classification, tenant boundaries, and effective ACLs at DR stay tightly scoped.

**E. Permissions, Retention, and Approvals**

- [ ] Data owners signed off on retention and read/verify duties.
- [ ] Legal holds, compliance mandates, and contracts cleared per policy.
- [ ] Open incidents and compromise exposures resolved under incident workflows.
- [ ] Key custodians and Security verified key identities and custody.
- [ ] SoD, dual control, and JIT enforced—never using everyday app roles for deletion.
- [ ] Approvals pinpoint exact key/version/scope and remain unexpired.
- [ ] Evidence snapshots stay fresh between review and execution.

**F. Execution and Verification**

- [ ] Destruction API or HSM ceremony matches vendor docs for target key/version.
- [ ] Pending/cancellation steps handled per vendor rules; no false rollback promises post-destruction.
- [ ] `Requested`, `Pending`, and `Destroyed` stay **distinct states** in inventory.
- [ ] Effective vendor destruction verified with saved audit operation IDs.
- [ ] Active sibling keys/versions and valid restores unaffected.
- [ ] Key tombstones, evidence bundles, and post-change records stored safely.
- [ ] Zero raw keys or plaintexts leaked into logs, bundles, or tickets.

## 27. Self-Check Questions

**1. Why can't an old key be destroyed the moment its new-use cryptoperiod expires?**  
It may still be needed for **recipient-use / legacy Decrypt, Unwrap, or Verify** across records and signatures still under retention. Always verify dependencies rather than relying solely on expiration dates.

**2. How do retire, disable, and destroy differ?**  
Retiring normally stops new-creation purposes; disabling blocks operations per vendor state semantics; destroying permanently eliminates material/usability via verified workflows. They are **not synonymous**.

**3. Can the date an alias moves to KEK-v2 serve as the deletion date for v1?**  
No. Aliases merely redirect new writes; older wrapped DEKs remain tied to KEK-v1 until migrated.

**4. Once every live DB record rewraps, can KEK-v1 be destroyed safely?**  
Not necessarily. Backups, snapshots, archives, queues, offline exports, and DR replicas may still depend on v1.

**5. Why avoid trusting `kmsDecryptLastSeen` alone?**  
Apps may cache DEKs, quarterly jobs may not have executed yet, backups sit dormant, or external copies bypass local KMS logs.

**6. Does verifying an old signed document require keeping the private signing key?**  
Typically **no**; asymmetric verification uses the **public key** plus trust/timestamp/revocation evidence. Retire/destroy private signing keys when signing ends while keeping public verification records per policy.

**7. If private signing key v1 leaks, does deleting it in KMS stop forged signatures?**  
No. Attackers may hold copied raw keys or pre-forged signatures. Run containment, certificate/trust revocation, timestamp reviews, and incident forensics.

**8. Can old HMAC secrets be deleted immediately when producers switch to the new key?**  
Not always. Verifiers may need a bounded **grace window** or support for queued messages. Yet retaining shared secrets too long prolongs forgery risk—govern strictly by protocol and policy.

**9. Do public/private JWT keys and HMAC JWT keys follow identical destruction rules?**  
No. Asymmetric JWTs retain non-secret public verification keys for tokens/archives, whereas HMAC verifiers hold shared secrets capable of minting MACs, altering retention and compromise handling.

**10. If only backups still carry wrapped DEK-v1 while the live DB runs v3, can v1 be destroyed?**  
Only once those backups age past retention, or after migrating and restore-testing backups with all other gates clear. While backups still require v1 recovery, **no**.

**11. How does rewrapping a DEK differ from re-encrypting data?**  
Rewrap shifts only the KEK wrapper around the same DEK while keeping data ciphertexts intact; re-encrypt generates fresh DEKs, nonces, tags, and ciphertexts.

**12. Does rewrapping solve a leaked DEK?**  
No. Rewrapping the same raw key fails to invalidate copied bytes. Mint new DEKs, re-encrypt data, and run exposure reviews.

**13. If raw KEK-v1 leaked, does deleting v1 in KMS block attackers from opening old data?**  
No, if adversaries hold raw KEK plus wrapped DEKs/ciphertexts. Deleting KMS entries leaves external copies intact.

**14. Since KMS keys are non-exportable, can you ignore checking for Decrypt abuse?**  
No. Compromised principals holding `Unwrap/Decrypt` turn KMS into a **decryption oracle**, harvesting DEKs or payloads via APIs without extracting raw KEK bytes.

**15. Why enforce writer fencing before declaring "zero dependencies"?**  
Otherwise a lagging producer can mint fresh v1 ciphertexts right after the scan completes, causing a race before destruction.

**16. How do expected epochs and CAS assist rotation and pre-destruction cleanup?**  
They block stale writes and prevent workers from overwriting newer revisions with outdated snapshots.

**17. When historical decryption encounters unknown key versions, should readers try v3, v2, then v1 sequentially?**  
No. Resolve trusted **immutable `keyRef`/material versions or provider ciphertext formats**; sequential guessing masks bugs and invites oracle risks.

**18. What does "zero dependencies" mean if one inventory collector reports `UNKNOWN`?**  
Zero cannot be certified. `UNKNOWN`/incomplete sources act as hard blockers unless escalated through formal authorized risk exceptions—never zeroed out manually.

**19. Why do provider-managed logical keys with auto-rotation need extra checks before deletion?**  
Because **multiple material generations share one logical key**; deleting that resource can erase decryption for all generations rather than just one "old version."

**20. Does KMS `DisableKey` always permit legacy decryption?**  
No. Vendors routinely block both new Encrypt and old Decrypt when disabled; verify exact APIs and enforce retired-new-use through policies and routing.

**21. Once a `ScheduleDeletion` call returns HTTP 200, can the inventory mark `DESTROYED`?**  
No. The key is likely **`REQUESTED/PENDING`**. Mark destroyed only after vendor/ceremony confirmation of effective destruction.

**22. How do legal holds constrain key destruction timing?**  
Where records require preservation and readability/verification, destroying needed keys breaks legal compliance. Legal clearance is mandatory.

**23. Why avoid destroying a shared KEK to crypto-erase a single record?**  
Shared KEKs shield sibling tenants/records; destroying them wipes unrelated data. Design **per-object DEKs** and purge all wrapped/raw copies cleanly.

**24. Does crypto-erasure erase plaintext files already downloaded by partners?**  
No. Destroying keys never touches already-extracted plaintext or raw DEK copies elsewhere. Scope claims explicitly around verified custody.

**25. When may RSA/KEM private decryption key v1 be destroyed?**  
Once zero retained envelopes/packages require decapsulation under private key v1—after migration or retention clearance with all gates met—never merely because public v2 launched.

**26. Is a TLS certificate private key identical to an application DEK?**  
No. TLS identity keys, ephemeral session traffic secrets, resumption keys, and app DEKs have separate purposes and lifecycles.

**27. Why run full restore drills instead of trusting backup "SUCCESS" statuses?**  
File backups restore cleanly on disk yet remain undecryptable if key material, versions, contexts, or IAM fail.

**28. An imported KMS key displays `createdAt = yesterday`. Does that prove the key material is one day old?**  
No. Imported bytes may have been generated long ago; track provenance/generation records or mark `UNKNOWN`.

**29. Who should authorize irreversible key destruction?**  
Per organizational tiers, typically data owners, key custodians, Security, and Compliance/legal enforcing **SoD, pinned key IDs/versions, and evidence**—never everyday app workloads.

**30. What is the single most critical prerequisite before destroying an old key?**  
**Zero remaining valid needs or active writers able to create new dependencies on that material, proven read/verify/restore continuity across everything still retained, and properly scoped, approved, re-verified destructive execution.**

## 28. Quick Glossary and Conclusion

| Term | Meaning |
| --- | --- |
| **Cryptoperiod** | Time span permitting key use for a defined purpose per policy |
| **Originator-use period** | Window for creating new ciphertexts, wraps, MACs, or signatures |
| **Recipient-use period** | Window for opening/verifying previously protected artifacts |
| **Key rotation** | Planned shift of new-use operations onto fresh material/versions |
| **Retirement** | Ceasing one or more key usages while potentially allowing legacy reads |
| **Disable / Suspend** | Halting cryptographic usage via provider/key policies |
| **Revocation** | Withdrawing privileges, trust, or grants (may preserve material) |
| **Key destruction** | Permanently erasing key material or usability via verified workflows |
| **Schedule deletion** | Entering a vendor-enforced pending destruction window |
| **KEK** | Key-encryption key used to wrap/unwrap DEKs |
| **DEK** | Data-encryption key directly protecting payloads |
| **Envelope encryption** | Encrypting data via DEK, protecting DEK via KEK or recipient schemes |
| **Wrapped DEK** | DEK encrypted under a wrapping key |
| **Logical key / material generation** | Vendor logical key wrapper containing internal key generations |
| **Immutable key reference** | Exact key/version identifier independent of mutable current aliases |
| **AAD** | Additional authenticated data bound into AEAD ciphertexts |
| **Rewrap** | Re-encrypting the identical DEK under a fresh KEK where permitted |
| **Re-encrypt** | Decrypting and encrypting payload data anew, typically with a new DEK/nonce/tag |
| **Writer fencing** | Blocking stale producers from writing under retired keys |
| **Policy epoch** | Monotonic key-use state version preventing stale writes |
| **CAS** | Compare-and-swap predicated on expected revisions to defeat lost updates |
| **Dependency graph** | Chain linking key → DEK → ciphertext → backups/consumers |
| **Legal hold** | Legal preservation order blocking destruction |
| **Restore drill** | Real end-to-end recovery testing historical decryption/verification |
| **Crypto-erasure** | Rendering ciphertexts practically unreadable by erasing keys under verified copy assumptions |
| **KMS / HSM** | Services or hardware protecting key material and running operations |
| **Non-exportable** | Material confined inside provider/hardware boundaries |
| **Decryption oracle** | Abusing Decrypt permissions to unlock unauthorized ciphertexts |
| **SoD** | Separation of Duties splitting decision authority from execution |
| **Evidence bundle** | Auditable package documenting dependencies, approvals, vendor states, and recovery |
| **Tombstone** | Persistent metadata record of a destroyed key containing zero raw material |

**Determining when to destroy an old key must never rely solely on key age, alias switch dates, or live-DB rewrap percentages.** Ending the new-use cryptoperiod means **halting new cryptographic creation** under that key; recipient-use frequently extends further due to existing ciphertexts, wrapped DEKs, signatures, backups, archives, legal holds, and recovery duties. Only when **zero valid dependencies survive, stale writers are fenced, exact material deletion scope is verified, restore/verification drills pass, and independent approvals finalize** should a key proceed to destruction review.

In envelope encryption, manage **KEK → wrapped DEK → DEK → ciphertext** accurately, separating **same-DEK rewrap** from **new-DEK re-encryption**. For digital signatures, preserve public verification/trust records long past private signing key retirement. For HMAC/JWTs, align verifier grace windows, token lifetimes, and replay risk. For provider auto-rotation, inspect whether deletion wipes the **entire logical key or single material generations**—never guess.

After a compromise, **deleting keys in KMS fails to eliminate attacker-held raw keys or plaintexts**, and crypto-erasure reports must clarify custody assumptions and external copies. Given destruction's irreversibility, always enforce **writer fencing → dependency inventories → migration/retention clearance → restore drills → independent sign-offs → scoped vendor deletion → effective-state verification**, logging zero raw secrets. **Safe destruction proves both reduced security exposure and unbroken readability across every dataset the organization remains bound to preserve.**
