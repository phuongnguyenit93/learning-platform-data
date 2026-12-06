# Distinguishing Event Notifications from Command Requests

> **Chapter:** API Styles and Interaction Models  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

In system integration, two messages may travel over the exact same HTTP connection, queue, or message broker yet carry completely different meanings: **"Order has been packed"** vs. **"Create a shipment for this order."** The first announces a fact that already happened; the second asks another party to perform a new action. Confusing the two leads to blurred ownership, duplicate actions on retry, premature success confirmations, or error flows with no recovery path.

In this module, an API is viewed as a **communication contract between systems**. Beyond request–response shapes, data schemas, and HTTP details, designers must express message intent, command authority, event provenance, when outcomes take effect, error handling, reliability, and compatibility.

After this lesson, you will be able to:

1. Explain the difference between a **command** (a request to perform an action) and an **event notification** (an announcement that an event occurred).
2. Classify messages by **semantics and ownership** rather than transport protocol, topic name, HTTP method, or JSON format.
3. Design flows combining command → outcome → event, including asynchronous execution.
4. State required contract commitments for authentication, idempotency, result delivery, errors, retries, ordering, and event replay.
5. Select interaction models and write acceptance criteria tailored to real integration use cases.

## 1. The First Question: "Already Happened" or "Please Execute"?

Suppose the warehouse confirms an order is packed, and the order management system needs the carrier to issue a shipping label. Three distinct messages arise:

| Message | Kind | Meaning |
| --- | --- | --- |
| `OrderPacked` – "Order packed" | **Event** | The warehouse publishes a fact already recorded within its own domain responsibility. |
| `CreateShipment` – "Create shipment" | **Command** | Fulfillment orchestration asks the authoritative shipping system to create a shipment; success is not guaranteed at send time. |
| `ShipmentCreated` – "Shipment created" | **Event** | The shipping system publishes the business outcome after completing creation successfully. |

The fundamental distinction lies in **intent and contract**:

- A **command** expresses *something the sender wants the receiver to do*. It targets a specific responsible owner, obeys preconditions, and produces a success/failure result that must be communicated clearly.
- An **event** expresses *something the publisher knows has occurred*. The publisher does not need to know or control every interested party; each consumer decides how to react within its own business boundaries.

An event can **trigger** a command: when `OrderPacked` happens, fulfillment decides to send `CreateShipment`. That does not turn `OrderPacked` into a command. Conversely, executing a command can produce one or more events. That interplay is standard across integrated systems.

### 1.1. Distinguishing from Queries

A third essential interaction type is a **query**: requesting to read data without intending any business state change.

| Statement | Kind | Expected Outcome |
| --- | --- | --- |
| "Where is the shipment for order 1001 right now?" | Query | Returns data subject to contract freshness and permissions. |
| "Create a shipment for order 1001." | Command | Authoritative system accepts or rejects creation. |
| "Shipment 1001 was created at 09:30." | Event | Other systems are notified of the completed state change. |

A `GET` often serves a query; a `POST` can carry a command **or** deliver an event via webhook. **Semantics**—not the HTTP method—determine the interaction type.

## 2. Comparing Commands and Events Across the Communication Contract

| Criterion | Command – Action Request | Event – Event Notification |
| --- | --- | --- |
| **What does the message represent?** | Something **to be done**. | Something that **already happened / was recorded**. |
| **Sender** | A party with need and authority to request the action. | The authoritative owner publishing facts from its domain/data. |
| **Receiver** | Typically one logically responsible handler; infrastructure may scale worker replicas. | Zero, one, or many independent consumers. |
| **Clear naming** | Imperative verb phrases: `ReserveStock`, `CreateShipment`, `CancelBooking`. | Past-tense facts: `StockReserved`, `ShipmentCreated`, `BookingCancelled`. |
| **Outcome** | Can be accepted, completed, rejected, or failed; requester usually needs the outcome. | Does not mandate subscriber action; each subscriber manages its own handling outcome. |
| **When it takes effect** | After the receiver processes and confirms per contract, possibly asynchronously. | Describes a fact already committed by the source before publication. |
| **Permissions** | Verify the requester has authority to command that resource. | Verify source authenticity, event scope, and subscriber read permissions. |
| **Duplicate delivery** | Can trigger duplicate side effects; requires idempotency or intent deduplication. | Can trigger duplicate consumer reactions; requires deduplication and safe handlers. |
| **Errors** | Business errors must be returned or exposed clearly to the requester. | A subscriber failure never alters the truth already published at the source. |
| **Replay** | Replaying a command asks to re-run an action; must verify safety. | Replaying events rebuilds projections or recovers consumers if handlers tolerate duplicates/reordering. |
| **Contract evolution** | Keep inputs, preconditions, outcomes, and errors stable. | Keep event semantics, payload layout, versions, and reader compatibility stable. |

