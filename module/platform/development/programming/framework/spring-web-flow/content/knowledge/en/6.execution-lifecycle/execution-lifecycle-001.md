# Starting an Execution and Receiving Input Data in Spring Web Flow

In a typical Spring MVC application, each request is usually handled by a controller and returns a page or an HTTP response. For multi-step journeys such as account registration, appointment booking, checkout, or application review, Spring Web Flow introduces the concept of a **flow execution**: a specific run of a flow, with its own current state, data, and state transition history. This lesson belongs to the **Execution Lifecycle** chapter and focuses on when an execution is created, how data enters a flow, and how to distinguish a launch request from a resume request.

After this lesson, you will be able to:

- Explain the difference between a flow definition, a flow execution, and a flow execution key.
- Trace an HTTP request from Spring MVC to the moment Web Flow creates an execution and renders the first state.
- Declare inputs using `<input>`, use that data in `<on-start>`, and transition across states.
- Distinguish **launch input** from form data submitted in subsequent steps.
- Properly handle missing/invalid input data, unauthorized access, or expired executions.

## 1. One Flow Definition Can Have Many Executions

Suppose an application has a `checkout` flow consisting of reviewing the cart, entering an address, and confirming. The file `checkout-flow.xml` describes the **structure** of the journey, rather than representing a specific checkout attempt. Each time a user launches `checkout`, Web Flow creates a new **flow execution** to track that run.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Flow definition** | Static definition of states, events, transitions, and actions | The `checkout` flow declared in XML |
| **Flow execution** | A specific run of the definition, with its own state and data | A checkout run for cart `42` |
| **Flow session** | Session of a flow currently participating in the execution, including when a parent flow invokes a subflow | The `shipping` session inside `checkout` |
| **Flow execution key** | Key used by Web Flow to locate/restore the execution when the next request arrives | A value such as `e1s1` in a typical configuration |
| **Input map** | Set of external values passed in when starting a flow or subflow | `cartId = 42` |

**An execution is different from an HTTP session**: a single user can open multiple executions of the same flow in different tabs. Depending on the repository configuration, execution data may be stored or restored using different mechanisms; each execution should not be treated as a separate `HttpSession`. Nor does an execution live forever: old keys can expire or no longer be accepted by the repository.

## 2. When Does Web Flow Create an Execution?

With the familiar Spring MVC integration, `FlowHandlerMapping` determines which flow to run from the URL, `FlowHandlerAdapter` connects the HTTP request to `FlowExecutor`, and the executor manages **launching** or **resuming** the execution.

```mermaid
sequenceDiagram
    autonumber
    actor User as Browser
    participant MVC as Spring MVC / FlowHandlerAdapter
    participant Exec as FlowExecutor
    participant Flow as Flow checkout
    User->>MVC: GET /checkout?cartId=42
    MVC->>Exec: launch checkout with input map
    Exec->>Flow: Create new execution
    Flow->>Flow: Map input, run on-start
    Flow->>Flow: Enter first state
    Exec-->>MVC: View and execution info
    MVC-->>User: Review page + resume URL
    User->>MVC: POST URL with execution key + event
    MVC->>Exec: resume execution
    Exec->>Flow: Handle event and transition
    Exec-->>User: View of next state
```

On a **launch request**, there is usually no valid execution key attached to the flow yet. The main steps are:

1. **Select the flow**: The URL `/checkout` is mapped to the flow definition with ID `checkout`.
2. **Create the execution**: The executor starts a new run with an input map gathered from the caller, such as request parameters.
3. **Map inputs**: `<input>` declarations specify the accepted value name, variable name, expected type, and required constraint.
4. **Run initialization logic**: Actions inside `<on-start>` execute before entering the first state.
5. **Enter the start state**: Web Flow executes the first state; for a `view-state`, the system usually pauses the execution and returns the page for user interaction.
6. **Prepare to resume**: The response provides the execution URL/information so the next request can restore the exact same run.

On a **resume request**, the adapter passes the execution key along with the corresponding event to the executor. Web Flow restores the existing execution, handles the event, and selects a transition. This request **does not create a new execution** when the key is valid and resuming succeeds.

> The URL parameter name and execution key format depend on the integration setup and `FlowUrlHandler` configuration. In common configurations, the resume URL has an `execution` parameter; the examples below use `${flowExecutionUrl}` provided by Web Flow instead of manually concatenating or guessing the key.

## 3. Declaring Inputs for a Flow

For example, from the shopping cart page, the user opens the link:

```http
GET /checkout?cartId=42
```

The flow needs to receive the cart ID, load an accessible cart, and display the confirmation page. A simplified XML definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="cartId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="cartService.loadAccessibleCart(cartId)"
                  result="flowScope.cart" />
    </on-start>

    <view-state id="review" view="checkout/review">
        <transition on="continue" to="address" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="address" view="checkout/address">
        <transition on="back" to="review" />
        <transition on="finish" to="completed" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" view="checkout/cancelled" />
