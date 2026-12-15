# Policy review: reviewing cryptographic and key management policies

## 1. Today's good policy may no longer fit tomorrow

A company deploys **AES-256-GCM** to encrypt invoices, **TLS 1.3** for Java services, and **KEKs** stored in KMS. Internal policies were approved a year ago, requiring every key to have an owner, custodian, and rotation plan. Yet over time:

- A new microservice was granted **KMS Decrypt** across all production keys.
- Operations moved a signing private key pair into a keystore inside a container without updating the key inventory.
- A legacy system received a three-month exemption from new TLS requirements, yet the exception stayed indefinitely.
- Keys past their review deadline are still used to create new ciphertexts.
- Backups live for years while older KEK versions were scheduled for deletion.
- Library or threat-model updates changed which algorithm selections require approval.
- Actual application KDF or AEAD parameters drifted from the approved policy profile.

**Policy review** is the activity of assessing the **suitability, effectiveness, and actual enforcement** of cryptographic policies—spanning written documents down to keys, systems, permissions, and live operational evidence.

A real review asks not merely "Was this document signed?" but:

> Does current policy still protect the right assets and risks? Where are controls enforced? Do our measurements match what was approved? If not, who owns the fix, by when, and what is the closure evidence?

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, policy must cover the lifecycle from generation, provisioning, storage, usage, rotation, and revocation through destruction, while linking **symmetric/asymmetric encryption, digital signatures, KDFs, KMS/HSM, envelope encryption, IAM, and auditing**. Reviews must inspect all of those junctions, not just algorithm names.

### Learning objectives

After this lesson, you can:

1. Distinguish **policy review**, **key inventory reconciliation**, **technical configuration audit**, **cryptographic assessment**, and **incident response**.
2. Build a review program driven by **risk tier, cadence, major changes, and warning signals**.
3. Define responsibilities for **policy owner, risk owner, key owner, custodian, application owner, independent reviewer, and approver**.
4. Gather evidence from **inventory, KMS/HSM, IAM, TLS/PKI, source/config, CI/CD, audits, and restore tests** without exposing secrets.
5. Review **algorithm profiles, key purposes, cryptoperiods, rotation, revocation, backups, and destruction**.
6. Assess exceptions, legacy algorithms, and **crypto-agility** requirements.
7. Document **findings, severity, remediation owners, deadlines, compensating controls, and closure evidence**.
8. Implement a Java 17 example that automatically detects selected **policy drift** cases.
9. Design checklists, negative tests, and reusable review packet templates.
10. Understand why a signed-off review **does not automatically prove absolute system security**.

## 2. Definition and what policy review is not

**Cryptographic policy** states approved mandates: which algorithms fit which use cases, who may create/use keys, where keys reside, lifetimes, and recovery plans.

**Policy review** verifies whether **those mandates remain sound and are actually enforced**. It may lead to updating policy text, changing technical configs, or fixing drift without necessarily rewriting the whole document.

| Activity | Primary focus | Characteristic question |
| --- | --- | --- |
| **Policy review** | Suitability, scope, risk, and effectiveness of policies | Does policy still fit; do controls and evidence meet it? |
| **Technical configuration audit** | Actual KMS/IAM/TLS/app settings | Do live settings deviate from the approved baseline? |
| **Key inventory reconciliation** | Key catalog vs. actual keys | Are keys missing owners/versions, forgotten, or mis-stated? |
| **Key usage review** | Permissions and Encrypt/Decrypt/Sign/Unwrap activity | Are principals using keys off-purpose or too broadly? |
| **Cryptographic assessment** | Primitive/protocol/threat-model design | Do chosen mechanisms resist stated attacks? |
| **Penetration test** | System attack surface | Are concrete exploit paths present within test scope? |
| **Incident response** | Ongoing or past breach | What must be isolated, investigated, and recovered immediately? |
| **Compliance attestation** | Proof of meeting a specific requirement set | Is evidence sufficient for the scoped audit window? |

A review can consume outputs from other activities yet **never replaces** them. Notably, passing unit tests does not verify **real KMS permissions, trust roots, multi-year backups, or tenant isolation**.

### 2.1. Three review layers must work together

~~~text
LAYER 1 — Policy adequacy
   Do requirements fit current assets, threat models, and obligations?
                      |
                      v
LAYER 2 — Implementation conformance
   Do designs, code, KMS/IAM/TLS, and runbooks implement the requirements?
                      |
                      v
LAYER 3 — Operational effectiveness
   Does operational evidence prove controls actually run?
   Are there drift, exceptions, alerts, restore failures, or excess rights?
~~~

A cryptographic policy can be **sound on paper** yet poorly implemented. Conversely, current code may pick good algorithms while **lacking owners, cryptoperiods, or revocation workflows**—still a governance gap that reviews must catch.

### 2.2. Policy review alone does not create security

A review meeting with sign-off signatures only proves a procedural decision occurred. It **does not automatically**:

- Block a service account from calling Decrypt out of scope.
- Eliminate AES-GCM nonce reuse in code.
- Preserve KEKs needed for old backups.
- Recover data if a private key was mistakenly destroyed.
- Authenticate a partner's public signing key.
- Stop an attacker who already stole plaintext or DEKs.
- Guarantee the system stays compliant after the review ends.

Value comes from **finding gaps, making decisions, enforcing fixes, and verifying independently**.

## 3. When should reviews happen?

Combine **periodic reviews** with **event-driven reviews**. No single day count fits every enterprise; set cadence based on risk, key lifecycles, organizational mandates, and infrastructure change velocity.

### 3.1. Risk-based periodic reviews

An illustrative program:

| Target | Sensitivity | Example review cadence | Rationale |
| --- | --- | --- | --- |
| Root KEK/HSM administrators, top-tier signing keys | Very high | Quarterly or on any change | High blast radius; privileges span multiple systems |
| IAM grants, sensitive KMS decrypt/sign rights | High | Monthly and post-permission changes | Mis-scoped rights can expose data immediately |
| TLS/certificates/trust and cryptographic profiles | High | Periodic per policy plus automated checks | Trust/versions can drift across deployments |
| Inventory owners/custodians, cryptoperiods | Medium–high | Quarterly or per lifecycle milestone | Prevent orphaned keys, overdue rotations, missing backups |
| Overall cryptographic policy | Enterprise | At least on policy-mandated schedule | Reassess threat models, new standards, effectiveness |
| Exceptions and migration plans | Risk-dependent | Before expiry and at milestones | Prevent temporary waivers turning permanent |

**These cadences are design examples only**, not mandates from an external standard. Automation can review selected controls daily, yet **decisions to alter policy** still require authority and analysis.

### 3.2. Triggers for immediate event-driven reviews

- **Detected key exposure, key usage compromise, or policy/grant compromise**.
- Changes to **KMS providers, HSM partitions, keystores, TLS termination layers, or key custody**.
- **Certificate/trust chain** incidents, revoked signing keys, CA or JWKS updates.
- New services placing **sensitive data or new tenants** under an existing KEK.
- Changes in **algorithms/protocols, KDF parameters, key sizes, or key schedules**.
- Significant vulnerabilities in **crypto libraries/JDK/providers** or threat-model shifts.
- Opening **new regions/sites**, altering backup/retention, or switching vendors.
- Changes in legal/contractual obligations or applicable audit rules.
- **Failed restore tests**, accidental key deletions, or unreadable historical data.
- **Expired legacy exceptions**, severe drift, or abnormal Decrypt/Sign traffic.
- Planned migrations to new cryptographic profiles or approved post-quantum/hybrid mechanisms.

### 3.3. Event-driven reviews do not replace incident response

If a principal is actively abusing KMS Decrypt, **contain and respond immediately** per the incident runbook. Never wait for next quarter's policy review meeting. A subsequent policy review assesses **why granting rules, monitoring, or auditing fell short**, updating policies and controls accordingly.

## 4. Who reviews? Accountability and independence

A review fails if one person grants access, attests compliance, and closes all findings themselves.

| Role | Role in review | Responsibility boundary |
| --- | --- | --- |
| **Policy owner / security governance** | Defines scope, baseline, rules, and review cadence | Does not inherently read raw keys/data |
| **Risk owner** | Accepts residual risk and approves exceptions within authority | Cannot turn exceptions into unilateral bypass rights |
| **Key owner** | Substantiates purpose, data classification, cryptoperiod, dependencies, business impact | Cannot authorize destruction unilaterally while skipping recovery checks |
| **Key custodian** | Supplies custody evidence, key states, grants, backups, restores, ceremonies | Does not inherently hold Decrypt or Sign rights |
| **Application owner** | Explains code paths, AAD, nonces, user/tenant authorization, libraries/providers | Cannot self-grant KMS rights wider than policy |
| **KMS/HSM/IAM administrator** | Exports metadata/read-only evidence; fixes grants/states under approved change | Should not be sole approver for their own actions |
| **SRE/platform** | Supplies TLS, runtime, audit, backup, monitoring, and deploy events | Never exposes session keys via debug logs to prove behavior |
| **Independent reviewer / auditor** | Compares evidence against baseline, challenges assumptions, verifies closure | Needs no raw secrets or key-usage rights |
| **Change approver** | Approves risky policy changes/exceptions/remediations | Must have independence commensurate with change sensitivity |

### 4.1. Illustrative RACI

In RACI: **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. Example:

