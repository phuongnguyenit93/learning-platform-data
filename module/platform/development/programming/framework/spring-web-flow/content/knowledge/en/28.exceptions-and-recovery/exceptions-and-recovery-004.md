# Common Error Handling with Global Transitions

A multi-step web journey often has situations that need the same handling across multiple screens: the user selects **Cancel**, the business session has expired, the payment service is temporarily unavailable, or a notification requires returning to a safe step. If you duplicate the same `<transition>` into dozens of `view-state`s, changing the recovery policy requires updating many places and it is easy to miss a screen.

In **Spring Web Flow (SWF)**, `<global-transitions>` allows defining shared transitions at **a single flow's** level. When the current state cannot select a matching local transition, Web Flow can evaluate global transitions. This is a useful tool for standardizing navigation and recovery after **recognized error events**; additionally, Web Flow supports `on-exception` to route when an exception type is thrown during flow execution.

These two mechanisms are not the same. In particular, `on="error"` does not automatically catch all Java exceptions. This lesson focuses on designing, configuring, testing, and diagnosing **common error handling with global transitions** while preserving the business semantics of each state.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the scope and selection order between state-level transitions and global transitions.
2. Use `<global-transitions>` to handle `cancel`, `sessionExpired`, or `temporaryFailure` events across multiple steps.
3. Convert business errors from services/actions into clearly named events for centralized routing.
4. Distinguish `on="..."` from `on-exception="..."` and know when to use each approach.
5. Design states that display errors, allow retries, or terminate safely.
6. Use flow inheritance to share error policies across multiple flows when genuinely needed.
7. Test local transitions, global transitions, form validation, subflows, and errors occurring outside flow execution.

## 2. Where Do Global Transitions Fit in the Flow Model?

Suppose the `checkout` flow has three screens: `editOrder`, `reviewOrder`, and `temporaryError`. From any of those screens, the user can send the `cancel` event.

Without global transitions, each state must declare it individually:

```xml
<view-state id="editOrder">
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="reviewOrder">
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="temporaryError">
    <transition on="cancel" to="cancelled" />
</view-state>

<end-state id="cancelled" />
```

Using global transitions, we declare it at the flow level:

```xml
<global-transitions>
    <transition on="cancel" to="cancelled" />
</global-transitions>
```

Where appropriate, the shared definition allows states that can receive the `cancel` event to use the same path to `cancelled`. This reduces configuration duplication while clearly expressing the policy "users can cancel the journey from supported steps."

```mermaid
flowchart TD
    A["Current state receives event"] --> B{"Matching state-level transition?"}
    B -->|Yes| C["Execute local transition"]
    B -->|No| D{"Matching global transition?"}
    D -->|Yes| E["Execute global transition"]
    D -->|No| F["No available transition"]
    C --> G["Target state"]
    E --> G
```

According to the `Flow.getGlobalTransitionSet()` API, the global transition set is the **candidate set when no matching state-level transition exists**. Thus a global transition is a **flow-scoped fallback**, not an interceptor that always runs before every state. An `end-state` has already terminated execution and therefore no longer processes navigation events like a `view-state`.

### 2.1. Key Terminology

| Term | Meaning | Example |
| --- | --- | --- |
| Event ID | Event name used to select a transition | `cancel`, `temporaryFailure` |
| State transition | Transition defined inside a state | `<transition on="retry" to="submitOrder"/>` |
| Global transition | Transition declared in `<global-transitions>` of a flow | `<transition on="cancel" to="cancelled"/>` |
| Outcome | Result returned by an `end-state` or subflow | `cancelled`, `completed` |
| Exception | Java error occurring during execution | `PaymentGatewayUnavailableException` |
| Error view | State displaying messages/recovery options | `temporaryError` |

A `temporaryFailure` event can be an outcome **explicitly returned by an action**. Meanwhile, an exception is an error object that is **thrown**; it must be handled via another path if it has not been converted into an event.

## 3. Scope and Precedence

A global transition belongs to **a single flow definition**. It does not automatically take effect across all flows in the registry, all Spring MVC controllers, or the entire application.

### 3.1. Local Transitions Take Precedence

