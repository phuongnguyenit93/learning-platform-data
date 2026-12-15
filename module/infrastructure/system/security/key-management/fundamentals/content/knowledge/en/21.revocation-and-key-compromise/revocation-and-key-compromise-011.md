# Key Incident Notification: Communicating the Right Risk, to the Right Audience, at the Right Time

> **Chapter:** Revocation and Compromise  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

A service detects that a service account called KMS `Decrypt` unusually overnight. At the outset, Security does not yet know whether it was a legitimate batch job, a compromised account, or stolen raw key material. Immediately emailing all customers that "all encryption keys were leaked" can spread unverified claims, cause panic, and disrupt the investigation. Yet merely rotating the key without notifying operations teams, signature-consuming partners, and parties required to act can leave systems trusting an unsafe key, violate notification obligations, or cause decryption errors for users without recovery guidance.

**Key incident notification** is a process within **incident response and key management** that translates findings about **suspected exposure, misuse, loss of control, improper usage, or loss of access to cryptographic keys** into responsible communications. The process must specify **certainty level, impact scope, containment actions, who must take action, deadlines under real obligations, and how updates are issued as new evidence emerges**. Notification is not a single email; it is a coordinated chain of decisions and evidence throughout the incident lifecycle.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson places notification inside the key lifecycle **generate → provision → store → use → rotate → revoke → destroy**. It connects **symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, auditing, and incident response** so organizations protect keys and communicate consequences accurately when controls fail.

After this lesson, you can:

- Distinguish **anomalous events**, **suspected compromise**, **confirmed compromise**, **key availability loss**, and **data incidents** without conflating them.
- Determine **blast radius** by key material/version, Encrypt/Decrypt/Wrap/Sign/MAC/Derive purpose, tenants, services, data, and dependent systems.
- Design a **notification matrix** for SOC, Incident Commander, key custodians, service owners, leadership, customers, partners, CA/PKI, providers, and authorities when actually required by law or contract.
- Separate **urgent internal notifications**, **operational notices**, **external notifications**, and **post-incident updates**, with appropriate approvals and secure channels.
- Draft messages stating **what is known, what is unknown, potential impact, actions taken, required recipient actions, and next update timing** without leaking raw keys/secrets.
- Distinguish **rotating/revoking/disabling/destroying a key** from revoking already-copied DEKs/plaintext or verifying previously issued signatures.
- Preserve **evidence, audit trails, timestamps, and decision history** during disclosure without letting publication undermine containment or chain of custody.
- Build runbooks, checklists, negative tests, real-world scenarios, and a Java 17 example producing **data-minimized notification summaries** demonstrating safe automation.

## 1. Key Incident Notification Is Part of Response, Not an Afterthought

A key-related incident can affect **confidentiality, integrity, authenticity, and availability**. A good notice therefore does not merely say "there is a key issue"; it must tell recipients whether they must **block access, update trust, rotate credentials, inspect data, restore service, or follow a coordination point**.

Examples:

| Event | Potential Impact | Parties Needing Coordination |
|---|---|---|
| Raw AES DEK suspected leaked | Ciphertexts under that DEK may be decrypted | Data owner, crypto/key owner, service owner, Security, affected parties once identified |
| KMS KEK abused via `Decrypt` API | Unwrapped DEKs may leak even if KEK is non-exportable | SOC, IAM/KMS custodian, app teams, data owners |
| Private signing key usage compromised | Forged signatures possible; trust must be reviewed | PKI/CA, verifier teams, partners, affected customers where applicable |
| HMAC webhook secret leaked | Valid messages can be forged | Producer, consumer, partner integration teams |
| KMS key mistakenly disabled/deleted | Data cannot be decrypted, causing outage | SRE, DR, key owner, affected services/customers |
| Key alias switched without authorization | Decrypt/sign failures or wrong trust domain | KMS operator, config owner, affected workloads |
| Private key appears in logs/CI artifact | Key material may have been copied | SOC, repo/CI owners, key custodian, audit/incident team |

**A key event does not automatically equal a confirmed data breach.** However, data risk must not be denied merely because plaintext was not seen in logs.

### 1.1. Notification Serves Two Purposes

1. **Technical coordination:** mobilize the right people and actions such as containment, grant revocation, KMS log inspection, rotation, rewrap, re-encryption, verifier key updates, and restoration.
2. **Accountability and trust:** provide evidence-backed information to those who need to know, fulfill applicable notification duties, and avoid certainty claims beyond evidence.

A technical war-room sync may require key IDs and internal hostnames; customer notices should usually convey practical impact, actions required of them, and support channels, **without disclosing details that heighten attack risk**.

### 1.2. Incident Timeline and Notification Timeline Run in Sync

```mermaid
flowchart TD
    SIGNAL["Detect key signal / abnormal use"] --> TRIAGE["Triage and establish confidence"]
    TRIAGE --> CONTAIN["Containment + preserve evidence"]
    TRIAGE --> INTERNAL["Notify SOC / Incident Commander / key owner"]
    CONTAIN --> IMPACT["Key scope, data impact, and affected parties"]
    INTERNAL --> IMPACT
    IMPACT --> DECISION{"External notice obligation or reason?"}
    DECISION -->|"Yes"| APPROVE["Legal/privacy/security/comms approval"]
    DECISION -->|"Unclear"| MONITOR["Record uncertainty, continue assessment & review cadence"]
    APPROVE --> EXTERNAL["Notify affected stakeholders via secure channel"]
    MONITOR --> DECISION
    EXTERNAL --> UPDATES["Update as new evidence / actions emerge"]
    UPDATES --> CLOSE["Closure, corrective actions, postmortem"]
```

**Do not wait until investigation ends to notify teams needed for immediate containment**, yet do not speculate about compromise scope in external notices before proper basis and authorization exist.

## 2. Distinguishing Event, Suspected Compromise, Confirmed Compromise, and Data Incident

This is the foundation for avoiding miscalibrated notifications.

| Status | Working Definition | Example | Appropriate Phrasing |
|---|---|---|---|
| **Security signal** | Log/event needing check; insufficient to conclude | Decrypt volume spike at 02:00 | "Verifying anomalous activity" |
| **Suspected key misuse** | Indicators violate policy, unclear whether key/material compromised | KMS principal calling from unknown IP | "Suspected unauthorized access; permissions restricted for review" |
| **Confirmed unauthorized key use** | Evidence confirms an unauthorized operation | Audit shows compromised account called Unwrap | "Confirmed unauthorized key operations"; do not infer plaintext leaked |
| **Confirmed raw key exposure** | Evidence raw bytes/key material left authorized boundary | Private key exposed in public artifact | "Confirmed key material exposure"; data impact assessed separately |
| **Confirmed data exposure** | Evidence data/DEK/plaintext accessed/copied without authority | Logs/forensics confirm DEK and ciphertext export | "Confirmed data X accessed" per evidence |
| **Key availability incident** | Unable to use key or key recovery path | KEK deleted/disabled, decrypt failures | "Disruption to decryption capability"; do not automatically call it a leak |
| **Resolved/contained** | Exploitation path blocked within defined scope | Grants revoked, workloads isolated | "Blocked this access path"; do not claim data is absolutely safe |

### 2.1. Claims to Avoid

- **"No data was affected"** after inspecting only one KMS log stream.
- **"The key was stolen"** merely due to an `AccessDenied` or `InvalidTag` error.
- **"Rotation is done; old data is completely safe"** when the attacker may hold raw DEK/KEK/ciphertext.
- **"No data breach is possible because the key is non-exportable"** while an attacker held permission to call the Decrypt API.
- **"All data was recovered/recalled"** after revoking key access when plaintext was already downloaded.

### 2.2. Separate Conclusions Across Three Assets

When synthesizing evidence, always separate:

1. **Key material:** was raw DEK, KEK, HMAC secret, or private signing/decapsulation key leaked?
2. **Key usage capability:** was an IAM principal or KMS/HSM API used without authorization?
3. **Protected data/artifacts:** were ciphertexts, wrapped DEKs, plaintexts, signatures, or MACs impacted?

These three axes can differ. Unauthorized KMS Unwrap by a principal is **key usage compromise** even when the KEK is non-exportable; if the principal received DEKs, that may lead to **data key exposure**. Data exposure scope still depends on ciphertexts, purposes, and accessible copies.

### 2.3. "Confirmed" Requires an Evidence Source

A ticket severity label is not forensic evidence on its own. Record **log source, UTC timestamp, request ID, principal, key ID, operations, trust region, and verification method**. Where evidence is missing, the notice must explicitly state **undetermined/unknown** instead of converting it to "unaffected."

## 3. Threat Model of Notification Itself

Notification can **reduce risk**, or **create new risk** if content or channels go wrong.

| Threat | Example | Risk Mitigation |
|---|---|---|
| **Disclosing secrets in notice** | Sending raw KEK/DEK for partner to "check" | Send only key IDs/versions, never raw material or sensitive ciphertext |
| **Social engineering spoofing notices** | Attacker emails telling customers to input secrets to "rotate" | Authenticated channels, official domain/portal, never ask for keys/passwords |
| **Wrong recipient** | Tenant A email sent to tenant B | Trusted recipient mapping, verify tenant & distribution list |
| **Exposing system internals** | Publishing IPs, HSM partitions, IAM principals, exploit paths | External content redacted to action needs |
| **Misstating certainty** | Claiming "completely safe" while still investigating | Separate knowns, unknowns, hypotheses, and confidence |
| **Notifying too late** | Verifier keeps accepting suspected signing key | Triggers aligned to required actions and obligations |
| **Broadcasting too broadly** | Sending internal incident details to all customers | Affected-party analysis and minimum necessary info |
| **Stale notices** | Customers act on outdated key IDs | Versioned notices, supersession, update schedule |
| **Loss of notice integrity** | Content altered in transit | Secure portal, authenticated sender, signed artifacts where appropriate |
| **Leaking investigation evidence** | Attaching raw audit logs holding PII/tokens | Sanitized summaries, restricted evidence store |

### 3.1. What Do Recipients Need to Know to Act?

Focus on **impact and next actions** rather than full internal architecture:

- Which services/features may be affected?
- Which data categories, tenants, or key purposes fall within known scope?
- From when might the issue have occurred, with what certainty and analytical limits?
- Must they rotate tokens, rotate integration credentials, update JWKS/trust, verify transactions, or restart workloads?
- To what extent has containment taken effect?
- What is the contact point and next update time?

### 3.2. Recipients Never Need Raw Keys to Verify a Notice

For reconciliation, use **key identifiers, public key fingerprints, certificate serials, KMS key resource references**, timestamps, and ticket IDs. Never include **private keys, HMAC secrets, raw DEKs/KEKs, access tokens, seeds**, or plaintext in email, chat, tickets, or status pages.

## 4. Classifying Notification Priority by Impact, Not Key Type Alone

A coordination pattern can use **Critical / High / Medium / Low**, yet **never hard-bind a single severity to each algorithm**. The same KEK event is far more severe if it wraps DEKs for millions of customers, or lower impact if isolated to a test environment.

