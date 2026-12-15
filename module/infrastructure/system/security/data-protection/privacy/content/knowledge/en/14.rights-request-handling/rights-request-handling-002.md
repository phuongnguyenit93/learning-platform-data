# Requester Identity Verification

Within the **Request Intake and Handling** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, requester identity verification is a critical control point: organizations must help data subjects exercise their rights while **never disclosing, modifying, deleting, or transferring an individual’s personal data merely because a requester knows a name, email address, or a few details about that person**.

For example, a learning platform receives an email: “I’ve lost access to my account—please send me this account’s learning history and grades.” Sending the data immediately to the sender’s address risks exposing information to an impostor. Yet demanding ID photos, selfies, and home addresses from everyone just to ask how the platform uses data creates **disproportionate new data collection**. Both extremes are problematic.

The solution is **risk-based, purpose-bound, targeted, scoped, and verifiable verification**. The system must determine who the requester is, what they are authorized to request, how trustworthy the current channel is, what consequences the proposed response or action carries, and what level of additional evidence is actually warranted.

This lesson connects verification to the entire personal data lifecycle of **SECURITY_DATA_PROTECTION_PRIVACY**: purpose specification, data minimization, transparent notice, choice/consent, data subject rights, sharing, retention, deletion, and privacy impact assessment under **Privacy by Design**.

> **Practical Principle:** Verify enough to avoid responding to the wrong person, without collecting more evidence than necessary. Verifying **identity** and verifying **authority** are two separate steps. Verification steps, deadlines, exceptions, and requests for additional information must comply with applicable law and approved procedures; no single verification method fits every request.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the role of identity verification in handling data subject rights requests.
2. Distinguish **identification**, **authentication**, **identity verification**, and **authority verification (authorization)**.
3. Select a verification level proportionate to request type, data sensitivity, impersonation risk, and existing assurance.
4. Understand why **email addresses, phone numbers, student IDs, documents, and login sessions** each have limitations in proving the right person.
5. Design workflows for logged-in users, users who lost access, non-account individuals, representatives, children, and scenarios showing fraud indicators.
6. Apply minimization principles to **collecting, using, retaining, and deleting verification evidence**.
7. Control delivery channels and post-verification permission changes to avoid misdelivery or out-of-scope evidence reuse.
8. Model state transitions, decision tables, minimal audit logs, exception handling, and test cases.
9. Distinguish reasonable requests for additional verification from erecting unnecessary barriers against individual rights.

## 2. Why Identity Verification Is a Mandatory Consideration

A data request can lead to many actions: explaining processing practices, exporting personal data, correcting details, deleting records, restricting processing, changing preferences, or transferring data to a new address. Each action carries **different consequences**.

### 2.1. Two Opposing Risks

**Insufficient verification risks:**

- An impostor knowing an email and student ID requests the entire grade history.
- Another family member using a shared device claims to be the account owner.
- An attacker who compromised a mailbox asks to change the destination address for a data export.
- Support staff confuse two individuals with the same full name.
- Someone authorized to view Class A progress requests Class B data.
- A profile with multiple accounts sharing an email gets wrongly merged, leading to misdelivery.

**Excessive verification risks:**

- Demanding government ID photos for a general policy question.
- Requiring home address, ID number, and facial photo just to opt out of a marketing newsletter inside an already trusted login session.
- Keeping ID document copies indefinitely after the purpose has ended.
- Forcing users to install an app or use a device they cannot access.
- Using complex verification hurdles to covertly obstruct access or deletion requests.

The goal is not **maximum possible verification**, but **achieving sufficient assurance for the intended action with minimal data and minimal reasonable friction**.

### 2.2. Verification Protects Both Rights and Security

Returning data to the wrong person leaks personal data, harming **confidentiality**. Altering or deleting data on an impostor’s request undermines **integrity** and recoverability. Making verification overly burdensome prevents users from exercising rights, harming **accessibility and control**.

Therefore, verification must be designed as an integral step of privacy and security workflows, not merely a document upload screen.

## 3. Four Concepts to Distinguish

| Concept | Question | Example | What Remains Unproven |
| --- | --- | --- | --- |
| **Identification** | Which person or account does the request concern? | Sender provides a student ID and email address. | Does not prove they are actually the data subject. |
| **Authentication** | Has the actor proven control over a credential or valid session? | Signing in with a password and a second factor. | Does not prove rights over other accounts or unrelated datasets. |
| **Identity verification** | Is there reliable evidence linking the requester to the relevant data subject? | Verification via a checked session combined with trusted attributes. | Does not necessarily prove authority to act for someone else. |
| **Authority verification (authorization)** | What is the identified/authenticated person permitted to request and within what scope? | A parent or authorized agent with validly verified standing. | Does not mean access to every dataset or every purpose. |

An authenticated login session can be **strong evidence in some scenarios**, yet insufficient on its own for every sensitive action; account takeover signals, contact detail changes, login recency, and risk level must be considered.

A photo of an ID document also **does not by itself prove** that an email sender is the data subject or holds authority to act on the subject’s behalf. Verifying document authenticity, linkage to the actor, and necessity of collection are distinct questions.

### 3.1. Distinguishing Person, Account, and Dataset

These three entities may not align one-to-one:

- **Person:** the individual to whom data relates.
- **Account:** login credentials and profile within a product.
- **Dataset:** data across multiple sources, systems, and purposes linkable to an individual.

One person may hold two accounts, an account may be administered by a representative, and a dataset may contain information about multiple people. **Never merge records based solely on matching names or emails**, and never export an entire group dataset when the requester only holds authority over their own records.

## 4. Scoped Request Triage Before Choosing Verification

