# Assigning New Variables to Scopes and Updating Existing Objects

## 1. Two Different Operations When Writing Data in a Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), expressions are used to read data, invoke methods, set values, and coordinate states. A service registration flow may need to create a draft at the start, save lookup results at one step, and then update a property of the draft when the user picks an option.

Two operations are frequently confused:

1. **Assigning a new variable into scope:** creates a variable name in `flowScope`, `viewScope`, or another scope so subsequent steps can read it.
2. **Updating an existing object:** modifies a property or element inside an object already held by the flow, keeping the same object reference.

Example:

```xml
<!-- Create a new variable in flow scope. -->
<set name="flowScope.deliveryQuote"
     value="deliveryService.quote(order)" />

<!-- Update a property on an existing order object. -->
<set name="flowScope.order.status"
     value="'REVIEWED'" />
```

Both use expressions, yet **their assignment targets differ**. In the first example, the target is a new variable `deliveryQuote` in flow scope. In the second, the target is the `status` property of the existing `order` object.

Spring Web Flow provides two common mechanisms:

- `<set name="..." value="..."/>`: evaluates the value expression and assigns it to the target expression.
- `<evaluate expression="..." result="..."/>`: executes an expression/action; if the expression returns a value and `result` is present, stores the return value into the target expression.

> **Practical rule:** When creating a new variable, write the target scope explicitly, like `flowScope.summary`. When updating an existing object, write the property path explicitly, like `flowScope.order.status`. Reassigning an entire object variable and mutating one of its properties are two distinct operations.

This article belongs to the **Expressions** chapter of the `SPRING_WEB_FLOW` module. The module covers modeling multi-step journeys with states, events, transitions, and subflows; practicing form binding, validation, scopes, sessions, Spring MVC, and error recovery. Accordingly, this article focuses on how expressions modify execution data without blurring object lifecycles.

### Learning Objectives

After this article, you will be able to:

1. Distinguish target expressions from value expressions.
2. Create new variables using `<set>` or `<evaluate result>`.
3. Update nested properties, collection elements, and map entries of existing objects.
4. Distinguish replacing an object reference from mutating an object in place.
5. Choose the right scope based on data lifecycle.
6. Combine expressions with binding/validation and services.
7. Test data across state transitions, flow resumption, and snapshot restoration.

## 2. Expression Language and How to Read an Assignment

Flow definitions use an expression language to reference beans, variables, scopes, and properties. In common Spring Web Flow setups, Spring Expression Language (SpEL) is used; the parser can be configured via `FlowBuilderServices`. The examples below use SpEL syntax.

An assignment has two sides:

```xml
<set name="flowScope.discountRate"
     value="pricingService.discountRate(order)" />
```

| Part | Meaning | How to Read |
| --- | --- | --- |
| `name` | Writable target expression | Destination receiving the value |
| `value` | Evaluated expression | Value to assign |
| `flowScope` | Target scope | Variable lifecycle |
| `discountRate` | Variable name | New or existing variable |
| `pricingService.discountRate(order)` | Source expression | Calls a Spring bean to obtain the value |

**`name` is not always a plain string variable name.** It is an expression pointing to a writable location. Likewise, `value` is evaluated, not always a literal.

### 2.1. String Literals in SpEL

String values must be enclosed in single quotes inside expressions:

```xml
<set name="flowScope.orderStatus"
     value="'DRAFT'" />
```

If you write `value="DRAFT"`, the parser interprets `DRAFT` as a variable/property name to resolve, not as a string literal. This is a common mistake when assigning String statuses.

### 2.2. Numeric and Boolean Literals

```xml
<set name="flowScope.retryCount" value="0" />
<set name="flowScope.requiresReview" value="true" />
<set name="flowScope.maximumAttempts" value="3" />
```

Numeric and Boolean literals do not need quotes. When a value must bind to a specific type, the conversion service may participate; use appropriate Java types in the model rather than storing everything as strings.

### 2.3. Reading Variables and Writing Variables

