# Quorum for Key Recovery: Recovering Keys Under M-of-N Controls

An enterprise uses **KMS/HSM** to protect root KEKs, payment system signing keys, and multi-year encrypted data. When the primary data center goes down, operations must restore access. If a single administrator can grab backup keys and restore everything, one compromised account breaks the entire system. If all ten people must appear simultaneously, recovery may become impossible when someone is on leave, unreachable, or affected by disaster.

**Quorum for key recovery** solves this by requiring a **threshold M out of N independent people or secret shares** to participate under a controlled workflow. For example, a **3-of-5** setup allows recovery with any three valid custodians among five designated individuals. No single person holds sufficient authority to recover; the organization retains recoverability even when one or two custodians are unavailable.

However, the phrase **M-of-N** can describe very different mechanisms: **approval quorums**, **split knowledge**, **Shamir Secret Sharing**, **HSM M-of-N authentication**, or **threshold cryptography**. They are not interchangeable. Specify explicitly whether quorum governs **who authorizes**, **who holds shares**, or **how cryptographic operations are distributed**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson links the key lifecycle (generation, provisioning, storage, usage, rotation, revocation, destruction) with **backup/restore, KMS/HSM, envelope encryption, key hierarchies, access control, separation of duties, and auditing**. The goal is designing workflows that are **recoverable, abuse-resistant, and verifiable**, avoiding backups that turn into broadly accessible secret copies.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **M-of-N quorum** and distinguish approval quorums, split knowledge, Shamir Secret Sharing, and threshold cryptography.
2. Distinguish **key backup, key recovery, data recovery, key escrow, restore, and disaster recovery**.
3. Choose M/N thresholds balancing **availability, collusion resistance, share-loss risk, and key impact**.
4. Design roles—**key owner, recovery custodian, security officer, HSM operator, approver, and auditor**—with separation of duties.
5. Understand how an **HSM/KMS** implements quorum or backup/restore, and why behavior varies across products/providers.
6. Protect shares via **independent custody, strong auth, encryption at rest/in transit, inventory, rotation, and revocation**.
7. Design **recovery ceremonies** verifying purpose, participants, key identity/version, approvals, dual control, and audit evidence.
8. Distinguish recovery for **KEKs/DEKs, private signing keys, HMAC secrets, and CA root keys**, avoiding restoring wrong material or widening blast radius.
9. Plan **backup dependencies, recovery testing, RTO/RPO, quorum availability, incident response, and post-recovery validation**.
10. Read a **Java 17** example simulating quorum authorization and understand why counting approvals is not an implementation of Shamir or HSM thresholds.

## 2. Why Does Key Recovery Need Quorum?

### 2.1. One Key Can Anchor Vast Amounts of Data

In envelope encryption:

~~~text
Customer records
      |
      | Encrypt with DEK
      v
Content ciphertext + nonce + tag
      |
      | DEK Wrapped with KEK
      v
Encrypted DEK (EDK)
      |
      | KEK managed inside KMS/HSM
      v
Key hierarchy / recovery material
~~~

If the **KEK is totally lost** without a valid recovery path, EDKs cannot be unwrapped; ciphertext survives yet data becomes unrecoverable through normal systems. If **backup/recovery root keys leak**, attackers gain power to recover or unlock numerous dependent keys.

Quorum protects a highly sensitive step: **returning recovery authority to an operational state**. Yet it does not replace complete backups, metadata, algorithms, KMS/HSM, ciphertext, or data access rights.

### 2.2. Conflicting Objectives

| Objective | Design Question |
|---|---|
| **Security** | How many colluders does recovery take? What can one compromised custodian do? |
| **Availability** | If one or two people are absent, can the organization still recover on time? |
| **Integrity** | How do we ensure exact keys, versions, and backups without substitution? |
| **Confidentiality** | Does anyone view raw keys during share generation, recovery, or import? |
| **Accountability** | Who proposed, who approved, who executed, who verified outcomes? |
| **Recoverability** | Have we actually tested restoration in DR and measured RTO/RPO? |

**Quorum set too low** raises collusion or share-theft risk. **Quorum set too high** raises failure risk when staff leave, lose devices, or disasters strike. M/N must reflect threat models, geographic/organizational dispersion, and key criticality.

### 2.3. A 3-of-5 Scenario

Suppose five custodians are designated:

| Custodian | Role | Independent Custody Domain |
|---|---|---|
| A | Security custodian | North Site |
| B | Platform custodian | Central Site |
| C | Key management custodian | South Site |
| D | Risk/continuity custodian | Independent Offline Vault |
| E | HSM operations custodian | DR Site |

With threshold **M=3, N=5**:

- A+B+C meets quorum if all three authenticate and satisfy policy.
- A+B falls short; never "borrow" an absent person's approval.
- Three approvals from one account or one share index never count as three independent people.
- Three people at one site introduce **common-mode failure**; headcount never replaces custody location independence.

This is an organizational model. In reality, HSMs may demand **M physical tokens/cards/shares**, whereas KMS workflows require **M independent approvals**. Read exact provider semantics instead of assuming from the label "3-of-5".

## 3. Distinguishing Five Mechanisms Commonly Called Quorum

### 3.1. Approval Quorum: N People Approving an Action

A workflow system can require **at least M distinct approvers** to consent before an operator executes recovery:

~~~text
Recovery request
    -> Verify incident/ticket + key identity
    -> Collect approvals from M distinct authorized people
    -> Validate expiry, role, MFA, SoD
    -> Execute approved restore in HSM/KMS
    -> Audit outcome
~~~

Here, quorum gates **authority to execute actions**. Approvers do not necessarily hold pieces of key material. If a service account can invoke restore APIs directly bypassing workflow, UI-level approval quorums are bypassed.

### 3.2. Split Knowledge / Dual Control

**Split knowledge** breaks secrets into parts so no individual knows the entire secret. **Dual control** requires at least two people jointly controlling or executing sensitive actions.

For instance, two custodians enter halves of an HSM activation secret. Each knows only their own portion. Concrete mechanisms include:

- Each holding an independent **PIN/activation secret** segment.
- HSM requiring two operators to authenticate prior to operations.
- Operational procedures mandating two-person presence checking screens/records.

**Dual control is not automatically M-of-N secret sharing.** Two people clicking approve may still be pure workflow approval; split secrets may combine material. Identify precisely what is divided.

### 3.3. Shamir Secret Sharing: Splitting a Secret into N Shares, Requiring M Shares

**Shamir Secret Sharing (SSS)** is a cryptographic threshold scheme. A secret is encoded over a finite field into shares such that:

- At least **M distinct valid shares** reconstruct the secret.
- Fewer than **M shares** leak zero information about the secret in the scheme's ideal model.
- **N shares** can be generated from one secret at threshold M under proper implementation.

Example **3-of-5**: generate five shares from a recovery secret; any three valid shares reconstruct it, while one or two fail.

Over an appropriate finite field, the mathematical idea uses a polynomial:

\[
f(x)=s+a_1x+a_2x^2+\cdots+a_{M-1}x^{M-1}
\]

Where **s** is the secret, random coefficients come from the finite field, and share i carries a point **(x_i, f(x_i))**. M distinct points permit interpolation to recover **f(0)=s**. Fewer than M points leave the degree-(M-1) polynomial underdetermined.

**Never implement custom Shamir algorithms in app code to back up production keys.** Use vetted libraries/hardware, accurate encoding, entropy, integrity, share authentication, versioning, and ceremony workflows. This lesson covers policy and operations; the Java example below models **approval quorum**, containing no SSS implementation.

### 3.4. HSM M-of-N Authentication / Quorum Controls

Some HSMs enforce administrative authentication requiring multiple **security officer tokens, smart cards, activation cards, or credentials** before certain actions. Features may include:

- Quorum to **activate/deactivate security domains**.
- Quorum for **backup/restore** or sensitive config edits.
- **M-of-N operator authentication** for admin actions.
- Backup keys/secrets protected via HSM-specific mechanisms.

This behavior **depends on product, firmware, partition/domain, and config**. Never assume all HSMs use Shamir, apply quorum to every crypto operation, or split raw private keys into shares.

### 3.5. Threshold Cryptography: Distributed Computation

In **threshold signatures** or threshold decryption, participants collaborate via protocol to compute cryptographic outputs so the private key may **never be reconstructed intact on any single machine**.

This differs from Shamir recovery:

| Mechanism | Objective | Is Secret Reconstructed in One Place? |
|---|---|---|
| **Approval quorum** | N people approve an action | Does not touch raw key bytes directly |
| **Shamir Secret Sharing** | Split and recover a secret | Usually reconstructs secret inside recovery boundary |
| **HSM M-of-N authentication** | Control admin/activation rights | HSM-dependent; keys may stay inside hardware |
| **Threshold signing/decryption** | Distribute the cryptographic math itself | May never reconstruct full private key |

Never call a "3 approvers" workflow a **threshold signature**. Threshold cryptography carries dedicated protocols, key generation/resharing, share verification, network assumptions, and threat models.

## 4. Key Backup, Key Recovery, and Data Recovery

