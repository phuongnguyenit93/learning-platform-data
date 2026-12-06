# APIs for Products, Automation, and System Integration

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: one side publishes capabilities and usage rules, and the other calls according to those rules without needing to know all internal implementation details. The same API can serve end users in a product, automated jobs, and synchronization across independent systems. However, **different usage purposes lead to different requirements for data, response times, security, errors, and compatibility**.

This lesson belongs to the chapter **APIs as Communication Contracts Between Systems**. To keep a consistent running picture, suppose a retail business has an **inventory service** managing available stock and reservation requests. A shopping app needs to display stock, an internal job needs to aggregate reports, and an ERP system needs to track inventory movements. All three needs can use capabilities published by the inventory API.

## 1. An API Is a Capability Published Through a Contract

An API (*Application Programming Interface*) is an interface allowing one software component to use functions or data of another component. In system integration, we often speak of **HTTP APIs**: clients send requests and receive responses over the network. Yet the concept of a **contract** is broader than HTTP: it encompasses library calls, events, and other communication mechanisms.

A sufficiently clear API contract must help integrators answer:

| Question | What the Contract Must Describe |
| --- | --- |
| What can be done? | Resources, operations, invocation conditions, and business meaning. |
| Where and how to call? | URLs/endpoints, methods, headers, formats, and environments. |
| What information to send? | Request schemas, required fields, value limits, units of measure, and validation rules. |
| What is received? | Response schemas, status codes, data, error info, and business statuses. |
| What if a call fails? | Timeouts, retries, idempotency, result verification, and usage limits. |
| Who is allowed to call? | Identity mechanisms, access rights, data scope, and secret protection. |
| How can it change? | Versioning, compatibility policy, change notices, and endpoint lifecycle. |

Core roles:

- **API provider**: the team or system owning the capability and committing to the API's behavior.
- **API consumer**: the application, job, or other system calling the API.
- **Resource/business capability**: the subject represented by the API, such as `inventory` or `reservations`.
- **Contract**: the meaning and structure of exchanges that both sides can verify, document, and operate.

```mermaid
flowchart LR
    P["Sales application<br/>product experience"] --> A["Inventory API<br/>shared contract"]
    J["Reporting job<br/>automation"] --> A
    E["ERP<br/>system integration"] --> A
    A --> S["Inventory logic and data"]
```

The arrows show that all parties **use one capability**. That does not mean every caller uses the same token, receives the same amount of data, holds the same permissions, or calls at the same rate. The contract can apply distinct policies per caller audience.

## 2. Three API Usage Contexts

### 2.1. APIs for Products: Delivering User-Facing Features

In web/mobile applications, APIs bridge user interactions to system data and behavior. For example: a shopper opens a product page, checks stock, adds an item to the cart, and places an order.

```text
Customer
   |
   v
Web / mobile UI
   |
   v
Product backend / BFF (if present)
   |
   v
Inventory API: check stock, reserve stock
   |
   v
Inventory data / business logic
```

Distinctive traits:

- **Triggers** are typically user actions: opening a screen, searching, clicking "Place Order."
- **Latency** directly shapes user experience: users may see spinners, errors, or stale data.
- **Response data** should be sufficient for the active task, avoiding returning full internal records.
- **Access control** ties to the user or session context; the backend must check actual object permissions, not just token validity.
- **Error behavior** must be designed into the experience: user messaging, retry options, or disabling actions until status is determined.

For instance, a cart screen might display "5 items left" from an inventory read. Yet that figure is only a **point-in-time snapshot**. When the customer clicks order, the system must still check and reserve stock via a concurrency-controlled operation rather than trusting a count displayed seconds earlier.

In browser applications, never embed **service credentials** or system-wide secrets in frontend code. If an API inside an internal trust zone must be called, a backend/BFF can sit in between to enforce identity and data scope. Whether the frontend calls an API directly or through a backend is a product architecture and security decision.

### 2.2. APIs for Automation: Machines Performing Repetitive Tasks

Automation uses APIs to run tasks with little or no direct human intervention: nightly reports, bulk status updates, order reconciliation, low-stock alerts, and scheduled workflows.

```text
Scheduler or internal event
   |
   v
Automated job
   | 1. Call API with filters/pagination
   | 2. Process / aggregate / update data
   | 3. Save checkpoint
   v
Logs, reports, and outcome alerts
```

Unlike interactive products, a job may process thousands of items, run for a long duration, and be restarted. Therefore:

- **Machine identity**: use workload/service account permissions aligned with policy, manage credential lifecycles, and apply least privilege.
- **Pagination or batching**: avoid fetching an entire dataset in one huge request; use cursor/page pagination per the contract and rate limits.
- **Checkpoints**: persist processed progress for recovery; distinguish time-based markers from cursors and actual data ordering.
- **Safe re-execution**: jobs may rerun after failures, so updates must be designed idempotently or with deduplication mechanisms.
- **Limits and observability**: rate limits, backoff, timeouts, metrics for succeeded/failed records, and alerts when a job does not finish.

For example, a daily 02:00 job fetches all low-stock SKUs to generate a report. If it only reads the first page yet still reports success, that is a **silent automation failure**, even though the first HTTP request returned `200 OK`. The contract must specify pagination, and the job must confirm it traversed all relevant data.

### 2.3. APIs for System Integration: Coordinating Independent Systems

System integration arises when two or more applications participate in one business process: sales ↔ inventory ↔ payments ↔ shipping ↔ ERP/CRM. These systems are often **owned by different teams**, with different data models, deployment schedules, and availability profiles.

```mermaid
flowchart LR
    O["Sales system"] -->|"Stock reservation request"| W["Inventory system API"]
    W -->|"Inventory change event<br/>via webhook / event"| E["ERP system"]
    R["Reconciliation job"] -->|"Query changes"| W
    R -->|"Reconcile discrepancies"| E
```

Concerns that often outweigh raw HTTP syntax:

- **Data mapping**: the sales system's order ID and the warehouse's internal order ID are not necessarily identical; identifier relationships and data types must be specified.
- **Data ownership**: which system is the source of truth for inventory, payment status, or shipping address?
- **Consistency over time**: data across two systems may diverge temporarily; teams must decide how much lag is acceptable and how to reconcile.
- **Operational independence**: one side deploying, changing versions, or pausing cannot require all other sides to change simultaneously.
- **Tracing and error accountability**: when a record falls out of sync, teams must be able to pinpoint where the error happened, who owns it, and how to recover.

Good integration requires **clear cross-system data and behavioral rules**, beyond URLs and JSON. For example, does `quantity` mean *sellable*, *physically in warehouse*, or *net after reservations*? If two sides interpret it differently, both requests and responses can be "schema-valid" while creating business discrepancies.

### 2.4. Comparing the Three Contexts

| Criterion | Product | Automation | System Integration |
| --- | --- | --- | --- |
| Typical actor | End users via web/mobile/backend | Schedulers, workers, internal workflows | ERP, CRM, partner systems, peer services |
| Trigger | User action | Schedules, events, job queues | Business events, direct calls, scheduled syncs |
| Impact of slowness | Poor UX, users waiting | Delayed reports or job progress | Cross-system data drift, delayed cross-system business processes |
| Traffic profile | Many small requests, peak hours | Batch reads/writes, periodic bursts | Event-driven or steady cross-system traffic |
| Error requirements | User messaging and state handling | Bounded retries, checkpoints, alerts | Retries/reconciliation, deduplication, bilateral tracking |
| Security constraints | User identity and permissions | Workload identity, job scope | System/partner identity, authorization, and data boundaries |
| Change risk | Broken UI or features | Jobs silently misbehaving or halting | Broken compatibility across independently releasing parties |

These columns are **not mutually exclusive**. For instance, an integration reconciliation job is both automation and system integration; a product-facing API can simultaneously serve partners.

## 3. One API, Three Different Usage Patterns

Suppose the inventory service publishes the following capabilities (illustrative design):

| Capability | Endpoint/Interface | Purpose |
| --- | --- | --- |
| Read sellable stock | `GET /v1/inventory/{sku}?warehouseId={id}` | Product displays availability; job/ERP checks data. |
| List inventory records | `GET /v1/inventory?cursor={cursor}&limit={n}` | Job collects paginated data. |
| Request reservation | `POST /v1/reservations` | Sales backend creates a reservation after customer checkout. |
| Check reservation result | `GET /v1/reservations/{id}` | Caller tracks status and reconciles when responses are lost. |
| Change notifications | `inventory.changed` event webhook | ERP receives updates after changes are published. |

### 3.1. Product Checking Stock

