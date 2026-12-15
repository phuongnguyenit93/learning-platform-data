# Remote Verification in Identity Proofing

## 1. What Is Remote Verification?

**Remote identity proofing** is the process of establishing confidence that **the person requesting to create or recover a digital identity is indeed who they claim to be**, when that person is not physically present before a verifier at an intake location. Steps may occur entirely online—such as uploading documents, recording a short video, cross-checking against authoritative data sources, and conducting a video interview—or combine automated processing with manual review.

In **Identity and Access Management (IAM)** lifecycle management, remote verification typically occurs at the **Joiner** stage to ensure accounts are created for the right employee, collaborator, or partner. It may also be needed during **account recovery**, re-linking credentials, or handling a high-risk identity change.

A sound workflow must clearly answer:

1. **Which identity is being claimed?** Are there enough attributes to distinguish this person from others?
2. **Is the evidence valid?** Are the document, record, or reference source trustworthy, current, and consistent?
3. **Is the participant really the subject of the evidence?** Does the system have strong enough grounds to prevent impersonation?
4. **Does the confidence level fit the permissions to be granted?** Accessing an internal forum and accessing a financial system may require different policies.
5. **Can the decision be proven later?** Who decided, under which process, at what time, and which exceptions were approved?

**Remote verification is not the same as remote login.** Someone who already has an account can log in using a password, passkey, and MFA without redoing the entire identity proofing process. Conversely, a first-time registrant may pass identity verification yet still need to enroll credentials and receive access approval.

## 2. Distinguishing Proofing, Authentication, and Authorization

Often-confused concepts:

| Activity | Primary Question | Typical Output |
|---|---|---|
| **Identity resolution** | Is there enough info to distinguish this person from others? | Candidate identity profile and linking key |
| **Evidence validation** | Is the submitted document or source valid, authentic, and consistent? | Evidence check result |
| **Identity verification** | Is the person registering really the person described by the evidence? | Subject-to-evidence matching result |
| **Enrollment** | Which account/credentials will the approved identity link to? | Identity ID, account, and linked credentials |
| **Authentication (AuthN)** | Does the logging-in user control the linked credentials? | Login session or authentication assertion |
| **Authorization (AuthZ)** | What is this identity allowed to do on which resources? | Grant, deny, or restrict decision |

For example, HR creating an "Employee A" record supplies business facts. A remote person submitting documents and completing matching checks to prove they are A is **proofing**. When A later logs in with a passkey, that is **authentication**. When the system decides A can only read reports per role, that is **authorization**.

Three conceptual axes help analyze assurance requirements:

- **IAL — Identity Assurance Level:** assurance level of the identity establishment process.
- **AAL — Authenticator Assurance Level:** assurance level of the login authentication mechanism.
- **FAL — Federation Assurance Level:** assurance level when exchanging authentication evidence in a federated identity model.

Specific levels and requirements depend on the standard or organizational policy in force; **never assume strong MFA equals strong proofing**, or that an SSO/federation connection automatically makes the initial identity more trustworthy.

## 3. Common Remote Verification Models

Not every remote workflow uses facial matching or ID cards. The method depends on the subject, risk level, evidence sources, and legal conditions.

| Model | Execution | When Suitable | Limitations |
|---|---|---|---|
| **Automated self-service** | Capture documents or digital evidence, check validity, match registrant if needed | High scale, standardized flows, verification tooling available | Exposed to fake photos/videos, recognition errors, or data quality issues |
| **Human verifier over video** | Trained staff interact live, inspect evidence, and ask appropriate questions | Complex cases or supplemental verification needed | Resource-intensive; requires controls against video/deepfake spoofing |
| **Verified source cross-check** | Use HR records, registration sources, authoritative attributes, or trusted digital credentials | Clear provenance and reliable linkage to the requester exist | Accurate data does not necessarily prove the acting person is the subject |
| **Hybrid approach** | Automated initial checks, routing to human reviewer upon risk signals | Most enterprise flows needing both scale and control | Must define escalation thresholds and approval accountability |
| **Controlled alternative channel** | In-person location or special access path with a sponsor | Users lacking suitable devices, documents, or technology support | Requires equivalent policy controls and auditing |

