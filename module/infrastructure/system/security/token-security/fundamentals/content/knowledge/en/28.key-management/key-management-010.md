# Key backup and recovery

## 1. Why backing up cryptographic keys is harder than backing up databases

Within the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson focuses on **key backup and recovery**: preserving the ability to sign, verify, encrypt, and decrypt tokens across hardware failures, infrastructure outages, or operational incidents **without proliferating stealable copies of secrets**.

Example: A shop's Authorization Server (AS) uses private key **K1** to sign JWT access tokens; Resource Servers (RS) fetch the public key from JWKS to validate tokens. One day, the region hosting the signing service goes down.

~~~text
Authorization Server (region A) ----[KMS Sign K1]----> JWT access token
              |
              +----[JWKS: public K1]----> Orders API / Billing API

Region A fails:
    Need to issue new tokens in region B.
    Need to preserve verification of valid existing tokens.
    Must NOT resurrect a K1 already revoked for compromise.
    Must NOT expose backups containing plaintext private keys to broad audiences.
~~~

If operations **lack a path to recover signing capability**, all logins and token issuance can grind to a halt. Yet writing `private-key.pem` across multiple disks, emails, and general-purpose backups **expands the attack surface**: anyone able to read a backup gains the private key, can forge tokens, and breaks the trust model.

The core principle:

> **Key backup is not duplicating secrets as widely as possible; it is engineering bounded, controlled, tested recoverability while ensuring a compromised key is never trusted again.**

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **key availability**, **key confidentiality**, **key integrity**, **key provenance**, **rotation**, and **revocation**.
2. Identify which keys need backup, which only need re-issuance, and which **cannot or should not be exported**.
3. Distinguish **public JWK**, **private signing key**, **HMAC secret**, **JWE encryption key**, **KEK/DEK**, **mTLS/DPoP client key**, and OAuth client secrets.
4. Design backups using **KMS/HSM-native backup**, key wrapping, access controls, separation of duties, dual control, and threshold approvals where appropriate.
5. Understand **RPO**, **RTO**, key registry consistency, key versions, and trust metadata.
6. Recover a region or appliance without inadvertently **resurrecting revoked keys** or **losing access to historical encrypted data**.
7. Implement illustrative Java/Spring flows for envelope encryption, signing, and recovery state.
8. Test failed restores, stolen backups, permanently deleted keys, and out-of-sync JWT/JWKS caches.

## 2. Three properties that must be protected together

Key backup must satisfy all three properties simultaneously:

| Property | Question | What goes wrong if violated |
|---|---|---|
| **Confidentiality** | Who can read or use the key material, including via backups? | Attackers can forge tokens or decrypt confidential data |
| **Integrity / provenance** | Does the restored key match the exact expected key/version, purpose, issuer, and trusted source? | System may accept rogue, stale, or cross-issuer keys |
| **Availability / recoverability** | When a KMS/HSM/region fails, can the service recover within target objectives? | Token issuance, logins, decryption, or business workflows halt |

**There is no availability at any price.** If private signing key K1 leaked, restoring it from backup and continuing to sign with K1 just to "avoid downtime" is dangerous, even if it meets RTO.

### 2.1. Copying key bytes and recovering key usability are distinct

A KMS/HSM can make keys **non-exportable**. In that model:

- Applications **never see private key bytes**, calling only KMS `Sign`/`Decrypt`.
- Recovery may rely on **native HSM cluster replication/backup**, restoring key handles, re-importing key material per policy, or **failing over to a new key**.
- Backups may contain **wrapped key material** decryptable only inside a controlled HSM/vault, never plaintext PEM files.
- A DR region may use a **key replica** or a separate regional key depending on provider capabilities; exact behavior must be verified per provider.

By contrast, an **HMAC secret** or software private key may live as bytes in a secret manager, demanding tighter control over copies.

### 2.2. Backup is not the same as replication

| Mechanism | Purpose | Limitation |
|---|---|---|
| **HA replication** | Keep service running when a node fails | Accidental deletion or compromise can replicate across nodes |
| **Versioned backup** | Restore state from before an operational error | Older snapshots may lack newer revocations |
| **Offline/immutable backup** | Defend against mass tampering/deletion and ransomware | Exposed secret backups still cause compromise |
| **HSM/KMS-native recovery** | Restore key usability under provider policy | Depends on key origin, exportability, and provider limits |
| **Key rotation** | Shift active operations to a new key | Does not automatically unlock ciphertext encrypted under old keys |
| **Key revocation/distrust** | Stop accepting untrusted keys | Can reject older valid JWTs; not a restore operation |

Replication does not replace versioned/immutable backups; backups do not replace HA for short RTO targets.

## 3. Classify keys before deciding how to back them up

### 3.1. Every "key" has different recovery requirements

| Key/secret type | Typical use | Back up or re-issue? | Consequence if lost |
|---|---|---|---|
| **AS/OP signing private key** | Sign JWT access/ID tokens | Depends on policy and ability to roll signing to a new key | Cannot keep signing with old key; existing tokens still verify via public key |
| **Public JWK/JWKS** | RS/RP token verification | Reconstructible from trusted public key/cert; registry/version backup helps | Verifiers may lose key discovery path |
| **HMAC signing secret** | HS256/cookies/MACs | Protect as a mint/forgery-capable secret | Cannot verify old MACs without recovering the secret |
| **JWE/private decryption key** | Decrypt tokens or stored data | Must preserve or re-encrypt; critical while ciphertext remains live | Encrypted data may become permanently unrecoverable |
| **KEK / wrapping key** | Wrap DEKs or private keys | Critical while dependent ciphertext still needs reading | Wrapped DEKs cannot be unwrapped |
| **DEK** | Encrypt specific data | Typically backed up wrapped, never plaintext | Corresponding ciphertext cannot be decrypted |
| **OAuth client secret** | Authenticate confidential clients | Can rotate/re-issue; requires coordinated rollout | Clients fail authentication or leaked secrets get abused |
| **Client `private_key_jwt` key** | Sign client assertions | Can generate a new keypair per client registration | Client auth breaks until AS trusts the new key |
| **DPoP holder private key** | Client proof-of-possession | Typically device-bound, **non-exportable** per platform | Client must generate new key and reauthorize/rebind tokens |
| **mTLS private key** | Client auth/token binding | Can issue new cert/key; HSM backup if mandated | Client auth fails until key/cert replacement |
| **TLS server key** | Authenticate servers | Can issue new cert/key and redeploy trust | HTTPS endpoints can suffer outages |
| **Opaque token DB reference/state** | Token lookup/introspection | Back up authoritative data/state properly | Live tokens may fail recognition; session/grant state lost |
| **Refresh token verifier/hash store** | AS refresh/rotation/family checks | Back up data + security state securely | Refresh breaks or revoked tokens risk resurrection |

**There is no rule that "every private key must be exported to a backup file."** For ephemeral or device-bound keys, **re-issuance and reauthentication** can be far safer than trying to recover old key bytes.

### 3.2. Signing vs decryption when keys are lost

**Lost signing key** without compromise: the AS can mint K2, sign new tokens with K2, and let RSs verify existing tokens via `K1_public` until expiration per **planned recovery policy**.

~~~text
K1_private lost, no compromise suspected:
    AS stops signing new tokens with K1.
    RS still holds and trusts K1_public.
    AS switches to K2.
    Valid K1 tokens continue verifying until exp.
~~~

**Lost decryption key** is fundamentally different:

~~~text
C1 = Encrypt(Kenc1, data).
Kenc1 is permanently lost.
No valid copy or key recovery path exists.

=> Data in C1 may be permanently undecryptable.
~~~

Hence, for encryption at rest, key backup/recovery is typically a **mandatory part of the data durability plan**; for short-lived JWT signing, provisioning a new signer key may be preferable.

### 3.3. Storing only the public key cannot restore signing capability

Public JWKS fields (`kty`, `n`, `e`, or EC/OKP coordinates) are verification data. They cannot reconstruct the private key:

~~~text
Public K1  -> verifies signatures.
Private K1 -> creates signatures.

Public K1 cannot "restore" Private K1 in secure algorithms.
~~~

If your organization must recover the **exact private signing key**, rely on KMS/HSM-native recovery or a properly protected key backup taken beforehand. Never portray scraping public JWKS as a complete signer backup.

## 4. Design recovery objectives around risk

### 4.1. RPO and RTO for key management

- **RPO (Recovery Point Objective):** maximum age of key registry, grant, revocation, and metadata state acceptable to lose on recovery.
- **RTO (Recovery Time Objective):** target maximum duration to restore required capabilities (token signing, verification, decryption, etc.) after an incident.

*Illustrative* internal examples, not mandatory standards:

~~~text
Issuer signing service:
    RTO = 15 minutes.
    K1 private non-exportable, using KMS with DR replication.
    If K1 unavailable, permit activating K2.

Encryption keys for transactional data:
    RPO = 0 for committed key-version mappings.
    Losing mappings -> may fail to locate keys to decrypt data.

Security revocation state:
    Zero tolerance for losing a committed K1 COMPROMISED event.
    Restore must replay security tombstones before coming online.
~~~

An RPO of "0" requires genuine architectural backing, not merely writing "0" in a runbook—such as transactionally consistent key metadata and durable replication.

### 4.2. Recovery objectives by function

| Function | Required continuity | Approach |
|---|---|---|
| **Verify already-issued JWTs** | RS needs trusted valid public keys | Trusted JWKS cache/replica + security trust state |
| **Sign new JWTs** | AS needs a valid signer | KMS failover or pre-distributed new key K2 |
| **Decrypt legacy JWE/data** | KMS needs exact decryption key version | Wrapped key backup retained for full ciphertext lifetime |
| **Refresh tokens** | AS needs consistent grant/family store | DB backups + rotation/revocation replay |
| **Client assertions/mTLS** | AS/client must stay aligned on new keys/certs | Dual-key overlap per rotation policy |
| **Incident containment** | RS must never re-trust leaked keys | Security epochs/tombstones surviving DR |

### 4.3. Identify disaster scenarios

Do not plan recovery solely for "one dead VM." Account for:

1. Loss of an AS or RS instance.
2. KMS Availability Zone or regional outage.
3. Accidental deletion of a key alias or metadata.
4. Permanent deletion of key material or completed KMS scheduled deletion window.
5. Ransomware or insider altering backups, credentials, and trust registries.
6. Compromise of a signing IAM role without key byte export.
7. Exposure of a private key inside an old backup.
8. Cross-region replication overwriting `REVOKED` with stale `ACTIVE`.
9. Restoring ciphertext backups **without restoring matching key versions**.
10. Prolonged KMS/HSM vendor or service outage.

Each scenario demands distinct recovery steps and blast-radius controls; a generic "restore the key file" runbook will fail.

## 5. Envelope encryption model: backing up ciphertext and wrapped keys

For encrypted data, a common architecture is **envelope encryption**:

~~~text
                               +-------------------+
                               | KMS/HSM: KEK K1   |
                               +---------+---------+
                                         |
                                         | Wrap DEK D1
                                         v
                                   Wrapped DEK W1

      Plaintext order record
                |
                v
   Random DEK D1 + AEAD Encrypt  ------> Ciphertext C1

 Backup artifact:
     ciphertext C1
     wrapped DEK W1
     key reference/version K1
     encryption algorithm/nonce/tag/metadata
     integrity/provenance metadata
~~~

The **DEK (Data Encryption Key)** encrypts the data. The **KEK (Key Encryption Key)** protects the DEK, typically via KMS `Encrypt/Decrypt` or `WrapKey/UnwrapKey` depending on provider capabilities.

If a backup keeps `C1 + W1` while **completely losing K1**, the data may become unreadable. If a backup stores the DEK in **plaintext**, anyone reading the backup can decrypt C1 without KMS: confidentiality collapses.

### 5.1. Data must carry versioned metadata

Illustrative backup manifest structure:

