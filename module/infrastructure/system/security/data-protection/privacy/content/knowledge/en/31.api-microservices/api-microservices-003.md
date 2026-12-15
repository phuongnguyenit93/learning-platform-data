# Minimal Response Design in APIs and Microservices

## 1. Why Should an API Return as Little Data as Possible?

In a system with many APIs and microservices, a service may store rich information about customers to process orders, support shipping, handle payments, or provide customer care. However, an application screen showing a list of orders only needs the order ID, status, order timestamp, and total amount. If the API also returns email, phone number, address, authentication history, or internal identifiers, every API call creates another copy of sensitive data in the browser, mobile app, transport network, monitoring systems, and intermediate services.

**Minimal response design** is the principle of including in an API response only the fields **genuinely necessary for the task, recipient, and defined processing purpose**, with appropriate granularity, record count, and lifetime. This is an embodiment of **data minimization** and **Privacy by Design** in data exchange between components.

Within the `SECURITY_DATA_PROTECTION_PRIVACY` module, this principle ties to protecting privacy across the entire personal data lifecycle: defining purpose, limiting collection and sharing, transparency notices, access control, retention, deletion, exercising data subject rights, and privacy impact assessments.

For example, an order list screen has the requirement:

> "Show customers the orders they have placed and their delivery status."

For that purpose, a response containing order ID, order date, total amount, and status is sufficient. There is no business need to return password hashes, session tokens, full shipping addresses, or contact history.

**A minimal response does not mean making responses short at all costs.** It must be accurate and meaningful enough for the legitimate task while avoiding unnecessary information. It must not strip data that laws or valid workflows require providing to data subjects when exercising access rights, nor distort business outcomes.

### Learning Objectives

After this lesson, learners will be able to:

1. Determine which data fields should or should not appear in each response by recipient and purpose.
2. Distinguish response data minimization from UI hiding, masking, authorization, and backend query reduction.
3. Design DTOs, schemas, projections, and safe response limits for REST, GraphQL, and inter-microservice communication.
4. Prevent leaks through error messages, headers, caches, result lists, logging, and third-party data flows.
5. Test API contracts, record/field-level access control, data lifecycle, and privacy impacts of schema changes.

## 2. Distinguishing Layers of Data Minimization

A system can enforce controls at several points:

| Layer | Question to Answer | Example |
| --- | --- | --- |
| Collection | Is it necessary to capture and store this field in the first place? | Do not ask for date of birth if only age eligibility verification is needed |
| Data retrieval | Does the backend need to read the entire record? | SELECT only the columns serving the screen |
| Internal processing | Does the service need to pass raw data across multiple steps? | Pass a reference ID instead of address/email |
| **Response** | Does the recipient need to know every field being returned? | Return `display_name` instead of the full personal profile |
| Presentation | Does the UI need to show the raw value? | Show only the last four account digits where appropriate |
| Retention | How long will the received response exist in caches, logs, and devices? | `Cache-Control: no-store` for sensitive data where appropriate |

Merely hiding a property in the UI does not protect it if the JSON response still contains the value. Likewise, stripping fields on the frontend does not resolve leak risks from the Network tab, inspected app code, proxies, browser extensions, or compromised devices.

**Response minimization**, **access authorization**, **masking**, and **encryption** complement rather than replace one another:

- **Response minimization:** do not send unnecessary fields.
- **Authorization:** allow only the right subject/application to receive only the data they have permission for.
- **Masking/redaction:** reduce the granularity of a value that actually needs to be presented.
- **Encryption in transit/at rest:** protects data during transmission and storage, but after decryption the recipient can still view any returned fields.
- **Pseudonymization/tokenization:** uses a reference code instead of raw values where appropriate, though that code can still link to an individual.

Prioritize defining purpose and removing unnecessary data before considering additional obfuscation measures.

## 3. Common Leak Patterns in Responses

### 3.1. Returning Raw Database Objects

An ORM may return a `User` object with many attributes, and the controller serializes this object directly to JSON. A new field added to the entity by another team will automatically appear in the API without privacy review.

Example response that **should not be sent** for a public profile screen:

```json
{
  "id": "usr_219",
  "display_name": "Nguyen Lan",
  "email": "lan.nguyen@example.test",
  "phone": "+84 901 234 567",
  "date_of_birth": "1997-02-18",
  "password_hash": "<internal-hash>",
  "mfa_secret": "<internal-secret>",
  "internal_risk_score": 0.74,
  "last_login_ip": "203.0.113.24",
  "is_internal_staff": false
}
```

The values above are illustrative sample data. Returning `password_hash` or `mfa_secret` is especially dangerous; they do not belong in a user profile response. Other fields should likewise only be returned when a valid task genuinely requires them.

