# Assigning evaluate Results to a Scope

## 1. The problem: keeping processing results for the next step

In **Spring Web Flow**, a multi-step web journey is described using states (`state`), events (`event`), transitions (`transition`), and subflows (`subflow`). An `action-state` is suitable for calling a service, processing data, or making a decision before moving to the next state.

A common question is: **after calling a service with `<evaluate>`, how do you keep the object the service returned so the next page can use it?**

Suppose a user is making a purchase. At the `calculateSummary` state, the application calls `checkoutService.calculateSummary(cart)` and receives an `OrderSummary` containing the total price and shipping fee. The `reviewOrder` state needs to read `OrderSummary` to display it. If you only invoke the service without storing the result somewhere with an appropriate lifespan, the view will have no object to read on the next request.

Basic syntax:

```xml
<evaluate expression="checkoutService.calculateSummary(cart)"
          result="flowScope.summary" />
```

Three parts to understand:

- `expression`: the expression to evaluate, here calling a method on the `checkoutService` Spring bean with the `cart` data.
- **Return value**: the `OrderSummary` object produced by the method.
- `result="flowScope.summary"`: tells Web Flow to store that value in the `summary` variable in **flow scope**.

This lesson belongs to the **Action-state** chapter of the `SPRING_WEB_FLOW` module and focuses on assigning `evaluate` results to a scope, choosing data lifecycles, the relationship with action-state outcomes, form binding, validation, Spring MVC, and execution restoration.

After this lesson, you will be able to write `evaluate` with the right syntax, select the appropriate scope, distinguish result data from navigation events, verify stored data, and avoid scope/serialization pitfalls.

## 2. How does evaluate work?

The `<evaluate>` element evaluates an expression when Web Flow executes an action. The expression can invoke a method on a Spring bean or an object already present in the flow context.

```mermaid
flowchart LR
    A["Action-state calculateSummary"] --> B["Evaluate expression"]
    B --> C["checkoutService.calculateSummary(cart)"]
    C --> D["OrderSummary returned"]
    D --> E["result: flowScope.summary"]
    E --> F["State reviewOrder"]
    F --> G["View reads summary"]
```

In Spring Web Flow, `<evaluate>` is used in many places, such as:

| Location | When does it run? | Example usage |
| --- | --- | --- |
| `<on-start>` | When the flow starts | Create a draft, store `flowScope.cart` |
| `<on-entry>` | When entering a state | Initialize data in preparation for rendering |
| `<on-render>` | When preparing to render a `view-state` | Load a list for display into `viewScope` |
| `<transition>` | When a transition is selected | Update model, record result, or set a message |
| `<action-state>` | When the engine executes an action-state | Calculate order total, check status, invoke service |
| `<on-exit>` | When leaving a state | Clean up temporary data as needed |
| `<on-end>` | When the flow ends | Record audit details or perform safe cleanup |

**Not every `evaluate` needs `result`.** If a method only performs a valid side effect—such as calling a method that mutates an existing model—you can omit `result`. However, when you need the **return value** in a later state, assign it explicitly to a variable in the appropriate scope.

```xml
<!-- Only call the method; do not store the return value in a scope. -->
<evaluate expression="cartService.recalculate(cart)" />

<!-- Capture the return value and store it in flowScope. -->
<evaluate expression="cartService.recalculate(cart)"
          result="flowScope.cartTotals" />
```

However, actions that produce side effects such as charging money, saving orders, or sending emails must be designed to be idempotent/transactional in the service; calling `evaluate` does not by itself guarantee "execute exactly once."

## 3. The three attributes: expression, result, and result-type

### 3.1. expression: what to evaluate

`expression` uses the expression language configured for Web Flow (typically in a modern Spring EL environment) and can access beans, flow variables, and special context variables.

```xml
<evaluate expression="pricingService.quote(cart)"
          result="flowScope.quote" />
```

`pricingService` is a Spring bean. `cart` is data that may have been declared with `<var>` or placed into flow scope. When an expression cannot resolve an object, bean, or matching method, evaluation may throw an error; it does not automatically create variables merely because a name appears in the expression.

