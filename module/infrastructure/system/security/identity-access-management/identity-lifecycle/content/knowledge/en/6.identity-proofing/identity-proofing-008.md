# Identity Evidence in the Identity Proofing Workflow

**Identity evidence** consists of documents, data, or attestations used to support one or more **identity claims** about an individual: who they are, which identifying attributes they possess, and whether they can be reliably linked to an identity record. In **Identity Proofing**, evidence is not merely collected; its **issuing source, authenticity, validity, and binding to the exact registrant** must also be evaluated.

This lesson belongs to the **Identity proofing** chapter within the **Joiner–Mover–Leaver** IAM identity lifecycle module. At onboarding, evidence builds a trusted foundation before creating accounts and granting access. When changing roles, updating personal info, or returning to work, evidence may require updating or re-verification. Upon departure, verified records help accurately trace and revoke associated accounts, permissions, and credentials.

**Core message:** Possessing a document photo, a corporate email, or a database record is **not enough** to conclude a registrant is a legitimate subject. One must examine **what the evidence proves**, **its source and integrity**, **whether it remains valid**, and **whether the person present is indeed the stated subject**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define *identity evidence* and distinguish identity evidence from self-declared info, accounts, credentials, and access rights.
2. Identify attributes, issuing sources, trust levels, and limits of different types of evidence.
3. Distinguish **identity resolution**, **evidence validation**, and **identity verification** within a proofing workflow.
4. Design evidence evaluation flows for employees, contractors, and remote participants; handle inconsistent data cases.
5. Analyze risks of document forgery, identity theft, deepfake videos, stale data, and mislinked records.
6. Explain how proofing outcomes flow into **IdP, SSO, SCIM, RBAC/ABAC**, grant/revoke workflows, auditing, and personal data protection.

## 2. How Does Identity Evidence Differ From Other IAM Components?

Separate concepts that frequently appear together:

| Concept | Question Answered | Example |
|---|---|---|
| **Identity claim** | What does the registrant assert about themselves? | "I am Nguyễn A"; "I belong to project X" |
| **Identity evidence** | What basis supports that claim? | Passport, national ID card, trusted electronic attestation |
| **Identity proofing** | How confidently can a specific individual be tied to this identity? | Matching evidence to registrant, validating validity |
| **Identity record** | Which subject does the IAM system manage? | `personId=U-2048` with verified status and attributes |
| **Authenticator** | During this login, how does the user prove control of the account? | Passkey, security key, authenticator app |
| **Authorization** | What is the user allowed to do with a resource? | Reading financial reports of an assigned project |

Example: a person supplies valid evidence proving identity, IAM creates record `U-2048`, they enroll a passkey, and then log in via SSO. **Proofing** establishes trust in the human; **authentication** proves control of login factors during a session; **authorization** decides permission to perform operations. No step automatically replaces the others.

A company email can prove someone controls a mailbox at the time of inspection, yet **does not by itself prove real-world identity**. Similarly, an offer letter confirms a business relationship per its issuer, yet may not suffice to verify the exact person appearing before the system.

## 3. What Evidence Can Prove

**Evidence fits a specific verification goal.** A document cannot be judged "strong enough" without knowing which claim needs verification.

| Claim to Evaluate | Usable Sources / Evidence | Additional Checks Required |
|---|---|---|
| Full name and identifying attributes | Document issued by authoritative agency; accepted digital attestation | Authenticity, validity, attributes, and binding to registrant |
| Date of birth or eligibility attributes | Appropriate document or authoritative source confirmation | Need to store full value or only eligibility outcome? |
| Current work relationship | HR/contract record from organizationally recognized source | Are status and effective milestones up to date? |
| Project assignment | Assignment approved by sponsor or project management system | Does approver have authority, and is project active? |
| Link to partner identity | Assertion/attestation from partner IdP or source with established trust | Stable identifier, assurance level, and bilateral trust terms |
| Control over contact channel | Verification code sent properly to a registered channel | Proves channel control only, not personal identity |

Evidence of **personal identity** and evidence of **eligibility for access** are related yet distinct. A passport can support verifying personal identity; it does not prove the person needs production admin rights. Conversely, a sponsor's note permitting project participation proves business need yet does not establish who is using the account.

## 4. Classifying Identity Evidence by Format and Source

