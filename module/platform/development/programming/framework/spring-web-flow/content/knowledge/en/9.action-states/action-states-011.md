# Separating Navigation Logic from Business Rules in Services

In a multi-step web journey, the flow must decide which screen the user goes to after each event. At the same time, the application must enforce business rules such as whether an order is valid, whether products are in stock, or whether the user is authorized to perform the operation. These two kinds of decisions are related, yet belong to two distinct responsibilities.

In Spring Web Flow, `action-state` is where an action is coordinated within the flow and the next transition is selected based on the returned event. Application services are responsible for enforcing business rules, accessing data, and managing transactions. When these two parts are properly separated, the flow describes the interaction journey; the service safeguards business correctness whether the operation is invoked from a flow, a REST API, a batch job, or another component.

## 1. Boundaries of responsibility

An ordering process can be divided into three layers of responsibility:

| Component | Responsibility | Example |
|---|---|---|
| Spring MVC / view | Receive requests, render forms, and submit user events | User clicks the Confirm button |
| Flow and `action-state` | Coordinate step ordering, invoke required actions, and pick the next state | After submitting the order, move to confirmation or edit details screen |
| Business service | Check invariants, authorization, inventory, pricing, save data, and manage transactions | Verify the order is still valid and create the order |

The flow knows which steps the interactive journey requires. The service knows which conditions make a business operation valid. For example, the flow can decide that an `accepted` outcome leads to `confirmation` while `rejected` returns the user to `review`. However, the rule for whether an item has sufficient stock belongs in the service or domain model, because that is a business rule potentially shared across many entry points.

Do not cram all logic into controllers or navigation expressions. Controllers and adapters connect HTTP to the flow; the flow orchestrates states; services execute business logic. This boundary allows changing the UI or journey without rewriting core rules.

## 2. What is `action-state` for?

`action-state` is a state that does not display a view. When the flow enters this state, Spring Web Flow executes one or more actions. Action outcomes are represented as events; the state's transitions choose the direction based on those events.

For example, a checkout flow might follow this journey:

```mermaid
stateDiagram-v2
    [*] --> review: User reviews order
    review --> submitCheckout: Event confirm
    submitCheckout --> confirmation: accepted
    submitCheckout --> review: rejected
    submitCheckout --> error: Unhandled technical failure
    confirmation --> [*]
```

`action-state` fits coordination tasks such as invoking a service, preparing data for the next state, recording results into flow scope, or forwarding by event. It is not the place to implement pricing calculations, inventory checks, authorization checks, or order-validity rules.

A single state can execute multiple actions in order. Even so, keep each action focused and purposeful. If a state begins accumulating nested business conditions, multiple data queries, and complex update steps, that is a sign to move the processing into a service.

## 3. Let the service decide business validity; let the flow decide transitions

Suppose the user confirms an order. A sound workflow is:

1. The view sends the `confirm` event when the user clicks confirm.
2. The flow transitions from `review` to `submitCheckout`.
3. The action in that state retrieves the required command from flow scope and calls `CheckoutService`.
4. The service verifies permissions, pricing, inventory, and invariants, then persists the order inside a transaction.
5. The service returns a meaningful business result—such as accepted or rejected because data is no longer valid.
6. The action translates the result into a flow event. The flow uses that event to pick the next state.

This way, the service does not need to know view names like `confirmation` or `review`. Nor does it need to depend on `RequestContext`, `FlowExecution`, or Spring Web Flow navigation APIs. Conversely, the flow does not compute or duplicate business rules itself.

## 4. Implementation example

### 4.1. Service containing business rules

The service accepts a command expressing the user's intent. It loads fresh data from trusted sources and re-validates conditions at execution time.

```java
public interface CheckoutService {
    CheckoutResult submit(CheckoutCommand command);
}
```

A service implementation might perform the business steps like this:

```java
public class DefaultCheckoutService implements CheckoutService {
    private final CartRepository cartRepository;
    private final InventoryService inventoryService;
    private final OrderRepository orderRepository;

    public DefaultCheckoutService(
            CartRepository cartRepository,
            InventoryService inventoryService,
            OrderRepository orderRepository) {
        this.cartRepository = cartRepository;
        this.inventoryService = inventoryService;
        this.orderRepository = orderRepository;
    }

    @Transactional
    @Override
    public CheckoutResult submit(CheckoutCommand command) {
        Cart cart = cartRepository.findById(command.getCartId());
        if (cart == null || cart.isEmpty()) {
            return CheckoutResult.rejected("CART_NOT_AVAILABLE");
        }

        if (!inventoryService.hasStock(cart)) {
            return CheckoutResult.rejected("OUT_OF_STOCK");
        }

        Order order = Order.from(cart, command.getShippingAddressId());
        orderRepository.save(order);
        return CheckoutResult.accepted(order.getOrderNumber());
    }
}
```

