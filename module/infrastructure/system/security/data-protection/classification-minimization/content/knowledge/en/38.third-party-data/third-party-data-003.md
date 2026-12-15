# Minimum shared fields: Share only the data fields third parties actually need

> **Chapter:** Third-party  
> **Topic:** Minimum shared fields  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scope. Learners apply masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

## Learning objectives

After this lesson, learners can:

1. Explain the concept of **minimum shared fields** when sharing data with vendors, partners, service providers, processors/subprocessors, SaaS systems, and receiving organizations.
2. Build a **recipient × purpose × operation × field/row × precision × retention** matrix to justify why each field is or is not included in a payload, file, or data share.
3. Distinguish **field minimization, record minimization, scope/purpose limitation, least privilege, masking, pseudonymization, aggregation, and deletion**; recognize the limits of each technique.
4. Inventory sources, classify sensitivity, identify data owners, data subjects, and transfer paths via API, webhook, batch CSV, object storage, dashboard, AI tool, or cloud data share.
5. Design a **data-sharing contract with an explicit allowlist**, schema/version, recipient identifier, purpose, source owner, classification, and time limit.
6. Reduce risks from **linkable identifiers, free text, exact timestamps, location, nested objects, document metadata, signed URLs, event headers, and logs**.
7. Build a **producer-side projection** layer, tenant/record-level permissions, recipient validation gateways, and onward-sharing controls rather than relying on recipients to drop extra fields themselves.
8. Analyze needs for **notification, order fulfillment, delivery tracking, payment reconciliation, OCR, analytics, support escalation, and AI integration** to choose appropriate fields instead of emitting full entities.
9. Design **SQL views/row filters, Java/Spring Boot DTOs, JSON Schemas, and policy-as-code** as implementation frameworks; understand what illustrative code does not yet prove.
10. Verify field-level exposure on **actually serialized data, network, storage, caches, retries/DLQs, logs, exports, and third-party copies**, along with retention, revocation, correction, and deletion.
11. Review **schema changes, vendor changes, contract amendments, and exceptions** with the data owner/purpose before expanding field sets.
12. Build test suites and **APPROVED → ENFORCED → VERIFIED** evidence, never mistaking a share command for proof that all copies are controlled.

## 1. What is minimum shared fields?

**Minimum shared fields** is the principle of sending a third party only **the data fields and level of detail actually needed to complete an approved processing purpose**. "Minimum" does not mean stripping fields until the job cannot be done; it means every retained field must have a **clear business justification, owner, recipient scope, and processing duration**.

Suppose a delivery platform stores:

~~~text
OrderEntity:
  tenantRef
  orderRef
  customerRef
  recipientName
  recipientPhone
  recipientEmail
  deliveryAddress
  deliveryNote
  paymentReference
  totalAmount
  status
  estimatedDeliveryWindow
  deliveredAt
  proofOfDeliveryDocumentRef
  internalFraudScore
  supportTicketNotes
~~~

A partner providing only a status-tracking dashboard **does not need** `recipientPhone`, `deliveryAddress`, `internalFraudScore`, or `supportTicketNotes`. A good webhook might contain only:

~~~json
{
  "eventType": "DeliveryStatusChanged",
  "partnerShipmentRef": "PARTNER-SYN-SHIP-041",
  "status": "DELIVERED",
  "statusUpdatedAt": "2026-11-30T09:00:00Z"
}
~~~

All values are synthetic. `partnerShipmentRef` is a recipient-specific reference and is not automatically considered anonymous; if a mapping exists, it can still link back to a person or order.

Conversely, sending the entire `OrderEntity` and asking the vendor to "only use status" **fails minimization**: excess data has already crossed the trust boundary and can be written to the vendor's logs, retry queues, backups, or analytics systems.

### 1.1. Reduce across multiple dimensions, not just column count

| Dimension | Check question | Expected outcome |
| --- | --- | --- |
| **Field** | Is every column genuinely needed? | Explicit allowed fields |
| **Record** | Are only in-scope orders/customers sent? | Tenant/record-level selection |
| **Granularity** | Is full address needed or just zone? | Coarse value when sufficient |
| **Time** | Is long history needed or current state? | Time-window limitation |
| **Frequency** | Snapshot every minute or only on state change? | Event-driven/periodic matching need |
| **Recipient** | Who is actually authorized to receive? | Named/workload-specific identity |
| **Purpose** | Reused for analytics/AI out of purpose? | Purpose-bound processing |
| **Copies** | Is raw data needed in DLQ/logs/backups? | Restricted/minimized derivatives |
| **Access duration** | How long is the grant active? | Scoped expiry/review |
| **Retention** | When does the recipient stop storing/processing? | Contract/lifecycle tracking |

A payload with only three columns that sends **every record of every tenant** still violates minimization goals. A payload with just one `objectRef` where that object is a full PDF and a signed download URL can still create massive exposure.

### 1.2. Reducing bytes does not automatically reduce risk

A short `accessToken` of a few dozen characters can be more sensitive than 100 rows of public status. A hashed identifier can enable joining across multiple datasets. Classify by **content, usage capability, linkability, purpose, and threat model**, not by byte size alone.

## 2. Who is a third party in a data-sharing flow?

In modern architectures, a recipient may be:

- An email/SMS/notification provider.
- A delivery partner, payment reconciliation partner, customer support partner, or survey partner.
- A SaaS CRM, helpdesk, or marketing platform.
- An OCR/AI inference provider, cloud analytics service, or fraud service.
- Managed hosting/infrastructure, cloud storage, or monitoring service.
- Contractors, software developers, or audit specialists.
- A subprocessor engaged further down by a vendor.
- Another corporate entity within the same group across a **different authorization/purpose or trust boundary**.
- An internal service sharing privileges across many tenants and granted more data than necessary.

Terms like **controller, processor, service provider, vendor, subprocessor** carry contractual/legal meanings that vary by context and legal system. This lesson does not assign legal roles to any organization; before sharing, you must **determine actual roles and responsibilities** under applicable contracts and policies.

### 2.1. One company can hold multiple recipient roles

A SaaS vendor may provide **transactional email** while also selling **marketing analytics**. Approving the vendor for email sending does not permit routing data into marketing systems or model training. Approvals must bind **service, purpose, data fields, recipient components, and onward transfers**, not just vendor name.

### 2.2. Every endpoint and integration is a data path

One vendor may receive data via API, webhook, batch upload, and support tickets. Using the same provider does not mean endpoints, regions, storage, and retention are identical. You must inventory **actual recipient service/account/project/region/subprocessor**.

### 2.3. Both internal and external flows need minimization

A low-privilege internal service may not need the entire `CustomerEntity`. When crossing domains, organizations, or tenants, risk rises, requiring clear **purpose and recipient-specific projections** directly at the producer.

## 3. Why make field-level decisions instead of "sharing tables"?

A business data table is designed to serve multiple workflows, not to be exported intact to every vendor.

| Practice | Risk | Alternative |
| --- | --- | --- |
| Serialize entire `OrderEntity` | Passive field expansion, nested relationships | DTO with explicit allowed fields |
| `SELECT *` then export CSV | New columns silently enter export | Explicit SQL view/column list |
| Send entire PDF | Hidden metadata/OCR/attachments | Redacted/extracted proof subset |
| Send address to status dashboard | Out of purpose | Zone/status or omit address |
| Send phone to every notification consumer | Every consumer holds contact copies | Restricted contact lookup at authorized service |
| Reuse raw `customerId` across vendors | Cross-vendor correlation | Recipient-scoped opaque reference when appropriate |
| Give vendor `SELECT` account on table | Broad access, bulk export | Read-only scoped view/API |
| Keep snapshots indefinitely at vendor | Exceeds processing lifecycle | Retention + disposal contract and evidence |
| Grant access to whole SaaS workspace | Uncontracted recipients | Named recipients and effective ACL checks |

### 3.1. "The recipient has security obligations" is not enough

Security clauses, encryption, and IAM are useful, yet **do not answer whether the field needed to be sent**. A recipient holding less data has **less data to accidentally log, copy, leak, or misuse**.

### 3.2. Producer is responsible before emitting

Consumer-side filtering reduces data only **after receipt**; it does not undo data having traversed the wire, API gateway, broker, or vendor edge. Minimization should happen at the **source or egress boundary before crossing the trust boundary**.

## 4. Threat model for excessive data sharing

| Risk | Hypothetical example | Core control |
| --- | --- | --- |
| Over-sharing fields | Sending phone in status webhook | Field allowlist/DTO |
| Over-sharing rows | Partner A receives tenant B's orders | Trusted tenant/resource checks |
| Over-precise data | Dashboard receives second-by-second GPS | Coarsen/bucket/aggregate |
| Identifier correlation | Same `customerId` used across vendors | Recipient-scoped reference |
| Free-text leakage | Notes contain names, ID numbers, health info | Omit/scan/redact per purpose |
| Nested object expansion | Serializer auto-includes Customer/Payment | Explicit projection and schema diff |
| Hidden document content | PDF redacts image but text layer remains | Content/metadata verification |
| URL capability leakage | Signed PDF URL in webhook/log | Opaque ref + authenticated fetch |
| API field drift | New sensitive column silently appears | Deny unknown + release gate |
| Query bypass | Read-only vendor role still `SELECT`s table | Least privilege/effective tests |
| Unapproved onward processing | Vendor sends data to AI provider | Subprocessor/transfer approval |
| Data residency drift | Replicas/logs in out-of-policy region | End-to-end location review |
| Retention drift | Vendor keeps export after purpose ends | Copy inventory, deletion/review |
| Bulk extraction | Vendor can list/download all records | Row/action/bulk limits |
| Logs/traces | API error prints full request JSON | Metadata-only telemetry |
| DLQ/retry | Retries full raw payload repeatedly | Minimal messages, restricted copies |
| Backup restore | Deleted data returns | Current decision ledger/restore gate |
| Misclassification | Unlabeled treated as Public | Restrict/review unknown category |
| Inference | Status+timestamp+zone identifies a person | Linkability/inference review |
| Privileged operator | Vendor admin can view raw payloads | Privileged access/audit and contract |

**Each risk needs a concrete enforcement path and verifiable evidence**. A policy saying "never share PII" is insufficient if payloads contain linkable data while taxonomies only check for phone/email fields.

## 5. Starting with source inventory and classification

Before writing integration code, build an authoritative **data inventory**:

| Attribute | Meaning |
| --- | --- |
| `sourceAssetRef` | Source table/file/topic/field |
| `dataOwnerRef` | Person authorized to approve purpose and sharing |
| `fieldCategoryRefs` | Contact, identity, location, payment, operational, free text |
| `classificationRef` | Protection level per approved taxonomy |
| `sourceTenant/recordScope` | Owner and permitted records |
| `purposeRef` | Business purpose of the share |
| `recipientServiceRef` | Exact recipient endpoint/account/workload |
| `allowedOperations` | View, update, process, download, export, forward |
| `precisionPolicy` | Permitted granularity of values |
| `retention/holdRef` | Lifecycle and preservation exceptions |
| `transformationRef` | Masking/aggregation/tokenization/redaction |
| `lawful/contractual reviewRef` | Decision per applicable requirements |
| `verificationEvidenceRef` | Enforcement and verification results |

Even refs can be metadata linkable to subjects. Do not make the entire catalog public, log raw customer data, or treat column names as classification proof.

### 5.1. Nominal "business" fields can still be sensitive

A `shipmentRef`, unique invoice ID, IP, exact timestamp, or `deliveryZone` may allow joining with external datasets. Assess **direct/indirect identification**, rather than relying on whether a field name contains "personal."

