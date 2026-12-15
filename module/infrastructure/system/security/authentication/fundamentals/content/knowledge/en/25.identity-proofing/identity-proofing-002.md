# Attribute Collection

## 1. What is Attribute Collection in Identity Proofing?

**Attribute collection** is the process of obtaining the information needed to establish and evaluate an identity within an **identity proofing** workflow. Attributes may include full name, date of birth, address, identifiers, contact information, or other data required for a specific purpose. Data sources may be self-asserted by the user, extracted from documents/evidence, verified with an authoritative source, or received from a trusted identity provider.

Identity proofing aims to assess whether a person exists and whether the person executing the workflow has a sufficiently trustworthy connection to the claimed identity. Collecting data is only one part of the process. Having a user enter a name and date of birth **does not by itself prove** those attributes are accurate; receiving a document image does not yet prove the document is genuine or that the sender is the subject named on it.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, attribute collection is a foundational step to understanding the link between identity, credentials, authentication, account linking, and recovery. A good process must clearly define what needs to be known, where to obtain it, how to check it, how long to keep it, and where the results are used. Collecting too much data increases privacy risks and breach impact; collecting insufficient or off-purpose data can lead to mis-merging people, opening fake accounts, or wrongly rejecting legitimate users.

After this lesson, learners can:

- Distinguish attributes, identifiers, evidence, and credentials.
- Define a minimal attribute set based on purpose and risk level.
- Evaluate data sources and the trustworthiness of each attribute.
- Distinguish capture, validation, and verification.
- Record data provenance, timestamps, freshness, and verification results.
- Handle differences in names, addresses, dates of birth, and inconsistent data.
- Protect personal data, limit retention, and design attribute correction/update workflows.
- Recognize identity fraud, synthetic identities, and weaknesses in remote collection.

## 2. Attributes, Identifiers, Evidence, and Credentials

These concepts are related but not interchangeable:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Attribute** | A piece of information describing a subject | Full name, date of birth, address, email |
| **Identifier** | A value used to distinguish or look up a record/subject within a scope | Customer ID, case number, subject ID |
| **Evidence** | A document, source, or signal used to support verifying attributes/identity | Government-issued document, data from an authoritative source |
| **Credential** | An object/secret/means a subject uses to prove control during authentication | Password, passkey, security key, certificate |
| **Identity record** | Internal identity record containing attributes and related metadata | User profile linked with verified attributes |

For example: email is a contact attribute. When a user clicks an email verification link, the system has evidence they controlled the mailbox at that moment. This **does not by itself prove** they are the person whose legal name corresponds to the email. Similarly, an OTP sent to a phone number proves access to the code-receiving channel at a point in time, not the legal identity of the recipient.

A passkey proves control of the private key corresponding to a credential registered for a relying party. It does not by itself confirm the user's date of birth, address, or legal identity. Identity proofing and authentication solve two different questions, even though a product may combine them in a single user journey.

## 3. Start with Purpose: Which Attributes Should Be Collected?

Before building a form or integrating a data source, write down the exact purpose to achieve. Every attribute must have a specific reason for use.

For example:

- Creating a content-reading account may only need a sign-in identifier and a contact method.
- Opening an account with financial transactions may require additional regulatory attributes, identity checks, and appropriate risk evaluation.
- Granting employee access may require employee ID, department, employment status, and confirmation from the HR system.
- Issuing a professional certificate may require the name on the certificate, certificate ID, and confirmation from the issuing organization.

Do not request date of birth, document number, home address, or face photo simply because those fields exist in a form template. Determine whether each attribute is necessary for decisions, legal obligations, account safety, or operations.

### 3.1. Data Minimization

**Data minimization** means collecting only data that is adequate, relevant, and necessary for the defined purpose. This principle reduces the amount of data exposed in a breach, lowers storage costs, and helps users understand why the system needs information.

Ways to apply it:

- Only request truly necessary fields; do not mark every field as required.
- If you only need to know whether a user meets an age threshold, consider receiving an "age threshold met" result from a trusted source instead of storing full date of birth, when regulations and design allow.
- If you only need address confirmation, consider storing the verified status/address and verification source instead of retaining copies of utility bills long term.
- If you only need to verify a document, do not store both front/back images by default after the workflow completes.
- Do not collect document numbers, biometrics, or family details "just in case" without a clear purpose.
- Separate data legally/policy-mandated from optional data used for user experience.

