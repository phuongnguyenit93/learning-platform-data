# Turning Business Requirements into API Capabilities

> **Chapter:** Defining Integration Requirements and Contract Scope  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

An API is a **communication contract between systems**. A contract is valuable when the operations, data, and outcomes it commits to help the parties accomplish a concrete business goal. Therefore, API design does not begin by listing `GET`, `POST`, or naming URLs, but by turning real needs into clearly described **capabilities** with clear responsibility boundaries that can be verified.

After this lesson, you will be able to:

1. Distinguish between business requirements, use cases, API capabilities, and endpoint specifications.
2. Decompose a business goal into behaviors that the API provider genuinely needs to commit to.
3. Identify operations, data, rules, states, errors, access permissions, and non-functional requirements for each capability.
4. Build a capability catalog, map it to HTTP or events, and define priorities and V1 scope.
5. Link each capability to acceptance criteria to avoid over-designing, under-designing, or misrepresenting business semantics.

## 1. Distinguishing Requirements, Capabilities, and API Interfaces

Suppose an e-commerce platform says: **"Do not accept orders when warehouse stock is insufficient."** This is a business requirement; it does not yet say which API must be provided.

A sensible translation looks like this:

| Description Layer | Question to Answer | Example |
| --- | --- | --- |
| **Business goal** | What outcome must be guaranteed? | Never oversell allocatable inventory. |
| **Use case** | Who does what, when, and under what circumstances? | When the buyer confirms checkout, the checkout service requests an inventory reservation for the order. |
| **API capability** | What must the providing system be able to do for the calling system? | Reserve a requested amount of stock and consistently return reservation success or insufficient-stock failure. |
| **Communication contract** | What does the caller send, receive, and rely upon? | Checkout attempt ID, SKU/quantity list, reservation ID, status, expiration timestamp, error codes. |
| **Concrete interface** | Which protocol expresses the contract? | `POST /v1/inventory-reservations` and `GET /v1/inventory-reservations/{id}`. |
| **Acceptance criteria** | How do we prove the promise is kept? | Two concurrent requests cannot jointly reserve more than available stock; retries do not reserve stock twice. |

A **capability** is a business-meaningful behavior that the provider allows consumers to execute or observe. An **endpoint** is a concrete access point to perform part or all of that capability. There is no "one business requirement = one endpoint" rule: one capability may require multiple interactions, and one endpoint may serve multiple related scenarios.

For example, having only `GET /stock/{sku}` is **not enough** to enforce "never oversell": the returned quantity can change right after reading. The core capability is **concurrently controlled stock reservation/allocation** executed by the system authoritative over inventory.

## 2. Clarifying Requirements Before Translating

Business statements often contain undefined concepts: "immediately," "valid order," "authorized customer," "no duplicates," "in stock." Translating them directly into APIs leads each team to a different interpretation.

### 2.1. Writing Requirements by Observable Outcomes

Compare two ways of writing:

| Initial Statement | Clearer Business Requirement |
| --- | --- |
| "Sync customers." | When a customer profile is verified, the CRM system provides the identifier and approved attributes to the customer care system. |
| "Need fast product search API." | When a buyer enters a SKU, the app must display the matching product according to agreed access permissions and data freshness. |
| "No duplicate payments." | When the order service resends the same charge intent due to a timeout, the payment system must not record a second charge transaction for that intent. |
| "Inventory must never go negative." | When multiple concurrent transactions reserve the same SKU, the total allocated quantity must not exceed sellable stock. |

Good requirements usually include **actors**, **triggers**, **conditions**, **outcomes**, and **invariant rules**. Quantifications of load, latency, or data freshness must be confirmed against reality rather than invented as API promises.

### 2.2. Four Information Sources to Combine

