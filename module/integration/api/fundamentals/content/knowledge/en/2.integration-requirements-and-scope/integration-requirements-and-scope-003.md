# Defining Business Boundaries and Authoritative Data Systems

## 1. Why Define Boundaries Before Designing an API?

An e-commerce company operates multiple systems: CRM stores customer info, OMS manages orders, WMS manages warehouse operations, a payment system records transactions, and a mobile app serves buyers. When the app needs to display an order along with payment status, inventory, and delivery address, the first question is often "Which endpoint should we call?" However, without answering **which data belongs to which system** and **who has the authority to change it**, APIs quickly turn into a tangle of cross-writes, conflicting copies, and scattered business rules.

For example: OMS is designed to manage the order lifecycle, yet a CRM API allows updating `orders.status` directly. When CRM flips an order to `SHIPPED` before WMS has confirmed outbound dispatch, systems display conflicting statuses; nobody knows which value is trustworthy for resolving customer claims.

Therefore, before defining HTTP paths, JSON structures, or error codes, the integration team must establish:

1. **Business boundaries:** which rules and decisions is each domain responsible for?
2. **Authoritative systems:** which system establishes the official value of each piece of data at each stage?
3. **Read and write permissions:** who may request an action, who validates rules, and who executes changes?
4. **Integration contracts:** what facts and actions does the API exchange; how are errors, latency, synchronization, and compatibility handled?

This lesson sits in the **defining integration requirements and contract scope** track of `INTEGRATION_API_FUNDAMENTALS`: building a foundation that treats APIs as communication contracts between systems while weighing security, reliability, performance, and real usage needs. After this lesson, learners can construct business boundary maps, build data-ownership matrices, distinguish source records from read replicas, and translate those decisions into API contracts with clear accountability.

## 2. Distinguishing Business Boundaries, Technical Boundaries, and Owning Systems

### 2.1. Business Boundaries Are About Responsibilities and Rules

A **business boundary** defines the set of concepts, rules, and decisions a business unit is accountable for. In Domain-Driven Design, a *bounded context* delineates a model and language that maintain consistent meaning within a specific scope. Not every bounded context must correspond to one microservice, one database, or one team.

For example, the word "status" carries different meanings across contexts:

- **Order Management:** `CREATED`, `CONFIRMED`, `CANCELLED` represent the commercial lifecycle of an order.
- **Payments:** `AUTHORIZED`, `CAPTURED`, `REFUNDED` describe financial transactions.
- **Fulfillment:** `PICKED`, `PACKED`, `HANDED_OVER` describe goods preparation.
- **Delivery:** `IN_TRANSIT`, `DELIVERED`, `FAILED_DELIVERY` describe physical transport.

Having a `status` field in every system does not mean they share one state machine. Merging everything into a single `orders.status` editable by multiple systems strips the contract of meaning. Good design keeps statuses scoped by context and then defines how to aggregate them into user-facing views.

### 2.2. Technical Boundaries Do Not Automatically Determine Data Ownership

One service may implement multiple functions of the same domain; one domain may span multiple services; one database may hold schemas from different domains. **Business ownership cannot be inferred solely from storage location, table names, or URL paths.**

For instance, an analytics data warehouse holds copies of orders from OMS. Storing the data physically does not grant the warehouse authority to modify order statuses in OMS. Conversely, a legacy system may currently house historical data for several domains; authority must be clarified per object and field before splitting systems.

### 2.3. Four Commonly Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Business owner** | Role/team deciding data policies and rules | Finance owns rules for recording payments. |
| **System of record** | System maintaining the official record within an agreed scope | Payment ledger stores official financial transaction records. |
| **Authoritative source** | Source recognized by all parties as deciding the true value of a fact | OMS decides order cancellation status; WMS decides actual physical stock. |
| **Read model/replica/cache** | Copy used for querying, search, reporting, or speeding up reads | Search index holds product names and prices synced from Catalog. |

