# Withdrawing Consent

## 1. Why Is the Ability to Withdraw Consent a Core Part of Privacy?

When an individual permits an organization to process personal data for a purpose, that consent should not become an irreversible decision. **Withdrawal of consent** is an individual terminating the permission previously granted for a consent-based processing activity, within the scope of applicable law. A privacy-respecting system must allow exercising this decision through an understandable action and make the decision **take effect in actual processing flows**, not merely in the user interface.

For example, a learner enables the option to receive course newsletters. Later, the learner turns the option off. If the UI shows disabled yet the mail-sending service, email queue, or analytics SDK continues processing for the withdrawn purpose, the choice right has not been fully enforced.

In the **Consent and Choices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, the **Withdrawing Consent** lesson links directly to the data lifecycle: **purpose specification, collection minimization, transparent notice, Privacy by Design, managing sharing, retention, data deletion, data subject rights, and privacy impact assessments**.

### Learning Outcomes

After this lesson, learners can:

1. Explain the legal meaning and effective scope of consent withdrawal.
2. Distinguish **consent withdrawal** from **objection to processing, opting out of marketing, changing preferences, revoking device permissions, and deletion requests**.
3. Design a withdrawal mechanism that is **easy to find, easy to operate, non-pressuring, and free of unreasonable hurdles**.
4. Build a state model, choice-proof records, and backend processing-blocking controls.
5. Propagate withdrawal decisions to internal systems, queues, SDKs, processors, and relevant recipients.
6. Handle offline scenarios, multiple devices, different login sessions, sync failures, and in-flight jobs.
7. Determine what must stop, which data may require deletion/restriction, and which data retains a separate retention basis.
8. Create checklists, test scenarios, and PIA/DPIA screening criteria for consent-based processing flows.

> **Legal Note:** GDPR principles, such as Article 7(3), are used as clear examples. Vietnamese law and other frameworks have distinct rules on consent, withdrawal, notice, demonstrability, and accountability. Legal bases, timelines, or exceptions must not be equated mechanically across countries. This document guides reasoning and design; practical deployment decisions must rely on currently effective laws and each specific activity.

## 2. What Is Consent Withdrawal and When Does It Apply?

An individual may permit personal data processing for one or more specific purposes. If an activity **genuinely relies on consent as its processing basis or condition**, the individual needs a way to withdraw that consent in accordance with applicable law.

**Example:** A learning platform asks separately:

- Permission to send emails about course promotions.
- Permission to use completion history to personalize optional recommendations.
- Permission for certain measurement tools or storing/accessing device information when consent is required under applicable law.

A learner may withdraw one consent while keeping another. When withdrawing permission for promotional emails, the platform should not automatically delete the account or block lesson access if the two activities do not validly depend on one another.

### 2.1. Scope Is by Purpose, Not Just by Company

An organization may process an email address simultaneously for **login**, **academic notifications**, and **marketing**. If only the marketing purpose relies on consent and the learner withdraws marketing consent, related marketing activities must stop within the corresponding scope. Other activities may continue **if they have a separate valid basis and do not use data beyond their purpose**.

Therefore, the system must know **consent for which purpose, which data categories, which recipients, which notice version, and what the current state is**.

### 2.2. Do Not Turn a Right into an Excuse for Unnecessary Disadvantage

If a purely optional feature requires consent, the organization should not impose unreasonable consequences when users withdraw consent, such as locking the entire account merely because they do not want ads.

On the other hand, if a feature **genuinely cannot operate** without certain processing, withdrawing consent may render that feature unavailable. Clearly explain the functional impact and check the validity of choosing consent as the basis from the outset, without using threats to pressure users into keeping consent enabled.

## 3. Representative Principles Under GDPR Article 7(3)

Under **GDPR Article 7(3)**:

1. The data subject has the right to **withdraw consent at any time**.
2. Withdrawal **does not affect the lawfulness of processing based on consent before its withdrawal**.
3. Prior to giving consent, the individual must be informed of the right to withdraw.
4. Withdrawing consent must be **as easy as giving it**.

These four elements create requirements that are simultaneously **legal** and **product-and-system-design** oriented.

### 3.1. "At Any Time" and Operational Impact

Users should not be forced to wait until the end of a contract cycle, school term, or ad campaign to change their mind if the activity truly relies on consent withdrawable by law.

However, **the ability to receive the request immediately** and **when every downstream system completes the operation** are two operational problems that must be designed. Processing must stop per applicable obligations, and systems need controls for latency, queues, and technical errors. Never declare a single identical deadline across every legal framework.

### 3.2. No Retroactive Effect on Already-Lawful Processing

Suppose a learner consented to newsletters and received two emails before withdrawing. Today's withdrawal **does not automatically turn** those two previously validly sent emails into unlawful acts.

Yet this also **does not mean** the organization may continue sending new marketing emails or keep using data for the purpose based on the withdrawn consent. Distinguish:

- **Pre-withdrawal processing:** evaluated based on the basis and conditions at that time.
- **Post-withdrawal processing:** activities relying solely on withdrawn consent lose that basis.
- **Generated data:** deletion, restriction, or continued retention must be assessed under separate purposes and obligations.

### 3.3. "As Easy to Withdraw as to Give" Is a Testable UX Criterion

If one button click on a website suffices to consent, yet users must phone support, mail paper letters, or contact multiple departments to withdraw, that design shows signs of incompatibility with the ease-proportionality principle.

Not every journey must have the **exact same formal click count**; what must be evaluated are **practical barriers**: time, effort, verification method, discoverability, and whether delay or pressure occurs. When users consented without logging in, a withdrawal flow forcing creation of a new account is a signal needing review.

## 4. How Does Withdrawal Differ from Other Rights and Actions?

| Concept | Core Meaning | Typical Consequence | Note |
| --- | --- | --- | --- |
| **Consent withdrawal** | Terminates permission for consent-based processing | Stops future processing for related purpose; reviews stored data | Does not automatically render prior activity unlawful |
| **Objection to processing** | Exercises right to object for statutorily eligible bases/activities | May require stopping processing under corresponding conditions | Not identical to withdrawing consent |
| **Opting out of direct marketing** | Requests not to process data for direct marketing purposes | Stops processing for that purpose under applicable rules | Under GDPR, Article 21 has specific rules on objecting to direct marketing |
| **Deletion request** | Requests erasing personal data under statutory conditions | Deletes or applies valid exceptions | Not all data must be deleted immediately in every case |
| **Revoking device permissions** | Disables app access to location/camera/microphone | OS prevents certain subsequent accesses | Does not mean the vendor received a consent withdrawal for all purposes |
| **Unsubscribing from communications** | Stops a communication channel or purpose | Stops sending related newsletters | Must classify as withdrawal, marketing objection, or preference setting |
| **Stopping service use** | Terminates a relationship or feature | May trigger account-closure workflows | Does not automatically mean all consents were withdrawn across all services |
| **Editing preferences** | Changes a privacy configuration | May narrow or broaden processing | Configurations must reflect real choices, not merely UI changes |

