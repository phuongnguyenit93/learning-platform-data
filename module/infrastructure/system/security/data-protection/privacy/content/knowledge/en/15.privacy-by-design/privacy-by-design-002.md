# What Is Privacy by Default

> **Chapter:** Privacy by Design  
> **Lesson scope:** Understand the principle of privacy protection by default and how to translate it into product design, business workflows, system configuration, and data controls across the lifecycle: purpose specification, collection reduction, processing, display, sharing, retention, deletion, data subject rights, and impact assessment.

## Learning Objectives

After this lesson, learners can:

1. Define **Privacy by Default** and distinguish it from **Privacy by Design**, secure-by-default, consent mechanisms, and user preferences.
2. Explain why, when **the user takes no action**, the system must still keep personal data processing within a necessary and appropriate scope.
3. Design default values for **collection, processing, use, visibility, access control, sharing, retention period, and tracking technologies** per purpose.
4. Apply **data minimization, purpose limitation, least privilege, private visibility, and retention-by-default** policies in APIs and Java/Spring Boot applications.
5. Design onboarding, privacy settings, cookies/SDKs, layered notices, and consent flows that avoid opt-out defaults or superficial choices.
6. Audit **dangerous defaults**: automatically feeding data into analytics, exposing full entities, public configurations, indefinite retention, overly broad permissions, or auto-enabling new features post-deploy.
7. Organize release gates, audit evidence, testing, and PIA/DPIA to ensure privacy defaults are **genuinely enforced**, not merely present in the UI.

## 1. Core Idea: Privacy Should Not Require Users to Fix Settings Manually

Suppose a user opens an event registration app for the first time. Before they change any settings, the app can choose between two operating modes:

**Design A — user must protect themselves:**

- Automatically subscribes them to promotional emails.
- Automatically enables behavioral tracking SDKs for optional purposes.
- Displays the registration profile to others by default.
- Records every field sent to the API even when the screen does not need it.
- Keeps records and logs "until someone asks to delete them."
- Forces the user through multiple screens to turn off each function.

**Design B — private from the start:**

- Requests only the information needed to register and send tickets.
- Marketing or optional tracking features are **not enabled** before processing conditions are met.
- Registration information is visible only to authorized parties by default.
- Responses and logs contain only necessary fields.
- Each data category has a defined retention and end-of-life policy.
- Additional choices are clearly explained and changeable under applicable conditions.

Approach B embodies **Privacy by Default**: when the user has done nothing to expand processing, the system automatically operates with collection, use, sharing, visibility, access, and retention of personal data **limited to what is necessary for the specified purpose under appropriate processing conditions**.

**Short definition:** *Privacy by Default is the design principle ensuring that a product and system's default configuration protects privacy, without forcing individuals to actively disable unnecessary processing flows.*

This does not mean "all processing must be off." If a user requests to buy a ticket, using their email to deliver the ticket may be necessary under an assessed legal basis. Privacy by Default requires **not automatically expanding to other purposes** when unnecessary or when conditions are not met.

## 2. Distinguishing Privacy by Design and Privacy by Default

| Criterion | Privacy by Design | Privacy by Default |
| --- | --- | --- |
| **Focus** | Integrating privacy from requirements definition, architecture, implementation, and operations through system retirement | **Initial** configurations and behaviors that restrict personal data processing to an appropriate scope |
| **Primary question** | How is the product built to protect data across its entire lifecycle? | When a user customizes nothing, what does the system do with data? |
| **Scope** | Data design, APIs, security, rights, retention, processes, recipients, testing, and governance | Minimal default collection, restricted access, appropriate sharing, optional purposes off, bounded retention |
| **Example** | Building a data catalog, deletion-rights workflow, threat/privacy modeling, DPIA | Private profile by default, unchecked newsletter, API returning only minimal DTOs |
| **Relationship** | Broad principle | A key manifestation of the broad principle |

**Privacy by Design** asks how the system is **architected**, whereas **Privacy by Default** asks whether its **out-of-the-box operating state** already protects privacy. A system with a polished privacy center that defaults to collecting everything or sharing publicly still fails at Privacy by Default.

### 2.1. Legal Perspectives to Distinguish

In the European Union's GDPR, Article 25 addresses **data protection by design and by default**; Article 25(2) emphasizes implementing measures so that by default only personal data necessary for each specific purpose is processed, considering the amount of data, extent of processing, period of storage, and accessibility. This is a **legal framework example** to understand the principle, **not a claim that GDPR automatically applies to every project in Vietnam**.

Real systems must determine applicable law based on **jurisdiction, timing, sector, processing party roles, data categories, and specific activities**. Certain technologies or purposes have dedicated rules for consent, children's data, cookies, sensitive data, or data transfers; evaluate with Legal/Privacy where applicable.

### 2.2. Default Privacy Is Not Just a "Private Profile"

A profile marked `PRIVATE` in the UI while the backend sends full data to dozens of partners is insufficient. Conversely, an API with no public fields that stores every ID document photo indefinitely is also inadequate.

Privacy by Default must run through **data end to end**, not just button colors or checkboxes in the UI.

## 3. Four Key Dimensions of Privacy-Protective Defaults

It helps to examine four axes:

| Axis | Question when the user configures nothing | Example appropriate default |
| --- | --- | --- |
| **Amount of data** | How many fields does the system collect, generate, or return? | Only email to deliver a ticket when phone number is unnecessary |
| **Extent of processing** | For which operations/purposes is the data used? | Transaction data does not default into marketing flows |
| **Storage period** | How long is it kept and when is it disposed of? | Purpose- and data-specific retention/disposition, not indefinite by habit |
| **Accessibility** | Who can view, download, search, or share the data? | Only the subject and authorized roles view it; profiles are not public by default |

These four dimensions interact. Reducing fields while exposing them publicly still creates risk. Granting access to only a few people while keeping copies for decades beyond the purpose is equally disproportionate.

### 3.1. Defaults Must Not Be Confused with Necessity

Suppose an app needs `email` to deliver tickets, and also has `phone` for optional SMS reminders.

- `email` may be a required field for registration if the purpose, legal basis, and conditions are verified.
- `phone` does not need to be collected in the basic form if the user has not enabled SMS and business logic has no other requirement.
- An unconfirmed `newsletterOptIn` cannot be interpreted as `true` when that activity genuinely relies on consent.

