# Data Minimization — Minimizing Data in Secure Design

An e-commerce application wants to display **delivery status**. The screen only needs the order ID, status, estimated delivery time, and partial recipient information. However, `GET /orders/{id}` returns the entire record: full name, email, phone number, address, payment history, internal support agent notes, third-party identifiers, and several admin-only fields. To "simplify integration," the API also publishes the full object onto the event bus, writes it to logs on error, and ingests it into the analytics warehouse.

Even when the endpoint has authentication and TLS, this design creates far too many places where information can leak. An authorization bug in the API, overly broad log-read permissions, a compromised event consumer, or a misconfigured analytics warehouse could expose massive amounts of data **that was never needed to view delivery status**.

**Data minimization** means asking from the earliest architectural stage: **what data is genuinely required for a specific purpose, who needs to see it, at what granularity, for how long, and across which systems?** Every field, copy, sharing destination, or retention period beyond actual need expands the attack surface and increases protection costs.

This lesson belongs to the **Data protection** chapter of the *Secure Design Principles* module. Its goal is to apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identify trust boundaries, reduce attack surface, and evaluate architectural decisions before deployment.

> **Core invariant:** Every feature may collect, retrieve, process, transmit, retain, and display **only the minimum dataset necessary to fulfill a defined and authorized purpose**. Secondary paths such as logs, queues, caches, backups, or partners must not automatically receive the full original record.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain the differences between **data minimization**, data security, purpose limitation, access control, and storage limitation.
2. Identify **business purposes**, mandatory data, and extraneous data at each processing step.
3. Design **positive field projection**, API DTOs, scoped queries, and minimal event payloads.
4. Reduce information leakage across **logs, traces, analytics, caches, queues, file exports, webhooks, and third-party APIs**.
5. Choose appropriate granularity, aggregation levels, masking/encryption techniques, or identity substitution; understand the limitations of each technique.
6. Design lifecycle **retention, deletion, purge, backup, and legal hold** policies rather than keeping data indefinitely just because storage is available.
7. Combine minimization with **object/field/tenant authorization**, IAM, workload isolation, and fail-secure error handling.
8. Build threat models, negative tests, monitoring metrics, and ADRs for data minimization decisions.

## 2. What Is Data Minimization?

Data minimization is a design principle requiring that data used be **adequate, relevant, and limited to what is necessary for the specified purpose**. In software engineering, it can be viewed as optimizing five dimensions simultaneously:

- **Subject/record scope:** Retrieve only the relevant customer, order, tenant, or document set.
- **Attribute/field scope:** Fetch and return only the required fields.
- **Granularity:** Provide only the required level of precision; use ranges, buckets, or masked details where possible.
- **Recipient and copy scope:** Send only to systems/callers that genuinely need it, avoiding gratuitous replication.
- **Lifetime:** Retain data only for the required duration, then delete, coarsen granularity, or transition state per policy.

A useful mental model:

```text
Authorized purpose
   ↓
Required records?
   ↓
Required fields?
   ↓
Required precision?
   ↓
Who needs to receive it?
   ↓
How long to retain?
   ↓
Provable via contracts and tests?
```

There is no absolute "fewer bytes is always better" rule. Stripping data needed to accurately verify a recipient, detect fraud, or guarantee transaction integrity can make a system incorrect or insecure. Seek the **minimum dataset sufficient for the purpose and real constraints**, rather than cutting fields arbitrarily.

### Data Minimization Is Not Just "Hiding Fields in the UI"

A field may never appear on screen yet still be:

- Queried from the database and held in memory.
- Serialized into the response even though the UI ignores it.
- Cached at a CDN or browser.
- Logged verbatim in request/response logs.
- Enqueued for worker processing.
- Sent via webhooks or analytics SDKs.
- Copied into data warehouses, test datasets, and backups.

To reduce the attack surface, minimization must occur **at every data boundary**, not just the presentation layer.

## 3. Distinguishing Related Principles

| Principle | Core Question | How It Differs from Data Minimization |
| --- | --- | --- |
| **Data minimization** | Do we need this data, this detail, or this copy? | Reduces the actual presence and scope of data |
| **Purpose limitation** | Is data used strictly for the specified purpose? | Constrains reason for use, even for already-collected data |
| **Storage limitation / retention** | Do we still need to store it after this point? | Focuses on storage duration; a key dimension of minimization |
| **Least privilege** | Which principal is allowed to read/write the data? | Restricts actor permissions; does not eliminate unnecessary data |
| **Deny by default** | Without an explicit ALLOW, what does the system do? | Blocks unauthorized access, even to minimized data |
| **Encryption** | How is data protected at rest and in transit? | Protects existing data; does not justify collecting it |
| **Pseudonymization** | Does it reduce direct linkability to an individual? | Data may remain identifiable if keys/linkage capabilities exist |
| **Anonymization** | Can an individual still be reasonably re-identified? | Requires assessing re-identification risk, not just dropping names |
| **Retention / deletion** | What happens when the need expires? | Controls lifecycle, copies, and deletion capability |

### Example

A data store protected by strong AES encryption that holds **national ID numbers, addresses, birth dates, purchase histories, and precise locations** of millions of people serving no current business purpose still violates the spirit of minimization. Encryption does not answer **why those fields are kept at all**.

Conversely, an API returning only `orderStatus` still violates authorization if it lets a Tenant A user view the status of a Tenant B order. **Minimization and authorization complement each other**; neither replaces the other.

## 4. Why Minimization Makes Systems Safer

Imagine an attacker exploiting any of the following surfaces:

- A BOLA/IDOR bug in an API.
- A leaked notification worker token.
- Overly broad log-viewer permissions.
- A webhook misdirected to the wrong endpoint.
- A stolen legacy backup.
- An analytics dashboard allowing data export.
- A cache bug serving an admin response to a regular user.

If each location holds **only the subset of data strictly needed**, the blast radius can be dramatically smaller than when every location holds the full record.

### Causal Chain

```mermaid
flowchart LR
    S[Source data] --> API[API]
    S --> LOG[Logs]
    S --> QUEUE[Queue]
    S --> ANALYTICS[Analytics]
    S --> BACKUP[Backups]
    API --> THIRD[Partner]
    LOG --> L[Log readers]
    QUEUE --> W[Worker]
    ANALYTICS --> A[Report users]
```

**Every copy introduces a new set of permissions, configurations, lifecycles, and leakage paths.** Minimization reduces both the number of edges and the volume of data flowing across them.

### Impact by Security Property

| Property | How Minimized Data Helps Protect It |
| --- | --- |
| Confidentiality | Less information available to be read or exfiltrated without authorization |
| Integrity | Fewer privileged fields exposed to mass assignment or accidental modification |
| Availability | Less data processed, fewer heavy queries/exports, lower storage overhead |
| Privacy | Less personal information propagating beyond its intended purpose |
| Compliance | Easier to define purpose, retention, access, and processing rights |
| Incident response | Narrows the scope of data and systems requiring investigation upon a leak |
| Auditability | Easier to prove each recipient receives only appropriate data |

This is a **risk-reduction benefit**, not an absolute guarantee. Minimal yet highly sensitive data—such as a payment token—still requires strong controls.

## 5. Running Example: Order Status Lookup

Suppose a multi-tenant SaaS manages orders for multiple stores:

- `tenant_A` and `tenant_B` are two independent stores.
- User U in tenant A is authorized to view order O1.
- Order O2 belongs to tenant B.
- The `orders` and `customers` databases store rich information for checkout, delivery, reconciliation, support, and analytics.
- The "Track Order" screen only needs **processing, in transit, delivered**, estimated delivery date, and a reference code.

### An Overly Rich Internal Entity

```ts
type OrderEntity = {
  id: string;
  tenantId: string;
  customerId: string;
  recipientName: string;
  recipientPhone: string;
  recipientEmail: string;
  shippingAddress: string;
  dateOfBirth?: string;
  paymentProviderCustomerId: string;
  paymentInstrumentReference: string;
  fraudSignals: Record<string, unknown>;
  supportPrivateNotes: string;
  internalRiskScore: number;
  shippingStatus: "PROCESSING" | "IN_TRANSIT" | "DELIVERED";
  estimatedDeliveryAt: string | null;
  updatedAt: string;
};
```

Not every field is "unnecessary" to the entire system. `shippingAddress` may be needed by the carrier; `paymentInstrumentReference` by reconciliation; `supportPrivateNotes` by authorized support agents. However, **they are not all needed in every single feature**.

### API Contract for the Tracking Screen

```ts
type OrderTrackingResponse = {
  orderId: string;
  shippingStatus: "PROCESSING" | "IN_TRANSIT" | "DELIVERED";
  estimatedDeliveryAt: string | null;
  updatedAt: string;
};
```

Here, there is no full name, address, phone number, risk score, or payment token. If the UI needs to show "delivering to phone ending in 24," establish the justification and return only the **approved partial representation**; never send the full phone number and mask it with CSS.

### Security Invariants for the Example

1. User U reads only orders within their authorized tenant/resource scope.
2. The Tracking API returns only fields needed for tracking.
3. The Notification worker receives only the information needed to send a notification.
4. Analytics has no automatic access to individual customer PII.
5. Error logs never contain raw order/customer objects.
6. Retention for addresses, tracking logs, analytics, and backups is managed separately by purpose.
7. When any rule or data source cannot be verified, the system **never falls back to returning the full entity**.

## 6. Start with Purpose, Not the Database Table

A common architectural mistake is: "The `customers` table already has 40 columns, let's fetch all of them just in case." That is **data collection by availability**, not by necessity.

Instead, build a **purpose-to-data map**:

| Purpose | Truly Needed Fields (Illustrative) | Recipient | Granularity | Lifecycle |
| --- | --- | --- | --- | --- |
| Order tracking | Order ID, status, ETA | Customer authorized on order | Per specific order | While feature is provided |
| Delivery | Recipient name, address, appropriate contact | Contracted fulfillment/shipper | Sufficient for delivery | Per delivery need and related obligations |
| Refunds | Payment ID, amount, currency, status | Payment service | Per transaction | Per transaction/reconciliation requirements |
| Fraud prevention | Signals evaluated as necessary | Authorized risk engine | Per approved model | Per specific policy |
| Support | Order ID, status, ticket-handling info | Support actor assigned to ticket | Masked/limited if sufficient | Per ticket lifecycle |
| Sales metrics | Order count, revenue by bucket | Analytics | Aggregated | Per reporting purpose |

Retention durations in this table intentionally avoid arbitrary "30/90/365 days" figures; actual durations depend on business needs, applicable regulations, reconciliation obligations, and risk. **Projects need retention policies with clear owners and concrete justification**.

### Questions to Ask When Adding a Field

- Which feature will use this field?
- Is this field mandatory, or merely "just in case"?
- Can it be derived/computed on demand instead of stored?
- Can a **boolean**, tier, aggregate, or reference code replace the raw value?
- Can precision be reduced (e.g., city level instead of GPS coordinates)?
- Who can access it, and under which action/resource/tenant rules?
- Will any downstream system automatically ingest the new field?
- Who decides retention and when it is deleted?
- On authorization failure or processing error, are there leak paths via logs/caches/exports?

Answers should be documented in **schemas/contracts/ADRs**, not left to verbal discussion.

## 7. Minimization at Data Collection

Collection is the easiest stage to eliminate long-term risk: **data never collected never needs encryption, authorization, backup, or deletion in downstream systems**.

### Forms of Over-Collection

- Checkout forms requiring date of birth even when no feature uses it.
- Mobile apps requesting continuous precise location just to display the nearest store once.
- APIs requiring full identity documents when age verification could use an approved verification outcome.
- Clients uploading an entire address book when the user only selects one recipient.
- Analytics SDKs recording all input keystrokes for "debugging."
- Systems automatically collecting detailed device fingerprints with no defined use case or risk justification.

### Design Guidelines

1. List purposes and verify data necessity.
2. Truly **optional** fields must be optional across UI, API, and DB.
3. Do not send unneeded fields to the backend simply because the client already holds them.
4. Avoid "collect now, decide later" for personal/sensitive data.
5. For high-risk data, consider client-side/on-device processing where appropriate so raw values never leave the device.
6. Limit resolution, quantity, file size, and collection duration.
7. When expanding purposes, re-evaluate necessity and processing basis; never repurpose old data for new features by default.

### Example: Verifying Minimum Age

If business logic only needs to know whether a user meets an **age threshold**, consider accepting a **trusted verification result** rather than storing the full date of birth. However, the proof must be issued/verified by an accepted source with appropriate scope/expiry; **a self-asserted boolean `isAdult=true` is insufficient** for use cases requiring genuine verification.

This illustrates **granularity reduction**, not legal advice or a universal default across all markets.

## 8. Minimization in API Requests and Responses

### 8.1. Action-Specific Request DTOs

An API updating a phone number should not accept the entire profile:

```ts
// BAD: accepts unrelated fields and risks mass assignment.
app.patch("/profile", async (req) => {
  return profiles.update(req.user.id, req.body);
});
```

If `req.body` includes `role`, `tenantId`, or `accountStatus`, the code could inadvertently modify privileged state.

A clearer contract:

```ts
type UpdatePhoneRequest = Readonly<{
  phone: string;
}>;

async function updatePhone(
  actor: VerifiedActor,
  input: UpdatePhoneRequest
) {
  const phone = parseAndNormalizePhone(input.phone);
  await profilePolicy.require(actor, "profile.update_phone", actor.userId);
  return profiles.updatePhoneOnly(actor.userId, phone);
}
```

A **positive field allowlist** simultaneously shrinks processed data and reduces mass-assignment attack surface.

### 8.2. Consumer-Specific Response DTOs

```ts
type TrackingDto = Readonly<{
  orderId: string;
  status: "PROCESSING" | "IN_TRANSIT" | "DELIVERED";
  eta: string | null;
}>;

function toTrackingDto(
  order: Pick<OrderEntity, "id" | "shippingStatus" | "estimatedDeliveryAt">
): TrackingDto {
  return {
    orderId: order.id,
    status: order.shippingStatus,
    eta: order.estimatedDeliveryAt
  };
}
```

**Avoid**:

```ts
// BAD: any new field added to OrderEntity will automatically appear in JSON.
return res.json(orderEntity);
```

Adding `fraudSignals` or `supportPrivateNotes` to the database model must never cause those fields to automatically surface in the API.

### 8.3. Do Not Pass Raw Objects Across Multiple Hops

A service might only need `orderId` and `status`, yet if a BFF forwards the entire `OrderEntity` to a notification worker, every sensitive field crosses a trust boundary. Use **dedicated contracts per communication edge** rather than serializing internal objects.

## 9. Read Only Necessary Columns and Rows from the Database

Minimization should begin **before data leaves the source**. Filtering in a controller after loading an entire table does not reduce permissions or the volume of data traversing DB connections, memory, and instrumentation.

### Anti-pattern

```sql
-- Too broad for tracking screen and risks cross-tenant leakage.
SELECT *
FROM orders
WHERE id = $1;
```

### Scoped Query with Projection

```sql
-- tenant_id must come from verified membership/context.
SELECT id,
       shipping_status,
       estimated_delivery_at,
       updated_at
FROM orders
WHERE id = $1
  AND tenant_id = $2;
```

This query helps reduce **both rows and columns**. However, it **does not prove by itself** that the user may read the order: if the user is not the owner, an authorized share recipient, or lacks the `order.track` permission, policy must still deny access.

### Lists and Pagination

```sql
SELECT id, shipping_status, estimated_delivery_at
FROM orders
WHERE tenant_id = $1
  AND customer_id = $2
  AND created_at >= $3
ORDER BY created_at DESC, id DESC
LIMIT $4;
```

Requirements here:

- `$1`, `$2` come from an authoritative principal/scope.
- `$3` reflects the time window needed by the feature.
- `$4` has a **server-enforced maximum cap**, preventing clients from requesting unbounded rows.
- Keyset pagination may outperform large offsets in many systems.
- Never return full rows or sensitive fields inside pagination metadata.

### Avoid "Fetch All Then Filter" Queries

```ts
// BAD: loads the entire list first, then filters locally.
const allOrders = await db.orders.findAll();
return allOrders
  .filter(o => o.tenantId === actor.tenantId)
  .map(toTrackingDto);
```

Even if the final response is filtered, other tenants' data still enters process memory and may appear in logs, crash dumps, or instrumentation hooks. Apply filters at the data source and use restricted DB/IAM roles as defense in depth.

## 10. Data Minimization and Object/Field-Level Authorization

**Minimized data** given to the wrong person is still insecure.

A tracking request must verify:

- The principal is authenticated.
- The user has a relationship to the order and tenant.
- Action `order.track` is permitted on that order.
- Field projection matches the role/relationship.
- Resource state permits disclosing the status.
- No mandatory deny conditions (such as legal restrictions or classification rules) are violated.

### Two Independent Matrices

**Authorization matrix:**

| Principal | Action | Resource | Outcome |
| --- | --- | --- | --- |
| Customer owning O1 | `order.track` | O1 | PERMIT |
| Tenant A customer | `order.track` | Tenant B's O2 | DENY |
| Fulfillment staff | `order.ship` | Assigned orders | Conditional |
| Notification worker | `order.track` | Arbitrary order set | Not by default |

**Data projection matrix:**

| Consumer | Potentially Needed Fields |
| --- | --- |
| Order-owning customer | Order ID, status, ETA |
| Assigned shipper | Address and contact details sufficient to deliver |
| Support on ticket | Information needed to resolve ticket, masked where appropriate |
| Analytics | Counts, revenue totals, time buckets |
| Audit | Actor, action, resource ID, decision, outcome |

Both **access permission and field restriction** must be satisfied. A user holding `order.track` does not automatically hold `order.read_payment_data`.

### Positive Projection Based on Permissions

```ts
function toAuthorizedOrderView(
  resource: OrderEntity,
  projection: ReadonlySet<"tracking" | "delivery_contact">
) {
  const result: Record<string, unknown> = {
    orderId: resource.id
  };

  if (projection.has("tracking")) {
    result.shippingStatus = resource.shippingStatus;
    result.estimatedDeliveryAt = resource.estimatedDeliveryAt;
  }

  if (projection.has("delivery_contact")) {
    // Only for consumers granted delivery contact permissions.
    result.recipientName = resource.recipientName;
    result.recipientPhone = resource.recipientPhone;
  }

  return result;
}
```

`projection` must originate from an authoritative policy, never by trusting a client-supplied `requestedFields` array. If policy evaluation fails, never fall back to returning the full entity.

## 11. GraphQL and REST Expansion: Selecting Fields Is Not a License

GraphQL lets clients request fields flexibly. That **does not mean** every schema field is permitted for every principal.

```graphql
query {
  order(id: "O1") {
    id
    shippingStatus
    recipientPhone
    paymentInstrumentReference
    fraudSignals
  }
}
```

A client authorized for tracking might attempt to request phone, payment, or fraud signals. Systems need:

- Strict field-level policies or audience-specific schemas.
- Query depth, complexity, and collection size limits.
- Resolvers that never return raw ORM entities.
- Dataloaders/caches that never mix admin and regular-user projections.
- Explicit default deny for new fields, especially sensitive ones.
- Introspection/schema exposure limits aligned with the threat model, while **never treating hidden schemas as a substitute for authorization**.

For REST, query parameters like `?include=customer,payment,internalNotes` must also pass allowlists and field authorization; never turn `include=*` into permission to export everything.

## 12. Minimizing Data in Service-to-Service Communication

