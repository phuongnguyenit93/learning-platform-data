# Do Not Collect Excess Sensitive Information

A scheduling application only needs a contact address and preferred time slot to confirm an appointment, yet the form mandates entering date of birth, home address, and uploading an ID photo. The development team assumes "collect upfront, might use it later", while operations trusts that encrypted data is safe. However, every extra collected field appears in multiple places across the system: requests, databases, logs, backups, analytics tools, exports, and test environments. Each point must be protected, purpose-controlled, and disposed of when no longer needed.

**Do not collect excess sensitive information** is a practical principle of **data minimization at the point of collection**: request or accept only data that is **necessary, relevant, and proportionate in scope to a defined purpose**. If a function can be completed with a less granular attribute, a verification result instead of raw source evidence, or without collecting a field at all, prefer reducing data from the start.

This lesson belongs to the **Collection Data Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scope; learners apply masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Distinguish **necessary data** from data that is "potentially useful" or "collected just in case", especially sensitive data.
- Design a matrix of **purpose → data field → necessity rationale → source → timing → recipients** before building forms and APIs.
- Enforce collection limits across **frontend, backend, SDKs, collectors, file uploads, and integration flows**.
- Safely handle undeclared fields, free-text inputs, images/scans, technical secrets, and extra data sent by third parties.
- Distinguish **non-collection**, **masking**, **encryption**, **granularity reduction**, **retention**, and **deletion**; understand why they complement rather than replace one another.
- Create tests, evidence, and review processes ensuring excess data does not slip into logs, backups, data warehouses, or test environments.

## 1. What Is Data Minimization at Collection Time?

**Data minimization** aims to limit processed data to the scope necessary for specific purposes. Applied right at **collection**, the question is not "can we add extra protection to this field?" but **"do we genuinely need to receive this field?"**.

Decisions can be divided into three tiers:

1. **Unnecessary:** do not show an input, do not require the API to send it, and do not store the value.
2. **Needed under defined conditions:** collect only when real demand arises, with clear conditions and duration.
3. **Needed for current purpose:** collect exact fields, exact granularity, from suitable sources, within approved scope and time.

For example, to send an appointment confirmation via email, an app may need an email address. That does not give it reason to also need national ID numbers, portrait photos, continuous GPS tracking, or exact date of birth.

**Minimization does not mean an absolute ban on collecting any sensitive data.** Some business functions genuinely require high-sensitivity data. When they do, identify necessity, inspect applicable processing conditions, weigh lower-data alternatives, and apply appropriate safeguards. Never create a blanket rule that "all sensitive data is forbidden to collect".

### 1.1. Common Misconceptions

| Claim | Problem | Accurate Understanding |
|---|---|---|
| "It is encrypted so collecting extra is fine" | Encryption does not create a valid need | Collect only necessary data; encrypt what must be collected |
| "We asked for consent so collect as much as desired" | An authorization mechanism does not eliminate scope/purpose limits | Define purpose and processing conditions; drop unneeded fields |
| "Might use it for AI later" | Purpose is not concrete; data risks secondary misuse | Evaluate the new purpose when it actually arises |
| "Not shown on UI so not collected" | SDKs, gateways, or APIs may capture automatically | Inspect payloads and actual intake points |
| "Collect first then mask is enough" | Raw values may already sit in logs, memory, and copies | Prefer not receiving unneeded values |
| "Deleted after seven days so extra collection is harmless" | Risk already existed for seven days and downstream | Retention supports but does not replace collection limits |
| "Not saved in DB means not collected" | Data may pass through collectors, caches, vendors, traces | Evaluate receipt, transmission, and temporary processing alike |

## 2. Identifying "Excess Sensitive Information"

Two independent questions exist:

- **Is the data sensitive?** Identify category, classification, and potential impact if exposed or misused.
- **Is the data excessive?** Determine whether it is truly needed for a specific purpose, at the right time, and at the right granularity.

Data can be **low-sensitivity yet still excessive**, or **highly sensitive yet necessary** for a narrow business task. Classification level does not automatically decide collection eligibility.

### 2.1. Groups Requiring Special Attention

| Data Group | Examples | Questions Before Collection |
|---|---|---|
| Contact details | Email, phone number, delivery address | Are multiple contact channels needed or just one user-chosen channel? |
| Exact identifiers | Document numbers, ID codes, document photos | Can only a verification result or one needed attribute suffice? |
| Financial data | Account numbers, transaction details, payment info | Can a provider payment token/reference replace raw details? |
| Health data or special personal context | Health status, private details | Which workflow truly needs it, who is authorized, and what conditions apply? |
| Location | Precise GPS, movement history | Does city, area, or a single point at time of use suffice? |
| Biometrics/imagery | Facial photos, voice samples | Can an auth method work without collecting such data? |
| Children or vulnerable groups | Age, guardian details, habits | Are there context- and jurisdiction-specific rules/measures? |
| Technical secrets | Passwords, tokens, API keys, private keys, OTPs | Can verification or operations proceed without storing/logging the value? |
| Free text and attachments | Chat, screenshots, PDFs, audio | Might users enter unneeded data? How to minimize and handle it? |
| Linkable metadata | IP, device ID, session/correlation ID | Is that level of precision or retention duration really needed? |

