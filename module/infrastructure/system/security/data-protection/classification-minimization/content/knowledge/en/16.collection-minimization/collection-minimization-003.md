# Minimal Form Fields – Designing Forms That Collect Only Truly Necessary Data

**Minimal form fields** is the practice of designing forms so that **every field requested, displayed, accepted, and stored has a clear purpose, is necessary for the current action, and captures only the level of detail sufficient to fulfill that purpose**. This is a practical control of **data minimization at collection time**: reducing data from the start rather than collecting broadly and hoping to delete, mask, or restrict access later.

For example, the "Report Delayed Order" feature of an e-commerce platform only needs to know which order has an issue and how to respond appropriately. If the buyer is already signed in and the account is linked to the order, the form usually **does not need to ask again for full name, email, phone number, home address, or identity document photos**. Such data may exist in another system for delivery or verification purposes; it does not automatically become a field to collect in every form.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, minimal form design directly connects **field inventory, sensitivity labeling, purpose definition, and sharing boundaries** with masking, access control, retention/deletion, and protecting logs, caches, exports, copies, and test data across the entire lifecycle.

> **Core Principle:** Never ask for a data field merely because "it might be needed later", because another system stores it, or because a template form happens to include it. Every field must pass the test of **necessity – purpose alignment – sufficient granularity – right timing – right recipients**.

## 1. What Risks Does Form Minimization Address?

A form is where data first enters the system or gets copied from another source. One unnecessary field creates multiple consequences:

| Consequence | Example | Problem Created |
| --- | --- | --- |
| **Over-collection** | Asking date of birth on a delivery status alert signup form | Cannot prove necessity for the current purpose. |
| **Expanded exposure surface** | Asking both email and phone when replies are only sent in-app | Adds sensitive data requiring authorization, encryption, and export controls. |
| **Data duplication and update errors** | Re-entering address across multiple forms without a clear SoR | Copies may diverge or persist after the user updates their information. |
| **Out-of-purpose sharing** | Warranty form collects recipient's alternate contact and pushes it to marketing | Information is used outside the original collection reason. |
| **Complex retention** | Identity documents uploaded despite serving no business need | Forces unnecessary protection, inventorying, erasure handling, and backups. |
| **User friction** | Support form requires 15 mandatory fields when only order ID and bug description are needed | Increases input errors and drives users to enter fake values. |
| **Free-text risks** | An unguided "Additional notes" field where users paste passwords or tokens | The system receives unexpectedly sensitive data. |

**Minimization does not always mean the fewest possible fields in absolute count.** A form needing one extra field to verify the right recipient, validate permissions, or prevent sending data to the wrong address can be justified if purpose and risk are evaluated. The criterion is **the least data still sufficient to be safe and fulfill the purpose**, not a contest to shrink the number of input boxes.

## 2. Minimal Form Fields Differ from Optional Fields, Masking, and Retention

A form with few required fields is not necessarily minimal if optional fields still collect excessive data or the frontend silently sends hidden data.

| Concept | Question | Example | What It Cannot Replace |
| --- | --- | --- | --- |
| **Collection minimization** | Does this field need to be accepted for the current task? | Removing date of birth from a general support request form | Cannot be replaced by merely switching the field to optional. |
| **Required/optional** | Must the user provide or can they skip the field? | Reply email is required only when email channel is selected | Optional still requires a purpose and usage limit. |
| **Conditional collection** | Collect only when a business condition occurs? | Ask for a new delivery address only when redelivery is needed | Should not show every field upfront. |
| **Progressive disclosure/collection** | When should information be requested? | Ask for phone number only when selecting delivery requiring a call | Do not collect data early and hide the field. |
| **Masking** | When displaying, how many characters should be shown? | Displaying c***@example.test | Full data was still collected and stored at the source. |
| **Redaction/anonymization** | Can existing data be removed or transformed? | Dropping email from a report | Does not justify over-collection from the start. |
| **Retention** | How long is data kept and when is it deleted? | Deleting drafts or temp files once purpose ends | Does not make unnecessary collection legitimate. |

**Hiding a field with CSS is not minimization.** The value may still sit in the DOM, get autofilled by the browser, be transmitted in the request, or be captured by SDKs. **Merely marking a field optional** is also insufficient if the system defaults, reads, or stores values the user did not need to supply.

## 3. Start from Purpose and Business Step, Not Database Schema

A common mistake is building a form by listing every column of the customer table and deciding which ones to mark required. A better approach is **sketching each user task first**, then choosing the minimum information to complete the task.

### Questioning Process

1. **What is the task?** Is the user registering an account, submitting a support request, arranging delivery, receiving an invoice, or recovering access?
2. **What outcome must be achieved?** Creating a ticket, confirming an order, replying to a message, or dispatching a parcel.
3. **Which decisions require data?** For example, identifying the exact order, reply channel, and delivery conditions.
4. **Is a trusted data source already available?** If the user is signed in, can accountRef and order permission checks replace re-entering email?
5. **Is there a less sensitive alternative?** A reference ID instead of full email, province/city instead of street address, verification status instead of document photos.
6. **What precision is needed?** Regional reporting does not need house numbers; home delivery may need the full address.
7. **Is the field truly needed right now?** If only some users request redelivery, ask for the relevant details when that branch is selected.
8. **Who will read it and for how long?** Do not approve a new field without defining recipients, permissions, retention, and deletion path.

