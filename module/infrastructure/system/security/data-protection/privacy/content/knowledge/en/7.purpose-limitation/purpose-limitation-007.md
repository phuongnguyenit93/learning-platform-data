# Mapping purposes to data fields

> **Chapter:** Purpose Limitation  
> **Scope:** Establishing and maintaining the link between each personal data field and specific processing purposes across the entire data lifecycle. Integrates data minimization, Privacy by Design, transparent notice, sharing management, retention, deletion, subject rights, and privacy impact assessment.

## Learning objectives

After this lesson, learners can:

1. Distinguish **processing purpose**, **data field**, **processing activity**, **appropriate legal basis**, and **storage location**.
2. Build a **data field ↔ purpose** mapping table containing necessity rationale, source, accountable owner, recipients, retention limit, and controls.
3. Evaluate a field used for multiple purposes without assuming valid collection for purpose A permits use for every other purpose.
4. Design Java APIs and pipelines that accept, transmit, log, and output only data necessary for each operation.
5. Connect purpose–field mappings to notices, user choices, subject rights, retention/deletion mechanisms, and change management.
6. Recognize missing purposes, overly vague purposes, purpose shifts, and unrecorded inferred data.

## 1. A field may be reasonable in one flow yet unreasonable in another

Suppose a user registers to receive a webinar ticket. The system needs **email** to send the ticket and **event ID** to identify the session. Another team wants to collect date of birth, phone number, home address, and GPS location "to have data for later analytics."

If teams only ask "is this field personal data?", they miss the more critical question: **"Which concrete purpose requires this field, and why can the purpose not be achieved with less information?"**

Even the same `email` field can serve multiple activities:

- Sending e-tickets and schedule updates.
- Verifying a support request tied to the registration.
- Sending marketing newsletters specifically opted into by the user.
- Linking with third-party advertising behavioral profiles.

Four activities differ in purpose, legal basis, user expectations, duration, and recipients. **Having an email to send tickets does not automatically permit using that email for ad tracking.**

Purpose-to-field mapping is the method of explicitly documenting **which field is processed to serve which purpose, within what scope, by what mechanism, and under what conditions**, to avoid over-collection or using data beyond specified purposes.

## 2. Foundational concepts

| Concept | Practical meaning | Example |
| --- | --- | --- |
| **Processing purpose** | Concrete business outcome requiring data processing | Send event ticket to registered address |
| **Data field (field/attribute)** | Attribute collected, generated, or inferred about a person | `email`, `dateOfBirth`, `customerId`, `riskScore` |
| **Processing activity** | How data is collected, recorded, used, shared, linked, stored, and deleted | Receive email at API and send to mail provider |
| **Appropriate legal basis** | Legal reason or condition permitting processing under applicable rules | Processing needed for transaction, legal duty, consent when applicable |
| **Necessity** | Degree to which achieving the purpose with less data is impossible or unreasonable | Only email needed to send ticket, not birth date |
| **Purpose limitation** | Processing only per specified purposes and tightly governing reuse for other purposes | Transaction data does not automatically turn into an ad list |
| **Data lineage** | Data path and transformations across systems | `registration.email` → queue → mail provider |
| **Retention/disposition** | Expiry rules and data handling once no longer needed | Delete records after approved limit if no other obligation applies |

**Purpose** and **legal basis** must be documented separately. "Consent obtained" does not fully answer "what is data used for"; "serving customers" does not automatically create a valid basis. Depending on activity type and applicable rules, legal bases vary; do not assume every activity must or can rely on consent.

A clear purpose must be concrete enough to decide **which data is needed, who may process it, which actions are permitted, duration, and verification criteria**. Labels like "improve experience," "business operations," "AI," or "overall analytics" usually require further decomposition.

## 3. Purpose–field mapping is a conditional many-to-many relationship

One purpose often needs multiple fields; one field may also be needed for multiple purposes. However, each link must have its **own rationale and scope**.

```mermaid
flowchart LR
    P1[Purpose A: Send ticket] --> E[Email]
    P1 --> ID[Event ID]
    P2[Purpose B: Send newsletter] --> E
    P3[Purpose C: Ticket statistics] --> ID
    P3 --> COUNT[Aggregate count]
    P4[Purpose D: Optional SMS] --> PHONE[Phone number]
    SRC[Registrant] --> FORM[Form]
    FORM --> E
    FORM --> ID
    FORM -.->|Only when SMS chosen| PHONE
```

The diagram shows:

- `email` appears in two purposes, yet usage permissions **are not automatically identical**.
- `phone` is justified only when the user opts for SMS alerts (and related processing conditions are met).
- Statistics can use **aggregate counts**, without pulling all emails into the analytics warehouse.
- Each edge should carry info on **legal basis, recipients, retention limits, and accountable owners**, rather than merely marking "yes/no."

