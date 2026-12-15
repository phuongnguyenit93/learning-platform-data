# Minimization at Runtime

> **Chapter:** Minimization Concepts  
> **Topic:** Enforcing the data minimization principle while the application is running: inputs, in-memory processing, inter-service transmission, caches, logs, queues, and operationally generated data.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **designing to collect less data** from **actually processing and transmitting only necessary data at runtime**.
2. Determine which data needs to traverse each execution step, by purpose, role, granularity, and timing.
3. Design minimization checkpoints at APIs, services, message brokers, caches, and observability systems.
4. Identify unintended copies in logs, traces, exceptions, memory, retries, dead-letter queues, and test environments.
5. Verify minimization policies in daily operations using data contracts, tests, and appropriate observational evidence.

## 1. What Is Minimization at Runtime?

**Runtime** is when software executes a request or job: receiving data, checking permissions, reading databases, computing, calling other services, emitting events, returning results, and recording operational traces.

**Runtime data minimization** means applying the principle of using **only adequate, relevant, and necessary data** at **each actual processing step**. A form with few fields does not guarantee the system is minimal: services can still read full profiles, pass entire customer objects to other services, write requests to logs, or cache copies for too long.

For example: an order-total calculation task only needs line items, quantities, prices, and relevant pricing rules. If the service also fetches birth date, address, and avatar simply because an ORM loads the entire `Customer` object, runtime query and data-scope design needs review.

Runtime minimization asks four questions at every stage:

- **For what?** What is the specific processing purpose?
- **What is needed?** What minimal fields, record count, and granularity still yield accurate results?
- **Who receives it?** Which components and roles are permitted to process that data?
- **How long does it exist?** How long does data stay in memory, queues, logs, caches, or other stores, and when must it be removed or reduced?

### 1.1. Relationship to Data Classification

Necessity and sensitivity are two distinct properties:

| Question | Example | Design Decision |
| --- | --- | --- |
| Is the field needed for this task? | Address for home delivery | Fetch and forward only when creating a delivery request. |
| How sensitive is the field? | Personal address and contact number | Restrict permissions, protect transit, limit logging. |
| Which representation suffices? | Zone-pricing service only needs zone code | Pass zone code instead of full address. |
| When is the raw value needed? | Carrier needs drop-off point during delivery | Provide only during the permitted phase; do not copy into statistical reports. |

If a field is unnecessary, the first solution is **do not pass it through that stage**. If the field is genuinely needed, apply sensitivity labels and appropriate controls. Additional masking, encryption, or authorization does not turn excess collection into necessary data.

## 2. Viewing Runtime as a Chain of Data Boundaries

A business operation can traverse many places, each with different data needs:

```mermaid
flowchart LR
    U[User] --> A[API: validate input]
    A --> B[Service: data needed for processing]
    B --> C[(Database)]
    B --> D[Partner API: trimmed payload]
    B --> E[Event: data recipient needs]
    B --> O[Logs / traces / metrics: filtered diagnostics]
    E --> W[Workers and dead-letter queues]
    D --> R[Result / status]
    W --> R
    R --> U
```

At each arrow, check **which fields are transmitted**, **where data might be replicated**, **in what context the recipient processes it**, and **when need ends**. Calling something "internal" is no reason to pass every field: applications, libraries, workers, shipping providers, APM tools, and log collectors can have vastly different access scopes.

Common runtime checkpoints:

| Execution Point | Common Drift | Minimization Approach |
| --- | --- | --- |
| HTTP/gRPC ingress | Accepting excess payloads or JSON with out-of-contract fields | Explicit schemas/DTOs, reject unsupported fields, limit payload size. |
| DB/ORM queries | Loading full entities and relations when few attributes are needed | Projections, column selection, scoped queries, and result limits. |
| Service processing | Sharing multi-field objects across all functions | Pass task-specific structs, limit reference lifetimes. |
| HTTP/gRPC egress | Serializing raw entities or forwarding inbound requests | Build payloads from allowlisted fields matching recipient contracts. |
| Events/queues | Pushing profile copies into every event and retry | Dedicated event schemas, send references/statuses only when sufficient. |
| Caches | Caching whole objects with overly long default TTLs | Cache needed outcomes, set purpose-aligned TTLs and access policies. |
| Logs/traces/metrics | Writing request bodies, headers, exceptions containing PII | Pre-write filtering rules, disable default payload capture, low-detail metric labels. |
| Debugging tools | Heap dumps, debug snapshots, replays storing real data | Control generation, access, retention, and copy handling processes. |