**"Remote" describes the execution channel**, not a fixed measure of verification quality. A well-designed remote flow can leverage strong evidence; a video call lacking anti-spoofing measures may still be insufficiently trustworthy for sensitive tasks.

## 4. End-to-End Remote Verification Workflow

A typical workflow consists of eight stages. Specific technologies are chosen based on risk and system capabilities.

### 4.1. Step 1 — Initiate Request and Define Purpose

Proofing requests may stem from hiring, project onboarding, identity recovery, or risk events. The system must identify the **purpose**, target identity, required assurance level, and time limits.

For example: HRIS already holds an internal employee ID, start date, and approved contract status. IAM creates a proofing session bound to a **request ID** and **stable subject ID**, rather than looking people up solely by full name or email.

Before collecting data, provide clear notice on the method, required data types, processing purpose, support mechanisms, and alternative options if automated channels cannot be completed.

### 4.2. Step 2 — Identity Resolution: Distinguishing the Right Subject

**Identity resolution** identifies attributes sufficient to pinpoint a specific identity within the managed scope. It may use combinations of employee ID, contract ID, evidence-issuer ID, and verified attributes.

Notes:

- Full name, phone number, or email are **not immutable identity keys**.
- Never merge two records simply because names or emails match.
- One person can hold multiple contracts; an existing HR record does not mean the person submitting evidence is entitled to claim that record.
- Source data may lack diacritics, reflect name changes, vary in format, or contain typos; conflicting cases must route to review.

### 4.3. Step 3 — Limited Evidence Collection

Depending on policy, the system may request identity documents, digital credentials, authoritative source evidence, or alternative verification options. Here, verify **which evidence is truly needed for the defined goal**.

For photo IDs, the system may capture front/back images, required fields, and presence evidence of the participant if that is an approved method. Do not demand biometrics or full national ID numbers from every user by default when that data is unnecessary.

### 4.4. Step 4 — Evidence Validation: Checking Authenticity and Validity

Depending on evidence type and technical capabilities, perform:

- Structural and consistency checks: format, expiration, required fields, machine-readable zones, or digital signatures where available.
- Inspection for tampering or forgery indicators in images, videos, or records.
- Cross-checking with the **issuing source or trusted data source** via authorized interfaces when possible.
- Verifying the evidence has not been revoked or invalidated if the source provides status info.
- Detecting anomalous reuse of one piece of evidence across multiple records, per anti-fraud and data protection policies.

**OCR only extracts text from images.** OCR reading a name and document number does not prove the document is genuine. Likewise, a sharp photo does not prove a document remains valid or belongs to the claimant.

### 4.5. Step 5 — Identity Verification: Binding the Requester to the Evidence

After evaluating the evidence, the system needs mechanisms to verify that **the participating person is indeed the subject linked to the evidence**. Measures may include:

- Live verification with a remote human verifier following trained procedures.
- Comparing a live photo against the document photo if that method is approved.
- Checking real presence (*presentation attack detection — PAD*) to mitigate printed photos, replayed videos, masks, or synthetic media.
- Using digital credentials already bound to the subject via a trusted source when proper verification mechanisms exist.
- Escalating to an independent check channel when anomalies appear or confidence is insufficient.

**PAD/liveness does not equal identity verification.** A video that looks like a real person does not prove the person in the video is the person on the ID document. Conversely, a high face-match score is insufficient to conclude the document is valid or the person is authorized into the organization.

### 4.6. Step 6 — Risk Assessment and Decision

Results from prior steps are aggregated per policy. Decisions may be:

| Outcome | Meaning | Action |
|---|---|---|
| `APPROVED` | Evidence and verification satisfy requirements | Proceed to enrollment and access approval |
| `MORE_EVIDENCE_REQUIRED` | Insufficient data or resolvable discrepancies | Request supplements or switch method |
| `MANUAL_REVIEW` | Risk signals or exception cases present | Assign to authorized reviewer, record rationale |
| `REJECTED` | Fails policy or invalid evidence detected | Reject per workflow; provide appropriate appeal/remediation channel |
| `EXPIRED` | Session or request timed out | Start a new request; do not reuse old data/sessions against policy |

Never rely on a single recognition tool score as the **sole final decision** for all cases. Account for recognition errors, conflicting evidence, data sources, real-person impact, and review mechanisms when needed.

### 4.7. Step 7 — Enrollment and Linking to IAM

Only when proofing **meets requirements** and the business relationship is **approved** does IAM link the outcome to a technical identity:

1. Map the verified subject to the person in HRIS, contract systems, or authoritative sources.
2. Record the **internal identity ID** and sufficient proofing status, avoiding storing full sensitive payloads unnecessarily.
3. Create or activate the IdP account at the valid time.
4. Set up credentials, MFA/passkey, and appropriate recovery workflows.
5. Grant baseline access via RBAC/ABAC; sensitive access requires additional policy approvals.
6. Sync to applications via SCIM/API, then verify state at target systems.

Proofing outcomes **do not grant permissions themselves**. Someone whose identity is proven may still be withheld permissions if their contract is not yet effective or resource owners have not approved.

### 4.8. Step 8 — Audit Trail, Expiration, and Re-Verification When Needed

The system stores processing status, method used, assurance level achieved, check sources, timestamps, approvers, and exceptions. Sensitive raw data is retained only within authorized durations and scopes.

A proofing outcome may need re-evaluation upon **core identity changes, transitions to higher-sensitivity permissions, impersonation signals, or post-incident access recovery**. Not every login or department transfer requires redoing full proofing.

### 4.9. Decision Diagram

```mermaid
flowchart TD
    A["HRIS / sponsor creates proofing request"] --> B["Notify purpose and collect minimal data"]
    B --> C["Identity resolution"]
    C --> D{"Sufficient to distinguish subject?"}
    D -->|No| E["Request supplement / exception handling"]
    D -->|Yes| F["Capture and validate evidence"]
    F --> G{"Evidence valid?"}
    G -->|Unclear| E
    G -->|No| H["Reject / route to review"]
    G -->|Yes| I["Verify requester is subject of evidence"]
    I --> J{"Meets required trust level?"}
    J -->|Insufficient| E
    J -->|Failed| H
    J -->|Passed| K["Decision APPROVED and log"]
    K --> L{"Work relationship and access approval valid?"}
    L -->|No| M["Hold unactivated / deny access"]
    L -->|Yes| N["Bind identity, IdP, MFA, and provisioning"]
    N --> O["Reconcile actual account and permissions"]
    E --> P["Authorized review / alternative channel"]
    P --> F
```

## 5. Evidence, Strength, and Verification Limits

Proofing quality depends on **evidence reliability** and **verification capability**, not the number of uploaded images.

| Evidence Type | Strengths | Limits to Manage |
|---|---|---|
| Documents issued by authoritative bodies | Can carry identity attributes and anti-counterfeit features | Photos are easily edited; verify issuance/validity where feasible |
| Verifiable digital credentials | Signatures and issuing source can be verified | Must check issuer, status, subject binding, and anti-replay |
| HRIS / contract records | Confirms work relationship, effective date, and manager | Does not prove the person submitting the request is the person in the record |
| Video call with human verifier | Handles complex cases and behavioral observation | Vulnerable to video/voice spoofing; verifiers can make mistakes |
| Biometric matching when permitted | Helps compare registrant and reference photo | Subject to error rates, privacy risks, presentation attacks, and synthetic media |
| Device, channel, and behavioral checks | Detects anomalous session indicators | Supporting signal only; does not independently prove legal identity |