In many cases, the system of record and authoritative source are the same system, though not every decision is that simple. An order may preserve a *snapshot* of the shipping address at order placement, while CRM is the authoritative source for the **current contact address**. Two differing values are not automatically a sync bug: they describe two distinct business facts. You must define the fact, effective timestamp, and usage purpose before labeling something the "source of truth."

## 3. Discovering Boundaries from Business Behavior, Not Database Tables

To uncover boundaries, pick a concrete business flow and ask **who actually holds decision-making authority** at each step. Take a purchasing flow:

```mermaid
flowchart LR
    A[Buyer places order] --> B[OMS accepts order]
    B --> C[Inventory confirms availability]
    B --> D[Payments processes payment]
    C --> E[Fulfillment prepares goods]
    D --> B
    E --> F[Delivery ships order]
    F --> B
```

The diagram shows interactions at a business level without prescribing protocols. The arrow from Payments back to OMS could be an API response or an event depending on requirements; what matters is that **Payments decides the financial transaction outcome, and OMS uses that outcome to decide the next step of the order**.

During discovery, work through these steps:

1. **List business capabilities:** customer management, order intake, pricing, inventory holds, payment capture, delivery, refunds.
2. **Identify events and decisions:** what conditions make an "order confirmed"; who authorizes cancellations; who confirms delivery?
3. **Separate primary facts from derived/aggregated facts:** payment status is established by Payments, whereas "ready to ship" may be synthesized by OMS under its own policies.
4. **Identify business *invariants*:** never charge twice for the same command; never ship more than allocated; canceled orders do not continue through normal fulfillment.
5. **Assign invariant enforcement:** the responsible system must validate changes even when requests originate externally.
6. **Cross-reference existing orgs and systems:** document where data currently lives, owning departments, and active integration flows; flag overlapping responsibilities for explicit resolution.

A notable warning sign is two systems both claiming to "manage customers." Do not hastily pick one side as the source for *every field*. Instead, split into identity details, contact addresses, loyalty tiers, credit limits, and marketing consent. Each data group may belong to a different authority.

## 4. Building a Data Ownership and Decision Matrix

A concrete matrix turns vague discussions into testable contracts. Below is a hypothetical example for a retail ecosystem; adapt it to your actual organization.

| Data or Decision | Authoritative Source | Permitted to Request Changes | Who Enforces Rules and Writes Outcomes | Consumers / Copies |
|---|---|---|---|---|
| Current contact profile | CRM | Customers, authorized support staff | CRM | OMS, marketing, apps |
| Catalog and list prices | Catalog/Pricing | Product/pricing team | Catalog/Pricing | Web, POS, search index |
| Order and cancellation eligibility | OMS | Buyers, CS, authorized processing systems | OMS | CRM, apps, reporting |
| Available stock or hold result | Inventory | OMS requests holds/releases per policy | Inventory | OMS, storefront |
| Charge and refund outcomes | Payments | OMS requests charge; authorized teams request refund | Payments | OMS, accounting, apps |
| Delivery tracking | Delivery | Carriers or authorized couriers | Delivery | OMS, CS, apps |
| Aggregated order delivery status | OMS, per published aggregation rules | Facts from Delivery and related systems | OMS | UIs and reporting |

**Separating who may issue a command from who may write** is essential. A buyer app can send `POST /orders` to *request* order creation, but it cannot insert rows directly into the OMS database. Likewise, OMS can request a refund from Payments, but Payments must check financial policies and determine the official outcome. An authenticated request does not automatically mean business acceptance.

The matrix should also note special cases:

- **Effective timing:** current price differs from the locked price on an order line; CRM address differs from an order's delivery snapshot.
- **Lifecycle-dependent ownership:** before payment, a field may be edited by the buyer; after confirmation, only controlled business workflows may alter it.
- **External sources:** carrier-supplied addresses or third-party exchange rates may serve as reference facts, not necessarily the final values the company uses for accounting.
- **Derived data:** `order.totalAmount` is computed by OMS from line items, discounts, and taxes; clients should not modify it directly as free-form input.