## 3. Deciding Minimum Data Levels per Task

There is no single "minimal" payload for every system. Identify the purpose *right at execution time*, then trim data to the scope sufficient to finish that job.

### 3.1. From Purpose to Field Set

Suppose an e-commerce platform has three operations:

| Runtime Task | Output to Produce | Potentially Sufficient Data | Data Not to Forward Automatically |
| --- | --- | --- | --- |
| Estimate shipping fee by zone | Fee amount | Zone code, parcel type, weight, pricing rules | Recipient full name, phone, date of birth |
| Book delivery trip | Valid delivery request | Reference code, recipient, destination, needed parcel traits; contact channel if carrier needs it | Full purchase profile, browsing history |
| Display order status | Delivery status for authorized viewer | Order ID, status, relevant timestamps | Full address and recipient contact info in every response |

Minimization must pair with **adequacy**: if selecting a delivery method requires the driver to have an extra detail, define the condition and timing for that field. Do not make extra fields mandatory in all cases just because exceptions occasionally occur.

### 3.2. Minimizing by Quantity, Granularity, and Time

Minimization does not stop at dropping columns:

- **By attribute:** only fields used in the current calculation or decision.
- **By record count:** only orders the user is authorized to access within the needed timeframe; paginate/limit per page.
- **By granularity:** zone code instead of street address; eligibility flag instead of birth date when trustworthy and compliant.
- **By timing:** ask for delivery address when selecting home delivery; do not ask when merely browsing product catalogs.
- **By recipient:** reporting services need aggregated stats; shipping partners need per-order delivery info.
- **By lifespan:** retain data in caches, messages, or logs only with a concrete rationale and expiration.

Pseudonymous IDs, tokens, and hashed values can still be linked back to an individual. Never treat them as anonymous by default when deciding access permissions or retention periods.

## 4. Applying at Data Ingress

### 4.1. Purpose-Driven Input Contracts

For an endpoint `POST /shipping-quotes`, sufficient input can be:

```json
{
  "destinationRegion": "VN-HCM",
  "parcel": {
    "weightGrams": 900,
    "sizeClass": "SMALL"
  }
}
```

This endpoint only quotes by region, so recipient name and phone number are absent from the contract. If a client sends an extra `customerProfile`, the backend must **reject or handle it per explicit rules**, preventing accidental forwarding and persistence of out-of-purpose fields. Having the client omit a field from the UI is not enough: enforcement must happen server-side as well.

At ingress, implement:

1. **Input field allowlist:** specify processed fields, mandatory/conditional rules, sizes, and data types.
2. **Business-aligned validation:** require necessary info without collecting extras for developer convenience.
3. **Authorization checks:** restrict data callers may supply or view; never trust arbitrary `userId` values in request bodies.
4. **Size/batch limits:** prevent sending large data blocks unrelated to the task.
5. **Restrained error handling:** error responses name the violated field/constraint without echoing full payloads containing personal data.

Example appropriate error message: `destinationRegion is required`. Avoid returning a copy of the entire request in `error.details`.

### 4.2. Avoiding Sensitive Data in URLs

Query strings commonly land in proxy access logs, browser histories, analytics tools, and monitoring systems. Do not place personal addresses, ID numbers, auth tokens, or sensitive info directly in URLs unless genuinely required. Moving data to the request body is **not automatically safe either**: you must still control whether applications and middleware log bodies.

## 5. Minimization in Processing and Queries

### 5.1. Query Only Needed Values

How queries are written directly affects how much data enters application memory:

```sql
-- Task: compute shipping fee by zone code and parcel.
SELECT destination_region, parcel_weight_grams, size_class
FROM pending_shipments
WHERE shipment_id = :shipment_id;
```

