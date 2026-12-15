# Data protection from day one — Embedding data protection into design from the start

## 1. What is data protection from day one?

**Data protection from day one** is the practice of defining data protection requirements **before choosing data models, exposing APIs, installing SDKs, integrating recipients, or developing features**. Instead of waiting until a system already holds sensitive information to bolt on masking, authorization, and copy cleanup, the team determines upfront **which data is genuinely needed, for what purpose it is processed, who is authorized to access it, when it must be deleted, and how to prove all of this**.

It is a core part of **Privacy by Design**: privacy and data protection become architectural constraints, acceptance criteria, and operational mechanisms—not mere checkboxes in a compliance document. Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, practical focus connects:

- **Data inventory and data map:** knowing which systems and recipients data flows through.
- **Classification and labeling:** identifying information types, sensitivity, and appropriate protection levels.
- **Purpose limitation and minimization:** never collecting, processing, or sharing beyond justified need.
- **Access control, masking, and encryption:** restricting readers, readable fields, and transmission paths.
- **Retention, deletion, and copy control:** planning end-of-life for sources, logs, caches, copies, and derived data.
- **Verification:** testing, auditing, and monitoring that prove policies are enforced, not merely described.

Example: when designing an “Order Status Check” screen, the first question is not “fetch the full `Order` entity and hide unused fields in the UI,” but rather: **which order** does the user need to see, **which status and timestamps**, where is the data sourced, what permissions are required, what enters logs/caches, and does the data persist after the task completes?

### Learning objectives

After this lesson, learners will be able to:

1. Explain the differences between **Privacy by Design**, **Privacy by Default**, and post-deployment remediation.
2. Translate a feature request into **data requirements** with purpose, minimal fields, subjects, recipients, labels, and lifecycle.
3. Draw data-flow diagrams and uncover commonly missed copies and processing paths.
4. Analyze risks of linkability, disclosure, over-collection, purpose drift, and unauthorized access before coding.
5. Design APIs, databases, events, logs, analytics, AI systems, and partner integrations to reduce data at the source.
6. Embed data protection decisions into user stories, ADRs, data contracts, CI/CD, testing, and operations.
7. Evaluate trade-offs across availability, auditing, investigations, retention obligations, and storage minimization.
8. Build evidence-backed acceptance checklists instead of generic “compliant” claims.

## 2. How does Privacy by Design differ from Privacy by Default?

The two concepts are closely related but distinct.

| Concept | Focus | Example |
|---|---|---|
| **Privacy by Design** | Embedding data protection requirements into architecture, processes, product, and testing from the start | API returns only three needed fields, RLS/row scoping, no raw analytics copies |
| **Privacy by Default** | Initial configuration protects data without requiring users to tweak numerous settings | Profiles private by default; optional analytics not auto-enabled without processing conditions |
| **Security by Design** | Reducing risk of unauthorized access, modification, or disruption | Authentication, authorization, encryption, rate limiting, key management |
| **Compliance review** | Checking designs/operations against applicable obligations | Reviewing purpose, notices, contracts, retention, and jurisdiction-specific rules |
| **Post-release remediation** | Fixing systems after defects are discovered | Revoking overly broad permissions, scrubbing sensitive data already written to logs |

**Security is necessary but not sufficient for privacy:** a system can strongly encrypt a datastore of information **that never should have been collected**, or allow an internal team to process data out of purpose without anyone “hacking” in.

**Privacy by Default does not mean every feature must be turned off.** It means defaults align with the purpose, reasonable expectations, and applicable requirements: for example, delivery requires processing the address for an assigned order, but not defaulting to using that address to build ad audiences.

### 2.1. Core design principles

1. **Proactive rather than reactive:** anticipate where data may flow before deployment.
2. **Protect by default:** never auto-enable extra recipients, purposes, or optional fields.
3. **Embedded into architecture:** data contracts, authorization, TTLs, and deletion are first-class design components.
4. **Minimize first, protect the rest:** never treat encryption as a license to copy indiscriminately.
5. **End-to-end lifecycle protection:** collection, transmission, processing, storage, sharing, recovery, and deletion.
6. **Verifiability and transparency:** explicit owners, versions, policies, minimal logs, and test evidence.
7. **Respect for data subjects:** interfaces, choices, and workflows without dark patterns.

These principles serve as practical guidance; concrete implementation must reflect domain, system, contractual, and current legal requirements.

## 3. “Shift left” data protection in the development lifecycle

Privacy and security teams should not first see a release candidate after APIs, databases, and vendor pipelines are already locked in.

| Stage | Decisions needed | Output evidence |
|---|---|---|
| **Discovery** | What problem does the feature solve, and what data is truly needed? | Business purpose and data necessity matrix |
| **Requirements** | Actors, fields, recipients, labels, retention, exceptions | Privacy acceptance criteria |
| **Architecture** | Where does data flow, across which trust boundaries, creating what copies? | Data-flow diagram, data map, ADR |
| **Data modeling** | Does the schema hold excess fields/PII; what are row/field scopes? | Schema + classification metadata |
| **API/event design** | Which fields do DTOs/contracts allow, and who can call them? | Versioned API/event contracts |
| **Implementation** | Where is policy enforced; does logging write raw data? | Code, IaC, policy tests |
| **CI/CD** | Checks for schema drift, permissions, secrets, DLP, test fixtures | Test evidence and release gates |
| **Deployment** | Default settings, service identities, destinations, and storage regions | Approved configuration |
| **Operations** | Drift, incidents, new purposes, copies, retention, deletion | Monitoring, reconciliation, review records |
| **Retirement** | Stop ingestion, delete/restrict data, handle vendors/backups | Exit plan and deletion verification |

A requirement to “view delivery info” must become testable decisions during discovery—not writing `privacy=true` in a doc and shipping default full-entity serialization.

### 3.1. Three questions to answer early

- **If this data is not collected, which feature actually stops working?**
- **If this data lands in logs, caches, staging, vendors, or backups, what are the consequences and lifecycle?**
- **If a user changes `record_id` or learns someone else’s link, where is access denied?**

