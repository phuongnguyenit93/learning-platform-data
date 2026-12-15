# Assurance Levels in Identity Proofing

## 1. What Question Does Assurance Answer in IAM?

In **Identity and Access Management (IAM)**, a system may know that an account logged in successfully yet still not know for sure **who is actually using the account**. For example, a person self-declares a name and email upon signup and later logs in with the correct password. The system authenticated the holder of the password, but it is not certain that person is truly the individual behind the declared identity.

**Identity proofing** is the process of establishing and verifying the link between a subject and a claimed identity based on appropriate evidence and methods. **Assurance level** describes the degree of confidence or guarantee that the process and controls provide for a given conclusion.

In practice, at least three separate questions must be asked:

1. **To what extent has the identity been verified?** Is the recipient of permissions really the person tied to that identity?
2. **How strongly is the login session authenticated?** Does the acting person prove control over the required authentication factors?
3. **Is federated authentication information passing across systems adequately protected?** How much can an application receiving identity from an IdP trust the message and federation relationship?

These three questions are interrelated yet **cannot substitute for one another**. Assurance level is not a "personal reputation score", does not guarantee an identity can never be stolen, and does not implicitly grant any business permissions.

This lesson belongs to the **Identity proofing** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, focusing on identity lifecycle management under **Joiner–Mover–Leaver (JML)**. Assurance levels provide the basis for creating the right person, linking accounts, deciding when re-verification is needed, orchestrating IdP/SSO/SCIM, and reducing risks of misgranted or residual access.

## 2. Distinguishing IAL, AAL, and FAL

The **NIST SP 800-63** digital identity guidelines use three sets of assurance levels with distinct objectives. Detailed technical requirements must be checked against the **actual standard edition and applied policy**; the table below summarizes their conceptual meanings:

| Group | Full Name | Question Answered | Examples of Controls |
|---|---|---|---|
| **IAL** | Identity Assurance Level | To what extent has the registrant's identity been *proofed*? | Verifying identity evidence, binding real person to evidence, linking records |
| **AAL** | Authenticator Assurance Level | How strongly does an authentication session prove control over the authenticator? | Multi-factor, phishing resistance, cryptographic key binding |
| **FAL** | Federation Assurance Level | How well is federated authentication data protected between the IdP and relying party? | Assertion protection, party binding, anti-tampering/anti-replay mechanisms |

**IAL** is the focus of this lesson. **AAL** sits at authentication and session control; **FAL** sits at identity federation between systems. They may be required simultaneously, yet **high IAL does not imply high AAL**, and vice versa.

For example: an employee has undergone document verification and in-person checks, yet uses a weak password as the sole login method. The proofing process may achieve a reliable level of person identification, while login session assurance remains low. Conversely, a user with a phishing-resistant security key can log in very securely to an account linked only to a self-declared name; strong AAL does not turn a self-declared name into a verified legal identity.

~~~mermaid
flowchart LR
    P[Identity proofing] --> I[IAL: trust in identity]
    A[Authentication] --> L[AAL: trust in login session]
    F[Federation IdP to app] --> K[FAL: trust in federated assertion]
    I --> D[Access evaluation]
    L --> D
    K --> D
    R[RBAC / ABAC / approvals] --> D
    D --> X[Allow or deny action]
~~~

**Note:** If a system does not use federation, FAL may not be a required check for that specific flow. If the subject is a device or workload, machine identity verification follows separate models; human IAL labels should not be applied mechanically.

## 3. Identity Assurance Levels

NIST describes **IAL1, IAL2, and IAL3** to distinguish levels of assurance in identity establishment. The summary below is directional; it **does not replace the normative requirements table** of the NIST SP 800-63A edition adopted by the organization.

