# API Versioning and Purpose Changes

## 1. Learning Objectives and Context

After this lesson, learners will be able to:

- Distinguish **API contract versioning** from **data processing purpose versioning**, and explain why technically compatible changes can still introduce privacy risks.
- Identify API changes that impact the collection, usage, sharing, retention, and deletion of personal data.
- Design versioning mechanisms, purpose policies, authorization, and data controls synchronized across gateways, microservices, queues, and partners.
- Plan API migrations without breaking the ability to fulfill data subject rights or implicitly expanding permissions on already-collected data.
- Build contract tests, security/privacy tests, monitoring, and legacy-version sunsetting workflows.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the goal is protecting privacy across the entire personal data lifecycle: **purpose definition, collection minimization, transparency notices, Privacy by Design, sharing governance, retention, deletion, fulfilling data subject rights, and privacy impact assessments**. In API and microservices architectures, those decisions are often enforced across multiple distinct services, so a small change to an API contract can alter data flows without users noticing.

**Opening scenario:** API v1 returns contact details to the customer support service to resolve tickets. Version v2 adds an interaction history field, while data is simultaneously routed into a behavioral analytics tool. Returning an extra field might not break legacy clients, yet **reusing the data for a new analytics purpose** must be assessed separately for necessity, processing conditions, transparency, access limits, and retention duration.

> **Core principle:** API compatibility does not equal purpose compatibility. A client able to call a new endpoint is not thereby permitted to process personal data for a new purpose.

## 2. Two Versioning Concepts to Manage Separately

### 2.1. What Is an API Contract Version?

An **API contract** describes the interaction interface between client and server: endpoints, methods, parameters, request/response schemas, required fields, error codes, behaviors, access permissions, and operational terms. **API versioning** enables controlled contract evolution so clients have time to upgrade and providers can retire outdated usage patterns.

Examples of version representation:

- **URL path:** `/api/v1/customers` and `/api/v2/customers`.
- **Header:** `API-Version: 2026-11-30` or an organization-defined version header.
- **Media type:** `Accept: application/vnd.example.customer.v2+json`.
- **Contract release date:** some APIs use date-based versions tied to published behavior sets.

No single approach is universally right for all systems. What matters is that **the versioning scheme is explicit, testable, documented, and has a retirement path for older versions**. API versions do not necessarily mirror internal deployment versions of individual microservices.

### 2.2. What Is a Processing Purpose Version?

**Personal data processing purpose** answers: why does the organization need to collect or use data, for which data, for which task, by whom, and for how long? Purposes can be expressed in a **purpose registry/policy** so systems enforce them consistently.

Example:

| Illustrative Purpose Code | Business Scope | Minimal Data to Evaluate |
| --- | --- | --- |
| CUSTOMER_SUPPORT | Handle received support tickets | Needed contact info, ticket ID, handling status |
| ACCOUNT_SECURITY | Detect unauthorized access behavior | Appropriate login/security metadata |
| PRODUCT_ANALYTICS | Measure product flow effectiveness | Data-minimized events, typically without email |
| BILLING | Issue and process invoices/transactions | Necessary billing details |
| MARKETING_PERSONALIZATION | Personalize marketing content | Only fields assessed and authorized for this purpose |

A purpose code **does not by itself create a legal basis**. It is a technical representation of an assessed, approved purpose paired with appropriate policies. When purpose changes, owners must determine whether processing remains within permitted scope or requires new notices, choices/consent, data limits, or impact assessments under applicable regulations.

### 2.3. Comparison Matrix

| Characteristic | API Version | Purpose/Policy Version |
| --- | --- | --- |
| Question answered | What does the client send/receive and how does it interact? | **Why** is data processed, by whom, and within what scope? |
| Management unit | Endpoint contract or API product | Processing purpose, authorization rules, and data lifecycle |
| Typical changes | Renaming fields, splitting endpoints, error payload structure | Expanding data for analytics, adding recipients, changing retention |
| Testing | Contracts, compatibility, validation | Access control, consent/processing conditions, minimization, retention, sharing |
| Independence | API can change while keeping the same purpose | Purpose can change even when payloads and endpoints stay unchanged |

**Implication:** systems should record and govern both **api_contract_version** and **purpose_policy_version** when decision traceability is needed. Never treat API v2 as an implicit signal that every use of data in v2 is valid.

## 3. Classifying API Changes by Privacy Risk

Changes can be evaluated along two axes: **technical compatibility** and **impact on purpose, data, recipients, and retention**.