## 5. Translating Ownership into API Contracts

Once responsibilities are clear, define APIs around **permitted actions at the right boundary**. The contract only grants the client the ability to request, while the owning system retains rule validation and change authority.

### 5.1. Querying Across Boundaries: Reading Published Views

A customer care app needs order status and payment details:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "o_204",
  "orderStatus": "CONFIRMED",
  "paymentSummary": {
    "status": "CAPTURED",
    "lastSyncedAt": "2026-11-26T02:40:00Z"
  },
  "totalAmount": 350000,
  "currency": "VND"
}
```

This is a **composite read model** published by OMS. `paymentSummary.status` reflects facts from Payments; it does not imply OMS owns the underlying payment transaction state. `lastSyncedAt` indicates the copy's lag; if the business requires real-time payment confirmation, the client needs an appropriate contract with Payments or an OMS endpoint with verified read guarantees. Never assume an aggregated HTTP response is an immediately consistent read across all systems.

### 5.2. Mutations Must Go Through the Accountable System

For example, a buyer wants to cancel an order:

```http
POST /v1/orders/o_204/cancellation-requests HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: cancel-o_204-req_108

{
  "reason": "CHANGED_MIND"
}
```

OMS checks order status, cancellation rights, cutoff windows, and steps already executed in Inventory, Fulfillment, or Payments. For instance, it may return `202 Accepted` with a request ID for the customer to track if processed asynchronously:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/o_204/cancellation-requests/cr_108

{
  "requestId": "cr_108",
  "status": "PENDING"
}
```

`202 Accepted` means only that the request was accepted for processing; **it does not guarantee the order was successfully canceled**. The API must publish where to check status, possible outcomes, deduplication via `Idempotency-Key`, and how business rejections are communicated. Never let CRM or apps write `orderStatus = CANCELLED` directly into any OMS data store.

### 5.3. Explicitly Defining In-Scope and Out-of-Scope Boundaries

The `Orders API` contract may expose: reading orders, creating order/cancellation requests, viewing cancellation requests, and emitting order-change events. That same contract **does not directly handle charging cards, adjusting wallet balances, altering physical stock, or updating global customer contact addresses**. Those actions route to their accountable domains via dedicated contracts, even if the end-user UI presents them inside a single flow.

Out-of-scope boundaries must be documented explicitly because omitting them invites teams to infer responsibilities from URLs or microservice names.

## 6. Owning Data Does Not Mean Forbidding Data Copies

Search engines need product copies for fast queries; financial reporting needs order data for reconciliation; customer care dashboards need combined order, shipping, and refund views. Copying data is a legitimate integration need, provided you distinguish **who decides the official record** from **who holds data strictly for reading**.

A typical synchronization flow:

```mermaid
flowchart LR
    P[Catalog/Pricing<br/>Authoritative Source] -->|ProductUpdated event| E[Message broker]
    E -->|Sync consumer| S[Search index<br/>Read-only copy]
    S -->|Search API| W[Shopping app]
    W -->|Create order with re-verified price| O[OMS]
    O -->|Verify pricing rules| P
```

The search index reads quickly, yet it lags behind update events. When the buyer places an order, OMS must verify pricing/stock conditions against the authoritative source per business rules; never treat the price displayed in the search index as an immutable payment amount.

### 6.1. Properties to Publish When Synchronizing

| Question | Example Contract Clause |
|---|---|
| Which source data? | Catalog/Pricing owns `productId`, `listPrice`, `currency`. |
| Push or pull? | Consumer subscribes to `ProductPriceChanged` events, or calls `GET /v1/products/{id}`. |
| Can the copy write back? | Search index is read-only; it does not send price edits. |
| Maximum acceptable data lag? | Target update within 30 seconds for 99% of events under normal conditions (example only—must be measured and agreed). |
| What if events arrive late or duplicated? | Consumer handles idempotently by `eventId` and entity version. |
| What if events are lost? | Log replay mechanism or periodic reconciliation against the authoritative source. |
| Access rights on the copy? | Copy holds only permitted fields; queries remain access-controlled. |

