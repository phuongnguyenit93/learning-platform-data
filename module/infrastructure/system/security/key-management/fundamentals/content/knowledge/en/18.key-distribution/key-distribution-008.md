# Cross-Region Key Distribution — Securely Distributing Cryptographic Keys Across Regions

In the **Key distribution** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, **cross-region key distribution** is the process of enabling a cryptographic key, key-usage capability, or **protected** key material to serve applications across **multiple deployment regions** under an approved policy. This problem arises commonly when building multi-region systems to cut latency, scale capacity, ensure availability, and support disaster recovery.

However, the phrase "key distribution" is easily misunderstood. **Not every key should be copied as the identical secret to multiple locations.** Sometimes only the **public verification key** needs distribution; sometimes region B needs permission to **unwrap a DEK** using a KEK in B; some KMS platforms support managed cross-region key replicas; some HSMs disallow exporting private keys in plaintext; and some systems may store and process keys only inside a specific legal jurisdiction.

**Central principle:** choosing a distribution approach depends on **key type, purpose, exportability, trust boundary, data residency, IAM, cryptoperiod, and failover model**. A well-protected key in an HSM/KMS can still be abused if a multi-region account holds overly broad `Sign` or `Decrypt` permissions. A copy sent over TLS is not secure either if the recipient is unauthenticated or the key is imported into a weaker domain.

This lesson connects cross-region key distribution with the **key lifecycle from generation, provisioning, storage, usage, rotation, and revocation to destruction**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, authorization, and auditing in key-protection system design.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **data replication**, **key material replication**, **DEK rewrap**, **key import/export**, **public-key distribution**, and **remote key-usage delegation**.
- Choose between **managed multi-region keys**, **region-independent KEKs**, **remote key references**, and **HSM key ceremonies** based on requirements.
- Explain differences among **DEKs**, **KEKs**, **private signing keys**, **public verification keys**, **HMAC keys**, and **key handles** during distribution.
- Describe a **regional rewrap** flow without exporting plaintext KEKs/private keys, along with API/provider limitations.
- Design inter-system authentication, **mTLS, workload identities, IAM/ABAC, encryption context, key provenance**, and integrity-protected metadata.
- Handle **version drift, rotation, revocation, failover, split-brain, replication lag, caches, and AES-GCM nonce uniqueness** across regions.
- Determine **data/key residency**, legal scopes, audit requirements, backup/DR, and conditions for destroying old key versions.
- Read a **Java 17** example simulating a policy gate for cross-region key distribution requests and recognize its limitations.
- Establish runbooks and negative tests for **multi-region key distribution**.

## 2. What Is a Region and What Is Being Distributed?

In this context, a **region** is a relatively independent deployment unit regarding infrastructure, networking, failure domains, operational permissions, or geography. A cloud region can contain multiple availability zones; a self-managed data center can also serve as an operational region. **Region boundaries do not necessarily match national borders.**

A system might place data in:

```text
Region A — primary writer
  App-A, DataStore-A, KMS-A, KeyRegistry-A

Region B — warm standby
  App-B, DataStore-B, KMS-B, KeyRegistry-B

Region C — analytics or audit
  App-C, DataStore-C, separate permission policies
```

This introduces at least **six distinct objects of distribution**:

| Object | Secret key material? | Example | Typical handling |
| --- | --- | --- | --- |
| **Data ciphertext** | Not a key; content remains sensitive. | Encrypted invoice file. | Replicate object/database per data policy. |
| **Wrapped/encrypted DEK** | Protected DEK; still a security asset. | `wrappedDek` in envelope. | Can replicate with ciphertext or rewrap by region. |
| **KEK/root key material** | **Yes, high sensitivity.** | KMS-A's KEK. | Never raw-export by default; use provider-supported replicas or dedicated keys in B. |
| **Private signing/recipient key** | **Yes, very sensitive.** | Ed25519/RSA private key. | HSM/KMS capability or approved backup/import; avoid copying files. |
| **Public key/certificate/JWKS** | Not secret, yet requires trust. | Issuer's public verification key. | Distribute via trusted channel; verify provenance/version. |
| **Key reference and policy metadata** | Not raw secrets; sensitive metadata. | Key ID, version, tenant, purpose. | Synchronize with authentication, anti-rollback, and access control. |

**Data replicated to B does not mean B has permission to decrypt it.** Conversely, if B is authorized to call `Decrypt` against A's KEK over the network, B can read the data **without holding a KEK copy in B**. The two architectures have very different availability and residency profiles.

### 2.1. Questions to Ask Before Choosing a Technique

1. Does Region B need **new encryption**, **historical decryption**, **new signing**, **verification**, or only cold ciphertext storage for recovery?
2. Is the distributed key a **DEK, KEK, private key, public key, HMAC secret, or reference**?
3. May the secret be **exported/imported**? Does the KMS/HSM configuration support **managed replicas**?
4. What do **country, tenant, contract, data residency, and key sovereignty** constraints allow?
5. After complete loss of A, how long must B operate independently? What are the **RTO/RPO** targets?
6. If one region is compromised, is **sharing identical key material** acceptable given the blast radius on other regions?
7. Does policy require quorum/dual control, local approval, or separating key admins from crypto users?
8. When revoking permissions in A, within what maximum timeframe must B stop using the key?

The answers dictate the distribution model; never start with "let's copy the keystore to every region".

## 3. Four Common Architectural Models

### 3.1. Model A — Managed Multi-Region Key / Key Replica

Some KMS platforms support a **logical key group with replicas across multiple regions** per specific provider capabilities. The provider generates/synchronizes material or maintains the replica relationship. Implementations and synchronized attributes **differ across vendors**.

```mermaid
flowchart LR
    MA["Application Region A"] --> KA["KMS Region A: Key A"]
    MB["Application Region B"] --> KB["KMS Region B: Key B / managed replica"]
    KA <-->|"Managed key material relationship if provider-supported"| KB
    DA["Ciphertext A"] --> DB["Data replica B"]
    KB --> RB["Decrypt/Sign per Policy B"]
```

**Potential advantages:** local cryptographic operations, reduced cross-region network dependency, convenient failover.

**Risks and conditions:** verify **whether key material is genuinely identical**, and whether key identities, algorithms, IAM permissions, states, aliases, rotations, and policies **replicate automatically or require per-region setup**. Never assume disabling/denying in A **instantly** takes effect in B. If key material is shared, **material compromise** can impact all replicas.

**Verification point:** security policies/provider docs for the exact service, region, API, mode, key type, and live state; never treat the phrase "multi-region" as proof of capability.

### 3.2. Model B — Region-Independent KEKs + Regional Rewrap

Each region maintains a **separate KEK**; data ciphertext uses a DEK, and the DEK is wrapped under whichever KEK the region uses.

```mermaid
flowchart LR
    D["Payload: AEAD(DEK, data)"] --> OA["Envelope A: wrapped DEK under KEK-A"]
    OA --> BR["Authorized rewrap bridge / KMS workflow"]
    BR --> OB["Envelope B: wrapped DEK under KEK-B"]
    KA["KMS-A: KEK-A"] --> BR
    KB["KMS-B: KEK-B"] --> BR
    OB --> R["Region B decrypts payload using same DEK"]
```

**Advantages:** isolates KEKs by region with clear policies/owners/permissions; can leave **data ciphertext unchanged** when only rewrapping the same DEK.

**Conditions:** requires a **genuinely protected DEK transfer path**. Never assume a provider's `ReEncrypt` API automatically converts ciphertexts across **different KMS regions or accounts**. Some services support conversions within defined scopes; elsewhere, design a **secure rewrap bridge**, such as KMS/HSM-to-HSM protected key transfer, wrapping with an authenticated target public key, or an evaluated workflow. **Never export plaintext KEKs** and never route plaintext DEKs through unauthorized intermediaries.

