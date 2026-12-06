# Transition `on-exception` at the Appropriate Scope

In **Spring Web Flow**, a web journey typically passes through multiple screens and automated processing steps: the user enters details, confirms, the system calls business services, and then displays the result. Those steps are modeled using **states, events, transitions, and subflows**, rather than scattering navigation logic across many Spring MVC controllers. When an action raises an exception, the flow must decide whether it can recover at the current step, transition to an error screen, or let application infrastructure handle it.

Spring Web Flow lets you declare **exception-based transitions** using the `on-exception` attribute. The focus of this lesson in the **Exceptions and Recovery** chapter is choosing the **appropriate scope for placing transitions**: placing it near the state where an error can occur when the error only makes sense for that step, versus using flow-wide transitions when multiple states share a fallback path.

A sound configuration must distinguish Java exceptions from business events, avoid masking program bugs, preserve proper data across scopes, support safe retries, and be tested at both the flow execution and HTTP integration levels.

## 1. Distinguish Business Events from Exceptions

Suppose a checkout flow has these outcomes:

- The customer pays successfully: the action returns event `charged`.
- The bank declines the card under business rules: the action returns event `declined` so the customer can update the payment method.
- The payment gateway temporarily disconnects: the service throws `PaymentGatewayUnavailableException`.
- The application hits an unexpected programming bug, such as `NullPointerException`.

These are distinct cases:

| Situation | Outcome Type | Usually Appropriate Navigation |
| --- | --- | --- |
| Payment succeeded | Event `charged` | Transition `on="charged"` to confirmation step |
| Card declined | Event `declined` | Transition `on="declined"` back to entry screen |
| Payment gateway unavailable | Classified technical exception | Transition `on-exception="...PaymentGatewayUnavailableException"` to recovery screen |
| Unanticipated program bug | Unexpected exception | Log, monitor, and handle safely; do not fake a success result |

**`on="..."` matches events, whereas `on-exception="..."` matches exceptions.** An exception does not automatically turn into an event with ID `error`, `failed`, or `declined`. Conversely, if an action catches an exception and explicitly returns `new Event(this, "failed")`, the flow sees an **event**; an `on-exception` transition will not trigger for an exception already completely handled.

```mermaid
flowchart TD
    A["action-state: chargePayment"] --> B{"Action outcome"}
    B -->|"Event charged"| C["transition on=charged"]
    B -->|"Event declined"| D["transition on=declined"]
    B -->|"Throws GatewayUnavailableException"| E["transition on-exception"]
    B -->|"Unhandled exception"| F["Other exception handling mechanism"]
    C --> G["completed"]
    D --> H["editPayment"]
    E --> I["paymentUnavailable"]
```

Choose the representation based on business semantics. **Expected outcomes** such as out-of-stock, invalid coupon, or payment declined are usually clearer as events. **Infrastructure failures** such as service outages may fit classified exceptions and recovery transitions.

## 2. Exception-Based Transition Syntax

Example of a state calling a payment gateway:

```xml
<action-state id="chargePayment">
    <evaluate expression="paymentAction.charge(flowScope.checkout)" />

    <transition on="charged" to="completed" />
    <transition on="declined" to="editPayment" />

    <transition
        on-exception="com.example.checkout.PaymentGatewayUnavailableException"
        to="paymentUnavailable" />
</action-state>
```

Key elements:

| Element | Meaning |
| --- | --- |
| `<action-state id="chargePayment">` | State that executes logic without rendering a screen |
| `<evaluate expression="..."/>` | Invokes an action or service via Web Flow's expression system |
| `<transition on="charged".../>` | Transitions on an event returned by the action |
| `<transition on-exception="..."/>` | Transitions when a matching exception is caught and matched by the flow mechanism |
| `to="paymentUnavailable"` | Target state within the same flow definition |

The value of `on-exception` is usually the **fully qualified Java exception class name**. For example, using an application-defined exception: `com.example.checkout.PaymentGatewayUnavailableException`. That class must exist on the classpath and match the actual exception emerging from the action call.

Key point to remember: **`on-exception` is not a Java `catch` in the service layer and does not replace transaction handling.** It defines a navigation branch in Web Flow for a matching exception at a phase where the engine can handle it.

## 3. Local Scope: Place Exception Transitions on the Relevant State

When an error has meaning **specific to a single step**, place the transition directly inside that state. For example, an unavailable payment gateway should lead to a payment-retry screen, whereas an error accessing an address verification service may need to return to the address selection step.