You can use explicit scopes when reading:

```xml
<evaluate expression="auditService.describe(flowScope.order)" />
```

And writing:

```xml
<set name="flowScope.orderStatus" value="flowScope.order.status" />
```

In complex expressions, explicit scopes improve readability and reduce the risk of identically named variables shadowing each other. Avoid relying on implicit variable lookup order when multiple scopes could hold the same name.

## 3. Creating New Variables in Scope with set

General syntax:

```xml
<set name="scopeName.variableName"
     value="expression" />
```

Example creating an order summary after the user selects a cart:

```xml
<action-state id="calculateSummary">
    <set name="flowScope.summary"
         value="checkoutService.calculateSummary(flowScope.order)" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

`flowScope.summary` is created when the action runs. This variable can be read in subsequent states within the same flow execution.

### 3.1. Creating Variables in flowScope

`flowScope` fits when data must survive across multiple view-states:

```xml
<on-start>
    <set name="flowScope.startedAt"
         value="T(java.time.Instant).now()" />
    <set name="flowScope.orderStatus"
         value="'DRAFT'" />
</on-start>
```

The example uses SpEL's static type reference `T(...)`. If your parser or security configuration restricts static type access, generate the value via a Spring bean/factory instead. Do not store timestamps if business logic does not use them.

### 3.2. Creating Variables in viewScope

`viewScope` holds data tied to the current view-state:

```xml
<view-state id="choosePlan" view="registration/plans">
    <on-render>
        <set name="viewScope.availablePlans"
             value="planService.availablePlans()" />
    </on-render>
    <transition on="next" to="review" />
</view-state>
```

`availablePlans` serves the `choosePlan` view. Once leaving this view-state for another, the old view scope no longer holds flow-wide data. If `review` also needs that list, recompute it or store it in `flowScope` if a longer lifecycle is genuinely required.

### 3.3. Creating Variables in requestScope

`requestScope` is only for data within the current request:

```xml
<on-start>
    <set name="requestScope.requestMarker"
         value="'launch-request'" />
</on-start>
```

This example only illustrates the scope; `on-start` runs when the flow starts, so the marker is not preserved across subsequent requests. If you need a multi-step correlation ID, put it in flow scope or an appropriate logging context.

### 3.4. Assigning Notifications to flashScope

```xml
<transition on="saveDraft" to="review">
    <set name="flashScope.notice"
         value="'Draft has been updated'" />
</transition>
```

`flashScope` suits short-lived notices meant to display on the next render. It is unsuitable for business data that must persist across multiple steps or survive long pauses.

### 3.5. Creating Variables in conversationScope

```xml
<set name="conversationScope.checkoutContext"
     value="checkoutService.createContext(order)" />
```

`conversationScope` can share data between a parent flow and subflows within the same conversation. Use it when genuine coordination is needed; if only one flow needs the data, `flowScope` has a smaller, clearer boundary.

## 4. Assigning evaluate Results to a New Variable

`<evaluate>` executes an expression. When the expression returns a value, the `result` attribute specifies where to store it:

```xml
<evaluate expression="pricingService.quote(order)"
          result="flowScope.quote" />
```

Step-by-step execution:

1. Web Flow evaluates `pricingService.quote(order)`.
2. The service method returns a quote object.
3. Web Flow assigns the returned object to `flowScope.quote`.
4. Subsequent states can read `flowScope.quote` while the execution remains active.

### 4.1. Comparing set and evaluate result

| Syntax | Role | When to Use |
| --- | --- | --- |
| `<set name="flowScope.x" value="expression"/>` | Evaluates value and assigns | Assigning properties, literals, or simple expression results |
| `<evaluate expression="service.load()" result="flowScope.x"/>` | Runs action/expression and stores return value | Calling a service/action and storing the returned DTO |
| `<evaluate expression="order.recalculate()"/>` | Runs action without storing return value | Invoking a mutating method or intentional side effect |

The first two forms can accomplish the same thing in many cases. Choose `set` when the primary intent is **assignment**; choose `evaluate` when the primary intent is **executing an action** whose return value needs saving.

### 4.2. Storing a DTO Returned from a Service

```xml
<action-state id="loadQuote">
    <evaluate expression="quoteService.createQuote(flowScope.order)"
              result="flowScope.quote" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

