# Identity Proofing in the IAM Lifecycle

**Identity proofing** is the process of collecting, validating, and cross-checking evidence to establish a level of confidence that a person is genuinely linked to the identity they claim. In enterprise environments, the workflow may start from a hiring record, a partner contract, or an account provisioning request, and conclude with a recorded outcome that the identity management system uses to decide subsequent enrollment and authorization steps.

This lesson belongs to the **Identity proofing** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The focus is on verifying an identity to a trustworthy level before creating accounts and granting permissions, while maintaining trust when subjects change roles or leave the organization under the **Joiner–Mover–Leaver (JML)** model. Verification outcomes directly relate to the Identity Provider (**IdP**), Single Sign-On (**SSO**), provisioning via **SCIM**, **RBAC/ABAC** access control, service identities, auditing, and preventing residual access.

Suppose someone claims to be a new employee in the Finance department and requests access to the payment system. Possessing an email address or knowing a password does not prove they are a hired employee. The organization must verify the right person, right record, and right approval source before activating the account and granting sensitive privileges. However, **successful identity proofing does not automatically mean the person is granted all permissions**.

## 1. Distinguishing Identity Proofing from Login and Authorization

| Concept | Question to Answer | Example | Typical Output |
| --- | --- | --- | --- |
| **Identification** | Who does the registrant claim to be? | Entering full name, candidate ID, work email. | A claim requiring verification. |
| **Identity resolution** | Which subject within the organization's scope does this record describe, and does it duplicate an existing profile? | Matching the candidate record against HR IDs and existing identities. | An identified subject ID/profile. |
| **Identity proofing** | Are the evidence and cross-checks sufficient to trust that the registrant is linked to that identity? | Checking evidence, contacting authoritative sources, verifying the real person via appropriate methods. | Proofing result with assurance level, timestamp, source, and exceptions. |
| **Authentication** | Does the currently accessing subject control a registered authenticator? | Logging in with a passkey, MFA, or security key. | An authentication session/assertion. |
| **Authorization** | Is the subject allowed to perform a specific action on this resource? | An employee viewing only records belonging to their assigned unit. | An allow or deny decision. |

The distinction has practical significance:

- **Proofing** typically occurs when establishing an identity, when a risk event occurs, or when a higher trust level is needed.
- **Authentication** occurs at login, session initiation, or operations requiring re-authentication.
- **Authorization** is evaluated upon resource access; it can change even when the identity remains verified and the user continues logging in normally.

**Example:** Hòa has been verified and given an employee account. Hòa logs in via SSO successfully using a security key. The payroll management API must still deny access if Hòa tries to view salaries outside job scope. Proofing, authentication, and authorization are three separate decisions.

> **Key takeaway:** Identity proofing is not merely "reading ID documents", and a successful login is not proof that the initial identification process was accurate.

## 2. Objectives, Subjects, and Verification Scope

No single evidence workflow fits every identity type. Organizations must define the **subject**, **purpose**, **risk level**, and **authoritative sources**.

| Subject Group | Proofing or Source Verification Goal | Typical Risks |
| --- | --- | --- |
| Regular employees | Bind the hired person to the HR record and the right IAM identifier. | Imposter claiming to be a new hire, duplicate profiles, premature access before start date. |
| Contractors / partners | Verify the individual authorized by the sponsoring unit to work and contract duration. | Access persisting past contract expiry, sponsor changes. |
| Customer users | Verify in proportion to the service, transaction value, and specific legal requirements. | Account fraud, fake profiles, account takeover. |
| Highly privileged staff | Verify with sufficient trust to enroll authenticators and grant sensitive access. | Helpdesk impersonation, administrative privilege takeover. |
| Service accounts / workloads | Validate request source and workload ownership before issuing technical identities. | Registering rogue workloads, misassigning trust policies, or issuing overly broad keys. |

For **service accounts** or device identities, human-style "identity proofing" does not apply verbatim. The equivalent process is **verifying workload/device provenance, ownership, and registration attestation** before issuing credentials. Identity documents should not be demanded of an automated program.

A sound proofing outcome typically helps answer:

1. Which subject was verified, under which stable identifier?
2. Which facts were checked, and from which trusted sources?
3. Which person or unit was authorized to propose, confirm, or approve?
4. What is the degree of certainty and what limitations remain?
5. From when is the outcome effective, and does it require re-checking?
6. Does the process introduce profile drift or leak personal data?

