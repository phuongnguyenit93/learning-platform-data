# Proofing evidence

## 1. What is evidence in identity proofing?

**Identity proofing** is the process of evaluating evidence to establish confidence that a **registering person or subject** is genuinely tied to the identity and attributes they claim. *Identity evidence* can be documents from an authoritative agency, records from a trusted source, digital attestations, or verification previously conducted by an organization under appropriate policy.

Example: a user enters full name, date of birth, and national ID number. Those are **declared claims**. The document image they upload is **submitted evidence**. To reach a trustworthy conclusion, the system must still evaluate provenance, authenticity, validity, and whether the submitter is the subject described by the document. Having a sharp photo or accurate OCR output does **not** by itself complete proofing.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, distinguish:

| Control layer | Question | Example |
| --- | --- | --- |
| **Identity proofing** | Who is the subject of the declared identity or attributes, and how trustworthy is the evidence? | Evaluating documents, querying authoritative sources, binding to the registrant. |
| **Enrollment / credential binding** | How is a credential bound to the exact verified identity? | Allowing passkey registration for the right account after proofing succeeds. |
| **Authentication** | Does this access attempt prove control of the bound credential? | Checking password, MFA, passkey, or certificate. |
| **Authorization** | Is the authenticated identity permitted to act on the current resource? | Checking permission to view a specific customer profile. |

A **phishing-resistant passkey** only proves ability to use a registered key per protocol; a passkey itself does not prove the user's legal name. Conversely, a document proofed on registration day does not prove the person holding a session cookie today is still that person.

## 2. Identify what needs to be proven before selecting documents

Not every application needs to prove civil identity:

- **Forums or community tools:** may accept pseudonyms; may only require confirming a contact channel for recovery, depending on risk.
- **Internal HR systems:** need to prove the registrant is an employee of the organization and link accurately to an employee ID. HR sources may be authoritative for employment status without inherently verifying all civil attributes.
- **Services requiring legal identity:** may need to verify full name, date of birth, document info, and the connection between the submitter and the document per applicable regulations and risk level.
- **Workloads or machine-to-machine services:** may need to prove which system the service belongs to, that private keys were issued to the right workload, and that the organization has operational authority; this is technical evidence, not personal ID documents.

Inputs to a proofing problem should specify five elements:

1. **Subject:** which person, organization, or workload must be identified?
2. **Claim:** which attributes must be proven and which are only for contact?
3. **Relying party:** which system will rely on the outcome to provision accounts or services?
4. **Threat model:** risks of forged documents, impersonation, email hijack, altering proofing outcomes, or impersonating support staff?
5. **Desired assurance level:** cost of false acceptance, consequences of false rejection, legal requirements, and user accessibility?

For instance, a company needs to know someone is a valid employee to provision an internal account. Requiring every employee to upload a national ID when HR has already verified them appropriately may cause unnecessary collection of sensitive data; what matters more is binding the right enrolling person to the HR record.

## 3. Types of evidence and their limits

| Evidence / signal | What it can help prove | What it does NOT inherently prove |
| --- | --- | --- |
| Physical national ID or passport | Information shown on the document if authentic and still valid. | That the uploader owns the document; that the photo wasn't copied or edited. |
| Chip-enabled ID or digitally signed attestation | Data integrity and signer provenance, if trust chain, scope, and validity are properly checked. | That the presenter is the described subject, absent a binding step. |
| Record from an authoritative source like HR | Attributes that source is responsible for managing, at check time. | Attributes outside the source's scope; that the submitter is the person in the record. |
| Attribute attestation from partner / IdP | Claims asserted by the issuer under policy and trust scope. | That the issuer's proofing policy satisfies all relying system requirements. |
| OTP via email or phone number | Control of a contact channel at verification time. | Legal identity, permanent ownership of the number, employee status. |
| Utility bill, bank statement, mailed letter | Some association with an address or account, depending on source and verification. | That the submitter is definitely the account owner or long-term resident. |
| Selfie/video, liveness check | Can help link the live participant to a trusted reference photo. | That the reference document is real, the transaction is voluntary, or all deepfakes are blocked. |
| Registered password, TOTP, passkey, or certificate | Control of a credential per authentication protocol. | That the credential was bound to a properly proofed identity. |