</flow>
```

In this example, `cartService` is an application bean invoked by Web Flow through the expression language; `loadAccessibleCart` is an illustrative method implemented by the application, **not a built-in Spring Web Flow API**.

Meaning of each element:

| Element | Effect on launch |
| --- | --- |
| `<input name="cartId" ... />` | Declares the input name that the flow accepts from the outside |
| `type="java.lang.Long"` | Requires the input value to match type `Long`, applying Web Flow's type conversion mechanism |
| `required="true"` | Requires a value to be provided for this input |
| `cartId` in expression | References the value mapped into the flow context |
| `<on-start>` | Runs initialization actions when starting the execution |
| `result="flowScope.cart"` | Stores the lookup result in `flowScope` for reuse by subsequent states |
| `view-state id="review"` | First state waiting for user interaction |

Typically, an input declared in `<input>` is mapped into **flow scope** under its own name; in expressions, you can explicitly write `flowScope.cartId` if you want to emphasize the data source. If the request passes `cartId=42`, the initial value is an HTTP string; when mapping to `Long`, Web Flow uses the conversion service configured for the application. Declaring `type` only ensures the data type—it **does not prove** that the user has permission to access that cart.

### Do Not Use `<on-start>` for Operations That Charge Money or Submit Data Permanently

Initialization is usually appropriate for loading data, building a model, or checking starting conditions. A fresh GET to `/checkout` can start a new execution—for example, by reloading the original URL or opening another tab. Therefore, you should not put operations such as charging a payment, creating the final order, or sending confirmation emails inside `<on-start>`; place them in actions on the confirmation step, with authorization checks and idempotency handled at the service layer.

## 4. Where Does Input Data Come From?

`<input>` describes the **input contract of the flow**. The source supplying the input depends on how the flow is invoked:

| Source | How the input map is formed | Example |
| --- | --- | --- |
| Launch HTTP request | The adapter builds launch data from the request according to the integration setup | `/checkout?cartId=42` |
| Parent flow calling a subflow | `<input>` inside `subflow-state` passes values from parent to child | Passing `cartId` into the `shipping` flow |
| Java code explicitly calling the executor | Calling code passes an attribute map when launching | A job or orchestrator application builds the input map |

For example, the `checkout` flow opens a **subflow** to select a shipping method:

```xml
<!-- Snippet placed in the parent checkout flow -->
<subflow-state id="selectShipping" subflow="shipping">
    <input name="cartId" value="flowScope.cartId" />
    <transition on="shippingSelected" to="review" />
</subflow-state>
```

In the child `shipping` flow, the corresponding declaration is:

```xml
<!-- Snippet placed in the child shipping flow -->
<input name="cartId" type="java.lang.Long" required="true" />
```

The child flow has its own variable scope and lifecycle at the flow session level, while still participating in the parent journey's execution. Inputs passed to a subflow are mapped when the **subflow starts**; reassigning a variable in the child flow does not automatically update variables in the parent flow. To return data from the child flow to the parent, you must declare outputs and the corresponding output mappings when the subflow ends.

## 5. Launch Input Differs from Per-Step Form Data

This is a very common point of confusion when learning Web Flow:

- `cartId` in the URL is used to **launch** the flow and establish the initial context.
- `street` and `city` in the address form are data submitted by the user **while the execution is active**.
- `_eventId` is an **action signal** telling Web Flow which transition to select, not an input declared with `<input>`.
- The execution key identifies **which run to restore**, not a business ID like `cartId`.

A simple JSP for the `review` state can submit the `continue` event:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <p>Cart: ${cart.id}</p>
    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form>
```

The `cart` variable comes from `flowScope.cart`; the JSP example relies on how Web Flow exposes appropriate attributes to the view rendering context. `flowExecutionUrl` carries the information needed to post back to the right execution. In applications using Spring Security, POST forms must also comply with the enabled CSRF protection.

If you need to receive and validate form fields in the `address` state, a common design is to declare a **dedicated model** and configure view-state binding:

```xml
<!-- Extended snippets for a flow with an address form -->
<var name="addressForm" class="com.example.checkout.AddressForm" />

<view-state id="address" view="checkout/address" model="addressForm">
    <transition on="continue" to="reviewOrder" />
    <transition on="back" to="review" />
</view-state>
```

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label>Address: <input name="street" value="${addressForm.street}" /></label>
    <label>City: <input name="city" value="${addressForm.city}" /></label>
    <button type="submit" name="_eventId_continue" value="1">Continue</button>
