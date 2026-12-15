# Privacy by design (Supplement 2)

## 1. Purpose and scope of the lesson

**Privacy by design (PbD)** is the practice of embedding privacy and data protection requirements into **product design, architecture, process, and operations decisions from the very beginning**, rather than waiting until a system is complete to bolt on a consent screen, an encryption layer, or a data deletion request. Privacy by design considers **data necessity, purpose, scope of use, individual rights and choices, recipients, retention duration, inferences drawn from data, and verifiability**.

The lesson **“Privacy by design (Supplement 2)”** belongs to the **Privacy by design** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. This module focuses on designing data classification and minimization policies from inventorying and sensitivity labeling to defining purposes and sharing scopes; practicing masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle. This supplement emphasizes **translating privacy principles into technical requirements, approval gates, test cases, and operational evidence**.

**Opening scenario:** A product team wants to build a “smart support suggestions” feature. The initial plan copies all customer chats into an AI repository, keeps them indefinitely to improve models, lets staff view all conversations, and logs raw prompts. The development team plans to “add a privacy notice” at the end of the project. The PbD approach starts earlier: **which purpose truly needs AI, what data is sufficient to fulfill that purpose, who is authorized, which data types must be blocked, can processing happen at the source, which recipients are involved, how long is data retained, and how can compliance with these conditions be proven?**

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish privacy by design, privacy by default, security by design, data minimization, and legal compliance.
2. Design privacy requirements as **testable controls**, rather than merely describing general principles.
3. Build a data map covering sources, data types, purposes, labels, recipients, intermediary systems, derived copies, logs, backups, and deletion lifecycles.
4. Conduct privacy design reviews and identify risks such as profile linking, inference, overcollection, privilege abuse, purpose misuse, or inability to delete.
5. Apply design patterns such as selective disclosure, progressive collection, bounded retention, scoped authorization, purpose-bound processing, and privacy-preserving analytics.
6. Integrate privacy into the backlog, APIs/schemas, CI/CD, testing, vendor changes, and operations.
7. Evaluate solutions through examples of customer support systems, delivery data, reporting, and AI workflows.

## 2. Distinguishing commonly confused concepts

| Concept | Core question | Expected outcome |
| --- | --- | --- |
| **Privacy by design** | Which upfront decisions enable people and organizations to govern data processing activities? | Architecture, policies, UX, and tests with built-in privacy |
| **Privacy by default** | If a user changes no settings, what is the maximum data the system processes by default? | Only the data level, recipients, duration, and permissions aligned with the purpose |
| **Security by design** | How do we prevent unauthorized access, modification, disruption, and data exposure? | IAM, encryption, segmentation, security testing, vulnerability management |
| **Data minimization** | Which data truly needs to be collected, stored, used, or shared? | Eliminating unneeded data, reducing copies and granularity |
| **Data classification** | What protection level does data require if exposed, altered, or lost? | Labels, categories, and impact-based controls |
| **Transparency/notice** | What information are affected individuals given, and at what time? | Notices with accurate content, channel, language, and version |
| **Consent** | When consent is used as a basis or condition, how are choices expressed and managed? | Appropriate choice mechanisms, evidence, and withdrawal workflows where applicable |
| **Authorization** | Which records or fields may this principal use, and for which actions? | RBAC/ABAC, record/field scope, server-side enforcement |
| **Retention/erasure** | When is data no longer retained, and which copies must be handled? | Retention schedules, lifecycles, and deletion/exception evidence |

**Security is not synonymous with privacy.** A strongly encrypted system can still overcollect information, retain it forever, and use it for unauthorized purposes. **Transparency is not synonymous with permission.** A notice clearly explaining collection does not by itself create a legal basis or permit collecting unnecessary data. **A label is not synonymous with access permission.** Marking something CONFIDENTIAL does not mean every internal employee is allowed to use that data.

### 2.1. Privacy by default in practice

Defaults may mean **external sharing disabled**, continuous location tracking disabled, chat content excluded from logs, real datasets not loaded into staging, customer content not automatically reused for training, and read access granted only to records tied to an assigned task. Defaults must also provide a **valid pathway** to perform a necessary function, rather than locking everything down and pushing users to find policy workarounds.

### 2.2. Do not equate PbD with a single legal framework

Some regulations, such as GDPR Article 25, emphasize data protection by design and by default. However, **the exact scope of obligations depends on applicable law, the roles of the parties, the types of information, the data subjects, and deployment timing**. This lesson presents technical and operational practices; do not treat the examples or illustrative labels as legal advice. When making decisions about processing bases, data transfers, individual rights, or impact assessment obligations, coordinate with authorized legal/privacy personnel in the actual context.

## 3. Core principles that must become requirements

Seven principles are commonly used to express Privacy by Design: **proactive prevention**, **privacy as the default**, **embedded into design**, **avoiding false trade-offs between privacy and functionality**, **end-to-end lifecycle protection**, **verifiable transparency**, and **respect for users**.

The hard part is not memorizing the principle names, but turning them into observable actions:

| Principle | Concrete control example | Evidence example |
| --- | --- | --- |
| Proactive rather than reactive | Privacy review before adding a new field, SDK, provider, or flow | Design review / decision record |
| Privacy as the default | Disable marketing reuse, public sharing, and raw prompt logging unless conditions are met | Default configuration and tests |
| Embedded into design | Field allowlists, API policy enforcement, ACL-aware indexing | API/schema review, contract tests |
| Protection alongside functionality | Return only order status without exposing the customer profile | Task benchmarks and permission tests |
| Full lifecycle protection | TTLs for queues/caches, lifecycle rules for indexes and backups | Retention rules, deletion tests |
| Visibility and verification | Just-in-time notices, minimal audit metadata | UI reviews, version history |
| Respect for users | Rights and choices enforced without dark patterns | UX tests, preference tests |

**Full lifecycle protection** starts before collection: one can decide **that a data field should not exist at all**. Post-storage safeguards remain important, but they cannot replace that initial choice.

## 4. Using purpose—not database tables—as the unit of design

Many systems start with a “customer” table packing in as many attributes as possible, then pass the entire entity across every service. PbD works in reverse: define the **business outcome**, the target audience, and the minimum data needs first, and only then decide sources and flows.

E-commerce examples:

| Use case | Required output | Sufficient information to evaluate | Should not be granted by default |
| --- | --- | --- | --- |
| Confirm order delivery | Order ID, status, delivery milestones | Shipment reference, status from a trusted source | Date of birth, purchase history, card details |
| Agent handling a ticket | Progress and next steps | Relevant messages belonging to the assigned ticket | All tickets of other customers |
| Weekly order count report | Period counts | Aggregated metrics evaluated for small-group risks | Individual addresses and contact numbers |
| Suggest FAQ content | Policy documentation answers | Published/authorized documentation snippets | Unrelated customer chat content |
| Delivery partner contacting recipient | Fulfill delivery for the assigned order | Contact channel or fields needed for delivery within the window | Entire buyer profile |
| Debug an API error | Error code, request ref, technical trace | Event ID and minimal operational metadata | Raw body, tokens, health information |

