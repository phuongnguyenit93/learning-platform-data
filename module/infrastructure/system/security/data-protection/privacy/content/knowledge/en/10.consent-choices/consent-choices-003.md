# Separating Purposes When Requesting Consent

A learning platform displays a single checkbox: "I agree to the use of data to create an account, send course notifications, analyze behavior, personalize ads, and share information with partners." A learner only wants to take the course and does not want advertising. If they reject the bundle, they cannot register; if they accept, they allow many activities not necessarily related to learning. **That is not a clear choice per purpose.**

This lesson belongs to the **Consent and Choices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It explains how to **separate purposes when requesting consent** (*granular consent*) and turn those choices into enforceable rules across the UI, APIs, events, analytics systems, third-party services, retention workflows, and data deletion. The lesson connects directly to *Privacy by Design*, purpose specification, collection minimization, transparency, data subject rights, and privacy impact assessment principles.

> **Core Principle:** A "consent" decision must answer **for which specific purpose, for which data, processed by whom, in what context, and how it can be changed**. Consenting to purpose A is **not automatically** consenting to purpose B. Conversely, not every data processing activity must rely on consent; determining the processing basis must be evaluated under applicable law.

## 1. Learning Objectives

After studying this lesson, you can:

1. Explain why bundling multiple purposes into one checkbox easily undermines voluntariness and transparency.
2. Distinguish **processing purpose**, **processing basis**, **consent scope**, **channel choice**, and **preference settings**.
3. Propose how to split purposes into independent choices detailed enough for users to understand and control without deliberately complicating the UI.
4. Design notices and choice interfaces that avoid default consent, coercion, or confusion.
5. Model consent evidence, states, versions, and effective timestamps per purpose.
6. Gate APIs, SDKs, ETL pipelines, asynchronous jobs, and processors based on the currently effective choice.
7. Design workflows for changing/withdrawing consent, handling previously generated data, reconciliation, and responding to data subjects.
8. Write positive and negative test cases to detect purpose bundling, out-of-scope processing, and stale consent states.

## 2. What Does "Separating Purposes" Mean?

**Processing purpose** answers "why does data need to be processed?" Examples: operating courses, sending new product newsletters, measuring learning effectiveness, analyzing advertising behavior, or sharing info so partners can proactively make contact.

**Purpose-specific consent (granular consent)** is the ability to make meaningful decisions **separately for distinguishable purposes**, rather than forcing users to accept a bundle of fundamentally different activities.

| Presentation | Issue or Value | Comment |
| --- | --- | --- |
| "I agree to all purposes in the policy" | No visible independent choices; overly broad scope | Needs separation and presentation of purposes |
| "Agree to receive schedule alerts and partner ads" in one checkbox | Mixes service operations with marketing | Examine processing basis for service notifications and provide a separate choice for ads if consent-based |
| "Receive new course emails" and "Share contact for partner service offers" as two options | Separates processors, purposes, and expectations | Lets the subject accept one activity without accepting the other |
| "I want updates via email/SMS" with two channel options | Adds contact-method control | Channel is one dimension of choice; does not always replace purpose separation |
| "Essential technical analytics" and "Behavior-based ad personalization" | Two activities with different impacts | Analyze the basis for each activity; do not label both as essential by default |

**Meaningful granularity** does not mean one checkbox per database column or per minor technical step. Identify **purposes that users have practical reasons to accept or refuse differently**.

### 2.1. A Thinking Formula

A consent decision can be represented by the following set of elements:

```text
CONSENT DECISION =
  subject
  + clearly described purpose
  + relevant data categories
  + controller and relevant recipient categories
  + context, notice, and version
  + affirmative action, timestamp, and state
  + ability to change/withdraw under applicable conditions
```

This is a **governance model**, not a complete legal formula. Without "purpose", a record `consent=true` is insufficient to know what the user actually agreed to.

## 3. Why Does Bundling Purposes Create Risk?

There are at least five problems:

1. **Loss of choice independence:** learners want to study yet are forced to receive ads or data sharing unnecessary for the course.
2. **Unclear scope:** phrases like "improve experience" and "our partners" can conceal vastly different activities.
3. **Hard to demonstrate consent:** later it is impossible to know whether the learner accepted email marketing, third-party sharing, or both.
4. **Hard to exercise rights:** a user withdraws ad consent, but the system has only one `consent` flag; flipping it may break service operations.
5. **Unintended purpose creep:** product adds an ad SDK and assumes the old checkbox already covers all new tracking.

For example, consenting to **platform newsletters** is not automatically consenting for **recruiting partners** to receive test scores and proactively contact the learner. Distinct purposes, recipients, and impacts require separate consideration.

## 4. Distinguishing Purpose, Processing Basis, and Preference Settings

To avoid flawed design, separate three layers:

| Layer | Answers the Question | Example |
| --- | --- | --- |
| **Purpose** | Why is data processed? | Sending course advertisements |
| **Lawful basis / processing condition** | Under applicable rules, when is this activity permitted? | Activity assessed as requiring consent or having another legal condition |
| **Subject's choice** | What did the user accept, decline, change, or withdraw? | Turning off email ads, keeping schedule alerts, declining partner sharing |

Do not infer that **every data processing operation needs a checkbox**. Some activities needed for the service or obligations may fall under other legal conditions depending on applicable law. Nor should "operational necessity" be used as an excuse to automatically add tracking or marketing unnecessary for the feature the user requested.

### 4.1. Three Easily Confused Scenarios

**Scenario A — Service notifications:** a user purchases a course and needs to know schedules and transaction status. Evaluate the processing basis and which notifications are truly needed to deliver the service; it is not always necessary to present every operational action as a toggleable consent choice if that activity rests on another basis.

**Scenario B — Marketing newsletters:** the platform wants to send suggestions for new courses. If the activity must rely on consent, it must have an appropriate scope and choice; do not bundle it with service notifications.

**Scenario C — Third-party sharing:** the platform wants to give contact information to an affiliate company so they can send their own ads. This is not automatically the same purpose as platform newsletters; evaluate purpose, recipient role, basis, and transparency separately.

## 5. Legal Requirements to Understand Correctly by System

### 5.1. Vietnam: Purpose-Specific Consent

Vietnam's Personal Data Protection Law **91/2025/QH15**, effective from **01/01/2026**, provides in **Article 9** for data subject consent. Article 9 states requirements regarding voluntariness and the subject clearly knowing data categories, processing purposes, controller (or controller-and-processor), and related rights/obligations. Consent must be expressed clearly, specifically, and verifiably as prescribed.