This is a **purpose-driven decision**, not a formula stating "every field is always optional."

## 4. Decision Workflow: Required for Core Task or Supplementary Processing?

Before designing settings, the product team should map processing activities.

```mermaid
flowchart TD
    START[Propose data field or processing flow] --> PURPOSE[Write specific purpose]
    PURPOSE --> BASIS[Assess legal basis and applicable conditions]
    BASIS --> NEC{Genuinely needed for the specified purpose?}
    NEC -->|No| REMOVE[Do not collect / do not enable / remove from flow]
    NEC -->|Yes| LESS{Is there a less data-heavy or less intrusive option?}
    LESS -->|Yes| REDUCE[Reduce fields, precision, retention, or recipients]
    LESS -->|No| ACCESS[Restrict viewers and public visibility]
    REDUCE --> ACCESS
    ACCESS --> CHOICE{Is user choice/consent needed?}
    CHOICE -->|Yes| GATE[Enable processing only after conditions are met]
    CHOICE -->|No| PROCESS[Process only within approved scope]
    GATE --> PROCESS
    PROCESS --> RETAIN[Apply retention limits and rights workflows]
    RETAIN --> TEST[Test default state and monitor]
```

This is a **design model**, not an automated legal decision engine. The "no consent required" branch does not remove the need for transparency, security, or rights fulfillment. Any activity must have its basis and conditions assessed under applicable law.

### 4.1. Three-Step Rule Before Allowing a Default

1. **Justify:** Does this activity have a specific purpose, basis, and concrete necessity?
2. **Limit:** If it cannot be removed, can fields, frequency, scope, recipients, or retention be reduced?
3. **Enforce:** If the user has not made a choice or the system loses config, is there a server-side mechanism preventing unauthorized processing expansion?

A toggle displayed as off while an underlying script still runs means **the default is not enforced**.

## 5. Design Matrix for an Event Registration App

Suppose a user registers for a seminar. The primary purpose is recording registration and delivering tickets. Secondary features include SMS reminders, newsletters, sharing attendee lists, and optional behavioral analytics.

| Data or feature | Default value/behavior to consider | When can it expand? |
| --- | --- | --- |
| Email for ticket delivery | Collect and use only for ticket delivery within valid scope | When basis, purpose, and transparent notice exist |
| Phone number for SMS | Not required if unneeded for the core function | When the user actively enables the feature and conditions are met |
| Promotional newsletter | Not pre-checked for subscription | After valid choice if the activity relies on consent |
| Attendee profile | Not publicly visible by default | When purpose, basis, and appropriate choice/authority exist |
| Advertising SDK | Does not transmit data before processing conditions are met | Once choice-management/operating conditions are satisfied |
| Attendee list API | Returns only minimal fields and authorized viewers | When caller has permission per purpose and resource |
| Physical shipping address | Do not collect if an e-ticket suffices | When courier delivery requiring an address is selected |
| Registration statistics | Prefer aggregate counts where sufficient | Do not automatically include individual names or emails |
| Error logs | Log only event codes, status, and appropriate metadata | Do not log raw emails/tokens/forms just for easier debugging |
| Unsubmitted drafts | Have an expiry/retention limit policy | Do not keep forever due to missing cleanup jobs |
| Ticket delivery partner | Pass only fields needed for the approved task | Must not default to using the list for independent marketing |

**No single default matrix fits every industry.** For example, an identity verification flow may genuinely require ID documents by law; what must be checked is *why, at which step, which fields, viewed by whom, and retained how long*, rather than arbitrarily dropping data and breaking the workflow.

## 6. UI: Users Should Not Have to "Hunt" for Privacy Settings

### 6.1. Initial Form State

Illustrative HTML example:

```html
<form method="post" action="/events/register">
  <label for="email">Email for ticket delivery</label>
  <input id="email" name="email" type="email"
         autocomplete="email" required>

  <p>
    Your email is used to send tickets and event updates.
    <a href="/privacy/events#registration">See how data is used</a>
  </p>

  <label for="newsletter">
    <input id="newsletter" name="newsletterOptIn" type="checkbox">
    I want to receive newsletters about other events (optional).
  </label>

  <button type="submit">Register</button>
</form>
```

The newsletter box is **not pre-checked**. However, this form alone does not prove all consent conditions are met: explanation content, scope, user role, timing, choice recording, and applicable law must still be checked.

### 6.2. Dark Patterns Opposed to Privacy by Default

| Pattern to avoid | Harm | Fix |
| --- | --- | --- |
| Pre-checked marketing box | System infers consent from initial state | Leave unchecked; record an appropriate affirmative action |
| Prominent "Accept All" button, hidden decline | Hard for users to stay private | Clear, non-deceptive choices; layout per applicable requirements |
| Turning off tracking takes six screens | Excessive processing by default and hard to withdraw | Easy-to-find preference center; settings actually take effect |
| New profile auto-set to public | Exposes information before user knows | Default to private when public visibility is unneeded |
| App requests camera/contacts at launch | Device permissions disconnected from actual need | Request in context when the relevant feature is triggered |
| App update resets disabled options to on | Ignores past decisions | Migrations preserve choices accurately and review new purposes |
| Toggle off does not stop SDK | UI contradicts actual processing | Technical gate before loading/sending events; network testing |
| Forcing newsletter acceptance for unrelated service | Risk of lacking free choice | Separate core service from optional purposes |

**"Default off" is not because every activity requires consent.** Appropriate defaults depend on whether an activity is necessary and has an independent basis. Security tools or transactional emails may run on another assessed basis; do not make them dependent on a newsletter checkbox.

### 6.3. OS Permissions Do Not Replace Privacy Decisions

Android/iOS prompt for location, camera, or contacts permissions. OS permissions govern device access capabilities, **not purpose, legal basis, sharing, retention, or subject rights**.

An app holding `granted` location permission does not mean it may enable background tracking, send location to ads, or store history forever. Design separate *feature states* and *data processing rules*, which may be stricter than technical permissions.

## 7. API Defaults: Do Not Return Unneeded Data

Even an authenticated API can accidentally leak extra fields:

```java
// Anti-pattern: returning the persistence entity from a public API.
@GetMapping("/registrations/{id}")
public RegistrationEntity getRegistration(@PathVariable UUID id) {
    return repository.findById(id).orElseThrow();
}
```