### 5.2. Input and output classification

A source labeled Restricted does not mean every projection stays Restricted at the same level, yet **neither does it automatically drop to Public** by omitting name/phone. Evaluate outputs by **remaining fields, rarity, recipient, re-identification risk, and recoverability of raw information**.

### 5.3. When label is unknown, do not auto-allow

Extensible JSON fields like `metadata`, `notes`, `customFields`, or `debug` often lack taxonomy. Until verified, **do not share / review / convert into explicit approved fields** rather than treating unknown as "non-sensitive."

## 6. Practical method: Recipient–Purpose–Field Decision

To decide the minimum set, build a matrix for each **recipient × purpose** pair:

1. **Recipient:** which specific organization/service/account?
2. **Business task:** what task must the recipient complete?
3. **Output/decision:** what information does that task require?
4. **Minimum fields:** which fields accomplish the task accurately?
5. **Data rows:** which rows belong to the authorized scope?
6. **Granularity:** what precision suffices (full address, zone, country)?
7. Can **derived values, tokens, intents, statuses, yes/no** replace raw data?
8. Does the recipient need **history** or only current state?
9. How long is access and copy retention needed?
10. May the recipient **read, modify, reshare, train models, export**?
11. Where are **approvals and enforcement points** for these rules?
12. Can **negative tests** prove excess data is not emitted?

### 6.1. Sample decision record

~~~json
{
  "decisionRef": "SHARE-DECISION-SYN-041",
  "recipientRef": "PARTNER-STATUS-SERVICE",
  "purposeRef": "delivery_status_notification",
  "sourceAssetRef": "DELIVERY_ORDERS",
  "tenantScopeRef": "SYN-TENANT-A",
  "fieldDecision": {
    "allowed": [
      "partnerShipmentRef",
      "status",
      "statusUpdatedAt"
    ],
    "denied": [
      "recipientName",
      "recipientPhone",
      "deliveryAddress",
      "deliveryNote",
      "paymentReference",
      "internalFraudScore"
    ]
  },
  "rowScopeRef": "APPROVED_PARTNER_SHIPMENTS",
  "precisionRef": "STATUS_TIMESTAMP_SECONDS",
  "allowedOperations": ["NOTIFY_STATUS"],
  "retentionPolicyRef": "PARTNER_STATUS_LIFECYCLE",
  "policyVersion": "MIN-SHARE-V5"
}
~~~

This is a **synthetic illustration**, not an authorization token or any specific vendor's JSON schema. `fieldDecision.denied` is review documentation; **enforcement must rely on allowlists**, not forbidden-field lists alone.

### 6.2. Technically required fields may be needed

For example, a provider may require `destinationRef` for routing; if recipients use different routing tools, this field might be needed. Still ask why an **opaque recipient-scoped alias** cannot be provided or routing handled in a trusted gateway. "The vendor's API requires it" is a technical constraint to verify, **not a blank check to send every field the vendor asks for**.

### 6.3. One field, different purposes

Phone may be needed for SMS delivery in a notification processor, yet unnecessary in shipping analytics. A field justified in one integration **must not automatically be emitted to every integration**.

## 7. Example matrix for a delivery system

| Field | Direct delivery (courier) | Partner status dashboard | Payment/reconciliation | AI report summarization | Notes |
| --- | --- | --- | --- | --- | --- |
| Recipient name | May be needed during assigned shift | No | No | No | Review per workflow |
| Phone | May be needed, timebound | No | Usually no | No | Better via contact gateway |
| Full delivery address | May be needed for delivery | No | No | No | Keep out of analytics |
| Delivery zone | May suffice for dispatch | Maybe not | No | Aggregate/coarse | Still potentially linkable |
| Internal OrderRef | Limit when unneeded | Should not be raw | Internal reconciliation with mapping | No if aggregate suffices | Use partner-specific alias |
| PartnerShipmentRef | Maybe | Yes | Yes if contract mapping | No | Opaque is not automatically anonymous |
| Order status | Yes | Yes | May need distinct payment state | Aggregate | Contract-defined enum names |
| Exact deliveredAt | May be needed | Can use time band | May need for reconciliation | Time bucket | Avoid unnecessary precision |
| Total amount | Not for status-only | No | Yes if transactional | Aggregate | Separate currency/tax requirements |
| Payment token | No | No | Only specialized authorized workflow | No | Do not overshare |
| Delivery note | Only if task requires | No | No | No | High-risk free text |
| Proof PDF | Limit per case | No | Maybe proofRef only | No | PDFs have metadata/attachments |
| Internal fraud score | No | No | Not by default | Review separately | Sensitive internal inference |
| CustomerSupportNotes | No | No | No | No | Exclude from general integrations |

**The matrix above is purely illustrative**, not determining who holds legal or contractual authority. A courier may need an address during delivery yet lose access once the task ends; a payment processor needs fields for payment operations, which does not equate to receiving the complete `OrderEntity`.

### 7.1. Separate required fields from "nice to have"

Each field should carry one of the decisions **REQUIRED / DERIVED / OPTIONAL_WITH_APPROVAL / FORBIDDEN / UNKNOWN_NEEDS_REVIEW**. Do not turn optional into "send everything just in case the partner wants it later."

### 7.2. Data must be accurate enough to operate

Stripping amount/currency from a transaction needing reconciliation can cause business failures. Minimum shared fields is not minimum bytes at all costs; **accuracy and contractual fitness for purpose** must be preserved.

## 8. Data-sharing graph: Source → egress → recipient → copies

~~~mermaid
flowchart LR
    A[(Source of truth)] --> B[Trusted classification and ownership]
    A --> C[Recipient-specific projection]
    B --> C
    C --> D[Policy decision and authorization]
    D --> E[API / webhook / file export]
    E --> F[Approved third-party service]
    F --> G[Third-party operational store]
    F --> H[Logs / queue / retry]
    F --> I[Subprocessor / backup]
    J[Access and disposition ledger] --> D
    J --> F
    K[Verification / DLP / audit] --> E
    K --> G
~~~

Inventory not only **source files and outbound payloads**, but also:

- Outbox/event broker and sender-side retries/DLQs.
- API gateway logs, APM traces, metrics labels, and error handling.
- Object storage, signed URLs, CDNs, browser caches, and exports.
- Vendor ingestion queues, logs, backups, and analytics.
- Subprocessors, data residency, onward sharing, and vendor exit.
- Older payload/schema versions still sitting in archives.
- Data subject correction, deletion, retention/hold, and restore paths.

### 8.1. Actual data paths matter more than ideal diagrams

If docs say status-only yet the app still calls `JSON.stringify(order)` or `SELECT *`, field minimization is not applied. Inspect **actual bytes and effective permissions**.

### 8.2. Every data transformation is an asset with a lifecycle

A projected CSV, materialized view, partner-specific reference table, OCR text, or BI extract can become a **separate copy**, requiring classification, access, retention, and deletion controls. Do not treat a projection as invisible just because it has "few fields."

## 9. Contract-first: Define allowed fields before coding

A minimal data-sharing contract should contain:

| Component | Explanation |
| --- | --- |
| `contractRef/version` | Identifier and version of the contract |
| `sourceOwnerRef` | Person accountable for source data |
| `recipientRef/service` | Exact recipient |
| `approvedPurposeRef` | Permitted task |
| `schema/allowedFields` | List of fields permitted to be sent |
| `fieldTransformations` | Coarsen/mask/tokenize/redact if needed |
| `rowScope` | Permitted tenants/records/events |
| `permittedOperations` | Read/process/retain/export/reshare within scope |
| `classification decision` | Data categories and output risk |
| `technical endpoint/identity` | Workload credential, URL host, region |
| `retention/deletion obligations` | When to stop processing, delete/return data |
| `onwardTransferPolicy` | Subprocessor/third-party sharing |
| `audit/evidenceRef` | What can be verified |
| `review/change triggers` | Field, region, vendor, model, or purpose changes |
| `exceptionRef` | Time-bounded special approval, if any |

### 9.1. Data contracts and legal agreements

A **technical data contract** aligns producer/consumer on schemas and permissions. A **commercial/privacy/data-processing agreement** defines responsibilities, lawful basis, security, subprocessors, retention, and individual rights handling under applicable law/contract. Both layers must align yet **do not replace one another**; no JSON Schema proves legal obligations are satisfied.

### 9.2. Schema is an executable identity

If a contract lists `allowedFields` while a serializer uses reflection across the entire DTO/entity, the contract is merely documentation. Validators/mappers/CI tests are needed to **block unknown fields and prove actual payloads**.

### 9.3. Do not assume old fields remain allowed forever

A V1 contract for status may be reasonable. If V2 adds `recipientEmail` for marketing, that is a **new purpose and field**, requiring re-review of recipient, lawful/contractual context, retention, and egress—not just a version bump because the schema is backward-compatible.

## 10. API/Webhook: Recipient-specific projection at egress

An integration should not emit raw JPA `OrderEntity` objects:

~~~text
Bad:
  POST /partner-events
  body: fullOrderEntity

Better:
  source record
     -> recipient policy
     -> approved projection DTO
     -> schema validation
     -> authenticated partner endpoint
~~~

### 10.1. Sample JSON webhook suitable for status

~~~json
{
  "eventId": "PARTNER-EVT-SYN-041",
  "type": "DeliveryStatusChanged",
  "partnerShipmentRef": "PARTNER-SHIP-SYN-041",
  "status": "DELIVERED",
  "statusTime": "2026-11-30T09:00:00Z"
}
~~~

**Absent:** phone, email, address, delivery note, payment details, raw evidence URL, unbounded metadata, or `internalFraudScore`. `eventId` can also be recipient-scoped if cross-vendor correlation is a risk.

### 10.2. Row scope and object ownership

A status-only webhook sending **all orders across all tenants** is still wrong. The producer must verify **authoritative partner-to-tenant/asset mapping** before selecting rows. Never trust `tenantRef` passed by a client or URL path as authorization.

### 10.3. Do not attach full entities to error metadata

Webhook retries can dump `requestBody` into queues/traces; at that moment, excess data becomes another copy. Errors should log `eventRef`, `partnerRef`, status code, retry count, and sanitized error category, omitting customer profiles.

### 10.4. Partner ACK limits

An HTTP 200/202 from a recipient is only a protocol result. It **does not prove data is deleted on time, not forwarded, or not stored in backups**. Evidence must distinguish **submitted, delivered, applied, revoked, disposed** per target.

## 11. Batch CSV, XLSX, JSON exports: Fixed column and row lists

Batch exports are a common leak path: a `SELECT *` query drops a raw file onto SFTP/object storage/SaaS folders or sends it via email.

### 11.1. Illustrative data export manifest

~~~yaml
exportContractRef: PARTNER-STATUS-DAILY-V2
ownerRef: DELIVERY-DATA-OWNER
recipientRef: APPROVED-STATUS-PARTNER
purposeRef: delivery_status_reconciliation
sourceRef: DELIVERY_ORDERS
approvedColumns:
  - partnerShipmentRef
  - status
  - statusDate
forbiddenColumns:
  - recipientPhone
  - deliveryAddress
  - deliveryNote
  - customerSupportNotes
rowScopeRef: APPROVED_PARTNER_SHIPMENTS
timeWindowRef: RECONCILIATION_WINDOW
format: csv
classificationDecisionRef: PARTNER-STATUS-CLASS-V2
retentionPolicyRef: PARTNER-FILE-LIFECYCLE
exportLocationRef: APPROVED_PRIVATE_DELIVERY
auditPolicyRef: METADATA_ONLY
~~~