"Submitted a document photo" should never be treated as equivalent to "verified". Having an image file proves only that the system **received data**, not the validity of the document, the identity of the sender, or the binding to the claimed identity.

## 3. End-to-End Identity Proofing Workflow

A controlled proofing flow should separate the following steps:

1. **Request initiation:** HR, recruiting system, sponsoring unit, or business flow creates a registration event; defines purpose, subject type, and required assurance level.
2. **Identity resolution:** check internal identifiers and existing profiles, preventing creating two accounts for the same person or merging two different people.
3. **Minimal collection:** collect only the data/evidence needed for the use case, communicating purpose and handling per policy.
4. **Validation — verifying evidence validity:** check format, expiration, integrity, issuing source, and signs of tampering or forgery where applicable.
5. **Verification — verifying binding to the subject:** confirm that the person executing the flow correlates to the evidence/record, e.g., in-person checks, authorized matching, or confirmation from an authoritative source.
6. **Anomaly detection:** spot duplicate registrations, inconsistent sources, fraudulent behavior, or risk signals; route to review if needed.
7. **Decision:** `VERIFIED`, `REJECTED`, or `MANUAL_REVIEW` accompanied by confidence level, rationale, and history.
8. **Binding to IAM identity:** link the outcome to a stable ID; only after prerequisites are satisfied are authenticators enrolled, the IdP identity activated, and provisioning initiated.
9. **Audit trail storage:** record the confirming person/source, applied policy, timestamp, and result while minimizing retention of raw sensitive data.
10. **Re-evaluation on triggers:** upon high-risk account recovery, fraud detection, data conflicts, or privileged access escalation.

~~~mermaid
flowchart TD
    A["Registration source / HR / sponsor"] --> B["Identity resolution and duplicate check"]
    B --> C["Collect minimal evidence"]
    C --> D["Validate evidence validity"]
    D --> E["Verify binding to subject"]
    E --> F{"Meets proofing policy?"}
    F -->|Yes| G["VERIFIED + trust level + audit"]
    F -->|Unclear| H["MANUAL_REVIEW / additional evidence"]
    F -->|No| I["REJECTED / fraud handling"]
    H --> F
    G --> J["Bind ID and enroll authenticator"]
    J --> K["Conditional IdP / SCIM provisioning"]
    K --> L["RBAC/ABAC: grant approved permissions"]
~~~

**Important:** never use `MANUAL_REVIEW` as a rubber stamp when the system is overloaded. Cases lacking sufficient evidence must keep proofing-dependent permissions ungranted, or grant strictly limited access under an approved exception policy.

## 4. Identity Evidence and Authoritative Sources

**Identity evidence** can be documents, data from official sources, controlled accounts, or direct confirmation. Trustworthiness depends not only on document appearance but also on **source, collection method, verification method, and ability to prove binding to the registrant**.

| Evidence / Source | What Can It Help Verify? | What Can It Not Prove Alone? |
| --- | --- | --- |
| HRIS record confirmed by recruiting process | Employment relationship, effective date, unit, employee ID. | That the person currently holding the registration device is the person in the record. |
| Qualifying identification document | Attributes recorded by the issuing agency/unit. | That the document is not forged, stolen, or that the sender is the rightful owner. |
| In-person verification by authorized staff | Relationship between the person present and the evidence per procedure. | Does not automatically guarantee the quality of upstream source data. |
| Controlled email / phone account | Control of a communication channel at the time of check. | Legal identity, job title, or company permissions. |
| Confirmation by contractor sponsoring unit | Individual assigned a task / recognized by sponsor. | Absolute accuracy of all personal attributes or an indefinite contract. |
| Previously linked trusted identity system | May reuse certain assertions within allowed scope and conditions. | Equivalent assurance level for a new requirement when the source lacks needed metadata. |

**Source quality** and **data freshness** matter as much as evidence type. For instance, a staff roster exported six months ago may be stale. An `@company.example` email shows only that the sender currently controls that mailbox or channel, not current employment status.

### Identity Resolution Is Not Simple Name Matching

Personal names can collide, change legally, contain diacritics, or be entered in different orders. Emails can change or be recycled. Therefore, a **stable internal identifier** linked to HR/sponsor sources and a controlled deduplication workflow are required.