**Multiple documents do not equal multiple independent sources.** Two photos of the same ID, or two services querying the same upstream record, can repeat the exact same error. Examine issuing source, reliability, independence, and what each piece of evidence actually confirms.

## 4. Collection, validation, and verification are three distinct stages

**Collection:** define accepted evidence types, request minimal data, state purpose clearly, and protect data during receipt, transit, and storage. A well-formatted file is not necessarily valid evidence.

**Evidence validation:** inspect *the evidence itself*—was it issued by a trusted source, is it intact, free from signs of forgery or tampering, unexpired, and fit for purpose? For digital signatures, validate the signature and trusted key/issuer, and check scope, expiration, and revocation status where supported. OCR merely extracts characters; it proves none of these properties.

**Identity verification:** check *the link between the registering person and the subject described by the evidence*. This may involve in-person inspection, matching a live person against a trusted reference image, or digital protocols proving control of a credential already linked to the identity. Knowing an ID number and date of birth alone is usually insufficient: such data can be leaked.

When verifying a current attribute, the system must also check the **authoritative source for that attribute**. For instance, a civil ID does not tell you whether someone is still employed; conversely, an HR record does not prove they currently hold specific app access permissions.

~~~mermaid
flowchart TD
    A["Declare identity and attributes"] --> B["Submit evidence"]
    B --> C["Validation: provenance, authenticity, integrity, validity"]
    C --> D{"Evidence sufficiently trusted?"}
    D -- "No" --> X["Reject or manual review"]
    D -- "Yes" --> E["Verification: bind to submitter"]
    E --> F{"Binding sufficiently trusted?"}
    F -- "No/unclear" --> X
    F -- "Yes" --> G["Evaluate policy and store minimal result"]
    G --> H["Create identity and bind credential"]
    H --> I["Authentication for future accesses"]
~~~

If an app only runs OCR, sees the name on the photo matches the form input, and sets `"verified"`, it has merely compared two inputs **both controlled by the same submitter**. It has neither authenticated the document nor reliably bound the submitter to the person on the document.

## 5. What determines proofing quality?

Confidence is the outcome of the **entire process**, depending on:

- **Source and scope:** who issues or manages the information, and for which claims is the source authoritative?
- **Tamper resistance:** checking signatures, security features, or independent sources, rather than just looking at an image?
- **Freshness:** has the document expired, was a credential revoked, or did job attributes change?
- **Subject binding:** the evidence may be genuine, yet is the registrant the subject of that evidence?
- **Source independence:** do multiple signals truly contribute independent information?
- **Process integrity:** are anti-replay, session protection, channel hijack defenses, and support-path safeguards enforced?
- **Exception handling:** who approves manual exceptions, under what criteria, and with what audit trail?

For example, concluding "The registering person is employee X of organization Y" requires authoritative HR confirmation that X is active, reliable verification transit, accurate binding of the registrant to X, and freshness sufficient for the decision. Strengthening document checks **cannot compensate** for weak applicant binding.

Never invent a `"99% confidence"` score by summing OCR scores, face match scores, and document counts. When an organization adheres to a standardized or regulatory identity assurance scale, it must satisfy **all criteria of the applicable tier**, rather than inferring assurance from document type or vendor name alone.

## 6. In-person vs. remote proofing

**In-person:** an authorized operator can observe the presenter and inspect physical documents, yet risks remain—forged documents, human error, collusion, skipped steps, or inconsistent judgment.