If the service returns a non-null DTO, the typical action outcome is `success`. The navigation event `success` and the DTO data `quote` are two separate things: `result` stores the object, whereas the transition matches the action's event.

### 4.3. When an Expression Returns No Value

Do not specify `result` for a method that returns nothing. Example:

```xml
<evaluate expression="auditService.recordViewed(order)" />
```

If the method returns `void`, there is no result object to store. If the flow needs a result to branch on, design the service to return a meaningful DTO or enum instead of trying to capture a return value from a `void` method.

### 4.4. result Is Also a Target Expression

`result` is not restricted to a top-level field name. It can point to a scope variable or a writable property, depending on the expression parser and target writability:

```xml
<evaluate expression="pricingService.calculateTotal(order)"
          result="flowScope.order.total" />
```

However, when simply **changing a single property**, `<set>` is usually clearer in intent. Use `result` with a property path when the value truly comes from an action's return value and the target property has a valid setter.

## 5. Updating a Property on an Existing Object

Suppose the flow declared variable `order`:

```xml
<var name="order"
     class="com.example.checkout.OrderDraft" />
```

Web Flow instantiates the object per the flow definition. To update its status:

```xml
<set name="flowScope.order.status"
     value="'REVIEWED'" />
```

This operation mutates the `status` property on the `order` object. It **does not replace the entire `order` object** with a new instance.

### 5.1. Updating Multiple Properties

```xml
<set name="flowScope.order.customerName"
     value="requestParameters.customerName" />
<set name="flowScope.order.deliveryMethod"
     value="requestParameters.deliveryMethod" />
<set name="flowScope.order.status"
     value="'READY_FOR_REVIEW'" />
```

This is a syntax example; for real form data, use view-state model binding and validators rather than reading raw request parameters and assigning them directly. Request parameters are untrusted data.

### 5.2. Updating Nested Objects

If `order.shippingAddress` is already initialized:

```xml
<set name="flowScope.order.shippingAddress.postalCode"
     value="requestParameters.postalCode" />
```

The expression walks the property path:

```text
flowScope
  └── order
      └── shippingAddress
          └── postalCode
```

If `shippingAddress` is `null`, the parser cannot traverse further to set `postalCode`. Initialize the nested object first:

```xml
<set name="flowScope.order.shippingAddress"
     value="addressFactory.createEmptyAddress()" />
<set name="flowScope.order.shippingAddress.postalCode"
     value="requestParameters.postalCode" />
```

The factory/service is an application-provided Spring bean. In the domain model, constructors/factories should create objects in a valid state or explicitly represent an incomplete draft.

### 5.3. Updating List Elements

For an indexed collection:

```xml
<set name="flowScope.order.items[0].quantity"
     value="2" />
```

This example assumes `items` is non-empty and the first element has a writable `quantity` property. If the list lacks elements or the index is invalid, the expression will fail. Do not rely on assignment to auto-create collection elements.

### 5.4. Updating Map Values

For an object's property map:

```xml
<set name="flowScope.order.attributes['campaign']"
     value="'SPRING'" />
```

This example uses SpEL's indexer syntax. The `attributes` map must be initialized and support writable keys. When keys can come from users, enforce an allowlist and prevent arbitrary writes to sensitive attributes.

## 6. Replacing an Object Reference vs. Updating an Object in Place

This is a critical distinction when working with flow scopes.

Suppose `flowScope.order` currently points to object A.

**Updating a property:**

```xml
<set name="flowScope.order.status"
     value="'REVIEWED'" />
```

Object A remains the referenced instance; only its `status` property changes.

**Replacing the entire variable with object B:**

```xml
<set name="flowScope.order"
     value="orderFactory.createReplacement(order)" />
```

