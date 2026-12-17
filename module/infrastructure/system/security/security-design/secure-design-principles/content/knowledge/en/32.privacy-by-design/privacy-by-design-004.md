# Consent and Preference

In secure system design, an application can encrypt data, restrict access permissions, and log thoroughly, yet still violate privacy if it uses data outside disclosed purposes, continues sending marketing after a user withdraws choice, or propagates incorrect consent states to downstream services. **Consent** and **preference** must be modeled as verifiable, updatable, and enforceable decisions across the entire data lifecycle.

This lesson belongs to the **Privacy by design** chapter of the **Security Design – Secure Design Principles** module. Content on consent and preference connects to **least privilege**, **secure defaults**, **defense in depth**, **trust boundaries**, **attack surface reduction**, and **fail-safe error handling**. The focus is technical design and architectural practice prior to implementation.

> A `consent=true` value does not by itself prove every processing activity is permitted. The system must know **who made the choice, for which purpose and scope, what notice was presented, whether the choice remains valid, and which components are using the data**.

Requirements governing consent, opt-out rights, age conditions, legal bases for processing, and retention vary by jurisdiction, industry, and data category. The examples below are design patterns; applicable real-world policies must be defined by legal/privacy teams and accountable stakeholders.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish consent, preference, notice, purpose, processing basis, opt-in/opt-out, and withdrawal.
2. Build a catalog of processing purposes and constraints to verify before using data.
3. Design transparent choice experiences, avoiding bundled purposes and misleading interfaces.
4. Record state, notice version, scope, actor, and trustworthy choice evidence.
5. Build server-side policy decision points and enforcement points across APIs, workers, batch jobs, SDKs, and providers.
6. Synchronize choice changes across queues, caches, consumers, and external processors.
7. Handle withdrawals, out-of-order events, offline choices, stale caches, and post-withdrawal processing risks.
8. Test integration, security, privacy, and recovery behavior when consent systems fail.

**Running Example:** a multi-tenant online learning platform supporting course enrollment, course notifications, marketing emails, personalized recommendations, and optional analytics. The system uses an identity service, consent ledger, campaign worker, analytics pipeline, and an external email provider. All IDs, scopes, thresholds, and policies in the example are illustrative.

## 2. How Do Consent and Preference Differ?

### 2.1. Consent Is Choice for a Processing Purpose

Consent represents a data subject's agreement within an applicable scope and under specific conditions. For processing activities relying on consent, the existence of a valid consent record is a prerequisite prior to processing.

A consent record is meaningful when it answers: which subject, which actor made the choice, which purpose, which data and recipients, which notice version, at what time, via what capture method, and whether it remains active or has been withdrawn.

Example: a user chooses to receive emails introducing new courses. This does not automatically include permission to share their learning profile with a separate advertising partner or collect all browsing behavior.

### 2.2. Preference Is How the User Wants the System to Behave

Preferences express user wishes or configurations, such as:

- Choosing email notifications instead of SMS.
- Receiving a weekly digest instead of daily messages.
- Disabling push notifications on one device.
- Preferring a Vietnamese UI locale.
- Opting out of content recommendations based on learning history.

**Not every preference is consent.** A preference adjusts how an activity with an already valid processing condition operates. Consent can be a prerequisite permitting an optional purpose. Both data types may appear on the same settings page, yet their semantics must remain separate.

| Concept | Question Answered | Example | Constraints |
|---|---|---|---|
| Consent | Did the subject agree to purpose P under applicable conditions? | Agreed to receive marketing emails | Purpose, scope, time, evidence |
| Preference | How should the activity happen? | Weekly email digest | Channel, frequency, language |
| Notice | What was the subject informed about? | Processing description, data, recipients | Content and version |
| Purpose | What is the data used for? | Personalized recommendations | Data usage boundary |
| Processing basis | On what basis did the organization establish the activity? | Consent or another basis | Depends on applicable context |
| Opt-out | Subject declines a type of activity | Do not receive promotional emails | Stop/restrict actions in scope |
| Withdrawal | Subject revokes previously recorded consent | Withdraws optional analytics consent | Update state and downstream |
| Privacy request | Subject exercises data-related rights | Access/deletion request | Separate privacy workflow |

### 2.3. Conclusions You Must Never Infer from a Single Toggle

**Being signed in does not mean consenting.** Authentication only verifies identity/session.

**Having a weekly frequency preference does not permit sending marketing.** Other purpose conditions must still be satisfied.

**Having consented yesterday does not mean consent is valid today.** Consent may be withdrawn, expired, or no longer cover a new purpose.

**Withdrawing one consent does not automatically delete all data.** Restricting use, retaining, deleting, or processing under another basis requires separate policy rules.

**Accepting terms of service should not be treated as blanket consent** to infer all optional purposes where applicable rules require distinct choices.

## 3. Purpose Catalog: The Origin of Every Decision

Before building checkboxes, align on a **purpose catalog**. This is a versioned inventory with clear owners and rules per processing activity.