**Remote:** more convenient, yet dependent on cameras, devices, networks, software, and verification sources. Risks include stolen document photos, video replay, virtual cameras, deepfakes, enrollment session hijacking, altered outcomes, and reusing someone else's evidence.

| Threat | Risk-based mitigation | Limitations |
| --- | --- | --- |
| Pre-recorded video/photo, replay | Session-bound challenges, single-use nonces, anti-replay checks. | Deepfakes, camera-feed injection, or session theft can bypass a single layer. |
| Forged or altered documents | Validate security features, digital signatures, cross-check authoritative sources if permitted. | High-resolution images do not prove document authenticity. |
| Support staff impersonation | RBAC, staff authentication, exception approvals, and auditing. | Manual workflows can become the weakest bypass. |
| Data probing or bulk submissions | Rate limiting, automation detection, and non-enumerating status responses. | Blocking a single IP does not stop distributed attacks. |
| False rejection of legitimate users | Safe manual review and alternative channels, clear criteria, appeal rights. | Must not lower criteria to create easy account-takeover shortcuts. |

**Liveness or face matching is not sufficient proof of identity.** Results support only part of presence or facial similarity assessment, bounded by reference quality, model accuracy, and spoofing resistance. Evaluate error rates, avoid excluding users unable to use biometrics, and provide equivalent-assurance alternatives.

## 7. Trust boundaries: from evidence to credentials and sessions

~~~mermaid
sequenceDiagram
    participant U as Registrant
    participant P as Proofing service
    participant S as Data source
    participant I as Identity service
    participant A as Application
    U->>P: Declare claims and submit evidence
    P->>S: Check source/attributes where authorized
    S-->>P: Verification result
    P->>P: Bind submitter to evidence
    P-->>I: Scoped proofing outcome and trust level
    I->>U: Register credential for right subject
    U->>I: Log in with credential
    I-->>U: Session or token
    U->>A: Request with session/token
    A->>A: Authenticate session/token and check authz
    A-->>U: Return result per authorization decision
~~~

Boundaries to control explicitly:

1. **Applicant → proofing:** prevent document swapping, camera spoofing, replay, and cross-session data substitution.
2. **Proofing → source:** authenticate the source, authorize lookups, validate responses and freshness; never trust results submitted by the browser.
3. **Proofing → identity service:** transmit outcomes over an authenticated channel containing subject, attributes, policy, timestamp, and audit reference; clients must never set `verified: true`.
4. **Identity service → credential:** bind passkey, password, certificate, or other method to the **exact approved subject**; defend against enrollment hijacking and unauthorized device registration.
5. **Identity service → application:** tokens or sessions prove an access session per protocol, lifetime, and scope; apps still verify issuer, audience, validity, permissions, and current state as needed.

An `identity_verified` claim inside a token without clear definitions of **which attributes were verified, under which policy, and when** causes dangerous misunderstandings. "Email verified" differs vastly from "legal identity verified," and neither decides authorization by itself.

## 8. Third-party attestations and identity linking

Systems may receive proofing outcomes from an Identity Provider (IdP) or attestation provider. This is **conditional delegated trust**: the relying system must know what the source asserts, how underlying evidence was checked, which policy applied, and whether the outcome remains fit for purpose.

For instance, an IdP's `email_verified: true` claim typically means only that they checked email address control under their process. That claim does not prove an enterprise role, ownership of civil documents, or access to a specific tenant. Even `department: finance` may simply have been copied from self-reported profile data if the update source is unknown.

When linking accounts, systems should:

1. Verify the token/attestation using the appropriate protocol: signature or trusted key, issuer, audience, expiration, and flow-protection bindings.
2. Map identity via a stable identifier within **issuer scope**; in OpenID Connect, typically `(iss, sub)`. Never auto-link accounts solely because two email addresses match.
3. Check tenant, linking permissions, and subject status from authoritative organizational sources.
4. Record *provenance*, timestamp, and scope of verified claims; handle attribute changes or revoked attestations.

