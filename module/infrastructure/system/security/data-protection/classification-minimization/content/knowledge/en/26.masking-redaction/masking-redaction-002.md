# API response filtering — Filtering, masking, and redacting data before returning API responses

## 1. What is API response filtering?

**API response filtering** is controlling **which data is allowed to appear in an API response** based on business purpose, caller identity and permissions, record scope, sensitivity labels, and the output contract. Mechanisms may include:

- **Field omission:** omitting `payment_reference` because the task does not need it.
- **Allowlist/projection:** constructing output only from approved fields.
- **Masking:** keeping a purposeful portion of a value, such as `***1234`, and obscuring the rest.
- **Redaction:** replacing or removing all sensitive content, such as `[REDACTED]`.
- **Field-level authorization:** only callers with the appropriate permission see a field in full form.
- **Row-level authorization:** not returning any fields of a record outside the permitted scope.
- **Purpose- and recipient-aware transformation:** the same record can produce different responses for a customer, support agent, carrier, and partner.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this topic is a key practical technique of **data classification and minimization**. Data may be legitimately stored in a source system, yet **that does not mean every API consuming the source is permitted to return all of that data**.

For example, an orders table contains `customer_email`, `delivery_address`, `payment_reference`, `order_total`, and `shipment_status`. A "view delivery status" API may only need:

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "shipmentStatus": "IN_TRANSIT",
  "statusUpdatedAt": "2026-11-30T08:15:00Z"
}
~~~

This is a response **designed for purpose**, not a source entity serialized in full and then visually hidden with CSS.

### Learning objectives

After this lesson, learners can:

1. Distinguish response filtering, masking, redaction, tokenization, pseudonymization, and encryption.
2. Determine permissions across **actor × action × row × field × purpose × recipient**.
3. Design allowlist-style DTO/response contracts and restrict data starting from the query layer.
4. Handle sensitive fields in nested JSON, arrays, errors, headers, and metadata.
5. Implement a Java/Spring Boot application example that does not return entities directly.
6. Identify risks in GraphQL, gRPC, REST, batch exports, streaming, and caching.
7. Place the trust boundary properly for masking/redaction without relying on the frontend.
8. Build regression tests against field leakage, IDOR/BOLA, schema drift, and logging leaks.
9. Design monitoring, policy versioning, retention, and recipient controls.

## 2. Why does API response filtering relate directly to data minimization?

An API may hold broad database access to carry out business logic, while **the client only needs a small subset of information**. If the service returns all fields, data exposure grows across:

- Recipient devices and application memory.
- Browser developer tools, network inspectors, and mobile logs.
- Gateways, reverse proxies, and CDNs that cache responses.
- Application performance monitoring (APM) and debug traces.
- HAR files, screenshots, or support tickets.
- Third-party integrations that receive API responses and store them separately.
- AI agents/tools receiving outputs with unneeded fields.
- Exports, caches, and replay histories after source data changes.

**Returning more data than necessary is not merely a bandwidth issue.** It creates additional places where personal information and business secrets can persist, be linked, or be accessed.

### 2.1. Protection decisions must happen before egress

~~~mermaid
flowchart LR
  A["Authenticated caller"] --> B["Action + purpose authorization"]
  B --> C["Row-scoped query"]
  C --> D["Approved field projection"]
  D --> E["Field masking / redaction"]
  E --> F["Response contract validation"]
  F --> G["API response to approved recipient"]
  B -. "deny" .-> H["Minimal error"]
  F -. "audit metadata" .-> I["Protected audit"]
~~~

This is the ideal model. A legacy application may read many fields and filter in the service layer; however, whenever possible, **constrain at the query itself**, because data never loaded into service memory has fewer opportunities to end up in traces, logs, mappers, or caches.

### 2.2. Minimization across three axes

| Axis | Question | Example |
|---|---|---|
| **Rows** | Which records may the user read? | Only orders belonging to the tenant and assignment |
| **Fields** | Within that record, which fields are needed? | Only `status` and `updatedAt` |
| **Values** | Is the full value needed? | Only last 4 contact digits, rest masked |

In addition, **purpose**, **recipient**, and **duration** must be defined. An employee authorized to read a phone number for delivery is not authorized to use it for new marketing purposes merely because the API returned it.

## 3. Distinguishing filtering, masking, redaction, and related techniques

These terms are easily conflated, leading to wrong protection expectations.

| Technique | Example output | Characteristics | Not guaranteed |
|---|---|---|---|
| **Allowlist projection** | Only `status`, `updatedAt` | Returns no fields outside the contract | Does not check row permissions by itself |
| **Field omission** | No `email` key | Field does not exist in the response | Field is not logged elsewhere |
| **Partial masking** | `***1234` | Preserves enough for task recognition | Cannot be inferred or re-identified |
| **Full redaction** | `[REDACTED]` | Original value is not returned in that slot | Original is gone from DB/logs |
| **Generalization** | `30–39` instead of exact age | Reduces granularity | Cannot be inferred from field combinations |
| **Pseudonymization** | `customer_ref: C-opaque` | Replaces direct identifier with reference | Fully anonymized |
| **Tokenization** | `payment_token_ref` | Real data kept in a controlled vault/source | Token cannot be linked or looked up |
| **Hashing** | Digest of value | Useful for integrity/suitable matching | Predictable inputs immune to brute force/dictionary |
| **Encryption** | Ciphertext | Protects at rest/in transit per decryption rights | Decryption right equals valid purpose |

**Mental model recommendation:** if the task does not need a field, **omitting the field** is usually better than masking; if the task needs to distinguish values without seeing the real value, **controlled masking** may help; if quoting free text is necessary, use **sensitivity-scoped redaction**, while understanding detector reliability and errors.

### 3.1. Masking is not always anonymization

For example, a phone number `***0321` can still identify someone in a small list. In a tenant with only one contact ending in 0321, the suffix remains a linking signal. Response labels and permissions must evaluate **context, recipient set, and JOIN potential**, not merely how many characters are masked.

### 3.2. Do omission, `null`, and placeholders differ?

~~~json
{
  "contactPhone": null,
  "contactPhoneMasked": "***0321",
  "contactPhoneRedacted": "[REDACTED]"
}
~~~

These representations differ semantically:

- **Missing key**: the API does not provide this field under the contract.
- **Key with `null`**: the real value does not exist, is unknown, or is intentionally withheld; must be clearly defined.
- **Placeholder `[REDACTED]`**: can reveal the existence of redacted data.
- **Masked string**: can reveal length, format, or part of a value.

Do not mix representations arbitrarily across APIs; choose a **stable contract** and test whether field presence itself leaks information.

## 4. Starting from data classification, purpose, and recipient

Response filtering must be a **justified decision**, not just a list of fields that "look like PII."

Suppose a commerce system has:

~~~text
orders(
    order_id, tenant_id, customer_id,
    customer_name, email, phone,
    delivery_address, shipment_status,
    order_total, payment_reference,
    negotiated_discount, internal_note,
    status_updated_at
)
~~~

An illustrative matrix:

| Field | Illustrative label | Status view task | Delivery task | Reconciliation task |
|---|---|---|---|---|
| `order_id` | Confidential when subject-linked | Scoped reference | Shipment reference | Internal ID may be needed |
| `shipment_status` | Confidential by order relation | Return | Return | May not be needed |
| `status_updated_at` | Internal/Confidential by context | Return at needed granularity | May be needed | Not by default |
| `customer_name` | Restricted per policy example | Do not return | Only if needed, authorized | Not by default |
| `email` | Restricted | Do not return | One contact channel if needed | Do not return |
| `phone` | Restricted | Do not return | Only cases needing delivery | Do not return |
| `delivery_address` | Restricted | Do not return | Only active shipment being delivered | Do not return |
| `order_total` | Confidential | Do not return | Not by default | May be needed |
| `payment_reference` | Confidential/Restricted | Do not return | Do not return | Scoped token/ref only |
| `negotiated_discount` | Confidential | Do not return | Do not return | Authorized group only |
| `internal_note` | Depends on content; may be Restricted | Do not return | Do not return | Not by default |

This is a **policy example**, not a mandatory label table for every organization. Labels do not grant permissions on their own. For the same `Confidential` field, a user in another tenant is still unauthorized to read it.

### 4.1. Decision formula

~~~text
response_allowed(actor, resource, action, purpose, recipient) =
    authenticated(actor)
    AND authorized_action(actor, action)
    AND authorized_row(actor, resource)
    AND approved_purpose(actor, purpose)
    AND approved_recipient(recipient)

field_decision(field, context) =
    OMIT       if field not needed for purpose
    DENY       if field requires permission actor lacks
    MASK       if partial value is necessary and approved
    REDACT     if field/content must not be revealed
    FULL       if exact value is necessary and authorized
~~~

Depending on the API, `DENY` may fail the entire request instead of merely omitting the field. For example, a task requiring permission to read a legal record cannot be meaningfully satisfied by returning a fake object full of `null`s; it must report unauthorized or lack of valid data.

### 4.2. Fields that do not need masking still may not belong in the response

A `last_login_ip` field might not contain a name, yet is unnecessary for an order-status API. If it is outside the purpose contract, **do not return it**. Not every filter is a PII transformation: **data minimization usually starts with a field allowlist**, then considers masking.

## 5. Threat model: where do APIs commonly leak data?

| Risk | Scenario | Design control |
|---|---|---|
| **Over-serialization** | Returning ORM entity directly, exposing new fields | Explicit DTOs and contract tests |
| **BOLA/IDOR** | Changing `/orders/{id}` to someone else's order | Authorization on record and tenant |
| **Field escalation** | Client sends `fields=*&include=payment` | Server-side allowlist by principal |
| **Mass assignment / over-posting** | Uncontrolled request fields | Separate input allowlist, not conflated with response filtering |
| **Nested leakage** | `customer.profile.address` inside a child object | Recursive field policy, nested DTOs |
| **Error leakage** | Stack trace/SQL exception contains email/token | Sanitized errors, metadata-only logs |
| **Header leakage** | `Location` or custom header contains internal ID/token | Header contracts and sensitivity review |
| **GraphQL introspection/selection** | User queries exposed sensitive fields | Field resolver auth and schema design |
| **gRPC/protobuf** | New field auto-serializes into output | Separate response messages, contract checks |
| **Streaming events** | Later chunks lack filtering or cancel skips cleanup | Filter before every chunk and stream-level permissions |
| **Cross-scope caching** | Admin response served from shared cache to user | Scope-aware caching or no cache |
| **Alternate export paths** | JSON API filtered, CSV/PDF export unfiltered | Shared authorization/field policy |
| **Proxy/APM copies** | Middleware logs response before masking | Filter before egress; limit telemetry |
| **Inference** | Different errors/statuses reveal record existence | Response policy covers metadata and timing |
| **Policy drift** | Role/label changes while old cache/filter remains | Versioning, revocation, and regression tests |

### 5.1. Filtering does not replace row authorization

An API returning `{ "status": "PAID" }` for another tenant's order is still a data leak. **Field filtering can reduce impact, but does not make unauthorized access valid.**

### 5.2. Do not trust the frontend

The frontend can hide fields using conditional rendering, yet the response still appears in DevTools, network traffic, browser caches, and third-party apps. Data protection must occur **before the API sends the response**.

### 5.3. Do not trust client-asserted roles or field lists

A request:

~~~text
GET /orders/ORD-TEST-1042?fields=id,status,customerEmail
X-Requested-Role: admin
~~~

does not grant permission to receive `customerEmail`. Field selection is only a **request**; the server must check permissions and purpose via trusted identity/authorization.

## 6. Architectural principles: multi-layer filtering without relying on a single "magic sanitizer"

One way to organize boundaries:

~~~mermaid
flowchart TD
  A["User / service"] --> B["Authentication + action policy"]
  B --> C{"Row/tenant authorized?"}
  C -->|"No"| X["Minimal denied/not-found response"]
  C -->|"Yes"| D["Source query with row scope<br/>and minimum columns"]
  D --> E["Use-case DTO / field policy"]
  E --> F{"Field classification<br/>and purpose"}
  F --> G["Omit / mask / redact / full"]
  G --> H["Response contract validation"]
  H --> I["Transport: REST / GraphQL / gRPC"]
  H -. "safe metadata" .-> J["Audit"]
  I --> K["Approved recipient"]
  L["Trusted policy / label registry"] -.-> E
  L -.-> F
~~~

In systems supporting row-level security, the database can serve as **one barrier**; the application still needs to know use case, purpose, assignment, and output contract. Do not expect a single framework annotation to handle all fields, especially nested objects, GraphQL resolvers, batch exports, and multi-source data.

### 6.1. Defense-in-depth without duplicating raw data

- **Query layer:** restrict rows/columns before loading into the application.
- **Service authorization:** verify actor, relationship, and purpose.
- **DTO mapper:** construct only approved output fields.
- **Serialization/response validation:** detect field drift, not replace authorization.
- **API gateway:** control recipients/egress, auth headers, caches, and metadata; do not rely solely on the gateway for business content filtering.
- **Observability:** do not log raw responses, only permission events and purpose-appropriate errors.

Centralize policy logic in a reusable component, but **do not return raw objects across every path hoping final middleware will always run**. Paths such as streaming, exceptions, and file exports can bypass middleware.

### 6.2. What does fail closed mean?

If the system cannot determine permission for a sensitive field, the response must not contain that field in full form. Depending on the contract, it can:

- Omit the field and record an appropriate policy event.
- Return an unauthorized status.
- Abort the response if schema and consistency cannot be guaranteed.
- Route the request for review in an asynchronous workflow.

Never let a policy-service failure fall back to `return entity` just to "keep the system running."

## 7. Allowlist DTO/projection — the primary control layer

### 7.1. Anti-pattern: returning database entities directly

Pseudocode example:

~~~text
GET /orders/{id}

entity = orderRepository.findById(id)
return JSON.serialize(entity)
~~~

Risk: today the entity has `status`, tomorrow `payment_reference` or `internal_note` is added. If the serializer automatically includes all fields, the API expands data exposure without design review. Even with annotations hiding some fields, risks remain with new objects, lazy-loading, or alternate response paths.

### 7.2. Pattern: dedicated DTO per use case

Minimal Java/Spring Boot example using a `record` for the response:

~~~java
public record OrderStatusResponse(
    String orderRef,
    String shipmentStatus,
    Instant statusUpdatedAt
) {}
~~~

The service is designed to **query the right order and the right fields**:

~~~java
@Service
public class OrderStatusService {
    private final OrderReadRepository orders;
    private final OrderAccessPolicy access;