This is a **synthetic sample**; real CSV pipelines must check **headers, field count, row predicates, delimiter/quote escaping, encoding, file metadata, and recipient ACL**.

### 11.2. Exports must not derive column names dynamically

New columns added to a table can slip into files if using `SELECT *` or object-spread serializers. Use **explicit projections**, schema checks, and file content validation. Even if the recipient uses only three columns, extra columns in the file still constitute disclosure.

### 11.3. Files contain additional data layers

XLSX files can hold **hidden sheets, comments, formulas, data connections, metadata**; PDFs contain text layers/attachments; ZIPs contain hidden files or paths. Do not judge solely by what a UI preview renders.

### 11.4. CSV formula injection and recipient protection

User-entered text starting with special characters may be interpreted as formulas by spreadsheet tools depending on the application. When CSV exports are opened in spreadsheets, escape/neutralize appropriately for the recipient environment and test in practice. Reducing fields also shrinks the **free-text attack surface**, though it does not replace output-encoding controls.

### 11.5. One-time exports are still copies

A file placed in a private bucket can be downloaded and stored locally by the partner. You need **delivery inventory, object expiry, recipient retention contracts, and evidence**, rather than relying entirely on link expiry.

## 12. Documents, images, OCR, and free text: Not just reducing JSON fields

A payload may contain only `documentRef`, yet the target file holds many unnecessary fields. For instance, a proof-of-delivery PDF might contain recipient name, signature, GPS coordinates, photo, camera metadata, notes, and OCR text.

### 12.1. Alternatives to raw documents

| Recipient purpose | Potentially sufficient data | Do not send by default |
| --- | --- | --- |
| Confirm delivery | Delivered yes/no and coarse time | Full signed PDF |
| Dispute review | Redacted case-specific proof | All orders' dossiers |
| Evaluate OCR quality | Synthetic/truncated document | Real ID/health records |
| Evidence statistics | Count/availability flag | Document bytes/text |
| Authorized case audit | Approved version via viewer | Public signed URL |
| AI classification | Minimal extracted features | Unreviewed raw prompt/PDF |

### 12.2. Redaction must check derivatives

Blacking out an image in a PDF does not reliably erase **text layers, attachments, annotations, EXIF, QR codes, thumbnails, search indexes, or previous versions**. Test actual bytes and downstream OCR/extraction outputs; lower classification only with evidence.

### 12.3. Free text is hard to classify

Customer notes can unexpectedly hold phones, locations, financial, or health details. If a vendor only needs delivery status, choose **omit free-text field** before considering DLP. When sharing is mandatory, apply **purpose review, sanitization, content scanning aware of false negatives, human review when appropriate, and separate retention**.

### 12.4. Opaque documentRef does not grant permissions

Recipients must call an **authenticated gateway** verifying actor, tenant, purpose, document version, and lifecycle. Do not embed raw signed URLs as long-lived `documentRef` values across buses or multi-subscriber dashboards.

## 13. Identifiers and linkable data: Look beyond phone/email

Fields without personal names can still link back to individuals:

- `OrderRef`, `shipmentRef`, `invoiceRef`, `customerRef`.
- IP address, `deviceRef`, advertising identifier, browser fingerprint.
- GPS, rare delivery zones, exact locations.
- Exact timestamps combined with rare statuses or area addresses.
- Document hashes, image fingerprints, tracking IDs.
- Partner-provided user keys joinable back.
- Long-lived pseudonymized tokens shared across multiple recipients.

### 13.1. Recipient-scoped references

One pattern is:

~~~text
Internal source:
  internalOrderRef = ORDER-SYN-A-041

Partner A sees:
  partnerOrderRef = PA-SYN-001

Partner B sees:
  partnerOrderRef = PB-SYN-079

Trusted mapping:
  (recipientRef, partnerOrderRef)
    -> internalOrderRef, tenantRef, purposeRef
~~~

This reduces cross-recipient joinability, yet the mapping itself is a **sensitive asset** needing ACLs, encryption, retention, and key rotation. Avoid simple reversible patterns or IDs derived from raw phones/emails if limiting correlation.

### 13.2. HMAC/tokenization and limits

Secret-keyed HMAC, tokenization vaults, or random surrogates can help depending on risk, yet do not equal anonymization. Remaining risks: **key leakage, online lookup oracles, collisions, mapping compromise, stable patterns, and auxiliary information**.

### 13.3. A tracking code can be personal data

If anyone holding the code can open a tracking page returning name/address, sharing the tracking code more broadly grants indirect access. Review **lookup endpoint authorization**, not only ID string randomness.

### 13.4. Sometimes raw identifiers are required

A recipient with an approved task for physical delivery may need **recipient name/address or phone**, depending on operations. Minimum does not mean an absolute ban; when raw data is needed, **restrict to the exact task, timeframe, records, and contact channel**, never reusing the same payload for analytics.

## 14. Reducing granularity: Exact values, bands, enums, and derived results

The same purpose can often be served by different data representations.

| Need | Overly precise data | Potentially sufficient form |
| --- | --- | --- |
| View delivery status | Full customer note/PDF | DELIVERED/IN_PROGRESS |
| Regional routing | Meter-level GPS | Zone/service area |
| Weekly reporting | Exact timestamp per order | Week/time bucket |
| Transaction threshold | Full amount and account data | Threshold flag if truly sufficient |
| Deduplication | Raw email/phone | Protected scoped token/hash |
| Eligible age check | Full date of birth | Eligibility result if appropriate |
| Document existence | Full PDF bytes | `EvidenceAvailable` boolean |
| Performance summary | Individual user events | Aggregate with inference review |
| OCR system | Full multi-page dossier | Relevant field/page in approved scope |
| AI classifier | Raw personal record | Derived features, synthetic examples if enough |

### 14.1. Derived results need accuracy and review

An `isEligible` boolean can reveal sensitive attributes depending on the use case. Derived values require evaluating **calculation method, error probability, invertibility, transparency, and data subject rights** per applicable requirements. Never treat derived outputs as Public by default.

### 14.2. Coarsening has trade-offs

Rounding exact timestamps to days may suffice for statistics yet break delivery-time reconciliation. Document **business tolerance** and verify the use case—never coarsen to the point of breaking accuracy.

### 14.3. Aggregation has small-group risks

If a zone has only one customer, `COUNT=1` combined with external information can expose that person's activity. Review **small cells, differencing across reports, repeated queries, auxiliary datasets, and recipient query freedom**; a single threshold alone does not guarantee privacy in all cases.

### 14.4. Transform before sharing

Prefer **select right rows/fields → transform/coarsen → validate output → egress**, rather than sending raw data expecting the recipient to transform it. If transformation needs raw data, keep raw data inside a **trusted processing boundary** with proper permissions and retention.

## 15. Field allowlist: Default-deny instead of blacklists or SELECT *

A blacklist only names fields known to be dangerous. When a schema adds `medicalNote` or `newPaymentToken`, the new field may miss the blacklist and silently appear in JSON.

### 15.1. Explicit projection

~~~text
Wrong:
  payload = serialize(orderEntity)
  remove payload.recipientPhone if detected

Better:
  payload = {
    partnerShipmentRef: approvedAlias,
    status: approvedStatus,
    statusTime: approvedTime
  }
  validate_exact_schema(payload)
~~~

### 15.2. Do not let clients pick fields without policy

GraphQL, REST sparse fieldsets, or SQL-style queries let consumers request arbitrary fields. Support field selection only when the API **enforces permissions by user/tenant/purpose/field**, never letting callers pass `fields=*` to pull the full entity.

### 15.3. Unknown schemas and nested maps

Keys like `customFields`, `additionalData`, `metadata`, or `extensions` can carry entirely new PII. Do not allow arbitrary nested maps by default. Where extensibility is needed, define **nested allowlists/versions/sizes**, classify the values themselves, and block unknown field serialization.

### 15.4. Fail closed and safe fallbacks

If the policy registry fails or the recipient contract is missing, the system must not fall back to **all fields**. It can **deny/quarantine, retry later, or return a pre-designed minimal safe status**; log outcomes, owners, and error categories without raw values.

### 15.5. New values can alter an old field's meaning

A status code previously reflecting only delivery could expand to encode sensitive incident types. Governance must check **semantic changes**, not just schema diffs; enum values or query mappings can also create new exposure.

## 16. JSON Schema and data-type contracts

Example contract for a status webhook:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "PartnerDeliveryStatusV2",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "partnerShipmentRef",
    "status",
    "statusTime"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "partnerShipmentRef": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "status": {
      "enum": ["ASSIGNED", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
    },
    "statusTime": {
      "type": "string",
      "format": "date-time"
    }
  }
}
~~~

This is a **fictional sample**, needing separate validator/runtime logic and business semantics. JSON Schema validates shape, yet **does not prove source ownership, lawful/contractual purpose, recipient identity, retention, or output anonymity**. `format` keywords must be enabled/enforced per library; do not rely on them to validate business-level timestamp validity.

### 16.1. Schema is an output boundary, not authorization

A payload with the exact four fields belonging to another tenant is still a disclosure. Authorization needs **server-trusted mapping and row policies** prior to serialization.

### 16.2. One shared schema may not suffice

When partner A needs only status and partner B needs an additional delivery-window, do not add both to a shared topic for convenience. Use **recipient-specific DTOs, projection schemas, or protocols** depending on isolation needs and operational cost.

### 16.3. Schema compatibility differs from data safety

Avro/Protobuf/JSON may allow optional new fields that older consumers ignore. Yet an **optional field** can still be emitted to every subscriber. CI must check **added field → category → purpose → recipients → retention → approval**, not merely backward compatibility.

### 16.4. Inspect actual serialized bytes

A mapper may retain unknown fields, or a serializer may add metadata, headers, and nested values. Do not test only DTO classes. Capture **body, headers, query params, message keys, HTTP URLs, and actual network payloads** in an isolated environment.

## 17. Record minimization and tenant/case permissions

One of the most severe bugs is sending the right fields for the wrong **number of rows** or wrong data subject:

~~~text
Partner A approved:
  shipments = 41, 42, 43

Bad export:
  fields = partnerRef, status
  rows = all tenants

Correct:
  fields = approved status projection
  rows = trusted ownership/partner assignment scope
~~~

### 17.1. Authorized tenants must resolve from trusted sources

Never take a client-supplied `tenantRef` and use it alone to decide permissions. The trust chain should include **authenticated workload/caller → contractRef/partnerRef → authoritative tenant/resource mapping → row selection**. Watch carefully for colliding cross-tenant IDs and service accounts reading multiple tenants.

### 17.2. Scope by case and time

A support partner may access only **assigned tickets with an active purpose**. When cases close, contracts expire, or vendors offboard, scopes must be reviewed/revoked. A file export valid yesterday does not prove permission to share the same file today.

### 17.3. Bulk exports differ from single-record queries

An API may permit reading individual statuses while forbidding downloading full historical datasets. **Rate/volume/time-window limits** and bulk-action approvals reduce exposure. Still, rate limits do not replace row-level ownership and field allowlists.

### 17.4. Block direct DB path bypasses

If a SaaS/partner holds a read-only user with `SELECT` on the whole table, an API returning three fields is insufficient. Review **database grants, RLS, views, warehouse shares, replica credentials, BI exports, stored functions, and debug endpoints** with effective permission tests.

### 17.5. Deleted or corrected records are not current data

A data-sharing job may read from stale snapshots or caches. Reconcile **correction/deletion/hold/retention decisions** before egress to avoid re-sending data disallowed by current purpose.

## 18. Authentication, authorization, and contractual scope

Control layers serve distinct duties:

| Layer | What it proves or enforces | What it does not prove |
| --- | --- | --- |
| mTLS/OAuth/API key | Connection or principal is authenticated | Permission to read all assets |
| Partner account ACL | Recipient has access to endpoint/topic | Correct fields/tenants |
| JWT claims | Certain claims verified by issuer when properly checked | Data for that tenant belongs to caller |
| Field-level policy | Allowed columns for recipient/purpose | Row ownership if unassessed |
| Row-level policy | Selects right records | Free-text/hidden fields are clean |
| Contract/DPA | Agreed usage/processing obligations | Actual payload is minimized |
| Encryption | Protects data in transit/at rest | Data has fewer fields |
| Audit | Operational evidence within coverage | All copies deleted |
| Vendor access review | Principals/roles currently valid | No hidden exports exist |

### 18.1. Do not pass user tokens unnecessarily to vendors

An integration needing only `eventRef`/status should not copy **Authorization headers, session cookies, end-user JWTs, or refresh tokens** into messages/bodies. Tokens become bearer capabilities, appear in logs, and outlive time windows.

### 18.2. IAM roles can be broader than contracts

A service account with `GetObject` across an entire bucket does not count as recipient-specific access just because the app displays one object. Align **IAM resource scope, KMS Decrypt, data contracts, and application PEPs**.

### 18.3. Read permission is not onward sharing permission

A recipient permitted to read status is not implicitly permitted to export raw data, train models, onward-share to another vendor, or use for marketing. Control **permitted operations/purposes** with clear technical and contractual terms.

## 19. Vendor due diligence before granting fields

A checklist merely ticking "has SOC report/encryption" does not replace checking **whether the recipient needs each field**.

### 19.1. Questions to ask vendors

- What is the exact task? Required output, accuracy, and latency?
- Which fields does the API mandate? Why? Are there alternatives?
- Does it process free text, attachments, OCR, location, or biometrics?
- Do storage/training/logs/caches store raw payloads?
- What are default retention and options to reduce retention?
- Is data used to improve products or train models under contract/config?
- Which regions/accounts/providers does data traverse?
- Are there subprocessors or external support access?
- Can scope be limited per recipient/client project?
- Are **test/sandbox/prod** separated and test data purged?
- How are access tokens, keys, and encryption handled?
- Are there audit trails, deletion/correction APIs, export history, or attestations?
- What mechanisms return/delete data upon contract termination?
- Are **recipient-specific pseudonyms or purpose-bound fields** supported?
- If the provider cannot verify backup deletion, how do they describe the limitation?

### 19.2. Do not treat vendor documentation as full evidence

A vendor may publish general retention or regions while a specific **endpoint/plan/model/service version** behaves differently. Use **terms applicable to the exact service, actual configuration, and testing**; if unverified, record `UNKNOWN/REVIEW` rather than asserting it.

### 19.3. Overly broad contracts create technical risk

If a contract allows use "for any business purposes" while the integration needs only status, clarify purpose and onward use before sharing. Never assume contract clauses replace field/row permissions or guarantee compliance with applicable law.

### 19.4. The data owner is not the sole decision maker

When sensitive data or external boundary transfers are involved, **privacy/legal/security/procurement/compliance** may be needed per actual governance. This lesson does not mandate one universal approval body for all organizations; you must **define the approval chain** by data type and applicable law/contracts.

## 20. Subprocessors, onward sharing, and recipient graphs

Data sent to Vendor A may continue to be processed by **cloud storage, analytics, OCR, support platforms, AI providers, messaging relays, or backup contractors**. Field minimization at the first hop lowers risk, yet onward-sharing permissions also matter.

~~~mermaid
flowchart TD
    A[Data owner / source] --> B[Approved vendor application]
    B --> C[Operational database]
    B --> D[Support platform]
    B --> E[Observability provider]
    B --> F[AI/OCR processor]
    B --> G[Backup / DR]
    H[Data field and purpose contract] --> A
    H --> B
    I[Subprocessor approval / contract] --> D
    I --> E
    I --> F
    I --> G
    J[Per-target disposition evidence] --> B
    J --> C
    J --> D
    J --> E
    J --> F
    J --> G
~~~

### 20.1. Paths go beyond primary storage

A vendor might omit phone from its database while storing **request bodies in APM traces** or support tickets. Contracts must cover **error logs, temporary queues, backups, and incident access**, not just the production database.

### 20.2. Multi-tenant vendors

A shared SaaS platform may share operational accounts or analytics pipelines. Scope **tenant, client account/project, endpoint, and data category**, reviewing cross-tenant isolation and service credentials.

### 20.3. Onward transfers are not automatically valid just because the vendor is approved

Approving Vendor A does not authorize Vendor B or an AI model vendor to receive data. When adding a subprocessor, location, or purpose, enforce **change notification/review per applicable contract and policy**, along with the specific data permitted for transfer.

### 20.4. Minimize at every hop when possible

Vendor A may need **status** from the source, while a metrics subprocessor needs only **counts**. Do not forward the status-level per-order dataset if aggregates suffice; contracts should specify **subprocessor-specific minimization** where applicable.

## 21. Data location, region, and transfer controls

A "data region" configured in SaaS may only govern **storage at rest**. Data can still traverse edge nodes, logs, support, backups, email providers, or cross-region DR.

### 21.1. Geographic flow inventory

| Component | Question |
| --- | --- |
| Source DB | Region/locality and current classification? |
| API ingress | Where do TLS termination/edge processing occur? |
| Vendor application | Which project/account/service region? |
| Observability/logs | Where are APM/error bodies/metadata stored? |
| Object storage | Bucket and replica locations? |
| AI/OCR service | Model runtime, logging, subprocessors? |
| External support | From where do staff/contractors access? |
| Backups | DR region, retention, encryption/key access? |
| Exit/export | Through which channel does the vendor return data? |

### 21.2. Do not draw universal legal conclusions

Cross-border data transfers can depend on **country, data category, recipient role, contract, processing basis, safeguards, and applicable law**. There is no universal rule that turning on encryption is enough, nor that every cross-border share is always forbidden.

### 21.3. Region does not replace minimization

Even if a vendor resides in an approved region, do not send a **full entity** when only status is needed. Region addresses one risk dimension, not field/row/purpose controls.

## 22. Encryption, masking, and key access permissions

Strengthening transit/storage security **does not replace reducing data at the source**:

| Control | Purpose | What it does not guarantee alone |
| --- | --- | --- |
| TLS/mTLS | Protects connection and can authenticate workloads | Field necessity/purpose |
| At-rest encryption | Protects stored bytes | That vendor app/decrypt principals don't read raw |
| Application/client-side encryption | Limits who holds plaintext | That key-holding recipients don't copy data |
| KMS key segregation | Bounds decrypt scope | Protection against leakage via valid export |
| Masking | Hides part of a value | Re-identification impossibility |
| Tokenization | Separates raw values and tokens/maps | That mapping/vault isn't compromised |
| Pseudonymization | Reduces direct identifiers | That data is no longer personal data |
| Aggregation | Reduces record-level exposure | Absence of small-cell inference |
| Data omission | Does not send unnecessary fields | That remaining fields are harmless |
| Authenticated fetch | Controls reads when needed | That externally downloaded copies vanish |

### 22.1. Order of priority

If a partner does not need phone, **omitting phone** is better than encrypting phone and giving the partner the decrypt key. If needed for SMS, handle phone within a **notification boundary with dedicated permissions and retention**, rather than putting phone into every webhook.

### 22.2. Protecting mappings

Tokenization tables and recipient reference mappings can link tokens back to real people. They require **ACLs, secret/key rotation, key custody, audits, retention, and deletion**; exposing the mapping undermines most minimization value.

### 22.3. Expired keys do not revoke downloaded plaintext

Revoking KMS Decrypt or expiring a signed URL does not delete files/phones the recipient already saved. When processing purposes end, apply **disposal/retention obligations** for copies and appropriate evidence.

## 23. Retention, purpose expiry, and recipient storage limits

A field permitted for sharing today is not implicitly permitted to be **retained or used indefinitely**. Minimum shared fields must be paired with **minimum retention and processing windows**.

### 23.1. Retention tied to purpose and copy type

| Copy | Reason for existence | Control |
| --- | --- | --- |
| API request/transit | Send data | Avoid raw logs, cap retry persistence |
| Producer outbox | Reliable delivery | Clean up per publish/recovery policy |
| Retry/DLQ | Handle delivery failures | Restricted ACL, expiry, and review |
| Vendor operational DB | Execute task | Purpose-specific retention |
| Vendor analytics | Possibly a different purpose | No auto opt-in, review beforehand |
| Search/OCR/embedding index | Support functionality | Field/derived-copy classification |
| Evidence/audit | Prove actions | Metadata-only, separate hold/retention |
| Vendor backup/DR | Service recovery | Backup retention, restore gate |
| Downloaded CSV/PDF | Physical file at recipient | Disposal/forwarding restrictions |
| Cached preview/CDN | Performance or rendering | Cache access/invalidation controls |

### 23.2. Do not invent one generic retention day count

Retention depends on **business purpose, contracts, applicable rules, audit obligations, dispute windows, legal holds, and technical capability**. This lesson does not prescribe 30/90/365 days across all data categories; records must have an **approved `retentionPolicyRef`, owner, and expiry/review trigger**.

### 23.3. Retention does not mean continued serving rights

A vendor may need to **preserve evidence** while no longer permitted to use it for marketing or shared dashboards. Separate **preservation, access, processing purpose, and deletion**; do not let holds expand view/export permissions.

### 23.4. Time-bound data access

When a partner receives a dataset for reconciliation, bound the grant to the **contract/ticket duration**, requiring reapproval upon renewal; when ended, revoke tokens/shares, verify effective denial, and handle copies per retention policy. Revoking access **does not recall** downloaded copies.

## 24. Correction, deletion, and vendor exit: Do not re-emit revoked fields

Source data can be corrected, reclassified, or approved for deletion. A sound sharing system updates **consumer state and downstream copies within authorized scope**, rather than treating the initial export as immutable.

### 24.1. Decisions to distinguish

~~~text
DATA_CORRECTED:
  source field/value has changed
  -> recipient-specific correction/update if required

PURPOSE_EXPIRED:
  stop additional processing and sharing
  -> revoke access, reconcile remaining copies

DELETE_APPROVED:
  apply deletion/disposition to scoped targets
  -> track retention exceptions and backups

HOLD_APPLIED:
  preserve approved evidence under restricted access
  -> do not continue unrelated processing

VENDOR_EXIT:
  stop credentials, exports and onward processing
  -> return/delete data according to agreement and law
~~~

### 24.2. Do not re-send raw PII in deletion events

A control event can carry **recipientScopeRef, assetRef, decisionRef, version, and requested operation**, without re-emitting phone/address. Consumers must verify origin and scope; never let callers delete records by arbitrary unauthorized IDs.

### 24.3. Tombstones do not prove physical erasure

In log-compacted streams, tombstones affect state by key during cleanup; they do not prove **broker segments, backups, exports, and external vendor copies** are immediately gone. Targets need separate outcomes and evidence.

### 24.4. Prevent data resurrection on retry/restore

If a vendor processes DELETE and later replays an old webhook containing an address, data can reappear. Require a **current decision ledger, event/version checks, idempotency, and restore gates**; never trust client-sent timestamps as sole authority.

### 24.5. Vendor exit checklist

Reconcile **API credentials, OAuth consent, SaaS external guests, cross-account IAM/KMS grants, scheduled exports, active files, data returned/deleted, subprocessors, archived logs, and backup restore obligations**. Never declare "terminated" just because an integration endpoint was disabled.

## 25. Audit and logs: Keep evidence without duplicating excess data