If `RegistrationEntity` later adds `phone`, `birthDate`, `riskNotes`, or `internalFlags`, getters may accidentally serialize them. The solution is a **DTO allowlist** tailored to the screen/purpose.

```java
import java.util.UUID;

public record RegistrationSummaryResponse(
    UUID registrationId,
    String eventTitle,
    String registrationStatus
) {}
```

Even when returning three fields, the API must still verify **the caller is authorized to view that registration**. Privacy by Default does not replace authorization: a minimal response belonging to someone else is still an out-of-scope disclosure.

### 7.1. Dedicated Responses per Consumer

| Consumer | Typically needed fields | Should not return by default |
| --- | --- | --- |
| Registrant viewing ticket | Registration ID, event title, status | Internal notes, IP, choices for other purposes |
| Assigned check-in staff | Ticket code, check-in status | Purchase history, phone number if unneeded |
| Ticket email partner | Email, message content, appropriate ticket ID | Behavioral history, risk scores |
| Operations reporting | Registrations per event/day | Individual emails and IDs when aggregate suffices |
| Unauthenticated guest API | Public event details | Attendee lists and contact information |

Do not share a single `FullProfileDTO` across every consumer. Each API should have a **reviewed schema that defaults to not exposing new fields** when entities evolve.

## 8. Database Defaults: Query Only Needed Columns and Rows

Privacy defaults also apply to how data is read from stores, not just the final JSON output.

Suppose a `registration` table stores email, operational info, and optional preferences. When checking only status, prefer a projection:

```sql
SELECT registration_id, event_id, registration_status
FROM registration
WHERE registration_id = :registration_id
  AND subject_id = :authenticated_subject_id;
```

This example reduces both **columns** and **row scope**. `:authenticated_subject_id` must come from a server-authenticated identity, never trusting an arbitrary client-entered ID. Multi-tenant apps must check tenant and specific permission relationships.

### 8.1. Having Data Does Not Mean Permission to Process

A table holding emails, phone numbers, and usage behavior does not grant every service permission to use them. You can model data contracts/metadata:

```yaml
processing_activity_id: event-ticket-delivery
purpose: deliver_registered_ticket
data_fields:
  - email
  - registration_id
  - event_id
allowed_consumers:
  - ticket-delivery-service
recipient_scope: approved-ticket-provider-only
retention_reference: reviewed-ticket-data-policy
lawful_basis_reference: legal-review-required
approval_status: DRAFT
```

This is an **unapproved example**. Metadata helps governance, but does not make an activity lawful on its own. Accountable owners must verify necessity, processing conditions, recipients, retention, and rights.

### 8.2. Avoid Defaulting to Full-Table Analytics Access

When the product team only needs daily ticket counts:

```sql
-- Illustrative aggregation query, e.g., PostgreSQL.
SELECT
    event_id,
    DATE_TRUNC('day', created_at) AS registration_day,
    COUNT(*) AS registration_count
FROM registration
GROUP BY event_id, DATE_TRUNC('day', created_at);
```

Do not export emails and phone numbers if only counts are needed. **Aggregated numbers are not automatically anonymous** in very small groups or when linkable to other datasets; assess inference/re-identification risk before publishing.

## 9. Collection Defaults: Do Not Collect "Just in Case"

Common but insufficient excuses:

- "Maybe marketing will need it later."
- "The database already has this column so let's add it to the form."
- "More data makes predictive models better."
- "Grab GPS to be safe, even though the feature only finds stores by district."
- "Require date of birth to verify customers, despite having no age rule."
- "Save full request bodies to make debugging easier."

Privacy by Default requires the organization to answer **why that field is needed right now, for what purpose, and at what granularity**.

### 9.1. Classifying Fields by Need

| Category | Meaning | Behavior to consider |
| --- | --- | --- |
| **Required for primary purpose** | Cannot complete the chosen task without it | Collect only with basis and real need; explain clearly |
| **Conditional** | Needed only when user enables a related feature | Display and collect only when the feature is selected |
| **Optional** | Service still works if omitted | Do not require input; do not turn omission into an error |
| **Not needed** | Lacks clear purpose and basis in the current flow | Exclude from forms, DTOs, analytics, and persistence |

If a legal procedure mandates collecting a specific field, it may fall under required. However, that does not grant permission to **use that field for an unrelated secondary purpose**.

### 9.2. Progressive Collection

For example, event attendees receive e-tickets. Instead of asking for a home address upfront, ask for a **delivery address** only if the user explicitly opts for courier delivery of physical tickets or materials. This cuts risk at the source.

**Collecting on demand does not mean bombarding users with popups.** Interfaces should provide sufficient info at the moment users decide, avoiding annoyance or deception.

## 10. Consent and Choice: Unknown State Is Not Consent

If an activity genuinely relies on subject consent, a default state **lacking valid evidence** must never be interpreted as `GRANTED`.

### 10.1. Distinguishing Key States

| State | Meaning | Behavior for consent-based purposes |
| --- | --- | --- |
| `NOT_ASKED` | No choice/evidence recorded yet | Do not process |
| `PENDING_CONFIRMATION` | Confirmation step incomplete where required | Do not process |
| `GRANTED` | Valid consent within active scope | May process if other conditions are also satisfied |
| `DENIED` | Subject declined | Do not process |
| `WITHDRAWN` | Subject withdrew consent | Do not continue future processing based on that consent |
| `EXPIRED`/`INVALIDATED` | No longer valid or conditions/evidence invalid | Do not process |

`NOT_ASKED` may be represented by **the absence of a record**, without fabricating a `DENIED`. Expiration states should only be used where appropriate rules apply; do not assume all consents share the same expiry.

### 10.2. Frontend Off by Default Is Not Enough

An unchecked box is a UI indicator, **not a server-side control**. When the server receives a crafted request with `newsletterOptIn=true`, it must verify that it reflects a valid choice, the right purpose, notice version, subject, and applicable conditions.

A system might require two-step email confirmation for a purpose in certain contexts, yet **double opt-in is not a universal legal mandate for all consent**. Set `GRANTED` only when the workflow meets actual contextual requirements.

### 10.3. Withdrawal Changes Behavior, Not Just UI

If a user withdraws newsletter consent at 10:00, a campaign scheduled at 09:00 must not go out at 10:05 using a stale snapshot. Senders must verify sufficiently fresh effective state, sync to recipients, and handle queued items appropriately.