- **Business goals and metrics:** what to reduce, increase, or comply with; e.g., reducing orders canceled due to stockouts.
- **Actual processes and use cases:** who triggers, which systems participate, which steps can fail, who handles exceptions.
- **Business rules and data:** data ownership, required fields, valid states, modification/cancellation conditions, unique identification.
- **Operational context:** existing systems, partner constraints, traffic, sensitive data, timing expectations, and disconnect recovery.

For every still-ambiguous statement, label whether it is a **confirmed fact**, an **assumption to verify**, or an **open question with an assigned owner**. For example, "a stock hold lasts 15 minutes" counts as a requirement only when business stakeholders confirm it, not because a developer picked an easy-to-implement timeout value.

### 2.3. Defining the Right Responsibility Boundaries

Before adding a capability to the API catalog, ask:

1. Which system is the **authoritative source** deciding the outcome? For instance, the warehouse system decides stock reservation; the payment system confirms recorded transactions.
2. Which party owns the **invariants** and can safely update them under concurrency?
3. Does the caller need to **issue a command**, **query**, or **be notified**? These three needs usually lead to different interaction styles.
4. Are there steps that are internal provider decisions and do not need to be exposed as public calls?
5. What outcome does the caller actually need to know to continue its process, and when?

Avoid asking the consumer to read stock and subtract quantities in its own system if the provider controls inventory. Pushing core rules across system boundaries creates data conflict risks and makes consistency hard to guarantee.

## 3. Process for Turning Requirements into a Capability Catalog

You can follow seven steps; each step leaves an artifact that can be discussed with both business and engineering teams.

### Step 1 — Pick a Concrete Business Outcome

Write a verifiable sentence, such as: "A valid checkout is confirmed only when all required items are reserved; if stock is insufficient, the system states why so the buyer can update the cart." Avoid bundling unrelated outcomes into one vague requirement.

### Step 2 — Sketch Scenarios and Variants

Specify the actor, trigger event, preconditions, success outcome, and at least the key failure scenarios. For stock reservation: in stock, insufficient stock, duplicate requests, abandoned cart, expired reservation, and two checkouts competing for the same SKU.

### Step 3 — Extract Behaviors the Provider Must Supply

Use the phrasing **business verb + object + committed outcome**:

- *Reserve* a quantity of items for a checkout attempt, checking inventory rules.
- *Look up* reservation status by a stable identifier.
- *Release* reserved items when purchase intent is canceled and release is still permitted.
- *Expire* expired reservation requests according to business rules.
- *Notify* when reservation status changes for events the consumer needs to know.

In the initial catalog, **do not jump straight to URLs, HTTP methods, or class names**. The goal is to establish the behavioral contract without forcing the problem into CRUD.

### Step 4 — Attach Data, Conditions, and States to Each Capability

For "reserve inventory," note: requires checkout ID, SKU, quantity, and warehouse context; accepts only positive quantities; reserves only allocatable stock; returns reservation ID and status; follows expiration rules. Determine who generates identifiers, how new intents are distinguished from retries of old intents, and the scope within which uniqueness holds.

### Step 5 — Uncover Implicit Error and Reliability Promises

If the caller can time out, the "reserve inventory" capability also needs **a way to determine the outcome after a lost response**. If two requests arrive concurrently, the provider must preserve inventory invariants. Under overload, the caller needs rate-limiting behavior and safe recovery. These conditions are an essential part of the capability, not minor details to defer until the end of the project.

### Step 6 — Choose Exposure Mechanisms and Contract Boundaries

Determine which operations fit request–response and which need asynchronous processing or events. Only then decide on resources, paths, HTTP methods, request/response schemas, error codes, and versioning policies.

### Step 7 — Prioritize and Link to Acceptance Tests

Every capability must trace back to an original need and have test criteria. Capabilities that serve no current use case, have no owner, or lack acceptance criteria should be reconsidered before inclusion in V1 scope.

```mermaid
flowchart TD
    A[Desired business value] --> B[Use cases and failure scenarios]
    B --> C[System behaviors to commit to]
    C --> D[Data, permissions, and invariant rules]
    D --> E[API capability catalog]
    E --> F[Request-response or event contract]
    F --> G[Acceptance criteria and testing]
    G --> H{Meets original goal?}
    H -- Not yet --> B
    H -- Yes --> I[Finalize implementation scope]
```

