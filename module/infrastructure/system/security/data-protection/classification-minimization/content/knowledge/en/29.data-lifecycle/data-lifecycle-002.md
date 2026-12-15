# Collect data – Purposeful, Minimal, and Controllable Data Collection

**Collect data** is the stage where data is first captured from users, devices, business processes, internal systems, or external sources to serve a defined purpose. Data may arrive via forms, HTTP APIs, events, file uploads, logs, sensors, partners, system synchronization, or inference results. **Collection is not limited to writing to a database**: receiving, observing, buffering temporarily, enqueueing, sending to a processor, or keeping in telemetry can all constitute data processing activities requiring governance.

For example, to send order status notifications, a system may only need **the order ID, an approved communication channel, and a recipient reference**. If the same form demands identity document photos, permanent residential addresses, occupations, lists of relatives, and continuous location access without tying them to a specific function, enabling encryption at rest afterward **does not make the surplus collected fields necessary**.

In module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, under chapter **Data lifecycle**, the **Collect data** lesson connects the data intake stage with **inventory, sensitivity classification, defining purpose and sharing scope, masking, collection limitation, retention, deletion, logs, copies, and test data**. The starting point of data protection is **selecting the right data to collect and the right processing boundaries**, rather than only protecting data after it has been copied across the system.

> **Core Principle:** Never collect an attribute just because it "might be useful in the future." Every piece of incoming data must have a **specific purpose, genuine necessity, appropriate source, accountable owner, access rules, and lifecycle**. If mandatory conditions for processing are missing, the system must **reject, refrain from storing, or place into a controlled temporary staging zone**, rather than silently treating unclear-origin data as valid.

## 1. Where does Collect data sit in the data lifecycle?

A typical data lifecycle includes: **identifying need → collecting → classifying and recording metadata → using → retaining → sharing → correcting → long-term archiving or deleting**. Steps can repeat; data received via an API today may be copied into a search index or analytics tomorrow. Each step introduces distinct risks and permissions.

~~~mermaid
flowchart LR
    PURPOSE["Define purpose, necessity, owner"] --> COLLECT["Controlled collection"]
    COLLECT --> VALIDATE["Verify source, schema, quality"]
    VALIDATE --> LABEL["Attach category/label, provenance"]
    LABEL --> STORE["Store minimally per purpose"]
    STORE --> USE["Access-controlled use"]
    USE --> SHARE["Share per recipient and scope"]
    STORE --> RETAIN["Retention and hold review"]
    SHARE --> RETAIN
    RETAIN --> DISPOSE["Disposition and copy reconciliation"]
    USE --> CORRECT["Correction and quality feedback"]
    CORRECT --> STORE
~~~

**Collect data** also encompasses the decision **not to collect**. If a user only needs to view general information, an interface may not need account creation. If verified delivery status already exists in an authoritative service, there is no need to ask the user again and create another copy.

### Distinguishing the verbs

| Action | Meaning | Example |
| --- | --- | --- |
| **Observe/receive** | System sees or receives bytes, possibly before acceptance | Reverse proxy reads a request containing a contact number. |
| **Collect** | Actively receives data to support processing | API accepts contactRef to send a notification. |
| **Validate** | Checks schema, source, accuracy, and required permissions | Authenticates tenant, data types, and purpose. |
| **Record/store** | Persists data beyond the request | Records delivery address with an expiration limit. |
| **Derive/infer** | Creates a new attribute from existing data | Predicts ticket priority from its content. |
| **Use/process** | Performs business operations on data | Sends a delivery notification. |
| **Share/disclose** | Transfers data to another recipient/system | Sends required fields to the delivery carrier. |
| **Retain/dispose** | Keeps per policy or deletes when eligible | Deletes staging copy after upload processing. |

Receiving a request and returning an error can still leave information in **access logs, traces, WAF logs, or error queues**. Therefore, "did not INSERT into a table" is **not enough** to claim no data was generated.

## 2. Why is collection the most important control point?

A field that is never collected does not have to be managed in databases, backups, exports, AI pipelines, vendors, search indexes, or application logs. Conversely, once collected, data can be replicated across business flows and become difficult to locate completely for correction/deletion.

| Decision at collection time | Downstream consequence |
| --- | --- |
| Do not ask for unnecessary info | Reduces the dataset that must be classified, protected, and deleted. |
| Use references/relays instead of plaintext | Reduces the number of services permitted to read original data. |
| Do not log full request bodies | Reduces copies in logs, traces, and error monitoring. |
| Define specific purpose | Helps check reuse and out-of-purpose sharing. |
| Take only a subset of partner data | Reduces liability scope and third-party data risk. |
| Attach source/policy/version at ingress | Enables tracing origination, correction, and retention. |
| Attach retention trigger by record class | Avoids keeping data "for convenience" with no end point. |
| Handle unknown fields via allowlist | Prevents leaking new data after schema changes. |

**Data minimization** is not just minimizing payload size. It also includes **number of subjects**, sample count, collection frequency, precision, tracking duration, number of sources, granularity, number of copies, and duration.

## 3. Decision framework before adding a collection field

Before each field, produce a reviewable **collection decision**:

1. **Purpose:** what is the approved purpose, and what value does the user receive?
2. **Necessity:** is this field genuinely necessary to complete that task?
3. **Less intrusive alternative:** can a reference, aggregate, token, or existing data from SoR be used instead?
4. **Data class:** category/label, sensitivity level, whether third-party or children's data is involved?
5. **Source/provenance:** who provides it, is it trustworthy, direct or indirect?
6. **Lawful processing conditions:** which basis and obligations apply, and who reviewed them? Do not assume all fields rely on consent.
7. **Transparency/choice:** is a notice or choice/withdrawal mechanism needed for the applicable context?
8. **Action/recipient:** which service uses it, and who can access or share it?
9. **Retention:** kept for how long per trigger, are temp copies or deletion schedules needed?
10. **Evidence:** policyRef, owner, schema version, tests, and criteria proving no surplus data.

### Decision outcomes

| Outcome | When |
| --- | --- |
| **COLLECT_REQUIRED** | Field is directly necessary for an approved task, with no reasonable less-intrusive alternative. |
| **COLLECT_OPTIONAL** | Clear supplementary feature; declining does not block core service without valid reason. |
| **DERIVE_MINIMAL_VALUE** | Only status/aggregate is needed instead of raw input. |
| **USE_EXISTING_REFERENCE** | SoR already holds the info; access via action API or scoped reference. |
| **DO_NOT_COLLECT** | Cannot justify necessity or purpose is inappropriate. |
| **PENDING_REVIEW** | Missing source definition, category, processing basis, or handling plan. |

Do not use the phrase "will be used to improve the service" as an **unlimited license** to collect everything. Specify which data, which processing, which outcome, and which criteria prove value.

## 4. Data inventory for the collection stage

A good inventory does not only list table names after data is stored, but also records **ingress points and temporary copies that may arise**.

| Asset/field | Source | Illustrative purpose | Category/label | Decision |
| --- | --- | --- | --- | --- |
| orderRef | Order service SoR | Look up delivery | Transaction / INTERNAL | Use reference. |
| deliveryStatus | Order service SoR | Display progress | Transaction / INTERNAL | Read by scope; do not re-ask user. |
| customerPhone | Customer contact SoR | Delivery notification | Contact / CONFIDENTIAL | Prefer contact relay/token. |
| deliveryAddress | Orderer or SoR | Deliver order | Location/contact / CONFIDENTIAL | Collect only granularity needed for delivery, at time needed. |
| identityDocument | User document | Verify specific task | ID / RESTRICTED | Only when mandatory and in a dedicated workflow. |
| supportMessage | User | Resolve ticket | Unstructured / content inspection needed | Limit length, guide against entering surplus info. |
| rawRequestBody | API gateway | General debugging | May contain any category | Do not log raw; use error metadata. |
| devicePreciseLocation | Device | Show nearby pickup points | Precise location / sensitive | Prefer approximate location, capture on demand, do not store unless needed. |
| analyticsEvent | Application | Understand functional errors | Telemetry / evaluate category | Only allowlisted events/attributes. |
| uploadFile | User/partner | Support evidence attachment | UNKNOWN until inspected | Private staging, scan, and classify before release. |

**Illustrative labels** in the table are not an automatically applicable standard. The enterprise must use its **approved label vocabulary and handling policy**, and classify based on actual content, not merely field names.

### Do not forget hidden fields

Cookie identifiers, IP addresses, user-agents, device tokens, file names, EXIF data, object paths, geotags, request headers, tracing baggage, CRM custom fields, and free-text content can also be data linked to individuals. Include them in the inventory with **source, purpose, and lifecycle**, rather than excluding them from scope just because they do not appear in the primary DTO.

## 5. Data minimization across six dimensions

| Minimization dimension | Check question | Example |
| --- | --- | --- |
| **Field set** | Are all columns needed? | Only deliveryStatus needed, not full customerProfile. |
| **Granularity/precision** | Is this level of detail needed? | District/region instead of exact GPS when finding service areas. |
| **Population** | Are all customers needed? | Only the approved cohort for a specific study. |
| **Frequency** | Is continuous measurement needed? | Fetch location once when user opens pickup finder, not background tracking. |
| **Duration** | Must it be kept after task completion? | Do not store raw OCR text if a verified status suffices. |
| **Recipients/copies** | How many services truly need the value? | Contact relay instead of giving plaintext to every microservice. |