No universal evidence list fits every country, industry, and risk level. The categories below aid in analyzing sources and validation approaches.

### 4.1. Physical Documents

Examples: passports, national IDs issued by competent authorities, residency cards, or licenses relevant to the claim under check.

**What to inspect:** issuing authority, authentication features, photo/data, expiration, lost/canceled status if queryable, and proof the presenter is the owner. A photocopy or edited photo can strip away security features inherent to original physical documents.

Never assume all document types across all countries offer identical inspection features or legal weight.

### 4.2. Electronic Evidence and Digital Attestations

Examples: electronic identity data issued through trusted systems; signed digital attestations verifiable for signatures, issuer, audience, timestamps, and revocation status per applicable specs.

**What to inspect:** issuing source, signature/integrity, trust chain, usage policy, freshness, and **binding between the credential and the presenter**. A validly signed attestation does not prove the sender is the owner without appropriate binding or proof-of-possession checks.

### 4.3. Confirmation From Authoritative Sources

Examples: organizational HR records, contractor management systems, contract systems, mandatory training logs, or confirmations provided by competent bodies.

**What to inspect:** who can update that source, whether retrieval is protected, which attributes were verified, last updated time, and linkage to the exact individual.

HR data may be the **canonical source for employment status**, yet is not automatically the strongest evidence for all personal identifying attributes. IAM must specify the **authoritative source per claim type**.

### 4.4. Supporting, Non-Independent Evidence

Emails, phone numbers, social media accounts, staff badges, self-submitted portraits, order IDs, reference letters, and manager confirmations provide context. Evidentiary value depends on issuer, verification method, and spoofing risk.

For instance, clicking a link in an email confirms mailbox control, yet must never be interpreted as "legal identity verified".

## 5. Multi-Dimensional Evaluation of Evidence Quality

Rather than merely labeling "strong/weak", evaluate across these dimensions:

| Dimension | Question to Answer | Risk When Ignored |
|---|---|---|
| **Issuer** | Who created the evidence, and are they trusted for this claim? | Trusting self-declared or spoofed sources |
| **Authenticity** | Was the evidence truly issued by that source? | Fake documents/attestations |
| **Integrity** | Was content altered accidentally or without authorization? | Tampered names, photos, birth dates |
| **Validity** | Is the evidence unexpired, unrevoked, active, and unreplaced? | Accepting expired or canceled documents |
| **Relevance** | Does the evidence support the exact claim being verified? | Using a contract instead of verifying personal identity |
| **Subject binding** | Is there reliable basis that the proofing participant is the subject in the evidence? | Using someone else's genuine document |
| **Freshness** | Have attributes changed since issuance/check? | Relying on outdated names, statuses, or contracts |
| **Source independence** | Are two pieces of evidence genuinely independent or copied from one root? | Counting two copies as "two independent verifications" |
| **Auditability** | Can we tell who checked, when, how, and with what outcome? | Inability to explain proofing decisions |

**Example:** a passport image has a valid-looking layout yet has not been validated against a source or proper security features. Even if the document is real, the image submitter may not be its owner. Thus, **authenticity**, **validity**, and **binding** are distinct questions.

Acceptable evidence levels must rely on **risk level, applicable regulations, verifiability, and required service assurance**. Never enforce a rigid universal hierarchy across all document types for every situation.

## 6. Three Frequently Involved Activities: Resolution, Validation, and Verification

A proofing process typically entails three conceptual activities:

1. **Identity resolution:** Gathering sufficient attributes to distinguish the registrant from other records and spot potential duplicates or mislinks. This is not mere string matching on full names.
2. **Evidence validation:** Checking whether the evidence is relevant, authentic, intact, and currently valid using trustworthy methods.
3. **Identity verification:** Determining that the person participating in the workflow is the subject tied to the validated evidence.

~~~mermaid
flowchart TD
    A["Registrant provides claims<br/>and suitable evidence"] --> B["Resolution<br/>Distinguish or link record"]
    B --> C["Validation<br/>Issuer, authenticity,<br/>integrity, validity"]
    C --> D["Verification<br/>Bind registrant<br/>to evidence"]
    D --> E{"Meets assurance level<br/>and policy?"}
    E -->|Yes| F["Record proofing outcome<br/>and stable identifier"]
    E -->|Missing or inconsistent| G["Supplement evidence<br/>or manual review"]
    E -->|Invalid| H["Reject / pause<br/>per workflow"]
    G --> C
    F --> I["IAM: identity state<br/>and onboarding conditions"]