**Note:** B may hold the plaintext DEK in RAM when authorized to decrypt payloads, even though KEK-B stays non-exportable.

### 3.3. Model C — Do Not Replicate Secrets; Use Remote KMS/HSM

Region B holds a **key reference** and invokes cryptographic operations against KMS/HSM located in A.

```text
App-B  -- authenticated API / policy --> KMS/HSM-A
  |
  +-- no local KEK copy
  +-- still able to Sign/Decrypt if granted permission
```

**Advantages:** avoids multiplying material copies; fits policies requiring **keys to reside in a single domain**.

**Trade-offs:** Region B depends on connectivity to A, latency, quotas, availability, and cross-border processing rules. In some cases, B receives plaintext after calling A's API, meaning **data residency/compliance** still needs review even though key material never left A.

### 3.4. Model D — Distribute Only Public Keys, Certificates, or Signed Trust Manifests

In signature-verification systems, multiple regions need only the **public verification key**, never the private signing key.

```text
Signer (Region A):
  private signing key -> HSM/KMS-A

Verifiers (A, B, C):
  public key/certificate/JWKS from trusted source
  verify signature, issuer, algorithm, key version
```

**Advantages:** avoids replicating private signing keys, shrinking blast radius. **Requirement:** protect authenticity, integrity, and freshness of public keys/trust. If an attacker tampers with JWKS/trust anchors in B, they can trick B into accepting forged signatures.

### 3.5. Quick Selection Table

| Requirement | Model typically considered | Limiting conditions |
| --- | --- | --- |
| Both regions must decrypt locally; provider has suitable managed replication. | **A — managed replica**. | Verify provider policies, key states, and material relationships. |
| Want region-isolated KEKs while keeping data ciphertext unchanged. | **B — regional rewrap**. | Requires protected DEK transfer, IAM, and metadata. |
| Key material must not leave one HSM/region. | **C — remote cryptographic operations** if compliance permits. | Availability, latency, and cross-region access controls. |
| Region B only verifies JWTs/artifacts. | **D — public key/trust distribution**. | Public key provenance, issuer, and revocation freshness. |
| Highly sensitive HSM private key needing local DR. | **A or dedicated backup/key ceremony** if module supports and policy allows. | Cannot simply copy plaintext private key. |
| Region B only holds cold ciphertext backups. | **Replicate ciphertext + wrapped DEK + metadata**. | Verify post-disaster KEK/DEK recovery path. |

## 4. Security Principles When Transferring Keys Across Trust Boundaries

"Region A and Region B belong to the same company" **does not mean every host in both regions shares the same trust domain**. Key distribution is a **privileged action** requiring explicit sender, recipient, material type, and allowed boundaries.

### 4.1. Six Properties to Guarantee

- **Confidentiality:** DEKs/KEKs/private keys are unreadable by third parties in transit or at endpoints.
- **Integrity:** key material and metadata cannot be altered or swapped during transfer.
- **Authentication:** source and target are verified; never trust an endpoint solely by DNS/region name.
- **Authorization:** principal is permitted to transfer **the exact key, purpose, region, and operation**.
- **Freshness/anti-replay:** reject revoked historical distributions or wrong key versions.
- **Audit/provenance:** track who approved, which API was used, key origin, and outcome in the target region.

### 4.2. Transport Security Is Necessary but Insufficient

**TLS 1.3/mTLS** protects channels and authenticates services, yet:

- If an endpoint is compromised, attackers can steal plaintext processed there.
- If an mTLS private key leaks, attackers can impersonate the service absent additional controls.
- TLS does not confer business permissions on every key.
- Storing secrets post-download still requires KMS/HSM or secret storage/OS security.
- Never confuse "traffic uses TLS" with "permitted to export private keys from HSM".

**Application-layer material protection**, such as using a **destination wrapping key** and authenticated metadata, mitigates risks from intermediate hops. Yet when wrapping with a recipient public key, verify that the **public key belongs to the exact HSM/service in Region B**, with required purpose, version, and attestation/provenance.

### 4.3. Never Use Uncontrolled Distribution Channels

Never send raw DEKs/KEKs/private keys via:

- Tickets, chat, email, spreadsheets, or ordinary file shares.
- URL query strings, command-line arguments, build logs, or telemetry.
- A Kubernetes Secret YAML committed to a repository with only Base64 encoding.
- Container images, package artifacts, config snapshots, or unprotected shared backups.
- An "admin download key" API lacking IAM, approval, key scoping, and auditing.
- Manual SSH/SCP between hosts where operators lack control over file placement, permissions, and leftover copies.

**A password-protected keystore is also insecure if the passphrase is distributed over the same channel with the same read permissions.**

## 5. Key Distribution by Key Type

| Key type | What may be distributed | What to avoid |
| --- | --- | --- |
| **AES DEK** | Wrapped/encrypted DEK or DEK via approved secure import protocol. | Logging raw DEKs or writing to object stores; sharing one DEK across too many tenants. |
| **Symmetric KEK** | Managed replica, HSM backup/import per policy; preferably region-specific KEKs where appropriate. | Exporting plaintext KEKs to copy across KMS instances. |
| **HMAC key** | Secret protected via secret-management channels/wrapping by version and principal. | Sharing one HMAC secret across all tenants/regions unnecessarily. |
| **Private signing key** | Provider-managed replica or secure HSM transfer per capability; ideally keep in signing region. | Copying PEM files to verifiers solely to verify signatures. |
| **Public verification key** | Certificates, JWKS, signed trust manifests. | Trusting arbitrary client-supplied public keys or hijacked endpoints. |
| **Recipient private key / KEM secret key** | Protected backup/import when supported by scheme/provider. | Confusing key agreement public keys with secret keys; neglecting old ciphertext migration. |
| **KMS key ID/alias** | Provenance-verified, versioned config metadata. | Treating key ID as proof of access or aliases as immutable refs. |
| **Root/CA signing key** | Key ceremonies/HSM backups under special controls. | Rolling out like ordinary app secrets. |

### 5.1. Public Keys Are Not Secret, Yet Are Attack Targets

A system can publish public keys to JWKS or certificate stores in every region. The risk is not **exposing the public key**, but **substituting it with an attacker-controlled key** or replaying a revoked old key.

JWT/signature verifiers must check:

1. Configured trusted **issuer/trust anchor**.
2. **Algorithm allowlist** and exact key type.
3. `kid` is only a **lookup hint**, never identity proof on its own.
4. Key versions and certificate validity/revocation per protocol and policy.
5. Versioned trust updates with rollback protection and bounded cache TTLs.

Never auto-fetch public keys from untrusted URLs just because a token carries a field pointing there.

### 5.2. HMAC Distribution Differs From Public-Key Crypto

With HMAC, **every party holding the same secret can create valid MACs**. If both A and B hold the HMAC secret, a compromise in B can forge messages appearing to come from A, unless the protocol enforces other sender/key-scope bindings.

Prefer **dedicated secrets per partner, tenant, direction, or region** when required by the threat model, with bounded rotation/overlap. Never assume a single cross-region shared HMAC secret reduces risk merely because it is wrapped in KMS.

## 6. Envelope Encryption and Cross-Region DEK Distribution

Common scenario: data ciphertext replicated from A to B, while the wrapped DEK was originally protected by KEK-A.

### 6.1. Distinguishing the Objects

```text
Region A:
  plaintext -- AES-GCM(DEK-42) --> dataCiphertext-42
  DEK-42   -- Wrap(KEK-A)     --> wrappedDEK-A

Region B:
  may receive dataCiphertext-42 and wrappedDEK-A
  yet decryptability depends on KEK availability and permissions

Regional migration:
  DEK-42   -- Wrap(KEK-B)     --> wrappedDEK-B
  encrypted data can STAY UNCHANGED
```

