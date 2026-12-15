# Do Not Escrow Signing Keys Arbitrarily — Protecting Signing Authority and Recoverability

## 1. What Is Escrowing a Signing Key?

**Key escrow** is a mechanism where a third party, administrative group, or recovery system holds a **key copy**, **material enabling key reconstruction**, or **ability to restore/use a key** under predefined conditions. For a private signing key, escrow means that beyond the authorized signing principal or service, another party can retrieve or activate signing capability using the same key material.

For example, a business uses an **Ed25519 private key** to sign payment receipts. "Just in case the key is lost," operations exports the private key to a file, encrypts it with a password, and hands it to an admin group. When needed, that group can restore the private key and sign receipts under the exact same identity/key ID. This is a form of escrow, even though the file is encrypted and kept outside the primary application.

The issue is that **a signing key represents authority to create signatures**, not merely a secret retained to read legacy data. Anyone holding the private key or Sign API privileges can create messages accepted by relying parties as originating from that signer, as long as relying parties still trust the corresponding public key. Consequently, arbitrary escrow creates additional principals capable of **impersonating the signer, signing service, or issuing organization**.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Backup and recovery** chapter, linking key management with KMS/HSM, digital signatures, key lifecycle, access control, auditing, disaster recovery, and compromise handling.

> **Principle:** Never escrow a private signing key merely because encryption keys have escrow workflows. First prove recoverability requirements for that specific key type, assess impersonation risks, and pick the narrowest viable recovery mechanism.

### 1.1. Escrow Is More Than a File Holding a Private Key

In practice, "escrow" takes many forms:

- **Raw-key escrow:** Exporting a private key in plaintext or a restorable serialized format.
- **Encrypted private-key escrow:** Private key encrypted with a password or wrapping key; escrow holders can restore it given sufficient rights/material.
- **HSM secure backup:** HSM produces a backup blob protected inside the manufacturer's or HSM system's backup domain; does not necessarily expose raw private keys to applications.
- **HSM replication/cluster:** Keys provisioned/replicated across HSMs to maintain signing availability if one device or region fails.
- **Threshold/quorum recovery:** Multiple people or devices jointly approve restoration, activation, or usage of a key.
- **Threshold/MPC signing:** Multiple parties collaborate in a signing protocol without any single party reconstructing the full raw private key.

These forms are **not security-equivalent**. HSM-native backups, replication, and threshold signing can keep keys inside hardware boundaries or distribute trust; raw-key escrow creates extra secret copies vulnerable to theft.

### 1.2. Backup, Replication, Escrow, and Recovery Differ

| Concept | Objective | Risks to Evaluate |
| --- | --- | --- |
| **Backup** | Preserve recoverability of assets after failure or loss | Copies, read rights, retention, and storage locations |
| **Replication** | Sustain service across devices/regions | Multiple execution points holding signing authority, state sync |
| **Escrow** | Another party/group can recover or access keys conditionally | Adds principals capable of signing or impersonating |
| **Recovery** | Process returning services/assets to operational state | Request authentication, approvals, integrity, auditing |
| **Key rotation** | Transition new operations to fresh key material | Consumer rollout, key versions, signature history |
| **Key destruction** | Destroy material per policy | Avoid losing needed data/evidence; verify all copies |

A backup is not necessarily escrow: e.g., an HSM backup blob restorable only into HSMs within the same security domain using controlled quorum and key-encryption keys. However, if backup holders can unilaterally restore the private key and sign, **in effective power they hold an escrow mechanism** and must be threat-modeled accordingly.

## 2. Why Do Signing Keys Differ from Decryption Keys?

A **decryption key** is typically retained to decrypt previously created ciphertext. Losing the sole key can permanently block reading valid data. Thus some systems have clear backup/recovery or escrow requirements for **decryption keys**.

A **signing key**, by contrast, grants authority to issue new signatures under the identity bound to its public key. If a private signing key is lost while its public key, certificate, and old signature evidence remain preserved, organizations can generally still **verify historical signatures**. The organization can generate a new key pair and publish/register the new public key for future signing.

| Question | Decryption Key | Signing Key |
| --- | --- | --- |
| Primary consequence of losing private/secret key? | May lose ability to open encrypted data | Lose ability to create new signatures under old key/identity |
| Does the public key solve recovery? | No for ciphertext encrypted to a private recipient key | Public verification keys can still Verify old signatures |
| What does a backup enable? | Restores ability to read legacy data | Restores authority to create new signatures under the same identity/key |
| What can someone holding the backup do? | Decrypt data if holding ciphertext and matching rights | Forge signatures under that key identity if restored/allowed to Sign |
| When a key is lost, can a new key replace it? | Yes, though old data needs re-encryption while still readable | Yes, generate a new key pair; update trust/consumers |
| What must be kept to Verify history? | Not applicable in the same way | Public key, certificate/trust chain, signed bytes, and related evidence |

**Never mechanically apply encryption-key escrow policies to signing keys.** Data recoverability and signer impersonation are fundamentally different goals.

### 2.1. Losing a Signing Key Does Not Lose Past Signatures

Suppose a service signed 10 million receipts with **signer-v1**. Private key-v1 is later destroyed under controls. If the organization retains:

- Public verification key-v1 or corresponding certificate.
- Signatures and exact signed bytes.
- Issuer details, algorithm, key ID/version, and policy.
- Timestamp/revocation evidence where required.

verifiers can still mathematically validate those signatures. Evaluating whether a signature was trustworthy at issuance also depends on **key compromise, trust policies, and time evidence**, yet never requires private key-v1 solely to Verify.

To sign new receipts, the organization generates **signer-v2**, registers public-v2, and cuts over the service. Therefore, claiming "we must escrow private signers so we don't lose historical verification" is false.

### 2.2. Escrow Can Undermine Attribution

In digital signatures, private keys bind to an **accountable subject**: an individual, organization, CA, release pipeline, or service. If another party can recover and use the exact same key:

- New signatures can be produced without the original subject's involvement.
- Distinguishing who truly requested or executed signing becomes hard without strong auditing.
- Subjects can repudiate signatures when escrow holders share capability to generate them.
- Legal/compliance frameworks may disallow that custody model for the signature type involved.

Escrow does not mathematically invalidate signatures, yet weakens **proof of exclusive control, attribution, and non-repudiation**. Legal conclusions depend on applicable regulations and specific trust frameworks.

## 3. Risks of Arbitrary Signing Key Escrow

### 3.1. Expanding Who Can Impersonate

Every private key copy or recovery path adds potential actors:

- People able to extract key material.
- People able to approve restores.
- Backup/HSM admins able to activate keys.
- Backup storage systems susceptible to breach.
- Emergency procedures vulnerable to abuse or forgery.

If a signing key was originally usable solely by the **Payments Signing Service**, placing raw keys into a shared escrow vault expands the trust boundary to other accounts and operations teams.

### 3.2. Escrow Becomes a High-Value Target

Attackers need not breach the primary signing app. They can target:

- Backup repositories or object stores holding encrypted key blobs.
- Passwords/wrapping keys protecting escrow files.
- Quorum members or hardware holding recovery shares.
- HSM backup domains and admin credentials.
- Ticket/change-management workflows for restore requests.
- Admin workstations authorized to download or trigger backups.

An escrow vault holding many private signing keys becomes a **concentration of risk**, letting one breach compromise multiple issuers, tenants, or systems.

### 3.3. Forged Signatures Outside Control Planes

If attackers obtain a raw private key, they can sign with their own cryptographic libraries without calling KMS/HSM. Then:

- KMS audits miss signatures produced outside the HSM.
- Rate limits and business authorization in the signing service no longer protect those signatures.
- Key IDs/public keys still Verify forged signatures mathematically.
- Rotating keys in the primary system does not erase raw keys attackers already copied.

This is a major difference between **HSM Sign API abuse** and **raw private-key compromise**.

### 3.4. Heightened Insider Risk and Privilege Conflicts

Personnel authorized to restore escrow may gain power to sign on behalf of services or individuals. If that person also holds permissions to:

- Approve transactions.
- Access payloads to be signed.
- Restore private keys.
- Delete or edit audit logs.

separation of duties collapses. Never merge these permissions into one role merely for operational convenience.

### 3.5. Old Backups Outliving Key Policies

Private signing keys can get backed up into:

- Scheduled snapshots.
- Archives/object versions.
- Offsite copies.
- Backup catalogs or replication targets.
- Employee laptops or removable media.

Without inventories and retention, organizations may believe a key was destroyed while **an old escrow copy remains restorable**. Conversely, improper backup deletion can wipe recoverability for keys genuinely needing it.

### 3.6. Hard to Prove Who Signed

HSM audits can prove a Sign operation was invoked by a specific principal. However, once a private key is exported and used externally:

- HSM operation logs miss external signatures.
- Unknown who held the key copy or generated the signature.
- Self-reported payload timestamps can be spoofed.
- Historical signature investigations struggle to separate legitimate signers from escrow holders.

### 3.7. Escrow and Compromise Can Create Dangerous Loops

When a private signer is suspected exposed, the organization needs containment and likely key revocation. If backup escrow lacks controls, a team might **restore the very key that was revoked** to keep services running—resurrecting forged-signing paths and defeating containment.

All backup/recovery mechanisms must respect **current revocation state, incident tombstones, and active key lifecycle policies** rather than blindly restoring bytes.

## 4. Signing Key Types Require Distinct Policies

Not every private signing key carries identical value, usage patterns, or continuity needs.

| Signing Key Type | Typical Need | Backup/Escrow Direction |
| --- | --- | --- |
| **Personal document signing key** | Bound to an individual; carries attribution meaning | Usually never escrow raw private keys; subjects manage devices/credentials per rules |
| **Qualified/electronic signature key** | Subject to legal mandates and specialized issuance | Follow trust service/provider and applicable law; never build unauthorized escrow |
| **Enterprise service signing key** | Signs JWTs, receipts, webhook manifests, or automated messages | Prefer HSM/KMS, HA/replication, and controlled backups inside security domains |
| **Code/release signing key** | Signs artifacts/software trusted downstream | HSM or signing service with approvals; protect pipeline, provenance, release auth |
| **TLS server authentication key** | Authenticates server/mTLS endpoints | Rekey/reissue certificates on loss; HA per HSM/secret management architecture |
| **Intermediate CA signing key** | Signs certificates for a PKI domain | Very strict backup/recovery, HSM domains, and quorum per CPS/policy |
| **Root CA signing key** | Trust anchor with vast blast radius | Offline HSM, key ceremonies, quorum, dedicated secure backup/recovery and audits |
| **Ephemeral signing/session-related key** | Short-lived within protocols | Never apply arbitrary long-term escrow; lifecycle matches protocol |

### 4.1. Personal Signing Keys

When a private key represents an **individual's signature**, corporate escrow allows the organization to sign on that person's behalf. For signatures demonstrating **sole signer control**, escrowing raw private keys conflicts with trust framework objectives.

Distinguish:

- **Account/credential recovery:** restoring access to services or devices per procedure.
- **Signing private key recovery:** restoring exact key material to continue signing under the same public key.
- **Re-enrollment/re-key:** generating a new key pair and binding the new public key to the identity after verification.

Never turn account recovery workflows into hidden private signing key recovery paths.

### 4.2. Enterprise Service Signing Keys

A service signer may require **high availability**: if one HSM module fails, the system must keep signing valid messages. That does not automatically necessitate exporting raw private keys into escrow files. Options include:

- Controlled HSM clustering/replication.
- HSM-native backup/restore within the same security domain.
- Multiple signer instances accessing a key handle under policy.
- Threshold/MPC signing if architecture warrants.
- New key pairs and trust rollouts if unrecoverable key loss occurs.

Choose based on **RTO/RPO, threat model, provider capabilities, and legal mandates**, not backup-file habits.

### 4.3. CA Root/Intermediate Keys

CA keys may demand strict backup/recovery plans because key loss impairs issuing/propagating trust. Precisely because of **extreme blast radius**, escrow must run as a formal key ceremony: offline storage, quorum, dual control, secure HSM backups, periodic verification, and comprehensive records.

Do not adopt a blanket rule "never back up any signing key". The lesson is **do not escrow arbitrarily**; high-continuity trust keys require tailored, explicitly approved recovery models.

## 5. Deciding Whether a Signing Key Needs Backup or Escrow

Before duplicating any private signing key, prove **what losing the key breaks**, **which lower-risk recovery options exist**, and **who can use the key post-recovery**.

### 5.1. Decision Tree

~~~mermaid
flowchart TD
    A["Signing key needs continuity/DR?"] --> B{"Does losing the key lose<br/>historical data?"}
    B -->|"No; loses only new signing"| C["Can we re-key and update<br/>public trust/consumers?"]
    C -->|"Yes"| D["Prefer new key pair,<br/>retain public verification evidence"]
    C -->|"No"| E["Identify dependencies and<br/>real RTO/RPO"]
    B -->|"Special requirement exists"| E
    E --> F{"Can HSM HA,<br/>replication, or threshold signing work?"}
    F -->|"Yes"| G["Design HA/backup inside<br/>security boundary"]
    F -->|"No"| H["Evaluate escrow exception<br/>with threat model and approvals"]
    G --> I["Key ceremony, quorum,<br/>audits, restore tests"]
    H --> I
    D --> J["Approve policy and test"]
    I --> J
~~~

### 5.2. Mandatory Questions

1. **Business requirement:** Must we continue signing under the exact same key identity or merely keep providing the signing service?
2. **Historical need:** Is the old private key truly needed to Verify signatures? If not, keeping public keys/evidence suffices.
3. **Recovery objective:** What RTO/RPO applies? Can consumers accept generating a new key pair and updating trust?
4. **Threat model:** Who could grab backups, recovery shares, wrapping keys, or trigger restores?
5. **Custody:** Who owns, holds, approves, and executes restores? Is separation of duties enforced?
6. **HSM semantics:** Where, by whom, and onto which devices can backups restore? Can raw keys ever be exported?
7. **Revocation:** How do we ensure revoked/compromised keys cannot be restored and used to Sign again?
8. **Evidence:** Are all backups, restores, activations, Sign calls, and policy changes logged?
9. **Retention:** How long do backups live, when are they destroyed, and how are all copies verified?
10. **Compliance:** Do personal signature laws, CA rules, code-signing rules, or trust frameworks govern?