**One-way synchronization** is usually easier to govern than two-way writes, especially for rule-heavy data. If multiple systems genuinely need to edit, define field-level permissions, operation owners, and conflict-resolution policies. Never default to *last-write-wins* for money, inventory, or access permissions: it can silently discard valid business decisions.

### 6.2. Commands, Queries, and Events Carry Different Meanings

| Form | Meaning | Example | Must Clarify |
|---|---|---|---|
| **Query** | Ask for current state or representation | `GET /v1/orders/o_204` | Read permissions, freshness, filters, caching, schema, errors. |
| **Command** | Request the owning system to execute an action | `POST /v1/payments` | Who may invoke, invariants, idempotency, outcomes. |
| **Event** | Announce a fact that already occurred at the emitter | `PaymentCaptured` | Trusted emitter, version, ordering, replay, deduplication. |

An event must not be treated as a command for recipients to mutate primary data arbitrarily. A `PaymentCaptured` event emitted by Payments may cause OMS to update order status *under OMS's own policies*; the event itself does not transfer ownership of financial transactions to OMS. Similarly, an `OrderCreated` event does not mean Inventory must deduct stock immediately if reservation or validation steps remain.

## 7. Transaction Boundaries and Cross-System Consistency

A purchase request often traverses multiple domains: OMS accepts the order, Inventory holds stock, Payments captures funds, Fulfillment ships goods. Each domain has its own transactions and rules. Never design an API to write directly to every domain's database assuming all changes succeed or roll back together, especially in distributed architectures.

Example workflow:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as OMS
    participant I as Inventory
    participant P as Payments
    C->>O: POST /orders
    O-->>C: 202 Accepted + orderId
    O->>I: Request stock reservation
    alt Reservation succeeds
        I-->>O: ReservationConfirmed
        O->>P: Request payment
        alt Payment succeeds
            P-->>O: PaymentCaptured
            Note over O: Confirm order per OMS rules
        else Payment fails
            P-->>O: PaymentFailed
            O->>I: Request reservation release
        end
    else Insufficient stock
        I-->>O: ReservationRejected
        Note over O: Reject/close order per policy
    end
