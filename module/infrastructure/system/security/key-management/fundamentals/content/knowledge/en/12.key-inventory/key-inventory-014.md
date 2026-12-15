# Inventory Completeness — Evaluating the Completeness of Cryptographic Key Inventories

> **Chapter:** Key inventory  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from creation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **inventory completeness** is and distinguish it from *accuracy*, *freshness*, and *compliance* of a key catalog.
2. Define **inventory scope** and **independent discovery sources** across KMS/HSM, PKI, keystores, applications, devices, CI/CD, and secret management systems.
3. Design an **inventory schema** supporting full lifecycle traceability: which key, whose key, for what purpose, stored where, in what state, and protecting which data/keys.
4. Distinguish **logical key, concrete key resource, key material version, alias, certificate, key pair, DEK, KEK, and ephemeral/session key** to avoid gaps or double-counting.
5. Build **reconciliation** workflows catching orphan keys, ownerless keys, dangling references, shadow keys, state drift, undeclared dependencies, and unevidenced records.
6. Compute and interpret **population coverage, metadata completeness, dependency coverage, freshness, attestation, and exception backlog** metrics while avoiding self-referential denominators.
7. Apply **SQL, JSON, Java** examples and workflow diagrams to build automated checks without exposing key material.
8. Plan inventory-completeness improvements ahead of **rotation, rewrap, revocation, cryptographic erasure, backup/DR, and incident response**.

## 2. What Is Inventory Completeness?

A **key inventory** is a governed catalog of cryptographic key assets within an organization's management scope. **Inventory completeness** measures how thoroughly that catalog **covers the target key population and captures required attributes** to make safe lifecycle decisions.

An inventory "with 3,000 rows" is not automatically complete. If 200 HSM keys go undiscovered, historical key versions are missing, or nobody knows which DEKs sit under a KEK slated for deletion, row count alone solves no risk.

At minimum, separate two questions:

- **Population completeness — Are all objects present?** Has every key inside the **defined scope** been discovered, registered, or linked to a valid governance record?
- **Record completeness — Is governance data complete?** For each asset, are **required fields per key type and risk tier** populated, verified, and maintained?

Example:

```text
Application-declared list:
    1. KEK-A
    2. SigningKey-B
    3. TLSKey-C

Independent reconciliation result:
    KMS holds KEK-A, KEK-D
    HSM holds SigningKey-B, SigningKey-E
    PKI holds TLSKey-C and TLSKey-F
    Storage retains wrapped DEKs pointing to KEK-Old

The initial 3-key list is NOT representative of reality.
```

Computing populated-field percentages across only the first three rows might report **100% metadata completeness** while **missing four critical assets and dependencies**.

### 2.1. Related Yet Distinct Properties

| Property | Question | Example Failure |
| --- | --- | --- |
| **Completeness** | Are all governed keys and required fields present? | Missing HSM keys or blank owner |
| **Accuracy** | Do recorded values match live reality? | Owner left the team yet old name remains |
| **Freshness** | Was data updated/reconciled recently enough? | `enabled` status captured last year |
| **Consistency** | Do sources agree on ID, version, owner, and state? | KMS says disabled while inventory says active |
| **Traceability** | Can you trace origin, approvers, changes, and dependencies? | Unknown which API supplied the record |
| **Compliance** | Does it satisfy applicable policies and standards? | Complete fields yet using banned algorithm |

A record can have **all fields filled yet hold stale or wrong values**. Conversely, an accurate key ID/algorithm missing an owner and revocation plan still fails **record completeness**.

### 2.2. One Source Never Proves Absolute Completeness

If you ingest keys from a single KMS API and divide by **that same count of ingested keys**, coverage always reads 100%—even while a team keeps PKCS#12 files or hardcoded secrets outside KMS.

**Principle:** define scope clearly and combine **multiple relatively independent observation sources** to expose blind spots. Inventory completeness is **an evidenced assertion bounded by explicit scope limits**, never a mathematical guarantee that "zero hidden keys exist anywhere."

## 3. Defining the Target Key Population

Before measuring coverage, define **objects** and **boundaries**.

### 3.1. Scoping Questions

- Which **business units, products, tenants, cloud accounts/subscriptions/projects, regions, and environments** fall in scope?
- Which KMSes, HSMs, secret managers, PKIs, keystores, and devices are governed?
- Which **partner- or customer-managed keys** does the application rely on?
- Are **disabled/retired key versions**, backup-reading keys, public verification keys, and trust anchors included?
- Are **automatically generated per-object DEKs**, short-lived session keys, and TLS ephemeral keys tracked?
- Are **peppers, PSKs, API signing secrets**, and protocol secrets included alongside formal key material?
- Do you track records at the **logical key family**, **key resource**, **version**, or multi-tier level?
- Who approves scope exceptions and ownership inheritance?

**Never drop a key from scope simply because it is hard to discover or non-exportable.** Where automated per-key discovery is infeasible, establish appropriate governance controls and explicitly report the **coverage limitation**.

### 3.2. Tiered Modeling Prevents Double-Counting

A single system often spans multiple tiers:

```mermaid
flowchart TD
    A["Key family: billing-data-keys<br/>Owner + policy + scope"] --> B["KMS KEK resource"]
    B --> C["KEK version v1 — decrypt-only"]
    B --> D["KEK version v2 — enabled"]
    A --> E["DEKs generated per object / data class"]
    E --> F["Object X: wrapped DEK + key reference"]
    E --> G["Object Y: wrapped DEK + key reference"]
    D -. "protects DEK" .-> F
    D -. "protects DEK" .-> G
```

Multiple entities coexist:

1. **Logical key family:** governance record capturing purpose, owner, and policy.
2. **Provider key resource:** stable-ID key resource inside KMS/HSM.
3. **Key material version:** concrete material generation executing wrap/unwrap, encrypt/decrypt, or sign/verify.
4. **Alias:** mutable friendly name—not necessarily a physical key.
5. **Data dependency/reference:** ciphertext or wrapped DEK referencing a key or version.
6. **Derived/ephemeral key population:** governed via policies and aggregate telemetry rather than manual per-key rows.

**Never add key families, key resources, versions, and aliases into one unsegmented "key count"** without stating exact counting units.

### 3.3. Key Inventory Is Not a Repository of Key Bytes

Inventory should store:

- **Key IDs, handles, or public fingerprints** needed to locate the asset.
- Owner, custodian, purpose, algorithm, lifecycle state, policy, dependencies.
- Discovery provenance and evidence.

Inventory **must never store** raw DEKs/KEKs, private keys, HSM master secrets, seeds, peppers, PSKs, passwords, or key-material backups.

Public keys or certificates may live in a trust directory, while inventory needs only **trusted references and fingerprints**—never forcing raw private/secret material into the inventory database.

## 4. Asset Taxonomy to Eliminate Blind Spots

| Group | Examples | Common Blind Spots | Appropriate Governance |
| --- | --- | --- | --- |
| **DEK** | AES keys for files, tables, or tenants | Millions of DEKs inside object metadata | Key family/policy + dependency records + wrapped DEK refs |
| **KEK / master key** | KMS key wrapping DEKs | Legacy versions, repointed aliases | Provider key ID, versions, usage, and grants |
| **Signing key** | JWT/JWS, release signing, e-invoices | Retired keys still needed for verification | Private key lifecycle + public key/retention |
| **TLS/mTLS private key** | Services, gateways, meshes, IoT | Outside KMS, inside keystores or sidecars | PKI discovery, cert/key refs, workload mapping |
| **CA / trust anchor** | Root/intermediate CAs | Rarely "used" like operational keys | PKI inventory and trust distribution |
| **HMAC / PSK** | Webhook MACs, service PSKs | Buried in secret managers/env/configs | Secret references and purpose; never extract plaintext |
| **Pepper** | Auxiliary secret for password verifiers | Lives only in Auth service outside standard KMS | Register secret ownership, version, DR, rotation |
| **BYOK / CMEK / HYOK** | Customer-controlled keys | Vendor lacks custody of raw key material | External dependency, owner contacts, availability policy |
| **HSM-resident key** | Non-exportable private keys/KEKs | Invisible to general cloud KMS APIs | HSM partitions/slots, object labels, key handles |
| **Legacy / offline key** | Backup media, PFX/P12, smart cards | No realtime API | Asset attestation and device/process inventories |
| **Session / ephemeral key** | TLS 1.3 ECDHE, HPKE ephemeral | Created/destroyed continuously at runtime | Inventory **mechanisms/policies/owners**, not individual secrets |
| **Test / CI/CD key** | Test release signing, staging TLS | Leaking to prod or misused across scope | Govern non-prod scope, policies, and isolation too |