Data minimization does not mean skipping necessary evidence. For high-risk purposes or legal obligations, a larger dataset may be needed; that decision must be documented, access-restricted, and given an appropriate retention period.

### 3.2. Purpose and Attribute Matrix

| Purpose | Attributes That May Be Needed | Question to Answer |
| --- | --- | --- |
| Basic account creation | Display name, email, or phone number | Is real-world identity verification needed, or only a contact identifier? |
| Account recovery | Backup credential, verified contact channel, relevant account history | Is recovery evidence trustworthy enough without creating a weak bypass? |
| Age check | Threshold result, or date of birth when truly needed | Can stored data be reduced? |
| Internal workforce | Employee ID, employment status, department | Which HR system is the authoritative source? |
| Accounts with KYC requirements | Attributes and evidence per applicable regulation | Which legal requirements are mandatory and what is the retention period? |
| Certificate issuance | Name, record ID, issuing unit details | How to verify directly with the issuer? |

This table is a design example. The actual attribute set depends on purpose, applicable law, service type, and risk level; do not use this table as a mandatory collection list for every product.

## 4. Attribute Classification and Sensitivity

Not all attributes share the same sensitivity level or verification value.

| Category | Examples | Notes |
| --- | --- | --- |
| **Descriptive attributes** | Full name, display name, date of birth | Can change or have multiple variants |
| **Official identifiers** | Document number, agency-issued ID | High risk if exposed or used for impersonation |
| **Contact attributes** | Email, phone number, mailing address | Must distinguish asserted info from channel control |
| **Relationship/context attributes** | Department, role, representative relationship | Needs an authoritative source and effective period |
| **Biometric attributes** | Face photo, fingerprint template, voice | Highly sensitive; cannot be rotated like a password |
| **Technical/risk attributes** | Device, IP, session signals, estimated location | Supporting signals; do not by themselves prove identity |

### 4.1. Separating Self-Asserted from Verified Information

Do not store a single email field and assume its value is always accurate and verified. Represent state explicitly:

- Value asserted by the user.
- Value confirmed by a source.
- Verification status.
- Source and verification timestamp.
- Scope of use and expiration time, if any.

For example, an email address can be in an unverified state and transition to verified once the user completes a verification challenge. If the user changes their email, the new value requires a separate verification; the old status does not carry over automatically to the new email.

### 4.2. Values Can Change Over Time

Legal names can change, addresses can become stale, phone numbers can be reassigned to someone else, and employment status can terminate. Therefore, an attribute verified at time T is not necessarily valid at time T+n.

For each important attribute, determine:

- Is it stable or frequently changing?
- Which source can update it when it changes?
- When does it need re-verification?
- How long can it be relied upon?
- When a discrepancy is found, how are the record and dependent permissions handled?

## 5. Collection Sources and Trust Levels

Data sources directly impact identity proofing quality. Evaluate **which source issued or knows the attribute**, how the data reaches the system, and the likelihood of spoofing.

| Source | Examples | Strengths | Limitations |
| --- | --- | --- | --- |
| **Self-asserted** | User enters name/DOB | Easy to collect, low friction | No independent verification |
| **Document evidence** | Government/organization-issued ID | May contain multiple attributes and security features | Can be forged, expired, altered, or belong to someone else |
| **Authoritative source** | Official database or issuing organization | Can confirm attributes directly | Requires access rights, legality, quality, and freshness |
| **Trusted identity provider** | Federated identity provider | Can return proofed results per profile | Must evaluate issuer, assurance, claims, and liability |
| **In-person proofing** | Staff inspects documents and subject directly | Can handle complex cases | Resource-intensive; still subject to errors/insider risk |
| **Contact-channel challenge** | Email link, SMS OTP, verification call | Confirms channel access | Does not by itself prove legal identity |
| **Organizational source** | HR, school, membership management system | Suitable for verifying organizational relationships | Only trustworthy within the scope and timing the source manages |

No single source ranking applies to all attributes. HR may be authoritative for employment status but not for legal date of birth. A mobile carrier can provide subscriber signals but does not automatically confirm the person holding the phone is the subject of a specific profile.

### 5.1. Evaluating an Authoritative Source

Before integrating a source, know:

1. Who is responsible for issuing or maintaining the data?
2. Which attributes is the source authoritative for?
3. When is the data updated and what is the latency?
4. Can integrity, issuer, and transport channel be verified?
5. Are there mechanisms for status lookup, error correction, or handling not-found data?
6. Do querying and storing results have proper legal basis, contracts, and notices?
7. How could the source be compromised, manipulated, or disrupted?

Do not infer an "official source" solely from a logo or domain name visible in a UI. Verify endpoints, certificates/connection channels, integration contracts, and issuers through governance processes.

### 5.2. Source Evidence and Per-Attribute Confidence

A document may attest to some attributes better than others. For example, a national ID may help verify name and date of birth per its issuance profile, while the printed address may be outdated. Evaluate results per attribute rather than attaching a blanket "fully verified" label to the whole profile.

## 6. Capture, Validation, and Verification

A collection workflow typically involves three distinct activities:

- **Capture:** obtaining data from the user, document, device, or external source.
- **Validation (evidence/format checking):** assessing whether the data has valid structure, is current, technically valid, and whether the issuing source is trustworthy.
- **Verification (subject matching):** assessing whether the person executing the process is the person associated with the attributes/identity on the evidence.

Terms may be defined in slightly different detail across standards or workflows. The critical point is never conflating the ability to read data with proving the data is accurate and belongs to the registrant.

~~~mermaid
flowchart TD
    A[Define purpose and required attributes] --> B[Capture: user / document / source]
    B --> C[Check format and completeness]
    C --> D[Validate evidence and issuer]
    D --> E[Verify subject bound to evidence]
    E --> F[Cross-check sources and handle discrepancies]
    F --> G[Record attributes + provenance + status]
    G --> H[Make policy-based decision]
    H --> I[Minimize storage, review, and delete on schedule]
~~~

### 6.1. Capture Is Not Proof

Suppose a user uploads a document photo. OCR extracts name, date of birth, and document number. OCR is only character recognition; results can err due to blur, layout, language, or lookalike characters. OCR does not verify the document is genuine and does not verify the uploader is the subject on the document.

A complete flow may need document validity checks, issuing source checks, matching the registrant against the document photo, and fraud risk handling. Each check must be recorded separately.

### 6.2. Document Validation

Depending on evidence type and channel, checks may include:

- Format, structure, required fields, and checksums if the identifier type has rules.
- Issuer, digital signature, QR code, or chip data when verifiable via trusted sources.
- Issue date, expiration date, and canceled/revoked status if a lookup source exists.
- Signs of photo editing, layering, metadata tampering, or image reuse.
- Consistency across fields and between front/back or pages of the document.

Passing a technical check does not guarantee the document belongs to the sender. Binding between the subject and the evidence must be checked according to risk level.

### 6.3. Subject Verification

The participant can be matched against the evidence via an in-person process, supervised video, policy-compliant photo matching, or other accepted method. If biometrics are used, evaluate accuracy, spoofing susceptibility, liveness/presentation attack detection, injection attacks, demographic disparities, and alternative paths.

Do not treat a face match or liveness result as absolute proof. It is one component of a multi-control process requiring thresholds, monitoring, inconclusive handling, and an appropriate review path.

## 7. Remote vs. In-Person Collection

### 7.1. In-Person

When proofing at a counter or face-to-face, staff can inspect the document and the presenter, ask clarifying questions, and handle exceptions. However, an in-person process still requires:

- Training staff on the limitations of each document type.
- Separating the collector, approver, and those permitted to edit records when risk requires.
- Recording the source, timestamp, and check results.
- Protecting document copies and capture/scan equipment.
- Procedures when a document is unreadable or a user cannot provide the default evidence type.
- Monitoring for anomalous insider behavior and out-of-duty data access.

Meeting in person does not eliminate forged documents, collusion, or human error.

### 7.2. Remote

Remote collection can use web/mobile to photograph documents, read NFC chips, check source data, match faces, or conduct video proofing. Risks include:

- Screen photos or printed photos used in place of physical documents.
- Deepfake videos or masks bypassing weak checks.
- Camera streams replaced by virtual cameras or injection.
- Rooted, hooked, or remotely controlled apps/devices.
- Genuine stolen documents used by someone else.
- Users being coached via social engineering during proofing.

