# JMS Acknowledgements, Local Transactions, and Limits on Remote Business Operations

## 1. Why Does a JMS Acknowledgement Not Mean Business Completion?

In the **SPRING_WEB_SERVICES** module, SOAP services are built contract-first with XSD/WSDL, JAXB/OXM, Spring-WS endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. When processing must run in the background or connect multiple systems, applications may use **JMS (Java Message Service)** as an asynchronous transport.

Five types of confirmation must be distinguished:

- **JMS acknowledgement**: consumer acknowledges a message to the provider per acknowledgement mode/session.
- **JMS transaction commit**: commits send/receive operations belonging to a JMS session transaction.
- **Database commit**: the database's local transaction committed.
- **SOAP/HTTP response**: caller receives a protocol/transport response.
- **Business confirmation**: the business system records that the action completed per contract.

A JMS ACK does not prove a database transaction committed; a DB commit does not prove a message was acknowledged. HTTP 200/202 or a SOAP response may also only confirm acceptance, not final business completion.

This lesson belongs to the **Extended Transports** chapter, focusing on **“JMS Acknowledgements, Local Transactions, and Limits on Remote Business Operations”**.

### Learning Objectives

1. Distinguish JMS acknowledgement, JMS transaction, database commit, and business confirmation.
2. Understand acknowledgement modes and their impact when a consumer fails.
3. Distinguish local JMS transactions from local DB transactions.
4. Evaluate XA/JTA and the limits of distributed transactions.
5. Design Outbox/Inbox, idempotency, retries, and reconciliation.
6. Distinguish at-most-once, at-least-once, and exactly-once.
7. Distinguish SOAP over HTTP, SOAP over JMS, and business callbacks.
8. Test rollbacks, duplicates, crash windows, and partner failures.

## 2. Confirmation Layers in a SOAP/JMS Workflow

Suppose application A receives a `SubmitOrder` command, saves the order in a database, and emits a JMS event for system B to process.

~~~mermaid
sequenceDiagram
    participant C as SOAP Caller
    participant A as Order Service
    participant DB as Database
    participant MQ as JMS Broker
    participant B as Consumer
    C->>A: SubmitOrder SOAP
    A->>DB: Save Order and Outbox
    DB-->>A: DB commit
    A->>MQ: Publish event
    MQ-->>A: Broker accepts send
    A-->>C: Accepted response
    MQ->>B: Deliver event
    B->>B: Process business action
    B->>DB: Commit local result
    B-->>MQ: JMS commit / ACK
    B-->>A: Business completion event
~~~

The diagram depicts independent transaction boundaries; it does not imply DB and broker share a single transaction automatically.

| Event | What is confirmed | What is NOT proven |
|---|---|---|
| Producer send succeeds | Provider accepted the send operation | Consumer processed it |
| Consumer ACK/commit | Message acknowledged per JMS semantics | Remote business effect completed |
| DB commit | DB transaction committed | JMS transaction committed |
| HTTP 202 | Request accepted for processing | Job succeeded |
| SOAP Accepted | Service confirmed receipt | Partner workflow completed |
| Completion event | Producer declared business completion | Every downstream system finished |

### 2.1. Accurate State Naming

Do not collapse everything into a single `success` flag. A lifecycle might look like:

~~~text
RECEIVED -> VALIDATED -> PERSISTED -> PUBLISHED
         -> ACCEPTED_BY_PARTNER -> PROCESSING
         -> COMPLETED / FAILED / UNKNOWN
~~~

The contract must define each state's meaning. `PUBLISHED` does not mean `COMPLETED`.

## 3. JMS Acknowledgement Modes

A JMS consumer receives messages through a `MessageConsumer`, listener, or Spring listener container. The provider considers a message consumed/acknowledged based on the acknowledgement mode, session transaction, and provider/container behavior.

| Mode | General behavior | Notes |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Session auto-acknowledges per JMS API at receive/listener boundaries | Does not equal DB commit |
| `CLIENT_ACKNOWLEDGE` | Client calls `Message.acknowledge()`; semantics usually apply to all messages received in the session | Can ACK multiple messages |
| `DUPS_OK_ACKNOWLEDGE` | Provider may defer ACKs, accepting duplicates | Consumer must be idempotent |
| Transacted session | Consume ACK ties to `Session.commit()`; rollback via `Session.rollback()` | Local JMS transaction |