| Concept | Meaning | Example |
|---|---|---|
| **Key backup** | Protected copy of key material or key objects per provider | HSM backup blob wrapped under backup key |
| **Key recovery** | Restoring key usability post-loss/failure/DR | Restoring HSM objects or reconstructing recovery secrets |
| **Data backup** | Storing ciphertext and metadata needed to restore data | DB snapshot holding ciphertext, EDKs, nonces, AAD schemas |
| **Data recovery** | Restoring data and legitimate read access | Restoring DB + KMS/HSM keys + IAM/policies |
| **Key escrow** | Designated party holds conditional key recovery capability | Key escrow per policy and dual control |
| **Disaster recovery (DR)** | Restoring full service during major incidents | Region DR, HSM backups, restore runbooks, RTO/RPO |

**Backup success does not prove recovery success.** Backup files can be corrupted, firmware-incompatible, missing wrapping keys, missing shares, wrong versions, or lacking restore rights.

### 4.1. Data Recovery Requires More Than Keys

Recovering an envelope record may require:

1. Ciphertext and authentication tag.
2. Nonce/IV and exact algorithm.
3. Exact version of AAD/encryption context.
4. Encrypted DEK (EDK) or provider ciphertext blob.
5. KEK/key version and Unwrap rights.
6. Key registry/metadata, tenant/resource mappings.
7. Application schema/format version and authorization.

Backing up only the **KEK** while losing ciphertext cannot restore data. Backing up only **ciphertext** while losing KEK/EDK dependencies leaves data unopenable.

### 4.2. Never Back Up a Key Using Itself

Backup keys require an **independent key hierarchy**. You cannot say "encrypt KEK backup under that same KEK" and claim recoverability if the KEK is lost. Use an independently protected **backup wrapping key/recovery root** with dedicated quorum and recovery procedures.

~~~text
Production KEK
    -> Wraps DEKs
    -> EDKs in data store

Recovery root / backup wrapping key
    -> Protects backup material or HSM backup blobs
    -> Dedicated custody, quorum, offline protection

Recovery of recovery root
    -> Higher/independent trust boundary
    -> Avoids unbreakable circular dependencies
~~~

**Draw and check the recovery hierarchy for dependencies**, avoiding circular traps: needing key A to open backup B while needing backup B to recover key A.

## 5. Designing M-of-N Thresholds

### 5.1. Three Questions for Picking Thresholds

1. **How many shares/custodians can be lost while still recovering?**
2. **How many shares/custodians can be compromised without enabling secret reconstruction?**
3. **How many truly independent domains exist?** People, hardware, sites, organizations, identity providers, and communication channels.

Example 3-of-5:

- Tolerates **two unavailable shares** and still recovers with three.
- Under ideal threshold properties, **two exposed shares cannot** reconstruct the secret.
- Yet three colluding/exposed shares reach the threshold.
- Losing three shares simultaneously makes that share set unrecoverable.

### 5.2. M/N Alone Does Not Guarantee Security

A 3-of-5 setup can be weak if:

- Three shares sit in the same room or same password manager.
- One admin can fetch all three.
- All five custodians share one compromised IdP/device fleet.
- Shares traveled through the same email or ticket thread.
- Recovery workflows allow one person to edit custodian rosters and self-approve.

An independently distributed 2-of-3 setup with strong auth, dual control, and auditing often outperforms a paper-only 4-of-7 setup.

### 5.3. Availability Model (Assuming Independence)

If each custodian has independent availability probability **p**, the probability at least M of N are available is:

\[
P(\text{quorum})=\sum_{k=M}^{N}\binom{N}{k}p^k(1-p)^{N-k}
\]

For **3-of-5** at 90% availability each, quorum probability under independence is roughly **99.14%**. However, this is a simplified model; site power outages, IdP outages, or geopolitical events can disable multiple custodians at once. **Common-mode failures** break independence assumptions.

### 5.4. Trade-Off Matrix

| Threshold | Strengths | Risks |
|---|---|---|
| **1-of-N** | Easy recovery, high availability | Compromising one person yields full authority |
| **2-of-3** | Basic dual control, tolerates one absence | Two colluding/compromised people reach threshold |
| **3-of-5** | Balanced for many sensitive systems | Must operate five custodians and manage shares |
| **4-of-5** | Requires more participants for quorum | Tolerates only one lost/absent member |
| **5-of-5** | Unanimous participation required | Easily locked out if one person vanishes, leaves, or loses hardware |

No single threshold fits every key. **Root CA recovery**, **tenant KEKs**, **database DEKs**, and **test keys** carry different impacts; match quorum and custody to classification.

## 6. Custodians, Roles, and Separation of Duties

### 6.1. Roles to Separate

| Role | Responsibility | Not Granted by Default |
|---|---|---|
| **Key owner** | Accountable for business purpose, retention, risk, and recovery needs | Holding sufficient recovery shares alone |
| **Recovery custodian** | Holds an assigned share/token, ensures custody, joins ceremonies | Unilaterally recovering keys or approving all actions |
| **Recovery coordinator** | Opens incidents/tickets, checks preconditions, coordinates participants | Viewing other people's raw keys/shares |
| **Security officer** | Verifies threat models, approvals, policies, and containment | Editing audits or meeting quorum alone |
| **HSM/KMS operator** | Executes restore/activate/import per procedures | Unilaterally retrieving recovery material |
| **Backup custodian** | Manages media/backup blobs and chain of custody | Holding both wrapping keys and restore authority |
| **Independent auditor** | Reviews evidence, reconciles participants and outcomes | Directly operating on production keys |
| **Business approver** | Confirms service/data recovery need | Altering technical trust policies |

In smaller systems one person may wear multiple hats, provided **privilege conflicts** are evaluated. For wide-blast-radius keys, separate **proposing, approving, executing, and verifying**.

### 6.2. No Custodian Should Control the Whole Recovery Path

Example separation:

~~~text
Custodian A: holds share 1 (offline sealed envelope)
Custodian B: holds share 2 (HSM security token)
Custodian C: holds share 3 (secure vault at alternate site)
Custodian D: holds share 4 (separate recovery token)
Custodian E: holds share 5 (DR location)

Recovery coordinator:
    can open requests and view statuses
    cannot read/reconstruct shares alone

HSM operator:
    can execute restore commands
    cannot meet quorum or pull custodian shares alone

Auditor:
    observes ceremony and reconciles evidence
    never touches key material
~~~

Illustrative only. **A share inside a vault where one admin can open the vault, reset MFA, and download files** lacks genuine independence. Evaluate **effective control**, rather than counting names.

### 6.3. Depth of Independence

Quorum should span multiple axes:

- **Human:** distinct custodians sharing no identities or delegated accounts.
- **Organizational:** avoid placing all shares under one manager or coercible group.
- **Physical:** separate sites, vaults, hardware, and backup media.
- **Logical:** separate IdPs, admin domains, MFA factors, roles, and approval workflows where sensible.
- **Temporal:** prevent one person from collecting shares sequentially without oversight.
- **Operational:** prevent one CI/CD pipeline or automation from reading all share stores.

**Absolute independence is hard**; e.g., many systems share a cloud IdP or management network. Explicitly document shared dependencies and test scenarios where those shared dependencies fail.

## 7. Managing Shares and Recovery Material

### 7.1. A Share Is a Sensitive Asset

Manage each share as a **secret with a lifecycle**:

| Attribute | Record |
|---|---|
| **Share set ID** | Set belonging to one generation/recovery secret |
| **Share index** | Unique index within set, avoiding duplicates |
| **Threshold/total** | M and N per approved policy |
| **Target key identity** | Key ID/version, purpose, and HSM/KMS domain |
| **Algorithm/format** | Scheme/version, encoding, implementation parameters |
| **Custodian identity** | Who is accountable for holding the share |
| **Creation/rotation time** | When created, rotated, or reassigned |
| **Integrity/authenticity** | How tampering/substitution is detected |
| **Storage/custody location** | Vault/device/site and access controls |
| **Status** | Active, sealed, transferred, revoked, destroyed, suspected exposed |

Never put **share bytes, PINs, activation secrets, or recovery passwords** into routine key inventories/logs. Inventories hold metadata and custody evidence; share material lives inside approved storage.

### 7.2. Protecting Shares at Rest

- **Encrypt at rest** using appropriate mechanisms, with protection keys independent of the share set being backed up.
- Use **tamper-evident packaging/seals** for physical media if workflows require.
- Store inside **dedicated vaults or hardware** with access logs and custodians.
- Separate shares from **share set metadata, recovery instructions, and target system details** to impede attackers piecing everything together.
- Inventory periodically, confirming **custodians remain eligible** and media is intact.
- Never photograph/scan or drop into email/chat/tickets as a "backup".
- Maintain **custody transfer** procedures when staff leave, change roles, or lose devices.

### 7.3. Protecting Shares in Transit and Use

When shares move into a recovery boundary:

- Use **authenticated, encrypted channels** and verified endpoints.
- Avoid uncontrolled temp files, clipboards, shell history, debug dumps, and crash dumps.
- Verify **share set ID, index, threshold, keyRef/version, and integrity** prior to combining.
- Feed shares strictly into **approved HSM/recovery tools**; prefer schemes reconstructing inside HSMs or secure boundaries.
- Minimize share/secret memory residency and zeroize buffers per platform capabilities.
- Audit **participants, actions, timestamps, and outcomes**, never secret contents.

### 7.4. Share Rotation and Custodian Replacement

When a custodian departs:

1. Verify where their share resides, seal/device state, and any exposure indicators.
2. **Never merely overwrite the custodian name in inventory** and pretend the old share stays safe.
3. Per implementation, regenerate a **fresh share set** from the secret/key or run supported **resharing** protocols.
4. Revoke old credentials/tokens/vault access; revoke or destroy old shares per procedure.
5. Test threshold recovery with the new share set; reconcile key identity/version.
6. Update custody records, approvals, and audits.

**Replacing a share differs from replacing a custodian.** Under standard Shamir, changing custodians may require **re-sharing/re-generation**; under threshold cryptography, resharing is a dedicated protocol requiring implementation support.

### 7.5. Lost, Suspected Exposed, or Corrupted Shares

| Event | Action |
|---|---|
| **One share lost** with at least M safe shares left | Assess exposure, generate new share set/custody, retire old set per policy |
| **Share suspected exposed** below threshold | Do not assume total safety; investigate, rotate/reshare promptly per risk |
| **M shares potentially exposed** | Treat secret/key as compromised; isolate, replace material, assess dependent data |
| **Share corrupted/unreadable** | Use valid spare share if policy provides; never lower threshold arbitrarily |
| **Share set metadata lost** | Use trusted backup inventories/ceremony records; never guess index/version |
| **Custodian unreachable** | Trigger succession/continuity policy; never impersonate or bypass quorum |

**Never lower M during an incident due to missing staff.** Threshold reductions are security policy changes needing separate approval, impact analysis, and potentially regenerating the share set.

## 8. Recovery Ceremony: Controlled Restoration Workflow

### 8.1. Pre-Ceremony: Verify Request

The recovery coordinator opens a request specifying:

- **Incident/change ticket** and rationale: DR, HSM failure, key migration, lost material, or scheduled test.
- **Target key identity:** key ID/version, purpose, algorithm, provider/partition, tenant/environment.
- **Recovery scope:** restore key object, reconstruct backup wrapping key, restore CA signing domain, or open data archives.
- **Business owner/impact:** dependent services, RTO/RPO, any legal holds.
- **Expected M/N:** threshold and approved custodian roster.
- **Approved environment:** HSM/DR site, firmware/provider compatibility, secure workstation.
- **Recovery authority:** approvers, operators, witnesses/auditors.

Reject generic requests like **"recover all production keys"** lacking scope and key inventories.

### 8.2. During Ceremony

~~~mermaid
sequenceDiagram
    participant CO as Recovery Coordinator
    participant A as Custodian A
    participant B as Custodian B
    participant C as Custodian C
    participant OP as HSM/KMS Operator
    participant AU as Independent Auditor
    CO->>AU: Open ceremony, incident ID, target keyRef
    CO->>A: Verify identity + custody share
    CO->>B: Verify identity + custody share
    CO->>C: Verify identity + custody share
    A-->>OP: Approve/submit share 1 via secure interface
    B-->>OP: Approve/submit share 2 via secure interface
    C-->>OP: Approve/submit share 3 via secure interface
    OP->>OP: Verify M-of-N, share set, target, policy
    OP->>OP: Restore/reconstruct inside approved boundary
    OP-->>CO: Outcome, key identity/version, status
    AU->>AU: Reconcile approvals, audit, and evidence
~~~

Control steps:

1. **Two people verify target key** independently via ticket/inventory and provider console.
2. **Authenticate each custodian** with individual identity, MFA/hardware token, and custody check.
3. Verify **share set/version/index**; reject duplicates, wrong sets, or revoked shares.
4. Reach threshold M under **current effective policy**, rejecting off-roster approvals.
5. Execute restore/reconstruction using **approved tools/providers** inside secure boundaries.
6. Verify key attributes: **key ID/version, algorithm, usage, exportability, state, policy, owner**.
7. Grant only required rights, preferring **temporary grants** and time-bound recovery roles.
8. Audit outcomes and clean up temporary material per capabilities.

### 8.3. Post-Ceremony: Verify Keys and Data

Do not stop merely because restore commands return success. Verify:

- Compare **key fingerprint/identifier or provider object identity** with approved backups/manifests if supported.
- Inspect **algorithm, key usage, policy, exportability, state, and tenant scope**.
- Run prepared **test vectors/synthetic ciphertext** to confirm Encrypt/Decrypt or Sign/Verify match purpose.
- Recover a sample **wrapped DEK + ciphertext + AAD** to verify end-to-end data recovery.
- Inspect **KMS/HSM audits, IAM grants, key versions, and replication**.
- Remove temporary permissions, close sessions, revoke activation credentials per policy.
- Reseal shares/media, verify custody, and produce post-ceremony reports.

**Never Sign production documents or Decrypt real customer data solely to prove HSM recovery** when equivalent test materials exist. Recovery validation must stay inside approved data and scope.

### 8.4. If the Ceremony Fails

If fewer than M custodians appear, shares mismatch, or the HSM rejects:

1. Halt workflow; **never lower threshold** or substitute another person's share.
2. Preserve evidence and audits without leaking share material.
3. Classify failure: identity, custody, share set/version, device/firmware, HSM partition, policy, backup corruption, or dependency.
4. Follow authorized incident/continuity escalation.
5. Use alternate recovery sites or spare shares **only when pre-approved by policy and integrity-verified**.
6. Record RTO impact and risk acceptance/escalation decisions.

## 9. KMS/HSM: Provider-Dependent Quorum and Backup/Restore

### 9.1. Not Every KMS Allows Customer Key Export

| Service Type | How Recovery Might Work | What Must Be Verified |
|---|---|---|
| **Provider-managed KMS key** | Provider handles durability/replication; customer may lack export | Service recovery SLA, region/account controls, deletion behavior, key access policies |
| **Customer-managed HSM key** | Back up/restore key objects via HSM-native backups or secure replication | Backup format, M-of-N controls, firmware/partition compatibility |
| **BYOK/imported key** | Customer protects origin material and import/backup workflows | Import wrapping key, exportability, key origin, backup lifecycle |
| **On-prem HSM cluster** | Replicate/restore secure objects across partitions/devices | Quorum cards, security domain, backup key, quorum policy |
| **Software keystore** | Back up encrypted keystores and protection secrets/passwords | Password custody, file integrity, access logs, copies in CI/DR |

**A KMS with automatic durability does not necessarily support customer-managed Shamir shares.** An HSM with M-of-N security officer cards does not necessarily let customers manually split raw private keys. Distinguish **provider service availability**, **key material backup**, **key object restore**, and **customer approval quorum**.

### 9.2. Multiple Quorum Layers May Coexist

A recovery flow may layer:

1. **Business approval quorum:** M people approving recovery need.
2. **HSM security officer quorum:** M tokens/operator credentials activating domain/backup restoration.
3. **Cryptographic recovery shares:** M shares reconstructing recovery wrapping secrets.
4. **IAM approvals:** temporary rights for operators to invoke restore APIs.

Never conflate these into **"3-of-5 met"** when three distinct gates exist. Document each threshold, participant list, and evidence separately.

### 9.3. Restoring a Backup Blob Is Not Reconstructing a Key

An HSM backup blob may be **encrypted under a backup wrapping key and bound to a security domain**. Restoration may require:

- Compatible, properly initialized HSM.
- Backup wrapping key/secret and quorum authorization.
- Identical or compatible firmware, partition, security domain.
- Restore permissions and integrity checks.

In this model, **raw keys may never leave the HSM**. Quorum unlocks restoration while hardware handles object import/restore. Do not portray every HSM backup as collecting M private-key pieces and gluing them together on a laptop.

### 9.4. Provider Questions Prior to Design

- Does quorum govern **backup, restore, key generation, activation, policy edits, or key usage**?
- Is M/N customer-configurable or provider-fixed?
- Must custodians be **security officers** or can workload principals act?
- How are shares/tokens generated and distributed? Do integrity/versioning exist?
- Can backups restore across **regions/sites/HSMs**?
- Do key IDs/material versions stay identical post-restore?
- Does the provider support **non-exportable restore** and what audit evidence exists?
- If a custodian loses a token/share, what succession/resharing exists?
- How do disabling/destroying keys affect backups/replicas?
- Does the provider enforce attempt limits, lockouts, recovery windows, or dual-control semantics?

## 10. Quorum by Key Type

### 10.1. Root KEK / Recovery Wrapping Key

Typically high blast radius. Quorum may protect **recovery roots** or HSM backup restore rights. Require:

- Offline custody or HSM-native backups.
- Geographic/organizational dispersion and dual control.
- Recovery roots kept outside the storage/identity domains of the ciphertext/backups they protect.
- DR restore testing verifying exact key fingerprints/objects.
- Rotation/resharing workflows when custodians leave.

