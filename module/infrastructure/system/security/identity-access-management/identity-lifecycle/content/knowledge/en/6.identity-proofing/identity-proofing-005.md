# Identity Documents in Identity Proofing

## 1. Role of Identity Documents

**Identity documents** (*identity evidence* or *identity documents* depending on context) are pieces of evidence used to establish or corroborate claims about a **subject's identity**. They may be physical documents such as passports, national identity cards, or residence permits; electronic evidence issued by a trusted source; or records and confirmations aligned with the organization's verification workflow. Not every piece of evidence carries the same weight, and not every verification case requires collecting a copy of a document.

In **Identity proofing**, identity documents help answer three related but distinct questions:

1. **What identity information is being claimed?** For instance, full name, date of birth, or an identifier assigned by an issuing authority.
2. **Is the evidence valid and trustworthy?** One must know the issuing source, integrity, validity status, and signs of tampering.
3. **Is that evidence genuinely bound to the person registering?** Even a genuine stolen passport does not prove that the person presenting it is its rightful holder.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, evaluating identity documents is an input to **identity lifecycle management** under **Joiner–Mover–Leaver (JML)**. When proofing outcomes are sufficiently trustworthy, the organization can link the person to a canonical identity record, then deploy accounts via IdP, SSO, SCIM, or APIs and grant permissions under RBAC/ABAC. Conversely, conflicting or unverified documents must be resolved **before using that identity to grant sensitive access**.

> The goal of identity documents is to provide evidence for an accountable identity decision. A document **does not by itself grant access**, does not replace access policies, and does not guarantee that all details inside the document remain current.

After this lesson, learners will be able to classify identity evidence, distinguish document validation from subject verification, design proofing workflows and audit trails, recognize fraud scenarios, and connect verified data to the IAM lifecycle.

## 2. Concepts to Distinguish

An IAM workflow frequently involves multiple forms of evidence and procedures with similar names.

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Identity evidence** | What basis supports the claimed identity attributes? | Passport, national ID card, trusted eID message |
| **Evidence validation** | Is the document authentic, intact, still appropriate, and from a trusted issuer? | Checking security features, validity, digital signatures, issuing authority |
| **Identity verification** | Is the person executing the workflow bound to the identity represented by the document? | Controlled matching or in-person verification by trained staff |
| **Identity resolution** | Is this record a new subject or already existing in the system? | Linking to `identityId` using permitted signals |
| **Authentication** | Does the accessing person control the authentication factor tied to the account? | MFA, passkey, certificate, token verified by IdP |
| **Authorization** | Does the authenticated subject have permission for this action on this resource? | RBAC/ABAC policy, API permission check |
| **Source of truth** | Which system or workflow decides the authoritative value of an attribute? | HRIS confirms employee status; contract owner confirms contractor term |

**Proofing generally occurs when establishing or recovering an identity link**, whereas **authentication occurs when using an account**. A successful MFA login proves control over the authentication factor under the system's assurance level; it does not by itself prove that the data on the original passport was verified accurately. Similarly, a valid ID document does not prove a user is permitted to read a production database.

### Identity Documents Differ From Identity Attributes and Credentials

- **Document:** a specific source of evidence, potentially containing an issuer, serial number, expiration date, or digital signature.
- **Attribute:** information extracted and verified within a scope, e.g., `legalName`, `birthDate`, `nationality`; trust level must remain tied to the source and check timestamp.
- **Technical identifier:** `identityId` in IAM or `sub` issued by the IdP; used to link records and accounts under explicit rules.
- **Login credential:** password, passkey, private key, or other authenticator. Credentials must never be derived from document numbers or stored alongside identity documents.

Notably, a **document number is not a default unique identity-linking key**: documents can be reissued, change numbers, or expire; systems may encode or format them differently. Use a stable canonical identity key while protecting sensitive document data per policy.

## 3. Common Types of Evidence

The value of a piece of evidence depends on **issuer, verification method, required assurance level, local regulations, and use case**, so the following table describes typical usability rather than a universal legal ranking.

