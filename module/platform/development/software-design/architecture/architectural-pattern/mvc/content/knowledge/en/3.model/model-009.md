# Notifying Interested Components of Model Changes

In the Model–View–Controller (MVC) architecture, the Model manages the application's state and business rules. When that state changes, components depending on it may need to be notified so they can update their presentation, refresh derived data, or execute related work. A common mechanism for organizing this relationship is the Observer pattern: interested components subscribe to notifications, and the Model emits a notification after a valid change occurs.

Change notifications allow components to coordinate without continuously polling the Model to see whether data has changed. However, notifications require clear boundaries: who can subscribe, what information is sent, whether notifications are dispatched synchronously or asynchronously, and what happens when a subscriber fails. In web applications, notifications between in-process objects must also be distinguished from updates pushed to browsers over the network.

## 1. Why Notify When the Model Changes?

A single Model can be used by multiple components. For example, a shopping cart Model might be observed by:

- The cart View to update the item list and total price.
- The cart icon in the navigation bar to update the item count.
- A shipping fee calculator to recompute costs when the address or quantity changes.
- An audit/history component to record significant business events.

If these components had to poll the Model periodically, the application would incur repeated queries, latency, and hard-to-manage check logic. If the Controller had to call each View manually after every change, the Controller would know too much about every component interested in the Model. Adding a new View would force changes in orchestration code.

With an observer mechanism, interested components register with the Model or an event publisher. When a change occurs, the publisher notifies registered subscribers. Each subscriber independently decides how to react according to its responsibility.

## 2. Observer in the Model–View Relationship

Observer is a behavioral design pattern with two main roles:

- **Subject:** holds state or manages a list of observers; emits notifications when relevant changes happen.
- **Observer:** subscribes to notifications and implements update behavior when a notification arrives.

In classic MVC, the Model typically plays the Subject role, while one or more Views play the Observer role. The Controller receives user input and asks the Model to change. When the Model changes successfully, the Model notifies observing Views. Each View then reads the new state or uses data in the notification to update its presentation.

~~~mermaid
flowchart TD
    U[User] --> C[Controller]
    C -->|Request change| M[Model / Subject]
    M -->|Valid state change| N[Change notification]
    N --> V1[List View / Observer]
    N --> V2[Summary View / Observer]
    N --> V3[Other interested component]
    V1 -->|Read new state| M
    V2 -->|Read new state| M
~~~

This flow has several characteristics:

1. The Controller only needs to ask the Model to perform a business action; it does not need to list every observing View.
2. The Model emits a notification only after the change has been accepted under business rules.
3. Each Observer decides whether to re-read the Model, recompute derived data, or update the UI.
4. Observers can be added or removed during the application's lifecycle without modifying the Model's business logic.

Notification does not mean the View is allowed to mutate the Model's internal state directly. If the View triggers a new action, that action must still go through the Controller or appropriate use case.

## 3. Distinguishing Change Notifications from State Queries

Two approaches are commonly combined:

| Approach | Question Answered | Example |
|---|---|---|
| Query (pull) | What is the current state? | View calls `model.getTotal()` after receiving notification |
| Data-carrying notification (push) | What just changed? | Event contains old and new quantities |

With the pull model, the notification only indicates that a change happened. The Observer reads the new state from the Model. This avoids sending large payloads and fits when the View needs the latest overall state.

With the push model, the notification carries change details such as property name, old value, new value, or a business event. The Observer can update only the relevant part without re-querying the entire Model. However, notifications must carry enough data for recipients to process while avoiding exposing fields the recipient is not authorized to see.

For example, when a cart quantity changes, a small badge View only needs the new total item count. A detail View may re-read the entire cart to rebuild the item list. Choosing pull or push depends on query cost, payload size, and consistency requirements.

## 4. Simple Observer Implementation in Java

Java provides `PropertyChangeSupport` to help notify listeners when an object's properties change. The example below illustrates a product Model notifying listeners when its price changes.

### 4.1. Model Emitting Notifications

~~~java
import java.beans.PropertyChangeListener;
import java.beans.PropertyChangeSupport;
import java.math.BigDecimal;
import java.util.Objects;

public final class ProductModel {
    private final PropertyChangeSupport changes =
            new PropertyChangeSupport(this);

    private BigDecimal price;

