# Identity assurance

**Identity assurance** is the level of confidence that a digital identity has been properly established for the person or entity it claims to represent. The central question is: **"Who is the identity bound to, based on what evidence and verification process?"** This concept differs from the question **"Does the person currently logging in control the authenticator for that identity?"**.

This topic belongs to the **Assurance Levels** chapter in the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Understanding identity assurance helps build secure registration flows, passwords, MFA, passkeys, certificates, tokens, sessions, IdP federation, and account recovery. Learners will learn to evaluate identity proofing by risk, model trust boundaries, prevent impersonation, and avoid equating phishing-resistant authentication with real-world identity verification.

## 1. Digital Identities Can Be Accurate or Misbound

A learning application allows users to self-enter a name, verify an email, and register a passkey. The passkey can authenticate very well that the person logging in controls the registered key, but **it does not prove that the name they entered is their real name**. If the application issues professional certificates bearing that name without an appropriate identity proofing process, a malicious actor could obtain a certificate under someone else's name.

Conversely, a company may inspect HR records thoroughly to know exactly who an employee is, yet if employees log in only with phishable passwords, an attacker can still hijack their sessions. Both **establishing the identity and using that identity afterward** must be secured.

| Concept | Question | Example |
| --- | --- | --- |
| **User identity** | Which subject does the system represent? | Internal identifier `usr-91a` in tenant `org-7`. |
| **Identity proofing** | What process verifies the link between a digital identity and a real person? | Cross-checking registration records against evidence and trusted sources. |
| **Identity assurance** | To what extent can the identity establishment result be trusted? | Proofing policy evaluated against the selected assurance requirements. |
| **Authentication** | How does the current user prove control over a credential? | Passkey signing a challenge, TOTP, password. |
| **Authorization** | After authenticating, what is this person allowed to do? | Allowed to issue certificates or approve learner records. |
| **Account** | Through which record does the service manage state, data, and permission bindings? | An active, suspended, or closed account. |

**Real identity**, **digital identity**, **account**, **credential**, and **session principal** are related but not identical. The relationships among them must be properly established and securely maintained.

### 1.1. Email Verification Is Not Legal Identity Verification

If an application sends a code to an email and the user enters it correctly, it has basis that the user controls the mailbox or could receive the code at that time. That does not automatically prove that:

- The declared full name, age, or employee status is accurate.
- The mailbox will continue to belong to the same person in the future.
- The person controlling the mailbox is permitted to take over an older account with a similar email.
- The subject has achieved a high standard-defined identity assurance level.

Email addresses and phone numbers can change owners, be recycled, or be compromised. When an application needs to verify a real person, evidence and processes fit for that purpose are required.

## 2. Three Assurance Axes: IAL, AAL, and FAL

Digital identity guidelines such as **NIST SP 800-63** distinguish assurance axes with different purposes:

- **IAL (Identity Assurance Level):** the assurance level of **establishing and verifying an identity** through identity proofing.
- **AAL (Authentication Assurance Level):** the assurance level that the person logging in controls the authenticator bound to that identity.
- **FAL (Federation Assurance Level):** the assurance level of **transmitting and receiving authentication results** between an Identity Provider (IdP) and a consuming application (relying party, RP).

Formal conditions depend on the **standard version, context, and compliance requirements**. This lesson provides a conceptual model for learning design; one cannot look at a single operation and self-declare compliance with a specific NIST level.

| Axis | Problem Addressed | Common Mistake |
| --- | --- | --- |
| IAL | Who was issued the identity and on what basis were they verified? | Thinking that using a passkey raises the verification level of real-world identity. |
| AAL | Is the right person controlling the authenticator currently in use? | Assuming having identity documents is enough to stop account takeover. |
| FAL | How can the RP trust assertions/claims from the IdP? | Trusting an ID token just because decoding it shows an email or a `verified` field. |

### 2.1. Intuition About IAL Levels

Levels **IAL1, IAL2, and IAL3** are commonly used to organize identity proofing requirements. Conceptual overview:

| Level | Conceptual Meaning | Context Example |
| --- | --- | --- |
| **IAL1** | Limited real-world identity verification requirements; may use self-asserted attributes from the subject. | Discussion communities or classes that do not grant rights based on legal identity. |
| **IAL2** | Requires a more trustworthy process for verifying evidence and linking to the subject to reduce impersonation risk. | Services with significant consequences if data or privileges are bound to the wrong person. |
| **IAL3** | Higher assurance level, with stricter requirements on the verification process, presence/supervision, and anti-spoofing per the applicable standard. | Very sensitive operations where wrong identity has severe consequences. |