A multi-service architecture might pass a `Customer` object through API gateway → order service → email service → analytics service. Every hop increases the number of places where data must be protected.

### Anti-pattern: Events Containing Full Entities

```json
{
  "eventType": "OrderStatusChanged",
  "order": {
    "id": "O1",
    "tenantId": "tenant_A",
    "customerName": "Example Customer",
    "email": "customer@example.test",
    "phone": "000000000",
    "shippingAddress": "Example Address",
    "paymentReference": "sensitive-ref",
    "fraudSignals": {"internalScore": 42},
    "shippingStatus": "IN_TRANSIT"
  }
}
```

A consumer building a statistics dashboard does not need email, address, or fraud signals. Because event buses have many subscribers, overly wide payloads turn **subscribe** access into unnecessary data exposure.

### Minimal Event Contract

```json
{
  "eventId": "evt_901",
  "eventType": "OrderStatusChanged",
  "tenantId": "tenant_A",
  "orderId": "O1",
  "newStatus": "IN_TRANSIT",
  "occurredAt": "2026-12-03T04:30:00Z",
  "schemaVersion": 1
}
```

Even `tenantId` or `orderId` may be sensitive in certain environments; subscribers, retention, and logs must be restricted accordingly.

### "Just Send the ID and Let Consumers Fetch" Is Not Enough Either

If an event carries only `orderId` yet every consumer holds an `orders.read_all` token, the architecture still allows over-reading. You need:

- Proper consumer identity and operation scopes.
- Purpose-specific endpoints, e.g., `getTrackingForNotification`.
- Resource/tenant policies.
- Rate/size limits and auditing.
- Never treat an event ID as permission.

**Minimal event data + least-privilege source read permissions** systematically reduce risk.

## 13. Queues and Workers: Minimize Both Privileges and Data

Workers typically run asynchronously with their own credentials and can receive jobs from multiple producers. A queue handling `SendDeliveryNotification` does not need to carry full customer profiles or payment tokens.

### Safer Job Payload

```json
{
  "jobId": "job_481",
  "kind": "SEND_DELIVERY_NOTICE",
  "tenantId": "tenant_A",
  "orderId": "O1",
  "templateId": "delivery-status-v2"
}
```

Worker behavior:

1. Authenticate the job source and verify against the trusted job store.
2. Verify tenant, job type, status, expiry, and scope.
3. Read **only the fields necessary** to construct the notification.
4. Never log addresses or full profiles.
5. Deliver only to the workflow-verified recipient.
6. Record outcome/idempotency; avoid duplicate deliveries violating contracts.

### Minimization Must Not Break Replay Protection

A job may require `eventId`, `jobId`, `attemptId`, or an idempotency key to prevent replay. These fields serve a **clear security purpose**; do not remove them merely to shorten payloads.

### Dead-Letter Queues (DLQ) and Retries

DLQs can retain messages for days, replicating sensitive data outside primary retention schedules. Therefore:

- Keep payloads minimal at the source.
- Enforce TTLs, view/replay permissions, and deletion workflows.
- Never let error handlers do `console.log(message)` and dump full PII.
- Never use admin privileges to fetch full customer records when a message lacks fields.
- Audit replays and validate scope at execution time.

## 14. Data Minimization in Logs, Audits, and Tracing

Logs are an easily overlooked **data copy**: many developers, SREs, alerting tools, and analytics services can access them; retention differs from databases; and data may be forwarded to third parties.

### Anti-pattern

```ts
// INTENTIONALLY INSECURE.
logger.error("Order request failed", {
  requestBody: req.body,
  responseBody: providerResponse,
  authorization: req.headers.authorization,
  user: fullCustomerEntity
});
```

This snippet can record bearer tokens, addresses, phone numbers, payment references, customer profiles, and partner responses.

### Allowlist Structured Logging

```ts
logger.warn("order_tracking_denied", {
  requestId: requestContext.requestId,
  actorRef: requestContext.actor.id,
  tenantRef: requestContext.actor.tenantId,
  action: "order.track",
  resourceRef: orderId,
  reasonCode: "NOT_AUTHORIZED",
  policyVersion: policy.version,
  outcome: "DENIED"
});
```

Log only fields needed for investigation. `actorRef` and `resourceRef` may still relate to individuals or organizations, so read permissions and retention must still be governed.

### Recommended Logging Policy

- **Allowlist fields** instead of serializing arbitrary error or request objects.
- Never log raw `Authorization` headers, cookies, session secrets, API keys, or signed URLs.
- Separate error codes from sensitive detail payloads.
- Mask/redact before data reaches sinks; test that redaction does not miss nested objects.
- Sample/rate-limit repeated errors to avoid recording millions of copies.
- Restrict log read access by role and environment.
- Maintain separate retention schedules for debug logs, audit trails, and security events per requirements.
- Define handling for crash dumps and heap dumps, as they can capture raw data outside standard logging pipelines.

### What Might Audits Need to Retain?

For sensitive actions, audits may need **actor, action, resource, decision, timestamp, outcome, and correlation ID**, without full documents or payment details. If policy or law requires more detailed evidence, establish a **dedicated purpose and scope** with stronger protection rather than enabling full logging on every endpoint.

## 15. Tracing and Observability Also Need Data Contracts

Distributed tracing can easily attach automatically:

- HTTP headers containing tokens.
- SQL queries with bind parameters.
- Raw JSON payloads.
- Emails, phone numbers, or account IDs in span attributes.
- Signed URLs.
- Exception objects containing the entire request.

### Minimal Span Design

```text
traceId
spanId
service.name
operation.name
resource_type
outcome
error_code
duration_ms
sampling_decision
```

A controlled resource reference may be needed for investigation, but user emails or full paths containing secrets are rarely necessary. A **trace ID** correlates requests; it does not replace authorization on data displayed in a trace backend.

### Failure Paths Matter More Than Happy Paths

An API might leak data only when an error occurs:

```ts
// BAD: prints the entire object if validation fails.
throw new Error("Invalid customer: " + JSON.stringify(customer));
```

Sensitive data can persist indefinitely in exception trackers. Tests must cover **validation errors, provider timeouts, DB conflicts, and policy denies**, not just successful requests.

## 16. Caches and CDNs: Do Not Broaden the Blast Radius of Replicated Data

An admin response containing full addresses and phone numbers is cached under a key derived solely from `orderId`. Later, a regular user requests the same order and receives the admin response.

### Defense Layers

1. **Do not cache sensitive fields unnecessarily.**
2. Verify authorization before serving cached data when the contract requires it.
3. Cache keys must reflect tenant, resource, projection/role, or any attribute affecting the response.
4. Set TTLs and invalidation on permission, owner, classification, or data-version changes.
5. Set appropriate `Cache-Control` headers for private responses; avoid accidental `public` CDN caching.
6. Never share the same cache key across responses with different projections.
7. Restrict cache read access and how cache keys are exported or debugged.
8. When cache metadata is missing or mismatched, never fall back to returning the full object.

### Anti-pattern: Projection Omitted from Cache Key

```ts
// BAD: admin and user responses share the same key.
const key = "order:" + orderId;
return await cache.getOrSet(key, () => readOrderForActor(actor, orderId));
```

Even when `readOrderForActor` filters fields properly, the **cached response** may have been generated for a different principal. To mitigate this, cache scoped baseline data and apply field projection on read, or key cached responses by audience/tenant/scope. Choose according to system policy and consistency needs.

## 17. Analytics and BI: From Raw Records to Just Enough Data

Many reporting needs do not require row-level personally identifiable data.

For example, Product wants to know weekly on-time delivery rates. An event may only need:

```json
{
  "week": "2026-W49",
  "regionCode": "R2",
  "deliveryOutcome": "ON_TIME",
  "count": 1
}
```

Even that event could be linked if dimensions are overly granular or groups are too small. For multi-user statistics, consider **aggregating at the source or into sufficiently large groups**, restricting drill-down queries, and assessing re-identification risks.

### Data Granularity Tiers

| Tier | Example | Risk |
| --- | --- | --- |
| Raw identity | Email, address, user-bound ID | Easily linked to an individual |
| Pseudonymized | Stable ID replaced with token/HMAC | Events can still be linked and re-identified |
| Generalized | Age group, broad region, price bracket | Identifiable when combined with other fields |
| Aggregated | Order counts per week/province | Small groups can still leak information |
| Truly anonymized | Data evaluated as not reasonably identifiable in context | Hard to guarantee; requires evaluating methodology and linkability |

**Never call data "anonymous" merely because the `name` column was dropped.** Timestamps, locations, rare histories, and other IDs can enable identity linkage.

### Data Warehouses Need Different Permissions from Production

- Never copy entire production tables to BI simply for convenience.
- Design exports/ETLs **per dataset and purpose**.
- Mask or drop sensitive fields prior to ingestion whenever possible.
- Restrict analyst, dashboard viewer, and service account permissions.
- Govern query-result caches, notebook outputs, and exported files.
- Establish retention and refresh/deletion workflows when sources are corrected or upon valid user requests.
- Control dataset joins that could synthesize new sensitive information.

## 18. Pseudonymization, Tokenization, and Masking

These techniques reduce exposure, but **do not by themselves prove minimization is complete**.

### Masking

For example, displaying `•••• 1234` instead of the full phone number.

- Appropriate when the UI only needs contact recognition.
- If masking happens client-side after the API returns the full value, raw data has already crossed the network/UI boundary.
- Masking must occur at an authoritative boundary before sending to less-privileged consumers.
- Remaining digits may still identify someone when combined with other data.

### Tokenization

Replacing a sensitive value with a token while keeping the mapping in a **token vault** or dedicated service. Key concerns are **who can detokenize**, mapping scope, logging, and retention. Stable tokens also allow linking across events.

### Pseudonymization via HMAC

For example, recognizing "the same user" in logs without storing raw email directly:

```ts
// Conceptual illustration; secret managed outside code via KMS/vault.
import { createHmac } from "node:crypto";

function pseudonymousRef(
  internalUserId: string,
  key: Buffer
): string {
  return createHmac("sha256", key)
    .update(internalUserId, "utf8")
    .digest("hex");
}
```

HMAC resists brute-force guessing better than plain hashes if the secret key is protected. However:

- Values remain **linkable** if the same key is reused across datasets.
- Anyone holding the key and source table can still link/re-identify records.
- Key rotation affects historical correlation.
- Small-domain inputs can still be inferred via auxiliary data or by anyone holding the key.
- HMAC alone does not replace reducing fields, limiting purposes, or enforcing retention.
- Never use pseudonymized IDs as authorization proof.

### Hashing Is Not Anonymization

`SHA-256(email)` does not make an email anonymous: emails come from a searchable domain, and deterministic hashes allow cross-record linkage. Assess re-identification risk in real context, including auxiliary data.

## 19. Encryption, Data Minimization, and Key Management

Encryption protects data at rest or in transit, yet does not make unnecessary data **necessary**. A system storing 100 encrypted fields must still govern all 100 fields for purpose, read permissions, backup, and deletion.

### Defense in Depth

- Encrypt communications appropriately (e.g., TLS) in transit.
- Encrypt stored data according to needs and the threat model.
- Separate key manager/KMS permissions from data-consumer permissions where appropriate.
- Scope credentials per workload/tenant/action; never grant blanket decrypt everywhere.
- Never write plaintext into logs, queues, or caches after decryption.
- Decrypt only at the point where content is genuinely needed.
- Never use "encrypt everything, send everywhere" as a substitute for data minimization.

### Field-Level Decryption as a Secure Operation

```text
request:
  actor = verified support agent
  action = reveal_delivery_contact
  resource = order O1
  context = active support ticket

policy:
  is support actor authorized on ticket and order?
  is ticket state valid?
  which field is needed to resolve the ticket?

effect:
  decrypt/return only the authorized contact field
  audit actor/action/resource/field purpose
```

**Never** allow every service to call `decryptAnyCustomerRecord` when only a notification worker needs a recipient email address.

## 20. Third-Party Sharing: External Parties Need Less Data Than Internal Ones

Sending data to partners creates copies beyond the system's direct control. Define:

- Specific communication purpose.
- Exact fields the partner truly needs.
- Target destination and partner identity.
- Transport protection and mutual authentication mechanisms.
- Contractual terms for retention, onward sharing, deletion, and incident handling.
- Auditability of transmitted data.
- Country/regional scope and applicable obligations, if any.
- Error/retry handling ensuring data is never sent to unapproved destinations.

### Payment Provider Illustration

To create a payment intent, a provider typically needs fields like **amount, currency, merchant reference, and contract-defined transaction data**. Do not send full shipping addresses, support notes, or risk signals without a clear purpose and contract.

```ts
type ProviderPaymentInput = {
  merchantReference: string;
  amountMinor: number;
  currency: "VND" | "USD";
  idempotencyKey: string;
};

async function createPaymentIntent(
  operation: VerifiedPaymentOperation
) {
  const payload: ProviderPaymentInput = {
    merchantReference: operation.id,
    amountMinor: operation.amountMinor,
    currency: operation.currency,
    idempotencyKey: operation.id
  };

  return paymentProvider.createIntent(payload);
}
```

Here `VerifiedPaymentOperation` represents a record with verified permissions/scope and authoritative amount/currency. Never cast client JSON directly and trust it. Specific providers may require different fields; check the actual contract and add **the minimum required**, without treating the example as a fixed API.

### Avoid Sending Data via URLs

Identifiers, secrets, or tokens in query strings can be captured in proxy logs, browser history, analytics, referrers, and caches. Use controlled request bodies/headers per protocol when appropriate; **even with bodies, apply minimization and TLS**.

## 21. Webhooks: Minimize Payloads Both Outbound and Inbound

An outbound webhook like `OrderStatusChanged` only needs to convey:

- Event ID and event type.
- Contractual merchant/tenant reference.
- Authorized order reference.
- New status and timestamp.
- Optionally a signature/timestamp for recipient verification.

Do not automatically send every field of `OrderEntity`.

### Outbound Webhook Contract

```json
{
  "eventId": "evt_901",
  "type": "order.status_changed",
  "orderRef": "external_order_401",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-12-03T04:30:00Z"
}
```

The recipient can fetch additional details via a **separate authorized API** rather than stuffing everything into the webhook. However, do not open a full-data fetch API solely because the webhook payload was trimmed.

### Inbound Webhooks

- Accept only defined fields; validate schemas and sizes.
- Verify signature or identity per contract.
- Map external references to authoritative local resources/tenants.
- Do not retain raw sensitive payloads in long-term logs just for debugging.
- Define minimum evidence required for replay prevention and auditing.
- Never mass-assign every provider field into internal databases.

**A validly signed webhook** proves certain provenance/integrity properties, not permission to store everything the partner sends.

## 22. Data Minimization When Building AI/ML or Search

An AI feature summarizing tickets can be useful, yet easily risks feeding full customer profiles, payment histories, or other people's conversations into prompts or datasets.

### Setting Boundaries

1. Define the **required output**: summarize ticket T, not summarize the entire account.
2. Retrieve only passages belonging to authorized tickets.
3. Strip or mask fields unnecessary for the task, such as tokens, private keys, and detailed payment data.
4. Limit passage count, length, time window, and document sources.
5. Enforce authorization on each chunk before inserting it into retrieval context.
6. Never send other tenants' documents or RESTRICTED fields to external models/connectors without explicit authorization.
7. Review provider/model platform retention and logging under actual agreements.
8. Do not log full prompts/completions by default.
9. For embeddings/vector indexes, inspect metadata, namespaces, query permissions, and inference risks from outputs.
10. Run cross-tenant retrieval and prompt-injection tests to verify data stays within trust boundaries.

### Minimize Retrieval Context

```text
Question:
  "Summarize progress on ticket T1"

Authorized data:
  Ticket T1, permitted comments, current status

Not automatically authorized:
  Other tickets, full customer email,
  payment tokens, unauthorized admin notes,
  other tenants' data
```

**RAG does not exempt authorization.** Inserting data into a vector index does not make it public.

### Training Datasets and Test Fixtures

When data is needed for testing or training, prefer **synthetic/representative data** where feasible, or datasets reduced in sensitivity for the specific purpose. Never copy full production dumps onto laptops, test environments, or CI and merely rename the file.

## 23. File Uploads, Exports, and Object Storage

A CSV download API can expose excessive columns simply by running `SELECT *`. Exported files can also linger in buckets without retention policies.

### Allowlist Exports

```ts
const EXPORT_COLUMNS = {
  tracking: ["orderId", "shippingStatus", "estimatedDeliveryAt"],
  finance_summary: ["orderId", "currency", "amountMinor", "paidAt"]
} as const;

async function requestExport(
  actor: VerifiedActor,
  kind: keyof typeof EXPORT_COLUMNS,
  orderIds: string[]
) {
  const scope = await exportPolicy.authorize({
    actor,
    action: "order.export",
    kind,
    orderIds
  });
  if (!scope) throw new AccessDenied();

  return exportJobs.create({
    actorId: actor.id,
    tenantId: scope.tenantId,
    orderIds: scope.allowedOrderIds,
    columns: EXPORT_COLUMNS[kind],
    expiresAt: scope.expiresAt
  });
}
```

In production, `finance_summary` requires different permissions than `tracking`; never let callers pick arbitrary export types simply because an enum exists. Workers must verify the job at execution time under the chosen authorization model, and DB queries must restrict rows and fields.

### Additional CSV Risks

- **CSV formula injection** when user-controlled fields start with formula prefixes that spreadsheets may execute. Escape/sanitize appropriately for the format and threat model.
- Metadata in filenames or paths can leak emails/tenants.
- Exported files downloaded via signed URLs require scope and TTLs.
- Object storage and CDNs can retain copies after a job ends.
- Returning `403` **after already creating a public file** is still a security incident.

### Keep Only Necessary Upload Data

Do not automatically store full EXIF metadata from images (such as GPS coordinates) if a feature only needs an illustrative photo, unless a clear purpose exists. When processing files, strip unneeded metadata, enforce MIME/size limits, scan for malware as required, and protect temporary files. **Never assume stripping metadata alone protects sensitive content visible inside the image itself**.

## 24. Data Lifecycle: From Creation to Deletion

Minimization must be designed across the **entire lifecycle**, not stop at the API response.

```mermaid
flowchart LR
    COL[Collect for valid purpose] --> VAL[Validate & classify]
    VAL --> STO[Store scoped + encrypted]
    STO --> USE[Use minimally per action]
    USE --> SH[Share minimally per recipient]
    SH --> RET[Retention review]
    RET -->|Valid basis remains| STO
    RET -->|Purpose ended & no hold| DEL[Delete / de-identify]
    DEL --> VER[Verify + audit lifecycle]
```

Each step carries distinct responsibilities:

| Stage | Minimization Controls |
| --- | --- |
| Collect | Required fields only; truly optional fields remain optional |
| Validate | Never append sensitive fields that do not serve the purpose |
| Store | Limit copies; classify, encrypt, and apply IAM |
| Process | Read only needed rows/fields; authorize per action |
| Share | Consumer-specific contracts; never pass full entities |
| Observe | Allowlist-based logs, traces, and audits |
| Analyze | Aggregate or pseudonymize where appropriate |
| Retain | TTLs/lifecycles driven by purpose and legal needs |
| Delete | Appropriate deletion/anonymization and handling of copies |
| Verify | Prove no data remains outside policy |

**One record may contain fields with different retention periods.** You do not necessarily delete an entire order when shipping-address retention expires if aggregated transaction records still must be retained under valid obligations.