## 4. Documenting Each Capability with a Uniform Template

A **capability card** keeps business, API design, and QA teams aligned on the same promise. You can use the following template:

| Field | Question to Answer |
| --- | --- |
| `Capability ID` and name | How is the capability identified and named by business behavior? |
| Source need | Which requirement/use case gives rise to this capability? |
| Consumer and provider | Which side requests/receives results; which system is responsible for execution? |
| Trigger and preconditions | When is it called; what state/data is mandatory? |
| Business promise | What does a successful action mean, and what must never happen? |
| Input/output data | Required and returned fields, unit semantics, identifiers, optionality. |
| Rules and lifecycle | Validation, data ownership, states, and allowed state transitions. |
| Errors and recovery | Rejection cases, transient errors, timeouts, retries, duplicates, reconciliation. |
| Security and operations | Authentication, authorization, data sensitivity, latency, traffic, traceability. |
| Proposed integration style | Request–response, webhook, messaging, polling, or hybrid. |
| Priority and sign-off | Priority level, business approver, and accountable engineering team. |
| Acceptance criteria | Concrete conditions to confirm the right capability has been delivered. |

**Note:** the card describes *what the system needs to be able to do*. OpenAPI, AsyncAPI, or detailed contract specs concretize the calls and data, but they do not replace proving the underlying need.

## 5. End-to-End Example: Reserving Inventory at Checkout

Assume an e-commerce platform has a checkout service independent from its inventory management service. The buyer selects items; checkout must request stock reservation before confirming the next step. Reserved stock has a time limit and can be released when checkout is canceled. The IDs, paths, and statuses below are **illustrative designs** to practice translation thinking, not mandatory specs for every project.

### 5.1. From Business Requirements to Capabilities

| Req ID | Business Requirement | Derived Capability | Rationale |
| --- | --- | --- | --- |
| `BR-01` | Do not confirm checkout if stock is insufficient for the entire cart. | `CAP-01 – Conditional reservation, all-or-nothing` | Requires provider decision and maintaining inventory invariants. |
| `BR-02` | Checkout can resume after network errors without reserving stock twice. | `CAP-02 – Look up reservation outcome`; safe retry rules in `CAP-01` | Communication results may be lost even when the provider succeeded. |
| `BR-03` | When a buyer cancels checkout, stock is returned for others to buy. | `CAP-03 – Release reserved stock` | Requires state transition and returning allocated quantity. |
| `BR-04` | Stock must not stay held forever when a buyer abandons checkout. | `CAP-04 – Auto-expire reservations` | A provider lifecycle rule; does not necessarily need a separate trigger endpoint. |
| `BR-05` | Checkout knows when a reservation request is no longer valid. | `CAP-05 – Expose reservation state changes` | Consumer needs to know so it does not rely on stale state. |
| `BR-06` | Buyers can view estimated stock availability before checkout. | `CAP-06 – View product availability` | Useful for UI, but informational only; does not replace reservation. |

Key takeaway: `CAP-04` can be an internal behavior guaranteed by the provider; `CAP-05` can be exposed via webhook or lookup; `CAP-01` and `CAP-02` may share the same resource. **A capability catalog is not a one-to-one endpoint list.**

### 5.2. Writing a Detailed Card for the Core Capability

**`CAP-01 – Conditional Stock Reservation`**

