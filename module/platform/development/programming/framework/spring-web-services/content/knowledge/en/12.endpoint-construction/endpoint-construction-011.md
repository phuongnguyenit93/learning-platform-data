# Business Transaction Boundaries and When Responses Are Built

In **Spring Web Services (Spring-WS)**, the endpoint sits at the boundary between **SOAP messages** and **application business logic**. For operations with side effects such as creating an order, the critical question is not merely "does the method return the right JAXB object?"—it is **when data is actually committed, when success may be acknowledged, and what happens if the client misses the response even though the server finished processing**.

This lesson belongs to the **Endpoint Construction** chapter of the `SPRING_WEB_SERVICES` module, grounded in **contract-first** design: XSD/WSDL defines requests/responses; JAXB maps XML; `@Endpoint` orchestrates calls; application services own transactions; and Spring-WS handles SOAP Faults, interceptors, and transport. XML security, WS-Security, certificates, and interoperability testing must integrate into the architecture without conflating **business transactions** with the **SOAP protocol**.

**Core principle:** a response must represent only outcomes that have reached the **commitment milestone** defined in the contract. Instantiating `SubmitOrderResponse` in the JVM does not prove the database committed; nor does a database commit prove the client received the SOAP response.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish DB transactions, business use cases, JAXB response creation, and network delivery of SOAP responses.
2. Place `@Transactional` boundaries cleanly across `@Endpoint`, application services, and repositories.
3. Explain why a Spring transaction proxy commits **before the endpoint receives the service result** in this architecture.
4. Define `ACCEPTED`, `PENDING`, and `COMPLETED` semantics against real durability milestones.
5. Design idempotency, unique constraints, and transactional outboxes to handle retries.
6. Distinguish SOAP Faults from validation, authorization, and rollbacks vs. post-commit failures.
7. Test failure windows, concurrent retries, and wire-level SOAP interoperability.

## 1. Scenario: Client Submits an Order via SOAP

A purchasing system calls `SubmitOrder`. Both sides agree:

- The client sends `requestId`, `buyerId`, and a list of `item`s.
- The server persists the order, assigns `orderId`, and records the acceptance timestamp.
- After the order is stored **durably**, the server returns `status=ACCEPTED`.
- Fulfillment and payment are separate workflows; `ACCEPTED` does **not** mean shipped or paid.
- If the client receives no response, it may retry with the same `requestId` per deduplication rules.

SOAP 1.1 request:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:SubmitOrderRequest>
      <ord:requestId>REQ-2026-0081</ord:requestId>
      <ord:buyerId>BUYER-15</ord:buyerId>
      <ord:items>
        <ord:item>
          <ord:sku>SKU-01</ord:sku>
          <ord:quantity>2</ord:quantity>
        </ord:item>
      </ord:items>
    </ord:SubmitOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Successful response with "durably accepted" semantics:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:SubmitOrderResponse>
      <ord:requestId>REQ-2026-0081</ord:requestId>
      <ord:orderId>ORD-9021</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
      <ord:acceptedAt>2026-11-27T02:45:00Z</ord:acceptedAt>
    </ord:SubmitOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

In this lesson, `ACCEPTED` means the order record and outbox event intent (if applicable) committed inside a successful DB transaction. Another service might define `ACCEPTED` as "enqueued in a durable queue," in which case that commitment milestone must be published explicitly. Never share the same term while client and server interpret it differently.

## 2. Contract-First: XSD Does Not Define Transactions