Principles particularly important to this lesson's topic:

- Consent is expressed **for each purpose**.
- Must not attach conditions forcing consent to other purposes **outside the agreed content**.
- Silence or non-response **is not regarded as consent**.
- Validity and changes to consent must be examined under applicable legal conditions.

**Article 10** governs requests to withdraw consent, requests to restrict processing, and related conditions/exceptions. **Article 19** addresses cases of processing without consent. Therefore, when designing, distinguish **activities requiring consent** from **activities permitted to process under other provisions**. Do not treat purpose-specific consent rules as requiring a checkbox on every technical operation.

### 5.2. GDPR: Specific and Distinguishable Consent

In the EU **GDPR** framework, consent is one processing basis under Article 6(1)(a). Definitions/conditions in Article 4(11), Article 7, and related recitals require consent to be fully informed, specific, freely given, and given via an unambiguous affirmative action when relying on consent.

Under **Article 7**, a consent request in a written declaration covering other matters must be presented in a manner **clearly distinguishable** from those other matters; the controller must be able to demonstrate consent; withdrawing consent must be **as easy as giving it**; and when assessing voluntariness, attention must be paid to whether performance of a contract is conditioned on consent to processing not necessary for that contract. Depending on subjects and activities, further rules apply, such as for children or special categories of data.

**Do not conflate the two frameworks:** the "as easy to withdraw as to give" rule is stated in GDPR Article 7; when applying in Vietnam, cross-check Law 91/2025/QH15, implementing guidance, and sectoral rules accurately. A system serving multiple regions may need to satisfy corresponding requirements concurrently.

### 5.3. Processing Basis Does Not Replace Other Obligations

Whether an activity has valid consent or falls under permitted processing without consent, the organization must still review:

- **Purpose and minimization:** are that data category and level of detail needed?
- **Transparency:** was the subject given required information?
- **Sharing limits:** which partners/processors receive it and for what use?
- **Retention period:** until when is the data still needed?
- **Subject rights:** how are change/withdrawal, restriction, access, or deletion requests handled?
- **Security and accountability:** evidence, access permissions, audits, risks, and impact assessments.

This lesson uses GDPR as a **reference framework**, not as legal conclusions applicable to every organization. Determine the law actually governing each activity.

## 6. How to Split Purposes Reasonably?

Distinguish purposes by **the outcome the organization wants to achieve** and **reasonable expectations of the subject**. A group of choices may need splitting when one or more of the following differ significantly:

- **Usage outcome:** operational alerts, research, marketing, profiling, personalized advertising.
- **Decision-maker / recipient:** the platform sending messages itself vs. transferring info for a partner to initiate contact.
- **Data category:** contact email vs. academic scores, location data, granular behavior.
- **Impact:** aggregate statistics vs. individual decisions, behavioral tracking, or targeted advertising.
- **Validity conditions:** users wanting to disable one activity while continuing to use another.
- **Duration/lifecycle:** ephemeral data use vs. long-term profile building.
- **Legal basis:** one activity requires consent while another is assessed under different conditions.

### 6.1. Example of Purpose Separation in a Learning Platform

| Illustrative Purpose ID | User-Understandable Content | Data Potentially Involved | Design Approach |
| --- | --- | --- | --- |
| `course_delivery` | Create account, save assignments, and operate courses | Account info, submissions, necessary results | Evaluate separate basis/conditions; do not treat as a marketing purpose |
| `product_news_email` | Receive emails introducing new platform courses | Email address, news preference | Independent choice if processing relies on consent |
| `product_news_sms` | Receive promotional SMS messages | Phone number, SMS preference | Separate channel when expectations/communication rules require |
| `personalized_ads` | Use activity to personalize advertising | Events, device IDs, segments | Separate assessment due to different scope and impact |
| `partner_contact_share` | Transfer contact info to partners to offer services | Email, phone, course interest info | Separate choice; explain recipients and purpose |
| `optional_learning_research` | Use study info for an optional research project | Data relevant to defined topic | Assess basis, data, de-identification safeguards, and separate choice if needed |
| `operational_security` | Detect anomalous logins | Necessary authentication events | Assess legal conditions; do not turn into an advertising checkbox |

**The rows are analytical models**, not claims that all these activities require consent. The goal is **not bundling activities needing independent choices** and **not hiding actual processing behind overly broad labels**.

### 6.2. Avoid Both Extremes

**Too coarse:** One box "I agree to all activities" covering learning, marketing, behavioral analytics, and data sharing. Users have no control over distinct purposes.

**Too fragmented:** One screen with dozens of toggles for each `email` column, `student_id`, each microservice, and each read/write operation having no distinct meaning to users. Users fail to understand decisions and the system struggles to enforce consistently.

**Appropriate approach:** Choices based on **sufficiently specific and understandable purposes**, providing layered details where needed; further separate channels or recipients when they materially change a meaningful choice or have distinct legal requirements.

## 7. UI Examples: Improper Bundling vs. Proper Separation

### 7.1. Bundled Pattern to Avoid

> [ ] I agree to data use for learning, service improvement, advertising, research, and all partners. Agreement is required to continue.

Problems: one choice forces multiple activities; recipients are unspecified; unclear which activities are needed to deliver courses vs. optional.

### 7.2. Separated Pattern for Analysis

**Notice on service-necessary processing:** Accounts, submissions, course schedules, and necessary data will be processed under assessed conditions/bases; provide transparent notice and detail links. Do not turn this section into an optional consent if the processing condition does not rely on consent.

**Independent choices, assuming the following purposes rely on consent:**

```text
[ ] I want to receive emails introducing the platform's new courses.
    Data: email; changeable in Notification Settings.

[ ] I want to receive SMS messages introducing new programs.
    Data: phone number; independent from email choice.

[ ] I agree to allow using learning events to personalize advertising.
    Data: described interaction events; view details and recipients.

[ ] I agree for the platform to transfer contact info to the
    specified partner to introduce the partner's services.
    Data and recipients: view detailed content before choosing.

[Save Choices]    [Continue Without Choosing Optional Purposes]
```

This is a **design-learning sketch**, not a copy-paste production template. Disclosed content must match the real system and applicable regulations: specific organization, data categories, purposes, rights/obligations, contact methods, recipients, and required conditions. Never use phrases like "specified partner" if no compliant list or description actually exists.

