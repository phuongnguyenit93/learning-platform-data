# Policy exception — Cryptographic key management policy exceptions

> **Chapter:** Key policy  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation through revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key-protection systems.

## 1. Learning objectives

After this lesson, you can:

1. Explain what a **policy exception** is in cryptographic key management, why exceptions require valid justification, and why they never erase risk.
2. Distinguish **policy exception**, **temporary exception**, **risk acceptance**, **general policy change**, **violation incident**, and **emergency break-glass access**.
3. Describe an exception record covering **target key/asset, deviated requirement, rationale, threat model, blast radius, compensating controls, owner, approval, expiration, and remediation plan**.
4. Evaluate real cases: delayed KEK rotation, legacy algorithms kept decrypt-only, private keys outside HSMs, exportable key material, missing inventory owners, or phased mTLS migration.
5. Design a workflow **proposal -> risk analysis -> approval -> scoped enforcement -> monitoring -> expiry/closure** grounded in least privilege and separation of duties.
6. Distinguish **exception approval decisions** from **actual technical controls** in KMS/HSM/IAM/CI/CD; never treat a ticket as key protection.
7. Sketch **YAML/JSON, Java rule validation, and SQL** to govern exceptions, enforce expirations, catch orphaned exceptions, and generate audit evidence.
8. Connect policy exceptions to **cryptoperiods, rotation/rewrap/re-encrypt, backup/DR, incident response, BYOK/HYOK, key inventory, and auditing**.

## 2. What is a policy exception?

A **policy exception** is a **controlled decision, approved by authorized authority**, permitting a specific target/scope to **deviate from a specific policy requirement** for a defined duration and under explicit conditions. Exceptions exist to manage real-world incompatibilities, not to abolish security standards.

For example, an organization's policy requires: "All production KEKs must have an owner, be protected inside an approved KMS/HSM, have a rotation plan, and disallow raw key material export." A legacy system cannot migrate its KEK to KMS right away pending library upgrades, so it proposes a **temporary exception** specifically for *storing the KEK in KMS*.

That decision must explicitly answer:

- **Which key**, environment, and data are affected?
- Which requirement is deviated from and **why**?
- What new risks arise, and who bears the consequences?
- What verifiable **compensating controls** are in place?
- Who holds authority to **accept residual risk**?
- When must remediation complete, and who is accountable?
- If the exception expires unfixed, **what will the system do?**

**An approved exception does not turn a weak configuration into a strong one.** It merely records a governed decision with bounded scope, residual risk, and control obligations.

### 2.1. A short example

```text
Standard requirement:
  Production KEKs must reside in an approved KMS/HSM.

Reality:
  LegacyArchive stores its KEK in a protected keystore on a VM.
  KMS integration is pending because the app lacks wrap/unwrap API support.

Proposed exception:
  EXC-KEY-2026-041
  Applies only to LegacyArchive production, exact inventoried KEK version.
  Forbids onboarding new workloads onto the legacy key-storage pattern.
  Requires permission review, no KEK export, host access restrictions.
  Requires detection/auditing, protected backups, and restore testing.
  Migration deadline approved by owner per policy.
  If overdue: block scope-expanding deployments; escalate.
```

This is an **educational example**. Whether a VM protected keystore qualifies as an acceptable compensating control depends on **threat model, real infrastructure, and policy**, not merely filling out a form.

### 2.2. Different from "risk accepted, nothing left to do"

Properly governed exceptions produce:

1. **Evidence** why immediate compliance isn't feasible.
2. **Decision authority** from the right risk management tier and data/key owners.
3. **Technical guardrails** and concrete usage constraints.
4. **Accountable execution owner** for compensating controls and exit milestones.
5. **Review cadence** and early-revocation conditions.
6. **Audit trail** proving the decision applied strictly within scope and timeframe.

A comment like `// security exception approved` in code is not trustworthy exception governance.

## 3. Why do exceptions arise in key management?

Even rigorous key management programs hit practical constraints:

- **Legacy** systems need time to change algorithms or ciphertext formats.
- **IoT/hardware** devices lack immediate support for newer curves, key sizes, or HSM APIs.
- Keys needed for **historical data decryption** cannot be destroyed due to retention/backups.
- External partners still mandate **older certificate/signature/key-transport profiles** under contract.
- **Mass rotation** risks outages without prior restore testing.
- A KMS/HSM region temporarily lacks a desired mode/algorithm or import/unwrap feature.
- Incomplete **owner/dependency inventory** requires planned discovery and remediation.
- Vendor outages require operating a **pre-designed, bounded contingency mode**.

These constraints can **justify requesting an exception**. They **do not automatically guarantee** approval.

### 3.1. Exceptions are never the default path

If a team can adopt an approved API without major impact, requesting an exception simply because "it's easier to code" lacks merit. Requesters must clarify:

- Which **policy-compliant** solutions were evaluated?
- Why can't they ship immediately, backed by evidence?
- What are the real costs, operational risks, and remediation timelines?
- Can the exception be **narrowed** to historical data only, forbidding new keys/ciphertexts?
- What alternate controls cut attack likelihood or impact?
- If denied, what is the safest fallback plan?

### 3.2. Exceptions cannot override every boundary

An internal workflow **cannot legalize** violating laws, mandatory contracts, or requirements the organization designated **non-waivable**.

For instance, if binding regulations **mandate** keeping key material inside validated HSMs for certain transactions, an application manager cannot sign a ticket waiving that rule. Escalate to **legal, compliance, and risk authorities**; in some cases **no exception is possible** and the affected workflow must halt.

**Risk acceptance is a governance decision, not a license to grant waivers beyond one's authority.**

## 4. Distinguishing exception, deviation, waiver, change, and break-glass

| Concept | Meaning | Example | Pitfall to avoid |
| --- | --- | --- | --- |
| **Policy exception** | Scoped, time-bound, approved deviation from a rule | Legacy KEK misses HSM requirement for 60 days | Never use as "blanket policy exemption" |
| **Risk acceptance** | Authorized party accepts **residual risk** | Accepting remaining risk after compensating controls | Does not excuse ignoring conditions |
| **Temporary deviation** | Describes an observed gap during a window | Planned rotation delay | Having a deviation doesn't mean it's approved |
| **Waiver** | Term exempting a requirement in a specific context | Requirement waived for specialized hardware | Exact definition varies by org; never assume permanent |
| **Policy change** | Updating standards broadly going forward | Changing algorithm/cryptoperiod standard for a system class | Don't abuse repeated exceptions to dodge policy updates |
| **Incident / violation** | Unauthorized behavior or breach that already happened | Private key leaked, unauthorized export | Never approve retroactive exceptions to erase violations |
| **Break-glass** | Controlled emergency privilege/path | Temporary access to restore service | Never turn into a permanent grant |
| **Exception closure** | Closing after remediation and verification | KEK moved to KMS, restore test passed | Don't close merely because ticket expired on paper |

**Names** vary across GRC tools and ticketing systems. What matters is distinguishing **gap detection**, **pre-approval**, **control enforcement**, **violation investigation**, and **evidence-based closure**.

### 4.1. Never auto-grant "retroactive exceptions"

If a team already exported a production private key into a plaintext file against policy, requesting an exception afterward **does not erase what happened**. That may be an incident requiring investigation:

- Was the key read or copied by unauthorized people?
- Must the key rotate/revoke, data re-encrypt, or signatures be audited?
- Who had access to files/logs/backups holding the key?
- Must incident response or regulatory notification trigger?

Only after handling the incident can the organization evaluate a **forward-looking operating plan**; if any deviation persists, review an explicit exception separately without burying the prior breach.

## 5. Principles for safe exception governance

### 5.1. Exceptions must be specific, minimal, and time-bound

An exception must constrain:

- **Target:** key resource/version, key family, certificate/key handle, service, tenant, or data asset.
- **Operations:** e.g., historical `Decrypt` or old-signature `Verify` only; never implicitly allow new `Encrypt`/`Sign`.
- **Environment:** production/staging, account, region, and trust domain.
- **Algorithm/profile:** exact deviated clause and permitted configuration.
- **Timeframe:** `effectiveFrom`, `expiresAt`, review cadence, and early-termination triggers.
- **Principals:** permitted identities and workloads, plus rate/volume limits where relevant.

"Allow the whole company to use weak keys as needed" is **far too broad** to govern an exception.

### 5.2. Accountable owners and approvers

- **Requester:** submits request, facts, and remediation plan.
- **Key owner:** accountable for lifecycle and key-level impact.
- **Data/application owner:** assesses data, customers, availability, and dependencies.
- **Security/crypto architect:** analyzes threat model and active protective boundaries.
- **Risk/compliance authority:** decides whether residual risk is acceptable within compliance bounds.
- **KMS/HSM custodian:** implements controls within permissions; never self-approves waivers.

These roles need not be six separate individuals in small orgs; however, **requesters must never grant their own access, self-approve high-risk exceptions, and self-attest closure** without independent oversight.