```xml
<action-state id="verifyAddress">
    <evaluate expression="addressAction.verify(flowScope.deliveryAddress)" />
    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="editAddress" />
    <transition
        on-exception="com.example.checkout.AddressProviderUnavailableException"
        to="addressServiceUnavailable" />
</action-state>

<action-state id="chargePayment">
    <evaluate expression="paymentAction.charge(flowScope.checkout)" />
    <transition on="charged" to="completed" />
    <transition on="declined" to="editPayment" />
    <transition
        on-exception="com.example.checkout.PaymentGatewayUnavailableException"
        to="paymentUnavailable" />
</action-state>
```

Using a single generic error screen for both exceptions can lose context: when address verification fails, the user should not see a **Retry Payment** button. Placing handlers at the state level makes it immediately visible in XML **which step can fail, which errors are recoverable, and where the user will be routed**.

### When Is Local Scope Appropriate?

1. The exception originates only from one action or a very small processing group.
2. Recovery depends on **the current step**: edit form, retry service, or choose another option.
3. The target state needs data stored in `flowScope` that remains valid after the error occurs.
4. You want to ensure an exception in another step cannot accidentally route to this screen.
5. You need to test the failure branch of an action with a specific exception class in isolation.

Placing `on-exception` on the relevant state also clarifies flow responsibilities. A change in how the payment gateway is called only requires checking `chargePayment`'s error path and the `paymentUnavailable` screen, rather than modifying global error logic for the whole application.

## 4. Flow-Wide Scope: Use `global-transitions` for Shared Rules

A flow may have multiple steps sharing a recovery policy. Spring Web Flow supports declaring shared transitions in the `<global-transitions>` section of the flow definition. Alongside common events like `cancel`, this section can contain transitions matching exceptions.

```xml
<global-transitions>
    <transition on="cancel" to="cancelled" />
    <transition
        on-exception="com.example.checkout.UnexpectedCheckoutException"
        to="genericError" />
</global-transitions>
```

For instance, `UnexpectedCheckoutException` represents an error class that the application decided must lead to a generic error page whenever it happens within flow processing. States without dedicated recovery branches can still have a safe navigation exit.

**Global transition does not mean catching every error from every layer of the system.** It still operates within the engine's control for a valid flow execution. HTTP errors occurring before the engine creates or restores an execution, configuration errors preventing the flow from building, or request-handling errors in filters/servlets are not automatically handled by `global-transitions`.

### Comparing Where to Place Transitions

| Declaration Location | Design Scope | When to Choose |
| --- | --- | --- |
| Inside an `action-state` | Errors directly tied to that state's action | Payment gateway disconnect, inventory service transient error |
| Inside a `view-state` or state with matching transitions | Errors tied to a specific interactive/navigation step | Classified errors from actions at that state, if supported by Web Flow at that phase |
| Inside `<global-transitions>` | Rules applied across the flow's states | Standardized technical errors routed to a common error page |
| Out-of-flow exception handling system | Errors outside or no longer within a handleable execution | Expired flow key, filter error, flow not found, servlet infrastructure error |

**Prefer the smallest scope sufficient to handle the error accurately.** Avoid using `on-exception="java.lang.Exception"` to send every exception to a view and pretend recovery succeeded. That approach can hide bugs, security exceptions, and incomplete business states.

## 5. How to Choose Between Local and Global Transitions

Suppose an order flow has `checkInventory`, `verifyAddress`, and `chargePayment`. All three actions can throw exceptions, yet recovery differs:

| Step and Exception | Recommended Scope | Destination | Reason |
| --- | --- | --- | --- |
| `checkInventory` → `InventoryUnavailableException` | Local | `inventoryUnavailable` | Let the user retry inventory check or swap items |
| `verifyAddress` → `AddressProviderUnavailableException` | Local | `addressServiceUnavailable` | Can continue editing address or pick another shipping method |
| `chargePayment` → `PaymentGatewayUnavailableException` | Local | `paymentUnavailable` | Retrying payment requires duplicate-charge protection |
| Multiple states → `UnexpectedCheckoutException` | Global | `genericError` | Shared safe error-display policy |
| HTTP cannot find execution due to expired key | Web layer / repository exception handling | Session expired or restart page | No active state may exist to apply a flow transition |