| Level | General Meaning | Proofing Characteristics | Illustrative Context |
|---|---|---|---|
| **IAL1** | Does not require identity proofing at higher assurance levels; attributes may be self-asserted | Digital identity can be created with self-declared info and certain technical checks; those attributes must not be implicitly treated as verified | Forum accounts or low-risk features not requiring real-world identity |
| **IAL2** | Higher confidence that the claimed identity corresponds to the registrant | Requires evidence validation and person-to-identity verification per specified methods, rigor, and controls | Identification workflows for certain HR services or apps handling important data |
| **IAL3** | Higher assurance with stricter proofing, evidence, and supervision/controls | Higher verification and anti-fraud requirements; valid implementations depend on standard edition and policy profile | Situations with very high impact if identity is misassigned or profiles are hijacked |

### 3.1. IAL1: Limits of Self-Declared Information

At this level, a profile may carry a name, email, phone number, or role supplied by the registrant without evidence sufficient to confirm real-world identity. That **does not mean the account is useless or incapable of strong authentication**; it only means successful authentication cannot be used to assert that all self-declared attributes are true.

For example: an email account confirmed via a link sent to a mailbox proves the registrant has access to that mailbox **at the time of verification**, not that they are the person named in an HR record.

### 3.2. IAL2: Checking Evidence and Binding to the Registrant

A design targeting IAL2 must satisfy all requirements of the selected standard, including steps relating to **claimed identity, evidence trustworthiness, matching the registrant to the identity, and handling mismatches**.

It may be executed through proofing channels permitted by policy and standard. One should not claim "document photo + facial recognition = IAL2" without checking evidence sources, reliability, anti-spoofing rules, verification methods, operational controls, and all remaining requirements.

### 3.3. IAL3: High Assurance Demands Tighter End-to-End Controls

IAL3 requires complying with the stricter set of requirements defined for that level. **A single extra verification step does not automatically elevate IAL2 to IAL3.** The organization must examine the entire proofing chain, evidence types, validation methods, operator supervision/controls, fraud resistance, audit trails, and corresponding conditions of the standard edition.

If a custom-built process reaches "high level" on an internal scale, it should not be labeled NIST **IAL3** until conformance with the standard's requirements is assessed. An assurance label is **the result of complying with a control profile**, not a subjective judgment by reviewers.

## 4. Activities Making Up Identity Proofing Assurance

A trustworthy proofing process requires multiple steps. Depending on the standard and method, exact terminology or detailed requirements vary, but general control thinking includes:

1. **Identity resolution:** collect the information needed to distinguish the registrant from others and detect duplicate/colliding records.
2. **Evidence collection:** ingest data or documents proving identity from valid sources, at the minimal necessary level.
3. **Evidence validation:** assess whether the evidence is trustworthy, valid, properly formatted, current, and free of tampering/forgery per requirements.
4. **Identity verification:** verify that the person present or interacting is indeed the person corresponding to the identity in the evidence.
5. **Binding:** attach the verification result to the IAM record and mechanisms enabling that person to continue setting up/using the account, preventing handing results to the wrong person.
6. **Decision and audit:** record the recognized assurance level, policy, acting person/system, outcome, rejection reasons, and suitable audit evidence.

~~~mermaid
flowchart TD
    START[Registrant / HRIS source] --> RESOLVE[Resolution: resolve and deduplicate]
    RESOLVE --> EVIDENCE[Collect required evidence]
    EVIDENCE --> VALIDATE{Evidence valid?}
    VALIDATE -->|No| RETRY[Supplement / reject / route to review]
    VALIDATE -->|Yes| VERIFY{Registrant matches identity?}
    VERIFY -->|No or suspect| RETRY
    VERIFY -->|Yes| POLICY{Fully meets required assurance level?}
    POLICY -->|Not yet| RETRY
    POLICY -->|Met| BIND[Bind result to identity record]
    BIND --> RECORD[Log decision, timestamp, source, and status]
    RECORD --> IAM[Provisioning and IAM policies]
~~~

### Separating Two Easily Confused Concepts

**Validation** answers "is this evidence valid and trustworthy?". **Verification** answers "is the registrant actually the person that the evidence describes?". A genuine document can still be used by another person. Conversely, a selfie resembling a submitted photo does not prove the attached document is genuine.

### Do Not Infer Assurance From a Single Signal

All of the following inferences are unfounded:

- "Received an OTP via phone number, so legal identity is verified."
- "Enabled MFA, so identity has achieved IAL2."
- "Logged in via corporate SSO, so every personal attribute is verified."
- "Have a scanned ID document, so IAL3 is guaranteed."
- "HRIS has the employee's name, so there's no need to know the source or initial check process."

Assurance conclusions must rest on the **entire workflow and control set**, tailored to identity provenance and business risk.

## 5. Selecting Assurance Levels Based on Risk

Not every application needs the same proofing level. The required level should derive from the **impact if an identity is misassigned, an account is provisioned to the wrong person, or a transaction is executed by someone lacking the claimed identity relationship**.

Assessment factors typically include:

- **Financial loss:** could a wrong identity enable payment fraud, fraudulent payout accounts, or asset misappropriation?
- **Personal data and secrets:** could the wrong person read HR records, health data, customer info, or trade secrets?
- **Safety and operations:** could a spoofed identity control devices, alter infrastructure, or disrupt production environments?
- **Regulatory / contractual:** are there KYC/employee checks, qualification checks, or evidence retention mandates by law, contract, or industry?
- **Recoverability:** are consequences of wrong identity hard to reverse, detected late, or sprawling across multiple systems?
- **Abuse potential:** are there remote registration channels, high-value incentives, outsourcing, or signs of mass fraud?

### Illustrative Decision Matrix

| Scenario | Initial Analysis | Selection Direction |
|---|---|---|
| Reading public marketing materials | No need to bind a real person to a legal identity | Identity proofing may not be needed |
| Registering an account for a low-sensitivity personal utility | A wrong name causes minimal impact | An approach equivalent to IAL1 may be appropriate |
| Accessing HR records or processing payment requests | Provisioning the wrong person leads to data leaks or loss | Consider higher proofing requirements, possibly targeting IAL2 when applying NIST |
| Operations with exceptionally high impact or strict legal mandates | Risk of misassigning identity is very high | Assess whether the highest assurance level under applicable standards/policies is necessary and feasible |

The table shows **how to frame the problem**, not legal rules or mandatory IAL mappings. Final decisions must use risk assessment procedures, applicable obligations, and requirements of the **actual standard edition**.

Strong proofing also cannot compensate for weak session controls. A high-value payment feature may demand **identity assurance, phishing-resistant authentication, transaction approval, and separation of duties**.

## 6. How AAL and FAL Coordinate With IAL

### 6.1. AAL: Authenticating the Acting User

In the NIST model, **AAL1/AAL2/AAL3** describe ascending assurance levels of authentication. Broadly:

- **AAL1** may rely on a single authentication factor meeting corresponding requirements.
- **AAL2** requires multi-factor authentication per technical requirements of the standard.
- **AAL3** imposes stricter requirements, including cryptographic mechanisms and resistance to specific threats per the applicable standard.

A system must not be classified into a specific AAL merely by counting "login steps". Entering a password twice does not form two factors; an OTP does not inherently guarantee phishing resistance. Methods and attack resistance must be evaluated against the technical specification.

### 6.2. FAL: Trust When Using IdP and SSO

**FAL1/FAL2/FAL3** govern protection of federated authentication between the **Identity Provider (IdP)** and **Relying Party (RP)**. For example, an application receiving an assertion/token after employee SSO login must ensure the message was issued by a trusted party, targeted to the right audience, and complies with appropriate anti-tampering, anti-spoofing, anti-replay, or misappropriation controls.

A **SAML or OpenID Connect (OIDC)** deployment does not automatically achieve a specific FAL simply by using a standard protocol. Configuration, protective mechanisms, bindings, and corresponding obligations must be audited.

### 6.3. Combining Three Layers in One Decision

For instance, an operation to update payroll deposit details may enforce the following organizational policy:

| Layer | Illustrative Requirement | Check |
|---|---|---|
| IAL | Employee identity proofed to approved level | Proofing record and HRIS relationship |
| AAL | Current session satisfies appropriate multi-factor authentication | IdP authentication proof, authentication timestamp |
| FAL | If app receives identity via SSO, federation meets trust requirements | IdP/RP configuration and protected assertion |
| Authorization | Person is authorized to edit **only their own information** | RBAC/ABAC, record ownership, policy |
| Transaction control | Sensitive changes may require additional confirmation/approval | Step-up, alerts, transaction verification |

Layers are evaluated independently. **IAL does not replace authorization**; if a user's identity is verified yet they lack payroll approval rights, the system must still deny the approval action.

## 7. Assurance in the Joiner–Mover–Leaver Lifecycle

### 7.1. Joiner: Proofing Before Assigning Access

A new hire may have an HRIS record created before their start date. The IAM workflow should identify the **identity verification source**, proofing result, stable HR record, and account activation conditions.

Typical sequence:

1. HR or an authoritative source initiates the joiner record with a persistent identifier.
2. Cross-check to detect collisions with past workers, namesakes, or existing profiles.
3. Perform required proofing per relationship type and risk; if HR already proofed earlier, IAM must know **level, source, reliability, scope, and acceptance conditions** instead of assuming blindly.
4. Bind verification results to the identity record and arrange IdP account issuance under proper conditions.
5. Apply **RBAC/ABAC** policies, exception approvals, and MFA conditions; sync accounts via **SCIM/API** or appropriate connectors.
6. Verify actual permissions in target systems and log events, preventing identity mix-ups or misgranted entitlements.

**Error-prone scenario:** two people named "Nguyễn Văn An" join in the same week. If a pattern-generated name or email acts as the sole identifier, the new hire might be mislinked to a previously existing account and inherit old privileges. Records must be linked using reliable identifiers and verification workflows, while rehires are handled intentionally.

### 7.2. Mover: Re-Evaluating Risk Upon Role Change

Mover does not automatically require full re-proofing. Changing departments primarily alters **business permissions**; IAM must revoke old access and grant new access based on current HR status.

However, **re-proofing or enhanced verification** should be considered when one of these occurs:

- The original profile came from a low-assurance channel, while the new role requires stronger verification.
- The account transitions to sensitive data access, administrative rights, or high-value transaction processing.
- Identity conflicts, suspected spoofing, or unverified core identifying attribute changes arise.
- The account was previously sponsored by a third party and now converts to an employee or different trust role.
- Organizational policy mandates re-verification after specific events or intervals.

**Do not treat IAL like a role.** A new role may demand a higher IAL, yet IAL can only be raised after **completing the entire corresponding proofing workflow**; never manually bump metadata from IAL1 to IAL2 when a user is promoted.

### 7.3. Leaver: Assurance Does Not Slow Down Revocation

Upon receiving a valid Leaver event from an authoritative source, IAM must prioritize **disabling login, revoking sessions/tokens/permissions, and reconciling target systems** according to risk level. Access blocking must not be delayed simply because the departing person is unavailable for re-proofing.

After termination, the proofing record may have to be kept for audit/legal retention periods yet **is no longer a basis for current access**. When that person rejoins, policy governs which parts of evidence can be reused, what must be re-verified, and **old permissions must not be automatically restored**.

### 7.4. Non-Human Entities

**Service accounts, device accounts, workload identities, and bots** are not identified like humans via personal ID documents. They require assurance suited to their subject type: trusted issuance provenance, workload/device identity, attestation where supported, certificates or keys, clear ownership, credential rotation, and revocation lifecycles.

Do not slap an "IAL2" label on a server or bot simply because the machine uses strong certificates. **Machine identity assurance** and **human identity proofing IAL** have different targets and control sets.

## 8. Proofing at the Source and Cross-System Trust in Results

IAM is often not the component inspecting every ID document directly. An HR onboarding process, identity partner, or proofing service can serve as a **trusted result source**. When consuming results from another system, the organization must design the trust relationship:

| Question | Why It Matters |
|---|---|
| Who performed proofing and owns accountability for the decision? | Avoid accepting outcomes from unapproved parties |
| Under which policy and version? | A "verified" label does not tell which controls were actually applied |
| Which identity type and evidence were checked? | Employee, contractor, and customer proofing have different requirements |
| Which identity record was the recipient linked to? | Prevent accepting results for a colliding name, email, or recycled ID |
| Is the result still valid or has it been revoked/amended? | Identity decisions can change when fraud is uncovered |
| Which data is permitted to be shared and retained? | Limit copying documents, biometrics, and PII beyond necessity |

The **IdP** may hold proofing attributes and provenance, yet the IdP is primarily responsible for identity handling and authentication within its ecosystem. **SSO** conveys or federates authentication outcomes; **SCIM** syncs users/groups/attributes within implementation bounds; **RBAC/ABAC** enforces access. None of these components **proves by itself** that proofing met standards simply because an account exists.

Example: SCIM creates a user with attribute *verified=true* in a SaaS app. The application still needs to know which source confirmed that value, how it was signed or protected, whether it mapped to the right subject, and whether it aligns with trust policy. **A boolean field emitted by an untrusted source is not assurance evidence.**

## 9. Storing Assurance Status and Evidence

Proofing outcomes need sufficient **metadata to audit the decision**, without duplicating raw documents or biometrics across every system.

An **internal illustrative record**, not a standard NIST or SCIM schema:

~~~json
{
  "personId": "P-2046",
  "identityProofing": {
    "result": "VERIFIED",
    "assuranceProfile": "IAL2",
    "policyVersion": "proofing-policy-2026-03",
    "standardEdition": "organization-approved-edition",
    "verifiedAt": "2026-11-20T14:00:00+07:00",
    "verifiedBy": "approved-proofing-provider",
    "evidenceReference": "restricted-vault-ref-178",
    "decisionId": "proofing-decision-4021",
    "reviewDueAt": "2027-11-20T14:00:00+07:00"
  },
  "identityLifecycle": {
    "employmentState": "ACTIVE",
    "source": "HRIS",
    "sourceRecordId": "HR-2046"
  }
}
~~~

**How to read the record:**

- **assuranceProfile** must have corresponding criteria and evaluation evidence; a level name alone cannot assert compliance.
- **policyVersion** together with **standardEdition** identify the applied rule set. In real implementations, record the exact active edition identifier instead of a placeholder string.
- **verifiedAt** is when proofing completed; **reviewDueAt** is the re-evaluation deadline per internal policy, **not a universal mandatory expiration across all IALs**.
- **evidenceReference** points to a protected vault with access controls and retention policies; document images or biometric templates must not sit directly in application logs.
- **employmentState** reflects the current relationship with the organization and must be evaluated independently. A person with valid proofing who has become a Leaver **no longer retains work access**.

Do not store legal ID numbers, document photos, or biometrics unless required by workflow; if mandatory, apply valid processing grounds, encryption, retention limits, access controls, and deletion/correction processes.

## 10. Evaluating Assurance in the Policy Engine

An access control point can read a trusted proofing result and combine it with account state, authentication session, and authorization policy.

~~~text
function canAccess(request, identity, session, resource):
    if identity.lifecycleState != ACTIVE:
        return DENY

    if identity.proofing.result != VERIFIED:
        return DENY_OR_RESTRICT

    if not acceptedProofingProfile(
        identity.proofing.profile,
        identity.proofing.policyVersion,
        resource.requiredIdentityAssurance
    ):
        return REQUIRE_PROOFING_OR_REVIEW

    if not validAuthenticationSession(
        session,
        resource.requiredAuthenticatorAssurance
    ):
        return REQUIRE_STEP_UP_AUTHENTICATION

    if request.isFederated and not federationPolicySatisfied(session, resource):
        return DENY

    if not authorizationPolicyAllows(
        identity.roles,
        identity.attributes,
        request.action,
        resource
    ):
        return DENY

    return ALLOW
~~~

This is **pseudocode**, not production-ready security code. The *acceptedProofingProfile* function must check actual organizational requirements, outcomes/evidence, and the applicable standard edition—not merely compare an integer IAL. Systems maintain specific checks for attribute status, verification timestamps, transaction risk, federation posture, and session freshness.

