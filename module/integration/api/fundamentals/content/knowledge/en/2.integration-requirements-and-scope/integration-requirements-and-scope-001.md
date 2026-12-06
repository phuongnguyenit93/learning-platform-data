# Identifying Consumers, Use Cases, and Integration Journeys

> **Chapter:** Defining Integration Requirements and Contract Scope  
> **Module:** INTEGRATION_API_FUNDAMENTALS

## 1. Why Must We Understand Users Before Designing an API?

An API is a **communication contract between systems**: it specifies which party may request what action, how data is sent and received, what outcomes are promised, and how the parties handle abnormal situations. Therefore, picking a path such as `POST /orders` or writing a list of JSON fields right away without knowing who will use it can produce an API with valid HTTP syntax that fails to solve the business process.

For example, an e-commerce business wants to connect with a shipping carrier. The initial request might simply be "we need an API to create a shipment." However, the real questions include:

- Who initiates the shipment: a warehouse clerk, the order management system, or a sales partner?
- Is the shipment created immediately when the order is placed, or only after the warehouse finishes packing?
- Which status does the buyer need to see, within what timeframe, and on which screen?
- If the request is sent twice due to a connection drop, may the system create two shipments?
- Who detects and corrects an invalid delivery address and notifies the buyer?
- If the carrier accepts the request but has not yet issued a tracking number, what should the API caller display?

These answers determine **integration boundaries, request–response design, HTTP statuses, error handling, data, security, reliability, and compatibility**. Identifying consumers, use cases, and integration journeys is the requirements discovery work done before finalizing an API contract.

After this lesson, learners can:

1. Distinguish between end beneficiaries, operators, the system directly calling the API, and the parties responsible for operations.
2. Write integration use cases from business goals, trigger events, preconditions, and desired outcomes.
3. Map cross-system journeys, pointing out where data is handed off, where state changes, and which errors must be handled.
4. Translate journeys into testable API contract requirements while defining the scope of the first version.

## 2. Start with a Stakeholder Map

An integration always involves more roles than just "client" and "server." The beneficiary is not necessarily the party sending the HTTP request; the system calling the API may have no user interface at all.

| Role | Identification Question | Example in the Shipment Creation Flow |
| --- | --- | --- |
| **End beneficiary** | Who expects to receive the business outcome? | The buyer wants to receive the goods and track delivery. |
| **Operator** | Who directly moves the process forward? | The warehouse clerk confirms that packing is complete. |
| **API consumer** (caller) | Which application/service sends requests and reads results? | The order management service sends the shipment creation request. |
| **API provider** | Which system publishes the contract and processes requests? | The shipping carrier's system. |
| **Data owner** | Which system is the authoritative source for each piece of information? | The order system holds purchase info; the carrier manages tracking numbers and delivery statuses. |
| **Business owner** | Who decides the rules and acceptance criteria? | The delivery operations department. |
| **Technical/operations owner** | Who is responsible for monitoring, incident handling, and contract changes? | The integration teams of both companies. |
| **Risk control party** | Who sets requirements for access rights and data? | Security, legal, or data governance teams. |

These are **roles**, not a mandatory organizational chart. One team may wear multiple hats; a single system may also be a consumer in one flow and a provider in another.

### 2.1. Distinguishing Three Commonly Confused Concepts

- **Business user:** needs to accomplish a task, such as a customer support agent wanting to know where a shipment is.
- **Integration actor:** a person or system that generates an event or performs an interaction, such as an automated job triggered when an order is packed.
- **API consumer:** the technical component that actually signs/sends requests or receives notifications, such as `order-service` calling the shipping API using a service identity.

This directly affects security. If `order-service` calls the carrier on behalf of the business system, appropriate service authentication and data authorization are needed. If an application acts **on behalf of a user** to access their personal data, the user's identity and delegated permissions must be established. You cannot look at an HTTP request alone and assume both scenarios share the same authorization approach.