Fuzzy searches by name, birth date, or email serve only to **flag candidates for review**; two identities must not be auto-merged if doing so risks misgranting permissions. Merge/split decisions require evidence, approval, and logging, because a wrong merge can expose one person's records and permissions to another.

## 5. In-Person, Remote, and Existing-Process Verification

### In-Person Verification

An authorized person inspects evidence and compares it with the individual present. This method can catch indicators automated systems miss, yet it remains exposed to fake documents, undertrained verifiers, inconsistent procedures, or insider collusion. Clear responsibilities, reference checklists, and escalation mechanisms are required.

### Remote Verification

The registrant submits data via app/web and may complete additional video or policy-defined verification steps. Risks include edited photos/documents, video replay, AI-synthesized spoofing, compromised registrant devices, and registration flow hijacking.

A system may deploy replay detection, **liveness** checks, document matching, and attempt limits. **No single technique guarantees immunity against all spoofing.** Error rates, emerging attacks, and fallback channels when automated methods fail must be evaluated.

### Reusing Verified Results

Not every role change or application addition requires re-collecting ID documents. When reusing existing evidence/results, verify:

- From which source and at what time the identity was verified.
- Whether the trust level satisfies the requirements of the new resource.
- Whether any change event has invalidated the previous trust.
- Whether regulations and organizational policies permit reuse, transfer, or accepting third-party assertions.

**Reproofing** should be risk-triggered, not a mechanical requirement for every Mover event.

## 6. Identity Assurance Levels and Avoiding Confusion

To design policy, separate at least three dimensions of trust:

| Dimension | Meaning | Illustrative Scenario |
| --- | --- | --- |
| **Identity Assurance Level (IAL)** | Assurance level of the identity establishment/binding process. | A new hire verified via an approved workflow. |
| **Authentication Assurance Level (AAL)** | Assurance level of the user's authentication method and session. | Logging in using a phishing-resistant method per policy. |
| **Federation Assurance Level (FAL)** | Assurance level when exchanging authentication/identity results across trusted parties. | An application receiving an assertion over a federation relationship. |

IAL, AAL, and FAL are common concepts in identity assurance frameworks such as **NIST SP 800-63**. When applying a specific standard edition, verify the formal definitions and requirements of that edition. Never assume that "MFA is enabled" means identity proofing is high, or that having SSO provides sufficient assurance for all access types.

For example:

- An account created via self-registered email may use strong MFA, yet its **initial identity provenance** remains low assurance.
- An employee who completed full proofing but logs in with a leaked password has an untrustworthy **session authentication**.
- Two systems with equivalent authentication levels but different federation setups still require separate assertion and trust validation policies.

**Proofing outcomes are inputs to access control, not authorization decisions themselves.** A finance application must still evaluate roles, task permissions, resource attributes, and approvals.

## 7. Connecting Identity Proofing with IdP, SSO, SCIM, and RBAC/ABAC

An IAM architecture can divide responsibilities as follows:

~~~mermaid
flowchart LR
    HR["HRIS / HR source"] --> WF["Proofing + approval workflow"]
    SP["Contractor sponsor"] --> WF
    WF --> REG["Identity registry: stable ID & status"]
    REG --> IDP["IdP: account creation, authenticators, SSO"]
    REG --> IGA["IGA: roles, entitlements, reviews"]
    IDP --> APP["Applications / APIs"]
    IGA --> PROV["SCIM / provisioning connectors"]
    PROV --> APP
    APP --> PDP["RBAC/ABAC + resource checks"]
    WF --> AUDIT["Audit: evidence, decisions"]
    IDP --> AUDIT
    IGA --> AUDIT
~~~

Specifically:

- **HRIS / business sources:** provide employment status, contracts, effective dates, and authoritative attributes.
- **Proofing workflow:** checks evidence and accurate person binding; stores decisions alongside usable assurance levels.
- **Identity registry:** manages stable IDs, resolves duplicates, and links internal identities across systems.
- **IdP / SSO:** enrolls authenticators, authenticates per session, and issues protocol-compliant assertions/tokens.
- **IGA:** governs approvals, roles, exception permissions, reviews, and revocation on role changes.
- **SCIM:** syncs accounts and groups to supporting applications; **SCIM does not replace inspecting documents or real people**.
- **Applications / APIs:** enforce resource-level permission decisions. A proofed and logged-in account can still be denied access.

### Do Not Grant Access From a Contextless Boolean