| Purpose ID | Purpose | Example Data | Processors | Assessment Required |
|---|---|---|---|---|
| ACCOUNT_ACCESS | Account authentication and protection | User ID, session reference | Identity service | Account processing conditions |
| COURSE_DELIVERY | Deliver enrolled courses | Enrollment, progress | Learning service | Service terms and policy |
| SECURITY_AUDIT | Record anomalous access | Minimal security events | Security pipeline | Separate basis/policy |
| MARKETING_EMAIL | Send new course promotions | Contact reference | Campaign service, email provider | Contextual consent/opt-out |
| OPTIONAL_ANALYTICS | Optional usage behavior analytics | Events, pseudonymous ID | Analytics pipeline | Choice and purpose policy |
| RECOMMENDATION | Personalized suggestions | Learning history | Recommendation service | Specific scope and conditions |
| SERVICE_NOTICE | Notifications about active services | Enrollment, contact | Notification service | Separate essential notices from marketing |
| RESEARCH_SHARING | Share data for stated research | Transformed dataset | Research partner | Recipients, scope, conditions |

Purposes **do not necessarily share the same processing basis**. A rule forcing consent prompts for every operation can fail in the opposite way: interrupting essential processing or conflating activity types. Conversely, you cannot label advertising as "service operations" to bypass user choice.

### 3.1. Fields Required in the Catalog

Each purpose entry should document: purpose ID and version, plain-language description, owner, data categories, collection sources, recipients, established processing basis, subject scope, retention class, applicable rights/choices, evaluation conditions, unavailability behavior, enforcement channels, tests, and sunset plan.

### 3.2. Tracing Along the Data Lifecycle

For each purpose, answer:

1. **Collect:** where is data captured, under what notice and conditions?
2. **Use:** which services or jobs read and transform the data?
3. **Share:** which recipients, which data, and for what purpose?
4. **Derive:** do downstream derived datasets remain bound to the scope?
5. **Store:** where is data stored, and for how long?
6. **Change:** when a subject updates their choice, which components must update?
7. **Withdraw/expire:** how are new jobs stopped, historical data handled, and states reconciled?

A design that checks only at signup while ignoring data lakes, batch processing, and third-party providers creates privacy gaps at downstream boundaries.

## 4. UX of Consent and Preference Centers

### 4.1. Transparent Presentation

Each choice should have a direct label describing the action, such as "Receive emails introducing new courses," rather than "Enhance your experience." Explain data granularity, recipient types, and the effect of the choice in plain language. Avoid bundling marketing, tracking, and partner sharing into one vague checkbox.

### 4.2. Paths to Decline and Update Choices

Users must clearly see how to grant or decline consent, revisit the preference center, and withdraw consent. Interaction requirements vary by context, yet designs must avoid **dark patterns** such as hiding reject buttons, misrepresenting effects, or making the opposite choice disproportionately harder.

### 4.3. Default States

When an activity requires valid consent, `UNKNOWN` must never silently convert to `GRANTED`. Designs must distinguish:

- The user has not made a choice yet.
- The user actively declined.
- The user agreed to specific content at a specific time.
- The user withdrew a prior choice.
- Consent expired or no longer covers a modified scope.

Safe defaults **depend on purpose and real-world conditions**; never rely on a single product-wide `privacy=true` toggle.

### 4.4. Accessibility and Multi-Device Behavior

Preference centers must work with keyboards, screen readers, supported locales, and varying screen sizes. Users need clear feedback when a choice is recorded server-side versus still synchronizing. For offline apps, distinguish **saved on device** from **effective across the system**.

### 4.5. Do Not Treat the UI as Sole Evidence

A screenshot of a settings screen does not prove which notice version a user saw or that the actor took the action. Systems should store notice version, UI flow ID, timestamp, verified actor, and choice event, while avoiding unnecessary sensitive details.

## 5. Trust Boundaries and Threat Model

Consent flows traverse multiple components with different trust levels.

~~~mermaid
flowchart LR
    U[User / Device] --> N[Notice and Preference UI]
    N --> A[Privacy API]
    A --> I[Identity / Authorization]
    A --> L[(Choice Ledger)]
    A --> O[Transactional Outbox]
    O --> E[Privacy Change Event]
    E --> C[Cache / PDP]
    E --> M[Marketing / Analytics]
    E --> P[External Processor]
    C --> S[Application Enforcement]
    L --> V[Evidence / Audit]
    M --> V
    P --> V
~~~

**Client → Privacy API:** request bodies containing `subject_id`, `tenant_id`, consent flags, or timestamps are untrusted. The API verifies the actor and authorization to modify the subject's choices. Account for CSRF, replay, session hijacking, and account takeover.

**API → Ledger:** users and services hold distinct permissions. Never let campaign workers or clients directly mutate consent states to legitimize processing.

**Ledger → Consumer:** events can arrive late, duplicate, or drop. Consumers must authenticate sources, validate schemas, enforce idempotency, compare versions, and reconcile.

**Consumer → External Processor:** never assume a synchronous request took effect externally. Track acknowledgement state, retries, and escalations.

**Audit → Investigator:** choice history reveals user behavior, so reading/exporting evidence requires authorization and audit logging.

