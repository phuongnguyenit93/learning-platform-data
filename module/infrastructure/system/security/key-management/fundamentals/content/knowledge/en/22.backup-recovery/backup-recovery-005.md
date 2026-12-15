# Key Recovery — Securely Recovering Cryptographic Keys After Loss or Incidents

> **Chapter:** Backup and recovery  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what **key recovery** is and distinguish it from data restoration, service recovery, key rotation, and key re-creation.
2. Identify what data must be backed up alongside keys: **ciphertext, wrapped DEKs, key references, algorithm parameters, AAD schemas, metadata, and recovery evidence**.
3. Distinguish **key material backup, HSM/KMS replication, escrow, key wrapping, key import, and provider-managed backup recovery**.
4. Design recovery for **KEKs, DEKs, private keys, HMAC keys, signing keys, and TLS/session secrets** by purpose rather than applying a one-size-fits-all plan.
5. Explain why **losing a key can mean permanent data loss**, even when backup ciphertext remains intact.
6. Evaluate **non-exportable keys, HSM backup domains, KMS multi-region/replication, and provider-specific recovery**.
7. Apply **dual control, split knowledge, quorum/M-of-N, separation of duties, and recovery ceremonies**.
8. Build plans for **RTO/RPO, recovery inventories, key dependency graphs, DR sites, offline materials, and break-glass access**.
9. Execute recovery in sequence with authentication, approvals, key attribute verification, test decryption, and auditing.
10. Distinguish **key loss, key corruption, key compromise, accidental deletion, and cryptographic erasure**, choosing the proper response.
11. Design SQL inventories, Java abstractions, negative tests, DR drills, and checklists to prove recoverability.
12. Recognize when recovery is impossible and communicate that limitation accurately without fabricating replacement keys in place of old ones.

## 2. What is Key Recovery?

**Key recovery** is the process of restoring the usability of **the exact key material or key resource previously generated and protected**, after part of the key management system is lost, corrupted, unavailable, or needs restoration in a DR environment.

The objective is not merely obtaining a new key with the same algorithm. The objective is retrieving **the exact historical key** when legacy data depends on it, or restoring an equivalent key usage path per approved architecture and policy.

For example: a database backup contains ciphertext encrypted under DEK-X, and DEK-X is wrapped under KEK-A. If database restoration succeeds yet **KEK-A and all valid recovery paths are lost**, the application may be unable to unwrap DEK-X. Backup bytes still exist, yet cannot be decrypted.

```mermaid
flowchart TD
    B["Restore database / object backup"] --> C["Ciphertext + nonce/tag + wrapped DEK"]
    C --> D["Resolve historical KEK reference"]
    D --> E{"Key resource/material recoverable?"}
    E -->|"Yes"| F["Authorized unwrap / import"]
    F --> G["Verify key attributes and AEAD tag"]
    G --> H["Data restored"]
    E -->|"No"| I["No valid recovery path"]
    I --> J["Data may be permanently unavailable"]
```

### 2.1. Key Recovery Is Not Creating a New Key

If DEK-X is completely lost, generating DEK-Y does not enable DEK-Y to decrypt ciphertext-X:

```text
Ciphertext-X = AEAD_Encrypt(DEK-X, nonce-X, AAD-X, plaintext)

Generate DEK-Y:
  AEAD_Decrypt(DEK-Y, nonce-X, AAD-X, Ciphertext-X)
  -> authentication failure / decryption failure
```

DEK-Y can protect only **new data** or data already recovered via a valid path and re-encrypted.

### 2.2. Recovery Differs from Rotation and Re-Encryption

| Operation | Objective | Is Old Key Material Needed? | Old Ciphertext |
| --- | --- | --- | --- |
| **Key recovery** | Restore historical key/resource or lost usability | **Yes**, when restoring exact key | Usually unchanged |
| **Data restore** | Restore ciphertext/database/objects from backup | Not necessarily | Restores bytes/metadata |
| **Key rotation** | Use new key for future operations | Not strictly required to generate new key | Does not change automatically |
| **DEK rewrap** | Wrap same DEK under new KEK | Requires unwrapping DEK or provider rewrap | Data ciphertext unchanged |
| **Re-encryption** | Re-encrypt data under new DEK/profile | Requires decrypting source via old key or recovery path | Produces new ciphertext |
| **Key re-creation** | Generate a fresh key | Does not recover old key | Cannot open old ciphertext |
| **KMS replication** | Maintain key resource/availability in another region | Provider-dependent | Does not automatically restore all data |

### 2.3. Three Questions Before Starting Recovery

1. **What needs recovery?** Key material, HSM partition, KMS key resource, access policy, DEK wrapper, certificate, or only a single data object?
2. **Which data depends on it?** Active records, object versions, backups, archives, replicas, recipients, and legal holds?
3. **Which recovery path is permitted?** Provider backup/replication, HSM backup domain, wrapped recovery blob, escrow/quorum, or alternate authorized key recipient?

Until these are answered, do not begin importing or overwriting key resources.

## 3. Why Key Recovery Matters

### 3.1. Encryption Creates Key Dependency

When a system encrypts data, it shifts dependency from plaintext storage to **ciphertext + key availability**. This means:

- Ciphertext backups without a key recovery path can be useless.
- KMS/HSM outages can render all data unreadable.
- Accidentally deleting a KEK can affect vast numbers of wrapped DEKs.
- Losing a decryption private key can render historical encrypted messages unrecoverable.
- A compromised key backup can create an out-of-band decryption path outside production.

**Recoverability is a property of the entire key management system**, not merely a "database backed up" checkbox.

### 3.2. Availability and Confidentiality Can Conflict

- Keeping too few recovery key copies risks **data loss**.
- Keeping too many key copies or overly broad escrow increases **attack surface**.
- Letting a single administrator recover keys unilaterally breaks dual control.
- Restoring an old compromised key can reopen an attack vector.
- Destroying recovery material prematurely can render backups unrestorable.

Design must define **who can recover, under what circumstances, how many approvers are required, which keys are recoverable, within what timeframe, and how all actions are logged**.

### 3.3. Key Recovery Does Not Promise Every Key Is Recoverable

Some keys are designed to be **impossible to export or back up conventionally**. Some session keys are short-lived and need no recovery; some private keys stay inside HSMs; some keys are intentionally destroyed for cryptographic erasure.

Policy must explicitly classify:

- **Recoverable by design:** has tested backup/replication/escrow.
- **Re-creatable:** a new key can be generated without decrypting legacy data.
- **Non-recoverable by design:** key loss equals data loss; owner-accepted.
- **Recoverable only by provider:** relies on KMS/HSM provider DR mechanisms.
- **Historical verification only:** private signing key needs no restoration, while public key/certificate evidence must be retained.

## 4. Key Classification and Recovery Requirements

Not every key type requires the same strategy.

| Key Type | Function | Recovery Considerations |
| --- | --- | --- |
| **KEK** | Wraps/unwraps DEKs | Provider backup/replication, HSM backup domain, recovery controls, EDK dependencies |
| **DEK** | Directly encrypts data | Wrapped DEK, key context, object metadata, authorized unwrap |
| **RSA private decrypt key** | Decrypts encrypted keys/messages sent to public key | Private key backup/restore or retaining historical key versions per retention |
| **Signing private key** | Signs documents/tokens/code | Recover only when continuing to sign under the exact identity is required; extremely strict protection |
| **HMAC key** | Generates/verifies MACs | Recover if needed to verify historical records or sustain protocol; key versioning |
| **TLS server private key** | Authenticates server during handshakes | Certificate/private key recovery or reissuing certificates per trust model |
| **TLS traffic/session key** | Protects single-session traffic | Usually needs no restoration; protocol regenerates session keys |
| **KDF master secret** | Derives multiple subkeys | Recover if child keys are not stored separately; large blast radius |
| **Recovery/escrow key** | Recovers other keys | Quorum, split knowledge, offline protection, auditing |
| **Password-derived key** | Protects data from passwords | Password/KDF metadata/recovery design; cannot derive lost passwords back from key backups |

