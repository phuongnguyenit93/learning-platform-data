# Listeners Holding Too Many Responsibilities

In Spring Modulith, application events allow a module to announce that a business event has occurred and let other modules react through listeners. A listener is the entry point for an event, yet it easily becomes the place holding all logic: reading and validating data, applying business rules, updating multiple aggregates, calling REST APIs, sending emails, recording audits, retrying, and handling errors.

This is the **Listeners Holding Too Many Responsibilities** anti-pattern. When a listener both receives the event and orchestrates every detail of the use case, the class becomes hard to understand, hard to test, and hard to change. A better structure is to keep the listener as a thin adapter: translate the event into a call to an application service or process manager with clear responsibilities. Business rules belong in the domain model/domain service; data access belongs in repositories; external integrations belong in outbound ports and adapters.

## 1. Why listeners easily bloat

A listener is often the first place where a new business flow becomes visible. When requirements are added, developers may keep appending logic to the existing method because all the needed data is already right there. Over time, a listener can end up doing all of the following at once:

- Validating payloads and looking up entities.
- Checking permissions or business preconditions.
- Calculating prices, fees, limits, or statuses.
- Mutating multiple aggregates or database tables.
- Calling payment, shipping, or HTTP APIs.
- Sending emails, notifications, and writing audit logs.
- Managing retries, timeouts, compensation, and workflow state.
- Logging, recording metrics, and handling every type of exception.

A listener with many lines of code is not automatically wrong. The problem lies in owning multiple reasons to change and multiple independent policies. When pricing rules change, when a partner API changes, or when a retry policy changes, the exact same listener has to be modified.

## 2. Anti-pattern example

Suppose Orders publishes `OrderPlaced`, and the Fulfillment module receives the event to verify the address, calculate shipping fees, create a shipment, send an email, and record an audit log.

```java
@Component
class OrderPlacedListener {

    private final OrderRepository orders;
    private final AddressClient addressClient;
    private final ShippingClient shippingClient;
    private final EmailClient emailClient;
    private final AuditRepository audits;
    private final PricingService pricing;

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var order = orders.findById(event.orderId()).orElseThrow();

        if (order.isCancelled()) {
            return;
        }

        var address = addressClient.verify(order.shippingAddress());
        var fee = pricing.calculateShipping(order, address);
        var shipment = shippingClient.create(order, fee);

        order.markShipmentCreated(shipment.id());
        orders.save(order);

        emailClient.sendShipmentCreated(order.customerEmail(), shipment);
        audits.save(AuditRecord.shipmentCreated(order.id(), shipment.id()));
    }
}
```

This illustrative code has several problems:

1. The listener orchestrates the entire use case itself and knows the details of many dependencies.
2. Order state transition rules are mixed together with HTTP integration and email sending.
3. An email failure can cause the listener to fail even though the shipment was already created.
4. Retrying the entire method can create a second shipment if the previous attempt already succeeded on the external system.
5. The listener's transaction can stay open while waiting on multiple network calls.
6. Unit tests have to mock too many collaborators just to verify a simple behavior.
7. Changing the email or shipping provider forces edits to the event-receiving class.

The listener has become an application service, domain service, integration adapter, and workflow coordinator all at once.

## 3. Identifying a listener taking on too many responsibilities

Common signs:

| Sign | Consequence |
|---|---|
| Constructor takes many unrelated clients/repositories | The class depends on many distinct policies |
| Long listener method with many business branches | Hard to follow the main flow and hard to test each branch |
| Listener creates transactions itself or manages multiple transactions | Data consistency boundaries are hard to determine |
| Multiple `try/catch` blocks per external service | Retry and error handling are scattered |
| Direct domain calculation logic inside the listener | Business rules are hard to reuse and test independently |
| One listener handles multiple unrelated events | Low cohesion; changing one use case affects others |
| Tests need broker, email, HTTP server, and database just to check rules | Business logic is coupled to infrastructure |
| The same logic snippet appears across multiple listeners | Rules are duplicated and prone to drift |