### 5.1. Threat Scenarios

| Scenario | Consequence | Control |
|---|---|---|
| Client sends `consent=true` for another user | Forged consent | Server-side AuthN/AuthZ, object ownership |
| User A modifies User B's preference | Privacy breach | Scope validation, rate limits, auditing |
| Old `GRANTED` event arrives after `WITHDRAWN` | Re-enables withdrawn consent | Monotonic versions, compare-and-set |
| Cache holds stale consent | Off-choice processing post-withdrawal | TTL/freshness, invalidation, rechecks |
| Outbox fails or event drops | Downstream unaware of new choice | Atomic outbox, reconciliation |
| Worker emails from stale list | Marketing after withdrawal | Recheck at send time |
| Support alters state without proof | Loss of accountability | Verified actor, delegation audit |
| Spoofed provider ack or replayed callback | Incorrect sync status | Producer authentication, idempotency |
| Consent logs contain tokens/raw requests | Sensitive data leak | Data minimization, field allowlist |
| Purpose ID meaning changes | Consent applied to undisclosed purpose | Purpose versioning and change review |

## 6. Consent States and Lifecycle

### 6.1. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> NOT_GRANTED: decline
    UNKNOWN --> GRANTED: valid consent
    NOT_GRANTED --> GRANTED: new consent
    GRANTED --> WITHDRAWN: withdraw consent
    GRANTED --> EXPIRED: condition expires
    GRANTED --> SUPERSEDED: scope changes
    WITHDRAWN --> GRANTED: re-consent
    EXPIRED --> GRANTED: re-consent
    SUPERSEDED --> GRANTED: new choice
~~~

| Status | Meaning | When Purpose Requires Consent |
|---|---|---|
| UNKNOWN | No sufficiently reliable evidence | Block/hold that processing |
| NOT_GRANTED | Not granted or declined | Do not process under consent |
| GRANTED | Matching, currently valid consent exists | Evaluate additional policies |
| WITHDRAWN | Prior consent has been revoked | Halt dependent activities |
| EXPIRED | Validity period or condition ended | Stop relying on old choice |
| SUPERSEDED | Notice content or scope changed | Re-evaluate under new version |
| INVALIDATED | Evidence determined invalid | Do not treat as `GRANTED` |

These states are architectural suggestions; systems may name them differently provided semantics and transitions are explicit.

### 6.2. Ordering of Choices

A user may consent at T1, withdraw at T2, and re-consent at T3. To prevent out-of-order events, assign monotonically increasing versions per **subject + purpose + scope** from the authoritative source. Never rely on device timestamps or consumer receipt times to decide which choice is latest.

### 6.3. Withdrawal Does Not Erase Decision History

For traceability, prior `GRANTED` events and newer `WITHDRAWN` events may need retention per policy. However, historical events must be protected, minimized, and never queried as active authorization instead of current state.

## 7. Choice Schemas and Evidence

Designs typically pair an append-only **choice event ledger** for history with a **current state projection** for fast lookups.

| Field | Purpose |
|---|---|
| `decision_id` | Stable choice/event identifier |
| `subject_ref` | Protected data subject |
| `actor_ref` | Verified identity of actor executing change |
| `tenant_scope` | Verified tenant boundary |
| `purpose_id`, `purpose_version` | Purpose and version |
| `notice_id`, `notice_version`, `locale` | Notice content displayed |
| `choice`/`status` | Choice status |
| `channel`/`scope` | Channel, device, or sender if applicable |
| `captured_at`/`effective_at` | Capture and effective timestamps |
| `source` | App/web/API/support/processor |
| `evidence_ref` | Minimized evidence reference |
| `sequence` | Authoritative monotonic version |
| `supersedes` | Prior decision replaced |

### 7.1. JSON Example

~~~json
{
  "decision_id": "choice_event_102",
  "schema_version": 2,
  "subject_ref": "subject_028",
  "actor": {"kind": "verified_user", "id": "user_028"},
  "tenant_scope": "tenant_009",
  "purpose": {"id": "MARKETING_EMAIL", "version": 3},
  "notice": {"id": "marketing-notice", "version": 7, "locale": "vi"},
  "status": "WITHDRAWN",
  "channel": "email",
  "captured_at": "2026-12-03T03:15:30Z",
  "effective_at": "2026-12-03T03:15:30Z",
  "source": "account_preference_center",
  "evidence_ref": "evidence_011",
  "sequence": 12,
  "supersedes": "choice_event_099"
}
~~~

All data is synthetic. Never embed emails, passwords, tokens, or raw session cookies in choice events just to prove consent.

### 7.2. Current Projection

~~~sql
-- Simplified PostgreSQL schema example; production requires full constraints and policies.
CREATE TABLE privacy_current_choice (
  subject_ref TEXT NOT NULL,
  purpose_id TEXT NOT NULL,
  scope_ref TEXT NOT NULL,
  decision_status TEXT NOT NULL,
  purpose_version INTEGER NOT NULL,
  notice_version INTEGER NOT NULL,
  version BIGINT NOT NULL,
  effective_at TIMESTAMPTZ NOT NULL,
  last_decision_id TEXT NOT NULL,
  PRIMARY KEY (subject_ref, purpose_id, scope_ref)
);
~~~

