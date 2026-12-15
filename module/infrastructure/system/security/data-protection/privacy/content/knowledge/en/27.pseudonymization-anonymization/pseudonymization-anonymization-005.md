# Controlling Re-linking Keys

## 1. Context: Recoded Data Can Still Be Tied Back to an Individual

An online learning platform wants to analyze study progress without putting full names, emails, student IDs, or personal support details into the data warehouse. The engineering team replaces real learner IDs with **learner_token** and keeps a separate mapping table to route results back to the right accounts for authorized operations.

After deployment, reports display only tokens. Yet an employee authorized to read the mapping table can still link every token to a learner; a service account reused across multiple purposes can link behaviors across products; and if an HMAC key leaks, anyone holding a candidate email list can test hypotheses about identities. The data is **pseudonymized**, yet **has not become anonymous**.

**Controlling re-linking keys** means protecting and governing every piece of information, secret, or technical capability that allows tying a pseudonym back to a real person or connecting records belonging to the same person. It encompasses **mapping tables, token vaults, cryptographic keys, peppers, service accounts, query privileges, cross-reference datasets, and key-less inference paths**.

This lesson belongs to the **Pseudonymization and Anonymization** chapter in the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to lifecycle privacy protection: minimal collection, purpose alignment, transparency, Privacy by Design, subject rights, sharing governance, retention/deletion limits, and privacy impact assessments.

### Learning Outcomes

After completing this lesson, readers will be able to:

1. Distinguish **pseudonymization, anonymization, encryption, tokenization, hashing, and re-identification**.
2. Identify **re-linking keys** in the broad sense, beyond AES keys alone.
3. Architect boundaries between **pseudonymized data** and **re-identifying additional information**.
4. Build an **inventory** of mappings, tokens, secrets, key versions, backups, and access privileges.
5. Enforce **purpose/tenant separation, least privilege, JIT, SoD, and dual control** proportionate to risk.
6. Understand the roles of **KMS/HSM, envelope encryption, HMAC, key derivation, and key lifecycles**.
7. Design **re-linking workflows with valid rationale, authority, minimized outputs, and secure auditing**.
8. Manage **rotation, migration, revocation, compromise, restores, and key destruction** without breaking lawful rights or falsely claiming anonymity.
9. Assess **linkage attacks** via quasi-identifiers, external data, and inferred details even when keys stay protected.
10. Test architectures on **synthetic datasets** and build monitoring, incident response, DSAR/deletion, and vendor controls.

> **Note:** "Re-linking key" here serves as a broad governance term for **additional information and re-linking capability**. A mapping table may use no cryptographic key; an HMAC key may not decrypt tokens back into identities. Regardless of method, assessments must examine **identifiability or linkability in actual context**, never algorithm names alone.

## 2. Pseudonymization in the Data Protection Sense

Under GDPR, Article 4(5) defines **pseudonymisation** as processing personal data such that it can no longer be attributed to a specific data subject **without the use of additional information**, provided that additional information is **kept separately** and subject to technical and organizational measures ensuring the data is not attributed to an identified or identifiable natural person.

Crucially, **attributability is reduced by separating and controlling additional information**, not merely renaming column **user_id** to **anonymous_id**.

### 2.1. Four Components of the Model

| Component | Example | Role |
| --- | --- | --- |
| Source data | Full name, email, grades, study schedule | Directly or indirectly identifiable |
| Pseudonymized data | Random token + learning events | Reduces direct attribution to identity |
| Additional information | Token ↔ account mapping, secrets, extra metadata | Enables re-attaching identity |
| Safeguards | Vault, KMS, policy engine, permissions, audits | Isolate, restrict use, and detect abuse |

### 2.2. Pseudonymization Is Not a Declaration That Data Lost Personal Status

Pseudonymized data typically remains **personal data** while identifiable via additional information or reasonable means. Principles, rights, processor contracts, and security duties may continue to apply under legal frameworks.

### 2.3. Pseudonymization Remains Valuable Even Before Anonymity

If data scientists receive strictly **purpose-scoped tokens** lacking mapping tables, they can compute completion rates without seeing names. This curbs unnecessary access, limits blast radius when a data mart leaks, and embodies **privacy by design**—without eliminating every risk automatically.

## 3. Distinguishing Pseudonymization and Anonymization

**Anonymization** aims to ensure data no longer relates to an identified or identifiable person under applicable evaluation methods and criteria. Under GDPR Recital 26, assessing identifiability considers **all means reasonably likely to be used**, including singling out, technical context, cost, time, and auxiliary data.

| Criterion | Pseudonymization | Anonymization |
| --- | --- | --- |
| Designed re-linking path? | Often present or linkage remains feasible | No longer identifiable under appropriate evaluation criteria |
| Remains inside personal data scope? | Typically yes | Effectively anonymous data may fall outside matching GDPR scope |
| Mapping table / secrets present? | Possibly present | Deleting mappings alone is insufficient to conclude |
| Linkability via quasi-identifiers? | Possible | Must be thoroughly assessed and reasonably mitigated |
| Execute DSAR for one subject? | May require identification capability under law | If genuinely unattributable, logic differs |
| Absolute guarantee everywhere? | No | Requires contextual assessment; never promised from one transform |

### 3.1. Losing Keys Does Not Automatically Create Anonymity

If an organization deletes mappings while datasets keep **rare birth dates, schools, locations, and schedules** letting others deduce individuals from public sources, data remains identifiable. **Key destruction** addresses only one identification path; other paths demand evaluation.

### 3.2. Separate Keys Readable by Everyone Remain Weak Controls

Mapping tables sitting in another database yet sharing admin roles, export scripts, or data lake copies leave boundaries purely on diagrams. **Meaningful separation demands isolating permissions, services, flows, and runtime controls.**

## 4. What Can a Re-linking Key Be?

Organizations easily overlook "keys" that are not cryptographic keys.

| Information / Capability Type | Re-linking Mechanism | Risk |
| --- | --- | --- |
| Token mapping table | `token → account_id` | Direct querying |
| Tokenization vault API | `detokenize(token)` | API or credential abuse |
| HMAC secret / pepper | Tests candidate identities; recomputes tokens | Dictionary / candidate matching |
| Deterministic encryption key | Identical plaintext yields decryptable link | Key / association exposure |
| Surrogate key crosswalk | `old_id ↔ new_id` | Cross-system joins |
| ETL lookup export | Mapping CSV files | Copies outside the vault |
| Customer support case mapping | `ticket ↔ learner_ref` | Staff or vendors infer individuals |
| Session/auth token mapping | `pseudonym ↔ login session` | Re-identification via auth logs |
| Device ID / cookie mapping | `token ↔ device behavior` | Cross-channel tracking |
| Key-derivation master key | Derives purpose-specific subkeys | Huge blast radius if leaked |
| Vendor linkage service | ID matching across partners | Exceeds purpose/tenant scope |
| Rare metadata | Timestamp, class, region | Deduces person without any key |
| External dataset | Public rosters, social networks | Joined via quasi-identifiers |

### 4.1. Not Every Token Has a Decryption API

Random tokens usually need mappings/vaults. HMAC transforms are **algorithmically one-way**; attributing identities may require testing candidate sets to recompute and match. Never describe HMAC as encryption you can "decrypt".

### 4.2. Never Protect One Key While Leaving Another Path Open

An HSM guarding secrets fails if the data warehouse stores **tokens and emails in the same table**, or analysts query both vault and datasets.

## 5. Threat Model: Who Wants to Re-link and How?

Threat models must cover both **legitimate operations requiring support** and **unintended misuse or data combination**.

### 5.1. Relevant Actors

- Data analysts reading pseudonymous datasets.
- Application services issuing tokens.
- Identity services managing mappings.
- Data engineers operating pipelines.
- Privileged cloud admins with infrastructure rights.
- Support agents looking up customer tickets.
- Processors/subprocessors storing derived data.
- Insiders motivated to use info beyond purpose.
- Attackers compromising accounts, API keys, notebooks, or backups.
- Outsiders holding public datasets for cross-referencing.
- AI systems capable of inferring identity from context.

### 5.2. Attack Objectives

1. **Re-identification:** Recover real names/identifiers from pseudonyms.
2. **Singling out:** Distinguish a single person without knowing their name.
3. **Linkability:** Connect one person's behavior across datasets/purposes.
4. **Inference:** Deduce sensitive attributes from patterns.
5. **Enumeration:** Probe multiple emails/IDs to check dataset membership.
6. **Mass detokenization:** Bulk re-link numerous individuals.
7. **Scope bypass:** Re-link another tenant's data.
8. **Audit suppression:** Abuse admin privileges to view mappings and wipe traces.

### 5.3. Attack Surface Extends Beyond Keys

**Credentials**, API endpoints, caches, backups, CI secrets, debug logs, service tokens, exports, notebooks, and support systems all become unlocking paths.

## 6. Trust Boundaries and Permitted Processing Zones

~~~mermaid
flowchart TD
    U[Learners / Identity system] --> ID[Identity & authorized source]
    ID --> V[Tokenization service]
    V --> M[(Mapping vault - restricted zone)]
    V --> D[Purpose-scoped pseudonymized data]
    D --> A[Analytics enclave]
    D --> W[Warehouse/ML pipeline]
    R[Reviewed re-link request] --> P[Policy/authorization decision]
    P --> J[JIT re-link broker]
    J --> M
    J --> O[Minimal approved output]
    M -.-> K[KMS/HSM key operations]
    S[Security/audit oversight] --> P
    S --> J
~~~

**The critical boundary** separates systems processing pseudonymized data from systems holding **additional information sufficient to re-attach identities**. They may reside on the same cloud provider yet must isolate across **identities, networks, encryption, permissions, purposes, and audits**.

### 6.1. Re-link Broker Instead of Direct Access

Instead of giving analysts `SELECT` on mapping tables, a dedicated service enforces **policy checks + scope checks + minimal responses**. Users never view raw mapping tables even when authorized to analyze datasets.

### 6.2. Never Rely on a Single Defense Layer

If apps and vaults share an over-privileged service account, both fall together. Combine **separate principals, network controls, key isolation, logging, and reviews** aligned with risk.

## 7. Separating Identity, Pseudonyms, and Access Rights

Architectures can partition into:

1. **Identity zone:** account IDs, identifying attributes, verification.
2. **Tokenization zone:** mapping or transforming verified identities.
3. **Pseudonymized processing zone:** business/analytics work using tokens.
4. **Controlled re-link zone:** approved workflows needing reverse attribution.
5. **Audit/governance zone:** tracking decisions and actions without spreading raw mappings.

### 7.1. Identity Zone Is Not a Broad Export Source

If ETL dumps `account_id`, `email`, and `token` into the warehouse, separating additional info fails. Pass strictly **tokens, event types, lesson IDs, and needed timestamps**, omitting unrelated identifying fields.

### 7.2. Tokenization Zone Needs Minimal Source Data

Token issuers need only fields required to bind exact subject, tenant, and purpose. Never replicate full health records, scores, or support tickets merely to issue tokens.

### 7.3. Re-link Zone Must Not Serve Arbitrary Queries

Open re-linking strictly for **assessed, approved tasks**, never turning it into an all-purpose email lookup backend for integration convenience.

## 8. Pseudonym Implementation Options

| Approach | Mechanism | Pros | Limits / Risks |
| --- | --- | --- | --- |
| **Random token + mapping vault** | Random tokens stored safely in vault | Unguessable from email if high entropy; easy mapping rotation | Vault is high-value target; requires lookup protection |
| **HMAC keyed token** | HMAC over identifier and domain context | Deterministic per purpose without issuance mappings | Leaked secret enables candidate probing; linkable within domain |
| **Keyed encryption** | Encrypts identifier under key | Recoverable inside authorized boundary | Shared key+ciphertext access breaks isolation; nonce/mode rigor needed |
| **Deterministic encryption** | Same input yields identical ciphertext per domain | Exact joins | Leaks equality/frequency; easy cross-linking |
| **Format-preserving tokenization/encryption** | Preserves format conditionally | Compatible with legacy schemas | Leakage and small-domain risks; needs expert crypto review |
| **Random per-dataset aliases** | Distinct token per dataset | Curbs cross-dataset joins | Hard to run legitimate joins without a broker |
| **Stable global pseudonym** | One ID across all systems | Easy integration | Cross-purpose tracking/linkage; huge blast radius |

### 8.1. No Single Approach Fits Every Case

If tasks need only course statistics without re-attaching identities, **aggregate or effectively anonymize** instead of creating re-linkable tokens. If results must route back to learners, mappings may be needed under **strict permission and retention bounds**.

### 8.2. Stable Tokens Are a Trade-off

Stable tokens support longitudinal analytics while building **long-term behavioral profiles**. Consider **time-scoped, purpose-scoped, or rotating pseudonyms** whenever permanent linkage is unneeded.

## 9. Random Tokens: Generating and Using Them Properly

Random tokens serving as **public pseudonyms** require a **cryptographically secure random generator (CSPRNG)** with sufficient length/entropy to prevent guessing or collisions within scope.

~~~text
Input:
  internal_subject_ref = private identity reference
  tenant_ref = authorized tenant
  purpose_id = learning_analytics

Vault:
  token_random = independent high-entropy value
  mapping = (tenant_ref, purpose_id, token_random, internal_subject_ref)

Analytics output:
  learner_token = token_random
  event = lesson_completed
  course_ref = course_synthetic_12
~~~

### 9.1. Never Use Sequential Numbers or Weak Encodings

Tokens `000001`, `000002` leak population sizes and link across docs. Base64-encoding emails **is not safe pseudonymization**; anyone decodes it trivially.

### 9.2. Guarantee Uniqueness per Namespace

Define **uniqueness scope** (tenant, purpose, token version) and enforce storage constraints. Even with low collision probability for long random tokens, catch collisions with unique checks and retries.

