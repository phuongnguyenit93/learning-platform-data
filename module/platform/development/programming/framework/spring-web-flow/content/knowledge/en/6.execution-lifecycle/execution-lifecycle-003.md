# `on-entry` and State Entry Actions in Spring Web Flow

In a multi-step web process, certain tasks need to run **every time the user enters a specific step**: loading a fresh list of options, recalculating a preview, checking conditions to display a screen, or updating progress. Spring Web Flow provides the `<on-entry>` element to declare those actions directly inside the state rather than scattering navigation logic across Spring MVC controllers.

This lesson is part of the **Execution Lifecycle** chapter of the `SPRING_WEB_FLOW` module. We examine when state entry actions are triggered, how to store results in the right scope, the impact of returning to a state, the relationship with form binding/validation, and how to design actions that remain safe when a state is entered multiple times.

After completing this lesson, you will be able to:

- Explain **when** `<on-entry>` runs, especially when the flow advances, navigates back, or re-displays a form with errors.
- Use `<evaluate>` and `<set>` inside `<on-entry>` to prepare data before rendering a view.
- Distinguish `<on-entry>` from `<on-start>`, `<on-render>`, `<on-exit>`, `action-state`, and `transition`.
- Choose `viewScope` or `flowScope` accurately based on data lifetime.
- Control repeated service calls, exceptions, stale data, side effects, and multi-tab user interactions.
- Write test cases verifying execution counts and state initialization results.

## 1. What Is an Entry Action?

A **state** is the point where the user or system currently stands inside a flow execution. For a `view-state`, Web Flow usually renders a UI and pauses to wait for the next event. When a flow actually **enters** a state, the actions inside `<on-entry>` are invoked as part of entering that state.

For example, an order workflow has states `shipping`, `review`, and `completed`. Upon reaching `shipping`, the UI needs a list of shipping methods; upon reaching `review`, the system needs to compute a cost summary. Both tasks belong to the moment of **entering each state**.

```mermaid
flowchart LR
    A["Launch checkout"] --> B["on-start: load draft order"]
    B --> C["Enter state shipping"]
    C --> D["on-entry: load shipping methods"]
    D --> E["Render shipping view"]
    E -->|next| F["Enter state review"]
    F --> G["on-entry: calculate estimated price"]
    G --> H["Render review view"]
    H -->|back| C
    H -->|confirm| I["Confirm in service"]
    I --> J["End-state completed"]
```

Crucially, **entering a state** is different from **an HTTP request arriving at the server**. A state can be re-rendered due to input validation errors without an actual transition leaving and re-entering the state. Conversely, a single request can cause multiple internal state transitions within the flow, especially when passing through automated states. Therefore, do not infer how many times `<on-entry>` runs solely from the number of requests or the number of times a user sees a screen.

### Timing Rules

1. **Fresh launch:** Web Flow starts the flow, performs initialization, and enters the start state; `<on-entry>` of the start state is called.
2. **Moving to another state:** If an event moves the flow from `shipping` to `review`, Web Flow executes the entry actions of `review`.
3. **Returning to a previous state:** If a `back` event from `review` returns to `shipping`, `shipping` is entered again, so its `<on-entry>` actions run again.
4. **Staying in the same view-state:** A binding/validation error may re-render the view within the same state without performing a new state entry; do not rely on `<on-entry>` re-running in this case.
5. **Opening the launch URL again:** Creating a new flow execution triggers fresh entry actions for the new execution's start state, independent of previous executions.

For transitions pointing back to the current state itself, distinguish between the framework performing a true **re-entry** versus staying in the same state and re-rendering. How the transition is defined and how events are handled determine this behavior; verify with tests if business logic depends on action invocation counts.

## 2. Complete Example: Shipping Method Selection Step

