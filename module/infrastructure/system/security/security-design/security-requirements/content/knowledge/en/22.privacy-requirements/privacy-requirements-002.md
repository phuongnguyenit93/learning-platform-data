# Consent requirement

## 1. Turning User Choice into a Data Processing Constraint

A consent requirement defines how a system requests, records, proves, enforces, and updates consent for data processing activities determined to rely on consent. A checkbox in the UI is merely a capture point; the requirement must follow the data into the backend, queues, analytics tools, and relevant recipients.

In the **Privacy requirement** chapter, the goal goes beyond stating "the user accepted." Security and privacy requirements engineering must answer:

- Who is permitted to process what data, for which purpose, and within what scope?
- What information was presented to the user, and what action did they perform?
- Which system decides whether processing is permitted, and at what point in time?
- When the user declines or withdraws, how must queued work and replicated state change?
- What evidence proves that data is not used outside the permitted scope?

This lesson uses an online learning platform as an example. The system includes user accounts, optional marketing emails, and optional behavioral analytics. In the sample design, these two optional activities are designated by the organization as consent-based. The time thresholds and UI rules below are illustrative engineering criteria, not universal statutory deadlines for every service.

After this lesson, learners should be able to derive requirements from risks, model consent states, design minimal evidence, and tie user choices to testable data-processing behavior.

## 2. Defining the Role and Scope of Consent Accurately

### 2.1. Do Not Use Consent as a Blanket Label for All Operations

An organization must determine the lawful basis and conditions for each processing activity in its applicable context. Do not assume every activity requires consent, nor use a single agreement to legitimize all future processing.

| Concept | Question Addressed | What Must Not Be Inferred |
| --- | --- | --- |
| Consent for data processing | Which specific purpose and scope did the individual agree to? | Does not automatically grant technical access to all resources |
| Acceptance of terms of service | Which usage terms did both parties accept? | Does not automatically prove consent to optional data purposes |
| Privacy notice | What information did the organization provide about processing? | Displaying a notice does not mean an affirmative choice was made |
| Application authorization | Which operations may a subject perform on which objects? | Read permission does not automatically permit marketing use |
| OS or browser permissions | Which device resource may the app access? | Allowing camera access does not grant consent for all image uses |
| Notification preferences | Which notification types does the user want over which channels? | Must define when this is a business preference vs. a consent workflow |

For example, account recovery emails and course promotion emails must have separate purpose codes, processing flows, and defined bases. Never relabel promotional emails as "system notifications" to bypass an opt-out choice.

### 2.2. State the Legal Context When Using Examples