The current projection does not replace history. If multiple ingestion channels exist, enforce a single version authority and mutation permissions.

### 7.3. Transactional Outbox Pattern

~~~text
BEGIN TRANSACTION
    actor = authenticateAndAuthorizeChoiceUpdate(request)
    current = lockCurrentChoice(actor.subject, purpose, scope)
    validateTransition(current, requestedStatus, policyVersion)

    newVersion = current.version + 1
    appendChoiceEvent(actor, purpose, scope, requestedStatus, newVersion)
    updateCurrentChoiceIfVersionMatches(newVersion)
    appendOutboxEvent("privacy.choice.changed", newVersion)
COMMIT
~~~

This pseudocode assumes the event, projection, and outbox share a single transaction. Otherwise, define an explicit consistency strategy. Never publish `GRANTED` or `WITHDRAWN` to a queue and report success before the primary transaction commits.

## 8. Policy Decision and Enforcement at Point of Use

A UI showing consent does not prevent backend services from reading data. Checks must execute at the **actual point of data processing**, including API requests, batch workers, email campaigns, analytics SDKs, and provider exports.

~~~mermaid
flowchart LR
    R[Processing Request] --> E[Enforcement Point]
    E --> P[Policy Decision Point]
    P --> C[Purpose Catalog]
    P --> L[Current Choice]
    P --> I[Verified Identity / Scope]
    P --> E
    E -->|Allow| D[Process within scope]
    E -->|Deny/Hold| X[Do not execute]
    E --> A[Decision Audit]
~~~

### 8.1. Illustrative Evaluation Logic

~~~text
function canProcess(principal, subject, purpose, action, context):
    if not verifiedPrincipalAndAuthorizedSubjectScope(principal, subject):
        return DENY

    policy = purposeCatalog.lookup(purpose, context)
    if policy is unavailable:
        return DENY_OR_HOLD

    if not allowedBySecurityPolicy(principal, action, context):
        return DENY

    if policy.requiresConsent:
        choice = choiceStore.current(subject, purpose, context.scope)
        if choice is unavailable or choice.status != GRANTED:
            return DENY_OR_HOLD
        if not coversCurrentPurposeNoticeAndScope(choice, policy):
            return DENY

    if applicablePreferenceOrObjectionBlocks(subject, purpose, action):
        return DENY

    if not satisfiesRecipientMinimizationAndRetentionRules(policy, action):
        return DENY

    return ALLOW_WITH_LIMITED_SCOPE
~~~

Pseudocode does not determine legal bases. Detailed rules must be approved per context. **An enabled preference never creates processing authority if underlying conditions are unmet**; similarly, a privacy `ALLOW` never replaces authentication and authorization.

### 8.2. Recheck Before Side Effects

Suppose a worker queues an email job at 09:00 that executes at 09:10. If the user withdraws consent at 09:05, the enqueue-time state is insufficient to send. Workers must recheck at send time under a freshness policy. Likewise, batch audiences selected overnight must be re-evaluated before exporting or transmitting data.

### 8.3. Caching and Performance

| Mechanism | Advantage | Limitation |
|---|---|---|
| Direct ledger lookup every time | Closest to authoritative state | Depends on ledger availability |
| TTL cache | Lower latency | Introduces staleness window |
| Push invalidation | Fast propagation | Events can be delayed or lost |
| Hybrid recheck | Balances load and protection | Higher complexity; requires fallback |

Cached `GRANTED` states must never persist indefinitely during outages. Set freshness budgets based on risk and purpose, invalidate by version, signal stale states, and enforce policy-defined degraded modes.

## 9. Multi-Service Sync Using Versioned Events

~~~json
{
  "event_id": "privacy_change_019",
  "event_type": "privacy.choice.changed",
  "schema_version": 2,
  "subject_ref": "subject_028",
  "purpose_id": "MARKETING_EMAIL",
  "scope_ref": "email",
  "status": "WITHDRAWN",
  "choice_version": 12,
  "effective_at": "2026-12-03T03:15:30Z",
  "source_decision_id": "choice_event_102"
}
~~~

### 9.1. Consumers Must Be Idempotent

~~~text
onPrivacyChoiceChanged(event):
    assert trustedProducer(event)
    assert schemaValid(event)

    existing = localProjection.find(event.subject, event.purpose, event.scope)
    if existing and event.choiceVersion <= existing.choiceVersion:
        acknowledgeStaleOrDuplicate(event)
        return

    updateLocalProjectionWithVersionCheck(event)
    invalidateRelatedCachesAndQueuedActions(event)
    recordAppliedVersionAndTime(event)
    acknowledge(event.eventId)
~~~

Do not update a cache and assume queued jobs stopped. Each consumer must handle idempotency, version ordering, retries, transient errors, dead-lettering, replays, and reconciliation.

### 9.2. Avoid Last-Message-Wins