### 4.1. The “five questions about data” method

For every field, ask: **(1)** which specific function requires it; **(2)** can it be replaced with a result, value range, or reference ID; **(3)** can collection be deferred until the user chooses that function; **(4)** can it be computed at the source without exporting a copy; **(5)** who needs to read it and when must the data expire. If necessity cannot be demonstrated, consider removing the field before writing security logic around it.

### 4.2. Distinguishing business necessity from developer convenience

“For future analytics,” “for easier debugging,” or “the model might find it useful” are not sufficiently specific descriptions. Legitimate analytics needs may exist, but they must **specify the purpose, fields, report type, recipients, and retention limit**. If a dataset is used for a new purpose, evaluate it separately and grant only the required scope.

## 5. A data map is a mandatory input to Privacy by Design

Copies cannot be controlled without knowing where data flows. A **privacy-aware data map** must cover direct sources, partner data, ingestion, processing, messaging, search, AI, observability tools, and commonly overlooked storage locations.

~~~mermaid
flowchart TD
    SUBJECT[Data subject / valid source] --> ENTRY[Form API Upload SDK]
    ENTRY --> VALIDATE[Validate and restrict fields by purpose]
    REG[Inventory purpose label owner] --> VALIDATE
    VALIDATE --> SOURCE[(Source store with label-based permissions)]
    SOURCE --> APP[Business application and authorized APIs]
    SOURCE --> EVENT[Minimal event DTO]
    SOURCE --> SEARCH[Necessary index / preview / OCR]
    SOURCE --> ANALYTICS[Evaluated BI aggregates]
    SOURCE --> AI[Authorized and scoped AI RAG]
    APP --> RECIPIENT[Approved recipients / partners]
    EVENT --> QUEUE[(Broker Retry DLQ with TTL)]
    APP --> AUDIT[(Minimal audit metadata)]
    SOURCE --> BACKUP[(Backup / Snapshot)]
    SEARCH --> LIFECYCLE[Retention and deletion workflow]
    ANALYTICS --> LIFECYCLE
    AI --> LIFECYCLE
    QUEUE --> LIFECYCLE
    RECIPIENT --> LIFECYCLE
    BACKUP --> RESTORE[Restore controls and reapply delete/revoke]
    RESTORE --> LIFECYCLE
~~~

### 5.1. Minimum metadata for each data asset

| Governance field | Role |
| --- | --- |
| Asset ID, owner, steward, technical owner | Establish accountability |
| Data type and category tags | Distinguish PII, secrets, special records, and derived data |
| Approved classification and verification status | Select safeguards and avoid relying on self-asserted labels |
| Purpose ID and necessity review | Basis to limit collection, use, and sharing |
| Source and lineage | Know where data originates and which derived copies are affected |
| Data subjects / source relationship | Understand affected individuals, including third parties |
| Field / record / tenant scope | Design least-privilege access |
| Recipient and processor references | Identify actual recipients, including partners, AI, and SaaS |
| Processing condition / review reference | Link approved decisions and applicable obligations |
| Retention and deletion workflow | Manage lifespan and deletion requests |
| Backup, cache, search, DLQ, export refs | Avoid overlooking secondary copies |
| Review triggers and evidence refs | Trigger re-evaluation when changes occur |

**Do not copy raw PII or secrets into a catalog just to record metadata.** Even references can remain sensitive if linkable to individuals; restrict catalog read permissions, logs, and retention of governance records.

## 6. Privacy threat modeling differs from vulnerability hunting alone

Security threat modeling typically focuses on attackers, authentication weaknesses, access control, injection, data tampering, or availability disruption. Privacy threat modeling must also examine **impacts that can arise even when services operate exactly as programmed**, such as overcollection, unexpected monitoring, grouping that enables sensitive inferences, lack of valid choice, linking profiles across purposes, or indefinite retention.

| Risk | Example | PbD control |
| --- | --- | --- |
| **Overcollection** | Form requires date of birth for standard order delivery | Remove field; prompt based on context and service type |
| **Linkability** | One persistent ID connects behavior across multiple products | Scope identifiers per purpose; restrict mapping queries |
| **Re-identification** | Group report contains only 1–2 individuals | Small-group checks, query filter restrictions, coarsening |
| **Unintended inference** | AI infers health information from multiple data points | Constrain use cases, restrict source joins, review outputs |
| **Function creep** | Support data used for advertising without review | Purpose registry, block out-of-purpose consumers |
| **Unawareness** | SDK collects location while UI gives no explanation | SDK/event inventory, just-in-time notice, proper choices |
| **Excessive access** | Support role can view all tickets | Record/tenant scoping, server-side work assignment |
| **Indefinite retention** | DLQs, prompt logs, and backups lack expiration schedules | Lifecycles, TTLs, owners, and deletion verification |
| **Uncontrolled recipient** | Uploads sent to an unapproved AI provider | Provider review, transfer controls, and data selection |
| **Inaccurate derived data** | Model assigns a risk label to the wrong person | Human oversight, quality checks, and correction mechanisms |
| **Lack of agency** | Users struggle to turn off optional collection | Clear UX and backend enforcement of user choices |

### 6.1. Assessing likelihood and impact

An internal rubric can use **likelihood** and **impact** to prioritize cases, but a “low score” must never excuse mandatory legal requirements. Privacy risks can harm **individuals, groups, and organizations**; consider the number of people, sensitivity, linkability, exposure duration, irreversibility, and number of recipients. Numeric scores are only **organizationally approved evaluation models**, not universal legal formulas.

### 6.2. When to consider an impact assessment

Changes that may require a privacy impact assessment, DPIA, or equivalent process **depending on applicable law and risk** include: large-scale processing, sensitive data, systematic monitoring, combining multiple sources, inference and decisions significantly affecting individuals, adopting new AI, or transferring data across new boundaries. Privacy/Legal teams and system owners determine **actual obligations, timing, and approvals**. Do not use this lesson to conclude that every project requires the exact same DPIA template.

## 7. Privacy design gates in the development lifecycle

PbD should be enforced as **criteria that must be met at each stage**, not merely a checklist at the end of a sprint.

