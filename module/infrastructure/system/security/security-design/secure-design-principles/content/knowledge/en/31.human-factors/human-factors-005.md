# Designing Understandable Consent

## Learning Objectives

After this lesson, learners can:

1. Explain **consent** from human, product, and security-control perspectives; distinguish consent from login, authorization, and other lawful bases for data processing.
2. Write specific, understandable, non-coercive consent requests; design granular per-purpose choices and convenient refusal/revocation mechanisms.
3. Design flows to store, verify, update, and revoke consent across frontend, backend, and data-processing systems using **secure-by-default** principles.
4. Identify dark patterns, usability flaws, accessibility defects, and security risks at trust boundaries in consent flows.
5. Test both user comprehension and enforcement correctness, including under network failures, asynchronous processing, or concurrent updates across multiple devices.

## 1. Consent Is a Meaningful Decision, Not Just an “Agree” Button

An expense-tracking app wants to use transaction history to personalize recommendations. The UI shows “Continuing means you agree to all terms”; the **Agree** button is prominent while **Decline** is buried across multiple screens. Users click through without truly understanding what the app will do with their data.

Technically, the system might persist `consent=true`. Yet that value fails to prove the user made an informed, voluntary, properly scoped choice. From a secure design standpoint, a Boolean flag also fails to capture **which purpose was consented to, under which notice version, for what duration, who decided, and how to withdraw it**.

**Consent** is an authorized subject’s affirmative indication of agreement to a specific processing purpose or operation after receiving appropriate information. In product design, systems must uphold three conditions:

- **Users understand:** they know what data will be used, for what purpose, by whom, and the consequences of choosing or declining.
- **Users genuinely choose:** they can agree or refuse without manipulative presentation; independent purposes have independent choices.
- **Systems enforce accurately:** only tasks within the consented scope proceed, sufficient evidence is retained, and later changes of mind are respected.

In module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, consent design applies least privilege, secure defaults, defense in depth, fail-safe error handling, trust-boundary recognition, and attack surface reduction. This is especially critical when products handle sensitive data, integrate partners, use tracking technologies, or deploy AI features powered by user data.

### 1.1. Consent Differs from Authentication and Authorization

| Concept | Core Question | Example |
| --- | --- | --- |
| **Authentication** | “Who is performing the action?” | Signing in with password and MFA |
| **Authorization** | “What actions may this principal perform on which resources?” | A user may view only data belonging to their own account |
| **Consent** | “Has the authorized subject approved this processing purpose?” | Allowing transaction history to personalize recommendations |
| **Lawful basis for processing** | “Why is the organization permitted to process this data under applicable rules?” | One activity may require consent; another may rely on a different legal basis depending on law |

Being signed in does not mean a user has consented to every use of their data. Having consented also does not grant an application access violating authorization. For example, even if customer A consents to personalization, the service does not gain permission to read customer B’s transaction history.

**Do not force consent onto every activity:** necessary security logging, fraud prevention, or contract fulfillment may rely on other bases/regulations depending on jurisdiction and business design. Never bundle mandatory operational data into an optional-purpose consent button and claim all processing occurs “because the user consented”. Legal and privacy teams must confirm applicable bases, purpose catalogs, and specific obligations prior to implementation.

## 2. Criteria for an Understandable Consent Choice

A good consent UI presents complete information while still letting users decide quickly, without forcing them to read a long legal document just to locate a refusal option.

### 2.1. Clear Content, Clear Consequences

Users should get answers right at the moment of decision:

1. **Who** is requesting to collect or use the data?
2. **Which data** will be used and from where?
3. **For what purpose** and what is the expected outcome?
4. **Who receives the data** (partners/partner categories), and does it leave the system?
5. **Is it mandatory?** If declined, which core features still work?
6. **How can the choice be changed?** Where to review or revoke it?

Example of a clearer request:

> **Personalize spending suggestions**  
> If you allow this, the app analyzes transaction categories and history in your account to suggest tailored spending plans. You can still view balances and transactions if you choose “Do not allow”. You can change this anytime under **Settings → Privacy**. [View data and retention details]  
> **[Allow personalization]   [Do not allow]**

Displayed text must match **actual data flows**, not merely sound pleasant on screen. If data is also sent to an AI vendor or stored for model training, that is material information to clarify within applicable scope and rules—never obscure it as “improving your experience”.