Suppose `GRANTED v8` arrives after `WITHDRAWN v10` due to network delay. Using "last received message wins" would re-enable a withdrawn purpose. Monotonic sequences and compare-and-set prevent old events from overwriting newer state.

### 9.3. Tracking Per-Consumer Synchronization

Record `applied_version`, `updated_at`, and `last_error` in critical consumers. Reconcile against the ledger to identify lagging consumers. A system may tell the user "choice recorded" once committed at the source, but must not claim "updated everywhere" while providers or jobs remain unconfirmed.

## 10. Cross-System Withdrawal

Withdrawal changes processing rights, impacting future actions and potentially existing data depending on purpose and applicable rules.

### 10.1. Workflow Steps

1. Verify actor, subject, and authorized scope of change.
2. Record `WITHDRAWN` with timestamp, sequence, purpose, and evidence.
3. Atomically update projection and outbox within platform capabilities.
4. Return an honest confirmation to the UI: choice recorded at source.
5. Halt new consent-dependent activities at enforcement points.
6. Propagate to caches, workers, schedulers, analytics, and external processors.
7. Evaluate historical or derived data under retention, deletion, or restriction policies.
8. Reconcile applied versions, address lagging consumers, and persist audit logs.
9. Resolve effects already dispatched to partners prior to withdrawal if needed.
10. Track and report incomplete statuses per policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Privacy API
    participant L as Ledger
    participant O as Outbox
    participant M as Campaign Worker
    participant P as Email Provider
    U->>A: Withdraw marketing email
    A->>A: Verify actor/subject/scope
    A->>L: Commit WITHDRAWN v12
    A->>O: Write event v12 in transaction
    A-->>U: Confirm recorded at source
    O->>M: privacy.choice.changed v12
    M->>M: Invalidate + recheck queued jobs
    M->>P: Suppression/update request
    P-->>M: Ack when available
    M->>L: Applied-version evidence
~~~

### 10.2. No Automatic Rollback for External Side Effects

If a provider already sent an email prior to withdrawal, modifying the database cannot "recall the email from an inbox." If a job is pending, evaluate cancel APIs and provider status. Distinguish between cancellation sent, recipient acknowledged, and actual side effects.

### 10.3. Derived Data and Data Lineage

If the system built personalized profiles, analytics datasets, or external shares, deleting raw source events alone does not guarantee downstream copies/derivations are handled. Maintain data lineage: purpose, dataset version, storage locations, processors, and retention. Apply deletion/restriction rules contextually; never assume withdrawal automatically equals deleting all user data.

## 11. Preferences by Channel, Tenant, Account, and Device

A preference may be scoped by:

- **Purpose:** turn off optional analytics or personalization.
- **Channel:** marketing email off while SMS is evaluated independently.
- **Frequency:** weekly emails instead of daily when sending is permitted.
- **Device:** push off on device A while device B retains its own configuration.
- **Tenant or sender:** choices within organization A do not automatically cover organization B.
- **Time window:** snooze notifications for an explicit period.

### 11.1. Decision Matrix

| Consent / Condition | Preference | Action | Example Decision |
|---|---|---|---|
| Marketing `GRANTED` valid | email on, weekly | Send email | May send on schedule |
| Marketing `GRANTED` valid | email off | Send email | Block |
| Marketing `WITHDRAWN` | email on from stale cache | Send email | Block |
| Marketing `UNKNOWN` | email on | Send email | Do not allow if consent required |
| Marketing `GRANTED` valid | SMS off | Send SMS | Block |
| Analytics `NOT_GRANTED` | tracking enabled in old client | Collect optional data | Block at SDK/API |
| Security audit under separate policy | marketing disabled | Write minimal audit | Evaluate under security purpose |

### 11.2. Merging Preferences on Sign-In

If an unauthenticated user sets a device-level preference and later signs into an account with different settings, apply an explicit merge policy. Do not silently link anonymous data with account identity in ways creating an unapproved purpose. Never let stale device settings overwrite an account-level withdrawal simply because the device synced late.

## 12. Authority and Evidence for Representative Actions

### 12.1. Support Agents

When a support agent updates preferences on a user's behalf under workflow, audits must record the **actual actor** (the agent) and the **subject** (the customer), plus reason, approval/delegation reference, and expiration if any. Never log it as if the account owner clicked directly.

### 12.2. Representatives and Special Conditions

Some contexts involve minors lacking legal capacity to consent, guardians, or authorized representatives. Age thresholds and representative verification depend on applicable laws and policies; never hardcode a single universal age threshold. Retain evidence of representative scope, validity period, and authorization; a self-asserted checkbox is not sufficient across all situations.

### 12.3. Anonymous Choices

When signed-out users make choices, state may be tied to a browser/device identifier. Do not assume a cookie ID equals an individual's identity. If later linked to an account, apply clear policies on purpose, retention, evidence, and conflict resolution.

## 13. Audit Trail and Consent Integrity

Sound evidence answers: who made the choice, through which flow, after viewing which notice version, for which purpose, what status, when, and which event superseded it.

### 13.1. Recorded Evidence vs. Legal Validity