### 4.1. KEK Recovery Carries Large Blast Radius

One KEK can wrap millions of DEKs. Losing a KEK can make numerous objects unreadable; exposing a recovery copy of a KEK widens decryption scope.

Thus KEK recovery requires:

- Identified owner/custodian.
- Actual key material identity/version.
- Provider/HSM backup method.
- Independent, protected backup domain.
- Recovery approvals and auditing.
- Inventory of dependent EDKs.
- Periodic restore testing.
- Replacement procedures upon compromise rather than simple restoration.

### 4.2. DEK Recovery Usually Flows Through Wrapped DEKs

In envelope encryption, apps typically store an **EDK (encrypted data key)** alongside data ciphertext. When reading:

1. Resolve exact KEK/key version.
2. Authorize workload/tenant/object.
3. Unwrap EDK via KMS/HSM.
4. Receive plaintext DEK or key handle per API.
5. AEAD decrypt/verify with exact nonce/AAD/tag.

If the EDK remains intact yet the KEK is lost without a recovery path, the DEK may be unrecoverable.

### 4.3. Signing Keys and Verification Keys Differ

A signing private key may need protection to continue signing under the same identity, whereas **historical signature verification** typically requires public keys, certificate chains, timestamps, and revocation evidence—not retaining the private key solely to verify.

Never restore a signing private key merely to verify old signatures. If a private signing key is compromised, restoring an old backup reintroduces the exposed key.

### 4.4. TLS/Session Keys

Traffic keys are normally derived per handshake/session and key schedule. Usually DR does not require restoring old traffic keys; it requires restoring **certificates/private keys, trust configs, KMS dependencies, and ability to establish new sessions** per protocol.

If an application has packet capture/forensic requirements, retaining session secrets falls under a distinct policy carrying dedicated risks and should never be enabled as an ad-hoc recovery shortcut.

## 5. Distinguishing Data Backup, Key Backup, and Key Replication

### 5.1. Data Backup

Stores data copies: ciphertext, EDKs, nonces, tags, AAD schemas, key references, business metadata, object versions, and transaction states.

Data backups **do not contain decryption capability on their own**. They require accurate key resources and metadata.

### 5.2. Key Backup

Stores a recovery mechanism for key material or key resources via **provider/architecture-approved mechanisms**. Examples include HSM backup blobs protected by a backup key inside another backup domain.

Do not equate "exporting a raw key to a file and locking it on a USB drive" with secure key backup.

### 5.3. Key Replication

Maintains keys/resources in another region or domain to boost availability. Replication may sync key material/state/policy per provider semantics, yet:

- Is not necessarily an independent backup.
- Deletions/disables/policy corruption can replicate across.
- Replication does not automatically protect against compromised administrators.
- Multi-region aliases may carry different semantics.
- A replica does not replace offline/immutable recovery if the threat model demands it.

### 5.4. Key Escrow

An authorized party holds recovery material/secrets to enable recovery under predefined conditions. Escrow supports availability and legal/business continuity yet increases the number of people/paths able to recover keys.

Specify **who the escrow agent is, which secrets are escrowed, purpose, conditions, quorum, retention, auditing, and destruction procedures**.

### 5.5. Key Wrapping

Protects key material using a wrapping key/recipient key. Wrapped keys can be stored alongside data backups or moved across recovery channels. However, a wrapped blob is useful only if the **wrapping key remains recoverable** and algorithms/contexts/key attributes are preserved accurately.

```mermaid
flowchart LR
    D["Data ciphertext + metadata"] --> DB[("Data backup")]
    E["Wrapped DEK / EDK"] --> DB
    K["KEK resource"] --> P["KMS/HSM"]
    P --> R["Approved key backup / replication / escrow"]
    R --> DR["Recovery domain"]
    DB --> DR
    DR --> U["Authorized recovery + unwrap"]
    U --> V["Verify decrypt and restore"]
```

## 6. Backup Hierarchy: Protecting Keys That Protect Keys

### 6.1. A Backup Layer Needs a Root of Trust

Example hierarchy:

```text
Provider / HSM root security boundary
  -> HSM backup domain key (provider-managed or approved)
      -> Backup blob for KEK-A
          -> KEK-A wraps DEK-1, DEK-2, DEK-3
              -> DEKs encrypt data objects
```

If a backup blob is encrypted under another backup key, **that backup key is also a dependency**. If all layers sit under the same account/admin/domain, a single compromise exposes both data and the recovery path.

### 6.2. Avoid Creating Unbreakable Circular Dependencies

Flawed example:

```text
RecoveryKey-A encrypts BackupKey-B
BackupKey-B encrypts RecoveryKey-A
```

Neither key can bootstrap recovery. Every hierarchy requires an explicit **root trust/recovery procedure**, potentially within an HSM/provider-managed boundary or an approved split-knowledge ceremony.

### 6.3. Backup Domains Must Be Isolated

Architectural options:

- Dedicated HSM backup domain.
- Independent account/subscription/project.
- Administrative identities separated from production.
- Physically controlled offline backup media.
- Immutable storage/WORM for backup artifacts.
- Multi-person access and separate audit channels.
- Recovery site in a separate geographic region per BCP/DR policy.

Never keep all key backups in the same bucket/account deletable by a compromised production admin.

### 6.4. Backup Keys Are Not Shared Master Passwords

A single master secret opening every backup creates an enormous blast radius. If a root recovery secret is needed, enforce controls such as **split knowledge, quorum, hardware protection, rotation, custody, and emergency procedures**.

## 7. HSM/KMS: Recovery Mechanisms Are Provider-Dependent

### 7.1. Non-Exportable Does Not Mean Unrecoverable

An HSM may prohibit raw key export through application APIs while supporting **backup/restore across HSMs sharing a security domain** via vendor mechanisms. Backup blobs may restore only inside authorized devices/domains/providers.

Cloud KMS offerings may manage internal durability/replication, yet **not every service lets customers export/import key material or self-restore deleted keys**.

Read the actual documentation and contracts for the provider in use.

### 7.2. Questions to Verify

- Can the key be exported? If not, how does the provider support backup/restore?
- Is the backup blob bound to a specific HSM model, partition, cluster, or security domain?
- Can it restore to another region/account?
- Does replication propagate deletes/disables/policy changes?
- Does KMS key deletion have a waiting period/cancellation window?
- Does imported key material have expiration or import tokens?
- Does restoration preserve key attributes, usage, extractability, and origin?
- Are key ID/version preserved or is a new resource created?
- Which audit events record backup/restore/import?
- Does the provider support recovery if an account/tenant loses access?
- Is service-level availability guaranteed in the DR region?
- Are there provider-managed backup keys customers cannot view or back up?

### 7.3. KMS-Managed Keys and Imported Keys Differ

Some KMSs generate key material internally; some allow **importing external key material**. Imported keys may carry distinct expiry/rotation semantics. If key material expires or is deleted, the key resource may remain while losing cryptographic capability.

Never check solely `keyId exists`. Verify **actual key material availability and version**.

### 7.4. Backing Up/Restoring HSM Keys

Operations such as cloning, backup, restore, replication, or key component loading must follow the **provider's security ceremony**. Never run alternate vendor commands, copy internal HSM files, or use export workarounds outside approved procedures.

### 7.5. Multi-Region KMS

Multi-region keys may support operations across regions, yet verify:

- Does replication sync actual key material or create replica resources under a dedicated model?
- Primary/replica promotion semantics.
- Key policy/IAM replication.
- Grant consistency and auditing.
- Disable/delete propagation.
- Recovery upon account/region loss.
- Wrapped ciphertext compatibility and encryption context.

**Matching alias names do not prove identical key material.**

## 8. DEK Backup and Recovery in Envelope Encryption

### 8.1. Minimum Metadata per Data Object

