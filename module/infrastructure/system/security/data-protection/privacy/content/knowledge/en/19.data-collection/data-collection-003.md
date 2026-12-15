# Determining Mandatory Fields

> **Chapter:** Data Collection  
> **Scope:** Determining which personal data fields truly must be provided to fulfill a specific purpose; distinguishing business-mandatory, conditional, and regulatorily mandated fields from optional fields. This lesson connects collection to purpose limitation, data minimization, Privacy by Design/Default, transparent notice, consent and choice management, subject rights, sharing, retention, erasure, and privacy risk assessment.

## Learning Objectives

After this lesson, learners can:

1. Explain **mandatory/required fields** in a privacy context, distinguishing them from `NOT NULL` in a database or an asterisk `*` in the UI.
2. Classify fields as **required for the primary purpose**, **conditionally required**, **optional for an independent purpose**, **internally generated**, **needing further verification**, or **unnecessary to collect**.
3. Use the **necessity test** to prove each field connects to a specific purpose and examine less intrusive alternatives.
4. Design forms, APIs, and storage so fields are requested only at the **right step, right precision, and right user scope**.
5. Distinguish **input requirements**, **processing basis**, **consent**, **contract acceptance**, and **device permissions**; avoid using one checkbox to legitimize every purpose.
6. Build a `purpose → field → requirement → alternative → retention → recipient` matrix and assign responsibilities across Data Owner, Product, Privacy/Legal, and Engineering.
7. Write illustrative validation in **Java 17/Spring Boot**, conditional constraints in **PostgreSQL**, collection policies in YAML, and JUnit tests.
8. Detect "hidden mandatory fields" from SDKs, telemetry, logs, cookies, providers, and indirect data flows.
9. Re-evaluate mandatory status when products change, subjects exercise rights, or new purposes and recipients are added.

## 1. Why Does an Asterisk (`*`) on a Form Not Prove a Field Is Necessary?

An event registration system asks attendees to enter:

- Email to receive the e-ticket.
- Full name.
- Phone number.
- Date of birth.
- Home address.
- Identity document photo.
- GPS coordinates.
- Company name and job title.
- Newsletter opt-in.

Developers can easily set `required` on every box so the form always gets populated. Yet the user only wants to **receive a ticket via email**. Forcing them to provide GPS or an ID photo may be unnecessary for that task, increasing tracking, identification, sharing, and unnecessary storage risks.

**The core question is not "do we want this data?" but "without collecting this field, can the specified activity genuinely not be reasonably performed?"**

### 1.1. Operational Definition

A **mandatory field** is a field with a clear reason and condition requiring the user to provide it—or the system to possess it—to perform **a defined processing activity**, after considering purpose, legal basis/conditions, business need, and lower-data alternatives.

The word "mandatory" is **always contextual**:

- Mandatory **for which purpose**?
- For **which user group and journey**?
- Under **which conditions**?
- Under **which basis or requirement**?
- At **which step** must the data exist?
- Does the data need to be **complete, or can it be verified using a less detailed signal**?
- If not provided, **what consequence is reasonable and clearly explained**?

There is no status of "this field is mandatory for the entire company" simply because one department once needed it.

### 1.2. Mandatory Does Not Mean Unlimited Use

Even when a field is needed for a transaction to occur, that does not automatically permit:

- Using the field for ads or model training for another purpose.
- Allowing every employee to view it.
- Syncing it to every partner.
- Keeping it indefinitely.
- Disclosing it publicly to others.
- Ignoring access, rectification, erasure, or restriction requests within applicable law.

**Necessity must be proven per purpose and across the entire lifecycle**, not just when clicking Register.

## 2. Six Field Categories to Distinguish

| Category | Meaning | Example in Event Registration | Rule |
| --- | --- | --- | --- |
| **Required for chosen function** | Without it, the function cannot operate via the defined reasonable approach | Email when tickets are delivered only via email | Collect only after appropriate purpose/basis and clear notice |
| **Conditionally required** | Needed only if user chooses a delivery method or a specific circumstance arises | Shipping address if selecting printed ticket | Ask only when delivery is chosen; never require for e-tickets |
| **Optional for separate purpose** | Can skip while still using the core service | Phone number for optional SMS reminders; promo newsletter | Never turn refusal into an error on the core flow |
| **Internally generated/derived** | System creates it instead of asking the user to type | `registration_id`, `created_at`, transaction state | Assess personal data and purpose even if absent from form |
| **Needs justification review** | Someone proposed making it required without evidence | Date of birth for "customer analytics" | Do not collect by default; require owner clarification |
| **Unnecessary/out of scope** | Lacks valid purpose or current approach does not need it | Continuous GPS for e-tickets | Remove from form, API, SDK, and persistence |

A field can change categories **by circumstance**. A shipping address may be mandatory for physical ticket delivery yet optional/uncollected for e-ticket recipients. A phone number may be needed for one specific contact method yet not automatically needed for everyone.

### 2.1. "Optional" Must Be Genuinely Optional

If a form says `(optional)` while the server rejects empty submissions, that is a **design contradiction**.

If a user declines providing a phone number for SMS reminders and the system blocks them from registering for an e-ticket, verify whether refusing the core service has a valid reason; never call a field "optional" on the UI alone.

If a service has **multiple equivalent channels**, check whether "at least one contact channel" can be required instead of forcing both email and phone.

## 3. Distinguishing Four Commonly Conflated Meanings of "Required"

| Term | What Is Actually Required? | Who Must Justify It? |
| --- | --- | --- |
| **Business-required** | Field needed to fulfill a specific purpose/business task | Product/Processing Owner and Data Owner |
| **Legally-required** | An applicable statutory rule or legal procedure genuinely requires collecting/recording the field or info group | Legal/Privacy/Records checking law, context, timing |
| **Technically-required** | A current API, library, database schema, or algorithm fails if absent | Engineering explains design; must not blindly turn into a user requirement |
| **Conditionally-required** | Field needed only on one branch or when an actual choice applies | Product, Data Owner, Privacy, and Engineering jointly define condition |

**`@NotNull` or `NOT NULL` cannot serve as legal proof.** DB constraints typically reflect **how data is modeled**, not what should be collected from users.

Conversely, an actual legal obligation may require storing info even if the UI does not directly ask for that field. Distinguish **subject-entered info**, data from trusted sources, and data generated during the transaction.

### 3.1. "Legally Required" Conditions Must Be Specific

A requirement may have a basis in finance, healthcare, employment, transaction records, age verification, or identity verification. Still, saying "the law requires it" is not enough.

Before marking a field legally mandatory, document:

1. **Applicable regulation/condition** and verified effective date.
2. **Activity type**: who must collect it, under what circumstances?
3. **Exact data type**: is full date of birth truly required, or just age-threshold confirmation?
4. **Scope and exceptions**: who is excluded? Are there alternative mechanisms?
5. **Lifecycle and recipients**: within what limits must the field be stored/shared?
6. **Owner and review record**: who verified it, and when is it re-assessed?

This lesson does not provide a list of legally mandatory fields across all countries/sectors, because obligations **depend on applicable law, industry, timing, and processing context**.

## 4. Seven-Step Process to Determine a Mandatory Field

### Step 1 — Write a Specific Purpose Before Picking Fields