| Change | Potentially Backward Compatible? | Privacy Aspect to Assess |
| --- | --- | --- |
| Add optional response field | Yes, depending on how clients handle unknown fields | Is the field new personal data? Do clients/partners need to know it? |
| Rename or remove field | Usually requires client migration | Risk of breaking access/deletion requests or audit records? |
| Add detailed search parameter | Potentially | Expands querying of sensitive data or identity inference? |
| Raise maximum returned record limit | Potentially | Bulk data export risk and access scope expansion. |
| Switch default from masked to full data | Syntactically yes | Expands disclosure; must review authorization and purpose. |
| Add webhook or data event | Potentially | New recipients, out-of-purpose sharing risk, replay, and destination retention. |
| Add logging or analytics | May not change API | Additional processing purpose and secondary data store. |
| Enable cache/CDN or store copies | Potentially | Data in new locations, TTL, deletion rights, and sharing risk. |
| Switch data-processing partner | API may stay unchanged | Cross-party responsibilities, purpose, sharing, storage location, and deletion. |
| Convert sync task to async | Client may need changes | Queues, retries, holding copies, deleting pending data. |

**Example of a silent change:** v1 returns region code and support status; v2 adds date of birth. A legacy client may ignore date of birth without throwing errors. Yet date of birth still **crossed the network and may enter logs and caches**. Standard technical compatibility tests are therefore insufficient.

## 4. Choosing an API Versioning Strategy

### 4.1. Versioning in the URL

~~~http
GET /api/v1/customers/customer_42
GET /api/v2/customers/customer_42
~~~

Pros: easy to observe and route through gateways; API consumers clearly see versions. Cons: multiple routes and docs; if one handler processes all versions, branching logic grows hard to control. Never treat newer versions as "broader permissions by default."

### 4.2. Versioning via Header or Media Type

~~~http
GET /api/customers/customer_42
API-Version: 2026-11-30
Accept: application/json
~~~

This decouples resources from contract versions, but requires gateways, caches, proxies, SDKs, docs, and observability to honor the header properly. If caches ignore the version header, v2 data may be served to v1 clients.

### 4.3. Change Levels and Compatibility

An organization may adopt SemVer-like conventions for SDKs or schemas: breaking changes require explicit version plans; backward-compatible changes can stay within a version. However, **SemVer cannot replace privacy reviews**.

Manage independently:

1. **Contract change:** impacts requests/responses and legacy clients.
2. **Data-flow change:** sources, destinations, data categories, accessible contents.
3. **Purpose change:** new purpose or expanding existing processing.
4. **Control change:** permissions, retention, how deletion requests and processing conditions are met.

All four categories may require review, even when an API release does not bump a major version.

### 4.4. Do Not Let Fallbacks or Defaults Leak Data

Avoid automatically routing clients without a declared version to the version returning the most data. If missing/invalid, handle per published safe contract or reject when an applicable policy cannot be determined. Separate **the API version requested by the client** from **the access policy actually enforced by the server**.

Error example to avoid:

~~~text
apiVersion = request.header["API-Version"] ?? "latest"
response = customerService.getAllFields(customerId)
~~~

If "latest" adds sensitive data, legacy clients may receive unneeded information. Good design binds versions explicitly and returns only permitted fields per path.

## 5. When Does a Processing Purpose Change?

No single syntactic cue identifies every case. These changes require evaluation:

- Using data collected for customer support for **behavioral analytics**, advertising, scoring, or other goals.
- Transferring data to a **new partner** or to an existing partner for a different purpose.
- Combining previously separated data sources to build deeper personal profiles.
- Increasing granularity or extending retention beyond initial necessity.
- Collecting additional sensitive personal attributes or widening groups with access.
- Changing how automated decisions are made or using data in tasks significantly affecting individuals.
- Reusing backups, event logs, or test data for secondary purposes.

**Distinguish:** expanding an existing purpose, changing how the same purpose is carried out, and creating a new purpose. Classification depends on notice contents, collection context, reasonable expectations, relevant data, and applicable regulations. Engineering teams should not self-conclude "same purpose" solely because an endpoint or database table remains unchanged.

### 5.1. Questions in the Assessment Step

| Question | Example to Clarify |
| --- | --- |
| What was the original purpose? | Resolving support tickets, billing, account security. |
| Which data was collected for that purpose? | Email, ticket ID, contact status. |
| Which data does the new purpose need? | Page view counts, content category, device class. |
| Can the goal be achieved with less data? | Aggregate counts instead of transferring entire profiles. |
| Do processing conditions change? | Need updated notices, processing basis, consent/choices where applicable? |
| Who are the recipients and processors? | Microservices, partners, analytics stores, webhooks. |
| Impact on historical data? | Can previously collected data continue to be used for the new purpose? |
| Retention and data subject rights? | Does duration, deletion feasibility, access, objection, or consent withdrawal change where applicable? |
| Is risk high enough for an impact assessment? | Sensitive data, large scale, multi-source joining, broad sharing. |

Do not "retroactively legitimize" using historical data merely by changing API descriptions, updating policies, or releasing a new version. Separately establish conditions for previously collected data, especially when users opted out of a purpose or data was collected under narrow scope.