### 2.2. How to Map Consumers

For each party, record at a minimum:

| Field | Meaning |
| --- | --- |
| Role and system name | Specific person/department or application; avoid a generic "user." |
| Goal | The value that party needs to obtain from the integration. |
| Actions and trigger points | At which step that party starts or participates. |
| Data to read/write | List only the data genuinely needed to serve the goal. |
| Permissions | Which objects—and belonging to which unit/customer—may be viewed, created, modified, or canceled. |
| Dependencies and error handler | Which other systems are needed; who resolves issues when failures occur. |

Be sure to interview parties **who do not call the API directly**. Customer support, accounting, operations, and support teams often uncover error branches missed when interviewing only developers.

## 3. Turning Needs into Integration Use Cases

A **use case** describes a business-meaningful goal and the interactions required to achieve it. An endpoint is merely a technical capability; a single use case may span multiple endpoints, webhooks, messages, or manual actions.

Compare:

| Vague Description | Design-Ready Use Case Description |
| --- | --- |
| "Fetch order data." | "When a customer support agent looks up an order ID, display the latest delivery status they are authorized to view." |
| "Sync with warehouse." | "After an order is paid, forward an inventory reservation request to the warehouse and return the reservation success/failure status." |
| "Create shipment." | "After warehouse packing is complete, the order system requests creation of exactly one shipment per delivery, even if the request must be retried due to a timeout." |

### 3.1. Use Case Description Template

Write concisely using the following structure:

| Attribute | Details to Clarify |
| --- | --- |
| ID and name | `UC-01 – Create shipment after packing`. |
| Goal | Observable business outcome. |
| Actors and stakeholders | Who triggers it, who benefits, and which consumer and provider participate. |
| Trigger event | Specific business event or user action. |
| Preconditions | Required data and state before starting. |
| Success flow | Business steps in order, including handoff points between systems. |
| Alternative and error branches | Missing data, slow systems, invalid permissions, duplicate or out-of-order results. |
| Outcome and postconditions | Final state, created data, and which system is responsible for storing it. |
| Constraints | Security, response speed, load limits, traceability, and support needs. |
| Acceptance criteria | Conditions verifiable through testing or reconciliation. |

### 3.2. Complete Example: UC-01 – Create Shipment After Packing

**Context:** A retail platform has its own order system and integrates with a shipping partner. The example below is a hypothetical scenario to illustrate the analysis process, not an actual contract of any specific carrier.

**Triggering actor:** a warehouse clerk completes packing, causing the order system to receive the `PACKED` status. **Consumer:** the order management service. **Provider:** the carrier's API. **Beneficiaries:** the buyer and the operations team.

**Preconditions:** the order is valid; the delivery address and package information have been confirmed; no active shipment exists for the same delivery; the service is authorized to send the required data to the partner.

**Success flow:**

1. The warehouse confirms packing; the order system records the `OrderPacked` event.
2. The order service generates a stable request identifier for this delivery and sends the shipment creation information.
3. The carrier acknowledges receipt of the request. If processed asynchronously, the immediate status is "creating shipment."
4. When the shipment is issued, the order system receives a notification or queries the status, validates it, and records the tracking number.
5. The buyer and customer support see the tracking number along with the appropriate status.

**Exception branches to align on before implementation:**

- Invalid address: the request is rejected with a clear enough reason for staff to fix and resend.
- Timeout after sending the request: it is unknown whether the provider processed it; the consumer must have a way to retry safely or look up by request ID.
- Shipment notification arrives twice: record only one state transition and do not spawn two delivery workflows.
- Notification arrives late or out of order: do not overwrite a newer status with an older one.
- Provider downtime: record the pending work and notify operations using an agreed-upon mechanism.

**Success postconditions:** one delivery has exactly one valid shipment according to business rules; the status and tracking number are stored and traceable back to the initiating request. If the shipment cannot be created, the system keeps a failed or needs-attention status rather than assuming success.