Not every interaction with a privacy center requires verifying personal identity.

### 4.1. Grouping Requests

| Request Category | Example | Verification Direction |
| --- | --- | --- |
| **Public information inquiry** | “How long do you keep logs?” | Usually answerable from verified public content without collecting ID documents. |
| **General processing inquiry** | “Do you use study data for ad personalization?” | Answer with actual policy without disclosing specific records; verify only if providing person-linked data. |
| **Viewing basic account info** | “Which email is saved on my account?” | Can leverage a trusted login session while checking risk and scope. |
| **Exporting detailed personal records** | “Send all progress, grades, and support history.” | Requires proportionate assurance and a secure delivery channel; review if sensitive data or fraud indicators exist. |
| **Data rectification** | “Fix an inaccurate completion grade.” | Verify the right person and business evidence for the item to be corrected. |
| **Deleting or altering hard-to-recover data** | “Delete my entire profile and certificates.” | Assess authority and impact; may require appropriate step-up confirmation. |
| **Changing data delivery destination** | “Send the export to a new email.” | Assess redirection risk; do not trust a new address just because it appears in the request email. |
| **Request on behalf of another** | “I am a guardian—send the child’s history.” | Verify both sender identity and legal representation grounds within scope. |

This is a **technical orientation table**, not a claim of mandatory verification tiers across all jurisdictions. Organizations need assessed rules that remain flexible when other evidence provides sufficient reliability.

### 4.2. Do Not Over-Verify Just to Answer General Questions

If a question can be answered using verified privacy notices and public documentation, do not require login or ID uploads. Distinguish **helping someone read public info** from **disclosing an account’s personal data**.

### 4.3. Handling Ambiguous Requests

A message like “Tell me what information you have about me” may be a **personal data access request**. Do not auto-reply with a generic link and close the case when the text indicates the user wants specific personal data. A concise clarification question may be asked, but clarification must never be used to intentionally delay rights fulfillment.

## 5. Risk-Based Verification

Verification strength should consider the **consequences of responding to the wrong person**, data sensitivity, reliability of existing evidence, and anomaly signals.

### 5.1. Risk Factors

1. **Data category:** basic learning progress, private support details, children’s data, health data, or sensitive data under applicable law.
2. **Volume and linkability:** a single field vs. years of records including inferred and third-party data.
3. **Requested action:** viewing, exporting, correcting, deleting, changing contact endpoints, transferring to a new recipient.
4. **Reversibility:** an easily reversible edit vs. actions affecting certificates, entitlements, or unrecoverable history.
5. **Channel and context:** active login session, unverified email, phone call, recently recovered account, or anomalous device.
6. **History and consistency:** does the requested data match the profile, was email or password recently reset?
7. **Representation and permission scope:** acting for another person, whether power of attorney is valid at the relevant time and activity.
8. **Accessibility:** user lost access, has no phone, old device broke, or requires an alternative verification path.

### 5.2. Illustrative Assurance Matrix

| Scenario | Disclosure / Action Risk | Reference Handling Direction |
| --- | --- | --- |
| Asking for public privacy notice | Low | No identity proof required if no specific personal data is needed. |
| Viewing account data in a valid session | Depends on data and context | Can use existing auth combined with permission-scope checks. |
| Downloading full learning history export | Higher due to volume and reuse potential | Check session state, delivery channel, takeover risk; step-up confirmation may apply. |
| Changing export email after losing account | High due to destination change | Requires controlled recovery and independent verification. |
| Another person requesting a child’s data | Additional authority risk | Verify representative and permission scope per law and context. |
| Requesting deletion of certificates and hard-to-recover data | High integrity impact | Verify identity, authority, retention obligations, and appropriate impact confirmation. |
| Indicators of fraud or anomalous account control | High / uncertain | Hold destructive or disclosure actions, escalate for security review; do not blanket-deny all rights. |

Do not treat matrix tiers as universal legal thresholds. **“High” does not mean always demanding an ID card scan**; step-up authentication, existing trusted channels, recovery flows, or other suitable evidence can be used.

### 5.3. Rule: “No Personal Data Disclosed, No Excessive Verification”

If the next step only provides public documentation, personal verification can be skipped. If the next step exports person-linked data, assurance must be established **before disclosure**, never relying on hope that an email sender is the right person.

## 6. Verification Methods and Evidence

No method is perfect. Each proves something specific and carries limits; combine them situationally.

### 6.1. Authenticated Login Session

Strengths:

- Leverages existing account identity mechanisms without collecting extra documents in many cases.
- Links requests cleanly to internal identifiers, activities, and specific permissions.
- Supports re-authentication or step-up checks for sensitive actions.

Limitations:

- Accounts can be compromised or shared.
- Stale sessions are untrustworthy if authentication factors were recently changed.
- An admin-provisioned account does not mean the user signing in is the subject of all data.
- Logging into one account grants no authority over another account.

**Good practice:** use existing authentication when proportionate; require re-authentication only when risk or conditions justify it, and always enforce **resource-level authorization**.

### 6.2. Email Verification

A link or code sent to a verified email address helps confirm **the actor controls that mailbox at the moment of verification**.

However, email alone does not prove:

- The mailbox controller is the data subject.
- The mailbox has not been compromised or set to auto-forward.
- The email address is not shared.
- The sender has rights to all data associated with that address.
- A newly self-declared email address is a safe channel for receiving sensitive data.

Never send a **full export** directly by email simply because the sender typed a matching address in a form. Checking and selecting the delivery channel must remain a separate control.

### 6.3. Phone or SMS Verification

Control over a phone number can be one signal, but risks include **SIM swapping, shared numbers, recycled numbers, lost devices**, and users unable to receive SMS. It is not a universal default for everyone.