Now `flowScope.order` points to object B. If another variable still references A, that other variable continues holding object A. Assignment does not automatically update every reference pointing to the old object.

### 6.1. Reference Diagram

```mermaid
flowchart TD
    subgraph Before["Before replacement"]
      F1["flowScope.order"] --> A["Object A: OrderDraft"]
      R1["flowScope.previousOrder"] --> A
    end
    subgraph After["After assigning new object"]
      F2["flowScope.order"] --> B["Object B: OrderDraft"]
      R2["flowScope.previousOrder"] --> A2["Object A: OrderDraft"]
    end
```

If the goal is to modify a field, assign to the property path. If the goal is to create a replacement or copy, assign to the scope variable. Name variables clearly so readers do not confuse the two intents.

### 6.2. When Should You Replace the Object?

Reasonable cases include:

- Creating a fresh clean draft when the user restarts.
- Replacing an old DTO with a new result from a service.
- Constructing a new immutable value object to replace the old one.
- Replacing a previous search result with a fresh one.

Do not replace the entire object just to update one simple field, unless the domain model is designed as immutable and requires creating new instances.

## 7. Using evaluate to Call Object-Updating Methods

Not every update is a simple property assignment. A domain object may expose methods that enforce invariants:

```java
public class OrderDraft implements Serializable {
    private String status;
    private final List<OrderItem> items = new ArrayList<>();

    public void addItem(OrderItem item) {
        if (item == null) {
            throw new IllegalArgumentException("item is required");
        }
        items.add(item);
    }

    public void markReadyForReview() {
        if (items.isEmpty()) {
            throw new IllegalStateException("Order must contain an item");
        }
        this.status = "READY_FOR_REVIEW";
    }
}
```

Invoking methods via `evaluate`:

```xml
<evaluate expression="flowScope.order.addItem(flowScope.selectedItem)" />
<evaluate expression="flowScope.order.markReadyForReview()" />
```

How this differs from `set`:

- `set` is suited for assigning a value to a specific target location.
- `evaluate` is suited for calling a behavioral method, especially when the method checks invariants or coordinates internal object logic.
- If the method has external side effects (writing to a DB, sending email, charging payment), place it in a service with explicit transactions and idempotency.

Do not invoke mutating methods from expressions meant solely as conditional checks. Let the flow XML clearly show that it is an action.

## 8. Updating Data Inside Hooks and Transitions

`<set>` and `<evaluate>` can appear at many points in a flow definition. Execution timing affects both available data and variable lifecycles.

| Location | When It Runs | Example |
| --- | --- | --- |
| `<on-start>` | When the flow begins | Creating a draft or operation ID |
| `<on-entry>` | Each time a state is entered | Setting defaults for the state |
| `<on-render>` | Before rendering the view | Loading display lists |
| Inside `<transition>` | When the transition is selected | Updating model based on event |
| Inside `<action-state>` | When the engine executes the action-state | Generating quotes, calling services |
| `<on-exit>` | When leaving a state | Recording or cleaning up data by design |
| `<on-end>` | When the flow terminates | Appropriate cleanup/auditing |

Example:

```xml
<view-state id="editOrder" view="checkout/edit">
    <on-entry>
        <set name="flowScope.order.status"
             value="'EDITING'" />
    </on-entry>

    <on-render>
        <set name="viewScope.shippingMethods"
             value="shippingService.availableMethods(order)" />
    </on-render>

    <transition on="next" to="review">
        <set name="flowScope.order.status"
             value="'REVIEWED'" />
    </transition>
</view-state>
```

`on-entry` may re-run when the user navigates back to the state. `on-render` may run multiple times within the same state due to refreshes, re-renders after validation errors, or Ajax requests. Hence, avoid placing non-idempotent business writes in `on-render`.

## 9. Which Scope Fits a New Variable?

