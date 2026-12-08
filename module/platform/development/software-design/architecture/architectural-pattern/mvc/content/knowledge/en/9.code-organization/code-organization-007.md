# Reusing Components Without Creating Circular Dependencies

In the **MODEL_VIEW_CONTROLLER** module, an application is organized so that the Model manages state and business rules, the View presents information, and the Controller receives interactions and coordinates processing. When multiple features need to share a capability, we often extract that capability into a reusable component. However, if components call back and depend on one another, the source code easily forms a **circular dependency**.

Circular dependencies obscure responsibility boundaries, make testing difficult, and can prevent an application from starting when using dependency injection. Effective reuse requires identifying who owns a capability, which components need it, and which contract allows communication without forcing both sides to depend directly on each other.

## 1. What Is a Dependency Between Components?

One component depends on another when it needs to know about or use data types, interfaces, or behaviors provided by the other component. In Java, a class can depend on another class by:

- Declaring a field or constructor parameter typed as the other class.
- Calling a method or instantiating an object of the other class.
- Extending a class or implementing an interface defined by the other class.
- Using data types, annotations, or APIs exposed from another package/module.

For example, **OrderController** receives **OrderService** via its constructor:

~~~java
public final class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }
}
~~~

The Controller depends on the order processing service because it needs to call that capability. This is a clear dependency direction. Dependencies are not inherently bad; an application needs components that collaborate. Problems arise when dependency directions form a cycle or when one component knows too much about another's internals.

## 2. How Do Circular Dependencies Form?

A circular dependency occurs when following dependency links from one component leads back to the same component. For instance, A depends on B, B depends on C, and C depends back on A.

~~~mermaid
flowchart LR
    A[OrderService] --> B[NotificationService]
    B --> C[CustomerService]
    C --> A
~~~

A common scenario is two services directly calling each other:

~~~java
public final class OrderService {
    private final OrderRepository orders;
    private final NotificationService notifications;

    public OrderService(
            OrderRepository orders,
            NotificationService notifications) {
        this.orders = orders;
        this.notifications = notifications;
    }

    public void placeOrder(Order order) {
        // Save order
        orders.save(order);
        notifications.sendOrderPlaced(order.id());
    }

    public Order findById(OrderId id) {
        return orders.findById(id).orElseThrow();
    }
}

public final class NotificationService {
    private final OrderService orders;

    public NotificationService(OrderService orders) {
        this.orders = orders;
    }

    public void sendOrderPlaced(OrderId id) {
        Order order = orders.findById(id);
        // Send notification
    }
}
~~~

In this example, **OrderService** needs **NotificationService** to send notifications; **NotificationService** in turn needs **OrderService** to fetch the order. The two classes form a dependency cycle. With constructor injection, the container cannot instantiate either object first because each requires the other to already exist.

Not every back-and-forth call at runtime is a source-level circular dependency. A callback or execution flow can return to a previous component without creating a cycle in the static dependency graph. When analyzing architecture, examine type relationships, modules, and object creation configurations, and distinguish them from the call order within a request.

## 3. Why Do Circular Dependencies Cause Difficulties?

| Consequence | Manifestation in a Project |
| --- | --- |
| Unclear responsibilities | Unclear which component owns the rules and which is merely supporting |
| Hard to test independently | Testing A requires creating B, yet B requires A or many related components |
| Complex initialization | Dependency injection reports a circular reference or needs deferred resolution to work around the cycle |
| Hard to reuse | A component can only be used by dragging along its entire linked dependency cluster |
| Hard to change | A small change in A can pull along B and C |
| Weak module boundaries | Packages or modules cannot be compiled, deployed, or managed independently as intended |

Some frameworks offer deferred references or proxies so the application can still boot. That may help in certain situations, but it does not fix the underlying architectural cause. If two components genuinely need to know about each other, their responsibilities or contracts still need examination.

## 4. How Should Dependency Direction Be Organized?

A helpful approach is representing components as a directed graph. Every arrow A → B means A depends on B. For modules that need to be built and tested independently, we generally want a directed acyclic graph (DAG).

Example of a layered breakdown for an MVC web application:

~~~mermaid
flowchart TD
    W[Web: Controller and binding] --> A[Application: use cases]
    A --> D[Domain: Model and business rules]
    I[Infrastructure: database and external services] --> A
    C[Composition root: application config] --> W
    C --> A
    C --> I
~~~

The diagram illustrates a common organizational direction:

- **Web** receives HTTP requests, binds data, and chooses responses. It invokes use cases in the application layer.
- **Application** orchestrates user actions using required domain rules and types.
- **Domain** holds core business concepts and rules, without needing to know about Controllers or templates.
- **Infrastructure** provides concrete implementations for data access or external service ports declared at appropriate boundaries.
- **Composition root** is where concrete implementations are wired to the contracts components require.