### A concrete design problem

A system wants to display **"nearest pickup points"**. Collecting exact GPS every 5 seconds and keeping 90 days of history exceeds the need. A lower-collection design can **request location permission when the user selects the feature**, use session-only coordinates or an approximate area to compute the nearest list, and **not write raw location into analytics** if unnecessary.

A minimal outcome does not mean quality must be low. Evaluate the **actual accuracy needed for the function** and compute near the source/device when possible.

## 6. Defining purpose, processing conditions, and accountability

**Purpose** describes what data is used for. **Lawful basis/applicable legal conditions** is a separate question, determined by information type, context, organizational role, and relevant law. Do not use a single consent flag as a substitute for full legal analysis.

| Purpose | Data to evaluate | Boundary design |
| --- | --- | --- |
| **ORDER_FULFILLMENT** | Delivery address and contact channel | Only active order deliveries; restrict to delivery partner. |
| **SUPPORT_CASE_RESOLUTION** | TicketRef, issueType, relevant info | Assigned agent; free text reminded to avoid unnecessary PII. |
| **ACCOUNT_SECURITY** | Necessary auth/activity signals | Separate data from marketing and reporting; narrow permissions. |
| **BILLING_RECORDKEEPING** | Transaction records per obligation | Retention by record class; not open to analytics by default. |
| **PRODUCT_ANALYTICS** | Approved events/metrics | Do not use request body/raw profile if aggregate suffices. |
| **MARKETING_COMMUNICATION** | Contact channel and preference per applicable rules | Separate purpose boundary; do not reuse delivery contact indefinitely. |
| **INCIDENT_INVESTIGATION** | Specific evidence, time-bounded and authorized | Scoped access and audit; do not enable permanent full telemetry. |

### How to store decision evidence

Instead of storing only a string "user accepted", record **policyRef, purposeRef, applicable notice/version, choice source, timestamp, and scope** when required by law/policy. This decision data also needs minimization and protection; do not create a preference store containing the entire raw payload.

**Do not apply one rigid legal assertion across all countries.** If a system spans multiple regions or special subjects, review applicable regulations before expanding collection.

## 7. Direct collection vs indirect collection

| Source | Examples | Additional questions |
| --- | --- | --- |
| **Directly from user** | Address form, evidence upload, support message | Does the user understand the purpose, fields, and consequences of not providing? |
| **From device/browser** | Location, telemetry, identifiers | Device permissions, frequency, background collection, opt-out mechanism. |
| **From internal systems** | Order status, CRM accountRef | Right SoR? Are we creating redundant copies? |
| **From partners** | Delivery updates, payment status | Partner's authority to share, purpose, tenant, field scope, provenance. |
| **From public sources** | Public business/location data | Public does not mean free to combine/profile for any purpose. |
| **Inferred by models** | Ticket priority, risk score | Input data, reliability, provenance, impact, and result lifespan. |

### Data provenance

A contact channel updated by the customer differs from an outdated phone number from a partner. With indirect collection, you must know **source, observation time, sharing basis, transformations, version, and trust level** to handle corrections and evaluate usability.

Do not automatically merge two sources because names match or emails look similar; proper **identity resolution** and mismatch handling are needed to avoid wrongly writing one person's personal data onto another's record.

## 8. Designing forms following privacy by design

The UI is the first boundary between the user and the system. Questions in a form should appear **right when the information is needed**, rather than building a long profile on the first visit.

### Practices to prioritize

- **Progressive disclosure:** only show fields when the user selects a feature requiring them.
- **Contextual explanation:** briefly explain why the field is needed and which task it serves.
- **Truly optional fields:** mark optional accurately; do not label "optional" while the API rejects blanks.
- **Data type minimization:** do not use free text for everything if enum/yes-no suffices.
- **Safe defaults:** do not enable broad sharing, marketing emails, or background location by default without an appropriate basis.
- **Separate purposes:** do not bundle multiple independent purposes into one checkbox preventing user distinction.
- **User correction:** allow reviewing and editing info before submitting when appropriate, avoiding storing multiple erroneous copies.
- **Avoid unnecessary repetition:** if a verified contactRef exists via an appropriate service, do not force re-entering plaintext.

### Delivery form example

| Proposed field | Decision | Rationale |
| --- | --- | --- |
| orderRef | From server context, user need not type | Avoids typos and enforces object-level authorization. |
| deliveryAddress | Collect when specific address needed | Needed for doorstep delivery. |
| preferredTimeWindow | Optional if service supports it | Aids scheduling but not mandatory in all cases. |
| contactChannelRef | Use authenticated contact reference | Avoids duplicating phone numbers. |
| identityDocumentScan | Absent on default form | Only enter dedicated workflow if justified. |
| marketingPreferences | Separated from order completion | Do not use order fulfillment to coerce another purpose. |
| backgroundGPS | Not collected by default | Continuous tracking unnecessary to deliver one order. |

Helper text like "please do not enter ID numbers or unrelated sensitive info" can reduce surplus data in supportMessage; however, it is **not sufficient to replace server-side filtering/limits**.

## 9. API ingress: allowlist and preventing over-collection

In HTTP APIs, a common flaw is accepting arbitrary JSON and binding it directly into an entity containing internal attributes. This both creates **mass assignment** risk and allows clients to inject unmonitored PII/secrets.

### Poorly designed request

~~~json
{
  "orderRef": "ORD-204",
  "deliveryAddress": "<address>",
  "customerPhone": "<plaintext-phone>",
  "customerIdentityNumber": "<identity-number>",
  "isVerified": true,
  "tenantRef": "another-tenant",
  "internalRiskScore": 999,
  "debugRequestBody": "<sensitive-free-text>"
}
~~~

Do not use client-provided isVerified, tenantRef, or internalRiskScore as proof of authority. They must come from authoritative systems if actually needed by the business.

### Safer contract

~~~json
{
  "deliveryAddress": {
    "line1": "12 Test Street",
    "districtCode": "TEST-DISTRICT",
    "regionCode": "TEST-REGION"
  },
  "preferredTimeWindowRef": "AFTERNOON"
}
~~~

OrderRef and tenant are derived from **authenticated route/resource context**, not arbitrarily from the body. To avoid collecting extra data via unknown JSON paths, the backend enforces **field allowlists, strict deserialization, or validation rules**. Unknown fields can result in 4xx errors rather than silently persisting into a JSON blob "for easy analysis."

**Hiding inputs on the UI is not collection protection.** APIs, SDKs, mobile clients, webhooks, and legacy endpoints can still send fields; constraints must be enforced at the server/ingress gateway.

## 10. Input validation differs from necessity and authorization checks

A phone number matching a valid regex **does not prove the system needs to collect it**. A well-formatted email may belong to someone else. An uploaded file with a valid MIME type can still contain out-of-purpose documents.

| Check type | Question | Example |
| --- | --- | --- |
| **Structural validation** | Correct data type/schema/length? | Valid enum, within request size limits. |
| **Business validation** | Fits workflow state? | Only change address before delivery. |
| **Authorization** | Does principal have permission to submit for resource? | Only order owner or assigned agent. |
| **Purpose/necessity** | Is field permitted for collection in this task? | Reject ID document in comment form. |
| **Provenance/trust** | Who provided data, is source trusted? | Payment status only from authenticated provider. |
| **Classification/handling** | If sensitive data detected, how to handle? | UNKNOWN file to private staging. |
| **Quality/freshness** | Is value timely and accurate enough? | Contact verified at an appropriate time. |

### Validation rules

1. **Reject unknown fields** with strict structural contracts or quarantine unclear data when legitimately required by business.
2. **Limit string lengths, list counts, request size, upload size, nesting depth** to reduce over-collection and DoS.
3. **Controlled normalization** (Unicode, timezone, whitespace) without arbitrarily altering business meaning.
4. **Do not log raw request bodies on validation failure**; log reasonCode, valid field path, and necessary requestRef.
5. **Do not assume "validated = non-sensitive"**; validation differs from classification.
6. **Do not silently turn strange contents into empty values and treat as valid**, as this easily masks errors or drops important inputs.

## 11. Classification and labeling right when data enters

Source labels can assist routing, but **client-supplied labels are not trustworthy information**. Systems need to combine schema/field category, verified source, and content inspection when appropriate.

### Examples

| Incoming data | Initial handling | Release conditions |
| --- | --- | --- |
| orderRef from authenticated route | Transaction metadata | Check order permissions before use. |
| contactPhone in valid API workflow | Contact/CONFIDENTIAL per registry | Only needed users/services, apply masking or relay. |
| supportMessage containing free text | Unstructured/PENDING_REVIEW per policy | Scan for surplus data/secrets and minimize logs. |
| Scanned PDF document | RESTRICTED or UNKNOWN_REVIEW per policy | Private staging, scan, verified purpose/owner. |
| New analytics event | UNKNOWN field scope | Do not publish to shared analytics before review. |
| Partner status message | Business event + provenance | Verify signature/identity/tenant and event schema. |

**Unknown does not default to PUBLIC.** In a system using multiple label vocabulary versions, a consumer not understanding a new label must apply safe handling or block until compatible.