This is a concise example of layering; repositories, types, and methods must be defined for your application. The key point is that the service reads the cart and inventory itself to verify current state. It does not trust that data in the form or flow scope remained valid across multiple requests.

`@Transactional` sets the transaction boundary at the service because that is where business data mutations are coordinated. In a real application, explicitly handle expected rejections, inventory concurrency conflicts, data-access failures, and rollback policies.

### 4.2. Action translating service results into events

The action acts as an adapter between flow context and business APIs. It retrieves the command from flow scope, calls the service, stores the result so the next view can display it, and returns an event to the flow.

```java
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class SubmitCheckoutAction implements Action {
    private final CheckoutService checkoutService;

    public SubmitCheckoutAction(CheckoutService checkoutService) {
        this.checkoutService = checkoutService;
    }

    @Override
    public Event execute(RequestContext context) {
        CheckoutCommand command = (CheckoutCommand)
                context.getFlowScope().get("checkoutCommand");

        CheckoutResult result = checkoutService.submit(command);
        context.getFlowScope().put("checkoutResult", result);

        return new Event(this,
                result.isAccepted() ? "accepted" : "rejected");
    }
}
```

The action knows about `RequestContext` because it integrates with the flow. The service only accepts `CheckoutCommand` and returns `CheckoutResult`, so it can be tested or reused independently of Spring Web Flow. In production code, verify that the command exists and is structurally valid before invoking the service; security and business rule checks must still be re-executed by the service.

The `rejected` outcome here represents an expected business result, such as an invalid cart. Technical failures like an unreachable database should follow the application's error policy, typically via flow or web-layer exception handling. Do not catch every exception and convert it to `rejected`, or users and operators cannot tell invalid data apart from infrastructure outages.

### 4.3. Declaring the action and transitions in the flow

Register the action as a Spring bean and inject the service via constructor:

```xml
<bean id="submitCheckoutAction"
      class="com.example.checkout.SubmitCheckoutAction">
    <constructor-arg ref="checkoutService" />
</bean>
```

The flow invokes the action inside an `action-state` and maps events to the next state:

```xml
<view-state id="review" model="checkoutCommand">
    <transition on="confirm" to="submitCheckout" />
</view-state>

<action-state id="submitCheckout">
    <evaluate expression="submitCheckoutAction.execute(flowRequestContext)" />
    <transition on="accepted" to="confirmation" />
    <transition on="rejected" to="review" />
</action-state>

<view-state id="confirmation">
    <on-entry>
        <evaluate expression="flowScope.checkoutResult.orderNumber"
                  result="viewScope.orderNumber" />
    </on-entry>
</view-state>
```

The XML illustrates how the pieces connect: the `confirm` event triggers the `action-state`; the action returns `accepted` or `rejected`; the flow picks the matching transition. Adjust package names, beans, models, and target states to match your application's flow. If business error messages must be displayed, store an error code or appropriate result info in flow scope and let the view render a user-friendly message.

In a larger flow, the `review` state might include transitions back to entering an address or editing the cart. Those choices are navigation. The service remains the authority deciding whether a given order can be accepted.

## 5. What belongs in actions vs. what does not

Actions should perform work tied to the flow lifecycle:

- Read input data from flow scope or request context.
- Call a service method whose name expresses business intent.
- Place results needed by the next state into the appropriate scope.
- Translate results into events meaningful to the flow.
- Coordinate interactive steps, such as calling a service and transitioning to a results state.

The following belong in services or the domain model:

- Checking business permissions and object invariants.
- Calculating prices, fees, taxes, limits, or discount policies.
- Checking inventory, account status, or reservation eligibility.
- Persisting data and managing transactions.
- Ensuring operations are safe under resubmitted or concurrent requests.

Avoid long EL expressions containing business logic—such as comparing totals, checking roles, or querying repositories directly inside flow XML. Such expressions are hard to test, invite duplication, and couple flow definitions tightly to internal data structures.

## 6. Choosing events and handling outcomes

Events are the contract between actions and flows. Name them after orchestration-level outcomes without exposing database details or internal algorithms in event names.

| Result from action/service | Meaning | Flow handling approach |
|---|---|---|
| `accepted` | Operation accepted | Transition to confirmation state |
| `rejected` | Request fails expected business criteria | Return to review state and show appropriate reason |
| `requiresCorrection` | User needs to add or fix data | Transition to an input view state |
| Technical exception | Cannot complete due to failure outside expected business outcomes | Route through exception handler or appropriate error page |

There is no need to create separate events for every internal error code. A service can return a result object carrying a stable error code, while the action maps outcome groups to events the flow understands. Views can use the error code to show localized messages without knowing exception or repository structures.

If there is only one success outcome and no branching, an `action-state` can execute the action and use a default transition to the next state. When there are multiple outcomes, declare explicit transitions and make sure every expected event is handled. Unexpected conditions should be logged and processed at the proper exception layer.