```

This is a **multi-step coordinated process with compensating actions** (*compensation*), not a shared ACID transaction across systems. Business undoing is not always an exact rollback: a captured payment may require a refund creating a new accounting entry; you cannot erase transaction history and pretend it never happened.

Questions to settle in the contract:

- **Where is atomicity?** Which party guarantees local transactions and domain invariants?
- **Synchronous or asynchronous outcomes?** What do `201 Created`, `202 Accepted`, `PENDING`, `CONFIRMED`, and `FAILED` mean?
- **What on timeout?** The caller does not know whether the server finished; idempotency keys or status queries are needed before reissuing writes.
- **Duplicates and out-of-order delivery?** Which deduplication keys and version-application rules does the consumer enforce?
- **Partial failures?** Who handles retries, dead-letter queues, alerts, reconciliation, and compensation?
- **Reading after writing:** Is *read-your-writes* required, or is eventual consistency lag acceptable?

Reliability also depends on operability: correlation IDs to trace transactions, event-lag metrics, sync status tables, audit logs, and reconciliation mechanisms. These items belong in integration requirements whenever business correctness depends on them.

## 8. Security Boundaries and Data Accountability

Data ownership must accompany access limits. A system may need to know an order is paid without needing card numbers or full transaction logs. The principle of **least privilege** applies at both the object and field levels.

For example, the OMS → CS contract might return:

```json
{
  "orderId": "o_204",
  "paymentStatus": "CAPTURED",
  "deliveryStatus": "IN_TRANSIT"
}
```

Meanwhile, card numbers, sensitive payment tokens, and fraud-prevention signals belong to specialized scopes in Payments and do not appear just because CS views status. If an API gateway aggregates data, the gateway must still enforce agreed access policies; standing in front of APIs does not make it the authoritative source.

Pay special attention to:

1. **Object-level authentication and authorization:** a valid token is insufficient; the caller must be authorized for the specific `orderId` or `customerId`.
2. **Field exposure limits:** APIs return only necessary fields, masking or redacting personal identifiers per usage purpose.
3. **Protection in transit and at rest:** HTTPS, secret management, encryption policies, and keeping sensitive data out of logs.
4. **Retention and deletion:** the authoritative system determines deletion or anonymization policies; replicas, caches, and data warehouses must honor retention/deletion obligations appropriately.
5. **Change auditing:** knowing who issued a command, who approved it, what action occurred, and which business facts justified it.

Data ownership entails both **decision authority and accountability for data quality, security, and lifecycle**. Simply assigning a team to administer a database does not authorize them to define enterprise-wide access policies.

## 9. Common Anti-Patterns and Fixes

| Symptom | Harm | Design Direction |
|---|---|---|
| Multiple services `UPDATE orders` on one database | Rules scatter, auditing breaks, state conflicts arise | Only the owning system writes; others use command APIs or events. |
| CRM edits product prices to match its UI | List prices diverge across channels | Route price edit requests to Pricing; CRM keeps a synced copy. |
| Aggregated API pulls from multiple sources without disclosing freshness | Users mistake stale data for real-time facts | Expose `lastSyncedAt`, expected lag, and a path when fresh data is mandatory. |
| Two-way synced replicas resolving conflicts by timestamp | Updates can be lost or decision order inverted | Pick authoritative system per operation/field; define intentional conflict handling. |
| Incoming events treated as direct table-update commands | State depends on arrival order without invariant checks | Consumers apply events per their own domain model/rules, handling duplicates and reordering. |
| API returns entire source database objects | Sensitive data leaks, coupling to internal schemas | Design public DTOs/contracts around real needs, versioning, and read permissions. |
| Every system maintains its own "current customer" definition | Inconsistent reporting and customer support | Assign ownership by concrete fact, e.g., current address vs. order snapshot address. |
| Handling distributed errors with unbounded retries | Causes duplicates, overload, and cascading failures | Idempotency, bounded retry/backoff, processing states, and reconciliation. |

A practical note: you do not need microservices to fix these issues. A monolith can still separate modules and write permissions cleanly. Conversely, splitting into many services without clear business boundaries can make data ownership even murkier.

## 10. From Discovery to an Approvable Integration Scope Document

Boundary discovery should produce **clear decision documentation** sufficient for backend, client, security, QA, and operations teams to build and evaluate the API together. Each integration flow should include at minimum:

| Item | What to Describe | Example |
|---|---|---|
| Business goal | Why data must be exchanged | CS views order status to assist customers. |
| Source and target | Authoritative system vs. consumer system | OMS → CS; Payments → OMS. |
| Data scope | Fields, identifiers, semantics, effective timing | `paymentStatus` is a reflection; `lastSyncedAt` is sync time. |
| Mutation accountability | Who can command, who enforces invariants | OMS sends refund request; Payments decides refund outcome. |
| Communication contract | API/event, schema, status, error semantics | `GET /orders/{id}`, `PaymentCaptured` v1. |
| Security | Authn/authz, sensitive data, logging, retention | Only CS roles may view assigned orders. |
| Consistency | Freshness needs, ordering, idempotency, retries | Dashboard tolerates 30s lag; payment capture re-verifies. |
| Performance | Frequency, latency, pagination, caching, rate limits | 95% of GETs under 300 ms at agreed target load. |
| Operational quality | Metrics, traces, alerts, reconciliation | Alert when sync backlog exceeds threshold; mismatch resolution workflow. |
| Versioning and compatibility | Permitted change scope, deprecation notice | Add optional fields; never alter meaning of active fields. |
| Out of scope | Data actions the API is not responsible for | CS API does not record payment transactions. |

Figures like "30s lag" or "p95 under 300 ms" are **examples of targets to agree upon and verify**, not universal guarantees of HTTP or API architecture. Choose service levels based on business risk, system capacity, and implementation cost.

### Condensed Integration Contract Template

```yaml
integration: customer-service-order-view
purpose: Allow CS to look up authorized orders
sourceOfAuthority:
  orderLifecycle: OMS
  paymentTransaction: Payments