### 4.1. Special Note on Direct Marketing

Under **GDPR Article 21(2)–(3)**, when an individual objects to processing for direct marketing purposes, personal data shall no longer be processed for such purposes. The right to object to direct marketing has its own legal structure, existing not only when activities rely on consent.

In product design, a "Stop receiving ads" button must fulfill the user's request and applicable law accurately, rather than debating internally that "the user invoked the wrong right type."

### 4.2. Withdrawal Does Not Automatically Delete the Account

Someone may no longer wish to use analytics cookies or personalization yet still want to study purchased courses. **Separate purposes and partition data** so one activity stops without disrupting independent activities that retain a valid basis.

### 4.3. Data Deletion Is a Subsequent Assessment

Under GDPR, consent withdrawal may connect to the right to erasure under Article 17(1)(b) **when there is no other legal ground for the processing**. However, further conditions and exceptions exist under Article 17. Never deduce "withdrawal equals deleting everything instantly," nor keep data indefinitely merely because it was once validly collected.

## 5. Prerequisite: Initial Consent Must Be Governed Properly

A good withdrawal mechanism cannot be designed if the organization does not know **what** the user consented to.

A consent record should enable answering:

- **Who** made the choice, or who held representative authority where appropriate?
- **Which purpose** was permitted?
- **Which data categories** and operations fall within scope?
- **Which recipients or recipient categories** are involved?
- **Which notice/content and version** were displayed?
- **Which timestamp, channel, and interaction** expressed the choice?
- Was the consent **freely given, specific, informed, unambiguous**, and compliant with applicable law?
- Was the user informed **how to withdraw**?

If only one shared "consented" flag is saved for all purposes, withdrawing marketing, analytics, and personalization independently becomes very hard.

### 5.1. Never Treat Silence as New Approval

Not withdrawing consent, ignoring emails, or closing a dialog does not prove the individual approved a **new purpose**. In particular, policy edits, added recipients, or transferring data to AI services do not implicitly fall inside old consent scope.

### 5.2. Never Tie Optional Consent to Unrelated Functions

A dialog reading "agree to continue studying" that includes ad analytics can raise voluntariness and specificity concerns. When building systems, split purposes and bases properly, giving users reasonable choices instead of turning withdrawal into a coercive tool.

## 6. Designing the Consent Withdrawal Experience

A good interface helps users **find, understand, and complete** consent withdrawal without needing to grasp internal system schemas.

### 6.1. Easy-to-Find Action Placement

Depending on context, place controls in:

- **Privacy Settings** inside the account.
- A **cookie/tracking preference center** easily reopened from the website.
- **Unsubscribe links** inside marketing emails.
- The **privacy screen** of mobile apps.
- Appropriate **support channels** when individuals cannot use self-service UI.

Do not place the agree button prominently on the first screen while burying withdrawal deep inside nested menus or requiring unnecessary offline actions.

### 6.2. Clear, Non-Pressuring Language

**Do:** "Turn off course promotion emails. You will still receive necessary notifications regarding your account and courses under applicable bases."

**Don't:** "Are you sure you want to miss every valuable opportunity? If you continue, we are not responsible for missed offers; please call our care center to complete."

The system may explain real functional effects of turning off a feature, yet must avoid fear-inducing messages, highlighted buttons pressuring re-consent, or needless confirmation loops.

### 6.3. Confirm Outcomes Accurately

After withdrawal, the UI must reflect what the system actually accepted:

- "Newsletter opt-out preference saved" once the authoritative state source updates successfully.
- "Unable to update due to connection error; please try again" when the system failed to record and cannot guarantee enforcement.
- Where downstream sync is required, execution status may be explained per workflows and applicable obligations, yet **never report full completion** if major flows continue processing.

### 6.4. Avoiding Dark Patterns

Risk indicators include:

- Brightly styled "Agree" button alongside hard-to-spot or deeply buried "Withdraw" controls.
- Defaulting options back on after an app update.
- Forcing users to explain why they are withdrawing as a mandatory condition when unneeded.
- Repeated nagging prompts designed to cause fatigue.
- Forcing new account creation despite prior consent having been given without logging in.
- Bundling multiple purposes into one toggle so partial withdrawal is impossible.
- Automatically re-enabling tracking SDKs in the next session after turning them off.

These practices can erode choice voluntariness and the practical effectiveness of withdrawal rights.

## 7. Separating Consent by Purpose and Channel

A simple data model may contain independent purposes:

| Purpose | Controlled Activity | What Withdrawal State Must Affect |
| --- | --- | --- |
| Promotional newsletters | Course introduction and promo emails | Mailing lists, queues, ESP/CRM, and segmentation systems |
| Optional personalization | Using study history for personal content suggestions | Feature pipelines, recommendation models, and caches |
| Optional analytics | SDK/events measuring behavior beyond required core | Event collection, queues, analytics, and processors |
| Optional cookies/device storage | Reading/writing device info under statutory conditions | Tag managers, scripts, cookies, SDKs, and downstream processing |
| Optional partner sharing | Transmitting info to a specific partner/purpose | APIs, exports, sync lists, and vendors |
| Consent-based research | Using datasets for described research goals | New collection jobs, further access, relevant recipients |

**Do not default to:** "withdrawing analytics consent = delete all security logs." Information security data may be processed on a separate basis, yet must have clear purpose, scope, and limits.

### 7.1. Multiple Devices, One Purpose

If a learner disables personalization on mobile and then logs in on desktop, account-level processing states must stay consistent when devices share that consent. If choice rights apply per **device or browser** and users cannot be identified, clearly explain choice scope, recovery behavior, and appropriate identifier linkage levels.

### 7.2. Consent for a Group of Recipients

If the initial notice limited sharing to a specific service or defined group of services, withdrawal mechanisms must ensure permitted flows stop accordingly. Do not use consent for one recipient to automatically forward data to another party with independent purposes.

## 8. State Model for Consent and Withdrawal

A system with only a true/false flag sometimes cannot govern flows properly: it must distinguish **no choice yet, permitted, withdrawn, applying decision, and sync status**.

### 8.1. Illustrative States