| Activity | Security policy owner | Key owner | Custodian | App/platform owner | Independent reviewer |
| --- | --- | --- | --- | --- | --- |
| Update cryptographic profiles | A | C | C | R/C | C |
| Reconcile key inventory/KMS | C | A | R | C | R (verify) |
| Review IAM grants/usage | A/C | C | R | R | R (verify) |
| Review data-at-rest/TLS implementation | A/C | C | C | R | R (verify) |
| Approve high-risk exceptions | A or authorized risk approver | C | I | R (propose) | C |
| Execute rotation/recovery | C | A | R | R if relevant | I or witness |
| Verify finding closure | A/C | C | R if assigned fix | R if assigned fix | R (independent check) |

This table is illustrative. Real organizations must designate **one clear Accountable owner per decision**, approval authorities, and cross-check rigor by key tier.

### 4.2. Separate evidence sources from attestors

If an engineer asserts **"all KEKs are non-exportable,"** the reviewer should verify against:

- Actual **key attributes** in KMS/HSM.
- Whether **key policies/grants** allow risky operations.
- Whether **import/export/backup paths** exist.
- **Usage audits** showing keys stay on-purpose.
- **Runbooks** covering credential loss or failover.

A single console screenshot may be stale or omit other regions. Record **timestamp, environment, key ID, source, and collector** for every piece of evidence.

## 5. Step 1 — Define review scope and authoritative baseline

Before inspecting live data, lock down the **active baseline policy version**. If an environment runs v2 while reviewers score against draft v4, findings will be wrong.

### 5.1. Scope must be unambiguous

A review packet should record:

- **Review ID** and review window.
- **Modules/services/environments** and data locations.
- **Systems/trust boundaries** in scope.
- **Data classifications** and confidentiality retention horizons.
- **Key classes**: DEK, KEK, root, signing, HMAC, ephemeral, PSK, derived keys.
- **Key providers**: KMS, HSM, software keystores, cloud services.
- **Active policy/profile version** and effective date.
- **Valid active exceptions** and their expiry bounds.
- **Evidence sources** and snapshot timestamps.
- **Pass/fail criteria, severity tiers, and escalation paths**.
- **Reviewers, reviewees, and approvers**.

### 5.2. Never guess when data is missing

Suppose key inventory shows **ACTIVE**, while live KMS API returns **DISABLED**. That is a **discrepancy to investigate**. Never silently edit the inventory and scrub history just to make tables match.

When logs/snapshots are missing, mark **NOT_EVALUATED or INSUFFICIENT_EVIDENCE**, never PASS simply because no violation was seen.

### 5.3. Categorizing inspection outcomes

| Result | Meaning | Action |
| --- | --- | --- |
| **PASS** | Sufficient evidence confirms compliance within scope | Link evidence and timestamp |
| **FAIL** | Evidence shows non-compliance with baseline | Open finding/remediation |
| **PARTIAL** | Part of scope complies, another part falls short | Split scope and assess residual risk |
| **NOT_APPLICABLE** | Control genuinely does not apply | Document verifiable rationale |
| **NOT_EVALUATED** | Not yet checked | Complete before sign-off if mandatory |
| **INSUFFICIENT_EVIDENCE** | Missing or untrusted evidence | Request fresh evidence; never default to PASS |
| **EXCEPTION_APPROVED** | Valid exception covers exact scope | Verify expiry and compensating controls |

**A valid exception does not make weak behavior cryptographically secure**; it is purely a scoped, time-bound risk governance decision.

## 6. Step 2 — Gather evidence without exporting secret keys

Organizations must prove live state without letting "security audits" leak private keys, DEKs, or passwords.

### 6.1. Evidence matrix

| Control under review | Appropriate evidence source | What must NOT be collected |
| --- | --- | --- |
| Key ownership/custodian | Inventory and trusted HR/role mappings | Raw keys, custodian passwords |
| KMS key state/type/attributes | Scoped KMS/HSM describe/list metadata | Plaintext KEKs/DEKs |
| IAM least privilege | Effective permissions, grants, key policies, service accounts | Usable access tokens |
| Crypto algorithms/configs | Source/config reviews, SBOMs, JDK/provider settings, CI tests | Plaintext production data |
| AEAD nonces/AAD | Designs, code, tests, usage metrics, synthetic test bundles | Real DEKs or real user data |
| Certificates/trust | Cert metadata, truststore entries, TLS test outputs | Private signing keys |
| Signature/HMAC usage | Key references, code/config, policies, synthetic test vectors | HMAC secrets/private signing keys |
| Rotation/cryptoperiods | Key versions, timestamps, change approvals, migration status | Plaintext data/keys |
| Backup/restore | Restore reports, version references, test results | Plaintext recovery shares |
| Key usage/auditing | KMS/HSM event metadata, anomaly alerts | Sensitive payloads, traffic secrets |
| Exceptions/risk acceptance | Signed approvals, scope, expiry, mitigation status | Secrets reproducing incidents |

### 6.2. Trustworthiness of evidence

Reviews must verify:

1. **Source**: which API/account exported evidence, and did it hold sufficient read access to cover scope?
2. **Timestamp**: when was state captured, and did changes happen afterward?
3. **Integrity**: is evidence protected against tampering/deletion?
4. **Reproducibility**: are queries, configs, commits, or ticket IDs recorded for re-runs?
5. **Completeness**: were all environments/regions/accounts/partitions/tenants covered?
6. **Target accuracy**: are we inspecting production or accidentally staging?
7. **Independence**: did we gather objective telemetry rather than just owner assertions?
8. **Minimization**: is evidence free of unnecessary PII or secrets?

A **screenshot showing "AES-256 enabled"** does not prove code uses **GCM with unique nonces**. A **non-exportable KMS key** does not prove principals are blocked from overly broad **Decrypt/Sign**.

### 6.3. Sample evidence reference

~~~yaml
evidenceId: ev-kms-grants-2026-11
controlId: IAM-KMS-04
reviewId: crypto-review-prod-q4-example
collectedAt: "2026-11-28T02:00:00Z"
sourceType: KMS_EFFECTIVE_PERMISSIONS
sourceRef: "evidence-store://redacted/immutable-record-id"
environment: production
scope:
  service: billing
  account: production-account
  region: selected-region
collectedByRole: security-auditor
integrityVerification: signed-or-immutable-store-reference
containsRawKeyMaterial: false
retentionPolicyRef: audit-retention-profile
~~~

This is an **illustrative evidence descriptor**, not a mandatory tool schema. Never rely on a self-asserted `"integrityVerification"` string in place of real integrity mechanisms.

### 6.4. Evidence flow from technical sources to decisions

~~~mermaid
flowchart LR
    INV["Inventory + owner/custodian"] --> COLLECT["Read-only evidence collection"]
    KMS["KMS/HSM key attributes + usage"] --> COLLECT
    IAM["IAM grants + principal mappings"] --> COLLECT
    APP["Applications, TLS, CI tests"] --> COLLECT
    REST["Backup/restore evidence"] --> COLLECT
    COLLECT --> VALIDATE["Verify source, scope, time, integrity"]
    VALIDATE --> COMPARE["Compare against baseline policy + effective controls"]
    COMPARE --> RESULT{"Sufficient & matching evidence?"}
    RESULT -->|"Yes"| PASS["PASS + evidence reference"]
    RESULT -->|"Discrepancy"| FIND["Finding + severity + owner"]
    RESULT -->|"Missing"| GAP["INSUFFICIENT_EVIDENCE"]
    FIND --> RETEST["Remediation + independent retest"]
    RETEST --> COMPARE
~~~

The decisive checkpoint sits at **VALIDATE**: a snapshot from the wrong environment or a permission-limited key listing cannot prove zero rogue keys exist. Evidence hygiene must preserve **source and coverage limits**, never silently turning gaps into PASS.

## 7. Step 3 — Review key inventory and accountability

### 7.1. Questions to answer

- Do **key IDs/aliases** exist in KMS/HSM with no inventory record?
- Do inventory records point to **destroyed** or non-existent keys?
- Do **owners/custodians** still belong to the right teams with backups/escalation paths?
- Does every key declare **purpose, algorithm, key class, state, cryptoperiod, key version**?
- Under which **runbook/approval** was the key created or imported?
- Do **exportability** and key attributes match policy, especially for root/KEK/signing keys?
- Are **default/root keys shared across tenants** where policy mandates separation?
- Which **wrapped DEKs, data, backups, and verifiers** still depend on which key versions?
- Are there **orphaned keys**, or does a single individual hold sole recovery material?
- Are keys labeled retired still executing **new Encrypt/Sign** calls?

### 7.2. Bidirectional reconciliation

~~~text
KMS/HSM actual keys ──(join key ID/version)──> Approved key inventory
         |                                       |
  Actual but missing from inventory       Inventory but missing from actual
         |                                       |
     UNREGISTERED KEY                         STALE / LOST REFERENCE
         |
   Inspect grants, state, purpose, owner, rotation, dependencies
~~~

Reconcile **both actual -> inventory and inventory -> actual**. Reading only the inventory misses keys created manually outside workflows. Reading only KMS lists fails to show which datasets a key protects or who approved ownership.

### 7.3. Reviewing owners, custodians, and handoffs

Someone who left the company may drop from HR rosters yet retain:

- Inherited IAM roles from former groups.
- API tokens or shared service accounts.
- HSM operator cards or physical access.
- Recovery shares stored offline.
- Permissions to alter KMS policies, trust anchors, or delete logs.

