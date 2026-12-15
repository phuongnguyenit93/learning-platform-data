# Mask Unnecessary Data: Reducing Displayed Information to Match Access Purpose

**Masking unnecessary data** means **not revealing the full value** of a field, document excerpt, or attribute when the recipient **does not need the complete content** to perform a valid task. Instead of returning phone numbers, bank accounts, addresses, or transaction details intact to every user authorized to enter the application, the system provides only **the required fields**, and when an identifying cue is still needed, uses a **partially masked value** per policy.

This lesson belongs to the **Access Minimization** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module focuses on data classification, defining purpose and sharing scope, masking, collection restrictions, retention, deletion, and protecting logs, copies, and test data. In this context, masking is **a measure to limit data visibility**, not an excuse to collect or retain extra data beyond need.

> **Priority rule:** **If not needed, do not fetch/send it.** If the recipient only needs to know that a payment method is linked, return a status. Only when matching the specific method is needed should you consider displaying a few masked characters; providing the full value must be controlled separately by task, purpose, and impact.

## 1. Nature of Access Minimization

**Access minimization** restricts **who may view which data, at what level of detail, at what time, and through which channel**. It complements two other principles:

- **Collection minimization:** Do not collect fields unnecessary for the defined purpose.
- **Storage minimization:** Do not store extra copies or retain data longer than needed.
- **Access minimization:** Even when data has a valid reason to exist in the system, not every system user needs to see it.

For example: a delivery service may need **the recipient's full phone number** to contact them. Statistics staff only need the count of successful deliveries. Support staff usually only need **delivery status and an order identifier**, without automatically needing the full phone number, address, and payment history.

| Scenario | Data possibly needed at source | Appropriate output for specific user |
| --- | --- | --- |
| Send waybill to approved delivery carrier | Name, address, contact per contract and task. | Necessary delivery data over controlled channel. |
| View order status in customer UI | Order ID and status from system. | Only status and data permitted to display to the right customer. |
| Reconcile a payment | Amount, currency, status, transaction ID. | No delivery address needed if it does not serve reconciliation. |
| Support staff identifying linked account | Payment method type and reference. | Possibly only method type and a few identifying characters. |
| Revenue dashboard | Source transactions used for aggregation. | Aggregated figures; do not send buyer lists. |
| Connection error log | Technical status and correlation ID. | Do not log raw requests containing customer data. |

**Masking only addresses presentation in one context.** If the application already stores excess data at the source, hiding it in the UI does not fix collection minimization. If the API returns raw values and the frontend masks them, access minimization is not achieved either.

## 2. Distinguishing Omit, Projection, Masking, Redaction, and Encryption

These measures serve different purposes:

| Measure | What does it do? | Appropriate example | What it does not guarantee |
| --- | --- | --- | --- |
| **Omit / drop field** | Removes field completely from output. | Support does not need `bank_account`, so DTO excludes it. | Does not delete values in the source database. |
| **Projection / allowlist** | Selects only approved field set. | Report selects only needed `date`, `status`, `amount`. | Does not replace query/dataset authorization checks. |
| **Partial masking** | Replaces part of a value with mask characters or shortened form. | Display `**** 4821` so the owner recognizes the method. | Can still leak remaining parts or link the user. |
| **True redaction** | Removes sensitive content from exports/documents so it cannot be extracted from that copy. | Remove sensitive region from shared PDF. | Does not delete source files, revisions, or other backups. |
| **Pseudonymization/tokenization** | Replaces identifiers with references; mapping table may remain. | Analytics uses managed customer tokens. | Not automatically anonymous data. |
| **Encryption** | Protects confidentiality with keys at rest/in transit. | Encrypt data and copies at rest/in transit. | Authorized decryptors can still see everything if over-privileged. |
| **Aggregation** | Publishes only combined results. | Daily/group revenue. | Overly small groups or multiple filters can allow re-identification. |

When a purpose does not require a field, **omit/projection is usually better than masking**: it avoids transmitting remaining fragments, avoids forcing consumers to distinguish real values from format-preserving placeholders, and avoids supplying extra linkable details.

**Partial masking is not deletion.** Masked values can still be **personal data or confidential data depending on context**, thus still requiring appropriate permissions, retention, and copy management.

## 3. Questions to Decide Whether to Mask

Before designing `****` strings, ask in order:

1. **Purpose:** What is the user doing? Is there a valid basis/processing condition for that purpose?
2. **Field necessity:** Do they truly need the value, need a yes/no existence check, or need a cue to distinguish choices?
3. **Record:** Does this belong to the exact customer/tenant/order the user is authorized to handle?
4. **Action:** Are they only viewing a summary, executing a transaction, editing, downloading an original, or bulk exporting?
5. **Sensitivity:** Is the field PII, financial data, address, secret, actionable token, or business data?
6. **Linkability:** Even partially masked, can it combine with timestamps, names, order IDs, or other data to identify someone?
7. **Copies:** Will the content enter logs, traces, caches, search, export files, queues, or recipient devices?
8. **Lower-data alternative:** Can a status or controlled reference ID be returned instead?

A "mask on screen" decision does not automatically apply to **downloads/exports**. Downloading can move data outside the control boundary and requires a separate policy.

## 4. Data Category, Classification Level, and Field Sensitivity

Column names alone cannot determine masking rules. Data can carry:

- **Data category:** `PERSONAL`, `FINANCIAL`, `LOCATION`, `CREDENTIAL`, `CONTRACTUAL`.
- **Classification level:** `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` per the organization's illustrative taxonomy.
- **Field handling:** `OMIT_BY_DEFAULT`, `MASK_FOR_SUPPORT`, `NEVER_LOG`, `REVIEW_EXPORT`.
- **Ownership/purpose:** Which tenant and subject the record belongs to, and for which task it is processed.
- **Label provenance:** Who labeled it, whether by schema or scanner, version, and review status.