### 6.4. Additional Authentication Factors

Multi-factor authentication (MFA) or re-authentication can increase assurance in some scenarios. However:

- Do not rely on a factor the organization never verified or that an attacker just replaced to immediately grant a data export.
- Provide recovery paths when users lose devices.
- Never ask users to read OTP codes or passwords to support agents.
- Enforce proper session lifetime, expiration, and replay protection.

### 6.5. Documents or Legal Evidence

Sometimes identity documents or authority records are needed depending on law, contracts, and risk. When used:

1. Record **why lighter evidence was insufficient**.
2. Request only necessary fields/elements, allowing redaction of unrelated details where appropriate.
3. Use a secure submission channel with restricted access.
4. Do not assume a document photo proves the email sender is the person pictured.
5. Avoid introducing new biometric recognition tools without assessing purpose, legal basis, impact, and less intrusive options.
6. Enforce a deletion or retention schedule once the purpose and related obligations end.

A blanket rule to “upload both sides of a government ID for everyone” can be **disproportionate**, especially for general inquiries or sufficiently authenticated accounts.

### 6.6. Knowledge-Based Questions

Asking date of birth, school name, phone number, or courses taken is **unreliable in many contexts** because such facts may be public, leaked, or known to acquaintances. Asking detailed study history can also increase data exposure and frustrate legitimate users.

Avoid relying on easily guessable questions as **sole proof** for sensitive actions; evaluate modern, less intrusive authentication options.

## 7. Verifying Authority When Acting on Behalf of Another

**Valid identity does not automatically create valid authority.** This mistake is especially dangerous for requests from parents, guardians, authorized agents, class managers, or employers.

### 7.1. Mandatory Questions to Ask

- Who is the actual sender?
- On behalf of **which data subject** are they acting?
- What **relationship or legal authority document** are they relying on, and is it recognized in this context?
- Does the authority cover **the specific request type**: access, rectification, erasure, sharing, or receiving copies?
- Is the authority still valid at the time of processing?
- Are there limits by **data category, course, timeframe, or system**?
- Is there any conflict of interest or sign the request harms the data subject?
- Must the data subject be contacted or consulted under applicable law/context?

### 7.2. Parents and Guardians

A parent may hold representative rights depending on applicable law and circumstances. However:

- Having paid tuition does not by itself prove entitlement to view all of a child’s personal data.
- Knowing a learner’s email and password is not proof of legal authority.
- Age, capacity, data type, and the child’s best interests can affect representation scope.
- Counseling notes or sensitive information require careful review.
- Do not hardcode one universal age threshold across all countries.

Design must separate **verifying the sender’s identity** from **verifying representative authority**, while offering clear explanations and supportive channels.

### 7.3. Authorized Agents

A power of attorney or authorization must be checked for authenticity, scope, and validity. For example, someone authorized to **request a certificate copy** does not automatically have authority to delete the profile, change the email, or transfer data to an ad partner.

Do not store authorization documents beyond need; protect evidence and track revocation or changes in authority.

### 7.4. Administrators and Internal Staff

Support staff authorized to view part of an account for troubleshooting are not thereby **authorized to initiate every deletion or export on a user’s behalf**. Likewise, an instructor allowed to view grades for their own class cannot arbitrarily export data from another class.

Systems must distinguish:

- Case-handling permission.
- Permission to view required source data.
- Permission to approve sensitive actions.
- Permission to execute data operations.
- Permission to receive output after completion.

## 8. Special Contact-Channel Scenarios

### 8.1. Users Who Lost Account Access

Losing access is neither proof the sender lacks rights nor a reason to **skip verification**.

Handling approach:

1. Identify the requested account using minimal information.
2. Use an approved recovery flow, checking for recent email/device changes.
3. Avoid prematurely confirming whether a specific individual holds an account or sensitive records in restricted contexts.
4. Provide alternatives for users who lost a device or no longer use an old phone number.
5. Once sufficient assurance is achieved, separate account recovery from scoped rights execution.
6. Select a secure delivery channel; never assume a newly supplied email is automatically trusted.

### 8.2. Users Who Never Had an Account

An individual can be a data subject without creating an account: partner-school rosters, event forms, vendor lists, or support tickets may hold their data.

Never reply “you have no account so you have no rights.” Identify data categories, sources, responsible entity, and **appropriate verification for non-account data**, avoiding creating a new profile just to look them up.

### 8.3. Deactivated or Deleted Accounts

Data may still exist in transaction records, reports, backups, or valid retention workflows. Evaluate requests based on **data actually still processed**, not merely login account status.

If insufficient information remains to reliably identify the person, handle according to applicable rules and practical limits; do not guess or over-collect additional data.

### 8.4. Shared or Organization-Provisioned Accounts

Do not return data belonging to everyone using a shared account when only one individual verified. Determine relationships between individuals, identifiers, and datasets; if safe separation is impossible, escalate for specialist review and explain appropriately.

### 8.5. Users with Accessibility Needs

People unable to use SMS, visually impaired users, individuals without smartphones, or users in low-connectivity regions need **reasonable alternative verification options**. A mechanism that is secure yet usable by only one group creates unnecessary barriers to rights.

### 8.6. Requests Showing Impersonation or Social Engineering Indicators

For example, an email impersonating a school director demands a full profile export under an urgent deadline while bypassing standard procedures.

Hold sensitive actions when grounds are insufficient, verify via an independent channel, and notify relevant teams per procedure. Do not disclose data while “checking back” over the suspicious address itself. At the same time, avoid treating every unusual request as proven fraud.

## 9. Verification Workflow Inside Request Handling

A clear workflow prevents staff from inventing ad-hoc conditions per case.