Countermeasures can include chip/digital signature checks, random challenges, appropriate liveness, session and device controls, independent source checks, risk monitoring, and manual review. IP, device, or location signals should only be supporting signals; do not reject a person solely for using mobile data, a VPN, or an older device without clear risk basis.

## 8. Contact Attributes Are Not Identity

Email, phone number, and contact address are often collected to send notifications, verify access, or support recovery. Clearly document the type of evidence they provide.

| Attribute | Typical Challenge | What Can Be Concluded | What Cannot Be Concluded Alone |
| --- | --- | --- | --- |
| **Email** | Link or code sent to mailbox | User controlled the mailbox at verification time | Legal name or real-world identity |
| **Phone number** | SMS OTP or call | User accessed the code channel at that moment | User is legal subscriber or number was never reassigned |
| **Mailing address** | Letter/code sent to address | Able to receive mail at that address under check conditions | User owns the property |
| **Residential address** | Authoritative source or suitable evidence | Can support verifying residence as of time/profile | Address is always current if data is stale |

Phone numbers can be reassigned by carriers after a previous subscriber stops service. Emails can be shared mailboxes or forwarded. Therefore, these channels must be treated as contact attributes with their own lifecycle, not permanent identifiers.

## 9. Accuracy, Normalization, and Attribute Matching

Real-world data often lacks uniform spelling or formatting. Systems need to normalize for comparison while avoiding loss of critical information.

### 9.1. Names

Names may have different ordering, Vietnamese diacritics, middle names, aliases, changed names, transliteration, or source-system variations. Principles:

- Store the raw value as provided/read from the source.
- Optionally store a normalized form for search, without overwriting the raw value.
- Do not automatically strip diacritics or reorder names and conclude two people are the same.
- Support handling former names, current legal names, and display names by purpose.
- Use multiple attributes and evidence when resolving duplicate records.
- Provide workflows for typo correction and evidence-backed name updates.

Identical names do not prove two records belong to the same person; different names do not by themselves prove two records belong to two different people.

### 9.2. Dates and Addresses

Dates of birth should be stored as a date type if time-of-day is not needed; avoid converting a local date to a UTC timestamp and accidentally shifting the day. Addresses can vary structurally across countries, regions, and sources; do not assume every location has the same province/district/postal code structure.

For multi-format data, store the raw value, normalized value, conversion rule, and source. If normalization is uncertain, flag for review instead of guessing.

### 9.3. Matching and False Matches

When matching two sources, exact match, fuzzy match, or multi-attribute matching may be used. Fuzzy matching helps with minor typos but can mis-merge people with common names.

A matching decision should consider:

- Discriminating power of the attribute.
- Reliability and freshness of the source.
- Number of independent attributes matching together.
- Likelihood an attribute is shared or changed.
- Impact of false positives (mis-merging) and false negatives (failing to match).
- Thresholds for auto-accept, review, and rejection.

Do not use a single similarity score as an identity conclusion without evaluating calibration, test datasets, and impact across user groups.

## 10. Provenance: Recording Attribute Origin

A collected attribute needs accompanying information about its origin and processing. Storing only the final value leaves operations unable to know why the system trusts it or when re-verification is needed.

A provenance record may include:

| Metadata | Content |
| --- | --- |
| **Attribute name** | Attribute name, e.g., `date_of_birth` |
| **Value / reference** | Value or reference to secure storage |
| **Source type** | Self-asserted, document, authoritative source, IdP |
| **Source/issuer** | Providing organization or system |
| **Evidence reference** | Reference ID to evidence, not necessarily a copy |
| **Collected at** | Collection timestamp |
| **Verified at** | Verification timestamp |
| **Method** | Manual check, source API, digital signature, policy match |
| **Status** | Unverified, verified, disputed, expired, revoked, or equivalent |
| **Confidence/decision** | Result or trust level per defined model |
| **Expiry/review date** | When re-verification is needed, if any |
| **Actor/case ID** | Related system/staff and processing case |

Conceptual record example:

~~~json
{
  "attribute": "email",
  "value": "user@example.test",
  "source": "user_asserted",
  "status": "verified",
  "method": "one_time_link",
  "verified_at": "2026-11-22T05:00:00Z",
  "purpose": "account_contact"
}
~~~

This is an illustrative structure, not a standard schema. Do not put real personal data into logs or public test examples. If evidence contains sensitive data, metadata should reference a protected store rather than copying full documents into multiple systems.