| State | Meaning | System Behavior |
| --- | --- | --- |
| NOT_SET | No choice evidence yet for consent-requiring purpose | Do not launch processing relying solely on consent |
| GRANTED | Valid, active consent exists for appropriate purpose and version | Allow only defined operations, data, and recipients |
| WITHDRAWN | Individual withdrew consent | Block new processing dependent on withdrawn basis |
| EXPIRED or INVALID | Consent expired or invalid in specific context | Do not rely on old state to continue processing |
| PROPAGATION_PENDING | Decision recorded at source while some targets process updates | Enforce blocking at authoritative decision points; monitor downstream |
| PROPAGATION_FAILED | Failed to apply at a target | Alert, retry, prevent improper processing, and open incidents if needed |

This is a governance model, not a legally mandated state list. **WITHDRAWN** is the individual's decision; technical sync status should be stored as a **separate state dimension** to avoid mistakenly treating consent as unwithdrawn merely because one partner has not acknowledged yet.

### 8.2. State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> NotSet
    NotSet --> Granted: Valid consent
    Granted --> Withdrawn: User withdraws consent
    Granted --> Expired: Validity conditions expire
    Expired --> Granted: New valid choice
    Withdrawn --> Granted: New valid, separate consent
    Granted --> Granted: Evidence update within same appropriate scope
~~~

Prevent **Withdrawn → Granted** transitions caused merely by page refreshes, device switches, SDK upgrades, or default configs. A new permission decision must satisfy validity conditions and carry separate evidence.

### 8.3. Withdrawal Is a Timestamped, Versioned Decision

One account may accumulate multiple choice-change events. For reliable sync, systems should use **monotonically increasing versions or trusted ordering**, rather than overwriting based solely on browser-supplied timestamps.

Example:

~~~text
Version 41: GRANTED marketing purpose
Version 42: WITHDRAWN marketing purpose
Version 43: GRANTED marketing purpose after new valid choice
~~~

An old version-41 event arriving late **must never overwrite** the version-42 withdrawal. If version 43 is genuinely valid, the system may re-apply processing within the corresponding **scope and timeframe**, without retroactively claiming the interval between 42 and 43 was permitted.

## 9. Designing Records Proving Consent and Withdrawal

Under GDPR Article 7(1), when processing relies on consent, the controller must be able to demonstrate the subject consented. To fulfill withdrawal rights and accountability, systems must also log state-change events appropriately **without building an excessive personal data store**.

### 9.1. Fields to Consider

| Field | Purpose | Minimization Note |
| --- | --- | --- |
| Subject reference | Links choice to right person or suitable ID | Use no broader identifier than needed |
| Purpose ID | Identifies the purpose | Versioned purpose catalog |
| Choice state | GRANTED/WITHDRAWN or equivalent state | Never bundle unrelated purposes |
| Effective time | When decision was validly recorded | Distinguish intake time vs. downstream sync |
| Notice/policy version | Knows what content was provided | Reference version; avoid copying full text into every record |
| Source/channel | Web, app, email link, support per valid flow | Keep only metadata needed for accountability |
| Evidence of action | Proof of action and scope | Avoid logging full IP, user agent, or surplus data when unneeded |
| Monotonic version | Prevents stale events overwriting | Order via trusted source |
| Propagation state | Targets that received decision | Never use sync status to deny withdrawal right |
| Retention policy | Proof retention duration/criteria | Separate retention schedule considering obligations and rights |

### 9.2. Illustrative JSON Sample

~~~json
{
  "subject_ref": "learner_ref_example_101",
  "purpose": "marketing_course_newsletter",
  "choice": "WITHDRAWN",
  "choice_version": 42,
  "accepted_at": "2026-11-30T03:00:00Z",
  "channel": "privacy_settings",
  "notice_version": "privacy-notice-v7",
  "propagation": {
    "primary_ledger": "APPLIED",
    "email_provider": "PENDING"
  }
}
~~~

Names, timestamps, and IDs in the example are mock values. This record **does not automatically prove** the email provider stopped: confirmation mechanisms or appropriate downstream send controls are required.

### 9.3. Do Not Erase Evidence to the Point of Failing to Prevent Re-Sending

If a user unsubscribes from newsletters and the organization wipes all choice traces completely, re-importing a marketing list from an older source might accidentally send them emails again. Retaining **a minimal restriction marker, suppression list, or state record** on an appropriate basis and duration may be necessary to respect withdrawal/objection decisions and prove compliance.

This is no excuse to keep entire marketing profiles: keep **strictly minimal information**, restrict purpose and access, and enforce reasonable retention schedules.

## 10. Enforcing at Processing Time: Beyond Saving a Checkbox

A common risk is having a `WITHDRAWN` flag in the backend while processing systems fail to check it. Proper mechanisms connect choice rights to **data processing authorization checkpoints**.

### 10.1. Purpose-Based Gate

~~~text
function mayProcess(subject, purpose, operation):
    policy = applicable_policy_for(purpose, operation)
    if policy.requires_consent:
        choice = authoritative_choice(subject, purpose)
        if choice != GRANTED:
            return DENY
    if not policy.other_conditions_satisfied:
        return DENY
    return ALLOW
~~~

This is conceptual pseudocode; production systems must account for consent scope, notice version, data categories, recipients, legal basis, and other statutory conditions. **Never use a global flag** to deduce all activities are permitted.

### 10.2. Check at Critical Points

- Before **collecting new events** for consent-based purposes.
- Before **sending** data to SDKs, APIs, or third parties.
- Before **building segments**, training/evaluating models, or running analytics tasks in the relevant scope.
- Before **sending marketing emails or notifications**.
- Before **reusing stored data** for a withdrawn purpose.
- Inside long-running jobs, include re-check points so execution does not continue under stale state.

The check mechanism itself must not turn into excessive new data collection. For instance, do not send a full user profile to the consent service when only a protected subject reference and purpose ID are required.

## 11. Withdrawal Flow from UI to Systems

~~~mermaid
flowchart TD
    A[Learner selects Withdraw consent] --> B[App sends appropriately authenticated request]
    B --> C[Consent service validates scope and writes new version]
    C --> D[Block new processing at decision point]
    C --> E[Emit choice-changed event]
    E --> F[SDKs and analytics pipeline]
    E --> G[Email/CRM provider]
    E --> H[Recommendation jobs]
    F --> I[Confirm enforcement or report error]
    G --> I
    H --> I
    I --> J[Monitor sync and handle related data]
    J --> K[Reconcile retention, deletion, and statutory rights]
~~~

Key point: **the authoritative state source** must update and new flows must be blocked appropriately, rather than waiting for every recipient to reply before considering the user's decision received.

### 11.1. Event-Driven Propagation