### 3.1. `AUTO_ACKNOWLEDGE`

With synchronous receive, ACK is tied to `receive` returning the message per JMS API. With listeners, the provider/container handles ACK per listener/session semantics. Never assume ACK happens only after DB commit when the database uses an independent transaction manager.

### 3.2. `CLIENT_ACKNOWLEDGE`

~~~java
message.acknowledge();
~~~

In `CLIENT_ACKNOWLEDGE`, acknowledgement generally applies to **all messages consumed by the current session**, not solely the message invoking it. This can surprise teams when sessions are shared or listeners batch-process. Never ACK immediately after deserialization before business work passes a safe checkpoint.

### 3.3. `DUPS_OK_ACKNOWLEDGE`

The provider may batch or defer ACKs. Messages may be redelivered on failure. Consumers must tolerate repeat processing and never assume each event arrives strictly once.

### 3.4. Transacted JMS Session

~~~java
Session session = connection.createSession(
    true,
    Session.SESSION_TRANSACTED
);

// receive, process, send reply/event...
session.commit();
~~~

Commit/rollback affects JMS operations within that session transaction. A DB transaction does not automatically join just because the same method calls a repository. In Spring, the container typically manages session transactions; never mix manual commits with container-managed sessions.

## 4. JMS ACK Is Not a Database Transaction

~~~java
@JmsListener(destination = "orders.in")
public void consume(OrderMessage message) {
    Order order = repository.findById(message.orderId())
        .orElseThrow();

    order.markProcessed();
    repository.save(order);
}
~~~

If acknowledgement is independent of DB commit, the process may crash after ACK but before DB commit. The message may never be redelivered even though business state was not saved. Exact ordering depends on container/transaction wiring; never assume atomicity solely from `@JmsListener`.

### 4.1. Transaction Managers in Spring

- `JmsTransactionManager`: local transaction for a JMS `ConnectionFactory`.
- `DataSourceTransactionManager`/`JdbcTransactionManager`: local transaction for a `DataSource`.
- `JpaTransactionManager`: transaction for a persistence unit.
- `JtaTransactionManager`: coordinates global transactions when resources support enlistment.

Any method with `@Transactional` must clarify which manager is chosen, which resources are enlisted, and whether the listener container participates in that same transaction. An annotation does not turn two local resources into a distributed transaction.

### 4.2. A Single `@Transactional` Can Still Be Non-Atomic

~~~java
@Transactional
@JmsListener(destination = "orders.in")
public void consume(OrderMessage message) {
    repository.save(toEntity(message));
    partnerSoapClient.submit(toPartnerRequest(message));
}
~~~

This is an anti-pattern if you assume the annotation covers database, broker, and remote SOAP call together. The transaction manager might manage only the DB; the listener container has its own session; a remote SOAP call is not an XA resource; the partner may commit a side effect even if the local DB rolls back.

## 5. Local JMS Transactions and Local DB Transactions

~~~mermaid
flowchart TD
    A["Receive JMS message"] --> B["Local JMS transaction"]
    A --> C["Local DB transaction"]
    B --> D["Broker ACK at JMS commit"]
    C --> E["Database rows commit"]
    D -. "Not atomic with" .- E
~~~

Two transaction managers can operate in the same call stack yet still commit/roll back independently without distributed transaction coordination.

### 5.1. JMS Commit Before DB Commit

~~~text
Receive -> JMS commit / ACK -> DB write -> DB commit fails
~~~

The message may be consumed while the DB never records the business state.

### 5.2. DB Commit Before JMS Commit

~~~text
Receive -> DB write -> DB commit -> JMS commit fails
~~~

The broker may redeliver the message even though the DB effect already exists. Consumers need deduplication and idempotency.

### 5.3. Crash Windows