These are **categories to evaluate**, not a uniform legal definition. Which attributes count as specially sensitive and specific obligations depend on laws, industries, contracts, and context. Privacy/legal roles must identify applicable conditions; engineering and security must enforce approved limits.

### 2.2. Examples Distinguishing Excess from Necessary

| Feature | Data to Consider | Likely Excess Data | Lower-Data Alternative |
|---|---|---|---|
| Send appointment confirmation via email | Email and appointment details | ID documents, continuous location | Collect email only at confirmation step |
| Monthly appointment counts | Month, order status, or counters | Individual email, address, order contents | Compute statistics server-side |
| Verify age eligibility for a feature | Eligible/ineligible attribute if sufficient | Exact birth date kept indefinitely | Verification result or suitable age bracket |
| Navigate to appointment location | Location at time of request, if needed | Multi-month location history | Process location in-session only |
| Detect API errors | Route template, error code, latency | Request body, tokens, headers | Allowlisted structured events |
| Authenticate users | Info needed for auth method | Plaintext passwords written to logs | Use proper auth and credential storage |
| Customer support | Issue description and needed contact info | Screenshots exposing entire account details | Guide users to mask/crop unneeded regions |

Lower-data alternatives must be **verified for business adequacy and processing conditions**, not applied purely by intuition. For instance, specialized identity verification workflows may genuinely need strong evidence; designers must clarify why and when.

## 3. Checking Necessity Before Creating a Field

Before adding a field to a form, API, or schema, product teams and data owners should build a **necessity record** for each field. The questions below help separate "necessary" from "convenient".

1. **Is the purpose stated concretely enough?** "Send appointment confirmation" is clearer than "improve experience".
2. **Without collecting this field, can the feature still run?** Describe the concrete failure scenario if omitted.
3. **Is there a less sensitive substitute?** Use verified flags, value buckets, reference IDs, or aggregations.
4. **Can granularity be lowered?** City instead of coordinates, age range instead of exact date of birth.
5. **Must it be collected right now?** Can it wait until the step where it is genuinely needed?
6. **Who will use the data and for how long?** Do recipients have fitting purposes, permissions, and retention?
7. **Do legal/contractual conditions or business rules mandate this field?** Who confirms?
8. **Where outside the database could the data appear?** Logs, SDKs, gateways, analytics, vendors, backups, test?
9. **When is it deleted, retired, or reduced in precision?** Are verification mechanisms in place?
10. **If leaked, what are the consequences, and do they outweigh the benefit of collecting it?**

If a field's only justification is "might be useful later", that is a signal to **exclude it from current collection scope** or defer until a concrete demand arises.

### 3.1. Field–Purpose Matrix

A design table prior to coding:

| Field | Specific Purpose | Necessity Level | Required Granularity | Collection Timing | Decision |
|---|---|---|---|---|---|
| email | Appointment confirmation via email | Needed if user picks email channel | Valid email address | At confirmation | Conditional collect |
| appointment_time | Create appointment | Mandatory | Appropriate date/time | At booking | Collect |
| preferred_location | Select appointment venue | Depends on service type | Venue code | On service selection | Collect when needed |
| exact_gps | Identify fixed venue | Unneeded in this flow | Not applicable | Do not collect | Remove |
| date_of_birth | Routine appointment booking | Unproven need | Not applicable | Do not collect | Remove |
| identity_document | Routine appointment booking | Unproven need | Not applicable | Do not collect | Remove |
| free_text_notes | Describe special requests | Needed in narrow cases | Content bounds, input guidance | When needed | Optional and review |
| access_token | Authenticate request | Needed at runtime | Value used for auth check | On request | Never log, never store as form data |

**Necessity is not the same as sensitivity.** An email may be needed in a notification flow while still requiring classification and protection.

### 3.2. "Not Collecting" Is Also a Design Decision

For every excluded field, document the rationale and **test its absence**. Merely deleting an input from the UI while the backend still accepts and saves that column does not eliminate collection capability.

## 4. Minimizing Along Three Axes: Fields, Granularity, and Timing

An effective strategy reduces more than just field counts.

| Axis | Question | Example |
|---|---|---|
| **Field count** | Must this field be accepted? | Drop document photo from booking form |
| **Granularity** | Can a less exact value work? | Accept district/city instead of exact GPS |
| **Timing** | Needed immediately, or only when condition occurs? | Request delivery address only when selecting delivery |
| **Record scope** | Needed for every person/transaction? | Group statistics instead of individual profiles |
| **Frequency** | Needed continuously or periodically? | Use location only when user triggers navigation |
| **Lifetime** | Must it be stored after processing? | Do not keep original document after extracting needed outcome, absent other obligations |
| **Recipients** | Must it go to every service/SDK? | Send email only to notification service, not latency monitors |

Thus **collecting less** also encompasses **just-in-time and scoped collection**. A feature may need a delivery address yet not force users to type it before selecting delivery mode.

