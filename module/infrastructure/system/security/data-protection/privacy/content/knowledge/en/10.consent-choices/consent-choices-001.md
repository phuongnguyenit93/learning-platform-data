# What Is Consent?

In the **Consent and Choices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, **consent** is a central concept when an organization wants an individual to actively accept a personal data processing activity. However, consent is neither a "button labeled Agree" nor a blank check allowing any data to be used for any purpose.

For example, a learning platform needs to record lesson completion status to operate a course, wants to send newsletters about new courses, and also plans to analyze behavior to personalize advertising. These three activities have different purposes and conditions. **It must never be assumed by default that because a learner agreed to the terms of use, all data processing activities have been validly consented to.** Conversely, it should not be claimed that every personal data processing activity in every circumstance must rely on consent: the legal basis and conditions for processing must be determined under applicable law.

This lesson explains consent in the context of privacy protection across the data lifecycle: from purpose specification and collection minimization to transparent notice, data subject choices, recording evidence, withdrawing consent, sharing, retention, deletion, and privacy impact assessments (PIA/DPIA) under **Privacy by Design** principles.

> **Core Principle:** When consent is the basis used, it is necessary to ensure the individual concerned understands **who they are consenting to, what is being done, with what data, for what purpose, whether they have a genuine choice, and how to change or withdraw it**. The system must enforce that choice, not merely store a checkbox.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what consent is and distinguish it from **privacy notices**, **acceptance of terms of use**, **proxy authorization**, and **other privacy choices**.
2. Analyze the characteristics commonly used to evaluate meaningful consent: **freely given, specific, informed, unambiguous expression of will, and demonstrable**, in accordance with the requirements of the applicable legal framework.
3. Know when to question whether **another processing basis** applies, rather than defaulting to asking for consent for every feature.
4. Design consent and choice interfaces that are neither confusing nor coercive.
5. Describe the **consent lifecycle**: displaying information, choosing, recording, enforcing, changing, withdrawing, expiration, and re-evaluating when purposes change.
6. Build data models and technical workflows to synchronize choice states to APIs, SDKs, background jobs, and relevant recipients.
7. Identify sensitive scenarios involving children, sensitive data, behavioral profiling, third parties, and high-impact decisions.
8. Connect consent management with data subject rights, retention schedules, data deletion, and privacy impact assessments.

## 2. Defining Consent in Data Protection Terms

**Consent** is an expression of the data subject's will accepting one or more personal data processing activities **within a defined scope and under defined conditions**, when consent is recognized by applicable law and meets the corresponding requirements.

The key lies in the **meaning and conditions of the choice**, not the label of the UI control. A button labeled "I agree" is only meaningful if the content, timing, presentation, and enforceability of the choice meet applicable requirements.

### 2.1. Consent Is Not Synonymous with Every Kind of Confirmation

| User Action | Common Meaning | Does It Automatically Become Consent for Data Processing? |
| --- | --- | --- |
| Clicking "I have read the privacy policy" | Acknowledging that information was presented or read. | **Not automatically.** Notice is distinct from consent for a purpose. |
| Accepting terms of service | Agreeing to the conditions of service use. | **Not automatically.** All processing purposes should not be bundled into one general term. |
| Registering an account | Requesting the provision of a service. | **Not automatically for all purposes** such as advertising or out-of-scope sharing. |
| Enabling the option "Receive new course newsletters" | An active decision for the described type of communication. | **Can be consent** when the design meets the corresponding legal conditions. |
| Enabling the privacy mode "Do not personalize ads" | A choice to restrict how processing occurs. | May be an objection/opt-out mechanism or another choice right; **not necessarily consent withdrawal** in every system. |
| Granting OS camera permission | Granting the app technical permission to use the camera. | **Not sufficient by itself** to legitimize all collection, storage, or sharing of images. |
| A authorizing B to submit requests on A's behalf | Granting representative authority to B. | Authorization and consent for a processing purpose are **two different questions**. |

**Notice is an obligation to explain; consent is a type of choice.** Users can be clearly informed without consenting to an optional activity; or they may have clicked agree, yet missing or vague information requires re-examining the consent.

### 2.2. Purpose and Scope Are the Heart of Consent

The statement "You agree to let us use information to improve services and for other purposes" does not let users clearly know what happens. When designing consent, the following should be described understandably:

- **The entity or group of entities** that will process the data and relevant recipients when disclosure is required.
- **Specific purposes**, such as sending an optional newsletter, analyzing events for personalized recommendations, or sharing progress with an identified partner.
- **Categories of data** to be used: email, lesson status, interaction history, device identifier, inferred data.
- **Key actions**: collecting, recording, combining, analyzing, profiling, sharing, marketing, etc.
- **Consequences and choices**: where users can refuse, change, or withdraw; what activities will stop when they withdraw.
- **Timing and scope of validity** in context, including changes in purpose or material notice versions.

Meaningful consent is not "accepting an entire data lifecycle" but **a scoped decision**.

## 3. Attributes to Evaluate in Consent

Legal frameworks are not identical in terminology and conditions. Nevertheless, the questions below are often helpful for designing systems that respect self-determination; during implementation, specific applicable regulations must be cross-checked.

### 3.1. Freely Given: Can the User Refuse Without Pressure?

Consent can hardly be considered freely given if the user **has no genuine choice** or is placed at a disproportionate disadvantage when refusing an activity unnecessary for the service they are using.