A standalone `verified: true` flag does not explain who verified it, under which policy, or under what conditions it remains valid. A better outcome includes structured metadata: source, applicable assurance level, timestamp, policy version, and validity status.

In particular, **proofing status**, **employment status**, **account status**, and **entitlement status** must be managed independently. An employee may have verified their identity before their start date arrives; applications must not activate access simply because `proofing=VERIFIED`.

## 8. Joiner: Verify Before Provisioning Accounts and Access

For a **Joiner** event, the goal is to create exactly one auditable relationship between the hired person and the IAM identity used for work.

Example: Bình is hired into the Finance team, starting December 1.

1. An approved HR source creates a record with a stable **employee ID** and effective start date.
2. The responsible team checks evidence per policy and verifies that Bình properly binds to that record.
3. The registry cross-checks existing records to avoid duplicate identities; if names match but IDs and evidence differ, they must not be auto-merged.
4. Once proofing completes, the IdP may pre-create the account in an access-disabled state, depending on workflow.
5. Baseline role permissions are activated only when the **effective date is reached**, appropriate approvals exist, and other security conditions are met.
6. Bình enrolls an authentication method (such as a passkey or security key) via a hijack-resistant enrollment flow.
7. IGA/SCIM syncs the account and entitlements to needed applications; target systems confirm provisioning status.
8. Reconcile across HR, registry, IdP, and applications to ensure no redundant accounts or premature access exist.

### Access Granting Conditions Should Be Clearly Separated

~~~text
eligibleForProvisioning =
    identityProofing == VERIFIED
    AND employmentStatus == ACTIVE
    AND effectiveDateReached
    AND sponsorOrManagerApproval == APPROVED

canPerformSensitiveAction =
    authenticatedSession
    AND currentEntitlementAllowsAction
    AND resourceAndContextPolicyAllows
~~~

This is an illustrative logic model; exact conditions depend on account type and policy. In some workflows, IdP accounts can be created prior to the start date to prepare devices, but **early account creation does not mean early login or data access**.

## 9. Mover and Leaver: When Is Re-Verification Needed?

In **Mover**, the subject remains the same person, while title, department, and permission scope change. In **Leaver**, the organizational relationship ends. Neither inherently requires re-collecting ID documents, yet they carry distinct governance needs.

| Event | Handling Proofed Identity | Handling Access and Authenticators | Residual Risks to Check |
| --- | --- | --- | --- |
| **Routine internal Mover** | Retain ID and still-trusted proofing result; re-check if anomaly signals appear. | Remove old roles, grant new roles per approval; consider step-up authentication for sensitive actions. | Old department permissions, shared data, and stale sessions/caches holding prior rights. |
| **Mover into privileged/high-risk role** | Assess whether supplemental or higher-assurance evidence is required by policy. | Separate approval, phishing-resistant MFA, time-bound privileged access, separation of duties. | Overlap of old/new permissions and privilege accumulation. |
| **Leaver** | May retain verification history for audit per retention schedule; do not turn old results into ongoing work access. | Lock IdP, revoke sessions/refresh tokens, SCIM deprovision, strip entitlements and local access. | Unsynced apps, stale sessions, API tokens, shared drives, and legacy system accounts. |
| **Rehire** | Match against prior record, inspect changes, and re-proof per risk/policy. | Grant access per new role; do not restore old rights verbatim. | Email reuse, wrong account linking, and leftover privileges from prior tenure. |

**Mover example:** Lan transfers from Customer Support to Accounting. The identity and employee record stay linked to the same ID, yet customer-data read access may have to be stripped and invoice processing granted only upon approval. Only if evidence was found to have been tampered with or impersonation is suspected is targeted re-verification triggered.

**Leaver example:** Removing roles in the IdP does not guarantee sessions in all applications have expired. IAM must track actual state at target applications, including local accounts and tokens outside the SSO channel. **An accurate identity proofing outcome cannot compensate for incomplete deprovisioning.**

## 10. Exception Handling and Account Recovery

One practical attack vector is **impersonating a user to request authenticator resets or account recovery**. If recovery procedures are weaker than initial registration, attackers can take over accounts even when daily login methods are very strong.

Cases often requiring special handling:

- A new hire lacking complete evidence at registration time.
- A remote contractor unable to appear in person.
- Legally changed names, photos, or profile data.
- Damaged evidence or verification source outage.
- A user losing a phone, passkey, or security key.
- An administrator suspected of account compromise.

