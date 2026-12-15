# Third-party scope – Bounding data sharing scope for third parties

**Third-party scope** is the permitted scope of data, purposes, actions, recipients, and duration when an organization provides or allows a **third party** to process data. Under the **sharing minimization** principle, sound design is not "send all data to the partner and ask them to filter it," but **sharing only the fields, records, timeframe, and access capabilities genuinely needed for a defined purpose**.

For example, an e-commerce platform integrates a delivery partner. To deliver a package, the partner may need the delivery ID, recipient name, delivery address, and an appropriate contact method. They typically **do not need** the customer's date of birth, full purchase history, support ticket contents, payment method, or unrelated document scans. Even necessary fields are not necessarily permitted for marketing, model training, or sharing with another partner.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, third-party scope controls connect **inventory, sensitivity classification, processing purpose, and sharing limits** with technical measures: allowlist-based payloads, row-level authorization, masking, tokenization, aggregation, API contracts, export controls, access expiration, retention, deletion, and protection of copies, logs, and test environments throughout the entire lifecycle.

> **Core principle:** permission to receive data is not a generic YES/NO flag. A sharing decision must clearly answer **who – why – what they may see – for which subjects – via what operations – for how long – onward to whom – how it is handled and deleted**.

## 1. Why does sharing with third parties require a separate scope?

When data leaves direct control boundaries, the organization gains additional access paths and processing capabilities that are harder to observe. A recipient may store it in their databases, caches, logs, operational support tools, backup stores, analytics systems, or auxiliary services.

| Risk | Example | Consequence |
|---|---|---|
| **Sharing too many fields** | Logistics partner receives full customer profile | Increases personal data beyond delivery purpose. |
| **Sharing too many records** | API returns all orders in a month to one driver | Recipient sees orders outside task scope. |
| **Out-of-purpose reuse** | Delivery data routed into marketing analytics | Purpose creep and unapproved new recipients. |
| **Unnecessarily persistent permissions** | API key remains active after contract ends | Continued data extraction possible. |
| **Replication across recipient chains** | Primary vendor forwards data to subcontractors | Expands processing scope beyond initial diagram. |
| **Indirect leaks via logs** | External proxy logs request bodies with phone numbers | Creates extra copies outside sharing design. |
| **Missing expiration handling** | Partner keeps CSV after completing reconciliation batch | Retention and deletion can no longer be verified. |
| **Restoring old data** | Partner backup resurrects already disposed records | Data re-enters operational flows unexpectedly. |

**Transit encryption, partner authentication, and signed contracts** are important control layers, yet do not make excess data necessary. A partner can be validly authenticated and still receive **far too much data** if the API returns raw source entities.

## 2. Defining scope across multiple dimensions

A data sharing grant should be expressed using multiple independent dimensions.

| Scope dimension | Question | Example |
|---|---|---|
| **Recipient** | Which specific organization, service, tenant, or unit receives it? | `carrier-partner-A`, not "all partners." |
| **Purpose** | Which activity is permitted? | `DELIVERY_FULFILLMENT`, not `CUSTOMER_PROFILING`. |
| **Dataset/resource** | Which source and record types? | Assigned delivery orders, not the entire customer database. |
| **Field/column** | Which attributes are genuinely needed? | `deliveryRef`, `receiverName`, `deliveryZone`, `contactRelayRef`. |
| **Row/subject** | Which records/customers fall in scope? | Only orders currently assigned to that partner. |
| **Action** | Read, update status, download files, export, or forward? | `READ_ASSIGNED_DELIVERY`, `UPDATE_DELIVERY_STATUS`. |
| **Granularity** | What precision is needed? | Delivery zone instead of exact coordinates during fee estimation. |
| **Time** | When does it take effect, and until when? | While delivery task is active; access ends upon completion. |
| **Channel/environment** | Via API, events, portal, batch, test, production? | Approved production API; no debug dumps to sandbox. |
| **Location/transfer** | Where is data processed/stored, and accessed from where? | Locations/destinations assessed under applicable rules. |
| **Onward sharing** | May it be forwarded to subprocessors or others? | Only approved list/scope. |
| **Retention/disposition** | How long kept, expiration trigger, and copy disposition? | Per delivery task and corresponding record policy. |

These dimensions must be **evaluated simultaneously**. A partner permitted to receive recipient names and contact methods **does not thereby gain permission** to download all contacts or send that data to advertisers.

### Example scope as a complete statement

"Carrier A may view recipient name, delivery zone, and contact relay for **orders currently assigned to Carrier A**, solely to **complete delivery**, via an authenticated API, without bulk customer history downloads, without secondary use, and with access termination and copy handling per approved policies."

This phrasing is far clearer than a simple config flag like `thirdPartyAccess=true`.

## 3. Who is a third party? Roles must reflect actual relationships

A workflow may include **processors acting on instructions**, **parties determining purposes independently**, **joint decision-makers**, **infrastructure providers**, **auxiliary units**, or **recipients of aggregated outputs**. Exact legal designations depend on applicable regulations and contracts; roles cannot be inferred merely from an organization being called a "vendor."

| Illustrative relationship | Example | Key questions |
|---|---|---|
| **Instruction-bound service provider** | Email service sending on behalf of platform | Under what instructions is data used; any reuse rights? |
| **Partner with independent activities** | Shipping carrier executing delivery duties | What independent purposes and duties does each party hold? |
| **Subprocessor/subcontractor** | Storage or support provider used by primary vendor | Which parties access data, and in which locations? |
| **SDK/analytics provider** | Embedded performance script or chat widget on web | Which fields, events, or identifiers does the SDK auto-collect? |
| **Report recipient** | Investors/partners receiving operational metrics | Are outputs sufficiently aggregated; any subject inference? |
| **AI/OCR provider** | Document processing or content classification | Is raw data sent out, retained, or used to improve services? |

**Role assignment does not replace necessity checks.** Even when a partner has confidentiality duties, determine which fields they need and whether task APIs, tokens, or aggregated results suffice.