**IAL cannot be inferred from a single factor:** "took a photo of an ID card," "scanned a face," "held a video call," or "marked verified by support staff" is not sufficient on its own. The **entire process** must be examined: evidence source, validity, matching the presenter, data protection, fraud controls, exception handling, and binding the result to the account.

### 2.2. The Axes Do Not Arbitrarily Compensate for Each Other

One should not compute `assurance = IAL + AAL + FAL` and grant access based merely on the total score. A service may mandate an **appropriate IAL to issue real certificates**, an **appropriate AAL to log in**, and an **appropriate FAL when receiving results from an IdP**. High AAL does not make up for an identity issued to the wrong person; high IAL does not make up for credentials stolen via phishing.

Login risk scores such as "unfamiliar device, unfamiliar IP" also differ from IAL: they are signals of an **authentication event**, not a direct evaluation of the origin of the digital identity.

## 3. The Identity Proofing Process

Proofing can be viewed as sequential or coordinated activities:

1. **Identity resolution:** Determining enough information to distinguish the requester from others within the system's scope, such as which employee record is referenced.
2. **Evidence collection:** Receiving appropriate evidence, which may be documents, data from a trusted system, or evidence accepted by the proofing program.
3. **Evidence validation:** Checking whether the evidence is genuine, valid, unexpired, unaltered, and from a trusted source.
4. **Identity verification:** Checking whether the person enrolling is the person described by the evidence.
5. **Binding/enrollment:** Attaching the proofing result to a stable internal identifier and a controlled account/credential.
6. **Lifecycle:** Handling attribute changes, suspected fraud, suspension, recovery, and re-proofing when risk changes.

For example, checking that an ID card is genuine only satisfies **validation**. Another person could still hold the owner's genuine ID card. The **verification** step must address whether the presenter is indeed the person named in the evidence.

### 3.1. Resolution: Distinguishing Two People with Matching Details

Two employees may share a full name; a company email might be reassigned to a new hire. The resolution step must identify attributes sufficient to avoid misbinding records. Do not use name or email as the primary identity-linking key if they can change or collide within the managed scope.

Internal keys such as `user_identity_id` should be stable; external links must match the right source, such as the IdP's `(issuer, subject)` pair, along with `tenant_id` in multi-tenant systems according to data policy.

### 3.2. Validation: Is the Evidence Valid?

When checking documents or organizational data, determine:

- Which source issued it? Does the source have authority over that type of information?
- Is the evidence still valid, intact, and free of signs of forgery or tampering?
- If data arrives via API/webhook, was the message verified for source, signature/channel, and intended purpose?
- Is the record updated in a timely manner? An attribute like "currently employed" can become false after the person leaves.

Scanned images or screens displaying `verified=true` are not inherently trustworthy if the source and process were bypassed.

### 3.3. Verification: Who Is the Submitter?

Verification mechanisms depend on the assurance level and access conditions: in-person, remotely supervised, comparison against authoritative sources, or other forms of proofing accepted by policy. Remote checks must account for **replayed photos/videos, deepfakes, virtual cameras, injection, and spoofed presentations**.

"Liveness" checks can reduce certain spoofing types but do not by themselves prove real identity, are not an absolute barrier against deepfakes, and can falsely reject real people. The process must evaluate accuracy and fallback handling for users unable to complete the primary check.

### 3.4. Binding: Results Must Attach to the Right Identity

Even when proofing is accurate, results can still be bound to the wrong account if the application looks up users by matching email or accepts a client-asserted `user_id`.

```mermaid
flowchart TD
    A["Registration request in tenant"] --> B["Collect minimal data"]
    B --> C["Collect and validate evidence"]
    C --> D{"Is evidence valid?"}
    D -- "No" --> X["Reject or additional check"]
    D -- "Yes" --> E{"Matches the submitter?"}
    E -- "No" --> X
    E -- "Yes" --> F["Record proofing result"]
    F --> G["Bind to internal identity/account"]
    G --> H["Enroll verified authenticator"]
    H --> I["Manage status and access permissions"]
```