### 3.1. Do not confuse data usefulness with data necessity

A field may be *useful* to the business yet not *necessary* for the disclosed purpose.

For example, a phone number might help reach registrants faster, yet if the product promises email ticket delivery and has an email support channel, phone number may be optional or completely unnecessary. Evaluate less intrusive alternatives before marking "required."

### 3.2. Account for system-generated data as well

Many teams map only form fields while overlooking:

- `userId`, `deviceId`, cookie ID, IP address, and session IDs.
- Access logs and timestamps tied to users.
- Risk scores, user segments, predicted income brackets, inferred locations.
- Results joined across multiple services or third parties.
- Support record metadata and data inside queue messages.

Data without full names can still be personal data if linkable to a subject. **Hashing emails** or replacing names with UUIDs does not automatically create anonymous data.

## 4. Designing a mapping table sufficient for decision-making

For a mapping to have operational value, do not build a mere two-column `field` and `purpose` table. Each row should represent a **field–purpose–processing activity** relationship, or a field group sharing identical characteristics and controls.

### 4.1. Attributes to consider

| Information group | Suggested metadata fields | Verification questions |
| --- | --- | --- |
| Identification | `field_id`, `dataset_id`, `source` | Exactly where is the field located and what aliases/variants exist? |
| Purpose | `purpose_id`, `purpose_description` | Why is this field processed? |
| Role in purpose | `necessity`, `justification`, `alternative` | Mandatory, conditional, or mere convenience? Is a lower-data way possible? |
| Basis and notice | `processing_basis`, `notice_reference` | Which processing conditions and notices apply? |
| Operations | `permitted_operations` | Can it be collected, read, linked, exported, transferred, stored, or deleted? |
| Accessors/recipients | `authorized_roles`, `recipients` | Who truly needs this field in each activity? |
| Lifecycle | `retention_trigger`, `retention_rule`, `deletion_path` | When does retention start? Where is data deleted/minimized? |
| Accountability | `accountable_owner`, `custodian` | Who approves the purpose and who implements controls? |
| Risk | `sensitivity`, `pia_reference`, `review_status` | Can the field cause harm or sensitive linkage? |
| Change | `version`, `reviewed_at`, `change_ticket` | Does the mapping still match live code and actual systems? |

Include status values such as `DRAFT`, `UNDER_REVIEW`, `APPROVED`, `RETIRED`. A mapping record lacking a defined purpose or accountable owner **should not be treated as approved merely because a catalog row exists**.

### 4.2. Matrix applied to an event registration service

| Field | Ticket delivery | Optional SMS | Optional newsletter | Registration stats | Notes |
| --- | --- | --- | --- | --- | --- |
| `eventId` | Needed | Needed when notifying about event | Not necessarily | Usable for counting | Business field; can link individual with registration ID |
| `email` | Needed | Not needed if SMS-only channel | Needed if sending email newsletter | Not needed for counts | Each purpose has distinct usage conditions |
| `phone` | Not needed | Only when SMS chosen and valid under applicable basis | Not needed for email newsletter | Not needed | Do not require from people only getting email tickets |
| `registrationId` | Needed for reconciliation | May be needed internally | Not needed | Not needed if counting only | ID can link back to registrant |
| `dateOfBirth` | No rationale in example | Not needed | Not needed | Not needed | Drop from registration schema |
| `gpsLocation` | Not needed | Not needed | Not needed | Not needed | Do not collect or send to analytics |
| `newsletterChoice` | Not needed for tickets | Not needed | May be needed to manage choice | Not needed | Separate preference, notice, and evidence flows |
| Aggregate `ticketCount` | Not needed per ticket | Not needed | Not needed | Sufficient for reporting | Prefer aggregate data whenever possible |

"Needed" conclusions in the table apply only to the **assumed feature scope**; in a real system, teams must also determine applicable rules, true business needs, and exceptions.

### 4.3. Example of a complete mapping row

```yaml
mapping_id: event-email-to-ticket-delivery-v1
field_id: event_registration.email
purpose_id: deliver_event_ticket
purpose_description: Gửi vé điện tử và cập nhật thay đổi liên quan đăng ký
necessity: required_for_selected_service
justification: Người đăng ký lựa chọn nhận vé qua email
alternative_reviewed: Không lưu số điện thoại để gửi vé email
processing_basis: basis_assessed_by_privacy_and_legal
notice_reference: event-registration-notice-v1
permitted_operations:
  - collect
  - store_for_ticket_delivery
  - transmit_to_approved_email_provider
authorized_roles:
  - ticket-delivery-service
recipients:
  - approved-email-provider
retention_trigger: event_completed_at
retention_rule: policy_event_registration_current
deletion_path: event-registration-disposition
accountable_owner: event-operations
technical_custodian: backend-platform
review_status: APPROVED
policy_version: 1
```