Exception workflows should log **reason, temporary access (if any), expiration, approver, access limits, and re-evaluation milestone**. Never use exceptions as a shortcut to grant full access without verification.

### Controlled Recovery

When a user loses an authenticator:

1. Receive the request over a controlled channel tied to the stable identity ID.
2. Re-verify the requester using a method or evidence set **meeting recovery policy**, not relying solely on guessable public data.
3. Check anomaly signals (device change, rapid repeated requests, sensitive timing, privileged accounts).
4. Escalate approval to an independent team or raise inspection rigor if needed.
5. Revoke at-risk authenticators or sessions; enroll the new authenticator via a trusted flow.
6. Send appropriate security notifications, log events, and monitor post-recovery access.

Do not ask users to send passwords or OTP codes via email/chat to "prove identity". Helpdesk procedures must resist social engineering; merely "knowing a manager's name or employee number" is insufficient to pass verification.

## 11. Threats to Identity Proofing

| Threat | Possible Mechanism | Appropriate Controls |
| --- | --- | --- |
| **Evidence forgery** | Using altered documents or fake identities. | Check issuer reliability, integrity, review workflows, and combine evidence when needed. |
| **Synthetic identity** | Combining real and fake attributes into a plausible-looking profile. | Anomaly detection, authoritative sources, and data relationship checks. |
| **Impersonation** | Using someone else's ID documents or leaked data. | Verify binding between registrant and evidence, anti-replay/anti-spoofing. |
| **Deepfake or presentation attack** | Using synthesized photos/videos/audio to pass remote checks. | Remote risk assessment, appropriate liveness, supplemental verification channels, and human review. |
| **Identity collision** | Two people sharing a name or one person having records mislinked. | Stable IDs, deduplication matching workflows, and merge/split approvals. |
| **Insider abuse** | Authorized verifiers intentionally approving fake profiles. | Separation of duties, tamper-resistant logs, sampling audits, and exception monitoring. |
| **Helpdesk social engineering** | Impersonating employees to reset MFA or swap phone numbers. | Strong recovery policy, independent verification, limited support privileges, and security alerts. |
| **Stale evidence** | Trusting expired HR or contract information. | Check current status before provisioning and re-check on events. |
| **Data leakage** | Storing ID images, biometrics, or videos in unprotected locations. | Minimal collection, encryption, access control, policy-based retention and deletion. |

Anti-fraud measures **must not cause widespread false rejections** for people with non-standard documents, low camera quality, or accessibility needs. Alternative paths with appropriate assurance and appeal/review capabilities must exist.

## 12. Privacy and Protecting Sensitive Evidence

Identity proofing may process highly sensitive personal data: identity documents, addresses, facial photos, video recordings, or other attributes. Risk does not end once proofing succeeds.

Design principles:

1. **Purpose limitation:** collect only data necessary for the account type and corresponding risk level.
2. **Data minimization:** prefer storing verification outcomes and auditable metadata rather than keeping full document copies if unnecessary.
3. **Transparency:** inform users of purpose, processing source, retention period, and support channels per applicable policy/law.
4. **Separation of privileges:** people inspecting documents do not implicitly gain rights to assign admin roles or access all data.
5. **Data protection:** encrypt in transit and at rest, enforce access control, log audits, avoid raw data in logs/traces.
6. **Retention and deletion rules:** define data retained for audit, secure deletion timing, and backup handling.
7. **Third-party controls:** if using eKYC/identity verification vendors, evaluate data usage rights, sharing, security, and trustworthy result delivery.
8. **Correction mechanisms:** allow correcting misrecorded names, identifiers, or statuses; all edits require source attribution and approvers.

**Biometric data** requires special evaluation for privacy, security, and error rates. A "face match" score is only one signal from matching technology, not absolute proof that the entire identity and employment status are valid.

### Do Not Use Secrets as Profile Evidence

Avoid storing passwords, private keys, OTP codes, access tokens, or refresh tokens in the proofing system. These are **authenticators/credentials** requiring their own lifecycle. Proofing should store outcomes and necessary references; subsequent authenticator enrollment is handled by the IdP or dedicated system over a protected channel.

## 13. Data and Event Model for Implementation Systems

Example of a proofing outcome record:

~~~yaml
proofingCaseId: proof-2026-0512
subjectId: person-4821
identitySourceRef: hr-employee-4821
subjectType: EMPLOYEE
purpose: WORKFORCE_ONBOARDING
requestedAssuranceProfile: workforce-standard
status: VERIFIED
completedAt: "2026-11-23T09:00:00Z"
policyVersion: workforce-proofing-v3
evidence:
  - type: HR_RECORD_VALIDATION
    sourceRef: trusted-hris
    result: PASSED
  - type: PERSON_TO_RECORD_BINDING
    sourceRef: approved-verification-workflow
    result: PASSED
review:
  reviewerRef: verifier-team-7
  exceptions: []
recordRetentionRef: identity-proofing-policy
~~~

This is an **illustrative schema** expressing information to manage, not a requirement to store all raw evidence or a representation of a specific IAM product's structure. In practice, fields require PII protection, access controls, and policy versioning rules.

### Events Decouple Proofing from Provisioning

Example verified event:

~~~json
{
  "eventId": "evt-9d31",
  "eventType": "identity.proofing.verified",
  "subjectId": "person-4821",
  "proofingCaseId": "proof-2026-0512",
  "assuranceProfile": "workforce-standard",
  "policyVersion": "workforce-proofing-v3",
  "occurredAt": "2026-11-23T09:00:00Z"
}
~~~

Event consumers **must not grant access merely because a message arrives**. They must verify event signature/authenticity per system architecture, issuer authority from a trusted source, current HR status, effective date, and approvals. Processing must be **idempotent** on `eventId` or an appropriate business key; duplicate or out-of-order events must not create multiple accounts or restore revoked access.

An event-driven system also needs **event occurrence time** and **application time**, retry mechanisms, dead-letter handling, and reconciliation. A proofing workflow reporting success does not mean every target SCIM application has received and finished processing it.

## 14. Backend Control Example

When a provisioning service receives a request to activate an employee account, logic should verify **both the proofing decision and current business conditions**:

~~~java
// Java pseudocode: data retrieved from trusted HR/IGA/proofing systems.
ProvisioningDecision evaluateJoiner(String subjectId) {
    ProofingResult proofing = proofingRegistry.latestTrustedResult(subjectId);
    EmploymentRecord employment = hrRepository.currentRecord(subjectId);
    Approval approval = iamApprovalService.currentApproval(subjectId);

    if (proofing == null || proofing.status() != ProofingStatus.VERIFIED) {
        return ProvisioningDecision.hold("identity_not_verified");
    }

    if (!proofing.meetsPolicy("workforce-standard")
            || !proofing.isValidForCurrentContext()) {
        return ProvisioningDecision.hold("proofing_insufficient");
    }

    if (employment == null || !employment.isActiveNow()) {
        return ProvisioningDecision.hold("employment_not_active");
    }

    if (approval == null || !approval.allowsInitialAccess()) {
        return ProvisioningDecision.hold("approval_missing");
    }

    return ProvisioningDecision.allowBaselineRolesOnly();
}
~~~

This code only illustrates **separating conditions**, not a full policy system. Production implementations need API protection, data source verification, race condition handling, and transactional/reconciliation mechanisms. Baseline permissions must still be defined separately by function, never "auto-granting admin" because proofing succeeded.

After account provisioning, **SSO authentication** and **RBAC/ABAC authorization** continue enforcing every sensitive request. Proofing results build and maintain trust in the identity, rather than replacing session and resource checks.

## 15. Auditing, Reconciliation, and Operational Metrics

A proofing process can be sound on paper yet fail when an account is activated prematurely or an exception is forgotten. Auditing must link events via a **stable subject ID** and **correlation ID**.

| Evidence Group | Recommended Fields | Audit Question |
| --- | --- | --- |
| Case initiation | Subject ID, request source, purpose, policy/version, timestamp. | Who proposed verification and why? |
| Evidence checks | Evidence type, source, per-step result, verifier, timestamp. | Which checks were actually completed? |
| Decision | Status, assurance level, rejection/exception reason, reviewer, approval. | Who accepted or rejected, and under which rule? |
| IAM binding | Registry ID, IdP account ID, activation date, authenticator registration status. | Was the right account created for the right subject? |
| Provisioning | Target app, role/scope, approval, effective time, SCIM/API result. | Which permissions were granted, where, and when? |
| Mover/Leaver | HR changes, before/after permissions, session/credential revoke, target readback. | Were old permissions truly invalidated? |
| Reproofing/recovery | Trigger, re-check type, decision, replacement authenticator. | Did the recovery flow provide commensurate assurance? |