    public OrderStatusService(
        OrderReadRepository orders,
        OrderAccessPolicy access
    ) {
        this.orders = orders;
        this.access = access;
    }

    public OrderStatusResponse getStatus(
        String orderRef,
        AuthenticatedPrincipal principal
    ) {
        // Do not read tenant/role from request body for authorization.
        var scope = access.authorizedOrderScope(
            principal, "order_status"
        );

        var order = orders.findStatusWithinScope(orderRef, scope)
            .orElseThrow(OrderNotVisibleException::new);

        return new OrderStatusResponse(
            order.publicOrderRef(),
            order.shipmentStatus(),
            order.statusUpdatedAt()
        );
    }
}
~~~

The interfaces and exception above are an **illustrative model**, not built-in Spring Boot APIs. `authorizedOrderScope` must verify the principal, tenant/assignment/purpose; `findStatusWithinScope` must enforce conditions at the source and project only those three fields.

Strength: **fields are constrained by the response data type**, rather than relying on developers remembering to hide a set of fields on an entity.

### 7.3. Repository projection

An SQL example:

~~~sql
SELECT
    o.public_order_ref,
    o.shipment_status,
    o.status_updated_at
FROM orders AS o
WHERE o.public_order_ref = :requested_ref
  AND o.tenant_id = :trusted_tenant_id
  AND EXISTS (
      SELECT 1
      FROM order_view_assignments AS a
      WHERE a.order_id = o.id
        AND a.tenant_id = o.tenant_id
        AND a.actor_id = :trusted_actor_id
        AND a.active = TRUE
  );
~~~

`trusted_tenant_id` and `trusted_actor_id` must come from the verified context, not directly from user parameters. This example illustrates an assigned agent; a customer self-service API may have a different authorization relationship.

**Note:** comparing tenant alone is insufficient to claim protection if owner/assignment or purpose rules also apply within the same tenant.

### 7.4. Mappers should not "guess permissions"

If a mapper pulls `principal.role` from an unclear global thread-local, bugs can arise in async/streaming paths or tests. Pass an explicit **validated policy decision/context** with a version and concrete output type into the service/mapper, and avoid mutating shared entities.

## 8. Field-level authorization by recipient and purpose

The same record may require multiple **view models**:

| Recipient/use case | Returned fields | Omitted fields |
|---|---|---|
| Customer viewing status | `orderRef`, `status`, `statusUpdatedAt` | Address, payment details, internal fields |
| Support agent with assigned ticket | Status, approved display name, masked contact if needed | Payment secrets, price negotiations |
| Assigned delivery operator | Shipment ref, address/contact needed for that delivery | Full order history, reconciliation, unrelated notes |
| Authorized finance | Payment/reconciliation values within scope | Address, raw chat, contact if unneeded |
| Analytics | Aggregated metrics per approved period and group | Raw profiles and persistent identifiers if unneeded |
| External partner | Fields per dedicated contract, scoped by record/recipient | Full entity or "spare" fields |

### 8.1. Do not use "mask for all roles except admin"

An admin role may manage accounts or infrastructure without needing to read all contact data. Authorization should tie to **actual actions and tasks**, such as `support.contact.verify` within an assigned ticket.

### 8.2. Viewing plaintext is a separate action

Actions can be separated:

~~~text
orders.status.read
orders.contact.read_masked
orders.contact.read_full_for_delivery
orders.payment_reference.read_scoped
orders.export_approved_fields
~~~

These are illustrative action names. Each action binds to subject, resource, purpose, recipient, and duration. A generic `orders.read` permission does not default to viewing all fields.

### 8.3. Viewing permission differs from export permission

A user allowed to see part of a contact number on screen is not automatically permitted to export a CSV of the entire directory. Exports must check **record count, fields, purpose, recipient, retention, and download links**; do not treat another format as the same API response.

## 9. Controlled masking: reveal only what is truly needed

### 9.1. Choosing masking transforms by purpose

| Data | Example purpose | Potentially suitable output | Warning |
|---|---|---|---|
| Phone | Confirm correct contact channel | `***0321` | Can identify within small sets |
| Email | Hint configured address | `n***@example.invalid` or omit | Domain may be sensitive |
| Transaction ID | Support reference | Approved suffix segment | Predictable or linkable IDs |
| Address | Delivery region | Regional bucket | Small regions are not always safe |
| Date of birth | Age threshold check only | Return boolean `isEligible` | Do not send exact birth date |
| Chat text | Business summary | Limited, reviewed summary | May still contain indirect PII |

**There is no universal masking formula for every field, tenant, and recipient.** Consider value length, result set size, cross-referencing potential, and business need.

### 9.2. Illustrative Java contact-masking helper

~~~java
public final class ContactMasking {
    private ContactMasking() {}

    public static String keepLastFour(String input) {
        if (input == null || input.isBlank()) {
            return null;
        }

        // Only for normalized contacts authorized for masked output.
        String digits = input.replaceAll("[^0-9]", "");
        if (digits.length() < 4) {
            return "[REDACTED]";
        }

        return "***" + digits.substring(digits.length() - 4);
    }
}
~~~

This is a **display-formatting** example, not an international phone parser. It drops extensions, symbols, and does not validate country codes; in real products, normalize and validate inputs per domain before deciding whether to return a suffix. If a number is too short or invalid, **do not return a portion that reveals too much**.

### 9.3. Mask on the server, not only in the UI

Wrong:

~~~text
API returns phone = "+[FULL_CONTACT]"
Browser displays "***0321"
~~~

Better:

~~~text
DB/authorized source
  -> field permission check
  -> server-side masked view or omission
  -> API returns "***0321"
~~~

If a caller is authorized to receive plaintext for another task, use a dedicated endpoint/response policy, audit it, and control caching. Never return both `phoneFull` and `phoneMasked` in the same response and merely render the masked field.

### 9.4. Masked fields can still be personal data

A transformed value can still link to a data subject when combined with `order_ref`, name, timestamp, or account. Continue applying classification, retention, and access restrictions based on actual risk; do not default masked output to `Public`.

## 10. Redaction: unstructured content and sensitive data mixed in text

Data such as chats, emails, extracted PDFs, logs, or comments can contain sensitive information **anywhere**, making full DTO omission difficult when the task still requires part of the text.

Example:

~~~text
Original content:
"Customer requested reschedule, contact [SENSITIVE_PHONE],
  access code note [SENSITIVE_SECRET]."

Content after redaction:
"Customer requested reschedule, contact [REDACTED_PHONE],
  access code note [REDACTED_SECRET]."
~~~

The values above are placeholders so no real information is included.

### 10.1. Redaction methods

| Method | Suitable for | Risk |
|---|---|---|
| Regex/patterns | Card numbers/ID formats/well-formed secrets | False positives and false negatives |
| Named entity recognition | Person names, organizations, locations | Context errors; struggles with languages, abbreviations |
| Dictionary/known entities | Controlled lists of internal secrets/keys | Misses newly created values |
| Structured metadata | Fields labeled at source | Missing labels, propagation bugs |
| Human review | Legal evidence, high-risk redaction | Time-consuming; reviewers must be authorized |
| Hybrid | Combines schema, patterns, ML, and review | Requires priority design and testing |

**Do not rely solely on regex or LLMs to guarantee zero PII leakage.** Free text can contain rare formats, malformed inputs, embedded images, or indirect identifying descriptions. If safety cannot be assured, **withhold content** or route to a review/restricted flow.

### 10.2. Redaction does not equal deleting the original