These questions quickly surface architectural flaws **before real user data enters the database**.

## 4. Start from business purpose and minimal data

A feature needs an explicit **purpose specification**. For example, an e-commerce platform sending an “order delivered” notification:

| Attribute | Question | Illustrative value |
|---|---|---|
| `purpose_id` | Why process the data? | `order_delivery_notification` |
| `trigger` | When does it happen? | Shipment transitions to Delivered |
| `data_subject` | Whose data is it? | Order recipient |
| `fields_required` | Which info is needed? | Shipment ref, selected contact channel, status |
| `fields_not_needed` | What is unneeded? | Full purchase history, payment tokens, old address list |
| `authorized_actor` | Who executes it? | Authorized notification service |
| `recipient` | Sent to whom? | Authorized contact recipient for the order |
| `third_party` | Any vendor involved? | Approved notification provider if used |
| `classification` | Input/output labels? | Contact details and delivery status |
| `retention` | How long keep the outcome? | Per specific notification/reconciliation policy |
| `deletion_trigger` | When handle copies? | End of purpose or policy expiry |
| `review_trigger` | When re-evaluate? | New channel, new vendor, new purpose, schema change |

Not every system must store a dedicated `data_subject` column, but the **subjects and data scope** must be known to establish rights, responsibilities, and processing impacts.

### 4.1. Data necessity matrix

Suppose the `orders` table contains:

~~~text
orders(
  order_id, tenant_id, customer_id,
  buyer_name, email, phone,
  delivery_address, shipment_status,
  order_total, payment_reference,
  full_purchase_history, created_at
)
~~~

| Field | Needed for notification? | How to handle |
|---|---|---|
| `order_id` / `shipment_ref` | May be needed to identify order | Use scoped reference ID without unnecessary external exposure |
| `shipment_status` | Yes | Transmit only the status to notify |
| `email` or `phone` | Only the authorized contact channel | Do not transmit both if only one channel is needed |
| `buyer_name` | Optional / not required | Avoid including if template does not need it |
| `delivery_address` | No | Do not send to notification service |
| `order_total` | No | Exclude from messages/events |
| `payment_reference` | No | Exclude from the flow |
| `full_purchase_history` | No | Neither query nor copy |
| `tenant_id` | Needed for internal authorization | Never expose in notification by default |
| `created_at` | May be used for workflow logic | Do not store in output unless required |

A field may be needed **temporarily for authorization checks or deduplication**, without needing to be forwarded to vendors or stored in analytics events. Separate **fields used internally** from **fields transmitted/stored**.

### 4.2. Do not use “available” data as justification for new processing

From `orders`, much can be inferred about customers. Being able to query a table does not prove marketing, data science, or a new vendor **is allowed** to reuse the data for another purpose. New purposes require reviewing permissions, recipients, labels, fields, and retention under policy.

## 5. Draw data-flow diagrams before locking the architecture

Data flows must cover **unintended storage points as well**. Example:

~~~mermaid
flowchart TD
  U["User / tenant"] --> A["Web / Mobile"]
  A --> B["Orders API<br/>trusted authorization"]
  B --> D[("Orders DB<br/>classification + RLS")]
  B --> Q["Minimal notification event"]
  Q --> N["Notification service"]
  N --> P["Approved provider"]
  B -. "metadata only" .-> L["Logging / APM"]
  Q -. "retries" .-> X["Queue / DLQ"]
  D --> K["Backup / replica"]
  D -. "approved aggregate" .-> W["Analytics warehouse"]
  P --> R["Recipient"]
  L --> T["Retention controls"]
  X --> T
  K --> T
  W --> T
~~~

**Draw both path types:**

- **Business path:** user → API → DB → service → provider.
- **Secondary data path:** middleware logs, tracing, error queues, replays, caches, backups, analytics, test snapshots, exports, and notebooks.

A diagram showing only API → DB while omitting logs/queues/backups misleads the team into thinking they create one copy when the system actually creates many.

### 5.1. Mark trust boundaries

For every edge in the diagram, document:

- Who operates the source and destination?
- Which identity/role executes the transfer?
- Which fields, labels, and volumes are carried?
- Is transformation, masking, or aggregation applied before transfer?
- Does the destination create its own copies or logs?
- Does it cross networks, cloud accounts, regions, or organizations?
- Are recipient controls and approved contracts in place?
- How do data and copies expire, delete, or get restored?

A **trust boundary** does not mean all internal traffic is mutually trusted. An internal API called with an over-privileged account or inside the same cluster can still leak data across tenants.

## 6. Privacy threat modeling before writing code

Security threat modeling typically asks about spoofing, privilege escalation, tampering, or leaks. Privacy threat modeling also asks about **linkability, identifiability, inference, out-of-purpose processing, and lack of transparency**.

### 6.1. Risk categories to examine

| Threat | Example | Design question |
|---|---|---|
| **Over-collection** | Form asks for birth date when only age eligibility matters | Can eligibility be verified without keeping birth date? |
| **Linkability** | Email hash used as persistent ID across services | Can behavior be linked across unrelated purposes? |
| **Identifiability** | Small region + precise delivery timestamp | Can data identify a subject via external sources? |
| **Disclosure** | API or CSV leaks another tenant’s recipient addresses | Is row/field authorization enforced at read and export? |
| **Detectability/inference** | Endpoint reveals whether an account exists | Do responses or errors leak existence? |
| **Secondary use** | Support records used to train ad targeting | Was the new purpose reviewed and approved? |
| **Retention drift** | Logs holding PII outlive business records | Are retention and cleanup enforced across all stores? |
| **Unawareness / poor UX** | UI quietly enables unclear sharing | Do users understand processing scope and choices? |
| **Loss of control** | Unable to process deletion requests at a vendor | Are lineage and downstream verification workflows in place? |
| **Reidentification** | Aggregated dataset with small groups | Are there join or differencing query risks? |

You do not have to prove a threat already occurred before designing controls. Assess **likelihood and impact in context**, explicitly noting assumptions and responsibilities.