| Failure point | DB | JMS | Risk |
|---|---|---|---|
| Before DB write | Uncommitted | Uncommitted | Redelivery retry |
| After DB commit, before JMS commit | Committed | Rollback/unknown | Duplicate |
| After JMS commit, before DB commit | Depends on wiring | Committed | Message lost while DB unchanged |
| After both commit | Committed | Committed | Remote workflow may still be pending |

Crash windows cannot be eliminated simply by calling two commits back-to-back.

## 6. Spring JMS Listeners and Transaction Configuration

Behavior depends on `DefaultMessageListenerContainer`/`SimpleMessageListenerContainer`, session transaction/ack mode, transaction manager, provider, and Spring version.

Example local JMS manager:

~~~java
@Bean
public JmsTransactionManager jmsTransactionManager(
        ConnectionFactory connectionFactory) {
    return new JmsTransactionManager(connectionFactory);
}
~~~

When using `@Transactional("jmsTransactionManager")`, verify the listener invocation actually participates in that transaction. The annotation does not configure a transacted session automatically if the listener factory is misconfigured.

- Local JMS transaction: broker can roll back consumption when the listener throws; DB changes do not roll back automatically if managed separately.
- Local DB transaction: DB commits SQL atomically within DB scope, but does not automatically roll back broker ACK.
- Two `@Transactional` methods using DB and JMS managers remain two local scopes without a global coordinator.

## 7. XA/JTA: When to Use Distributed Transactions?

XA is a protocol for a coordinator to orchestrate XA-capable resource managers. JTA supplies Java transaction APIs; a JTA manager can coordinate a database and a JMS provider if resource adapters support it and are configured properly.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant TM as JTA Coordinator
    participant DB as XA Database
    participant MQ as XA JMS Broker
    App->>TM: Begin global transaction
    TM->>DB: Enlist
    TM->>MQ: Enlist
    App->>DB: Update database
    App->>MQ: Send or consume
    App->>TM: Commit
    TM->>DB: Prepare
    TM->>MQ: Prepare
    TM->>DB: Commit
    TM->>MQ: Commit
~~~

This illustrates conceptual two-phase commit; the coordinator/providers manage protocol mechanics, recovery, in-doubt states, and heuristic outcomes.

### 7.1. What Does XA Help With?

When DB and broker join a global transaction, the coordinator aligns commit/rollback across enlisted resources. This narrows the crash window between DB state and broker delivery within that scope.

### 7.2. XA Does Not Cover Remote SOAP Servers

An ordinary HTTP SOAP call is not an XA resource in a local JTA transaction. The coordinator cannot automatically roll back a business action B already committed when A's DB fails.

### 7.3. Costs and Limitations

Evaluate XA support, resource adapters, JTA coordinator, recovery logs, timeouts, lock duration, in-doubt transactions, heuristic outcomes, throughput, and operations. XA is justified only when atomicity across enlisted resources is genuinely required.

### 7.4. XA Does Not Equal Exactly-Once Business Execution

XA coordinates only enlisted resources; external APIs, consumer side effects, and callback retries still require idempotency.

## 8. Limits When Calling Remote SOAP Business Operations

Suppose A starts a DB transaction and calls `ChargePayment` on B:

~~~text
A: BEGIN DB transaction
A: reserve order
A: POST SOAP ChargePayment to B
B: charge payment and commit
A: DB commit fails
A: local rollback
~~~

A rolls back its own database, but cannot roll back the payment B already committed using a local JDBC transaction. Resending the request can double-charge; a lost response leaves the caller uncertain of the outcome.

### 8.1. A Timeout Does Not Prove the Partner Did Not Execute

The request might not have left the client, might have reached B without processing, might have committed with a lost response, or might be queued at B. Never infer timeout as business failure. Use correlation/idempotency keys and status queries/reconciliation.

### 8.2. HTTP Status Does Not Replace Business Status

HTTP 200 indicates protocol exchange; business semantics live in the SOAP response. HTTP 202 usually confirms receipt, not job completion. The SOAP body may report `Accepted`, `Processing`, `Completed`, or `Rejected` per contract.

## 9. Transactional Outbox

When a command must update the DB and emit a message, **Transactional Outbox** writes business state and publish intent within the same DB transaction.