Suppose a user opens `/checkout?orderId=42`, selects a shipping method, reviews the total amount, and confirms. The flow should load the draft order once at the start and refresh display data at each step.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Receive input when launching the flow -->
    <input name="orderId" type="java.lang.Long" required="true" />

    <!-- Model holding user selections across steps -->
    <var name="shippingForm" class="com.example.checkout.ShippingForm" />

    <on-start>
        <evaluate expression="orderService.requireEditableOrder(orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="shipping"
                view="checkout/shipping"
                model="shippingForm">
        <on-entry>
            <set name="flowScope.currentStep" value="1" />
            <evaluate expression="shippingService.findAvailableMethods(order.id)"
                      result="viewScope.shippingMethods" />
        </on-entry>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <on-entry>
            <set name="flowScope.currentStep" value="2" />
            <evaluate expression="pricingService.previewTotal(order.id, shippingForm.methodId)"
                      result="viewScope.pricePreview" />
        </on-entry>

        <transition on="back" to="shipping" />
        <transition on="confirm" to="completed">
            <evaluate expression="orderService.confirm(order.id, shippingForm.methodId)" />
        </transition>
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" view="checkout/cancelled" />
</flow>
```

`ShippingForm` and the methods `requireEditableOrder`, `findAvailableMethods`, `previewTotal`, and `confirm` are **illustrative application-defined APIs**, not built-in Spring Web Flow APIs. For real implementation, you must implement those beans and configure authorization, validation, error handling, and duplicate-execution protection on confirmation.

### Role of Each Section

| Declaration | When it runs | Data produced |
| --- | --- | --- |
| `<input name="orderId" ... />` | When the flow launches | Input `orderId` of type `Long` |
| `<var name="shippingForm" ... />` | When the flow session is created | Form model used across multiple states |
| `<on-start>` | When the flow starts | `flowScope.order` |
| `shipping/<on-entry>` | Each time `shipping` is entered | Current step, `viewScope.shippingMethods` |
| `review/<on-entry>` | Each time `review` is entered | Current step, `viewScope.pricePreview` |
| `<transition on="next" ... />` | When the `next` event is processed | State transition `shipping → review` |
| `<transition on="confirm" ... />` | When the `confirm` event is processed | Executes business logic and ends the flow |

Concrete walkthrough: the user enters `shipping`, selects express shipping, and clicks `next`; Web Flow binds `shippingForm.methodId`, then transitions to `review`, where `<on-entry>` invokes `pricingService.previewTotal` using the newly submitted choice. If the user clicks `back`, the flow returns to `shipping` and calls `findAvailableMethods` again; the `shippingForm` model can still retain the previous selection thanks to flow scope.

### Why Not Put Everything Into `<on-start>`?

The list of shipping methods may depend on order status, address, or shipping rules that change during the journey. The cost preview depends directly on the method the user just chose. Computing both at launch time would yield missing or stale data. `<on-entry>` allows loading data **at the exact moment it is needed**.

Conversely, if a piece of data is a shared journey-wide context that does not depend on a specific state, `<on-start>` is usually a better fit to avoid repeated service calls as the user moves forward and backward.

## 3. Writing Actions Inside `<on-entry>`

Actions can be written using Web Flow elements such as `<evaluate>` or `<set>`.

### `<evaluate>`: Calling a Business Bean and Capturing the Result

```xml
<on-entry>
    <evaluate expression="shippingService.findAvailableMethods(order.id)"
              result="viewScope.shippingMethods" />
</on-entry>
```

The expression invokes a method on an application bean and puts the result into view scope. Services should return data suitable for rendering, such as options with IDs and display names, rather than placing database sessions or infrastructure connections directly into the flow.

If the result must persist across multiple states, you can choose `flowScope`:

```xml
<on-entry>
    <evaluate expression="profileService.getContactDefaults(order.customerId)"
              result="flowScope.contactDefaults" />
</on-entry>
```

However, picking `flowScope` merely for convenience can unnecessarily extend data lifetimes. Weigh the actual usage duration.

### `<set>`: Updating a Simple Value

```xml
<on-entry>
    <set name="flowScope.currentStep" value="2" />
</on-entry>
```

This is a readable way to set a step index or status flag. The `value="2"` expression is evaluated using the configured expression language. When rules become complex, call a service method rather than cramming long conditionals into the `value` attribute.

### Multiple Actions and Dependent Data

```xml
<on-entry>
    <evaluate expression="shippingService.findAvailableMethods(order.id)"
              result="viewScope.shippingMethods" />
    <evaluate expression="shippingService.suggestDefaultMethod(shippingMethods)"
              result="viewScope.suggestedMethod" />