Example: a learner wants to view an earned certificate but is forced to consent to receiving partner advertising before downloading the certificate. If advertising is unnecessary for issuing the certificate, forcing consent requires serious scrutiny of voluntariness.

Voluntariness is also affected by **power and dependency relationships**. In employee–employer, teacher–student, or specially protected subject contexts, a single click should not simply be treated as sufficient proof that the user faced no pressure.

**Design question:** if the optional purpose is refused, can the core functionality still be used under permitted conditions? Is the refusal choice genuinely respected?

### 3.2. Specific: Consenting to What?

Bundling independent purposes into an "agree to all" choice without appropriate granularity should be avoided.

Example of three purposes that should be considered separately:

1. **Sending new course newsletters** to email.
2. **Personalizing learning material recommendations** from learning events.
3. **Sharing learning-related data with advertising partners**.

A user may want learning material recommendations without wanting data sent to an advertising entity. Specificity helps reflect that choice.

**Note:** The required level of granularity and how purposes are categorized depend on applicable law and context. Simply having many toggles does not guarantee validity; the toggles must describe distinct, understandable, and enforced purposes.

### 3.3. Informed: Does the User Understand What Happens?

Presentation should be clear, timely, and appropriate for the audience. Technology buzzwords like "AI interaction optimization" do not replace explaining which data will be used and **the practical impact on the learner**.

Long content can be presented in **two layers**: a short summary at the point of choice and easily accessible detailed information. Hiding external sharing or profiling behind an ambiguous link must be avoided.

A person cannot make an informed choice when the purpose is obscured, key recipients are unclear, or significant consequences are not explained accordingly.

### 3.4. Unambiguous Expression of Will: Is There an Appropriate Affirmative Action?

When law requires consent via an affirmative action, silence, inaction, pre-ticked boxes, or continuing to use a page **may be insufficient**.

Examples of clearer design:

- The option is unchecked by default, and the user actively selects receiving newsletters.
- Both allow and refuse buttons for the optional purpose are clearly presented.
- The choice-recording interface is presented for a **specific purpose and notice version**.

**The appropriate form** depends on the processing type and applicable law; some cases may require a more explicit expression or additional conditions, especially for specially protected data categories or activities.

### 3.5. Demonstrable: Does the Organization Know a Valid Choice Exists?

When relying on consent, the organization needs a way to verify **who made the choice, for what purpose, at what time, based on what information, what the current state is, and whether it has been changed or withdrawn**.

Evidence requirements should not become an excuse to collect unnecessary identity documents. An authenticated internal identifier, a reference to the notice version, timestamps, and minimal state events can be used, combined with integrity controls.

**Event evidence alone does not prove legal validity.** A log entry `"user_clicked_accept = true"` does not answer whether the user was clearly informed, coerced, authorized to decide, or given a proper refusal option.

### 3.6. Able to Be Withdrawn or Changed When Applicable

When an activity relies on consent and law permits withdrawal, the system needs a mechanism for users to **change or withdraw** under applicable conditions. In many legal frameworks, withdrawing must not be harder than giving consent.

Withdrawal typically relates to **further processing**, and does not necessarily make all past processing automatically unlawful. At the same time, withdrawing consent **does not always mean requesting deletion of all data**, because other valid obligations or processing bases may exist. This must be clearly evaluated for each flow.

## 4. Consent Is Only One Part of Privacy Governance

A common mistake is designing every processing activity under a single consent panel, even tasks that may rely on another basis or be subject to other obligations under applicable law.

### 4.1. Processing Bases and Consent

A **processing basis (lawful basis)** is the reason or condition recognized by applicable law to perform a data processing activity. Consent may be one basis, but **cannot by default be the only basis in every case**.

Examples:

| Activity in the Learning Platform | Purpose | Question to Determine |
| --- | --- | --- |
| Recording lesson completion status | Operating the course, showing progress, issuing certificates. | Determine the processing basis for providing the feature and corresponding obligations, without automatically adding a consent popup for every write. |
| Sending new course newsletters by choice | Marketing via the described channel. | Check whether consent is the appropriate basis and the conditions for managing choices/marketing where applicable. |
| Analyzing behavior for deep personalization | Profiling or generating new outputs. | Assess purpose, data categories, basis, notice, choices, consequences, and rights. |
| Logging to prevent unauthorized access | Protecting accounts and systems. | Review obligations and appropriate basis; minimize logs, retention periods, and access permissions. |
| Retaining records under legal obligations | Meeting applicable regulations. | Do not assume users can withdraw consent to delete records that must be validly retained. |
| Sharing results with advertising partners | A new recipient and purpose. | Separately evaluate basis, sharing, transparency, data scope, and user conditions. |

The table above only suggests **analytical questions**; it does not conclude whether a specific activity must or must not rely on consent under a particular national law.

### 4.2. Having Consent Does Not Mean All Obligations Are Met

Even when an appropriate consent has been recorded, the organization must still fulfill other contextual obligations:

- Collect and generate **minimal data** for the stated purpose.
- Protect data in transit, at rest, and in use; restrict who can access it.
- Do not unilaterally expand to new purposes or new recipients.
- Maintain appropriate retention schedules and deletion/restriction processes.
- Support data subject rights and process requests.
- Review risks, especially involving sensitive data, children, profiling, or impactful decisions.
- Manage contracts and data recipients when transfers occur.