Logs explain who shared which fields with which vendor, yet should never **store raw payloads, signed URLs, access tokens, SQL query binds, or full files**.

### 25.1. Minimal audit template

~~~json
{
  "eventRef": "SHARE-AUDIT-SYN-041",
  "action": "THIRD_PARTY_PAYLOAD_SENT",
  "sourceAssetRef": "DELIVERY-ORDER-SYN-041",
  "recipientRef": "PARTNER-STATUS-SERVICE",
  "contractRef": "PARTNER-STATUS-V2",
  "purposeRef": "delivery_status_notification",
  "policyVersion": "MIN-SHARE-V5",
  "fieldSetRef": "STATUS-FIELDS-V2",
  "rowScopeRef": "SYN-APPROVED-SHIPMENTS",
  "resultCode": "DELIVERED_TO_ENDPOINT",
  "evidenceRef": "EVID-SYN-041",
  "time": "2026-11-30T09:00:00Z"
}
~~~

This is an **illustrative schema**; even `sourceAssetRef`/`recipientRef` can be linkable metadata, so logs require **RBAC, retention, integrity, and cross-tenant protection**.

### 25.2. Prevent raw data in diagnostics

- Never call `logger.info(order.toString())` or log full `HttpEntity`.
- Never log `Authorization` headers, Cookies, JWTs, or refresh tokens.
- Never log pre-signed URLs or query signatures.
- Never put `customerId`/email into metric labels or trace baggage.
- Never send raw matched PII snippets from DLP scanners into SIEM.
- Never upload real request dumps to broad tickets/chats.
- Never copy vendor export files into observability dashboards.
- Never log raw partner exceptions if error messages include request bodies.

### 25.3. Audits do not reveal all downstream behavior

Source logs can verify **sending a request and receiving a response**, not whether the vendor downloaded data, stored backups, transferred to subprocessors, or deleted all copies. Reports must state **coverage, unknowns, and evidence type**.

### 25.4. Trace IDs are not access permissions

Correlation IDs/tracing baggage can come from clients, not authenticated identities. Authorize by **trusted principal, asset/tenant mapping, and policy**, not strings inside trace metadata.

## 26. DLP and detecting fields exceeding contracts

**Data Loss Prevention (DLP)** can inspect payloads/files for unwanted sensitive information. Still, data minimization must not depend entirely on regex scanners.

### 26.1. Complementary control layers

| Layer | Goal | Limit |
| --- | --- | --- |
| Field allowlist/typed DTO | Block out-of-contract fields at producer | Permitted free text may still contain PII |
| JSON/Avro/Proto schema gate | Verify shapes/versions | Does not inherently know purpose/tenant |
| Source classification | Label data categories | Classification can be stale |
| DLP content scan | Detect PII in strings/files | False positives/negatives |
| Document/OCR/metadata scan | Inspect PDF/image derivatives | No guarantee of catching everything |
| Vendor egress gateway | Policy per recipient/purpose | Can be bypassed by direct exports |
| IAM/KMS | Restrict access paths | Does not strip raw fields itself |
| Audit/monitoring | Detect drift/abuse | Coverage depends on event logs |
| Red-team/test probes | Verify negative cases | Does not prove zero remaining flaws |

### 26.2. Do not expand processors just to scan

Sending entire Restricted payloads to a cloud DLP vendor for scanning creates a **new sharing flow** requiring purpose, region, scope, retention, and subprocessor review. Prefer **static contract enforcement** and protected scanning at trusted boundaries when feasible.

### 26.3. Detection differs from enforcement

A detector alerting "phone found" does not mean the share was blocked. Record separately **detected, policy decision, enforcement attempted, blocked/quarantined/allowed, downstream delivery, and verified result**. Never use zero alerts as proof of zero excess data.

### 26.4. Surfaces to scan beyond body

URL paths/queries, multipart attachments, object metadata, Kafka keys/headers, HTTP redirects, hidden CSV columns, PDF text layers, retries/DLQs, error logs, and APM baggage. Detecting extra fields at the consumer **arrives too late** to prevent brokers/third-party ingress from receiving raw data.

## 27. SQL: Specific views instead of granting SELECT on entire tables

A partner needing status can be served via a **column- and row-restricted database view**, or via an API/service projection. Choose per architecture; a view is not safe if the role still holds permissions on the base table.

### 27.1. PostgreSQL sandbox example

~~~sql
CREATE SCHEMA IF NOT EXISTS app_private;
CREATE SCHEMA IF NOT EXISTS partner_contract;

CREATE TABLE app_private.delivery_orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    partner_shipment_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    recipient_phone TEXT,
    delivery_address TEXT,
    delivery_note TEXT,
    internal_fraud_score NUMERIC,
    PRIMARY KEY (tenant_ref, order_ref)
);

-- Demo: A fixed contract for one partner/tenant.
-- Not generic multi-tenant authorization.
CREATE VIEW partner_contract.demo_partner_status_v1
WITH (security_barrier = true)
AS
SELECT
    partner_shipment_ref,
    status,
    updated_at
FROM app_private.delivery_orders
WHERE tenant_ref = 'SYN-TENANT-A';
~~~

The example **inserts no real data**. This view is merely a fixed projection and does not replace policies when multiple partners, per-order assignments, or session roles exist.

### 27.2. Grant scope must be reviewed

~~~sql
-- Sandbox permission example; not a complete migration.
CREATE ROLE demo_partner_reader NOLOGIN;

GRANT USAGE ON SCHEMA partner_contract
TO demo_partner_reader;

GRANT SELECT
ON partner_contract.demo_partner_status_v1
TO demo_partner_reader;

REVOKE ALL ON app_private.delivery_orders
FROM demo_partner_reader;

REVOKE ALL ON SCHEMA app_private
FROM demo_partner_reader;
~~~

**`REVOKE` on one role directly does not prove absence of effective privileges** if grants remain from `PUBLIC`, role memberships, ownership, `SECURITY DEFINER` functions, or connections using privileged identities. Default PostgreSQL views typically access base tables under the view owner's privileges; with `security_invoker` (PostgreSQL 15+), semantics differ and may require direct table permissions. RLS and table owner/`BYPASSRLS` also must be checked by version.

### 27.3. Negative probes

~~~sql
-- Run in sandbox with a test login role having equivalent membership
-- to demo_partner_reader, never using DB admin.
SELECT partner_shipment_ref, status, updated_at
FROM partner_contract.demo_partner_status_v1;
-- EXPECT: only approved fields and tenant rows.

SELECT recipient_phone
FROM app_private.delivery_orders;
-- EXPECT: permission denied for the strictly view-only reader.
~~~

Testing only that querying the view returns three columns is insufficient: verify **direct base table denied, other views/functions, wrong tenant, bulk export, row scope, and log/CSV copies**.

### 27.4. Avoid SELECT * and schema drift

A migration adding a sensitive column to a table must not auto-populate partner exports. Versioned contracts need **explicit column lists**, schema diff reviews, and test results. Never fall back to "if the view fails, `SELECT` full table as admin user."

### 27.5. SQL views do not handle downstream lifecycles

CSVs from views, caches, read replicas, materialized views, and backups can retain data after the source changes/deletes. Maintain **copy inventory, retention, and restore reconciliation**, rather than treating a narrow `SELECT` as the end of governance.

## 28. Java/Spring Boot: Explicit DTOs and policy before sending

The following Java 17 snippet is a **design example**, not a standalone runnable service. Interfaces for auth/policy/alias mapping must be implemented and tested in real projects.

### 28.1. Minimal DTO for a recipient contract

~~~java
import java.time.Instant;

public record PartnerDeliveryStatusV2(
        String eventId,
        String partnerShipmentRef,
        String status,
        Instant statusTime) {}
~~~

The DTO excludes **phone, address, free text, payment reference, `internalFraudScore`**. When source schemas add columns, the DTO does not automatically emit new fields.

### 28.2. Server-side policy and mapped aliases

~~~java
public record ShareRequest(
        String sourceOrderRef,
        String recipientServiceRef,
        String purposeRef) {}

public record ApprovedShare(
        String tenantRef,
        String sourceOrderRef,
        String recipientServiceRef,
        String purposeRef,
        String contractVersion) {}

public interface ThirdPartySharePolicy {
    ApprovedShare requireApprovedScope(
            AuthenticatedWorkload caller,
            ShareRequest request);
}

public interface PartnerOrderProjection {
    PartnerDeliveryStatusV2 getApprovedStatus(
            ApprovedShare approvedShare);
}

public interface PartnerStatusTransport {
    void send(ApprovedShare approved,
              PartnerDeliveryStatusV2 payload);
}

public final class PartnerStatusSharingService {
    private final ThirdPartySharePolicy policy;
    private final PartnerOrderProjection projection;
    private final PartnerStatusTransport transport;

    public PartnerStatusSharingService(
            ThirdPartySharePolicy policy,
            PartnerOrderProjection projection,
            PartnerStatusTransport transport) {
        this.policy = policy;
        this.projection = projection;
        this.transport = transport;
    }

    public void publish(
            AuthenticatedWorkload caller,
            ShareRequest request) {
        ApprovedShare approved =
                policy.requireApprovedScope(caller, request);
        PartnerDeliveryStatusV2 minimalPayload =
                projection.getApprovedStatus(approved);
        transport.send(approved, minimalPayload);
    }
}
~~~

`AuthenticatedWorkload` is a hypothetical type from a trusted identity mechanism. Real implementations must resolve source/tenant from the database, validate status/refs, map partner-specific IDs at a trusted boundary, and enforce contract versions. Never trust caller-supplied `tenantRef` or arbitrary partner aliases.

### 28.3. What the code does not yet cover

- Runtime authentication, authorization implementation, and transactions.
- Recipient endpoint validation, mTLS/OAuth/HMAC, secret rotation.
- JSON Schema validation and body/header/URL size checks.
- Retries/outbox, idempotency, ordering, and DLQs.
- Policy fallback behavior and failure quarantine.
- Audits, DLP, metrics, data retention, and deletion.
- External vendor copy tracking and contractual protections.
- Enforcement against direct DB/warehouse/storage bypasses.
- Token/alias mapping and cross-recipient linkability.
- API/network tests with real service principals.

Therefore, **a narrow Java DTO is a good layer, yet does not prove the whole pipeline is safe**.

### 28.4. Do not rely on Jackson annotations as the entire boundary

Annotations can hide fields, yet if the object graph remains `OrderEntity`, a serializer change or nested getter can expose new data. Creating a **dedicated external contract DTO** and testing exact serialized fields is safer than entity + blacklist.

## 29. Policy-as-code for minimum shared fields

The pseudo-YAML below is a rule model, **not a directly runnable configuration** for Spring Security, Kafka, cloud providers, or DLP engines.

~~~yaml
policy_id: minimum_shared_fields
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_recipient: deny
  unknown_purpose: deny
  unknown_field_classification: restrict_and_review
  unapproved_schema_version: quarantine
  untrusted_tenant_from_client: deny
  raw_entity_serialization: forbidden
  unapproved_bulk_export: deny
  raw_signed_url_or_token_in_payload: forbidden
  full_payload_logging: forbidden
  missing_retention_or_vendor_exit_plan: review