**Important rule:** never use *proofing failed* as a reason to fall back to a high-privilege account. If exceptions exist for accessibility, lost documents, or data discrepancies, an approved alternative workflow with clear scope and evidence is required.

## 11. Threats Impacting Assurance

| Threat | Example | Control Direction |
|---|---|---|
| **Synthetic identities or fake profiles** | Mixing real and fake data to fabricate a non-existent registrant | Validate evidence validity and consistency, cross-check trusted sources, detect fraud |
| **Using someone else's documents** | Person A uses genuine documents of B | Separate document validation from registrant verification |
| **Fake or replayed photos/videos** | Submitting manipulated images, videos, or signals into remote workflows | Method-appropriate anti-spoofing and anti-replay controls, human reviewers when needed |
| **Enrollment channel hijacking** | Altering email/contact number before authenticator binding | Protect account linking, verify channels, ensure the proofed person receives credentials |
| **Duplicate / mislinked records** | Two employees sharing a name or someone rehiring | Persistent identity keys, verified resolution, avoid arbitrary key reuse |
| **Exception privilege abuse** | Insider approving assurance labels without adequate evidence | Separation of approval duties, audits, independent checks, exception expiration |
| **Spoofed results across systems** | Application trusting a *verified* field from an unauthorized source | Source verification, transport protection, and trusted mapping rules |
| **Stale or revoked proofing results** | Identity was verified but fraud was later discovered | Status update mechanisms, event-triggered re-proofing, and revoking related permissions |

Proofing quality cannot be measured solely by user completion rate. A flow passing every applicant in seconds may be convenient yet lack sufficient assurance if fraud detection and exception handling are weak.

## 12. Inclusivity, Privacy, and Exception Handling

Higher-assurance proofing can be difficult for individuals lacking standard documents, remote workers, persons with disabilities, or those with inconsistent source data. Good design requires **alternative channels valid under applicable policy and standards**, rather than defaulting to user exclusion or relaxing controls without evidence.

Operational principles:

- State clearly what data is required, for what purpose, how long it is kept, who can view it, and how to request corrections.
- Collect only evidence sufficient for the required assurance level; avoid gathering biometrics "just in case".
- Support handling name discrepancies, updated documents, OCR errors, or source record mistakes while keeping anti-fraud controls.
- Provide support channels with authorized staff or accepted methods when users cannot complete automated checks.
- Do not allow support staff to bypass controls or manually grant high assurance levels without approval.
- Enforce access control, encryption, monitoring, and deletion of proofing data per retention policy; never write raw documents into application logs.

**Biometric identification** can be one component of verifying a registrant, yet biometrics are sensitive data with error rates. They must be used within permitted models alongside appropriate controls—never as absolute proof that a person was identified correctly.

## 13. Auditing and Operational Metrics

Systems should distinguish **proofing decisions**, **account creation actions**, and **target-system permission status**. A flow may succeed in proofing while provisioning fails; or create an account while proofing prerequisites remain unmet. Collapsing these into a single *SUCCESS* state obscures risk.

### Audit Evidence to Maintain

| Evidence Group | Information to Trace |
|---|---|
| **Inputs** | Request ID, HRIS/partner source, subject identifier, ingestion timestamp |
| **Proofing** | Required level, policy and edition, method, evidence reference, outcome |
| **Exception handling** | Reason, reviewer, authority, temporary scope, expiration, and remediation outcome |
| **Identity linking** | Bound IAM record, deduplication method, link modification events |
| **Provisioning** | RBAC/ABAC decision, approval, target system, actual permission state |
| **Revocation** | Mover/Leaver event, tokens/sessions/permissions to revoke, reconciliation result |

### Useful Metrics