A more appropriate response for a **public profile**:

```json
{
  "id": "usr_public_8K2",
  "display_name": "Nguyen Lan"
}
```

Distinguish that `usr_public_8K2` is a display reference ID; if it can be used to link an individual's activity, it may still be personal data. Avoid creating a system-wide linkable identifier merely for programming convenience.

### 3.2. Returning Entire Nested Objects

An order may contain `customer`, `payments`, `shipments`, and `support_notes`. If an API returns all relations:

- A consumer listing orders may receive unnecessary addresses, support notes, or payment details.
- Intermediate microservices may inadvertently record sensitive payloads into traces and queues.
- Adding a relation in an ORM/serializer can expand exported data without changing the API path.

Do not use `serialize(order)` with all relations as the default response contract.

### 3.3. Leaks via Metadata and Error Messages

The main body fields may already be minimal, yet other parts of the response still expose data:

- Headers containing inappropriate identifiers or tokens.
- Error messages quoting raw emails, phone numbers, card numbers, SQL statements, stack traces, or internal endpoints.
- Fields like `debug`, `raw_payload`, `internal_notes`, `audit_context`.
- Total record counts, filters, or ordering information enabling inference about other users.
- Pagination links or `Location` headers containing personal data in query strings.

**Response** must be understood as the entire HTTP result or RPC message, including body, status, headers, metadata, links, and errors.

## 4. Start From Purpose and Recipient

Before selecting JSON fields, list the **use cases** and ask: who uses the response, for what purpose, and under what circumstances?

For example, a customer service has these use cases:

| Recipient | Purpose | Typically Needed Fields | Fields Not Needed for Task |
| --- | --- | --- | --- |
| Customer's own order list screen | View placed orders | Order ID, timestamp, status, total amount | Email, full address, risk score |
| Authenticated order tracking screen | Check delivery status | Order ID, status, estimated delivery milestones | Payment card contents, auth history |
| Support agent handling a specific ticket | Look up order progress | Order ID, status, minimal support details | Full account history and internal notes outside the case |
| Authorized delivery service | Perform delivery for the specific order | Necessary contact/shipping info, waybill ID | Unrelated payment values |
| Analytics service | Gather delivery duration and cancellation stats | Event/aggregated data, scoped IDs if needed | Name, phone, specific street address |
| Partner API | Return results per agreement | Approved field set in contract | Fields outside integration purpose |

The same record can yield **multiple distinct responses** depending on the task. Do not create one "ultra-detailed" endpoint shared across all roles and rely on the frontend to drop fields.

### Field Decision Matrix

When evaluating a field `field_x`, answer sequentially:

1. Is it mandatory for the current action, or only "might be needed later"?
2. Is the recipient authenticated and authorized for this **record**?
3. Is the recipient authorized for this **field** and the valid purpose?
4. Can the field be replaced with a less granular form: boolean flag, range, aggregate, last four characters, or reference ID?
5. Is the field sensitive data or able to reveal personal information when combined with other fields?
6. Where will the response be stored: browser cache, mobile app, CDN, logs, gateway, third parties?
7. How are retention duration, deletion, and data subject rights handled?

Contract documentation should explicitly state the **purpose and recipient** of each field group, rather than merely listing field names and data types.

## 5. Designing REST Contracts by Use Case

Suppose the backend has an `orders` table with fields: order ID, owner, status, total amount, address, contact info, support notes, payment method ID, and anti-fraud metadata.

### 5.1. List: Return a Summary

Request:

```http
GET /v1/me/orders?limit=20
Authorization: Bearer <access-token>
```

Example response:

```json
{
  "items": [
    {
      "id": "ord_207",
      "status": "in_transit",
      "placed_at": "2026-11-30T02:00:00Z",
      "total": {
        "amount_minor": 245000,
        "currency": "VND"
      }
    }
  ],
  "next_cursor": null
}
```

Lists do not need email, phone number, operational notes, full address, or ORM relations. `total.amount_minor` is an example using the currency's minor unit; currency representation should be defined in the contract to avoid rounding errors.

### 5.2. Detail: Add Only Fields Serving the Detail Screen

Request:

```http
GET /v1/me/orders/ord_207
Authorization: Bearer <access-token>
```

Example response:

```json
{
  "id": "ord_207",
  "status": "in_transit",
  "placed_at": "2026-11-30T02:00:00Z",
  "total": {
    "amount_minor": 245000,
    "currency": "VND"
  },
  "shipment": {
    "carrier_label": "Delivery Carrier",
    "tracking_ref": "ship_52P",
    "estimated_delivery_date": "2026-12-03"
  }
}
```