## 25. Retention Policy: Never Keep Indefinitely by Default

Every data retention decision must establish:

- Purpose and owner.
- Data type and sensitivity level.
- Trigger event starting the retention clock (e.g., order completed or ticket closed).
- Retention duration and justification.
- Which copies are governed by the same policy.
- Conditions under which retention may be authoritatively extended.
- Deletion/anonymization method and verification.
- Auditing of retention policy changes.
- Handling of data subject or customer requests under applicable obligations.

### Illustrative Retention Matrix Structure

| Dataset | Trigger | End-of-Lifecycle Action | Owner |
| --- | --- | --- | --- |
| Shipping contact | Delivery/reconciliation complete and obligations ended | Delete raw fields or coarsen granularity | Fulfillment + Privacy |
| Support transcript | Ticket closed and operational/mandatory hold ended | Purge/anonymize per policy | Support |
| Debug application logs | Log write timestamp | Appropriate short TTL | SRE |
| Security audit events | Event timestamp | Retain per audit/security purpose | Security |
| Analytics aggregates | Reporting cycle completed | Remove unneeded identifiers/linkage | Analytics |
| File exports | Job completed or TTL elapsed | Delete object, revoke new access, and clean up | Reporting |
| Backup snapshots | Snapshot cycle | Expire per backup retention policy | Infrastructure |

**There is no universal "correct number of days for all data."** The architecture team's job is to require owners and privacy/legal/compliance stakeholders to define appropriate durations before implementing retention jobs—not to invent 30 days as a universal legal promise.

## 26. SQL Example: Conditional Purge and Legal Hold

Suppose a `support_cases` table stores transcripts and metadata, with `retention_until` and a `legal_hold` flag managed by an authoritative workflow.

```sql
-- PostgreSQL: purge transcript only when expired, ticket is closed,
-- no legal hold applies, and state permits purging.
UPDATE support_cases
SET transcript = NULL,
    transcript_purged_at = NOW()
WHERE status = 'CLOSED'
  AND retention_until < NOW()
  AND legal_hold = FALSE
  AND transcript IS NOT NULL
RETURNING id, tenant_id;
```

This is an example of a **field-level purge**, not a complete retention design. You must also:

- Derive `retention_until` accurately from an authoritative policy.
- Restrict who can place or lift `legal_hold`.
- Control transactions, batch sizes, and load impact.
- Account for indexes, materialized views, search indexes, caches, and copies.
- Never log transcripts in `RETURNING` outputs or job logs.
- Audit counts and outcomes without copying sensitive data.
- Account for replication, WAL, and backups per retention lifecycles.

### Batching to Prevent Resource Exhaustion

```sql
WITH candidates AS (
  SELECT id
  FROM support_cases
  WHERE status = 'CLOSED'
    AND retention_until < NOW()
    AND legal_hold = FALSE
    AND transcript IS NOT NULL
  ORDER BY id
  LIMIT 500
  FOR UPDATE SKIP LOCKED
)
UPDATE support_cases AS sc
SET transcript = NULL,
    transcript_purged_at = NOW()
FROM candidates
WHERE sc.id = candidates.id
RETURNING sc.id;
```

`500` is merely an illustrative batch size; measure workload, isolation, and overlap behavior. Policy must govern cases where a record changes status or hold state between selection and update via appropriate transactions and permissions. For stronger defense, repeat mandatory conditions inside the `UPDATE`.

**Never "quick-purge" with an unconditional delete when a conditional query fails.** Failing securely means never expanding deletion scope due to data or policy errors.

## 27. Deletion Is Not Simply `DELETE` One Row

A value may reside across:

- Primary database, replicas, or materialized views.
- Caches, CDNs, browser storage.
- Queues, outboxes, inboxes, DLQs.
- Search indexes, vector indexes, data warehouses.
- CSV exports, object storage, and temporary files.
- Audit/security logs.
- Backups/snapshots and disaster recovery archives.
- Third-party services that received the data.

### Copy Map for Planned Deletion

```mermaid
flowchart TD
    DB[(Primary DB)] --> CACHE[(Cache/CDN)]
    DB --> SRCH[(Search Index)]
    DB --> WH[(Warehouse)]
    DB --> Q[Queue/Outbox]
    DB --> BK[(Backup)]
    Q --> P[Third-party Processor]
    DB --> EXP[(Export files)]
    DEL[Deletion workflow] --> DB
    DEL --> CACHE
    DEL --> SRCH
    DEL --> WH
    DEL --> EXP
    DEL --> P
    DEL -. Retention/restore controls .-> BK
```

Not every location can be deleted synchronously within one transaction. You need a **stateful deletion workflow with retries, auditing, and verification**, while handling valid retention exceptions.

### Backups and Deletability

- Immutable backups or snapshots may not support deleting a single record.
- Establish backup expiration, key management, access protection, and restore procedures ensuring deleted data does not resurface outside policy.
- If using dedicated keys for cryptographic erasure, verify data can truly no longer be decrypted across copies and govern keys/key copies; never treat deleting a key as an absolute guarantee across all storage layers.
- Legal holds or retention obligations may affect deletion workflows; document exceptions explicitly.
- Never claim "completely deleted" if copies remain unhandled under policy.

Good minimization includes **the ability to explain where data exists and why**, including in backups.

## 28. Minimizing Sensitive Data in Error Handling

An API might trim its response to three fields yet expose the full entity inside an exception:

```ts
// INTENTIONALLY WRONG.
throw new Error("Invalid order: " + JSON.stringify(order));
```

Validation errors, DB timeouts, and provider errors tend to spike during production incidents—precisely when logging verbosity is often temporarily increased. This is when minimization must be most resilient.

### Error Contract

```ts
class DomainError extends Error {
  constructor(
    public readonly code: string,
    public readonly correlationId: string
  ) {
    super(code);
  }
}

throw new DomainError("ORDER_STATUS_INVALID", requestId);
```

Clients receive an **error code and correlation ID**, not internal SQL, secrets, or full customer objects. Internal logs record only permitted information; when deeper sensitive evidence is required, provide a dedicated, authorized, time-bounded investigation path.

### When Information Is Missing

If a field needed to verify identity or execute an action is missing, do not "fetch all customer info from every source just to be sure." Instead:

1. Reject the request or ask for appropriate input.
2. Fetch only the missing field from an authoritative source.
3. Verify permissions and purpose limits.
4. Do not log the entire newly fetched record.

**Failing securely** never means over-collecting data just to avoid rejecting a request.

## 29. Avoiding Leaks via Metrics and Labels

Metrics typically use shared infrastructure and long retention; high-cardinality labels increase load and can expose data.

### Anti-pattern

```text
http_request_total{
  user_email="customer@example.test",
  shipping_address="...",
  payment_reference="..."
} 1
```

These values are both overly sensitive and cause cardinality explosions.

### More Minimal Metric

```text
http_request_total{
  service="order-api",
  operation="get_tracking",
  result="denied",
  tenant_tier="standard"
} 1
```

Include only operationally necessary, reviewed dimensions. Even `tenant_tier` may need scrutiny if groups are very small or data is uniquely sensitive. For per-request investigation, use **restricted-access trace IDs/audits** rather than embedding PII in metric labels.

## 30. Controlling Copies Created by Development and CI/CD

Non-production environments often hold sensitive data copies:

- Database snapshots downloaded to personal laptops.
- Test fixtures generated from real customer records.
- CI artifacts storing request/response pairs as test evidence.
- CSV files shared over internal chat for debugging.
- Analyst notebooks containing raw tables.
- Monitoring attachments containing screenshots/logs with PII.

### Secure Design Practices

- Use synthetic data in tests whenever feasible.
- If real data is strictly necessary, enforce clear purpose, authorization, de-identification, retention, and secure transfer paths.
- Copy only the specific fields/rows needed to reproduce a bug; never dump entire databases.
- Separate credentials and storage between production and test environments.
- Delete artifacts after their defined lifecycle.
- Never treat "internal to the company" as public permission.
- Never put sensitive data into commits/git history, issue trackers, or CI logs.

Once data enters git history or replicated artifacts, "deleting the current file" may not remove prior copies. Minimizing **before creating copies** saves immense remediation effort.

## 31. Designing Purpose-Driven Data Contracts

Do not expose a single multi-purpose `CustomerService.getCustomerFull(id)` to every caller. Replace it with purpose-designed operations:

```ts
interface CustomerDataAccess {
  getDeliveryContact(
    actor: VerifiedActor,
    orderId: string
  ): Promise<DeliveryContact>;

  getSupportSummary(
    actor: VerifiedActor,
    caseId: string
  ): Promise<SupportCustomerSummary>;

  getAnalyticsSummary(
    actor: VerifiedWorkload
  ): Promise<AggregatedCustomerMetrics>;
}
```

Each operation defines:

- Permitted actors and dedicated policy.
- Resource/tenant scope.
- Explicit field projection.
- Intended use and data classification.
- Retention/cache/logging contract.
- Auditing, rate limits, and error behavior.
- Authorized consumers.
- Tests triggered when schema fields are added.

**Not every application needs a separate microservice per operation.** These can be modules or use cases inside a monolith. What matters is that **the normal path restricts data**, rather than forcing every caller to remember to strip fields after receiving a full entity.

## 32. Policy by Data, Not Only by Endpoint

Authorization to invoke an endpoint does not imply authorization to receive every field that endpoint might return.

```text
Actor:
  customer U of tenant A

Action:
  order.track

Resource:
  order O1 belonging to tenant A

Permitted fields:
  orderId, shippingStatus, estimatedDeliveryAt

Not permitted by this action:
  fraudSignals, supportPrivateNotes,
  full shippingAddress, paymentInstrumentReference
```

### A Decision Model