All IDs and policy names are examples only. **`processing_basis` is a placeholder** that must be replaced by an actual conclusion from the authorized department; this record cannot be treated as confirming legal compliance.

## 5. Seven-step process to map purposes to data fields

### Step 1 — List concrete processing activities and purposes

Start with what the system performs, for example:

- `deliver_event_ticket`: send tickets and changes related to registration.
- `send_optional_sms`: send SMS when the user selects phone notifications.
- `send_newsletter`: send newsletters if appropriate basis/choices exist.
- `count_event_registrations`: tally registration counts by event.

For each purpose, describe **outputs**, affected groups, intended basis, conditions, and boundaries. Do not lump three distinct purposes into `improve_user_experience`.

### Step 2 — Discover existing fields

Cross-check **design and live operations**:

- API requests and responses, web/mobile forms.
- Database entities and migrations, caches, search indexes, analytics warehouses.
- Event schemas, queues, retries, dead-letter queues, and exported files.
- Access logs, tracing, exception reporting, monitoring/telemetry.
- Data at vendors, partners, and backups.
- Inferred attributes generated by jobs or analytics models.

Note: `String userId` can also be personal data; field type alone is insufficient to conclude otherwise. Examine linkability and context.

### Step 3 — Place each field next to actual purposes

For each link, require the owner to answer:

1. Without this field, can the purpose still be fulfilled?
2. Can less precise, less detailed, or aggregate information be used?
3. Should the user actively provide it only when using an optional feature?
4. Who is permitted to receive this field and when?
5. Which purpose-scoped use has been explained to the subject?
6. How long does the data need to exist and in which systems?

If necessity cannot be proven, mark **`UNJUSTIFIED` or `REMOVE_CANDIDATE`** for removal or review, rather than filling in a "generic" purpose.

### Step 4 — Classify relationships and decisions

Categories such as these can be used:

| Classification | Meaning | Action |
| --- | --- | --- |
| **Required** | Needed for specified purpose | Collect only sufficient fields; restrict recipients and retention |
| **Conditionally required** | Needed only if user picks a specific branch | Collect on demand; do not require from everyone |
| **Optional with reviewed purpose** | Secondary purpose reviewed; user has appropriate choice where applicable | Separate notice/basis and choice state |
| **Derived/aggregated alternative** | Raw data can be replaced with reduced-granularity data | Prefer aggregate metrics or appropriate transformation |
| **Not necessary** | Unneeded to achieve purpose | Do not collect, do not copy, or plan deletion |
| **Pending review** | Insufficient basis for evaluation | Do not open additional collection/sharing for new purpose |

Label names may vary by organization. What matters is **concrete decisions and accountable owners**, rather than merely saving checkboxes.

### Step 5 — Attach processing conditions, notices, and rights

Mappings must reference exact **legal bases, notice copy, and control mechanisms** per purpose. For instance, when sending newsletters relies on consent, consent and withdrawal must be managed within appropriate scope; transactional ticket delivery may have another basis depending on context.

Do not:

- Use a single "I agree to everything" checkbox to merge independent purposes if it fails applicable requirements.
- Treat entering an email in a transaction as agreeing to all analytics, marketing, or onward sharing.
- Infer that because a database already holds a field, every internal service has the right to use it.

### Step 6 — Link downstream flows and deletion schedules

Identify which **data flows** a `field` traverses: API → database → queue → mail sender → backup. Each recipient may process only within necessary bounds; copies in logs, caches, and analytics still require inventorying.

Retention rules should be described per **purpose and field set**. If email needs longer retention for a purpose with an independent obligation, do not automatically retain full GPS history, tokens, ad attributes, and support transcripts for that same duration.

### Step 7 — Confirm owners, review, and update upon change

Business owners confirm necessity; Privacy/Legal advises on basis and rights; engineering verifies APIs, stores, and data flows; Security evaluates related controls. Mappings are trustworthy only when reflecting **running code and actual transmitted data**, not merely initial design diagrams.

Events requiring re-review include: adding fields, changing purposes, adding consumers, adding SDKs, changing retention, adding inference features, adding partners, changing storage regions, or expanding subject groups.

## 6. Same field used for multiple purposes: per-activity controls

One email can appear in both transactions and marketing. This is not necessarily an issue if each activity is appropriately evaluated and controlled; problems happen when the system **does not know the boundary** between purposes.

| Aspect | Transactional ticket delivery | Optional marketing newsletter |
| --- | --- | --- |
| Purpose | Deliver registered ticket | Send marketing content within appropriate scope |
| Trigger | User completes registration | Separate newsletter processing conditions met |
| Needed fields | Email + appropriate ticket/event ID | Email + choice metadata or necessary basis |
| Recipients | Ticket-sending vendor under contract | Approved newsletter sender |
| Unneeded data | Date of birth, GPS | Detailed order history if only sending general newsletters |
| Retention | Per transaction purpose and applicable duties | Per purpose and applicable choice/basis status |
| Stopping processing | End of purpose and retention basis | Consent withdrawal or other termination condition when applicable |

