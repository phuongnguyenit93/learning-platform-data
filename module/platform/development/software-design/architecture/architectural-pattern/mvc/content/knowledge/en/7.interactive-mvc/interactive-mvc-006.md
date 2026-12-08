# Distinguishing UI Events and Business Events

In an interactive MVC application, a single user action can produce multiple kinds of events across different layers. When a user clicks a button, enters text, selects an item, or submits a form, the browser emits a UI event. The server receives the request, checks permissions and business rules, and may record a business event such as `OrderSubmitted` or `PaymentAuthorized`.

These two kinds of events are related, yet not synonymous. A UI event describes what just happened during screen interaction. A business event describes a fact meaningful to the business domain that has been confirmed by the system. Distinguishing them prevents the UI from deciding business state while keeping notifications, integrations, and testing consistent.

## 1. What Is a UI Event?

A UI event is emitted by the browser, UI components, or client-side libraries when an interaction or change occurs in the interface.

Common examples:

- `click`: the user clicks a button or link.
- `input`: the value of an input field changes.
- `change`: a selected or entered value changed according to element rules.
- `submit`: a form is submitted.
- `focus` and `blur`: an element gains or loses focus.
- `keydown`: the user presses a key.
- `scroll`: a content region is scrolled.
- Custom client-side application events, such as `cart:item-selected`.

UI events typically have a scope and lifecycle tied to the page or UI component. They may be used simply to update display state, perform initial input validation, open a dialog, change a filter, or send a request to the server.

For example, when a user clicks the “Submit Order” button, the browser emits `click`. If the button is inside a form, the browser may proceed to emit `submit`. These two events only indicate that an interaction occurred; they do not prove the order is valid or has been saved successfully.

### 1.1. Characteristics of a UI event

| Characteristic | Description |
|---|---|
| Origin | Browser, component, or client-side code |
| Meaning | Describes an action or change in the interface |
| Scope | Page, component, form, or interaction session |
| Lifecycle | Usually short; may end when the page reloads |
| Attached data | Source element, input value, key, pointer coordinates, or custom payload |
| Trustworthiness | Can be modified or forged by the client |
| Consumers | Event handlers, other components, or request-sending code |

A UI event is not proof of server-accepted state. A user can invoke JavaScript manually, tamper with requests, or send requests with another tool without interacting through the UI at all.

### 1.2. UI event example

HTML:

```html
<form id="order-form">
  <label for="customer-note">Note</label>
  <input id="customer-note" name="note" />

  <button type="submit">Submit Order</button>
</form>

<p id="form-message" aria-live="polite"></p>
```

JavaScript:

```javascript
const form = document.querySelector("#order-form");
const message = document.querySelector("#form-message");

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  message.textContent = "Submitting order...";

  const formData = new FormData(form);

  const response = await fetch("/orders", {
    method: "POST",
    body: formData
  });

  if (response.ok) {
    message.textContent = "Request has been received.";
  } else {
    message.textContent = "Unable to submit order. Please check again.";
  }
});
```

Here, `submit` is a UI event. JavaScript prevents the browser's default form submission and issues an HTTP POST. Only after the server successfully processes the request does the UI receive a success response. The text “Request has been received.” in the example is merely feedback text; it does not create a business event by itself.

In real applications, handle network errors, non-JSON responses if any, submitting state, and duplicate submissions. Client-side checks only assist UX; the server must still authenticate and validate data.

## 2. What Is a Business Event?

A business event (or domain event) represents a meaningful occurrence in the business domain that has happened and been confirmed by the system. Examples:

- `OrderSubmitted`: an order has been validly submitted.
- `OrderConfirmed`: an order has been confirmed.
- `PaymentAuthorized`: a payment has been authorized.
- `LeaveRequestApproved`: a leave request has been approved.
- `InventoryReserved`: stock has been reserved for an order.
- `UserRegistered`: a user account has been successfully registered.

A business event expresses a fact within the business domain, typically named in the past tense or as something that “has occurred.” It does not merely describe user intent.

For example:

- “User clicked the Submit Order button” is a UI event.
- “User requested to submit an order” is an intent or command.
- “Order has been submitted” is a business event, emitted only after the system confirms the operation is valid.

### 2.1. Characteristics of a domain event