### Label versions and correction

When data is reclassified or sensitive info is discovered in free text, propagate changes to **access rights, masking, copy lineage, and retention review**. Do not automatically downgrade a label just because a scanner found no pattern match.

## 12. Collection via file uploads and unstructured content

Uploaded files can hold far more information than forms display: embedded PDF text/annotations, photo EXIF/GPS, OCR text, author name metadata, attachments inside ZIPs, or sensitive data in comments.

### Safe process

1. Sender is authenticated and has **upload permission** for the right resource/purpose.
2. Limit **file type, size, file count, nesting depth** per policy.
3. Use **private staging**; do not publish object/read links before appropriate checks.
4. Inspect file signature/MIME, malware if needed, content category/label, and format support.
5. If scan cannot read it (encrypted archive, unsupported), mark **UNKNOWN/REVIEW**, not clean.
6. Release file/derived preview only when conditions pass; do not use an old version's PASS scan.
7. Treat OCR, thumbnails, temp files, queues, and logs as **copies with lineage, permissions, and retention**.
8. Clean up abandoned/orphaned multipart uploads per lifecycle.

**The system does not necessarily need to keep original documents after completing a verification step.** If the business only needs the verification result and law does not require keeping the image, evaluate **not retaining raw images/OCR long-term** and protecting decision traces in minimal form.

## 13. Collection via events, queues, and CDC

Data does not only enter through forms. **Event-driven architecture** can inadvertently turn a small event into a copy of the entire entity:

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "orderRef": "ORD-204",
  "newStatus": "SHIPPED",
  "customerProfile": {
    "fullName": "<name>",
    "phone": "<phone>",
    "address": "<address>"
  },
  "fullSupportHistory": "<unnecessary-context>"
}
~~~

If consumers only need to know delivery status, a more minimal payload:

~~~json
{
  "eventId": "evt-opaque-17",
  "eventType": "ORDER_STATUS_CHANGED",
  "schemaVersion": 3,
  "orderRef": "ORD-204",
  "newStatus": "SHIPPED",
  "occurredAt": "2026-11-30T08:00:00Z",
  "sourceRevision": 42
}
~~~

Example values do not relate to real people. Events need **source identity, tenant binding or trusted routing mechanism, purpose, and schema version** where appropriate; do not trust unauthenticated payloads. An event valid when emitted may be reprocessed after permissions or data state change, requiring retry/replay/retention design.

### CDC and data lake ingestion

Change Data Capture can replicate entire tables, including new fields and inadequately propagated data labels. If analytics only needs order counts by status, **do not sync raw contacts/ID documents to the data lake**. Use field allowlists, source views, event minimization, and schema drift governance policies.

Dead-letter queues (DLQ), replay buffers, and tracing need controls on **TTL, payload content, and read permissions**, as they can retain raw event copies even after primary consumers stop processing.

## 14. Collecting telemetry, logs, and behavioral data

Telemetry for system observability can create a separate store containing userRef, IP, request path, deviceId, click behavior, sessionRef, query strings, and error stack traces.

### Minimization-aware event design

| Field | Question before collecting | Approach |
| --- | --- | --- |
| fullUrl | Does query contain access tokens or PII? | Log route template, strip query strings. |
| requestBody/responseBody | Truly needed for general observability? | Do not log raw; use status, duration, errorCode. |
| userRef | Need individual-level analysis? | Scoped pseudonym or aggregate only when sufficient. |
| preciseLocation | Does it serve telemetry? | Do not collect; use sufficient region if approved. |
| deviceId | Truly need long-term device identification? | Session-scoped token or omit. |
| eventName | Need every single click? | Allowlist events serving specific goals. |
| errorMessage | Contains user input/secrets? | Structured code, scrub, and review SDKs. |
| traceBaggage | Injects user email/phone? | Only correlationRef without payload. |

### Structured log example

~~~json
{
  "event": "delivery_address_update_rejected",
  "correlationRef": "req-opaque-41",
  "routeTemplate": "/orders/{orderRef}/delivery-address",
  "resultCode": "FIELD_NOT_ALLOWED",
  "policyRef": "DELIVERY_ADDRESS_COLLECTION@2",
  "durationMs": 12
}
~~~

Do not log the address or full body to explain the error. **Even correlationRef can be indirectly linkable**; set appropriate permissions and retention. If using an external observability service, it is a **recipient** with its own scope and processing obligations.

### Sampling differs from collecting all then filtering

Reducing sampling rate at the collector reduces stored copies, but if the agent/SDK already sent the full raw event to a third party before sampling, risk still arises. Prioritize **filtering and minimizing at source/device or trusted ingress**, before egress.

## 15. Collecting others' data and unsolicited data

Users may submit data about **relatives, colleagues, shipment recipients, or third parties**, or paste sensitive information into free text even when the app did not ask.

### Some measures

- Only ask for recipient info **genuinely needed to perform the service**; avoid asking unrelated personal attributes.
- For member invitation features, prefer **invitation references/flows where invitees supply their own data** when appropriate.
- Do not automatically build detailed profiles of a person just because a phone number appeared in a note.
- Review notices, submission authority, and processing conditions appropriate for third-party data cases.
- For free text, provide guidance against sending unnecessary secrets/IDs, scan/limit, and establish procedures for handling mistakenly sent info.
- If out-of-schema/out-of-purpose data arrives, **do not silently reuse it for analytics or AI training**.

Not all third-party information can be deleted immediately if it belongs to a business record that must be kept; evaluate **record class, obligations, and scope**. However, do not use potential retention obligations as an excuse for broad over-collection.

## 16. Transparency with data providers right at collection point

Providers should understand **what types of information they are giving to whom, for what purpose, whether mandatory, consequences of not providing, and available choices** per applicable regulatory context. Transparency is not just a long policy link at the bottom of a page.

### Designing contextual notices

| Component | Example in support form | Goal |
| --- | --- | --- |
| **Specific purpose** | "This information is used to handle support request T-204." | User knows the task. |
| **Why field is needed** | "Order ID helps verify the exact related transaction." | Explains necessity. |
| **Mandatory/optional fields** | "Attach image only if needed to illustrate the error." | Avoids unnecessary file collection. |
| **Free text warning** | "Do not enter passwords or unrelated documents." | Reduces accidentally sent info. |
| **Recipient** | "Necessary data may be transferred to the designated delivery carrier." | Prevents unexpected sharing. |
| **Retention/rights information** | Reference to retention details and how to exercise rights per rules | Creates a path to learn and make valid requests. |
| **Choice/preferences** | Select contact channel if supported by service | Avoids collecting or using unneeded channels. |

**Do not create vague notice screens** like "we may use all information to improve experience" and treat them as evidence for other purposes. A good notice uses **language aligned with the function, data volume, and recipients**.

### Consequences of choice

If a field is truly optional, leaving it blank must still allow completing the core function. If mandatory because the function cannot run without it (e.g., needing a specific address for home delivery), explain that exact condition. Do not attach marketing options as mandatory fields for a delivery task unless there is a separate appropriate basis.

## 17. Consent, preferences, and withdrawal are not a single flag

In some activities, **consent** may be an appropriate basis/condition; in others, the organization may rely on another basis under the applicable framework. **Do not design every data flow around a single boolean consent=true**, nor assume user consent permits unlimited collection.

| Component | Example | Design requirement |
| --- | --- | --- |
| **Purpose-specific choice** | Receive promotional alerts | Separate from essential transactional notifications. |
| **Notice/version reference** | What info was shown when user decided? | Record version/effective time when needed. |
| **Decision provenance** | Web form, app settings, or authorized API? | Authenticate source; prevent choice spoofing. |
| **Effective scope** | Email or push channel, campaign type | Do not treat one choice as covering all channels. |
| **Withdrawal/restriction** | Turn off marketing for flows relying on that choice | Stop new collection and handle data/copies per policy. |
| **Retention exception** | Transaction records still kept under independent obligation | Separate purposes/bases; do not delete against obligations. |

**Withdrawing a choice does not necessarily delete every record across all purposes**, but typically requires the system to re-evaluate subsequent collection and use tied to that choice. Distinguish **stopping collection, stopping use, revoking sharing, and disposition**, rather than collapsing them into one database operation.

Do not treat continued page browsing as general proof that all forms of tracking/collection have a valid basis; specific requirements depend on the applicable framework and reviewed choice design.

## 18. Provenance, trust level, freshness, and correction

When data is collected, it is necessary to know **where it came from and when**, to assess which decisions it can inform. A well-formatted field from the **wrong source or stale** can cause harm.

### Provenance attributes worth recording

- **sourceType and sourceRef:** user, authenticated partner, verified SoR, device, import, inference.
- **collectionEventRef:** specific receipt event, without necessarily logging raw requests.
- **observedAt and effectiveAt:** receipt time and when the value takes effect (if applicable).
- **schemaVersion and sourceRevision:** which contract/update produced the data.
- **transformationRef:** how it was normalized, masked, derived, or OCR'd.
- **confidence/verificationState:** confirmed, unverified, or model-predicted.
- **purposeRef/dataCategoryRef:** why received and which category it belongs to.
- **correctionAuthorityRef:** where authority lies to correct or refute the value.