### 7.3. Never Use Manipulative Choice Designs

**Dark patterns** typically needing elimination:

- Pre-ticking consent for purposes requiring active affirmative consent.
- Prominent "Accept all" button while "Refuse" is hidden behind multiple steps.
- Using colors, positioning, wording, or pressuring warnings to force consent.
- Forcing marketing selection to use learning features that do not require marketing.
- Bundling optional purposes into an "I have read the terms" button without separate selection.
- Auto-enabling new purposes after a policy update.
- Disallowing changing a single purpose and offering only "delete account".
- Showing independent toggles in the UI while the backend stores one single flag.

Good design makes the **actual** consequences of choices clear. If advertising is declined, valid learning continues. If a purpose is genuinely essential for a specific feature, explain clearly and assess the appropriate basis rather than using misleading language suggesting all data is optional.

## 8. Using Layered Notices Without Obscuring Purposes

A small mobile interface needs to present content understandably yet informatively.

**First layer:** purpose name, user-understandable value, primary data categories, who processes, and independent toggles.

**Detail layer:** recipient categories, how data is used, retention periods/criteria, rights and contact channels, and mandatory info under applicable law.

**Subsequent management layer:** a "Privacy and Choices" page listing purposes, current statuses, update timestamps, explanations, how to change/withdraw, and request channels.

Examples of phrasing better than "enhance experience":

- "Use course-viewing history to recommend ads for courses matching your interests" instead of "improve service".
- "Transfer your email and courses of interest to Company B so they can send info on B's programs" instead of "share with partners to serve you better".

Internal purpose identifiers like `engagement_optimization` should not be displayed verbatim if users do not understand them or if they mask distinct activities.

## 9. Data Model: Do Not Use One Global Consent Flag

An outdated design:

```json
{
  "studentId": "student-demo",
  "consent": true
}
```

This record fails to capture purpose, scope, timestamp, version, and independent choices.

A better conceptual model:

```json
{
  "subjectReference": "student-demo",
  "decisions": [
    {
      "purposeId": "product_news_email",
      "status": "granted",
      "noticeVersion": "privacy-choice-v3",
      "effectiveAt": "2026-10-01T09:00:00Z",
      "evidenceRef": "evidence-001"
    },
    {
      "purposeId": "personalized_ads",
      "status": "not_granted",
      "noticeVersion": "privacy-choice-v3",
      "effectiveAt": "2026-10-01T09:00:00Z",
      "evidenceRef": "evidence-002"
    },
    {
      "purposeId": "partner_contact_share",
      "status": "withdrawn",
      "noticeVersion": "privacy-choice-v2",
      "effectiveAt": "2026-10-10T12:00:00Z",
      "evidenceRef": "evidence-003"
    }
  ]
}
```

The mock data above only illustrates **possible states**, not a mandatory legal schema or production API.

### 9.1. Separating Current Decision from Evidence History

The architecture should include:

1. **Purpose registry:** purpose, user-facing description, data categories, accountable party, recipients, processing conditions, retention rules, version, and active status.
2. **Current choice:** latest **effective** choice per subject–purpose–scope when the activity truly relies on consent.
3. **Controlled append-only evidence:** history of grants/changes/withdrawals, which notice was shown, which action occurred, and authoritative source.
4. **Propagation/outbox status:** have relevant services been notified; are there pending tasks or exceptions?
5. **Subject rights workflow:** within what scope are access, rectification, restriction, or deletion requests received and resolved?

Do not write full personal content into the consent ledger. Reference IDs can still link to individuals and are therefore **data needing protection** with their own purpose, permissions, and retention limits.

### 9.2. Why Versions Are Necessary

A user agreed to "receive emails introducing our courses" in `v1`. In `v2`, the company wants to share emails with recruiting partners. **One cannot simply edit the old website text and assume `v1` consent covers `v2`.**

Classify change severity:

- **Editorial wording edits without scope change:** update documentation and review evidence; check statutory notice rules.
- **Expanding data categories, purposes, or recipients:** re-evaluate conditions and required consent before expanding processing.
- **Narrowing/closing a purpose:** stop disallowed flows, handle remaining data, and provide appropriate notice.
- **Changing controller or transferring to another party:** assess roles, rights, notices, and necessary conditions.

Do not assume a new version inherits all prior decisions by default; establish reviewed scope-compatibility rules.

## 10. Purpose-Based Consent State Model

States must express **conditions and validity**, rather than overwriting all history with `true/false`.

| Illustrative State | Meaning | Consent-Based Data Usage Rule |
| --- | --- | --- |
| `unknown` | No decision evidence within that scope | Do not treat as consented |
| `not_granted` | User did not select / declined the purpose | Do not execute that consent-based processing |
| `granted` | Valid consent decision within current scope and timeframe | Use data strictly within approved scope and related conditions |
| `withdrawn` | User effectively withdrew/changed consent | Stop activities requiring stoppage; handle data under law and other bases if any |
| `review_required` | Purpose/conditions changed or evidence no longer sufficient | Do not infer consent for the new scope |
| `restricted` | A restriction request applies under relevant workflow | Apply restriction per the determined decision |

This is an **architectural proposal**, not a legally mandated list of states. Declined state should be separated from "not yet asked" for operational and transparency purposes, though **neither counts as consent** for activities allowed only with consent.

```mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Granted: Valid consent action
    Unknown --> NotGranted: Declined / skipped
    NotGranted --> Granted: Valid choice change
    Granted --> Withdrawn: Effective consent withdrawal
    Withdrawn --> Granted: New consent, valid scope
    Granted --> ReviewRequired: Scope/conditions changed
    ReviewRequired --> Granted: Valid new decision exists
    ReviewRequired --> NotGranted: Does not agree to new scope
```

A "withdraw consent" event does not automatically render **all prior processing unlawful**. For instance, GDPR Article 7(3) states that withdrawal does not affect the lawfulness of processing based on consent before withdrawal. However, retained data and subsequent processing flows must still be evaluated separately under applicable bases and obligations.

## 11. Purpose-Based API and Policy Design

A preference-setting API should accept **individual decisions**, authenticate the user, and reject purposes absent from the registry. Never use client-submitted data as sole proof that a purpose is legally approved.

Example request contract:

```json
{
  "purposeId": "product_news_email",
  "decision": "grant",
  "noticeVersion": "privacy-choice-v3",
  "interactionId": "interaction-demo-001"
}
```