Example:

```xml
<view-state id="editOrder">
    <transition on="cancel" to="confirmCancellation" />
</view-state>

<view-state id="confirmCancellation">
    <transition on="yes" to="cancelled" />
    <transition on="no" to="editOrder" />
</view-state>

<end-state id="cancelled" />

<global-transitions>
    <transition on="cancel" to="cancelled" />
</global-transitions>
```

When `editOrder` receives `cancel`, the **local** transition takes the user to `confirmCancellation`. When another state lacks a local transition for `cancel` yet can receive that event, the **global** transition can take the user directly to `cancelled`.

This is useful when a few states require cancellation confirmation while other states are allowed to end immediately.

### 3.2. Applies Only When a Matching Event or Exception Occurs

`<global-transitions>` does not generate events on its own. If a form does not submit `_eventId_cancel`, the system will not trigger the `on="cancel"` global transition. Similarly, if an action returns `retryLater`, a global transition `on="temporaryFailure"` will not match.

### 3.3. Global Does Not Replace Conditional Checks

A transition can have its own conditions or actions. If the same event appears in multiple contexts but requires different business conditions, do not delete state-level logic just to consolidate everything into global. Let local transitions handle exceptions; promote only **truly shared policies** to the flow level.

## 4. Distinguish Three Error Sources

In practice, "the flow errored" can stem from very different situations:

| Situation | Example | Appropriate Handling |
| --- | --- | --- |
| Predictable business event | Cart expired, insufficient stock, payment gateway asks to retry | Action returns clearly named event; state/global transition decides the path |
| Exception thrown while flow is executing | Service throws `PaymentGatewayUnavailableException` | Catch exception in action and convert to event; or use `on-exception` intentionally |
| Error outside or before flow execution | Execution key URL does not exist, session/repository cannot restore | Handle at executor layer, Spring MVC/`FlowHandler`, HTTP error, or restart point |

A global transition `on="temporaryFailure"` **will not receive** an exception if the action has not caught and converted it into an event. Conversely, an `on-exception="..."` does not mean every failure or every form error message is caught.

## 5. Configure Global Transitions for Business Errors

Basic pattern:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- States, actions, and end-states go here. -->

    <global-transitions>
        <transition on="cancel" to="cancelled" />
        <transition on="temporaryFailure" to="temporaryError" />
    </global-transitions>
</flow>
```

Meaning:

- `on="cancel"`: handles the cancel event where no matching local transition exists.
- `on="temporaryFailure"`: handles a recoverable error event when an action/service explicitly returns this event.
- `to="cancelled"` and `to="temporaryError"`: reference **valid state IDs in the flow**.

The `temporaryError` target is typically a `view-state` showing retry instructions, while `cancelled` can be an `end-state` to terminate the journey.

If you mistype a target, e.g., `to="temporaryErrors"` when only `id="temporaryError"` exists, adding the global transition does not aid recovery; instead, it can trigger a state-resolution error. Ensure every target has a clear definition.

## 6. Complete Example: Checkout Flow with a Shared Error Policy

In this example, the user can edit the cart, review, place the order, and retry if the system experiences a temporary failure. Cancelling is a shared action; temporary failure is represented by the action as an event so the flow navigates to a recovery screen.

### 6.1. `checkout-flow.xml` Definition

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="cartId" type="long" required="true" />

    <on-start>
        <evaluate expression="checkoutService.createForm(cartId)"
                  result="flowScope.checkoutForm" />
    </on-start>

    <view-state id="editOrder" model="checkoutForm">
        <transition on="review" to="reviewOrder" />

        <!-- Form may still have input errors; cancel must still work. -->
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder">
        <transition on="submit" to="submitOrder" />
        <transition on="back" to="editOrder" />
    </view-state>

    <action-state id="submitOrder">
        <!-- Action returns String: success, stockChanged, or temporaryFailure. -->
        <evaluate expression="checkoutAction.submit(checkoutForm)" />

        <transition on="success" to="completed" />
        <transition on="stockChanged" to="reviewOrder" />
        <!-- temporaryFailure is handled via global-transitions. -->
    </action-state>

    <view-state id="temporaryError" view="checkout/temporaryError">
        <transition on="retry" to="submitOrder"
                    bind="false" validate="false" />
        <transition on="back" to="reviewOrder"
                    bind="false" validate="false" />
        <!-- cancel will be handled by global-transitions. -->
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />

    <global-transitions>
        <transition on="cancel" to="cancelled" />
        <transition on="temporaryFailure" to="temporaryError" />
    </global-transitions>
</flow>
```