This query expresses intent far better than `SELECT *`. With ORMs, use DTO projections or select explicit attributes; also review lazy/eager loading to prevent pulling unnecessary relations. When multiple records are needed, paginate/bound by business scope and caller permissions.

A query selecting few columns **does not prove system-wide minimization** if those columns later end up stored in logs, caches, or other copies.

### 5.2. Create Dedicated Data Structures per Purpose

Java example, assuming `Order` has been loaded from the data store under valid authorization:

```java
// DTO carrying only data sufficient for zone-based quoting.
record ShippingQuoteInput(
    String destinationRegion,
    int weightGrams,
    String sizeClass
) {}

ShippingQuoteInput forQuote(Order order) {
    return new ShippingQuoteInput(
        order.destinationRegion(),
        order.parcelWeightGrams(),
        order.sizeClass()
    );
}

// Compute fee using quoteInput, without passing full Order/Customer.
```

This is the **purpose-specific projection** pattern. In real implementations, prefer querying those fields directly rather than loading `Order` with all its relations and trimming afterward. Never serialize persistence entities directly to public APIs; entities may gain extra columns after a future schema change.

For "conditional" data, evaluate the actual need at runtime. For example, include a contact number in a shipping request only when the carrier and valid delivery option require it; when unneeded, **omit it from the payload** rather than sending `null` and keeping purposeless data paths alive.

### 5.3. Lifecycle in Memory

Objects, strings, buffers, and temporary variables can outlive intent due to lingering references, work queues, internal caches, or garbage collection delays. For sensitive data:

- Avoid storing in global variables, singletons, sessions, or long-lived contexts when needed only for a single task.
- Do not retain raw copies after producing a result or lower-granularity representation, unless another valid need exists.
- Avoid putting sensitive values into `toString()`, exception messages, thread names, and long-lived closures/callbacks.
- For secret keys or clearable byte buffers, apply clearing mechanisms suited to the platform and libraries in use.

**Technical limitation:** dropping references or invoking the garbage collector does not guarantee data is immediately wiped from RAM, swap, heap dumps, or immutable copies. Where strong secret protection is required, design memory boundaries and APIs that minimize copies, limit lifetimes, and apply platform memory controls. Never claim "RAM wiped" merely by assigning variables to `null`.

## 6. Minimization in Inter-Service Transmission (Egress)

### 6.1. Designing Payloads for Recipients

An internal service may hold customer profiles, yet a shipping provider only needs fields for delivering a specific parcel.

```json
{
  "orderRef": "ORDER-DEMO-001",
  "recipient": {
    "displayName": "Nguoi Nhan Mau",
    "deliveryAddress": "Dia chi giao hang gia lap"
  },
  "parcel": {
    "sizeClass": "SMALL"
  }
}
```

If the delivery flow genuinely requires calling the recipient, add `recipient.contact` only in defined and authorized cases. Payloads should never contain ID numbers, purchase history, or the full `Customer` object.

Inspect **responses** from partners as well: if only a tracking ID and status are needed, avoid persisting entire responses containing extra data. Receiving extra fields from a vendor does not create a new usage purpose for the application.

### 6.2. Context Propagated Across Services

Distributed systems frequently forward `traceId`, `correlationId`, authorization claims, and request context values. A common mistake is putting full names, emails, phone numbers, addresses, or session tokens into tracing baggage, gRPC metadata, or message headers. These values can traverse many systems beyond intended boundaries.

Use correlation identifiers without direct personal info whenever possible; still govern access permissions because correlation IDs can link back to a person or transaction. Pass only needed claims/permissions—never forward full identity objects or tokens to services that do not need them.

## 7. Minimization in Queues and Asynchronous Processing

Once a request finishes, it can leave data behind in message brokers, retry queues, dead-letter queues (DLQs), queue monitors, or replay tools.

### 7.1. Status Events, Not Profile Copies

Instead of events carrying entire customers:

```json
{
  "eventType": "ShipmentStatusChanged",
  "orderRef": "ORDER-DEMO-001",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-01-01T08:00:00Z"
}
```