Policy review checks **actual authority and permissions**, not just names typed in docs.

## 8. Step 4 — Review algorithms, primitives, and protocols

Reviews inspect both **policy suitability** against threat models and **implementation conformance** against approved profiles.

### 8.1. Data at rest encryption

| Control | Review question | Evidence |
| --- | --- | --- |
| Approved AEAD | Does new data use AES-GCM or an approved mechanism for the use case? | Code/config tests, profile |
| Key generation | Are DEKs generated with sufficient entropy via CSPRNG/KMS? | Key-generation path, KMS APIs |
| Nonce uniqueness | Are nonces kept unique under the same DEK across instances/restarts? | Design + volume limits + tests |
| AAD binding | Are tenant/object/purpose authenticated with consistent encoding? | Code, wrong-tenant/AAD tests |
| Tag verification | Does the app fail closed on bad tags? | Negative tests, code review |
| Envelope | Are DEKs wrapped by suitable KEKs with full key ID/version metadata? | Storage schema, KMS config |
| Replay/rollback | Can valid older ciphertexts overwrite current data unauthorizedly? | Version/state controls |
| Backup/restore | Do backups retain ciphertexts + wrapped DEKs + key dependencies? | Restore tests |

**Never mark "PASS" solely because AES-256 appears in configuration.** Repeated nonces or skipped tag checks break designs built on strong keys.

### 8.2. TLS, PKI, and key establishment

Reviews should check:

- Actual client/server **TLS profiles**, protocol versions, and groups.
- **Certificate chains, hostname/service identity validation**, and trust anchors.
- **mTLS** where policy requires mutual authentication.
- How **resumption PSKs, PSK-only/PSK+DHE, and 0-RTT** are configured under TLS 1.3.
- Prohibition on **TrustManagers/HostnameVerifiers skipping validation**.
- Processes for **renewal, revocation, incidents, and trust rotation**.
- Disabling **traffic secret or key-log exports** in production outside approved investigations.
- Whether **forward secrecy** actually holds under the active key-establishment mode, not just the TLS version string.
- Business authorization after transport authentication succeeds.

Note: **TLS 1.3 PSK-only** lacks forward secrecy against later PSK compromise, and **0-RTT early data** has distinct FS/replay properties. Reviews must inspect **handshake branches** before concluding all messages achieve FS.

### 8.3. Digital signatures and trust

- Do private signing keys match **purpose/algorithm/key usage**?
- Can workloads abuse **`Sign`** permissions on arbitrary payloads?
- Do public verification keys come from **authenticated PKI/JWKS/trust stores** rather than untrusted requests?
- On Verify, does the app also check **issuer, audience, expiry, tenant, operation, and replay**?
- Are **signing key rotation, `kid`/key versioning, and historical trust preservation** designed?
- Can historical messages verify per policy once keys retire?
- Is a valid signature confused with **business authorization**?

### 8.4. Hashes, HMAC, password KDFs, and HKDF

**Fast hashes** like SHA-256 do not equal signatures or MACs. Reviews must distinguish:

- Do digests come from a **trusted source** or could attackers alter both files and digests?
- Are HMAC keys distributed to clients meant only to Verify?
- Is anyone rolling custom MACs like `SHA256(secret + message)`?
- Do password verifiers use a **password-based KDF** with proper salts/costs/versions?
- Are passwords fed directly, padded, or via **SHA-256(password)** into AES?
- Is HKDF fed strong IKM with explicit **domain separation**?
- Are salts, nonces, contexts, and KDF parameters versioned with resource limits?

### 8.5. Crypto-agility and emerging algorithm roadmaps

Policy reviews should track shifts in:

- Data confidentiality duration requirements.
- Supported algorithms across providers/JDKs/libraries.
- Legacy algorithm footprint and migration plans.
- Emerging needs around **post-quantum or hybrid key establishment/signatures** where threat models warrant.

This is a **strategic assessment**, never an invitation to concatenate ECDH/KEM/HKDF into custom unstandardized protocols. Policy must select **evaluated profiles, interoperability, and safe migration/rollback plans**.

## 9. Step 5 — Review key lifecycle, cryptoperiods, and recovery

Reviews examine keys across their full lifespan, not just creation day.

### 9.1. Lifecycle matrix

| Phase | Review question | Evidence |
| --- | --- | --- |
| **Generate/Import** | Material generated by approved CSPRNG/HSM, right algorithm, approved? | Provider metadata, change tickets |
| **Register** | Tracked key ID/version, owner, custodian, purpose, and inventory? | Live reconciled inventory |
| **Distribute/Grant** | Which principals access the key, scoped to least privilege? | IAM grants/effective permissions |
| **Store** | KEKs/private keys inside appropriate boundaries, non-exportable when mandated? | KMS/HSM attributes, storage design |
| **Use** | Encrypt/Decrypt/Sign/Wrap compliant with purpose/tenant/cryptoperiod? | Code/config, usage audits |
| **Rotate/Rekey** | New key serves new data; old key handled properly? | Rotation logs, key versions |
| **Suspend/Revoke** | Can risky keys or principals be blocked swiftly? | Incident drills/change logs |
| **Archive/Read old** | Decrypt-only/verify-only phase enforced where needed and allowed? | State/usage enforcement |
| **Recover** | Backups hold all dependencies and pass decryption tests? | Restore test evidence |
| **Destroy** | Zero retained data dependencies, valid approvals, independent confirmation? | Dependency reports, deletion evidence |

### 9.2. Never treat cryptoperiod as one universal number

Cryptoperiods depend on **key type, algorithm, usage rate, data volume, retention needs, exposure risk, and policy rules**. For example:

- **Ephemeral session keys:** live within a single session/short phase.
- **Data-encryption keys:** may span multiple records yet need caps, nonce strategies, and rotation.
- **KEKs:** may outlive DEKs to unwrap historical data.
- **Private signing keys:** have a new-signing window; historical signatures may need verification evidence.
- **HMAC keys:** have MAC issuance windows and old-tag verification windows per protocol.
- **Password-derived keys:** governed by password/KDF/recovery policies, never mixed up with random DEKs.

Reviews should flag **keys overdue for new-operation cutover**, rather than blindly deleting every key hitting its rotation date.

### 9.3. Rewrap vs. re-encrypt

~~~text
Before:
  plaintext --DEK-v1--> ciphertext-v1
  DEK-v1 --KEK-v1--> wrappedDEK-v1

Rewrap (change outer protection):
  DEK-v1 --KEK-v2--> wrappedDEK-v2
  ciphertext-v1 can stay unchanged.

Re-encrypt (change data key):
  plaintext --DEK-v2 + fresh nonce--> ciphertext-v2
  DEK-v2 --approved KEK--> wrappedDEK-v2
~~~

If a **DEK leaked**, rewrapping that same DEK does not restore confidentiality for older data. If a **KEK leaked alongside historical wrapped DEKs**, assess actual blast radius and whether DEK replacement/re-encryption is needed.

### 9.4. Review recoverability before destroying keys

Reviewers need a **dependency graph**:

~~~mermaid
flowchart TD
    OLD["KEK-v1 slated for deletion"] --> W1["Wrapped DEKs still referencing KEK-v1"]
    OLD --> BK["Backups and archives referencing old version"]
    W1 --> DB["Readable ciphertexts"]
    BK --> RESTORE["Historical restore procedures"]
    DB --> DEC{"Rewrapped/re-encrypted and restore-tested?"}
    RESTORE --> DEC
    DEC -->|"No"| BLOCK["BLOCK deletion; open remediation"]
    DEC -->|"Yes; approvals verified"| APPROVE["May proceed per destruction runbook"]
~~~

A backup with a **matching checksum** yet missing the KEK or AAD/KMS context to unwrap still **cannot recover plaintext**. Reviews must mandate real restore tests rather than accepting "backup succeeded" reports alone.

### 9.5. Key destruction is not deleting an inventory row

When a key is destroyed, retain **appropriate metadata/audits** per retention to show:

- That the key once existed and which data it protected.
- Who approved and executed destruction.
- Which data/copies finished migration or erasure.
- Whether recovery materials hold lingering risky copies.
- Whether older systems might still call the destroyed key ID.

Never keep raw keys merely to "preserve audit evidence."

## 10. Step 6 — Review IAM/KMS/HSM and key usage permissions

A non-exportable key **can still be abused via APIs**. Reviews must separate permission to read key material from permission to invoke KMS operations.

### 10.1. Permission inspection matrix

| Role/workload | Expected key operations | Risk if over-granted |
| --- | --- | --- |
| **Billing writer** | GenerateDataKey/Encrypt inside permitted tenant | Decrypting across tenants exposes historical data |
| **Billing reader** | Unwrap/Decrypt for authorized resources | Signing or editing key policies unnecessarily |
| **Release signer** | Sign with designated signing key/purpose | Signing tokens or other documents without purpose isolation |
| **Key custodian** | Custody/rotation/backups under approvals | Default Decrypt/Sign rights unnecessarily |
| **KMS key administrator** | Key policies/grants with SoD and audits | Self-granting Decrypt or deleting audit logs |
| **Security auditor** | Read-only metadata and audit evidence | Raw key exports or policy edits |
| **Recovery operator** | Time-bound/quorum break-glass rights | Indefinite emergency privileges |

### 10.2. Evaluate effective permissions