This definition assumes the application has registered `checkoutService` and `checkoutAction` beans, views for the states exist, and the service always checks cart access permissions. The `editOrder` state has its own cancel transition so it can skip binding/validation when the form is invalid. At `reviewOrder` or `temporaryError`, the `cancel` event falls back to the global transition when no local transition shares that event.

### 6.2. Action Normalizing Errors into Events

An action class can call the service and convert business outcomes into published event names. Example:

```java
package com.example.checkout;

public final class CheckoutAction {

    private final CheckoutService checkoutService;

    public CheckoutAction(CheckoutService checkoutService) {
        this.checkoutService = checkoutService;
    }

    public String submit(CheckoutForm form) {
        try {
            // Service verifies permissions, inventory, and uses an idempotency key.
            checkoutService.placeOrder(form);
            return "success";
        } catch (StockChangedException ex) {
            // User needs to review the order details again.
            return "stockChanged";
        } catch (PaymentGatewayUnavailableException ex) {
            // Temporary failure: route via shared policy.
            return "temporaryFailure";
        }
    }
}
```

In `action-state`, Web Flow maps a `String` return value to an event ID of the same name. Thus `return "temporaryFailure"` enables the global transition `on="temporaryFailure"` to be selected if no matching local transition exists.

Not every Java exception should be turned into `temporaryFailure`. For example, a `NullPointerException` programming bug or data integrity error must be logged and handled by a dedicated policy rather than silently letting the user retry.

### 6.3. Progression During a Temporary Failure

```mermaid
flowchart TD
    A["editOrder"] -->|"review"| B["reviewOrder"]
    B -->|"submit"| C["submitOrder"]
    C -->|"success"| D["completed"]
    C -->|"stockChanged"| B
    C -->|"temporaryFailure<br/>global transition"| E["temporaryError"]
    E -->|"retry"| C
    E -->|"back"| B
    B -. "cancel: global" .-> F["cancelled"]
    E -. "cancel: global" .-> F
```

There is no state named `temporaryFailure`: that is an **event ID**. `temporaryError` is the **state ID** displaying the error. `completed` and `cancelled` are `end-state`s.

## 7. Form Validation Can Block Global Navigation

A common scenario: a user enters quantity `abc` instead of an integer, then clicks **Cancel**. If the cancel transition still requires binding and validation, the UI may keep showing a type-conversion error and prevent the user from leaving the form.

On a `view-state` with a model, explicitly define cancel behavior:

```xml
<view-state id="editOrder" model="checkoutForm">
    <transition on="review" to="reviewOrder" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

A global transition can also declare binding attributes for common cases if supported by the Web Flow schema and configuration in use, but when UX differs across forms, a state-level transition on the `view-state` makes that form's policy obvious to readers.

**Two cases to distinguish:**

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Click Cancel, `cancel` event fires, but view stays put | Binding/validation or transition action blocks transition | `bind`, `validate` settings, error messages |
| Click Cancel, but server never receives `cancel` event | Form did not send the proper parameter | Network request, `_eventId_cancel` name |

The presence of `<global-transitions>` does not guarantee that every request bypasses the current state's binding/validation rules.

## 8. Emitting Common Events from the UI

In standard HTML forms in Web Flow, events can be emitted using button names:

```html
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_review">
        Review
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

When clicking the Cancel button, Web Flow receives the `cancel` event ID. The display label "Hủy", "Cancel", or "Abbrechen" does not determine the event; the parameter name is what must match `on="cancel"`.

In a single-action form, a hidden parameter can also be used:

```html
<input type="hidden" name="_eventId" value="cancel" />
```

If the request carries no event parameter and the view does not emit an event, the global transition will not be invoked. When using Ajax or JavaScript-built requests, inspect the actual payload rather than relying only on the user click action.