**Privacy by Default on failure** is critical: when the preference service is unreachable, never default consent-based purposes to enabled just because the choice cannot be read.

## 11. Java 17 / Spring Boot: Input DTOs and Safe Defaults

The following example illustrates an event registration API: delivering tickets for the primary purpose and **not enabling newsletters** when the client omits the optional field.

### 11.1. Request DTO Separating Required Data and Optional Choices

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record EventRegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    Boolean newsletterOptIn
) {}
```

Using `Boolean` instead of `boolean` on requests helps distinguish **omitting the field** from **sending false**, though business rules must be defined clearly. Here, omitting the choice is treated as **consent not granted**, rather than asserting the user actively declined.

### 11.2. Service Not Treating `true` as Sufficient Evidence

```java
import java.util.UUID;

public record RegistrationResult(
    UUID registrationId,
    String registrationStatus
) {}

public interface ConsentEvidenceService {
    void recordVerifiedGrant(
        UUID subjectId,
        String purposeId,
        String noticePresentationReference
    );
}
```

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EventRegistrationService {
    private final RegistrationRepository registrations;
    private final ConsentEvidenceService consents;
    private final NoticePresentationVerifier noticeVerifier;

    public EventRegistrationService(
            RegistrationRepository registrations,
            ConsentEvidenceService consents,
            NoticePresentationVerifier noticeVerifier) {
        this.registrations = registrations;
        this.consents = consents;
        this.noticeVerifier = noticeVerifier;
    }

    @Transactional
    public RegistrationResult register(
            UUID authenticatedSubjectId,
            EventRegistrationRequest request,
            String serverIssuedNoticePresentationRef) {

        var saved = registrations.create(
                authenticatedSubjectId, request.eventId(), request.email());

        // Process the optional choice only when client explicitly sends true
        // AND the evidence has been verified by the system.
        if (Boolean.TRUE.equals(request.newsletterOptIn())) {
            noticeVerifier.requireValidPresentation(
                authenticatedSubjectId,
                "optional_event_newsletter",
                serverIssuedNoticePresentationRef);

            consents.recordVerifiedGrant(
                authenticatedSubjectId,
                "optional_event_newsletter",
                serverIssuedNoticePresentationRef);
        }

        return new RegistrationResult(saved.id(), "REGISTERED");
    }
}
```

This is an **educational sample, not standalone production code**. `RegistrationRepository`, `NoticePresentationVerifier`, and related types must be defined in the application. Verifying a notice presentation reference alone does not prove the user acted **freely, informed, affirmatively**, or met every legal condition. Check those requirements against the actual consent mechanism; do not turn a client-submitted `true` field into conclusive proof.

Additionally:

- `authenticatedSubjectId` must come from an authenticated identity or appropriate verification; never trust arbitrary sender IDs.
- If the request omits `newsletterOptIn`, **do not emit a `GRANTED` event** and do not add the email to newsletter lists.
- Handle errors and rollbacks to avoid inconsistent registration/consent states; across separate databases, consider transactional outbox and idempotency.
- Data for **ticket delivery** must have its own assessed basis and not depend on newsletter choices.
- For unauthenticated users, design contextual subjects/identifiers without creating over-identifying profiles.

### 11.3. Defaults Must Not Turn On from Missing Database Values

A consent check should **fail closed** for activities requiring consent:

```java
import java.util.UUID;

public final class NewsletterGate {
    private final ConsentQuery consentQuery;

    public NewsletterGate(ConsentQuery consentQuery) {
        this.consentQuery = consentQuery;
    }

    public boolean canSend(UUID subjectId) {
        return consentQuery.findCurrent(
                    subjectId, "optional_event_newsletter")
            .filter(c -> c.isValidGrantedForCurrentPurpose())
            .isPresent();
    }
}
```

`ConsentQuery` and record types are illustrative. Real checks also need scope, version, expiry, permissions, freshness of state, and withdrawal checks. When the state store is unreachable, never default to `true` just so "campaigns keep running."

## 12. Settings and Configuration: Controlled Default Declarations

An application might have a privacy settings table:

```yaml
privacy_settings_schema_version: 1
defaults:
  public_profile_visibility: private
  optional_newsletter: not_granted
  optional_analytics: disabled_until_allowed
  optional_ad_tracking: disabled_until_allowed
  location_background_collection: disabled
  user_directory_listing: disabled
  export_personal_data_public_link: disabled
  debug_log_full_body: disabled
  cache_sensitive_response: no_store
retention:
  registration_drafts: reviewed_draft_lifecycle
  ticket_records: reviewed_ticket_retention
  security_logs: reviewed_security_log_retention
```

This is a design example, **not a built-in framework config file**; `reviewed_...` IDs must map to real policies. A `no_store` setting takes effect only if HTTP responses/caches are configured and tested accordingly.

### 12.1. Default Configuration Is Not Legal Consent

When an account is created, `optional_newsletter: not_granted` indicates **insufficient basis to enable the consent-based flow**; it does not necessarily mean the user actively declined. If users have a true decline option, preserve `DENIED` events separately from unasked states where needed.

For activities with an independent legal basis, do not blindly assign `consent=true` to bypass gates; those activities need separate purpose and permission controls.

### 12.2. Configuration Changes Across Versions

If a new release adds a `publicProfile` feature:

- Existing users are **not automatically switched to public**.
- New users default to private unless public visibility is a necessary, justified, and properly scoped part of the chosen function.
- Migrations must preserve validly recorded choices and never infer from `NULL`.
- Any new data flow must pass review before enabling.
- Do not flip a global `featureFlag=true` to activate tracking SDKs for ineligible users.

## 13. Least Privilege: Not Everyone Can View by Default

Privacy by Default requires examining **data accessibility**, not just whether a user's account has a private mode toggle.

### 13.1. Permissions by Role, Object, and Purpose

A model may require:

- Users read only their own profiles.
- Support staff read only assigned tickets.
- Delivery couriers view only assigned orders and fields required for delivery.
- Operations teams see only aggregate metrics, not full PII by default.
- Infrastructure admins do not automatically have read access to content data if their duties do not require it.
- New integration API keys receive only minimal scopes.