```text
objectId / tenantId / data classification
ciphertext + authentication tag
nonce / IV
AAD schema and trusted context
data algorithm and parameters
wrapped DEK (EDK)
canonical KEK resource + material version
crypto format version
business revision / object version
retention / backup dependency reference
```

Missing nonces/AAD schemas/key references can leave data unopenable even when keys survive.

### 8.2. Backing Up Data Keys Properly

A DEK is normally backed up **in wrapped form**, never plaintext. Data backups store the EDK, while the KEK is protected by KMS/HSM and recovery plans.

```mermaid
sequenceDiagram
    autonumber
    participant A as Application
    participant K as KMS/HSM
    participant S as Data storage
    participant B as Backup system
    A->>K: GenerateDataKey under approved KEK
    K-->>A: Plaintext DEK + wrapped DEK
    A->>A: Encrypt object with DEK
    A->>S: Store CT + nonce/tag + EDK + metadata
    S->>B: Backup encrypted object and metadata
    Note over K,B: KEK recovery is a separate protected process
```

### 8.3. Why Plaintext DEKs Are Not Backed Up

Plaintext DEKs inside database backups give anyone reading the backup both data and keys. That defeats separating storage access from key usage.

Exceptions may exist under approved key custody designs, yet **the default should be wrapped DEKs** with key material protected per policy.

### 8.4. EDKs and Encryption Context

Some KMSs bind EDKs to encryption context/associated metadata. Restoration must supply the exact context per provider contract. Context is typically non-secret yet may **require an exact match** to unwrap.

Never mutate `tenantId`, `purpose`, or `objectType` in the DB and expect unwrap to keep succeeding.

### 8.5. One DEK May Have Multiple Wrappers

A DEK may be wrapped for production, DR, legal hold, or partner recipients. Backup inventories must track **all wrappers/recipients**; deleting one EDK does not necessarily remove all recovery paths.

## 9. Key Escrow, Split Knowledge, and Quorum Recovery

### 9.1. What is Split Knowledge?

**Split knowledge** divides a secret/recovery capability into shares held by different custodians so no single individual can recover the secret under policy.

**Dual control** requires two or more individuals to jointly participate in/authorize a sensitive operation, even if they do not directly hold secret shares.

The concepts relate yet differ:

- Split knowledge: splits secret/recovery material content.
- Dual control: splits decision/execution authority.
- Quorum: requires a minimum member count to authorize recovery.
- Separation of duties: separates administrative/approval/operational roles.

### 9.2. M-of-N Thresholds

For example **3-of-5**: 5 custodians exist, requiring at least 3 valid shares to recover the secret under a vetted threshold mechanism.

```mermaid
flowchart TD
    S["Recovery secret / approved threshold mechanism"] --> A["Share 1: Custodian A"]
    S --> B["Share 2: Custodian B"]
    S --> C["Share 3: Custodian C"]
    S --> D["Share 4: Custodian D"]
    S --> E["Share 5: Custodian E"]
    A --> Q{"At least 3 authorized shares?"}
    B --> Q
    C --> Q
    D --> Q
    E --> Q
    Q -->|"Yes"| R["Controlled recovery ceremony"]
    Q -->|"No"| X["Recovery denied"]
```

The diagram illustrates the principle only. **Never split raw AES keys into pieces by slicing strings or manual XOR** and call it Shamir Secret Sharing/threshold cryptography.

### 9.3. Thresholds Do Not Automatically Guarantee Security

Define:

- Vetted secret-sharing algorithm.
- Share integrity/authentication.
- Share ID and version.
- Who receives shares and who approves.
- Share count and geographic distribution.
- Custodian replacement/rotation.
- Share backup/expiry.
- Procedures when shares are exposed or lost.
- Preventing one person from holding multiple shares.
- Auditing, tamper evidence, and ceremony records.

### 9.4. Choosing Quorum Based on Risk

- **2-of-2:** strong dual control, yet losing one custodian share breaks availability.
- **2-of-3:** better balanced, yet compromising two shares unlocks recovery.
- **3-of-5:** adds resilience, increases operational/ceremony overhead.
- **Higher thresholds:** reduces small-group recovery risk yet raises failure risk of insufficient participants during an incident.

No single ratio fits every organization. Weigh **insider threat, availability, geography, staff turnover, legal requirements, and RTO**.

### 9.5. Recovery Shares Must Never Travel via Email/Chat

Shares are sensitive recovery material. Use approved custody channels, recipient authentication, tamper-evident packaging, inventories, controlled access, and incident workflows. Never drop shares into tickets/chats/logs for coordination convenience.

## 10. Recovery Ceremony: Controlled Restoration Workflow

### 10.1. Roles

| Role | Responsibility | Should Not Unilaterally Do |
| --- | --- | --- |
| **Key owner** | Confirms business need, scope, and permissions | Export/restore keys on their own |
| **Key custodian** | Holds/maintains recovery material | Self-approve alone |
| **Security approver** | Reviews incident/threat model and controls | Act on behalf of all custodians |
| **Recovery operator** | Runs provider-approved restore procedure | Read/write raw keys to ordinary files |
| **Data owner** | Confirms data scope/retention | Open permissions for all tenants |
| **Auditor/witness** | Observes, records evidence, enforces dual control | Receive raw keys unnecessarily |
| **Incident commander** | Coordinates emergency per policy | Skip evidence/approvals |
| **Provider support** | Assists provider-specific recovery | Never replaces customer authorization |

### 10.2. Recovery Sequence

```mermaid
sequenceDiagram
    autonumber
    participant O as Key/Data Owner
    participant A as Security Approver
    participant C as Custodians
    participant R as Recovery Operator
    participant H as HSM/KMS
    participant T as Test Workload
    O->>O: Declare recovery need and scope
    O->>A: Submit incident/change + key identity
    A->>A: Validate approval, risk, retention and quorum
    A->>C: Authorize recovery ceremony
    C->>R: Provide approved recovery capability
    R->>H: Restore/import/activate using provider procedure
    H-->>R: Key resource/handle + operation status
    R->>T: Test authorized unwrap/decrypt
    T-->>R: Integrity and key attributes verified
    R->>A: Evidence, audit and outcome
    A-->>O: Approve service restoration
```

### 10.3. Pre-Ceremony Checklist

- Incident/change ticket includes scope and owner.
- Exact key resource/material version.
- Key state (lost, disabled, pending deletion, corrupted, compromised) confirmed.
- Dependent data assets/EDKs identified.
- Exact provider procedure/version.
- Compatible HSM/KMS destination/domain.
- Valid custodian identities and quorum.
- Recovery environment isolated and access logged.
- RTO/RPO/availability impact accepted.
- Stop condition defined if key identity/attributes mismatch.
- No production data accessed beyond testing scope.

### 10.4. Post-Ceremony Checklist

- Key resource/handle identity verified.
- Algorithm, key size, usage, extractability, origin, owner, and policy accurate.
- Recovery operation logged with audit event.
- Test unwrap/decrypt succeeds with representative data.
- No plaintext keys in logs/dumps/staging.
- Recovery materials returned/stored/sealed per policy.
- Temporary permissions/sessions revoked.
- Key inventory, dependency graph, and DR runbook updated.
- Owner/Security sign-off.
- Documented limitations and unresolved dependencies.

### 10.5. If the Ceremony Fails

- Stop, preserve evidence, and avoid ad-hoc import variations.
- Never reset/overwrite backup blobs.
- Never alter key attributes to "force" an import to succeed.
- Verify provider/domain/version and share integrity.
- Escalate through provider-approved support paths.
- Evaluate whether another approved recovery copy exists.
- If no valid path remains, record potential **permanent data loss** and handle per policy.

## 11. Recovery Does Not Mean Restoring Full Production Privileges

A recovered key may still require **very narrow permissions**:

- Decrypt historical objects only.
- Inside an isolated recovery environment only.
- Strictly within approved tenant/object ranges.
- No encrypting new data.
- No exporting raw keys.
- TTL or time-bound grants.
- Dual control for break-glass.
- Audit all operations.