| Characteristic | Description |
|---|---|
| Origin | Business domain or application component confirming a business outcome |
| Meaning | A business-meaningful fact has occurred |
| Scope | Aggregate, bounded context, or business workflow |
| Lifecycle | Can be handled immediately, after commit, or stored for later processing |
| Attached data | Event identifier, related entity, timestamp, and data needed by consumers |
| Trustworthiness | Must be produced from server-confirmed outcomes |
| Consumers | Business handlers, application components, or integration systems |

Domain events can notify other components without forcing the emitter to know all consumers. For example, after an order is submitted successfully, the system can record history, send notifications, update metrics, or start the next workflow step.

Not every UI interaction should create a domain event. Opening a tab, focusing an input field, or hovering the mouse usually carries no business meaning worth persisting.

### 2.2. What should a business event describe?

An event typically contains the following information:

- **Event ID:** unique identifier for tracing and deduplication support.
- **Event type:** event type name, e.g., `OrderSubmitted`.
- **Aggregate ID:** related business entity, e.g., order ID.
- **Occurred at:** timestamp when the event occurred.
- **Version or sequence:** ordering within the entity's scope if required by the business.
- **Payload:** data needed by consumers to process the event.

Illustrative structure example:

```json
{
  "eventId": "evt-8f6c",
  "eventType": "OrderSubmitted",
  "orderId": "ord-1024",
  "occurredAt": "2026-11-19T10:30:00Z",
  "version": 3
}
```

This is an illustrative contract, not a mandatory format. Payloads should contain the minimal data required. Avoid putting passwords, tokens, sensitive payment data, or entire internal objects into events.

## 3. Distinguishing UI Event, Command, and Business Event

A common mistake is treating everything called an “event” as the same thing. In application design, distinguish at least three concepts:

- **UI event:** what happened in the UI, e.g., user clicked a button.
- **Command:** a request for the system to perform an action, e.g., `SubmitOrder`.
- **Business/domain event:** what happened after the system processed successfully, e.g., `OrderSubmitted`.

A command expresses intent and can be rejected. A domain event expresses a confirmed outcome. A UI event can lead to a command, though not always.

| Situation | Type | Meaning |
|---|---|---|
| User clicks “Submit Order” | UI event: `click` | A UI interaction occurred |
| Form is submitted | UI event: `submit` | Client starts sending data |
| Client sends request to create/submit order | Command/request: `SubmitOrder` | Requests server to execute business logic |
| Server checks order validity | Business processing step | System verifies conditions and permissions |
| Order is saved in submitted state | Model state change | Business outcome is recorded |
| System emits `OrderSubmitted` | Domain event | Order was successfully submitted |
| Notification service sends email | Consumer/handler | A component reacts to the event |

A command can fail due to invalid data, unauthorized user, out-of-stock items, or disallowed current state. In those cases, `OrderSubmitted` must not be emitted as though the order had been submitted.

## 4. Where Do Both Event Types Belong in MVC?

MVC separates receiving interactions, processing data/business rules, and presentation. UI events usually originate in the View or client-side code; requests are received by the Controller; Services coordinate use cases; Models enforce business rules and may record domain events; Views reflect the new state.

```mermaid
flowchart TD
    A["User interacts"] --> B["UI event: click / submit"]
    B --> C["Client sends HTTP request"]
    C --> D["Controller binds and validates input"]
    D --> E["Service processes command"]
    E --> F{"Business conditions valid?"}
    F -- "No" --> G["Return error / validation result"]
    G --> H["View displays error"]
    F -- "Yes" --> I["Model changes state"]
    I --> J["Persist changes"]
    J --> K["Domain event: OrderSubmitted"]
    K --> L["Handler / consumer"]
    J --> M["Controller returns result"]
    M --> N["View updates UI"]
```

### 4.1. View and JavaScript: receiving UI events

The View creates UI elements and attaches interaction behaviors. Event handlers can:

- Update display state, e.g., open/close a menu.
- Perform preliminary validation, e.g., required fields.
- Send requests to the Controller.
- Display pending state or response errors.

The View should not declare a business operation succeeded merely because the user clicked a button. It must wait for the server response or updates from an authoritative data stream.

### 4.2. Controller: translating interactions into structured requests

The Controller receives the HTTP request, validates input at an appropriate level, and calls the Service. The Controller does not need to know which DOM event happened earlier. From the server's perspective, it handles a request with a concrete method, path, identity, and payload.