    public ProductModel(BigDecimal initialPrice) {
        this.price = Objects.requireNonNull(initialPrice);
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void addPropertyChangeListener(
            String property,
            PropertyChangeListener listener
    ) {
        changes.addPropertyChangeListener(property, listener);
    }

    public void removePropertyChangeListener(
            String property,
            PropertyChangeListener listener
    ) {
        changes.removePropertyChangeListener(property, listener);
    }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "newPrice");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        BigDecimal oldPrice = this.price;
        if (oldPrice.compareTo(newPrice) == 0) {
            return;
        }

        this.price = newPrice;
        changes.firePropertyChange("price", oldPrice, newPrice);
    }
}
~~~

The `changePrice` method validates input, updates the price, and emits a `price` notification. If the new price equals the current price numerically, the Model skips redundant notifications. `firePropertyChange` delivers the event to listeners registered for that property as well as general listeners.

This example assumes Model mutations are serialized on a single execution thread. `PropertyChangeSupport` manages listener lists safely under concurrent registration and unregistration, yet that alone does not make all fields of `ProductModel` thread-safe when multiple threads read and write concurrently. Multithreaded applications must separately design state synchronization and event ordering.

### 4.2. View Subscribing and Unsubscribing

A View can subscribe to listen for the `price` property:

~~~java
import java.beans.PropertyChangeEvent;
import java.beans.PropertyChangeListener;
import java.math.BigDecimal;

public final class ProductPriceView
        implements PropertyChangeListener, AutoCloseable {

    private final ProductModel model;

    public ProductPriceView(ProductModel model) {
        this.model = model;
        model.addPropertyChangeListener("price", this);
        render(model.getPrice());
    }

    @Override
    public void propertyChange(PropertyChangeEvent event) {
        BigDecimal newPrice = (BigDecimal) event.getNewValue();
        render(newPrice);
    }

    private void render(BigDecimal price) {
        System.out.println("Current price: " + price);
    }

    @Override
    public void close() {
        model.removePropertyChangeListener("price", this);
    }
}
~~~

When the View is created, the listener is registered and the View renders the current state. When the Model emits a notification, `propertyChange` is called to update presentation. When the View is no longer needed, `close` unregisters the listener so the Model does not keep holding a reference to the View.

Usage example:

~~~java
import java.math.BigDecimal;

public class ObserverExample {
    public static void main(String[] args) {
        ProductModel product =
                new ProductModel(new BigDecimal("100000"));

        try (ProductPriceView view = new ProductPriceView(product)) {
            product.changePrice(new BigDecimal("120000"));
        }
    }
}
~~~

The output prints the initial price when the View initializes and the updated price after the Model emits its notification. When the `try` block finishes, the View automatically unsubscribes.

## 5. Processing Sequence and Notification Timing

A reliable notification must reflect a change that has already been accepted. The general sequence should be:

1. The Controller or use case receives the change request.
2. The business layer checks permissions, input data, and invariants.
3. The Model applies the valid change.
4. The system emits a notification describing the change.
5. Observers receive the notification and update their own work.

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as Controller
    participant M as Model
    participant O1 as Observing View 1
    participant O2 as Observing View 2
    User->>C: Request price change
    C->>M: changePrice(120000)
    M->>M: Validate and update state
    M-->>O1: Notify price changed
    M-->>O2: Notify price changed
    O1->>M: Read state for display
    O2->>M: Read state for display
    C-->>User: Return request result
~~~

In a simple example, the notification is emitted right after updating memory. In applications with transactional persistence, in-memory changes must be distinguished from changes committed to the database. If a listener sends an email, calls an external service, or updates another system before the transaction commits, side effects may occur even if the transaction subsequently rolls back.

For transaction-bound events, events can be published or handled after commit. In Spring, `TransactionalEventListener` with `TransactionPhase.AFTER_COMMIT` lets a listener run only after the transaction succeeds. When events must never be lost if the process crashes between commit and dispatch, consider a Transactional Outbox or an equivalent durable event storage mechanism.

## 6. Synchronous and Asynchronous Notifications

### 6.1. Synchronous

With synchronous notifications, the publisher invokes listeners directly on the current execution thread. When the publish method returns, all listeners have finished running (or an unhandled exception has propagated upward).

Advantages:

- Execution flow is easy to trace and test.
- Observers can update state within the same request.
- No queue or background orchestration infrastructure is required.

Limitations:

- A slow listener slows down the entire request.
- An error in one listener can impact the publisher if not isolated.
- Listeners calling back into the Model or triggering further changes can create hard-to-control nested call chains.

Synchronous notifications fit small, internal updates that must complete before returning a response to the user.

### 6.2. Asynchronous

With asynchronous notifications, the publisher sends the event to an executor, queue, or message broker; subscribers process it later on another thread or process.