```mermaid
flowchart TD
    A["Checkout flow"] --> B["checkInventory"]
    B --> C["verifyAddress"]
    C --> D["chargePayment"]
    B -->|"InventoryUnavailableException"| E["inventoryUnavailable"]
    C -->|"AddressProviderUnavailableException"| F["addressServiceUnavailable"]
    D -->|"PaymentGatewayUnavailableException"| G["paymentUnavailable"]
    A -. "UnexpectedCheckoutException" .-> H["global-transitions → genericError"]
```

When both a local transition and a flow-wide transition could match the same exception, **design sufficiently distinct error types and test actual branch selection**. Do not rely on guessing matching precedence when multiple handlers match an exception inheritance hierarchy; priority details and wrapped exceptions can depend on version and throw site.

## 6. Complete Flow Example: Payment Gateway Error and Recovery Page

The following example describes a journey with a form, review, payment action, local exception branch, and flow-wide fallback path.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkout" class="com.example.checkout.CheckoutForm" />

    <view-state id="editPayment"
                view="checkout/payment"
                model="checkout">
        <binder>
            <binding property="paymentMethod" required="true" />
        </binder>
        <transition on="review" to="reviewPayment" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewPayment" view="checkout/review-payment">
        <transition on="edit" to="editPayment" />
        <transition on="confirm" to="chargePayment" />
    </view-state>

    <action-state id="chargePayment">
        <evaluate expression="paymentAction.charge(flowScope.checkout)" />
        <transition on="charged" to="completed" />
        <transition on="declined" to="editPayment" />
        <transition
            on-exception="com.example.checkout.PaymentGatewayUnavailableException"
            to="paymentUnavailable" />
    </action-state>

    <view-state id="paymentUnavailable" view="checkout/payment-unavailable">
        <transition on="retry" to="chargePayment" />
        <transition on="edit" to="editPayment" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="genericError" view="checkout/error">
        <transition on="cancel" to="cancelled" />
    </view-state>

    <global-transitions>
        <transition
            on-exception="com.example.checkout.UnexpectedCheckoutException"
            to="genericError" />
    </global-transitions>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

`CheckoutForm`, `PaymentAction`, the exceptions, and the views are illustrative application components. `CheckoutForm` needs a `paymentMethod` property and suitable payment data; validators must be configured to prevent `review` from proceeding with an invalid form.

In this flow:

1. The user enters details at `editPayment` and submits `review`.
2. When binding and validation succeed, the flow transitions to `reviewPayment`.
3. `confirm` moves the flow into `chargePayment`.
4. If the action returns `charged` or `declined`, the engine follows the corresponding `on` transition.
5. If the action throws `PaymentGatewayUnavailableException` and Web Flow matches the exception at this state's scope, the engine transitions to `paymentUnavailable`.
6. If an `UnexpectedCheckoutException` occurs at a point handled by the flow-wide transition mechanism, the flow uses the `genericError` fallback path.

The `paymentUnavailable → retry → chargePayment` path must be tested carefully because a payment gateway call may have already completed on the provider side before the client received the error.

### Illustrative Java Action

```java
package com.example.checkout;

import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;

@Component("paymentAction")
public class PaymentAction {

    private final PaymentService paymentService;

    public PaymentAction(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public Event charge(CheckoutForm checkout) {
        // requestKey must remain stable across retries of the same payment attempt.
        ChargeResult result = paymentService.charge(
            checkout.getPaymentRequestKey(),
            checkout.getPaymentMethod(),
            checkout.getAmount());

        if (result == ChargeResult.APPROVED) {
            return new Event(this, "charged");
        }
        return new Event(this, "declined");
    }
}
```

This sample assumes `paymentService.charge(...)` may throw `PaymentGatewayUnavailableException` on connectivity failure and does not catch it inside `PaymentAction`. If the action catches the exception and returns a `failed` event, the `on-exception` transition will no longer see the exception in this design; in that case XML must use `on="failed"`.

**Do not put card contents or sensitive tokens into logs, messages, or `flowScope` just for exception-handling convenience.** Data stored in the flow execution can persist across multiple requests or enter the session depending on repository configuration.

## 7. Exceptions Can Be Wrapped: Verify the Actual Type When Matching

Declaring `on-exception="com.example.checkout.PaymentGatewayUnavailableException"` only works if the transition mechanism can recognize the exception as that type at matching time.

A call passing through a Spring proxy, transaction layer, expression system, or intermediary service can introduce a **wrapper exception**. For example, one implementation might throw `PaymentGatewayUnavailableException` directly; another might wrap the cause inside a different exception type.