**Enrolling an authenticator after proofing is a separate step.** Establishing the right identity while allowing a stranger to attach a key to the account can undo all benefits of the preceding proofing.

## 4. Choosing Assurance Requirements Based on Risk

Not every application needs to collect ID documents or biometrics. **Over-collecting** increases cost, harms privacy, and can exclude legitimate users. **Under-collecting** can allow users to impersonate others to obtain privileges, certificates, or benefits.

Start from the **consequences of establishing an identity incorrectly**:

| Scenario | Consequence if Wrong Person Is Accepted | Design Direction |
| --- | --- | --- |
| Learning public content under a pseudonym | Low if no privileges or real-name certificates are granted. | Self-asserted name may be accepted; minimize data collection. |
| Entering internal employee-only training | Outsiders could read internal materials. | Verify membership from a trusted enterprise source, bind to tenant. |
| Issuing official professional certificates | Certificate bears someone else's name, credential fraud. | Appropriate proofing before issuing the certificate. |
| Changing benefit recipients, receiving payouts | Financial loss, disputes. | Stronger identity verification, re-verify sensitive changes. |
| Provisioning system administrator accounts | Impersonation impacts large numbers of accounts. | Proofing, approval, AAL, authorization, and monitoring must all be sufficiently strong. |

The selection process may include:

1. Analyzing resources, fraud consequences, legal/business requirements, and privacy impact.
2. Identifying **which operations** require knowing real identity; do not force all public users through high proofing.
3. Selecting assurance targets per a verifiable standard or internal policy, paired with independent AAL/FAL requirements.
4. Defining acceptable evidence types and sources, and how to handle discrepancies or missing documents.
5. Defining who approves, who audits, who may update, and when re-verification is required.
6. Measuring fraud rates, false rejection rates, support capacity, and data breach risks.

A field like `identity_verified: true` does not contain enough information about criteria, timestamp, and proofing source, so it is unsuitable as the sole basis for sensitive decisions.

## 5. Trust Boundaries in a Proofing System

### 5.1. Client → Server

Names, emails, documents, photos, videos, and employee IDs sent by the client are **untrusted**. The server must verify the required sources and workflows; do not let the client set `verified=true` or `assurance_level=high` and self-grant permissions.

### 5.2. Proofing Provider → Application

If an external verification service is used, callbacks must be verified for source, correct tenant, correct transaction, correct target account, and current validity. A one-time result must not be reused across different requests. The receiver needs **replay protection** with a transaction ID/challenge and atomic consumption state per the implemented protocol.

### 5.3. IdP → Relying Party

An IdP may issue an OIDC ID token or assertion containing attributes. The RP must verify the protocol and trust relationship: trusted signature/keys, `iss`, `aud`, expiration, `nonce`, or other flow-dependent checks. Only then should `(issuer, subject)` be used to map the identity.

**A claim such as `ial=2` sent by an untrusted party does not prove IAL2.** One must understand the issuer, their proofing policy, context, and validity. An `email_verified=true` field or MFA methods in `amr` do not by themselves verify legal identity.

### 5.4. Proofed Identity → Account

Proofing results must be linked to the **correct** `user_identity_id` or internal account. In multi-tenant systems, the same real person may hold two accounts in two organizations; a result in one place does not automatically grant membership or permissions in another.

### 5.5. Account → Recovery and Session

Losing a passkey or MFA often leads to a recovery process. If support can add a new authenticator based only on email, an attacker can take over an account that underwent thorough proofing. **Recovery and credential binding are critical parts of maintaining trust**.

After login, session cookies/tokens must also be protected, time-limited, revocable, and authorization-checked per resource. IAL does not replace these measures.

## 6. Threat Model for Identity Assurance