Sample XSD `orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="RequestIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="8"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Za-z0-9._-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="999"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="OrderItemType">
    <xs:sequence>
      <xs:element name="sku" type="xs:string"/>
      <xs:element name="quantity" type="ord:QuantityType"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="ItemsType">
    <xs:sequence>
      <xs:element name="item" type="ord:OrderItemType"
                  minOccurs="1" maxOccurs="100"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="ord:RequestIdType"/>
        <xs:element name="buyerId" type="xs:string"/>
        <xs:element name="items" type="ord:ItemsType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="ord:RequestIdType"/>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
        <xs:element name="acceptedAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

A document/literal WSDL can expose `SubmitOrder` using the two global elements `SubmitOrderRequest` and `SubmitOrderResponse`. With `DefaultWsdl11Definition`, `Request`/`Response` suffixes serve as naming conventions; with a static WSDL, `wsdl:part/@element` must point to the exact QNames.

**XSD governs XML shape, not when the DB commits.** For example:

- `xs:dateTime` specifies timestamp formatting, not proof it is the physical commit instant. Here `acceptedAt` is captured inside the transaction and persisted upon commit.
- A pattern-valid `requestId` does not mean deduplication is enforced; idempotency requires DB constraints and concurrency handling.
- A client-supplied `buyerId` is not proof of authenticated identity.
- `status=ACCEPTED` is **business semantics** specified alongside the schema; use enums and explicit state definitions in real contracts.

| Contract Decision | Example | Where Enforced |
| --- | --- | --- |
| What does success mean? | Order + outbox record committed | Transactional application service |
| When is `ACCEPTED` returned? | After transactional service returns cleanly | Endpoint + response mapper |
| How does the client retry? | Same `requestId` | Idempotency policy |
| Scope of deduplication key? | Authenticated buyer + `requestId` | DB unique constraint and business logic |
| When are downstream events sent? | Post-commit via outbox publisher | Background process |
| Pre-commit errors? | SOAP Fault per error category | Exception resolver |
| Post-commit errors? | DB does not auto-rollback; client retries/queries | Recovery contract |

## 3. Four Commonly Confused Boundaries

| Boundary | Starts / Ends | Guarantees | Does Not Guarantee |
| --- | --- | --- | --- |
| **SOAP message** | Client sends Envelope; server builds response Envelope | Protocol and payload structure | Database committed |
| **Application use case** | Executes `SubmitOrder` | Business rules and component orchestration | Client received HTTP response |
| **Database transaction** | `begin/commit/rollback` on enlisted resources | Atomicity and durability per DB | External systems processed or response delivered |
| **Network delivery** | Bytes sent, received, parsed by client | If received intact, client knows an outcome | Server knows all client actions after receipt |

A JDBC/JPA transaction **never spans** the HTTP SOAP transport or partner systems automatically. DB commit does not wait for business-level client acknowledgement; if the network drops post-commit, there is no "HTTP rollback" undoing the DB commit.

### 3.1. Timeline on the Happy Path

~~~mermaid
sequenceDiagram
    autonumber
    participant C as SOAP client
    participant D as MessageDispatcher
    participant E as @Endpoint
    participant S as @Transactional service proxy
    participant DB as Database
    participant O as Outbox publisher

    C->>D: SubmitOrderRequest
    D->>D: Parse, route, validate, security
    D->>E: JAXB request
    E->>E: XML DTO → application command
    E->>S: submit(command)
    S->>DB: BEGIN, INSERT order + outbox
    DB-->>S: Operations finished
    S->>DB: COMMIT
    DB-->>S: Commit OK
    S-->>E: SubmissionReceipt
    E->>E: Receipt → JAXB response
    E-->>D: SubmitOrderResponse
    D-->>C: HTTP SOAP response
    O->>DB: Poll outbox after commit
    O->>O: Publish independently
~~~

With **Spring declarative proxy transactions**, a new transaction starts when entering the service through its proxy; commit happens as the transactional method exits normally **before the proxy returns control to the endpoint**. Hence an endpoint creating `SubmitOrderResponse` **after** `useCase.submit(command)` will not construct a success response if committing throws an exception.

Prerequisite: all core writes enlist in that transaction, with no unfinished in-memory async work masquerading as completed. If the service merely publishes an unbacked event and returns, `ACCEPTED` carries weaker guarantees.

## 4. Where Should `@Transactional` Live?

### 4.1. Application Service as Transaction Boundary

~~~text
SOAP/XML → MessageDispatcher → @Endpoint
                                │
                        JAXB DTO → Command
                                │
                                ▼
                       SubmitOrderUseCase
                         @Transactional
                       ┌────────────────────┐
                       │ Business invariants│
                       │ Save order         │
                       │ Save idempotency   │
                       │ Save outbox        │
                       │ COMMIT / ROLLBACK  │
                       └────────────────────┘
                                │
                                ▼
                       Receipt → JAXB response
                                │
                                ▼
                         SOAP XML / HTTP
~~~

Reasons:

1. The transaction starts **after parsing, routing, and pre-checks**, avoiding holding DB connections while reading SOAP requests off the network.
2. The transaction covers a **cohesive use case**: order and outbox commit or roll back together.
3. The business service can be invoked from SOAP, batch jobs, or message consumers without transport coupling.
4. The endpoint isolates XML mapping from persistence, simplifying tests and versioning.
5. SOAP serialization and network I/O stay **outside** the database transaction, preventing prolonged locks.

### 4.2. Why Avoid Putting `@Transactional` on `@Endpoint`?

While technically possible, it is usually suboptimal: it tempts developers to hold transactions across XML mapping, pack business logic into SOAP handlers, and mistakenly assume the transaction stays open until the client receives the response.

`@Transactional` takes effect via Spring's AOP/transaction interceptor—not because of `@Endpoint`. With Spring proxies, it requires proper Spring beans, methods, and invocation paths. If you ever place transactions on an endpoint, explicitly test commit/rollback timing and interaction with endpoint adapters.

### 4.3. Never Hold Transactions Across Network Waits

Never hold a DB transaction open while calling external SOAP/HTTP services, sending emails, waiting on payment gateways, awaiting non-transactional broker ACKs, serializing huge XML, or streaming slow responses. Long transactions amplify lock contention, deadlocks, and connection pool exhaustion.

A DB transaction never makes a remote SOAP call atomic with local writes. Use a transactional outbox or a durable workflow/saga instead.

## 5. Implementation Example: Mapper, Application Service, Endpoint

Assume XJC generated `SubmitOrderRequest`/`SubmitOrderResponse` from global elements with anonymous complex types and standard getters/setters. If your XSD/binding yields `JAXBElement` instead of direct root objects, adapt using the generated `ObjectFactory`.

### 5.1. SOAP-Independent Application Models

~~~java
public record SubmitOrderLine(String sku, int quantity) {}

public record SubmitOrderCommand(
        String requestId,
        String buyerId,
        List<SubmitOrderLine> lines) {
    public SubmitOrderCommand {
        lines = List.copyOf(lines);
    }
}

public record SubmissionReceipt(
        String requestId,
        String orderId,
        Instant acceptedAt) {}
~~~

These are conceptual declarations: in Java, place each public top-level record in its own file and import `java.util.List` / `java.time.Instant`. In real applications, verify `buyerId` against the authenticated principal or derive buyer identity directly from a trusted security context.

### 5.2. Mapper Between JAXB and Application

~~~java
@Component
public class SubmitOrderSoapMapper {

    public SubmitOrderCommand toCommand(SubmitOrderRequest request) {
        List<SubmitOrderLine> lines =
            request.getItems().getItem().stream()
                .map(item -> new SubmitOrderLine(
                    item.getSku(),
                    item.getQuantity().intValueExact()))
                .toList();

        return new SubmitOrderCommand(
            request.getRequestId(),
            request.getBuyerId(),
            lines);
    }

    public SubmitOrderResponse toResponse(SubmissionReceipt receipt) {
        SubmitOrderResponse response = new SubmitOrderResponse();
        response.setRequestId(receipt.requestId());
        response.setOrderId(receipt.orderId());
        response.setStatus("ACCEPTED");
        response.setAcceptedAt(toXmlUtcDateTime(receipt.acceptedAt()));
        return response;
    }

    // Helper toXmlUtcDateTime(Instant) converts to UTC
    // XMLGregorianCalendar suitable for xs:dateTime.
}
~~~

Illustrative code requiring matching imports and helper. `xs:positiveInteger` often maps to `BigInteger` in JAXB, so `intValueExact()` guards against overflow when converting to `int`. XSD validation (1..999) must still run; never assume a JAXB getter is non-null if a test invokes the method directly.

### 5.3. Application Service Owning the Transaction

~~~java
@Service
public class SubmitOrderUseCase {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final Clock clock;

    public SubmitOrderUseCase(
            OrderRepository orders,
            OutboxRepository outbox,
            Clock clock) {
        this.orders = orders;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public SubmissionReceipt submit(SubmitOrderCommand command) {
        // Verify permissions and business rules.
        // Idempotency must be atomic via unique constraint;
        // this outline assumes the request was classified as new.
        Instant acceptedAt = clock.instant();
        OrderEntity order = OrderEntity.acceptedFrom(
            command, acceptedAt);

        orders.save(order);
        outbox.save(OutboxEvent.orderAccepted(order));

        return new SubmissionReceipt(
            command.requestId(),
            order.getId(),
            acceptedAt);
    }
}
~~~

`OrderRepository`, `OutboxRepository`, `OrderEntity`, and `OutboxEvent` are application abstractions to implement; this snippet is **not a runnable standalone program**. It assumes both repositories share **the same database and transaction manager**. Writing to two separate databases makes a single `@Transactional` non-atomic across data sources.

The example also assumes `order.getId()` is available when constructing the receipt—either application-assigned or populated via persist/flush. If IDs are generated later, obtain the ID before building the receipt. **Flushing is not committing**: commit remains the success boundary for this transaction.

`acceptedAt` is sampled **before commit** and stored inside the transaction; it is a business-recorded timestamp, **not the physical DB commit instant**. If exact commit timestamps are required, design the contract and DB timestamp generation explicitly.

### 5.4. Endpoint Calls the Service First, Then Builds the Response

~~~java
@Endpoint
public class SubmitOrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final SubmitOrderUseCase useCase;
    private final SubmitOrderSoapMapper mapper;

    public SubmitOrderEndpoint(
            SubmitOrderUseCase useCase,
            SubmitOrderSoapMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {

        SubmitOrderCommand command = mapper.toCommand(request);

        // Transaction proxy commits before returning control to the caller.
        SubmissionReceipt receipt = useCase.submit(command);

        // Perform zero additional DB writes here.
        return mapper.toResponse(receipt);
    }
}
~~~

Typical sequence:

1. Spring-WS routes by payload QName `{urn:example:orders:v1}SubmitOrderRequest`.
2. JAXB/argument resolver converts XML into the request object.
3. Mapper builds the application command.
4. Service proxy starts a transaction, writes data, and commits.
5. Only after the proxy returns cleanly does the endpoint receive `SubmissionReceipt`.
6. Mapper builds `SubmitOrderResponse`; Spring-WS marshals it, wraps the SOAP Envelope, and sends the HTTP response.

If commit fails and raises an exception, `mapper.toResponse(...)` never runs on the success path. Still, serialization or network failures **can occur after the DB has already committed**.

### 5.5. Never Return JPA Entities Directly

~~~java
// Anti-pattern: never return a persistence entity as a SOAP contract.
@ResponsePayload
public OrderEntity submit(@RequestPayload SubmitOrderRequest request) {
    return repository.save(...);
}
~~~

Entities often carry internal fields, lazy associations, sensitive attributes, or shapes mismatched with the XSD. Serialization can also run after the persistence context closes. Return an immutable receipt/application result and map it to a stable JAXB response.

## 6. When Commit Happens vs. When Rollback Happens

### 6.1. Spring `@Transactional` via Proxy

In the standard model:

- A Spring-managed `public` method invoked **through the proxy** is wrapped by the transaction interceptor.
- Default propagation `REQUIRED` joins an active transaction or starts a new one if none exists.
- Upon normal exit, the interceptor commits **the transaction it owns** before returning to the caller.
- By default, Spring rolls back on `RuntimeException` / `Error`; checked exceptions require policy review or `rollbackFor` if rollback is desired.
- Even after the method body executes `return`, the interceptor can still **flush/commit and throw an exception** before the endpoint receives any return value.

**Key precondition:** if an outer transaction already exists and the service joins it, the actual commit happens outside the service. This lesson's architecture requires **no outer transaction on the endpoint**, letting the service own the command transaction; never generalize "every `@Transactional` call commits before returning" across arbitrary propagations.

### 6.2. Transaction Pitfalls

| Scenario | Possible Consequence | Prevention |
|---|---|---|
| Manual `new SubmitOrderUseCase(...)` | Bypasses Spring proxy | Inject the Spring bean |
| Calling `@Transactional` method on `this` | Self-invocation can bypass proxy | Extract separate bean or use `TransactionTemplate` |
| Catching and swallowing exceptions in service | Proxy sees normal exit and may commit | Handle deliberately / mark rollback-only |
| Throwing checked exceptions | May not trigger rollback by default | Configure `rollbackFor` appropriately |
| `REQUIRES_NEW` for independent writes | Inner transaction commits even if outer rolls back | Use only when that semantic is intended |
| Launching async tasks inside a transaction | Transaction context does not cross threads | Use outbox / durable workflow |
| Writing to two separate databases | Local transaction is non-atomic across DBs | Use appropriate distributed pattern |
| DB raises error during commit | Exception surfaces after method body returns | Build success response only after proxy returns |
| Serialization fails after commit | DB already mutated; client may remain unaware | Idempotency and recovery |

`@Transactional(readOnly = true)` is useful on query services as a hint/optimization; it is **neither authorization** nor an absolute write barrier.

### 6.3. Failure-Point Flow Diagram

~~~mermaid
flowchart TD
    A["Parsed/routed SOAP request"] --> B["Endpoint builds command"]
    B --> C["Service BEGIN transaction"]
    C --> D{"Error before commit?"}
    D -- "Yes" --> E["Rollback; fault per policy"]
    D -- "No" --> F["Write order + outbox"]
    F --> G{"COMMIT succeeds?"}
    G -- "No" --> H["Do not emit normal success receipt"]
    G -- "Yes" --> I["Endpoint receives SubmissionReceipt"]
    I --> J["Build JAXB / SOAP response"]
    J --> K{"Client receives response?"}
    K -- "Yes" --> L["Client knows outcome"]
    K -- "No" --> M["DB committed; outcome unknown to client"]
    M --> N["Safe retry / Query status"]
~~~

## 7. Four Distinct Moments of "Creating a Response"

1. **Creating result data:** the service constructs `SubmissionReceipt` inside the transaction.
2. **DB commit:** writes become durable per database guarantees.
3. **Building JAXB/XML response:** endpoint mapper and adapter convert receipt to SOAP payload.
4. **Client receipt and parsing:** transport/client reads the entire response and unmarshals cleanly.

`SubmissionReceipt` may be instantiated **before commit**; thanks to the transaction proxy, however, the endpoint receives it **only after commit succeeds** (under the described configuration). The JAXB response is built in the next step. Never claim a response was "sent" merely because a Java object was instantiated inside a method.

### 7.1. Crash After Commit, Before Response Delivery

~~~text
T0  SOAP request arrives at server
T1  DB transaction BEGIN
T2  INSERT order, INSERT outbox
T3  COMMIT OK              ← data is durable
T4  Process crashes        ← client received no response
T5  Client times out
T6  Client retries with same requestId
~~~

Without deduplication, the server can create **two orders**. With properly designed idempotency, the retry reads the persisted receipt and returns **the same `orderId`** and original receipt timestamp per agreement.

### 7.2. Mapper/HTTP Failure After Commit

If `mapper.toResponse(receipt)` produces an invalid `xs:dateTime`, or the HTTP connection drops:

- The DB may already have committed.
- The server **cannot automatically roll back an already-committed transaction**.
- If nothing was written yet, infrastructure may return a fault; if bytes were partially flushed, emitting a clean SOAP Fault may be impossible.
- The client may see only a timeout, transport error, or truncated XML.

Never immediately delete the order just to "undo" a marshalling failure: downstream side effects may already have started. Recover through `requestId`, idempotency, and status queries.

## 8. Idempotency: Retries Must Not Create Duplicate Side Effects

`requestId` identifies **a single business intent**, not merely a log correlation ID.

### 8.1. Retry Contract

| Scenario | Recommended Behavior |
|---|---|
| New `requestId`, valid payload | Create new order, save receipt |
| Same trusted buyer + `requestId`, identical content | Return original receipt; create no new order/outbox |
| Same key, different business payload | SOAP Fault `REQUEST_ID_CONFLICT` |
| Two concurrent requests with same key | At most one order-creation effect commits |
| Client sends a different `requestId` | Treated as a new intent per contract |
| Retention window expired for key | Explicitly specified: reject, lookup, or reuse policy |

If `buyerId` is client-supplied, never let it bypass authorization. Scope keys to the **authenticated principal/buyer**.

### 8.2. Checking Before Inserting Is Not Enough

~~~java
// Race condition: both transactions can observe "absent".
if (repository.findByBuyerIdAndRequestId(buyerId, requestId).isEmpty()) {
    repository.save(newOrder);
}
~~~

Two concurrent transactions can both pass the check. You need a **unique constraint/index** in the DB—such as `UNIQUE(buyer_id, request_id)`—paired with a conflict-handling strategy.

Design-level algorithm:

~~~text
1. Resolve authenticated buyer and canonical business fingerprint.
2. Insert idempotency record under unique key inside transaction.
3. Same transaction: insert order, receipt, outbox, then commit.
4. On unique conflict from a concurrent request:
   - end/rollback failed transaction;
   - read committed receipt in a fresh transaction/read context;
   - matching fingerprint -> return original receipt;
   - differing fingerprint -> Fault REQUEST_ID_CONFLICT.
5. While competing transaction is still in-flight/invisible, handle in-progress
   status or bounded retry per policy.
~~~

**Never** catch a unique-constraint exception and keep reading/committing inside a JPA transaction already marked rollback-only. Conflict recovery requires a fresh transaction boundary.

### 8.3. Fingerprints Reflect Intent, Not Raw SOAP Bytes

XML can vary prefixes, whitespace, or Headers while preserving identical business data. Byte-for-byte comparison of the SOAP Envelope falsely treats valid retries as different requests.

Derive the fingerprint from **order-defining fields**, such as the authenticated buyer, sorted/ordered `(sku, quantity)` items, and relevant business options. Keep ordering, normalization, hashing, and versioning consistent. **A business fingerprint is not XML Signature canonicalization.**

### 8.4. Initial Receipt vs. Current Order State

A retried `SubmitOrder` an hour later may still return `ACCEPTED` and the original `acceptedAt`, while `GetOrderStatus` returns `SHIPPED`. That is no contradiction: one operation returns the **initial acceptance receipt**, while the other queries **current state**. Document this clearly in the contract.

## 9. Transactional Outbox and DB Transaction Limits

Suppose order acceptance must notify a warehouse system via SOAP or a message broker. Risky implementation:

~~~java
@Transactional
public SubmissionReceipt submit(SubmitOrderCommand command) {
    OrderEntity order = repository.save(...);
    warehouseSoapClient.notifyOrder(order); // Remote call
    return receiptOf(order);
}
~~~

There are at least four problems:

1. The partner may process the notification and **lose the response**: the local server does not know whether to retry.
2. The partner succeeds yet the local database **rolls back**: both systems diverge.
3. The database commits yet the notification fails: there is no durable record for replay.
4. Waiting on the remote SOAP call holds DB transactions/locks far longer than needed.

### 9.1. Transactional Outbox Pattern

In the **exact same DB transaction** as the order:

~~~sql
BEGIN;
INSERT INTO orders (...);
INSERT INTO idempotency_receipts (...);
INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, status
) VALUES (..., 'ORDER_ACCEPTED', ..., 'NEW');
COMMIT;
~~~

This is **pseudocode SQL** showing which rows must commit atomically; replace `...` with your real schema/tables. An independent publisher reads committed outbox events and delivers them externally:

~~~text
Outbox event NEW
    → publisher claims record
    → delivers to broker/partner
    → records delivery outcome
    → bounded retry/backoff on failure
    → alert/dead-letter per runbook if unrecoverable
~~~

The outbox prevents losing the **event-publishing intent** committed alongside the order within a single transactional database. However, the publisher may deliver **duplicates** after a crash, so consumers/partners must also be idempotent by `eventId` or business key. An outbox does not magically provide "exactly-once end-to-end."

### 9.2. `AFTER_COMMIT` Alone Does Not Replace an Outbox

Spring offers `@TransactionalEventListener(phase = AFTER_COMMIT)` to run listeners post-commit. For best-effort cache refreshes or non-critical notifications, this can work well.

However, if the process crashes **after commit and before the callback finishes**, an in-memory intent is lost. Whenever the contract requires durable eventual delivery across restarts, persist work into a DB/outbox/durable queue before returning a success receipt.

### 9.3. Commitment Milestones Across Multiple Systems

| Design | Confirmed Milestone | What Is Not Yet Guaranteed |
|---|---|---|
| Order commits in one DB | Order persisted | Warehouse knows about order |
| Order + outbox commit in same DB | Order and publish intent persisted | Event received outside DB |
| Broker ACK per broker semantics | Broker accepted per its guarantees | Consumer applied business logic |
| Consumer persists success | That downstream step finished | Other downstream steps |
| Entire workflow finished | Final status can be reported | Client received final status response |

When a business process spans payment, inventory, and shipping, build a workflow/saga with durable state. **Never** keep a DB transaction open awaiting every remote reply.

## 10. Synchronous, Asynchronous, and Response Status Semantics

**SOAP request-response** describes message exchange—not that all downstream business work finishes synchronously.

### 10.1. Synchronous Acceptance Step

~~~text
SOAP SubmitOrder
  → validate/authenticate/authorize
  → transaction: save order + outbox
  → commit
  → SOAP response ACCEPTED + orderId
~~~

The contract may promise the order is immediately queryable (depending on read architecture consistency), without promising the warehouse has shipped it. If commit fails, **never return `ACCEPTED`** as a normal success response.

### 10.2. Asynchronous Processing with Durable State

~~~text
SOAP SubmitOrder
  → transaction: save order/job PENDING_REVIEW
  → commit
  → response PENDING_REVIEW + trackingId
  → worker processes later
  → state becomes APPROVED / REJECTED / COMPLETED
~~~

Here `PENDING_REVIEW` means only that the job was **durably accepted**, not approved. The contract should expose a lookup operation such as `GetOrderStatus` or a callback/notification if used.

Never return `COMPLETED` right after pushing an `@Async` in-memory task, because a crash loses the task. Every returned status must correspond to a verifiable durable state.

### 10.3. What Does a Timeout Mean?

~~~text
Client observes timeout / connection reset
               ≠
Server definitely never received the request
               ≠
Transaction definitely rolled back
~~~

To the client, the outcome is **unknown**. The right action is safely retrying with the same `requestId` or querying status per contract—never generating a fresh `requestId` on every timeout.

## 11. SOAP Faults Must Reflect Errors Without Misstating DB State

### 11.1. Classifying Errors by Timing

| Scenario | DB Transaction in Sample Architecture | Handling |
|---|---|---|
| XML violates XSD | Use case never invoked | Client/request SOAP Fault |
| WS-Security/timestamp/signature fails | Business logic never runs | Security fault / rejection per policy |
| Buyer lacks permission | No new order created | Controlled authorization fault |
| Business rule violated | Rollback / no new writes | Contract business fault |
| `requestId` conflicts with different payload | No second order created | Fault `REQUEST_ID_CONFLICT` |
| Database error before or during commit | No success receipt; ambiguous if connection drops right at commit | Fault or transport failure |
| Response mapper fails **after commit** | Order still exists | Fault or connection failure; retry/query |
| Network drops after commit | Order still exists | Client retries/queries |
| Outbox publisher fails post-commit | Order/outbox still exist | Publisher retries; do not roll back order |
| Downstream rejects order later | Order was already accepted earlier | Transition business state; do not rewrite historical receipt |

SOAP 1.1 uses fault codes like `Client` and `Server`; SOAP 1.2 uses `Sender`/`Receiver` and a different Fault structure. Spring-WS provides `EndpointExceptionResolver` to map exceptions, though it **does not automatically ensure** every Java exception renders the exact fault detail partners expect.

### 11.2. Machine-Readable Fault Codes

Sample SOAP 1.1 Fault when the same `requestId` carries conflicting data:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Conflicting requestId</faultstring>
      <detail>
        <ord:OrderFault xmlns:ord="urn:example:orders:v1">
          <ord:code>REQUEST_ID_CONFLICT</ord:code>
          <ord:requestId>REQ-2026-0081</ord:requestId>
        </ord:OrderFault>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

`OrderFault` is **not in section 2's sample XSD**. In real deployments, define the fault detail schema, WSDL faults if required, and an exception resolver emitting exact content. Clients should switch retry decisions on stable fault codes rather than matching human-readable `faultstring` text.

### 11.3. Errors Right at Commit Time Can Be Ambiguous

If the DB confirms a rollback, no success receipt is returned. However, losing the connection right when sending the commit command can leave the application **uncertain** whether the DB committed (depending on DB/driver and failure mode). Never promise "every commit exception guarantees no order exists."

For ambiguous outcomes, query by idempotency key once connectivity recovers; if absent, retry per policy. This is why fault/network recovery must be designed **directly into the contract**.

### 11.4. HTTP Error Status Does Not Always Mean Transaction Rollback

HTTP 200 usually accompanies SOAP success and HTTP 500 often accompanies SOAP 1.1 Faults, though proxies, SOAP versions, and transport errors vary. Clients must distinguish:

- **Successful SOAP response** carrying a receipt.
- **SOAP Fault** carrying fault code/detail.
- **HTTP/network failure** with no reliable SOAP response.

Checking HTTP status alone never determines whether the DB committed.

## 12. Validation, Security, and When Transactions Start

Typical request path:

~~~text
TLS/mTLS, gateway/filter
       ↓
SOAP parsing with secure XML parser
       ↓
Endpoint mapping
       ↓
WS-Security + schema validation interceptors (as configured)
       ↓
Endpoint mapper, authorization context
       ↓
@Transactional application service
       ↓
SOAP response / fault
~~~

| Layer | Responsibility | Do Not Assume |
|---|---|---|
| TLS/mTLS | Encrypted channel, chain/hostname/client cert checks per policy | Does not prove SOAP payload matches XSD |
| WS-Security/WSS4J (e.g., `Wss4jSecurityInterceptor`) | Signature, timestamp, token, encryption per policy | Does not replace DB transactions |
| Secure XML parser | Blocks XXE/external entities, bounds size/depth/time | Does not authorize buyer |
| `PayloadValidatingInterceptor` | Verifies QNames, types, order, cardinality per XSD | Does not check inventory or permissions |
| Application authorization | Is trusted principal allowed to create order? | Never trust client-declared `buyerId` arbitrarily |
| DB transaction | Atomicity of writes on enlisted resources | Does not confirm client received response |

**Note:** `EndpointInterceptor` typically sits in the invocation chain **after an endpoint is matched**. It does not protect unmapped HTTP paths on its own; gateways, servlet filters, and transport still need explicit policies.

### 12.1. Must Process the Exact Signed Element

With XML Signature, verify the signed node **is the exact node** consumed by JAXB/the endpoint. Never use `//*[local-name()='SubmitOrderRequest']` ignoring namespace/security context; that invites XML signature wrapping attacks.