Do not automatically restore all production permissions merely because key restoration succeeded.

## 12. RTO, RPO, and Key Recovery Objectives

### 12.1. RTO

**Recovery Time Objective (RTO)** is the target time to restore a service/capability after disruption. For key recovery, define separate RTOs for:

- KMS/HSM availability.
- Ability to unwrap DEKs.
- Ability to decrypt historical data.
- Ability to encrypt new data.
- Ability to sign/verify.
- Quorum-based recovery ceremonies.

### 12.2. RPO

**Recovery Point Objective (RPO)** is the maximum acceptable data/recovery-point loss per plan. For key state, examine:

- Key resource creation/rotation metadata.
- Key grants/policies.
- Imported key material versions.
- Wrapped DEK records.
- Key inventory/dependency graphs.
- Nonce/counter state (if required by primitive).
- Audit/recovery journals.

A database with a 15-minute RPO paired with a KMS key/policy state holding a different RPO can create a **mismatch** after restoration.

### 12.3. Recovery Objectives Measure More Than Uptime

A healthy KMS endpoint does not prove data is readable. Recovery tests must verify **actual key operations against representative ciphertext**, key attributes, and proper permissions.

### 12.4. Example Objectives Matrix

| Asset | Target RTO (Illustrative) | RPO / Dependencies to Consider | Recovery Method |
| --- | --- | --- | --- |
| Production KEK | Per service tier | Key material/version and grants | Provider HA/replication or approved HSM recovery |
| Wrapped DEKs | Per data service | DB/object backup consistency | Restore EDK metadata |
| Data ciphertext | Per backup policy | Backup point/version | Database/object restore |
| Signing key | Per business criticality | Key version/certificate chain | HSM recovery or reissue identity per PKI |
| Recovery shares | Per ceremony policy | Custodian availability | Quorum, replacement/rotation process |
| Key inventory | Faster than data restore | Updated through rotations/incidents | Independent backup/immutable catalog |
| Audit evidence | Per compliance/incident policy | Zero loss of critical events | Separate immutable logging domain |

Real RTO/RPO figures must be set by owners/business continuity rather than adopting examples as SLAs.

## 13. Common Recovery Scenarios

### 13.1. KMS Region Outage

- Determine whether keys have multi-region replicas or provider DR paths.
- Verify actual key material semantics and key policies.
- Shift traffic per approved failover; never manually create a same-named key.
- Check EDK/context compatibility.
- Monitor IAM grants, audits, and rate limits in the target region.
- Test decrypt/encrypt separately per policy.
- After the region recovers, reconcile operations and key state.

### 13.2. HSM Cluster or Partition Failure

- Identify cluster/partition, backup domain, and vendor procedures.
- Halt operations that could corrupt backup state.
- Restore onto exact HSM model/security domain where supported.
- Verify key handles, attributes, login roles, and audits.
- Run cryptographic test operations in an isolated workload.
- Never use raw key export workarounds to move across HSMs.

### 13.3. KEK Accidentally Deleted

- Check key deletion state and provider cancellation/recovery windows.
- If pending deletion, only authorized personnel may cancel per policy.
- If already destroyed, check approved HSM backups/replicas/escrow.
- Identify all dependent EDKs.
- If no material/replica/recovery path remains, data may be permanently lost.
- Never create a new KEK and assign it the old key ID to pretend recovery succeeded.

### 13.4. DEK Lost While EDK Remains

- Resolve exact KEK/version/context.
- Authorize unwrap per tenant/object.
- Verify EDK integrity/provider format.
- Unwrap inside a trusted boundary.
- Verify AEAD tag/AAD with representative ciphertext.
- If KEK is unavailable, recovery depends on the KEK path.

### 13.5. HSM Recovery Share Lost

- Never fabricate replacement shares from guesswork.
- Check whether threshold remains achievable.
- Execute approved share replacement/resharing if policy and cryptographic scheme allow.
- If quorum cannot be met, assess whether recovery is lost.
- Review custodian access, incidents, and share compromise.

### 13.6. Signing Private Key Lost

- Determine whether **the exact identity** is required for future signing.
- If unrecoverable, issue a new key pair/certificate per PKI policy.
- Retain public keys/certificates/timestamps for historical verification.
- Never bind a new private key to an old identity without enrollment/CA approval.
- If the old private key was compromised, never restore it for new signing.

### 13.7. Key Compromised While Recovery Backup Is Clean

An old key backup can restore availability, yet if **the exact same material was exposed**, restoring it does not cure compromise. Distinguish:

- **Key loss:** requires restoring the exact material.
- **Key compromise:** requires containment, replacement, and data exposure assessment.
- **Key corruption:** requires an integrity/provenance-verified backup.
- **Provider outage:** requires failover/replica.

## 14. Recovery in Envelope Encryption: Complete Sequence

A typical encrypted data recovery workflow:

1. Restore data ciphertext, EDKs, and metadata from **the same consistent backup point**.
2. Authenticate tenant/object identity and access authorization.
3. Resolve the exact canonical KEK/material version.
4. Verify the KEK resource is restored inside the right KMS/HSM account/region/security domain.
5. Authorize the recovery workload to Unwrap.
6. Unwrap EDKs using exact context/parameters.
7. Verify DEK type/length/usage/attributes.
8. AEAD decrypt with exact nonce, AAD schema, and tag.
9. Release plaintext only after tag verification succeeds.
10. Reconcile business revisions, object versions, and data integrity.
11. If continuing to write, select an active target key/version and safe nonce state.
12. Audit recovery and revoke temporary permissions.

```mermaid
sequenceDiagram
    autonumber
    participant D as Restored Data Store
    participant I as Key Inventory
    participant K as KMS/HSM
    participant A as Recovery Workload
    D->>A: Ciphertext + EDK + nonce/tag + metadata
    A->>I: Resolve canonical KEK/version and policy
    I-->>A: Approved key identity and context
    A->>K: Authorized Unwrap(EDK, context)
    K-->>A: DEK handle or plaintext according to API
    A->>A: Verify key attributes
    A->>A: AEAD decrypt + verify tag/AAD
    A-->>A: Publish recovered data after integrity success
```

### 14.1. Never Mix Backup Points

Restoring ciphertext from snapshot T1 alongside EDK metadata from T2 can misalign keys/nonces/context. Restore **a single consistent logical version** or maintain version mappings proving compatibility.

### 14.2. Corrupted Wrapped DEK

If an EDK is corrupted or mismatches context, never try batches of KEKs or drop encryption context. Check backup versions, key registry, provider audits, and corruption evidence. Quarantine unverified objects.

### 14.3. Data Integrity Is More Than Successful Decryption

Post-AEAD verification, business integrity/revision checks remain necessary if systems require anti-rollback, ledger consistency, or signed records. Valid ciphertext can still represent a **restored valid older version**.

## 15. Java 17: Designing Recovery Through a Provider Interface

The example below illustrates an **abstraction** for recovering key resources in KMS/HSM. It intentionally avoids exporting/importing raw KEKs via plain files and does not simulate specific vendor APIs.