### 9.3. Estimating Collision Probability

With a uniform token space of size \(2^b\) and \(n\) tokens, collision probability is approximately:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

This approximation holds when \(n\) is small relative to the token space. Long random tokens carry low collision odds; still enforce CSPRNGs, uniqueness checks, and avoid logging tokens casually if tokens act as sensitive capabilities.

### 9.4. Tokens Are Never Proof of Authorization

A pseudonymous token is an **identifier**, not **authentication**. APIs must never grant profile reads solely to anyone presenting a token; always verify principal, tenant, purpose, and action.

## 10. Mapping Vault: Designing Re-linking Storage

**Mapping vaults** hold additional information linking pseudonyms to identities. Records may store:

| Field | Purpose |
| --- | --- |
| `tenant_ref` | Customer isolation |
| `purpose_id` | Usage purpose isolation |
| `token` | Pseudonym seen in datasets |
| `internal_subject_ref` | Protected internal identity |
| `token_version` | Manages rotation and migration |
| `mapping_status` | Active, restricted, revoked, pending deletion |
| `creation_reason` | Justification for token issuance |
| `effective_from/until` | Mapping validity window |
| `access_policy_ref` | Lookup authorization rules |
| `crypto_key_ref` | Key version when vault is encrypted |
| `retention_policy_ref` | Mapping lifecycle rules |
| `audit_ref` | Pointer to minimal evidence |

### 10.1. Keep Full Profiles Out of the Vault

Mappings need solely fields tying a **reference** to a token. Exclude `health_note`, transcripts, or grade histories unless strictly required; vaults hold high sensitivity for **mapping secrecy**, not as dumps for all personal records.

### 10.2. Separate Vault Data Plane and Control Plane

**Data plane** serves scoped tokenization/re-link APIs. **Control plane** manages keys, policies, audits, and maintenance. Control-plane operators should not automatically read raw mappings, and vice versa.

### 10.3. Cloud Disk Encryption Alone Is Insufficient

Encryption at rest defends against physical media loss without stopping principals holding SQL `SELECT` and decrypt grants from dumping mappings. Enforce **application/row-level authorization, key policies, auditing, and segmentation**.

## 11. HMAC Keyed Pseudonymization: Benefits and Limits

Pseudonyms can be computed via:

\[
T=\operatorname{HMAC}_{K}(D\parallel I)
\]

Where **K** is a secret key, **D** is an explicit domain-separation string (e.g., purpose/tenant/version), and **I** is a validly normalized identifier. This is a conceptual formula, not a copy-paste production implementation.

### 11.1. Why Is HMAC Better Than Unkeyed Email Hashing?

Plain email hashes fall to candidate email lists. HMAC requires **secret K** to compute candidate hashes, curbing attacks by anyone holding only pseudonymous datasets without keys—provided keys stay genuinely protected.

### 11.2. HMAC Is Not Encryption

No **HMAC decrypt** function recovers emails directly. Still, anyone holding keys and candidate email lists can compute HMACs and match tokens. Leaking **keys, candidate sets, or bulk token-issuing APIs** creates linkage exposure.

### 11.3. Input Normalization Matters Deeply

Emails vary by casing or provider alias rules. Poor normalization splits or falsely merges mappings. Specify **identifier type, normalization function, version, and identity-change policy**, avoiding ad-hoc string stripping just to boost match rates.

### 11.4. Domain Separation Curbs Unintended Joins

Never share keys/inputs/domains across marketing, learning analytics, and support lacking cross-joining needs. Enforce **tenant and purpose binding** via security-reviewed key derivation.

### 11.5. HMAC Keys Are a "Linkage Capability" Even Without a Vault

An analyst lacking mapping tables who holds HMAC keys can probe `"is person X in this dataset?"` given identifier X. Restrict **invocations of tokenization APIs**, not merely mapping `SELECT`s.

## 12. Hashes, Salts, Peppers, and Common Confusions

| Element | Role | What Not to Conclude |
| --- | --- | --- |
| Unkeyed hash | Fixed digest from input | Does not shield small-domain IDs from dictionary attacks |
| Non-secret salt | Varies output across identical inputs; useful in specific models | Public salts do not block candidate probing |
| Secret pepper | Additional secret mixed into computation | Fails if stored alongside datasets |
| HMAC key | Secret-protected computation | Does not make tokens anonymous while linkable |
| Random token | Alias un-derivable from identifier | Mappings can still leak |
| Encrypted identifier | Keyed ciphertext | Not anonymous if decryptable or context-inferable |

### 12.1. Short Hashes Are Easily Probed

Hashing 6-digit `student_id` values leaves a tiny candidate space. Even with modern hashes, attackers brute-force every ID. When resisting guessing, use **protected keyed HMAC or random tokens** while reducing auxiliary fields.

### 12.2. Password Hashing Salts Are Not a General Pseudonymization Model

Password hashing verifies user secrets via dedicated KDFs. Pseudonymization supports **ID linkage and substitution**; never transplant password-hashing recipes into data pipelines without assessing goals, stability, leakage, and ops.

### 12.3. Tokenization Is Not Authentication

APIs accepting `learner_token` must never return emails or profiles merely because tokens look random. Tokens leak into logs, URLs, and exports; always verify caller authorization.

## 13. Key Management: Master Keys, Data Keys, and Key References

Encrypted mapping vaults can use **envelope encryption**:

1. Mappings/data are encrypted under an appropriate **data encryption key (DEK)**.
2. DEKs are **wrapped** by a **key-encryption key (KEK)** guarded inside KMS/HSM.
3. Applications receive strictly permitted cryptographic operations.
4. Key IDs/versions, policies, and audits bind to ciphertexts.
5. Keys/credentials never appear in source code, query logs, or error traces.

### 13.1. Not Every Key Shares the Same Job

- **DEK:** encrypts datasets or records per architecture.
- **KEK:** wraps DEKs inside KMS.
- **HMAC key:** derives/verifies domain pseudonyms.
- **API credential:** grants tokenization/re-link calls; not a crypto key yet acts as re-identification power.
- **Recovery key/shares:** quorum recovery components; protected independently.
- **Signing key:** authenticates re-link approvals/orders; never reuse to encrypt mappings.

### 13.2. Separate Key Usage

Reusing one key for **HMAC, encryption, signing, and tokenization** causes dangerous cross-protocol interference. Pin **algorithm, purpose, tenant, environment, allowed operations, and version** per key.

### 13.3. Protect Key References Too

While **KMS key ARNs/IDs** are not always secrets, they reveal architecture and permissions. Restrict metadata/control APIs from public exposure.

## 14. KMS and HSM: Protecting Keys Does Not Protect Purpose

**KMS (Key Management Service)** governs key lifecycles and authorization. **HSM (Hardware Security Module)** enforces hardware crypto boundaries. Neither **determines whether a business purpose is lawful or whether callers are authorized to re-identify**.

### 14.1. Two Distinct Questions

1. **Can this principal call KMS decrypt/HMAC?** → KMS/IAM/key policy.
2. **Is re-linking subject X for case Y lawful, necessary, and in scope?** → Privacy/authorization policy.

Answering only question 1 allows a valid service account to re-identify millions of records out of scope.

### 14.2. HSMs Cannot Fix Application Bugs

If apps log plaintext post-decryption or return full mappings to callers, HSM keys fail to stop output leaks. Defend **inputs, outputs, callers, memory, logs, and networks**.

### 14.3. KMS Services Sit Inside the Operational Chain

Assess cloud regions/terms, key admins, audits, DR, credential lifecycles, and dependency risks—not just checking "managed encryption".

## 15. Envelope Encryption for Mapping Vaults

~~~mermaid
flowchart TD
    A[Mapping entry protected input] --> B[Vault encryption service]
    B --> C[Generate/use DEK]
    C --> D[AEAD encrypt scoped mapping]
    C --> E[KMS wrap DEK with authorized KEK]
    D --> F[(Ciphertext + nonce + key ref)]
    E --> F
    G[Approved re-link request] --> H[Policy/ABAC check]
    H --> I[Vault decrypt operation]
    I --> J[KMS authorized unwrap]
    J --> K[Minimum necessary identity output]
    F --> I
    L[Audit/alert] --> H
    L --> I
~~~

### 15.1. Use Standard Libraries and Authenticated Encryption

When encrypting mappings, choose **properly implemented AEAD** from vetted libraries (e.g., AES-GCM or ChaCha20-Poly1305 where appropriate), manage nonces/IVs cleanly, and bind context via **associated data (AAD)** when designed.

### 15.2. AAD Can Bind Tenant, Purpose, and Version

If ciphertexts are copied from Tenant A to Tenant B, AEAD with **AAD encoding tenant/purpose/record version** catches context mismatches at decryption. Ensure **trusted AAD sources and metadata-change flows**; never expect AAD to replace access checks.

### 15.3. Never Invent Custom Encryption Algorithms

Avoid XOR tricks, Base64, or "character shifting" to mask IDs. Cryptography demands vetted libraries, sound design, and reviews—never ad-hoc cleverness.

## 16. Key Inventory: Governing Individual Keys and Secrets

Key registries must exclude raw key material, recording strictly **references and policies**:

~~~yaml
# Illustrative example; contains no real secrets.
key_ref: hmac-learning-analytics-tenantA-v3
key_type: HMAC
algorithm_family: approved_library_profile
protected_by: managed_kms_or_hsm
purpose_id: learning_analytics
tenant_scope: tenant_a
environment: production
status: ACTIVE
created_at: controlled_timestamp_ref
activation_ref: approved_key_change_041
allowed_operations:
  - compute_pseudonym_for_authorized_inputs
denied_operations:
  - raw_secret_export
  - bulk_cross_purpose_matching
rotation_policy_ref: approved_key_lifecycle_v2
expiry_or_review_ref: key_review_cycle
owners:
  cryptographic: security_platform
  data_purpose: learning_privacy_owner
evidence:
  - key_policy_snapshot_ref
  - sanitized_access_test_ref
backup_and_recovery:
  method: reviewed_recovery_controls
  recovery_key_shares: protected_separately
notes:
  - no_key_material_in_registry
~~~

### 16.1. Key Lifecycle States

- **PROPOSED:** awaiting review and creation.
- **ACTIVE:** approved for active operations.
- **DEPRECATED_FOR_NEW_USE:** stopped for fresh tokens; may still read legacy records.
- **RESTRICTED/QUARANTINED:** narrowed rights under investigation.
- **REVOKED:** usage rights terminated within scope.
- **RETIRED:** out of active service; may persist in backups/recovery if lawful.
- **DESTROYED_VERIFIED:** key material verifiably destroyed within scope.

### 16.2. Never Confuse Retired With Destroyed

Keys retired from apps yet lingering in backup bundles or HSM replicas remain usable for decryption. Key destruction proof must cover **copies, recovery paths, caches, and plaintext copies elsewhere**.

### 16.3. Deleting a Key Name Is Not Destruction

Removing aliases/configs or API permissions is **revocation**, neither destroying key material nor erasing ciphertexts.

## 17. Separation of Duties: Who May Re-link?

A role model:

| Role | Appropriate Privileges | Default Prohibited Privileges |
| --- | --- | --- |
| Product/data owner | Defines approved purposes and use cases | Exporting the entire vault |
| Privacy/legal assessor | Evaluates basis, scope, exemptions | Decrypting unrelated records |
| Requester | Requests re-linking for specific cases | Self-approving own requests |
| Approver | Approves based on risk/authority | Bulk-querying datasets without cause |
| Re-link broker/service | Executes APIs per policy/scope | Arbitrary bulk re-linking |
| Vault operator | Manages availability/backups | Reading raw mappings via unchecked admin rights |
| KMS/key custodian | Manages key lifecycles | Reading datasets and all identities |
| Analyst | Analyzes pseudonymized data | Viewing mappings/key material |
| Security auditor | Reviews logs, policies, evidence | Running unauthorized re-links |
| Incident responder | Time-bound break-glass under criteria | Keeping permanent decrypt rights post-incident |

### 17.1. Separate Key Custodians From Data Owners

When one principal reads **pseudonymized datasets, mapping vaults, and crypto keys**, mass re-identification risk spikes. Enforce **split admins, distinct principals, quorum approvals, JIT, and independent audits**.

### 17.2. SoD Does Not Mean Ten Signatures per Lookup

Apply risk-tiered controls: **routine token issuance** runs automatically; **narrow-scope DSAR lookups** follow approved workflows; **bulk re-identification** requires stricter authority and review.

### 17.3. DPOs Are Not Sole Key Custodians by Default

Where statutory DPOs exist, preserve advisory/oversight independence. Never turn DPOs into operational key holders signing every lookup or deciding unauthorized purposes.

## 18. Least Privilege and ABAC for Re-linking

A blanket `detokenize:all` permission across production is unmanageable. Evaluate attributes:

- **Caller identity/workload**.
- **Tenant/controller scope**.
- **Purpose** and allowed operations.
- **Case/reference** and verified approvals.
- **Data product/record scope**.
- **Subject scope or batch caps**.
- **Time window/JIT expiration**.
- **Environment** and region.
- **Minimal output fields**.
- **Risk tier** and dual-approval triggers.
- **Key and token versions**.
- **Rate and volume limits**.
- **Device/network posture** where applicable.
- **Legal hold/restriction/rights states** as relevant.

### 18.1. Pseudocode for Access Conditions