### 2.2. Purpose-Specific and Reversible

| Criterion | Expected Design | Red Flags to Fix |
| --- | --- | --- |
| **Granular** | Each optional purpose has its own explanation and choice | A single “Agree to all” button covering unrelated purposes |
| **Voluntary** | Declining optional purposes leaves independent features usable | Blocking unrelated features until marketing is accepted |
| **Affirmative** | Users actively toggle or select “Allow” | Pre-checked boxes; silence or scrolling counted as consent |
| **Accessible** | Clear buttons, plain language, keyboard and screen-reader support | Color/icons as sole differentiators; hard-to-find decline controls |
| **Reversible** | Easy to return to settings to withdraw or adjust | Revoking only via phone support or deleting the entire account |
| **Transparent** | Shows current status and explains when changes take effect | Clicking “Off” while optional processing silently continues |
| **Scoped** | Binds decision to purpose, user, and notice version | Reusing `consent=true` for newly added, undisclosed purposes |

**Dark patterns** are design practices that impede users from making their intended choice: dimmed decline buttons, guilt-inducing copy, pre-enabled options, repeated popups after refusal, or double negatives like “Uncheck if you do not want to opt out”. These create divergence between recorded choices and genuine intent.

### 2.3. Avoid Equating “Read” with “Consented”

These two states may require separate tracking. Seeing a notice about updated terms of service does not automatically mean a user consented to a new optional processing purpose. If an app needs to record notice acknowledgment, store acknowledgment evidence separately rather than flipping unrelated consents from `denied` to `granted`.

## 3. Designing Consent Screens Along the User Journey

Design around the usage context rather than a generic popup appearing at arbitrary times. The question to answer is: **what is the user about to do, and why does this decision appear right now?**

### 3.1. Two-Layer Information Model

- **Summary layer:** states the purpose, primary data, two equally prominent choices, and a link to learn more.
- **Detail layer:** describes data categories, processing methods, recipients, retention periods, preference management links/tools, and applicable rights.

Never hide information that alters the nature of the decision inside the detail layer. If sharing with external partners is central, users must see it before clicking agree.

### 3.2. Example Multi-Purpose Interface

```text
Privacy and Data Choices

Activities required to protect your account and process transactions
  Operated under applicable policies and processing bases.
  [See how data is protected]

You may choose these optional features:

[ ] Personalized spending suggestions
    Uses transaction history to suggest spending goals.
    If off, the app still shows transactions and basic reports.

[ ] Usage analytics to improve the interface
    Collects data-minimized interaction events to find UX issues.
    Does not affect account functionality if off.

[Save choices]                 [Do not allow optional purposes]

View full policy | Change anytime in Settings > Privacy
```

Sample checkboxes are **unchecked by default**. An interface may offer an “Allow all” button if permitted by policy, provided declining or choosing individually is not made unfairly harder. Never use a single “accept terms” checkbox to replace the separate choices above.

### 3.3. Accessibility Is Part of Security

Information and actions must work with screen readers, keyboards, touch devices, and zoom modes. Every checkbox needs a clear label; focus order must be logical; toggle states must be announced via text or semantic attributes, never color alone. Popups must clearly report save success or failure rather than auto-closing and misleading users into thinking their choice was saved.

Use short sentences, everyday words, and inline definitions for terms like “analytics data”. Translations must preserve the meaning of **allow**, **decline**, and **revoke**, never turning an active choice into a double negative. For users needing special assistance or legally authorized representatives, confirm requirements with legal/product teams before building dedicated flows.

## 4. From UI Choice to Enforcement Mechanism

A clear button still fails if the backend mishandles the choice. Consent must be modeled as a **scoped, historical decision**, checked wherever processing actually happens.

### 4.1. Minimum Fields to Define

| Field | Meaning | Design Principle |
| --- | --- | --- |
| `subject_id` | Deciding subject; derived from verified identity | Never trust an arbitrary client-supplied `user_id` |
| `purpose_id` | Specific processing purpose like `spending_recommendations` | Stable identifier; never reuse IDs for different purposes |
| `notice_version` | Version of the presented notice | Retain retrievable notice text; avoid storing only a version number |
| `decision` | `granted` or `denied` | Record only after an affirmative action |
| `recorded_at` | Server timestamp when decision was received | Synchronize clocks; never treat client time as authoritative |
| `effective_at`, `expires_at` | Effective and expiration times if applicable | Apply explicit rules for stale consent records |
| `source` | Controlled intake screen/flow | Never confuse with self-declared client headers |
| `actor_id` (when relevant) | Person or authorized representative making the change | Verify delegation rights; record minimum audit |