contracts:
  - contract_ref: PARTNER-DELIVERY-STATUS-V2
    recipient_ref: APPROVED-STATUS-PARTNER
    purpose_ref: delivery_status_notification
    source_asset_ref: DELIVERY_ORDERS
    approved_fields:
      - eventId
      - partnerShipmentRef
      - status
      - statusTime
    denied_fields:
      - recipientName
      - recipientPhone
      - deliveryAddress
      - deliveryNote
      - paymentReference
      - internalFraudScore
      - supportTicketNotes
    row_scope_ref: PARTNER_ASSIGNED_SHIPMENTS
    precision_ref: APPROVED_STATUS_TIME
    operations:
      - NOTIFY_STATUS
    allowed_schema_versions: [2]
    recipient_alias_required: true
    external_onward_use_requires_review: true
    retention_policy_ref: STATUS_VENDOR_LIFECYCLE
    classification_decision_ref: SHARE-CLASS-V2

verification:
  require_actual_serialized_body_test: true
  require_headers_keys_query_params_test: true
  require_wrong_tenant_negative_test: true
  require_no_direct_raw_table_access: true
  require_vendor_copy_lifecycle_review: true
  require_change_approval_for_added_fields: true
  require_external_egress_destination_review: true
  audit_metadata_only: true
  per_target_disposition_evidence: true
~~~

### 29.1. Mapping from policy to enforcement points

| Rule | Feasible enforcement point |
| --- | --- |
| Allowlist | DTO/serializer/JSON Schema validator |
| Tenant/record scope | Application PDP/DB RLS/authorized query |
| Recipient identity | mTLS/OAuth/partner service account |
| Partner-specific alias | Trusted mapping service |
| Endpoint/region | Egress proxy/network policy |
| Row/bulk limits | API gateway/worker/query policy |
| No raw logs | Logger/APM collector redaction |
| DLP | Pre-egress content scanner |
| Schema version | CI contract checks/registry |
| Retention/exit | Data lifecycle and vendor process |
| Forbidden field tests | Integration tests with actual bytes |
| Onward processor changes | Vendor contract/procurement review |
| Per-target deletion | Reconciliation and evidence ledger |

### 29.2. Policy-as-code does not replace business approval

A policy file may be deployed while the data owner has not approved the purpose or the vendor changed services. Conversely, an owner may approve a contract while the producer still **serializes the full entity**. You need **decision, enforcement, and verification**.

### 29.3. Never put secrets inside policy files

Store refs/IDs and rule configuration—never embed production API keys, customer phones, access tokens, or vendor passwords. Contract metadata can expose business structure, so protect access by role.

## 30. Schema changes, vendor changes, and exception management

A minimal field today can become excessive or disallowed tomorrow when purposes, datasets, contracts, or recipients change.

### 30.1. Re-review triggers

- Producer adds or changes field semantics.
- Vendor API requests a new field.
- Adding nested metadata, attachments, or free text.
- Changing service account, endpoint, cloud region, or AI model.
- Adding a subprocessor or onward transfer.
- Expanding tenants, countries, or customer populations.
- Shifting from status reporting to marketing/AI training.
- Recipient changing retention, log, or backup policies.
- Adding bulk exports, dashboard drill-downs, or direct search/warehouse access.
- Source classification upgraded in sensitivity.
- Data subject correction/deletion/hold affecting logic.
- Shifting from server-side processing to client-side downloads.
- Broadening role/group memberships or cross-account trusts.
- Payloads failing contract checks via DLP/incidents.
- Upgrading SDKs/serializers that alter output schemas.

### 30.2. Exceptions must be scoped

An exception should record **recipient, purpose, fields, rows, time window, reviewer, compensating controls, expiry, evidenceRef, and renewal conditions**. Never grant exceptions like "allow all PII" or "vendor trusted forever."

### 30.3. "Vendor requires it" warrants testing alternatives

If a vendor asks for full DOB while the use case only checks age eligibility, ask whether they support an **eligibility flag** or verification token. If not, consider another solution or formal review; never downgrade all labels because of an external API contract.

### 30.4. Rollbacks can also cause leaks

A rollback reverting the producer to a full-entity V1 serializer can reopen leakage when V2 fails. Design **safe fallbacks: deny/quarantine/retry, old approved projection, or temporarily disabling the feature**, rather than reverting to wide raw payloads.

## 31. Verification: Testing every sharing layer in practice

An implementation must prove **what information was shared and who can read it**, not stop at code review.

### 31.1. Verification layers

1. **Decision:** Have owner/recipient/purpose/field list been approved?
2. **Source classification:** Are there new/unclassified/free-text fields?
3. **Row selection:** Are tenant, assignments, date range, and ownership right?
4. **Projection:** Exact expected allowed fields, no auto-nested fields?
5. **Serialization:** Do JSON/CSV/Proto bytes have extra properties/hidden data?
6. **Transport:** Are headers/queries/bodies/URLs/attachments free of extra secrets/PII?
7. **Runtime identity:** Does the principal hold exact rights, with no bypass via other DBs/APIs?
8. **Recipient:** Exact endpoint/account/region/service, not the wrong partner?
9. **Retries/queues:** Do DLQs avoid creating out-of-policy raw copies?
10. **Logs/APM:** No full payloads/tokens logged?
11. **Exports/caches:** Are materialized CSVs, dashboards, and file versions free of extra fields?
12. **Onward copies:** Do vendors/subprocessors have retention/deletion evidence?
13. **Change/restore:** Do schemas/replays/backups avoid resurrecting raw fields?
14. **Lifecycle:** When purpose ends, is access revoked and copies handled per policy?

### 31.2. Negative cases are stronger than happy paths

Use synthetic tenants A/B sharing the same `localOrderRef`, wrong recipients, unknown fields, unexpected nested metadata, raw signed URLs, mismatched purposes, expired access, and excessive file exports. Assert **no request is sent** when preflight fails, rather than receiving HTTP 403 after data already went out.

### 31.3. Never test using real customer data

To prove a scanner catches phones, use **synthetic markers/test-reserved values** and sandbox recipients. Testing must avoid creating new disclosures; test network targets must not be production vendor endpoints unless authorized.

### 31.4. VERIFIED results are scoped

A test showing a JSON body has the right fields does not prove **PDF attachments**, signed URLs, or downstream APM logs are clean. Record **`targetRef`, method, policy version, observed outcome, timestamp, verifier identity, and unresolved paths**.

## 32. Metrics and dashboards monitoring oversharing

| Metric | Useful for detecting | Limitation |
| --- | --- | --- |
| Fields sent per contract | Is payload bloating? | Few fields can still be sensitive |
| Unknown/unclassified fields | Governance drift | DLP has false negatives |
| Forbidden field emission | Schema/serializer regression | Must monitor nested/headers too |
| Consumer count per topic | Fan-out exposure | One consumer can still be wrong |
| Partner export rows/bytes | Bulk risk | Legitimate workloads can be large |
| Contracts past review date | Stale approvals | Overdue review is not automatically a breach |
| New subprocessor destinations | Onward transfer drift | Requires actual provider verification |
| Unverified deletion copies | Open lifecycles | Inventory may be incomplete |
| External PII events | Recipients getting sensitive fields | Classification and scope must be accurate |
| API 403 vs delivery outcomes | Authorization behavior | 403 on one path does not block another |
| DLP alert and false-positive rate | Detection quality | Zero alerts does not guarantee cleanliness |
| Expired external grants | Overdue permissions | Revoke ACK does not prove effective deny |
| Outbound schema change frequency | Re-review risk | Semantic changes may not alter schema |
| Signed URL leakage in logs | Bearer capability exposure | Scanners miss some sinks |
| Retention/backup lag | Surviving copies | No single SLA fits all vendors |
| Cross-tenant negative probes | Scope regressions | Synthetic tests are not exhaustive |
| Vendor exit completion | Tracked credentials/copies | External evidence is limited |
| Policy decision overrides | Exception load | Must inspect purpose and owner |

### 32.1. Avoid customer IDs in metric labels

Metrics should use **`contractRef`, recipient category, field category, policy version, outcome code, size band** instead of email/phone/`orderRef`. Minimization program analytics must not create a new PII dataset.

### 32.2. Measure effectiveness, not just bytes

Reduced byte count is not the sole privacy standard. Better indicators are **% of contracts emitting zero out-of-allowlist fields, % of recipient row scopes verified, % of downstream copies with clear disposition, and % of high-risk changes reviewed**.

### 32.3. From metrics to action

When field expansion is detected, the system can **quarantine egress, notify the contract owner, revert to the previously approved projection, run negative tests, and investigate historical exports**. Do not auto-block all valid shares solely from low-confidence heuristics; separate deterministic policies from risk-scoring detectors.

## 33. Responding when excessive third-party sharing is detected

An incident can stem from a **serializer adding a new field, CSV using `SELECT *`, wrong vendor endpoint, overly broad role, or logs capturing raw payloads**. The goal is to stop ongoing data flow, verify exposed scope, and handle copies without creating further disclosure.

### 33.1. Field-level response workflow

1. **Detect:** Schema test, DLP alert, partner report, log audit, or contract review.
2. **Identify content:** Which unauthorized fields, data categories/classification, direct/indirect identifiers?
3. **Verify source/recipient:** Asset, tenant, time range, recipient account/project, onward processors, and contract version.
4. **Containment:** Pause out-of-scope exports/webhooks, revoke accidental grants, quarantine retry jobs, or revert to an approved projection.
5. **Preserve evidence with proper permissions:** Audit metadata, hashes, reference IDs, versions; do not put raw PII into broad tickets.
6. **Assess reality:** How many requests delivered, rows/fields/versions, observed downloads, vendor storage or logs?
7. **Check copies:** Producer outbox, broker, retries/DLQs, API logs, vendor queues, search, analytics, backups, CDNs, downloads.
8. **Fix root cause:** Mapper/schema/SQL view, IAM, row policy, egress, change gate.
9. **Evaluate credentials/permissions:** If tokens/keys leaked, rotate or revoke per plan and blast radius.
10. **Handle recipient:** Request vendor quarantine/deletion/restriction within scope and subprocessors per contract; record responses and verification.
11. **Assess notification duties:** Per classification, impact, contracts, and applicable law; never state a generic deadline.
12. **Regression tests:** Actual serialized bytes, wrong tenant, unknown fields, direct table access, logs, and replay.
13. **Close by evidence:** Record knowns, unknowns, residual risks, and unhandled targets; do not conclude all copies are clean solely from a source code fix.

### 33.2. Distinguish three conclusions

| Finding | Can be proven by | Cannot be inferred |
| --- | --- | --- |
| Unapproved field was emitted | Captured request/archived payload | Every recipient read it |
| Vendor ACKed deletion request | Response/ticket/API status | Every physical/subprocessor copy deleted |
| New egress path is clean | Schema/negative/runtime test | Old retries, logs, backups are also clean |

### 33.3. Do not spread more data during investigation

If a CSV containing customer contacts was mis-exported, do not download the full CSV onto a personal laptop and share it in team chat. Use a **restricted evidence vault and metadata-only case tracking**; only authorized reviewers view raw data when required.

### 33.4. Root cause requires examining both human and technical factors

Example: Vendor asks for phone and a developer adds it to the DTO without field approval. Fixes need **change-review workflow, data owner signoff, schema pipeline, docs, and contract**, not just removing phone in code and considering the issue closed.

## 34. Roadmap for transitioning from full entity sharing to minimum fields

A long-running system may have sent full `OrderEntity` to many partners. Changes should not break correctness or re-send raw history, nor keep full-entity contracts indefinitely.

### 34.1. W0 — Inventory and define boundaries

- Locate source entities/tables/views and integration serializers.
- List vendors, partner accounts, endpoints, topics, CSV jobs, and SaaS links.
- Identify data actually sent **in schemas, headers, query strings, files, and logs**.
- Map recipient purposes, retention, contract/legal reviews, and subprocessors.
- List copy targets, old versions, backups, and exports.
- Collect safe evidence without copying additional raw payloads.

