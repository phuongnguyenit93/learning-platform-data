# What is Identity Proofing?

## Learning Objectives

A person creating an online account can claim a name, date of birth, and address. However, entering a plausible set of details does not prove that a corresponding real-world identity exists, belongs to them, or is accurately described. The system needs a process to evaluate evidence before binding an identity to a digital profile.

**Identity proofing** is the process of collecting and evaluating evidence to determine whether a person requesting registration can be linked to a real-world identity or an identity recognized by an organization under policy. The process typically includes collecting attributes, validating evidence, checking consistency, matching against trusted sources, resolving the identity record, and binding the result to an account.

Identity proofing typically occurs when opening an account, issuing a high-assurance credential, registering for a regulated service, or recovering an identity over which control has been lost. It is not a login event. After proofing, the user still needs an authenticator to prove control of the account on subsequent accesses.

This lesson belongs to the **Identity proofing** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Identity proofing establishes the basis for the system to know whom an account profile initially represents; authentication checks whether the accessing party controls the credential bound to that profile.

After this lesson, you will be able to:

- Distinguish identity proofing, identity verification, identity resolution, authentication, and authorization.
- Identify the identity attributes to collect and select evidence appropriate to the purpose.
- Evaluate the validity, authenticity, integrity, issuing source, and trust level of evidence.
- Combine document checks, data-source matching, possession verification, and presence checks based on risk.
- Model in-person and remote proofing workflows, including handling mismatches or insufficient evidence.
- Distinguish proofing assurance levels (IAL) from authentication assurance levels (AAL) and federation assurance levels (FAL).
- Protect personal data, biometrics, and evidence records throughout the entire lifecycle.
- Design enrollment, binding, auditing, and testing against forgery, deepfakes, synthetic identity, and account takeover.

## 1. What Problem Does Identity Proofing Solve?

An account system needs to know which profile represents a specific person, organization, or entity. If it relies solely on self-asserted data from the registrant, an attacker can create an account with fabricated information, use someone else's data, or assemble a synthetic identity from multiple real attributes that do not belong to the same person.

Identity proofing establishes a controlled process to evaluate those assertions. For example, a financial service may need to verify legal name, date of birth, and address according to regulations. An internal learning portal may only need to verify that the registrant belongs to a staff or student roster managed by the organization. A public service may need a higher level of assurance before granting access to sensitive records.

The proofing level must be proportional to:

- The consequences if an account is issued to the wrong person.
- The sensitivity of data and transactions the account can access.
- Legal obligations, industry regulations, and organizational policies.
- The likelihood of fraud and the threat model of the registration channel.
- Cost, accessibility, and impact on legitimate users.

Not every service requires ID document photos or biometrics. Over-collecting data increases privacy, storage, and breach risks. Choose the minimum proofing level that is still sufficient to meet the purpose and risk.

### Practical Example

A university opens a portal for students to access transcripts. The university has an official student roster and student IDs. A user enters their student ID, name, and date of birth. If the system only checks that the fields are formatted correctly, an attacker who knows someone else's details can create an account on their behalf.

An appropriate proofing workflow can:

1. Check that the ID and attributes match an active student record in the authoritative source system.
2. Send a challenge to a contact channel previously verified by the university, or require an appropriate additional verification method.
3. Match the claimant through the enrollment workflow and handle conflicting data.
4. Once requirements are met, create a link between the student record and the digital account.
5. Require the user to enroll an authenticator and complete sign-in.

In this example, a university email can help prove access to the organization's mailbox, but by itself it does not necessarily prove a full legal identity. Evidence must be understood in terms of what it actually proves.

## 2. Distinguishing Proofing, Verification, Resolution, Authentication, and Authorization

These terms are often used interchangeably, yet they answer different questions.

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Identity proofing** | Is there sufficient basis to create or confirm this identity profile? | Evaluating documents, data sources, and the claimant |
| **Evidence validation** | Is the evidence genuine, valid, current, and untampered? | Checking documents, digital signatures, issuer, and expiration |
| **Identity verification** | Is the person participating in the process the person represented by the evidence? | Matching the person against a photo or verifying channel control |
| **Identity resolution** | Which record in the system do these evidence and attributes correspond to? | Matching to a single HR profile |
| **Identity binding** | Which account or credential is the proofing result linked to? | Attaching a verified subject ID to a new account |
| **Authentication** | Does the accessing party control the registered authenticator? | Using a passkey or MFA to sign in |
| **Authorization** | What is an authenticated principal allowed to do on which resource? | Allowing an employee to view records belonging to their department |