| Evidence | Attributes Supported | Capabilities / Limits to Note |
| --- | --- | --- |
| **Passport** | Full name, date of birth, nationality, photo, document number and expiry | Has security features; must check authenticity and bearer, not rely solely on a photo upload |
| **National ID card** | Legal identity and details per issuing country's design | Formats, electronic chips, and verification methods vary by country |
| **Residence permit** | Identity and certain residency details | Does not by itself prove all employment statuses or enterprise access rights |
| **Driver's license** | Full name, photo, address, or date of birth depending on issuer | Acceptance as identity evidence depends on policy and regulations |
| **Electronic identity / eID** | Attributes issued or confirmed by an electronic source | Must verify certificates, signatures, issuer, audience, and validity of shared data |
| **Birth certificate, civil records** | Certain foundational personal facts, family relationships | Typically lacks a photo or current proof binding the document to the presenter |
| **Employee / student badge** | Relationship with an organization, internal code, or photo | Can assist relationship checks but usually does not replace legal verification when required |
| **HRIS / contractor system data** | Hiring status, department, contract type, sponsor | Appropriate business source, but may require separate identity proofing at initial account creation |
| **Utility bill / proof of address** | Address or association with a location at a point in time | Does not by itself prove the submitter holds the claimed identity |
| **Screenshots, ID photos sent over chat** | Initial reference info | Easily altered; not inherently trustworthy for high-risk proofing |

### Physical Evidence, Copies, and Digitally Native Evidence

Distinguish between **original physical documents inspected directly**, **photos or scans of documents**, and **cryptographically verifiable electronic evidence**. A PDF containing a stamp image or a photo holding a QR code is not automatically a trustworthy electronic credential. A QR code may contain just a URL or unsigned text; only when a trusted verification mechanism exists can it be relied upon to confirm provenance and integrity.

Some machine-readable documents include an MRZ, chip, or digitally signed data. **Checking MRZ checksums helps catch input/formatting errors**, yet by itself does not prove a document is genuine. If a workflow supports reading the chip and verifying appropriate signatures/certificates, assurance may increase; all mechanisms must be implemented faithfully to the corresponding standard and issuer scope.

## 4. Choosing Evidence by Purpose and Risk

Document requirements should stem from the **degree of confidence needed to execute the business function**, not merely because "every app asks users to upload an ID card photo". Depending on policy, someone signing up for a low-risk forum may need no government ID check, while opening an account accessing sensitive data may require stronger evidence and an explicit subject-matching step.

Questions to guide selection:

1. **What claim needs verification?** Legal identity, minimum age, partner relationship, corporate representative authority, or merely an email address?
2. **What is the risk if the claim is false?** Impersonation to gain access, transaction fraud, sensitive data exposure, or contract breach?
3. **Which source is trustworthy for this claim?** Document-issuing agency, eID service, HRIS, partner management system, or a sponsorship workflow?
4. **What is the minimal data needed?** Can we receive an "of age" confirmation without storing full date of birth or a document photo?
5. **Who has authority to view and decide?** Reviewers, exception approvers, appeals handlers, and auditors have distinct permission scopes.
6. **What do local regulations and contracts mandate?** A document type acceptable in one region may not be acceptable in another.

Frameworks like **NIST SP 800-63** separate identity proofing assurance (*Identity Assurance Level — IAL*) from login authentication assurance (*Authenticator Assurance Level — AAL*). These are different concepts: a system with strong MFA does not necessarily have strong document checks. One should not claim a process achieves a specific IAL based merely on the count of document types collected; evaluation must cover all requirements of the standard edition and configuration in use.

## 5. Workflow for Using Documents in Identity Proofing

A sound proofing flow contains purpose-built checks and exception-handling capabilities.