Do not use dependency count or line count as the sole criterion. A listener might call two services and still have high cohesion if they collaborate on one simple reaction. Conversely, a short listener calling one giant facade may simply be hiding complexity.

## 4. Separating responsibilities by role

A maintainable structure typically divides responsibilities as follows:

| Component | Responsibility |
|---|---|
| Event listener | Receive event, extract identifiers, and invoke the appropriate use case |
| Application service | Orchestrate one use case within the module, define transaction boundaries |
| Domain model/domain service | Protect invariants and execute business rules |
| Repository | Read/write aggregates or data owned by the module |
| Outbound port | Declare external system needs using the module's own contract |
| Infrastructure adapter | Implement ports using HTTP, brokers, email, or specific SDKs |
| Process manager/Saga | Track multi-step workflows, waiting states, timeouts, and compensation |
| Observability component | Record logs, metrics, and traces following shared conventions |

You do not need a separate class for every line of code. Split when a group of behaviors has its own reason to change, its own transaction/failure boundary, or needs independent testing.

## 5. Refactoring into a thin listener

After refactoring, the listener only translates the event into a use case call:

```java
@Component
class OrderPlacedListener {

    private final StartFulfillment startFulfillment;

    OrderPlacedListener(StartFulfillment startFulfillment) {
        this.startFulfillment = startFulfillment;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        startFulfillment.handle(event);
    }
}
```

The application service owns the processing flow inside the Fulfillment module:

```java
@Service
class StartFulfillment {

    private final OrderFulfillmentRepository fulfillments;
    private final ShippingAddressVerifier addressVerifier;
    private final ShippingQuoteProvider quoteProvider;
    private final ShipmentCreator shipmentCreator;

    StartFulfillment(
        OrderFulfillmentRepository fulfillments,
        ShippingAddressVerifier addressVerifier,
        ShippingQuoteProvider quoteProvider,
        ShipmentCreator shipmentCreator
    ) {
        this.fulfillments = fulfillments;
        this.addressVerifier = addressVerifier;
        this.quoteProvider = quoteProvider;
        this.shipmentCreator = shipmentCreator;
    }

    @Transactional
    public void handle(OrderPlaced event) {
        if (fulfillments.existsForOrder(event.orderId())) {
            return;
        }

        var address = addressVerifier.verify(event.shippingAddress());
        var quote = quoteProvider.quote(event.lines(), address);
        var fulfillment = Fulfillment.start(event, address, quote);

        fulfillments.save(fulfillment);
        shipmentCreator.request(fulfillment);
    }
}
```

The example shows that the listener does not know how to verify addresses or create shipments. However, `@Transactional` should not wrap a long-running network call in real implementations if doing so holds database connections/locks unnecessarily. The following sections clarify how to place transaction boundaries and handle external integrations.

The interface names in the example are contracts defined by the Fulfillment module. Specific HTTP or SDK adapters implement those interfaces. The application service depends on ports, not directly on vendor clients.

## 6. Putting business rules in the domain model

The application service orchestrates the use case, but should not become the dumping ground for every rule. Fulfillment invariants should be expressed in the aggregate or domain service.

Example:

```java
public class Fulfillment {

    private FulfillmentStatus status;
    private final UUID orderId;
    private ShipmentId shipmentId;

    public void markShipmentCreated(ShipmentId shipmentId) {
        if (status != FulfillmentStatus.READY_FOR_SHIPMENT) {
            throw new InvalidFulfillmentTransitionException(status);
        }

        this.shipmentId = shipmentId;
        this.status = FulfillmentStatus.SHIPMENT_CREATED;
    }
}
```

The domain model decides whether a transition is valid. The listener should not check conditions itself and mutate multiple fields directly. If an event is redelivered, the aggregate can reject duplicate transitions or the application service can detect an already-completed operation via an idempotency key.