### Proofing Is Not Authentication

Proofing is typically the initial step of establishing an identity or re-evaluating an identity when significant changes occur. Authentication happens repeatedly afterward to verify control of a credential.

For example: a user completed proofing using documents and an in-person check. Later, they sign in with a passkey. The passkey proves protocol-level control of the registered credential; it does not repeat document verification or prove that all profile attributes are still accurate.

Conversely, someone can successfully sign in with the password of a fraudulently created account. Successful authentication only indicates that the credential matches that account; it does not prove the account was originally proofed properly.

### Verification Is Not Synonymous with Matching

A system can compare a face in a selfie with a photo on a document and return a similarity score. That score is a matching signal. It does not by itself prove the document is genuine, the image source is trustworthy, the person present is not spoofed, or the identity record belongs to the right person.

A proofing workflow must evaluate multiple types of evidence and context; never turn a single matching score into an absolute conclusion.

## 3. Attribute and Evidence Model

Proofing begins by defining the **identity claims** that need to be checked. Do not collect every possible attribute first and look for a use case later.

### Identity Attributes

Depending on the use case, attributes may include:

- Legal name or name recognized by the organization.
- Date of birth or required age bracket.
- Residential address or contact address.
- Employee ID, student ID, customer ID, or an organization-issued identifier.
- Issuing country/region of a document.
- Relationship with an organization, unit, or enterprise account.
- Service eligibility attributes, if required by policy.

An attribute can change over time. Name, address, and employment status can be updated; the system needs to record the source, verification timestamp, and change history rather than treating proofing data as permanently true.

### Types of Evidence

| Evidence Type | What It Can Help Verify | Limitations to Consider |
| --- | --- | --- |
| Document issued by an authoritative agency | Attributes on the document and linkage to the holder | Can be expired, forged, stolen, or unsuitable for the purpose |
| Authoritative data source | Matching attributes against authoritative records | Data can be stale, inaccurate, or fail to cover all groups |
| Organizational record | Employee/student/member relationship with the organization | Only proves status within the scope managed by the source system |
| In-person verification | Observing the person and evidence in a controlled process | Depends on training, procedures, and forgery detection capability |
| Remote video/photo | Supports presence checks and visual comparison | Vulnerable to replay, deepfakes, camera injection, and algorithmic bias |
| Biometrics | Matching characteristics of the participant against a reference sample | Not standalone proof of legal identity; carries privacy and error risks |
| Verified contact channel | Proves access to a mailbox/phone number | Does not by itself prove real-world identity or legal ownership |
| Digital certificate/signature | Links a public key to a certificate and proof of private-key control | Depends on the CA, certificate purpose, key lifecycle, and issuance process |

A piece of evidence can be reliable for one attribute yet insufficient for another. For example, mailbox verification can prove the user controls that email at the current moment; it does not by itself prove date of birth or nationality.

### Evidence Has Source and Timestamp

Each piece of evidence should carry minimal metadata:

- Type and issuing source.
- The attributes the evidence was used to verify.
- Collection timestamp and verification timestamp.
- Verification method and workflow version.
- Result, rejection reason, or permissible trust level to store.
- Person or service that made the decision.
- Validity period and conditions requiring re-verification.

Do not store multiple copies of document photos or biometric data just because you can. If only the proofing result and audit trail are needed, consider discarding raw originals after the necessary period in accordance with policy and law.

## 4. Evaluating Evidence Quality

Evidence must be evaluated across multiple dimensions. A clear-looking document does not mean it is genuine; a trusted data source does not mean a record was updated recently.

### Evaluation Dimensions

1. **Authenticity:** Was the evidence issued by a recognized source? Are there signs of forgery, alteration, or fabrication?
2. **Validity:** Is the document/certificate still valid and appropriate for the intended use?
3. **Integrity:** Was the content altered during collection or transmission?
4. **Accuracy:** Do the attributes match the source or the person being represented?
5. **Source authority:** Does the issuing organization have authority to attest to that attribute?
6. **Freshness:** Is the data recent enough for the decision being made?
7. **Binding:** Is the participant properly bound to the evidence?
8. **Purpose fit:** Does the evidence actually prove what the process requires?

### Document Checks

A document inspection workflow may examine:

- Whether the document type is accepted for the use case.
- Issuing authority name, issuing country/region, and format.
- Expiration date, issue date, and required fields.
- Signs of photo tampering, content splicing, unusual fonts, or inconsistent data.
- Check digits, machine-readable zone (MRZ), barcodes, or electronic verification mechanisms if supported by the document.
- Consistency across attributes and independent sources.
- Whether the evidence belongs to the person participating in the workflow.

Do not rely on a single visual signal to draw a conclusion. Document checking needs to combine the document type profile, issuing source, and exception-handling procedures.

### Data-Source Matching

A data source used for matching needs an owner, scope of authority, update frequency, and error-correction process. For example:

- An HR system can confirm employee ID and employment status.
- A university system can confirm student ID and enrolled program.
- An authoritative agency database can confirm certain civil attributes under applicable law.
- A service provider can confirm a customer was proofed under a specific profile, but the relying party needs to know the profile, timestamp, and trust source.

Do not treat an attribute appearing in multiple databases as independent evidence if those databases all copy from the same faulty origin.

## 5. End-to-End Identity Proofing Workflow

A general workflow can be divided into the following stages:

1. **Define purpose:** identify the service, attributes, and required assurance level.
2. **Collect claims:** collect minimal attributes and disclose the processing purpose.
3. **Collect evidence:** receive appropriate documents, data sources, or in-person evidence.
4. **Validate evidence:** check issuing source, validity, integrity, and signs of tampering.
5. **Verify claimant:** check that the participant is linked to the evidence using an appropriate method.
6. **Resolve identity:** match and determine the right identity record, avoiding duplicates or mis-merging.
7. **Evaluate risk:** assess fraud signals, discrepancies, and the achieved assurance level.
8. **Make decision:** accept, request additional evidence, route to review, or reject.
9. **Bind identity:** create the link between the proofed profile and the internal account/subject.
10. **Enroll authenticators:** register passkeys, security keys, MFA, or credentials per policy.
11. **Notify and audit:** notify the result via an appropriate channel and record an audit event.
12. **Maintain lifecycle:** handle attribute changes, evidence expiration, suspected fraud, and update requirements.

### Workflow Diagram

```mermaid
flowchart TD
    A["Start registration / proofing"] --> B["Define purpose and required attributes"]
    B --> C["Collect claims and evidence"]
    C --> D["Validate source, validity, and integrity"]
    D --> E["Bind claimant to evidence"]
    E --> F["Match and resolve identity record"]
    F --> G{"Sufficient evidence and no material conflicts?"}
    G -- "Yes" --> H["Record proofing result and binding"]
    H --> I["Enroll authenticator"]
    I --> J["Create account/allow use per policy"]
    G -- "Insufficient" --> K["Request additional evidence or review"]
    K --> C
    G -- "Failed" --> L["Reject / route to appeals workflow"]
    L --> M["Audit and notify securely"]
    J --> M
```

States can be stored separately, such as **INITIATED**, **EVIDENCE_PENDING**, **VALIDATING**, **REVIEW_REQUIRED**, **PROOFED**, **REJECTED**, **EXPIRED**, and **REVOKED**. Only the PROOFED state per policy should be allowed to proceed to binding or enrollment. An existing account should not automatically transition to proofed simply because a user completes a sign-in step.

## 6. Identity Resolution: Avoiding Duplicates and Mis-Merges

**Identity resolution** determines which identity record a set of attributes/evidence corresponds to. This is challenging when data can be inconsistent:

- A person may change their name or address.
- Multiple people share the same full name and date of birth.
- Source data has typos or different transliteration rules.
- A person has multiple identifiers across different organizations.
- An old record may have been closed, merged, or had its identifier reused.
- A synthetic identity may combine real attributes from multiple people.

### Do Not Use a Weak Attribute as a Unique Key

Name, email, phone number, or address is usually insufficient to uniquely identify a person. Identifiers are also unique only within a specific issuer or organization scope; store the namespace/source.

An internal model can use:

- **subjectId:** random, stable internal identifier.
- **sourceSystem:** system that issued the record.
- **sourceIdentifier:** identifier within the source system's scope.
- **verifiedAttributes:** verified attributes with source and timestamp.
- **proofingRecordId:** proofing decision record.
- **status:** identity and account status.
- **createdAt, updatedAt, lastReviewedAt:** lifecycle timestamps.

Do not use a document number or email as a cross-system primary key. If a source reissues or reuses identifiers, define rules to distinguish old and new records.

### Handling Conflicting Data

If the name on a document differs from the name in an organizational record, do not automatically pick one side and overwrite the other. Classify the discrepancy:

- Formatting or transliteration differences that can be normalized.
- Legal name change.
- Out-of-date data source.
- Inconsistent evidence or signs of tampering.
- Possible confusion between two different people.

Depending on severity, request additional evidence, consult a more authoritative source, or route to manual review. Decisions require a reason and an appeals path for legitimate users.

## 7. Identity Verification: Linking the Participant to Evidence

Verification checks whether the person participating in the workflow is the person represented by the evidence. The method depends on the evidence type and assurance level.

### In-Person

Trained staff can inspect original documents, observe the applicant, and apply verification procedures. This requires:

- Document inspection instructions per document type.
- Training on forgery detection and exception handling.
- Access control over the proofing area and equipment.
- Auditing of decisions and the staff performing them.
- Procedures to assist people with disabilities or those unable to use documents in the standard manner.

Physical presence does not automatically guarantee all information is accurate; staff must still verify the evidence and issuing source.

### Remote Proofing

Remote proofing can use a camera, mobile app, document scan, live video, or electronic data sources. Risks include:

- Replayed photos/videos from a previous session.
- Deepfakes or face swaps.
- Camera injection, virtual cameras, or compromised devices.
- Fake documents created with editing tools.
- Attacks on OCR APIs, vendors, or evidence transmission channels.
- A remote helper controlling the session on behalf of the claimant.
- Biometric data exposure or misuse.

Controls can include:

- Per-session random challenges, rejecting uploaded videos without origin checks when policy requires live capture.
- Liveness/presentation-attack detection conforming to appropriate standards and testing.
- Capture path integrity checks and device/camera injection detection.
- Document verification and matching against authoritative sources.
- Encryption in transit/at rest, restricted access, and retention limits.
- Human review for uncertain, anomalous, or high-impact outcomes.
- Vendor oversight covering data flows, processing locations, and deletion practices.

Liveness detection is not standalone proof that the person holds the claimed identity. It only helps assess whether a live person is present and mitigates certain presentation attacks. Deepfakes, replays, and camera injection must be addressed in the threat model.

### Biometrics and Limitations

Matching a face or fingerprint can help bind a claimant to a reference sample. However, biometrics:

- Are not secrets that can be easily rotated like passwords.
- Have false accept and false reject error rates.
- Can be affected by lighting, cameras, age, disabilities, or personal traits.
- Can perform differently across demographic groups.
- Require consent mechanisms, protection, purpose limitation, and deletion under law.
- Do not by themselves prove a document's issuing source or legal identity ownership.

Appropriate alternatives must be available for users who cannot or choose not to use biometrics, within the service's assurance boundaries.

## 8. Risk Evaluation and Exception Handling

A proofing decision should not have only two states, "match" and "no match." It may need to distinguish:

- Evidence is sufficient and consistent.
- Evidence is missing but can be supplemented.
- Unable to verify because an upstream source is temporarily failing.
- Conflicting data requiring review.
- Strong fraud signals present.
- Evidence is expired or unsuitable for the use case.
- User requires an alternative method for accessibility.

### Risk Signals

Signals may include:

- Multiple submissions of the same document for different identities.
- A device or network source generating an abnormal volume of proofing attempts.
- Document information mismatching the issuing source.
- Signs of tampering or camera injection.
- Attributes matching confirmed fraudulent profiles.
- Immediate requests to change identity attributes right after proofing.
- Repeated failures at the same step or automated behavior.

IP, device, location, or risk scores do not by themselves prove identity. They are decision-support signals; avoid rejecting users solely for a shared IP, older device, or unusual location without appropriate evaluation.

### Policy-Based Decisions

A system can apply:

- **Accept:** evidence satisfies policy with no material conflicts.
- **Step-up / additional evidence:** requires an additional source or verification method.
- **Manual review:** automated results are inconclusive or require evaluation by an authorized person.
- **Defer:** verification source is temporarily unavailable; hold in pending state without granting excess privileges.
- **Reject:** evidence is invalid or fails requirements.
- **Appeal / remediation:** allow the user to correct data, provide alternative evidence, or appeal.

Do not treat a data provider's technical error as a fraud conclusion. When a source is unavailable, keep the state unverified and allow safe retries.

## 9. Assurance Levels: IAL, AAL, and FAL

In some digital identity frameworks, three assurance dimensions are distinguished:

- **Identity Assurance Level (IAL):** confidence that the real-world or claimed identity has been properly proofed.
- **Authentication Assurance Level (AAL):** confidence in the user authentication process at access time, based on authenticators and protocols.
- **Federation Assurance Level (FAL):** assurance in the transmission of authentication/attribute assertions between an IdP and a relying party.