Advantages:

- The publisher does not wait for all secondary tasks to finish.
- Independent consumers can be scaled separately.
- The system can buffer work during traffic spikes if infrastructure supports it.

Limitations:

- Users may not see updated data immediately.
- Duplicate events, out-of-order delivery, retries, and persistent failures must be handled.
- Debugging and tracing execution flows are more complex.

Do not choose asynchronous delivery merely to make the architecture look flexible. Use it when there are concrete needs for latency reduction, scalability, or process isolation. If a View needs fresh data to render immediately in the current request, the View should read the updated state directly; a background notification cannot guarantee timely updates for that response.

## 7. Observer in Spring and Web Applications

### 7.1. Spring Application Events

Spring provides `ApplicationEventPublisher` and listeners so components within the same `ApplicationContext` can exchange events without holding direct references to each other.

Define a strongly typed event:

~~~java
import java.math.BigDecimal;

public record ProductPriceChanged(
        long productId,
        BigDecimal oldPrice,
        BigDecimal newPrice
) {
}
~~~

The application service publishes the event after updating the Model:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductApplicationService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductApplicationService(
            ProductRepository repository,
            ApplicationEventPublisher events
    ) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changePrice(long productId, BigDecimal newPrice) {
        Product product = repository.findById(productId)
                .orElseThrow();

        BigDecimal oldPrice = product.getPrice();
        product.changePrice(newPrice);
        repository.save(product);

        events.publishEvent(new ProductPriceChanged(
                productId,
                oldPrice,
                product.getPrice()
        ));
    }
}
~~~

A listener can react after the transaction commits:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductPriceAuditListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProductPriceChanged event) {
        System.out.printf(
                "Product %d changed price from %s to %s%n",
                event.productId(),
                event.oldPrice(),
                event.newPrice()
        );
    }
}
~~~

This example illustrates event structure; `Product`, `ProductRepository`, and transaction configuration must be supplied by the application. By default, transactional listeners execute only when an active transaction is present. If asynchronous processing is needed, combine an executor configuration and `@Async`, alongside error handling, retries, and observability for background tasks.

Application events reduce direct coupling between components within the same application. They do not automatically become a durable message broker and do not guarantee delivery to external systems after a process terminates.

### 7.2. Views in Request–Response Web Applications

In a Spring MVC application using server-side templates, each HTTP request typically runs a single processing flow: the Controller calls a service, fetches fresh data, places it into Spring MVC's `Model`, and renders the View. Consequently, Views generally do not need to register long-lived listeners on the domain Model. The next request simply queries fresh state from the service.

Distinguish clearly:

- Business Model: holds the application domain's data and rules.
- `org.springframework.ui.Model`: attribute container passed by the Controller to the template for the current request.
- View: template or component presenting the output.

`org.springframework.ui.Model` is not an automatic change-observation mechanism. Calling `addAttribute` only prepares data for the current render; it does not cause an already-open browser tab to refresh automatically when server data changes.

### 7.3. Updating Open UIs with WebSockets or Server-Sent Events

If the product requirement is for multiple open browsers to receive near real-time updates, the server needs a communication channel to clients. Two common options:

- **Server-Sent Events (SSE):** the server pushes a one-way event stream to the browser over an HTTP connection; suitable when clients mainly receive updates.
- **WebSocket:** establishes a two-way connection between client and server; suitable when both sides exchange messages frequently.

A typical flow is: the Model or application service produces a business event; a dispatcher component identifies authorized recipients; the server sends notifications over SSE or WebSocket; the client updates the relevant UI portion or re-fetches fresh state.

~~~mermaid
flowchart LR
    U[User action] --> C[Controller / Use case]
    C --> M[Model and storage]
    M --> E[Business event]
    E --> B[Dispatcher component]
    B --> S[SSE or WebSocket]
    S --> V1[Browser A]
    S --> V2[Browser B]
~~~

The transport channel only notifies that a change occurred or carries data cleared for publication. The server must still authenticate users, check permissions per topic or resource, and avoid sending internal fields. When a client receives an event after falling out of sync, the safe fallback is usually to reload current state from the API.

## 8. Managing Subscription Lifecycles

A common Observer bug is registering a listener without unregistering it when the component's lifecycle ends. The Subject retains a reference to the listener; the listener therefore cannot be garbage-collected and can continue receiving notifications beyond its intended lifetime.

Clarify explicitly:

- When the Observer registers: at construction, when the screen mounts, or when starting to watch a resource.
- When the Observer unregisters: when closing the screen, cancelling the task, or ending the session.
- Who owns the subscription: the Observer itself, a coordinator object, or a closeable subscription handle.
- If registered multiple times, whether the system prevents duplicate listener invocations.

In Java, `AutoCloseable`—as shown in `ProductPriceView`—can tie unregistration to resource lifetime. In UI frameworks, use the lifecycle hooks or binding/unsubscribe mechanisms provided by the framework.

## 9. Issues That Require Control

| Issue | Risk | Mitigation |
|---|---|---|
| Listener never unregistered | Memory leaks, receiving events after disposal | Manage subscriptions by lifecycle and unsubscribe |
| Listener does too much work | Slow or blocked requests | Keep handlers short; offload suitable tasks to background |
| Listener throws an exception | Subsequent listeners skipped; publisher fails | Define error isolation policy, logging, and retries |
| Notification emitted before commit | Subscribers execute side effects for rolled-back data | Use after-commit events or Transactional Outbox |
| Duplicate event delivery | Repeated updates, emails, or charges | Design idempotent consumers and event IDs |
| Out-of-order events | Derived state regresses to stale data | Use versions, sequence numbers, or timestamp checks |
| Notification payload too large | Increased coupling and information leak risk | Send minimal payload; authorize before dispatching |
| Observer mutates Model inside callback | Nested mutation chains or infinite loops | Separate mutation commands from callbacks; bound reactive flows |
| Events broadcast too broadly | Unrelated components receive noisy notifications | Use specific event types and scoped subscriptions |

A failing listener should never silently swallow incidents. Depending on requirements, the application can log errors, continue invoking independent listeners, retry, or route messages to a dead-letter queue. Policy should match event criticality; updating a UI badge differs from recording a payment event.

## 10. Designing Meaningful Events

A good event describes something that already happened, typically named in the past tense, such as `ProductPriceChanged`, `OrderPlaced`, or `InventoryReserved`. An event should carry the object identifier, timestamp or version when needed, and minimal data helping subscribers act.

Distinguish events from commands:

- **Command:** asks a component to perform an action, e.g., `ChangeProductPrice`.
- **Event:** states that a fact has occurred, e.g., `ProductPriceChanged`.

A command can be rejected due to invalid data or lack of permission. An event should only be emitted after the conditions for that event have been satisfied. Event consumers should not treat an event as a license to arbitrarily mutate the originating Model back.

Avoid emitting a generic `ModelChanged` event for every mutation if subscribers need different behaviors. Overly generic events force Observers to inspect many fields and couple them to the Model's internal structure. Business-meaningful events clarify the contract between publishers and subscribers.

## 11. Testing Notification Mechanisms

Test scenarios can include:

1. **Valid change:** when price changes, the listener receives the expected event type and old/new values.
2. **No-op change:** assigning the same value emits no redundant notification if that is the chosen policy.
3. **Invalid data:** a negative price is rejected and no success change event is emitted.
4. **Subscribe and unsubscribe:** an unregistered listener no longer receives notifications on subsequent changes.
5. **Multiple Observers:** all active registered Observers receive notifications according to contract.
6. **Listener failure:** verify chosen error policy, such as subsequent independent listeners still running or events being retried.
7. **Transactions:** when a transaction rolls back, `AFTER_COMMIT` listeners do not execute side effects.
8. **Network notifications:** test event authorization, reconnection handling, and state reload when clients fall out of sync.

Test both business outcomes and side effects. A test verifying only that a listener method was invoked does not prove that the View renders the right state or that the system avoids leaking data to unauthorized users.

## 12. Mechanism Selection Checklist

Before implementing Model change notifications, answer:

- Which components genuinely need to know about the change?
- Do they need the latest state or exact details of what just happened?
- Are notifications strictly in-process, or must they reach browsers or other services?
- Does the user need to see the result immediately in the current request?
- Do listeners run synchronously or asynchronously, and who handles listener failures?
- Must events wait for transaction commit or be persisted durably?
- Who manages subscription registration and cleanup across lifecycles?
- Is the payload minimal and safe for recipient permissions?
- Has the system been tested for duplicates, out-of-order delivery, and disconnections?

Observer enables the Model to notify interested components of changes without forcing the Model to know how each component reacts. In MVC, this supports multiple Views reflecting consistent business state. When moving to web applications and distributed systems, pair it with appropriate event, transaction, and transport mechanisms to ensure notifications arrive at the right time, to the right recipients, and operate reliably.