**Note on fan-out:** A command may enter a queue with multiple competing workers, yet **logical ownership** remains one action assigned to one system. Conversely, events allow multiple systems to react **independently** to the same fact. Hence the number of receiving instances alone does not distinguish commands from events.

### 2.1. Questions to Classify Any Message

When examining a message, ask:

1. **Who owns the business decision?** Is the sender asking another system to act, or announcing something it already confirmed?
2. **Can the message be rejected by business rules?** "Out of stock, cannot reserve" is a hallmark of a command.
3. **Does the sender need a specific outcome to proceed?** If yes, design a command response/status contract.
4. **Do multiple independent subscribers care about the same fact?** That naturally fits an event.
5. **If one consumer is down, is the source fact still true?** A real business event does not become "un-happened" just because a consumer lags.

## 3. An Integration Journey Combining Both

In the following example, the warehouse is authoritative for packing; fulfillment decides when to initiate shipping; the shipping service is authoritative for creating shipments. Assume both HTTP and event channels are supported.

```mermaid
sequenceDiagram
    autonumber
    participant W as Warehouse system
    participant B as Broker / webhook
    participant F as Fulfillment coordinator
    participant S as Shipping API
    participant O as Order system
    W->>W: Record order-1001 as PACKED
    W-->>B: Event OrderPacked (v5)
    B-->>F: Deliver OrderPacked event
    F->>F: Verify order is eligible to ship
    F->>S: Command CreateShipment (idempotency key)
    S-->>F: 202 Accepted + operationId
    Note over F,S: 202 only confirms receipt, not completion
    S->>S: Process and create shipment ship-501
    S-->>B: Event ShipmentCreated
    B-->>F: Deliver ShipmentCreated event
    B-->>O: Deliver ShipmentCreated event
    F->>F: Mark shipping step completed
    O->>O: Attach shipment ID to order copy
```

Interpreted by **ownership boundaries**:

1. **Warehouse emits `OrderPacked`** after durably recording packing per its rules. That is an accomplished fact, not "asking someone to pack."
2. **Fulfillment receives the event** and decides whether to request shipment—checking address, permissions, or order status first.
3. **Fulfillment sends `CreateShipment`**. This command targets the shipping system, which may reject it if data is invalid or unauthorized.
4. **Shipping accepts the task**, though `202 Accepted` does not prove the shipment already exists.
5. **Once the shipment truly exists, the source emits `ShipmentCreated`**. Multiple consumers can update projections, send notifications, or trigger subsequent steps.

This flow could send the command via a queue instead of HTTP. **Changing transport does not change the nature of a command.** Likewise, a webhook arrives over HTTP POST, yet a payload announcing `ShipmentCreated` remains an event.

### 3.1. Failure Paths Must Be Modeled Explicitly

Suppose the shipping address is invalid. The shipping service can reject the command immediately during synchronous validation, or accept it for async processing and fail later. Both paths must be designed cleanly:

- **Rejected on command receipt:** return an error HTTP status with actionable error details, or send a command-rejection reply on the queue protocol.
- **Accepted then failed during execution:** transition `operationId` to `FAILED` with a reason code; if using result events, emit `ShipmentCreationFailed` per published convention.

The name `ShipmentCreationFailed` here states **the fact that one processing attempt failed**. It does not mean an existing shipment was "deleted" or the order was cancelled. Consumers must know exactly which entity and attempt is referenced.

## 4. Payload Design: Similar-Looking JSON, Different Meanings

A **command envelope** should tell the receiver **who asks for what, on which entity, under which unique intent, and within what scope**.

Illustrative asynchronous command in JSON:

```json
{
  "messageId": "msg-cmd-208",
  "messageType": "CreateShipment",
  "schemaVersion": "1.0",
  "commandId": "cmd-create-ship-order-1001",
  "correlationId": "flow-order-1001",
  "requestedAt": "2026-11-27T08:00:00Z",
  "requestedBy": "fulfillment-service",
  "targetService": "shipping-service",
  "payload": {
    "shipmentRequestId": "shipreq-order-1001",
    "orderId": "order-1001",
    "packageWeightGrams": 850
  }
}
```

Illustrative **event**, emitted only after the source confirms shipment creation:

```json
{
  "eventId": "evt-shipment-501-created",
  "eventType": "ShipmentCreated",
  "schemaVersion": "1.0",
  "source": "shipping-service",
  "subject": "shipments/ship-501",
  "subjectVersion": 1,
  "correlationId": "flow-order-1001",
  "causationId": "cmd-create-ship-order-1001",
  "occurredAt": "2026-11-27T08:00:09Z",
  "data": {
    "shipmentId": "ship-501",
    "shipmentRequestId": "shipreq-order-1001",
    "orderId": "order-1001",
    "status": "CREATED"
  }
}
```