| Scope | Lifecycle | When to Use | Example |
| --- | --- | --- | --- |
| `requestScope` | Single flow request | Temporary value not needed after the request | `requestScope.requestLabel` |
| `flashScope` | Short-lived until next render per Web Flow rules | One-time notifications | `flashScope.notice` |
| `viewScope` | Current view-state | Data used only on that screen | `viewScope.availablePlans` |
| `flowScope` | Entire flow session | Drafts, choices, and multi-step results | `flowScope.order` |
| `conversationScope` | Entire conversation including parent/subflows | Context shared across related flows | `conversationScope.customerContext` |

### 9.1. Choosing a Scope by Questions

- Does the variable need to survive leaving the view-state? If not, `viewScope` may suffice.
- Is it needed across multiple steps in the same flow? Use `flowScope`.
- Must it be shared with a subflow in the same conversation? Consider `conversationScope`.
- Is it needed only for the current request? Use `requestScope`.
- Is it merely a post-action notification? Use `flashScope`.

### 9.2. Flow Variables vs. Dynamically Created Variables

Declaring a flow variable:

```xml
<var name="order"
     class="com.example.checkout.OrderDraft" />
```

`<var>` declares a flow variable whose lifecycle spans the flow session. This is a clear choice for core objects like `order` or `registration`.

Creating a variable dynamically with an expression:

```xml
<set name="flowScope.quote"
     value="quoteService.createQuote(order)" />
```

The second approach works well for data produced during execution. You do not need to declare every temporary variable with `<var>` in XML, though core variables with explicit contracts typically benefit from `<var>`.

### 9.3. Avoiding Name Collisions Across Multiple Scopes

Suppose both `flowScope.status` and `viewScope.status` exist simultaneously. If an expression writes only `status`, the result depends on the parser/context lookup order and active scope. That hurts readability.

Use:

```xml
<set name="flowScope.status" value="'DRAFT'" />
<set name="viewScope.status" value="'SHOWING_WARNING'" />
```

For variables read or written in important logic, explicit scope prefixes are the safe choice.

## 10. Form Binding and Updating Existing Objects

A `view-state` can bind fields directly onto an object in flow scope:

```xml
<var name="registration"
     class="com.example.registration.RegistrationDraft" />

<view-state id="enterDetails"
            view="registration/details"
            model="registration">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

Here Web Flow binding updates the **existing `registration` object**. There is no need to add `<set>` for each input when the model/binder already handles binding.

This differs from assigning a new variable:

```xml
<set name="flowScope.registration"
     value="registrationFactory.createFrom(requestParameters)" />
```

The second example creates a brand-new object from request data. It can bypass binder/validator behaviors built into `view-state`; do not use it as a substitute for standard binding without a clear reason.

### 10.1. Validation Before Transitioning States

Binding and validation should be configured in the `view-state` so errors display next to fields. If validation fails, the `next` transition is normally halted and the draft object stays in the current state for user correction.

### 10.2. Does Updating a Property with set Bypass Validation?

`<set>` is an expression assignment; **it does not automatically run full form validation**. If you directly assign `flowScope.order.total`, Web Flow does not automatically infer that domain total-amount rules must be checked.

For client-supplied values, validate at the service/domain layer before accepting them. Never use `set` to trust data from hidden fields or request parameters.

### 10.3. Back and Cancel

A `back` transition can disable validation if the goal is letting the user return:

```xml
<transition on="back"
            to="editOrder"
            validate="false" />
<transition on="cancel"
            to="cancelled"
            bind="false" />
```

`validate="false"` does not mean skipping binding entirely; `bind="false"` skips both binding and validation for that transition per Web Flow semantics. Choose based on whether recently entered edits should be preserved.

## 11. Safely Updating Collections and Object Graphs

When a flow holds an object graph with collections, expressions can update elements, provided you account for current state:

```xml
<set name="flowScope.order.items[0].quantity"
     value="requestParameters.quantity" />
