# What the recipient needs: Determining the minimal dataset before sharing

> **Chapter:** Sharing Minimization  
> **Learning context:** In data classification and minimization governance, every sharing activity must stem from the recipient's actual purpose and task. Sensitivity labels, access permissions, masking, sharing scope limits, retention, deletion, log protection, and copies must be designed coherently from source to destination.

## Learning objectives

After this lesson, learners can:

1. Explain the question **"What does the recipient need?"** from a minimization perspective: **which outcome, attributes, or evidence** does the recipient need to perform a defined task accurately?
2. Distinguish **recipient**, requester, data subject, intermediary systems, processors acting on the organization's behalf, and onward sub-recipients; avoid equating any technically connected service with a party authorized to receive all data.
3. Design a **recipient–purpose–task–data matrix** to determine appropriate data types, fields, records, precision, timing, frequency, conditions, and lifecycle for each recipient.
4. Translate a vague request like "send customer information" into a **purpose-bound data contract** with a field allowlist, row filtering, granularity level, approved recipients, export limits, and verifiability.
5. Apply lower-data alternatives: **no sharing, verification outcomes, projection, masking, coarsening, aggregation, tokenization, and on-demand lookup**.
6. Distinguish classification labels and purposes from runtime permissions; know how to verify actor, resource, relationship, recipient, timing, and changing conditions.
7. Control APIs, events, files, emails, object storage, webhooks, external vendors, logs, caches, backups, test data, and deletion processes associated with sharing.
8. Write pseudo policy-as-code, scope-checking pseudocode, JSON contract examples, and end-to-end test suites to prove each party receives only genuinely needed information.

## 1. "What does the recipient need?" is a question about task outcomes

A **Recipient** is a person, group, organization, or system that **receives or can access data** through a specific sharing flow. A recipient may be an employee, internal service, partner, technology vendor, authorized user, or data-receiving endpoint.

**Sharing minimization** requires determining what data is necessary for a recipient to perform an authorized task, rather than asking **"which fields does the source have available to send?"**

For example: a commerce system has a `CustomerProfile` containing name, email, phone, address, payment info, support notes, and order history. A shipping service needs to know **where to deliver, how to contact upon delivery, and the package ID**. That does not mean it needs payment info or support history. A regional statistics service might only need **region codes and order counts**, needing no contact info whatsoever.

The question **"what does the recipient need?"** must simultaneously answer:

- Which **business output or decision** must the recipient complete?
- Is **raw data needed, or only a less detailed outcome**?
- For **which records**, at what **timing** and **frequency**?
- Which fields are **truly indispensable** to complete the task?
- May it be reused, shared onward, stored, or combined with other data?
- When the task ends, how must **permissions and copies** change?

### 1.1. What risks does over-sharing create?

A payload containing more data than necessary can:

1. Expand the number of systems and people able to read sensitive data.
2. Create extra copies in consumer databases, queues, DLQs, logs, traces, emails, backups, exports, or test environments.
3. Increase the ability to link multiple sources to infer unintended information.
4. Make revoking access or fulfilling deletion requests harder once data has passed through many recipients.
5. Cause recipients to inadvertently use data for unassessed secondary purposes.
6. Increase the blast radius of a security incident, even when the initial sharing flow is authenticated.
7. Shift classification and retention responsibilities onto consumers lacking sufficient context.

**Transport encryption does not make excess data necessary.** Often the most effective control is **not sending unnecessary fields in the first place**.

## 2. Distinguishing roles in a sharing activity

A sharing activity may involve multiple roles:

| Role | Answers the question | Example |
|---|---|---|
| **Data subject / relevant individual** | Whom is the data about? | Package recipient |
| **Data owner** | Who decides purpose and scope in the organization? | Order operations business owner |
| **Requester / actor** | Who is requesting to open the sharing flow? | Ordering service or support agent |
| **Producer / sending source** | Which component creates the payload? | Order Service |
| **Recipient** | Who actually accesses the content? | Shipping Service, carrier |
| **Processor** | Who processes data on behalf of the accountable party under the actual model? | Service provider assigned a task |
| **Sub-recipient** | After the primary recipient, where else does data go? | Communications service / authorized partner |
| **Operator** | Who can view data via logs, consoles, files? | SRE, administrators |
| **Policy reviewer** | Who evaluates and approves scope? | Data owner, security/privacy, or specialist |

Legal terms such as **controller** and **processor** have specific definitions under applicable frameworks. **Do not infer legal roles from service names** or from whether a system is internal; engage authorized specialists when needed.

### 2.1. Technical receiver vs. party permitted to use data

A webhook endpoint may sit within a partner's infrastructure. However, **the technical ability to receive HTTP requests** does not prove every partner employee may view payloads, let alone use them for new purposes.

Similarly, a message broker can route payloads to many consumers. **Topic subscription** is merely a technical mechanism; it does not replace deciding **which consumer needs which fields**.

### 2.2. When the recipient is an individual entitled to receive data

A verified user or representative may have a right to receive a specific set of information. Determine the actual scope of the request, verify identity and relationship, applicable conditions, and how to avoid inadvertently providing third-party data within the same record. Do not apply a blanket rule excluding all information or one default access permission for all cases.

## 3. Start from the task: "What needs to be done?" before "Which columns?"

Appropriate review sequence:

1. **Describe the task:** what is the observable output?
2. **Confirm the purpose:** does the task sit within an assessed and approved purpose?
3. **Identify the recipient:** which party executes the task directly, and which only relays?
4. **Design the least-data form:** can it be completed with a status, reference code, aggregate, or authorized lookup?
5. **Add fields by necessity:** add only when omitting the field causes a verifiable business failure.
6. **Limit rows and time:** only relevant subjects, in the right workflow state.
7. **Define downstream obligations:** non-reuse, no onward transfer, permissions, retention/deletion, and incident handling.
8. **Verify at runtime:** inspect actual payloads, files, logs, copies, and storage locations.

### 3.1. Example of a sufficiently specific request statement

> Service **shipping-notification** needs **orderRef, estimated delivery status, and notificationChannelRef** to **send status notifications for orders currently in delivery**, solely during **the delivery window**, for **assigned tenants**, with **retention per the approved notification lifecycle**. The service does not receive full addresses, identity documents, or payment notes.

This is better than **"send the Customer object to the notification service"** because it defines **recipient, purpose, fields, conditions, and what must not be shared**.

### 3.2. Evidence of necessity

Saying "it would be useful" is not enough. Evidence may include:

- clear business requirement with owner approval;
- contract of an active flow;
- tests proving the task fails without the field;
- specific verified reporting/documentation requirement;
- impact assessment of using less detailed data;
- valid fallback option if additional data is needed.

Do not rely solely on whether a consumer previously read a field: a field might be ingested into analytics without ever being genuinely needed for the original purpose.

## 4. The recipient–purpose–data matrix: Core tool

A baseline matrix helps teams align on **who needs what, why, and for how long**.