~~~

This diagram is a **learning model**, not prescribing a rigid sequence across every system. In practice, steps may repeat or run interactively; outputs must be detailed enough to know which conditions passed.

### 6.1. Identity Resolution Example

Two profiles named Nguyễn Minh Anh do not necessarily represent one person. Conversely, one person can change names, omit diacritics, swap emails, or hold a reissued ID. Naive matching by **full name + email** causes both duplicates and wrong merges.

The solution uses permitted identifiers/attributes, authoritative sources, link histories, and exception-resolution workflows. When certainty is lacking, **route to inspection** instead of auto-merging two profiles because they "look similar".

### 6.2. Evidence Validation Example

A cryptographically signed digital credential can be verified with the issuer's trusted public key, yet issuance time, audience, usage scope, and status mechanisms (if any) must also be checked. A physical document may need anti-counterfeit checks paired with appropriate source lookups.

**A valid signature proves provenance and integrity properties under a trust model**, rather than replacing full verification and authorization decisions.

### 6.3. Owner Verification Example

An individual presents someone else's genuine document. Validation may conclude the document is real, yet verification must establish grounds confirming the participant is the stated subject. Methods may include in-person checks, controlled matching, or other policy-accepted approaches; each carries error rates, limits, and privacy obligations.

## 7. Remote Identity Evidence Evaluation Workflow

Remote proofing reduces in-person requirements while amplifying challenges around **content forgery, source spoofing, intermediaries, and remote subject matching**. Illustrative workflow:

1. **Define purpose and risk:** Do we need to prove personal identity, contract eligibility, or both? What access will the service grant?
2. **Notify required data:** Explain required attributes, purpose, retention, and support channels per policy.
3. **Collect evidence via protected channels:** Request only appropriate document/data types; avoid sending ID photos over unapproved chat or email.
4. **Check source, authenticity, validity:** Apply verifiable methods; never treat a successful file upload as validation.
5. **Bind person to evidence:** Use risk-appropriate controls, including presence/liveness checks if needed and permitted; ensure fallback handling for automated verification failures.
6. **Reconcile identity and existing records:** Detect duplicates, name changes, attribute mismatches, or previously disabled records.
7. **Decide and log trail:** Record outcome, source/trust level, method, timestamp, exceptions, and manual review decisions; avoid storing excessive raw evidence copies.
8. **Transition to IAM only when conditions pass:** Tie the stably identified profile to HR/sponsor sources before applying account creation and provisioning policies.

Never treat facial recognition or liveness checks as absolute proof. Such systems face risks of **error rates, forged/edited imagery or video, poor camera conditions, and disparate impact across user groups**. Evaluate real-world effectiveness, privacy, and provide appropriate alternative verification paths.

## 8. Joiner Examples: New Employees and Contractors

### 8.1. New Employees

A candidate accepts a job offer and gets an HR record created. IAM needs two related conclusions:

- **Identity:** Has the person activating the account been reliably bound to the individual in the HR record?
- **Eligibility for access:** Is the record approved, is employment effective, and which position/department determines baseline permissions?

Sending an activation email solely to a self-declared address without proper binding can hand the account to whoever controls the wrong mailbox. Post-proofing, IAM creates a stable ID and advances to IdP, MFA/SSO setup, and application provisioning.

### 8.2. Contractors From Partner Organizations

A vendor emails a roster of specialists joining a three-month project. **That roster may serve as evidence of proposed assignment, yet is not necessarily sufficient evidence to verify each individual's personal identity.** IAM must establish roster provenance, internal sponsor, contract duration, individual identity proofing rigor, and login mechanism.

If federating with a partner IdP, the enterprise must evaluate the **trust level of the partner's proofing process**, shared attributes, and responsibility to block access when contracts end. Access in internal apps must still stay scoped to project and effective dates.

### 8.3. When Proofing and Job Access Separate

Someone passes identity verification yet their contract is not yet effective. The system may store proofing outcomes per policy, yet **must not automatically open app access**. Conversely, a manager confirming project need is insufficient to skip verifying the account recipient is the right individual.