| Role | Access default | Expansion conditions |
| --- | --- | --- |
| Unauthenticated guest | Only genuinely approved public content | Authentication and separate permissions when needed |
| Authenticated subject | Own account data per purpose | No reading other users' profiles |
| Support staff | No access to all profiles | Assigned ticket, access to exact needed fields |
| Courier partner | No access to all orders | Assigned active order and needed fields only |
| Analyst | Statistics within approved scope only | Detailed access requires purpose and permission assessment |
| New integration | Empty scope or minimal registration scope | Granted only after review and approval |

**Role-based access control is insufficient if permissions also depend on order, tenant, purpose, or data field.** Object-level controls (BOLA/IDOR), attribute-based controls (ABAC), and time-bound conditions may be required.

### 13.2. Do Not Set "Public" to Fix Permission Errors

An internal service failing with `403` must never be fixed by making a personal data bucket `public-read` or granting a service account access to every profile. Identify the exact permissions needed and grant the proper scope.

IAM, storage, database, or search index configs should **deny by default** for ungranted flows. Still, that is a **security layer**; you must also evaluate whether collecting and using the data is privacy-necessary.

## 14. Data Sharing: Do Not Broadcast to All Recipients

Privacy by Default does not forbid all sharing. An order may need to pass an address to an assigned courier. What matters is **not expanding recipients and fields merely for convenience**.

### 14.1. Bounded Flow Model from the Start

```mermaid
flowchart TD
    USER[User] --> UI[Form with only needed data]
    UI --> API[API validate + check purpose]
    API --> DB[(Store per retention policy)]
    API --> DTO[Minimal response DTO]
    DTO --> USER
    API --> DELIVERY{Approved sharing task?}
    DELIVERY -->|Yes| ALLOW[Restrict recipient/field/scope]
    DELIVERY -->|No| BLOCK[Do not transmit data]
    ALLOW --> PARTNER[Function-appropriate recipient]
    API --> OPTIONAL{Optional activity requiring consent?}
    OPTIONAL -->|Conditions met| EXTRA[Scoped optional flow]
    OPTIONAL -->|Unmet| OFF[Do not enable SDK / send events]
    DB --> RETENTION[Scheduled disposition]
```

When adding a new vendor or purpose, assess **recipient role, legal basis, notice conditions, subject rights, processing region, retention, and onward transfer**. Never treat an API `200 OK` as proof of proper sharing.

### 14.2. Designing for Vendors

A data contract should specify:

- Recipients, specific purpose, and role.
- Fields sent, authorization conditions, bulk-query limits.
- Secondary use rights, subprocessor transfers, and approved scope.
- Party responsible for deleting/returning data upon completion.
- Mechanisms for rights requests, incidents, audits, and reviews.
- Relevant privacy notices, if applicable.

**Do not substitute "trusted recipient" for technical and contractual limits.**

## 15. Retention by Default: Data Has a Designed End

A common anti-pattern is `retention = FOREVER` simply because nobody chose a limit. Privacy by Default requires the organization to **define retention schedules aligned with purpose and obligations**, rather than retaining every record indefinitely.

### 15.1. Defining Retention per Dataset

| Dataset | Purpose | Reasonable default to design |
| --- | --- | --- |
| Unsubmitted drafts | Help users finish forms | Defined expiry and deletion mechanism when no longer needed |
| Registered tickets/events | Fulfill registration and related obligations | Policy per verified task/conditions |
| Newsletter list | Send content while valid conditions hold | Stop upon withdrawal and handle data per rights/obligations |
| System logs | Operations, security, and investigation | Minimal fields, restricted view access, and deletion schedule |
| Analytics data | Measure feature effectiveness | Prefer aggregation, reduced IDs, and retention limit |
| Statutory retention records | Retain records per verified legal rules | Keep only fields/record sets required for the applicable period |
| Data under legal hold | Preserve evidence for a specific matter | Isolate, restrict access, review, and release hold |
| Backups | System recovery | Separate lifecycle; prevent restoring and reusing validly deleted data |

No single day/month limit applies universally to all cases. **Do not invent day counts** or claim the law mandates a specific duration without verification.

### 15.2. Restore Defaults for Backups

If a user's data was validly deleted and the system restores an older backup, a mechanism is needed to **reapply deletion/restriction decisions and withdrawn choices** before allowing data back into active processing flows.

Backups must not be treated as "out-of-scope data stores" just because per-record deletion is hard. Evaluate applicable conditions, copy lifecycles, access restrictions, and safe recovery procedures.

## 16. Default Logging, Telemetry, and Caching

An API returning a minimal response can still leak data through **logs, tracing, APM, crash reports, caches, or analytics SDKs**.

### 16.1. Minimal Logging

```java
// Avoid: accidentally logging the whole body containing email, phone, token.
log.info("registration request={}", request);

// Prefer logging approved outcomes and metadata:
log.info("registration outcome={} requestId={}",
         "SUCCESS", safeRequestReference);
```

`safeRequestReference` is an illustrative correlation ID; it may still link to an individual and thus requires access control and retention. **Do not log full DTOs** merely for debugger convenience. For incident investigations needing extra data, design temporary, bounded, approved, access-controlled, auto-expiring toggles instead of leaving full-body logging on by default.

### 16.2. HTTP Caching

Responses containing sensitive data may require:

```http
Cache-Control: no-store
```

Directive selection depends on data and purpose. `private` and `no-store` are not synonymous; verify browser, CDN, proxy, and client behavior. Cache headers **do not prevent a recipient who has already downloaded data from copying it**.

### 16.3. Telemetry and SDKs

In analytics/advertising activities requiring consent or specific conditions, SDKs must **not send information before conditions are met**. Hiding a UI button or sending `consent=false` after the SDK has already transmitted data is too late.

Inspect network requests when:
1. App first opens, no choice made.
2. Subject declines.
3. Subject grants a valid choice.
4. Subject withdraws.
5. Consent service is unreachable.
6. App upgrades or old config is restored.

Telemetry for essential security or operations may have a separate basis assessment, but must still limit fields and retention; do not assume a "technical event" is always anonymous.

## 17. Defaults When Designing Search, Export, and Public Access

A major risk area is features letting others **search, download, or view individual data in bulk**.