If there is no concrete explanation for a field, **remove or defer collection** until an approved use case exists.

### Purpose-Based Comparison Examples

| Form / Task | Usually Needed Data | Usually Unneeded at This Step |
| --- | --- | --- |
| **Submit ticket while signed in** | Order ID or topic, issue type, minimal description, appropriate reply channel | Date of birth, home address, document photos, all old phone numbers |
| **Subscribe to informational emails** | Target email and preference selections tied to notification types | Delivery address, official ID numbers, purchase history |
| **View estimated shipping cost** | Origin/destination area sufficient to price, parcel type | Recipient name and house number before order creation |
| **Place physical delivery order** | Recipient name/address and contact channel if truly needed for delivery | Unrelated details such as gender or emergency contact |
| **Monthly ticket count report** | Period, ticket category, and count | Email, phone number, full ticket text |
| **Account recovery** | Recovery channel identifier or policy-registered method | Forcing users to supply mass personal data merely for weak matching |

These examples are **design directions**, not assertions that every system has identical requirements. Information needed for fraud prevention, specific obligations, or verification may vary by context; in such cases, explain and scope it clearly.

## 4. Field Inventory: Every Field Must Have a Decision Record

Before implementing a form, create a **field inventory** to review necessity, sensitivity, and operational impact.

| Attribute | Questions to Answer |
| --- | --- |
| **fieldId / API property** | Does the field have a stable identifier, unambiguous from other fields? |
| **Business purpose** | Which specific task does the field serve; which purposeRef is approved? |
| **Necessity justification** | Why can the purpose not be met with less data or an existing source? |
| **Collection trigger** | Needed immediately, only on a chosen branch, or in a special situation? |
| **Required rule** | Required for whom, under which conditions, and are suitable alternatives available? |
| **Data category & sensitivity** | CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, free-form document, contextual sensitivity? |
| **Precision / granularity** | City, full address, full date, month/year, or boolean status needed? |
| **Source of record** | Does the form create a new SoR or reference a value from an existing SoR? |
| **Recipients & access** | Which services, people, and vendors receive the data? |
| **Storage & retention** | Where stored, which event starts the clock, and what copies exist? |
| **Validation & misuse risks** | Necessary checks and risks of users entering unexpected data? |
| **Owner & review status** | Who approved the field and who updates it when purposes change? |

Example decision table for the "Report Delivery Delay" form when signed in:

| Proposed Field | Decision | Rationale |
| --- | --- | --- |
| orderRef | **Needed** | Identifies exact order; verified against accountRef on backend. |
| issueType | **Needed** | Routes issue category; allow selection only from defined codes. |
| detail | **Conditional/Limited** | Request description only when error code is insufficient; instruct not to enter secrets. |
| replyChannel | **May be needed** | Only when user chooses an out-of-app reply. |
| contactEmail | **Do not collect by default** | Can resolve via SoR after checking permissions and purpose. |
| mobilePhone | **Do not collect by default** | Unneeded if replying via app/email. |
| homeAddress | **Remove** | Does not serve routine delay-ticket creation. |
| identityDocument | **Remove** | No collection rationale for this task. |
| emergencyContact | **Remove** | Unrelated third-party data. |

This decision must be updated under change control if new workflows are added. For instance, a **redelivery** branch may require confirming a delivery address, yet that does not justify collecting everyone's address on a routine ticket form.

## 5. Necessity Test for Each Field

Saying "the data helps user experience" is insufficient. Evaluate **necessity relative to the defined purpose**, lower-data alternatives, and the consequence of removing the field.

A practical question set:

1. **If this field is removed, can the task still be completed?** If yes, stronger justification is needed to keep it.
2. **Can data derived from transaction state or references be used?** For example, orderRef instead of re-entering email and address.
3. **Can it be collected at lower granularity?** Age instead of full birth date; province/city instead of street address, where appropriate.
4. **Can it be asked later?** Ask for a phone number only when the user requests a callback.
5. **Does the value need to be stored?** A value may only need checking at processing time, not persistent storage of the original.
6. **Does the field create derivative processing burdens?** Merely accepting document photos forces virus scanning, storage, OCR, and deletion pipelines.
7. **Does it affect third parties?** Details of alternate recipients or emergency contacts require separate review.
8. **Can users be protected with lower-data options?** For instance, verifying authorization via signed-in session and in-app actions instead of static security questions.

**The output of a necessity test** is not just keep/remove. It can be **KEEP**, **REMOVE**, **CONDITIONAL**, **DERIVE_FROM_TRUSTED_SOURCE**, **REDUCE_PRECISION**, **PROCESS_WITHOUT_PERSISTING**, or **PENDING_REVIEW** when evidence is lacking. Each conclusion must record owner and reason.

