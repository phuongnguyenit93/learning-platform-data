# IAL2

## Lesson Objectives

An account with a confirmed email and MFA may be well-protected at sign-in, yet not necessarily bound to the right real-world identity. When a service needs a basis for that link, it must design an identity proofing process rather than merely adding a sign-in step.

**IAL2 — Identity Assurance Level 2** is an assurance level for identity proofing. This lesson uses **NIST SP 800-63A-4**, part of Revision 4, as its baseline: IAL2 adds evidence and checking requirements to reduce impersonation risk compared to IAL1. [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html)

After this lesson, you will be able to:

- Explain what IAL2 assures and what it does not automatically assure.
- Identify requirements for evidence, attributes, and verification pathways.
- Distinguish checking evidence from verifying the person presenting the evidence.
- Design how proofing results are received, bound to accounts, and handled for exceptions.
- Combine IAL2 with authentication, business permissions, and account lifecycle in IAM.

## 1. What Risk Does IAL2 Address?

Suppose a collaboration portal allows external specialists to access project records. An applicant claims to be Linh. The service must separate two issues:

1. Does the applicant have an appropriate basis to be identified as Linh in the real world?
2. Does that person have an active contract and permission to read which project records?

Proofing serves the first issue. Membership, contracts, and resource permissions serve the second issue. An IAL2 result does not by itself prove professional expertise, employment status, or authority to represent an enterprise.

Similarly, IAL2 does not mean the account can never be hijacked. A good proofing outcome must still be bound to the right account and protected across login, session management, federation, and access recovery.

### Do Not Convert into Arbitrary Scores

`IAL2` is not another way of writing "80-point trust" or "99% certain right person". If a vendor has its own risk score, the application must understand that model and not arbitrarily convert a score threshold into a NIST level.

A product label like "advanced eKYC" is also insufficient to conclude IAL2 is met. One must know the actual process, configuration, evidence, and evaluation basis being used.

## 2. Summary of IAL2 Requirements Under Revision 4

| Component | Summary |
|---|---|
| Evidence | 1 FAIR + 1 STRONG; or 2 STRONG; or 1 SUPERIOR |
| Attributes | Collect and check core attributes, including at least one government identifier |
| Mode | Remote or on-site, attended or unattended, per corresponding requirements |
| Non-Biometric Pathway | No automated biometric comparison; may include visual photo comparison |
| Biometric Pathway | Automated comparison of biometric sample against evidence or relevant record |
| Digital Evidence Pathway | Use of digital evidence with corresponding verification mechanisms |

