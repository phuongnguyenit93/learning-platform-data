# Remote Unattended Proofing

## Objectives and Context

**Remote unattended proofing** is a remote, self-service method of proving identity. Registrants use their own devices to supply evidence and complete checks without interacting with an identity agent in the automated path.

In an Identity and Access Management (IAM) system, this method often appears when onboarding new users, elevating identity assurance levels, or running a re-verification workflow. Results must be bound to the right account before the system allows registering authenticators and using services.

This lesson belongs to the **Identity proofing** chapter and helps learners:

- Distinguish proofing methods from identity assurance levels.
- Clearly separate collection, resolution, validation, and subject verification.
- Identify risks from stolen documents, spoofed photos, video injection, and transaction swapping.
- Design outputs usable for account provisioning, MFA, identity federation, authorization, and auditing.

This lesson uses NIST SP 800-63A-4, official July 2025 edition, as its reference. Diagrams, states, and pseudocode below are design examples, not an IAL-certified implementation. [NIST — Identity Proofing and Enrollment](https://csrc.nist.gov/pubs/sp/800/63/A/4/final).

## 1. Understanding the Remote Unattended Method Properly

### 1.1. Two Classification Axes

NIST classifies proofing methods by location and agent attendance. For remote unattended, resolution, validation, and verification are automated; the location and device are not controlled by the Credential Service Provider, called the CSP. [NIST — Identity Proofing Types](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#identity-proofing-types).

| Method | Typical Context | Key Attention Point |
| --- | --- | --- |
| Remote unattended | User operates on their phone at home | Capture device and environment lie outside CSP control |
| Remote attended | User joins a video session with an agent | Live interaction takes place to execute proofing steps |
| On-site unattended | User operates at a managed kiosk | No agent attendance required, yet device and location are CSP-controlled |
| On-site attended | User completes workflow at a controlled location with an agent present | Inspection and interaction conditions differ from home self-service |

"Unattended" does not eliminate the need for governance, support, investigation, or appeals handling. Organizations still need accountable people for system decisions and exception cases.

If an application escalates to a video session or another method, the actual path used must be recorded. Do not describe an application solely by the initial automated path name when the final result relied on an additional workflow.

### 1.2. A Method Is Not an Assurance Level

**IAL — Identity Assurance Level** describes confidence in the identity that has been proven. "Remote unattended" describes how the workflow is organized.

Under 800-63A-4, IAL1 and IAL2 may use remote unattended methods if corresponding requirements are met; IAL3 requires on-site attended. IAL2 offers pathways using biometrics, without automated biometric matching, and digital evidence. [NIST — Identity Assurance Level Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

Therefore, descriptions like "has a camera", "has AI", or "eKYC integrated" are insufficient to conclude an IAL level.

Three questions must be separated in IAM architecture:

| Topic | Question to Answer |
| --- | --- |
| Proofing and IAL | Is the registrant actually the person bearing the claimed identity? |
| Authentication and AAL | Does the person signing in control the authenticator bound to the account? |
| Federation and FAL | Are authentication results and attributes transferred from the IdP to the app appropriately protected? |

For instance, entering the right OTP sent to a newly declared phone number demonstrates the ability to receive codes at that moment. It does not automatically confirm the entire declared legal identity. Similarly, someone who completed proofing still needs authentication mechanisms for subsequent accesses.

## 2. What Must the Process Prove?

### 2.1. Resolution, Validation, and Verification

Three steps can be framed as three questions:

| Step | Question | Consequence If Skipped |
| --- | --- | --- |
| Identity resolution | Does this set of information distinguish one person in the served population? | Confusing two people with the same name or creating unrecognized duplicate records |
| Identity validation | Is the evidence authentic and valid, and are attributes accurate? | Accepting forged documents or merely self-asserted data |
| Identity verification | Is the participating person the subject of the validated evidence? | Accepting someone using another person's genuine document |

After completing proofing steps, the system can enroll the registrant into a subscriber account and bind authenticators. NIST also separates proving identity from determining whether that person is eligible for a service or benefit. [NIST — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-proofing-and-enrollment).

In the contractor portal example, accurately identifying Minh does not mean Minh has been approved to join a project. The portal still needs to check contracts, sponsoring units, and permission scopes.

### 2.2. Collection Does Not Equal Verification

A common sequence is photographing a document, running OCR, and asking the user to confirm content. Each action carries different value:

- Capturing photos produces inputs for subsequent checks.
- OCR converts image content into structured data.
- User confirmation helps fix input typos or recognition errors.
- Validation requires trusted bases to evaluate authenticity and accuracy.
- Subject verification requires linking the participant to the validated evidence.

OCR reading a document number does not prove that number was genuinely issued by an issuing authority. A readable QR code also does not automatically prove data trustworthiness: you must know what the code contains, whether it has cryptographic protection, and how the issuing source is checked.

### 2.3. Evidence Strength

NIST's FAIR, STRONG, and SUPERIOR labels depend on issuance processes, validation capabilities, and support for subject verification. A high-resolution photo does not automatically elevate evidence strength. [NIST — Evidence Strength Requirements](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#evidence-strength-requirements).

At IAL2, evidence sets are specified in combinations: one FAIR plus one STRONG, two STRONG, or one SUPERIOR. Each combination must also accompany appropriate validation and verification steps; one cannot merely count uploaded photos. [NIST — IAL2 Evidence Collection](https://pages.nist.gov/800-63-4/sp800-63a/ial/#evidence-collection-1).

In product design, establish a profile for each accepted evidence type:

| Profile Item | Design Question |
| --- | --- |
| Issuing source | Which organization issued it and how is the issuance process evaluated? |
| Authenticity | By what method does the system check security features or signatures? |
| Attributes | Which attributes come from the evidence, and which need supplemental checks? |
| Evidence ownership | How does the registrant prove connection to the evidence? |
| Limitations | Which cases cannot be processed with existing images or devices? |

For example, when receiving a chipped document yet reading only text on the photo, the system must not assume it checked the cryptographic data inside the chip.

## 3. Illustrative Flow for a Contractor Portal

Suppose an organization needs to verify contractor identities before activating internal access. The portal chooses a self-service path with document collection and face matching for eligible applications.

Evidence counts, validation sources, and verification methods must be chosen per an approved IAL policy. The diagram below describes only the stages of this path.

```mermaid
flowchart TD
    A[Start registration] --> B[Data notice and method selection]
    B --> C[Create protected proofing transaction]
    C --> D[Collect evidence per policy]
    D --> E[Resolve identity]
    E --> F[Validate evidence and attributes]
    F --> G[Verify registrant owns evidence]
    G --> H[Evaluate risk and aggregate results]
    H --> I{Eligible to complete?}
    I -->|Yes| J[Record result and enroll]
    J --> K[Bind authenticator to right subject]
    K --> L[Notify and activate per policy]
    I -->|Needs supplement| M[Recapture or switch to suitable path]
    I -->|Failed| N[Close transaction and provide support guidance]
```

Stages may be reordered or executed in parallel to reduce wait times. However, success decisions must rest on complete results belonging to the same application and the same policy version.

### 3.1. Preparing the User

Before turning on the camera, the interface should clearly explain:

- Which evidence types are accepted and need to be prepared.
- Required devices, browsers, or features.
- Expected steps and the possibility of needing retries.
- Which data is collected, its purpose, and how to receive support.
- Alternative methods if the user lacks suitable devices or evidence.

NIST emphasizes upfront guidance, plain language, and evaluating flows with representative users. Users do not need to understand IAL terminology to prepare the right evidence. [NIST — Customer Experience Considerations](https://pages.nist.gov/800-63-4/sp800-63a/customer/).

An example of an appropriate message is: "Glare is covering the upper corner of the photo. Please tilt the document and take the photo again." The UI does not need to show internal check codes or model names to users.

### 3.2. Collection and Resolution

Every evidence file must bind to the current transaction, expected evidence type, and capture version.

If Minh replaces a blurry photo with a new one, validation results from the old photo must not continue being used as results for the new photo. Version references or integrity trails are needed for each artifact.

For Vietnamese names, storing both raw data and normalized forms for cross-checking may be needed. Stripping diacritics or reordering name parts is merely a data-processing step; do not automatically merge two people just because normalized strings match.

When potential duplicate records are detected, the system must distinguish old accounts, input typos, and fraudulent behavior. "Found identical data" is a signal to process, not a final conclusion.

### 3.3. Checking Evidence and Attributes

Results can be separated into distinct groups:

```text
evidence_authenticity:
  method: approved-check-method
  outcome: PASS | FAIL | INCONCLUSIVE

attribute_validation:
  source_reference: authorized-cross-check-source
  validated_attributes: validated-attribute-set
  outcome: PASS | FAIL | INCONCLUSIVE

evidence_ownership:
  method: subject-verification-method
  outcome: PASS | FAIL | INCONCLUSIVE
```

Do not compress all three groups into one `document_score` value and use one threshold for all decisions.

For instance, a document photo may read clearly and look properly formatted, yet the cross-check source is currently down. The right status is missing required validation result—not auto-PASS because the photo looks crisp.

### 3.4. Verifying the Participating Person

In the illustrative biometric path, the system compares facial samples captured during the transaction against reference photos from validated evidence or sources.

Evaluate independently:

1. Is the sample of sufficient quality for comparison?
2. Does the person appearing correspond to the reference photo?
3. Are there signs of spoofing in front of the sensor?
4. Are there signs of data substitution or alteration along the capture path?
5. Is the result bound to the exact transaction, evidence, and capture attempt?

Face matching answers a different question than document authenticity. A face matching the photo on a forged document still fails to complete proofing.

## 4. PAD, Liveness, and Image Data Injection

### 4.1. Two Distinct Attack Surfaces

**Presentation attack** targets the biometric capture sensor, such as placing a photo or replay screen in front of the camera.

**Digital injection** injects or substitutes data between the capture point and the processing component, such as swapping a camera stream or sending fake media into an unprotected intake path.

**Liveness detection** is a group of techniques helping evaluate live presence. **PAD — Presentation Attack Detection** covers detecting presentation attacks more broadly than merely asking someone to blink.

NIST requires PAD for remote biometric collection and comparison, alongside specific requirements on sensors, modified-media analysis, and protected transmission channels. PAD or a single face-matching check does not address all forms of data injection. [NIST — General Requirements, Sections 3.1.11 and 3.14](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

### 4.2. Analyzing by Layer

| Layer | Example Control Objective |
| --- | --- |
| Capture device | Increase confidence that inputs originate from supported sensors and environments |
| Capture session | Bind media, challenges, and results to the same execution |
| Media processing | Search for signs of editing, spoofing, or anomalies |
| Biometrics | Evaluate quality, PAD, and matching for dedicated purposes |
| Backend | Reject browser-declared "passed" flags |
| Decision aggregation | Combine mandatory results and risk per defined policy |

Layers support one another. For instance, TLS protects the connection yet does not prove video prior to sending was real. A properly integrated SDK also does not replace backend verification of results and transaction binding.

Asking users to turn their heads or read a random string can be one component of controls. Its effectiveness must be evaluated against relevant attack types; never infer that having motion already blocks deepfakes.

### 4.3. Do Not Equate Model Error Rates with Fraud Rates

| Metric | What Is Measured |
| --- | --- |
| False match rate — FMR | Erroneously matching two samples from two different people |
| False non-match rate — FNMR | Failing to match two samples genuinely belonging to the same person |
| PAD performance | False acceptance or rejection rates under presentation attack tests |
| Completion rate | Do starters make it all the way through the workflow? |
| Confirmed fraud | Fraudulent applications investigated and confirmed under measured conditions |

A matcher's FMR is not the probability that the entire workflow gets spoofed. Test samples, devices, lighting conditions, user distributions, and retry allowances all affect how results are interpreted.

Systems also need to check impacts across user groups and avoid treating every mismatch as intentional fraud. If using 1:N biometric search to detect duplicates, NIST prohibits denying enrollment based solely on automated results without manual review to rule out false positives. [NIST — Requirements for the Use of Biometrics](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-use-of-biometrics).

## 5. Protecting Transactions from Start to Enrollment

A critical flaw can happen even when a provider checks every document accurately: person A's result gets bound to person B's account or session.

In the example, the contractor portal creates transactions server-side and ties them to a protected registration context. The browser must never choose the target account when returning results.

### 5.1. Server-Side State

```text
proofing_transaction:
  transaction_id: prf-82c1
  pending_registration_id: reg-1042
  protected_context_reference: registration-context-reference
  policy_version: contractor-proofing-v3
  target_ial: IAL2
  evidence_manifest_version: 4
  provider_job_id: job-394a
  required_checks: policy-check-list
  expires_at: expiration-timestamp
  state: IN_PROGRESS
```

`target_ial` is the workflow's goal, not the achieved level. When failing or lacking checks, the system must never copy the target value into the result.

An illustrative state set:

| State | Meaning |
| --- | --- |
| IN_PROGRESS | Currently collecting or processing |
| RETRY_REQUIRED | A step must be retried within policy scope |
| REVIEW_REQUIRED | Requires exception handling or further review |
| PROOFED | Valid proofing decision obtained; not yet synonymous with service access |
| ENROLLED | Enrolled into account and completed corresponding conditions |
| REJECTED | Did not satisfy current workflow |
| EXPIRED | Transaction expired |

State transitions require explicit rules. A late-arriving result must never automatically turn an EXPIRED or REJECTED application into ENROLLED.

### 5.2. Results from External Services

If using document or biometric checking providers, the backend must verify result sources per the agreed integration protocol.

Necessary design points in the example include:

- Verifying authenticity and integrity of responses or webhooks.
- Matching tenant, job ID, transaction, and evidence version.
- Preventing event replay and handling duplicates idempotently.
- Fetching final results over an authenticated server channel if required by protocol.
- Never trusting `success=true` sent by browser JavaScript.
- Keeping decision policy on the backend; a provider returning component results does not automatically grant user permissions.

If a webhook lacks an evidence version reference, the backend may need to poll job status via API or maintain separate job mappings per capture attempt. The goal is never using a previous capture's result to approve a new capture.

### 5.3. Result Aggregation Pseudocode

The snippet below illustrates logic only; domain checks must still be implemented per the actual IAL profile and technology.

```text
handle_provider_event(event):
    require(authentic_provider_event(event))
    require(event_within_allowed_time_window(event))

    begin_database_transaction()

    tx = load_and_lock_transaction(event.transaction_id)
    require(tx exists)
    require(event.provider_job_id == tx.provider_job_id)
    require(event.tenant_id == expected_tenant)
    require(event.evidence_version == tx.evidence_manifest_version)

    if provider_event_already_processed(event.event_id):
        return_previously_recorded_result()

    require(tx.state allows_this_event)
    require(now < tx.expires_at)

    store_verified_component_result(tx, event)
    mark_provider_event_processed(event.event_id)

    if mandatory_result_is_inconclusive(tx):
        move_to_retry_or_review_by_policy(tx)
    else if mandatory_result_failed(tx):
        move_to_rejected_or_review_by_policy(tx)
    else if all_required_checks_complete(tx):
        policy = load_exact_policy_version(tx.policy_version)

        require(all_evidence_has_required_validation(tx, policy))
        require(all_evidence_has_required_ownership_verification(tx, policy))
        require(identity_resolution_accepted(tx, policy))
        require(fraud_review_requirements_satisfied(tx, policy))
        require(result_set_refers_to_current_artifacts(tx))

        proofing_record = create_proofing_record_once(
            registration = tx.pending_registration_id,
            achieved_assurance = determine_achieved_assurance(tx, policy),
            methods = actual_methods_used(tx),
            policy_version = tx.policy_version
        )

        tx.state = PROOFED
        queue_post_commit_enrollment_work(proofing_record)

    commit_database_transaction()
```

Notably, transitioning to PROOFED does not happen merely because the last webhook carried a "pass" result. The backend must verify the entire mandatory result set.

Post-commit enrollment work also needs idempotency so duplicate queue deliveries do not create multiple accounts. If sending notifications fails, the system monitors and retries per workflow; never hide errors by deleting transaction trails.

### 5.4. Protecting the Transition to Authenticators

Imagine Minh finishes photographing documents and verifying her face on a real phone. An attacker initiated a registration request on another device and tries to intercept the result to register their own key.

If the system asks only "did Minh's proofing succeed?" and lets any session knowing the application ID bind an authenticator, the workflow can hand the account to the wrong person.

Designs must tie proofing results to the exact registration context and confirm authenticator binding belongs to the intended subject. When switching devices or completing in another session, a protected continuation mechanism is required instead of public links carrying application IDs.

NIST specifies methods for binding authenticators and confirming subscriber presence when binding occurs outside the same protected session. At IAL2, there is also a requirement to send a proofing notification to a validated address. [NIST — IAL2 Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

## 6. Fraud Risks and Layered Handling

NIST lists threat groups such as impersonation, synthetic identities, evidence abuse, social engineering, and infrastructure attacks. AI techniques can assist or scale these attack types. [NIST — Threats and Security Considerations](https://pages.nist.gov/800-63-4/sp800-63a/security/).

In the contractor portal, the following design scenarios can be built:

| Scenario | What Must Be Detected or Prevented |
| --- | --- |
| Stranger uses photo of Minh's genuine document | Genuine evidence does not prove the participant is Minh |
| One person creates multiple applications using name variations | Requires resolution, data linkage, and duplicate investigation |
| Bot submits bulk requests | Requires multi-signal rate limiting and processing-cost management |
| Old passing results replayed | Transactions, events, and decisions must follow proper lifecycles |
| User tricked into proofing for an attacker-controlled account | Requires protecting account handoff and clearly explaining workflow purpose |
| Support staff arbitrarily skips mandatory steps | Requires permission limits, exception workflows, and approval trails |

An unusual IP address may be a risk signal yet does not prove fraud on its own. Users may use corporate networks, mobile networks, or privacy tools.

Similarly, multiple retries may stem from low-end devices or motor impairments. Combine signals and provide support paths so technical difficulties are not turned into fraud accusations.

Failure messages should give users enough info for next steps while avoiding turning APIs into data-probing tools. For instance, do not return details stating which name and birth date a specific document number matches in reference sources.

## 7. Exceptions, Accessibility, and Appeals

### 7.1. Categorize Causes Before Choosing Actions

| Cause | Handling Direction in Example |
| --- | --- |
| Blurry or cropped photo | Guide recapture; reasonable retry limits |
| Reference source temporarily failing | Allow continuing later or switch to an approved method |
| Evidence not yet supported | Offer alternative evidence choices or paths |
| New name not yet synced across sources | Exception handling with supplemental basis |
| Camera unusable | Offer support channel or suitable alternative method |
| Signs of forgery | Hold decision per policy and route to investigation when needed |

Do not lower matching thresholds arbitrarily just to let users pass. If switching methods, the system must record the actual method, supplemental steps, and final assurance level.

NIST requires easy-to-find, easy-to-use problem resolution and appeals mechanisms; workflows may use trusted referees for exception cases under applicable conditions. [NIST — General Requirements, Sections 3.6 and 3.15](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

### 7.2. Unattended Is Not Necessarily Instantaneous

A self-service path may involve service wait times, cross-source checks, or non-instant confirmation steps. No video call does not mean every application must be approved in seconds.

The UI should show in-progress, retry-needed, or support-needed states. Never display "success" when the backend has only received photos without a decision yet.

For example, if the post-capture screen says "Account verified", users may misunderstand while document checks are still pending. A more accurate message is "Information received. We are checking your application."

### 7.3. Support Must Not Create Shortcuts Bypassing Controls

Support staff need appropriate permissions to view status and guide users, yet must not inherently hold permission to flip any application to PROOFED.

Where exception-approval authority exists, define accepted bases, approvers, authority limits, and auditing. For sensitive cases, organizations may choose to separate investigators and approvers per policy.

## 8. Privacy and Data Management

Document photos, facial photos, biometric templates, and reference data create privacy impacts even when the final decision is rejection.

NIST emphasizes data minimization, purpose limitation, and clear notice at collection time. Collecting and using biometrics requires informed consent per applicable requirements; a link to a long policy does not replace plain explanations inside the workflow. [NIST — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63a/privacy/).

### 8.1. Separating Data by Purpose

| Data Group | Example | Required Design Handling |
| --- | --- | --- |
| Raw media | Document photos, captured video | Dedicated protected store, accessed and retained per specific purpose |
| Component results | Validation outcomes, matching status | Bind method, source, and version |
| Proofing record | Achieved level, timestamp, method, policy | Serves as evidence for enrollment decision |
| Account record | Internal identifier, linked authenticators | Serves authentication and account lifecycle |
| Audit event | Transaction ID, state transition, actor | Traceability without copying raw data into logs |

Do not send full document photos to every application needing to know a user passed proofing. Verified results and genuinely needed attributes can be provided per agreement.

### 8.2. Retention Policies Must Cover Providers

In the example, design docs must specify separate retention periods and purposes for raw photos, biometric samples, decision results, and logs.

If a provider stores copies or uses subprocessors, deleting from the application database does not complete the data lifecycle. Clarify how to request deletion, handle backups, and record results under applicable policies.

Do not invent one uniform retention period and call it "the NIST retention period" for every system. Organizations must decide based on purpose, applicable requirements, and risk assessment.

### 8.3. Limiting Data in Logs

An illustrative event:

```json
{
  "event": "proofing_state_changed",
  "transaction_id": "prf-82c1",
  "from_state": "IN_PROGRESS",
  "to_state": "RETRY_REQUIRED",
  "reason_code": "CAPTURE_QUALITY_INSUFFICIENT",
  "policy_version": "contractor-proofing-v3",
  "component_result_reference": "result-92a"
}
```

The event does not need to contain document numbers, facial photos, OTPs, tokens, or public media URLs. Reference data also needs authorization because it can lead to sensitive records.

## 9. Connecting Results to the IAM Lifecycle

### 9.1. Proofing Records Need Provenance

NIST requires subscriber accounts to record details such as proofing method, validation and verification methods, achieved IAL level, exceptions, and linked authenticators. [NIST — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

In the contractor portal, result records should distinguish:

- Target level and level actually achieved.
- Policy, method, and result source.
- Decision timestamp.
- User's internal identifier after mapping completes.
- Revoked, suspected, or re-verification-needed status if any.

A `verified=true` flag does not tell applications how the user was checked or whether the evidence remains suitable for the current action.

### 9.2. Proofing Does Not Automatically Grant Permissions

After Minh is verified, the portal still needs to check sponsoring units and assigned work:

```text
Allow viewing project documents when:
    account is active
    AND contract or collaboration relationship is in force
    AND a role is granted for the project
    AND document access conditions are satisfied
    AND session and authentication context satisfy policy
```

Here, RBAC determines roles; ABAC may use project, department, duration, or document sensitivity attributes. Least privilege requires granting strictly job scope, even when identity was verified at a high level.

For privileged accounts, organizations also need controls on approval, strong authentication, grant duration, and auditing per separate policies.

### 9.3. SSO, Recovery, and Revocation

If an IdP passes identity assurance attributes via OIDC or SAML, applications need to understand attribute semantics and trust the issuer per agreement. A self-asserted frontend claim does not replace a proofing record.

When authenticators are lost, recovery workflows must specify how to return the account to the right subject. Do not treat a few facts once seen on a document as secrets usable for every recovery request.

If enrollment of the wrong person is discovered, the organization must coordinate locking related accounts, revoking sessions or tokens per architecture, investigating entitlement changes, and correcting shared assurance info. Merely marking "proofing invalid" in one table will not necessarily stop active application sessions.

### 9.4. Boundary with Workload Identities

This process applies to individuals. A service account or workload needs to be established through machine identity management, credential issuance, and appropriate authorization mechanisms.

One cannot use an employee having photographed a document successfully to conclude every workload they create is trustworthy or deserves broad permissions. Workload ownership and permissions must be managed separately.

## 10. Testing Design and Measuring Effectiveness

The scenarios below are recommendations for the illustrative deployment; they are not test results from a running system.

| Scenario | Expected Behavior |
| --- | --- |
| OCR passes yet evidence validation lacks results | Do not complete proofing |
| Face matches yet mandatory anti-spoofing check fails | Do not auto-approve |
| Result from transaction A submitted for application B | Reject binding |
| Valid webhook sent repeatedly | Do not create duplicate decisions or accounts |
| Two webhooks concurrently complete one transaction | Only one decision takes effect |
| Result arrives after transaction expires | Do not auto-enroll |
| Evidence replaced, then old version result arrives | Do not apply old result to new evidence |
| Reference source disconnected | Hold appropriate status, do not default to PASS |
| Application raises suspected biometric duplicate | Handle per policy and require relevant review |
| Proofing completes yet authenticator bound from another context | Require valid confirmation mechanism |
| User lacks suitable camera | Offer support guidance or alternative path |
| Staff changes exception decision | Requires authority and audit trail |

Do not track only PASS rates. Track step completion rates, processing times, recapture counts, errors by device, path switches, appeal outcomes, and confirmed fraud.

Example dummy metrics:

| Milestone | People Remaining in Flow |
| --- | ---: |
| Started | 1,000 |
| Capture succeeded | 900 |
| Validation completed | 800 |
| Verification completed | 760 |
| Enrollment completed | 740 |

End-to-end completion rate is 740/1,000 = 74%. Reporting only 740/760 at the final step may cause operations teams to miss users who dropped off earlier.

These numbers do not tell how many applications are fraudulent. Define denominators, observation windows, and fraud-confirmation methods before comparing providers or changing models.

## 11. Misunderstandings That Commonly Lead to Flawed Designs

| Misunderstanding | What Needs Correction |
| --- | --- |
| Unattended means nobody is accountable | Still needs operations, exception handling, investigation, and appeals |
| Having a document photo means verified | Collection and OCR do not confirm authenticity |
| Matching selfie is enough | Still requires evidence, attributes, media provenance, and transaction binding |
| Having liveness stops all deepfakes | Must consider PAD, injection, and technical limits |
| Two photos equal two pieces of evidence | Strength and independence must be evaluated per policy |
| All failures are fraud | Distinguish quality, accessibility, source errors, and suspicion |
| Passed proofing opens all resources | Authorization still follows job scope and lifecycle |
| Approval is the end | Enrollment, authenticator binding, notification, recovery, and revocation remain |

A remote unattended proofing design can clearly explain each conclusion: which identity was established, which evidence was validated, how the participant was linked to the evidence, and by what mechanism the result bound to the account. From those conclusions, IAM gains a sound basis to provision and manage access for the right subject.