Consent cannot be used to "cure" an unnecessary collection system or a prohibited purpose.

### 4.3. When Users Refuse, Can Processing Continue?

This cannot be answered by a single blanket rule. One must determine **which activity, which purpose, which basis, and which rights apply**.

- For activities **truly based on consent**, processing for that purpose should not continue without appropriate consent or after withdrawal takes effect.
- For activities with **another validly determined basis**, processing may be subject to different conditions and rights. One should not arbitrarily switch bases after a user withdraws consent as a way to evade the choice made.
- In practice, multiple activities with different purposes and bases may operate on the same dataset; they must be governed **separately**.

## 5. Consent Differs from Privacy Choices and Data Subject Rights

**Privacy choices** is a broader concept: tools for users to adjust how their information is processed. A choice may be consent, but it may also be an objection, opting out of communications, a restriction request, profile visibility controls, or personal preference settings.

| Type of Control | Example | Point to Distinguish |
| --- | --- | --- |
| **Consent for an optional purpose** | Enabling receipt of course promotion emails. | Expresses permission for the described processing when consent conditions are met. |
| **Withdrawing consent** | Turning off a previously enabled newsletter option. | Updates consent state and stops the related purpose under applicable conditions. |
| **Opting out of communications** | Unsubscribing from promotional emails. | May overlap with withdrawing consent in a system, but is not legally identical by default. |
| **Objecting to / restricting processing** | Requesting not to use data for a particular activity. | Rights with specific statutory conditions; not merely inverting a consent checkbox value. |
| **Access / rectification / deletion requests** | Viewing, correcting, or deleting data under applicable rights. | Has its own verification workflow, scope, exceptions, and timelines. |
| **Visibility configuration** | Hiding a progress board from the community. | May be a product control, not necessarily a consent basis. |
| **Technical device permissions** | Allowing microphone, camera, location. | Does not replace notice, purpose, and data processing conditions. |

If a screen has multiple toggles, it should clearly state **which processing flow each toggle affects** and what kind of choice it represents. An "enhanced privacy" toggle is insufficient to express multiple conditional rights.

## 6. Designing Meaningful Consent Interfaces

### 6.1. Describing Purposes at a User-Understandable Level

Compare two ways of presenting information:

**Avoid:**

> "We use data to improve experience, enhance services, and serve partner purposes. By continuing, you agree to all necessary activities."

**Clearer for a specific purpose:**

> "Would you like to receive emails introducing new courses? If enabled, we use your email address to send this content. You can turn off this option in the Privacy section."

The second wording helps users identify the **purpose, primary data, channel, and action to change**. If in reality a provider sends emails or processes additional data categories, detailed information must accurately reflect those activities under applicable obligations.

### 6.2. Reducing Manipulative Choices (Dark Patterns)

Designs to avoid include:

- An unusually prominent agree button while refusal is buried across multiple screens.
- Fear-inducing wording: "If you do not agree, you will miss important opportunities" when unfounded.
- Pre-ticking boxes for optional purposes in contexts requiring affirmative action.
- Bundling marketing, analytics, and external sharing with essential functions into an inseparable button.
- Deliberately making withdrawal harder: requiring a support call or more information than consenting.
- Repeatedly popping up dialogs to cause fatigue until the user accepts.
- Using vague labels like "optimization" to disguise sharing data with advertisers.

**A pretty UI is not necessarily a consent-respecting UI.** Understandability, consistency, and the consequences of refusal must be tested.

### 6.3. Multi-Layered Transparency

An experience typically includes:

1. **Brief information right at the choice:** primary purpose and data categories.
2. **Easily accessible detailed information:** processing methods, recipients, retention, rights, and contact channels.
3. **Meaningful action:** accepting/refusing or choosing per purpose within an appropriate scope.
4. **Post-choice confirmation:** actual state and where to edit it.
5. **Downstream synchronization:** APIs, SDKs, and third parties only process according to valid states and conditions.

Do not wait until the user clicks agree to stop loading an SDK that performs collection inherently requiring prior choice. Flows must be tested **before choice, after refusal, after consent, and after withdrawal**.

### 6.4. Accessibility

Users need to be able to make choices via keyboard, screen readers, mobile devices, and appropriate languages. Toggles should have clear descriptive labels, distinguishable states, sufficient contrast, and understandable success/error feedback.

Inaccessible design can leave some individuals **unable to genuinely choose**. Users who need assistive interaction do not implicitly lose decision-making authority over their data.

## 7. Consent Lifecycle: From Display to Change

Consent is **a stateful history**, not an immutable boolean field. After a user makes a choice, the purpose, notice version, recipients, or representative status may change.

### 7.1. Business States

- **No valid choice yet:** insufficient evidence for a consent-based activity.
- **Granted within defined scope:** valid acceptance state exists for the relevant purpose and data.
- **Declined:** no consent for that purpose; the choice must be respected and not automatically flipped to granted.
- **Withdrawn:** previously granted, now withdrawn by the user under the applicable process.
- **Expired / needs re-confirmation:** conditions or scope have changed, and existing evidence no longer meets requirements.
- **Verification or request in progress:** cases requiring identity, representation, or synchronization checks; avoid enabling early before grounds are sufficient.