## 6. Change Documentation Must Link Contracts to Data Governance

A change request should include two parallel parts: **API changelog** and **privacy impact record**.

| Item to Record | Contents |
| --- | --- |
| Change ID, owner | Accountable team and work item ID. |
| API contract | Endpoints, versions, schemas, behavioral changes, migration plan. |
| Data categories | Added/removed fields, personal data categories, sensitivity, origin. |
| Purpose | Current and proposed purposes, associated policy versions. |
| Consumers | Microservices, clients, webhooks, partners, each party's permissions. |
| Data destinations | Databases, queues, caches, logs, analytics, backups, other stores. |
| Access conditions | Authorized people/units, scopes, policies, tenants, preference states. |
| Lifecycle | Retention, deletion, rectification, fulfilling subject requests, historical data. |
| Notices & assessments | Notices, choices/consent if applicable, purpose-compatibility check, impact assessment if needed. |
| Validation & rollout | Tests, feature flags, metrics, rollback, deprecation, and v1 retirement date. |

A **purpose registry** can serve as a policy definition source:

~~~yaml
purpose:
  code: CUSTOMER_SUPPORT
  policy_version: 4
  description: Handle customer support inquiries
  allowed_data_categories:
    - customer_contact
    - support_ticket_status
  allowed_consumers:
    - support-service
    - support-agent-console
  allowed_actions:
    - read
    - update_ticket
  retention_policy_ref: support-retention
  notice_ref: support-privacy-notice
~~~

The example is an illustrative structure. Lists like `allowed_consumers` or `allowed_data_categories` are insufficient alone for authorization decisions: the system must still verify actor, tenant, target data object, action, preference state, and corresponding legal/business conditions.

**Policy versioning** helps trace which rules applied at a point in time. Yet a new `policy_version` does not automatically authorize using historical data; purpose expansion must go through a dedicated assessment process.

## 7. Designing APIs to Return Minimal Purpose-Scoped Data

### 7.1. Avoid One "Return Everything" Endpoint for All Services

Dangerous response example shared across clients:

~~~json
{
  "customer_id": "cust_42",
  "full_name": "Nguyen A",
  "email": "a@example.com",
  "phone": "0900000000",
  "birth_date": "1990-01-01",
  "recent_transactions": ["..."],
  "health_notes": ["..."]
}
~~~

Even if a client displays only the email, it receives the remaining fields and may inadvertently place them into caches, logs, or analytics. Classify data and design responses around **purpose and granted permissions**, not merely what internal models store.

Example v1 for ticket handling:

~~~json
{
  "ticket_ref": "ticket_843",
  "customer_ref": "cust_42",
  "contact": {
    "phone_masked": "09******00"
  },
  "status": "in_progress"
}
~~~

In an approved workflow requiring a customer callback, a dedicated endpoint can return the full phone number to an authorized service or agent, accompanied by access auditing. Creating API v2 does not mean v2 automatically serves to return the entire customer profile.

### 7.2. Field Selection Principles

1. Specify the **data category** of each field, especially sensitive fields.
2. Bind fields to the **business purpose and action** needing them.
3. Verify client identity, role, tenant, object, and relevant permission state.
4. Build **dedicated projections or DTOs** per action; never serialize raw database entities.
5. Do not return unlisted fields even when internal databases/services already hold them.
6. Apply the same rules to pagination, search, exports, batch jobs, and webhooks.
7. Verify logs, caches, traces, validation errors, and retries do not carry full payloads.

**Masked data** is not always anonymous data. Partially masked phone numbers, customer codes, or tokenized values can still allow linkage or identity inference depending on context.

## 8. Purpose-Bound Authorization on API Calls

Control layers should complement one another:

- **Authentication:** verify who the client/human/workload is.
- **Authorization:** can the actor perform the action on that resource/tenant?
- **Purpose policy:** is the action's purpose defined, permitted, and aligned with data scope?
- **Consent/preference/state where applicable:** are specific conditions for the purpose satisfied?
- **Data projection:** transmit only appropriate fields.
- **Audit:** record decisions and outcomes with minimal metadata.

### 8.1. OAuth Scopes Do Not Automatically Guarantee Valid Purpose

A token with `customer.read` or `profile:read` represents a technical permission delegated via configuration. That scope **does not by itself prove** data processing aligns with applicable policies and regulations. Evaluate in context: which client, on whose behalf, which purpose, whose resource, and which intended fields.

Illustrative internal request example:

~~~http
GET /api/v2/support-tickets/ticket_843/contact
Authorization: Bearer <access-token>
X-Correlation-ID: req_8412
~~~

On the server, never trust a client self-declaring `purpose=SUPPORT` and skip checks. Cross-check purpose against **client registration**, granted permissions, ticket task, tenant, and active policy. For browser-originating requests, clients can be manipulated by users; purpose declarations are inputs, not proof.