| Recipient | Purpose/task | Reference minimal info | Excluded by default |
|---|---|---|---|
| Shipping Service | Deliver active packages | Package ID, needed delivery location, contact channel if needed | Payment history, full customer profile |
| Notification Service | Send status updates | NotificationRef, chosen channel, status content | Raw address, document images |
| Assigned Support | Handle a case | Case ID, status, masked fields as needed | All orders outside assignment |
| Reconciliation Service | Reconcile payments | TransactionRef, amount, status code | Health notes, contact lists |
| Fraud-review team | Review specific alerts | Signals/records approved for the exact case | Full profiles for all members |
| Analytics Warehouse | Regional order count reports | Region, period, count/aggregate | Raw name, phone, full address |
| SRE | Diagnose errors | Correlation ID, error code, timestamp | Raw request bodies containing PII |
| QA/Test | Check contract formats | Synthetic fixtures and fake fields | Unmodified production snapshots |
| Valid document recipient | Receive records within request scope | Needed document/version, assessed content | Other people's records, out-of-scope files |
| OCR/verification provider | Verify specific fields | Only input/region needed for the task if feasible | Full document repository, unrelated data |

This matrix is an **example**, not automatically valid for every organization. Real implementations need **asset ID, policy version, schema version, owner, conditions, data category, classification, and retention**.

### 4.1. Every row needs contextual bindings

Do not stop at "Shipping Service may read phone." A complete specification must define:

- which orders, belonging to which tenant, assigned to which partner;
- **in-delivery** status vs. completed orders;
- whether the recipient needs the raw phone or a **relay/call proxy** suffices;
- one courier vs. the entire company having access;
- on-demand access vs. periodic bulk transfer;
- when permissions expire;
- whether the phone number is written to consumer logs or caches.

A context-free matrix can turn into an **overly broad allowlist**.

## 5. Separating "needing a value" from "needing an outcome"

Many operations do not need raw source evidence, only **a verified outcome**.

| Recipient asks | Potentially excessive raw data | Potentially sufficient substitute |
|---|---|---|
| Does this person meet the age requirement? | Exact date/month/year of birth | `ageEligibilityStatus` or approved threshold flag |
| Is the document valid? | Full document image, OCR text | `verificationRef`, status, timestamp |
| Can we deliver to this area? | Full address | Region code / serviceability status |
| Has an order been paid? | Payment instrument details | `paymentStatus`, transactionRef |
| What is the success rate? | Individual identifying records | Period-based counts and aggregates |
| Do we need to contact the customer? | Raw phone number for every service | Relay token/channel or bounded contact capability |
| Did an error occur? | Full request/response | Error code, traceRef, processing step |
| Is the action authorized? | Full identity profile | Authorization decision with scope and expiry |

**Substitution does not automatically mean anonymity.** A test status or verification flag tied to a record ID can still reveal sensitive info. Assess the category/classification and linkability of **derived data** rather than automatically downgrading labels.

### 5.1. Stepwise reduction principle

Try sequentially:

1. **No sharing:** can the recipient succeed using results it already has?
2. **Send status/answer only:** is a conclusion verified by a trusted source enough?
3. **Send a reference:** can the recipient call a task-scoped API instead of receiving a copy?
4. **Send projected fields:** only an explicit field set.
5. **Reduce precision:** region code instead of address, month instead of day.
6. **Mask/tokenize:** if distinguishing or conditional linking is still needed.
7. **Limited raw data:** only when genuinely necessary with permissions, purpose, duration, and audit.

This order is an **assessment framework**, not a rigid rule: for instance, a reference ID creating a new lookup path might be unsuitable if it increases unnecessary access. Evaluate the entire data path.

## 6. Minimal granularity: Record, field, precision, time

**Sharing minimization** comprises multiple independent layers:

| Layer | Question | Control example |
|---|---|---|
| **Asset** | Which dataset is shared? | Only orders, not full CustomerProfile |
| **Record/row** | Which records are shared? | Orders assigned to the recipient |
| **Field/column** | Which attributes are shared? | orderRef, status, deliveryWindow |
| **Precision** | How detailed must it be? | Region code, not full address |
| **Time** | For what range and until when? | Only during the active delivery trip |
| **Frequency** | Push all events or look up on demand? | On-demand when opening the task |
| **Recipient count** | One service or every subscriber? | Only registered, approved services |
| **Purpose** | For which exact business workflow? | Delivery, not marketing |
| **Lifecycle** | How long does the copy live? | Task-bound TTL, cleanup upon completion |

A payload with just 2 fields sent for **all customers** is still not minimal. A small file containing a single ID document image is not safe merely because its byte size is small.

### 6.1. Sharing too little can also cause harm

Do not blindly strip every field to the point where recipients cannot complete their task or safety risks arise. For example, an approved emergency or care service may genuinely need specific timely information. **Necessity** is evaluated by purpose, permissions, and real-world impact, not by the absolute lowest field count.

## 7. Needed datasets depend on business workflow state

Some fields are needed only in **one workflow state**:

- Before delivery: need service zone or drop-off point.
- During delivery: may need address and contact channel.
- After delivery: the carrier no longer needs raw contact access for completed jobs, barring a separate approved process.
- Upon complaint: the assigned handler may need exact case-related evidence.
- Upon case closure: access rights and temporary copies must be revoked/handled per lifecycle.
- When generating reports: analytics only needs aggregated results or approved metrics.

Do not create a `purpose=delivery` label and treat it as permanent access to all fields across the customer's lifetime.

### 7.1. "Just-in-time access" option

Instead of putting full addresses in every event, the recipient can fetch **the needed address at delivery time** from an API verifying **assigned order, actor, timestamp, and purpose**. This reduces copies at consumers that have not actually started the task.

The trade-off is handling availability, timeouts, and offline operation; if offline caching is required, enforce corresponding **scope, encryption, TTL, revocation, and cleanup**. Do not assume one pattern fits every environment.

## 8. How do data classification and labels affect sharing?

Labels may describe **data category**, **classification**, **purpose**, **recipient scope**, **identifiability**, and **retention**. These dimensions do not substitute for one another.

Illustrative metadata example:

~~~yaml
asset_id: commerce/orders/recipient_phone
asset_version: schema-v5
data_category: personal.contact.phone
classification: confidential
approved_purposes:
  - active_delivery
approved_recipients:
  - assigned_shipping_service
sharing_precision: contact_relay_preferred
retention_policy_ref: reviewed_contact_lifecycle
review_state: confirmed
~~~

A service with Confidential-equivalent clearance **is not automatically permitted to read all Confidential phone numbers**. Purpose, relationship, action, and row scope are required.

### 8.1. Missing or conflicting labels

- Unlabeled field: **do not infer Public**.
- Scanner and owner classify differently: review the evidence source; do not apply "last write wins."
- Container is Internal but field is Restricted: do not apply the container's lower label to the field.
- OCR output from a Restricted image is labeled Public: verify text content, pixels, metadata, and lineage.
- Two different taxonomies: require an approved mapping, not naive string matching.
- Conflicting purpose/recipient: do not use "pick the highest" or merge allowlists blindly.

During review, apply temporary controls commensurate with risk, prioritizing **not opening new unapproved sharing flows** while keeping essential workflows viable.

### 8.2. Label inheritance across copies and derivatives

A raw column copied into an event, file, or warehouse **does not lose its label automatically**. Hashing, tokenization, masking, or aggregation may alter sensitivity, but evaluate linkability and surviving mapping tables before changing protection levels on **derived copies**. Do not relabel the source merely because one output has reduced precision.