An API may return redacted text while the database, search index, LLM prompt, logs, or original file remain. Redaction must sit **before each egress point needing protection**, while the original's lifecycle is still managed.

### 10.3. How much accuracy does redaction preserve?

Redacting an entire paragraph can destroy business meaning; redacting too little leaks information. Define an output contract:

~~~yaml
redaction_profile:
  id: support-chat-summary
  purpose: case_topic_reporting
  allowed_information:
    - issue_category
    - case_status
    - non_identifying_summary
  remove_or_redact:
    - direct_contact_details
    - payment_credentials
    - access_secrets
    - unrelated_personal_details
  low_confidence_action: withhold_and_review
  output_classification: review_based_on_content
  audit_raw_text: false
~~~

This is descriptive metadata, not an automated engine guaranteeing redaction.

## 11. Nested JSON, collections, and polymorphic responses

APIs often return complex objects/arrays:

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "status": "IN_TRANSIT",
  "customer": {
    "displayName": "Customer Example",
    "contact": {
      "email": "demo@example.invalid",
      "phone": "[SENSITIVE_CONTACT]"
    }
  },
  "items": [
    {
      "sku": "SKU-TEST-A",
      "quantity": 1,
      "supplierInternalCost": 240
    }
  ],
  "metadata": {
    "internalNote": "[SENSITIVE_NOTE]"
  }
}
~~~

A filter blocking only `customer.phone` at the root can miss:

- `customer.contact.phone` in a child branch.
- Lists such as `contacts[]`, `addresses[]`, and `attachments[]`.
- Polymorphic objects containing new subtypes with extra sensitive fields.
- Dynamic maps with keys derived from user-supplied data.
- Nested GraphQL fields returned by other resolvers.
- `_links`/`included`/`extensions` containing expanded objects.

### 11.1. Design by schema for each response

A dedicated DTO is better:

~~~json
{
  "orderRef": "ORD-TEST-1042",
  "status": "IN_TRANSIT",
  "items": [
    {
      "sku": "SKU-TEST-A",
      "quantity": 1
    }
  ]
}
~~~

If `items` must be returned, define allowed fields **on each element** rather than cloning item entities. Control depth/size/field count to reduce overfetching and exfiltration potential.

### 11.2. Null fields and empty arrays also need clear contracts

Some APIs return `customer: null` when unauthorized and also `customer: null` when missing. This can cause business confusion. Depending on the threat model, choose omission or a generic error response when the caller lacks permission; importantly, **do not let arbitrary differences reveal security state unnecessarily**.

### 11.3. Do not rely on generic recursive "regex replace JSON" as the sole layer

Middleware scanning for keys containing `password` or `token` easily misses fields like `secretAnswer` or `internal_note`, or mistakenly alters non-sensitive fields. When payloads have complex objects or non-JSON formats, that filter may not even run. Start from a **schema/DTO allowlist**, combining detectors and output gates as supplemental layers.

## 12. Headers, status codes, URLs, and error responses are also API outputs

Responses are not limited to JSON bodies. Data can leak via:

- `Location` pointing to a resource ID or path containing contact/secrets.
- `Content-Disposition` with filenames containing customer names.
- `ETag` or custom headers linkable to a record.
- `Set-Cookie` holding improperly protected sensitive values.
- `Retry-After`, counts, pagination totals, facets, or metadata containing out-of-scope numbers.
- Error messages returning stack traces, SQL, validation contents, or parameter values.
- Differences between `403`/`404` or response timing revealing record existence in certain contexts.

### 12.1. Minimal error contract

~~~json
{
  "error": {
    "code": "RESOURCE_NOT_AVAILABLE",
    "message": "The requested resource cannot be accessed.",
    "correlationId": "req-test-1042"
  }
}
~~~

Do not return:

~~~json
{
  "error": {
    "message": "Order ORD-TEST-1042 belongs to tenant SECRET-TENANT-B",
    "databaseQuery": "SELECT * FROM orders WHERE ...",
    "debugContext": "[RAW_REQUEST_BODY]"
  }
}
~~~

Whether to return `403` or `404` must follow the threat model and a consistent contract; there is no single choice for every API. What is mandatory is **not leaking unauthorized data or identifying details**.

### 12.2. Validation errors

An error like "email `customer@example.invalid` is invalid" can expose the value if logged in errors/analytics or shown to an unauthorized actor. In error responses, return only **field name, error code, and a safe description** sufficient for the caller to fix the request, avoiding echoing sensitive inputs verbatim.

## 13. Filtering across API styles: REST, GraphQL, gRPC, and Streaming

### 13.1. REST and OpenAPI

- Define dedicated response schemas per endpoint and purpose.
- Do not use database entities as public schema contracts.
- If `fields=` is supported, **intersect** the requested fields with the server-approved allowlist.
- If `include=` is supported, each relation requires separate authorization and depth limits.
- Do not silently expand data scope within the same API version when adding a sensitive field.
- Both JSON and alternate formats (CSV/XML/PDF) require equivalent output policies.

### 13.2. GraphQL

GraphQL lets callers select fields, **but being selectable does not mean permitted to view**.

Schema example:

~~~graphql
type Order {
  orderRef: ID!
  status: String!
  customerContact: MaskedContact
  internalPaymentReference: String
}
~~~

If `internalPaymentReference` is exposed, it requires field resolver authorization and purpose policy—not merely hiding the field on the frontend. Consider:

- Field-level policy and relation/tenant scope.
- Nested resolvers/batch loaders not fetching unauthorized data.
- Aliases, fragments, and introspection per threat model.
- Query complexity, depth, and batch size limits to curb bulk extraction.
- Error paths/partial results not leaking out-of-scope values/details.
- Caches scoped by principal and field-set.

It is best **not to expose fields lacking a valid use case**, rather than exposing them and hoping clients never request them.

### 13.3. gRPC / Protobuf

When defining protobuf messages, adding a new field can cause newer clients and service serializers to emit it. Use **separate message types per use case**, manage versioning/compatibility, and enforce server-side authorization including across JSON transcoding paths. Client-supplied `field_mask` or `read_mask` must be constrained by server permissions.

### 13.4. WebSocket, SSE, and streaming responses

In streaming, data can leave the server before the full payload finishes. You cannot "re-filter at the end of the response" once the client has received chunks. You must:

- Validate actor/action/row scope before opening the stream.
- Filter/redact **before every message or chunk**.
- Re-check permissions on long-lived streams, especially after assignment revocation.
- Avoid pushing raw objects into shared "debug" channels.
- Block error events containing raw exceptions/payloads.
- Review broker replay buffers and retention.

**Principle:** never let a sensitive chunk go out and only realize it needed redaction after the stream sent it.

## 14. Cache, CDN, and reverse proxies: filtered responses still need protection

After an API returns data, the response may be cached at the application, proxy, CDN, or client. A field allowed for actor A **does not automatically become reusable for actor B**.

### 14.1. Cross-user and cross-tenant cache bugs

~~~text
Request 1:
  Agent A1 -> GET /orders/ORD-42
  Response: { "phoneMasked": "***0321" }

Shared cache:
  key = "/orders/ORD-42"

Request 2:
  Agent B2 -> GET /orders/ORD-42
  Cache returns A1's response
~~~

Even with masked data, B2 might **lack permission for this order**. A URL-only cache key can accidentally bypass service authorization checks.

### 14.2. Cache decisions by sensitivity