Do not inspect only policies attached directly to a role. Inspect:

- **Group memberships, inherited roles, and trust relationships**.
- Expired temporary grants left unrevoked.
- Shared service accounts.
- Combined effect of key/resource policies and identity policies.
- Cross-account/cross-region permissions and environment conditions.
- **`Sign`, `Decrypt`, `Unwrap`, `DeriveKey`, `Export`, `ScheduleDeletion`** permissions.
- Rights to create new grants or modify truststores.
- Access to backup/recovery vaults outside KMS.

If an account cannot export a private signing key yet holds **unrestricted `Sign`**, attackers can mint forged signatures via the HSM.

### 10.3. KMS encryption context is not full tenant authorization

Some KMS platforms support **encryption context** or AAD on wrap/unwrap. Reviews must verify:

1. Is context bound to operations?
2. Is Decrypt context built from **trusted sources**?
3. Do IAM/key grants constrain principals and matching key IDs?
4. Does the app enforce **business authorization per tenant/record**?
5. Is data-ciphertext AAD built and verified separately?

**KMS context != data AAD != business authorization.** They complement one another without substituting for one another.

### 10.4. Verify enforcement upon revocation

Ask: when a principal is disabled or a key is turned off, **which paths can still use old secrets?**

- Plaintext DEKs cached in RAM?
- Active IAM session tokens?
- Workers holding copies of old private signing keys?
- Backups holding KEKs under another account's control?
- Forgotten deployments using shared credentials?

**Revoking an API grant does not make attackers forget copied raw keys.** Reviews must account for caches, session TTLs, and dependency scopes.

## 11. Step 7 — Review exceptions and legacy migrations

An exception is a **controlled risk acceptance decision**, not magic making a weak algorithm strong.

### 11.1. Minimum exception record

~~~yaml
exceptionId: crypto-exception-legacy-import-example
requestedByTeam: legacy-integration
riskOwnerRole: integration-risk-owner
controlId: CRYPTO-ALGORITHM-03
environment: production
scope:
  direction: decrypt-only
  dataset: historical-invoices
  allowNewEncryption: false
reason: legacy-ciphertext-migration
compensatingControls:
  - isolated-worker-with-restricted-access
  - protected-input-and-output
  - strict-audit-and-rate-limits
approvedFrom: "2026-10-01"
expiresAt: "2027-01-31"
migrationMilestoneRef: change/legacy-migration
approvalEvidenceRef: approval/legacy-exception
status: ACTIVE
~~~

This sample is not runnable machine config and does not replace formal risk acceptance workflows.

### 11.2. Evaluate exceptions with four questions

1. **Right scope?** Limited strictly to the required dataset/tenant/service, or company-wide?
2. **Still valid?** Unexpired and signed by an approver with matching authority?
3. **Compensating controls running?** Actually enforced, not just bullet points in a ticket?
4. **Migration advancing?** Concrete milestones, owners, remaining data counts, and deadlines?

Once an exception expires, policy review must flag **FAIL/EXPIRED** and trigger remediation—**never silently extend** by bumping expiry dates without re-approval.

### 11.3. Decrypt-only differs from downgrade/fallback

Reading approved, versioned legacy ciphertexts specifically to **re-encrypt to a new profile** can be valid migration. Never do:

~~~text
AES-GCM authentication failure
    -> drop tag
    -> try ECB/CBC
    -> return plaintext if it looks readable
~~~

Tag failures must **fail closed**. Migration requires **pre-determined formats/versions and data sources**, never letting attackers trigger legacy paths via decryption errors on current data.

### 11.4. New policies also need compatibility roadmaps

When policy retires a key type or cipher:

- Stop **creating new ciphertexts or signatures** with the old algorithm at the approved cutoff.
- Permit historical reading/verification within analyzed scope if needed.
- Track counts of records still tied to older algorithms/key versions.
- Prepare data migrations and compatible backup/restore paths.
- Update clients/truststores/signature verifiers.
- Assign an accountable owner to **retiring legacy dependencies**.

## 12. Step 8 — Verify controls through testing and monitoring

### 12.1. Positive and negative tests

Tests must prove **denial paths** actually block prohibited behaviors, not just one happy Encrypt/Decrypt call.

| Test case | Expectation |
| --- | --- |
| Tenant A writer uses valid ACTIVE key of tenant A | ALLOW |
| Tenant B reader tries decrypting tenant A ciphertext | DENY |
| LEGACY_READ_ONLY key used to create new ciphertext | DENY |
| LEGACY_READ_ONLY key used for authorized historical read | Conditional ALLOW |
| Ciphertext/tag/AAD altered | AUTHENTICATION FAILURE |
| Nonce generator resets allowing potential reuse | TEST/CONTROL FAIL |
| KMS principal lacks Decrypt/Unwrap rights | DENY from KMS |
| Private signing key invoked outside purpose | DENY via policy/service guardrail |
| JWT/webhook uses untrusted public key | DENY trust |
| TLS certificate has wrong hostname or chain | DENY connection |
| TLS provider disables certificate validation | CONFIGURATION FINDING |
| Password KDF uses wrong cost/format vs. profile | DENY or MIGRATION per policy |
| Legacy exception expired | DENY new use / REVIEW FINDING |
| Deleting KEK while old backups depend on it | BLOCK deletion |
| KMS key disabled while app caches DEK long-term | REVOKE/CACHE CONTROL FINDING |
| Backup restore missing wrapped DEKs/context | RESTORE TEST FAIL |

### 12.2. Static, integration, and runtime testing

- **Static scans/source reviews:** detect AES/ECB, no-op TrustManagers, hard-coded keys, password-to-AES, custom crypto.
- **Unit tests:** verify role-tenant-key-purpose-state rules, nonces/AAD, error handling.
- **Integration tests:** evaluate effective IAM/KMS grants and live provider behavior in test accounts.
- **TLS tests:** check protocols, certificate trust/hostname/mTLS, and resumption policies.
- **Recovery tests:** decrypt real simulated backups or test sets matching production workflows.
- **Runtime drift:** compare deployed configs and live grants against approved policy versions.
- **Audit sampling:** reconcile request IDs against key usage events and change approvals.

Never use **production plaintext/private keys** as test vectors. Never enable production TLS key logging merely to make verification easier.

### 12.3. Sampling never replaces full coverage

While **100% of inventory metadata and key states** can often be checked automatically, reviewing code, threat models, or business authorization proof may require risk-based sampling.

Document clearly:

- **Population**: full in-scope set.
- **Sample size** and selection method: random, stratified, high-risk, recent changes.
- **Coverage**: regions, tenants, key types, owners, environments.
- **Selection rationale**: why the sample represents the target risks.
- **Limitations**: sample results do not automatically guarantee untested records passed.

If sampling uncovers a **severe failure**, expand scope immediately rather than hiding behind pass rates on remaining samples.

## 13. Step 9 — Record findings, assess risk, and prioritize remediation

A review is incomplete if it stops at a "pass/fail" spreadsheet. Every discrepancy needs **ownership, severity, data scope, remediation steps, and verification evidence**.

### 13.1. What must a finding record?

| Field | Purpose |
| --- | --- |
| **findingId / controlId** | Links discrepancy to policy clause |
| **reviewId / policyVersion** | Identifies baseline evaluated against |
| **asset/key ID/version** | Pinpoints affected keys or services |
| **actual vs. expected** | Contrasts observed state with requirement |
| **evidenceRefs** | Dated, attributed, reliable evidence |
| **severity / impact** | Risk level and blast radius |
| **findingOwner / riskOwner** | Who fixes and who accepts risk |
| **dueAt** | Deadline per risk-tier SLA |
| **compensatingControls** | Interim mitigations while fix proceeds |
| **remediationPlan** | Steps updating configs, keys, permissions, or code |
| **retestEvidence / verifiedBy** | Closure proof and independent verifier |
| **status** | OPEN, IN_PROGRESS, MITIGATED, RESOLVED, ACCEPTED_RISK... |

**Never paste root secrets, private keys, plaintext DEKs, or passwords** into findings/tickets as "evidence." Reference access-controlled audit records instead.

### 13.2. Risk-based severity, not algorithm names alone

Qualitative example:

| Illustrative tier | Typical situation | Response |
| --- | --- | --- |
| **CRITICAL** | Ongoing exposure risk on top-tier/tenant-wide key; auth bypass on highly sensitive system | Escalate, launch incident response, mitigate immediately |
| **HIGH** | Broad KMS Decrypt rights, potential nonce reuse, missing recovery for critical backups | High priority, tighten rights/scope, verify early |
| **MEDIUM** | Overdue rotation/review with controlled dependencies; missing key metadata | Tracked remediation with deadline; supply evidence |
| **LOW** | Labeling defect not affecting key usage or core proof | Track in normal backlog |

Ratings depend on **impact x likelihood x exposure x asset criticality**, never rigid lookups. Missing metadata becomes **HIGH** if it blocks disaster recovery.

### 13.3. Never confuse "has exception" with "remediated"

Finding statuses:

- **OPEN:** verified discrepancy, not yet fixed.
- **IN_PROGRESS:** actively worked, tracking milestones.
- **MITIGATED:** temporary risk reduction applied.
- **ACCEPTED_RISK:** authorized risk owner formally accepted within scope/window.
- **READY_FOR_RETEST:** fixer reports remediation done.
- **RESOLVED_VERIFIED:** independent verifier confirmed fix.
- **CLOSED_NOT_APPLICABLE:** removed from scope with valid rationale and approval.