Verification must cover the presented evidence; specifically for on-site attended, rules require verifying binding to the strongest piece of evidence. Do not infer that an arbitrary OTP replaces all methods. Details are in [NIST SP 800-63A-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

### FAIR, STRONG, and SUPERIOR Are Not Self-Assigned Labels

Evidence strength depends on issuance processes, validation capabilities, and ability to support verification. Do not classify based solely on a document's name; evidence may be physical or digital. [NIST SP 800-63A-4, Identity Evidence and Attributes](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

For example, a photo of a document does not automatically allow the same checks as the original physical document or its digital presentation mechanism. A PDF named "identity certificate" also does not automatically carry SUPERIOR properties just because it was transmitted over HTTPS.

The process needs to know the document or credential version, issuer, and the checks that can actually be executed. If a required protective capability is not used in the deployed configuration, the outcome should not be evaluated as though that capability had been checked.

## 3. Separating Resolution, Validation, and Verification

The three core responsibilities have distinct goals:

| Responsibility | Question |
|---|---|
| Resolution | Does the information distinguish an identity within the served population? |
| Validation | Are the evidence and attributes authentic, accurate, and valid? |
| Verification | Is the person presenting the evidence bound to the identity represented by the evidence? |

These are steps of identity proofing, not three names for scanning an image. [NIST SP 800-63A-4, Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

### Illustrating Three Different Failures

- Two people with the same name are merged into the same profile: examine identity resolution and conflict handling.
- An altered document image is accepted: examine evidence validation mechanisms.
- Real data belonging to one person is used by another to register: examine binding the applicant to the identity.

A record existing in a data source does not prove the acting user is the right person. Conversely, seeing a person in front of a camera does not prove every attribute they claim is accurate.

### Do Not Confuse Self-Asserted Attributes with Checked Attributes

A form may let users supplement a name or address when evidence lacks data needed by the process. Filling out a form creates input. The system must clearly preserve which attributes were checked, based on which source, and within the scope of which result.

This also affects profile UI: a user-editable display name must not automatically overwrite the name used in proofing decisions. Updating verified facts must go through an authoritative process.

## 4. Understanding Pathways Without Turning Them into UI Formulas

Pathways indicate how verification is executed in the process. They should not be reduced to a button name like "selfie", "video", or "OTP".

### 4.1. When Not Using Automated Biometric Comparison

The integration team must define who performs checks, which reference sources are accepted, and how evidence of the outcome is stored. A staff member looking at photos may be part of a process, yet clicking "approve" does not automatically prove other requirements were completed.

If a customer cannot use a camera or automated checks fail, one should not fall back to "accept any document." There must be a designed and evaluated fallback path with clear responsibility boundaries.

### 4.2. When Using Automated Biometric Comparison

The application needs to know what the vendor returns: a match score, a final decision, or merely an image-processed status. A match score does not cover the entire proofing decision.

Error analysis must separate false accepts, false rejects, and input quality errors. If all are displayed as "identity mismatch," legitimate users may have no way to resolve the issue properly.

### 4.3. When Using Digital Evidence

The deployment team must check the issuer, integrity, and presentation mechanism of the evidence, rather than just reading attributes forwarded by the client. It is necessary to know which evidence was used and which method proved the relationship between the applicant and that evidence.

There is no rule that "any SSO login achieves IAL2." If a process uses facts from an external system, the receiver must have a basis for accepting that source's process and assurance level.

The points above guide implementation analysis; they do not replace specific requirements of each pathway in the standard.

## 5. Fraud Management and Exception Handling Are Part of the Service

NIST requires fraud management, process documentation, and controls for the relevant proofing modes. For remote photo or video capture flows, biometric comparison alone does not prevent all injection attacks with fake content. Exception handling paths must also be defined, potentially involving a trusted referee within permitted scope. [NIST SP 800-63A-4, General Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/)

A **trusted referee** is someone assigned and trained to handle certain proofing exceptions per process, not just any support staff member.

### Questions for Operational Design

| Scenario | Question to Resolve |
|---|---|
| Multiple repeated registrations with nearly identical data | Does the system detect and investigate, or simply create more profiles? |
| Authoritative attribute check source does not respond | Is the request held pending, retried, or routed per which workflow? |
| Poor image quality | Is the user guided to fix input or rejected as fraudulent? |
| Signs of manipulated content | Have the evidence capture and processing paths been evaluated? |
| User lacks means for the primary flow | Is there a controlled alternative with a solid basis? |
| Support staff wants to skip a step | Who has authority, under what conditions, and where is evidence stored? |

If a mandatory check has not completed, the application must not interpret a timeout as a successful result. It can maintain a pending state or restrict functionality during processing, rather than recording that the required level was met.

Messages shown to users must also avoid leaking facts from authoritative sources to an unverified party. For example, specifying exactly which individual fields matched or failed can inadvertently assist probing personal data.

## 6. Enrollment: Results Must Bind to the Right Account

A valid proofing process can still fail at the integration boundary if Linh's result is attached to someone else's account.

NIST specifies maintaining a subscriber account with a unique identifier and records of proofing, achieved level, methods used, and bound authenticators. [NIST SP 800-63A-4, Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/)

For business applications, at least the following identifiers must be separated:

```text
principal_id:
  internal subject to which the result must be bound

proofing_request_id:
  proofing transaction created by the server

provider_transaction_id:
  corresponding transaction at the provider

proofing_record_id:
  reference to the received and accepted result
```

Do not take an arbitrary `principalId` from a callback and update that profile directly. The server must match the callback against the initiated transaction, expected source, and previously bound principal.

### Integration State Machine Example

The state names below are application examples, not a standard NIST state set:

```mermaid
flowchart TD
    A[CREATED] --> B[COLLECTING]
    B --> C[PROCESSING]
    C --> D{Sufficient results and data?}
    D -->|Insufficient| E[REVIEW_REQUIRED or PENDING]
    E --> C
    D -->|Failed| F[NOT_COMPLETED]
    D -->|Passed and accepted| G[COMPLETED]
    G --> H[Bind proofing record to principal]
```

`PROCESSING` is not `COMPLETED`. An HTTP 200 from a provider API may only mean the request was accepted. The system must read and interpret the business outcome per the integration contract.

Duplicate or out-of-order events must not mistakenly transition a record to success. Final states, valid transitions, and conflict handling must be defined according to the actual protocol.

## 7. End-to-End Example: Specialist Authorized for a Project

A collaboration platform has an illustrative policy:

- Linh has internal principal `principal-501`.
- The project owner invites Linh to tenant A with the reviewer role.
- Restricted records require an IAL2 proofing result under Revision 4 from an accepted source.
- The access session must satisfy separate authentication requirements.
- The contract and membership must remain active.

This is a design requirement of the example, not a rule that all collaborators or reviewers in every system require IAL2.

### 7.1. Initiating a Proofing Request

The server identifies the principal from a verified session, creates a request with the configured provider, and stores the mapping between transaction IDs. The client receives only the information needed to continue the flow.

Do not use self-asserted email to decide later which principal a callback belongs to. Emails can change, collide across sources, or be reassigned.

### 7.2. Receiving the Result

The pseudocode below illustrates the responsibilities of the receiving application, not how to implement all of IAL2 yourself:

```text
function acceptProofingResult(callback):
    providerMessage = verifyProviderMessage(callback)
    pending = loadExpectedProofingRequest(providerMessage.transactionId)

    requireExpectedProvider(pending, providerMessage)
    requireCorrectTransactionBinding(pending, providerMessage)

    result = fetchOrVerifyFinalResult(pending, providerMessage)
    requireAcceptedFrameworkAndProcess(result, pending.requiredPolicy)

    transaction:
        lockProofingRequest(pending.id)
        requireAllowedResultTransition(pending.id, result)

        if result does not satisfy pending.requiredPolicy:
            recordUnsuccessfulOrPendingOutcome(pending, result)
            return

        saveAcceptedProofingRecord(
            principalId = pending.principalId,
            result = result
        )
        markRequestCompleted(pending.id)
        persistRequiredAuditEvent(pending, result)
```

`verifyProviderMessage` must match the protocol, source configuration, and message protection mechanism. A `signatureValid=true` field sent by the caller is not a server verification result.

Evaluating the source includes the accepted process and version, not just the vendor name. If an integration supports multiple proofing tiers or levels, the application must distinguish the result of the exact tier requested.

### 7.3. Evaluating Permission to Read Records

When Linh opens a document, the API must combine conditions:

```text
principal is active
AND tenant A membership is active
AND reviewer is allowed to read the specific document
AND contract meets business conditions
AND proofing record satisfies chosen IAL2 policy
AND session satisfies authentication requirements.
```

If Linh swaps the document ID to access tenant B, the IAL2 result does not make that request valid. RBAC, ABAC, and resource scope checks must still be enforced at the API.

## 8. Storing Results for Explainability and Review

Example application structure:

```text
AcceptedProofingRecord
  record_id
  principal_id
  framework = NIST-SP-800-63A
  revision = 4
  achieved_level = IAL2
  provider_id
  process_version
  proofing_type
  verification_pathway
  completed_at
  acceptance_status
  evidence_record_reference
```

This is not a standard claim or mandatory schema. The goal is preserving clear enough semantics so the authorization evaluator does not merely see a number `2` of unknown provenance.

The application needs to distinguish:

- **Requested level:** target for the function.
- **Achieved level:** substantiated outcome from the process.
- **Acceptance status:** whether the existing outcome remains accepted by the service under policy.
- **Account status:** whether the subject is currently permitted to use the system.

An achieved result does not automatically reactivate a disabled account. A successful login also does not automatically flip a pending proofing status to completed.

Do not assume every IAL2 shares the same universal expiration date. Policy must define re-review triggers, such as changed core data, suspected fraud, or re-proofing conditions applicable to the service.

## 9. IAL2, AAL2, and Federation

**IAL2** relates to proofed identity. **AAL2** relates to requirements on authentication. Using MFA alone does not create IAL2; having IAL2 also does not prove the current login satisfies AAL2. [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)

In certain workflows, authentication and federation may participate in checking digital evidence. That does not mean merely logging into any external account completes proofing. The exact source, evidence, method, and account relationship accepted by the process are required.

When an application relies on an external IdP, it needs a clear trust relationship regarding the subject and assurance information. Federation mechanisms protect assertion usage; they do not automatically fix proofing quality at the source. [NIST SP 800-63C-4](https://pages.nist.gov/800-63-4/sp800-63c.html)

Do not automatically interpret `acr=2`, `amr=mfa`, or a custom claim as IAL2 if the profile and integration agreement do not define that mapping. A valid token signature also does not replace full checks on source, recipient, validity, and information semantics.

## 10. Data Protection and Post-Proofing Lifecycle

### Limiting Data Spread

An API reading documents may only need an accepted assurance result and record reference. It does not necessarily need to receive document photos, government identifiers, or biometric templates.

The evidence store must be separated from records serving access decisions. Permissions to view, export, modify, or delete evidence must be controlled by duty, audited, and given appropriate retention periods. Do not use sensitive identifiers as public keys merely for lookup convenience.

### Protecting Accounts After Enrollment

A proofed account can still be taken over via leaked passwords, stolen sessions, or improper MFA reset workflows. Protecting recovery paths and additional login methods is a design requirement to consider alongside initial assurance.

If linking an additional external identity to the same principal, control must be verified per policy. Do not merge accounts merely due to matching emails and let the new identity inherit all proofing results and permissions of the proofed principal.

### Revocation and Fraud Response

When a proofing result is suspect or an account is disabled, the system must define behavior for sessions, tokens, caches, and dependent services. Flipping a status in an admin store does not guarantee all access paths stop immediately.

Appropriate investigative evidence must be preserved and functionality restricted per policy during handling. Logs can record principal, record ID, process, status, and decision-maker; do not write raw tokens, passwords, OTPs, or evidence copies into standard logs.

IAL2 in this lesson is an individual proofing level. Do not automatically assign the same label to workloads or devices merely because they have valid certificates or credentials; machine identity assurance models must be described separately.

## 11. Misconceptions to Avoid

| Misconception | Appropriate Understanding |
|---|---|
| IAL2 is always document + selfie + OTP | Specific requirements and pathways must be examined; do not infer levels from UI |
| Having two document photos is enough evidence | Photo count does not determine evidence level or check completion |
| Non-Biometric Pathway never involves facial photos | The pathway name does not preclude visual photo comparison per process |
| Video with an agent automatically meets the required level | Staff, evidence, checking methods, and remaining controls must still conform |
| Successful callback means the user achieved IAL2 | Must verify business outcome and bind to the right transaction and principal |
| Achieving IAL2 grants administrative permissions | Permissions and resource scopes are decided separately |
| A proofed account cannot be hijacked | Authentication, sessions, and recovery still carry separate risks |
| A vendor supports IAL2 so all configurations are equivalent | Must know the specific process, version, and service being used |

When bringing IAL2 into IAM, trace the chain from evidence, checking methods, and results to the right principal. Then apply account status, business permissions, and separate authentication requirements so that proofing results are used properly throughout the entire access lifecycle.