### 4.1. Progressive Collection

*Progressive collection* requests data only as the user reaches the step that actually needs it. For example:

- Browse services: no email needed.
- Choose time slot: service ID and time window needed.
- Confirm and notify: selected contact channel needed.
- Request separate-entity invoice: collect billing fields only when user requests it under valid basis.

This reduces data held for users who abandon flows. Still, every step needs its own purpose, processing conditions, and safeguards.

### 4.2. Derived Attributes Instead of Raw Source Values

When only knowing a condition was met suffices, consider a **verification result** instead of accepting and keeping raw source data. For instance, an app only needs to know a request passed verification rather than copying verification documents into every service.

"Verified" status can still carry sensitivity depending on context and must be governed. Define **who performs verification, trust level, validity period, and fraud risk**; never turn data reduction into dropping required controls.

## 5. Places Where Data Is Collected Outside the Main Form

Collection is not just HTML forms. Data automatically enters via SDKs, APIs, reverse proxies, middleware, event buses, or uploads.

~~~mermaid
flowchart TD
    A["User / device / partner"] --> B["Client form and SDK"]
    B --> C["Gateway / CDN / WAF"]
    C --> D["API and validation"]
    D --> E["Business service / database"]
    B -. "Auto-sent telemetry" .-> F["Analytics / RUM SDK"]
    C -. "Access log" .-> G["Log / trace"]
    D -. "Request/error log" .-> G
    D --> H["Message broker / webhook"]
    E --> I["Warehouse / BI / export"]
    E -. "Backup" .-> J["Backup / snapshot"]
    H --> K["Consumer or vendor"]
    F --> L["Analytics vendor"]
    G --> M["Observability collector / vendor"]
~~~

In the diagram, **every arrow represents a point where data can be transmitted, received, transformed, or copied**. A field banned from the database may still have traversed gateways, logs, or SDKs.

Points to inventory:

- Forms, mobile apps, web apps, cookies, and local storage.
- Analytics SDKs, session replay, crash reporters, RUM, and auto-instrumentation.
- API gateways, WAFs, reverse proxies, and request-logging middleware.
- HTTP bodies, queries, headers, URL paths, uploads, and webhooks.
- Message brokers, queues, retries, DLQs, audits, logs, and traces.
- Search indexes, BI, feature stores, object storage, exports, and backups.
- Dev/test environments, CI artifacts, and diagnostic tools.

**Reducing data at the database is insufficient** if an upstream component already persisted the raw payload.

## 6. Controls at the Frontend and User Experience

A well-designed form helps users **avoid supplying excess data**.

### 6.1. Purpose-Driven Field Design

- Display only fields needed for the current step.
- Do not mark fields "mandatory" if unneeded to complete the function.
- Do not add fields "for future personalization" without a clear purpose.
- Provide concise descriptions explaining why a field is requested.
- Use structured options where appropriate instead of unbounded free-text boxes.
- Avoid auto-populating sensitive profile data into other channels unless truly needed.
- Distinguish voluntary extra info choices from truly needed data.

**An optional input is still collection** if the user fills it and the system accepts it. Evaluate purpose, limits, storage, and deletion just like mandatory fields.

### 6.2. Reducing Data in Free-Text Notes

Incident descriptions or appointment notes easily attract ID numbers, financial details, passwords, or health data unexpectedly. You can:

1. Instruct users not to enter passwords, auth codes, card numbers, or unrelated info.
2. Provide structured selections first, opening note boxes only when genuinely needed.
3. Bound length and allowed attachment types.
4. Provide detection, warning, and out-of-scope removal mechanisms per policy.
5. Control viewers, masking, logs, and duration for data that must still be accepted.

Do not expect a UI warning alone to stop all sensitive user inputs. **Backend and processing pipelines must also have strategies**; scanning free text carries false positives/negatives.

### 6.3. Do Not Confuse "Hidden Field" with "Not Collected"

A field hidden via CSS or disabled in UI may still reside in request payloads, state, analytics events, or caches. Test actual data flows, including requests when form validation fails and requests from older app versions.

## 7. Backend: Accept Only Approved Schemas

Clients are not a reliable control boundary. Old clients, third-party apps, or crafted requests may send extra fields absent from the new frontend. Hence **the backend must enforce clear data contracts and restrict fields right at ingress**.

A minimal booking API might expect:

~~~json
{
  "service_id": "demo-service",
  "appointment_time": "2026-12-04T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid"
}
~~~

An unapproved request might try adding:

~~~json
{
  "service_id": "demo-service",
  "appointment_time": "2026-12-04T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid",
  "identity_document_number": "DEMO-NOT-REQUIRED",
  "precise_gps_location": "DEMO-NOT-REQUIRED"
}
~~~

If the API lacks an approved purpose for the last two fields, the safer choice is usually **rejecting requests with out-of-schema fields** or controlled stripping, accompanied by audit metadata on the violation type. Avoid reflecting sensitive values inside error messages.

### 7.1. Allowlist Instead of Mass Assignment

A design flaw is accepting arbitrary JSON and mapping all keys onto a database entity or business object:

~~~text
# Risky pattern: DO NOT use
requestJson = parseIncomingRequest()
database.save(mapAllFieldsToEntity(requestJson))
~~~

A better design:

~~~text
createAppointment(request):
    schema = approvedSchemas.get("create_appointment_v2")

    if request contains unknown field:
        rejectSafely("FIELD_OUTSIDE_COLLECTION_SCOPE")

    validated = validateTypesAndValues(request, schema)

    purpose = purposeRegistry.getApproved("appointment_confirmation")
    if purpose is missing or not processingConditionsSatisfied(validated, purpose):
        rejectSafely("COLLECTION_NOT_AUTHORIZED")

    minimal = {
        service_id: validated.service_id,
        appointment_time: validated.appointment_time,
        contact_channel: validated.contact_channel,
        contact_email: validated.contact_email
            if validated.contact_channel == "email"
    }

    storeOnlyApprovedFields(minimal, purpose)
    emitMetadataOnly("appointment_created", minimal.service_id)
    return safeConfirmation()
~~~

This is **pseudocode**. Real apps must handle nulls, version synchronization, validation, rate limits, invalid characters, authorization, and distributed errors. Purposes and processing conditions must be configured from trusted sources rather than trusting client-supplied `purpose=allowed`.

### 7.2. Never Use Entities Directly as Request DTOs

When APIs accept whole persistence objects, fields like `internal_note`, `is_admin`, `verification_state`, or sensitive metadata can be unintentionally mapped from requests. Do:

- Use separate DTOs/request schemas per action.
- Enforce an **allowlist** of fields the endpoint is allowed to accept.
- Separate schemas for creation, updates, and steps needing distinct data.
- Enforce fields at the backend layer, not just frontend.
- Inspect excess fields sent inside nested JSON, form-data, queries, and file metadata.
- Never serialize whole requests or DTOs into error logs.

Rejecting out-of-schema fields does not erase the risk of proxies logging them before reaching the backend. Combine **client non-emission** with **no raw payload logging at gateways**.

## 8. Purpose-Based Collection Contract Example

Collection policies can be expressed as metadata so developers, security, data owners, and privacy/legal can review together.

The following YAML example is an **illustrative design schema**, not a specific product's config:

~~~yaml
collection_policy_id: APPOINTMENT_CONFIRMATION_V2
asset_id: booking/appointment-request
owner: booking-data-owner
purpose:
  id: appointment_confirmation
  description: Create appointment and send confirmation via selected channel
  approval_ref: PURPOSE-BOOKING-042

sources:
  - web_booking_form
  - mobile_booking_app
collection_stage: booking_confirmation

fields:
  service_id:
    required: true
    category: SERVICE_SELECTION
    rationale: Identify service to book
  appointment_time:
    required: true
    category: BOOKING_TIME
    rationale: Reserve appointment slot
  contact_channel:
    required: true
    category: CONTACT_PREFERENCE
    allowed_values: [email, phone]
  contact_email:
    required_when: contact_channel_is_email
    category: PERSONAL_CONTACT
    rationale: Send confirmation if email selected
  contact_phone:
    required_when: contact_channel_is_phone
    category: PERSONAL_CONTACT
    rationale: Send confirmation if phone selected

not_collected:
  - date_of_birth
  - identity_document_number
  - continuous_gps_location
  - photo_id_attachment

enforcement:
  unknown_fields: REJECT_WITHOUT_ECHOING_VALUES
  raw_request_log: forbidden
  validate_at_server: true
  client_sdk_allowlist_required: true
  reject_client_purpose_override: true

recipients:
  - booking-service
  - selected-notification-channel
retention_policy_ref: APPOINTMENT_CONTACT_LIFECYCLE_V2
security_review_ref: SECURITY-REVIEW-BOOKING-009

review_triggers:
  - new_field
  - new_purpose
  - new_recipient
  - new_sdk
  - retention_change
~~~

Policies must be **implemented in real APIs, SDKs, and pipelines**. A YAML listing `not_collected` does not by itself stop components from receiving that data. Link with schemas, integration tests, and inventories to verify.

### 8.1. What Should Policy Metadata Contain?

- `owner`: person accountable for defining need.
- `purpose`: specific purpose and approved status.
- `fields`: permitted fields and per-field necessity conditions.
- `source`: where data enters, across both clients and partners.
- `data_category/classification`: protection level and category of data.
- `recipient`: approved processors and destinations.
- `logging/telemetry`: places where cleartext logging is forbidden.
- `retention_policy_ref`: lifecycle of validly collected data.
- `evidence`: test results, review dates, schema versions.
- `review_triggers`: when re-assessment is mandatory.

Never store real emails, ID photos, or tokens in catalogs merely to demonstrate policy. Use metadata and test data.

## 9. SDKs, Analytics, Telemetry, and Implicit Collection

A webpage may lack sensitive input boxes yet still transmit data via:

- Session replay capturing page contents or typed keystrokes.
- RUM SDKs capturing full URLs, queries, device IDs, or location.
- Auto-instrumentation sending HTTP headers, trace baggage, or exception messages.
- Analytics events auto-sending user attributes, form fields, and URLs.
- Crash reporting attaching runtime context, request payloads, or memory snapshots.
- Third-party widgets collecting interaction data before users complete the form.

Therefore, **minimal collection must cover observability tools and third-party components**. Do not review only form code written by the product team.

### 9.1. Low-Data Telemetry Design

An error-counting event may need only:

~~~json
{
  "event_name": "booking_validation_failed",
  "route_template": "POST /appointments",
  "error_code": "INVALID_TIME_SLOT",
  "duration_ms": 28,
  "request_id": "req-demo-009"
}
~~~

No email, phone number, ID number, note text, token, or raw request body is needed.

Even request IDs or timestamps can link to an individual via another system; protect contextually. **Reference IDs do not automatically make data anonymous.**

### 9.2. Blocking Unneeded Data at Source

Policies should enforce:

1. Event allowlists and field allowlists per SDK.
2. Never send raw URL queries, HTTP Authorization/Cookie headers, or request bodies into default logs/traces.
3. Never place user IDs/emails/session IDs into unneeded metric labels.
4. Configure strict limits on session replay and test with mock data on sensitive forms.
5. Evaluate where SDKs transmit data, vendors, subprocessors, and valid processing conditions.
6. Re-test when upgrading SDKs or enabling new auto-instrumentation.
7. Protect buffers, collector error logs, retries, and DLQs if data reached the pipeline.

**Sampling does not replace filtering prohibited data.** If 1% of traces contain tokens, tokens still reside in retained traces.

## 10. File Uploads, Scans, Images, and Unstructured Data

Many systems collect excess info through attachments. A form needing only a device condition photo may receive a full screenshot containing names, emails, and login details. A support request needing a bug description may receive a PDF containing personal dossiers.

Design measures:

| Issue | Solution to Consider |
|---|---|
| No need for raw evidence | Remove upload feature |
| Only part of image needed | Guide cropping to needed area and inspect metadata |
| Only one confirmed attribute needed | Use verification outcome instead of storing scan |
| Free-text notes | Replace with structured choices or bound scope |
| Multi-layered files | Inspect OCR, thumbnails, metadata, revisions, EXIF, and embedded objects |
| Unreadable files | Mark UNSCANNED; restrict use/sharing |
| Out-of-purpose info detected | Controlled handling, redaction, or rejection workflow |
| Derived copy needed | Produce reduced-data file; record lineage and retention |

**Never declare a file "clean" merely because regex found no email.** A scanned PDF may lack a text layer, blurred photos may fool OCR, and videos can expose data through frames and speech.

### 10.1. Accidental Collection Does Not Permit Continued Use

If a user puts an ID number into a note field even when unrequested, support staff should not reuse that number for a new purpose simply because it arrived. Define policy handling: remove, mask, restrict access, return a properly scoped follow-up request, or handle under control if valid retention obligations exist.

However, **do not auto-delete data potentially needed for evidence preservation** during an active incident or dispute; follow workflows governed by competent authorities.

## 11. Credentials, Passwords, and Technical Secrets

Not all sensitive data categories are handled identically.

- **Passwords for authentication:** if the auth scheme requires password entry, the backend must handle it strictly for that function, never logging or storing plaintext; store verification artifacts using appropriate password hashing techniques.
- **OTPs:** may be needed at verification time yet must never persist in diagnostic logs or go to analytics.
- **API keys/access tokens:** may be needed to authenticate requests, yet never belong in URL queries, logs, traces, or exports.
- **Private keys:** prefer controlled key management facilities, restricting raw key export where platforms support it.
- **Financial/payment info:** avoid receiving raw payment fields when processing can be delegated to specialized providers and retain only minimal references/responses.

The goal is **minimizing how many components ever touch secret values**. "No excess collection" sometimes means a service receives not the secret itself, but a processing outcome or delegated access right via an appropriate mechanism.

If a real secret accidentally enters logs or external recipients, determine scope, halt further emission, inspect validity, and revoke/rotate per runbook; **deleting a log line does not invalidate a leaked token**.

## 12. Third Parties, Webhooks, and Data Sharing

A partner may push an entire customer object even though the API needs only two fields. A partner sending broad data **does not obligate** our system to record, retain, or use all of it.

For webhooks and integrations:

1. Publish schemas containing only attributes needed for the purpose.
2. Agree on data scope and recipients.
3. Verify signatures/source authentication where applicable, then validate schema.
4. Do not store raw payloads when only a subset of fields is needed.
5. Minimize raw logging at gateways, queues, DLQs, and retries.
6. Govern schema changes, field additions, or purpose changes.
7. If a partner sends out-of-scope data, log minimal events, coordinate fixing the source, and handle unexpected data per policy.

**Do not let "forward event verbatim" features create extra consumers** seeing unneeded data. When a recipient only needs delivery status, send status and an appropriate reference code rather than forwarding the full customer profile.

## 13. Minimization Does Not Replace Remaining Controls

When sensitive data is genuinely necessary, the system must protect it across the entire lifecycle.