If an activity falls under GDPR and relies on consent, attributes such as freely given, specific, informed, and unambiguous carry legal significance. The European Commission explains these attributes alongside presenting requests in plain language. This serves as a design reference, not a reason to assume all systems fall under GDPR. [European Commission: Information for individuals](https://commission.europa.eu/law/law-topic/data-protection/information-individuals_en)

For real projects, legal scope, data categories, age groups, processing entities, and consent conditions must be confirmed by accountable owners. Engineering translates those decisions into policies and tests; it never invents an age threshold or universal expiry period from the UI language alone.

### 2.3. Consent Does Not Eliminate Other Boundaries

Even with consent, the system must uphold applicable requirements for purpose limitation, data minimization, security, and data lifecycle. A user opting into a newsletter does not authorize collecting full browsing history or sharing profiles with all partners.

Valid consent is also not a license to bypass tenant isolation or administrative permissions. Processing decisions must simultaneously satisfy access controls, purpose policies, and related conditions.

## 3. Starting from a Purpose Catalog and Threat Model

### 3.1. Building a Granular Purpose Catalog

| Example Purpose Code | Activity | Expected Minimum Data | Channels or Recipients | Decision in Sample Design |
| --- | --- | --- | --- | --- |
| `account_recovery` | Assist with account recovery | Contact address and necessary verification details | Account system, approved mail provider | Evaluated separately; not inherited from marketing consent |
| `marketing_email` | Send course promotional content | Email address, language, and relevant choice | Marketing service, approved mail provider | Process only while in-scope consent is active |
| `optional_usage_analytics` | Analyze usage to improve the product | Published set of events and attributes | Approved analytics system | Collect only while in-scope consent is active |
| `partner_marketing` | Share data for partner promotional purposes | Not yet approved | Not yet approved | Never inferred from the two consents above |

Codes must map to actual activities. A code like `improve_experience` is too broad and can conceal disparate behaviors, making user choices unclear and leaving testers unsure what to observe.

Each purpose should define an owner, data categories, participating systems, recipients, applicable conditions, scope version, lifecycle, and enforcement points. Changing partners or using data to train models requires re-evaluating the purpose; do not treat it as an unreviewed extension.

### 3.2. Turning Risks into Requirements

| Risk ID | Scenario | Requirement Direction |
| --- | --- | --- |
| R-CNS-01 | Checkbox is pre-checked or closing the dialog counts as consent | Initial state denies optional purposes; record grants only from explicit action |
| R-CNS-02 | A single choice bundles multiple independent purposes | Separate choices by purpose and necessary scope |
| R-CNS-03 | Consent is recorded, yet SDK already sent data beforehand | Block initialization or collection prior to first disclosure |
| R-CNS-04 | User withdraws in UI while worker uses stale list | Re-check at processing point, propagate changes, and measure delay |
| R-CNS-05 | Cannot prove what notice content the user saw | Link evidence to notice version and user action |
| R-CNS-06 | Another user or forged request alters consent | Verify subject authority, prevent forgery, scope tokens, and audit |
| R-CNS-07 | Old consent silently expands when adding purposes or recipients | Version scope and evaluate re-consent requirements |
| R-CNS-08 | Backup restore or late events resurrect a grant | Reliable update ordering and reconciliation before resuming processing |
| R-CNS-09 | Evidence store collects excessive IPs, devices, and payloads | Minimal evidence model, read permissions, and dedicated retention |

### 3.3. Following the Data Path, Not Just the Form

```mermaid
flowchart LR
    U[User] --> UI[Choice UI]
    UI --> API[Subject and scope verification API]
    API --> L[(Consent ledger and evidence)]
    API --> O[Change outbox]
    O --> W[Workers and downstream systems]
    L --> G[Purpose enforcement point]
    W --> G
    G --> D[Permitted processing activity]
    G --> X[Deny or halt purpose]
```

A change recorded in the central ledger does not prove every consumer has applied it. Conversely, storing a choice solely in the browser is insufficient to govern a marketing worker running on the server.

## 4. Specifying the Request and Management Experience

### 4.1. Information Needed for a Meaningful Choice

The consent prompt must enable users to understand the processor, purpose, data categories, relevant recipient scope, right to withdraw, and impact of the choice. Information should sit close to the choice control, link to necessary details, and meet accessibility standards.

For `marketing_email`, a description could read: "I agree to receive course promotional emails from the platform at my account email address. I can turn off this choice in Privacy Settings or via the unsubscribe link." This is illustrative copy only and must be reviewed against actual operations and scope before use.

Avoid vague phrasing such as "I agree to improve the experience with partners" if it actually involves data sharing or multiple distinct purposes.

### 4.2. Testable UI Requirements

In the sample system:

- The two optional purposes have two independent toggles, initially off.
- Declining marketing does not block the core learning functions of the example.
- Clicking close, skip, or continue learning must not generate a grant event.
- Declining has a clear access path usable via keyboard and assistive technologies.
- The save control must indicate whether the change was recorded; save failures must never display as success.
- The management screen shows status per purpose, last updated time, and how to change it.
- Do not repeatedly re-prompt for a declined purpose without an approved re-prompting policy.

These criteria must be verified across every web flow, mobile app, and UI variant that could alter the meaning of a choice. A correct API does not compensate for a UI that steers users into an unclear decision.

### 4.3. Requesting Consent and Verifying an Address Are Related but Distinct

Verifying that a user controls an email address helps prevent signing up others. It does not prove they received adequate information and consented to a specific purpose.

Double opt-in can be used where appropriate: save a pending choice and activate it only after the user completes a valid confirmation step. This is a project risk-control choice, not a universal requirement for every consent type.

Confirmation tokens must bind to the right purpose, address or subject, expiration window, and scope version; never use an old token to enable a new purpose.

## 5. State, Scope, and Versioning Model

### 5.1. Avoid a Single `consent = true` Flag for the Whole Account

A decision must attach to a well-defined scope. In the example, the logical key can include:

```text
subjectRef + serviceScope + purposeId + channel + scopeVersion
```

`serviceScope` identifies the responsible service or organization in the design and must not be confused with an arbitrary client-supplied tenant string. If operations require splitting by recipient or data category, the scope must represent those dimensions too.

Do not assume consent in one service applies across all products. When linking or merging accounts, never take the union of all grants as a way to expand consent automatically.

### 5.2. Business States

| State | Meaning | Are Consent-Based Activities Permitted? |
| --- | --- | --- |
| `NOT_ASKED` | No choice recorded yet | No |
| `PENDING` | Awaiting confirmation step per chosen flow | No |
| `GRANTED` | Active grant matching scope and conditions | Yes, if other checks also pass |
| `DENIED` | User declined | No |
| `WITHDRAWN` | Grant was withdrawn | No |
| `EXPIRED` | Expired under defined applicable policy | No |
| `RECONSENT_REQUIRED` | New scope is not covered by old grant | No for the new scope |

Not every project needs every state. What matters is not conflating "no evidence," "declined," and "currently consenting." The default for optional consent-based processing must be no processing when permitting state is not established.

```mermaid
stateDiagram-v2
    [*] --> NOT_ASKED
    NOT_ASKED --> GRANTED: Valid consent
    NOT_ASKED --> DENIED: Declined
    NOT_ASKED --> PENDING: Flow requires confirmation
    PENDING --> GRANTED: Valid confirmation
    GRANTED --> WITHDRAWN: Withdrawn
    GRANTED --> EXPIRED: Validity conditions expired
    GRANTED --> RECONSENT_REQUIRED: Scope changed
    DENIED --> GRANTED: Valid new choice
    WITHDRAWN --> GRANTED: Valid re-consent
    RECONSENT_REQUIRED --> GRANTED: Consent to new scope
```

The diagram illustrates states for one scope. Declining a new scope does not necessarily invalidate all independent prior purposes; policy must specify what remains permitted.

### 5.3. Distinguishing Notice Version, Scope Version, and Event Order

- **Notice version:** the copy and language presented to the user.
- **Scope version:** the purposes, data, recipients, and conditions covered by a grant.
- **Update version:** the sequence of state transitions on the same logical key, preventing overwrites or stale event processing.

Fixing typos does not automatically require re-soliciting all consents. Adding purposes, expanding data categories, or changing recipients requires impact assessment and may require re-consent before processing under the new scope.

Do not treat every policy update as an automatic renewal. Nor should you impose a universal expiration period if the project lacks a basis and defined policy.

## 6. Designing Minimal, Reliable Consent Evidence

### 6.1. What Needs to Be Proven?

Evidence must answer: which subject, which actor, which purpose and scope, what content was seen, what choice was made, and when the system recorded it.

Under GDPR, Article 7 requires the ability to demonstrate consent when processing relies on it. Engineering must turn that obligation into concrete data and verification workflows rather than storing a bare boolean. [GDPR, Article 7 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/)

An illustrative record:

```json
{
  "receiptId": "consent-test-042",
  "subjectRef": "learner-test-17",
  "actorRef": "learner-test-17",
  "serviceScope": "learning-test",
  "purposeId": "marketing_email",
  "channel": "email",
  "scopeVersion": "marketing-scope-v2",
  "noticeVersion": "notice-vi-v3",
  "action": "GRANT",
  "statusAfter": "GRANTED",
  "recordedAt": "2026-11-27T03:00:00Z",
  "aggregateVersion": 12,
  "captureFlow": "privacy-settings-v2",
  "requestRef": "request-test-09"
}
```

This is synthetic data, not a real person's record. `aggregateVersion` tracks the update sequence within a scope, not consent expiration.

### 6.2. Linking Evidence to Displayed Content

The corresponding notice version and choice rules must be preserved. If all evidence points to a URL whose content changes continuously, it becomes difficult to determine what the user saw at the time of consent.

Approved copy can be stored by version, localization, and integrity digest. A hash helps verify reference content but does not by itself prove the user read, understood, or validly consented. Evidence still requires the action, capture flow, and appropriate context.

Never trust `subjectRef`, `recordedAt`, or `noticeVersion` sent by the client without verification. The server establishes the subject from verified context, records a trusted timestamp, and accepts only versions permitted in that flow.

### 6.3. Do Not Turn Evidence into an Excessive Tracking Store

Do not log full IP addresses, device fingerprints, request bodies, and ID document copies by default just to "prove it better." Each additional data element requires a clear purpose, necessity, access controls, and retention schedule.

The evidence store requires tamper protection, read authorization, operation auditing, and traceable error correction. Change history and current state may be kept separate, though retaining history does not mean keeping it indefinitely.

Operators must not enable consent on a user's behalf via a routine admin screen. If an offline evidence import or error-correction process exists, its permissions, evidence source, and behavior must be defined; never fabricate an event as if the user clicked agree.

## 7. Consent Withdrawal Must Change Processing Behavior

### 7.1. Distinguishing Withdrawal, Deletion, and Stopping a Purpose

Withdrawing consent changes the condition for consent-based activities within the corresponding scope. It is not synonymous with a "delete entire account" button, nor does it automatically delete previously sent emails or externally transferred data.

Under GDPR, Article 7 states that withdrawal does not affect the lawfulness of prior consent-based processing and that withdrawing must be as easy as giving consent. Engineering must turn this principle into practical action paths and effective backend state. [GDPR, Article 7 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/)

After withdrawal, the project must separately determine which data stops being used for that purpose, which data must be deleted or restricted, and which evidence remains retained under a defined purpose, basis, and retention period. Do not silently switch lawful bases in the background just to continue the exact activity from which the user withdrew.

### 7.2. Defining Time Milestones

In the sample design:

```text
t0 = time when the consent ledger confirms commit of the WITHDRAW event

t1 = time when mandatory consumers confirm the new version is applied

t2 = time when separately required post-processing tasks complete
```

The API must confirm withdrawal only after the change is durably persisted. From t0 onward, new authorization decisions reading the consistent state source must deny the withdrawn purpose. Never use the user's device clock as authoritative ordering.

The example sets an internal consumer propagation target of at most 60 seconds and alerts on breaches. This figure is an engineering limit to evaluate for the applicable context, not a grace period for consent. If risk prohibits stale permitting state, decision points must read the consistent source or enforce equivalent pre-activity blocks.

`t2` may differ from `t1`: updating processing permissions, canceling jobs, requesting recipients to stop usage, and deleting data are distinct steps. UI and reporting must reflect reality accurately rather than bundling everything into "deleted immediately."

### 7.3. Handling Queued and In-Flight Work

A marketing list built yesterday is not proof of valid consent today. Workers must re-check purpose, scope, and state version right before execution, not only when the campaign is created.

Irreversible boundaries must be identified, such as when a mail system has already accepted a delivery request. Requirements per work category can include:

| Work Category | Behavior on Withdrawal |
| --- | --- |
| Not yet authorized for execution | Deny new authorization for the withdrawn purpose |
| Queued internally | Cancel or mark blocked; re-check upon dequeue |
| Calling external service | Record as in-flight, attempt cancellation if supported; do not claim all impact can be recalled |
| Already accepted by vendor | Apply cancellation or suppression mechanism if available; record irrevocability boundary |
| Retries or replays | Evaluate current consent; never reuse old allow decisions to rerun |

Checking immediately before sending can still race between the check and data transmission. Where strict ordering is needed, design a shared coordination point and precisely define when an operation counts as started. Never claim zero emails arrive after t0 solely because the worker has an `if` check.

### 7.4. Partial Withdrawal and Re-Consent

A user may withdraw `marketing_email` while keeping `optional_usage_analytics`. Do not toggle everything on or off because a single `globalConsent` field changed.

When a user re-consents, current evidence and scope are required. A retried old grant request must never become a new consent action after withdrawal. A valid new action must be distinguishable from replaying an old request.

## 8. Architecture for Recording and Enforcing Consent

### 8.1. Consistently Persisting State and Change Events

A design can use a transaction to persist state, evidence, and an outbox together. Updating state and then publishing a message separately risks leaving consumers unaware of a withdrawal if a failure occurs in between.

```text
function changeConsent(request, trustedContext):
    subject = resolveAuthorizedSubject(trustedContext)
    scope = policy.resolveAllowedScope(request.purposeId, request.channel)
    requireValidAction(request.action)
    if request.action == "GRANT":
        requireAcceptedNoticeVersion(scope, request.noticeVersion)
    requireValidCaptureFlow(request, trustedContext)

    begin transaction
        if request.idempotencyKey already exists:
            requireSameRequestMeaning(request)
            return storedResultWithoutNewTransition()

        current = lockConsentAggregate(subject, scope)
        requireExpectedVersion(current, request.expectedVersion)
        next = transition(current, request.action, serverTime())
        evidence = buildMinimalEvidence(subject, scope, request, next)

        saveState(next)
        saveEvidence(evidence)
        saveOutboxEvent(next.aggregateVersion, next.status)
        saveIdempotentResult(request.idempotencyKey, next)
    commit transaction

    return committedReceipt(next)
```

This pseudocode illustrates required properties, not a complete API. Checking the notice version in the GRANT branch must never block declining or withdrawing. For withdrawal, the system verifies the correct scope and authority without requiring acceptance of a new notice as a condition to withdraw.

Version checking detects actions submitted from stale screens. On conflict, never silently overwrite a newer withdrawal with an old grant. Re-enabling can require reloading current state; withdrawal handling must prioritize avoiding stale grants contrary to current user choice.

### 8.2. Rules for Consumers and Caches

Consumers should process events ordered by version within the same scope, deduplicate messages, and prevent older events from rolling back state. Do not sort solely by client timestamps or network arrival order.

If withdrawal version 13 arrives before grant version 12, the consumer must retain version 13. If a valid new action produces grant version 14, it must be recognized as a new change rather than permanently forbidding re-consent.

Caches must have appropriate TTLs and invalidation mechanisms. Never grant indefinite authorization based on a cached `true`. When permitting state cannot be verified, consent-based optional processing must stop; other features may continue if they have separately established processing conditions.

Dead-letter queues, retries, scheduled jobs, and export tools are all in scope. An exception to "just rerun old data" can still create new unauthorized processing or disclosure.

### 8.3. SDKs and Browsers Must Block Prior to Disclosure

For optional analytics in the example, specify which states permit loading, initializing, and sending specific data types via the SDK. Disabling only an explicit `track()` call is insufficient if the SDK emits identifiers or events on startup.

Tests must observe network traffic, cookies, local storage, and tag manager behavior before choice, after decline, after grant, and after withdrawal. Never collect data first and promise to delete it later to satisfy a requirement to collect only after consent.

A choice on one device or browser does not automatically map to the entire account. If synchronization is supported, explain its scope and enforce safe identity rules; otherwise, never promise "disabled everywhere."

### 8.4. Data Recipients Are Part of the Requirement

For external services, identify transferred data, purpose, associated consent version, how changes are delivered, and how outcomes are verified. A `withdrawn` event published internally does not prove a recipient has stopped processing.

Handle delivery errors, controlled retries, application acknowledgments, and unverified cases. If no adequate enforcement mechanism exists for a recipient, do not open sharing based on the assumption that an internal checkbox is enough.

## 9. Protecting APIs and Handling Subject Identification

Consent is security-sensitive state and must be protected against unauthorized alteration:

- APIs derive the subject from a verified session or approved verification mechanism; never trust an arbitrary `userId` in the body.
- When using session cookies, apply CSRF/request-forgery defenses appropriate to the flow; verify origin and permissions per design.
- Confirmation or unsubscribe tokens must be unpredictable, scope-limited, time-bound, and never grant access to other profile areas.
- Idempotency and version checks prevent retries from creating duplicate evidence or overwriting newer state.
- Audit may record change events without logging tokens, cookies, or full sensitive payloads.
- Error responses must not reveal whether an address or account exists when the caller is unauthorized to know.

An unsubscribe path may operate without login if backed by appropriate channel-control proof. Do not add unnecessary verification friction that makes withdrawal harder, yet never grant that token permission to read the account or enable another purpose.

For unauthenticated users, browser choices need a defined reference ID and scope. Do not collect extra strong identifiers just to link all consent actions if the purpose does not require it. Subsequent sign-in must follow defined conflict-resolution rules rather than turning a shared-device grant into an account-wide grant by default.

Where representatives or guardians apply, the model must separate `actorRef` from `subjectRef` and define authority, scope, and validity conditions. Never hardcode a fixed age threshold or deem a user eligible solely from a self-declared birth year when policy requires different verification.

## 10. Requirement Set with Acceptance Criteria

| ID | Sample Requirement Statement | Acceptance Criteria and Evidence |
| --- | --- | --- |
| REQ-CNS-01 | Optional purposes in the example must have independent toggles, initially off; closing or skipping must not create a grant. | UI testing and state-ledger inspection across every capture flow. |
| REQ-CNS-02 | Record a grant only after verifying the authorized subject, action, purpose, scope, and permitted notice version. | Test subject spoofing, purpose tampering, stale versions, incomplete requests, and expired tokens; no invalid grant created. |
| REQ-CNS-03 | Consent-based activities are permitted only when the same-scope state is GRANTED and other conditions pass. | Test all states, wrong channel, wrong service, wrong purpose, and wrong scope; default deny. |
| REQ-CNS-04 | Every successful change must link to minimal evidence and version-retrievable notice copy. | From a receipt, reconstruct subject, action, scope, and reference copy; never rely on a mutable content URL. |
| REQ-CNS-05 | API confirms withdrawal only after commit; new decisions at the consistent source must deny the withdrawn scope. | Inject write and read faults; verify t0, response state, and post-commit processing decisions. |
| REQ-CNS-06 | Internal consumers must apply withdrawals by version; example propagation target is at most 60 seconds. | Measure from commit to per-consumer acknowledgment; breaches alert and never report full application. |
| REQ-CNS-07 | Workers must re-evaluate consent at the defined execution point; retries must not use stale grants to bypass withdrawal. | Create job first, withdraw, then run; test duplicate, out-of-order, and retried messages. |
| REQ-CNS-08 | Collection and transmission of optional analytics data must be blocked prior to in-scope consent. | Observe browser network and storage prior to choice and after decline, not only UI labels. |
| REQ-CNS-09 | New scopes must not automatically inherit grants without approved compatibility review and decisions. | Add a purpose or recipient; new flow stays blocked when conditions are unmet. |
| REQ-CNS-10 | Consent requires separate read/write permissions, evidence lifecycle, and auditing; routine admins must not grant on behalf of users. | Negative role tests and verification of expired-data disposal per policy. |
| REQ-CNS-11 | Restores, imports, or account merges must not resurrect withdrawn grants or expand scope. | Restore old backup and reconcile, import duplicates, and test identity conflicts before opening processing. |
| REQ-CNS-12 | In-scope recipients must have change propagation and acknowledgment mechanisms; unhandled failures must be visible. | Simulate recipient errors, timeouts, and retries; accurate application state and alerts appear. |

Thresholds are illustrative engineering design values. If project legal conditions or risks are unmet, choose a stricter architecture rather than using an internal SLA as an excuse to continue processing after permission is lost.

## 11. Risk-Based Test Design

### 11.1. Verifying Both State and Actual Side Effects

A test checking only `status = WITHDRAWN` does not prove marketing activity stopped. Observe jobs, authorization decisions, network traffic, and recipient state within the defined scope.

| Test Case | Setup or Action | Expected Outcome |
| --- | --- | --- |
| TC-CNS-01 | New account opens or dismisses choice screen | No grant; no collection for optional purposes |
| TC-CNS-02 | Consent only to `marketing_email` | Analytics stays blocked; no consent inferred for partners |
| TC-CNS-03 | Tamper with `subjectRef`, `purposeId`, or scope in request | No unauthorized update; no false evidence generated |
| TC-CNS-04 | Grant submitted from a screen with an outdated notice scope | Does not silently open new scope; requires appropriate choice |
| TC-CNS-05 | Withdraw right after notice version changes | Does not force user to accept new notice in order to withdraw |
| TC-CNS-06 | Database fails before commit | Does not report saved; does not proceed on unpersisted grant |
| TC-CNS-07 | Withdrawal message delayed or consumer down | Retries and tracks delay; does not mark that consumer complete |
| TC-CNS-08 | Receive WITHDRAW v13 then GRANT v12 | Keeps v13; does not re-enable |
| TC-CNS-09 | Re-consent via new valid action producing v14 | Accepted if eligible; distinguished from replayed request |
| TC-CNS-10 | Create campaign, withdraw, then let worker run | Unexecuted job is blocked at the defined decision point |
| TC-CNS-11 | Withdrawal races with an in-flight send operation | Outcome aligns with published boundary; evidence classifies in-flight work |
| TC-CNS-12 | Block state source or expire grant cache | Optional activities do not default to allow |
| TC-CNS-13 | Load page before consent, decline, then reload | SDK sends no optional data in any blocked state |
| TC-CNS-14 | Restore backup holding a grant predating a withdrawal | Re-apply withdrawal before resuming processing |
| TC-CNS-15 | Merge accounts or log in from a shared device | Does not automatically expand consent; applies approved conflict rules |
| TC-CNS-16 | Recipient fails to acknowledge withdrawal | Displays unconfirmed status accurately, alerts, and follows escalation procedure |

Use synthetic fixtures and test destinations to prevent tests from triggering out-of-scope real data processing. Reports must cite systems, flows, versions, and observation points; never infer all recipients work from a single test consumer.

### 11.2. Given–When–Then Criteria

```gherkin
Scenario: Old events do not resurrect withdrawn consent
  Given marketing_email is GRANTED at version 12
    And the user withdraws, committing version 13
    And the consumer has applied version 13
  When the consumer receives the version 12 GRANT event again
  Then marketing_email remains WITHDRAWN at version 13
    And unexecuted marketing jobs receive no new authorization
    And the old event does not generate new consent evidence
```

Concurrent cases on the same scope can be added to test version control, idempotency, and conflict responses. Do not run two sequential tests with different timestamps and conclude all races are handled properly.

### 11.3. Key Invariants to Maintain

- Without a permitting state, do not process activities designated as consent-dependent.
- A grant for purpose A does not authorize purpose B.
- Lower-version events never roll back state for the same scope.
- Retrying the same request does not create a new action after withdrawal.
- A receipt is meaningful only when linked to a defined scope and notice copy.
- Never report withdrawal fully applied while mandatory consumers remain unconfirmed.
- Never reintroduce old grants merely because an import or restore succeeded at the data level.

These are engineering properties to concretize per system model. They complement assessments of notice clarity and choice UX; automated tests alone cannot prove voluntariness or user comprehension.

## 12. Evidence Lifecycle, Data, and Recovery

### 12.1. Separating Current State from History

Current state serves fast decisions; history explains changes. Both layers can have distinct lifecycles and permissions, yet must trace to each other without letting history overwrite current decisions.

After withdrawal, limited evidence may need to be retained to explain state or fulfill defined obligations. Such retention requires its own purpose, conditions, retention period, and permissions; it never justifies continuing to use data for marketing.

If retaining a suppression record to avoid re-sending, define minimal identifiers, protections, and duration. An opt-out list can still reveal personal information; do not treat it as public data.

### 12.2. Restores Must Not Lose Newer Choices

A backup from time T may hold a grant, while withdrawal occurred after T. Restores must have a path to recover or reconcile necessary changes before opening consent-dependent operations.

The reconciliation source must also be protected, preserve change ordering, and remain usable when the primary system fails. If current state cannot be determined, keep optional processing locked rather than defaulting to the grant in the backup.

Rehearse this scenario against real test data and flows. Keeping history solely in a store that gets wiped alongside the backup fails the goal of preventing grant resurrection.

### 12.3. Exports, Account Deletion, and Identity Merges

User exports must provide only information they are entitled to receive, avoiding exposure of other subjects' data or unnecessary internal details. Account deletion must separately evaluate consent state, retained evidence, and recipient data under applicable policies.

When merging identities, verify the accounts belong to the same subject, compare scopes, and resolve conflicts. Never use account A's prior grant as a reason to ignore a valid withdrawal on account B when identity policy determines they share the same scope.

No single boolean merge rule fits all contexts. Rules must be documented upfront, explainable, and testable; unresolved conflicts must not automatically expand processing permissions.

## 13. Requirement Traceability and Operational Monitoring

| Risk | Requirement | Architectural Decision | Key Evidence | Example Owner |
| --- | --- | --- | --- | --- |
| R-CNS-01, R-CNS-02 | REQ-CNS-01 | Separate choices, non-grant initial state | TC-CNS-01, TC-CNS-02; copy and accessibility review | Product team, privacy owner |
| R-CNS-03 | REQ-CNS-03, REQ-CNS-08 | Block SDK and processing per purpose | TC-CNS-12, TC-CNS-13; network observation | Application team |
| R-CNS-04 | REQ-CNS-05 to REQ-CNS-07 | Authoritative ledger, outbox, point-of-use check | TC-CNS-06 to TC-CNS-11 | Platform team, business team |
| R-CNS-05, R-CNS-09 | REQ-CNS-04, REQ-CNS-10 | Minimal evidence and versioned notice copy | Receipt reconstruction, permission and retention checks | Data owner, InfoSec |
| R-CNS-06 | REQ-CNS-02 | Subject verification, anti-forgery, anti-replay | TC-CNS-03, TC-CNS-09 | Identity team |
| R-CNS-07 | REQ-CNS-09 | Purpose catalog and scope-change review | TC-CNS-04, TC-CNS-05 | Privacy owner, product team |
| R-CNS-08 | REQ-CNS-11 | Version ordering and post-restore reconciliation | TC-CNS-08, TC-CNS-14, TC-CNS-15 | Data team, operations |

Operations can monitor failed changes, withdrawal propagation latency per consumer, decisions blocked due to missing state, canceled jobs, and unconfirmed recipients. Grant counts should not be the sole metric because they can incentivize coercive UI patterns.

Operational logs need event codes, protected references, outcomes, versions, and timestamps. Do not log tokens, full emails, or behavioral payloads just to debug consent checks. Dashboards and evidence read access are also within data protection scope.

Changing an SDK, tag manager, mail provider, purpose, notice language, identity model, or queue mechanism should trigger re-evaluation of related requirements and tests in the development lifecycle.

## 14. Practice Exercise

A learning platform has a pre-checked checkbox reading "I agree to all terms and advertising." Analytics initializes on page load. The marketing team exports email lists weekly and workers do not re-check consent. The unsubscribe page only flips a flag in the browser; the backend still stores `consent = true`. When restoring backups, all old grants are re-imported.

Draft an improved specification:

1. Identify purposes and bases that must be evaluated separately; separate terms of use from optional consent.
2. Diagram data flows from UI to SDK, workers, and recipients; identify where disclosure must be blocked upfront.
3. Design scopes, states, three version types, and minimal evidence.
4. Write at least six tagged requirements with failure conditions, acceptance criteria, and owners.
5. Define withdrawal milestones, in-flight task boundaries, and how state propagation is measured.
6. Design test cases for forged requests, out-of-order messages, stale campaigns, restores, and account merges.
7. State residual limits, especially impacts already accepted externally and cases where latest state cannot be determined.

A complete specification connects individual choice to data-processing conditions across the entire system. When scope, evidence, timing, and enforcement points are clear, consent becomes an implementable, verifiable, and maintainable privacy requirement.