Not every system needs every field above; persisted data should match evidentiary, dispute-resolution, and data-minimization policies. However, a single Boolean cannot capture distinctions across purpose, timestamp, and notice version.

### 4.2. Proposed State Machine

For each **(subject, purpose, applicable version/policy)** tuple, the system can manage:

```mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Granted: Valid user consent
    Unknown --> Denied: User declines
    Granted --> Revoked: User revokes
    Granted --> Expired: Expired / scope no longer valid
    Denied --> Granted: New valid consent
    Revoked --> Granted: Re-consented validly
    Expired --> Granted: Re-consented for valid purpose/version
    Granted --> Granted: Valid metadata update
```

`Unknown` means **no valid consent evidence exists yet**, not that the user declined an unshown prompt. However, for **optional purposes requiring consent**, `Unknown`, `Denied`, `Revoked`, and `Expired` must all **deny execution** until a valid `Granted` decision exists.

To prevent stale `Granted` states from being reused after revocation, verify the policy version, purpose, and latest change event. Keep an immutable event history when auditing is required; use a current snapshot for validity checks only after update ordering is guaranteed.

### 4.3. Trust Boundary Diagram

```mermaid
flowchart LR
    U[User] --> UI[Frontend: notice and choices]
    UI -->|Authenticated API| API[Consent API]
    API -->|Verify identity & schema| STORE[(Decision store)]
    API -->|Outbox / change event| BUS[(Event bus)]
    BUS --> WORKER[Sync and revocation worker]
    APP[Data-using service] -->|Check at execution point| POLICY[Consent policy service]
    POLICY --> STORE
    APP -->|Only when permitted| JOB[Analytics / partner]
    WORKER --> JOB
    STORE --> AUDIT[Access-restricted audit trail]
```

Each boundary carries distinct risks: frontends can be modified; APIs can receive forged requests; events can arrive late or duplicate; caches can go stale; partners may lag in syncing; audit trails may contain private data. Therefore, **clients only express intent**, while enforcement must check at the backend and inside the service performing the processing.

## 5. Secure Consent Storage and Verification

### 5.1. API Design Without Client Trust

Illustrative API contract:

```http
GET /v1/me/consents
Authorization: Bearer <session-token>

POST /v1/me/consents/decisions
Authorization: Bearer <session-token>
Content-Type: application/json
Idempotency-Key: <random-unique-key>

{
  "notice_version": "privacy-v3",
  "decisions": [
    {"purpose_id": "spending_recommendations", "decision": "denied"},
    {"purpose_id": "product_analytics", "decision": "granted"}
  ]
}
```

The token and idempotency key above are placeholders and should never be logged verbatim. The API must derive `subject_id` from the server-verified session, check CSRF if using cookie sessions, validate schema and allowed `purpose_id`s, bind `notice_version` to real content, prevent duplicate requests, and enforce appropriate rate limits.

If `spending_recommendations` changes fundamentally to include third-party model training, old consent cannot silently carry over just because the ID matches. Re-evaluate scope, notice text, re-consent requirements, and state migration paths.

### 5.2. Checking Before Processing Data

This **pseudocode** illustrates an optional purpose that strictly requires consent:

```text
function may_process_optional_data(session, purpose_id, resource):
    subject = verify_authenticated_subject(session)
    require_authorized_access(subject, resource)

    policy = load_current_purpose_policy(purpose_id)
    if policy is missing or policy is disabled:
        return DENY

    decision = read_authoritative_consent(subject.id, purpose_id)
    if decision is missing:
        return DENY
    if decision.value != "granted":
        return DENY
    if decision.notice_version not accepted by policy:
        return DENY
    if decision.expired or decision.revoked:
        return DENY

    return ALLOW
```

The check must run **before reading, sharing, or processing data for the optional purpose**. Checking only when flipping a UI toggle fails because scheduled jobs, batches, retries, and direct API calls can bypass the UI. For long-running tasks, recheck at subsequent processing boundaries or before external transmission, matching the risk and published revocation SLA.