### 5.3. Compensating controls must be verifiable

"Heightened security," "we'll be careful," or "ops will monitor" **fail** unless they specify:

- What **concrete** control operates.
- **Who** runs it.
- Evidence and **how it is tested**.
- Cadence or **trigger conditions**.
- Response if the control fails or turns off.

For instance, a delayed-rotation exception may mandate **blocking new grants**, scoping historical decrypt to narrow KMS/IAM principals, alerting on any `Encrypt` calls to the old key, and passing restore tests before cutover.

### 5.4. Fail closed outside approved scope

Approval `KEY-EXC-42` for `archive-prod-key-v1` never authorizes `archive-prod-key-v2` or `payments-master-key`.

If a request's key ID, operation, principal, environment, or timestamp **does not match**, apply the **baseline policy**—typically denying non-compliant operations. Never fall back to "close enough exception" matching.

### 5.5. Exceptions must not become permanent defaults

Cap **renewal counts**, escalate approval authority on extensions, and require migration progress proof. If the same exception repeats across teams, that signals an **architecture or policy issue to fix**, not endless standalone tickets.

## 6. Policy structure: baseline, hard requirements, and exceptions

Policy spans multiple tiers:

```mermaid
flowchart TD
    A["Law / compliance / contractual obligations"] --> B["Enterprise cryptographic baseline"]
    B --> C["Key-management policy + data classification"]
    C --> D["Application / tenant / environment rules"]
    D --> E["KMS/HSM/IAM technical enforcement"]
    D --> F["Requested policy exception"]
    F --> G{"Authority and approval conditions met?"}
    G -->|"No"| H["Reject / remediation / escalation"]
    G -->|"Yes"| I["Approved scoped exception + controls"]
    I --> J["Enforce and monitor within scope"]
    J --> K["Expire, remediate, or formally review"]
```

Requirements can be tiered:

| Tier | Example | Exemption eligibility |
| --- | --- | --- |
| **Legal/contractual** | Data must follow mandatory regulatory protections | Cannot be waived by internal decision alone |
| **Cryptographic hard gate** | Never log plaintext private keys; forbid unauthorized exports | May be designated non-waivable |
| **Organization baseline** | KMS/HSM requirements, cryptoperiods, minimum key sizes | Assessed via authorized risk exception workflow |
| **Operational standard** | Inventory metadata fields, review cadences, key tags | Eligible for compensating plans and remediation deadlines |
| **Technical implementation** | KMS key policies, CI/CD gates, workload IAM | Must align with approved decisions and audit |

**Never label a rule a "hard gate" while leaving an unconditional override button.** If an exemption path exists, specify who holds authority and minimum conditions; if truly non-waivable, bring the system into compliance or shut down the feature.

### 6.1. Cite exact policy requirement IDs

A solid exception references **policy version and requirement ID**, e.g.:

```text
policyRef: KEY-MGMT-v3
requirementId: KM-ROT-04
requirementText:
  "Production KEKs must undergo periodic cryptoperiod review
   and rotate to fresh keys within approved deadlines."
```

Avoid writing "exception to security policy" without citing the exact clause. When policy versions change, you must know **which requirement** each exception relies on and whether it needs re-review.

### 6.2. Can one exception cover multiple deviations?

It happens, yet **splitting them is usually safer** to avoid overly broad approvals. Lacking an HSM, having an exportable key, missing an owner, and overdue rotation are **distinct risks** needing separate findings and controls.

If one record bundles multiple clauses, explicitly record **each requirement ID, impact, control, owner, deadline, and approval** instead of rubber-stamping "exception approved."

## 7. Scoping exceptions accurately

### 7.1. Multi-layered scope

You may need to specify:

```text
organization / business domain
environment (prod/staging/dev)
cloud provider / account or project / region
service / application / workload identity
tenant / data classification / object family
key family / key resource / key material version / key ID
operation (Encrypt, Decrypt, Sign, Verify, Wrap, Unwrap, Export...)
algorithm / key size / wrapping mode / context
start time / expiration time
approval and compensating controls
```

Not every field applies to every key; yet **every field that bounds risk** must be precise enough to prevent unintended use.

### 7.2. Aliases alone cannot identify historical keys

Alias `billing-kek-prod` can switch from `v1` to `v2`. If an exception grants **decrypt-only on v1** yet enforcement checks only the alias, the exception could:

- Stop matching v1 once the alias moves.
- Accidentally permit v2.
- Miss backups still unwrapping with v1.

Record **concrete key resource/ID and version per provider semantics**, treating aliases purely as convenience references.

### 7.3. Scope includes actors and data

An exception for `archive-reader` does not apply to every workload touching KMS. An exception for `archive-before-2024` data does not permit creating new ciphertexts with legacy algorithms.

For multi-tenant systems, confirm:

- Which tenants agreed to or depend on the exception?
- Are keys shared across tenants?
- Do customer contracts forbid exceptions in their scope?
- Who assesses impact on deletion, backups, and access?

**Never trust client-declared `tenantId` as scope proof.** Bind it to authenticated identity and authorization policies.

## 8. Exception categories across the key lifecycle

| Exception category | Illustrative scenario | Core risk | Scoping direction |
| --- | --- | --- | --- |
| **Algorithm/profile** | Legacy SHA-1 signatures verified during migration | Fails current algorithm baseline | Verify-only, pinned issuer, cutoff, no new signing |
| **Key strength** | Legacy device supports only lower RSA key size | Narrower security margin | Block new use where possible, limit data, sunset |
| **Key storage** | Private key not yet migrated to HSM | Exposure via OS/disk/backup/memory | Host hardening, ACLs, monitoring, migration |
| **Exportability** | App requires runtime plaintext DEK export | Larger blast radius on workload breach | Never export KEK, narrow scope, memory/log controls |
| **Rotation/cryptoperiod** | KEK overdue due to incomplete restore tests | Long-lived key, accumulated access | Decrypt-only if suitable, freeze new grants, plan |
| **Inventory metadata** | Missing dependency map for old key version | Unknown blast radius/backups | Temporary owner, discovery, block destruction |
| **Access control** | Workload needs temporary grant during migration | Abuse or cross-tenant decrypt | Scoped principal, TTL, access review |
| **Backup/DR** | Legacy backups need old private key retained | Old keys linger; governance burden | Archival access, dual control, restore tests |
| **Provider compatibility** | KMS lacks desired wrapping profile | Alternate protection path | Thorough threat model and approved APIs |
| **Certificate/PKI** | Legacy client lacks new CA root | Trust mismatch or outage | Controlled overlap, never trust-all, deadline |

### 8.1. "Legacy decrypt-only" carries lower risk than "legacy encrypt-new"

Suppose historical data uses a deprecated algorithm. When **reading to migrate**, narrow the exception to:

- Historical **Decrypt/Verify** only.
- Specific key versions and datasets.
- Zero new **Encrypt/Sign** under the old profile.
- Audited access and tight principal limits.
- **Re-encrypting** read data under a compliant algorithm where feasible.
- Deadlines, dependency purge plans, and backup checks.

This **does not make the old algorithm safe**; residual risk still depends on primitive, data, protection duration, and whether attackers already captured ciphertexts.

### 8.2. No vague exceptions for "SHA-256 passwords"

A legacy system storing passwords with `SHA256(password)` faces offline cracking. Adding salt or "allowing another year" **does not turn raw SHA-256 into a valid password KDF**.

During transition:

- Restrict affected services and users.
- Add rate limits, MFA where appropriate, and credential-abuse monitoring.
- Migrate toward **Argon2id/scrypt/bcrypt/PBKDF2** per evaluated design.
- Consider password resets or migration-on-login matching the threat model.
- Assess exposure if the verifier table already leaked.

Password storage exceptions relate to key policy yet must follow **password policy**; never disguise them as "key rotation exceptions" to downplay severity.

## 9. Risk assessment prior to approval

An exception is a **residual risk acceptance decision** after exhausting compliant alternatives and mitigations. Records require threat modeling and proportional impact analysis.

### 9.1. Assessment components

1. **Asset:** which key, protecting which data/signatures, at what classification.
2. **Exposure:** where key material lives; whether it can be exported/read/Signed/Decrypted.
3. **Threat actor:** insider, compromised workload, cloud admin, partner, network attacker, device theft.
4. **Attack path:** what permissions let an attacker leak/decrypt/forge/alter data?
5. **Blast radius:** single object, single tenant, full KEK family, root CA, or signing pipeline.
6. **Likelihood:** existing permissions, incident history, exposure surface, technical controls.
7. **Impact:** confidentiality, integrity, availability, legal, compliance, trust.
8. **Residual risk:** likelihood/impact remaining after compensating controls apply.
9. **Time window:** longer exceptions invite exploitation and configuration drift.
10. **Dependencies:** backup/DR, older key versions, contracts, partners, and revocation conditions.

**Never present a single numerical risk score as cryptographic proof.** Internal scoring models aid consistency, yet conclusions demand concrete scenario analysis.