For personal data, lawful bases, notices, roles, contracts, transfers, and subject rights must be assessed under **the specific framework and context**. This lesson presents a technical governance model and **does not prescribe statutory deadlines or mandatory universal contracts across jurisdictions**.

## 4. Starting from data inventory and the recipient register

Sharing cannot be bounded without knowing where data goes. Maintain a **recipient register** or equivalent section of the data map.

| Metadata to govern | Example values |
|---|---|
| **recipientId / legalEntityRef** | `Carrier A`, `mail-delivery-provider`, `analytics-vendor`. |
| **Relationship owner** | Logistics owner, Marketing owner, Security owner. |
| **Approved purpose** | `DELIVERY_FULFILLMENT`, `TRANSACTIONAL_NOTICE`. |
| **Service/action** | Create waybill, send notice, update delivery status. |
| **Source of record** | `order-service`, `contact-service`, `support-service`. |
| **Data categories/labels** | `CONTACT_DATA`, `DELIVERY_ADDRESS`; `CONFIDENTIAL` per context. |
| **Allowed fields and rows** | Field allowlist and method to verify assigned orders. |
| **Ingress/egress channels** | API, webhook, SFTP, CSV export, admin portal, SDK. |
| **Authn/Authz details** | Service identity, scopes, tenant, key rotation, owner. |
| **Subprocessors/onward recipients** | Approved list or `policyRef`. |
| **Data locations and transfer review** | Assessed processing/storage regions; changes trigger review. |
| **Retention/deletion commitments** | Purpose, trigger, action, and evidence. |
| **Agreement/approval refs** | Assessment records, processing terms, version history. |
| **Last verified/next review** | Reconciliation date, evidence, and accountable person. |

Do not store real sensitive values in the register when reference IDs, data categories, and review records suffice. The list of partners and data flows itself may warrant restricted access.

### Finding less-noticed sharing paths

- Primary APIs and webhook callbacks.
- Scheduled file exports or manual downloads from admin portals.
- Email/SMS tools, CRMs, ticketing, chatbots, payments, logistics.
- Browser/mobile SDKs and session replay.
- Error monitoring, log shipping, observability, and remote support.
- OCR/AI services, document scanners, and data platforms.
- Shared object storage, staging buckets, pre-signed URLs.
- Sandbox/test environments and data sent to reproduce bugs.
- Subcontractors and vendor staff accessing via consoles.

A sharing path **absent from official architecture diagrams** may still be active. Inventories must reconcile contracts, service configs, network egress, SDKs, and permitted export jobs.

## 5. Necessity test for each recipient and field

A partner should receive only fields proven necessary for **a specific action**, not "the full object" merely for integration convenience.

### Verification workflow

1. **Describe needed outcome:** create a waybill, send an SMS, calculate shipping cost, or report effectiveness?
2. **List minimal inputs** to complete the task, distinguishing mandatory vs. conditional fields.
3. **Identify trusted source:** does a SoR reference suffice, or must plaintext be sent?
4. **Reduce granularity:** zone instead of address for fee estimation; masked contact instead of full contact for confirmation.
5. **Limit record count:** only assigned orders or specific sessions, not exporting all customers.
6. **Limit operations:** use a token-based send-notification endpoint rather than read access to the entire directory.
7. **Limit timing:** only while the business task is active; never issue unbounded keys and datasets.
8. **Check onward sharing and copies:** who else receives it; does an SDK write data to logs?
9. **Attach retention, owner, and revocation rules:** missing termination conditions signal an incomplete scope.
10. **Record decisions and tests:** when adding fields or recipients, re-evaluate.

### Necessity matrix for delivery integration

| Field | Fee estimation task | Assigned delivery | Logistics performance report |
|---|---|---|---|
| `deliveryRef` | May not be needed | Needed | Aggregated metric only if appropriate. |
| `region/zone` | Needed at fee-calc precision | Needed by route | Aggregated zones, avoiding small groups. |
| Detailed `deliveryAddress` | Usually not needed yet | May be needed | Not needed. |
| `receiverName` | Not needed | May be needed | Not needed. |
| `receiverPhone` | Not needed | May need one contact channel | Not needed. |
| `contactRelayToken` | Not needed | Usable instead of full phone | Not needed. |
| `orderValue` | Only if approved value-based pricing applies | Only portion tied to delivery/COD duties | Do not export individual transactions if totals suffice. |
| `paymentCardData` | Not needed | Not needed for normal delivery | Not needed. |
| `customerPurchaseHistory` | Not needed | Not needed | Not needed. |
| `supportMessage` / `identityDocument` | Not needed | Not needed by default | Not needed. |

If a specialized workflow requires cash-on-delivery, ID verification, or detailed reconciliation, create a **dedicated assessed scope branch**, rather than using exceptions to open all fields by default to all partners.

## 6. Distinguishing data sharing from delegated action

Not every purpose requires **handing over raw data**. In many cases, an organization can let a third party **perform a bounded action** without returning full data.

| Recipient need | High-data-transfer design | Sharing-reduction alternative |
|---|---|---|
| Send delivery SMS | Return phone list and ticket contents | API sending notice via `contactRef`/token and approved template. |
| Estimate shipping fee | Return full addresses of all customers | Return only zone, package type, and calculation parameters. |
| Confirm an order exists | Return full order record | API returning permitted status and reference. |
| Compute on-time rate | Export orders with name, phone, address | Aggregate by period/route group. |
| Classify documents | Send entire document store to AI provider | Send only needed document/excerpt, or run inside controlled boundary if suitable. |
| Check permission or status | Provide full identifying attributes | Return time-bounded check result if sufficient. |

**Delegated actions** are not automatically safe if a service can invoke arbitrary actions on anyone. For example, a `sendByToken` API must not become a spam vector or phone-existence oracle. Authenticate principals, purposes, resource permissions, templates, and rate limits.