consumers:
  - CustomerService
readContract:
  method: GET
  path: /v1/orders/{orderId}
  representation: application/json
  paymentStatus: read-only summary synchronized from Payments
writeContract:
  orderStatus: changes only through OMS business commands
security:
  authentication: access token
  authorization: order-level access control
consistency:
  paymentSummary: eventually consistent; expose lastSyncedAt
outOfScope:
  - Change payment ledger entries
  - Modify physical stock directly
```

This is an **illustrative design template**, not a standard YAML schema of a specific API tool. During implementation, teams can express HTTP interactions in OpenAPI and events in AsyncAPI or an equivalent contract format, while keeping business ownership decisions in architecture docs.

## 11. Exercise: Two Systems Both Want to Edit Customer Address

A company has CRM and OMS. CRM stores `customer.currentAddress`; OMS stores `order.deliveryAddress` per order. A customer support app requests `PATCH /customers/{id}/address` and wants all already-placed orders to update automatically to the new address.

**Questions:**

1. Do `currentAddress` and `deliveryAddress` share the same meaning? Which system is authoritative for each?
2. Should CRM directly update OMS order tables? If not, how should a customer change the delivery address of an in-flight order?
3. What must be published in the contract if OMS allows address changes before a processing milestone, but rejects them after the carrier picks up the package?
4. If OMS keeps a copy of `currentAddress` for form autofill, how do you prevent confusing that copy with the confirmed delivery address?

**Suggested solutions:**

- CRM is authoritative for the **current contact address**; OMS is authoritative for the **delivery address attached to a specific order** at fulfillment time. The two fields can intentionally differ.
- `PATCH /customers/{id}/address` targets CRM and updates only the contact profile. Changing the delivery address of **an order** must go through an OMS action/endpoint, such as `POST /v1/orders/{orderId}/delivery-address-change-requests`.
- OMS checks access rights, processing state, carrier address-change support, and fee policies. If asynchronous coordination is needed, return request states (`PENDING`, `APPROVED`, `REJECTED`) with tracking; never promise `202` means the change succeeded.
- OMS's copy of the CRM address needs distinct fields (`suggestedCurrentAddress`, `lastSyncedAt`) and must never automatically overwrite `order.deliveryAddress`. CRM update events can refresh autofill suggestions without modifying locked delivery snapshots unless a valid request goes through OMS.

From this scenario, we see **"different data" is not always a "data bug"**: values can belong to different semantics and effective timestamps. Integration is about aligning those semantics and communicating across the proper boundaries.

## 12. Key Takeaways

**Business boundaries determine who is accountable for rules and decisions; authoritative systems determine where the official value of each fact is recognized.** Where data is stored, where it is displayed, and where it may be altered can be three separate systems. Having copies in multiple places does not erase ownership if the contract specifies source, sync direction, freshness, and write permissions.

API design flows from agreed boundaries: **queries read published information; commands ask the owning system to decide an action; events announce facts that have occurred**. When transactions span multiple systems, clearly define consistency, partial failure handling, and reconciliation. Finally, the integration scope document should cover security, performance, errors, versioning, and scope boundaries so systems can evolve independently while remaining compatible.

**Further reading:** Eric Evans, *Domain-Driven Design* (bounded contexts and domain modeling); Martin Fowler, *Bounded Context* and *CQRS*; [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (request–response and method semantics); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (HTTP contract specification); [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest) (asynchronous messaging specification).