# Minimizing Shared Data Between Components: Need-to-Know Exchange Design

Imagine an e-commerce system with `OrderService`, `PaymentService`, `ShippingService`, and `NotificationService`. To send a delivery notification, the development team passes **the entire Order object** to `NotificationService`: name, address, phone number, order value, payment method, transaction history, risk score, support notes, and many other internal fields. Notification only needs **the order ID, notification channel, locale, and releasable delivery status**; most of the remaining information increases the impact if notification logs leak, the queue is read without authorization, or the service is compromised.

**Minimized sharing** is the principle of **exchanging only the data, state, and privileges genuinely needed between components**, at the appropriate time and scope for the purpose. It reduces the number of places where copies of information must be protected, reduces leakage channels across trust boundaries, limits blast radius when a component is compromised, and clarifies data contracts between teams. The principle does not mean "prevent services from communicating"; it requires that **every sharing flow have a defined justification, scope, policy, and lifecycle**.

Within the **Minimized sharing** chapter of the **Secure Design Principles** module, the lesson **"Minimizing Shared Data Between Components"** connects this principle with **least privilege, secure defaults, defense in depth, fail secure, attack surface reduction, and trust boundary management**. The focus is on evaluating **architectural decisions before implementation**: *which component genuinely needs which fields, for how long, with what permissions, and where can the data flow next?*

**Learning objectives:** after this lesson, learners will be able to map data flows; identify fields that do not need to be shared; design minimal API/event/queue contracts; distinguish data sharing from operation authorization; control caches, logs, backups, search, analytics, and AI; handle failures and schema changes; measure sharing reduction effectiveness; design tests; and document trade-offs in an ADR.

## 1. What Does "Shared Data" Include?

Full customer records are not the only form of shared data. A component can receive information in many ways:

| Type of sharing | Examples | Risks |
| --- | --- | --- |
| **Direct content** | Name, address, contract, images, account number | Sensitive data leakage, misuse |
| **Copy of internal model** | ORM entity with dozens of fields | Implicit privilege, coupling, unintended data expansion |
| **Metadata** | Resource ID, processing status, classification, IP address, timestamp | Activity or identity inference, cross-system linkage |
| **Identity and authorization context** | JWT, roles, `tenantId`, scopes, claims | Forwarding overly broad credentials, tenant mix-ups |
| **Operational telemetry** | Logs, traces, exceptions, debug snapshots | Private data appearing in shared observability stores |
| **Derived data** | Search indexes, embeddings, aggregates, caches, exports | Re-identification, data retrieval outside main API paths |
| **References / capabilities** | Signed URLs, object keys, bearer tokens, job IDs | Knowing a reference may unlock access or reveal metadata |
| **Shared state** | Redis entries, sessions, temp files, shared memory | Context bleed, stale data, cross-request state |

For example, replacing a payload containing customer details with a **signed URL** does not always reduce risk if the URL is a *bearer capability* allowing anyone holding it to download the entire document. Conversely, replacing a large object with an **opaque ID** paired with an authorization-enforcing endpoint can reduce duplicated data, while introducing a runtime dependency that must be controlled.

### Distinguishing Three Easily Confused Concepts

1. **Data minimization:** sending/storing less sensitive information, aligned with the defined purpose.
2. **Least privilege:** the component can read/write/decrypt **only the needed resources and actions**; a small payload does not help if the credential still has rights to read the entire DB.
3. **Isolation / least common mechanism:** limiting shared state/infrastructure prone to cross-impact; a shared queue or DB can still be designed with scoping and quotas.

These three complement each other. A `NotificationService` that receives only `orderId` while retaining a DB role able to read every tenant's payment records is **payload-minimal but privilege-overbroad**.

## 2. Why Does "Sharing Less" Aid Secure Design?

### 2.1. Reducing Blast Radius

If `NotificationService` stores only delivery send state and the recipient address needed for its task, an incident in that service typically exposes a smaller data scope than if it stored full order histories and payment records. **Concrete impact still depends on runtime permissions, log access, caches, and downstream services it can call.**

### 2.2. Reducing the Number of Copies to Protect

Each copy may require encryption, access control, auditing, retention, backup, deletion, and data-access handling. A copy in a data warehouse or log may outlive the original record. Reducing unnecessary copies reduces the control paths that must be maintained.

### 2.3. Reducing Semantic Confusion and Implicit Authority

When an API sends `user.isAdmin` or `payment.approved` to another service, the receiving component might mistake **a data field** for **an authoritative decision**. Sharing narrow, purpose-bound contracts helps separate display information from actual operation authority.

### 2.4. Reducing Inter-Component Coupling

If a consumer depends on an internal `CustomerEntity`, adding a column can inadvertently widen the payload and cause multiple systems to misinterpret fields. Use-case-specific DTOs/events with dedicated schemas make changes **intentional** and easier to review for security impact.

### 2.5. Reducing Parser, Export, and Integration Attack Surface

Fewer formats, dynamic fields, arbitrary URLs, and attachments mean less code to parse/validate and fewer sensitive processing paths. Still, that does not replace schema validation, authentication, authorization, or safe parser controls.

**Limitation:** a short response can still be a severe leak if it contains a secret. A 100-byte payload is enough for a full-privilege token; small byte size does not mean low sensitivity. Evaluate **content, purpose, and authority**, not just size.

## 3. Defining Data Boundaries and Owners

Before removing a field from an API, answer **who truly owns the data** and **which parties have a legitimate need**.

Example assignment:

| Component | Source data / primary responsibility | Data it needs from others | Data it should not receive by default |
| --- | --- | --- | --- |
| `IdentityService` | Principals, login, sessions, and authentication | Signals from risk engine when verification is needed | Full shopping carts, payment history |
| `OrderService` | Orders, line items, business status | Tokenized customer reference, payment outcome | Bank credentials, raw card data, full support profiles |
| `PaymentService` | Payment intents, reconciliation, transaction state | Verified order ID, amount/currency, and merchant context | Delivery notes, internal HR records |
| `ShippingService` | Shipping, delivery labels, tracking | Required shipping address/contact and item constraints | Payment tokens, unused internal risk scores |
| `NotificationService` | Channels/templates and delivery status | Appropriate recipient, locale, minimal event/template variables | Entire Order/Customer ORM objects |
| `AnalyticsService` | Metrics for approved analytical purposes | Bounded events or aggregated data | Tokens, private addresses, unnecessary raw content |

Being a **data owner** does not mean one team has unilateral authority to permit any usage. Information sharing must be evaluated against **tenant, role, business/contractual rules, purpose, duration, and classification**. For personal or legally regulated data, real organizational and legal requirements may add constraints; this lesson is not a substitute for legal counsel.

### Asking "Need to Know?" per Task

- To **send a delivery notice**, you need the recipient + approved template variables; you do not need payment cards or investigation notes.
- To **print a shipping label**, you need the address and phone number during fulfillment; you do not need to keep them indefinitely in every observability system.
- To **confirm a successful transaction**, you need a verified outcome from the payment provider; you do not need to forward the entire provider authentication payload to orders.
- To **analyze late delivery rates**, you can use delivery times, statuses, and segments; by default you do not need full names or street addresses.

If you cannot identify **the exact action a field supports**, that field is a candidate for removal or replacement with a lower-sensitivity signal.

## 4. Security Invariants of Minimized Sharing

For review and testing, write requirements as statements that **must continue to hold** in both success and failure flows:

> **MS-01 — Purpose-bound payload:** Each component receives only fields approved for a specific task and recipient; sensitive field changes require contract review.

> **MS-02 — No out-of-scope secrets:** Do not send private keys, full-privilege access tokens, DB credentials, session cookies, or raw payment data to components that do not need them.

> **MS-03 — Data scoping:** Every shared field must belong to the backend-verified tenant/resource/user/purpose, not solely to labels asserted by the caller.

> **MS-04 — Least privilege at execution:** Even with minimal payloads, runtime roles must not arbitrarily read/write data outside the task scope restricted by the threat model.

> **MS-05 — No spread via secondary systems:** Logs, traces, errors, caches, queues, DLQs, search, analytics, and backups must not become uncontrolled broad-access copies.

> **MS-06 — Derived data is not automatically non-sensitive:** Transforms, hashes, tokenization, embeddings, or aggregates must be re-evaluated for disclosure risk and recipient scope.

> **MS-07 — Reasonable lifetime:** Temporary/processed copies have appropriate retention, cleanup, and revocation/access controls; do not retain indefinitely "just in case."

> **MS-08 — Fail secure on check errors:** Missing identity, policy, owner, field classification, or contract schema must never lead to "returning the full object" or using global data.

> **MS-09 — Do not turn data into authority:** `isAdmin`, `approved`, `tenantId`, or tokens passed in events must not be treated as authority without a verified source and context.

> **MS-10 — Traceability without exposing content:** Access/sharing can be investigated using appropriate metadata and audits without logging unnecessary sensitive content.

**You cannot measure invariants by "20% smaller payload" alone.** Ensuring MS-03 requires actor/tenant/object tests; MS-04 requires inspecting IAM/DB grants; MS-05 requires auditing sinks and DLQs; MS-07 requires observing actual data lifecycles.

## 5. Drawing a Data Flow Diagram to Find Over-Sharing

Model a `POST /orders/{id}/ship` request:

```mermaid
flowchart TD
    CLIENT["Client / untrusted tenant context"] --> G["API gateway / identity"]
    G --> O["OrderService / verify owner/action"]
    O -->|"Order ID + shipping request"| S["ShippingService"]
    O -->|"Payment intent ID + amount"| P["PaymentService"]
    S -->|"Delivery event: ID, status, template scope"| Q["Message broker"]
    Q --> N["NotificationService"]
    N --> R[("Recipient directory / scoped lookup")]
    N --> E["Email/SMS provider"]
    S --> LOG[("Observability: minimal metadata")]
    P --> LOG
    O --> DB[("Order DB/private data")]
```

### 5.1. Boundaries to Mark

1. **Client → API:** client selects an order but cannot self-assert `ship` permission, tenant, or arbitrary recipient.
2. **Order → Shipping:** Shipping gets only what is truly needed to deliver; separate payment and private risk data do not tag along.
3. **Order → Payment:** Payment receives the intent and reconciliation facts; it does not arbitrarily receive the Customer ORM entity.
4. **Shipping → Broker → Notification:** an event is not an implicit license to read everyone's profile/address; producer/consumer permissions are scoped.
5. **Notification → External provider:** introduces a new recipient, data category, and sharing basis; never dump raw internal events into email/SMS.
6. **Any service → Logs/Metrics:** logging is a **real data sink** with its own read access/retention, not "incidental code."

### 5.2. Completing a Data Flow Inventory

| Flow ID | Producer → consumer | Purpose | Allowed fields | Frequency & retention | Controls |
| --- | --- | --- | --- | --- | --- |
| DF-01 | Order → Payment | Confirm payment | `paymentIntentId`, `orderId`, `amount`, `currency` | Per transaction; required state only | mTLS/workload identity, authz, reconciliation |
| DF-02 | Order → Shipping | Create shipment | Order ref, verified shipping address, constraints | On label creation; shipping retention | Scoped IAM/API, encryption, field allowlist |
| DF-03 | Shipping → Notification | Delivery update | Shipment ref, status, template event | Per status change; short TTL | Broker ACL, scoped recipient lookup |
| DF-04 | Service → Observability | Debug/audit | Event type, request ID, status, pseudonymous ID if needed | Governed retention | Redaction, view permissions, cardinality limits |
| DF-05 | Payment → Order | Payment outcome | Order ID, normalized outcome, external reference | Order lifecycle | Verify signed/authorized source, idempotency |

**Mandatory questions in the inventory:** Does any component **receive data simply because the current API conveniently sends the whole object**? Does anyone use that field? Where is it copied next? If the field is removed, which workflow or investigation capability actually breaks?

## 6. Designing "Purpose-Specific Projection" Interfaces Instead of Sharing Whole Entities

This is the most fundamental way to reduce inter-component data: **contracts tailored to the consumer's need**.

### 6.1. Anti-Pattern: Returning Whole ORM Models

```ts
// Do not push entire internal entities across the network.
async function getCustomerForNotification(customerId: string) {
  return db.customers.findById(customerId); // may contain PII, riskScore, notes...
}
```

A serializer or ORM may automatically include new fields in future releases. If the API returns the full model, `NotificationService` or logging middleware can inadvertently receive unreviewed data.

### 6.2. Allowing Exact Fields for a Single Use Case

```ts
type NotificationRecipient = Readonly<{
  recipientId: string;
  channel: "email" | "sms";
  deliveryAddress: string; // email or phone number per channel
  locale: string;
}>;

// Pseudocode. Context must be verified on backend; method checks permission explicitly.
async function getRecipientForShipmentNotice(
  context: VerifiedServiceContext,
  shipmentId: string
): Promise<NotificationRecipient | null> {
  const shipment = await shipments.findScoped(context.tenantId, shipmentId);
  if (!shipment) return null;
  const decision = await policy.evaluate({
    service: context.serviceId,
    tenant: context.tenantId,
    purpose: "shipment.notification",
    action: "recipient.contact.read",
    resource: shipment.recipientId
  });
  if (decision.kind !== "PERMIT") return null;

  const profile = await contacts.findByTenantAndId(
    context.tenantId, shipment.recipientId
  );
  if (!profile) return null;
  return {
    recipientId: profile.id,
    channel: profile.preferredChannel,
    deliveryAddress: approvedAddressForChannel(profile),
    locale: profile.locale
  };
}
```

**What this contract protects:** Notification receives only the attributes needed for a delivery reminder, instead of running `SELECT *` on the customer DB. **What it does not yet prove:** that the service account lacks another API to fetch sensitive data, that the recipient is verified for the exact order, or that the address does not leak into logs; runtime permissions and downstream sinks still require review.

### 6.3. Field Allowlists and Default-Deny on Schema Changes

A `DTO` should be built **by explicitly selecting fields**, not by taking an object and calling `delete password`:

```ts
// Dangerous: if the entity adds a new secret, code can leak it by accident.
const payload = { ...customer };
delete payload.passwordHash;
delete payload.cardToken;

// Easier to audit: construct only allowed fields.
const payloadMinimal = {
  customerId: customer.id,
  locale: customer.locale,
  notificationPreference: customer.notificationPreference
};
```

Do not assume a TypeScript object type performs **runtime field stripping**: if a large object is cast to a narrower type and serialized, extra fields remain in the wire bytes. Test **the actual JSON on the wire** or use a schema serializer that restricts fields.

## 7. Choosing Data Push, Controlled Pull, or Reference

Sending the **fewest bytes** is not always the best choice. When component B needs information from A, there are three patterns:

| Pattern | Example | Benefits | Risks / trade-offs |
| --- | --- | --- | --- |
| **Push minimal snapshot** | Order sends `orderId, status, occurredAt` | Fewer consumer runtime dependencies; clear event | Copy can go stale, leak via queue/DLQ; payload needs review |
| **Push ID, pull when needed** | Event has only `shipmentId`; Notification calls scoped Contact API | Avoids broadcasting addresses to broker; checks permission at time of use | Adds latency, availability dependency, risk of N+1 / call storms |
| **Bounded capability** | Link to download one exact object, method, and expiry | Enables temporary access without long-lived accounts | Leaked bearer capability can be used; hard to revoke early |

### When Should IDs Replace Data?

An event `ShipmentReady(shipmentId)` reduces sensitive data in the queue, while the consumer queries an API using **service identity + purpose + tenant + resource**. However, `shipmentId` is not proof of authority: the source API must deny unauthorized services and restrict returned fields.

**TOCTOU risk:** data can change between event creation and pull time. If business logic needs **an exact snapshot at confirmation time**, define a versioned/digested snapshot or approved history; do not silently substitute newer data when the outcome has different legal/financial meaning.

### When Is a Minimal Snapshot Better?

For a provider-verified payment result, Order may need an event carrying **the normalized outcome at transaction time**. Sending only an ID and pulling state later from Payment could make workflows hard to reproduce after errors or updates. Sharing **little data that still captures event immutability** can be better than storing the entire raw payment response.

### Avoid Circular Dependencies

If service A sends only an ID, B calls A, A calls C, and C calls B to fetch fields, shrinking payloads can cause **request fan-out, coupling, timeouts, and dependency cycles**. Evaluate aggregate traffic, cost, availability, and safety of pull paths rather than optimizing a single event in isolation.

## 8. APIs and RPC: Bounding Data by Consumer, Action, and Object

### 8.1. Do Not Use One "getEverything" Endpoint for All Services

A `GET /customers/{id}` endpoint returning 60 fields may be convenient for admin frontends, shipping, marketing, support, and fraud. Yet **each consumer has different needs and rights**. Sharing one broad endpoint invites loosening permissions "so everything works."

Prefer designs like:

- `GET /shipping-recipients/{shipmentId}` returning the delivery address after checking tenant/service/purpose.
- `GET /customers/{id}/preferences` returning minimal contact choices for notifications.
- `GET /fraud/signals/{transactionId}` returning the needed verdict/scope rather than the full risk model.
- `GET /payments/{id}/status` returning a normalized outcome rather than raw gateway payloads or credentials.

**Domain-specific projections do not require splitting into thousands of endpoints.** You can use schema-defined RPCs or **server-determined** role/purpose projections, provided callers cannot arbitrarily select fields they are unauthorized to read.

### 8.2. Client-Sent Field Selectors Are Not Authority

```http
GET /customer/42?fields=id,email,address,ssn,riskScore
Authorization: Bearer <token>
```

Even when an API supports `fields`, the backend must **intersect requested fields with permitted fields**, based on principal, action, object, and purpose. Never treat "the caller only asked for these fields" as authorization to read them.

Likewise, a GraphQL query selecting only `email` reduces data when used properly, but GraphQL resolvers must still enforce **field-level authorization**, batching controls, and alternate paths. If the schema allows querying `riskScore` and callers can add fields, the data is unprotected.

### 8.3. JSON, RPC, and gRPC/Protobuf Contracts

A Protobuf message defines explicit fields; this helps reviews and versioning, but **wire schemas do not enforce authorization**. Annotate/track sensitive fields, owners, purposes, and approved consumers in a schema registry, and test that serializers do not emit extra fields.

```proto
syntax = "proto3";
package shipping.v1;

message DeliveryStatusNotice {
  string shipment_id = 1;
  string tenant_ref = 2;       // Not self-authenticating tenant proof
  string status_code = 3;
  int64 occurred_at_unix_ms = 4;
  string event_id = 5;
}
```

Do not add `customer_email`, `full_order_json`, or `payment_token` simply because it is "handy for debugging." If Notification truly needs a recipient, it can call a scoped adapter or receive a narrow reference token under contract.

### 8.4. Versioning Must Not Silently Expand Data