## 7. Sharing by row, field, purpose, and recipient

Restricting fields is insufficient if the API exposes **every record**. Restricting records is insufficient if payloads carry excess fields.

### Anti-pattern example

~~~json
{
  "recipient": "carrier-A",
  "deliveries": [
    {
      "orderRef": "ORD-204",
      "customerRef": "CUS-88",
      "customerEmail": "person@example.test",
      "receiverPhone": "+84xxxxxxxxx",
      "deliveryAddress": "<dia-chi>",
      "purchaseHistory": "<lich-su-mua-hang>",
      "paymentDetails": "<du-lieu-thanh-toan>",
      "supportNotes": "<noi-dung-ticket>"
    }
  ]
}
~~~

The flaw is not JSON syntax, but bundling out-of-task data **into the same DTO**. If this is a list endpoint, also check whether **other partners'** records could accidentally leak in.

### Scoped sharing DTO

~~~json
{
  "recipientRef": "carrier-A",
  "purposeRef": "DELIVERY_FULFILLMENT",
  "contractVersion": 2,
  "deliveries": [
    {
      "deliveryRef": "DLV-204",
      "receiverName": "Nguyen A",
      "deliveryZone": "ZONE-08",
      "deliveryAddress": "<dia-chi-giao-duoc-duyet>",
      "contactRelayRef": "contact-relay-opaque-19",
      "deliveryStatus": "READY_FOR_PICKUP"
    }
  ]
}
~~~

This is a **hypothetical example**, not a mandatory field set for every delivery service. Return detailed `deliveryAddress` only when genuinely needed to complete delivery; if the partner only estimates fees, omit both name and detailed address.

Beyond the field allowlist, the server must verify each `deliveryRef` **is actively assigned to `carrier-A`**, matches the tenant, has a valid state, and has an active scope. A `recipientRef` field in a request is not proof of authorization; match against the **authenticated partner identity**.

## 8. Egress control architecture for third parties

~~~mermaid
flowchart TD
    A["Sources of truth: orders, contacts, support"] --> B["Inventory + label/category + purpose"]
    B --> C["Sharing policy registry"]
    D["Partner identity + contract + approval"] --> C
    C --> E["Policy decision point: recipient/purpose/row/field/time"]
    A --> F["Adapter creates minimal projection"]
    E --> F
    F --> G["Masking / tokenize / aggregate as appropriate"]
    G --> H["Egress gateway + schema validation"]
    H --> I{"In scope and permitted to send?"}
    I -->|No| J["DENY / PENDING_REVIEW + audit"]
    I -->|Yes| K["Approved third-party API / channel"]
    K --> L["Delivery receipt + usage evidence"]
    L --> M["Retention / revoke / copy reconciliation"]
    H --> N["Minimal audit metadata, no payload logging"]
~~~

An **egress gateway** can enforce schemas, verify identities, and monitor outbound traffic. However, manual exports, in-browser SDKs, and vendor staff with console access must also be accounted for. Controlling only one gateway while data leaves via BI exports lets designs be bypassed.

### Placement principles

- **Field filtering at source or trusted adapters** before payloads enter third-party domains.
- **Authorization prior to reading/returning data**, not merely UI filtering post-receipt.
- **Data minimization prior to logging/tracing** to prevent excess payloads in observability systems.
- **Egress policies and recipient binding** at the final outbound point.
- **Reference-based audits** recording evidence of what was sent without duplicating full payloads "as proof."

## 9. Versioned metadata and sharing policies

A policy should explicitly link recipient, purpose, dataset, fields, rows, actions, duration, and end-of-life duties. The YAML below **is a reference model only**, not ready-to-run config for a specific platform.

~~~yaml
thirdPartySharingPolicy:
  policyId: DELIVERY_PARTNER_SCOPED_ACCESS
  version: "2.0"
  ownerRole: logistics_data_owner
  securityReviewerRole: data_security
  approvalStatus: APPROVED
  purposeRef: DELIVERY_FULFILLMENT

  recipient:
    recipientRef: carrier-A
    relationshipRef: CARRIER_A_AGREEMENT
    serviceIdentityRef: partner-carrier-A
    subprocessorPolicyRef: APPROVED_CARRIER_SUBPROCESSORS
    transferReviewRef: CARRIER_A_TRANSFER_ASSESSMENT

  sources:
    - assetRef: delivery-orders
      sourceOfRecordRef: order-service
      dataCategoryRefs: [DELIVERY_DATA, CONTACT_DATA]
      sensitivityRef: CONFIDENTIAL
      labelVocabularyRef: DATA_LABELS@2.0

  scope:
    allowedActions: [READ_ASSIGNED_DELIVERY, UPDATE_DELIVERY_STATUS]
    allowedFields:
      - deliveryRef
      - receiverName
      - deliveryZone
      - deliveryAddress
      - contactRelayRef
      - deliveryStatus
    forbiddenFields:
      - paymentDetails
      - customerPurchaseHistory
      - supportNotes
      - identityDocument
    rowRuleRef: ACTIVE_DELIVERIES_ASSIGNED_TO_PARTNER
    purposeBound: true
    tenantBindingRequired: true
    exportBulkAllowed: false
    arbitraryFilterAllowed: false
    allowOnwardSharingOnlyByApproval: true

  lifecycle:
    grantReviewTrigger: PARTNER_ASSIGNMENT_OR_CONTRACT_CHANGE
    accessExpiryRuleRef: DELIVERY_ASSIGNMENT_ACCESS_WINDOW
    dataRetentionPolicyRef: APPROVED_CARRIER_RECORD_RETENTION
    downstreamCopyRegistryRef: CARRIER_A_RECEIVED_COPIES
    revokeOnAssignmentEnd: true
    deletionEvidencePolicyRef: THIRD_PARTY_DISPOSITION_EVIDENCE

  technicalControls:
    authPolicyRef: PARTNER_SERVICE_AUTH
    fieldProjectionEnforced: true
    rowAuthorizationEnforced: true
    auditMode: REFERENCES_AND_METADATA_ONLY
    requireContractVersion: 2
    unknownFieldAction: REJECT
    defaultOnPolicyFailure: DENY_OR_QUARANTINE

  reapprovalTriggers:
    - new_field
    - new_purpose
    - new_recipient
    - new_subprocessor
    - new_country_or_region
    - raw_export_requested
    - retention_rule_changed