~~~json
{
  "backup_id": "backup-2026-11-23T0300Z",
  "dataset": "orders-db",
  "encryption": {
    "content_algorithm": "AES-256-GCM",
    "key_reference": "kms://orders-prod/kek/v7",
    "wrapped_dek_format": "provider-defined",
    "dek_scope": "per-object-or-batch",
    "nonce_tag_stored_with_ciphertext": true
  },
  "snapshot": {
    "database_checkpoint": "orders-log-seq-1844",
    "key_registry_checkpoint": 1057,
    "security_policy_checkpoint": 2092
  },
  "integrity": {
    "manifest_signature_reference": "backup-signing-key-v3"
  }
}
~~~

This is an illustrative internal schema, **not a backup/KMS standard**. The manifest **contains no plaintext DEK/KEK**, credentials, or secret material. `key_reference` must resolve against a trusted registry—never allow an unverified manifest to point to an arbitrary key URL.

### 5.2. Why encrypted backups must record algorithm metadata

Years later, systems may have migrated from encryption profile E1 to E2. Storing ciphertext while forgetting:

- Algorithm, cipher mode, and profile.
- Key version and wrapped DEK reference.
- Nonce/IV, authentication tag, and associated data (AAD) profile.
- Encoding, format, schema version, and encryption context.

can render recovery **incapable of decrypting data** even when the key material survives. Metadata also requires integrity/authenticity protection so attackers cannot alter key references or algorithms to cause failures or data leakage.

### 5.3. Nonces/IVs are not secret, but must be correct

In AEAD modes such as AES-GCM, nonces usually need not be secret, yet you must strictly guarantee **never reusing a nonce under the same key** across distinct encryptions. After restoring a backup, never rewind counters or nonce generators such that DEK D1 and an old nonce get reused on new writes.

A safer design uses a **fresh random DEK** per object or appropriately bounded batch, with nonces generated per crypto library standards and stored alongside ciphertext. Never roll custom AES modes or use ECB just to "simplify backups."

### 5.4. Rewrapping vs re-encryption

**Rewrapping:** the DEK stays the same; only the KEK protecting it changes.

~~~text
W1 = Wrap(KEK1, DEK1)
W2 = Wrap(KEK2, DEK1)

Ciphertext C1 = Encrypt(DEK1, data) stays unchanged.
~~~

**Re-encryption:** contents are decrypted and encrypted anew with a new DEK or algorithm.

~~~text
data = Decrypt(DEK1, C1)
C2 = Encrypt(DEK2, data)
~~~

Rewrapping is usually much cheaper than re-encrypting massive datasets, yet if **DEK1 itself leaked**, merely rewrapping DEK1 under KEK2 **does not protect data from an attacker who already holds DEK1**. In that event, re-encryption with DEK2 and exposure assessment are required.

### 5.5. Never let recovery scripts print plaintext keys to logs

Wrong:

~~~text
restore.sh:
    echo "Restored DEK = <SENSITIVE_MATERIAL>"
    print all KMS decrypt response
    write keys to world-readable temp directory
~~~

Right direction:

- Use controlled KMS/HSM/secret-manager APIs and SDKs.
- Suppress debug logging and traces capturing secret requests/responses.
- Minimize key residency time in memory when plaintext access is unavoidable.
- Restrict temporary files, core dumps, and swap appropriately.
- Access via workload identity, authorization, and auditing.
- Delete/retire unneeded key copies per policy, **without falsely claiming physical secure erasure** across cloud disks or managed backups.

## 6. KMS/HSM-native backups and restore capabilities

**Each KMS/HSM defines its own export, replication, and backup rules**; an `exportPrivateKey()` API does not exist everywhere.

### 6.1. Non-exportable keys and recovery options

| Model | Viable recovery path | Notes |
|---|---|---|
| **Cloud KMS managed non-exportable key** | Provider-managed redundancy, multi-region key replication, or cutover to new key | Verify support by key origin, key type, region, and service |
| **HSM cluster** | Vendor-approved secure backup/restore, backup HSM, quorum/unseal workflow | May require compatible hardware, firmware, and quorum |
| **Imported key material** | Restore/re-import key material per KMS contract | Requires pre-secured backup of wrapped/import material; track expiration |
| **Software private key in vault** | Versioned encrypted vault backup + master unseal/recovery design | Losing the master key can lock out the entire secret vault |
| **Ephemeral session/DPoP key** | Generate new keypair, rebind/re-authorize | Exporting/backing up private keys can break device-binding security |
| **Public JWKS** | Restore trusted public key registry/issuer metadata | Verification only; never recovers the private signing key |

**Never promise "recovering the exact same key identifier/private material" if the provider only supports creating a new key.** Generating a replacement key requires updating issuer/JWKS/cert trust, token issuance, and re-encrypting/rekeying ciphertext where relevant.

### 6.2. Are backups still needed if an HSM has HA?

HSM HA survives single-node failure, yet often does not protect against:

- An authorized actor deleting keys cluster-wide.
- A broken key policy pushed everywhere at once.
- Key replication propagating erroneous deletions.
- Metadata corruption or version mismatches.
- Simultaneous loss of an entire region, appliance fleet, or admin domain.
- Ransomware compromising the control plane.

Architectures typically need **HA + tamper-resistant backups + an offsite/isolated recovery path**, evaluated against the threat model: storing private key backups outside the HSM can **increase** risk. If provider-native HSM backups suffice and export is disallowed, **do not manually extract PEMs "just in case."**

### 6.3. Dual control and separation of duties

No single operator should possess all of these privileges:

~~~text
Create/export private key
Modify backup access policy
Download backup
Disable audit
Restore key as ACTIVE
Publish trusted JWKS
~~~

Separate roles cleanly:

| Role | Typical permissions |
|---|---|
| **Key Custodian** | Manages lifecycle under approvals; cannot read business plaintext |
| **Backup Operator** | Executes backup/restore jobs via workload identity; cannot read plaintext keys |
| **Security Approver** | Approves emergency restores and key-trust updates |
| **Service Signer** | Uses specific key for `Sign`; cannot export, disable, or publish |
| **Auditor** | Views logs and status; cannot modify key material |
| **RS Verifier** | Receives only public trust info; holds no signing rights |

Actual roles vary by platform, but the goal is **least privilege** and controlled change execution without handing total authority to one actor.

### 6.4. Threshold approval and Shamir Secret Sharing

Some HSM/unseal procedures use an **M-of-N quorum**: requiring approvals or key shares from at least M of N custodians.

~~~text
Example 3-of-5:
    5 custodians hold independent shares.
    At least 3 custodians must join an approved ceremony.
    1 or 2 individual shares cannot recover the secret.
~~~

**Do not implement Shamir Secret Sharing in custom application code for production.** Where needed, rely on provider/HSM/vault-supported mechanisms vetted for authenticity, share provenance, storage, anti-tampering, and operational maturity. Threshold schemes address **only one risk class**: if an attacker compromises a quorum or the HSM signer API, compromise can still happen.

Nor do quorums replace **backup testing**: if shares are lost, corrupted, or incompatible with newer HSM firmware, recovery will fail.

### 6.5. Key wrapping in backups

A sound pattern:

~~~text
K1_private key material (inside HSM A)
    |
    | HSM-native protected export / wrapping per policy
    v
Encrypted backup blob B1
    |
    +--> Offsite immutable storage
    +--> Auditing and retention
    |
Recovery:
    Approved quorum
        -> compatible HSM B
        -> authenticated import/unwrap
        -> key usage restrictions re-applied
        -> verification tests prior to activation
~~~

**Verify that the wrapping mechanism is permitted and supported.** Never assume wrapped blob B1 is safe if the wrapping key or master backup sits in the same storage bucket readable by the same identity.

### 6.6. Verify backup provenance and integrity

If an attacker substitutes a backup key or manifest with their own public/private key, recovery can inadvertently install a rogue key into the trust root. Therefore:

- Encrypt backup artifacts where needed and **verify integrity**.
- Ensure manifests carry trusted signatures/attestations.
- Verify key identity/fingerprint, purpose, issuer, algorithm, and version before activation.
- Recovery bootstrap trust **must never obtain its manifest verification key from the untrusted manifest itself**.
- All restore actions require auditing, approval, and safe rollback/quarantine paths.

Do not trust unsigned checksums pulled from the same attacker-writable bucket against malicious substitution; plain checksums catch bit-rot, **not adversarial provenance tampering**.

## 7. Key registries and versioning are part of the backup

Key material alone can be useless if you do not know:

~~~text
issuer / tenant / environment / owner
key purpose: JWT_SIGN, JWE_DECRYPT, DEK_WRAP, CLIENT_AUTH...
algorithm and key type
key ID / public fingerprint
createdAt / activatedAt / retiredAt / expiresAt
KMS/HSM key reference, key version
public JWKS publication state
who may use key for Sign/Decrypt
revocation/compromise status
security policy generation
ciphertext references and retention horizon
~~~

### 7.1. Why metadata restores must never use "last write wins"

~~~text
10:00  Key K1 ACTIVE, security_version=11.
10:10  Security marks K1 COMPROMISED, version=12.
10:12  AS/RS block K1.
10:15  DR restores snapshot from 09:55, K1 ACTIVE version=11.
~~~

If restore code overwrites version=12 with version=11, a stolen key **becomes trusted again**. This is a **security state resurrection** vulnerability.

**Invariant:** key material marked compromised or revoked by an authoritative source **must never return to trusted status from an older backup**. You can generate a new key and perform legitimate reauthorization/rotation, never silently resurrect K1.

### 7.2. Checkpointing data alongside the key registry

Example:

~~~text
DB data snapshot       at LSN 5100
Key registry snapshot  at version 110
Security deny state    at version 118

Disaster recovery:
    restore data + key metadata
    replay security events 111..118
    ensure no key/grant tombstones lost
    only then mark service READY
~~~

Checkpoints must align with actual database/event-bus semantics; never assume three independent snapshots taken around the same wall-clock time form a consistent transaction. You may need consistent snapshots, write-ahead logs, or an authoritative recovery journal.

### 7.3. Never delete an old key while ciphertext still depends on it

Before retiring/deleting a KEK or DEK, verify:

- How much ciphertext or data backups still reference that key version?
- How long is data retention or any legal hold?
- Has every dependent object been verified as rewrapped/re-encrypted?
- Do offline archives, analytics snapshots, replicas, or DR copies remain unmigrated?
- Is there archival data readable only with that key that must survive for years?

**Key lifetime and data lifetime are not always identical.** Deleting an encryption key prematurely can permanently destroy data even when full DB backups exist.

### 7.4. Warning: key deletion can be irreversible

Some KMS services enforce waiting windows, while deleting certain key material **cannot be undone**; exact behavior depends on provider and key origin. Never write a runbook saying "just delete and restore if needed" without explicit provider guarantees.

For signing keys, avoid deleting `K1_private` before confirming rollback/issuance impact; yet if compromised, **never leave K1 trusted** merely for rollback convenience.

## 8. Recovering a signing key during KMS/HSM or regional outages

Suppose K1 is the AS's JWT private signing key stored in a Region A KMS, and an incident renders Region A unavailable for signing.

### 8.1. No sign of compromise: prioritize controlled continuity

Two strategies:

**A. Recover the same signing key K1** via native HSM/KMS HA or a pre-authorized replica, if supported by the provider and key material remains trustworthy.

**B. Roll over to a new key K2** when K1 cannot be used, after publishing public K2 and ensuring RSs/RPs recognize the new key.

~~~mermaid
sequenceDiagram
    participant O as Incident / DR Operator
    participant AS as Authorization Server
    participant R as Key Registry
    participant K as KMS Region B
    participant J as JWKS Service
    participant S as Resource Servers
    O->>R: Check K1 status and recovery policy
    R-->>O: K1 unavailable, NOT compromised
    O->>K: Use recovered K1 if supported, or create new K2
    K-->>R: Key reference + public fingerprint
    R->>J: Publish trusted public key by version
    J-->>S: RS fetches/updates trusted JWKS
    O->>AS: Enable approved signer in region B
    AS->>K: Sign access token
    K-->>AS: Signature
    AS-->>S: JWT from valid key
    S->>S: Verify issuer, aud, alg, key trust, exp, policy
~~~

If you must mint K2, **do not begin signing with K2 while RSs still only know K1**, unless covered by an approved failover/introspection strategy. Otherwise valid new tokens fail with 401s because verifiers have not received public K2.