**There is no rule of "more evidence is always better".** Two photos taken from the same forged document do not constitute two independent verification sources. Evidence sharing a common source or common weakness must be evaluated as a dependent group to avoid inflating confidence.

When the issuing source cannot be queried directly, outcomes must reflect the limitation: "structurally/visually inspected" differs from "verified at issuing source".

## 6. Threats to Remote Verification

Remote verification introduces attack vectors less common in in-person workflows. Build a threat model covering captured data, transport channels, service providers, and final decisions.

### 6.1. Forged Documents and Artifacts

Attackers may edit photos, use stolen documents, build synthetic profiles, or alter displayed fields. Controls include validating data/evidence against authorized sources, tamper detection, consistency checks, and routing to review when confidence is insufficient.

Do not let "looks plausible" or successful OCR become the sole acceptance criterion.

### 6.2. Presentation Attacks and Deepfakes

Fraudsters may use static photos, replayed videos, another device's screen, masks, or AI-generated content. PAD tools, time-bound interactive challenges, capture-stream integrity analysis, and human reviewers reduce risk, yet **no single measure guarantees protection against every spoofing method**.

**Liveness checks** must be distinguished from defeating all deepfakes: a simple blink or head-turn check can be emulated. Verification rigor must match risk and the real capabilities of the chosen solution.

### 6.3. Channel Hijacking or Workflow Redirection

Phishing links, compromised emails, SIM swaps, or fake support agents can trick users into opening unauthorized flows. Systems should:

- Direct users strictly to controlled application/IdP domains.
- Authenticate request origins and bind proofing sessions to valid transactions.
- Never rely on an **OTP sent to a potentially compromised channel** as complete proof of identity.
- Protect session tokens, prevent replay, and enforce timeouts and attempt limits.
- Maintain an official support channel to verify anomalous requests.

### 6.4. Account Linking Attacks

Attackers may enter a real person's email to attach their proofing outcome to an existing account. Therefore, link outcomes via **verified identity ID / worker ID and validated sources**, combined with ownership checks if needed. **Never auto-merge accounts solely on full name or email.**

### 6.5. Automated Attacks and Workflow Abuse

Bots may test many documents, IPs, sessions, or profiles to find weaknesses. Enforce risk-based rate limiting, anomalous pattern detection, resource-abuse protection, and review escalation. Balance this with accessibility for genuine users, avoiding permanent lockouts simply due to device glitches.

### 6.6. Insider Approval Abuse

An internal employee might intentionally skip checks or grant baseless approvals. Workflows require **Separation of Duties (SoD)**, reviewer access controls, immutable-as-feasible logs, and override monitoring.

## 7. Risk-Based Decisions and Exception Controls

Proofing policies can be tiered by intended access impact, fraud signals, evidence trustworthiness, and business context.

**Illustrative** matrix, not a formal IAL standard:

| Scenario | Expected Proofing Requirement | Post-Proofing |
|---|---|---|
| New employee joining internal portal with trusted HRIS and controlled identity handoff | Workflow matching low or medium risk policy | Set up MFA, grant baseline permissions |
| Contractor accessing sensitive customer data | Higher-assurance confirmation of sponsor, contract, evidence, and subject per policy | Data owner approval, time-bound access |
| Admin account recovery after lost authenticator | Re-verification via independent, strongly controlled workflow | Bind new authenticator, audit trail, review old sessions/credentials |
| HR record and ID document conflict | Ineligible for automatic approval | Route to authorized unit for review |
| User unable to perform biometrics | Use approved alternative option | Maintain commensurate controls, avoid unnecessary exclusion |

### 7.1. Manual Review Is Not a "Bypass Button"

Manual review workflows must record:

1. Reason for escalation and steps already executed.
2. Which evidence was verified and which could not be verified.
3. Decision, rationale, approver, and timestamp.
4. Any extra conditions or permission restrictions.
5. Feedback mechanism and how appeals or retries are handled.

