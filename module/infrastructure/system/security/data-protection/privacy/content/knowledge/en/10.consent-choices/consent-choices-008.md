# Consent State Management

> **Chapter:** Consent and Choices  
> **Scope:** Managing data subject consent as an end-to-end process across the processing lifecycle: transparent choice requests, recording and demonstrating states, updating/withdrawing, syncing to recipients, purpose limitation, retention and deletion, handling related rights, and privacy impact assessments (PIA/DPIA).

## Learning Objectives

After this lesson, learners can:

1. Explain the differences among **valid consent**, **current consent state**, **historical events**, and **choice-recording evidence**.
2. Design a **state machine** to manage unasked, pending confirmation, granted, declined, withdrawn, expired, and invalidated states without conflating them.
3. Model consent by **subject + purpose + processing context**, bound to notice version, timestamp, channel, and usage scope.
4. Distinguish activities based on **consent** from activities potentially resting on **other processing bases**, avoiding using consent as a blanket processing license.
5. Implement **privacy by default**, safe concurrent updates, pre-send state checks, and propagating changes to queues, SDKs, or vendors.
6. Design tests, audit trails, evidence retention limits, and subject-rights fulfillment workflows aligned with applicable law.

## 1. Why Is `consent = true` Insufficient?

Suppose a user registers for a webinar and enters an email to receive a ticket. The form also offers an option to receive event newsletters. The system stores only:

```json
{
  "userId": "user-123",
  "email": "attendee@example.test",
  "consent": true
}
```

This record cannot tell you:

- Did the user agree to **newsletters**, **SMS messages**, **ad cookie tracking**, or something else?
- Which **notice content/version** did they read?
- **When**, via which channel, and by what action was the choice recorded?
- Is the consent still active, or was it **withdrawn** on another channel?
- Was the choice truly free, or was the consent box pre-ticked?
- Are there special conditions for data categories, age groups, recipients, or applicable countries?
- Which systems received the data and must stop processing when state changes?

A boolean cannot answer these questions. If the same value unlocks all marketing, behavioral analytics, and advertising, the organization easily processes outside what the user chose.

**Consent state management** is the design and operation of mechanisms determining whether a **consent-based** processing activity may run **at the current time and within a specific scope**, while storing proof and propagating changes to relevant systems.

Key insight: **current state answers whether processing is allowed right now; event history answers why the system trusts that state is accurate.**

## 2. Consent, Choices, and Processing Bases Are Distinct Concepts

In many data protection frameworks, consent is only **one** potential processing basis. Other bases, if permitted by applicable law in context, may relate to contract performance, legal obligations, public tasks, or other conditions.

| Concept | Content | Example |
| --- | --- | --- |
| **Processing purpose** | Why data is used | Sending webinar tickets; sending newsletters; counting visits |
| **Processing basis** | Legal condition/ground for processing | Consent for newsletter activities if appropriate |
| **Consent** | Meaningful choice by subject for a defined activity and scope when this basis applies | Opting in to email newsletters |
| **Preference** | Service preferences/settings; may or may not coincide with legal consent | Choosing UI language, email frequency |
| **Consent state** | Current conclusion on choice for a purpose/activity | `GRANTED`, `WITHDRAWN`, `DENIED` |
| **Consent evidence** | Data proving how a choice was captured and governed | Notice version, timestamp, method, confirmation event |

**Example:** Using an email to send tickets to registrants need not default to marketing consent; determine the appropriate basis for transactional functionality under applicable law and contracts. When a user withdraws newsletter consent, the system must stop **activities relying on the withdrawn consent**, without automatically halting transactional messages backed by an independent basis.

Conversely, never use the existence of a transactional basis as an excuse to drop an email into new marketing campaigns without evaluating purpose, basis, notice, and rights.

### 2.1. Consent Conditions Requiring Examination

In frameworks requiring freely given, specific, informed consent expressed via unambiguous affirmative action, evaluate:

- **Freely given:** genuine choice, no coercion inside a service where secondary purposes are unnecessary.
- **Specific:** choices distinguish independent purposes, avoiding bundling all processing into one button.
- **Informed:** subjects receive clear explanations of purpose, processors, scope, and required details.
- **Unambiguous:** actions show genuine subject choice; never treat pre-ticked boxes as valid consent by default.
- **Withdrawable when applicable:** withdrawal mechanisms are accessible and enforced effectively without unreasonable hardship.
- **Demonstrable:** store appropriate proof for accountability rather than relying on assumptions.

Exact conditions, form requirements, sensitive-data rules, and children's rules depend on **applicable regulations**. Never infer that one checkbox pattern automatically satisfies every country or sector.

## 3. Purpose-Based Consent Management Model

An organization may use email for ticket delivery, newsletters, surveys, and partner marketing. Avoid one `globalConsent` key covering everything.

### 3.1. Processing Activity Identifier Key

A suitable governance key may look like:

```text
(subject_id, purpose_id, processing_context)
```

Where:

- `subject_id`: subject reference identifier; the ID itself can be personal data since systems can link it back to a person.
- `purpose_id`: specific, stable, approved purpose, e.g. `event_newsletter_email`.
- `processing_context`: context needing separation if any, such as brand, account, partner, channel, or product scope. Not every application needs this field.

**Notice version (`notice_version`)** should bind to the **choice/evidence record**, rather than turning a user into a new entity whenever text updates. If processing scope changes significantly, assess whether a new choice, supplemental notice, or other measure is needed under rules.

Never allow clients to invent arbitrary `purpose_id` or `notice_version` values and treat them as valid records; approved purpose catalogs and versions must be defined by server-side governance.

### 3.2. Illustrative Purpose Table