```text
Business service
  throws PaymentGatewayUnavailableException
       │
       └── evaluation / proxy / invocation layer
            ├── still propagates original exception
            └── or wraps it in a wrapper exception
                         └── cause: PaymentGatewayUnavailableException
```

Do not assume every Web Flow version automatically walks the entire `cause` chain to match `on-exception`. **Test with the exact beans/proxies and library version in use**, observing the actual exception type the engine processes.

If a service can throw multiple infrastructure error types, one option is to normalize them at the **business adapter boundary** into a single meaningful exception type for the flow. Normalization must not lose the `cause` or diagnostic info; nor should it turn every programming bug into "payment gateway is busy."

## 8. Errors in `view-state` and Validation Errors Do Not Share the Same Branch

Form binding and validation have their own error-reporting mechanism. Suppose a user submits `quantity="abc"` into an `Integer quantity` property:

- Type conversion reports a binding error so the view shows "Quantity must be a number."
- `quantity=-5` converts successfully, but the validator rejects it because quantity must be positive.
- Both cases normally keep the user on the `view-state` displaying the form.

```xml
<view-state id="editQuantity" view="checkout/quantity"
            model="checkout">
    <binder>
        <binding property="quantity" required="true" />
    </binder>
    <transition on="next" to="reviewPayment" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

**Do not use `on-exception` as a substitute for displaying normal binding/validation errors.** Those errors are normally recorded in Web Flow's message context rather than represented as technical exceptions jumping to `genericError`. The standard navigation path is blocking the `next` event, re-rendering the form, and helping the user fix the data.

If the validator or converter itself throws an **unexpected** exception, that is a different matter. When catching errors at a state, verify the exact execution phase and exception mechanisms supported by your Web Flow version; do not assume all view-rendering or HTTP errors pass through a state transition.

## 9. Subflows: Where Errors Are Recovered and Where Outcomes Are Returned

A `subflow-state` in a parent flow invokes a child flow definition. The child flow can contain multiple `view-state`s, `action-state`s, and its own exception handling. Choose where recovery happens based on **which flow has sufficient context to handle it**.

Suppose parent flow `checkout` calls `addressVerification`:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="address"
           value="flowScope.checkout.shippingAddress" />
    <transition on="verified" to="reviewPayment" />
    <transition on="rejected" to="editAddress" />
    <transition on="temporarilyUnavailable" to="addressHelp" />
</subflow-state>
```

Inside the child flow, an address-checking action can handle exceptions locally:

```xml
<action-state id="checkAddress">
    <evaluate expression="addressAction.check(flowScope.address)" />
    <transition on="verified" to="verified" />
    <transition on="rejected" to="rejected" />
    <transition
        on-exception="com.example.checkout.AddressProviderUnavailableException"
        to="temporarilyUnavailable" />
</action-state>

<end-state id="verified" />
<end-state id="rejected" />
<end-state id="temporarilyUnavailable" />
```

The child flow proactively translates a recoverable error into **end-state `temporarilyUnavailable`**, and the parent flow receives the corresponding outcome. This is a clean contract between the two flows: the child knows the error cause, while the parent chooses the help page suited to its overall journey.

**Do not assume a child flow's exception automatically becomes an outcome in the parent flow.** If an exception occurs before the child flow starts, during input mapping, or goes unhandled in the child flow, inspect the actual exception propagation and handling behavior. The parent flow's `on="temporarilyUnavailable"` transition only fires when the child flow **ends with that outcome**.

## 10. Exceptions Outside Execution: Handle in the Web Layer

Not every journey error occurs while the engine is inside a state where `on-exception` can apply.

| Error Source | Example | Appropriate Handling Location |
| --- | --- | --- |
| Action executing inside flow | Inventory service throws classified exception | Local `on-exception` or flow-wide policy |
| Expected form error | Unparseable value, rejected by validator | Binder/validator and `view-state` message context |
| Child flow ends with error outcome | `temporarilyUnavailable` | `on` transition of `subflow-state` in parent flow |
| Invalid/expired flow execution key | Request cannot locate running execution | Appropriate repository/web/MVC error-handling mechanism |
| URL matches no registered flow | No flow ID found to start | Flow registry, handler mapping, and 404 config |
| Filter, CSRF, auth error | HTTP rejected before reaching Web Flow | Spring Security/filter/exception handler |
| Template rendering or servlet container error | JSP/Thymeleaf fails after view selection | View technology and web error handling |