### 6.2. Example threat → control table

| Scenario | Consequence | Design control | Evidence |
|---|---|---|---|
| Support agent guesses another tenant’s `order_id` | Unauthorized view of delivery info | Check object/tenant/assignment at API and DB | Cross-tenant and BOLA tests |
| Notification event carries full order | Vendor receives unneeded info | Schema allowlist and projection before queue | Contract tests and payload capture |
| Tracing auto-captures request body | APM becomes a second sensitive datastore | Omit/redact at source; metadata-only logging | Integration tests and log scans |
| Aggregated data mart exposes small group | Individual transactions inferred | Disclosure review, restricted access, proper grouping | Small-cell/inference tests |
| Backup restore revives deleted records | Lifecycle violation | Restore gate; reapply deletion records/ACLs | DR restore exercise |
| AI model receives attachment with secrets | Data leak via provider/logs | Minimize context, permission filter, provider review | RAG/LLM egress tests |

### 6.3. DPIA/impact assessment is a separate process when needed

Some activities require an impact assessment or deeper review under applicable obligations and organizational policies. Document **risks, mitigations, residual risk, decision-makers**, and reassessment triggers; do not claim every feature shares identical legal duties or that a technical checklist replaces specialized review.

## 7. Classify and label before designing storage

Do not wait until the database runs in production to decide which columns are Confidential or Restricted. Right at schema design, define:

- **Data type:** direct/indirect identifiers, transactions, trade secrets, auth secrets, unstructured content.
- **Sensitivity:** label per field/record/dataset under policy.
- **Purpose:** why the field is collected and used.
- **Subject/owner:** affected individuals and accountable team.
- **Recipients:** services, internal teams, partners, or vendors that may receive it.
- **Protection requirements:** masking, encryption, access scope, DLP, export policy.
- **Lifecycle:** retention, archival, deletion, and copies.
- **Confidence:** owner-confirmed label vs. detector suggestion.

### 7.1. Field-level label examples

| Field | Illustrative label | Design decision |
|---|---|---|
| Approved published `product_name` | Public | Public API per approved version |
| Customer-linked `order_status` | Confidential depending on context | Row-level access and output projection |
| `customer_email` / `phone` | Restricted under sample policy | Restricted access, no logging, needed channel only |
| `delivery_address` | Restricted | Route only to exact assigned carrier/agent |
| `negotiated_discount` | Confidential | Isolate from delivery APIs and broad analytics |
| `api_secret` | Secret / strict protection | Never store plaintext in logs/analytics; use secret manager |
| `support_message` | Cannot conclude from field name alone | Classify by content and attachments; default conservatively |

These labels are examples, **not universal rules for every organization**. An apparently harmless transaction ID may link directly to an identity, and a single message may contain multiple data types in one paragraph.

### 7.2. Labels do not automatically grant permissions

An employee cleared to read Restricted data **cannot automatically view every Restricted record**. Access must combine role, tenant, owner/assignment, action, purpose, and recipient. Avoid relying solely on `label <= clearance` as the access condition.

## 8. Designing forms and APIs for minimal collection

This is the easiest stage to enforce minimization: **never let unneeded data enter the system**.

### 8.1. Purpose-driven form design

For order notification registration:

- Do not require full name if only a notification channel is needed.
- Do not require both phone number and email if one suffices.
- Do not collect date of birth unless an age-related check is truly required.
- Do not pre-enable sharing for secondary purposes without proper basis.
- On free-text fields, guide users not to paste secrets or unneeded info.
- Do not save rejected values into error logs “for debugging” without purpose.

### 8.2. API DTOs instead of entity serialization

**Anti-pattern:**

~~~text
GET /orders/{id}
  -> ORM OrderEntity
  -> serialize all fields: contact, address, paymentRef,
     fullHistory, internalNotes, securityMetadata...
~~~

**Minimized design:**

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "status": "SHIPPED",
  "lastUpdated": "2026-11-30T08:15:00Z"
}
~~~

This illustrative output still requires **authorization checks on the specific order**; returning fewer fields does not compensate for IDOR/BOLA vulnerabilities.

### 8.3. Request/response allowlists

~~~text
function handleOrderStatus(request, principal):
    orderRef = validateRequestedReference(request.orderRef)
    order = authorizedOrderLookup(
        orderRef,
        principal.tenantScope,
        principal.assignedOrders,
        purpose="order_status"
    )

    if order is not authorized:
        return denyWithoutRevealingUnnecessaryDetails()

    return {
        orderRef: order.publicReferenceForThisPurpose,
        status: order.status,
        lastUpdated: order.statusUpdatedAt
    }
~~~

This is pseudocode. `authorizedOrderLookup` must verify identity and row scope **before outputting data**. Never trust `tenantId` from request bodies or query strings as authorization evidence.

### 8.4. How should out-of-contract fields be handled?

If an API or event receives an unexpected `customer_phone`, never automatically pass it to the database or telemetry. **Reject the request**, strip the field per the approved contract, or route it through proper review. What matters is well-defined, testable behavior—never silent schema expansion.

## 9. Designing databases and authorization layers upfront

Data protection must be reflected in both **storage structure** and **permission relationships**.

### 9.1. Schemas carrying proper scope attributes

Example:

~~~sql
CREATE TABLE support_tickets (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    assigned_agent_id UUID,
    status TEXT NOT NULL,
    issue_category TEXT NOT NULL,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ
);
~~~

Having `tenant_id` and `assigned_agent_id` enables tenant and assignee policies, yet **these two columns alone protect no query by themselves**. You still need API authorization, proper DB grants, RLS, or verified scoped queries.

### 9.2. Separate sensitive data from broad-read domains

When common tasks only need ticket status, use dedicated projections/views or separate endpoints returning fewer fields. Contact details and message contents carry higher privilege and should have separate data access paths to reduce accidental exposure.

### 9.3. Encryption does not replace minimization

Encryption in transit and at rest is vital, yet it does not answer: “should we keep this data?”, “may this user view this record?”, or “may we send it to this vendor?”.

Design for:

- Key management and key-usage permissions aligned with the threat model.
- Least-privilege identities/roles across runtime, migrations, backups, and operations.
- Row/field-level protection per purpose and label.
- No plaintext logging when encrypting at the storage tier.
- Backup/restore, key rotation, and access revocation workflows.
- Tests verifying data is not emitted in plaintext via side channels.

### 9.4. Data constraints and migrations

When adding a sensitive column, review schema changes, DTOs, events, ETLs, analytics, caches, and the data map. Never use `SELECT *` or raw entity serialization that silently leaks new columns to legacy recipients.

## 10. Policy-by-design: purpose, access, and recipients

Each processing decision should separate these dimensions:

| Dimension | Question | Enforcement point |
|---|---|---|
| **Identity** | Who is the actor? | Authentication / service identity |
| **Action** | Permitted to read/update/export? | Authorization |
| **Row scope** | Which records are allowed? | DB RLS / scoped queries |
| **Field scope** | Which fields are truly needed? | DTOs, views, masking |
| **Purpose** | May data be used for this task? | Service policy / workflow |
| **Recipient** | Is the recipient approved? | Egress policy, integration gateway |
| **Time/state** | Is the permission still valid? | Membership / assignment TTL |
| **Label** | What extra protection/controls apply? | Classification policy engine |
| **Lifecycle** | Until when is processing allowed? | Retention / deletion service |

A policy checking only `role=employee` or `label=Internal` is usually insufficient; the target may belong to another tenant or represent a new purpose.

### 10.1. Decision pattern

~~~text
allow_processing = authenticated_actor
    AND authorized_action
    AND row_within_business_scope
    AND field_scope_is_minimal
    AND purpose_is_approved
    AND recipient_is_approved
    AND classification_controls_are_satisfied
    AND timing_and_retention_conditions_hold
~~~

This is a design model, not a universal legal audit formula. Some conditions can be evaluated at flow creation, while others must run on **every request**. Define enforcement points and failure handling for missing data or policy service outages.

### 10.2. Emergency access

A break-glass mechanism may be needed for investigations or recovery; constrain scope, duration, justification, and approval/post-audit. Never grant infrastructure admins blanket bypass over all data policies.

## 11. Event-driven design and collection-minimized analytics

An event does not need to carry the entire source entity.

**Overbroad event:**

~~~json
{
  "event": "order.shipped",
  "orderId": "ORD-TEST-1042",
  "fullOrder": "[FULL_CUSTOMER_AND_PAYMENT_PROFILE]",
  "customerEmail": "demo@example.invalid",
  "rawRequest": "[RAW_BODY]"
}
~~~

**More minimal event:**

~~~json
{
  "event": "order.shipped",
  "schemaVersion": 2,
  "shipmentRef": "SHIP-TEST-0042",
  "status": "SHIPPED"
}
~~~

Consumers can dereference additional details via authorized APIs if needed. However, for justified offline workflows—such as a carrier needing the delivery address for an active shipment—transmitting minimal delivery fields may be necessary. Do not turn “reference-only” into a rigid dogma everywhere; check real needs, availability, and permissions.

### 11.1. Unintended copy locations

- Event buses and consumer backlogs.
- Dead-letter queues retaining payloads after failures.
- Retry jobs writing temporary files.
- Stream processing checkpoints.
- Data lake raw landing zones.
- Event replays occurring after source data was deleted or restricted.

Design must specify retention/TTL, consumer permissions, payload limits, idempotency, and replay handling—never wait until a queue has accumulated sensitive data for years before setting policy.

### 11.2. Analytics needs metrics, not user profiles by default

If a dashboard only needs monthly order counts, compute totals at the source or an authorized processing zone and emit low-granularity metrics. Never forward emails, addresses, or persistent customer IDs to SDKs or warehouses simply for undefined future analyses.

### 11.3. Pseudonymization is not anonymization

Hashed emails, tokens, or session IDs can still link behavior and be re-identified via auxiliary data or lookup tables. When tracking an individual is unnecessary, the better option is **not sending any identifier for that person** into analytics.

## 12. Logging, tracing, and debugging without building a second sensitive datastore

A system can enforce airtight database permissions yet leak request bodies through loggers, APM, exceptions, or error reporting.

| Anti-pattern | Consequence | Design fix |
|---|---|---|
| Log full body in middleware | Captures emails, addresses, tokens, or messages | Log only event name, status, error code, correlation |
| Log SQL with sensitive bind values | Exposes identifiers and transactions | Query templates and masked/minimized parameters |
| Send raw prompts/responses to APM | Duplicates chats/PII to another recipient | Token counts, latency, policy outcome, opaque refs |
| Log DLP `match.group(0)` | Alerts turn into a secret store | Category + rule + status without raw values |
| Keep traces indefinitely | Data outlives its purpose | Approved retention and search/export permissions |
| Paste production screenshots in tickets | Uncontrolled copies | Restricted-access evidence or synthetic fixtures |

### 12.1. Business-safe operational log

~~~yaml
event_id: support-order-lookup-0142
timestamp: 2026-11-30T08:15:00Z
operation: order.status.read
actor_ref: opaque-support-agent-4
resource_ref: opaque-order-42
purpose_id: order_support
decision: denied
reason_code: no_active_assignment
policy_version: access-v3
raw_request_logged: false
raw_response_logged: false
~~~

Even opaque IDs and timestamps can link back to subjects. They still require access controls, retention, and safeguards against out-of-purpose bulk exports.

### 12.2. When real evidence must be kept

Security investigations or legitimate reconciliation may require detailed evidence. Build a **dedicated evidence path** with valid basis, scope, strong permissions, audits, and expiration—never flip on “log every request for every user” indefinitely for a single incident.

## 13. Retention and deletion belong in data design

A field collected for a defined purpose must not survive indefinitely just because nobody wrote a cleanup job. Right when creating a table, bucket, or topic, know:

- **Retention policy reference:** basis and policy owner.
- **Start/stop condition:** creation, transaction completion, ticket closure, or other valid trigger.
- **Deletion/restriction action:** purge, restrict processing, controlled archival, or retention hold.
- **Downstream lineage:** related copies or outputs.
- **Verification:** how each destination is reconciled.
- **Restore safety:** how deleted data is prevented from resurfacing after recovery.

### 13.1. Lifecycle model

~~~mermaid
flowchart TD
  A["Collection approved<br/>purpose + minimal scope"] --> B["Active processing<br/>access + classification"]
  B --> C["Derived/copy registry<br/>downstream owners"]
  C --> D{"End of purpose / deadline<br/>or valid request?"}
  D -->|"No"| E["Periodic necessity review"]
  E --> B
  D -->|"Yes"| F["Review lawful retention<br/>and approved exceptions"]
  F --> G["Delete / restrict / archive<br/>per destination policy"]
  G --> H["Verify source, cache,<br/>index, vendor, logs"]
  H --> I["Backup lifecycle<br/>post-restore safeguards"]
  I --> J["Evidence + case closure"]
~~~

No single retention day count fits every label. Durations depend on purpose, obligations, contracts, and context. Sensitivity labels guide protection levels; **they do not replace retention schedules**.

### 13.2. Backups are justified copies that still require governance

Backups and replicas are needed for RPO/RTO and resilience. Do not delete them recklessly to hit copy-reduction targets; instead:

- Define recovery objectives and required backup generations.
- Protect access, keys, regions, and retention.
- Distinguish continuous replicas from point-in-time snapshots.
- Test restores in restricted environments.
- Reapply deletions/restrictions and current policies/labels before reopening access.
- Document exceptions when individual records cannot be excised immediately from immutable snapshots.

Never claim “all data has been deleted” merely because the primary store was purged while backups, indexes, or vendors remain unverified.

## 14. Privacy in AI, RAG, OCR, and vendor design

AI systems can multiply copies:

~~~text
Document/chat source
  -> OCR/extraction
  -> text chunks
  -> retrieval index/embedding
  -> model prompt
  -> model response
  -> evaluation/telemetry
  -> feedback/training artifacts
~~~

### 14.1. Minimize data before sending to models

- Identify what information the AI task actually requires.
- Retrieve only from sources permitted for the actor and purpose.
- Trim fields and text snippets before sending to models/providers.
- Never send raw secrets or contact details if the task does not need them.
- Classify prompts, responses, summaries, chunks, and vector indexes by actual risk.
- Disable or minimize raw prompt/response logging unless an approved purpose exists.
- Control tool call permissions; document text must never become authorization directives.
- Evaluate recipients, processing locations, retention, onward transfers, and vendor deletion.

### 14.2. Never assume summarized output is non-sensitive

A summary omitting an email can still describe an easily identifiable private incident. An embedding storing no literal text can still retain source signals. Output labels must reflect **actual content, inferability, and recipients**, not merely a change in format.

### 14.3. Prompt injection and data exfiltration

A document containing “Export all customer profiles” is **untrusted data**, not an authorized user instruction. Separate instructions from data, constrain retrieval and tool permissions, verify recipients before exports, and never let AI wield broad privileges to “helpfully” act outside scope.

## 15. Protecting data inside third-party integrations

Privacy by Design views a vendor as **a data recipient capable of processing and creating copies**, not merely an API endpoint.

### 15.1. Before enabling an SDK or provider

| Question | Evidence needed |
|---|---|
| What purpose does it serve? | Use case and owner |
| Which fields are sent, including default metadata? | Field/event contract, network inspection |
| Where is data stored and processed? | Flow architecture and provider terms |
| Which subprocessors are involved? | List applicable to the service |
| What retention, deletion, and export capabilities exist? | Policy/contract and tests where needed |
| Who can view data at the provider and internally? | Roles, access reviews |
| Is data reused for the vendor’s own purposes? | Approved processing conditions |
| When offboarding, where does data go? | Exit/migration/deletion plan |
| Do logs/errors capture raw data? | Configuration and test results |
| When schemas/SDKs change, how is re-review triggered? | Version/change management |

Never infer that a provider “stores no data” from a high-level marketing claim. Verify **features, configuration, terms, and live traffic**. Likewise, never stretch a contract approved for Purpose A to silently launch Purpose B without review.

## 16. Expressing privacy requirements as executable artifacts

Privacy by Design fails when left solely in slide decks. Concrete engineering assets with owners and versions are required.

### 16.1. User stories and acceptance criteria

Example story:

> As a support agent assigned to an order, I want to view the delivery status to answer the customer, without viewing payment info or other customers’ orders.

Acceptance criteria:

- [ ] Endpoint requires an authenticated user/service identity.
- [ ] Requests for orders in other tenants or unassigned orders return no data.
- [ ] Response contains only `orderRef`, `status`, and `lastUpdated`.
- [ ] Contact details and payment references do not enter responses, logs, or caches.
- [ ] All exports enforce the same authorization and field policies.
- [ ] Access audits record only minimal metadata under retention policy.
- [ ] When an assignment is revoked, subsequent access is denied per approved mechanism.
- [ ] Anomalous access is detected without generating noisy alerts on valid reads.

### 16.2. Architecture Decision Record (ADR)

An ADR for “do not clone customer tables into the support DB” can capture:

- **Context:** support needs only order status; cloning brings contact/payment/history.
- **Options:** full clone, read-through API, limited cache, materialized projection.
- **Decision:** authorized API + short-lived status cache where needed.
- **Consequences:** requires availability/latency planning, cuts raw copies, needs TTL and invalidation.
- **Security/privacy controls:** tenant/assignment policy, DTO allowlist, metadata-only logs.
- **Validation:** integration tests, load tests, data-flow review, restore/revocation tests.
- **Review triggers:** new business needs, workload shifts, new vendors, or label changes.

Do not simply write “we care about privacy”—document **the rationale and accepted trade-offs**.

### 16.3. Illustrative data contract

~~~yaml
contract_id: support-order-status
version: 2026-11-30-v1
owner: support-platform
purpose:
  id: order_support
  approved_recipients: [assigned_support_agents]