### 8.2. Control Middleware Pseudocode

~~~text
function getContact(principal, client, ticketRef, requestedApiVersion):
    contract = resolveSupportedContract(requestedApiVersion)
    ticket = loadTicketMetadata(ticketRef)
    actorContext = authenticateAndBind(principal, client)

    assertSameTenantOrDelegatedAccess(actorContext, ticket.tenant)
    purpose = purposeRegistry.resolveForWorkflow(
        client.id, "CUSTOMER_SUPPORT", ticketRef
    )
    policy = policyRegistry.getApplicablePolicy(purpose, ticket)

    if not policy.permits(actorContext, "contact.read", ticket):
        audit("contact.read", actorContext, ticketRef, purpose, "DENY")
        raise Forbidden()

    if not dataUseConditionsSatisfied(ticket.subjectRef, purpose, policy):
        audit("contact.read", actorContext, ticketRef, purpose, "DENY")
        raise Forbidden()

    contact = contactService.readAllowedContact(ticket.subjectRef, policy)
    response = contract.projectAllowedFields(contact, policy)
    audit("contact.read", actorContext, ticketRef, purpose, "ALLOW")
    return response
~~~

This is **architectural pseudocode**, not a complete authorization system. Real environments must handle policy reloading, consistency when permissions change, cache access, dependency failures, auditing failed requests, and distinguishing permitted actions from actually completed ones.

### 8.3. Tenant- and Object-Level Authorization

In multi-tenant systems, a broad scope may allow calling an endpoint yet prohibit reading resources of another tenant. Authorization decisions must bind **actor + action + resource + tenant + purpose + policy context**; never treat route versions or client-sent fields as trusted permission sources.

## 9. Microservices Architecture to Govern Purpose Changes

~~~mermaid
flowchart TD
    A["Clients v1 / v2 / partners"] --> G["API Gateway: auth, routing, quotas"]
    G --> P["Policy Decision Point: actor, tenant, action, purpose"]
    P --> S["Domain service: business controls"]
    S --> D[("Personal data store")]
    S --> O["Outbox / schema-enforced event bus"]
    O --> U["Support service"]
    O --> N["Analytics service: purpose gate"]
    U --> R["Purpose-scoped data store"]
    N --> T["Minimal analytics store"]
    C["Contract + purpose + retention registry"] --> P
    C --> S
    C --> N
    S --> L["Minimal audit metadata"]
    N --> L
~~~

In practice, gateways hold only partial context; business permissions and disclosure checks are still required at the resource-owning service. Never treat a single gateway allow decision as blanket permission to decrypt/read all records downstream.

### 9.1. Data Sharing Between Microservices Is Not a Default Right

Services within the same organization can still serve **different purposes**. For example, `support-service` needs phone numbers to contact customers, whereas `analytics-service` needs only ticket counts per time bucket.

Sound design practices:

- Use **purpose-driven events** or dedicated projections: `ticket_closed` carries ticket category and time bucket, not email and conversation transcripts.
- Subscribe only authorized consumers. Check topic receive rights, DLQ read access, backups, and replay rights.
- Version **event schemas** independently of public APIs; bumping a version does not automatically allow legacy consumers to receive new fields.
- Limit data usage at consumers: filter/redact at the producer or broker, rather than relying solely on consumers "promising not to use" extra data.
- Attach retention and delete/rectify handling to copies consumers must keep.

**Warning:** a new field in a broadcast event may be received by every subscriber, even subscribers whose code ignores that field. Event schema backward compatibility must therefore pair with recipient and sharing assessments.

### 9.2. Do Not Confuse Trace/Baggage With Processing Authority

Correlation IDs and trace context link service calls. Never pass names, emails, or sensitive data in trace/baggage headers. If a purpose code or policy ref travels alongside, receiving services must authenticate the source and apply policy—never blindly trusting headers spoofable from outside.

### 9.3. Asynchrony and Backlogged Data

Queues, retries, DLQs, and replays mean an event may execute **after permissions or purposes change**. Explicitly define:

- Can old messages run under policies from creation time, or must conditions be re-checked at execution time?
- If a subject withdrew preferences or submitted a valid deletion request, how are pending messages handled?
- How long is data kept in queues, DLQs, snapshots, or object storage?
- How do you stop a new consumer from replaying historical data for a purpose not permitted when the data was collected?

Policies depend on context yet must be designed deliberately in line with processing conditions, rather than relying on default system retry behavior.

## 10. Case Study: From Support API v1 to Analytics API v2

Suppose a ticket platform has:

- **v1:** `support-service` receives contact details and status to handle customer inquiries.
- **Proposed v2:** adds `customer_segment` and sends interaction history to `analytics-service` to predict churn.

### 10.1. Risk Analysis