Do not start from "what columns exist in the database." Describe an action:

> "Send an e-ticket to the registrant's chosen contact channel after registration completes."

Better:

- `deliver_e_ticket`
- `ship_physical_ticket`
- `optional_sms_reminder`
- `verify_age_threshold_when_required`

Worse:

- `improve_business`
- `collect_customer_data`
- `analytics_all`

Specific purposes make it possible to ask **whether dropping the field prevents completing the task**.

### Step 2 — Describe the Minimal Outcome

For e-tickets, outcomes might be:

- Attendee receives a valid ticket.
- Ability to look up registration status.
- Registration confirmation data is protected within scope.

That is the **desired outcome**, not a list of existing fields. Demands like "we must have home address so the CRM is complete" are usually **internal/technical preferences**, not user needs.

### Step 3 — Try Removing or Reducing Granularity

Ask each question:

- Without this field, at which step does the task fail?
- Can data the user **already provided for the right purpose** be reused instead of asking again?
- Can a **boolean/threshold indicator** replace details? E.g., `isAboveRequiredAge` instead of full DOB when appropriate.
- Can a **region code** replace exact address or precise GPS?
- Can users choose **one of several channels** instead of mandating two channels?
- Can an internal ID be generated instead of asking for a government ID number?
- Can aggregated reporting replace identifiable tables?
- Can collection happen only when the user **actually enables the feature**?

If a lower-data alternative still achieves the goal without unreasonable side effects, explain why it was not chosen before setting `required=true`.

### Step 4 — Check Legal and Privacy Conditions

Data Owner explains the business need. Privacy/Legal determines applicable processing conditions, including whether there is a need for:

- Transparent notice at the point of collection or elsewhere.
- Valid consent for a specific purpose.
- Special conditions for sensitive data, children, or regulated sectors.
- A privacy impact assessment when risk or law requires.
- Sharing, transfer, and retention controls.

**Never infer that a "mandatory field" is an independent processing basis.** Technical need also does not turn into a legal basis on its own.

### Step 5 — Define Exact User Groups and Activation Triggers

Example:

- E-ticket: do not require shipping address.
- Physical ticket: require appropriate delivery address.
- Non-SMS users: do not require phone number for SMS.
- Users in scenarios requiring age verification: require only the needed verification level and a reviewed method.
- Users with sufficient existing verification: do not force re-uploading ID documents without reason.

A field may be mandatory in **business branch A** and **not collected in branch B**.

### Step 6 — Design Collection Timing, Validation, Retention, and Sharing

Mandatory fields should appear **only when needed**; after collection, determine:

- How to validate on frontend and backend?
- Can alternative formats/addresses/contact types be accepted?
- Should raw input be stored or only the verification outcome?
- Who gets access and which systems/partners receive it?
- Retention duration and deletion or modification events?
- Any risk of duplicate copies in logs, queues, caches, or backups?

### Step 7 — Document Decisions and Re-Review After Changes

Each field should carry metadata: `purpose_id`, `requirement_type`, `condition`, `reason`, `alternatives_considered`, `owner`, `review_reference`, `retention`, `recipients`.

When new purposes arise, systems change, or vendors are added, **re-evaluate**. A field once needed for physical delivery does not automatically become mandatory for an online course.

## 5. Decision Flowchart for Each Field

```mermaid
flowchart TD
    START[Propose collecting field] --> PURPOSE{Purpose specific and has owner?}
    PURPOSE -->|No| REVIEW[Do not collect yet; clarify purpose]
    PURPOSE -->|Yes| LEGAL[Assess legal basis and statutory conditions]
    LEGAL --> NEED{Can purpose reasonably proceed without field?}
    NEED -->|Potentially unnecessary| DROP[Drop field or make optional for separate purpose]
    NEED -->|Genuinely needed| LESS{Is there a lower-data approach?}
    LESS -->|Yes| REDUCE[Reduce granularity or verify with minimal evidence]
    LESS -->|No| COND{Needed only in specific branches/scenarios?}
    REDUCE --> COND
    COND -->|Branch-specific| CONDITIONAL[Conditionally required at point of occurrence]
    COND -->|Everyone in that function| REQUIRED[Required for that specific function]
    DROP --> CHECK[Review notice, rights, and retention]
    CONDITIONAL --> CHECK
    REQUIRED --> CHECK
    CHECK --> DESIGN[UI + API + Storage + Access + Sharing]
    DESIGN --> TEST[Test omitting field, declining optionals, and data flow]
    TEST --> RECORD[Scoped approval and review triggers]
```

This flowchart is simply a **way to organize decisions**; it does not automatically determine legal conditions. For instance, a field might still need to be collected due to a sectoral regulation even if a technical workaround exists; that must be verified by the appropriate authority.

## 6. Case Study: Event Registration with E-Tickets and Physical Tickets

Assume a product supports two methods:

1. **E-ticket:** sent via email.
2. **Physical ticket:** shipped via courier.

Additionally, users can enable SMS reminders and subscribe to a marketing newsletter.

### 6.1. Minimal Requirement Matrix

| Field | E-Ticket | Physical Ticket | SMS Reminder | Newsletter | Explanation |
| --- | --- | --- | --- | --- | --- |
| `eventId` | Needed | Needed | Already from registration | Not necessarily | Selects event |
| `email` | Needed if ticket sent by email | Depends on designed confirmation method | Not required for SMS | Needed if email marketing chosen | Do not auto-reuse across purposes |
| `recipientName` | Only if name is truly required on ticket | Possibly needed for courier delivery | Not required for SMS | Not required | Must verify actual workflow |
| `postalAddress` | Do not collect | Conditional: only when courier delivery chosen | Irrelevant | Irrelevant | Needed for physical delivery |
| `phone` | Do not force | Only if carrier truly needs it and no lower-data option exists | Conditional if SMS enabled | Do not force | Never take phone because "vendor likes having it" |
| `dateOfBirth` | Do not force | Do not force | Do not force | Do not force | If real age condition exists, design separately |
| `idDocumentImage` | Do not force | Do not force | Do not force | Do not force | Consider only when actual obligation requires |
| `gpsHistory` | Unneeded | Continuous history unneeded | Unneeded | Unneeded | Do not equate shipping address with location tracking |
| `newsletterChoice` | Do not force to get ticket | Do not force to get ticket | Independent | Process only if basis/conditions met | Never default to consented |

This is a **hypothetical learning matrix**, not a claim that every event requires email or that no courier needs a phone number. Real needs must be verified with the selected service and applicable conditions.

### 6.2. "Not Provided" Is Not Necessarily an Error

If a user selects an e-ticket and does not enter an address, that is **valid behavior**.

If a user selects a physical ticket without entering a shipping address, the app can show a helpful error. Yet if venue pickup is supported, consider offering a **pickup option** instead of forcing an address for everyone.

### 6.3. Test Changing the Goal to See the Difference

If the organization discontinues physical tickets and sends only e-tickets, `postalAddress` loses its mandatory justification in the new flow. Do not keep `required=true` merely for legacy schema compatibility.

Conversely, if a new feature requires age verification, **the problem is proving the threshold**, not automatically deciding to store full dates of birth.

## 7. Auditable Purpose-to-Field Matrix

A governance table should link "required" decisions to "is it necessary and does it have a basis?".

