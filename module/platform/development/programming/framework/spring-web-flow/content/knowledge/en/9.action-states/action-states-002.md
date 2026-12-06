# Calling Spring Beans with `<evaluate>` in `action-state`

## Learning Objectives

In **Spring Web Flow**, a `view-state` displays a UI and waits for user interaction, whereas an `action-state` executes automated logic and determines the next state based on the execution result. A common way to bring Java business logic into a flow is to use the **`<evaluate>`** element to invoke methods on a Spring bean.

After this lesson, you will be able to:

- Explain the relationship between `action-state`, `<evaluate>`, Spring beans, and transitions.
- Write expressions that invoke Java methods, pass parameters from the flow, and capture return values.
- Distinguish between **`result` for storing data** and **outcome events for navigation**.
- Predict the corresponding events for `String`, `boolean`, `enum`, and `void` return types.
- Design actions that handle business errors cleanly and avoid executing duplicate side effects.
- Verify an action-state using both success and failure test cases.

## 1. Why call a Spring bean inside a flow?

Suppose an application has an ordering journey:

```text
Enter shipping information
       ↓ User clicks "Continue"
Check shipping availability
       ├── Valid → Review order
       └── Invalid → Return to form
       ↓ User clicks "Confirm"
Create order
       ├── Success → Completion screen
       └── Out of stock → Notification screen
```

The **check** and **create order** steps are server-side logic, typically belonging to business services already present in the Spring ApplicationContext. They do not need their own screen to wait for the user. `action-state` lets you describe these steps directly in the navigation flow; `<evaluate>` connects the flow to the business bean.

Example:

```xml
<action-state id="checkAvailability">
    <evaluate expression="inventoryService.isAvailable(orderDraft)" />
    <transition on="yes" to="reviewOrder" />
    <transition on="no" to="editOrder" />
</action-state>
```

When the flow **enters** `checkAvailability`, the framework:

1. Evaluates the expression `inventoryService.isAvailable(orderDraft)`.
2. Invokes the method on the bean managed in the Spring context.
3. Converts the return value into an **outcome event**.
4. Matches the event against the `on="yes"` and `on="no"` transitions.
5. Transitions to the corresponding state.

If the method returns `true`, the action produces the `yes` event; if it returns `false`, it produces `no`. The framework does not pause at an `action-state` to wait for another HTTP request as it does at a `view-state`.

```mermaid
flowchart TD
    A["Flow enters action-state"] --> B["evaluate: invoke Spring bean"]
    B --> C["Receive return value"]
    C --> D["Convert value to outcome event"]
    D --> E{"Does event match transition?"}
    E -->|yes| F["Go to target state"]
    E -->|no| G["Check next action or handle configuration error"]
```

**Distinction:** `evaluate` can be placed at many points in a flow; `action-state` is one place that uses it to **compute an outcome and navigate**. Having `<evaluate>` does not always mean you must declare an `<action-state>`.

## 2. Syntax for invoking a Spring bean method

### 2.1. Minimal example

```xml
<action-state id="validateBasket">
    <evaluate expression="basketService.validate(basket)" />
    <transition on="success" to="reviewBasket" />
    <transition on="invalid" to="editBasket" />
</action-state>
```

`expression="basketService.validate(basket)"` is an **expression** evaluated by Spring Web Flow's Expression Language (EL) engine:

| Component | Meaning |
| --- | --- |
| `basketService` | Bean name resolvable from the Spring ApplicationContext. |
| `validate(...)` | Method invoked on the bean. |
| `basket` | Variable/object placed in the flow context, such as in `flowScope`. |
| `<evaluate>` | Action that evaluates the expression and produces a result. |
| `<transition on="...">` | Rule selecting the next state from the outcome event. |

**Bean name differs from class name.** A `BasketService` class may be registered under the name `basketService`, and which bean names are usable in expressions depends on how the application creates and registers beans.

Java example:

```java
import org.springframework.stereotype.Service;

@Service("basketService")
public class BasketService {

    public String validate(Basket basket) {
        if (basket == null || basket.getLines().isEmpty()) {
            return "invalid";
        }

        return "success";
    }
}
```