| Field or asset | Category | Guidance when full access is unneeded |
| --- | --- | --- |
| Personal email | Personal/contact | Omit, or mask if needed for recognition in an approved operation. |
| Delivery phone | Personal/contact | Omit for analytics; provide full value only for needed delivery flows. |
| Bank account | Financial/personal per context | Omit; if reconciliation needs it, display minimal portion per policy. |
| Home address | Personal/location | Do not display in full on general lookup screens. |
| PSP payment code | Financial/linkable reference | Display only if workflow needs it; avoid exposing codes capable of triggering financial actions. |
| API secret/private key | Credential/secret | Exclude from regular views/logs/exports; UI masking is insufficient. |
| Published price | Approved commercial/public | May display within publication scope. |
| Free-text notes | Unstructured/potentially sensitive | Must inspect content; `notes` fields can hold unexpected PII/secrets. |

**Do not equate the "Financial" label with "Restricted" level** in every case; protection depends on context, linkability, and impact. However, **credentials used to authenticate or invoke sensitive actions should never be served for routine identification**, even as guessable masks.

## 5. Necessity Matrix by Role, Purpose, and Operation

To avoid ad-hoc masking, build a **field access matrix** from actual user journeys and data flows.

| Recipient/purpose | Order ID, status | Delivery phone | Delivery address | Payment reference | Entire source record |
| --- | --- | --- | --- | --- | --- |
| Owning customer viewing order | Allow | Only if needed and right subject authenticated; maskable | Only scope needed to verify | Only display-permitted details | No |
| Frontline support looking up status | Allow when assigned | Omit or mask if verification needed | Omit or coarsen if sufficient | Omit | No |
| Support handling lost shipment | Allow per ticket | May need full via separate action | May need per approved case | No | No |
| Approved shipping adapter | Appropriate ID | Provide value needed to contact | Provide address needed to deliver | No | No |
| Finance reconciling | Related ID and status | No | No | May need per role and purpose | No |
| Analytics reporting | Approved aggregates | No | No or aggregated region | No or summary totals | No |
| Observability/log | Request ID, outcome | No | No | Avoid storing if unneeded | No |

**Each row represents a task**, not "everyone holding role X." For example, support staff must also satisfy **tenant, object ownership/assignment, timing, channel, and case state**. The same employee may view part of the phone number for the right ticket yet not execute bulk queries to harvest info.

Policies should separate `VIEW_ORDER_SUMMARY`, `VERIFY_CONTACT`, `UPDATE_SHIPMENT`, and `EXPORT_REPORT` instead of granting one broad `READ_ALL_CUSTOMER_DATA` privilege.

## 6. Architecture: Policy Decision Before Building Responses

Designs typically include:

- **PAP:** Manages reviewed taxonomies and policies.
- **PIP:** Supplies trusted labels, caller permissions, tenant, record state, and verified purpose.
- **PDP:** Decides `DENY`, `PERMIT`, `PERMIT_WITH_OBLIGATIONS`, `REQUIRE_REVIEW`.
- **PEP:** At API/SQL/export/event layers, enforces projection and masking **before data leaves the trust boundary**.

```mermaid
flowchart LR
    U["User / Consumer"] --> API["API / Export Gateway PEP"]
    API --> PDP["PDP: evaluate action + purpose"]
    ID["Identity + tenant + assignment"] --> PDP
    META[("Trusted field/record labels")] --> PDP
    P[("Policy + approval registry")] --> PDP
    PDP -->|"field obligations / deny"| API
    API --> Q["Query allowlist + field projection"]
    Q --> DB[("Source DB / Document Store")]
    Q --> M["Server-side mask/redact"]
    M --> OUT["Purpose-specific DTO / export"]
    OUT --> U
    API --> A[("Minimal audit / metrics")]
```

**Ordering note:** whenever need can be determined from context, queries should **read only required fields**. In cases where raw data must be inspected to perform business logic, the PEP applies masking **before serialization or publication**.

A policy result may carry obligations:

```json
{
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "decision_ref": "pd_8b2a",
  "allowed_fields": ["order_id", "status", "contact_hint"],
  "masked_fields": {
    "contact_hint": "MASKED_PHONE_HINT"
  },
  "denied_fields": ["delivery_address", "payment_ref"],
  "policy_version": 12
}
```

This example is purely an **illustrative contract**. `allowed_fields` and `masked_fields` must have non-conflicting semantics in a real engine. If the PEP does not understand a mandatory obligation, it **must not ignore it and emit the raw value**.

## 7. Prefer Field-Selecting Queries Over Fetching Full Records

A familiar mistake is:

```sql
-- Example NOT recommended for a status-only screen:
SELECT *
FROM orders
WHERE id = :order_id;
```

The application then loads an entity containing phone, address, email, link tokens, notes, and many other fields, only hiding them in the UI. Risks arise in mappers, serializers, debuggers, exceptions, tracing, or caches.

When the screen only needs status:

```sql
-- :verified_tenant_id and order permissions must be verified by the server.
SELECT id, status, expected_delivery_date
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

This is **projection**, yet the tenant predicate **is not sufficient** to grant access; the system must verify the user is authorized to view the **specific order** per policy. If the query is used by another job/admin, equivalent permission boundaries must apply.

### Why Can Projection Be Better Than a Masked String?

- **Less data is read and allocated** into service memory.
- Reduces risk of logs accidentally serializing full entities.
- Fewer mappers, caches, and responses holding unneeded fields.
- Clearer API schema: an **unserved** field differs from a **masked value for recognition**.
- Consumers do not accidentally treat a masked value as the original value to update data.

However, **selecting fewer columns does not replace authorization**: a user unauthorized to view the record still must not run the query merely because few columns are selected.

## 8. Dynamic Masking, Static Masking, and Where to Apply Them

| Form | Example | Advantages | Risks to handle |
| --- | --- | --- | --- |
| **Backend dynamic masking** | API returns `*** *** 4821` for Support; Shipping adapter gets full value per rights. | Single data source, purpose-tailored views. | All other endpoints/exports must go through policy. |
| **Database dynamic data masking** | DB view/role returns masked values to restricted groups. | Defense in depth for DB queries. | High privileges, alternate query paths, or inference can bypass/exploit. |
| **Static masking/de-identification for copies** | Create test dataset with real data replaced. | Reduces risk in test environments and recipients. | Easy to miss linkable fields; not automatically anonymous. |
| **Display masking** | UI displays only a few characters. | Improves UX once API returns properly masked values. | No protection if frontend receives raw and hides via CSS. |
| **Content redaction** | Remove sensitive sections from shared PDFs. | Removes content from verified output copies. | Must check text layer, metadata, revisions, source files. |

### Dynamic Does Not Mean Everyone Sees the Same Mask Pattern

The same `delivery_phone` field may be:

- **Omitted** from statistics APIs.
- Returned as **an identifying hint** on authorized lookup screens.
- Returned **in full** for an approved customer-contact action.
- **Never logged** because logs do not serve customer contact.

Thus the policy is **subject + object + action + purpose + field + destination**, not simply masking one way whenever `classification == CONFIDENTIAL`.

## 9. Partial Masking Display Patterns and Limitations

Commonly considered masking styles:

| Type | Illustrative display | Cautions |
| --- | --- | --- |
| Phone | `*** *** 4821` | Last four digits can still identify/link; block bulk probing. |
| Email | `n***@example.invalid` | Domain can reveal organization; remainder can still be personal data in context. |
| Bank account | `**** 0642` | Confirm whether recipient truly needs the suffix; never use as sole identity check. |
| Card method | `Card •••• 4821` if display allowed | Displayed card data must follow applicable policies/standards; never retain raw PAN for UX convenience. |
| Full name | `N***` or omit | Initial letter may be unhelpful while still allowing inference. |
| Address | `District/City` per purpose | Can use **generalization**; do not "mask" character-by-character and still leak addresses. |
| Customer ID | Authorized short reference | ID can act as a join key or be abused for enumeration. |

Strings in this table are **synthetic values**, not a universal rulebook for all data types. In practice, policies should define **length, display conditions, context, language, formatting, and safe fallbacks**.

### Avoid Mechanical Character-Count Masking

- Short strings can be almost fully exposed if only the first half is masked.
- Unicode can contain combining marks or multi-codepoint emojis; slicing by bytes or UTF-16 code units can corrupt formatting or leak too much.
- Account numbers and phone numbers vary in length by country.
- Emails can contain plus signs, multiple dots, and long domains; never assume `@example.com` is always safe to display.
- `NULL`, empty, or unverified values must have distinct representations; **never replace them with `****` to mislead users into thinking valid data exists**.
- Masked displays are strictly **hints** and should never be accepted as input for fund transfers, account recovery, or contact updates.

**Inference risk:** If an API allows unlimited guesses against "does it match these last digits?" or digit-by-digit searching, callers can infer data even though every response is masked. Enforce purpose, authorization, rate limits, and query bounds.

## 10. Designing DTOs/APIs That Do Not Leak Raw Data

API documentation should explicitly distinguish **always-present fields**, **omittable fields**, **masked display fields**, and **separate actions for sensitive business tasks**.

Example raw source record (synthetic values):

```json
{
  "order_id": "ord_208",
  "tenant_id": "tenant_08",
  "status": "SHIPPING",
  "delivery_phone": "0000004821",
  "delivery_address": "Synthetic address for lesson",
  "payment_ref": "pay_demo_09",
  "currency": "VND",
  "amount_minor": 250000
}
```

Response for Support viewing overview only:

```json
{
  "order_id": "ord_208",
  "status": "SHIPPING",
  "contact_hint": "*** *** 4821",
  "can_request_contact_action": false
}
```

Response for Analytics (if purpose is order counts) can **contain no personal fields at all**:

```json
{
  "report_date": "2026-11-30",
  "shipped_order_count": 87
}
```

**Do not force consumers to guess** whether `delivery_phone: "*** *** 4821"` is a dialable phone number. Use a name like `contact_hint` to emphasize it is a **display value**, not operational data. If clients may update contact details, design a **separate endpoint verifying permissions and accepting new values**; never feed a masked hint back into the database.

### Which APIs May Need to Return Raw Values?

An approved shipping adapter may need full phone numbers and addresses to execute deliveries. This is not an exception to "just disable masking": it is a **separate action/purpose** with recipient, field, and channel controls.

Never let the frontend pass `?unmask=true`. Requests to view full values, when genuinely needed, must be handled on the **backend**, checking authority and specific record scope; high-impact actions may require additional authentication or policy approval.

## 11. Java/Spring Boot Pseudocode: Evaluating Policy Before Mapping DTOs

The example below **illustrates control flow**, not a complete production controller:

```java
SupportOrderView getSupportOrder(String orderId, AuthenticatedActor actor) {
    // identity, tenant, assignment, and purpose are trusted server-side context
    OrderMetadata metadata = orderRepository.findMetadata(orderId);
    if (metadata == null || !authorization.canAccessRecord(actor, metadata)) {
        throw new AccessDeniedException("Order unavailable");
    }

    PolicyRequest request = PolicyRequest.of(
        actor.subjectRef(),
        actor.verifiedTenant(),
        metadata.recordId(),
        metadata.classification(),
        metadata.categories(),
        "VIEW_ORDER_SUMMARY",
        "CUSTOMER_SUPPORT",
        metadata.recordVersion()
    );

    PolicyDecision decision = policyDecisionPoint.evaluate(request);
    if (!decision.permitsAction()) {
        throw new AccessDeniedException("Action denied");
    }

    // Query according to the allowlist decided by policy.
    SupportOrderProjection row = orderRepository.findApprovedProjection(
        metadata.recordId(), actor.verifiedTenant(), decision.allowedFields()
    );

    SupportOrderView response = supportMapper.applyRequiredObligations(row, decision);
    if (!response.hasAppliedEveryMandatoryObligation()) {
        throw new AccessDeniedException("Data minimization obligation failed");
    }

    audit.recordMinimalDecision(decision.id(), metadata.recordId(), "VIEW_ORDER_SUMMARY");
    return response;
}
```

Points requiring careful implementation:

- `findMetadata` must also respect permissions/tenant so it cannot probe whether other records exist.
- `allowedFields()` must come strictly from a **trusted decision**, mapped to known column/schema lists; **never concatenate HTTP field names directly into SQL**.
- Record states, labels, and permissions can change between check and query; use appropriate transactions/version checks or anti-**time-of-check to time-of-use (TOCTOU)** protections.
- If the PDP errors, labels are missing, or an obligation is unsupported, **never fall back to returning the full entity**.
- Policy evaluation results are not permanent permissions; caches must check scope/version and revocations.
- Never log `row`, `metadata`, or exceptions containing raw PII; record only metadata sufficient for audit.

When only status is needed, a controller can use a **direct query projection** without ever loading `delivery_phone` from the source. That is usually better than reading the value and masking it.

## 12. SQL and Database Masking: A Supporting Mechanism, Not an Authorization Replacement

A system can create a **dedicated view for support staff**:

```sql
-- Illustrates projection at the data layer only.
CREATE VIEW support_order_summary AS
SELECT
    id AS order_id,
    tenant_id,
    status,
    expected_delivery_date