### Two conflicting sources

For example, a customer updates their address in the account service, but an integration partner resends an older delivery address. Do not pick "last write wins" when data has **different validity windows and source authorities**. A model of **SoR, expectedRevision, event time, and business conflict resolution** is needed.

### Avoid over-collection for reconciliation

You do not need to store the entire raw history of every address just to know the current delivery address. You can keep **current value, sourceRevision, and minimal audit metadata** while versions required for specific retention obligations are governed separately by record class.

## 19. Reference architecture: policy-driven collection gateway

~~~mermaid
flowchart TD
    C["User / device / partner / internal event"] --> AUTH["Trusted ingress: AuthN, source & tenant binding"]
    AUTH --> SCOPE["Purpose, legal/choice conditions, field and row allowlist"]
    POLICY["Approved collection policy registry"] --> SCOPE
    SRC["SoR, provenance, category and label registry"] --> SCOPE
    SCOPE --> DEC{"ACCEPT / REJECT / REVIEW"}
    DEC -->|REJECT| STOP["Do not store payload; minimal audit metadata"]
    DEC -->|REVIEW| STAGING["Private limited staging, owner & TTL"]
    STAGING --> SCAN["Scan/verify unknown content"]
    SCAN --> RECHECK["Re-evaluate source, purpose, classification"]
    RECHECK --> DEC
    DEC -->|ACCEPT| VALIDATE["Schema, size, quality and business validation"]
    VALIDATE --> MIN["Drop surplus fields, token/relay/derive minimal value"]
    MIN --> TAG["Record provenance, label, policy version, retention trigger"]
    TAG --> STORE["Authorized SoR / scoped data store"]
    STORE --> USE["Access-controlled use / limited recipient"]
    STORE --> LIFE["Copy lineage, retention, correction, disposition"]
    VALIDATE -->|Invalid| STOP
    STORE --> AUDIT["Metadata-only audit & metrics"]
~~~

### Guarantees to implement

1. **No bypass paths** for legacy mobile APIs, file imports, webhooks, or background workers.
2. **Policy registry has versions and owners**; do not use unapproved rules.
3. **Tenant, principal, purpose, label, and source authority** come from trusted sources.
4. **REVIEW staging is not for production data usage**; has retention limits, permissions, and cleanup.
5. **Do not log raw payloads** at REJECT/SCAN/exception nodes.
6. **ACCEPT does not grant export/sharing permissions**; those actions have their own policies.
7. **Copy lineage and retention** start when data is written, not at the end of the project.

For very large files or high-speed event streams, inspection can be split asynchronously; however, **high-risk outputs must not be released before necessary checks complete**.

## 20. Policy-as-data: binding fields and lifecycle at collection

The following YAML is an **academic design model**, not a standard format of Spring Boot, cloud IAM, or a specific policy engine. PolicyRef names and approvalStates must map to a real governance system.

~~~yaml
collectionPolicy:
  policyId: DELIVERY_ADDRESS_COLLECTION
  version: "2.0"
  ownerRole: order_data_owner
  privacyReviewerRole: data_protection_governance
  securityReviewerRole: platform_security
  approvalState: APPROVED
  purposeRef: ORDER_FULFILLMENT
  recordClassRef: DELIVERY_INSTRUCTION
  labelVocabularyRef: DATA_LABELS@2.0
  retentionPolicyRef: DELIVERY_ADDRESS_RETENTION

  approvedSources:
    - sourceType: AUTHENTICATED_CUSTOMER
      action: SUBMIT_DELIVERY_ADDRESS
    - sourceType: AUTHORIZED_SUPPORT_AGENT
      action: UPDATE_ASSIGNED_ORDER_ADDRESS

  trustedBindings:
    tenantFrom: AUTHENTICATED_PRINCIPAL_AND_RESOURCE
    orderFrom: SERVER_ROUTE_AND_ORDER_SOR
    approvedPurposeFrom: WORKFLOW_REGISTRY
    sourceRevisionFrom: ORDER_SOR
    sourceProvidedClassificationTrusted: false

  fields:
    - fieldPath: deliveryAddress.line1
      category: CONTACT_LOCATION
      classificationRef: CONFIDENTIAL
      requiredWhen: HOME_DELIVERY
      action: COLLECT
      maxLength: 200
    - fieldPath: deliveryAddress.districtCode
      category: DELIVERY_REGION
      classificationRef: INTERNAL
      requiredWhen: HOME_DELIVERY
      action: COLLECT
    - fieldPath: deliveryAddress.regionCode
      category: DELIVERY_REGION
      classificationRef: INTERNAL
      requiredWhen: HOME_DELIVERY
      action: COLLECT
    - fieldPath: preferredTimeWindowRef
      category: DELIVERY_PREFERENCE
      classificationRef: INTERNAL
      required: false
      action: COLLECT_OPTIONAL
    - fieldPath: contactPhone
      category: CONTACT
      action: DO_NOT_COLLECT
      alternativeRef: APPROVED_CONTACT_RELAY
    - fieldPath: identityDocument
      category: ID_DOCUMENT
      action: DO_NOT_COLLECT
      alternativeRef: SEPARATE_VERIFICATION_WORKFLOW
    - fieldPath: preciseDeviceLocation
      category: PRECISE_LOCATION
      action: DO_NOT_COLLECT

  ingressControls:
    rejectUnknownFields: true
    rejectOverDepthOrSize: true
    requireAuthenticatedActionAuthorization: true
    validateResourceTenantAndWorkflowState: true
    prohibitRawRequestLogging: true
    prohibitQueryStringPersonalData: true
    failForUnknownMandatoryPurpose: true

  handling:
    storageScopeRef: ORDER_DELIVERY_DATA_STORE
    allowedConsumersRef: SCOPED_DELIVERY_WORKFLOWS
    fieldMaskingPolicyRef: DELIVERY_ADDRESS_SAFE_VIEW
    thirdPartySharePolicyRef: ASSIGNED_CARRIER_DELIVERY_SCOPE
    onlyApprovedDerivedCopies: true
    recordSourceAndPolicyRevision: true
    triggerFrom: DELIVERY_WORKFLOW_EVENT
    doNotResetRetentionOnRead: true

  verification:
    contractTestRef: DELIVERY_COLLECTION_SCHEMA_TESTS
    dataMinimizationTestRef: DELIVERY_COLLECTION_MINIMALITY
    loggerSafetyTestRef: NO_RAW_ADDRESS_IN_LOGS
    correctionTestRef: ADDRESS_REVISION_AND_SOURCE_TESTS
    retentionEvidenceRef: DELIVERY_COPY_LINEAGE

  reviewTriggers:
    - new_input_field_or_nested_path
    - new_business_purpose
    - new_user_or_partner_source
    - new_analytics_or_ai_consumer
    - new_storage_location_or_export
    - changed_classification_or_retention
    - unexpected_sensitive_content
~~~

### Evaluating policy by action

A delivery form may collect an address for home delivery, yet **does not need an ID photo**. When the user selects a pickup point instead of home delivery, some address fields may not even be mandatory. **Conditional rules** should reflect business choices rather than making every field required because the UI shares one DTO.

**DO_NOT_COLLECT fields should still appear in policy decisions** to avoid producers or integrations accidentally adding them and having the backend silently ignore them while middleware already logged them. If the backend drops fields that the gateway/logs already stored raw, fix the upstream ingress path as well.

## 21. Contract of an accepted collection event

When ingress succeeds, the system may need **metadata about the collection** for policy tracing and correction. Storing the full payload twice is not necessarily required.

~~~json
{
  "collectionEventRef": "col-opaque-71",
  "subjectResourceRef": "order-opaque-204",
  "sourceType": "AUTHENTICATED_CUSTOMER",
  "sourceVerificationRef": "session-verification-opaque",
  "purposeRef": "ORDER_FULFILLMENT",
  "recordClassRef": "DELIVERY_INSTRUCTION",
  "collectionPolicyRef": "DELIVERY_ADDRESS_COLLECTION@2.0",
  "schemaVersion": 3,
  "labelVocabularyRef": "DATA_LABELS@2.0",
  "sourceRevision": 18,
  "receivedAt": "2026-11-30T09:00:00Z",
  "decision": "ACCEPT",
  "retentionPolicyRef": "DELIVERY_ADDRESS_RETENTION",
  "copyLineageRef": "delivery-instruction-copies"
}
~~~

This is illustrative metadata; references are not secrets but can still be linkable to individuals. Read permissions, retention, and sharing rules of the **collection ledger** must be governed separately. Do not put full addresses, phone numbers, or access tokens into evidence to prove the API received data.

### Rejection decision

~~~json
{
  "collectionEventRef": "col-opaque-72",
  "action": "SUBMIT_DELIVERY_ADDRESS",
  "policyRef": "DELIVERY_ADDRESS_COLLECTION@2.0",
  "decision": "REJECT",
  "reasonCode": "UNAPPROVED_INPUT_FIELD",
  "rejectedFieldPaths": ["identityDocument"],
  "payloadStored": false
}
~~~

**payloadStored=false** may only be recorded after verifying no raw copy exists in staging, error pipelines, or out-of-policy logs. Do not set a wishful success flag while the reverse proxy still records request bodies.

## 22. Pseudocode: checking necessity and policy before saving