These field names and formats are **contract examples**, not mandatory schemas across all message brokers or vendors. Clear semantics are what count:

| Field | Purpose | Caveats |
| --- | --- | --- |
| `messageId` | Identifies a message at the transport level. | Retries can generate a new message for the same intent; do not use as a business uniqueness key unless contracted. |
| `commandId` or `shipmentRequestId` | Links retries of the **same business intent**. | Idempotency rules must define scope, retention, and same-key/different-payload conflicts. |
| `eventId` | Identifies a published event; supports dedup/replay. | One event can be delivered multiple times. |
| `eventType` / `messageType` | Declares business meaning and expected schema. | Names never replace documented emit/receive preconditions. |
| `source` | Authoritative system emitting the event. | Receivers must authenticate origin via transport security, not trust a raw JSON string. |
| `subject` and `subjectVersion` | Identifies target resource and comparable version within source scope. | Never infer global ordering by comparing versions across different objects. |
| `correlationId` | Ties interactions belonging to one end-to-end flow. | Used for tracing; does not provide idempotency. |
| `causationId` | Links an event to the command/event that caused it. | Useful for root-cause analysis; optional per design. |
| `requestedAt` / `occurredAt` | Timestamp when requested / when business event occurred. | Clocks skew across systems; never treat timestamps as strict ordering. |
| `schemaVersion` | Tells consumers how to decode payload layout. | Schema version differs from resource state version. |

### 4.1. Commands Need Clear Preconditions and Targets

Effective commands avoid generic names like `DoSomething` or `RunProcess`. Name them after business actions and clarify:

- **Target:** create a shipment for `order-1001` or for one specific delivery attempt?
- **Preconditions:** order is packed, no active shipment exists for this attempt, sender is authorized.
- **Business rules:** are duplicates allowed; if address is wrong, can it be corrected and resubmitted?
- **Outcome:** shipment ID, `SUCCEEDED/FAILED` status, lookup path, and result retention duration.
- **Expiration:** response/completion deadline, timeout, and command expiration if supported.

A syntactically valid command can still be **legitimately rejected by business rules**. APIs must distinguish rule rejections from transient technical failures.

### 4.2. Events Must Define Exactly What Fact Was Published

Emit `ShipmentCreated` only when "the shipment has been created" **is genuinely true at the source**. If the provider only queued the request, an accurate event name at that milestone would be `ShipmentRequestAccepted`, if acceptance itself is a business state consumers care about. Those two events are **not interchangeable**.

Event design must clarify:

- Which truth belongs to which source, confirmed at which milestone?
- Does the event carry **only identifiers** or a **partial state snapshot** to reduce callbacks?
- May consumers update read models directly from the event or must they query the source API?
- Is the event a pure change **notification** or **event-carried state transfer**?
- Can results later be amended or cancelled; if so, which follow-up events express that change?

Fat events containing full state reduce read-API calls while increasing schema-governance and sensitive-data obligations. Size payloads for consumer needs rather than dumping internal domain objects onto the event bus.

## 5. Do Not Classify Messages by HTTP, Kafka, or Queue

Illustrative transport mappings:

| Protocol / Mechanism | How Can a Command Travel? | How Can an Event Travel? |
| --- | --- | --- |
| **HTTP** | Client sends `POST` requesting shipment creation. | Provider sends `POST` webhook `ShipmentCreated` to consumer. |
| **gRPC/RPC** | Invokes `CreateShipment` method with typed request and response. | Streams events or subscriptions per contract. |
| **Message broker** | Sends `CreateShipment` to a destination with one logical owner. | Publishes `ShipmentCreated` to any number of interested subscriptions. |
| **Task queue** | Worker pulls command, executes, and records/publishes outcome. | Can deliver events to one consumer via its own subscription queue. |

**HTTP POST is not automatically a command**; event webhooks also use POST. Conversely, a Kafka record is not automatically an event; a topic can carry commands if designed that way. Look at **intent, authority, feedback expectations, and lifecycle**.

### 5.1. HTTP Command Example: Requesting Shipment Creation

Suppose the provider creates shipments asynchronously:

```http
POST /v1/shipment-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-1001-shipment-attempt-1

{
  "shipmentRequestId": "shipreq-order-1001",
  "orderId": "order-1001",
  "packageWeightGrams": 850
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/shipreq-order-1001

{
  "requestId": "shipreq-order-1001",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/shipment-requests/shipreq-order-1001"
}
```

`202 Accepted` means the request was accepted for processing per contract, **not that the shipment already exists**. The consumer must poll `requestId` or receive the final outcome via an agreed channel. When executed synchronously and returning the newly created entity, the provider can return `201 Created` where appropriate.

### 5.2. HTTP Event Example: Receiving a Shipment-Created Webhook