```mermaid
flowchart TD
    A["Request to create/link identity"] --> B["Determine purpose and risk level"]
    B --> C["Notify, establish data processing basis"]
    C --> D["Collect required evidence"]
    D --> E["Validate issuer, structure, integrity, validity"]
    E --> F{"Evidence trustworthy?"}
    F -->|No / unclear| G["Request supplement or manual review"]
    F -->|Yes| H["Verify evidence binds to right subject"]
    H --> I{"Binding successful?"}
    I -->|No / unclear| G
    I -->|Yes| J["Resolve and link existing identity"]
    J --> K{"Duplicate or conflict?"}
    K -->|Yes| G
    K -->|No| L["Store decision outcome and provenance"]
    L --> M["IAM/IGA runs account/access provisioning workflow"]
    M --> N["Reconcile and track JML lifecycle"]
    G --> O["Close, reject, or reprocess per workflow"]
```

In many systems, duplicate checks run in parallel or earlier to detect suspicious registrations; the diagram illustrates **logical conditions to satisfy**, not an absolute execution order.

### Step 1 — Define Scope and Create Request

Before collecting documents, confirm the subject type (employee, contractor, partner, customer), purpose, intended access, authoritative source, and accountable person or unit. For example, a contractor account requires a sponsor, contract, and usage period; that information **supplements** individual verification rather than replacing it.

### Step 2 — Controlled Evidence Capture

Request only appropriate document types. When using a mobile device or web portal, secure data transmission, avoid unnecessary uploads, enforce file-handling rules, and keep document images out of system logs. For in-person workflows, intake staff need uniform procedures to prevent subjective judgment.

**Separate collection from retention.** Inspecting a document may be required to verify without needing long-term scan storage. If evidence retention is necessary, define purpose, duration, secure storage location, and clear access controls.

### Step 3 — Evidence Validation

Evaluate whether the document is an accepted type; whether the issuer is trustworthy; whether structure, effective dates, numbers, and security features are plausible; and whether there are signs of editing, photo swapping, pasting, or forgery. For electronic evidence, validate digital signatures, trust chains, and usage conditions instead of merely parsing data fields.

Results can be `VALID`, `INVALID`, or `INCONCLUSIVE`. A fraud-detection algorithm returning only a score should not automatically override policy decisions when signals are weak or consequences are severe.

### Step 4 — Subject Verification (*Identity Verification*)

A binding must be established between the requester and the identity on the evidence. Workflows may include in-person checks by trained personnel, accepted photo matching, or verification via a trusted eID service. For remote verification, organizations may apply anti-reuse of photos/videos, camera-stream manipulation detection, and presence verification (*liveness/presentation-attack detection*) where appropriate.

**Passing a face match or liveness check does not prove the document is genuine.** Conversely, verifying a document's digital signature does not prove the registering person owns the document. The two control sets address different risks.

### Step 5 — Identity Resolution and Decision

Once evidence and subject binding pass requirements, IAM checks whether the subject already has an `identityId`, whether names/documents changed, and whether duplicate or mismerge risks exist. Conflicts require a review workflow; neither blindly create a new record nor auto-merge merely on matching email or full name.

Decisions can be:

- `APPROVED`: satisfies requirements of the proofing policy for this scope.
- `PENDING_REVIEW`: insufficient info or anomalies requiring human handling.
- `REJECTED`: fails requirements, involves invalid evidence, or violates policy; support appropriate appeal/remediation mechanisms.

Only upon approval does the identity enter account creation/linking and access review workflows. Proofing approval and access approval are **two independent decisions**.

## 6. Inspecting Documents Without Confusing Trust Layers

### 6.1 Authenticity, Integrity, and Validity

**Authenticity** asks "did the evidence originate from the issuer it claims?". **Integrity** asks "was the content altered without authorization?". **Validity** examines expiration, revocation status where checkable, document version, or usage conditions. A cryptographically signed document that has expired under policy may still be rejected.

For paper documents, inspectors need security features or appropriate verification processes; **looking at a photo and seeing no obvious flaws does not prove a document is real**. For digitally signed documents, validate the exact signature, trusted certificate/key, signed payload, scope, and relevant timestamp. If the issuer lawfully supports online status checks, that result can serve as an additional input.

### 6.2 Attribute Consistency