```ts
type AuthorizedProjection = Readonly<{
  tenantId: string;
  orderId: string;
  fields: ReadonlySet<
    "orderId" | "shippingStatus" | "estimatedDeliveryAt"
  >;
  policyVersion: string;
}>;

async function authorizeTracking(
  actor: VerifiedActor,
  orderId: string
): Promise<AuthorizedProjection> {
  const order = await orders.findMetadataScoped(actor.tenantId, orderId);
  if (!order) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: actor,
    action: "order.track",
    resource: order
  });

  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }

  return {
    tenantId: order.tenantId,
    orderId: order.id,
    fields: new Set(["orderId", "shippingStatus", "estimatedDeliveryAt"]),
    policyVersion: decision.version
  };
}
```

This is pseudocode, not a security token. TypeScript `Readonly` and the name `AuthorizedProjection` **do not guarantee** that a client-supplied object was policy-verified. Never let external callers construct projections; across service boundaries, use runtime-verifiable evidence or evaluate policy at the target service.

## 33. Preventing Indefinite "Reuse"

Data already inside a system is not automatically cleared for every new feature. An app may collect addresses for shipping, and later want to use detailed addresses for behavioral profiling or model training.

Before reusing data:

1. Define the new purpose and truly required data.
2. Assess legal/policy constraints, privacy rules, and notice/consent if applicable.
3. Ask whether aggregated or lower-granularity data suffices.
4. Restrict who can access it, where it is sent, and retention limits.
5. Assess risks of combining datasets to synthesize new attributes.
6. Obtain owner/security/privacy approval per process.
7. Test that no data leaks beyond the new contract.
8. Plan revocation and deletion when the purpose ends.

**Minimization is never an excuse to omit legally or operationally mandatory data.** It requires clear justification and staying strictly within actual need.

## 34. Data Lineage: Knowing Where Data Goes

You cannot enforce minimization without knowing where a field is collected, where it flows, and which copies exist.

### Simple Lineage Model

```mermaid
flowchart LR
    UI[Checkout Form] --> API[Order API]
    API --> DB[(Orders DB)]
    DB --> SHIP[Shipping Adapter]
    DB --> TRACK[Tracking DTO]
    API --> OUT[(Outbox)]
    OUT --> Q[Event Bus]
    Q --> NOTIF[Notification Worker]
    DB --> ETL[Analytics Transform]
    ETL --> AGG[(Aggregates)]
    DB --> BK[(Backups)]
    TRACK --> USER[Authorized User]
```

For each edge, answer:

| Edge | Maximum Data That Should Cross |
| --- | --- |
| UI → Order API | Order fields required to create order; no unrelated device info |
| API → DB | Mandatory fields and authorization metadata |
| DB → Shipping | Delivery/recipient details per contract |
| DB → Tracking DTO | Status, ETA, order ID |
| API → Outbox | Event ID, resource reference, and required status |
| Queue → Notification | Scope/job reference; authorized recipient fetch |
| DB → Analytics | Aggregates or restricted datasets |
| DB → Backup | Per dedicated recovery and retention policy |

**Lineage is also an incident-response tool:** when a sensitive field leaks via an API, security teams know which copies, events, or caches may have received it.

## 35. Threat Model for Data Minimization

Rather than merely asking "is the data encrypted?", assume an access point is compromised and determine **what unnecessary data is sitting there waiting to be taken**.

| Scenario | Potentially Exposed Assets | Risk-Reducing Design |
| --- | --- | --- |
| BOLA in tracking API | Full customer/order entity | Object authz + tracking-only DTO |
| Notification worker token leaked | Entire order/customer table | Worker reads only job-scoped recipient and template data |
| Log backend downloaded | Bearer tokens, phones, addresses, request bodies | Log allowlist, secret redaction, and retention |
| Event subscriber compromised | Full order payload | Minimal event payload + topic ACL |
| Broad analytics query | Row-level personal data | Aggregation/generalization + IAM |
| Misrouted third-party webhook | Overly broad data and tokens | Fixed destination/contract, TLS, egress controls |
| Cache key missing role | Admin response served to customer | Scope/projection-aware caching, authz |
| Backup exposed | Years of unneeded historical data | Backup retention, encryption, IAM, and deletion plan |
| Dev machine compromised | Production database dump | Synthetic/minimal fixtures; no casual copying |
| Report export wrong tenant | Out-of-scope full CSV | Tenant/field scoping and private outputs |
| Wrong prompt/RAG retrieval | Other tenants' documents | Pre-retrieval authorization, minimal context |
| Policy/retention service fails | Data retained or broadcast indefinitely | Fail-safe actions, state checks, and monitoring |

### Difference Between Threat and Impact

Minimization primarily reduces **impact when another control fails**. It can also prevent direct bugs—such as an API DTO omitting sensitive fields even if a developer forgets to filter the UI. However, never use minimization as an excuse to skip authentication, authorization, TLS, or key management.

## 36. Systematically Choosing Data Granularity

A use case can often be served at multiple levels of precision:

```text
Location:
  Exact GPS coordinates
  → approximate area
  → city
  → province/state
  → simply "stores near you"

Age:
  Full date of birth
  → birth year
  → age bracket
  → meets threshold (yes/no)

Payment:
  Full payment details
  → provider token/reference
  → masked instrument
  → paid/unpaid status

Activity:
  Detailed clickstream
  → feature events
  → per-session summary
  → daily usage counts
```

Coarser granularity is **appropriate only if it still satisfies the purpose**. Real-time navigation may briefly require exact coordinates, yet there is rarely a need to store multi-year coordinate histories.

### Re-Identification Risk from Field Combinations

Fields that appear harmless individually can become highly identifying in combination: precise timestamps, small geographic areas, rare products, job titles, and a stable device ID. Review **groups of fields emitted together**, not just columns in isolation.

## 37. Design Review Process: Data Minimization as a Gate

When building a new feature, include a **data review** in the design review:

### Part A — Purpose

- Who does this feature serve?
- Which decisions or actions depend on the data?
- If a field were removed, would the feature genuinely fail to meet requirements?

### Part B — Data Inventory

- Which fields are collected, retrieved, or computed?
- Are there PII, secrets, payment data, locations, sensitive data, or inferred attributes?
- Can references, aggregates, or coarser granularity be used instead?

### Part C — Boundaries

- Which boundaries does the data cross: browser → API, service → queue, service → vendor, prod → analytics?
- Are any fields crossing merely because a full object is serialized?
- Could a recipient call back into an API to pull unauthorized data?

### Part D — Lifecycle

- Where is each field stored, along with which copies?
- Are retention/TTLs and deletion workflows defined?
- When backups are restored, how is deletion compliance preserved?

### Part E — Enforcement

- Where are API DTO/schema allowlists enforced?
- Are object/field-level authorization and tenant isolation in place?
- Do credentials, logs, caches, and event subscribers follow least privilege?
- Do data/policy errors ever fall back to full responses?

### Part F — Evidence

- Do unit/integration/security tests verify prohibited fields are not exposed?
- Can actual data flows and retention be measured?
- Is an owner assigned for schemas, purposes, and retention?
- Are residual risks documented in an ADR?

## 38. Anti-pattern: "Keep Everything for Easy Debugging"

A team wants to log `req.body`, `res.body`, and full SQL rows because it speeds up troubleshooting. They argue that logs are internal and encrypted at rest.

This approach multiplies **copies**, **viewers**, **retention duration**, and **secret-exposure risks**. Moreover, during a real incident, determining the scope of exposed data becomes much harder.

### Alternatives

- Structured events using error codes and correlation IDs.
- Metrics on status, counts, latency, and dependencies instead of raw content.
- Scoped debug modes with authorization, TTL, purpose, and target request/tenant—**never capturing everything automatically**.
- Reproduction using synthetic fixtures.
- When sensitive evidence is strictly necessary, use a **dedicated investigation process** with approval, auditing, encryption, and short retention.

Never create a `debugDumpAllCustomerData=true` flag controllable from user request bodies.

## 39. When Data Minimization Conflicts with Audit, Fraud, and Compliance

This requires balanced engineering judgment. Some data must be retained to:

- Prove a transaction occurred.
- Detect fraud or abuse.
- Protect life/safety or critical resources depending on the product.
- Satisfy applicable regulations or retention obligations.
- Investigate security incidents.
- Recover data after disasters.

**Never delete mandatory data** merely to hit a "minimal bytes" KPI. Instead:

1. Document the **purpose and basis** for special retention.
2. Keep **only the fields required for that purpose**, not full entities by default.
3. Isolate storage, roles, policies, and retention windows where feasible.
4. Restrict internal users allowed to read and export.
5. Never repurpose sensitive audit data to feed marketing or unrelated analytics features.
6. Maintain processes for legal holds and periodic reviews.
7. Clearly record when retention exceptions expire.

For example, a fraud engine may require a broader signal set than a tracking API, yet that **never justifies** exposing fraud logs inside tracking responses or email notifications.

## 40. Measuring Minimization: Don't Use Storage Size Alone

Reducing total gigabytes stored does not reduce risk if every consumer still receives phone numbers and emails. Measure by **purpose and boundary**:

| Metric / Check | Meaning |
| --- | --- |
| PII fields per API response | Are responses over-serializing? |
| Sensitive fields per event type | Is the event bus broadcasting excess data? |
| Consumers allowed to read raw profiles | Blast radius if one consumer is compromised |
| Rate of logs containing secrets/PII in tests | Quality of redaction and allowlists |
| Datasets lacking owner/purpose | Data design debt |
| Datasets lacking retention rules | Indefinite retention risk |
| Expired exports still existing | Lifecycle cleanup effectiveness |
| Deletion workflow completion time | Retention enforcement capability |
| Service credentials with full-DB read access | Overly broad data permissions |
| Unused fields in schemas/responses | Candidates for removal |
| Production copies in dev/test | Unnecessary attack surface |
| Cross-tenant/field exposure negative tests | Evidence of real flow protection |