### 4.1. Should Public Keys Be Inventoried?

Yes, whenever **authenticity, versioning, or trust** of a public key affects security:

- Public keys **verifying JWTs/signatures** and retained for historical evidence.
- Public keys used for DEK **key transport**, where swapping an attacker's key exposes DEKs.
- Trust anchors/CA keys validating certificates.
- Partner signing keys managed outside the organization.

Being non-secret **does not exempt public keys from governance**, though records can be lighter since secret export is not an issue.

### 4.2. Must Every Ephemeral Key Be Inventoried Individually?

Normally **no**. Ephemeral/session keys are fleeting and massive in volume, and recording each secret heightens exposure risks.

Instead, inventory:

- **Protocols/providers** generating keys (TLS, HPKE, KEM, DRBG).
- **Service owners**, algorithm/key-size policies, key rotation/rekey rules.
- Non-sensitive telemetry: session counts, handshake failures, algorithm usage.
- Key-schedule design, hardening, and incident runbooks.

**Measure completeness at the right level of abstraction.** Never demand logging every TLS traffic secret just to claim "100% inventory."

## 5. Six Dimensions of Completeness

A credible inventory program separates at least six dimensions:

1. **Population coverage:** are all in-scope key resources/versions discovered and registered?
2. **Metadata completeness:** are all required fields populated per risk tier and key kind?
3. **Relationship completeness:** do we know which assets/data each key protects and which services use it?
4. **Ownership completeness:** are valid accountable owners, backups/escalations, and custodians assigned?
5. **Lifecycle completeness:** are state, cryptoperiod, rotation, retention, and DR documented?
6. **Evidence and freshness:** are sources, verification timestamps, and owner attestations current?

### 5.1. Required Metadata Must Be Conditional

Avoid forcing one rigid form onto every key type. For example:

- **RSA signing key:** needs key usage, public verification key/fingerprint, algorithm/profile, identity, signing authority, cert/key retention.
- **Symmetric KEK:** needs wrapping scope, key versions, KMS grants, dependent DEKs, rewrap/re-encrypt policies.
- **Per-object DEK:** needs wrapped DEK metadata, encryption algorithm, nonce/tag/AAD schema, and KEK reference; ownership may inherit from the data asset.
- **Public trust anchor:** needs trust domain, distribution, validity, chain/owner; omit nonsensical fields like "private key export policy."
- **Ephemeral session keys:** governed via **protocol/implementation records** rather than per-session entries.

Build a **required-fields matrix** keyed by `keyKind × riskTier × lifecycleState`.

### 5.2. Gaps Masked by Pretty Numbers

| Context | Reported Metric | What Is Actually Missing |
| --- | --- | --- |
| Pulled only KMS account A | 100% records have owners | Missed HSM B and secret manager C |
| Every resource has an alias | "100% keys named" | Aliases hide historical key versions |
| Filled `owner=platform` everywhere | 100% owner coverage | Lacks real accountable owners and approvals |
| Every row has `lastUsedAt` | 100% lifecycle metadata | Unknown which backups/dependencies still rely on keys |
| Used inventory row count as denominator | 100% inventory completeness | Fails to count undiscovered keys |
| Omitted per-file DEKs | "Missing millions of keys" | May already be properly governed via policy and object metadata |

**Never game metrics by shrinking scope or inventing placeholder values.** Always disclose scope, collection methodology, and blind spots.

## 6. Sources for Key Discovery

Reliable inventories synthesize signals across multiple systems, each revealing **part of the truth**:

| Source | What It Reveals | Limitations |
| --- | --- | --- |
| **KMS APIs** | Key IDs, aliases, versions, states, policies, tags | Blind to app-local secrets or external keys |
| **HSM inventory** | Key handles, partitions/slots, attributes, usage policies | Non-exportable; inspection varies by device |
| **PKI/CA & cert stores** | Certificates, serials, subjects/SANs, public fingerprints | Not every private key has a CA cert |
| **Secret manager** | Secret references, versions, access policies, tags | Secret names do not prove cryptographic key content |
| **Cloud IAM & audits** | Actors, grants, usage events, policy edits | "Last used" misses dormant dependencies |
| **IaC & deploy manifests** | Declared key resources, expected owners, bindings | Misses manual tweaks and shadow keys |
| **CMDB / data catalog** | App/data owners and sensitivity tiers | Can lag behind newly deployed resources |
| **Storage / DB metadata** | Wrapped DEK refs, encryption key IDs, file/blob lineage | Sees only indexed/scanned stores |
| **CI/CD signing infra** | Release signing key IDs, provenance/cert refs | May miss runner-local or offline signers |
| **Device / endpoint inventory** | TPMs/smart cards, keystores, IoT certs | Offline devices require attestation or periodic checks |
| **Owner attestation** | Intended usage, dependencies, accountability | Self-reported data can be stale or wrong |
| **Incident / exception records** | Risky keys, bypasses, open incidents | Covers only flagged exceptions, not total population |

### 6.1. Discovering Without Exporting Key Material

Connectors should rely strictly on **metadata read-only** privileges: listing/describing keys, listing versions, reading policies/tags, and pulling audit metadata where permitted.

Never require:

- Exporting private keys "to prove they exist."
- Decrypting every wrapped DEK just to hash it.
- Dumping secret manager values into inventory CSVs.
- Scanning process memory for traffic secrets.
- Publishing plaintext DEKs onto sync event buses.

**Inventory is a control and reference plane, never a second vault of keys.**

### 6.2. Code Discovery Is Not Sole Proof

Static scans can spot calls like `KeyGenerator.getInstance("AES")`, `SecretKeySpec`, keystore paths, `PrivateKey`, or `SIGNING_KEY` env vars. Yet code search can:

- Miss runtime-generated secrets, external modules, or vendor libraries.
- Trigger false positives in test/sample code.
- Not know whether a key is actually deployed in production.
- Not reveal which historical data still depends on a key reference.

Treat code/IaC scans as **supplementary signals** to open findings—never as a finished inventory.

## 7. Normalization and Identification to Prevent Double-Counting

### 7.1. Composite Canonical Identity

A bare `key-id=123` is rarely globally unique across an enterprise. Namespace fully:

```text
inventoryIdentity =
    organization
  + environment
  + provider
  + account/project/subscription
  + region/partition/tenant
  + providerResourceId
  + keyMaterialVersion (if exposed)
```

This is a **logical identity model**, not a mandated raw concatenated string. Normalize per each provider's ID/alias/version contract without discarding fidelity.

### 7.2. Alias, Key ID, and Version Are Three Distinct Layers

Example:

```text
Alias: payments-signing-prod
  -> signing-key-resource-42
       -> version 1 (verify-only)
       -> version 2 (active sign)
       -> version 3 (pending activation)
```

Crawling only aliases misses:

- Version 1 still verifying issued documents.
- Version 3 staged but not yet active.
- Unaliased keys still protecting older ciphertexts.

When deduplicating, **never delete records** solely because they share an alias name. Verify provider ID, material version, state, and source.

### 7.3. Public-Key Fingerprints Cannot Replace Key IDs Everywhere

Public-key fingerprints help identify key material, yet:

- Two distinct certificates can wrap the exact same public key.
- Identical key material can live across multiple trust domains with separate policies.
- Symmetric keys must never be exported just to compute fingerprints.
- Fingerprints never replace owner, purpose, tenant, and lifecycle state.

Model **material identity** and **resource/policy identity** distinctly where needed.

## 8. Inventory Schema Supporting Completeness

A governance record typically covers:

| Group | Suggested Fields | Why Needed? |
| --- | --- | --- |
| **Identity** | `inventoryId`, `providerKeyId`, `keyVersion` | Pin exact resource and version |
| **Classification** | `keyKind`, `algorithm`, `strength`, `purpose` | Drive required-field policy |
| **Ownership** | `ownerTeamId`, `backupOwnerId`, `custodianId` | Accountability and escalation |
| **Scope** | `environment`, `tenantScope`, `region`, `dataClassification` | Prevent environment/tenant mix-ups |
| **Location** | `provider`, `accountRef`, `keyHandleRef` | Pin custody and operational location |
| **State** | `lifecycleState`, `allowedOperations`, `cryptoperiod` | Govern rotation, decrypt-only, revocation |
| **Dependencies** | `dataAssetRefs`, `wrappedKeyRefs`, `serviceRefs` | Assess blast radius and DR |
| **Assurance** | `protectionBoundary`, `exportability`, `policyRef` | Verify real controls over labels |
| **Evidence** | `sourceId`, `observedAt`, `verifiedAt`, `attestationRef` | Measure freshness and confidence |
| **Operations** | `rotationDueAt`, `restoreRunbookRef`, `lastRestoreTestAt` | Sustain lifecycle operations |
| **Exceptions** | `exceptionRef`, `exceptionExpiresAt`, `findingRefs` | Surface governed gaps transparently |

Required fields must **depend on key kind**. Public verification keys have no meaningful `privateKeyExportability`; ephemeral key families need no per-session `keyVersion`.

### 8.1. Example JSON Record with Provenance and Evidence

```json
{
  "inventoryId": "k-inv-2026-0142",
  "keyKind": "SYMMETRIC_KEK",
  "provider": "managed-kms",
  "accountRef": "org-prod-security",
  "region": "region-a",
  "providerKeyId": "kms://region-a/keys/invoice-kek-3",
  "keyVersion": "v3",
  "environment": "production",
  "purpose": "wrap-dek",
  "ownerTeamId": "billing-platform",
  "backupOwnerTeamId": "security-operations",
  "custodianTeamId": "kms-platform",
  "tenantScope": "billing-tenants",
  "dataClassification": "confidential",
  "algorithm": "AES-256",
  "lifecycleState": "ENABLED",
  "newUsageAllowed": true,
  "dependentDataAssetRefs": ["invoice-archive"],
  "sourceEvidence": [
    {"source": "kms-api", "observedAt": "2026-11-27T09:00:00Z"},
    {"source": "iac-registry", "observedAt": "2026-11-27T09:10:00Z"}
  ],
  "lastOwnerAttestedAt": "2026-10-10T08:00:00Z",
  "rotationPolicyRef": "policy/key-rotation-billing",
  "restoreRunbookRef": "runbook/invoices-restore",
  "inventorySchemaVersion": 2
}
```

**This is fictitious learning data**, not a live vendor KMS schema/API. Dates and IDs impose no universal conventions.

Never treat `dependentDataAssetRefs` in JSON as proof all ciphertexts are listed. **Reconcile independently** against DB/object metadata and backups.

### 8.2. Sensitive Fields Excluded from Inventory

```text
NEVER store:
  rawKeyBytes
  plaintextDEK
  privateKeyPem
  hsmMasterSecret
  passwordOrPepper
  seedOrDRBGState
  unencryptedPSK
  recoverySecretShares
  fullSecretManagerValue
```

Encrypting the inventory database at rest **never justifies** copying secret keys into it. Keep strictly **references, attributes, and evidence**.

## 9. Relationship Completeness: Keys Need Dependencies Too

A key record with a valid owner and state yet missing its protected assets leaves massive blind spots during rotation, destruction, and DR.

### 9.1. Essential Traversable Relationships

```mermaid
flowchart TD
    K["KEK resource/version"] --> W["Wrapped DEK references"]
    W --> O["Encrypted objects/files"]
    O --> D["Data classification + data owner"]
    K --> S["Apps/workloads calling wrap/unwrap"]
    K --> P["KMS IAM grants and policies"]
    K --> B["Backup + DR dependencies"]
    K --> A["Accountable key owner"]
    K --> T["Cryptoperiod/rotation/retention"]
```

Critical queries:

- If `KEK-v1` is disabled, **which DEKs** fail to unwrap?
- Which objects still point to `KEK-v1` after the alias moved to `v2`?
- If a **private signing key** is revoked, which documents/signatures need trust or timestamp checks?
- Which tenants/data assets are exposed if a master key leaks?
- Does DR Region B hold compatible key versions for backup restores?
- Which workloads hold key permissions yet **zero valid remaining dependencies**?

### 9.2. Silently Missing Dependencies

Suppose a datastore records:

```text
objectId = invoice-1204
ciphertext = ...
wrappedDEK = ...
keyId = kms/invoice-kek-v1
```

while inventory tracks only alias `kms/invoice-kek` pointing to `v2`. Lacking version-level dependency links or clear provider version-resolution semantics, operators risk **destroying v1 prematurely**, locking legacy objects forever.

### 9.3. Relationships Are Versioned Too

Objects may be **rewrapped** so an existing DEK moves onto a new KEK while **DEK and ciphertext stay unchanged**. Dependency maps must capture:

- Active wrapped-DEK version.
- Legacy copies still sitting inside backups/snapshots within retention.
- Per-object rewrap progress and rollback status.
- Decryption exposure scope if either KEK or DEK leaked.

**Rewrap differs from re-encrypt.** If a plaintext DEK leaked, changing the wrapping KEK in the dependency graph never fixes exposure of data encrypted under that DEK.

## 10. How Discovery and Reconciliation Work

**Reconciliation** compares assets/references discovered from independent sources against the current inventory, classifying and routing discrepancies.

```mermaid
flowchart TD
    A["KMS/HSM/PKI/Secret manager"] --> N["Read-only metadata collectors"]
    B["IaC/CMDB/Data catalog"] --> N
    C["Ciphertext/DEK key references"] --> N
    D["Audits + owner attestation"] --> N
    N --> S["Normalize namespace and key identity"]
    S --> R["Reconcile against inventory + dependency graph"]
    R --> Q{"Discrepancy type?"}
    Q -->|"In source, missing in inventory"| F["UNREGISTERED_KEY"]
    Q -->|"In inventory, unseen in source"| G["UNOBSERVED_OR_STALE"]
    Q -->|"Missing field/owner"| H["METADATA_GAP"]
    Q -->|"Unmapped dependency"| I["DANGLING_KEY_REFERENCE"]
    Q -->|"State/permission conflict"| J["STATE_OR_POLICY_DRIFT"]
    F --> T["Finding + owner/custodian + due date"]
    G --> T
    H --> T
    I --> T
    J --> T
    T --> V["Verify, approve, and update evidence"]
```

### 10.1. Separate Discovery from Destructive Actions

Automated discovery spotting an ownerless key **must never automatically**:

- Delete the key.
- Disable all grants.
- Rotate without checking dependent applications.
- Export key material to verify it.
- Purge inventory rows just because a source omitted them.
- Auto-assign `owner` to the highest-volume caller.

Automation **opens findings and routes workflows**. Impactful actions like revoke/disable/delete require policies, approvals, and rollback/DR readiness.

### 10.2. Reconciliation Outcome Categories

| Outcome | Meaning | Handling |
| --- | --- | --- |
| **MATCHED_VERIFIED** | Key/resource observed and key metadata aligns | Save evidence; refresh `observedAt` |
| **UNREGISTERED_KEY** | In-scope source reports key absent from inventory | Investigate owner, purpose, permissions; onboard under control |
| **STALE_INVENTORY** | Inventory row not re-observed within expected window | Check source failures, deleted resources, or offline storage |
| **MISSING_OWNER** | Blank owner or inactive team | Assign temporary owner and locate accountable team |
| **MISSING_DEPENDENCY** | Unknown which data/workloads depend on key | Trace object metadata, CMDB, audits, restore records |
| **DANGLING_REFERENCE** | Object/wrapped DEK points to missing key | High-priority investigation for data-loss risk |
| **CONFLICTING_STATE** | Provider and inventory disagree on enabled/deleted/version | Confirm authoritative source; update with approval |
| **DUPLICATE_IDENTITY** | Two rows appear to represent the same resource/version | Normalize and verify prior to merging |
| **POLICY_DRIFT** | Grants/usage exceed approved scope | Owner/security review and remediation |
| **EXCEPTION_PENDING** | Governed by an unexpired approved exception | Track expiration, rationale, and compensating controls |

### 10.3. Data Provenance

Every observation should capture:

- `sourceId` and source type.
- Original `sourceResourceId`.
- Both **observedAt** and **collectedAt** timestamps (not always identical).
- Connector version, region/account, and scanned scope.
- Per-field verification or controlled summary evidence.
- Confidence/validation status where uncertainty exists.
- Links to change tickets/approvals and attesting reviewers.
- Error codes whenever a source API **returned incomplete results**.

Never report "zero keys" when a connector hit **`AccessDenied`, timeout, or missing account/region**. That status is **coverage unknown**, never a verified negative.

## 11. Denominator Pitfalls and Measuring Population Coverage

Let:

- \(D\): set of in-scope key identities **discovered from independent sources** within the observation window.
- \(I\): set of key identities holding valid inventory records at the chosen granularity.
- \(D \cap I\): identities both discovered and registered.

Metric:

\[
\text{Discovery-to-Inventory Coverage}
  = \frac{|D \cap I|}{|D|} \times 100\%
\]

If \(D\) contains 1,000 key identities and inventory maps 940 accurately:

\[
\text{Coverage} = \frac{940}{1000}\times100\% = 94\%.
\]

**Critical limitation:** \(D\) does not necessarily contain every key in existence. This metric proves **coverage over what current sources can observe**, not that zero shadow keys hide elsewhere.

### 11.1. Never Use the Inventory as Both Numerator and Denominator

Flawed formula:

```text
coverage = records with owner / inventory records
=> reads 100% if you just populate owners on known records
```

That measures **owner metadata coverage**, not population coverage—it stays completely blind to unregistered keys.

### 11.2. Combining Multiple Discovery Sources

Take the union of normalized sets:

\[
D = D_{\mathrm{KMS}}\cup D_{\mathrm{HSM}}\cup
D_{\mathrm{PKI}}\cup D_{\mathrm{Storage}}\cup D_{\mathrm{IaC}}
\]

Before computing counts, **deduplicate by identity at the same granularity**. Never count one key twice just because both KMS APIs and IaC registries see it.

If any source fails partial scans (missing permissions or API outage), record a **scope gap** and never publish a 100% org-wide score from remaining healthy sources.

### 11.3. Complementary Metrics

**Unregistered key count:**

\[
U = |D \setminus I|
\]

**Unobserved inventory count:**

\[
S = |I \setminus D|
\]

The set \(I\setminus D\) **does not mean deleted keys**. It includes offline keys, un-crawled regions, retired keys kept for verify/restore, or connector failures.

**Never auto-delete** entries in \(I\setminus D\); verify lifecycle/retention and evidence first.

## 12. Measuring Metadata Completeness and Freshness

### 12.1. Required Fields Depend on Key Type

Let \(R(k)\) denote the required field set for key \(k\), determined by **key kind, risk tier, and lifecycle state**.

A per-record completeness score:

\[
C(k) =
\frac{\#\{\text{valid populated required fields}\}}
{\#R(k)} \times 100\%
\]

Avoid deceptive loopholes:

- `owner=unknown` is **not a valid owner**.
- Overdue `lastReviewedAt` **fails** freshness.
- `dataAssets=[]` is suspect if audit logs show active `Decrypt` events or wrapped DEK references.
- `algorithm=RSA` falls short if policy requires explicit **scheme, size, and usage**.
- A `keyId` string that cannot resolve against a provider is unverified.

Enforce **hard gates** on critical fields rather than letting averages hide gaps—e.g., a production KEK missing an owner or key reference **fails** even if 95% of secondary fields exist.

### 12.2. Freshness Is an Independent Metric

A record populated completely six months ago can be stale after rotations or IAM updates.

Track separately:

```text
observedAt: when provider API returned current data
verifiedAt: when record was reconciled/verified
ownerAttestedAt: when owner confirmed purpose, scope, and dependencies
lastAccessReviewedAt: when grants/usage were reviewed
```

**Never equate `updatedAt` with `verifiedAt`.** Reformatting JSON or editing a label updates timestamps without verifying live key state.

### 12.3. Risk-Based Review Cadences

A production release-signing key, root CA, or sensitive KEK requires tighter attestation/monitoring cadences than a low-risk public verification key.

Define per policy:

- Maximum age since last discovery/reconciliation.
- Maximum age since last owner/access review.
- Remediation SLAs per finding severity.
- Restore/retirement test cadence for legacy keys.
- Drift-check cadence and realtime event ingestion where supported.

Never treat arbitrary numbers like `30 days` or `90 days` as **universal security standards**. Anchor intervals in documented risk assessments and approved policies.

## 13. Example Dashboard: Don't Let One KPI Mask Risk

Suppose discovery finds 1,200 key identities across monitored sources; 1,140 match inventory records; 1,100 carry valid owners; 960 meet dependency-mapping policy; 1,010 hold fresh evidence. (All numbers are **illustrative**.)

| Metric | Calculation | Illustrative Value |
| --- | --- | --- |
| Discovery-to-inventory coverage | 1,140 / 1,200 | **95.0%** |
| Owner coverage across discovered population | 1,100 / 1,200 | **91.7%** |
| Dependency coverage across discovered population | 960 / 1,200 | **80.0%** |
| Freshness coverage across discovered population | 1,010 / 1,200 | **84.2%** |
| Unregistered key identities | 1,200 − 1,140 | **60** |

**Never** average these percentages into a single "88% security score." Dimensions carry **unequal criticality**, overlap, and enforce hard gates.

### 13.1. Segmenting Sharpens Priority

Slice metrics by:

- Production vs. non-production.
- Symmetric KEK / DEK / private signing / public verify / TLS / PSK.
- Root/master/CA and high-blast-radius keys.
- Tenant or business domain.
- Region/account/provider and connector reliability.
- State: active, decrypt-only, verify-only, disabled, pending deletion.
- Data classification: public, internal, confidential, restricted.
- Keys missing owners, dependencies, or restore evidence.

A 95% org-wide score can **hide** 10 missing CA/private signing keys. Use **risk-based reporting** instead of one aggregate vanity score.

### 13.2. Surface "Unknown" Explicitly

If a connector fails permissions on an HSM partition, never display **0 keys** there. Report:

```text
scope: HSM partition P3
discoveryStatus: UNKNOWN_INSUFFICIENT_ACCESS
lastSuccessfulScan: <timestamp>
impact: cannot assert coverage for P3
findingOwner: platform-security
remediationDue: <policy-defined deadline>
```

**Honest coverage reporting** matters far more than an all-green dashboard.

## 14. SQL: Detecting Unregistered Keys and Missing Metadata

An inventory database can separate:

- **`key_inventory`:** approved governance records.
- **`discovered_key`:** observations from independent sources.
- **`data_key_dependency`:** ciphertext/app references to key resources/versions.
- **`source_scan`:** health and scope status per connector.

Separating these tables distinguishes **keys lacking records** from **sources that could not be inspected**.

### 14.1. Illustrative Schema

```sql
-- PostgreSQL-style SQL; not a complete production schema.
-- Stores metadata and references ONLY; NEVER store raw key material.

CREATE TABLE key_inventory (
    inventory_id       VARCHAR(128) PRIMARY KEY,
    provider           VARCHAR(64) NOT NULL,
    account_scope      VARCHAR(255) NOT NULL,
    region             VARCHAR(128) NOT NULL,
    provider_key_id    VARCHAR(512) NOT NULL,
    material_version   VARCHAR(128) NOT NULL,
    key_kind           VARCHAR(64) NOT NULL,
    purpose            VARCHAR(128),
    lifecycle_state    VARCHAR(64),
    owner_team_id      VARCHAR(128),
    custodian_team_id  VARCHAR(128),
    policy_ref         VARCHAR(512),
    last_verified_at   TIMESTAMPTZ,
    UNIQUE (provider, account_scope, region,
            provider_key_id, material_version)
);

CREATE TABLE discovered_key (
    source_id          VARCHAR(128) NOT NULL,
    provider           VARCHAR(64) NOT NULL,
    account_scope      VARCHAR(255) NOT NULL,
    region             VARCHAR(128) NOT NULL,
    provider_key_id    VARCHAR(512) NOT NULL,
    material_version   VARCHAR(128) NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_id, provider, account_scope,
                 region, provider_key_id, material_version)
);

CREATE TABLE source_scan (
    source_id          VARCHAR(128) PRIMARY KEY,
    scope_description  VARCHAR(512) NOT NULL,
    scan_status        VARCHAR(64) NOT NULL,
    last_success_at    TIMESTAMPTZ,
    last_attempt_at    TIMESTAMPTZ,
    error_code         VARCHAR(128)
);

CREATE TABLE data_key_dependency (
    object_ref         VARCHAR(512) NOT NULL,
    provider           VARCHAR(64) NOT NULL,
    account_scope      VARCHAR(255) NOT NULL,
    region             VARCHAR(128) NOT NULL,
    provider_key_id    VARCHAR(512) NOT NULL,
    material_version   VARCHAR(128) NOT NULL,
    PRIMARY KEY (object_ref, provider, account_scope,
                 region, provider_key_id, material_version)
);
```

**Limitations of this illustrative schema:**

1. `material_version` is `NOT NULL` to keep composite keys simple; providers may hide versions or manage unversioned key resources. Real systems need **explicit normalization rules**—such as a valid sentinel for unversioned resources, never using a sentinel to disguise an **unknown** version.
2. `source_scan` models one source/scope, omitting hundreds of regions, partial permission gaps, scan histories, and per-run statuses.
3. `data_key_dependency` is logical; production needs provenance, active/backup state, retention, and object versions.
4. Separate tables are often needed for key families, aliases, key usages, grants, exceptions, owner directories, attestations, and audit history.
5. Never pass arbitrary `provider_key_id` URLs directly into KMS calls without validating scope and policy.

### 14.2. Finding Observed Keys Missing from Inventory

```sql
WITH observed AS (
    SELECT DISTINCT
        provider,
        account_scope,
        region,
        provider_key_id,
        material_version
    FROM discovered_key
)
SELECT o.*
FROM observed AS o
LEFT JOIN key_inventory AS i
  ON i.provider = o.provider
 AND i.account_scope = o.account_scope
 AND i.region = o.region
 AND i.provider_key_id = o.provider_key_id
 AND i.material_version = o.material_version
WHERE i.inventory_id IS NULL;
```

This returns **`D \setminus I`** across scanned sources. Route rows to **`UNREGISTERED_KEY` findings**—never auto-delete keys or assign owners from the latest caller.

### 14.3. Finding Missing Required Owner or Policy

```sql
SELECT
    inventory_id,
    provider_key_id,
    material_version,
    key_kind,
    lifecycle_state,
    owner_team_id,
    policy_ref
FROM key_inventory
WHERE
    owner_team_id IS NULL
    OR TRIM(owner_team_id) = ''
    OR policy_ref IS NULL
    OR TRIM(policy_ref) = '';
```

This checks **presence** only, not whether the owner team remains active, the policy is valid, or an exception applies. True completeness joins against **directory/policy registries** and applies rules per key kind and risk tier.

### 14.4. Finding Wrapped DEKs Referencing Uninventoried Keys

```sql
SELECT
    d.provider,
    d.account_scope,
    d.region,
    d.provider_key_id,
    d.material_version,
    COUNT(*) AS dependent_object_count
FROM data_key_dependency AS d
LEFT JOIN key_inventory AS i
  ON i.provider = d.provider
 AND i.account_scope = d.account_scope
 AND i.region = d.region
 AND i.provider_key_id = d.provider_key_id
 AND i.material_version = d.material_version
WHERE i.inventory_id IS NULL
GROUP BY d.provider, d.account_scope, d.region,
         d.provider_key_id, d.material_version;
```

This finding is **far riskier than a missing tag**, signaling potential inability to unwrap DEKs later. Audit accounts, regions, and backups before concluding a key is gone.

### 14.5. Alerting on Incomplete Discovery Scans

```sql
SELECT
    source_id,
    scope_description,
    scan_status,
    last_success_at,
    last_attempt_at,
    error_code
FROM source_scan
WHERE scan_status <> 'SUCCESS'
   OR last_success_at IS NULL;
```

Whenever a source reports `ACCESS_DENIED` or `PARTIAL`, dashboards must show coverage for that scope as **unknown or conditional**, never 100%.

## 15. Java: Evaluating Completeness by Key Kind and Policy

This Java 17 snippet models **metadata validation rules** without generating or decrypting keys, enforcing key-kind-specific requirements and emitting explicit findings rather than fabricating defaults.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class KeyInventoryCompleteness {

    public enum KeyKind {
        SYMMETRIC_KEK, PRIVATE_SIGNING, PUBLIC_VERIFY, EPHEMERAL_FAMILY
    }

    public record KeyRecord(
            String inventoryId,
            String providerKeyId,
            String materialVersion,
            KeyKind kind,
            String ownerTeamId,
            String purpose,
            String lifecycleState,
            String policyRef,
            String dataDependencyRef,
            String trustDomain,
            Instant observedAt,
            Instant ownerAttestedAt
    ) {}

    public interface TeamDirectory {
        boolean isActive(String teamId);
    }

    public record CheckResult(
            boolean complete,
            List<String> findings
    ) {
        public CheckResult {
            findings = List.copyOf(findings);
        }
    }

    private static final Set<String> VALID_STATES =
        Set.of("ENABLED", "DECRYPT_ONLY", "VERIFY_ONLY",
               "DISABLED", "PENDING_DELETION", "DESTROYED");

    private KeyInventoryCompleteness() {}

    public static CheckResult check(
            KeyRecord record,
            TeamDirectory teams,
            Instant now,
            Duration maxEvidenceAge,
            Duration maxOwnerAttestationAge) {

        Objects.requireNonNull(record);
        Objects.requireNonNull(teams);
        Objects.requireNonNull(now);

        if (maxEvidenceAge.isNegative() || maxEvidenceAge.isZero()
                || maxOwnerAttestationAge.isNegative()
                || maxOwnerAttestationAge.isZero()) {
            throw new IllegalArgumentException("Invalid review windows");
        }

        List<String> findings = new ArrayList<>();

        requireNonBlank(record.inventoryId(), "INVENTORY_ID", findings);
        requireNonBlank(record.providerKeyId(), "PROVIDER_KEY_ID", findings);
        requireNonBlank(record.purpose(), "KEY_PURPOSE", findings);
        requireNonBlank(record.policyRef(), "POLICY_REF", findings);

        if (record.kind() == null) {
            findings.add("KEY_KIND_MISSING");
        }

        if (record.lifecycleState() == null
                || !VALID_STATES.contains(record.lifecycleState())) {
            findings.add("STATE_UNKNOWN_OR_INVALID");
        }

        if (record.ownerTeamId() == null
                || record.ownerTeamId().isBlank()
                || !teams.isActive(record.ownerTeamId())) {
            findings.add("OWNER_MISSING_OR_INACTIVE");
        }

        if (record.observedAt() == null
                || record.observedAt().isAfter(now)
                || record.observedAt().isBefore(
                       now.minus(maxEvidenceAge))) {
            findings.add("SOURCE_EVIDENCE_STALE_OR_MISSING");
        }

        if (record.ownerAttestedAt() == null
                || record.ownerAttestedAt().isAfter(now)
                || record.ownerAttestedAt().isBefore(
                       now.minus(maxOwnerAttestationAge))) {
            findings.add("OWNER_ATTESTATION_STALE_OR_MISSING");
        }

        // Illustrative conditional rules; not a full schema.
        if (record.kind() == KeyKind.SYMMETRIC_KEK) {
            requireNonBlank(
                record.materialVersion(),
                "KEK_VERSION", findings);
            requireNonBlank(
                record.dataDependencyRef(),
                "KEK_DEPENDENCY", findings);
        }

        if (record.kind() == KeyKind.PUBLIC_VERIFY) {
            requireNonBlank(
                record.trustDomain(),
                "TRUST_DOMAIN", findings);
        }

        // Ephemeral key families do not require per-session materialVersion;
        // governed via policy/provider/protocol checks elsewhere.

        return new CheckResult(findings.isEmpty(), findings);
    }

    private static void requireNonBlank(
            String value, String code, List<String> findings) {
        if (value == null || value.isBlank()) {
            findings.add(code + "_MISSING");
        }
    }
}
```

### 15.1. What the Example Models Well

- Required attributes **vary by key kind**.
- Rejects `ownerTeamId` belonging to inactive teams.
- Validates timestamps; **presence** of a date does not equal **fresh evidence**.
- Avoids forcing ephemeral key families to store per-session key versions.
- Outputs structured **finding codes** ready for remediation workflows.

### 15.2. Important Limitations

- Pure **metadata validation**—does not prove the key actually exists in KMS/HSM.
- A non-blank `dataDependencyRef` string does not prove a complete dependency graph; **reconcile against object metadata**.
- `materialVersion` depends on provider semantics; adapt rules per asset type.
- Lacks caller authentication/authorization for inventory viewers and editors.
- `TeamDirectory` must resist tampering and handle outages and caching cleanly.
- Does not replace **cryptographic policy**, key validity, certificate validation, or KMS IAM.
- `Duration` limits must load from **versioned policy**, never hardcoded as universal 30/90-day rules.
- For `DESTROYED` records, requirements shift from "live operational metadata" to **retention evidence** per explicit policy.

In production, **structural validation is only one slice** of completeness alongside population discovery, scope validation, evidence collection, and owner approvals.

## 16. Integrating Completeness into Create, Rotate, and Destroy Workflows

Inventory completeness must act as a **continuous control**, not an annual spreadsheet cleanup.

### 16.1. On Key Resource Creation

```mermaid
flowchart TD
    A["Request key creation"] --> B["Define owner, purpose, risk tier, and scope"]
    B --> C["Check policy, algorithm, key usage"]
    C --> D["Create key in approved KMS/HSM/provider"]
    D --> E["Capture key ID/version and create inventory record"]
    E --> F["Bind application/data dependencies and permissions"]
    F --> G{"Metadata + approval + source evidence valid?"}
    G -->|"No"| H["Keep pending / block new usage"]
    G -->|"Yes"| I["Enable/grant per policy and emit audit"]
```

**Avoid unrecoverable circular failures:** if KMS creates a key yet inventory write fails, enter `PENDING_REGISTRATION` with retry/reconcile automation—never silently use unregistered keys for new data.

### 16.2. On Rotation or Rewrap

Before rotating a KEK or private key:

1. Does inventory list the **key resource and every version**?
2. Are dependent **wrapped DEKs/data assets/backups** mapped?
3. Should the old key stay **decrypt-only/verify-only** across retention?
4. Who is the accountable owner and approver?
5. Have new/old readers, rollbacks, and DR replicas been tested?
6. Are references sufficient to update metadata **atomically** post-rewrap?
7. Is there proof all dependencies migrated before planning destruction?

**Rewrap** changes only DEK wrappers; **re-encrypt** mints new DEKs and rewrites payloads. Dependency-graph completeness determines whether you can prove **every object actually migrated**.

### 16.3. On Revocation or Destruction

To prevent deleting keys still in use:

```text
Deletion readiness checklist:
  [ ] Exact key resource and versions identified.
  [ ] Owner verified and formal approval recorded.
  [ ] No unintended new encrypt/sign traffic remains.
  [ ] All ciphertexts, wrapped DEKs, and backups reconciled.
  [ ] Dependent parties accept the transition milestone.
  [ ] Rewrap/re-encrypt/restore evidence exists where required.
  [ ] Retention and legal-hold obligations cleared.
  [ ] Rollback, waiting period, and recovery implications understood.
  [ ] Destroy / schedule-deletion operation captured with audit evidence.
```

**Never treat low `lastUsedAt` as sufficient proof for destruction.** Keys may sit idle for years before being called to decrypt a backup or verify a historical signature.

## 17. Completeness in Backups, Retention, and Disaster Recovery

### 17.1. Why Backups Complicate Inventorying

Older backups frequently contain:

- Ciphertexts encrypted under **legacy DEK/KEK versions**.
- Wrapped DEKs pointing to keys no longer targeted by active aliases.
- Certificates/verification keys needed to validate historical documents.
- Secrets provisioned in retired providers or regions.
- Config files embedding concrete HSM slots or key handles.

Live production inventories **fail to capture** backup dependencies without inspecting backup catalogs and retention schedules.

### 17.2. Attributes Required for Restorability

| Attribute | Rationale |
| --- | --- |
| **Backup key/resource/version** | Identify exact key needed to unwrap historical DEKs |
| **Algorithm/format version** | Ensure compatible decryption/verification code remains available |
| **DR region KMS/HSM availability** | Matching alias names do not guarantee identical key material |
| **Owner/custodian/escrow/quorum** | Know who authorizes and executes recovery |
| **Retention/legal hold** | Prevent destroying keys while data remains legally retained |
| **Restore evidence** | Prove backup + key + policy actually work end-to-end |
| **Cross-region permissions** | Ensure DR workloads hold scoped access |
| **Decommissioning path** | Establish who owns lingering keys after app shutdown |

### 17.3. Completeness and Cryptographic Erasure

Destroying a KEK renders wrapped DEKs un-unwrappable **only if** zero raw key copies, plaintext DEKs, alternate recipient wraps, or unencrypted data copies survive elsewhere.

Inventory must support answering:

> "Does any **remaining valid path** exist to access this data via keys, backups, wrappers, or copies?"

You cannot claim cryptographic erasure just by deleting an **alias** or one regional key resource. Verify all versions, replicas, backups, multi-recipient wraps, and retention bounds.

## 18. Inventory Completeness Across KMS/HSM and Multi-Platform Setups

### 18.1. Managed KMS

Sources to reconcile:

- Key resources by account/project/region.
- Material versions or rotation histories per API.
- Aliases and target mappings.
- Grants, IAM policies, and key policies.
- States (`enabled`, `disabled`, `pending deletion`, `destroyed`) per vendor semantics.
- External key stores (HYOK/BYOK) where used.
- Audit/usage events and APIs excluded from collector access.

Some managed KMSes **rotate material internally** without exposing separate version resources. Model **provider semantics faithfully** rather than fabricating version IDs from timestamps.

### 18.2. On-Premises HSMs

Combine:

- Partition/slot inventories, key handles, and attributes.
- Key ownership/quorums, backup domains, firmware/module posture.
- Offline records for intermittently connected HSMs.
- Exportability, wrap-only, sign-only, and decrypt-only flags.
- Approved operational attestations without extracting plaintext secrets.

Non-exportable HSM keys still require **accountable owners, usage scopes, and recovery plans**—never omit them because they cannot export.

### 18.3. PKI and Trust Stores

Cover both sides:

- **Private signing/TLS keys:** inside HSMs, keystores, secret stores, TPMs, sidecars, or CAs.
- **Public certificates/trust anchors:** distributed across client/server trust stores with potential multiple copies.

Expired certificates may remain needed for **historical signature verification** depending on evidence models, while untrusted anchors must be stripped from trust stores for **new connections**. Distinguish **verify historical** from **new trust**.

### 18.4. Cross-Cloud and Multi-Tenant

Never merge key IDs across clouds into one identity solely due to matching aliases. Track:

- Tenant/project/account and trust domain.
- Provider-specific handles and provenance.
- Customer-managed vs. provider-managed vs. external keys.
- Internal owners for **product dependencies**, even when customers control raw key material.
- Per-region/per-account denominators and discovery status so coverage gaps are explicit.

In BYOK/HYOK, inventories lack visibility into all customer-side key material or admin actions. Document **external dependencies**, contractual responsibilities, and availability risks without assuming provider control over customer keys.

## 19. Access Control, Governance, and Finding Remediation

### 19.1. Who Does What?

| Role | Completeness Responsibilities | Should Not Hold by Default |
| --- | --- | --- |
| **Key owner** | Confirm purpose, dependencies, policy, remediation timeline | Export/decrypt across all keys |
| **KMS/HSM custodian** | Provide metadata APIs; execute approved updates | Override owner business approvals |
| **Data/application owner** | Link ciphertexts, workflows, and retention to keys | Arbitrarily alter KMS policies |
| **Security architecture** | Define scope, required fields, risk tiers, hard gates | Bypass owner approvals |
| **IAM/platform team** | Manage scanner access, grants, drift controls | Read plaintext secrets to "count keys" |
| **SOC/incident team** | Prioritize findings impacting active incidents/abuse | Bypass audit trails during break-glass |
| **Auditor** | Validate sources, coverage, evidence, exceptions | Sensitive crypto usage privileges |

### 19.2. Every Finding Needs an Owner and Deadline

Minimum finding fields:

```text
findingId
findingType
scope / affectedKeyIdentities
severity + businessImpact
discoveryEvidenceRef
accountableOwnerTeam
assignedRemediationTeam
detectedAt / dueAt
status
exceptionRef (if applicable)
resolutionEvidenceRef
```

Never close a finding with "sent email to team." Require **evidence of corrected metadata, mappings, grants, or reconciliation results**.

### 19.3. Hard Gates and Exceptions

Certain gaps warrant blocking new usage:

- Production root/master/KEK lacking an owner.
- Restricted-data key with unknown purpose, algorithm, or tenant scope.
- New key lacking policy or provisioning evidence.
- Key used for new writes while in decrypt-only or pending-deletion state.
- Unregistered key resource requesting broad IAM grants.

However, **never auto-disable keys actively decrypting critical production data** on metadata gaps—that causes outages. Pair operation-scoped gates with escalation and remediation SLAs.

Exceptions require **approver, rationale, compensating controls, scope, expiration date, and periodic review**. Never let `exception=permanent` hide inventory debt.

## 20. Inventory Completeness During Incidents

### 20.1. Why Exact Key Lookup Must Take Minutes

When SOC spots anomalous `Decrypt` calls on a KMS key, inventory must quickly answer:

1. Who owns this key, and how do we reach owner/backup owner?
2. What are its algorithm, purpose, key usage, and state?
3. Which tenants, data assets, wrapped DEKs, and backups depend on it?
4. How many key versions and aliases are linked?
5. Which workloads hold `Decrypt/Unwrap` grants?
6. Must we rotate the KEK, rewrap DEKs, mint new DEKs, or re-encrypt?
7. Do any signing keys, CAs/trust anchors, or credentials share the scope?
8. Which replicas/regions might keep using the key post-disable?
9. What owner approvals and remediation status exist?

Missing dependencies **delay containment or drive fatal mistakes** even when key ID and owner are known.

### 20.2. Prioritizing by Blast Radius

| Finding | Typical Priority | Rationale |
| --- | --- | --- |
| Missing record for prod CA root / private signing key | High | Potential mass identity/signature forgery |
| Unmapped wrapped DEK in backups | High | Data-loss risk during restores |
| Master KEK missing owner/incident path | High | Delays coordination if leaked or damaged |
| Expired test cert with zero dependencies | Lower, verify first | Likely legitimate cleanup candidate |
| Duplicate alias across two environments | By confusion risk | Automation may select wrong environment |
| Source scan denied access to an HSM partition | High if sensitive partition | Coverage cannot be claimed |

Base priority on **actual risk**, not merely finding code—a dev-labeled gap becomes critical if that dev key signs production releases.

### 20.3. Completeness Guides Action on Compromise

- **DEK leaked:** rotate DEK and assess re-encrypt; rewrapping KEK is insufficient.
- **KEK leaked:** assess all wrapped DEKs/ciphertexts and whether DEKs were unwrapped.
- **Private signing key leaked:** replace/revoke key and update verifiers/public keys and historical checks.
- **PSK/pepper leaked:** audit all verifiers/peers, versions, and migration/reset plans.
- **Key lost/unavailable:** locate DR replicas and backup dependencies—never delete more keys to "tidy up."

Where inventory lacks versions or dependencies, **state uncertainty transparently** rather than asserting "no impact."

## 21. Case Study: 100% Dashboard Score Yet Backups Cannot Decrypt

### 21.1. Context

An e-commerce platform operates:

- **OrderService** encrypting orders with AES-GCM per-object DEKs.
- DEKs wrapped by a KMS **KEK**.
- **AuthService** signing JWTs with an HSM private key.
- **Gateway** serving TLS certs from internal PKI.
- Object-storage backups retaining ciphertexts and wrapped DEKs for years.

The initial inventory dashboard ingests only KMS, displaying **"100% keys have an owner"** and **"100% KMS keys inventoried."** During a snapshot restore test, operations fails to unwrap a DEK because the object points to **KEK-v1**, absent from the catalog.

### 21.2. Gap Analysis

**Gap A — Scope:** dashboard skipped HSM, PKI, and other keystores.

**Gap B — Versions:** tracked only alias `orders-kek-prod` pointing to `v3`, omitting `v1` lineage used by legacy backups.

**Gap C — Dependencies:** no edge connected backup objects to wrapped DEKs/KEK versions.

**Gap D — Freshness:** `lastVerifiedAt` updated on UI table edits rather than live provider checks.

**Gap E — Governance:** owner approved rotation without a restore-test gate against legacy backups.

Result: the dashboard was **truthful only for "known KMS records have owners,"** yet **dangerously misleading when read as "complete crypto inventory."**

### 21.3. Remediation Plan

```mermaid
flowchart TD
    A["Detect backup unable to unwrap DEK"] --> B["Isolate impacted objects and KEK-v1"]
    B --> C["Halt further deletions; preserve evidence"]
    C --> D["Add KMS/HSM/PKI + backup discovery"]
    D --> E["Rebuild key resource/version/dependency map"]
    E --> F["Verify historical KEK availability and grants"]
    F --> G{"Valid restore path exists?"}
    G -->|"Yes"| H["Test restores, rewrap/re-encrypt per plan"]
    G -->|"No"| I["Document unrecoverable data; incident review"]
    H --> J["Fix inventory gates, dashboards, RACI, and tests"]
    I --> J
```

### 21.4. Fixing the Metrics

Previously:

```text
KMS owner coverage = KMS records with owner / KMS records.
```

Post-remediation, report at least:

- **Discovery scope:** accounts/regions/providers scanned cleanly vs. partial/unknown.
- **Population coverage:** multi-source discovered keys and match rate in inventory.
- **Metadata completeness:** share with valid owner/purpose/policy.
- **Version coverage:** share of key resources retaining version history per retention.
- **Dependency coverage:** share of encrypted assets/backups mapped to key references.
- **Freshness:** last successful reconciliation and owner attestation.
- **Critical exceptions:** root/master/KEK/signing keys failing hard gates.

### 21.5. Verification Criteria

1. Multi-point-in-time backup restore tests pass on selected datasets.
2. Every wrapped DEK reference is **mapped or tracked under an owned finding**—never silently ignored.
3. No new production key enters service prior to governed inventory registration.
4. Ownerless/key-version findings carry assignees and SLAs.
5. HSM/PKI and other stores report explicit scan coverage.
6. Zero auto-delete paths triggered solely by alias, `lastUsedAt`, or missing rows.
7. Dashboards publish scope boundaries, unknown gaps, and confidence levels.

**Lesson:** "Inventory completeness" means **full visibility across in-scope assets and dependencies to support sound decisions**, not vanity percentages on a chart.

## 22. Implementation and Audit Checklist

| Item | Verification Question | Expected Evidence |
| --- | --- | --- |
| **Scope** | Are accounts, regions, tenants, environments, and providers listed? | Approved scope registry |
| **Key taxonomy** | Are family, resource, version, alias, DEK, and ephemeral separated? | Schema + normalization rules |
| **Independent discovery** | Are KMS/HSM/PKI/secret/storage/IaC sources integrated? | Scan outputs and connector coverage |
| **Discovery errors** | Are failed scans reported as unknown rather than zero? | Source-scan statuses and alerts |
| **Population coverage** | Is denominator drawn from deduplicated independent sources? | Reports showing `D`, `I`, `D∩I` |
| **Required fields** | Is there a matrix by key kind/risk/lifecycle? | Policy version + validation |
| **Owner** | Are owner, backup, and custodian active? | Directory + owner attestation |
| **Purpose/usage** | Do live grants and environment match Purpose? | IAM/key policy reviews |
| **Identity** | Are key ID/version/alias distinct and normalized? | Resource maps, fingerprints where applicable |
| **Dependencies** | Are ciphertexts, wrapped DEKs, services, and backups linked? | Dependency graph, object metadata |
| **State** | Does inventory match live KMS/HSM/PKI? | Reconciliation evidence |
| **Cryptoperiod** | Are rotation/decrypt-only/verify-only/retention clear? | Owner-approved policies and runbooks |
| **Freshness** | Are `observedAt`/`verifiedAt`/`attestedAt` within window? | Timestamps and source provenance |
| **Reconciliation** | Are orphan/dangling/duplicate/drift findings flagged? | Findings and closure evidence |
| **Critical gates** | Do missing owners/scopes block new writes when warranted? | Integration tests + approvals |
| **Safe remediation** | Are auto-delete/disable blocked on uninvestigated findings? | Change approvals and break-glass rules |
| **Restore** | Have legacy decryption/verification restores been drilled? | DR/backup test records |
| **Multi-cloud/BYOK** | Are external keys and shared duties documented? | Key dependencies/contracts |
| **No key material in inventory** | Do collectors use read-only metadata APIs only? | Access reviews, DB schema scans |
| **Audit** | Can you trace who discovered, approved, edited, and when? | Immutable/tamper-evident audit logs |
| **Incidents** | Can you compute blast radius quickly from a key ref? | Incident drills and dependency queries |
| **Metrics** | Are unknowns, denominators, and critical findings published? | Dashboard methodology |

## 23. Self-Check Exercises

**Q1.** An inventory holds 500 records and all 500 have owners. Can you claim 100% cryptographic key inventory completeness?

**Hint:** No. That covers only owners on already-known rows. Define scope and discover the full population from independent sources.

**Q2.** The KMS scanner succeeds on Account A yet gets `AccessDenied` on Account B. How should enterprise coverage be reported?

**Hint:** Report Account B as **unknown/partial scope**—never count B as 0 keys or claim 100% enterprise coverage.

**Q3.** A key alias switches from v1 to v2. Why does inventorying only the alias risk data loss?

**Hint:** Legacy ciphertexts or backups may still rely on v1. Retain version lineage and dependency maps before retiring/destroying.

**Q4.** Every file in object storage uses its own DEK across millions of files. Must you open an owner ticket per DEK?

**Hint:** Not necessarily. Govern ownership at the key family/policy level and retain wrapped-DEK metadata per object so dependencies and purposes remain traceable.

**Q5.** One root CA key lacks an owner while 1,000 public verification keys have complete metadata. Should average completeness indicate low risk?

**Hint:** No. High-blast-radius keys act as **hard gates** requiring dedicated priority rather than being averaged away.

**Q6.** Service X calls `Decrypt` most often on a key. Can automation assign Service X as owner?

**Hint:** No. Callers indicate usage, not accountability; business/org owners must accept and attest responsibility.

**Q7.** `lastVerifiedAt` is populated, yet updated whenever someone edits the dashboard UI. Does it prove freshness?

**Hint:** No. Verification requires live evidence from providers or owners, not UI interactions.

**Q8.** A key is non-exportable in an HSM and absent from cloud KMS. Can it sit outside inventory scope?

**Hint:** Never automatically. Discover via HSM inventory/attestation; non-exportable keys still require owners, policies, and DR plans.

**Q9.** A wrapped DEK reference points to a missing KEK. What is the safe response?

**Hint:** Open a high-priority finding, inspect providers/accounts/regions/backups/alias history and restore paths—never delete the reference or swap key IDs blindly.

**Q10.** After rewrapping 10,000 DEKs from KEK-v1 to KEK-v2, how do you verify v1 can be deleted?

**Hint:** Reconcile all live objects, backups/snapshots, and retention rules, then run restore/unwrap tests prior to deletion approval.

**Q11.** Discovery finds 1,200 key identities and 1,140 match inventory. What is discovery-to-inventory coverage?

**Hint:** `1140 / 1200 × 100% = 95%`. State explicitly that 1,200 reflects observed sources, not guaranteed all keys everywhere.

**Q12.** A `public verification key` lacks `privateKeyExportability`. Is its metadata necessarily incomplete?

**Hint:** No, if the record governs only public keys where private-key fields are N/A. Rules must adapt to key type.

**Q13.** Provider says `DISABLED` while inventory says `ENABLED`. Should automation simply overwrite inventory and close the issue?

**Hint:** Determine the authoritative source, log the drift finding, and assess app impact; updates need audit trails, owner review, and impact checks.

**Q14.** A BYOK setup uses customer-managed keys whose material the provider cannot inspect. Can they be omitted from inventory?

**Hint:** No. Record external key references, owners/contacts, shared responsibilities, dependencies, and coverage limits.

**Q15.** Why is storing private keys in inventory to compute fingerprints wrong?

**Hint:** It duplicates secrets and widens blast radius. Use metadata APIs, key handles, and public fingerprints instead of exporting secrets for inventorying.

**Q16.** A KMS key has no recent `lastUsedAt`, yet backups may need decryption two years later. Can it be destroyed to improve "completeness"?

**Hint:** No. Completeness serves safe lifecycle governance—evaluate retention and restore needs rather than deleting idle keys.

**Q17.** A scanner times out and returns an empty list. Why shouldn't empty results mark keys as "removed"?

**Hint:** Failure to observe differs from confirmed deletion. Preserve error/permission status without auto-deleting or disabling keys.

**Q18.** An app signs JWTs using a key stored in a secret manager invisible to the KMS scanner. How do you catch it?

**Hint:** Reconcile secret manager metadata, deployment/IaC configs, signing references, and owner attestations rather than relying solely on KMS.

**Q19.** If owner coverage is 100% yet dependency coverage is 80%, what is the major KEK rotation risk?

**Hint:** Unmapped ciphertexts or backups risk being left behind when old KEKs retire or get deleted, breaking decryption.

**Q20.** Must you store every TLS session secret to reach 100% inventory completeness?

**Hint:** Usually no. Govern at the service/protocol/provider/policy level with aggregate telemetry; storing per-session secrets introduces new exposure risks.

## 24. Takeaways

1. **Inventory completeness has two pillars:** covering **all in-scope assets** and maintaining **sufficient metadata/evidence** to govern lifecycles.
2. **Never use inventory row counts as the denominator for population completeness.** Use deduplicated multi-source discovery and publish uninspected gaps.
3. **Key families, resources, versions, aliases, and dependencies are distinct objects.** Double-counting or omitting historical versions skews rotation and destruction decisions.
4. **Required metadata scales by key kind, risk tier, and lifecycle state.** Owners/purposes/key references serve as hard gates; ephemeral keys are governed at the policy level.
5. **Dependency completeness governs safe rotation, recovery, and cryptographic erasure.** Without wrapped-DEK/ciphertext lineage, you cannot prove full data migration.
6. **Discovery is not truth; enforce reconciliation, provenance, freshness, and owner attestation.** `AccessDenied` or timeouts mean unknown coverage, never zero keys.
7. **Inventory is not a secret store.** Collectors hold read-only metadata rights—never export DEKs, KEKs, private keys, seeds, or peppers just to count them.
8. **Never auto-delete or auto-disable keys from findings or `lastUsedAt`.** Combine owner approvals, backup/DR, retention, and blast-radius reviews.
9. **Dashboards must disclose metric limits and critical gaps.** A 95% org score can mask a missing root CA or master KEK.
10. **Completeness is a continuous control:** embed it into provisioning, owner transfers, IAM updates, rotations, incident response, reconciliation, and audits.

### References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key classification, key usage, cryptoperiods, lifecycles, and governance requirements.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** organizational key governance roles, responsibilities, policies, and operations.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** CKMS design framework, metadata, and key-asset governance.
- **NIST SP 800-152 — A Profile for U.S. Federal Cryptographic Key Management Systems:** reference key-management system profiles within scope.
- **NIST SP 800-53 — Security and Privacy Controls:** asset, access, audit, configuration, and operational continuity controls.
- **OWASP Key Management Cheat Sheet:** controls for key generation, storage, usage, rotation, revocation, backup, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEK/KEK governance, key separation, data encryption, and configuration.
- **NIST SP 800-38D — GCM:** nonces, IVs, AEAD tags, and usage bounds in data encryption.
- **RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile:** certificates, identities, key usage, and trust validation.
- **Vendor KMS/HSM/PKI administration documentation:** exact semantics for key versions, aliases, grants, states, rotation, multi-region, and backup/restore per deployed product.

In production systems, tailor scope, schemas, policy thresholds, and cadences to **data classification, KMS/HSM architecture, workload scale, and compliance mandates**. This lesson builds the foundation for evaluating inventory completeness; subsequent specialist QA reviews can verify platform-specific rules in depth.