The backend must verify:

- Does the sender have authority to change that subject's choice?
- Does the purpose exist, remain active, and belong to the product/region scope?
- Was `noticeVersion` actually displayed to the subject in that context?
- Does the consent action have sufficient clarity and evidence under applicable law?
- Are there concurrent edits or stale messages causing choice rollback?
- Which systems must be updated and when does the change take effect?
- Is evidence history retained and prior data handled on schedule?

### 11.1. TypeScript Example: Allowing Processing Only for Consented Purposes

```ts
type PurposeId =
  | "product_news_email"
  | "personalized_ads"
  | "partner_contact_share";

type ConsentDecision = {
  purposeId: PurposeId;
  status: "granted" | "not_granted" | "withdrawn" | "review_required";
  noticeVersion: string;
  effectiveAt: string;
};

type ApprovedPurpose = {
  id: PurposeId;
  active: boolean;
  noticeVersion: string;
  allowedActions: readonly ("email" | "profile" | "share")[];
  allowedRecipients: readonly string[];
};

type ProcessingRequest = {
  purposeId: PurposeId;
  action: "email" | "profile" | "share";
  recipientId?: string;
};

function assertConsentScope(
  request: ProcessingRequest,
  current: readonly ConsentDecision[],
  purposes: readonly ApprovedPurpose[],
): void {
  const policy = purposes.find(
    (p) => p.id === request.purposeId && p.active,
  );

  const decision = current.find(
    (d) => d.purposeId === request.purposeId,
  );

  if (
    !policy ||
    !decision ||
    decision.status !== "granted" ||
    decision.noticeVersion !== policy.noticeVersion
  ) {
    throw new Error("No effective consent for purpose");
  }

  if (!policy.allowedActions.includes(request.action)) {
    throw new Error("Action outside purpose");
  }

  if (
    request.action === "share" &&
    (!request.recipientId ||
      !policy.allowedRecipients.includes(request.recipientId))
  ) {
    throw new Error("Recipient outside purpose");
  }
}
```

**Very important limitations:**

- This is an **illustrative control** for **activities truly based on consent**, not meant to forbid activities having other valid processing bases.
- Production systems must validate subject, user/tenant scope, purpose version, effective timestamp, allowed fields/data, processing basis, access rights, records, and destination.
- Strict version equality matching is merely a conservative assumption. Real systems need **version scope management** and rules on when re-consent is required upon content changes.
- Do not let clients write `status: granted` straight to the data store bypassing action evidence.
- `current` must be read from a source consistent enough for the risk level; stale caches can continue sending messages after state changes.
- Checks must be enforced at **actual execution points**, not only in the UI or gateway layer.
- Systems may need to enforce statutory restrictions even when valid consent is in effect.

A function returning without error **does not prove** the entire processing operation is lawful. It merely guards one boundary defined by approved policy.

### 11.2. Avoid "Grant One Purpose, Unlock All"

Do not write:

```ts
// Anti-pattern: any consent unlocks every purpose.
const canSendMarketing = user.consents.some(
  (consent) => consent.status === "granted",
);
```

Proper control checks the **exact purpose ID, effective state, version/scope, and conditions**. If a learner only consented to platform promotional emails, sharing their study profile with partners still requires separate evaluation and choice if consent-based.

## 12. Storing Evidence and Protecting the Consent Ledger

When an organization relies on consent, proving the decision occurred is key to accountability. Yet storing evidence does not mean storing full user payloads, detailed IP addresses, or behavioral data indefinitely.

Records can include:

| Attribute | Purpose | Note |
| --- | --- | --- |
| `subjectRef` | Links the right subject | Use protected reference key; avoid unnecessary identifiers |
| `purposeId` | Knows the exact choice | Do not use one global `consent=true` |
| `noticeVersion` | Knows what content was shown | Must be able to retrieve exact text/version |
| `decision` | Distinguishes grant, refuse, withdraw | Never treat silence as consent |
| `occurredAt`, `effectiveAt` | Verifies order and validity | Use consistent time; distinguish timestamps |
| `channel` or `interactionRef` | Traces the action | Do not log full payloads/browser headers if unneeded |
| `policyVersion` | Binds to applicable purpose rules | Approval workflow and change management |
| `controller` / `scope` | Distinguishes org, product, and scope | Do not apply decisions wrongly across tenants |
| `propagationStatus` | Reconciles recipients | Log job statuses; do not assume completion |

**Limitation:** Storing a `source=web` column does not by itself prove the UI displayed required information or that the action was freely given. Govern UI design, notice versioning, and appropriate checks.

### 12.1. History and Current State Must Be Consistent

One may use:

- An application-level immutable (append-only) table to store decision events;
- A table/current view for the latest effective state;
- An outbox to emit change messages after the decision transaction commits;
- Reconciliation mechanisms so events are not lost when services fail.

When the same learner clicks "Turn off ads" on two devices, prevent **late older requests from overwriting** newer state. Decision version/sequence numbers should increment monotonically per subject–purpose so consumers can discard stale events.

## 13. Changing/Withdrawing Consent: More Than Flipping a Switch

A common bug is the UI showing disabled while email workers, SDKs, or CRMs keep using previously fetched data.

```mermaid
sequenceDiagram
    participant U as Learner
    participant S as Privacy Settings
    participant C as Consent Service
    participant E as Event/Outbox
    participant M as Marketing Worker
    participant V as Provider
    U->>S: Withdraw consent product_news_email
    S->>C: Authenticated request
    C->>C: Save new decision, version/validity
    C-->>S: Confirm recorded state
    C->>E: ConsentChanged(purposeId, version)
    E->>M: Update/block processing for exact purpose
    M->>M: Re-check before sending
    E->>V: Coordinate change/deletion if applicable
    V-->>E: Result/exceptions within scope
    E-->>C: Reconcile systems
```

### 13.1. Properly Scoped Workflow

1. **Receive and authenticate:** identify the right person, purpose, and authority to change.
2. **Record:** store request, timestamp, and choice version; determine effective time under law/process.
3. **Stop related processing:** update enforcement points across APIs, workers, segments, queues, and SDKs belonging to that purpose.
4. **Coordinate recipients:** handle vendors/partners according to roles, contracts, and applicable obligations.
5. **Review collected data:** identify which data must be deleted, restricted, or has another basis for retention; never use another basis as a cover to continue a withdrawn purpose.
6. **Reconcile:** accurately mark each system applied/unapplied, handling retries and errors.
7. **Respond honestly:** let users know the choice is recorded, pending tasks, or limits required to be disclosed under applicable law.
8. **Store minimal evidence:** do not keep a copy of all processed data merely to prove the operation.