| Threat | Description | Core Mitigation |
| --- | --- | --- |
| **Synthetic identity** | Creating a composite profile from real and fake data. | Cross-check consistency across evidence sources and registration controls. |
| **Impersonation** | Registering under another person's identity. | Evidence validation and matching the requester to the identity in the evidence. |
| **Forged evidence** | Fake documents, altered documents, spoofed source systems. | Validation, trusted sources, integrity checks, fraud awareness. |
| **Deepfake / presentation / injection** | Feeding fake images or video into remote verification. | Capture-source controls, anti-spoofing checks, appropriate supervision, and exception processes. |
| **Account linking takeover** | Auto-merging two accounts due to matching email or recycled phone number. | Link by verified subject, prove control over the target account. |
| **Callback replay** | Reusing a valid proofing result for another account. | One-time transaction ID, source authentication, subject/tenant binding. |
| **Helpdesk abuse** | Support staff bypassing proofing or arbitrarily changing account ownership. | Least privilege, separation of duties, audit logging, and review. |
| **Stale attributes** | Employee status, address, or documents are no longer accurate. | Up-to-date sources, re-proofing policies, and access revocation. |
| **Privacy breach** | Exposure of ID photos, biometrics, verification documents. | Data minimization, encryption, restricted access, and retention limits. |

In particular, **phishing and replay defenses at the authentication step** still must be implemented separately: passkeys provide phishing resistance when WebAuthn is properly verified; OTPs can be relayed; stolen sessions can be abused after login. High identity assurance does not by itself prevent those attacks.

## 7. Recording Proofing Results Traceably

For the application to evaluate decisions for the intended purpose, it can store a proofing event containing policy, source, timestamp, and status. Illustrative example, not a standard schema:

```json
{
  "proofing_event_id": "evt-2849",
  "tenant_id": "org-7",
  "user_identity_id": "usr-91a",
  "policy_id": "employee-proofing-v2",
  "target_assurance": "IAL2",
  "outcome": "approved",
  "provider_id": "trusted-hr-proofing",
  "completed_at": "2026-11-10T09:00:00Z",
  "evidence_ref": "restricted-record-29",
  "review_state": "valid"
}
```

Important points:

- `target_assurance` indicates the **target/policy**, not self-proof that the system meets a standard IAL; actual evaluation against the standard version is needed.
- `policy_id` makes it possible to know which process version a decision relied on, even after policies change.
- `evidence_ref` points to data with separate access controls and retention limits; do not place full ID photos, tokens, or biometrics into JWTs/sessions.
- `user_identity_id` stays stable, whereas email or phone number are mutable attributes.
- `review_state` allows suspending/revoking a result when fraud surfaces or re-proofing is required.

Example pseudocode handling a provider callback:

```text
handleProofingCallback(message):
    result = verifyTrustedProviderMessage(message)
    # Verify source, signature/channel, and transaction context.

    with transaction:
        request = loadPendingProofingRequest(result.transactionId)
        require request.status == "pending"
        require request.tenantId == result.tenantId
        require request.userIdentityId == result.userIdentityId
        require notPreviouslyConsumed(result.transactionId)

        if result.outcome == "approved":
            require providerMeetsPolicy(request.policyId)
            recordProofingResult(request, result)
        else:
            recordRejectionOrManualReview(request, result)

        markTransactionConsumed(result.transactionId)
```

Specific checks depend on the API contract and protocol. The code above illustrates an architectural imperative: **the result comes from a trusted source, is not replayed, and matches the transaction, person, and tenant**. A late callback must not automatically overwrite a newer suspended status.

## 8. Assurance Lifecycle and Re-Verification Requirements

**Proofing results should not be treated as valid forever for every purpose.** An identity may keep the same internal ID while attributes or status of the subject change.

Examples:

- Employee changes email: the identity is still the same person; the new email needs an appropriate update/verification flow.
- Employee leaves the company: historical identity establishment may remain true, but employee privileges, account, and sessions must be handled per policy.
- Proofing data discovered to be fraudulent: the system may suspend the result, open an investigation, and restrict access.
- User adds a new passkey: requires reauthentication or appropriate evidence to ensure the new credential binds to the right identity.
- User requests a name correction on a certificate: must determine whether it is merely a display typo fix or a change to a previously proved identity attribute.

Distinction:

- **Re-authentication:** Requiring the user to prove control over their authenticator again for a significant action.
- **Re-proofing:** Re-verifying the link between a digital identity and a real-world person when risk or new requirements arise.

The system must define **trigger events** for re-verification, review timing, and approval authority. There is no need to demand ID documents at every login if the purpose does not require it.

### Privacy and Accessibility

Proofing may process ID photos, citizen information, facial photos, or data hard to replace if leaked. Therefore:

1. Collect only attributes and evidence necessary for the defined purpose.
2. Encrypt, restrict view/edit access, audit-log, and enforce retention limits.
3. Do not place sensitive proofing data in URLs, ordinary logs, or broadly distributed tokens.
4. Provide exception paths for people without suitable documents or facing device/technology barriers.
5. Monitor error and false-rejection rates; do not lock legitimate users out indefinitely due to an automated step.

## 9. Practical Scenario: Issuing Certificates Under Self-Asserted Names

**Context:** A system issues course completion certificates. Registrants enter an email and full name, verify the email, and then log in using a passkey with user verification. Upon passing the exam, the server prints the certificate using the self-asserted name.

**Analysis:**

1. **Identity assurance:** There is no evidence that the name on the certificate belongs to the real person, even though the email was verified.
2. **Authentication assurance:** The passkey can protect the login event and reduce phishing, but it does not make the entered name any more accurate.
3. **Authorization:** The server only determined that the account met course completion criteria, without checking whether it was **eligible to receive an official real-name certificate**.
4. **Recovery:** If support allows changing the name or passkey without verifying control, someone else could take over the account or alter the name on the certificate.

**Improved design:** Distinguish participation badges using self-asserted names from official certificates requiring proofing. Before issuing an official certificate, perform commensurate identity verification, bind the result to `user_identity_id`, record source/timestamp/policy, and check this condition within the certificate issuance transaction. Continue maintaining passkey usage, session protection, authenticator binding, and account recovery.

**Extended scenario:** An employee uses the same IdP to access two tenants. Proofing results regarding real-world identity might be considered for reuse per trust relationship and policy, but **employee status, membership, and permissions** in one tenant do not automatically apply in the other tenant.

## 10. Identity Assurance Evaluation Checklist

- [ ] Clearly state **which real person/attributes** need verification and the consequences of misbinding.
- [ ] Distinguish IAL, AAL, FAL, proofing, authentication, and authorization.
- [ ] Have assurance criteria aligned with a specific policy/standard and version.
- [ ] Separate identity resolution, evidence validation, and subject verification into clear steps.
- [ ] Verify data sources and integrity; guard against forged evidence, deepfakes, and injection.
- [ ] Bind proofing results to the **correct** stable internal identifier, account, and tenant.
- [ ] Do not auto-merge identities using email or phone numbers that can be reassigned.
- [ ] Authenticate IdP/callbacks, verify the exact transaction ID, and prevent replay.
- [ ] Establish protection policies for adding/removing credentials, recovery, attribute changes, and account suspension.
- [ ] Minimize data collection, restrict access to evidence, and manage retention limits and appeals.
- [ ] Verify proofing results at **sensitive action points** when required by policy.
- [ ] Maintain auditing, fraud monitoring, re-proofing, and offboarding workflows.

## 11. Self-Check Questions

**1. Does an account logging in with a phishing-resistant passkey automatically achieve a high IAL?**  
No. Passkeys increase authentication assurance, whereas IAL depends on the process of establishing the real-world identity.

**2. Once an email is verified, can email be used as a key proving account ownership?**  
No. Email can change or be recycled, and control of a mailbox does not by itself verify legal identity.

**3. Why is verifying that a document is genuine not enough?**  
Because another person could present a genuine document that does not belong to them. A step matching the requester to the evidence is needed.

**4. How do IAL and AAL address two different risks?**  
IAL reduces the risk of **issuing a digital identity to the wrong person**; AAL reduces the risk that **someone who does not control a valid authenticator manages to log in**.

**5. Why should a proofing callback not be accepted merely because it contains `outcome=approved`?**  
Because the callback could be forged, replayed, or belong to another transaction/account/tenant. Source authentication and context verification are required.

**6. Does an employee leaving the company make their historical identity record false?**  
Not necessarily. Employee status and access permissions must be updated/revoked; proofing records are managed under retention policies.

**7. When is re-proofing needed instead of just re-authentication?**  
When the link between the identity and the real person must be re-verified, such as suspected identity impersonation, changes to core attributes, or new business requirements. When only re-proving control of a credential is needed, re-authentication is appropriate.

**Takeaway:** Identity assurance answers **"how does the system know whose identity this is, based on what evidence and process?"**. Building secure authentication requires establishing the right identity, binding it to the right account, using appropriate phishing/replay-resistant authenticators, protecting sessions, and maintaining trust boundaries across both enrollment and recovery.