A `GRANTED` row does not by itself prove the UI was transparent, the actor was authorized, or all legal conditions were met. Review UX, policies, authentication sources, and event flows. Audit records are bounded technical evidence, not absolute legal conclusions.

### 13.2. Protecting the Ledger

- Restrict append writes by service/role; users cannot arbitrarily edit history.
- Prevent modification/deletion of recorded events; separate application permissions from audit admin privileges.
- Encrypt in transit and at rest with independent key management matched to risk.
- Audit changes to policies, notices, purposes, and admin privileges.
- Use integrity checks/anchors where appropriate and protect anchors independently.
- Verify completeness by reconciling accepted commands, ledger entries, and outbox events.
- Define retention, legal holds, and lawful deletion/de-identification rules.

An intact hash chain only proves events **already written into the chain**; it does not prove events were never dropped before writing.

### 13.3. Data Minimization in Evidence

Never store raw passwords, tokens, cookies, full request bodies, or sensitive behavioral logs merely "for evidence." Prefer opaque IDs, notice versions, evidence references, source codes, and minimal audit fields. Restrict read access to choice history by tenant and role.

## 14. Fail-Safe Defaults on Failure

| Simulated Failure | Behavior to Consider | Pitfall to Avoid |
|---|---|---|
| Cannot read consent for consent-based purpose | `DENY/HOLD`, record degraded state | Defaulting to `GRANTED` |
| Cached consent exceeds freshness budget | Recheck or hold | Using stale cache indefinitely |
| Outbox write fails | Roll back mutation transaction or equivalent | Ledger changes while downstream stays unaware |
| Out-of-order events | Compare sequence, ignore older version | Last message wins |
| Worker lacks purpose | Reject/quarantine and audit | Treating all data as usable |
| Provider fails to ack withdrawal | Retry, escalate, block new data flows | Claiming updated everywhere |
| API request spoofs subject | AuthZ deny, no mutation | Trusting client body |
| Notice/policy version unclear | Hold/re-evaluate | Reusing old consent for new purpose |
| Queue overloaded | Backpressure, durability, alerting | Silently dropping events |
| Mandatory service operating under another basis | Apply separate policy and minimize data | Blocking everything on a marketing toggle |

Apply fail-safe principles **per purpose and risk**, without letting a consent service outage disable authentication or unconditionally block legitimate non-consent workflows.

## 15. End-to-End Example: User Withdraws Marketing Email

Suppose a platform has `user_28`, marketing emails, and course notifications. The user consents to marketing at T1, sets weekly frequency at T2, and withdraws consent at T3.

| Milestone | State | Expected Impact |
|---|---|---|
| T0 | `UNKNOWN` | No marketing when purpose requires consent |
| T1 | `GRANTED v7` | Marketing may be scheduled per policy |
| T2 | Frequency `WEEKLY` | Do not exceed frequency |
| T3 | `WITHDRAWN v9` | Block new marketing processing |
| T4 | Worker holds job queued before T3 | Recheck and skip sending if consent-dependent |
| T5 | Provider acks suppression | External update evidence recorded |
| T6 | Send technical course alert | Evaluated under separate purpose, not bundled with marketing |

### 15.1. Bug 1: Campaign List Snapshotted Too Early

Campaign service selects recipients at 08:00. The user withdraws consent at 08:05. Worker sends at 08:10 using the 08:00 snapshot without rechecking.

**Root Cause:** evaluating processing eligibility at scheduling time instead of execution/side-effect time.

**Fix:** treat the snapshot as a candidate set; recheck current choice at send time, enforce freshness limits, and handle ledger errors per policy. Reconcile with the provider if a send command was already accepted.

### 15.2. Bug 2: Old Message Re-Enables Consent

`WITHDRAWN v9` arrives before `GRANTED v7`. The consumer applies events in arrival order, flipping status back to `GRANTED`.

**Root Cause:** lack of version ordering.

**Fix:** source-assigned monotonic versions per subject/purpose/scope; consumers use compare-and-set and track applied versions; stale events are ignored for state while optionally audited.

### 15.3. Bug 3: Promotional Email Labeled as Service Notice

A campaign promotes a new course, yet engineers tag it with `SERVICE_NOTICE`. Marketing consent checks are skipped.

**Root Cause:** purpose mapping tied to API/template names rather than actual content and intent.

**Fix:** owned purpose catalog, template/campaign review workflows, purpose validation, and content-category testing. Never use technical labels to legitimize off-purpose processing.

### 15.4. Bug 4: Provider Not Yet Updated

The source ledger shows `WITHDRAWN`, yet the email provider still holds a list synced yesterday. The UI claims "removed from all systems."

**Root Cause:** missing external sync status and evidence.

**Fix:** report accurately "choice recorded" at source; track provider acks, retries/escalations, gate new sends, and never claim completion without evidence.

## 16. Testing Consent and Preference

### 16.1. Positive and Negative Tests