These three dimensions are related but do not replace one another.

| Scenario | IAL | AAL | FAL |
| --- | --- | --- | --- |
| User strongly proofed but signs in with a weak password | Can be high | Can be low | Not necessarily related |
| User has a phishing-resistant passkey but account was created with self-asserted info | Can be low | Can be high | Depends on federation |
| IdP has strong proofing and authentication but RP receives assertions without proper protection | Can be high | Can be high | Low or failing |
| Workload has a valid mTLS certificate | Does not define user IAL | Not end-user AAL | Does not define FAL |

Do not infer high AAL from high IAL. Having thoroughly proofed a person does not make their password a strong authenticator. Similarly, a strong passkey does not by itself prove the registrant's initial identity is accurate.

A specific IAL depends on the standard, version, evidence types, verification methods, and operational processes. Do not assign an IAL label solely because a document was photographed or facial recognition was used; map against the profile and requirements of the applicable standard.

## 10. Binding Proofing Results to Accounts and Authenticators

Once a decision is reached, the system must bind the proofing result to a specific subject/account. Improper binding can render the entire proofing step meaningless.

### Binding Workflow

1. Generate a unique `proofingRecordId` for the proofing transaction.
2. Store an internal subject ID or create a new subject after identity resolution completes.
3. Record necessary evidence references, sources, timestamps, methods, and results.
4. Bind the subject to the account under duplicate-prevention and account-linking rules.
5. Require the claimant to complete authenticator enrollment within a time-bounded flow.
6. Verify enrollment and associate the credential with the correct subject/account.
7. Notify of account creation or credential addition via an appropriate contact channel.
8. Record an audit event containing actor, timestamp, policy version, and correlation ID.

### Proofing and Authenticator Enrollment Are Two Separate Steps

A person can pass proofing without yet enrolling a passkey. A person can also enroll an authenticator without having completed proofing. These two states should not be treated as equivalent.

For example, if support staff creates an account before proofing completes, the system must keep the account in a restricted state. Do not grant access to sensitive data simply because a password or passkey exists.

### Attribute Changes After Proofing

When a user changes their name, address, or organizational info:

- Identify which attributes require new evidence.
- Record the source and update timestamp.
- Retain necessary change history for auditing.
- Do not change the subject ID merely because name or email changed.
- If the change affects eligibility or permissions, re-evaluate authorization.
- If there are signs of takeover, require reauthentication/step-up before updating.

## 11. Identity Lifecycle and Re-Proofing

Proofing is not an event that makes every attribute permanently true. Some attributes need re-checking upon changes or after a policy-defined interval.

Situations that may require re-proofing:

- Documents or evidence expire per service requirements.
- The user requests a change to material legal attributes.
- Discrepancies arise between internal records and authoritative sources.
- The organization changes data sources or required assurance levels.
- Initial evidence is discovered to be forged or the proofing workflow had a flaw.
- The account shows takeover signals and requires re-verification of identity ownership.
- Regulations or contracts require periodic proofing updates.

Re-proofing must have a clear purpose and data limits. Do not ask users to re-submit full identity documents on every sign-in or password change.

### Revoking Proofing Results

If an initial decision is found to be based on forged evidence or incorrect mapping, the system must:

- Mark the proofing record as revoked or under investigation.
- Evaluate accounts, credentials, and sessions created from that result.
- Temporarily restrict privileges commensurate with risk; do not delete the audit trail.
- Notify responsible teams and the user according to procedure.
- Revoke sessions/tokens/credentials if needed.
- Fix the subject/account linkage and address accessed resources.
- Record the reason, evidence, and decision approver.

Revoking proofing is a decision about the trustworthiness of the identity profile. It may entail suspending the account, but must follow policy, law, and appeals procedures.

## 12. Privacy, Data Protection, and Fairness

Identity proofing can process highly sensitive data: document images, ID numbers, addresses, videos, biometric templates, and data from authoritative sources. Security design must incorporate privacy from the start.

### Data Minimization Principles

- Collect only attributes needed for the proofing purpose.
- Clearly disclose what data is collected, why, who processes it, and how long it is retained.
- Separate evidence data from application profiles whenever possible.
- Encrypt in transit and at rest; manage keys independently from the data.
- Enforce role-based access control and log audits when evidence is accessed.
- Mask unnecessary ID numbers/attributes in UIs and logs.
- Set retention limits and deletion/anonymization mechanisms compliant with law.
- Govern sub-processors, storage locations, and cross-border data transfers.
- Do not repurpose proofing data for advertising, analytics, or model training without proper legal basis and notice.