Workers receiving events that need extra details fetch **the exact authorized subset of fields** from the owning service after verifying permissions and need. Sending only reference IDs cuts duplication, yet increases query traffic, network dependencies, and mis-access risk; evaluate against purpose, availability, and event lifespan. Never treat "just send IDs" as an automatic cure-all for every event.

### 7.2. Retries and DLQs Can Extend Data Retention

- Configure **retention/TTL** for messages, results, and DLQs per business need; distinguish message TTL from broker log and backup retention.
- Review retry counts, backoff intervals, message deduplication, and queue read permissions.
- Do not attach raw inbound requests or stack traces with sensitive payloads to error messages when concise diagnostic info suffices.
- When moving messages to replay stores, re-verify purpose, field set, and retention; replay does not automatically authorize restoring expired or restricted data.
- Ensure workers do not log extra details on every retry attempt.

## 8. Caches, Sessions, and Runtime-Generated Data

### 8.1. Output-Minimal Caching

If caching is used to store shipping fees, cache `{region, parcelClass, price, expiry}` or a corresponding technical key rather than the entire order profile.

Verify:

| Attribute | Control Question |
| --- | --- |
| Cache key | Could the key accidentally contain email, phone, address, or tokens? |
| Cached value | Does it hold fields beyond the fast-read purpose? |
| TTL | How long does the value remain valid and necessary? |
| Scope | Could a shared cache leak data across tenants/users? |
| Invalidation | When source data is edited, revoked, or deleted, how is the cache handled? |
| Copies | Does the cache persist to disk, snapshot, or replicate to other nodes? |

TTL reduces persistence duration, yet **does not replace** deletion policies when an early invalidation event occurs. Cache eviction also does not guarantee bytes disappear instantly from snapshots, replicas, or backups.

### 8.2. Login Sessions and Session State

Do not store whole profiles, payment details, or private content inside cookies and sessions just because session identification is needed. Keep only necessary state/claim references, set appropriate expiration, and control value scope and paths across gateways, session stores, and telemetry. Technically protected cookies can still constitute personal data and must be minimized.

## 9. Logs, Traces, Metrics, and Error Handling

This is often where data "leaks" out of the primary design due to logging triggered by frameworks, middleware, HTTP libraries, APM agents, or debug configs.

### 9.1. Logging for Diagnostic Needs

When a shipping service call fails, logs typically only need: operation name, timestamp, correlation ID, partner code, error category, status, and duration. Avoid writing full request bodies, recipient addresses, or phone numbers to every log line.

```json
{
  "event": "shipping.create.failed",
  "correlationId": "CORR-DEMO-17",
  "carrierCode": "CARRIER_A",
  "errorCategory": "TIMEOUT",
  "retryable": true
}
```

If special investigation is required, define a controlled supplemental data access procedure instead of enabling raw payload logging for all users. Correlation IDs still need access restrictions because they can trace back to orders.

### 9.2. Commonly Overlooked Places

| Source | Data That Can Leak | Mitigation |
| --- | --- | --- |
| HTTP access logs / reverse proxies | URLs, query strings, sometimes headers | Strip or redact sensitive fields before writing. |
| Request/response logging interceptors | Bodies, tokens, addresses, emails | Disable body capture by default; allowlist safe fields. |
| Exceptions and stack traces | Error message strings embedding input data | Do not put raw input in exceptions; standardize error codes. |
| Distributed tracing | Baggage, span attributes, user tags | Use bounded attributes; never add PII to tags. |
| Metrics | Emails or individual IDs as labels | Use low-cardinality labels like status/error group; prevent cardinality explosion and leakage. |
| Crash reports / heap dumps | Snapshots holding in-memory objects | Restrict generation, encrypt/control access, limit retention, enforce deletion. |
| Third-party logs | Data shipped by SDKs/APM | Audit capture configs, field filtering, and destinations. |

### 9.3. Filter Before Data Leaves the Application

Prefer **never generating** logs with excess data. If structured logs must be collected from multiple sources, filter at the logger/interceptor before shipping to collectors. Applying masking only inside the log-viewer UI is too late once raw values have already been sent to multiple destinations.

Design-level illustration:

```text
emitOperationalLog({
  event: "shipping.create.failed",
  correlationId: request.correlationId,
  errorCategory: classify(error),
  retryable: isRetryable(error)
})
// Do NOT: log(request), log(customer), log(error.rawResponseBody)
```

**Note:** regex masking at the end of a pipeline easily misses variants, nested data, or new formats. A log schema with an allowlisted field set is usually easier to govern. When partial masked values are permitted, ensure the remaining portion actually suffices for diagnostics.

## 10. Minimization in Error Handling, Retries, and Incident Observability

Error paths often diverge from success paths and need dedicated controls:

1. **Validation errors:** return error codes and field names needing correction, without echoing back entire submitted payloads.
2. **Partner timeouts:** store request ID, error type, retry status; do not log raw requests/responses by default "just in case."
3. **DLQs:** restrict fields, access permissions, retention, and reprocessed data.
4. **Temporary debugging:** specify who can enable it, which fields can be collected, activation duration, and shutoff point; verify configs post-incident.
5. **Crash/heap dumps:** treat as sensitive copies if holding real data; never auto-upload to broadly shared systems.

When an incident needs specialized diagnostics, define the specific investigation purpose, data scope, and authorized personnel, then revoke access and retention when the work concludes.

## 11. Minimization for Testing and Non-Production Environments

Runtimes in development, staging, automated tests, or demos also process data. Real data entering these environments can be printed to consoles, saved in CI artifacts, snapshots, screen recordings, or test dumps.

Prefer **synthetic/dummy datasets** that adequately represent business logic: fake addresses, fake orders, and intentionally crafted edge cases. If a valid need requires using real copies, carefully assess scope, reduce identifiability, restrict access, protect storage, and enforce deletion deadlines; simply replacing names does not guarantee anonymity when other attributes still combine to identify individuals.

Functional tests should also verify that the system **does not emit excess data**:

```text
Given: zone-based fee calculation task
When: application calls the quoting service
Then:
  - request contains only region and required parcel parameters
  - no name, phone, birthDate, fullCustomerProfile present
  - logs/tracing contain no recipient details
  - state/cache retains only quote result and appropriate TTL
```

Test both success and failure paths, especially with debug enabled, retries firing, or events emitted.

## 12. Enforcing Policies at Runtime: Defense Layers

A documented policy is weak without consistent enforcement mechanisms. Coordinated defense layers can be designed as follows:

| Layer | Mechanism | Check Example |
| --- | --- | --- |
| **Data contracts** | DTO/schema allowlists, version checks | Adding a new field to an event requires a purpose review. |
| **Query paths** | Projections and query scoping | Pricing service never loads buyer identity tables. |
| **Authorization** | Resource- and purpose-based checks | Worker cannot read orders from another tenant. |
| **Egress boundaries** | Explicit mapping, header/context filtering | Partner payloads contain no out-of-contract fields. |
| **Operational copies** | Schema-based loggers, cache TTLs, DLQ retention | No PII emitted to logs when exceptions occur. |
| **Lifecycle** | Delete or reduce granularity when purpose ends | Upon order completion, lower privileges and process related copies per policy. |
| **Change monitoring** | Re-evaluate on new fields, partners, pipelines, features | Alert when schemas begin carrying new attributes. |

Sensitivity classification and labeling can aid controls, yet labels do not automatically persist when data is transformed, concatenated, or copied via APIs. For systems supporting data classification/lineage or taint tracking, verify label propagation rules; never rely on labels alone in place of payload design and authorization.

### 12.1. Invariant Rules Worth Testing

For example:

- Quoting service **never receives** full name, phone number, or detailed address when zone code suffices.
- Shipping service **only receives** info to deliver the exact order in an active processing state.
- Order status responses **never return** recipient profiles to roles that do not need to view them.
- Logs and traces for these endpoints **never contain** bodies, tokens, or direct identifiers.
- When data expires, the system has workflows to handle caches, messages, logs, and backups within applicable scope.

These rules can become contract tests, integration tests, configuration reviews, and periodic audits. Avoid running tests with real personal data when synthetic datasets prove the target behavior.

## 13. Process for Reviewing a Live Execution Path