**Declined and never-asked states are not identical**, though in activities strictly requiring consent, neither should be interpreted as granted.

### 7.2. Illustrative Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> NotGranted: No appropriate consent yet
    NotGranted --> Granted: Authorized person actively consents
    NotGranted --> Declined: Declined
    Declined --> Granted: Actively makes valid choice change
    Granted --> Withdrawn: Withdrawn
    Withdrawn --> Granted: New valid consent
    Granted --> NeedsReview: Purpose / notice / basis changed
    NeedsReview --> Granted: Required conditions and choice completed
    NeedsReview --> NotGranted: Conditions for further processing not met
~~~

The diagram is a **reference implementation model**, not a legal state machine applied verbatim. An activity may have to stop as soon as withdrawal takes effect, while handling copies and deletion requests follows its own schedule.

### 7.3. Consent Should Bind to Purpose, Not Just Account

If only a **consent=true** field is stored on a user, the system does not know whether that person consented to newsletters, behavioral analytics, or partner sharing.

An illustrative choice unit can be defined by:

- **Subject:** the person the data relates to.
- **Purpose:** the specific purpose being evaluated.
- **Controller/recipient context:** the relevant organization or recipient scope.
- **Notice/version:** the information displayed when the user made the choice.
- **Action/time:** grant, decline, withdraw, and timestamp.
- **Current state:** the state enforced during processing.
- **Actor/authority:** who acted, and whether representative authority applies when appropriate.

A person may consent to purpose A while declining B. Today's choice may supersede an earlier choice, but **decision history** must be protected and retained as needed to prove the state at any point in time.

## 8. Designing Consent Evidence and State Storage

### 8.1. Illustrative Data Sample

~~~yaml
consent_decision:
  decision_id: cd_2026_00042
  subject_id: learner_742
  actor_id: learner_742
  authority_type: self
  purpose_id: optional_course_newsletter
  processing_scope:
    data_categories:
      - contact_email
    action:
      - send_course_marketing_email
  notice:
    version_id: privacy_notice_v3
    language: vi
    content_reference: controlled_notice_archive
  action: granted
  recorded_at: 2026-11-30T02:00:00Z
  channel: authenticated_privacy_center
  effective_state: granted
  validation:
    status: accepted_by_policy_engine
    policy_version: consent_policy_v5
  evidence_retention_ref: approved_consent_audit_schedule
~~~

This is an **illustrative structure**. It does not prove that the action described is valid in a real case, nor does it itself dictate a permitted retention period. The system must protect identifiers, timestamps, evidence, and notice version content, while considering **minimization** of evidence data.

### 8.2. Recording Change Events and Computing Current State

A model may store **sequential events** (granted, declined, withdrawn, review_required) and a **current state** for fast checks. However, it must ensure:

- Each event links to the right subject, purpose, and actor.
- Reliable ordering prevents an older grant event from overwriting a newer withdrawal.
- Records cannot be arbitrarily altered by unauthorized systems or staff.
- Consuming systems know the state version and the action to take.
- Event synchronization includes error handling, retries, and consistency checks.
- When state is unclear in a consent-dependent activity, the system does not default to "allow".

**Do not** store full copies of identity documents merely to confirm a toggle by a logged-in user when an appropriate, less intrusive proof exists.

### 8.3. Reference Synchronization Flow

~~~mermaid
flowchart TD
    UI["User changes choice"] --> AUTH["Verify actor and purpose"]
    AUTH --> VALID["Check conditions and scope"]
    VALID --> STORE[("Consent decision store")]
    STORE --> EVENT["Emit state update event"]
    EVENT --> API["APIs / business services"]
    EVENT --> SDK["SDK / analytics controls"]
    EVENT --> CRM["Marketing / notification lists"]
    EVENT --> VENDOR["Relevant recipients when applicable"]
    API --> AUDIT["Verify enforcement state"]
    SDK --> AUDIT
    CRM --> AUDIT
    VENDOR --> AUDIT
    AUDIT --> REPORT["Completion status / exception handling"]
~~~

Choice data only needs to reach **relevant services**. Do not broadcast entire personal profiles over an event bus when only subject ID, purpose ID, and state are needed.

## 9. Enforcing Consent State at Processing Time

### 9.1. Do Not Check Only in the UI

Hiding a button after a user declines **does not stop** background tasks, SDKs, ETL jobs, or vendors from continuing to process. Checks must be implemented where data is actually collected, generated, sent, or used.

For example, if a user declines optional behavioral analytics falling under mandatory consent scope, the app should not initialize the collection SDK for that purpose before confirming a valid state.

### 9.2. Purpose-Check Pseudocode

~~~text
function mayProcessPersonalData(subject, purpose, action, dataScope, now):
    policy = lookupApprovedProcessingPolicy(purpose)

    if policy is missing:
        return REVIEW

    if not policy.permits(action, dataScope):
        return DENY

    if policy.requiresConsent:
        decision = getCurrentValidConsent(subject, purpose, now)
        if decision is missing or decision.state != GRANTED:
            return DENY

    if otherApplicableRestrictionsBlock(subject, purpose, action):
        return DENY_OR_REVIEW

    return AUTHORIZE_SCOPED_PROCESSING
~~~

**The condition `policy.requiresConsent` cannot be chosen by the client.** It must be configured from a processing-basis assessment under applicable law. Pseudocode does not replace determining when consent is required, objection/restriction rights, sensitive data, or other legal conditions.