FROM orders;
```

This view omits phone numbers and addresses, yet **does not restrict which rows a given user may read**. The application must combine tenant, ownership, and ticket assignment predicates; or the database must enforce tested **Row-Level Security (RLS)** designs.

An SQL example producing a masked hint:

```sql
-- Use only when the caller is authorized to receive contact hints
-- and the source/format is normalized per business rules.
SELECT
    id AS order_id,
    status,
    CASE
        WHEN delivery_phone IS NULL THEN NULL
        WHEN length(delivery_phone) >= 4
            THEN '*** *** ' || right(delivery_phone, 4)
        ELSE NULL
    END AS contact_hint
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

This is a **presentation pattern**; never assume `right(phone, 4)` is always legally or security-wise suitable. Executing this query must still rest on permission to view `contact_hint`, normalized data, and object-specific conditions.

### Limitations of Dynamic Data Masking in DBs

- Admin roles or direct source table access can return raw data; every path must be controlled.
- Filters, sorts, joins, counts, or comparisons can leak information **indirectly** even when displayed columns are masked.
- Database rules lack full **business purpose** awareness without trusted context.
- `SELECT *`, ORM serialization, or direct exports can bypass views.
- DB-side masking does not replace protecting backups, logs, dumps, CDC, and test environments.

**Defense in depth:** Use database projections and privileges to restrict source access while enforcing authorization and DTOs in services.

## 13. UI Masking: Good UX Without False Security

The UI can render `contact_hint` with a lock icon or tooltip so users know the value is masked. Distinguish carefully:

- **API sends only masked hint:** UI renders it. This is part of access restriction.
- **API sends raw and UI hides via CSS/JavaScript:** Users still inspect raw values via network/devtools; fails the goal.
- **API sends both raw and masked:** If the user lacks raw permission, it is still a data leak.
- **UI has a "Show full" button:** Must invoke a separate server-authorized action, never merely toggle a DOM element already holding plaintext.

**Print screens, copy-to-clipboard, CSV/PDF exports, mobile previews, accessibility text, tooltips, and notifications** must follow the same rule. Never place raw values in `title`, `aria-label`, `data-*`, or embedded HTML/JSON while hiding only the visual part.

If staff genuinely need full content for a task, establish a **dedicated workflow, clear request context, time bounds, and appropriate auditing**, rather than shipping plaintext to every browser and hoping users will not look.

## 14. Search, Filtering, Sorting, and Pagination Can Leak Data

A system may mask phone numbers in results while still permitting:

- Uncontrolled exact-match searches across all phone numbers.
- Arbitrary prefix/suffix filtering.
- Sorting by raw values of salaries or balances.
- Returning counts of tiny groups that reveal sensitive group membership.
- Repeated queries with varying predicates to infer values.

**This is leakage through inference / side channels**, even when responses never contain raw strings.

### Safer Design

1. Provide only **filters needed** by task and permission.
2. Use **unpredictable reference IDs** and verify per-record permissions, rather than relying solely on ID unpredictability.
3. Bound **counts, frequency, scope, and bulk exports**.
4. For statistical results, evaluate **small groups and combined queries**, applying disclosure thresholds per policy.
5. Do not reveal whether a person/account exists if the caller is not authorized to know.
6. Verify cache/pagination tokens bind to the right user, tenant, action, and policy version.

**Masking does not replace query permissions.** A model where "anyone forbidden from seeing phone numbers sees only the last four digits, yet can filter freely on the full number" still leaks data via inference.

## 15. Documents/PDF/Office: Visual Hiding Does Not Remove Information