Do not use an arbitrary quota such as "maximum five fields per form": tasks and contexts differ, so a field-count cap cannot substitute for purpose analysis.

## 6. Progressive Collection and Conditional Forms

**Progressive collection** collects the right information at the moment it is actually needed instead of gathering everything in step one. **Conditional collection** reveals fields only when the user enters a justified business branch.

~~~mermaid
flowchart TD
    A["Signed-in user selects Report Order Issue"] --> B["Select orderRef and issue type"]
    B --> C{"Issue type?"}
    C -->|Delivery delay| D["Create ticket and reply in-app"]
    C -->|Request redelivery| E["Check existing delivery info via SoR"]
    E --> F{"Need to update address for redelivery?"}
    F -->|No| G["Confirm active address"]
    F -->|Yes| H["Ask only address fields needing change"]
    C -->|Request callback| I["Check permitted phone channel"]
    I --> J{"Need a new number?"}
    J -->|Yes| K["Ask new number and verify when needed"]
    J -->|No| L["Use existing channel reference"]
    D --> M["Store minimal purpose-scoped payload"]
    G --> M
    H --> M
    K --> M
    L --> M
~~~

### Pitfalls to Avoid During Implementation

- Do not preload sensitive values for all branches into the browser and merely hide them in the UI.
- Do not use multi-step forms as an excuse to save **full raw drafts** on every Next click.
- Do not require users to provide a "backup" phone number without a clear usage scenario.
- If a value already exists in an SoR, **display a masked value or status** for user confirmation rather than returning cleartext to every screen.
- Do not collect sensitive information from users before verifying whether the task itself is permitted to proceed.
- When a user cancels a flow, maintain a cleanup policy for form drafts, temp uploads, pre-signed URLs, and session caches.

Deferring collection is helpful provided **it does not omit information needed for safety**. For example, if recipient verification is required before handing over sensitive data, perform that check at the appropriate moment rather than skipping it merely to reduce fields.

## 7. Required, Optional, and Default Values Must Be Meaningful

A field marked **required** should reflect real business conditions, not database schema convenience. An **optional** field also needs a clear purpose and handling rules, never auto-collected just for future analytics.

### Contextual Requirements

| Scenario | Reasonable Required Example | Inappropriate Required Example |
| --- | --- | --- |
| Receive email notifications | Verified email/channel if no suitable SoR exists | Phone number and date of birth. |
| Physical delivery | Address detailed enough to deliver | Social media handle, shopping preferences. |
| Account signup for in-app use only | Attributes needed to create account identity per design | Home address at signup before any delivery exists. |
| Submit ticket while signed in | Issue type and order/ticket reference when needed | Re-entering account info already authenticated by backend. |

**Default values** must be reviewed because they can cause unintended collection or usage. For example, pre-checking an option for a different contact purpose cannot be treated as valid proof for every requirement; rules depend on applicable policies and frameworks.

A form must not make skipping an optional field harder than filling it out, nor use misleading wording to nudge users into providing unnecessary data.

## 8. Choosing Sufficient Data Granularity

Needing a **category of data** does not mean collecting the **highest precision** of that category.

| Need | Usually Sufficient Data | Potentially Excessive Data |
| --- | --- | --- |
| Group orders by area | City/region | Street name, house number, exact coordinates |
| Check age eligibility under specific conditions | Eligibility verification result or age range when suitable | Storing copies of ID documents and full birth date if unneeded |
| Send in-app notifications | accountRef/notificationRef | Email and phone on every request |
| Identify selected channel | contactPointRef + channel | Returning full phone number/email to frontend |
| Summarize delivery errors | Error code, count, period | Recipient name, full address, ticket text |
| Reconcile verified accounts | Verification state and source/validity | Retaining used passwords or OTP codes |

**Hashing or tokenization does not automatically lower risk enough to drop controls.** Hashes of email or phone numbers can be guessed or linked; contactPointRef can trace back to a real person in the SoR. Transformed data still requires assessing category, sensitivity, recipients, and retention.

In some cases, **higher precision is necessary** (such as coordinates for rescue dispatch or detailed street addresses for delivery). Decisions must tie to purpose and usage scope, not assume every form in the application needs the same precision.

## 9. Designing API Contracts: Accept Only Approved Fields

**The frontend is not a trust boundary.** Callers can craft manual requests, add hidden fields, or tamper with system values. The backend must validate allowed fields, data types, purpose, resource authorization, and business conditions.

### Example Over-Collecting Request

~~~json
{
  "orderRef": "ORD-204",
  "issueType": "DELIVERY_DELAY",
  "contactEmail": "person@example.test",
  "phone": "+84xxxxxxxxx",
  "homeAddress": "<full-address>",
  "birthDate": "1990-01-01",
  "identityDocument": "<identity-document>",
  "replyChannel": "IN_APP"
}
~~~