## 9. `on-exception`: Transitioning to a Recovery State on Exception

Besides `on="eventName"`, Spring Web Flow supports `on-exception` criteria on certain transitions. One intentional use is routing a known exception to a retry-guidance screen:

```xml
<global-transitions>
    <transition
        on-exception="com.example.checkout.PaymentGatewayUnavailableException"
        to="temporaryError" />
</global-transitions>
```

Unlike `on="temporaryFailure"`, this configuration targets an **exception type** rather than an event string returned by an action. It is evaluated within the error-handling mechanism of an **active flow execution**. The target `temporaryError` must still be a valid state in the flow.

### 9.1. Two Interchangeable Strategies

| Aspect | Action Catches Error and Returns Event | Global `on-exception` |
| --- | --- | --- |
| Navigation input | String/Event returned by action | Exception type |
| Example | `temporaryFailure` | `PaymentGatewayUnavailableException` |
| Where error converts to business meaning | Inside action/service adapter | Inside error transition definition |
| When appropriate | Predictable errors needing messages and business decisions | Clearly classified exceptions with policy routing to a common state |
| Risk | Catching too broadly hides programming bugs | Catching too broadly loses root cause or creates loops |

You do not need to use **both** for the same error just to "feel safer." Pick one clear control path and test it. For many predictable business errors, **catching in the action and returning an event** is usually easier to control and test.

### 9.2. Do Not Use `java.lang.Exception` as a Default Solution

The following example should generally **not** be used in production:

```xml
<global-transitions>
    <transition on-exception="java.lang.Exception"
                to="temporaryError" />
</global-transitions>
```

It can sweep data errors, programming bugs, and unrecoverable situations into a single "Try again" screen, creating infinite loops or hiding defects that need fixing. Choose only exception classes that genuinely represent an error kind with a valid user recovery path.

### 9.3. Exceptions Can Occur in Multiple Phases

For instance, an exception thrown while starting a flow when there is not yet a current state requires more careful handling than an exception thrown from an action in an established state. Every error-handling branch must leave the execution in a consistent state. Never assume all exceptions, including repository/execution-restoration errors, are handled by global transitions.

## 10. Global Transitions and `FlowExecutionExceptionHandler`

Spring Web Flow also provides the `FlowExecutionExceptionHandler` interface for errors occurring while a flow execution is active. A handler can be registered via `<exception-handler bean="..."/>` in scopes supported by the schema.

Example declaration on a state:

```xml
<action-state id="submitOrder">
    <evaluate expression="checkoutAction.submit(checkoutForm)" />
    <transition on="success" to="completed" />
    <exception-handler bean="checkoutExceptionHandler" />
</action-state>
```

The `checkoutExceptionHandler` bean must implement Web Flow's interface properly. This is an **advanced mechanism**, not a simple shortcut for making an error page. Per framework documentation, custom handlers must manage moving the execution to a consistent state; mishandling it can leave the flow unable to proceed.

For the "temporary payment error → retry screen" problem, the usual order of preference is:

1. Service/action turns predictable errors into **business events**.
2. Use local or global `on="..."` transitions to navigate.
3. When genuinely appropriate, use `on-exception` for a specific exception class.
4. Use a custom `FlowExecutionExceptionHandler` only when low-level control is required with full lifecycle tests.

## 11. Cannot Catch Errors Outside Flow Execution Scope

A global transition only works when Web Flow has enough context to process a transition within the flow.

Examples:

- The browser sends a stale **execution key**; the repository cannot restore the execution.
- The user visits an invalid flow URL or an unregistered flow ID.
- An error occurs in a security filter or HTTP routing before Web Flow is invoked.
- The HTTP session expired, leaving no data needed for recovery.

These cases can be handled via Web Flow/MVC exception mechanisms, a custom `FlowHandler`, or a page guiding the user to restart the journey. `FlowHandler.handleException(...)` targets flow exceptions not handled by Web Flow and can redirect the user to an appropriate error URL.