```java
import java.security.GeneralSecurityException;
import java.util.Objects;

public final class KeyRecoveryService {
    public record RecoveryRequest(
        String incidentOrChangeId,
        String canonicalKeyRef,
        String expectedMaterialVersion,
        String recoveryDomain,
        String environment,
        String approvedPurpose) {}

    public record RecoveredKey(
        String canonicalKeyRef,
        String materialVersion,
        String algorithm,
        int keySizeBits,
        String origin,
        boolean extractable,
        String lifecycleState) {}

    public interface RecoveryAuthorization {
        void requireQuorumAndApproval(RecoveryRequest request)
            throws GeneralSecurityException;
    }

    public interface ProviderRecovery {
        // Provider-specific restore/replica activation/import.
        // Key material does not necessarily leave the HSM/KMS boundary.
        RecoveredKey restore(RecoveryRequest request) throws Exception;
    }

    public interface RecoveryAudit {
        void record(
            RecoveryRequest request,
            RecoveredKey recovered,
            String outcome);
    }

    private final RecoveryAuthorization authorization;
    private final ProviderRecovery provider;
    private final RecoveryAudit audit;

    public KeyRecoveryService(
        RecoveryAuthorization authorization,
        ProviderRecovery provider,
        RecoveryAudit audit) {
        this.authorization = Objects.requireNonNull(authorization);
        this.provider = Objects.requireNonNull(provider);
        this.audit = Objects.requireNonNull(audit);
    }

    public RecoveredKey recover(RecoveryRequest request)
        throws Exception {

        Objects.requireNonNull(request);
        authorization.requireQuorumAndApproval(request);

        RecoveredKey key = provider.restore(request);
        if (key == null
            || !request.canonicalKeyRef().equals(key.canonicalKeyRef())
            || !request.expectedMaterialVersion().equals(
                key.materialVersion())
            || !"AES".equals(key.algorithm())
            || key.keySizeBits() != 256
            || key.extractable()
            || !"ACTIVE".equals(key.lifecycleState())) {
            audit.record(request, key, "REJECTED_ATTRIBUTE_MISMATCH");
            throw new GeneralSecurityException(
                "Recovered key identity or attributes mismatch");
        }

        audit.record(request, key, "RESTORED_ATTRIBUTES_VERIFIED");
        return key;
    }
}
```

### 15.1. Meaning of the Abstraction

- Authorization/quorum precedes provider recovery.
- The provider dictates the actual restoration mechanism.
- Caller verifies canonical key reference and material version.
- Example assumes an AES-256 non-exportable target key; production must select attributes matching real purpose.
- Audit records metadata without raw key material.

### 15.2. Limitations

1. `ProviderRecovery` is not a real KMS/HSM API.
2. Some providers create new resources/handles on restore rather than preserving key IDs; contracts must adjust accordingly.
3. Key state may be `DISABLED`/`PENDING_IMPORT` during recovery; `ACTIVE` here is merely a policy assumption.
4. Algorithm/key size are not the sole attributes; verify usage, origin, extractability, residency, context, and permissions.
5. `audit.record` needs durable/immutable evidence per policy and must never leak secrets.
6. Contains no provider-specific backup blobs, import tokens, quorum shares, or network/DR logic.
7. Contains no real data decryption test; recovery completes only after operational verification.
8. Never restore compromised keys merely because backups are valid; follow incident policies.

## 16. SQL: Key Inventory and Recovery Dependencies

### 16.1. Metadata Registry

```sql
CREATE TABLE managed_key_inventory (
    key_ref                 TEXT PRIMARY KEY,
    logical_key_family      TEXT NOT NULL,
    material_version        TEXT NOT NULL,
    key_kind                TEXT NOT NULL,
    algorithm               TEXT NOT NULL,
    key_size_bits           INTEGER,
    provider                TEXT NOT NULL,
    provider_account        TEXT NOT NULL,
    provider_region         TEXT NOT NULL,
    recovery_domain         TEXT,
    lifecycle_state         TEXT NOT NULL,
    owner_team              TEXT NOT NULL,
    custodian_team          TEXT NOT NULL,
    allow_new_use           BOOLEAN NOT NULL,
    historical_use_allowed BOOLEAN NOT NULL,
    last_recovery_test_at   TIMESTAMPTZ,
    CHECK (key_kind IN (
        'KEK', 'DEK_REF', 'ASYMMETRIC_PRIVATE',
        'SIGNING_PRIVATE', 'HMAC'
    )),
    CHECK (lifecycle_state IN (
        'PENDING', 'ACTIVE', 'DECRYPT_ONLY',
        'DISABLED', 'COMPROMISED', 'PENDING_DELETION',
        'DESTROYED'
    ))
);
```

### 16.2. Data Dependency Catalogue

```sql
CREATE TABLE key_data_dependency (
    dependency_id       UUID PRIMARY KEY,
    key_ref             TEXT NOT NULL
                        REFERENCES managed_key_inventory(key_ref),
    tenant_id           TEXT NOT NULL,
    data_asset_ref      TEXT NOT NULL,
    object_version      TEXT,
    dependency_type     TEXT NOT NULL,
    backup_id           TEXT,
    retention_until     TIMESTAMPTZ,
    recovery_priority   TEXT NOT NULL,
    last_verified_at    TIMESTAMPTZ,
    CHECK (dependency_type IN (
        'WRAPPED_DEK', 'DIRECT_DATA_KEY',
        'BACKUP', 'ARCHIVE', 'RECIPIENT_COPY',
        'SIGNATURE_EVIDENCE'
    )),
    CHECK (recovery_priority IN ('CRITICAL', 'HIGH', 'NORMAL', 'LOW'))
);
```

### 16.3. Recovery Test Journal

```sql
CREATE TABLE key_recovery_test (
    test_id             UUID PRIMARY KEY,
    key_ref             TEXT NOT NULL,
    test_type           TEXT NOT NULL,
    recovery_domain     TEXT NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ,
    outcome             TEXT NOT NULL,
    evidence_ref        TEXT,
    approved_by         TEXT NOT NULL,
    CHECK (test_type IN (
        'PROVIDER_RESTORE', 'REPLICA_FAILOVER',
        'WRAPPED_DEK_UNWRAP', 'DATA_DECRYPT',
        'FULL_DR_EXERCISE'
    )),
    CHECK (outcome IN (
        'RUNNING', 'PASSED', 'FAILED',
        'PARTIAL', 'NOT_APPLICABLE'
    ))
);
```

### 16.4. Querying Key Dependencies

```sql
SELECT key_ref,
       dependency_type,
       COUNT(*) AS dependency_count,
       COUNT(DISTINCT tenant_id) AS tenant_count,
       MAX(retention_until) AS latest_retention
FROM key_data_dependency
WHERE key_ref = :canonical_key_ref
GROUP BY key_ref, dependency_type;
```

This is an inventory query; **it does not prove catalog completeness** if backups/partners/object versions have not been ingested.

### 16.5. Recovery Readiness Report

A key can be considered recoverable when:

- An approved recovery method exists.
- Provider/account/region/domain are explicit.
- Key material version and attributes are verified.
- Quorum/custodian availability is sufficient.
- The most recent recovery test passed per policy.
- Data dependencies and backup retention are inventoried.
- IAM, auditing, DR access, and RTO align.
- No unresolved compromise flag exists.

Do not reduce readiness to a single `recoverable=true` boolean lacking detailed evidence; retain **method, test time, scope, outcome, and limitations**.

## 17. Key Recovery vs. Key Compromise: Never Mistakenly Restore Exposed Secrets

### 17.1. Lost Key vs. Compromised Key

| Scenario | Priority | Should the Exact Key Be Restored? |
| --- | --- | --- |
| **Key lost, no evidence of compromise** | Availability/recovery | Potentially yes, subject to approval and backup integrity |
| **KMS region outage** | Failover/provider recovery | Usually approved replicas/paths may be used |
| **Key resource accidentally deleted** | Cancel deletion or restore approved backup | Only if material and state remain recoverable |
| **Key material corrupted** | Restore verified backup | Yes, if provenance/integrity pass |
| **Key compromised** | Containment and replacement | **No**, do not restore for continued new usage |
| **Recovery share exposed** | Rotate/reshare recovery mechanism | Assess whether the primary key was already recovered |
| **No valid backup remains** | Identify potential data loss | Cannot recreate old key by generating a new key |

### 17.2. Backups Can Copy a Compromise

If an attacker learned the key prior to the backup timestamp, backups holding **the exact same material** are not clean copies. Restoring them restores availability yet puts a compromised key back into service.

### 17.3. When Compromise Occurs During a Recovery Ceremony