~~~javascript
// Educational pseudocode; not a production policy engine.
async function canRelink(principal, request, trustedContext) {
  const decision = await approvalRegistry.get(request.approvalRef);

  if (!principal.isAuthenticated || !principal.roleAllows("relink")) {
    return deny("PRINCIPAL_NOT_AUTHORIZED");
  }
  if (!decision || !decision.isEffectiveAt(trustedContext.now)) {
    return deny("APPROVAL_MISSING_OR_EXPIRED");
  }
  if (!decision.matches({
    tenantRef: request.tenantRef,
    purposeId: request.purposeId,
    dataProduct: request.dataProduct,
    subjectScope: request.subjectScope,
    outputFields: request.outputFields
  })) {
    return deny("APPROVAL_SCOPE_MISMATCH");
  }
  if (!trustedContext.policy.allowsRelinkFor(decision, principal)) {
    return deny("PURPOSE_OR_LEGAL_CONDITION_MISMATCH");
  }
  if (request.batchSize > decision.maxBatchSize) {
    return deny("BULK_SCOPE_EXCEEDED");
  }
  return allow("APPROVED_EXACT_SCOPE");
}
~~~

### 18.2. Never Trust Client-Supplied Purpose

Passing `purpose_id="security"` grants zero security rights. Bind purpose and approvals into **verified workflows/identities** preventing parameter tampering.

### 18.3. Verify Both Key Access and Re-link Permissions

Even if KMS permits decryption, re-link brokers must verify **business/legal conditions**. Conversely, business approval never overrides key-usage security policies.

## 19. Controlled Re-linking Request Workflow

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant WF as Review workflow
    participant P as Policy / privacy
    participant B as Re-link broker
    participant V as Mapping vault
    participant K as KMS/HSM
    participant A as Audit / monitoring
    R->>WF: Case, purpose, scope, minimum output
    WF->>P: Verify authority/conditions
    P-->>WF: Approved limited decision or denial
    WF->>B: Signed/bound approval reference
    B->>B: Revalidate principal, tenant, purpose, JIT, rate
    B->>V: Retrieve exact mapping reference
    V->>K: Authorized key operation when required
    K-->>V: Controlled cryptographic result
    V-->>B: Scoped mapping result
    B->>B: Minimize output and redact unnecessary fields
    B-->>R: Approved fields only
    B->>A: Sanitized event + decision / outcome
~~~

### 19.1. Re-link Request Dossier

Solid requests explain **who needs it, why, which subjects, which outputs, for how long, for what operation/right, who approved, and what evidence persists**.

### 19.2. Separate "Linkable" From "Permitted to Know Identity"

A service may join tokens belonging to one person to compute sums without ever needing **names or emails**. Prefer secure enclaves or **join brokers returning restricted outputs** over handing out raw mappings.

### 19.3. Denials Require Reason Codes

Examples: **NO_AUTHORITY, WRONG_TENANT, EXPIRED_CASE, OUTPUT_TOO_BROAD, KEY_REVOKED, RATE_LIMITED**. Errors must never reveal to unauthorized callers whether a token exists.

## 20. Data Minimization in Re-linking Outputs

Not every use case needs full profile reconstruction.

| Use Case | Minimal Viable Output | Avoid |
| --- | --- | --- |
| DSAR record discovery | Scoped mapping to internal subject reference | Loading full profiles into workers |
| Sending results to learners | Authorized account routing | Exposing identities in warehouses |
| Debugging single-event failures | Restricted correlation ID/case | Exporting all `token–email` pairs |
| Detecting duplicate accounts | Boolean or approved pair reference | Dumping lists of all similar people |
| Statistical reporting | Aggregate counts | Per-person re-linking |
| Certificate issuance support | Verified recipient binding | Storing sensitive scores in token vaults |
| Security fraud detection | Authorized signals/risk decisions | Mass deanonymization for convenience |

### 20.1. "Re-link Everything Then Filter" Is Hazardous

Decrypting full mappings into memory to return a few rows risks exposing unneeded records in memory dumps, debug logs, and crash reports. **Filter prior to re-linking, cap batch sizes, and bound retention explicitly**.

### 20.2. Outputs Also Need Retention and Permissions

A CSV exported from a re-link broker is a **re-identified copy**, more sensitive than upstream sets. Enforce **secure delivery, recipient binding, TTLs, export bans, auditing, and deletion**.

## 21. Rate Limiting and Detecting Mass Re-identification

Even well-guarded keys suffer abuse if services invoke `detokenize` millions of times.

### 21.1. Critical Controls

- Per-principal, per-tenant, and per-purpose quotas.
- Batch size ceilings and bounded paging.
- Approvals bound to **subject counts and time windows**.
- Rate anomaly alerting.
- Sequential/token enumeration detection.
- Step-up authentication for high-risk actions.
- Just-in-time grants with automatic expiry.
- Kill switches for key usage or broker endpoints.
- Reviews upon volume spikes in low-volume use cases.
- Zero raw identifiers in audit logs.

### 21.2. Avoid Error Differences Acting as Oracles

Returning **"token X exists"** vs. **"token Y missing"** to unauthorized callers lets attackers probe lists. Harmonize error responses and timing to curb **existence oracles**, enforcing authorization pre-lookup.

### 21.3. Track Volumes Without Logging Results

Record **counts, purpose, tenant ref, principal, action, approval, and alert states** rather than streaming full name/token lists into SIEMs.

## 22. Purpose Separation and Preventing Cross-Dataset Linkage

A global key spanning all purposes lets one token column join study behavior, marketing, support, and HR reviews.

### 22.1. Suggested Context Structure

~~~text
pseudonym domain =
  organization/service
  + tenant/controller scope
  + purpose identifier
  + data product
  + token/key version
  + optional period
~~~

Not every attribute must sit inside HMAC messages; designs can use **derived keys** and namespaces. What matters is **evaluating and enforcing separation consistently**.

### 22.2. Purpose-Specific Tokens

For instance, one learner holds:

~~~text
learning_analytics_token = random stable alias within learning analytics
support_case_token = different alias within support
marketing_event_token = different alias within optional marketing
~~~

Holders of all three datasets cannot trivially join by ID; dedicated brokers still mediate approved joins.

### 22.3. Avoid Exposing Extra Bridge Tables

If warehouses store **`learning_token ↔ marketing_token`**, token separation loses most of its value. Every **bridge/crosswalk** constitutes additional information requiring vault-equivalent isolation.

### 22.4. Linkability Never Vanishes Completely

Two datasets still connect via **rare timestamps, locations, niche courses, or behavioral sequences**. Purpose separation closes one join vector without automatically anonymizing data.

## 23. Tenant Isolation: Same Person, Multiple Customers

A SaaS platform may serve two schools or organizations. One learner may appear in both under differing contracts, roles, and purposes.

### 23.1. Never Create Global Learner Tokens Across Tenants Unnecessarily

Global IDs enable cross-school tracking and unexpected linkage. Use **per-tenant aliases and per-purpose scopes**; if legitimate federation/joins are needed, use **dedicated purposes, conditions, and brokers**.

### 23.2. Cross-Tenant Testing

Provision tenants A/B with identical synthetic emails and numeric local IDs:

1. A's token must never equal B's token when policy requires isolation.
2. Users in A cannot query B's mappings.
3. Tokenization APIs pull tenants from **trusted authorization contexts**, never solely client bodies.
4. Re-link approvals for A fail against B.
5. HMAC keys/versions or namespaces prevent accidental joins.
6. Vendor exports exclude cross-tenant crosswalks.

### 23.3. Physical or Logical Key Isolation?

Use **dedicated keys** or reviewed derived keys/cryptographic domain isolation. No universal rule fits all services; decide by tenant count, blast radius, performance, recovery, and contracts.

## 24. Versioning: Tokens and Mappings Evolve Over Time

Mature systems track **token version, key version, normalization version, mapping schema version, and policy version**.

### 24.1. Never Confuse Versions

| Version | What Changes |
| --- | --- |
| `token_version` | Alias issuance rules |
| `crypto_key_version` | Encryption/HMAC derivation keys |
| `identifier_normalization_version` | Source ID normalization logic |
| `mapping_schema_version` | Vault record fields |
| `re-link_policy_version` | Callers, purposes, outputs, and conditions |
| `data_contract_version` | Required recipient tokens and fields |
| `approval_version` | Workflow-bound decision instances |
| `retention_policy_version` | Mapping and descendant lifecycles |

### 24.2. Why Include Versions in Payloads?

Old events bearing v1 tokens sent to consumers on v3 keys fail mapping lookups. If consumers guess IDs from emails, new risks arise. Enforce **versioned lookups, controlled migrations, and clear error states**—never ad-hoc fallbacks to unapproved tables.

### 24.3. Never Keep Every Version Forever for Debugging

Every lingering key/mapping version preserves re-link potential. Enforce **retention, retirement, destruction/revocation, and dependent-copy inventories**.

## 25. Re-link Audit Trails: Proving Enough Without Duplicating Excess Data

Re-link logs must verify **who acted, for what purpose, under what scope, and with what outcome**—without mirroring full mappings.

~~~yaml
event_id: relink-audit-synthetic-041
event_type: RELINK_REQUEST_EXECUTED
principal_ref: protected_workload_or_operator_ref
decision_ref: approved_case_041
tenant_ref: tenant_a
purpose_id: learner_rights_response
data_product: learning_progress
requested_subject_count: 1
approved_max_subject_count: 1
output_field_categories:
  - authorized_subject_reference
key_reference: protected_key_alias_v3
token_version: 3
operation_state: VERIFIED_SCOPED
timestamp: verified_timestamp_ref
evidence_ref: sanitized_decision_record
raw_mapping_logged: false
key_material_logged: false
audit_retention_policy: separately_reviewed
~~~

### 25.1. Auditing Without Person Lists

Small re-links can log **protected case/subject references**. Bulk jobs log **scope hashes, counts, source ID refs, and approvals** instead of full raw email dumps.

### 25.2. Audits Must Resist Tampering

Separate **re-link execution** from **audit administration/deletion**; enforce integrity controls, access reviews, and anomaly detection. Audits still carry **purpose, retention, and rights limits** rather than indefinite unexamined storage.

## 26. Key Rotation: Changing Keys Without Breaking Mapping Integrity

**Key rotation** replaces active keys with fresh ones under reviewed workflows. For re-linking systems, separate **rotating vault encryption keys** from **rotating pseudonym-derivation keys**:

- **Rotate KEK:** rewraps DEKs without altering tokens or mappings.
- **Rotate DEK:** requires safe batched decrypt/re-encrypt of mappings with verification.
- **Rotate HMAC key:** changes pseudonyms for the same identifier, breaking legacy joins and consumer alignment.
- **Rotate token namespace:** issues fresh aliases with controlled transition reconciliation.
- **Rotate API credential:** revokes broker access without necessarily swapping cryptographic material.

### 26.1. What Rotation Plans Cover

1. Inventory every key usage and storage site.
2. Distinguish active keys, prior versions, legacy tokens, and derived mappings.
3. Document triggers and risks: scheduled cycles, incidents, algorithm shifts, tenant offboarding.
4. Provision new keys inside proper KMS/HSM/secret boundaries.
5. Bind **versions** to ciphertexts, tokens, and lookup requests.
6. Test fresh issuance on synthetic sets for collisions and isolation.
7. Support **dual-read** or controlled transitions strictly when needed.
8. Block clients/analysts from selecting old keys to bypass policies.
9. Phase out issuing fresh tokens under old keys.
10. Migrate dependencies needing continuity.
11. Reconcile source-to-token-to-consumer mappings.
12. Schedule revoking/retiring/destroying legacy versions.
13. Check backups, recovery key shares, and caches.
14. Maintain **configuration** rollback runbooks that never re-enable out-of-policy re-links.
15. Store minimal evidence covering versions, scopes, and outcomes.

### 26.2. Key Rotation Does Not Always Change Tokens

Rewrapping DEKs under a new KEK leaves tokens untouched. Rotating HMAC keys alters HMAC-derived tokens. Outcomes depend on algorithms and architectures—**never needlessly scramble all pseudonyms merely because a KMS root key rotated**.

### 26.3. Why Avoid Immediate Old-Key Deletion?

Valid records/backups may still need legacy keys for **rights requests, restores, or cleanup**. Premature destruction can orphan retained obligations irreversibly. Conversely, retaining old keys forever creates exposure. Rely on **dependency graphs and retirement policies**.

## 27. Dual-Version Token Migration Strategy

Moving from token v1 to v2 can involve a transitional coexistence window:

~~~mermaid
flowchart TD
    A[(Identity source)] --> B[Token issuer v2]
    B --> C[(Vault v2)]
    D[(Legacy pseudonymized data v1)] --> E[Authorized migration broker]
    E --> F[(Pseudonymized data v2)]
    G[(Vault v1)] --> E
    C --> E
    H[Migration authorization and controls] --> E
    E --> I[Reconciliation and evidence]
    I --> J{All required descendants migrated?}
    J -->|No| K[Quarantine exceptions and retry]
    K --> E
    J -->|Yes| L[Retire old generation and rights]
~~~

### 27.1. Never Put Bridge Tables in Shared Data Marts

If separating v1/v2 aims to cut linkability, a **`v1_token ↔ v2_token`** table in the analytics mart weakens the design. Keep bridges strictly inside **trusted migration/re-link boundaries** with task-scoped TTLs and permissions.

### 27.2. Never Derive v2 Publicly From v1

Constant offsets, Base64 wraps, or public hashes of v1 let everyone link both generations. When unlinkability is required, use **random mappings or reviewed keyed domain transforms**.

### 27.3. Migrations Need Safe Rollbacks

Schema/service rollbacks must address **partial migrations, version conflicts, old-key access, and rights impacts**. Never unlock legacy crosswalks for all analysts just to patch a failing report.

### 27.4. Test Intermediate States

- Records holding only v1.
- Records with matching v1/v2 mappings.
- Retried v2 token issuance.
- Consumers still sending v1 out of policy.
- Mappings revoked in v1 prior to consumer migration.
- External vendors restricted to v1.
- Valid legal holds retaining scoped legacy mappings.
- DSARs arriving while v1 and v2 coexist.
- Backup restores resurrecting legacy v1 states.
- Tenants A/B on staggered migration schedules.