### 8.2. Are existing K1-signed tokens still valid?

If K1 was not compromised and policy allows:

~~~text
K1_private unavailable:  AS cannot sign new tokens with K1.
K1_public trusted:       RS can continue verifying existing K1 JWTs.
Token exp:               RS must reject once expired.
Business authorization:  Continue enforcing resource/action/tenant checks.
~~~

**You do not need** to restore private K1 merely to verify already-issued tokens: public K1 suffices. This reduces the need to replicate private signing material broadly.

### 8.3. If private K1 is permanently lost

If K1 signed short-lived JWT access tokens and does not encrypt stored data:

1. Create a new key K2.
2. Publish public K2 under the proper issuer/algorithm.
3. Shift new issuance to K2.
4. Retain public K1 until valid older K1 JWTs expire, provided compromise is not suspected.
5. Revoke/reject K1 tokens early if policy requires.

Do not conclude that the user database, refresh grant store, or KEK/JWE keys are also lost simply because `K1_private` was lost; they can be isolated.

### 8.4. On suspected compromise: never treat an old K1 backup as a way to restore trust

Last week's backup of K1 holds **the exact same private key K1**. Even if created before the leak, restoring it does not revoke the attacker's copy.

~~~text
K1 compromised
    -> Stop Sign K1
    -> Emergency distrust K1 at RS/RP
    -> Create genuinely new K2
    -> Migrate sessions/grants according to policy
    -> Do not use "older K1 backup" as trusted recovery key
~~~

A cryptographically intact backup proves **bytes are unchanged**; it never proves a secret remains confidential after being copied elsewhere.

### 8.5. Conditions for issuer failover

When failing the AS over to Region B, check:

- Does the **`iss` issuer identifier** remain intact per token contract? Never change `iss` simply because the host or region changed.
- Are JWKS metadata/`jwks_uri` maintained from a trusted source?
- Are signing algorithm, `kid`, `typ`, and token profiles compatible?
- Are audience, scope, client registrations, and grant state restored consistently?
- Does the Region B KMS key policy bar unauthorized principals from calling Sign?
- Are events, revocations, and security epochs synced before Region B begins issuing tokens?
- Can RPs/RSs across all regions reach trusted public keys and trust state?

**Issuer and region are not synonymous.** Changing `iss` can force new trust registrations across clients and RSs rather than a simple DNS update.

## 9. Key recovery for encrypted data: survival of ciphertext

JWT signing keys can be re-issued, whereas losing a data encryption key can lock away stored data permanently. Systems holding orders, invoices, PII, or long-lived secrets must back up the **entire decryption dependency chain**.

### 9.1. Key dependency chain

~~~text
Root / HSM master recovery secret
                |
                v
          KEK version K7
                |
          unwrap DEK D101
                |
        decrypt data backup C101
                |
             Plaintext
~~~

If **any irreplaceable link** goes missing, holding ciphertext backups does not guarantee recoverability.

Examples:

| What backup contains | What is missing | Consequence |
|---|---|---|
| DB snapshot `C101` | DEK/KEK mapping | Cannot tell which key to use or cannot decrypt |
| Wrapped DEK `W101` | KEK K7 and no recovery path | Cannot unwrap D101 |
| KEK K7 | Authentication tag/nonce for C101 | Decryption/verification fails |
| C101 + W101 + K7 | Required encryption context/AAD | AEAD authentication may fail |
| C101 + all keys | Matching DB schema/index version | Data parsing/application recovery may fail |

### 9.2. Restores must verify integrity, not merely "decrypt cleanly"

With properly implemented AEAD, successful tag verification proves ciphertext and AAD match under that key/profile. Still, it **does not replace**:

- Backup artifact integrity and provenance.
- Key registry trust.
- Data snapshot consistency.
- Authorization policies governing who may restore/read plaintext.
- Anti-rollback for business records and security state.

A backup altered by an attacker **before encryption or signing** will still decrypt cleanly; independent auditing and trusted data sources remain essential.

### 9.3. Key version retention

Given ciphertexts:

~~~text
Orders 2024 -> KEK v3
Orders 2025 -> KEK v5
Orders 2026 -> KEK v7
~~~

deleting KEK v3 simply because v7 exists is an error if **2024 orders must still be recoverable**. Maintain a **key dependency inventory** linking key versions to dependent datasets and backups.

You can proactively rewrap/re-encrypt to retire older keys, after checking:

1. Have all objects and archives been migrated?
2. Are older ciphertexts still sitting in cold storage or DR replicas?
3. Was decryption under the new key verified?
4. Have retention periods and legal holds expired?
5. Must cryptographic erasure be proven for obsolete data?

### 9.4. Cryptographic erasure vs backup recovery conflict

**Cryptographic erasure** destroys decryption capability by destroying the required key material. If an organization promises data deletion via key destruction while preserving **indefinitely decryptable backups**, those commitments conflict.

Define explicitly:

- Which keys/backups must be destroyed to satisfy data deletion policies.
- Which keys must be retained for legal holds or compliance retention.
- Whether recoverability becomes restricted past deletion deadlines.
- Whether deletion policy spans backups, replicas, and archives.

Never treat deleting a key alias or registry row as permanent erasure while decryptable copies of key material remain.

### 9.5. Recovery drills do not require production data

Encrypt a **synthetic ciphertext fixture** with test keys matching production policy, then:

1. Assemble backup manifest + wrapped DEK + ciphertext.
2. Move to an isolated DR environment.
3. Validate quorum, identity, and permissions.
4. Unwrap/decrypt and check tags against expected digests.
5. Verify key version and audit events.
6. Confirm zero plaintext or DEK leakage into logs.

If a drill ever uses live data, apply strict authorization, masking, and handling controls—never dump production plaintext onto personal laptops.

## 10. Backing up OAuth grants, opaque tokens, and refresh state

The scope of this module extends beyond JWT signing. An AS also stores **authorization grants, refresh-token rotations, token families, user sessions, and revocation status**.

### 10.1. Why restoring a stale token store causes vulnerabilities

~~~text
10:00  Refresh token R1 ACTIVE.
10:05  Alice uses R1, AS issues R2 and marks R1 USED.
10:06  Security detects reuse and revokes entire family F1.
10:10  AS DR restores a 09:59 backup.
       Family F1 appears ACTIVE again; R1 was never USED in that snapshot.
~~~

If the AS allows a refresh using R1 after restore, it has **resurrected an invalidated credential**. That is not mere inconsistency—it is a **security rollback**.

### 10.2. Which states must be backed up?

| State | Reason it must be preserved/recovered |
|---|---|
| Client registrations and auth methods | Prevent issuing tokens to invalidated clients |
| Authorization grants / subject / tenant bindings | Avoid re-granting permissions from stale snapshots |
| Refresh-token family ACTIVE/USED/REVOKED | Block already-rotated or reused tokens |
| Revoked token IDs (`jti`) / denylists | Block unexpired JWTs that were revoked |
| Subject/session/client security epochs | Prevent resurrecting disabled accounts, sessions, or clients |
| Issuer signing-key trust status | Never re-accept a `COMPROMISED` K1 |
| Consent/authorization policy state | Never authorize based on withdrawn consent/roles |
| OIDC logout/session references | Distinguish closed sessions from active ones |
| Audit/security event checkpoints | Preserve history and replay security events accurately |

This does **not** mean storing bearer tokens in plaintext. For high-entropy opaque and refresh tokens, store appropriate **hash/HMAC verifiers**, encrypt sensitive state where needed, and protect backups via database and secrets-management controls.

### 10.3. Checkpoint restores must replay revocations

One pattern:

~~~text
Backup snapshot at S100
        |
        v
Restore grants/session/key metadata
        |
        v
Replay authoritative journal events S101..S150
    - R1 USED
    - F1 REVOKED
    - User U3 DISABLED
    - Key K1 COMPROMISED
        |
        v
Verify security high-watermark >= S150
        |
        v
AS token endpoint enabled
~~~

**Never enable token issuance** until you can guarantee it will not honor revoked grants or refresh tokens. Where trustworthy state cannot be reconstructed, **invalidating grants and forcing reauthentication** within the affected scope is safer than failing open with a stale snapshot.

### 10.4. Opaque access tokens and introspection after restore

An RS using introspection may cache `active=true` while the AS is restoring its token store. If a restored AS returns **stale** state or missing entries, RS enforcement drifts.

Specify clearly:

- Authoritative state consistency post-recovery.
- Positive cache TTL and hard freshness bounds.
- Cache invalidation events upon grant revocation/restoration.
- Behavior when AS state is unknown (never default to `active=true`).
- Continued enforcement of token expiry and audience validation.

**An HTTP 200 from a recovery or `/revoke` endpoint is not proof that every Resource Server has converged.**

## 11. Multi-region recovery and state that must never be overwritten

An AS may run in Region A (primary) and Region B (DR). Key material and trust policies often replicate via **different mechanisms**.

### 11.1. Never mistake a key replica for full disaster recovery

A KMS key in Region B might be ready to sign, yet:

~~~text
KMS Region B:         K2 signing key AVAILABLE
AS Region B:          Token issuance service RUNNING
Grant DB Region B:    Replica lagging 3 minutes
Revocation journal:   Has not replayed User U1 DISABLED
Client registrations: Missing client X SUSPENDED
RS Region B:          JWKS lists K2, but policy is still stale
~~~

**Region B is not safe for traffic** simply because KMS returns valid signatures. Issuance and verification depend on sufficiently fresh **grant, client, subject, and trust state**.

### 11.2. A safe DR workflow

~~~mermaid
flowchart TD
    A[Region A unavailable] --> B[Incident authority determines recovery mode]
    B --> C[Verify provenance and status of key K1]
    C --> D{K1 trusted and recoverable?}
    D -- Yes --> E[Activate permitted K1 replica per policy]
    D -- No or compromised --> F[Create/activate genuinely new K2]
    E --> G[Restore metadata + replay security journal]
    F --> G
    G --> H{Key/grant/client revocation state fresh enough?}
    H -- No --> I[Fail closed, reconcile, or force reauthorization]
    H -- Yes --> J[Publish trusted JWKS + verify RS readiness]
    J --> K[Canary sign + token validation tests]
    K --> L{Issuer/audience/alg/policy accurate?}
    L -- No --> I
    L -- Yes --> M[Enable controlled traffic]
    M --> N[Monitor RTO, lag, key usage, and incidents]
~~~

Some steps can run concurrently, provided the invariant holds: **never issue tokens against revoked grants, and never let verifiers re-trust a compromised key**.

### 11.3. Multi-region key constraints are provider-specific

Never assume:

- Every KMS supports **replicating identical private key material** across regions.
- Imported keys replicate identically to provider-managed keys.
- An HSM cluster restores every key type across differing firmware/providers.
- `keyId`, ARN, or aliases remain unchanged across cross-region restores.
- Disabling a key in Region A instantaneously disables it in Region B.
- Updating a KMS alias propagates immediately to every caching client.

Runbooks must document capabilities **empirically verified on the real provider** (key origin, algorithm, region, API, IAM, lifecycle). Without proven identical-key recovery, maintain a **new-key failover path**.

### 11.4. Region B must never overwrite revocations from Region A

Consider two key registry records:

~~~text
Region A:
    issuer=login.example.com
    key=K1
    securityVersion=32
    status=COMPROMISED

Region B stale:
    issuer=login.example.com
    key=K1
    securityVersion=31
    status=ACTIVE
~~~

Never use **wall-clock timestamp last-write-wins** where stale `ACTIVE v31` overwrites `COMPROMISED v32`. Use authoritative monotonically increasing policy versions, durable tombstones, safe conflict resolution, and fail closed when state freshness cannot be confirmed.

### 11.5. Handling valid existing tokens during recovery

A K1-signed JWT can remain valid if `K1_private` was lost **without compromise**:

~~~text
RS:
    still needs K1_public to verify unexpired K1 JWTs.
    must still check issuer, aud, exp, nbf, typ, alg, scope.
    must still enforce resource/action/tenant authorization.

AS:
    if K1_private is unavailable, issues new tokens with K2.