| `purpose_id` | Data Potentially Used | Recipients | Choice Scope |
| --- | --- | --- | --- |
| `event_ticket_delivery` | Email, event ID, registration ID | Approved ticket-delivery service | Transactional flow; processing basis assessed separately, independent of newsletter box |
| `event_newsletter_email` | Email and needed choice metadata | Newsletter sender | Choice to receive event emails within notice scope |
| `event_sms_reminder` | Phone number, event ID | Approved SMS provider | Choice to receive SMS if feature exists |
| `analytics_optional` | Approved IDs/events for optional analytics | Permitted analytics system | Only after appropriate processing conditions are met |
| `advertising_tracking` | Cookies/device IDs per assessed scope | Approved SDKs/ad parties | Dedicated advertising purpose; do not bundle with essential analytics |

Purpose names in the table are illustrative only. There is no universal rule that all analytics rely on consent; organizations must evaluate bases and obligations by activity, context, and applicable law.

## 4. Designing a State Machine Instead of a Boolean Field

States must be clear enough to avoid confusing **never chosen**, **actively refused**, **consented then withdrawn**, and **no longer meeting validity conditions**.

### 4.1. Reference State Set

| State | Meaning | Allow Consent-Based Processing? |
| --- | --- | --- |
| `NOT_ASKED` | No choice record, no consent evidence | **No** |
| `PENDING_CONFIRMATION` | Flow started yet designed verification step incomplete | **No** |
| `GRANTED` | Validly recorded consent, still within scope and validity | **Yes**, if all other conditions are met |
| `DENIED` | Subject actively refused this purpose | **No** |
| `WITHDRAWN` | Previously consented, later withdrawn | **No** for future processing relying on that consent |
| `EXPIRED` | Consent no longer valid under a properly defined rule/time | **No** |
| `INVALIDATED` | Evidence or conditions no longer sufficient, e.g., invalid capture detected | **No** |

`NOT_ASKED` is often represented by **the absence of a current state row**, avoiding creating rows for every user–purpose pair. `PENDING_CONFIRMATION` is a technical state for flows with extra confirmation, **not a rule that law always mandates double opt-in**.

`EXPIRED` should exist only when a valid expiration rule is defined (e.g., time limit or processing scope shift); **never arbitrarily set a fixed expiry on every consent**. `INVALIDATED` applies when evidence/conditions are judged invalid, never as a way to wipe history to hide bugs.

### 4.2. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> NOT_ASKED
    NOT_ASKED --> PENDING_CONFIRMATION: Start verification if needed
    NOT_ASKED --> GRANTED: Valid consent selection
    NOT_ASKED --> DENIED: Active refusal
    PENDING_CONFIRMATION --> GRANTED: Verification completed
    PENDING_CONFIRMATION --> DENIED: Refusal / discontinued
    GRANTED --> WITHDRAWN: Withdraw consent
    GRANTED --> EXPIRED: Validity rule applies
    GRANTED --> INVALIDATED: Invalid evidence
    DENIED --> GRANTED: Valid new consent
    WITHDRAWN --> GRANTED: Re-consent with new evidence
    EXPIRED --> GRANTED: Fresh consent collected
    INVALIDATED --> GRANTED: Validly re-collected after review
```

This diagram is a reference model, **not a claim that every transition is valid under all regulations**. For flows requiring verification, `GRANTED` may only be set after meeting conditions. Refusal or withdrawal can be represented as events superseding current state.

### 4.3. Key State-Transition Principles

1. **Default to disallowing consent-based processing when state is unknown.** Disconnection from the preference service must never mean `GRANTED`.
2. **Withdrawal is not "never consented."** Keep minimal change traces for accountability within appropriate scope.
3. **Re-consenting is a new event.** Never mutate an old withdrawal event to `true`.
4. **Changing purpose or scope does not auto-migrate choices.** Assess change severity and new choice/notice requirements.
5. **Never infer consent from silence or unverifiable behavior**, unless a specific mechanism genuinely meets applicable legal mandates.
6. **Refusal and withdrawal must not keep running SDKs/pipelines using old consent.**
7. **Event time differs from sync time.** Consumers receiving delayed messages must never resurrect stale states.

## 5. State Management Flow from Choice to Enforcement

```mermaid
flowchart LR
    PERSON[Data Subject] --> UI[Form / Preference Center]
    UI --> API[Consent API]
    API --> POLICY[Check purpose, notice, and conditions]
    POLICY --> STATE[(Current Consent State)]
    POLICY --> HISTORY[(Consent Event History)]
    POLICY --> OUTBOX[(Transactional Outbox)]
    OUTBOX --> BUS[Event Bus]
    BUS --> EMAIL[Email/SMS Sender]
    BUS --> SDK[Analytics / Tag Manager]
    BUS --> PARTNER[Approved Processing Partner]
    EMAIL --> CHECK[Re-check processing rights at time of use]
    CHECK --> SEND[Send only if conditions met]
    HISTORY --> AUDIT[Accountability, rights request handling]