### 10.2. Tenant KEK

If each tenant owns a KEK, scope recovery strictly to **exact tenant and exact key version**. Never give one quorum blanket ability to unlock all tenants unless business mandates it. Separate:

- Authority to **restore KEK objects**.
- Authority to **Unwrap EDKs** for applications.
- Authority to **read plaintext records** per user/service.

A custodian helping recover a KEK does not automatically gain tenant data read permissions.

### 10.3. DEK

In envelope encryption, DEKs typically generate per object/record/batch and wrap under KEKs. Recovery normally **restores KEK or KMS/HSM access** to unwrap EDKs rather than backing up individual plaintext DEKs.

If DEKs require separate escrow/backup, weigh blast radius, wrapped copy counts, and re-encryptability. Never dump batches of plaintext DEKs into an archive just to simplify recovery.

### 10.4. Private Signing Key

Recovering a private signing key restores signing availability yet **also restores power to mint new signatures under the old identity**. Thus:

- Quorum restores need **business approval and key-purpose restrictions**.
- Confirm keys/certificates remain trusted and uncompromised/unrevoked.
- If compromised, usually require **new key pairs/certificates** rather than restoring exposed material to keep signing.
- Public keys/certificate chains and timestamps can back up separately for historical Verify; private keys are unnecessary solely for Verify.

### 10.5. CA Root/Intermediate Key

CA private keys issue certificates and/or sign CRLs per profile. Recovery demands strict **PKI governance, ceremonies, and HSM quorum**:

- Check CA identity, policy, serial databases, audits, and issuance states.
- Never let one person unilaterally restore and issue certificates.
- Constrain **keyCertSign/cRLSign** usage and CA constraints.
- Test chains, CRL/OCSP signers, and DR per CA policy.
- If CA keys are compromised, **never restore for continued use**; distrust/roll over the hierarchy.

### 10.6. HMAC/Shared Secret

HMAC secrets are typically shared across parties. Recovery widens who knows the secret, increasing impersonation risk. Consider:

- Generating fresh secrets and coordinating partner distribution.
- Scoping secrets per partner/protocol/tenant.
- Requiring quorum for exports/restores; never send raw secrets over shared channels.
- Anti-replay, grace windows, key IDs/versions, and revoking old secrets.

## 11. Quorum Alone Cannot Fix Key Compromise

Backups/secret shares restore availability, yet once material has leaked:

- **Restoring identical key bytes** does not eliminate copies attackers hold.
- **Reconstructing secrets from M shares** does not prove nobody copied the secret earlier.
- **Non-exportable HSMs** cannot block Sign/Decrypt abuse if calling principals are compromised.
- **Approval quorums** can be bypassed if an admin holds direct out-of-band API access.

Distinguish:

| Incident | Response Direction |
|---|---|
| **HSM/hardware loss**, uncompromised keys | Quorum restore, verify key identity and integrity |
| **One share lost**, sufficient safe shares remain | Recover/reshare per policy, investigate custody |
| **Share suspected exposed**, below threshold | Isolate, investigate, rotate share set/secret promptly per risk |
| **M shares exposed** | Treat recovery secret/key as compromised; replace material and assess data |
| **Private key exported/copied** | Never restore to continue trusting; rotate key pairs/certs or data keys |
| **Only operator credential compromised** | Revoke identities/sessions/grants, audit operations, assess key usage |

**Recovery and incident response often run in parallel**: one track preserves service recoverability while the other decides whether key material must be replaced. Never skip trust decisions due to DR urgency.

## 12. Java 17: Simulating a 3-of-5 Quorum Approval Gate

This example simulates **quorum authorization** before allowing an operator to run a recovery action. It verifies:

- Valid incident/request and scoped target key.
- At least **M distinct custodians** among N authorized custodians.
- Each approval binds exact **keyRef and action**.
- Custodians remain active, hold role **RECOVERY_CUSTODIAN**, authenticated and MFA-verified.
- Approvals are unexpired, explicitly consented, and tied to the exact request.
- **Separation of duties:** requesters/operators never count toward quorum.
- When policy mandates, custodians reside in **independent domains/sites**.

**This is not Shamir Secret Sharing, holds no key bytes, combines no shares, and calls no KMS/HSM.** `authenticated`/`MFA`/`incidentValidated` flags are mocked booleans. Production needs cryptographically verified approvals/identities, tamper-resistant workflows, provider enforcement, and durable auditing.

~~~java
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QuorumApprovalDemo {

    enum Role {
        RECOVERY_CUSTODIAN,
        KEY_OWNER,
        HSM_OPERATOR,
        SECURITY_APPROVER,
        AUDITOR
    }

    enum Action {
        RESTORE_HSM_BACKUP,
        RESTORE_KEY_OBJECT,
        RECONSTRUCT_RECOVERY_SECRET
    }

    record Custodian(
            String id,
            String independentDomain,
            boolean active,
            Set<Role> roles) {
        Custodian {
            if (id == null || id.isBlank()
                    || independentDomain == null
                    || independentDomain.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid custodian identity");
            }
            roles = Set.copyOf(Objects.requireNonNull(roles));
        }
    }

    record RecoveryPolicy(
            int threshold,
            int totalCustodians,
            String targetKeyRef,
            Action action,
            boolean requireDistinctDomains,
            Map<String, Custodian> custodians) {
        RecoveryPolicy {
            if (threshold < 1 || totalCustodians < threshold
                    || custodians == null
                    || custodians.size() != totalCustodians) {
                throw new IllegalArgumentException(
                        "Invalid M-of-N policy");
            }
            Objects.requireNonNull(targetKeyRef);
            Objects.requireNonNull(action);
            custodians = Map.copyOf(custodians);
        }
    }

    record RecoveryRequest(
            String incidentId,
            String requesterId,
            String executorId,
            String targetKeyRef,
            Action action,
            boolean incidentValidated,
            boolean scopeApproved) {
        RecoveryRequest {
            Objects.requireNonNull(incidentId);
            Objects.requireNonNull(requesterId);
            Objects.requireNonNull(executorId);
            Objects.requireNonNull(targetKeyRef);
            Objects.requireNonNull(action);
        }
    }

    // Approval metadata only; this is NOT a Shamir share.
    record Approval(
            String approvalId,
            String custodianId,
            String targetKeyRef,
            Action action,
            boolean authenticated,
            boolean mfaVerified,
            boolean approved,
            Instant expiresAt) {
        Approval {
            Objects.requireNonNull(approvalId);
            Objects.requireNonNull(custodianId);
            Objects.requireNonNull(targetKeyRef);
            Objects.requireNonNull(action);
            Objects.requireNonNull(expiresAt);
        }
    }

    record Decision(
            boolean allowed,
            int validApprovals,
            String reason) {}

    static Decision evaluate(
            RecoveryPolicy policy,
            RecoveryRequest request,
            List<Approval> approvals,
            Instant now) {

        Objects.requireNonNull(policy);
        Objects.requireNonNull(request);
        Objects.requireNonNull(approvals);
        Objects.requireNonNull(now);

        if (request.incidentId().isBlank()
                || !request.incidentValidated()
                || !request.scopeApproved()) {
            return new Decision(false, 0, "REQUEST_NOT_APPROVED");
        }
        if (!policy.targetKeyRef().equals(request.targetKeyRef())
                || policy.action() != request.action()) {
            return new Decision(false, 0, "TARGET_OR_ACTION_MISMATCH");
        }
        if (request.requesterId().equals(request.executorId())) {
            return new Decision(false, 0, "REQUESTER_CANNOT_EXECUTE");
        }

        Set<String> seenCustodians = new HashSet<>();
        Set<String> seenDomains = new HashSet<>();
        Set<String> seenApprovalIds = new HashSet<>();

        for (Approval approval : approvals) {
            if (approval == null
                    || approval.approvalId().isBlank()
                    || !seenApprovalIds.add(approval.approvalId())) {
                return new Decision(false, 0, "INVALID_OR_DUPLICATE_APPROVAL");
            }
            if (!seenCustodians.add(approval.custodianId())) {
                return new Decision(false, 0, "DUPLICATE_CUSTODIAN");
            }
            if (approval.custodianId().equals(request.requesterId())
                    || approval.custodianId().equals(request.executorId())) {
                return new Decision(false, 0, "SEPARATION_OF_DUTIES_VIOLATION");
            }

            Custodian custodian =
                    policy.custodians().get(approval.custodianId());
            if (custodian == null || !custodian.active()
                    || !custodian.roles().contains(
                            Role.RECOVERY_CUSTODIAN)) {
                return new Decision(false, 0, "CUSTODIAN_NOT_AUTHORIZED");
            }
            if (!approval.authenticated() || !approval.mfaVerified()
                    || !approval.approved()
                    || !now.isBefore(approval.expiresAt())) {
                return new Decision(false, 0, "APPROVAL_NOT_VALID");
            }
            if (!policy.targetKeyRef().equals(
                        approval.targetKeyRef())
                    || policy.action() != approval.action()) {
                return new Decision(false, 0, "APPROVAL_SCOPE_MISMATCH");
            }
            if (policy.requireDistinctDomains()
                    && !seenDomains.add(
                            custodian.independentDomain())) {
                return new Decision(false, 0, "DOMAIN_NOT_INDEPENDENT");
            }
        }

        if (approvals.size() < policy.threshold()) {
            return new Decision(
                    false, approvals.size(), "QUORUM_NOT_REACHED");
        }
        return new Decision(
                true, approvals.size(), "QUORUM_APPROVED");
    }

    private static Approval approval(
            String id, String keyRef, Action action, Instant expiry) {
        return new Approval(
                "approval-" + id,
                id,
                keyRef,
                action,
                true,  // Demo only: authenticated identity
                true,  // Demo only: MFA verified
                true,  // Demo only: explicitly approved
                expiry);
    }

    private static void print(
            String label, Decision decision) {
        System.out.println(label + ": "
                + decision.allowed() + " / "
                + decision.validApprovals() + " / "
                + decision.reason());
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T00:00:00Z");
        Instant expiry = now.plusSeconds(900);
        String keyRef = "production-recovery-root/v4";
        Action action = Action.RESTORE_HSM_BACKUP;

        Map<String, Custodian> custodians = Map.of(
                "A", new Custodian("A", "site-north", true,
                        Set.of(Role.RECOVERY_CUSTODIAN)),
                "B", new Custodian("B", "site-central", true,
                        Set.of(Role.RECOVERY_CUSTODIAN)),
                "C", new Custodian("C", "site-south", true,
                        Set.of(Role.RECOVERY_CUSTODIAN)),
                "D", new Custodian("D", "offline-vault", true,
                        Set.of(Role.RECOVERY_CUSTODIAN)),
                "E", new Custodian("E", "dr-site", true,
                        Set.of(Role.RECOVERY_CUSTODIAN)));

        RecoveryPolicy policy = new RecoveryPolicy(
                3, 5, keyRef, action, true, custodians);
        RecoveryRequest request = new RecoveryRequest(
                "INC-2026-0042",
                "coordinator",
                "hsm-operator",
                keyRef,
                action,
                true,
                true);

        Approval a = approval("A", keyRef, action, expiry);
        Approval b = approval("B", keyRef, action, expiry);
        Approval c = approval("C", keyRef, action, expiry);
        Approval d = approval("D", keyRef, action, expiry);

        print("Two approvals",
                evaluate(policy, request, List.of(a, b), now));
        print("Three independent approvals",
                evaluate(policy, request, List.of(a, b, c), now));
        print("Duplicate custodian",
                evaluate(policy, request,
                        List.of(a, b, approval("A", keyRef, action, expiry)),
                        now));
        print("Wrong target key",
                evaluate(policy, request,
                        List.of(a, b, approval(
                                "C", "other-key/v1", action, expiry)),
                        now));
        print("Expired approval",
                evaluate(policy, request,
                        List.of(a, b, approval(
                                "C", keyRef, action, now)),
                        now));
        print("Requester attempts to approve",
                evaluate(policy, request,
                        List.of(a, b, approval(
                                "coordinator", keyRef, action, expiry)),
                        now));
        print("Four approvals",
                evaluate(policy, request,
                        List.of(a, b, c, d), now));
    }
}
~~~