## 9. "Needed," "Not needed," and "Conditional" matrix

A detailed review matrix should distinguish three decision types:

| Data field | Shipping recipient | Notification recipient | Analytics recipient |
|---|---|---|---|
| Order reference | Needed to reconcile package | May need reference ID | Usually no personal ID needed when aggregating |
| Delivery status | Needed | Needed | Use aggregated status |
| Delivery location | Conditional, per delivery trip | Not needed | Aggregated region only if suitable |
| Raw phone | Only if no lower-data contact solution exists | Not needed if `notificationRef` exists | Not needed |
| Email | Not needed by default | Only if delivery channel requires, via proper mechanism | Not needed |
| Payment method details | Not needed | Not needed | Not needed |
| Delivery note | Conditional, minimal text for delivery trip | Not needed | Not needed |
| Identity document image | Not needed for standard delivery | Not needed | Not needed |
| Region code | May be needed for routing | Not needed for order notices | May be needed in aggregates |
| Aggregate order count | Not needed | Not needed | Needed for reports |
| Case-specific evidence | Only with separate approved task | Not needed | Not needed |

**"Not needed"** means do not send in **the flow under review**, not that the data is never valid in any workflow. A **"conditional"** field must carry explicit triggers, timeframe, actors, and approval evidence.

## 10. Recipient-specific data contracts

Use **dedicated data contracts per purpose/recipient**, rather than exporting full domain objects.

Example source data:

~~~json
{
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "recipientName": "DEMO-NAME",
  "recipientPhone": "DEMO-PHONE",
  "deliveryAddress": "DEMO-FULL-ADDRESS",
  "deliveryRegion": "REGION-DEMO",
  "paymentMethod": "CARD",
  "freeTextNote": "DEMO-NOTE",
  "customerHistoryRef": "HISTORY-DEMO"
}
~~~

A status notification contract may include only:

~~~json
{
  "eventType": "OrderDeliveryStatusChanged",
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-022"
}
~~~

Contract for aggregated reports:

~~~json
{
  "reportPeriod": "WEEK-DEMO-04",
  "regionCode": "REGION-DEMO",
  "totalOrders": 120,
  "lateOrders": 9
}
~~~

The contract for an assigned shipping worker can receive `deliveryLocationRef` and a controlled contact channel instead of the entire CustomerProfile.

### 10.1. Contract terms

A sharing contract should state:

| Component | Description |
|---|---|
| `contract_id/version` | Identity and schema/condition version |
| `purpose_ref` | Approved specific purpose |
| `producer` and `recipient` | Service/recipient identities |
| `asset_source` | Dataset and lineage |
| `allowed_fields` | Allowlist of emitted fields |
| `forbidden_fields` | Fields strictly excluded from this flow |
| `row_scope` | Tenant, assignment, case, status |
| `precision` | Raw, masked, coarsened, aggregate |
| `authorization` | Actor/recipient/relationship and action |
| `retention_ref` | Consumer copy lifecycle |
| `onward_sharing` | Onward sharing conditions |
| `audit_requirements` | Minimal evidence |
| `change_review` | When re-evaluation is required |

### 10.2. Do not treat schema registration as sharing approval

A schema registry indicates which fields a payload contains; it does not prove a recipient is authorized to receive them. A new field added to a DTO **should not automatically appear** in every consumer's events without reviewing purpose, labels, and scope.

## 11. Choosing a sharing pattern: push, pull, reference, aggregate

Each pattern has different minimization characteristics:

| Pattern | What the recipient receives | Advantages | What must be controlled |
|---|---|---|---|
| **Push full payload** | Pre-sent records | Fewer calls in some systems | Easily creates unneeded copies |
| **Push projected event** | Only fields needed by consumer | Clear field set, less data | Topic subscriptions and replay |
| **Pull by reference** | Reference ID; fetches data when needed | Permissions evaluated on read, reduces broad push | Endpoints, TTL, offline use, query limits |
| **Capability-based access** | Resource/time-bounded access grant | Task-exact access | Shared tokens/URLs, revocation |
| **Aggregate report** | Group figures | Reduces direct personal data | Small groups, inference via queries |
| **Verified answer** | Conclusion flag/status | No raw evidence emitted | Ensuring correctness and protecting state |
| **Secure view / query** | Query over controlled source | Avoids creating files at recipient | PEP, row/field/tenant, and audit |
| **File export** | Longer-lived copies | Fits record-keeping/offline tasks | Approvals, content limits, distribution/lifecycle |

No pattern is universally best. **Purpose, connectivity, error recovery, latency, and task criticality** govern the choice; every pattern still requires bounding recipients and data volume.

### 11.1. Decisions based on trust boundaries

If the recipient is a third-party service, the sharing path must also evaluate controls after data arrives. Being an internal API on the same network does not prove other employees or services within the organization may share all data. **Internal boundaries remain meaningful authorization boundaries**.

## 12. Recipient permissions: actor, action, resource, and purpose

**Recipient needs data** does not equate to **recipient is freely authorized to fetch data**. Authorization must check:

~~~text
Allow share iff
  producer is authorized to disclose
  AND recipient identity is verified
  AND recipient is approved for this purpose
  AND resource/record belongs to approved scope
  AND requested fields and precision are necessary
  AND action and timing are permitted
  AND policy obligations can be enforced
~~~

Examples:

- Shipping Service needs addresses for **assigned in-delivery orders**.
- Support needs masked phones only for **orders it handles**.
- Analytics needs regional counts **within the approved period**.
- A service account with broad database privileges **does not replace** recipient and purpose checks.

### 12.1. Do not trust self-asserted client data

Do not grant access if a client sends `recipient=approved`, `purpose=delivery`, `classification=public`, or an unverified `tenantId`. The server retrieves identity, roles, relationships, task states, and labels from **governed trusted sources**.

### 12.2. PEP/PDP and enforcement

In a policy-engine architecture:

- **PAP:** governs policies and versions.
- **PDP:** decides whether the dataset may be shared for the recipient/purpose.
- **PIP:** provides labels, actors, relationships, recipient registry, and workflow state.
- **PEP:** at APIs, producers, workers, download endpoints, or DB adapters, enforces row/field filtering, masking, volume limits, and audits.

If the PDP returns **ALLOW with an obligation to mask phone** yet the PEP sends the raw phone, the policy **is not properly enforced**. A boolean ALLOW is insufficient if the output still contains out-of-scope data.

## 13. Designing a sharing-minimization architecture

```mermaid
flowchart TD
    A[(Labeled source data)] --> B[Producer receives task request]
    B --> C[PIP: identity, purpose, recipient, labels, assignment]
    C --> D[PDP: sharing decision]
    D --> E{Allowed within exact scope?}
    E -->|No| F[Deny/review + minimal audit]
    E -->|Yes| G[PEP: row/field projection + coarsening]
    G --> H{Output type}
    H -->|Status/reference| I[Minimal info]
    H -->|Aggregate| J[Evaluated metrics]
    H -->|Conditional raw| K[Strengthened scope and permissions]
    I --> L[Recipient-specific contract]
    J --> L
    K --> L
    L --> M[Secure transport + consumer controls]
    M --> N[Retention, secondary-use rights, audit and deletion]
```

### 13.1. "Enforce before egress" principle