For GDPR, withdrawal conditions and lawfulness of pre-withdrawal processing sit in Article 7(3). For Vietnamese law, examine Article 10 of Law 91/2025/QH15 and related rules; do not apply technical assumptions mechanically across all request types.

### 13.2. Preventing Processing Based on Stale State

Example:

- 09:00: marketing email send job created.
- 09:05: learner withdraws consent, taking effect under applicable conditions.
- 09:20: job pulls queued data and prepares to send.

If the worker relies only on consent at **enqueue time**, the email can still be sent outside effective scope. When sending must stop, the worker must check the appropriate state **immediately before the send action** or use an equivalent technical safeguard ensuring stale decisions are not used.

Similarly, a CRM downloading a contact list yesterday does not exempt coordination obligations when the subject changes choices; track responsibility scope and applicable rules for shared data.

## 14. Propagation: Multiple Services, One Purpose-Based Decision

A user's choice may need enforcement across:

- Forms and preference centers;
- Profile APIs, query endpoints, and backend authorization;
- Web/mobile clients, analytics SDKs, ads, cookies/trackers;
- Email, SMS, or push services;
- CRMs, marketing automation, customer segmentation;
- Event buses, ETLs, data warehouses, feature stores;
- Relevant processors/subprocessors.

Illustrative event:

```json
{
  "eventType": "ConsentChanged",
  "subjectReference": "scoped-subject-key",
  "purposeId": "personalized_ads",
  "status": "withdrawn",
  "decisionVersion": 18,
  "effectiveAt": "2026-10-10T12:00:00Z",
  "policyVersion": "privacy-choice-v3"
}
```

Avoid putting emails, coursework details, or full personal profiles into events when only a reference ID is needed to apply changes. The consent event itself may be personal data and requires restricting recipients, read permissions, and retention.

### 14.1. Asynchronous Failure Modes to Design For

| Failure | Risk | Safeguard |
| --- | --- | --- |
| Lost change event | Downstream system unaware purpose was withdrawn | Outbox, retries, consumer monitoring |
| Out-of-order events | Old `granted` overwrites new `withdrawn` | Monotonic version numbers, discard stale events |
| Worker reads stale cache | Continues sending/collecting beyond new conditions | Check authoritative source or tight cache invalidation |
| CRM lacks update endpoint | Choice does not reach recipient | Alternative/contractual workflow and manual reconciliation when needed |
| SDK already initialized tracker | Keeps transmitting events after user turns off | Prevent initialization before conditions met; stop/clear cookies per scope |
| Global consent flag | Withdrawing one purpose breaks other purposes | Key by subject–purpose–scope |
| Profile rebuilt via replay | Old data resurrects into marketing systems | Filter by effective state and version |
| Backup restores old state | Withdrawal decision lost after restore | Reconcile decision history and post-snapshot events upon restore |

For activities **only permitted with consent**, the design should **default to not executing** if valid consent cannot be confirmed at the point of use. However, this does not mean rejecting processing grounded in another duly established legal basis.

## 15. Separating Purposes and Separating Channels: Two Independent Dimensions

A person may want **promotional news via email** yet refuse **SMS**, while also declining partner data sharing. When communication channels have distinct meaning and conditions, the design must reflect those dimensions.

### 15.1. Illustrative Matrix

| Purpose / Channel | Email | SMS | Partner Sharing |
| --- | --- | --- | --- |
| Course schedule alerts | Assess operational conditions; do not auto-treat as ads | Use only when needed and appropriate | Do not bundle into same purpose |
| Platform new course promos | Separate choice if consent-based | Separate choice when meaningful/applicable basis | Disallowed by default |
| Partner advertising | Not identical to platform email | Not identical to platform SMS | Requires separate sharing purpose and conditions |
| Personalized learning recommendations | Distinguish in-product suggestions from ads | Not implicitly tied to SMS | Review source data and recipients |

One does not always need an infinite Cartesian product of dimensions. Yet if a user **cannot turn off one contact method while keeping another**, when those choices ought to be independent, the model must be redesigned.

### 15.2. Granularity and Cross-Channel Consistency

- Disabling promotional email in the app must take effect in the email-sending system for that purpose.
- Disabling SMS must not auto-disable account security alerts if security activities have separate processing conditions.
- A user logged into web and mobile must see consistent choice states within applicable scope.
- Browser cookie/SDK state should not be misinferred from a consent stored for a different server-side activity.
- Consent in tenant or organization A is not automatically consent for organization B when roles and purposes differ.

## 16. Special Cases Requiring Caution

### 16.1. Children and Representatives

Learning platforms may serve children. When processing children's data, review specific legal requirements on age, representation, verification, transparency, and processing limits under applicable law; do not apply an adult-designed generic checkbox blindly across all ages.

If the system requires an authorized representative to participate in decisions, store proof and scope of representation **for that exact purpose**, while minimizing extra identity data collected about the representative. Age thresholds and procedures vary across legal frameworks, so do not generalize one example into a global rule.

### 16.2. Sensitive Data

If research or personalization purposes use health info, disability data, learning hardship, or free-text fields containing sensitive details, evaluate extra requirements. Particularly under GDPR, an Article 6 basis alone is insufficient when processing Article 9 special categories; specific appropriate conditions may be required.

Do not use general newsletter consent to legitimize sensitive data processing for an independent purpose.

### 16.3. Consent in Power-Imbalanced Relationships

In mandatory education, employment, or when an organization controls course access, closely examine **voluntariness**. Learners may feel unable to refuse if declining ads costs them certificates or access. A formal checkbox does not create voluntariness.

### 16.4. Research, Statistics, and Anonymized Data

Research/statistical activities may have distinct legal conditions and safeguards and do not always require consent. However, **hashing emails or replacing names with IDs is not necessarily anonymization**. If data remains linkable to individuals, the activity and corresponding conditions must still be evaluated.

## 17. Third-Party Sharing: A Separate Choice, Yet Not Everything

One of the clearest boundaries to separate is **platform marketing** versus **providing information to an independent third party for their own marketing**.

Example:

- Platform A sends emails introducing A's courses: purpose `product_news_email`.
- Company B receives emails and study scores to offer recruitment programs: purpose `partner_contact_share` or another activity requiring analysis.

