# Remote Attended Proofing: Remote Identity Verification with Live Agent Participation

## 1. Nature and Purpose

**Remote attended proofing** is a form of identity verification in which the registrant interacts directly with a proofing agent over a secure video session. The registrant's location and device are not under the control of the identity service provider. The agent observes, guides, and executes verification decisions within permitted scope, combined with the system's tools and data sources.

For example, a new remote employee needs a corporate account provisioned. That person uses a personal device to join a verification session, present identity evidence, and interact with the assigned agent. The result must establish a trustworthy link between the participating person and the claimed identity before binding an authenticator and provisioning an operational account.

The value of this method lies in real-time observation and situational handling: the agent can ask to adjust document angles, clarify inconsistent details, recognize signs of coercion, or route the application to an exception workflow. However, human presence does not automatically replace evidence validation, data source cross-checking, or protecting the image capture channel. [Source: NIST SP 800-63A-4, Sections 2.1.2–2.1.3](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-proofing-and-enrollment).

In an Identity and Access Management (IAM) platform, this is one option for establishing or re-verifying identity. It connects to account provisioning, authenticator binding, recovery, and auditing; subsequent access permissions remain governed by authorization policies and the principle of least privilege.

After this lesson, learners can:

- Distinguish remote attended from automated proofing, checkpoint proofing, and asynchronous video review.
- Explain the roles of resolution, validation, verification, and enrollment in a proofing session.
- Design agent-assisted flows that still protect evidence, results, and authenticator binding.
- Recognize limits of inspecting documents via camera and layered controls against media spoofing.
- Handle interruptions, exceptions, privacy, and path switches without self-elevating assurance levels.

## 2. Standard Scope and Position of IAL

This lesson uses terminology and requirements from **NIST SP 800-63A-4**. Specify the version when building technical documentation because assurance levels and proofing method descriptions may differ in older editions.

### 2.1. Two Dimensions Distinguishing Proofing Types

| Proofing Type | Registrant Location and Device | Agent Involvement |
| --- | --- | --- |
| Remote unattended | Not controlled by CSP | Flow does not require interacting with a proofing agent or trusted referee; steps are automated |
| Remote attended | Not controlled by CSP | Has a secure video session with a proofing agent or trusted referee |
| On-site unattended | Controlled by CSP, such as a kiosk | Registrant works with the device; no agent involvement required |
| On-site attended | Controlled by CSP | Agent may be co-located or interact via a controlled kiosk/device |

**CSP — Credential Service Provider** is the party accountable for delivering the identity service and meeting proofing requirements. Contracting a video vendor or document-checking tool does not automatically transfer that accountability outside the CSP.

A support call after an automated system fails does not necessarily turn the entire application into remote attended. Likewise, uploading video for an agent to review the next day is not live interaction in a remote attended session. If combining pre-call automated capture with subsequent live checks, the CSP must describe the hybrid flow and demonstrate each part meets corresponding requirements. [Source: NIST SP 800-63A-4, Sections 2.1.3 and 4.2.1](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-proofing-types).

### 2.2. Having an Agent Does Not Mean IAL3

**IAL — Identity Assurance Level** reflects confidence that a verified identity binds to the right human being. Execution method and IAL level are two related yet distinct pieces of information.

- Remote attended may be used in IAL1 or IAL2 workflows when all applicable requirements are satisfied.
- Under Revision 4, IAL3 is provided only in **on-site attended** form. The agent may be remote via a CSP-controlled kiosk or device, yet the registrant cannot simply use any personal home camera to achieve IAL3.
- In Revision 4, IAL1 already includes identity proofing steps; do not use the previous edition's description of IAL1 as merely self-asserted to explain current requirements.