A technical event can include subject reference, purpose, new state, increasing version, and timestamp. Avoid placing emails, health info, access histories, or marketing payloads inside coordination events when unnecessary.

~~~json
{
  "event_type": "CONSENT_CHOICE_CHANGED",
  "subject_ref": "learner_ref_example_101",
  "purpose": "optional_analytics",
  "choice": "WITHDRAWN",
  "choice_version": 42
}
~~~

Events need source authentication, consumer authorization controls, safeguards against error-inducing duplicate delivery, and minimization of unnecessary user fields. Never grant every system blanket permission to exploit data from the choice-change stream.

### 11.2. Block Data Before Sync Completes

If connectivity to an email provider fails, the system should **prevent scheduling further sends or exclude withdrawn users from send sets wherever controllable**, alert, and retry synchronization. A "PENDING" status must never serve as an excuse to continue processing contrary to the user's choice where the organization still retains control.

## 12. Reliability of Consent Withdrawal Synchronization Systems

A distributed system faces **latency, duplicate events, network failures, scheduled jobs, cached states, and out-of-order updates**.

### 12.1. Mandatory Test Scenarios

| Scenario | Risk | Design Safeguard |
| --- | --- | --- |
| User withdraws right before campaign send | Email still goes out from locked list | Check suppression list/state prior to send; cancellation mechanisms where feasible |
| Worker processes stale GRANTED event after WITHDRAWN | Re-enables processing permission | Monotonic versions and sequence checks |
| Sync to vendor fails | Vendor keeps processing | Monitored retries, escalation, block at source |
| Duplicate WITHDRAWN event delivered | Side effects error out or duplicate records appear | Idempotency; design repeated withdrawals to remain safe |
| App offline during withdrawal | Backend lacks decision | Display accurate status; stop local collection where possible; safely send when reconnected |
| Consent cache still holds GRANTED | Processing relies on stale decision | Invalidation/versioning, suitable TTLs, and source checks for risky operations |
| Long-running job active after withdrawal | Continues processing in pipeline | Pin/re-check state at processing steps or periodic checkpoints |
| Multiple devices edit choices | State conflicts | Authoritative source and accountable decision ordering |
| User IDs merged or changed | Decisions fail to follow identity | Safe mapping and identity-migration testing |
| Vendor changes API | Sync silently fails | Contract tests, alerts, and confirmation checks |

### 12.2. Sent vs. Unsent Timing

If a marketing email was dispatched before withdrawal and prior processing was lawful, the email cannot be physically recalled from inboxes. However, **subsequent mailing lists, automations, and consent-based triggers** must be updated per applicable obligations.

For an analytics task in progress, establish a workflow identifying **what processing already occurred, what remains, retained data states, and whether intermediate data can/must be stopped or deleted**.

### 12.3. Design Favoring Withdrawal Decisions

When information conflicts across systems, never default to "if state cannot be queried, continue consent-based processing." Enforce a **fail-closed or pause** policy for activities valid only with consent, while ensuring security/contractual activities backed by other bases are not recklessly blocked.

## 13. Withdrawing Consent for Cookies, SDKs, and Tracking Technologies

In web/mobile environments, consent may involve storing or accessing information on devices and processing related personal data. Specific legal rules may stem from **data protection laws, dedicated cookie/device rules, or other statutes**, depending on country and technology.

### 13.1. Withdrawal Must Affect Live Code

When a user disables an optional tracking category:

1. Update authoritative state.
2. Do not activate corresponding scripts, pixels, SDKs, or tags in new sessions if processing conditions no longer hold.
3. Stop new collection/events in the active session where feasible and required by obligations.
4. Handle unsent queues and local data no longer needed under applicable conditions.
5. Coordinate stopping processing at vendors/recipients where relevant.
6. Review how existing cookies/identifiers and stored data must be handled under specific rules.
7. Test direct-to-vendor browser flows, not only backend flows.

### 13.2. Deleting Cookies Is Not Full Consent Withdrawal

Clearing cookies on a device can help stop some linking mechanisms, yet does not ensure prior data was erased on backends or third parties. Conversely, a user withdrawing consent in their account while analytics scripts keep running leaves the choice unenforced.

Control **future collection**, **device storage/access**, **backend processing**, and **lifecycle of previously formed data**.

### 13.3. Unauthenticated Users

A website visitor may consent to cookies without having an account. Withdrawal must be available in that context. Never force providing an email or creating an account merely to withdraw a choice given during a browser session. Depending on architecture, appropriate choice state can be persisted on-device while transparently managing limitations if users clear browser data, switch devices, or use private browsing.

## 14. Withdrawing Consent for Newsletters, Ads, and Customer Segmentation

Marketing typically spans multiple touchpoints: signup forms, CRMs, email service providers (ESPs), segmentation tools, campaign queues, schedulers, analytics dashboards, and ad partners.

### 14.1. Illustrative Processing Chain

~~~mermaid
flowchart LR
    U[Learner] --> C[Consent ledger]
    C --> CRM[(CRM)]
    CRM --> SEG[Campaign segmentation]
    SEG --> Q[Send queue]
    Q --> ESP[Email provider]
    C -.->|WITHDRAWN| STOP[Suppression list / pre-send gate]
    STOP --> Q
    STOP --> ESP
~~~

The goal is not merely deleting an email from one CRM table, but preventing **stale list copies** or automations from continuing to send.

### 14.2. Key Verifications

- Unsubscribe links work and do not demand superfluous info.
- Decisions apply to the exact channel and purpose chosen by the user.
- CRM sources and mailers do not re-import withdrawn individuals automatically.
- Scheduled jobs check current state prior to sending within design feasibility.
- Minimal suppression lists are protected and never repurposed for advertising.
- Withdrawing one channel never cancels transactions or essential academic notifications.
- Incident workflows exist if an ESP fails or sends out of choice scope.

Remember: the right to object to direct marketing may have its own legal basis, notably under GDPR Article 21. Do not design barriers preventing users from opting out merely because certain campaigns rely on a basis other than consent.

## 15. Personalization and Inferred Data After Withdrawal

A learner enables personalized recommendations based on course completion history. Months later, they withdraw consent for personalization.

Systems must separate:

- **Core learning progress** to continue the course, if a separate valid basis exists.
- **Features, interest profiles, and prediction scores** generated specifically for consent-based personalization.
- **Operational logs and security data** serving distinct purposes.
- **Output data and copies** at recommendation engines or third parties.

### 15.1. Actions to Consider