</on-entry>
```

Actions within the block run in declaration order, so a later action can use results produced by an earlier one. `suggestDefaultMethod` is an example application method. If an earlier step fails with an unhandled error, do not assume subsequent steps completed; flow error-handling logic should define recovery clearly.

## 4. How Does `on-entry` Relate to Other Lifecycle Hooks?

A flow has multiple places to attach actions. Picking the right hook prevents mixing responsibilities:

| Execution point | Trigger condition | Suitable work |
| --- | --- | --- |
| Flow `<on-start>` | When a new flow session starts | Loading flow-wide context, allocating models, validating launch inputs |
| State `<on-entry>` | When the flow enters the state | Loading screen data, computing previews, updating step indices |
| View-state `<on-render>` | When the view is rendered per Web Flow's lifecycle | Preparing data that must be refreshed on render |
| State `<on-exit>` | When the flow leaves the state | Cleaning up temporary state, work required before leaving the state |
| Action in `<transition>` | When that transition is selected | Handling event-triggered actions, such as saving changes |
| Flow `<on-end>` | When the flow session ends | Completing flow-level cleanup |

For example, an address selection form might use:

- `<on-entry>` to load the list of provinces/cities upon entering the state.
- `<on-render>` to prepare messages and display data whenever the form needs re-rendering.
- `<transition on="save">` to call a save service after binding/validation succeeds.
- `<on-exit>` to remove temporary data when the state actually exits.

Do not perform data persistence in `<on-entry>` just because an event was submitted in a state: re-entering the state via a `back` button could repeat that operation. Likewise, do not put all logic in `<on-render>`, as rendering can occur multiple times even without a state change.

### `<on-entry>` and `action-state`

A `view-state` can pause to wait for the user. An `action-state` typically executes actions and selects a transition based on the result, without requiring a user-submitted event at that `action-state`.

```xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityService.check(order.id)" />
    <transition on="eligible" to="shipping" />
    <transition on="ineligible" to="notEligible" />
</action-state>
```

If the goal is **checking a condition and branching**, an `action-state` or `decision-state` can be clearer than a `view-state` whose `<on-entry>` tries to redirect on its own. Use `<on-entry>` primarily to **prepare the state about to be used**; use transitions and routing states to express the flow's paths.

## 5. Scope Determines the Lifetime of Initialized Data

In Spring Web Flow, data initialized on state entry does not necessarily need to survive until the end of the flow.

| Scope | Lifetime / characteristics | Used in the example |
| --- | --- | --- |
| `requestScope` | Data for the single request being processed | Info needed only for one processing pass |
| `flashScope` | Short-lived data across framework-managed interaction/render points | Task success notifications |
| `viewScope` | Tied to the current view-state; not used to retain data after leaving the view-state | `shippingMethods`, `pricePreview` |
| `flowScope` | Persists across multiple states within a flow session | `order`, `shippingForm`, `currentStep` |
| `conversationScope` | Shared across the conversation containing related flow sessions | Shared context when parent/child flows exist |

`viewScope.shippingMethods` in `shipping` is only needed on that screen. Upon leaving `shipping` for `review`, `shipping`'s view scope is no longer the durable store for the journey. If the user later returns to `shipping`, Web Flow establishes the context for the new view-state entry and `<on-entry>` can reload the list.

`shippingForm` is declared with `<var>` at flow level to retain user selections across states. This lets the `review` screen read `methodId` even after the user has left the input view-state.

**Practical rule:** put reloadable display data in `viewScope`, and put data that genuinely must survive across steps in `flowScope`. Do not store large object graphs, credentials, or resources like database connections in flow scope because executions may need to save/restore state in a repository.

## 6. Combining Form Binding and Validation

`<on-entry>` runs when the flow **enters** a view-state. Form binding and validation relate to the phase when the user submits data/events from an active view-state.

Example of a simple JSP form:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label>
        Shipping method:
        <select name="methodId">
            <!-- Render options from shippingMethods -->
        </select>
    </label>
    <button type="submit" name="_eventId_next" value="1">
        Continue
    </button>
</form>
```

`shippingForm` must be a bean allowing binding to the `methodId` property. `shippingMethods` is the option collection loaded in the current state. `flowExecutionUrl` contains the routing information so the request resumes **the right execution**; `_eventId_next` signals the advance event. In Spring Security-integrated applications, the POST form must include a CSRF token matching the active security configuration.

The typical processing flow is:

1. Enter `shipping` → run `<on-entry>` → render form.
2. User chooses `methodId` and submits event `next`.
3. Web Flow processes the resume request, performing binding and validation as configured on the view-state.
4. If the data is valid and a transition is selected, the flow leaves `shipping`, enters `review`, and executes `review`'s entry actions.
5. If the data is invalid, the view may re-render within the current state; this case **does not necessarily cause `<on-entry>` to run again**.