```

Preconditions required:

- `order` is non-null.
- `items` is initialized.
- The collection has an element at index 0.
- The element has a writable `quantity` property.
- Conversion from the request value to a numeric type succeeds.
- The value lies within allowed business bounds.

If any condition fails, the expression can throw an error or assign invalid data. For complex forms, prefer model binding, validators, or domain methods such as `order.changeQuantity(itemId, quantity)`.

Domain method example:

```xml
<evaluate expression="flowScope.order.changeQuantity(
    flowScope.selectedItemId,
    flowScope.requestedQuantity)" />
```

The method can verify that the item belongs to the order, that quantity is positive, and that it stays within limits. This keeps invariants inside the domain model.

## 12. Assigning Data from Services: Keep a DTO or Update the Object?

Two patterns:

**Pattern A — Store a new DTO:**

```xml
<evaluate expression="pricingService.calculate(order)"
          result="flowScope.priceQuote" />
```

`priceQuote` is a separate calculation result. Use this when you want to retain a price/proposal snapshot for display or comparison.

**Pattern B — Service updates the existing object:**

```xml
<evaluate expression="orderPricingService.applyQuote(order)" />
```

The service fetches fresh data and mutates the `order` object per its contract. Use this when domain behavior actively modifies the aggregate.

### Comparison

| Question | Store New DTO | Update Existing Object |
| --- | --- | --- |
| Does the order reference change? | No, if DTO is separate | No, if mutated in place |
| Is a new result object created? | Yes | Not necessarily |
| Easy to retain quote history? | Can store multiple DTOs/versions | Requires separate versioning/auditing |
| Testing | Assert DTO and scope | Assert state after mutation |
| Risk | Old DTO can become stale | Mutable object is harder to trace if edited in many places |

Never assume a retained DTO is the final authoritative truth. At confirmation time, the service must recompute/re-verify required values according to business policy.

## 13. Common Errors When Assigning Variables and Updating Objects

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| New variable missing in subsequent state | Assigned to too-short request/view scope | Choose `flowScope` or the needed scope |
| String value treated as variable name | Forgot single quotes in SpEL | Use `value="'DRAFT'"` |
| Writing to object throws null error | Object or nested property uninitialized | Create objects via factory beforehand |
| Collection index does not exist | Empty list or out-of-bounds index | Check collection size, use domain methods |
| Replaced object, yet another variable retains old data | Replaced one variable's reference, not other references | Understand aliasing; update the right target |
| Property is not updated | Missing getter/setter or incompatible property access | Verify writable property and parser |
| Request data overwrites trusted values | Assigned raw request parameter without validation | Use binders/validators/services |
| Values lost on resume | Scope/repository/session expired | Check execution key and repository |
| Snapshot cannot be saved | Object in scope is not serializable | Store compact DTOs or IDs instead of resources |
| Service called multiple times | Called in `on-render`/`on-entry` or event replay | Move side effects to explicit action, add idempotency |
| Variable name collisions give unpredictable results | Same name in multiple scopes | Prefix scopes explicitly |
| Result is not assigned | Expression returns nothing or target is not writable | Check return type and setter |
| View model differs from expected flow object | Created new object instead of binding current model | Check `model` and reference assignments |

### 13.1. Nulls and Property Paths

A path like:

```text
flowScope.order.shippingAddress.postalCode
```

requires every link before the final property to exist. SpEL does not auto-instantiate `order` or `shippingAddress` when traversing a null path. Initialize objects beforehand or use a factory method returning a valid aggregate.

### 13.2. Type Conversion

If `quantity` is an `Integer` while the request parameter is a string, an appropriate conversion service is needed. For values like currency, dates, or enums, configure converters/formatters explicitly and validate domain bounds after conversion.

### 13.3. Method Invocation and Side Effects

Expressions can call methods. That does not mean every method should be called from arbitrary XML positions. Predicates in `decision-state` should be pure; `on-render` should favor reading data; write operations belong in transactional, idempotent actions/services.

## 14. Persistence, Serialization, and Execution Snapshots

Web Flow scopes can be persisted alongside the execution depending on the repository. Therefore, objects in scope must suit that storage lifecycle:

- DTOs/models should be serializable when required by the repository or session replication.
- Never store `EntityManager`, JDBC connections, file streams, or HTTP request/response objects directly.
- Do not store huge entity graphs merely to avoid re-querying.
- Avoid keeping sensitive information longer than necessary.
- Data that must survive session timeouts must be saved in business persistence.

### 14.1. Mutable Objects and Stale Snapshots

If executions are stored as snapshots, a browser tab can still hold a key to an earlier snapshot. On resume, the object graph is restored to that snapshot. Mutating one execution snapshot does not automatically update every other snapshot.

Therefore:

- Do not treat flow-scope objects as shared data across browser tabs.
- Do not rely on snapshots to solve business concurrency.
- Use optimistic locking/versioning or appropriate transactions if multiple executions can update the same record.
- Check permissions and latest state in the service before writing.

### 14.2. Scopes Do Not Replace a Database

`flowScope.order` is a draft serving the journey. If the order must persist after the flow finishes, the service must save it to the database. The flow can keep `orderId` or a receipt to navigate to the result page, while the database remains the durable source of truth.

## 15. Complete Example: Creating a Quote Variable and Updating the Draft

Requirements:

1. Initialize the draft when the flow starts.
2. User enters quantity.
3. Calculate a quote and save it in flow scope.
4. Mark the draft as reviewed.
5. Allow the user to go back and edit quantity.
6. Upon confirmation, the service re-validates and persists the order.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <set name="flowScope.order"
             value="orderFactory.createDraft()" />
        <set name="flowScope.order.status"
             value="'DRAFT'" />
    </on-start>

    <view-state id="editOrder"
                view="checkout/edit"
                model="order">
        <binder>
            <binding property="quantity" required="true" />
        </binder>
        <transition on="next" to="calculateQuote" />
        <transition on="cancel"
                    to="cancelled"
                    bind="false" />
    </view-state>

    <action-state id="calculateQuote">
        <evaluate expression="pricingService.calculate(order)"
                  result="flowScope.quote" />
        <transition on="success" to="reviewOrder" />
    </action-state>

    <view-state id="reviewOrder" view="checkout/review">
        <on-entry>
            <set name="flowScope.order.status"
                 value="'REVIEWED'" />
        </on-entry>

        <transition on="back"
                    to="editOrder"
                    validate="false">
            <set name="flowScope.order.status"
                 value="'DRAFT'" />
        </transition>

        <transition on="confirm" to="submitOrder" />
    </view-state>

    <action-state id="submitOrder">
        <evaluate expression="orderService.submit(order, quote)"
                  result="flowScope.receipt" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The beans `orderFactory`, `pricingService`, and `orderService` are application components to implement. `OrderDraft` and `Quote` must have types compatible with views, scopes, and the repository. The example illustrates syntax and responsibilities; the submit service must still re-verify prices, quantities, permissions, and idempotency.

### 15.1. Reading Results in the Review View

The `checkout/review` view can read `order` and `quote` via scope lookup:

```html
<section>
    <p>Status: <span>REVIEWED</span></p>
    <p>Quantity: <span>...</span></p>
    <p>Estimated price: <span>...</span></p>