| Input | Question to Answer |
|---|---|
| **Material/control** | Was raw key material leaked, or only an IAM principal abused? |
| **Key purpose** | Encrypt/Decrypt/Wrap/Unwrap/Sign/MAC/KEM/Derive? |
| **Blast radius** | How many DEKs, ciphertexts, tenants, signatures, or messages? |
| **Exploitability** | Does the attacker hold ciphertexts/wrapped DEKs, KMS access, or only public metadata? |
| **Duration** | Over what window did anomalous activity occur? |
| **Detectability** | Is audit coverage complete or are there blind spots? |
| **Business impact** | Data exposure, transaction forgery, outage, or loss of restore capability? |
| **Dependencies** | Do partners/offline verifiers/third-party consumers need to replace keys/trust? |
| **Legal/contractual** | Are there industry, jurisdiction, or contractual assessment/notification duties? |
| **Current containment** | Have permissions been revoked or traffic blocked? Any residual risk? |

### 4.1. Illustrative Priority Matrix

| Scenario | Illustrative Coordination Priority | Rationale |
|---|---|---|
| Production private signing key public on Internet | **Critical** | Enables signature forgery; rapid trust/revocation coordination needed |
| Production KMS Decrypt used by compromised principal | **Critical/High** | May expose many DEKs/data; scoping and containment required |
| Key deletion breaks decryption system-wide | **Critical** | Widespread availability/DR impact |
| False KEK rotation alert from approved job | **Low/False positive post-check** | No external notice needed if no impact/obligation |
| Non-production test key accidentally logged internally with restricted access | **Per risk assessment** | Must evaluate actual assets, permissions, and environment |

These labels are **examples** and do not replace organizational incident classification policy. Severity serves technical coordination; **external notification duties must not be inferred solely from a severity label**.

### 4.2. Certainty Level Is Independent of Severity

An incident can be simultaneously **Critical** and **exact affected record count unknown**. Insufficient data is not a reason to downgrade severity by default, nor does it permit publishing unsubstantiated counts.

## 5. Stakeholder Map: Whom to Notify?

**There is no universal email list for every key incident.** Determine recipients by **authority to act, data/key ownership responsibility, and impact scope**.

| Group | Purpose of Receiving | Required Content/Function |
|---|---|---|
| **SOC/CSIRT** | Triage, investigation, timeline, containment | Raw event references in protected evidence system |
| **Incident Commander (IC)** | Coordinate decisions and update cadence | Severity, owners, blockers, next decision gates |
| **KMS/HSM key custodian** | Check material/state/grants/rotation | Exact keyRef, provider request IDs, key purpose |
| **IAM/SRE/platform** | Cut permissions, protect availability, execute key cutover | Principals, operations, rollout/rollback boundaries |
| **Service/data owner** | Scope objects, decrypt/restore, business handling | Affected services/data scope and actions |
| **PKI/CA/trust admin** | Revocation/certificate/key distribution | Serials, chains, key IDs, trust update requirements |
| **Legal/privacy/compliance** | Assess obligations, retention/legal hold, approved language | Fact chronology, jurisdictions, data categories, impact |
| **Security leadership/management** | Allocate resources/risk acceptance | Business impact, residual risk, containment status |
| **Customer support/communications** | Consistent answers, support channels | Approved external summary, FAQ, escalation rules |
| **Affected customers/tenants** | Learn impact and required actions | Affected features/data types, steps, and contact |
| **Partners/integration consumers** | Rotate secrets, update trust/public keys, replay handling | Exact integration/version/protocol action |
| **Cloud KMS/PKI providers** | Investigate service logs, revoke/rotate per shared responsibility | Provider case ID, request IDs, safe timeline |
| **Authorities/regulators** | Fulfill specific legal duties when applicable | Content/process determined by legal/compliance |

### 5.1. Internal First Does Not Mean External Always Waits Until Closure

SOC, IC, and key owners usually must be alerted **as soon as signals cross internal escalation thresholds** to enable containment. Notifying customers/partners/regulators requires considering **evidence, obligations, and approvals**, yet should not wait for full postmortem if contracts or law require early preliminary notice.

### 5.2. Recipients Are Verified Identities, Not Self-Declared Strings

Obtain **tenant contacts, designated security contacts, contractual notice addresses, and escalation paths** from a trusted registry. Never send incident details to caller-supplied addresses in a request, especially when credentials/tenant identities are suspected compromised.

### 5.3. One Principal May Hold Two Distinct Responsibilities

A vendor may act both as **KMS provider** and as contractual data processor. A notice asking the provider to inspect API logs **differs** from a legal data-incident notice. Clearly state **role, information scope, and channel** for each notice.

## 6. When to Notify: Triggers, Decision Gates, and Real-World Obligations

**Notification triggers** must fire early enough to drive necessary action without turning every alert into a public announcement.

### 6.1. Immediate Internal Detection Triggers

Examples of signals needing internal escalation per severity:

- Key material suspected in **public repository, build artifact, email, or support ticket**.
- KMS/HSM logs show **Decrypt/Unwrap/Sign/GenerateMac** outside expected hours, principals/regions, or quotas.
- Key state changes to **Disabled, PendingDeletion, Deleted** without an approved change.
- Key registry/public signing key replaced, or trust anchors/JWKS modified abnormally.
- Spikes in Decrypt failures, systematic AEAD tag mismatches, or ransomware/compromised host accessing encrypted records.
- Partner system reports receiving invalid signatures/MACs or packages encrypted for the wrong recipient key.

Internal notification does not inherently mean **concluding the key was leaked**. It can state **suspected**, triage owner, and permission-restriction actions.

### 6.2. Partner or Customer Notification Triggers

Situations commonly requiring external evaluation:

- Partners must **stop trusting a key/certificate**, update public keys, JWKS, HMAC secrets, or key identifiers to prevent accepting untrusted data.
- Customers face risk of **unauthorized data access, loss, or inability to recover**, and that information is actionable for them.
- A KMS/crypto incident causes **service disruption** where customers need recovery plans or workarounds.
- **Legal, contractual, industry, or policy** obligations mandate notification even while investigation continues.

**There is no single notification deadline valid across all countries, incident types, and organizations.** Legal/privacy/compliance must verify exact requirements by **jurisdiction, controller/processor role, contract, data category, and trigger clock start**. Never announce "every key compromise must be reported within 72 hours" as a universal rule.

### 6.3. Record Distinct Timestamps

| Timestamp | Meaning |
|---|---|
| `eventOccurredAt` | When the event may have started; may be an estimated range |
| `detectedAt` | When a system or person first noticed the signal |
| `triagedAt` | When the specialist team confirmed investigation was needed |
| `incidentDeclaredAt` | When the organization formally opened an incident |
| `keyMisuseConfirmedAt` | Evidence confirming an unauthorized operation |
| `containmentEffectiveAt` | Exploitation path blocked within the defined scope |
| `impactAssessedAt` | When impact assessment completed for known scope |
| `noticeDecisionAt` | When authorized decision-makers decided audience/content |
| `noticeSentAt` | When the notice was actually transmitted on the chosen channel |
| `nextUpdateDueAt` | Next update checkpoint per commitment/operational need |

Timestamps should include **explicit UTC/offset**, source, and confidence. Do not collapse all milestones into one `incidentDate` field or backdate timestamps to meet SLAs.

### 6.4. Preliminary Notice Before Full Impact Is Known

An early-stage message might read:

> We are investigating anomalous cryptographic key usage associated with a component of the service. We have restricted the access path under review. The full scope of potentially affected data has not yet been determined; we will provide updates via official channels once verified findings are available.

This example **makes no unsubstantiated claims** that data is safe or was exposed. Before real transmission, tailor it to verified facts and approvals while avoiding technical details that harm containment.

## 7. Notification Channels: Security, Authentication, and Resilience When Systems Are Compromised

A key-compromise attack can simultaneously affect **email accounts, chat bots, CI runners, or dashboards** used to send notices. Therefore prepare **out-of-band channels** and verify coordinator identities.

| Channel | Suitable For | Notes |
|---|---|---|
| **Pager/on-call system** | Urgent SOC/SRE/IC | Avoid raw keys; keep fallback if SSO is impacted |
| **Restricted incident room** | Technical coordination and decision log | Minimal membership, retention, and read controls |
| **Secure evidence repository** | Audit logs, forensic artifacts, KMS request IDs | Do not share raw evidence over open email |
| **Authenticated customer portal** | Official notices to relevant tenants | Tenant-scoped access, version history, anti-mix-up |
| **Verified security contact email** | Partner/customer contractual notices | Use contact registry; authentication/phishing safeguards |
| **Status page** | General availability updates | Do not post secret/key architecture details or unverified conclusions |
| **Provider support case** | KMS/HSM/PKI triage | Control evidence, case ID, and provider boundaries |
| **Official regulator submission** | Specific legal obligations | Legal/compliance confirms content, channel, deadline |
| **Phone/out-of-band escalation** | When identity infrastructure is suspected compromised | Verify numbers/contacts via trusted directory; log decisions afterward |

### 7.1. Never Use the Suspected Compromised Secret to Authenticate Notices

If an HMAC webhook key is suspected leaked, a notice "authenticated" solely with **that same HMAC key** is not trustworthy proof for the recipient. Use an **independent channel or trust anchor**, such as an authenticated portal, verified security contact, or another uncompromised signing key.

### 7.2. Preventing Phishing and Notice Spoofing

External notices should:

- State a **case/notice reference** verifiable on the official portal.
- Never ask recipients to **send passwords, private keys, secrets, or raw DEKs/KEKs** via email/chat.
- Instruct recipients to verify by **navigating to the portal via its known address**, rather than trusting unfamiliar links blindly.
- Describe how to verify **public key/certificate fingerprints** when recipients must update trust.
- Provide an authenticated support contact; avoid phone numbers/addresses dynamically altered from caller inputs.

### 7.3. Tier Channels and Content

**Internal restricted notices** may contain exact KMS keyRefs, principal IDs, pod IDs, forensic artifact hashes, and mitigation commands for operators. **Customer notices** should convey impact scope, recipient actions, and support contact; omit internal IAM policies, exploit paths, or sensitive raw logs.

### 7.4. Never Send One Cross-Tenant Notice Listing Other Tenants

In multi-tenant SaaS, a notice for tenant A must never accidentally list tenant B, B's object IDs, or other customers' contacts. Partition notices by recipient scope and test **tenant isolation in the publication pipeline**.

## 8. Notification Content Model: Minimum Elements of a Notice

For each notice version, consider the structure:

| Field | Content | Notes |
|---|---|---|
| **Notice ID/version** | Immutable identifier and notice version | Supports supersession/correction |
| **Issued at** | Publication timestamp with timezone | Do not present as event time |
| **Incident reference** | Case ID or publishable reference | Do not expose internal ticket URLs externally |
| **Audience** | Identified recipient group, tenant/partner | Do not trust self-asserted audience |
| **Status/confidence** | Investigating, Confirmed, Contained, Monitoring | Separate confirmed events from hypotheses |
| **Affected scope** | Services, features, data categories, or protocols | State only verified scope |
| **Impact** | What happened or may occur | Clear confidentiality/integrity/availability |
| **Actions taken** | Revoked grants, rotated keys, blocked service, restored | Record only verified completions |
| **Recipient actions** | Rotate secret, update trust, monitor activity, no action | Include steps, key versions, and deadlines where appropriate |
| **Unknowns** | Record count, timeframe, possible DEK/plaintext copy still under review | Do not replace with "none" |
| **Next update** | Approved update window/contact | Honor commitments or update if changed |
| **Approval/provenance** | Internal approver/approved content record | Internal identities need not be exposed externally |