In this example, `Basket` is an application-defined business model; it must provide the methods called in the snippet. Component scanning (or equivalent bean configuration) must actually register `BasketService` in an ApplicationContext accessible to Web Flow.

In XML, the name `basket` can be resolved from a flow variable; if this variable does not yet exist, the expression will not automatically create a valid object. For example, initialize it when the flow starts:

```xml
<on-start>
    <evaluate expression="basketService.newBasket()"
              result="flowScope.basket" />
</on-start>
```

The snippet above is valid only when the bean actually has a `newBasket()` method returning a `Basket`.

### 2.2. Passing multiple arguments

A bean is not limited to zero-argument methods:

```xml
<evaluate expression="shippingService.quote(
        orderDraft,
        destinationCode,
        currentUser.name)" />
```

Names like `orderDraft` and `destinationCode` must have values in the flow context (for example, input/flow scope). `currentUser` is a special context variable only usable if the security environment and flow context support it.

A usually better approach as business logic grows complex is to group related inputs into a clear model rather than passing too many disparate arguments in XML.

### 2.3. Calling a Spring bean or calling an object in the flow?

`<evaluate>` does not only invoke beans:

```xml
<evaluate expression="orderDraft.recalculateTotal()" />
```

Here, `orderDraft` is an object in the flow, potentially held in `flowScope`. Distinguish:

- `shippingService` is a **Spring bean**: shared according to Spring's scope/lifecycle, and can have other services injected into it.
- `orderDraft` is **flow data**: data belonging to a specific flow execution.

For singleton Spring beans, do not store per-user data in mutable fields of the singleton:

```java
// Example of flawed design for a Spring singleton:
@Service("shippingService")
public class ShippingService {
    private OrderDraft currentDraft; // Risk of sharing across users
}
```

Pass `OrderDraft` via method parameters or use an appropriate flow scope. Beans execute logic; the flow holds each conversation's data.

## 3. When is `<evaluate>` invoked?

An `action-state` runs its actions as soon as it is entered. If an action returns an event matching a transition, the framework performs the navigation automatically; the user does not send another event to trigger the method.

```mermaid
stateDiagram-v2
    [*] --> enterAddress
    enterAddress --> checkAddress: next
    checkAddress --> reviewOrder: yes
    checkAddress --> enterAddress: no
    reviewOrder --> submitOrder: confirm
    submitOrder --> completed: success
    submitOrder --> reviewOrder: outOfStock
    completed --> [*]
```

In the diagram:

- `enterAddress` and `reviewOrder` are `view-state`s, waiting for events from the UI.
- `checkAddress` and `submitOrder` are `action-state`s, actively invoking methods on Spring beans.
- The `next` or `confirm` event from the user **moves the flow into the action-state**.
- The `yes`, `no`, `success`, or `outOfStock` events are produced by the **action's outcome**, which then picks the next state.

This keeps UI logic in views, business logic in services, and state-transition logic in the flow XML.

## 4. How are return values converted into events?

After `<evaluate>` invokes a method, the `action-state` needs to know which transition to take. Spring Web Flow converts the evaluation result into an `Event` according to these standard rules:

| Java return value type | Event ID used to select transition | Example |
| --- | --- | --- |
| `String` | The string content itself | `"approved"` → `on="approved"` |
| `Boolean`/`boolean` | `yes` if `true`, `no` if `false` | `false` → `on="no"` |
| `Enum` | The enum constant name | `APPROVED` → `on="APPROVED"` |
| All other types, including `void` results under standard mapping | `success` | `void save(...)` → `on="success"` |

This convention comes from **Action Outcome Event Mappings** in the Spring Web Flow documentation. It allows writing actions as plain POJOs and selecting transitions directly from their return values.

### 4.1. `String`: returning business-meaningful outcomes

```java
public String approve(OrderDraft order) {
    if (order.isMissingInformation()) {
        return "incomplete";
    }
    return "approved";
}
```

```xml
<action-state id="approveOrder">
    <evaluate expression="orderService.approve(orderDraft)" />
    <transition on="approved" to="reviewOrder" />
    <transition on="incomplete" to="editOrder" />
</action-state>
```