~~~mermaid
flowchart TD
    A["SOAP SubmitOrder"] --> B["DB transaction"]
    B --> C["Insert Order"]
    B --> D["Insert Outbox event"]
    C --> E["Commit together"]
    D --> E
    E --> F["Outbox relay reads pending rows"]
    F --> G["Publish JMS"]
    G --> H["Mark row published"]
    H --> I["Consumer idempotently processes"]
~~~

### 9.1. Producer Transaction

~~~java
@Transactional("dbTransactionManager")
public SubmitOrderResult submit(SubmitOrderRequest request) {
    Order order = orderRepository.save(
        Order.pending(request.orderId(), request.customerId())
    );

    outboxRepository.save(
        OutboxEvent.pending(
            UUID.randomUUID(),
            "OrderSubmitted",
            order.getId(),
            serializeEvent(order)
        )
    );

    return SubmitOrderResult.accepted(order.getId());
}
~~~

This is a skeleton; serialization, schema versioning, and validation need completion. `Order` and `OutboxEvent` commit/roll back together in **one DB transaction**.

### 9.2. Outbox Relay

~~~text
read pending row -> send JMS -> broker accepts -> mark published
~~~

The relay may crash after the broker accepts the message but before marking the row published. The next run may publish a duplicate; events require stable IDs and idempotent consumers.

### 9.3. Outbox Is Not XA

Outbox uses a single local DB transaction for business state and publish intent, then relays to the broker. It does not create an atomic DB/JMS commit; it provides recovery/retry while accepting controlled duplicates.

## 10. Inbox and Idempotent Consumers

**Inbox** records the event identity alongside the business effect inside a DB transaction:

~~~mermaid
flowchart TD
    A["Receive JMS message"] --> B["Begin DB transaction"]
    B --> C{"Inbox event ID exists?"}
    C -->|"Yes"| D["Skip duplicate effect"]
    C -->|"No"| E["Insert inbox identity"]
    E --> F["Apply business changes"]
    F --> G["Commit DB"]
    D --> G
    G --> H["Commit JMS receive / ACK"]
~~~

~~~java
@Transactional("dbTransactionManager")
public void apply(OrderSubmitted event) {
    if (inboxRepository.existsByEventId(event.eventId())) {
        return;
    }

    inboxRepository.insert(event.eventId(), event.aggregateId());
    orderProjectionRepository.apply(event);
}
~~~

This is strictly DB logic. Listener container/transaction boundaries must ensure messages are not ACKed before DB commit; use XA or combine local JMS rollback with DB idempotency.

Inbox needs a unique constraint on `eventId` to prevent races across concurrent consumers. `JMSMessageID` is not always a business idempotency key: caller retries can generate a different message ID for the same command.

## 11. Delivery Semantics

| Semantics | Meaning | Consequence |
|---|---|---|
| At-most-once | Delivered at most once; may be lost on failure | No redelivery |
| At-least-once | Retried/redelivered per policy | Duplicates possible |
| Exactly-once | Meaningful only within defined resources/side effects | Not automatically system-wide |

At-least-once paired with an idempotent consumer is a common pattern:

~~~text
Event E-100 delivered
  -> DB transaction commits E-100
  -> consumer crashes before JMS ACK
  -> E-100 redelivered
  -> Inbox detects E-100
  -> skip duplicate effect
  -> acknowledge again
~~~

`JMSMessageID`/`JMSRedelivered` help monitoring but do not replace a business idempotency store. Brokers may support transactions or duplicate detection, yet side effects outside the broker can still repeat.

## 12. Retries, Redelivery, and Dead-Letter Queues

| Failure | Handling |
|---|---|
| Transient DB outage | Rollback/retry with backoff |
| Partner timeout, outcome unknown | Reconcile via idempotency/status; never blindly retry side effects |
| SOAP validation Fault | Do not retry invalid payload |
| WS-Security trust failure | Quarantine/alert, fix trust |
| Business rejection | Record rejected; do not retry if permanent |
| Unsupported schema | Manual intervention or contract upgrade |
| Serialization bug | DLQ, fix consumer/payload mapping |

### 12.1. Exponential Backoff

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + jitter
~~~