### 5.3. Never Confuse Service Continuity with Key Continuity

A service may demand 99.99% availability, which does not automatically mean **restoring the exact old private key**. If downstream verifiers accept public key v2 after a rollout, the service creates signer-v2 and continues signing. That is **service continuity via re-key**.

Conversely, a CA root key or a signing identity hardcoded into contracts/legacy devices may mandate retaining the same public identity long-term. Evaluate secure recovery carefully without collapsing it into a shared private-key file.

## 6. Alternatives to Raw Private Key Escrow

### 6.1. HSM High Availability and Replication

An HSM cluster lets multiple modules Sign using the same logical key or keys replicated via vendor protection mechanisms. The objective is **availability**, not creating a raw private key file for applications.

Verify:

- Replication domains and key attributes stay intact.
- Only approved HSMs receive keys.
- Each module enforces appropriate physical/security controls and admin roles.
- Compromising one node does not grant access to all nodes.
- Revocation/disable states and policy updates propagate.
- Audits distinguish modules, principals, operations, and key versions.

**Replication still multiplies places holding signing authority.** Threat-model HSM replica counts and admin permissions rather than assuming HA is security-free.

### 6.2. HSM-Native Secure Backup

Some HSMs export **backup objects wrapped/packaged inside a backup domain**, restorable solely by HSMs sharing that domain under quorum workflows. This differs from exporting PKCS#8/PEM private keys that applications can open.

Verify:

1. Is the backup blob encrypted under a protected **backup key/domain key**?
2. Who can create backups, restore them, and edit policies?
3. Is quorum/dual control required?
4. Is restoration restricted to registered, authenticated HSMs?
5. Are key attributes like **non-extractable, sign-only, sensitive** preserved post-restore?
6. Can backups restore into staging/test environments or other accounts?
7. Can backups be replayed to resurrect a revoked key?
8. Are logs and evidence emitted per backup/restore?

Never assume from the label "HSM backup" that **raw private keys are impossible to extract in every situation**. Read semantics, configurations, and threat models of your exact provider.

### 6.3. Threshold/Quorum Controls

**Quorum** requires multiple people/devices to approve sensitive actions such as backup, restore, activation, or deletion—e.g., **2-of-3 custodians** participating per policy.

Quorum reduces single-person key recovery risks, yet demands:

- Independent custodian identities and strong authentication.
- Distribution across separate locations/teams.
- Procedures for departing staff/lost devices.
- Resistance to collusion, phishing, and coercion.
- Auditing who participated and what was approved.
- Rehearsing scenarios where one or more custodians are unavailable.

**M-of-N does not guarantee security** if shares sit inside the same password manager, same admin account, or same laptop.

### 6.4. Threshold/MPC Signing

In some architectures, **threshold signatures or multi-party computation (MPC)** let multiple parties jointly compute signatures without reconstructing the full private key in one single location.

Potential benefits:

- No complete raw private key exists for traditional escrow.
- Requires multiple parties/devices to participate in signing.
- Distributes trust and lowers dependence on one HSM/host.

However, threshold signing carries distinct **protocols, setup, share refresh, recovery, and operational complexity**. Compromising enough shares or abusing coordinators still breaks security. Never invent threshold/MPC protocols or split private keys by slicing byte strings.

### 6.5. Re-Key Instead of Restoring the Same Key

If the old key is lost while public verification material survives, a simpler strategy is often:

1. Generate a new key pair inside HSM/KMS.
2. Verify owner/issuer and register the new public key.
3. Roll out trust/certificates/JWKS to consumers.
4. Shift new Sign operations to key-v2.
5. Retain public-v1 and historical evidence per retention.
6. Record key-v1 as permanently incapable of new signing.

This fits whenever **continuing to sign under the exact same private key is unnecessary**. It may not fit certain CA/root trusts, offline devices, or legacy protocols, which require dedicated migration plans.

## 7. Key Ceremonies and Dual Control During Recovery

If a signing key genuinely requires secure backup/recovery, treat operations as an **authorized key ceremony**, not a routine admin file copy.

### 7.1. Roles to Separate

| Role | Responsibility | Should Not Have by Default |
| --- | --- | --- |
| **Key owner** | Defines purpose, risk, and business need | Authority to unilaterally export/restore all keys |
| **Security/PKI authority** | Approves key profile, ceremony, and trust impacts | Authority to sign business payloads |
| **HSM operator** | Runs backup/restore commands per runbook | Authority to unilaterally meet quorum |
| **Custodians** | Hold recovery components/approval factors | All components stored in one place |
| **Auditor/witness** | Verifies process and records | Unnecessary raw key access |
| **Application signer** | Invokes Sign per IAM/business policy | Backup, export, or key policy modification |
| **Incident commander** | Decides containment/revocation in incidents | Bypassing dual control without evidence |

### 7.2. Illustrative Ceremony Workflow

~~~mermaid
sequenceDiagram
    participant O as Key owner
    participant S as Security/PKI approver
    participant C1 as Custodian A
    participant C2 as Custodian B
    participant H as HSM backup domain
    participant A as Auditor
    O->>S: Request backup/recovery + business rationale
    S->>S: Review risk, purpose, retention, quorum
    S-->>O: Scoped and expiring approval
    C1->>H: Authenticate first share/authority
    C2->>H: Authenticate second share/authority
    H->>H: Create secure backup object inside domain
    H-->>A: Audit reference, key ID/version, result
    A->>A: Reconcile custody, policy, and evidence
    Note over O,H: Never export raw private key to applications
~~~

### 7.3. Ceremony Record Contents

Records should capture:

- **Purpose and business justification** for backup/restore.
- Key ID/version, algorithm, key usage, and HSM security domain.
- Approvers, custodians, operators, and witnesses.
- Backup device/region, UTC timestamp, procedure version.
- Backup object reference and integrity metadata.
- Quorum policy, expiration/retention, and access restrictions.
- Restore test results and post-restore key attributes.
- Handling of revocations/tombstones and destruction.

Never write raw private keys, HSM PINs, recovery secrets, or shares into minutes. Sensitive parts belong solely inside secure custody mechanisms—do not turn ceremony documentation into a second escrow copy.

## 8. When Can Escrow Exceptions Be Considered?

Certain systems suffer severe impact from **losing an old private signing key**: root/intermediate CAs, offline device signers, certain industrial/telecom systems, or legacy platforms unable to refresh public trust quickly. There, secure backup/recovery can be legitimate.

Nevertheless, **"needing DR" never automatically justifies raw private-key escrow**. Require business justification, threat modeling, approvals, and post-recovery key usage constraints.

### 8.1. Minimum Criteria for Exceptions

An exception proposal should demonstrate:

1. **Business necessity:** Why do re-keying and updating public trust fail RTO/RPO or legal/protocol mandates?
2. **Key classification:** Personal signer, service signer, code-signing key, or CA key? Who owns the identity?
3. **Least dangerous mechanism:** Why are HSM replication, HSM-native backups, or threshold signing insufficient?
4. **Custody and quorum:** Who holds backup/recovery factors? Are multiple independent approvers required?
5. **Use restriction:** Post-restore, which exact purposes/algorithms/operations are permitted?
6. **Revocation awareness:** How are compromised/revoked keys blocked from restoration and signing?
7. **Auditing and evidence:** Can we prove who created, held, accessed, restored, and used the key?
8. **Retention/destruction:** When do backups expire, who approves destruction, and how are all replicas inventoried?
9. **Recovery testing:** Can restoration be tested inside isolated environments without emitting unintended production signatures?
10. **Residual risk acceptance:** Do authorities understand adding a recovery path expands the trust boundary?

### 8.2. Never Grant One Blanket Exception Across the Entire Key Inventory

Avoid policies like:

~~~yaml
allPrivateKeys:
  backup: true
  escrow: shared-admin-vault
~~~

Such policies ignore **key purpose, owner, tenant, environment, and impersonation impact**. Scope exceptions per key class or key resource with expiration and review dates.

### 8.3. Exceptions Must Carry Expiration and Termination Conditions

Example:

~~~yaml
# Conceptual sample, not a specific KMS configuration.
exceptionId: EXC-CA-ROOT-004
keyRef: offline-root-ca-v2
purpose: certificate-authority-signing
mechanism: hsm-native-secure-backup
rawPrivateKeyExport: false
securityDomain: root-ca-backup-domain
approval:
  owner: pki-governance
  requiredCustodians: 3
  minimumApprovals: 2
  dualControl: true
restore:
  requireIncidentOrApprovedCeremony: true
  requireCurrentRevocationCheck: true
  destinationHsmAllowlist: root-ca-hsm-cluster
  signDisabledUntilApproval: true
retention:
  reviewDate: "2027-11-28"
  destroyAfter: "2030-11-28"
  legalHoldOverridesDestruction: true
audit:
  recordBackupRestoreAndSign: true
  alertOnRestore: true
~~~

**This is a governance policy example**, not a claim every HSM implements these fields. Attributes must map onto real enforcement controls, runbooks, and auditing. Notably, `signDisabledUntilApproval` must be enforced inside the HSM/authorization gateway, not solely inside a YAML file.

## 9. Backing Up Signing Keys Inside HSMs

Once backups are approved, the goal is **recovering inside the right security boundary** without creating an arbitrarily usable external private key copy.

### 9.1. Pre-Backup

- Confirm **key owner, purpose, algorithm, key ID/version, HSM attributes, and state**.
- Verify whether the private key genuinely needs recovery under the same identity or can re-key.
- Identify HSM backup domain, destination allowlist, quorum, and custodian roles.
- Check **Sign-only**, non-extractable/sensitive key policies, and IAM grants.
- Secure change/ceremony approvals, retention, restore test plans, and incident contacts.
- Confirm the key is not **revoked/compromised**; never back up an untrusted key just to maintain usability.

### 9.2. Executing Backup

1. Operators and custodians authenticate via independent workflows.
2. HSM executes the **backup object operation** within the approved security domain.
3. Log backup reference, HSM/module identity, key ID/version, UTC timestamp, and outcome.
4. Store the backup object inside an appropriately protected repository with privileges separated from signing apps.
5. Protect metadata and inventories; never log raw keys or recovery secrets.
6. Reconcile attributes post-backup per provider capabilities.

### 9.3. Storage

- Store backups in a **physically/logically isolated area** separate from production HSMs when DR requires.
- Apply encryption/integrity and access controls per backup domain.
- Separate custodians, storage administrators, and application signers.
- Alert on access, copying, export, restoration, or ACL changes.
- Track all copies and retention periods.
- Never place backups in accounts/roles where Sign workloads can read/restore them unilaterally.

### 9.4. Restore Testing

Restore tests should run inside an **approved test HSM/partition** isolated from production issuers and relying parties. Verify:

1. Backup blobs authenticate and belong to the right domain.
2. Restoration enforces proper quorum/dual control.
3. Key attributes/purpose and non-extractability persist.
4. Private keys do not export into application files.
5. Keys do not automatically become **ACTIVE/Sign-enabled** merely upon restore success.
6. Only a test signer creates test signatures, and test public keys cannot be confused with production trust.
7. Audits capture custodian, operator, destination HSM, key version, and outcome.
8. Test keys are retired/destroyed per test plan upon completion.

**Successful restore testing is not approval for production use.** Require a separate activation step checking revocation and current policy.

## 10. Disaster Recovery Workflows

### 10.1. Scenario Classification

| Scenario | Objective | Response Direction |
| --- | --- | --- |
| **One HSM node fails, key replica remains** | Maintain Sign service | Fail over to approved HSM replica; inspect state/audits |
| **One region disconnects, other HSMs operate** | Restore service in DR region | Route traffic and key access per regional policy |
| **HSM cluster lost yet secure backup survives** | Recover same key identity if allowed | Quorum restore onto new HSM; verify attributes/revocation |
| **Private signing key totally lost, no backup** | Resume new signing | Re-key, distribute new public trust, keep old public evidence |
| **Private signing key compromised** | Stop forged signing | Revoke/disable key and trust; never restore old key for continuity |
| **Escrow custodians unavailable** | Controlled recovery | Use pre-designed quorum/contingency; never break dual control ad-hoc |
| **Backup blob corrupted** | Assess recoverability | Use other verified replica/backup; otherwise re-key |
| **Certificate expired yet private key safe** | Maintain endpoint auth | Reissue/rekey per PKI policy; cert renewal rarely needs escrow |

### 10.2. Distinguishing Key Loss from Key Compromise

This is the single most important decision:

- **Lost/unavailable, no signs of exposure:** backup recovery may fit if owner, custody, and key state remain trusted.
- **Compromised:** never restore to resume signing under that key; focus on containment/revocation and key replacement.
- **Unknown:** suspend per risk, preserve evidence, and investigate. Never assume a key is safe merely because its backup works.

A backup can **restore operational capability**, yet can also **restore attacker access** if the key was revoked or compromised prior to the snapshot.

### 10.3. DR Activation Workflow

~~~mermaid
flowchart TD
    A["DR declared / HSM unavailable"] --> B["Determine lost vs unavailable vs compromised"]
    B --> C{"Is key still trusted?"}
    C -->|"No / compromised"| D["Do not restore old signer<br/>revoke + create new key"]
    C -->|"Yes"| E{"Replica operational?"}
    E -->|"Yes"| F["Fail over HSM per policy"]
    E -->|"No"| G["Secure backup restore<br/>with quorum/dual control"]
    F --> H["Verify key state, attributes,<br/>IAM and audit"]
    G --> H
    D --> I["Register new public key<br/>roll out trust/consumers"]
    H --> J{"Activation approved?"}
    J -->|"Yes"| K["Enable Sign within scope"]
    J -->|"No"| L["Keep Sign disabled,<br/>investigate/remediate"]
    I --> M["Verify new signer and service recovery"]
    K --> M