| Changed Element | Privacy Question |
| --- | --- |
| `customer_segment` | Where is the attribute inferred from? Could it reveal sensitive characteristics? |
| Interaction history | Does it contain chat transcripts, complaints, or sensitive data? |
| New `analytics-service` | Does it introduce a new purpose, new access, new copies, and new retention? |
| Historical data | Under what conditions may data originally collected for support be reused for analytics? |
| Legacy clients/partners | Could they inadvertently receive extra fields or access the new endpoint? |
| Data deletion | When users exercise valid rights, how are derived data and the analytics store handled? |

Do not solve this simply by "adding an optional field and keeping the old endpoint." Even when v2 is backward compatible, it creates **data flows and purposes requiring assessment**.

### 10.2. Data Minimization Option

If the goal is solely tracking daily ticket closure rates and feature usage, emit **aggregated events**:

~~~json
{
  "event_name": "support_ticket_closed",
  "event_version": 2,
  "properties": {
    "ticket_category": "billing",
    "resolution_time_bucket": "1_3_days",
    "channel": "web",
    "count": 1
  }
}
~~~

This example avoids direct emails or support transcripts, yet still requires checking automatic metadata, IDs, IPs, event linkability, recipients, processing conditions, and retention. Where individual-level analysis is needed, justify necessity, design commensurate safeguards, and govern the purpose separately.

### 10.3. Recommended Outcome

1. Keep the support API on a **minimal projection**; omit analytics attributes from support client responses if unneeded.
2. Define **PRODUCT_ANALYTICS** in the registry and assess processing conditions, transparency, and user choices where applicable.
3. Build a separate analytics event with data-minimized fields; do not transfer full CRM or ticket records.
4. Use historical data only once reuse is validated as permitted; never backfill old data automatically.
5. Establish retention/deletion conditions for the analytics store and all receiving endpoints.
6. Test that v1 clients receive no new fields, v2 clients cannot bypass the purpose gate, and subscribers cannot read out-of-scope topics.

## 11. Versioning Data Contracts and OpenAPI

### 11.1. Illustrative API Specification Excerpt

~~~yaml
openapi: 3.1.0
info:
  title: Support Data API
  version: 2.0.0
paths:
  /api/v2/support-tickets/{ticketRef}/summary:
    get:
      summary: View data-minimized ticket summary
      description: |
        For authorized support workflows only.
        Requires server-side tenant, permission, and purpose checks.
      parameters:
        - name: ticketRef
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Ticket summary
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [ticket_ref, category, status]
                properties:
                  ticket_ref:
                    type: string
                  category:
                    type: string
                    enum: [billing, technical, other]
                  status:
                    type: string
                    enum: [open, in_progress, closed]
        "403":
          description: Insufficient permissions or policy conditions not met
~~~

Schema constraints specify **which data is allowed to appear**, yet OpenAPI does not replace runtime authentication, resource authorization, or purpose checks. Never cite a "purpose" description in documentation as control evidence unless the server enforces it.

### 11.2. Contract Tests Must Check for Excess Data

Standard contract tests typically catch only missing fields or wrong types. For personal data, add **negative assertions**:

- v1 lacks new fields reserved solely for v2.
- Support clients do not receive full email when only masked values are needed.
- Responses contain no unknown fields even when internal models add properties.
- Exports, search, and error endpoints do not leak raw personal data.
- Invalid headers/versions do not fall back to a schema returning more data.
- Cache keys distinguish version and permission context where needed; never serve wrong responses across tenants or actors.
- Documentation and SDKs publish only approved scopes/purposes.

## 12. Migration Planning During Purpose Changes

Migrations must account for both **clients running legacy versions** and **already-existing data**.

### 12.1. Rollout Roadmap

1. **Inventory:** list endpoints, clients, SDKs, consumers, datasets, webhooks, queues, caches, logs, partners, and current purposes.
2. **Assess changes:** diff old/new schemas and data flows; identify purpose scope, notice elements, choice mechanisms, and impact assessments if needed.
3. **Safe design:** minimize data, split projections by purpose, define policies, event schemas, and retention controls.
4. **Publish contract:** release v2, docs, and changelog; prepare SDKs and contract tests.
5. **Deploy policy before feature:** ensure new permissions activate only when processing conditions are genuinely satisfied.
6. **Canary:** enable for controlled clients/tenants, monitor responses/destinations, exclude personal data from deployment reports.
7. **Migrate clients:** track adoption, confirm consumers receive no out-of-scope fields.
8. **Assess historical data backfill:** migrate only subsets meeting purpose and conditions; never transfer everything by default.
9. **Sunset v1:** announce timeline, deadline, client upgrade guide; define handling for un-upgraded callers.
10. **Clean up leftover data:** clear unneeded caches/queues/exports, revoke old access, verify retention, update docs.
11. **Final verification:** test data subject rights, inventory data flows, and record rollout evidence.