### 3.3. Find All Use Cases, Not Just the "Happy Path"

From the same journey, multiple use cases may emerge:

| ID | Use Case | Who Needs the Outcome? | Example Priority |
| --- | --- | --- | --- |
| UC-01 | Create shipment for packed order | Warehouse, buyer | P0 |
| UC-02 | Track shipment creation and delivery status | Buyer, customer support | P0 |
| UC-03 | Correct information when rejected by provider | Operations | P0 |
| UC-04 | Cancel shipment before handoff | Warehouse, operations | P1 |
| UC-05 | Reconcile lost requests or status mismatches | Support team | P1 |

Here, `P0/P1` are only **example classifications for a hypothetical release**. Actual priorities must be finalized based on business value, frequency, failure impact, technical dependencies, and delivery deadlines.

A useful review technique is examining each use case along four dimensions: **who** performs it, **when** it triggers, **what outcome** is meaningful, and **what happens if it fails**.

## 4. Mapping the Integration Journey Across System Boundaries

A **user journey** shows how a person progresses toward a goal. An **integration journey** explains which interfaces applications and services coordinate through to support that goal. Both perspectives must stay connected: if an API returns success yet the user still cannot see what happened to their order, the journey still has a gap.

### 4.1. Stage-by-Stage Journey Map

| Business Stage | User Expectation | Initiating → Receiving System | Data Handed Off | State and Responsibility |
| --- | --- | --- | --- | --- |
| Place order | Know the order was recorded | Storefront app → Order system | Cart, address within required scope | Order system owns order state. |
| Pack order | Order is ready to ship | Warehouse → Order system | `orderId`, `PACKED` status, package details | Warehouse confirms completion; order system decides eligibility to create shipment. |
| Request shipping | See that delivery has started | Order system → Carrier | Reference ID, address, package specs | Provider acknowledges receipt or rejects request. |
| Issue tracking number | Can look up tracking code | Carrier → Order system | Tracking number, status, correlation ID | Provider owns shipment data; consumer updates its display copy. |
| Track delivery | Know actual progress | Carrier → Order system → UI | Delivery status events | Consumer handles duplicate, late, or missing events. |
| Incident support | Someone is accountable to resolve issues | Support/Ops ↔ both systems | Order ID, request ID, tracking number, error code | Process exists for investigation, data correction, or reconciliation. |

At every handoff point, ask: **what does the sender know for certain, what does the receiver commit to, what does the user see, and who is responsible if the two sides interpret the state differently?**

### 4.2. Sequence Diagram for the Main Flow

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as Buyer
    participant Store as Storefront App
    participant Order as Order Service
    participant Carrier as Shipping API
    participant Ops as Operations
    Buyer->>Store: Place order
    Store->>Order: Record order
    Order-->>Store: Order ID and order status
    Note over Order,Carrier: Once warehouse confirms packing
    Order->>Carrier: POST /v1/shipments + Idempotency-Key
    alt Valid request
        Carrier-->>Order: 202 Accepted + operationId
        Order-->>Store: Creating shipment
        Carrier-->>Order: Notify shipment is ready
        Order-->>Store: Tracking number and new status
    else Invalid data
        Carrier-->>Order: 422 + error details
        Order-->>Ops: Request shipping info correction
    end