Names, birth dates, employee IDs, or other details may legitimately vary due to transliteration, Vietnamese diacritics, legal name changes, compound names, scripts, or legacy records. **A discrepancy is not automatically fraud.** Define normalization rules for matching, retain original values when justified, and route ambiguous cases to review instead of overwriting legal records.

One should not conclude that data on an expired document is useless for every purpose. For example, certain historical attributes may remain informative, yet **accepting it as current proofing evidence** must follow explicit policy.

### 6.3 Data Sources and Independence of Evidence

Multiple copies of the same document do not create multiple independent sources. If a user submits a passport as both a photo and a PDF, both files may still originate from a single document. When cross-checking across multiple sources is required, understand the **true independence** of sources to avoid inflating trust artificially.

An HRIS record and an employee badge may both originate from the applicant's initial intake data. If a workflow requires independent verification of a sensitive attribute, identify a second source that genuinely confirms that attribute via a separate mechanism.

## 7. Relationship to Sources of Truth and Identity Linking

A valid document may prove certain facts **at the time it was issued or checked**; it is not inherently the current source of truth for job role, department, access rights, contract status, or whether the person has resigned.

| Information | Common Appropriate Source | Role of Identity Document |
| --- | --- | --- |
| Legal full name, date of birth | Authoritative identity source or proofing workflow | Supports verifying identity attributes per policy |
| Canonical `identityId` | IAM / identity registry | Evidence to create or link the right subject |
| Employee status `ACTIVE/TERMINATED` | HRIS | Cannot determine current employment status itself |
| Department, manager, position | HRIS or delegated system | Does not decide roles or access permissions |
| Contractor active contract | Vendor/contract management, sponsor | Can verify the person but cannot replace contract decisions |
| IdP account and MFA | IdP | Does not replace authentication credentials |
| Approved RBAC/ABAC permissions | IGA, app/resource owner, policy | Does not automatically grant permissions |
| Actual app permissions | Target apps, reconciliation systems | Does not confirm whether apps revoked access |

### Document Renewal Example

A worker already holds `identityId=id-1042` and is later issued a replacement ID card with a new number. The system should update the evidence reference and verify the change per workflow, **preserving the canonical identity link** when sufficiently substantiated rather than creating a new person. If two profiles share a name, auto-merging by name or email could merge two different people, leading to data leaks and wrong permissions.

When using an eID service as a confirmation source, clearly understand the **issuer**, **subject identifier within the issuer's context**, **which attributes were verified**, **when**, and the **applicable trust framework**. Never assume identically named claims from two different IdPs carry equal meaning or assurance.

## 8. Identity Documents in Joiner–Mover–Leaver

### Joiner — Verify Before Provisioning

A newly hired employee may need to complete identity proofing to link the real person to the HR record and digital account. IAM then uses authoritative HRIS data to determine department, role, and effective date. The IdP sets up login credentials; IGA and provisioning via SCIM/API can create application accounts. **Initial permissions** must still satisfy RBAC/ABAC and required approvals.

For contractors or guests, personal ID documents address only one part: **contract, sponsor, scope, and access duration** must also be verified. Someone holding a genuine passport without a valid sponsor is not eligible for internal system access.

### Mover — Update Relationships and Verify When Needed

Employees transferring departments typically **do not need to re-submit ID documents solely for a role change**, provided the identity link remains trusted and no spoofing signals appear. Department and manager updates are confirmed by HRIS, IGA re-evaluates RBAC/ABAC permissions, and obsolete permissions must be revoked. If a transfer involves high-risk situations, legal identity attribute edits, suspected compromise, or regulatory mandates, policy may trigger targeted re-verification.

### Leaver — Revoke Access Regardless of Document Validity

A departing employee still holds a valid passport or national ID card; that **does not permit them to keep logging in**. HRIS or an authoritative source triggers offboarding; the IdP and applications execute locks or revocations per workflow. Active sessions, tokens, local accounts, groups, and shared permissions must also be checked where applicable. Identity documents may be archived or deleted per record retention and applicable law, **never using document expiration dates as employment access expiration**.

### Account Recovery or Changing MFA Factors