~~~

### 10.4. RTO/RPO Must Align with Trust Models

**RTO** is target recovery time for services; **RPO** is acceptable data/state loss. For signing services, additionally define:

- How long can **signing pause**?
- Can a **new key pair** roll out to consumers within RTO?
- How many relying parties are offline or use certificate pinning?
- How consistent are key versions and audit states?
- Is a **degraded mode** allowing only reads/Verification without new signing acceptable?

Never achieve RTO by dumping raw private keys into a less-controlled vault. If availability truly demands replication, build a commensurate security boundary.

## 11. When Escrow Is Unavoidable: Treat Risk as an Ultra-Sensitive Privilege

Under approved exceptions, treat escrow as **authority to mint signatures under a trusted identity**, not a routine backup job.

### 11.1. Protection Principles

- **Purpose-bound:** escrow applies only to approved key IDs/versions and purposes; no wildcards.
- **No raw export by default:** prefer backup blobs inside HSM security domains or vetted threshold schemes.
- **Quorum:** no single custodian or administrator can restore/activate/sign.
- **Separation of duties:** requesters, approvers, operators, and auditors are distinct roles.
- **Offline/isolated custody:** isolate backups and recovery factors from production accounts/roles.
- **Short-lived activation:** post-restore, Sign enables only for needed scope/duration.
- **Revocation-aware:** backups cannot resurrect revoked/compromised keys.
- **Complete auditing:** all backups, copies, accesses, restores, activations, Sign calls, policy edits, and destructions emit evidence.
- **Periodic reviews:** audit custodians, rights, retention, provider semantics, and restore tests.

### 11.2. Never Let Escrow Custodians Sign Business Payloads Directly

Custodians participate in **quorum restoration**, yet do not automatically receive permissions to sign messages. Post-restore, keys should:

1. Load into allowlisted HSMs.
2. Retain original key purpose/algorithm and Sign-only attributes.
3. Start **disabled or unactivated**.
4. Activate strictly upon owner/security authority approval.
5. Allow Sign calls solely from approved signer workloads.
6. Alert on the first Sign operation and each invocation during the DR window.

If the HSM/provider cannot separate restore and Sign rights as desired, document the gap and choose another architecture or compensating control; never assume YAML policies create nonexistent features.

### 11.3. Custodian Lifecycle

Escrow degrades when share holders leave or lose hardware. Workflows require:

- Periodic custodian identity verification and permission audits.
- Immediate revocation upon role change/departure/device loss.
- Replacing shares/factors via HSM/provider workflows without re-splitting raw private keys manually.
- Ensuring quorum remains valid after replacing a custodian.
- Evaluating collusion risks and preventing one admin from controlling the custodian roster.
- Rehearsing **one or more custodians unavailable**.

### 11.4. Backups Must Never Override Revocation

Once key-v1 is compromised and revoked, mark backup-v1 **quarantined/invalid for recovery** in the authoritative control plane. Restore workflows must check:

- Key ID/version and revocation status.
- Incident/tombstone records.
- HSM security domain, destination, and current policy.
- Approval scope/expiry.
- Old grants/aliases are not automatically restored.

Never let an old backup snapshot unilaterally dictate that a key is still active. **Current trust state must override historical backup state.**

## 12. Without Escrow: Recovery Plan When a Private Signing Key Is Lost

For most signing keys, the simpler and safer choice is **not recovering the old private key**, instead generating a new key pair and updating trust.

### 12.1. Re-Key Workflow

1. Confirm the old key is **lost/unavailable** rather than compromised.
2. Log the key-loss incident and block unverified backups/replicas from auto-activating.
3. Generate a **new private/public pair** inside an approved HSM/KMS or signing device.
4. Set key purpose, algorithm, IAM grants, and owner.
5. Publish certificates/JWKS/trusted registry entries for the new public key.
6. Roll out to verifiers/partners/clients per plan and test prior to cutover.
7. Shift new Sign calls to key-v2; stamp key ID/version on artifacts.
8. Retain **public key-v1, certificate chain, and historical evidence** per retention.
9. Revoke trust in v1 if compromise risk exists; if strictly lost private key, handle per policy and signature lifetimes.
10. Close key-v1 in an appropriate state, inventory and destroy unneeded artifacts.

### 12.2. Historical Signatures Need No Private Key for Verification

Once key-v1 stops signing, public-v1 still **Verifies previously generated signatures**. Assessing historical trust may require:

- Public keys/certificates matching exact issuer and purpose.
- Certificate chains and trust policies effective at the relevant time.
- CRL/OCSP or revocation evidence where applicable.
- Timestamp tokens/long-term validation evidence if profiles require.
- Original signed bytes, signatures, and algorithm parameters.

**Never retain private signers solely to Verify old signatures.** Retaining old private keys expands new-signing exposure; public material and evidence serve verification.

### 12.3. When Consumers Cannot Update Public Keys Quickly

This is a **compatibility constraint**, not an automatic excuse for escrow:

- Evaluate certificate rollover, multiple trusted public keys, or versioned JWKS.
- Use an approved transition window if the old key remains safe.
- Notify and coordinate with partners/clients.
- Set deadlines and track consumer adoption.
- If the private key is compromised, never maintain v1 trust merely for compatibility; execute emergency revocation.

### 12.4. When Private Keys Are Lost Yet Public Identities Are Hard-Pinned

Some devices/partners pin public keys or certificate fingerprints. Re-keying may require **re-enrollment, firmware updates, out-of-band trust updates, or migration protocols**. This underscores why continuity must be planned before key loss; it does not turn raw private-key escrow into the default choice.

## 13. Legal, Attribution, and Non-Repudiation Implications

Escrowing signing keys can affect **who is legally deemed the signer**, **who controls the private key**, and **what evidence proves valid signature creation**. These questions depend on signature types, jurisdictions, trust service providers, contracts, and corporate policies.

### 13.1. Individual vs. Organizational Signatures

- For **individual signatures**, private keys may need to remain under sole control of the signer or regulated device/service. Corporate raw-key escrow can clash with proving personal control.
- For **organizational signatures**, the organization is the signing subject and may require continuity mechanisms; still, signing authority must bind to **approval workflows, requesters, and service identities**, not arbitrary administrators.
- For **CA signing keys**, key ceremonies, CPS, HSMs, and quorum carry strict rules due to trust scope.

Do not claim every law bans escrow or every escrowed signature is invalid. Cross-check **applicable laws, trust framework standards, and legal counsel** prior to approval.

### 13.2. How Escrow Weakens Non-Repudiation

Non-repudiation is more than a mathematical property of algorithms. It relies on **identity management, private-key control, signing evidence, timestamps, auditing, and regulations**.

If an escrow custodian can recover keys and sign out-of-band:

- A valid signature could originate from multiple potential actors.
- HSM audits may miss signatures created post raw-key export.
- Proving the original signer genuinely controlled the key at signing time grows difficult.
- Legal frameworks may mandate disclosing or restricting organizational custody.