If the task only needs to create a ticket, the API should not accept and store extra fields even if the UI does not display them.

### Minimal Contract by Purpose

~~~json
{
  "orderRef": "ORD-204",
  "issueType": "DELIVERY_DELAY",
  "replyChannel": "IN_APP"
}
~~~

For the callback branch, the schema can allow an approved phone reference or a new number conditionally. However, **never put every field into one large DTO and trust the frontend to send only needed fields**.

### Pseudocode for Allowlist Checking and Mass-Assignment Prevention

~~~text
function createDeliveryIssue(actor, submittedBody):
    assertAuthenticated(actor)
    purposeRef = "SUPPORT_RESOLUTION"

    allowlist = ["orderRef", "issueType", "replyChannel", "detail"]
    rejectUnknownFields(submittedBody, allowlist)
    validateTypesSizesAndEnums(submittedBody)

    order = trustedOrderService.findAuthorizedOrder(
        actorRef = actor.reference,
        orderRef = submittedBody.orderRef
    )
    if order is null:
        deny("ORDER_NOT_ACCESSIBLE")

    if submittedBody.replyChannel == "PHONE":
        assertAllowedCallbackWorkflow(actor, order)
        channelRef = trustedContactService.resolveAuthorizedChannel(
            actorRef = actor.reference,
            purposeRef = purposeRef,
            channelType = "PHONE"
        )
    else:
        channelRef = resolveMinimalReplyChannel(actor, purposeRef)

    detail = validateAndLimitFreeText(
        submittedBody.detail,
        requiredForIssueType = submittedBody.issueType
    )

    ticket = ticketService.create({
        orderRef: order.reference,
        accountRef: actor.accountReference,
        issueType: submittedBody.issueType,
        replyChannelRef: channelRef,
        detail: detail
    })

    safeAuditEvent("SUPPORT_ISSUE_CREATED", ticket.reference, purposeRef)
    return { "ticketRef": ticket.reference, "status": ticket.status }
~~~

This pseudocode illustrates **rejecting out-of-schema fields**, not accepting client-supplied accountId, and not binding request values directly onto wide-privilege entities. Real systems also need abuse prevention, file controls, CSRF protection where applicable to the auth mechanism, rate limiting, input validation, and resource authorization.

### Reject or Ignore Unknown Fields?

**Rejecting fields outside the allowlist** helps catch API clients sending excess data and contract violations. Cases may exist where harmless attributes must be ignored for compatibility, but that must be an intentional rule ensuring **no storage, no logging, and no forwarding to events or analytics**. Do not silently accept arbitrary properties out of habit.

## 10. Frontend: Do Not Create Indirect Collection

A form may show only three inputs, yet the browser, form library, analytics SDK, error tracker, or support chat widget may still collect additional data from the page and requests.

| Silent Collection Source | Example | Mitigation |
| --- | --- | --- |
| **Auto-capture analytics** | Sending input values, names, or emails on click events | Send only needed events and metadata; configure to exclude sensitive fields. |
| **Session replay** | Recording form entries, keystrokes, or document images on screen | Disable or properly mask regions; inspect actual recordings and vendor handling. |
| **Error reporting** | Attaching full request body to bug reports | Record only error type, route template, correlationId; no payloads. |
| **Browser autofill** | Auto-populating email, phone, or address into hidden fields | Do not render unneeded fields; verify submission conditions and permitted values. |
| **Query string/URL** | Putting email or phone number in the URL path | Use non-revealing reference IDs; keep secrets out of URLs. |
| **Form draft/local storage** | Auto-saving full address/files to restore on reload | Save only when needed; limit content, expiry, and cleanup. |
| **Clipboard/file preview** | Copying or rendering entire user-uploaded documents | Restrict permissions, temp memory, and lifetime; handle previews safely. |
| **Third-party widget** | Form embedded in a plugin capturing typed inputs | Audit scripts and recipients; grant only needed permissions and purposes. |

**UI masking does not substitute for disabling auto-capture or filtering requests.** If an SDK captures raw values before the field is masked, data may already have been sent to the vendor. Test outgoing data flows, not just UI screenshots.

## 11. Free Text and Uploads: "One Field" Can Still Hold Lots of Data

Description and upload fields are often the hardest places for data minimization because users can supply **any content**.

### Free-Text Fields

Do:

1. Use structured choices (`issueType`, `reasonCode`) whenever sufficient for business logic.
2. When free-form description is needed, show **clear guidance on what should and must not be submitted**, such as not entering passwords, OTP codes, or document details when unrequested.
3. Bound length to actual need, without treating character limits as a secret-detection mechanism.
4. Apply approved unexpected-content handling; do not automatically feed all content into logs and search indexes.
5. For accidentally entered highly sensitive content, have workflows to restrict access, redact/delete, and handle incidents when needed.

### File Uploads

A file field can hold ID photos, customer spreadsheets, scanned PDFs, nested ZIPs, or screenshots containing tokens. Before enabling uploads, answer:

- **Is a file truly needed**, or are transaction ID and error description enough?
- Which branches are permitted to upload files, and which **formats/sizes** must be supported?
- Which **staging area** holds the file, who can view it, and when is it moved to primary storage?
- Is there safe scanning and handling of embedded content/malware without executing untrusted content?
- Is OCR/preview needed; where is extracted data stored and for how long?
- When the user abandons the form, how are **temp uploads, thumbnails, OCR outputs, and retries** cleaned up?
- Who can access the file after the ticket closes and when must it be deleted?

Do not push every file by default to an external OCR/AI service just for "input checking". That is a new data transfer flow requiring purpose, recipients, permissions, and retention.

## 12. Form Fields and Data Classification: Labels Do Not Make Excess Data Necessary

Form minimization and classification complement each other:

- **Category** tells what group a field belongs to, e.g., CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FINANCIAL_DATA, FREE_TEXT.
- **Sensitivity** describes impact upon disclosure or misuse, e.g., INTERNAL, CONFIDENTIAL, RESTRICTED per approved matrix.
- **Purpose** defines the reason for collection/use.
- **Collection decision** answers whether the field should be requested at this step.
- **Handling/retention policy** defines protection and duration once validly collected.

| Field | Illustrative Category | Contextual Sensitivity | Decision for Support Form |
| --- | --- | --- | --- |
| issueType | TRANSACTION_DATA | INTERNAL or higher depending on linkage | Needed for routing. |
| orderRef | TRANSACTION_DATA/IDENTITY_DATA depending on linkage | CONFIDENTIAL if traceable to profile | Needed, but check authorization and do not use guessable IDs as auth proof. |
| contactEmail | CONTACT_DATA | Typically protected as CONFIDENTIAL when tied to a person | Do not ask again if suitable channel exists in SoR. |
| customerMessage | FREE_TEXT | Can contain unexpected sensitive types | Ask only when option codes are insufficient, with guidance and limits. |
| identityDocument | IDENTITY_DATA/DOCUMENT_ATTACHMENT | Potentially RESTRICTED | Do not collect for routine delay inquiries. |
| Accidentally pasted accessToken | AUTH_SECRET | RESTRICTED per illustrative policy | Prevent/reduce storage; assess incident; never accept as a normal field. |

A field labeled RESTRICTED must be strictly protected **if there is a reason to collect it**. Yet the best approach for a form that does not need it is usually **not collecting it**. Conversely, a PUBLIC label does not mean permission to collect from everyone for any purpose.

## 13. Form Spec Metadata and Decision Records

Field requirements can be managed as artifacts reviewed alongside API schemas and data catalogs. The following YAML example is **not ready-to-run configuration for a specific framework**, but describes the design:

~~~yaml
formSpec:
  formId: DELIVERY_ISSUE_REPORT
  version: "2.0"
  ownerTeam: support_product
  processingPurposeRef: SUPPORT_RESOLUTION
  authenticationRequired: true
  collectionPolicyRef: MINIMAL_FORM_COLLECTION_V2
  approvalState: APPROVED

  fields:
    - id: orderRef
      requiredWhen: ALWAYS
      source: USER_SELECTION
      categoryRefs: [TRANSACTION_DATA]
      precision: OPAQUE_ORDER_REFERENCE
      necessityReason: "Bind ticket to verified order"
      serverSideAuthorizationRequired: true

    - id: issueType
      requiredWhen: ALWAYS
      source: USER_SELECTION
      allowedValues: [DELIVERY_DELAY, REDELIVERY_REQUEST, OTHER]
      necessityReason: "Route processing flow"

    - id: detail
      requiredWhen: ISSUE_TYPE_OTHER
      source: USER_INPUT
      categoryRefs: [FREE_TEXT]
      maxLengthPolicyRef: SUPPORT_DETAIL_SIZE_LIMIT
      necessityReason: "Supplement info when issue type alone is insufficient"

    - id: replyChannel
      requiredWhen: EXTERNAL_REPLY_REQUESTED
      source: USER_SELECTION
      allowedValues: [IN_APP, EMAIL, PHONE]
      necessityReason: "Select appropriate reply channel"

  prohibitedDirectCollection:
    - birthDate
    - identityDocument
    - emergencyContact
    - homeAddress

  backend:
    requestAllowlistEnforced: true
    rejectUnknownFields: true
    accountRefFromAuthenticatedSession: true
    dataOwnerReviewRef: FIELD_NECESSITY_REVIEW_007

  downstream:
    allowedConsumerRefs: [support-service]
    retentionPolicyRef: SUPPORT_TICKET_RETENTION
    auditPolicyRef: SUPPORT_FORM_AUDIT
    telemetry: AGGREGATED_NO_RAW_INPUT

  reviewTriggers:
    - new_form_field
    - new_processing_purpose
    - new_external_recipient
    - change_of_authentication_flow
    - new_upload_capability
~~~