B is a new protection domain. **Never assume** B can unwrap `wrappedDEK-A` using `KEK-B`. That is normally **false** when KEKs differ in material, unless the provider explicitly implements a special key relationship.

### 6.2. Controlled Regional Rewrap Flow

```mermaid
sequenceDiagram
    participant Owner as Key Owner / Approver
    participant A as Migration controller Region A
    participant KMSA as KMS/HSM A
    participant Bridge as Authorized rewrap path
    participant KMSB as KMS/HSM B
    participant Store as Target Object Store B
    participant Registry as Trusted Key Registry
    Owner->>Registry: Approved migration plan A -> B
    A->>Registry: Verify keyId, tenant, purpose, revision
    A->>KMSA: Authorized unwrap/transform old wrapped DEK
    KMSA-->>Bridge: Protected transfer result per provider/protocol
    Bridge->>KMSB: Import/rewrap under KEK-B per approved mechanism
    KMSB-->>Bridge: wrappedDEK-B + key ref/provenance
    Bridge->>Registry: Verify source, destination, context, revision
    Registry-->>Store: Publish envelope B and data ciphertext consistently
    Store-->>Registry: Verify storage/version and sample restore
    Registry-->>Owner: Audit outcome, dependencies, replication state
```

**This diagram describes a security contract**, not a claim that every KMS exposes a built-in "protected transfer result" API. Depending on the provider, some steps will be internal re-encrypt calls, wrapping under a target public key, protected HSM import/export, or an approved migration service. Some products **do not support transferring material in the required way**, necessitating an architecture change or **re-encrypting payloads** inside a suitable trust domain.

### 6.3. Rewrap Does Not Mean Replacing the DEK

- **Rewrap:** the same DEK is wrapped under a new KEK; data ciphertext can remain unchanged.
- **Re-encrypt:** a new DEK re-encrypts the payload with fresh nonce/tag and metadata.
- **Copy envelope:** carries the old wrapped DEK unchanged to B; still needs the exact KEK or key replica able to unwrap it.
- **Replicate KEK:** if the provider genuinely supports identical material and schemes, B can unwrap ciphertexts created under a compatible key; verify key IDs and API semantics.

If the **DEK was exposed**, rewrapping under a new KEK **does not restore confidentiality** of historical ciphertexts. If **KEK-A was exposed**, wrapped DEKs attackers could capture under KEK-A must be evaluated; simply creating a new KEK-B does not cure past exposure.

### 6.4. What Does an Envelope Record in Region B Need?

**Illustrative** example schema, not a vendor standard format:

```json
{
  "schemaVersion": 2,
  "tenantId": "tenant-42",
  "objectId": "invoice-743",
  "contentVersion": 5,
  "dataKeyId": "dek/invoice-743/v1",
  "dataAlgorithm": "AES-256-GCM",
  "dataNonce": "<base64url>",
  "dataCiphertextAndTag": "<base64url>",
  "wrapAlgorithm": "approved-kms-wrap",
  "originRegion": "region-a",
  "destinationRegion": "region-b",
  "targetKekRef": "kms/region-b/billing-kek-v7",
  "wrappedDek": "<base64url>",
  "wrapRevision": 4,
  "migrationId": "mig-0081",
  "policyVersion": 9
}
```

Verify **tenant/object/dataKeyId/contentVersion** against the registry; `originRegion`, `targetKekRef`, `wrapRevision`, and `migrationId` must carry migration **provenance/integrity**, never trusting client JSON. When Region B reads, expected identity and target key policy come from a trusted system.

### 6.5. Separating Two AAD Layers

For AEAD payloads:

```text
dataAAD = canonicalEncode(
  "invoice-data:v2",
  tenantId, objectId, contentVersion, dataKeyId, dataAlgorithm
)
```

For wrapped DEKs (if using AEAD/key wrapping supporting context):

```text
wrapAAD = canonicalEncode(
  "invoice-wrap:v2",
  tenantId, objectId, contentVersion,
  dataKeyId, destinationRegion, targetKekRef, wrapRevision
)
```

**Why keep `targetKekRef` out of data AAD?** When rewrapping to Region B, `targetKekRef` changes while the payload does not. Binding data AAD to the KEK reference would cause rewrapping to invalidate the data authentication tag, forcing payload reprocessing. Thus **data AAD uses immutable content fields**, whereas **wrap AAD binds the key-wrapping domain**.

**Intentional exception:** a system may intentionally want payloads cryptographically bound to an exact region; in that case, migration must require **re-encryption or valid retagging**, never claiming independent rewrap. The design must explicitly document the intended invariant.

## 7. Secure Key Transfer and Key Provenance

Without managed key replication, moving key material across trust boundaries requires a purposeful protocol/capability rather than "decrypting to a file and copying".

### 7.1. Destination Wrapping Key and Public Key Trust

A pattern using the target's public key:

1. HSM/KMS-B provides a **public wrapping key** or verifiable certificate belonging to the exact target, with right key usage and validity window.
2. A verifies **identity, trust chain, and fingerprint/attestation** as required by policy.
3. A protects export-permitted material with an **approved key wrapping mechanism** compatible with B's public key.
4. Only B holds the matching private wrapping key to unwrap/import per policy.
5. B assigns an **actual target key ID** and records origin/provenance, policy, and outcome.
6. A and B record audits, migration ID, approvals, and completion evidence.

Never assume an **mTLS certificate** is a valid public wrapping key; key usage/algorithm, APIs, and trust can differ. Also never use unpadded raw RSA encryption; for RSA use an **appropriate scheme like OAEP** per protocol spec, and KEMs require KDF/AEAD and recipient authentication.

### 7.2. Imported Keys and Non-Exportable HSMs

If a source key is marked **non-exportable**, understand the module/provider semantics:

- There may be **no raw export path** and no support for moving to an external HSM.
- Controlled **backup/clone/replication** without exposing plaintext keys may exist, depending on security policy.
- It may allow only **remote operations** via API rather than transferring material.
- Some protected transfer mechanisms require specific firmware versions, key attributes, and module trust relationships.

**Never "work around" non-exportability via memory dumps, keystore exports, or disabling policies.** If no permitted transfer path exists, design an alternative: **generate a dedicated key at target**, re-encrypt data inside an authorized domain, or accept remote dependency per RTO/RPO.

### 7.3. Provenance and Chain of Custody

Distribution records should include:

| Field | What it proves |
| --- | --- |
| `migrationId` / change ID | Exact approved task. |
| `sourceKeyId/sourceVersion` | Identity of source material or wrapped blob. |
| `destinationKeyId/version` | Key/wrapped blob recorded in Region B. |
| `sourceRegion/destinationRegion` | Crossed boundary. |
| `algorithm/keyPurpose` | Purpose/algorithm did not drift off-plan. |
| `actor/approverIds` | Who requested, approved, executed, and witnessed. |
| `providerOperationId` | Reference to real KMS/HSM operation. |
| `policyVersion` | Policy conditions at transfer time. |
| `objectCount/hash/manifestRef` | Dependent data objects migrated. |
| `status/timestamp/result` | Outcomes and timestamps of steps. |

Never log raw DEKs, KEKs, private keys, HMAC secrets, PINs, unnecessary wrapped key bytes, or bearer tokens in audit logs. A **key fingerprint** of a public key aids identification; **never hash raw secrets and publish fingerprints** without review because doing so can leak information in certain contexts.

## 8. Data Residency, Key Sovereignty, and Regional Regulations