Do not move logic into the domain model solely to make the listener shorter. Rules that belong to the domain go in the domain; orchestration, repository calls, and port coordination belong in the application layer.

## 7. Do not turn a listener into a process manager

A listener may need to kick off a multi-step workflow. If it holds state in fields, waits for callbacks, and manages timeouts, retries, and compensation with `if/else` branches, it is performing the role of a process manager/Saga without an explicit state model.

Example fulfillment workflow:

1. Verify address.
2. Request inventory reservation.
3. Wait for `InventoryReserved`.
4. Request shipment creation.
5. Wait for `ShipmentCreated`.
6. Notify outcome.

This is a multi-event workflow that can span multiple transactions. Store process state with statuses such as `WAITING_FOR_INVENTORY`, `WAITING_FOR_SHIPMENT`, `COMPLETED`, and `FAILED`. Each listener receiving an event simply invokes a transition/use case on the process manager.

```java
@Component
class InventoryReservedListener {

    private final FulfillmentProcessManager processes;

    InventoryReservedListener(FulfillmentProcessManager processes) {
        this.processes = processes;
    }

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        processes.onInventoryReserved(event);
    }
}
```

The process manager is responsible for checking process ID, version, transitions, timeouts, and the next command. This separation allows workflows to recover after restarts and be tested with clear input/output events.

## 8. Handling external services through outbound ports

Listeners with too many responsibilities often call `RestClient`, `WebClient`, `JavaMailSender`, or vendor SDKs directly. That couples business logic to infrastructure details.

Define the port in business terms:

```java
public interface ShipmentCreator {
    ShipmentCreationResult request(CreateShipmentRequest request);
}
```

The adapter implements the port using an HTTP client:

```java
@Component
class HttpShipmentCreator implements ShipmentCreator {

    private final RestClient restClient;

    HttpShipmentCreator(RestClient.Builder builder) {
        this.restClient = builder.baseUrl("https://shipping.example")
            .build();
    }

    @Override
    public ShipmentCreationResult request(CreateShipmentRequest request) {
        return restClient.post()
            .uri("/shipments")
            .body(request)
            .retrieve()
            .body(ShipmentCreationResult.class);
    }
}
```

The URL is illustrative only. In a real application, base URL, authentication, timeouts, and retry policies come from secure configuration. The adapter translates transport errors into exceptions or results per the defined contract; it does not decide the final business state itself.

Ports make it easy to unit-test application services with fakes while allowing adapters to be swapped without modifying listeners or the domain model.

## 9. Avoiding holding transactions while waiting on the network

A database transaction should be short and protect changes that require atomicity. If a listener opens a transaction and then makes three sequential HTTP calls, connections and locks can be held throughout the network wait.

A commonly suitable structure:

1. A short transaction creates or updates process state to `PENDING` and writes a command/outbox record.
2. A dispatcher sends the command externally after commit.
3. Upon receiving the result, a listener calls an application service in a separate transaction.
4. The service updates state and writes the next event/outbox entry in the same transaction.

If business requirements demand a synchronous call, still enforce timeouts and hold transactions only when truly necessary. Do not place `@Transactional` on listeners mechanically; define transaction boundaries at application services and persistence operations.

## 10. Do not swallow exceptions in listeners

Overloaded listeners often contain many `try/catch` blocks. A common anti-pattern is logging an exception and letting the method finish normally:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        startFulfillment.handle(event);
    } catch (Exception exception) {
        log.error("Fulfillment failed", exception);
    }
}
```

When the method returns normally, the infrastructure may consider the listener finished. The publication can be marked completed even though the business work was never processed. If an error needs retrying, let the exception propagate to the publication management mechanism or transition to a durable error state according to policy.

You can catch an exception to add context and then rethrow it:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        startFulfillment.handle(event);
    } catch (RetryableFulfillmentException exception) {
        log.warn(
            "Cannot start fulfillment: eventId={}, orderId={}",
            event.eventId(),
            event.orderId(),
            exception
        );
        throw exception;
    }
}
```