</section>
```

The template engine needs to bind actual properties; the HTML snippet only illustrates display placeholders. Never send trusted totals to the browser and trust them back to create an order without recalculating/verifying server-side.

### 15.2. When the User Goes Back and Modifies Data

When the `back` event returns to `editOrder`, the `order` object remains the one held by the flow, yet the previous `quote` can become stale once `quantity` changes.

Two approaches exist:

- Always recompute the quote when passing through `calculateQuote`, as in the flow above.
- Maintain a flag/version to check whether the quote still matches the draft.

Never just update `order.quantity` and continue using an old `quote.total`. Dependent data must be recomputed or re-verified before submitting.

## 16. Testing Assignments and Updates

Tests should verify both the **value** and the **scope** holding it.

### 16.1. Testing a New Variable

Scenario:

1. Start the flow.
2. Advance to the quote-creation `action-state`.
3. Verify `flowScope.quote` exists.
4. Verify object type and properties.
5. Transition to the next `view-state` and confirm the view can read the quote.

### 16.2. Testing Updating an Existing Object

Scenario:

1. Create `flowScope.order`.
2. Keep a reference in the test context.
3. Execute `set name="flowScope.order.status"`.
4. Verify the `status` property changed.
5. Verify the `order` reference still points to the original object.

Conversely, when assigning a new object into `flowScope.order`, verify the reference changed and the previously referenced object was not mutated unintentionally.

### 16.3. Testing Scope Lifecycles

| Test | Expectation |
| --- | --- |
| Assign `flowScope.x` in `action-state` | Readable in the next `view-state` |
| Assign `viewScope.x` in `view-state` | Readable within that `view-state` |
| Leave `view-state` | Do not rely on old view scope for long-lived data |
| Assign `flashScope.notice` | Displayed during the valid flash window |
| Assign `requestScope.x` | Not expected to exist in a new request |
| Resume execution | Flow scope restores if execution/repository remains valid |
| End flow | Do not rely on flow scope as durable persistence |

### 16.4. Testing Expression Errors

Cases to test:

- Misspelled scope variable name.
- Nonexistent Spring bean.
- Nonexistent method or mismatched parameter types.
- Property without a setter.
- Null nested object.
- Invalid collection index.
- Value unconvertible to target type.
- Object in scope fails repository serialization requirements.

Do not test only the parser; exercise the actual flow path and states where the expressions execute.

## 17. Design Checklist

Before adding an assignment to flow XML:

1. Determine whether you are **creating a new variable**, **replacing a reference**, or **updating an existing object**.
2. Choose the scope matching the data lifecycle.
3. Use an explicit scope name in the target expression.
4. Use `<set>` for simple assignments; use `<evaluate result>` when executing a value-returning action.
5. Initialize nested objects and collections before writing properties/indices.
6. Prefer domain methods when invariants must be enforced instead of setting raw properties directly.
7. Never assign raw request parameters to sensitive properties without validation.
8. Avoid side effects in `decision-state` predicates or `on-render`.
9. Ensure objects satisfy serialization/snapshot policies.
10. Verify latest data and idempotency in services when performing business writes.

### Practice Questions

1. Where does `<set name="flowScope.quote" value="quoteService.create(order)"/>` create the variable, and how long does it survive?
2. What is the difference between `result="flowScope.quote"` and `name="flowScope.order.status"`?
3. When should `<evaluate>` be preferred over `<set>`?
4. Why must the string literal `DRAFT` be written as `'DRAFT'` in SpEL?
5. Under what circumstances can `flowScope.order.shippingAddress.postalCode` fail?
6. Does assigning a new object to `flowScope.order` update references held by other variables?
7. Why is `viewScope` unsuitable for a quote needed across multiple states?
8. How does binding a form to a model differ from creating a new object from request parameters?
9. Why does `<set>` not replace domain validation?
10. Why should payment-charging methods never be invoked in `on-render`?
11. What requirement must an object in flow scope satisfy when the repository takes snapshots?
12. If a user navigates back to edit quantity, why must the old quote be recalculated or version-checked?

## References

- [Spring Web Flow 3.0.2 Reference Guide — Actions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_actions)
- [Spring Web Flow 3.0.2 Reference Guide — Using Expression Language (EL)](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_using_expression_language_el)
- [Spring Web Flow 3.0.2 Reference Guide — Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_variable_scopes)
- [Spring Web Flow 3.0.2 Reference Guide — Flow Variables](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_variables)
- [Spring Web Flow 3.0.2 Reference Guide — Executing Actions](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_executing_actions)
- [Spring Framework Reference — Spring Expression Language](https://docs.spring.io/spring-framework/reference/core/expressions.html)

Examples use standard expression syntax from Spring Web Flow 3.x and SpEL. When applying them in a project, check your actual expression parser, conversion service, scope configuration, model property access, and execution repository serialization requirements.