Rejected users should have a **valid remediation workflow**, while systems protect data and avoid disclosing technical details that could aid fraud.

## 8. Connecting Remote Verification to Joiner–Mover–Leaver

### 8.1. Joiner: Proving the Right Person Before Account Activation

Suppose a new remote employee starts. **HRIS** has confirmed the contract, employee ID, and start date. Identity proofing verifies that **the person requesting account activation is indeed the person in that record**.

Recommended flow:

1. HRIS emits a Joiner event with employee ID, effective date, and valid status.
2. IAM creates a proofing request linked to the employee ID and controlled intake channel.
3. Registrant completes collection and verification of appropriate evidence.
4. Upon approval, IAM records **proofing status + method + timestamp + minimal evidence reference**.
5. IAM binds the outcome to the HRIS identity and creates/activates the IdP account at the right time.
6. User enrolls authenticators, completes MFA, and receives approved permissions.
7. IAM reconciles state on target apps and updates audit logs.

**Pre-provisioning** may create the account prior to the start date, yet business access should not open until both employment conditions and required proofing levels are satisfied.

### 8.2. Mover: Permission Changes May Require Step-Up

When an employee changes departments, IAM typically relies on HRIS events and approvals to **revoke old access and grant new access**. Not every transfer needs re-proofing.

However, if the user seeks **administrative privileges**, modifies critical identifying info, or moves to highly sensitive resources, the organization may require extra checks. Distinguish:

- **Step-up authentication:** requiring stronger login to prove the user controls the authenticator.
- **Re-proofing:** re-verifying the identity itself when initial trust is insufficient or impersonation is suspected.
- **Approval:** confirming business justification and new access as decided by the resource owner.

These three steps serve distinct purposes; one does not automatically replace the other two.

### 8.3. Leaver: Proofing Does Not Replace Deprovisioning

When HRIS confirms departure, IAM must lock login and revoke permissions per policy; **never wait for the user to perform identity verification** before revoking access.

In systems integrated with IdP, SSO, and SCIM, offboarding must also verify:

- Whether login at the IdP is disabled.
- Whether app sessions and refresh tokens are revoked within supported capabilities.
- Whether internal rights and local accounts are disabled.
- Whether API keys, SSH keys, admin rights, and exception permissions remain active.
- Whether target systems confirmed updates or reported errors.

Previously stored proofing results help disambiguate records and investigate fraud, yet **do not prove permissions were revoked**.

### 8.4. Non-Employee Subjects

Contractors or collaborators may be governed by contract systems or sponsors rather than HRIS. When remote-proofing them, verify **participant + source organization + sponsor/contract + access duration**. If a partner provides federated identity, understand the partner IdP's assurances; federated login does not guarantee initial proofing met the relying enterprise's requirements.

## 9. Linking With IdP, SSO, SCIM, and Authorization Policies

Remote proofing yields a **bounded trust outcome**; IAM must apply that outcome in the right place.

| Component | How Proofing Outcomes Are Used | What Must Not Be Assumed |
|---|---|---|
| **HRIS / authoritative source** | Ties outcome to the right worker/contract and effective date | Having an HR record means the acting user was verified |
| **Identity registry** | Stores verified status, ID, and supporting source | Tool scores or emails suffice as identity IDs |
| **IdP** | Permits authenticator enrollment, MFA activation, account state updates | Enabling MFA replaces personal identity evidence |
| **SSO / federation** | Transports login authentication results across trust relationships | SSO conveys full proofing provenance or permissions |
| **SCIM / API provisioning** | Creates, updates, or locks accounts once conditions pass | SCIM inspects documents or subjects itself |
| **RBAC / ABAC / IGA** | Uses verified status as one policy condition for granting access | Approved proofing means full permissions |
| **Audit / security monitoring** | Traces requests, outcomes, exceptions, and access changes | Storing raw photos/biometrics is mandatory for audits |