The shipping provider sends:

```http
POST /webhooks/shipping-events HTTP/1.1
Content-Type: application/json
X-Event-Id: evt-shipment-501-created
X-Signature: <example-signature>

{
  "eventId": "evt-shipment-501-created",
  "eventType": "ShipmentCreated",
  "source": "shipping-service",
  "subject": "shipments/ship-501",
  "subjectVersion": 1,
  "occurredAt": "2026-11-27T08:00:09Z",
  "data": {
    "shipmentId": "ship-501",
    "orderId": "order-1001",
    "status": "CREATED"
  }
}
```

Once the receiver **authenticates the webhook and durably persists it for further handling**, a contract might specify returning `202 Accepted`. Another contract might return `200 OK` or `204 No Content` after processing finishes. **HTTP 2xx represents the delivery acknowledgment agreed by both parties**—not proof that all downstream consumers synced or finished business work.

When using signatures or webhook auth, document exact signed bytes, verification steps, replay windows, and key rotation. The `X-Signature` placeholder above is **not a complete authentication scheme**.

### 5.3. Same Fields, Opposite Direction of Responsibility

Compare:

```json
{ "type": "CancelShipment", "shipmentId": "ship-501", "reason": "ORDER_CANCELLED" }
```

```json
{ "type": "ShipmentCancelled", "shipmentId": "ship-501", "reason": "ORDER_CANCELLED" }
```

`CancelShipment`: the sender **wants to cancel**; the receiver can reject if the parcel already shipped or caller lacks permission. `ShipmentCancelled`: the publisher **confirms it was cancelled** under source rules; consumers update their state accordingly. Changing just a few letters in `type` completely alters when truth takes effect, error handling, and ownership.

## 6. Command Lifecycle: "Received" Is Not "Done"

For long-running commands, define an explicit lifecycle. Here is an illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Valid request received at transport layer
    RECEIVED --> REJECTED: Rejected on input/permission checks
    RECEIVED --> PENDING: Accepted for processing
    PENDING --> PROCESSING: Worker starts
    PROCESSING --> SUCCEEDED: Business effect completed
    PROCESSING --> FAILED: Business error or unrecoverable failure
    PENDING --> FAILED: Expired / terminated per policy
    REJECTED --> [*]
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Not every system needs to expose all these states. Still, the contract must answer: **at what level was it accepted**, is retrying safe, when may consumers treat the operation as complete, how are terminal error codes retrieved, and who resolves stuck requests.

| Aspect | Synchronous Command | Asynchronous Command |
| --- | --- | --- |
| Initial call outcome | Returns final result or error immediately. | Usually returns acceptance and tracking ID. |
| Learning final outcome | Read response per contract. | Poll status, receive result event, or receive agreed callback. |
| Timeout | Unsure whether provider executed the action. | Unsure whether command was accepted; must still track progress afterward. |
| Safe retry | Depends on operation idempotency or idempotency keys. | Requires the same rules plus duplicate-message protection. |
| Displayed status | Can show completion immediately if response confirms it. | Must distinguish `PENDING/PROCESSING` from `SUCCEEDED`. |

### 6.1. Do Not Rely Solely on Events as Command Feedback Just Because "Eventual" Is in the Name

Final command results can be **returned in the response**, **queried by ID**, **delivered via callback**, or **published as business events**. Pick based on duration, consumer count, network constraints, and audit needs.

For instance, `ShipmentCreated` can both inform interested systems and signal completion to the requester. Even then, the requester still needs a fallback path when events go missing: `GET /v1/shipment-requests/{requestId}` or a supported reconciliation API. **Missing an event does not prove the command failed to run.**

## 7. Idempotency and Deduplication: Both Sides Share Responsibility

Networks can drop between command execution and response transmission. Brokers can redeliver events when acknowledgments are lost. Systems must therefore anticipate **duplicate deliveries**, even when messages normally arrive once.

### 7.1. Re-Sent Commands: Preventing Duplicate Side Effects

Two requests:

```text
Attempt 1: CreateShipment(commandId=cmd-1001, requestId=shipreq-1001)
           -> provider creates ship-501; response drops
Attempt 2: CreateShipment(commandId=cmd-1001, requestId=shipreq-1001)
           -> provider recognizes the same intent and returns the existing result
```

A business invariant might be "one delivery attempt creates **at most one active shipment**." To uphold it, the provider must define key scope, retention duration, payload comparison rules, and behavior when the same key arrives with different data. Consumers must also **keep the same key across retries of the same intent** instead of generating fresh keys on every retry.

Idempotency does not mean an order can never have two shipments across its entire lifetime: business rules may permit multiple **delivery attempts** or recreating after cancellation. Keys must match the true business unit—such as `shipmentAttemptId`—rather than blindly locking `orderId` forever.