Filter and reduce data **before the payload crosses the producer boundary**. If an application serializes an entire domain object expecting the recipient to drop unneeded fields, copies **in brokers, proxies, loggers, APM, DLQs, and caches** may already contain excess information.

### 13.2. Reducing leaks through errors

Do not check only successful responses. Validation errors, stack traces, retry payloads, dead-letter queues, tracing baggage, and debug logs can capture raw bodies even when the primary path uses minimal DTOs.

## 14. Limiting record lists and bulk access

A recipient authorized to receive **order statuses** is not automatically allowed to receive statuses for **every order**. Apply:

- row scope by tenant, owner, assignment, and status;
- required data period;
- approved case lists;
- per-request and period-total record limits;
- API pagination checks to prevent harvesting the full set;
- separate controls for bulk export vs. single-record read;
- limits on subscribers and streaming flows;
- monitoring repeated queries reconstructing large data volumes.

### 14.1. Example constrained query

~~~sql
-- Illustrative: trusted_* verified on the server.
-- Recipient sharing permissions must be checked separately.
SELECT
    o.order_ref,
    o.status,
    o.delivery_region
FROM orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.order_ref = :approved_order_ref
  AND EXISTS (
      SELECT 1
      FROM shipping_assignments AS a
      WHERE a.order_ref = o.order_ref
        AND a.shipping_service_id = :trusted_recipient_id
        AND a.active = TRUE
  );
~~~

This query does not return the raw address. A subsequent task-approved step may retrieve the necessary address. Never run `SELECT *` and filter on the client.

### 14.2. Bulk access can be chunked

A 100-record limit per call is ineffective if a recipient can call 1,000 times. Track **cumulative budgets per actor/service, purpose, case, recipient, and time window**, matched to risk. Do not adopt one universal row threshold as policy.

## 15. How much precision does the recipient need?

A field often has multiple representations:

| Form | Example | When suitable |
|---|---|---|
| **Raw value** | Full delivery address | Only the service/person actually delivering |
| **Masked** | Phone showing only last 4 digits | Display to recognize a record |
| **Coarse value** | Region code instead of detailed address | Route planning, regional reports if sufficient |
| **Derived flag** | `serviceable=true` | Determining serviceability |
| **Token/reference** | `contactRef`, `documentRef` | Authorized lookup when needed |
| **Aggregate** | Weekly order count | Operational reporting |
| **Suppressed** | Omit field | Recipient has no need |
| **Redacted artifact** | PDF/image with sensitive parts removed | Sharing exact permitted portions of evidence |

### 15.1. Server-side masking

If a consumer lacks raw phone permissions, do not send the raw number and ask the consumer to mask it. **Masked data must be what actually leaves the producer**. A UI with a CSS overlay can still download raw values over the network.

### 15.2. Tokenization is not inherently anonymous

Tokens can link data across tables or be reverse-mapped by authorized services. Recipients can infer identities if mapping tables are exposed or auxiliary fields exist. Define **reversibility, token scope, permissions, and mapping retention**.

### 15.3. Aggregation must resist inference

A health report showing only counts per facility and date can expose individuals when groups are very small. Do not treat an aggregated report as Public by default. Assess small groups, repeated queries, external data linking, and granularity.

## 16. Sharing via APIs: Recipient-specific data contracts

One generic endpoint `GET /customer/{id}` returning the full profile to every consumer is hard to govern. Split into:

~~~text
GET /orders/{ref}/status
GET /orders/{ref}/delivery-contact
GET /cases/{ref}/support-summary
GET /reports/delivery-by-region
~~~

URL names are illustrative. What matters is **task-specific contracts**, not necessarily separate physical endpoints if strict policies safely filter fields and rows.

### 16.1. APIs do not emit every database-backed field

A response schema can be built from an **allowlist**:

~~~json
{
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "deliveryWindow": "2026-01-15 AM"
}
~~~

This example omits name, phone, address, and notes because the recipient only needs to send status notifications. If the recipient needs contact capability under a separate workflow, the server verifies assignment and returns the right contact capability or needed fields.

### 16.2. Separate "read" and "share" operations

An actor authorized to view raw contact info in a dashboard is not automatically authorized to:

- export CSVs;
- send external webhooks;
- download document images;
- broadcast events to all consumers;
- feed data into analytics or AI systems.

Each action alters **recipients, retention capability, and purpose**; authorization must distinguish them.

### 16.3. Schema evolution pitfalls

If DTOs are auto-generated from entities, a new column like `healthNote` can appear in responses when serializers upgrade. Use versioned contracts/field allowlists, test backward/forward compatibility, and gate changes—do not automatically expose new sensitive fields to existing recipients.

## 17. Sharing via events/queues: Emit only what subscribers need

An event producer often tempts teams to use one shared object for all downstream consumers:

~~~text
Order Entity
  -> OrderCreated event
    -> Shipping
    -> Notifications
    -> Analytics
    -> Support
~~~

If the event contains full address, phone, payment, and free-text notes, every subscriber can receive unneeded data.

### 17.1. Split event contracts by task

~~~mermaid
flowchart LR
    A[(Orders DB)] --> B[Order Service]
    B --> C[OrderStatusChanged: ref + status]
    B --> D[ShipmentAssigned: scoped contact reference]
    B --> E[DeliveryRegionAggregate: counts]
    C --> F[Notification]
    D --> G[Assigned Shipping]
    E --> H[Analytics]
~~~

In real architectures, separate topics, distinct message types, or other filtering/authorization mechanisms may be used. The goal is ensuring **consumers receive no out-of-scope fields**, rather than enforcing one fixed topology.

### 17.2. Consumer-side dropping does not achieve minimization

If an event contains raw phone numbers and the notification consumer discards them before saving, raw phone numbers still traversed the broker, network, retries, DLQ, and possibly traces. Reduce at the producer or boundary before emission.

### 17.3. Replay and new recipients

A new consumer granted subscription rights should not automatically receive permission to read the entire history of old events containing sensitive data. Assess **message history, topic retention, consumer groups, replay capability, and legacy schemas** before onboarding a new recipient.

## 18. Sharing via files/exports/email

Files tend to create hard-to-revoke copies. A recipient needing a specific record does not automatically need full transaction data.

| Channel | Risk | Measure |
|---|---|---|
| CSV/XLSX | Many rows/fields; hidden sheets, formulas | Row/field allowlist, inspect actual file |
| PDF | Text layers, annotations, embedded files, metadata | True redaction, inspect hidden content |
| ZIP | Accidentally packaging wrong files or folders | Component manifest, file count limit |
| Email attachment | Copies in mailboxes, devices, and backups | Verify recipient, consider controlled links |
| Signed URL | Recipient forwards active URL | Appropriately short TTL, auth/revocation by risk |
| Shared drive | Overly broad folder permissions | Resource-level permissions and lifecycle |
| SFTP/batch transfer | Periodic payloads no longer needed | Contract, recipients, schedule, post-transfer controls |

### 18.1. PDF/image masking must be real

A PDF with black boxes drawn over text may still contain a text layer; an image with a UI overlay may still serve the raw file. For partially shared documents, **generate technically valid redacted versions**, inspecting pixels, metadata, annotations, thumbnails, and embedded files prior to release.

### 18.2. CSV formula injection and format safety