Never send a string like `"OrderSubmitted"` from JavaScript and let the server trust that the order has been submitted. The client can only request `SubmitOrder`; the server determines the outcome and emits the business event upon success.

### 4.3. Service: coordinating commands

The Service verifies permissions, loads the latest data, applies business policies, and coordinates state changes. If conditions are not satisfied, the Service returns an appropriate error or rejection result.

The Service is also where domain events are typically tied to transactions or the application's event-publishing mechanism. Depending on design, an aggregate can record events internally during state transition; the application layer collects and publishes them after saving successfully.

### 4.4. Model/Domain Model: enforcing rules and recording events

The Model enforces invariants and valid state transitions. For example, an order can only be submitted while still in draft status and containing at least one line item.

Upon a successful state transition, the Model or aggregate can record `OrderSubmitted`. Events must reflect what happened, not a pending request.

### 4.5. Handlers and consumers: reacting to business events

Handlers receive domain events to perform related work. There can be multiple consumers:

- Recording order history.
- Sending confirmation emails.
- Updating counters or reports.
- Creating fulfillment preparation requests.
- Publishing integration events to external systems.

Handlers need proper error and deduplication rules. If consumers run asynchronously, do not assume all side tasks have finished before the Controller returns a response.

## 5. Complete Example: Submitting an Order from the UI

Suppose an order page has a “Submit Order” button. The user enters a shipping address and clicks the button.

### 5.1. On the UI side

```html
<form id="checkout-form">
  <label for="address">Shipping address</label>
  <input id="address" name="address" required />

  <button type="submit">Submit Order</button>
  <p id="message" aria-live="polite"></p>
</form>
```

```javascript
const form = document.querySelector("#checkout-form");
const message = document.querySelector("#message");

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  message.textContent = "Submitting request...";

  const response = await fetch("/orders/1024/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      shippingAddress: form.address.value
    })
  });

  if (response.ok) {
    message.textContent = "Order has been submitted.";
  } else {
    message.textContent = "Unable to submit order.";
  }
});
```

The `submit` event only initiates the request. The client does not emit the `OrderSubmitted` business event itself. The success message is displayed only after the server returns a successful response.

A production example needs to handle network errors, timeouts, validation responses, and repeated clicks. The button can be disabled while waiting to improve UX, yet the server still needs duplicate-submission protection where business rules require it.

### 5.2. Controller receiving the command

```java
public record SubmitOrderRequest(String shippingAddress) {}

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplicationService orderService;

    public OrderController(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PostMapping("/{orderId}/submit")
    public ResponseEntity<Void> submit(
            @PathVariable UUID orderId,
            @Valid @RequestBody SubmitOrderRequest request,
            Authentication authentication) {

        orderService.submit(
            orderId,
            request,
            authentication.getName()
        );

        return ResponseEntity.noContent().build();
    }
}
```

The Controller maps POST to a command operation. Identity is obtained from the server's authentication context, rather than accepting an arbitrary `userId` in the body as source of truth.

### 5.3. Model protecting state transitions

```java
public class Order {

    private UUID id;
    private OrderStatus status;
    private List<OrderLine> lines;
    private final List<Object> domainEvents = new ArrayList<>();

    public void submit(String shippingAddress) {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException(
                "Only draft orders can be submitted"
            );
        }

        if (lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        if (shippingAddress == null || shippingAddress.isBlank()) {
            throw new InvalidShippingAddressException();
        }

        this.status = OrderStatus.SUBMITTED;

        domainEvents.add(new OrderSubmitted(
            id,
            Instant.now()
        ));
    }

    public List<Object> domainEvents() {
        return List.copyOf(domainEvents);
    }
}
```

This is illustrative code. In a real application, inject `Clock` for testing time, use concrete event types instead of `Object`, and provide a method to drain/clear events once dispatched.

The key point is that `submit` protects the state transition itself. The event is recorded only after business conditions are met and the Model transitions to the submitted state.