- **Search:** do not enable autocomplete over all customers' emails or phone numbers by default.
- **User directory:** do not automatically publish account directories.
- **Export:** do not leave full-profile export enabled for every role by default.
- **Share links:** do not generate "anyone with the link can view" URLs unless needed.
- **Bulk APIs:** do not expose endpoints fetching millions of records when single-resource lookup suffices.
- **GraphQL:** do not allow querying sensitive fields just because they exist in the schema; enforce per-field and per-resource authorization.
- **File storage:** do not configure `public-read` on scanned IDs or profiles.
- **Access grants:** include scope and expiry, revocable when the task ends.

Record counts and recipient scope are also part of Privacy by Default. An endpoint exporting only four fields yet returning **all customers** to an unauthorized caller still fails to protect privacy.

## 18. Safe Configuration When Values Are Missing or Errors Occur

A good default must be defined for **error paths**, not just the happy path.

### 18.1. Dangerous `NULL` and Fallback Cases

```java
// Wrong if null/no record is treated as consent.
boolean allowed = storedConsent == null || storedConsent.isGranted();

// Safer for activities genuinely relying on consent:
boolean allowed = storedConsent != null
        && storedConsent.isValidGrantedForPurpose();
```

This illustrates the principle: **absence of evidence must not be interpreted as permission**. For activities with another basis, do not apply this consent gate blindly across everything.

### 18.2. Configuration Failures and Fail-Safe Behavior

| Failure scenario | Behavior to design |
| --- | --- |
| Consent service timeout | Do not auto-enable optional consent-based processing |
| Privacy policy registry missing rule | Do not open unapproved new flows; alert owner |
| API projection error | Do not fall back to returning the raw entity to "avoid errors" |
| Retention period not found | Do not default to keeping forever; trigger review, do not delete blindly if obligations exist |
| Resource-level permission undetermined | Deny access per safe policy, do not open all records |
| UI config fails to load | Do not assume the user selected public/tracking |
| Consent withdrawal sync queue fails | Retry/alert, check at point of use, and reconcile |
| Privacy notice translation missing | Do not use an outdated notice describing the wrong purpose to legitimize a new flow |

**Fail closed** must be applied properly to the right activity. If an entire essential healthcare service shuts down because a marketing preference endpoint fails, that is **flawed dependency design**, not a Privacy by Default success. Separate required activities with independent bases from optional purposes.

## 19. Versioning: New Releases Must Not Automatically Expose Legacy Data

A product can elevate risk when:

- Adding new fields to an entity.
- Adding a new SDK or vendor.
- Changing profile mode from private to searchable.
- Expanding the purpose of old data.
- Increasing default retention.
- Granting permissions to a new role.
- Changing the name or scope of an earlier preference.
- Restoring a database or config predating a subject's withdrawal.

### 19.1. Migration Matrix

| Scenario | Verification rule |
| --- | --- |
| Feature applies only to new users | Do not auto-enable for existing users without an appropriate decision |
| Legacy `NULL` value | Do not convert automatically into `GRANTED` or `PUBLIC` |
| Adding an independent purpose | Assess new basis, notice, and choice where required |
| Changing vendor within same purpose | Review roles, data, region, contracts, notice, and risks |
| Legacy data with unclear retention | Data inventory, owner, valid keep/delete decision; do not keep forever by default |
| Changing authorization logic | Test object/tenant/field permissions before release |
| Changing response schema | Exact-field tests prevent leaking new fields |
| Changing consent state model | Do not run migrations writing `true` for all users |

If a change is significant, a **PIA/DPIA, notice, or fresh choice** may be needed under the applicable framework. Never use "users can always turn it off in Settings" to substitute for required assessments.

## 20. Testing Privacy by Default

Testing should begin with **a brand-new account that touches no settings** and observe what the system actually processes.

### 20.1. Functional Test Matrix

| Scenario | Expected result |
| --- | --- |
| New account | Only configs/processing needed for selected functions; secondary purposes remain off |
| Registration form omits newsletter | No `GRANTED` consent created; not added to mailing list |
| Select decline and reload page | Optional flows stay off; no out-of-scope SDK/requests |
| User withdraws consent | Sending workers do not rely on stale snapshots; proper sync occurs |
| New profile | Not publicly exposed if public visibility is unneeded for the purpose |
| API entity gains a new field | Response does not automatically expose the new field |
| Querying another account | Receives no PII of others, even with a known ID |
| Unassigned employee | Cannot read profiles/documents outside assigned duties |
| New SDK/analytics | Does not run with optional data before conditions are met |
| Consent service down | Does not auto-enable consent-required activities |
| Draft data past need | Retention/disposition workflow executes per policy |
| Restoring old backup | Does not revive withdrawn purposes or validly deleted data |
| Multi-tenant system | Cannot view data or settings of another tenant |
| Export and GraphQL | Server enforces schema/field, scope, and volume limits |
| User requests deletion | Handled per purpose/store/recipient; exceptions assessed, not kept forever |

### 20.2. Java Unit Test: Omitted Optional Choice Must Not Auto-Enable

Parsing an optional flag can be isolated into an easily testable helper:

```java
public final class OptionalChoice {
    public static boolean explicitlySelected(Boolean value) {
        return Boolean.TRUE.equals(value);
    }

    private OptionalChoice() {}
}
```

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OptionalChoiceTest {
    @Test
    void absentMeansNotSelected() {
        assertFalse(OptionalChoice.explicitlySelected(null));
    }

    @Test
    void falseMeansNotSelected() {
        assertFalse(OptionalChoice.explicitlySelected(false));
    }

    @Test
    void trueRequiresSeparateEvidenceValidation() {
        assertTrue(OptionalChoice.explicitlySelected(true));
    }
}
```

**Limitation:** This unit test proves only that `null` and `false` do not become `true`. It does not prove valid consent when a request sends `true`; evidence, scope, auth, version, notice, withdrawal, and applicable legal conditions must still be verified.

### 20.3. Exact Response Field Testing

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RegistrationSummaryResponseTest {
    @Test
    void publicDtoContainsOnlyApprovedFields() throws Exception {
        var response = new RegistrationSummaryResponse(
            UUID.fromString("11111111-1111-4111-8111-111111111111"),
            "Workshop A",
            "CONFIRMED");

        var json = new ObjectMapper()
            .readTree(new ObjectMapper().writeValueAsString(response));

        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("registrationId", "eventTitle", "registrationStatus"),
            fields);
    }
}
```

DTO testing does not replace authorization and does not prove fields remain necessary for the approved purpose; integration tests with **real requests, callers, nested data relations, and other endpoints** are required.