## 28. Revocation and Key Compromise Differ From Scheduled Rotation

Suspected compromise demands responses beyond routine rotation. Once attackers obtain **datasets plus HMAC keys**, rotating keys for new tokens **fails to break linkage across previously leaked tokens**.

### 28.1. Incident Response Options

- Pause or narrow re-link/tokenization endpoints.
- Revoke compromised credentials and active sessions.
- Disable/suspend key usage per incident policy.
- Preserve evidence securely to scope impact.
- Identify potentially affected datasets, copies, and token generations.
- Check whether keys were exported, API-invoked, or accessed indirectly.
- Assess whether attackers possess candidate identifiers.
- Audit logs, vault backups, and processor chains.
- Rotate/rekey/re-tokenize flows where feasible and warranted.
- Apply compensating controls: block data access, coarsen outputs, rate-limit.
- Assess statutory notification/remediation duties rather than assuming outcomes.
- Audit root causes, least privilege, and separation of duties.
- Scrub key versions/backups so compromised keys cannot restore.

### 28.2. Never Rush to "Destroy Keys" Before Assessing

Immediate destruction can **break rights/erasure workflows, mandatory retention, or incident forensics**. Coordinate authority, containment, and legal duties. Destruction also fails to retract **exposed plaintexts** or already-linked tokens.

### 28.3. Non-Exported Keys Can Still Be Abused

Attackers compromising workloads authorized to call **KMS HMAC/Decrypt** can batch-compute results without ever extracting raw keys. Monitor **usage events, input volumes, and output behaviors** alongside secret-export alerts.

## 29. Does Key Destruction Make Data Anonymous?

**Never assume so.** Destroying secrets or mappings closes one re-linking path, yet datasets may still hold:

- Rare quasi-identifiers.
- Persistent cross-dataset tokens.
- Linkable access/browser/device metadata.
- Free text containing names.
- Distinctive locations and timestamps.
- Academic results cross-referenceable with public rosters.
- AI outputs retaining identifying facts.
- Mapping/key copies in backups or at vendors.
- Alternate lookup IDs in sibling systems.

### 29.1. Separate Two Questions

1. **Are key material and mappings genuinely unusable/unrecoverable within checked scope?**
2. **Can data still attach to individuals by other reasonable means?**

Passing question 1 never suffices to mark question 2 passed.

### 29.2. Crypto-Erasure and Its Limits

When data exists solely as ciphertext under a dedicated key that is verifiably destroyed, **cryptographic erasure** helps depending on architecture. Still, inspect **plaintext copies, key backups, key reuse, snapshots, caches, logs, and exported results**. For pseudonymized sets, destroying mappings never guarantees anonymization.

### 29.3. Proof of Destruction Must State Scope

"Key removed" reports must specify **key ID/version, storage locations, inspected recovery paths/copies, timestamps, methods, and limitations**—never promising "nobody on Earth can re-identify this".

## 30. Backups, Disaster Recovery, and Legacy Key Resurrection

A tightly hardened production vault fails if mapping backups or KMS metadata carry broader access.

### 30.1. Backup Layers to Inspect

| Layer | Question |
| --- | --- |
| Mapping vault snapshots | Hold `token–identity` pairs? Who can restore? |
| Encrypted data backups | Where sit keys/KEKs; decryptable post-restore? |
| HSM/KMS key material | Backup methods, quorums, aliases, deletion semantics? |
| IaC/config backups | Hold secrets, privileged policies, or role bindings? |
| CI/CD secret caches | Keys/credentials left in build logs/artifacts? |
| Vendor exports | Shared mappings or vendor ability to rebuild? |
| Cold archives | Appropriate retention and deletion? |
| DR environments | Matching prod permissions, or broader analytics/Internet reach? |
| Operator workstations | Key dumps, mapping CSVs, or restore bundles? |

### 30.2. Restores Are Sensitive Privilege Events

Restoring mapping vaults can resurrect previously revoked re-link privileges. Procedures must:

1. Restore into **isolated/quarantined** environments.
2. Replay current **key revocations, policy decisions, retention, and rights states**.
3. Verify zero revoked keys/credentials auto-activate.
4. Verify ACLs, networks, tenants, and purpose scopes.
5. Test using synthetic tokens rather than opening full tables to testers.
6. Reopen production traffic strictly once mandatory gates pass.
7. Reconcile descendants, logs, and sync queues.

### 30.3. What If the Vault Cannot Recover?

Certain legitimate tasks may halt. Maintain a **threat-informed recovery plan** aligned with privacy protection rather than stashing plaintext "spare" mappings on staff drives.

## 31. Break-Glass: Emergency Access Is Never Permanent Authority

Incidents may require re-linking a small set of tokens to notify affected people. **Break-glass** grants temporary out-of-band access under approved emergency criteria.

### 31.1. Recommended Controls

- Explicit emergency criteria—never for routine convenience.
- Strong identity with MFA/step-up auth.
- Case/incident ID and written justification.
- Minimal **data product, tenant, subject count, and output** scope.
- JIT privileges, short TTLs, auto-revocation.
- Independent approval or post-review matched to risk.
- Tamper-evident audits omitting raw mappings.
- Immediate alerts to security/privacy owners.
- Caps on exports/bulk calls.
- Block self-erasing audits or granting unbounded roles.
- Post-incident review and cleanup of created copies.

### 31.2. When Approval Systems Are Down

Pre-define **quorum emergency workflows** with tight bounds—never pass a "secret root password" around chat as break-glass.

### 31.3. Review Data Disclosed Post-Emergency

Even authorized outputs often land in incident docs. Enforce **retention/rights/recipient checks** on those copies rather than assuming incident tools share vault clearances.

## 32. Re-linking and Data Subject Rights

Organizations sometimes re-link to fulfill statutory **access, correction, deletion, restriction, or other rights**. Workflows must verify **requester identity, data scope, controller/processor role, and exemptions**.

### 32.1. Re-linking for Rights Does Not Mean Opening Access to Analysts

A DSAR worker may map `account_ref → analytics_token` to locate records; analytics teams never need `token → all emails and profiles`.

### 32.2. Suggested Flow

~~~mermaid
sequenceDiagram
    participant DS as Data subject
    participant C as Controller/rights team
    participant R as Rights workflow
    participant B as Controlled re-link broker
    participant V as Token vault
    participant D as Pseudonymized datasets
    DS->>C: Statutory request
    C->>R: Verify and determine scope
    R->>B: Case-bound lookup approved
    B->>V: Resolve exact tokens for subject/purpose
    V-->>B: Scoped token references
    B-->>R: Minimum mapping references
    R->>D: Locate/process applicable records
    D-->>R: Scoped outcomes
    R-->>C: Result, exceptions, evidence
    C-->>DS: Compliant response
~~~

### 32.3. Third-Party Checks May Be Needed

Support threads hold details about learners and instructors alike. Re-linking and exporting everything tied to a token risks exposing third-party privacy; apply **redaction and response scoping** per law.

### 32.4. Never Arbitrarily Break Rights Execution

If mappings are the sole index to locate records under active statutory duties, **destroying keys before completing rights workflows** causes failures. Coordinate **data deletion, mapping deletion, and evidence** under valid decisions.

## 33. Deleting Personal Data vs. Deleting Mappings: Which Comes First?

No single order fits every system, yet always avoid:

- Deleting mappings too early so downstream systems **cannot locate tokens** needing action.
- Keeping mappings too long past purpose/obligations, leaving unnecessary re-link exposure.
- Deleting warehouse tokens while vendors retain source identity copies.
- Destroying old key versions needed to reconcile backup restores.
- Rebuilding mappings from logs/ETLs post-disposal.
- Retaining tokenization events sufficient to reconstruct mappings outside the vault.

### 33.1. Suggested Sequence Under Authorized Decisions

1. Confirm scope, obligations, and legal holds.
2. Pull the list of **tokens/descendant references** needing disposal or restriction.
3. Hold **bounded, protected work references** inside the workflow.
4. Execute downstream actions across relevant systems.
5. Reconcile per-system outcomes including external processors.
6. Govern backups/restores to block unauthorized re-ingestion/re-linking.
7. Dispose of vault mappings/keys/crosswalks per approved retention.
8. Retain minimal evidence omitting raw mappings.
9. Re-verify no improper linkage paths survive in test scope.
10. Close the case accurately per facts and law.

### 33.2. Never Promise Instant Physical Deletion of All Backups

Backup lifecycles and **restore reconciliation** alongside access limits may apply based on obligations and technology. Yet backups never excuse keeping active mappings indefinitely.

### 33.3. Deletion Tombstones Can Still Be Personal Data

Ledgers tracking disposed tokens can remain person-linkable. Enforce **purpose/retention/ACLs** so they never turn into permanent identity registries merely to block reimports.

## 34. Mapping and Token Retention Must Be Decided Independently

Pseudonymized data can carry different retention timelines from **mappings**. Never let mappings linger longer merely because "they hold no sensitive content".

| Component | Question to Ask |
| --- | --- |
| Identity source | Retained for which purpose/law? |
| Token mappings | Any lawful re-link or rights support still required? |
| HMAC keys | Used to issue/verify tokens in which domains and versions? |
| DEK / KEK | Any valid ciphertexts still needing decryption/restores? |
| Event logs | Store inputs, tokens, or mappings? |
| Analytics data | Are purpose and analytical windows still active? |
| Recovery copies | Can they resurrect revoked mappings? |
| DSAR evidence | What proves compliance without rebuilding full mappings? |
| Vendor copies | Contracts and subprocessor deletion flows? |
| Incident holds | Active valid holds and exact scopes? |

### 34.1. Avoid "Mappings Outliving All Data" Without Cause

Once data products are disposed and duties end, mapping tables become unnecessary PII copies. Enforce **lifecycle policies** rather than treating vaults as permanent archives.

### 34.2. Avoid "Instant Mapping Deletion" Mid-Reconciliation

DSARs or vendor offboarding may legitimately need mappings during active execution. **Restrict mappings strictly to workflows** and dispose conditionally once complete—never open them to analysts.

### 34.3. Distinct Key Versions Have Distinct Lifespans

Key v1 may stay restricted to reading legacy ciphertexts during transition while v2 is `ACTIVE` for new tokens. Separate **create permissions from read/verify permissions**, never granting full privileges merely because an old key exists.

## 35. Data Exports and Sharing With Processors/Subprocessors

Pseudonymized datasets flow to analytics partners, cloud vendors, email processors, AI providers, or external researchers. Recipients may hold side info enabling re-linking.

### 35.1. Never Ship Mappings Alongside Datasets

Delivering **tokenized datasets and `token↔email` mappings** in one bundle leaves recipient attribution unreduced. Share additional info strictly when **genuinely needed, authorized, and defended**—ideally via restricted brokers.

### 35.2. Contracts Do Not Replace Technical Controls

DPAs/NDAs bind behavior, yet audit **actual payloads, keys, access, retention, logs, subprocessors, support sites, and anti-join defenses**. Never send HMAC keys to vendors simply because contracts are signed.

### 35.3. Sample Data Contract

~~~yaml
outbound_data_contract: learning_research_v2
purpose_id: approved_learning_research
recipient_ref: vetted_research_processor
data_categories:
  - pseudonymized_learning_events
fields_allowed:
  - scoped_random_learner_token
  - synthetic_or_coarse_course_category
  - relevant_event_date_bucket
fields_disallowed:
  - email
  - full_name
  - national_identifier
  - raw_telephone
  - private_support_note
  - global_cross_tenant_user_id
  - mapping_table_or_key_material
controls:
  purpose_scoped_token: required
  row_scope: controller_approved_subset
  re_link_access: not_granted_to_recipient
  retention: per_approved_contract
  onward_sharing: per_approved_conditions
  export_encryption: approved_transport_and_storage
  tests: schema_and_linkability_review
status: example_requires_real_approval
~~~

### 35.4. Recipients Can Re-identify From Other Data

Even without mappings, **very rare courses, timestamps, and scores** match public rosters. Assess the data and recipient capabilities rather than relying solely on contractual "no re-identification" clauses.

## 36. Cross-Border Processing and Re-linking Keys

Pseudonymized data can remain personal data under applicable laws, so **cross-border transfers** must be assessed by conditions and roles rather than skipped because data is tokenized.

### 36.1. Scenarios to Examine

- Pseudonymized datasets in one country, mapping vault in another.
- Processors/subprocessors calling remote detokenization APIs.
- KMS/HSM hosted in a different region from data.
- Support staff abroad holding JIT re-link access.
- Mapping backups replicated to new regions.
- EEA HMAC services invoked by third-country importers.
- Model providers inferring identity from context without mappings.
- Cloud operators able to access both data and key policies.

### 36.2. "Keys Kept in EEA" Does Not Anonymize Data Outside EEA

Evaluate **reasonable means of identification, permissions, contractual roles, linked attributes, and applicable transfer laws**. Regional key separation is an important safeguard that rarely answers every legal transfer requirement alone.

### 36.3. Dedicated Transfer Mechanisms

Where GDPR Chapter V applies, evaluate mechanisms like **adequacy, safeguards/SCCs, TIAs, or conditional derogations**; evaluate Vietnam and other national duties independently per active scope. Never treat HMAC as a "pass" bypassing transfer reviews.

## 37. Key-Less Linkage Risks: Quasi-Identifiers and External Data

Datasets with random `learner_token` values yet retaining **gender, age, class, district, exam date, and scores** still expose individuals whenever a class has one learner in a niche course.

### 37.1. Common Inference Techniques

- **Uniqueness:** rare attribute combinations.
- **Cross-dataset joins:** shared timestamps or behavioral paths.
- **Membership inference:** detecting someone's inclusion in a set.
- **Attribute inference:** deducing sensitive traits from other features.
- **Temporal correlation:** aligning timestamped event chains.
- **Location traces:** matching attendance or login routines.
- **Graph linkage:** identifying via friend, class, or teacher links.
- **Text matching:** names or distinctive phrases in free text.
- **Model output inference:** AI disclosing memorized training facts.