A version may be **deprecated** while still running; **sunset** is the planned date to end support; **retired** means the access path is actually shut down. Distinguish these states clearly in documentation and observability.

### 12.2. Rollback Plans Must Protect Privacy

Rolling back application code does not automatically recall data already emitted via new events. Design how to:

- Halt new sharing paths or consumers.
- Disable expanded authorization policies.
- Identify copies/queues/data exports created during the trial window.
- Delete, restrict access, or handle that data per applicable obligations and procedures.
- Restore the ability to fulfill access/deletion requests across both legacy and new data.

Never treat a UI feature flag as the sole control point: servers, collectors, and consumers need independent enforcement mechanisms where needed.

## 13. Protecting Data Subject Rights Across Versions

### 13.1. Access Rights and Transparency

When users ask what data is processed, the system cannot return solely records from the latest API. It must account for **data generated by v1/v2 clients, legacy events, analytics systems, caches, and third-party shares** depending on rights scope.

Distinguish source data, derived data, request-handling audits, and copies retained under applicable obligations. Data documentation should trace from **data category** to **system of record**, purpose, consumer, and rights-execution mechanisms.

### 13.2. Deletion and Retention Periods

A valid deletion request can require actions across:

| Data Layer | What to Check |
| --- | --- |
| Operational database | Delete/anonymize processed data per request and applicable basis. |
| v1, v2 read models/caches | Were any copies forgotten after migration? |
| Queues/DLQs/event streams | Can old records replay and recreate deleted data? |
| Data warehouse/analytics | Is data sent under old/new purposes linkable to individuals? |
| Exports/webhooks/partners | Who received it, and do proper notification/deletion workflows exist? |
| Backups | Retention schedules, restore controls, and preventing deleted data from returning. |
| Audit logs | Keep minimal evidence per valid purpose/retention; avoid retaining source profiles. |

**Deleting one record at the source service is not enough** if v1 and v2 created differing copies. An aggregate is likewise not automatically anonymous if groups are tiny or reverse-linkage is possible.

### 13.3. Simple Lineage Model

~~~mermaid
flowchart LR
    A["Customer profile - source data"] --> B["Support API v1/v2"]
    A --> C["Support event / webhook"]
    C --> D["Support store"]
    C --> E["Analytics store"]
    E --> F["Derived reports"]
    A --> G["Backups"]
    H["Data subject rights request"] --> A
    H --> D
    H --> E
    H --> G
~~~

This diagram is conceptual: in practice, record an inventory of each endpoint, data category, purpose, and destination, while explaining how rights are executed under applicable regulations.

## 14. Auditing and Monitoring Operations During API Changes

To verify whether old and new versions operate within proper purposes, log just enough traceability metadata:

~~~json
{
  "event_type": "api.personal_data.access",
  "event_id": "evt_5b2",
  "timestamp": "2026-11-30T03:30:00Z",
  "actor_ref": "service_support_2",
  "tenant_ref": "tenant_08",
  "api_contract_version": "v2",
  "purpose_code": "CUSTOMER_SUPPORT",
  "purpose_policy_version": 4,
  "action": "support_ticket.summary.read",
  "resource_ref": "ticket_843",
  "decision": "ALLOW",
  "outcome": "COMPLETED",
  "request_ref": "req_8412"
}
~~~

This is illustrative metadata; resource and actor IDs can still be personal data if linkable. Assess necessity and retention. **Never write raw profiles, access tokens, form contents, plaintext contacts, or secrets into audit/logs/tracing**.

### 14.1. Metrics to Monitor

- Request counts by `api_contract_version`, client, and permitted purpose.
- `DENY` rates and purpose-policy failures by client/tenant.
- Anomalous spikes in returned or exported data/attributes after upgrades.
- New consumers, routes, webhooks, or unapproved destinations.
- v1 access counts after deprecation/sunset milestones and still-active paths.
- Schema errors, unknown fields, payloads showing out-of-allowlist PII patterns.
- Subject rights requests not yet propagated to legacy-version systems.
- Queues/backfills/replays processing old data for new purposes.
- Out-of-process retention or policy changes.

Audit events should capture both **policy decision** and **actual outcome**; the two can diverge. An `ALLOW` decision does not prove the request completed; a completed request does not prove a partner used data within scope.

### 14.2. Logging Notes During Migration

During rollouts, engineering teams often turn on verbose debug logging to diagnose errors. That is precisely when raw v2 requests/responses risk leaking into logs. Standardize logs upfront, mask or strip sensitive fields, restrict viewer permissions, and enforce log retention even in canary/staging.

## 15. Testing Contracts, Authorization, and Purpose Changes

A release passes when **the API works** and **unauthorized access does not expand**. The test matrix must cover actor, tenant, client, API version, purpose, policy version, and relevant preference states.