### Step 1 — Log and Triage the Request

Assign a case ID, intake channel, and potentially implicated rights. Read the content to distinguish public inquiries, personal data, exports, corrections, deletions, or third-party representation.

Do not collect ID document copies by default at initial intake.

### Step 2 — Identify Data and Potential Actions

Locate data categories, source systems, recipients, and impact level. Assess disclosure risk, tampering risk, reversibility, and authority context.

### Step 3 — Check Existing Assurance

Does the user have a trusted login session, an established strong auth method, or another suitable channel? Are there anomaly indicators? **Use existing evidence when sufficient**, avoiding redundant questions.

### Step 4 — Determine Whether Extra Steps Are Needed

If unaddressed risks remain, choose the **least intrusive method capable of providing appropriate assurance**. Clearly explain why extra verification is needed, the submission channel, how it will be used, and alternative options.

### Step 5 — Verify Authority and Scope

If acting on behalf of someone else, verify relationship, proof, validity, and limits; never conflate account management permission with entitlement to receive personal data.

### Step 6 — Record Outcome and Decision Under Control

Record verification status, assurance level, method, evidence reference, and reviewer if required. Never store auth secrets, OTPs, passwords, or full ID photos in broad logs.

### Step 7 — Generate Scoped Response or Data Action

Even after verification passes, systems must check **resource-level permissions**, third-party data, retention obligations, and applicable rights exceptions. Identity verification never replaces rights-scope assessment.

### Step 8 — Confirm Destination, Deliver, and Close

Before exporting data or performing irreversible changes, confirm the exact recipient, secure channel, access expiry, and safeguard checks. Close the request once actual results are verified; retain minimal evidence and delete verification artifacts on schedule.

~~~mermaid
flowchart TD
    A["Receive rights request"] --> B["Classify: general info or personal data?"]
    B --> C{"Discloses or alters personal data?"}
    C -->|"No"| D["Return verified public information"]
    C -->|"Yes"| E["Assess risk and existing evidence"]
    E --> F{"Sufficient identity assurance?"}
    F -->|"Not yet"| G["Request proportionate extra verification"]
    G --> H{"Verification succeeded?"}
    H -->|"No / unclear"| I["Hold sensitive action; clarify or escalate"]
    I --> E
    H -->|"Yes"| J["Check authority and scope"]
    F -->|"Yes"| J
    J --> K{"Authorized for this action?"}
    K -->|"Not yet"| I
    K -->|"Yes"| L["Assess rights, exceptions, and third-party data"]
    L --> M["Produce scoped output and check delivery channel"]
    M --> N["Respond / execute / verify outcome"]
    N --> O["Store minimal evidence, close, and monitor"]
~~~

This diagram is an operational framework. Decisions on rights, exceptions, deadlines, clarification rules, and handling unverified cases must follow applicable regulations rather than being inferred purely from technical branches.

## 10. Minimal Verification Under Privacy by Design

Verification workflows create **new personal data**: session logs, contact details, answers, authority proofs, timestamps, and staff decisions. All of these require defined purposes and retention schedules.

### 10.1. Collect Proportionately

Prioritize:

- Authenticated login sessions where appropriate.
- Existing internal identifiers instead of collecting new ID numbers.
- Re-authentication using registered methods if risk warrants.
- Verifying authority via inspectable mechanisms without archiving whole dossiers.
- Requesting extra evidence only after documenting why lighter methods were insufficient.

**Never ask users to email ID scans to individual staff mailboxes**, scattering documents across laptops and inboxes.

### 10.2. Redact Unnecessary Fields

If a document must be collected, consider letting the sender **mask attributes not serving verification** where appropriate, or provide ways to confirm authority without storing the full document. Define which fields actually matter and how checks avoid purpose creep.

### 10.3. Restrict Access

Only case handlers and necessary specialists should access evidence. Verification files must never appear in shared tickets, chat alerts, public attachments, or broad system logs.

### 10.4. Limit Retention Periods

Verification evidence may need some retention for accountability or dispute resolution under applicable obligations. Distinguish among:

- **Verification outcome:** which method verified identity and when.
- **Raw evidence:** document photos, certificates, attachments.
- **Access and decision logs:** who reviewed and approved.

Do not assume every component requires the same retention period. Retain **minimal references or assessment outcomes** instead of raw evidence whenever sufficient for purpose and obligations.

### 10.5. Delete and Check Copies

Once retention purposes/conditions expire, inspect intake portals, tickets, file stores, anti-fraud systems, backups, and exports. Deleting an attachment from a UI does not prove it was cleared across all connected systems.

## 11. Case Data Model and Verification Statuses

Internal systems can use metadata to represent verification outcomes without over-storing raw data.

~~~yaml
rights_request:
  request_id: DSR-2026-002
  received_at: "2026-11-30T02:00:00Z"
  channel: authenticated_privacy_portal
  request_category: data_access
  subject_reference: learner_742
  requester_reference: learner_742
  requester_capacity: self
  scope:
    data_categories:
      - learning_progress
      - account_information
    requested_action: view_or_export_in_approved_scope
  identity_assurance:
    policy_reference: approved_verification_policy
    existing_session_checked: true
    risk_level: requires_assessment
    status: pending
    method: not_yet_selected
    evidence_reference: null
  authority:
    needed: false
    reviewed_at: null
  case_management:
    applicable_rights_review: required
    safe_delivery_channel: not_yet_approved
    assigned_owner: assigned_rights_case_owner
    retention_schedule_ref: approved_rights_case_schedule
~~~

This sample illustrates operational metadata; it **neither represents a completed real case nor a default legal standard**. A `pending` status must not transition to “verified” merely because `existing_session_checked = true`. Approved rules for the specific action and risk level must be applied.