1. Stop collecting new behavioral data for the withdrawn personalization purpose.
2. Stop updating or querying profiles grounded in withdrawn consent.
3. Prevent displaying recommendations generated by activities lacking a valid basis.
4. Assess deleting/restricting inferred features, profiles, and intermediate data under applicable law.
5. Never arbitrarily delete learning progress needed to deliver the service on a separate basis.
6. Accurately determine and communicate rights fulfillment results if requested by the learner.

**Mistake:** merely hiding the "Recommended Lessons" panel in the UI while the backend continues profiling so it can be flipped back on easily.

### 15.2. Linkability Remains a Risk

Even after stripping emails from recommendation profiles, account IDs, behavioral sequences, or inferred features may remain linkable to the learner. Withdrawal must examine **related stores and ongoing usage purposes**, not just database table names.

## 16. Consent and AI Systems

If personal data is processed for an AI activity **relying on consent**, withdrawal can affect collection, preprocessing, further training, querying, personalization, or output usage. Yet technical and legal impacts differ across stages.

### 16.1. Distinguishing Stages

| Stage | Question Upon Withdrawal |
| --- | --- |
| Input data collection | Does collecting and forwarding new data for that purpose stop? |
| Training dataset storage | Do relevant records still have a retention basis/condition? |
| Preprocessing and embeddings | Is intermediate data linkable to individuals, needing deletion/restriction? |
| Continued training | Are withdrawn users' records excluded from new training runs? |
| Trained model | Does the model retain personal data or allow extracting personal info? |
| Inference / personalization | Does using related features and outputs stop for the withdrawn purpose? |
| AI vendors | Do contracts govern reuse, log retention, deletion, and rights support? |

### 16.2. Do Not Promise Beyond Technical Capability

Withdrawing consent **does not automatically erase every statistical effect** of data previously used lawfully. Yet technical difficulty must never excuse continuing activities that lack a valid basis. Evaluate:

- Do the data and outputs remain personal data?
- Which operations constitute future processing that must stop?
- What deletion obligations or rights-support options exist?
- How feasible is removing records from training data or applying appropriate techniques?
- Do models, embeddings, caches, logs, or saved checkpoints risk reconstructing personal information?
- What evidence proves feasible and necessary measures were executed?

**Privacy by Design** requires considering consent withdrawal prior to training, rather than waiting until withdrawal to discover no data-lineage tracking or vendor coordination exists.

## 17. Sensitive Data, Explicit Consent, and Vulnerable Individuals

### 17.1. Sensitive Data May Carry Separate Conditions

Under GDPR, certain data categories fall under **special categories** in Article 9, carrying supplementary processing conditions. **Explicit consent** is one possible condition under Article 9(2)(a), yet is not automatically suitable in every circumstance and carries specific exceptions/rules.

If health data processing genuinely relies on explicit consent, upon withdrawal the organization must evaluate stopping corresponding future processing and handling existing data. Never assume all health data processing must always rely on consent, or may always continue merely because a "care" goal sounds beneficial.

### 17.2. Children and Representatives

For children or individuals with authorized representatives, who may give or withdraw consent depends on law, age, service type, and representation relationship. Design:

- Verification mechanisms **sufficient to protect rights** without demanding excessive personal data.
- Ways to transition or re-verify authority when age or representation status changes.
- Safeguards against sending children's private data to unauthorized people.
- Assurance that withdrawing a choice causes no unnecessary detriment to core learning access.
- Clear support channels when users cannot self-serve.

### 17.3. Voluntariness in Asymmetric Relationships

In schools, employment, or services hard for users to refuse, check whether consent is truly freely given under applicable law. A "withdraw" button cannot fix an **inappropriate initial consent basis**. Such cases may require reviewing the entire processing activity rather than just tweaking the UI.

## 18. Withdrawal, Retention, and Data Deletion Requests

These are three independent yet connected questions:

1. **May processing continue?** Which activities relying solely on withdrawn consent must stop per obligations?
2. **Is collected data still needed?** Is there another valid retention basis, legal obligation, or applicable exception?
3. **Where does the data live?** Primary stores, caches, queues, logs, backups, warehouses, CRMs, processors, subprocessors, or exports?

### 18.1. Illustrative Decision Matrix

| Data / Activity | After Marketing Consent Withdrawal | Handling Direction |
| --- | --- | --- |
| New promo email campaigns | Cannot continue based on withdrawn consent | Block at CRM, scheduler, and ESP |
| Email in learner account | May retain basis serving account | Do not erase merely due to marketing withdrawal |
| Individual marketing segments | Withdrawn purpose no longer exists | Assess deletion/restriction under law and remaining valid needs |
| Withdrawal proof records | Minimal retention may be needed for accountability and suppression | Limit content, purpose, access, and retention |
| Invoices/transactions under retention duty | May have separate retention basis | Never repurpose for out-of-choice marketing |
| Copies at email provider | Update state and review data lifecycle | Execute per contract and applicable law |
| Backups and logs | Subject to technical limits, conditions, and exceptions | Retention schedules, access control, prevent restoring old states |

Never automatically equate consent withdrawal with **erasing all transaction records**, nor automatically use a retention obligation as an excuse to continue marketing.

### 18.2. Delete Data First or Stop Processing First?

For purposes relying solely on withdrawn consent, prioritize **blocking new processing lacking a basis**, then handle collected data according to rights, obligations, and architecture. When evaluating exceptions or deletion mechanics, deletion latency must never let systems keep executing unauthorized tasks.

### 18.3. Data in Backups and Restores

Systems may not support immediate per-record erasure from immutable backups. Clarify legal requirements, expiration schedules, access permissions, restore procedures, and mechanisms to **re-apply current withdrawal states post-restore**.

Common bug: restoring a CRM from an older snapshot flips marketing flags back to `GRANTED`. Consent ledgers and suppression states must ensure incident recovery never "resurrects" withdrawn consent.

## 19. What Responsibilities Do Processors and Recipients Hold?

A learning platform may act as controller of learner data and engage processors for email, analytics, or hosting. Classification must rest on **actual activities and decision-making authority over purposes**; a recipient may be an independent controller for its own purposes.

### 19.1. Controller–Processor Relationships

In a typical model, the controller defines purposes/bases, designs rights mechanisms, and issues instructions; the processor processes strictly within instructed scope, supports related obligations, and complies with appropriate bindings. A DPA should specify:

- Purposes, data, subject groups, and processing boundaries.
- How **consent withdrawal events** or stop requests are received.
- Which systems must stop collecting, sending, syncing, or using data.
- Timelines and confirmation methods aligned with obligations.
- Mechanisms for handling subprocessors, errors, and incidents.
- Data return/deletion, retention exceptions, and completion evidence.
- Feature or purpose changes requiring re-evaluation.