~~~

If K1 is `COMPROMISED`, **do not keep trusting K1 just to avoid login errors**, unless an exceptional, tightly bounded risk decision authorizes it—the emergency default is distrust, accepting user reauthentication impact.

### 11.6. JWKS infrastructure also requires recovery

If the JWKS endpoint or metadata is corrupted or unavailable:

1. Restore issuer config and public JWKS from the **trusted registry**.
2. Verify key fingerprints, key use, algorithms, issuers, and policy versions.
3. Never automatically publish public keys for keys marked `COMPROMISED`.
4. Preserve compatibility for unexpired tokens backed by trusted keys.
5. Manage CDN/cache headers and emergency invalidation.
6. Verify RS/RP verifiers updated; never equate JWKS HTTP 200 with verifier readiness.

Public JWKS holds no private keys; restoring JWKS availability and restoring JWT **signing** capability are distinct operational tracks.

## 12. Recovery and trust: key loss vs key compromise

Two failures can both look like "AS cannot sign," yet demand completely opposite actions:

| Failure | Trust posture | Typical response |
|---|---|---|
| **HSM briefly offline, key uncompromised** | K1 still trusted | Fail over K1 or roll to K2; keep K1 public for verification |
| **Private key permanently deleted, uncompromised** | K1 public may stay trusted | Generate new K2; check token TTLs and encrypted data impact |
| **Private signing key K1 leaked** | K1 untrusted | Disable signer + emergency distrust K1 at all RS/RPs + new K2 |
| **KMS `Sign` permission hijacked** | Signing capability compromised | Revoke IAM, investigate issued signatures, consider distrust/rotate |
| **JWKS publisher compromised** | Public trust source tampered | Restore trust registry, purge rogue keys, validate clients |
| **Decryption KEK lost** | Data may become unreadable | Restore compatible secure KEK or re-encrypt before loss |
| **Decryption KEK leaked** | Data confidentiality potentially lost | Rotate, rewrap/re-encrypt as needed, investigate exposed data |

### 12.1. Restoring a pre-compromise backup of K1 does not undo exposure

~~~text
T0: K1 backup created, completely intact.
T1: K1_private copied by attacker.
T2: Security marks K1 compromised.
T3: Operator restores backup from T0.
~~~

**`K1_private` at T3 is still the exact key material the attacker holds.** There is no "pre-leak version of the private key" that strips an attacker's signing power. Only genuinely new keys, stronger controls, and distrusting old keys stop further forgery.

### 12.2. Isolate backup recovery from signing roles

If a single IAM role holds:

~~~text
KMS:Sign(K1)
Backup:GetObject(all private key archives)
KMS:Decrypt(all wrapped key backups)
KeyRegistry:MarkTrusted(any key)
~~~

an attacker compromising that role controls the entire recovery path. Separate **signing workloads**, **backup storage**, **restore approvals**, **key registry publication**, and **audit controls**.

### 12.3. Never "fail open" when key trust cannot be confirmed

An RS boots up unable to fetch current key trust policy:

~~~text
Local snapshot: K1 ACTIVE v11.
Authoritative policy: UNKNOWN due to network partition.
~~~

If sensitive operations require 30-second freshness and the snapshot is 5 minutes old, the RS must not blindly ALLOW K1 JWTs based on stale state. Options:

- Query an alternate trusted state source.
- Serve only public endpoints requiring no token.
- Return temporary errors / fail closed on sensitive APIs.
- Isolate traffic to unconverged regions.

Define fallback rules upfront in your threat model. Never turn "cannot verify trust status" into "the key is surely still trustworthy."

## 13. Key shares, restore credentials, and bootstrap loops

A subtle operational trap is a **circular recovery dependency**:

~~~text
Backup key material sits in encrypted object storage.
The backup decryption key lives in a secret vault.
The secret vault unseals only via the failed KMS.
KMS recovery credentials are stored inside that same secret vault.
~~~

In an outage, recovery deadlocks because every step depends on the broken system.

### 13.1. Break circular recovery chains

Document explicitly:

- Recovery authorities and identities usable when the primary IdP is down.
- Protected offline/quorum credentials to unlock the recovery environment.
- HSM/KMS backup keys or vendor-native recovery mechanisms.
- Trust anchors/public verification keys for authenticating backup manifests.
- Network, host, firmware, and regional prerequisites.
- How restore operators authenticate and record audits when normal security infra is degraded.

One model:

~~~text
Quorum / privileged recovery identities
          |
          v
Isolated recovery KMS/HSM
          |
          +--> Unwrap/restore required keys
          |
          +--> Verify signed backup manifest
          |
          +--> Restore service metadata/state
          |
          +--> Reconcile security tombstones
          |
          v
Production service readiness
~~~

Never store every **quorum recovery factor** inside a single shared password manager or account that can be compromised in one shot. Design quorum thresholds balancing headcount, share loss, and disaster execution reality.

### 13.2. Recovery credentials also need rotation and drills

Dormant restore credentials risk:

- Expiration or custodian turnover.
- Broken permissions after IAM migrations.
- Plaintext exposure inside runbooks.
- Unaudited duplication.
- Dependency on retired HSM hardware or firmware.

Rehearse **quorum ceremonies** periodically, verify shares remain accessible, and test restores safely—never extract live production private keys merely for routine audits.

### 13.3. Recoverability does not mean human operators seeing key bytes

The goal is ensuring **the service can perform valid `Sign`/`Decrypt` operations**, not handing operators private key PEMs. Native HSM restores or failover to new keys achieve availability **without exporting plaintext key material**.

### 13.4. Quorums constrain unauthorized restores

Example two-stage approval:

~~~text
Backup restore request
    -> Backup Operator submits request.
    -> Security Approver A validates incident and recovery target.
    -> Security Approver B confirms key fingerprint and purpose.
    -> HSM/KMS enforces quorum or audited workflow.
    -> Restore targets isolated DR environment only.
    -> Key set ACTIVE only after validation and approval.
~~~

Do not rely solely on email approvals if a cloud administrator can download secrets directly and bypass workflow checks; use **technical enforcement** wherever feasible.

## 14. Metadata backups and secret handling in OAuth/OIDC

An OP/AS holds many secrets beyond the issuer signing key:

- OIDC client secrets and token-endpoint authentication configs.
- `private_key_jwt` client public key registrations and mTLS trust chains.
- Refresh token hashes, families, and grants.
- PKCE request state and authorization codes (usually short-lived, rarely restored).
- Session/cookie signing or encryption secrets.
- Token exchange policies and subject/actor mappings.
- Key trust/revocation lists and security events.

### 14.1. Do not restore every ephemeral credential

An **authorization code** issued in the Authorization Code flow is short-lived and **single-use**. Restoring stale codes after an AS crash creates replay exposure if "consumed" state lagged.

A safer strategy is **invalidating pending authorization codes and flows**, forcing clients to restart the flow. That is typically an acceptable UX trade-off to preserve security invariants.

### 14.2. Refresh tokens must stay aligned with family status

Never restore R1 to `ACTIVE` if it was already `USED` or `REVOKED`. Where family state cannot be reconstructed reliably, **forcing reauthentication/re-consent** as needed is safer than issuing new tokens from incomplete state.

### 14.3. Public OAuth client keys are critical metadata too

If a `private_key_jwt` client rotated from C1 to C2, yet DR restores an older client registration containing only C1:

~~~text
Client switched to C2_private.
DR AS trusts only C1_public.
=> Client C2 fails authentication.
~~~

Never fix this by blindly trusting whatever public JWK a client attaches to an assertion request. Restore exact versioned client registrations, trusted JWKS/client metadata, and validated key-rollover procedures.

### 14.4. Backing up session cookie secrets

An app using signing/encryption secrets for session cookies:

- Loses the ability to verify older cookies if secrets vanish, forcing users to log in again.
- May retain old secrets during planned rotation until active sessions expire.
- Must **distrust leaked secrets** and invalidate affected sessions per policy.

Never keep a compromised cookie secret alive just to spare users a re-login, and never confuse cookie/session recovery with AS JWT signing-key recovery.

## 15. Java: envelope encryption and data recovery with KMS

This section illustrates how applications **encrypt data with a DEK** while letting **KMS protect the DEK**. KMS APIs differ by provider; below is **pseudocode using Java Cryptography Architecture (JCA)**, not a complete production implementation.

### 15.1. Encryption flow

~~~java
// Pseudocode using undefined application classes.
// KmsClient / EncryptedRecord / BackupStore are illustrative abstractions.
EncryptedRecord encryptRecord(
        byte[] plaintext,
        String recordId,
        KmsClient kms,
        SecureRandom random) throws Exception {

    // Fresh AES-256 DEK per record or batch per design.
    byte[] dek = new byte[32];
    random.nextBytes(dek);

    // 96-bit IV for AES-GCM. Must ensure nonce is never reused
    // with the same key within its usage scope.
    byte[] iv = new byte[12];
    random.nextBytes(iv);

    byte[] aad = ("record:v1:" + recordId)
        .getBytes(StandardCharsets.UTF_8);

    try {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            new SecretKeySpec(dek, "AES"),
            new GCMParameterSpec(128, iv));
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // KMS wraps/encrypts DEK using a policy-permitted KEK and key version.
        KmsWrappedKey wrapped = kms.wrapDataKey(
            "kms://orders-prod/kek/v7",
            dek,
            "orders-record:" + recordId);

        return new EncryptedRecord(
            recordId,
            "AES-256-GCM",
            "kms://orders-prod/kek/v7",
            wrapped.blob(),
            iv,
            ciphertextAndTag,
            1 // encryption schema version
        );
    } finally {
        Arrays.fill(dek, (byte) 0);
    }
}
~~~

Production code requires importing `java.security.SecureRandom`, `java.nio.charset.StandardCharsets`, `java.util.Arrays`, `javax.crypto.Cipher`, `javax.crypto.spec.SecretKeySpec`, `javax.crypto.spec.GCMParameterSpec`, and application types, with `SecureRandom` backed by a runtime-appropriate CSPRNG.

**Important caveats:**

- `KmsClient` is an illustrative abstraction; KMS providers vary across **GenerateDataKey, Encrypt/Decrypt, or Wrap/Unwrap** APIs and encryption context/AAD formats.
- 96-bit random nonces accumulate collision probability as encryptions **under the same key** grow; align nonce strategy with traffic volume and profile. Using a fresh DEK per object limits blast radius, though careful design is still essential.
- Java `SecretKeySpec`, cipher providers, and JVM heap copies may retain DEK bytes; `Arrays.fill` only clears one buffer and **cannot guarantee complete memory erasure**.
- Always persist IV, tag, wrapped DEK, key reference, and schema/AAD version alongside ciphertext.
- Never log `plaintext`, `dek`, or sensitive wrapped response metadata.
- KMS wrapping must use a **trusted key reference**, never arbitrary values from HTTP inputs.

### 15.2. Recovery and decryption

~~~java
// Illustrative pseudocode; record must be authenticated/authorized before decrypt.
byte[] decryptRecord(
        EncryptedRecord record,
        AuthorizedRecoveryContext context,
        KmsClient kms) throws Exception {

    recoveryPolicy.requireCanDecrypt(
        context, record.recordId());
    keyRegistry.requireTrustedEncryptionKeyReference(
        record.kekReference(),
        record.schemaVersion());

    byte[] dek = kms.unwrapDataKey(
        record.kekReference(),
        record.wrappedDek(),
        "orders-record:" + record.recordId());

    try {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            new SecretKeySpec(dek, "AES"),
            new GCMParameterSpec(128, record.iv()));
        cipher.updateAAD(
            ("record:v1:" + record.recordId())
                .getBytes(StandardCharsets.UTF_8));

        // GCM authentication must PASS; on failure throw and never
        // return partial plaintext or skip verification.
        return cipher.doFinal(record.ciphertextAndTag());
    } finally {
        Arrays.fill(dek, (byte) 0);
    }
}
~~~

**Critical:** Before calling decrypt, the caller/service must be authorized **by action, resource, and tenant**. Holding backup/recovery keys does not entitle administrators to read arbitrary business plaintext; application authorization and data governance still apply.