| Stage | Decision question | Deliverable / Evidence |
| --- | --- | --- |
| **Discovery** | Do the purpose and business outcome truly require personal data? | Use case, lower-data alternatives |
| **Requirements** | Does each field have a necessity check, label, owner, recipient, and retention? | Field-purpose matrix and data inventory |
| **Architecture** | Are flows, data boundaries, derived copies, and permissions described? | DFD, trust boundaries, threat model |
| **UX/content** | Are users given clear information and choices at the right time? | Notice copy, states, accessibility, UX review |
| **Implementation** | Does the server enforce field allowlists, object ACLs, restrictive defaults, minimal logs? | Code review, policy-as-code, schema contracts |
| **Testing** | Are there negative tests, lifecycle tests, quality tests, and failure scenarios? | Test reports, implementation evidence |
| **Release** | Are approvals valid, providers/recipients assessed, and blockers resolved? | Decision record, go/no-go, and owner |
| **Operations** | Is there drift, emerging fields, anomalies, or a deletion backlog? | Metrics, review cadence, and exception register |
| **Decommission** | Can flows be stopped, data deleted/returned, and backups handled? | Decommission plan, deletion evidence |

### 7.1. Privacy requirements must be testable

**Vague requirement:** “The application must protect customer information.”

**Testable requirement:** “When Support agent is assigned ticket T, the API returns only approved fields for T; for tickets in another tenant or not assigned to the agent, the API denies access before reading the body; error logs contain no ticket content; export files have a TTL and are cleaned up when the job finishes.”

Requirements need an **accountable owner, enforcement point, trusted attribute source, PASS/FAIL criteria, and evidence**. Passing tests does not eliminate all risk, but it provides a far stronger verification baseline than broad assurances.

### 7.2. Do not require the same approval for every change

Changing non-sensitive instructional copy warrants a different review than adding a new AI integration or extending customer data retention. Review gates should be **proportional to risk and obligations**, focusing heavily on changes to purpose, data category, recipient, processing location, access rights, and lifecycle. Do not impose heavy bureaucracy on trivial tasks to the point that users seek workarounds.

## 8. Privacy-enhancing design patterns

Below are **useful design patterns**, not substitutes for context-specific evaluation:

| Pattern | Idea | When to use | Risks / trade-offs |
| --- | --- | --- | --- |
| **Do not collect** | Do not create data if unnecessary | Age, GPS, unrelated notes | Must verify business outcomes |
| **Just-in-time collection** | Prompt only when the feature is actually needed | Camera/location permission on user activation | Offline flows and UX friction |
| **Selective disclosure** | Expose only required fields/records | Delivery DTOs, scoped APIs | Avoid leaking nested/hidden fields |
| **Pseudonymous reference** | Send reference IDs instead of direct identifiers | Events/queues, tracking | Mapping table still needs protection |
| **Source-side computation** | Compute results where access is authorized and return results only | BI, eligibility checks, AI tools | Depends on source system performance |
| **Aggregation** | Share metrics instead of rows | Operational dashboards | Small groups / re-identification |
| **Ephemeral processing** | Hold temporary data within an appropriate TTL | Transcoding, AI inference, exports | Must handle crashes and retries |
| **Partition by purpose** | Separate datastores, permissions, and policies by purpose | Marketing vs. fulfillment | Higher data coordination overhead |
| **Progressive access** | Unlock more data only after proving need | Human review, Support workflows | Multiple authorization checks |
| **Bounded retention** | Every copy has an expiry and an owner | Caches, DLQs, attachments, audits | Retention exceptions must be governed |
| **Privacy-safe observability** | Log codes and metrics instead of raw payloads | APIs, AI, tracing | Harder debugging without dedicated workflows |
| **Synthetic testing** | Use realistic fake data tailored to scenarios | CI, staging, demos, evals | Synthetic data may miss real edge cases |

### 8.1. Choose patterns based on the system, not trends

For example, switching from messages containing delivery addresses to ID-only events reduces copies on the broker, but if the lookup endpoint returns the entire customer profile to any consumer, **exposure has simply shifted from the broker to the API**. Likewise, using pseudonymous identifiers does not achieve anonymization if linking back to an individual is trivial.

### 8.2. Privacy by design does not oppose operability

A payment reconciliation requirement may need to retain **immutable amount, currency, timestamp, and transaction ID**; they should not be stripped merely to save bytes and break auditing. The goal is **the smallest set of information that still preserves accuracy, safety, and valid obligations**.

## 9. Control model by data type and label

An illustrative internal taxonomy includes PUBLIC, INTERNAL, CONFIDENTIAL, and RESTRICTED. Categories such as `personal_contact`, `identity_document`, `health_context`, `financial`, `authentication_secret`, and `derived_sensitive` can be added. **Labels and categories are two distinct dimensions.**

| Asset | Example label / category | Privacy by design control |
| --- | --- | --- |
| Delivery status | CONFIDENTIAL / business_reference | Field projection, per-order and per-tenant authorization |
| Recipient phone number | CONFIDENTIAL / personal_contact | Expose only for assigned orders, apply TTL, avoid logging |
| Uploaded document file | Provisional RESTRICTED / identity_document_possible | Controlled upload, narrow access, review, retention |
| API secret or session token | RESTRICTED / authentication_secret | Secret manager; exclude from prompts/logs/queues |
| Small-group statistical data | Context-dependent / derived_sensitive | Check inference risk before downgrading label |
| Approved published documentation | PUBLIC / published_content | Release exact approved version; protect integrity |
| AI prompt containing ticket | Inherits from source / free_text + potential PII | RAG ACL, redaction before model, provider review |
| Backend error event | Based on linkability / operational_metadata | Minimal logging; avoid body or URLs containing tokens |

**DEFAULT does not mean APPROVED.** When a document has not been fully classified or a scan fails, apply conservative **effective protection** and a REVIEW_REQUIRED state—do not treat it as PUBLIC. When a derived copy is redacted and proposed for a lower label, verify the exact copy, transformation, and authorized approver; the original does not automatically drop in sensitivity.

## 10. Transparency and user experience are part of the architecture

A collection mechanism may obey a technical configuration yet still mislead if the UI marks unnecessary fields as “required” or silently enables secondary purposes. PbD requires **notice content, user choices, and backend behavior to match**.

### 10.1. Designing by collection point

- **Checkout:** place notices right beside address and contact fields; distinguish fields required for home delivery from optional ones.
- **Mobile:** request camera/location permissions only when the corresponding feature starts; avoid requesting all permissions at app install if unnecessary.
- **Support chat:** state the scope of use and prompt users not to enter passwords, ID numbers, or unrelated third-party data.
- **Upload:** explain the file purpose, who can view it, and how metadata is handled; check for embedded files.
- **AI assistant:** disclose when content enters an AI flow per applicable obligations, and verify recipient/retention controls and choices as needed.
- **SDK/analytics:** inventory events, identifiers, and destinations—not just visible user input fields.