User-entered text fields can be interpreted as formulas by spreadsheet software when opening CSVs. When supporting this format, generate files using libraries and escaping/text-typing strategies tested against target applications. Format safety controls **complement** field minimization.

### 18.3. Reduce export frequency

A recipient needing weekly reports does not need full data every hour. Use dashboards, authorized API queries, or on-demand aggregated reports. Frequency thresholds and retention must align with task and risk, not a single universal number.

## 19. External recipients: Scope, conditions, and secondary use

A partner may have a legitimate reason to receive data, yet sharing across organizational boundaries requires clear assessment of:

1. **Standing and identity:** which organization/individual is the recipient, and who owns the endpoint?
2. **Purpose:** specific approved task; can the recipient reuse it further?
3. **Processing conditions:** valid basis/approval/policy for the data and destination.
4. **Data categories:** which data types, and are sensitive categories needing special measures present?
5. **Fields and granularity:** can outcomes, tokens, or aggregates replace raw data?
6. **Jurisdiction/infrastructure:** storage and processing locations, transit paths, and sub-systems.
7. **Onward sharing:** any subprocessors/sub-recipients and under what conditions?
8. **Retention/deletion:** how long will the recipient retain data, and how is cessation/deletion/restriction evidenced?
9. **Security:** identity, access, encryption, audit, incident handling, and access reviews.
10. **Exit/revocation:** relationship termination, changing conditions, vendor transition.
11. **Evidence:** contracts, schema versions, owners, and runtime verification.

Detailed legal and contractual requirements **depend on the applicable framework, data types, and relationship between parties**; this lesson does not assume a universal list of rules or mandatory deadlines.

### 19.1. "Having a contract" does not prove every field is needed

A contract can establish processing conditions, yet **dataset necessity** must be assessed separately. Do not send full `CustomerProfile` merely because a partner signed a security agreement.

### 19.2. Onward sharing and sub-recipients

If the primary recipient forwards payloads to email tools, cloud storage, or subcontracting firms, new recipients and copies may arise. Verify onward sharing conditions and do not assume producer-side permissions suffice for the entire chain.

## 20. Least disclosure principle with AI/OCR providers

An AI/OCR workflow is a sharing activity whenever data leaves an appropriate control boundary to a provider or external service.

For example, a system only wants to verify **a document ID field**. Instead of sending the entire document image, designers should assess:

- can verification happen at source or via already extracted fields;
- does the provider truly need the full image or only the target crop region;
- would cropping omit anti-spoofing cues or reduce reliability;
- where are OCR text, bounding boxes, thumbnails, embeddings, and logs stored;
- who can view raw/cropped images and outputs;
- may the provider use data for secondary purposes or retain it further;
- when deletion is needed, is there a way to handle images, text, caches, logs, backups, and test copies.

**Do not send real data into provider prompts, file uploads, or logs merely for debugging convenience.** Model outputs may also contain sensitive data or information inferred from sources.

### 20.1. Treat data from recipients as untrusted for control purposes

OCR contents, documents, and external responses may contain instructions unrelated to the task. Do not let input data or text inside documents automatically expand access permissions, change recipients, or trigger exports of additional assets; system actions must follow verified policies and permissions.

## 21. Detecting and preventing out-of-allowlist sharing

When a producer receives a request for a recipient:

- Verify recipient identity and policy from a trusted registry.
- Accept only **purposes** approved for the workflow.
- Derive `allowed_fields` from the contract; do not trust client-asserted lists.
- Apply row/tenant/assignment scope from business systems.
- Check label status and policy version.
- Filter nested objects, attachments, metadata, and error paths.
- Block/flag for review when unapproved new fields appear.
- Write audit metadata rather than copying payloads into tickets.
- Verify actual API/event/file responses.

### 21.1. Unknown fields: reject or strip?

When a client or producer adds a field outside the contract, you can:

- **Reject:** catch contract violations early, preventing transmission of new data.
- **Controlled strip:** used when compatibility is required; remove fields before sending/logging and record discrepancies at metadata level.

Do not silently serialize full objects downstream hoping consumers drop fields. Choose reject or strip per implementation strategy, but **never share data outside the allowlist**.

## 22. Pseudo policy-as-code for recipient needs

The YAML below illustrates how to express decisions. **This is not a mandatory configuration format for any specific product.**

~~~yaml
policy_id: recipient_minimal_disclosure
version: 3
taxonomy_ref: company-classification-v2
defaults:
  new_recipient: deny_until_approved
  unknown_field_or_label: review_required
  missing_purpose: deny_new_sharing
  unapproved_onward_sharing: deny
  raw_personal_data_in_operational_log: forbidden

contracts:
  - id: SHIPPING_ACTIVE_DELIVERY
    producer: order_service
    recipient: assigned_shipping_service
    purpose: active_delivery
    row_scope:
      tenant: trusted_identity
      order_assignment: active
    allowed_fields:
      - order_ref
      - delivery_location_ref
      - delivery_window
      - contact_relay_ref
    forbidden_fields:
      - payment_method
      - customer_history_ref
      - identity_document_image
    precision:
      raw_contact: only_by_separate_approved_action
    lifecycle_ref: reviewed_active_delivery_lifecycle
    onward_sharing: only_approved_subrecipients

  - id: ORDER_STATUS_NOTIFICATION
    producer: order_service
    recipient: notification_service
    purpose: order_status_notification
    allowed_fields:
      - order_ref
      - status
      - notification_ref
    forbidden_fields:
      - recipient_phone
      - full_delivery_address
      - free_text_note
      - payment_method
    lifecycle_ref: reviewed_notification_lifecycle

  - id: DELIVERY_REGION_REPORTING
    producer: analytics_projection_service
    recipient: approved_operations_analytics
    purpose: region_delivery_reporting
    allowed_fields:
      - region_code
      - report_period
      - total_orders
      - late_orders
    require_aggregation_risk_review: true
    lifecycle_ref: reviewed_aggregate_lifecycle

controls:
  require_recipient_identity: true
  require_purpose_and_action_auth: true
  require_server_side_field_projection: true
  check_bulk_scope_and_budget: true
  record_metadata_only_audit: true
  review_contract_changes: true
  verify_downstream_copies: true
~~~

`lifecycle_ref` values represent policy references without specifying exact day counts. Fields like `contact_relay_ref` or `notification_ref` remain linkable and require corresponding permissions and retention.

### 22.1. Why are individual contracts needed?

Merely attaching `classification=Confidential` to the entire customer object does not tell the system which fields to send to shipping vs. analytics. **Recipient-specific contracts connect business need to field projection and enforcement.**

## 23. Pseudocode for enforcing minimal sharing