Save as **QuorumApprovalDemo.java** and run with **JDK 17+**:

~~~bash
javac QuorumApprovalDemo.java
java QuorumApprovalDemo
~~~

Expected logical output:

~~~text
Two approvals: false / 2 / QUORUM_NOT_REACHED
Three independent approvals: true / 3 / QUORUM_APPROVED
Duplicate custodian: false / 0 / DUPLICATE_CUSTODIAN
Wrong target key: false / 0 / APPROVAL_SCOPE_MISMATCH
Expired approval: false / 0 / APPROVAL_NOT_VALID
Requester attempts to approve: false / 0 / SEPARATION_OF_DUTIES_VIOLATION
Four approvals: true / 4 / QUORUM_APPROVED
~~~

### 12.1. What Is Verified?

| Check | Rationale |
|---|---|
| 3 distinct custodians | Prevents counting one person multiple times |
| Each custodian active with right role | Rejects approvals from offboarded staff |
| MFA and authenticated identity | Mitigates forged approvals |
| KeyRef/action match | Prevents reusing approvals for another key |
| Expiry | Blocks replaying stale approvals |
| Domain diversity | Avoids all approvers sharing one failure domain |
| Requester/operator separated | Separation of duties |
| Incident/scope approved | Blocks key recovery lacking clear purpose |

### 12.2. Demo Limitations

1. **No digital signatures on approvals**: production must verify approvals via trusted IdPs/workflows resisting tampering/replay.
2. **No Shamir shares**: code merely counts approvals without splitting/combining secrets.
3. **No KMS/HSM**: executes no real key restoration or reconstruction.
4. **MFA is a mocked boolean**: never substitutes for authenticators/hardware-backed identities.
5. **Domains are config strings**: production must validate genuine independence rather than trusting caller inputs.
6. **No audit persistence**: production writes immutable events with correlation IDs.
7. **No distributed locking/transactions**: concurrent approvals need workflow state machines preventing double execution.
8. **No policy versioning**: production logs policy revisions/effective timestamps and blocks downgrades.
9. **No emergency succession**: lost/offboarded custodian workflows require dedicated designs.
10. **No share integrity checks**: when using SSS/HSM tokens, verify share sets/indices/authenticity per implementation.

**Key lesson:** Approval quorum proves only that enough valid people consented to **a specific recovery action**. It does not prove secrets were split with Shamir, keys restored accurately, or data recovered successfully.

## 13. Threat Model: How Can Quorum Fail?

### 13.1. Threats to Confidentiality

| Risk | Impact | Controls |
|---|---|---|
| **M custodians collude** | Reaches threshold and reconstructs secret out of scope | Custodian independence, auditing, alerts, time-bound recovery |
| **One admin controls multiple share stores** | Nominal quorum yet one person holds effective control | Effective-control reviews, separate IAM/vaults/sites |
| **Shares copied via clipboard/logs/crash dumps** | Secret material escapes custody | Secure interfaces, dump controls, zero raw secret logging |
| **Backup wrapping key and shares stolen together** | Attackers unlock backup material | Independent hierarchy, offline custody, distinct quorum |
| **Recovery workstation compromised** | Shares/secrets stolen mid-ceremony | Dedicated hardened hosts, attestation, isolation, rebuild |
| **Shares sent via email/chat/tickets** | Unrevocable duplicate copies | Prohibit plaintext transfers, approved channels |
| **Custodians phished/coerced** | Unauthorized approvals/shares used | Hardware MFA, verification callbacks, two-person witnesses |
| **Fake recovery request** | Custodians tricked into out-of-scope recovery | Ticket validation, out-of-band approval |
| **Share set substitution** | Shares from another key/version mixed | Set IDs, target keyRef, integrity/version checks |
| **Replay old approvals** | Unauthorized repeated recovery | Request nonces, expiry, one-time approvals, signed audits |

### 13.2. Threats to Availability

| Risk | Impact | Controls |
|---|---|---|
| **M shares lost/corrupted** | Below threshold, key unrecoverable | Redundant custody, inventories, tested spares/resharing |
| **N-M+1 custodians unavailable** | Fewer than M remain | Succession plans, geographic dispersion, on-call rosters |
| **One site outage wipes multiple shares** | Common-mode failure | Geographic and dependency dispersion |
| **HSM firmware incompatible with backup** | Restore fails | Compatibility matrices, vendor-supported upgrade paths |
| **Recovery root lost with production site** | Unable to open backups in DR | Independent root custody and DR sites |
| **Quorum set too high** | Misses RTO | Availability modeling and ceremony drills |
| **Threshold lowered ad-hoc during incident** | Trades away security for availability | Separate policy change approvals; zero bypasses |
| **Custodian offboarding without handover** | Lost shares or lost participation | Succession/custody transfers prior to departure |

### 13.3. Threats to Integrity and Accountability

- **Wrong key restored:** test key backup imported as production or vice versa.
- **Old backup rollback:** restoring an older policy/key version with broader privileges.
- **Share index collision:** identical index counted twice or shares mixed across sets.
- **Policy downgrade:** lowering M or editing custodian lists mid-recovery.
- **Unapproved key export:** recovery turned into out-of-scope raw key export.
- **Audit deletion:** operator executing restore also able to delete evidence.
- **Concurrent ceremonies:** two workflows restoring or rotating keys simultaneously into inconsistent states.

Controls:

1. **Immutable key identities/versions** and integrity/authenticity-checked backup manifests.
2. **Approved policy revisions** immune to mutation by requests.
3. Verify **share set ID/index/threshold** before combining.
4. Separate **recovery authorization** from **export permissions**.
5. Ship audits to independent systems or tamper-evident stores.
6. Use **one-time ceremony IDs, locking, and idempotency** to block replay/concurrency.
7. Verify **key fingerprints/provider object metadata** post-restore.

### 13.4. Insider Collusion and Common-Mode Failure

A 3-of-5 scheme collapses if:

~~~text
Custodians A, B, C belong to the same admin group
All shares reside in the same vault
One global administrator can reset identity/MFA for all three
One CI pipeline can read every share file

=> N=5 on paper, yet the effective failure domain may be just 1.
~~~

Quorum reviews must answer: **who can actually extract shares, reset custodian access, edit policies, or tamper with hardware**? Multiplying headcount while sharing root admin credentials gives zero true independence.

## 14. Disaster Recovery: Connecting Quorum to RTO/RPO

### 14.1. Recovery Objectives

- **RTO (Recovery Time Objective):** maximum target duration to restore service.
- **RPO (Recovery Point Objective):** acceptable data/point-in-time loss upon recovery.

Quorum can dominate RTO: paging enough custodians, authenticating, unlocking vaults, restoring HSMs, and verifying keys. If services must return in 30 minutes yet custodians need a 6-hour flight to another site, the design misses RTO.

### 14.2. Estimating Recovery Time

~~~text
T_recovery =
    T_detect + T_decision
  + T_contact_custodians
  + T_quorum_approval
  + T_access_backup_media
  + T_HSM_restore
  + T_key_validation
  + T_data_restore
  + T_service_reconnect
~~~

Steps may overlap, yet identify the **critical path**. Never measure solely HSM restore commands; finding people and restoring trust/IAM count toward RTO.

### 14.3. Dependency Graph of a Recovery

~~~mermaid
flowchart TD
    A["Encrypted database backup"] --> B["Envelope metadata + EDK"]
    B --> C["Tenant KEK / key object"]
    C --> D["KMS/HSM key backup"]
    D --> E["Backup wrapping key / recovery root"]
    E --> F["M-of-N custody + quorum"]
    F --> G["HSM restore / recovery"]
    G --> H["IAM, policies, key versions"]
    H --> I["Decrypt/verify sample data"]
    I --> J["Restore application service"]
    K["Schema + AAD + format metadata"] --> I
    L["Trusted identity + resource authorization"] --> J
~~~

Missing one dependency means **key restore can succeed while data recovery still fails**—e.g., key objects restore yet database backups lack EDKs or AAD schemas.

### 14.4. Phased Recovery Runbook

**Pre-Incident**

- Identify critical keys, owners, purposes, versions, and dependency graphs.
- Define M/N per recovery type rather than applying one generic quorum across all keys.
- Build backups using provider-supported mechanisms and protect backup wrapping keys independently.
- Distribute shares/tokens to custodians; verify custody and succession.
- Define DR sites, HSM compatibility, RTO/RPO, and identity dependencies.
- Rehearse ceremonies and end-to-end data restores with synthetic data.

**During Incident**

- Verify incident, scope, target keyRef/version, and compromise extent.
- Isolate affected production/backup credentials.
- Engage exact custodians and meet quorum under active policy.
- Restore exact backup objects inside HSM/secure environments.
- Verify key identity, usage, exportability, policies, and states.
- Restore data/EDKs/AAD/schemas; test Decrypt/Verify under proper permissions.
- Issue temporary grants and restore services incrementally.

**Post-Incident**

- Revoke temporary permissions, close sessions, reseal shares.
- Inspect audits, backup copies, old shares, and key material exposure.
- If compromise indicators exist, rotate/replace keys and re-encrypt/re-sign per risk.
- Reconcile RTO/RPO, missing data, and unrestored dependencies.
- Produce post-incident reports and quorum/custody action items.

### 14.5. Post-Recovery Key Rotation

Post-DR, never assume restored keys stay **active write keys**. Decide:

- Retain restored versions for **historical decrypt/verify** or activate for new writes?
- Any evidence attackers accessed backup/DR environments?
- Should **recovery roots, backup wrapping keys, or share sets** rotate post-ceremony?
- Was any key material imported into lower-trust boundaries?
- Must KMS aliases, IAM policies, key registries, and consumer caches update?

If keys leaked during the incident, **restoring original material to keep using it** perpetuates compromise. Recovery success and security recovery are distinct decisions.

## 15. Testing Quorum and Recovery

### 15.1. Quorum Authorization Tests

| Test Case | Expected | What to Prove |
|---|---|---|
| M-1 valid custodians | **DENY** | Threshold unmet |
| M independent valid custodians | **ALLOW** | Quorum satisfied |
| One custodian submits two approvals | **DENY/no count inflation** | Unique identity |
| Off-roster approver | **DENY** | Custodian authorization |
| Offboarded custodian | **DENY** | Identity lifecycle |
| MFA fails | **DENY** | Authentication strength |
| Expired approval | **DENY** | Freshness |
| Approval for key A used to restore key B | **DENY** | Scope binding |
| Approval for RESTORE used for EXPORT | **DENY** | Action binding |
| Requester also acts as custodian approver | **DENY if SoD requires** | Separation of duties |
| Operator self-approves own execution | **DENY if SoD requires** | Independent approval |
| M approvals from one domain | **DENY if policy requires diversity** | Failure-domain independence |
| Stale policy revision | **DENY** | Anti-rollback |
| Approval replayed in another ceremony | **DENY** | One-time request binding |

### 15.2. Shamir/Secret-Share Tests

When using SSS, test using vetted implementations:

- **M-1 shares** fail to reconstruct secrets.
- **M shares** from the exact share set reconstruct the exact secret.
- M shares containing **duplicate indices** are rejected.
- Mixing shares from **different share sets/versions** fails.
- Tampered/corrupted shares are caught by appropriate integrity/authentication controls.
- Shares never leak via logs, crash dumps, telemetry, or temp files.
- Re-sharing/rotation produces a fresh set while retiring/zeroizing old sets per procedure.
- Recovery in the DR boundary produces identical key identities/fingerprints where semantics require.

**Never test by collecting enough shares of production keys on a developer laptop.** Use test secrets and approved environments.

### 15.3. HSM/KMS Restore Tests

- Backup blobs restore onto compatible hardware/partitions.
- HSMs demand exact **M-of-N tokens/security officers** for designated actions.
- Restoring into wrong domains/backup keys is denied.
- Key usage/algorithm/exportability post-restore match manifests.
- KMS IAM/key policies enforce exact principals and operations.
- Restoration does not silently flip keys from disabled/retired to active new-use.
- Audit logs record request ID, operator, custodian, keyRef/version, and outcome.
- KMS region outages follow DR plans without hardcoded secrets.

### 15.4. End-to-End Data Recovery Tests

A meaningful DR test must:

1. Restore **ciphertext backups** and metadata.
2. Meet quorum to recover exact KEKs/backup roots.
3. Restore/resolve EDKs and wrapping contexts.
4. Decrypt synthetic records with exact **nonces, AAD, algorithms, and key versions**.
5. Verify integrity; mismatched data or wrong tenants are rejected.
6. Confirm application authorization and auditing.
7. Measure **actual RTO/RPO**.
8. Revoke temporary grants and close ceremonies.

**HSM restore success does not prove database restore success**; conversely, database restore success does not prove key hierarchies recover.

## 16. Case Study: Recovering Production KEKs After Primary HSM Failure

### 16.1. Context

A payments platform runs:

~~~text
Production:
  HSM cluster A at primary site
  Tenant KEK v7 protecting EDKs of invoice DEKs
  Database storing ciphertext, EDKs, nonces, AAD schemas

Recovery:
  HSM backup blob B-2026-11
  Backup wrapping key under independent custody
  5 recovery custodians, 3-of-5 threshold
  HSM DR cluster B at alternate site

Services:
  Billing Reader, Billing Writer, Migration Worker
~~~

HSM cluster A suffers hardware failure and cannot be repaired onsite. No compromise indicators appear; classified as an **availability failure**.

### 16.2. Flawed Design to Avoid

~~~text
Operator downloads backup blob and recovery secret onto a laptop.
Operator uses a shared admin account to restore.
Key imports into a temporary software keystore.
Billing Reader receives Decrypt permissions across all tenants.
Zero auditing or custodian participation.
~~~

This breaks custody, exposes raw keys, skips quorum, and over-privileges data access.

### 16.3. 3-of-5 Workflow

**Step 1 — Declare recovery.** Incident commander confirms HSM outage, target **KEK-v7**, backup ID, purpose, RTO, and tenant scope.

**Step 2 — Verify backup.** Backup custodian and auditor inspect manifest, timestamp, integrity, and DR HSM compatibility. No material leaves approved boundaries.

**Step 3 — Call custodians.** Reach A–E over authenticated out-of-band channels; verify identities/MFA and share set versions. If only A+B appear, **quorum is unmet**.

**Step 4 — Conduct ceremony.** A+B+C join. HSM/operator verifies M-of-N, security domain, action RESTORE_HSM_BACKUP, and target keyRef.

**Step 5 — Restore inside HSM.** Backup objects restore into DR HSM via provider-supported workflows. Key material never exports raw onto laptops.

**Step 6 — Validate.** Verify key object identity, algorithm, usage, non-exportability, state, and key policies. Run synthetic EDKs/ciphertext to test Unwrap/Decrypt.

**Step 7 — Restore service.** Update KMS/HSM endpoints and IAM grants scoped to tenants/readers; ramp traffic gradually and monitor errors.