Interpret metrics in context. **Never optimize field counts by breaking incident investigation or stripping data needed for correct authorization checks.**

## 41. Unit Test: Responses Do Not Auto-Expand on Schema Changes

A critical test: if a new field is added to the internal entity, the tracking API **must not automatically return it**.

```ts
it("tracking DTO does not leak internal fields", () => {
  const entity = {
    id: "O1",
    tenantId: "tenant_A",
    shippingStatus: "IN_TRANSIT" as const,
    estimatedDeliveryAt: "2026-12-05",
    updatedAt: "2026-12-03",
    recipientEmail: "customer@example.test",
    shippingAddress: "Private address",
    paymentInstrumentReference: "payment-secret-ref",
    fraudSignals: { internalScore: 42 },
    supportPrivateNotes: "internal-only",
    newlyAddedSensitiveField: "must-not-leak"
  };

  const dto = toTrackingDto(entity);
  expect(dto).toEqual({
    orderId: "O1",
    status: "IN_TRANSIT",
    eta: "2026-12-05"
  });
  expect(JSON.stringify(dto)).not.toContain("payment-secret-ref");
  expect(JSON.stringify(dto)).not.toContain("internal-only");
});
```

This is test pseudocode, since `toTrackingDto` earlier accepted a `Pick` type and real implementations may require a corresponding adapter. What must be verified is **positive projection** and ensuring new fields never leak via serialization.

### Do Not Rely Only on Field Denylists

```ts
// BAD: newly added sensitive fields will be returned if the denylist isn't updated.
delete response.password;
delete response.secret;
return response;
```

Allowlist DTOs are safer against **schema evolution** because unknown fields **never appear automatically**.

## 42. Testing Data Boundaries Across Multiple Layers

### Integration Test Matrix

| Scenario | Outcome to Prove |
| --- | --- |
| Authorized customer views tracking O1 | Only tracking fields, right tenant |
| Customer swaps order ID to tenant B | No tenant B data returned, including metadata |
| API entity adds `fraudSignalsV2` | New field does not appear automatically |
| GraphQL query requests `recipientPhone` with tracking access only | Blocked/hidden per field policy |
| New role lacks projection | Full entity is not returned |
| Notification worker receives event | Event carries no raw customer profile |
| Worker privileges revoked | Cannot fetch out-of-scope fields |
| Cache holds admin response | Customer does not receive admin projection |
| Logger hits validation error | Does not print full request, token, or PII |
| Error tracker receives exception | Contains code/trace ID, no customer dump |
| Trace exporter runs | Does not send Authorization header or raw payload |
| Analytics ETL executes | Only approved fields/datasets processed |
| Out-of-scope dashboard user | Cannot query/export raw PII |
| Partner API receives call | Only contractual data for the right account |
| Outbound webhook retries | Does not replicate out-of-scope data |
| CSV export | Only granted columns; file not public |
| Signed URL expires | No access granted per contract |
| Retention job reaches due date | Purges right dataset/fields; preserves held records |
| Backup restore | Purge handling for deleted records is enforced |
| Test/dev data refresh | No unauthorized full production dump created |
| Policy timeout | Never falls back to full entity |
| Audit service error | Follows policy; never sends raw payload to "make up for logs" |
| New subscriber added | Does not receive read access to sensitive events by default |

### Important Side-Effect Testing

An API returning three fields while simultaneously publishing the full entity to the event bus **fails**. Tests must observe:

- HTTP responses.
- Database queries/projections.
- Queue/outbox payloads.
- Log and trace sinks.
- Cache keys/values.
- Storage exports/files.
- Outbound partner communications.
- Retention/deletion states.

Do not snapshot only the UI HTML/JSON.

## 43. Gherkin — Testing Minimal Data

```gherkin
Scenario: Tracking API returns only necessary data
  Given user A is authenticated and authorized to view order O1 of tenant A
  And O1 has payment reference, shipping address, and support notes
  When A calls GET tracking for O1
  Then the response contains only fields defined in the tracking DTO
  And does not contain payment reference, shipping address, or support notes

Scenario: Without permission, not even minimal data is leaked
  Given user A belongs to tenant A
  And order O2 belongs to tenant B
  When A requests tracking for O2
  Then the system denies or hides the resource per policy
  And returns no status, ETA, or metadata for O2

Scenario: New entity field does not automatically appear
  Given OrderEntity adds field internalFraudNote
  And the tracking DTO does not include that field
  When the tracking API responds to an authorized user
  Then internalFraudNote is absent from the response
  And no new sensitive field is added to secondary events

Scenario: Error logs do not copy customer information
  Given a request with token and PII triggers a validation error
  When the system records the error event
  Then the log contains only the error code and permitted correlation/operation metadata
  And does not contain the bearer token or raw customer payload

Scenario: Notification event does not carry full entity
  Given order O1 status is validly updated
  When OrderStatusChanged is published
  Then the payload contains only event contract fields
  And consumers do not automatically receive payment details or support notes

Scenario: Retention policy respects legal hold
  Given ticket T1 has passed retention and has no hold
  And ticket T2 has a valid legal hold
  When the retention job runs
  Then T1's transcript is purged per policy
  And T2's transcript is not deleted in violation of obligations
  And the job audit does not contain the full transcript

Scenario: Purpose-based export omits unauthorized columns
  Given user A has tracking export permission but not finance export
  When A requests a CSV with tracking and paymentInstrumentReference
  Then the export omits paymentInstrumentReference
  And no out-of-scope file or URL is created

Scenario: Partner receives only authorized data
  Given payment operation OP1 is authorized
  When the service calls the payment provider
  Then the payload contains only fields required by the provider contract
  And omits unnecessary support notes or shipping addresses

Scenario: Deleted data does not resurface from cache
  Given resource R was purged per lifecycle policy
  When cache/index/warehouse refreshes complete per workflow
  Then copies within the deletion workflow scope no longer serve R
  And restore procedures do not republish R outside policy
```

These scenarios state **design goals**, not claims that every copy can be deleted synchronously in real time. Acceptance criteria must be quantified against retention policies and infrastructure capabilities.

## 44. Sample ADR: Data Minimization for Order Tracking

```text
Title:
  Minimize data on order-tracking and notification paths.

Context:
  Order API currently returns full OrderEntity for tracking.
  Events and error logs also carry full customer details.
  Multiple internal services can read these copies.

Purpose:
  Show order status and ETA to authorized customers.
  Notify the right recipient when status changes.

Security invariants:
  - No cross-tenant disclosure, even for minimal fields.
  - Tracking path returns only approved tracking projection.
  - Notification event does not contain full customer profile.
  - Logs/traces never record tokens or full order payload.
  - Data copies have owners and lifecycle rules.
  - Missing policy/attributes never cause full-entity fallback.

Decision:
  - Explicit tracking DTO and positive field allowlist.
  - Source SQL reads only approved columns + tenant scope.
  - Object-level authorization on order tracking action.
  - Event payload includes eventId, tenantRef, orderRef,
    status and timestamp; no raw customer profile.
  - Notification worker fetches minimal recipient info
    through scoped capability/use case.
  - Logs/traces use structured allowlist and redaction.
  - Analytics receives approved aggregates, not raw entities.
  - Export files use field policy and private output TTL.
  - Retention/deletion cover primary, logs, event/DLQ,
    cache, analytics, export and backup lifecycle.
  - IAM/DB roles limit access per workload.

Alternatives:
  A. Return and publish full entity, hide fields in UI.
  B. Encrypt all payloads but keep full data everywhere.
  C. Minimize at source and each trust boundary.

Chosen:
  C. A/B leave too many copies and receivers with excess data.

Tradeoffs:
  Additional DTOs, data contracts, per-purpose queries,
  schema reviews, lifecycle workflows and tests.
  Less accidental leakage and narrower incident blast radius.

Acceptance:
  New sensitive OrderEntity fields never reach tracking/event.
  Wrong tenant is denied, not partially disclosed.
  Errors do not log PII/tokens.
  Analytics only sees approved dataset.
  Retention purge and restore controls have test evidence.
  Valid tracking/notification continues working.
```

A complete ADR should document **owners, basis for retention periods, actual recipients, sensitive data types, valid exceptions, and residual risks**. Do not use this ADR snippet in place of your organization's own policy.

## 45. Roadmap for Refactoring Over-Collecting/Over-Sharing Systems

### Step 1 — Inventory by Data and Purpose

Catalog schemas, API requests/responses, event types, logs, warehouses, caches, exports, third-party integrations, backups, and test fixtures. For each field, identify active consumers and use cases.

### Step 2 — Map Data Lineage

Trace where fields flow from source, through which identities/tenants, and into how many copies. Mark browser, service, queue, partner, and environment boundaries.

### Step 3 — Assess Sensitivity and Necessity

Group fields by secret, PII, transactional, internal, public, or combinatorially sensitive. Separate **mandatory**, **conditional**, and **unnecessary** fields per purpose.

### Step 4 — Design Operation-Specific Contracts

Create allowlist-based request DTOs, response DTOs, event schemas, log schemas, and provider payloads; never expose raw entities. Choose the coarsest sufficient granularity.

### Step 5 — Enforce at the Source

Constrain row/field queries, enforce object/tenant/role checks, DB IAM, and worker scopes. Avoid "fetch all then filter client-side." Never rely on the UI to hide data.

### Step 6 — Reduce Secondary Copies

Clean up logs/traces, queues/DLQs, caches, analytics/BI, dashboards, CSV exports, test datasets, and temporary files. Revoke subscribers/credentials reading beyond their duties.

### Step 7 — Add Retention and Deletion

Attach owners, TTLs, triggers, and exceptions to each dataset. Design purge workflows, manage backup restores, and audit deletions without retaining raw data.

### Step 8 — Build Negative Tests and Fault Injection

Add fake sensitive fields to entities, send cross-tenant requests, simulate policy timeouts, job replays, cache hits, and exception paths; verify **no excess copies or side effects occur**.