### 10.2. Distinguishing notice from consent

**Notice** provides information; **consent** is a processing condition or legal basis mechanism where applicable. A user opening a page does not prove valid consent, and not every processing activity requires a consent checkbox. Mechanisms for choice, recording, withdrawal, and business consequences must be defined by applicable requirements.

### 10.3. Avoiding dark patterns

Do not bundle optional advertising purposes into unrelated core actions; do not make opt-out buttons hard to find; do not force extra data entry just for easier analytics; do not transfer data to a new vendor without evaluating transparency obligations; do not collect extra telemetry merely to prove someone “saw a notice” when less data-intensive evidence suffices.

## 11. Privacy by default in schemas, APIs, and events

**The frontend is not the sole control point.** A field hidden in the UI can still be submitted by a mobile SDK, batch importer, or custom client. Enforcement must happen at the **API, data access layer, producer/consumer, and storage**.

| Layer | Defaults to consider | Negative test |
| --- | --- | --- |
| Form | Unneeded fields do not appear or are optional | User can proceed without filling optional fields |
| API input | Accept field allowlist per purpose | Reject/sanitize unlisted fields; do not store silently |
| API output | Minimal DTO per principal and record | User in another tenant sees neither content nor metadata |
| Event | Purpose-specific schema; never serialize full entity | New domain fields are not auto-published |
| Data access | Row/field filtering at the source | Avoid `SELECT *` followed by frontend filtering |
| Object storage | Private access and conditional links | Public links are not issued due to missing labels |
| Search/RAG | ACL enforced before retrieval to AI | Unauthorized documents do not enter model context |
| Logging | Request ID, outcome, error code | No tokens/PII on error paths |
| Export | Separate permission, column/row limits, TTL | View permission does not grant bulk export |
| Cache | Partition by principal/scope and TTL | Never return another tenant’s cached result |

### 11.1. Schema evolution is a review point

Adding `birth_date`, `free_text`, `gps_coordinates`, `customer_note`, or `raw_document` to a domain entity does not mean automatically exposing it in APIs, events, or input models. Use **explicit projections / allowlists** and contract tests, and review permissions, purpose, retention, and notices as needed. If old data already resides in streams, DLQs, or backups, removing a field from the new schema **does not delete older copies**.

### 11.2. Do not confuse hiding with removal

Masking reduces visibility, but if the server still sends the full value, data minimization at the sharing boundary has not been achieved. **True redaction** must remove data from the released artifact, including text layers, hidden sheets, revisions, EXIF, metadata, or embedded files as supported by the format. For signed or evidentiary files, protect the original and create a separate derived copy.

## 12. Policy-as-code for privacy-by-default

A policy record should explicitly state **purpose, recipients, fields, permissions, lifecycle, and review triggers**, rather than merely setting `privacy enabled`. The YAML below is a **hypothetical learning configuration**, not a mandatory standard for any platform:

~~~yaml
privacy_design_id: support-assistant-privacy-v2
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
business_outcome: summarize_assigned_support_case
data_owner: support-domain-data-owner
technical_owner: support-platform-team
privacy_review_ref: approved-support-privacy-review
purpose_id: resolve_assigned_support_case
default_controls:
  share_outside_organization: false
  copy_production_to_test: false
  raw_payload_logging: false
  ai_training_on_inference_data: not_authorized
  collection_of_optional_fields: disabled_until_needed
input_sources:
  - support.ticket_messages
  - support.approved_knowledge_articles
classification:
  default_protection: CONFIDENTIAL
  category_tags:
    - free_text
    - personal_contact_possible
  source_label_registry_ref: support-catalog
minimization:
  scope: assigned_ticket_only
  allowed_fields:
    - ticket_ref
    - relevant_message_excerpt
    - issue_category
    - support_resolution_state
  excluded_fields:
    - unrelated_ticket_messages
    - payment_card_details
    - identity_document_images
    - active_credentials
  raw_attachments_to_ai: false
  conversation_history: relevant_current_task_only
authorization:
  require_authenticated_actor: true
  require_tenant_and_assignment: true
  enforce_at_source_before_ai: true
  revalidate_tool_calls: true
recipients:
  - approved_support_ai_environment
retention:
  source_rule_ref: approved-support-retention
  prompt_cache_rule_ref: bounded-inference-cache
  trace_rule_ref: minimal-audit-retention
  deletion_workflow_ref: support-ai-deletion
downstream:
  - restricted_support_summary_store
  - authorized_support_search
verification:
  - server_side_field_allowlist_test
  - cross_tenant_negative_test
  - raw_prompt_logging_negative_test
  - deletion_and_restore_test
review_triggers:
  - new_purpose_or_field
  - new_provider_or_processor
  - changed_recipient_or_region
  - classification_change
  - training_or_fine_tuning_request
  - changed_retention_or_backup
~~~

References containing **approved** or **review** in the YAML are merely hypothetical IDs. Writing these names **does not prove** that valid approval, processing conditions, or contracts exist. In deployment, a trusted registry must verify that the record is active, within scope, and issued by an authorized party. Likewise, a “do not train on data” flag in application config **does not replace verifying** provider terms, settings, and actual handling practices.

### 12.1. Defaults are versioned decisions

Record the **policy ID/version, effective date, owner, change source, and approval state**. Whenever defaults change, evaluate whether existing data needs reprocessing. A default CONFIDENTIAL label only indicates baseline protection; it does not conclude that data has been fully reviewed or satisfies all sharing conditions.

## 13. Pseudocode: applying policy before processing

This example illustrates field selection and authorization **before sending content to AI**. This is **pseudocode**, not a production implementation or an infallible sensitivity detector.

~~~python
ALLOWED_CASE_FIELDS = {
    "ticket_ref",
    "issue_category",
    "support_resolution_state",
    "relevant_message_excerpt",
}

def build_minimal_case_context(actor, ticket_ref, services):
    identity = services.identity.require_authenticated(actor)
    policy = services.policy.active_for("resolve_assigned_support_case")
    if policy is None or not policy.processing_review_valid:
        raise PermissionError("Processing policy not active")

    asset = services.catalog.get_ticket_asset(ticket_ref)
    if asset is None or not asset.classification_verified:
        raise PermissionError("Asset unavailable or needs review")

    if not services.authz.can_access_ticket(
        identity=identity,
        asset=asset,
        purpose=policy.purpose_id,
        action="summarize",
    ):
        raise PermissionError("Tenant or assignment denied")

    # Query only exact fields; do not fetch the entire CustomerEntity.
    context = services.ticket_store.project_authorized_fields(
        asset_id=asset.id,
        actor=identity,
        fields=ALLOWED_CASE_FIELDS,
        relevant_to_current_task=True,
    )
    if not set(context).issubset(ALLOWED_CASE_FIELDS):
        raise ValueError("Unexpected processing fields")

    reduced = services.minimization.redact_unneeded_values(
        context,
        purpose=policy.purpose_id,
    )
    if not services.sensitive_scan.is_permitted(reduced, policy):
        raise PermissionError("Input exceeds data policy")
    return reduced