| Control | Question | Relationship to Collection Minimization |
|---|---|---|
| **Collection minimization** | Must the data be received at all? | Reduces field counts, granularity, timing, and recipients |
| **Classification/labeling** | Which category and level does collected data belong to? | Determines safeguards for what must be collected |
| **Purpose limitation** | For what purpose may it be used? | Prevents out-of-scope reuse |
| **Access control** | Who can view and act? | Reduces unauthorized access risk |
| **Masking/redaction** | Can unneeded portions be hidden/removed during use or sharing? | Protects already-existing data and derivatives |
| **Encryption** | Protected at rest and in transit? | Reduces exposure from unauthorized access |
| **Retention** | Until when is it kept? | Limits lifetime |
| **Deletion** | When expired or validly requested, where is it handled? | Eliminates copies no longer needed |
| **Audit** | How to prove controls operated? | Records decision metadata, never copies excess data |

**Not collecting** is usually the root-cause risk reduction for completely unneeded fields. Yet for necessary data, employ **defense in depth** rather than expecting one technique to solve everything.

### 13.1. Do Not Confuse Retention with Right to Collect

A field deleted within 24 hours was still collected and processed during that window. If there is no need to receive that field, a short TTL **does not make collecting it necessary**.

Conversely, some data must be retained for specific obligations. One cannot invoke minimization to arbitrarily purge legally preserved data; verify scope and duration with competent roles.

## 14. When Excess Sensitive Data Is Discovered Already Collected

Teams may realize an API stored ID numbers for months despite the feature not needing them. Fixing **only the new form is insufficient**.

A remediation workflow:

~~~mermaid
flowchart TD
    A["Discover excess field or collection source"] --> B["Verify field, purpose, category, and scope"]
    B --> C["Stop new generation across client, API, SDK"]
    C --> D["Isolate recipients and copies"]
    D --> E["Data owner + security + privacy/legal assess"]
    E --> F{"Valid retention basis/exception exists?"}
    F -- "Yes" --> G["Restrict usage and retention to confirmed scope"]
    F -- "No" --> H["Plan controlled deletion/data reduction"]
    G --> I["Verify permissions, logs, backups, and downstream"]
    H --> I
    I --> J["Update inventory, policy, tests, and lessons learned"]
~~~

Concrete steps:

1. **Stop continued intake:** remove UI field, tighten backend schema, and configure SDKs/gateways.
2. **Identify received data:** timeframe, record count, sensitivity, who accessed, and usage scope.
3. **Locate all copy locations:** databases, logs, queues, search indexes, data warehouses, exports, vendors, tests, snapshots, backups.
4. **Assess obligations:** must data be kept under another requirement, active investigation, or legal hold? Who decides?
5. **Reduce permissions during remediation:** restrict viewing/exporting and halt off-purpose use.
6. **Execute deletion or appropriate transformation** wherever feasible, with retries and evidence.
7. **Address backups/restores:** state retention window, backup cycle, and how deleted data is prevented from returning to active use post-restore.
8. **Review exposure risk:** if signs of unauthorized access or improper recipients exist, trigger incident response.
9. **Post-check:** add negative tests and schema reviews so the flaw does not recur.

If data was transferred to vendors, deleting in the primary system does not erase vendor copies. Address rights and duties per exact agreements, never relying solely on "the vendor will delete it".

## 15. Practical Scenario: Appointment Booking Platform

**Context:** A booking system has a Spring Boot API, web/mobile apps, PostgreSQL, notification service, logging, analytics, backups, and staging. Product wants completed appointment counts, confirmation alerts, and error support.

Initial design required full name, email, phone, date of birth, ID document number, and ID photo; the SDK also enabled session replay. That far exceeds ordinary booking requirements.

### 15.1. Purpose-Based Assessment

| Purpose | Data to Consider | Info Unneeded for This Purpose |
|---|---|---|
| Create appointment | Service ID, time slot, user ID if signed in | ID photo, continuous GPS |
| Send confirmation | One user-selected contact channel | Forcing both email and phone when one suffices |
| Error diagnostics | Error code, route template, latency, request ID | Raw request body, ID photo |
| Appointment count reporting | Date/week and aggregate counters | Email, phone number, personal notes |
| Support a special request | Description genuinely tied to the issue | Sensitive data outside support scope |

**Decision:** remove birth date, ID number, and photos from booking if no confirmed need exists; collect only the needed contact channel; configure session replay not to capture form data; bound free text; audit APIs and logs.

### 15.2. Redesigning the Flow

A better flow:

1. **Frontend** shows only service, time slot, and contact channel upon confirmation.
2. **Backend** enforces allowlisted DTO/request schemas, rejecting undeclared fields without echoing values.
3. **Notification service** receives only the chosen channel address and needed alert content.
4. **Observability** receives events with error codes/trace references, never raw form inputs.
5. **Analytics** receives aggregate figures; small groups are reviewed before sharing.
6. **PostgreSQL** stores only approved fields; access and retention are purpose-scoped.
7. **Backups/test** are inventoried; tests prefer mock data rather than copying production for convenience.
8. **Owner/security/privacy** review whenever adding fields, vendors, SDKs, or new purposes.