A DB transaction can be 100% atomic yet still commit fraudulent data if input was spoofed. Transactions and security are **two independent assurance axes**.

### 12.2. Business Invariants Must Hold Inside the Transaction

A rule like "sufficient stock to accept order" can be checked early to fail fast. When inventory changes concurrently, however, early checks **are insufficient**. At commit time, invariants must be protected via constraints, locking/versioning, atomic updates, or proper isolation.

Never check stock before starting a transaction and assume the count stays valid after concurrent requests mutate the DB.

## 13. Transaction Boundaries by Use-Case Type

### 13.1. Read-Only Queries

~~~java
@Service
public class GetOrderUseCase {

    private final OrderRepository repository;

    @Transactional(readOnly = true)
    public OrderView getById(String id) {
        OrderEntity entity = repository.requireById(id);
        return new OrderView(entity.getId(), entity.getState());
    }
}
~~~

This example converts the entity into a DTO **before the transaction ends**, avoiding lazy-loading access in the endpoint outside the persistence context. `readOnly=true` is a hint/optimization, neither an absolute write barrier nor authorization.

### 13.2. All-or-Nothing Commands

~~~text
BEGIN
  Validate transactional business invariants
  Insert order and lines
  Save idempotency receipt
  Insert outbox events
COMMIT
~~~