- Halt the ceremony and isolate recovery artifacts.
- Assess exposed shares/backup blobs/credentials.
- Never reuse untrusted shares.
- Rotate the recovery secret/backup domain per approved procedure.
- If the primary key could have been recovered by the attacker, treat it as compromised.
- Generate fresh keys and re-encrypt or migrate remaining controlled data per risk assessment.
- Audit custodians/access and notify per policy.

### 17.4. Do Not Restore Compromised Signing Keys to Verify History

Historical signature verification typically relies on **public keys/certificates/timestamps/revocation evidence**. Keeping an old private signing key post-compromise solely to verify history is unnecessary and hazardous.

## 18. Recovery, Cryptoperiod, and Key Lifecycle

### 18.1. Backups Also Have a Lifecycle

Recovery materials require:

- Owner/custodian.
- Creation time/version.
- Cryptoperiod/expiry.
- Rotation/re-sharing.
- Access policy/quorum.
- Integrity/authentication.
- Backup location/domain.
- Last test.
- Destruction/retention policy.

An old recovery blob should not be trusted indefinitely by default.

### 18.2. Rotating Recovery Keys

If a recovery/backup wrapping key must rotate:

1. Identify all backup blobs protected under the old key.
2. Select provider-supported rewrap/backup migration.
3. Test restoration from the new backup.
4. Keep the old recovery path during transition per policy.
5. Destroy old recovery material once dependencies/retention expire and approvals complete.

### 18.3. Ending a Cryptoperiod Does Not Automatically Cancel Historical Recovery

A KEK may stop wrapping new DEKs while remaining needed to restore old backups. Separate:

- New-use period.
- Historical recovery/decrypt period.
- Backup retention period.
- Legal hold.
- Destruction eligibility.

### 18.4. Key Recovery After Destruction

Some providers offer deletion waiting periods/cancellation windows; some key material is permanently wiped immediately under certain conditions. **Never assume deleted keys are recoverable.**

Prior to destruction, dependency gates must verify backups, replicas, wrappers, recipients, retention, and approvals. Once destroyed with no recovery path, data may be permanently lost.

## 19. Security Controls for Recovery Materials

### 19.1. Physical and Logical Protection

- Backup media inventoried with tamper evidence.
- HSM/backup domains placed in appropriate independent locations/regions.
- Custodian identity and access logging.
- Dual control/quorum.
- Separate administrative accounts.
- Immutable auditing and offline copies per policy.
- Recovery artifacts encrypted using approved mechanisms.
- Key backups kept out of production credentials.
- Never store shares in personal password managers unless approved.

### 19.2. Defending Against Insider Threats

- Backup creators cannot self-approve restores.
- Share holders cannot unilaterally assemble full quorum.
- Operators cannot alter audit logs.
- Emergency access requires time-bound approval and post-incident review.
- Custodian turnover triggers share replacement/resharing.
- All activities generate evidence and chain-of-custody.

### 19.3. Recovery Material Can Be Copied

A photographed or illicitly copied share/blob can exist outside the primary vault. Therefore:

- Do not rely solely on physical locks or seals.
- Track serials/versions/holders.
- Rotate/re-share when custody integrity is doubted.
- Audit all access points.
- Maintain lost media/device response workflows.

### 19.4. Recovery Sites

Recovery sites need:

- Physical security commensurate with risk.
- HSM/provider access for exact regions/domains.
- Approved operator workstations.
- Controlled network paths.
- Out-of-band communications.
- Independent auditing.
- Tested quorum availability.
- Secure cleanup post-ceremony.

## 20. Recovery Drills and Data Verification

### 20.1. Testing Only "Backup File Exists" Is Insufficient

A solid drill verifies:

1. Restoring a representative data backup.
2. Restoring/activating the exact key resource or replica.
3. Restoring grants/context/metadata per approved plan.
4. Unwrapping real EDKs.
5. Decrypting ciphertext and verifying AEAD tags.
6. Comparing business integrity/revisions.
7. Checking key attributes, owner, purpose, and extractability.
8. Testing application read paths.
9. Measuring RTO/RPO and KMS/DB throughput.
10. Revoking temporary access and saving audit evidence.

### 20.2. Drill Tiers

| Tier | Scope | Cadence |
| --- | --- | --- |
| **Provider health** | Verify service/replica status | Per monitoring/provider policy |
| **Key operation test** | Sign/unwrap/decrypt test keys | Per policy |
| **Wrapped DEK recovery** | Unwrap EDK of synthetic objects | Periodic |
| **Data restore test** | Restore ciphertext + key dependencies | Per DR schedule |
| **Full recovery ceremony** | Quorum, operators, HSM/KMS, auditing | Per risk/compliance |
| **Region/account loss exercise** | Failover or provider recovery | Per business continuity plan |

Cadence depends on risk, service tier, provider, and compliance; this table imposes no universal fixed schedule.

### 20.3. Avoid Arbitrary Use of Production Data in Drills

Prefer synthetic/test data and test keys. If testing against production-like data is required, use minimal scope, isolated environments, approvals, auditing, and retention cleanup. Avoid creating unnecessary plaintext copies.

### 20.4. Testing Key Recovery After Key Rotation

A DR drill must test at least:

- Current key version.
- One historical version still within retention.
- EDKs created prior to rotation.
- Legacy backup snapshots.
- Restoration in a standby region/account.
- An approved IAM principal separate from production.
- Key disabled/expired semantics per provider (in test environments).

### 20.5. PASS Criteria

- Exact key identity/material version.
- Attributes and lifecycle match policy.
- Valid quorum/custodian approvals.
- EDK unwrap succeeds.
- AEAD tags verify.
- Business data/revisions match.
- RTO/RPO meet approved targets.
- No raw keys/plaintext in logs.
- Temporary permissions revoked.
- Evidence and limitations recorded.

## 21. Anti-Patterns in Key Recovery

| Anti-Pattern | Consequence | Proper Practice |
| --- | --- | --- |
| Backing up DB without backing up/replicating key dependencies | Ciphertext undecryptable | Data backup + key dependency plan |
| Exporting raw KEKs to ordinary files | Key theft/blast radius | Provider/HSM-approved backups |
| Single admin holding all recovery shares | Bypasses split knowledge | Quorum/dual control |
| Sending shares via email/chat | Out-of-custody copies | Approved custody channels |
| Creating same-named new key when old key is lost | Cannot decrypt legacy ciphertext | Find valid recovery path or declare data loss |
| Restoring compromised keys | Reactivates exposed secrets | Containment/replacement |
| Checking only that KMS key ID exists | Actual material/version may be missing | Verify crypto operations and key attributes |
| Treating replicas as independent backups | Deletions/policy corruption replicate | Immutable/offline recovery paths |
| Destroying old KEK while backups remain | Loss of restorability | Dependency/retention gates |
| Restoring key and granting full production rights | Massive blast radius | Scoped recovery grants |
| Using incompatible HSM models/domains | Restore/import fails | Provider-specific tests |
| Omitting encryption context | Unwrap fails or wrong scope | Preserve canonical context |
| Storing plaintext DEKs in backups | Backup readers can decrypt | Wrapped DEKs |
| Omitting AAD/nonce/format | Keys present yet undecryptable | Versioned crypto metadata |
| Testing only HSM login | Does not prove key operations | Restore + unwrap + data decrypt |
| Skipping quorum checks | Weak recovery ceremony | Verify identities/shares |
| Skipping ceremony audits | Untraceable who recovered | Immutable recovery journal |
| Retaining recovery secrets forever | Growing exposure | Lifecycle/rotation/destruction |
| Ignoring departing custodians | Unclear share custody | Reshare/replace per policy |
| Running only happy-path recovery drills | Misses lost shares/DR outages | Fault injection and scenario tests |
| Using recovery paths to bypass BYOK revocation | Violates rights/contracts | Shared responsibility/approved recovery |
| Deleting post-incident evidence | Loss of investigative capability | Chain-of-custody and retention |
| Calling restoration of a compromised key remediation | Fails to address exposure | Fresh keys + incident scope |
| Failing to reconcile backup points | Ciphertext/EDK mismatch | Consistent restore/version mapping |