## 9. Evidence in Mover, Rejoiner, and Leaver Events

Identity evidence does not appear solely on day one.

| Event | Evidence / Attributes of Concern | Corresponding IAM Decision |
|---|---|---|
| **Mover: department transfer** | Transfer decision from authoritative source | Recompute RBAC/ABAC, grant new and revoke old permissions |
| **Valid name change** | Updated info verified per policy | Update attributes, preserve stable identity link and audit history |
| **Changing login methods** | Account control check and potential identity re-verification | Recover/enroll authenticator for the right person |
| **Rejoiner: returning worker** | New relationship, old status, and identity-linking evidence if needed | Re-assess trust level; avoid blindly restoring all prior permissions |
| **Contractor renewal or project switch** | New engagement and sponsor approval | Conditional renewal; revoke ungrounded permissions |
| **Leaver: departing organization** | Contract/work termination event from authoritative source | Disable or revoke permissions, accounts, sessions/tokens per policy |

**Movers do not always need full re-proofing**. If only the department changes while verified data and the stable ID remain trustworthy, checking **work-relationship evidence and new task scope** may suffice. Conversely, suspicious edits, duplicate profiles, suspected account compromise, or sensitive privilege recovery may demand enhanced checks.

**Leavers** typically rely on termination events/status from business sources, without needing the departing worker to re-present IDs. What matters is revoking the **right identity and every attached account**, with application readbacks to curb residual access.

## 10. Connecting Proofing With IdP, SSO, SCIM, and RBAC/ABAC

An IAM design can be represented as follows:

~~~mermaid
flowchart LR
    E["Identity evidence<br/>Source + attributes + validity"] --> P["Identity proofing<br/>Resolution/Validation/Verification"]
    P --> R["Identity record<br/>Stable ID + proofing result"]
    H["HR / Contract source<br/>JML status"] --> R
    R --> I["IAM Lifecycle<br/>Desired entitlements"]
    I --> D["IdP / SSO<br/>AuthN, groups, attributes"]
    I --> S["SCIM/API<br/>Create/update/revoke accounts"]
    D --> A["Target applications<br/>RBAC/ABAC and access checks"]
    S --> A
    A --> Q["Audit and reconciliation<br/>Actual access"]
    Q --> I
~~~

Clear separation of responsibilities is needed:

- **Proofing:** Establishes and maintains trust in user identity; does not pre-grant all access.
- **IdP / SSO:** Authenticates and passes necessary info to trusted apps; emits only permitted attributes.
- **SCIM or other APIs:** Syncs identities/accounts/groups with applications; must monitor errors and actual state.
- **RBAC / ABAC:** Determines permissions by roles, attributes, resources, and context. For instance, `employmentStatus=active` and `projectId` affect permissions yet cannot prove personal identity without a trusted source.
- **Auditing and reconciliation:** Logs who was verified, how, which policies applied, and whether app access updated/revoked properly.

### Do Not Broadcast All Evidence Data to Every System

The timekeeping app may need employee ID and employment status; the reporting app may only need roles and data scope. **Never push ID photos or sensitive identifying details into SSO tokens, SCIM payloads, or app profiles by default** if the app has no need to process them.

Prefer delivering **minimal attributes or verified outcomes**, backed by policy-compliant transport and storage protections.

## 11. Handling Inconsistent Evidence and Exception Decisions

A sound workflow defines when to **proceed**, when to **supplement evidence or run manual review**, and when to **pause/reject**.

| Situation | What to Determine | Reasonable Action |
|---|---|---|
| Name differs between record and ID due to name change | Is valid change evidence available? | Link identity history, avoid creating duplicates |
| Unaccented vs. accented names do not match exactly | Transliteration/diacritic difference or another person? | Apply controlled normalization rules; do not auto-merge profiles |
| Expired ID document | Do policy/sources allow another evidence type? | Collect accepted evidence; never alter expiry dates |
| Photo/file shows signs of editing | Can source and integrity be verified? | Pause, escalate to independent verification |
| Two records share attributes | Same person or colliding name/ID? | Manual check under anti-mismerge workflow |
| Identity evidence passes yet HR has not confirmed hire | Is work relationship effective? | Retain proofing result if permitted; defer work access |
| Manager demands skipping proofing due to urgency | Does an approved exception path exist with acceptable risk? | Apply formal exception policy or deny, keeping audit trail |
| Unable to pass automated checks due to accessibility | Is an equivalent-assurance alternative available? | Route to safe support workflow, avoiding discrimination |