### 5.4. Service coordinating and persisting changes

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher eventPublisher;

    @Transactional
    public void submit(
            UUID orderId,
            SubmitOrderRequest request,
            String username) {

        Order order = orderRepository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);

        authorization.requireCanSubmit(username, order);

        order.submit(request.shippingAddress());

        orderRepository.save(order);

        order.domainEvents().forEach(eventPublisher::publishEvent);
    }
}
```

This example shows the coordination point, though note one caveat: if events are published inside the transaction before it commits, listeners may execute while changes are not yet committed. If listeners perform external side effects or re-read data, choose the processing timing carefully.

For in-application handling, Spring provides `@TransactionalEventListener(phase = AFTER_COMMIT)` to run listeners after transaction commit. This works for some side tasks, though in-memory events can be lost if the process stops right after commit before the listener completes.

For events that must not be lost on system failure, use a Transactional Outbox: save business changes and an outbox record in the same transaction; a separate process reads the outbox and sends messages to the broker. Consumers must support idempotency because messages may be redelivered.

### 5.5. Handler processing the domain event

```java
@Component
public class OrderSubmittedHandler {

    private final OrderHistoryService historyService;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderSubmitted event) {
        historyService.recordSubmission(
            event.orderId(),
            event.occurredAt()
        );
    }
}
```

This handler illustrates recording history after commit. If the handler writes additional data to the database, open a separate transaction for that operation (e.g., using `REQUIRES_NEW` where appropriate), since the original transaction already committed. If sending emails or calling external services is needed, consider asynchronous processing, retries, and outbox depending on required delivery guarantees.

## 6. Domain Event, Application Event, and Integration Event

Event terms are often used closely together yet have different scopes:

| Type | Scope | Example | Purpose |
|---|---|---|---|
| UI event | Browser/UI component | `submit`, `click` | React to interaction |
| Domain event | Business domain | `OrderSubmitted` | Describe a business fact |
| Application event | Within one application | Event published by Spring publisher to listeners | Connect components in-process |
| Integration event | Boundary between systems | `order.submitted.v1` sent via broker | Notify other systems of events |

A domain event can be translated into an integration event, yet internal objects should not be sent externally by default. Integration events are more public contracts requiring stable schemas, versioning, compatibility rules, and data control.

Application event is a broad term for events passed between application components. It may represent a domain event, yet not every application event is a business fact.

## 7. Synchronous, Asynchronous, and Execution Order

Not every domain event needs asynchronous processing. Choose the handling mode based on business requirements.

### Synchronous processing

Handlers run immediately within the same processing flow. This fits when handler results are needed to complete the use case and processing time is short.

Advantages are straightforward flows and immediate error feedback. Drawbacks are slower requests, tighter component coupling, and handler failures affecting the primary operation.

### Post-commit processing in the same process

Handlers are triggered after transaction commit. This avoids running side tasks before data is officially saved. However, if the process stops before a handler finishes, in-memory events may be lost.

### Asynchronous processing via message broker

The application writes events to an outbox or durable mechanism, and a publisher sends messages to a broker. Consumers process independently and can retry and scale separately.

This increases durability and reduces temporal coupling between systems, yet requires managing duplicate messages, ordering, retries, dead-letter queues, and monitoring.

### Ordering and consistency

If two events for the same order must be processed in order—for example `OrderSubmitted` before `OrderCancelled`—the system needs sequence/version numbers or partitioning keys by aggregate ID. Do not assume a message broker guarantees global ordering.

## 8. Preventing Duplicate Processing and Designing Safe Consumers

In asynchronous environments, a message may be delivered multiple times due to retries or lost acknowledgments. Consumers must support idempotent processing: receiving the same event again does not repeat business effects.

Common approaches:

- Store processed `eventId` values and check before executing.
- Use unique constraints on processing records or created tasks.
- Design conditional updates so they cannot be applied twice.
- Record processing status and errors so retries are safe.
- Isolate sending emails/payments/external calls into operations with idempotency keys if providers support them.

Example consumer inbox table:

| event_id | consumer_name | processed_at |
|---|---|---|
| evt-8f6c | order-history | 2026-11-19T10:31:00Z |

The consumer executes side effects only when no matching record exists. Checking and recording completion must happen within an appropriate transaction so two concurrent consumers do not process duplicates.

## 9. Event Security and Reliability

Principles to follow:

- Do not trust client-sent event names or payloads to assert that a business action occurred.
- Authenticate and authorize requests before running commands.
- Emit domain events only after business rules allow and state has updated.
- Limit payloads to consumer needs, avoiding unnecessary personal data or secrets.
- Verify the source of integration events and validate schemas.
- Include event ID, correlation ID, or trace ID to trace execution chains.
- Configure bounded retries, dead-letter handling, and alerts for unrecoverable errors.
- Do not log tokens, passwords, or sensitive data into event logs.

The client can send a valid command, yet only the server confirms the result. If the UI sends payload `{"eventType":"PaymentAuthorized"}`, that does not mean payment was authorized. Payment status must be confirmed by the business workflow or a trusted payment provider.

## 10. Testing UI Events and Business Events

The two kinds of events must be tested at different layers.

### Testing UI events

Verify UI behavior:

- Clicking the submit order button triggers the submit handler.
- The form prevents submission when required fields are invalid.
- While a request is running, the UI shows a pending state and restricts duplicate submissions.
- When the server returns an error, the message displays properly.
- When the server returns success, the UI transitions to the appropriate state.

### Testing domain events

Verify business rules:

- When a valid order transitions from `DRAFT` to `SUBMITTED`, `OrderSubmitted` is recorded.
- When an order has no line items, the operation is rejected and no event is emitted.
- When the user lacks permission, state remains unchanged and no event is emitted.
- The event contains the right aggregate ID and timestamp.
- Events are processed by consumers only after commit as designed.
- Consumers receiving the same event multiple times do not produce duplicate effects.

### Test matrix table

| Scenario | UI event/request | Business outcome | Domain event |
|---|---|---|---|
| User submits valid order | Submit + POST | Order transitions to `SUBMITTED` | `OrderSubmitted` emitted |
| Missing shipping address | Submit + POST | Validation fails | None |
| Order has no line items | Submit + POST | Rejected by rule | None |
| User lacks permission | Submit + POST | Rejected | None |
| Request resent | Two POSTs for same command | Only one valid outcome per idempotency policy | No duplicate effect |
| Consumer receives message twice | No new UI event | Effect applied once | Consumer handles idempotently |

Integration tests must verify transaction rollback when persistence fails and confirm events are not published as completed facts. With an outbox, test both saving data and outbox together, message redelivery by publisher, and consumer failure followed by retry.

## 11. Common Design Mistakes

### Calling click a business event

A click only proves the user interacted. It does not prove the server accepted the business operation. Map click/submit into a request or command and let the server confirm the outcome.

### Letting the client emit domain events

Client-side event names and payloads can be tampered with. The client sends intent; the server validates and emits domain events from confirmed business outcomes.

### Publishing events before transaction commit

Consumers may observe uncommitted state or perform external side effects while the main transaction rolls back. Use after-commit or outbox depending on durability requirements.

### Using domain events as commands

An event describes what happened. To ask the system to do something, use a command named to express intent, such as `SubmitOrder`, instead of `OrderSubmitted`.

### Merging all events into one generic type

DOM events, commands, domain events, and integration events have different lifecycles, trustworthiness, and consumers. Merging them makes responsibilities and contracts hard to control.

### Ignoring duplicate messages

Retries are normal behavior in distributed systems. Non-idempotent consumers can send emails multiple times, double-credit points, or create duplicate data.

### Putting too much data into payloads

Events may be stored long-term or transmitted across many systems. Oversized payloads containing sensitive data or coupled to internal Entity structures create security risks and make schema upgrades difficult.

## 12. Checklist for Designing Events in Interactive MVC

1. Identify whether the event originates in the browser or in the business domain.
2. Distinguish UI events, commands, domain events, and integration events.
3. UI events only drive interaction or initiate requests.
4. Controllers receive structured commands/requests and validate input.
5. Services verify permissions and coordinate use cases.
6. Models enforce invariants and record domain events only on valid state transitions.
7. Events reflect confirmed facts with clear names and payloads.
8. Decide whether events are handled synchronously, after-commit, or via outbox/broker.
9. Consumers implement idempotency, retries, and proper error observability.
10. Payloads contain no secrets and include only necessary data.
11. Tests cover success, rejection, rollback, duplicate delivery, and consumer failures.

## Conclusion

UI events and business events belong to two distinct boundaries in an MVC application. UI events reflect screen interactions and typically lead to a request or command. Domain events reflect business facts after the server verifies conditions and saves valid changes. Keeping this boundary clear lets the View focus on interaction, the Controller coordinate requests, Services handle use cases, the Model enforce rules, and handlers react to business events in a controlled way.