### 10.1. Confidence Must Be Meaningful

If confidence scores are used, clearly define which source, method, freshness, and check results compute the score. Scores do not replace policy decisions. A value like "0.95" is meaningless without knowing calibration data, test sets, thresholds, and error rates.

Clear statuses such as `verified`, `pending`, `disputed`, and `expired` can be used instead of creating a false sense of precision with an unexplained number.

## 11. Handling Missing, Conflicting, and Changing Attributes

A source may return no data, data may conflict, or a user may enter information differing from a document.

A handling workflow should:

1. Identify which attribute is conflicting.
2. Compare source, authority, timestamp, and collection method.
3. Check for stale data, input typos, transliteration, or legal name changes.
4. Request the minimum necessary supplemental evidence.
5. Route unclear cases to review rather than rigidly picking a source by fixed precedence.
6. Record the decision, reason, and approving person/system.
7. Inform the user how to correct data or appeal if the decision affects access.

Do not overwrite a prior value with a new one without keeping necessary history. For critical attributes, retain controlled change history to support auditing, takeover detection, and dispute investigation.

### 11.1. Attribute Changes After Proofing

Changing email, phone number, name, address, or identifier info can affect account recovery and account linking. Policy needs to distinguish:

- Low-risk display attribute changes.
- Changes to contact channels used for recovery.
- Changes to primary identifiers or legal attributes.
- Changes updated by an authoritative source.
- Changes requested by a user without supporting evidence.

Sensitive changes may require reauthentication, MFA/step-up, verification of the new channel, notification via the old channel, and a waiting period. Do not allow a newly hijacked session to change all recovery attributes and use them to lock out the legitimate account owner.

## 12. Fraud Risks in Attribute Collection

| Threat | How It Happens | Controls |
| --- | --- | --- |
| **Identity impersonation** | Using another person's data/documents | Evidence verification, subject matching, independent sources |
| **Document forgery** | Editing photos or fabricating documents | Issuer checks, signature/chip/QR checks, tampering signals, lookup sources |
| **Synthetic identity** | Combining real and fake attributes to form a new profile | Source matching, history, attribute relationships, risk review |
| **Account farming** | Creating multiple profiles with variant data | Pattern detection, rate limiting, risk-based controls |
| **Deepfake/presentation attack** | Using fake photos/videos in remote proofing | Appropriate PAD/liveness, challenges, source checks, review paths |
| **Injection attack** | Replacing camera stream or data before reaching verifier | App/session protection, integrity signals, capture pipeline checks |
| **Data poisoning** | Introducing bad data into internal sources or manual workflows | Access control, dual control, audit, source verification |
| **Insider misuse** | Staff viewing/modifying attributes outside duties | Least privilege, logging, access review, separation of duties |
| **Replay evidence** | Reusing photos/documents/videos from another profile | Challenge freshness, duplicate detection, transaction binding |
| **False matching** | Mis-merging two people due to similar attributes | Multi-signal matching, review thresholds, correction workflow |

No single control eliminates all fraud. Combine authoritative sources, evidence checks, session binding, operational controls, and risk evaluation; ensure legitimate users have a resolution path when automation is inconclusive.

## 13. Privacy and Personal Data Protection

Identity attributes can typically identify an individual, and some data categories carry high sensitivity. Design must satisfy applicable laws, contracts, organizational policies, and reasonable user expectations.

### 13.1. Transparency and Lawful Basis

Before collecting, explain:

- Who collects and is responsible for the data?
- Which attributes are collected?
- What is the purpose of each data category?
- Is data obtained from the user or external sources?
- Is it shared with any providers?
- How long is it stored and when is it deleted?
- How can users access, correct, object, or request handling?

Do not assume consent is the sole or always appropriate legal basis. Depending on law and context, processing may rely on contract, legal obligation, legitimate interest, or another recognized basis. When consent is required, it must be specific, informed, and withdrawable per rules; withdrawing consent also needs handling alongside any other retention obligations.

### 13.2. Protection in Transit and at Rest

- Use TLS for transport channels.
- Encrypt sensitive data at rest and manage keys separately.
- Enforce role-based and job-purpose access control.
- Separate evidence stores from regular application data when appropriate.
- Do not write document images, ID numbers, biometrics, or tokens to logs.
- Mask data in support interfaces and operational tools.
- Monitor access and bulk data downloads.
- Maintain deletion workflows, backup expiration, and copy handling.