Not every exception should be retried. Business errors such as an unsupported address should be modeled as business outcomes; transient errors such as network timeouts can be retried with bounds; payload/schema errors require quarantine or intervention. This classification belongs to use-case/infrastructure policy, not scattered across listeners.

## 11. Idempotency is the use case's responsibility

A listener can be invoked again due to retries, restarts, or publication recovery. If a listener calls a non-idempotent application service, side effects can still repeat even when the listener itself is very short.

The application service should accept an event ID or command ID to guard against duplicate effects:

```java
@Transactional
public void handle(OrderPlaced event) {
    if (!inbox.insertIfAbsent("fulfillment-order-placed", event.eventId())) {
        return;
    }

    var fulfillment = Fulfillment.start(event);
    fulfillments.save(fulfillment);
}
```

`insertIfAbsent` must rely on a unique constraint and an atomic database operation. The inbox record and business state changes must commit in the same transaction. If the service calls an external system, use a stable idempotency key or outbox/operation state; a database transaction cannot roll back a request already accepted by an external system.

Listeners should not maintain an in-memory `Set<UUID>` for deduplication because that state is lost on restart and does not coordinate across multiple instances.

## 12. Separating notifications and audits from the main use case

Sending emails and writing audits usually have different failure policies from creating a fulfillment. If the email provider fails, notifications can be retried without creating the shipment again. If auditing is mandatory, its durability and fail-open/fail-closed behavior must be defined separately.

Events can be published once business state commits:

```java
@Transactional
public void markShipmentCreated(UUID fulfillmentId, ShipmentId shipmentId) {
    var fulfillment = fulfillments.getRequired(fulfillmentId);
    fulfillment.markShipmentCreated(shipmentId);
    fulfillments.save(fulfillment);

    events.publishEvent(new ShipmentCreated(
        UUID.randomUUID(),
        fulfillment.orderId(),
        shipmentId.value(),
        clock.instant()
    ));
}
```

The Notification module and Audit module can listen to `ShipmentCreated` under separate contracts. They manage their own retries, deduplication, and storage. If publication durability across restarts is needed, configure Event Publication Registry persistence or an appropriate outbox; `publishEvent()` alone is not a broker and does not guarantee durable delivery by itself.

Do not emit extra events just to split a method into multiple listeners if the steps still require atomicity within a single use case. Determine business boundaries and failure semantics before splitting.

## 13. When can a single listener handle multiple events?

A listener class may have multiple methods receiving events for the same capability if they share a purpose and the same reason to change. For example, `PaymentResultListener` receives `PaymentAuthorized` and `PaymentDeclined`, and calls two corresponding use cases in the Payments/Orders module.

Split classes when:

- Events belong to different capabilities or modules.
- Transaction/failure policies differ.
- A group of events requires a separate executor, security context, or observability.
- Methods have many unrelated dependencies.
- Changes to one event frequently conflict with another group of events.

There is no rigid rule requiring one listener class per event. Use cohesion and reasons to change to decide. One class with two short methods serving a single purpose can be clearer than two single-method classes lacking a real responsibility boundary.

## 14. Transaction phase and `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener` to express listeners at module boundaries. This annotation is designed for asynchronous execution and a separate transaction according to the semantics of the corresponding Spring Modulith/Spring Framework version; in common versions, it combines async execution, a post-commit transactional event listener, and `REQUIRES_NEW` propagation.

This does not mean every error is automatically retried forever. You must configure the executor, transaction manager, and Event Publication Registry persistence appropriate for the version in use. An asynchronous listener also does not propagate exceptions back to the caller that published the event like a synchronous call would.