```http
GET /v1/inventory/SKU-101?warehouseId=WH-HCM HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Accept: application/json
```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=5

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 5,
  "updatedAt": "2026-11-27T08:30:00Z"
}
```

Here `availableQuantity` is the **sellable quantity at the time the system returned the data**, and `updatedAt` is the data timestamp as defined by the API. `Cache-Control: private, max-age=5` is purely an **illustrative** caching policy, to be evaluated against sensitivity and staleness tolerance. The number 5 is not a promise that the item will still be available when the shopper clicks buy.

### 3.2. Product Reserving Stock via a Dedicated Operation

The application sends a request from its backend after verifying identity and ordering conditions:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-0042

{
  "externalOrderId": "checkout-0042",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Successful response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472

{
  "id": "res_8472",
  "externalOrderId": "checkout-0042",
  "status": "reserved"
}
```

The contract must clarify that `201` means **the reservation record was created** and `"reserved"` means **stock was reserved per business rules**, if that is the server's actual commitment. For asynchronous processing, an alternative design could return `202 Accepted` with an operation ID for polling progress; the two designs **do not share the same meaning**. When stock is insufficient, the system can return `409 Conflict` or another consistently defined status, with an error body identifying the conflict type.

`Idempotency-Key` only takes effect if the **server implements and publishes** deduplication handling. When a client times out after sending `POST`, it cannot conclude the operation failed; it must use a safe retry key or look up by business order ID.

### 3.3. Automated Job Reading Paginated Inventory

A reconciliation job must not assume `GET /v1/inventory` returns every SKU. The API can specify:

```http
GET /v1/inventory?limit=100 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <service-token>
Accept: application/json
```

```json
{
  "items": [
    {
      "sku": "SKU-101",
      "warehouseId": "WH-HCM",
      "availableQuantity": 3
    }
  ],
  "nextCursor": "cursor-next-page"
}
```

The job continues sending `GET /v1/inventory?cursor=cursor-next-page&limit=100` until `nextCursor` is `null` (per this example contract). Termination conditions, usage, and cursor expiration must be documented. **Paginating over a changing dataset** can produce duplicates or omissions unless the API supports snapshots or suitable ordering guarantees; pagination should not be assumed to guarantee point-in-time consistency.

A reliable job must persist progress, bound concurrency, handle `429`/`503` per policy, detect partial failures, and alert if data is incomplete. If even one page fails, the job must not declare the full report complete.

### 3.4. ERP Receiving Inventory Change Notifications

Instead of polling continuously, the ERP can receive **webhooks** if the inventory API supports them. This is an HTTP request **proactively sent by the inventory service to the registered ERP endpoint**, not a response to a prior lookup request.

```http
POST /integrations/warehouse/events HTTP/1.1
Host: erp.example
Content-Type: application/json
X-Event-Id: evt-4091
X-Webhook-Signature: <signature>

{
  "eventId": "evt-4091",
  "type": "inventory.changed",
  "occurredAt": "2026-11-27T08:31:10Z",
  "data": {
    "sku": "SKU-101",
    "warehouseId": "WH-HCM",
    "availableQuantity": 3
  }
}
```

The header names and schema above are **illustrative conventions** that must be documented explicitly in the webhook contract. The receiver should verify the signature and message freshness per agreed mechanisms, reject invalid payloads, **deduplicate using `eventId`**, and prepare for late or out-of-order events. Signatures alone do not prevent replay attacks without timestamp/nonce checks and deduplication.

The ERP can return `2xx` to acknowledge **receipt** as agreed; if it requires lengthy processing, it should persist the event to durable storage or an internal queue before acknowledging. The contract must clarify when the provider retries, how many times, how to query missed events, and how expirations are handled. Using webhooks **does not automatically provide an exactly-once guarantee**.

## 4. Choosing the Right Communication Pattern for the Need

Not every business step fits a synchronous HTTP request. The choice depends on how urgently a response is needed, data volume, fault tolerance, and desired consistency.

| Pattern | Suitable When | Considerations |
| --- | --- | --- |
| **Synchronous request–response** | UI needs immediate results; reading resources; short mutations. | Latency, timeouts, ambiguous network errors, peak load. |
| **Polling** | Tracking progress; infrequent changes; the other side does not push notifications. | Poll frequency, rate limits, detection lag, overhead. |
| **Webhook** | Provider wants to notify consumers of changes near real time. | Sender verification, deduplication, retries, out-of-order delivery, receiver endpoint availability. |
| **Queue / event broker** | Systems need load buffering, decoupled producer/consumer timing, multiple consumers. | Delivery semantics, replay, backlog monitoring, ordering, retention, and error handling. |
| **Scheduled batch/file** | Syncing large datasets or legacy systems oriented around batches. | Data freshness, reconciliation, file formats, rerun rules. |