### 11.1. Statuses Worth Distinguishing

| Status | Meaning | Expected System Behavior |
| --- | --- | --- |
| **NotRequired** | No personal verification needed for content to be provided. | Return public information per appropriate policy. |
| **NotStarted** | Required verification step has not begun. | Do not export, edit, or delete sensitive data. |
| **PendingEvidence** | Reasonable evidence has been requested. | Display secure instructions and appropriate alternatives. |
| **InReview** | Evidence received, awaiting review. | Restrict viewers; avoid logging sensitive values. |
| **VerifiedForScope** | Sufficient assurance for the defined scope/action. | Still verify authority, rights, and delivery channel. |
| **Insufficient** | Inadequate basis for the requested action. | Explain next steps per workflow and applicable law. |
| **Escalated** | Conflict, suspected fraud, or edge case. | Route to specialists while upholding security and rights principles. |
| **Expired/RecheckNeeded** | Evidence or session is no longer valid for a new action. | Re-evaluate assurance rather than reusing old status indefinitely. |

**VerifiedForScope** is not a “permanently verified for all data” flag. Someone verified to view basic profile details may not yet qualify to change a sensitive export destination or delete certificates.

### 11.2. Data Fields Not to Log

- Passwords and OTP codes read aloud to support.
- Full ID document scans in unrestricted logs.
- Session tokens, auth cookies, or security keys.
- Cleartext security-question answers absent genuine need and safeguards.
- Full contents of data exports inside verification logs.
- Unnecessary third-party details.

## 12. Pre-Processing Control Pseudocode

~~~text
function handleRightsRequest(request):
    rightsRules = loadApplicableRules(request)
    category = classifyRequest(request)

    if category.isPublicInformationOnly:
        return provideVerifiedPublicInformation()

    risk = assessDisclosureAndActionRisk(request, rightsRules)
    existingAssurance = getTrustedExistingAssurance(request.requester)

    if not enoughForScope(existingAssurance, risk, request.action):
        method = chooseProportionateVerificationMethod(request, risk)
        verification = performVerification(method, request)
        if not verification.sufficient:
            return holdSensitiveActionAndOfferNextStep()

    authority = assessRequesterAuthority(
        request.requester,
        request.dataSubject,
        request.action,
        request.scope
    )
    if not authority.sufficient:
        return holdSensitiveActionAndEscalateIfNeeded()

    permitted = evaluateRightAndApplicableExceptions(request, rightsRules)
    if not permitted:
        return respondUnderApprovedRulesWithoutOverDisclosure()

    records = queryOnlyAuthorizedData(request.dataSubject, request.scope)
    sanitized = protectThirdPartyDataAndApplyRules(records, rightsRules)

    destination = verifySafeDeliveryDestination(request, risk)
    if not destination.approved:
        return holdDeliveryAndResolveDestination()

    deliverOrExecuteSafely(sanitized, destination)
    recordMinimalAuditAndRetentionMetadata(request)
    return confirmActualOutcome()
~~~

This pseudocode shows **control ordering**, not a complete legal decision engine. Being “verified” never replaces evaluating rights scope or exceptions. Clients must never be allowed to pass `isVerified = true` and rely on it as proof of access.

### 12.1. Binding Verification Outcomes to Scope

A verification decision should be bound to:

- **Subject** and **actor** identifiers.
- Evaluated action type and data categories.
- Timestamp and appropriate assurance level.
- Verification session/channel or trusted reference.
- Authority check result (if applicable).
- Result validity window or recheck conditions.
- Decision and rationale sufficient for audit.

Never issue an unbounded “verified token” valid across all organizational datasets.

## 13. Post-Verification Data Delivery: Misdisclosure Can Still Happen

Requester verification and **data handoff** must be linked yet designed as distinct controls.

### 13.1. Example: Sending to a New Email

A user verified via their account asks to send a progress export to a newly entered email address. This is a **destination change**. Evaluate:

- Does the new email genuinely belong within the request scope and valid recipient?
- Is there risk of a typo or attacker tampering?
- Is safer in-portal delivery available?
- Is a separate destination confirmation step needed based on risk?
- If the export contains third-party data, which parts must be protected?

Even an **address already on file** may have been recently altered or shared; do not treat it as unconditionally safe.

### 13.2. Exports, Links, and Access Expiry

Consider:

- Delivery via a session-checked authenticated portal.
- Time- and download-count-limited links when appropriate.
- Recipient- and scope-bound access checks.
- Risk-proportionate encryption or content protection.
- Out-of-band readiness notices without putting sensitive data directly inside notifications.
- Limiting working copies and cleaning up after delivery.

**Tokenized links** are not automatically safe if tokens are logged in URLs, misdelivered, kept too long, or freely forwarded. Test the entire delivery pipeline.

### 13.3. Deletion and Modification Actions

If an action is not easily reversible, check the right subject, authority, data scope, valid retention obligations, dependencies, and impact confirmation. Passing identity verification **is not enough** to delete every asset by assumption.

## 14. Handling Exceptions and Unverifiable Requests

### 14.1. Insufficient Evidence

When verification is insufficient for a request that would disclose data, withhold sensitive actions. Explain in the reply:

- Why an extra risk-proportionate step is needed.
- Which verification methods or alternative channels are available.
- Which data cannot yet be disclosed and which rights can still proceed.
- How the requester can get assistance or lodge a complaint under rules.
- Deadlines and how unverified cases are handled under applicable law.

Do not permanently reject and close a file immediately just because a user lacks a smartphone or the initially requested document.

### 14.2. Conflicting Evidence