### 6.1. Do not use `consent=true` as a blanket license

Example data structure storing only:

```json
{
  "email": "attendee@example.test",
  "consent": true
}
```

This value does not indicate **which purpose, which notice version, when, or what scope** the user agreed to. If an activity relies on consent, appropriate attributes and a change/withdrawal mechanism must be managed.

A more purpose-explicit model:

```json
{
  "email": "attendee@example.test",
  "preferences": [
    {
      "purposeId": "send_newsletter",
      "choice": "OPT_IN",
      "noticeVersion": "newsletter-notice-v2",
      "recordedAt": "2026-11-30T02:00:00Z"
    }
  ]
}
```

This example only illustrates data to consider, **not a complete consent-evidence implementation**, nor does it assert every legal basis requires this pattern. `recordedAt` uses UTC format; date/time values are illustrative.

### 6.2. Data reused for a new purpose

Suppose ticket-delivery emails are fed into an ad platform's "lookalike audience" tool. Even if the platform only receives hashed emails, this activity may still process personal data because hashed emails can be matched/linked.

Before deployment:

1. Identify the **new purpose** and expected effectiveness.
2. Check legal basis, suitability of further use, notices, and related rights.
3. Check whether aggregate statistics can replace individual identification.
4. Evaluate vendor, data flows, profile-joining risks, and impact on subjects.
5. Update field–purpose mapping, contracts, retention limits, recipient lists, and PIA/DPIA when needed.
6. Allow pipelines to transfer data only once required approvals are completed.

**Purpose changes require assessment before data begins being used in the new way.** Editing a line in a notice after a job has run does not substitute for processing conditions that had to be met beforehand.

## 7. Spring Boot/Java illustration: accepting and using only purpose-scoped fields

**Context:** A webinar registration API accepts `eventId` and `email` to deliver tickets. Users can opt into SMS, in which case `phone` is needed; marketing newsletters are a separate flow.

### 7.1. DTO bound to the registration activity

Java 17, Spring Boot, and Jakarta Bean Validation example:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record TicketRegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    boolean smsRequested,
    String phone
) {}
```

The DTO omits `dateOfBirth`, `homeAddress`, and `gpsLocation`. However, `phone` is justified **only when SMS is selected**, so conditional validation and configuration for undeclared JSON fields are required.

Service-level validator example, simplified to illustrate logic:

```java
public final class RegistrationFieldsValidator {

    public static void validate(TicketRegistrationRequest input) {
        boolean hasPhone = input.phone() != null
                && !input.phone().isBlank();

        if (input.smsRequested() && !hasPhone) {
            throw new IllegalArgumentException(
                    "Phone number is required when SMS is selected");
        }

        if (!input.smsRequested() && hasPhone) {
            throw new IllegalArgumentException(
                    "Do not send phone number when SMS is not selected");
        }
    }
}
```

In production, add phone normalization and format validation, length limits, output error protections, and tests; avoid logging full `input`. Whether undeclared JSON fields are rejected or ignored depends on Jackson configuration: for strict contracts, enable `FAIL_ON_UNKNOWN_PROPERTIES` in appropriate contexts.

### 7.2. Service calling only the consumer for each purpose

```java
import java.util.UUID;

public final class TicketRegistrationService {

    private final TicketRepository tickets;
    private final TicketEmailSender emailSender;
    private final OptionalSmsSender smsSender;

    // Constructor/transaction coordination omitted.
    public UUID register(TicketRegistrationRequest input) {
        RegistrationFieldsValidator.validate(input);

        UUID registrationId = tickets.create(
                input.eventId(), input.email());

        emailSender.sendTicket(
                input.email(), registrationId);

        if (input.smsRequested()) {
            smsSender.sendTicketNotice(input.phone(), registrationId);
        }

        return registrationId;
    }
}
```

`TicketRepository`, `TicketEmailSender`, and `OptionalSmsSender` are illustrative business interfaces, not built-in Spring APIs.

Principles demonstrated in the example:

- **Path-scoped mapping:** `email` goes only to the ticket store and email sender; `phone` goes only to the SMS sender if selected by the user.
- **No full-request broadcasting:** do not pass `TicketRegistrationRequest` to vendors or analytics systems.
- **No bundling marketing newsletters:** marketing requires a separate purpose, processing conditions, notice, and preference service.
- **Limit secondary data retention:** if SMS is one-time and storing `phone` long-term is unneeded, design deletion/reduction per actual needs and obligations.
- **Technical protections:** authorization, authentication when needed, abuse prevention, retry/outbox management, appropriate encryption, and avoiding PII logging are additional production requirements.

### 7.3. Creating analytics events via an allowlist

Mistake:

```java
// Anti-pattern: pushing entire record to analytics.
analytics.send("registration_completed", registrationEntity);
```

When the purpose is solely counting registrations by event, use appropriate data:

```java
import java.time.LocalDate;