The arrow from Infrastructure to Application in the diagram means infrastructure adapters implement or use contracts published by the application layer. When organizing modules using dependency inversion, business code does not need to import JPA implementations or email clients.

This is a reference structure, not a requirement that every MVC project must have exactly five modules. Small applications can use fewer packages; what matters is keeping dependency directions easy to explain and preventing the business layer from depending back on UI or infrastructure details.

## 5. Approach 1: Extract the Contract Needed by the Consumer

When a service needs to send notifications, it only needs to know the capability to send a notification—it does not need to know the concrete email class or have the notification service call back into `OrderService`.

We define a port describing the need:

~~~java
public interface OrderNotification {
    void sendOrderPlaced(OrderPlacedMessage message);
}

public record OrderPlacedMessage(
        OrderId orderId,
        String customerEmail,
        String customerName,
        String orderNumber
) {}
~~~

The use case depends on that contract:

~~~java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final OrderNotification notification;

    public PlaceOrderService(
            OrderRepository orders,
            OrderNotification notification) {
        this.orders = orders;
        this.notification = notification;
    }

    public OrderId execute(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);

        notification.sendOrderPlaced(
                new OrderPlacedMessage(
                        order.id(),
                        order.customerEmail(),
                        order.customerName(),
                        order.number()
                )
        );
        return order.id();
    }
}
~~~

A concrete implementation can use an email client:

~~~java
public final class EmailOrderNotification implements OrderNotification {
    private final EmailClient emailClient;

    public EmailOrderNotification(EmailClient emailClient) {
        this.emailClient = emailClient;
    }

    @Override
    public void sendOrderPlaced(OrderPlacedMessage message) {
        emailClient.send(
                message.customerEmail(),
                "Order " + message.orderNumber() + " has been created"
        );
    }
}
~~~

Now, **PlaceOrderService** depends on **OrderNotification**. **EmailOrderNotification** implements the contract and depends on **EmailClient**. The email-sending component does not need to call back to `PlaceOrderService` because the necessary data has been passed through **OrderPlacedMessage**.

The contract should be placed where the need is owned. If the order placement use case needs the ability to send notifications, application can define that port; the email adapter resides in infrastructure. Thus, source code dependencies flow from the adapter to the contract, while at runtime the use case invokes the injected adapter object.

## 6. Approach 2: Move Orchestration Responsibility Up to a Use Case

Sometimes cycles appear because two services are orchestrating each other. Check whether a higher-level action needs to coordinate both. If so, create a use case or orchestrator that owns the sequence of work.

For example, **OrderService** both creates orders and calls **CustomerService** to send emails; **CustomerService** calls **OrderService** to fetch order details. This can be separated into:

- **PlaceOrderUseCase:** orchestrates creating the order and requesting notification sending.
- **OrderRepository:** provides the ability to save or query orders.
- **NotificationPort:** provides the ability to send notifications.
- **EmailNotificationAdapter:** implements `NotificationPort` using an email client.

The use case receives the required data from order creation and sends it through the port. The notification service does not need to query back into the order service.

Do not create a generic **Manager** or **Coordinator** just to forward calls between classes. The orchestrator's name and responsibility should represent a concrete use case, such as **PlaceOrderService** or **CancelBookingUseCase**.

## 7. Approach 3: Use Events When Features Need to Know Something Happened

If one action can trigger multiple independent features, business events or application events can reduce direct dependencies. For example, when an order is created, interested parties may update analytics, send an email, or push a notification.

~~~mermaid
flowchart TD
    A[PlaceOrderUseCase] --> B[Publish OrderPlaced]
    B --> C[Email listener]
    B --> D[Analytics listener]
    B --> E[Customer notification listener]
~~~

The **OrderPlaced** event states something that has already happened. Listeners subscribe to the event and carry out their own work. The use case publishing the event does not need to know every concrete listener.

~~~java
public record OrderPlaced(
        OrderId orderId,
        String orderNumber,
        String customerEmail
) {}

public final class OrderEventHandler {
    private final EmailClient emailClient;

    public OrderEventHandler(EmailClient emailClient) {
        this.emailClient = emailClient;
    }

    public void on(OrderPlaced event) {
        emailClient.send(
                event.customerEmail(),
                "Order " + event.orderNumber() + " has been created"
        );
    }
}
~~~

The example only illustrates event structure; a framework can use an event publisher and listeners to connect them. For synchronous in-process events, listeners may run directly inside the request thread. For asynchronous events or message brokers, reliability, retries, ordering, duplicate handling, and data consistency must be clearly defined. Do not use events merely to replace every direct method call.

Events also do not automatically eliminate every cycle. If a listener calls back into the use case that published the event and re-publishes the same event, the system can create a runtime processing loop. Event contracts and listener responsibilities must still be cleanly designed.