| Scenario | Approach |
|---|---|
| API containing personal data, account status | Prefer `Cache-Control: no-store` when unwanted caching must be avoided |
| Actor-specific response | Do not share via shared cache; scope key/boundary by principal or enforce proper revalidation |
| Publicly approved catalog | Can use shared cache per data contract |
| Tenant-level summary table | Cache must bind tenant/role/purpose and invalidate on permission changes |
| Masked data | Do not default to public caching just because it is masked |
| Presigned links or export files | TTL, audience, and download permissions must be controlled |

`Cache-Control: private` and `no-store` mean different things; actual behavior also depends on clients/proxies. **Header configurations must be tested across the actual stack**, not treated as an absolute guarantee that every copy disappeared from memory or telemetry.

### 14.3. Execution order matters

If a cache holds a **raw entity** and requests read partial data from cache prior to authorization/field projection, exposure risk already exists. You can cache **record refs + non-sensitive metadata** or purpose-specific queries/projections; if sensitive data must be cached, apply appropriate ACLs, TTLs, and revocation mechanisms.

### 14.4. Issues when policies change

If an agent's assignment is revoked or a label escalates from `Confidential` to `Restricted`, cached responses may become invalid. Evaluate:

- What is the policy version and is the cache version-aware?
- Are permissions re-evaluated before serving from cache?
- Is there invalidation by user, tenant, record, and purpose?
- Does sensitive data sit in CDNs or browser caches beyond your control?
- Are cache expiration and storage retention being confused?

## 15. Pagination, filtering, statistics, and metadata leakage

A list API returning only authorized rows while calculating `totalCount` across the whole tenant or platform still leaks data.

Unsuitable example:

~~~json
{
  "items": [
    { "orderRef": "ORD-A-1", "status": "DONE" }
  ],
  "totalCount": 432180,
  "hasMore": true
}
~~~

If the actor is permitted to view one order yet `totalCount` reflects platform-wide orders, metadata has exceeded the authorized scope.

### 15.1. Lists must be scoped before pagination

~~~sql
SELECT
    public_order_ref,
    shipment_status,
    status_updated_at
FROM orders
WHERE tenant_id = :trusted_tenant
  AND status = :filter_status
  AND EXISTS (
      SELECT 1
      FROM allowed_order_rows AS p
      WHERE p.order_id = orders.id
        AND p.actor_id = :trusted_actor
        AND p.active = TRUE
  )
ORDER BY status_updated_at DESC, id
LIMIT :page_size
OFFSET :page_offset;
~~~

This is an illustrative relational model; real queries must be optimized and tested. `page_size` should be capped by policy; never load a million rows and filter in the application after pagination.

### 15.2. Aggregates and faceted search

Even without returning IDs, counts over overly small groups can expose an individual. Answers like "there is exactly 1 rejected order in a tiny area" can be inferred from auxiliary data. Controls:

- Compute only over the authorized row scope.
- Coarsen group and filter granularity.
- Limit repeated/differencing queries when needed.
- Review small groups and recipients prior to publication.
- Do not treat a `COUNT >= N` threshold as an absolute anonymity guarantee.

### 15.3. Cursors and `nextPageToken` also need protection

Do not embed emails, raw customer IDs, SQL statements, or secrets inside `nextPageToken` that clients can decode and read. If a token contains sensitive state, use proper signing/encryption, scope it to principal/purpose, and bound its validity. Base64 is **not** security encryption.

## 16. CSV/PDF exports, file downloads, and webhooks: alternate response paths

A system might filter JSON APIs while overlooking file exports or webhooks.

### 16.1. Do not equate view and export permissions

| Action | Example | Control |
|---|---|---|
| `view_status` | View status of one order | Row scope + status-only DTO |
| `view_masked_contact` | View contact suffix | Field-level authorization + masked output |
| `view_full_delivery_contact` | Specific delivery | Assignment, purpose, duration, and audit |
| `export_cases` | Bulk export tickets | Bulk-export permission + field/row scope + recipient |
| `share_with_vendor` | Send payload to partner | Data contract, destination authorization, retention |
| `download_evidence` | Download sensitive evidence | Case scope, watermark, or extra controls as appropriate |

### 16.2. CSV and spreadsheet formula injection

When exporting CSV from user-supplied content, inspect values starting with characters that spreadsheets can interpret as **formulas**. This is an injection and integrity risk, distinct from PII redaction yet occurring on the same export path. Handle according to output encoding policy and target client tools, not HTML escaping alone.

Also inspect filenames, export manifests, and metadata; a filename like `customer_full_name-contract-2026.pdf` leaks information even if the content is encrypted.

### 16.3. Webhooks are recipient-scoped responses

Webhook payloads must be filtered according to the **recipient's contract**, not arbitrarily reusing an internal admin response. A shipment provider needs delivery fields for assigned shipments, not discounts, internal notes, and payment references.

Verify endpoints, restrict data fields, sign/verify webhooks as designed, bound retries/DLQs, and check event replays after permissions or states change.

### 16.4. Download URLs do not create permissions

A pre-signed URL can be forwarded. Evaluate audience, TTL, scope, storage permissions, and file contents. Do not generate a tenant-wide raw file and give its link to a user permitted to see only a few records.

## 17. Filtering responses from multiple sources and derived systems

An aggregator API may query DBs, CRMs, search, BI, vendors, and AI. Permission to read one source **does not automatically grant permission to use all attributes from that source in a new output**.

### 17.1. API composition

Example "Customer 360":

~~~text
GET /customer/{id}/overview

Orders DB        -> purchase history
Support CRM      -> case notes
Delivery service -> addresses / contact
Analytics mart   -> engagement score
Finance          -> payment status
~~~

A composite object like this risks **elevating sensitivity** through linkage. Required controls:

1. Verify the purpose of the composite API.
2. Fetch only authorized rows and relationships from each source.
3. Constrain fields per **source and use case**, not only in the final JSON.
4. Reclassify the output after JOIN/composition.
5. Block recipients unauthorized for specific components.
6. Avoid caching or logging the full combined object by default.
7. Manage output retention if persisted as a copy.

### 17.2. Search and retrieval

A search service may return document snippets, highlights, and facets. If results are filtered only on the frontend after retrieval, unauthorized snippets may have already entered server logs or AI context. Controls:

- Filter by tenant/record scope **before returning results**.
- Check permissions on documents/chunks and metadata.
- Redact or withhold snippets containing PII outside purpose.
- Apply policy to highlights, raw extracted text, and attachments.
- Reindex/invalidate when classification, assignment, or deletion changes.

### 17.3. AI tool responses

An AI agent receiving a JSON tool response is also a **data consumer**. If a tool returns a full customer profile just for the AI to answer an order status, excess data enters model context.

Define tool outputs like DTOs:

~~~json
{
  "tool": "getOrderStatus",
  "result": {
    "orderRef": "ORD-TEST-1042",
    "status": "IN_TRANSIT"
  }
}
~~~

Exclude raw addresses/contacts/payment history unless the approved task genuinely requires it and the actor is authorized. Redact prompts/outputs, filter retrieval, and evaluate log/provider retention separately. **Prompt injection inside source documents is not a permission grant** for tools.

## 18. Versioned and audited API response policies

To prevent ad-hoc handling, each response group should have a **data contract** specifying fields, display representations, owner, and review triggers.

### 18.1. Sample YAML policy