Policy decision pseudocode example:

```text
allow_create_active_account(subject) when
    hr_record.status == "ACTIVE"
    and proofing.subject_id == hr_record.worker_id
    and proofing.decision == "APPROVED"
    and proofing.assurance_meets(account_policy)
    and not subject.security_hold

allow_grant_sensitive_role(subject, role) when
    subject.account_status == "ACTIVE"
    and subject.proofing_assurance_meets(role.policy)
    and role.business_owner_approved
    and not conflicts_with_separation_of_duties(subject, role)
```

This is **illustrative** logic: organizations must define sources of truth for every attribute, expiration rules, and how to handle revoked proofing or later-discovered fraud.

## 10. Data Design and Processing States

A proofing workflow should have a **distinct request ID**, expiration, and traceable states. Illustrative states:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> IN_PROGRESS: Started via valid channel
    IN_PROGRESS --> PENDING_REVIEW: Insufficient evidence / review needed
    IN_PROGRESS --> APPROVED: Conditions met
    IN_PROGRESS --> REJECTED: Conditions failed
    IN_PROGRESS --> EXPIRED: Timed out
    PENDING_REVIEW --> APPROVED: Justified approval
    PENDING_REVIEW --> REJECTED: Rejected
    PENDING_REVIEW --> EXPIRED: Timed out
    APPROVED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

In real implementations, re-opened requests and post-audit revocations/edits must be modeled separately, without silently rewriting past decision histories without a trace.

Example of a **minimal business outcome** record using fake identifiers and containing no ID images or biometric data:

```json
{
  "proofing_request_id": "proof-2026-000318",
  "identity_reference": {
    "source": "HRIS",
    "worker_id": "W-08145"
  },
  "purpose": "REMOTE_JOINER_ENROLLMENT",
  "method": "DOCUMENT_AND_SUPERVISED_REVIEW",
  "status": "APPROVED",
  "assurance_policy": "JOINER_REMOTE_POLICY_V2",
  "decision_at": "2026-11-23T08:20:00Z",
  "reviewer_id": "reviewer-42",
  "evidence_references": [
    "evidence-ref-018"
  ],
  "expires_at": "2026-12-23T00:00:00Z"
}
```

Here, `expires_at` merely **illustrates an outcome expiration policy**, not that every proofing standard mandates that exact duration. Audit records must link to the **policy version** and actual workflow to explain why a decision was made.

### 10.1. Protecting the Flow and Data

- Authenticate and authorize proofing initiation actions; bind requests to an authoritative business identity.
- Limit session duration, using nonces/challenges or appropriate anti-replay mechanisms.
- Protect data in transit and at rest; encrypt and manage keys according to sensitivity.
- Separate raw data from business outcomes, passing only necessary attributes to IAM.
- Enforce least privilege for reviewers, admins, and integration services.
- Implement anomaly detection, retry limits, abuse locks, and support for legitimate users.
- Authenticate webhooks/callbacks from proofing vendors, verifying configured signatures or auth mechanisms, binding request IDs, and processing idempotently.

**An "APPROVED" callback from an unauthenticated URL is not valid proofing evidence.** IAM must verify that the outcome belongs to the exact transaction, right provider, and has not been misprocessed or replayed.

## 11. Privacy, Accessibility, and Exception Handling

Identity proofing may process **sensitive identifying information**. Document photos, facial data, videos, and contact info carry risk if leaked, misused, or retained too long.

Key principles:

1. **Purpose limitation:** collect only evidence required for the defined proofing policy.
2. **Data minimization:** never copy entire documents, videos, or biometric templates into the IdP and every app.
3. **Clear notice:** users must know what data is processed, by whom, why, and what support options exist.
4. **Retention limits:** set storage/deletion policies for raw data, metadata, and audits aligned with legal, contractual, and incident-investigation needs; do not retain forever by default.
5. **Biometric data protection:** deploy only with valid basis and protections; govern processors, access controls, and deletion requests.
6. **Prevent bias and exclusion:** monitor error rates across usage conditions such as devices, lighting, images, or user demographics per permitted evaluation requirements.
7. **Support alternative methods:** users with disabilities, lacking proper cameras, or unable to complete biometric steps need controlled support workflows.
8. **Appeals and corrections:** when legitimate users are falsely rejected or HR data is wrong, authorized staff must have a resolution process.