Do not bloat the response just because the user is authorized to view their own order. If there is a feature to view/edit the shipping address, use a **dedicated controlled contract** for that task, with defined processing conditions.

### 5.3. Task-Oriented Endpoints Instead of "Return Everything"

For example, instead of returning the full date of birth when only checking age eligibility:

```json
{
  "eligible": true
}
```

However, an `eligible` status can still reveal a personal attribute if it reflects a sensitive condition. Restrict recipients and prevent the endpoint from becoming an information-probing channel. A boolean field itself does not guarantee safety or anonymity.

### 5.4. Separate Public APIs and Internal APIs

Do not assume "internal" means non-sensitive. Internal services have their own service accounts, logging systems, and operators; internally shared data remains subject to purpose limits and privacy controls. Build inter-microservice response contracts around the fields required for each task instead of sharing a single DTO containing all entity properties.

## 6. DTOs, Projections, and Field Allowlists

### 6.1. Use Dedicated DTOs for Responses

A **Data Transfer Object (DTO)** is a data type defining the return structure for a use case. Responses should be built using an **allowlist**: copy only approved fields, rather than "taking everything and deleting a few fields."

Simplified TypeScript code example:

```typescript
type OrderListItemDto = {
  id: string;
  status: "created" | "in_transit" | "delivered" | "cancelled";
  placed_at: string;
  total: {
    amount_minor: number;
    currency: string;
  };
};

function toOrderListItemDto(order: AuthorizedOrder): OrderListItemDto {
  return {
    id: order.publicId,
    status: order.status,
    placed_at: order.placedAt.toISOString(),
    total: {
      amount_minor: order.totalMinor,
      currency: order.currency
    }
  };
}
```

The function builds only the selected fields. Adding `phone`, `internalNotes`, or `fraudScore` to the internal entity **does not automatically expand the response**.

In practice, also validate the response schema at runtime, especially if objects pass through dynamic serializers. TypeScript types only check at compile time and do not replace runtime authentication/authorization.

### 6.2. Read Only Needed Columns From the Database When Reasonable

```sql
SELECT public_order_id, status, placed_at, total_minor, currency
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND owner_user_id = :authenticated_user_id
ORDER BY placed_at DESC, id DESC
LIMIT :server_enforced_limit;
```

Here, `authenticated_user_id` and `authorized_tenant_id` must be derived from verified identity and true permissions, **not taken directly from client-supplied query parameters**. The illustrative query does not depict full cursor pagination mechanics.

Database projection reduces data flowing through service memory, but **does not replace authorization checks or response contracts**. A narrow-column query can still return someone else's record if access predicates are wrong.

### 6.3. An Endpoint With Multiple Data Tiers

If response variants are needed, design clear endpoints or views:

- `GET /v1/me/orders`: summary view.
- `GET /v1/me/orders/{id}`: authorized order details.
- `GET /v1/me/orders/{id}/shipping-address`: dedicated solely to viewing the address with appropriate permissions.

Paths are illustrative; specific names depend on the system. Splitting endpoints clarifies purpose, though each endpoint must still enforce backend authorization.

## 7. Two-Level Authorization: Object and Field

Data minimization and access protection must be enforced together:

- **Object-level authorization:** is the caller allowed to read this record?
- **Field-level authorization:** within an authorized record, is the caller allowed to see a specific field?

For instance, a support agent may view order status within an assigned ticket, yet not automatically see the address or phone number. That same person must also not query orders belonging to another tenant.

### Valid Processing Flow

```mermaid
flowchart TD
    A[Request arrives at API] --> B[Authenticate service/user identity]
    B --> C[Determine purpose and scope from trusted source]
    C --> D{Authorized for object?}
    D -->|No| E[Reject with minimized error]
    D -->|Yes| F[Select required data at backend]
    F --> G{Which fields are allowed for task?}
    G --> H[Map to allowlist response DTO]
    H --> I[Validate schema and size limits]
    I --> J[Apply headers/cache per sensitivity]
    J --> K[Return response]
```

Note: taking the "Yes" branch after object authorization does not finish authorization; the backend must filter fields according to fine-grained permissions.

### Pseudocode for a Safe Endpoint

```typescript
async function getMyOrderDetail(req: AuthenticatedRequest, res: Response) {
  const identity = req.authenticatedIdentity; // provided by trusted middleware
  const orderId = validateOrderId(req.params.orderId);

  // Query already binds permissions by user and tenant.
  const order = await orderRepository.findOwnedOrder({
    publicOrderId: orderId,
    ownerUserId: identity.userId,
    tenantId: identity.tenantId
  });

  if (!order) {
    return res.status(404).json({ code: "NOT_FOUND" });
  }

  const dto = toOrderDetailDto(order); // contract allowlist
  const validated = orderDetailResponseSchema.parse(dto);

  res.setHeader("Cache-Control", "private, no-store");
  return res.status(200).json(validated);
}
```