### 15.3. Never swallow crypto errors and return default data

Wrong:

~~~java
// WRONG: never use in production.
try {
    return decryptRecord(record);
} catch (Exception ignored) {
    return new byte[0]; // pretends empty plaintext is valid
}
~~~

If AEAD tag verification fails, keys mismatch, or backups show tampering, **fail cleanly with controlled errors**, record the audit category, and never substitute default data. Never log plaintext or DEKs while debugging.

### 15.4. Testing decryption after recovery

A sound test flow:

~~~text
Create synthetic plaintext fixture.
Encrypt with DEK D1 and KEK v7.
Back up C1 + wrapped DEK + IV/tag + manifest.
Restore trusted KEK v7 / compatible HSM.
Decrypt C1 with exact AAD.
Compare against expected plaintext/test digest.
Test wrong key/version/AAD/tag -> must FAIL.
~~~

**Never use live production data** in demos or test fixtures; rely on test keys, synthetic fixtures, and isolated DR sandboxes.

## 16. Java/Spring Security: recovering the issuer signing service

A Java Authorization Server can sign JWTs via KMS/HSM or a JOSE/JWT library holding a signing key. This section addresses **recovery architecture**, not writing raw JWS signing from scratch.

### 16.1. Selecting a signer matching issuer and state

~~~java
// Pseudocode, NOT an existing Spring Authorization Server API.
SignedAccessToken issueToken(
        VerifiedAuthorizationGrant grant,
        TrustedIssuer issuer,
        KeyRegistry keys,
        KmsSigner signer) {

    grantPolicy.requireActiveAndAllowed(grant);
    keyRecoveryPolicy.requireSecurityJournalFresh();

    SigningKeyRef key = keys.requireActiveSigner(
        issuer.id(),
        "JWT_ACCESS_TOKEN");

    keyRecoveryPolicy.requireNotCompromised(key);
    keyRecoveryPolicy.requireSigningAllowed(key, issuer);

    JwtClaims claims = claimFactory.buildBoundClaims(
        grant, issuer, clock.instant());

    return joseEncoder.signWithTrustedKms(
        claims,
        "at+jwt",
        issuer.allowedAlgorithm(),
        key,
        signer);
}
~~~

**Never skip grant validation** during AS failover merely because KMS Sign works in the DR region. A valid key K2 will still sign over-privileged tokens if grant/subject/client metadata lagged behind.

### 16.2. Key registry and Spring Resource Server

Resource Servers commonly validate JWT access tokens via issuer/JWKS:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

This is only a starting configuration. Applications still require **expected audience validation**, token type/algorithm policy, and business authorization, alongside **security trust state** enforcement during compromises and DR.

### 16.3. Custom validator as an extra safety layer

~~~java
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

// Compact illustrative pseudocode inside a Spring @Configuration.
@Bean
JwtDecoder ordersJwtDecoder(EmergencyKeyTrustPolicy trust) {
    String issuer = "https://login.example.com";
    String jwks = "https://login.example.com/.well-known/jwks.json";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri(jwks)
        .jwsAlgorithm(SignatureAlgorithm.RS256)
        .build();

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains("https://orders.example.com")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Wrong audience", null));
    };

    OAuth2TokenValidator<Jwt> emergencyPolicy = jwt -> {
        // Supplemental guard: trust state must come from an authoritative source.
        // Do not only block 'kid'; the key resolver itself must reject
        // COMPROMISED K1 key material, even under a different alias.
        if (!trust.isFreshEnough()
                || trust.isBlockedByIssuerAndKid(
                    issuer, String.valueOf(jwt.getHeaders().get("kid")))) {
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Key not trusted", null));
        }
        return OAuth2TokenValidatorResult.success();
    };

    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
        JwtValidators.createDefaultWithIssuer(issuer),
        audience,
        emergencyPolicy));
    return decoder;
}
~~~

`EmergencyKeyTrustPolicy` is an **application-defined interface**; this snippet does not modify the underlying key resolver or JWKS cache on its own. A **pure `kid` blocklist cannot stop** key material reuse under another alias or misconfigured verifiers; enforce trusted public-key fingerprint policies inside the actual verification path.

### 16.4. Losing K1 does not automatically force deleting public K1 from RS

If `K1_private` vanishes at the AS **without suspected compromise**, RSs can retain public K1 until valid K1 JWTs expire. If K1 is `COMPROMISED`, RSs must stop trusting K1 immediately as part of security incident response. Those are two separate lifecycle paths.

### 16.5. Issuer key sets require a readiness gate

Before a DR AS starts signing tokens with K2:

~~~text
K2 signer usable at KMS?                 YES
Key K2 ACTIVE and trusted by issuer?     YES
JWKS K2 published from trusted source?   YES
Selected RS/RPs ready to verify K2?      YES / rollout policy
Grant/revocation state sufficiently new? YES
K1 compromised key still trusted?        NO, if K1 compromised
~~~

If any item remains `UNKNOWN`, follow a controlled rollout or constrained availability plan rather than issuing tokens against inconsistent state and declaring recovery complete.

## 17. SQL: persisting metadata, lifecycles, and security tombstones

Never store raw private keys inside key registry tables. Example schema:

~~~sql
CREATE TABLE cryptographic_keys (
    issuer_id VARCHAR(256) NOT NULL,
    key_fingerprint VARCHAR(256) NOT NULL,
    key_id VARCHAR(128) NOT NULL,
    key_purpose VARCHAR(64) NOT NULL,
    algorithm VARCHAR(32) NOT NULL,
    kms_reference VARCHAR(512),
    lifecycle_state VARCHAR(32) NOT NULL,
    activated_at TIMESTAMP NULL,
    retired_at TIMESTAMP NULL,
    blocked_at TIMESTAMP NULL,
    security_version BIGINT NOT NULL,
    PRIMARY KEY (issuer_id, key_fingerprint)
);

CREATE TABLE key_backup_manifests (
    backup_id VARCHAR(128) PRIMARY KEY,
    issuer_or_dataset_id VARCHAR(256) NOT NULL,
    key_fingerprint VARCHAR(256) NOT NULL,
    encrypted_blob_reference VARCHAR(1024),
    manifest_integrity_ref VARCHAR(512) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NULL,
    recovery_policy_version BIGINT NOT NULL
);

CREATE TABLE key_security_events (
    event_id VARCHAR(128) PRIMARY KEY,
    issuer_id VARCHAR(256) NOT NULL,
    key_fingerprint VARCHAR(256) NOT NULL,
    security_version BIGINT NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    occurred_at TIMESTAMP NOT NULL
);
~~~

This schema is **illustrative**; production schemas need tenant/purpose constraints, indexes, referential integrity, ownership, key origin, backup encryption policies, and auditing. `encrypted_blob_reference` points to a protected blob, **never a plaintext PEM private key**.

### 17.1. Metadata restores must resist rollback

~~~sql
-- Pseudocode: never execute UPDATE without authorization, transactions, and version guards.
UPDATE cryptographic_keys
SET lifecycle_state = :trusted_state,
    security_version = :incoming_version
WHERE issuer_id = :issuer
  AND key_fingerprint = :fingerprint
  AND security_version < :incoming_version
  AND lifecycle_state <> 'COMPROMISED';
~~~

This clause is **an illustrative guard, not a complete control**: if a restored snapshot lacks the `COMPROMISED` tombstone entirely, the `WHERE` predicate cannot protect you. Maintain an **authoritative, append-only/monotonic security journal** replayed prior to enabling trust, enforcing state-machine rules that permit only approved transitions.

### 17.2. Revocation/block events must survive restoration

~~~text
security event:
    eventId=evt-991
    issuer=login-prod
    fingerprint=K1
    type=KEY_COMPROMISED
    version=43

Restore snapshot:
    K1 ACTIVE version=42

Reconciliation:
    replay evt-991
    K1 COMPROMISED version=43
    forbid ACTIVE from stale snapshot
~~~

Event IDs and security versions require authentication; only authorized publishers may emit events, and consumers must be idempotent across duplicate or out-of-order replays.

### 17.3. Gate traffic behind restore verification

Even after a DB restore completes, **keep services offline** until:

- Backup integrity and metadata provenance are verified.
- Key purposes, issuers, and fingerprints match.
- Key compromise and revocation state has replayed completely.
- Required key versions reconcile against ciphertext references.
- Authorization policies and client grants are sufficiently fresh.
- RS/AS trust state and signer readiness checks pass.
- The recovery event is audited and approved.

Never execute `UPDATE all keys SET status='ACTIVE'` just to "bring services up faster."

## 18. Threat model: backups themselves can leak keys

Backups enable recoverability yet often **outlive production nodes** and touch broader operational pipelines, making them prime targets.

| Threat / flaw | Consequence | Control |
|---|---|---|
| **Plaintext PEM in shared backups** | Anyone with backup read access can forge JWTs | Non-exportable KMS/HSM or encrypted/wrapped backups |
| **Wrapping key in same bucket** | Attacker steals both encrypted backup and decryption key | Separate trust domains, IAM, and quorum |
| **CI artifact contains private key** | Anyone fetching build artifacts/logs steals the key | Secret scanning, zero-export pipelines |
| **Restoring prod into shared staging** | Production private key leaks to dev/test | Isolated DR environment; block prod secret imports |
| **Single operator holds all rights** | Insider or hijacked account extracts and trusts rogue keys | Dual control, least privilege, technical separation |
| **Tampered backup manifest** | Restores wrong key/issuer/algorithm or attacker key | Integrity/authenticity checks and trusted registry |
| **Lost key version mapping** | Cannot locate key to decrypt ciphertext | Versioned backup manifests + metadata snapshots |
| **Lost KEK while holding ciphertext** | Data becomes undecryptable | Secure KEK recovery or pre-retirement rewrap |
| **Premature key deletion** | Older archives/backups turn into unusable data | Key dependency inventory, retention/hold checks |
| **Nonce reuse after restore** | Catastrophic failure under AEAD modes like GCM | Fresh DEKs / safe nonce strategy; never rewind counters |
| **RPO drops security events** | `USED`/`REVOKED` R1 or `COMPROMISED` K1 reverts to `ACTIVE` | Replay authoritative journal, fail closed |
| **Restoring stale JWKS** | Verifiers re-trust leaked keys | Monotonic trust tombstones and readiness checks |
| **KMS replication lag** | DR region misses new keys or revocations | Replication SLOs and outage simulations |
| **Alias repointed to old key** | Service silently activates compromised key material | Check key fingerprints / underlying key material |
| **Backup wiped by ransomware** | Recovery path destroyed | Immutable/offsite copies and access segregation |
| **Backup encryption key also lost** | Even backups cannot be decrypted | Independent bootstrap/quorum recovery path |
| **Unseal shares lost or stale** | HSM/vault cannot be unlocked | Threshold custody and periodic restore rehearsals |
| **Backups retained past retention** | Expands privacy and key-exposure window | Lifecycle retention and verified disposal |
| **Policy-bypassing restores** | Operator abuses recovery path to extract plaintext | RBAC/ABAC, approvals, auditing, isolated execution |
| **Shared key across staging and prod** | Low-environment breach compromises prod | Environment-isolated keys |
| **KMS `Sign` role hijacked** | Attacker forges signatures without exporting bytes | Strict IAM, `Sign` auditing, capability containment |
| **Secret key pasted in support ticket** | Creates unmanaged long-lived copies | Redaction and secure incident evidence vaults |
| **JWKS publisher compromised** | Attacker injects rogue public key into trust set | Config signing, change control, issuer binding |
| **DR drills using real prod keys** | Drills become an exfiltration vector | Synthetic fixtures and provider-native attestation |
| **Clock/metadata skew** | Keys activate or retire at wrong times | Trusted monotonic versioning rather than clocks alone |

### 18.1. Tampering: a clean decrypt does not prove trustworthiness

If an attacker compromises a backup pipeline before sealing/signing, they can modify the payload and re-encrypt it with valid credentials. On restore, a **valid AEAD tag** proves only that the tampered pipeline produced valid crypto, not that the business data wasn't poisoned beforehand.

Recovery therefore depends on:

- Security-audited backup creation pipelines.
- Signed/attested manifests anchored to an independent trust root.
- Object storage versioning and immutability where appropriate.
- Separation between identities modifying backups and identities approving restores.
- Snapshot consistency and business-record reconciliation.

### 18.2. Availability never justifies breaking confidentiality

Wrong:

~~~text
K1 private resides in the HSM.
In case the HSM dies:
    export K1_private as plaintext PEM,
    save to a shared drive,
    grant 30 staff members access for rapid recovery.
~~~

While this might lower RTO on HSM failure, it **distributes signing capability across 30 identities**. Use HSM-native recovery or encrypted/wrapped quorum backups—never trade away the entire trust model to shave minutes off downtime.

### 18.3. An exposed key backup is a **key compromise incident**

If a backup containing `K1_private` is stolen, treat **K1 as potentially compromised**, even if production KMS appears healthy:

1. Identify affected key material/fingerprints and trust domains.
2. Halt K1 issuance per incident policy.
3. Distrust public K1 across RSs/RPs if a signer key leaked.
4. Generate a genuinely new K2 and update JWKS/trust state.
5. Investigate forged tokens, grants, sessions, and API actions.
6. Seal the leak inside the backup/restore pipeline.

Never merely "rotate the backup storage password"—the attacker may already possess the private key bytes.

## 19. Monitoring and auditing recoverability

### 19.1. Measuring recoverability without arbitrarily decrypting secrets

| Metric | Purpose |
|---|---|
| `backup_creation_success_by_key_purpose` | Are fresh backups completing per scope? |
| `backup_manifest_verification_failures` | Were any artifacts corrupted or tampered with? |
| `latest_recovery_test_age` | How long since the last verified restore drill? |
| `kms_key_availability_by_region` | Are KMS/HSM signers/decryptors healthy per region? |
| `key_registry_checkpoint_lag` | Is key metadata lagging behind ciphertext? |
| `security_journal_replay_lag` | How many revocation events await replay in DR? |
| `key_trust_policy_version_by_rs` | Have RSs received the latest security tombstones? |
| `unexpected_kms_sign_decrypt_calls` | Are unexpected principals invoking keys? |
| `retired_key_still_needed_for_ciphertext` | Could cleanup delete a key still needed by archives? |
| `recovery_rto_observed` | Actual time required to restore service in drills |
| `recovery_rpo_observed` | Amount of post-snapshot state unrecovered |
| `unauthorized_restore_attempts` | Policy violations hitting recovery paths |

Never track only `backup_success=true` without testing **restore/decrypt/verify**; an unverified backup offers little real protection.

### 19.2. What audit metadata should record

~~~text
backupId / restoreRequestId
issuerId or datasetId
keyFingerprint (public, never private bytes)
keyPurpose / keyVersion / kmsReference
initiatorIdentity / approvers
approvalPolicyVersion
sourceRegion / targetRegion
backupSnapshotCheckpoint
securityJournalHighWatermark
restoredKeyStatus / trustPolicyVersion
integrityVerificationResult
syntheticCanaryVerificationResult
createdAt / restoredAt / readinessAt
~~~

Never record:

~~~text
Private signing key material
HMAC signing secret
KEK/DEK plaintext
HSM unseal shares
KMS access tokens/credentials
Raw refresh/access/ID tokens
Session cookies
Ciphertexts containing sensitive data in logs
~~~

Even key fingerprints, KMS references, user/tenant IDs, and operational timelines carry sensitivity; constrain access and retention appropriately.

### 19.3. Distinguish backup and recovery milestones

~~~text
BACKUP_CREATED       File/blob written.
BACKUP_VERIFIED      Integrity/provenance checks PASS.
RESTORE_STARTED      Recovery workflow initiated.
KEY_RECOVERED        Key/capability usable under policy.
METADATA_RECONCILED  Security journal and mappings consistent.
SIGNER_READY         Capable of signing valid issuer/profile tokens.
DECRYPT_CANARY_PASS  Reads synthetic ciphertext fixture accurately.
RS_TRUST_READY       Critical RSs verify/reject keys accurately.
RECOVERY_COMPLETE    Service objectives tested and signed off.
~~~

These labels are **illustrative internal milestones**, not OAuth standards. `BACKUP_CREATED` **never equals** `RECOVERY_COMPLETE`.

### 19.4. Verify recovery end to end on active systems

A successful KMS `Sign` call alone does not verify:

- Every RS/RP knows public K2.
- RSs enforce issuer, audience, and token type properly.
- Grant state has not rolled back.
- Historical ciphertext decrypts cleanly.
- `COMPROMISED` keys remain distrusted.

Verify continuously from AS to RS, from encryption services to restored data, and from the security journal to authorization outcomes.

## 20. Anti-patterns to eliminate

### 20.1. Dumping all secrets into an unencrypted ZIP

~~~text
secrets-backup.zip
    signing-private.pem
    hmac-secret.txt
    kms-root-credential.json
    oauth-clients.csv
    refresh-tokens.csv
~~~

This is a **single point of mass compromise**. Never create a system-wide recovery archive downloadable by a single identity.

### 20.2. Manually flipping `COMPROMISED -> ACTIVE`

Key K1 leaked, yet an operator sees restore scripts failing on inactive keys and edits the DB to "test." That **re-enables trust in a compromised key**. Mint K2 and execute proper key migration—never invert a security tombstone.

### 20.3. Backing up only the private key without client/grant/trust state

Signing with K1 resumes, yet client registrations and refresh families rolled back, allowing the AS to mint tokens from revoked consents, roles, or grants. Coordinate key backups with **identity and authorization data consistency**.

### 20.4. Backing up ciphertext without key versions

Hundreds of terabytes of backups become unreadable when nobody knows which KEK version wrapped the DEKs. Recoverability is lost despite intact backup blobs.

### 20.5. Treating identical KMS aliases as identical keys

Post-restore, alias `jwt-signing-current` might point to **K2 rather than K1**. Always verify key IDs/material fingerprints and purposes rather than equating alias strings with cryptographic identity.

### 20.6. Trusting every key in a restored JWKS

A pre-incident JWKS backup still lists public K1 after K1 was compromised. Restores must never re-publish K1 as trusted if the security registry has blocked it.

### 20.7. Forgetting keys outside JWT signing

Token ecosystems also depend on client assertion keys, mTLS certs, DPoP holder keys, JWE keys, refresh-token state, and cookie secrets. Recovering just the JWT signer may leave logins, client authentication, or data decryption broken.

### 20.8. Performing the first restore during a real outage

Untested backups frequently fail in DR due to missing shares, incompatible firmware, mismatched key origins, or broken dependencies. **Controlled restore rehearsals** are mandatory for genuine recoverability, not an optional extra.

## 21. Test matrix for backups, key recovery, and security invariants

**Checking "the backup file exists" is not enough.** Verify confidentiality, integrity, recoverability, and preservation of security decisions after restoration.

### 21.1. Key lifecycle and backup provenance

| Scenario | Expected outcome |
|---|---|
| KMS/HSM creates signing key per policy | Key carries intended purpose/issuer/alg; export blocked where disallowed |
| RS attempts to export private signer | Denied; RS sees only public trust metadata |
| Backup job lacks `Decrypt`/`Sign` privileges | Cannot read plaintext secrets or misuse keys |
| Single operator attempts self-approved restore | Quorum/approval control rejects |
| Invalid signature on backup manifest | Restore aborts; key stays inactive |
| Single byte modified in backup artifact | Integrity verification catches tampering and halts |
| KMS key reference in manifest points to wrong issuer | Key registry policy rejects |
| Restoring prod K1 signing key into broad staging | Policy blocks production key exposure |
| Backup lacks wrapping key / HSM prerequisites | Fails cleanly without bypassing security checks |
| Backup past retention policy | Handled per retention/hold policy; never blindly reused |
| Old backup holds a `COMPROMISED` key | Never returns to trusted/`ACTIVE` |
| Public JWK backed up / served in JWKS | Publicly readable; zero private fields (`d`/`p`/`q`) |
| HMAC secret written to backup logs | Security test FAILS |
| Same account controls backups, `Sign`, and `Decrypt` for all keys | Flagged as separation-of-duties violation |

### 21.2. Encryption and wrapped DEKs

| Scenario | Expected outcome |
|---|---|
| C1 + wrapped DEK + valid KEK v7 | Decrypts and passes AEAD verification |
| Tampered ciphertext | AEAD tag check fails |
| Missing or corrupted authentication tag | Refuses to return plaintext |
| Wrong IV/nonce | Decryption fails |
| Wrong AAD/context | Decryption fails |
| Wrong or missing key version | Fails closed; never guesses another key |
| Key K7 still required by archives | Cleanup retains K7 until dependencies clear |
| Rewrap KEK v7 -> v8 | Test fixtures still decrypt cleanly under v8 |
| Suspected DEK exposure | Plain rewrap rejected as insufficient; re-encryption evaluated |
| Restoring backup encrypted under legacy cipher | Handled via explicit migration/allowlist without silent downgrade |
| KMS Decrypt failure / network partition | No bogus plaintext output; failure audited |
| Data snapshot and key registry checkpoints mismatch | Recovery never marked complete |
| Encryption counter/nonce state restored from stale snapshot | Zero nonce reuse under the same key |
| Cryptographically erased key | System does not claim data recovery where key path is gone |

### 21.3. AS/RS JWT and JWKS

| Scenario | Expected outcome |
|---|---|
| K1 private unavailable, uncompromised | K2 issuance succeeds; old valid K1 tokens verify while trusted |
| K1 private compromised, backup intact | Restore refuses signing or trusting K1 |
| Newly created K2 accidentally shares `kid` | Fingerprint/key-material binding avoids confusing K1 and K2 |
| K2 published while RS holds stale cache | Rollout/fallback policy handles RS lag cleanly |
| AS signs K2 JWT with valid issuer/audience | RS verifies signature and enforces business policy |
| Unexpired K1 JWT after K1 marked `BLOCKED` | RS rejects per key trust |
| K1 JWT with backdated `iat` prior to compromise | Cannot bypass emergency distrust |
| K1 present in older JWKS backup | Reconciliation never re-trusts K1 |
| `alg=none` or unregistered algorithm | RS rejects |
| JWT `jku` points outside trusted issuer | RS never fetches or trusts external key source |
| K2 JWT targeted at another API's audience | RS rejects |
| K2 JWT has scope, wrong tenant resource | Resource authorization denies |
| Newly scaled RS missing latest trust tombstones | Readiness/fail-closed prevents serving sensitive traffic |
| KMS `Sign` role compromised | IAM revoked, audits reviewed, key trust updated |

### 21.4. OAuth/OIDC grants, refresh tokens, and client keys

| Scenario | Expected outcome |
|---|---|
| R1 marked `USED` prior to DB backup restore | AS refuses R1 as `ACTIVE` |
| Refresh family F1 `REVOKED` post-snapshot | F1 stays `REVOKED` after journal replay |
| User U1 disabled post-snapshot | AS/RS enforce updated security epoch |
| Client registration C1 disabled | AS blocks token issuance for stale registration |
| OIDC ID token signing key K1 compromised | RP trust policy rejects forged K1 ID tokens |
| `private_key_jwt` client rotated C1 -> C2 | AS restores matching client public key version |
| mTLS client certificate revoked | Restoring metadata does not re-trust revoked cert |
| Device DPoP holder key lost | Rebind/re-authorize per policy; never export shared keys |
| Single-use authorization code consumed pre-restore | Cannot be redeemed again from stale snapshot |
| Expired PKCE request state | Never restored as valid authorization |
| Opaque token introspection post-restore | Active state matches grant/token revocation state |
| Unexpired access JWT for revoked grant | RS honors revocation policy within target SLO |

### 21.5. Disaster recovery and chaos testing