~~~text
function collectDeliveryInstruction(request, principal, orderRef):
    actor = trustedIdentity.verifyCurrentPrincipal(principal)
    order = trustedOrderSoR.getMetadata(orderRef)
    assertAuthenticatedAndAuthorized(
        actor, "UPDATE_DELIVERY_INSTRUCTION", order
    )

    policy = trustedPolicyRegistry.getApprovedActivePolicy(
        "DELIVERY_ADDRESS_COLLECTION"
    )
    if policy is null:
        denyWithoutLoggingPayload("UNKNOWN_COLLECTION_POLICY")

    purpose = trustedWorkflow.resolveApprovedPurpose(
        actor, order, "ORDER_FULFILLMENT"
    )
    if purpose is null:
        denyWithoutLoggingPayload("PURPOSE_NOT_VERIFIED")

    if request.hasFieldsOutside(policy.allowedInputFieldPaths):
        safeAudit("COLLECT_REJECTED_UNKNOWN_FIELDS", policy.reference)
        rejectBeforePersistence()

    if not trustedOrderSoR.workflowAllowsAddressUpdate(order):
        rejectBeforePersistence()

    normalized = strictSchemaValidator.validateAndNormalize(
        request, maxDepth = policy.maxDepth,
        maxBytes = policy.maxBytes
    )
    if not policy.requiredFieldsSatisfiedFor(order.deliveryMode, normalized):
        rejectBeforePersistence()

    minimal = trustedProjection.keepOnlyApprovedFields(normalized, policy)
    classification = trustedCatalog.classifyByApprovedFieldSchema(minimal)
    if classification.hasUnknownMandatoryField():
        restrictAndReviewWithoutBroadPublication()

    result = trustedOrderSoR.updateWithExpectedRevision(
        orderRef, expectedRevision = order.revision,
        instruction = minimal,
        policyRef = policy.reference,
        sourceRef = actor.principalRef,
        purposeRef = purpose.reference
    )
    if result.conflict:
        return requestRefreshWithoutRawPayloadLogging()

    trustedLineage.registerApprovedCopiesAndRetention(result, policy)
    safeAuditMetadataOnly(
        event = "DELIVERY_INSTRUCTION_COLLECTED",
        orderRef = result.reference,
        policyRef = policy.reference,
        outcome = "ACCEPTED"
    )
    return approvedMinimalResponse(result)
~~~

### Details to refine in production

- **Authenticate/check purpose before deep payload parsing** while enforcing size and rate limits right at ingress.
- **Normalize inputs and store by revision/transaction** to reduce risk of overwriting newer corrections.
- If the label service is unavailable, do not auto-assign a low sensitivity level and publish; apply **review/fail-safe** per data type.
- **Do not keep raw requests** in exception/error handlers/observability to investigate failures.
- **Do not treat a client-sent policyRef as the active policy**; fetch from the registry.
- **Copy/retention registration failures** need transactions, outbox, or clear compensation mechanisms to avoid orphaned data copies.

## 23. Spring Boot: DTO allowlist and validation for collection

In Java/Spring Boot applications, use **function-specific request DTOs**, rather than deserializing requests directly into JPA entities containing system fields.

### Record DTO example

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record DeliveryAddressRequest(
    @Valid @NotNull Address address,
    @Size(max = 30) String preferredTimeWindowRef
) {
    public record Address(
        @NotBlank @Size(max = 200) String line1,
        @NotBlank @Size(max = 32) String districtCode,
        @NotBlank @Size(max = 32) String regionCode
    ) {}
}
~~~

Controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class DeliveryController {
    private final DeliveryCollectionService service;

    public DeliveryController(DeliveryCollectionService service) {
        this.service = service;
    }

    @PutMapping("/{orderRef}/delivery-address")
    public ResponseEntity<Void> updateAddress(
            @PathVariable String orderRef,
            @Valid @RequestBody DeliveryAddressRequest request
    ) {
        // Service must extract authenticated principal from security context,
        // verify tenant, ownership, workflow, purpose, collection policy,
        // handle copies, store minimally, and audit metadata.
        service.updateAuthorizedAddress(orderRef, request);
        return ResponseEntity.noContent().build();
    }
}
~~~

### Configuring unknown JSON field handling

~~~yaml
# Example configuration for Jackson in Spring Boot.
# Must verify actual framework version and ObjectMapper in use.
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
~~~

**Note:** annotations like @NotBlank, @Size, @Valid only check certain data conditions. They **do not prove purpose, legal processing conditions, tenant, classification, or retention**, nor check whether the record is still updatable. The fail-on-unknown-properties config must be verified via integration tests, as global ObjectMappers, message converters, or other endpoints may have different settings.

Do not log the intact DTO in controllers or aspects. Also limit **body size, rate, nesting, and content types at the gateway**, before the request becomes a huge string/buffer.

### Testing surplus input

Send:

~~~json
{
  "address": {
    "line1": "12 Test Street",
    "districtCode": "TEST-DISTRICT",
    "regionCode": "TEST-REGION"
  },
  "identityDocument": "should-not-be-collected"
}
~~~

Expected result is **controlled rejection** with no identityDocument data in databases, raw logs, traces, or dead-letter queues. Checking only for a 4xx response is **insufficient** if middleware already saved the request body.

## 24. SQL: minimal schema and lineage metadata

The following PostgreSQL example illustrates constraining a table serving delivery, **without adding bulk customer attributes to the same table**. This is a teaching schema; choose types/constraints per real workflows and approved retention policies.

~~~sql
CREATE TABLE delivery_instruction (
    order_ref             text PRIMARY KEY,
    tenant_ref            text NOT NULL,
    address_line1         text NOT NULL,
    district_code         text NOT NULL,
    region_code           text NOT NULL,
    time_window_ref       text,
    source_revision       bigint NOT NULL,
    collection_policy_ref text NOT NULL,
    purpose_ref           text NOT NULL,
    retention_policy_ref  text NOT NULL,
    created_at            timestamptz NOT NULL,
    updated_at            timestamptz NOT NULL,
    CONSTRAINT address_line_length
      CHECK (char_length(address_line1) BETWEEN 1 AND 200),
    CONSTRAINT district_code_length
      CHECK (char_length(district_code) BETWEEN 1 AND 32),
    CONSTRAINT region_code_length
      CHECK (char_length(region_code) BETWEEN 1 AND 32)
);

-- Separate metadata for collection event, without full address.
CREATE TABLE data_collection_evidence (
    collection_event_ref  text PRIMARY KEY,
    resource_ref          text NOT NULL,
    source_type           text NOT NULL,
    purpose_ref           text NOT NULL,
    collection_policy_ref text NOT NULL,
    schema_version        integer NOT NULL,
    result_code           text NOT NULL,
    received_at           timestamptz NOT NULL
);
~~~

**This is not a complete authorization solution:** both tables still require IAM, tenant isolation, encryption, audit, backup, and lifecycle. For sensitive data, scoped access views, field encryption, or a contact/address service can be used instead of duplicating content across microservices.

### Why not store the entire body in JSONB?

An extra_payload JSONB column may look flexible, but if it stores every unknown key by default, **the schema allowlist is defeated**. Only use extensible fields when there is a clear field catalog, purpose, classification, and retention; unknown keys must be handled per policy, not kept forever by default.

### Avoid re-recording the same data in audit

Evidence should only record **eventRef, policyRef, resultCode, and necessary references**. Do not create full beforeRequestJson and afterRequestJson to audit every address change if a narrower-scoped/retained audit suffices.

## 25. Progressive collection and collecting just in time

**Progressive collection** means asking for additional information only when a task actually requires it, rather than collecting everything at registration.

| Stage | Actual need | Collection decision |
| --- | --- | --- |
| User browses catalog | No account profile needed | Do not collect name/address to browse general products. |
| User adds to cart | Need product, quantity, and valid session | Only session/cartRef, no ID document number. |
| User chooses home delivery | Need delivery address | Collect address at checkout, not during browsing. |
| User chooses pickup point | May not need home address | Use pickupPointRef. |
| Delivery needs contact | Need notification channel | Contact relay or authoritative reference. |
| Special verification arises | Only when valid workflow requires | Dedicated sensitive upload process, not enabled for all customers. |
| After-sales support | Need ticketRef and sufficient issue details | Do not pull unrelated data history. |

### Do not confuse optional with collect now, maybe use later

If an optional field is not used in any approved function, do not open a free-input field just to "have more data." Voluntary submission does not turn an undefined purpose into a valid one.

## 26. Multi-tenant collection and protecting object-level ownership

A dangerous bug is letting users send an arbitrary tenantId or accountId, and having the backend store the payload onto the declared tenant's resource. This can **mix data between customers/organizations** and cause leaks when downstream flows run.

### Mandatory conditions before accepting into SoR

1. Authenticate principal/workload and tenant binding from trusted sources.
2. Check **object ownership/assignment** for orderRef, ticketRef, or accountRef.
3. Verify role, action, and purpose fit the workflow.
4. Identify **source authority** if a partner updates on behalf of a user.
5. Do not use client-declared tenantRef, role, isVerified, or sensitivityLabel as authority.
6. Enforce **row scope** right at ingress, not only in UI/GET APIs.
7. Separate key/secret/workload scopes appropriately across tenants, environments, and vendor routes.