When a user loses an MFA device or account compromise is suspected, **account recovery** may require identity re-verification. Rigor must match risk, avoiding guessable questions or documents sent over untrusted channels. Support staff must not skip proofing simply because a caller knows an employee number or details visible inside the system.

## 9. Exception: Non-Human Identities and Organizational Artifacts

**Service accounts, workload identities, and machine accounts have no passport or face to match.** For them, "identity proofing" focuses on verifying the **application/service owning the workload, creation source, environment, purpose, accountable owner, and technical trust mechanisms**. Never mechanically apply user document-photo collection to a service account.

Appropriate evidence may include:

- Application registration record and accountable owner in a service catalog or CMDB.
- Service account creation request approved by an authorized person.
- Workload identity from cloud, orchestration, or CI/CD platforms with defined issuer/audience/subject.
- Binding to code repository, deployment, environment, and approved access scope.
- Verifiable workload certificates or cryptographic assertions under an approved architecture.

For example, `svc-invoice-export` is created by a trusted deployment pipeline for the invoicing service. The organization must verify which service ID the workload maps to, who owns it, whether it is authorized to run in production, and which queue/bucket permissions are approved. Afterwards, IAM/PAM or the workload identity platform issues authentication credentials, preferring short-lived keys or workload federation if supported.

When a service owner leaves the company, **transfer ownership or evaluate decommissioning**. The fact that the original creator had a verified passport does not prove a machine account retains a valid purpose years later.

## 10. Preventing Forgery and Fraud in Proofing

| Scenario | Key Risk | Controls to Consider |
| --- | --- | --- |
| Altered document image | Fake attributes, fake document numbers | Inspect integrity, tampering indicators, and issuing source where possible |
| Genuine document stolen | Submitter is not the document owner | Verify binding to subject, supplemental verification channels |
| Replayed video/photo or deepfake | Bypassing remote face-to-face checks | Anti-replay, image-source control, presentation attack analysis with error-rate evaluation |
| Synthetic identity | Combining plausible facts into a fictitious person | Cross-check independent sources, anomaly detection, risk-based review |
| Data from untrusted issuer/IdP | Accepting unauthorized assertions | Validate issuer, signatures, audience, and trust agreements |
| Duplicate identities | One person with multiple accounts, or merging two people wrongly | Correlate via verified keys, control email/name changes, conflict queues |
| Insider bypassing checks | Provisioning from unverified identities | Separation of duties, exception audit trails, post-hoc audits |
| Leaked scans | PII exposure and heightened impersonation risk | Encryption, access control, retention limits, timely deletion |
| Biometric false results | False rejects or false accepts | Measure error rates across relevant groups/contexts, alternative paths, and controlled review |

**Confidence scores are not absolute proof.** An OCR tool extracting text accurately does not mean a document is genuine; an AI model predicting a valid image does not prove the subject is the owner; passing liveness does not confirm employment eligibility. Organizations must assess accuracy, applicability, and risk-based handling of unclear cases.

### Why Should Biometrics Not Be Hoarded Arbitrarily?

Facial images, biometric templates, and sensitive attributes pose high risk if leaked or misused. When biometric matching is needed, establish processing grounds, legal requirements, accuracy, bias risks, template protection, and retention limits; consider alternatives where necessary. An organization must not automatically retain facial scans permanently simply because they were used during one verification session.

## 11. Result Records and Audit Trails

A proofing record should reflect a **verifiable decision**, rather than forcing every IAM component to view raw document photos directly. The following JSON is an **illustrative business model**, not a normative schema or real personal data:

```json
{
  "proofingRequestId": "proof-8472",
  "identityId": "identity-5831",
  "purpose": "WORKFORCE_ONBOARDING",
  "policyId": "employee-proofing-policy-v3",
  "evidence": [
    {
      "evidenceRef": "vault://evidence/ev-1091",
      "evidenceType": "GOVERNMENT_ID",
      "issuerCategory": "GOVERNMENT_AUTHORITY",
      "validationResult": "VALID",
      "validatedAt": "2026-11-20T08:30:00Z"
    }
  ],
  "subjectBinding": {
    "method": "SUPERVISED_REVIEW",
    "result": "MATCHED",
    "checkedAt": "2026-11-20T08:35:00Z"
  },
  "identityResolution": "EXISTING_IDENTITY_LINKED",
  "decision": "APPROVED",
  "decisionAt": "2026-11-20T08:40:00Z",
  "reviewedByRole": "IDENTITY_PROOFING_REVIEWER",
  "retentionPolicyRef": "proofing-retention-v2"
}
```