### 37.2. Assess Data Using Realistic Recipient Assumptions

Internal analysts, vetted researchers, and open-data readers wield **vastly different capabilities and auxiliary sources**. Calibrate safeguards to **recipients, incentives, available side info, time/cost, and organizational controls**.

### 37.3. Never Use k-anonymity as an "Anonymous Guaranteed" Stamp

**k-anonymity** curbs singling out over defined quasi-identifiers yet fails against **homogeneity, background knowledge, composition, and linkage**. Alternatives like l-diversity, t-closeness, or differential privacy carry distinct conditions/limits; choose per goal and threat model.

### 37.4. Long Random Tokens Cannot Fix Rare Descriptions

If records read `"sole winner of award X at school Y in week Z"`, attackers need no mapping keys. Apply **data minimization, generalization, suppression, and access controls**.

## 38. Privacy Reviews When Expanding Re-linking

Changes warranting privacy/security reviews:

- Reusing a token in a new purpose.
- Enabling cross-tenant correlation.
- Granting analysts re-link broker calls.
- Raising batch caps or opening bulk APIs.
- Adding mapping sources or importing vendor data.
- Splitting/merging legal entities or transferring controllers.
- Migrating key/token versions.
- Changing ID normalization rules.
- Using data for AI profiling.
- Adding children's/sensitive data.
- Shifting environments, regions, or support sites.
- Exporting pseudonymized data to third parties.
- Adding subprocessors with KMS/token API access.
- Altering retention or mapping destruction rules.
- Logging full broker inputs/outputs.
- Changing backup/DR schemes.
- Introducing deterministic tokens into formerly unlinkable datasets.

### 38.1. Assess Necessity Before Granting Access

Ask first not **"how do we grant access?"** but **"which purpose needs re-linking—can aggregates, yes/no checks, or enclave queries suffice?"**

### 38.2. Reviews Go Beyond Encryption Algorithms

Even with textbook HMAC, sharing **one global persistent token** across data marts and vendors leaves cross-purpose tracking wide open. Inspect **flows and permission models**.

## 39. PIA/DPIA for Re-linking Capabilities

PIAs examine **legitimate interests/needs, proportionality, rights, identification risks, and mitigations**. Where GDPR applies, Article 35 DPIAs are mandatory when processing **is likely to result in high risk** to individual rights and freedoms under defined criteria.

### 39.1. Screening Triggers

- Health or sensitive data categories.
- Children's or vulnerable individuals' data.
- Profiling or AI decisions with significant impact.
- Large-scale behavioral monitoring.
- Joining multiple data products.
- Master keys with cross-tenant blast radius.
- Mass re-identification or bulk exports.
- Sharing with external researchers/vendors.
- Multi-country transfers or subprocessors.
- Attribute-based identifiability even with secure keys.
- Long-lived persistent pseudonyms.
- Token/key designs blocking DSAR/deletion execution.

### 39.2. Write Concrete Risk Statements

~~~text
If [keys/mappings or re-link APIs are misused],
authorized [principals/vendors/attackers] can [tie tokens to identities
or connect behaviors across purposes],
affecting [subject groups],
causing [academic/health disclosure, discrimination, surveillance, or rights denial],
due to [over-broad privileges or auxiliary data].
~~~

### 39.3. Lower-Risk Alternatives

1. Avoid re-linking; export aggregates only.
2. Separate tokens per purpose/tenant.
3. Coarsen time/location granularity.
4. Run joins inside protected enclaves returning minimal results.
5. Use mediated queries instead of vault `SELECT`s.
6. Restrict outputs/batches/rates and audit calls.
7. Purge mappings promptly when no longer needed.
8. Select providers needing zero keys/raw materials.
9. Drop raw free text and rare attributes.
10. Decline use cases unable to meet protective conditions.

### 39.4. Pseudonymization Is a Safeguard, Not a DPIA Replacement

DPIAs cannot merely state `"hashed user_id, risk resolved"`; analyze **additional info, linkability, privileged roles, inference, copies, retention, and harms**.

## 40. Key Access Reviews: Auditing Permissions Over Time

Initially sound privileges drift overbroad as staff transfer, systems evolve, or cases close.

### 40.1. What Access Reviews Must Verify

- Who can **create tokens**?
- Who can **re-link single tokens**?
- Who can **bulk re-link**?
- Who can **decrypt vault backups**?
- Who administers KMS/HSM and key policies?
- Who can **grant roles** or alter approvals?
- Who can export mappings or run direct queries?
- Which service accounts lack active owners?
- Which credentials are long-lived or over-scoped?
- Do any principals read both datasets and vaults?
- Do JIT grants expire automatically?
- Are credentials shared across dev/staging/prod?
- Do vendors/subprocessors hold inappropriate privileges?
- Are emergency break-glass accounts awaiting post-review?
- Are re-link outputs sitting in shared folders?

### 40.2. Do Not Read IAM Policies on Paper Alone

Execute **negative tests** using test principals and synthetic data: analysts cannot view vaults; token issuers cannot export mappings; KMS admins cannot bulk-detokenize; support roles cannot cross tenants.

### 40.3. Post-Deploy Drift

CI checks PRs, yet operators can tweak IAM, grant key rights, or pause audits via consoles. Maintain **runtime configuration inventories and drift alerts**.

## 41. Hard-to-Control Channels: Logs, Crash Dumps, and CI/CD Secrets

Secrets leak in overlooked places:

| Location | Risk | Control Direction |
| --- | --- | --- |
| Application logs | Log `token↔identity`/plaintext post-lookup | Minimal structured logging, redaction |
| Crash dumps | Memory holds keys or batch mappings | Dump protection, tight retention |
| APM traces | Span attributes hold email and token | Source-side allowlists |
| CI pipelines | Secrets in build vars/artifacts | Secrets managers, short-lived identities |
| Developer notebooks | Exported mappings for debugging | Synthetic data, privileged enclaves |
| Support tickets | Tokens + emails pasted into chats | Case refs, minimization/sanitization |
| Screenshots | Mapping UIs visible on screen | Access policies, training, endpoint controls |
| Browser dev tools | Keys or detokenization results client-side | Keep secrets/relink APIs off clients |
| Metrics labels | Persistent emails/tokens in dashboards | Aggregated categories, zero raw IDs |
| Error retries | Raw bodies dumped into DLQs | Minimal envelopes, retention |
| Backup snapshots | Key material or plaintext mappings | Scoped, encrypted, audited recovery |
| Container environments | Secrets in env/crash introspection | Workload identity/secrets policies |

### 41.1. Never Ship HMAC Keys to Browsers or Mobile Apps

Client code gets reverse-engineered. A shared key distributed across devices offers zero reliable secrecy. If client-side tokenization is needed, design around **public token identifiers, backend brokers, or sound cryptographic protocols**—never hardcode master secrets in apps.

### 41.2. Secret Scanning Does Not Replace Runtime Controls

Commit/file scanning catches embedded keys, yet **KMS authorization, workload identity, rotation, and log hygiene** remain vital. Secrets still leak through telemetry without ever hitting Git.

### 41.3. Key Broker Logs Require Retention Limits

Audits are linkable personal data. Never store every re-link event and operator identity indefinitely without valid justification and retention rules.

## 42. Tokenization APIs: Anti-Leak and Anti-Oracle Design

Token-issuing APIs become **email-existence probes** if responses differ between present and absent IDs.

### 42.1. Guardrails

- Caller authentication/authorization.
- Tenant scope derived from trusted principals.
- Approved purposes bound to grants.
- Fixed identifier canonicalization version.
- Strict input schemas and resource quotas.
- Output caps and domain-specific tokens.
- Zero direct mapping enumeration.
- Rate limiting and suspicious candidate probing alerts.
- Uniform error responses hiding membership when inappropriate.
- Zero raw identifiers in logs/URLs.
- Idempotency avoiding duplicate tokens on retries.
- Key version management.
- Region/vendor/contract scoping.
- Negative tests for cross-tenant and bulk calls.

### 42.2. Minimal API Body Sample

~~~json
{
  "request_ref": "synthetic-token-request-041",
  "purpose_id": "approved_learning_analytics",
  "data_product": "progress_events",
  "tenant_ref": "tenant-a",
  "subject_ref": "verified-internal-ref-041",
  "requested_token_version": 3
}
~~~

`subject_ref` can still constitute personal data. Restrict permissions/logs and never trust caller-supplied scopes blindly; derive real tenants/purposes from **trusted authorization/approvals**.

### 42.3. Block Cross-Purpose Mapping Creation via API

If callers can swap `purpose_id` to marketing and fetch tokens for arbitrary subjects, the API enables cross-purpose linking. Verify **the caller is authorized to process that data product for that exact purpose**.

## 43. Re-link Broker Pseudocode: Single-Case Enforcement

~~~javascript
// Illustrative pseudocode; NOT production-ready.
async function controlledRelink(request, trustedContext) {
  const principal = trustedContext.authenticatedPrincipal;
  const approval = await approvalStore.get(request.approvalRef);

  if (!approval || !approval.isCurrent(trustedContext.clock)) {
    return { state: "DENIED", reason: "NO_EFFECTIVE_APPROVAL" };
  }

  if (!trustedContext.policy.permits(principal, approval, request)) {
    return { state: "DENIED", reason: "POLICY_SCOPE_MISMATCH" };
  }

  const effectiveScope = trustedContext.policy.boundScope(approval, request);
  if (effectiveScope.exceedsApprovedMaximum) {
    return { state: "DENIED", reason: "BULK_SCOPE_EXCEEDED" };
  }

  const mapping = await vault.findExactAuthorizedMapping({
    tenantRef: effectiveScope.tenantRef,
    purposeId: effectiveScope.purposeId,
    tokenRef: request.tokenRef,
    tokenVersion: request.tokenVersion
  });

  if (!mapping || mapping.state !== "ACTIVE_FOR_AUTHORIZED_PURPOSE") {
    await audit.writeSanitized(principal, approval, "NO_OUTPUT");
    return { state: "NO_AUTHORIZED_RESULT" };
  }

  const output = outputPolicy.projectMinimumFields(mapping, effectiveScope);
  await audit.writeSanitized(principal, approval, "SCOPED_RESULT");

  return {
    state: "APPROVED_SCOPED",
    fields: output,
    approvalRef: approval.reference
  };
}
~~~

### 43.1. Illustrates Control Flow Only

Production requires **transaction isolation, race-condition safety, revocation, KMS calls, memory scrubbing, side-channel/timing safety, rate/batch enforcement, egress filtering, tenant identity checks, and audit integrity**. Never copy pseudocode verbatim as a secure gateway.

### 43.2. Protect Outputs After Leaving the Broker

Even valid `token→email` APIs lose vault value if responses land in public caches or verbose logs. Enforce **client contracts, encrypted channels, strict no-store headers, and output deletion**.

## 44. Testing Pseudonymization Quality Without Breaking It

QA needs to verify tokenization without holding raw mapping access across environments.

### 44.1. Synthetic Test Fixtures

Build two fake tenants, two purposes, synthetic IDs including colliding local IDs, multiple key versions, and simulated rare traits.

~~~yaml
fixtures:
  tenants: [tenant_a, tenant_b]
  purposes: [learning_analytics, support_service]
  subjects:
    - internal_ref: fake_subject_01
      synthetic_email: person01@example.invalid
    - internal_ref: fake_subject_02
      synthetic_email: person02@example.invalid
  conditions:
    - same_subject_different_purpose
    - same_local_id_different_tenant
    - duplicate_request_retry
    - revoked_key_version
    - stale_approval
    - high_volume_relink
    - auxiliary_linkage_attempt_on_synthetic_data
~~~

### 44.2. Positive Tests

- Tokens generated strictly within authorized scope.
- Valid re-links return minimal approved fields.
- Versioned tokens operate across permitted migration windows.
- DSARs locate exact subject datasets in testing.
- Audits log decisions, counts, and outcomes without raw IDs.

### 44.3. Negative Tests

- Analysts blocked from `SELECT`ing mappings.
- Tenant A blocked from re-linking Tenant B tokens.
- Expired approvals rejected.
- Wrong purposes cannot open mappings.
- Over-limit bulk requests blocked.
- Revoked KMS keys fail out-of-policy calls.
- Tokenization APIs resist email-enumeration oracles.
- Vault backup copies reject developer access.
- HMAC keys stay out of crash logs.
- AI/warehouses contain no automated bridge tables.

### 44.4. Testing Against Real Data Requires Authority

Never probe real identities or public directories without scope/authorization. Use **synthetic auxiliary datasets** and controlled privacy-risk reviews to measure linkability.

## 45. Test Matrix for Key Protection and Re-linking