### 3.2. result: where to write the result

`result` is the **target expression**. For a new variable in a scope, specify the scope explicitly:

```xml
<evaluate expression="pricingService.quote(cart)"
          result="flowScope.quote" />

<evaluate expression="catalogService.findProducts(filter)"
          result="viewScope.products" />
```

The second example must run inside a `view-state`, usually in `<on-render>`; `viewScope` **does not exist for arbitrary access from an action-state**.

For an **already existing** variable, such as `cart` declared via `<var>`, Web Flow allows referencing the variable directly when updating it:

```xml
<var name="cart" class="com.example.shop.Cart" />

<on-start>
    <evaluate expression="cartFactory.create()"
              result="cart" />
</on-start>
```

When creating a new variable, `result="quote"` can cause errors or target the wrong variable due to scope lookup rules. The clearest syntax is `result="flowScope.quote"` or `result="viewScope.quote"` matching the needed lifespan.

### 3.3. result-type: converting the return value type

When you need to convert the return value to a type used by the view or binding layer, you can declare `result-type`:

```xml
<view-state id="searchProducts">
    <on-render>
        <evaluate expression="catalogService.findProducts(filter)"
                  result="viewScope.products"
                  result-type="dataModel" />
    </on-render>
</view-state>
```

In configurations supporting JSF, the `dataModel` alias can convert a list into a `DataModel` compatible with UI components. `result-type` is not a scope name; it instructs the conversion service when **writing the result**. Check which aliases/converters are registered in your project. If the returned object already has the right type, there is no need to add `result-type` just to repeat the return class.

Summary table:

| Attribute | Meaning | Illustrative value |
| --- | --- | --- |
| `expression` | Method/expression to execute | `checkoutService.calculateSummary(cart)` |
| `result` | Destination path receiving the return data | `flowScope.summary` |
| `result-type` | Type or alias used to convert the return value | `dataModel`, when supported by a converter |

## 4. Choosing a scope by data lifecycle

Choosing the right scope determines how long the result lives, whether subsequent states can access it, and whether it participates in saving/restoring execution state.

| Scope | Typical lifecycle | Readable in the next step? | When to use |
| --- | --- | --- | --- |
| `requestScope` | A single flow request processing turn | Usually no, if across a new HTTP request | Intermediate data needed only within the request |
| `flashScope` | Within the flow, but cleared after each view render | Only while still in the valid flash window | Short-lived messages after an operation |
| `viewScope` | From entering to leaving a `view-state` | No, once that view-state is exited | Paginated lists, page-specific data |
| `flowScope` | From flow start until flow end | Yes, within the same flow | Order drafts, calculation results used across steps |
| `conversationScope` | Throughout top-level flow and subflows in the same conversation | Yes, both parent and subflows in the same conversation | Data shared between related flows |

**Quick rule of thumb:** Data computed in an `action-state` that needs to be displayed in the next `view-state` should usually go in **`flowScope`**. `viewScope` suits data loaded right inside the view-state itself. `flashScope` fits short-lived notifications. Use `conversationScope` only when sharing across subflows is genuinely required.

### 4.1. flowScope: results used across multiple steps

```xml
<action-state id="calculateSummary">
    <evaluate expression="checkoutService.calculateSummary(cart)"
              result="flowScope.summary" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

`summary` can be read in `reviewOrder` and even when the user navigates back to another view-state **as long as the flow execution has not ended**.

### 4.2. viewScope: data needed only in a view-state

```xml
<view-state id="chooseShipping">
    <on-render>
        <evaluate expression="shippingService.listOptions(cart)"
                  result="viewScope.options" />
    </on-render>
    <transition on="selected" to="calculateSummary" />
</view-state>
```

`options` is used only in `chooseShipping`. When transitioning to `calculateSummary`, the view scope of `chooseShipping` ends. Do not assign to `viewScope` directly inside an `action-state`, because an action-state is not a view-state.

### 4.3. requestScope: results lasting a single request

```xml
<on-start>
    <evaluate expression="auditService.createRequestMarker()"
              result="requestScope.marker" />