In a Spring MVC integrated application, `FlowHandlerMapping` and `FlowHandlerAdapter` connect URLs with `FlowExecutor`. If an error happens **before** the engine can locate an execution or **after** the flow selects a view and the renderer fails, `global-transitions` is not a replacement for `HandlerExceptionResolver`, `@ControllerAdvice`, or servlet error policies.

For example, when `FlowExecutionRepository` reports an expired key, the application can display a "Your session has ended" page and invite the user to start over. This path must be tested over HTTP and sessions rather than solely firing events into an active flow execution.

## 11. Scope Data, Transactions, and Consistency During Recovery

An `on-exception` transition can take the user to a retry page, but **it does not automatically undo every side effect** of the failed action.

For example, `chargePayment` sent a request to the payment gateway; the gateway accepted the transaction, but the network response was lost. If the user clicks `retry` immediately, there is a risk of double charging. The flow must coordinate with services to ensure resending the same request is handled consistently.

Principles:

1. **Idempotency key:** keep a stable business key for the same payment attempt; the service and payment gateway (if supported) use it to detect duplicate requests.
2. **Transaction boundary:** place database transactions in the service layer as needed; transitioning states in a flow does not automatically open or roll back external transactions.
3. **Never hold transactions across user wait time:** after transitioning into a recovery `view-state`, multiple requests and long pauses may occur.
4. **Lifecycle-aligned scope:** data needed for retry such as order ID, request key, or relevant business state should persist across states, for instance in `flowScope` if appropriate.
5. **Re-validation:** when the user goes back to edit a form, dependent values such as totals, shipping fees, or inventory may need recalculation.
6. **Safe messaging:** error views display general descriptions and an incident reference code, never connection details, SQL strings, or sensitive information.

| Post-Exception Concern | Solved by Transition? | Needs Addition |
| --- | --- | --- |
| Choosing a page for user retry | Yes, if matching exception is handled by engine | Clear retry view and event |
| Rolling back an open DB transaction | Not automatically | Transaction management in service |
| Undoing an external API call already invoked | No | Idempotency, reconciliation, or compensation mechanism |
| Logging for diagnostics | Not sufficiently by default | Logging/observability at appropriate layer |
| Ensuring scoped objects remain valid | No | Data validation and stale-data handling |
| Recovering an expired execution | No | Repository strategy and HTTP/session handling |

## 12. Test Exception Transitions at Every Scope

To test the real configuration, use **flow-execution tests** with the loaded XML definition, fake/mock services, and engine-processed events. Tests calling `PaymentAction.charge(...)` directly cannot prove that `on-exception` transitions to the right state.

### Scenario Matrix to Cover

| Given / When | Then to Verify |
| --- | --- |
| `chargePayment` returns `charged` | Flow ends at `completed`; no error page shown |
| `chargePayment` returns `declined` | Returns to `editPayment`; exception transition not triggered |
| `chargePayment` throws `PaymentGatewayUnavailableException` | Enters `paymentUnavailable` via local transition |
| A state raises `UnexpectedCheckoutException` per flow-wide contract | Enters `genericError` if within global transition handling scope |
| Action throws an exception lacking a matching handler | Not treated as success event; error passes through remaining exception handling |
| Payment exception wrapped inside another exception | Verify exception type received by engine and branch selected |
| User clicks `retry` after gateway error | Action re-invoked properly; service creates no duplicate charge |
| User clicks `cancel` at `paymentUnavailable` | Flow ends `cancelled` and business state is handled properly |
| Form missing or invalid data | Binder/validator keeps flow at `editPayment`; action not called |
| Child flow handles provider error and ends `temporarilyUnavailable` | Parent flow receives outcome and transitions to `addressHelp` |
| Execution key expired before resume | HTTP/repository handles it; does not rely on global transition without an active execution |

### Flow-Execution Test Outline

Spring Web Flow 2.x provides test support to start flows, send events via a mock external context, and assert states. Example at the **test design** level:

```text
Given:
  checkout flow loaded with real XML
  execution at reviewPayment
  fake paymentService will throw PaymentGatewayUnavailableException
When:
  resumeFlow with confirm event
Then:
  active state = paymentUnavailable
  no completed outcome
  paymentService.charge call count = 1
  business key in flowScope remains valid for retry
```