### 9.3. Synchronization and Handling State Desync

Scenario: a user withdraws at 09:00, but a notification job read the old consent at 08:59 and is scheduled to run at 09:05.

The design must determine:

1. **A final check point** before actions like sending an email or transmitting data.
2. How new states propagate to queues, schedulers, and workers.
3. Mechanisms to cancel, stop, or filter already-queued tasks.
4. Handling network errors and unknown states without treating disconnection as permission.
5. Minimal logs showing processing events and errors for remediation.
6. Rules for handling out-of-order events and version checks.

Do not promise "instant sync across all systems" if the architecture cannot deliver it. Define operational targets, transitional safeguards, and incident handling appropriate to risk and applicable law.

### 9.4. Do Not Apply Consent as a Filter After Over-Collection

If a system collects behavioral events first and deletes records later upon noticing the user declined, processing contrary to the choice scope may already have occurred. **Block at the collection point or before relevant processing**, not merely by filtering output data.

## 10. Withdrawing Consent: Understanding Consequences Properly

**Withdrawal** is an essential part of consent management when this right applies. Users need to know what will stop, what may continue on another validly established basis, and how previously collected data will be handled.

### 10.1. Four Questions After Withdrawal

1. **Which purpose stops?** Example: stop sending further new-course newsletters.
2. **Which systems must receive the signal?** Sending APIs, email lists, scheduled jobs, SDKs, partners.
3. **How are existing data and copies handled?** Consider purpose, other valid bases, retention obligations, deletion schedules, and specific rights.
4. **What confirmation does the user receive?** The new state, impact on optional features, and channels to exercise related rights.

### 10.2. Withdrawal Is Not a "Delete Entire Account" Button

For example, A withdraws consent to receive marketing emails. The organization must stop processing for that purpose under applicable conditions, but may still need to retain transaction information or valid progress to operate the course and fulfill related obligations. Conversely, record-retention needs cannot be used to continue sending ads contrary to the new state.

**Do not silently switch processing bases** after A withdraws merely to sustain the very activity the user controlled via consent; bases and purposes must be properly established from the start, not abused to circumvent rights.

### 10.3. How Long Should Withdrawal Evidence Be Retained?

Choice evidence may be needed to prove an activity was stopped, resolve disputes, or meet obligations. However, it is also the user's personal data and requires **an appropriate purpose, access control, retention schedule, and deletion**. Do not automatically keep full choice histories indefinitely.

## 11. Consent When Purposes Change

A valid consent for purpose A does not automatically cover purpose B.

For example, a learner agrees to receive **emails about new courses**, but the platform later wants to share progress history with an advertising entity to personalize campaigns. Sharing and personalization are different activities from sending email newsletters.

The process should:

1. Identify the new processing purpose or scope.
2. Cross-check original notice and choice evidence.
3. Assess relatedness, appropriateness, processing basis, risks, and rights under applicable law.
4. Determine whether new information and a new choice/consent are required.
5. Update notice versions, system configurations, recipients, and retention schedules.
6. Deploy only within the approved scope and conditions.
7. Record decisions and trigger re-review if activities continue to change.

**Do not automatically treat a privacy policy edit as new consent**, especially if users have not been given an appropriate choice for expanded processing.

## 12. Special Situations: Children, Representatives, Sensitive Data

### 12.1. Children and Minors

Depending on applicable law, activities involving children may require special conditions regarding **age, capacity for self-determination, parental/guardian or representative roles**, how information is provided, and best-interest assessments.

There is no universal age threshold or formula valid for every country and data type. A parent paying tuition does not automatically have the right to approve all profiling, advertising, or sharing of the child's data.

Design questions:

- Who has authority to make choices in this **context, age, and activity**?
- What data is collected, and are inferred labels created about the child?
- Can the goal be achieved without excessive tracking?
- Does the child have the right to age-appropriate explanations or participation in decisions?
- How to verify authority without collecting excessive documents?
- When representative roles change, do old choices remain valid?

### 12.2. Authorized Representatives

**Representation or authorization** and **consent for a processing activity** are two separate layers:

- Verify whether **the actor** has authority to make choices on behalf of the subject for that exact purpose.
- Verify whether **the consent content** meets applicable conditions.
- Delegated permission to "view progress" does not automatically include permission to "consent to sharing for advertising".
- If authority expires, future action permissions must be re-evaluated.

Knowing the data subject's password should not be treated as proof that someone is authorized to consent on their behalf.

### 12.3. Sensitive Data or Activities

When processing sensitive data, inferring sensitive attributes, conducting continuous tracking, or making automated decisions with major impact, regulations may impose **stricter consent conditions and safeguards**, or restrict the activity even with consent.

For instance, predicting health status from online study hours may be inaccurate and cause privacy harm. One cannot rely on a generic checkbox to allow inference and use that label for discrimination.

### 12.4. Dependency Relationships or Power Imbalances

In contexts involving employees, learners dependent on grades/access, or individuals needing assistance, one must consider **genuine ability to refuse and the consequences of refusal**. If consent cannot be freely given in that context, the organization should not use a button to mask the problem.

## 13. End-to-End Example: Privacy Settings on a Learning Platform

Suppose a platform has four activities:

- **A — Progress and certificates:** recording lesson status to operate the service.
- **B — Course newsletter:** sending emails introducing new learning content.
- **C — Personalized material recommendations:** using learning events to offer optional suggestions.
- **D — Sharing behavior with ad partners:** transferring certain learner-related data externally for ad segmentation.

This is a **hypothetical scenario**. The organization must determine the processing basis, choice rights, and conditions for **each activity** under applicable law, rather than concluding all rely on consent.

### 13.1. Purpose-Based Decision Matrix

| Activity | Why Does the Data Exist? | Consent / Choice Question | Prominent Risks |
| --- | --- | --- | --- |
| A: Progress | Display results and issue certificates. | Determine appropriate basis; do not automatically bundle with optional purposes. | Over-recording, grade exposure, over-retention. |
| B: Newsletter | Learners want to know about new courses. | If based on consent, is there active choice and clear withdrawal? | Sending after refusal, third-party email lists. |
| C: Personal recommendations | Suggest suitable lessons from history. | Assess data scope, basis, transparency, rights, and consequences; is consent appropriate? | Micro-tracking, inaccurate inferred results. |
| D: Partner ads | Target or measure ad effectiveness. | Different purpose and recipient; assess appropriate conditions, choices, contracts, and sharing. | Behavioral profiling, loss of control, cross-source linking. |

### 13.2. Illustrative Interface Design

~~~text
PRIVACY SETTINGS

[ ] Receive newsletters about new courses via email
    Use my email to send course introductions.
    Can be turned off here under applicable conditions.

[ ] Allow personalized learning material recommendations
    Use the described learning events to suggest lessons.
    View details on data and inferred outputs.

[ ] Allow sharing described data with partners
    for personalized advertising purposes
    View recipient list and detailed information.

[View Privacy Notice]  [Save Choices]
~~~

The form above is **not a legal template to be copied verbatim**. Which choices require a consent mechanism, what level of description is required, and whether standard toggles suffice must be evaluated against applicable law and actual implementation. Do not deploy a flow unless the processing meets valid conditions.

### 13.3. Four Important Test Scenarios

**Scenario 1 — No interaction yet:** before a valid choice exists for a consent-based purpose, related SDKs and APIs must not perform consent-requiring processing.

**Scenario 2 — Refusal:** users can still use features not dependent on the optional purpose under applicable conditions; the system does not generate data or share for the refused purpose.

**Scenario 3 — Consenting to one purpose:** B is enabled, C and D remain off. Allowing B **does not automatically enable** C and D.

**Scenario 4 — Withdrawal after consenting:** generating sources and receiving systems receive the signal properly; scheduled jobs are handled according to rules; the system records the new state and reviews existing data/copies under relevant rights and conditions.

### 13.4. End-to-End Outcome Verification

~~~mermaid
flowchart LR
    USER["Learner"] -->|"Changes choice"| PORTAL["Settings Page"]
    PORTAL -->|"Verify, record state"| CONSENT[("Decision Store")]
    CONSENT -->|"Update message"| RULES["Processing Permission Checker"]
    RULES --> EMAIL["Newsletter Service"]
    RULES --> RECO["Recommendation System"]
    RULES --> ADS["Ad Integration"]
    EMAIL --> CHECK["Enforcement Verification"]
    RECO --> CHECK
    ADS --> CHECK
~~~

The diagram focuses on the **choice governance workflow**, not authorizing all three purposes. Each flow is only activated when an appropriate basis and conditions exist, of which consent is one option to evaluate.

## 14. Consent, Cookies, SDKs, and Third-Party Sharing

Some platforms use cookies, local storage, analytics SDKs, or pixels to record behavior. Depending on regulations and technology types, device access and data collection activities may be subject to **separate information and choice requirements**, alongside personal data protection rules.

Distinctions to make:

- **Storing or reading information on a device** may impose separate conditions in some jurisdictions.
- **Processing personal data received** is also subject to purpose, basis, rights, and retention requirements.
- Calling a tool "analytics" does not prove it is essential or exempt from choice requirements.
- An SDK supporting "consent mode" does not replace checking whether **actual data is sent prior to appropriate consent**.

### 14.1. Evaluating an SDK Before Use

| Question | Why It Is Needed |
| --- | --- |
| Which fields and identifiers does the SDK send? | Detect collection beyond purpose or account linking. |
| When does the SDK initialize? | Avoid processing before valid conditions are met. |
| Who receives the data and what do they use it for? | Review sharing, contracts, and recipient purposes. |
| Is there a data minimization or purpose-off mode? | Enforce choices and minimization. |
| Are there logs, retries, queues, or caches? | Check data persistence after users change choices. |
| Upon withdrawal, what stops and what remains? | Identify impact paths and copy-handling schedules. |
| Are there other processing locations or recipients? | Assess transfer conditions under applicable law. |

**Do not rely solely on vendor marketing materials.** Cross-check configuration, actual behavior, and contractual terms, and document any unverified items.

## 15. Consent in Managing Data Sharing, Retention, and Deletion

One consent decision can affect **multiple systems and derived data**. In design, connect consent with the **data flow map**, **data inventory**, and **data lineage**.