### 15.3. Acceptance Criteria

| Criterion | Expected Evidence |
|---|---|
| No removed fields remain on forms | UI tests across all steps |
| API refuses unapproved fields | Contract/negative tests for JSON, form-data, and nested objects |
| SDK records no sensitive inputs | Inspection of client network payloads |
| Gateways/logs/traces contain no excess values | End-to-end tests with synthetic marker strings |
| Data warehouse holds only reporting fields | Schema and data lineage checks |
| Legacy records assessed and handled | Purge tickets, evidence, related decisions |
| Backups and restores have plans | Rotation schedule and deletion re-application tests |
| New changes require review | Pull request/schema gates, owner, approval, and tests |

## 16. Testing That the System Does Not Over-Collect

**Checking "field is missing from UI" is insufficient.** Test crafted requests, legacy app versions, SDKs, error paths, and downstream sinks.

| Test | Action | Expected Result |
|---|---|---|
| Out-of-schema field | Send `identity_document_number` in JSON | Rejected/uncollected; value never echoed |
| Nested field | Send `extra_sensitive_field` inside nested object | Not silently accepted |
| Mass assignment | Send `is_admin` or `verification_state` | Not mapped onto entity/DB |
| Contact channel | Choose email and also send phone number | Backend enforces purpose-conditional field rules |
| Progressive collection | Abandon flow before confirmation | Does not collect fields needed only at later steps |
| Raw URL query | Send URL with mock test token | Absent from gateway/access logs |
| Authorization header | Send Bearer DEMO_ONLY | Absent from application logs, traces, collectors |
| Validation error | Send payload with mock sensitive data | Error response/logs do not reflect values |
| Library exception | Trigger error containing test parameter | Logs only error code/operation, never raw payload |
| Session replay | Fill form with identifiable test strings | Sensitive form inputs are not captured |
| Analytics SDK | Emit form events and user properties | Contains only allowlisted fields |
| Crash reporter | Trigger crash from booking screen | Never attaches form body or credentials |
| Metric labels | Submit multiple mock account IDs | Does not create labels by user ID/email |
| File upload | Upload image/PDF with unneeded test field | Bounded, warned, rejected, or handled properly |
| Partner webhook | Add out-of-contract field | New field neither saved nor forwarded |
| Queue/DLQ | Trigger event processing failure | Retry paths do not record stripped raw data |
| Warehouse | Build booking count report | Excludes emails/notes from metric dataset |
| Export | Request extra sensitive fields for analytics | Blocked due to wrong purpose/field scope |
| Staging/test | Spin up new environment | Does not copy excess production data |
| Retention | Old excess collection reaches processing limit | Deleted/retried/evidenced within scope |
| Backup restore | Restore snapshot containing legacy fields | Prevents reuse; re-applies deletion and new schema |
| SDK upgrade | Bump analytics/RUM version | Does not introduce new fields or collection paths |

Use recognizable **mock canary strings** in test environments and check at **final destinations**, not merely in frontend mocks. Never use real ID documents, credentials, or personal details for feature testing.

### 16.1. Measurement and Monitoring

Useful metrics:

- Percentage of fields with `purpose_id`, owner, rationale, and approval status.
- Number of unneeded fields removed from forms/APIs/SDKs per release.
- Percentage of endpoints with strict collection schemas and negative tests.
- Count of blocked requests carrying out-of-scope fields (without logging payloads).
- Percentage of SDKs and integrations audited for emitted data.
- Number of copies lacking data maps/retention or carrying retired fields.
- Count of test canaries appearing in unauthorized logs/traces/backends.
- Time from discovering excess data to halting intake and handling historical records.
- Percentage of purpose/field/recipient changes triggering reviews.
- Percentage of deletion/retention requests verified across related copies.

Never rely on "reduced form field count" as the sole metric. You can shrink a form while expanding SDK tracking; measure **the total scope of data the system actually ingests and transmits**.

## 17. Governance Responsibilities and Change Approvals

| Role | Responsibility |
|---|---|
| **Product/business owner** | Describe business outcomes and justify which fields are necessary |
| **Data owner** | Confirm purpose, field scope, sources, recipients, and lifecycle |
| **Privacy/legal/compliance** | Identify applicable conditions and obligations by context |
| **Security owner** | Assess risks from sensitive data, collection points, copies, and controls |
| **Engineering** | Design schemas, validation, DTOs, APIs, pipelines, retention, and tests |
| **Analytics/observability owner** | Collect only needed signals, configure SDKs, avoid sensitive payloads, limit vendors |
| **Data steward/catalog owner** | Maintain field–purpose inventory, classification, lineage, and change history |

### 17.1. When Must Collection Be Re-Evaluated?