</on-start>
```

`requestScope.marker` fits when it is only needed during the launch request. If the next page is rendered via a redirect/new HTTP request, the marker is gone. Never use request scope to store an order being edited across multiple POSTs.

### 4.4. flashScope: short-lived messages

```xml
<transition on="applyCoupon" to="reviewOrder">
    <evaluate expression="couponService.apply(cart)"
              result="flashScope.couponMessage" />
</transition>
```

`flashScope` is cleared after each view render by Web Flow's mechanism; it is not a place for long-lived `OrderSummary` data. Also ensure the `<transition>` placement matches the state handling the `applyCoupon` event.

### 4.5. conversationScope: sharing across subflows

```xml
<action-state id="createSharedContext">
    <evaluate expression="checkoutService.createContext(cart)"
              result="conversationScope.checkoutContext" />
    <transition on="success" to="chooseAddress" />
</action-state>
```

Within the same conversation, both the parent flow and subflows can access this data. This is useful for truly shared data, though it increases coupling. For explicit data exchange between parent and subflow, an `<input>` and `<output>` contract is still usually easier to maintain.

### 4.6. Warning about sessions and serialization

In the default Web Flow configuration, data stored in flow/view/flash scope typically needs to support **serialization** for snapshot storage or session replication. Conversation scope is also usually tied to the session. Do not put objects such as open JDBC connections, `EntityManager`, `InputStream`, or massive entity graphs directly into scope just to "keep them for later."

Instead, store serializable DTOs, business IDs, or reasonably sized drafts. Data that must outlive the flow execution (such as an unconfirmed order kept for several days) should be persisted via a service/database, keeping only the ID in scope.

## 5. Complete example: calculating order totals in an action-state

Suppose we need the following journey:

1. User edits the cart in `editCart`.
2. Submits the `next` event to `calculateSummary`.
3. `checkoutService` computes `OrderSummary`.
4. Result is saved in `flowScope.summary`.
5. The engine transitions to `reviewOrder`, where the view reads `summary`.
6. User goes back to edit the cart or confirms to finish.

```mermaid
stateDiagram-v2
    [*] --> editCart
    editCart --> calculateSummary: next
    calculateSummary --> reviewOrder: success
    reviewOrder --> editCart: back
    reviewOrder --> completed: confirm
    completed --> [*]
    note right of calculateSummary
      evaluate service
      result = flowScope.summary
    end note
```

### 5.1. Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="cart" class="com.example.shop.Cart" />

    <view-state id="editCart"
                view="checkout/cart"
                model="cart">
        <transition on="next" to="calculateSummary" />
    </view-state>

    <action-state id="calculateSummary">
        <evaluate expression="checkoutService.calculateSummary(cart)"
                  result="flowScope.summary" />
        <transition on="success" to="reviewOrder" />
    </action-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="back" to="editCart" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

This flow focuses on a calculation **without side effects**. A real e-commerce system needs inventory checks, promotion rules, order creation transactions, security, and price re-verification at confirmation time. Do not treat a previously computed `summary` as immutable payment truth.

### 5.2. Java service returning data

```java
package com.example.shop;

import java.io.Serializable;
import java.math.BigDecimal;