An API can combine patterns: the client sends `POST` to create a job, the server returns `202 Accepted` and an ID; the client polls `GET` status or receives a webhook upon completion. If the server enqueues work, the response must promise only what the server has actually guaranteed—such as "accepted for processing" rather than asserting business completion.

```mermaid
sequenceDiagram
    participant U as Sales app
    participant A as Inventory API
    participant Q as Queue / background worker
    participant R as ERP
    participant J as Reconciliation job
    U->>A: POST /v1/reservations
    A-->>U: 201 Created (reserved successfully)
    A->>Q: Publish change after durable write
    Q->>R: inventory.changed (webhook / event)
    R-->>Q: Acknowledge message receipt
    J->>A: Periodically read data to reconcile
    A-->>J: Data pages / results
```

The diagram shows the intended behavior; ensuring **business state writes and event publication do not drift** requires proper implementation mechanisms (such as transactional outbox where appropriate). There is no atomic distributed transaction across the Internet simply because two sides share an API.

## 5. Designing Contracts for Diverse Consumers

### 5.1. Clarify Semantics Before Picking Endpoints

Before choosing paths and methods, answer in business terms:

- Is "inventory" physical quantity, sellable quantity, reserved, or in-transit?
- Does a reservation expire? When it expires, how is stock returned?
- Who owns `externalOrderId`? Is it globally unique or scoped per store?
- When quantities change, is the update across two systems considered immediate or subject to acceptable lag?

Two APIs can both return JSON with a `quantity` field yet mean different things. For integration, **accurate meaning** matters just as much as **valid format**.

### 5.2. Designing Stable Resources and Data

Name consistently (`/v1/inventory`, `/v1/reservations`), use HTTP methods per intent, and define data types and constraints. For timestamps, specify the time standard (e.g., UTC RFC 3339), precision, and meaning of the instant. For monetary amounts, eliminate currency and rounding ambiguity; for quantities, clarify units and whether decimals or integers only are supported.

Return enough data for the need; list endpoints require page limits, filters, and sort rules. If different consumers have sharply divergent needs, you can create specialized endpoints or a **Backend for Frontend (BFF)** layer to optimize the product while preserving a consistent core contract.

### 5.3. Defining Errors by the Action Consumers Must Take

| Scenario | Possible HTTP Code | Action to Clarify in the Contract |
| --- | --- | --- |
| Missing/invalid credentials | `401 Unauthorized` | Refresh credentials or prompt login. |
| Forbidden from accessing warehouse | `403 Forbidden` | Do not retry infinitely; request proper permissions. |
| Request fails schema | `400 Bad Request` or `422 Unprocessable Content` | Fix payload using validation details. |
| Reserving when stock is insufficient | `409 Conflict` (design example) | Refresh availability, ask customer to adjust quantity. |
| Calling too fast | `429 Too Many Requests` | Slow down, honor `Retry-After` if present. |
| Service temporarily unavailable | `503 Service Unavailable` | Retry with limits if safe, or defer task. |
| Connection lost after sending create request | No HTTP response | Look up outcome or retry with deduplication; do not assume server rolled back. |

An HTTP status code alone does not dictate how to handle every business error. The **error body** should carry a stable error code and clear message; if using Problem Details (RFC 9457), publish error schemas and types. Avoid exposing stack traces, credentials, or sensitive data in error bodies.

### 5.4. Security by Identity and Role

A multi-purpose API typically serves **multiple permission profiles**:

- The sales app may only query warehouses/regions within its scope and request reservations per business rights.
- A reporting job may hold **broad read privileges** without write permissions.
- A partner ERP may only receive events, check status, or call expressly permitted endpoints.

TLS protects transport when properly configured; OAuth 2.0/JWT, mTLS, API keys, or other schemes are authentication choices depending on the system. **Having a valid identity does not mean permission to view every resource**. Every request must authorize access to the specific object. Store secrets in a secret manager or equivalent protection; never place tokens in URLs, logs, or public frontends.

### 5.5. Staying Stable When Parties Deploy Independently

A "small" provider change can break many consumers:

| Change | Potential Impact |
| --- | --- |
| Rename `availableQuantity` to `quantity` | Old consumers fail to read the expected field. |
| Change type from number to string | Client parsers or calculations may break. |
| Turn an optional field into required | Requests from old jobs/partners get rejected. |
| Change the meaning of `"reserved"` | Consumers parse it fine yet make wrong business decisions. |
| Add a response field | Usually fine for clients ignoring unknown fields, yet strict-schema clients may break. |
| Change pagination algorithm or cursor meaning | Automated tasks may skip or duplicate records. |

Versioning (`/v1` or another mechanism) helps govern contracts, yet **version numbering does not guarantee compatibility on its own**. You need release and deprecation policies, contract tests, request/response examples, changelogs, and coordination with key consumers. Using OpenAPI to describe HTTP APIs assists with documentation and schema testing; rules like uniqueness, retries, business states, and permissions still must be spelled out beyond data types.

### 5.6. Performance and Operations Are Part of the Contract

Publish practical limits: request/response size caps, maximum `limit`, rate limits/quotas, recommended timeouts, caching policies, retries, and incident contacts. Also monitor **latency, error rates, throughput, retry counts, and business outcomes**, since a job can receive all `2xx` responses yet miss data due to incomplete pagination.

For cross-system troubleshooting, propagate **request IDs/correlation IDs** and trace context (`traceparent` per W3C Trace Context where applicable), and log safely. These identifiers should be standardized and never used as proof of caller authentication.

## 6. Process for Choosing API Design by Goal

A sequence of questions helps prevent building endpoints just because "we need an API":

1. **State the business outcome**: who needs to do what, which data counts as authoritative, and which system owns it?
2. **Identify consumers and cadence**: is a user waiting, a job running on schedule, or a partner syncing continuously?
3. **Select synchronicity level**: is immediate completion confirmation needed, background acceptance, status polling, or event emission?
4. **Define the contract**: resources, methods, requests/responses, schemas, errors, permissions, pagination, and versioning.
5. **Identify failure modes**: network timeouts, duplicate receives, duplicate sends, late events, conflicting data, partial job failures.
6. **Align on operational limits**: timeouts, rate limits, backoff, caching, update lag, monitoring, and reconciliation.
7. **Validate across real consumers**: simulate user flows, test job failure recovery, and run compatibility tests with integrated systems.

In particular, before allowing a consumer to retry `POST`, understand the **consequences of duplicate delivery**. Before letting a consumer trust webhook data, specify **authenticity, duplicate/out-of-order possibility, and reconciliation**. Before altering a schema, know which consumers depend on existing fields.

## 7. Applied Exercises: Choosing APIs for Three Scenarios

**Scenario 1: A shopper opens a product page and needs to know if it is in stock.**

Suggestion: use a fast inventory-read endpoint returning enough fields to display. Consider short caching and note it is a snapshot. At checkout, use a concurrency-controlled reservation endpoint rather than relying solely on the earlier snapshot.

**Scenario 2: A nightly inventory aggregation job must process over 100,000 SKUs.**

Suggestion: use bounded pagination/batching, workload-scoped read permissions, checkpoints, metrics, and alerts. Design consistent reads while data mutates during scanning; respect rate limits and recover from errors.

**Scenario 3: The ERP needs updates immediately when inventory changes and must tolerate 15-minute outages.**

Suggestion: consider webhooks/events for near-real-time delivery, paired with retries, signature verification, deduplication, durable persistence before acknowledgment, and a reconciliation flow to backfill missed events. "Tolerating a 15-minute outage" must translate into retention window/retry count requirements and acceptable sync lag.

**Comprehension check:** an API returns `200 OK` when a job reads the first page, yet the report misses 40% of SKUs. Is this an HTTP issue or a contract-usage issue? **Answer:** the first HTTP request succeeded, yet the job may have failed to follow `nextCursor`, or data mutated during pagination. Check the pagination contract, job logic, and consistency rules rather than looking solely at status `200`.

## Key Takeaways

An API serves as a **stable exchange contract** between provider and consumer. For **products**, it enables user features and experiences. For **automation**, it enables machines to execute repetitive tasks safely. For **system integration**, it enables independent applications to coordinate data and workflows despite differing owners and operating schedules.

The common design principle is to **publish accurate business semantics and failure behavior**; then tailor communication patterns, access permissions, pagination, performance, retries, observability, and versioning to each consumer's needs. When these parts are explicit, an API becomes a durable reusable capability without forcing every system to know each other's implementation details.