~~~yaml
response_policy:
  id: order-status-response
  version: 2026-11-30-v1
  owner: commerce-api-team
  purpose: order_status
  recipients:
    - authenticated_customer_with_order_relationship
    - assigned_support_agent
  source:
    asset: commerce.orders
    row_scope:
      tenant_isolation: required
      subject_relationship: required
      active_assignment_for_support: required
  output:
    media_type: application/json
    allowed_fields:
      orderRef: full_scoped_reference
      shipmentStatus: full
      statusUpdatedAt: full_when_needed
    denied_fields:
      - customer_name
      - customer_email
      - customer_phone
      - delivery_address
      - payment_reference
      - negotiated_discount
      - internal_note
    unknown_field_behavior: reject_or_omit_per_contract
  masking_profiles:
    contact_preview:
      enabled_for_this_response: false
      if_enabled: show_approved_suffix_only
  classification:
    source: confidential
    output_assessment: required
  transport:
    allow_shared_cache: false
    avoid_unnecessary_response_logging: true
    correlation_id_only_in_errors: true
  governance:
    owner_approval: required
    versioned_contract_tests: required
    review_on:
      - new_field
      - new_purpose
      - new_recipient
      - role_or_assignment_change
      - classification_change
      - export_format_change
      - cache_policy_change
  lifecycle:
    audit_retention_ref: policies/order-api-audit
    response_copy_inventory_when_materialized: required
~~~

This is a **descriptive policy for learning**, not self-executing in a framework. It must map to DTOs/schemas, authorization, mappers, gateways, and tests. `source: confidential` or `output_assessment: required` is not universal across organizations; actual labels depend on risk and policy.

### 18.2. Shared field policy matrix across endpoints

Some systems use a policy engine deciding `FULL/MASK/REDACT/OMIT/DENY` per field.

~~~text
decision = fieldPolicy.evaluate({
    actorIdentity: trustedPrincipal,
    resource: authorizedOrder,
    fieldPath: "delivery.contact.phone",
    purpose: "order_support",
    recipient: "assigned_support_agent",
    label: "RESTRICTED",
    action: "orders.contact.read_masked"
})
~~~

Policy results **do not replace row scope and identity checks**. Never allow clients to set labels/purposes or assert roles to unlock fields.

### 18.3. Policies evolve over time

When modifying contracts or labels, check:

- Are cached responses and active export links still valid?
- Do older clients truly need the new field?
- Do analytics SDKs or APM automatically capture the new field?
- Does any consumer depend on the masked string format as an identifier?
- How will business correctness and compatibility be preserved?
- Do GraphQL resolvers and streaming handlers run the same policy version?

**Do not let a data contract leak merely to preserve backward compatibility.** Separate endpoint/response versions or controlled migration paths can be used, without allowing excess fields to persist indefinitely.

## 19. Monitoring, auditing, and detecting field leakage

A system must check for divergence between **policy on paper** and actual payloads sent over the wire.

### 19.1. Minimal audit

~~~yaml
event_id: api-response-decision-0142
occurred_at: 2026-11-30T08:15:00Z
service: orders-api
operation: orders.status.read
actor_ref: opaque-agent-42
resource_ref: opaque-order-1042
purpose_id: order_support
response_contract_id: order-status-response
response_contract_version: 2026-11-30-v1
field_policy_version: field-policy-v3
decision: allowed
fields_returned_count: 3
masked_fields_count: 0
redacted_fields_count: 0
raw_payload_logged: false
~~~

Metadata such as actor/resource refs, timestamps, and field counts can still link people and activities. Logs require appropriate permissions, retention, and export policies.

### 19.2. Do not capture raw payloads to "prove zero PII leakage"

For verification, use:

- Synthetic integration tests with fake data.
- Schema validation and field-path allowlists.
- Tests with sensitive marker values (e.g., `SYNTHETIC_SECRET_MARKER`) asserting their absence.
- Controlled DLP scans on test pipelines.
- Telemetry counting policy errors, field mismatches, and blocked responses.
- Sampling real payloads **only when justified, narrowly scoped, and appropriately controlled**, never enabling full response logging by default.

If sensitive payloads must be saved for investigation, that is a **separate processing flow** requiring authorization and retention; it is not a default observability feature.

### 19.3. Signals requiring alerts

| Signal | Interpretation | Response |
|---|---|---|
| Response has field outside allowlist | Schema drift or bypass | Block/fail test, audit endpoint |
| User reads `Restricted` field without purpose | Field authorization failure | Block and investigate |
| Cross-tenant response | Row authorization failure | Block, assess potential exposure |
| Unusually large export | Potential over-collection | Verify actor, purpose, and volume |
| Admin view skips field policy | Logic bypass | Fix role flow and add tests |
| SDK enables response body logging | New copy in telemetry | Disable/reduce, review stored data |
| Masked value appears in shared cache | Cross-scope cache | Invalidate and verify permissions |
| Label upgraded while DTO unchanged | Policy drift | Reclassify, review, and rollback if needed |

A blocked attempt **does not mean data was leaked**; an allowed call likewise does not mean purpose-compliant processing if the policy is flawed. Distinguish attempted, denied, possible exposure, confirmed exposure, and remediation verified.

## 20. Test design: verifying no excess data escapes via the API

Testing must include **positive and negative cases**, multiple roles, tenants, data states, and response types.

### 20.1. Test matrix

| Test | Data/scenario | Expectation |
|---|---|---|
| Customer own order | Accesses own order | Only `orderRef`, `status`, `updatedAt` |
| Cross-tenant | User A knows tenant B's order ID | Returns no order B data |
| Same tenant, wrong assignment | Agent A1 reads ticket A2 | No sensitive fields or out-of-scope status |
| Support masked contact | Has preview permission | Only approved suffix; no full contact |
| Support without permission | Requests `contactPhone` | Omit/deny per contract |
| Delivery full contact | Shipment assigned to right carrier | Only needed delivery fields, with purpose |
| Infrastructure admin | DB operator calls business API | Does not automatically view full profiles |
| New entity field | Schema adds `payment_secret` | Not emitted by API until DTO changes |
| Nested object | `customer.address.phone` | Not leaked through nested JSON |
| Array item | `items[].supplierCost` | Out-of-contract field stripped |
| GraphQL alias/fragment | Requests sensitive field via alias | Resolver auth blocks leak |
| gRPC field mask | Client requests privileged field | Server returns only permitted fields |
| SSE/WebSocket | Stream message has PII | Filtered before every event |
| Error stack trace | Repository throws exception | Error contract excludes SQL/PII |
| Validation echo | Request body contains secret | Raw secret not echoed |
| Location/headers | Redirect response has sensitive ID | Not exposed outside contract |
| Pagination count | Actor sees 3/1000 orders | Count covers only authorized scope |
| Faceted search | Small group by area | Disclosure review/coarsen granularity |
| Cross-user cache | A1 then B2 hit same path | Never serves A1's response unauthorized |
| Policy revocation | Agent loses assignment | No longer receives permitted response |
| Label upgrade | Column becomes more sensitive per policy | Field masked/redacted/omitted accordingly |
| List/CSV export | User allowed to view a few rows | Exports exact row/field scope |
| Webhook | Provider assigned one shipment | Does not receive full order entity |
| AI tool | AI asks for order status | Tool result returns only needed fields |
| Raw logging | Debug enabled on simulated error | Logs contain no synthetic secrets |
| Unknown field | New field in object mapping | Blocked/omitted per allowlist |
| Invalid/short phone | Number under 4 digits | No suffix exposing full value |
| Redaction false negative | Text contains unusual pattern | Withheld/reviewed per sensitivity |
| Large response | Lists many records | Rate/volume cap per policy |
| Retention | Cache/export after purpose ends | Cleanup/revocation with evidence |