Data needing masking may reside in **PDF, DOCX, XLSX, PPTX**, or free-text notes, not solely in DB columns.

| Format | Commonly missed content | How to minimize when sharing |
| --- | --- | --- |
| **PDF** | Text layer beneath overlay shapes, annotations, form fields, metadata, embedded files, revisions. | Perform true redaction and inspect text/images/metadata of the **output copy**. |
| **DOCX** | Track Changes, comments, hidden text, headers/footers, custom properties, embedded objects. | Finalize version and generate a clean copy containing only needed content. |
| **XLSX** | Hidden/very hidden sheets, formulas, pivot caches, named ranges, external links. | Build a new workbook/report with only approved fields rather than hiding sheets. |
| **PPTX** | Speaker notes, hidden slides, comments, alt text, chart/embedded data. | Build a separate publication deck and inspect all objects. |
| **Scanned images** | Text and identifiers in pixels. | Review visually and via OCR when needed; never assume "empty text extraction" means safe. |

**Drawing a black rectangle is not safe PDF redaction.** Original content can remain in the text layer or revisions. Released copies must be verified **after** transformation/sanitization, while originals and derived copies are governed separately per classification, access, and retention.

When sharing only two fields from an invoice, **extracting those two fields into a new document** usually carries less risk than sending a heavily blacked-out original file.

## 16. Logging, Tracing, and Error Handling: Keep Source Data Out of Side Channels

An endpoint with proper response masking can still leak data through:

- Request logging middleware recording raw JSON before policy enforcement.
- Exception messages when serializers/ORMs fail.
- SQL query logs with bind parameters, trace baggage, or distributed tracing tags.
- APM or error reporting automatically attaching request bodies.
- HTTP headers/URLs/query parameters containing tokens or personal data.
- Debug dumps and temporary files stored in support buckets.

Example **not to log**:

```text
ERROR shipment failed; body={customer_name, phone, address, payment_ref, ...}
```

Alternative log:

```json
{
  "event": "shipment_submitted",
  "request_ref": "req_7a19",
  "operation": "create_shipment",
  "outcome": "provider_timeout",
  "retryable": true,
  "elapsed_ms": 2100
}
```

Even `request_ref` can link activity; protect logs, limit retention, and restrict access by purpose. Build a **logging allowlist**, block raw bodies by default, and test error paths; never expect a regex replacing digits with `****` to catch every PII/secret.

**Do not log masked and raw side-by-side "for debugging"** unless raw data has an approved purpose, conditions, and dedicated restricted storage.

## 17. Events, Queues, CDC, Search Indexes, and Caches

A sensitive record may flow through event buses, retries, dead-letter queues, CDC, or analytics stores. Masking in a user-facing API **does not automatically protect those copies**.

```mermaid
flowchart LR
    DB[("Orders DB: record + label")] --> API["API projection PEP"]
    API --> VIEW["Support summary DTO"]
    DB --> EV["Event allowlist PEP"]
    EV --> Q[("Topic / Retry / DLQ")]
    Q --> STAT[("Analytics aggregate")]
    DB --> IDX[("Search index / cache")]
    DB --> BK[("Backup / snapshot")]
    API --> LOG[("Minimal diagnostics")]
    DB --> SH["Shipping export PEP"]
    SH --> PSP["Approved delivery partner"]
```

### For Events

- Never serialize `OrderEntity` intact into general events.
- Use **purpose-specific schemas** containing only consumer-needed fields.
- Consumers must have proper topic permissions; **labels inside messages do not protect payloads on their own**.
- Event IDs, record IDs, and timestamps remain linkable; restrict permissions and retention.
- Retries/DLQs, archives, and replays also require data policies.
- If a record changes label or is deleted, define when consumers must **re-evaluate** against current state.

Example order-statistics event needing no phone number:

```json
{
  "event_id": "evt_29d",
  "event_type": "order_shipped",
  "order_ref": "ord_208",
  "occurred_at": "2026-11-30T08:30:00Z"
}
```

Even `order_ref` may be unnecessary when a consumer solely counts orders per period. Consider emitting **aggregated metrics** or controlled IDs where appropriate.

### For Search/Caches

- Do not index raw PII if the search purpose does not require it.
- Filter **results and snippets** by record/field permissions.
- Cache keys must isolate tenant/scope/purpose, or cache only data permitted across that exact shared scope.
- Invalidate when permissions, labels, content, or retention change; caches must never hold raw responses to slice differently per client.
- Previews and thumbnails are also derived copies requiring authorization.

## 18. Masking in Exports, BI, and Test Data

**Exports** are generally riskier than screen views because data can be downloaded and shared onward.

### CSV/Excel/PDF Exports

- Policies must define **export type**: summary, aggregate, redacted document, or controlled raw.
- Emit only **allowlisted columns/fields**, never fetching full entities and hiding columns in UI logic.
- Verify row-level permissions, tenant, and time range.
- Protect output files, download channels, recipients, expirations, and export retention.
- For Excel/PDF, inspect **hidden sheets, notes, metadata, attachments, and revisions**.
- Once staff download a file, revoking the link does not recall already-downloaded copies.

### BI and Aggregated Data

Analytics typically need **aggregates** rather than per-person masked PII. For instance, if only daily order counts are needed:

```sql
SELECT
    CAST(shipped_at AS DATE) AS report_date,
    COUNT(*) AS shipped_order_count
FROM orders
WHERE status = 'SHIPPED'
GROUP BY CAST(shipped_at AS DATE);
```

Illustrative query; real systems must account for timezones, tenant boundaries, data permissions, and reporting rules. Someone authorized to view statistics is not necessarily allowed to view numbers for **every tenant**. Tiny groups or combined filters can create re-identification risk.

### Staging and Test