### 7.2. Redelivered Events: Preventing Duplicate Reactions

If `ShipmentCreated(eventId=evt-501)` arrives twice, a consumer must not send two duplicate emails or create two duplicate shipment records. One approach is persisting processed `eventId`s within the appropriate data scope and ensuring state changes plus deduplication writes execute safely under concurrency.

When a handler produces external side effects (sending email, charging cards, calling third-party APIs), merely recording "processed" in a local DB **does not guarantee** the external effect happens once. Pair with target-side idempotency or reconciliation workflows.

### 7.3. Redelivery, Ordering, and Lost Messages

| Issue | Impact on Commands | Impact on Events |
| --- | --- | --- |
| **Duplicate delivery** | May execute the action twice. | Consumer may update or notify twice. |
| **Lost response/ack** | Sender does not know if command arrived/ran. | Source does not know if subscriber persisted event and may resend. |
| **Out-of-order arrival** | Dependent commands may execute out of precondition order. | Older state can overwrite newer state in consumer projections. |
| **Severe delay** | Command may no longer be valid against current state. | Event remains historically true yet must be applied by version/source rules. |
| **Unprocessable** | Record `FAILED`/reject, notify requester, provide recovery path. | Bounded retries, isolate poison messages, and reconcile data. |

For events carrying `subjectVersion`, consumers can ignore already-applied or older versions **provided** the source guarantees monotonic per-entity versions and defines gap-handling rules. Never treat timestamps as total order because clocks skew and events arrive late.

### 7.4. Scope "Exactly Once" Carefully

Messaging platforms may advertise single-processing guarantees within the **specific boundary** of their broker and internal transactions. That never automatically spans HTTP calls, external databases, emails, and external partners. In integration contracts, express **observable business invariants** (e.g., never create two shipments for the same attempt) and specify the idempotency/reconciliation mechanisms enforcing them.

## 8. Ownership on Failure: Commands Can Fail; Published Events Stay True

A command is not an accomplished fact until the authoritative owner decides and confirms it. A published event asserts a fact the source owns—and corrects only by emitting compensating/corrective events per rules.

| Scenario | Appropriate Interpretation and Handling |
| --- | --- |
| `CreateShipment` rejected due to bad address | Provider returns actionable validation error; requester fixes data and sends appropriate intent. |
| Command accepted, no tracking number yet | Requester keeps processing status, polls or awaits final result; never reports shipment created prematurely. |
| `ShipmentCreated` emitted, email consumer failing | Shipment **still exists**; email consumer retries or replays its reaction. |
| `ShipmentCreated` delivered twice | Consumer applies safely without duplicate alerts or writes. |
| Source mistakenly emitted `ShipmentCreated` due to bug | Source issues corrective adjustments/cancellations per rules; never ask consumers to silently "pretend it didn't happen." |
| Cancel command arrives after parcel is delivered | Provider rejects or shifts to return/compensation workflow; never treat the cancel command as a `ShipmentCancelled` event. |

### 8.1. Choreography vs. Orchestration

Two common coordination styles:

- **Orchestration:** a coordinator tracks progress, decides when to send `CreateShipment`, handles responses, and manages failures. Flow ownership is centralized and visible, while coordinator reliability must be protected.
- **Choreography:** components react to events they subscribe to—e.g., `OrderPacked` triggers shipping directly. Dependencies and failure paths across multiple consumers need careful design so overall workflows stay observable.

Orchestration does not mean commands only, nor does choreography mean events only. Real journeys combine both. What matters is **who decides and owns each action**, who publishes facts, and who recovers failed steps.

### 8.2. Compensating Actions Do Not Erase History

Suppose a shipment is created and then the order cancels. Do not erase evidence that `ShipmentCreated` happened. When rules allow, the orchestrator sends a `CancelShipment` command; once the provider actually cancels it, it emits `ShipmentCancelled`. Compensation creates **new auditable facts** rather than pretending past events never happened.

## 9. Reliability When Publishing Events and Receiving Commands

When a source mutates state and must emit an event, prevent "DB committed yet event never published." A **transactional outbox** writes business state and an outbox event record inside one local database transaction, while a separate relay publishes from the outbox. This closes the source-to-broker gap, though receivers must still tolerate **duplicates**.

On the receiving side, use an **inbox/deduplication** record or persist events to durable storage before acknowledging. Define guarantees per actual stack rather than claiming "having a queue prevents all data loss."

```mermaid
flowchart LR
    C[Command CreateShipment] --> H[Command handler]
    H --> V{Preconditions valid?}
    V -- No --> F[Return error / record FAILED]
    V -- Yes --> T[Transaction writes shipment and outbox]
    T --> R[Return SUCCEEDED or contracted status]
    T --> P[Publisher reads outbox]
    P --> B[Broker: ShipmentCreated]
    B --> S1[Order consumer]
    B --> S2[Notification consumer]
    S1 --> D1[Dedup + update projection]
    S2 --> D2[Dedup + send notification]
```