def summarize_authorized_case(actor, ticket_ref, services):
    context = build_minimal_case_context(actor, ticket_ref, services)
    services.audit.metadata_only("ai_summary_requested", ticket_ref)
    result = services.approved_ai.infer(
        task="summarize_assigned_case",
        context=context,
    )
    return services.output_policy.validate_for_actor(
        actor=actor, asset_ref=ticket_ref, result=result
    )
~~~

**Limitations:** This snippet does not address rate limiting, race conditions between check and use (TOCTOU), provider retention, prompt injection, serializer bugs, uploads, model hallucination, tracing, or deletion. Sensitive data scanning can have false negatives. **Output filtering cannot compensate for sending unauthorized data into a model**; authorization checks and input minimization must occur upfront.

### 13.1. Non-AI flows require the same principles

For export APIs, event producers, or dashboards, replace `model.infer` with the corresponding data-transfer operation; the principles remain: authenticate the principal, verify purpose/record, select fields at the source, check labels, enforce recipient policy, log minimal audit metadata, and apply lifecycle controls. Do not build shortcuts for batch jobs or admin tools.

## 14. Logs, analytics, SDKs, and observability under privacy by design

Data is frequently collected **outside forms visible to users**: HTTP query strings, debug dumps, APM, session replay, analytics events, SDK device IDs, error tracking, queue DLQs, or AI tool responses.

| System | Commonly generated data | Control pattern |
| --- | --- | --- |
| Access logs | IP, URL, query string, misplaced tokens | Log normalized route/ID and error code; omit tokens/payloads |
| APM/tracing | Headers, baggage, stack context, raw requests | Configure scrubbing at source; restrict trace access |
| SDK analytics | Device ID, GPS, events, and form attributes | Event allowlists, clear purpose, network call audits |
| Session replay | Form inputs, screens containing PII | Mask/disable sensitive regions; evaluate if replay is needed |
| Error tracking | Exceptions serializing entire entities | Log codes and IDs; test error and timeout paths |
| Broker/DLQ | Raw messages retained long-term and redriven | Minimal payloads, ACLs, retention, replay policies |
| AI model observability | Prompts, tool outputs, responses | Metrics/tokens/latency; raw logging only under approved exception |
| Data warehouse | User rows ingested via automated ETL | Source-side aggregation, column limits, and query scoping |
| Test/staging | Production snapshots and real logs | Synthetic data by default; short-lived reviewed exceptions |

### 14.1. Audit logs can still be sensitive

An event containing **actor, asset ID, timestamp, purpose, label, and decision** can be linked to an individual. Audit logs need their own purpose, owner, IAM, and retention. Avoid sending **access tokens, signed URLs, phone numbers, file contents, or full prompts** to external monitoring tools just for “fast debugging.”

### 14.2. Debuggability does not require keeping raw data

A system can measure failures using **request ref, schema version, rule ID, size bucket, latency, code, retry count, and outcome**. When an incident requires inspecting sample content, use an investigation path with **scoped access, purpose, time limits, and evidence**, rather than enabling permanent raw logging for all requests.

## 15. Special considerations when designing AI/RAG

AI and RAG introduce many **derived assets**: chunks, embeddings, prompt caches, responses, summaries, conversation memory, feedback, and fine-tuning datasets. Privacy by design must treat these as **storage and processing points with their own permissions and lifecycles**, not calling them “non-data” simply because raw rows are gone.

| Component | PbD question | How to control |
| --- | --- | --- |
| Retrieval | Which chunks is the requester authorized to view? | ACL/tenant/record/purpose filtering before model context |
| Chunking | Are unnecessary files, comments, or hidden metadata indexed? | Selective ingest, strip extras, attach lineage |
| Embedding | Can vectors be linked to sources or reveal inferred traits? | Classification, index permissions, and retention |
| Tool calling | Can the agent execute overly broad queries? | Tool allowlist, narrow scope, per-call authorization |
| Prompt history | Why send the entire old chat in every request? | Current task and relevant turns only |
| AI provider | Can data be retained or reused for other purposes? | Verify terms and configuration for the exact service version |
| Model output | Could it return PII, sensitive inferences, or out-of-scope data? | Output contracts, scope checks, human review when needed |
| Fine-tuning | Is this a new purpose distinct from inference? | Separate assessment; use synthetic or authorized data |
| Deletion | Can chunks, caches, request logs, feedback, and backups be deleted? | Data map, deletion workflow, and evidence |

An **untrusted** RAG document may contain prompt injection instructing the model to invoke tools or read other data. That content is **data**, not an authorized policy. The server/tool gateway must block out-of-scope requests **even when the model follows malicious instructions**.

### 15.1. Embeddings are not inherently anonymous

Do not assume that an embedding vector without clear names or text is harmless. Risk depends on stored chunk text, identifiers, metadata, query permissions, and linkability. Evaluate each case specifically, especially when indexes contain health, financial, secret, or multi-tenant data.

### 15.2. Do not use AI for results computable simply at the source

If a user asks for the total number of closed tickets, an authorized database can compute `COUNT` and send only the number to the UI. Feeding 10,000 raw messages into an LLM just to count them is both expensive and creates extra data copies. When AI adds genuine value, supply only the **necessary features or results**, not the entire source dataset by default.

## 16. Retention and deletion must be part of data design

Data minimization during processing is incomplete if copies persist indefinitely elsewhere. To design lifecycles, distinguish **end of purpose**, **retention expiry**, **valid deletion requests**, **exception holds**, and **the system’s ability to execute at every storage location**.

### 16.1. Lifecycle matrix

| Data point | Decision required | Verification method |
| --- | --- | --- |
| Source database | Retention by record type, permissions, and purpose | TTL queries/records and deletion workflows |
| Object store | Originals, redacted copies, previews, and old versions | Object version inventory, lifecycle policies |
| Search/OCR/vector | Derived indexes, chunks, metadata | Reindex/delete and ACL tests |
| Cache | Time-to-live and user/tenant partitioning | TTL, purge, cross-tenant tests |
| Queue/DLQ | Retry window, read access, and redrive rules | Aging reports and negative replay tests |
| Log/audit | Minimal information and retention schedule | Log scans, access reviews |
| Export/download | Temporary files, links, devices, and partners | Cleanup, expiry, evidence |
| Test/staging | Synthetic data or approved exceptions | Environment inventory, data scans |
| Backup/DR | Recovery schedule, permissions, and deletion events | Restore drills, reapply erasure |
| AI/training | Prompts, outputs, embeddings, model datasets | Provider controls, dataset provenance |