Pointers such as `evidenceRef` should point into a protected evidence vault and apply only when the organization genuinely needs to retain them. **Do not emit national ID numbers, passport photos, facial images, or eID tokens into every IAM event, dashboard, or log.** Raw documents may be deleted post-completion per policy while retaining the outcome, inspection trail, and references required for accountability.

A sound decision record may include:

- **Source and context:** document type, issuer/check source, capture method, purpose, and policy version.
- **Outcomes:** validation, subject binding, resolution, approve/reject/pending-review decision, and rationale at permitted detail.
- **Timestamps:** ingestion, inspection, decision, and evidence validity windows if applicable.
- **Accountability:** approving reviewer/role, exception workflow, and correlation ID for investigations.
- **Data protection:** sensitivity classification, storage location, read permissions, deletion deadline, and access logs.

If using hashes or reference numbers to identify a document, evaluate re-identification and duplicate-check risks. Directly hashing small-keyspace document numbers **does not automatically ensure anonymity**; appropriate protection mechanisms must be designed.

## 12. Integration With IdP, SSO, SCIM, and Access Policies

After proofing, IAM typically creates or confirms a canonical identity before issuing credentials and permissions:

```mermaid
flowchart LR
    A["Identity proofing<br/>Evidence verification"] --> B["Identity registry<br/>identityId + trust level"]
    C["HRIS / Contract registry<br/>Relationship and effective date"] --> B
    B --> D["IGA / Policy<br/>Joiner–Mover–Leaver"]
    D --> E["IdP<br/>Credentials, MFA, SSO"]
    D --> F["SCIM / API<br/>Provisioning"]
    E --> G["Applications / APIs"]
    F --> G
    G --> H["Actual permission reconciliation"]
    H --> D
```

- **IdP / SSO:** uses the linked identity to set up authentication factors and login sessions. Proofing does not inherently provide MFA or guarantee every login is valid.
- **SCIM / API:** creates, updates, disables, or deletes accounts depending on app capabilities; requires error handling and reconciliation. A successful provisioning command does not prove every target system reached the desired state.
- **RBAC:** assigns roles grounded in appropriate business sources; an identity document does not contain "admin privileges" merely because it bears a valid signature.
- **ABAC:** uses verified attributes from authoritative sources that remain valid; date of birth may be a verified attribute, whereas `department` or `contractActive` must originate from delegated systems.
- **Auditing:** ties proofing decisions to identity creation/linking events and permission decisions via correlation IDs, while limiting exposure of sensitive documents to those who only need provisioning logs.

For a proofed person, role-change workflows typically update business attributes and permissions without redoing all proofing. However, suspected impersonation, legal attribute updates, or high-risk account recovery may trigger a fresh verification cycle per policy.

## 13. Practical Scenarios: New Employees and External Contractors

### 13.1 New Employee Has Valid Documents Yet HR Record Differs

A candidate has been approved for hire by HR. During onboarding, they provide valid ID documents; the verifier confirms the document is trustworthy and the presenter matches, yet the name in HRIS lacks one component compared to the document. The right procedure is to **hold the request in a reconciliation state**, route to the authoritative unit to amend or confirm the discrepancy, and then link the proper `identityId`.

Never hand-edit HRIS data by copying unverified OCR text, nor create duplicate identities to avoid resolving discrepancies. Once data is verified, IAM completes the link, the IdP sets up login credentials, and IGA grants least-privilege access per role, start date, and approval.

### 13.2 Contractor Has Genuine Documents Yet Contract Ended