**Do not create an illusion of recovery:** If the execution no longer exists, rendering `temporaryError` inside the old execution may not be possible. Provide a way to start a new execution and restore durably persisted business data from the service/database where appropriate.

## 12. Global Transitions Do Not Automatically Guarantee Safe Retries

In the checkout flow, the user sees a connection error when clicking Place Order. They choose `retry` from `temporaryError`. There are at least two possibilities:

1. The transaction truly failed before writing the result.
2. The transaction succeeded, but the response was lost, making the client think it failed.

Simply re-running `checkoutService.placeOrder(...)` without safeguards can create **two orders or two payment charges**.

Therefore, a retry state must coordinate with the service:

```java
public PlaceResult placeOrder(
        Long cartId, String idempotencyKey) {
    // Business intent: use idempotencyKey to look up a previously
    // processed outcome before executing a new transaction.
    return checkoutService.placeIdempotently(
            cartId, idempotencyKey);
}
```

`idempotencyKey` in the example is a stable request key controlled/verified by the server. Exact design depends on the payment gateway and database; callbacks or global transitions do not supply this mechanism automatically.

Good recovery also requires:

- Attempt caps and backoff policies when service errors repeat.
- Retrying only operations that can safely execute again.
- Distinguishing errors requiring user data edits from retryable infrastructure failures.
- Storing necessary business state outside `flowScope` if resuming after session loss is needed.
- Never exposing stack traces, secret keys, or sensitive data on error pages.

## 13. Sharing Common Policies Across Multiple Flows

Each flow has its own `<global-transitions>`. If multiple flows need the same `cancel` and `temporaryFailure` policies, **flow inheritance** can share common configuration. This is optional; not every flow needs inheritance.

### 13.1. Defining a Parent Flow Template

Example `common-error-policy-flow.xml`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">

    <view-state id="temporaryError"
                view="/WEB-INF/flows/common/temporaryError.jsp"/>

    <end-state id="cancelled" />

    <global-transitions>
        <transition on="cancel" to="cancelled" />
        <transition on="temporaryFailure" to="temporaryError" />
    </global-transitions>
</flow>
```

This is a design example: the view uses an absolute path so child flows in other directories do not misresolve relative paths.

### 13.2. Child Flow Inheriting via `parent`

Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="common-error-policy">

    <view-state id="editProfile">
        <transition on="continue" to="reviewProfile" />
    </view-state>

    <view-state id="reviewProfile">
        <transition on="save" to="saveProfile" />
    </view-state>

    <action-state id="saveProfile">
        <evaluate expression="profileAction.save()" />
        <transition on="success" to="profileSaved" />
    </action-state>

    <end-state id="profileSaved" />
</flow>
```

For inheritance to work, `common-error-policy` must be registered in `FlowDefinitionRegistry` under that exact ID. The name in `parent` is not resolved automatically by bean name or Java package name.

### 13.3. Limitations of Inheritance

- Inherited contents are **merged** according to Web Flow rules; do not assume every child element arbitrarily overrides the parent like Java class inheritance.
- Global transition targets must exist **in the resulting merged flow**.
- View/resource paths in shared templates should resolve consistently; relative paths often break when child flows sit in different directories.
- An email-change journey might want `cancel` to return to settings instead of ending the entire flow. When policies differ, use appropriate local transitions or another template rather than forcing one policy on everything.
- Test both inheriting and non-inheriting flows to verify actual effective scope.

## 14. Subflows: Parent Globals Do Not Automatically Replace Child Globals

A parent `checkout` flow may invoke a `select-shipping` subflow. A subflow is a separate flow definition with its own states and outcomes:

```xml
<!-- Inside checkout (parent) flow. -->
<subflow-state id="chooseShipping"
               subflow="select-shipping">
    <input name="cartId" value="flowScope.cartId" />
    <transition on="selected" to="reviewOrder" />
    <transition on="cancelled" to="editOrder" />
</subflow-state>
```

If the user submits `cancel` **while on a subflow view**, the transition must be handled within the child flow's context. A parent global transition should not be mistaken for a global HTTP rule automatically covering every child flow state.

Suppose the child flow declares:

```xml
<end-state id="cancelled" />

<global-transitions>
    <transition on="cancel" to="cancelled" />
</global-transitions>
```