When designing or reviewing an endpoint, job, or event, follow this sequence:

1. **Select one task and purpose:** e.g., "calculate shipping fee for current cart."
2. **Map the data path:** identify ingress, DB, in-memory processing, involved services, egress, events, and observability.
3. **List target outputs:** including accuracy, exceptions, traceability needs, and related obligations.
4. **Build a stage-by-stage data matrix:** for each field, record source, destination, purpose, representation, sensitivity, and lifespan.
5. **Try removing items:** if a field, record count, or granularity level is unneeded for the output, cut it as close to the source as possible.
6. **Review exceptions:** specify when supplemental data may be added and who decides; do not turn exception needs into system-wide defaults.
7. **Check copies:** logs, metrics, traces, caches, retries, DLQs, exports, debugging, backups, and test environments.
8. **Set controls and test criteria:** schemas, DTOs, permissions, TTLs, log policies, and tests for success/error paths.
9. **Re-evaluate on change:** triggers include adding fields, changing partners, upgrading libraries, enabling APM, opening new purposes, and deploying new pipelines.

Suggested inventory matrix:

| Field / Data Group | Usage Step | Purpose and Recipients | Minimum Granularity | Lifespan / Termination |
| --- | --- | --- | --- | --- |
| `destination_region` | Quoting | Pricing service | Zone code | Per quote/cache validity window. |
| `delivery_address` | Creating shipment | Authorized delivery service and partner | Address sufficient for delivery | Per delivery workflow and applicable obligations. |
| `correlation_id` | Diagnostics | Authorized logging/tracing | Reference ID without direct PII | Per log/trace policy. |
| `shipment_status` | Notification | Relevant client/worker | Order status and needed timestamp | Per processing/notification lifecycle. |

Timeframes in the table must be specified via system policies—never copy one generic value across all data types.

## 14. Practical Scenario

An endpoint `POST /delivery/quote` accepts `customerProfile`, `paymentCard`, `deliveryAddress`, and `parcel`. The service loads the full order and customer, forwards all data to the quoting provider, writes raw requests/responses to debug logs, caches the result alongside the customer profile for 30 days, and emits an event with all attributes "for easy future use."

**Requirement:** Adjust the execution path to calculate shipping fees by zone and parcel info while supporting error investigation without maintaining excess copies.

**Solution approach:**

1. Confirm the quoting provider only needs destination zone and parcel specs. If a rate table needs extra detail, document the exact condition before expanding the contract.
2. Narrow input to `destinationRegion` and parcel parameters actually used in pricing. Do not accept payment info or buyer profiles on the quoting endpoint.
3. Have the service query only needed projections; build a dedicated quote DTO instead of serializing entities.
4. Egress forwards only quoting info. When the partner returns excess data, keep only quote ID, amount, validity, and needed error codes.
5. Log event, correlation ID, and error category; disable capturing raw bodies, tokens, and identifiers. Audit interceptors, proxies, and APM.
6. Cache quote outcomes for a duration matching price validity; do not cache `customerProfile`. Emitted events carry only enough info for known consumers, or references when appropriate.
7. Write tests for input/output contracts, failure paths, traces/logs, caches, and events. Re-check when adding new delivery methods or partners.

**Self-check questions:**

- When does a quoting service need an exact address instead of a zone code? How do you restrict the extra field strictly to that case?
- If customer data was removed from the request yet APM still stores raw payloads, is the system minimized at runtime?
- Is an event containing only `customerId` always lower-risk than one containing business attributes? How should lookup permissions, linkability, and consumer needs be weighed?
- Does cache TTL expiration guarantee information disappears simultaneously from snapshots, replicas, and backups?

## 15. Key Takeaways

**Minimization at runtime** requires controlling the data **actually traversing and generated at** every execution boundary—not just fields on a form or columns in a database table. Always define the purpose, fetch only sufficient detail, bound recipients, curb copies, and design lifespans upfront.

A sound execution path must prove three things: **tasks still operate accurately with only necessary data**; **secondary paths like logs, caches, events, and errors do not expand collection beyond purpose**; and **access permissions, sensitivity classification, retention, deletion, and copies** are governed across the entire lifecycle.