### 8.1. Use Probabilistic Evidence Language; Do Not Equate Conclusions

| Available Evidence | Appropriate Phrasing | Avoid |
|---|---|---|
| KMS logs show unauthorized `Decrypt` | "Confirmed unauthorized key usage via KMS" | "Raw KEK was stolen" without evidence |
| Raw private key appears in public artifact | "Private key material was exposed outside controlled boundary" | "Attacker definitely read all data" |
| IAM grant revoked | "Blocked this access path to KMS" | "All DEK/plaintext copies were recalled" |
| DEK leaked with related ciphertexts | "Associated encrypted data is at risk of decryption" | "Rotating the KEK completely remediates it" |
| Backups not yet scanned | "Identifying historical copies potentially affected" | "No copies remain" |

### 8.2. Never Reassure Using Unverified Metrics

A claim such as "only 0.01% of users were affected" requires verified data sources, denominators, timeframes, and cross-tenant checks. When scope remains unclear, describe **verified scope and ongoing investigation areas** instead of inventing precise-sounding numbers.

### 8.3. Disclosure Does Not Mean Publishing All Evidence

Some evidence contains PII, audit identities, secret remnants, or exploitation details. Customers and regulators may require different information per law/contract; sharing raw forensic evidence must follow a **secure disclosure process**, never attaching raw log dumps to general notices.

## 9. Notice Versioning Policy: Preliminary → Confirmed → Follow-Up → Closure

Notices should transition states alongside evidence rather than quietly editing a post without record.

```mermaid
stateDiagram-v2
    [*] --> Draft: Security incident opened
    Draft --> Reviewed: Scope and legal/comms review
    Reviewed --> Preliminary: Notice 1 sent if required
    Preliminary --> Updated: New evidence or action changes
    Updated --> Updated: Further review and new version issued
    Preliminary --> Corrected: Prior information found inaccurate
    Updated --> Corrected: Correction/supersede
    Corrected --> Updated: Corrected notice issued
    Updated --> Closed: Containment, obligations, and follow-up met
    Closed --> Reopened: New evidence emerges
    Reopened --> Reviewed: Reassess scope/notification
```

### 9.1. Do Not Overwrite History

Every notice should retain:

- Stable `noticeId`, incrementing `noticeVersion`, `supersedesVersion` if needed.
- **Exact transmitted content, audience, channel, issuedAt, and delivery result**.
- Approval reference and **diff from prior version**.
- Incident status at time of transmission, without silent retrospective edits.

For integrity, store a **hash/signed digest of the notice body** in an appropriate audit system. Never publish hashes of raw low-entropy secrets as public evidence.

### 9.2. Correction Notices

If an earlier notice stated "only service A" and investigation uncovers service B, **do not simply edit a webpage without retaining the prior version**. Issue a new notice:

> This update expands the incident scope compared with our prior notice: we confirmed service B is also involved. Measures already taken for service A remain in effect; verification steps for B are underway. Specific data scope continues to be verified.

State clearly **what changed**, the evidentiary basis, and any changes to recipient actions.

### 9.3. Closure Does Not Mean "Zero Residual Risk"

An incident can be operationally closed once containment, mitigation, notification obligations, and handoffs are complete, yet **residual risk** may remain: the attacker may have copied plaintext/DEKs, some records may be unrecoverable, or legacy trust artifacts may need review. Closure notices must reflect proven reality.

## 10. Who Decides to Send and Who Has Publishing Authority?

A reliable workflow separates roles:

1. **Incident Commander** decides escalation and drives emergency operations.
2. **Security/key subject-matter experts** validate facts and assess cryptographic impact scope.
3. **Data/service owners** confirm objects, tenants, business impact, and remediation.
4. **Legal/privacy/compliance** determine duties/timing/content by jurisdiction, contract, and regulatory role.
5. **Communications/customer support** standardize messaging, channels, and FAQs.
6. **Authorized publisher** transmits to the verified audience; no individual engineer blasts emails from a personal account.

### 10.1. Illustrative Responsibility Matrix

| Activity | SOC/IC | Key Owner | Data Owner | Legal/Privacy | Comms |
|---|---|---|---|---|---|
| Triage and containment | **R/A** | R | C | I | I |
| Verify key material/usage status | R | **R/A** | C | I | I |
| Determine tenants/data scope | C | C | **R/A** | C | I |
| Determine notification obligations | C | I | C | **R/A** | C |
| Draft external notice | C | C | C | A on legal compliance | **R** |
| Publish via right channel/audience | A for incident | I | C | Approve per policy | **R** |
| Correct/update notice | R | R | R | Review | **R** |
| Postmortem closure and evidence | **R/A** | R | R | C | C |

This RACI is **for reference** and does not replace company policy or law. Severe incidents may need pre-approved emergency notice paths to avoid missing legal deadlines.

### 10.2. Approval Must Not Paralyze Containment

Rotating keys, blocking egress, revoking KMS principals, or isolating hosts may need execution **before an external public notice is approved**. Conversely, unsubstantiated external notices must not auto-send simply because a system disabled a key.

### 10.3. SoD and Sender Integrity

A person suspected of compromise or an operator holding leaked KMS credentials **should not solely approve and publish** notices about their own incident. Enforce auditing, Separation of Duties (SoD), and **independent identities/channels** whenever communications infrastructure might be compromised.

## 11. Notifying When DEK, KEK, and Envelope Encryption Are Affected

In **envelope encryption**, data is typically encrypted with a **DEK**, while the DEK is protected by a **KEK** in KMS/HSM. Recipients must be selected based on **who could lose confidentiality or availability**.

```mermaid
flowchart TD
    K["KMS/HSM KEK-v1"] --> W1["Wrapped DEK-A"]
    K --> W2["Wrapped DEK-B"]
    W1 --> C1["Ciphertext tenant A"]
    W2 --> C2["Ciphertext tenant B"]
    MISUSE["Unauthorized KMS Unwrap/Decrypt"] --> K
    MISUSE --> AUDIT["KMS event IDs + principal + context"]
    C1 --> OWNER1["Assess data-owner A"]
    C2 --> OWNER2["Assess data-owner B"]
    AUDIT --> OWNER1
    AUDIT --> OWNER2
    OWNER1 --> NOTICE["Notices only to affected parties"]
    OWNER2 --> NOTICE
```

### 11.1. KEK Material Leak Does Not Mean Every Ciphertext Was Read

If raw KEK-v1 is copied, the attacker may unwrap DEKs **provided they obtain the wrapped DEK blobs and required scheme/context**. A notice can say "records depending on KEK-v1 are at risk," while saying "all plaintexts were accessed" requires separate evidence.

### 11.2. KMS Decrypt Abuse When KEK Is Non-Exportable

A compromised service account can call `Decrypt/Unwrap` on wrapped DEKs and receive raw DEKs in memory. Internal notices to KMS custodians need:

- **Immutable keyRef/logical key ID**, provider, region.
- Affected principal/grant/session and exact observed operations.
- KMS request IDs, timestamps, encryption context, and log sources.
- Potentially affected wrapped DEKs, data owners, and tenants.
- Containment: revoke principal, disable API path, rate-limit, or isolate workload.

External notices need not expose internal principals/roles, but should reflect **verified data impact or substantiated risk**.

### 11.3. DEK Leaked: Rewrap Is Not Enough

If a raw DEK is leaked, **rewrapping that same DEK under a new KEK does not make the old DEK secret again**. Communications to data owners and customers must clarify:

- Ciphertexts under that DEK are **at risk of decryption** if the attacker holds the ciphertext.
- Rotating the KEK reduces reliance on the old wrapping key, **without fixing historical data exposure**.
- **Generating a new DEK and re-encrypting** data, plus handling existing copies, may be required.

### 11.4. One KMS Key Can Serve Multiple Tenants

If a KEK is shared across tenants, blast radius may span more than one tenant. Yet never assume every tenant was impacted without auditing **wrapped DEKs, key usage, ACLs, tenant mappings, and ciphertext access**. Notification pipelines must split **recipient lists strictly by verified scope**, never disclosing one tenant's secrets to another.

### 11.5. Key Loss Causes Outage, Not Necessarily Data Disclosure

If KEK-v1 is prematurely destroyed and older data can no longer unwrap, the incident is an **availability/data-loss risk**. Notices should explain accessibility, recovery options, backups, evidence-backed scope estimates, and support; do not call it "key leakage" without evidence.

## 12. Notifying About Private Signing Keys, Certificates, and Trust

A **private signing key** incident differs from a DEK incident: the attacker can **sign on behalf of the owner** or undermine trust in messages, software, contracts, or tokens.

### 12.1. Parties Needing Information

- Operators of the **private signing key/KMS Sign service**: stop Sign, isolate principal.
- **PKI/CA/trust managers**: evaluate certificate revocation and chain/trust updates.
- **Verifiers/partners/clients**: may need to fetch a new public key, update trust store/JWKS, and reject new signatures under v1.
- **Artifact/data owners**: assess which signatures were generated during the suspect window and which records need re-verification.
- **Legal/compliance**: evaluate obligations regarding contracts, transactions, electronic signatures, and legal records.

### 12.2. Notices Must Distinguish Key Signing and Key Verification

After rotation, **private key v1 can stop Sign**, yet historical signatures often still verify with **public key v1**, certificates, and trust evidence per scheme/policy. Do not tell all verifiers to "delete all copies of public key v1" if that breaks verification of valid historical records without a migration plan.

### 12.3. Certificate Revocation Differs from Raw Key Destruction

A CA can update certificate status via CRL/OCSP or equivalent trust mechanisms. Destroying a private key in KMS does not automatically purge all verifier caches or revoke certificates. Notices must detail the **specific trust mechanism**, effective time, versions, and recipient actions.

### 12.4. When to Report "Signature Forgery"?

Seeing a principal call the Sign API without authorization can **confirm unauthorized signing** if logs are reliable, but does not automatically mean every signed artifact is forged. Inventory using **request IDs, signed artifact identifiers, signer identity, time window, and trusted timestamps**. Distinguish valid pre-incident signatures, suspected signatures, and confirmed unauthorized signatures.

### 12.5. Never Use the Suspected Key to Sign Key-Replacement Notices

If private signing key v1 is suspected compromised, signing a "please switch to v2" notice with **v1 itself** provides weak authentication: the attacker can sign an identical notice. Use an **independent trust channel, signature by a separate trusted key, or authenticated portal**.

## 13. Notifying About HMAC, API Secrets, JWTs, and Webhooks

Unlike digital signatures, **HMAC is shared-secret**: anyone holding the secret can both compute MACs and typically verify them. Partner integrations sharing an HMAC key require coordinating **both producer and consumer**.