**Never fabricate data "to force a match"** or overwrite authoritative source attributes to bypass checks. Discrepancies can signal fraud, stale data, or completely legitimate events; decisions need evidence and logging.

## 12. Risks to Identity Evidence

| Threat | Example | Mitigating Controls |
|---|---|---|
| **Document forgery** | Altered document photos | Check features, issuer, and integrity as feasible |
| **Using someone else's real ID** | Registrant submits stolen ID | Verification binding the exact person to the evidence |
| **Synthetic identity** | Combining real and fake info into a fictitious profile | Resolution, independent source checks, anomaly detection |
| **Deepfake or presentation attack** | Fabricated video/photos to pass remote checks | Risk evaluation, presentation controls, monitoring, human exception handling |
| **Post-proofing account takeover** | Attacker captures authenticator control | Phishing-resistant MFA where suitable, secure enrollment/recovery, anomaly detection |
| **Attacking source data** | Attacker edits HR/VMS records | Update access control, change approvals, logs, reconciliation |
| **Profile mislinking** | Two namesakes merged together | Stable identifiers, resolution rules, and review |
| **Identity data leakage** | Storing ID images in broadly shared folders | Minimize collection, encrypt, restrict access, retention limits, secure deletion |
| **Using stale outcomes** | Treating old proofing as valid after suspect events | Event/risk-triggered re-checking rules |
| **Syncing wrong access post-proofing** | Right identity but wrong app groups granted | Separate proofing from authorization; reconcile RBAC/ABAC |

**Strong evidence does not eliminate downstream risks.** A real individual can still be assigned wrong roles, have their account hijacked post-proofing, or retain unrevoked access when contracts end. Hence, proofing is an **entry condition of a control chain**, not a permanent security guarantee.

## 13. Privacy Protection and Evidence Storage

Identity evidence often holds sensitive data: portraits, document numbers, dates of birth, addresses, or biometrics. Governance must observe **clear purpose, data minimization, restricted access, and compliant retention limits**.

### 13.1. Collect Only What Is Needed

If a service only needs confirmation that someone passed a defined proofing level, evaluate storing **verification outcomes and essential metadata** instead of copying full ID documents across systems.

### 13.2. Protecting Data Throughout Its Lifecycle

- Use approved collection/storage channels; never ask users to send IDs via personal chat or unprotected email.
- Limit who can view raw images/evidence; log verifier access.
- Encrypt sensitive data in transit and at rest per architecture.
- Manage keys, backups, deletion, or anonymization per retention schedules and legal mandates.
- Keep sensitive identifying details out of app logs, URLs, tokens, or error messages unless necessary.
- Separate data for **decision auditing** from raw evidence copies; each follows distinct retention rules.

### 13.3. Biometrics Require Dedicated Evaluation

If facial images or biometric templates bind a person to evidence, assess lawful processing basis, necessity, accuracy, group bias impacts, template protection, alternative methods, and failure-resolution workflows. **Biometrics are not infallible proof and must never be used beyond authorized purposes.**

## 14. Minimal Data Model for Proofing Outcomes

Systems can separate **evidence-processing results** from raw artifacts. The JSON below is an *illustrative* model, not a mandatory standard schema or advice to store all attributes:

~~~json
{
  "personId": "U-2048",
  "proofing": {
    "decision": "VERIFIED",
    "verifiedAt": "2026-03-10T09:15:00Z",
    "method": "REMOTE_VERIFICATION",
    "evidenceMetadata": [
      {
        "category": "GOVERNMENT_ISSUED_ID",
        "issuerChecked": true,
        "authenticityChecked": true,
        "validityChecked": true,
        "subjectBindingChecked": true
      }
    ],
    "reviewRequiredOn": [
      "SUSPECTED_ACCOUNT_TAKEOVER",
      "MATERIAL_IDENTITY_ATTRIBUTE_CHANGE"
    ]
  },
  "engagement": {
    "type": "CONTRACTOR",
    "status": "ACTIVE",
    "sponsorId": "S-1007"
  }
}
~~~