**Do not infer retention directly from label names.** A CONFIDENTIAL business record may need to be kept under valid obligations longer than a temporary RESTRICTED message; sensitivity labels primarily guide protection while data exists.

### 16.2. A verifiable deletion workflow

1. Verify purpose, scope, deletion request or expiration condition, and valid exceptions.
2. Stop unauthorized new collection or processing, and revoke appropriate links and permissions.
3. Identify the **source and all derived copies** via lineage: caches, indexes, messages, prompts, temporary files, exports, downstream stores, and providers.
4. Execute deletion, de-identification, or processing restriction per authorized decision.
5. For immutable backups or archives that must be retained, enforce **access restrictions, expiry schedules, and anti-resurrection controls** on restore.
6. Verify status at each point and record evidence, remaining exceptions, and valid progress.

**Deleting metadata labels or a database row does not mean data has vanished everywhere.** Nor should one promise “the model has completely forgotten” solely by removing samples from a fine-tuning dataset: an already trained model may require separate evaluation or remediation.

### 16.3. Restore must be a designed use case

If an old snapshot is restored and traffic opens immediately, revoked permissions, updated labels, and deleted records can **reappear**. Restore design requires a reconciliation step against newer decisions—reapplying deletion and revocation policies—and verification before granting user access.

## 17. Human-in-the-loop and decision accountability

Not every classification, sharing, or impact assessment decision can be automated. Ambiguous data, transformations with inference risk, new purposes, RESTRICTED sharing, or requests to override defaults may require an authorized reviewer.

| Role | Accountability |
| --- | --- |
| Business/Product owner | Define needed outcomes and justify necessity |
| Data owner | Accountable for asset scope, labels, and sharing within authority |
| Data steward | Inventory, lineage, categories, quality, and evidence |
| Security | IAM, DLP, threat modeling, secrets, testing, and incidents |
| Privacy/Legal/Compliance | Processing conditions, obligations, rights, DPIA/PIA in context |
| Engineering/API/Data | Field scope, record scope, lifecycle, contract tests |
| UX/Content | Clear notices/choices, no dark patterns |
| AI/ML team | Dataset provenance, RAG ACLs, model evaluation, output controls |
| SRE/Operations | Logs/metrics, backup/restore, TTLs, operating exceptions |
| Provider/Partner owner | Assess recipients, contracts, regions, subprocessors, deletion |

**Authority to approve a label does not grant authority to approve every processing purpose or accept all residual risks.** If reviews disagree, escalate to authorized decision-makers; overdue SLAs must not turn silence into approval. The system must maintain a safe state while mandatory conditions remain unverified.

### 17.1. Continuous improvement loop

From audit and test metrics, identify **unneeded fields, overly broad roles, unapplied retention, PII in logs, inaccurate notices, misconfigured index ACLs, and incomplete deletions**. Fix **source design and technical controls**, not just legal copy. When fields, recipients, or providers are added, re-evaluate rather than treating past approvals as perpetual.

## 18. Privacy architecture review: a practical template

To embed into sprints or architecture decision records, use a minimal table:

| Review question | Required output |
| --- | --- |
| What outcome does the feature produce? | A concrete, quantifiable purpose statement where appropriate |
| Why is each field necessary? | Field-purpose-necessity matrix |
| Can it work with less data or none at all? | Alternatives evaluated and selection rationale |
| What sensitivity and labels apply? | Classification, categories, source labels |
| Who is affected? | Data subjects, third parties, impacted groups |
| Who has access? | Principal, role, tenant, record, action, purpose |
| To whom and where is data transferred? | Recipient/provider/subprocessor/region inventory |
| Where are new copies created? | DFD, search, AI, messaging, logs, caches, tests, backups |
| When is data deleted? | Retention rules, deletion scope, hold exceptions |
| What transparency/rights conditions apply? | Privacy review reference and UX evidence |
| How could data leak or be inferred? | Risk register and threat tests |
| How is operation proven? | Code/test metrics, reviews, and operational checks |

### 18.1. Privacy user stories

- **As** an assigned Support agent, **I want** to view a summary of the exact ticket **so that** I can resolve it quickly without receiving out-of-scope customer data.
- **As** a user choosing store pickup, **I want** home delivery address fields not to be required **so that** I do not provide unnecessary data.
- **As** a data steward, **I want** to locate all derived copies of a source **so that** deletion requests and label changes can be evaluated.
- **As** a security reviewer, **I want** to verify a tenant A user cannot retrieve tenant B RAG chunks **so that** authorization is proven to occur before the model.
- **As** an SRE, **I want** to debug failures via event IDs and error codes **so that** incidents are traced without storing raw customer details.

Each story should have **acceptance criteria** automated where feasible and an assigned owner for reviews requiring human judgment.

## 19. End-to-end Privacy by Design testing

| Scenario | Expected outcome |
| --- | --- |
| Checkout selects store pickup | Home delivery address is not required when unnecessary |
| Client sends hidden field outside schema | Server rejects/strips per policy; does not store silently |
| New SDK sends device ID outside inventory | Network/contract checks catch it before release |
| Tenant A user accesses tenant B record | Server-side DENY; no sensitive body or metadata exposed |
| Support has role but is not assigned ticket | Cannot view or download that ticket |
| Document with unverified label shared externally | Kept restricted, REVIEW_REQUIRED, never defaulted to PUBLIC |
| Event producer adds `customer_phone` field | Schema/allowlist test blocks emitting the unapproved field |
| Report CSV includes raw chat content column | Export contract blocks columns not serving the purpose |
| RAG retrieves chunks from unauthorized docs | Blocked before context is sent to the model |
| AI tool attempts to read full customer profile | Out-of-scope tools/fields are not granted |
| Redacted PDF still retains PII text layer | Release copy is rejected |
| Secret appears in prompt or exception | Not propagated into logs; handled per policy |
| Log/APM error serializer prints raw payload | Negative test FAILS so logging is fixed |
| Processing purpose shifts from Support to marketing | Must undergo new purpose and condition assessment |
| SaaS/AI provider changes region or retention | Reviewed before enabling the new processing flow |
| Data owner upgrades source label | Search, API, cache, and consumers enforce the new label |
| Export job times out or cancels | Temporary files cleaned up per TTL and permissions |
| Queue/DLQ holds old messages with PII | Governed by lifecycle and permissions; no policy-violating replay |
| Valid deletion request | Source, index, vectors, caches, recipients handled and evidenced |
| Backup restored from before deletion request | Deletion/label/permission updates reapplied before opening access |
| Staging uses real data instead of synthetic | Detected and governed as an approved exception |
| Form notice fails to display in right context | Release blocked or fixed per determined obligations |