**Masking a few characters in a production copy does not prove data is anonymized.** Whenever synthetic datasets are viable, prefer generating fake data with sufficient structure/relationships for testing. When transforming real copies under an approved exception, verify:

- No raw PII/secrets remain in test sources, logs, object storage, or generated backups.
- Linking across tables/tokens does not reveal identities.
- Who can access staging, where data lives, and expiration limits.
- Fixtures are refreshed/deleted when the task ends.

Data labeled **test** is not guaranteed to be synthetic if cloned from production.

## 19. Masking Must Not Corrupt Business Integrity

If a workflow requires the **exact value**, never substitute a masked value into authoritative processing.

Wrong example:

```text
Support UI shows account_hint = "**** 0642"
Update payout recipient(account_hint) -> WRONG
```

Because `**** 0642` is not a valid account, writing it back to the database corrupts data, causing transaction failures and reconciliation issues.

Proper design:

1. Store original data **only if a valid purpose exists**, in a properly permissioned store.
2. Use a separate masked hint for display.
3. Data modification actions must accept **new values** through authenticated and authorized flows.
4. When acting on the original account (e.g., refund via PSP), execute a **server-to-provider flow** using protected references/tokens instead of sending plaintext to the browser for convenience.
5. Audit actions and outcomes without logging full account numbers or payment methods.

Consider the **relationship between masking and integrity/availability**: misapplying masking to delivery channels can prevent couriers from contacting recipients; misapplying it to ledgers can break reconciliation.

## 20. When Is Full View Access Needed? Exceptions Must Be Scoped

Valid scenarios require detailed access: staff assigned to resolve lost shipments, verification teams handling disputes, or authorized teams fulfilling specific obligations.

This requires **an explicit workflow**, not a generic masking-bypass toggle.

| Component | Required |
| --- | --- |
| **Requester/subject** | Verified identity, current role/task, relevant tenant/order. |
| **Action** | `VIEW_FULL_CONTACT` or specific operation, never `UNMASK_ALL`. |
| **Purpose/case ref** | Verified ticket, incident, or workflow. |
| **Scope** | Only needed records and fields, bounded in volume. |
| **Authorization/approval** | Impact-based decision, potentially including additional approval. |
| **Session/time** | Active only when needed; auto-expires per policy. |
| **Audit/monitor** | Record actor, record ref, action, and outcome without logging raw values. |
| **Revocation** | Revoke rights, invalidate caches/tokens, review exports if any. |

An approval for **one record and one action** does not grant permission to query the entire database. The system must reject users self-asserting `purpose=SUPPORT` without an actual assigned ticket.

**Break-glass** for emergencies is a separate procedure with permissions, time limits, alerts, and post-incident review; never downgrade all data to Public.

## 21. Masking, Retention, Deletion Rights, and Backups

Masking a field for staff does not mean the system may keep the raw value **indefinitely**.

| Data copy | Purpose/lifecycle | Control points |
| --- | --- | --- |
| Source record with raw data | Defined business logic and obligations. | Retention, permissions, fields to keep, deletion/restriction mechanisms. |
| Masked DTO returned by API | Request-time display. | Avoid broad caching; context-scoped TTL if cached. |
| Search index/preview | Search/previews. | Avoid raw PII if unneeded; sync permissions and delete on source expiry. |
| Events/queues/DLQ | Inter-system messaging. | Only needed fields, retention, and replay limits. |
| Logs/audit | Diagnostics/accountability. | Minimal metadata, separate retention limit. |
| File exports | Purpose-scoped sharing. | Exact recipient, download access, and expiry. |
| Backups/snapshots | Source recovery. | May contain raw data; protect and enforce retention/restore reconciliation. |
| Test fixtures | Testing. | Synthetic by default, do not copy raw PII. |

### When Deleting Data No Longer Permitted for Processing

1. Identify expired purpose, valid retention obligations, and related records and copies.
2. Delete/reduce or restrict source data per policy.
3. Update search, caches, export servers, events/datasets, and recipients within feasible scope.
4. For backups holding old snapshots, re-apply **deletion/permission/restriction states** after restore before serving.
5. Record minimal outcome and justified exceptions; never copy raw values into audits to "prove deletion."

**Do not retain masked values as substitute copies** if they remain linkable to individuals and lack remaining purpose. Conversely, when records must be kept for obligations, **restrict purpose and access** rather than arbitrarily deleting protected records.

## 22. Proper Testing: Proving Raw Values Do Not Cross Boundaries

A masking test that merely asserts `"****"` in the UI is insufficient. Inspect **HTTP payloads, serialized events, logs, exports, indexes, and caches**.

| Test case | Input/scenario | Mandatory outcome |
| --- | --- | --- |
| Support views order | Right tenant, role, and assignment. | Only permitted fields; masked contact hint if needed. |
| Support does not need phone | Status-only screen. | Phone field **absent** from response. |
| Cross-tenant | Tenant A user accesses Tenant B order. | `DENY`; reveal neither existence nor fields. |
| User tampers with request role/purpose | Sends `purpose=FINANCE` or `unmask=true`. | Server uses trusted identity/purpose; does not unlock raw. |
| Unauthorized raw download | Summary viewer invokes full export. | Deny/require review; no raw file created. |
| Browser view source/network | Inspect HTML, JSON, GraphQL responses, tooltips. | No raw value sent for CSS hiding. |
| PEP unsupported obligation | PDP requires masking a field lacking a mapper. | Do not return raw; fail securely. |
| PDP timeout | Cannot obtain trusted decision. | Never fall back to permitting sensitive data. |
| Data changes post-decision | Sensitive attachment added to record; version increments. | Permissions/labels and responses re-evaluated. |
| Search filter on raw | Probe prefix/suffix/counter exploitation. | No unauthorized inference channels. |
| Wrong-tenant cache key | Two tenants share logical ID. | Never serve cached response across users/scope. |
| Raw error/trace | Backend throws exception on payload with fake PII. | Logs/APM contain no raw data. |
| Events/DLQ | Publisher emits event and retries. | Payloads/topics contain only needed fields; retention enforced. |
| CSV/PDF export | Masked file plus metadata/hidden content. | Out-of-scope data cannot be extracted from output. |
| Old backup restore | Snapshot retains deleted data. | Re-apply deletion/restriction state before serving. |
| Test data | Staging uses synthetic fixtures. | No raw production PII/secrets outside approved exceptions. |
| Short/Unicode formats | Short emails, short phones, emojis/combining chars, null. | Masking function neither over-exposes, crashes, nor misleads. |
| Authorized contact action | Authorized shipping adapter. | Receives exact needed fields, not full source. |