For example, email matches while account name differs, or a sender presents evidence for one person while requesting another’s data. Escalate to specialist review, check trusted sources, and prevent automated profile merging.

Never “test” callers by reading out partial sensitive data and asking “Is this yours?”—doing so can already constitute **unauthorized disclosure**.

### 14.3. Deadlines and Verification

Response deadlines, clarification windows, extensions, and refusal grounds under specific conditions must be determined under applicable law. **Do not set one universal legal deadline everywhere**, and do not assume requesting extra documents automatically stops the clock.

Systems should separately log timestamps for receipt, extra-info request, evidence receipt, verification completion, approval, and final response.

### 14.4. Technical Outages

If an authentication service is down, never default requests to verified. Hold cases in a protective waiting state, communicate appropriately, and use approved fallback workflows.

Avoid deleting or locking data on a request that could not be verified due to service outages.

## 15. Verification Logs and Evidence

For accountability and error control, record **enough to see how decisions were made**, without turning logs into duplicates of sensitive data.

### 15.1. What Should Be Logged?

| Information | Purpose |
| --- | --- |
| Request ID and right category | Link decisions to the right case. |
| Intake channel and timestamp | Trace processing milestones. |
| Subject/action scope | Know what verification authorized. |
| Risk/assurance level and policy ref | Explain why the method was chosen. |
| Verification method category | Audit consistency without keeping raw secrets. |
| Outcome and timestamp | Track completed steps. |
| Representative authority result | Prevent out-of-scope use of permissions. |
| Approver/mechanism and exceptions | Accountability. |
| Delivery channel and actual outcome | Ensure responses reached the right destination. |
| Record/evidence retention schedule | Enforce proper retention and deletion. |

### 15.2. Do Not Retain Data Indefinitely “Just to Prove It”

To record that “a document was checked,” evaluate whether **document type, check result, and reference ID** suffice. Do not retain ID scans, biometrics, detailed IPs, or call recordings indefinitely by default without valid grounds, conditions, and controls.

Rights-request logs can reveal who requested deletion, who had health issues, or who had disputes with the organization; **they are also personal data requiring protection**.

## 16. Illustrative Learning-Platform Scenarios

### Scenario A — Public Information Inquiry

An unauthenticated visitor asks: “Does the system record lesson completion times and how long are they kept?”

**Analysis:** Answerable from verified transparency notices and retention schedules without asking for ID documents. If they ask about their own records, triage further and verify proportionately.

**Lesson:** Do not verify individuals when **no personal data is disclosed**.

### Scenario B — Logged-In Learner Viewing Progress

A learner signs in through a trusted channel and wants to download their own account progress sheet.

**Analysis:** Check session reliability, permissions on requested data, anomaly signals, and export sensitivity. Existing authentication can be used if sufficient; do not demand ID documents by default.

**Lesson:** Leverage existing reliable evidence and enforce **per-resource authorization**.

### Scenario C — Impostor Email Requesting Grades

An external email supplies a valid name and student ID and asks for transcripts to be sent to a new address.

**Analysis:** Name and student ID are identification attributes, not sufficient verification. The new email is not yet a safe delivery channel. Apply appropriate verification and an approved delivery destination.

**Lesson:** Knowing facts about a person **does not prove** you are that person.

### Scenario D — Learner Lost Old Email and Phone Number

A learner wants to delete personal data but no longer has access to their registered email or phone.

**Analysis:** Do not automatically refuse due to missing old channels; provide a controlled recovery/alternative verification workflow, and evaluate deletion impact and retention obligations.

**Lesson:** Secure verification must remain **practical for legitimate users**.

### Scenario E — Parent Requesting Student Data

Someone claiming to be a parent provides relationship proof and asks for all counseling logs, grades, and private messages of a minor.

**Analysis:** Assess identity, authority under applicable law, age, the child’s rights and best interests, data scope, and relevant limits. Relationship proof does not unlock all content automatically.

**Lesson:** Verify **purpose-bound authority**, not merely family relationship.

### Scenario F — Instructor Authorized for Class A

An instructor uses a valid account to request full personal profiles of a learner in Class B.

**Analysis:** Authenticating as an instructor does not grant rights to Class B. Check per-class/course permissions, purpose, and scope rather than relying on job title.

**Lesson:** Authentication does not replace authorization.

### Scenario G — Destination Changed After Account Compromise

A learner account recently changed its password and recovery email, immediately followed by a full profile export request to the new email.

**Analysis:** Higher-risk indicator requiring session checks, change history review, and appropriate step-up verification before data release. Do not presume guilt automatically, but do not treat anomalies as routine either.

**Lesson:** Verification must consider **context and destination**.

### Scenario H — Ambiguous Group Certificate Deletion

One logged-in account requests deleting all progress and certificates for multiple learners in a cohort.

**Analysis:** Separate each subject’s data, individual authority, retention duties, and deletion impact. One person’s verification never extends to an entire group.

**Lesson:** Passing identity verification never creates permission to **delete others’ data**.

### Scenario I — Support Sends Preview Before Verifying

A support agent tries to save time by sending a 10-row grade preview asking “Is this your data?”

**Analysis:** Those 10 rows are already personal data disclosed prior to verification. Use non-disclosing evidence and approved verification channels.

**Lesson:** Never use **data disclosure** as a recipient test.

### Scenario J — Collecting ID Photos to Read FAQs

A website requires every reader to upload an ID photo before viewing the privacy notice.

**Analysis:** Public notices need no such personal verification; this practice risks over-collection and obstructs the right to be informed.

**Lesson:** Ask “is verification needed?” before “what verification method?”

## 17. Testing and Security Evaluation