### 13.1. Webhook Secret Compromised

Internal/partner notices should specify:

1. Affected **integration ID and secret version** (never send raw secret).
2. Which party issues the new secret and which updates the verifier.
3. Planned cutoff time for the old key, and grace period if policy allows.
4. Handling for **message replay**, duplicate events, and signature validation.
5. Secure channel for provisioning the new secret — **never send HMAC secrets in ordinary email**.
6. Action when integrations see invalid messages during the suspect window.

### 13.2. JWT Signing Keys and Verifier JWKS

If JWTs use asymmetric signing, the producer must stop signing with the old private key; verifiers may need updated **JWKS/trust policies**, cache TTLs, and `kid` mappings. If JWTs use HMAC, the shared secret must rotate across **every token-verifying endpoint** and forged-token scope may differ.

Never treat `kid` itself as proof of trust: verifiers must fetch keys from the **configured issuer/trust source** and enforce `iss/aud/exp/nbf` plus algorithm allowlists.

### 13.3. Clock Skew, Token Lifetime, and Revocation

Token notices should distinguish:

- **Last issuance** under key v1.
- **Last valid token expiry** under actual max lifetime plus clock skew.
- Whether **verifier cache refresh** has completed.
- **Emergency revocation** that can block tokens immediately despite disruption.
- **Offline verifiers** that may miss timely updates and require direct outreach.

Never promise "all old tokens expire at 12:00" while offline verifiers still trust v1; only commit when enforcement/verification controls confirm it.

### 13.4. Secret Version Differs from Key Material Acceptance

A notice stating "secret version v3 was created" does not prove v2 was revoked across both producer and verifier. Observe **effective acceptance**, not only configuration changes.

## 14. KMS/HSM Incidents and Provider Responsibilities

A KMS/HSM provider can assist with logs, key states, rotation, revocation/deletion, HSM audits, or attestation. However, **provider case opened** does not mean the provider confirmed a compromise.

### 14.1. Information to Send Provider Support

| Field | Why Needed |
|---|---|
| Account/project, region, and provider case ID | Route investigation |
| Immutable key resource ID/material version if available | Identify exact target |
| UTC window, operations, error codes, KMS request IDs | Trace logs |
| Principal/role/session identifiers | Inspect permissions and events |
| Expected policy/state vs observed behavior | Identify drift or misuse |
| Containment already executed | Avoid duplicate actions or destroying evidence |
| Business impact and urgency | Prioritize investigation/availability |
| Channel for logs if needed | Avoid leaking secrets in tickets |

Never send raw KEK/DEK/private keys to support just to prove exposure. For sensitive forensic artifacts, follow approved channels and procedures.

### 14.2. Provider-Managed Rotation May Not Allow Deleting Individual Material Versions

One logical key accumulates multiple material generations via auto-rotation. Internal notices to key owners must state **the exact operations the provider actually supports**. Do not announce "destroyed version v1" if the API only disabled **the entire logical key** or merely flipped an alias.

### 14.3. KMS API Outages Can Break Decryption Without Compromise

Notices to SREs/customers should distinguish **service outage, IAM AccessDenied, disabled key, quota/rate limiting, and AEAD tag failure**. Never lump all Decrypt failures together as "key under attack."

### 14.4. Non-Exportable HSM Keys Still Carry Usage Risk

If an attacker compromises a principal allowed to call `Sign` or `Unwrap`, material may never leave the HSM, yet **operation outputs** were abused. Notices must address **authorized/unauthorized operations and affected artifacts/data**, not exportability alone.

## 15. Coordinating Containment and Notification to Avoid Creating New Risk

Incident notification cannot operate independently from technical response.

### 15.1. Containment Plan by Key Type

| Key/Purpose | Initial Actions Typically Evaluated | Notification Tied to Action |
|---|---|---|
| **AES DEK leaked** | Block new-use, identify ciphertexts, rotate DEK/re-encrypt | Data owners/affected parties learn scope/risk and next steps |
| **KEK leaked** | Restrict KMS/Key usage, rotate KEK, audit wrapped DEKs | Service/KMS/tenants per dependency graph |
| **KMS access compromised** | Revoke principal/session, review IAM, KMS op logs | IAM/SRE and data owners; do not claim raw key leak unverified |
| **Private signing key** | Stop Sign, replace key, trust revocation/update | PKI/verifiers/partners and signed artifact owners |
| **HMAC webhook key** | Rotate shared secret, bounded acceptance, replay defenses | Producers and consumers via authenticated channel |
| **RSA/KEM recipient private key** | Stop new envelopes to v1, pick trusted v2, inventory old packages | Senders, recipient owners, partners holding historical ciphertexts |
| **KEK deleted by mistake** | Check provider key recovery/backup, DR restore | Operations and affected data owners; availability notice |

### 15.2. Never Say "Key Revoked, All Risk Eliminated"

Revoking grants or sessions usually **blocks new API calls along that path**, yet does not recall **already-copied DEKs/plaintext**. Rewrapping the same DEK under a new KEK does not undo prior data disclosure. Physical HSM destruction also does not erase copies outside custody.

### 15.3. Notification Itself Can Be Containment

When partners verify signatures using key-v1, sending an authenticated notice to **stop trusting v1** can prevent further forged transactions. Sending it via untrusted channels or signing with v1 enables spoofing. Hence **notification security** is an active incident safeguard.

### 15.4. Avoid Exposing Investigation Plans While the Attacker May Be Present

A public technical notice revealing **full IAM policies, bypass conditions, key labels, or unapplied containment timelines** can help an attacker evade controls. External disclosures should undergo **threat-aware redaction**, while SOC and responders use separate secure evidence access.

## 16. Internal Notification Template: Accurate, Concise, and Actionable

Internal notices for Security/SRE/key owners can be more specific than external notices, yet **must still exclude raw keys**. The details below are entirely fictional:

```text
SECURITY INTERNAL — INCIDENT KEY-2026-041 — INVESTIGATING
Issued: 2026-11-28T09:00:00Z
Priority: HIGH (provisional)
Owner: Security Incident Commander

Signal:
  KMS Unwrap/Decrypt from workload identity orders-reconciler
  exceeded baseline and originated from an unexpected deployment region.

Known:
  Anomalous API calls were logged.
  Associated credential session disabled at 08:55Z.
  No evidence of raw KEK export.

Unknown:
  Full count of accessed wrapped DEKs/ciphertexts not yet established.
  Not yet confirmed whether plaintext customer data was copied.

Key scope (restricted):
  provider key reference: orders-prod-kek/resource-v4
  purpose: DATA_KEY_UNWRAP
  affected services under review: orders-reconciler

Actions:
  IAM team: audit direct/indirect grants and session tokens.
  Key custodian: preserve KMS request IDs; do not delete key.
  Data owner: build dependency inventory and impacted records.
  SRE: monitor decrypt health; avoid reboots that destroy evidence.

Next checkpoint:
  2026-11-28T10:00:00Z, verified incident room.
```

### 16.1. Why Doesn't the Template Say "DEK Was Leaked"?

At transmission time, logs only prove **anomalous operations**. A KMS Decrypt call can return a DEK to the caller, yet which DEKs were returned, whether outputs were exfiltrated/logged, and who controlled the principal still require investigation. The notice separates **known actions** from **consequences under evaluation**.

### 16.2. When to Use an Incident Room Instead of Email?

Responders may need principal IDs, exact KMS grants, and sensitive forensic references. Those belong in a **restricted incident room/evidence store** with access and retention controls; broadly distributed email should contain only **incident ID, severity, required action, and a link to the authenticated system**.

## 17. Customer Notification Template: Impact, Action, and Updates

External email/portal notices should avoid unnecessary internal detail. The following example is an **illustrative scenario**, not a notice for a real incident:

```text
Subject: Security Update Regarding the Report Export Feature

Notice ID: NOTICE-2026-114, version 1
Issued: 2026-11-28T11:30:00Z

We are investigating anomalous encryption key usage associated
with the report-processing system.

Verified so far:
- A service account performed decryption operations outside its
  approved operational schedule.
- We have revoked access for the account involved and added
  monitoring on this processing path.

Under investigation:
- The scope of reports that may have been accessed.
- Whether any data was copied outside the environment.

Current impact:
- We do not yet have a complete conclusion regarding data impact.
- The report export feature may experience disruption while we
  apply protective controls.

Customer actions:
- Monitor updates on the official support portal.
- Never send passwords, private keys, or access credentials via email.
- If you observe unusual access, contact our security channel
  through the authenticated portal path.

We will publish the next update per the schedule posted on the
official security portal.
```

### 17.1. Never Use This Template Verbatim Without Matching Facts

If data access is confirmed, notices must **clearly state known facts** and remediation steps. If the issue is purely a key availability outage, never say "anomalous encryption key usage" inaccurately. Every claim such as "revoked access" must have **evidence** that the block took effect.

### 17.2. Be Specific When Customers Must Act

If requesting customers rotate an integration credential, provide:

- Affected **integration/version identifier** without exposing secrets.
- How to reach the config portal via a known trusted path.
- Approved cutover deadline (with timezone).
- Expected behavior once the old credential is rejected.
- Support path if migration fails.

Never use vague pleas like "please secure your account" instead of concrete actionable steps.

## 18. Partner Notification Templates for Signing/HMAC Key Replacement

Partners need deeper technical guidance than consumer end users because they must **update verifiers or shared secrets**.

### 18.1. Public Signing Key Replacement

```text
PARTNER SECURITY NOTICE — TRUST KEY TRANSITION
Reference: PARTNER-NOTICE-2026-022
Issuer: verified security channel for Example Payments

Affected integration:
  transaction-receipt signatures

Confirmed status:
  Private signing-key version sign-v5 is under security review.
  New signatures are issued using sign-v6 from the announced cutover.

Required partner action:
  Retrieve sign-v6 public key/certificate from the established
  authenticated key directory.
  Validate trusted fingerprint/certificate chain out-of-band
  using the documented trust procedure.
  Stop accepting new messages signed with sign-v5 as specified
  in the separately confirmed enforcement notice.
  Preserve evidence for older signed artifacts under the
  historical verification policy; do not delete all archives.

Unknowns:
  Investigation into suspicious signatures in the affected
  time window is ongoing.

Validation contact:
  Existing verified partner security contact/channel.
```

Once **revocation/compromise** is confirmed, notices must specify clearer **trust policies** and handling of previously issued signatures. Avoid default "grace periods" for suspected compromised keys if they allow ongoing forgery.

### 18.2. HMAC Webhook Key Replacement

```text
PARTNER INTEGRATION NOTICE — HMAC SECRET ROTATION
Reference: PARTNER-NOTICE-2026-023
Integration: shipment-status-webhook
Affected secret version: webhook-hmac-v2

Required actions:
  1. Retrieve version v3 only through the authenticated
     partner configuration portal, never by replying with secrets.
  2. Validate HMAC using the documented algorithm/version
     and bounded replay window.
  3. Apply the approved cutover policy for accepting v2/v3;
     emergency revoke of v2 may supersede the grace period.
  4. Report unexpected signatures or duplicated message IDs
     through the verified incident support channel.

Important:
  Do not disclose the HMAC secret in support tickets or logs.
```