### 19.2. Independent Recipients

If a partner determines independent processing purposes, review their responsibilities, bases, and sharing mechanisms. Never assume every recipient is merely a processor and that toggling an internal flag automatically fulfills every right at the partner.

### 19.3. Never Let Vendors Silently Change Purposes

An analytics or AI vendor may propose using data to "improve general services." Assess whether this is an **independent purpose**, the recipient's role, and processing bases/conditions. Withdrawing consent for the initial purpose must never be bypassed simply because a vendor copied data into another pipeline.

## 20. Handling Unauthenticated Users, Offline Modes, and Multiple Devices

### 20.1. Unauthenticated Users

For a website using optional cookies, users may have made choices without an account. Withdrawal must remain accessible accordingly; never automatically demand emails, phone numbers, or account creation just to reach the preference center.

When users clear cookies or switch browsers, the system may be unable to link decisions across devices. Design must **explain scope accurately**, avoiding claiming "turned off everywhere" when no linkage exists.

### 20.2. Offline Apps

Suppose a learner disables analytics while offline:

- The app can **stop local collection** immediately for the relevant purpose.
- Backend state update requests queue safely if needed.
- UI must distinguish "applied on device" from "syncing" when reality differs.
- Upon reconnecting, withdrawal events must send in reliable order.
- Queued analytics events must be evaluated for handling; never dump the whole queue first and apply withdrawal afterward.
- If the operation fails, provide clear notifications and recovery paths.

### 20.3. Multiple Devices

One account may be active on mobile, desktop, and TV. Separate states **by account**, **by browser/device**, and **by purpose**, ensuring choices are not overwritten by stale devices.

**Example:** Device A withdraws marketing (version 12); offline Device B caches `GRANTED` version 11. Once B comes online, it must never re-submit `GRANTED` merely from its old cache. Sync with the authoritative source and emit a new `GRANTED` only upon a fresh valid opt-in action.

## 21. Protecting Privacy While Verifying the Withdrawer

Organizations must prevent unauthorized parties from altering choices or viewing another person's data. Yet security should not serve as an excuse to demand excessive personal info.

Examples:

- Logged-in users can change choices directly within an appropriately authenticated session.
- Email unsubscribe links can use purpose- and time-bounded tokens instead of requiring account password entry needlessly.
- Support-assisted requests may require proportionate verification before modifying sensitive details.
- Authorized guardians/representatives need proper authority workflows avoiding exposing children's info.

**Never leak auth tokens, sensitive choice details, or full user profiles into logs, public URLs, analytics, or support emails** when unneeded. Protecting withdrawal decisions is itself an information security goal.

## 22. Monitoring, Testing, and Proving Withdrawal Effectiveness

A button click is only the starting point. Test **user → consent ledger → processing gates → downstream systems → copies and retention**.

### 22.1. Minimum Functional Test Suite

| Scenario | Expected Result |
| --- | --- |
| User never consented | Processing valid only with consent does not run |
| User consents to marketing | Only described and permitted marketing processing enables |
| User withdraws marketing | Blocks new marketing sends; does not block unrelated login |
| User withdraws analytics, keeps marketing | Stops analytics within scope; keeps marketing if still valid |
| Repeated WITHDRAWN request sent | State stays WITHDRAWN; no errors or reversal |
| Old GRANTED arrives after WITHDRAWN | Does not re-enable processing permission |
| Email provider sync fails | Logs error, blocks where controllable, and follows up |
| Withdraw on device A, open device B | State aligns with authoritative source |
| Withdraw while offline | Stops local collection appropriately, syncs, reports accurate state |
| Restore old backup | Never reverts withdrawn state back to GRANTED |
| User re-consents via valid new action | Enables only within new consent scope with new evidence |
| SDK version upgrade | Never auto-enables previously withdrawn auto-tracking |
| Account closure | Jointly evaluates rights, other activities, retention, and copies |

### 22.2. Operational Metrics to Monitor

- Rate of withdrawal requests successfully received.
- Sync completion rate across scoped systems.
- Count of pending requests and backlog age relative to obligation/risk tiers.
- Count of events or emails generated **after authoritative state became WITHDRAWN** needing investigation.
- Count of out-of-order events, duplicate retries, or stale cache hits.
- Count of providers failing to return sync acknowledgments.
- Pass rate of withdrawal tests across mobile, web, offline, and logged-out browsers.
- Processing status of previously collected data and related deletion requests.

Monitoring metrics **must not build granular per-individual profiles**. Measure aggregate failure counts and use controlled case IDs strictly for needed investigations.

### 22.3. Audit Evidence

- Notice versions and withdrawal descriptions.
- Purpose and related-data models.
- Consent ledger with minimal decision history.
- Map of processing checkpoints and recipients.
- Test results for APIs, SDKs, queues, and vendors.
- Error-monitoring, escalation, and remediation procedures.
- Data deletion/restriction records or retention exceptions.
- PIA/DPIA decisions and re-assessments upon changes.

## 23. End-to-End Scenario: Learning Platform with Marketing, Analytics, and Recommendations

### 23.1. Hypothetical Context

Platform **Hoc Mo** has three optional processing purposes:

1. **MKT:** sending course promotional newsletters.
2. **ANA:** using a learning-behavior analytics SDK when consent is required under applicable law.
3. **REC:** personalized content recommendations based on study history, hypothetically relying on consent in this example.

Hoc Mo uses an email service provider, a browser-based analytics SDK, and an internal recommendation engine. Learner **Lan** consented to all three purposes, then wants to keep newsletters while withdrawing consent for analytics and recommendations.

### 23.2. Accurate Purpose-by-Purpose Outcomes

| Activity | Before Withdrawal | After Withdrawing ANA & REC | Notes |
| --- | --- | --- | --- |
| Send MKT newsletter | Processable when valid | May continue under MKT choice/basis | Do not withdraw everything by default |
| Optional analytics SDK | Collects permitted events | Stops collecting/sending ANA events | Inspect live SDK traffic |
| Offline analytics queue | Holds queued events | Evaluate and handle per withdrawal/obligations | Do not blindly flush all upon reconnect |
| Personalized recs REC | Computes features and suggestions | Stops processing based on withdrawn REC | Review already-built inference profiles |
| Save progress to continue course | Core activity under separate basis in example | May continue if independent basis valid | Do not exploit data to run REC |
| Security logs | Records security-needed events on separate basis | Not deleted merely due to ANA/REC withdrawal | Limit access and retention |
| Email provider | Holds MKT list | No need to stop MKT in this scenario | Distinguish purposes |
| Consent ledger | GRANTED for all three | GRANTED MKT; WITHDRAWN ANA & REC | Log versioned decisions |