| Metadata | Example | Meaning |
| --- | --- | --- |
| `field_id` | `postal_address` | Stable ID independent of UI label |
| `processing_activity_id` | `ship_physical_ticket` | Processing activity |
| `purpose_id` | `deliver_selected_physical_ticket` | Specific purpose |
| `requirement_type` | `CONDITIONAL` | Requirement group |
| `trigger` | `delivery_method = POSTAL` | Trigger condition |
| `necessity_reason` | Needs delivery destination for shipped order | Verifiable rationale |
| `alternative` | Venue pickup if supported | Alternative option |
| `lawful_basis_review_ref` | Review reference | Never invent basis from field name |
| `notice_ref` | Delivery notice | Transparency at point of collection |
| `data_owner` | Event Operations | Who justifies the need |
| `technical_custodian` | Event Platform | Who implements it |
| `recipient_scope` | Carrier assigned to that delivery | Who genuinely needs it |
| `retention_ref` | Approved schedule for orders | Duration and disposition condition |
| `review_trigger` | Change in delivery method, vendor, or field | When to re-review |

You do not strictly need 14 columns in one table, but you must have a **reliable place of traceability**. Without knowing who proposed a field and why, mandatory requirements risk becoming permanent habits.

### 7.1. Illustrative YAML Example

```yaml
field_policy_id: physical-ticket-address
processing_activity_id: ship_physical_ticket
field_id: postal_address
requirement_type: CONDITIONAL
trigger:
  delivery_method: POSTAL
necessity_reason: deliver_selected_physical_ticket
alternatives_considered:
  - pickup_at_venue_when_supported
  - electronic_ticket_when_appropriate
collection_point: after_user_selects_postal_delivery
data_owner: event-operations
privacy_owner: privacy-program
technical_custodian: event-platform
data_subject_groups:
  - event_attendees
recipient_scope: assigned_delivery_provider_only
lawful_basis_review_ref: PENDING_LEGAL_REVIEW
notice_ref: PENDING_PUBLISHED_NOTICE
retention_ref: PENDING_RETENTION_POLICY
approval_state: DRAFT
review_triggers:
  - new_delivery_method
  - carrier_change
  - new_data_field
  - legal_requirement_change
```

**This is an unapproved teaching structure.** `PENDING` and `DRAFT` values intentionally highlight parts needing review; never deploy to production and treat as having proven legal conditions or notices.

## 8. Contextually Required: A Field Has No Single Global State

Common form design:

```text
User
  ├── Selects e-ticket
  │     └── Request only info needed to send ticket
  ├── Selects physical delivery
  │     └── Request appropriate shipping info
  └── Enables SMS reminder
        └── Request SMS number, without forcing SMS on
```

### 8.1. Do Not Ask for Data Earlier Than Needed

A new-account signup screen should not ask for home address simply because one day the user **might** buy a physical ticket.

The right approach is **progressive collection**: collect when the user enters a journey with an actual need. The friction of asking later must be balanced against privacy; avoid dozens of pointless popups.

### 8.2. Separate Choosing a Feature from the Data the Feature Needs

A user may choose SMS reminders; then a phone number may be needed for **the selected SMS feature**. Yet that does not make receiving SMS **mandatory to attend the event**.

Model two distinct states:

- `smsReminderEnabled`: user wants to enable SMS reminders within appropriate scope and conditions.
- `smsPhone`: number used when sending SMS.

Do not require `smsPhone` when `smsReminderEnabled=false`. If one phone number serves multiple purposes, still **separate purposes** and corresponding processing conditions.

## 9. Form UX: "Mandatory" Must Be Clear Without Undue Pressure

A good form does not just validate—it **explains why** data is requested.

### 9.1. HTML Example for E-Tickets

```html
<form method="post" action="/event-registrations">
  <label for="email">
    Ticket delivery email <span aria-hidden="true">*</span>
  </label>
  <input id="email"
         name="email"
         type="email"
         autocomplete="email"
         aria-describedby="email-help"
         required>
  <p id="email-help">
    Used to send your e-ticket and information related to
    this registration. See the privacy notice.
  </p>

  <fieldset>
    <legend>Receive SMS reminders (optional)</legend>
    <label for="sms-enabled">
      <input id="sms-enabled" type="checkbox"
             name="smsReminderEnabled">
      I want to receive SMS reminders.
    </label>
    <!-- Show phone field only when this feature is selected.
         Backend must still check corresponding conditions. -->
  </fieldset>

  <button type="submit">Register</button>
</form>
```

Accessibility solutions must indicate mandatory fields **in text or attributes**, not solely by color/icon. Notices must match real data flows; displaying an explanation **does not create consent** if the activity requires valid consent.

### 9.2. Errors Should Describe Corrective Action

**Poor:** "Bad request. Field missing."

**Better:** "You selected physical ticket delivery. Please enter a shipping address or switch to an e-ticket if preferred."

**Poor:** "Phone number is required" when the SMS checkbox is unchecked.

**Better:** "Phone number is only needed when you turn on SMS reminders."

Avoid error responses containing **full request JSON, personal documents, or tokens** in UI, logs, and APM. Tell users how to fix the issue without leaking entered data.

### 9.3. Avoid Dark Patterns

| Design Pattern | Risk | Fix |
| --- | --- | --- |
| Pre-checking marketing opt-in box | Infers consent from default | Leave unchecked for activities needing active choice |
| Forcing phone number for non-SMS service | Over-collection | Drop or request only when SMS selected |
| Single checkbox "agree to all terms and all ads" | Bundles disparate purposes | Separate service terms acceptance and marketing choice where applicable |
| Hiding continue button unless optional data entered | Turns optional into mandatory | Allow completing core function when eligible |
| Labeling `optional` while backend enforces `NOT NULL` | Misleading UX and excess collection | Fix schema/validation contextually |
| Requiring ID photo "for security" without assessment | Increases sensitive data and risk | Evaluate proportionate minimal verification |

## 10. Empty, Null, False, and Not-Provided Mean Different Things

A common design flaw is collapsing every "no value" case into one state.

| Value | Possible Meaning | Attention Needed |
| --- | --- | --- |
| Property absent in JSON | Client did not send field | Do not infer active consent or refusal |
| `null` | No value yet or actively cleared depending on API | Define clear API contract |
| `""` | Empty string | May be invalid for a required field |
| `"   "` | Whitespace-only string | `@NotNull` may still pass; consider `@NotBlank` |
| `false` | Can be an explicit opt-out choice, distinct from `null` | Never treat `false` as missing arbitrarily |
| `0` | Valid numeric value in many domains | Never use truthy/falsy checks instead of business rules |
| `[]` | Empty list | Not necessarily missing; examine purpose |
| `NOT_ASKED` | Choice not yet collected | Never infer as `GRANTED` |
| `WITHDRAWN` | Previously withdrawn choice | Must halt corresponding behavior where applicable |

For consent, `NOT_ASKED` and `DENIED` might both keep an optional flow off, yet **their evidence and meaning differ**. For shipping address, `null` may be valid when `deliveryMethod=DIGITAL`.

### 10.1. A Single Schema for Every Branch Is Often the Root Cause

When a DB has:

```sql
postal_address TEXT NOT NULL
```