| Component | Illustrative Business Specification |
| --- | --- |
| Consumer | `checkout-service`, authenticated by service identity. |
| Provider | `inventory-service`, the authoritative source for allocatable stock quantities. |
| Trigger | Buyer initiates checkout from a validated shopping cart. |
| Minimum input | Checkout attempt ID, list of SKUs and positive integer quantities, warehouse/location context if required by business rules. |
| Success outcome | One reservation is created, tied to that exact checkout attempt, holding all requested items. |
| Invariant | Never reserve beyond allocatable stock; in this option, no partial-cart reservations; retrying the same intent does not create a second reservation. |
| Failure outcome | Response distinguishes insufficient stock, invalid data, lack of permission, state conflict, and transient errors. |
| Lifecycle | `HELD` → `RELEASED`, `EXPIRED`, or a finalized status agreed with the ordering workflow. |
| Returned info | `reservationId`, checkout attempt ID, status, expiration time, and necessary correlation fields. |
| Acceptance | Adversarial concurrency tests on shared stock, retry on lost response, nonexistent SKU, and missing permissions. |

For `BR-01`, "all-or-nothing" is a **design rule chosen in this example**. A business supporting partial shipments might allow partial-cart reservation and would need to describe per-line outcomes. Do not blindly apply the same rule to every product.

### 5.3. Visualizing Communication Boundaries

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as Buyer
    participant Checkout as Checkout Service
    participant Inventory as Inventory API
    Buyer->>Checkout: Confirm cart
    Checkout->>Inventory: Request reservation (checkoutAttemptId, items)
    alt Sufficient stock
        Inventory-->>Checkout: Reservation HELD and expiresAt
        Checkout-->>Buyer: Stock reserved, proceed with flow
        opt Buyer cancels before completion
            Buyer->>Checkout: Cancel checkout
            Checkout->>Inventory: Request reservation release
            Inventory-->>Checkout: Reservation RELEASED
        end
    else Insufficient stock
        Inventory-->>Checkout: Business error INSUFFICIENT_STOCK
        Checkout-->>Buyer: Update cart or choose other items
    end
```

The diagram intentionally focuses on the inventory contract. Payment processing, shipping, and deciding when to convert a reservation into an actual sale must be designed in related use cases; they do not automatically fall inside the "reserve inventory" capability scope.

## 6. From Capability Catalog to Interface Model

### 6.1. Distinguishing Queries, Commands, and Notifications

| Interaction Need | Example | Common Representation | Must Clarify |
| --- | --- | --- | --- |
| **Query** | View reservation status. | `GET` over HTTP. | Data freshness, read permissions, no business state mutation. |
| **Command** | Reserve or release inventory. | `POST`, sometimes `PUT`, `PATCH`, `DELETE` depending on resource semantics. | Preconditions, side effects, retries, conflicts, outcomes. |
| **Event** | Reservation just expired. | Webhook or messaging system. | Producer, consumer, duplicate/late delivery, source verification, reconciliation. |

Choosing `POST`, `PUT`, `PATCH`, or `DELETE` depends on the resource model and semantics, not simply on Vietnamese verb names. For instance, a reservation whose lifecycle history must be preserved might use a business action `POST /.../{id}/release` instead of deleting the record outright; either approach must clearly define outcomes and safe idempotency.

### 6.2. Proposed HTTP Mapping for the Example

| Capability | Illustrative Interface | Semantics |
| --- | --- | --- |
| `CAP-01` | `POST /v1/inventory-reservations` | Request reservation creation; provider checks and holds stock per rules. |
| `CAP-02` | `GET /v1/inventory-reservations/{reservationId}` | Read status; may also need lookup by request ID when creation response is lost. |
| `CAP-03` | `POST /v1/inventory-reservations/{reservationId}/release` | Request release under business rules. |
| `CAP-04` | Internal expiration handling | Enforces expiration per rules without requiring a separate consumer trigger. |
| `CAP-05` | `reservation.expired` via webhook or message | Change notification with event ID and reservation ID. |
| `CAP-06` | `GET /v1/products/{sku}/availability` | Returns lookup result with defined freshness and warehouse scope. |

These paths are **examples**, not immutable standards. Specifically for `CAP-02`, if only `GET` by `reservationId` exists and the consumer lost the creation response before receiving that ID, lookup alone is insufficient for recovery. You must provide safe querying by `checkoutAttemptId` or idempotency key, or ensure retrying the creation request returns the already-recorded result.

### 6.3. Request–Response Example for `CAP-01`

Suppose the provider finalizes synchronous reservation handling and returns `201 Created` only after successfully reserving stock:

```http
POST /v1/inventory-reservations HTTP/1.1
Authorization: Bearer <service-access-token>
Content-Type: application/json
Idempotency-Key: checkout-attempt-8245