## 22. Case Study: Recovering Invoice Data After Losing the Primary Region KEK

### 22.1. Hypothetical Context

An invoice platform stores:

- **Invoice API:** encrypts invoice contents.
- **PostgreSQL/Object storage:** ciphertext, EDKs, and metadata.
- **KMS Region A:** KEK-v1 protecting DEKs.
- **KMS Region B:** replica/recovery resource per provider design.
- **Backup vault:** data backups and recovery evidence.
- **Key custodians:** manage quorum for the recovery domain.
- **SOC/DR team:** approve, coordinate, and audit.

Each invoice has its own DEK wrapped under KEK-v1. An outage cuts off Region A, preventing the API from unwrapping EDKs.

### 22.2. What Remains and What Is Lost

| Component | Assumed State |
| --- | --- |
| Data ciphertext/EDKs | Backups and object store copies exist |
| Nonce/tag/AAD metadata | Stored in the same versioned envelope |
| KEK-v1 resource in Region A | Unreachable |
| Region B key path | Recoverable/failover-capable per provider procedure |
| Key inventory | Immutable snapshot exists |
| Custodian quorum | Sufficient personnel per recovery policy |
| Raw plaintext DEKs | Never stored in DB |
| Provider audits | Logs exist yet lag |

### 22.3. Recovery Plan

1. Incident commander confirms outage and scope.
2. Data/key owner submits recovery request with canonical KEK reference/version.
3. Security approver checks provider DR semantics and quorum.
4. Custodians participate in recovery ceremony.
5. Operator activates approved Region B replica/recovery resource.
6. Verify key identity/material version, usage, extractability, and policy.
7. Restore representative encrypted invoice backup.
8. Unwrap EDKs inside an authorized workload.
9. AEAD decrypt and verify tags/AAD.
10. Measure RTO, write audits, open traffic incrementally.
11. Reconcile Region A upon recovery; resolve key state/replication drift.
12. Revoke temporary grants and update inventory.

### 22.4. Detecting a Mismatch

One backup object holds a wrapped DEK created under key material version v1, while the DR service resolves alias `invoice-kek-current` to v2. Aliases do not guarantee v2 shares the same material.

Unwrap fails. Operations **does not** alter metadata rows to say v2. They look up canonical key versions and use the exact recovery resource per provider semantics.

### 22.5. Service Reopening Criteria

- Representative decryption succeeds.
- Data integrity and business revisions match.
- New writes use approved key versions/nonce domains.
- Read/write permissions are not overly broad.
- KMS audits and metrics function.
- Region A/B states reconciled.
- Temporary recovery access revoked.
- Owner/SOC sign-off.

### 22.6. Lesson

**Backup ciphertext and recovery key paths form a paired dependency.** Replication helps availability, yet requires testing actual decryption and understanding provider semantics. Never treat matching alias names as proof of equivalent key material.

## 23. Checklist Before Declaring Key Recovery Complete

| Item | Question | Evidence |
| --- | --- | --- |
| **Recovery scope** | Which key/resource/version needed recovery? | Approved request |
| **Owner/custodian** | Accountable parties engaged? | Inventory/RACI |
| **Provider method** | Is restore/replica/import supported? | Provider procedure |
| **Recovery domain** | Correct HSM/account/region? | Domain identity |
| **Quorum** | Sufficient shares and dual control? | Ceremony evidence |
| **Key identity** | Canonical ID/material version correct? | Provider metadata |
| **Attributes** | Algorithm/size/usage/extractability correct? | Key policy verification |
| **Lifecycle state** | Compromised keys blocked from new use? | Incident/lifecycle decision |
| **Data dependencies** | EDKs/objects/backups inventoried? | Dependency graph |
| **Crypto metadata** | Nonce/tag/AAD/format intact? | Envelope validation |
| **KMS grants** | Workloads hold only needed permissions? | IAM review |
| **Data test** | Unwrap + decrypt + tag verification pass? | Representative test |
| **Business integrity** | Object versions/revisions valid? | Data reconciliation |
| **RTO/RPO** | Approved targets met? | DR measurements |
| **Backup consistency** | Data and EDKs from same logical version? | Restore point evidence |
| **Audit** | Who, when, why, which actions? | Immutable event record |
| **Temporary access** | Revoked? | IAM post-check |
| **Recovery materials** | Shares/blobs returned/stored/sealed? | Custody log |
| **DR readiness** | Second region/site tested? | Drill report |
| **Unresolved gaps** | Unknown dependencies identified? | Explicit limitations |
| **Sign-off** | Owner/security/custodians approved? | Closure record |

## 24. Negative Tests and Drills

All tests must use **test keys and synthetic data**—never intentionally lose or destroy production keys.

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| Missing KEK | DB backup holds EDK yet KEK unavailable | Recovery path fails explicitly; no fabricated key |
| Wrong material version | Alias resolves v2 instead of v1 | Identity mismatch/reject |
| Wrong recovery domain | Restore blob into incompatible HSM domain | Provider rejects, leaves source intact |
| Corrupted backup blob | Alter bytes of backup artifact | Integrity check fails |
| Lost quorum share | Below threshold remains | Recovery denied, escalated |
| Unauthorized custodian | Outside-role participant joins | Ceremony blocked/audited |
| Single-person recovery | One person attempts to bypass dual control | Denied |
| Replay old recovery blob | Reuse revoked older blob version | Rejected per version/policy |
| Compromised key backup | Backup holds exposed material | Blocked from new-use restoration |
| Wrong key attributes | Key restores extractable or wrong usage | Rejected |
| Wrong KMS context | EDK unwrap with mismatched context | Fail closed |
| Data/EDK point mismatch | Ciphertext T1, EDK T2 | Decryption fails/quarantined |
| Missing nonce/AAD | Incomplete backup metadata | Rejected, never guessed |
| AEAD tag tampering | Alter ciphertext/tag | Returns no plaintext |
| Backup restore only | Restore DB without keys | Readiness test fails |
| Replica delete propagation | Primary key deletion hits replica | DR design detects, alternate recovery |
| Region outage | Failover to another region | Restore/unwrap/data test passes within RTO |
| Account loss | Production admin account unavailable | Independent recovery identity works |
| Imported key expiry | Material expired | Detects key resource/material mismatch |
| HSM session exhaustion | Numerous restore calls | Bounded retry/backoff |
| Audit unavailable | Recovery events cannot write | Halt or approved durable audit fallback per policy |
| Temporary grant leak | Recovery role keeps permissions post-ceremony | Post-check/alert catches it |
| Old backup retention | Old key still has backup dependencies | Destroy gate rejects |
| Key compromise | Restore compromised key | Policy blocks new use |
| Recovery share leak | One share exposed | Rotate/reshare per policy |
| Custodian turnover | One person leaves/unreachable | Quorum replacement workflow |
| Wrong tenant EDK | Attempt opening another tenant's EDK | Authorization/context denies |
| Signing key confusion | Restore private signing key to verify history | Workflow selects public verification evidence |
| Data restore integrity | Unwrap works yet business revision is old | Freshness/reconciliation detects |
| Full ceremony | Quorum, restore, decrypt, audit, cleanup | End-to-end evidence passes |

### 24.1. One Successful Key Operation Is Not Full Recovery

A successful `Unwrap` proves only that one operation was accepted. It does not prove:

- Ciphertext matches the right logical backup point.
- Nonce/AAD/tag are right.
- Key attributes/purpose are right.
- Business data was not rolled back.
- RTO/RPO targets are met.
- Other backups still recover.
- Recovery materials are secure post-ceremony.

### 24.2. Never Attempt Production Key Recovery via Ad-Hoc Export/Import

Use provider-supported procedures and test domains. Never pull raw KEKs/private keys out to conveniently copy across regions or HSMs if policy prohibits it.

## 25. Self-Check Exercises

**Q1.** How does key recovery differ from data restoration?

**Hint:** Data restoration restores ciphertext/metadata; key recovery restores the exact key material/resource or usage path.