### 20.2. Testing DTOs via strict field-sets

Test pseudocode:

~~~text
response = callApiAs(assignedAgent, "/orders/ORD-TEST-42")

assert response.status == 200
assert keys(response.json) ==
       {"orderRef", "shipmentStatus", "statusUpdatedAt"}

assert not containsAnyOf(response.body, [
    "SYNTHETIC_SECRET_MARKER",
    "demo@example.invalid",
    "payment_reference",
    "delivery_address",
    "internal_note"
])
~~~

This assertion is valuable because an **exact field-set** catches an accidentally exposed new field, even before a detector classifies it. Combine with nested-path checks and non-JSON formats.

### 20.3. JUnit example checking API response

The code below is an **illustrative snippet in a Spring Boot project configured with MockMvc and a security test context**, not a standalone compiled unit test:

~~~java
@Test
void orderStatusShouldNotContainSensitiveFields() throws Exception {
    mockMvc.perform(get("/orders/{ref}/status", "ORD-TEST-42")
            .with(user("assigned-agent")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.orderRef").exists())
        .andExpect(jsonPath("$.shipmentStatus").exists())
        .andExpect(jsonPath("$.customerEmail").doesNotExist())
        .andExpect(jsonPath("$.paymentReference").doesNotExist())
        .andExpect(jsonPath("$.deliveryAddress").doesNotExist())
        .andExpect(jsonPath("$.internalNote").doesNotExist());
}
~~~

**Note:** mocking principal `user("assigned-agent")` does not prove complex authorization is configured properly. Integration tests with **real user–tenant–assignment mappings** and denied cases are required, along with testing production service payloads/serializers.

### 20.4. Contract tests when source schemas change

Scenario:

~~~text
Before:
  orders(entity) has field shipmentStatus

Change:
  orders(entity) adds customerNationalIdentifier

Expected:
  /orders/{id}/status response schema unchanged
  new field absent from JSON, GraphQL/gRPC output
  no raw response body in logs or traces
  consumer/webhook/export paths audited
~~~

Do not test only "API still returns HTTP 200"; verify **exact fields and exact scope**.

### 20.5. Fuzz/property tests

Generate fake objects with:

- Sensitive fields at varying JSON depths.
- Mixed-case keys, Unicode characters, underscores, field aliases.
- Subtypes and empty/multi-element arrays.
- Text containing email/phone/secret markers in unusual formats.
- Policy role changes mid-stream.
- Query parameters requesting nonexistent or all fields.
- Mid-flight exceptions, timeouts, and retries.

The goal is to prove **outputs contain nothing outside the allowlist** and missing context fails closed, rather than claiming 100% recall for every redaction detector.

## 21. Operating and governing response filtering changes

A practical governance workflow:

1. **Data owner** confirms field meaning, classification, and purpose.
2. **Product owner** defines necessary outputs per task and user.
3. **Security/Privacy** reviews permissions, sensitivity, recipients, and inference risks.
4. **API team** updates DTOs/mappers, authorization, and response schemas.
5. **QA** builds positive/negative, leak-marker, and schema-drift tests.
6. **Platform/SRE** inspects caches, gateways, CDNs, logs/APM, and traffic.
7. **Data engineering** reviews webhooks, exports, BI, search, and AI tools sharing data.
8. **Authorized reviewer** signs off high-risk changes without downgrading labels or expanding purposes arbitrarily.
9. **Operations** monitors runtime drift, revocation, and copies/retention.

### 21.1. When is re-review required?

- Adding a field to an entity, DTO, or GraphQL schema.
- Changing a field's label or sensitivity.
- Adding roles, tenant relations, recipients, or purposes.
- Enabling automatic serializers, mapper code generation, or auto-exposed schemas.
- Adding an export format or webhook.
- Changing caching policies.
- Feeding API responses into analytics, search, AI, or another provider.
- Adopting a new shared masking/redaction library.
- Increasing output granularity, adding summaries, filters, or total counts.
- Changing source data retention/deletion or access permissions.

### 21.2. Backward compatibility is no excuse to keep excess fields forever

An older client might depend on a field that is no longer authorized. Plans must address product migration, contract versioning, and change notices, but **must not keep out-of-purpose sensitive fields indefinitely just to avoid breaking clients**. If removal is not immediate, manage an exception with scope, owner, expiry, and compensating controls.

### 21.3. Rollback plan

If a new API version accidentally exposes PII:

- Block/roll back the unsafe response path.
- Invalidate related caches and export links.
- Preserve audit metadata to assess access scope.
- Investigate downstream copies within actual scope.
- Fix DTO/policy and add regression tests.
- Distinguish detected errors, potentially egressed data, and confirmed exposure.
- Avoid logging/copying even more raw PII during investigation.

## 22. Practical scenario: multi-tenant orders API

A multi-tenant platform includes:

~~~text
Customer Web / Support UI / Delivery Provider
  -> Orders API (REST + GraphQL)
  -> Orders database
  -> Customer profile database
  -> Order search index
  -> Analytics warehouse
  -> Notification webhook
  -> API gateway + CDN + APM
~~~

Source model:

~~~text
orders(
    order_id, public_order_ref, tenant_id, customer_id,
    shipment_status, status_updated_at, order_total,
    payment_reference, negotiated_discount,
    delivery_address, internal_note
)

customers(
    customer_id, full_name, email, phone,
    marketing_preferences
)

support_assignments(
    tenant_id, order_id, agent_id,
    assignment_status
)

delivery_assignments(
    tenant_id, shipment_id, provider_id,
    assignment_status
)
~~~

Sample policy: `email`, `phone`, and addresses require strict protection; `order_total` and `negotiated_discount` are `Confidential`; `internal_note` may hold `Restricted` data; customer-linked transaction IDs may also be sensitive. These labels are illustrative only.

### 22.1. Requirement A — Customer viewing status

Legacy API:

~~~text
GET /orders/ORD-TEST-42
return orderEntity // full serialization
~~~

**Requirement:** design a DTO returning only reference, status, and update timestamp; enforce customer–order row scope; explain how to avoid sending excess data to caches or APM.

### 22.2. Requirement B — Agent viewing masked contact

Support agent A1 is assigned an order and only needs to verify the last four digits of the phone. The legacy API returns both `phoneFull` and `phoneMasked`, and the frontend displays only the masked one.

**Requirement:** remove `phoneFull` from the response; evaluate assignment/purpose and suffix risks; propose a separate action if viewing the full contact is genuinely required.

### 22.3. Requirement C — Delivery provider

A carrier is assigned a shipment and needs the delivery address and contact for that shipment, not purchase history or discounts.

**Requirement:** define the provider data contract, shipment/tenant-scoped permissions, where recipients are verified, logs, retry queues, and retention of sent payloads.

### 22.4. Requirement D — GraphQL nested field leak

GraphQL response `order.customer.profile.address` can be requested via aliases and fragments. The normal frontend selects only `order.status`.

**Requirement:** field resolver authorization, schema exposure, and list/nested path checks; test GraphQL exploitation without relying on the UI hiding the field.

### 22.5. Requirement E — URL-keyed response cache

An agent permitted masked contact calls the endpoint first; a shared cache stores the response under `/orders/{id}`, and later an unassigned agent accesses the same URL.

**Requirement:** explain why even the masked response leaks; design proper caching/authorization and invalidation on assignment changes.

### 22.6. Requirement F — Export, error, and AI tool

A CSV endpoint exports full order profiles; an error handler echoes raw SQL; an AI support tool fetches the full customer entity to answer status.

**Requirement:** apply consistent policies across CSV/errors/tools, prevent raw PII in APM, verify field allowlists and purpose-based data minimization.

### 22.7. Suggested solutions

| Scenario | Protection boundary | Primary approach |
|---|---|---|
| A | Customer–order relationship and fields | Row-scoped query + status-only DTO |
| B | Assignment/purpose and masked contact | Server-side masking; never send full contact alongside |
| C | Provider, shipment, and field scope | Recipient-specific contract + authorization + retention |
| D | Nested resolvers and GraphQL schema | Field-level policy + query depth/complexity controls |
| E | Principal/tenant/record cache scope | Authorization before cache; `no-store` or controlled private cache |
| F | Alternate output paths | Separate export/AI/error contracts with field allowlists and audit |

### 22.8. Deliverables and grading criteria

A complete solution should include:

1. **Matrix of actor × action × row scope × field scope × purpose × recipient**.
2. At least three **DTO/response contracts** for customer, support, and provider.
3. An SQL/query selecting only authorized records and minimal fields.
4. Masking/redaction rules for contacts and free text, along with their limitations.
5. Defenses against IDOR/BOLA and cross-tenant access.
6. Diagram of API → policy → projection → output → cache/log/recipient.
7. Design for GraphQL/gRPC/streaming, nested fields, and errors.
8. Controls on CSV/AI tools/webhooks to close bypasses.
9. Tests for field drift, cache isolation, policy revocation, and schema evolution.
10. Operational evidence for audit, contract versions, and output minimization.

**Failing grade** if the answer only states "use regex to replace emails and phones before returning JSON" while ignoring record permissions, nested data, caching, and alternate export formats.

## 23. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Serializing ORM entities directly | New fields auto-expose | Use-case DTOs and allowlists |
| Hiding only in frontend | Browser/client still gets raw | Filter on server before egress |
| Field masking without row auth | Viewing other users' record statuses | Object/tenant/assignment authorization |
| Trusting client-asserted role/purpose | Self-escalation to view fields | Trusted principal + verified context |
| Returning full and masked together | Client has plaintext | Return only the permitted form |
| Treating `***1234` as anonymous | Linkability remains | Classify by context and recipient set |
| Using `null` for all blocked fields | Confuses missing with hidden data | Clear contract; omit/deny when appropriate |
| Assuming regex/LLM redaction is 100% | Free text leaks rare PII/secrets | Layered controls, review, withhold |
| Filtering only root fields | Nested objects/arrays leak | Nested DTOs + field-path tests |
| Exposing sensitive fields in GraphQL | Queryable via aliases/fragments | Field resolver auth, schema review |
| Not checking gRPC messages | New fields can appear | Separate response messages and tests |
| Filtering after stream already sent | Sensitive chunks already left server | Filter before every chunk |
| Ignoring error/header metadata | SQL, IDs, PII leak via status/headers | Error/header contracts |
| Counting outside row scope | Metadata discloses dataset | Scope counts/facets before output |
| Shared cache keyed by URL | Cross-user/tenant disclosure | Scoped cache or `no-store` |
| Equating view and export permissions | CSV bulk-downloads data | Export permission + field/row controls |
| Using full internal DTO for webhook | Vendor gets excess data | Recipient-specific data contract |
| AI tool returns full profile | Model receives unneeded data | Tool response minimization |
| Logging raw responses for audit | APM becomes a PII store | Minimal audit metadata |
| Not testing schema drift | New fields enter responses unexpectedly | Strict field-set contract tests |
| Ignoring policy revocation | Stale masks/ACLs/caches | Policy versions and invalidation |
| Sprinkling hide annotations everywhere | Breaks on other formats/serializers | DTO design + output validation |
| Checking only `200 OK` | Excess fields go unnoticed | Test exact schemas and negative cases |
| Treating encryption as masking | Actor sees ciphertext/plaintext outside purpose | Minimization + authorization + encryption |
| Keeping old fields indefinitely for compatibility | Continued unnecessary data processing | Governed migration with deadlines |

## 24. API response filtering implementation checklist

- [ ] Endpoints have clearly defined purpose, owner, and recipients.
- [ ] Distinguish row access, field access, and value masking/redaction.
- [ ] Authentication and authorization execute using trusted identities.
- [ ] Every resource has appropriate row/tenant/owner/assignment checks.
- [ ] Data necessity matrix specifies required, unneeded, and masked fields.
- [ ] Queries/repositories prefer fetching only fields required for the use case.
- [ ] Never serialize source entities directly to public/integration APIs.
- [ ] Response DTOs/schemas use **explicit allowlists**, not blacklists alone.
- [ ] Client `fields`/`include` parameters are bounded by server permissions, never arbitrary.
- [ ] View models for customer, support, finance, and provider are separated by purpose.
- [ ] Never return both full and masked values in the same response when only masked is allowed.
- [ ] Data labels and policies are reviewed when fields or purposes change.
- [ ] Suffix/prefix masking accounts for inference risk, short fields, and malformed formats.
- [ ] Free-text redaction handles low confidence and does not claim perfect detectors.
- [ ] Unneeded fields are omitted or denied rather than masked and retained unnecessarily.
- [ ] Nested JSON, arrays, object subtypes, and dynamic maps are tested.
- [ ] GraphQL resolvers/aliases/fragments and gRPC field masks enforce authorization.
- [ ] REST lists, search, pagination counts, and aggregations stay within row scope.
- [ ] WebSocket/SSE/streams filter before every event/chunk and handle revocation.
- [ ] Errors, validation, headers, redirects, and filenames contain no excess sensitive data.
- [ ] Caches/CDNs/proxies never serve another user's/tenant's response; TTL/invalidation match policy.
- [ ] CSV/PDF/webhooks/AI tools have dedicated response contracts and recipient authorization.
- [ ] Raw requests/responses or sensitive fields are not logged at gateways/APM/debug paths.
- [ ] Audits contain only minimal metadata with access control and retention.
- [ ] Positive/negative tests cover different tenants and assignments.
- [ ] Strict field-set/schema tests detect unapproved new fields.
- [ ] Regression tests cover nested fields, GraphQL, gRPC, streaming, and exports.
- [ ] Policy servers are tested to fail closed on missing context or policy service errors.
- [ ] Reviews trigger when classification, recipient, purpose, schema, cache, or format changes.
- [ ] Rollback and investigation plans exist when response leakage is detected.
- [ ] Evidence proves the actual payload is filtered, not just hidden in the UI.

**Key takeaway:** *API response filtering* is the **data control point before exiting system boundaries**, linking classification policies with record-level permissions, field-level permissions, purpose, and recipients. The strongest control usually starts by **not querying or constructing unneeded fields**, followed by masking/redacting values that must genuinely be emitted. Filtering must operate across **all response types, nested data, errors, streaming, caches, exports, webhooks, and AI tools**. An API achieves minimization only when **the recipient sees strictly the needed and authorized data**, and tests prove it after every schema or policy change.