This design combines two independent conditions:

\[
\text{Permitted for purpose}
= \text{sufficient resource access rights}
\land \text{valid consent for purpose}
\]

This is a **model for consent-gated activities**, not a universal legal formula for every processing activity. Operations grounded in other bases require their own policies and controls.

### 5.3. Failures and Consistency

| Scenario | Safe Handling |
| --- | --- |
| Network fails before saving | UI reports **save failed**, never displaying the new choice as active |
| Same request retried | Idempotency prevents duplicate writes or double-emitted side-effect events |
| User changes choice on two devices | Order via server revision/version; show latest state and resolve conflicts clearly |
| Consent cache fails or is stale | For consent-gated optional activities, never treat cache miss as `granted`; configure TTL and invalidation |
| Consent revoked mid-job | Support halting/skipping next steps; recheck before sharing or starting new work |
| Event bus delayed or drops events | Outbox, retries, idempotent consumers, reconciliation, and sync-lag alerts |
| Service cannot reach policy service | Fail closed for optional consent-gated activities; show honest error status |
| Notice or purpose content changes | Evaluate validity of prior consent; prompt for a fresh decision when scope expands |

**Fail-safe** does not mean locking the entire app whenever the consent store briefly hiccups. Denial scope should attach strictly to **optional consent-gated features**; essential operations governed by separate mechanisms and bases continue under their own policies. This protects user choice without unnecessary availability failures.

## 6. Consent Revocation Must Take Real Effect

A **Disable personalization** toggle that updates the UI while nightly batch jobs keep processing data is an architectural defect.

A sound revocation flow should:

1. Authenticate the requester, identify the specific purpose, and allow direct withdrawal in settings.
2. Persist the updated state at the authoritative store with timestamp and revision; return accurate status to the UI.
3. Block **new** tasks for the revoked purpose at enforcement points.
4. Emit durable change events, sync relevant caches/workers/partners, and handle in-flight tasks according to policy.
5. Support verifying enforcement status, alerting on slow or failing sync targets, and fulfilling data requests per applicable regulations.

**Revoking consent does not automatically mean every historical record is deleted immediately.** Decisions around deletion, halting use, legal retention, or aggregated data depend on data type, processing basis, stated commitments, and applicable law. Products must accurately state what stops, when it takes effect, and what remains retained for other reasons. Never promise “instant deletion everywhere” if architecture and law do not allow it.

### 6.1. Example of Revocation Propagation

```text
T0  User turns off "Personalized spending suggestions".
T1  Consent API writes revision 18: denied; returns 200 after commit.
T2  Outbox emits ConsentChanged(subject, purpose, revision=18).
T3  Caches are invalidated; new jobs are denied at enforcement points.
T4  Running workers check revision before exporting data.
T5  Reconciliation confirms consumers have caught up to revision 18.
```

`revision` handles out-of-order events: a consumer must never overwrite a `denied` decision at revision 18 with a delayed `granted` event from revision 17. Avoid putting raw user identifiers on the event bus when a less-exposing internal identifier and stricter access control can be used.

Where partner synchronization is eventually consistent, define **acceptable propagation lag limits**, activities that must block immediately, and remediation procedures. Never describe revocation as “complete across all systems” merely because the API accepted the request.

## 7. Consent Viewed Through Threat Modeling and Secure Design

### 7.1. Commonly Missed Attack Paths

| Risk | Concrete Example | Recommended Control |
| --- | --- | --- |
| Subject spoofing | Client tampers with `subject_id` to consent for someone else | Bind decisions to verified identity; verify legitimate delegation |
| Consent bypass | Internal API or scheduled job processes data despite UI refusal | Enforce policy at processing points; test direct paths and background jobs |
| Replay and state overwrite | Old grant request arrives after revocation | Server-side revisions, idempotency, ordering and validity checks |
| UI state manipulation | Script flips checkboxes or fakes a saved banner | UI is merely a signal; backend checks policy and persists; protect against XSS/CSRF |
| Over-broad log access | Staff bulk-read consent history and user metadata | RBAC/ABAC, task-scoped access, access audits, export limits |
| Partner misses revocation | Worker keeps sending data after user turns it off | Partner contracts, pre-send blocking, syncing, and reconciliation |
| Silent policy drift | New purpose added under legacy logic | Versioned purpose catalog, change reviews, regression testing |
| Missing audit evidence | Unclear which notice version the user saw | Store retrievable notice version, timestamp, and controlled source |