```

The diagram illustrates **one hypothetical asynchronous communication option**: `202 Accepted` only confirms that the request was accepted, **not that shipment creation has finished**. If the business and provider support synchronous processing, the outcome and HTTP responses may differ; the choice must be grounded in the clarified journey.

### 4.3. Key Points to Mark on the Diagram

1. **Trigger points:** which business event causes the API call? Can it happen multiple times?
2. **System boundaries:** who governs rules, data, and state before and after the handoff?
3. **Synchronous/asynchronous boundaries:** does the caller need the final outcome immediately, or can it proceed while the request is being processed?
4. **Confirmation points:** receiving an HTTP response, receiving a webhook, reading a status, and confirming a business outcome are distinct events.
5. **Failure and recovery points:** timeouts, invalid data, overload, lost notifications, duplicate sends, and manual interventions.
6. **Observability points:** which keys do the parties use to correlate logs and statuses; who receives alerts, and who performs reconciliation?

Do not draw only the happy path. A good diagram includes at least one realistic error flow and the path back to normal progress.

## 5. From Journey to API Contract Terms

Only after defining requirements should you choose resources, HTTP methods, data structures, and response formats. The following table maps business questions to technical decisions that must be aligned:

| Question from the Journey | API Contract Clause to Clarify |
| --- | --- |
| Who may request shipment creation? | Consumer authentication method, permission scopes, customer/unit-level authorization. |
| How is a single delivery identified? | `orderId`, `shipmentRequestId`, deduplication key, and uniqueness rules. |
| What data does the provider need? | Required fields, data types, formats, allowed values, validation rules, and personal data minimization. |
| When is it considered successful? | Meaning of `201`, `202`, processing status, response structure, and authoritative source of the final result. |
| How long will users wait? | HTTP latency expectations, business processing time, and how pending states are displayed. |
| Where is invalid data corrected? | Stable error codes, field-level messages, distinguishing fixable errors from errors requiring support. |
| What if a timeout or duplicate send occurs? | Idempotency, lookup by request ID, retry/backoff, and key retention limits. |
| What if notifications arrive late? | State model, version/event ordering, deduplication, and reconciliation mechanism. |
| What when the contract changes? | Versioning, backward compatibility, deprecation notice period, and sunset policy. |

### 5.1. An Illustrative Request–Response Slice

Assuming the provider supports asynchronous request intake:

```http
POST /v1/shipments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-7841-attempt-group-1