### Fairness and Accessibility

Documents vary by country, age, residency status, and personal circumstances. Some people lack standard documents, lack a smartphone, have low-quality cameras, or cannot use biometrics.

The workflow should:

- Provide alternative methods of equivalent assurance where possible.
- Support people with disabilities and those needing assistance.
- Provide a manual review path with clear criteria.
- Measure false reject/false accept rates across groups in compliance with law and privacy.
- Avoid turning algorithmic error into a fraud conclusion.
- Allow correction of source data or appeals when results are inaccurate.
- Explain reasons at a level helpful to the user without disclosing details that help attackers evade controls.

## 13. Java Example: Modeling Proofing Decisions

The example below models a decision from evidence results already evaluated by specialized verifiers. It does not itself read documents, recognize faces, query authoritative databases, or compute fraud scores.

```java
import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;

enum ProofingStatus {
    INITIATED,
    EVIDENCE_PENDING,
    REVIEW_REQUIRED,
    PROOFED,
    REJECTED,
    EXPIRED,
    REVOKED
}

enum EvidenceType {
    GOVERNMENT_DOCUMENT,
    AUTHORITATIVE_RECORD,
    ORGANIZATION_RECORD,
    IN_PERSON_CHECK,
    REMOTE_VIDEO,
    BIOMETRIC_MATCH,
    DIGITAL_CERTIFICATE
}

enum EvidenceResult {
    VALID,
    INVALID,
    INCONCLUSIVE,
    UNAVAILABLE
}

record EvidenceAssessment(
        EvidenceType type,
        EvidenceResult result,
        Set<String> verifiedAttributes,
        String sourceId,
        Instant checkedAt
) {}

record ProofingPolicy(
        Set<EvidenceType> acceptedTypes,
        Set<String> requiredAttributes,
        int minimumIndependentSources
) {}

record ProofingDecision(
        ProofingStatus status,
        String reasonCode,
        List<EvidenceAssessment> assessments,
        Instant decidedAt
) {}

class IdentityProofingService {

    ProofingDecision decide(
            ProofingPolicy policy,
            List<EvidenceAssessment> assessments,
            Instant now) {

        if (policy == null || assessments == null || now == null) {
            return new ProofingDecision(
                    ProofingStatus.REVIEW_REQUIRED,
                    "MISSING_DECISION_CONTEXT",
                    assessments == null ? List.of() : assessments,
                    now
            );
        }

        boolean invalidEvidence = assessments.stream()
                .anyMatch(a -> a.result() == EvidenceResult.INVALID);

        if (invalidEvidence) {
            return new ProofingDecision(
                    ProofingStatus.REJECTED,
                    "INVALID_EVIDENCE",
                    assessments,
                    now
            );
        }

        boolean unresolved = assessments.stream()
                .anyMatch(a -> a.result() == EvidenceResult.UNAVAILABLE
                        || a.result() == EvidenceResult.INCONCLUSIVE);

        if (unresolved) {
            return new ProofingDecision(
                    ProofingStatus.REVIEW_REQUIRED,
                    "EVIDENCE_NOT_CONCLUSIVE",
                    assessments,
                    now
            );
        }

        Set<EvidenceType> validTypes = assessments.stream()
                .filter(a -> a.result() == EvidenceResult.VALID)
                .map(EvidenceAssessment::type)
                .filter(policy.acceptedTypes()::contains)
                .collect(java.util.stream.Collectors.toSet());

        Set<String> attributes = assessments.stream()
                .filter(a -> a.result() == EvidenceResult.VALID)
                .flatMap(a -> a.verifiedAttributes().stream())
                .collect(java.util.stream.Collectors.toSet());

        long independentSources = assessments.stream()
                .filter(a -> a.result() == EvidenceResult.VALID)
                .map(EvidenceAssessment::sourceId)
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .count();

        boolean enoughEvidence =
                !validTypes.isEmpty()
                && attributes.containsAll(policy.requiredAttributes())
                && independentSources >= policy.minimumIndependentSources();

        if (!enoughEvidence) {
            return new ProofingDecision(
                    ProofingStatus.EVIDENCE_PENDING,
                    "REQUIRED_EVIDENCE_MISSING",
                    assessments,
                    now
            );
        }

        return new ProofingDecision(
                ProofingStatus.PROOFED,
                "POLICY_SATISFIED",
                assessments,
                now
        );
    }
}
```