public record RegistrationMetric(
    String eventId,
    LocalDate registrationDate
) {}

public RegistrationMetric toMetric(
        String eventId, LocalDate date) {
    return new RegistrationMetric(eventId, date);
}
```

The output contains no email, phone number, or attendee UUID. One must still examine the ability to infer individuals via very small event groups, exact timestamps, or joining with other data prior to publishing/reporting.

### 7.4. API outputs also need purpose–field mapping

Do not return full JPA entities for every screen. For example, a registration confirmation page needs only a transaction identifier:

```java
import java.util.UUID;

public record RegistrationResponse(UUID registrationId) {}
```

When an API serves support staff, different purposes and permissions may allow viewing email in certain cases. Support DTOs need a separate field list and **record/field-level permission checks**. Do not rely solely on `@JsonIgnore`, as fields can still leak via logs, manual queries, event buses, or other channels.

## 8. Modeling mappings in a data catalog or database

An organization can manage these relationships in a data catalog; smaller systems can start with version-controlled tables. What matters is **describing processing activities**, not merely column identifiers.

Illustrative PostgreSQL schema example:

```sql
CREATE TABLE data_field_catalog (
    field_id TEXT PRIMARY KEY,
    system_name TEXT NOT NULL,
    field_path TEXT NOT NULL,
    subject_group TEXT NOT NULL,
    data_classification TEXT NOT NULL
);

CREATE TABLE processing_purpose (
    purpose_id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    accountable_owner TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL
);

CREATE TABLE purpose_field_mapping (
    purpose_id TEXT NOT NULL REFERENCES processing_purpose(purpose_id),
    field_id TEXT NOT NULL REFERENCES data_field_catalog(field_id),
    necessity TEXT NOT NULL,
    justification TEXT NOT NULL,
    basis_reference TEXT NOT NULL,
    notice_reference TEXT NOT NULL,
    retention_reference TEXT NOT NULL,
    approved_at TIMESTAMPTZ,
    PRIMARY KEY (purpose_id, field_id)
);
```

This minimalist schema assumes **one mapping per purpose–field pair**. When the same pair involves multiple processing activities, recipients, or conditions, add `processing_activity_id` and a richer relational model. Production also needs recipients/operations tables, change versioning, status constraints, update authorization, and audit metadata.

### 8.1. Detecting fields holding data without an approved purpose

```sql
SELECT f.field_id, f.system_name, f.field_path
FROM data_field_catalog AS f
LEFT JOIN purpose_field_mapping AS m
    ON m.field_id = f.field_id
   AND m.approved_at IS NOT NULL
WHERE m.field_id IS NULL;
```

The query only shows **the catalog lacks an approved relationship**; it is insufficient to assert a field is being processed improperly. Cross-check against live schemas and flows, checking missing metadata, retired purposes, and unused data.

### 8.2. Finding fields attached to multiple purposes for review

```sql
SELECT
    m.field_id,
    COUNT(DISTINCT m.purpose_id) AS approved_purpose_count