### 34.2. W1 — Design dedicated projections

- Interview business owners and vendors to confirm actual needed outputs/tasks.
- Build field decision matrices and row/precision scopes.
- Choose **recipient-specific aliases** and move raw contacts to an authorized service where appropriate.
- Write versioned schemas with allowed fields, forbidding arbitrary nested metadata.
- Prepare contract tests, log/egress redaction, role grants, and retention plans.
- Verify that backward compatibility does not imply permitting extra fields.

### 34.3. W2 — Test on synthetic multi-tenant data

- Create tenants A/B sharing the same local `orderRef`.
- Test sending exact allowed fields and wrong-tenant DENY.
- Test unknown/new nested fields do not go out.
- Test `partnerId`/alias mapping does not mix accounts.
- Test file exports, CSV columns, hidden PDF metadata, and signed URLs.
- Test retries/DLQs, logs/APM, delayed delivery, external redirects.
- Test revocation, correction, stale replay, and restore.
- Test data completeness for legitimate vendor tasks.

### 34.4. W3 — Controlled rollout

- Ship new **contract V2** rolling out per recipient/service.
- Maintain legacy V1 only with explicit time limits and risk acceptance.
- Avoid indefinite "dual publish," which increases copies and risk.
- Rotate/restrict old credentials, unused topics/exports, staging files.
- Monitor DLP/schema mismatch/field emission metrics.
- If V2 fails, use a **safe rollback** that never reverts to full raw entities.
- Record owners, approvals, deployments, and verification results.

### 34.5. W4 — Retire old paths and reconcile copies

- Disable full-entity producer endpoints and broad SQL grants.
- Check whether vendor ingress still receives V1 payloads.
- Handle old queues, retries, DLQs, archive/BI exports per retention.
- Check vendor backup/subprocessor copy status and data return/deletion.
- Rehearse restores so old sharing code/data do not resurrect.
- Close by **per-target evidence**, keeping PARTIAL/UNKNOWN where unprovable.

### 34.6. Options when a vendor does not support projections

If a partner only has an API accepting full data, discuss **contract extensions, vendor API customization, approved minimal alternate workflows, or switching services**. Do not fabricate dummy values for missing fields that corrupt critical data; nor treat a vendor's technical limitation as proof that excess data is authorized.

## 35. Case study: Three partners processing one delivery order

### 35.1. Hypothetical context

A Spring Boot delivery platform stores:

~~~text
orders(
  tenant_ref,
  order_ref,
  customer_ref,
  recipient_name,
  recipient_phone,
  recipient_email,
  delivery_address,
  delivery_note,
  status,
  delivery_zone,
  order_total,
  currency,
  payment_reference,
  delivered_at,
  proof_document_ref,
  internal_risk_score
)

share_contracts(
  contract_ref, recipient_ref, purpose_ref,
  allowed_field_set_ref, row_scope_ref,
  retention_ref, policy_version
)
~~~

There are three recipients:

1. **Partner Status** needs status and update timestamp for assigned orders.
2. **Notification Vendor** needs to send SMS when an order is delivered; may need phone number per approved workflow.
3. **Payment Reconciliation** needs to reconcile transactions by reference/amount/currency and payment state, not delivery notes.

Additionally, **BI analytics** needs order counts per zone, and **Support Escalation** occasionally inspects proof documents. Neither may assume shared permissions with the three recipients above.

### 35.2. Legacy design

~~~text
Order Service
  -> JSON.stringify(orderEntity)
  -> shared Kafka topic
  -> Partner Status
  -> Notification Vendor
  -> Payment Vendor
  -> BI
  -> Support Tool
~~~

An `OrderEntity` holds phone, email, address, free text, proof URL, payment reference, and internal risk score. Every consumer receives data beyond its purpose, while **Kafka retries, logs, and the data lake** retain auxiliary copies. Using one shared topic makes broker subscription ACLs overly broad.

### 35.3. New data-sharing matrix

| Recipient | Approved purpose | Fields needed in sample design | Fields excluded from send path |
| --- | --- | --- | --- |
| Status Partner | Status synchronization | `partnerShipmentRef`, `status`, `statusTime` | Phone, address, note, payment, PDF |
| Notification Vendor | Send a notification | `notificationIntentRef` or scoped contact on approved request + template code; API-dependent | Full `OrderEntity`, fraud score, proof PDF |
| Payment Reconciliation | Reconcile amounts/transactions | `partnerPaymentRef`, `amount`, `currency`, `paymentState` | Address, note, phone, fraud score |
| BI Analytics | Aggregate delivery performance | `timeBucket`, `zoneBand`, `orderCount` after inference review | Row-level contacts/raw IDs |
| Support escalation | Evidence for approved case | Scoped `caseRef`, proof viewer, or redacted document | Whole bucket and all customer notes |
| QA/demo vendor | Integration testing | Synthetic fixtures and fake references | Production snapshots |

This is an illustrative exercise, not an assertion that every notification vendor requires phone numbers in payloads. If using a **restricted contact gateway** and a vendor API supporting tokens, consider that option. If a vendor strictly requires a real number, grant it for the exact workflow/TTL rather than placing it in a shared status topic.

### 35.4. Improved architecture

~~~mermaid
flowchart TD
    A[(Private order source)] --> B[Data classification and owner catalog]
    A --> C[Verified share decision / row scope]
    B --> C
    C --> D[Status DTO]
    C --> E[Notification intent]
    C --> F[Payment DTO]
    C --> G[BI aggregate]
    D --> H[Status Partner]
    E --> I[Restricted contact gateway]
    I --> J[Notification Vendor]
    F --> K[Payment Vendor]
    G --> L[BI]
    M[Audit/contract ledger] --> C
    N[Deletion/correction ledger] --> C
    N --> H
    N --> J
    N --> K
    N --> L
~~~

### 35.5. Illustrative data contract designs

~~~json
{
  "contractRef": "PARTNER-STATUS-V2",
  "recipientRef": "STATUS-PARTNER-DEMO",
  "purposeRef": "delivery_status_sync",
  "allowedFields": [
    "partnerShipmentRef",
    "status",
    "statusTime"
  ],
  "rowScopeRef": "ASSIGNED_SHIPMENTS_ONLY",
  "allowedOperations": ["NOTIFY"],
  "classificationDecisionRef": "CLASS-STATUS-V2",
  "retentionPolicyRef": "STATUS-SYNC-LIFECYCLE"
}
~~~

~~~json
{
  "contractRef": "PAYMENT-RECONCILIATION-V1",
  "recipientRef": "PAYMENT-PARTNER-DEMO",
  "purposeRef": "authorized_payment_reconciliation",
  "allowedFields": [
    "partnerPaymentRef",
    "amount",
    "currency",
    "paymentState"
  ],
  "rowScopeRef": "AUTHORIZED_PAYMENT_TRANSACTIONS",
  "allowedOperations": ["RECONCILE"],
  "classificationDecisionRef": "CLASS-PAYMENT-V1",
  "retentionPolicyRef": "PAYMENT-RECON-LIFECYCLE"
}
~~~

Both contracts use synthetic references and lack runtime enforcement alone. Each workflow must resolve **trusted source, tenant, and recipient mapping** rather than using client-supplied `partnerRef`.

### 35.6. Failure cases to prevent

1. Status DTO gains a `recipientPhone` field in a new version.
2. Partner Status receives tenant B as well because a query lacks a tenant predicate.
3. Notification worker sends full `CustomerEntity` to provider logs.
4. Payment reconciliation receives delivery notes containing health details.
5. An endpoint returns a signed proof PDF URL to a partner needing only status.
6. BI export has a one-row small group and exact timestamps.
7. SaaS support ticket attaches a CSV containing all columns.
8. Vendor offboards yet OAuth refresh tokens remain active.
9. Producer rolls back to `OrderEntity` V1 when V2 endpoint times out.
10. A replay job re-sends files after purpose expiry.
11. Vendor routes raw requests to another unreviewed AI model.
12. Source correction/deletion is not reflected downstream.
13. APM config captures full payloads even though the frontend minimized bodies.
14. A read-only database account still has `SELECT` on the full table.
15. Unknown schema metadata gets serialized through.

### 35.7. Implementation runbook

1. Inventory fields/recipients/purposes/data copy locations.
2. Classify raw and derived fields, including phones/notes/document metadata.
3. Define field needs via acceptance criteria per partner.
4. Create recipient-specific mappings/aliases and trusted row scopes.
5. Approve contract versions, subprocessors/regions, and retention.
6. Create DTOs/SQL views/field allowlists with explicit columns.
7. Block direct table/legacy export bypasses and broad topic subscriptions.
8. Inspect actual JSON/CSV/files/headers and outbound URLs.
9. Test wrong-tenant, added fields, unknown schemas, replays.
10. Separate notification contact lookup from status-only fan-out.
11. Cap logs, DLQs, caches, signed URLs, and provider copies.
12. Roll out per recipient and monitor contract drift.
13. Retire V1 paths and unused credentials.
14. Reconcile retention/deletion/correction, backups, and vendor exit.
15. Store metadata-only audits/evidence per target.
16. Close overall only when in-scope paths have evidence.

### 35.8. Hypothetical acceptance results

~~~text
STATUS_PROJECTION_FIELDS:       VERIFIED
STATUS_TENANT_SCOPE:            VERIFIED
PAYMENT_PROJECTION_FIELDS:      VERIFIED
NOTIFICATION_CONTACT_BOUNDARY:  VERIFIED
PRODUCER_OUTBOX_AND_LOGS:        VERIFIED
LEGACY_FULL_ENTITY_KAFKA_TOPIC: PENDING_RETENTION
BI_OLD_EXPORTS:                 PARTIAL
VENDOR_SUBPROCESSOR_COPIES:     UNKNOWN
RESTORE_GATE_REPLAY:            PENDING_TEST
OVERALL:                        PARTIAL
~~~

The **PARTIAL** status is accurate in this example. Never claim all exposures are resolved just because the new DTO is clean; V1 copies/exports/logs and recipients still require evaluation.

### 35.9. Practice questions

1. Why does a status-only partner not need the full `CustomerEntity`?
2. In which workflow is the `phone` field allowed, and why must it not be emitted on a shared topic?
3. Is dropping phone while keeping exact GPS/timestamps sufficient for privacy?
4. Why can `partnerShipmentRef` still be linkable?
5. Does a backward-compatible schema guarantee a new field is authorized?
6. Is a read-only database role the same as a view-only role?
7. Does a recipient returning HTTP 200 mean data was deleted on time?
8. When must a new subprocessor be re-reviewed?
9. Why does a signed URL carry risk even if the JSON body has only one field?
10. Should correction and deletion reconciliations re-send full old values?
11. If a vendor needs an extra field, what must the team prove?
12. Why must retries/DLQs and APM appear in the data-flow inventory?
13. Can a BI `COUNT` reveal an individual within a set?
14. To guarantee row scope, where should `tenantRef` come from?
15. Which negative tests prove out-of-contract fields are never emitted?
16. Which outcomes must remain `UNKNOWN` instead of `VERIFIED`?

## 36. End-to-end test suite for Minimum shared fields