This is an instructional example of decision structure, not a complete proofing policy or production code. Source IDs must represent genuinely independent sources; two APIs copying the same database are not two independent sources. In practice, you must check freshness, authenticity, claimant binding, attribute conflicts, risk signals, policy version, account state, and reviewer permissions. Do not treat a list of valid evidence as sufficient if the evidence does not prove the right attributes or is not bound to the participant.

### Proofing Record Data Model

A record can store conceptual fields:

```json
{
  "proofingRecordId": "opaque-random-id",
  "subjectId": "internal-subject-id",
  "status": "PROOFED",
  "policyVersion": "identity-proofing-v1",
  "assurance": {
    "ial": "policy-defined-level",
    "decidedAt": "2026-11-22T00:00:00Z"
  },
  "evidenceReferences": [
    {
      "type": "ORGANIZATION_RECORD",
      "source": "authoritative-system",
      "verifiedAttributes": ["employeeId", "employmentStatus"],
      "checkedAt": "2026-11-22T00:00:00Z"
    }
  ],
  "decision": {
    "reasonCode": "POLICY_SATISFIED",
    "reviewer": "service-or-authorized-reviewer"
  }
}
```

This is an illustrative schema, not a standard format. Do not put document photos, full ID numbers, videos, or raw biometric data into audit records merely for convenience. Evidence references should point to a protected store with separate access control and retention policies.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting only self-asserted user data | Attackers create fake identities or use others' data | Evaluate evidence appropriate to purpose and risk |
| Treating email/SMS OTP as full proofing | Only proves channel access, not legal identity | Limit what the evidence means and combine appropriate sources |
| Assuming document photo alone suffices | Photos can be edited, forged, or taken from someone else | Verify issuer, validity, integrity, and claimant binding |
| Relying solely on face match | Similarity score is misinterpreted as identity proof | Combine evidence checks, liveness, and authoritative sources |
| Confusing proofing with authentication | Successful login is treated as a proofed identity | Store proofing state separately from session state |
| Using email/name as the subject key | Collisions, changes, or reuse cause mis-merging | Use a stable subject ID and source namespace |
| Combining data from dependent sources | Believing you have independent evidence when all share one origin | Analyze lineage and independence of sources |
| Having no review state | Ambiguous results are auto-accepted or auto-rejected | Provide pending/review/defer and exception-handling paths |
| Ignoring conflicting data | Wrong identity binding | Classify discrepancies, collect additional evidence, or review |
| Treating a risk score as identity | IP/device signals cause false positives or false negatives | Use risk signals as support, not in place of evidence |
| Not binding proofing to the account | Person A's evidence gets attached to account B | Use transaction ID, subject ID, and atomic binding |
| Successful proofing auto-grants broad privileges | Wrong identity can access resources beyond purpose | Separate authorization by role/resource/tenant |
| Not managing evidence lifecycle | Stale attributes are treated as always accurate | Store source/time/freshness and re-proof when needed |
| Storing photos/videos indefinitely | Sensitive data breach causes severe impact | Data minimization, encryption, retention/deletion |
| Having no alternative method | Legitimate users excluded due to devices, documents, or disabilities | Controlled alternative channels and manual review |
| Trusting a vendor without assessment | Unknown sources, error rates, and data handling practices | Vendor due diligence, contracts, audits, and testing |
| Not revoking flawed proofing | Accounts created from fake evidence keep operating | Revoke proofing record; evaluate sessions/credentials/privileges |

## 15. Identity Proofing Test Matrix