| Scenario | Expected Result |
| --- | --- |
| v1 client calls v1 endpoint | Returns exact old schema and permitted fields; no new fields leak. |
| v1 client calls v2 without authorization | Denied per policy; never auto-upgrades scopes or purposes. |
| v2 client authenticated but wrong tenant | Denied and appropriate audit metadata recorded. |
| Client authorized for CUSTOMER_SUPPORT calls for analytics | Cannot read data outside granted purpose. |
| User declined analytics purpose where applicable | No analytics events emitted within declined scope. |
| Free-form purpose code passed by client | Server ignores/rejects value unless validated against policy/workflow. |
| Sensitive field added to database model | API responses, events, and logs do not auto-expose that field. |
| Queue replays old events | Does not auto-process for a new purpose unless applicable conditions hold. |
| Client caches wrong version or tenant | Never serves data of another version/tenant/actor. |
| Data deletion after migration | Verify copies across v1, v2, read models, queues, analytics, and partners. |
| API v1 retired | Access path truly stopped with no uncontrolled side paths remaining. |

### 15.1. Contract Tests and Schema Diffs

Combine:

- **OpenAPI/JSON Schema diff:** detect new fields or types, requirement changes, and errors.
- **Consumer-driven contract tests:** check interactions of critical clients.
- **Data-flow review:** determine which services/partners receive new fields and whether purpose changes.
- **Privacy negative tests:** verify payloads hold no out-of-allowlist data across all layers.
- **Authorization tests:** test IDOR/BOLA, cross-tenant access, privilege escalation, and purpose permissions.
- **End-to-end rights tests:** trace access/deletion requests across services and copies.
- **Runtime payload inspection:** inspect live gateways, traces, event buses, destinations, and caches.

You do not need to test infinite combinations; pick cases covering high risk, boundaries, and policy changes with major potential impact.

### 15.2. Highest-Risk Test Template

~~~text
Given: client is permitted only purpose CUSTOMER_SUPPORT
And:   record contains sensitive internal_health_note field
When:  calling GET /api/v2/support-tickets/{id}/summary
Then:  returns only fields in the allowlist
And:   no internal_health_note appears in responses, logs, traces, or events
And:   cross-tenant requests are denied
And:   purpose_policy_version is recorded in audit metadata
~~~

This test directly targets the risk of **adding data to a model and accidentally exposing it via responses and auxiliary systems**, very common when microservices share DTOs or auto-serialize entities.

## 16. Decision Workflow Before Merge or Rollout

Decision flow template:

~~~mermaid
flowchart TD
    A["Proposed API / event change"] --> B{"Changes fields, consumers, behavior, retention, or data flow?"}
    B -->|"No"| C["Contract tests and technical review"]
    B -->|"Yes"| D["Produce data-flow diff and classify data"]
    D --> E{"New purpose or expanded processing scope?"}
    E -->|"Yes"| F["Privacy review: purpose, processing basis, notice, rights, sharing, DPIA if needed"]
    E -->|"No"| G["Confirm minimization, permissions, and lifecycle"]
    F --> G
    G --> H{"Controls and evidence ready?"}
    H -->|"Not yet"| I["Revise design or defer enabling new flow"]
    H -->|"Ready"| C
    C --> J["Canary + live payload/destination check"]
    J --> K["Rollout and monitor"]
~~~

The goal is ensuring every change has **an accountable decision-maker**. Engineering identifies data flows; product confirms necessity; security designs controls; privacy/legal evaluates processing conditions; data governance confirms retention and rights execution.

### 16.1. When Is a Privacy Impact Assessment Needed?

Impact assessments may be needed when processing falls under regulated triggers or when a change significantly raises risk—such as sensitive data, joining multiple sources, large scale, profiling individual behavior, or broad transfers. Specific criteria and obligations depend on applicable rules, never inferred merely from bumping an API major version.

Assessment records should document purpose, necessity/proportionality, data categories, recipients, copies, privacy risks, mitigations, and residual risks; results feed back into design docs and runtime enforcement rules.

## 17. Common Mistakes and Fixes