public class OrderSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final BigDecimal subtotal;
    private final BigDecimal shippingFee;
    private final BigDecimal total;

    public OrderSummary(
            BigDecimal subtotal,
            BigDecimal shippingFee) {
        this.subtotal = subtotal;
        this.shippingFee = shippingFee;
        this.total = subtotal.add(shippingFee);
    }

    public BigDecimal getSubtotal() {
        return subtotal;
    }

    public BigDecimal getShippingFee() {
        return shippingFee;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

```java
package com.example.shop;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    public OrderSummary calculateSummary(Cart cart) {
        // Simple example; Cart is an application JavaBean/Serializable model.
        BigDecimal subtotal = cart.subtotal();
        BigDecimal shippingFee = new BigDecimal("30000");
        return new OrderSummary(subtotal, shippingFee);
    }
}
```

For the example to compile in a real project, you must define the `Cart` class (with its `subtotal()` method and form-bound properties), configure a view resolver, and register the Spring beans. This illustration focuses on the **return value type**: `calculateSummary` returns a DTO, and `result="flowScope.summary"` stores that DTO for the view to use.

### 5.3. Reading data in the next view

In the `checkout/review` view template, EL can access the `summary` variable through Web Flow's scope search mechanism. For example, using Thymeleaf with an appropriate view resolver configured:

```html
<div>
    <p>Subtotal: <span th:text="${summary.subtotal}">0</span></p>
    <p>Shipping fee: <span th:text="${summary.shippingFee}">0</span></p>
    <strong>Total: <span th:text="${summary.total}">0</span></strong>
</div>
```

This is standard Thymeleaf expression syntax for the `th:text` attribute. A production template also needs proper view resolver configuration, locale-aware currency formatting, and escaping; `th:text` outputs HTML-escaped text by default.

**Note:** The view snippet above only illustrates property access after `evaluate` has saved data into `flowScope`. Rendering does not create or recalculate `OrderSummary`.

### 5.4. What if the user goes back to edit the cart?

`flowScope.summary` remains in the flow even when the state returns to `editCart`. However, once the cart changes, the old summary may no longer be accurate. The flow designed above routes back through `calculateSummary` every time the user proceeds to `reviewOrder`, so the result is **recalculated and overwritten**.

If multiple transitions can enter `reviewOrder` without recalculating, ensure result freshness: track a timestamp/version or funnel entry transitions so recalculation always happens before display.

## 6. Distinguishing result data from navigation events

This is the most important point when using `evaluate` in an `action-state`.

In XML:

```xml
<action-state id="calculateSummary">
    <evaluate expression="checkoutService.calculateSummary(cart)"
              result="flowScope.summary" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

There are **two output channels**:

1. **Business data:** `OrderSummary` is assigned to `flowScope.summary` via the `result` attribute.
2. **Action event:** `action-state` inspects the action's outcome event to select `<transition on="...">`.

Do not read `<transition on="success">` as "if `summary` is non-null." A service can return an object, and the action event is mapped to `success` by Web Flow's convention. If the service returns `String`, `Boolean`, or `Enum` to drive navigation, different event-mapping rules apply.

Common event-mapping table for POJO method return values in an action-state:

| Return value/type when used as outcome | Commonly mapped Event ID | Transition example |
| --- | --- | --- |
| `String` | The string content | Returning `"approved"` → `on="approved"` |
| `Boolean` | `yes` if `true`, `no` if `false` | `on="yes"` or `on="no"` |
| `Enum` | Enum constant name | `on="ACCEPTED"` |
| Other types / data objects | `success` | `on="success"` |

This is Web Flow's event-mapping convention for ordinary return types. When using custom action objects or different action configurations, outcomes may follow a custom contract.

### 6.1. If you want to return a Boolean to branch

```xml
<action-state id="checkAvailability">
    <evaluate expression="inventoryService.isAvailable(cart)" />
    <transition on="yes" to="calculateSummary" />
    <transition on="no" to="outOfStock" />
</action-state>
```

Here there is no need to assign `result` because the Boolean value is used **as the branching event**. If the view also needs to read the inventory status, design a method returning a DTO, store it in scope, and separate the routing decision into a `decision-state`.

### 6.2. If you want to keep a DTO and branch on a property

```xml
<action-state id="loadQuote">
    <evaluate expression="quoteService.createQuote(cart)"
              result="flowScope.quote" />
    <transition on="success" to="routeQuote" />
</action-state>

<decision-state id="routeQuote">
    <if test="quote.accepted"
        then="reviewOrder"
        else="quoteRejected" />
</decision-state>
```

This clearly separates **storing the object** from **choosing the branch**. A business-meaningful DTO is often more stable than trying to encode every outcome as an event string.

### 6.3. Chaining multiple evaluates in one action-state

An `action-state` can contain multiple actions. The engine checks each action's outcome in order; if an outcome matches a declared transition, it can transition immediately without running subsequent actions. Therefore, do not assume every `<evaluate>` will execute once a `<transition on="success">` matches the first action's result.

If you need a guaranteed sequence, put the logic inside a service with clear transaction boundaries, or model separate states/transitions and test the ordering.

## 7. Writing new variables vs. updating existing variables

These two cases behave differently.

### 7.1. Writing a new variable into a scope

```xml
<evaluate expression="pricingService.quote(cart)"
          result="flowScope.quote" />
```

Web Flow knows precisely to store the result in `flowScope` under the name `quote`. Subsequent views can read `quote` via the scope lookup algorithm.

### 7.2. Reassigning a previously declared variable

```xml
<var name="cart" class="com.example.shop.Cart" />

<on-start>
    <evaluate expression="cartFactory.newCart()"
              result="cart" />
</on-start>
```

When `cart` already exists, Web Flow can locate the target variable via scope search. Still, using `result="flowScope.cart"` makes the intent of storing in flow scope clearer to readers. Pick a consistent convention and verify with tests that the right object is updated.

### 7.3. Updating a property on a model

You do not always need to replace the entire object. You can update a single property using `set`:

```xml
<transition on="select" to="reviewOrder">
    <set name="flowScope.cart.shippingMethod"
         value="requestParameters.shippingMethod" />
</transition>
```

In production, client-supplied values like `shippingMethod` must be type-converted/validated and checked against allowed methods before acceptance. `set` is suited for simple assignments, whereas `evaluate` fits when you need to call a service or perform computation before assigning.

## 8. Accessing data after evaluate

In Web Flow, scopes are searched via a lookup algorithm. Usually you can read simple variables like `quote`, `summary`, or `cart` without a scope prefix:

```xml
<evaluate expression="emailService.formatSummary(summary)"
          result="flashScope.summaryText" />
```

However, when **writing a new variable**, explicitly specify the scope:

```xml
<!-- Recommended: clear storage target. -->
<evaluate expression="checkoutService.calculateSummary(cart)"
          result="flowScope.summary" />

<!-- Risk of wrong target: summary variable does not exist yet. -->
<evaluate expression="checkoutService.calculateSummary(cart)"
          result="summary" />
```

The lookup context differs from HTTP session attributes. If the view cannot read `summary`, check:

1. Whether `calculateSummary` actually executed.
2. Whether the service returned the expected object.
3. Whether `result` wrote to the right scope.
4. Whether the flow already exited that scope or ended.
5. Whether the view template accesses the exact variable name and bean property.
6. Whether the execution key / HTTP session is still valid.

A variable name found in multiple scopes can shadow one another according to lookup precedence. For large projects, use consistent variable names or explicit scopes when disambiguation is needed.

## 9. Result-type, conversion, and display data

`result-type` is part of the conversion mechanism for **returned objects**, not the default HTTP request converter.

Example in a JSF-based view-state:

```xml
<view-state id="browseProducts">
    <on-render>
        <evaluate expression="catalogService.listProducts(filter)"
                  result="viewScope.products"
                  result-type="dataModel" />
    </on-render>
</view-state>
```

This case requires `spring-faces`/a conversion service with the `dataModel` alias. From a `List`, the converter can create a `DataModel` for row selection in a JSF DataTable. If the application uses only Thymeleaf, do not add `dataModel` unnecessarily.

Distinguish three conversion layers:

| Layer | Example | Purpose |
| --- | --- | --- |
| Form binding | String `"2"` → `Integer` | Map request parameters onto the model |
| `evaluate result-type` | `List` → `DataModel` | Transform service result when saving into scope |
| View formatting | `BigDecimal` → formatted currency | Display data according to locale |

Data stored in scope must be type-valid, but that does not mean the service has validated business rules. An `OrderSummary` with a non-negative `total` still needs to be verified against live prices when confirming the order.

## 10. Passing results across subflows

If an action-state calls a service to create data that a subflow will use, there are two approaches:

**Share via conversation scope** when the exact same object truly needs to be shared between parent flow and subflow:

```xml
<evaluate expression="checkoutService.createDraft(cart)"
          result="conversationScope.draft" />
```

**Pass explicit inputs** via a subflow contract:

```xml
<subflow-state id="collectAddress" subflow="address">
    <input name="draft" value="flowScope.draft" />
    <transition on="addressSaved" to="reviewOrder">
        <evaluate expression="checkoutService.refreshSummary(draft)"
                  result="flowScope.summary" />
    </transition>
</subflow-state>
```

The example assumes `draft` was already created in the parent flow before entering `collectAddress` and the subflow declares `<input name="draft" />`. If the subflow needs to return new data, declare `<output>` on its end-state and read `currentEvent.attributes` in the parent's transition.

The parent's `flowScope` is not "global storage" for every subflow. Share data via `conversationScope` or input/output depending on the level of coupling desired.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `summary` does not exist in `reviewOrder` | Missing `result`, typo in name, or calculation state did not run | `calculateSummary` XML, variable name in view |
| Writing to `viewScope` in `action-state` fails | Action-state has no view scope | Use `flowScope` or move data loading to `view-state/on-render` |
| Result disappears on step transition | Used `requestScope`/`viewScope` beyond its lifecycle | Choose `flowScope` if needed across states |
| Flash message appears only once | `flashScope` is cleared after render | This is by design; never use flash for long-lived data |
| `result-type` not recognized | No matching converter alias | Conversion service / Spring Faces configuration |
| `transition on="success"` does not run | Returned event is `yes`, `no`, a `String`, or an enum | Check return type and event mapping |
| Same data calculated repeatedly | `evaluate` in `on-render` runs on every render | Keep calculation pure or move to appropriate action |
| Flow resume fails after storing large result | Non-serializable object or oversized snapshot | Use serializable DTOs, business IDs, limit payload size |
| Cart changed but summary is stale | Not recalculated before `reviewOrder` | Always route through `calculateSummary` |
| Action creates order twice | Browser retry/back or duplicate user submission | Transactions, idempotency, unique constraints |
| Results mixed across users | Mutable state placed in singleton Spring bean | Keep services stateless, DTOs in execution scope |

### 11.1. Exception handling is separate from writing result

If `checkoutService.calculateSummary(cart)` throws an exception, you cannot assume `result="flowScope.summary"` was assigned, and not every exception automatically becomes an `error` event.

For expected business failures, the service can return a status-bearing DTO and route through a `decision-state`. For true exceptions, use a dedicated exception handler and show a safe message. Do not use `on="error"` as a catch-all unless the action explicitly has a contract to emit an `error` event.

### 11.2. Scopes are not long-term data stores

When an execution expires, data in flow/view scope may no longer be recoverable. `FlowExecutionRepository` serves journey state, not the database for real orders. For drafts that must survive multiple days, persist an ID and business state in the database with access control and recovery support.

### 11.3. Be cautious with sensitive data

Do not put access tokens, raw payment details, or passwords into `flowScope` just to use them in a later step. Snapshots, session replication, and debug logs can extend the lifetime of these values beyond what you expect. Keep stored data minimal, use tokenization, and enforce authorization in the service.

## 12. Testing assigning results to scope

### 12.1. Testing flow behavior

When using Spring Web Flow test support, verification should focus on actual effects:

1. Start the `checkout` flow and assert it is at `editCart`.
2. Populate sample data in `cart` and send the `next` event.
3. Verify the flow passes through `calculateSummary` and enters `reviewOrder`.
4. Read `flowScope.summary` from the test execution context.
5. Verify `summary.total` equals the figure computed by the service.
6. Send the `back` event, modify the cart, and proceed again to confirm `summary` is recalculated.
7. Have the service throw an exception or return a different result and verify the error-handling path.

Pseudo-code illustrating the assertion idea (the API to retrieve scope depends on the test fixture used):

```java
// After the test harness has launched checkout and sent the "next" event:
Object result = currentFlowScope.get("summary");

assertNotNull(result);
assertInstanceOf(OrderSummary.class, result);

OrderSummary summary = (OrderSummary) result;
assertEquals(new BigDecimal("130000"), summary.getTotal());
```

`currentFlowScope` is a hypothetical variable provided by the test fixture; this snippet illustrates the assertion goal rather than a standalone runnable test. Use your framework version's `RequestContext`/`FlowExecution` API to access real scopes in tests.

### 12.2. Testing scope lifecycles

| Test case | Expectation |
| --- | --- |
| Save `flowScope.summary` in action-state | Value present in subsequent view-state of the same flow |
| Save `viewScope.products` in `on-render` | Value present in current view-state |
| Leave view-state and access view-scoped variable | Old variable no longer exists in the new view scope |
| Set `flashScope.message` and render | Message exists only within the valid flash window |
| Resume a flow after a new HTTP request | Flow scope data restored if execution is still valid |
| Session expires and old execution key is used | Graceful recovery path, no user data leaked |
| Assign non-serializable DTO and take snapshot | Caught by repository/test so model can be fixed |
| Two users access the same service | Flow scope and form data are never cross-shared |

### 12.3. Quick debugging checklist

In a test environment, log the current state ID, received event, stored variable name, and **data type** of the result. Avoid logging full customer information or sensitive objects. Inspect the stack trace if conversion/EL fails and check repository configuration if resume fails.

A practical debugging order: **did the service return data → did evaluate run → where did result write → is the next state reading the right scope → is the execution still valid**. This separates data errors, navigation errors, and execution-persistence errors.

## 13. Design checklist

Before adding `result` to flow XML:

1. Determine whether the service return value is needed in another state.
2. Pick the scope based on lifecycle: request, flash, view, flow, or conversation.
3. Specify the scope explicitly when creating a new variable, e.g., `result="flowScope.summary"`.
4. Add `result-type` **only when type conversion is needed** and a converter exists.
5. Design events/outcomes separately for action-states; do not conflate DTO data with navigation events.
6. If the value can fail, build an intentional error path with validation/exception handling.
7. Keep data in scope small, safe, and serializable if required by the repository.
8. Write tests verifying the variable exists in the next state, disappears at the right time, and recalculates when inputs change.

### Self-check questions

1. What does `result="flowScope.summary"` do after `checkoutService.calculateSummary(cart)` returns an object?
2. Why is `result="viewScope.products"` suitable in `view-state/on-render` but inappropriate in a pure `action-state`?
3. When creating a **new variable**, why should you include the scope prefix instead of writing only `result="summary"`?
4. How does `result-type="dataModel"` differ from `result="viewScope.products"`?
5. If a service returns `Boolean false` to an action-state, will `<transition on="success">` necessarily execute?
6. Are a returned DTO and a navigation event the same object?
7. Why should `flowScope.summary` be recalculated after the cart has been edited?
8. Should `OrderSummary` be placed in `flashScope` if it needs to be viewed across multiple steps? Why or why not?
9. What kind of data is appropriate for `conversationScope` when subflows are involved?
10. If a flow has ended but a draft must still be recoverable a week later, where should it be stored?
11. Why does assigning `result` not replace testing authorization, transactions, and idempotency?
12. How can you prove with an execution test that `evaluate` stored the correct value?

## References

- [Spring Web Flow 3.0 — Actions: evaluate and assigning result](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_actions)
- [Spring Web Flow 3.0 — Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_variable_scopes)
- [Spring Web Flow 3.0 — EL Variables and Scope Searching](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_using_expression_language_el)
- [Spring Web Flow 3.0 — Action States and Action Outcomes](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_executing_actions)
- [Spring Web Flow 3.0 Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/)

These examples focus on how results are assigned in Spring Web Flow; real project code also requires models, services, view resolvers, validation, security, and a repository tailored to your Spring version.