The child flow ends with the `cancelled` outcome; when control returns to the parent, `<subflow-state>` emits the `cancelled` event for the parent to handle and transitions to `editOrder`.

```mermaid
flowchart LR
    P["checkout: chooseShipping"] --> S["select-shipping: form"]
    S -->|"cancel event"| G["select-shipping global"]
    G --> E["Child end-state cancelled"]
    E -->|"outcome cancelled"| P
    P --> R["checkout: editOrder"]
```

**Common pitfall:** the `cancel` event inside the child form and the `cancelled` outcome emitted by the child's end-state are **two different names**. The parent's global `on="cancel"` does not automatically handle the `cancelled` outcome. To change parent behavior, check the transitions on `subflow-state` or the appropriate flow-wide policy in the parent.

If the child flow hits an exception and transitions to an error end-state, the parent flow must also have a transition for that **error outcome** if it wants to continue. Having a global transition in the child does not automatically provide a valid path in the parent.

## 15. Use Global Transitions for Identifiable Errors, Not All Errors

Consider these incident groups:

| Incident Type | Can Use Global Transition? | Notes |
| --- | --- | --- |
| User cancels across multiple views | Yes, with `cancel` event | Watch bind/validate on views with models |
| Journey expired per service decision | Yes, with `businessExpired` event | Route to recovery screen or appropriate end-state |
| Payment gateway unavailable | Yes, after action converts to `temporaryFailure` or with specific exception type | Retry must be safe and avoid double charging |
| Malformed form input | Usually handled right on the view | Preserve input data and display validation errors |
| Lost access permission to resource | Can route once classified, but service/security must enforce access | Never let global transitions turn access errors into success |
| Programming bug like `NullPointerException` | Should not broadly route to retry | Must log, report system error, and fix root cause |
| Unable to restore flow execution | Do not rely on global transitions | Handle at executor/MVC layer and suggest restarting |

A clean error policy has just a few **semantically clear** events. Avoid creating one catch-all `error` event for everything: when you cannot tell if an error came from form input, inventory, network, or authorization, picking the right recovery UX is very difficult.

## 16. Avoid Loops in Error-Handling States

A dangerous design mistake:

```xml
<view-state id="temporaryError">
    <on-entry>
        <!-- Method may throw the same exception again. -->
        <evaluate expression="remoteService.retryImmediately()" />
    </on-entry>
</view-state>

<global-transitions>
    <transition on-exception="com.example.RemoteTimeoutException"
                to="temporaryError" />
</global-transitions>
```

If `remoteService.retryImmediately()` repeatedly throws `RemoteTimeoutException`, the flow can loop back to the error state without allowing user intervention.

A better approach is for the error state only to **display status and choices**:

```xml
<view-state id="temporaryError"
            view="common/temporaryError">
    <transition on="retry" to="retryOperation"
                bind="false" validate="false" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

The service at `retryOperation` is responsible for capping retries and preventing duplicate side effects. Consider explicit transitions on the error state so readers clearly see all available options, even when `cancel` also appears in global transitions.

## 17. Displaying Error Messages to the User

A global transition only handles **navigation**; it does not generate helpful messages automatically. When an action catches an exception and converts it into an event, it can add a message to `MessageContext`:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public String submit(
        CheckoutForm form,
        MessageContext messages) {
    try {
        checkoutService.placeOrder(form);
        return "success";
    } catch (PaymentGatewayUnavailableException ex) {
        messages.addMessage(new MessageBuilder()
                .error()
                .code("checkout.payment.temporarilyUnavailable")
                .defaultText("Payment service is busy. Please try again.")
                .build());
        return "temporaryFailure";
    }
}
```

In XML, pass `messageContext` when invoking the action:

```xml
<action-state id="submitOrder">
    <evaluate
        expression="checkoutAction.submit(checkoutForm, messageContext)" />
    <transition on="success" to="completed" />
    <!-- temporaryFailure is handled by global transition. -->
</action-state>
```

The example above is a **MessageContext-passing variant** of the action in section 6; do not mix two `submit` signatures in the same configuration without aligning Java and XML.