**Step 8 — Close ceremony.** Revoke temporary roles, confirm shares resealed, complete audits, and measure RTO.

### 16.4. Outcomes and Post-Incident Questions

- **Data recovery** succeeds because ciphertext, EDKs, AAD, and KEK versions recovered together.
- No DEK replacement needed when material was uncompromised and key identity/backup integrity held.
- Do not automatically mark KEK-v7 as new-write key if incident policy mandates pre-checks.
- Custodians A/B/C hold no permission to read invoice plaintext; Billing Reader still goes through application authorization.
- If the DR HSM assigns new provider object IDs, registries must map **old keyRef → restored object** with auditing and validation.

Post-incident, ask: why did the primary HSM fail, how recent were backups, did DR hold sufficient capacity, did custodians meet quorum within RTO, was firmware compatible, were temporary grants cleared, and do recovery roots need rotation/resharing?

## 17. Incident Response: When Quorum or Recovery Material Is Compromised

### 17.1. One Share Suspected Exposed

1. Identify share set ID, custodian, index, storage location, and suspected exposure window.
2. Check whether attackers could grab more shares via shared admins/IdPs/sites.
3. Even below threshold, **isolate and assess**; never treat <M as risk-free.
4. Trigger **resharing/recovery secret rotation** per scheme and provider.
5. Revoke old shares, tokens, vault access, and approval credentials.
6. Audit for anomalous ceremonies/recoveries.

### 17.2. M Shares or Recovery Secret Exposed

1. Treat recovery secrets/keys as potentially **compromised**.
2. Isolate backup/recovery endpoints; revoke access and sessions.
3. Identify all key objects/data keys recoverable or openable.
4. Create new recovery roots/share sets protected under independent quorums.
5. Rotate/replace affected keys; rewrap/re-encrypt data per risk.
6. Inspect old backups, EDKs, logs, exports, and offline copies.
7. Never keep reusing old raw key material merely because it restores cleanly.

### 17.3. Custodian Collusion or Forged Approvals

- Suspend implicated custodian rights while preserving evidence.
- Inspect **approval signatures, MFA events, request IDs, policy revisions, source devices, and physical access logs**.
- Revoke issued temporary grants and sessions.
- Assess whether M genuine shares/approvals leaked or workflows were bypassed.
- Revise thresholds/rosters via independent change control.
- Heighten monitoring on recovery requests and key use post-suspicion.

### 17.4. Insufficient Quorum During DR

Never arbitrarily lower M or grab an absent colleague's share. Options:

- Engage pre-designated **alternate custodians/succession**.
- Use other tested backup sites/quorum paths.
- Run business continuity in **degraded mode** without locked keys if threat models allow.
- Escalate to governance/incident commander for controlled risk acceptance decisions.

If no valid recovery path remains, explicitly report **keys unrecoverable**; never carve secret bypasses and label them DR.

## 18. Governance, Auditing, and Recovery Inventories

### 18.1. What Must Be Audited

| Event | Metadata to Log | Never Log |
|---|---|---|
| **Create/rotate share set** | Set ID/version, M/N, target keyRef, algorithm/provider, approvers | Share bytes, secret coefficients |
| **Assign/transfer custodian** | Custodian ID, role, custody location, actor, timestamp, approval | PINs/activation secrets |
| **Open recovery request** | Incident ID, rationale, target keyRef, scope, RTO, requester | Raw keys or plaintext data |
| **Approval** | Approver identity, MFA outcome, action, policy revision, expiry, request ID | OTPs, recovery secret tokens |
| **Quorum reached/not reached** | Valid count, M/N, domain diversity, rejection reason | Share contents |
| **HSM/KMS restore** | Provider request ID, device/partition, key object ID/version, outcome | Exported private keys |
| **Key validation** | Fingerprint/identifier, algorithm, usage, state, exportability | Key material |
| **Temporary grant** | Principal, actions, scope, effective time, expiry, revocation | Access tokens |
| **Recovery test** | Test dataset ID, outcome, RTO/RPO, errors | Production plaintext |
| **Destroy/retire share** | Set ID, custody evidence, approvals, destruction confirmation | Share contents |

Auditing requires **integrity, access control, retention, and time synchronization**. Recovery coordinators/operators should not hold permissions to edit or delete evidence of their own ceremonies.

### 18.2. Metrics to Detect Recovery Drift

- Count of critical keys **lacking backups or recovery owners**.
- Count of share sets missing custodians, locations, or holding **offboarded custodians**.
- Rate of **successful recovery drills** and actual RTO/RPO.
- Count of requests **missing quorum**, custodian wait times.
- Frequency of **break-glass/alternate custodian** usage.
- Count of share/custody records mismatched against keyRefs or backup manifests.
- Count of recovery approvals **expired, replayed, duplicated, or wrong action scope**.
- Count of backup blobs failing restoration due to firmware/provider incompatibility.
- Count of restored key objects whose **IAM/usage/exportability** drifted from baseline.
- Count of recovery roots sharing failure domains with production backups.
- Count of unverified key dependencies in DR.
- Count of lingering temporary grants post-ceremony.

**Zero recovery requests in a year does not prove readiness.** You may simply have never tested it. Run periodic drills and retest whenever custodians, HSM firmware, providers, identity platforms, or key hierarchies change.

### 18.3. Change Control for Thresholds and Rosters

Changing **M, N, custodian rosters, custody locations, recovery algorithms, or providers** is security-sensitive:

1. Document rationale and threat model.
2. Analyze security/availability impacts and failure domains.
3. Determine whether **resharing/re-generation** is required per scheme.
4. Obtain approval independent of implementers.
5. Run ceremonies with the new set, verifying recovery on test secrets.
6. Revoke/destroy old shares per workflow and record audits.
7. Update inventories/runbooks/DR contacts.

**Never alter thresholds via a simple config edit** when recovery secrets/share sets were created under an older threshold. Specifically, lowering M may demand a **brand-new share set** rather than merely changing a policy number.

### 18.4. Integrity of Shamir Shares

Shamir Secret Sharing protects confidentiality up to thresholds, yet **secret sharing math alone does not authenticate every share**. Altered or mistyped shares can make recovery fail or reconstruct garbage.

Schemes/implementations may employ **authenticated storage, per-share MACs/signatures, verifiable secret sharing (VSS), commitments, or provider-specific integrity controls**. Choices must fit threat models without leaking secrets during verification.

Verify:

- Does the share carry matching **set ID, version, index, threshold, target key identity**?
- Is share integrity/authenticity checked prior to combining?
- Are duplicate indices and mixed share sets caught?
- Can reconstructed keys be verified against **known fingerprints/public keys/test vectors** without logging raw material?
- On bad shares, does the workflow fail closed and preserve custody evidence?

Never rely on **unauthenticated checksums** against attackers capable of altering both shares and checksums. Protect integrity metadata inside an independent trust boundary.

## 19. Quorum Implementation Checklist for Key Recovery

1. **Scope:** defined key family, purpose, key ID/version, provider, tenant, and dependent data?
2. **Recovery goal:** restoring key objects, reconstructing secrets, recovering data, or restoring full services?
3. **Mechanism:** distinguished approval quorum, split knowledge, Shamir SSS, HSM M-of-N, and threshold cryptography?
4. **Provider semantics:** verified which actions M/N governs and how HSM/KMS enforces it?
5. **Threshold:** M/N derived from threat models, availability, and collusion/share-loss risks?
6. **Independence:** custodians separated across people, orgs, sites, identities, devices, and admin domains?
7. **Roles:** key owners, custodians, coordinators, operators, security officers, and auditors clearly bounded?
8. **SoD:** requesters/operators blocked from self-meeting quorum or self-approving actions?
9. **Custody:** every share/token tracks holder, location, status, version, and transfer workflows?
10. **Share confidentiality:** shares absent from emails, chats, tickets, source control, CI logs, or shared drives?
11. **Share integrity:** set ID, index, version, target key, and authenticity/integrity checked?
12. **Storage:** shares/backup blobs protected at rest with access logs?
13. **Transport:** recovery material traverses only approved secure channels and boundaries?
14. **Recovery root:** backup wrapping keys/recovery roots independent of material they protect?
15. **No circular dependencies:** recovery roots recoverable without needing themselves?
16. **Key hierarchy:** dependency diagram spans ciphertext/EDKs to DEKs/KEKs/backup roots?
17. **Data metadata:** ciphertext, nonces, tags, AAD, algorithms, and key versions fully backed up?
18. **Key purpose:** restored keys retain exact purposes, usages, algorithms, and tenant scopes?
19. **Exportability:** restore never silently flips non-exportable keys to exportable?
20. **Policies:** post-restore IAM/grants and HSM attributes match approved baselines?
21. **RTO/RPO:** timed contacting M custodians, ceremonies, HSM restores, and data recovery?
22. **Succession:** transfer/alternate procedures for departing custodians/lost hardware?
23. **Lost shares:** procedures handle lost/corrupted/suspected-exposed shares without lowering thresholds?
24. **Resharing:** custodian/threshold edits create fresh share sets and retire old sets?
25. **Ceremony:** incident/ticket, target keyRef, participants, dual control, witnesses, and checklists enforced?
26. **One-time approvals:** approvals bind request ID/action/keyRef with expiry and replay defenses?
27. **Secure execution:** reconstruction/restoration occurs inside HSMs or approved boundaries, never arbitrary laptops?
28. **Validation:** verified key identities/fingerprints, algorithms, states, usages, and synthetic data?
29. **End-to-end restore:** tested restoring ciphertext + EDKs + AAD + schemas, not merely HSM objects?
30. **DR sites:** HSMs/providers/firmware/partitions and trust dependencies compatible?
31. **Temporary access:** grants/sessions limited to recovery windows and revoked afterward?
32. **Auditing:** immutable/tamper-evident evidence for requests, approvals, restores, tests, and cleanup?
33. **Incident response:** dedicated workflows for leaked shares, M-share exposure, or compromised operators?
34. **Compromise distinction:** never restore exposed raw keys back into trusted service?
35. **Backup copies:** scanned primary, archives, replicas, offline media, and escrow before destruction?
36. **Threshold changes:** independent approvals and re-generation/resharing applied as needed?
37. **Drills:** recovery rehearsed periodically and after significant changes?
38. **Metrics:** tracking quorum availability, failed drills, stale custody, lingering grants, and RTO/RPO?
39. **Audit privacy:** logs exclude share bytes, raw keys, PINs, OTPs, or plaintext?
40. **Final acceptance:** evidence proves both valid key/data restoration and rejection of sub-quorum/out-of-scope requests?