FROM purpose_field_mapping AS m
WHERE m.approved_at IS NOT NULL
GROUP BY m.field_id
HAVING COUNT(DISTINCT m.purpose_id) > 1;
```

**Multiple purposes are not automatically wrong.** The list helps focus reviews on separating permissions, choices, retention, recipients, and purpose changes. If two purposes have different retention limits, understand **which copies of the same field exist** rather than picking the longest duration for all data.

## 9. Tying retention limits to purposes, avoiding over-retention

When a field appears in multiple flows, do not conclude "email must be kept until the farthest date everywhere." Examine data **per location and per purpose**.

Example:

| Storage location | Purpose | Expected termination condition |
| --- | --- | --- |
| Registration database | Ticket delivery, registration support | End of purpose and policy-defined period |
| Newsletter service | Manage newsletter receipt under applicable basis | When choice/basis ends and no appropriate retention duty exists |
| Mail queue | Message delivery and retries | Upon delivery completion or approved retry timeout |
| Application logs | Monitoring and investigation per specific purpose | Per separate log retention; avoid logging email if unneeded |
| Document archive | Defined record-keeping obligation | When obligation and valid exceptions expire |
| Backups | Disaster recovery | End of backup lifecycle; handle deleted data upon restore |

**Do not hardcode example day counts without real grounds.** Retention limits must tie to data category, trigger events, purposes, and concrete obligations under applicable rules.

A `DELETE` in the primary DB does not complete the data lifecycle if caches, queues, analytics warehouses, backups, and recipients still hold data beyond necessary scope. Purpose–field mapping helps determine **where deletion is required and where partial retention rests on an independent basis**.

### 9.1. Legal retention or legal hold exceptions

If a set of records must be kept under applicable obligations or a valid legal hold, identify **exactly which fields must be preserved**, the purpose, and access permissions during retention. Do not use a "legal" rationale to retain all behavioral data, GPS, logs, or marketing lists.

Once the obligation/hold ends, the system must re-evaluate data status and execute disposition workflows if no independent purpose/basis remains. Legal decisions require confirmation by authorized personnel, not inference from a single boolean flag.

## 10. Linking mappings to notices and subject rights

A transparent notice must help data subjects understand **which data is processed for which purposes**, along with recipient, retention, rights, and contact information under applicable rules.

Technical mappings need not be published verbatim. They are the source for creating **understandable descriptions** at collection points and in detailed policies.

Example on a registration form:

> We use your email to send your ticket and updates about the event you registered for. If you choose to receive newsletters, we also use your email for that purpose per the separately provided information and choice. We do not request a phone number when you only choose email ticket delivery.

The text above only illustrates writing style; a complete notice may require additional information depending on legal framework and context.

### 10.1. Upon receiving a deletion request

Suppose a user requests account deletion and stopping marketing. Mappings help classify:

1. `email` in the marketing system: check choice/basis status; halt processing or delete within applicable scope.
2. `email` in completed ticket records: identify active purposes, retention limits, and obligations before deleting.
3. `email` at the mail provider: send appropriate requests per contract and responsibilities.
4. `email` in logs, caches, queues: reconcile copies and retention limits.
5. Registration codes or derived data still linkable to the person: check scope instead of only searching fields named `email`.

Do not return "completed" simply because one service deleted one row. **Execution evidence** should record status per store, valid exceptions, and verification timestamps.

### 10.2. When subjects rectify or withdraw choices

If an email is updated, identify which copies linked to the same purpose must sync or delete old values. If a user withdraws newsletter consent, update corresponding marketing flows; that does not automatically invalidate transactional activities resting on an independent legal basis.

Workflows must accurately reflect rights and exceptions under applicable law; not every request yields the same outcome across every purpose.

## 11. Assigning accountability: who owns the field–purpose link?

No single engineer can guarantee an entire mapping alone. Typically:

| Role | Responsibility in mapping |
| --- | --- |
| **Accountable purpose owner** | Confirms why data is needed, usage scope, expected outcomes, and business decisions |
| **Data steward / data governance** | Maintains catalog, definitions, versions, statuses, and metadata reconciliation |
| **Engineering / custodian** | Identifies fields in schemas/APIs, data flows, consumers, enforces allowlists, TTL, and deletion |
| **Privacy / DPO or equivalent contact** | Reviews proportionality, notices, subject rights, and risks |
| **Legal / Compliance** | Verifies basis, processing and retention duties when needed under applicable framework |
| **Security** | Evaluates access, encryption, logs, shared data, and leakage paths |
| **Vendor management** | Defines and verifies processing scope with providers |
| **Audit / independent review when appropriate** | Checks whether mapping matches real systems and has execution evidence |

**A field owner does not automatically own every purpose using that field.** For the same `email`, ordering and newsletter systems may have separate purpose owners coordinating via stewards or domain owners to avoid conflicts.

## 12. Change control to prevent "purpose creep"

**Purpose creep** is when data gradually becomes used for more purposes than its original scope without proper assessment/approval. It often enters through seemingly minor changes:

- Adding a field to a Kafka event because "downstream will need it."
- Copying full entities to a data warehouse for "flexible analytics."
- Enabling an ad SDK that auto-collects device IDs and usage behavior.
- Keeping an extra copy of records for easy debugging.
- Opening access to the same dataset for a team outside the original purpose.

### 12.1. Sample change workflow

```mermaid
flowchart TD
    A[Proposal to add field / consumer / purpose] --> B[Look up approved mapping]
    B --> C{Matches purpose, need, and recipients?}
    C -->|Yes| D[Verify minimal fields and permissions]
    C -->|No / unclear| E[Owner describes new purpose]
    E --> F[Privacy/Legal assesses conditions, notice, impact]
    F --> G{Approved?}
    G -->|No| X[Do not open new flow]
    G -->|Yes| H[Update mapping, contracts, retention, controls]
    H --> D
    D --> I[Implement + test live flow]
    I --> J[Monitor and review post-change]