This diagram illustrates one implementation choice. In real shipping integrations, obtaining a carrier label may involve external calls outside a DB transaction; in that case, clearly define the **business confirmation point** and per-step recovery.

### 9.1. Retries Must Have Bounds and Exit Paths

Design must address:

1. Which errors are retryable (transient network, overload) vs. requiring data/permission fixes first.
2. Max attempts, exponential backoff, and jitter to prevent overload amplification.
3. Command expiration deadlines and rules for discarding stale commands.
4. Where unprocessable messages or failed request records go, plus triage and support workflows.
5. Lookup/reconciliation APIs so requesters discover final outcomes when acks or result events drop.

A message sitting in a dead-letter queue **has not been resolved at the business level**. Operational ownership is needed to inspect, fix, or safely replay it.

## 10. Security: Authority to Command vs. Permission to Receive Events

Both commands and events require security, with distinct permission boundaries:

| Topic | Command | Event |
| --- | --- | --- |
| **Authentication** | Identify command sender and represented service/user. | Verify provider is genuinely the source (signatures, mTLS, agreed broker auth). |
| **Authorization** | Is sender permitted to request this action on that entity and tenant? | Is subscriber permitted to receive events/data for that entity and tenant? |
| **Replay protection** | Idempotency, expiration windows, stale-request checks, valid credentials. | Signatures, timestamps/nonces, eventId dedup; block malicious replays. |
| **Sensitive data** | Send only fields needed to execute the action. | Publish only fields authorized subscribers need; limit PII fan-out. |
| **Audit trail** | `commandId`, requester, outcome, rejection reason. | `eventId`, source, subject, version, consumer apply/failure logs. |

**Never trust a JSON field like `requestedBy` or `source` solely because it appears in the payload.** Identity and permissions must come from verified transport/authentication mechanisms cross-checked against payload targets.

For instance, a sales system may request shipments for orders in its own tenant, yet never cancel shipments belonging to another tenant. Similarly, an analytics consumer may receive stripped events without street addresses, while fulfillment receives full delivery details.

## 11. Performance, Freshness, and Compatibility

Choosing command vs. event **does not directly dictate** sync/async, fast/slow, or strong/eventual consistency. Those properties stem from protocols and implementations specified in the contract.

| Constraint | What to Clarify |
| --- | --- |
| **Result timing** | Does the requester need the outcome immediately to proceed, or can it wait on `PENDING`? |
| **Interested parties** | Is one caller directing one owner, or must multiple consumers react to one fact? |
| **Slowness/disconnect tolerance** | Are queues, retries, deadlines, and reconciliation in place? |
| **Freshness** | How much lag before events reach subscribers is acceptable? When do read channels reflect the source? |
| **Load and limits** | Peak command rates, event emit rates, consumer backlog risk? |
| **Compatibility** | If fields are added, enums expand, or emit milestones/command completion rules change, do old consumers still behave correctly? |

Versioning must guard **semantics**:

- Redefining `ShipmentCreated` from "tracking number issued" to "request queued" **breaks semantics** even when JSON stays identical.
- Adding a new `status` enum value can break consumers using rigid switch/case logic without compatibility rules.
- Adding optional fields is usually safer if consumers ignore unknown fields—verify with real consumers.
- Tightening required inputs or command permissions can reject older consumers; provide migration plans.

HTTP APIs can be documented with **OpenAPI** and message/event contracts with **AsyncAPI**. Specification formats capture shapes and endpoints, while **business rules, terminal states, errors, and emission conditions** must still be written clearly enough to test.

## 12. Choosing Command, Event, or Query for a Need

| Practical Need | Start With | Rationale |
| --- | --- | --- |
| User wants to see current shipment status | **Query** | Reads current truth under contracted freshness and permissions. |
| Warehouse wants carrier to create a shipment | **Command** | Requests a new action from an authoritative decision-maker. |
| Carrier wants to announce shipment was created | **Event** | Broadcasts an accomplished fact to any interested listeners. |
| Payment needs to capture funds for a transaction intent | **Command** | Sensitive side effect requiring idempotency and explicit terminal result. |
| Payment records funds captured successfully | **Event** | Business fact triggering accounting, shipping, and notifications. |
| Checkout asks inventory to reserve stock | **Command** | Must verify availability and accept or reject atomically. |
| Inventory announces stock was reserved | **Event** | Downstream systems act on the confirmed state to proceed. |
| Platform needs services to sync profile updates | **Event**, optionally paired with **query** | Consumers update local copies; queries recover missed events. |
| Admin requests order cancellation | **Command** | Cannot treat as "cancelled" until the authoritative system processes it. |