~~~text
function shareForTask(actorToken, taskRef, recipientRef, requestedAction):
    actor = verifyActorFromTrustedIdentity(actorToken)
    task = loadTrustedWorkflow(taskRef)

    if actor invalid or task unavailable:
        return SAFE_DENY

    recipient = recipientRegistry.resolveAndVerify(recipientRef)
    purpose = resolveApprovedPurpose(task, requestedAction)
    contract = loadApprovedContract(task.type, recipient, purpose)

    if recipient invalid or contract missing:
        auditMetadataOnly("SHARE_REVIEW_OR_DENY", taskRef)
        return SAFE_DENY_OR_REVIEW

    if not authorize(actor, requestedAction, task.resource, recipient):
        return SAFE_DENY

    labels = loadApprovedLabels(task.resource, contract.version)
    if labels unknown or policyConflict(labels):
        return RISK_BASED_REVIEW_WITHOUT_NEW_UNAPPROVED_EGRESS

    rowScope = intersect(
        contract.rowScope,
        trustedTenantAndAssignments(task, actor, recipient)
    )

    fields = intersect(
        contract.allowedFields,
        fieldsNecessaryFor(purpose, task.state),
        fieldsAuthorizedForRecipient(recipient, labels)
    )

    if fields contain forbidden or unauthorized fields:
        return SAFE_DENY

    payload = sourceRepository.readProjection(rowScope, fields)
    payload = applyRequiredMaskingAndCoarsening(payload, contract)

    enforceRecordCountTimeRecipientAndExpiry(contract, payload)
    validateAgainstRecipientSchema(payload, contract)

    sendViaApprovedChannel(recipient, payload)
    auditOnlyDecisionAndContractMetadata(actor, recipient, task, contract)

    return SHARE_ACCEPTED

# Do not log raw payloads on validation failure.
# If the consumer needs more detailed information, require a new
# approved action/contract; do not widen by default.
~~~

### 23.1. Considerations for real-world implementation

- **TOCTOU:** permissions and assignments can change between checking and sending payloads.
- **Concurrency:** multiple concurrent sharing jobs may exceed budgets.
- **Idempotency/retries:** avoid duplicate payloads or lingering copies.
- **Schema evolution:** do not auto-include new fields from source entities.
- **Error handling:** do not log raw requests/responses.
- **Temporary storage:** files, queues, and caches have lifecycles and permissions.
- **Coverage:** cannot prove all paths are controlled if BI/admin tools or separate exports remain open.
- **Policy failure:** do not turn missing labels/registries into "send everything just to be safe."

## 24. Data sharing is a process, not a single send

A recipient may continue to:

1. Store payloads in its own database.
2. Cache information for offline applications.
3. Emit new events to sub-recipients.
4. Create report files, exports, or attachments.
5. Write raw payloads into logs, traces, or APM.
6. Take backups or copy into test environments.
7. Join data with other sources to create profiles/derived data.
8. Retain history after the original task ends.

Thus, reviewing "what the recipient needs" must extend to **downstream copies and purposes that can be observed and governed within approved relationships**.

### 24.1. Minimal sharing manifest

~~~yaml
share_ref: SHARE-DEMO-033
producer: order_service
recipient_ref: assigned_shipping_service
purpose_ref: active_delivery
contract_ref: SHIPPING_ACTIVE_DELIVERY-v3
data_source_ref: commerce/orders
row_scope_ref: approved_active_shipments
fields_disclosed:
  - order_ref
  - delivery_location_ref
  - delivery_window
  - contact_relay_ref
classification_review: confirmed
distribution_channel: authenticated_api
lifecycle_ref: reviewed_active_delivery_lifecycle
audit_state: accepted
raw_data_in_audit: false
~~~

The manifest is auditable metadata containing no real names, phone numbers, or addresses. Because references can still link to individuals, separate permissions and retention apply.

## 25. Secondary-use rights and purpose limitation

Data reaching a recipient for **purpose A** does not entitle the recipient to use it for **purpose B**.

Examples:

- A shipping address for delivery **does not automatically become** an address for marketing.
- Document images sent for verification **do not automatically become** images for model training.
- Diagnostic logs containing reference IDs **are not automatically customer behavioral analytics data**.
- Case reconciliation files **are not automatically allowed to be stored** in a product-development data lake.

When a new purpose is requested, **reassess necessity, data types, processing conditions, recipients, scope, and retention**. Do not simply append a string to `approved_purposes` and treat all existing copies as valid.

### 25.1. Avoid overly broad interpretations of consent or approvals

If an activity relies on consent or another basis/condition under an applicable framework, controls must bind to **actual purpose and scope**. One checkbox for function A does not authorize function B; meanwhile, not every processing activity uses the same consent mechanism. Specialists must verify appropriate conditions rather than inferring from data labels.

## 26. Retention and deletion after sharing

Each recipient has its own copies and retention limits. A source required to retain records under verified obligations **does not mean** every recipient must keep full exports for the same duration.

| Copy | Purpose | Lifecycle questions |
|---|---|---|
| Source database | Transactions, task/obligation records | What portion must be retained and which permissions remain active? |
| Recipient database | Executing approved task | When the task ends, what needs to be stored? |
| Recipient cache | Speedup/offline operation | TTL, invalidation, and assignment revocation |
| Events/topics/DLQ | Delivery/retries | Do they hold out-of-contract fields? Retention limit? |
| Export files | Task reading/handoff | Can authorized queries replace them? |
| Emails/attachments | Sending information | Who received them; which mailboxes/backups store them? |
| Object storage | Storing shared copies | URLs, ACLs, object versions, lifecycle |
| Logs/APM | Diagnostics | Are raw payloads needed? Which metadata should be kept? |
| Backups | Recovery | Post-restore checks needed to prevent resurrecting expired copies |
| Dev/test | Testing | Can synthetic data be used? |
| Sub-recipient | Performing approved subtasks | Contract basis, duration, and evidence? |

### 26.1. Revocation does not delete all copies

Revoking API keys or expiring signed URLs can stop **new access**, but does not delete files the recipient already downloaded. Distinguish **revocation of access**, **deletion at controlled stores**, **termination of purpose**, and **downstream deletion obligations**.

Do not claim "cleanly deleted everywhere" if immutable backups, external recipients, or unconfirmed stores remain.

### 26.2. When deletion or processing restriction is requested

Verify the exact record, data types, request, purpose, and approved retention exceptions/obligations. Then define actions across **the source and each recipient/copy**, recording execution states and appropriate usage restrictions. Do not apply a single TTL to every copy.

## 27. Reviewing when recipients or tasks change

Changes requiring re-evaluation:

- A new recipient is added to a topic/event.
- A service receives additional fields in an API contract.
- A webhook switches to another provider or endpoint.
- A recipient begins persisting payloads instead of transient processing.
- Data moves to another country/region/infrastructure under new configuration.
- Usage changes: from delivery to profiling/analytics.
- New sensitive data appears in the source.
- Record counts, fields, reporting periods, or bulk frequencies expand.
- Another team is granted permission to reuse old exports.
- Subprocessors, sub-recipients, or AI services are added.
- Scanner/catalog labels change, creating a classification conflict.
- A feature ends while caches, backups, and files still hold data.
- Retention policies or sharing conditions change.

### 27.1. Do not apply "last write wins" to labels

If metadata syncs from Restricted to Internal without an approval decision, the recipient should not automatically gain permission to receive raw data. Preserve provenance and conflict states, evaluate evidence, and maintain appropriate interim protections.

### 27.2. Contract versions and transitions

Schema changes must have versions, approvers, effective dates, compatibility policies, and tests for legacy consumers. If a change expands data exposure, do not roll out solely because CI schema checks pass. **A valid schema does not equal a valid sharing scope**.

## 28. Testing that recipients receive the right data

A test suite must verify what **actually leaves the producer and arrives at the recipient**, including error paths and copies.