...yet the product supports e-tickets with no address, developers may force users to type `"N/A"`, `"-"`, or a fake address. This is a **broken data model**, causing poor data quality and over-collection.

Solutions include branching by delivery type, a separate delivery-address table, or conditional constraints.

## 11. Multi-Layer Validation: Frontend, Backend, Database, and Integrations

**HTML `required` only aids UX; it is not a security or privacy barrier.** Clients can craft raw requests. Each layer has its own duty:

| Layer | Responsibility | What Must Not Be Inferred |
| --- | --- | --- |
| **Frontend** | Show right fields for context, help text, and readable errors | Does not prove client cannot send other fields |
| **API/Backend** | Validate business rules, auth, ownership, purpose, reject excess fields when appropriate | Valid DTO does not create a legal basis |
| **Database** | Ensure data integrity, conditional state constraints | `NOT NULL` does not prove a field is mandatory for everyone |
| **Service-to-service** | Per-consumer data contract, field allowlist, recipient scope | HTTP success does not prove sharing is valid |
| **Worker/Queue** | Read minimal needed data, re-check active permission/choice at execution time when needed | Old jobs are not automatically permitted after conditions change |
| **QA/Monitoring** | Verify users omitting optionals still finish valid branches, detect excess data flows | Do not test only "all inputs filled" |

### 11.1. Checking Both Missing Fields and Excess Fields

For **minimal collection**, there are two error types:

1. **Missing genuinely needed data:** request cannot complete; report accurately.
2. **Excess out-of-purpose data:** if the server accepts and silently stores, logs, or shares it, privacy risk arises even without a request error.

A safe design may **reject data outside the API contract** rather than quietly storing it in the database. With evolving schemas, define behavior for new fields; never log raw payloads inside error responses.

## 12. Java 17/Spring Boot: DTOs for Conditionally Required Fields

This example supports **two ticket methods**. For simplicity, email is assumed necessary for account and confirmation info in both branches of the illustrative product. In products with alternative confirmation channels, re-evaluate rather than forcing email in every case.

### 12.1. Enum and Request DTO

```java
public enum DeliveryMethod {
    DIGITAL,
    POSTAL
}
```

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateRegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    @NotNull DeliveryMethod deliveryMethod,
    String recipientName,
    String postalAddress
) {}
```

Here:

- `eventId` and `email` are required within this **illustrative API context**.
- `deliveryMethod` is needed to determine the branch.
- `recipientName` and `postalAddress` **do not carry global `@NotBlank`** because e-tickets do not need physical shipping.
- Validation for `POSTAL` must run **conditionally**.

This is sample code, not a conclusion that every event needs full names. If the actual carrier operates differently or users select venue pickup, add the proper branch instead of fabricating data.

### 12.2. Conditional Rules

```java
public final class RegistrationFieldRules {

    public void validate(CreateRegistrationRequest request) {
        if (request.deliveryMethod() == null) {
            throw new IllegalArgumentException(
                "Delivery method is required");
        }

        if (request.deliveryMethod() == DeliveryMethod.POSTAL) {
            requireNonBlank(request.recipientName(),
                "Recipient name required for postal delivery");
            requireNonBlank(request.postalAddress(),
                "Postal address required for postal delivery");
        }

        if (request.deliveryMethod() == DeliveryMethod.DIGITAL) {
            // Reject unneeded fields to avoid accidental extra storage/logging.
            if (hasText(request.postalAddress())
                    || hasText(request.recipientName())) {
                throw new IllegalArgumentException(
                    "Postal delivery fields must not be supplied");
            }
        }
    }