This is illustrative code, not a full implementation. `AuthenticatedRequest`, `findOwnedOrder`, `toOrderDetailDto`, and schemas must be genuinely built and tested; owner/tenant predicates must be guaranteed on every read path. Returning `404` for inaccessible resources is a design choice to limit object existence disclosure and must be applied consistently with the API contract and policy. Do not use HTTP statuses to mask authorization bugs elsewhere.

### Common Trap: Access by Self-Declared User ID

For instance, an endpoint `GET /users/{userId}/orders` where the backend only checks "logged in" and then uses `userId` from the URL to read orders risks **Broken Object Level Authorization (BOLA/IDOR)**. A user can swap IDs to view someone else's data. A response with few fields is still a breach if the record does not belong to the caller.

Similarly, returning the full phone number to a role that only needs delivery status is an **object property level authorization** flaw even when the object itself is readable.

## 8. Handling Optional, Null, and Masked Fields

The API must clearly define the semantics when a field is absent:

| Representation | Definable Meaning | Note |
| --- | --- | --- |
| Key absent in JSON | Field is not in the projection or not provided under contract | Do not let clients arbitrarily infer "permission denied" |
| `"field": null` | Value not yet set or not applicable, per contract | Do not overload `null` for both "absent" and "unauthorized" if it causes confusion |
| Masked value | Display-oriented field with part of the info hidden | Masked values may still be linkable/identifying in some contexts |
| Boolean or status field | A business conclusion instead of raw input data | Assess risk of inferring sensitive attributes |
| Controlled error | Task or permission does not allow access | Do not disclose existence of data beyond necessity |

For example, when confirming a registered phone number with the user:

```json
{
  "verification_channel": "sms",
  "destination_hint": "*** *** 4567"
}
```

Show trailing digits only when genuinely helping the user recognize the verification channel. Trailing digits can still be sensitive in some contexts; never use this to display someone else's number. For OTP sending features, do not return the OTP code or secrets in the response.

More importantly, the frontend should not rely on "missing field" state to infer permissions. Permissions should be resolved on the backend, and the UI can use a separate, authorized, data-minimized capability response if needed.

## 9. Sparse Fields, Expand, and GraphQL: Flexible Yet Easy to Over-Scope

### 9.1. Sparse Fieldsets

Some APIs let clients request fields via query parameters:

```http
GET /v1/orders/ord_207?fields=id,status,total
```

This can save bandwidth, but **the client does not decide which fields are permitted**. Compute the intersection of three sets:

> Actually returned fields = contract-allowed fields ∩ caller-authorized fields ∩ task-relevant fields (and requested if the API supports field selection).

Restrict valid field names, valid combinations, and query costs. Requests like `fields=*,customer.password_hash` must be rejected or disallowed, never automatically returning sensitive data.

### 9.2. Expand/Include Relations

Options like `?include=customer,payment,shipments` can turn a simple endpoint into a bulk data exporter. Allow only an explicit relation allowlist, enforce per-relation authorization, and limit depth, count, and sensitivity.

For example, `include=shipment_summary` may be reasonable, whereas `include=payment_internal_risk_profile` must be rejected for insufficiently privileged actors/roles.

### 9.3. GraphQL

GraphQL lets clients choose which fields to read, but **client field selection does not automatically enforce data minimization**. If the schema exposes `User.email` or `Order.internalNotes`, clients can query those fields.

```graphql
query MyOrders {
  myOrders(first: 10) {
    edges {
      node {
        id
        status
        total {
          amountMinor
          currency
        }
      }
    }
  }
}
```

The backend must still:

- Expose only fields belonging to contracts appropriate for the caller's role.
- Enforce authorization on every resolver and object/relation.
- Limit depth, complexity, result counts, aliases, and nested queries.
- Never expose whole entities by default via dynamic resolvers.
- Minimize data in `errors`, `extensions`, and tracing.
- Evaluate introspection, caching, and persisted queries in context.

**A small GraphQL query is not safe if returned objects belong to the wrong tenant**; nor does a sparse schema replace purpose-based authorization checks.

## 10. Microservice Responses: Do Not Chain Redundant Data

In distributed systems, a response may traverse multiple services:

```mermaid
sequenceDiagram
    participant UI as Client App
    participant BFF as API Gateway/BFF
    participant O as Order Service
    participant C as Customer Service
    participant S as Shipping Service

    UI->>BFF: GET /me/orders/ord_207
    BFF->>O: Read authenticated/authorized order status
    O-->>BFF: OrderSummaryDto
    BFF->>S: Look up authorized delivery milestones
    S-->>BFF: ShipmentSummaryDto
    Note over BFF,C: Do not call Customer Service if task needs no PII
    BFF-->>UI: Minimal OrderDetailDto
```

A **BFF (Backend for Frontend)** or API gateway can aggregate data, but should not fetch full profiles only to strip fields at the final step unnecessarily. Minimize data at the source to lower logging, caching, or leak risks across intermediate hops.

### Purpose-Driven Contracts Between Services

| Consumer | Producer | Dataset to Exchange |
| --- | --- | --- |
| Order page | Order Service | Order summary and status |
| Delivery | Shipping Service | Waybill ID, status, estimated delivery milestone |
| Send notification | Contact Service | Authorized contact info for the specific delivery |
| Business reporting | Analytics Service | Statistics/aggregates or scoped IDs where needed |
| Anti-fraud | Risk Service | Needed risk decision/result per policy, not raw signals by default |

In some integrations, the receiving service genuinely needs raw personal data—for example, a shipping partner needs recipient name and delivery address. In those cases, exchange **only the mandatory data**, over a protected channel, with clear access controls and purpose; do not fabricate data or strip fields that break the task.

### Events, Messages, and gRPC

The same principles apply to event streaming, message queues, and RPC:

- An `OrderCreated` event broadcast to many consumers should not carry the entire customer profile.
- Avoid putting sensitive payloads in message headers, dead-letter queues, retry logs, and tracing.
- Define protobuf/message schemas tailored to the target consumers; control schema changes and subscription permissions.
- Tokens/reference IDs can still be personal data if linkable to a person.
- If a payload requires sensitive data, use a dedicated channel/queue and policy, setting retention limits and restricting access.

An event stored for months in an event log has a different lifecycle from an HTTP response held briefly in memory; both require assessment, though their retention controls differ.

## 11. Lists, Search, Filtering, and Pagination

List APIs are a major source of leaks: returning few fields across **too many records** still enables user or profile enumeration.

### 11.1. Limit Quantities

Example:

```http
GET /v1/me/orders?limit=20&cursor=next_8K2
```

Server policy should enforce a maximum `limit`, restrict query time ranges if needed, check dataset permissions, and provide consistent pagination. Never trust `limit=1000000` or let an omitted parameter dump all records.

`next_cursor` should be an opaque pagination token that does not directly expose emails, card numbers, SQL offsets, or sensitive data; protect its integrity and bind it to context where applicable. A cursor must never act as a proof of access bypassing authentication.

### 11.2. Avoid Data Exposure Through Searchability

For example, `GET /users?email=...` may allow probing which emails are registered even if the response only returns `found: true`. Consider lookup authorization, rate limiting, reasonable message uniformity, and anti-enumeration controls.

Filter fields, sorting, and aggregate counts can also reveal sensitive attributes. A `total_count=1` response after filtering by a rare health status in a small group can enable identity inference. When reporting small groups, consider display thresholds or purpose-aligned aggregation, alongside protections against repeated-query differencing.

### 11.3. Tenant- and Row-Level Authorization

Field restrictions do not fix cross-tenant read bugs. In multi-tenant systems, every query, join, cache key, and response must preserve tenant boundaries. Never let callers self-declare `tenant_id` to bypass constraints; the effective tenant comes from verified identity and authorization policy.

## 12. Errors, Metadata, and Headers Must Also Be Minimal

### 12.1. Understandable Errors Without Data Leaks

Error responses should not contain stack traces, SQL queries, configuration details, secrets, request bodies, or another user's data.

