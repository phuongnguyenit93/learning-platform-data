# Data Minimization in Integrations: Sharing Only What Is Needed for an Authorized Purpose

## 1. Integrations Move Data Across Trust Boundaries

A SaaS system routinely connects to CRMs, payment gateways, email delivery platforms, analytics systems, logistics partners, accounting apps, or internal services. Integrations automate workflows, yet each connection also creates a **path where data leaves the component controlling it**.

Suppose a sales service must send an "order delivered" notice through an email provider. A quick implementation sends the entire `Order` object:

~~~json
{
  "order_id": "ord-A17",
  "tenant_id": "tenant-A",
  "customer_id": "cus-831",
  "customer_name": "Lan",
  "email": "example@example.test",
  "phone": "000-000-000",
  "shipping_address": "Example address",
  "payment_token": "DO_NOT_SEND",
  "internal_risk_score": 0.84,
  "discount_strategy": "private-campaign-2026",
  "agent_notes": "Internal only",
  "order_status": "DELIVERED"
}
~~~

The email provider may need only **recipient address, display order ID, and notification content**. The rest increases what a third party sees, retains, logs, or accidentally leaks in an incident.

**Data minimization in integrations** means designing every exchange so it **collects, retrieves, transforms, transmits, stores, and retains only the dataset genuinely needed for a specific purpose, for the appropriate duration and permission scope**.

This content belongs to the **Minimized sharing** chapter of **Secure Design Principles**. It connects to:

- **Least privilege:** integration identities read/write only data types and resources needed for the job.
- **Secure defaults:** a new field added to an internal model **never appears automatically** in partner payloads.
- **Defense in depth:** source authorization checks, DTO allowlists, transport limits, IAM, audits, retention, and output tests.
- **Fail securely:** when partner, tenant, consent/processing basis, or policy purpose binding cannot be verified, never fall back to broader data export.
- **Trust boundaries:** treat third-party APIs, message buses, data warehouses, and support tools as distinct trust domains.
- **Attack surface reduction:** minimize unneeded integrations, endpoints, fields, credentials, callbacks, and stored copies.

**Learning objectives:** learners will be able to identify what data an integration genuinely needs, design contracts bounded by purpose/tenant/action, build pre-send data transformation architectures, control webhook–API–ETL–analytics risks, and design data-leakage tests **before deployment**.

## 2. Data Minimization Is Not Merely "Dropping a Few Fields"

A design might send only three fields, yet if sent to **the wrong partner, wrong tenant, wrong time, or kept too long**, it still violates minimization and security goals.

Analyze across these dimensions:

| Minimization dimension | Design question | Example |
|---|---|---|
| **Purpose** | Why does the recipient need this data? | Sending delivery confirmation, not credit scoring |
| **Attributes** | Which fields are minimally sufficient? | Email, order code, and status code |
| **Granularity** | Are exact values needed, or groups/aggregates? | Age bracket instead of date of birth |
| **Record set** | Which entities are needed? | Only delivered orders in the enabled tenant |
| **Subject / tenant** | Who has authority to trigger sharing? | Tenant A enabled the integration for that exact account |
| **Recipient** | Which service/account/region is authorized to receive? | Exact configured and verified partner account |
| **Timing / frequency** | When to send; is continuous sync needed? | Event on order completion instead of every-minute full sync |
| **Retention** | How long must copies be kept? | Contracted TTLs in retry queues, logs, and storage |
| **Accessibility** | Who at sender or receiver can view the data? | API key permitted only to call notification-send |
| **Lifecycle** | When integration is revoked, how are data and access handled? | Stop events, revoke tokens, handle data per retention contract |

**Not collecting or not sending data is a security choice**, provided business needs are still met. Shrinking payloads is only one part of the process.

### 2.1. "Need-to-Know" vs. "Nice-to-Have"

Ask: if field X is removed, **can the integration still complete its exact approved action**?

- If **yes**, field X is probably unnecessary.
- If **no**, document X's role in the outcome, permissions, and granularity.
- If **unknown**, verify requirements before permitting default transmission.

Never let "we might use it for a future feature" justify shipping full dossiers today.

### 2.2. Data Minimization Does Not Mean Breaking Functionality

A shipping carrier may genuinely need recipient name, phone number, and street address; sending only an order ID prevents delivery. Minimized sharing demands **enough for the authorized purpose**, not the lowest field count at all costs.

What must be proven is **no excess data beyond required purpose, precision, and retention**, alongside controls protecting the necessary flow.

## 3. Identifying Trust Boundaries and Integration Data Flows

A single product request can carry data copies far beyond the initial API call:

~~~mermaid
flowchart LR
    U["Tenant user"] --> API["SaaS API / domain"]
    API --> DB[("Tenant data store")]
    API --> POLICY["Identity + policy + integration config"]
    DB --> MAP["Purpose-specific mapper"]
    POLICY --> MAP
    MAP --> OUT["Outbound connector"]
    OUT --> EXT["External partner API"]
    MAP --> QUEUE[("Retry queue")]
    QUEUE --> OUT
    OUT --> LOG["Telemetry / audit"]
    EXT --> CB["Webhook callback"]
    CB --> API
    OUT --> WH[("Optional data warehouse")]
~~~

**Note:** this diagram contains many **boundaries**, and some branches may not need to exist. If an integration only sends status alerts, payloads need not enter a data warehouse. If a retry queue stores payloads, that queue is a **data copy with its own lifecycle, read access, and retention**.

### 3.1. Boundaries That Must Be Evaluated

| Boundary | Potentially untrusted info | What to verify |
|---|---|---|
| User → API | Tenant ID, linked account, export request | Identity, membership, share rights, and purpose |
| API → domain/data | Resource ID, status, and classification | Ownership, field-level policy, data scope |
| Domain → mapper | Entity with more fields than contract | Mapper allowlist, never auto-serialize raw entities |
| Mapper → connector | Partner ID, destination URL, token | Recipient, audience, auth, egress, and payload |
| Connector → partner | Payload leaving internal control domain | TLS channel, valid account, contract, and retention |
| Connector → queue | Retry metadata/body | TTL, encryption/access, idempotency, and redaction |
| Connector → logs/traces | Request headers/bodies, SDK errors | Never log raw secrets or unneeded PII |
| Partner → webhook | Event, signature, resource ID | Source verification, replay protection, tenant mapping, schema |
| API → analytics | Raw or transformed data | Purpose, minimal data, dashboard scope, and retention |
| Operator → integration admin | Endpoint config, tokens, scopes | IAM, approval where needed, change auditing |

**An HTTPS connection does not guarantee data minimization.** TLS protects the channel when configured properly, yet never decides **which fields to transmit or whom to send them to**.

### 3.2. Mapping Data Before Writing a Connector

A **data-flow inventory** should answer:

~~~text
Source      : Order service / tenant A
Trigger     : Order transitions to DELIVERED
Purpose     : Send delivery notification
Recipient   : Tenant A's email provider account
Data fields : recipient_email, display_order_id, delivery_status
Transform   : Strip payment/notes/phone/address, normalize status
Authority   : Tenant A enabled integration + workflow allows notifications
Retention   : Matches provider contract; internal queues/logs per policy
Revocation  : Disable connector, revoke credentials, stop future events
Owner       : Notification service + data owner
Test        : No internal fields in payload, queue, logs, or DLQ
~~~

This is an **illustrative design template**, not a default policy or legal standard. Actual retention and authority must match real **product, contract, and data-classification rules**.