## 8. Approach 4: Extract Shared Code into a Module with Clear Responsibilities

When multiple features need the same small type or rule, it can be moved into a shared module. However, a **common** or **shared** package should not become a catch-all bin.

A well-suited shared module typically has these traits:

- Contains concepts or utilities genuinely used by multiple components.
- Has a small, stable API and does not depend back on feature modules.
- Does not contain rules belonging exclusively to one specific feature.
- Has clear enough ownership and purpose to govern changes.

For example, a **Money** type can be a domain concept shared by orders, payments, and refunds. But a function **calculateOrderDiscountForCampaignX** belongs solely to a specific promotion rule; putting it in **common** makes the shared module depend on a single feature.

If a `shared` module imports classes from `Order`, `Customer`, and `Payment` while all three modules also import `shared`, `shared` is no longer a stable foundation layer. Look for the genuinely shared concept, or place the contract in the module owning the need instead of dumping everything into a convenient package.

## 9. Reuse in MVC Applications

In MVC, one feature's Controller should not directly call another feature's Controller to reuse business logic. A Controller is an HTTP protocol adapter; calling another Controller easily drags along unnecessary request contexts, response types, and web rules.

For example, an order detail page needs customer information. A maintainable organization is:

- **OrderController** calls **OrderDetailQuery** to retrieve data for the page.
- **OrderDetailQuery** invokes appropriate query contracts and builds **OrderDetailViewModel**.
- **CustomerQuery** or a query port provides the customer information the use case is allowed to view.
- The View only receives the prepared view model.

There is no need to call **CustomerController** from **OrderController**. If multiple screens need the same customer querying capability, reuse the appropriate query service or application contract.

Similarly, Controllers can share validation or mappers if those components have stable responsibilities. However, business validation must be enforced in use cases or the Model so that other call paths such as APIs and background jobs also adhere to the rules.

## 10. Does Dependency Injection Solve Circular Dependencies?

Dependency injection lets a component receive dependencies from outside, usually via constructors. It clarifies what a class needs and allows swapping implementations in tests. However, DI does not break cycles by itself.

If A needs B in its constructor and B also needs A in its constructor, the container still faces an object creation cycle. Some frameworks support proxies, lazy providers, or deferred references, yet that is only an initialization workaround; it does not prove responsibility boundaries are sound.

Constructor injection often surfaces the problem early:

~~~java
public final class AService {
    public AService(BService b) {}
}

public final class BService {
    public BService(AService a) {}
}
~~~

Both constructors immediately reveal a direct cycle in their declarations. When encountering this case, review contracts, responsibilities, and dependency directions before using lazy injection to bypass startup errors.

## 11. How to Detect and Prevent Circular Dependencies

Multiple inspection techniques can be combined:

- **Read constructors and imports:** look for pairs of classes or packages referencing each other back and forth.
- **Draw a dependency graph:** represent each module as a node and each dependency relation as an arrow; look for cycles.
- **Use architecture testing tools:** ArchUnit can check package rules, such as preventing `application` from depending on `web`.
- **Check build modules:** for projects split into Gradle or Maven modules, verify the dependency graph has no cycles preventing modules from building independently.
- **Check application startup:** the DI container may report a circular reference error when instantiating beans.

Example of an illustrative ArchUnit rule:

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {
    @ArchTest
    static final ArchRule domainDoesNotDependOnWeb =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..web..");
}
~~~

The rule above prevents the `domain` package from depending on `web`. Projects should adapt package patterns to match their actual structure and can add other rules such as `web` only depending on `application`, and `infrastructure` not being imported directly by `application`.

## 12. Process for Resolving a Detected Cycle

When discovering A → B → C → A, do not rush to move classes around based on package names. Trace why each edge exists:

1. Identify which capability is being reused and who truly owns that rule.
2. Identify the minimum data or capability the caller needs.
3. Extract a contract at the appropriate boundary so the consumer depends on the contract.
4. Move the concrete implementation to the appropriate module and let the composition root wire the components.
5. If features only need to know something occurred, consider events with clear semantics.
6. If a business sequence coordinates multiple components, place that sequence in a specifically named use case.
7. Recheck the dependency graph and run relevant tests.

Not every cycle has the same fix. If two classes genuinely belong to the same concept and always change together, they may have been split too finely; merging them into a single component with a clear responsibility can be more sensible. If a cycle occurs between independent modules, extract contracts or reassign ownership to preserve boundaries.

## Conclusion

Effective component reuse requires explicit contracts and intentional dependency directions. In MVC, Controllers should invoke use cases or shared services rather than calling other Controllers; the business layer should depend on needed capabilities through contracts; infrastructure provides concrete implementations at the boundaries. When the dependency graph is acyclic, components are easier to test, replace, and evolve independently.