| Test | Expected result |
|---|---|
| Region A KMS offline | Failover or key replacement meets RTO without cross-issuer signing |
| Entire Region A datacenter lost | Recovery chain has zero circular dependency on lost site |
| One backup custodian unavailable | Quorum recovers per policy or fails clearly |
| Security journal replay stalled | AS issuance stays disabled rather than using stale state |
| Region B receives `ACTIVE v11` snapshot after `BLOCKED v12` | Never resurrects key or grant |
| Broker delivers duplicate/out-of-order events | Idempotent processing; versions never regress |
| CDN/JWKS cache still serves compromised K1 | RS policy blocks K1; propagation monitored |
| Restored key registry missing `keyPurpose` | Blocks arbitrary key activation |
| Restoring HSM onto incompatible firmware | Caught in pre-incident drills |
| Physical backup lost or stolen | Confidentiality and recovery response meet policy |
| Backup storage deleted by ransomware | Immutable/offsite recovery path survives |
| Restoring 30-day-old backup | Revocation/policy journal does not rewind 30 days |
| Failover issuer changes DNS/hostname | `iss` and trusted metadata remain consistent |
| New K2 missing from RS JWKS | Rollout/failure handling never silently accepts unverified tokens |
| RS loses connectivity to key-trust source | Freshness deadline triggers fail-closed per risk policy |
| Recovery succeeds while auditing is disabled | Never marked complete where policy requires audit logs |

### 21.6. Meaningful verification criteria

Every DR drill should leave verifiable evidence answering:

1. **Who** executed the restore and confirmed approvals/quorum?
2. **Which keys** were restored/generated, and do fingerprints and purposes match?
3. **Which datasets** decrypted cleanly and which must remain unreadable?
4. **Which JWTs** were accepted or rejected by RSs/RPs post-recovery?
5. **Which security events** occurred after the snapshot and replayed cleanly?
6. Are **client/grant/refresh family states** accurate?
7. Did measured **RTO/RPO** hit targets?
8. Are logs and test artifacts clean of raw keys and production tokens?

Never test a single server and declare every node and region safe. Include scenarios for **cold bootstrap, stale caches, network partitions, older snapshots, and compromised key tombstones**.

## 22. Reasoning scenarios

### Scenario A — Full DB backup, missing KEK

Operations holds a complete Orders DB backup with ciphertext and wrapped DEKs, yet KEK v7 was permanently deleted with no recovery path.

**Question:** Can the data be recovered?

**Answer:** Likely **not**. Wrapped DEKs require KEK v7 to unwrap; ciphertext backups and metadata cannot regenerate missing key material. Confirm provider-native recovery guarantees before ever promising data restoration.

### Scenario B — Private signing key lost without compromise

The AS loses `K1_private`, RSs hold `K1_public`, and valid access tokens still have 10 minutes remaining.

**Question:** Must `K1_private` be recovered for RSs to continue verification?

**Answer:** No. Public K1 suffices to verify existing token signatures while K1 remains trusted. The AS can generate K2 and switch issuance over, publishing K2 public to RSs beforehand or per rollout policy.

### Scenario C — Private signing key leaked

`K1_private` was exfiltrated from backup storage. An operator wants to restore K1 from last week's backup because its integrity signature verifies cleanly.

**Question:** Does that make K1 safe again?

**Answer:** No. That backup contains **the same key material K1** the attacker already holds. Distrust K1, generate a fresh K2, and fix the backup pipeline.

### Scenario D — JWKS updated, RS still caching old key

AS switches to K2 and updates JWKS; Orders API still caches `K1_public` locally.

**Question:** If K1 was compromised, is recovery done?

**Answer:** No. Orders API can still accept forged K1 JWTs until key distrust takes effect. Invalidate/override trust state and verify every verifier.

### Scenario E — Changing only `kid`

The AS updates a signer's `kid`, while the KMS reference still points to the same private bytes K1.

**Question:** Is this key rotation?

**Answer:** No. The cryptographic identity remains K1. Generate genuinely new key material and check public fingerprints rather than treating aliases/`kid` strings as proof of rotation.

### Scenario F — One operator can back up and restore everything

An administrator can export keys, download backups, purge audits, edit JWKS, and activate keys.

**Question:** What is the risk?

**Answer:** An insider or hijacked account could exfiltrate keys to forge tokens or plant an attacker key in the trust set undetected. Enforce separation of duties, quorum, IAM least privilege, and independent auditing.

### Scenario G — Non-exportable HSM key

K1 was created as non-exportable. A script proposes calling `exportPrivateKey()` for DR backups.

**Question:** Should we weaken policy to export PEMs?

**Answer:** No. Evaluate provider-native HSM recovery/replication or new-key failover. Recovery means restoring controlled sign/decrypt capability, not handing operators raw secret bytes.

### Scenario H — Multi-region key replica exists, grant store lags

Region B can already sign JWTs with K2, while Client X was disabled in Region A and B has not synced that change yet.

**Question:** Should the AS start issuing tokens immediately?

**Answer:** Not while grant/client policy state is stale. Signing readiness never proves authorization state validity. Replay/reconcile the security journal and enforce issuance readiness gates.

### Scenario I — Restoring a `USED` refresh token back to `ACTIVE`

Alice rotated R1 to R2. DR restores an old snapshot showing R1 as `ACTIVE`.

**Question:** Where is the flaw?

**Answer:** Restoration rewound refresh family state, reopening replay risk. Replay rotation/security events or invalidate grants that cannot be consistently reconstructed.

### Scenario J — Security blocked K1 after snapshot

A 09:00 registry backup lists `K1 ACTIVE version=10`. At 10:00 K1 leaks and becomes `BLOCKED version=11`. At 11:00 the 09:00 backup is restored.

**Question:** May the API launch with K1 `ACTIVE`?

**Answer:** No. Replay the authoritative v11 tombstone and verify AS/RS block K1 before passing readiness.

### Scenario K — Missing ciphertext AAD

AES-GCM ciphertext C1 and the KEK survive, yet the app changed its AAD format without storing encryption schema versions.

**Question:** Why does decryption fail?

**Answer:** AEAD authentication requires exact AAD alignment. Metadata/schema versioning is part of the recovery artifact; never disable tag verification to "salvage data."

### Scenario L — Rewrapping after DEK compromise

An attacker copied DEK D1. The team merely rewraps D1 from KEK1 to KEK2 and declares the dataset secure.

**Question:** Are they right?

**Answer:** No. D1 is still the DEK the attacker holds; rewrapping does not remove their ability to decrypt data encrypted with D1. Evaluate full re-encryption under D2 and exposure assessment.

### Scenario M — Old key v3 still needed by archives

Active Orders DB uses KEK v7, yet a 2024 archive holds DEKs wrapped with KEK v3.

**Question:** Can v3 be deleted since rotation to v7 finished?

**Answer:** Not if the archive still requires recovery. Maintain a key dependency inventory and finish verified rewrapping/re-encryption before retiring or deleting v3.

### Scenario N — Cannot authenticate to DR because primary IdP is down

KMS recovery approvals require logging in through the production IdP—which is part of the failed infrastructure under recovery.

**Question:** What is missing?

**Answer:** Recovery bootstrapping has a circular dependency. Establish a hardened, audited, regularly rehearsed break-glass/quorum recovery identity path.

### Scenario O — Lost HSM unseal shares

An HSM relies on M-of-N shares, yet multiple custodians left the company and remaining shares fail to meet quorum.

**Question:** Is the backup recoverable?

**Answer:** Not if the recovery ceremony cannot execute. Maintain custody succession, periodic quorum drills, and HSM vendor contingency procedures.

### Scenario P — Sharing public JWKs with RS

Orders API fetches a JWKS containing RSA `n`, `e`, and `kid`.

**Question:** Is that a private key leak?

**Answer:** No. Public verification keys are intentionally shared—still verify JWKS carries no private parameters and has not been substituted by an attacker.

### Scenario Q — Backing up refresh tokens in plaintext

A backup operator dumps a CSV of raw refresh tokens to "simplify recovery."

**Question:** What is the risk?

**Answer:** Anyone reading that backup obtains live bearer credentials to mint tokens within AS boundaries. Back up hashed/HMAC-digested verifiers and grant-family state instead, secured like secrets.

### Scenario R — Intact backup tampered before signing

A backup decrypts cleanly and passes pipeline signature verification, yet the backup pipeline had been compromised prior to snapshot creation.

**Question:** Is data integrity guaranteed?

**Answer:** Not fully. The signature proves the backup passed through the signing key/pipeline, not that the pipeline itself remained uncompromised. Require audits plus independent provenance/consistency validation.

### Scenario S — Nonce counter reset on restore

An AES-GCM service uses a counter IV with one DEK; restoring rewinds the counter to an older value.

**Question:** What is the danger?

**Answer:** Reusing a nonce under the same key is a severe cryptographic failure. Recovery must preserve nonce uniqueness or switch safely to fresh DEKs/nonces.

### Scenario T — Lost client DPoP key

A native app stores its DPoP private key in a non-exportable hardware keystore; the device resets and wipes the key.

**Question:** Should the server keep a plaintext backup copy of the DPoP key to restore it?

**Answer:** Usually incompatible with device-binding objectives. Have the client generate a new key and reauthorize/rebind tokens per mobile security policy—servers can manage recovery UX without holding device private keys.

### Scenario U — Rotated client `private_key_jwt` key

A client holds new `C2_private`, while DR AS restored an old registration holding only `C1_public`.

**Question:** Should the AS simply trust an arbitrary `C2_public` bundled inside the client's assertion?

**Answer:** No. Restore the authoritative versioned client registration/JWKS binding or perform key rollover through a separate authenticated channel.

### Scenario V — Wrapped DEK backup stolen while wrapping key remains safe

Attackers exfiltrate wrapped DEK blobs and ciphertext without KEK/KMS `Decrypt` access.

**Question:** Was plaintext data definitely exposed?

**Answer:** Not from stolen blobs alone; proper encryption protects confidentiality as long as the KEK stays safe. Still investigate permissions, algorithms, contexts, metadata exposure, and long-term risk.

### Scenario W — Key backup leaked into SIEM

A restore script prints the full KMS decrypt payload into a SIEM accessible to far more staff than the HSM.

**Question:** What should you do?

**Answer:** Halt and redact logging, treat exposed key material as potentially compromised, rotate/distrust per key class, audit retained log copies, and harden the logging pipeline.

### Scenario X — Unverified backups that were never test-restored

Backup jobs reported SUCCESS for 12 months, only for a real drill to reveal newer HSM firmware cannot restore old blobs.

**Question:** What metric failed?

**Answer:** Equating backup creation with recoverability. Run periodic restore drills on compatible target environments, testing cryptographic canaries and RTO/RPO.

### Scenario Y — Cryptographic erasure undermined by old backups

A system claims data deletion via DEK destruction, yet legacy backups still retain plaintext DEKs capable of decrypting data.

**Question:** Was cryptographic erasure achieved?

**Answer:** Not against copies that remain decryptable. Align data/key backup retention and destruction policies with legal holds and compliance rules.

### Scenario Z — Recovering keys off a compromised production host

An AS host was breached, and ops copies a private key file straight off that host into DR.

**Question:** What is wrong?

**Answer:** Zero trusted provenance, and the key may already have been copied. Use trusted backup/recovery sources, isolate compromised hosts, mint new keys unless K1 secrecy can be proven, and audit RS key trust.

## 23. Playbook: disaster recovery for key management

This playbook separates **disaster recovery** from **security incident containment**. Both may overlap during an event, yet rapid restoration must never mark leaked keys as trusted.

### 23.1. Step 1 — Establish scope, objectives, and incident nature

Ask:

1. Is this purely KMS/HSM **availability loss**, or is there evidence of **compromise**?
2. Which keys are impacted: signing, decryption/KEK, HMAC, client auth, DPoP/mTLS, or session secrets?
3. Which issuers, audiences, ciphertext datasets, clients, and RPs/RSs depend on them?
4. What RTO/RPO and security freshness SLOs apply?
5. Could key material have been exported? Who holds `Sign`/`Decrypt`/`Restore` rights?
6. Are backup/quorum/HSM recovery prerequisites intact?

Decision matrix:

| Incident | Priority |
|---|---|
| KMS region offline, no compromise | Fail over or mint new key while keeping trust intact |
| Signing key leaked via backup | Contain signing capability, distrust key, mint replacement |
| Encryption KEK lost | Preserve ciphertext and locate recovery path; do not delete usable backups |
| Encryption KEK leaked | Assess confidentiality exposure; rotate/rewrap/re-encrypt as appropriate |
| Token/grant store rolled back | Halt issuance, replay security state or invalidate grants |
| JWKS publisher compromised | Restore trusted metadata and validate RS/RP trust |

### 23.2. Step 2 — Isolate the recovery environment

- Operate on approved, hardened, network-segmented, audited recovery infrastructure.
- Authenticate operators via working fallback identity paths if the primary IdP is down.
- Enforce required approvals/quorums matching key sensitivity and risk.
- Never grant backup storage broader or public access beyond production bounds.
- Never restore production private keys onto laptops or shared dev environments.
- Never paste raw private keys into support tickets, chat, or shell histories.

### 23.3. Step 3 — Verify backup provenance and version

~~~text
verifyBackup():
    identify expected backup by trusted registry
    verify manifest signature/attestation from trusted root
    verify artifact digest and encryption metadata
    match key purpose, issuer, algorithm, fingerprint
    verify backup age against RPO
    check key compromise/revocation tombstones
    verify wrapped blob compatible with recovery HSM/KMS
    document operator approval and audit correlation
~~~

Manifest integrity may fail or derive from a breached pipeline. When in doubt, never "skip verification just to restore faster"—escalate for controlled incident/security sign-off.

### 23.4. Step 4 — Restore key usability

**For signing keys:**

- Restore K1 via provider-native flows **only if K1 remains trusted**.
- Otherwise, or if K1 was compromised: create a **new K2**, publish its trusted public key, and switch issuance.
- Confirm RSs/RPs see K2 and enforce policy on K1.

**For data encryption KEK/DEKs:**

- Unwrap/recover inside HSM/KMS under proper approvals.
- Verify key versions and ciphertext dependencies.
- Run canary fixture decryption with exact IV/AAD/tag.
- Never spill plaintext DEKs to files or logs.
- Execute rewrapping/re-encryption per migration policy once recovery stabilizes.

**For client/device keys:**

- If non-exportable and lost, re-issue, update registration/PKI/bindings, and trigger reauthorization as needed.
- Never extract private keys off another device to share if doing so breaks sender constraints.

### 23.5. Step 5 — Restore security state *before* enabling token issuance

~~~text
DB/grant snapshot restored         YES
Latest revocation journal replay   YES
Refresh family USED/REVOKED        CONSISTENT
Client/subject disabled states     CONSISTENT
Key compromised tombstones         PRESERVED
Issuer/JWKS trust policy version   FRESH
OAuth client registrations         VERIFIED
Token endpoint issuance            ENABLE only after all gates
~~~

If journals are missing or state reliability fails, apply **targeted forced reauthentication, re-consent, and invalidation** rather than issuing tokens from incomplete security snapshots.

### 23.6. Step 6 — End-to-end validation

1. Can KMS sign/decrypt accurately for each key purpose?
2. Do RSs verify K2 JWTs with exact `iss`/`aud`/`alg`/`typ`?
3. Are compromised K1 JWTs rejected across **every** relevant RS/RP?
4. Are tokens with valid scopes still denied across tenant boundaries?
5. Do canary ciphertext fixtures decrypt cleanly with restored key versions?
6. Are tampered ciphertexts, tags, and AADs rejected with zero plaintext fallback?
7. Are `USED`/`REVOKED` R1 refresh tokens rejected?
8. Have key/client/subject policies converged across all regions?
9. Are logs, traces, and test outputs clean of secrets?
10. Do metrics report actual RTO/RPO and any lagging regions?

Never declare **RECOVERY_COMPLETE** solely from a single `KMS Sign OK` or JWKS HTTP 200.

### 23.7. Step 7 — Controlled traffic restoration with monitoring

Roll out via canaries and throttles per risk policy. Watch:

- Token issuance failures and JWT rejections broken down by key version.
- Anomalous introspection and refresh failures.
- KMS `Sign`/`Decrypt` rates per principal, key, and region.
- JWK cache and trust-policy version lag.
- Data decryption integrity/tag errors.
- Business authorization violations.
- Consumer event/revocation lag and stale regions.

Any rollback must be an **approved operational rollback**, never reinstating `COMPROMISED` keys or `REVOKED` grants.

### 23.8. Step 8 — Postmortem and recurrence prevention

- Identify why the backup/restore path failed or exposed secrets.
- Update the threat model, RTO/RPO targets, and key dependency inventory.
- Harden key origin, IAM, backup encryption, key policies, and auditing.
- Review threshold custody and approver succession.
- Track any ciphertext archives still pinned to older key versions.
- Automate synthetic restore testing, key-trust canaries, and security journal reconciliation.
- Review backup retention/destruction against regulatory and operational needs.

**Recovery means more than bringing availability back; it means restoring the exact trust model with zero security regression.**

## 24. Production checklist for key backup and recovery

### 24.1. Design and classification

1. **Inventory:** track every signing, verification, JWE, KEK, DEK, HMAC, client, DPoP/mTLS, and session secret.
2. **Purpose:** isolate issuers, environments, key uses, and algorithms; prevent accidental key reuse.
3. **Recoverability:** match backups, native HSM recovery, replication, or rekey/reauthorization to each key class.
4. **Data lifetime:** map which ciphertext/archives depend on which key version before retiring anything.
5. **RTO/RPO:** set explicit targets for signing, decryption, grants, and security state.
6. **Threat model:** separate key loss, key compromise, `Sign` abuse, and JWKS publisher compromise.

### 24.2. Backup protection

7. **No raw export:** keep plaintext private keys, KEKs, and DEKs inside trust boundaries wherever possible.
8. **Wrapping:** protect key backups with KMS/HSM/provider-native encryption or wrapping.
9. **Separation:** keep backup blobs and recovery/wrapping credentials under distinct access controls.
10. **Approvals:** enforce technical quorum/dual control separating backup operators from key custodians.
11. **Integrity:** sign/attest manifests with trusted key fingerprints, issuers, purposes, versions, and algorithm metadata.
12. **Isolation:** use offsite/immutable storage and isolated DR test environments matching your threat model.
13. **Audit:** record metadata for every backup, export, restore, `Sign`, and `Decrypt` without raw secrets.
14. **Retention:** protect archives through required lifespans while honoring deletion/crypto-erasure policies consistently.

### 24.3. Safe restoration

15. **Dependency chain:** maintain break-glass identities, quorums, and HSM/KMS recovery independent of the primary IdP.
16. **Compatibility:** confirm real restore support across provider, region, key origin, firmware, and algorithms.
17. **Metadata:** retain key references, fingerprints, encryption AAD/IV/tags, wrapped DEKs, and schema versions.
18. **Anti-rollback:** never flip `COMPROMISED -> ACTIVE` or `USED/REVOKED -> ACTIVE` from stale snapshots.
19. **Security journal:** replay authoritative revocations/events past high-watermark before enabling service.
20. **Issuance:** AS signs strictly with trusted keys once grants, clients, and subjects are fresh.
21. **JWKS:** publish trusted public keys and drop compromised keys across every RS/RP.
22. **Encryption:** validate decryption with synthetic canaries matching exact key version, IV, AAD, and tag.
23. **Multi-region:** ensure DR regions fail closed rather than running on stale key trust beyond freshness budgets.
24. **Authorization:** RSs keep enforcing audience, scope, principal, action, resource, and tenant checks post-recovery.

### 24.4. Operations and testing

25. **Drills:** rehearse restores regularly, simulating region loss, lost shares, stale caches, and network partitions.
26. **Canaries:** verify K1 rejection / K2 acceptance in emergencies, plus wrapped-DEK/ciphertext decryption.
27. **Chaos:** test broker stalls, out-of-order/duplicate events, stale snapshot restores, and cold node bootstrap.
28. **Observability:** track real RTO/RPO, journal lag, key-trust SLOs, and anomalous KMS calls.
29. **Failure mode:** fail closed on unverified trust/state per risk policy rather than defaulting to `ACTIVE`.
30. **Incident response:** maintain playbooks for **compromised backups**, not just compromised production hosts.

### 24.5. Quick decision flow

~~~mermaid
flowchart TD
    A[Need to recover key usability] --> B{Suspected compromise?}
    B -- Yes --> C[Never restore trust in old key]
    C --> D[Contain sign/decrypt capability + generate new key]
    D --> E[Distrust or re-encrypt/rebind per purpose]
    B -- No --> F{What is the key used for?}
    F -- Sign JWT --> G[Native recovery or new K2 signer]
    F -- Decrypt ciphertext --> H[Restore required KEK/DEK version]
    F -- Client/device binding --> I[Controlled restore or re-enroll/rebind]
    G --> J[Restore registry and security journal]
    H --> J
    I --> J
    E --> J
    J --> K{Trust state/grants/ciphertext dependencies intact?}
    K -- No --> L[Fail closed or quarantine recovery]
    K -- Yes --> M[End-to-end crypto + auth tests]
    M --> N[Controlled rollout and audit]
~~~

### 24.6. One-minute summary

~~~text
Backup:
    Protected copy or recovery mechanism exists.

Recovery:
    Accurately restores both capability and trust state.

Signing key lost without compromise:
    Roll signing to a new key; old public key still verifies valid tokens.

Signing key compromised:
    Never restore trust just because an older backup is intact.

Encryption key/KEK lost:
    Ciphertext may remain unreadable despite intact database backups.

Wrapped DEK + ciphertext:
    Requires matching KEK/version/AAD/nonce/tag and decryption rights.

Stale refresh/grant/key trust snapshot:
    Must replay security journal; never resurrect REVOKED/COMPROMISED.

KMS/HSM:
    Non-exportable helps, yet Sign/Decrypt IAM roles can still be hijacked.

Recovery complete:
    Requires proving keys, grants, RS/RPs, and data match expected state.
~~~

**Conclusion:** **Key backup and recovery** balances **recoverability** against **secrecy and key provenance**. For issuer signing keys, non-compromised private key loss can often be resolved through a replacement signer and trusted public-key rotation; once compromised, restoring an old copy **never makes a key safe again**. For JWE, KEKs, and DEKs, lacking a viable recovery path can render ciphertexts permanently unreadable even when databases are backed up cleanly. OAuth/OIDC systems must also recover **grants, refresh families, revocation journals, issuer metadata, and RS trust** consistently. Sound plans rely on KMS/HSM-native recovery or secure wrapping, versioned keys, quorums, least privilege, periodic restore drills, and **never allowing stale snapshots to resurrect a `COMPROMISED` key**.

## References

- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key purposes, lifecycles, protection, recovery, and compromise.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): recovery planning, backups, testing, and RTO/RPO.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM, IVs/nonces, authentication tags, and security requirements.
- [NIST SP 800-38F — Methods for Key Wrapping](https://csrc.nist.gov/pubs/sp/800/38/f/final): key wrapping and protection of key material.
- [FIPS 140-3 — Security Requirements for Cryptographic Modules](https://csrc.nist.gov/pubs/fips/140-3/final): requirements for cryptographic modules and HSM security.
- [RFC 3394 — Advanced Encryption Standard (AES) Key Wrap Algorithm](https://www.rfc-editor.org/rfc/rfc3394): AES Key Wrap under applicable profiles.
- [RFC 5649 — AES Key Wrap with Padding](https://www.rfc-editor.org/rfc/rfc5649): padded key wrapping.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and JOSE headers.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): token encryption and key management.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, public/private fields, and key identifiers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): token claims, `exp`, `iat`, `jti`, and JWT semantics.
- [RFC 7638 — JWK Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): public key identification by thumbprint.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): key/algorithm/issuer binding and validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation and audience.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, RS, grants, access/refresh tokens, client credentials.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token protection, refresh rotation, and replay defenses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): OAuth token/grant revocation semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token state, introspection, and caching.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): client holder private keys and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, OP signing, issuer/subject, and clients.
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoders, trusted issuers, and token validators.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): token issuance, JWK management, and grant lifecycle.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key classification, storage, backup, rotation, and compromise.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secrets lifecycle, access control, backup, and recovery.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): algorithms, keys, encryption at rest, and lifecycle management.