One local transaction guarantees atomicity for writes **sharing the same transactional database and transaction manager**. If any step fails, rollback removes every change in that transaction.

### 13.3. Commands Coordinating External Systems

For payments, inventory, or external SOAP services:

- Never treat remote HTTP/SOAP calls as part of a local DB transaction.
- Separate "order received" state from "paid/allocated" state.
- Use idempotent business keys on retryable steps.
- Design workflows/sagas, compensations, or outboxes—never promise cross-system rollback from `@Transactional` alone.

### 13.4. Partial Acceptance vs. All-or-Nothing

| Policy | Proper Design |
|---|---|
| **All-or-nothing** | Any failing item aborts order commit; SOAP Fault or business error per contract |
| **Partial acceptance** | Response schema expresses per-item outcomes with explicit commit rules; never change semantics silently |
| **Async batch** | Persist durable job and return trackingId + accepted status; item results update asynchronously |

Supporting partial success requires updating **the XML contract**, **transaction semantics**, and **tests**—not merely catching exceptions inside a loop.

## 14. Testing Transactions and Response Timing

### 14.1. Fault-Injection Matrix

| Scenario | Order/Outbox Data | Client-Visible Outcome | Goal |
|---|---|---|---|
| XML wrong QName/XSD | No new writes | Fault/request error | Pre-business validation |
| Unauthorized caller | No new writes | Rejected | Authorization |
| Violated business rule | No new writes | Business fault | Rollback |
| Order inserted, outbox insert fails in same tx | Both rolled back | No success receipt | Atomicity |
| Unique constraint error at commit | No normal success response | Fault/transport; verify status | Commit boundary |
| Valid request, DB commits | Order and outbox exist | `ACCEPTED` | Commit-before-response |
| Client disconnects post-commit | Order/outbox exist | Timeout | Recovery |
| Retry with same `requestId` and content | No second order created | Original receipt | Idempotency |
| Retry same key, different payload | First order untouched | Fault `REQUEST_ID_CONFLICT` | Fingerprint |
| Two concurrent requests, same key | Exactly one order commits | Per retry policy | Unique index |
| Response mapper fails post-commit | Order still exists | Fault/connection failure | Post-commit |
| Outbox publisher fails | Order/outbox remain | Original receipt unchanged | Publisher retry |
| Server crashes post-commit | Order/outbox survive restart | Client may time out | Durability |
| Consumer receives duplicate event | No duplicate consumer side effect | Original receipt unchanged | Downstream idempotency |