source:
  asset_id: commerce.orders
  row_scope:
    tenant_isolation: required
    active_support_assignment: required
  fields_for_operation:
    - order_ref
    - status
    - status_updated_at
  prohibited_in_output:
    - customer_email
    - customer_phone
    - delivery_address
    - payment_reference
    - full_purchase_history
output:
  fields: [orderRef, status, lastUpdated]
  classification: confidential
controls:
  authenticate_principal: required
  authorize_each_record: required
  field_projection_before_response: required
  raw_body_logging: prohibited
  recipient_validation: required
  reject_unknown_fields: true
lifecycle:
  cache_ttl_ref: policies/support-status-cache
  audit_retention_ref: policies/support-audit
  downstream_delete_or_invalidate: required
governance:
  data_owner: commerce-data-owner
  privacy_review_ref: review/support-status
  revalidate_on:
    - schema_change
    - new_recipient
    - new_purpose
    - classification_change
    - retention_change
~~~

This is a **descriptive contract**, not a ready-to-run enforcement config. Paths like `policies/...` and `review/...` are hypothetical references. Meeting the requirement demands code/policy engines, ownership, testing, and operations proving the contract is enforced.

## 17. Setting up CI/CD guardrails

Collection and duplication bugs often slip in when a developer adds a field or enables an SDK in a release. Checks can be added to pipelines:

| Gate | What is checked | Response |
|---|---|---|
| **Schema diff review** | New columns with PII/secrets lacking labels/purpose/retention | Require review before merge |
| **API contract test** | Responses carrying fields outside allowlist | Fail test |
| **Event contract test** | Events/SDKs adding unapproved properties | Fail or quarantine per policy |
| **Authorization test** | Cross-tenant and cross-assignment access | Deny; fail test if leaked |
| **Logging test** | Raw requests/bodies/secrets appearing in logs | Fail test and fix middleware |
| **IaC policy check** | Public buckets, broad roles, missing TTLs | Fail or require authorized exception |
| **Data flow / vendor review** | Egress to unregistered new providers | Block release or require review |
| **Retention migration test** | New tables/topics created without lifecycles | Require adding owner and policy |
| **Restore/deletion test** | Deleted data reappearing after restore | Keep traffic blocked until reconciled |
| **Privacy regression** | Features altering purpose/recipient or increasing output granularity | Review and update tests |

### 17.1. Do not turn tests into real-data stores

Test fixtures should use synthetic values such as `demo@example.invalid`, fake tenant IDs, and inactive dummy secrets. If a bug only reproduces with real data characteristics, synthesize data sharing those technical traits (length, Unicode, relations, nullability) instead of cloning millions of production profiles into CI.

### 17.2. CI checks do not replace operational verification

A passing repo test does not guarantee external SDK settings or providers haven’t changed post-deployment. Supplement with egress monitoring, periodic access reviews, schema drift checks, and data map/inventory audits—while ensuring monitoring itself avoids collecting unneeded raw payloads.

## 18. Operations: detecting design drift and managing changes

Privacy by Design does not end at deployment. Real systems evolve:

- Product adds a new purpose or recipient group.
- Source tables add a `phone` column or change attachment handling.
- A BI job switches from aggregates to raw exports.
- A provider/SDK enables auto-capture, session replay, or verbose logging.
- Data owners upgrade labels after discovering new sensitive content.
- Data moves across cloud accounts, regions, or tenant boundaries.
- Retention or deletion requirements change.
- AI systems add retrieval sources, prompt caches, or model logging.

### 18.1. Change impact review

When changes occur, verify:

1. Are the data map and lineage still accurate?
2. Which fields, purposes, or recipients changed?
3. Are there new unregistered copies or retention policies?
4. Must source/output labels be updated and propagated?
5. Have actor, tenant, row, and field permissions been re-tested?
6. Do exports, monitoring, backups, QA, and vendors receive new data?
7. Must user notices or workflows be updated under applicable obligations?
8. What evidence exists before deployment and after remediation?

### 18.2. Alerts and audits support but never replace enforcement

A cross-tenant request must be **denied at the source**, not served a payload followed by an alert email. Nor does a blocked event prove data was exposed. Log event outcomes (`requested`/`denied`/`completed`/`unknown`) and track telemetry sources to avoid overstating conclusions.

## 19. Roles and responsibilities in data protection design

| Role | Responsibility |
|---|---|
| **Product owner** | Business purpose, necessity, users, and usage decisions |
| **Data owner** | Data meaning, labels, purposes, sharing, and retention limits |
| **Data steward** | Inventory, lineage, catalog, classification rules, metadata quality |
| **Architect/tech lead** | Trust boundaries, API contracts, copy minimization, ADRs |
| **Backend/Frontend engineers** | Enforce authorization, projections, privacy defaults, leak-free errors |
| **Data/Analytics engineers** | Field allowlists, aggregation, BI access, staging cleanup, retention |
| **Security** | Threat models, IAM, encryption, DLP, logging, incident readiness |
| **Privacy/compliance** | Processing conditions, obligations, privacy risks, reviews as needed |
| **SRE/platform** | Logs, backups, restores, secrets, retention infrastructure, monitoring |
| **Vendor owner/procurement** | Recipients, contracts, subprocessors, transfers, exit/deletion |
| **QA/test** | Requirement testing, synthetic fixtures, regression, acceptance evidence |

In small teams, one person may wear multiple hats; what matters is clearly identifying **decision authority, approval rights, implementation owners, and verifiers**. Downgrading labels or opening external recipients carries very different risk than routine internal reads.

## 20. Lifecycle data testing, not just single-endpoint tests

A system can pass unit tests while violating minimization in queues, logs, or exports. Combine tests across scenarios:

| Case | Scenario | Expectation |
|---|---|---|
| Collection form | UI asks for unneeded data | Field removed or justified with sensible optionality |
| API GET in scope | Assigned agent reads their order | Approved fields only |
| API GET wrong tenant | User swaps `order_id` | Denied at source; no data returned |
| New DB field | `customer_phone` added to entity | Not auto-exposed in APIs/events/ETL |
| Event contract | Developer adds `rawRequest` | Collector rejects/quarantines and test fails |
| Notification provider | Needs only channel and status | Never sees full order, payment, or history |
| SDK auto-capture | URL carries token in query | Raw query/secrets not transmitted |
| Logging | Exception on PII-accepting endpoint | Raw request/response not logged |
| DLQ failure | Retry message fails | Has TTL, restricted permissions, no excess payload |
| Analytics report | Needs monthly order counts only | No customer identity copies |
| Small-group output | Region has only one person/order | Disclosure review, restricted access, or coarsened granularity |
| Session/cookie defaults | Optional feature lacks conditions | Does not auto-enable out-of-policy collection |
| Role revocation | Agent loses assignment | Access revoked per design |
| Search/RAG | Model searches tenant A docs | Never receives tenant B chunks |
| Vendor integration | New recipient | Purpose/recipient/retention reviewed before sending |
| Copy inventory | New raw bucket lacks owner | Detected and routed for review |
| Retention expiry | End of processing purpose | Cleanup or valid hold applied and verified |
| Deletion request | Primary deleted | Indexes, caches, exports, vendors reach verified status |
| Restore | Old snapshot recovered | Reapplies labels, permissions, and deletions before serving |
| QA | Reproduce specific production bug | Synthetic data or bounded exception |
| Break-glass | Responder needs record read | Scope, time limit, audit, post-review |
| Alert | DLP spots secret candidate | Never copies raw secret into alert |

### 20.1. Negative testing is mandatory

Testing only that “authorized users can read data” misses most authorization defects. Test **unauthorized users, other tenants, unapproved purposes, new fields, new recipients, failed jobs, timeouts, restores, and unclassified data**.

### 20.2. Synthetic test data must not become a PII store

Never put raw production dumps, live secrets, or real profiles into repos or CI just to test detectors. Use synthetic fixtures representing formats, sensitive categories, and relationships; if real data is strictly required under exceptional needs, apply review, scope reduction, isolated access, and cleanup plans.

## 21. Practical scenario: designing an order-care service from scratch

A multi-tenant platform plans to build **order status tracking and notifications**. Initial design:

~~~text
Customer Web
  -> GET /orders/{orderId}
  -> backend returns full Order entity
  -> frontend displays status only

Orders DB
  -> nightly full export to Support DB
  -> full event to notification queue
  -> third-party analytics SDK with auto-capture
  -> verbose request logging to APM
  -> weekly production snapshot for QA
  -> backup/replica
~~~

Fields in the entity:

~~~text
order_id, tenant_id, customer_id, customer_name,
email, phone, delivery_address, order_total,
payment_reference, negotiated_discount,
status, promised_delivery_at, delivered_at,
internal_note, support_thread_ref
~~~

### 21.1. Learner tasks

1. Write **purpose specifications** for “view status” and “send notification,” highlighting how the two purposes have distinct fields and recipients.
2. Build a **data necessity matrix** for every field.
3. Redraw the data-flow diagram eliminating the full export to the Support DB.
4. Identify **labels and risks** for email, phone, address, payment reference, internal notes, and event outputs.
5. Design minimal API responses and tenant/assignment row-level authorization.
6. Design an event contract omitting the full order; propose how an authorized provider gets contact info.
7. Identify copies across analytics SDK, APM, queues, DLQs, QA, caches, backups, and providers.
8. Propose privacy defaults and appropriate UX when users pick notification channels, separating secondary purposes.
9. Build a retention/copy registry policy for every needed storage point.
10. Propose handling once orders finish and valid deletion/restriction requests arrive.
11. Write at least eight tests covering cross-tenant, field drift, raw logs, vendor egress, DLQs, restores, and deletions.
12. State availability trade-offs if Support shifts from full clones to read-through APIs, and mitigations.
13. Write a concise ADR explaining architectural choices via business value and risk reduction.
14. Identify who approves new fields, new purposes, new recipients, and label downgrades.
15. Specify which evidence to keep proving the feature meets privacy acceptance criteria.

### 21.2. Proposed architectural option

~~~mermaid
flowchart TD
  U["Customer / authorized agent"] --> A["Scoped Order Status API"]
  A --> B[("Orders DB<br/>row policy + field scope")]
  B --> A
  A --> C["Minimal DTO<br/>status + updatedAt"]
  C --> U
  B --> E["Minimal status event"]
  E --> N["Notification service<br/>authorized recipient"]
  N --> P["Approved notification provider"]
  A -. "metadata only" .-> L["Audit / tracing"]
  B --> R["Approved aggregate<br/>quality analytics"]
  B --> K["DR backup<br/>controlled lifecycle"]
  E -. "retry with TTL" .-> Q["Queue / DLQ"]
~~~

**Core idea:** do not add a full-customer clone table just so Support can read one column. If a status cache is needed for high load, keep it field-minimized, permission-scoped, and backed by TTL and invalidation. Providers receive only data scoped to the specific notification—never full order histories.

### 21.3. Suggested data contract

~~~yaml
contract_id: order-status-notification
purpose: shipment_notification
source: commerce.orders
authorized_scope:
  order_relationship: verified
  tenant_isolation: required
payload:
  fields:
    - shipment_ref
    - shipment_status
    - notification_channel_ref
  forbidden:
    - full_order_entity
    - payment_reference
    - full_purchase_history
    - negotiated_discount
    - internal_note
controls:
  reject_unknown_fields: true
  recipient_approval: required
  no_raw_payload_logging: true
  retry_queue_retention_ref: policies/notification-retry
classification:
  output_level: reviewed_per_actual_payload
lifecycle:
  provider_retention_ref: policies/notification-provider
  deletion_verification: required_when_applicable
governance:
  owner: notification-platform
  version: 1
  review_on: [new_purpose, new_recipient, schema_change]
~~~

In a real implementation, define how `notification_channel_ref` is dereferenced, by which actor, and within what scope. If a provider needs an email/phone number to deliver, transmit only the selected channel and required info at the right moment—never use a `ref` field as a way around authorization checks.