Mark **RESOLVED_VERIFIED** only with fresh evidence and retesting. **Never delete historical findings** after fixing configs; history proves improvement and catches regressions.

### 13.4. Choosing the right remediation

- **Ambiguous policy:** update profiles or runbooks via approval.
- **Wrong primitive in code:** fix code/config and add unit/negative tests.
- **Broad KMS grants:** narrow effective permissions, revoke stale tokens/rights, audit past calls.
- **Key usage compromise:** trigger incident response, assess impacted DEKs/KEKs/signatures, rekey/re-encrypt if needed.
- **Backup missing KEK:** establish recovery path and test restores; never carelessly delete old data.
- **Tampered truststore:** restore trust and audit mis-authenticated traffic/messages.
- **Expired exception:** close legacy path or seek fresh deadline-bound risk acceptance.
- **Obsolete crypto profile:** design phased migration instead of downgrading.

Using **"rotate key"** as a reflex fix for every finding leaves root causes intact: broad grants, missing AAD, broken backups, key logging, or absent business authorization.

## 14. End-to-end review workflow from prep to sign-off

A review program runs as an independently verified loop.

~~~mermaid
flowchart TD
    A["Trigger: schedule or change/incident"] --> B["Define scope + policy version + owners"]
    B --> C["Collect inventory, KMS/HSM, IAM, TLS, code, audit snapshots"]
    C --> D["Verify sources, timestamps, evidence integrity"]
    D --> E{"Evidence sufficient?"}
    E -->|"No"| F["INSUFFICIENT_EVIDENCE; request more"]
    F --> C
    E -->|"Yes"| G["Check requirements + effective controls"]
    G --> H["Findings: PASS/FAIL/EXCEPTION/risk"]
    H --> I{"Severe ongoing risk?"}
    I -->|"Yes"| INC["Immediate incident response & containment"]
    I -->|"No"| J["Remediation plan + owner + deadline"]
    INC --> J
    J --> K["Implement via change control"]
    K --> L["Independent retest + fresh evidence"]
    L --> M{"Closure criteria met?"}
    M -->|"No"| J
    M -->|"Yes"| N["Sign-off + residual risk acceptance"]
    N --> O["Archive review packet + monitor drift until next cycle"]
~~~

### 14.1. Preparation

1. Lock **policy version** and unambiguous scope.
2. Classify **key types/datasets/regions/tenants**.
3. Build control matrix with control IDs, evidence specs, and pass criteria.
4. Assign reviewers independent from those implementing the controls.
5. Set deadlines, escalation rules, and handling for missing evidence.
6. Provision **read-only** collection access exposing zero secrets.

### 14.2. Execution

1. Pull snapshots of **inventory and actual key lists**.
2. Reconcile **key ID/version, owner/custodian, state, purpose, cryptoperiod**.
3. Inspect KMS/HSM attributes, key grants, IAM, service accounts, and backup paths.
4. Check **algorithm profiles, source/config, TLS trust, key schedules**.
5. Run **deny/fail-closed** tests, not just happy paths.
6. Test restores, rollbacks, replay defenses, wrong tenants, and Sign/Decrypt scoping.
7. Audit exceptions and migration milestones.
8. Document findings with actual evidence and impact.

### 14.3. Sign-off

Reviews may conclude with distinct governance outcomes:

- **PASS:** mandatory requirements met within verified scope/evidence.
- **PASS WITH OPEN REMEDIATIONS:** findings risk-assessed with approved plans/timelines per governance.
- **CONDITIONAL ACCEPTANCE:** contingent on time-bound interim safeguards.
- **FAIL / ESCALATED:** unacceptable risk or missing critical evidence.

**Never slap a blanket PASS over open findings.** Sign-offs must explicitly state residual risks and tracked follow-ups.

## 15. Sample review packet and control register

A good summary lets someone outside the review **understand scope, conclusions, limitations, evidence, and decisions**.

### 15.1. Sample review packet

~~~yaml
reviewId: crypto-policy-review-billing-example
reviewType: periodic-and-triggered
service: billing
module: SECURITY_KEY_MANAGEMENT_FUNDAMENTALS
environment: production
policyId: corporate-cryptographic-policy
policyVersion: v3
reviewAsOf: "2026-11-28"
scope:
  services:
    - payment-api
    - billing-worker
  keyClasses:
    - DEK
    - KEK
    - SIGNING
    - HMAC
  providers:
    - approved-kms
  dataClass: confidential
roles:
  reviewLeadRole: security-architecture
  keyOwnerRole: billing-platform
  custodianRole: crypto-operations
  independentReviewerRole: security-assurance
coverage:
  inventoryPopulation: 120
  inspectedKeyMetadata: 120
  manualHighRiskSamples: 18
  scopeLimitation: "Did not test full ciphertext history"
summary:
  passedControls: 37
  failedControls: 3
  insufficientEvidence: 1
  validExceptions: 2
  expiredExceptions: 1
  decision: CONDITIONAL_ACCEPTANCE
findings:
  - id: F-001
    control: IAM-KMS-04
    keyRef: "kms://example/billing-kek-v3"
    severity: HIGH
    ownerRole: platform-security
    status: OPEN
    mitigationRef: "change/reduce-decrypt-grants"
  - id: F-002
    control: RECOVERY-02
    keyRef: "kms://example/legacy-kek"
    severity: HIGH
    ownerRole: crypto-operations
    status: READY_FOR_RETEST
evidenceManifestRef: "evidence-store://immutable/review-manifest"
approvalWorkflowRef: "change/review-signoff"
nextReviewTrigger: "next-periodic-window-or-material-change"
~~~

Data is illustrative only, **does not reflect any real system**, is not a standard schema, and does not replace real evidence. Never extrapolate ratios from this example to your own systems.

### 15.2. Compact control register

| ID | Control requirement | Minimum evidence | Outcome if failed |
| --- | --- | --- | --- |
| **POL-01** | Active approved policy version | Registry + approval | FAIL/NOT_EVALUATED |
| **INV-01** | Every key has owner/custodian and purpose | Inventory + KMS key list | FINDING |
| **ALG-01** | New Encrypt/Sign use approved profile | Code/config + KMS | FINDING |
| **AEAD-02** | Proper nonce strategy and tag validation | Design + tests | FINDING |
| **TRUST-03** | TLS/certificates/public verify keys follow trust policy | Config + tests | FINDING |
| **IAM-04** | Grants match key/action/tenant | Effective policy + samples | FINDING |
| **LIFE-05** | State/cryptoperiod/rotation compliant | Inventory + usage audits | FINDING |
| **REC-06** | Recovery retains all key dependencies | Restore tests | FINDING |
| **EXC-07** | Exceptions have expiry, scope, mitigations | Exception register | FINDING |
| **AUD-08** | Key uses/policy changes have protected audits | KMS/event evidence | FINDING |

IDs are **illustrative control codes**, not references to external standards.

### 15.3. Why maintain an evidence manifest?

A Markdown/PDF summary states conclusions, while large artifacts sit elsewhere. An **evidence manifest** links:

~~~text
Review ID
  ├── Policy baseline version + approval
  ├── Inventory snapshot ID + timestamp
  ├── KMS/HSM state + IAM grants snapshot
  ├── TLS/PKI test results
  ├── Code commits / CI test evidence
  ├── Restore exercises / key dependency reports
  ├── Exceptions + risk approvals
  ├── Findings, remediation tickets, retests
  └── Sign-off + next review trigger
~~~

Protect the manifest with **tamper controls/integrity** and read restrictions. Never dump key material, raw passwords, or plaintext into packets just to appear "thorough."

## 16. Java 17 example: automated policy drift detection from metadata

This example models **one metadata review pass** comparing:

- **Approved inventory:** approved key catalog and policies.
- **Observed snapshot:** KMS/IAM/restore/audit metadata from trusted sources.
- **Review baseline:** policy version, algorithm allowlist, permitted Decrypt principals.
- **Exception register:** exceptions with approvals, expirations, and verified mitigations.