**Data residency** generally concerns where data is processed/stored; **key residency** concerns where key material or key-management services live; **key sovereignty** relates to control, legal jurisdiction, and intervention rights over keys. These properties are **related yet distinct**.

### 8.1. Distinctions to Make

| Question | Example | Risk if confused |
| --- | --- | --- |
| Can ciphertext replicate to Region B? | Encrypted backups stored in a DR region. | Violates data requirements if ciphertext is also residency-restricted. |
| Can KEK material be copied to B? | Multi-region key replica sharing material. | Violates key residency policies. |
| Can B call KMS-A remotely? | Remote unwrap for recovery. | Cross-border processing, latency, or unauthorized access. |
| Can plaintext DEK appear in RAM in B? | B decrypts invoices in another location. | A "keys never leave A" policy may be insufficient. |
| Who holds key admin rights in B? | Different organizational role or vendor. | Indirect/supply-chain control exceeds boundaries. |
| Can HSM backups cross regions? | Disaster recovery key ceremony. | Uncontrolled secret copies/approvals. |

**Never deduce specific legal requirements solely from country/region names.** In real designs, Security/Legal/Compliance must define applicable rules by data, contracts, industry, provider, and current obligations.

### 8.2. Data Classification and Key Policy Before Distribution

```text
Key policy (logical example):
  keyId: billing/kek-a-v5
  purpose: wrap-billing-dek
  classification: confidential
  allowedSourceRegions: [region-a]
  allowedDestinationRegions: [region-a, region-b]
  permittedTransferMode: REGIONAL_REWRAP
  allowRawExport: false
  requireDualApproval: true
  residencyPolicyVersion: 7
```

This is **not a standard KMS schema**. Allow/deny attributes must be enforced through trusted **IAM/KMS policies, key-transfer workflows, and organizational guardrails**. Simply writing them in JSON while leaving API bypass paths offers zero enforcement.

## 9. IAM, Key Policies, and Separation of Duties Across Regions

In a multi-region system, each region may have distinct **IAM roles, key policies, grants, service accounts, workload identities, and administrators**. Never assume permissions granted in A automatically exist or automatically revoke in B.

### 9.1. Separating Control Plane and Data Plane

Enforce **least privilege** per region: an operator can execute only approved key-management actions and scopes; a workload permitted to `Decrypt` in Region B does not automatically hold `ExportKey`, grant modification, key policy edits, or cross-tenant data access. Special privileges must be time-bound, audited, and free of direct KMS/HSM bypasses.

| Task | Who should perform it? | Restrictions |
| --- | --- | --- |
| Approve target region/purpose | Key Owner + Security/Compliance. | Not self-decided by the migration process. |
| Create KEK in B | Regional key operator/CO. | Does not automatically hold `Decrypt` on all data. |
| Configure grants/roles | IAM/KMS admin per approval. | Cannot self-grant export and delete audits. |
| Transfer protected DEK | Scoped, TTL-bound migration bridge. | Does not retain plaintext DEKs or access all tenants. |
| Encrypt/decrypt payloads | Object-authorized workloads. | Cannot modify policies, grants, or replication topology. |
| Sign transactions | Signing service post business authorization. | Not performed by CO/key admins by default. |
| Reconcile/audit | Independent auditor. | Cannot read raw secrets or delete logs. |

### 9.2. Region-Attributed Authorization

A policy may require:

```text
principal.role              == "RegionalKeyMigrationOperator"
principal.sourceRegion      == "region-a"
principal.allowedKeyScopes  contains actualKeyId
request.destinationRegion   in approvedPlan.allowedRegions
request.mode                == "REGIONAL_REWRAP"
approval.changeId           == request.changeId
approval.validUntil         > trustedNow
registry.keyState           == "APPROVED_FOR_MIGRATION"
policyVersion               == currentApprovedVersion
```

All critical values must come from **authenticated sources**; never trust client-supplied `role`, `approved=true`, or `destinationRegion`. Inspect **effective permissions** on the real KMS, not just registry policies.

### 9.3. Dual Control and Key Ceremonies

Sensitive actions may require **two independent approvers** or an **M-of-N** quorum:

- Replicating/importing high-impact KEKs.
- Restoring root/CA signing keys to another HSM.
- Enabling export/protected backup rights.
- Moving keys across security domains or legal jurisdictions.
- Destroying source KEKs after migration.

**Quorum approval** does not automatically equal **secret sharing**. If an HSM requires M-of-N for import/export, follow the exact device capability and ceremony procedures; never improvise secret splitting by slicing byte strings.

## 10. Key Versioning, Replication Lag, and Consistency

In multi-region systems, **synchronization lag** is a security risk, not just an availability concern.

### 10.1. What Happens When Two Regions Use Different Versions?

```text
T0: Region A active KEK-v6.
T1: Region A rotates to KEK-v7.
T2: Region B still has policy/alias pointing to v6.
T3: Writer B keeps wrapping new DEKs under v6.
T4: Operator in A assumes no one uses v6 anymore and schedules deletion.
```

Consequence: B's new data gets wrapped under a retiring key; once v6 is destroyed, data/backups can become undecryptable.

### 10.2. Invariants to Design

- Every ciphertext/wrapped DEK records the **actual key ID/version**, never just a mutable alias.
- **New wrap** rights are controlled by **key state/policy at the enforcement point** in each region.
- Writers switch to an allowed key version only after a reliable **rollout marker**.
- A **global or authoritative registry** holds migration/version state per policy; regions with caches must enforce TTLs and stale-state semantics.
- Destructive operations require a **dependency inventory** across all regions, backups, and offline consumers.
- If required consistency cannot be met during an outage, explicitly **fail closed** for new sensitive operations.

### 10.3. Metadata Anti-Rollback

An old envelope with a **valid AEAD tag** can still be replayed by attackers. Across replication, prevent Region B from accepting **old key policies, old trust manifests, or revoked key versions**.

Solutions include:

- Monotonic revisions/counters or minimum accepted versions stored in a trusted domain.
- Signed/verified manifests and key-state proofs rather than trusting object metadata alone.
- Conditional updates/CAS for active versions and migration completion.
- Audits linking event ID, change ID, and origin region.
- Explicit handling when B has not yet received a revocation event.

**You cannot claim "instant global revocation" if replication is asynchronous and regions can run disconnected.** Policies must define latency bounds, stale-read exposure, and acceptable degradation.

## 11. Active-Active vs. Active-Passive Differences

### 11.1. Active-Passive

A handles normal requests; B receives necessary data/keys and stands ready for failover.

**Advantages:** easier to preserve a single writer, simpler nonce and sequence control, reduces split-brain.

**Conditions:** B must have sufficient key access and recover within **RTO**, with data and key state meeting **RPO**. B might still lag behind a recent wrapped DEK or approval event during replication lag.

### 11.2. Active-Active

Both A and B concurrently encrypt or sign new data.

**Additional risks:**

- Two writers sharing **one DEK** can produce colliding **AES-GCM nonces** without global allocation or space partitioning.
- The `current` alias may point to different versions in each region.
- Revocations and policy updates can reach each region at different times.
- Two regions may generate different key versions/IDs while writing to the same logical object.
- Event ordering, replay/idempotency, and split-brain can corrupt state correctness.

**Preferred design:** clear key scoping per region/writer or **per-object/per-region DEKs**, proven nonce strategies, authoritative versioning, and conflict policies. Never reuse the same DEK with nonce counters starting independently at 0 in two regions.

### 11.3. RPO/RTO for Both Data and Keys

- **RPO — Recovery Point Objective:** acceptable amount of data/metadata/key-state changes lost in an outage.
- **RTO — Recovery Time Objective:** maximum target time to restore service.