### 14.2. Unit-Testing Endpoint Orchestration

~~~java
@Test
void createsSoapResponseAfterUseCaseReturns() {
    SubmitOrderRequest request = fixtureValidRequest();
    SubmissionReceipt receipt = new SubmissionReceipt(
        "REQ-2026-0081", "ORD-9021",
        Instant.parse("2026-11-27T02:45:00Z"));

    when(useCase.submit(any())).thenReturn(receipt);

    SubmitOrderResponse response = endpoint.submit(request);

    assertEquals("ORD-9021", response.getOrderId());
    assertEquals("ACCEPTED", response.getStatus());
    verify(useCase).submit(any());
}
~~~

This JUnit/Mockito outline needs fixtures, imports, and dependencies. Because `useCase` is mocked, it **does not** verify real commits, transaction proxies, SOAP dispatching, or wire behavior.

### 14.3. Integration Tests Must Observe Real Commits

A proper transaction test must:

1. Invoke the **real Spring service proxy** against a production-equivalent database/transaction manager.
2. Avoid wrapping the call in an outer test transaction when verifying commit **immediately upon service return**.
3. Query order/outbox from a separate transaction or fresh connection afterward.
4. Inject an outbox insert failure to prove the order rolls back.
5. Send two concurrent requests and verify the unique key permits only one side effect.
6. Test retries after controlled restarts/crashes or network failures.
7. Test commit-time exceptions and distinguish them from post-commit failures.