### 9.2. Illustrative rating scale

| Dimension | Low | Medium | High |
| --- | --- | --- | --- |
| **Key scope** | Isolated test key | Single production service key | Shared multi-tenant Root/KEK |
| **Operation** | Verify-only | Historical data Decrypt with ACLs | Private key export or unrestricted Sign |
| **Exposure** | HSM with tight policy | Host-restricted encrypted keystore | Readable key file on multiple hosts |
| **Data impact** | Non-sensitive synthetic data | Internal data | Sensitive financial/health/PII |
| **Duration** | Short with concrete plan | Credible milestones | Open-ended / no end date |
| **Compensating controls** | Tested and measured effective | Partially unmeasured | Promises only |

This table **is not a formal scoring standard**. Approval tiers must follow the organization's risk matrix and compliance mandates.

### 9.3. Logging cannot "compensate" for every weakness

If a private signing key already leaked externally, turning on audits cannot stop attackers from **signing with their copy**. Trigger **revoke/rotate** and signature audits instead of proposing logging as justification to keep using a leaked key.

Likewise, if AES-GCM reused `(key, nonce)` repeatedly, logging more does not recover lost cryptographic guarantees. Audit ciphertexts, rotate keys, and evaluate re-encryption.

## 10. Compensating controls: replacing risk with effective controls

A **compensating control** is an alternate safeguard designed to reduce risk while the baseline requirement isn't yet met. It must address the **specific attack path**, not rely on generic assurances.

### 10.1. Examples by exception type

| Unmet requirement | Possible compensating controls | Limitations |
| --- | --- | --- |
| KEK not yet in HSM | Host hardening, disk encryption, strict ACLs, block export/logs, mTLS, monitoring | Lacks full hardware assurance/isolation boundary of an HSM |
| Delayed KEK rotation | Block new Encrypt/Wrap if viable, review grants, monitor use, narrow scope | Does not cure an already-compromised old key |
| Legacy verification key | Verify-only, pinned issuer/key, bound data sources/time, keep historical proof | Deprecated algorithm retains underlying weaknesses |
| Missing owner/dependencies | Temporary accountable owner, discovery, auditing, freeze deletions | Cannot prove completeness until discovery finishes |
| Broad `Decrypt` grant | Split IAM principals, scoped context, approvals, rate limits, alerts | Large residual risk remains while workload keeps broad rights |
| PSK unable to rotate immediately | Segment devices/groups, network isolation, re-auth monitoring, upgrade schedule | Exposed PSK still usable off-channel if unblocked |
| HSM API unsupported | Evaluate alternate provider, code review, protection boundary, tight cryptoperiod | Never claim an unvalidated alternate is a validated HSM |
| Cannot destroy old key due to backups | Decrypt-only, locked archival role, dual control, restore drills | Old key remains a sensitive asset needing protection |

### 10.2. Define verification evidence

Instead of "Tight access controls exist," specify:

```text
controlId: CTRL-KEY-ACCESS-17
description:
  Only workload archive-reader-v2 may call KMS Decrypt on key-v1.
enforcement:
  IAM key policy, workload identity, and app object authorization.
test:
  Negative tests from 3 unauthorized workloads must fail.
  Positive tests limited to archive datasets per policy.
monitoring:
  Alert on any grant change or Decrypt outside scheduled job windows.
owner:
  Platform Security + Archive Owner.
evidence:
  Links to secret-free policy export, test runs, audit reviews.
```

**Do not treat one `Denied` test result as proving every access path is blocked.** Check role inheritance, break-glass accounts, cross-account grants, service accounts, and cloud admin capabilities across trust boundaries.

### 10.3. Exposure-reducing vs. impact-reducing controls

These two groups differ:

- **Reduce likelihood:** tight IAM scopes, network segmentation, HSMs, hardening, short-lived credentials, detection.
- **Reduce impact:** per-tenant DEKs/KEKs, bounded data scopes, per-service signing keys, fast rotation, kill switches, incident plans.

An exception should never preserve a **shared KEK indefinitely** solely because KEK access is logged. Architectural refactoring may be needed to shrink **blast radius**.

### 10.4. When no real compensation exists

If residual risk exceeds acceptable thresholds with no adequate technical mitigation, **reject the exception, isolate the feature, halt new data creation, or redesign the architecture**.

Never treat "business need outweighs risk" as a magic formula replacing risk analysis and proper authority.

## 11. Who requests, approves, and executes?

Organizations need an **exception approval matrix** scaled by risk tier, data classification, purpose, and key type. A KMS admin understands the platform yet lacks authority to accept business or legal risk unilaterally.

| Role | Responsibility | Must not unilaterally hold |
| --- | --- | --- |
| **Requester / application owner** | Documents need, compliant options tried, migration plan | Self-approval rights |
| **Key owner** | Confirms inventory, scope, cryptoperiod, blast radius | Unrestricted export/decrypt rights |
| **Data owner** | Assesses data, retention, customers, impact | IAM/KMS policy edit rights |
| **Security/crypto reviewer** | Reviews threat model, algorithms, compensating controls | Authority to accept arbitrary business risk |
| **Risk/compliance authority** | Accepts residual risk within charter and compliance limits | Ability to make weak primitives secure |
| **KMS/HSM custodian** | Applies configs/grants, tests, and audits approved changes | Authority to self-waive policy |
| **SOC/auditor** | Monitors, detects drift, checks evidence | Rights to hide or delete incidents |
| **Incident commander** | Coordinates break-glass privileges during emergencies | Indefinite elevated privileges |

### 11.1. Illustrative RACI

| Activity | Requester | Key owner | Security | Risk authority | Custodian | SOC/Audit |
| --- | --- | --- | --- | --- | --- | --- |
| Propose exception and roadmap | **R** | C | C | I | C | I |
| Define key scope and dependencies | R | **A** | C | I | R | I |
| Threat model, validate controls | C | C | **A/R** | C | C | I |
| Accept residual risk | I | C | C | **A/R** | I | I |
| Apply IAM/KMS/HSM changes | I | C | C | I | **A/R** | I |
| Monitor drift and violations | I | C | C | I | R | **A/R** |
| Confirm closure and remediation | R | **A** | C | C | R | I |

This is an **example responsibility matrix**, not mandatory for all enterprises. Define one clear **A — Accountable** party per decision; root CAs, master KEKs, or financial signing keys may require dual control/quorum and executive sign-off.

### 11.2. Approval conditions

1. **Requester and approver** must be separated according to risk tier.
2. **Key owner** acknowledges scope and accountability even when risk authority signs last.
3. Approvers must hold **authority matching the risk tier**; a team lead cannot waive policy for an enterprise master key.
4. Customer/partner-facing exceptions require checking **contracts, notices, and consent**.
5. Changing scope, algorithm, owner, key version, or expiry typically mandates **re-approval**.
6. Past approvals **never pre-approve** renewals.

### 11.3. When an owner changes teams or leaves

Exception records should track `ownerTeamId`, primary contact, backup contact, escalation path, and audit history. On owner handoff, **transfer residual risk, deadlines, controls, and migration tasks**, not just an email field. Also review KMS grants, break-glass accounts, and approval privileges.

## 12. Policy exception lifecycle

A complete workflow tracks meaningful state transitions:

```text
DRAFT
 -> SUBMITTED
 -> UNDER_REVIEW
 -> APPROVED / REJECTED
 -> ACTIVE (once controls are verified)
 -> REMEDIATION_IN_PROGRESS
 -> RESOLVED / EXPIRED / REVOKED
 -> CLOSED (evidenced and signed off)
```

- **APPROVED:** decision permitting deviation under issued terms.
- **ACTIVE:** within validity window, controls deployed and verified.
- **EXPIRED:** past deadline; no longer valid authority for out-of-baseline operations.
- **REVOKED:** terminated early due to control failure, incident, or shifting risk.
- **RESOLVED:** returned to baseline or exit plan completed.
- **CLOSED:** verified and archived for audit.

### 12.1. Workflow diagram

```mermaid
flowchart TD
    A["Exception proposal and docs"] --> B["Check scope, requirement ID, and compliant options"]
    B --> C["Security review: threat model, controls, residual risk"]
    C --> D{"Allowed by legal/compliance/hard gates?"}
    D -->|"No"| X["Reject / redesign"]
    D -->|"Yes"| E["Risk authority decision"]
    E --> F{"Approved?"}
    F -->|"No"| X
    F -->|"Yes"| G["Custodian configures bounded limits"]
    G --> H["Test controls and record evidence"]
    H --> I["ACTIVE: window, monitoring, reviews"]
    I --> J{"Exit criteria met?"}
    J -->|"Yes"| K["Return to baseline and verify"]
    J -->|"No"| L{"Expired or control failure?"}
    L -->|"No"| M["Periodic / event-driven review"]
    M --> I
    L -->|"Yes"| N["Expire/revoke, escalate, and contain"]
    N --> O["Remediate or seek new decision"]
    O --> K
    K --> P["CLOSE and preserve history"]
```