### 20.4. Network and Infrastructure Checks

- Does the browser transmit data to ad trackers upon page load?
- Does the API gateway log request/response bodies containing tokens/emails?
- Is any document storage bucket configured as `public-read`?
- Does the search index expose new user data publicly?
- Before user choice, does the mobile SDK send `deviceId`/GPS?
- Does the database run cleanup jobs aligned with approved retention?
- Does a feature-flag change open flows for ineligible users?
- Do restore tests reapply deletions, restrictions, and latest consent states?

## 21. Operations and Accountability: Defaults Do Not Protect Themselves Forever

Defaults can erode due to campaigns, integrations, migrations, or KPI pressures. Ongoing governance is essential.

| Role | Responsibility |
| --- | --- |
| **Product Owner** | Defines primary/secondary functions, purposes, and necessity of each field |
| **Privacy/Legal** | Assesses legal conditions, rights, notices, consent, and impact |
| **Security** | Controls permissions, data in transit, secrets, logging, and secure configs |
| **Engineering** | Implements defaults across server, DB, UI, SDK, API, retention, and tests |
| **Data Steward** | Maintains data inventory, purpose-to-field mappings, copies, and lineage |
| **SRE/Operations** | Monitors configuration integrity, deletion jobs, backup/restore, incidents |
| **Vendor Management** | Governs sharing contracts, recipients, subprocessors, retention limits |
| **QA/Accessibility** | Tests user journeys, language clarity, default states, and usability |
| **Authorized Approver** | Approves exceptions/adjustments and requires compensating controls |

### 21.1. New Feature Release Criteria

1. Documented **purpose** and **reviewed legal basis/processing conditions**.
2. Matrix of collected/generated fields, storage locations, recipients, and minimization level.
3. Configuration defined for new accounts, existing accounts, and offline/disconnect states.
4. User- and resource-level authorization, not solely broad roles.
5. UI clearly explains new flows without turning an option into an unreasonable requirement.
6. New consent/preferences do not default to enabled without a valid choice.
7. Retention schedule and end-of-purpose deletion/restriction workflow exist.
8. SDKs/queues, partners, caches, logs, and backups have been checked.
9. Integration tests cover **unselected**, **declined**, **withdrawn**, **feature migration**, and rights.
10. PIA/DPIA decision made when required by law or risk level.

A checked-off checklist does not by itself prove compliance; evidence must come from real data, systems, and observed behavior.

## 22. Sensitive Data, Children, and Vulnerable Groups

Privacy defaults are especially critical when individuals **struggle to understand or control** processing impacts.

Examples:

- Learning apps should not default to exposing students' names and progress to all accounts.
- Health apps should not default to sharing lab results with communities or ad tools.
- Location apps should not default to background location tracking when users only want the nearest service point.
- Social assistance systems should not expose lists of aid recipients containing sensitive info.
- Risk analytics systems should not ingest every linkable dataset just because a model "might improve accuracy."

Mandatory processing obligations may exist in healthcare, education, or public services; the goal is **limiting and protecting within mission scope**, not arbitrarily disabling essential data. Special data categories may require distinct conditions beyond ordinary legal bases under applicable law.

## 23. Privacy by Default in PIA/DPIA

When conducting a **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** under applicable obligations/risks, teams should ask not only "is it encrypted?" but also:

1. When the user takes zero action, **which data is already collected and transmitted**?
2. Does any SDK or service access data beyond the primary feature?
3. Can fields, precision, or frequency be reduced while keeping the feature working?
4. Is data visible to others by default? Who can run bulk queries?
5. Which purposes are bundled into one button or one shared `consent` state?
6. Does retention have distinct triggers and permissions per dataset?
7. Are vulnerable groups, health/biometric data, automated decisions, or large-scale tracking involved?
8. Are copies created by logs, caches, analytics, vendors, and backups inventoried?
9. During feature upgrades, are legacy user states preserved within appropriate scope?
10. If the system errors, do fallback configs **unintentionally expose data**?
11. What is the residual impact on individuals, and are less intrusive options available?
12. Who decides and assumes accountability if opting to enable a broader setting than the default?

**PIA/DPIA is not just a final project file.** If an assessment reveals a convenience widget is auto-collecting GPS or defaulting logins to public, the team should alter the design before data enters live flows.

## 24. Common Mistakes

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| "Having a privacy settings page is enough" | Users must protect themselves; background flows may still run | Enforce defaults in server, SDK, and backend |
| "Privacy by Default = reject all processing" | Core functions may have necessary data and distinct bases | Separate necessary from optional; bind to purpose |
| Pre-select newsletter and allow opt-out | Starts secondary activity before valid choice | Do not grant consent by default |
| Checkbox is off yet analytics still fires | UI contradicts actual processing | Gate network/SDK calls and test |
| Public profile immediately upon creation | Exposes info unnecessarily before decision | Default to private when public is unneeded |
| API returns full JPA entity | New fields leak automatically in JSON | DTO/projection allowlists |
| Staff role sees all profiles | Access excessive relative to duties | Object/field/purpose-level controls |
| Keep all data forever for convenience | Loss of retention control | Retention per purpose and records, with disposal |
| Debug-log entire bodies | Creates PII copies in observability tools | Log approved fields only, with retention and access limits |
| `public-read` bucket to avoid 403 | Drops access control, easy leakage | Grant proper IAM/scopes |
| Auto-enable new feature after migration | Bypasses old choices and notices | Reviews, migration tests, state preservation |
| Default `true` if service times out | Opens processing without conditions | Fail closed for consent-based activities |
| Use consent state for essential services too | Causes false disruption or wrong legal basis | Separate purposes/bases/gates |
| Test only the UI | Backend, API, SDK, logs may still process | Integration and network tests |
| Call pseudonymous IDs anonymous | Can still link back to individuals | Assess re-identification risk |
| Rely on notices to legitimize over-collection | Transparency does not replace necessity | Remove/minimize data at the start |
| Treat encryption as sufficient | Encryption does not reduce recipients or retention | Combine minimization, access control, retention |
| Skip vendor and data sharing reviews | Data leaves to third parties bypassing UI defaults | Sharing register and contract reviews |

## 25. Practice Exercises

### Exercise 1 — Designing New Accounts

**Context:** A new learning network creates profiles with `publicProfile=true`, `shareLearningProgress=true`, `emailMarketing=true`, `keepDataForever=true`.