### 19.1. Negative tests carry unique value

Do not test only the **happy path**; actively test **sending extra fields, spoofing labels, swapping tenant/record IDs, attaching a new consumer, triggering debug logs, replaying old messages, forwarding links, and querying chunks after permission revocation**. When a test fails, never manually delete sensitive test output and ignore the root cause; fix the source control and re-verify.

### 19.2. Testing usability and correctness

PbD must also prove users can complete legitimate work. If reducing data breaks reconciliation, prevents agents from resolving tickets, or disrupts offline operations, adjust the **minimum sufficient scope** or design a controlled flow rather than abandoning safeguards altogether.

## 20. Governance metrics and evidence

| Metric | How it is measured | Interpretation pitfalls |
| --- | --- | --- |
| **Field-purpose coverage** | Fields with necessity review / fields actually collected and processed | Missing SDKs/logs create an inflated denominator |
| **Access scope violations** | Tests/cases blocked due to wrong tenant, record, or action | High block counts alone do not prove every path is safe |
| **Default privacy posture** | Flows whose default permissions/sharing/telemetry match policy | Config declared without matching runtime enforcement |
| **Sensitive copy count** | Storage points holding raw PII/secrets on the data map | Shadow copies may not yet be inventoried |
| **Purpose drift** | New consumers or reuse lacking valid review | Do not count only newly added fields |
| **Retention coverage** | Assets with active rules and jobs/TTLs / in-scope assets | Existing rules do not prove deletion ran |
| **Deletion evidence** | Downstream points with processing evidence / points requiring action | Valid backup exceptions must be reported separately |
| **ACL propagation latency** | Time from permission/label change until downstream enforcement | Latency creates an exposure window |
| **Raw payload logging incidence** | Out-of-policy PII/secrets detected in logs | Zero detections does not prove non-existence |
| **Provider review coverage** | AI/SaaS recipients with valid, current assessments | Avoid judging merely by brand or pricing tier |
| **Valid task completion** | Legitimate workflows succeeding under controls | Blocking everything defeats the purpose |
| **Review exception aging** | Overdue exceptions still permitting processing | Requires active owners and expiration/revocation |

**Never cite a “100% privacy compliance” figure without specifying exact scope and evidence.** Assessments should answer: in which flows, versions, tests, and timestamps did the system operate properly?

## 21. Case study: redesigning an AI-enabled Support platform

**Current state:** A Support app receives emails, chats, PDFs, and images. The backend copies the entire `CustomerEntity` into tickets. An AI assistant pulls the last 40 chat turns, retrieves the top 20 chunks from a shared multi-tenant index, and sends everything to a model API whose retention has not been assessed. The agent has broad SQL tools. Tracing logs raw prompts and tool outputs. Product wants to reuse all conversations for fine-tuning. Backups follow a schedule disconnected from application deletions; staging replays production events. The UI has a single line saying “we may use data to improve services” without detailing the new flow.

### 21.1. Phase-by-phase analysis

**Phase A – Define purpose:** Separate two outcomes: (1) summarizing an active ticket; (2) model research/fine-tuning. Do not use approval for task (1) to automatically enable task (2). Evaluate processing conditions, recipients, scope, and accountability separately.

**Phase B – Data map:** Map customer source, ticket/chat, attachments, OCR, search chunks, embeddings, model API, prompt cache, logs, feedback, training storage, exports, backups, staging, and recipients. Assign an owner, category, label, and retention at every node.

**Phase C – Source minimization:** For AI summaries, query only the assigned ticket, select relevant turns and resolution fields; exclude payments, identity documents, credentials, and unrelated tickets. Unlock more data only when business necessity and authorization are verified.

**Phase D – RAG and tool authorization:** Index by source/tenant and enforce ACLs before the model; tools return narrow task-scoped outputs without arbitrary SQL or admin service identities. Prompt injection in attachments cannot alter policies.

**Phase E – Provider and UX:** Assess processing location, retention, data use, support access, subprocessors, and deletion; update notices and choices per applicable requirements rather than treating a generic sentence as blanket approval.

**Phase F – Logs, testing, lifecycle:** Replace raw payloads with metrics; use synthetic data in staging; apply TTLs to caches and queues; use lineage to delete chunks/indexes; restore drills must reapply deletions/revocations. Test suite covers cross-tenant access, prompt leaks, deleted asset retrieval, tool overreach, cache isolation, and summary quality benchmarks.

### 21.2. Illustrative redesigned architecture

~~~mermaid
flowchart LR
    U[Authenticated Support agent] --> APP[Support API]
    APP --> AUTHZ[Check ticket assignment tenant purpose]
    AUTHZ --> PROJECT[Project exact fields and relevant turns]
    PROJECT --> REDUCE[Screen secrets PII and excess content]
    REDUCE --> AI[Approved model environment]
    AI --> CHECK[Validate output schema and scope]
    CHECK --> AGENT[Agent views summary for exact ticket]
    AUTHZ --> RAG[RAG retrieval ACL before context]
    RAG --> REDUCE
    APP --> AUDIT[(Audit metadata)]
    AI --> TTL[(Short-lived cache)]
    TTL --> ERASE[Deletion and expiry workflow]
~~~

This model does not promise to eliminate every AI risk. It **narrows the permissible data scope** and provides checkpoints verifiable independently of model-generated text.

### 21.3. Decisions requiring evidence

| Decision | Evidence required |
| --- | --- |
| Use AI for ticket summarization | Reviewed use case, necessity, and processing conditions |
| Grant AI access to a ticket | User/tenant/assignment check, negative tests |
| Select prompt contents | Field/turn selection and sensitive-input screening |
| Send data through provider | Provider/recipient review and actual configuration |
| Expose output in dashboard | Output contract, authorization, and label |
| Use feedback for fine-tuning | Separate purpose, authorized data, provenance |
| Retain cache/chunks/logs | Owner, policy, retention, IAM |
| Delete data upon valid request | Copy map, deletion logs, and restore drill |

## 22. Hands-on exercise and guided solution

### 22.1. Scenario

A company builds an order verification feature using document photos. The app proposes requesting precise location and camera permissions **immediately on app launch**, forcing all users to upload photos of full identity documents, and storing photos forever “for potential disputes.” An analytics SDK automatically captures device IDs and screenshots. The system sends photos to an AI provider for OCR, then stores raw images, OCR transcripts, embeddings, and prompts across three environments. Delivery partners can download all photos to troubleshoot issues. The QA team refreshes from production weekly.