With digitally signed evidence, a valid signature only proves the data matches the signing key. You must still trust the right issuer, understand its policy, check expiration/revocation where available, and verify the presenter is bound to the attested subject.

## 9. Proofing in account recovery and credential changes

Account recovery often needs to re-establish trust that **the requester is entitled to return to an existing account**. If a system enforces rigorous proofing initially yet allows wiping all passkeys/MFA after a phone call with predictable security questions, recovery becomes an attacker's shortcut.

Example: an account was proofed with documents and bound to a passkey. The user loses their device. Knowing date of birth, national ID number, or mother's maiden name should not suffice—such details appear in data breaches. Depending on risk, use pre-established backup credentials, independent channel verification, or a re-proofing flow commensurate with the account.

Key controls include:

- Bind recovery requests to the existing account via trusted sources and explicit policies.
- Protect codes, links, or challenges against replay; rate-limit attempts and monitor anomalies.
- Authenticate support staff, enforce separation of duties, and require approvals for sensitive exceptions; never allow arbitrary manual bypassing of all proofing.
- Notify of security changes via independent channels where feasible, considering delays or additional review under high risk.
- Consider revoking potentially compromised credentials/sessions while providing safe recovery paths for legitimate users.

**Evidence also has a lifecycle.** Employment status, names, documents, addresses, and organizational ties change. Events like account owner transitions, revoked representation, suspected compromise, or high-risk attribute changes may require refreshing sources or **re-proofing**. Never assume initial proofing at registration holds forever.

## 10. Designing proofing outcome and state data models

Applications should separate **raw evidence containing sensitive data** from **minimal verification outcomes** that other services are allowed to consume. Good outcomes carry clear semantics: which subject, which attributes, which source, which policy, when, and decision state.

Illustrative example of an **internal** structure (not a mandatory protocol or standard):

~~~json
{
  "subjectId": "employee_123",
  "decision": "approved",
  "policyId": "employee-onboarding-v2",
  "verifiedClaims": [
    {
      "name": "employmentStatus",
      "value": "active",
      "source": "trusted-hr-record",
      "verifiedAt": "2026-11-20T09:30:00Z"
    }
  ],
  "proofingMethod": "hr-record-and-controlled-enrollment",
  "decisionAt": "2026-11-20T09:31:00Z",
  "auditRef": "proof_7b9a"
}
~~~

This example only shows a verification outcome for **employee status** under a hypothetical policy, not legal identity proofing. `subjectId` must be created and mapped on the trusted side, never accepted arbitrarily from a client. The `auditRef` reference avoids putting document photos and biometrics into application logs.

A state machine prevents "succeed by default" processing paths:

~~~text
RECEIVED
  -> EVIDENCE_VALIDATION
  -> APPLICANT_BINDING
  -> POLICY_EVALUATION
     -> APPROVED
     -> REJECTED
     -> MANUAL_REVIEW

Only an APPROVED decision confirmed by a trusted system,
with explicit policy and subject, triggers credential issuance.
~~~

During implementation, pay attention to:

| Requirement | Rationale |
| --- | --- |
| Server-side evaluation and approval | Browsers must never send `approved` or self-assign assurance levels. |
| Bind request, evidence, decision, and enrollment to the right session/subject | Prevents document swapping, outcome replay, and binding credentials to wrong users. |
| Least privilege, auditing, and exception approval | Reduces abuse of review tools by staff or intermediate services. |
| Logs record policy, source, time, outcome, and necessary reason | Enables investigation without storing excess PII in logs. |
| Encryption, access controls, retention limits, secure deletion | Evidence often contains sensitive personal data or biometrics. |
| Handle uncertain results and measure error rates | Avoids turning model scores into absolute claims; supports wrongly rejected legitimate users. |
| Rate-limit bulk submissions, replay, and status leakage | Protects proofing services from abuse, enumeration, and identity theft. |