### 12.2. Approval decision vs. KMS activation

An approved ticket **does not grant `Decrypt` access** while IAM/KMS still denies it. Conversely, a KMS admin can technically grant access without an approved ticket; **a successful grant does not imply risk acceptance**.

Synchronize the **decision plane** (GRC/tickets/registry), **enforcement plane** (KMS/HSM/IAM/CI/CD), and **observation plane** (auditing/monitoring).

### 12.3. Distinct lifecycle timestamps

```text
requestedAt
submittedAt
reviewedAt
approvedAt
effectiveFrom
activatedAt
expiresAt
reviewDueAt
lastControlVerifiedAt
closedAt
```

Never backdate approvals to mask past violations. An exception can be approved ahead of time and transition to **ACTIVE** only after controls deploy and pass testing.

## 13. Mandatory metadata for exception records

| Group | Suggested fields | Why needed |
| --- | --- | --- |
| **Identity** | `exceptionId`, `schemaVersion`, `status` | Distinguishes decisions and revisions |
| **Policy** | `policyRef`, `policyVersion`, `requirementIds` | Pinpoints deviated clauses |
| **Scope** | `keyResourceIds`, `keyVersions`, `services`, `tenantScope` | Blocks applying waivers out of scope |
| **Operations** | `allowedOperations`, `algorithmProfile` | Limits to approved ops like Decrypt/Verify |
| **Ownership** | `requesterId`, `keyOwnerTeamId`, `dataOwnerId`, `custodianId` | Accountability and escalation |
| **Risk** | `riskTier`, `threatModelRef`, `residualRiskRef` | Proof of risk acceptance |
| **Controls** | `compensatingControls`, `testEvidenceRefs`, `monitoringRefs` | Verifies risk mitigation |
| **Approval** | `approvedBy`, `approvedAt`, `approvalScope` | Approver identity and authority |
| **Validity** | `effectiveFrom`, `expiresAt`, `reviewDueAt` | Enforcement window and review schedule |
| **Exit** | `remediationPlanRef`, `milestones`, `exitCriteria` | Completion accountability |
| **Audit** | `changeHistoryRef`, `incidentRefs`, `revisions` | Traceability and auditing |
| **Dependencies** | `dataAssets`, `backupRefs`, `keyInventoryRefs` | Impact scope on rotation/destruction |

### 13.1. Scope must target the key version level

Alias `billing-kek-prod` can repoint from v1 to v2. A v1 decrypt-only exception **must not apply** to v2. Use canonical key identity across provider/account/region/resource/version where API semantics support it.

When a provider **does not expose versions** in that manner, identify the key accurately per actual capabilities without inventing fake timestamp-based versions.

### 13.2. Records must never hold key material

Never place values like these in tickets, GRC tools, or SQL inventories:

```text
privateKeyPem
plaintextDek
kekBytes
recoverySeed
hsmAdministratorPin
pskRaw
passwordPepper
apiTokenRaw
backupKeySecretShares
```

Records store **references and links to control verification evidence**, never raw keys.

## 14. YAML: decrypt-only exception for a legacy key

The snippet below is **illustrative governance data**, not a direct import format for any KMS.

```yaml
schemaVersion: 1
exceptionId: EXC-KEY-2026-041
status: ACTIVE
title: LegacyArchive decrypt-only during migration

policy:
  policyRef: KEY-MGMT-v3
  requirementIds: [KM-ROT-04, KM-STORAGE-02]

scope:
  environment: production
  service: LegacyArchive
  dataClassification: confidential
  tenantScope: [archive-business-unit]
  keyResources:
    - provider: managed-kms
      accountRef: security-prod
      region: primary-region
      resourceId: archive-kek-v1
      materialVersion: "v1"
  allowedOperations: [Decrypt, Unwrap]
  forbiddenOperations: [Encrypt, Wrap, Export, ScheduleDeletion]
  purpose: Read legacy files for migration only

risk:
  riskTier: high
  threatModelRef: risk/legacy-archive-key
  residualRiskDecisionRef: risk-acceptance/2026-041

ownership:
  requesterTeamId: archive-platform
  accountableKeyOwnerTeamId: archive-security
  dataOwnerTeamId: records-management
  custodianTeamId: kms-platform
  backupOwnerTeamId: security-operations

compensatingControls:
  - id: ctrl/approved-workload-only
    evidenceRef: test/legacy-archive-iam-deny
  - id: ctrl/unwrap-alert
    evidenceRef: audit/archive-unwrap-alert
  - id: ctrl/no-new-ciphertext
    evidenceRef: ci/archive-new-write-deny
  - id: ctrl/restore-validation
    evidenceRef: dr/archive-restore-evidence

approval:
  decision: APPROVED
  approverRole: enterprise-risk-authority
  approvalTicketRef: change/2026-041
  approvedAt: "2026-11-10T10:00:00Z"

validity:
  effectiveFrom: "2026-11-11T00:00:00Z"
  expiresAt: "2027-02-01T00:00:00Z"
  reviewDueAt: "2026-12-10T00:00:00Z"

exit:
  remediationPlanRef: project/archive-key-migration
  exitCriteria:
    - "No new writes under legacy key"
    - "All active objects migrated or documented for retention"
    - "Historical restore test passes"
    - "Legacy grants revoked after migration"
  closureEvidenceRef: null
```

### 14.1. YAML alone does not enforce controls

- `forbiddenOperations` is only metadata; matching **KMS IAM/key policies** are required.
- `status: ACTIVE` does not prove controls actually work.
- `approvalTicketRef` must be verified against a trusted registry.
- `expiresAt` does not automatically revoke grants without automation/runbooks.
- `tenantScope` must bind to authenticated identities/authorization.
- `riskDecisionRef` cannot waive statutory laws or hard gates.

Whenever key version, owner, scope, or data classification changes, issue a **new revision/re-approval** without overwriting historical decisions.

## 15. Java: checking exception scope prior to key usage