**Watch spelling and case**: `approved`, `approve`, and `APPROVED` are not the same event ID.

### 4.2. `boolean`: transitions use `yes`/`no`

```java
public boolean isAvailable(OrderDraft order) {
    return inventoryGateway.hasSufficientStock(order);
}
```

```xml
<action-state id="checkStock">
    <evaluate expression="inventoryService.isAvailable(orderDraft)" />
    <transition on="yes" to="reviewOrder" />
    <transition on="no" to="stockWarning" />
</action-state>
```

A common mistake is writing `on="true"` and `on="false"` when the action returns `boolean`. Under the default mapping rules, a `boolean` result is converted to `yes`/`no`.

### 4.3. `enum`: consistent with enum constant names

```java
public enum StockStatus {
    AVAILABLE,
    OUT_OF_STOCK
}

public StockStatus check(OrderDraft order) {
    return hasStock(order)
            ? StockStatus.AVAILABLE
            : StockStatus.OUT_OF_STOCK;
}
```

```xml
<action-state id="checkStock">
    <evaluate expression="inventoryService.check(orderDraft)" />
    <transition on="AVAILABLE" to="reviewOrder" />
    <transition on="OUT_OF_STOCK" to="stockWarning" />
</action-state>
```

In large projects, enums reduce typos in business outcomes on the Java side. However, renaming an enum constant requires updating the corresponding `transition on="..."` attributes in XML.

### 4.4. `void`: commonly used for actions with a single success path

```java
public void recordAudit(OrderDraft order) {
    auditRepository.save(AuditRecord.from(order));
}
```

```xml
<action-state id="recordAudit">
    <evaluate expression="auditService.recordAudit(orderDraft)" />
    <transition on="success" to="nextStep" />
</action-state>
```

A normal method execution is treated as a `success` outcome. **If the bean throws an exception, an `error` event is not automatically produced.** Creating an `error` branch requires an action that intentionally returns an error outcome or an appropriate exception-handling mechanism.

## 5. `result` differs from an outcome event

This is the most easily confused aspect when reading `<evaluate>`.

### 5.1. `result="flowScope..."` stores data

For example, a service returning a list of shipping methods:

```xml
<on-start>
    <evaluate expression="shippingService.listShippingMethods()"
              result="flowScope.shippingMethods" />
</on-start>
```

The return value of `listShippingMethods()` is assigned to `flowScope.shippingMethods` so subsequent states can use it. `result` is the **target expression receiving the data**, not a transition name.

Similarly, inside an action-state:

```xml
<action-state id="calculateQuote">
    <evaluate expression="shippingService.quote(orderDraft)"
              result="flowScope.shippingQuote" />
    <transition on="success" to="reviewQuote" />
</action-state>
```

Suppose `quote(...)` returns a standard `ShippingQuote` object:

1. `ShippingQuote` is written to `flowScope.shippingQuote`.
2. The return type is not `String`, `boolean`, or `enum`, so the standard outcome is `success`.
3. The framework selects the `on="success"` transition to `reviewQuote`.

`flowScope.shippingQuote` **is not an event name**. If the method returns `"approved"` (a String) and you also assign it to `result`, the event is still derived from the evaluation return value via the action's mapping mechanism, not from the scope field name.

### 5.2. When to use `result-type`?

Spring Web Flow supports `result-type` if you need to convert the data type before storing the result:

```xml
<on-render>
    <evaluate expression="searchService.findOrders(searchCriteria)"
              result="viewScope.orders"
              result-type="dataModel" />
</on-render>
```

`result-type="dataModel"` is an example from the Web Flow/JSF ecosystem when an appropriate converter exists. It handles **data type conversion**; it does not replace the method return value → event ID mapping rules. In plain Spring MVC applications using JSP/Thymeleaf, there is no need to add `result-type="dataModel"` to every action by default.

### 5.3. `result` does not automatically make data a persistent entity

```xml
<evaluate expression="orderService.createDraft()" result="flowScope.orderDraft" />
```