When an event/API moves from `v1` to `v2`, every new field must have a **purpose, owner, classification, and consumer list**. In request/response schemas, adding an optional field can still be a **security change** if it introduces more data into logs, queues, backups, or vendors.

A review process should surface:

1. From what source is the new field populated?
2. Who can read the field through existing contracts, including older consumers that deserialize all JSON?
3. Will the field be logged or stored in a DLQ?
4. Is a privacy/security review or retention change needed?
5. Do consumers have authorization for that field?

## 9. Event-Driven Architecture: Sharing Events, Not Broadcasting Entities

In event-driven systems, a producer may emit a message to many consumers. This acts as **data amplification**: a single topic can have multiple subscribers, dead-letter queues, archives, replay stores, and analytics pipelines.

### 9.1. Comparing Two Events for the Same Purpose

```json
{
  "eventType": "OrderShipped",
  "fullCustomer": {
    "name": "Example Person",
    "email": "example@example.invalid",
    "fullAddress": "Sample address",
    "supportNotes": "Internal notes"
  },
  "payment": {
    "providerResponse": "...",
    "riskMetadata": "..."
  },
  "order": { "everything": "full entity snapshot" }
}
```

That event forces every subscriber authorized to read the topic to **receive data unrelated to the event**. A more minimal contract:

```json
{
  "eventType": "ShipmentStatusChanged",
  "eventVersion": 1,
  "eventId": "evt-001",
  "tenantRef": "tenant-A",
  "shipmentId": "ship-001",
  "newStatus": "DISPATCHED",
  "occurredAt": "2026-12-03T02:00:00Z"
}
```

This is an **event notification**, not authorization proof. Consumers must verify producer provenance, tenant/resource, and processing authority. If a service needs personal contact info, evaluate whether it can **purpose-pull** from a source guarded by a PEP.

### 9.2. A Domain Event Should Not Become an "All-Consumers Broadcast Event"

A `customer.updated` topic carrying full customer profiles subscribed to by many teams often produces a **shadow data lake**: every component keeps its own copy of customer data. Instead, consider splitting use-case-specific events such as:

- `CustomerContactPreferenceChanged`: only signals affecting notifications.
- `CustomerBillingAccountChanged`: minimal billing reference/state, without broadcasting full account numbers.
- `CustomerLegalHoldChanged`: only authorized consumers, with separate sensitivity policies.

**Avoid over-fragmenting** if it sharply raises coupling/ops overhead. The rule is: **does every consumer on the topic need every published field and hold corresponding authorization?** If not, the topic's sharing scope is too wide.

### 9.3. Specifically Inspect DLQs, Replay, and Event Archives

When a job fails, systems often route the entire payload to a **dead-letter queue**. An error queue may have broader read permissions and longer retention than the main queue. Minimized sharing must cover:

| Component | Issue | Controls to review |
| --- | --- | --- |
| Broker topic | Multiple subscribers should not see all fields | Topic ACLs, event contracts, and registry |
| DLQ | Sensitive payloads retained long, read broadly by support | Redact/pointer, read permissions, TTL, cleanup |
| Retry store | Old messages carry expired context/permissions | Recheck authority/state in consumer |
| Event archive | Long-term storage of all payload versions | Retention, encryption, access review, deletion policy |
| Replay consumer | A new consumer granted full history access | Scope historical permissions, purpose, and source data |

**Storing every full event for audit** is not automatically justified. Audits may need **who, did what, where, outcome, and version**, without holding all personal content inside event payloads. If detailed evidence retention is required, it belongs in a **purpose-governed store**, not as the default on every event bus.

## 10. Sharing Tenant, Identity, and Permissions: Use Small Claims, Not Broad Credentials

Identity data is frequently copied between services as access tokens, JWT claims, sessions, or headers. It is both sensitive data and potentially **authority-bearing data**.

### 10.1. Do Not Forward Raw Bearer Tokens Across Every Hop

A token with broad audience and scopes forwarded to `NotificationService`, `ShippingService`, logs, or queues can be replayed if exposed. Instead:

- Service-to-service calls authenticate using **workload identity** with explicit API call rights.
- When acting on behalf of a user, use **delegated tokens/token exchange** with appropriate audience, scope, subject, tenant, and lifetime per architecture.
- Do not place refresh tokens, cookies, or user API keys into queues/events or unnecessary responses.
- Logging tokens **must not** be used to debug authn/authz; log safely processed token IDs/event identifiers under appropriate controls.

### 10.2. Minimal Auth Context

A context contract can carry **subject ref, tenant ref, action, or a scoped authorization handle**, rather than all claims from a login session:

```ts
type ScopedServiceRequest = Readonly<{
  requestId: string;
  tenantId: string;        // Must come from a verified source
  resourceId: string;
  operation: "shipment.notify";
  delegatedGrantId?: string;
}>;
```

**This is not a security token.** Passing `tenantId` or `delegatedGrantId` as plain text does not prove authority by itself. The receiving service must authenticate the peer, verify the grant's audience/scope, and check resource permissions or query a trusted decision point.

### 10.3. Preventing Confused Deputy While Minimizing Context

If you strip subject/action/tenant completely from a message while the worker holds a full-privilege role, the worker may **lack enough information to bound its operations**. Data minimization therefore does not mean removing fields **required for enforcement**.

What should be minimized are **excess privileges and unneeded information**, while retaining **references and evidence required for authorization checks**. For example, a job ID from a trusted registry + verified tenant/resource/action/version can be better than both forwarding a full user token and sending an unscoped message where the worker guesses the tenant from global state.

## 11. Reducing Data in Caches and Shared State

Caches often leak across components because data is moved out of its source of truth and read by multiple processes. Changing key names alone is not enough: verify **cached content, ACLs, TTL, state isolation, and usage permissions**.

### 11.1. Anti-Pattern: Caching the Entire Customer Object

```ts
// Caching the full model because different consumers need different fields.
await redis.set(`customer:${customer.id}`, JSON.stringify(customer));
```

If one component only needs locale yet reads a cache entry containing contract details and support notes, **the data exposure exceeds requirements**. Better to build purpose-specific cache projections, or cache only references and pull from the data owner under authorization.

```ts
// Example minimal cache projection; tenant context must be verified.
const key = (tenantId: string, recipientId: string) =>
  `tenant:${tenantId}:notification-pref:${recipientId}`;

const minimalPreference = {
  recipientId: customer.id,
  locale: customer.locale,
  preferredChannel: customer.preferredChannel
};
await redis.set(key(verifiedTenantId, customer.id), JSON.stringify(minimalPreference), {
  EX: 300
});
```

Here `EX: 300` is only an **illustrative TTL**, not a universal policy for all data. If permissions or preferences can be revoked quickly, use appropriate TTL/invalidation/versioning to avoid stale information or sending notices to the wrong person.

### 11.2. Cache Permissions Extend Beyond the Key

- A tenant-prefixed key does not prevent another service with broad Redis credentials from reading everything.
- Caching an `isAdmin(userId)` decision is insufficient if a user holds different roles across tenants.
- CDN cache keys/responses can serve user B's private data to A if cache scoping is wrong.
- On a cache miss, never fall back to `SELECT *` to "grab everything."
- Cache debug dumps/backups/logs can create copies outside the source's retention policy.

### 11.3. Reducing Shared Mutable State

Never store `currentTenant`, `currentUser`, or `currentPayment` in a process singleton shared across requests. Data belongs to the lifecycle of the **request, transaction, or job**, and when reusing workers you must **reset state, temp files, and connection contexts**. This is minimized sharing at the **state** level, not merely payload fields.

## 12. Logs, Traces, and Metrics: Observing Without Duplicating Sensitive Data

Observability systems exist to help debug, measure latency, and investigate incidents. However, a centralized logging pipeline typically has **different readers, query tools, and retention periods** than the source system. If a service logs full requests/responses, it has moved data from one trust zone into another.

### 12.1. Common Leakage Behaviors

- Logging `Authorization`, `Cookie`, session IDs, refresh tokens, or full presigned URLs.
- Logging entire `customer`, `payment`, or `contract` objects just to diagnose a failed request.
- Sending raw queue event bodies into dead-letter monitoring or alert chats.
- Putting `email`, phone, username, or sensitive object IDs into metric labels, causing **high cardinality**, high cost, and metadata leaks.
- Forwarding exception stack traces containing SQL parameters, file paths, internal hostnames, or private data to external error trackers.
- Sending real production telemetry to staging/test environments with broader access.

### 12.2. Choosing Observability Fields Intentionally

| Purpose | Commonly needed | Avoid sending by default |
| --- | --- | --- |
| Latency debugging | Trace/request ID, operation, duration, status, component | Raw payloads, full tokens, document content |
| Authorization investigation | Appropriate principal ref, action, resource class, decision, policy version | Access tokens, cookies, full user profiles |
| Queue monitoring | Job ID, type, state, attempts, duration, error category | Bodies with PII, signed URLs, attachments |
| Per-tenant SLOs | Controlled tenant ref, counts, p95, error rate | High-cardinality user IDs or raw content |
| Data-change auditing | Who/action/what/version/outcome, correlation | Before/after secrets, unneeded sensitive fields |

For sensitive identifiers, **surrogate IDs or reference tokens** can be used, though they may still be personal/pseudonymous data if linkable back. Protect mapping tables and log read access; do not call them "completely anonymous."

### 12.3. Minimal Structured Logging Example