The Java 17 code below is an **illustrative policy evaluator**. It implements no AES/RSA/KMS crypto, grants no runtime permissions, and cannot verify external evidence; records must be loaded from a **controlled, authenticated registry**.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class KeyPolicyExceptionEvaluator {
    private KeyPolicyExceptionEvaluator() {}

    public enum Status {
        DRAFT, SUBMITTED, UNDER_REVIEW, APPROVED, ACTIVE,
        EXPIRED, REVOKED, RESOLVED, CLOSED, REJECTED
    }

    public enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY, EXPORT
    }

    public record KeyIdentity(
            String provider,
            String accountRef,
            String region,
            String resourceId,
            String materialVersion
    ) {
        public KeyIdentity {
            requireText(provider, "provider");
            requireText(accountRef, "accountRef");
            requireText(region, "region");
            requireText(resourceId, "resourceId");
            requireText(materialVersion, "materialVersion");
        }
    }

    public record ExceptionRecord(
            String exceptionId,
            String requirementId,
            KeyIdentity key,
            String environment,
            String serviceIdentity,
            Set<Operation> allowedOperations,
            Status status,
            Instant effectiveFrom,
            Instant expiresAt,
            Instant controlVerifiedAt,
            boolean authorizedApprovalVerified
    ) {
        public ExceptionRecord {
            requireText(exceptionId, "exceptionId");
            requireText(requirementId, "requirementId");
            Objects.requireNonNull(key, "key");
            requireText(environment, "environment");
            requireText(serviceIdentity, "serviceIdentity");
            allowedOperations = Set.copyOf(allowedOperations);
            Objects.requireNonNull(status, "status");
            Objects.requireNonNull(effectiveFrom, "effectiveFrom");
            Objects.requireNonNull(expiresAt, "expiresAt");
        }
    }

    public record Request(
            KeyIdentity key,
            String environment,
            String authenticatedServiceIdentity,
            Operation operation,
            String requirementId
    ) {
        public Request {
            Objects.requireNonNull(key, "key");
            requireText(environment, "environment");
            requireText(authenticatedServiceIdentity, "authenticatedServiceIdentity");
            Objects.requireNonNull(operation, "operation");
            requireText(requirementId, "requirementId");
        }
    }

    public static boolean allowsException(
            ExceptionRecord exception,
            Request request,
            Instant now) {

        Objects.requireNonNull(exception);
        Objects.requireNonNull(request);
        Objects.requireNonNull(now);

        if (exception.status() != Status.ACTIVE
                || !exception.authorizedApprovalVerified()) {
            return false;
        }

        // Valid window is [effectiveFrom, expiresAt).
        if (now.isBefore(exception.effectiveFrom())
                || !now.isBefore(exception.expiresAt())) {
            return false;
        }

        // Checks only presence of evidence; production must also
        // verify control effectiveness, freshness, and drift.
        if (exception.controlVerifiedAt() == null
                || exception.controlVerifiedAt().isAfter(now)) {
            return false;
        }

        // Exact matching only. No wildcards, alias/prefix matching, or fallbacks.
        return exception.key().equals(request.key())
                && exception.environment().equals(request.environment())
                && exception.serviceIdentity()
                       .equals(request.authenticatedServiceIdentity())
                && exception.requirementId().equals(request.requirementId())
                && exception.allowedOperations().contains(request.operation());
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

### 15.1. Results and limits of the example

- Only matching key resource/version, environment, authenticated service, requirement, and operation qualify.
- Only `ACTIVE`, approval-verified, in-window exceptions apply.
- `now == expiresAt` returns `false`.
- A timestamp on evidence does not prove **compensating controls remain effective**; verify continuously.
- Omits **tenant/data scope, policy version, key state, emergency authority, residual risk, and hard requirements**.
- Returning `false` means **no valid exception applies**; enforce **baseline policy** rather than auto-permitting the request.
- Returning `true` **does not replace** IAM/KMS/HSM authorization or application object authorization.

### 15.2. Anti-patterns to avoid

```java
// DANGEROUS: client sends an exceptionId and skips policy.
// if (request.hasExceptionId()) return true;

// DANGEROUS: scanning exceptions for anything "close enough".
// if (keyId.startsWith(exception.keyPrefix())) allow();
```

### 15.3. Negative tests

| Condition | Result |
| --- | --- |
| Exact key/version/service/operation, unexpired, verified controls | Exception eligible; IAM and other policies still apply |
| `APPROVED` but not yet `ACTIVE` | Denied by exception evaluator |
| `EXPIRED` or `REVOKED` | Denied |
| Different material version under same alias | Denied |
| Approved for `DECRYPT`, request asks `ENCRYPT` | Denied |
| Different service identity or environment | Denied |
| Different requirement | Denied |
| Timestamp equals `expiresAt` | Denied |
| Approval unverified | Denied |
| Missing control evidence | Denied |

## 16. SQL: finding expired, orphaned, and unverified exceptions

A GRC table can store exception metadata while the key inventory holds canonical key identities and the team directory holds owners. Never put plaintext secrets into exception tables.

```sql
-- PostgreSQL-style SQL, schema illustration only.
CREATE TABLE key_policy_exception (
    exception_id        VARCHAR(128) PRIMARY KEY,
    policy_ref          VARCHAR(255) NOT NULL,
    requirement_id      VARCHAR(128) NOT NULL,
    provider_key_id     VARCHAR(512) NOT NULL,
    material_version    VARCHAR(128),
    environment         VARCHAR(32) NOT NULL,
    owner_team_id       VARCHAR(128) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    effective_from      TIMESTAMPTZ NOT NULL,
    expires_at          TIMESTAMPTZ NOT NULL,
    review_due_at       TIMESTAMPTZ,
    last_control_check  TIMESTAMPTZ,
    approver_ref        VARCHAR(255),
    approval_ref        VARCHAR(512),
    remediation_ref     VARCHAR(512) NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL,
    CONSTRAINT valid_exception_window
        CHECK (expires_at > effective_from)
);

CREATE TABLE organization_team (
    team_id    VARCHAR(128) PRIMARY KEY,
    is_active  BOOLEAN NOT NULL
);
```

### 16.1. Exceptions still ACTIVE past expiry

```sql
SELECT
    exception_id,
    provider_key_id,
    material_version,
    owner_team_id,
    expires_at,
    remediation_ref
FROM key_policy_exception
WHERE status = 'ACTIVE'
  AND expires_at <= CURRENT_TIMESTAMP
ORDER BY expires_at;
```

Matches raise findings and escalations; **never auto-delete keys**. If permissions persist, contain per runbook and obtain fresh authoritative decisions rather than **defaulting to renewal**.

### 16.2. Exceptions with invalid owners

```sql
SELECT e.exception_id, e.owner_team_id, e.provider_key_id
FROM key_policy_exception AS e
LEFT JOIN organization_team AS t
       ON t.team_id = e.owner_team_id
WHERE e.status IN ('APPROVED', 'ACTIVE')
  AND (t.team_id IS NULL OR t.is_active = FALSE);
```

Raises `EXCEPTION_OWNERLESS`, assigning a temporary accountable owner per policy and revalidating risk acceptance upon ownership handoff.

### 16.3. Missing control verification

```sql
SELECT exception_id, owner_team_id,
       last_control_check, review_due_at
FROM key_policy_exception
WHERE status = 'ACTIVE'
  AND (
       last_control_check IS NULL
       OR review_due_at IS NULL
       OR review_due_at <= CURRENT_TIMESTAMP
  );
```

This query spots **missing check timestamps** without proving evidence quality; join against actual control test results.

### 16.4. Many exceptions on the same requirement

```sql
SELECT requirement_id, COUNT(*) AS active_count
FROM key_policy_exception
WHERE status = 'ACTIVE'
GROUP BY requirement_id
HAVING COUNT(*) > 5
ORDER BY active_count DESC;
```

Threshold `5` is an example review trigger: clustered exceptions on one clause may signal misaligned policy, technical debt, or workflow abuse. Analyze root causes instead of weakening baselines automatically.

## 17. Enforcement via KMS/HSM/IAM and policy-as-code

A robust system separates three layers:

1. **Governance:** GRC workflows, risk acceptance, scope, deadlines, owners, and approvals.
2. **Enforcement:** IAM/KMS/HSM/CI/CD/applications translating decisions into allowed or denied actions.
3. **Observation:** audit logs, metrics, evidence, and drift detection.

### 17.1. Runtime policy flow

```mermaid
flowchart TD
    A["Request: actor + key + operation + context"] --> B["Authenticate + application authorization"]
    B --> C["Load baseline + canonical key identity"]
    C --> D{"Baseline permits?"}
    D -->|"Yes"| G["KMS/HSM/IAM checks"]
    D -->|"No"| E["Query trusted exception registry"]
    E --> F{"Scope/window/controls match, no hard-gate breach?"}
    F -->|"No"| X["Deny + audit + signal"]
    F -->|"Yes"| G
    G --> H{"Provider and key usage permit?"}
    H -->|"No"| X
    H -->|"Yes"| I["Operation + log + exception monitoring"]
```

**A policy exception cannot make an unsupported provider algorithm work.** If an HSM lacks the required profile, change the design/hardware or adopt an approved alternative—never rename algorithms.

### 17.2. Useful enforcement checkpoints

- **IaC lint/validation:** block creating out-of-baseline keys without valid approvals.
- **Grant workflows:** require valid exception IDs before issuing temporary grants.
- **Key rotation pipelines:** allow decrypt-only on old keys while blocking new encryptions.
- **Certificate issuance:** prevent issuing out-of-profile keys/certs unless explicitly scoped.
- **Runtime KMS wrappers:** validate workload identity and object scope prior to unwrap.
- **Continuous drift monitoring:** alert when grants, key states, or operations diverge from approved exceptions.

Never trust an `exceptions.yaml` file in a pull request or a client-sent `X-Policy-Exception` header as approved proof.

### 17.3. Expiry must trigger real enforcement actions

Upon exception expiry, actions may include:

- Revoking temporary grants/bypass configurations.
- Blocking **new out-of-policy uses** while keeping retained data decryptable/verifiable safely.
- Orchestrating migration jobs, retries, and runbook-governed rollbacks.
- Auditing IAM caches, service sessions, cross-account roles, and break-glass accounts.
- Alerting on ongoing out-of-scope operations.
- Archiving revocation evidence and sign-off.

Never rely on **one single cronjob** and assume all rights vanished. Measure actual enforcement paths.

### 17.4. Restrict dangerous operations individually

`Sign` creates valid signatures even on non-exportable keys; `Decrypt/Unwrap` can return plaintext DEKs; `Export` spreads hard-to-recall secrets; `Delete/Destroy` can destroy data availability.

Therefore, an exception for **metadata or rotation** never implicitly authorizes any operation above. Every operation requires distinct scope, approvers, and controls.

## 18. Duration, renewal, and early revocation

No single day count fits all exceptions. Validity windows depend on risk tier, data, migration feasibility, compliance duties, and control strength. **Never let temporary exceptions turn indefinite.**

### 18.1. Renewal must be a fresh decision

1. Requester presents evidenced **progress and delay reasons**.
2. Owner re-verifies key scope, dependencies, and controls.
3. Security reassesses threat landscape, algorithms, incidents, and data.
4. Risk authority decides whether to continue accepting residual risk.
5. If approved, create a new revision/approval/deadline.
6. If rejected, execute containment, migration, or feature shutdown per process.

**Never backdate** approvals to paper over expired gaps.

### 18.2. Early revocation triggers

- Evidence that a private key/PSK/DEK leaked.
- Newly discovered algorithmic flaw making residual risk unacceptable.
- Data scope or tenant boundaries changed.
- Owner departed without confirmed handoff.
- Compensating control failed or auditing disabled.
- IAM grants widened or workload compromised.
- Legal/contractual duties changed.
- Migration finished and exception is no longer needed.

Revoking an exception **does not automatically mean deleting the key right away**: older keys still needed for historical decrypt/verify and backups must stay protected under scoped access to avoid data loss.

## 19. Common technical scenarios

### 19.1. Overdue KEK while backups still depend on it

`ArchiveKEK-v1` passed its **new-wrap** deadline, yet many objects and backups hold DEKs wrapped under v1. Temporary scoping may:

- Allow historical `Decrypt/Unwrap`.
- Block new `Encrypt/Wrap` under v1.
- Restrict access to specific workloads/tenants/datasets.
- Schedule rewrapping and **restore tests**.
- Alert if any new ciphertext references v1.
- Close the exception only after reconciling both live DB and backups/snapshots.

**Rewrap does not change the DEK.** If the DEK leaked, evaluate DEK replacement/re-encryption rather than just swapping KEKs.

### 19.2. Old signing keys and historical signature checks

An RSA key may lose permission to **Sign new items**, yet its public verification key/certificate stays needed to verify past signatures. In most cases, **you do not need to keep the private key solely to Verify**.

Any exception must separate signing operations, verification operations, and evidence retention; never invoke "historical verification" as an excuse to hold private keys past policy indefinitely.

### 19.3. Legacy algorithms kept decrypt-only

When old files use a deprecated mode:

1. Run decrypt/verify inside a tightly scoped migration environment.
2. Never encrypt new data under the old algorithm.
3. Enforce input integrity, format, and object scope checks where possible.
4. Re-encrypt under approved AEAD/DEKs per plan.
5. Retain evidence and backup plans.
6. Never claim re-encrypting today restores secrecy to old copies an attacker already captured.

### 19.4. HSM lacks support for newer RSA-PSS/curves

Never substitute `SHA256withRSA` PKCS#1 v1.5 for `RSASSA-PSS` and call them "equivalent"; never export plaintext private keys to bypass API limits. Assess newer hardware, alternate providers, and profile compatibility before deciding whether any narrow exception is defensible.

### 19.5. Understand primitive limitations accurately

- **HPKE Base** does not authenticate the Sender.
- **TLS/mTLS** authenticates transport peers without replacing data-access authorization.
- **Non-exportable HSM keys** do not stop compromised workloads from abusing `Sign`/`Decrypt` rights.
- **AES-GCM** forbids nonce reuse under the same key; rotation exceptions never permit repeating `(key, nonce)`.
- **Direct password SHA-256** never becomes a proper password KDF via an exception and a salt.

Describe **exact missing security properties** and attack paths, rather than writing "encryption is on so risk is low."

## 20. Emergency exceptions and break-glass

**Break-glass** is a controlled emergency access mechanism when routine workflows cannot respond fast enough to a severe incident. It **differs from scheduled policy exceptions**.

A valid example: during a KMS region outage, incident responders need **temporary permission to use a replica key in a standby region** per an approved runbook. Still, verify key material and ciphertext compatibility; **identical aliases do not guarantee identical keys**.

### 20.1. Guardrails for emergency access

- **Explicit trigger:** incident severity, real impact, why normal paths cannot handle it.
- **Authority:** incident commander plus approver/dual control per risk tier.
- **Least privilege:** narrow principal, key ID/version, operations, tenant/data scope.
- **Very short duration** or appropriate revocation/quorum controls.
- **Mandatory logging/alerts:** who activated, why, what was accessed, when it ended.
- **No secret export** unless under extremely restricted, pre-approved procedures.
- **Post-incident review:** root cause, verify zero leftover temporary grants, audit unusual data access.
- **Separated recovery paths:** one individual must never fabricate an incident, grant themselves access, and wipe audits.

### 20.2. Never wait until after an incident to file a ticket "legalizing" it

Emergencies can permit **expedited approval with post-event review and evidence** under pre-established policy. Never use retroactive tickets to whitewash unauthorized acts.

Pre-build where feasible:

```text
pre-approved emergency runbook
authorized incident roles and escalation
short-lived access mechanism
scoped KMS/HSM permissions
tamper-resistant audit evidence
automatic alert to security
post-incident independent review
```

**Emergency access is not automatically an algorithmic exception.** Never downgrade cryptography to weak modes or strip certificate validation during network/KMS outages without sound security rationale and authority.

### 20.3. When a function must stop

Systems must support **fail closed**. If an HSM holding a signing private key goes unreachable, falling back to a plaintext private key inside a container image is not a safe DR plan.

When no compliant recovery path exists, **pause signing/decryption** rather than inventing an unbounded exception that destroys secret control.

## 21. Multi-cloud, multi-tenant, BYOK, and third parties

### 21.1. Multi-cloud platforms lack identical key semantics

An exception permitting `Decrypt` on provider A cannot copy-paste onto provider B if:

- Key states/versions behave differently.
- IAM, grants, and key policies evaluate principals differently.
- HSM/KMS export/import and wrap/unwrap capabilities differ.
- Region/replication/availability models differ.
- Audit log delays and revoke/disable propagation differ.

Exception registries must record **provider, account/project, region, and exact resource ID** alongside purpose. Governance abstractions can be unified, yet enforcement must **respect real platform behavior**.

### 21.2. Exceptions in multi-tenant environments

A key shared across tenants carries a **larger blast radius** than per-tenant keys. If a team asks to delay rotating a master KEK serving 500 tenants, scope cannot state "impacts only service X" when service X handles all 500 tenants' data.

Ensure you:

1. List all dependent **tenants and data classes**.
2. Review customer-specific policies and contracts.
3. Analyze isolating individual tenants or narrowing key scopes.
4. Identify who holds authority to accept cross-partner risk.
5. Notify parties where obligations require.
6. Plan scope reduction, e.g., moving toward per-tenant KEKs/DEKs.

Never let tenant A use tenant B's exception ID simply because both share one KMS account.

### 21.3. BYOK, CMEK, HYOK, and shared responsibility

Under customer-managed keys, the service provider may **lack authority to rotate or export key material**. Yet the application still relies on key availability, unwrap permissions, and retention.

Exception records may need:

- External key reference and customer-side owner/contact.
- Internal accountable owner for product impact.
- Contract clauses and communication plans.
- Outage behavior if the customer revokes/disables the key.
- Backup/DR and retention analysis.
- Proof the service cannot unilaterally bypass customer controls.

An internal ticket **cannot grant permission** to use a key the customer disallowed. Coordinate within real shared-responsibility bounds.

### 21.4. Partners mandating legacy profiles

Suppose a partner accepts only a deprecated signature format. A transitional integration path might:

- Scope strictly to that partner, endpoint, and message type.
- Isolate signing/verification keys and policies from other services.
- Use evaluated, supported protocols/algorithms—**never mislabel schemes**.
- Limit sensitive data and persistence duration.
- Enforce migration contracts, deadlines, negative tests, and auditing.
- If non-waivable or too risky, halt integration or redesign.

## 22. Monitoring, auditing, and effectiveness metrics

Exceptions hold value only while the organization proves **conditions stay met** throughout validity.

### 22.1. Events to monitor

- Exception creation, submission, approval, rejection, activation, revocation, extension, and closure.
- Edits to owner, policy version, scope, key ID/version, and risk tier.
- Grant, key policy, and KMS/HSM role additions/changes/removals.
- `Sign`, `Decrypt`, `Unwrap`, `Encrypt` activity per provider capabilities.
- Key state transitions: enabled, disabled, pending deletion, destroyed.
- Failed or overdue control tests.
- Runtime operations outside approved operation lists.
- Alias/version shifts breaking alignment with the exception.
- App/dependency changes expanding blast radius.
- New incidents, findings, or vulnerabilities affecting residual risk.

### 22.2. What to log and what never to log

**Log controlled metadata:**

```text
timestamp
exceptionId / revision
actor or authenticated workload identity
provider key reference / key version
operation
authorization decision
policy requirementId
control result
approval/refusal reason code
correlationId
change or incident ticket reference
```

**Never log:** private keys, plaintext KEKs/DEKs, PSKs, peppers, seeds, HSM PINs, bearer tokens, or sensitive document contents. Even ciphertexts and object IDs can be sensitive under data policy; retain only what investigations require.

### 22.3. Governance metrics

| Metric | Goal |
| --- | --- |
| **Active exceptions by risk tier** | Track distribution of residual risk |
| **Exceptions expiring soon** | Spot approaching deadlines and stalled remediation early |
| **Expired still in use** | Catch active permissions lingering past expiry |
| **Compensating-control pass rate** | Measure effectiveness of alternate safeguards |
| **Median / maximum exception age** | Spot temporary deviations turning permanent |
| **Extensions per exception** | Track repeatedly renewed exceptions |
| **Unowned exceptions** | Enforce accountability |
| **Legacy-key usages after cutoff** | Detect out-of-scope new writes/signatures |
| **Policy drift remediation time** | Measure detection and cleanup speed |
| **Closure evidence coverage** | Close via verified evidence, not status clicks |

A KPI like "100% exceptions approved" **is harmful** if approvers lacked authority, controls failed, or most exceptions are overdue.

### 22.4. Continuous monitoring does not always mean real-time

Some controls fit **continuous or near-real-time checks**: grant changes, out-of-scope key calls, break-glass. Others suit periodic risk-based checks: owner attestations, restore drills, exception portfolio reviews.

Cadence should derive from **threat model, platform capability, and compliance rules**, rather than forcing one interval everywhere.

## 23. Exit strategy: returning to baseline

Every exception needs **measurable exit criteria** at proposal time. "Will fix when time permits" is not an exit plan.

### 23.1. Types of exit criteria

- **Technical:** keys moved to HSM/KMS; only approved algorithms handle new uses.
- **Data:** ciphertexts/wrapped DEKs migrated; zero active references to old keys.
- **Permissions:** temporary grants, admin accounts, and legacy principals revoked.
- **Recovery:** historical restores/verifications and DR drills succeed.
- **Observation:** zero out-of-policy uses during a defined verification window.
- **Governance:** owner, security/risk, and data owner sign off per RACI; evidence archived.
- **Findings:** zero open scope-related findings, or formally dispositioned.

### 23.2. Rewrap and re-encrypt are not interchangeable

| Action | When needed? | What it cannot fix |
| --- | --- | --- |
| **Rotate KEK** | Replace DEK-wrapping key for new uses | Old data may still require old KEK |
| **Rewrap DEK** | Keep DEK, update wrapper under new KEK | Cannot restore secrecy to a leaked DEK |
| **Re-encrypt with new DEK** | DEK weak/leaked or changing data encryption model | Cannot recall plaintext/ciphertext copies already stolen |
| **Revoke signing key** | Stop trusting/cut over to new signing key per trust policy | Still requires handling historical signatures and evidence |
| **Destroy key** | Eliminate usage once valid dependencies clear | Does not erase external backups or copies |

**Never close a rotation exception** merely because an alias moved to a new key. Inventory **actual key material versions and dependencies**.

### 23.3. Milestone roadmap

```mermaid
flowchart LR
    A["T0: Approved exception"] --> B["M1: Narrow grants & block new writes"]
    B --> C["M2: Deploy baseline-compliant build"]
    C --> D["M3: Rewrap/re-encrypt/rotate within scope"]
    D --> E["M4: Restore + negative tests"]
    E --> F["M5: Revoke temporary paths"]
    F --> G["M6: Owner/Security sign-off, close"]
```

Each milestone needs **accountable owners, progress metrics, and rollback plans**. If migration fails, never auto-extend permissions or turn on weak fallbacks; assess the failure, risk, and fresh decisions.

### 23.4. Verifying exception closure

Closure records must answer:

1. Does the deviated requirement now satisfy baseline?
2. Were current key ID/version, IAM grants, and algorithm profile verified from **authoritative sources**?
3. Did any out-of-scope ciphertexts, backups, tenants, or services miss migration?
4. Did legacy activity actually halt, or was only an alias renamed?
5. Can logs/audits trace the full decision and action history?
6. If any residual risk remains, is it covered by a new valid record/condition?

**Never delete exception history** after closure; retain records per governance/audit schedules.

## 24. Case study: delaying KEK rotation in an Archive system

### 24.1. Context

An invoice archive platform uses envelope encryption:

- Each invoice is encrypted with an **AES-256 DEK** under AES-GCM.
- DEKs are wrapped by a KMS **KEK**.
- KEK `archive-kek-v1` is nearing its cryptoperiod cutoff for **new wraps**.
- Archive team is migrating to `archive-kek-v2`, yet **some backups and batch jobs** still reference v1.
- Migration lacks sufficient multi-year restore test coverage.

Archive team asks to "extend v1 for all operations for six more months." That proposal is **far too broad**.

### 24.2. Threat model and scope analysis

**Risk of halting v1 immediately:** historical DEKs cannot unwrap, locking out invoices and backups and breaking retention.

**Risk of keeping v1 for new writes:** prolongs key lifetime, piles up v1-dependent ciphertexts, widens blast radius if compromised.

**Risk of broad grants:** compromised workloads can bulk-unwrap DEKs despite non-exportability.

**Properly narrowed scope:**

- Exact `archive-kek-v1` resource/version only.
- Historical `Decrypt/Unwrap` on identified datasets only.
- Zero new `Encrypt/Wrap` or broad grants.
- Restricted to authorized workloads, data scopes, tenants, and accounts/regions.
- Auditing, alerts, time window, and exit milestones included.

### 24.3. Role-based decisions

- **Archive owner** enumerates dependencies, backups, rewrap progress, and acceptance criteria.
- **Data owner** confirms retention horizon and restore expectations.
- **Security** evaluates threat model, permissions, and compensating controls.
- **Risk authority** approves residual risk within charter.
- **KMS custodian** configures grants/guardrails and runs tests.
- **SOC** monitors `Decrypt/Unwrap` and alerts on out-of-scope use.

### 24.4. Compensating controls

| Control | Implementation | Evidence |
| --- | --- | --- |
| **No-new-wrap** | Reject all new Wrap/Encrypt calls under v1 | Negative tests and logs |
| **Workload restriction** | Permit only archive-migration/approved-reader principals | KMS grants + service auth tests |
| **Object authorization** | Verify tenant/object before KMS Decrypt | Integration tests, audits |
| **Usage visibility** | Alert on any v1 `Encrypt`, grant change, or unwrap spike | Dashboards + alert tests |
| **Migration tracking** | Count wrapped DEK refs still on v1 | Dependency reconciliation |
| **Restore validation** | Restore backups across time horizons | DR evidence |
| **Expiry handling** | Pre-expiry events and containment on expiry | Runbook + access revocation tests |

### 24.5. What goes wrong if mishandled?

**Error A — Deleting KEK v1 once alias points to v2.** Old backups can no longer unwrap without a valid recovery key path. Always reconcile **versions/dependencies** before destruction.

**Error B — Allowing new Encrypts under v1 throughout the exception.** v1-dependent ciphertexts keep growing, so migration never finishes on schedule.

**Error C — Approving ticket without narrowing IAM grants.** Exception looks tight on paper while other workloads can still `Decrypt`; controls never actually enforced.

**Error D — DEK previously leaked.** Rewrapping DEKs to v2 does not remediate exposure of the old plaintext DEK; evaluate DEK replacement and re-encryption.

### 24.6. Closure criteria

Post-migration:

1. Zero active new ciphertexts under v1.
2. Any remaining v1-referencing data has valid retention/backup disposition.
3. Rewrap/re-encrypt evidence reconciled.
4. Restore/rollback tests pass.
5. Temporary grants revoked.
6. Risk/owner/security confirm controls no longer need the exception.
7. Inventory, runbooks, and audits updated.

**Case conclusion:** a good exception helps systems **ratchet risk down cleanly back to policy**, never letting technical debt grow unchecked.

## 25. Mistakes to avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using exceptions to drop all controls | Unbounded risk | Requirement IDs, narrow scope, hard gates |
| Ticket approved yet IAM never updated | Real permissions diverge from decision | Sync governance and enforcement |
| Existing KMS grant treated as approval | Bypasses risk authority | Separate approval from execution |
| Exceptions without expiry | Bypasses turn permanent | Time windows and periodic reviews |
| Automatic renewals | Eliminates risk reassessment | Require fresh approval for extensions |
| Writing only "business need" | No threat model | Evaluate alternatives and residual risk |
| Compensating with "logging enabled" | Fails against leaked keys or nonce reuse | Tailor controls to specific attack paths |
| Approving on alias instead of key version | Scope drifts after rotation | Canonical key identity |
| Using wildcard services/accounts/tenants | Exceeds accepted scope | Explicit allowlists, deny-by-default |
| Granting `Decrypt` automatically includes `Encrypt` | Creates more legacy ciphertexts | Scope by exact operation |
| Exporting private keys for "easy migration" | Exposes keys outside security boundary | Use proper HSM/KMS APIs and policies |
| Turning off cert validation on PKI errors | MITM, peer spoofing | Fix trust/identity properly |
| Weak crypto fallback on API failures | Uncontrolled downgrade | Fail closed or standard DR |
| Deleting old key right at expiry | Backup data loss | Dependencies + restore tests |
| Assuming rewrap suffices after DEK leak | Old DEK still decrypts data | Evaluate re-encrypt with fresh DEK |
| Approver self-approving own exception | Conflict of interest | Separation of duties |
| Fixing outages with permanent grants | Risky privileges linger post-incident | Break-glass TTL + post-review |
| Editing decision history on scope changes | Breaks traceability | New revision and audit |
| Expired exceptions still actively used | Policy breach, widening exposure | Expiry enforcement and containment |
| Deleting records upon closure | Loses audit evidence | Retention and immutable history |
| Testing only happy paths | Bypasses across accounts/regions missed | Negative tests and drift monitoring |

## 26. Exception approval and operation checklist

| Question | Minimum evidence |
| --- | --- |
| **Matches policy?** | Policy version and requirement ID |
| **No immediate compliant path?** | Evaluated alternatives and feasibility rationale |
| **Scope tight enough?** | Key ID/version, operation, service, environment, tenant |
| **Owner and custodian confirmed?** | Team directory, RACI, escalation |
| **Dependent data/backups known?** | Key inventory and dependency graph |
| **Concrete threat model?** | Attack paths, likelihood, impact, blast radius |
| **Authorized approver?** | Authorized risk approver and approval ref |
| **No non-waivable breaches?** | Legal/compliance/contract/hard-gate review |
| **Controls actually working?** | IAM/KMS configs, negative tests, audit evidence |
| **Zero raw keys in records?** | Schema/attachment review |
| **Bounded time and reviews?** | Effective/expiry/review timestamps |
| **Clear exit criteria?** | Migration milestones and owner |
| **Control-failure plan ready?** | Escalation/containment/incident runbook |
| **Anti-drift active?** | Monitoring grants/algorithms/out-of-scope use |
| **Overdue handling tested?** | Revocation/expiry enforcement tests |
| **History/DR covered?** | Restore tests, retention/old-key inventory |
| **Renewals re-evaluated?** | Decision revision, fresh risk evidence |
| **Evidenced closure?** | Baseline restored, grants stripped, owner sign-off |
| **Cross-cloud/tenant tested?** | Negative tests for disallowed scopes |
| **Audit trail intact?** | Actor, action, reason, timestamps, approvals |

## 27. Self-check exercises

**Q1.** A team misses KEK rotation and puts `// exception approved` in code. Does that qualify as an exception?

**Hint:** No. Needs requirement ID, scope, risk review, authorized approval, controls, expiry, exit plan, and audit.

**Q2.** A ticket permits `Decrypt` on key v1, yet the workload calls `Encrypt` on v1. Is that permitted?

**Hint:** No. Operation scope differs; exceptions must not let old keys create new ciphertexts.

**Q3.** A key alias moved from v1 to v2 while the exception listed only the alias. What goes wrong?

**Hint:** Scope misapplication. Use canonical resource ID/material version matching provider semantics.

**Q4.** A security analyst sees Decrypt API calls succeeding and assumes the exception was approved. Correct?

**Hint:** No. Technical ability is enforcement; approval is a separate governance decision.

**Q5.** An exception expired yesterday, yet the KMS grant remains. What should happen?

**Hint:** Treat the exception as invalid; contain/revoke permissions per runbook, log/escalate—never auto-renew.

**Q6.** Can monitoring serve as a compensating control if a signing private key was copied by an attacker?

**Hint:** Insufficient. The key holder can sign outside monitoring; revoke/rotate, audit signatures, and scope the incident.

**Q7.** A team requests an exception to export a KEK to debug unwrap errors. What is the first security question?

**Hint:** Can we diagnose without exporting? Export enlarges blast radius; check hard gates, authority, environment, and risk.

**Q8.** A BYOK customer revoked their key, yet the provider holds an internal exception ticket allowing decryption. Does the ticket make KMS restore access?

**Hint:** No. Customer authority, contracts, and key availability are distinct boundaries; operate within shared responsibility.

**Q9.** An exception was approved for staging. Can it apply to production since it's the same app?

**Hint:** No. Environment bounds scope; production carries different risk.

**Q10.** Why shouldn't cronjobs automatically renew exceptions?

**Hint:** Risks, threats, data scopes, controls, and progress change. Renewal is a fresh decision requiring authority.

**Q11.** A service uses mTLS yet can call KMS Decrypt for every tenant. Does a network exception protect data adequately?

**Hint:** No. mTLS authenticates transport peers without replacing object/tenant authorization and IAM scoping.

**Q12.** Why doesn't rewrapping a DEK fix an exposed plaintext DEK?

**Hint:** Rewrapping only changes the wrapping key. Attackers holding the old DEK can still decrypt data encrypted under it.

**Q13.** A backup holds DEKs wrapped by an old KEK. Should the KEK be destroyed immediately when the exception expires?

**Hint:** Not if doing so breaks restores. Contain access and execute migration/retention per authority instead of blind destruction.

**Q14.** A policy exception YAML shows `ACTIVE`, yet control checks failed. Can the status be trusted?

**Hint:** No. Status does not prove compensating controls work; verify via tests and evidence.

**Q15.** When should baseline policy change instead of issuing repeated exceptions?

**Hint:** When an issue is systemic, the standard no longer fits threat models/technology, and full governance review approves—never merely to mask technical debt.

**Q16.** A Root CA signing key lacks an HSM, and its owner approves an exception using project-manager authority. Acceptable?

**Hint:** No. Check non-waivable mandates, enterprise trust impact, higher approval tiers, and proper safeguards.

**Q17.** An exception permits decrypting legacy files under an old algorithm. Can the same scheme encrypt new files?

**Hint:** No if scoped decrypt-only; migration must shrink legacy dependencies and avoid minting more weak ciphertexts.

**Q18.** In the Java evaluator, why must `now == expiresAt` reject?

**Hint:** The validity interval `[effectiveFrom, expiresAt)` excludes the end timestamp; no implicit grace extension applies.

**Q19.** If a requester edits the tenant list after approval was granted, what is required?

**Hint:** Scope edits alter residual risk and blast radius; create a revision and re-approve rather than mutating quietly.

**Q20.** Once an emergency incident grant stabilizes an outage, what must happen next?

**Hint:** Revoke the grant, audit logs, review access, complete break-glass post-review, fix root cause, and confirm no temporary path lingers.

**Q21.** An exception closes after an alias switches to a new key. What else must be checked?

**Hint:** Old key resource/version, wrapped DEKs, backups, grants, and restores. Repointing an alias does not prove dependencies cleared.

**Q22.** Why can't `RSA-PSS` and `SHA256withRSA` be treated as interchangeable labels inside an exception?

**Hint:** RSA-PSS and RSASSA-PKCS1-v1_5 are distinct schemes; profiles must be recorded accurately and enforced per protocol.

## 28. Key takeaways

1. **A policy exception is a scoped, time-bound decision accepting deviation**, never a way to make risks disappear or override mandatory laws/standards.
2. **Exceptions must bind requirement ID, key resource/version, operation, workload, environment, tenant, and purpose** to prevent scope creep.
3. **Approval differs from enforcement.** Tickets do not grant KMS rights, and KMS grants do not prove governance approval.
4. **Compensating controls must be measurable and target real attack paths.** Logging does not cure leaked keys, weak algorithms, or nonce reuse.
5. **Risk authority and key owners hold distinct duties**, requiring RACI, separation of duties, and risk-tier-matched approvals.
6. **Temporary exceptions require expiry, reviews, and exit criteria.** Renewals demand fresh decisions; expiry triggers containment rather than blindly destroying backup-critical keys.
7. **Keep legacy usage minimal**, such as decrypt-only/verify-only where permitted, blocking new out-of-baseline data/signatures.
8. **KMS/HSM, IAM, and crypto inventories are where enforcement and observation live**; verify key versions, DEK/KEK dependencies, tenant scopes, backup/DR, and auditing before closure.
9. **Rotation, rewrap, re-encrypt, and revocation produce different effects.** Replacing a KEK does not eliminate risk from a leaked DEK; deleting keys does not guarantee safe data deletion.
10. **The ultimate goal of an exception is shrinking and ending non-compliance** with audit proof—never sustaining permanent workarounds.

### References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key classification, key usage, cryptoperiods, rotation, key lifecycles.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** responsibilities, policies, and operating key management systems.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** CKMS, policies, functions, and key governance.
- **NIST SP 800-53 — Security and Privacy Controls:** risk assessment, access control, auditing, configuration, incident response, and contingency control families.
- **NIST Risk Management Framework (SP 800-37):** managing and accepting risk across deployed systems.
- **ISO/IEC 27001 and ISO/IEC 27002:** risk management, policy governance, access rights, and operational controls at organizational scope.
- **OWASP Key Management Cheat Sheet:** key generation, distribution, storage, usage, rotation, revocation, backups, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEKs/KEKs, protecting ciphertexts, key separation, and suitable algorithms.
- **NIST SP 800-38D — GCM:** IV/nonce requirements and AES-GCM operational limits.
- **RFC 8017 — PKCS #1:** RSAES-OAEP, RSASSA-PSS, and differences across RSA schemes.
- **RFC 9180 — Hybrid Public Key Encryption:** HPKE modes and their security properties/limitations.
- **Official KMS/HSM/IAM documentation for your active provider:** key states, key material versions, grants, exportability, auditing, rotation, and real APIs.

**Note:** IDs, dates, risk tiers, and YAML/SQL/Java examples in this lesson are illustrative. Approving real exceptions must follow **your organization's policies, data classification, risk authority, laws/contracts, and live system capabilities**. This completes the foundational knowledge scope; domain QA and product-specific testing belong to the next phase.