This illustrative sample shows that **approved fields have owners and necessity rationales**. Keeping a flag `approved=true` without actual evaluation is insufficient. For conditional fields, the backend must compute conditions from authenticated data rather than trusting a client-declared condition value.

### What Needs Versioning When Changing a Form?

- **Form spec/schema version:** field set, required conditions, and data types.
- **Collection policy version:** necessity criteria, precision reduction rules, and processing scope.
- **Label vocabulary/assignment version:** label semantics and asset re-evaluation with new data.
- **Handling/retention policy version:** safeguards and duration by purpose/record type.
- **API/event contract version:** whether producers and consumers understand the new payload.

Changing an optional field to required can **increase mandatory data collection**; it must be reviewed like a purpose and risk change, not merely a UI tweak.

## 14. Do Not Turn Validation into an Excuse to Collect More Data

**Validation** verifies validity of data that needs collection, but should not expand collection beyond purpose.

For example:

- If verifying an email is needed, use a secure challenge flow; do not automatically demand both phone number and home address.
- If a shipping address has a formatting error, ask only for the address component needed for delivery, not date of birth.
- If an order ID is invalid, check permissions and authoritative sources rather than arbitrarily demanding an ID document photo "to be sure".
- If a user skips an optional field, the system should not infer and store another sensitive value as a substitute without justification.

### Necessary Backend Checks

| Check | Purpose | Caution to Avoid Over-Collection |
| --- | --- | --- |
| **Schema allowlist** | Block out-of-contract data | Do not automatically store unknown fields in JSON metadata. |
| **Type/format/size** | Reduce errors and abuse | Do not use format rules to create unneeded extra fields. |
| **Authorization** | Ensure actor can act on order/ticket | Derive identity from authenticated session; do not uselessly re-ask sensitive data. |
| **Conditional rule** | Accept fields only for valid branch | Do not let clients toggle privileged branches via arbitrary flags. |
| **Content safety** | Limit malicious files and unexpected data | Protect parser pipelines; do not duplicate content for debugging. |
| **Purpose/recipient constraint** | Block misuse and excess transmission | Do not emit entire objects to events/analytics. |
| **Storage/retention** | Store only approved data for needed duration | Do not store full raw requests in audit tables. |

**Mass assignment/overposting** occurs when the backend automatically binds all request properties onto an entity, including properties absent from the UI or that the user is unauthorized to modify. Minimal forms must be enforced server-side alongside authorization, not just via screen design.

## 15. Post-Submit Data Flow: Do Not Let Excess Fields Return via Copies

Reducing form fields is the first step. A minimal request can still expand if internal APIs return full entities, events carry excessive properties, or logging captures payloads.

~~~mermaid
flowchart LR
    U["User enters approved fields"] --> F["Conditional frontend form"]
    F --> A["API allowlist + auth + purpose check"]
    A --> S["SoR: only task-serving fields"]
    S --> E["Minimal event DTO"]
    E --> C["Authorized consumer"]
    A --> L["Audit metadata without raw input"]
    S --> I["Scoped index / cache with separate TTL"]
    S --> B["Backup aligned with source lifecycle"]
    C --> R["Retention + delete propagation"]
    I --> R
    B --> R
~~~

For each arrow, document **transmitted fields, recipients, purpose, required timing, labels, permissions, and deletion method**. If the support service only needs order ID and issue category, events should not automatically carry full contactEmail, address, and purchase history simply because they exist on the SoR entity.

### Logs and Observability

~~~json
{
  "event": "support_form_submitted",
  "formVersion": "2.0",
  "purposeRef": "SUPPORT_RESOLUTION",
  "ticketRef": "T-381",
  "issueType": "DELIVERY_DELAY",
  "result": "ACCEPTED",
  "correlationId": "req-c03"
}
~~~

No email, phone number, address, or description text appears in this event. Ticket ID and correlationId can still link back to a real person, so logs still require appropriate labels, permissions, and retention.

### Drafts, Caches, Retries, and Backups

- Form drafts should store only fields needed to resume work, with expiry and cleanup on cancellation.
- Queues/retries/DLQs must restrict payloads; do not retain full uploaded files or entire forms when references suffice.
- Search indexes should not full-text index form data if search does not require it.
- File exports, BI reports, or test copies must be evaluated by actual content, not environment name.
- Backups are protected and lifecycle-managed separately; on restore, reconcile completed modification/deletion requests.

## 16. Retention and Deletion for Validly Collected Fields

Even when a form is minimal, received data still needs a **retention policy** based on purpose, record type, obligations, and clock-start events.

| Data | Illustrative Lifecycle | Verification Criteria |
| --- | --- | --- |
| **Ticket details** | Serves resolution and request tracking | Ticket state, support record policy, related obligations. |
| **Contact channel snapshot** | Needed only if reply/coordination truly requires it | When channel changes or ticket closes, is retaining the snapshot still justified? |
| **Redelivery address** | Serves selected redelivery branch | Are there remaining delivery duties, disputes, or approved obligations? |
| **Temp file upload** | Exists during submission/processing | On user cancel, upload failure, or completion, how is cleanup performed? |
| **Audit event** | Proves the action occurred | Can store minimal metadata, with a different duration than original payload. |
| **Test sample** | Only for testing specific scenarios | Prefer synthetic; if real data is used, require separate permissions, duration, and deletion. |