A longer call, more questions, or full video recording does not automatically elevate IAL. Achieved levels depend on evidence, validation methods, verification methods, and overall workflow controls. [Source: NIST SP 800-63A-4, Introduction and Section 4](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

### 2.3. Do Not Equate with Authentication and Authorization

| Activity | Question to Answer |
| --- | --- |
| Identity proofing | Does the person registering bind to the claimed identity? |
| Authentication | Does the person signing in control a valid authenticator? |
| Federation | How are authentication results and attributes transferred from IdP to app? |
| Authorization | What is the subject allowed to do with a specific resource? |

Passing proofing does not automatically grant administrative roles. Someone with a valid identity may still not belong to the enterprise, lack an active contract, or lack permission to access production systems. Those decisions require separate business data sources and policies.

## 3. Participants and Responsibility Boundaries

| Role | Primary Responsibility |
| --- | --- |
| Applicant | Person requesting verification and enrollment in the identity service |
| Proofing agent | Vetted, trained staff inspecting evidence and making decisions within permitted scope |
| Trusted referee | Staff with additional training to handle cases unable to meet standard proofing flows |
| Process assistant | Person assisting with translation, note-taking, or accessibility; does not decide proofing outcomes |
| CSP | Designs workflow, selects sources and tools, protects data, manages staff, decisions, and records |
| Relying Party (RP) | Application or organization relying on identity results to deliver services |

An interpreter is not an identity voucher simply by joining the call. A proofing agent also does not inherently hold authority to handle every exception like a trusted referee. Roles must be separated in system permissions, training, and decision logs. [Source: NIST SP 800-63A-4, Section 2.1.2](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-proofing-roles).

Staff need to see enough information to perform their job, yet do not necessarily get to download entire documents, edit arbitrary attributes, or self-grant application permissions. Proofing staff permissions are a form of IAM privilege needing management, monitoring, and revocation upon role change.

## 4. Four Results That Must Be Distinguished in an Application

### 4.1. Identity Resolution

The goal is determining that a claimed identity corresponds to a unique individual within the served community. The system collects appropriate attribute sets and evidence, looks for duplicates or conflicts, and avoids creating multiple accounts for the same identity due to linking errors.

Merely seeing two people share a full name is insufficient to conclude they are one person. Conversely, a user entering a new email does not prove it is a new identity. Cross-checking must rely on attributes and sources defined in policy.

### 4.2. Evidence and Attribute Validation

Validation must answer two groups of questions:

- Is the evidence genuine, structurally valid, free of unauthorized edits, and usable under policy?
- Are core attributes accurate when cross-checked against authoritative or trustworthy sources?

OCR only helps read text. Scanning a QR code or MRZ does not automatically prove a document is real. If evidence carries digitally signed data, verify signatures and issuers through trusted mechanisms rather than merely reading displayed content.

### 4.3. Identity Verification: Linking the Person to the Evidence

Verification checks whether the participant is the subject of the validated evidence. In a remote attended session, an agent may visually compare the face against the photo on the evidence using approved methods and accepted evidence types. The system may also use other appropriate methods prescribed for the target IAL.

A genuine document can be stolen. Hence, validation success is not enough to conclude verification success. Conversely, a face resembling a photo on a forged document does not make that document valid.

### 4.4. Enrollment: Registering into the Identity Service

After completing proofing steps, the system establishes a subscriber account and binds authenticators via an appropriate workflow. Maintain the link between the verified person, created account, and bound authenticator. If this link breaks, attackers can receive the account even though the video step verified the right person.

[Source: NIST SP 800-63A-4, Sections 1.1, 2.1, and 2.4–2.5](https://pages.nist.gov/800-63-4/sp800-63a.html).

## 5. Key Requirements for Remote Attended Sessions

For remote attended at IAL1 and IAL2, NIST sets dedicated requirements alongside general requirements for each level:

1. During the video session, the registrant must remain in view of the agent at every step of the proofing process.
2. Video quality must suffice to perform required validation and verification steps, such as inspecting evidence and comparing the person to photos.
3. Agents must be trained to recognize manipulation, coercion, and social engineering.
4. The CSP must deploy controls against digital injection and altered visual media per applicable requirements.
5. Agents must have a mechanism to flag suspected fraud events for handling.
6. If recording the session, the CSP must notify and obtain consent prior to recording, and publish retention schedules and video deletion procedures.

Recording is a conditional option, not the defining condition of remote attended. Sessions can be observed live without storing full video. Conversely, a stored video does not prove the full proofing process was executed properly. [Source: NIST SP 800-63A-4, Sections 4.1.8 and 4.2.8](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

"Sufficient quality" must tie to the task, not just advertised camera resolution. A high-resolution feed that is out of focus, glared, or heavily compressed may still prevent checking security features. Agents need authority to pause, request recapturing, or switch paths when conditions fall short.

## 6. Implementation Flow from Preparation to Enrollment

### 6.1. Preparing Before the Call

The UI should explain upfront accepted evidence, device requirements, lighting setup, expected duration, language support, and accessibility options. Notice must cover data collection, intended usage, recording if applicable, and how to seek support upon error.

The system creates an application with an internal ID and clear status. Session join links must bind to the appropriate application and be protected against misuse. An appointment or call URL is not identity evidence.

If evidence is captured and validated prior to the call, results must bind to specific evidence versions. Replacing documents after validation must invalidate dependent results as needed; never let an agent inspect one document while the system approves based on another.

### 6.2. Establishing the Session

The agent checks the participant, audio/video quality, and tool readiness. If policy includes recording, notice and consent must finish before recording starts.

Sessions need explicit application contexts, protected communication channels, and staff access controls. When an assistant is present, clarify their role. An assistant's presence is not automatically fraud, yet the registrant must remain the subject performing required verification actions.

### 6.3. Checking Evidence and Subject

The agent guides placing evidence in suitable positions, performs required observations, and uses system check outputs. If the method requires visual comparison, the agent follows trained methods rather than offering vague impressions like "looks similar".

The system executes or records attribute validation via accepted sources. Agents should not substitute personal-knowledge questions for source cross-checking. Under NIST SP 800-63A-4, knowledge-based verification/authentication must not be used as an identity verification method; questions someone with breached data can answer do not prove evidence ownership. [Source: NIST SP 800-63A-4, Section 2.5](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification).

### 6.4. Decision and Handoff

Outcomes must clearly distinguish: meets requirements, needs supplement, awaiting data source, needs exception handling, or does not meet requirements. Agents should not be forced to pick "pass/fail" for every network glitch or external service outage.

Upon proofing success, the CSP sends notice to a validated address per IAL requirements. At IAL2 under Revision 4, notice uses a validated postal address or phone number; sending email alone does not meet this notice requirement. Notices must include info helping recipients dispute the event if they did not participate in the proofing session. [Source: NIST SP 800-63A-4, Sections 3.10 and 4.2.11](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-notifications-of-identity-proofing).

```mermaid
sequenceDiagram
    actor A as Registrant
    participant P as Proofing Portal
    participant G as Proofing Agent
    participant V as Validation Service
    participant I as IAM Account System
    A->>P: Create application, receive guidance and data notice
    P->>P: Generate application ID and session context
    A->>G: Join secure video session
    G->>G: Check quality and execution conditions
    A->>P: Present evidence per workflow
    P->>V: Validate evidence and attributes
    V-->>P: Return result with source and status
    P-->>G: Display results needed for decision
    G->>A: Observe, verify subject, and request appropriate interaction
    alt Meets all requirements
        G->>P: Record decision and rationale
        P->>I: Transfer trusted proofing result
        I->>A: Enroll and bind appropriate authenticator
        P-->>A: Send proofing notice via authenticated channel
    else Missing facts or issues
        G->>P: Flag supplement, exception, or suspicion
        P-->>A: Guide next steps
    end
```

The diagram is an illustrative implementation flow. Some validation may occur pre-call in hybrid workflows, yet results must link cleanly to the right person, evidence, and application.

## 7. Evidence and Verification Methods at IAL2

IAL2 is a common context for illustrating remote attended. Under Revision 4, accepted evidence combinations include one FAIR plus one STRONG, two STRONG, or one SUPERIOR piece of evidence. These labels carry specific requirements on issuing source, evidence traits, and validation capability; they cannot be assigned based solely on document titles.

For remote attended workflows at IAL2, the CSP must verify the registrant's ownership of **all presented evidence** using accepted methods for each type. Observing only one crisp document and skipping the remaining evidence is insufficient. [Source: NIST SP 800-63A-4, Sections 4.2.2 and 4.2.6](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

| Item | How to Interpret in Design |
| --- | --- |
| Physical document validation | Verify authenticity using appropriate technology or trained staff; not just reading names |
| Attribute validation | Cross-check core attributes against authoritative/trusted sources or appropriately protected cryptographic data |
| Verification by observation | Agent compares participant to photos on evidence or in related records per accepted procedures |
| Automated biometric verification | Apply dedicated requirements on accuracy, PAD, testing, and biometric data |
| Digital evidence | Verify signatures, issuing sources, and control-proof mechanisms; do not treat app screenshots as cryptographic proof |

Revision 4 defines IAL2 pathways including Non-Biometric, Biometric, and Digital Evidence. Here, **Non-Biometric Pathway** refers to not using automated biometric template matching; this pathway may still use facial photos for manual agent comparison. Therefore, do not infer that this option processes no biometric data or needs no privacy review.

Where multiple pathways exist, the CSP must record the pathway used and supply that info to RPs via appropriate mechanisms. Methods relying on confirmation codes also have specific conditions on evidence types and recipient addresses; not every OTP sent to a newly typed phone number is equivalent. [Source: NIST SP 800-63A-4, Section 4.2.6](https://pages.nist.gov/800-63-4/sp800-63a/ial/#verification-requirements-1).

## 8. Anti-Spoofing: Live Observation Is One Control Layer

### 8.1. Attack Types to Distinguish

| Attack Type | Example | Related Control Layer |
| --- | --- | --- |
| Forged or altered evidence | Swapping photo, editing info, presenting fake printouts | Evidence validation, checking security features and sources |
| Using someone else's genuine evidence | Stolen document or borrowed from a lookalike | Subject verification, trained staff, and suitable methods |
| Presentation attack | Holding photos, replay screens, or fake artifacts before sensors | Suitable liveness checks and PAD where applicable |
| Digital injection | Feeding fake video/images into stream instead of real camera output | Capture path protection, device signals, and media analysis |
| Real-time deepfake | Swapping faces or altering live video | Injection controls, media analysis, randomized interaction, and agent review |
| Coercion or social engineering | Outsider coaching answers, pressuring agent to skip steps | Training, flagging mechanisms, and safe escalation |
| Insider collusion | Agent approving fraudulent applications | Authorization, internal controls, audits, and decision tracing |

PAD — Presentation Attack Detection — aims to detect presentation attacks during biometric capture. Digital injection can happen past the sensor, so a good PAD result does not automatically prove the entire video pipeline is trustworthy.

Likewise, reciting a document number accurately does not prove the user owns that document. Attackers may have obtained data from prior breaches. Evaluate each evidence type and each system trust boundary.

### 8.2. Protection Layers Under Revision 4

NIST requires remote workflows involving image, video, or biometric capture to apply appropriate controls increasing confidence that media originates from genuine sensors, analyzing signs of alteration, and exchanging data only over authenticated, protected channels. For remote attended, agents must be trained to spot manipulated media and workflows must incorporate human-involved randomized interaction cues.

For example, an agent may ask for a movement or interaction fitting an object in frame at an unannounced moment. However, asking to blink or turn heads is not absolute proof against deepfakes. Such requests must combine with technical controls and suit the registrant's capabilities. [Source: NIST SP 800-63A-4, Section 3.14](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#digital-injection-prevention-and-forged-media-detection).

When systems use optical capture technology for document validation, live capture and document presence checks are also required. A crisp photo sent over email does not automatically satisfy these requirements. For digitally signed evidence, distinguish cryptographic verification from visual inspection of physical documents. [Source: NIST SP 800-63A-4, Section 3.13](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-validation-of-physical-evidence).

### 8.3. Warning Signs Are Not Automatic Conclusions

Laggy video, audio-video desync, or lacking facial detail can signal needing extra checks, yet can also stem from weak devices, lighting, or networks. Workflows should distinguish:

- Insufficient quality to reach a conclusion.
- Check result needing further review.
- Suspected signs of fraud.
- Fraudulent behavior confirmed via investigation.

Lumping everything into "fraud" can falsely lock accounts and distort operational metrics. Conversely, logging every issue as "network error" can mask a repeated attack pattern.

## 9. Agent Competency and Work Environment

Proofing agents need targeted training on the evidence types accepted by the CSP: valid layouts, security features, signs of alteration, and tool limitations. Visual facial checks also require methodology and competency evaluation, including lookalikes, relatives, or twins.

NIST requires periodic re-evaluation of visual inspection competency and appropriate resources for remote agents, such as sufficient image feeds, suitable displays, and support tools. For document inspection, re-evaluation must also respond to significant shifts in threats. [Source: NIST SP 800-63A-4, Sections 3.12–3.13](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

The work environment should support reasoned decisions:

- Display each missing condition and data-source result rather than just one aggregate score.
- Permit pausing, flagging suspicion, and routing applications within authority scope.
- Restrict data exports, photo downloads, and result-editing permissions.
- Log who viewed, evaluated, changed, and why.
- Arrange supplemental review for applications or exceptions based on risk level.

Supplemental review is a policy-driven design choice, not a rule requiring two approvers for every remote attended application. CSPs still need anti-insider-collusion controls because humans can be deceived, bribed, or misuse privileges. [Source: NIST SP 800-63A-4, Section 3.2](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#fraud-management).

## 10. State Design and Handling Interruptions

A single `verified = true` state cannot represent the entire workflow. Applications need to distinguish completed steps, missing conditions, and whether results remain usable.

```text
CREATED
    -> EVIDENCE_RECEIVED
    -> VALIDATING
    -> READY_FOR_LIVE_SESSION
    -> VERIFYING_VIA_VIDEO
    -> PENDING_DECISION
    -> PROOFING_SUCCEEDED
    -> AWAITING_AUTHENTICATOR_BINDING
    -> ENROLLMENT_COMPLETED

Other branches depending on scenario:
    NEEDS_SUPPLEMENT / PAUSED / ESCALATED_EXCEPTION / FAILED
```

This is an illustrative state model for implementation, not a mandatory NIST state set. Systems may organize differently provided decision boundaries remain protected.

| Incident | Reasonable Handling |
| --- | --- |
| Video drops when observation is needed | Pause the affected step, record it, and restore conditions before continuing |
| Registrant leaves the frame | Do not infer off-camera actions met requirements; redo or switch path per workflow |
| Source service unavailable | Keep pending status; do not turn "uncheckable" into "passed" |
| Document glared or unreadable | Guide recapture or use another accepted method |
| Application transferred between agents | Controlled context handoff ensuring steps needing live interaction still run |
| User returns another day | Re-establish link to the in-progress application and check remaining validity |

If using a **continuation code** to link incomplete sessions, treat it as a temporary secret with a specific purpose. Under Revision 4, this code has at least 64 bits of entropy, is stored hashed, rate-limited on attempts, and invalidated after use. It cannot be replaced by sequential application IDs or merely re-asking date of birth. Lifetimes are set by the CSP per workflow; there is no single universal continuation code lifetime in the standard. [Source: NIST SP 800-63A-4, Section 3.9](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-continuation-codes).

Continuation codes link applications; they do not automatically finish missing proofing steps. They also differ from confirmation codes used to check address access or serve as part of an accepted verification method.

## 11. Exceptions and Accessibility

A legitimate person may fail standard flows due to lacking supported document types, recent name changes, weak devices, camera difficulties, disabilities, or language barriers. Good design needs help workflows and feedback mechanisms rather than forcing staff to invent ways to skip steps.

CSPs must document error and exception handling. Trusted referees can assist people unable to meet standard flows, yet this role has distinct training, decision-basis, and record requirements. A call with a senior staffer does not automatically become a valid trusted referee workflow. [Source: NIST SP 800-63A-4, Section 3.15](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#exception-and-error-handling).

Options may include rescheduling with suitable devices, providing interpreters, using other accepted evidence combinations, applying different verification pathways, or routing to a CSP-controlled location. Every option must be evaluated to provide appropriate overall assurance, rather than merely pushing the application past the next screen.

If the actual outcome fails to reach the level an RP requires, the system must reflect the true result and limit service. Do not attach an IAL2 label merely because significant support time was spent. Meanwhile, user notices should explain next steps without leaking details that could help attackers deduce exactly which values in sources are correct.

## 12. Privacy, Recording, and Data Protection

### 12.1. Minimal and Purposeful Collection

Verification sessions can process document photos, facial photos, video, voice, addresses, and device signals. CSPs must perform privacy risk assessments, explain collection purposes, clarify mandatory versus optional data, and limit usage.

Do not ask users to pan around their entire home or supply unrelated data just to boost feelings of certainty. Extra measures require clear purpose, risk basis, and collection limits.

When using biometrics, specific requirements for public notice, informed consent, protection, retention limits, and deletion must be evaluated. Manual photo comparison by an agent does not strip facial images of sensitivity. [Source: NIST SP 800-63A-4, Sections 3.3 and 3.11](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

### 12.2. Conditional Recording

If the CSP elects to record for fraud prevention and investigation, it must notify and obtain consent prior to recording, publish retention schedules, and publish deletion procedures. Recording consent does not automatically include consent to use video for model training or sharing for other purposes.

When users decline a collection option, the workflow must guide policy-permitted choices or how to request support. Software must not silently record before displaying consent choices.

### 12.3. Separating Operational Records from Raw Data

| Data Group | Purpose and Limitation |
| --- | --- |
| Decision logs | Store who decided, when, based on which policy and results |
| Validation results | Store status, source, and traceable references; avoid copying full source data |
| Evidence photos/video | Store in repositories with suitable access permissions and retention; avoid attaching to app logs |
| Biometric data | Manage per dedicated purposes and requirements, including samples or templates if any |
| Consent records | Record notice content, version, and user selection |

A reference design separates evidence storage from application-state databases, grants view permissions strictly by duty, and logs access. Never record private keys, cookies, or authentication codes in video archives. Proofing agents should not ask registrants to reveal passwords or login OTPs of another service; account-control proof steps must go through protocols and UIs built for that purpose.

## 13. Connecting Verification Results to Accounts and Authenticators

A dangerous flaw is verifying the right person on video yet sending the authenticator-binding link to an arbitrary address altered by another session. Hence, the post-call handoff must also be protected.

Under Revision 4, when binding an authenticator outside a single protected session with the user, the CSP must confirm presence of the right subscriber via a continuation code or comparison against biometrics captured at proofing per applicable workflow. Ordinary email channels do not automatically substitute for this requirement. [Source: NIST SP 800-63A-4, Section 4.2.12](https://pages.nist.gov/800-63-4/sp800-63a/ial/#initial-authenticator-binding-1).

IAM designs should preserve the linkage chain:

```text
Proofing application
    -> Processed evidence and version
    -> Verified identity and achieved IAL
    -> Right subscriber account
    -> Authenticator bound to right person
    -> Authentication, authorization, and lifecycle policies
```

Results from external providers must be ingested over authenticated server-side interfaces, bound to the exact application, and protected against duplicate processing. A browser parameter like `proofingPassed=true` is insufficient basis to activate an account.

For new employees, after proofing the system must still check HR sources, start dates, approvers, and granted roles. For account recovery, proofing can be one component re-establishing identity; the system still needs to handle lost authenticators, active sessions, and takeover risks. A successful call does not automatically revoke old keys or attacker sessions.

Remote attended in this lesson verifies **human beings**. Provisioning identities for workloads, services, or applications requires separate subject workflows and trust anchors; it cannot be replaced by a video call and treated as guaranteeing all service keys of that person.

## 14. Example: Provisioning an Account for a Remote Engineer

An enterprise wants to open an account for Mai before her start date. Policy selects a remote attended workflow meeting IAL2 and uses HR sources to determine employment relationships. This is the example's assumption, not a mandatory level for every employee.

1. Mai receives instructions on the official portal, learning accepted evidence and support options. The proofing application links to Mai's onboarding request.
2. The system captures an appropriate evidence combination. The verification team executes validation using approved tools and sources.
3. During the video session, the agent ensures observation conditions, checks items under their accountability, and verifies ownership of evidence per the chosen pathway.
4. When a photo feed has glare, the agent asks to redo the necessary step. If quality remains insufficient, the application is rescheduled or switched to another method rather than approving to meet her start date.
5. Upon satisfying all conditions, the result is recorded with the decider, pathway, IAL level, and evidence references. The CSP sends an appropriate proofing notification.
6. Mai binds an authenticator in a protected flow. IAM confirms HR status and grants only initial permission groups fitting her duties.
7. Production access, if needed, passes through separate approval workflows and strong authentication policies. Evidence data is kept or deleted per published policy.

If a manager calls the proofing agent saying "just mark passed, I know this person", the system must route the request through an authorized workflow. Personal acquaintance can be a business input, yet does not automatically replace required steps and assurance levels.

## 15. Measuring Quality and Interpreting Operational Results

| Metric | Meaning to Monitor |
| --- | --- |
| Completion rate | Can users finish the workflow or are they stranded midway |
| Recapture rate | Do camera conditions, instructions, or tools cause repeated errors |
| Wait and handle times | Operational capacity and user experience |
| Exception routing rate | Does the standard workflow fit the served community |
| Decision review results | Do agents and tools make consistent decisions |
| Post-enrollment confirmed fraud | Did passed applications exhibit issues missed by the workflow |
| Appeals and resolution time | Can legitimate users fix errors and regain access |

Specify denominators and time windows for every metric. A low observed fraud rate does not prove the system detects well if capacity to investigate misses is lacking. A high completion rate is also meaningless if agents routinely skip conditions to hit quotas.

When using biometric or image-analysis algorithms, evaluate under operational conditions with real devices and user populations, rather than relying solely on one general accuracy score published by a vendor. NIST mandates appropriate testing and monitoring for these technologies, alongside mechanisms to resolve registrant issues and appeals. [Source: NIST SP 800-63A-4, Sections 3.2, 3.6, and 3.11–3.14](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

## 16. Common Misconceptions

| Statement | Correct Understanding |
| --- | --- |
| "Having a video call means identity is verified." | Video is an interaction channel; resolution, validation, verification, and proper enrollment are still needed. |
| "Having an agent means it always reaches IAL3." | Remote attended using non-CSP-controlled devices is not the on-site attended model required for IAL3 in Revision 4. |
| "Full recording is a mandatory requirement." | Recording is conditionally optional; live observation and storing recordings are two distinct things. |
| "OCR reading accurately means the document is real." | Reading data does not replace checking evidence authenticity. |
| "Agent looking at face means no anti-deepfake needed." | Visual comparison can still be fooled by fake media or injection. |
| "Asked to blink so it cannot be spoofed." | Interaction is only one control layer, not ruling out all attacks. |
| "Non-Biometric Pathway processes no facial data." | The pathway may use manual photo comparison; privacy still must be evaluated. |
| "Poor network proves the user is committing fraud." | Distinguish insufficient quality, suspicious signals, and investigation conclusions. |
| "Proofing passed gives admin rights." | Access permissions still depend on policy, account, and business approval. |
| "Manager confirmation lets you skip steps." | Exceptions need separate workflows, authority, and records. |

Remote attended proofing delivers value only when agent participation sits inside a workflow with trustworthy evidence, secure channels, reasoned decisions, and protected account handoffs. Result scope must be accurately expressed so downstream IAM components use it without inferring higher assurance or privileges.

## References

- [NIST SP 800-63A-4 — Full text: terminology, roles, proofing types, and processes](https://pages.nist.gov/800-63-4/sp800-63a.html).
- [NIST SP 800-63A-4 — Identity Assurance Level Requirements: evidence, pathways, remote attended, and authenticator binding](https://pages.nist.gov/800-63-4/sp800-63a/ial/).
- [NIST SP 800-63A-4 — Identity Proofing Requirements: privacy, media controls, training, codes, and exceptions](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).
- [NIST — Official SP 800-63A-4 Publication Page](https://csrc.nist.gov/pubs/sp/800/63/A/4/final).