</form>
```

Here, `AddressForm` is an application-defined Java class with bindable properties. This XML snippet is an **illustrative addition**; to run it, you need to integrate the `reviewOrder` state and form components into a complete flow. Web Flow has built-in binding and validation tied to the `view-state model`; form errors must be displayed and handled at the corresponding state. **Do not declare a new `<input>` for each form field**: `<input>` serves external data entering *a launch*, whereas form binding receives data when the user triggers events during execution.

## 6. Flow Scope, Request Scope, and Data to Retain

In the execution lifecycle, choosing the right scope directly affects whether data still exists in the next step.

| Scope | Typical usage | Example |
| --- | --- | --- |
| `requestScope` | Temporary data for the single request being processed | Transient info used only to render the current response |
| `flashScope` | Short-lived messages or data needed for the next render | Update success message |
| `viewScope` | Data for the current view-state, retained while staying on that view | Temporary selection on a single screen |
| `flowScope` | Data traveling with the flow session across multiple states | `cartId`, `cart`, wizard model |
| `conversationScope` | Shared data across the conversation, usable across parent/child flows | Context coordinating a journey with subflows |

When `on-start` places `cart` into `flowScope.cart`, both `review` and `address` states can access it as long as the corresponding flow/session remains active. Avoid placing large object graphs or objects containing unnecessary sensitive data into an execution: many repository configurations must persist/restore state and sometimes serialize data. A stable ID paired with an authorized reload operation is usually easier to manage.

## 7. Missing Input, Wrong Type, and Insufficient Permissions

Input declarations clarify the initial requirements, but there are **three layers of checks** to keep separate:

1. **Presence check**: `required="true"` requires `cartId` to be supplied on launch.
2. **Conversion and format check**: `type="java.lang.Long"` requires the value to be convertible to that type. A string like `abc` is not a valid numeric ID.
3. **Business and authorization check**: Even if `cartId=42` has a valid type, it may not exist, may be locked, or may belong to another user. The service must verify this condition based on the authenticated identity.

| Scenario | What happens and how to handle it |
| --- | --- |
| `GET /checkout` without `cartId` | Required input is not satisfied; handle the launch error and guide the user back to the cart selection page |
| `GET /checkout?cartId=abc` | Type conversion to `Long` fails; return an invalid input message instead of treating it as an empty cart |
| `GET /checkout?cartId=42` without permission to view the cart | The service denies access; the application's controller/error handler responds according to security policy |
| POST to an expired execution key | Cannot restore the old run; clearly allow starting a new journey |
| User opens two tabs from the same launch URL | Can create two independent executions; each form must submit back to its own execution |

Do not treat input errors occurring **before or during launch** as normal business transitions: the flow may not have entered any view-state yet to fire events. The application's exception handling mechanism (and Web Flow configuration) must decide how to report the error or redirect appropriately. If the system allows continuing a flow after an error, ensure the execution is still valid before reusing an old key.

## 8. Testing Initialization and Input Handling

You can combine flow testing at the definition/execution level with Spring MVC integration testing. Core scenarios:

| Test case | Input / action | Expected outcome |
| --- | --- | --- |
| Valid launch | Launch `checkout` with `cartId=42` and the service returns an accessible cart | Enters state `review`; `flowScope.cartId` and `flowScope.cart` hold the expected values |
| Missing input | Do not pass `cartId` | Launch is blocked or reports an error as configured |
| Wrong type | Pass `cartId=abc` | Input conversion/mapping error occurs; business logic is not invoked with an arbitrary ID |
| Insufficient permissions | Valid ID that does not belong to the user | Service denies access; cart data is not displayed |
| Resume right execution | Send event `continue` with the received key | Transitions from `review` to `address` and retains flow data |
| Non-existent/expired key | Send resume request with an invalid key | Handles the inability to restore the execution without assuming the flow completed |
| Two concurrent runs | Open the launch URL twice with different IDs | Each execution keeps its own data/state per the repository mechanism |

To observe this directly, you can place a log statement or breakpoint in `cartService.loadAccessibleCart`, then perform two requests: open the launch URL and submit the form from the `review` page. The first request calls the service inside `<on-start>`; the subsequent event submission resumes the existing execution and transitions states without re-running the entire launch sequence.

## 9. Practice Exercise

Build an appointment booking flow with a required input `serviceId`:

1. Declare `<input name="serviceId" type="java.lang.Long" required="true" />`.
2. In `<on-start>`, call a custom service to load the booking service and verify access permissions, storing the result in `flowScope.service`.
3. Create the first state `chooseTime` displaying the selected service; send event `next` to transition to state `confirm`.
4. Test valid launch, missing `serviceId`, wrong type, and insufficient permissions. Use two browser tabs to verify that data from two executions does not mix.
5. Verify that POSTing from `chooseTime` carries the proper resume URL and event, rather than submitting back to the initial launch URL and restarting the flow.

**Self-check:** If the user is at step `confirm` and sends event `back`, what key does Web Flow need to find the execution? If they reopen `/appointments?serviceId=7` without an old key, is that a launch or a resume? Why is having a parameter of type `Long` still not enough to allow loading the corresponding data?

## Key Takeaways

A **flow definition** describes the journey; a **flow execution** is a specific run. On launch, Web Flow receives an input map, maps `<input>` declarations, executes `<on-start>`, and enters the first state. In subsequent steps, the browser sends the **execution key and event** to resume the right run; form data is bound per state, not as new launch inputs. Proper type checking, authorization, and execution lifecycle management determine whether a multi-step journey operates correctly and safely.