| Scenario | Desired outcome |
| --- | --- |
| Partner needs only status | Send `partnerRef`/status/time, not full entity |
| Mapper auto-adds `recipientPhone` | Contract test FAILS |
| Unknown nested metadata | Reject or review, never auto-forward |
| New field labeled Restricted | Reapproval before egress |
| JSON Schema `additionalProperties=false` | Reject unexpected keys in applicable validator |
| JSON Schema `format: date-time` not enabled | Business validator still checks timestamps |
| Partner A assigned tenant A order | ALLOW exact row/fields |
| Partner A requests tenant B order | DENY, emit zero bytes |
| Two tenants share same local `orderRef` | Never mis-join tenants |
| Client sends forged `tenantRef` | Must not be used as authority |
| Operator uses service admin credentials | Least-privilege guardrail FAILS |
| Vendor role direct `SELECT` on base table | Effective permission probe FAILS |
| API hides field yet CSV export includes it | Cross-channel contract test FAILS |
| Producer rolls back to full-entity serializer | Safe rollback DENY/quarantine |
| Broker key contains customer email | Field minimization FAILS |
| Trace baggage contains user phone | Sanitize/reject |
| Signed document URL in webhook | Reject, use scoped ref |
| Partner needs only `evidenceAvailable` flag | Do not send raw PDF |
| PDF masks image yet text layer remains | Document validation FAILS |
| Hidden Excel sheets contain contacts | Export validation FAILS |
| SQL `SELECT *` in partner export | Static/dynamic contract check FAILS |
| CSV free text starts with formula trigger | Output encoding neutralization test |
| Masked phone yet address remains | Privacy review FAILS |
| Customer hash vulnerable to dictionary re-identification | Linkability review |
| One zone has one order | Aggregate inference review |
| Unnecessary exact timestamp | Coarsen per contract |
| Notification vendor needs only intent token | Do not send full customer profile |
| Payment vendor receives `deliveryNote` | Schema/purpose test FAILS |
| Wrong vendor endpoint configured | Destination allowlist test DENY |
| OAuth connector asks for all files | Scope review DENY |
| Vendor account changes tenant mapping | Revalidate roles/row scope |
| SaaS folder inherits external guest | Effective ACL review |
| New cross-region replica | Location/processor re-review |
| AI subprocessor adds model provider | Onward processing approval required |
| DLP hits unscannable OCR file | REVIEW/QUARANTINE per policy |
| DLP scanner emits zero alerts | Do not assume everything is clean |
| Partner webhook retries duplicate | Idempotent outcomes, no extra fields |
| DLQ logs raw exception/request | Log copy test FAILS |
| API 401 returns full payload in error | Security/telemetry test FAILS |
| Partner V1 version still archived | Copy lifecycle tracked |
| Vendor backup retains legacy fields | Do not mark disposed verified |
| Source deletes then stale replay updates | Reconciliation blocks data resurrection |
| Source correction updates phone | Do not emit phone to status partner |
| Source classification upgraded to Restricted | Trigger contract/field review |
| Expired purpose yet token remains | Revoke access + verify deny |
| Revoked access yet downloaded CSV remains | Separate external copy status |
| Vendor ACK delete yet subprocessor hasn't | Overall PARTIAL |
| Retention/hold on same asset | Preserve narrowly, stop unrelated sharing |
| Metrics label contains `customerRef` | Observability privacy test FAILS |
| BI report filter allows differencing | Inference/query review |
| Direct table grant to partner | Access governance FAILS |
| Policy engine unavailable | No fallback to all fields |
| Producer emits valid schema but wrong row | Authorization test FAILS |
| Source status and payment amount mismatched | Contract correctness test FAILS |
| New vendor contract lacks owner/purpose | DENY/REVIEW |
| Old file download link remains open | Verify effective expiry/invalidation |
| Recovery restores old broad grants | Reapply current policy before serving |
| Test payload uses real contact | Test data policy FAILS |
| Provider logs retained outside review | Record UNKNOWN/review |
| Batch archive includes hidden customer columns | File-content validation FAILS |
| Test shows DTO exact fields only | Do not treat entire pipeline as VERIFIED |
| App sends recipient-specific alias | Check mapping and no cross-vendor reuse |
| Schema change request lacks data category | Governance CI rejects |
| Bulk export exceeds approved rows | Deny/approval required |

### 36.1. Given–When–Then

~~~text
Given:
  - status partner is approved for three fields
  - source entity gains recipientPhone and supportNotes
When:
  - producer emits an event after the schema change
Then:
  - actual serialized body contains only the approved field set
  - raw contacts/notes do not enter headers, URLs, DLQs, or logs
  - schema change does not auto-open the contract for the partner

Given:
  - partners A and B share local orderRef=041
  - caller holds credentials for partner A
When:
  - partner A requests tenant B data
Then:
  - server-trusted partner-to-resource mapping denies
  - no signed URL or payload is returned
  - safe audit metadata is logged without raw records

Given:
  - data owner corrects a sensitive source field
  - status partner has no permission to receive that field
When:
  - correction propagation runs
Then:
  - status partner receives neither raw old nor new values
  - recipients needing correction are handled under separate contracts
  - downstream copies are reconciled per target

Given:
  - a primary vendor contract ends
  - backups and subprocessors still hold vendor copies
When:
  - vendor exit workflow executes
Then:
  - credentials/grants/export jobs are revoked
  - each copy target holds a disposition/evidence state
  - overall is not VERIFIED while external unknowns remain

Given:
  - a V2 webhook fails and a retry job wants to fall back to V1
  - V1 contains full OrderEntity
When:
  - failure handling runs
Then:
  - full V1 payload is not sent
  - use safe retry/quarantine or approved projection
  - preserve idempotency and log error metadata-only
~~~

## 37. Common mistakes

**Mistake 1 — "Just have the vendor sign an NDA."** Contractual confidentiality does not replace field and purpose decisions.

**Mistake 2 — "Trusted partners can receive the whole entity."** Trust needs scope; there is no default permission across all columns.

**Mistake 3 — "Few fields means surely safe."** A single token or unique identifier can expose permissions.

**Mistake 4 — "Masking phone makes it anonymous."** Addresses, timestamps, join keys, and metadata can re-identify.

**Mistake 5 — "Send everything to the vendor and let them drop extra fields."** Data has already crossed the boundary.

**Mistake 6 — "One allowlist fits all vendors."** Purposes and recipients differ, so fields must differ.

**Mistake 7 — "Having JSON Schema is enough."** Schema does not decide tenant/record ownership.

**Mistake 8 — "Schema-compatible means the new field is permitted."** Business approval and privacy review are still needed.

**Mistake 9 — "Blocking a few fields via blacklist is enough."** New columns may not be on the blacklist.

**Mistake 10 — "Read-only role means reading only three columns."** `SELECT` on the base table still grants overly broad access.

**Mistake 11 — "Opaque IDs are no longer personal data."** Mappings and linkability can still exist.

**Mistake 12 — "A URL without PII is harmless."** A signed URL is a bearer capability and the target file may be full of data.

**Mistake 13 — "The PDF image is redacted, so it's clean."** Text layers, OCR, and versions may still hold raw data.

**Mistake 14 — "No need to check retries/DLQs."** They are separate copies with their own retention.

**Mistake 15 — "Vendor in an approved region means sharing is valid."** Region does not replace field/purpose authorization.

**Mistake 16 — "Encrypting the entire OrderEntity solves oversharing."** A recipient holding the key still receives excess data.

**Mistake 17 — "The marketing vendor uses the same SaaS as email service, so it can use contact data."** Purposes and recipients differ.

**Mistake 18 — "URL expired means all files are deleted."** Downloads, caches, and backups persist independently.

**Mistake 19 — "Vendor ACK means data deleted."** ACK does not prove all copies/subprocessors were deleted.

**Mistake 20 — "DLP reported nothing, so there is no leakage."** False negatives and unscannable formats exist.

**Mistake 21 — "`SELECT *` is convenient for schema evolution."** It can silently expose sensitive data in exports.

**Mistake 22 — "`TraceId` carries tenant, so it can be used for auth."** Tracing metadata is not a trusted identity source.

**Mistake 23 — "A status event needs the entire history."** Time/record scope must be justified per task.

**Mistake 24 — "There is a hold, so every recipient can keep viewing."** Preservation does not change processing permissions.

**Mistake 25 — "Updating source code fixes old data."** Old V1 streams, logs, files, and vendor copies still need reconciliation.

## 38. Checklist before sharing data fields with third parties

- **Owner:** Accountable person exists for source asset and contract.
- **Recipient:** Exact vendor service/account/project/endpoint identified.
- **Purpose:** Concrete task, not "just in case for later."
- **Field matrix:** Each field has a reason and classification.
- **Records:** Tenant/resource/case/time-window scope from trusted sources.
- **Precision:** Coarse/derived fields used if sufficient for workflow.
- **Identifiers:** Opaque/recipient-specific references and linkability review.
- **No full entity:** Explicit DTO/SQL fields instead of `SELECT *` or auto-serializers.
- **Unknown fields:** Default restrict/review, no arbitrary metadata forwarding.
- **Free text:** Omit when unneeded; scan/review when strictly required.
- **Files:** PDF/OCR/EXIF/attachments/versions checked.
- **Sensitive URLs:** Do not emit signed URLs/tokens out of purpose.
- **Schema/version:** JSON/Avro/Proto/CSV contracts and change gates.
- **Authorization:** Verified principal, tenant/record/field permissions.
- **Bulk/export:** Limits on actions, rows, frequency, and file copies.
- **Direct paths:** DB roles, cloud IAM, SaaS ACLs, warehouse shares reviewed.
- **Transport:** Authenticated channels, TLS, endpoint allowlists, and secrets.
- **Region/subprocessor:** Actual data paths and onward recipients reviewed.
- **Encryption/KMS:** Appropriate key rights; never replaces omission.
- **Analytics/AI:** Training/reuse purpose and feature projections approved.
- **Logging:** Metadata-only; raw payloads/tokens kept out of APM/DLQs.
- **DLP:** Pre-egress coverage and uncertainty managed.
- **Retention:** Owner/policy, backup/restore, and vendor exit plan.
- **Corrections:** Incorrect data can be updated at scoped recipients.
- **Deletion:** Tombstones/revokes are not automatically physical erasure.
- **Access lifecycle:** Expiry/reapproval and old grants revoked.
- **Exceptions:** Scope, owner, compensating controls, and expiry.
- **Test data:** Synthetic examples, never real production raw data as proof.
- **Negative tests:** Wrong tenant, unknown field, leaked secret, schema drift.
- **Serialization:** Inspect actual body/keys/headers/attachments/CSV bytes.
- **Contract monitoring:** Field expansion, changes, drift, and unverified exports.
- **Incident:** Containment and per-target downstream reconciliation exist.
- **Evidence:** `APPROVED`, `SENT`, `APPLIED`, `REVOKED`, `DISPOSED` distinguished.
- **Honest closure:** `UNKNOWN`/`PARTIAL` when external copies remain unverified.

## 39. Summary

**Minimum shared fields** is one of the most practical ways to apply data classification and minimization when data crosses third-party boundaries: **pick the right fields, right rows, right granularity, right recipient, right purpose, and right lifecycle**. It is not just clean JSON design; it requires **data inventory, classification, source ownership, policy-as-code, explicit producer projections, trusted tenant/record authorization, contract/version controls, and testing actual emitted bytes**.

The implementation workflow is **define vendor task → build minimal field and record matrix → choose controlled transforms/aliases → approve contracts, onward processors, and retention → enforce via SQL/DTO/gateway/IAM → run positive/negative tests on body/headers/files/logs → monitor schema/recipient drift → handle corrections, revocations, deletions, backups, and vendor exit → record separate evidence per target**.

The desired outcome is that the third party **receives the exact information needed to perform its valid task without extra data or unnecessary access rights**. A signed contract, an API returning HTTP 200, or a DTO without a phone field **does not prove the entire data flow is minimized**; unverified copies or sharing paths must remain **PENDING, PARTIAL, or UNKNOWN** rather than being declared completely safe.