### Step 9 — Monitored Rollout

Trimming response fields can impact legacy clients; use versioning and migration contracts. Never reopen full entities to dodge client breakage without review. Monitor data exposure and retention jobs.

### Step 10 — Periodic Review

Whenever adding fields, services, SDKs, vendors, dashboards, or AI features, update the purpose map and lineage. Assign owners to evaluate and retire unused fields rather than keeping them forever.

## 46. Misconceptions to Avoid

**"Data minimization means as few bytes as possible."** False: data must remain sufficient for its purpose and security invariants, without excess.

**"With strong encryption, keeping all data is fine."** Encryption does not make unnecessary data necessary, nor eliminate decryption or sharing risks.

**"Once the endpoint is authorized, returning the full entity is fine."** An actor authorized to call an operation is not automatically authorized for every field.

**"If the UI hides it, the data isn't exposed."** Network responses, browser caches, and developer tools still hold the fields.

**"Just `DELETE password` before returning JSON."** Denylists miss newly added sensitive fields; positive DTOs/projections prevent schema drift.

**"Sending an ID instead of the full object is always safe."** If consumers hold credentials to fetch everything, data scope remains too wide.

**"Hashing email is anonymization."** Deterministic hashes can be brute-forced or linked; assess re-identification risk.

**"Pseudonymized data carries no privacy risk."** Mappings, behavioral patterns, and auxiliary data can re-identify individuals.

**"Logs are internal, so minimization isn't needed."** Logs are routinely replicated and readable by many roles.

**"The data warehouse needs all raw data for future analysis."** Every dataset still needs a purpose, field limits, and retention rules.

**"We have a contract with the partner, so sending extra fields is harmless."** Purpose, data contracts, and processing scope must still be bounded.

**"Deleting the primary row deletes data across the entire system."** Caches, queues, warehouses, exports, and backups may retain copies.

**"Backup retention is unrelated to data minimization."** Snapshots retain copies and carry restore privileges; they belong in lifecycle reviews.

**"A fixed 30-day retention fits every dataset."** Needs, risks, and obligations differ; durations must be justified.

**"If a field is missing, fetch the full record to avoid errors."** That fallback widens data scope; retrieve only the required field from an authorized source or reject.

**"Synthetic data is always 100% safe."** If generated from production samples, it can retain sensitive structure or values; verify sources and generation methods.

**"Minimization replaces access control."** Even minimal data can be exposed to the wrong party; authz, IAM, and defense in depth remain essential.

## 47. Case Exercises

### Scenario A — Tracking API Returns Full Customer Profile

A tracking API returns JSON containing status, address, email, payment reference, and support notes. The frontend displays only status and ETA.

*Task:* Build a purpose-to-field matrix; design new DTO/SQL; define object-level authorization and a test ensuring new fields do not auto-expose.

### Scenario B — Error Logs Contain Bearer Tokens

On provider timeout, the app writes request headers, response body, and full customer entity to centralized logs.

*Task:* Design a minimal log schema, secret redaction, retention, read permissions, and exception-path tests.

### Scenario C — Event Bus Carries Full `OrderEntity`

Analytics and notifications both subscribe to `OrderStatusChanged`, whose event carries 40 fields.

*Task:* Split events by contract, determine which fields each consumer needs and authorized supplementary fetches; address replay/DLQ and migration costs.

### Scenario D — Analytics Demands Full Date of Birth

A dashboard only needs order share by age bracket, yet the warehouse copies full dates of birth and emails.

*Task:* Evaluate granularity, compute age brackets at the source, assess small-group and re-identification risks; define appropriate retention.

### Scenario E — Long-Lived Signed URLs for Exports

CSVs should only be downloadable for one day, yet the API issues signed URLs valid for one year and files are never cleaned up.

*Task:* Analyze capability/retention risks, design private object lifecycle, URL TTLs, and expiration testing.

### Scenario F — Ticket Under Legal Hold

Support transcripts have passed retention; a subset of tickets is held for a valid investigation.

*Task:* Design hold policy/ownership, batch purging, outcome auditing, and safeguards against accidental deletion or forgotten hold flags keeping data forever.

### Scenario G — Third-Party Marketing Connector

A marketing service wants full shipping addresses and purchase histories to send "order in transit" alerts.

*Task:* Review purpose, payload limits, destination, retention, and recipient permissions; propose sending only the needed status/recipient reference.

### Scenario H — Pseudonymized User ID

Analytics uses `SHA256(email)` as an "anonymous" ID across all dashboards.

*Task:* Explain dictionary/linkage risks, evaluate HMAC/tokenization where appropriate, secret management, rotation, retention, and re-identification limits.

### Scenario I — Risk Score Added to Schema

Fraud adds `riskScore` to `OrderEntity`. The controller currently returns `res.json(entity)`.

*Task:* Design schema-drift tests, positive DTOs, and field-level authorization; ensure REST, GraphQL, caches, and events do not auto-expose the new field.

### Scenario J — Production Dump to Staging

A developer needs to reproduce a bug on one order and plans to export the entire production database to staging.

*Task:* Select minimal samples/fields or synthetic fixtures, define permissions, lifetimes, storage, and proof no secrets are stored.

### Scenario K — Backup Restore Resurrects Deleted Data

A user's deletion request was processed per policy; after a backup restore, old data reappears.

*Task:* Design a deletion ledger/restore reconciliation, backup retention, access limits, and accurate deletion-status reporting.

### Scenario L — Retrieval for an AI Support Assistant

A support assistant is permitted to view ticket T1, yet the search index returns passages from other accounts and the customer's full transaction history.

*Task:* Define authorized retrieval scope, field/context minimization, tenant isolation, retention, and cross-access prevention tests.

## 48. Pre-Deployment Data Minimization Review Checklist

1. Does every collected piece of data have a **defined purpose** and owner?
2. Are any fields kept "for potential future use" without a concrete use case?
3. Can fields be dropped, precision coarsened, or replaced by booleans/tokens/references/aggregates?
4. Do clients send unneeded data to the backend simply because forms/SDKs have it?
5. Do API request schemas enforce positive allowlists and prevent mass assignment?
6. Do API responses use explicit DTOs/projections rather than serializing raw ORM/entities?
7. If a sensitive field is added to a model, will it automatically surface in APIs?
8. Do DB queries restrict **rows and columns**, avoiding unnecessary `SELECT *`?
9. Does tenant scope come from a trusted verified source rather than self-asserted headers?
10. Does object/field-level authorization control who can read specific data?
11. Do GraphQL/REST includes prevent clients from expanding into unauthorized fields?
12. Do caches distinguish tenant, resource, role/projection, and enforce TTL/invalidation?
13. Do queue/event payloads contain only fields needed by subscribers rather than full entities?
14. Are consumers restricted from fetching out-of-scope source data?
15. Do DLQs, retries, and job records enforce retention, view permissions, and payload minimization?
16. Do logs, traces, exceptions, crash dumps, and metrics avoid raw bodies, secrets, and unnecessary PII?
17. Are redaction tests in place for nested objects, validation errors, and provider timeouts?
18. Do analytics/warehouses restrict datasets/aggregates by purpose and control re-identification?
19. Are pseudonymization/masking accurately scoped and never mistaken for anonymization?
20. Do external providers/webhooks receive only contractual fields at trusted destinations?
21. Do AI/ML/search retrievals enforce tenant, field, passage, and record permissions?
22. Do data exports enforce column allowlists, tenant scoping, private outputs, and appropriate TTLs?
23. Do test/dev/CI datasets avoid unauthorized full production copies?
24. Does data lineage cover databases, caches, logs, queues, warehouses, exports, partners, and backups?
25. Does every dataset have a retention trigger, justified duration, and accountable owner?
26. Does deletion/purging cover copies within policy scope, not just primary rows?
27. Do backup restores include controls to prevent republishing purged data outside policy?
28. Do legal holds/retention exceptions require authorization, rationale, TTL/review, and audit?
29. Do IAM/DB/KMS roles limit who can read or decrypt original data?
30. On policy or data-source failure, are full-entity fallbacks and full-payload logging prevented?
31. Do negative tests verify responses, DB queries, logs, caches, events, storage, and providers together?
32. Can you measure field counts, recipient counts, expired copies, and deletion completeness?
33. Does the ADR document purpose, minimal data, tradeoffs, retention, owners, and residual risks?
34. Does adding a new feature, SDK, or consumer trigger a mandatory data minimization review?

## Key Takeaways

- **Data minimization** constrains data across **purpose, records, fields, granularity, recipients, copy count, and lifetime**.
- **Not collecting/storing/sharing unneeded data** shrinks the attack surface at the architectural level; encryption and access controls do not replace this principle.
- **Send only minimal DTOs/projections**, filtered at the source; never return raw entities expecting the UI to hide fields.
- **Every trust boundary is a data review checkpoint:** APIs, queues, workers, logs, analytics, AI, providers, exports, and backups.
- **Minimization pairs with authorization:** returning minimal fields for the wrong tenant is still a data breach.
- **Masking, hashing, pseudonymization, and anonymization are distinct concepts.** Never treat dropping names or hashing emails as a guarantee of anonymity.
- **Retention/deletion require owners, policies, and copy verification**; backups, caches, DLQs, and restores do not vanish automatically when primary rows are deleted.
- **Fail safely on error:** never fetch, return, or log full data "just to be safe"; never escalate to admin privileges or widen scope just because a dependency is down.
- **Test actual data scope**, not just HTTP status codes and UI: what entered logs, events, caches, providers, and files?

When reviewing a design, ask: **"If a service, cache, log sink, or third party is compromised tomorrow, what data would they find that the feature never actually needed?"** A strong answer is not merely "TLS/encryption is enabled," but **a clear purpose–data–recipient–lifecycle map, tightly scoped contracts, and concrete test evidence**.