Tasks:
1. State the **business outcome** and minimum fields/data formats to consider.
2. Identify components that **collect too early, collect too much, or use data out of purpose**.
3. Design **privacy by default** for camera, location, files, SDK, and partners.
4. Build a privacy-aware data map for raw images, OCR, embeddings, logs, exports, tests, and backups.
5. Propose **privacy review questions** for using the AI provider and retaining dispute photos.
6. List at least **10 negative tests**, effectiveness metrics, and control limitations.
7. Write a **deletion workflow** upon end of purpose or valid deletion request, including restore.

### 22.2. Guided solution

**Purpose and minimization:** Examine the specific outcome needed: verifying a required user attribute, validating an invoice, or confirming the order belongs to the requester? Source-side verification or storing only the verification status/required attribute may work instead of forcing every user to upload document photos. If legal or business needs genuinely require the original file, define a dedicated purpose, access rules, and retention limit.

**Defaults:** Do not request camera/GPS before the feature is triggered; do not collect location if unneeded; do not keep raw images indefinitely by default; configure the SDK not to capture sensitive form screens; send only the needed image region to an assessed OCR provider if processing conditions permit. Delivery partners must not download photos if fulfillment workflows do not need them.

**Data map:** Upload source, temporary files, OCR service, provider, text output, embeddings/vector index, previews, logs, audits, storage, exports, backups, test/staging. Every node needs an owner, label, category, purpose, recipient, permissions, TTL, and deletion rule.

**AI/provider:** Who processes it, where, under which subprocessors, data use/training terms, and retention; whether logging can be restricted; how requests/images are deleted; and which terms and settings actually apply to the active service tier. Never rely on product tier names as absolute guarantees.

**Representative negative tests:** Camera activates automatically; GPS collected after user declines; server accepts out-of-schema fields; SDK captures screenshots; OCR receives full file when one page suffices; cross-tenant ticket downloaded; view-only user exports full dataset; embeddings remain retrievable after deletion; raw prompt enters error logs; unapproved provider called; staging contains raw production data; temp files survive timeout; restore resurrects deleted photos. Tests must cover success, error, and retry paths.

**Deletion:** Verify scope and hold obligations, stop unnecessary new intake/egress, handle raw images, OCR, embeddings, logs, caches, previews, exports, providers, and partners; manage backups per valid schedule, reapply deletions on restore, and record per-node evidence. Never claim complete deletion without confirming copies held outside direct control.

## 23. Common mistakes

| Mistake | Why it is not PbD |
| --- | --- |
| “Encrypting the whole data lake removes the need to reduce data” | Encryption does not eliminate excess fields, wrong purposes, or sprawl |
| “Just label everything CONFIDENTIAL” | Labels do not establish necessity or authorization |
| “Having a notice allows using data for any purpose” | Transparency does not replace legal basis, conditions, or scope |
| “Hiding a column in the UI is minimization” | APIs, logs, and exports may still transmit full values |
| “We instructed the AI not to leak PII” | The model already received PII and can still emit out-of-scope outputs |
| “Embeddings aren’t human-readable so they’re anonymous” | Vectors and metadata can remain sensitive, linkable, and inferable |
| “Provider doesn’t train on inputs so there is no retention” | Request logs, caches, support access, and backups must be checked separately |
| “Disabling the download button prevents copying” | Displayed content can still be captured |
| “Test data needs no policy because it’s internal” | Production copies remain sensitive replicas |
| “Deleting from the database deletes everywhere” | Search, queues, backups, SaaS, and exports still retain copies |
| “Blocking every flow equals success” | Obstructs valid needs and drives shadow IT |
| “One QA pass is enough” | Schemas, providers, purposes, recipients, and permissions drift over time |

## 24. Privacy by Design implementation checklist (Supplement 2)

- [ ] Specific purpose and **business outcome** defined—no vague generic names.
- [ ] Every field has a necessity review and non-collection or coarser alternatives evaluated.
- [ ] **Data inventory** exists with owner, labels, categories, sources, and lineage.
- [ ] Data map covers forms, APIs, SDKs, logs, events, queues, caches, indexes, AI, SaaS, backups, exports, and tests.
- [ ] **Classification, processing permission, transparency/consent, and authorization** are clearly separated.
- [ ] Privacy threat model evaluates linkability, inference, overcollection, purpose drift, and retention.
- [ ] Privacy-by-default is explicitly configured—not just notices or checkboxes.
- [ ] User/tenant/record/field/purpose are verified from **trusted server-side sources**.
- [ ] Sensitive fields are not automatically exposed to APIs/events/AI when domain schemas evolve.
- [ ] Separate policies and approvals govern original downloads, bulk exports, and external sharing.
- [ ] Notices and choices appear at the right moment, match actual behavior, and avoid dark patterns.
- [ ] Special data categories, secrets, and third-party personal data are accounted for.
- [ ] RAG/AI processes only in-scope data prior to model invocation; tools enforce narrow permissions.
- [ ] Prompts, vectors, summaries, memory, and train/eval datasets have labels, purposes, and retention.
- [ ] Providers/partners, processing regions, subprocessors, data use, and deletion are assessed against real settings.
- [ ] Logs/tracing/APM do not capture raw payloads, tokens, or file contents unnecessarily.
- [ ] Field/record projection, derived-copy controls, and true redaction are implemented where needed.
- [ ] Queues/DLQs, temporary exports, indexes, caches, and copies have owners, permissions, and TTL/retention.
- [ ] Staging/test uses synthetic data by default; exceptions have approvals and expiration schedules.
- [ ] Deletion workflow covers lineage, recipients/providers, and backup handling.
- [ ] Restore drills reapply deletions, label changes, and permission revocations before serving access.
- [ ] Positive/negative tests cover IDOR, wrong tenant, extra fields, links, prompts, and deleted data.
- [ ] Both **data exposure levels and valid task completion** are measured.
- [ ] Privacy design reviews and owners exist across discovery, architecture, implementation, release, and operations.
- [ ] Changes to purpose, fields, recipients, models, providers, regions, retention, or policies re-trigger review.

**Key takeaway:** Privacy by design is not a pre-release sign-off formality, a lengthy notice, or a security label slapped onto overcollected data. It is the discipline of **making accountable design decisions from day one**: knowing why data is needed, not creating what is unnecessary, limiting recipients and purposes, enforcing controls at the right boundary, maintaining appropriate transparency and rights, and governing every copy until end-of-life. Outcomes must be backed by **architecture, configuration, tests, minimal audits, retention/deletion, and traceable review decisions**, while valid business functions continue working properly.