## 7. Validation, security, and scoped data

Form validation and business validation serve different purposes. Form validation gives users early feedback on formatting or required fields, such as malformed emails or blank addresses. Service validation checks business conditions at execution time, such as whether an address belongs to the current user or whether a product is still purchasable.

A valid form does not mean the business operation is authorized. Users can tamper with requests, open multiple tabs, or leave a page open until data goes stale. Therefore, services must verify permissions and load authoritative data on every critical operation. Never treat execution keys, flow scope, or hidden form fields as proof of authorization.

Flow scope fits commands or data spanning multiple states. View scope fits data tied to a single view state. Store only data essential to the journey; prefer IDs and small drafts. Never retain database connections, request/response objects, transactions, or short-lived resources in flow scopes.

After an action calls a service, store only the minimum result needed by the next view. If business data can change, the view should reload current data via the service when necessary. Never treat a copy in flow scope as the source of truth for critical decisions.

## 8. Transactions, request retries, and errors

An `action-state` may be re-invoked when users resubmit requests, open multiple tabs, or experience network errors. Accordingly, order creation, reservations, or payments must be designed to handle retries safely. Services can use unique request IDs, database unique constraints, or proper idempotency mechanisms to avoid duplicate side effects.

Transactions should wrap business data mutations inside the service. Never hold a database transaction open across multiple screens of a flow, because users may spend minutes between steps. Each request should perform a short unit of work; the flow stores only navigation state and data needed to continue.

Distinguish expected business errors from technical failures:

- Out-of-stock items or expired carts are rejection outcomes presentable to the user.
- Lost database connections or programming bugs are exceptions to be logged and handled by error policies.
- Authentication or authorization failures must follow security policies rather than merely routing to another view.

If a service commits a transaction and rendering the view subsequently fails, recovering the flow does not automatically roll back the database commit. When the user retries, the service must recognize the request was already processed to avoid creating a second order.

## 9. Testing layer by layer

Separating responsibilities lets tests focus on each layer's contract.

**Service tests:** test business rules independently of Spring Web Flow. For example, empty carts must be rejected; out-of-stock items cannot create orders; valid orders are saved once; write failures obey transaction rollback policies.

**Action tests:** mock `RequestContext` and services to verify the action reads the right command, invokes the right service, stores the result in scope, and returns the expected event. Test accepted, rejected, and exception paths.

**Flow tests:** use Spring Web Flow integration tests to start the flow, fire the `confirm` event, and verify the final state. Test `accepted`, `rejected`, and error-handling paths while verifying required data is present in the corresponding view states.

**Business integration tests:** verify transactions, access control, duplicate requests, and concurrent requests. These properties cannot be proven by flow transition tests alone.

Scenarios worth including in your test suite:

1. User submits a valid form and service accepts the order; flow transitions to `confirmation`.
2. Service rejects due to insufficient stock; flow returns to `review` and displays an appropriate reason.
3. User tampers with an ID in the request; service still enforces ownership checks.
4. User submits the confirm event twice; business logic creates only one order.
5. Service throws an infrastructure error; flow goes through configured exception handling and logs the error.
6. Two independent executions do not share `flowScope` data.

## 10. Design smells worth reviewing

- Flow XML contains complex calculation expressions, value comparisons, or data queries. Move those rules into services/domain models.
- Actions directly update multiple repositories or manage transactions. Consolidate the business operation into a single service method with clear transaction boundaries.
- Services accept `RequestContext` or return view names. Replace with framework-agnostic commands and results.
- Controllers decide state transitions or orchestrate multiple services for the journey. Let the flow handle orchestration.
- Actions swallow all exceptions and return a generic event. Separate expected business outcomes from technical failures.
- Flow scope holds whole entities or large object graphs. Store minimal data and reload via services when needed.

When a change only affects screen ordering, usually only the flow needs updating. When a rule like ordering eligibility changes, the service and business tests are what need updating. If both change, keep the contract between service results and flow events stable and explicit.

## 11. Guiding principles

1. Use `action-state` to coordinate an action and choose transitions by event.
2. Invoke services with business-meaningful commands; never pass `RequestContext` into services.
3. Let services validate data, permissions, invariants, and manage transactions.
4. Let actions translate service results into events suited to the flow journey.
5. Keep flow XML concise and readable; avoid embedding business rules in EL expressions.
6. Distinguish expected business outcomes from technical exceptions.
7. Test services, actions, and flows at separate layers, then integration-test retries and concurrent access.

`action-state` and services complement each other: `action-state` knows which step comes next in the web journey, while the service knows which operations are valid and how to execute them safely. Maintaining this boundary makes flows easy to adapt for user experience while keeping business rules consistent across the entire Spring Web Flow application.