| Mistake | Why Harmful | Fix |
| --- | --- | --- |
| Treating version bump as sufficient to validate a new purpose | Versioning changes only the technical contract. | Separately review purpose, processing conditions, transparency, and rights. |
| Adding fields because "backward compatible" | Legacy clients may still receive unneeded data. | Purpose-scoped projections, allowlists, negative tests. |
| Defaulting to "latest" version | Clients missing a header receive richer schemas. | Require explicit versions, safe fallback or reject. |
| Letting clients self-assert unverified purposes | Callers can spoof purpose to read data. | Bind purpose to identity, workflow, and server policy. |
| Granting only broad OAuth scopes | Scopes do not prove per-record permissions or purpose. | Authorize by actor, action, tenant, resource, purpose. |
| Changing event schema without checking subscribers | Legacy recipients receive new sensitive fields. | Inventory consumers, projections, and purpose gates. |
| Cleaning only source DB when sunsetting v1 | Data lingers in caches, DLQs, warehouses, or partners. | Data lineage, retention, cross-system deletion/reconciliation. |
| Auto-backfilling old data for analytics v2 | Historical data may lack conditions for the new purpose. | Specifically assess historical data and processing conditions. |
| Enabling full-payload debug logs in canary | Leaks PII into logging/tracing. | Minimal logging schemas, masking, access isolation, and TTLs. |
| Rolling back code only | Already-emitted data does not return on its own. | Block consumers, handle copies, check permissions, track remediation. |
| Forgetting to delete data in retired services | Fails to fulfill data subject rights. | Inventory data stores, migration ownership, end-to-end delete tests. |
| Equating contract version with `purpose_policy_version` | Loses decision history and access rationale. | Version both concepts and audit metadata separately. |

## 18. Pre-Release Checklist

- [ ] Identified change owner, clients, consumers, and new API contract.
- [ ] Produced schema diff listing data fields, personal data categories, and sensitivity levels.
- [ ] Identified current/new purpose; reviewed purpose or data-flow changes where needed.
- [ ] Assessed processing basis/conditions, transparency notices, and user choices where applicable.
- [ ] API gateway and services enforce authorization by actor, tenant, resource, purpose, and action.
- [ ] Responses/events/webhooks carry only fields needed for purpose and authorized clients; no full-entity serialization.
- [ ] Versioning, cache keys, fallbacks, and deprecated/sunset/retired mechanisms are documented.
- [ ] All consumers, queues, DLQs, caches, backups, logs, warehouses, partners, and exports are inventoried.
- [ ] Policy version, registry, and required approval evidence exist; versioning never grants implicit rights.
- [ ] Explicitly decided whether historical data may be processed for new purposes; no default backfill.
- [ ] Retention, access/rectify/delete requests, and cross-service propagation are designed.
- [ ] Contract tests, extra-field negative tests, cross-tenant, purpose gate, and end-to-end rights tests pass.
- [ ] Rollout observability, minimal audit metadata, halt mechanisms, and rollback procedures for propagated data exist.
- [ ] Privacy impact assessment considered and notices/workflows updated where applicable.

## 19. Self-Check Questions and Exercises

**Question 1.** A team adds `birth_date` to the v1 response as an optional field and claims no review is needed because it is a backward-compatible change. What steps does this claim miss?

*Hint:* check purpose, receiving clients, projections, logs/caches, and access rules.

**Question 2.** Why is a client with scope `customer.read` still not implicitly allowed to use customer data for advertising?

*Hint:* distinguish technical API permissions from purpose, processing conditions, and per-resource authorization.

**Question 3.** A service receives a v2 event with `email` added even though the service's code ignores that field. Can we conclude no additional data sharing occurred?

*Hint:* data travels through the message broker, queues, DLQs, logs, and copies.

**Question 4.** Once v1 is retired yet raw events created by v1 remain in the data warehouse, what must deletion or personal data access workflows do?

*Hint:* data lineage, tenant, purpose, rights, retention, and destination systems.

### Applied Exercise: Designing API v2 With a New Purpose

A consultation booking system has API v1 for creating appointments and reminders. Product wants to build v2 to analyze cancellation reasons and predict return visits. The initial proposal sends full consultation notes, booking times, user names, phone numbers, and interaction history to `analytics-service`.

Perform the following:

1. Draw current and proposed data flows, covering APIs, databases, message broker, analytics store, logs, and partners if any.
2. Classify each data field, define measurement questions, and pick minimal fields for the new purpose.
3. Write a diff table between API v1 and v2, distinguishing technical contract changes from purpose changes.
4. Propose a dedicated purpose policy for analytics and technical conditions before the service may process data.
5. Specify how historical data, retention, data subject rights, and impact assessment triggers are handled.
6. Design at least six test cases: legacy client, cross-tenant, unauthorized purpose, sensitive fields, message replay, and deletion request.
7. Build a canary, migration, v1 sunset, and rollback plan if misrouted data to the new consumer is discovered.

**Exercise evaluation criteria:** the solution explains **why data must be processed**, stores/sends only necessary data, assigns accurate responsibilities across services, avoids implicit permission expansion across API versions, and provides ways to verify real deployment behavior.

## 20. Conclusion

**API versioning** governs the evolution of technical contracts; **purpose-change governance** governs personal data processing conditions in every business flow. Both practices must work closely together yet cannot replace each other.

A microservices architecture respecting Privacy by Design must clearly define why data is collected, which clients receive which fields, which purposes are permitted at each stage, how long data is shared/retained, and how data subject rights are executed across upgrades. Done right, new API releases proceed under control without silently creating out-of-scope processing purposes or excessive data exposure.