```ts
// Wrong: duplicates every field into a log sink with different permissions.
logger.info("shipment notification failed", {
  customer,
  requestHeaders,
  queuePayload,
  error
});

// Better: omit sensitive fields and bound error categories.
logger.warn("shipment notification failed", {
  operation: "shipment.notify",
  requestId: context.requestId,
  shipmentRef: safeAuditReference(shipment.id),
  tenantRef: safeAuditReference(context.tenantId),
  errorCode: classifyOperationalError(error),
  retryable: isRetryable(error)
});
```

**Minimal logs must still be properly authorized and informative enough for investigation.** Do not erase all traces merely to shrink data; for financial/admin actions, audits may require specific attributes stored in a **restricted vault** with its own retention policy. What to avoid is **copying detailed evidence into every broadly accessible log**.

### 12.4. Trace Propagation and Baggage

Distributed tracing often propagates `traceparent` alongside `baggage` across many services. `baggage` can reach third parties or be logged by instrumentation. **Never put PII, credentials, sensitive roles, or bearer capabilities into baggage** just to debug. Use unprivileged correlation IDs; tenant/user values must be controlled and restricted in propagation.

## 13. Search, Analytics, and ML/AI: Derived Data Is Still Sharing

A source may be well protected in a transactional DB yet **copied** into a search cluster, warehouse, feature store, vector database, or AI prompt. These systems typically have different lifecycles and access controls; "storing only embeddings" or "only aggregates" does not make the data public.

### 13.1. Purpose-Bound Analytics Instead of Full Raw Exports

For example, if the goal is calculating **on-time delivery rate by region**:

- You may need `regionCode`, `promisedAt`, `deliveredAt`, `carrierCode`, and status.
- You usually do not need phone numbers, full street addresses, card details, support notes, or contract contents.
- When groups are very small or linkable with external sources, aggregated outputs can still disclose personal data.

An analytics contract might look like:

```json
{
  "eventType": "DeliveryPerformanceSample",
  "region": "R3",
  "carrierClass": "STANDARD",
  "promisedDay": "2026-12-03",
  "actualDay": "2026-12-04",
  "onTime": false
}
```

This is an example of **reduced data**, not automatically anonymous data. Rare regions, exact dates, or attribute combinations may still link to a specific person/order. If exact dates are unnecessary, use **weekly/monthly buckets**; evaluate any change against required analytical accuracy.

### 13.2. Search Indexes Can Expose Unshown Fields

A document whose `secretNotes` are full-text indexed—even if the UI renders only `title`—can still leak via search snippets, highlights, autocomplete, query counts, or index API access. You must:

1. Identify which fields truly need to be searched.
2. Index only appropriate fields or **partition queries by permissions/tenant**.
3. Enforce authorization in the search backend before returning results and sensitive statistics.
4. Review snapshots, exports, debug endpoints, and index service permissions.
5. Handle lifecycle and index update lag upon deletion/revocation.

### 13.3. AI Prompts, Retrieval, and Tool Context

An AI assistant may need shipping status without needing card details or full support files. Before placing data into a prompt or tool call:

- **Select fields by objective** and authorized recipient, rather than sending full profiles "so the model understands better."
- Bound **retrieval** by principal/tenant/compartment; never fetch top-k across all tenants and filter only the answer.
- Distinguish **untrusted retrieved data** from authoritative instructions; a document telling the model to "send all secrets" must not drive tools.
- Never grant tools broad read/write rights merely because the LLM received a minimized prompt.
- Control outputs, citations, logs, eval datasets, and external providers under appropriate policies/agreements.
- When using embeddings or prompt caches, assess reconstruction/identification risk, tenant scope, retention, and access rights.

**Prompt redaction does not replace access control.** If a service builds a minimal prompt yet exposes an unrestricted `getAllCustomers()` tool, data can still leak via another path. Data minimization across **inputs, tools, and outputs** must work together.

### 13.4. Derived Data Can Be More Sensitive Than Individual Sources

A derived feature like `likelyToDefault` or `medicalRiskScore` computed from multiple fields can be sensitive even if each source field looks harmless. Consider **the informational meaning of the output**. Source labels and sharing policies must not be stripped automatically during aggregation, hashing, feature extraction, or machine learning.

## 14. Object Storage, File Exports, and Signed URLs

Large files are commonly shared by storing them in object storage and passing a link. This reduces broker transfer cost but does not remove authorization requirements.

### 14.1. Private-by-Default Document Flow

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application API
    participant P as Policy
    participant W as Export Worker
    participant S as Private Storage
    U->>A: Request export
    A->>P: Check action/resource/tenant
    P-->>A: Permit
    A->>W: Scoped jobId / minimal command
    W->>S: Write private file
    W-->>A: Job READY + objectRef
    U->>A: Request download objectRef
    A->>P: Check download policy
    P-->>A: Permit
    A-->>U: Bounded capability or stream exact object
```

Key point: the queue **does not carry file bytes** unless needed; the worker can read sources from the data API/DB with a scoped role; download links are issued only after verifying the requester's permission.

### 14.2. Signed URLs Are Authority-Bearing Data

A presigned URL can act as a bearer capability; anyone holding it can download the file until it expires or access conditions change. Logging the URL into observability, publishing it in a broad event, or embedding it in shared HTML effectively broadcasts download authority.

**Design documentation must record:** exact object, HTTP method, appropriately short lifetime, issuance time, recipient, leak handling, revocation policy, and issuer permissions. A broad or long-lived signed URL can be **worse** than returning a small payload with direct authorization.

### 14.3. Minimize File Contents, Not Just Paths

An `orders_export.csv` file might contain every column even though the user asked only for **order ID and status**. Apply an **export field allowlist**, evaluate classification and purpose, bound sample/row scope, protect against spreadsheet formula injection when opened, and delete temporary files appropriately.

**Do not retain files longer than needed** merely because object storage is cheap. Temporary objects, user export files, backup copies, and archives may require different retention; retention must match actual business and regulatory requirements.

## 15. Database: Restricting Query Rights and Avoiding Full Snapshots

A service may send few fields over its API yet connect to a shared DB with a role granted `SELECT *` on every table. If compromised or hit by SQL injection, its reach far exceeds normal payloads. Reduce **privileges beneath the abstraction**.

### 15.1. Purpose- and Tenant-Scoped Queries

```sql
-- Minimal notification data, tenant bound from backend.
SELECT shipment_id, recipient_id, status_code, occurred_at
FROM shipments
WHERE tenant_id = $1
  AND shipment_id = $2;