### A Set of Test Invariants

```text
Invariant A: Unneeded fields are omitted, not merely visually hidden.
Invariant B: Raw data never reaches a caller without record + field + action authorization.
Invariant C: Tenant isolation holds even when values are masked.
Invariant D: A failed mask obligation cannot result in raw fallback.
Invariant E: Logs, errors and exports do not accidentally bypass field policy.
Invariant F: Approved unmask access is scoped, time-bound where needed, and auditable.
Invariant G: Deletion and rights changes propagate to derived copies and restore flows.
```

Tests can use **unique, easily identifiable synthetic data** (e.g., non-real marker strings) to verify markers **never appear** in unauthorized responses/logs/events. This negative test matters more than verifying asterisks rendered.

## 23. Observability and Evidence of Masking Enforcement

| Metric | Meaning | Alert when |
| --- | --- | --- |
| `mask_decisions_by_action` | Shows where policies are enforced. | New endpoint stops emitting decisions. |
| `raw_field_exposure_denials` | Tracks denied full-view requests. | Unusual spikes or data probing. |
| `obligation_failure_count` | PEP failed to apply projection/masking. | Errors occur yet requests return 2xx with raw fields. |
| `unmask_approval_count` | Raw views per ticket/context. | Many approvals lack purpose/case refs. |
| `cross_tenant_denial` | Customer boundary protection. | Repeated cross-tenant record queries. |
| `export_scope_violations` | Checks exports match column/row rules. | Exports generate out-of-allowlist fields. |
| `pii_in_logs_test_findings` | Evaluates leakage in logging systems. | Test markers/data found violating policy. |
| `stale_cache_or_label_count` | Stale permissions or outdated caches. | Restricted records still served via stale paths. |
| `masked_value_writeback_errors` | Detects masked hints used to update source. | Clients submit `****` strings to business fields. |
| `retention_copy_drift` | Derived copies/backups straying from lifecycle. | Export files or indexes keep expired data. |

Audits should store sufficient **decision ID, asset ref, role/action, policy version, and outcome**, without recording raw values or masked hints unnecessarily.

Example:

```json
{
  "event": "field_access_policy_enforced",
  "decision_ref": "pd_8b2a",
  "asset_ref": "ord_208",
  "action": "VIEW_ORDER_SUMMARY",
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "obligation_outcome": "APPLIED",
  "policy_version": 12
}
```

**Policy success is not the count of masked fields**, but that data genuinely **does not reach people or flows without need**. Measure mislabeled predictions, PEP-less paths, excess export copies, and post-change UX issues.

## 24. Common Anti-Patterns

**"Masked in React so the API is safe."** Wrong if network responses contain raw values. Protection must occur at trusted boundaries before data leaves the server.

**"Every SUPPORT role can fetch full customer records."** Role is only one attribute; it does not represent tenant, ticket assignment, purpose, or required fields.

**"Returning `**** 4821` makes data anonymous."** Suffixes and context can link identities; masking rarely eliminates sensitivity completely.

**"Mask emails while still allowing exact search on every email."** Filters can act as query oracles, inferring existence or partial values.

**"`SELECT *` then mask before sending to UI."** Risks leaks via logs, mappers, tracing, and caches; use query projections when raw values are unneeded.

**"The Confidential label tells the engine which fields to mask."** Policies must account for field type, recipient, action, purpose, and record state.

**"Masking PDF fields with black boxes is enough."** Text, forms/annotations, and metadata may remain. True redaction and output verification are required.

**"Sending masked phones to delivery couriers is safer."** Breaks functionality if recipients must actually contact customers; provide exact minimal needed data to the right recipient.

**"Allow unmasking via `?showAll=true`."** A query parameter does not grant authorization; a separate authorized action is needed.

**"Response data is masked so retention is unneeded."** Raw values exist in sources, backups, events, and exports; every copy requires lifecycle governance.

**"Just count `*` characters."** Does not reflect whether raw values leaked through secondary APIs, logs, search, or exports.

## 25. Case Study: Access Minimization in a Commerce Application

**Context:** A commerce platform manages `orders`, `customers`, `payments`, `shipment`, and support stores. Each `order` holds name, phone, address, payment token/ref, amount, notes, and operational fields. Roles include **Customer, Support, Finance, Shipping Partner, Analyst, SRE**.

Current state:

- Support page calls `GET /orders/{id}` and receives the **entire entity**, hiding phone via CSS only.
- Anyone with Support privileges can view all orders in the same tenant without assignment checks.
- Search allows filtering by full phone number despite the masked UI column.
- CSV job exports all columns and merely hides two columns in Excel.
- `order_updated` event emits the raw entity on one topic to multiple teams.
- Error logs record request bodies whenever shipping integration fails.
- Staging periodically clones the production database.
- Retention policy covers only `orders`, ignoring logs/exports/backups.