| Test ID | Scenario | Expected Outcome |
| --- | --- | --- |
| REL-01 | Analyst queries tokenized dataset | Sees strictly needed fields, zero identities |
| REL-02 | Analyst accesses vault | Denied and audited |
| REL-03 | KMS admin tries exporting raw mappings | Denied lacking explicit separate role |
| REL-04 | Identical local ID across two tenants | Tokens/lookups isolated per policy |
| REL-05 | Same subject across two purposes | Cannot trivially join via global token when disallowed |
| REL-06 | Approved single-subject re-link | Accurate, minimal output |
| REL-07 | Expired approval | Denied |
| REL-08 | Requester self-approves | SoD rejects per policy |
| REL-09 | Over-limit batch re-link | Denied and alerted |
| REL-10 | Tampered `purpose_id` in request | Scope mismatch |
| REL-11 | Unauthenticated token API call | Zero data returned |
| REL-12 | Enumerating multiple tokens | Rate/candidate caps and alerts |
| REL-13 | HMAC key leaked in real unit test fixture | Real secrets prohibited; handle as incident if occurs |
| REL-14 | Short unkeyed hash ID | Linkability risk flagged |
| REL-15 | Mapping CSV placed in analytics bucket | Detected/blocked/remediated |
| REL-16 | Vault encrypted while app logs plaintext | Detected/logging stopped |
| REL-17 | Tokens v1/v2 coexist | Lookups honor exact version/purpose |
| REL-18 | HMAC rotation changes tokens | Consumer migration preserves mappings |
| REL-19 | Legacy key revoked | Blocks new token generation on old key |
| REL-20 | Backup restore brings back revoked key | Revocations/restrictions stay enforced |
| REL-21 | Re-link service times out post-result | Never logs/copies full mappings |
| REL-22 | Client passes Tenant B under Principal A | Denied |
| REL-23 | Re-link approval A used on B | Denied |
| REL-24 | Key grant outside JIT window | Fails |
| REL-25 | Emergency break-glass activated | Audited, time-capped, independently reviewed |
| REL-26 | Anomalous bulk detokenization | Alerted and contained per policy |
| REL-27 | Vendor gets tokens alongside raw IPs/logs | Re-identification/linkage risk assessed |
| REL-28 | Data export hides `token↔email` sheet | Caught prior to disclosure |
| REL-29 | DSAR seeks pseudonymized data | Scoped authorized resolution |
| REL-30 | Premature mapping deletion | Workflow blocks false completion claims |
| REL-31 | Data deleted while bridge table lingers | Marked incomplete, remediated |
| REL-32 | Key destroyed while rare quasi-IDs persist | Blocks anonymous label |
| REL-33 | KMS loses availability | Recovery never opens plaintext fallback |
| REL-34 | Browser bundle contains HMAC master key | Build blocked |
| REL-35 | Vault query fails yet API fakes a name | Never fabricates identities |
| REL-36 | Deterministic HMAC matches across tenants | Linkability reviewed; fails if isolation required |
| REL-37 | Vendor adds subprocessor with access | Triggers contract/access/transfer review |
| REL-38 | Re-link audit edited by operator | Tamper evidence/detection triggers |
| REL-39 | Mapping ledger lacks retention | Coverage gap remediated |
| REL-40 | Aggregated data contains rare events | Singling-out risk assessed |
| REL-41 | AI prompt contains `learner_token` + context | Linkability/disclosure assessed |
| REL-42 | Feature store holds global person ID | Data contract violation |
| REL-43 | Key alias points to wrong version | Version binding/tests block silent fallback |
| REL-44 | Ciphertext swaps tenant AAD | Authentication/decryption fails |
| REL-45 | Unmanaged backup key copy | Key inventory gap flagged |
| REL-46 | Re-link output cached publicly | Contained and restricted |
| REL-47 | Vendor offboarding | Revoke grants, reconcile copies/mappings |
| REL-48 | Privacy policy shifts | Re-evaluate scopes and key grants |
| REL-49 | Legal hold on subset | Scoped hold without opening full vault |
| REL-50 | Scanner lacks backup account access | Coverage marked UNKNOWN, never PASS |

### 45.1. PASS Verdicts Need Explicit Scope

Passing a test that sample emails cannot guess v1 tokens **does not prove anonymity**. Key protection tests must pair with **linkage reviews, permissions, copies, and retention**.

### 45.2. Testing Key Management Safely

Never print real keys to consoles to prove they work. Use **test keys, policy simulations, KMS audit metadata, synthetic tokens, and negative grants** inside authorized environments.

## 46. Given–When–Then: Verifying Re-linking Policies

### 46.1. Analysts Lack Access to Additional Information

~~~gherkin
Feature: Pseudonymized analysis is separated from identity resolution

Scenario: Analyst cannot read the token mapping
  Given analyst A may query approved learning analytics data
  And a test learner has a scoped random token
  When analyst A requests token-to-identity mapping
  Then the re-link broker rejects the request
  And the vault does not return identity data
  And a sanitized denial event is recorded
~~~

### 46.2. Approvals Bind Strictly to One Tenant and Purpose

~~~gherkin
Scenario: Approval for tenant A cannot re-link a token of tenant B
  Given a scoped approval permits re-link for tenant A and purpose P
  And tenant B has a different token namespace
  When the requester submits a token belonging to tenant B
  Then the broker denies access without revealing identity
  And no cross-tenant mapping is released
~~~

### 46.3. Preventing Bulk Operation Abuse

~~~gherkin
Scenario: A single-subject approval cannot be expanded to bulk lookup
  Given an approval permits one synthetic subject
  When a caller submits a batch of many unrelated tokens
  Then the request fails the approved volume and scope checks
  And the audit contains no raw token-to-email list
  And suspicious behavior may alert the responsible owner
~~~

### 46.4. Key Rotation Never Exposes Public Bridges

~~~gherkin
Scenario: Token version migration remains inside the controlled boundary
  Given pseudonym version v1 must be migrated to v2
  And a protected migration broker has an approved plan
  When the migration runs on synthetic records
  Then only the approved broker can resolve v1-to-v2 mappings
  And analytics users cannot read a public crosswalk table
  And old key and mapping retirement are tracked as separate outcomes
~~~

### 46.5. Key Destruction Is Not Proof of Anonymity

~~~gherkin
Scenario: Destroying a mapping key does not automatically declare anonymization
  Given a synthetic dataset contains stable tokens and rare event patterns
  And the mapping key is reported destroyed within a verified scope
  When privacy assessment evaluates identifiability
  Then alternative linkage and auxiliary information risks are assessed
  And the dataset is not labelled anonymous solely due to key destruction
~~~

### 46.6. Restores Never Reopen Revoked Privileges

~~~gherkin
Scenario: Restoring an old vault backup preserves current revocation
  Given an old backup contains a retired mapping generation
  And key access was revoked under a current policy
  When the vault is restored into a quarantined test environment
  Then current key policies, grants and rights states are reconciled
  And restricted mappings are not made broadly accessible
  And production access waits for authorized verification
~~~

### 46.7. Key Access Does Not Equal Purpose Approval

~~~gherkin
Scenario: A workload authorized by KMS lacks approval for mass re-link
  Given workload S has a narrowly scoped cryptographic permission
  And no valid bulk re-link case exists
  When S requests mass identity resolution
  Then the application policy denies the action
  Even if a cryptographic operation would be technically possible
  And the incident or anomaly review workflow is triggered as appropriate
~~~

## 47. Case Study: EduLink Analyzes Progress Without Exposing Identity

### 47.1. Fictional Context

**EduLink** provides a learning platform for multiple schools. Each school may act as controller for certain educational activities; EduLink may act as processor depending on relationships and purposes. Analytics wants **completion rates by course and timeframe** without seeing individual learner names or emails.

Current architecture includes:

- Identity service holding account IDs and emails.
- Profile database holding study info, support notes, and scores.
- Event collector streaming progress into the warehouse.
- BI dashboards for data analysts.
- Support CRM and email vendor.
- KMS and secret manager.
- Data science notebooks and ML feature store.
- DSAR/deletion workflow.
- Backup/DR and analytics export processes.

### 47.2. Flawed Initial Design

Data engineers compute **`SHA-256(email)`** as a universal pseudonym across marketing, support, and learning analytics. Emails remain guessable via dictionaries; persistent hashes join datasets everywhere. Worse, legacy key mappings leak into operational CSVs.

### 47.3. Initial Threat Model

| Finding | Observation | Impact |
| --- | --- | --- |
| EL-01 | Unkeyed email hash | Candidate matching and membership inference |
| EL-02 | Shared ID across three purposes | Joins study and marketing behavior needlessly |
| EL-03 | Analytics export hides email column | Direct re-identification |
| EL-04 | Support API calls `token→email` sans case | Mass lookup |
| EL-05 | KMS role reads both vault and warehouse | Wide blast radius |
| EL-06 | Tokens in event URLs/logs | Cross-service linkage |
| EL-07 | Mapping backup in staging readable by devs | Additional info leak |
| EL-08 | Key rotation only renamed aliases | Old material/grants linger |
| EL-09 | Re-link audit logs full token/email | Spawns sensitive copies |
| EL-10 | Extremely rare class data | Infers identity despite safe keys |
| EL-11 | DSAR deletes profile only, lacking vector mappings | Incomplete rights execution |
| EL-12 | ML vendor gets tokens + source document IDs | Inference via metadata and retention |

### 47.4. Replacement Design: Purpose-Scoped Random Tokens

~~~mermaid
flowchart LR
    A[Identity source] --> B[Controlled token issuer]
    B --> C[(Encrypted mapping vault)]
    B --> D[Learning analytics token]
    B --> E[Support-specific token]
    B --> F[Other purpose token if authorized]
    D --> G[(Analytics events/warehouse)]
    E --> H[(Support processing)]
    F --> I[(Separate recipient)]
    J[Authorized rights/incident case] --> K[Re-link broker]
    K --> C
    K --> L[Minimum scoped identity result]
    M[KMS/key policies] --> C
~~~

**Decision:** Learning analytics uses dedicated random tokens per tenant/purpose; support uses separate aliases; no global tokens are issued. Mappings sit encrypted inside the vault. KMS and access reviews isolate privileges. Re-link brokers return strictly **`subject_ref`** needed for rights or approved actions.

### 47.5. Minimizing Fields at the Source

A statistical event:

~~~json
{
  "learner_analytics_token": "synthetic-token-7a9e",
  "tenant_ref": "tenant-a",
  "course_category": "general-studies",
  "event": "lesson_completed",
  "event_time_bucket": "2026-11-30"
}
~~~

Fields to review per purpose: **exact timestamps, class IDs, rare courses, device IDs, and free text**. In tiny groups, even `course_category` plus date poses inference risks. Never treat the JSON above as universally safe without evaluation.

### 47.6. Sample Permissions

- Analyst: queries data mart per role/tenant; blind to identity sources and mappings.
- Token issuer: issues tokens for approved products/purposes; never exports vault.
- Key custodian: operates KMS lifecycle; blocked from raw analytical datasets.
- Re-link broker: enforces case, tenant, purpose, outputs, JIT, and audits.
- Privacy/legal: evaluates bases, impacts, rights, and exemptions.
- Security: monitors key grants, logs, and anomalies.
- Controller/customer owner: decides within their controlled processing scope.

### 47.7. How Does DSAR Still Work?

Upon statutory learner requests, rights teams verify subject/authority; brokers query **mappings for exact tenants and relevant products**, returning refs to orchestrators updating warehouses, search, AI features, and vendors. Analysts never see emails; mapping deletion runs strictly after downstream cleanup per valid decisions.

### 47.8. Go/No-Go Conclusion

**Do not go live** if warehouses keep `token→email` bridges, analysts `SELECT` mappings, client code holds HMAC keys, cross-tenant joins lack review, or tiny classes identify people out of scope. Once controls verify cleanly, record **pseudonymized datasets as personal data while linkable**, avoiding arbitrary anonymous labels.

## 48. Sub-Case: HMAC Key Leaked Without Any Vault Compromise

### 48.1. Scenario

A team uses **`HMAC(email)`** for analytics tokens. The key slips into CI environments and prints in logs. Responders argue "there is no vault, only HMAC, so nobody can read identities."

### 48.2. Why Is This Conclusion Weak?

Anyone holding the key plus candidate email lists computes HMACs per candidate and matches dataset tokens. Neither a decrypt API nor a mapping table is required. If reused across purposes, tokens form a **cross-dataset linkage bridge**.

### 48.3. Analysis Required

1. Key version and scope of generated tokens.
2. Where the key appeared, when, and who could view logs.
3. Whether tokenized datasets leaked or who accesses them.
4. Whether input domains are small or easily collected.
5. Whether HMAC domain separation isolates tenants/purposes.
6. Whether datasets carry sensitive attributes or rare patterns.
7. Whether raw identifiers/candidate sets exist elsewhere.
8. Whether key backups, caches, dev copies, or grants exist.
9. Appropriate containment/rotation techniques.
10. Statutory incident evaluation, notification, and remediation duties.

### 48.4. Mitigations

- Plug CI/log leaks; revoke secrets/grants per incident playbooks.
- Halt anomalous HMAC calls.
- Assess linkability of **previously exposed datasets**; fresh keys never erase attackers' copies.
- Migrate tokens and purposes to safer designs where needed.
- Reduce data/linkability and re-check ongoing processing conditions.
- Keep keys and raw tokens out of incident tickets.
- Verify key-scope and log-hygiene tests.

## 49. Sub-Case: Analyst Holds Valid Key Yet Misuses Purpose

### 49.1. Scenario

An analytics service receives tokenization API access for technical support reports. It shares the same HMAC key and the API ignores purpose checks. Analysts compute tokens from CRM emails and join them with warehouse histories to infer customer study habits.

### 49.2. The Flaw Is Not Purely Cryptographic

No key was "hacked"; **authorization and purpose isolation** failed. Root causes include:

- Over-broad KMS roles.
- App checks principal only, ignoring purpose/case.
- Global tokens across services.
- Missing rate limits/volume alerts.
- Over-broad broker outputs.
- Missing reliable audits.
- Self-approving permission users.

### 49.3. Redesign

Use **purpose-scoped tokens**, brokers validating **principal, approval, case, tenant, and output**, rate caps, and independent reviews. Where identities are unneeded, prefer **aggregates** over building join rights.

## 50. Sub-Case: Early Mapping Deletion Breaks Rights Execution

### 50.1. Scenario

Expired data is slated for deletion. Security purges the mapping vault first, thinking it quickly yields an anonymous dataset. Yet the warehouse keeps pseudonymized events and the AI feature store keeps personal labels. Rights workflows can no longer locate descendants.

### 50.2. Risks