Set max attempts, retry windows, and concurrency limits to avoid retry storms. Never hold a JMS transaction open across an unbounded retry loop.

### 12.2. Provider-Specific Behavior

Attempt counts, delays, delivery counts, and DLQ routing differ across providers. Test against the actual broker rather than assuming defaults from the generic JMS API.

### 12.3. DLQs Require Operational Procedures

1. Alert when messages enter the DLQ.
2. Classify technical, business, contract, or security errors.
3. Inspect payloads according to access controls.
4. Fix the root cause before replaying.
5. Replay with auditing and idempotency.
6. Preserve necessary event/correlation identities.

Poison messages should not roll back indefinitely and starve consumers.

## 13. SOAP over JMS vs. JMS Event Payloads

**SOAP over JMS** retains the SOAP Envelope/Header/Body and uses JMS as the transport under a fitting binding. A **JMS event payload** might be JSON/Avro/DTO published after SOAP ingress translates it into a domain event; that payload is not necessarily a SOAP Envelope.

JMS acknowledgement still confirms delivery semantics, not business confirmation. A SOAP/JMS response may confirm only a protocol exchange; a `Completed` event is meaningful only if emitted after the business result commits per contract.

### 13.1. SOAP over HTTP Combined with Async JMS

~~~mermaid
flowchart LR
    A["SOAP client"] -->|"HTTPS request"| B["Spring-WS endpoint"]
    B --> C["DB + Outbox"]
    C --> D["JMS broker"]
    D --> E["Worker"]
    E --> F["Partner SOAP service"]
    F --> E
    E --> G["Completion event/status"]
    G --> B
    B -->|"202 Accepted + correlationId"| A
    A -->|"Status query / callback"| B
~~~

HTTP 202 confirms receipt only; callers need a status endpoint or callback to receive the final result.

## 14. Business Confirmation for Asynchronous SOAP

The contract should separate acceptance responses from completion notifications.

~~~xml
<ord:SubmitOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:requestId>REQ-10042</ord:requestId>
    <ord:status>ACCEPTED</ord:status>
</ord:SubmitOrderResponse>
~~~

`requestId` must be unique within contract scope; status queries require authorization and retention policies.

### 14.1. Result-Delivery Patterns

| Pattern | Description | Trade-off |
|---|---|---|
| Status polling | Client polls by request ID | Easy to build, adds polling load |
| SOAP callback | Service calls client endpoint | Needs listener, security, correlation, retries |
| Completion event | Publish JMS/event | Decoupled, needs Inbox/dedup |
| Long polling | Holds request waiting | Connection/thread/timeout pressure |
| Synchronous response | Waits for business completion | Suits short operations |

### 14.2. Business States

- `RECEIVED`: application received the request.
- `ACCEPTED`: validated/authorized and persisted.
- `QUEUED`: event published per policy.
- `PROCESSING`: worker is executing.
- `COMPLETED`: business outcome committed and recorded.
- `REJECTED`/`FAILED`: terminal failure.
- `UNKNOWN`: outcome undetermined, requires reconciliation.

Propagate correlation IDs across SOAP ingress, DB, Outbox, JMS properties/payloads, partner SOAP calls, and completion events. Never use `JMSMessageID` as the sole business correlation.

## 15. Sagas and Compensating Transactions

When a workflow spans multiple independent services, local transactions cannot roll back the entire system. A **Saga** breaks the workflow into local transactions and compensating actions:

~~~mermaid
flowchart TD
    A["Order accepted"] --> B["Reserve inventory"]
    B --> C{"Inventory reserved?"}
    C -->|"No"| X["Reject order"]
    C -->|"Yes"| D["Charge payment"]
    D --> E{"Payment succeeded?"}
    E -->|"Yes"| F["Confirm order"]
    E -->|"No"| G["Release inventory"]
    G --> H["Mark order failed"]
~~~

A Saga is not a global DB rollback. Compensation is a new business action (refund/release/cancel) that can itself fail and require retries.

If A does not know whether B charged payment, never automatically re-charge or refund before reconciling. Query the partner using the idempotency key/reference.

Sagas suit workflows across SOAP services that do not share transactions or can tolerate intermediate states. XA suits enlisted resources with a coordinator and recovery logs.