Therefore, if rendering support data must also be refreshed when re-displaying an invalid form, consider `<on-render>` or an appropriate mechanism for preparing display data. Do not put side-effecting logic inside `<on-render>` because it may be invoked multiple times. If you choose to load display data in `<on-entry>`, specifically test the validation error case to ensure the view still has the required option lists.

### Avoid Losing User Data When Navigating Back

A common design mistake is resetting the form inside `<on-entry>`:

```xml
<!-- Example TO AVOID if the user is allowed to go back and edit choices -->
<on-entry>
    <evaluate expression="shippingForm.reset()" />
</on-entry>
```

When the user clicks `back` from `review`, `shipping` is re-entered and `reset()` wipes out their previously entered choice. Instead, initialize default form values **only when no choice exists yet**, or initialize once in `<on-start>`/`<var>`. Option lists and previews can be reloaded, while user input should be preserved according to business requirements.

## 7. Re-running Entry Actions: Safety and Performance

Users do not always walk a straight line from step 1 to the final step. They can go back, change selections, open another tab, or encounter errors. Every time the flow genuinely enters a state, `<on-entry>` can execute again.

For **read** actions like `findAvailableMethods`, re-running is usually acceptable and sometimes keeps data fresher. For **write** actions like `chargePayment()`, re-running can cause severe consequences.

| Action considered for entry | Assessment | Implementation guidance |
| --- | --- | --- |
| Load province/city list | Usually appropriate | Load into `viewScope`; consider caching if rarely changed |
| Calculate estimated cost | Appropriate if side-effect free | Recalculate from current choice, re-verify at checkout confirmation |
| Update step index | Usually appropriate | Use `<set>` into `flowScope` |
| Create a new draft every time the state is entered | Prone to duplicates | Initialize conditionally using a business identifier |
| Send confirmation email | Inappropriate | Invoke after controlled confirmation |
| Charge payment or finalize order | Inappropriate | Place in confirmation action's service with duplicate protection |

**Idempotency** means executing the same command multiple times produces no unintended extra effects beyond a single execution. For actions with unavoidable side effects, the service layer needs transaction management and idempotency/business keys; do not rely on assuming a user will enter a state only once.

For performance, if returning to a state repeatedly runs a heavy query, consider:

- Loading only the data genuinely needed for the screen.
- Time-bounded caching in the service for slowly changing catalogs.
- Reusing results already present in flow scope when validity is still guaranteed.
- Measuring action latency in slow states to identify queries needing optimization.

Never cache data affecting final decisions while skipping re-checks of permissions, pricing, or inventory at confirmation time.

## 8. Handling Errors That Occur Upon Entering a State

Errors in `<on-entry>` occur **before the state finishes preparing to render**. Distinguish expected business errors from unexpected technical failures.

| Error | Example | Desired handling |
| --- | --- | --- |
| Insufficient permissions | User is no longer allowed to view the order | Service denies access and application handles per security policy |
| Data no longer valid | Shipping method was discontinued | Route to a sensible selection step or display a clear message |
| Service temporarily unavailable | Network error fetching shipping rates | Show a retryable error message; do not continue with dummy data |
| Inconsistent computed data | Method ID does not belong to valid options | Ask user to re-select; also validate in service before confirming |
| Execution no longer exists | Old/expired key | Handle resume error, guide user to launch a new run |

**Do not assume an exception in `<on-entry>` automatically turns into an event handled by `on="error"` transitions.** An action throwing an exception can interrupt entering the state and requires Web Flow/MVC exception handling or an explicit branching design. To provide a concrete path for expected business errors, place the check in an `action-state` returning outcomes like `available`/`unavailable`, then transition to the appropriate view-state.

Example:

```xml
<action-state id="checkShippingOptions">
    <evaluate expression="shippingService.checkAvailability(order.id)" />
    <transition on="available" to="shipping" />
    <transition on="unavailable" to="shippingUnavailable" />
</action-state>
```

Here, `checkAvailability` is an example application-provided API returning an event result matching the transitions. This expresses branching conditions as part of the state machine, while `shipping`'s `<on-entry>` only prepares screen data when the user actually enters it.

If recovery from a transient error is needed, verify whether the current state was successfully entered, whether the execution can still be resumed, and whether scoped data remains consistent. Never blindly reuse an execution key if saving or restoring the execution failed.

## 9. `on-entry` in Subflows and Multiple Tabs

A parent flow can invoke a subflow to verify an address or gather extra details. When a new subflow session starts, it has its own states; whenever entering a subflow state, its entry actions operate within the **child flow context**.