### 13.3. Evidence to Retain Instead of Raw Private Keys

For historical signatures, prefer preserving:

- Original message/document bytes and signatures.
- Public verification keys/certificate chains.
- Key IDs/versions, algorithms, and signature profiles.
- Point-in-time certificate status/revocation evidence.
- Trusted timestamps and validation data if needed.
- Audit events covering signer principal, request ID, approval, and outcome.

This data supports verifying **who/which unit the system authorized to sign**, yet cannot guarantee legal conclusions if custody controls fell short.

## 14. Java 17: Signing Key Backup Policy Decision Model

The code below illustrates **denying raw private-key export/escrow by default** while permitting only approved HSM/threshold mechanisms. It connects to no real HSM and never generates/serializes private keys.

~~~java
import java.time.Instant;
import java.util.Objects;

public final class SigningKeyBackupPolicyDemo {
    private SigningKeyBackupPolicyDemo() {}

    enum KeyClass {
        PERSONAL_SIGNATURE,
        SERVICE_SIGNING,
        CODE_SIGNING,
        CA_ROOT
    }

    enum BackupMode {
        NONE,
        HSM_REPLICATION,
        HSM_SECURE_BACKUP,
        THRESHOLD_SIGNING,
        RAW_PRIVATE_KEY_ESCROW
    }

    record Request(
            KeyClass keyClass,
            BackupMode mode,
            boolean explicitApproval,
            boolean sameSecurityDomain,
            boolean destinationAllowlisted,
            int independentApprovals,
            int minimumApprovals,
            boolean revocationCheckPassed,
            boolean caSpecificApproval,
            Instant approvalExpiresAt
    ) {}

    record Decision(boolean allowed, String reason) {}

    static Decision evaluate(Request request, Instant now) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(now);

        if (request.mode() == BackupMode.NONE) {
            return new Decision(true, "NO_PRIVATE_KEY_BACKUP_REQUESTED");
        }
        if (request.mode() == BackupMode.RAW_PRIVATE_KEY_ESCROW) {
            return new Decision(false, "RAW_PRIVATE_KEY_ESCROW_DENIED_BY_DEFAULT");
        }
        if (request.keyClass() == KeyClass.PERSONAL_SIGNATURE) {
            return new Decision(false, "PERSONAL_SIGNER_REQUIRES_SEPARATE_TRUST_POLICY");
        }
        if (!request.explicitApproval()) {
            return new Decision(false, "MISSING_EXPLICIT_APPROVAL");
        }
        if (request.approvalExpiresAt() == null ||
                !now.isBefore(request.approvalExpiresAt())) {
            return new Decision(false, "APPROVAL_EXPIRED");
        }
        if (!request.sameSecurityDomain() ||
                !request.destinationAllowlisted()) {
            return new Decision(false, "DESTINATION_OUTSIDE_APPROVED_BOUNDARY");
        }
        if (request.independentApprovals() < request.minimumApprovals() ||
                request.minimumApprovals() < 2) {
            return new Decision(false, "QUORUM_NOT_SATISFIED");
        }
        if (!request.revocationCheckPassed()) {
            return new Decision(false, "KEY_REVOKED_OR_STATUS_UNKNOWN");
        }
        if (request.keyClass() == KeyClass.CA_ROOT &&
                !request.caSpecificApproval()) {
            return new Decision(false, "CA_ROOT_REQUIRES_CA_SPECIFIC_APPROVAL");
        }
        return new Decision(true, "APPROVED_HSM_OR_THRESHOLD_MECHANISM");
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T00:00:00Z");

        Request rawExport = new Request(
                KeyClass.SERVICE_SIGNING,
                BackupMode.RAW_PRIVATE_KEY_ESCROW,
                true, true, true, 3, 2, true,
                false,
                Instant.parse("2026-12-01T00:00:00Z"));

        Request secureHsmBackup = new Request(
                KeyClass.SERVICE_SIGNING,
                BackupMode.HSM_SECURE_BACKUP,
                true, true, true, 2, 2, true,
                false,
                Instant.parse("2026-12-01T00:00:00Z"));

        Request revokedKeyBackup = new Request(
                KeyClass.SERVICE_SIGNING,
                BackupMode.HSM_SECURE_BACKUP,
                true, true, true, 2, 2, false,
                false,
                Instant.parse("2026-12-01T00:00:00Z"));

        Request caRootWithoutApproval = new Request(
                KeyClass.CA_ROOT,
                BackupMode.HSM_SECURE_BACKUP,
                true, true, true, 3, 2, true,
                false,
                Instant.parse("2026-12-01T00:00:00Z"));

        System.out.println("Raw escrow: " +
                evaluate(rawExport, now).reason());
        System.out.println("HSM backup: " +
                evaluate(secureHsmBackup, now).reason());
        System.out.println("Revoked key: " +
                evaluate(revokedKeyBackup, now).reason());
        System.out.println("CA root without CA approval: " +
                evaluate(caRootWithoutApproval, now).reason());
    }
}
~~~

Illustrative output:

~~~text
Raw escrow: RAW_PRIVATE_KEY_ESCROW_DENIED_BY_DEFAULT
HSM backup: APPROVED_HSM_OR_THRESHOLD_MECHANISM
Revoked key: KEY_REVOKED_OR_STATUS_UNKNOWN
CA root without CA approval: CA_ROOT_REQUIRES_CA_SPECIFIC_APPROVAL
~~~

### 14.1. Limitations of the Policy Demo

1. **Enums and records do not enforce HSM attributes/IAM**; production must configure backends and test real operations.
2. **`sameSecurityDomain` is an input field**; callers must never self-assert true. Fetch from trusted registries/attestations.
3. **`independentApprovals` does not prove true approver independence**; requires IAM/identity controls and auditing.
4. **`revocationCheckPassed` must query the live control plane**, never stale snapshots.
5. **Personal signing keys** may have certified device/recovery workflows; the demo denies all backup modes to stress needing a dedicated policy rather than making a universal legal claim.
6. **CA root** may require specialized secure backup workflows; the demo enforces a distinct CA approval field beyond ordinary approvals.
7. Lacks retention, backup object integrity, custody transfers, restore tests, legal holds, or destruction workflows.
8. Performs no actual Export/Restore/Sign operations; code solely models a policy gate.

### 14.2. Implementation Principle

Never let clients pass `explicitApproval=true`, `sameSecurityDomain=true`, or `revocationCheckPassed=true` in requests and blindly trust them. Derive them from **authenticated approval services, HSM inventories, destination allowlists, and revocation control planes**. If the policy service is unreachable, sensitive backup/restore actions must **fail closed**.

## 15. Case Study: Payments Signing Service Needs DR

A Java payments platform operates:

- **Payments API:** authenticates transactions and verifies approvals.
- **Receipt Signing Service:** signs receipts with an Ed25519 private key inside an HSM.
- **HSM cluster:** two deployment regions with HA/replication inside a security domain.
- **Partner Gateway:** verifies receipts using public keys from a trusted registry.
- **Security/PKI:** manages key purposes, IAM, rotation, revocation, and auditing.
- **SRE/DR:** ensures RTO, failover, and recovery.