Example business error response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "code": "INVALID_INPUT",
  "request_id": "req_9FD8"
}
```

This structure illustrates error representation; specific fields and codes depend on the contract. Field-level errors may be returned when needed to help fix input, but **never echo raw sensitive values** or expose internal details. Use `request_id` for operators to correlate authorized logs instead of embedding full stack traces in responses.

### 12.2. Cases Requiring Uniform Responses

- Login or password reset requests: avoid responses revealing whether an account exists if policy requires anti-enumeration.
- Looking up unauthorized records: return a standardized error avoiding disclosure of another subject's data.
- OTP verification: never return the OTP, hashes, secrets, or values aiding OTP guessing.
- Payments: never return full card numbers, verification codes, card-processing payloads, or internal anti-fraud details.

HTTP status and message choices must balance protocol correctness, UX, and probing risks; there is no single masking pattern suited to every case.

### 12.3. Minimize Information in Headers and Links

Review:

- Does `Location` contain tokens, PII, or internal paths?
- Does `Set-Cookie` have appropriate security flags and stay out of logs?
- Is personal data inadvertently placed into custom headers, trace baggage, or correlation IDs?
- Do pagination links copy query strings containing emails, phone numbers, or tokens?
- Do error headers expose unnecessary deployment details?

Never put API keys, session IDs, or sensitive data in URLs for copy-paste convenience. URLs routinely appear in browser history, proxies, logs, and referrers.

## 13. Caches and Downstream Copies Generated After Response

Even a minimal response can be persisted across many layers: CDN, proxy, browser cache, service worker, mobile app, SDK, APM, test tools, HAR files, or gateway logs.

### Questions Before Allowing Caching

1. Does the response contain personal data or vary by user/tenant?
2. Is any cache shared across multiple callers?
3. Does the cache key adequately distinguish identity/scope?
4. When a subject modifies or deletes data, is there a cache invalidation mechanism?
5. How long are caches and snapshots kept, and who can read them?
6. Does availability/performance justify storing this type of data?

For responses containing sensitive personal data, `Cache-Control: no-store` is usually appropriate. For private data permitted to be cached in a specific context, design `private`, TTL, and cache keys carefully; do not use shared CDN caching by default for personalized responses. Cache headers must be configured, tested at proxies/CDNs, and applied consistently; a single declaration does not guarantee all external copies vanish.

**Do not confuse smaller payload size with less data stored on the device.** An email returned to a legitimate user can still be stored long-term in a local database or crash report if the app manages lifecycle poorly.

## 14. Response Logging, Tracing, and Observability

Avoid logging full response bodies just for debugging, especially for profile, order, authentication, or sensitive endpoints. A minimized response DTO may still contain personal data that operators do not need to read.

Instead of:

```text
200 GET /v1/me/orders/ord_207 response_body=<complete JSON>
```

prefer minimal technical metadata:

```json
{
  "timestamp": "2026-11-30T03:21:40Z",
  "service": "order-api",
  "route_pattern": "/v1/me/orders/{order_id}",
  "status_code": 200,
  "latency_ms": 61,
  "request_id": "req_9FD8",
  "response_schema": "OrderDetailDto/v1",
  "response_bytes": 482
}
```

Request/trace IDs can still link to personal data in other systems and must be protected with access control, retention limits, and proper purpose. Do not record raw access tokens, cookie values, card numbers, or personal data fields in span attributes. When debugging a specific field is needed, use a scoped, time-bound, approved, and audited observability mechanism.

## 15. Returning Information to Partners and Third Parties

Partner APIs require contracts separate from internal APIs. When informing a logistics partner which order to deliver, contact details and address may genuinely be required; yet that partner has no default reason to receive purchase history, account status, customer care notes, or advertising identifiers.

Each contract must describe:

- Approved purpose and recipients.
- Specific field list, semantics, record scope, and sensitive fields.
- Client, tenant, order/object ID, and operation-type authorization.
- Transport protections, rate limits, auditing, and bulk export prevention.
- Retention, onward transfer, deletion rules, and handling data subject requests.
- Approval and testing mechanisms when adding fields or expanding partners.

Do not allow partners to pass `include=all` or share credentials with broad-privilege internal services. If a different payload is needed, explicitly define a purpose-built response instead of adding a "full details" flag.

**Server-to-server APIs are also data-sharing points.** Data not appearing in a browser does not exempt it from transparency obligations, partner governance, or privacy impact assessments.

## 16. Designing Schema Changes and Compatibility

APIs inevitably evolve. A common hazard is assuming "adding a field is backward compatible" and skipping thorough review. For privacy, **adding a field to a response expands data sharing**, even if legacy clients ignore the new field.

Suppose a PR proposes adding `customer_email` to `OrderListItemDto` for a future screen. Required steps beforehand:

1. Determine whether the current use case truly needs the email.
2. Check all other consumers of this API, including logs, older mobile apps, SDKs, and partners.
3. Check whether email can be replaced by a reference ID or a task-specific endpoint.
4. Check field-level and purpose authorization, privacy notices, retention, and partners.
5. Review schema/contract tests and caching impacts.
6. Release only after completing appropriate reviews and controls.

For legacy APIs that historically returned excessive data, removing fields can break consumers. Inventory consumers, measure usage via safe metadata, agree on a migration plan, and use endpoint/schema versioning or transition periods where needed. Do not keep an over-exposing response indefinitely due to undocumented dependencies.

### "Safe-by-Default" Schema Design

- Fields appear only when declared in the DTO allowlist.
- Sensitive fields cannot leak automatically through a serializer when added to an entity.
- Returned values are validated against the endpoint schema.
- Field names express business semantics; `internal_*` fields never appear in public APIs.
- Optional fields have clear semantics.
- API contracts have owners, change reviews, and periodic audits.

## 17. Testing Minimal Responses

Do not merely check that an endpoint returns status `200` and includes expected fields. Verify **it contains no out-of-contract fields**, while ensuring object-level authorization and checking that sensitive data does not leak via side channels.

### 17.1. Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Return order list for valid user | Contains only the defined summary field set |
| User A queries User B's order ID | Denied/returns no B data, even if ID is guessable |
| Client requests `fields=*` | Must not expose sensitive fields; request restricted or rejected |
| Client requests `include=customer,internalNotes` | Only authorized relations/fields can be output |
| User in tenant A changes tenant in URL/query | Cannot read or disclose tenant B data |
| Developer adds sensitive field to entity | Response DTO does not automatically include that field |
| Endpoint returns validation error | Does not echo sensitive values or stack traces |
| Personalized response passes through CDN | Not cached/shared with another account |
| API sends data to partner | Only contract fields and granted permissions |
| Multi-level or aliased GraphQL query | Enforces resolver permissions, caps depth/cost |
| Query executed after permission revocation | No longer accesses the data |
| Personal data deleted/rectified | Responses and managed caches reflect appropriate state |

### 17.2. Allowlist Contract Test

Illustrative TypeScript test example:

```typescript
const allowedFields = new Set(["id", "status", "placed_at", "total"]);