Even if the learner chooses "Yes" for A, sending data to B requires examining purpose, controller roles, basis, data categories, notice, and corresponding rights.

If B is merely a **processor** sending emails on A's instructions, roles and agreements differ from B acting as an independent controller using data for B's own purposes. **Never infer roles merely from the fact that B can access data.**

### 17.1. Checklist for Every Consent-Based Sharing Flow

- Is the purpose described at a user-understandable level?
- Are transferred data categories and reasons specified?
- Are recipients and their roles represented accurately per applicable rules?
- Is consent for that sharing purpose valid within actual scope?
- Does the API restrict fields, recipients, tenants, and permissions?
- Is there a mechanism to forward changes/withdrawals and handle previously shared data per obligations?
- Are storage locations, retention periods, and contract-termination plans defined?
- Is there evidence the recipient actually enforced the change, rather than merely "received the request"?

A separate acceptance **does not permit** sending excessive data or using it for purposes outside the assessed scope.

## 18. Retention, Deletion, and Subject Rights by Purpose

Separating purposes makes lifecycle handling more accurate:

- User withdraws `product_news_email`: stop marketing emails in that scope; update marketing lists and mail providers.
- User continues studying purchased courses: course-delivery processing continues under corresponding bases/conditions if valid.
- Transaction records carry retention obligations: evaluate separate retention periods and access restrictions.
- User declines personalized ads: stop corresponding SDK/ETL/CRM flows; stop joining profiles from old events if conditions no longer hold.
- User requests deletion: identify stores belonging to the purpose, rights, and exceptions; do not delete only the consent flag.

**Withdrawing consent does not mean automatically deleting all data**, nor may data be kept with the excuse "it might be useful for another purpose later." Map data by purpose, assess remaining valid bases, and execute deletion/restriction when appropriate.

### 18.1. Handling Multi-Purpose Data

An email address may sit in:

1. Identity store for the learning account;
2. Marketing list store;
3. Email provider system;
4. Support ticket records;
5. Transaction records.

If `product_news_email` is withdrawn, do not blindly erase the email from all stores if valid obligations remain, nor allow the marketing store to keep using the email simply because "it still exists in the account store." Design must bind purposes to **usage flows and copies**, not just field names.

## 19. Testing Purpose Separation: Pass/Fail Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| CONS-01 | UI displays one checkbox for both promo emails and partner sharing | Design check fails; requires separation |
| CONS-02 | Learner leaves all optional choices blank | Never auto-assign `granted` to any optional purpose |
| CONS-03 | Learner selects only platform promo emails | Must not enable personalized ads or partner sharing |
| CONS-04 | Learner declines marketing emails yet validly registers for course | Learning features are not blocked merely for declining an independent purpose |
| CONS-05 | UI saves two toggles but backend holds one `consent=true` | Contract/integration tests detect loss of granularity |
| CONS-06 | User grants on web, changes choice on mobile | Effective state remains consistent by subject–purpose–scope |
| CONS-07 | API receives a `purposeId` absent from registry | Does not create an approved purpose automatically |
| CONS-08 | Client sends old or never-displayed `noticeVersion` | Verify version/evidence and do not infer acceptance of new scope |
| CONS-09 | Copy changes from "A's newsletter" to "A and all partners" | Triggers assessment and new consent handling if needed; no silent expansion |
| CONS-10 | Same email used for class schedules and ads | Stops only the right purpose when user changes choice |
| CONS-11 | Worker queued promo email before withdrawal took effect | Does not send out of scope once new condition takes effect |
| CONS-12 | Old `granted` event arrives after newer `withdrawn` | Consumer ignores stale event based on version |
| CONS-13 | CRM has not received withdrawal info | Workflow reports pending/error; monitored and remediated |
| CONS-14 | Analytics SDK runs before conditions met for consent-requiring purpose | SDK neither collects nor sends data for that purpose |
| CONS-15 | Consented to email newsletter yet system sends promo SMS | Blocked if SMS requires unmet separate choice/conditions |
| CONS-16 | Partner adds exam score field to sharing payload | Contract test blocks out-of-scope field |
| CONS-17 | Learner did not consent, yet a screen records "consented due to no reply" | UX/audit test fails |
| CONS-18 | Staff uses security logs for marketing segmentation | Purpose check and access controls block out-of-scope behavior |
| CONS-19 | Learner enters sensitive data in free-text answers | Additional safeguard review triggered; does not rely on generic consent |
| CONS-20 | After withdrawing a purpose, event replay rebuilds ad profile | Does not recreate out-of-scope processing |
| CONS-21 | Backup restore reverts to old `granted` choice | Step re-applies post-snapshot effective decisions before serving |
| CONS-22 | Export privacy records for learner | Lists each purpose, state, and appropriate scope; leaks no other user's data |
| CONS-23 | Withdrawing one purpose deletes still-valid learning records | Test detects over-scoped action; must not destroy unrelated data |
| CONS-24 | Recipient reports "received" without confirming execution | Does not falsely mark full coordination complete |

Each case needs mock data, preconditions, and evidence **at actual enforcement points**: API responses, job states, payloads at test recipients, decision versions, and reconciliation outcomes—not just checking whether the UI renders enough checkboxes.

## 20. TypeScript Test Example for Independence

Based on `assertConsentScope` above, one can test:

```ts
import { describe, expect, it } from "vitest";

const purposeRules: ApprovedPurpose[] = [
  {
    id: "product_news_email",
    active: true,
    noticeVersion: "v3",
    allowedActions: ["email"],
    allowedRecipients: [],
  },
  {
    id: "partner_contact_share",
    active: true,
    noticeVersion: "v3",
    allowedActions: ["share"],
    allowedRecipients: ["approved-partner"],
  },
];

const choices: ConsentDecision[] = [
  {
    purposeId: "product_news_email",
    status: "granted",
    noticeVersion: "v3",
    effectiveAt: "2026-10-01T09:00:00Z",
  },
  {
    purposeId: "partner_contact_share",
    status: "not_granted",
    noticeVersion: "v3",
    effectiveAt: "2026-10-01T09:00:00Z",
  },
];

describe("granular consent", () => {
  it("allows email under its own approved purpose", () => {
    expect(() => assertConsentScope(
      { purposeId: "product_news_email", action: "email" },
      choices, purposeRules,
    )).not.toThrow();
  });

  it("does not inherit consent across purposes", () => {
    expect(() => assertConsentScope(
      {
        purposeId: "partner_contact_share",
        action: "share",
        recipientId: "approved-partner",
      },
      choices, purposeRules,
    )).toThrow();
  });

  it("does not allow a different action under the email purpose", () => {
    expect(() => assertConsentScope(
      { purposeId: "product_news_email", action: "profile" },
      choices, purposeRules,
    )).toThrow();
  });
});
```