### 18.3. A Fingerprint Alone Does Not Replace Trust

A fingerprint sent alongside a public key over the **same unauthenticated channel** cannot stop an attacker swapping both key and fingerprint. An independent trust anchor/channel or pre-configured certificate chain is required.

### 18.4. Verifier Actions Must Be Confirmed

Sending "please rotate" does not finish containment. Track **partner acknowledgments, actual trust-store/JWKS updates, accepted key versions, callback tests, and cutover metrics**. Non-responsive partners require contractual escalation.

## 19. Evidence, Privacy, and Chain of Custody During Notification

Key incidents generate **raw audit logs, host traces, secret scanning outputs, and KMS/HSM events**. The goal is preserving investigative and postmortem evidence **without turning notices into another leak path**.

### 19.1. Evidence Catalog

| Evidence Type | Examples | Proper Sharing Pattern |
|---|---|---|
| **KMS API logs** | Key ID, principal, operation, request ID, UTC time | SOC/IC and key custodian via evidence store |
| **Key inventory** | Logical/material versions, key purpose, dependencies | Data/key owners, tenant-restricted |
| **Artifact references** | Hashes/IDs of encrypted objects, signing requests | Forensic/data owners; never broadcast raw plaintext |
| **IAM change logs** | Session revocation, grant modification | SOC/IAM, signed change records |
| **Storage access logs** | Object reads/downloads, affected tenants | Data owners and privacy investigators |
| **Provider support ticket** | API errors, provider case number | Provider secure channel; no raw secrets |
| **Communication evidence** | Approved notice, audience, sentAt, delivery status | Incident/legal/comms audit |
| **Public notice** | Sanitized facts and required actions | Properly scoped customers/partners |

### 19.2. UTC Chronology and Time Uncertainty

Hosts may have clock drift, KMS logs have ingestion delay, audit trails retry, and timestamps vary across sources. In reports:

- Separate **event time** from **log ingestion time**.
- Record timezone/offset, clock source, and reliability.
- If only 02:00–02:30 is known, never invent 02:13:27 as the attack timestamp.
- Use a **UTC timeline** to correlate KMS, IAM, DB, CDN, and partner systems.

### 19.3. Never Put Secrets in Notification Tickets

Avoid sending:

- Raw PEM private keys, HMAC shared secrets, raw DEKs/KEKs, KMS plaintext data keys.
- Access tokens/session cookies, passwords, recovery codes.
- Customer plaintext data or unredacted forensic dumps.
- Detailed internal-only IAM policies or exploitation paths when unnecessary.

To prove a key appeared in a public artifact, store the **artifact reference, location, timestamps, content digest, and forensic access controls** — not the full private key copied across hundreds of emails.

### 19.4. Chain of Custody and Notice Auditing

Record who collected/created evidence, source system, timestamps, artifact checksums/signatures where appropriate, who accessed it, and processing steps. Transmitted notices are themselves **evidence**: retain exact text, approvals, recipients, and delivery outcomes per retention policy.

### 19.5. Evidence Does Not Prove a Universal Negative

"No data-exposure logs found" differs from "no data was exposed," especially when retention is short, agents were disabled, or DEKs could have been copied and used offline. Technical reports must note **audit coverage and limitations** rather than creating false certainty.

## 20. Java 17: Generating Information-Bounded Notices from Incident Data

This Java 17 example illustrates how an application **separates internal and customer details**, represents **UNKNOWN** rather than defaulting to unaffected, enforces **approval** before generating external notices, and **contains no email APIs, KMS operations, or raw secrets**.

### 20.1. Principles of the Demo

1. **Inputs are incident-team-verified facts**, not raw KMS/host logs fed directly from untrusted user input.
2. **Typed enums/structures** constrain wording and prevent unredacted strings from reaching public notices.
3. `INTERNAL` may show internal keyRefs; `CUSTOMER` must never include keyRefs, role names, HSM partitions, or secrets.
4. When impact count is unknown, render **"unknown"**, never substituting `0`.
5. Only when `externalApproved` is true may external notice text be generated; the example still never transmits automatically.
6. Logging **preview generation** is not confirmation that the notice was issued or received.

```java
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class KeyIncidentNoticeDemo {
    enum IncidentPhase {
        INVESTIGATING,
        CONFIRMED_UNAUTHORIZED_USE,
        CONTAINED,
        RECOVERY,
        CLOSED
    }

    enum KeyPurpose {
        DATA_KEY_UNWRAP,
        SIGNING,
        WEBHOOK_HMAC
    }

    enum Audience {
        INTERNAL_SECURITY,
        AFFECTED_CUSTOMER
    }

    // UNKNOWN != NO. Do not use boolean false for unknown facts.
    enum Finding {
        UNKNOWN,
        NOT_CONFIRMED,
        CONFIRMED
    }

    enum ServiceArea {
        ORDERS_REPORTING,
        TRANSACTION_SIGNATURES,
        WEBHOOK_DELIVERY
    }

    record IncidentFacts(
            String incidentId,
            Instant detectedAt,
            Instant confirmedAt,
            IncidentPhase phase,
            KeyPurpose keyPurpose,
            ServiceArea serviceArea,
            String internalKeyRef,
            Finding unauthorizedKeyUse,
            Finding rawMaterialExposure,
            Finding dataAccessExposure,
            Integer affectedRecords,
            boolean accessPathRevokedAndVerified,
            boolean externalNoticeApproved,
            int noticeVersion) {
        IncidentFacts {
            Objects.requireNonNull(incidentId);
            Objects.requireNonNull(detectedAt);
            Objects.requireNonNull(phase);
            Objects.requireNonNull(keyPurpose);
            Objects.requireNonNull(serviceArea);
            Objects.requireNonNull(internalKeyRef);
            Objects.requireNonNull(unauthorizedKeyUse);
            Objects.requireNonNull(rawMaterialExposure);
            Objects.requireNonNull(dataAccessExposure);
            if (!incidentId.matches("INC-[A-Z0-9-]{3,40}")) {
                throw new IllegalArgumentException("Invalid incident ID");
            }
            if (noticeVersion < 1) {
                throw new IllegalArgumentException("Invalid version");
            }
            if (affectedRecords != null && affectedRecords < 0) {
                throw new IllegalArgumentException(
                        "Negative affected record count");
            }
            if (confirmedAt != null
                    && confirmedAt.isBefore(detectedAt)) {
                // Demo-scoped ASSUMPTION guard on confirmation time.
                throw new IllegalArgumentException(
                        "Confirmation before detection");
            }
        }
    }

    record Notice(
            String noticeId,
            int version,
            Audience audience,
            Instant generatedAt,
            String text,
            boolean approvedForExternalPublication) {}

    static String knownFinding(Finding finding) {
        return switch (finding) {
            case UNKNOWN -> "unknown";
            case NOT_CONFIRMED ->
                    "not yet confirmed by evidence";
            case CONFIRMED -> "confirmed";
        };
    }

    static String publicService(ServiceArea area) {
        return switch (area) {
            case ORDERS_REPORTING -> "order report processing";
            case TRANSACTION_SIGNATURES ->
                    "transaction signature verification";
            case WEBHOOK_DELIVERY -> "webhook delivery";
        };
    }

    static String publicPurpose(KeyPurpose purpose) {
        return switch (purpose) {
            case DATA_KEY_UNWRAP -> "data decryption";
            case SIGNING -> "signing and verifying transactions";
            case WEBHOOK_HMAC -> "webhook authentication";
        };
    }

    static String publicPhase(IncidentPhase phase) {
        return switch (phase) {
            case INVESTIGATING -> "investigating";
            case CONFIRMED_UNAUTHORIZED_USE ->
                    "confirmed unauthorized key usage";
            case CONTAINED -> "known access path contained";
            case RECOVERY -> "recovering and verifying";
            case CLOSED -> "incident response process closed";
        };
    }

    static String recordCount(Integer count) {
        return count == null
                ? "unknown"
                : Integer.toString(count);
    }

    static Notice build(
            IncidentFacts f, Audience audience, Instant now) {
        Objects.requireNonNull(f);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(now);

        if (audience == Audience.AFFECTED_CUSTOMER
                && !f.externalNoticeApproved()) {
            throw new SecurityException(
                    "External notification lacks approval");
        }

        StringBuilder body = new StringBuilder();
        body.append("Notice: ")
                .append(f.incidentId())
                .append(" / v")
                .append(f.noticeVersion())
                .append('\n');
        body.append("Detected (UTC): ")
                .append(DateTimeFormatter.ISO_INSTANT
                        .format(f.detectedAt()))
                .append('\n');
        body.append("Status: ")
                .append(publicPhase(f.phase()))
                .append('\n');
        body.append("Service scope: ")
                .append(publicService(f.serviceArea()))
                .append('\n');
        body.append("Key purpose: ")
                .append(publicPurpose(f.keyPurpose()))
                .append('\n');
        body.append("Unauthorized key usage: ")
                .append(knownFinding(f.unauthorizedKeyUse()))
                .append('\n');
        body.append("Raw key material exposure: ")
                .append(knownFinding(f.rawMaterialExposure()))
                .append('\n');
        body.append("Unauthorized data access: ")
                .append(knownFinding(f.dataAccessExposure()))
                .append('\n');
        body.append("Confirmed affected records: ")
                .append(recordCount(f.affectedRecords()))
                .append('\n');

        if (f.accessPathRevokedAndVerified()) {
            body.append("Access path under investigation")
                    .append(" verified blocked.\n");
        } else {
            body.append("Access-path containment controls")
                    .append(" still under verification.\n");
        }

        if (audience == Audience.INTERNAL_SECURITY) {
            // Restricted internal evidence view only.
            body.append("Restricted key reference: ")
                    .append(f.internalKeyRef())
                    .append('\n');
            body.append("Required: inspect request IDs, key grants,")
                    .append(" related data, and evidence.\n");
        } else {
            body.append("Guidance: monitor updates via the")
                    .append(" authenticated security portal;\n")
                    .append("never send passwords or private keys")
                    .append(" via email/tickets.\n");
        }

        String id = f.incidentId() + "-NOTICE";
        return new Notice(
                id,
                f.noticeVersion(),
                audience,
                now,
                body.toString(),
                f.externalNoticeApproved());
    }

    static void requireNoPrivateRefs(Notice n, String keyRef) {
        if (n.audience() == Audience.AFFECTED_CUSTOMER
                && n.text().contains(keyRef)) {
            throw new SecurityException("Internal keyRef leaked");
        }
    }

    public static void main(String[] args) {
        Instant detected = Instant.parse("2026-11-28T08:20:00Z");
        Instant now = Instant.parse("2026-11-28T09:00:00Z");

        IncidentFacts initial = new IncidentFacts(
                "INC-2026-041",
                detected,
                null,
                IncidentPhase.INVESTIGATING,
                KeyPurpose.DATA_KEY_UNWRAP,
                ServiceArea.ORDERS_REPORTING,
                "kms://internal/tenant-A/orders/KEK-v4",
                Finding.UNKNOWN,
                Finding.NOT_CONFIRMED,
                Finding.UNKNOWN,
                null,             // UNKNOWN, not 0.
                false,            // Effective revoke not yet verified.
                false,            // External notice not yet approved.
                1);

        Notice internal = build(
                initial, Audience.INTERNAL_SECURITY, now);
        System.out.println("Internal generated: "
                + internal.noticeId());
        System.out.println("Internal has keyRef: "
                + internal.text().contains(initial.internalKeyRef()));

        try {
            build(initial, Audience.AFFECTED_CUSTOMER, now);
            throw new AssertionError(
                    "Unapproved notice should be denied");
        } catch (SecurityException expected) {
            System.out.println("External approval enforced");
        }

        IncidentFacts reviewed = new IncidentFacts(
                initial.incidentId(),
                initial.detectedAt(),
                Instant.parse("2026-11-28T08:45:00Z"),
                IncidentPhase.CONFIRMED_UNAUTHORIZED_USE,
                initial.keyPurpose(),
                initial.serviceArea(),
                initial.internalKeyRef(),
                Finding.CONFIRMED,
                Finding.NOT_CONFIRMED,
                Finding.UNKNOWN,
                null, true, true, 2);

        Notice customer = build(
                reviewed, Audience.AFFECTED_CUSTOMER, now);
        requireNoPrivateRefs(customer, reviewed.internalKeyRef());
        System.out.println("Customer generated: "
                + customer.noticeId() + "/v" + customer.version());
        System.out.println("Customer excludes internal keyRef: "
                + !customer.text().contains(reviewed.internalKeyRef()));
        System.out.println("Customer unknown count retained: "
                + customer.text().contains(
                        "affected records: unknown"));

        // No network/email/SMS or KMS operations.
        // Output is a preview awaiting human approval to publish.
    }
}
```