Putting an object into `flowScope` preserves it across multiple states within a flow execution. It **does not write to the database** and does not guarantee data will survive after the flow ends or the session expires. When you want to officially save an order, the service must do so at the appropriate step.

## 6. Complete example: calling beans to validate and then save an order

### 6.1. Spring bean holding business logic

Suppose the project has `OrderDraft`, `OrderService`, and two business error types. An action bean is registered under the name `checkoutAction`:

```java
import org.springframework.stereotype.Component;

@Component("checkoutAction")
public class CheckoutAction {
    private final OrderService orderService;

    public CheckoutAction(OrderService orderService) {
        this.orderService = orderService;
    }

    public String prepare(OrderDraft draft) {
        if (!orderService.hasValidAddress(draft)) {
            return "invalidAddress";
        }
        return "ready";
    }

    public String place(OrderDraft draft) {
        try {
            orderService.place(draft);
            return "success";
        } catch (OutOfStockException ex) {
            return "outOfStock";
        }
    }
}
```

This is illustrative code; `OrderService`, `OrderDraft`, and `OutOfStockException` are application-provided classes. `orderService.place(...)` must handle its own transaction protection, authorization checks, and idempotency according to business rules.

### 6.2. Flow XML wiring outcomes to transitions

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="orderService.newDraft()"
                  result="flowScope.orderDraft" />
    </on-start>

    <view-state id="enterAddress"
                view="checkout/address"
                model="orderDraft">
        <transition on="next" to="prepareOrder" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="prepareOrder">
        <evaluate expression="checkoutAction.prepare(orderDraft)" />
        <transition on="ready" to="reviewOrder" />
        <transition on="invalidAddress" to="enterAddress" />
    </action-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="edit" to="enterAddress" />
        <transition on="confirm" to="placeOrder" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="checkoutAction.place(orderDraft)" />
        <transition on="success" to="completed" />
        <transition on="outOfStock" to="stockWarning" />
    </action-state>

    <view-state id="stockWarning" view="checkout/stock-warning">
        <transition on="edit" to="enterAddress" />
        <transition on="retry" to="placeOrder" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The flow above assumes:

- `orderService` and `checkoutAction` are managed by Spring and accessible to Web Flow.
- `orderService.newDraft()` returns an `OrderDraft` model; form binding/validation and the MVC view resolver are properly configured.
- `checkoutAction.prepare(...)` returns `ready` or `invalidAddress`; `place(...)` returns `success` or `outOfStock`.
- The `stockWarning` screen displays the error in a user-friendly way and lets the user edit or resubmit, while the service still guards against duplicate order creation.

### 6.3. Trace when the user clicks Next

```mermaid
sequenceDiagram
    participant U as User
    participant F as Spring Web Flow
    participant A as checkoutAction
    participant S as OrderService
    U->>F: Clicks next from enterAddress
    F->>F: view-state binding/validation
    F->>F: Transitions to prepareOrder
    F->>A: prepare(orderDraft)
    A->>S: hasValidAddress(orderDraft)
    S-->>A: true or false
    A-->>F: "ready" or "invalidAddress"
    alt ready
        F->>F: Transition to reviewOrder
        F-->>U: Render checkout/review
    else invalidAddress
        F->>F: Transition back to enterAddress
        F-->>U: Render form for editing
    end
```

With this behavior, the form does not need to invoke beans directly in a controller and manually decide redirects. The flow defines the **step order** and the service defines the **business rules**.

### 6.4. Business errors and technical errors have different handling paths

`OutOfStockException` in the example is **intentionally caught** by `checkoutAction.place` to turn it into the `outOfStock` event. If an `SQLException` or an uncaught exception occurs, Web Flow **does not automatically turn that exception into the String `"error"`**.

For technical errors, use an appropriate exception policy (such as a flow-level or application-level handler) and return a safe message. Never catch every `Exception` and return `"success"`; doing so could display success even though the order was never saved.

## 7. Using `<evaluate>` in other locations

Calling a bean does not always require creating an `action-state`. Spring Web Flow allows actions at multiple points in a flow:

| Location | Typical purpose | Example |
| --- | --- | --- |
| `<on-start>` | Prepare data when the flow starts | Create a draft |
| `<on-entry>` | Run when entering a state | Load data needed for that step |
| `<on-render>` | Prepare data each time a view is rendered | Load current list of options |
| Inside `<transition>` | Run when an event triggers a transition | Record selection or perform extra check |
| `<on-exit>` | Handle cleanup when leaving a state | Clear some temporary state |
| `<on-end>` | Handle cleanup when the flow ends | Write audit / release resources |
| Inside `<action-state>` | Invoke automated logic and branch by outcome | Check inventory, confirm payment |

Example loading a list of options on render:

```xml
<view-state id="chooseShipping" view="checkout/shipping">
    <on-render>
        <evaluate expression="shippingService.listMethods(orderDraft)"
                  result="viewScope.methods" />
    </on-render>
    <transition on="next" to="reviewOrder" />
</view-state>
```

`on-render` may be invoked again on subsequent re-renders of the view. Therefore, place **read-only / idempotent** logic here; avoid creating orders, charging payments, or calling APIs with irreversible side effects.

Example handling an event:

```xml
<view-state id="chooseShipping" view="checkout/shipping">
    <transition on="select" to="reviewOrder">
        <evaluate expression="shippingService.applySelection(orderDraft)" />
    </transition>
</view-state>
```

Here `select` is an event submitted by the view; the action runs **during the transition**. In an `action-state`, the **action's return value** determines the transition. The two forms serve different purposes.

## 8. Multiple `<evaluate>` elements in the same `action-state`

Spring Web Flow allows multiple actions inside a single `action-state`. Following the **Chain of Responsibility** pattern, they are evaluated in declaration order: if an action returns an event matching a transition of the state, the framework transitions to that state and **skips the remaining actions**.

```xml
<action-state id="checkAndPrepare">
    <evaluate expression="validationService.validate(orderDraft)" />
    <evaluate expression="pricingService.recalculate(orderDraft)" />

    <transition on="invalid" to="enterAddress" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

The XML above is easily misunderstood. If `validate(...)` returns `"success"`, the `on="success"` transition already matches and `recalculate(...)` **will not run**. Therefore, do not assume two methods will execute sequentially like two ordinary Java statements.

There are two clearer ways to express this intent:

### 8.1. Split into multiple `action-state`s

```xml
<action-state id="validateOrder">
    <evaluate expression="validationService.validate(orderDraft)" />
    <transition on="success" to="calculatePrice" />
    <transition on="invalid" to="enterAddress" />
</action-state>

<action-state id="calculatePrice">
    <evaluate expression="pricingService.recalculate(orderDraft)" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

Here `calculatePrice` runs only after `validateOrder` succeeds, making the execution flow readable directly from the XML.

### 8.2. Group business actions into an orchestration bean

```java
public String prepareCheckout(OrderDraft draft) {
    if (!validationService.isValid(draft)) {
        return "invalid";
    }
    pricingService.recalculate(draft);
    return "ready";
}
```

```xml
<action-state id="prepareCheckout">
    <evaluate expression="checkoutAction.prepareCheckout(orderDraft)" />
    <transition on="ready" to="reviewOrder" />
    <transition on="invalid" to="enterAddress" />
</action-state>
```

The advantage is that logic needing sequential execution is controlled in Java, while XML describes outcomes meaningful to the flow.

### 8.3. Named actions when distinguishing event sources

Spring Web Flow allows naming actions; the name qualifies the result:

```xml
<action-state id="runChecks">
    <evaluate expression="validationService.validate(orderDraft)">
        <attribute name="name" value="validation" />
    </evaluate>
    <evaluate expression="auditService.record(orderDraft)">
        <attribute name="name" value="audit" />
    </evaluate>
    <transition on="validation.invalid" to="enterAddress" />
    <transition on="audit.success" to="reviewOrder" />
</action-state>
```

This example illustrates the action-prefixed event syntax. It still follows the rule of stopping at the first action that produces a matching event. If you want both to always execute, design the flow and transition match conditions carefully, or use an orchestration method rather than relying implicitly on ordering.

## 9. Data scopes and passing context

Spring Web Flow provides scopes for different purposes:

| Scope | Usage when calling beans | Typical lifespan |
| --- | --- | --- |
| `requestScope` | Temporary data for a single request | One request |
| `viewScope` | Data specific to a `view-state` | From entering to leaving the view-state |
| `flowScope` | Draft used across multiple steps | One flow execution |
| `conversationScope` | Data shared between parent flow and subflows | Flow conversation |
| `flashScope` | Short-lived messages/data across render/redirect cycles | Short-lived scope |

When using `<evaluate>`, you can write the source/target explicitly:

```xml
<evaluate expression="shippingService.quote(flowScope.orderDraft)"
          result="flowScope.shippingQuote" />
```

Or use a shorthand reference to a variable resolvable in the flow:

```xml
<evaluate expression="shippingService.quote(orderDraft)"
          result="flowScope.shippingQuote" />
```

Explicitly writing `flowScope.orderDraft` makes the data's lifecycle clear to readers. Do not put database connections, file streams, or service objects into flow scope just so a bean can access them; keep the model lean and pass only the required data.

If an action must record messages onto the context, you can pass `flowRequestContext`:

```xml
<evaluate expression="checkoutAction.place(orderDraft, flowRequestContext)" />
```

The Java method can accept `org.springframework.webflow.execution.RequestContext` and add messages to `MessageContext` upon business errors. This creates a dependency from the action on the Web Flow API; whenever possible, keep business services pure Java and let an adapter/action bean handle converting errors into messages/events.

## 10. Common errors and how to resolve them

### 10.1. Bean or method not found

**Symptom:** the flow starts, but fails when entering `action-state` because the expression cannot run.

Check:

1. Does the bean name in XML match the registered bean (`@Service("...")`, `@Component("...")`, or bean declaration)?
2. Is the bean in the ApplicationContext used by Web Flow?
3. Do the method name, argument count, and argument types match?
4. Is the method accessible to the EL engine?
5. If overloaded, does the expression provide enough information to resolve the intended method?

Example typo:

```xml
<!-- Actual bean is named "inventoryService", but XML mistypes it -->
<evaluate expression="inventorService.isAvailable(orderDraft)" />
```

Fix the bean name in the expression; there is no need to add a new controller just to call an existing service.

### 10.2. Transition does not match return type

```java
public boolean canProceed(OrderDraft draft) {
    return true;
}
```

```xml
<!-- Does not match boolean by default -->
<transition on="true" to="reviewOrder" />
```

Correct according to default mapping:

```xml
<transition on="yes" to="reviewOrder" />
<transition on="no" to="enterAddress" />
```

Similarly, for `String`, use the exact string content; for `enum`, use the exact enum constant name.

### 10.3. Using `result` as an outcome name

```xml
<evaluate expression="shippingService.quote(orderDraft)"
          result="flowScope.quote" />
```

The snippet above puts data into `flowScope.quote`. It does not create an event named `quote`. If the method returns a regular business object, the transition will likely need `on="success"` per outcome mapping.

### 10.4. Assuming every exception turns into `error`

```xml
<action-state id="placeOrder">
    <evaluate expression="checkoutAction.place(orderDraft)" />
    <transition on="error" to="stockWarning" />
</action-state>
```

`on="error"` only works if the action **actually produces the `error` outcome**. Unhandled exceptions do not automatically create this event. Catch recoverable business exceptions and return an appropriate String/Enum event; for technical errors, configure exception handling and transactions separately.

### 10.5. Letting `on-render` cause side effects

```xml
<!-- Avoid: re-rendering may call save multiple times -->
<on-render>
    <evaluate expression="orderService.place(orderDraft)" />
</on-render>
```

Place order creation in an `action-state` after the confirmation event; the service must also include duplicate-processing protection for retries.

### 10.6. Using a singleton bean to hold per-request data

If a Spring bean is registered as a singleton and has a `currentOrder` field, two flow executions can modify the same object concurrently. Pass the model through method parameters or store data in the proper flow scope, keeping Spring services stateless with respect to session data.

### 10.7. Choosing the wrong state for the business logic