### 7.2. Mapping Secure Design Principles

| Principle | Application to Consent |
| --- | --- |
| **Least privilege** | Each purpose accesses only needed data; consent log viewers have narrow scope; partners receive no out-of-agreement data |
| **Secure by default** | Optional consent-gated purposes start disabled; unknown or expired states never count as granted |
| **Defense in depth** | Combine clear UI, authenticated APIs, backend policies, data access bounds, auditing, and batch reconciliation |
| **Fail-safe error handling** | If consent cannot be verified, stop optional processing; report honestly and never silently re-enable |
| **Trust boundaries** | Never trust `consent=true` from browsers or message headers; verify identity and scope server-side |
| **Attack surface reduction** | Restrict bulk consent export endpoints, minimize collected metadata/PII, remove unused integrations |
| **Accountability** | Record decision source, notice version, change history, and cross-system update verification |

### 7.3. Protecting Consent Data

Consent records themselves can constitute sensitive behavioral or preference data in certain contexts. Limit stored fields, usage purposes, retention periods, and reader access. For consent evidence, store reconcilable IDs and protected decision histories; avoid saving raw IP addresses, full user-agents, or unnecessary form snapshots solely “for proof”.

Never treat consent as a shortcut to skip data protections. Even when users consent, systems still require **encryption, access control, bounded retention, clear purpose limits, and usage auditing**.

## 8. Measuring Consent Quality: Do Not Chase “Agree” Rates

If product teams optimize solely for “Allow” clicks, interfaces become harder to decline or misleading. Metrics must capture **comprehension, user control, and accurate enforcement**.

| Measurement Group | Verification Question | Example Indicators |
| --- | --- | --- |
| **Comprehension** | Can users accurately state the data/purpose and impact of declining? | Post-reading quiz accuracy; common misunderstanding errors |
| **Choice usability** | Can users locate decline options and pick purposes individually? | Task completion time; abandonment rate; misclick counts |
| **Accessibility** | Does it work with keyboards, screen readers, and zoom? | Focus, label, semantic state, and error announcement tests |
| **Consistency** | After saving, do UI and backend reflect identical state? | Decision mismatch rate, save errors, multi-device conflicts |
| **Revocation effectiveness** | Do optional tasks stop on schedule after withdrawal? | Cache invalidation lag, blocked job counts, sync backlog |
| **Access enforcement** | Are there policy bypasses or wrong-subject data reads? | API testing, record read permissions, anomalous access events |

Measurements must respect participant privacy. You do not need detailed personal data or full session recordings to spot confusing screens; use scoped testing, aggregated metrics, and appropriate tooling.

## 9. Pre-Release Testing

Build a test matrix covering UX, APIs, and background tasks:

| Scenario | Expected Outcome |
| --- | --- |
| New user has not chosen yet | All optional consent-gated purposes start disabled; UI shows nothing pre-checked |
| User declines one purpose | No data processed for that purpose; independent core features keep working |
| Grants purpose A, declines B | A operates strictly within described scope; B remains inactive |
| Consented then switched accounts | Decision never leaks onto the new subject |
| User revokes right as batch starts | Blocks new tasks and handles running jobs per policy |
| Offline or write failure | UI never reports saved without confirmation; backend keeps authoritative state |
| Conflicting updates from two devices | Version/revision resolves conflict; accurate final state displayed |
| Forged request with another user ID | Backend authenticates and rejects unauthorized modification |
| Duplicated or delayed change events | Consumer preserves latest revision without resurrecting old consent |
| New purpose or major notice change | Old consent does not silently expand beyond its valid scope |
| Keyboard and screen-reader usage | Labels, choices, errors, and statuses are perceivable and operable |
| Policy service or cache outage | Optional consent-gated processing halts appropriately and raises alerts |

UI testing should ask users open-ended questions: “What do you think happens if you choose **Do not allow**?”, “Where would you go to turn this off later?”, “Is data sent to third parties?”. If answers diverge from reality, fix the copy or flow—even if clicks were logged accurately.

## 10. Practice Scenario: AI-Powered Financial Recommendations