### 20.2. Expected Output

```text
Internal generated: INC-2026-041-NOTICE
Internal has keyRef: true
External approval enforced
Customer generated: INC-2026-041-NOTICE/v2
Customer excludes internal keyRef: true
Customer unknown count retained: true
```

### 20.3. Important Limitations

- `externalNoticeApproved=true` in code **is not a real approval**; production must verify identity, signature/approval reference, version, scope, expiration, and SoD.
- `internalKeyRef` may carry sensitive info; production needs **field-level access control**, not solely `if (audience == ...)`.
- The text builder **does not determine legal obligations** or evaluate true impact. It takes responder-verified `IncidentFacts`, and **must never feed raw attacker-controlled JSON** directly into notices.
- Excluding a single keyRef string does not prove all **PII/secrets were redacted**. Production requires data classification, content scanning, and Security/Legal review.
- The demo sends no email, updates no status page, calls no KMS, rotates no keys, and triggers no destructive actions. **That is intentional safety**, not a missing feature.
- `generatedAt` is only preview generation time, **not `sentAt` or `deliveredAt`**.
- The demo lacks a data store, notification version hashes/signatures, durable audits, tenant recipient validation, and replay/deduplication.
- Enum choices and template wording are purely illustrative; real applications must **tailor content to actual events, recipients, and obligations**.

### 20.4. Why Use `Finding.UNKNOWN` Instead of a Boolean?

With boolean `dataExposed=false`, a system can accidentally write "no data was exposed" simply because it does not know yet. Enum **UNKNOWN/NOT_CONFIRMED/CONFIRMED** clearly conveys evidence state. Still, `NOT_CONFIRMED` **does not** mean "it did not happen"; it means no confirming evidence existed at assessment time.

## 21. Testing the Notification System: Correctness and Tenant Isolation

Testing should go beyond "the email template looks nice." Pipelines must guarantee **right recipient, right content, right version, no secret leakage, and no unapproved external notices**.

| Scenario | Required Outcome |
|---|---|
| New event, impact unconfirmed | Text distinguishes UNKNOWN from CONFIRMED |
| Raw key material leak confirmed, data impact unclear | Does not assert all data leaked |
| Anomalous KMS Decrypt while raw KEK is non-exportable | States unauthorized usage; does not fabricate raw exposure |
| Client self-asserts affected tenant B | Audience sourced from trusted registry/policy, never caller input |
| Notice contains raw private key/DEK/HMAC secret | **Block publication**, quarantine, and escalate incident |
| Missing external approval | **Block external publish**; still allow authorized internal response |
| Notice versions arrive out of order | Consumer/portal detects supersession; never silently overwrites |
| Erroneous recipient list includes another tenant | **Block** and raise isolation error |
| Outbound email account/channel suspected compromised | Switch to independently authenticated fallback |
| Partner needs to rotate signing key | Receives key ID/trust procedure, never private key |
| Key revoked yet offline recipient still uses v1 | Escalation and verified cutover state tracking |
| Notice generated but delivery fails | State **GENERATED/SEND_FAILED**, never DELIVERED |
| Provider only scheduled deletion | Do not announce "key destroyed" |
| Impact count UNKNOWN | Never set 0 or 100% |
| Event time differs from detection time | Display and audit both timestamps independently |
| Legal hold applies while drafting notice | Workflow receives update and triggers re-review |
| Scope expands after notice v1 | Notice v2 states what changed; v1 preserved in archive |
| Tenant A customer portal tries opening tenant B notice | 403/DENY plus audit, zero metadata leak |
| Support replies outside approved FAQ | Escalate rather than inventing new hypotheses |
| Incident reopened after closure | New notice carries provenance; published copies immutable |

### 21.1. Testing Delivery and Recipient Paths

A **generated** notice may still be unapproved, unsent, undelivered, unacknowledged, and unacted upon. Track states independently:

```text
DRAFT -> REVIEWED -> APPROVED -> QUEUED
QUEUED -> SENT -> DELIVERED -> ACKNOWLEDGED (if required)
QUEUED/SENT -> FAILED -> RETRY_OR_ESCALATE

NO automatic meaning:
  DELIVERED != READ
  READ != ACTION_COMPLETED
  SENT != TRUST_STORE_UPDATED
```

For partners needing HMAC/JWKS rotation, track **actual integration cutover/verification results** beyond email delivery status.

### 21.2. Automated Redaction Tests

Include fixtures deliberately containing:

- `-----BEGIN PRIVATE KEY-----` and PEM structures.
- Provider secret/token formats, session cookies, and URLs with credentials.
- Non-audience emails/PII and cross-tenant key references.
- Stack traces holding request bodies or decrypted payloads.
- Unicode/bidirectional control characters that could spoof rendered text.

Automated detection is imperfect and can yield false positives; publishing requires **human review** per risk policy, never treating regex scrubbing as proof zero secrets remain.

### 21.3. Never Run Destructive Commands in Notification Tests

Testing the notification engine **does not require** disabling or destroying real KMS keys. Use test environments, synthetic/mock incident data, and simulated key states; real production IAM/rotation/deletion changes follow dedicated authorization workflows.

## 22. Case Study A: KMS Decrypt Misuse in a Multi-Tenant Order Platform

A sales SaaS platform uses one logical KMS KEK to wrap DEKs across records of multiple tenants. During monitoring, SOC observes service account `orders-reconciliation` issuing `Decrypt` volumes well above baseline between 08:10–08:30 UTC from a workload outside approved deployments.

### 22.1. Immediately Known Facts

| Item | Status |
|---|---|
| Involved KMS key ID and service principal | Identified via audit logs |
| Unplanned Decrypt calls occurred | Being verified by request IDs / workload identity |
| Raw KEK exported | No evidence; KEK is provider-managed non-exportable |
| Which DEKs were unwrapped | KMS request → record/wrapped DEK mapping incomplete |
| Plaintext copied or not | Unknown |
| Potentially affected tenants | Unfinalized; requires context/data inventory correlation |

Relying solely on **non-exportable**, operators might falsely announce "no data risk." Conversely, from a Decrypt spike alone, they must not claim "all customers were exposed."

### 22.2. Proper Notification Sequence

1. **SOC → IC + KMS/IAM owners:** report suspicion, request IDs, keyRef, UTC window, and request containment.
2. **IAM/SRE:** verify principal, revoke sessions/grants, isolate workload; record effective timestamp.
3. **Data owners:** map Decrypt calls back to DEK/ciphertext/tenant using encryption context, record IDs, and intact logs.
4. **Legal/privacy:** assess whether unauthorized access and data categories trigger notification duties; confirm real deadlines by jurisdiction/contract.
5. **Customer communications:** issue notices **strictly to affected tenants** if obligations/approved decisions apply; never leak tenant B's list to A.
6. **Updates:** as new evidence arrives, clarify tenants/objects, advise integration key rotation only if genuinely needed, and communicate residual risk.
7. **Closure:** verify IAM revocation, normalized KMS patterns, key-use remediation, audits, and customer follow-up.

### 22.3. When Operators Confuse Rotation with Containment

A team created KEK-v2, switched the new-wrap alias, and emailed "all data is protected again." That is wrong because historical wrapped DEKs and ciphertexts under KEK-v1 still exist; **if DEKs were unwrapped and copied**, changing the wrapping layer cannot retrieve exposed raw DEKs.

Better phrasing: "We have stopped the identified unauthorized key-usage path and begun migration/review of related data; historical data impact continues under investigation." State "blocked" only once effective revocation is verified.

### 22.4. Takeaway

**Key usage compromise ≠ raw key material compromise ≠ confirmed data exposure.** Evidence-aligned notices avoid both downplaying risk and making unsupported claims.

## 23. Case Study B: Suspected Compromise of a Payment Partner Private Signing Key

A payment platform issues digitally signed transaction receipts. Private signing key v5 resides in an HSM. SOC detects a principal with Sign permission was compromised; no raw private key export is seen, yet signing requests appear outside production flows.

### 23.1. Impact Differs from a DEK Incident

With digital signatures, the main concern is **authenticity/integrity**: an unauthorized party could mint signatures making verifiers accept fake receipts. Partner notices cannot just say "encrypted data might be opened." They must clarify:

- Key/certificate versions used for **Verify**.
- Window during which unapproved signatures may have been generated.
- Signing request IDs and transaction records needing reconciliation.
- How to retrieve **trusted public key v6** and verify its fingerprint/certificate chain.
- When and how to **stop accepting new v5 signatures** per incident trust policy.
- How to handle older signed records and **trusted timestamps/revocation evidence** under actual policy.

### 23.2. A Bad Message Can Break Verification Systems

Sending "delete public key v5 from all devices immediately" without handling older signatures can prevent partners from **verifying legitimate receipts**. Yet allowing v5 indefinitely lets the attacker forge transactions. A **trust transition plan** is required separating **new signatures, previously issued artifacts, and suspected malicious signatures**.

### 23.3. Independently Authenticated Notification Path

Because Sign permission for v5 is suspected compromised, never rely solely on a **v5 signature** to authenticate a notice switching to v6. The organization should:

1. Notify via **authenticated partner portal/verified security contacts**.
2. Publish the v6 public key/certificate from the configured trust directory.
3. Provide **out-of-band fingerprint confirmation** if the trust model requires it.
4. Confirm partners updated verifiers and stopped accepting v5 for policy-prohibited new use.
5. Record **notice delivery, acknowledgment, and verified operational cutover** without equating them.