**Pitfall:** Spring tests annotated `@Transactional` on the test method normally roll back at test end. A `REQUIRED` service then joins the outer test transaction and does not commit when the service returns. Run without an outer transaction or use `TestTransaction`/`TransactionTemplate` deliberately when verifying boundaries.

### 14.4. Spring-WS Testing

`MockWebServiceClient` dispatches XML payloads through the Spring-WS test stack:

~~~java
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(submitOrderRequestXml)))
      .andExpect(
        payload(new StringSource(expectedAcceptedResponseXml)));
~~~

This requires Spring-WS Test, imports, and fixtures. The payload fixture is the `SubmitOrderRequest` root element (not the full SOAP Envelope) when using `withPayload(...)`. Use a fixed `Clock` or XML/XPath assertions for `acceptedAt`; never compare XML prefixes by brittle raw string matching.

On the client side, `MockWebServiceServer` tests that `WebServiceTemplate` sends the right QName, WSDL `SOAPAction` if used, and handles SOAP Faults/timeouts. Testing Java and .NET clients generated from the published WSDL verifies **wire XML interoperability**, not just Java objects.

### 14.5. Deliberately Testing Crash Windows

In a controlled integration environment:

- Drop the network response after the DB commits.
- Restart the server, resend the same `requestId`, and verify no duplicate order is created.
- Pause the outbox publisher, confirm the event persists, then verify delivery resumes when the publisher recovers.
- Verify consumers handle duplicate deliveries while applying business effects once.