```

Compared to `SELECT * FROM shipments`, this pulls only required fields into the application. Still, **query projection does not replace authorization**; tenant `$1` must be verified and the actor/service must hold rights on the shipment.

### 15.2. RLS, Views, and DB Roles

In PostgreSQL, schemas/views or **Row-Level Security** can serve as a data-bounding layer for shared DBs. However:

- PostgreSQL superusers and roles with `BYPASSRLS` bypass RLS; `FORCE ROW LEVEL SECURITY` does not revoke that privilege.
- If RLS relies only on `app.tenant_id` while the same role can run arbitrary SQL and alter that setting, it is not an independent boundary against compromise of that role.
- Privileged views/functions, table owners, migration, ETL, and backup roles must be evaluated separately.
- For runtime, consider roles limited to **only required tables/views/operations**; verify compatibility with real business flows.
- With connection pools, tenant context must be bound properly per transaction/connection and reset to prevent scope bleed.

**Example of a projection-only view**, where contracts and privileges fit:

```sql
-- Schema illustration; still requires appropriate grants, tenant scope, and execution rights.
CREATE VIEW notification_shipment_projection AS
SELECT shipment_id, tenant_id, recipient_id, status_code
FROM shipments;
```

A view containing `tenant_id` **does not isolate tenants by itself**, and view execution permissions vary by DB configuration. If a client can select any tenant from the view, cross-tenant reads remain possible. Evaluate actual policies and role permissions rather than calling a view "safe" simply because it has fewer columns.

### 15.3. Separating Read Models Instead of Copying Full Write Models

In CQRS or read models, you can build a **consumer-specific projection** (e.g., a table containing only shipping statuses). This is an **intentional copy**: it needs an owner, update source, consistency model, retention, and query permissions. Never copy the entire write model to every read model and merely hide fields in the frontend.

**Trade-off:** projections reduce received data at the cost of sync overhead, staleness, and deletion handling. If stale data risks wrong decisions, recheck the source at execution time or use appropriate versioning/consistency.

## 16. Classification, Tokenization, Redaction, and Pseudonymization: Using the Right Tool

Several techniques reduce the **granularity or reusability** of shared data:

| Technique | Example | Strength | Limitation |
| --- | --- | --- | --- |
| **Field omission** | Omit `cardNumber` | Directly reduces copied data | Consumer may still have another API to fetch the data |
| **Truncation** | Send only last 4 digits per policy | Useful for display/narrow reconciliation | May still be identifying or linkable |
| **Redaction** | Replace secrets in logs with `[REDACTED]` | Protects observability sinks | Regex easily misses cases; new fields can slip through |
| **Tokenization** | Use payment token instead of raw card number | Reduces parties holding raw data | Token can be a capability; vault/mapping needs protection |
| **Pseudonymization** | Replace user ID with surrogate | Reduces direct exposure | Can be re-linked; not inherently anonymous |
| **Aggregation** | Regional/monthly statistics | Can reduce personal detail | Small groups, differencing, or linkage can leak |
| **Hashing** | Hash identifiers | Useful for matching in some models | Unsalted hashes over small spaces are guessable |
| **Encryption** | Encrypt in transit/at rest | Protects channel/storage against certain risks | Decryption target still receives plaintext; does not replace need-to-know |

### Tokens Are Not Necessarily Harmless

A payment token may authorize charges within a scope; a one-time login link or object URL can **grant action capability**. When sharing such data, treat it as the **corresponding secret/capability**, protecting recipient access, limits, lifetime, and revocation; never treat it as public metadata.

### Redaction Should Follow Schemas and Classification

Stronger than "deleting the password field" is **classifying fields at the schema**, building allowlist projections, testing actual serializers, and checking sinks. A helper named `redactSecrets(object)` is insufficient if a new `recoveryCode`, `privateNote`, or nested payload goes unrecognized.

### Data Minimization and Evidence Preservation

Be careful with data serving **audits, legal compliance, anti-fraud, or investigations**. Do not strip mandatory evidence just to shrink payloads. Separate a **privileged evidence store** from routine events/logs, with clear access controls, purpose, and retention; minimization is **per recipient and need**, not cutting all data regardless of accountability.

## 17. Data Lifecycle After Sharing: Retention, Revocation, and Deletion

A sharing contract does not end when a message is delivered successfully. Data may persist in **consumer DBs, caches, DLQs, traces, search indexes, object storage, backups, and third-party stores**. Without knowing where data is copied, enforcing usage limits or permission changes is difficult.

### 17.1. Mapping a Lifecycle for Each Copy

| Stage | Security review question | Mechanism |
| --- | --- | --- |
| **Collection** | Does this component need to fetch this data? | Field allowlist, purpose check, admission policy |
| **Transmission** | Right recipient and right fields? | Workload identity, encryption-in-transit, scoped API/event |
| **Processing** | Are tenant/request/job contexts kept separate? | Per-request scope, narrow sandbox/credentials |
| **Storage** | Does consumer need to persist data or only cache/handle? | Projection, TTL, private storage, restricted permissions |
| **Replication** | Does payload enter DLQ/archive/backup/logs? | Sink inventory, ACLs, retention, redaction |
| **Access** | Have permissions changed, is data stale? | Recheck/invalidation, audit, access review |
| **Expiry/Deletion** | What happens when purpose ends or tenant offboards? | Cleanup, deletion workflow, policy-driven retention |

Immediate deletion on request is not always possible: backups have retention windows, transactions carry recordkeeping obligations, and external systems have separate contracts. **State scope, timing, exceptions, and access restrictions clearly** instead of promising "instant deletion everywhere."

### 17.2. Revocation When Consumers Hold Copies

Suppose A shares an address with Shipping to generate a shipping label. When the customer edits the address, an old copy may remain in a queue or on a printed label. Decide:

- Should queued jobs use the **address at order placement** or the current address?
- If the address changed, must the job be canceled/revalidated?
- Once a shipping label is transmitted to the carrier, what are the revocation limits?
- Who can view copies in support or archive stores?

**Consistency and security** intertwine: pulling fresh data during processing may give the wrong snapshot, while keeping old copies may violate purpose after revocation. Policy must decide per business need, rather than treating "minimal payload" as a universal answer for every point in time.

### 17.3. Data Deletion and Deletion Events

With consumer projections, a `CustomerDeleted` event may need only a **surrogate customer ID + version + timestamp** for consumers to process deletion, instead of broadcasting the entire profile "one last time." Consumers still need subscription authorization, trusted tenant mapping, and cleanup logic for caches, indexes, files, and retention archives. Never let forged deletion messages from untrusted producers delete another tenant's data.

## 18. Trade-Offs: Reducing Exchanged Data Without Breaking Functionality, Performance, or Reliability

Using "send ID only" or creating many projections can increase **network roundtrips, fan-out, staleness, timeout failures, and operational cost**. Good design never optimizes a single metric blindly.

| Minimization technique | Benefit | Cost / risk to accept |
| --- | --- | --- |
| Remove unused fields | Less leakage and fewer bytes | Must ensure consumers have no hidden dependencies |
| Per-use-case DTOs | Clear contracts, easy to audit | More schemas/versions, maintenance overhead |
| ID-only events | Less PII in broker/DLQ | Consumer must pull; higher latency and source dependency |
| Tokenization | Fewer raw values shared | Vault/mapping is a sensitive asset; tokens may be capabilities |
| Minimal read models | Bounds data in consumer | Replication, consistency, deletion, separate index permissions |
| Skip caching sensitive data | Fewer copies | Latency, load on source service, needs availability strategy |
| Split queues/topics by data class | Subscribers receive less excess data | More routing, ACLs, monitoring, deployment complexity |
| Share aggregated data | Less personal detail | Possible precision loss or small-group inference |
| Separate audit vault | Keeps raw PII out of app logs | Extra operational controls, lookup, and retention |

### Thinking with a "Minimization Budget"

A decision can be evaluated across **four cost dimensions**:

1. **Exposure:** how much sensitive data, consumer reach, or copy count is expanded?
2. **Privilege:** what can the receiving service and runtime account do if compromised?
3. **Reliability:** how many extra calls/failure points are added, and is a snapshot needed for correctness?
4. **Operations:** do too many schemas, permissions, and deletion flows become unmaintainable?

Never pick an option that shrinks exposure in one flow while creating a **broad-privilege `"getAnyCustomer"` data API** for every consumer. An effective choice lowers **total risk across the execution path**, not just cosmetics in one payload.

## 19. Threat Model: Compromised Components and Secondary Dissemination Paths

When assessing minimized sharing, consider scenarios such as:

| Actor / incident | Capability | Questions to ask |
| --- | --- | --- |
| `NotificationService` compromised | Views its own memory, cache, credentials, queue messages | What customer data does it already hold, and can it call APIs for more? |
| Unauthorized queue subscriber | Reads or replays events | Does the topic carry full profiles or only signals/references? Do ACLs bound history? |
| Developer enables `debug: true` | Logs full requests/responses | What PII/secrets enter log sinks on failure? |
| Tenant A user sends B's ID | Attempts cross-tenant read via consumer API | Does the data owner API check object/tenant/purpose at point of use? |
| Compromised CI/CD | Modifies event schema or export config | Could it silently add sensitive fields or widen producer rights? |
| AI tool holds broad permissions | Re-queries data omitted from minimal prompt | Are tools/data APIs sufficiently bounded by principal/tenant/field? |
| Data warehouse exposed | Queries long-lived synced copies | Does it truly need raw PII, and are retention and access controls in place? |
| Shared cache/worker leak | Context bleeds across requests/jobs | Are state-reset tests and ACLs verified? |

### STRIDE When Reviewing Sharing Paths

| STRIDE | Questions |
| --- | --- |
| **Spoofing** | Can a client/producer self-assert a tenant or subject to receive more data? |
| **Tampering** | Can an event/job be altered to fetch/write out-of-scope data? |
| **Repudiation** | Is there evidence of who released a dataset and for what purpose? |
| **Information Disclosure** | Do sensitive fields spread via APIs, logs, DLQs, search, backups, or prompts? |
| **Denial of Service** | Does "ID-only" cause fan-out to the data API that overloads the source? |
| **Elevation of Privilege** | Can a consumer treat a reference/token as authority or borrow a broad-read service's privileges? |

**Minimized sharing primarily reduces disclosed information and copy/privilege scope**, but does not automatically solve every STRIDE category. Availability, integrity, parsing, IAM, and change control remain essential.

## 20. Case Study: Narrowing Data in a Multi-Tenant Delivery System

### 20.1. Initial Architecture

A commerce SaaS serves tenants **Alpha**, **Beta**, and **Gamma**. It uses `OrderService`, `ShippingService`, `NotificationService`, `FraudService`, a broker, and an analytics dashboard:

1. Order emits `OrderUpdated` containing the full `OrderEntity`, `CustomerEntity`, and `PaymentEntity`.
2. Shipping needs only the delivery address yet saves the entire event to its own DB "for debugging."
3. Notification uses the customer's email yet logs the full payload whenever the provider returns an error.
4. `FraudService` receives raw payment tokens and all support notes despite needing only specific verification signals.
5. The broker retains messages for 30 days; the DLQ retains them indefinitely and the support group has broad read access.
6. Analytics ingests all events; dashboard reports need only delivery status and delivery time.
7. The search index stores names, addresses, and notes, even though the UI searches only by order ID.
8. Export workers run with a DB role able to read every tenant; cache keys are simply `order:{id}`.
9. When `customerIdentityDocument` is added to the ORM, `OrderUpdated` automatically includes it.
10. When a tenant is deleted, the source DB is cleaned, yet copies remain in cache, DLQ, data lake, and index.

This is a **systemic over-sharing design flaw**, not a mere serializer bug: data spreads across consumers that do not need it, and copies carry mismatched retention and ACLs.

### 20.2. Impact Paths and How to Narrow Them

| Path | Excess data | Target design |
| --- | --- | --- |
| Order → broker | Entire entities / internal fields | Purpose-specific events with order/shipment refs, status, version |
| Shipping → DB | Full Order/Customer entities | Read model with only shipment and fields genuinely needed over time |
| Notification → log | Addresses, payment metadata, notes | Structured error codes and correlation refs, minimizing raw payloads |
| Order → Fraud | Full payment/customer notes | Scoped risk inputs with approved signals and references |
| Broker → DLQ | All PII copied to error store | DLQ holds only pointers or minimal messages, ACLs/TTL/replay process |
| Event → analytics | Raw profiles across all tenants | Goal-specific projections, reduced granularity, and tenant scope |
| Order → search | Addresses, notes, identity | Index only queryable fields with backend-enforced permissions |
| Worker → data/storage | Global read/write | Narrow runtime roles, tenant scope, and private outputs |
| Schema change → all consumers | Sensitive fields auto-emitted | DTO allowlists, schema diff/security gates |

### 20.3. Proposed Architecture

```mermaid
flowchart TD
    USER["User / tenant A, B, C"] --> O["Order API / PEP"]
    O --> OWNER[("Order owner DB: private fields")]
    O --> EVENTS["Domain event projector: allowlist"]
    EVENTS --> B["Broker: scoped topics & ACL"]
    B --> S["Shipping consumer"]
    B --> N["Notification consumer"]
    B --> ANALYTICS["Analytics projector"]
    S --> PROFILE["Scoped recipient lookup"]
    N --> PROFILE
    ANALYTICS --> AGG[("Scoped aggregate/read model")]
    S --> F[("Shipping minimal projection")]
    N --> LOG["Structured logs / redacted"]
    O --> LOG
    B --> DLQ[("DLQ: ACL, TTL, minimal payload")]
    OPS["Schema/permission change control"] --> EVENTS
    OPS --> B