- Loss of ability to identify records tied to a subject.
- Inability to reconcile requested deletions.
- Uncertainty over lingering identity/crosswalk copies at vendors.
- Datasets remain identifiable via quasi-identifiers, failing true anonymity.
- Systems must log unknown/coverage gaps.
- Restoring old backups resurrects mappings out of policy.

### 50.3. Redesign

1. Confirm lawful disposition and retention decisions.
2. Map all identity-mapping dependencies and copies.
3. Use re-link brokers to collect **minimal references** for deletion tasks.
4. Process/restrict linked data products.
5. Audit vendors/backups/restores.
6. Dispose of mappings/keys strictly within valid scope.
7. Re-assess residual re-identification risk on datasets.
8. Log safe evidence and document unknown limitations.

**Takeaway:** Lifecycles demand **dependency ordering**—never treat deleting keys first as discharging final obligations.

## 51. Sub-Case: DR Key Restore Reopens Revoked Privileges

### 51.1. Scenario

A rotation revoked HMAC v1 and tightened access. After an outage, ops restores vault configs and KMS grants from an old backup. A support account barred under current policy regains access to legacy re-link APIs.

### 51.2. Root Cause

- Configs restored **without reconciling current policies/revocation states**.
- KMS grants and application approvals not validated together.
- Legacy token endpoints lacked expiry/disable switches.
- DR tests checked only HTTP 200 rather than negative authorization.
- No owner audited the re-link broker post-restore.

### 51.3. Remediation

~~~mermaid
flowchart TD
    A[Restore isolated vault/key environment] --> B[Load current policy and revocation ledger]
    B --> C[Reconcile grants and key statuses]
    C --> D[Test purpose, tenant, JIT and SoD controls]
    D --> E[Check raw mapping and logs isolation]
    E --> F[Verify synthetic old/new tokens]
    F --> G{Mandatory tests pass?}
    G -->|No| H[Keep quarantined, remediate]
    H --> B
    G -->|Yes| I[Authorize production opening]
~~~

### 51.4. Takeaway

**Data recovery and privilege recovery require separate checks.** Never resurrect old key grants simply because backups restored cleanly.

## 52. Operational Runbook: Suspected Mass Re-linking

Monitoring flags 60,000 re-link calls in minutes from a principal previously handling single-subject DSARs.

### 52.1. Step 1 — Detect and Verify

- Does the signal reflect legitimate batch work or logging bugs?
- Which principal, service identity, purpose, case, and tenant?
- Which key versions, endpoints, and operations?
- Counts of succeeded/denied/unknown requests?
- Multiple data products or controller scopes impacted?
- Did personal data leave via APIs, logs, or exports?

Never embed raw mappings in alerts to "prove the anomaly".

### 52.2. Step 2 — Risk-Based Containment

- Cap or revoke temporary re-link grants.
- Isolate suspected workloads/tokens.
- Block bulk endpoints within affected scope.
- Keep lawful DSAR routes alive via alternate paths if safe.
- Preserve minimal audits and evidence.
- Never destroy keys or wipe vaults before assessing impact and recovery.

### 52.3. Step 3 — Assess Scope and Impact

- Were keys exported or merely invoked?
- Where did outputs travel?
- Were out-of-scope tokens/identities queried?
- Risks of singling out, inference, or disclosure?
- Which learners/tenants are potentially impacted?
- Any impact on children's/sensitive data?
- Statutory or contractual notification duties?
- Must processors/subprocessors coordinate?

### 52.4. Step 4 — Remediate

- Patch authorization and purpose/tenant bindings.
- Revoke grants and rotate secrets as appropriate.
- Re-tokenize or curb joinability if warranted.
- Purge/contain downstream generated copies/outputs.
- Reconcile logs, backups, queues, and vendor copies.
- Add negative tests and anomaly detection.
- Review SoD and break-glass workflows.
- Assign owners, deadlines, and evidence.

### 52.5. Never Abuse Incidents for Unlimited Access

Incident responders require scoped JIT access—never exporting full mappings for all learners merely because "we are investigating".

## 53. RACI for Re-linking Keys and Additional Information

The table below is a **suggested operational responsibility model**, never replacing statutory or contractual controller/processor/DPO duties.

| Activity | Data/Purpose Owner | Privacy/Legal | Security/Key Custodian | Vault/Engineering | Re-link Operations | Independent Auditor |
| --- | --- | --- | --- | --- | --- | --- |
| Define re-link use cases | **A/R** | C | C | C | C | I |
| Assess lawful conditions/rights | A per authority | **R/C** | C | I | C | I |
| Design token scheme | A | C | **R** | **R** | C | C |
| Decide purpose/tenant isolation | **A** | R/C | C | R | C | I |
| Provision/manage KMS keys | I | C | **A/R** | R/C | I | C |
| Govern mapping vault | A | C | R/C | **R** | C | C |
| Approve re-link cases | A per authority | **R/C** | I | I | C | I |
| Execute scoped re-links | I | C | C | R | **R** | I |
| Approve bulk exceptions | **A** | **R/C** | C | C | I | C |
| Rotation and migration | A business risk | C | **R** | **R** | C | C |
| Revocation / incidents | C | C/R | **R** | R | R/C | C |
| DSAR / deletion coordination | A per role | **R/C** | C | R | R | I |
| Vendor / subprocessor reviews | A | R/C | C | C | C | I |
| Access reviews and audits | A | C | R | R | C | **R** |
| Key destruction / retirement | A data decision | R/C | **R** | R | C | C |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Concrete workflows should designate one final accountable owner plus independent approvers where risk requires.

### 53.1. Separate Three Capabilities

**Deciding why re-linking is needed**, **executing re-link queries**, and **managing/revoking keys** demand clear boundaries. Automated services can handle valid lookups cleanly without letting operators self-approve full-vault reads.

### 53.2. Small Teams Still Need Controls

Lean organizations can combine **peer-independent approvals across distinct roles, JIT grants, automated policies, tamper-evident logs, and post-reviews**—avoiding any unmonitored single individual holding data, keys, and audits simultaneously.

## 54. Metrics and Monitoring for Re-link Programs

| Metric | Helps Detect | Limitation |
| --- | --- | --- |
| % data products with token policy & owner | Scope coverage | Does not prove effectiveness |
| Datasets using global stable IDs needlessly | Linkability risk | Must check actual business need |
| Principals with detokenize rights | Exposure surface | Separate JIT/case-bound grants |
| Grants lacking expiration | Privilege debt | Needs cleanup or formal exception |
| Bulk re-link operations | Mass access | Some may be valid case-approved jobs |
| Re-link volume per principal/tenant | Anomaly detection | Never log raw identities |
| Denied wrong-purpose requests | Policy enforcement | May reflect misconfigurations |
| Denied cross-tenant requests | Isolation efficacy | Inspect root causes |
| % approvals bound to case and field scope | Governance | Fake approvals do not make use lawful |
| % key versions with explicit lifecycles | Key hygiene | Retired does not equal destroyed |
| Mapping exports outside vault | Shadow copies | Must reconcile runtime |
| Plaintext leaks in logs | Minimization failures | Detectors miss edge cases |
| % backup restores preserving revocations | Recovery safety | Verify per version |
| DSAR failures from missing token maps | Rights effectiveness | Scope must be recorded |
| Key rotations with verified consumer migration | Lifecycle | Key rotation alone is insufficient |
| Shared HMAC token domains | Cross-purpose linkage | Check business necessity |
| Unassessed vendor locations/subprocessors | Chain visibility | Does not auto-confirm breach |
| % valid PIA/linkage reviews | Risk coverage | Conditions evolve |
| Break-glass cases awaiting post-review | Emergency risk | Needs owner |
| Scan access/coverage gaps | Confidence | Unknown never equals zero |

### 54.1. KPIs Must Not Increase Personal Data Collection

Measure mass re-links via **counts, roles, purpose, case metadata, policy version, and outcomes**—never store every resolved email inside a new KPI dashboard.

### 54.2. Never Hide Consequences Behind High Pass Rates

If 99% of tokens are isolated yet the remaining 1% involves children's data with mappings sitting in public object storage, risk remains severe. Triage by **sensitivity, identifiability, recipients, and human impact**.

## 55. Evidence Record Template for a Re-link Request

~~~yaml
relink_case: synthetic-rights-case-041
controller_scope: tenant_a
purpose: learner_rights_response
decision:
  policy_version: relink-policy-v4
  approval_ref: protected_approval_reference
  reviewer_role: authorized_privacy_workflow
  validity: case_bound_and_time_limited
data:
  product: progress_events
  token_version: 3
  requested_subject_count: 1
  authorized_subject_count: 1
  mapping_source: protected_token_vault
execution:
  caller_principal_ref: protected_workload_identity
  broker_version: relink-broker-v7
  key_reference: hmac_or_vault_key_alias_v3
  output_fields:
    - authorized_subject_reference
  state: VERIFIED_SCOPED
  result_delivery: protected_rights_workflow
audit:
  event_ref: sanitized_relink_event
  raw_identity_stored: false
  key_material_stored: false
retention:
  evidence_policy: separately_approved
limitations:
  - downstream_data_scope_verified_by_separate_rights_adapters
  - no_claim_of_anonymity_from_pseudonymization_alone
status: example_requires_real_evidence
~~~

### 55.1. Do Not Treat Placeholders as Real Assurance

`VERIFIED_SCOPED` holds meaning solely when audits and outcomes reconcile in authorized production systems. References here are purely synthetic structural examples.

### 55.2. Separate Key Evidence From Authorization Evidence

A **KMS access event** proves crypto invocation; an **approved case** proves reviewed rationale and scope; a **broker outcome** proves what left the boundary. Accountability requires joining all three without substituting one for another.

## 56. Implementation Checklist for Protecting Re-linking Keys

### A. Purpose Specification and Design

- [ ] Specific purpose requiring pseudonymization and processing conditions assessed.
- [ ] Considered effective aggregation/anonymization where re-linking is unneeded.
- [ ] Attributes remaining indirectly identifying explicitly defined.
- [ ] Threat model covers singling out, linkability, inference, candidate matching.
- [ ] Token mappings, key material, API grants, and bridge tables classified.
- [ ] Purpose/tenant/data-product isolation designed.
- [ ] Mechanisms block unneeded global persistent IDs.
- [ ] Standard algorithms/libraries and proper secret custody selected.
- [ ] Never confuse HMAC with encryption or public hashes with secrecy.
- [ ] Pseudonymized data never labeled anonymous unassessed.
- [ ] Privacy-by-design and data minimization enforced at source and output.

### B. Engineering and Access Control

- [ ] Mapping vault isolated from analytics across distinct boundaries.
- [ ] Unneeded emails/identities excluded from data marts.
- [ ] KMS/HSM policies restrict operations and principals.
- [ ] HMAC keys, DEKs, KEKs, and API credentials separated by function.
- [ ] Zero hardcoded secrets in code, browsers, or mobile apps.
- [ ] Least privilege, purpose/tenant ABAC, and JIT enforced.
- [ ] Risk-tiered separation of duties for re-linking.
- [ ] API brokers enforce approvals, scope, output minimization, rate limits, and versions.
- [ ] Unrestricted mapping enumeration blocked.
- [ ] Negative tests cover wrong-tenant/purpose and batch abuse.
- [ ] Re-link outputs kept out of public caches/logs.
- [ ] Audit metadata minimized and tamper-protected.
- [ ] Raw mappings excluded from CI, DLQs, crash dumps, and incident reports.

### C. Lifecycle, Recovery, and Incidents

- [ ] Key/token/mapping versions and inventories maintained.
- [ ] Downstream rotation/rekey/migration plans prepared.
- [ ] Legacy keys restricted strictly to policy and timeframe.
- [ ] Revocation and key-compromise runbooks ready.
- [ ] Backup/recovery protections cover vaults, key grants, and aliases.
- [ ] Restores replay current restrictions, rights, and revoked grants.
- [ ] Key destruction reports state scope without auto-claiming anonymity.
- [ ] Retention set for mappings, bridge tables, audits, and re-link outputs.
- [ ] Disposal sequence coordinates DSARs and downstream mappings.
- [ ] Break-glass enforces scope, JIT, and post-reviews.
- [ ] Monitoring flags bulk/mass re-links, anomalies, and credential abuse.

### D. Sharing, Assessment, and Evidence

- [ ] Vendors/subprocessors receive zero keys/mappings unless needed and authorized.
- [ ] Contract/data-flow/transfer reviews completed for relevant flows.
- [ ] PIA/DPIA executed per statutory criteria and real risk.
- [ ] Quasi-identifiers, rare events, and auxiliary datasets tested.
- [ ] Data contracts cap fields and recipients.
- [ ] Case-bound audits cover every re-link.
- [ ] Metrics run without copying raw personal data into dashboards.
- [ ] Reviews trigger upon purpose, tenant, AI, SDK, key, or location changes.
- [ ] Verifiable evidence retained with unknowns explicitly logged.
- [ ] "Anonymous" never used as marketing spin while identifiability persists.