| Requirement | Usually appropriate choice |
| --- | --- |
| Need to ask the user and wait for an event | `view-state` |
| Need to call a service automatically and route by outcome | `action-state` with `<evaluate>` |
| Only need to check a condition and branch simply | `decision-state` |
| Need to invoke a reusable journey | `subflow-state` |
| Need to initialize data before the first screen renders | `<on-start>` or `<on-entry>` |
| Need to load display data on every render | `<on-render>` (prefer repeat-safe operations) |

There is no rule that every bean invocation must use an `action-state`; choose based on when it needs to run and what the state transition means.

## 11. Testing bean calls from action-states

For the checkout flow in section 6, test both the bean call and the navigation result:

| Scenario | Stub/input | Expectation |
| --- | --- | --- |
| Valid address | `prepare(...)` returns `"ready"` | Enters `reviewOrder` |
| Invalid address | `prepare(...)` returns `"invalidAddress"` | Returns to `enterAddress` |
| Order placed successfully | `place(...)` returns `"success"` | Enters `completed` |
| Out of stock | `place(...)` returns `"outOfStock"` | Enters `stockWarning` |
| Bean throws unhandled exception | `place(...)` throws technical error | Exception handled per policy, not automatically treated as `"error"` event |
| Boolean true | `checkStock(...)` returns `true` | `on="yes"` transition selected |
| Boolean false | `checkStock(...)` returns `false` | `on="no"` transition selected |
| Action returns object | `quote(...)` returns `ShippingQuote` | Object stored in `flowScope.shippingQuote`, event is typically `success` |
| Two actions in same state | First action returns matching event | Second action is not invoked |

When writing tests:

- **Bean unit tests:** verify business conditions and return values; no need to boot Spring Web Flow for every Java branch.
- **Flow tests:** use the flow definition and stub beans to verify events/transitions lead to the right states.
- **Integration tests:** confirm the ApplicationContext resolves the right bean names, scopes, expressions, and real transactions.

Observe the action-state name, the executed expression, the outcome type/value, and the target state. For services with side effects, verify invocation counts and ensure business operations are not executed twice.

## 12. Practice exercise

Suppose you have a bean:

```java
@Service("eligibilityService")
public class EligibilityService {
    public boolean isEligible(ApplicationForm form) {
        return form.getAge() >= 18;
    }
}
```

The flow already has the `applicationForm` model in `flowScope`. Complete the `action-state` to:

1. Call `eligibilityService.isEligible(applicationForm)`.
2. When eligible, transition to `reviewApplication`.
3. When ineligible, transition to `notEligible`.

Solution:

```xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityService.isEligible(applicationForm)" />
    <transition on="yes" to="reviewApplication" />
    <transition on="no" to="notEligible" />
</action-state>
```

Now suppose `isEligible(...)` is changed to return `EligibilityStatus` with constants `ELIGIBLE` and `INELIGIBLE`. Then the transitions must be changed to `on="ELIGIBLE"` and `on="INELIGIBLE"` to match the enum names.

**Open question:** If you also want to return a list of missing requirements, should the method return a simple `"no"` or store a full result object in `flowScope`? Consider error display needs, preserving data across states, and keeping outcome events clear.

## 13. Key takeaways

`<evaluate expression="bean.method(...)" />` is a clean bridge between Spring Web Flow's **state machine** and **Spring beans** containing business logic. Inside an `action-state`, execution results are mapped into outcome events to select transitions. `String` uses the string value, `boolean` uses `yes`/`no`, `enum` uses the constant name, and other regular return values lead to `success`.

The `result` attribute **stores return data into a scope**, while transitions rely on **events**. To keep multi-step journeys maintainable, let the flow XML describe step ordering and navigation branches, keep business logic in beans/services, handle exceptions intentionally, and test the correspondence between **Java return values** and **`transition on="..."`**.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Actions (`evaluate`, `result`, `result-type`)](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#actions).
- [Spring Web Flow 3.0.2 Reference Guide — Executing Actions (`action-state`, outcome mappings, action exceptions)](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#executing-actions).
- [Spring Web Flow 3.0.1 API — `EvaluateAction`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/action/EvaluateAction.html).