There is no **universal rule** for required document types, retention durations, or biometric conditions. Implementations must follow laws and contracts in the active operating jurisdictions.

## 12. Service Accounts and Limits of Proofing Applicability

**Remote verification of real humans** primarily applies to human identities. For **service accounts, bots, CI/CD runners, or workload identities**, assurance questions shift:

- Who is the **business/technical owner** of the workload?
- Which software component is requesting an identity and in which environment does it run?
- How can creation provenance be verified—such as platform identity, workload attestation, or approved records?
- How are credentials issued under least privilege, time-bound, and rotated?
- When the owner changes roles, leaves, or the workload is retired, how are access rights reviewed and revoked?

Never mechanically require photo IDs or facial recognition for machine identities. For service accounts, verify **workload provenance and creation authority, bind an owner, and control credentials and permission lifecycles**.

HRIS can emit Mover/Leaver events for a service account owner, prompting IAM to trigger review or ownership transfer; it does not prove the service itself stopped running.

## 13. Practical Scenario: Remotely Onboarding an Employee

Suppose **Lan** signs a remote work contract in Data Analytics. HRIS records employee ID `W-08145`, start date 01/12, and a valid manager.

**Phase 1 — Preparation:** IAM creates a proofing request for `W-08145`, sending instructions via a controlled recruiting channel. Lan is informed about required data types and the support channel if personal devices cannot complete the process.

**Phase 2 — Evidence checks:** Lan submits evidence per policy. The system validates evidence validity and verifies the requester matches the evidence. One field conflicts with HRIS, routing the flow to `MANUAL_REVIEW` without granting business data permissions yet.

**Phase 3 — Exception resolution:** Authorized staff determine HRIS used a different name spelling while sufficient independent basis proves it is the same person. The reviewer logs the reason, result, and policy version. Had grounds been insufficient, Lan would provide supplemental evidence or use an alternative verification channel.

**Phase 4 — Activation:** Once proofing is `APPROVED` and the contract effective date arrives, IAM links the identity to the HR record, enabling authenticator and MFA enrollment at the IdP. Summary report read access is granted per role; reading sensitive PII still requires separate approval.

**Phase 5 — Role change:** Months later, Lan moves to Finance. HRIS emits Mover; IAM revokes old team access and applies approvals for new rights. If the new duties demand higher identity assurance, the organization evaluates whether re-proofing or step-up authentication is required.

**Phase 6 — Departure:** HRIS emits Leaver. IAM disables login, revokes sessions and app permissions, and verifies actual target state. Lan's past proofing success **does not allow keeping permissions after the work relationship ends**.

## 14. Auditing and Quality Metrics

Proofing must both support **decision auditing** and avoid turning the audit store into an unnecessary vault of sensitive data.

| Metric / Check | Meaning | What to Watch |
|---|---|---|
| **Completion rate** | Rate of requests finishing successfully | Separate technical errors, user drop-offs, and rejections |
| **Manual review rate** | Rate routed to human reviewers | May reflect poor source data or unreasonable check thresholds |
| **False accept / false reject** | Errors in wrongly accepting or rejecting | Evaluate using valid methodologies and reliable ground-truth data |
| **Fraud signal rate** | Rate of requests showing fraud indicators | Never use a single signal to conclude fraud occurred |
| **Time to decision** | Time from request creation to decision | Monitor distribution and stuck cases |
| **Exception closure time** | Time to resolve cases lacking sufficient evidence | Requires clear owners and deadlines |
| **Account-linking discrepancy** | Proofing outcome mismatches HRIS/IAM subject | Block activation and check duplicate identities |
| **Provisioning after approval** | Accounts and permissions created only after prerequisites pass | Detect provisioning flows bypassing proofing |
| **Evidence retention compliance** | Raw data deleted per policy | Avoid over-retention and uncontrolled data replication |