If using `@TransactionalEventListener`, pick the right phase such as `AFTER_COMMIT` when the listener should only process committed changes. If the listener needs to write data, use an appropriate new transaction. Avoid stacking multiple annotations with overlapping semantics on the same method without understanding how they interact.

## 15. Event Publication Registry does not replace responsibility design

The Event Publication Registry tracks publications to listeners managed by Spring Modulith. With an appropriate persistence implementation, the registry stores publication state and helps detect incomplete work after failures or restarts.

The registry aids publication recovery, but it does not make a listener easier to maintain. If a listener contains many non-idempotent side effects, replay can cause repeated errors. If a listener swallows exceptions, the registry may observe the method completing normally even though the use case failed.

A thin listener combined with an idempotent application service makes recovery clean:

- The listener receives the event and forwards it to the use case.
- The use case protects invariants and transactions.
- Outbound side effects are isolated behind ports/outboxes or a process manager.
- Retryable exceptions propagate to the infrastructure.
- Publications complete only upon the listener's successful lifecycle.

Do not update registry tables directly to mark failed publications as completed. Use the recovery APIs supported in your Spring Modulith version.

## 16. Testing listeners after refactoring

Separating responsibilities makes each layer testable with clear scope:

| Test layer | What to verify |
|---|---|
| Listener unit test | Event is forwarded to the right use case with the right ID/data |
| Application service test | Use case orchestrates the right order and handles outcomes |
| Domain test | Invariants and state transitions are correct |
| Repository integration test | Persistence, unique constraints, and transactions work properly |
| Adapter test | HTTP/email/broker mapping and error translation |
| Module integration test | Events are published/received across module boundaries |
| Recovery test | Listener failure, publication retry, and idempotency |

A listener unit test can be very small:

```java
@ExtendWith(MockitoExtension.class)
class OrderPlacedListenerTests {

    @Mock
    StartFulfillment startFulfillment;

    @InjectMocks
    OrderPlacedListener listener;

    @Test
    void delegatesEventToUseCase() {
        var event = TestEvents.orderPlaced();

        listener.on(event);

        verify(startFulfillment).handle(event);
    }
}
```

This test verifies that the listener acts solely as an adapter. It does not prove transaction, publication registry, or broker behavior; those behaviors require dedicated integration tests.

## 17. Testing transactions, duplicates, and failures

Application services should be tested for:

- A valid event creates the expected fulfillment state.
- Duplicate events do not create a shipment or reservation twice.
- Two events with different IDs but identical payloads are handled according to business rules.
- Domain errors leave no partial state changes.
- Database errors roll back both the Inbox record and business state.
- External system errors are classified and mapped to appropriate state/retries.
- Late-arriving events do not revert a process to an older state.
- Notification failures do not trigger shipment recreation.

For async listeners, use Spring Modulith `Scenario` or Awaitility to await results with a timeout rather than fixed `Thread.sleep()`. For concurrency and unique constraints, test against an appropriate database instead of only mocking repositories.

## 18. Observing without cramming logging into listeners

Observability needs to be consistent without making every listener build its own logging framework. Use a shared convention or component to record:

- Event ID, event type, and correlation ID.
- Module/listener or use case invoked.
- Aggregate/process ID and version when needed.
- Processing outcome, duration, and attempt number if available.
- Exception type/root cause on failure.

Useful metrics include processing duration, listener failures, incomplete publications, retry counts, duplicate counts, and process backlog. Do not use event IDs or order IDs as high-cardinality metric labels; keep detailed identifiers in logs/traces.

If context needs to be added before rethrowing an exception, the listener can log once at the appropriate boundary. Avoid logging the same stack trace at every layer and creating noise. Do not log full event payloads if they contain sensitive data.

## 19. Safe refactoring workflow

When a listener has grown large, you do not have to rewrite the entire flow at once. Refactor incrementally:

1. List the listener's current responsibilities and side effects.
2. Identify invariants, transaction boundaries, and failure policies for each part.
3. Write characterization tests for current behavior, including duplicates and key errors.
4. Extract a use case/application service named after the business action.
5. Move invariant rules into the aggregate/domain service.
6. Move HTTP, email, broker, and SDK calls behind outbound ports/adapters.
7. Extract multi-step workflows into a process manager/Saga if state must persist across events.
8. Keep the listener strictly responsible for receiving the event and delegating.
9. Verify transactions, idempotency, retries, and publication recovery after each step.
10. Delete the old logic once tests confirm the new path has identical semantics.

Do not split classes just to shrink line counts. Every new abstraction should have a name reflecting a concrete responsibility and a clear testing or change boundary.

## 20. Example module package structure

A Fulfillment module can be organized as:

```text
fulfillment/
├── api/
│   └── FulfillmentStatusView.java
├── events/
│   └── ShipmentCreated.java
├── application/
│   ├── StartFulfillment.java
│   ├── HandleInventoryResult.java
│   └── FulfillmentProcessManager.java
├── domain/
│   ├── Fulfillment.java
│   ├── FulfillmentStatus.java
│   └── FulfillmentPolicy.java
├── persistence/
│   └── JpaFulfillmentRepository.java
└── integration/
    ├── HttpShipmentCreator.java
    └── EmailNotificationAdapter.java
```

This is a reference layout, not a mandatory Spring Modulith structure. What matters is that internal packages are encapsulated, other modules only consume published API/event contracts, and infrastructure adapters do not leak details into the domain.

## 21. Common flawed fixes

| Fix attempt | Why it is insufficient |
|---|---|
| Moving all code into an `EventHandlerHelper` | Just renames the class; responsibilities remain lumped in one place |
| Creating one service per method | Increases class count without creating meaningful cohesion or boundaries |
| Catching every exception and logging it | Can cause publications to be mistakenly marked as completed |
| Using `@Async` to make the listener "lightweight" | Only changes the execution thread; does not separate responsibilities |
| Putting all logic into a domain service | Can couple the domain to infrastructure or improperly orchestrate use cases |
| Splitting every side effect into a new event | Can create unnecessary transactions and intermediate states |
| Keeping all operations in one transaction | Lengthens transactions and blurs failure boundaries |
| Adding retries without idempotency | Side effects can repeat upon reprocessing |

A good refactoring clarifies who owns rules, who orchestrates use cases, who talks to external systems, and how recovery works when a step fails.

## 22. Listener design checklist

- [ ] Listener has one clear purpose: receive the event and invoke the appropriate use case.
- [ ] Listener contains no domain rules and does not mutate multiple aggregates directly.
- [ ] Listener does not depend directly on multiple vendor clients/SDKs.
- [ ] Application service orchestrates the use case and defines transaction boundaries.
- [ ] Domain model protects invariants and state transitions.
- [ ] Outbound integrations sit behind appropriate ports/adapters.
- [ ] Multi-step workflows have process state/process managers when needed.
- [ ] Transactions are not held unnecessarily while waiting on network calls.
- [ ] Consumers are idempotent under duplicate delivery and retries.
- [ ] Retryable exceptions are not swallowed; business errors produce clear outcomes.
- [ ] Notifications/audits have failure policies independent of the primary use case.
- [ ] Event Publication Registry/outbox is configured according to durability requirements.
- [ ] Unit tests cover listener/use case/domain and integration tests cover transactions/recovery.
- [ ] Logs, metrics, and traces follow a shared convention without duplicating or leaking sensitive payloads.

A listener is the intake gate for application events, not the place to house every rule and side effect in the system. In Spring Modulith, keeping listeners thin, moving orchestration to application services, protecting invariants in the domain model, and isolating external integrations behind ports/adapters make modules easier to test and evolve. For multi-step workflows, a process manager combined with clear transaction boundaries, idempotency, and the Event Publication Registry provides a solid recovery foundation without turning listeners into unmanageable blocks of code.