| Stage | Control Question |
| --- | --- |
| **Purpose specification** | What specific purpose and processing basis does each activity have? |
| **Collection** | Which data is needed, when is it collected, and are choice conditions met first? |
| **Data generation** | Are new features, profiles, labels, or predictions created within choice scope? |
| **Notice** | Can users understand and revisit the information they were shown? |
| **Use** | Does the processor verify purpose-specific state at the time of use? |
| **Sharing** | Which recipients depend on choices; how do contracts and change-notification flows work? |
| **Retention** | Do source data and consent evidence have separate, valid retention schedules? |
| **Rectification** | Incorrect source data causes incorrect inferences; who updates them? |
| **Withdrawal/deletion** | Which flows stop, which data needs deletion/restriction review, and which exceptions apply? |
| **Assessment** | Are there risks of coercion, fraud, inaccurate results, sharing, or inability to exercise rights? |

### 15.1. When Backups Exist

Backups may hold outdated consent states. After restoring a system from backup, there must be a way to **re-apply newer choices** and prevent the system from acting on expired states.

For example, B withdrew newsletter consent before last week's backup was restored. The system must not simply read the old snapshot and revert B to consented; it must reconcile against an authoritative decision source or use an appropriate state-recovery mechanism.

### 15.2. Consent Evidence Is Also Personal Data

Choice history may contain identifiers, timestamps, interaction channels, and representative data. It requires **purpose-limited access, security, retention, and disposal**; consent history itself should not be used to build new marketing profiles without an appropriate basis.

### 15.3. Do Not Conflate Consent with Deletion Requests

When a user withdraws consent and simultaneously requests deletion, **two processing tracks** should be opened or linked: stopping the consent-based purpose and evaluating the deletion request under applicable rights, scope, and exceptions. Merging them into a single flag easily leads to over-deletion or continued unauthorized use.

## 16. Risks and Signs of Misimplementation

### 16.1. "Cosmetic" Consent

An app shows a toggle to turn off analytics, yet the SDK still sends all events. Users are given the impression they control their data while actual processing never changes.

**Fix:** test network flows and receiving systems before and after choices within authorized scope and environments, block at the collection point, and log and fix discrepancies.

### 16.2. Unintended Consent Reset

Logging in on another device resets consent status to enabled by default, overwriting a withdrawn choice.

**Fix:** use consistent subject/purpose state; distinguish local settings from effective decisions; do not treat switching devices as new consent.

### 16.3. Someone Else's Consent Authority

Someone permitted to view a child's progress or authorized to receive a certificate sees consent buttons on the subject's behalf and turns on advertising options.

**Fix:** separate roles, verify authority per action and purpose; do not infer consent authority from data read access.

### 16.4. Consent Does Not Cover New Purposes

An email newsletter is expanded to behavioral profiling and sharing with ad partners, yet the system retains the old consent status.

**Fix:** purpose-change review workflow, notice versioning, and evaluating whether new choices must be obtained before expanding activities.

### 16.5. Withdrawn, Yet Data Continues Through Background Jobs

A task scheduled before withdrawal continues exporting data to a recipient hours later.

**Fix:** verify state immediately before conditional processing, propagate withdrawal events, cancel/check queued tasks, and handle sync errors.

### 16.6. Excessive Evidence Recording

To prove consent, the system stores full IP addresses, ID card photos, device fingerprints, and detailed records indefinitely despite no verified need.

**Fix:** design minimal evidence, link to controlled notices, restrict viewing permissions, and apply appropriate retention schedules.

## 17. Privacy Impact Assessment for Consent Systems

A consent system can itself become a **concentration point for sensitive data about user choices and activity**, while also governing where data is sent. Therefore, impacts must be reviewed during design, especially involving:

- Sensitive data categories or individuals needing special protection.
- Large user scale, numerous recipients, or multiple processing regions.
- Continuous behavioral tracking, profiling, or predictions with potentially significant consequences.
- Automated decision-making based on consent states that is hard to verify.
- Complex synchronization architectures with multiple caches, background jobs, or partner feeds.
- Risks of UI manipulation, coerced choices, or account takeover.
- Cases where transferred data is hard to recall or difficult for exercising rights.

### 17.1. PIA/DPIA Question Framework

| Assessment Item | Question |
| --- | --- |
| **Purpose** | Which processing depends on consent, and are the purposes specific? |
| **Basis/conditions** | Have applicable laws and requirements for specific activities been verified? |
| **Voluntariness/transparency** | Do users have genuine choice and understand content and consequences? |
| **Power/vulnerable groups** | Are children, represented individuals, or dependency contexts involved? |
| **Collected data** | Can fewer types, less granularity, or shorter durations be used? |
| **Enforcement** | Does the state properly block APIs, SDKs, jobs, and partners? |
| **Change/withdrawal** | Can it be exercised and reliably synced, avoiding stale states? |
| **Retention/deletion** | How are evidence, source data, inferred outputs, and copies handled? |
| **Incidents/auditing** | Can out-of-state flows be detected and remediated? |
| **Residual risk** | Who approves, what additional safeguards are needed, and when to re-review? |

Whether a PIA/DPIA is mandatory, its thresholds, and its procedures depend on **law, scale, and actual circumstances**. This table is a learning tool and does not replace specialist assessment.

## 18. Practice Questions

### Scenario A — "Clicking Continue Means Consent"

A learning page displays: "Continuing to use the website means you agree to all behavioral tracking for advertising," with no clear refusal button. The system initializes the ad SDK as soon as the page opens.

**Question:** What needs to be examined?