### 17.1. Pre-Release Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Unauthenticated user requests public FAQ | Views info without uploading ID documents. |
| Logged-in user requests own data | Sees only authorized data and scope. |
| Someone with another learner’s ID sends email | Receives no export without sufficient verification. |
| One login session requests another account | Independent permission check blocks cross-account merging. |
| User who just changed email requests export | Destination and risk signals evaluated appropriately. |
| User without a phone | Approved alternative verification path available. |
| Parent requests child’s file | Identity and representation scope checked per context. |
| Class A instructor requests Class B data | No automatic access despite valid login. |
| Verification expires after long delay | Cannot be reused indefinitely for new sensitive actions. |
| Export job loses verification connection | Fails closed rather than bypassing controls to send data. |
| Download link issued | Scoped, unguessable, excluded from logs, bound to recipient. |
| Backup restore | Does not reactivate expired permissions or verification states. |
| Staff opens ticket containing evidence | Only authorized roles see necessary portions. |
| Request closed and evidence retention expired | Old evidence processed per deletion/retention workflow. |

### 17.2. Assessing Residual Risk

Even with MFA, accounts can be hijacked. Even with ID documents, forgeries happen. Never promise “100% foolproof verification.”

Evaluate:

- Likelihood of impersonation, takeover, or social engineering of staff.
- Impact if data is misdelivered or wrongly deleted.
- Ability to detect and respond when mistakes happen.
- Accountability and access controls over verification files.
- Fallback options for legitimate users failing standard verification.
- Intrusiveness of collected and retained evidence.

Where specific processing or risk warrants, consider a **PIA/DPIA** or update assessments under applicable conditions. Whether a PIA/DPIA is mandatory, its timing, and procedure cannot be deduced solely from diagrams in this lesson.

## 18. Mistakes to Avoid

| Mistake | Why Inappropriate | Fix |
| --- | --- | --- |
| **Email matches, so it must be the right person.** | Emails can be shared, compromised, or recycled. | Check context, permissions, and extra evidence when needed. |
| **Knowing a student ID suffices for transcripts.** | Student IDs are usually identifiers only. | Verify control over the account/subject appropriately. |
| **Make everyone upload ID documents.** | Over-collection that can obstruct rights. | Use risk-based verification and existing assurance. |
| **Logged in means free to delete everything.** | Authentication does not grant authority over others’ data. | Check resource, request type, and retention obligations. |
| **Parents always have full access.** | Depends on age, law, rights, and data sensitivity. | Assess representation scope and child’s interests. |
| **All support staff can view all evidence.** | Increases exposure and secondary-use risk. | Enforce case-level access controls and minimal logs. |
| **Identity verification equals consent.** | Consent is a purpose-specific choice, not verification status. | Manage choice records and legal bases separately. |
| **Send sample data to confirm identity.** | Already discloses data to an unverified actor. | Use non-disclosing verification workflows. |
| **Ask for OTPs over the hotline—it’s fastest.** | Creates security and phishing vulnerabilities. | Never ask users to share auth secrets. |
| **Keep all ID photos forever.** | Verification data also needs purpose and retention limits. | Minimize raw copies; manage evidence lifecycle. |
| **No phone means no rights.** | Unnecessarily excludes legitimate users. | Offer proportionate alternative paths. |
| **Verified once means verified forever.** | Risk shifts across actions and time. | Bind decisions to scope, time, and recheck conditions. |
| **A single `verified=true` flag suffices.** | Omits who, what action, and when. | Store status per subject, action, and assurance level. |
| **Skip destination checks after verifying.** | Exports can still go to the wrong recipient. | Separate delivery-channel checks and scope checks. |
| **Drop requests that look anomalous.** | Can strip legitimate users’ rights. | Hold sensitive actions, escalate verification/specialists, respond appropriately. |

## 19. Meaningful Operational Metrics

Process effectiveness can be tracked without over-collecting personal records.

| Metric | Reference Definition | Caveat |
| --- | --- | --- |
| **Accurate triage rate** | Cases classified to correct right/data type / evaluated cases. | Do not force every inquiry into data export. |
| **Existing-evidence reuse rate** | Cases verified via existing session/channel / total needing verification. | Do not lower security just to boost the metric. |
| **Unnecessary extra-evidence prompts** | Cases where extra info was demanded despite lighter methods sufficing. | Helps improve minimization and UX. |
| **Representative-authority cases** | Breakdown of child, guardian, agent cases per workflow. | Never infer authority merely from relationship claims. |
| **Verified delivery-channel rate** | Exports with verified destination / in-scope exports. | Catches misdelivery and download-link gaps. |
| **Misdisclosure or wrong edit/delete incidents** | Verified error cases. | Measure impact, root cause, and remediation. |
| **Cycle time and bottlenecks** | Receipt → verification → response by request type. | Statutory deadlines vary by law; do not hardcode one. |
| **Alternative-access coverage** | Device-loss / no-phone scenarios with working paths. | Avoid creating barriers for eligible users. |
| **Expired-evidence disposal rate** | Verification artifacts deleted/restricted on schedule. | Retaining more bytes does not equal greater safety. |

An operational goal like “verify as fast as possible” must never skip authority checks; likewise, “zero errors” must never turn into excessive ID demands for every request.

## 20. Practical Exercise: Designing a Verification Flow

### 20.1. Prompt

You run the privacy center of a learning platform. A user submits a form:

> “I want a copy of all my learning data, including counseling notes. I changed my phone number and no longer use my old email. Send it to this new email. If you don’t handle it right away, I will file a complaint.”

The system finds an account matching the name and date of birth, but there is no trusted login session. Part of the data includes notes mentioning other individuals.

### 20.2. Questions