Hashing a low-entropy identifier does not make data anonymous; attackers can test guessable values. Apply proper protection methods, access controls, and avoid exposing hashes as public identifiers.

### 13.3. Retention and Deletion

Define retention periods for each data type: attribute values, evidence copies, biometric images, verification logs, and metadata. Do not keep everything forever just because it might be useful in a future investigation.

When the purpose ends or legal retention expires, delete or anonymize per policy. Account for backups, analytics replicas, vendors, and log systems; deleting from the primary UI does not mean every copy is gone.

## 14. Biometrics in Attribute Collection

Face photos or biometric samples may be used in some workflows to match the subject against evidence. However, biometric data carries special risks:

- Hard or impossible to change if exposed.
- Can enable cross-service or cross-purpose linkage.
- Risk of performance disparities across user groups.
- Can create barriers for people with disabilities, appearance changes, or unsupported devices.
- Both raw data and derived templates require protection.

If used, clearly define purpose, lawful basis, storage, retention, vendor, processing location, and alternative methods. Do not use biometrics as the sole evidence when the workflow requires multiple components. A matching result is a probabilistic signal with error rates, not absolute truth.

Where possible, prefer local processing or minimize data sent to central systems; store required results/claims rather than keeping raw images/video long term. Also evaluate whether the vendor retains data, uses it for training, or transfers it to third parties.

## 15. Accessibility and Fairness in Proofing

A workflow that only works for users with modern smartphones, standardized documents, or strong self-photography skills can wrongly exclude legitimate users.

Provide:

- In-person or assisted channels when remote proofing fails.
- Handling for older documents, diacritic/non-diacritic names, multi-part names, and legal changes.
- Support for users without personal phones or without email/SMS access.
- Interfaces compatible with assistive technologies and appropriate languages.
- Time-bounded manual review with clear notifications.
- Appeals, attribute correction, and alternative evidence workflows.

Do not use a signal like device, location, accent, name spelling, or ability to complete biometrics as a proxy for human trustworthiness. Those signals may reflect access conditions or personal differences, not fraudulent intent.

## 16. Example: Designing an Attribute Collection Flow

Suppose a service needs to verify that a registrant is an active employee at an organization. The goal is not general-purpose real-world legal identity proofing; the service needs to verify employment status and issue an internal account.

A reasonable flow can:

1. Request employee ID and work email.
2. Look up the employee ID in the HR system designated as the authoritative source.
3. Check employment status, department, and effective dates.
4. Send a challenge to the work email if policy requires confirming mailbox access.
5. Match the registrant against an existing internal principal/identity record.
6. Record the HR source, lookup timestamp, result, and verified email status.
7. Issue login credentials via a separate workflow; do not use employee ID as a password.
8. When an employee transfers departments or leaves, receive updates from HR and adjust permissions/revoke sessions per policy.

In this example, the verified work email proves mailbox access; HR confirms the employment relationship. Two sources answer two different questions. There is no need to collect date of birth or ID card photos if purpose and policy do not require them.

~~~mermaid
sequenceDiagram
    participant P as Registrant
    participant A as Application
    participant H as HR System
    participant M as Email Service
    participant I as Identity Store
    P->>A: Employee ID + work email
    A->>H: Look up employee ID and status
    H-->>A: Attributes + source + timestamp
    A->>M: Send email challenge
    M-->>P: Verification link/code
    P->>A: Complete challenge
    A->>I: Store attributes, provenance, and status
    A-->>P: Onboarding result
~~~

### 16.1. Attribute Record Example

~~~json
{
  "subject_id": "employee-4821",
  "attributes": {
    "employee_status": {
      "value": "active",
      "source": "hr-system",
      "status": "verified",
      "verified_at": "2026-11-22T05:00:00Z"
    },
    "work_email": {
      "value": "person@example.test",
      "source": "user_asserted",
      "status": "verified",
      "method": "email_challenge"
    }
  }
}
~~~

This is a conceptual model. Real data requires read/write access controls, tenant isolation, history, retention, and synchronization rules. Do not treat a client-asserted employee ID as sole evidence without querying the HR source.