### 23.3. Control Diagram

~~~mermaid
flowchart TD
    A[Lan opens privacy settings] --> B[Keeps MKT, withdraws ANA and REC]
    B --> C[Consent service records decision/version]
    C --> D[Analytics SDK disables collection and sending for ANA]
    C --> E[Recommendation jobs block REC operations]
    C --> F[Newsletter system still follows MKT conditions]
    D --> G[Reconcile old data, queues, and vendors]
    E --> G
    G --> H[Check deletion/restriction rights and proper retention]
~~~

### 23.4. Incident Arising

Hoc Mo upgrades its SDK. The new SDK defaults to emitting certain page-transition events even though ANA is `WITHDRAWN`. That is a **choice-enforcement failure**, not proof the learner re-consented.

Operations must determine which events were sent, where, over what timeframe, whose data, impacts, and incident/notification obligations—while patching the SDK, testing, updating config, and managing data lifecycle at the vendor.

### 23.5. Completion Criteria

- Lan can withdraw ANA/REC independently without locking her account.
- Corresponding collection/processing checkpoints stop per the decision.
- Queues and multi-device states never overwrite silently.
- Relevant recipients coordinate appropriately.
- Legacy data is evaluated under rights, purposes, and obligations; no unfounded absolute-erasure promises.
- Test evidence and discrepancy traceability exist.

## 24. Unauthenticated Cookie Scenario

A first-time visitor opens a website and enables optional analytics tools in the banner. Later they want to withdraw consent.

**Good design:** An easy-to-find "Privacy Settings" link lets them disable the analytics purpose, saves the choice within authoritative scope, and stops activating matching scripts. No account signup required. If existing cookies/devices hold identifiers, the system handles them under relevant rules and technical controls.

**Problematic design:** A huge agree button appears immediately, while withdrawing requires emailing support, verifying identity with ID papers, and waiting multiple steps while trackers keep sending events.

**Special scenario:** If the user switches devices or clears browser data, the website may not recognize the prior choice. Design defaults to fit legal conditions and accurately state management scope; **never assume a new device means new consent**.

## 25. When Should a Privacy Impact Assessment Be Conducted?

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** under applicable regimes should be screened whenever consent/withdrawal mechanisms involve high-risk activities or potential major impacts on individuals.

Indicators include:

- Granular, long-term, or cross-device behavioral tracking.
- Analyzing health, biometric, or sensitive info based on consent.
- Personalization/classification significantly affecting learners.
- Using data to train AI models linkable to individuals.
- Sharing across multiple processors, subprocessors, or independent parties in other countries.
- Withdrawal flows hard to complete due to legacy system dependencies.
- Users are children or vulnerable groups.
- Consent not genuinely voluntary due to asymmetric relationships.
- Withdrawal mechanisms unable to reach copies or client SDKs.

### 25.1. Sample Risk Table

| Situation | Risk to Individuals | Control |
| --- | --- | --- |
| Withdrawal button buried across steps | Individuals cannot exercise choice | Easy-to-find UI, usability testing |
| Backend logs WITHDRAWN yet SDK keeps collecting | Tracking outside withdrawn choice | Block at source, test SDKs, monitor events |
| Vendor misses withdrawal notice | Continued marketing/analytics | DPA, sync APIs, retries, ACKs, escalation |
| Old flags restored from backup | Re-activates unpermitted processing | Authoritative consent ledger, versions, safe restore |
| Sensitive data used for AI training | Hard to control outputs, personal inference | Purpose review, dataset controls, stop future processing, support rights |
| Withdrawal loses core service access | Coerces continued consent | Separate purposes and true bases |
| Retaining excessive consent proof | Creates needless behavioral history store | Minimize records, access rights, retention |
| Copies in logs, queues, warehouses persist | Out-of-purpose reuse, hard to fulfill rights | Map flows, downstream controls, deletion schedules |

A sound assessment documents **purpose, subjects, data, recipients, practical withdrawability, residual risks, safeguards, and approvers**. Never simply check "has refuse button" and ignore actual system behavior.

## 26. Design and Release Checklist

### A. Legal and Purpose

- [ ] Identified which activities truly **rely on consent**.
- [ ] Described purposes and distinguished them from other processing bases.
- [ ] Identified extra conditions for special/sensitive data and children if present.
- [ ] Notices clearly state the right to withdraw and how to exercise it before consenting.
- [ ] Scope of each choice is clear by purpose, data categories, and recipients.
- [ ] Withdrawal is not used as grounds for unjustified detriment.
- [ ] Workflows distinguish consent withdrawal, marketing objection, and data deletion.

### B. UI and Experience

- [ ] Users find where to withdraw as easily as where to consent in terms of practical hurdles.
- [ ] No forced calls, paper letters, or account creation when unneeded.
- [ ] No pressuring language or unreasonable repetitive confirmations.
- [ ] Individual purposes can be withdrawn separately where appropriate.
- [ ] UI shows actual state without fake success messages.
- [ ] Support exists for unauthenticated or offline states within appropriate scope.
- [ ] Accessibility and diverse-user test scenarios exist.

### C. Systems and Recipients

- [ ] Authoritative consent state source and proper version history exist.
- [ ] Collection, sending, segmentation, profiling, and background jobs check state.
- [ ] Withdrawal events are never overwritten by caches or old GRANTED events.
- [ ] Queues, retries, offline modes, and multi-device flows handle properly.
- [ ] Client SDKs, tag managers, and direct-to-vendor flows are tested.
- [ ] Processors, subprocessors, and relevant recipients have coordination mechanisms.
- [ ] Sync-error monitoring and remediation/escalation plans exist.
- [ ] Backup restores never resurrect withdrawn consent.

### D. Lifecycle and Accountability