Unit tests with mocked repositories **never suffice** to prove durability. Those guarantees require a real DB, broker, and fault injection.

## 15. Design Mistakes to Avoid

| Anti-pattern | Why It Is Dangerous | Better Approach |
|---|---|---|
| Endpoint contains SQL/transactions/remote SOAP | Long transactions, tangled layers | Dedicated transactional use case |
| Returning `ACCEPTED` before commit | Client trusts persistence despite potential rollback | Map response after commit completes |
| Inferring DB rollback from HTTP status | Timeouts can occur post-commit | Idempotency / status lookup |
| Retrying with a fresh `requestId` | Can create duplicate orders | Reuse the same `requestId` per intent |
| Query-then-insert without unique constraint | Race condition | DB uniqueness + conflict recovery |
| Continuing inside a rollback-only JPA transaction | Unreliable recovery | Fresh context/transaction |
| Calling partners inside a DB transaction | Non-atomic across network, prolonged locks | Outbox / saga |
| Treating in-memory `AFTER_COMMIT` callback as durable | Process crash loses events | Outbox for durable delivery |
| Mapper writes to DB after service commits | Side effects outside boundary | Pure mapper |
| Returning JPA entities via JAXB | Field leakage, lazy loading, tight coupling | Dedicated DTO/receipt |
| Catching all errors and returning `success=false` | Breaks SOAP Fault semantics | Resolver + stable fault details |
| `@Transactional` with self-invocation | Proxy can be bypassed | Separate bean / `TransactionTemplate` |
| Using `readOnly=true` as authorization | Not a security mechanism | Principal + policy |
| Treating "XSD-valid XML" as "valid signature" | Bypasses WS-Security | Interceptor verifying signed nodes |
| Test with outer transaction assumed to prove service commit | False confidence | Test the real transaction boundary |