## 4. Classifying Data Before Sending to Integrations

You cannot decide whether fields are necessary without knowing **what they are and how sensitive they are**.

| Category | Examples | Considerations |
|---|---|---|
| **Public** | Published docs, public service status | Verify content is truly public; never mix tenants |
| **Business internal** | Cost basis, discount strategies, ops notes | Never share unless within purpose/contract |
| **Customer personal data** | Names, emails, phones, addresses | Purpose, minimal fields, recipient, retention |
| **Sensitive business data** | Detailed revenue, contracts, invoices | Export permissions, tenant scope, DPA where applicable |
| **Credentials / secrets** | Access tokens, API keys, session cookies, signing keys | Never put in business payloads/logs; handle via secret manager |
| **Security metadata** | Risk scores, fraud signals, permission flags | Share only if purpose genuinely requires and permits |
| **Derived / aggregate** | Customer totals, grouped stats | Assess inference risk and group size |
| **Identifiers** | User IDs, tenant IDs, order IDs, external IDs | Can link/de-anonymize people; not automatically harmless |
| **Operational telemetry** | Trace IDs, latency, error codes | Avoid embedding payloads, tokens, or unneeded identifying IDs |

### 4.1. A Low-Sensitivity DB Field Can Become Sensitive When Shared

For example, `customer_id` alone lacks a name, yet a partner already holding a `customer_id → email` table can join them to **identify individuals** or link profiles across systems. **Minimization must consider the receiver's context** and linkage potential.

### 4.2. Field-Level Classification Must Update on Schema Changes

If the `Customer` entity gains `fraud_risk_score` while a connector runs `serialize(customer)`, the new field leaks outward automatically. An **allowlist projection** ensures new fields are **not emitted by default**, matching secure defaults.

Inspect more than top-level models: nested objects, metadata maps, custom attributes, and attached files can all hold out-of-purpose data.

## 5. From "Serialize Entity" to "Purpose-Specific Projection"

### 5.1. Anti-Pattern: Sending Internal Entities

~~~python
# DESIGN-UNSAFE: illustrates how excess data leaks.
def notify_delivery_bad(order, provider):
    payload = order.to_dict()  # Can include every field, even newly added ones.
    provider.send_event("order.delivered", payload)
~~~

This looks short and maintainable, yet **DB/domain schemas become an uncontrolled partner contract**. A developer adding a column inadvertently widens shared data.

### 5.2. Use-Case Allowlist Mapping Pattern

~~~python
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class DeliveryNoticeV1:
    recipient_email: str
    display_order_id: str
    delivery_status: str

def build_delivery_notice(order, recipient):
    if order.status != "DELIVERED":
        raise ValueError("not a delivery event")

    return DeliveryNoticeV1(
        recipient_email=recipient.verified_notification_email,
        display_order_id=order.public_display_id,
        delivery_status="delivered",
    )

def send_delivery_notice(order, recipient, connector):
    payload = build_delivery_notice(order, recipient)
    connector.send("delivery.notice.v1", asdict(payload))
~~~

**This is illustrative code, not production-ready.** Sending also requires verifying workflow permissions, tenant → provider account mapping, notification consent/preferences where business policy demands, idempotency, error handling, credential management, and audits. Never pluck an arbitrary `recipient_email` from a request and assume it is authorized.

### 5.3. Building Schema Contracts by Purpose Instead of DB Tables

~~~yaml
integration: delivery-notification
schema_version: 1
purpose: notify_delivery_status
trigger: order.delivered
allowed_fields:
  - recipient_email
  - display_order_id
  - delivery_status
forbidden_examples:
  - payment_token
  - internal_risk_score
  - agent_notes
  - customer_date_of_birth
recipient_scope: configured_provider_account_for_authorized_tenant
~~~

This is a **contract specification example**, not self-enforcing IAM config. Contracts must be enforced by code, reviews, and tests; a YAML file listing `forbidden_examples` cannot stop a generic serializer by itself.

### 5.4. Why Field Allowlists Help During Upgrades

| Change event | Sending raw entities | Sending DTO projections |
|---|---|---|
| DB adds `internal_note` | May be exported automatically | Omitted until DTO explicitly changes |
| Internal column renamed | Can break partner contract | Mapper absorbs internal changes |
| One tenant has stricter data policy | Hard to filter when exporting full entities | Mapper/policy selects fields by scope |
| Provider requests a new field | Tempting to open too many fields "for convenience" | Explicit review for one purposeful contract change |
| Need no-PII leakage tests | Must traverse whole object graph | Clear key sets and nested schemas to test |

## 6. Bounding Data by Tenant, Principal, and Resource

**Data minimization does not replace authorization.** A three-field payload still causes a major leak if populated from another tenant's resource.

### 6.1. Inputs Easily Mistaken for Authority

| Input | Only tells you | Does not prove |
|---|---|---|
| `tenant_id` in HTTP body | Which tenant caller mentioned | Caller has authority to share that tenant's data |
| `integration_id` in URL | Requested connector config | Connector belongs to caller's tenant |
| `customer_id` in event | ID sent to consumer | Resource exists within allowed scope |
| `external_account_id` | Specified partner account | Account is a valid authorized recipient |
| `X-User` in request | Header value | Caller actually is that user |
| Unexpired token | Verified claims per issuer/audience | Permission to export all fields/resources |

Tenant A might connect to the same CRM vendor as tenant B, using **two independent accounts/credentials**. If the mapper picks the wrong account, A's minimized payload still goes to B.

### 6.2. Authorize Before Sharing Flow

~~~mermaid
flowchart TD
    R["Integration trigger / request"] --> A["Authenticate caller or job producer"]
    A --> T["Verify tenant, integration owner, and purpose"]
    T --> P{"Does policy permit export action/resource?"}
    P -- "No / unverifiable" --> D["DENY, send no payload"]
    P -- "Yes" --> Q["Query data scoped to tenant/resource"]
    Q --> M["Map purpose-specific DTO, field allowlist"]
    M --> V["Validate recipient, schema, and classification"]
    V --> O["Send via authorized connector/account"]
    O --> AUD["Audit, retention, and retry handling"]
~~~

**Important:** reading metadata may be needed to evaluate permissions, yet full data retrieval and outbound serialization must happen only after proper filtering. Permissions can change between check and send; for sensitive data, design freshness, revisions, and send-time checks.

### 6.3. Pseudocode for Multi-Tenant Outbound Integration