{
  "checkoutAttemptId": "checkout-8245",
  "warehouseId": "wh-east",
  "items": [
    { "sku": "book-api-01", "quantity": 2 },
    { "sku": "pen-02", "quantity": 1 }
  ]
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/inventory-reservations/res-9102

{
  "reservationId": "res-9102",
  "checkoutAttemptId": "checkout-8245",
  "status": "HELD",
  "expiresAt": "2026-11-27T10:45:00Z",
  "items": [
    { "sku": "book-api-01", "quantity": 2 },
    { "sku": "pen-02", "quantity": 1 }
  ]
}
```

Here, `expiresAt` is a sample value illustrating ISO 8601 UTC timestamp formatting; **it is not a hold duration commitment for any real project**. When finalizing the schema, decide on timestamp representation, quantity units, SKU case sensitivity, valid warehouse codes, duplicate SKU entries in the array, and maximum cart size limits.

Business error responses can be designed consistently, for example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Unable to reserve requested stock",
  "status": 409,
  "detail": "Insufficient available stock for one or more SKUs.",
  "code": "INSUFFICIENT_STOCK",
  "traceId": "req-7fa2"
}
```

This is an **illustrative schema** following HTTP Problem Details; the format, business error codes, whether remaining stock is returned, and what details may be exposed to the consumer must be settled in the contract. `409` is a reasonable choice when an operation conflicts with current stock; other systems may agree on their own error classification conventions as long as they are consistent and testable.

### 6.4. Clarifying Semantics Before Naming Fields

The following question pairs often determine whether a contract is right or wrong:

| Question | Example Options to Align On |
| --- | --- |
| What is "one checkout attempt"? | One stable `checkoutAttemptId` across retries; does editing the cart create a new intent? |
| Are partial holds allowed? | Hold the entire cart or return held/shortage quantities per SKU. |
| When a request is repeated, what is returned? | Same reservation/equivalent result; if same key with different content, report conflict per contract. |
| What does "expired" mean? | The timestamp when the hold guarantee ends, along with release rules and notifications. |
| Can stock be released after conversion to a confirmed order? | Must define which states permit release and which require separate compensating business workflows. |
| What happens if the provider fails after reserving stock but before responding? | How retry/lookup determines the outcome and avoids duplicate reservations. |

These are **business decisions of the contract**. Clean JSON field names or pretty endpoint docs cannot make up for leaving these questions unanswered.

## 7. Attaching Data, State, and Security Rules to Capabilities

### 7.1. Data Must Be Modeled by Business Meaning

For every field, clarify data type, unit, value range, optionality, authoritative source, and read/write permissions. For example, `quantity` is a positive integer in an agreed **unit of measure**, not arbitrarily interpreted as cartons or individual pieces. `warehouseId` might be chosen by the consumer or decided by the provider's allocation policy; this difference directly shapes the contract.

Do not copy the entire buyer profile into the inventory API if reservation only needs the checkout ID and item list. **Data minimization** lowers privacy risk and reduces coupling between systems.

### 7.2. State Lifecycles Must Have Valid Transitions

```mermaid
stateDiagram-v2
    [*] --> HELD: Stock reserved successfully
    HELD --> RELEASED: Valid checkout cancellation
    HELD --> EXPIRED: Hold duration elapsed
    HELD --> COMMITTED: Order workflow finalized per rules
    RELEASED --> [*]
    EXPIRED --> [*]
    COMMITTED --> [*]
```

`COMMITTED` is shown to mark the boundary with order finalization; this lesson **does not design the details of that state-transition API**. In practice, systems must lock down when a sale is recorded, how returns/cancellations work, and whether backward transitions are allowed. Consistency rules must also account for cancellation and expiration occurring nearly simultaneously.

### 7.3. Access Permissions Are Part of the Promise

The "look up reservation" capability must define **who may view which reservation**. Knowing `reservationId` does not automatically grant read access. The consumer must be authenticated, authorized by service/unit/customer scope, and receive only necessary fields.

For webhooks, both sides must agree on sender verification, replay protection, acknowledgment receipts, retries, and duplicate-event handling. Correlation IDs used for troubleshooting must appear appropriately in logs without leaking access tokens or sensitive data.

## 8. Embedding Non-Functional Requirements During Capability Definition

An API capability is complete only when it has both the required behaviors **and** the quality levels needed for the use case. Non-functional attributes must rest on measured data or stakeholder confirmation.

| Group | Business/Technical Questions | Contract Impact |
| --- | --- | --- |
| **Performance** | How long can users wait; what drives peak load? | Synchronous vs. asynchronous choice; distinguishing HTTP timeout from business completion time. |
| **Reliability** | What if a request or response is lost? | Idempotency, retry/backoff, status lookup, and reconciliation mechanisms. |
| **Consistency** | Which state must be accurate immediately upon response? | Enforcing reservation invariants; defining lag bounds for read replicas or events. |
| **Availability** | During provider maintenance, how should checkout behave? | Transient error signaling, queuing if appropriate, wait limits, and recovery flows. |
| **Security** | Who may invoke the capability; what data is sensitive? | Authentication, authorization, transport security, auditing, and returned fields. |
| **Observability** | How does operations trace root causes of failures? | `traceId`, business request IDs, logs, metrics, and appropriate alerts. |
| **Compatibility** | What when fields, statuses, or rules change? | Versioning policy, schema evolution, change notices, and consumer testing. |

For example, "buyers must not hang on the checkout page" is not enough. Ask business stakeholders: what wait time is acceptable, is a pending status valid, how should errors appear, and when may the buyer retry? Only then choose measurable SLOs/limits.

### 8.1. Do Not Confuse Types of Success

- `200 OK`/`201 Created` can express a completed outcome at response time **if the contract defines it that way**.
- `202 Accepted` indicates the request was accepted for further processing; **it does not prove business work is complete**.
- Delivering a webhook with HTTP success does not guarantee the receiving system has applied the event to its business state correctly.
- Not receiving a response after a timeout never allows inferring that the provider did not perform the operation.

Document business statuses and how final outcomes are confirmed, especially for operations with side effects such as payments, entitlement grants, shipment creation, and stock reservation.

## 9. Prioritizing Scope and Managing Contract Changes

Not every discovered capability needs to be built at once. V1 scope should enclose a **useful end-to-end business journey** and meet safe operational conditions.

### 9.1. Grouping Capabilities in the Example

| Capability | Suggested V1 Scope | Rationale |
| --- | --- | --- |
| `CAP-01 – Conditional reservation` | Mandatory | Delivers core business value. |
| `CAP-02 – Outcome lookup` | Mandatory | Recovery after lost responses and status tracking. |
| `CAP-03 – Release reservation` | Mandatory if checkout allows cancellation | Prevents holding stock too long and preserves workflow lifecycle. |
| `CAP-04 – Auto-expiration` | Mandatory if holds are time-bound | Prevents resources from being held indefinitely. |
| `CAP-05 – State change notifications` | Based on consumer needs | Can be met via polling if latency and load permit. |
| `CAP-06 – Pre-checkout availability view` | Can defer | Helpful for UX, but does not replace reservation capability. |

**This table is a prioritization illustration**, not a formal plan. If a system has other mandatory legal, operational, or UX requirements, scope must adjust accordingly.

### 9.2. Evaluating Changes for Compatibility

When someone proposes "adding one new condition" to an existing capability, ask:

- Will adding an optional response field break older consumers on unknown fields?
- Will adding a new enum or status value cause older consumers to mishandle branches?
- Will making an optional request field mandatory block current consumers?
- Will changing the meaning of `HELD`, expiration calculation, or idempotency rules break prior commitments?
- Are a new version, transition period, advance notice, and compatibility tests needed?

**Versioning** is not just changing `/v1` to `/v2`; many semantic and data changes break integrations even when the URL stays identical. Maintain a decision log, accountable approvers, and consumer testing plans before release.

## 10. Traceability Matrix: Ensuring APIs Truly Serve Needs

This matrix connects each requirement to capabilities, expected contract components, and verification tests. It exposes two types of gaps: requirements with no API support and endpoints that trace back to no business goal.

| Requirement | Capability | Contract Component | Verification Criterion |
| --- | --- | --- | --- |
| `BR-01` – No overselling | `CAP-01` | Atomic reservation creation; all-or-nothing rule; insufficient-stock error | Two checkouts racing for the last unit cannot both reserve beyond stock. |
| `BR-02` – Retries do not double-reserve | `CAP-01`, `CAP-02` | Idempotency key, intent ID, outcome lookup API | Repeated sends and lost responses result in at most one reservation per intent. |
| `BR-03` – Cancellation releases stock | `CAP-03` | Release operation, states, and allowed conditions | After valid cancellation, quantity returns to available stock per warehouse rules. |
| `BR-04` – No indefinite holds | `CAP-04` | Expiration timestamp, expired state transition | Expired reservations no longer count as held stock. |
| `BR-05` – Checkout knows status | `CAP-02`, `CAP-05` | Status/event queries and deduplication rules | Consumer can recover if a notification is lost. |

Omitting `CAP-02` while `BR-02` requires knowing the outcome after a lost response leaves a design hole. Adding a user-management API when no finalized use case or need calls for it is a sign of unjustified scope creep.

### 10.1. Scenario-Based Acceptance Criteria

**AC-01 — Never Oversell Under Concurrent Contention**

```gherkin
Given SKU A has only 1 allocatable unit remaining
And two independent checkout attempts both request to reserve 1 unit of SKU A
When the two requests arrive nearly simultaneously
Then at most one checkout attempt reserves the item successfully
And the allocatable quantity does not become negative
And the other checkout attempt receives a rejection per the contract
```

**AC-02 — Retry After Lost Response**

```gherkin
Given the provider has successfully recorded the first reservation
And the consumer did not receive the response due to a network error
When the consumer resends the same intent and idempotency key per the contract
Then no second reservation is created for the same intent
And the consumer receives or looks up the recorded outcome
```

**AC-03 — Expired Status**

```gherkin
Given a reservation is in HELD status
When the business-rule expiration time is reached
Then the reservation no longer guarantees the held stock
And status read requests reflect the outcome per the contract
And the caller has a mechanism to detect or reconcile that change
```

**AC-04 — Access Permissions**

```gherkin
Given consumer A does not have permission to read reservations scoped to consumer B
When consumer A sends a request to view that reservation
Then the provider rejects it per the authorization policy
And the response does not disclose confidential data of consumer B
```

These tests measure **external behavior**. They do not dictate that the provider use a specific database, queue, or algorithm, provided the contract and invariants hold.

## 11. Common Mistakes When Translating Requirements

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every verb in business docs becomes an endpoint | Fragmented APIs tightly coupled to internal workflows. | Group by valuable capabilities and stable responsibility boundaries. |
| Designing only CRUD | Cannot express atomic stock holds, approvals, or reconciliation. | Name capabilities after business behaviors, then pick an appropriate resource model. |
| Letting consumers combine multiple calls to enforce core rules | Race conditions, inconsistent data. | Keep invariant checks and updates inside the authoritative system. |
| Writing only the happy path | Unable to recover from timeouts, invalid data, or lost events. | Enumerate key failure branches and recovery contracts for each capability. |
| Mixing business needs with implementation | Demanding "use Kafka" or "build 5 endpoints" before knowing the goal. | Separate desired outcomes from technology choices; record real platform constraints if any. |
| Reusing the same word for multiple states | Consumer interprets `SUCCESS` as finished while provider only queued the request. | Define states and when final outcomes are committed. |
| Forgetting data source and permission scopes | Data leaks or miswrites across units. | Identify owner, access rights, and minimal data for each capability. |
| No traceability matrix | Cannot prove which requirement an endpoint serves. | Link `BR → CAP → contract → acceptance test`. |
| Arbitrary quality numbers | Unverifiable or cost-prohibitive commitments. | Gather load, thresholds, and SLOs with business and operations owners. |

## 12. Practice Exercise: Turning Requirements into a Capability Catalog

**Context:** A training organization uses separate learning and HR systems. When an employee completes a mandatory course, the HR system must record the outcome. Some employees retake courses, completion events may be sent twice, the HR system occasionally undergoes maintenance, and managers may only view results for employees within their scope.

**Tasks:**

1. Rewrite at least three business requirements using the pattern *actor – situation – outcome – rule*.
2. Build a catalog of three to five API capabilities named with business verbs. Distinguish behaviors belonging to the learning system from those belonging to the HR system.
3. For one capability, describe inputs, outputs, validation, authorization, states, and recovery from duplicate sends or disconnects.
4. Propose request–response or event mechanisms and explain why they fit the triggers and latency needs.
5. Write two Given–When–Then acceptance criteria: one for duplicate events and one for out-of-scope data access by a manager.

**A reference option for self-check:**

| Need | Possible Capability | Decisions to Finalize |
| --- | --- | --- |
| HR records result when learner completes | Ingest training completion record | Which system is authoritative for completion status, employee/course identifiers. |
| Events may be duplicated or lost | Synchronous result lookup and safe event ingestion by event ID | Deduplication, replay, reconciliation, and rules for retakes. |
| Manager views employee progress | Query training history within authorized scope | Authorization by org structure, data freshness, hiding unauthorized data. |
| Employee retakes a course | Distinguish completion attempts | Whether `(employeeId, courseId, attemptId)` fits business semantics. |

There is no single "right" endpoint list for the exercise above. What matters is proving that **each capability has a clear owner and meaning, serves a source need, has a verifiable contract, and handles critical failure cases**.

## 13. Checklist Before Writing Detailed API Specs

- [ ] Each business requirement is written as an observable outcome with clear triggers and conditions.
- [ ] Consumers, providers, authoritative data sources, and error-handling owners are properly identified.
- [ ] Every capability is named by business behavior and traces back to at least one real need.
- [ ] Capabilities are not confused with endpoints, nor is CRUD assumed sufficient to enforce business rules.
- [ ] Inputs/outputs, identifier semantics, validation, states, and valid state transitions are described.
- [ ] Business invariants, concurrency, duplicates, timeouts, and appropriate recovery paths are documented.
- [ ] Access permissions, sensitive data, and data ownership responsibilities are defined per capability.
- [ ] Sync/async choices are based on when outcomes are needed, latency, and reliability.
- [ ] Performance, availability, and load-limit targets are confirmed and measurable.
- [ ] V1 scope, dependencies, assumptions, and open questions are clearly distinguished with assigned owners.
- [ ] A `requirement → capability → contract → acceptance criteria` matrix exists and covers failure branches.
- [ ] Versioning, backward compatibility, and rollout of semantic or schema changes have been considered.

**Takeaway:** business requirements answer **why** an integration is needed; API capabilities answer **what the system must be able to do**; contracts for request–response, data, HTTP, errors, and events answer **how the parties coordinate**; acceptance criteria answer **whether it was implemented properly**. Maintaining links across these four layers is the foundation for designing APIs that are useful, secure, reliable, appropriately performant, and able to evolve without breaking integration needs.