### 23.4. Record Retention Obligations Persist After Incident Closure

Even after private signing key v5 is retired/destroyed per policy, the public verification key, certificate chain, trust evidence, and audits may remain needed to evaluate historical transactions. Closure notices must state this cleanly rather than instructing everyone to erase all v5 metadata.

## 24. Key Incident Notification Runbook from Detection to Closure

This workflow is a reference model. Steps may run **in parallel** when rapid containment or early notification duties require it; do not turn it into a rigid serial bottleneck.

### Phase A — Detection and Incident Opening

1. Receive signal from KMS/HSM audit, secret scanning, SOC, app telemetry, or partner report.
2. Assign **incident ID, detectedAt, source, key purpose, and environment**.
3. Classify evidence state: signal/suspected/confirmed unauthorized use/material exposure/data exposure/availability.
4. Identify on-call **IC, SOC, key custodian, service owner**.
5. Send internal notice via authenticated channel; never post raw secrets in chat rooms.
6. Start a **UTC timeline and evidence catalog**, recording unknowns explicitly.

**Gate A:** While key/event identity remains unclear, **do not claim compromise occurred**. Cautious risk-based containment can still begin.

### Phase B — Containment and Evidence Preservation

7. Isolate compromised workloads; revoke suspect principals/sessions/grants per incident plan.
8. Block new-use of suspected keys/secrets when safe and necessary; assess availability before disabling a shared KEK.
9. Preserve KMS request IDs, IAM changes, storage/object access logs, and artifacts with provenance.
10. Verify operator actions reached **effective state**, not merely HTTP 200 responses.
11. Build the **key dependency graph**: KEK/DEK/ciphertexts/tenants; or signing key/verifiers/artifacts.
12. Distinguish containment completion from residual copied-key/data risks.

**Gate B:** While the abuse path remains active, keep emergency response active; never message "fully resolved."

### Phase C — Impact and Notification Assessment

13. Identify data owners, tenants, partners, verifiers, and services involved.
14. Classify impact: confidentiality/integrity/authenticity/availability, confidence level, and timeframe.
15. Determine raw material exposure, unauthorized key usage, and DEK/plaintext exposure **separately**.
16. Legal/privacy/compliance evaluate **jurisdiction, role, data category, contracts, deadlines**.
17. Build the **recipient matrix** from trusted identity/contact registries; prevent tenant mix-ups.
18. Choose notice types: internal, partner action, customer update, regulator filing, or status page.
19. Define notice version, required actions, contacts, and update cadence.

**Gate C:** Never publish record/tenant counts or "no impact" without evidence.

### Phase D — Draft, Review, Approve

20. Use **approved facts** distinguishing knowns/unknowns and completed/ongoing actions.
21. Strip raw keys, tokens, unnecessary PII, KMS exploit details, and off-audience tenant names.
22. Verify the notice neither asks recipients to email secrets nor uses the suspected key as sole self-authentication.
23. Verify actionable instructions: rotate secret, update verifier, monitor transactions, re-login, or no action.
24. Legal/privacy review where applicable; Security and key/data owners check technical accuracy.
25. Authorized publisher confirms notice ID/version/audience and channel.

**Gate D:** Missing approval or unverified recipient list → **BLOCK external publication**, while continuing internal response and assessment per real obligations.

### Phase E — Publication and Action Tracking

26. Publish via **authenticated** portal/email/provider/regulator channels.
27. Log **sentAt, delivery status, audience, content digest, approver, and operation ID**.
28. On delivery failure, retry/escalate per policy; never mark delivered.
29. Coordinate partner cutover: JWKS/trust updates, HMAC secret rotation, KMS grants/permissions.
30. Support uses approved FAQ; questions beyond verified facts escalate rather than improvising guesses.
31. Track acknowledgment and **operational action completed** separately.

**Gate E:** Email sent does not mean customers/partners actually rotated keys or updated verifiers.

### Phase F — Updates, Closure, and Lessons Learned

32. Issue follow-ups whenever scope, containment state, or required actions change.
33. If a prior notice was wrong, issue a versioned **correction/supersession** explaining why.
34. Confirm migration/rotation/rewrap/re-encrypt/restore finished via **evidence**, not ticket status alone.
35. Reconcile compliance deadlines and contractual acknowledgments.
36. Close the incident documenting residual risks, unknowns, lessons learned, and remediation owners.
37. Store **notice archive, delivery logs, and evidence bundle** under permissioned retention.
38. Drill the playbook and refine escalation/communication criteria.

**Gate F:** Closure is permitted once incident-scoped duties and actions are completed/handed off per policy; **it does not mean all external plaintext/DEK copies were recalled**.

### 24.1. Notice Publication Sequence Diagram

```mermaid
sequenceDiagram
    participant SOC as SOC / Incident Team
    participant IC as Incident Commander
    participant K as KMS/Data owners
    participant L as Legal/Privacy
    participant C as Comms Publisher
    participant R as Affected Recipient
    SOC->>IC: Report key signal, evidence refs, confidence
    IC->>K: Request key dependency/impact assessment
    K-->>IC: Facts, key scope, actions, known unknowns
    IC->>L: Determine obligations and deadline(s)
    L-->>IC: Approved scope and required communication
    IC->>C: Send approved facts + recipient matrix
    C->>C: Redact and validate notice version
    C->>R: Publish via authenticated channel
    C-->>IC: Sent/delivery evidence, not assumed read
    R-->>C: Acknowledge / execute partner key action if needed
    K-->>IC: New containment/impact findings
    IC->>C: Approve correction or follow-up
    C->>R: Versioned update
```

### 24.2. Stop Conditions When Facts Are Missing

Do not publish unsubstantiated claims when:

- **Incident identity, affected key/resource purpose** is unknown.
- Affected tenants are only guessed from a KMS key name.
- **Security contacts/recipients** cannot be verified.
- The draft contains raw keys, tokens, or unnecessary plaintext.
- Text asserts "rotated" without verifying provider state.
- Legal determinations exceed the drafter's authority.
- The suspected signing key is the sole trust anchor of the notice channel.

**For time-bound notification duties**, incomplete analysis may warrant a **preliminary notice** stating uncertainties under proper approval rather than silently missing deadlines.

## 25. Anti-Patterns in Key Incident Communication

| Anti-Pattern | Risk | Improvement |
|---|---|---|
| Calling every KMS error a "key compromise" | False alarms, lost credibility, noise | Triage by event type/evidence |
| Saying "no data impact" before scanning logs | Unsubstantiated conclusion | State unknowns and audit coverage |
| Seeing compromised KMS principal yet claiming "non-exportable KEK makes us safe" | Misses DEK/plaintext oracle | Assess unauthorized key operations |
| Rotating KEK and announcing old data is "safe again" | Copied raw DEKs/plaintext stay dangerous | Distinguish rewrap, re-encrypt, exposure |
| Signing trust-update notice with the suspected signing key | Attacker can spoof the notice | Independent trust channel/key |
| Sending new HMAC secret via support email | Re-exposes the secret | Authenticated secret provisioning |
| Attaching private key PEM to prove a leak | Re-distributes the key | Secure forensic artifact refs |
| Broadcasting affected tenant list to all tenants | Cross-tenant disclosure | Recipient-scoped notices |
| Taking recipient email from unauthenticated requests | Misdelivery or phishing | Verified contact registry |
| Using one static template for every key purpose | Partners do not know how to update trust/decrypt | Purpose-specific actions |
| Saying only "issue resolved" | Unclear containment vs remaining risks | State verified actions and residual risk |
| Conflating unauthorized use with raw key exposure | Wrong certainty level | Separate findings and confidence |
| Reporting records = 0 before inventory finishes | False reassurance | Keep UNKNOWN separate with evidence |
| Treating generated notice as delivered | Misses failed recipients | Track approve/sent/delivered/ack |
| Treating delivered as partner completed rotation | Verifier still trusts compromised key | Measure actual cutover metrics |
| Skipping external review because incident is "just technical" | Missed notification obligations | Legal/privacy/contract assessment |
| Applying universal 72h rule to every incident | Incorrect compliance timing | Verify jurisdiction/contract |
| Waiting for postmortem before notifying internally | Delays containment | Immediate internal escalation per triggers |
| Publishing exploit paths before containment | Helps attacker expand access | Threat-aware redaction and tiering |
| Quietly editing notice v1 when new facts arrive | Breaks audit and misleads customers | Versioned correction/follow-up |
| Closing incident without stating residual risk | Over-reassurance | Closure covers limits and remediation owners |
| Letting a suspected operator self-approve notices | Conflict of interest | SoD and independent approval |
| Posting raw KMS logs on status page | Leaks principals, PII, tokens, or key refs | Sanitized external narrative |
| Having no fallback outside compromised SSO | Cannot communicate during emergency | Out-of-band verified contacts |
| Claiming key destroyed because API returned 200 | May only be pending deletion | Verify effective provider state |
| Deleting public verifier keys with private signing key | Breaks old artifact verification | Retain trust evidence per policy |
| Ignoring offline recipients | Clients keep accepting old keys | Escalation/ack and compatibility plan |
| Describing confidentiality only, skipping authenticity/availability | Misstates key-purpose impact | Triad + authenticity impact |
| Using one fixed email list for all cases | Wrong or missing recipients | Dynamic audience from trusted dependency map |
| Notice lacking incident ID/version/update channel | Hard to reconcile, easily spoofed | Stable reference and authenticated channel |

## 26. Key Incident Notification Checklist

**A. Event Identification and Certainty**

- [ ] Incident ID, event/detection timestamps with explicit timezone/UTC exist.
- [ ] Key ID/material version, provider/KMS/HSM, key purpose, and security domain verified.
- [ ] Separated **suspected/confirmed unauthorized use, raw material exposure, and data exposure**.
- [ ] Never inferred `UNKNOWN` as `NONE` or `0 affected records`.
- [ ] Blast radius analyzed across DEK/KEK, ciphertexts, signed artifacts, verifiers, tenants, and regions.
- [ ] Audit coverage, blind spots, and uncertainty intervals reviewed.
- [ ] Severity/urgency justified beyond algorithm names alone.

**B. Containment, Key Lifecycle, and Technical Controls**

- [ ] SOC/IC/key custodian/service owner notified per internal triggers.
- [ ] Suspect grants/sessions handled; effective state verified.
- [ ] Did not disable a shared KEK breaking Decrypt/DR without assessing availability.
- [ ] Appropriate plan chosen: rotate, rewrap DEK, replace DEK/re-encrypt, revoke trust, restore.
- [ ] For signing keys, public verification material/certificate/PKI implications verified.
- [ ] For HMAC/JWT, verifier grace periods, caches, `kid`, token lifetimes, and replay accounted for.
- [ ] Containment plan never claims to erase attacker-copied raw keys/plaintext.

**C. Right Audience and Right Channels**