```

Mappings should be approved **before adding processing flows**, while keeping a clear path for necessary changes rather than becoming an unused stack of forms.

### 12.2. Acceptance criteria in PRs or feature designs

A change adding `customerDateOfBirth` to an event should answer:

- Which purpose, which catalog ID, and who is the owner?
- Is full birth date truly needed instead of an age bracket?
- Who are the new consumers and what activities do they perform?
- Have processing conditions, notices, and subject rights been reviewed?
- Are expiry dates, storage locations, and deletion paths clear?
- Is there a significant risk change requiring a PIA/DPIA or re-assessment?
- Which tests confirm data does **not** enter flows outside the mapping?

If unanswered, "schema backward compatibility" alone should not suffice to deploy new collection.

## 13. Data-driven and technical verification methods

### 13.1. Static checks

Automatable checks:

- Compare JSON request/response fields against approved field lists per endpoint.
- Detect new columns or new event fields in schemas lacking a `purpose_id`.
- Ensure producers emit only fields belonging to approved data contracts.
- Alert when records lack an accountable owner, notice, retention limit, or approval status.
- Detect `RETIRED` purposes still processed by pipelines.

Even so, static checks do not determine lawfulness or necessity. For instance, a field tagged `purpose_id = analytics` still does not prove why detailed personal data is needed.

### 13.2. Runtime checks

- Inspect actual payloads of HTTP requests, queues, telemetry, and third-party calls; avoid creating test records containing unnecessary real data.
- Use test accounts/mock data to confirm `phone` is not collected/stored when SMS is unselected.
- Check that logs, tracing, exceptions, and access logs do not record full requests or out-of-purpose data.
- Test role- and object-level permissions when consumers try reading extra fields.
- Test choice withdrawal, deletion/rectification, and trace data across queues/caches/partners.
- Test backup restores to verify whether deleted records resurrect.

Proper testing reconciles **approved mappings against actual flows**, rather than merely confirming endpoints return HTTP 200.

### 13.3. Operational metrics

| Metric | How to use | Misunderstanding to avoid |
| --- | --- | --- |
| % of fields with approved purpose | Find unjustified fields | Having a label does not guarantee a concrete purpose |
| % of links with owner and retention | Assess lifecycle operability | Retention on paper does not prove deletion jobs work |
| Number of fields rejected as unnecessary | Track minimization effectiveness | More rejections is not inherently better; decision quality matters |
| Number of unreviewed new consumers | Warn of potential purpose shifts | Must accurately classify consumers and activities |
| Number of unmapped data copies | Measure data lineage completeness | Must include data at vendors and backups |
| Number of untraceable deletion/edit requests | Reveal metadata gaps | Processing speed does not replace correctness |
| % of schema changes with privacy review | Evaluate Privacy by Design ops | Signed checklists do not mean tested code |

## 14. Privacy impact and PIA/DPIA

Purpose-to-field mapping is a critical input when conducting a **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** where required. Cases such as continuous location tracking, inferred profiles, sensitive data processing, vulnerable groups, or large-scale sharing typically need thorough evaluation.

An assessment should examine:

1. **Map:** who is affected, which data, from which sources, to which systems/recipients?
2. **Purpose and basis:** does each activity have a sufficiently specific purpose and appropriate processing conditions?
3. **Necessity and proportionality:** which fields can be dropped, coarsened, collected conditionally, or replaced by aggregates?
4. **Potential harms:** unexpected surveillance, sensitive inference, discrimination, loss of control, exposure, and misuse?
5. **Safeguards:** purpose–field mapping, authorization, retention limits, notices, rights, partner checks, restrictions on combining data.
6. **Residual risks:** accountable owner, review schedule, evidence, and procedures required under regulations.

A reasonable-sounding purpose can still carry high risk if it demands **overly granular data fields**, retains data too long, or combines data to infer sensitive traits. Conversely, reducing input data can eliminate both security and privacy risks before complex safeguards are even needed.

## 15. Common mistakes

| Mistake | Why is it dangerous? | How to fix |
| --- | --- | --- |
| "One table only needs one generic purpose" | Hides multiple independent activities and different retention limits | Map by field + activity/purpose |
| "Email is needed for tickets, so it can be used for ads too" | Reuse outside specified scope | Review new purpose, basis, notice, and rights |
| "Tagging `analytics` is enough" | Fails to explain what detailed data is used to measure | Specify concrete outputs/metrics and minimal fields |
| "Having `userId` means no longer personal data" | ID still links back to a person | Assess linkability and re-identification potential |
| "All fields keep the longest retention limit" | Unneeded data has its lifecycle stretched | Separate purposes, field sets, stores, and retention limits |
| "Encryption means purpose limitation isn't needed" | Misuse still causes harm without a leak | Combine security with collection/usage controls |
| "`Consent=true` is valid for every purpose" | Fails to prove scope or consent conditions | Manage per-purpose choices when applicable |
| "Only check fields in the primary database" | Logs, queues, SDKs, and partners can still get copies | Data lineage and outbound testing |
| "Update mappings during audits" | Pipelines changed long ago while metadata is stale | Review inside feature specs and PRs |
| "Deleting a field in the DB finishes it" | Copies and independent purposes go unreconciled | Purpose-, location-, and condition-aware deletion workflows |

## 16. Applied exercises

### Exercise 1 — Evaluating a registration form

**Context:** A ticket registration screen has `email`, `phone`, `birthDate`, `homeAddress`, `eventId`, and `smsRequested`. Users only request email tickets and do not opt into SMS.

**Task:** Map each field to purposes. Classify Required/Conditional/Not necessary. Explain which fields should be dropped from the request.

**Hint:** `email` and `eventId` are justified in the ticket-delivery flow. `phone` may only be needed if the user opts into SMS. `birthDate` and `homeAddress` are unneeded for the given scenario. `smsRequested` is choice data for an optional feature. If SMS is unsupported in this feature, drop both `phone` and `smsRequested`.

### Exercise 2 — One email, three purposes

**Context:** Email appears in billing, newsletter, and support systems. The subject requests newsletter consent withdrawal and deletion of data no longer needed.

**Task:** Describe how mappings identify what must stop processing, what may need keeping on an independent basis, who confirms, and how copies are checked.

**Hint:** Do not blanket-delete or blanket-keep simply because it is the same email value. Analyze each purpose, system, retention limit, and applicable right; update newsletter delivery per choice; check separate billing/support record obligations; reconcile partners, caches, queues, and logs.

### Exercise 3 — New data pipeline

**Context:** Analytics wants to extract `orderId`, `email`, `fullDeliveryAddress`, `latitude`, `longitude`, `totalAmount`, and `completedDay` from `order_completed` events to report **order counts and total revenue by day and city**.

**Task:** Propose a minimal event schema and explain why several fields can be omitted.

**Hint:** Consider source-side processing/aggregation to pass only `cityCode`, `completedDay`, `orderCount`, `totalAmountSum`, or minimal suitable fields. Email, detailed address, and exact GPS are unneeded for the stated aggregate purpose. Still evaluate identification risks if reporting groups are very small.

### Exercise 4 — Purpose changes after release

**Context:** Initially the app collected `deviceId` for login session anti-fraud. Later, marketing wants to join `deviceId` with purchase history for ad segmentation.

**Task:** List what must be evaluated before sending data to the marketing system.

**Hint:** Specify the new purpose and less intrusive options; check legal basis, notices, and rights; evaluate tracking/profile-joining harm; update mappings, partners, retention, and controls; run PIA/DPIA if needed; test that data is not pushed to the new pipeline prior to authorization.

### Exercise 5 — Writing acceptance criteria

**Context:** A PR adds `customerDateOfBirth` to a DTO and schema "to use later."

**Task:** Write three to five acceptance criteria prior to merging.

**Hint:** Concrete `purpose_id`, assigned owner, rationale why age group won't work, appropriate legal basis and notice, retention/deletion limits, permitted consumers, tests preventing leakage into logs/analytics, and impact assessment when needed. If no necessary purpose exists, remove the field from the PR.

## 17. Pre-deployment checklist

- [ ] Every personal field links to a **specific purpose**, without vague generic labels.
- [ ] Every link states **why it is needed**, reduction options, and required/optional/conditional status.
- [ ] Accountable owner, implementer, and approver exist per organizational governance.
- [ ] Legal basis and notices are reviewed separately and accurately per purpose.
- [ ] Choices and consent withdrawal have clear scope when legal basis relies on consent.
- [ ] Inferred fields, technical identifiers, and copies are inventoried, not just user-entered fields.
- [ ] API requests/responses, event schemas, logs, and outbound integrations enforce purpose-scoped field allowlists.
- [ ] Every recipient and consumer has appropriate purpose, access permissions, and data scope.
- [ ] Retention limits, trigger events, and deletion flows are set per purpose/field set.
- [ ] Access, correction, deletion, or opt-out requests are traceable across relevant systems.
- [ ] A process exists to evaluate **new purposes or purpose changes** before reusing data.
- [ ] Mappings are versioned and reconciled against schemas, code, SDKs, vendors, and live flows.
- [ ] High-risk changes undergo PIA/DPIA and impact-reduction reviews for subjects.
- [ ] Legal retention holds are verified for exact scope rather than becoming excuses for indefinite keeping.

## 18. Key takeaways

1. **Mapping purposes to data fields** turns "process only for specified purposes" into testable requirements across code, data, and operations.
2. **One field can serve multiple purposes**, yet each link must be assessed for necessity, basis, transparency, recipients, and lifecycle.
3. **Purposes must be concrete enough** to explain why a field exists; "might be useful later" is no reason for bulk data collection.
4. **Mappings must include derived data and copies:** APIs, entities, logs, queues, caches, analytics, partners, archives, and backups.
5. **Privacy by Design begins before adding fields**, continues during data reuse, and finishes when every system completes end-of-lifecycle handling.

> **Most important check question:** "If we remove this field from the processing flow, which specific function becomes impossible; if the field remains needed, who may use it, until when, and how do we verify data does not drift into another purpose?"