**Q2.** A DB backup contains ciphertext and EDKs yet the KEK is completely lost. Is decryption guaranteed?

**Hint:** No; requires valid KEK recovery/alternate wrapper.

**Q3.** Can generating a new AES-256 key open ciphertext encrypted under an old AES-256 key?

**Hint:** No; identical algorithm/length does not mean identical key material.

**Q4.** Is key replication identical to immutable backup?

**Hint:** Not necessarily; deletions/policy corruption can replicate.

**Q5.** Can non-exportable HSM keys have backup/restore?

**Hint:** Potentially yes via provider/security domain procedures, not ordinary raw export APIs.

**Q6.** In what form should DEKs normally be backed up in envelope encryption?

**Hint:** Wrapped EDKs; plaintext DEKs should not sit inside database backups.

**Q7.** Why does key backup itself need a root recovery trust?

**Hint:** Losing the key protecting backup keys makes restoring the hierarchy impossible.

**Q8.** How does split knowledge differ from dual control?

**Hint:** Split knowledge splits secrets; dual control splits authority to participate in/approve operations.

**Q9.** What does a 3-of-5 model mean?

**Hint:** Requires at least three valid shares/custodians under a vetted threshold scheme.

**Q10.** Should a raw AES key be sliced into 5 strings requiring 3 people to reassemble manually?

**Hint:** No; use vetted split/threshold mechanisms.

**Q11.** A KEK wrapping millions of DEKs is accidentally deleted. What must be inventoried?

**Hint:** EDKs, data objects, backups, archives, replicas, recipients, and recovery paths.

**Q12.** A key is compromised yet backups remain. Should that key be restored to continue encrypting?

**Hint:** No; backups also contain compromised material.

**Q13.** Is a signing private key needed to verify historical signatures?

**Hint:** Usually no; public keys/certificates/timestamps/revocation evidence are needed.

**Q14.** Does an existing KMS key resource prove imported key material still exists?

**Hint:** No; must verify actual material/version/expiry.

**Q15.** Why retain nonce/AAD schemas alongside ciphertext backups?

**Hint:** AEAD decryption requires exact nonces/AAD and formats.

**Q16.** Restoring KMS grants risks giving services overly broad permissions. What should be done?

**Hint:** Least privilege, scoped grants, temporary access, auditing.

**Q17.** Why avoid keeping DB transactions open during long HSM/KMS calls?

**Hint:** Lock contention, timeouts, and availability; use appropriate workflows/CAS.

**Q18.** When recovering a key, is checking key size enough?

**Hint:** No; verify key identity/version, algorithm, usage, origin, extractability, state, owner, and policy.

**Q19.** If a replica shares the same alias as the primary, does it definitely share key material?

**Hint:** No; verify provider-specific replication semantics.

**Q20.** If a quorum share is lost and threshold can no longer be met, can replacement shares be fabricated?

**Hint:** Only via approved resharing/recovery schemes while conditions permit; otherwise recoverability may be lost.

**Q21.** A recovery ceremony fails due to an HSM domain mismatch. Should checks on attributes be skipped to force import?

**Hint:** No; halt, preserve evidence, verify provider/domain.

**Q22.** Why must backups and key metadata come from the same logical recovery point?

**Hint:** Ciphertext/EDKs/nonces/AAD/versions can mismatch if restored from different timestamps.

**Q23.** Can cached plaintext DEKs inside an app during a KMS outage let the service keep decrypting?

**Hint:** Technically yes, yet it must fall under caching/strict cutoff policies; it also represents exposure risk.

**Q24.** Should temporary grants remain forever after recovery?

**Hint:** No; revoke and verify post-ceremony.

**Q25.** RTO is met yet test decryption fails. Did recovery PASS?

**Hint:** No; endpoint uptime/availability does not prove data recoverability.

**Q26.** A key is permanently destroyed with no remaining backup/replica/escrow. Can creating a new key recover the data?

**Hint:** No; ciphertext may lose decryptability permanently.

**Q27.** Why do recovery materials need their own cryptoperiod and rotation?

**Hint:** They are critical secrets that can be exposed/obsoleted over time.

**Q28.** Does revoking customer BYOK allow the provider to use its own recovery key to bypass it?

**Hint:** Not unilaterally; must abide by contracts, owner policy, and authorized recovery.

**Q29.** Does a successful key restore prove business data was not rolled back?

**Hint:** No; requires business revision/ledger/freshness reconciliation.

**Q30.** Minimum evidence to declare key recovery complete?

**Hint:** Accurate identity/attributes, authorized ceremony, passed unwrap/decrypt/tag tests, business integrity, audits, cleanup, RTO/RPO, and owner sign-off.

## 26. Takeaways and References

### 26.1. Ten Core Principles

1. **Key recovery restores the exact key/material/resource**, not creating a fresh key with the same name or length.
2. **Data backup and key recovery are linked dependencies.** Intact ciphertext without keys may be unrecoverable.
3. **Wrapped DEKs should be backed up with nonce/tag/AAD/key version/metadata**, while KEKs are protected via KMS/HSM/approved recovery domains.
4. **Replication is not automatically an independent backup.** Deletions, policy corruption, or compromised admins can impact replicas.
5. **Non-exportable keys can still have provider-approved backup/restore**, subject to matching HSM/KMS security domains and semantics.
6. **Split knowledge, dual control, and quorum** mitigate single-person key recovery/compromise; use vetted, tested schemes.
7. **Recovery ceremonies require owners, approvers, custodians, operators, audits, and cleanup**; never grant broad production rights simply because restoration succeeded.
8. **Lost keys differ from compromised keys.** Backups of exposed keys are not clean copies for continued use.
9. **Recovery must test actual unwrap/decrypt, AEAD tags, business integrity, RTO/RPO, and historical dependencies**, not merely backup file existence or key IDs.
10. **If no valid key material or recovery path remains, data may be permanently lost.** Never claim recovery by generating a new key.

### 26.2. References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key backup, recovery, compromise, cryptoperiod, archival, and destruction.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** key owners/custodians, governance, procedures, and recovery responsibilities.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** key hierarchies, security domains, recovery, and CKMS design.
- **NIST SP 800-152 — A Profile for U.S. Federal Cryptographic Key Management Systems:** profile/controls for CKMS within applicable scope.
- **NIST SP 800-88 — Guidelines for Media Sanitization:** handling media when retiring/destroying recovery materials and hardware.
- **NIST SP 800-34 — Contingency Planning Guide for Federal Information Systems:** contingency planning and recovery objectives.
- **NIST SP 800-53 — Security and Privacy Controls:** backup, contingency, access control, auditing, and separation of duties.
- **FIPS 140-3 — Security Requirements for Cryptographic Modules:** security requirements and assurance for cryptographic modules.
- **RFC 3394 / RFC 5649 — AES Key Wrap / Key Wrap with Padding:** protecting key material under wrapping keys.
- **RFC 5116 — An Interface and Algorithms for Authenticated Encryption:** AEAD interfaces, nonces, and integrity.
- **OWASP Key Management Cheat Sheet:** backup, storage, recovery, rotation, revocation, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEK/KEK hierarchies and data protection.
- **Java Platform SE JCA/JCE Documentation:** key interfaces, provider behavior, and cryptographic operations.
- **Documentation for the KMS/HSM provider in use:** backup/restore, replication, import, deletion windows, recovery domains, quorum, and audit semantics.
- **Organizational business continuity/DR documentation:** RTO/RPO, recovery sites, owners, escalation, and incident communications.

**Note:** Java examples, SQL schemas, diagrams, key IDs, and quorums in this lesson are educational. Real-world recovery must follow **provider-approved procedures, key custody policies, HSM/KMS capabilities, data classification, legal holds, retention, threat models, and business continuity plans**. Never export raw keys or craft homegrown recovery shares to replace approved mechanisms. This represents STEP 4 content; subject-matter QA and integration testing belong to the subsequent stage.