This is an **educational unit test**. Evaluating a production system requires further testing of authentication, versioning, effective times, record/tenant permissions, actually transmitted data, concurrent updates, vendors, and applicable law. Passing unit tests alone does not prove consent is genuinely freely given or informed.

## 21. End-to-End Case Study: Learning Platform A and Partner B

### 21.1. Context

Platform A has features:

- Registering and tracking courses;
- Sending schedule notifications and enrollment confirmations;
- Sending emails introducing new courses;
- Using course-viewing behavior to personalize ads;
- Sharing emails and interest areas with partner B so B sends job invitations;
- Analyzing completion rates to improve courses.

Initially, A designed one checkbox "Agree to all activities above" and pre-ticked it. Engineering stored `user.accepted_terms=true`, then used that flag to enable all SDKs, email flows, and webhooks to B.

### 21.2. Issue Analysis

| Issue | Why Fix It | Alternative Design |
| --- | --- | --- |
| One checkbox for many purposes | Fails to reflect individual choices | Separate consent-based processing purposes |
| Pre-ticked selection | Silence cannot serve as consent where clear action is required | Initialize state to non-granted |
| Mixing learning service with marketing | Obscures voluntariness and basis | Analyze essential processing separately from optional marketing |
| Party B not clearly described | Learners unaware of recipient/purpose | Accurately disclose recipient, data, and scope |
| Single `accepted_terms` for all purposes | Cannot check or partially withdraw | Purpose registry and per-purpose current decisions |
| SDK runs prior to choice | Data may be collected outside conditions | SDK initialization gate and event controls |
| CRM receives periodic lists | Withdrawal cannot affect exported data | Recipient coordination, audits, and contracts |
| Analytics uses scores for marketing | Unassessed secondary purpose | Data lineage, purpose limitation, and pre-change review |

### 21.3. Implementation Plan

1. Separate **course delivery activities** from **consent-based optional purposes** after determining appropriate processing bases.
2. Provide clear choices for marketing email, personalized ads, and sharing with B; consider separating SMS if present.
3. Present data categories, purposes, controllers/recipients, and corresponding rights under law.
4. Store choices by `subjectRef + purposeId + scope + version`, with evidence and history.
5. Use server-side policy to restrict APIs, SDKs, ETLs, email workers, CRM webhooks, and exports.
6. Upon change/withdrawal, stop flows within effective scope and reconcile data and recipients.
7. Run negative tests: granting email A does not enable B; turning off ads does not block learning; old events do not recreate profiles.
8. Check analytics purpose: completion-rate reporting may rely on another basis/condition and minimal data; do not infer it from marketing consent.

### 21.4. Success Verification Criteria

- Learners can validly complete registration without being forced to choose independent marketing purposes.
- Each choice has a specific description and evidence of the corresponding action.
- Changing one purpose does not auto-enable or disable others.
- APIs and background services check effective scope rather than merely displaying toggles.
- Party B receives data strictly within permitted scope and has mechanisms to coordinate changes per obligations.
- Data maps, retention schedules, privacy notices, and tests match the live system.
- A dashboard tracks pending decisions, failures, and shared data needing handling.

## 22. Privacy Impact Assessment and Change Governance

Separating choices should not be checked only at the end of development. Embed it into **Privacy by Design** and change management workflows.

Especially consider an impact assessment when:

- Collecting deeper behavioral, location, or sensitive data for personalization;
- Joining academic scores with recruitment, financial, or advertising sources;
- Adding partners receiving personal info for independent purposes;
- Shifting from aggregate reporting to individual-level profiling;
- Using AI models to predict behavior or make decisions with significant impact;
- Expanding the platform to children or multiple jurisdictions;
- Being unable to guarantee choice updates/withdrawals on third-party systems.

An assessment record should cover: purpose, legal basis and conditions, data, subject groups, party roles, risks to rights, lower-data alternatives, choice design, withdrawal mechanisms, retention/deletion, residual risks, and approvers.

### 22.1. When Do Changes Require Re-Evaluating Consent?

| Change | Response |
| --- | --- |
| Rewording for clarity while keeping scope unchanged | Check notice version and legal requirements; do not assume a new scope |
| Adding location data to advertising purpose | Re-evaluate necessity, basis, notice, and consent where applicable |
| Adding an independent partner receiving data | Review new purpose/recipient and separate consent requirement if needed |
| Switching a service provider processing on instructions | Review processor, contract, data transfers, and legal transparency |
| Adding SMS channel to an email campaign | Evaluate contact conditions and separate channel choice |
| Merging two purposes to simplify UI | Check whether independent choice capability is lost |
| Retiring a purpose | Stop collection/sharing, handle remaining data, and reconcile |
| Law or target audience changes | Review bases, consent design, and rights workflows |

**Never auto-enable a new purpose for existing users** merely because they accepted a checkbox under a previous version.

## 23. Common Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| "Consent to all purposes" | No independent choice | Split by meaningful purposes |
| "Accept ads to study" | May fail voluntariness | Separate valid learning functions and independent purposes |
| "No reply means consent" | Fails active consent requirements | Record granted only on valid action |
| "User accepted terms of service" | Terms do not replace purpose-specific consent | Design separate notice/choices where applicable |
| "One `consent=true` variable suffices" | Unknown scope, version, evidence | Registry and per-purpose state |
| "Can swap purposes in backend" | Expands usage beyond choice | Review new purpose, conditions, and consent when needed |
| "Withdrawing consent deletes whole account" | Mistakenly breaks other valid activities | Manage rights by purpose and exceptions |
| "Flipping toggle stops all services" | Workers/SDKs/processors still active | Enforce at point of use, propagate, and reconcile |
| "Sent request to CRM so we're done" | Unknown if CRM applied it | Track recipient status and proof |
| "Default on so fewer skip" | Turns silence into consent | Default to disallowing ungranted consent-based processing |
| "Every purpose needs a checkbox" | Misleads about basis of essential operations | Analyze lawful basis separately before designing |
| "Small refuse link at bottom is voluntary" | Pressuring, inaccessible design | Balanced, understandable, easy-to-use UI |
| "Just bump notice version" | New version does not authorize new scope | Approve, check permissions, and re-ask if needed |
| "Hashed email can serve any purpose" | Hashing may not anonymize; still linkable | Analyze actual data and purpose |
| "Keep consent audit forever to be safe" | Creates unbounded new personal data store | Minimal evidence, access limits, separate retention |