This is **not a production audit tool** and calls no real KMS. In production, gather snapshots via **read-only APIs** with verified source/timestamp/integrity, never trust client inputs, and inspect **effective permissions** rather than declared roles alone.

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class CryptoPolicyReviewDemo {

    enum State {
        ACTIVE, LEGACY_READ_ONLY, DISABLED, PENDING_DELETION
    }

    enum Operation {
        ENCRYPT, DECRYPT, SIGN, WRAP, UNWRAP
    }

    enum Severity {
        CRITICAL, HIGH, MEDIUM
    }

    record Baseline(
            String policyVersion,
            Set<String> approvedAlgorithms,
            Set<String> allowedDecryptPrincipals,
            int maxEvidenceAgeDays) {}

    record InventoryKey(
            String keyId,
            String ownerTeam,
            String custodianTeam,
            String purpose,
            State expectedState,
            LocalDate rotationDue,
            boolean requireNonExportable,
            boolean requireRecoveryTest,
            String approvedPolicyVersion) {}

    record ObservedKey(
            String keyId,
            String algorithm,
            State actualState,
            boolean exportable,
            Set<Operation> enabledOperations,
            Set<String> effectiveDecryptPrincipals,
            boolean restoreTestPassed,
            boolean auditEvidencePresent) {}

    record EvidenceSnapshot(
            LocalDate collectedAt,
            List<ObservedKey> observedKeys) {}

    record PolicyException(
            String keyId,
            String controlId,
            LocalDate expiresAt,
            boolean approved,
            boolean compensatingControlsVerified) {}

    record Finding(
            String controlId,
            String keyId,
            Severity severity,
            String explanation) {}

    private static void add(
            List<Finding> findings, String control,
            String keyId, Severity severity, String explanation) {
        findings.add(
            new Finding(control, keyId, severity, explanation));
    }

    // Evaluates metadata only. Never reads or logs raw keys.
    static List<Finding> review(
            LocalDate reviewDate,
            Baseline baseline,
            List<InventoryKey> inventory,
            EvidenceSnapshot evidence,
            List<PolicyException> exceptions) {

        List<Finding> findings = new ArrayList<>();
        Map<String, ObservedKey> actualById = new HashMap<>();

        for (ObservedKey observed : evidence.observedKeys()) {
            ObservedKey previous =
                actualById.putIfAbsent(observed.keyId(), observed);
            if (previous != null) {
                add(findings, "EVIDENCE-DUPLICATE",
                    observed.keyId(), Severity.MEDIUM,
                    "Repeated key reference in observed snapshot");
            }
        }

        long evidenceAge = ChronoUnit.DAYS.between(
            evidence.collectedAt(), reviewDate);
        if (evidenceAge < 0 ||
                evidenceAge > baseline.maxEvidenceAgeDays()) {
            add(findings, "EVIDENCE-FRESHNESS",
                "*", Severity.HIGH,
                "Evidence snapshot is outside accepted review window");
        }

        Set<String> expectedIds = new java.util.HashSet<>();

        for (InventoryKey key : inventory) {
            if (!expectedIds.add(key.keyId())) {
                add(findings, "INV-DUPLICATE",
                    key.keyId(), Severity.MEDIUM,
                    "Duplicate inventory key ID");
            }

            if (key.ownerTeam() == null ||
                    key.ownerTeam().isBlank() ||
                    key.custodianTeam() == null ||
                    key.custodianTeam().isBlank()) {
                add(findings, "INV-OWNERSHIP",
                    key.keyId(), Severity.MEDIUM,
                    "Owner/custodian missing");
            }

            if (!baseline.policyVersion()
                    .equals(key.approvedPolicyVersion())) {
                add(findings, "POLICY-VERSION",
                    key.keyId(), Severity.MEDIUM,
                    "Inventory uses another policy baseline");
            }

            ObservedKey observed = actualById.get(key.keyId());
            if (observed == null) {
                add(findings, "INV-MISSING-ACTUAL",
                    key.keyId(), Severity.HIGH,
                    "Inventory reference absent from observed KMS snapshot");
                continue;
            }

            if (!baseline.approvedAlgorithms()
                    .contains(observed.algorithm())) {
                add(findings, "ALG-ALLOWLIST",
                    key.keyId(), Severity.HIGH,
                    "Algorithm not approved by baseline");
            }

            if (key.expectedState() != observed.actualState()) {
                add(findings, "KEY-STATE",
                    key.keyId(), Severity.HIGH,
                    "Actual state differs from approved inventory");
            }

            if (key.requireNonExportable() && observed.exportable()) {
                add(findings, "KEY-EXPORTABILITY",
                    key.keyId(), Severity.CRITICAL,
                    "High-value key is exportable against policy");
            }

            if (observed.actualState() == State.ACTIVE &&
                    key.rotationDue() != null &&
                    key.rotationDue().isBefore(reviewDate)) {
                add(findings, "ROTATION-DUE",
                    key.keyId(), Severity.MEDIUM,
                    "Rotation milestone overdue; examine cryptoperiod");
            }

            if (key.requireRecoveryTest()
                    && !observed.restoreTestPassed()) {
                add(findings, "RECOVERY-TEST",
                    key.keyId(), Severity.HIGH,
                    "Required key-dependent restore test is not verified");
            }

            if (!observed.auditEvidencePresent()) {
                add(findings, "AUDIT-EVIDENCE",
                    key.keyId(), Severity.HIGH,
                    "Required key-usage audit evidence missing");
            }

            if (observed.enabledOperations()
                    .contains(Operation.DECRYPT)) {
                for (String principal :
                        observed.effectiveDecryptPrincipals()) {
                    if (!baseline.allowedDecryptPrincipals()
                            .contains(principal)) {
                        add(findings, "IAM-DECRYPT",
                            key.keyId(), Severity.HIGH,
                            "Unapproved effective Decrypt principal: "
                                + principal);
                    }
                }
            }
        }

        // Also reconcile actual -> inventory.
        for (ObservedKey observed : evidence.observedKeys()) {
            if (!expectedIds.contains(observed.keyId())) {
                add(findings, "INV-UNREGISTERED",
                    observed.keyId(), Severity.HIGH,
                    "KMS key absent from approved inventory");
            }
        }

        // Expired or unapproved exceptions raise SEPARATE findings;
        // they never silently turn technical failures into PASS.
        for (PolicyException exception : exceptions) {
            if (!exception.approved() ||
                    exception.expiresAt().isBefore(reviewDate) ||
                    !exception.compensatingControlsVerified()) {
                add(findings, "EXCEPTION-CONTROL",
                    exception.keyId(), Severity.HIGH,
                    "Exception invalid, expired or mitigations unverified: "
                        + exception.controlId());
            }
        }

        return List.copyOf(findings);
    }

    public static void main(String[] args) {
        LocalDate asOf = LocalDate.of(2026, 11, 28);

        Baseline baseline = new Baseline(
            "crypto-policy-v3",
            Set.of("AES-256-GCM", "Ed25519"),
            Set.of("billing-reader-prod"),
            7);

        List<InventoryKey> inventory = List.of(
            new InventoryKey(
                "billing-kek-v3", "billing-platform",
                "crypto-operations", "wrap-billing-deks",
                State.ACTIVE, LocalDate.of(2026, 10, 31),
                true, true, "crypto-policy-v3"),
            new InventoryKey(
                "release-signing-v2", "release-engineering",
                "security-key-custodian", "sign-release",
                State.ACTIVE, LocalDate.of(2027, 3, 1),
                true, false, "crypto-policy-v3"));

        EvidenceSnapshot snapshot = new EvidenceSnapshot(
            asOf, List.of(
                new ObservedKey(
                    "billing-kek-v3", "AES-256-GCM", State.ACTIVE,
                    false, Set.of(Operation.WRAP, Operation.UNWRAP,
                        Operation.DECRYPT),
                    Set.of("billing-reader-prod", "unknown-batch"),
                    false, true),
                new ObservedKey(
                    "release-signing-v2", "Ed25519", State.ACTIVE,
                    true, Set.of(Operation.SIGN),
                    Set.of(), false, true)));

        List<PolicyException> exceptions = List.of(
            new PolicyException(
                "legacy-payment-v1", "ALG-LEGACY",
                LocalDate.of(2026, 10, 1), true, true));

        List<Finding> findings =
            review(asOf, baseline, inventory, snapshot, exceptions);

        System.out.println("Findings: " + findings.size());
        for (Finding finding : findings) {
            System.out.println(
                finding.severity() + " | " +
                finding.controlId() + " | " +
                finding.keyId() + " | " +
                finding.explanation());
        }
    }
}
~~~

Illustrative output includes findings such as:

~~~text
MEDIUM | ROTATION-DUE | billing-kek-v3 | ...
HIGH | RECOVERY-TEST | billing-kek-v3 | ...
HIGH | IAM-DECRYPT | billing-kek-v3 | ...
CRITICAL | KEY-EXPORTABILITY | release-signing-v2 | ...
HIGH | EXCEPTION-CONTROL | legacy-payment-v1 | ...
~~~

### 16.1. Key points in the code

1. **Inventory and observed snapshot are two distinct sources**: catches both missing actuals and unregistered actuals.
2. **Owner/custodian must be present**: blank fields signal incomplete governance.
3. **Policy version** is verified before drawing conclusions.
4. **Algorithm allowlist** comes from the reviewer's baseline, never client requests.
5. **Actual key state** must match approved inventory.
6. **Exportability** is checked for keys requiring non-exportability.
7. **Overdue rotation** creates a finding, **never auto-destroying keys**.
8. **Restore tests and audit evidence** are checked independently of key algorithms.
9. **Effective Decrypt principals** are checked against approved lists.
10. **Expired/unapproved exceptions** raise findings instead of sanitizing results.
11. The code outputs only **metadata/discrepancies**, never reading or printing DEKs/KEKs/private keys.
12. Output feeds **review & triage workflows**, never auto-granting permissions or deleting keys.

### 16.2. Limitations you must not ignore

- **The snapshot in `main` is mock data.** A real tool must verify sources, timestamps, integrity, pagination, and account/region coverage.
- **A global `allowedDecryptPrincipals` list** is illustrative only. Production must bind **principal-key ID-purpose-tenant-operation**, including inherited roles and key policies.
- **Algorithm names for KEKs and Sign keys** vary across APIs/providers; allowlists must map accurately to key type and usage. Simple string matching does not prove primitive security.
- **`restoreTestPassed=false`** only indicates missing/failed evidence in the model; verify live systems before assuming data loss.
- **Checking one `exportable` boolean** does not capture all HSM import/export/backup boundaries.
- **Metadata checks alone cannot verify nonce uniqueness, AAD, TLS, signatures, business authorization, or replay defense**; dedicated tests and threat assessments are required.
- **No real transaction/identity/exception approvals exist here.** In production, approvals and evidence must come from trusted systems.
- **Review clocks and timezones** must align cleanly around dates and expirations.
- Audit outputs can expose sensitive structure; never dump full IAM/payload details into public CI logs.