## 57. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Replacing `user_id` with a token anonymizes data." | Tokens can still be linked and identified. |
| "Deleting mappings guarantees anonymous data." | Quasi-identifiers and copies remain identifying. |
| "HMAC can decrypt back to emails." | HMAC is keyed one-way; vulnerable to candidate matching. |
| "Hashing emails with SHA-256 is enough." | Email domains and linkability remain substantial. |
| "Public salts completely stop dictionary attacks." | Salts are not secrets; check threat models. |
| "Base64 or simple ciphers are safe pseudonymization." | Trivial to invert. |
| "Random tokens act as data-access passwords." | Identifiers differ from authentication/authorization. |
| "Only AES keys count as re-linking keys." | Mappings, secrets, bridges, grants, and side info matter equally. |
| "Putting the vault in a separate DB makes it safe." | Permissions, networks, logs, and access must also isolate. |
| "KMS/HSM automatically enforces business purpose." | KMS protects key ops, never replacing privacy policy. |
| "KMS admins hold high privileges so they can view identities." | Key administration and data re-linking must stay split. |
| "One global pseudonym across uses is convenient and safe." | Enables unintended joins and profiling. |
| "Global tokens hide emails so zero risk exists." | Linkability and inference still cause harm. |
| "If we don't know who owns a token, it's not personal data." | Assess identifiability via reasonable means. |
| "Keeping keys in Region A anonymizes Region B datasets." | Key residency is only one control and transfer factor. |
| "Vault encryption stops analysts with `SELECT` and decrypt grants." | Read/join privileges still expose data. |
| "Login rate limits suffice against mass re-linking." | Throttle cryptographic operations and outputs too. |
| "For DSARs, open the vault to the whole rights team." | Use scoped brokers and case-bound access. |
| "Once vendor contracts are signed, send HMAC keys." | Check necessity, roles, terms, and technical protection. |
| "Encrypted data marts need no minimization." | Encryption never replaces field/purpose limits. |
| "Deleting keys erases all data." | Plaintext copies, backups, crosswalks, and inferences linger. |
| "Retired keys mean destroyed key material." | Retirement, revocation, and destruction are distinct states. |
| "One rotation re-secures previously leaked tokens." | Historical tokens/datasets stay linkable. |
| "Leaked HMAC keys carry zero risk lacking vaults." | Attackers probe candidate identifiers. |
| "Vault backups need weaker IAM controls." | Backups retain mappings or key recovery paths. |
| "Restoring old key grants is normal during recovery." | Re-apply current policies and revocations. |
| "Break-glass lets responders keep permanent access." | Emergency access needs scope, TTL, and post-review. |
| "Engineers can self-approve bulk re-links to debug." | Risk-tiered authority and SoD apply. |
| "Best audits log every `email–token` pair." | Creates duplicate sensitive mapping stores. |
| "Auditing is impossible without logging mappings." | Log case/approval/outcome metadata instead. |
| "Vendor security certificates prove zero re-identification." | Check auxiliary data, permissions, and purposes. |
| "k-anonymity always proves anonymity." | Fails against auxiliary knowledge, homogeneity, composition. |
| "128-bit random tokens eliminate rare-event risk." | Token length never removes quasi-identifiers. |
| "DSARs do not apply to pseudonymous warehouses." | Evaluate law and case-level linkability. |
| "Always delete mappings ahead of all data copies." | Breaks rights execution and disposal tracing. |
| "Keep mappings forever for recovery convenience." | Enforce justified retention and purpose limits. |
| "Tenant A approvals work for Tenant B." | Scopes, roles, and contracts differ. |
| "Key IDs in logs prove lawful re-linking." | Require decision, authorization, and outcome records. |
| "Without hackers, out-of-purpose re-linking is harmless." | Insiders and improper authorized use cause real harm. |
| "No PIA needed once HMAC is active." | Linkage, profiling, and personal impacts still apply. |

## 58. Self-Check Questions

**Question 1.** Must a re-linking key always be an AES decryption key?

**Hint:** No. Mapping tables, bridges, HMAC secrets, API capabilities, or auxiliary datasets all enable linkage.

**Question 2.** What does GDPR Article 4(5) require for additional information under pseudonymization?

**Hint:** Keep it separately and apply technical/organizational safeguards preventing direct attribution without that information.

**Question 3.** How can unkeyed `Hash(email)` be attacked?

**Hint:** Candidate matching / dictionary attacks using likely email lists.

**Question 4.** Why can HMAC tokens still be linked despite lacking direct "decryption"?

**Hint:** Anyone holding the key and candidate lists can compute and compare tokens.

**Question 5.** Is a random token automatically safe inside profile URLs?

**Hint:** No. Token identifiers never replace auth; URLs, caches, and logs leak them.

**Question 6.** Why generate distinct tokens per purpose/tenant?

**Hint:** Reduces out-of-purpose joins and profiling.

**Question 7.** A mapping vault is encrypted at rest yet all analysts hold `SELECT` and decrypt grants. Is protection solid?

**Hint:** No; needs least privilege, brokers, key-usage limits, and SoD.

**Question 8.** Does KEK rotation always alter HMAC tokens?

**Hint:** No; depends on which key rotated and how tokens derive.

**Question 9.** An HMAC key leaks without any mapping table. Is identification risk zero?

**Hint:** Candidate matching remains risky whenever inputs are guessable and token sets accessible.

**Question 10.** Does deleting an old key automatically delete every backup holding it?

**Hint:** No; verify recovery copies and destruction semantics.

**Question 11.** Why keep `v1→v2` bridges out of data warehouses?

**Hint:** Lets analysts link generations, weakening unlinkability.

**Question 12.** For DSARs, should rights analysts browse the vault freely?

**Hint:** No; use scoped broker mappings bound to permissions and cases.

**Question 13.** Data lacks mappings yet holds ultra-rare grades/classes. Is it definitely anonymous?

**Hint:** No. Quasi-identifiers and side info still identify.

**Question 14.** Do HSM-guarded keys stop apps from logging decrypted plaintext?

**Hint:** No. Outputs, memory/logs, and app permissions require separate controls.

**Question 15.** Should KMS key admins and data analysts share full overlapping rights?

**Hint:** Avoid needlessly; enforce separation of duties and independent checks.

**Question 16.** What details should anomalous batch re-link alerts capture?

**Hint:** Principal, case, purpose, tenant, counts, status, and minimal evidence—never log names.

**Question 17.** If DSARs have not located all downstream tokens before vault mappings vanish, what breaks?

**Hint:** Loses capability to honor obligations and reconcile copies; use dependency-aware deletion.

**Question 18.** A vendor receives tokens yet knows rich timestamps/locations. Can they deduce individuals?

**Hint:** Possibly; depends on auxiliary data and rarity.

**Question 19.** What separates retired, revoked, and destroyed keys?

**Hint:** Normal end of active use, terminated usage rights, and verified destruction of key material are distinct states.

**Question 20.** Beyond checksums, what must vault backup restores validate?

**Hint:** Current key grants, revocations, purpose/tenant policies, rights states, audits, and out-of-scope re-link blocks.

**Question 21.** When are aggregates preferable to pseudonymized row-level data?

**Hint:** When goals need only summary metrics without per-person linkage.

**Question 22.** Does storing keys in an approved region exempt datasets from international transfer duties?

**Hint:** No. Evaluate recipients, processing, identifiability, and applicable law.

**Question 23.** Why must audits exclude full `token↔email` mappings?

**Hint:** Turns audits into a shadow re-linking store, inflating risk and retention debt.

**Question 24.** Does high k-anonymity on a few columns prove individuals cannot be inferred?

**Hint:** No. Account for background knowledge, query combinations, and remaining attributes.

## 59. Capstone Exercise: Designing RelinkGuard for LearnMesh

**Hypothetical context:** **LearnMesh** serves schools, enterprises, and training providers. Data spans accounts, grades, progress, submissions, support tickets, sensitive accessibility files, behavior events, AI prompts, and analytics. Some schools act as controllers for specific activities while LearnMesh acts as processor; other activities require separate evaluation.

System components:

1. Identity service (emails, account IDs).
2. Profile relational DB.
3. Current token issuer and mapping vault.
4. Analytics warehouse.
5. BI dashboards and analytics notebooks.
6. Support CRM.
7. Email provider and subprocessors.
8. Model API and vector store.
9. Centralized logs/APM.
10. KMS/HSM and secrets manager.
11. Backups/PITR and DR.
12. DSAR/deletion and retention workflows.
13. Web/mobile SDKs.
14. Data exports and research partners.
15. CI/CD, IAM, and incident response.

### Current Flaws

- **`SHA-256(email)`** serves as `learner_id` across every purpose.
- Analysts freely join warehouse tables with support CSVs.
- Mapping tables back up into staging buckets.
- KMS admins read both data marts and mappings.
- Token issuers accept unverified tenant/purpose fields from request bodies.
- Support agents bulk-detokenize without cases.
- Logs record emails alongside tokens during API lookups.
- AI vendors receive global IDs and raw chat prompts.
- Legacy HMAC keys linger in build-runner env vars.
- Old key aliases were renamed without verifying material revocation.
- Written privacy policies limit purpose, yet data marts hold `v1/v2` bridges.
- DSARs lack `source-to-token` mappings for vector indexes.
- Backup restores reactivate legacy key grants.
- Research partners receive tiny cohorts and granular timestamps.
- A controller demands tenant isolation while global keys remain shared.
- Someone plans to delete mappings to "achieve anonymization".
- Incident response permissions for emergency re-linking remain unassessed.

### Practical Tasks

1. **Role assessment:** Assign controller/processor roles per purpose; flag uncertain cases.
2. **Data inventory:** List data products and fields capable of identifying/inferring individuals.
3. **Linkability threat model:** List at least ten key-based and key-less re-linking paths.
4. **Define scopes:** Propose purpose/tenant/data-product token namespaces.
5. **Choose token mechanisms:** Compare vault-backed random tokens vs. keyed HMAC per need; state trade-offs.
6. **Map additional information:** Include mapping tables, secrets, bridge tables, support metadata, logs, and backups.
7. **Trust boundaries:** Diagram identity zone, tokenization zone, pseudonymized zone, and broker.
8. **KMS/HSM policy:** Separate key custodians from re-link authorizers; restrict operations.
9. **Vault schema:** Define minimal metadata and data strictly excluded from storage.
10. **Token API:** Design schemas, trusted contexts, idempotency, rate limits, and enumeration defenses.
11. **Re-link broker:** Specify approvals, cases, tenants, purposes, outputs, JIT, and audits.
12. **SoD/RACI:** Who requests, reviews, approves, executes, audits, rotates keys, and handles incidents?
13. **Cross-purpose controls:** Block out-of-scope marketing/support/learning joins.
14. **Cross-tenant isolation:** Test identical local IDs across two schools.
15. **Data minimization:** Trim analytics events strictly to necessary fields.
16. **Rare attributes:** Analyze re-identification via small classes and timing.
17. **Encryption design:** Pick AEAD/envelope/key refs; eliminate hardcoded secrets.
18. **Key inventory:** Design a registry holding zero raw key material.
19. **Rotation plan:** Migrate from global pseudonyms to purpose-scoped v2.
20. **Re-key and rollback:** Handle dual-reads, legacy tokens, and mid-flight failures.
21. **Compromise response:** Detail actions when HMAC keys leak via CI logs alongside shared tokenized data.
22. **Revocation:** Distinguish disabled keys, removed aliases, and destroyed material.
23. **Backup restores:** Prevent restoring revoked grants/rights.
24. **DSARs:** Locate a learner's pseudonymized records via scoped brokers.
25. **Deletion ordering:** Clean descendant copies prior to lawful mapping disposal.
26. **Vendor sharing:** Write a research-processor data contract excluding mappings/keys.
27. **Cross-border assessment:** Analyze dataset, vault, vendor locations, and remote access under law.
28. **PIA/DPIA:** Detail five learner harms and mitigations.
29. **Incident drill:** Respond to 60,000 anomalous re-link calls.
30. **Monitoring:** Pick at least ten KPIs covering grants, purpose violations, linkability, and key lifecycles.
31. **Test plan:** Write at least 25 positive/negative/failure/recovery test cases.
32. **Evidence:** Design case-bound audit records free of raw email/token mappings.
33. **Go/no-go:** Define conditions halting rollout or keeping data marts from analysts.
34. **Reflection:** When should re-linkable pseudonymization give way to aggregates or other approaches?

### Suggested Deliverables

- **Threat model** covering additional info and linkage attacks.
- **Trust boundaries diagram** (Mermaid) for vault, KMS, and broker.
- **YAML key/token policy registry** with scopes/versions/owners.
- **Purpose–tenant–token scheme–access–retention table**.
- **API contract** for permissioned tokenization and re-linking.
- **RACI and approval workflow** across re-link tiers.
- **Rotation/rekey/legacy retirement plan**.
- **Compromise and restore runbooks**.
- **Synthetic test suite** including negative tests.
- **Risk register** framed around learner harms.
- **Evidence report** stating scope and verification limits.
- **Go/No-go decision** with conditions, owners, and mitigations.

### Passing Criteria

Solutions must explain **who can link pseudonyms to identities using what info, under what permissions, for which purpose/tenant, for how long, and how those paths are bounded/audited**. Never call datasets **anonymous** merely from hashing or deleting mappings; prohibit out-of-purpose global keys, analyst vault reads, ignored side info, unlawful key deletions, and restoring revoked grants. Strong designs prove **source data/linkability minimization, separation of duties, scoped re-link brokers, key lifecycles, rights/retention coordination, monitoring, and independent verification**.

## 60. Key Takeaways

**Controlling re-linking keys** turns pseudonymization from simple ID swapping into a **verifiable privacy governance control**. Keys extend beyond secret strings: **mapping tables, token vaults, HMAC keys, bridge datasets, API credentials, recovery copies, logs, and auxiliary data** all reconnect pseudonyms to people.

Protect **additional information behind isolated boundaries**, apply **tenant/purpose-scoped tokenization, least privilege, function-specific KMS/HSM, JIT/SoD, approval-gated re-link brokers, minimal outputs, and mapping-free audits**. Govern full lifecycles—**issuance, versioning, rotation, migration, revocation, incidents, backups/restores, retention, DSARs, and disposal**—while testing key-less inference paths like quasi-identifiers and cross-dataset correlation.

**Pseudonymization is not anonymization.** Well-guarded keys never eliminate all identifiability; key destruction or crypto-erasure never substitutes for assessing re-identification risks and statutory duties. The ultimate goal is ensuring **strictly authorized, necessary operations can re-link exact records to exact individuals, for exact purposes and timeframes—with controlled impact and evidence across every system and recipient**.