- Adding a field or changing a field from optional to mandatory.
- Adding an SDK, session replay, crash reporter, or analytics platform.
- Adding an API, webhook, file upload, or vendor data source.
- Changing data usage purpose or recipient groups.
- Sending a dataset to AI/ML, a data warehouse, or a new party.
- Changing collection granularity, frequency, or prompt timing.
- Changing retention, deletion, backup, or test policies.
- Discovering excess sensitive data in logs, tickets, or copies.
- Schema changes where legacy clients keep sending disallowed fields.

For significant changes, pull requests should include a **field–purpose delta table**, privacy/security impact, tests, and reviewers. Approving a schema does not substitute for inspecting actual data emitted by SDKs and clients.

## 18. Common Mistakes

1. **Collecting early to keep in reserve.** Lacks a concrete purpose or real timing need.
2. **Counting only fields without examining granularity, frequency, timing, and recipients.**
3. **Using encryption to justify over-collection.** Encryption protects; it does not create necessity.
4. **Assuming optional fields need no governance.** Users can still submit sensitive details.
5. **Dropping fields on frontend while backend keeps accepting and storing them.**
6. **Binding requests directly to entities.** Risks mass assignment and out-of-scope fields.
7. **Logging raw requests on validation failure.** Rejected data still gets recorded.
8. **Forgetting SDKs, RUM, session replay, and crash reporters.** Collection occurs outside main forms.
9. **Overlooking gateways, proxies, WAFs, and collectors.** Data can be logged prior to API validation.
10. **Equating hashing with anonymization.** Data can still be linked or guessed.
11. **Using "AI later" as a collection purpose.** Fails concrete necessity assessment.
12. **Assuming extra data sent by partners is automatically authorized for use.**
13. **Enabling unbounded uploads for simple tasks.** Documents hold unexpected layers of data.
14. **Fixing only new data while ignoring historical records.** Excess persists in backups, exports, and BI.
15. **Auto-deleting without verifying retention obligations.** Can impair valid evidence or active requirements.
16. **Testing only happy business paths.** Lacking negative tests for prohibited fields.
17. **Confusing data labels with collection authority.** Even SECRET data must prove necessity.
18. **Not monitoring schema/SDK changes.** Collection scope silently expands.
19. **Using test systems as convenient raw storage.** Creates unneeded copies and access.
20. **Ignoring free-text fields.** Users can input out-of-scope details even without dedicated fields.

## 19. Practical Exercise: Removing Excess Sensitive Data Before Release

**Scenario:** A routine service-appointment app runs web, mobile, Spring Boot API, message broker, notification service, analytics, logging, and backups. Current design includes:

- `full_name`, `email`, `phone_number`.
- `appointment_time`, `service_id`, `appointment_location`.
- `date_of_birth`, `identity_document_number`.
- `exact_gps_location`, `free_text_notes`, `photo_attachment`.
- `payment_token_reference`, `request_id`.

Product wants to: book appointments, send confirmations, show monthly completed counts, and handle error tickets. An analytics SDK auto-captures URLs, form actions, and user properties; the API currently allows arbitrary extra fields; the gateway may log request queries.

**Requirements:**

1. List **separate purposes** per function. For each purpose, mark necessary, conditionally optional, and unneeded fields.
2. Assess preliminary categories and sensitivity of fields; explain why **sensitivity does not independently decide necessity**.
3. Design a field–purpose table with owner, rationale, collection timing, granularity, recipients, and retention reference.
4. Propose a **progressive collection** flow: ask contact only when confirmation is needed; avoid unneeded proof during service discovery.
5. Design API DTOs/schemas refusing `date_of_birth`, `identity_document_number`, or exact GPS when purposes do not require them.
6. Write pseudocode safely handling unknown fields without echoing values in error responses or logs.
7. Explain how to inspect whether analytics/RUM/session replay SDKs, proxies, and crash reporters auto-collect.
8. Propose how to generate monthly count reports without passing user identities to analytics; consider small-group risks.
9. Design handling if users enter ID numbers in `free_text_notes` or upload photos containing out-of-purpose info.
10. Plan remediation for **previously collected excess data** across logs, queues, vendors, warehouses, exports, staging, and backups.
11. Write at least ten negative/integration tests covering nested fields, mass assignment, query strings, log validation, SDKs, webhooks, DLQ, and restores.
12. Propose a dashboard tracking blocked excess fields, approved schema rates, retention errors, and remediation time.

**Solution Guidance:** Routine appointment booking does not automatically require ID document photos or exact birth date, though specialized business steps may carry distinct requirements that must be assessed in context. Email or phone can be collected per the user's chosen contact channel. Monthly dashboards should receive aggregate data. APIs must reject or safely drop out-of-contract fields without letting them reach logs or side pipelines. If over-collection already happened, stop generation, verify obligations, and handle copies across the full lifecycle.

**Key Takeaway:** *Do not collect excess sensitive information* is a design-time data reduction principle: **accept only fields necessary for a specific purpose, at the needed granularity and timing, sent to the right processors**. Minimization must be enforced simultaneously across forms, APIs, SDKs, gateways, uploads, logging, and integrations—never merely hiding a field in the UI or encrypting data after receipt. For truly necessary data, continue applying classification, purpose limitation, authorization, masking, retention, deletion, and copy testing.