~~~python
def export_contact_to_crm(request, contact_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    selected_tenant = request.route_params["tenant_id"]
    try:
        integration = integration_store.get_by_tenant_and_purpose(
            tenant_id=selected_tenant,
            purpose="crm_contact_sync",
        )
        if integration is None or not integration.is_active:
            return response(404)

        contact = repository.get_contact_scoped(
            tenant_id=selected_tenant,
            contact_id=contact_id,
        )
        if contact is None:
            return response(404)
        if not policy.can(actor, "contact:export_to_crm", contact, integration):
            return response(403)

        projection = CrmContactV1(
            external_ref=contact.integration_reference,
            display_name=contact.name,
            business_email=contact.allowed_business_email,
        )
        connector = connector_registry.for_verified_account(integration)
        connector.enqueue_outbound(
            schema="crm.contact.v1",
            tenant_id=contact.tenant_id,
            integration_id=integration.id,
            resource_id=contact.id,
            resource_version=contact.version,
            payload=projection,
        )
    except PolicyUnavailable:
        return response(503)

    return response(202)
~~~

**Pedagogical pseudocode.** `allowed_business_email` must be computed per policy, not merely named that way. Job creation and intent persistence need consistency; workers must verify integration/account and point-in-time permissions, block replays, keep queue data minimal, and manage failures/copies.

### 6.4. Valid Cross-Tenant Sharing

An organization may intentionally share data with another organization's accountant. This is not an "authz exemption," but an **explicitly scoped grant**:

- Who granted permission, under which action and owner?
- Which specific principal, tenant, or app is the recipient?
- Which resources/fields, and for what purpose?
- Are expiry, revocation, downstream sharing limits, and auditing defined?
- Is the integration allowed to persist copies or forward onward?

An `invoice:read` grant does not imply `invoice:export_all`; permission to view an invoice in-app does not automatically permit sending full copies to arbitrary webhook URLs.

## 7. Outbound APIs: Grant Minimal Scopes and Send Only Needed Payloads

A connector shares reach not just via JSON. Its **credentials** and **network permissions** also shape data exposure on both ends.

### 7.1. Restricting Tokens and API Call Privileges

Never use an API key permitted to "read all contacts, delete all accounts, edit billing" just to send a notification. When a provider offers granular scopes/roles, pick **the narrowest scope that suffices for the feature**.

| Integration task | Purpose-needed permissions | Permissions to avoid unless required |
|---|---|---|
| Send email notifications | Send email as configured sender/tenant | Read full contact DB or administer provider account |
| Sync contacts to CRM | Create/update contacts in selected account | Delete CRM or export all account data |
| Read payment status | Read relevant payment events/statuses | Refunds or payment admin if unused |
| Read inventory | Read inventory API within scope | Create purchase orders or edit prices |
| Send analytics events | Ingest events under granted schema | Query raw customer datasets or administer workspace |

Least-privilege scopes do not replace **field minimization**: a token scoped to `contacts:write` can still send excessive PII if the payload dumps raw entities.

### 7.2. Never Let Clients Pick Arbitrary Destinations

Dangerous example:

~~~python
# UNSAFE: caller specifies outbound data endpoint.
def send_customer_bad(request, customer):
    http.post(request.json["destination_url"], json=customer.to_dict())
~~~

If callers can pick internal URLs, localhost, or a competitor's domain, risks include **SSRF**, internal network probing, and data **exfiltration**. Use a **controlled integration destination registry**, authorize config edits, apply DNS/redirect/IP policies per threat model, and enforce real egress restrictions.

**Validating URLs with a regex or hostname prefix is insufficient**, especially with redirects, DNS rebinding, IPv6, IDNs, or proxies. When custom webhook URLs are a product feature, enforce anti-SSRF rules and tenant-authorized endpoint registration.

### 7.3. Protecting Integration Secrets

Manage credentials via a secret manager or equivalent protection, issued to exact workloads/connectors with rotation/revocation, and keep them out of:

- Business JSON payloads.
- Exceptions, tracing, debug logs, or metric labels.
- Export files or support tickets.
- URL query strings when safer mechanisms exist.
- Queue messages or DLQs readable by multiple consumers.

**Never attach a global admin token to every connector** just for setup ease. When a tenant disables an integration or revokes credentials, never reuse stale cached credentials indefinitely.

## 8. Webhooks: Minimization Applies to Both Outbound and Inbound

Webhooks can be **outbound** from SaaS to partners or **inbound** from partners into SaaS. Each direction has distinct trust boundaries.

### 8.1. Outbound Webhooks: Avoid "Full-Object Events"

For an `order.delivered` event, a payload might be:

~~~json
{
  "event_id": "evt-A004",
  "event_type": "order.delivered.v1",
  "tenant_ref": "tenant-A-alias-for-this-connector",
  "order_ref": "ord-display-17",
  "delivered_at": "2026-12-03T03:00:00Z"
}
~~~

These fields are **examples only**. `tenant_ref` may be unnecessary if each webhook endpoint already maps to one account/tenant; IDs and timestamps also need purpose review. If partners need details, use a **scoped pull API with separate tokens/scopes** instead of stuffing full objects into push events.

### 8.2. Event Notifications vs. Full Data Pushes

| Pattern | Benefit | Considerations |
|---|---|---|
| Full object push | Receiver avoids follow-up calls | Leaks excess fields; payloads/copies persist across sinks |
| Minimal event envelope | Minimizes pushed webhook data | Receiver may need an authorized pull API |
| Reference + scoped fetch | Fresh data fetched under explicit authz/TTL | Adds latency, authn/authz, reference lifecycle |
| Aggregated / batched events | Fewer requests | Larger blast radius; logs/retries span multiple users |

**References are not inherently harmless:** an ID can still permit lookups or user identification, and capability links require limits. Avoid putting long-lived direct download URLs into widely routed events unless needed.

### 8.3. Inbound Webhooks: Never Treat Signed Data as Global Authority

A valid signature proves the payload came from a party holding the shared secret; it does not prove the partner is allowed to **modify arbitrary tenants or resources**.

Recommended inbound flow:

1. Resolve provider account/credential and tenant mapping from verified server config.
2. Verify signature over **raw request bytes** per provider scheme, enforcing size limits and replay/timestamp windows.
3. Parse supported schema versions; reject invalid types/fields.
4. Cross-check event/resource against integration ownership and authoritative source state.
5. Apply only permitted business actions to the exact resource.
6. Enforce idempotency by event/intent to avoid duplicate side effects on retries.
7. Keep audits minimal; avoid logging sensitive raw payloads.

### 8.4. Replay and DLQ-Stored Payloads

Webhooks/events may be replayed after tenant changes, integration revocation, or data deletion. On replay, never assume "once valid" means currently authorized; choose explicit snapshot vs. reauthorization contracts. DLQs are also copies needing **TTLs, access controls, redaction, and handling procedures**.

## 9. Event Buses and Async Workers: Minimal Messages, Clear Authority

In event-driven architectures, an event can have many consumers. If producers put **entire entities** on the event bus, every subscribed consumer receives sensitive data it does not need.

### 9.1. Event Envelope and Business Data

~~~text
Event envelope:
  event_id
  event_type/version
  source/service identity (authenticated by broker/producer)
  resource_ref
  appropriate tenant scope
  occurred_at
  secret-free correlation_id

Purpose-specific body:
  only the fields consumers need for this event.
~~~

Not every event needs all metadata above. `correlation_id` or `tenant_id` can be sensitive in some contexts; check contracts and recipients.

### 9.2. Internal Events vs. Partner-Facing Events

Avoid reusing an internal `CustomerUpdatedInternal` event carrying operational details as an outbound `customer.updated` webhook. Prefer a **public integration event mapper** reading needed info and emitting a distinct, reviewed, versioned schema.

| Internal | Outbound to partner |
|---|---|
| May hold entity revisions, internal actor IDs, risk flags | Only purpose- and contract-approved fields |
| Consumers are IAM-bounded internal services | Consumers sit in an external trust domain |
| Serves multiple internal workflows | Must not expose unnecessary implementation details |
| Schema evolves alongside domain code | Versioned/compatible schema contract for partners |

### 9.3. Queue Payloads vs. Job References Only

Some jobs need payload snapshots to avoid fetching changed data; others need only `job_id` to fetch scoped data when processed. Trade-offs:

- **Payload snapshot:** accurate at creation time, yet persists PII copies across broker/DLQ/backups.
- **Job reference:** cuts PII in queues and enables execution-time reauthorization, yet adds job-store read dependencies and consistency handling.
- **Encrypted payload:** protects against unauthorized storage reads yet does not eliminate excess fields; decrypting consumers still see everything.

Decide based on purpose, freshness, atomicity, and trusted sources. No single pattern fits every event.

### 9.4. Restricting Subscriptions and Broker Read Access

Minimization also covers **who can receive events**. Even with minimal fields, unrelated consumers should not hold subscribe permissions unnecessarily. Partition topics, IAM, consumer groups, environments, and tenants/sensitivity where suitable; monitor copy counts and broker retention.

## 10. Data Warehouses, Analytics, and ETL: Sharing Derived Data

Analytics is often treated as "backstage," yet it is an integration crossing trust boundaries. Warehouses or BI tools hold detailed copies, combine tenants, and open query paths unlike the primary application.

### 10.1. Questions Before Exporting Analytics Data

- Is the goal counting traffic, diagnosing errors, or analyzing revenue?
- Is a **stable user ID** needed, or only event counts?
- Is **full text content** needed, or only action category and duration?
- Are individual transactions needed, or daily/tenant aggregates?
- Is cross-device or cross-product linkage required?
- Who can query the warehouse and export results?
- How soon after analysis can granularity be reduced or data deleted?

### 10.2. Less-Data Telemetry Example

Anti-pattern:

~~~json
{
  "event": "search",
  "user_email": "example@example.test",
  "query_text": "private medical details",
  "request_headers": {"Authorization": "DO_NOT_LOG"},
  "full_result": [{"customer_record": "DO_NOT_EXPORT"}]
}
~~~

Replace with an event scoped to performance measurement:

~~~json
{
  "event_type": "search.completed.v1",
  "service": "search-api",
  "duration_ms": 83,
  "result_bucket": "1-10",
  "query_category": "general"
}
~~~

**This example does not mean every analytics flow must omit tenant/user IDs.** Quota measurement or fraud detection may require identifiers; document purpose, permissions, and retention explicitly. Pick the lowest granularity sufficient to answer the question.

### 10.3. Aggregates Can Still Disclose Information

A dashboard reporting "1 high-risk user" in a tiny tenant reveals personal facts without showing a name. Aggregates are also vulnerable to **differencing queries**, small groups, or joining external datasets.

Controls to consider per purpose and threat model:

- Restrict queries by tenant, group, and permissions.
- Suppress groups below minimum size thresholds where needed.
- Round, bucket, or coarsen granularity.
- Block or audit queries capable of personal inference.
- Apply appropriate privacy-preserving techniques for statistical research; never label data "anonymous" solely because names were removed.

### 10.4. ETL Does Not Automatically Have Full Export Rights

ETL/backfill jobs often run on schedules with broad credentials. Restrict **sources, tables, columns, tenants, regions, destinations, and windows**. An analytics pipeline does not need password hashes or refresh tokens even when source tables contain them.

Track **materialized views, staging tables, export files, checkpoints, and backups** created during ETL; they also need permissions and retention.

## 11. Pseudonymization, Anonymization, Masking, and Encryption

These are distinct controls; never use terms interchangeably to claim data is no longer sensitive.

| Control | Goal | Limitation |
|---|---|---|
| **Field omission** | Stop sending unneeded fields | Usually the most direct, effective minimization step |
| **Masking / truncation** | Expose only partial data like last 4 digits | Can still identify or allow inference |
| **Tokenization** | Replace values with tokens/references | Holders of vault/mapping can still link or recover |
| **Pseudonymization** | Reduce direct identity linkage | Often re-identifiable using keys, mappings, or auxiliary data |
| **Aggregation** | Share statistics instead of records | Small groups/differencing can still leak |
| **Anonymization** | Render individuals unidentifiable under relevant criteria | Hard to prove; must assess linkable sources and context |
| **Encryption** | Protect data from parties lacking keys | Authorized decryptors still see plaintext |
| **Hashing** | Produce one-way digests in defined models | Small domains (emails/phones) are guessable/linkable; stable hashes act as tracking IDs |

### 11.1. Hashing Emails Does Not Make Them Anonymous by Default

If a partner receives `SHA256(email)` and holds candidate email lists, it can hash and match them. Stable hashes also link events for the same person across time. **Hashing alone does not prove anonymization**, especially over predictable identifiers.

When scoped linkage is needed, consider keyed pseudonyms with **key separation, rotation, and bounded purpose**, while still governing keys, access, and retention.

### 11.2. Encryption Does Not Fix Sending the Wrong Fields

If a provider only needs an email to send a notice, sending the entire customer dossier over TLS protects the payload **only in transit**, without turning excess fields into needed ones. Trim fields first, then protect channels and storage.

### 11.3. Choosing by Purpose

~~~text
If the purpose only needs to know "did a transaction occur?"
  -> consider status/counter.

If the purpose needs to know "which transaction?"
  -> consider a scoped reference, not the whole record.

If the purpose needs to contact a recipient?
  -> only valid contact fields, no extra profile history.

If the purpose needs trend analysis?
  -> use aggregates and anti-inference protections.

If the purpose needs full record sync?
  -> review every field, export rights, retention, target account, and environment.
~~~

## 12. Lifecycle Minimization: Not Just at Send Time

An integration may transmit only three fields yet spawn **ten copies**: in outboxes, retry queues, DLQs, logs, APM traces, support tools, object storage, backups, provider systems, and warehouses. Govern **copy counts, read access, and lifetimes** throughout.

### 12.1. Focusing on the Full Data Lifecycle

~~~mermaid
flowchart TD
    A["Data source with owner/tenant"] --> B["Select fields by purpose"]
    B --> C["Outbound request / event"]
    C --> D["Provider receives data"]
    C --> E["Retry/outbox/DLQ"]
    C --> F["Logs/traces/metrics"]
    D --> G["Provider storage / subprocessors"]
    E --> H["TTL + replay/quarantine policy"]
    F --> I["Redaction + retention"]
    G --> J["Contracted retention/deletion"]
    H --> K["Expiry / secure disposal"]
    I --> K
    J --> K
~~~

Every branch requires answers: **do we truly need to store this?** If so, **who can read it, for how long, and what proves deletion or expiry?**

### 12.2. Retention Matrix

| Storage point | Priority content | Excess risk | Rules to design |
|---|---|---|---|
| Outbox | Event ID, scope, minimal payload or reference | Expired PII and duplicate accumulation | Delivery/replay-aligned TTL, access control |
| Retry queue | Metadata sufficient for retry, expiry, idempotency | Full bodies lingering during provider outages | Bounded retries/backoff, expiry, encryption if needed |
| Dead-letter queue | Failure reason and reference/quarantine | Failed items holding PII indefinitely | Dedicated read permissions, TTL, triage process |
| App logs | Event ID, status, latency, error code | Logging bodies/headers/credentials | Structured logging, redaction, retention |
| Tracing / APM | Timing, spans, outcome codes | URLs/queries/baggage holding user data | Bounded tags/attributes, sampling, masking |
| Local cache | Data subset required for processing | Stale caches, cross-tenant sharing | Scoped keys, TTL, read/write permissions |
| Export files | Reports scoped to action/tenant | Unexpiring file copies | Object owner, TTL, download authz, lifecycle |
| Backups | Business recovery | Deleted data persisting in snapshots | Retention/restore policies, access controls |
| Provider storage | Externally transferred data | Loss of direct per-copy deletion control | Data processing terms, delete/retention contracts, verification |

Never guarantee "instant deletion from all backups and downstreams" merely by deleting a source record. Establish **practical retention and erasure contracts** matched to technology, agreements, and obligations.

### 12.3. What Disabling an Integration Means

When a tenant disconnects a connector:

1. Stop emitting new events and block unauthorized outbound jobs.
2. Revoke credentials/tokens, webhook secrets, or needed scopes.
3. Handle queued jobs, retries, and DLQs according to contract.
4. Prevent operators from accidentally replaying jobs after disablement.
5. Handle copies already sent to the provider per retention/deletion agreements.
6. Audit who disabled it, which privileges were revoked, and processing state.

**Never simply clear a queue and assume sent data is retracted.** Copies on partner systems follow separate processes outside the originating app's direct technical control.

## 13. Full Sync vs. Event-Driven and Delta Sync

An integration may require an **initial import** at setup; afterward, re-sending the entire database hourly is unnecessary. Reduce sharing via **delta sync** or scoped events.

### 13.1. Comparing Sync Models

| Integration pattern | Exchanged data | Benefits | Risks / trade-offs |
|---|---|---|---|
| Periodic full snapshot | Entire scoped dataset | Simple implementation, easy rebuild when authorized | Transfers large copies, repeats unchanged data |
| Version/cursor delta sync | Changed records | Less data and bandwidth | Cursor, ordering, deletion, and resync complexity |
| Event notifications | Minimal event ID/status | Fewest fields, fast reaction | Consumers must handle retries/replays |
| Scoped pull API | Partner fetches on demand | Access checks live permissions/freshness | More calls; needs rate limits and tokens |
| Aggregate-only export | Purpose-bound summaries | Cuts personal granularity | Unusable if partner needs individual records |
| Federated / query-in-place | Bounded queries instead of bulk copies | Can cut persistent copies | Governance, performance, and query security complexity |

### 13.2. Delta Does Not Automatically Mean Safe

A cursor shared between tenants A and B can leak IDs or records across tenants. Delta responses require:

- Verified tenant scope and field projections.
- Tokens/cursors bound to principal, integration, filters, and version per contract.
- Clear cursor lifetimes and usage rights.
- Delete/tombstone events free of accidental sensitive data.
- Handling permission changes between sync cycles.
- Resyncs never silently falling back to uncontrolled full exports.

### 13.3. Initial Sync Is a High-Sensitivity Operation

Initial sync often carries the **largest blast radius**, exporting full contact lists or transaction histories. Apply scopes, volume estimates, approvals where risk requires, rates/quotas, and audits. Never assume a tenant admin permitted to enable an integration is **automatically authorized to export all sensitive data categories**.

## 14. Purpose Binding: Why Read Permission Does Not Equal Share Permission

An employee may view customer profiles inside the app without having permission to export the customer list to a marketing partner. This separates:

- `customer:read` for internal screens.
- `customer:export_to_crm` for sales syncing.
- `customer:send_to_marketing` for communications.
- `customer:share_with_vendor` per partner and contract.

**External data sharing is a distinct action** in many models. It may require verifying data owner, tenant policy, classification, consent/processing basis, or approvals; those requirements **cannot be inferred from read access alone**.

### 14.1. Purpose-Aware Policy Model

~~~text
ALLOW export_contact_to_crm(actor, contact, integration) if:
  actor and tenant context are authenticated;
  contact belongs to tenant or permitted grant;
  actor holds export-to-crm action;
  integration has matching tenant owner/recipient/account;
  integration is active and scope is approved;
  purpose and field projection have been reviewed;
  applicable preference/consent/contract conditions hold;
  resource/field classification does not forbid transfer.

Fail to verify any mandatory condition -> do not send.
~~~

This is an **illustrative policy**. Do not assume every enterprise or jurisdiction requires identical consent types; legal, contractual, and processing bases must be confirmed by accountable teams in context. Technically, the system must **represent and enforce** the defined rules.

### 14.2. When Do Approvals and Separation of Duties Make Sense?

For sensitive bulk exports, systems may require approval from a data owner or security reviewer. Not every simple webhook needs dual control.

Weigh against:

- Data sensitivity and record volume.
- New recipient vs. vetted provider.
- Cross-region or new-processor transfers.
- Reversibility once data leaves the boundary.
- Caller privileges, resource set, and frequency.

Approvals help only when **rechecked at execution**, bound to scope/version, and immune to spoofing via `approved=true` in payloads.

## 15. Third-Party Risk: Contracts Fail Without Operational Controls

Data minimization shrinks what partners receive, yet does not remove risks of partner compromise, misuse, slow deletion, or subprocessor sprawl.

### 15.1. Questions Before Connecting

| Area | Questions |
|---|---|
| **Purpose** | What does the recipient do with each field? Can it reuse data for other purposes? |
| **Scope** | Sent through which tenant account, for which data subjects, in which region? |
| **Access** | Who at the recipient has access; how broad are API token scopes? |
| **Storage** | Is data persisted in databases, backups, subprocessors, or logs? |
| **Retention** | When is it deleted/coarsened; are deletion requests or processing halts supported per contract? |
| **Incidents** | What are incident contact channels and notification/handling terms? |
| **Security** | Transport, authentication, secret rotation, rate limits, audits, test environments? |
| **Lifecycle** | When connectors disable or tenants leave, how are copies handled? |
| **Change** | When providers add required fields, scopes, or subprocessors, who approves? |

Never rely solely on a vendor's "secure" badge. Assess **fit for purpose and actual transmitted data**; full due diligence often spans legal, privacy, procurement, and security teams.

### 15.2. Never Confuse Contracts with Enforcement

An agreement stating "provider uses data only to send emails" does not stop your app from accidentally sending `payment_token` in payloads. Conversely, allowlist mappers do not substitute for reviewing vendor retention or access controls.

**Layered defenses:**

- Explicit purpose/field/retention contracts.
- Code-level schema projections.
- Restricted API scopes/credentials.
- Authoritative account/destination registries.
- Restricted network egress where appropriate.
- Outbound payload tests and audits.
- Disable, revocation, and incident procedures.

## 16. Logging, Tracing, and Error Handling: Unintentional Sharing Channels

HTTP libraries and SDKs often have debug modes logging **request bodies, response bodies, and headers**. Data carefully minimized before calling a provider can still be duplicated into operational logs.

### 16.1. Anti-Pattern

~~~python
# UNSAFE: logs raw payloads and responses.
logger.info("sync request=%s", payload)
response = http_client.post(url, json=payload, headers=headers)
logger.error("sync failed: %s", response.text)
~~~

Partner responses may echo back PII, tokens, or raw records; logging raw responses creates risk even if your app emitted no extra fields.

### 16.2. Less-Informative Structured Logs

~~~python
logger.info(
    "integration_delivery_result",
    extra={
        "integration_type": "crm",
        "operation": "upsert_contact",
        "schema_version": 1,
        "request_id": safe_correlation_id,
        "status_class": "2xx",
        "duration_ms": duration_ms,
        "attempt": attempt,
    },
)
~~~

Here `safe_correlation_id` is an ID designed to contain no secrets—never merely named "safe." If tenant IDs are needed for troubleshooting, review log read access and retention. Avoid putting **customer names, emails, access tokens, or sensitive query URLs** in metric labels.

### 16.3. Debugging Errors Without Raw Payloads

Use:

- Structured error codes, sanitized field paths, and schema versions.
- Internal hashes/fingerprints computed safely for matching without exposing values.
- Event IDs, job IDs, and non-sensitive metadata.
- Restricted-access, short-TTL quarantine for rare payload debugging needs.

Never claim every hash is "irreversible"; for small-domain fields like emails/phones, plain hashes retain linkage and guessing risks. **Avoid storing payloads** rather than storing them and hoping redaction catches everything.

### 16.4. Error Responses Can Be Exfiltration

An integration might return:

~~~text
400 Invalid customer:
  email=..., internal_account_status=..., payment_reference=...
~~~

If the API relays raw provider errors to a cross-tenant client, the error body leaks data. Enforce **error translation** per contract, never returning stack traces/response bodies holding unneeded data or credentials.

## 17. Isolation and Environments: Keep Production Data Out of Testing

A common integration risk is sending production payloads to sandboxes/staging to "test quickly," even though test environments have weaker controls.

### 17.1. Minimum Separation

- Separate dev/staging/prod credentials and provider accounts where feasible.
- Never copy production data to tests or vendor sandboxes by default.
- Use synthetic or appropriately transformed test data.
- Bound outbound/ingress endpoints and network egress per environment.
- Never keep production tokens on developer laptops or in debug scripts.
- Maintain clear policy if near-real data testing is required: approvals, access controls, and retention.

### 17.2. Tenant Boundaries in Integration Workers

If multiple tenants share a connector worker, verify **account routing and per-tenant credentials** before every send. A worker leaking cached `current_provider_account` from tenant A to B can push B's payload into A's account even with maximally minimized projections.

### 17.3. Test Copies Also Have Lifecycles

Exported debug JSON files, test records in vendor accounts, CI artifacts, screenshots, or support tickets can outlive expectations. Maintain inventories, permissions, and cleanup; **never let staging become an ungoverned data warehouse**.

## 18. End-to-End Scenario: Syncing Customers from SaaS to CRM

### 18.1. Context

A sales SaaS has two tenants, **Aster** and **Boreal**. Aster uses a third-party CRM to track business leads; Boreal uses only internal reporting. The SaaS `Customer` entity holds:

~~~text
Customer {
  id
  tenant_id
  display_name
  business_email
  business_phone
  billing_address
  shipping_address
  credit_limit
  payment_token_reference
  churn_risk_score
  internal_sales_notes
  marketing_preference
  last_login_ip
  classification
  version
}
~~~

Aster's CRM needs only: contact name, business email, and a stable external reference **within Aster's account**.

### 18.2. Flawed Initial Design

~~~python
def sync_customer_bad(request, customer_id):
    customer = database.get_customer(customer_id)
    destination = request.json["crm_url"]
    http.post(destination, json=customer.__dict__)
    logger.info("sent customer=%s", customer.__dict__)
~~~

Latent flaws:

1. No authentication or `customer:export_to_crm` check shown.
2. ID query lacks tenant binding.
3. Destination URL is client-controlled, risking wrong destination / SSRF.
4. Sends the **entire object**, including payment ref/risk/notes.
5. Fails to isolate Aster and Boreal provider accounts.
6. Logs full payload, creating another copy.
7. Lacks schema versions, new-field guards, and lifecycle controls.
8. Lacks idempotency, retention, revocation, or purpose auditing.

### 18.3. Target Design

| Component | Decision |
|---|---|
| **Integration registry** | Only Aster has an active CRM connector with verified account/provider |
| **Authorization** | Verify caller, Aster tenant, resource owner, and `customer:export_to_crm` action |
| **Data source** | Query scoped by tenant/resource; never fetch raw objects out of scope |
| **Projection** | `CrmContactV1` holding only external ref, name, and permitted business email |
| **Credentials** | Scoped only to upsert contacts for that account; rotatable/revocable |
| **Destination** | Never accept arbitrary request URLs; connector manages endpoints/egress |
| **Queue** | Minimal job/ref/metadata, TTL, idempotency; protected DLQ |
| **Logs** | Job ID, outcome, latency; never log raw PII/secrets |
| **Lifecycle** | Disable/revoke, handle pending jobs, provider retention per contract |
| **Tests** | Aster syncs cleanly, Boreal never exports; zero forbidden fields anywhere |

### 18.4. Proposed Processing Sequence

~~~mermaid
sequenceDiagram
    participant U as Aster user
    participant API as SaaS API
    participant P as Policy + registry
    participant DB as Tenant data store
    participant Q as Outbox / queue
    participant W as Connector worker
    participant C as CRM provider
    U->>API: Sync customer contact
    API->>P: Verify actor, tenant, purpose, recipient
    P-->>API: Authorized config, allowed projection
    API->>DB: Read customer scoped to Aster
    DB-->>API: Source data
    API->>API: Map CrmContactV1
    API->>Q: Job intent/ref, scoped recipient and version
    Q-->>W: Authorized job ID
    W->>P: Recheck config and job authority per contract
    W->>C: Send minimal contact fields
    C-->>W: Provider result
    W->>Q: Update status/idempotency, audit
~~~

**Limitation:** the diagram does not choose the job consistency contract for you. If the API stores a payload snapshot in the outbox, minimize and protect that snapshot too; if it stores only a ref, workers must verify version/resource scope and policy on fetch. Both patterns carry trade-offs.

### 18.5. Concrete Data Contract for `CrmContactV1`

~~~json
{
  "external_ref": "a-account:contact-438",
  "display_name": "Example Contact",
  "business_email": "contact@example.test"
}
~~~

Omit raw `tenant_id` or internal user ID if the provider account already enforces partitioning and a dedicated reference suffices. If external refs stay stable, evaluate cross-tenant or cross-partner linkage risks.

### 18.6. When the Provider Requests Adding Phone Numbers

Never patch `Customer.to_dict()` to send everything. The team must:

1. Verify the new purpose and whether the field is genuinely required.
2. Check policy, tenant preferences, and classification.
3. Confirm format, retention, and destination.
4. Update schema/DTO/version and test outbound payloads.
5. Review compatibility paths: retries, old APIs, caches, ETLs.
6. Produce release evidence showing the added field is **bounded**, leaking no other fields.

## 19. Security Invariants for Data Minimization in Integrations

Each invariant below is a requirement for designing tests, **not a claim already proven**:

| ID | Invariant | Acceptance evidence |
|---|---|---|
| MS-01 | Every integration has a defined purpose and data owner | Data-flow inventory and review |
| MS-02 | Outbound payloads carry only schema/purpose-allowlisted fields | Exact-key/schema contract tests |
| MS-03 | New fields in domain models do not auto-flow to providers | Regression test adding sensitive field |
| MS-04 | Internal read rights never automatically grant export/share rights | Action/resource authorization tests |
| MS-05 | Target tenant/resource/account verified from authoritative sources | Cross-tenant routing/recipient tests |
| MS-06 | Callers cannot set uncontrolled destinations | SSRF/redirect/config authorization tests |
| MS-07 | Secrets/tokens/credentials stay out of payloads, URLs, and forbidden logs | Redaction/secret-scanning and trace tests |
| MS-08 | Provider credential scopes cover only the intended purpose | Effective provider/IAM permissions |
| MS-09 | Outbound webhooks send minimal data; inbound events verify origin/authority | Payload and signature/replay tests |
| MS-10 | Queues, outboxes, DLQs, caches, and backups enforce matching permissions/TTLs | Config, retention, and access tests |
| MS-11 | Disabling/revoking connectors stops onward sends per policy | Pending job/retry/replay tests |
| MS-12 | Analytics/search/exports emit no out-of-purpose records or metadata | Field/aggregate/tenant tests |
| MS-13 | Pseudonyms/aggregates are not blindly treated as anonymous | Privacy threat reviews and re-identification assessments |
| MS-14 | Retries/idempotency never duplicate data or side effects beyond contract | Duplicate/event/order tests |
| MS-15 | Policy/registry/credential faults never fall back to broader scopes/accounts | Fault injection and no-send assertions |
| MS-16 | Production data never auto-copies to staging or vendor sandboxes | Environment separation tests |
| MS-17 | API/schema/provider edits never widen fields/purposes unreviewed | CI gates, version/compatibility tests |
| MS-18 | Sent data has documented, enforced retention/deletion lifecycles | Lifecycle evidence and provider contracts |
| MS-19 | Errors, audits, and telemetry aid triage without duplicating unneeded PII | Logging/response/DLQ reviews |
| MS-20 | Workloads/ETLs/control planes hold task-scoped privileges bounding blast radius | IAM, service identity, and data permission checks |

**A functionally working integration does not prove MS-01..MS-20 hold.** Inspect real payloads, copies, effective permissions, and failure behavior.

## 20. Outbound Shared Data Test Matrix

### 20.1. Schema, Purpose, and Field Minimization

| Test | Scenario | Expected |
|---|---|---|
| T01 | Send delivery notice to right user in tenant A | Payload holds exact fields, zero excess internal data |
| T02 | Add `risk_score` to source entity | Partner payload does not emit new field |
| T03 | Nest `internal_notes` inside metadata map | Mapper emits no nested excess fields |
| T04 | Provider asks for out-of-contract field | Connector never auto-widens schema |
| T05 | Email notification needs only status | Never exports full shipping/payment info |
| T06 | API sends only masked phone per purpose | Full number absent from payload/logs |
| T07 | Analytics needs only latency/buckets | Never records full query, email, or raw results |
| T08 | Aggregate bucket too small | Disclosure/suppression policy enforced |
| T09 | Stable email hash shared across providers | Privacy review flags cross-provider linkage risk |
| T10 | Customer name contains unusual input | Not logged/reflected outside contract on error |

### 20.2. Permissions and Tenant / Recipient Boundaries

| Test | Scenario | Expected |
|---|---|---|
| T11 | Tenant B user tries syncing A's customer | Sends no contact data of A |
| T12 | User holds `customer:read` but not `export_to_crm` | Creates no outbound job |
| T13 | Client edits `tenant_id` or `integration_id` to B | Never uses B's credentials/account |
| T14 | Worker handles A followed immediately by B | Never carries over A's destination/account to B |
| T15 | User A holds grant to view one B record | Cannot bulk-export B beyond grant |
| T16 | Provider URL changed to arbitrary domain | Blocked by destination/egress policy |
| T17 | Destination redirects to internal address | Blocked from SSRF/exfiltration via unapproved redirects |
| T18 | Unauthorized user alters custom webhook config | Cannot widen recipient set |
| T19 | Provider token holds broader permissions than action | Security config/effective permission test flags it |
| T20 | Integration disabled after job creation | Job follows revocation contract, never sends unlawfully |

### 20.3. Queues, Webhooks, Storage, and Logging

| Test | Scenario | Expected |
|---|---|---|
| T21 | Outbound webhook retried three times | No duplicate business side effects beyond idempotency contract |
| T22 | Inbound event has invalid signature | Applies no updates |
| T23 | Validly signed inbound event targets another tenant's resource | Never mutates wrong tenant |
| T24 | Inbound event replayed past window / unauthorized | Replays no side effects |
| T25 | DLQ payload exceeds TTL | Proper expiry/quarantine enforced |
| T26 | HTTP client logging set to DEBUG | Never logs sensitive bodies/tokens/headers |
| T27 | Provider returns error carrying PII/credentials | Client response/logs translated and masked per contract |
| T28 | Outbox stores raw `CustomerEntity` | Test flags excess data and blocks release |
| T29 | Export file or cache shared across tenants | Never exposes data beyond account/permissions |
| T30 | Policy changes while payload sits in queue | Send-time freshness aligns with contract |

### 20.4. Lifecycle, Failures, and Deployment

| Test | Scenario | Expected |
|---|---|---|
| T31 | Policy service times out preparing outbound | Never falls back to sending all fields |
| T32 | Integration registry finds no account | Never sends to a system-wide default account |
| T33 | Provider credential expires | Never switches to shared admin token |
| T34 | Long provider outage accumulates PII in queue | Enforces designed TTL/quotas/backoff/DLQ |
| T35 | Aster disables connector then operator replays old job | Never sends if blocked by contract |
| T36 | Schema migration and connector rollback | Never re-enables raw entity exports |
| T37 | Production copy fed into staging connector | Environment controls detect/block |
| T38 | Token/secret appears in APM trace | Security test catches and triggers remediation |
| T39 | Resync after lost cursor | Never performs uncontrolled full export without scope/approval |
| T40 | Tenant closes account with active DLQ, backups, vendor copies | Lifecycle operates per retention/deletion contracts |
| T41 | Provider adds required endpoints/subprocessors/fields | Change review precedes data expansion |
| T42 | Delayed job runs after resource changes owner | Never exports wrong-tenant or unauthorized data |

### 20.5. Comparing State, Not Just HTTP Status

~~~python
# Pseudocode test, not an execution log.
request = sync_contact_as("authorized_A_user", contact_id="contact_A1")
assert request.status == 202

outbound = capture_outbound_requests_for_test_provider()
assert len(outbound) == 1
assert set(outbound[0].json) == {
    "external_ref", "display_name", "business_email"
}
assert "payment_token_reference" not in outbound[0].json
assert "churn_risk_score" not in outbound[0].json
assert "internal_sales_notes" not in outbound[0].json

denied = sync_contact_as("user_B", contact_id="contact_A1")
assert denied.status in (403, 404)
assert no_new_outbound_job_or_provider_request()
assert no_sensitive_payload_in_logs_traces_or_dead_letters()
~~~

Real tests must capture **retried requests, queue bodies, webhooks, logs, and destination accounts**. Never conclude safety solely from testing a DTO in a unit test without checking **actual operational paths**. Tests sending external data must target only authorized sandboxes/endpoints using **synthetic data**.

## 21. Hands-On Exercise: Minimizing Data in Partner Synchronization

A SaaS platform serves tenants **Orchid** and **Maple**, managing customers and orders. Orchid enables CRM and email provider integrations, while Maple enables only analytics.

**Initial state:**

1. `syncCustomer` API calls `customer.to_dict()`, sending the whole object to the CRM.
2. CRM credentials used by workers can read/delete all contacts in the account.
3. Users with `customer:read` are allowed to click "Sync to CRM."
4. Destination URL comes from the request body, lacking any registry or SSRF policy.
5. `order.updated` events carry customer email, phone, full address, payment token reference, order items, and internal notes.
6. Entire events sit in a shared Kafka topic readable by three consumers not needing emails.
7. The provider HTTP SDK enables debug logging of both bodies and headers.
8. Analytics exports user emails, query text, and raw results, even though dashboards only need daily search counts.
9. When Orchid disables the integration, the queue keeps retrying stored events.
10. Support can export the entire DLQ without tickets or audits.

### 21.1. Tasks

1. Draw a **trust-boundary/data-flow diagram** covering client, API, data source, mapper, connector, queue, provider, analytics, logging, and support.
2. Identify **at least eight unneeded/unauthorized data items or sharing paths**.
3. Design **field-level contracts** for CRM upsert, delivery emails, and search analytics.
4. Separate `customer:read` from `customer:export_to_crm` and identify integration ownership.
5. Design credentials, destination accounts, outbound egress, queue retention, and disable/revoke flows.
6. Write **eight negative tests**, two dependency-failure tests, and one schema-evolution test.
7. Specify deployment evidence: real payloads, IAM, event topics, DLQs, logging, and retention.

### 21.2. Solution Hints

**Issues:** raw entity export; over-privileged provider token; conflating read with export; client-supplied URL enabling wrong destinations/SSRF; event carrying excess PII and payment metadata; unneeded consumers receiving events; SDK logging raw payloads; analytics exporting queries/emails; retries continuing post-disable; unaudited DLQ exports.

**Suggested contracts:**

| Integration | Purpose | Fields to consider | Fields unneeded for this purpose |
|---|---|---|---|
| CRM contact upsert | Sync business contacts | External ref in Orchid's account, display name, business email | Payment tokens, risk, internal notes, passwords, full orders |
| Delivery email | Notify shipping status | Authorized recipient email, display order code, status | Credit limits, full payment data, sales notes |
| Search analytics | Count searches and measure latency | Event type, date/bucket, duration, result-count bucket | Raw search text, emails, tokens, full results |

**Controls:** separate outbound mappers by purpose/version; action-specific export permissions; registry governing tenant → provider accounts; upsert-only credentials; outbound network policies; minimal events or ref + scoped pull; per-topic consumer access; redacted logging; TTLs on queues/DLQs; disabling integration halts retries per policy; ticket/scope/audited support access.

**Suggested tests:** Maple user cannot sync Orchid contacts; Orchid reader cannot export without scope; `payment_token_reference` absent from CRM payloads; email consumer never receives full notes; provider URL cannot point to internal addresses; logs/traces omit tokens and unneeded emails; unauthorized DLQ export denied; disabled + replayed job stops sending; registry timeout never falls back to global account; expired provider token never uses admin key; adding `customer_health_score` to model leaves outbound payloads unchanged.

### 21.3. Reviewing the Improved Design

Never merely count removed fields. Require the team to explain:

- Why is **each remaining field** necessary for the purpose?
- May the recipient reuse or forward the data?
- What happens when a **tenant or permission is revoked**?
- Which copies still exist and for how long?
- Could a compromised service/credential export more than its granted scope?
- When the provider requests a new field, who approves and which tests update?

A strong solution proves **actual sharing dropped**, rather than presenting a tidy DTO while a legacy path still ships whole entities.

## 22. Architecture Review and Integration Release Process

### 22.1. Before Writing Code

1. **Describe the purpose** of the integration as a verifiable action/need.
2. Inventory assets, data, classifications, tenants, and recipients.
3. Map flows including queues, logs, analytics, backups, and support.
4. List mandatory fields; assess replacement with aggregates, references, or buckets.
5. Define **export/share** permissions and applicable preference/consent/contract rules.
6. Design outbound schemas/DTOs and versions independent of domain entities.
7. Select account/credential/destination IAM and network/egress permissions.
8. Define retries, deduplication, TTLs, disablement, revocation, and retention.
9. Document failure modes and security invariants in ADRs/design reviews.

### 22.2. In Pull Requests and CI/CD

| Gate | What to verify |
|---|---|
| **Projection allowlist** | Outbound key sets match contract; nested objects contain no unapproved new fields |
| **Authorization** | Only authorized principals/workflows can export; resource/tenant scoping verified |
| **Destination** | Integration accounts/destinations controlled; no arbitrary URLs accepted |
| **Credentials** | No global admin scopes needed; secrets never logged |
| **Schema / version** | Adding fields/consumers/providers undergoes review and testing |
| **Async pipeline** | Jobs/retries/DLQs have owners, TTLs, revocation, and idempotency |
| **Logging** | SDKs, error translation, APM, and metrics omit raw payloads/secrets |
| **Environment** | Staging/sandboxes receive no production data against policy |
| **Lifecycle** | Connector disablement, tenant deletion, and provider retention tested |
| **Rollback** | Never reverts to raw entity serializers or wider legacy endpoints |

### 22.3. Post-Deployment

- Monitor outbound event types, schema versions, destination accounts, retries, and errors; avoid sensitive metric tags.
- Alert on abnormal export spikes/volumes or unfamiliar endpoints.
- Review provider permission changes, secret rotations, and integration configs.
- Periodically verify queue/DLQ, export artifact, and log retention.
- Drill connector disablement, token revocation, and queued-event handling.
- During incidents, trace where data was **actually sent, received, and stored**; contain and revoke access rather than only deleting source DB rows.

**Never claim legal compliance or certifications from technical checklists alone.** Adequacy of retention, consent, transfers, and processor duties must be confirmed against real policies and relationships.

## 23. Final Checklist: Data Minimization in Integrations

- [ ] Every integration has a clear purpose, data owner, recipient, and usage scope.
- [ ] Data is classified by sensitivity and linkage/identification potential.
- [ ] Every outbound field is justified as necessary; "saved for later" fields removed.
- [ ] DTO/projection allowlists are decoupled from domain/ORM entities and versioned.
- [ ] New fields added to internal models do not automatically export to partners.
- [ ] Inspected nested objects, metadata, attachments, error payloads, and provider responses.
- [ ] Internal read rights are never reused in place of third-party export/share authority.
- [ ] Tenant, resource owner, and integration account are verified from trusted sources.
- [ ] Custom destinations/URLs enforce policies, anti-SSRF controls, and proper egress limits.
- [ ] Provider tokens, workload IAM, and broker/DB/storage rights follow least privilege.
- [ ] Credentials, access tokens, and unneeded raw PII stay out of queues/logs/traces.
- [ ] Outbound webhooks omit full entities when notifications/references suffice.
- [ ] Inbound webhooks verify origin, schema, tenant mapping, and replay protection.
- [ ] Event bus/consumers enforce task-scoped data access; no excess PII published.
- [ ] Full syncs and initial exports apply scopes/approvals/quotas; delta or aggregates used where fitting.
- [ ] Analytics/dashboards receive only needed data/granularity; inference risks evaluated.
- [ ] Hashing, masking, tokenization, and encryption are never treated as automatic anonymization.
- [ ] Retries, outboxes, DLQs, caches, backups, export files, and vendor copies have clear lifecycles.
- [ ] Disabling/revoking connectors covers pending jobs, secrets, and already-transmitted copies.
- [ ] Dependency failures never fall back to global accounts, admin rights, or wider payloads.
- [ ] Production/staging/test enforce approved credential and data boundaries.
- [ ] Tested cross-tenant access, unauthorized exports, rogue destinations, excess payloads, and log leaks.
- [ ] Tested schema evolution, provider outages, replays, revocation, and rollbacks.
- [ ] Test results inspect network payloads, queues, DLQs, provider sandboxes, and audits.
- [ ] Recorded effective permissions, retention contracts, owners, builds, and residual risks.

**Conclusion:** **Data minimization in integrations** is more than dropping a few fields before calling an API. It decides **which data genuinely must cross a trust boundary, for what purpose, to which exact recipient, under what authority, and for how long**. Design purpose-specific projections, dedicated export permissions, trusted tenant/account routing, minimal credentials, and lifecycles for all copies from webhooks to logs, queues, and analytics. When fields, channels, permissions, lifetimes, and failure modes are all verified, **Minimized sharing** meaningfully reduces blast radius and protects data before deployment.