{
  "shipmentRequestId": "ship-7841-1",
  "orderId": "order-7841",
  "recipient": {
    "name": "Nguyen Van A",
    "phone": "+84xxxxxxxxx"
  },
  "package": {
    "weightGrams": 850
  }
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "op-5501",
  "shipmentRequestId": "ship-7841-1",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-5501"
}
```

This is an **illustrative example**, not a mandatory standard. In a real design, you must also clarify the address, phone number, and which data actually needs to be sent; processing permissions and data retention periods; authentication method; idempotency key TTL; the response when the same key is resent; status lookup; and webhook protection. Never use real tokens or personal data in documentation or test logs.

Some common HTTP outcomes when designing a contract:

| Code | Interpretation in the Hypothetical Use Case |
| --- | --- |
| `201 Created` | The resource has been created at response time; may provide the resource URI. |
| `202 Accepted` | The request has been accepted for further processing; business completion is not yet guaranteed. |
| `400 Bad Request` | Invalid request syntax or shape. |
| `401 Unauthorized` | The request lacks valid authentication credentials. |
| `403 Forbidden` | The identity was recognized, but it is not permitted to perform the action. |
| `409 Conflict` | The request conflicts with the current state according to defined rules. |
| `422 Unprocessable Content` | The structure is readable, but the data fails business/validation rules. |
| `429 Too Many Requests` | The caller exceeded the rate limit. |
| `500/503` | Provider-side error or service temporarily unavailable; do not assume the prior operation did not occur. |

Status codes, error schemas, and usage rules must be **consistent with the contract agreed upon by both parties**. HTTP status names alone do not resolve business semantics.

### 5.2. Turning a Need into a Testable Requirement

Instead of writing "the API must be reliable," state verifiable behavior:

> Given a `shipmentRequestId` and a valid idempotency key, when the consumer resends the same request due to a timeout, the provider does not create an additional shipment for the same delivery; the consumer has a way to determine the current outcome.

This clause leads to concrete test cases: resending the same payload, concurrent sends, losing the first response, sending a different payload with the same key, and looking up status after a retry. Specific limits such as key retention duration must be agreed upon before locking in tests.

## 6. Designing Error Branches Directly into the Journey

Integrations often fail in the boundary between two systems, where business state cannot be inferred merely from whether the HTTP connection succeeded.

| Scenario | Risk to the Journey | How to Clarify at the Requirements Stage |
| --- | --- | --- |
| Timeout after sending | Provider may have accepted it; resending may create duplicates. | Require idempotency and a reference ID for querying/reconciliation. |
| Request accepted but later processing fails | UI reports success too early. | Distinguish `PENDING`, `SUCCEEDED`, `FAILED` and how updates are delivered. |
| Duplicate or out-of-order webhooks | Status is updated repeatedly or regresses. | Deduplication rules, version ordering, valid state transitions. |
| Expired credentials or missing permissions | Calls are rejected. | Specify identity, permission scopes, and proper credential refresh flow. |
| Provider rate limiting | Queue grows, operations delay. | Agree on limits, retry with backoff, retry caps, and alerting. |
| Lost webhook | Consumer lacks final status. | Need a query endpoint, periodic reconciliation, or controlled replay mechanism. |
| Data mismatch between sides | Support and buyer see different outcomes. | Identify authoritative source, update rules, and reconciliation procedure. |
| Business cancellation needed after creation | Both sides may hold conflicting states. | Define cancellation conditions, cancellation outcomes, point of no return, and compensating actions. |

Three key concepts:

- **Retry** is resending an interaction after a recoverable error; uncontrolled retries easily amplify overload or cause duplicate operations.
- **Idempotency** ensures that repeated requests following a defined convention do not cause unintended additional business side effects. An idempotency key is only useful when the provider clearly defines its scope, expiration, and behavior for repeated requests.
- **Eventual consistency** means data copies may not match immediately but converge according to update rules; the journey needs intermediate states and delay handling.

In particular, **never equate "no response received" with "provider has not processed it."** This is why recovery and reconciliation journeys must be defined before choosing a retry mechanism.

## 7. Clarifying Contract Scope for the First Version

A use case may demand many capabilities; not every capability belongs in the same release. The scope must be sufficient to complete an **end-to-end valuable journey**, including minimal error handling, rather than just handing over a data-creation endpoint.

### 7.1. Scoping Example

| Area | In Scope for V1 (Example) | Out of Scope for V1 (Example) |
| --- | --- | --- |
| Core flow | Create shipment when `PACKED`; look up processing outcome. | Multi-carrier optimization by price and transit time. |
| Statuses | Show processing, created successfully, and rejected. | Delivery forecasting via machine learning models. |
| Recovery | Safe retries; error classification; reconciling requests with unknown outcomes. | Automated multi-party dispute resolution. |
| Security | Consumer authentication; authorization; securing data exchange and webhooks. | Complex permission-management portal for all future partners. |
| Operations | Logs with correlation IDs, essential error alerts, and support runbooks. | Multi-year advanced historical analytics dashboard. |

This is a **hypothetical scope for learning purposes**. A real project must verify whether any "out-of-scope" items are mandatory legal, safety, or business requirements before excluding them.

### 7.2. Four Constraint Groups to Document

**Business and data:** one-delivery/one-shipment rules, trigger conditions, how the authoritative source is determined, address quality, required data, and retention policies.

**Security and privacy:** who may call, which data is accessible per customer scope, mutual authentication, secure transport, webhook protection, logging without leaking sensitive data, and applicable compliance requirements.

**Reliability and operations:** estimated call frequency, peak traffic, expected processing time, timeouts, retry/backoff, rate limits, queue retention duration, monitoring, and reconciliation. Numbers must come from real demand and measurement, not be invented arbitrarily as commitments.

**Contract evolution:** rules for adding optional fields, handling unknown fields, enum/status compatibility, versioning, breaking-change notice periods, and testing responsibilities on each side.

### 7.3. Explicitly Document Assumptions, Dependencies, and Open Questions

Example:

| Type | Content | Party to Confirm |
| --- | --- | --- |
| Assumption | Each delivery has a stable request ID distinct from `orderId`. | Order business owner. |
| Dependency | The provider can query shipment creation status by request ID. | Partner API team. |
| Open question | Which status is sufficient for the buyer to see "handed over to carrier"? | Customer support, operations. |
| Open question | When resending a request with different content under the same idempotency key, how does the API respond? | Partner API team. |
| Dependency | The warehouse system reliably emits the `PACKED` event. | Warehouse team. |

Distinguishing **confirmed facts** from assumptions prevents turning a guess into a contract clause.

## 8. Gathering Requirements with Questions and Evidence

Do not just ask "which endpoints do we need?" Interviews should move from business outcomes to concrete scenarios:

1. **Goal:** "When this integration succeeds, what changes for customers and operations teams?"
2. **Trigger source:** "What exact event allows us to start? Can a single order trigger multiple times?"
3. **Participants:** "Which system calls the API; which system stores the primary state; who fixes data when rejected?"
4. **Data:** "Which information is mandatory, which can be optional, and who validates accuracy?"
5. **Timing:** "What must be known immediately, what may finish later, and what does the user see while waiting?"
6. **Errors:** "What real incidents happen frequently; how does the support team currently resolve them?"
7. **Scale and permissions:** "Events per day, peak load, sensitive data types, and allowed user/partner scopes?"
8. **Success:** "What will we test to confirm the process is ready for production operations?"

Evidence should include observing real operations, anonymized data samples, examples of existing errors, manual workarounds, current policies, and traffic statistics when available. Answers from meetings may need to be cross-checked against actual operational scenarios.

### 8.1. Lean but Complete Handoff Package

At the end of requirements discovery, the API design team should have:

- **Actor–stakeholder map:** participating parties, goals, permissions, data owners, and support owners.
- **Use case catalog:** IDs, priorities, triggers, preconditions, main flows, exception branches, and outcomes.
- **Journey diagrams:** cross-system sequences alongside user-visible statuses.
- **Requirements → contract matrix:** how each need maps to data, operations, responses, errors, security, and acceptance criteria.
- **Release scope:** what is in/out of scope, assumptions, dependencies, finalized decisions, and remaining open questions.

A traceability matrix can be very simple:

| Need | Use Case | Relevant Contract Section | Verification Method |
| --- | --- | --- | --- |
| Do not create two shipments on flaky networks | UC-01 | Idempotency key, lookup by request ID | Send the same request repeatedly; verify only one business outcome occurs. |
| Buyer knows order is being processed | UC-02 | `202`, `PENDING` status, status check endpoint or webhook | Simulate slow processing; verify UI does not claim "created." |
| Staff can fix invalid addresses | UC-03 | Clear validation error codes and error fields | Send incomplete address; verify response and data-correction flow. |
| Ability to investigate missing events | UC-05 | Correlation ID and reconciliation mechanism | Intentionally drop webhook; verify system recovers state. |

## 9. Acceptance Criteria: Testing Journeys Instead of Just Endpoints

An endpoint returning `2xx` only proves a single communication step succeeded. Integration testing must verify **end-to-end outcomes and state consistency**.

Example criteria in Given–When–Then style:

**AC-01 – Successful Creation Flow**

```gherkin
Given a valid order that has been packed and has no shipment yet
When the order system sends a shipment creation request
Then the partner accepts the request according to the contract
And the order system displays the correct intermediate status if still processing
And upon receiving the final result, the tracking number is attached to the right delivery
```

**AC-02 – Lost Response and Retry**

```gherkin
Given the partner may have received the first request but the consumer did not receive a response
When the consumer resends the same request with the agreed idempotency key
Then no second shipment is created for the same delivery
And the consumer can determine the current outcome of the request
```

**AC-03 – Data Error**

```gherkin
Given the delivery address is missing required information
When the order system requests shipment creation
Then the provider rejects it according to the agreed error schema
And the operations team sees an actionable reason to fix the data
And the system does not display a created shipment
```

Additional tests should cover out-of-scope permissions, duplicate events, out-of-order events, lost webhooks, rate limits, compatible schema changes, and reconciliation procedures. Latency metrics and error thresholds should be added to tests once both parties confirm non-functional requirements.

## 10. Common Requirements Analysis Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Starting with a list of endpoints | Missing context and recovery flows. | Sketch goals, actors, and journeys first. |
| Calling every party "user" | Ambiguous permissions and responsibilities. | Distinguish beneficiary, operator, consumer, provider, and data owner. |
| Equating HTTP success with business success | Misreporting state in asynchronous processing. | Define final states, intermediate states, and outcome confirmation. |
| Describing only the success case | Missing design surfaces only when real failures hit. | Add timeouts, retries, invalid data, duplicate events, and reconciliation. |
| Failing to specify the authoritative data source | Two systems overwrite each other or display conflicting views. | Designate the owner for each object/state. |
| Treating every piece of data as mandatory to send | Increases privacy risk, coupling, and change cost. | Identify purpose and minimize data. |
| Writing "must be fast, must be reliable" | Cannot be estimated or tested. | Agree on metrics, thresholds, and measurement methods from real needs. |
| Not recording dependencies and assumptions | Design decisions rest on unverified information. | Maintain an open questions list with confirming owners. |

## 11. Short Practice Exercise

**Prompt:** An online learning platform needs to integrate with a certificate issuance system. When a learner finishes a course, the platform creates a certificate request. Generating the PDF may take a while; learners want to download the certificate as soon as processing finishes. Sometimes the course-completion event is sent more than once.

Complete four tasks:

1. List the beneficiary, triggering actor, API consumer, API provider, certificate data owner, and error-handling team.
2. Write the use case "Issue certificate after course completion" with trigger, preconditions, main flow, error branches, and postconditions.
3. Draw the journey from "learner completes course" to "learner downloads PDF," marking asynchronous processing and status updates.
4. Propose at least three acceptance criteria, including one duplicate-event case and one certificate-issuance failure case.

**Reference hints:** the beneficiary is the learner; a learning service may be the consumer while the certificate service is the provider. The completion event is the trigger, though eligibility for a certificate must be verified. States can be modeled as `REQUESTED → PROCESSING → ISSUED` or `FAILED`. A business key like `(learnerId, courseId, completionId)` *could* identify one issuance, though rules for re-issuance or multiple certificates must be confirmed by the business owner first. The learner only sees a download link when the file is actually ready; duplicate events must not generate two unintended certificates. On issuance failure, a clear status and recovery path are required.

## 12. Self-Check Before Moving to Detailed Design

- [ ] Can state who benefits, who triggers, which application is consumer/provider, and which party owns the data.
- [ ] Every use case has a goal, trigger, preconditions, success flow, error branches, and business outcome.
- [ ] The journey shows every handoff between systems, including wait times and recovery options.
- [ ] Rules exist for duplicate requests, timeouts, invalid data, and late statuses where relevant.
- [ ] Every data requirement and access permission is justified by a real need.
- [ ] HTTP outcomes are distinguished from business completion states; a way exists to query or receive final outcomes.
- [ ] Scope, dependencies, assumptions, and authorized owners for open questions are identified.
- [ ] Key requirements trace to specific contract clauses and acceptance tests.

**Takeaway:** API design begins with **who needs what outcome in which journey**. Only when that is clear enough is there a sound basis for choosing request–response, HTTP semantics, data exchange, error handling, versioning, and commitments on security, reliability, performance, and compatibility that genuinely serve the integration need.