- [ ] Recipient groups pulled from trusted tenant/partner/contact registry.
- [ ] Security/Legal/Privacy/Data owners confirmed content/audience within authority.
- [ ] Out-of-band channel ready if SSO/email/portal may be compromised.
- [ ] Partners needing secret/trust rotation receive exact integration ID and instructions.
- [ ] Tenant A notice excludes tenant B names, object IDs, or contacts.
- [ ] Notification duties evaluated by **jurisdiction, contract, role, data type, and actual timing**.
- [ ] Notice does not rely on the compromised key itself as sole authentication.

**D. Message Content**

- [ ] Includes notice ID, version, issuedAt, status, and verified contact.
- [ ] Explicitly states **known facts, unknowns, confirmed vs suspected**.
- [ ] Describes impact across confidentiality/integrity/authenticity/availability as relevant.
- [ ] Completed actions listed are **verified**, not merely requested.
- [ ] Lists required recipient actions or explicitly states none needed where substantiated.
- [ ] Includes next update/checkpoint and correction/supersession policy.
- [ ] Never promises recovery or safety beyond evidence.
- [ ] Contains zero raw DEKs/KEKs/HMAC secrets/private keys, passwords, access tokens, or unnecessary PII.
- [ ] Sensitive exploit/KMS IAM/forensic logs reside strictly in restricted evidence stores.

**E. Publication and Follow-Up**

- [ ] External notice backed by real approval, not a caller-set boolean flag.
- [ ] Publisher authenticated; recipient matrix checked before send.
- [ ] Generated/Approved/Sent/Delivered/Acknowledged/ActionCompleted tracked separately.
- [ ] Delivery failures trigger approved retry/escalation, never marked success.
- [ ] Partner cutover verified via **actual trust/secret acceptance**, not email delivery alone.
- [ ] Content/version/approver/delivery evidence archived with integrity and retention.
- [ ] When new facts emerge, new notice explains changes without silently editing prior ones.
- [ ] Closure confirms ownership of residual risks and remediation without hiding unknowns.

## 27. Self-Check Questions

**1. Is a key incident notification always an email to customers?**  
No. It spans **internal escalation, KMS/HSM/IAM/PKI coordination, partner notices, customer notices, and regulatory notifications where required**, plus updates and follow-up.

**2. Does a KMS Decrypt spike prove a raw KEK was leaked?**  
No. It is a signal to inspect. It could be a legitimate job, a compromised principal, or misuse; raw key exposure is a separate finding.

**3. Does a non-exportable key eliminate data exposure risk?**  
No. An abused principal can call Unwrap/Decrypt and obtain raw DEKs or operation results.

**4. Why distinguish suspected from confirmed compromise?**  
To trigger timely response without making claims beyond evidence, especially regarding data breaches and notification duties.

**5. With a raw DEK leak, does KEK rotation make old data safe again?**  
No. Rewrapping the same DEK does not recall copied raw DEKs; evaluate re-encryption with a new DEK and handling of data copies.

**6. Is a Deleted KMS key necessarily a data-leak incident?**  
No. It may be an **availability/data-loss** incident if historical data becomes undecryptable. Assess evidence before calling it exposure.

**7. Who needs to know first when a private signing key is suspected compromised?**  
SOC/IC, key custodians, signing service operators, and trust/PKI teams must mobilize first; legal/comms/partners follow per impact and required actions.

**8. Why use an independent trust channel when announcing a signing-key replacement?**  
If the old key is suspected leaked, the attacker could sign fake notices with it. Recipients need an intact identity/channel to verify the new key.

**9. Should an old public verification key be deleted alongside the private signing key?**  
Not automatically. Historical signatures/tokens/records may still require verification along with preserved certificates/timestamps/revocation evidence.

**10. Should a new HMAC secret be emailed to a partner?**  
No. Provision it via an **authenticated secret-delivery channel/portal** per policy; notification emails explain procedures without raw secrets.

**11. Can JWT `kid` be used to trust any public key URL supplied by the token itself?**  
No. Verifiers must use configured issuer/trust sources, algorithm allowlists, and claim checks rather than arbitrary URLs from untrusted data.

**12. When must customers be notified?**  
When the organization determines requirements under **law/contract/policy/impact**, backed by appropriate decisions and authority. No universal timeline fits every key incident.

**13. Does every key compromise always carry a 72-hour notification deadline?**  
No. Legal deadlines depend on jurisdiction, role, data category, and trigger conditions; verify exact requirements.

**14. Why store both `detectedAt` and `eventOccurredAt`?**  
Because events often begin before detection; collapsing into one timestamp distorts chronology and obligation/deadline evaluation.

**15. How does `Finding.UNKNOWN` differ from `Finding.NOT_CONFIRMED`?**  
UNKNOWN means undetermined; NOT_CONFIRMED means investigation has not found confirming evidence as of assessment time. Neither proves the event did not occur.

**16. When should a preliminary notice go out?**  
When recipients must act early or obligations apply while investigation continues; state knowns/unknowns with proper approval and channels.

**17. Does "IAM grant revoked" prove all raw DEKs were erased?**  
No. It blocks new API calls through that grant, without recalling copied DEKs/plaintexts.

**18. Why avoid attaching raw KMS logs to customer emails?**  
Logs can expose PII, principal IDs, key references, and sensitive exploitation context; use sanitized impact summaries and keep raw evidence restricted to responders.

**19. Should every tenant receive the full list of affected tenants?**  
No. That can cause **cross-tenant information leakage**. Recipient lists must map strictly to verified tenant identity/scope.

**20. What does notification versioning achieve?**  
Supports auditing published text, corrections, approvals, and update history, preventing silent edits to already-delivered notices.

**21. Does a successfully sent notice mean partners updated JWKS/trust?**  
No. **SENT/DELIVERED/ACKNOWLEDGED/ACTION_COMPLETED** are distinct states requiring separate tracking.

**22. Why avoid sending critical notices via a potentially compromised email channel?**  
An attacker could spoof or alter the notice. Maintain **out-of-band verified contacts** and independent trust channels.

**23. If a private key leaks, how should notices address older signatures?**  
Distinguish valid pre-incident artifacts, the suspect window, confirmed unauthorized signatures, plus trust/timestamp/revocation evidence and verifier actions.

**24. Does a KMS API 200 on ScheduleDeletion mean the key is destroyed?**  
No. It may only be **pending deletion**; notices must reflect effective provider state.

**25. Why are severity and legal-notification triggers separate concepts?**  
Severity prioritizes operational risk response; notification duties also depend on legal/contractual terms, data categories, and organizational role.

**26. What is needed before publishing affected customer counts?**  
Verify key dependency graphs, DEK→ciphertext→tenant mappings, log coverage, counting sources, and timeframes. When incomplete, report **unknown**.

**27. What if a prior notice contained wrong numbers?**  
Issue a **new versioned correction**, stating what changed and why, while archiving the old copy; never edit silently.

**28. Should a notification engine auto-rotate or destroy keys whenever it sends a notice?**  
Not by default. Publication and cryptographic containment carry different authorities and risks; destructive changes require dedicated IAM/change-control/incident workflows.

**29. Once an incident closes, must notification evidence be retained?**  
Yes, per applicable retention and audit obligations: notice content/versions, approvals, recipient lists, delivery records, corrections, and linked evidence.

**30. What is the core principle of key incident notification?**  
**Right recipients, evidence-backed scope, accurate certainty, trusted channels, concrete actions, and timely updates as facts change — never putting raw keys/secrets into notices.**

## 28. Quick Glossary and Conclusion

| Term | Meaning |
|---|---|
| **Key incident** | Event suspected or confirmed affecting confidentiality/integrity/authenticity/availability of keys and key usage |
| **Key compromise** | Loss of secrecy, control, or usability of a key under a given threat model |
| **Unauthorized key use** | Cryptographic key operation executed outside authorization |
| **Raw material exposure** | Secret key bytes leaving their authorized boundary |
| **Data exposure** | Data/DEK/plaintext accessed or disclosed without authorization |
| **Suspected / Confirmed** | Signal-based suspicion / evidence-backed conclusion |
| **UNKNOWN** | Undetermined; not equivalent to "none" |
| **Incident Commander** | Role coordinating response decisions and execution |
| **SOC/CSIRT** | Team detecting, analyzing, and responding to security events |
| **Key custodian** | Role managing key lifecycle and custody |
| **DEK** | Data Encryption Key encrypting data directly |
| **KEK** | Key Encryption Key protecting/wrapping DEKs |
| **Envelope encryption** | Encrypting data with a DEK and protecting the DEK with a KEK or recipient scheme |
| **KMS/HSM** | Service/device managing keys and executing cryptographic operations |
| **Non-exportable** | Key material cannot be exported via supported APIs; operations may still be abused |
| **Decryption oracle** | Service abused to decrypt ciphertexts/DEKs beyond authorized intent |
| **Rotation** | Shifting usage to a new key/material version |
| **Rewrap** | Wrapping the same DEK under another KEK or recipient key |
| **Reencrypt** | Encrypting data again, typically with fresh DEK/nonce/tag |
| **Revocation** | Withdrawing permissions/trust/grants per scope and mechanism |
| **Certificate/JWKS** | Public key/trust material used for Verify per protocol |
| **HMAC** | MAC using a shared secret to generate/verify authentication tags |
| **Key fingerprint** | Public key digest that must remain bound to a trusted identity |
| **Notification trigger** | Condition initiating escalation/evaluation of notice issuance |
| **Audience** | Recipient group derived from key/data dependencies |
| **Preliminary notice** | Early notice stating knowns/unknowns while investigation continues |
| **Correction/supersession** | New versioned notice amending/replacing earlier content with provenance |
| **Chain of custody** | Evidence showing who collected, stored, accessed, and handled forensic artifacts |
| **SoD** | Separation of Duties separating decision, execution, and approval roles |
| **Residual risk** | Risk remaining after containment/remediation |
| **Delivery/acknowledgement** | Transmission/receipt/confirmation of notice; does not equal completed action |
| **Evidence bundle** | Dossier of facts, timestamps, approvals, key/tenant scopes, notice history, and audits |

**Key incident notification is a security control directly tied to key revocation, compromise response, and trustworthy operations.** Sending fast yet inaccurate notices, or accurate content to the wrong tenant, creates secondary incidents. Sound workflows begin with **evidence-backed triage**, separate suspicion from confirmed fact, and connect key material/usage to **DEKs/KEKs, ciphertexts, signatures/MACs, tenants, services, and truly affected partners**.

Across the lifecycle **generate → provision → store → use → rotate → revoke → destroy**, incidents require coordinating **containment, IAM/KMS/HSM grants, rotation/rewrap/re-encryption, PKI trust updates, backup/DR, and auditing**. Notices must separate **knowns – unknowns – contained paths – residual impact – recipient actions**, never declaring "all data is safe" merely because a KEK rotated or one principal was revoked.

**A trustworthy notice carries an incident ID/version, clear scope and certainty, authenticated channels, authorized approvals, actionable guidance, update cadence, and publication audit evidence.** Keep raw keys/secrets out of email/tickets/status pages; enforce tenant privacy; log corrections and follow-up. What matters most is not the volume of messages sent, but that **the right stakeholders received accurate, actionable information to reduce risk without claims reaching beyond evidence**.