const response = await authenticatedClient.get("/v1/me/orders");
expect(response.status).toBe(200);

for (const item of response.body.items) {
  const keys = Object.keys(item);
  for (const key of keys) {
    expect(allowedFields.has(key)).toBe(true);
  }
  expect(item).not.toHaveProperty("email");
  expect(item).not.toHaveProperty("password_hash");
  expect(item).not.toHaveProperty("internal_risk_score");
}
```

This is a contract check example and does not replace authorization testing. Add tests with two distinct accounts and two tenants, different roles, optional fields, error cases, direct API calls, and realistic edge cases. When using a schema validator, verify whether unknown-field stripping or rejection matches the design choice.

### 17.3. Observing Responses Without Increasing Leaks

To check whether an endpoint over-exposes data, inventory **field names and response sizes** alongside schema reviews and privacy assessments. Avoid mass-logging real bodies containing PII as an audit tool. When illustrative samples are needed, use synthetic or test data containing no real information.

## 18. Practical Scenarios

### Scenario A: User Profile API

A product team uses the same `GET /users/{id}` endpoint for the user's own account page, public profile page, and admin dashboard. The endpoint returns email, phone, date_of_birth, and internal status to all clients; the frontend hides unused fields.

**Analysis:** differing roles and purposes are mixed into one response; UI hiding does not stop clients from reading the payload. Date of birth and phone number are likely unnecessary on a public profile.

**Improvement direction:** separate public contracts, self-subject contracts, and authorized staff contracts. Enforce object- and field-level permissions, use allowlist DTOs, trim source queries, and test with multi-role accounts.

### Scenario B: Analytics Service Requests All Order Fields

The analytics team wants reports on cancellation rates and average delivery time. They ask Order Service to export all orders including address, phone, customer notes, and payment identity.

**Analysis:** metrics require status, timestamps, and certain necessary grouping attributes; direct identifiers are generally unnecessary.

**Improvement direction:** send field-minimized events or aggregated reports. If linking events over time is needed, use a scoped reference ID with an appropriate lifetime; do not treat that ID as anonymous.

### Scenario C: API Returns Few Fields Yet Exposes Another Person's Orders

An API returns exactly three fields: `id`, `status`, `total`. However, the endpoint accepts any `order_id` and checks only that the caller is logged in.

**Analysis:** a small response still violates privacy because callers can probe orders that do not belong to them. This is an object-level authorization flaw.

**Improvement direction:** bind owner/tenant from verified identity at the query and policy layers; test cross-user/cross-tenant access and prevent enumeration.

### Scenario D: API Is Minimal Yet Responses Appear in Gateway Logs

The controller uses standard DTOs and returns no extra fields. However, the gateway is configured to log entire response bodies—including legitimate shipping addresses—and forwards logs to a third-party observability tool.

**Analysis:** data is still copied, shared, and retained where it does not serve the delivery purpose.

**Improvement direction:** disable body logging by default, log only route pattern/status/latency/request ID, restrict partner access, review old logs, and check traces, backups, and retention.

### Scenario E: Delivery Service Needs Exact Address

An engineering team tries to apply a blanket rule "no API may return addresses," yet the shipping partner needs the recipient's name and delivery address to fulfill the job.

**Analysis:** minimization does not mean removing essential data. Returning insufficient info breaks business logic and causes failed deliveries.

**Improvement direction:** create a delivery endpoint with machine-to-machine authentication, a contract containing only required address and contact info, scoped to assigned orders, controlling recipients, usage duration, retention, and deletion.

## 19. Data Subject Rights and Response Retention

Having an API return minimal data does not eliminate obligations to manage data stored in source systems, partners, and clients. Across the personal data lifecycle:

| Stage | Application to Responses |
| --- | --- |
| Purpose definition | Each response has a clear recipient and purpose |
| Collection/capture | Do not collect unnecessary fields just "in case they might be returned" |
| Usage | Controllers, DTOs, and policies output only appropriate fields |
| Sharing | Partner and service-to-service APIs have separate contracts and permissions |
| Retention | Caches, exports, logs, queues, mobile apps, and snapshots have TTLs/management processes |
| Access/rectification/deletion | Proper workflows exist to verify, locate, provide, or update/delete data under valid rights |
| Impact assessment | Evaluate linkability risks, sensitive data, recipients, and access scale |

### When a Data Subject Requests Access to Their Data

Minimal day-to-day endpoints and **workflows for fulfilling subject access rights** serve two different purposes. Do not cite "our responses must be minimal" to deny providing data that a subject is entitled to receive under applicable law. Data rights workflows may use dedicated endpoints or channels, verify identity, and apply valid limits/scopes.

### When a Data Subject Requests Deletion

Deleting source data may need to be paired with deleting/invalidating caches, exports, synced data, and copies within policy scope. For backups or data retained under valid obligations, establish controls, durations, explanations, and handling processes. Do not claim "completely deleted everywhere" simply because an endpoint stops returning a field.

### When Purpose Changes

If a response is expanded to support analytics or sharing with a new partner, re-evaluate the purpose, appropriate processing basis, transparency notice, choice/consent where applicable, retention, and impact assessment. Technical JSON compatibility does not replace privacy review.

## 20. API Design and Review Checklist

Before releasing an endpoint or adding fields to a response:

- [ ] Specific use case, recipient, and processing purpose are defined for the endpoint.
- [ ] Every genuinely necessary field is identified; sensitive fields have a clear usage rationale.
- [ ] List, detail, public, self-service, internal support, and partner APIs are separated.
- [ ] Response uses an allowlist DTO/schema; ORM entities are never serialized directly.
- [ ] Object-level and field-level authorization are enforced on the backend.
- [ ] Owner, tenant, and scope constraints derive from verified identity.
- [ ] Unnecessary fields are excluded right at the query or upstream service where reasonable.
- [ ] Query `fields`, `include`, GraphQL, and filters cannot bypass authorization.
- [ ] Lists have server-enforced pagination/limits, anti-enumeration, and broad-query protections.
- [ ] Error responses, metadata, headers, and links do not leak raw data/secrets.
- [ ] Caches, gateways, CDNs, logs, APM, message queues, and copies are controlled.
- [ ] Partner APIs have separate schemas and purpose-scoped permissions.
- [ ] Impacts of adding/removing fields are reviewed for consumers and privacy.
- [ ] Negative field tests (must not be exposed), cross-user/tenant tests, and bulk export tests exist.
- [ ] Retention, deletion, update, and subject rights execution plans exist.
- [ ] PIA/DPIA review is considered when expanding sharing, sensitive data, or high-risk processing.

### Self-Check Questions

1. Why is hiding an email field via CSS while still returning email in JSON not response minimization?
2. An API returns exactly three fields without checking the owner. Does that API protect privacy?
3. What is the difference between an **allowlist DTO** and serializing the entire entity then deleting a few fields?
4. Why can `fields=*` or GraphQL field selection not replace field-level authorization?
5. Which channels outside the JSON body can leak data in a response?
6. When is it necessary to return raw personal data to a partner, and what controls must accompany it?
7. If a user requests data access under valid rights, why can you not reply "our API only has minimal responses"?

## 21. Conclusion

**Minimal response design** is a deliberate decision about **what data leaves a system, to which recipient, for what purpose, and at what level of detail**. A sustainable implementation relies on use cases, object/field authentication and authorization, allowlist DTOs/schemas, appropriate projections, result quantity limits, and controls over metadata, errors, caches, logs, and inter-microservice sharing paths.

To satisfy the **Privacy by Design** goals of the data protection and privacy module, API contracts must be evaluated alongside collection minimization, purpose transparency, partner governance, retention, deletion, and exercising subject rights. **Minimal responses are an important risk-reduction layer, but they are only safe when the recipient is authorized and the entire data lifecycle remains controlled.**