| Test case | Expected result |
|---|---|
| Notification receives order status | No phone/address/payment in payload |
| Shipping requests assigned order | Only needed fields, right task and timing |
| Shipping requests unassigned order | Server denies; nothing leaked via errors |
| Analytics receives regional report | No raw contacts or out-of-contract personal data |
| Producer adds new `sensitiveNote` | Field does not leak into old events/APIs |
| New consumer subscribes to topic | Requires recipient, historical message, and contract assessment |
| Client self-claims `purpose=approved` | Server validates; does not open permissions from header |
| Unapproved or conflicting label | Does not auto-open new flows with raw fields |
| Masked recipient | No raw values in network/responses/attachments |
| Redacted PDF | Removed content absent from text layers/metadata |
| Small-group report | Inference risk assessed before sharing |
| File export with hidden sheet | Inspected and out-of-contract content removed |
| Recipient fetches pages repeatedly | Budgets and row scope prevent out-of-task harvesting |
| Service account revoked | Workers/downloads revalidate permissions |
| Retry/webhook failure | Does not log raw bodies or create unbounded copies |
| DLQ holds old events | Retention, permissions, and payloads checked |
| Provider stores images/OCR | Destination, processing conditions, and lifecycle reviewed |
| Production snapshot to QA | Does not auto-grant broad access; use synthetic |
| Order completed | Raw contact access expires per policy |
| Backup restore | Expired/restricted data not served automatically |
| Sending to another recipient | Does not reuse approval for unapproved parties |

### 28.1. Given–When–Then

~~~text
Given:
  - Order Service holds name, phone, address, and payment fields
  - Notification Service may only send status updates
  - contract approves only orderRef, status, notificationRef
When:
  - producer emits OrderStatusChanged
Then:
  - payload has only the three approved fields
  - no raw contact appears in events, DLQs, logs, traces
  - schema drift is controlled when fields are added at source

Given:
  - Shipping Service is assigned order A in tenant X
  - order B is outside its assignment
When:
  - service requests contact data for order B
Then:
  - producer/API denies on the server
  - no name/phone/address returned in body or errors
  - audit logs reason code, no raw data

Given:
  - Analytics needs regional order counts
  - source has addresses and phone numbers
When:
  - weekly report is generated
Then:
  - consumer receives reviewed aggregates
  - receives no row-level customer data
  - small groups are evaluated prior to release

Given:
  - data was shared with a recipient with a task-bound TTL
  - task has ended and policy record transitioned state
When:
  - recipient attempts to fetch raw data again
Then:
  - access is re-evaluated and denied if no longer authorized
  - caches/exports are handled per approved lifecycle
~~~

**Unit tests of field-selection functions are not enough.** Integration tests must cover serializers, API gateways, brokers, workers, object stores, downloads, and actual consumers—along with errors, retries, timeouts, stale caches, and concurrency.

## 29. Auditable metrics and evidence

| Metric | Purpose | Limitation |
|---|---|---|
| Share of recipients with confirmed purpose/contract/owner | Measures sharing-flow governance | Complete metadata does not prove correct runtime |
| Shared field count by recipient/purpose | Detects payload bloat | Field count does not reflect full sensitivity |
| Raw fields replaced by status/aggregate | Tracks granularity reduction | Derived data still requires assessment |
| Share of contract changes reviewed | Prevents schema drift | Formal review alone fails without verification |
| Out-of-allowlist data detected in APIs/events | Measures enforcement drift | Depends on test coverage |
| Volume per recipient and period | Detects anomalous bulk reads | Cannot automatically conclude abuse |
| Sharing flows retired when purpose ends | Reduces unneeded flows | Must keep legitimate tasks working |
| Expired copies (cache/export/DLQ) | Checks lifecycle | External copies may not be observable |
| Time to revoke access on task completion | Evaluates revocation effectiveness | Does not delete already downloaded files |
| Share of providers/sub-recipients assessed | Checks onward sharing | Must verify actual channels |
| Conflicts/missing labels/coverage gaps | Assesses decision inputs | "None detected" does not mean no data exists |
| Findings reverified via actual payloads | Measures remediation effectiveness | Tests must use valid sources and synthetic data |

**Do not set "zero sharing flows" as the sole goal.** Legitimate tasks need data. A better goal is **every flow having a purpose, exact dataset, exact recipient, and lifecycle provable via observable data**.

Audits should record `recipientRef`, `contractRef`, `purposeRef`, `assetRef`, timestamp, policy version, decision, verification scope, and outcome, **without storing full payloads**.

## 30. Common design mistakes

**Mistake 1 — "Partner has a contract, so send the full profile."**  
A contract does not prove every field is needed for a task. Specific field/row scope and purpose are required.

**Mistake 2 — "Same company means no recipient limits needed."**  
Another internal service still has distinct purposes, permissions, and copies.

**Mistake 3 — "If the consumer doesn't use it, it can drop the field."**  
Raw data already left the producer and can appear in brokers, proxies, logs, and DLQs.

**Mistake 4 — "Just add a Confidential label to the payload."**  
Labels are metadata; they do not replace authorization, projection, and retention.

**Mistake 5 — "Tokenized/hashed data is guaranteed anonymous."**  
Mappings, guessing, or linking with other sources still exist.

**Mistake 6 — "Read role suffices for exporting."**  
Bulk exports and `share_external` are distinct operations from viewing one record.

**Mistake 7 — "Expired signed URL means the file is deleted everywhere."**  
The recipient may have downloaded and saved copies.

**Mistake 8 — "Aggregates without names are Public."**  
Small groups or combined queries can still allow inference.

**Mistake 9 — "Assigning a lower label to copies is fine."**  
A raw copy does not become less sensitive; lineage and transformation assessment are required.

**Mistake 10 — "Source retention applies to all recipients."**  
Each copy has its own purpose/obligations and schedule; one cannot always adopt the longest retention period.

**Mistake 11 — "Hiding info in the UI reduces sharing."**  
The API may still transmit raw values to browsers or providers.

**Mistake 12 — "AI/OCR providers are harmless intermediaries."**  
Files, OCR text, prompts, logs, and derived data can persist across new boundaries.

## 31. Practical scenario: Four recipients in a delivery system

An order management platform holds this asset:

~~~text
orders(
  order_ref,
  tenant_id,
  recipient_name,
  recipient_phone,
  delivery_address,
  region_code,
  status,
  payment_reference,
  order_amount,
  delivery_note,
  customer_history_ref,
  identity_document_ref,
  created_at,
  updated_at
)
~~~

Four recipients want data:

1. **Shipping Partner:** dispatch and contact recipients during active deliveries.
2. **Notification Service:** send order status notifications.
3. **Analytics Team:** report order counts and late delivery rates by region.
4. **Support Team:** resolve specific case complaints.

The dev team initially wants to send the full `OrderEntity` over a shared topic so each consumer picks needed fields. The topic has long retention and many subscribers; producer errors write raw events to logs. A daily job also exports CSVs of all orders to multiple email addresses, and staging uses production snapshots.

### 31.1. Defining each recipient's needs