### 12.1. Quick Decision Tree

```mermaid
flowchart TD
    A[Why do the systems need to communicate?] --> B{Only need to read data?}
    B -- Yes --> Q[Query: define source, permissions, and freshness]
    B -- No --> C{Want another system to perform an action?}
    C -- Yes --> CMD[Command: define owner, permissions, result, and retries]
    C -- No --> D{Announcing a recorded fact?}
    D -- Yes --> EVT[Event: define source, emit timing, subscribers, and replay]
    D -- No --> R[Clarify requirements and ownership]
```

This is a guide, **not an exhaustive classifier**. One workflow may start with a query, send a command, and observe outcomes via events. The deliverable is a **clear contract for each interaction**, not merely an architectural label.

## 13. Additional Example: Stock Reservation and Low-Stock Alerts

Suppose an online store has two rules:

- "When a buyer checks out, reserve the required quantity or reject the order."
- "When available stock drops below threshold, notify the purchasing team."

These two requirements call for two distinct patterns:

**Command `ReserveStock`** goes to the authoritative inventory system. The provider checks available quantity, handles concurrency, and prevents overselling, returning reservation success or an insufficient-stock error. Retries must preserve intent and avoid reserving twice.

**Event `StockBelowThreshold`** is emitted by inventory **after** detecting and recording the threshold crossing per its rules. Purchasing may open a restock proposal; alerting may send a message; analytics may record the event. No consumer should treat that notification itself as a mandatory purchase order.

When purchasing decides to reorder stock, that becomes a new **command** `CreatePurchaseOrder` sent to procurement; once created, procurement can emit the **event** `PurchaseOrderCreated`.

```mermaid
flowchart LR
    A[Checkout] -->|Command ReserveStock| I[Inventory]
    I -->|Event StockReserved| F[Fulfillment]
    I -->|Event StockBelowThreshold| N[Notification]
    I -->|Event StockBelowThreshold| P[Procurement policy]
    P -->|Command CreatePurchaseOrder| PO[Procurement system]
    PO -->|Event PurchaseOrderCreated| E[Reporting]
```

**Lesson on decision ownership:** the "low stock" event supplies a fact; whether to reorder belongs to the system holding procurement authority. Never confuse an event meaning "threshold crossed" with a committed purchase.

## 14. Acceptance Criteria: Testing True Semantics

The examples below use Given–When–Then syntax to test **observable behavior** without prescribing specific storage or brokers.

### AC-01 — Command Counts as Complete Only Upon Business Outcome

```gherkin
Given order-1001 is packed and has no shipment for this delivery attempt
When fulfillment sends command CreateShipment
And the API returns 202 Accepted with status PENDING
Then fulfillment does not mark the shipment as created
And transitions to complete only after receiving or querying SUCCEEDED
And handles FAILED or timeout outcomes appropriately
```

### AC-02 — Retrying the Same Command Creates No Duplicate Side Effects

```gherkin
Given the provider already created a shipment for commandId cmd-create-ship-order-1001
And the first response was lost due to a network error
When the requester resends the same intent using the contracted idempotency key
Then the provider does not create a second shipment for the same attempt
And the requester can retrieve the outcome or created shipment ID
```

### AC-03 — Published Events Do Not Depend on Any Single Consumer

```gherkin
Given the source created shipment ship-501 and emitted event ShipmentCreated
And the notification consumer is temporarily down
When the order system receives and applies the event
Then the order system records the created shipment
And the notification consumer can recover via redelivery or reconciliation
And the notification consumer failure does not reverse ShipmentCreated at the source
```

### AC-04 — Duplicate and Stale Events Do Not Regress State

```gherkin
Given a consumer already applied eventId evt-501 and source state version 8
When eventId evt-501 is redelivered
And an event with version 7 arrives after version 8
Then the consumer triggers no duplicate business effect from evt-501
And does not overwrite version 8 state with version 7
And the system logs the skip/reconciliation per contract
```

### AC-05 — Command Permissions and Errors Are Enforced

```gherkin
Given consumer A lacks permission to create shipments for tenant B's orders
When consumer A sends command CreateShipment for such an order
Then the provider rejects it per authorization policy
And neither creates a shipment nor emits ShipmentCreated for the rejected request
And the response leaks no sensitive details about tenant B
```

