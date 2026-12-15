# IAL3

## 1. What Does IAL3 Assure?

**Identity Assurance Level 3 — IAL3** is the highest identity assurance level in NIST's IAL triad, focusing on the process of binding an applicant to a claimed real-world identity. The process strengthens protection against impersonation, use of stolen or forged evidence, and forms of coercion or manipulation against the person performing verification.

This lesson uses **NIST SP 800-63A-4, final release July 2025**, as the baseline for terminology and requirements. This is the guidance covering identity proofing and enrollment—proving identity and enrolling an account to use identity services. [Official publication information](https://csrc.nist.gov/pubs/sp/800/63/A/4/final)

IAL3 answers the question: **how strong a basis does the system have to believe the enrolled person is indeed the bearer of the claimed identity?** It does not by itself answer what that person is allowed to do in an application or how the current login session is protected.

For example, an organization chooses an IAL3 process for a group of people capable of impacting critical infrastructure. After completing identity proofing, granting operational roles, restricting environments, and approving privileges must still go through separate processes.

After this lesson, you will be able to distinguish IAL3 from AAL3 and FAL3, describe the main steps of the process, identify evidence and biometric requirements, and evaluate points where the link between the verified person and the provisioned account could be lost.

## 2. Distinguishing IAL3 from AAL3, FAL3, and Administrative Permissions

| Concept | Focus | Must Not Automatically Infer |
|---|---|---|
| IAL3 | Basis binding the applicant to a real-world identity | This person already has all permissions in the system |
| AAL3 | Assurance level of the authenticator-based authentication mechanism | The prior identity proofing process achieved IAL3 |
| FAL3 | Assurance level of the identity federation transaction | All accounts using that transaction were proofed at IAL3 |
| Administrative role | Set of permissions over resources and actions | Identity or authentication method automatically meets a specific assurance level |

Assurance axes are selected based on risk and do not have to share the same number. A process may need stronger identity proofing even if the user already has a strong authenticator; another case may need stronger authentication even when the identity record was rigorously proofed. [NIST: Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

In this model, IAL is for **natural persons**. Do not automatically assign IAL3 to service accounts, containers, or pipelines just because a workload has well-protected certificates or keys. Workload identities must be evaluated using evidence regarding software, execution environment, and appropriate trust relationships. The natural person scope of the guidance is stated in the introduction of SP 800-63A-4. [NIST: Introduction](https://pages.nist.gov/800-63-4/sp800-63a.html#introduction)

## 3. Steps That Must Be Distinguished in Identity Proofing

A process cannot simply photograph a document and set `verified=true`. At least the following responsibilities must be understood:

| Step | Question to Resolve | Example Outcome |
|---|---|---|
| Resolution | Can the claimed identity be distinguished within the population managed by the service? | Finding the right record, detecting duplicate or conflicting candidates |
| Evidence validation | Is the evidence genuine, from the right source, and meeting necessary quality? | Results checking security features or issuer digital signatures |
| Attribute validation | Are core attributes confirmed for accuracy? | Cross-checking against authoritative sources or suitable signed data |
| Verification | Is the participating person the subject of the evidence? | Comparing the participant against photos or relevant biometric data |
| Enrollment and binding | Are the account and authenticator bound accurately to the proofed person? | Account enrolled, authenticator bound per process |

These are distinct responsibilities even if a single tool assists with multiple steps. Genuine documents can still be presented by someone else; a real person standing before a camera can still claim an identity that does not belong to them. [NIST: Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

For example, a reader verifies digitally signed data on an evidence item. That result supports evidence authenticity, yet does not automatically prove the person standing before the reader is the person named on the evidence. If the UI only shows a generic green checkmark, operators easily confuse these two conclusions.

## 4. Notable Requirements of IAL3 Under Revision 4

### 4.1. Orientation Table

| Aspect | Key Points |
|---|---|
| Mode | On-site attended; a proofing agent participates |
| Evidence | 1 FAIR + 1 STRONG, or 2 STRONG, or 1 SUPERIOR |
| Attributes | Collect core attributes, including at least one government identifier |
| Biometrics | Collect and store sample from applicant per applicable requirements |
| Verification | Verify binding to the strongest piece of evidence via an accepted method |
| Initial authenticator binding | Issued or enrolled during an on-site attended interaction with a proofing agent |
| Notification | Send proofing notification as required to a confirmed address |

This table is for orientation; a compliance conclusion must consider general requirements and detailed clauses. Input evidence combinations for IAL2 and IAL3 are identical in this revision; the two levels cannot be distinguished simply by counting documents. [NIST: IAL3, Section 4.3](https://pages.nist.gov/800-63-4/sp800-63a/ial/#identity-assurance-level-3)

### 4.2. What Does On-Site Attended Mean?

The applicant participates at a location and on a device controlled by the CSP. **CSP — Credential Service Provider** is the party responsible for the identity proofing and account management service within the relevant scope.

The proofing agent may be physically co-located with the applicant or interact via a kiosk or device controlled by the CSP. Therefore, "the agent is not in the same room" does not automatically turn the process into an ordinary remote video call.

Conversely, an applicant using a personal phone at home for a video call does not automatically satisfy this mode. One must distinguish control over location, device, and agent participation, rather than merely looking at the presence of a camera and a human guide. [NIST: Proofing Types](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-proofing-types)

### 4.3. Level Labels Must Accompany Version and Process

A contract or screen stating only "IAL3 verified" lacks context without knowing who performed it, under which revision, and using which process. When accepting results from a provider, the RP needs sufficient information and service records to evaluate relying on that result.

Do not mix evidence lists from an old revision with proofing modes from a new revision and treat it as a fully compliant process. Every design and evaluation decision needs a consistent baseline.

## 5. Evaluating Evidence and Attributes

### 5.1. FAIR, STRONG, and SUPERIOR Are Requirement-Based Classifications

Evidence quality tiers depend on issuance characteristics, content, security features, and verifiability. Levels cannot be inferred solely from a document's name, the presence of a QR code, or a modern appearance.

For example, a chip may contain useful data, yet reading that data does not prove the issuer. For evidence treated as SUPERIOR, appropriate cryptographic verification of the data and source is required, including trust chains where applicable. [NIST: Identity Evidence](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-evidence)

When designing, the CSP must document which evidence types are accepted, why they achieve the corresponding quality, and which verification methods can actually be executed. Do not automatically assign a specific document type across all countries to the same tier just because it is called a government ID.

### 5.2. Checking Every Piece of Evidence Used in a Combination

If a process uses two pieces of evidence, do not check only the first piece and treat the second as decoration to satisfy count. Each piece of evidence playing a role in the decision must be processed per its corresponding quality requirements.

Illustrative scenario: a CSP plans to use a SUPERIOR piece of evidence, yet the system fails to verify the issuer's signature. Do not report verification success just because the screen still reads out a name and birth date.

The process may consider re-evaluating quality or using an alternative combination if requirements permit and are fully executed. Do not lower technical criteria silently while retaining the old conclusion.

### 5.3. Self-Asserted Attributes Do Not Automatically Become Confirmed Attributes

The CSP defines and documents the required set of core attributes. Data supplemented by the applicant can serve as input, yet "entered" and "checked" states must be kept distinct.

For example, if address information across sources is inconsistent, the system must record and handle it per process. Do not silently alter the reference source to match the self-asserted input just to pass checks.

Evidence checks, attribute checks, and applicant verification steps need separate audit trails. This structure helps investigate source errors without guessing from a single generic verification flag.

## 6. Biometrics in IAL3

### 6.1. Not Just Taking a Selfie

IAL3 includes requirements to collect and retain biometric samples during proofing. Samples support linking the participant across stages and specified purposes. This differs from a photo-verification library returning a similarity score and the application automatically marking completion.

It must be clearly defined which sample is collected, where the reference sample is, who controls the device, and for which step the result is used. A comparison score does not replace checking the provenance of identity evidence.

### 6.2. Performance and Presentation Attack Detection

If using comparison algorithms, false matches, false rejections, and impacts across user groups under operational conditions must be evaluated. NIST has requirements for performance and independent testing; a generic advertised success rate does not adequately describe full process quality. [NIST: Requirements for the Use of Biometrics](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-use-of-biometrics)

For example, an algorithm returning a low score may result from lighting, sensor, or sample quality; not every failure should automatically be treated as fraud evidence. Cases needing assistance must route into a permitted process while preserving criteria and decision trails.

Conversely, a high match score does not prove data was collected from the right source in the session. If a sample was injected before reaching the comparator, the score only describes the two inputs the tool received.

### 6.3. Notice, Consent, and Data Protection

The CSP must disclose how biometrics are used, obtain informed consent, manage consent records, retention limits, and deletion processes per applicable requirements. This sensitive dataset should not become convenient data shared with every application.

Document photos, biometric templates, comparison results, and session videos are different objects. Storing templates does not automatically mean recording and retaining full videos of every session indefinitely. When recording video, corresponding notice, consent, and retention conditions must be addressed. [NIST: Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63a/privacy/)

In implementation, access to raw data must be separated from permission to view case status. Support staff might need to know "pending at sample capture step" without needing to download the applicant's biometric templates.

## 7. On-Site Environment and Proofing Agent Responsibilities

### 7.1. Human Participation Still Requires Controls

The proofing agent must have appropriate competence to inspect evidence, perform visual photo comparisons when that method is used, and recognize signs of tampering, coercion, or social engineering. An escalation mechanism for suspect cases is needed rather than forcing the agent to always choose pass or fail immediately at the counter.

For example, an accompanying person may try to answer on the applicant's behalf or pressure the agent to skip a check. Agents must understand the boundaries of an assistant's role and how to handle situations without altering process criteria.

Someone authorized to intake documents is not implicitly authorized to alter results, delete audit trails, or grant administrative roles post-proofing. Separation of duties reduces impact if an operator account or staff member abuses access.

### 7.2. A Kiosk Is Not Just Any Webcam

For the kiosk model, one must inspect integrated capture hardware, agent visibility, tamper resistance, and system protection. Design questions to verify: can the agent observe critical actions, is the reader bound to the right session, and does the sample come from the active participant?

Placing a laptop in an office does not by itself prove the environment is adequately controlled. A "kiosk" label does not explain device configuration, administrative privileges, inspection schedules, and tamper detection capabilities.

### 7.3. Process and Service Documentation

The CSP must maintain documentation on processes, accepted evidence, validation sources, technologies used, exception handling, and re-verification conditions. Changes such as swapping sensor vendors or data sources can alter the evaluation basis of the process. [NIST: Identity Service Documentation and Records](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#identity-service-documentation-and-records)

Therefore, compliance records must tie to the actual process version. One should not rely on an old evaluation result if key components changed without review.

## 8. Enrollment and Binding the Authenticator to the Right Person

### 8.1. Do Not Lose the Binding at the Final Step

A record can be rigorously checked yet still fail its goal if the final authenticator is handed to someone else or bound to another account.

For example, an agent proofs person A's identity, yet the application takes the target account from a parameter self-submitted by the browser. If the parameter is altered to account B, the process may bind the result or authenticator to the wrong subject.

The relationship between record ID, participant, created account, and enrolled authenticator must be preserved. When linking to an existing account, ownership must be properly verified—do not auto-merge based on identical names or emails.

### 8.2. Specific Requirements for Initial Authenticators

Under Section 4.3.10 of SP 800-63A-4, the CSP issues or registers the initial authenticator during an on-site attended interaction with the proofing agent. If this occurs outside a continuously protected session with the subscriber, a new biometric sample must be compared against the sample captured during proofing prior to authenticator registration. [NIST: Initial Authenticator Binding at IAL3](https://pages.nist.gov/800-63-4/sp800-63a/ial/#initial-authenticator-binding-2)

Thus, an appointment code or confirmation email does not replace binding the authenticator recipient to the proofed person. The process must specify cases completed in the same session and cases requiring return to complete.

IAL3 also does not automatically dictate that the bound authenticator achieves AAL3. Authenticator type, key protection, and login protocol must be evaluated against corresponding authentication requirements.

### 8.3. Illustrative Flow

```mermaid
sequenceDiagram
    actor Applicant as Applicant
    participant Agent as Proofing agent
    participant CSP as CSP proofing service
    participant Source as Trusted verification source
    participant Bind as Account & authenticator management
    Applicant->>Agent: Participate in controlled on-site environment
    Agent->>CSP: Intake evidence and attributes per record
    CSP->>Source: Validate required evidence and attributes
    Source-->>CSP: Results and reference data
    Agent->>CSP: Verify participant and capture sample per process
    CSP->>CSP: Check conditions and exceptions
    alt Eligible for enrollment
        CSP->>Bind: Establish exact account for record
        Applicant->>Agent: Participate in authenticator issuance or registration
        Agent->>Bind: Complete binding per IAL3 conditions
        Bind-->>CSP: Authenticator binding result
        CSP-->>Applicant: Proofing notification via confirmed channel
    else Missing conditions or suspect
        CSP-->>Agent: Hold record pending or terminate per process
        Agent-->>Applicant: Guide permitted next steps
    end
```

The diagram shows responsibilities at a conceptual level. It does not replace clauses on evidence types, validation methods, and biometric capture. In a kiosk model, agent interaction must occur through correspondingly controlled mechanisms.

## 9. Proofing Notification and Ability to Contest Enrollment

Proofing notifications inform the recipient that a proofing and enrollment event occurred under their identity. It must also instruct how to report if they did not participate in that event.

At IAL3, general rules require notification to a confirmed postal address or phone number; email alone is not an equivalent substitute for this requirement. The IAL3 section recommends using a postal address. Mandatory vs. recommended rules must be distinguished when drafting procedures. [NIST: Notifications of Identity Proofing](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-notifications-of-identity-proofing)

A notification should not contain full evidence data or biometric templates. The goal is for the recipient to understand the event, know which entity performed it, and have a clear response channel.

For example, if the recipient reports non-participation, the system must route the record into investigation and handle the related account. Support tickets should not simply be closed just because the earlier record had a successful status.

## 10. Example: Enrolling Critical Infrastructure Operations Engineers

Suppose an organization selects IAL3 for a group of engineers responsible for operating sensitive infrastructure. This is an example of a design decision after risk assessment, not a rule that everyone with an engineer title needs the same level.

### 10.1. Preparing Before the Session

The organization communicates the location, scheduling process, accepted evidence types, and required preparations. The applicant is informed which biometric samples will be collected, their usage purpose, and how to receive support.

User instructions should use concrete language like "bring evidence from the accepted list", rather than forcing them to understand FAIR or SUPERIOR. Helping users prepare thoroughly reduces repeat visits without lowering verification criteria. [NIST: Customer Experience Considerations](https://pages.nist.gov/800-63-4/sp800-63a/customer/)

### 10.2. Performing Checks

At the intake point, the agent confirms the right record, checks evidence, cross-checks attributes, and verifies binding to the participant. Biometric samples are captured using equipment specified in the defined process.

Suppose the applicant brings a piece of evidence the CSP designated as potentially eligible for SUPERIOR processing. If the cryptographic checker cannot validate the data and source, the record cannot proceed merely because content is readable.

The agent records the incomplete step clearly and follows the appropriate handling procedure. If considering an alternative evidence combination, all checks for that option must be executed in full. Do not manually flip the checker result to "passed" to finish the appointment.

### 10.3. Binding the Account and Authenticator

Once conditions are met, the system establishes a stable internal account for the right person. The authenticator is enrolled in the required interaction; the result is linked to the same proofing record.

If receiving the authenticator must occur in a separate session, the process applies biometric re-verification prior to registration per IAL3 requirements. Do not simply find a matching name on a list and hand over the device.

### 10.4. Granting Operational Permissions via a Separate Process

After enrollment, the engineer still needs approval for roles, environment scopes, and access durations. An account can be successfully enrolled without yet having production permissions.

Conditions for MFA, reauthentication, temporary privileged access, and separation of duties are managed separately. Attaching an IAL3 record to an account does not automatically turn every session of that account into a privileged session.

If an engineer manages a workload, the workload uses its own identity. The engineer's permission to manage the workload is granted and revoked per duty, not inferred directly from the IAL level.

## 11. Storing Results and Sharing with Applications

### 11.1. Results Must Have Provenance and Context

An `identity_verified=true` flag is insufficient to explain the process performed. The system needs to know the responsible party, framework version, proofing instance, and outcome status.

Example internal record after process conditions have been completed:

```json
{
  "subject_id": "person_1042",
  "proofing_event_id": "proof_1093",
  "csp_id": "organization-proofing-service",
  "framework": "NIST SP 800-63A-4",
  "identity_assurance_level": "IAL3",
  "proofing_type": "on_site_attended",
  "procedure_revision": "proofing-procedure-12",
  "outcome": "enrolled",
  "initial_authenticator_binding": "completed",
  "proofing_notification": "sent",
  "completed_at": "2026-11-25T03:00:00Z"
}
```

This is an example of administrative data, not a mandatory standard OIDC or SAML claim set. It also does not replace the protected evidence record on the CSP side.

Applications receiving assurance information must identify which sources are authorized to make conclusions and what the information means. Users must not self-edit assurance level fields in profiles or send an IAL3 value for the system to trust.

### 11.2. Share Only What Is Needed

An application might only need to know that the identity achieved the required level from an accepted source. It does not implicitly need copies of user documents or biometric templates.

Permission to read outcomes must be separated from access to raw evidence. Record IDs aid audit referencing, yet knowing that ID must not become permission to download the entire dossier.

For example, the system grants permission to receive outcomes and a stable identifier; investigators can access evidence via a separate workflow. This design keeps responsibilities in the right place and reduces unnecessary replication of sensitive data.

### 11.3. Retaining History and Re-Verification Conditions

A proofing event is a point-in-time result. The organization still needs to define situations requiring re-verification, error correction, or revoking reliance on that result.

A name change does not automatically mean a different person; discovering mis-issued evidence or mis-bound accounts may require deeper investigation. History must be kept to know which attributes, links, or statuses changed, rather than overwriting silently.

When a user loses an authenticator, recovery must follow mechanisms applicable to the account and authentication method. Prior IAL3 attainment should not be treated as grounds allowing support to bypass all future checks.

## 12. Exceptions, Accessibility, and Service Quality

### 12.1. Helping Legitimate Users Complete the Process

Applicants may lack a certain evidence type, have recent information changes, encounter capture difficulties, or need language and accessibility support. Such situations require clear handling paths.

Support paths must state who decides, which options are allowed, and which conditions still must be met. Do not assign an IAL3 label if a mandatory requirement remains incomplete; also do not assume users facing difficulties are fraudsters.

For example, if capture equipment does not work for a person, the agent needs escalation instructions. Skipping sample capture just to avoid inconveniencing the user produces a conclusion differing from the published process.

### 12.2. Do Not Evaluate Solely by Completion Rate

Increasing completed cases by arbitrarily relaxing rules degrades quality. Conversely, a process rejecting too many legitimate people also indicates issues needing investigation.

Useful operational metrics include:

| Data | Operational Question |
|---|---|
| Pending records by step | Is the bottleneck at a data source, device, or specific operation? |
| Evidence validation errors | Do tools support the exact published evidence types? |
| Capture errors and false mismatches | Are capture conditions, sensors, or processes failing legitimate users? |
| Exceptions and overridden decisions | Who decided and on what basis? |
| Incomplete bindings | Are cases finishing proofing without binding authenticators per process? |
| Disputes and suspected impersonation events | Do recipients have a reporting path and is handling followed through? |

Do not interpret an algorithm metric as the probability that the entire identity is guaranteed right. The process also depends on input evidence, capture environment, operators, and the account binding step.

### 12.3. Conditions for Selecting IAL3

The decision must reflect the consequences of enrolling the wrong person, impacts on parties, and operational costs for the user group. Collecting additional data also introduces risks that must be managed.

A low-risk feature does not implicitly need IAL3 merely because the platform has the capability to provide it. The organization must select a level fit for purpose and document the selection rationale, along with relevant additional conditions. [NIST: Selecting Assurance Levels Based on Risk](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

## 13. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "IAL3 means having three login factors." | IAL evaluates proofing; the level number is not the count of authentication factors. |
| "Enabling strong MFA achieves IAL3." | Evidence and the process binding the applicant must be evaluated separately. |
| "IAL3 always requires more documents than IAL2." | Input combinations are identical in Revision 4; process and environment requirements also apply. |
| "The agent must be in the same room in every case." | A CSP-controlled kiosk model with agent participation per requirements can be used. |
| "A video call from home is automatically on-site attended." | CSP control over location, device, and environment must be evaluated. |
| "Having a chip or QR code makes evidence SUPERIOR." | Characteristics must be evaluated and required verification checks executed. |
| "Genuine documents prove the bearer is the owner." | The relationship between the applicant and the evidence must be verified. |
| "Capturing biometrics means storing full video forever." | Templates, videos, and records have separate purposes and management rules. |
| "After proofing, an authenticator can be handed to anyone reciting the appointment code." | Binding to the proofed person must be preserved per the binding process. |
| "IAL3 permits default administrative privileges." | Permissions must be granted by duty and least privilege. |
| "Having achieved IAL3 once means later recovery can use any method." | Recovery and changing authentication methods remain sensitive paths requiring control. |

## 14. Self-Check Scenarios

**Scenario 1:** A user submits document photos and a selfie from a phone at home. A staff member watches via video and sets status to IAL3. Is there sufficient basis?

Not sufficient. Proofing mode, environment, evidence, verification steps, and enrollment requirements must be evaluated. Having an agent over video does not automatically turn personal devices and locations into a CSP-controlled on-site environment.

**Scenario 2:** A CSP uses an evidence item intended as SUPERIOR, yet fails to verify the signature. Can it be skipped because the photo and name still match?

That check cannot be considered passed. The error must be handled or another evidence option meeting all permitted requirements must be used. Readable content does not by itself prove the issuer.

**Scenario 3:** Someone who completed proofing returns to receive an authenticator in another session. They recite the exact record ID. Does that step replace re-linking to the proofed person?

No. The IAL3 process has specific requirements when issuing or registering an authenticator outside a continuously protected session, including biometric comparison prior to registration. The record ID mainly helps locate the right record, not prove the right recipient.

**Scenario 4:** An account achieves IAL3 but has not been approved for production permissions by the resource owner. Should the system grant immediate access?

No. Identity assurance level and access permissions are two different things. The authorization workflow and resource scope checks must still be completed.

**Scenario 5:** An application only needs to know the user met the required proofing level. Must it receive all biometric templates to store alongside the application profile?

Not by default. Purpose and minimum necessary data must be determined. A trusted outcome plus an appropriate reference can meet the need without copying sensitive evidence across every system.

## 15. Key Takeaways

- IAL3 focuses on assurance binding the applicant to a real-world identity; it is not synonymous with AAL3, FAL3, or administrative permissions.
- Standard version and process must always be stated when describing outcomes.
- In Revision 4, IAL3 uses on-site attended proofing; kiosk models with agent participation must operate under corresponding control conditions.
- Evidence quality, attribute validation, and verifying the right subject are responsibilities that must be kept distinct.
- Biometrics are part of the process, requiring management of capture source, quality, access rights, and data lifecycle.
- Binding to the exact account and authenticator must be preserved, even when proofing and authenticator issuance occur in different sessions.
- Results require provenance, audit trails, and error-handling capability; they must not rely on a self-asserted flag.
- Authorization, session management, recovery, and access revocation continue to follow separate IAM designs.