### Case

If a tenant A agent POSTs data to /orders/ORD-B/address, the backend **must not store the address onto ORD-B** merely because the body matches the schema. Before processing sensitive content or writing copies, verify permissions against the order SoR. Error responses must not disclose details about orders belonging to another tenant.

**Tenant isolation does not mean purpose limitation:** an employee in the right tenant still may not collect data for personal purposes or export to an unapproved partner.

## 27. Collecting from partners and external providers

Data received from external APIs, webhooks, data brokers, payment providers, or logistics partners still needs **data inventory and approved purpose**; do not treat the sender as trusted merely because a contract exists.

| Question | Example to verify |
| --- | --- |
| **Identity/source authentication** | Webhook signature, mTLS, or credentials per contract and configuration. |
| **Data necessity** | Should partner send orderStatus instead of full recipient profile? |
| **Subject/tenant scope** | Does the event belong to an order the partner is authorized to handle? |
| **Purpose/recipient authority** | For which task was data shared; is it reused for analytics? |
| **Schema/version** | Are new fields, nested PII, or semantic field changes detected? |
| **Replay/idempotency** | Can an old event overwrite a current correction? |
| **Freshness** | When did status occur, validity, and event ordering? |
| **Handling/retention** | What copies does recipient keep; are there log/backup/test copies? |
| **Cross-border/context-specific requirements** | Have processing regions and applicable regulatory conditions been reviewed? |
| **Incident/correction path** | When partner discovers wrong data or withdraws rights, how is it updated? |

### Minimal webhook payload

~~~json
{
  "eventId": "carrier-evt-opaque-19",
  "shipmentRef": "shipment-opaque-91",
  "eventType": "DELIVERY_STATUS_UPDATED",
  "status": "OUT_FOR_DELIVERY",
  "eventTime": "2026-11-30T10:00:00Z",
  "sourceRevision": 48
}
~~~

If support-service only needs status and shipmentRef, do not accept full recipient address, phone, identity document, or full route history. **A webhook signature proves source/message per the applicable mechanism, not that the payload is minimal.**

### When a vendor sends surplus data

Do not keep unapproved fields "for easy debugging" or forward them to the data lake. You can reject the event, ask the partner to fix the contract, or handle surplus fields in a temporary controlled zone if preserving the process is necessary and authorized; actions must have state, owner, retention, and evidence.

## 28. Collection staging, temporary copies, and post-collection deletion

Collection sometimes needs staging to scan files, decompress, clean, or verify sources. **Staging is a data-holding location**, not a zone "outside inventory".

| Temporary copy location | Risk | Design |
| --- | --- | --- |
| Upload bucket | Unscanned files read or public | Private staging, version binding, and publish gate. |
| Proxy/request buffer | Raw body enters error traces | Limit buffers, no debug dumps, and cleanup. |
| ETL import table | Stores entire source though few columns needed | Extract subset, staging with owner/TTL. |
| Queue/DLQ | Raw events retained on error | Reference-only payload, retention, and consumer access control. |
| OCR intermediate output | Full text contains IDs/secrets | Keep only when needed, labeled/ACLs, delete promptly after processing. |
| Cache/search index | Derived copy outlives SoR | Lineage, propagation, and query-time ACLs. |
| Temporary exports | CSV/JSON easily downloaded outside policy | No direct download, short retention, and audit. |
| Development/test fixtures | Out-of-purpose production data copy | Synthetic or static masking approved before egress. |

### Example of two different retention periods

The original file may need retention per the **support record class**, while **temporary OCR artifacts** are kept only until processing finishes and deletion criteria are met. Do not use the original file's retention to keep all derived copies equally long.

**Collection date is not always the retention trigger.** It could be contract end date, ticket resolution, order completion, or an approved event. Do not reset the trigger on every read/copy.

## 29. Security controls at the collection point

Encryption is necessary in many flows, but **secure collection** also demands restricting permissions and behavior at ingress.

| Boundary | Control |
| --- | --- |
| **Network ingress** | TLS, endpoint authentication, rate limits, payload size, timeouts, and anti-abuse. |
| **Authentication** | Active principal/workload identity, do not trust self-declared roles. |
| **Authorization** | Tenant/resource/action/purpose check before persistence. |
| **Data contract** | Strict schema, allowlist, and version compatibility. |
| **Content inspection** | Scan files/free text per policy, explicit UNKNOWN state. |
| **Data minimization** | Drop fields, derive minimal values, scoped projection. |
| **Storage** | Encrypt at rest, recipient access control, key scope, and retention. |
| **Observability** | Metadata-only logs/traces, do not record raw requests/responses. |
| **Copy management** | Lineage for backups/indexes/exports/partners/tests. |
| **Error path** | Do not retain raw payloads indefinitely, do not emit data-leaking responses. |

### Encryption at rest does not legitimize surplus data

If there is no need to collect identityDocument, receiving it and encrypting it with AES-256 **does not make the collection decision reasonable**. Remove the collection path from forms/APIs. If info only needs to be used via a trusted contact service, prefer references/relays over copying plaintext to every service.

### Security and privacy both begin at the contract

A small API contract reduces both **attack surface** (mass assignment, oversized payloads, secret logging) and **privacy risk** (collecting excessive PII), but still requires runtime enforcement, tests, and review when schemas change.

## 30. Data quality and correction right after collection

**Data quality does not mean collecting more attributes.** Collecting just enough from the right source/state can beat a very detailed but stale or inaccurate profile.

### Quality metrics group

| Dimension | Meaning | Application |
| --- | --- | --- |
| **Validity** | Correct type, format, and business rules | Address only when order needs home delivery. |
| **Accuracy** | Reflects reality fitting the need | Use authoritative source, verify when needed. |
| **Freshness** | Timely enough to use | Status by event revision, avoid stale partner copies. |
| **Completeness for purpose** | Has required fields for the task | Do not force unrelated fields to achieve "100% profile". |
| **Consistency** | No contradiction between SoR and copies | Source revision, conflict resolution. |
| **Traceability** | Can identify source and version | Provenance metadata and policyRef. |

### Correction does not require keeping every erroneous copy

If a user edits an address, verify they are permitted to edit the order, apply version/transaction rules, and reconcile necessary copies. **Do not keep every erroneous address request forever in logs**; history required for specific obligations can be managed separately with narrow permissions/retention.

### Inferred data and model outputs

A **risk score, priority label, or AI summary** is new data created from inputs and can affect decisions on individuals. It needs **source model/version, purpose, reliability assessment, access control, and lifecycle**. Do not treat machine-generated outputs as "not personal data" merely because direct names are absent.

## 31. Collecting from devices, sensors, and real-time signals

Device collection differs from forms: data is emitted continuously without explicit user submission each time. Pay special attention to **frequency, precision, enable/disable conditions, buffering, and background collection**.

| Use case | Overbroad approach | Approach to evaluate |
| --- | --- | --- |
| Find nearest pickup point | Collect continuous GPS for days | Fetch area/location when user triggers, short-term processing. |
| Check device connectivity | Send full device fingerprint | Only connection status and necessary deviceRef. |
| Diagnose app errors | Record full screen, touch events, user text | Structured error codes, app version, metrics, and minimized session trace. |
| Improve load speed | Collect all behavior and user profile | Aggregate latency by route/device class if sufficient. |
| Anomaly alerting | Collect all raw location and activity | Identify signals that actually distinguish incidents, time-bounded. |

### Edge processing

When appropriate, **process on the device** to send only usable results to the server: e.g., "inside service area" instead of exact GPS. Yet edge processing does not eliminate all risks: the app could still send raw events via other telemetry, cache location on-device, or use third-party SDKs with separate collection rights.

### Sampling, aggregation, and frequency controls

- Collect only when the user enables the feature or an appropriate business event occurs.
- Limit frequency to need; avoid excessive polling merely because infrastructure allows it.
- Do not store sensor history longer than needed if only current state matters.
- For streaming data, enforce **sampling/redaction at producer or trusted collector** before sending to analytics/vendors.
- When offline queues must hold data, use encrypted storage, TTL, and deletion mechanisms on permission revocation/task cancellation.

A device can emit a stable deviceId and metadata sufficient for long-term tracking even when the user is logged out; do not assume sensor data is "anonymous" when linkability exists.

## 32. Collecting data as inputs to AI, LLMs, and RAG

An AI-enabled system may receive additional **prompts, attachments, search queries, tool inputs, chat history, retrieved documents, model feedback, and traces**. These constitute collected and processed data subject to the same purpose and minimization policies.

### Questions before accepting prompts or documents

1. What job is the user requesting, and what is the **minimum data level** to complete it?
2. Does the prompt contain PII, secrets, third-party data, or sensitive documents?
3. Can we **condense, redact, mask, or replace identifiers with references** before sending to the model/provider?
4. Which **recipient** is the provider/tool, and is it approved for that category/purpose/region?
5. Do application APIs/logs/traces store full prompts and outputs? Can only metadata/error codes be stored?
6. Does the RAG retriever enforce per-document ACLs by user, tenant, and purpose?
7. Are **embeddings/vector indexes/caches** created from source content, and what is their lifecycle?
8. Is data used for evaluation/training/analytics outside the original purpose?
9. When users correct/delete or a document has rights revoked, how are **derived data** handled?