In API design, proofing results from dedicated services must travel over authenticated, authorized channels; clients only submit requests and evidence. A frontend-sent `proofed=true` field **cannot** justify opening privileged accounts.

## 11. Two design scenarios

### Scenario A: onboarding internal accounts for new employees

**Goal:** provision accounts to the exact people hired by HR into the right departments.

**Evidence:** authoritative HR employee records; a step binding the invitation recipient to the right record (e.g., in-person check by an authorized person, or equivalent verification per policy); credential registration step.

**Workflow:** confirm active HR record via trusted channel → bind enrolling individual to employee ID → issue identifier → allow passkey registration → apply per-app permissions based on current role and status. Upon department transfer or offboarding, permissions and sessions must be handled per policy.

**Common mistake:** merely emailing an enrollment link and assuming anyone who clicks it is a legitimate employee. Emails can be forwarded, hijacked, or belong to reassigned addresses; controlling an inbox does not prove linkage to an HR record.

### Scenario B: remote customer onboarding

**Goal:** establish confidence that a customer is the person described by a document, commensurate with service risk.

**Evidence:** appropriate document, authenticity and source checks where permitted, verification binding the submitter to the evidence, and handling for uncertain cases.

**Workflow:** protect submission session → validate document evidence → verify submitter and anti-replay → evaluate policy → approve or escalate to manual review → create identity and register credential. When the customer later logs in with a passkey, APIs must still validate tokens, permissions, and specific actions.

**Limits:** clear photos, matching OCR, and successful liveness cannot guarantee absolute immunity against deepfakes, bad sources, device compromise, or user coercion/scams.

## 12. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Having an ID photo means proofing is done." | The image is just input; validation, applicant binding, and policy decision are still required. |
| "Two documents are always stronger than one." | You must assess source, independence, freshness, and what each piece of evidence actually proves. |
| "Email OTP confirms the person's legal name." | OTP primarily proves control of a contact channel. |
| "OCR and face matching are enough." | They address only parts of the problem and depend on reference authenticity, error rates, and anti-spoofing. |
| "Passkeys are strong, so the account must be proofed." | Passkeys authenticate credentials; the enrollment workflow decides which identity they bind to. |
| "Once proofed, API permission checks aren't needed." | Authorization must still decide allowed resources and actions at request time. |
| "Accounts sharing an email across two IdPs must be one person." | Must bind by issuer, stable subject, tenant, and explicit policy. |
| "Proofing once lasts forever." | Attributes and risks change; updates or re-proofing may be required. |
| "Recovery only needs knowing profile details." | Those details may be leaked and do not suffice to prove account ownership. |

## 13. Checklist for evaluating a proofing workflow

Before deploying registration, identity linking, or account recovery, answer:

1. Which **exact attributes** must the service verify, and for what decision?
2. Who is authoritative for each attribute, and how are evidence provenance, integrity, and validity verified?
3. How is the submitter bound to the subject described in the evidence?
4. Has the system addressed forged documents, phishing, replay, deepfakes, channel hijack, support impersonation, and bulk attempts?
5. When evidence is missing, conflicting, or automated checks falsely reject, is there a safe, auditable, user-friendly manual review path?
6. Across which trust boundaries do outcomes travel, and are they bound to the exact subject, registration session, and credential?
7. Do consuming applications understand the **source, timestamp, scope, and policy** of verified claims?
8. Is personal data minimized, encrypted, access-controlled, retained, and deleted per policy?
9. How are changed attributes, lost credentials, revoked IdPs, or suspected compromises handled?
10. Does the recovery mechanism preserve the required identity assurance rather than offering an easier bypass than primary login?

**Conclusion:** Proofing evidence is the basis for deciding **specific identity and attributes** at a point in time. Its value depends on issuing source, authenticity and freshness, binding to the submitter, and overall process security. Proofing establishes identity for credential issuance; authentication, sessions/tokens, and authorization must still protect every subsequent access and action.