## 16. Ordering, Duplicates, and Concurrency

Ordering depends on the broker, grouping, consumer concurrency, and redelivery. If events for the same aggregate must stay ordered, route/group by aggregate key if supported by the provider or serialize processing by key.

~~~json
{
  "eventId": "evt-100",
  "aggregateId": "order-2048",
  "aggregateVersion": 7,
  "eventType": "OrderPaid"
}
~~~

Consumers check `aggregateVersion` to detect gaps or out-of-order arrivals. The JSON above is an illustrative event payload, not a SOAP Envelope.

Unique inbox constraints, optimistic locking, and idempotent commands handle duplicates and concurrency. Never store deduplication state solely in memory since restarts wipe it.

## 17. Spring-WS and Spring JMS: Component Boundaries

An application may combine `MessageDispatcherServlet`/`@Endpoint` for inbound SOAP, `WebServiceTemplate` for outbound partner SOAP, `JmsTemplate` for publishing, `@JmsListener` for consuming, DB/JMS/JTA transaction managers, Outbox relays, Inbox repositories, and status/callback endpoints.

### 17.1. Listener Factory with Local JMS Manager

~~~java
@Bean
public DefaultJmsListenerContainerFactory ordersListenerFactory(
        ConnectionFactory connectionFactory,
        JmsTransactionManager jmsTransactionManager) {

    DefaultJmsListenerContainerFactory factory =
        new DefaultJmsListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setTransactionManager(jmsTransactionManager);
    factory.setConcurrency("2-8");

    return factory;
}
~~~

This illustrates local JMS transaction configuration. Specific providers/versions may need tailored acknowledgement/session/exception settings. It does not make DB transactions atomic with JMS.

### 17.2. Listener Method

~~~java
@JmsListener(
    destination = "orders.in",
    containerFactory = "ordersListenerFactory"
)
public void receive(OrderSubmitted event) {
    orderApplicationService.applyIdempotently(event);
}
~~~

With a container-managed transacted session, exception propagation drives commit/rollback. Never call `acknowledge` or manually commit the session when the container owns the session.

### 17.3. SOAP Endpoint Returning Persisted Status

~~~java
@Endpoint
public class SubmitOrderEndpoint {

    private final OrderApplicationService service;

    public SubmitOrderEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "SubmitOrderRequest"
    )
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        return service.accept(request);
    }
}
~~~

`service.accept()` should validate, authorize, persist business state and outbox in a DB transaction. The relay publishes after commit. The response returns `ACCEPTED`/request ID, never `COMPLETED` while the worker has not finished.

## 18. SOAP Faults and Asynchronous Errors

Pre-acceptance errors can return synchronous SOAP Faults: invalid XML/XSD, WS-Security failure, authorization denial, request ID conflict, or DB persistence failure.

Post-acceptance, business failures usually cannot return on the original HTTP response because it already closed. Use status updates, Fault/event callbacks, or status queries.

SOAP callbacks must be secured with TLS/WS-Security per policy, verifying signer, `Action`, QName, correlation, and idempotency. Resent callbacks must be safe; an HTTP callback ACK does not replace a business completion record.

## 19. Monitoring and Operations

| Metric | Meaning |
|---|---|
| Queue depth / oldest message age | Backlog and lag |
| Consumer delivery / ACK rate | Throughput |
| Redelivery count | Retry/error level |
| DLQ count | Messages failing normal processing |
| Outbox pending age | Events awaiting publish |
| Inbox duplicate count | Duplicate frequency |
| Business completion latency | Acceptance to final result |
| UNKNOWN / reconciliation count | Undetermined outcomes |
| Partner SOAP timeout / Fault | Partner health |

Separate transport success from business success:

~~~text
jms_publish_result = accepted
jms_consumer_result = acknowledged
business_operation_state = processing
~~~

Preserve correlation IDs end-to-end and propagate trace contexts per policy. Never log raw SOAP/JMS payloads, WS-Security tokens, credentials, or personal data.

## 20. Testing Transaction Boundaries and Crash Windows

Integration tests should use a real broker/DB or appropriate Testcontainers/providers. Cases:

1. Listener succeeds; DB and JMS commit.
2. DB fails before commit → JMS rolls back/redelivers per policy.
3. DB commits, JMS commit fails → Inbox catches duplicate.
4. Relay publishes successfully, crashes before marking published → duplicate causes no repeat side effect.
5. Broker unavailable → relay retries.
6. Partner commits, SOAP response times out → `UNKNOWN`/reconciliation, no blind re-charge.
7. Consumer crashes after DB commit before ACK → idempotent redelivery.
8. Poison message exceeds retry limit → DLQ/alert.
9. Duplicate event ID → no second business effect applied.
10. Same business idempotency key with different JMS ID → command does not run twice.
11. Out-of-order event → version/gap policy detects it.
12. Callback/completion event delivered twice → Inbox handles it.
13. XA coordinator restarts with prepared transaction → proper recovery.
14. Pre-acceptance SOAP Fault differs from post-acceptance async failure.
15. Status API returns accurate state after restart/reconciliation.

### 20.1. DB Failure Test

Assert DB/Inbox rows roll back, the JMS receive transaction rolls back if transacted, the message redelivers per broker policy, and no side effects leak outside the transaction.

### 20.2. DB Commit with Failed ACK

Redelivery must not create a second side effect. Verify unique constraints, Inbox entries, and final business state.

### 20.3. Partner Timeout After Commit

A fake partner commits the side effect without returning a response. The consumer holds `UNKNOWN`/reconciliation, queries by idempotency key, and never sends a second side-effecting command.

## 21. Choosing a Transaction Pattern

| Pattern | Atomicity | Duplicate/loss handling | When appropriate |
|---|---|---|---|
| Local JMS transaction | JMS session resources | Redelivery per broker | JMS send/receive |
| Local DB transaction | DB resources | Does not coordinate broker | Persisting business state |
| XA/JTA | Enlisted XA resources | Coordinator/recovery; still needs business idempotency | DB + JMS atomicity |
| Outbox + relay | Business state + publish intent atomic in DB | Relay may duplicate | Async integration |
| Inbox + idempotent consumer | Inbox identity + DB effect atomic in DB | Separate JMS ACK per wiring | At-least-once consumers |
| Saga | Not globally atomic; uses compensation | Step-by-step retry/reconciliation | Multiple remote services |
| Synchronous SOAP | Request/response within timeout window | Timeout ambiguity | Short operations |

Choose based on consistency, throughput, partner capabilities, failure handling, and operational complexity.

## 22. Practice Lab: `SubmitOrder` Across SOAP, JMS, and Partner SOAP

~~~text
SOAP client
  -> Spring-WS SubmitOrderEndpoint
  -> DB Order + Outbox
  -> Outbox relay
  -> JMS orders.in
  -> Order worker
  -> Partner WebServiceTemplate
  -> Partner SOAP service
  -> Completion event/status
~~~

### Tasks

1. Design XSD/WSDL for the `SubmitOrder` request and acceptance response.
2. Acceptance response includes a request ID and status `ACCEPTED`.
3. Create the `Order` and `Outbox` event in the same DB transaction.
4. Have the relay publish a JMS event with a stable event ID/correlation ID.
5. Configure the listener container and explicit transaction semantics.
6. Create an `Inbox` table with a unique constraint on event ID.
7. Build an idempotent consumer.
8. Call the partner SOAP service via `WebServiceTemplate` with an idempotency key if supported.
9. Distinguish timeouts, business rejections, and completions.
10. Expose a status endpoint or SOAP query operation.
11. Configure retry/backoff/DLQ per failure category.
12. Simulate crashes at commit boundaries.
13. Test duplicate JMS messages and duplicate business commands.
14. Test partner commit with lost response.
15. Test compensation when a workflow step fails.
16. Monitor queue age, pending outbox rows, redeliveries, DLQ depth, and completion latency.
17. Document which API/event confirms `accepted` and which confirms `completed`.

**Acceptance criteria:** JMS ACK is never mistaken for business completion; producers never lose commands upon DB commit; duplicates never repeat side effects; remote timeouts reconcile properly; transaction boundaries are observable.