This example aims to **automate repetitive checks so reviewers can focus on risk decisions**, not turn a Java snippet into a complete "cryptographic auditor."

## 17. Scenario A: KMS grant expands Decrypt permissions

### 17.1. Context

BillingService uses a KEK to wrap DEKs for multiple tenants. The key is non-exportable in KMS with a complete inventory. During an earlier outage, operations temporarily granted a **`billing-maintenance`** role Decrypt across multiple keys and forgot to revoke it.

### 17.2. What does the review find?

- **Inventory:** valid key owner/custodian and purpose.
- **KMS actual:** key stays ACTIVE, non-exportable.
- **IAM effective permissions:** added role holds Decrypt outside the allowed principals list.
- **Key usage audit:** Decrypt calls occurred outside maintenance windows.
- **Application authorization:** unclear which tenants' resources that role could read.
- **Finding:** key material may not have been exported, yet **key usage compromise** is a real risk.

### 17.3. Remediation

1. Audit whether those Decrypt calls were legitimate and which data was touched.
2. Revoke the grant or credential post-assessment/containment.
3. Investigate whether DEKs/plaintext were extracted into caches/logs/dumps.
4. Isolate service accounts, constrain key IDs/tenants/actions and durations for maintenance.
5. Add **temporary grant** checks to periodic reviews and alerts.
6. Close the finding with a **fresh IAM snapshot + DENY tests + audit**, not merely clicking "removed" in a ticket.

**Never assume rotating the KEK fixes permission bugs.** If the role keeps Decrypt on the new KEK, the vulnerability persists.

## 18. Scenario B: DEK/KEK rotation and historical backups

### 18.1. Context

An organization rotated KEK-v1 to KEK-v2. New data uses KEK-v2 to wrap DEKs. Key custodians prepare to destroy KEK-v1. The review discovers an offline backup store still holds many **wrapped DEKs** under KEK-v1.

### 18.2. Reviewer decision

Never approve **Destroy KEK-v1** simply because live writes moved to v2. Instead:

- Enumerate backups/snapshots with KEK-v1 dependencies.
- Check whether those backups remain within valid retention.
- Determine whether retained copies can be **restored, unwrapped, rewrapped, or re-encrypted**.
- Test recovery including **nonces/tags/AAD/key versions/context**, not just checksums.
- Obtain owner approvals and risk records for any retention/migration changes.
- Destroy per policy only after clearing and proving all dependencies.

### 18.3. Sample finding

~~~text
Control: RECOVERY-KEY-DEPENDENCY
Expected: Never destroy KEK while data/backups still depend on it
Actual: KEK-v1 scheduled for deletion, backup B-201 holds DEKs wrapped under v1
Impact: Loss of ability to restore backup B-201
Action: Block deletion; migrate and test restores; re-approve
Closure: Restore evidence + updated key inventory + independent check
~~~

This scenario demonstrates that policy review directly protects **availability**, not only confidentiality.

## 19. Scenario C: misconfigured TLS and signing keys

### 19.1. Context

PaymentAPI's policy requires peer authentication, an approved TLS profile, and HSM-backed private signing keys. A recent deployment:

- Disabled hostname validation after a backend certificate rename.
- Enabled debug-mode **TLS traffic secret** exports.
- Used one signing key for both release manifests and webhooks without a purpose gate.
- Let the verification service fetch public keys from an arbitrary URL carried in the signed request.

### 19.2. Why checking algorithms alone fails

The primitives might still be TLS 1.3 and Ed25519. Yet:

- Disabling **hostname validation** enables MITM attacks.
- Traffic secret logging exposes past traffic if logs leak.
- Broad Sign APIs allow forging signatures on unintended payloads.
- Untrusted public-key URLs let attackers self-sign and self-verify.

### 19.3. Remediation

- Restore proper trust/hostname validation and certificate chain checks.
- Disable and tightly govern production key logging/debugging; investigate emitted logs.
- Separate signing keys or enforce purpose-specific signing services/IAM.
- Pin trusted issuer/verification key sources; never fetch URLs from payload claims.
- Add **negative tests** to CI and runtime config scanners.
- If MITM or forgery is suspected, launch incident investigation alongside the review.

A check saying **"TLS 1.3 and Ed25519 enabled"** is insufficient to mark these controls PASS.

## 20. Metrics measuring policy review effectiveness

The best metrics **drive concrete action**.

| Metric | Meaning | Alert when |
| --- | --- | --- |
| **Inventory coverage** | % of actual keys registered/identified completely | Orphan/unknown keys appear |
| **Owner/custodian coverage** | Keys with valid accountable people | Former owners departed or no backup custodian |
| **Effective grant drift** | Live permissions diverging from baseline | Unapproved roles gain Decrypt/Sign/Unwrap |
| **Overdue rotation/review** | Keys past policy milestones | ACTIVE keys keep serving new writes past cryptoperiod |
| **Exception expiry rate** | Expired exceptions or missing mitigations | Legacy profiles still creating new outputs |
| **Recovery-test coverage** | Tested recoverability of encrypted data | Key dependencies lack restore evidence |
| **TLS/trust profile conformance** | Endpoints running right profile & identity checks | Certificate checks disabled |
| **Findings mean time to remediate** | Speed closing risks | High-risk findings stay open too long |
| **Repeat findings** | Old bugs returning | Same drift reappears post-closure |
| **Evidence completeness** | % of controls backed by attributed evidence | Controls marked PASS without proof |
| **Break-glass/grant hygiene** | Emergency privileges revoked cleanly | Overdue grants or missing tickets |
| **Unreviewed crypto changes** | Algorithms/providers deployed without approval | Versions/profiles absent from registry |

**Never optimize to keep dashboards green** by excluding environments or lowering PASS thresholds. Preserve explicit **denominators/populations**: 95% inventory coverage means 5% remains **uninventoried**, not harmless.

### 20.1. Using automation sensibly

Easy to automate:

- Listing actual keys and reconciling against inventory.
- Checking key states, policy versions, and `rotateDue`.
- Diffing effective grants against allowlists.
- Detecting expired exceptions.
- Checking certificate expiry and approved TLS configs.
- Generating CI negative-test evidence.
- Tracking recovery-test records and flagging overdue ones.

Requires human judgment or deep assessment:

- Proving AAD binds meaningfully to real business authorization.
- Assessing threat models and blast radius if root/KEKs leak.
- Deciding whether an exception is acceptable.
- Evaluating crypto-agility, migrations, and compatibility.
- Classifying incidents vs. configuration defects.
- Approving key destruction or trust-root replacements.

Automation should **surface evidence and findings**, never unilaterally delete keys or alter production access without impact controls.

## 21. Common mistakes in policy reviews

| Mistake | Why it weakens reviews | Fix |
| --- | --- | --- |
| **Reading docs without checking runtime** | Misses policy drift | Reconcile configs, KMS, IAM, usage |
| **Asking only the key owner to confirm** | Self-reported evidence risks bias/gaps | Collect independent snapshots |
| **Not freezing policy version** | Compares against shifting baselines | Record exact version and effective dates |
| **Marking PASS when evidence is missing** | Hides unchecked vulnerabilities | Use INSUFFICIENT_EVIDENCE/NOT_EVALUATED |
| **Checking only inventoried keys** | Misses shadow keys created out-of-band | Reconcile actual -> inventory and back |
| **Checking only key algorithms** | Misses nonces, AAD, trust, IAM | Review by use case and key lifecycle |
| **Equating KMS non-exportable with total safety** | Decrypt/Sign APIs remain abusable | Audit effective permissions and usage |
| **Omitting key custodians** | Rotation/recovery lacks execution leads | Define owner, custodian, escalation |
| **Counting unreadable ciphertexts as "safely encrypted"** | KEK/metadata might be lost | Restore tests and key dependencies |
| **Closing DEK-leak finding once rotated** | Old raw DEK still decrypts old copies | Assess re-encryption and exposed data |
| **Exceptions without expiry** | Legacy persists forever | Scope, expiry, risk owner, migration |
| **Testing only happy paths** | Misses bypasses/fail-open flaws | Run negative tests |
| **Closing findings on promises** | No proof remediation worked | Retest with fresh evidence |
| **Reviewers approving fixes to their own mistakes** | Conflict of interest | Independent verification |
| **Pasting raw secrets into tickets** | Review causes a breach | Store metadata/evidence refs only |
| **Checking CI without runtime** | Grants and configs drift post-deploy | Continuous runtime drift checks |
| **Ignoring resumption/0-RTT** | Overstates TLS/FS guarantees | Inspect live handshake modes/policies |
| **Ignoring public key trust** | Signature verifies under attacker key | Trusted PKI/JWKS/issuer mappings |
| **No deadlines/remediation owners** | Findings linger indefinitely | Severity-based SLAs and escalation |
| **Mixing review with incident containment** | Delays halting active breaches | Trigger immediate incident response |

## 22. Policy review execution checklist

### Review preparation