A partner engineer arrives requesting internal portal login and presents valid documents. Successful person verification is **not sufficient** to approve access. The contract registry indicates work has concluded and the sponsor has not renewed. The system must deny or await new access approval per workflow, even though the person's legal identity is undisputed.

If the contractor held an account from an earlier phase, the system must audit guest status, permission groups, active tokens, or sessions and revoke them per offboarding. Proofing results may be retained per policy, yet **no residual access may remain** based on still-valid ID documents.

### 13.3 Lost Authenticator Requiring MFA Re-Issuance

An employee reports losing a security key and requests account recovery. Support staff may need an appropriately rigorous identity re-verification workflow, yet **must not merely ask for date of birth or document number** since those details may already be exposed. A combination of trusted registered contact channels and approved proofing procedures can be used, recording the decision trail before replacing old credentials and revoking untrusted factors/sessions per policy.

These three scenarios show the necessity of separating **evidence of who a person is**, **business relationship status**, and **current control over credentials**. These conditions can change at different points across JML.

## 14. Common Mistakes and How to Avoid Them

**Mistake 1 — Treating OCR as identity verification.** OCR only converts images to text. Document validity and matching to the presenter must still be checked.

**Mistake 2 — Storing document scans in every application.** Use a protected evidence vault or reference proofing outcomes and enforce data minimization and explicit retention limits.

**Mistake 3 — Using document numbers as passwords or public identity IDs.** Document numbers can be exposed, change, and constitute sensitive personal data. Use persistent internal identifiers and separate credentials.

**Mistake 4 — Treating liveness pass as complete legal identification.** It supports only one set of anti-presentation controls; evidence validation and proper subject binding are still needed.

**Mistake 5 — Ignoring name spelling differences across documents.** Implement normalization and review workflows, especially for legal name changes and linguistic variations.

**Mistake 6 — Granting permissions from identity documents.** Legal IDs do not establish department, role, access rights, or contracts. IAM must consult authoritative business sources.

**Mistake 7 — Omitting appeals or manual handling.** Automated systems can falsely reject, especially with uncommon documents, poor image quality, or accessibility needs.

**Mistake 8 — Failing to tie proofing to offboarding.** Properly verified people must still have access revoked upon resignation, contract expiry, or relationship termination.

## 15. Design Checklist for an Identity Document Workflow

Before operating proofing for a new identity category, IAM and business teams should agree on:

1. **Scope:** is the subject an employee, contractor, customer, or workload? Which identity claim genuinely needs proving?
2. **Policy:** what are the risk level, proofing requirements, accepted evidence types, approval authorities, and alternative paths?
3. **Collection:** what minimal data is needed, over which channels, with appropriate privacy notice and processing basis?
4. **Evidence checks:** who validates issuer, integrity, validity status, and fraud signals?
5. **Subject binding:** how is the presenter proven to match the document and protected against replay/impersonation per risk?
6. **Identity correlation:** which key links to the IAM record? How are duplicates and mismerges prevented upon document number changes, name changes, or rehires?
7. **Decisions:** how are `APPROVED`, `PENDING_REVIEW`, and `REJECTED` statuses recorded and controlled? Is there an exception path?
8. **Data protection:** are raw images needed or just outcomes? Who can read them, for how long, and under what deletion workflow?
9. **Provisioning:** how do proofing outcomes connect to HRIS, IdP, SSO, SCIM, and RBAC/ABAC without granting excess access?
10. **Lifecycle:** at mover, leaver, or account recovery, which cases require re-proofing and which only require access updates?
11. **Operations:** are there alerts for failed checks, overdue reviews, duplicate identities, orphan accounts, and audit trails?
12. **Auditing:** can you trace which workflow ran, evidence sources, check outcomes, who approved, when the decision occurred, and which accounts resulted?

**Identity documents are evidence to build confidence in an identity, not a permanent access pass.** Good design combines issuer verification, evidence authenticity, proper binding of document to subject, personal data protection, and exception workflows. Proofing outcomes are then used deliberately in the JML model alongside IdP, SSO, SCIM, RBAC/ABAC, and audit reconciliation, helping curb miscreated identities, impersonation, and residual access.