**Hint:** Voluntariness, specificity, informed notice, and expression of will under applicable law; whether the SDK processes before an appropriate choice; whether bundling purposes and recipients is valid; refusal/withdrawal capability and technical controls.

### Scenario B — Course Registration Equals Receiving Ads?

A learner creates an account to take a final exam. Receiving news about new courses is pre-checked on the form and cannot be unchecked.

**Question:** Can this be used as consent evidence for advertising?

**Hint:** It cannot be treated as sufficient evidence. Examine voluntariness, expression of will, ability to separate purposes, and legal conditions. Registering for a course does not automatically extend to marketing.

### Scenario C — One Choice for Three Purposes

An app has a single "Better personalization" toggle that simultaneously enables newsletters, material recommendations, and sharing data with ad partners.

**Question:** How should the design be fixed?

**Hint:** Explain each specific purpose, consider separating choices, examine recipients, data, consequences, and applicable bases; enforce each flow independently. Renaming the toggle is insufficient if the system still applies one decision to all activities.

### Scenario D — Consent Withdrawn, Job Still Sends

A learner turns off newsletters at 09:00. A pre-scheduled job sends emails at 09:10 because it pulled the subscriber list at 08:00.

**Question:** Which controls are missing?

**Hint:** State check at action time, synchronization with the scheduler, handling queued tasks, data versioning, and update error handling. Architecture fixes and withdrawal scenario verification are needed.

### Scenario E — One Purpose Has Another Basis

A learner declines promotional newsletters and demands deletion of all learning progress, including records that must be retained under valid obligations if applicable.

**Question:** Should everything be handled by a single `consent=false` flag?

**Hint:** No. Separate marketing purpose, progress data, and deletion request; examine each activity's processing basis, rights, exceptions, and statutory retention schedules. Do not use retention obligations to continue marketing, and do not promise unconditional deletion of every record.

### Scenario F — Parent Consenting on Behalf of a Child

Someone claiming to be a minor learner's parent wants to enable sharing full learning behavior with marketing partners. That person knows the child's email, but authority has not been verified.

**Question:** Are conditions sufficient to allow this?

**Hint:** Not yet determinable. Legal conditions regarding children, representative roles, the child's rights and interests, activity scope, data, and recipients must be examined; verify authority appropriately, avoid excessive evidence collection, and do not enable before conditions are met.

### Scenario G — Evidence Only Shows "true"

When auditing history, the team finds only a `"consent=true"` field, without knowing which screen was displayed, which purpose, who acted, or whether the user later withdrew.

**Question:** What is the system missing?

**Hint:** Missing purpose-based consent model, state and timestamp events, notice versions, actor tracking, and change handling. Minimal sufficient evidence must be designed and UI validity must also be verified.

## 19. Pre-Deployment Checklist

- [ ] Identified each **processing purpose** and applicable basis/conditions, without assuming all require consent.
- [ ] Purposes, data, recipients, and significant consequences are explained appropriately at the choice point.
- [ ] Evaluated voluntariness, specificity, expression of will, and consent proof requirements under applicable law.
- [ ] Users can refuse optional purposes without manipulation or confusion.
- [ ] Consent is separated by necessary purpose and scope; no global flag is used for all activities.
- [ ] Change/withdrawal mechanisms are clear and enforced across relevant systems.
- [ ] Handling exists for unknown states, out-of-order events, sync failures, and scheduled tasks.
- [ ] Consent-based features do not collect or process data before required conditions are met.
- [ ] Tested scenarios for **no choice yet, refusal, consent, change, withdrawal, and backup restore**.
- [ ] Technical controls separate business data access permissions from authority to make choices on behalf of the data subject.
- [ ] Separate assessments exist for children, representatives, sensitive data, and significant impacts if relevant.
- [ ] Reviewed SDKs, cookies/device technologies, vendors, and sharing flows appropriately.
- [ ] Minimal evidence recorded, logs protected, and purpose-based retention schedules defined.
- [ ] Source data, inferred outputs, caches, logs, exports, and partners have paths for deletion/restriction review when needed.
- [ ] A re-review process triggers when **purposes, recipients, data categories, impacts, or notice versions** change.
- [ ] PIA/DPIA and mitigations exist if risk or applicable regulations require them.
- [ ] Verification results and accountable owners are documented sufficiently for re-evaluation.

## 20. Summary

**Consent** is a way for an individual to express acceptance of personal data processing activities **within a defined scope and under defined conditions**, when it is the basis used and meets applicable legal requirements. It is **not** synonymous with having read a privacy policy, accepted terms of use, granted technical device permissions, or granted representative authority.

Meaningful consent requires examining **voluntariness, specificity, informed notice, unambiguous expression, and appropriate evidence**, along with change or withdrawal mechanisms where applicable. Most importantly, user state must **actually** govern data collection, generation, use, and sharing—not merely toggle a switch on a screen.

In **SECURITY_DATA_PROTECTION_PRIVACY**, consent management is part of **Privacy by Design** and the personal data lifecycle: purpose specification, collection minimization, transparent notice, choice and subject rights management, recipient limitation, bounded retention, conditional deletion/restriction, and impact assessment.

**The ultimate question is not merely "did the user click Agree?" but "did they understand, freely choose for the right purpose, and does the system genuinely honor that choice across the entire data lifecycle?"**