**Sensitivity labels do not independently determine retention period.** A CONFIDENTIAL field may need immediate deletion once purpose ends or longer retention under defined obligations. Do not apply rigid rules like "keep all emails for one year" without basis.

When deleting, consult the data map to handle SoR, caches, indexes, exports, queues/DLQs, logs, recipients, backups, and test copies under their respective policies. **Do not claim data vanished everywhere** if destinations remain unreconciled or backups have not reached expiration.

## 17. Measuring and Testing Minimization Effectiveness

Do not merely count UI fields: prove removed fields **do not slip into APIs, storage, events, or vendors**.

| Test Case | Expected Result |
| --- | --- |
| Create ticket while signed in | Does not require re-entering contact data when in-app reply suffices. |
| Submit extra homeAddress/birthDate in request | Backend rejects or safely drops per contract; strictly never stores or forwards. |
| Select callback branch | Only then resolves or requests phone per policy. |
| Do not select callback | Phone is not collected merely because frontend has a hidden field. |
| Form with optional free text | Can be left blank if unneeded; does not auto-generate content or store placeholders as real data. |
| Paste fake token into free text | Not printed to logs/error trackers; applies unexpected-content workflow. |
| Cancel upload or close tab | Temp files and previews cleaned per policy; sweeper handles crashes. |
| Enable analytics/session replay | Does not capture raw input, PII, or file uploads; verify actual data sent to SDK. |
| Emit event from ticket | DTO does not automatically include email, address, or text outside consumer need. |
| Export count report | Exports only appropriate metrics; never includes contactEmail or customerMessage. |
| Ticket view permission revoked | APIs and export paths cannot be bypassed via another endpoint. |
| User changes contact channel | Valid copies/queues are reviewed for update; does not send to old channel by mistake. |
| Purpose or retention expires | Source and copies handled with reconciled results. |
| Copy data to test | Do not auto-downgrade labels; prefer synthetic; govern any exceptions. |

### Useful Metrics

- **Field necessity coverage:** percentage of fields with purposeRef, reason, owner, and review state.
- **Required field ratio:** required ratio per business branch, used as an evaluation signal rather than a standalone target.
- **Unknown/extra field rejection:** count of requests sending out-of-schema data.
- **Hidden-field transmission:** count of undisplayed fields still received or sent.
- **Excess payload detection:** count of APIs/events/exports containing fields outside purpose allowlists.
- **Draft/upload cleanup:** count of expired temp artifacts and failed cleanup jobs.
- **Third-party data flow:** count of SDKs/providers receiving form data and approval status.
- **Deletion/retention outcome:** count of unhandled or unverified copies.
- **Form completion/error:** helps spot excessive requirements causing drop-offs, though does not replace necessity testing.

Do not feed full user inputs into monitoring just to measure minimization. Use field IDs, data categories, counts, statuses, and rejection reasons.

## 18. Common Mistakes

| Mistake | Why It Is Incorrect | Fix |
| --- | --- | --- |
| Form has few required fields, so it is minimal | Optional and hidden fields can still over-collect | Review all fields/SDKs/requests by purpose. |
| DB column exists, so let users fill it in | Schema does not prove necessity at the task | Design use cases and necessity decisions first. |
| Hiding field with CSS means not collecting | DOM/requests/analytics may still carry the value | Do not load/initialize/submit unneeded fields. |
| Collecting all contact points "for flexibility" | Creates extra copies and risk of off-purpose outreach | Resolve only the appropriate channel when needed. |
| Saving raw requests for debugging | Recreates PII and token stores in logs | Use structured audits without payloads. |
| Client enforces full schema | Can overpost privileged fields or excess data | Backend allowlist, validation, and authorization. |
| Free text is one field so low risk | Can hold many types of secrets | Guide, bound, and handle unexpected content. |
| Making file upload optional is enough | Users can still send unneeded documents | Enable uploads conditionally; limit formats and cleanup. |
| Hashing email eliminates personal data | Can still be linked or guessed | Evaluate identifiability and purpose. |
| Masking after storage justifies initial collection | Raw data already exists in SoR and copies | Ask less; do not store if unneeded. |
| Only frontend needs to determine required | Clients can alter conditions or bypass | Backend verifies business branch. |
| Using production data for test saves effort | Creates off-purpose sensitive copies | Prefer synthetic data; govern exceptions. |
| High label means keep long | Label reflects protection, not duration | Retention by purpose, obligations, and records. |
| Deleting only from primary table | Caches, queues, indexes, temp files hold copies | Data map and reconciled delete propagation. |

## 19. Practical Scenario: Streamlining a Warranty Registration Form

A system has a "Warranty Support Request" form with these fields:

~~~text
required:
  fullName
  birthDate
  contactEmail
  mobilePhone
  homeAddress
  productSerial
  purchaseDate
  issueDescription
  identityDocumentImage
  emergencyContactPhone

optional:
  preferredContactChannel
  additionalAttachment

hidden:
  accountId
  marketingPreference
  allSavedAddresses

telemetry:
  sessionReplay = enabled
  errorLogger = logs_request_body
~~~

Assume the user is already signed in, the product is already linked to the account, and the initial purpose is solely **recording a warranty eligibility check request and scheduling a reply**. If mailing the product is later required, the app opens a separate shipping intake branch.

### Requirements

1. Group fields into **KEEP, REMOVE, CONDITIONAL, DERIVE_FROM_SOR, PENDING_REVIEW** and explain.
2. Construct a minimal API payload for the request creation step.
3. Propose how to collect address/contact channel **on the right branch and at the right time**.
4. Identify risks from hidden fields, session replay, error logger, and attachments.
5. Record inventory metadata for three key fields and evaluate contextual labels.
6. Design tests proving no excess fields remain across frontend, backend, events, logs, caches, and test environments.
7. Define retention/deletion paths after the request is resolved.

### Suggested Solution

**Step 1 – Field Evaluation.** productSerial may be needed as an account-linked productRef; issueDescription may be needed but should offer reasonCode selection to curb free text; preferredContactChannel is needed if multiple reply channels exist. birthDate, emergencyContactPhone, and identityDocumentImage lack clear justification for routine ticket creation, so REMOVE or PENDING_REVIEW if policy owners establish a verified special requirement. Email/phone need not both be mandatory if the SoR already holds an appropriate channel.

**Step 2 – Small API.** Use productRef, reasonCode, detail only when needed, replyChannel. Backend reads accountRef from the authenticated session, verifies product authorization, and stores only contract fields. Never accept client-supplied accountId as an access basis.

~~~json
{
  "productRef": "PRD-481",
  "reasonCode": "NOT_WORKING",
  "replyChannel": "IN_APP"
}
~~~

**Step 3 – Progressive Collection.** If the user selects mailing the product, ask for the shipping address in the subsequent branch; if callback is needed, resolve an authorized contactPointRef or ask for a new number with proper validation/verification. Never preload all savedAddresses to the client hidden behind the form.

**Step 4 – Silent Data.** Disable/restrict session replay on form data, stop logging raw requests on error, and avoid auto-sending marketingPreference or allSavedAddresses. Enable attachments only when diagnostic use requires them, with format/size/lifecycle limits.

**Step 5 – Classification.** productRef can link to an account; issueDescription can hold free-text details; contactEmail is CONTACT_DATA and can identify an individual. Assess sensitivity by content, sharing paths, and policy—never label everything INTERNAL just because it is an internal form.

**Step 6 – Testing.** Test overposting birthDate/identityDocumentImage, branch selection, hidden-field transmission, analytics/error logs, event payloads, and temp files. Verify no read or export paths bypass permission boundaries.

**Step 7 – Lifecycle.** Once the request closes, ticket policies determine retention/deletion per purpose and obligations. Drafts, temp photos, emails sent to providers, queues, logs, search indexes, backups, and tests have matching lifecycles/deletion paths; reporting completes only when each scope is reconciled or exceptions are logged.

## 20. Self-Assessment Checklist

- Can I explain how **minimal form fields differ from optional fields, masking, and retention**?
- Did I start designing from **task and purpose**, not by copying the database structure?
- Does every field have a **necessity reason, purposeRef, owner, collection condition, and needed granularity**?
- Did I consider **removing, deferring, branch-asking, referencing, or sourcing from SoR** before adding a new input?
- Are required fields determined by **real business conditions**, not design preference?
- Are there limits and guidance for **free text, uploads, and unexpected data**?
- Does the frontend avoid loading/sending **hidden fields, autofill, or data from unselected branches**?
- Does the backend enforce **allowlists, type validation, mass-assignment protection, and authorization**?
- Do I know what data is collected via **analytics, session replay, error trackers, and third-party widgets**?
- Do APIs, events, file exports, logs, caches, and indexes have **purpose-minimal fields**?
- Do contact data, identifiers, secrets, and free text carry **appropriate labels and permissions**, without labels replacing necessity checks?
- Are there separate policies for **form drafts, temp uploads, queues/DLQs, backups, and test data**?
- Is retention/deletion based on **purpose, record type, obligations, and triggers**, rather than derived from labels?
- Do I have automated tests for **overposting, conditional fields, hidden capture, raw logs, and delete propagation**?
- Does every schema or purpose change trigger **field review and versioning** before release?

**Expected Learning Outcome:** learners can evaluate the necessity of each field in a form, design required/optional/conditional rules aligned with purpose, choose sufficient granularity, leverage references to authoritative data sources instead of copying sensitive values, ensure both frontend and backend accept only approved fields, and verify classification, sharing restrictions, masking, logging, retention, deletion, and protection of copies/test data throughout the collection lifecycle.