```xml
<!-- view-state snippet inside child flow addressVerification -->
<view-state id="verifyAddress" view="address/verify">
    <on-entry>
        <evaluate expression="addressService.getSuggestions(addressId)"
                  result="viewScope.suggestions" />
    </on-entry>
    <transition on="verified" to="done" />
</view-state>
```

`addressId` must be supplied to the child flow per its input contract or appropriate context. `viewScope.suggestions` belongs to the child flow's view-state; it does not automatically appear in the parent flow's `flowScope`. To return confirmed data to the parent flow, define subflow outputs and mappings on the caller side.

Similarly, if a user opens **two independent executions** of the same flow in two tabs, each execution's `<on-entry>` must operate on its own context; forms must submit to their respective `flowExecutionUrl`. Do not store `currentStep` or form data in a shared HTTP session variable for all executions, as tabs can overwrite one another. If the user copies a URL containing the same execution key to another tab, the situation becomes **the same execution accessed from multiple tabs**, requiring consideration of concurrency policies, snapshots/repositories, and back/refresh handling.

## 10. Testing State Entry Behavior

Tests must verify not only that the right data is created, but also **how many times the action actually runs**. In Web Flow tests, use mock beans for services and flow/execution test utilities to launch, fire events, and inspect states/scopes. In Spring MVC integration tests, also verify URLs, events, form binding, and request security.

| Test case | Action | Expected outcome |
| --- | --- | --- |
| Enter start state | Launch `checkout` with `orderId=42` | `shipping` is entered; `findAvailableMethods` runs; `viewScope.shippingMethods` is populated |
| Transition state | From `shipping` send `next` with valid form | Enters `review`; runs `previewTotal`; updates `currentStep=2` |
| Return to state | From `review` send `back` | Re-enters `shipping`; `shipping` entry actions run again |
| Preserve form data | Choose method, go to review, then go back | `shippingForm.methodId` is preserved if flow is designed to keep the model |
| Invalid form | Send `next` with invalid methodId | Binding/validation fails; order is not confirmed and re-rendering the view is not treated as a new state entry |
| Exception loading list | Mock service throws error | Displays/routes per designed error mechanism; does not use dummy list |
| Multiple executions | Launch two runs with two orderIds | States and data do not mix |
| Send event with expired key | Resume invalid execution | Shows message/new launch link, does not finalize order |
| Intentional state re-entry | Transition genuinely re-enters the state | Count and confirm entry action runs for the new entry |

An easy debugging technique: log **flow ID, state ID, action ID, and correlation ID**; place a breakpoint inside `findAvailableMethods`. From the browser, launch → next → back → submit invalid form. Compare the method call count against the number of actual entries into `shipping`, rather than directly against the total HTTP request count.

Avoid logging live execution keys, passwords, tokens, personal data, or full form contents in production environments.

## 11. Exercise: Appointment Booking Wizard

Design an `appointment` flow with states `chooseTime`, `enterContact`, `review`, and `completed`.

1. Create a required input `serviceId` and use `<on-start>` to load a bookable service.
2. In `chooseTime/<on-entry>`, call a service to read available time slots and store them in `viewScope.availableSlots`.
3. In `enterContact/<on-entry>`, update `flowScope.currentStep` without resetting previously entered data if the user goes back.
4. In `review/<on-entry>`, compute a preview based on the time slot and contact info in the flow model.
5. Use form binding and validation, preserving the right execution URL when firing events.
6. Only when the user fires the confirmation event should you call the booking service; the service must verify the slot is still open and guard against duplicate requests.
7. Test going back two steps, submitting an invalid form, an expired execution, two parallel executions, and a temporary service failure.

**Self-check:**

- When going back from `review` to `chooseTime`, does `<on-entry>` run again? Why?
- Why is re-rendering an invalid form not sufficient to conclude a new state entry occurred?
- Which scopes should hold the slot list versus the user's selected slot?
- To persist a booking record, why should you not invoke the service inside `review`'s `<on-entry>`?
- When an exception occurs in an entry action, can you assume Web Flow automatically emits an `error` event?

## Key Takeaways

`<on-entry>` describes **actions when a flow enters a state**. It is well suited for loading screen data, computing previews, and updating wizard progress. When a user leaves a state and returns, entry actions can run again; when only re-rendering the current view due to form errors, do not assume they will re-run. Properly coordinating `<on-start>`, `<on-entry>`, `<on-render>`, events/transitions, and scopes keeps multi-step Spring Web Flow journeys clear, testable, and resilient to errors or repeated actions.