## 24. Checklist for Implementing Purpose-Separated Consent

- [ ] Identified processing activities, specific purposes, and separate bases/conditions under applicable law.
- [ ] Built consent choices only for activities requiring or appropriately based on consent; no mis-mixing of other processing.
- [ ] Every purpose needing separate choice can genuinely be accepted/declined independently.
- [ ] No forced consent to out-of-scope purposes to continue valid services.
- [ ] Purposes described in plain language; includes data types, parties involved, rights, and necessary details.
- [ ] No pre-ticked boxes or silence used as consent proof for activities needing affirmative action.
- [ ] Balanced design for refusal and change/withdrawal choices under applicable rules.
- [ ] Checked accessibility: keyboard, screen readers, control sizes, colors, translations, and mobile devices.
- [ ] Purpose registry has stable IDs, owners, data scopes, recipients, versions, and approval flows.
- [ ] Current decision is keyed by subject–purpose–scope with effective timestamp, never a global flag.
- [ ] Consent ledger holds necessary evidence without excessive data or missing retention limits.
- [ ] Mechanisms exist to apply changes across APIs, SDKs, jobs, queues, ETLs, CRMs, and relevant processors.
- [ ] Marketing send jobs verify effective state at point of use or via an equivalently reliable mechanism.
- [ ] Asynchronous events carry versions, handle idempotency and retries, and prevent decision rollbacks.
- [ ] Pre-release checks catch purpose expansion, added recipients, data fields, or new channels.
- [ ] Tests cover accepting A while declining B and continuing valid service usage.
- [ ] Tests cover withdrawing A without losing data of B that has independent valid processing conditions.
- [ ] Tests cover data recreated from events/backfills/restores after scope ended.
- [ ] Deletion/restriction workflows and subject rights trace by purpose, copies, and recipients.
- [ ] Discrepancies, exceptions, and evidence gaps have assigned owners.

## 25. Self-Test Questions and Exercises

### Questions

1. Why is an "agree to all" checkbox unsuitable when covering multiple independent purposes?
2. Is a checkbox needed per database column or per microservice? State criteria for choosing meaningful granularity.
3. What is the difference between **purpose**, **processing basis**, and **email/SMS channel preference**?
4. Under Article 9 of Law 91/2025/QH15, why cannot silence be treated as consent?
5. Why should processing to operate a course not be bundled with marketing consent?
6. A learner consents to platform promotional emails but refuses sharing contact info with partners. How must APIs and CRMs behave?
7. Why is `user.consent=true` insufficient to verify consent status?
8. Which components must be synchronized when a learner withdraws effective consent for personalized advertising?
9. An email-sending worker was scheduled earlier. What state check is needed to avoid sending out of scope?
10. A purpose changes from "A's newsletter" to "sharing with A and B". Can old consent be inherited automatically?
11. Can a consent ledger contain personal data? Which fields need protection?
12. Why does withdrawing advertising consent not automatically require deleting all transaction records immediately?
13. When must additional requirements for children or sensitive data be assessed?
14. Are passing backend unit tests enough to prove consent UX is freely given? Why?

### Practical Exercise

Suppose an online learning platform has four processing functions:

- Sending schedule alerts and course results;
- Sending emails introducing the platform's advanced courses;
- Using lesson-viewing history to personalize ads;
- Transferring emails and interested courses to recruiting partner B.

Currently, the system uses one pre-checked `allow_all` checkbox, a `user_preferences` table containing only `user_id` and `consent`, and a nightly job exporting lists to the email provider and B.

Redesign the system:

1. Analyze **which purposes may require consent** and which activities need evaluation under other bases; state what information is missing to conclude.
2. Draft **four purpose registry rows** and propose a UI for purposes needing independent choices.
3. Sketch a **consent ledger** with versions, timestamps, events, and evidence without over-collecting data.
4. Design APIs to read/write state, worker enforcement, and B's webhook.
5. Write **at least six test cases**: no optional choice, consenting only to email A, declining B, withdrawing while a job is queued, out-of-order events, and purpose version changes.
6. Describe which data must stop being used, be deleted, restricted, or may be retained under independent conditions when a learner withdraws ad consent.
7. Identify evidence proving the learner's choice took effect across systems, even if B has not yet confirmed the change.

**Evaluation criteria:** The solution must distinguish **purpose from basis**, allow genuinely independent choices, avoid forcing out-of-scope consent, capture per-purpose evidence, and enforce changes at data usage points.

## 26. Key Takeaways and Reference Materials

- **Each consent-seeking purpose needs its own meaningful choice.** Do not bundle operational, marketing, behavioral analytics, and partner-sharing activities into one decision when they require separation.
- **Purpose-specific consent is not a checkbox per column.** It must be sufficiently specific, understandable, and enforceable.
- **Not all data activities rely on consent.** Assess legal conditions first, then determine suitable UX.
- **Do not treat silence, default choices, or unrelated actions as consent** where law requires an explicit action.
- **Consent is a versioned, evidenced state.** A `true/false` flag cannot distinguish purposes, scopes, and changes.
- **Withdrawal or change must take effect across all flows**, including SDKs, delayed jobs, CRMs, processors, and related copies.
- **Privacy by Design starts with naming purposes.** Collect less data, share less, reduce copies, and separate choices from the start of design.

**Official Sources to Cross-Reference When Applying:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2025-qh15-45578-57730?format=pdf), especially Article 9 on consent, Article 10 on withdrawal requests, and Article 19 on cases not requiring consent (Official Gazette of the Government of Vietnam).
2. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/), especially Articles 4(11), 6, 7, 8, and provisions on transparency, rights, and purposes (EUR-Lex).

This lesson is an **academic and system-design guide**, not a legal conclusion for any specific enterprise. During implementation, verify current texts, sectoral laws, jurisdictional scope, and real-world conditions.

The final question when reviewing a consent screen: **"If a user wants purpose A without purpose B, can they understand, choose, and change independently—and does the system genuinely respect that decision everywhere data is used?"**