1. What category of request is this, and what data could potentially be disclosed?
2. Do matching name and date of birth suffice for verification?
3. Why is sending to the new email an independent risk?
4. What **least intrusive, appropriate** extra evidence could be requested?
5. If the user lacks their old phone, what alternative support path applies?
6. How must third-party data be assessed?
7. What should be logged in the decision record?
8. If verification fails, how should you respond without disclosing data or obstructing rights?

### 20.3. Suggested Solution

- Classify as an access/copy request under applicable rights, covering a scope more sensitive than basic profile data.
- Name and date of birth are **insufficient**; link the requester to the data subject through an appropriately reliable process.
- The new email is an unverified **destination**, potentially controlled by someone else or mistyped.
- Check recovery flows, other trusted auth, or feasible verification alternatives; request documents only with justification and proportionate safeguards.
- Never force use of a lost phone number; provide an alternative support channel.
- Separate third-party data, assess exceptions and disclosable content; never export raw support files exposing third parties.
- Log request ID, scope, risk level, method, outcome, authority, delivery channel, and timestamps minimally as needed.
- If verification remains insufficient, withhold sensitive copies; explain next steps, support paths, and handle within applicable timelines/rules.

## 21. Self-Check Questions

**Question 1.** Why is a student ID insufficient to prove a data subject’s identity?

*Hint:* An ID is an identifier that others may know; proof is needed that the actor holds a valid link to the subject.

**Question 2.** When can you reply without requesting identity documents?

*Hint:* When providing only verified public information without disclosing or altering person-linked data.

**Question 3.** Why is a login session not necessarily enough for every request?

*Hint:* Accounts can be compromised, or requests carry new sensitivity/consequences; resource-level permissions and risk signals must be checked.

**Question 4.** Does verifying a parent’s identity entitle them to export all of a child’s data?

*Hint:* No. Authority, age, scope, and the child’s rights and interests must be evaluated under applicable law.

**Question 5.** Does collecting ID photos from everyone always make a program more compliant?

*Hint:* No. It can cause over-collection, add risk, and obstruct rights; use proportionate methods.

**Question 6.** If a user withdraws marketing consent and requests deletion, does verification replace assessing the deletion right?

*Hint:* No. Verification answers “who is asking”; rights assessment answers “how far can it be fulfilled, on what basis, and under what exceptions.”

**Question 7.** After verification succeeds, can data be sent to any address the user types in?

*Hint:* No. Delivery destinations, recipient identity, data scope, link expiry, and redirection risks must be checked.

**Question 8.** Why do verification logs also require minimization and retention limits?

*Hint:* Logs contain personal data about rights requests, evidence, and potentially sensitive decisions.

## 22. Implementation Checklist

- [ ] Requests triaged, separating general inquiries from requests disclosing/altering personal data.
- [ ] Rights scope, conditions, exceptions, and timelines determined under applicable law.
- [ ] Approved risk-based verification policy in place; no single method forced for all requests.
- [ ] Data category, volume, sensitivity, reversibility, and intended destination evaluated.
- [ ] Existing trusted evidence checked before requesting documents.
- [ ] Public identifiers, student IDs, or self-declared emails never used as sole proof for sensitive actions.
- [ ] Login sessions and verification results bound to the exact subject and action.
- [ ] Detection in place for account takeover signals, contact-channel changes, and anomalous requests.
- [ ] Alternatives provided when users lost devices, emails, phone numbers, or have accessibility needs.
- [ ] Separate identity and **authority verification** enforced for representatives, parents, and agents.
- [ ] Permissions checked at resource and purpose levels, not inferred from job titles or a generic verified flag.
- [ ] Users never asked to send passwords, OTPs, or tokens to support agents.
- [ ] Whenever extra documents/evidence are needed, purpose, data limits, secure channel, and retention are explained.
- [ ] Verification materials protected from logs, public tickets, overly broad access, and uncontrolled copying.
- [ ] Statuses distinguish pending, scoped verification, insufficient evidence, expired, and escalated.
- [ ] Third-party data and exceptions checked prior to generating exports or modifying/deleting data.
- [ ] Destination, download links, and access expiry verified before sending data.
- [ ] Minimal verification outcomes, owners, and timestamps logged.
- [ ] Raw evidence, logs, and copies follow appropriate retention/deletion schedules.
- [ ] When verification fails, next steps and reasonable help are explained without arbitrarily obstructing rights.
- [ ] Fraud, incident, and misdelivery scenarios tested alongside response workflows.
- [ ] PIA/DPIA considered where data type, scale, verification technology, or risk requires.
- [ ] Policy reviewed periodically as auth channels, data, rights, or regulations change.

## 23. Summary

**Requester identity verification** ensures that replies, copies, edits, deletions, or restrictions are performed **for the right person, with valid authority, and within proper scope**, preventing impostors from exploiting rights workflows. Distinguish **identification**, **authentication**, **identity verification**, and **authority verification**; never treat names, emails, or student IDs as sufficient proof in every case.

An effective approach is **risk-based and builds on existing evidence**, collecting extra data only when genuinely necessary, offering accessible alternatives for legitimate users, safeguarding verification artifacts, and checking delivery channels after verification. Successful verification never replaces evaluating rights, exceptions, retention duties, or third-party data.

In **SECURITY_DATA_PROTECTION_PRIVACY**, this is a **Privacy by Design** control spanning the entire data lifecycle: protecting subject rights, ensuring transparency, minimizing extra data collection, governing sharing, retaining/deleting evidence properly, and assessing impact when needed.

**A sound workflow does not force everyone through the heaviest possible identity hurdle; it applies assurance strong enough for each request without turning data protection into an unreasonable barrier against rightful individuals.**