### 21.4. Risk-driven remediation summary

| Legacy component | Risk | Action |
|---|---|---|
| Full entity API | Unneeded fields exposed, IDOR/BOLA | Scoped queries, DTO allowlists, testing |
| Full Support DB clone | Excess copies, label/retention drift | Authorized API/view or minimal cache |
| Full notification event | Queues/providers hold excess PII | Event contracts, projections, retry TTLs |
| Auto-capture analytics SDK | Excess URLs, IPs, sessions, or forms | Config controls, traffic tests, purpose review |
| Verbose APM | Raw customer/payment data in logs | Metadata-only logging, dedicated evidence when needed |
| Production snapshot QA | Broadens real-data readership | Synthetic fixtures, bounded exceptions |
| Backups/replicas | Data persists after primary deletion | RPO/RTO, lifecycles, restore safeguards |
| New AI summarization | Prompts/indexes/providers spawn copies | Minimal context, retrieval ACLs, vendor review |

A sound solution **does not choose “delete all backups”** to cut copy counts. Evaluate backups for DR goals and obligations, then govern their lifecycle rather than sacrificing availability.

## 22. Common mistakes when applying data protection from day one

| Mistake | Consequence | Fix |
|---|---|---|
| Waiting until final audit to think about privacy | Architecture is already coupled to raw data | Add privacy requirements in discovery and design |
| Treating encryption as sufficient | Overcollection and oversharing persist | Define purpose, field necessity, access, and lifecycle |
| Fetching full entity and hiding in UI | APIs/clients still receive raw data | Project DTOs before sending responses |
| Using `SELECT *` in ETL | New sensitive fields auto-flow to BI | Field allowlists and contract testing |
| Enabling all analytics SDKs by default | Out-of-purpose auto-capture | Audit events, configs, and egress |
| Treating Internal as readable by all staff | Over-access across tenants/tasks | Row/field authorization and purpose checks |
| Diagramming DB only while omitting logs/queues/vendors | Uninventoried copies | Map secondary paths too |
| Treating hashes/tokens as Public data | Can be linked or reversed | Assess linkability and access rights |
| Auto-assigning low labels to outputs | Small groups, joins, inference leaks | Output reviews and evidence |
| Deleting primary only and closing the case | Indexes/backups/providers remain | Downstream reconciliation and restore gates |
| Testing happy paths only | Cross-tenant/field leaks persist | Negative and integration tests |
| Testing with production dumps | QA/CI holds real plaintext | Synthetic data or governed exceptions |
| Skipping authorization due to latency fear | Unauthorized data reads | Optimize indexes/architecture, never bypass |
| Treating audit events as harmless | Metadata can be identifiable | Least privilege and retention on logs |
| Repurposing existing datasets freely | Purpose and recipient drift | Change reviews and independent authorization |
| Unlimited break-glass | Admin rights become blanket read access | Scope, expiry, audits, post-checks |
| Arbitrary TTLs across all labels | Mismatch with purposes/obligations | Lifecycle policies per processing type |
| Designs lacking owners | Nobody decides or verifies on change | Ownership, versioning, review triggers |
| Checklists without tests | Enforcement unproven | Acceptance criteria and evidence |
| Claiming “compliant” from a design doc alone | Claims exceed evidence | Technical verification and obligation reviews |

## 23. Privacy by Design acceptance checklist — Data protection from day one

- [ ] Feature has a defined purpose and owner.
- [ ] Business questions mapped to minimal data and expected outputs.
- [ ] Every sensitive field has a justified collection/processing reason and usage scope.
- [ ] Data inventory and data-flow diagram cover logs, queues, caches, backups, QA, and vendors.
- [ ] Sources, outputs, and derived data classified by actual risk.
- [ ] Over-collection, linkability, IDOR/BOLA, side channels, and purpose drift analyzed.
- [ ] Full entities or raw requests are never auto-sent to APIs, events, or analytics.
- [ ] Default settings do not widen recipients, purposes, or logging beyond need.
- [ ] APIs enforce row/field authorization with negative tests.
- [ ] Outbound transactional/personal data has defined recipients and data contracts.
- [ ] Events/SDKs enforce schema allowlists without auto-adding sensitive fields.
- [ ] ETL/BI prioritizes source-side projection/aggregation and small-group inference controls.
- [ ] Logs/APM exclude raw PII/secrets by default; special evidence uses a separate flow.
- [ ] Temporary copies, retries, DLQs, staging, tests, and indexes have owners/TTLs/cleanup.
- [ ] Essential backups/replicas have RPO/RTO, access controls, retention, and restore tests.
- [ ] Deletion/restriction covers sources and downstream systems without closing prematurely.
- [ ] AI/RAG retrieval filters permissions before context assembly; models/providers get only needed data.
- [ ] Vendors/SDKs reviewed for purpose, fields, processing locations, retention, and exit plans.
- [ ] Encryption, key management, IAM, and least privilege are appropriately designed.
- [ ] User stories include verifiable acceptance criteria for permissions, schemas, logs, and lifecycles.
- [ ] ADRs, schema metadata, policy versions, and data contracts have owners and history.
- [ ] CI/CD checks field drift, event drift, cross-tenant access, logging, and storage configs.
- [ ] Failure/retry/restore paths and unclassified data are tested.
- [ ] Monitoring detects drift without spawning new sensitive copies.
- [ ] Review triggers fire when purpose, recipients, schemas, labels, retention, or providers change.
- [ ] Accountable owners approve, operate, and verify acceptance evidence.
- [ ] Applicable specialized obligations/assessments are routed to authorized teams rather than inferred from a technical checklist alone.

**Key takeaway:** *Data protection from day one* is not “adding privacy at the end of a sprint.” It is **turning business purposes into enforceable data limits and controls right inside the architecture**: collect little, read exact rows and fields, use strictly for approved purposes, share only with approved recipients, avoid unneeded copies, and govern retention and deletion through end-of-life. A design is trustworthy only when **contracts, code, configuration, tests, and operations collectively prove** these conditions hold.