### 22.1. Scenario Questions

**A:** A listener writes to the DB successfully, then the process dies before JMS commit. The message redelivers. What does the Inbox do to avoid updating business state twice?

**B:** A commits Outbox and returns `ACCEPTED`. A worker calls B; B commits payment, but the response times out. What must A do before retrying?

**C:** A JTA DB/JMS transaction commits successfully, yet the downstream SOAP partner has not processed the event. Why can the business operation not be declared completed yet?

## 23. Pre-Deployment Checklist

- [ ] Define JMS ACK, JMS commit, DB commit, and business confirmation separately.
- [ ] Pick appropriate acknowledgement modes/session transactions.
- [ ] Identify the listener container's transaction manager.
- [ ] Never assume `@Transactional` covers DB, JMS, and remote SOAP.
- [ ] Document local boundaries and crash windows.
- [ ] Use XA only when resources support enlistment and a recovery plan exists.
- [ ] Outbox persists business state and publish intent in the same DB transaction.
- [ ] Inbox enforces a unique constraint and consumer is idempotent.
- [ ] Use stable event IDs, correlation IDs, and business idempotency keys.
- [ ] Retries have backoff/jitter, max attempts, and error classification.
- [ ] DLQ, alerts, audits, and replay procedures exist.
- [ ] Never blindly retry side-effecting SOAP calls after timeouts.
- [ ] Support `UNKNOWN`/reconciliation and status queries/callbacks.
- [ ] SOAP acceptance never reports `completed` prematurely.
- [ ] Event schemas/WSDL contracts are versioned.
- [ ] Callbacks/TLS/WS-Security are authenticated.
- [ ] Integration tests cover DB failure, JMS rollback, duplicates, and crash windows.
- [ ] Test partner commit with lost response and compensation failures.
- [ ] Monitoring separates transport metrics from business completion.
- [ ] Logs contain no secrets or sensitive raw payloads.

## 24. Key Takeaways

- **JMS ACK confirms a message under broker/session semantics**, not DB commits or remote business completion.
- **Local JMS transactions and local DB transactions are independent** unless coordinated.
- **XA/JTA coordinates only enlisted resources**, never remote HTTP SOAP partners automatically.
- **Remote SOAP side effects cannot be rolled back by local transactions**; timeouts yield uncertain outcomes.
- **Outbox** makes business state and publish intent atomic in the DB; the relay may still send duplicates.
- **Inbox/idempotency** prevents duplicate deliveries/commands from repeating side effects.
- **At-least-once + idempotent processing + reconciliation** is more realistic than system-wide exactly-once.
- **Retry/DLQ** requires backoff, alerting, and audited replays.
- **HTTP 202 / SOAP Accepted** means acceptance; business completion requires state/events/callbacks.
- **Saga/compensation** handles multi-service workflows; compensation is a new business action, not a global rollback.

**Self-check question:** A Spring-WS endpoint writes `Order` and `Outbox` in a DB transaction and returns SOAP `ACCEPTED`. A relay sends a JMS event; a consumer calls partner SOAP `ChargePayment`. The partner charges and commits, but the response times out. The consumer rolls back the JMS session, causing the event to redeliver. Explain why the JMS rollback does not roll back the partner's charge, design idempotency/reconciliation to avoid charging twice, distinguish ACK / DB commit / business completion, and explain the role of Outbox/Inbox or Saga.

## 25. References for Cross-Checking

- Jakarta Messaging API/specification: acknowledgement modes, transacted sessions, and delivery semantics.
- Spring Framework reference: transaction management and transaction manager selection.
- Spring Framework reference: JMS listener containers, `JmsTemplate`, and listener transaction behavior.
- Spring Boot reference: JMS auto-configuration and listener factories.
- Spring Web Services reference: `WebServiceTemplate`, SOAP transports, and interceptors.
- Broker/database provider documentation: XA support, JTA enlistment, redelivery, DLQ, and recovery.

Defaults and property names can change across Spring, Jakarta Messaging provider, and broker versions. Cross-check pinned dependencies and run integration tests against real brokers and databases; never infer production behavior solely from in-memory mocks.