To prove local scope is accurate, write another test throwing an unrelated exception from a different state and assert it is **not** misrouted to `paymentUnavailable`. For global transitions, test an exception intentionally thrown from a state without a local handler and confirm the fallback path works as designed.

**Testing each exception type through the real stack** is critical because when proxies, transaction interceptors, or expression engines are involved, the exception type seen at the Web Flow boundary may differ from the original exception type.

### Spring MVC Integration Test

With `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor` configured, execute a multi-request journey:

1. GET flow URL to start `checkout`.
2. Submit valid form, preserving session/execution key, reaching `reviewPayment`.
3. Submit `confirm` while the fake payment gateway throws the exception.
4. Confirm `checkout/payment-unavailable` is selected by the view resolver and the message leaks no stack trace.
5. Send `retry` event using the current URL/key, verifying the outcome once the service recovers.
6. Send a request with a stale/expired key in a separate test, confirming the proper HTTP recovery policy.

Do not hardcode a guessed execution key for every request; `FlowExecutionRepository`'s save/restore mechanism may issue a new key across states depending on configuration. When testing with MockMvc or a servlet container, maintain sessions/cookies and POST protections such as CSRF if enabled.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `on-exception` for all business outcomes | Confusing navigation branches, excessive expected exceptions | Use events for normal rejections/out-of-stock |
| Declaring payment gateway handler in `global-transitions` | Errors in other states route to a payment screen out of context | Place exception transition on `chargePayment` |
| Setting `on-exception="java.lang.Exception"` across flows | Masks programming bugs and unrecoverable exceptions | Classify exceptions; use controlled fallbacks |
| Assuming exceptions auto-generate a `failed` event | `on="failed"` transition never runs | Decide whether action returns an event or throws an exception |
| Catching exception in Java without rethrowing, yet expecting `on-exception` | Handler has no exception to match | Pick one handling contract and update XML |
| Checking only the root exception class | Wrapper exceptions can affect matching | Test with real beans/proxies and inspect cause chain |
| Treating binding/validation errors as system errors | Users sent to error page instead of fixing the form | Show errors in `view-state` via message context |
| Relying on global transitions to catch expired keys | Engine may not have restored an execution | Handle repository errors at MVC/HTTP layer |
| Retrying payment action without idempotency | Creates duplicate transactions | Use request keys, reconciliation, and service safeguards |
| Displaying `exception.message` directly | Exposes technical details or sensitive info | Show friendly messages, log diagnostics separately |
| Not testing rare error branches | Misconfigured handlers appear only during real outages | Fake exceptions and assert state, scope, and side effects |

## 14. Practice Exercise: Design Two Recovery Layers

Build a `checkout` flow with states `reviewPayment`, `chargePayment`, `paymentUnavailable`, `genericError`, and `completed`. The objective is distinguishing contextual recovery paths from fallback paths:

1. Write `PaymentAction` with three outcomes: `charged` event, `declined` event, and throwing `PaymentGatewayUnavailableException` during temporary provider outage.
2. Place `on-exception` for `PaymentGatewayUnavailableException` on `chargePayment`, transitioning to `paymentUnavailable`.
3. Create `global-transitions` for an `UnexpectedCheckoutException` applicable across multiple states, transitioning to `genericError`.
4. At `paymentUnavailable`, provide `retry` and `cancel` events; design an idempotency key kept stable for the same payment attempt.
5. Test `charged` and `declined` events first, then test the exception at `chargePayment` and verify the target state.
6. At another state, simulate `UnexpectedCheckoutException` to verify the global transition and ensure it does not misroute to the payment screen.
7. Test an unhandled exception per the contract; verify it is not treated as a successful payment.
8. Test throwing the exception through a proxied service to verify the exception type Web Flow matches.
9. Use an integration test with Spring MVC to verify the error view, session/execution key, and post-retry behavior.
10. Also test standard form errors and expired execution keys to prove they are handled in the appropriate layers.

Acceptance criteria go beyond having an error screen appear: **the right error is handled at the right scope**, data and transactions stay consistent, and the user has a safe recovery path.

When using Spring Web Flow, treat `on-exception` as **a state-transition rule for classified exceptions**, not a catch-all solution for application errors. Local handlers express exactly how one step can recover; `global-transitions` describe flow-wide policies; and errors occurring before or outside execution belong to web infrastructure. Combining tests for events, exceptions, states, scopes, transactions, sessions, and retries keeps multi-step journeys accurate even when the system encounters failures.