| Case | Input / Action | Expected Result |
| --- | --- | --- |
| Valid evidence | Trusted source, sufficient attributes, claimant binding passes | Proofing passes per policy |
| Expired document | Evidence past accepted validity period | Reject or request new evidence |
| Untrusted issuer | Document from outside allowlist | Reject evidence |
| Tampered document | Integrity checks detect editing | Reject or route to review |
| Attribute mismatch | Name/DOB mismatches authoritative source | Review or request supplemental evidence |
| Multiple matching records | Resolution returns multiple candidate subjects | Do not auto-pick; route to review |
| Verified email with no other evidence | Claimant controls mailbox | Record channel control only; do not conclude proofing passed |
| Replayed video | Reuse video/photo from prior flow | Detect or reject per policy |
| Camera injection | Fake feed injected into capture path | Controls detect or route to review |
| Deepfake/liveness anomaly | Uncertain PAD result | Do not auto-accept; handle per risk policy |
| Authoritative source temporarily unavailable | Cannot query due to outage | Defer/pending, do not conclude fraud |
| Non-independent evidence | Two sources copying same underlying record | Do not count as two independent sources |
| Wrong subject binding | A's proofing record attached to account B | Transaction rejected; no privileges granted |
| Proofing incomplete | New account still in pending state | Do not grant privileges requiring proofing |
| Account suspended | Prior proofing passed but account is suspended | Do not open access |
| Re-proofing name change | Valid new evidence provided | Update attribute with audit, preserve subject identity |
| Revoked proofing record | Forged evidence discovered after enrollment | Evaluate and revoke sessions/credentials/privileges per policy |
| Biometric false reject | Legitimate user fails match due to capture conditions | Provide alternative method or manual review |
| Unauthorized evidence access | Staff without role opens photo/video | Deny and log audit |
| Data deletion request | Retention purpose ended per policy | Delete/anonymize evidence per legal obligations and keep minimal required audit |

Beyond unit tests, perform integration testing with real data sources in test environments, latency/outages, retries, concurrent requests, duplicate submissions, forged vendor callbacks, key rotation, evidence store permissions, and retention deletion. Do not use real documents, ID numbers, or real biometric data in fixtures without proper basis and safeguards.

## 16. Identity Proofing Design Checklist

Before launching a proofing workflow, answer:

1. **Purpose:** Why is proofing needed and which resources/actions depend on the result?
2. **Claims:** Which attributes are truly needed? Which can be omitted?
3. **Evidence:** Which source is authoritative for each attribute? Are they independent and fresh enough?
4. **Validation:** Are authenticity, validity, integrity, issuer, expiry, and purpose checked?
5. **Claimant binding:** How do you determine the participant is connected to the evidence?
6. **Resolution:** How do you prevent duplicates, wrong subjects, mis-linking, or synthetic identities?
7. **Remote channel:** Are there defenses against replay, deepfakes, camera injection, and device spoofing?
8. **Assurance:** What IAL is required? Are AAL and FAL clearly separated?
9. **Decision:** Are accept, pending, review, defer, reject, and appeal states defined with clear reasons?
10. **Binding/enrollment:** How are proofing results atomically bound to subject/account and authenticators?
11. **Privacy:** Which evidence is stored, who accesses it, and how are retention and deletion handled?
12. **Fairness:** Are there alternative methods, accessibility support, and appropriate error-rate measurements?
13. **Lifecycle:** When attributes change, evidence expires, or proofing is revoked, how are sessions/credentials/privileges handled?
14. **Operations:** Are auditing, vendor oversight, incident response, and periodic testing in place?

## 17. Applied Exercise

A financial services platform allows opening accounts online. The current workflow only asks users to enter name, date of birth, email, and phone number. The system sends an OTP to the email, then treats the account as proofed. The app lets users view account info and transfer money. When users forget their password, they only need an OTP via the same email to reset it.

**Tasks:**

1. Distinguish what email OTP proves and what the current workflow fails to prove.
2. Identify the identity attributes needed for the service and select evidence based on risk/regulations.
3. Design the workflow for collection, validation, claimant verification, identity resolution, and binding.
4. Propose remote proofing controls against forged documents, replay, deepfakes, and camera injection.
5. Distinguish the IAL of proofing from the AAL of sign-in and the assurance needed for transactions.
6. Design pending/review/reject/appeal states, retention, and alternative methods for users unable to use biometrics.
7. Fix recovery so email OTP does not become a single bypass around proofing/MFA.
8. Write tests for forged documents, duplicate data, source outages, wrong subject binding, account suspension, and false rejects.

**Self-assessment hints:** No single piece of evidence fits every purpose. Email OTP proves access to the email at check time. Identity proofing must evaluate attributes, sources, authenticity, claimant binding, and resolution. Authentication checks subsequent authenticator control; authorization decides what an authenticated party can do. Recovery must maintain commensurate assurance without creating a weaker bypass.

---

**Key takeaways:** Identity proofing is the process of establishing a trusted basis for an identity profile by **defining claims, evaluating evidence, verifying the claimant, resolving the right record, and binding the result to a subject/account**. It differs from authentication and authorization. A good workflow selects evidence by risk, handles exceptions and appeals, protects sensitive data, supports diverse users, and manages results across the full lifecycle.