| Test Case | Trigger | Expected Outcome |
|---|---|---|
| New consent | Authenticated user selects valid purpose | `GRANTED` event with notice/evidence |
| Refusal | User declines | No optional consent-dependent processing |
| Withdrawal | `GRANTED` → `WITHDRAWN` | Stop new processing and emit sync event |
| Re-consent | User consents again post-withdrawal | New version, new evidence |
| Frequency | Selects weekly | Does not exceed cadence when eligible |
| Cross-tenant request | User A modifies User B | Deny; zero mutation |
| Client actor spoof | Header/body spoofs admin | Untrusted values ignored |
| Notice scope change | New purpose no longer covered | Prior consent treated as invalid |
| `UNKNOWN` state | No ledger record | Never defaults to `GRANTED` |
| Provider outage | Withdrawal sync pending | Retry, alert, honest status |
| Queued job | Job created before withdrawal | Rechecked prior to execution |
| Duplicate event | Same event ID redelivered | Idempotent |
| Out-of-order | Old `GRANTED` arrives after `WITHDRAWN` | Does not overwrite newer state |
| Offline UI | Device unsynced | Shows pending, does not assert applied |

### 16.2. Failure Injection

Simulate DB transaction failures, outbox relay failures, cache invalidation failures, queue backlogs, worker restarts, provider timeouts, clock skew, dropped events, and duplicate events. For each case, verify **source state**, **enforcement points**, **audit trails**, **alerts**, and **cleanup**—not merely HTTP responses.

### 16.3. Security Tests

Verify AuthN/AuthZ and object ownership on update APIs; test CSRF/replay, session expiry, tenant isolation, service identities, ledger admin permissions, log redaction, evidence read scoping, and support delegation. The `subject` field in requests is untrusted input and never grants mutation rights.

### 16.4. Data Quality and Contract Tests

Verify every event includes `event_id`, `schema_version`, `purpose_id`, `subject/scope`, `status`, `source`, and `sequence`. Consumers must support published versions, reject/quarantine malformed events, never silently drop them, and never treat missing status as `GRANTED`.

## 17. Measuring Operational Effectiveness

| Metric | Practical Definition | Pitfall to Avoid |
|---|---|---|
| Successful choice write | Valid commands committed to ledger | Counting HTTP 200 alone |
| Withdrawal propagation lag | Time from effective time to applied version at consumers | Ignoring offline consumers |
| Stale-processing violations | Actions executed after state blocked them | Assuming "no log = no violation" |
| Consumer coverage | Percentage of relevant services synced to version | Counting only online subscribers |
| External ack completion | Percentage of providers confirming within budget | Equating request sent with completed |
| PDP latency | p50/p95/p99 and timeouts per purpose | Ignoring `UNKNOWN`/degraded states |
| Evidence completeness | Choices containing purpose/notice/actor/sequence | Counting total events only |
| Privacy incident count | Processing violating choice or scope | Grouping all issues as "communication issues" |
| Reconciliation backlog | Consumers lagging current version | No assigned backlog owner |
| UX choice completion | Users accurately achieve intended settings | Measuring opt-in click rate alone |

Set sync latency budgets aligned with purpose and risk; illustrative numbers never replace real SLOs or compliance obligations.

## 18. Migrating from a Single-Boolean System

Many legacy apps store `marketing_opt_in` or `email_enabled` without purpose or notice versions. When migrating:

1. Inventory all state locations, including CRMs, campaigns, providers, and local storage.
2. Determine the real history/meaning of legacy flags; never infer consent for new purposes.
3. Classify records with sufficient, missing, or conflicting evidence.
4. Deploy the purpose catalog, ledger, state projection, and APIs first.
5. Migrate via approved mappings, keeping uncertain records as `UNKNOWN`.
6. Cut over consumers incrementally from legacy to authoritative sources with reconciliation.
7. Test app and schema rollbacks so newly captured `WITHDRAWN` states are never lost.
8. Remove legacy paths only after proving zero clients or jobs remain on them.

**Never flip `UNKNOWN` to `GRANTED` to preserve marketing volume.** During schema changes, verify canaries, event versions, and concurrent batch jobs.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Single system-wide boolean consent | Improperly bundles purposes | Purpose + scope + status |
| Treating consent as permanent | Ignores withdrawal | Current state/time/version |
| Trusting only UI toggles | Easily spoofed | Server PDP |
| Missing consent enables feature | Fail-open | Protective default policy |
| Marketing toggle blocks security audit | Conflates processing bases | Separate purposes |
| Updating UI only on withdrawal | Downstream keeps running | Outbox, events, enforcement |
| Worker checks only at enqueue | Stale jobs still execute | Recheck before action |
| Consumer last-message-wins | Stale events re-enable `GRANTED` | Monotonic versions |
| Claiming complete before provider ack | False status | Sync/reconciliation with evidence |
| Omitting notice version | Cannot substantiate choice | Versioned notices |
| Ledger stores raw tokens/excess PII | Information leakage | Data minimization |
| Support updates without audit | Broken accountability | Actor, subject, delegation |
| Sharing data without lineage | Difficult post-withdrawal cleanup | Purpose-aware data mapping |
| Rolling back schema to old layout | Loses newer state | Expand–migrate–contract |
| Ledger outage leads to indefinite caching | Choice violation | Freshness and fail-safe |
| Labeling every notification as service | Disguised marketing | Content/purpose review |