```

**Current state** enables fast decisions, **event history** traces decision origins, **outbox/event bus** propagates updates, and **consumers** must enforce independent checks. Updating only a database without handling newsletter queues or already-loaded SDKs fails to fully enforce withdrawal.

## 6. Capturing Consent in the UI: Non-Deceptive Design

### 6.1. Separating Core Service from Optional Purposes

For instance, a webinar registration form should separate:

- **Email for ticket delivery:** present reason and appropriate processing basis for registration service.
- **Opt-in to newsletters:** separate option if processing relies on consent and meets corresponding conditions.
- **Opt-in to SMS:** request phone number only if the user genuinely enables this feature.
- **Analytics/ad cookies:** choice mechanism per applicable law and technology roles.

Do not treat filling in an email for ticket delivery as choosing to receive marketing. If the user skips newsletters, ticket delivery should proceed normally when other business conditions are met.

### 6.2. Dark Patterns to Avoid

| Design Choice | Why Problematic? | Fix |
| --- | --- | --- |
| Pre-checked marketing box | User did not genuinely confirm choice | Default off when active consent required |
| "Agree all" mandatory for unrelated transaction | Risks lack of voluntariness, purpose bundling | Separate essential service from optional processing |
| Huge accept button, deeply buried refuse | Skews choice, obstructs refusal | Balanced, understandable UI |
| Double negatives in labels | Makes choices hard to grasp | Short, positive phrasing, clear effects |
| Bundling email, SMS, ads into one box | Fails to separate independent purposes | Allow sufficiently granular choices by scope |
| No withdrawal path | Fails rights and control expectations | Preference center/unsubscribe and sync workflows |
| Changing notice text while keeping "agreed to everything" | Evidence history no longer matches scope | Assess change, update notices/choices appropriately |

**No single UI rule fits every country.** Whether a "Reject All" button or per-cookie controls are mandatory depends on legal requirements and context. The enduring principle is giving users substantive control over consent-based activities.

### 6.3. Withdrawal Choices Must Be Enforced

A genuine `Unsubscribe` link must alter the **effective state of the newsletter purpose**, not merely display "we received your request." If asynchronous, show honest status and **block subsequent processing** during message propagation.

For users without accounts, scoped links/tokens can grant access to withdrawal controls. Tokens must resist guessing, expire appropriately, and never leak others' emails or accounts; avoid URL query strings containing personal data or secrets that might leak into logs.

## 7. Consent Evidence: What to Store, What to Avoid?

A design may need to prove **who or which subject, what choice, which purpose, what content was shown, when, and via what mechanism**.

| Evidence Field | Meaning | Minimization Note |
| --- | --- | --- |
| `subject_reference` | Binds decision to exact subject | Use authorized internal ID; avoid storing email in every event by default |
| `purpose_id` | Scope of permitted/disallowed activity | Accept only from approved purpose catalog |
| `decision` | `GRANTED`, `DENIED`, `WITHDRAWN`... | Never merge distinct states |
| `notice_version` | Notice/choice wording displayed | Save reference to verifiable copy |
| `notice_content_hash` if needed | Helps verify stored text was not unexpectedly altered | Hash alone does not prove users saw or understood it |
| `recorded_at` | When system recorded decision | Sync clocks, event processing timestamps |
| `source_channel` | Web, app, touchpoint, API via valid flow | Do not log full request just to prove channel |
| `collection_method` | Active checkbox, two-step confirm if any, withdrawal | Must reflect real interaction |
| `scope_or_context` | Brand, channel, product, or recipient if distinguishable | Avoid overly broad labels |
| `actor_reference` | Subject or validly verified representative where applicable | Review rules for children/representatives |
| `policy_reference` | Applicable rule, approver | Never substitute mechanical labels for legal basis |

**Sensitive data can also end up in evidence.** IPs, user agents, GPS, screenshots, or full request bodies are not needed by default; they increase re-identification risk and create extra retention duties. If proving choice validity requires specific metadata, Legal/Privacy and Security must justify minimal data, restrict access, and set retention limits.

### 7.1. Consent Records Are Not Just "Proving a Button Was Clicked"

A click event proves no validity if the UI pre-ticked boxes, showed wrong notices, or coerced choice. **Technical evidence** must combine with decisions on **content, presentation, legal conditions, and real behavior**.

Likewise, logging `acceptedTerms=true` for terms of service does not automatically prove separate marketing consent.

## 8. Data Design: Current State and Immutable History

Architectures commonly use two data tables:

- **Current state table:** answers quickly whether consent-based processing is allowed for `subject + purpose + context`.
- **Event log:** records state-changing decisions in sequence and version; used for lookup/verification when needed.

PostgreSQL can be used as follows (illustrative SQL for design learning; not a complete production schema):

```sql
CREATE TABLE consent_purpose (
    purpose_id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    accountable_owner TEXT NOT NULL,
    current_notice_version TEXT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE consent_current (
    subject_id UUID NOT NULL,
    purpose_id TEXT NOT NULL REFERENCES consent_purpose(purpose_id),
    context_key TEXT NOT NULL DEFAULT 'default',
    state TEXT NOT NULL CHECK (
        state IN ('PENDING_CONFIRMATION','GRANTED',
                  'DENIED','WITHDRAWN','EXPIRED','INVALIDATED')
    ),
    accepted_notice_version TEXT,
    changed_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL CHECK (version > 0),
    PRIMARY KEY (subject_id, purpose_id, context_key)
);

CREATE TABLE consent_event (
    event_id UUID PRIMARY KEY,
    subject_id UUID NOT NULL,
    purpose_id TEXT NOT NULL,
    context_key TEXT NOT NULL,
    previous_state TEXT,
    next_state TEXT NOT NULL,
    notice_version TEXT,
    action_method TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    aggregate_version BIGINT NOT NULL,
    UNIQUE (subject_id, purpose_id, context_key, aggregate_version)
);
```

**Design rationale:**

- Absence of a row in `consent_current` means **no consent grant evidence**, never infer `GRANTED`.
- `version` and uniqueness constraints support concurrency control, preventing old events from overwriting new states.
- `accepted_notice_version` must reference content actually shown for that action, not merely grab the server's newest version.
- `consent_event` serves accountability history. Access rules and retention limits must be defined; never treat "append-only" as permission to keep indefinitely.
- This schema omits retention deadlines, representative verification, deletion/legal hold, outbox, data partitioning, update policies, and external reconciliation.

### 8.1. Avoid Deleting History on Withdrawal

Error-prone implementation:

```sql
-- Anti-example: deleting the row loses knowledge of prior consent/withdrawal.
DELETE FROM consent_current
WHERE subject_id = :subject_id
  AND purpose_id = 'event_newsletter_email';
```

Merely deleting the current record leaves the system unable to distinguish **never asked** from **actively withdrawn**. Depending on design, use a `suppression` table or `WITHDRAWN` plus minimal event history to prevent re-sending. Never turn these records into permanent identity stores; define retention, justification, and handling for valid deletion requests.

### 8.2. Writing History and Updating State in One Transaction

Write logic should ensure:

1. Verify purpose and notice are approved and suitable.
2. Verify subject or scoped token mechanism designed for the operation.
3. Enforce state transition rules and concurrency control.
4. Write **event**, **current state**, and **outbox** in one logical transaction.
5. Confirm success only once changes are durably persisted; distinguish updating source from downstream stopping processing.
6. Provide retries, reconciliation, and out-of-order handling on consumers.

Without a transactional database, equivalent consistency and error-handling mechanisms are needed; having a message broker alone does not auto-sync consent states safely.

## 9. Java 17 and Spring Boot Example: Changing Consent State

The code below demonstrates core business rules, **not a complete production system**. Repositories, principals, catalogs, and outbox are application-defined components.

### 9.1. Clear Enum Definitions

```java
public enum ConsentState {
    PENDING_CONFIRMATION,
    GRANTED,
    DENIED,
    WITHDRAWN,
    EXPIRED,
    INVALIDATED
}

public enum ConsentAction {
    GRANT,
    DENY,
    WITHDRAW
}
```

`NOT_ASKED` can be represented by **`Optional.empty()` on lookup** without needing a persisted row enum. `EXPIRED` and `INVALIDATED` usually come from approved governance/system processes; never let clients submit them arbitrarily.

### 9.2. Validating State Transitions and Scope

```java
public final class ConsentTransitions {

    public static ConsentState next(
            ConsentState current,
            ConsentAction action,
            boolean validGrantEvidence
    ) {
        return switch (action) {
            case GRANT -> {
                if (!validGrantEvidence) {
                    throw new IllegalArgumentException(
                            "Cannot grant without valid evidence");
                }
                yield ConsentState.GRANTED;
            }
            case DENY -> ConsentState.DENIED;
            case WITHDRAW -> {
                // May need to support idempotent repeat withdrawals.
                if (current == ConsentState.GRANTED
                        || current == ConsentState.WITHDRAWN) {
                    yield ConsentState.WITHDRAWN;
                }
                throw new IllegalStateException(
                        "No active consent to withdraw");
            }
        };
    }

    private ConsentTransitions() {}
}
```

This is a simplified example: if a purpose uses two-step confirmation, an initial `GRANT` must enter `PENDING_CONFIRMATION`, never `GRANTED` prior to verification. When receiving a "stop sending" request with no prior record, **do not fail in a way that lets marketing messages keep sending**. Refusals/suppression lists can be handled appropriately to guarantee safety and expected behavior. Transition rules must be reviewed for business and legal meaning.

### 9.3. Service Persisting State and Events for Authenticated Subjects

```java
import java.time.Clock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConsentService {
    private final ConsentRepository repository;
    private final ConsentEventRepository events;
    private final ConsentOutbox outbox;
    private final ConsentPolicyCatalog catalog;
    private final Clock clock;

    // Constructor omitted.

    @Transactional
    public ConsentState changeChoice(
            UUID authenticatedSubjectId,
            String purposeId,
            ConsentAction action,
            String serverVerifiedNoticeVersion,
            String channel
    ) {
        var purpose = catalog.requireApproved(purposeId);
        var current = repository.lockForUpdate(
                authenticatedSubjectId, purposeId, "default");

        boolean hasValidGrantEvidence =
                action == ConsentAction.GRANT
                && purpose.accepts(serverVerifiedNoticeVersion);

        ConsentState before = current
                .map(ConsentRecord::state)
                .orElse(null);

        ConsentState after = ConsentTransitions.next(
                before, action, hasValidGrantEvidence);

        long newVersion = current
                .map(c -> c.version() + 1)
                .orElse(1L);
        var when = clock.instant();
        UUID eventId = UUID.randomUUID();

        repository.saveCurrent(authenticatedSubjectId, purposeId,
                "default", after, serverVerifiedNoticeVersion,
                when, newVersion);

        events.append(eventId, authenticatedSubjectId, purposeId,
                before, after, serverVerifiedNoticeVersion,
                channel, when, newVersion);

        outbox.enqueue(eventId, authenticatedSubjectId, purposeId,
                after, newVersion, when);
        return after;
    }
}
```

**Implementation limits and prerequisites:**

- `ConsentRepository`, `ConsentEventRepository`, `ConsentOutbox`, `ConsentPolicyCatalog`, and `ConsentRecord` are **illustrative interfaces/types only**; they do not ship with Spring.
- `authenticatedSubjectId` must come from an authenticated principal or verified token flow; **never trust client-supplied IDs**.
- `serverVerifiedNoticeVersion` must bind to actual displayed content/renders via a trusted mechanism; **never let clients declare an arbitrary version as proof**.
- `validGrantEvidence` here **checks only part of technical conditions**; voluntariness, clarity, capture method, representative authority, and other rules still need verification where applicable.
- `lockForUpdate` must use real locking/atomic upsert and uniqueness constraints even when **no row exists yet**; a lone `SELECT FOR UPDATE` on an empty row cannot lock it. Use optimistic concurrency, business-key locks, or conditional upserts appropriately.
- This snippet omits idempotency keys, `PENDING_CONFIRMATION` flows, cross-system events, retention limits, and rollback if outbox writes fail. Production designs need all of these.

### 9.4. Blocking Data Usage Without Effective Consent

Example gate before an activity **assessed as relying on consent**:

```java
import java.util.UUID;

public final class ConsentGate {
    private final ConsentQuery consentQuery;
    private final ConsentPolicyCatalog catalog;

    public ConsentGate(
            ConsentQuery consentQuery,
            ConsentPolicyCatalog catalog
    ) {
        this.consentQuery = consentQuery;
        this.catalog = catalog;
    }

    public boolean mayProcess(UUID subjectId, String purposeId) {
        var policy = catalog.requireApproved(purposeId);
        if (!policy.requiresConsent()) {
            throw new IllegalArgumentException(
                "This gate only applies to consent-based processing");
        }

        return consentQuery.findCurrent(subjectId, purposeId, "default")
                .filter(c -> c.state() == ConsentState.GRANTED)
                .filter(c -> policy.accepts(c.noticeVersion()))
                .filter(c -> !policy.isExpired(c.changedAt()))
                .isPresent();
    }
}
```

**Important:** `mayProcess` checks one consent layer; applications still require **authorization, purpose limitation, minimal data, recipient policies, and other processing rules**. If withdrawals save in one place while senders read stale caches, sends can still misfire. Strong consistency and point-of-use checks are essential.

### 9.5. Never Use a Consent Gate for Activities with Another Basis

For example, sending a transaction ticket code and sending newsletters are separate activities. If the transaction path has a valid independent basis, never enforce "no newsletter, no ticket" or try swapping bases after withdrawal.

Conversely, when newsletter delivery **genuinely relies on consent**, senders must check state at send time; `hasEmailAddress=true` never replaces `ConsentGate`.

## 10. Syncing Consent Withdrawal to Queues, SDKs, and Recipients

Where choices update is not always where data is being processed:

- An email campaign scheduled yesterday.
- Marketing data already moving on an event bus.
- Browser clients running pre-loaded analytics/ad SDKs.
- SMS vendors holding exported lists.
- Analytics warehouses storing linked ID copies.

Updating only `consent_current` without addressing these paths causes **business state and actual behavior to diverge**.

### 10.1. Consent Events Should Minimize Payloads

```json
{
  "eventId": "44444444-4444-4444-8444-444444444444",
  "subjectReference": "opaque-subject-ref",
  "purposeId": "event_newsletter_email",
  "state": "WITHDRAWN",
  "aggregateVersion": 12,
  "occurredAt": "2026-11-30T03:00:00Z"
}
```

This payload **omits email, name, or phone number** if downstream can resolve authorized reference keys to the right person. Even so, reference keys may still be personal data; control permissions, transit, logs, and retention.

### 10.2. Transactional Outbox and Idempotent Consumers

A typical workflow includes:

1. Service writes `WITHDRAWN` state and outbox in **one transaction**.
2. Worker reads outbox, publishes event to broker.
3. Consumer receives event, checks `eventId`/version, and updates purpose state in its own system.
4. On duplicate delivery, consumer executes **idempotently**.
5. On out-of-order delivery, consumer prevents older versions from overwriting newer versions.
6. On message failures, retries, DLQs, alerts, and reconciliation run until required scope is processed.
7. Senders verify conditions **right before executing the action**, not only at campaign scheduling time.

**Race condition example:**

```text
10:00  Subject consents to newsletter, version=8
10:01  System schedules newsletter send
10:03  Subject withdraws consent, version=9
10:04  Worker picks up scheduled campaign
10:04  Worker must check latest effective state prior to sending
```

Never send merely because the campaign held a `GRANTED` snapshot from 10:01. Asynchronous sync does not permit processors to keep relying on old states once withdrawal is known. Define consistency targets, blocking gates, SLAs, and handling of in-flight actions per real obligations.

### 10.3. Preventing Late Events from Resurrecting Consent

Suppose a consumer receives `WITHDRAWN version=12` and then receives `GRANTED version=11`. Applying events purely in arrival order would wrongly resume ads.

A proper consumer enforces:

```text
if incoming.aggregateVersion <= stored.aggregateVersion:
    ignore_duplicate_or_stale_event()
else:
    apply_new_state_if_sequence_is_valid()
```

In production, handle **version gaps**: receiving `version=14` while holding `version=12` may require re-syncing authoritative state before proceeding; never assume missing events are unimportant.

### 10.4. Cookie Banners, SDKs, and Client-Side Consent

If an ad script is permitted to load only after consent under applicable law, never:

- Load the script early and merely hide UI after refusal.
- Use unverified `localStorage` `consent=true` as sole authority.
- Keep sending events after withdrawal.
- Cross-apply analytics consent to advertising or vice versa.

Tag managers and CMPs (consent management platforms) help propagate choices, yet **actual configurations and network-test results** are what prove SDKs honor purpose limits.

## 11. Multi-Device, Multi-Channel, and Unauthenticated Consent

Users may subscribe on web, withdraw via email, update in mobile apps, or hold multiple accounts. Channels must reference **the same subject and purpose scope** when a trustworthy linking basis exists.

### 11.1. Event Ordering and Authoritative Sources

| Scenario | Issue | Governance Approach |
| --- | --- | --- |
| Refused on web, consented in app later | Need to verify later action is valid and belongs to right subject | Log event, time, source, ordering, and evidence |
| Withdrew via email link | No active login session | Scoped tokens, source authentication, and idempotency |
| Unauthenticated users | Cannot use `userId` | Identify by validly managed contact context; avoid mixing people |
| Multiple brands | Unclear whether choice covers all or one brand | `context_key` and clear scope notices |
| Email address changed | Does consent bind to person or contact address? | Define identity model, verify new address, manage mapping lifecycle |
| Offline device syncs late | Events may arrive after withdrawal | Versioning, trusted-source time, conflict reconciliation |

**Never automatically merge two individuals' choices merely because they share a device, phone number, or group email.** Identification, linking, and contact-change flows must also respect privacy and security requirements.

### 11.2. Re-Consent When Scope Changes

If the organization adds a new ad partner or uses data for a substantially different new purpose, review **whether prior choices cover the new activity**. Never re-point old consent to new purposes merely by editing `purpose_description` in the database.

At the same time, not every typo fix or layout tweak demands re-consent. Manage versions and **evaluate substantive changes** against law, purpose scope, and subject expectations.

## 12. Withdrawal, Data Deletion, and Retaining Evidence

Three distinct tasks must not be conflated:

1. **Consent withdrawal:** terminating or adjusting **future** processing relying on that consent under applicable law.
2. **Data deletion:** a separate workflow examining remaining valid purposes/bases, retention obligations, and data locations across systems.
3. **Retaining consent proof:** may retain accountability or valid legal-requirement purposes post-withdrawal, yet must limit info and duration to what is needed.

For example, a user withdraws newsletter consent yet still holds an active ticket. The system must stop **newsletters** within withdrawn scope, while ticket-delivery data is evaluated under its own basis. Withdrawal proof may need enough info to prevent accidental re-sending; never keep full marketing profiles forever for this reason.

### 12.1. Lifecycle Matrix

| Dataset | Purpose | Upon Newsletter Withdrawal | Upon Deletion Request |
| --- | --- | --- | --- |
| `consent_current` | Gate newsletter activity | Transition to `WITHDRAWN` or equivalent | Determine need to retain blocking state within appropriate scope/reason |
| `consent_event` | Choice accountability | Append new withdrawal event | Assess proof retention, restrict access, drop unneeded fields |
| Newsletter recipient list | Run campaigns | Exclude from eligible set; cancel pending jobs where suitable | Delete or stop processing per rights outcome and obligations |
| Transaction data | Deliver tickets/other services | No automatic change | Assess per separate purpose and basis |
| Email send queue | Transport messages | Block at send step or update jobs | Handle payloads, retries, and DLQs per scope |
| Partner data | Send/measure per contract | Propagate stop state and verify | Appropriate requests and reconciliation |
| Backups | Incident recovery | Never use old backups to trigger re-sends | Lifecycle policy; re-apply requests post-restore |

Never promise "withdrawal = every copy deleted instantly" if valid bases/exceptions remain or storage architecture precludes that operation. Yet neither may organizations **exploit exceptions to continue activities previously reliant on withdrawn consent**.

### 12.2. Data Subject Rights

Depending on applicable law, users may hold rights to information, access, rectification, erasure, objection, restriction of processing, withdrawal, or others. When fulfilling requests:

- Verify the requester via proportionate methods.
- Look up relevant purposes and states, including off-account channels.
- Separate consent-based processing from processing having other bases.
- Stop or adjust flows and recipients per actual decisions.
- Respond honestly on intake/completion status and valid exceptions.
- Track data deletion/minimization and required proof retention with clear owners.

**Never replace rights handling with a "delete all consent records" button**, as that destroys send-blocking safeguards and required trails, risking unintended re-processing.

## 13. Consent Data Retention: How Long Is Enough?

No single fixed period fits every organization and consent type. Determine retention by **choice management purpose, accountability obligations, statutes of limitation or related duties, risk level, and applicable law**.

Distinguish:

- **Current state:** needed while the system may still process for the purpose or must block processing after refusal/withdrawal.
- **Historical events:** retain only volume and granularity needed for accountability, with separate expiry/deletion criteria and tight access controls.
- **Notice/wording snapshots:** published texts must be preserved under control within the scope needed for proof.
- **Operational logs:** typically do not need direct personal data and should not share retention periods with consent proof.
- **Backups:** have their own lifecycle and restore procedures preventing resurrection of old consent states.

When a subject withdraws consent and then requests account deletion, retention policy must explain **what remains retained to prevent improper processing and for valid accountability**, and when it will be destroyed. Never use "append-only" to retain identifiable records forever.

## 14. Securing Consent State and Preventing Abuse

Preference centers and consent APIs can become attack targets:

- Others sending withdrawal/grant requests on a subject's behalf.
- Attackers abusing stale email tokens to alter choices.
- Internal services mutating `consent_current` directly, bypassing event history.
- Admins flipping all states to `GRANTED` via scripts.
- Multi-tenant systems letting account A read B's consent history.
- APIs leaking full emails/IPs/user-agents into proof logs.

Controls to consider:

1. **Authentication and subject binding:** derive subject from trusted principals or scoped functional tokens with guessing resistance and reasonable expiry.
2. **Authorization:** only the person/subject or authorized roles may view and modify corresponding purposes.
3. **Browser operation protection:** session management, CSRF for cookie-based auth, contextual anti-replay.
4. **Idempotency and concurrency control:** prevent double-submits or old events reopening states.
5. **Restrict DB write rights:** prevent consumers from arbitrarily editing current state; enforce controlled APIs/flows.
6. **Monitor anomalous changes:** investigate spikes in state flips or suspicious bulk updates.
7. **Protect evidence:** audit logs, read permissions, export limits, encryption where appropriate, and retention.
8. **Multi-tenant testing:** one org/brand cannot access another's choices without authorization.

`subjectId`, `purposeId`, or event IDs reduce transmitting emails, yet **are not anonymous data by default**.

## 15. Testing Consent States

A sound system verifies both **internal state** and **downstream behavior**. Unit-testing `consent=true` alone misses distributed bugs.

### 15.1. Test Scenario Matrix

| Scenario | Outcome to Verify |
| --- | --- |
| User never asked | Consent-based activities do not execute |
| User actively declines | State `DENIED`; no data or jobs created for declined purpose |
| User gives valid consent | State `GRANTED` with exact purpose, notice, and evidence |
| Two-step confirmation required | `PENDING_CONFIRMATION` disallowed from processing; `GRANTED` only after valid confirmation |
| User withdraws | State `WITHDRAWN`; future consent-based operations must stop |
| User withdraws repeatedly | Safe/idempotent outcome; does not reopen state |
| User re-consents after withdrawal | New event, new evidence, and higher version |
| Notice materially changes purpose | Does not auto-transition `GRANTED` to new processing scope |
| Sender holds old job | Pre-send check queries effective state source rather than stale snapshot |
| Out-of-order events | Older event does not overwrite newer state |
| Consumer fails event | Retries/alerts/reconciliation; never marks synced prematurely |
| Consent API unreadable | For consent-mandatory activities: fail closed or trigger designed block |
| Customer A tries editing customer B | Cannot alter B's data |
| Transactional service independent of newsletter consent | Still runs within its independent scope and basis |
| Account deletion and backup restore | Does not resurrect `GRANTED` choices withdrawn prior to restore |

### 15.2. Java Unit Tests for State Transition Rules

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ConsentTransitionsTest {

    @Test
    void validGrantMayActivate() {
        assertEquals(ConsentState.GRANTED,
            ConsentTransitions.next(
                null, ConsentAction.GRANT, true));
    }

    @Test
    void invalidGrantIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> ConsentTransitions.next(
                null, ConsentAction.GRANT, false));
    }

    @Test
    void withdrawalStopsPreviouslyGrantedConsent() {
        assertEquals(ConsentState.WITHDRAWN,
            ConsentTransitions.next(
                ConsentState.GRANTED,
                ConsentAction.WITHDRAW, false));
    }

    @Test
    void repeatWithdrawalDoesNotReactivate() {
        assertEquals(ConsentState.WITHDRAWN,
            ConsentTransitions.next(
                ConsentState.WITHDRAWN,
                ConsentAction.WITHDRAW, false));
    }
}
```

This unit test checks a single transition function in isolation. It does not test proof mechanisms, authorization, transactions, queue sync, caches, SDKs, or retention limits. Add integration/e2e tests and UI/network checks matching your stack.

### 15.3. Browser and External Privacy Testing

Practical tests should ask:

- When no choice is made by default, do unpermitted ad SDKs or trackers **load or transmit data**?
- When declined, are marketing cookies/IDs created or sent?
- After withdrawing in the app, do web and preference center reflect the same state post-sync?
- When withdrawing right before a campaign sends, does the sender block properly?
- Do vendors confirm stopping or deleting within appropriate scope?
- Is choice-action metadata logged/sent to analytics out of purpose?
- Can unauthenticated users withdraw safely without exposing other accounts?

## 16. Quality Metrics and Incident Handling

Governance metrics should focus on **accuracy and choice enforceability**, not merely user consent rates.

| Metric | What You Want to Know | Warning |
| --- | --- | --- |
| Share of consent-based activities with clear `purpose_id` | Is choice scope governed? | Overly broad purposes can still be wrong |
| Share of `GRANTED` with valid evidence | Can state origin be accounted for? | Having timestamps does not prove valid UI |
| Withdrawal propagation latency | How fast downstream receives updates | Averages can hide severe outliers |
| Unresolved lost/duplicate/out-of-order events | Event system reliability | Needs retries/reconciliation without extra broadcast |
| Send jobs blocked due to invalid consent | Are point-of-use checks working? | Do not treat blocks as errors to bypass |
| Sources with direct write access | Are there bypasses around consent service? | Overly broad permissions create risk |
| Open rights requests at partners | Missing links or workflows? | Never declare done based solely on internal state |
| Overdue purpose/notice reviews | Does catalog still match reality? | Review upon changes and risk |

**Never target high consent rates to justify coercive UIs.** A system with many refusals that faithfully honors decisions protects privacy far better than a "99% opt-in" system built on dark patterns.

### 16.1. When Sends Occur After Withdrawal

A response workflow includes:

1. Immediately stop or limit affected flows where possible.
2. Determine when the choice changed, events received, jobs sent, and affected individuals.
3. Restore accurate source state, reconcile consumers, and mitigate further sends.
4. Assess incident nature and handling/notification obligations under applicable rules with accountable teams.
5. Fix root cause (stale cache, missing pre-send check, out-of-order events, wrong purpose mapping).
6. Re-test and retain minimal evidence without copying entire unnecessary user lists into incident reports.

## 17. Privacy by Design and PIA/DPIA for Consent Systems

Consent management itself processes data about user choice behavior, and thus requires Privacy by Design:

- **Dedicated purpose:** consent platforms use data primarily to govern choices and accountability, never to build ad profiles from consent history.
- **Minimization:** log only needed proof, limit IP/UA, and minimize identifiers on event buses.
- **Privilege separation:** marketing operators must never arbitrarily edit declined/withdrawn states.
- **Transparency:** UI explains states and change options clearly.
- **Lifecycle:** retention schedules cover choices, evidence, logs, backups, and partners.
- **Risks:** evaluate multi-device collection, automated tooling, profiling, tracking, and identity linking.

A PIA/DPIA or equivalent assessment, when required by law or risk level, should examine:

1. Purpose types, subject groups, and data categories gated by consent.
2. Collection methods and risks of lacking voluntariness/information.
3. Data flows from UI to preference service, queues, tag managers, vendors, and backups.
4. Edge cases: late withdrawals, stale caches, race conditions, misidentification, and failed events.
5. Handling children's/vulnerable groups' data or special categories if applicable.
6. Technical safeguards, policies, tests, owners, and residual risks.

**Having a consent system does not make every data use valid.** Designing purposes and choosing processing bases come first; technology merely executes and proves those choices.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One `consent=true` for all purposes | Unknown consented scope | Manage by purpose and context with separate notices |
| Conflating unasked, declined, and withdrawn | Easy to misinterpret state | Clear state machine and event history |
| Defaulting true on disconnect | Continues processing without sufficient proof | Fail closed for consent-based activities |
| Treating click as sole valid proof | Ignores coercive UI, missing notices | Check both content and capture conditions |
| Using consent to legitimize every purpose | Confuses basis, purpose, and conditions | Map each processing activity and basis |
| Updating only DB on withdrawal | Queues, SDKs, and vendors keep processing | Outbox, consumer sync, check at point of use |
| Checking consent only at scheduling | Jobs still send after withdrawal | Check latest state right before action |
| Old event overwrites new event | Withdrawal gets "reopened" | Versioning, idempotency, and gap reconciliation |
| Changing purpose while keeping old consent | Users never chose new scope | Review changes, gather new choices if needed |
| Wiping all history on withdrawal | Loses proof and send-blocking controls | Minimal retention, audits, and appropriate suppression |
| Keeping IPs/UAs and history forever | Creates out-of-purpose tracking store | Bound proof, retention, and access permissions |
| Requiring newsletter consent to buy tickets | Risks coercing secondary purposes | Separate transactions and optional newsletters |
| Consenting to one brand applies to all | Unclear scope and recipients | Clear context and scope explanations |
| Trusting client-supplied `noticeVersion` | Proof can be forged | Server verifies version/nonce/render events |
| Testing only state unit tests | Misses mis-sent emails, early SDK loads | Integration, e2e, and network tests |

## 19. Consent Management Deployment Checklist

- [ ] Every consent-based activity has a clear purpose, owner, and evaluated processing basis.
- [ ] Consent separated from pure preferences and independently based activities.
- [ ] Choices clear, not enabled by default, and independent purposes unbundled where appropriate.
- [ ] States distinguish unasked, pending confirmation, granted, declined, withdrawn, and expired/invalidated.
- [ ] Only valid in-scope `GRANTED` permits consent-based activities.
- [ ] Evidence stores purpose, notice, timestamp, capture method, context, and subject as needed.
- [ ] Notices/versions bind to actually presented content; untrusted client input rejected.
- [ ] Preference center and withdrawal channels easy to reach with honest status feedback.
- [ ] Current state, event history, and outbox update consistently with versions and idempotency.
- [ ] Consumers prevent old events from overwriting new withdrawals; reconciliation and alerts exist.
- [ ] Senders/SDKs check conditions right at processing time and block on missing/invalid state.
- [ ] Inventoried queues, DLQs, caches, client SDKs, analytics copies, vendors, and backups.
- [ ] Workflows handle access, rectification, erasure, and withdrawal rights under applicable law.
- [ ] Retention limits defined for states, event evidence, logs, and backups; never kept forever solely for accountability.
- [ ] Read/write permissions restricted; identity and tenant checks plus CSRF/replay protections where suitable.
- [ ] Tests cover states, authorization, race conditions, disconnects, restores, and multi-channel withdrawals.
- [ ] Purpose/notice/recipient changes or high-risk processing reviewed and PIA/DPIA run when needed.

## 20. Practical Exercises

### Exercise 1 — Spot Errors in a Record

A system stores:

```json
{
  "customerId": "cust-001",
  "consent": true,
  "updatedAt": "2026-11-30"
}
```

**Task:** Identify at least six missing details or conditions if this value is used to permit sending newsletters and behavioral ads.

*Hint:* missing specific purpose, channel/scope, notice/wording, capture method, affirmative-action proof, withdrawal state, timezone-aware timestamps, legal condition checks, and recipients. Ad consent cannot be inferred from a generic boolean.

### Exercise 2 — Write a State Transition Table

**Context:** A user is unasked, then opts in to newsletters, withdraws, then re-subscribes via web. An old consent request from an offline phone reaches the server after the user withdrew.

**Task:** Write the event sequence with `purposeId`, `state`, `version`, `occurredAt`; describe how to stop the stale event from overwriting the newer state.

*Hint:* use server-authoritative versions, verify source and evidence on every grant, idempotency; if events arrive from offline sources lacking ordering/freshness guarantees, resolve conflicts via approved rules instead of trusting client time by default.

### Exercise 3 — Withdrawal Right Before Send

**Context:** 09:00 user consents to newsletters. 10:00 system schedules email. 10:01 user withdraws. 10:02 worker starts sending.

**Task:** Identify where state must be checked and actions required for queues, senders, vendors, and logs.

*Hint:* sender must check a sufficiently fresh state source prior to sending, blocking invalid jobs; sync change events, handle retries/DLQs, and report statuses. Do not rely only on snapshots from job creation time.

### Exercise 4 — Non-Voluntary Consent UI

**Context:** A ticket-delivery registration form requires ticking "I agree to receive all offers and share data with partners" before sending the ticket.

**Task:** Separate purposes, pinpoint where voluntariness may fail, and propose a fixed UI.

*Hint:* separate transaction-needed data from optional marketing; allow completing ticket receipt without choosing ads; disclose scope clearly, avoid pre-ticking, and provide change/withdrawal controls.

### Exercise 5 — Deletion Rights and Consent Evidence

**Context:** Someone withdrew consent and requests account deletion. The company wants to delete all records; Legal says limited proof may need keeping for accountability.

**Task:** Propose retention for `consent_current`, `consent_event`, marketing data, queues, and backups; explain why retention cannot be indefinite.

*Hint:* distinguish stopping processing from deletion requests, check valid bases and retention duties; retain minimal proof for needed duration, reduce direct identifiability, restrict access, update partners, and verify upon backup restores.

### Exercise 6 — Multi-Device and Partner Testing

**Context:** Web, mobile, and an SMS partner read state from separate caches; one device just withdrew consent yet mobile still displays consented and the SMS partner keeps sending promo texts.

**Task:** Design at least five integration tests specifying outcomes to verify.

*Hint:* withdraw on web and reconcile mobile state; out-of-order events; worker sending when cache is unreachable; late partner ACK; stale cache restore; permission tests for two accounts sharing one device. Measure propagation latency and verify real operations obey effective states.

## 21. Remember

1. **Consent has a specific scope:** define subject, purpose, context, notice, and choice action; never use one shared boolean.
2. **Current state and event history play distinct roles:** systems must know whether processing is allowed now, while explaining why and when state changed.
3. **Withdrawals must take effect across live flows**, not just mutate one database row; senders, queues, SDKs, and recipients need controls and reconciliation.
4. **Without valid consent, never execute consent-based activities**; nor abuse consent to replace identifying other processing bases.
5. **Privacy continues after withdrawal:** safeguard minimal evidence, fulfill rights requests, govern retention, deletion, sharing, and impact assessments.

> **Code review question:** "At the moment a service is about to use data for this purpose, where does the system get proof that consent is *for the right subject, right purpose, right scope, still valid, and not withdrawn*—and if state changes between scheduling and execution, what will the service do?"