| Recipient | Task | Suggested minimal data | Additional conditions |
|---|---|---|---|
| Shipping Partner | Active delivery | orderRef, deliveryWindow, deliveryLocationRef, contactRelayRef | Assigned orders only; access expires on task end |
| Notification Service | Send statuses | orderRef, status, notificationRef | No phone/address if relay suffices |
| Analytics Team | Regional reporting | regionCode, period, totalCount, lateCount | Aggregates, small-group assessment |
| Support Team | View assigned complaints | caseRef, orderRef, status, masked info or case-required evidence | Row/field/tenant access and assignment duration |

This is a reference design and must be confirmed by owners against business and implementation realities.

### 31.2. Splitting events

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-022"
}
~~~

~~~json
{
  "eventType": "ShipmentAssigned",
  "orderRef": "ORDER-DEMO-087",
  "deliveryLocationRef": "LOCATION-DEMO-058",
  "contactRelayRef": "CONTACT-DEMO-044",
  "deliveryWindow": "2026-01-15 AM"
}
~~~

Reference codes still require authorization when dereferenced. Do not design `contactRef` as a "forever-readable token for anyone holding it."

### 31.3. Advanced challenge: Shipping Partner needs addresses offline

Some couriers operate without network connectivity. One cannot simply ban all local copies if doing so breaks task execution. Evaluate:

- Can **only accepted trips** be downloaded, solely for the active shift?
- Which exact fields does local cache hold—does it need document images?
- Is data protected on-device with TTL or post-trip deletion mechanisms?
- What happens if a device is lost or a courier ends a shift?
- Does the offline app send raw data into crash logs or analytics SDKs?
- Upon reconnecting, are assignments re-verified and expired data purged?

This illustrates **contextual minimization**: not banning copies mechanically, but bounding offline copies to true need and lifecycle.

### 31.4. Discrepancies to remediate

| Current state | Why it is not minimal | Remediation approach |
|---|---|---|
| Full OrderEntity on every topic | All consumers get out-of-task data | Recipient-specific contracts/events |
| Overly long topic retention | Raw copies persist beyond need | Retention by event type and purpose |
| Loggers capture raw payloads | Sensitive copies in observability | Metadata-only logging and clean old logs |
| Analytics pulls deliveryAddress | Only needs region and rates | Projection/aggregation |
| Support views all orders | No assignment checks | Row/tenant/case-level policy |
| Shipping receives paymentReference | Unrelated to delivery | Remove from contract |
| Daily CSV of all orders | Too broad, many email copies | On-demand/aggregates and recipient approval |
| Staging holds raw production | Sharing path into test environments | Synthetic data or reviewed handling |
| Staff view orders post-trip | Access not time-bounded | Revalidate, TTL, revoke |
| Verification docs in shared event | Exposes highly sensitive data | Task-scoped status/ref only; docs via separate path |

### 31.5. Execution plan

1. Inventory recipients, topics, APIs, CSVs, logs, storage, and copies.
2. Confirm each **task outcome** and indispensable fields.
3. Choose **status/ref/aggregate** over raw where sufficient; assess derived risks.
4. Author versioned contracts and schemas per recipient.
5. Implement producer-side projection, assignment/tenant authorization, and identity checks.
6. Define separate permissions for `read_raw`, export, onward share, and download.
7. Block out-of-allowlist fields and review new schemas prior to release.
8. Update retention periods, permissions, test fixtures, and old-copy cleanup workflows.
9. Test real events, logs, DLQs, files, caches, offline flows, and restores.
10. Monitor drift, owner approvals, and evidence post-rollout.

### 31.6. Acceptance criteria

- Every recipient has a clear purpose, actor/identity, field allowlist, row scope, and lifecycle.
- No payment, `customerHistory`, or `identityDocumentRef` in events that do not need them.
- Analytics receives only task-sufficient aggregates.
- Support cannot view other cases or tenants.
- Shipping retains no raw access post-task, barring a separate justified workflow.
- Out-of-contract payloads do not leak via retries, logs, DLQs, exports, or tests.
- Field or recipient contract changes are reviewed and verified against runtime content.
- Old files/copies are handled per verified retention and obligation sources.
- Audits contain metadata and test results; no raw customer data copied into tickets.

### 31.7. Self-check questions

1. How do recipient, requester, and data owner differ?
2. Why can permission to receive a full `OrderEntity` not be inferred from service authentication?
3. When does `verificationStatus` suffice instead of a document image?
4. Why are recipient-specific data contracts better than one shared event containing all fields?
5. When is a reference code or token still data requiring protection?
6. What must be verified when a recipient can onward-share to sub-recipients?
7. Is a report containing only `regionCode` and counts guaranteed non-sensitive?
8. Does revoking API permissions delete already-downloaded partner files?
9. How do you protect delivery tasks needing offline support without keeping data too long?
10. What must happen when a source schema adds a sensitive field?
11. Does an approved Confidential label automatically grant recipients export permissions?
12. Which criteria prove minimization is effective at brokers, logs, and actual recipients?

## 32. Review checklist for "What does the recipient need?" before opening a flow

- **Task outcome:** Exact output the recipient needs to produce is described.
- **Purpose:** Purpose and processing conditions verified, not just a generic label.
- **Identity:** Recipient verified, distinguishing actual receivers and intermediaries.
- **Scope:** Tenant/record/assignment/workflow state and time window defined.
- **Field necessity:** Each field justified; raw entities not serialized by default.
- **Precision:** Status, reference, masking, aggregation, or coarsening considered before raw.
- **Data labels:** Category, classification, label source, version, and review status recorded.
- **Permissions:** `share` action checked separately from `read`, `export`, and onward sharing.
- **Recipient contract:** Allowlist/forbidlist, schema version, owner, and purpose defined.
- **Change management:** New fields, new recipients, and new purposes trigger review.
- **Push/pull:** On-demand API considered instead of pushing full payloads everywhere.
- **Bulk:** Record, volume, frequency, and cumulative limits enforced.
- **Transport:** Approved channels used with accurate recipient identification.
- **File safety:** Real PDF/image redaction; CSV/XLSX checked for hidden content and metadata.
- **Onward sharing:** Conditions and limits defined for subprocessors/sub-recipients.
- **Logs:** Raw data excluded from logs, traces, DLQs, or broad-access audits.
- **Nonproduction:** Synthetic data used for tests; real records not sent to staging automatically.
- **Retention:** Every recipient and copy has a lifecycle, with approved exceptions where needed.
- **Revocation:** Means exist to stop new access and handle copies within control scope.
- **Runtime verification:** Real payloads tested across API/event/file paths and error branches.
- **Evidence:** Owner, policy/contract version, review evidence, and unverified gaps documented.

## 33. Summary

The question **"What does the recipient need?"** sits at the heart of **sharing minimization**. Rather than starting from database column lists or the convenience of a domain object, start from **the recipient's task output, defined purpose, concrete task, record scope, and sufficient granularity**.

The practical workflow is **identify real recipient → describe task/purpose → build field–recipient–condition matrix → pick least data or derived outcomes → write versioned contract → check permissions and labels → filter before egress → protect channel and recipient → verify copies, logs, retention/deletion, and onward sharing → verify at runtime**.

A sharing flow meets standards when the recipient **receives enough to complete the authorized task, receives nothing unnecessary, cannot unilaterally expand purpose or recipients, and copies are governed under verifiable lifecycles**. Minimization is a property of **the entire data path**, not just a single API response or catalog label.