### Illustration

Do not send the entire **customerProfile, 200 latest tickets, payment history, and ID files** for AI to draft an answer to "where is my order?" The application may only need **orderRef, status, authoritative ETA, and requested language**, then apply policy to the response.

**Using an AI API does not mean permission to feed any data into prompts.** Prompt templates, input filtering, tool permissions, logs, vendor retention, and data lineage must be reviewed per purpose.

### Do not record all chats just to "train later"

If a support chat is collected to resolve a ticket, using history for model evaluation or training is **a separate purpose that may require separate conditions and review**. Do not quietly expand database tables or turn on long-term prompt retention just because an AI feature exists.

## 33. Metrics: proving the organization has reduced collection

A collection minimization program needs to measure **what data is no longer collected** and business fulfillment capability, not just count fields in schemas.

| Metric | How to read | Sign requiring review |
| --- | --- | --- |
| **Field necessity coverage** | Share of fields with purpose, owner, necessity decision | New fields lacking justification of need. |
| **Over-collection findings** | Count of fields/rows/payloads outside allowlist detected | SDKs or legacy APIs sending extra PII. |
| **Rejected unknown field rate** | Rate of requests with keys outside schema | Drift, misconfigured integration, or abuse. |
| **Raw sensitive fields collected** | Types of plaintext fields received/stored | Growth disproportionate to features. |
| **Reference/relay adoption** | Share of flows using references/actions over raw PII | Low despite replacement APIs existing. |
| **Purpose/owner coverage** | Data with approved purpose and owner | Orphan assets in telemetry/staging. |
| **Label/scan UNKNOWN** | Rate of inputs lacking classification evidence | New file types, scanner failure, missing metadata. |
| **Input quality by purpose** | Enough accurate data to complete task | Over-strict validation or under-specified forms. |
| **Source freshness conflicts** | Stale events, revision conflicts, wrong source | Unreliable partner sync, correction workflow needed. |
| **Raw request logging incidents** | Surplus data leaking into logs/traces/DLQs | Middleware or debug config issues. |
| **Staging age** | How long raw uploads/imports persist | Broken cleanup, unclear retention. |
| **Collection frequency per purpose** | Polling/collection frequency of sensor/telemetry data | Excessive polling or heavy background SDK collection. |
| **Unapproved recipients/copies** | Count of unpolicied ingests/exports | Analytics, vendor, backup/test drift. |
| **Choice/withdrawal propagation** | Do relevant decisions reach collectors? | App still collects for disabled purposes. |
| **Retention trigger registration** | Share of records/copies with proper policy/triggerRef | Data will lack clear expiration conditions. |
| **Sensitive data in AI prompts** | Share of prompts containing out-of-scope data per approved check | Tool or user pasting wrong profiles. |

### Do not measure "the more data collected, the better"

For example, if **form completion rate** rises while the app also collects 12 unnecessary fields, that cannot be deemed minimization success. Track **business completion, count of sensitive fields and copies, error rates, user experience, and risk** together.

### Collection audit example

~~~json
{
  "event": "collection_policy_decision",
  "routeTemplate": "/orders/{orderRef}/delivery-address",
  "purposeRef": "ORDER_FULFILLMENT",
  "collectionPolicyRef": "DELIVERY_ADDRESS_COLLECTION@2.0",
  "actorClass": "AUTHENTICATED_CUSTOMER",
  "schemaVersion": 3,
  "decision": "REJECT",
  "reasonCode": "FIELD_NOT_APPROVED",
  "rejectedFieldCount": 1,
  "rawPayloadLogged": false,
  "correlationRef": "req-opaque-81"
}
~~~

Do not turn rawPayloadLogged=false into truth merely by writing it to logs. **Actually inspect proxies, apps, trace exporters, error reporters, and DLQs** with synthetic data to verify.

## 34. Collection test matrix from contract to end-to-end

| Scenario | Expected outcome |
| --- | --- |
| Checkout form needs no ID number | No input/endpoint accepts ID document outside valid workflow. |
| Client sends new PII field outside DTO | Request rejected/controlled, not persisted/raw logged. |
| Old SDK sends removed field | Compatibility handled per policy, not silently re-collected. |
| Field renamed in nested JSON | Unknown path detected, not auto-kept. |
| User skips optional field | Core task succeeds without that field. |
| Pickup chosen over home delivery | Unnecessary home address not required. |
| User chooses home delivery missing required address | Validation returns sufficient error without logging raw body. |
| Tenant A user updates order B | DENY, no cross-tenant data saved or existence leaked. |
| Read-only role attempts update | Cannot collect/write updates from READ permission alone. |
| Client self-sends new purposeRef | Server does not treat as approved purpose. |
| Source label=PUBLIC but file contains sensitive data | Trusted classification/inspection does not downgrade per client. |
| Free text contains password or unrelated PII | Handled per rule, raw not sent to analytics/logs. |
| Multipart file upload incomplete | Private staging only, no public publish/read links. |
| Unscannable upload format | UNKNOWN/REVIEW, absence of finding not treated as clean. |
| Uploaded file version swapped after scan | Old version's scan result not used. |
| Partner sends extra customerProfile | Rejected or stripped per approved decision, raw not forwarded. |
| Webhook replayed multiple times | Idempotency/source revision handles without adding needless copies. |
| Out-of-order event arrives | Does not overwrite newer authoritative/revision value. |
| CDC schema gains new RESTRICTED column | Field allowlist blocks unapproved raw pipeline. |
| App adds new device telemetry | Purpose, frequency, precision, and recipients reviewed. |
| User disables consent-dependent option | New collection under that purpose stops per applicable policy. |
| Request validation fails | No payload left in app logs, WAF/debug reports/unapproved DLQs. |
| KMS/label registry unavailable | Does not auto-assign low label or export raw lacking evidence. |
| AI tool receives only order status | Prompt lacks full profile/ticket history beyond need. |
| Input data sent to new vendor | Recipient/purpose evaluated before egress. |
| Raw import staging crashes | Has cleanup/retention and does not become orphaned. |
| Old snapshot restored | Current correction/deletion/revocation/ACLs checked before serving. |
| Unneeded field removed from form | Server/API/legacy routes also stop accepting/storing it. |
| Source correction after collection | Process updates needed derived copies, not keeping stale error values beyond obligations. |
| CI/e2e test fails | Screenshots/artifacts do not retain raw prod data; synthetic fixtures used. |

### Designing tests with synthetic data

Use **synthetic contacts, fake addresses, orderRefs, and unusable tokens**; construct oversized requests, deeply nested payloads, files with fake metadata, and wrong-revision webhooks. Test **every boundary**: gateway, controller, service, database, event bus, observability, export, index, backup, and recipients. Real personal data is unnecessary in public files or test sandboxes to prove blockers work.

### Regression tests when adding fields

Every new field should make a **data contract test fail by default** until:

1. Purpose and necessity are reviewed.
2. Category/label and handling approach are defined.
3. Input validation, RBAC/ABAC, and source authority are added.
4. Log/telemetry behavior is verified.
5. Retention/copy lineage and recipient impacts are evaluated.

Adding a database column is **not proof of permission to collect** that field from every API.

## 35. Case exercise: redesigning the order data collection flow

An e-commerce platform is preparing to launch **"Express Delivery & Proactive Support"**. The product team proposes a unified form and pipeline:

~~~text
web/mobile checkout form:
  fullName, email, phone, dateOfBirth, identityDocument,
  residentialAddress, deliveryAddress, exactGPS,
  preferredTimeWindow, marketingPreference, freeTextNote

checkout API:
  binds incoming JSON directly to CustomerEntity
  stores entire request JSON in debug_audit
  accepts tenantRef and isVerified from request body

order-service:
  creates order and pushes full CustomerEntity in ORDER_CREATED event

analytics-service:
  stores full event payload in data lake forever for future use

carrier-integration:
  receives full customer profile and identityDocument
  only needs destination and contact action for shipment

support-service:
  imports delivery event and entire profile into ticket database
  logs freeTextNote and all partner errors

document-service:
  stores uploaded files in temporary bucket
  scan runs after public download URL is generated

AI-support:
  receives all previous orders and full messages to answer "where is my order?"

dev-test:
  engineers periodically clone production data to test payment and delivery

compliance:
  some transaction records must be retained by record class
  temporary documents and test copies may have shorter lifecycle
  policy for direct marketing is separate from order fulfillment
~~~

The development team argues "everything is encrypted at rest," so collecting many fields is safe. The data owner demands **reducing collected data right at the source** without breaking delivery, support, security, and valid record-keeping requirements.

### Tasks

1. Build a **purpose–field matrix** for checkout, delivery, support, analytics, marketing, and AI.
2. Identify which fields **not to collect**, which to collect just in time, and which to use references/relays.
3. Redesign the **form using progressive disclosure** and distinguish required/optional.
4. Propose **API DTO, server-side allowlist, and tenant/resource permissions**; point out mass assignment bugs.
5. Minimize the **ORDER_CREATED event** payload and data the carrier actually receives.
6. Design **file upload staging, classification, and scan gate**.
7. Handle **free text, GPS, logs/telemetry, debug_audit, and AI prompts**.
8. Attach **provenance, purposeRef, label, policy version, retention trigger, and copy lineage**.
9. Propose **user rights, correction, marketing choices, and valid request handling paths**.
10. Build a **test matrix/metrics** for both business success and minimization, without production data in QA.