Useful metrics:

- **Proofing completion rate:** proportion of requests completed per policy and case type.
- **Time to verified:** duration from when a profile meets prerequisites until a decision is made.
- **Manual review backlog:** count of profiles awaiting human inspection, backlog age, and causes.
- **Identity collision/duplicate rate:** rate of suspected duplicates or merge/split decisions.
- **False rejection / appeal outcomes:** false rejection rate surfaced via appeals and reviews, to improve fairness/experience.
- **Provisioning gate violations:** instances where accounts or rights were activated out of compliance with proofing/HR/approval conditions.
- **Orphan and residual access:** accounts/permissions persisting after a subject changes roles or leaves the organization.

Do not measure quality solely by approval rate: a 100% approval flow may hide missed fraud. Conversely, excessive false rejections bottleneck onboarding and drive employees to bypass procedures.

## 16. Test Case Suite

| Scenario | Expected Outcome |
| --- | --- |
| Joiner has valid HR record, VERIFIED proofing, reached effective date, and approval. | Allow provisioning role-appropriate baseline permissions; still require enrollment/authentication at login. |
| Joiner submits ID photo without source verification or person–evidence binding. | Do not mark VERIFIED; withhold proofing-dependent permissions. |
| Two people share a name but have different employee IDs and evidence. | Keep two separate identifiers; do not auto-merge profiles. |
| A person changes company email. | Update attribute from authoritative source; preserve stable subject ID. |
| A person transfers from Sales to Finance, with prior proofing still trustworthy. | Re-evaluate new roles/permissions; do not force full legal re-proofing by default. |
| A proofed employee whose contract is not yet effective. | Block business permissions per effective date / relationship status conditions. |
| Helpdesk receives MFA reset request based only on name and employee number. | Deny reset; trigger stronger recovery workflow. |
| Remote workflow detects conflicting documents or suspected deepfake. | Hold record for review or reject per policy; do not auto-dismiss alerts. |
| Proofing VERIFIED but user lacks permission to view payroll. | API denies action per authorization policy. |
| Leaver retains legacy app session after IdP is locked. | Reconcile and revoke at target app; do not consider deprovisioning complete. |
| `identity.proofing.verified` event delivered multiple times. | Idempotent handling; do not create duplicate accounts or grants. |
| Contractor confirmed by sponsor but contract has expired. | Do not grant or extend access when relationship source is no longer valid. |

## 17. Self-Check Questions

**Question 1.** A person enters a valid company email and receives an OTP. Can we conclude their employee identity has been verified?

**Answer:** No. Receiving an OTP primarily proves control of that communication channel at that moment. Binding to an authorized worker record must be verified using authoritative sources and an appropriate proofing workflow.

**Question 2.** Why are proving a document is valid and proving the holder is the owner two separate steps?

**Answer:** A genuine document can still be stolen or used by someone else. Validation inspects the evidence; verification evaluates the binding between the registering subject and the evidence.

**Question 3.** Must an employee transferring departments redo identity proofing from scratch?

**Answer:** Not by default. Typically, attributes must be updated and permissions revoked/re-granted by role. Reproofing is considered when key attributes change, fraud signals appear, or policy requires higher trust.

**Question 4.** An employee has been proofed, logs in via SSO successfully, and uses MFA. Does that automatically grant them administrative rights?

**Answer:** No. Administrative privileges require separate authorization: approval, role, separation-of-duties conditions, duration limits, and resource policies.

**Question 5.** Should all document photos and videos be retained indefinitely "just to keep evidence"?

**Answer:** No. Retain only per approved purpose and retention schedules; prefer auditable metadata/results and protect sensitive raw data. Retaining longer creates additional data breach risk.

**Question 6.** A successful proofing event reached IAM, yet SCIM provisioning failed. Can onboarding be considered complete?

**Answer:** Not yet. Completed proofing and target-system account/entitlement state are two distinct statuses. Errors must be handled, retried/reconciled, and final target state confirmed.

---

**Key takeaway:** Identity proofing builds **initial trust in a claimed identity** and delivers auditable outcomes to initialize the IAM relationship. **Authentication** proves the subject controls an authenticator at access time, while **authorization** decides permitted actions on specific resources. In Joiner–Mover–Leaver, all three must tie into HR sources, account statuses, approval workflows, and revocation reconciliation to curb misassigned accounts, improper permissions, and residual access.