## 16. Design Workflow and Completion Checklist

~~~mermaid
flowchart TD
    A["Define intent and side effects"] --> B["Pick durable milestone for response status"]
    B --> C["Design XSD/WSDL, requestId, fault, retry"]
    C --> D["DB transaction, unique index, receipt"]
    D --> E{"Side effects outside DB?"}
    E -- "Yes" --> F["Outbox / durable workflow / saga"]
    E -- "No" --> G["Build @Transactional service"]
    F --> G
    G --> H["Endpoint maps XML ↔ command/receipt"]
    H --> I["Validation, WS-Security, authorization"]
    I --> J["Test rollback, commit, timeout, concurrency"]
    J --> K["SOAP client interoperability"]
~~~

Before releasing an endpoint with side effects, align on these decisions:

1. What exactly does `status` in the response mean? Which commit milestone must finish?
2. What is the uniqueness scope and retention window for `requestId`?
3. What fault is returned when a retry reuses a key with altered payload data?
4. Which operation lets clients query status after a timeout?
5. Which errors guarantee no order was created, vs. leaving an ambiguous outcome?
6. Can downstream events arrive more than once, and how do consumers handle duplicates?
7. How are buyer/principal authentication, authorization, and signature checks enforced?
8. Which XSD/WSDL/JAXB/SOAP client versions must interoperate?

### Self-Check Questions

1. Why does creating `SubmissionReceipt` inside a service not prove the transaction committed?
2. When a transactional service uses `REQUIRED` with **no outer transaction**, does commit occur before or after the endpoint receives the result?
3. Why does a client timeout after calling `SubmitOrder` not prove no order was created?
4. How does a unique constraint help when two requests with the same `requestId` arrive concurrently?
5. If JAXB marshalling fails after the order committed, can you roll back that completed transaction? How should recovery work?
6. Why does `@Transactional` not provide atomicity across an outbound HTTP SOAP call to a partner?
7. How does `@TransactionalEventListener(AFTER_COMMIT)` differ from an outbox in durability guarantees?
8. How do `PENDING_REVIEW` and `COMPLETED` differ when workers process asynchronously?
9. Why do business SOAP Faults, XSD validation faults, and network timeouts need different retry policies?
10. Why do tests wrapped in an outer `@Transactional` mislead you about commit timing?
11. When the SOAP Body is digitally signed, what ensures the endpoint processes the exact verified node?
12. If business rules allow partial acceptance, what must change across response XSD, transactions, and tests?

**Key takeaway:** `@Endpoint` should remain the SOAP ↔ use-case translation boundary, while **`@Transactional` application services own the commit boundary**. For commands with side effects, build success responses only after the contract's durability milestone has committed. Even after DB commit, SOAP responses can still get lost; **idempotency, unique constraints, outboxes, and timeout/crash testing** make enterprise integrations truly reliable.