The `temporaryError` view must configure how messages are rendered according to the view technology (JSP, Thymeleaf, JSF). For multilingual systems, the key `checkout.payment.temporarilyUnavailable` can be resolved via a Spring `MessageSource`.

Never pass raw exception messages or stack traces to the user. User-facing messages should describe **what to do next**, while technical logs capture flow ID, state ID, exception class, and correlation ID for investigation.

## 18. Testing Global Transitions with Flow Execution Tests

Spring Web Flow provides test utilities such as `AbstractXmlFlowExecutionTests` and `MockExternalContext`. Tests should load the actual flow XML, mock invoked beans/actions, start the flow, and send events.

### 18.1. Minimum Cases to Cover

| Case | Event / Condition | Expected Result |
| --- | --- | --- |
| Cancel from `reviewOrder` | `cancel` | Global routes to end-state `cancelled` |
| Cancel from `temporaryError` | `cancel` | Global routes to `cancelled` |
| Cancel from `editOrder` with invalid form | `cancel` | Local `bind="false"`, `validate="false"` allows termination |
| Event only on current state | `review` from `editOrder` | Local transition to `reviewOrder` |
| Local shares event name with global | `cancel` on state requiring cancellation confirmation | State-level transition takes precedence |
| Temporary business error | Action returns `temporaryFailure` | Goes to `temporaryError` view |
| Inventory changed | Action returns `stockChanged` | Goes to `reviewOrder` via local transition |
| Action succeeds | Action returns `success` | Goes to `completed` |
| Action throws classified exception | `PaymentGatewayUnavailableException` with matching global `on-exception` | Goes to error state and execution stays consistent |
| Action throws other exception | `NullPointerException` | Not defaulted to retry error |
| Subflow cancels | Child ends `cancelled` | Parent receives correct outcome and transitions back |
| Execution key lost | Repository cannot restore | Out-of-flow layer returns appropriate handling/restart point |

### 18.2. Test Skeleton Example for Cancel Event

```java
// Inside a test extending AbstractXmlFlowExecutionTests.
// Fixture must load checkout-flow.xml and mock checkoutService.
public void testCancelFromReviewUsesGlobalTransition() {
    MutableAttributeMap input = new LocalAttributeMap();
    input.put("cartId", 42L);

    startFlow(input, new MockExternalContext());
    assertCurrentStateEquals("editOrder");

    signalEvent("review");
    assertCurrentStateEquals("reviewOrder");

    signalEvent("cancel");
    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("cancelled");
}
```

This is an illustrative skeleton; import APIs, configure resources, and set up mocks matching your test library version. Some tests must also supply valid model data so the `review` event passes binding/validation.

### 18.3. Dedicated Test for Exception Transitions

In tests covering `on-exception` configuration:

1. Have the action throw the exact configured exception.
2. Verify the flow reaches `temporaryError`.
3. From `temporaryError`, emit `back` or `cancel` and verify the next state.
4. Have the action throw a **different exception type** to ensure the configuration does not swallow all errors.
5. Trigger an exception before the flow has a state if the system has that risk branch; verify handling does not corrupt the execution.

Testing is especially important for exception transitions because an error state must **actually be renderable and able to continue or terminate**, not merely referenced by the right ID.

## 19. Debugging When a Global Transition Does Not Fire

Before editing XML, check in this order:

1. **Flow ID:** Which flow is the request inside? Is `<global-transitions>` inside that exact flow?
2. **State ID:** What is the current state? Is a local transition for the same event taking precedence?
3. **Event ID:** Did the form send `_eventId_cancel`, or did the action actually return `temporaryFailure`?
4. **Validation:** Is a model-backed view holding the request back due to a bind/validate error?
5. **Transition criteria:** Does global `on` or `on-exception` match the actual event/exception type?
6. **Target:** Does the state in `to` exist and can its view/action load?
7. **Flow inheritance:** Does the flow actually inherit the common policy and register the right parent ID?
8. **Subflow:** Is the event being processed inside a child flow or has the outcome returned to the parent flow?
9. **Execution lifetime:** Did the exception occur while the execution was active or right during repository restoration?

To view detailed logs in development:

```properties
logging.level.org.springframework.webflow=DEBUG
```

Log output varies by version. When gathering diagnostic info, prioritize **flow/state/event IDs**, exception class names, and correlation IDs; do not log sensitive form data.

### 19.1. Common Mistakes

| Mistake | Consequence |
| --- | --- |
| Placing `<global-transitions>` inside a `view-state` | Invalid location in flow XML schema |
| Using `on="exception"` expecting to catch Java exceptions | No event is auto-generated with that name |
| Pointing `to` at a view name instead of a state ID | Target state cannot be resolved |
| Forgetting to send event from form | No transition is triggered |
| Assuming global always runs before local | Misunderstands precedence, causing unpredictable branches |
| Applying global `cancel` while overlooking bind/validate on forms | Can block cancellation when form has errors |
| Catching all `Exception`s and routing to retry | Hides severe bugs and can cause loops |
| Using parent globals to handle child views directly | Violates flow and outcome boundaries |
| Retrying payment actions without idempotency | Risks recording duplicate transactions |
| Expecting global transitions to handle expired execution keys | Flow may not even be restored to navigate |

## 20. Practice Exercise

Design an `account-upgrade` flow with these states:

- `editPlan`: user selects a new plan.
- `reviewPlan`: confirms details.
- `applyUpgrade`: action calls the upgrade service.
- `temporaryError`: displays a retryable system error.
- `upgradeCompleted` and `cancelled`: two end-states.

Requirements:

1. Define global transitions `cancel → cancelled` and `temporaryFailure → temporaryError`.
2. `editPlan` is a model-backed form; add a local `cancel` transition so cancelling works even when the form has type errors.
3. Action `applyUpgrade` returns `success`, `notEligible`, or `temporaryFailure`; `notEligible` must return to `reviewPlan` with a message.
4. Provide a `retry` event on `temporaryError`, while the service enforces duplicate-upgrade prevention.
5. Add an `on-exception` variant catching only `UpgradeGatewayTimeoutException`, and compare it with catching in the action and returning an event.
6. Describe how to invoke `account-upgrade` inside a parent flow; handle the `cancelled` outcome without confusing it with the `cancel` event.
7. Write at least five tests: global cancel, local cancel during validation error, temporary failure, business rejection, and successful retry.

**Self-check questions:** If the service throws `NullPointerException`, does global `on="temporaryFailure"` run automatically? If the flow lost its execution key, can it still reach `temporaryError` via a global transition? If state `reviewPlan` has a local `on="cancel"` to ask for confirmation, which transition gets selected?

## 21. Conclusion and Design Checklist

- Declare `<global-transitions>` at the **flow** level for events/exceptions with shared navigation policies.
- When an event fires, Web Flow prioritizes **state-level** transitions; globals are evaluated when no matching state-level transition exists.
- `on="temporaryFailure"` matches an **event**, not Java exceptions automatically. To use `on-exception`, pick a **specific exception type** and test the handling mechanism.
- For predictable business errors, it is usually best to **catch errors in action/service adapter → return clear event → handle via transition**.
- A form with binding/validation can block Cancel; declare `bind="false" validate="false"` when appropriate and test with invalid input.
- A parent flow's globals do not automatically override a subflow's navigation policy; track **events**, **outcomes**, and **state IDs** at each level.
- Exceptions occurring before an execution can be restored need out-of-flow handling, such as `FlowHandler.handleException` or MVC-layer handlers.
- An error screen truly "recovers" only when it offers a valid action, preserves enough data to proceed, and avoids duplicate side effects.

### References

- [Spring Web Flow Reference Guide 3.0.x — Global Transitions](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_global_transitions)
- [Spring Web Flow Reference Guide 3.0.x — Handling Exceptions in Actions](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_handling_exceptions)
- [Spring Web Flow Reference Guide 3.0.x — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_flow_inheritance)
- [`Flow` Javadoc — `getGlobalTransitionSet()`](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/Flow.html)
- [`FlowExecutionExceptionHandler` Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/FlowExecutionExceptionHandler.html)
- [`FlowHandler` Javadoc — `handleException`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/FlowHandler.html)