    private static void requireNonBlank(
            String value, String message) {
        if (!hasText(value)) {
            throw new IllegalArgumentException(message);
        }
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

**Design note:** Branch validation is not legal justification; it **enforces approved business requirements**. If the product later allows display names on e-tickets, that logic needs a newly assessed purpose before updating—never collect info just because the field exists.

In production, translate errors into appropriate **structured validation errors**, avoid exposing raw exception messages, check whitespace strings, and normalize addresses/formats per actual need. Never log the full request on validation failure.

### 12.3. Service Stores Only Branch-Needed Fields

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EventRegistrationService {

    private final RegistrationFieldRules fieldRules;
    private final RegistrationRepository repository;

    public EventRegistrationService(
            RegistrationFieldRules fieldRules,
            RegistrationRepository repository) {
        this.fieldRules = fieldRules;
        this.repository = repository;
    }

    @Transactional
    public UUID register(
            UUID authenticatedSubjectId,
            CreateRegistrationRequest request) {

        fieldRules.validate(request);

        // Must verify event is open, registration eligibility,
        // and business conditions before writing.
        if (request.deliveryMethod() == DeliveryMethod.DIGITAL) {
            return repository.createDigital(
                authenticatedSubjectId,
                request.eventId(),
                request.email());
        }

        return repository.createPostal(
            authenticatedSubjectId,
            request.eventId(),
            request.email(),
            request.recipientName(),
            request.postalAddress());
    }
}
```

`RegistrationRepository` is an undefined hypothetical application interface. The example omits payment, duplicate registration handling, authz, anti-abuse, sharing policies, or retention. Production implementations must:

- Obtain `authenticatedSubjectId` from an authenticated source, never trusting an arbitrary client-supplied ID.
- Never reuse request DTOs as DB entities or outbound vendor payloads.
- Maintain separate field allowlists for email senders and delivery carriers.
- Ensure proper transactions/idempotency, especially when calling external systems.
- Never assume the address field may be used for analytics or ads.
- Configure separate retention for delivery data vs. transaction records.

### 12.4. Controller Enabling Bean Validation

```java
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/registrations")
public class EventRegistrationController {
    private final EventRegistrationService service;

    public EventRegistrationController(
            EventRegistrationService service) {
        this.service = service;
    }

    @PostMapping
    public UUID register(
            @Valid @RequestBody CreateRegistrationRequest request,
            @CurrentSubject AuthenticatedSubject subject) {
        return service.register(subject.id(), request);
    }
}
```

`@CurrentSubject` and `AuthenticatedSubject` are hypothetical system types/annotations. `@Valid` checks declared constraints when validation infrastructure is active, yet **does not automatically understand cross-field conditions**; hence the service calls `fieldRules.validate()`.

Alternative designs include class-level custom constraints, validation groups, or separate DTOs per delivery type; pick whichever is clearest, most testable, and creates no unneeded mandatory fields.

## 13. PostgreSQL: Constraints by Delivery Method

Example table recording transaction branches without forcing an address for e-tickets:

```sql
CREATE TABLE event_registration (
    registration_id UUID PRIMARY KEY,
    subject_id UUID NOT NULL,
    event_id TEXT NOT NULL,
    confirmation_email TEXT NOT NULL,
    delivery_method TEXT NOT NULL
        CHECK (delivery_method IN ('DIGITAL', 'POSTAL')),
    recipient_name TEXT,
    postal_address TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (
        (
            delivery_method = 'DIGITAL'
            AND recipient_name IS NULL
            AND postal_address IS NULL
        )
        OR
        (
            delivery_method = 'POSTAL'
            AND recipient_name IS NOT NULL
            AND LENGTH(TRIM(recipient_name)) > 0
            AND postal_address IS NOT NULL
            AND LENGTH(TRIM(postal_address)) > 0
        )
    )
);
```

The constraint expresses the **sample context**: e-tickets store no shipping data; physical tickets need valid recipient name and shipping address. If the product adds venue pickup, pickup codes, or multiple contact channels, update the schema and rules per the new decision.

**Limitations to understand:**

- `confirmation_email TEXT NOT NULL` still accepts whitespace-only strings unless validated elsewhere; backend must check.
- Check constraints enforce structural integrity; they **cannot verify whether an address is accurate, purpose is lawful, or the user was notified**.
- Never slap `NOT NULL` onto fields used by only one branch.
- Personal data in indexes, backups, and DB logs still requires lifecycle and access controls.
- Using a separate `postal_delivery` table can reduce the chance of shipping fields being accessed by e-ticket-only flows.

### 13.1. Database `NOT NULL` Must Not Substitute for Policy

Suppose a legacy schema required `phone NOT NULL` because the system confirmed orders by phone call. When the product switches to email confirmation, keeping the constraint and still asking for a phone number just "to avoid altering the database" is **design debt causing over-collection**.

Run a controlled migration: update API/validation, audit legacy data, review permissions, retention schedules, and consumers depending on the field.

## 14. Testing Mandatory, Optional, and Excess Fields

### 14.1. JUnit for Conditional Fields

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RegistrationFieldRulesTest {

    private final RegistrationFieldRules rules =
        new RegistrationFieldRules();

    @Test
    void digitalTicketWorksWithoutPostalData() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.DIGITAL, null, null);

        assertDoesNotThrow(() -> rules.validate(request));
    }

    @Test
    void postalDeliveryRequiresPostalAddress() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.POSTAL, "Recipient", null);

        assertThrows(IllegalArgumentException.class,
            () -> rules.validate(request));
    }

    @Test
    void digitalTicketRejectsUnnecessaryAddress() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.DIGITAL,
            null, "Unneeded address");

        assertThrows(IllegalArgumentException.class,
            () -> rules.validate(request));
    }

    @Test
    void postalDeliveryRequiresNonBlankRecipient() {
        var request = new CreateRegistrationRequest(
            "event-1", "attendee@example.test",
            DeliveryMethod.POSTAL, "   ", "Delivery address");

        assertThrows(IllegalArgumentException.class,
            () -> rules.validate(request));
    }
}
```

Unit tests only check code rules. Full verification requires combining Bean Validation, HTTP endpoints, authentication, DB constraints, serialization, vendor field allowlists, and UI.

### 14.2. Journey-Based Test Matrix

| Scenario | Expectation |
| --- | --- |
| E-ticket, no address | Succeeds if business conditions met |
| E-ticket, request includes address | Not saved/sent to carrier; excess field handled per API contract |
| Physical ticket, missing address | Understandable error; no faulty shipping order created |
| Physical ticket, whitespace only | Rejected |
| User declines SMS | Phone number not required for SMS |
| User does not subscribe to newsletter | No consent granted or newsletters sent |
| Client injects `dateOfBirth` | Out-of-DTO field never enters persistence/logs |
| User A modifies B's `registrationId` | Cannot create/view B's data |
| New courier asks for extra field | Do not auto-open field; trigger review |
| Entity schema gains `medicalNote` | API responses/vendor payloads do not auto-expose new field |
| Consent service errors out | Do not fail-open secondary consent-dependent purposes |
| User withdraws SMS/marketing | Background tasks do not use stale preferences out of scope |
| Delete shipping data when no longer needed | Jobs/partners process per approved policy |
| Backup restore | Does not restore deleted/restricted data into active out-of-scope flows |

### 14.3. Do Not Turn Minimal Tests into Over-Restrictive Tests

If policy allows two alternative contact channels, a test accepting only email inadvertently **turns a technical choice into an email-entry requirement**. Tests must reflect approved decisions, not invent new mandates.

## 15. "Mandatory" Fields Do Not Necessarily Need User Input

Some info is required for a transaction yet **should not be typed by users**:

- `createdAt`: system-generated.
- `registrationId`: system-assigned ID.
- `authenticatedSubjectId`: taken from verified session/token.
- `serverCalculatedPrice`: server-computed from trusted transaction rules.
- `isAdultForRestrictedService`: verifiable via suitable mechanisms without necessarily storing birth date.
- `assignedDeliveryProviderId`: backend-chosen per shipping route.
- `transactionStatus`: recorded by system workflow.

These fields can still be personal data or linkable to individuals and require **purpose, access limits, retention, and rights**. Needing them internally does not justify adding form inputs for users.

### 15.1. Do Not Trust Security Fields from the Client

Never allow clients to pass `subjectId` to claim someone else's ticket or `isVerified=true` instead of genuine verification. This is both a security and a privacy issue.

A flow relying on `customerId` from a URL without ownership checks can expose or modify another person's data even if the form has just one mandatory field.

## 16. Choosing Less Intrusive Alternatives

When a team claims "field X is mandatory," test if the **outcome** can be achieved another way.

| Goal | Common Broad-Collection Approach | Potentially Lower-Data Option |
| --- | --- | --- |
| Age verification | Full date of birth or ID photo for everyone | Validated threshold check, store minimal proof |
| Find nearest store | Continuous precise GPS and location history | Region code / user-selected area; one-time location if genuinely needed |
| Reminders | Both email and phone number for everyone | Single user-chosen channel |
| Registration count analytics | Export full registrant table | Aggregate counts by event/day |
| Prevent duplicate signups | Collect ID photos from everyone | Registration code/token or proportionate data-minimized check |
| Delivery support | Full account profile | Address/contact scoped strictly to active delivery |
| Content personalization | Log all clicks and long-term IDs | Local preferences, coarse segments, reduced-identifiability models |
| Average age reporting | Full DOB kept indefinitely | Age bands at appropriate granularity when sufficient |

**Not every data-reduction method fits every obligation.** For instance, in a sector legally requiring full identity verification, asking "are you old enough?" may be insufficient. Decisions require solid justification and matching verification.

### 16.1. Minimization Must Not Increase Discrimination

A verification flow accepting only SMS excludes users without phone numbers or with poor reception. If the goal can be met via alternative options, design suitable alternatives rather than making phone numbers globally mandatory.

Minimization must consider **service accessibility**, usability, and error recovery—not just fewer columns.

## 17. Sensitive Data and Children: Higher Caution

Health data, biometric data, children's data, or special categories under applicable law may require **additional processing conditions and risk controls**.

Examples:

- A learning app should not demand ID photos and health details from every learner just to save progress.
- A health app may genuinely need certain medical data for care, yet must not send it to an ad SDK.
- Services for minors must address representative authority, clear language, and appropriate protections.
- Biometric recognition systems create unique risks; consider less intrusive alternatives and meet legal and technical requirements.

### 17.1. Additional Questions Before Marking Required

1. Is **exact identifying info** truly needed, or just a verification outcome?
2. Is there a less sensitive way to fulfill the purpose?
3. Do users have a genuine choice?
4. Could the data cause stigma, tracking, or safety risks if exposed?
5. Are there external recipients, subcontractors, or new processing regions?
6. Is a PIA/DPIA or equivalent assessment required by law/risk?
7. When the purpose ends, how will it be deleted or restricted?

There is no absolute rule that "sensitive data can never be collected." The focus is **collecting appropriately when needed while meeting conditions, limits, and safeguards**.

## 18. Privacy Notice and Consent Are Not the Same Thing

A form may need an email to deliver a ticket; a separate purpose may require **newsletter preference**. These are distinct:

- **Privacy notice:** explains what data is processed, why, recipients, retention/criteria, rights, and contacts per applicable obligations.
- **Consent/choice:** mechanism for users to indicate decisions for activities needing consent or choice under law.
- **Mandatory field:** prerequisite for a specific function/purpose; not itself a legal basis.
- **Terms of service acceptance:** pertains to conditions of service provision, not automatically equivalent to consent for ads or profiling.

### 18.1. Anti-Pattern: Making Ad Consent a Mandatory Field

```html
<!-- Design needing revision: forcing secondary-purpose consent. -->
<label>
  <input type="checkbox" name="marketingConsent" required>
  I agree to receive all advertisements in order to register for a ticket.
</label>
```

If receiving ads is an **independent purpose relying on consent**, forcing `true` to access an unrelated service raises voluntariness and legal validity concerns. Assess basis, scope, and choice mechanisms under law rather than relying on HTML `required` to imply validity.

Do not apply a blanket rule "every processing activity needs a consent checkbox." Some activities have independent bases; classify **each purpose** and verify actual conditions.

### 18.2. Do Not Turn "Read Privacy Notice" into Consent

Confirming one saw an information notice does not necessarily mean consenting to all processing. Recording notice versions aids transparency/evidence, yet **does not prove valid choice** where required elements are missing.

## 19. Hidden Mandatory Fields Outside the Form

Even when a form asks only for email, a product can still collect via:

- **Web SDKs:** device identifiers, URLs, click events, account attributes.
- **Mobile SDKs:** advertising ID, GPS, or device metadata.
- **Cookies/storage:** persistent or cross-session IDs.
- **Backend logs:** IP, request headers, body, or tokens.
- **APM/tracing:** URLs with personal info, stack traces with payloads.
- **Queues/DLQs:** event copies containing entire entities.
- **Fraud detection:** inferred features and device fingerprints.
- **Third-party enrichment:** extra info bought/received post-signup.
- **Uploaded files:** EXIF, metadata, unneeded file contents.
- **Backups/exports:** data copies outliving the business lifecycle.

**These also constitute collection or data generation/receipt requiring evaluation**, even without a visible `*` input box.

### 19.1. Example: Analytics SDK Cannot Declare Itself Essential

An SDK may declare certain fields "required by SDK." Yet if analytics is optional and the data is unneeded for the core function, **an SDK's requirement does not make those fields mandatory for the user**.

Replacing the SDK, reducing events, disabling identifiers, or dropping the optional feature may be better than forcing data collection.

### 19.2. Automatic Logging Also Needs Minimization

```java
// Avoid when request contains personal data:
log.info("registration={}", request);

// Prefer approved metadata:
log.info("registrationResult={} correlationRef={}",
         "CREATED", safeCorrelationReference);
```

`safeCorrelationReference` may still link to a person, so apply corresponding access and retention rules. On validation failures, avoid logging **full request bodies containing emails/addresses/documents** to debug.

## 20. Indirect Collection and Inferred Data

A field may not be "asked of the user" yet still be obtained from another source or inferred.

Examples:

- Enrichment API adds company, title, and region.
- CRM merges phone numbers from partner records.
- Analytics model computes `dropoutRiskScore` from study progress.
- Device generates fingerprints hidden from forms.
- Fraud scoring system assigns labels from login activity.

Determine:

1. Does the source have authority to provide it and for what intended purpose?
2. Under what conditions does the organization receive and combine it?
3. Is **all the data** needed, or just a limited confirmation?
4. Is linkability/re-identification or inference of sensitive attributes possible?
5. How must users be informed under applicable law?
6. How to fix wrong data, fulfill rights, and delete when no longer needed?

"No `required` box" **does not mean no personal data is collected**.

## 21. Security and Access Rights Tailored to Each Consumer

When defining mandatory fields, ask: **Mandatory for whom?** A field needed in the delivery service is not needed on the check-in staff interface.

| Consumer | Data Actually Needed (Example) | Should Not Have by Default |
| --- | --- | --- |
| Attendee checking ticket status | Registration ID, event, status | Shipping address when viewing e-ticket |
| Check-in staff | Ticket code, confirmation status | Email, address, DOB when unneeded |
| Ticket email sender | Email and ticket content/code | Payment info, phone number, GPS |
| Assigned courier | Delivery info for that specific order | Roster of all attendees |
| Reporting team | Daily/event registration counts | Individual identifiable records if totals suffice |
| Security Operations | Minimal metadata for incident detection | All support ticket text unless tasked |
| External AI tool | Strictly data within approved purpose | Full production DB just because API supports import |

Data minimization **does not stop at entry**. Every query, API response, log, report table, and partner transfer must be evaluated for specific need.

### 21.1. Purpose-Specific DTOs

An internal entity may hold fields for multiple purposes. Never serialize the entire entity outward:

```java
public record TicketSummaryResponse(
    String ticketReference,
    String eventTitle,
    String status
) {}

public record PostalShipmentPayload(
    String ticketReference,
    String recipientName,
    String postalAddress
) {}
```

Payloads are examples; whether the courier needs a contact number or other info must be verified. Each DTO also needs object-level authorization, checking assigned orders and limiting records.

## 22. Retention: Mandatory at Collection Does Not Mean Keep Forever

Some fields are needed while performing a task yet **may become unnecessary afterward**.

For instance, `postalAddress` is used to deliver a physical ticket. Once delivery completes and related obligations settle, determine which data retains a valid purpose or retention obligation, which must be deleted/restricted, and which copies remain.

| Data Type | When Needed | When Task Ends |
| --- | --- | --- |
| Ticket delivery email | During delivery and related support | Review ongoing purpose and retention obligations |
| Ticket shipping address | During physical delivery and delivery issue handling | Delete/reduce per retention policy and verified obligations |
| Optional SMS phone number | While SMS reminder feature is active | Stop when condition ends and handle related records |
| Registration ID | Track transaction and rights | Store per appropriate purpose/retention |
| Access logs | Security/operations within needed scope | Delete/reduce per separate log retention schedule |
| Evidence of consent or withdrawal | Prove state and ensure compliant behavior | Manage per obligation/evidence and minimization |
| Statutory retention records | Within verified requirement scope | Never delete against obligations, yet do not extend retention to unrelated data |

**Do not invent retention day counts** without reviewing applicable law and business needs. Retention should have criteria, owners, enforcement mechanisms, and review triggers.

### 22.1. Legal Holds and Backups

If data falls under a valid legal hold, preserve **only the exact scope** needed; do not freeze entire user profiles just because one transaction document is relevant.

Backups have separate lifecycles, yet should not become a default excuse that "deletion is impossible." Maintain copy controls and **re-apply deletion/restriction decisions after restore** before data re-enters active flows.

## 23. Subject Rights and Modifying Formerly Mandatory Fields

A field once mandatory can be wrong, change, or become obsolete. Data use policies and systems must support:

- **Access/information:** individuals know data types, purposes, recipients, and statutory rights.
- **Rectification:** updating addresses or inaccurate data within appropriate scope, including active recipients when needed.
- **Erasure:** distinguishing expired-purpose fields from obliged records and reviewed exceptions.
- **Consent withdrawal:** halting future consent-based activities without conflating them with independent-basis activities.
- **Objection/restriction:** determining which purposes must pause/restrict under applicable rights.
- **Data portability:** providing only eligible categories and scope, never dumping internal-only columns.
- **Automated decision explanations:** check legal conditions when data is used for inference or decisions.

**Never reject every erasure request saying "this field is mandatory."** Being mandatory at delivery does not grant permanent retention of addresses. What matters is **whether a valid purpose and condition still exist at the time of the request**.

## 24. RACI: Who Confirms Necessity, Who Implements?

| Task | Product/Processing Owner | Data Owner | Privacy Owner | Legal/Records by Role | Engineering | QA/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Define function & needed outcome | **A/R** | C | C | C | C | I |
| Propose fields & alternatives | R | **A/R** | C | C | C | I |
| Review legal basis/special data | C | C | R coordination | **C/specialist** per authority | I | C |
| Assess minimization, privacy by default | C | R | **A/R** review process | C | R | C |
| Design required/optional rules | R | **A** on need | C | C if needed | **R** technical | C |
| Point-of-collection notice | R actual behavior | C | **A/R** privacy review | C | R implementation | R testing |
| API/DB validation & authz | C | C | C | I | **A/R** | R testing |
| Assess recipient sharing | R business | **A/R** field | R/C privacy | C when needed | R contract | C |
| Retention and disposition | C | **A** on need | C rights | C obligations/exceptions | **R** jobs & backups | R verification |
| Field change review | **A** business release | R | R review | C when needed | R | R testing |

**This RACI is illustrative, not a universal legal authority chart.** Organizations must define final approval authority, controller/processor responsibilities under law, DPO functions where applicable, and conflict-of-interest safeguards. Never let the party wanting to collect data unilaterally declare it "mandatory" without independent review.

### 24.1. Justifying a "Required" Proposal

A field change request form may require:

- Business purpose and target audience.
- Which business step fails without the field.
- Alternatives considered.
- Data category/sensitivity and impact if exposed/misused.
- Reviewed legal conditions or pending verification status.
- Recipients, access rights, and retention.
- Owner, reviewer, version, and effective date.
- Test plan for omitted-field branches.

If the proposer cannot point to **which business step fails** without the field, reconsider rather than defaulting to required.

## 25. PIA/DPIA: When Can Requiring a Field Become High-Risk?

Adding a seemingly small field can have major impact if it involves sensitive data, persistent identifiers, continuous location, or info enabling inferences about a vulnerable group.

Screening questions:

1. Can the field identify or link records to one person?
2. Is it special-category info under the applicable legal framework?
3. Are minors or vulnerable groups involved?
4. Is the field needed for the chosen function or just data enrichment?
5. Can a verification outcome or reduced granularity replace it?
6. How many people are affected, how often collected, and how long stored?
7. Is it shared with new recipients or transferred cross-border?
8. Are there tracking, profiling, discrimination, or safety risks?
9. Are users informed and given real choices per rules?
10. If errors occur, can users rectify/erase and do copies update?
11. Which controls have evidence and what residual risk remains?
12. Do legal conditions make a PIA/DPIA or equivalent mandatory?

Not every required field triggers a DPIA. Conversely, **Product marking a field required never exempts it from assessment** when statutory/risk thresholds apply.

## 26. Metrics to Detect Over-Collection

| Metric | What You Want to Know | Limitation |
| --- | --- | --- |
| % of fields with purpose/owner/necessity reason | Does the field have a concrete rationale? | Metadata alone does not prove genuine need |
| Count of required fields lacking review | Governance gap | Must inspect risk level and live status |
| Form drop-off rate at a mandatory field | Does the field create friction? | Could reflect UX/validation issues, not only privacy |
| % of non-feature users still asked for field | Does conditional requirement work? | Must reconcile UI and API |
| Count of excess fields in payloads or logs | Out-of-contract collection? | Tests might miss SDKs and vendors |
| Count of fields replaced by lower-detail data | Minimization effectiveness | Must verify core goal still achieved |
| % of APIs with accurate DTO/allowlists | Prevents uncontrolled expansion | DTOs do not replace object authorization |
| Rejected requests due to missing optional data | Detects UI/backend mismatch | Must inspect branches and conditions |
| Fields missing retention/recipient mapping | Lifecycle risk | Mapping alone does not ensure deletion jobs run |
| Uninventoried SDKs/background data flows | Hidden collection | Must reconcile actual network traffic |
| % of DSARs unable to locate copies | Loss of rights execution | Requires inventory/log/vendor reviews |

**Do not minimize field count at all costs.** A system missing essential data breaks user service or misrecords transactions. Success means **collecting only needed data, accurately, within verified scope, and without undue intrusion**.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Database `NOT NULL` means form must ask" | Technical constraint turns into over-collection | Review business rules, schema, and conditional constraints |
| "Having `*` means it's lawful" | Confuses UI with processing basis | Assess purpose and legal conditions |
| "Marketing wants complete profiles" | Overly broad purpose and speculative collection | Field-to-purpose, drop/reduce alternatives |
| One form for all delivery modes | Forces address even for e-tickets | Progressive collection and dynamic validation |
| Frontend-only validation | API accepts excess, invalid, or spoofed payloads | Backend, DB, and integration tests |
| Using only `@NotNull` for strings | Blank whitespace still passes | `@NotBlank` and conditional validation |
| Default `boolean` false to represent "declined" | Loses distinction between unasked and declined | Clear choice states and evidence |
| Making marketing checkbox `required` | Bundles secondary purpose into service gate | Separate journeys and lawful choice mechanisms |
| Asking for ID photo "to be safe" | Collects unneeded sensitive data | Reviewed minimal verification mechanism |
| Collecting precise GPS for regional search | Excessive tracking | Area codes or on-demand location when needed |
| New entity fields auto-exposed in APIs | Leaks data beyond consumer scope | DTO allowlists, exact-field tests |
| SDK collects data outside the form | Hidden data/recipient flows | Network inspection and SDK gates |
| Pulling all enrichment vendor fields | Uncontrolled source and purpose expansion | Evaluate source, purpose, and minimization |
| Treating hashed email as anonymous | Remains re-identifiable | Assess linkability; never auto-exempt from privacy review |
| Keeping required fields forever | Accumulates data and copies | Purpose-bound retention and disposition |
| "Needed for delivery" so used for ads | Purpose creep | Separate purposes and processing bases |
| Inaccurate data hard to fix because required | Harms rights and data quality | Correction workflow, provenance |
| Demanding excessive verification info from DSAR requesters | Creates extra risk in rights process | Proportionate verification and separate retention |
| Ignoring children/special data categories | Underestimates risk | Privacy/Legal and PIA/DPIA when needed |
| Skipping field review when changing vendors | Vendor asks for extra data "for convenience" | Contract/field review and tests |
| Changing product while keeping legacy required schema | Prolonged over-collection | Release triggers and policy migrations |

## 28. Applied Exercises

### Exercise 1 — Event Registration Form

**Context:** An e-ticket form requires email, phone number, date of birth, address, and company name. The product only sends tickets and check-in codes via email.

**Task:** Classify each field as required/conditional/optional/unnecessary; propose UI and user explanations.

*Hint:* Start from ticket delivery outcome; email may be needed for the chosen method, while other fields need independent justification. Never assume full name or phone number is automatically mandatory.

### Exercise 2 — Conditional Delivery

**Context:** Users select `DIGITAL` or `POSTAL`. Backend uses `postalAddress NOT NULL` on all rows.

**Task:** Redesign conditional data/validation, test at least four scenarios, and explain how to avoid storing `"N/A"`.

*Hint:* Conditional DTO, DB check per delivery method, do not prompt address for DIGITAL, consider venue pickup.

### Exercise 3 — "Law Requires It"

**Context:** A team wants to collect ID photos from every attendee, claiming "for legal compliance" without citation.

**Task:** List documents, questions, and accountabilities before marking the field required; propose a lower-data option if conditions permit.

*Hint:* Verify regulation, subjects, purpose, needed fields, special conditions, retention, sensitive data handling, and approver.

### Exercise 4 — Alternative Confirmation Channel

**Context:** Users may only have an email or a phone number, yet the form requires both for confirmation.

**Task:** Propose an "at least one valid channel" rule and explain trade-offs across accessibility, security, privacy, and anti-abuse.

*Hint:* Select one channel fulfilling the function, store chosen contact method, never auto-use another channel for marketing.

### Exercise 5 — Hidden GPS Collection via SDK

**Context:** The form does not ask for location, yet a new SDK reads GPS and `deviceId` on every app launch to measure "engagement."

**Task:** Explain why this is still data collection, which purposes/conditions need review, reduction measures, and network testing.

*Hint:* Do not treat "SDK needs it" as "user must provide it"; evaluate approximate location, non-identifying events, and proper gating.

### Exercise 6 — Adding AI Recommendations

**Context:** The AI team wants to make birth date, income, and health history mandatory to recommend learning content, even though goals and progress already suffice.

**Task:** Build a purpose-to-field map and PIA/DPIA screening; specify which data must be excluded or specially reviewed.

*Hint:* Progress/interest alternatives, profiling harms, legal conditions, vulnerable groups, retention, and vendors.

### Exercise 7 — Vendor Changes Data Contract

**Context:** A new courier asks for marketing emails, all historical addresses, and date of birth alongside the current order's delivery address.

**Task:** Distinguish fields needed for delivery, fields prohibited from auto-sending, and the workflow to update sharing register/notice/contract.

*Hint:* Data Owner justifies each field, Privacy/Legal reviews purpose/basis, Engineering implements DTO allowlists and per-order authz.

### Exercise 8 — Erasure Request for Formerly Mandatory Data

**Context:** A user requests deletion of their shipping address after order completion. Some transaction records may carry retention obligations, while CRM also keeps the address to predict purchases.

**Task:** Separate each purpose and field, state who decides retention, and explain how to respond truthfully.

*Hint:* Being mandatory at delivery confers no perpetual right to keep data for analytics; review specific exceptions, copies, providers, and timelines.

### Exercise 9 — Schema and Backward Compatibility Testing

**Context:** A new version removes the phone requirement, yet the DB stays `NOT NULL`, ETL jobs assume non-null values, and legacy APIs force clients to send `"N/A"`.

**Task:** Design a migration plan, consumer adjustments, QA, monitoring, and safe rollback.

*Hint:* Update constraints sensibly, test all branches, publish deprecation notices, avoid storing dummy data just to dodge fixing downstream.

### Exercise 10 — Full Onboarding Screen Review

**Context:** A new learning app demands email, full name, gender, DOB, profile photo, class, location, and contacts immediately on launch. Users may include young learners.

**Task:** Redesign minimal onboarding, decide when each field should be asked, build a purpose matrix, assess risks, and write 5 acceptance criteria.

*Hint:* Collect only what is needed to start learning; profile and social features are separate branches; avoid auto-collecting location/contacts; assess minors and representative authority where applicable.

## 29. Checklist Before Marking a Field Mandatory

- [ ] Does the field have a **specific purpose**, not "for later use"?
- [ ] Is the business outcome that fails without the field clearly stated?
- [ ] Were **not collecting, reducing granularity, minimal verification, or alternative channels** evaluated?
- [ ] Is it accurately classified as required, conditional, optional, generated, review, or unnecessary?
- [ ] Are the subject scope and collection timing defined?
- [ ] If legal mandate is cited, have basis, conditions, subjects, and effective dates been reviewed?
- [ ] If sensitive or involving children, were extra conditions and risks evaluated?
- [ ] Does the field have an accountable Data Owner and processing owner?
- [ ] Were Privacy/Legal review, notice, and proper choice mechanisms completed when needed?
- [ ] Is secondary-purpose consent kept from being forced to complete an unrelated function?
- [ ] Does frontend display only branch-appropriate fields, with clear guidance and helpful errors?
- [ ] Does backend validate conditions, auth, and data contracts without trusting client-asserted fields?
- [ ] Does the DB avoid forcing dummy values like `"N/A"` or `"-"` to satisfy unreasonable `NOT NULL` rules?
- [ ] Does the schema allow fields unneeded in other branches to be **genuinely absent**?
- [ ] Do APIs, DTOs, GraphQL, and exports enforce per-consumer field allowlists?
- [ ] Are newly added entity fields prevented from auto-appearing in responses or outbound events?
- [ ] Have SDKs, logging, tracing, cookies, queues, and enrichment been inventoried?
- [ ] Does the field have defined recipient scope, access controls, retention, and deletion policies?
- [ ] Are correction/DSAR workflows and vendor coordination ready when needed?
- [ ] Do integration tests cover **omitting**, **providing only when needed**, **excess fields**, **branch switches**, and **vendor changes**?
- [ ] Are review triggers set for new features, purposes, laws, fields, SDKs, or destinations?
- [ ] Does decision documentation reflect **the real system**, not just form labels?

## 30. Summary

1. **Mandatory fields must be justified by purpose and context**, not by maximum-collection desires or pre-existing technical constraints.
2. **Required, conditionally required, optional, generated, and legally required differ.** A field needed for physical ticket delivery is not automatically needed for e-tickets.
3. **Minimization begins before the form:** ask whether the feature can work with fewer fields, less granularity, or an alternative channel.
4. **Distinguish input requirements from processing basis, notice, and consent.** Adding `*` or a checkbox does not legitimize a new purpose.
5. **Validation must be contextual across frontend, backend, database, and integrations**, checking excess fields as well as missing ones.
6. **A field mandatory at collection cannot be used and kept forever.** Limit purposes, actors, recipients, retention, and fulfill subject rights per applicable law.
7. **Hidden flows via SDKs, logs, queues, enrichment, and AI also require assessment**, even without a visible UI input.
8. **Rules only matter when verifiable** through a purpose-to-field matrix, owned decisions, journey tests, network inspection, and real data-flow reconciliation.

> **Core Design Review Question:** "If the user does not provide *this field*, which exact function or obligation fails, why is a lower-data alternative insufficient, who verified that condition, where and until when will the field be used—and what in code, APIs, databases, SDKs, and tests guarantees we **do not force collecting more than genuinely needed**?"