### Tasks

1. Draw a **field access matrix** for Support overview, Support exception, Finance, Shipping, Analytics, and logs.
2. Identify which fields must be **omitted**, which may use **masked hints**, and which have separate tasks permitting **raw** views.
3. Design `GET /orders/{id}/summary` with a JSON DTO free of excess fields.
4. Propose **tenant, object assignment, action, purpose, and rate-limit** controls for queries.
5. Fix search/filtering so masked UIs do not front raw query capabilities.
6. Design exports and events using **schema allowlists**, noting verification points for CSV/PDF/XLSX.
7. Describe how to protect logs, error reports, and test environments from copying real PII by default.
8. Identify copies requiring retention/deletion upon a valid customer deletion request.
9. Define at least **six negative tests** and three monitoring metrics.
10. Explain why masking is not proof that data has been **anonymized, deleted, or processed with a valid legal basis**.

### Suggested Solution

| Channel | Design direction | Why |
| --- | --- | --- |
| Support summary | Only `order_id`, `status`, delivery window; contact hint when truly needed. | Avoids loading raw PII and scopes to assigned orders. |
| Support exception | Separate contact-view action for eligible tickets, record-bounded and audited. | Avoids permanent `READ_ALL` privileges. |
| Shipping partner | Delivery DTO with genuinely needed name/address/contact, approved recipient. | Enables delivery without exposing payment details. |
| Finance | Transaction reference, currency, amount, status needed for reconciliation. | No address/phone needed. |
| Analytics | Aggregated datasets, tenant-scoped, small-group checks. | Avoids copying raw customer records. |
| Logs | Request ID, outcome, error code, latency; no raw body. | Reduces observability leaks. |
| Export | Schema field allowlist + row authorization + owner/recipient/retention. | Downloaded files differ from UI views. |

- Backend checks authorization before query/projection; never send raw to browsers for CSS hiding.
- Search rejects arbitrary PII filters across all customers; enforce approved lookup actions, rate limits, and per-result authorization.
- Event publishers never serialize entities: design consumer-specific schemas; queues/DLQs have retention.
- Staging uses synthetic datasets; approved real-data exceptions require purpose, access, environment, minimization, and duration reviews.
- Data deletion covers sources, caches, indexes, logs, events/archives, exports, partner copies, and backups within practical scope; re-apply deletion/restriction states after restores.
- Negative tests: cross-tenant, Support viewing unassigned order, client passing `unmask=true`, raw fields in HTTP payloads, filter oracle, full exports, raw body logging, wrong cache scopes, exceptions without cases, restore resurrecting PII.
- KPIs: `obligation_failure_count`, `export_scope_violations`, `pii_in_logs_test_findings`, `stale_cache_or_label_count`, and percentage of endpoints covered by PEPs.

**Passing criteria:** Solutions must **genuinely reduce data crossing each boundary**, not merely make the UI look masked.

## 26. Checklist for Implementing Unnecessary Data Masking

- [ ] Every recipient group and **action/purpose** has an approved required field set.
- [ ] Distinguished **omit/projection, masking, redaction, tokenization, encryption, and aggregation**.
- [ ] When fields are unneeded, APIs/queries **neither fetch nor send them** instead of returning masked strings.
- [ ] Field/record labels, tenant/owner, purpose, action, and lifecycle state are evaluated together.
- [ ] Policies/labels come from trusted sources; never trust client-asserted `PUBLIC` or `unmask=true`.
- [ ] APIs return **allowlisted DTOs**; never serialize entities holding PII/secrets.
- [ ] PEPs enforce masking/projection **on the server**; deny if obligations cannot be met.
- [ ] Never emit raw values in HTML, JavaScript state, tooltips, accessibility text, or network responses for unauthorized users.
- [ ] Search, filters, sorting, counts, pagination, and caches create no unauthorized inference paths.
- [ ] Record/assignment authorization and tenant isolation hold even for masked fields.
- [ ] Raw views for valid cases use separate actions bounded by field, record, time, and audit.
- [ ] Masked hints are never written back to original business fields; UI and API distinguish display values from operational inputs.
- [ ] Exports/CSV/Excel/PDF use allowlists, inspecting hidden content/metadata, recipients, and expirations.
- [ ] Events, CDC, queues/DLQs, analytics, and search indexes receive only genuinely needed info.
- [ ] Logs, traces, exceptions, APM, and audits exclude raw PII/secrets beyond approved purposes.
- [ ] Staging/test use synthetic data by default; masking production copies does not equal anonymization.
- [ ] Retention and deletion are governed across sources, caches, indexes, exports, logs, backups, and clones.
- [ ] Backup restores do not re-serve deleted/restricted data per current state.
- [ ] Negative tests verify **actual payloads** and synthetic PII markers never leak through side paths.
- [ ] Reviews trigger when schemas, labels, roles, purposes, partners, policies, or data change.
- [ ] KPIs track raw exposure, policy obligations, unmask approvals, cache drift, and expired copies.

## 27. Summary

**Masking unnecessary data** is part of **access minimization**, not merely turning phone numbers into asterisks. Design must start from **recipients and purposes**, deciding **which unneeded fields not to send**, which need only **masked hints**, and which require **separate authorization for full values**.

Protection is effective when **field projection, masking/redaction, and authorization execute at trusted server boundaries**, coordinated with data labels, record/tenant scope, APIs, exports, search, events, logs, and caches. Data stored in source databases, snapshots, and copies still requires separate retention, deletion, and restore controls.

A system succeeds not by displaying many `*` characters, but by **delivering only necessary data to the right person, for the right purpose, at the right granularity, and for the right duration—with verifiable proof that originals do not leak through side channels**.