### 15.1. Initial Proposal

Operations proposed **exporting the private key to PKCS#8**, encrypting with a password, and storing it in a shared vault "so we still have a key to sign if the HSM fails." This proposal suffers major flaws:

1. Shared vaults expand the trust boundary outside HSMs.
2. Holders of passwords/vault access gain raw private keys and can sign outside the signing service.
3. HSM audits miss signatures produced from exported copies.
4. Backup copies can be duplicated, snapshotted, or persist beyond retention.
5. No reliable enforcement prevents restoring a revoked key post-compromise.

### 15.2. Chosen Design

After evaluating RTO, partner rollouts, and HSM features, the organization chose:

- HSM replication across both regions inside an **approved security domain**.
- HSM-native backup blobs protected by a backup domain and quorum.
- **Zero raw private key export** into files for applications/vaults.
- Signer workloads hold Sign permissions by key ID/purpose; SREs hold no arbitrary Sign privileges.
- Custodians/operators participate solely in backup/restore ceremonies; cannot submit signing payloads.
- Public key/certificate history stored separately in a trusted registry.
- Every DR restoration checks **current revocation status** and requires activation approval.

### 15.3. When Primary HSM Fails

1. SRE declares DR and classifies it as an **availability failure**, showing no compromise indicators.
2. IR/PKI checks key state and policy; confirms key remains trusted.
3. Traffic shifts to the approved HSM replica.
4. Signer authenticates via workload identity and resumes signing over API.
5. Audits log HSM module/region, principal, key ID/version, and outcomes.
6. Once primary recovers, verify replication consistency, policies, and logs.

No raw private key ever hits filesystems simply because an HSM node failed.

### 15.4. When the Entire HSM Cluster Is Lost

If secure backups survive and the key was uncompromised, run **quorum restore** onto a fresh HSM per ceremony. Post-restore:

- Inspect key attributes and backup provenance.
- Keep the key disabled for production Sign initially.
- Obtain owner/security approvals and confirm current revocation status.
- Confirm the public key fingerprint matches the registered key.
- Activate signer workloads within scope and audit.

If backups cannot restore, the organization **re-keys** and coordinates public key updates with partners. Never create raw-key escrow merely to avoid a one-time migration.

### 15.5. When the Private Signer Is Compromised

This is an entirely different scenario:

1. Block Sign under key-v1 and revoke related grants/principals.
2. Mark backup-v1 **ineligible for recovery**.
3. Never restore signer-v1 to DR HSMs to "restore service".
4. Generate signer-v2 inside a clean boundary and register public-v2.
5. Update partner trust/revocation and investigate signed receipts.
6. Retain public-v1/historical evidence per policy, keeping Sign-v1 paths dead.

**Pre-incident backups do not make a compromised key safe.** Recovery must obey current revocation and incident states.

## 16. Case Study: CA Root Signing Key and Secure Backup

A CA root key signs intermediate CA certificates, anchoring trust chains accepted across numerous systems. **Losing the root private key** can block issuing or administrative CA duties per procedure. Yet **exposing the root private key** lets attackers forge certificates across the CA's entire trust scope.

### 16.1. Why CA Roots Have Special Needs

- Root CAs typically stay **offline** or inside tightly controlled environments.
- Replacing root trust requires updating numerous relying parties, devices, and legacy systems.
- Certain certificate lifecycle operations need trust-anchor continuity.
- Root keys hold massive blast radius, making lost recoverability a serious operational risk too.

### 16.2. Secure Backup Does Not Mean Arbitrary Escrow

A sound design may employ:

- Offline HSMs or dedicated partitions.
- HSM-native secure backups inside approved security domains.
- Custodian quorum/dual control and witnessed key ceremonies.
- Isolated backup vaults with physical controls.
- Restore limited strictly to allowlisted HSMs; zero raw private key exports.
- Auditing/retention/restore testing and dedicated key-compromise playbooks.

Exact requirements must comply with **Certificate Practice Statements (CPS), CA policies, trust frameworks, and applicable standards**. Never copy a root CA model onto ordinary service signers.

### 16.3. Compromised Root Key

If the root private key is compromised, **never restore from backup and keep issuing certificates** as though it were hardware failure. Execute trust incident response:

- Halt related CA operations.
- Assess signed certificates/intermediates and relying parties.
- Execute new trust anchor rollout, certificate revocation/rollover per PKI governance.
- Notify/coordinate with relying entities per regulations.
- Quarantine/destroy backups of the old root key per authoritative decisions.

**Secure backups support hardware loss/failure recovery**, never resurrecting an untrusted CA key.

## 17. Testing Backup/Recovery of Signing Keys

A backup workflow is trustworthy only with **proof of restorability, bounded permissions, and non-bypassable revocation**.

### 17.1. Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Application signer attempts raw private key Export | Provider/IAM denies |
| Single custodian requests restore | Quorum/dual control denies |
| HSM backup blob fed to unapproved domain | Restore rejected |
| Restore backup into allowlisted DR HSM | Succeeds only after ceremony/approval |
| Key attributes post-restore | Sign-only/non-exportable/purpose preserved per provider |
| Restore succeeds without activation approval | Sign stays disabled |
| Key-v1 revoked, backup-v1 restore requested | Workflow denies |
| Key-v1 compromised pre-snapshot | Backup blocked from restoring signer-v1 |
| HSM node fails while replica survives | Failover succeeds without raw key export |
| Full cluster lost, valid backup exists | Quorum restore follows runbook |
| Backup blob altered | Integrity/provenance checks catch it |
| One custodian leaves | Rights revoked and quorum reconfigured |
| Two people share one admin credential | Test flags lack of real independence; policy rejects |
| DR signer signs out-of-scope message | Authorization denies and audit alerts |
| Sign operation from HSM replica | Audit identifies module/region/principal |
| Backup reaches end of retention | Destruction workflow processes all copies per policy |
| Old snapshot restored post-incident | Current revocation/tombstone blocks revoked key resurrection |
| Re-key after key loss | Public-v2 distributed and consumers Verify cleanly |
| Verify historical signatures post private key destruction | Succeeds while public evidence and trust policy remain valid |
| v1 signatures post-compromise | Verifiers enforce revocation/trust policy, not math Verify alone |

### 17.2. Periodic Testing

- **Backup creation tests:** prove backup objects form inside exact domains and custody.
- **Restore drills:** run in isolated environments with real quorum and auditing.
- **Failover tests:** confirm HSM replicas handle Sign per policy during node/region failures.
- **Revocation tests:** verify old backups cannot restore revoked/compromised keys.
- **Key attribute tests:** confirm Sign-only and non-exportability persist per provider capabilities.
- **Consumer tests:** verify public keys/certificates and signature history keep validating accurately.
- **Custodian rotation drills:** swap holders without losing quorum or creating single points of failure.
- **Destruction tests/evidence reviews:** verify expired backups are processed with no rogue replicas left outside inventory.