~~~

`APPROVED` in the example **does not substitute for actual approval**. The policy registry must store `decisionRef` and authoritative evidence; services must check deployed versions. YAML on paper un-enforced in APIs, webhooks, exports, or SDKs fails to bound scope.

### Why is versioning required?

| Artifact | Example | When review is required |
|---|---|---|
| **Sharing policy** | `DELIVERY_PARTNER_SCOPED_ACCESS@2.0` | Adding fields, changing row rules, actions, recipients, or duration. |
| **API contract** | `delivery-envelope@2` | Payload or field semantics change. |
| **Label vocabulary** | `DATA_LABELS@2.0` | Adding/changing categories or sensitivity tiers. |
| **Asset classification revision** | `delivery-orders` revision 6 | Source adds sensitive fields or changes purpose. |
| **Retention policy** | `CARRIER_RECORD_RETENTION@3` | Calculation of expiry, hold/deletion, or copy handling changes. |
| **Partner agreement/approval** | `agreement-revision-4` | Roles, recipients, usage terms, or subcontractors change. |

Do not assume "adding an optional field" is trivial: optional fields can still leak sensitive data externally and require new necessity/approval checks.

## 10. API authorization: never trust client-claimed scope

A partner might send headers or JSON containing `purposeRef`, `partnerId`, `tenantId`, and `deliveryRef`. These values **are not proof** of authorization. The server must derive identity from trusted authentication, map to approved grants, and verify every resource.

### Pseudocode returning scope-reduced data

~~~text
function getPartnerDeliveries(authenticatedPrincipal, request):
    partner = trustedPartnerRegistry.resolveByIdentity(
        authenticatedPrincipal
    )
    if partner is null or partner.status != "ACTIVE":
        deny("UNKNOWN_OR_INACTIVE_PARTNER")

    policy = trustedSharingRegistry.getActivePolicy(
        recipientRef = partner.reference,
        action = "READ_ASSIGNED_DELIVERY"
    )
    if policy is null or not policy.approvedForEnforcement:
        deny("NO_APPROVED_SHARING_POLICY")

    assertRequestFiltersWithinApprovedContract(
        request, policy.scope
    )
    assertPurposeAuthorized(
        principal = authenticatedPrincipal,
        approvedPurpose = policy.purposeRef
    )

    assignedRecords = trustedDeliverySoR.findOnlyAuthorizedRows(
        partnerRef = partner.reference,
        tenantRef = partner.trustedTenant,
        stateRuleRef = policy.scope.rowRuleRef,
        cursor = request.cursor
    )

    result = []
    for each record in assignedRecords:
        if not trustedPolicy.canShareRecord(
            principal = authenticatedPrincipal,
            recipient = partner,
            purpose = policy.purposeRef,
            resource = record,
            action = "READ_ASSIGNED_DELIVERY"
        ):
            continue

        fields = trustedProjection.projectAllowlistedFields(
            record, policy.scope.allowedFields
        )
        result.add(applyApprovedMaskingAndRelay(fields, policy))

    validated = trustedEgressValidator.validateSchema(
        result, contractVersion = policy.apiContractVersion
    )
    safeAudit(
        actorRef = authenticatedPrincipal.reference,
        recipientRef = partner.reference,
        policyRef = policy.reference,
        action = "READ_ASSIGNED_DELIVERY",
        recordCount = validated.size,
        outcome = "ALLOW"
    )
    return validated
~~~

**Important:** row authorization must cover detail endpoints, list endpoints, search, webhooks, retries, and file exports. If `GET /deliveries` is scoped yet `GET /deliveries/{id}` lacks assignment checks, partners can read out-of-scope orders.

Production systems must add safe pagination, enumeration protection, consistency during partner reassignment, mid-flight revocation, tenant isolation, rate limits, download protection, and error controls. Do not load raw records into `result` before filtering and accidentally log or cache them.

## 11. File exports, batch transfers, and SFTP channels

Some partners need batch data due to operational workflows or system compatibility. **Batch exports carry higher risk than scoped APIs** because one file holding many records can be copied and retained beyond control.

### Pre-batch checklist

1. Is there an approved reason why **task APIs or aggregates** do not suffice?
2. Does the file contain **only records and fields permitted for that partner**?
3. Are tenants, periods, and contract types cleanly separated?
4. Are unneeded attachments, free text, secrets, and IDs excluded?
5. Is the file **built inside a trusted zone**, rather than dumping raw and filtering manually?
6. Are encryption, recipient auth, transport channels, and download rights appropriate?
7. Do download links or receiving accounts have expiry and sensible one-time/multi-use limits?
8. Is misdirected delivery prevented, naming checked, and PII kept out of filenames?
9. Are temp files, retries/DLQs, staging bucket copies, and backups governed?
10. Are delivery receipts, retention/deletion rules, and recipient evidence established?

### Sharing option matrix

| Option | When suitable | What must be controlled |
|---|---|---|
| **Task API** | Send commands or per-task statuses | Per-resource/action authz, idempotency, no excess raw returns. |
| **Scoped query API** | Partner views assigned jobs | Row/field/purpose/tenant/time rules, pagination, rate limits. |
| **Event/webhook** | Need updates when an event occurs | Minimal DTO, retries, signatures/auth, replay, payload lifecycle. |
| **Batch file** | Partner needs approved dataset ingestion | Pre-export projection, recipient binding, expiry, audit, copy deletion. |
| **Aggregate report** | Only contract/SLA figures needed | Small-group risks, differencing, release level, filter permissions. |
| **Portal** | Partner staff need controlled lookup | Individual identity, RBAC/ABAC, download/clipboard, sessions, exports. |