When calculating RPO, count not only database replicas, but also **wrapped DEKs, actual KEK refs, IAM/grants, key versions, certificate/trust state, and migration approvals**. When calculating RTO, count not only booting App-B, but also **KMS-B availability, HSM quorums, rewrap/restore, workload identities, and verification**.

## 12. Key Rotation, Revocation, and Distributing Key State

### 12.1. Multi-Region KEK Rotation

A safe runbook order:

1. Inventory all **data objects, wrapped DEKs, regions, KEKs, and backups**.
2. Key Owner/Security approve the new key version, scope, and rollback plan.
3. Create/activate the new KEK or managed replica per provider policy.
4. Grant exact permissions per workload and region without wildcards.
5. For new writes, move regional writers to the new key via a **versioned rollout**.
6. Block **new wrap** operations under the old KEK at all relevant enforcement points.
7. Rewrap legacy DEKs as needed; verify data AAD, metadata, and restore tests.
8. Inspect replication lag, offline consumers, cold backups, and errors.
9. Archive/destroy old keys with approval only once dependencies are cleared.
10. Audit results per region, not merely primary status.

### 12.2. Signing-Key Rotation and Public-Key Distribution

A JWT or artifact-signing system can choose to:

- **Keep the private signer in A** and distribute **public keys** to B/C.
- **Maintain signing key replicas** in multi-region HSM/KMS if policy and provider support it.
- **Separate signing keys by issuer/region** to shrink blast radius, with verifiers matching exact issuer/key IDs.

Workflows usually require **publishing public keys before the signer switches to the new key**, retaining old public verification keys while historical signatures need verification. **Never retain old private signing keys solely because `Verify` is needed.** If a private key is exposed, offline verifiers might still trust the old key; implement **trust revocation/freshness**, not just disabling the `Sign` API.

### 12.3. Revocation When a Region Is Partitioned

If B cannot reach the authoritative policy service:

- May it continue `Decrypt` on legacy data?
- May it continue issuing new signatures/AEAD ciphertexts?
- What is the maximum acceptable **stale-permissions** duration?
- Does B hold a signed/authenticated emergency deny list?
- Upon reconnection, how are interim operations reconciled?

There is no single answer; weigh **availability versus security** per threat model and operation type. Sensitive transaction signing or new key wrapping normally requires stricter bounds than verifying public signatures.

## 13. Nonce Uniqueness and Usage Budgets Across Regions

A subtle danger is **key material replicated properly** while **nonce state is not distributed properly**.

### 13.1. AES-GCM and Shared DEKs Across Regions

If A and B use the **same DEK** to encrypt multiple messages:

```text
Region A:
  DEK-X, nonce = 000000000001, message-1

Region B:
  DEK-X, nonce = 000000000001, message-2

Same DEK + same nonce => VIOLATION of AES-GCM uniqueness
```

Consequences can be severe for **confidentiality and integrity**. Moving ciphertext files across regions or rotating the KEK wrapping the DEK does not fix this.

### 13.2. Control Options

| Option | Idea | What to check |
| --- | --- | --- |
| **Per-object DEK** | Every object gets a fresh DEK; nonces follow suitable scheme. | Do not reuse DEKs off-policy; verify RNG. |
| **Per-region/per-writer DEK** | Isolate keys so nonce namespaces stay independent. | Clear key lifecycle/rewrap and metadata. |
| **Partitioned nonce counters** | Each writer/region owns a disjoint nonce value range. | No collisions, no resets after failover/snapshots, bit bounds. |
| **Central allocation** | Allocate nonce ranges/counters from a coordinator. | Outages, split-brain, performance, and state durability. |
| **Alternative suitable AEAD scheme** | Use libraries/formats designed with matching nonce policies. | Interop/algorithm approval and specific security analysis. |

Never claim random 96-bit nonces "cannot collide". Evaluate encryption counts/usage budgets and allocation methods. **A DEK used solely for decryption in B consumes no encryption nonces**, yet once B promotes to writer on failover, a sound strategy must already be in place.

### 13.3. Key Version and Encryption Context

Some providers support attaching an **encryption context** bound to tenant, object, or region. This aids **binding/authorization** where API-supported, yet **does not solve AES-GCM nonce uniqueness** executed by the application. Verify both issues separately.

## 14. Java 17: Policy Gate for Cross-Region Key Distribution

The example below illustrates a **decision layer** prior to a workflow calling KMS/HSM:

- Key assets must carry type, source region, allowed destinations, inventory revision, and policy.
- Permits only three designed modes: `MANAGED_REPLICA`, `REGIONAL_REWRAP`, `PUBLIC_REFERENCE`.
- Has no `EXPORT_PLAINTEXT_KEY` mode.
- Checks provider capabilities, executor role, key scope, change ID, TTL, and independent approvals.
- Distinguishes **`WRAPPED_DEK` keys needing rewrap** from **`PUBLIC_KEY` needing only public distribution**.
- The demo returns only a **policy decision**, touching no raw key material.