1. Are **policy owner**, review lead, independent reviewer, and approver assigned?
2. Are policy baseline/version and effective date locked for the cycle?
3. Does scope cover services, environments, regions, tenants, data classes, and trust boundaries?
4. Are both periodic reviews **and** event/incident-triggered reviews scheduled?
5. Are control IDs, pass criteria, and evidence specs defined?
6. Are **NOT_EVALUATED, INSUFFICIENT_EVIDENCE, EXCEPTION** handling rules set?
7. Is **read-only** collection access provisioned without needing raw secrets?
8. Are severity tiers, escalations, and remediation deadlines defined?

### Key inventory, lifecycle, and permissions

9. Were actual KMS/HSM keys reconciled **bidirectionally** against inventory?
10. Does every key have valid owner/custodian/purpose/key ID/version/state?
11. Do key algorithms/types/exportability match approved profiles?
12. Are zero out-of-band root/KEK/signing keys remaining?
13. Were effective IAM grants inspected, including inherited roles and temporary grants?
14. Are Encrypt/Decrypt/Sign/Unwrap/Derive/Export scoped strictly to purpose?
15. Are business authorization and tenant/resource mappings independent of KMS IAM?
16. Are key cryptoperiods and `rotateDue` enforced per operation type?
17. Are legacy read-only/decrypt-only phases governed safely when providers lack native states?
18. Are retired/revoked keys blocked from new operations?
19. Are DEK/KEK rewrap/re-encrypt distinct from signing/session key rotation?
20. Do backups hold wrapped DEKs, KEKs, contexts, nonces/tags, and metadata?
21. Do restore tests **actually decrypt data** with archived evidence?
22. Does key destruction require owner approvals, dependency checks, and recovery-material policy?

### Algorithms and protocols

23. Do AEAD modes, nonce strategies, AAD encodings, and tag checks match profiles?
24. Do tag/certificate/key-state failures **fail closed**?
25. Do signing/verification enforce key purpose and trusted public key sources?
26. Does HMAC avoid distributing raw keys to verify-only peers?
27. Do password-based KDFs enforce salts, costs/versions, never feeding passwords directly to AES?
28. Do HKDF and key agreements enforce domain separation, peer authentication, and ephemeral lifecycles?
29. Do live TLS profiles enforce certificate/hostname/mTLS validation without bypasses?
30. Are PSK/resumption/0-RTT/forward secrecy evaluated against actual handshake modes?
31. Are protocol/business anti-replay and anti-rollback controls active where needed?
32. Are legacy algorithms restricted to authorized old reads without creating new data?

### Evidence, remediation, and improvement

33. Does evidence carry timestamp/source/scope/integrity with zero secrets?
34. Is test coverage solid across **negative paths**?
35. Are runtime grants/configs audited post-deploy, not solely in CI?
36. Do exceptions carry risk approvals, mitigations, expirations, and migration deadlines?
37. Do findings record severity, expected/actual, owner, `dueAt`, and evidence refs?
38. Were active High/Critical findings routed to incident response when needed?
39. Does closure require **independent retesting** and fresh snapshots?
40. Do sign-offs disclose residual risks, untested scope, and open items?
41. Are audit logs/manifests tamper-protected and free of raw keys?
42. Are metrics tracking drift, overdue keys, recovery failures, and repeat findings?
43. Is crypto-agility evaluated as threat models/providers/standards shift?
44. Is the review packet traceable by **review ID, policy version, evidence, and approvals**?

## 23. Self-check questions

**Q1.** Company policy says "every DEK must be KMS-protected." Is reading the document enough to conclude PASS?

**Answer:** No. Evidence from architecture, storage envelopes, KMS keys/grants, code paths, and live data is required. Policy review tests both **requirements and real enforcement**.

**Q2.** A key appears in inventory yet is missing from the KMS snapshot. What must you do?

**Answer:** Record the discrepancy and investigate scope, region, permissions, deletion/state, key version, and evidence source. Never mark PASS or delete the inventory row just to force a match.

**Q3.** A key is non-exportable, yet a workload holds broad Unwrap/Decrypt rights. Is there a risk?

**Answer:** Yes. Attackers can abuse the API to retrieve plaintext DEKs or data without exporting the KEK. Reviews must inspect **effective permissions and key usage audits**.

**Q4.** Why must policy reviews check AES-GCM nonces instead of only key size?

**Answer:** Reusing a nonce under the same GCM key breaks confidentiality and integrity regardless of 128- or 256-bit keys. Policy must govern **nonce allocation, usage limits, and fail-closed verification**.

**Q5.** Is a quarterly review cadence enough if a private signing key leaks on day one of the quarter?

**Answer:** No. Trigger **incident response immediately**, followed by an event-driven review assessing root causes and controls. Periodic reviews never replace containment.

**Q6.** A legacy exception holds approval yet passed its expiration date. Can it stay marked "valid exception"?

**Answer:** No. Mark it **expired**, assess risk, block new data creation if policy demands, and restart the approval/migration workflow—never auto-extend.

**Q7.** Ciphertext backups match their SHA-256 checksums. Why must KEKs still be checked?

**Answer:** Checksums do not guarantee decryption capability. **Wrapped DEKs, KEK/versions, KMS contexts, nonces/tags/AAD**, and working restore access are all required.

**Q8.** The KEK rotated, yet an old raw DEK leaked. Does rewrapping that DEK suffice?

**Answer:** No. Attackers holding the old DEK can read matching ciphertexts; evaluate **DEK replacement and re-encryption**, plus exposed data impact.

**Q9.** Why must reviews examine both policy adequacy and implementation conformance?

**Answer:** Policy text might omit replay defense or trust pinning even if code follows every line written. Conversely, solid policy paired with broad KMS grants still leaves holes. Both **suitability and enforcement** matter.

**Q10.** When auditors cannot retrieve grants for an HSM partition, can that area pass because no incident occurred?

**Answer:** No. Record **INSUFFICIENT_EVIDENCE or NOT_EVALUATED**, request needed access/evidence, and disclose the limitation in sign-off.

**Q11.** Does a passing Ed25519 sign-and-Verify test prove signer identity?

**Answer:** Not by itself. Public verification keys must come from **trusted sources bound to the right issuer/purpose**. An attacker can generate a pair and pass Verify under their own key.

**Q12.** Why shouldn't review automation auto-call KMS Delete on keys past `rotateDue`?

**Answer:** Keys may still be needed to open historical ciphertexts or backups. Inspect **per-operation cryptoperiods, key dependencies, restore tests, and approvals** prior to destruction.

**Q13.** A review finds three HIGH findings with remediation tickets open, not yet retested. Can they be marked RESOLVED_VERIFIED?

**Answer:** No. Tickets and owner promises do not suffice. Require **fresh evidence and independent verification**; meanwhile keep status OPEN/IN_PROGRESS/READY_FOR_RETEST.

**Q14.** Seeing TLS 1.3 enabled, can a review conclude all traffic achieves forward secrecy?

**Answer:** No. Check **(EC)DHE, PSK-only, PSK+DHE, 0-RTT**, and session-secret management. A protocol version string alone does not prove equal FS across all handshake modes.

**Q15.** Can KMS encryption context replace all tenant business authorization?

**Answer:** No. Context adds binding on wrapped DEKs, yet applications must still verify **principals and resource permissions**. Data ciphertext AAD is also a separate control.

**Q16.** Should policy reviews archive raw DEKs or private keys as "proof" of key state?

**Answer:** No. Rely on **key references, attributes, audit events, operation outcomes, and controlled evidence**. Exporting raw secrets just for auditing increases breach risk.

**Q17.** An inventoried key's owner left the company. Beyond editing the owner name, what must the review check?

**Answer:** Inspect **custodians, handoff plans, grants, tokens/smart cards, recovery shares, and approval chains**. Updating metadata does not revoke real access.

**Q18.** Why isn't "key policy drift" always fixed by rotating keys?

**Answer:** Drift may involve **broad Decrypt rights, wrong trust roots, missing AAD in code, expired exceptions, or backups missing KEKs**. Each cause needs tailored remediation; rotation fixes only certain cases.

**Q19.** What makes a review sign-off honest?

**Answer:** Explicitly stating **scope, baseline version, coverage, evidence limits, open findings, residual risks, exceptions, approvers, and next actions**, instead of hiding gaps behind a blanket PASS.

**Q20.** How does crypto-agility relate to policy review?

**Answer:** Periodic reviews assess whether current profiles/algorithms/protocols still satisfy **threat models, lifecycles, interoperability, and new standards**, driving versioned, approved migrations free of downgrades.

## 24. Conclusion

**Policy review is the feedback loop turning cryptographic policy from paperwork into verifiable governance.** Doing it well requires inspecting **policy suitability, implementation correctness, and operational effectiveness**, backed by evidence with clear sources, scope, timestamps, and integrity.

In Java key-management systems, reviews must span **key inventory, owners/custodians, KMS/HSM attributes and IAM grants, DEKs/KEKs and envelope encryption, AES-GCM nonces/AAD/tags, digital signatures and trust, password KDFs, TLS/key establishment, key lifecycles, rotation, revocation, backups/restores, exceptions, and auditing**. Metadata checks can be automated; decisions on **risk, threat models, incident response, key destruction, and approvals** require clear human accountability.

**A cryptographic policy retains value only when the organization knows which policy applies, can prove real compliance, catches drift early, and independently verifies that risks were genuinely resolved.**