**Context.** A finance app lets users view spending history and offers an optional “Smart Suggestions” feature. Developers plan to send summarized transaction categories to an AI vendor to generate suggestions. The initial design features a pre-checked box labeled “Improve experience”, a **Continue** button that also saves consent, an API storing only `consent=true` on the profile, and a nightly batch sending data without rechecking state.

**Task:** fix the consent prompt, define scope, design revocation handling, and specify key tests.

### 10.1. Defect Analysis

1. **Insufficient specificity:** “Improve experience” hides that transaction data is sent to an AI partner.
2. **Non-affirmative choice:** a pre-checked box blurs using the service with making an optional decision.
3. **Missing scope/version:** `true` does not specify what processing or notice version was approved.
4. **No batch enforcement point:** UI changes cannot stop automated exports.
5. **Purpose creep risk:** if model training is added later, data could be reused beyond initial descriptions.

### 10.2. Design Proposal

**Primary prompt:**

> **Enable AI spending suggestions?**  
> If you choose **Allow**, the app sends data-minimized transaction categories and amounts to the AI provider listed in details to generate suggestions. This feature is optional. You can still view transaction history, reports, and make transactions when it is off. Turn it off anytime at **Settings → Privacy → AI Suggestions**.  
> **[Allow AI suggestions]   [Do not allow]**

Specific disclosures must match actual data flows and vendor contracts: strip or minimize identifiers where feasible, clarify retention, sharing, and whether data can serve other purposes. If a separate purpose such as model training exists, evaluate describing and requesting a separate choice under applicable policy.

**Technical flow:**

- Define `purpose_id=ai_spending_recommendations` with an explicit `notice_version`.
- When the frontend saves choices, the backend authenticates identity, validates the purpose, writes the decision and revision, and returns actual state to the UI.
- Both the suggestion API and nightly batch invoke `may_process_optional_data` before reading/sending data; caches support invalidation upon revocation.
- When disabled, the system blocks new jobs, handles pending jobs, syncs state to relevant components, and communicates exact revocation effect and limits.
- Write access-restricted audit records of decision changes without copying financial payload data into consent logs or revocation events.

**Verification:** signing into a new account shows the feature off; declining still allows viewing reports; enabling A and disabling B stay isolated; revoking before batch schedule stops batch export; consent-store outage never defaults batch to allow; forged requests cannot alter another account’s consent; screen readers and localized UI remain clear.

### 10.3. Self-Study Question

Suppose three months later, the AI vendor announces it will retain inputs longer to improve its models. What must you verify **before** changing the processing flow?

Hint: determine whether the purpose, scope, or data recipients changed; evaluate applicable bases and obligations; update notice content/version, relationship to stored consents, handling of prior tasks, and partner transfers. Never assume users who enabled “AI Suggestions” earlier agreed to the new terms.

## 11. Pre-Production Consent Design Checklist

- [ ] Purposes and processed data are written in concrete language matching actual behavior.
- [ ] Optional consent-gated activities are separated from activities relying on other processing bases.
- [ ] Users can grant, decline, choose granularly, and revoke easily; no pre-checked boxes or dark patterns.
- [ ] Disclosures cover recipients, consequences of refusal, effective timing, and links to full details.
- [ ] UI works with keyboards, screen readers, zoom, and vetted translations.
- [ ] Decisions are persisted per verified subject, purpose, notice version, status, and timestamp.
- [ ] APIs, scheduled jobs, and partners enforce permission/consent checks at real processing points.
- [ ] Missing, expired, declined, or unverifiable states are never treated as consented.
- [ ] Revocation reaches caches, queues, batches, and sharing flows with bounded lag and reconciliation.
- [ ] Consent records and audits follow least privilege, bounded retention, and avoid copying sensitive data.
- [ ] Tested dual-device conflicts, network failures, replays, forged requests, purpose changes, and accessibility.
- [ ] Product, engineering, security, and privacy teams agree on scope and acceptance criteria.

## Conclusion

**Understandable consent** empowers users to make informed choices and maintain control over time. The interface must accurately describe data, purposes, consequences, and revocation; the architecture must enforce those choices at real processing points, even during failures or multi-device updates. Pairing clear writing with backend enforcement, least privilege, secure defaults, and sufficient auditing turns consent from a mere click into a verifiable commitment.