## 15. Common Pitfalls When Choosing Interaction Models

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Naming every message `SomethingEvent` even when requesting an action | Blurs execution ownership and rejection paths. | Identify the authoritative owner and name commands/events by intent. |
| Treating every `POST` as a command | Misclassifies event-notification webhooks. | Classify by intent and semantics, not transport method. |
| Treating every broker message as an event | Omits outcome design for async commands. | Document target, commandId, statuses, and result lookup. |
| Emitting `ShipmentCreated` immediately upon receiving a request | Consumers believe work is done and display false state. | Emit only once business conditions are committed; use separate accepted states. |
| Generating a fresh ID on every command retry | Executes multiple side effects for one intent. | Preserve stable idempotency keys and define payload-conflict rules. |
| Treating webhook HTTP 2xx as completion across all subscribers | Hides slow or failed downstream handling. | Define ack level, monitoring, and reconciliation clearly. |
| Deduplicating events without handling out-of-order delivery | Projections can regress to stale states. | Include version/sequence rules and transition guards. |
| Providing no lookup path when result events drop | Requesters hang forever even after commands succeed. | Expose status APIs, replay, or reconciliation via stable IDs. |
| Publishing events before durable source commits | Consumers observe phantom changes that later roll back. | Align emit boundaries with commits using reliable publishing (e.g., outbox). |
| Broadcasting PII onto an event bus | Consumers receive data beyond need or authorization. | Authorize subscribers, minimize payloads, and enforce retention and audits. |
| Changing event semantics while keeping the same name/schema | Older consumers misinterpret business state. | Govern semantic versions alongside compatibility plans. |

## 16. Practice Lab: Issuing Certificates Upon Course Completion

**Context:** A learning platform records when a learner meets course completion criteria. A separate certificate service owns issuing certificate numbers and generating PDF files. PDF generation can take time; completion events are occasionally redelivered; and learners may retake a course to earn a new certificate. Learners must see an "issuing" status before a download link appears.

Complete these tasks:

1. Name **two events** and **one command** for this journey; identify the authoritative source or handler for each.
2. Sketch the sequence from "course completed" to "learner downloads certificate," including an intermediate state and one failure branch.
3. Design JSON examples for one event and one command containing source, subject, request ID, correlation, and version fields.
4. Explain how to avoid issuing duplicates when the same completion event arrives twice while still permitting legitimate *retakes*. Propose a business key and note what to confirm with business stakeholders.
5. Distinguish the meanings of `202 Accepted` on the issuance command, the `CertificateIssued` event, and the status-lookup API response.
6. Write at least three Given–When–Then criteria covering repeated commands, duplicate events, and certificate service failure after acceptance.

### Reference Guide

| Element | Option to Consider |
| --- | --- |
| Input event | `CourseCompleted` emitted by the learning platform **after** confirming completion per rules. |
| Command | `IssueCertificate` sent by orchestration to the authoritative certificate service; requires `completionAttemptId` or stable intent ID. |
| Success event | `CertificateIssued` emitted by the certificate service once the certificate is valid and ready per contract. |
| Failure event | `CertificateIssuanceFailed` if architecture models failures as domain events for that issuance attempt. |
| Displayed states | `PENDING` / `PROCESSING` / `ISSUED` / `FAILED` per contract; show download button only once the PDF is ready and user is authorized. |
| Handling retakes | Key on `(learnerId, courseId, completionAttemptId)`, **provided** business owners confirm one certificate per completion attempt. |
| Recovery path | Query by `issuanceRequestId`, idempotency in certificate service, and reconciliation if result events drop. |

A system is sound not because it uses Kafka or HTTP, but because **command promises are verifiably fulfilled and events report truth at accurate milestones**, with authorization, error handling, and recovery firmly defined.

## 17. Pre-Contract Sign-Off Checklist

- [ ] Every interaction is classified as query, command, or event by **business purpose**.
- [ ] Commands specify authoritative owner, preconditions, caller permissions, outcomes, and error formats.
- [ ] Events specify publisher source, truth conditions, subject/version, and emit timing.
- [ ] Receipt acknowledgment is clearly separated from business completion, especially with `202 Accepted`.
- [ ] Requesters can determine final outcomes when responses or events are lost.
- [ ] Idempotency keys for identical command intents and event IDs for deduplication are agreed upon.
- [ ] Handling exists for duplicate, stale, out-of-order, and unprocessable messages.
- [ ] Reliable event publishing, latency, backlog, replay, and reconciliation ownership are assigned.
- [ ] A consumer failure never invalidates a fact already confirmed at the source.
- [ ] Authority to issue commands and permission to subscribe to events are enforced separately; sensitive data is minimized.
- [ ] HTTP/RPC/broker choices align with latency needs, load, availability, and fan-out requirements.
- [ ] Schema versions and **business semantics** are governed together under compatibility rules.
- [ ] Critical messages have acceptance criteria testing success, rejection, and network failure paths.

**Takeaway:** **a command is a request to enact a change**, whereas **an event is a notice of a fact that already happened**. Commands can be rejected or fail; events require trustworthy sources and emit milestones. Well-designed integrations combine both alongside queries where needed, turning semantic differences into explicit contracts covering request–response, data, HTTP, errors, versioning, security, reliability, performance, and compatibility.