Never test Export raw private key on production signers just to prove export fails. Use test keys or approved negative operations within provider boundaries.

## 18. Anti-Patterns in Signing Key Backup/Escrow

| Mistake | Risk | Proper Practice |
| --- | --- | --- |
| **Applying DEK/KEK escrow to private signers** | Opens impersonation capabilities | Purpose-specific backup policies |
| **Exporting private keys to PKCS#8/PEM with passwords** | Raw keys usable outside HSMs | HSM-native backups/replication or re-key |
| **Sending backup files over email/chat** | Lost custody, uncontrolled copies | Approved secure backup domains and quorum |
| **One admin backing up, restoring, and Signing** | Single-person control and insider risk | Separation of duties, dual control |
| **All private keys sharing one escrow vault** | Concentrated blast radius | Separate by owner, purpose, security domain |
| **Granting custodians business Sign rights** | Recovery authority becomes signing authority | Custodians participate solely in ceremonies |
| **Restore auto-enables Sign** | Backups abused right upon restoration | Restore disabled; separate activation approval |
| **Restoring revoked keys because backups are intact** | Resurrects compromised keys | Check current revocations/tombstones |
| **Assuming non-exportable needs no audits** | API abuse remains possible | Audit Sign/restore/admin and content auth |
| **Keeping private signers just to Verify history** | Unnecessary signature-forgery surface | Retain public keys/certificates/evidence |
| **Treating certificate renewal as key backup** | May fail to retain private material or change keys | Separate reissue, rekey, and backup |
| **Raw key backup for personal signatures** | Breaks personal attribution/control | Follow trust frameworks; re-enroll/re-key |
| **Copying keys before checking key state** | Backs up already compromised/revoked keys | Preflight revocation and incident statuses |
| **Skipping post-restore attribute checks** | Keys may turn exportable or overly permissive | Readback attributes and negative tests |
| **Ignoring backup retention** | Old copies linger indefinitely | Inventories, reviews, destruction evidence |
| **Not testing unavailable custodians** | Recovery stalls during emergencies | Quorum drills and custodian lifecycle |
| **One quorum share across multiple devices of one person** | Fake quorum, zero independence | Independent custodians/devices/locations |
| **Using backups for every outage** | Unneeded privilege escalation | HA/replication, failover, and re-key |
| **Failing to separate lost vs. compromised keys** | Restores keys attackers hold | Classify incident prior to recovery |
| **Keeping raw keys without public trust history** | Fails historical Verify/attribution properly | Store public keys, certificates, timestamps, audits |

## 19. Evaluation Checklist: "Do Not Escrow Signing Keys Arbitrarily"

Before approving a backup/recovery design, verify:

1. **Key purpose:** Personal, service, code-signing, TLS, intermediate CA, or root CA key?
2. **Business need:** Must the exact key identity continue, or just the signing service?
3. **Historical verification:** Do public keys/certificates/evidence suffice for old signatures?
4. **Re-key option:** Can we generate a new key pair and update consumers?
5. **Escrow distinction:** Is the proposed mechanism raw escrow, encrypted copy, HSM backup, replication, or threshold signing?
6. **Threat model:** Who could grab backups, restore, activate, or use the key?
7. **Blast radius:** Does the key span multiple tenants, CA trust, release pipelines, or payment domains?
8. **Attribution:** Does escrow impact signer control or non-repudiation?
9. **Compliance:** Do CPS, trust services, e-signature regulations, or contracts govern?
10. **Least-risk mechanism:** Do HSM HA/replication/native backups or re-keying suffice?
11. **Non-exportability:** Can raw private keys leave the HSM? Where are semantics verified?
12. **Backup domain:** Can backup objects restore strictly within security domains/destination allowlists?
13. **Quorum:** How many independent custodians and approval factors?
14. **Separation of duties:** Owner, approver, operator, custodian, and auditor separated?
15. **Custodian lifecycle:** Procedures for turnover, lost hardware, and permission revocation?
16. **Restore state:** Do restored keys stay disabled until activation approval?
17. **Purpose preservation:** Sign-only/algorithm/key attributes preserved?
18. **Revocation check:** Are backups quarantined when keys are compromised/revoked?
19. **Auditing:** Logging across backup, copy, restore, activation, Sign, and destruction?
20. **Offline custody:** Backups and recovery factors isolated from production signers?
21. **Retention:** Expiry, review dates, and inventory of all replicas defined?
22. **DR objectives:** Does RTO/RPO justify retaining the same key vs. re-keying?
23. **Failover:** HSM replicas or DR regions tested?
24. **Restore drills:** Rehearsed in isolated environments with real quorum?
25. **Negative tests:** Apps denied Export; single custodians denied Restore/Sign?
26. **Historical evidence:** Public keys/certificate chains, signed bytes, timestamps, and revocation evidence retained?
27. **Incident handling:** Lost/unavailable distinguished from compromised?
28. **Backup destruction:** All copies controlled with destruction evidence?
29. **Exception governance:** Escrow exceptions carry owners, expiry, approvers, and residual-risk acceptance?
30. **Independent review:** Reviewed by Security/PKI, data owners, audit, and legal/compliance?

## 20. Key Takeaways

- **Signing keys grant authority to mint signatures under an identity**, making any backup a potential new impersonation privilege.
- **Never mechanically copy encryption-key escrow rules onto signing keys.** Losing DEKs/KEKs breaks reading legacy data; losing private signers breaks creating new signatures while public keys keep verifying historical signatures.
- **Backup, replication, escrow, and recovery differ.** HSM-native backups or replication keep keys inside security boundaries yet still require threat-modeling every node holding Sign privileges.
- **Never export raw private signing keys into files/vaults for DR convenience.** Prefer HSM HA/replication, HSM-domain secure backups, threshold/MPC, or re-keying as needed.
- **Escrow exceptions require business justification, key classification, quorum, dual control, separation of duties, retention, auditing, and expiration.**
- **Custodians do not automatically gain business signing rights.** Restore, activation, and Sign must stay separate permissions/decisions.
- **Backups must never override revocation.** Never restore compromised/revoked signers simply because pre-incident backups exist.
- **If a private signer is lost yet uncompromised**, generate a new key pair, update public trust, and retain old public verification evidence.
- **If a private signer is compromised**, contain/revoke, replace keys, and update relying parties; never restore the old key for availability.
- **CA root/intermediate keys may require special secure backups**, strictly governed by CPS, HSM ceremonies, quorum, and trust rules.
- **Forensics, non-repudiation, and legal compliance rely on custody/audits/timestamps**, not merely signature math.
- **Backup/recovery tests must prove both recoverability and enforced denials**: raw exports, single-person restores, restoring revoked keys, and out-of-scope signing.

Before escrowing any signing key, answer three questions: **"If this key is lost, do we truly need to keep signing under this exact key identity?", "Can we meet RTO using HSM replication, secure backups, or re-keying without creating raw private-key copies?", "If recovery occurs, who can restore, who may Sign, and how do we ensure revoked keys stay dead?"** Only after proving both necessity and risk controls should exceptions win approval through **policies, ceremonies, quorum, auditing, and restore tests**.