Values above illustrate **how to separate proofing outcomes from engagement status**. A `VERIFIED` state does not convey assurance level, source scope, or validity duration without metadata/policy. Real deployments require policy versioning, audit evidence, and proper read access controls.

Never place real document data, sensitive identifiers, or biometrics in public examples or test fixtures.

## 15. Capstone Scenario: Provisioning a Project Contractor Account

**Context:** A consultant named Linh joins a data analytics project for eight weeks. An internal sponsor approves read access to a scoped dashboard. The vendor sends an email containing full name, an ID card photo, and contract details.

**Question 1 – What evidence is present?**  
The ID photo is potential evidence for personal identity yet needs source, validity, and binding checks to Linh. The vendor email is supporting info; the contract provides business justification for project/duration once verified from an authoritative source. Not everything in the email can be assumed verified.

**Question 2 – When can an account be created?**  
Once proofing requests and business sources pass policy requirements. The account may be pre-staged in an inactive state if needed, yet access opens only at the permitted milestone after applicable prerequisites are satisfied.

**Question 3 – How do IdP and SCIM help?**  
IdP/SSO supports login, authentication, and trusted attributes; SCIM or APIs sync accounts/groups to applications. Neither **replaces validation/verification of identity evidence**. Applications must still restrict dashboards by role, project, data scope, and duration.

**Question 4 – What if Linh switches projects after four weeks?**  
Personal proofing info may remain valid if no re-check trigger occurs; however, IAM must update engagement, sponsor, and RBAC/ABAC to revoke old project access and grant only justified new project rights.

**Question 5 – When eight weeks end?**  
The contract source emits a Leaver event; IAM revokes permissions, accounts/groups, sessions/tokens, and shared access per policy. Reconcile target apps to prevent residual access. Evidence/data retained for audit stays protected under a separate retention schedule.

### Self-Check Exercises

1. A document has a valid digital signature yet has been revoked: which evidence property failed?
2. Two profiles share a full name yet differ in birth dates: can they be auto-merged solely because they share an email?
3. An employee logs in via passkey successfully: does this prove all personal identity attributes were checked?
4. A contractor renews a contract: must ID documents be re-verified in every instance, or should triggers/risk and policy be evaluated?
5. Why should an application not receive full ID document photos simply to check `projectId` and `role`?

**Answer hints:** (1) Validity/status; (2) No, justified resolution is needed; (3) No, authentication and proofing are distinct; (4) Depends on conditions—usually engagement, duration, and permissions are re-evaluated, with personal re-proofing only when required; (5) Data minimization and separation of duties.

## 16. Implementation Checklist and Key Takeaways

For a workflow using identity evidence to establish IAM identities, check:

- [ ] Are the **claims and purpose** to prove defined without demanding excess evidence?
- [ ] Do evidence types and **issuing sources** fit the claim and risk level?
- [ ] Are **authenticity, integrity, validity, and freshness** checked via appropriate mechanisms?
- [ ] Is there a way to **bind the presenter to the evidence**, rather than merely checking a file?
- [ ] Are duplicate profiles and name/attribute discrepancies checked, with a manual review path?
- [ ] Do proofing statuses/outcomes carry **source, timestamp, method, and decision** for auditing?
- [ ] Are document/biometric data **minimized, access-controlled, and retention-managed**?
- [ ] Is verified identity separated from **employment conditions, access policies, and authenticators**?
- [ ] Are permissions from **IdP/SSO/SCIM/RBAC/ABAC** verified at actual target systems?
- [ ] Do **Joiner–Mover–Leaver, rejoiner, and recovery** events have rules for updates or re-checks when appropriate?
- [ ] Upon departure, can the system locate every account/session/token tied to the **right subject** and eliminate residual access?

**Key takeaway:** *Identity evidence* is the foundation for bringing the **right person** into the identity lifecycle, yet must be evaluated on **source, authenticity, validity, relevance, and binding to the individual**. Trustworthy proofing outcomes help IAM link the right accounts and work records, enabling more accurate **Joiner–Mover–Leaver, IdP/SSO/SCIM, RBAC/ABAC, auditing, and access revocation** across the full lifecycle.