## 36. Reference solution guide for the exercise

### Step 1 – Redesign collection decisions

| Field | Suggested decision | Rationale |
| --- | --- | --- |
| fullName | Only when needed for delivery/reconciliation per policy | Not collected for catalog browsing. |
| email/phone | Contact channel per purpose, prefer trusted contactRef/relay | Reduces plaintext copies across services. |
| dateOfBirth | Do not collect on default checkout | Does not serve most delivery flows. |
| identityDocument | Do not collect by default; separate workflow if needed | High-sensitivity data, specialized handling and retention. |
| residentialAddress | Do not collect if distinct from delivery and unnecessary | Avoids keeping extra permanent addresses. |
| deliveryAddress | Collect only when choosing delivery to specific address | Just-in-time need, sufficient precision. |
| exactGPS | Do not capture continuously; evaluate on-demand design | Unnecessary for many delivery cases. |
| preferredTimeWindow | Optional if logistics supports it | Not mandatory for all orders. |
| marketingPreference | Separate into distinct purpose flow | Do not bundle with fulfillment. |
| freeTextNote | Limit and guide, consider enums where appropriate | Prevents users pasting out-of-task PII/secrets. |

### Step 2 – Fix UI and API

The form asks for data strictly by delivery mode. The server resolves orderRef, tenant, and account authorization from trusted sources; do not bind directly into CustomerEntity. Use dedicated DTOs with field allowlists and size limits; validate and check source/provenance before saving. Unknown fields are rejected or handled per policy, **without writing raw JSON into debug_audit**.

### Step 3 – Shrink events and partner sharing

ORDER_CREATED emits **eventRef, orderRef, status, source revision**, not full profile. Carriers receive only values needed to perform tasks/relays; recipients and assignments must be verified. Do not send identityDocument or full purchase history. The data lake receives metrics/aggregates or scoped reduced data per approved purpose, not all events forever.

### Step 4 – Limit uploads and AI

Document uploads go to private staging, verify exact object version/format/classification before publishing. OCR and previews have separate lineage/retention. For AI to answer order status, use **authoritative order status and ETA**, without feeding all tickets/addresses/documents into prompts. Logs and traces contain only sufficient diagnostic metadata.

### Step 5 – Connect to lifecycle

Bind policyRef and provenance to SoR; create retention by **record class, purpose, trigger, and holds**. Raw staging, temporary OCR, QA fixtures, and exports have separate lifecycles. When correction/deletion is needed, use lineage to examine linkable copies and applicable obligations; do not claim deletion succeeded just because the main table was deleted.

### Step 6 – Evidence

Test hiding/removing fields in UI **and backend**, cross-tenant, event minimality, webhook replay, upload scan gate, unknown labels, logging, and AI inputs. Measure **removed sensitive fields, reduced raw exports, contact relay adoption, schema drift, staging age, delivery correctness, and copies with owner/retention**.

## 37. Common mistakes when collecting data

| Mistake | Why insufficient or risky | Improvement |
| --- | --- | --- |
| Collecting every field because "useful later" | Lacks purpose/necessity, increases copy and retention burden | Data minimization decision before schema. |
| Database is encrypted so collecting extra is fine | Encryption does not prove necessity | Drop unneeded fields at form/API. |
| Only removing fields from UI | Old clients or APIs still accept/store | Server-side allowlist and contract tests. |
| Binding requests directly to entities | Mass assignment/collecting internal fields | Action-specific DTOs and strict validation. |
| Optional in label but mandatory in practice | Users have no genuine choice | Distinguish required per workflow. |
| Using one consent checkbox for all purposes | Ambiguous and hard to handle withdrawal | Purpose-specific, versioned, and legal review. |
| Received via partner so reuse is allowed | Source share scope may differ from consumer purpose | Partner contract, necessity, and provenance. |
| Trusting client-sent label PUBLIC | Sender may misstate or downgrade sensitivity | Trusted classification registry/inspection. |
| Data matching regex qualifies for collection | Validation does not prove necessity/authorization | Policy + business context + source authority. |
| Collecting always-on GPS to enhance UX | Frequency/precision exceed need | On-demand, edge processing, do not store raw if unneeded. |
| Logging raw requests for debugging | Creates PII/secrets in observability | Structured metadata logs, no payload. |
| Ignoring data in URLs/headers | Access logs and tracing still capture | Route templates, scrub headers/queries. |
| Sending full entity in events | Every consumer becomes a dossier copy | Minimal events + scoped lookup/action APIs. |
| CDC every table to data lake | New sensitive fields go out of purpose | Allowlist views, schema drift gate, aggregates. |
| Uploading files publicly before scanning | Data may leak before checks | Private staging, version-bound publish gate. |
| Unreadable file marked CLEAN by scanner | Unknown content may hide sensitive data | UNKNOWN/REVIEW and coverage evidence. |
| QA cloning production for real data | Creates out-of-scope PII store | Synthetic or static masking approved before egress. |
| AI needs full profile to "understand context" | Prompts and vendors receive excessive PII | Context minimality, retrieval ACLs, and recipient review. |
| Re-collecting info already in SoR | Creates inconsistency and extra copies | Reference/relay/scoped read; supplement only when needed. |
| Updating partner status by arrival time | Old event can overwrite newer status | Event time, source authority, revision/idempotency. |
| New schema auto-collected upon deploy | Missing data owner/purpose/retention | Approval + field contract regression. |
| "Not in DB yet" means not collected | Proxy buffers, DLQs, logs, and temps can hold raw | Inventory all ingress/staging/copies. |
| Retention always calculated from receipt | Some records need different business triggers | Approved record class + trigger policy. |
| Deleting SoR deletes everything | Backups, exports, partners, indexes, tests may remain | Copy lineage and disposition verification. |
| Higher data quality means fuller profile | Can collect irrelevant fields | Completeness for purpose, not infinite completeness. |
| Rejecting request while logging error with payload | Surplus info enters logs/error trackers | Reason codes and evidence without raw payload. |

## 38. Self-assessment checklist

- Can I explain **how collect data differs from record/store/use/share** and why proxies/logs can also create collected copies?
- For each field, do I know its **purpose, necessity, source authority, owner, label, recipient, and retention**?
- Have I checked whether we can **not collect, use reference/relay, derive/aggregate, or reduce precision/frequency**?
- Can I distinguish **purpose from lawful basis/legal conditions**, without collapsing into a single consent boolean?
- Are users appropriately informed of **mandatory/optional data, purpose, recipients, and choices**?
- Do forms use **progressive disclosure**, avoiding collecting full profiles upfront?
- Do APIs have **DTO allowlists, strict unknown-field policies, size/depth limits, and validation**?
- Does the backend avoid trusting **client-declared tenantRef, role, isVerified, dataLabel, or purposeRef**?
- Is **object-level authorization** enforced before writing data for a specific order/ticket?
- Are classification and label revisions recorded from trusted sources, without UNKNOWN becoming PUBLIC?
- Do file uploads go through **private staging, version-aware scanning, and publish gates**?
- Do events, webhooks, and CDC have **minimal payloads, idempotency, revisions, and schema drift tests**?
- Do telemetry/logs avoid collecting **request bodies, secrets, query strings, and GPS** unnecessarily?
- Does third-party data have clear **contracts, source verification, purpose, and provenance**?
- Does device collection consider **frequency, precision, on-demand triggers, and offline queues**?
- Do AI/LLM/RAG inputs have **purpose/recipient/field scope**, avoiding auto-recording full prompts or documents?
- Are **raw PII blocked from vendors, analytics, and tests**, prioritizing synthetic or approved masked copies?
- Do staging/DLQs/caches/indexes/logs/backups have **lineage, owners, classification, permissions, and lifecycles**?
- Do collection events record **policyRef/sourceRevision/purposeRef/retentionRef** without creating a second raw copy?
- Is there a correction path for erroneous/stale values, without treating "last arrival" as absolute truth?
- Does retention use **record class triggers**, without resetting on every copy or access?
- Are there processes for **withdrawal/choice/correction/deletion** per applicable conditions and other obligations?
- When sources or schemas change, are **reviews/contract tests** run before opening new fields?
- Do tests cover **cross-tenant, unknown fields, hidden logs, unsupported files, replay, CI artifacts, restores, and AI inputs**?
- Do metrics measure **reduced raw fields and copies, increased reference/relay adoption**, while business flows keep working?
- Can I prove that **collecting only the minimum right data at the source** reduces the burden of masking, encryption, DLP, retention, and deletion later without skipping necessary safeguards?

**Expected learning outcome:** learners can design **Collect data** operations starting from purpose and minimal necessity decisions, build policy-enforced forms/APIs/events/partner/file ingress, verify source and permissions by tenant/resource, classify and attach provenance to received data, protect raw staging/logs/copies, use references/relays/aggregates instead of plaintext when appropriate, attach retention and correction from the outset, and build tests and metrics proving that only data that is **necessary, properly sourced, purposeful, timely, and within scope** is collected.