## 20. Self-Check Questions

**Q1.** What does a 3-of-5 quorum mean?

**Answer:** At least three valid, distinct components out of five designated members must participate per mechanism and policy. Two is insufficient; one person cannot count multiple times.

**Q2.** Is an approval quorum the same as Shamir Secret Sharing?

**Answer:** **No.** Approval quorum has multiple people consent to an action; Shamir splits secrets into shares for threshold secret reconstruction.

**Q3.** How does split knowledge differ from dual control?

**Answer:** Split knowledge partitions secret info so one person never knows the whole; dual control requires multiple people jointly controlling/executing actions. Systems can combine both, yet they are not synonymous.

**Q4.** In Shamir 3-of-5, are two shares enough to recover the secret?

**Answer:** **No**, under ideal schemes and proper implementations, at least three distinct shares are required.

**Q5.** What does compromising three shares in a 3-of-5 scheme mean?

**Answer:** Threshold is reached; the secret can be reconstructed. Treat recovery secrets/keys as compromised and replace material rather than merely renaming custodians.

**Q6.** How many lost shares and exposed shares can M-of-N tolerate simultaneously?

**Answer:** No single combined formula covers everything. Lost shares impact availability; exposed shares impact confidentiality. Evaluate remaining valid shares, shares attackers can gather, and failure domains.

**Q7.** If an HSM spec says "3-of-5", does it definitely use Shamir?

**Answer:** **No.** It may use security officer token authentication or vendor-specific mechanisms. Read the HSM's docs/semantics.

**Q8.** Do threshold signatures reconstruct three private-key shares into a full private key before signing?

**Answer:** **Not necessarily;** many threshold-signature schemes distribute math without ever assembling the complete private key in one place.

**Q9.** Does successful key backup prove data recovery succeeds?

**Answer:** **No.** Ciphertext, EDKs, nonces, AAD, schemas, key material, policies, and proper permissions are all required; test end-to-end restoration.

**Q10.** Should a KEK backup be encrypted with that KEK itself and treated as recoverable?

**Answer:** **No.** If the KEK is lost, backups cannot open either. Use independent backup wrapping/recovery roots and inspect dependency graphs.

**Q11.** Can a custodian holding a share without the Recovery Custodian role count toward quorum?

**Answer:** **No under policies requiring that role.** Verify identity, status, custody, and authorization.

**Q12.** If the requester is also one of M approvers, what is wrong?

**Answer:** May violate **separation of duties**. For sensitive recoveries, requesters/operators must stay distinct from approvers per policy.

**Q13.** Why bind approvals to keyRef and action?

**Answer:** So approvals to restore key A cannot be replayed against key B or escalated into export/destroy actions.

**Q14.** Can threshold drop from 3 to 2 when one custodian goes on vacation?

**Answer:** **Never arbitrarily.** That is a security policy change potentially requiring regenerating the share set and independent approvals.

**Q15.** If a custodian resigns, is editing their name in inventory enough?

**Answer:** **No.** Revoke identity/vault access, assess old shares, reshare/regenerate if needed, and test the new share set.

**Q16.** Do HSM backup blobs always expose raw private keys for operators to read?

**Answer:** **No.** Providers can use protected backup formats restoring inside HSMs while keeping material non-exportable.

**Q17.** Does a non-exportable key mean it cannot be abused?

**Answer:** **No.** Principals holding Sign/Decrypt permissions can abuse keys as an oracle without exporting raw bytes.

**Q18.** Is a UI approval quorum sufficient if operators can still invoke restore APIs directly?

**Answer:** **No.** Quorum must enforce at control-plane/provider layers or via identities/permissions blocking direct API bypasses.

**Q19.** Are three shares sitting inside one vault controlled by one admin truly independent?

**Answer:** **No.** Effective control and common-mode failure matter more than paper headcount or envelope count.

**Q20.** Does Shamir Secret Sharing automatically authenticate whether shares were tampered with?

**Answer:** **Not automatically.** Require integrity/authenticity controls, share set/index checks, or appropriate verifiable sharing schemes.

**Q21.** When one share is lost while M safe shares remain, must anything be done?

**Answer:** Yes. Investigate custody/exposure, retire or reshare the old set per policy, revoke access, and update inventories.

**Q22.** Once M shares are exposed, can you simply mint one extra share?

**Answer:** **Insufficient.** The old secret could already be reconstructed; rotate/regenerate recovery secrets or related key material and assess dependent data.

**Q23.** Does recovering a compromised private signing key resolve the incident?

**Answer:** **No.** Restoring identical raw material leaves compromise intact. Issue fresh key pairs/certs, revoke old trust, and handle affected signatures/artifacts.

**Q24.** Does quorum recovery of a KEK grant custodians rights to view tenant plaintext?

**Answer:** **Not automatically.** Key restore rights, Unwrap rights, and record read rights are distinct layers.

**Q25.** Does RTO include finding enough custodians?

**Answer:** **Yes.** Contacting, authenticating, ceremonies, restoring, verifying, and reconnecting services all contribute to RTO.

**Q26.** Once HSM restore returns success, can the DR incident close immediately?

**Answer:** **Not yet.** Verify key identities/attributes, restore sample data, IAM, audits, RTO/RPO, and cleanup.

**Q27.** Should production plaintext be used to test recovery?

**Answer:** Avoid whenever representative test vectors/synthetic data exist. Recovery validation must obey approved scope and data rules.

**Q28.** What risk arises if both backup wrapping key and backup blob are stolen together?

**Answer:** Attackers can unwrap backup material depending on scheme; require independent custody/quorum and failure domains.

**Q29.** Why separate key recovery from incident response?

**Answer:** Recovery restores key usability; incident response decides whether keys/material remain trustworthy. Restoring exposed keys restores availability without restoring security.

**Q30.** When can old share sets be destroyed?

**Answer:** After new sets are generated/tested, custody and new recovery paths verified, old access revoked, dependencies/backups reviewed, and approvals/audits completed.

## 21. Summary

**Quorum for key recovery** controls sensitive key restoration by demanding sufficient independent people or components. M-of-N balances **recoverability** against **single-person or small-group takeover risks**, yet threshold numbers alone cannot secure weak custody, identity, provider policies, or auditing.

Core principles to uphold:

- **Name the quorum type:** approval, split knowledge, Shamir shares, HSM M-of-N, and threshold cryptography carry distinct semantics.
- **Size M/N to the threat model:** weigh lost/exposed shares, custodian availability, site/IdP common-mode failures, and RTO.
- **Independent custody:** every share/token tracks owner, location, integrity, lifecycle, and succession; never let one admin control all.
- **Controlled recovery ceremonies:** exact incidents, keyRefs/versions, actions, M approvals, separation of duties, secure HSM boundaries, and auditing.
- **Acyclic backup hierarchies:** recovery roots protected independently of keys/backups they unlock.
- **Verify end-to-end:** restore exact key attributes, EDKs/ciphertext/AAD, IAM, and data; backup success does not equal data recovery success.
- **Separate recovery from trust decisions:** compromised keys never turn safe merely because quorum can restore them.
- **Rehearse and inventory:** test RTO/RPO, alternate custodians, DR sites, share rotations, backup restores, and failure modes.

**Bottom line:** Quorum is valuable only when **sufficient authorized people, exact shares, exact keys/versions, exact actions, and exact boundaries** align. Combining **M-of-N, independent custody, HSM/KMS enforcement, separation of duties, recovery drills, and auditing** lets organizations recover keys without turning the recovery path into their weakest link.