**Prompt:** Propose better defaults, state conditions for enabling a feature, and distinguish optional activities from core service operations.

*Hint:* Private profile, progress visible only to authorized roles, marketing off by default if consent-based, purpose-bound retention; learning functions still process needed data under an assessed basis.

### Exercise 2 — Over-Collecting Form

**Context:** To receive an e-ticket, a form demands email, phone number, residence, date of birth, ID photo, and continuous GPS.

**Prompt:** Classify fields as required/conditional/optional/not needed. List questions to verify before dropping or keeping each field.

*Hint:* Ticket delivery usually needs email or an appropriate contact channel; remaining fields require specific business or legal justification. If only verifying age, consider whether full DOB is needed or just eligibility confirmation; do not treat sensitive data as required by default.

### Exercise 3 — Preference Service Disconnection

**Context:** A marketing email worker hits timeouts reading the consent service. To protect revenue, devs plan to default `allowed=true`.

**Prompt:** Explain the risk and redesign the workflow. What about transactional emails with an independent basis?

*Hint:* Do not infer consent from timeouts; block/defer optional processing, retry and alert; decouple transactional emails from marketing consent so valid flows are not wrongly disrupted.

### Exercise 4 — API Adds a New Field

**Context:** Entity `Customer` gains `healthFlag` for another feature. A customer list API returns the entity directly and begins exposing the new field.

**Prompt:** Identify the design flaw, fix, and three tests preventing recurrence.

*Hint:* DTO allowlist, resource/field-level permissions, exact JSON field-set test, cross-user integration test, plus log/export/GraphQL checks.

### Exercise 5 — Retention Periods

**Context:** A system holds login logs, accounts, transaction records, drafts, and analytics. All share `retain_forever=true`.

**Prompt:** Build a retention matrix distinguishing purpose, retention rationale, accountable owner, period/criteria, and deletion trigger; note statutory record obligations.

*Hint:* Do not fabricate legal timeframes; each dataset has its own basis and disposal rule; backups/holds require tailored policies and must not hold unrelated data.

### Exercise 6 — Mobile SDK Collects Too Early

**Context:** An app initializes an ad analytics SDK on the splash screen, then shows a popup asking if the user permits tracking.

**Prompt:** Redraw an appropriate initialization flow and a network test plan across four states: unchosen, declined, valid consent, and withdrawn.

*Hint:* Assess applicable conditions; for choice-required activities, send no data before conditions are met, handle post-withdrawal, and avoid auto-enabling during upgrades.

### Exercise 7 — Delivery Partner Requests More Data

**Context:** A courier wants full customer profiles "in case support is needed later." Actually they only need delivery addresses and appropriate contact methods for assigned orders.

**Prompt:** Design the data contract, DTO, per-order authorization, and limits on retention/further use.

*Hint:* Only needed fields, only properly assigned orders, approved recipients, retention bounds, and rights/deletion support; sharing notices must match reality.

### Exercise 8 — Migration Changes Defaults

**Context:** A new version adds "publicly display completed lessons." The feature defaults to enabled for all legacy accounts holding `NULL`.

**Prompt:** Propose schema changes, migration, UI, and test plans to prevent unscoped and unconditioned public exposure.

*Hint:* Never interpret `NULL` as public; distinguish existing/new accounts, assess purpose and choices, use versioned defaults, test pre/post-deploy, and inspect actual public data.

## 26. Privacy by Default Inspection Checklist

- [ ] Specific purpose and processing conditions assessed for every activity.
- [ ] Only genuinely required fields requested; conditional fields appear only when relevant features trigger.
- [ ] Optional purposes do not self-enable when conditions or evidence are lacking.
- [ ] Subject decisions are honored across web, mobile, backend, workers, SDKs, and recipients.
- [ ] Explanatory UI and choice mechanisms avoid dark patterns.
- [ ] APIs return minimal DTOs/projections, never raw internal entities.
- [ ] Access control checks roles **and** resources/tenants/purposes/attributes where needed.
- [ ] Profiles, directories, share links, and storage are not public unless required.
- [ ] Search, bulk export, GraphQL, and partner APIs enforce field, record-count, and recipient limits.
- [ ] Retention is managed per purpose/dataset; never kept indefinitely by default.
- [ ] Logs/traces/caches/analytics do not copy out-of-scope PII automatically.
- [ ] Optional SDKs transmit no data before corresponding conditions are satisfied.
- [ ] When config sources are missing or fail, unapproved purposes do not auto-enable.
- [ ] Services with independent bases are not forced to depend on unrelated consent.
- [ ] Mechanisms exist for withdrawal, halting processing, rectification/deletion, and syncing to recipients per applicable rights.
- [ ] Backup/restore does not resurrect old choices or validly deleted data in live systems.
- [ ] Feature flags, new configs, and migrations are reviewed for both new and existing accounts.
- [ ] Evidence covers API tests, network captures, permissions, retention, restore, and real data maps.
- [ ] Data inventory and sharing register reflect live systems and partners.
- [ ] High-risk activities have PIA/DPIA or equivalent assessments when needed.
- [ ] An owner and post-release monitoring mechanism exist for defaults, not just at initial design.

## 27. Summary

1. **Privacy by Default protects privacy from the initial state**, without forcing users to disable unnecessary or unconditioned processing.
2. The principle minimizes **data volume, processing extent, storage duration, and accessibility**.
3. **Privacy by Design is the overarching direction; Privacy by Default is a concrete requirement for how the system behaves prior to valid expansion settings.**
4. **It does not mean "everything off"**: processing genuinely required for a service with proper legal basis and conditions can proceed. Secondary purposes do not inherit that permission.
5. **Defaults must be enforced system-wide**, covering DTOs, authorization, consent gates, SDKs, logs, sharing, retention, restores, and migrations.
6. **Privacy defaults must endure through change**: adding fields, vendors, features, recipients, or retention extensions triggers re-review and re-testing.
7. **Transparency and subject rights accompany defaults**: users must know what happens, manage choices, and exercise rights under applicable regulations.

> **Most important code review question:** "If a new user clicks no privacy settings at all, and if an auxiliary service fails, exactly what data is still collected, processed, sent, displayed, retained, and who can view it — and is every single operation genuinely necessary, properly justified, and strictly bound to its purpose?"