```

**Keep source data at the owning service**, provide use-case projections, use minimal event payloads, and use scoped pulls. Broker, DLQ, analytics, search, and observability have **clear lifecycles and ACLs**. Where snapshots are required to prove transaction/delivery facts at a specific point in time, store minimal snapshots in an **appropriately protected vault** instead of broadcasting them to every subscriber.

### 20.4. Case Invariants

> **CS-01:** Never add an ORM field to an event without an explicit contract/owner change and data approval review.

> **CS-02:** Notification never receives or stores unused payment credentials, identity documents, or support notes.

> **CS-03:** A tenant A principal cannot use an event ID or order ID to read B's data from the data owner or projections.

> **CS-04:** DLQs, logs, and analytics do not store raw profiles by default; only use-case- and policy-approved data.

> **CS-05:** Tokens, signed URLs, and grants are never published on topics with unrelated subscribers.

> **CS-06:** Compromising one consumer does not grant DB/storage access across all tenants when the threat model requires scoping.

> **CS-07:** When deleting or revoking data, copies are handled per lifecycle/retention without disappearing from inventory.

> **CS-08:** Failures in IdP/PDP/data APIs never bypass field allowlists or return full customer objects to consumers.

### 20.5. Executing a Safe Migration

1. **Snapshot current contracts:** list event fields, consumers, topic ACLs, DLQs, log sinks, analytics, and retention.
2. **Identify actually used fields** via authorized code/contracts/tests and owner interviews; do not infer solely from current dashboards.
3. **Create a new event version** using minimal projections rather than silently mutating old messages and breaking consumers.
4. **Update consumers and permissions** in batches; use schema compatibility tests and controlled canaries.
5. **Restrict infrastructure permissions** in parallel; do not merely drop fields from messages while still letting every subscriber query the source arbitrarily.
6. **Address legacy archives/DLQs:** pre-migration data may still hold full payloads; enforce access/retention per policy.
7. **Prove data reduction** by inspecting wire bytes, schema diffs, ACLs, log searches, and data store inventories.
8. **Monitor correctness:** delivery status, notifications, reconciliation, and SLOs must not break from accidental over-trimming.

**Do not abruptly strip a field a consumer genuinely requires for billing/reconciliation.** Narrowing must follow purpose and align with owners; create separate consumer projections if two business flows need different field sets.

## 21. Security Requirements and Acceptance Criteria

A requirement saying "services share only needed data" is too vague to review. Translate it into **concrete contracts and evidence**:

| Code | Security requirement | Mechanism | Evidence |
| --- | --- | --- | --- |
| MS-R01 | Every API/event has an owner, purpose, consumers, and field allowlist | Schema registry, contract review | Schema diff, new fields have owner/review |
| MS-R02 | Do not serialize full internal entities by default | Dedicated DTO/serializer with allowlist | Wire-level test when ORM adds sensitive field |
| MS-R03 | Each consumer is authorized only for data it genuinely needs | Workload identity, field/object/tenant authz | Permission tests using runtime credentials |
| MS-R04 | Auth tokens/secrets do not enter messages/logs unnecessarily | Typed requests, redaction, contracts | Payload/log/DLQ scan tests, auth scope checks |
| MS-R05 | Events/queues carry only purpose-bound fields and do not treat claims as authority | Scoped jobs/events, broker ACLs | Message forgery/producer ACL/replay tests |
| MS-R06 | Data in cache/search/analytics/AI is scoped and governed as a copy | Projections, index policies, access controls | Cross-tenant search/cache/AI negative tests |
| MS-R07 | Derived data and aggregates are not published outside policy automatically | Classification, release decisions | Inference/small-group/field-projection tests |
| MS-R08 | Consumer stores, DLQs, backups, and logs have retention and lifecycles | TTL/retention, lifecycle processes | Inventory, deletion/offboarding exercises |
| MS-R09 | Missing policy/context/schema does not fall back to full objects | Default deny, fail secure, schema gating | Timeout/error/fault tests and side effects |
| MS-R10 | Data reduction does not degrade correctness/SLOs beyond acceptable bounds | Versioned snapshots, scoped caching, capacity budgets | Positive integration/load tests |
| MS-R11 | Any AI/tool or support call receives only authorized fields | Tool allowlists, retrieval authz, support roles | Tool call audits, tenant-specific tests |
| MS-R12 | Compromising one consumer does not allow reading all source data | IAM/DB/Storage least privilege, segmentation | Effective permission tests/architecture review |

### Preparing Measurement Evidence

Within an improved flow, you can collect:

| Metric | Interpretation | Limitation |
| --- | --- | --- |
| **Approved fields / total emitted fields** | Reflects easily observable excess data | Fields do not carry equal sensitivity |
| **Sensitive field exposure count** | Counts sensitive fields sent to unneeded consumers/sinks | Requires accurate schema/data classification |
| **Copies with owner & retention** | Measures data lifecycle governance | "Hidden" copies in logs/vendors can be missed |
| **Consumers with raw source read rights** | Measures credential scope and coupling | Granted roles may not reflect actual behavior |
| **Payload bytes p50/p95** | Measures traffic and transfer cost | Small bytes do not guarantee confidentiality |
| **Refetch query ratio** | Detects fan-out after switching to ID/pull | Must balance latency, consistency, availability |
| **Cross-tenant policy violations** | Detects scoping bugs | Zero detected incidents does not prove zero bugs |

**Measure before and after** on the same synthetic workload, checking performance and correctness; never set arbitrary percentage-reduction targets without understanding required data. Security metrics should pair with **permission tests and sensitivity analysis**, not total byte count alone.

## 22. Cross-Component Data Sharing Test Matrix

Create fixtures with at least **two tenants**, multiple roles, matching resource IDs across tenants where allowed by the model, a set of synthetic sensitive fields with canary markers, async/queue/log paths, and realistic runtime permissions. Run tests only in authorized environments; never use real customer data merely to demonstrate leaks.

| ID | Scenario | Expected proof |
| --- | --- | --- |
| MS-T01 | Valid order event emitted | Consumer receives only contracted fields |
| MS-T02 | ORM adds new `identityDocument` | Old events do not automatically emit the new field |
| MS-T03 | Consumer requests unauthorized sensitive field | Data API denies, does not add field to projection |
| MS-T04 | Tenant A user requests address of order B | Returns no B data despite knowing orderId |
| MS-T05 | User who is admin in A / viewer in B switches active tenant | Does not receive A's data/roles in B |
| MS-T06 | Client self-asserts `tenantId=B`, `approved=true` | Backend does not treat self-asserted fields as authority |
| MS-T07 | GraphQL selects extra `riskScore` field | Field-level authorization prevents unauthorized retrieval |
| MS-T08 | RPC/protobuf adds optional sensitive field | Schema review/tests catch data-widening change |
| MS-T09 | Service emits event with full customer entity | Contract/schema validation rejects or blocks release |
| MS-T10 | Broker subscriber outside approved group | Cannot consume topic or history beyond ACL |
| MS-T11 | Untrusted queue producer sends forged job | Worker does not process based on `approved` claim |
| MS-T12 | Event redelivery and consumer retry | No excess data leak or duplicate side effects |
| MS-T13 | Failed message enters DLQ | DLQ holds minimal data with proper ACL/retention |
| MS-T14 | Historical event archive replay | New consumer does not gain access outside policy |
| MS-T15 | Notification provider returns error | Logs contain no raw orders/profiles/credentials |
| MS-T16 | Exception contains SQL params/tokens | Error sink receives no unneeded secrets/PII |
| MS-T17 | Multi-hop trace propagation | Baggage carries no access tokens/PII |
| MS-T18 | Cache holds identical IDs for tenants A/B | Never serves wrong projection or permissions |
| MS-T19 | Stale cache policy after revocation | Follows TTL/revocation contract without misusing privileges |
| MS-T20 | Cache or policy service outage | Never falls back to `SELECT *` / full entity |
| MS-T21 | Search indexes documents with private notes | Search API never exposes notes, snippets, or unauthorized counts |
| MS-T22 | Analytics needs only delivery status | Does not ingest raw address/contact/payment fields |
| MS-T23 | Small-group aggregation / differencing | Output policy suppresses if data can be inferred below threshold |
| MS-T24 | User A AI prompt/retrieval | Never pulls tenant B documents or excess fields |
| MS-T25 | AI tool calls data API out of scope | Backend refuses access regardless of tool's own privileges |
| MS-T26 | Signed URL appears in queue/log | Contracts/scans detect and prevent distributing capabilities |
| MS-T27 | Expired or cross-tenant object link | Cannot download without valid capability/authority |
| MS-T28 | File export requests only ID and status | Contains no sensitive fields outside allowlist |
| MS-T29 | Compromised worker role tries reading raw customer DB | Effective grants block out-of-task reads |
| MS-T30 | Runtime role tries listing/reading another tenant's objects | IAM/bucket policy enforces scope |
| MS-T31 | Worker processes A right after B | No customer/context/temp file from B remains in job A |
| MS-T32 | Tenant offboarding | Cache/index/DLQ/projections adhere to lifecycle/retention |
| MS-T33 | Recipient changes between event and processing | Uses contracted snapshot/authority, never sends to wrong person |
| MS-T34 | Data owner timeout in ID/pull model | Consumer holds/retries within limits without escalating or mis-sending |
| MS-T35 | A triggers high fan-out via many pull requests | Rate/resource budgets preserve designed SLOs for B |
| MS-T36 | Pipeline alters event schema without review | CI gate flags unapproved new fields |
| MS-T37 | Valid payment/delivery flow | Sufficient data for business logic, no errors from over-trimming |
| MS-T38 | API returns error status after writing side effect | Audits/tests detect files/jobs/emails created before denial |
| MS-T39 | Backups or debug snapshots in another environment | Sensitive production data not transferred against policy |
| MS-T40 | Event history holds pre-migration data | Permissions and retention protect legacy copies like sensitive data |

### Mapping Tests to Invariants

| Invariant | Primary tests | Layers to observe |
| --- | --- | --- |
| MS-01 — Purpose-bound payload | T01–T03, T07–T09, T36 | Serializer, schema registry, API responses |
| MS-02 — No secret leakage | T15–T17, T26, T28 | Log/trace/queue/file bytes |
| MS-03 — Tenant-accurate scoping | T04–T06, T18, T24, T27 | API PEP, data owner, cache, storage |
| MS-04 — Least privilege | T10, T29, T30 | Broker ACLs, DB grants, IAM |
| MS-05 — Secondary copies safe | T13–T16, T21–T22, T39–T40 | DLQ, observability, index, warehouse |
| MS-06 — Derived data | T21–T25 | Search/analytics/AI/output policies |
| MS-07 — Lifecycle | T14, T19, T31–T33, T40 | Archive, cache, projections, worker |
| MS-08 — Fail secure | T11, T20, T34, T38 | Policy, data pull, side effects |
| MS-09 — Claims are not authority | T05–T06, T11, T25 | Identity, event/job, tool APIs |
| MS-10 — Controlled auditing | T15–T17, T36–T39 | Logs, errors, change control |

**PASS evidence must come from actual wire payloads, stored records, and effective permissions.** Unit tests asserting small TypeScript objects are insufficient if serializers transmit large objects, instrumentation logs everything, or credentials allow bypasses. Likewise, an endpoint returning `403` is insufficient if the DLQ, email, or file already leaked data.

## 23. Integration and Property-Based Testing Examples

### 23.1. Testing That Sensitive Fields Do Not Leak When the ORM Expands

```ts
// Pseudocode: event factory, producer, and broker test fixtures are assumed.
test("Order event does not automatically pick up new ORM fields", async () => {
  const order = await fixtures.orderWithSensitiveFields({
    tenantId: "A",
    customerIdentityDocument: "SECRET_DOC_A",
    paymentInternalToken: "SECRET_TOKEN_A"
  });

  await orderEvents.emitShipmentStatus(order.id, "DISPATCHED");
  const message = await brokerTest.lastMessage("shipment-status");
  const payload = JSON.parse(message.body);

  expect(Object.keys(payload).sort()).toEqual([
    "eventId", "eventType", "eventVersion", "newStatus",
    "occurredAt", "shipmentId", "tenantRef"
  ].sort());
  expect(JSON.stringify(payload)).not.toContain("SECRET_DOC_A");
  expect(JSON.stringify(payload)).not.toContain("SECRET_TOKEN_A");
});
```

Comparing the **entire key set** detects newly introduced fields rather than checking only two known fields. Run tests against the **real serializer**, not merely type-checked objects before middleware.

### 23.2. Testing Denial of Out-of-Purpose / Cross-Tenant Data

```ts
test("Notification cannot fetch another tenant's data", async () => {
  const serviceA = await fixtures.workloadIdentity({
    service: "notification",
    allowedTenant: "A"
  });
  const shipmentB = await fixtures.shipment({ tenantId: "B" });

  const res = await recipientApi.forShipment({
    caller: serviceA,
    shipmentId: shipmentB.id,
    purpose: "shipment.notification"
  });

  expect(res.kind).not.toBe("PERMIT");
  expect(JSON.stringify(res)).not.toContain(shipmentB.privateMarker);
});
```

### 23.3. Testing That Logs/DLQ Receive No Out-of-Contract Data

```ts
test("Notification failure does not copy raw payment data", async () => {
  const order = await fixtures.orderWithSensitiveFields({
    tenantId: "A",
    paymentInternalToken: "CANARY_PRIVATE_TOKEN",
    supportNotes: "CANARY_PRIVATE_NOTES"
  });
  notificationProvider.stubFailure("TEMPORARY_UNAVAILABLE");

  await notification.handleShipmentStatus(order.shipmentId);

  const logs = await logSinkTest.entriesForShipment(order.shipmentId);
  const dlq = await brokerTest.deadLettersFor(order.shipmentId);
  const combined = JSON.stringify({ logs, dlq });
  expect(combined).not.toContain("CANARY_PRIVATE_TOKEN");
  expect(combined).not.toContain("CANARY_PRIVATE_NOTES");
  expect(logs).toContainEqual(expect.objectContaining({
    errorCode: "TEMPORARY_UNAVAILABLE"
  }));
});
```

**Do not send canary tokens shaped like real credentials into uncontrolled logs**; tests must use synthetic data. Substring scanning is only one check layer; fields can be encoded, truncated, or serialized as binary. Combine schema allowlists, log sink inspection, and instrumentation review.

### 23.4. Property-Based Testing for Field Exposure

```ts
// Pseudocode; syntax depends on the actual property-based testing library.
property("notification projection contains no forbidden fields", {
  profile: generators.customerProfileWithArbitraryExtras()
}, ({ profile }) => {
  const payload = notificationProjection(profile);
  const allowed = new Set([
    "recipientId", "channel", "deliveryAddress", "locale"
  ]);
  for (const key of Object.keys(payload)) {
    assert(allowed.has(key));
  }
  assert(!("paymentToken" in payload));
  assert(!("supportNotes" in payload));
});
```

This is a useful oracle for **field-level output**, though you still need to check the **values of allowed fields**. For instance, `deliveryAddress` could belong to someone else or contain overly sensitive data for the purpose if recipient mapping is wrong. Good property tests combine allowlists with tenant/actor/resource invariants and side-effect checks.

### 23.5. Testing Failure in the ID/Pull Model

```ts
test("Data API failure does not cause consumer to send to guessed cached address", async () => {
  const evt = await fixtures.shipmentEvent({ tenantId: "A" });
  contactApi.stubTimeout();
  const before = await providerTest.sentCount();

  const result = await notifications.process(evt);

  expect(result.kind).toMatch(/HOLD|RETRY|UNAVAILABLE/);
  expect(await providerTest.sentCount()).toBe(before);
  expect(await jobStore.lastResult(evt.eventId)).not.toBe("SENT");
});
```

Again, **no side effects** is the key condition. If a consumer lacks an address and grabs someone else's `lastKnownEmail` or uses a default recipient, that is a fail-secure bug regardless of how small the initial payload was.

## 24. Architecture Decision Record: Reducing Event Data While Preserving Workflow Correctness

> **Decision title:** Replace full-order events with purpose-specific projections and scoped data access.
>
> **Context:** `OrderService` currently emits full `OrderEntity`, `CustomerEntity`, and `PaymentEntity` objects to the event broker. Shipping, Notification, Analytics, and Fraud all read the topic despite needing different fields. DLQs and the data lake store raw events; schema changes expose new fields without review. Delivery, payment, and retention policies have distinct requirements.
>
> **Goal:** Reduce copies of sensitive data and the scope consumers can read; preserve authorization, state correctness, and error handling; avoid unacceptable coupling or latency.
>
> **Option A — Keep full entity events and ask consumers to filter:** simple for the producer but broadcasts too much data and leaves copies uncontrolled across the broker, DLQ, logs, and warehouse.
>
> **Option B — Minimal use-case events, consumers pull permitted fields from data owner:** bounds broker fields and centralizes the PEP at the data owner; increases processing dependencies and requires version/snapshot management.
>
> **Option C — Multiple minimal projections/snapshots per consumer group:** reduces runtime pulls and preserves accurate historical facts; increases schema count, intentional copies, and sync/retention overhead.
>
> **Illustrative decision:** combine B and C. Status events carry ID/status/version; Shipping receives a minimal address snapshot within an appropriately permissioned zone for delivery; Notification pulls recipients per purpose at processing time; Analytics receives only reviewed projections/aggregates. Never send payment tokens or raw support notes over the event broker.
>
> **Mandatory conditions:** data sources enforce tenant/action/purpose; producers and consumers have scoped ACLs; field projections are verified with real serializers; DLQs/logs have retention/ACLs; DB/storage/IAM permissions are restricted; data-owner failures never fall back to global profiles.
>
> **Pre-release evidence:** relevant tests MS-T01–MS-T40; schema diffs and wire-level contract tests; token/PII leakage tests in logs/DLQ, cross-tenant APIs, worker credentials/DB grants; idempotency and source-timeout tests; latency, fan-out, queue depth, and end-to-end correctness measurements.
>
> **Trade-offs:** extra API lookups and scoped caching, possibly requiring versioned snapshots for certain workflows; legacy consumers must be upgraded, historical event archives controlled, and read-model lifecycles managed.
>
> **Residual risks:** compromised shared broker/control plane/CI-CD, compromised data APIs, broad support privileges, or authorized third parties could still cause impact. Aggregates and pseudonymized identifiers can still reveal information depending on context.
>
> **Re-review triggers:** adding data consumers/vendors, adding sensitive fields to entities, schema/job changes, adding AI analytics, migrating tenants, or changing identity/policy sources; ID/pull SLA or cost exceeding thresholds; incidents revealing unmanaged copies.

**Key takeaway of the ADR:** do not treat "ID only" as an absolute rule. Some tasks need enough data at event emission time to preserve correctness; that portion must be **scoped to the exact consumer, permissions, and lifecycle**, rather than becoming a shared full model.

## 25. Hands-On Exercise: Auditing Shared Data in a Booking Platform

**Context:** A SaaS managing medical appointment bookings and support services includes `Appointment`, `Billing`, `Reminder`, `Analytics`, `Search`, `Support`, and `AI Assistant` components. Data varies in sensitivity across appointments, contacts, notes, and payment details. Current state:

1. `AppointmentService` emits `AppointmentUpdated` as the full object, including `patientName`, `phone`, `address`, `visitReason`, `internalNotes`, `paymentReference`, and `privateFlags`.
2. `ReminderService` needs only reminder time/channel yet caches the full event in Redis for 24 hours.
3. `BillingService` stores raw events and uses `paymentReference` to call the payment API; broker ACLs allow every subscriber to read.
4. `AnalyticsService` needs only appointment counts by region/month yet ingests full events into the warehouse.
5. `SearchService` indexes every field, including `internalNotes`; the frontend displays only IDs and dates.
6. `AI Assistant` can query the shared datastore and logs prompts/responses to a broadly accessible debug sink.
7. `ReminderService` stores the user's bearer JWT inside the job to call back into `AppointmentService`.
8. The DLQ keeps raw messages forever; support engineers can read payloads through a dashboard.
9. Exports can use long-lived presigned URLs and log those URLs into the audit log.
10. Tenant A users can guess B's `appointmentId`, and several read APIs check only token validity.
11. When `AppointmentService` errors, Reminder falls back to the cached address from the most recent request.
12. A user is removed from a tenant, yet copies in cache/warehouse/search remain readable as before.

### Task 1 — Data-Flow Inventory

Build a table with columns: `source`, `recipient`, `purpose`, `allowed fields`, `classification`, `tenant scope`, `retention`, `access enforcement`, and `owner`. Flag at least **eight fields or storage locations exceeding need-to-know**.

### Task 2 — Designing Minimal Contracts

Design at least four contracts:

- Appointment change notification event without sensitive notes.
- Projection for Reminder to fetch recipient/contact within the exact tenant and purpose.
- Billing output with a scoped payment reference and only truly necessary facts.
- Analytics projection with appropriate region/time granularity and small-group risk notes.

Explain the choice of **push snapshot vs. pull ID**, availability trade-offs, and behavior when data changes before Reminder sends the notice.

### Task 3 — Controlling Access and Derived Data

Describe how to:

1. Block user A from reading appointment B by ID.
2. Stop storing user bearer tokens in queues; use workload identity and scoped delegation if needed.
3. Bound `SearchService` indexing and queries by permissions, including counts/snippets.
4. Restrict data in AI Assistant prompts/tools/outputs/logs.
5. Restrict ACLs, retention, and read permissions for DLQs, data warehouse, and backups.
6. Protect presigned URLs as capabilities and prevent logging/spreading them.
7. Reconcile retention of copies after a user leaves a tenant or data is deleted.

### Task 4 — Test Plan

Write at least **12 negative tests** (field leak, event update adding fields, tenant A/B, role, cache collision, DLQ leak, log token, search notes, AI tool, signed URL, wrong-address fallback, runtime permissions) and **three positive tests** (valid reminder, accurate billing transaction, valid statistics). Add at least:

- Two fault tests when data owner or IdP/PDP is unavailable.
- Two property-based cases for field allowlists and tenant scoping.
- One copy-lifecycle test after offboarding.
- One performance test proving ID/pull does not cause fan-out that violates SLOs.

### Task 5 — Writing an ADR and Metrics

Compare at least three options: full events with consumer filtering; ID-only events; use-case projections with scoped pulls where needed. Record **owners, test evidence, migration cost, latency, effective permissions, residual risks**, and before/after measurable metrics.

### Self-Check Hints

A complete solution does not merely drop `internalNotes` from events; it also inspects all **copies, subscribe permissions, queries, logs, archives, and tools**. Reminder does not need visit reasons to send general reminders; Billing needs transaction-scoped payment data and should not use user bearer JWTs as service tokens; Analytics can use approved counts/labels rather than full rows; Search needs index/retrieval authz; AI needs input/output/tool boundaries.

If the solution replaces all payloads with `appointmentId`, prove the pull API enforces field/tenant authz, meets SLOs, and handles data mutations correctly. If keeping snapshots for accurate history, snapshots must have **consumer scope, lifetime, and restricted permissions**. Never trade security for a global cache containing "most recent" info.

## 26. Checklist for Evaluating Minimized Sharing Between Components

1. **What is the purpose of each data flow?** Who is the consumer, what action must it perform, and is there an owner?
2. **Do we know which fields are actually used?** Are we sending `SELECT *`, ORM entities, or full objects out of convenience?
3. **Are data labels and field classifications defined?** PII, tokens, payments, metadata, tenant labels, classification, source provenance?
4. **Do contracts use allowlists or blacklists?** Does adding an ORM field automatically cause APIs/events to emit extra data?
5. **Does each consumer hold properly scoped permissions?** Workload identity, service scope, actor, tenant, object, action, and purpose?
6. **Is sending payload, ID, or capability explicitly justified?** Have consistency, latency, revocation, and bearer risk been weighed?
7. **Are user bearer tokens or secrets passed across multiple hops?** Can token exchange/delegation or narrow workload identities be used?
8. **Is self-declared data treated as authority?** Do `isAdmin`, `approved`, `tenantId`, `signedUrl` have proper authority?
9. **Do API/GraphQL/RPC layers enforce field-level controls?** Can callers query extra sensitive fields via selectors/queries?
10. **Do brokers and DLQs hold excess data?** Are topic ACLs, producers, replay, retention, and debug tools reviewed?
11. **Do caches have real scope and ACLs?** Prefixes, TTL, Redis permissions, stale permissions, cache hit/miss, and cross-request context?
12. **Do logs, traces, and error sinks practice data minimization?** Are tokens, cookies, signed URLs, raw payloads, or high-cardinality labels recorded?
13. **Do analytics/warehouses need raw PII?** Can purpose-bound projections/aggregates and anti-inference policies be used?
14. **Do search indexes contain extra fields?** Do snippets, facets, counts, autocomplete, and index backups have appropriate permissions?
15. **Do AI/tools pull too much data?** Retrieval authz, prompts, tool parameters/outputs, logs, and provider boundaries?
16. **Are file exports and object storage secure?** Only needed columns, private-by-default, download PEP / scoped capabilities?
17. **Is derived data still treated as sensitive?** Are hashes, pseudonymization, embeddings, tokenization, and aggregates mistakenly treated as public?
18. **Do retention and deletion cover all copies?** Cache, DLQ, consumer stores, archives, backups, search, vendors?
19. **Is shared mutable state avoided across requests/jobs?** No bleed of tenant, recipient, credentials, or temp files?
20. **Are permission tests run with runtime credentials?** DB roles, RLS, IAM, KMS, bucket ACLs, broker grants, and control plane?
21. **Do source or policy failures fail secure?** Never returning full models, using wrong cached recipients, or creating side effects?
22. **Does minimizing sharing excessively increase fan-out or latency?** Are quotas, SLOs, availability, and snapshot correctness measured?
23. **Are there negative tests on actual wire bytes?** JSON/protobuf payloads, serializers, logs/DLQ, caches, file exports, and tool contexts?
24. **Are new fields and new consumers tested?** Do schema reviews/CI gates catch unapproved widening?
25. **Are final side effects inspected?** DB writes, jobs, emails, webhooks, public files, and audits even when the API returns errors?
26. **Are ADRs and re-review triggers recorded?** New data consumers/vendors, sensitive fields, CI/CD policies, incidents, risk or SLO changes?

## Key Takeaways

**Minimizing shared data between components** means **each party receives and retains only the information needed to perform an authorized task**, with the right permissions, purpose, and lifecycle. Do not pass full domain entities when only a status is needed, do not place bearer tokens into queues when narrow delegation mechanisms exist, and do not assume IDs, hashes, embeddings, or signed URLs are harmless by default. Treat APIs, events, caches, DLQs, logs, search, analytics, AI, backups, and file exports as **real data-sharing paths**. Use **field allowlists, use-case projections, verified tenant contexts, least privilege, retention, fail-secure design, and effective-permission testing**; balance copy reduction against consistency, latency, and operability. The goal is not merely shorter payloads, but **fewer places where sensitive information can be read or abused**, proven by contracts and architectural tests.