- **Proofing completion rate:** percentage of requests completed per policy, broken down by channel and user group.
- **Proofing failure and manual-review rate:** failure rates, review escalations, and top reasons; track both fraud and data errors.
- **Wrong-link / duplicate-identity incidents:** number of mislinked or duplicate record incidents with actual impact.
- **Assurance policy exceptions:** active, overdue, under-evidenced, or unresolved exceptions.
- **Joiner readiness:** percentage of new hires meeting verification conditions with valid access before start time.
- **Mover assurance gap:** count of users in new roles demanding a different proofing level that remains unaddressed.
- **Leaver residual access:** count of active access paths past the revocation deadline, even while proofing records remain legitimately archived.

Set SLAs according to risk level; a new profile reading public docs and an administrator granted core-system privileges warrant different control thresholds. Correlate proofing requests, IAM decisions, HRIS events, and enforcement at IdP/applications.

## 14. End-to-End Scenario: Assurance Changes With Role

Suppose an organization employs **Minh** with internal ID **P-2046**. Minh joins as a content collaborator, later transfers to handle HR information, and eventually leaves the company.

### Phase 1 — Joiner

HR creates Minh's record; IAM checks for duplicates and specifies minimum proofing for that contract type. If the new profile has only self-declared details and verified email, IAM **must not label it IAL2** without completing the corresponding proofing workflow. Access is scoped to low-sensitivity editorial spaces once account and authentication policies are satisfied.

### Phase 2 — Mover

Minh transfers to the HR department and needs access to payroll data. IAM receives the role change event, calculates the permission delta, **revokes invalid permissions** in the editorial app, and checks the new prerequisite set. If the HR role requires IAL2 under organizational policy, Minh must pass appropriate proofing before receiving sensitive permissions. Upon passing, the IdP updates trusted attributes, RBAC/ABAC grants permissions, and authentication, SoD, and approvals must be satisfied. Simply "having moved to HR" **does not prove** the identity was proofed to a higher level.

### Phase 3 — Leaver

HRIS emits a contract termination event. IAM disables login, revokes revocable sessions/tokens, removes access across HR and related apps, and reconciles residual access. Proofing records are preserved or deleted per retention schedules, yet **no longer generate access rights**. If Minh returns later, the rehire policy decides what prior info can be reused and what proofing is needed before re-granting permissions.

### Decision Analysis

At every step, answer separately: **Who is Minh (IAL)? Is the login session strong enough (AAL)? If going from IdP to app, is federation sufficiently protected (FAL)? What is Minh currently allowed to do (authorization)? Is the work relationship currently valid (lifecycle)?**

Only when all applicable conditions hold is the action permitted.

## 15. Practical Checklist

1. **Separate concepts:** do documentation and systems distinguish IAL, AAL, and FAL from roles/permissions?
2. **Risk-based selection:** does each business category have an approved, justified assurance level and acceptance criteria?
3. **Standard conformance:** do IAL conclusions cite the edition, workflow, source, evidence, and control set executed?
4. **Prevent identity mix-ups:** do identity resolution and account linking handle duplicate names, duplicate records, email changes, and rehires?
5. **Propagate results properly:** do IdP, HRIS, IGA, and applications know proofing provenance, scope, status, and timestamp rather than trusting an arbitrary flag?
6. **Apply across JML:** does Joiner verify before granting access; Mover evaluate new proofing needs; Leaver revoke access independently of proofing record retention?
7. **Session and access controls:** are AAL/FAL, RBAC/ABAC, approvals, and SoD evaluated separately from IAL?
8. **Exception handling:** do users unable to use default proofing channels have an approved, auditable alternative workflow?
9. **Data protection:** is data minimized, evidence kept in protected storage, retention enforced, and PII kept out of logs?
10. **Reconciliation and incidents:** do you detect insufficient assurance, invalidated results, wrong account links, and residual access after Mover/Leaver?

### Key Takeaways

**IAL measures assurance in establishing identity; AAL measures assurance in authentication; FAL measures assurance in federated authentication.** They support but do not replace authorization controls. In IAM lifecycle management, assurance must be chosen by risk, proven via an appropriate workflow, anchored to trusted identity sources, and re-evaluated upon major changes. Accurate proofing prevents giving accounts to the wrong person; **reconciling and revoking permissions at Mover/Leaver** keeps past verification outcomes from turning into residual access paths.