## 17. Operational Metrics for Attribute Collection

Measurement helps detect friction points and disparities:

| Category | Suggested Metrics | Meaning |
| --- | --- | --- |
| **Completion** | Completion rate by step and evidence type | Where are users dropping off in the flow? |
| **Data quality** | Missing, format error, conflict, or correction rates | Are forms/sources producing clean data? |
| **Verification** | Verification pass, fail, and review rates | How are evidence/sources performing? |
| **Fraud** | Suspected forgery, replay, duplicate, or account farming rates | What are controls detecting? |
| **False decisions** | Upheld appeal rate, false match/false reject per check | Are legitimate users wrongly rejected? |
| **Privacy** | Fields collected, retention duration, timely access and deletion | Are we over-collecting or retaining too long? |
| **Accessibility** | Completion rate across devices and assisted channels | Are user groups being excluded from the flow? |
| **Operations** | Review time, processing cost, external source error rate | Can the workflow operate reliably? |

Breaking down metrics by device group, language, evidence type, and access method can uncover fairness issues. Protect analytics data and avoid creating unnecessary sensitive profiles. Do not optimize completion by silently lowering proofing standards across the board.

## 18. Attribute Collection Review Checklist

| Question | Sign of Good Design |
| --- | --- |
| Is collection purpose clear? | Every field has a documented purpose and owner |
| Is collection minimized? | No data collected merely for convenience or availability |
| Are attributes classified by sensitivity? | Biometrics/official IDs receive stronger protection |
| Is the source authoritative for the attribute? | Issuer, scope, freshness, and channel are defined |
| Are self-asserted and verified separated? | Separate statuses and provenance tracked |
| Are capture/validation/verification separated? | OCR not treated as proof; subject is verified |
| Is freshness checked? | Knows data changes and when re-verification is needed |
| Does matching control false positives? | Multi-signal matching, review thresholds, correction flow |
| Are conflicts handled? | No silent source selection or un-audited overwrites |
| Are email/phone interpreted accurately? | Verify channel control, do not infer legal identity |
| Are biometrics truly necessary? | Risk, error rates, privacy, and alternatives evaluated |
| Is data protected? | TLS, encryption at rest, least privilege, and audit |
| Are retention/deletion clear? | Schedules for storage, deletion, backups, and vendors |
| Is accessibility supported? | Alternative channels and appeals workflow exist |
| Are fraud controls in place? | Document fraud, synthetic identity, replay, and insider risk addressed |
| Are negative cases tested? | Bad sources, expired documents, conflicts, duplicates, and session takeover |

### Self-Check Scenarios

**Scenario 1:** A user enters an email and clicks a verification link. Can the system conclude they are the person whose legal name is on the profile?

**Answer:** No. This only shows they controlled the mailbox at verification time under the flow's conditions.

**Scenario 2:** OCR reads the full name and date of birth on an ID card photo. Is identity proofing complete?

**Answer:** Not yet. OCR is capture/extraction. You must validate the authenticity of the evidence and verify the registrant's link to the subject on the document.

**Scenario 3:** Two records share the same full name and date of birth. Can they be automatically merged?

**Answer:** You should not rely on just these two attributes. Check sources, discriminating identifiers, freshness, and false-match risk; uncertain cases need review.

**Scenario 4:** A service only needs to know a user is at least 18 years old, yet requires storing document photos and full date of birth. Is that reasonable?

**Answer:** Not necessarily. Check whether an age-threshold result can be received from a trusted source without storing detailed data, while meeting applicable laws and evidence requirements.

**Scenario 5:** A phone number was verified two years ago. Can it serve as strong current recovery evidence?

**Answer:** Not by default. Numbers can change owners or be compromised. Check freshness, risk, channel status, and combine other evidence per policy.

## 19. Takeaways

**Attribute collection is the process of obtaining necessary information and recording its origin within identity proofing.** Self-asserted values, OCR outputs, authoritative-source attributes, and verified data carry different trust levels. Email/phone challenges prove channel access; credentials prove control of an authentication means; they do not by themselves replace identity proofing.

A trustworthy process starts with purpose and data minimization, selects appropriate sources per attribute, separates capture from validation/verification, records provenance and freshness, handles conflicts with review, protects data, and enforces retention limits. Design must resist fraud while still supporting legitimate users, privacy, and accessibility.