Audit records should include `request_id`, `subject_reference`, `method`, `policy_version`, `decision`, `decision_at`, `reviewer_id` (if any), `exception_reason`, `downstream_action_id`, and reconciliation status. Store **evidence references** rather than copying sensitive documents into logs.

### 14.1. Test Cases Before Deployment

| Test Case | Expected Outcome |
|---|---|
| Valid evidence, details match record and policy | Can approve and link to the exact identity ID |
| Clear photo without ability to verify source/subject | Do not conclude sufficient trust automatically |
| Expired, missing, or conflicting documents | Reject or route to appropriate exception workflow |
| Replayed photo/video or suspected deepfake | Reject/route to review per policy and log trail |
| Two HR records share the same display email | Do not auto-merge identities |
| Approved callback replayed | Idempotent processing; do not create duplicate accounts or grants |
| Callback from unauthenticated source | Reject and alert |
| Approved outcome yet contract not yet effective | Do not grant business access yet |
| User fails to complete camera check | Provide support or alternative channel per policy |
| Manual review unresolved | Do not treat as approved |
| Leaver effective | Revoke permissions regardless of proofing history |
| Fraud discovered after earlier approval | Lock/review identity and access, preserve appropriate evidence |

## 15. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "An uploaded ID document means identity is verified" | Evidence must be validated and the right requester bound to it |
| "OCR read accurately so the document is real" | OCR only extracts text data |
| "Liveness passed so the person is definitely the right identity" | PAD only checks presentation behavior, not the full proofing workflow |
| "MFA or SSO guarantees identity was verified" | Authenticators/SSO concern login; initial identity provenance is a separate layer |
| "Proofing approved means grant admin access immediately" | Permissions still require approvals, RBAC/ABAC, and SoD checks |
| "Keeping more video makes auditing easier" | Retain sufficient evidence while minimizing raw data per policy |
| "No good camera means cannot join IAM" | Controlled support and exception channels must exist |
| "Leaver requires re-proofing before locking" | Offboarding relies on authoritative events and revocation policies |
| "A vendor result cannot be spoofed" | Callbacks must be authenticated, bound to requests, and replay-protected |

## 16. Key Implementation Principles to Remember

**Remote verification establishes trust in a claimed identity at enrollment or risk events**, serving as an input to the IAM lifecycle. To operate effectively:

1. **Set risk-based policy:** define required proofing levels based on purpose, subject, and intended permissions.
2. **Separate three core stages:** identity resolution, evidence validation, and identity verification; never replace one another with a single tool score.
3. **Cross-check multiple sources legitimately:** documents, issuers, HR records, and participant signals must be assessed for trust and mutual independence.
4. **Prevent spoofing and channel hijacking:** protect sessions, callbacks, transport, account linking, and presentation-attack/deepfake detection.
5. **Bind outcomes to the right identity:** use stable IDs from authoritative sources and controlled linking mechanisms.
6. **Orchestrate by JML:** Joiner verifies before activation; Mover adds checks only when needed; Leaver revokes access on events and verifies outcomes.
7. **Post-verification controls:** IdP, MFA, SSO/federation, SCIM, RBAC/ABAC, and access approvals must enforce policy properly.
8. **Protect data and users:** purpose limitation, data minimization, retention schedules, alternative methods, and false-rejection handling.
9. **Record auditable decisions:** trace methods, policies, reviewers, exceptions, and subsequent provisioning actions.

A trustworthy proofing result is the prerequisite for creating the **right identity**; only when combined with approvals, authorization, reviews, and revocation across the full lifecycle does an organization truly reduce fake accounts and **residual access**.