## 20. Architecture Review Checklist

### 20.1. Purpose and UX

- [ ] Catalog defines purpose, owner, processing basis, data, recipients, and version.
- [ ] Consent is distinguished from preferences and other rights/policies.
- [ ] Notices are clear, versioned, and localized appropriately.
- [ ] UI separates essential purposes and provides clear decline and withdrawal paths.
- [ ] `UNKNOWN` never defaults to `GRANTED` when consent is required.
- [ ] Review processes govern changes to purposes, providers, and templates.
- [ ] Users see accurate recorded vs. synced statuses.

### 20.2. Identity and Data

- [ ] Actor, subject, and tenant are verified at API boundaries.
- [ ] Client-asserted subjects/consents are never trusted.
- [ ] Consent records store scope, status, effective time, sequence, and evidence.
- [ ] Ledger, projection, and outbox maintain consistency.
- [ ] Audits enforce least privilege and appropriate retention.
- [ ] Tokens, cookies, and sensitive raw requests are never stored.
- [ ] Support/representative actions clearly record actor and delegation.

### 20.3. Enforcement and Operations

- [ ] All consumers are purpose-aware and evaluate policies accurately.
- [ ] Workers recheck prior to critical side effects.
- [ ] Outbox, retries, deduplication, and version ordering are tested.
- [ ] Caches enforce TTL/freshness and proper invalidation.
- [ ] Purpose-specific degraded modes exist for ledger outages.
- [ ] Providers have contracts, acknowledgements, and escalations.
- [ ] Reconciliation detects unsynced consumers.
- [ ] Data lineage covers batches, data lakes, and derived data.

### 20.4. Testing

- [ ] Positive, negative, security, and boundary tests have clear ground truth.
- [ ] Late, duplicate, dropped, and rollback event cases are covered.
- [ ] Cross-tenant, actor spoofing, and CSRF tests exist.
- [ ] Offline UI, accessibility, and unsynced-status warnings are tested.
- [ ] Propagation lag and stale-processing violation SLOs are tracked.
- [ ] Cleanup and evidence exist for test scenarios.

## 21. Case Exercises

### A. Old Event Overwrites New State

A user withdraws marketing at 10:05, producing version 12. An offline app replays `GRANTED` version 10 at 10:07. The server uses the latest-arriving request as current state.

**Requirement:** design a bug-prevention mechanism.

**Hint:** server-assigned versions, compare-and-set, append-only history, and authorization checks for new decisions. Never treat stale sync retries as fresh consent.

### B. Marketing Job Runs After Withdrawal

An email list is compiled before a user withdraws consent. The worker sends after withdrawal time.

**Requirement:** identify the proper enforcement point.

**Hint:** treat lists as candidate sets; workers recheck at send time; caches enforce freshness, ledger errors hold execution, and provider suppressions stay synchronized.

### C. Bundled Purposes

An app presents one checkbox "improve experience" used for both analytics and sharing data with advertisers.

**Requirement:** redesign purpose, notice, and UI.

**Hint:** clarify data types, recipients, and applicable conditions; offer distinct choices where needed and never infer broad processing from vague consent.

### D. Client Spoofs Subject

User A's client submits a preference update with `subject_ref=user B`.

**Requirement:** identify the violated trust boundary.

**Hint:** server-side AuthN/AuthZ, object ownership, and tenant scoping; audit denials and never mutate B's data.

### E. Provider Not Updated

Ledger records `WITHDRAWN`, yet the provider never acks. The UI announces "updated across all systems."

**Requirement:** design states, retries, and messaging.

**Hint:** separate source-committed from downstream-applied; track acks, retry/backoff/escalation, and avoid claiming completion without evidence.

### F. Consent Without Notice Version

The system stores only `GRANTED` and timestamp; over a year, notice wording changed several times.

**Requirement:** evaluate provability and fix the architecture.

**Hint:** store notice ID/version/locale, purpose version, source, actor, and evidence per policy; never infer past notices from current copy.

### G. Ledger Outage

A recommendation worker holds a cached `GRANTED` from yesterday but cannot recheck at processing time.

**Requirement:** propose safe behavior and test coverage.

**Hint:** evaluate freshness budgets, `DENY/HOLD` when purposes require consent and data is stale, record degraded mode, alert, retry, and verify post-recovery.

## 22. Conclusion

**Consent** is agreement within a defined scope and conditions; **preference** is a choice about how an activity behaves. Both must be engineered alongside a purpose catalog, notices, states, evidence, authorization, and enforcement mechanisms. A UI checkbox only matters when decisions are accurately recorded at the source, evaluated at the point of processing, and propagated to every relevant component.

Privacy by design requires systems to know **who chose what, for which purpose, when, and how updates are enforced**. With least privilege, secure defaults, clear trust boundaries, versioned events, outbox patterns, point-of-use rechecks, and downstream reconciliation, user choice becomes a verifiable and durable system property.