- [ ] Map exists for collected data and intermediate datasets.
- [ ] Determined which processing must stop and which data needs deletion/restriction under law.
- [ ] Separate policy exists for suppression records / choice-change evidence.
- [ ] Data in logs, queues, analytics, AI, exports, and vendors reviewed.
- [ ] Rights requests can be executed and answered within applicable scope and deadlines.
- [ ] Test results and downstream state evidence exist.
- [ ] PIA/DPIA screened and residual risks documented.
- [ ] Assigned owners, post-release audits, and re-assessment triggers upon purpose/SDK/recipient changes.

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Once consented, consented forever." | For consent-based activities, withdrawal rights must be enforced under applicable law. |
| "Withdrawing makes all prior processing unlawful." | GDPR Article 7(3) states withdrawal does not affect lawfulness of pre-withdrawal processing. |
| "Withdrawing means deleting all data immediately." | Separately assess erasure rights, other bases, and retention exceptions. |
| "User toggled off so backend knows." | Must block real flows and sync to queues, SDKs, and recipients. |
| "Everyone must call support to verify withdrawal." | Verification must be proportionate; avoid unreasonable barriers. |
| "Withdrawing marketing locks the account." | Independent purposes must separate if core activities have another basis. |
| "Clearing cookies fulfills withdrawal." | Backends and recipients may still hold/process data. |
| "No consent left, so switch basis to legitimate interests." | Cannot arbitrarily swap bases just to evade withdrawal; assess lawfulness, transparency, and real conditions. |
| "Wait for vendor confirmation before recording withdrawal." | Decisions must be received cleanly at source, blocked within controllable scope, and coordinated downstream. |
| "Logged-out users cannot withdraw consent." | Design mechanisms fitting the choice scope, e.g., browser preference centers. |
| "Data is already in AI datasets so withdrawal is irrelevant." | Assess processing stage, personal linkability, rights, and control options. |
| "Keep full consent history forever as proof." | Proof itself is data needing purpose, limits, and reasonable retention. |
| "Restoring backups does not affect consent." | Old backups can revive GRANTED choices and out-of-purpose tasks. |
| "Having a vendor DPA suffices." | Must test APIs, sync state, enforcement capability, and proof. |

## 28. Self-Check Questions

**Q1.** A learner consented to promo emails. Three months later, they withdraw. Do two emails validly sent earlier automatically become unlawful?

**Hint:** No. Under GDPR Article 7(3), withdrawal does not affect the lawfulness of consent-based processing prior to withdrawal. Yet new marketing emails must stop unless another matching basis applies.

**Q2.** A learner withdraws analytics consent yet still wants lesson progress saved. Must the account be deleted?

**Hint:** Not by default. Distinguish analytics and progress-saving purposes, check each activity's basis, and enforce withdrawal strictly within relevant scope.

**Q3.** A website lets users agree in one click, yet withdrawing requires calling a hotline, sending documents, and multiple steps. What is wrong?

**Hint:** Signals barriers incompatible with withdrawing as easily as giving consent; verification must be proportionate, never an obstruction to rights.

**Q4.** CRM marketing flag is WITHDRAWN, yet the email provider still sends from queued campaigns. Is the outcome achieved?

**Hint:** No. Manage jobs/queues, block sends where controllable, sync ESPs, monitor errors, and handle out-of-choice sends.

**Q5.** A user clears website cookies. Does that prove the analytics vendor deleted all prior personal data?

**Hint:** No. Separately examine backend data, recipients, retention, and corresponding rights.

**Q6.** A system uses health data under explicit consent. Upon withdrawal, can it merely update the UI and keep profiling?

**Hint:** No. Assess stopping processing based on withdrawn consent, special data conditions, and existing data/outputs.

**Q7.** A worker arrives late with GRANTED version 8 while WITHDRAWN version 9 is already in the ledger. Which state wins?

**Hint:** Old events must never overwrite newer decisions; rely on authoritative state sources and versions/ordering.

**Q8.** Why might keeping a minimal signal that a learner does not want ads be necessary?

**Hint:** To avoid re-sending when old marketing lists are re-imported and for accountability; yet the signal must limit purpose, data, permissions, and appropriate retention.

**Q9.** Someone withdraws while offline. The app still flushes its analytics queue upon reconnecting before updating the choice. What must be checked?

**Hint:** Stop local collection immediately where appropriate, handle queued items under the new decision, and sync in reliable order; never transmit out-of-scope data before blocking.

**Q10.** Why cannot you automatically switch the basis to "legitimate interests" right after a user withdraws consent?

**Hint:** Cannot swap bases as a trick to evade withdrawal rights. Must evaluate a genuinely appropriate basis for the activity, transparency, rights, and conditions under applicable law; not every purpose has an alternative basis.

## 29. Comprehensive Case Study Exercise

**Prompt:** Platform **EduCloud** serves learners on web and mobile. At signup, learners choose separately:

- Receive course promo emails.
- Allow learning-activity analytics SDK.
- Allow lesson personalization from progress history.

EduCloud uses a CRM, email provider, mobile analytics SDK, data warehouse, AI recommendation engine, and backup store. Later, learner M withdraws consent for all three purposes via mobile while offline. Two hours later, the app regains connectivity. Meanwhile, the system scheduled an email campaign and the data warehouse has a feature-engineering job feeding the recommendation model.

Build a plan covering:

1. **Purpose classification:** identify which activities rely on consent; separate core learning activities having other bases if any.
2. **UX:** design messages for M while offline and once backend receives the decision, avoiding false success claims.
3. **State:** sketch the ledger by purpose, version, timestamp, and choice source.
4. **Collection:** decide what the mobile SDK can stop immediately when M withdraws offline.
5. **Sync:** design ordered withdrawal queues preventing old events from overwriting and ensuring idempotent retries.
6. **Email:** specify how to exclude M from the scheduled campaign and handle unresponsiveness from the email provider.
7. **Analytics:** inspect queued outbound events, collected events, warehouse storage, and retention schedules.
8. **AI:** determine training/feature data and future operations that must stop; assess obligations on already-processed data.
9. **Recipients:** check DPAs, subprocessors, sync timelines, and enforcement demonstrability.
10. **Rights and deletion:** specify which data needs deletion/restriction, which retains a valid basis, and how to reply to M.
11. **Testing:** create at least six cases covering offline, second device, stale events, backup restore, SDK upgrade, and running jobs.
12. **PIA/DPIA:** list risks to M, mitigations, residual risks, and approvers.

**Passing criteria:** The plan demonstrates M can withdraw **each purpose clearly**, withdrawal states survive offline gaps or conflicts, out-of-basis collection/orchestration stops, existing data is assessed separately, and the process carries verifiable proof. Avoid confusing "consent withdrawal" with "delete whole account" or "switch bases to keep processing."

## 30. Remember

**Consent withdrawal is a data subject decision with real impact on consent-based processing.** Under GDPR, individuals have the right to withdraw at any time; withdrawal does not affect the lawfulness of prior processing, and withdrawing must be as easy as giving consent.

For this right to work, systems need **clearly separated purposes, easy-to-use UIs, authoritative state sources, processing-point gates, sync to SDKs/processors/recipients, queue and conflict handling, controls over stored data, and accountability evidence**. Withdrawal does not automatically erase all data or halt unrelated activities having independent bases; yet neither can it merely toggle a UI button while collection, sharing, or analytics continue contrary to the withdrawn decision.