**This is a standalone Java 17 example, not a KMS API execution implementation.** `Approval` and `KeyAsset` must come from **trusted server-side sources**, never self-asserted client inputs.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class RegionalKeyDistributionPolicyDemo {

    enum KeyType {
        WRAPPED_DEK, SYMMETRIC_KEK, PRIVATE_SIGNING, PUBLIC_KEY
    }

    enum Mode {
        MANAGED_REPLICA, REGIONAL_REWRAP, PUBLIC_REFERENCE
    }

    record Actor(String id, Set<String> roles, Set<String> keyScopes) {
        Actor {
            Objects.requireNonNull(id);
            roles = Set.copyOf(roles);
            keyScopes = Set.copyOf(keyScopes);
        }

        boolean mayOperate(String keyId) {
            return roles.contains("RegionalKeyOperator")
                    && keyScopes.contains(keyId);
        }
    }

    record KeyAsset(
            String actualKeyId,
            KeyType keyType,
            String sourceRegion,
            Set<String> permittedDestinations,
            boolean residencyApproved,
            long inventoryRevision) {
        KeyAsset {
            permittedDestinations = Set.copyOf(permittedDestinations);
        }
    }

    record ProviderCapabilities(
            boolean managedReplicaSupported,
            boolean secureCrossRegionRewrapSupported) {}

    record Change(
            String changeId,
            String keyId,
            String sourceRegion,
            String destinationRegion,
            Mode mode,
            long expectedInventoryRevision,
            String requestedBy,
            Instant expiresAt) {}

    record Approval(
            String approverId,
            String approverRole,
            String changeId,
            String keyId,
            String destinationRegion,
            Instant expiresAt) {}

    static boolean mayDistribute(
            Actor executor,
            KeyAsset key,
            Change change,
            ProviderCapabilities capabilities,
            List<Approval> approvals,
            Clock clock) {

        if (!executor.mayOperate(key.actualKeyId())) {
            return false;
        }

        if (!key.actualKeyId().equals(change.keyId())
                || !key.sourceRegion().equals(change.sourceRegion())
                || key.sourceRegion().equals(change.destinationRegion())
                || !key.permittedDestinations()
                        .contains(change.destinationRegion())
                || !key.residencyApproved()
                || key.inventoryRevision()
                        != change.expectedInventoryRevision()) {
            return false;
        }

        Instant now = clock.instant();
        if (!now.isBefore(change.expiresAt())) {
            return false;
        }

        boolean modeAllowed = switch (change.mode()) {
            case PUBLIC_REFERENCE ->
                    key.keyType() == KeyType.PUBLIC_KEY;
            case REGIONAL_REWRAP ->
                    key.keyType() == KeyType.WRAPPED_DEK
                    && capabilities.secureCrossRegionRewrapSupported();
            case MANAGED_REPLICA ->
                    capabilities.managedReplicaSupported()
                    && (key.keyType() == KeyType.SYMMETRIC_KEK
                        || key.keyType() == KeyType.PRIVATE_SIGNING);
        };

        if (!modeAllowed) {
            return false;
        }

        // Two approval groups, two distinct identities, and neither
        // matching executor/requester; authenticate approver authority in
        // real workflows, never relying on client-supplied role strings.
        Set<String> securityApprovers = new HashSet<>();
        Set<String> residencyApprovers = new HashSet<>();

        for (Approval a : approvals) {
            if (!a.changeId().equals(change.changeId())
                    || !a.keyId().equals(key.actualKeyId())
                    || !a.destinationRegion()
                            .equals(change.destinationRegion())
                    || !now.isBefore(a.expiresAt())
                    || a.approverId().equals(executor.id())
                    || a.approverId().equals(change.requestedBy())) {
                continue;
            }

            if (a.approverRole().equals("SecurityApprover")) {
                securityApprovers.add(a.approverId());
            }
            if (a.approverRole().equals("ResidencyApprover")) {
                residencyApprovers.add(a.approverId());
            }
        }

        for (String security : securityApprovers) {
            for (String residency : residencyApprovers) {
                if (!security.equals(residency)) {
                    return true;
                }
            }
        }
        return false;
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);

        KeyAsset key = new KeyAsset(
                "dek/invoice-42/v1",
                KeyType.WRAPPED_DEK,
                "region-a",
                Set.of("region-b"),
                true,
                17L);

        Actor executor = new Actor(
                "operator-01",
                Set.of("RegionalKeyOperator"),
                Set.of("dek/invoice-42/v1"));

        Change change = new Change(
                "chg-008",
                key.actualKeyId(),
                "region-a",
                "region-b",
                Mode.REGIONAL_REWRAP,
                17L,
                "owner-01",
                Instant.parse("2026-11-29T00:00:00Z"));

        ProviderCapabilities provider =
                new ProviderCapabilities(false, true);

        List<Approval> approvals = List.of(
                new Approval("security-01", "SecurityApprover",
                        "chg-008", key.actualKeyId(), "region-b",
                        Instant.parse("2026-11-29T00:00:00Z")),
                new Approval("residency-01", "ResidencyApprover",
                        "chg-008", key.actualKeyId(), "region-b",
                        Instant.parse("2026-11-29T00:00:00Z"))
        );

        System.out.println("Approved migration: "
                + mayDistribute(executor, key, change,
                        provider, approvals, clock));

        System.out.println("Missing second approval: "
                + mayDistribute(executor, key, change,
                        provider, approvals.subList(0, 1), clock));

        ProviderCapabilities unsupported =
                new ProviderCapabilities(false, false);
        System.out.println("Unsupported transfer mode: "
                + mayDistribute(executor, key, change,
                        unsupported, approvals, clock));

        KeyAsset stale = new KeyAsset(
                key.actualKeyId(), key.keyType(), key.sourceRegion(),
                key.permittedDestinations(), true, 18L);
        System.out.println("Stale inventory revision: "
                + mayDistribute(executor, stale, change,
                        provider, approvals, clock));
    }
}
```

Expected output:

```text
Approved migration: true
Missing second approval: false
Unsupported transfer mode: false
Stale inventory revision: false
```

### 14.1. What the Example Clarifies

- `actualKeyId` is checked instead of merely trusting aliases or service names.
- `permittedDestinations` and `residencyApproved` constrain requests to approved scopes.
- `expectedInventoryRevision` illustrates **optimistic concurrency/version** checking to reduce distribution based on stale inventory.
- `ProviderCapabilities` blocks unsupported modes rather than silently falling back to plaintext export.
- `REGIONAL_REWRAP` accepts only `WRAPPED_DEK`; `PUBLIC_REFERENCE` accepts only `PUBLIC_KEY`.
- `MANAGED_REPLICA` requires provider support, **yet does not prove a specific key/private key is allowed to replicate**—policy and provider-specific checks remain necessary.
- Both **Security** and **Residency** approvers must be **two distinct identities** separate from the operator/requester.

### 14.2. Limitations to Address Before Production

1. **Input trust:** `Approval`, roles, revisions, residency, and provider capabilities must come from trusted IAM/registries/workflows; the demo uses mocked records.
2. **Effective permissions:** the policy gate returns only a boolean; KMS/HSM and transport bridges still need real IAM/permission boundaries to block API bypasses.
3. **Dual control:** two accounts might be controlled by one individual; identity governance must enforce real independence.
4. **TOCTOU:** key state, permissions, inventory, residency policies, or approvals can change after checking; **recheck at commit/execution** via revisions/transactions.
5. **Replay/idempotency:** change IDs/approvals need single-use or idempotent semantics, revisions, TTLs, and exact key versions.
6. **Provider capabilities:** inspect real key types/algorithms, material origin, exportability, regional availability, and replica policies; demo booleans are insufficient.
7. **Cryptographic transfer:** the code **moves no key material**. Rewrap/import mechanisms must use vetted APIs/methods.
8. **Atomic publish:** target wrapped DEKs, key refs, metadata, and registry state must publish consistently; never expose half-migrated records to readers.
9. **Failure recovery:** if KMS B succeeds yet registry update fails, reconcile orphan/provisional artifacts rather than marking complete.
10. **Audit:** record operation IDs, actors, context, and outcomes without logging raw keys.
11. **Break-glass:** if emergency distribution is needed, maintain a dedicated runbook, narrow scope, logging/alerts, and post-review; never grant all-region access.
12. **Residency:** a single `residencyApproved` flag does not replace contractual/legal assessment; version policies by purpose and environment.
13. **Data authenticity:** controllers must also verify data/ciphertext and AAD post-migration, not merely key grants.
14. **Cleanup:** temporary files/secrets, sessions, and grants must be revoked on schedule with evidence.

**Demo conclusion:** **"Policy permits distribution"** does not mean **"the key was transferred, data is recoverable, and the system is secure"**.

## 15. Reliability and Disaster Recovery for Multi-Region Keys

### 15.1. DR Must Recover Both Data and Decryption Capability

A ciphertext backup in B without a matching KEK or unwrap path is merely **unusable data**. DR plans must verify:

- Ciphertext/object stores and wrapped DEKs of the same version.
- Actual key refs, provider/region, encryption context, and algorithms.
- IAM/workload identities, grants, policies, key states, and TTLs.
- Signer/verifier public key/certificate/trust state where relevant.
- Ability to restore key material or key replicas per device.
- Entropy sources and nonce counters/usage state if B promotes to writer.
- Quorum/dual-control runbooks and availability of approvers.
- Backup and replication state of the key registry/audit logs themselves.

### 15.2. Incidents to Rehearse

| Incident | Mandatory question |
| --- | --- |
| **Total loss of Region A** | Can B decrypt/serve within RTO without A online? |
| **Network partition** | How long can B use stale keys/policies? Does it fail closed on new wraps/signs? |
| **KMS B outage** | Is there an approved recovery path or only retry/backoff? |
| **Source KEK disabled** | Can old wrapped DEKs still be opened to migrate? |
| **Stale target KEK replica** | Can B verify exact key versions/permissions? |
| **Region B compromised** | Can B be revoked independently without breaking A's data? |
| **Active-active split brain** | Can nonces and object versions collide/conflict? |
| **Old cold backups** | Do they require KEK-A to read or were they rewrapped per policy? |
| **HSM quorum holder unavailable** | Does recovery have a valid, secure substitution plan? |
| **Failback after failover** | How do we return write authority to A without reusing old state/nonces? |

### 15.3. KMS Outages Are No Excuse to Drop Encryption

If KMS is unavailable:

- Never generate a "fallback KEK" from timestamps/guessable passwords.
- Never write plaintext or raw DEKs while waiting for KMS recovery.
- Never use a revoked key version merely because it sits in cache.
- Retry with backoff/quotas, use tested DR replicas, and fail closed by risk level.
- If using DEK caches, bound TTL, byte/message budgets, tenant scopes, and revocation behavior. **Caches expand exposure when principals are revoked.**

## 16. Cross-Region Auditing and Reconciliation

Multi-region audits are typically distributed; link them using **trace/correlation IDs** and consistent key references without exposing secrets.

### 16.1. Events to Include

```text
KEY_DISTRIBUTION_REQUESTED
DISTRIBUTION_POLICY_APPROVED
DESTINATION_KMS_PREPARED
PROTECTED_KEY_TRANSFER_STARTED
PROTECTED_KEY_TRANSFER_COMPLETED
TARGET_KEY_MATERIAL_VERIFIED
REGIONAL_REWRAP_COMPLETED
TARGET_ENVELOPE_PUBLISHED
TARGET_RESTORE_VERIFIED
SOURCE_KEY_RETIRE_APPROVED
SOURCE_KEY_DESTRUCTION_COMPLETED
DISTRIBUTION_DENIED / FAILED / ROLLED_BACK
```

These names are **sample events**, not standard provider log APIs.

### 16.2. Key Audit Fields

| Field | Reason |
| --- | --- |
| `migrationId/changeId` | Links decisions to technical operations. |
| `actor/workloadIdentity` | Who executed in A/B. |
| `sourceRegion/targetRegion` | Crossed boundary. |
| `sourceKeyId/targetKeyId` | Traces real key versions. |
| `keyType/algorithm/purpose` | Detects wrong-type/wrong-purpose transfers. |
| `policyVersion/approvalRefs` | Verifies authority. |
| `providerOperationId` | Reconciles with real KMS/HSM. |
| `envelopeRevision/dataRevision` | Verifies atomic migration and rollback. |
| `result/reasonCode/timestamp` | Error analysis, incidents, and SLOs. |

**Never log raw private keys, KEKs, DEKs, HMAC secrets, plaintext data, passwords/PINs, or bearer tokens.** Key IDs/tenant names can still be sensitive metadata; apply view permissions and retention to audits.

### 16.3. Periodic Reconciliation

A reconciliation job should check:

1. **Record counts** across regions for identical data snapshots/versions.
2. Each wrapped DEK has an existing actual KEK ref permitted to unwrap per policy.
3. Key states/aliases/cryptoperiods have not drifted past acceptable tolerances.
4. No new wraps/signs occur using keys past their protection period.
5. KMS grants in B match exact key scopes without expanding off-plan.
6. Public verification keys and trust manifests carry valid versions.
7. Backups/DR can restore representative sample objects in every region.
8. Halted migrations or orphan target keys are detected.
9. Key versions retained for retention/legal holds are clearly marked.
10. No leftover temporary credentials or grants remain after jobs finish.

## 17. Security Testing and Negative Failure Cases

| Test | Expected result |
| --- | --- |
| Copy `wrappedDEK-A` to B having only independent `KEK-B` | Unwrap fails; no fallback to plaintext. |
| Target region not in allowlist | Rejected prior to KMS operations. |
| Source key version mismatches inventory | Rejected/reconciled; never use mutable aliases. |
| Destination public wrapping key tampered | Certificate/trust/provenance validation fails. |
| Missing independent approval | Rejected. |
| Provider lacks cross-region protected transfer | Mode rejected; never raw-export KEK. |
| KMS B import succeeds yet registry update fails | Not published as complete; workflow idempotent/reconciled. |
| AAD tenant/object differs from expected | Decrypt/tag or policy check fails. |
| B receives old envelope with revoked key version | Anti-rollback/state policy fails. |
| B granted `Decrypt` while caller lacks object permission | Business authorization denies plaintext. |
| B's key policy not yet synchronized | New sensitive operations blocked or handled within stale-policy budget. |
| Active-active sharing DEK/colliding counter nonces | Control tests detect/block dangerous config. |
| B fails over after A used nonce N | B never reuses N under the same DEK. |
| Old KEK disabled while cold backups still use it | Restore drill catches dependency before destruction. |
| Signing key v2 has not reached verifier B | Signer switches only once publish-before-use completes. |
| KMS A compromised while B holds material replica | Incident assesses cross-region blast radius. |
| KMS A outage under remote access model | RTO/availability tests reflect actual dependency. |
| Regional operator offboarding | IAM grants, HSM tokens, and credentials revoked across all regions. |
| Rewrap succeeds yet payload ciphertext corrupted | End-to-end AEAD/restore tests detect it. |
| Completed migration request replayed | Idempotency/change revision prevents duplicate distribution. |

**Never evaluate distribution success solely by "API returned 200 OK".** Verify **accurate decryption, data integrity, scoped permissions, consistent version states, and recoverability when the source is offline**.

## 18. Real-World Scenario: Two-Region Invoice Platform

Suppose the invoice service in Region A uses:

- **Dedicated AES-256-GCM DEK per invoice**.
- **KEK-A** in KMS-A, non-exportable per policy.
- Data ciphertext and `wrappedDEK-A` stored in object storage.
- **Region B** must recover independently if A is lost, while policy requires a **separate KEK-B**.

### 18.1. Implementation Approach

**Phase 1 — Preparation**

- Security/Key Owner confirm B is an approved destination, replicable data types, and RTO/RPO.
- CO creates **KEK-B** with exact key purpose and cryptoperiod, granting a narrow migration role.
- Design a **protected DEK rewrap path** supported by the provider or vetted protocol.
- Initialize an authoritative manifest/registry by object ID, source/target key references, and revisions.

**Phase 2 — Migration**

- Replicate ciphertext, data nonce/tag, and stable metadata.
- For each `wrappedDEK-A`, run the approved workflow to generate **`wrappedDEK-B`** under `KEK-B`.
- Bind target tenant/object/version/KEK ref in wrap context without altering **data AAD** while payload is unchanged.
- Publish envelope B and registry state transactionally/idempotently.
- Verify random/sample or full restores per required assurance level.

**Phase 3 — Failover Readiness**

- Test decryption in B **while KMS-A is unreachable**.
- Workload B uses exact IAM/tenant authz and key references in B.
- Once B promotes to writer, generate a **fresh per-invoice DEK** to avoid uncontrolled shared nonce state.
- B allows new writes only when policies, grants, and crypto profiles carry valid revisions.
- Trust keys, certificates, JWT verifiers, and audits are updated as well.

**Phase 4 — Rotation/Retirement**

- `KEK-A` and `KEK-B` follow independent rotation schedules per policy.
- Never destroy `KEK-A` solely because B holds a data copy; check backups and any wrapped DEKs still depending on A.
- Deleting old KEKs requires dual approval, legal hold review, and destruction evidence.

### 18.2. Why Not Copy `KEK-A` Directly to B?

Perhaps `KEK-A` is **non-exportable**, or policy requires isolating blast radius, IAM, and key residency. Copying plaintext `KEK-A` weakens the source and can violate HSM/module security policies.

### 18.3. When to Consider a Managed Replica Instead of a Separate KEK?

If the provider supports the exact **algorithm, key type, key material relationship, regions, IAM/rotation semantics, and residency**, a managed replica can reduce rewrap complexity and improve availability. Yet know **which attributes synchronize, which stay region-managed, and the risk of shared-material compromise**. Never pick a managed replica on feature name alone.

## 19. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Replicating ciphertext and claiming B can read. | Lacks matching KEK/unwrap path. | Test restore/decrypt in B independently. |
| Copying raw KEKs/private keys over file shares. | Widens key exposure risk and breaks policy. | Managed replicas/secure transfer/KMS-HSM per capability. |
| Treating mTLS as sufficient for all key transfers. | Fails to check permissions, endpoints, or data post-arrival. | IAM, wrapping, provenance, auditing, storage policy. |
| Assuming KMS `ReEncrypt` always works cross-account/cross-region. | Migration built on nonexistent capability. | Verify API/provider and use approved paths. |
| Sharing one unscoped HMAC secret across all regions. | One compromised region can spoof others. | Separate secrets/purposes and authentication. |
| Distributing private signing keys to verifiers. | Elevates forged-signature risk. | Distribute only public keys/trust. |
| Trusting public keys from self-asserted token/JWKS URLs. | Key substitution. | Trusted issuers/configuration and algorithm allowlists. |
| Using mutable aliases as historical key IDs. | Wrong unwrap after rotation. | Store actual key ID/version. |
| Sharing one DEK in active-active with per-region nonce counter starting at 0. | AES-GCM nonce reuse. | Dedicated DEKs or provably unique nonce allocation. |
| B keeps wrapping with a revoked key due to lag. | New protection under invalid key. | State synchronization and fail-closed per policy. |
| Syncing key material while forgetting IAM/key policies. | Unexpectedly broad or narrow permissions in B. | Check effective permissions in each region. |
| Assuming valid tag/AAD stops rollback. | Valid old envelopes/key policies can still replay. | Trusted monotonic versions/state. |
| Rewrapping DEK and claiming DEK was rotated. | Misjudges key exposure. | Distinguish rewrap vs. payload re-encryption. |
| Rotating only alias after KEK compromise. | Old wrapped DEKs remain exploitable. | Incident scope and re-encryption assessment. |
| Destroying source KEK while cold backups remain. | Historical data becomes undecryptable. | Dependency inventory and DR drills. |
| Protecting keys per region while processing plaintext across borders unreviewed. | Flawed residency assessment. | Evaluate both key and data processing boundaries. |
| Importing into HSM without provenance. | Unknown key origin/owner post-transfer. | Audits, ceremonies, and verified manifests. |
| Two "independent" accounts managed by one individual. | Dual control on paper only. | Identity governance and approver separation. |
| No idempotency on migration. | Retries create extra records/keys or conflicting states. | Migration IDs, CAS, reconciliation. |
| Testing only while A stays online. | DR fails when primary actually drops. | Rehearse B independently and check RTO/RPO. |
| Disabling old keys unaware the API blocks unwrap too. | Outages and lost backup readability. | Check provider semantics before state changes. |
| Logging DEKs/KEKs to reconcile copies. | Secrets leak via telemetry. | Key IDs, public evidence, and provider operations. |

## 20. Cross-Region Key Distribution Implementation Checklist

1. **Asset classification:** data, wrapped DEK, KEK, private key, public key, or key reference?
2. **Purpose:** does target region need decrypt, encrypt, sign, verify, store-only, or DR?
3. **Allowed regions:** are there approvals for data/key residency and owner/tenant scopes?
4. **Key origin:** where was it generated/imported/derived; provider algorithms and exportability?
5. **Model:** managed replica, independent KEK + rewrap, remote KMS, or public-only distribution?
6. **Capabilities:** does the provider support the exact transfer mechanism, key type, regions, and versions?
7. **Secret protection:** are raw KEKs/private keys kept non-exportable, out of uncontrolled files/logs?
8. **Transport:** mTLS/workload identity, destination key trust, anti-replay, and auditing?
9. **IAM:** are key admins, migration bridges, crypto users, and auditors separated?
10. **Approvals:** do imports/replicas/destructive migrations have dual control/quorum when required?
11. **Envelope:** data ciphertext/tag, wrapped DEK, algorithm, actual KEK ref/version complete?
12. **AAD:** immutable data AAD; wrap AAD holds destination/key context with canonicalization?
13. **Integrity:** verify exact key/tenant/object/version and provenance from trusted registry?
14. **Anti-rollback:** policies, public-key trust, and active key versions protected from replay during lag in B?
15. **Consistency:** version/alias states have sync workflows, conflict resolution, and fail closed?
16. **Nonces:** if active-active, prevent colliding DEK/nonce pairs across all writers?
17. **Cryptoperiod:** origination period separated from historical decrypt/verify?
18. **Rotation:** regional rollout, rewrap/migration, and blocking old key usage at enforcement points?
19. **Availability:** can B run independently of A within required RTO/RPO?
20. **Backups:** which KEKs do cold backups still need; are manifests and restore drills ready?
21. **Revocation:** revoked permissions/keys enforced across all regions within defined bounds?
22. **Logging:** log operation refs, actors, approvals, policies/versions, never raw keys?
23. **Incidents:** strategy if one region/KEK/DEK is compromised, assessing blast radius?
24. **Destruction:** destroy source keys only when zero dependencies, retention/legal holds, and approvals remain?
25. **Testing:** negative tests for wrong keys, wrong regions, stale policies, split-brain, KMS outages, and rollback?

## 21. Self-Check Questions

1. Does "cross-region key distribution" mean copying the same private key to every region? Why or why not?
2. What is the difference between **replicating ciphertext**, **replicating key material**, **rewrapping DEKs**, and **remote KMS usage**?
3. When `KEK-A` and `KEK-B` hold different material, can B directly unwrap `wrappedDEK-A`?
4. Which provider attributes must be verified before using a managed multi-region key?
5. Why might copying an encrypted keystore over TLS still fail non-exportability or residency requirements?
6. Why distribute **public verification keys** rather than private signing keys to verifiers?
7. What risk can a tampered public JWKS cause, even though public keys are not secrets?
8. How does distributing an HMAC secret across two regions affect attributing who created a MAC?
9. Why should data AAD avoid binding `targetKekRef` if the design wants rewrap without changing payloads?
10. What does KMS encryption context help with, and does it replace business authorization?
11. How do you prove a destination wrapping public key genuinely belongs to an HSM in Region B?
12. If an HSM marks a private key non-exportable, should memory dumps/keystore exports be used to move it?
13. Why are data residency, key residency, and where plaintext is processed separate questions?
14. Why can `DisableKey` render historical backup data undecryptable?
15. In active-active, why is sharing a DEK across regions with nonce counters starting at 0 dangerous?
16. Why does changing the KEK not remediate a previously exposed DEK?
17. If a key version is revoked in A while B has not received the event yet, which policy parameters govern handling?
18. Which metadata/permissions beyond ciphertext must be considered in key distribution RPO/RTO?
19. What checks does the Java 17 policy gate illustrate, and why does `true` not prove material reached Region B?
20. On providers lacking protected cross-region rewrap, which alternative strategies can be considered?
21. Why does a migration require idempotency, inventory revisions, and atomic publishing?
22. What evidence helps audit KEK/DEK transfers without logging raw secrets?
23. When A is completely lost, what DR test is more valuable than checking "backup files exist in B"?
24. If a shared-material replica in B is compromised, can A still be considered fully independent for key confidentiality?
25. How would you design a distribution plan for three key types—**invoice AES DEK**, **JWT signing key**, and **webhook HMAC secret**—to minimize blast radius?

**Remember:** **Cross-region key distribution means redesigning key usage and protection boundaries, not just copying bytes from A to B.** With envelope encryption, you can **replicate ciphertext and wrapped DEKs**, then **rewrap DEKs under the destination's dedicated KEK** if a protected transfer mechanism exists; or use managed key replicas/remote crypto operations where appropriate and provider-supported. Verify **data/key residency, IAM, provenance, AAD/key IDs, nonce uniqueness, policy consistency, rotation, revocation, auditing, and DR**. A backup region truly serves as DR only when it can **decrypt authorized data while the source is down**, without exposing secrets or allowing old keys to be abused off-policy.