"Password-encrypted ZIP" does not mean minimized: all raw information can still be extracted by anyone holding the key.

## 12. Webhooks and events: never transmit full entities

Event-driven integrations tempt teams to publish full customer/order objects so "consumers take what they need." This is an anti-pattern when a partner needs only a small slice.

### Minimal event example

~~~json
{
  "eventType": "DeliveryAssignmentChanged",
  "eventId": "evt-72a",
  "contractVersion": 2,
  "recipientRef": "carrier-A",
  "purposeRef": "DELIVERY_FULFILLMENT",
  "deliveryRef": "DLV-204",
  "newStatus": "ASSIGNED",
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

If the partner needs the address at pickup time, provide it via a separate endpoint enforcing active assignment checks. Do not broadcast contact details with every status event.

### Edge cases

- **Retry after assignment revocation:** verify timing and active permissions before replaying sensitive data.
- **DLQ holding payloads:** require TTL, restricted permissions, and deletion/minimization controls.
- **Webhook sent to wrong endpoint:** require identity binding, destination allowlist, and config-change controls.
- **Debugging events:** do not log raw customer entities to troubleshoot contract errors.
- **Legacy event versions:** consumers unaware of new labels or fields need safe fallbacks.

`eventId` and `deliveryRef` can also link records; do not assume metadata is automatically public.

## 13. Third-party SDKs, tracking, session replay, and embedded scripts

Not all sharing occurs from the backend. Embedding a third-party SDK or script in web/mobile apps lets the SDK access **screen content, browser info, user behavior, IP addresses, URLs, form inputs, device data, or credentials** depending on permissions and config.

| Data source | Over-collection pattern | Scope-reduction design |
|---|---|---|
| **Product analytics** | Auto-captures all inputs/clicks with email and phone | Send only selected events and non-identifying attributes. |
| **Session replay** | Records payment screens, ID forms, PII-bearing tickets | Mask/exclude sensitive areas, pause capture when needed, test real payloads. |
| **Error tracker** | Attaches full requests/responses, local storage, headers | Structured error codes, route templates, `correlationRef`, source scrubbing. |
| **Support widget** | Reads full profile when only opening a ticket | Issue support-session claims/fields with time-bounded permissions. |
| **Advertising SDK** | Receives conversions with cross-context identifiers | Separate purpose/permission assessment; avoid out-of-scope data sends. |
| **A/B testing** | Sends all account attributes for bucketing | Send only experiment group, feature flag, or needed outcome. |
| **Remote diagnostic SDK** | Captures traces with tokens or in-memory data | Limit access, duration, and log types. |

**Hiding emails in the UI via CSS does not stop SDKs from capturing data.** Inspect actual network calls and capture pipelines, including partner replay recordings and error data, within authorized bounds.

When using embedded SDKs, document **version, recipient, purpose, data fields, retention, onward transfers to SDK subproviders, opt-in/opt-out or lawful conditions where applicable**, and review triggers on SDK feature changes.

## 14. AI/OCR and analytics providers: never send raw content by default

An AI/OCR partner may ask for documents or chat transcripts to process. Yet **minimal inputs** depend strictly on the task:

- Document classification only: metadata or truncated content may suffice if accuracy meets needs.
- Extracting one field: prefer targeted crop/region over the entire document archive, if feasible.
- Summarizing tickets: select only in-scope tickets and fields; omit full customer profiles.
- Computing operational metrics: use aggregates rather than feeding raw records to models.
- Error debugging: use synthetic cases or approved samples, not full production logs.

Examine inputs, outputs, prompts/contexts, embeddings, caches, logs, labeling tools, checkpoints, backups, subproviders, and service-improvement data options. **Do not assume embeddings or hashed text are anonymous.**

When computation runs at third parties, specify **whether content is retained post-completion, staff processing scope, locations, deletion schedules, and evidence**. Marketing claims of "no training on customer data" do not automatically resolve retention or access across all subcomponents.

## 15. Onward sharing and subprocessor chains

A primary partner may hire subcontractors for storage, customer support, notifications, or processing. **Sharing scope must follow the entire recipient chain**, not stop at a contract with one legal entity.

### Processing chain matrix

| Party | Proposed purpose | Data potentially received | Required conditions |
|---|---|---|---|
| Source platform | Manage orders and customers | Business data per role | Govern SoR, classification, and policies. |
| Carrier A | Complete delivery | Scope-reduced delivery info | Assignment authz, expiration, and contract. |
| Carrier A route optimizer | Route optimization | Orders/coordinates only if needed, coarsened if possible | Subcontractor review; no purchase history. |
| Messaging subprocessor | Send delivery communications | Minimal number/channel and content, or relay API | No reuse; bounded permissions/retention. |
| Carrier A cloud hosting | Store operational system data | Datasets per storage role | Access controls, regions, backups, end-of-contract disposal. |

A new request may be valid for the primary partner yet **prohibited** from automatic forwarding to other vendors. Changing subprocessors, locations, or adding content-access capabilities must trigger re-evaluation within applicable policy and obligations.

**No fixed number of subprocessor tiers guarantees safety.** What matters is **knowing who can touch data, under what conditions, and how boundaries are enforced across the chain**.

### Reviewing cross-location data transfers

Storage locations and remote access from other countries/regions can trigger legal or contractual obligations. Record source, recipient, processing/storage locations, channels, and purpose; route to authorized specialists **under the actual applicable framework**. Never apply a blanket rule that all cross-border activity is either forbidden or permitted.

## 16. Transport security is necessary but insufficient

Third-party scope pairs **data minimization** with access controls and transit/receipt safeguards.

| Protection layer | Examples | What it cannot replace |
|---|---|---|
| **Authentication** | mTLS, signed requests, service identities, or approved mechanisms | Verifying a partner does not permit viewing every record. |
| **Authorization** | Field/row/action/purpose/tenant scoping | Overbroad permissions remain technically valid yet out of purpose. |
| **Transport security** | Encrypted channels, proper TLS configs | Payloads can still contain unneeded data. |
| **Encryption at rest** | Protecting target stores, key management | Recipients can still read everything once decrypted. |
| **Tokenization** | Scoped contact tokens or relay references | Stable tokens can still link users. |
| **Masking/redaction** | Returning only display-needed portions | Originals may persist in other systems. |
| **DLP/egress review** | Blocking exports outside approved schemas/categories | Does not replace necessity and resource authorization. |
| **Audit/monitoring** | Logging actor, purpose, `policyRef`, and outcome | Never log raw payloads just to monitor. |
| **Agreement/contract controls** | Purpose, sub-rights, expiry handling, accountability | Does not automatically enforce allowlists or API revocations. |

**Do not treat API keys as permanent access badges.** Manage owners, permission scopes, secret lifecycles, recipient changes, and revocation. An API access token is not **data tokenization**, and holding an access token does not grant access to a specific `deliveryRef`.

## 17. Time-bounded access and sharing revocation

Scope must evolve with the business lifecycle: order assigned, order completed, partner reassigned, contract terminated, or purpose ended.

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: Purpose, recipient, fields, terms approved
    PROPOSED --> REJECTED: Insufficient basis / out of scope
    APPROVED --> ACTIVE: Technical enforcement verified
    ACTIVE --> REVIEW_REQUIRED: Field, purpose, subprocessor changed
    REVIEW_REQUIRED --> ACTIVE: Re-approved and redeployed
    ACTIVE --> REVOKED: Assignment/contract ended or incident
    ACTIVE --> EXPIRED: Access window ended
    REVOKED --> DISPOSITION_PENDING: Reconcile received copies
    EXPIRED --> DISPOSITION_PENDING: Reconcile received copies
    DISPOSITION_PENDING --> RETAINED_UNDER_VALID_HOLD: Applicable obligation/hold exists
    RETAINED_UNDER_VALID_HOLD --> DISPOSITION_PENDING: Review when condition ends
    DISPOSITION_PENDING --> CLOSED: Disposition/exceptions and evidence complete
    REJECTED --> [*]
    CLOSED --> [*]
~~~

**Revoking API read permissions does not equal deleting shared data**. The partner may have stored received copies and must dispose of them per agreements, obligations, and policies. Track both:

1. **Access revocation:** disable grants, keys, tokens, portal roles, webhooks, endpoints, and export jobs within scope.
2. **Data disposition:** return, delete, transform, restrict access, or retain portions under valid obligations; record status and evidence for each copy.

If a task transfers to another partner, ensure the former partner's permissions cannot access new information. For already emitted events or queues, determine whether unconsumed messages require special handling.

## 18. Retention, deletion, and backups at third parties

**Sensitivity labels do not set retention periods.** Partners may retain certain records under verified obligations, whereas temporary task data should be disposed of once the purpose ends. Policies must separate:

| Data copy | Potential purpose | Lifecycle to assess |
|---|---|---|
| **Copy at SoR** | Transaction operations | Per source purpose and retention class. |
| **Sent payload** | Complete partner task | Period still needed, copies, and recipients. |
| **Partner primary-system store** | Serve task or separate obligations | Retention trigger, permissions, return/deletion method. |
| **Webhook retry/DLQ** | Retry on failure | TTL, replay scope; block replays post-revocation if invalid. |
| **Cache, search index, staging** | Optimize access or temp processing | Invalidation, cleanup, avoid unneeded plaintext. |
| **Audits on both sides** | Prove actions, investigate incidents | Required metadata; avoid default logging of request bodies/raw files. |
| **Backups/immutable snapshots** | Recovery in partner environment | Expiration schedule, restore rights, selective-deletion limits, exceptions. |
| **Test/sandbox** | Integration testing | Prefer synthetic; no default production copying. |

### Evidence of post-purpose disposition

Request partners to report status per scope: source copy disposed, downstream processors notified, caches/indexes handled, backup lifecycle pending, exceptions under valid hold, verification date, and `decisionRef`. Returning **entire raw payloads** is unnecessary to prove deletion.

If backups do not support per-record deletion, document **technical limits, access restrictions, rotation schedules, and post-restore resurrection prevention**. Do not claim "deleted everywhere" after confirming only a primary copy was removed.

## 19. Incidents, misdirected sharing, or emergency revocation

A partner may receive out-of-scope data due to adapter bugs, misconfiguration, permissions, or manual errors. Base responses on evidence rather than assuming all data became public.

### Suggested response process

1. **Contain scope:** identify recipient, channel, timeframe, request/job, fields, record count, and classification.
2. **Stop ongoing flows:** halt exports/jobs, revoke affected grants or keys, restrict endpoints if needed.
3. **Preserve minimal evidence:** log references, policy version, masked traces; avoid re-distributing incident payloads.
4. **Assess impact:** who accessed, stored/forwarded, or created copies or downloaded files?
5. **Contact recipient via approved channels:** request quarantine, usage restriction, scope confirmation, and appropriate disposition.
6. **Engage specialist duties:** security, legal, privacy, owner, and reporting duties where applicable.
7. **Remediate:** fix row/field filters, authz, webhooks, logging, contracts, and created copies.
8. **Verify:** regression tests, reconciliation, change review, and close incident with sufficient evidence.

Do not resend the full list asking the partner to "check if you got it by mistake" when manifests, fingerprints, or safer references work. Do not treat a partner's "deleted" reply as absolute technical proof without assessing sufficiency of confirmation.

## 20. Reconciling live effectiveness: policies do not live only in docs

Scope statements in contracts must be verified against **production configurations** and actual receiving paths.

| Item to verify | Appropriate verification |
|---|---|
| **Identity binding** | Every partner credential binds to exact recipient/tenant and owner. |
| **Row scope** | Cannot fetch orders outside assignments, including detail endpoints and exports. |
| **Field scope** | Actual payloads contain no out-of-allowlist fields, even new source schema fields. |
| **Purpose scope** | Delivery tokens cannot query marketing/customer history. |
| **Time scope** | Access expires when task/contract ends, including old credentials. |
| **Onward recipients** | Subprocessor lists, paths, and changes are reviewed. |
| **Observability** | Logs/traces/SDKs do not re-capture fields filtered from payloads. |
| **Disposition** | Statuses confirmed across sources, caches, indexes, backups, and targets. |
| **Version alignment** | Gateways, APIs, SDKs, and adapters run approved policy/contract versions. |

Technical evidence collection includes automated tests with fake/synthetic partners, inspecting masked request payloads, contract testing, testing permissions with test identities, simulating revocations, and reconciling sharing reports by `policyRef`. Perform steps within authorized boundaries; never scan partner environments without agreement.

## 21. Third-party scope test suite

| Scenario | Expected result |
|---|---|
| Carrier A lists orders assigned to Carrier B | Receives zero records outside its assigned scope. |
| Carrier A guesses another customer's `deliveryRef` | Detail endpoint denies via row/resource authorization. |
| Request adds `paymentDetails` field | Not accepted or emitted; contract rejects out-of-allowlist fields. |
| SoR adds new `identityDocument` field | Adapter does not auto-emit because allowlist is enforced. |
| Partner changes `purposeRef` from DELIVERY to MARKETING | Not granted access via client-asserted parameters. |
| API call after assignment ends | Read/update access revoked on time per policy. |
| Token/contact relay used across wrong tenant | Denied without revealing out-of-scope token existence. |
| Partner triggers bulk download when limited to API | Export denied or routed to separate approval workflow. |
| Failed upload/queue retry post-revocation | Sensitive payload not resent beyond active rights. |
| Adapter debug mode enabled | Logs contain no raw requests/responses or PII. |
| Analytics SDK auto-captures forms | Actually transmitted data holds no sensitive out-of-purpose fields. |
| AI partner changes subprocessor | Triggers reassessment prior to new data flow. |
| Recipient lacks support for new label version | Does not auto-downgrade classification or drop handling policy. |
| Data moves to a new region | Transfer/location and obligations reviewed pre-deployment. |
| CSV sent to wrong recipient | Can block subsequent steps, scope exposure, and handle incident. |
| Source record rectified or validly deleted | Appropriate update/deletion decision executed for recipient copies. |
| Backup restored after grant revoked | Does not reactivate grants or re-serve disposed data. |
| Portal shows masked phone | Frontend/SDK receives no unauthorized plaintext; reveals checked separately. |
| Sandbox data | Uses synthetic or approved samples, not default production copies. |
| Aggregated KPI shared externally | Small groups, overlapping queries, and identifiability reviewed. |

### Tracking metrics

- **Third-party inventory coverage:** share of partners/SDKs/exports with owner, purpose, data categories, and `policyRef`.
- **Excess field exposure:** count of sensitive out-of-allowlist fields still sent.
- **Recipient-scope violations:** blocked requests from cross-partner/cross-tenant/cross-purpose attempts.
- **Raw vs. minimized transfer:** raw fields/records sent before vs. after projection.
- **Bulk export activity:** file counts, recipients, expiration, and out-of-scope requests.
- **Expired grants:** access keys/portal accounts/callbacks still active post-expiry.
- **Onward-processing visibility:** share of subprocessors and locations with assessment records.
- **Copy lineage:** share of sent data traceable to recipients and related copies.
- **Deletion/revocation outcomes:** scopes disposed, unverified, or under exceptions/holds.
- **SDK capture drift:** SDKs adding unreviewed attributes/endpoints.
- **Policy-version mismatch:** adapters or consumers still running outdated contracts/rules.

Do not measure success solely by **count of signed contracts** or **APIs using TLS**. Show that **fields, records, recipients, and exposure durations genuinely decreased**.

## 22. Case study: bounding data for delivery and analytics partners

A retail platform integrates:

~~~text
order-service:
  orderRef, customerRef, receiverName, receiverPhone,
  deliveryAddress, regionCode, orderValue, paymentDetails,
  orderItems, createdAt, deliveryStatus

support-service:
  ticketRef, orderRef, customerMessage, attachmentRefs

carrier-partner-A:
  REST API currently receives full order object
  needs to generate shipping labels, update status
  has subcontractor sending messages to drivers

analytics-vendor-B:
  requests nightly CSV of orders + support tickets
  stated goal: on-time delivery rate statistics

website:
  uses third-party session-replay SDK and error tracker

current-observations:
  partner A has non-expiring API key
  partner B receives CSV with email, phone, customerMessage
  staging bucket lacks clear cleanup
  partner A wants to add new route-processing subprocessor
  sandbox receives production copy for integration tests
~~~

The integration team argues "partners signed NDAs and traffic uses HTTPS, so keep sending raw objects." The data owner requires scope reduction and evidence before expansion.

### Tasks

1. Build a **recipient–purpose–data matrix** for carrier A, analytics B, session replay, and error tracker.
2. Define **field allowlists and row rules** for carrier A's API, distinguishing fee estimation, active delivery, and reconciliation.
3. Propose how to **replace contact data with relays/tokens** where business workflows allow.
4. Design **aggregate outputs** for B and note small-group risks.
5. Identify changes requiring review when carrier A adds a **subprocessor** or processing region.
6. Design a **revocation/retention/deletion plan** for API keys, legacy CSVs, staging, logs, SDKs, backups, and sandboxes.
7. Propose **tests and metrics** proving no out-of-scope bypass paths remain.

### Reference solution guidance

**Task 1 – Categorizing recipients.** Carrier A needs assigned delivery data; analytics B needs aggregated KPIs; session replay needs only permitted UX data and should avoid sensitive forms; error tracker needs error events and technical metadata. Each needs purpose, owner, field scope, retention, and onward-recipient lists.

**Task 2 – APIs.** Fee estimation can use `regionCode` and weight/package type if needed; active delivery may need `receiverName`, delivery address, and a contact channel. Never send `paymentDetails`, purchase history, `supportMessage`, or attachments by default. Row policy binds orders to carrier A and verified tenant, with actions limited to assigned stages.

**Task 3 – Relays.** Use contact relays where feasible so drivers or messaging systems communicate without storing `receiverPhone` long-term. Gateways must validate action, purpose, and order state; tokens do not replace authorization.

**Task 4 – Aggregates.** Vendor B can receive week/region/order type alongside on-time counts and total order counts per KPI definitions. Define denominators, computation timing, and avoid small groups, rare filters, and multi-report comparisons inferring individuals. Do not send raw CSVs merely to run `GROUP BY` at the recipient.

**Task 5 – Subprocessors.** Adding a route optimizer requires knowing roles, purposes, fields, locations, access rights, retention, onward sharing, and contract terms. Do not grant the full order object just because carrier A has delivery rights.

**Task 6 – Lifecycle.** Reduce or delete legacy CSVs per retention/approved decisions; review staging buckets, logs, SDKs, backups, and sandboxes. Implement API key expiry/rotation, revoke when assignments end, verify partner copies, and log exceptions where backups lack selective deletion.

**Task 7 – Tests.** Use synthetic partner identities to test cross-tenant/cross-partner, unknown fields, cross-purpose tokens, direct object access, delayed webhooks/retries post-revocation, blocked bulk exports, SDK non-capture of inputs, and restores not reviving old permissions. Measure raw fields/records shared, authorized recipients, and remaining copies.

## 23. Mistakes to avoid

| Mistake | Why it is insufficient | Remedy |
|---|---|---|
| Signed NDA so send everything | Contracts do not prove every field is needed | Purpose/recipient/field/row matrix and enforcement. |
| Using HTTPS means data is minimal | Secure channels still transmit excess payloads | Filter via allowlists before sending. |
| Filtering by client-sent `partnerId` | Recipients or tenants can be spoofed | Bind identity from trusted authentication. |
| Filtering in portal UI suffices | APIs or exports still return raw data | Enforce at server/egress. |
| Partner needs one order so allow GET all orders | Row scope opened too widely | Per-resource and assignment authorization. |
| SDKs are not "data sharing" | Scripts can transmit content and IDs outward | Inventory SDKs; test capture and recipient/purpose. |
| Sending tokens means no personal data | Tokens can link and resolve via gateway | Token scope, permissions, retention, derived assessment. |
| Optional fields need no review | Recipients can still store or use them | Review necessity and policy/API versions. |
| Give analytics raw data to compute KPIs easily | Creates unneeded copies and access | Aggregate near source; share appropriate outputs only. |
| Restrict only the primary API | Webhooks, CSVs, portals, and debug can bypass | Control every egress channel. |
| Agreement with primary vendor suffices | Subprocessors extend the chain | Track and control onward sharing. |
| Revoking keys equals deleting data | Downloaded data persists in partner systems | Separate access revocation from data disposition. |
| Deleting main object deletes all copies | Caches, indexes, backups, sandboxes remain | Data map, lineage, reconciliation, exceptions. |
| Log full payloads to prove sharing | Creates new sensitive copies | Audit references, field sets, and outcomes. |
| Pick retention solely from labels | Labels state protection level, not duration | Base on purpose, record class, obligations, triggers. |
| Masked/aggregated data is always PUBLIC | Can still link or infer people | Evaluate separately by content and recipient. |

## 24. Self-assessment checklist

- Did I clearly state third-party scope by **recipient, purpose, resource, field, row, action, granularity, and time**?
- Were **APIs, webhooks, batch exports, portals, SDKs, logs, AI/OCR, and test sandboxes** inventoried as sharing paths?
- Does each recipient have an **owner, purpose, contract/approval reference, data categories, retention, and subprocessor list**?
- Did I perform a **field-by-field necessity test** before exposing full customer/order entities?
- Do APIs enforce **row-level authorization** by assignment/tenant and server-side field allowlists?
- Do permissions avoid relying on client-asserted `partnerId`, `purposeRef`, or scopes?
- When partners only need outcomes/actions, were **aggregates, status-only APIs, relays, and tokens** evaluated over raw data?
- Are **record reads, status updates, detail reads, file downloads, and bulk exports** separated in permissions?
- Do events/webhooks use minimal payloads and check **retries/DLQs/replays after grants expire**?
- Are SDKs and session replay prevented from **auto-capturing form inputs, PII, or secrets** out of purpose?
- Are purpose, recipients, storage, and copies assessed for **AI/OCR/analytics providers**?
- Are onward sharing and **subprocessors** reviewed when subcontractors or locations change?
- Are encryption, TLS, NDAs, and tokenization treated as **protection layers, not replacements for data minimization**?
- Are sharing lifetimes tied to **assignments, contracts, purposes, and approved decisions**?
- On revocation, is **stopping API permissions** distinguished from **handling received data**?
- Is there a data map for **logs, caches, indexes, staging, CSVs, backups, tests, and onward recipients**?
- Are retention and deletion based on **purpose, record type, obligations, and start triggers**?
- Can systems record **PARTIAL/UNKNOWN** when partner copies remain unverified?
- Do tests cover **cross-tenant, field over-sharing, direct object access, bulk exports, policy drift, restores, and SDK capture**?
- Do metrics prove **sensitive fields/records/recipients decreased**, rather than merely counting written policies?

**Expected learning outcome:** learners can design third-party data sharing scopes aligned to each purpose and recipient, construct field/record/action/time matrices, implement allowlists and row-level authorization at egress points, prioritize task APIs, tokenization, or aggregates when sufficient, govern subprocessor chains and SDKs, and manage versions, permission revocation, retention, deletion, and verification of copies across logs, caches, backups, exports, and test environments.
