# Input and output as the contract of a flow

A multi-step web journey typically starts with a small amount of data, accumulates state during interaction, and ends with a specific result. For example, a checkout journey receives `cartId`, lets the user review the order and enter a shipping address, and finally returns `orderId` if placing the order succeeds. If the user cancels, the journey ends with a different outcome and without an order ID.

In **Spring Web Flow (SWF)**, we model that journey using **flows**, **states**, **events**, **transitions**, and **subflows**. The two XML elements `<input>` and `<output>` explicitly declare which data is allowed to cross the **boundary** of a flow. They play a role similar to the parameter list and return value of a Java method.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why input/output form a contract between a flow and its caller.
2. Declare inputs using `name`, `type`, `required`, and `value`, and understand the effect of type conversion.
3. Declare outputs in an `end-state`; distinguish **outcome** (navigation result) from **output attributes** (result data).
4. Pass input into a subflow and receive subflow output via `currentEvent.attributes`.
5. Distinguish flow input from HTTP request parameters, form binding, and scopes.
6. Design error handling, cancellation, security, and tests around the data contract.

## 2. Viewing a flow as a component with an explicit interface

You can think of a flow like a function:

```java
// Mental model, not a Java API signature you need to implement yourself.
FlowOutcome checkout(Map<String, Object> inputAttributes);

// FlowOutcome includes:
// - name: name of the final outcome, e.g., "confirmed" or "cancelled"
// - outputAttributes: data exposed to the caller, e.g., orderId
```

The final result always has **two separate parts**:

| Component | Meaning | Example |
| --- | --- | --- |
| Input attributes | Data that must be provided to start a flow | `cartId = 42` |
| Flow-local state | Internal data stored/mutated while the flow is running | `checkout`, `addressForm` |
| Outcome name | Which branch the flow ended on | `confirmed`, `cancelled` |
| Output attributes | Data explicitly exported at the ending branch | `orderId = 915` |

Example checkout contract:

| Condition | Outcome | Output |
| --- | --- | --- |
| User confirms and saving succeeds | `confirmed` | `orderId: Long` |
| User chooses to cancel | `cancelled` | `orderId` not required |
| Submitted input is invalid | Flow fails to start or goes through configured error handling | No success output promised |

Declaring `<input>` **does not mean** every internal object will automatically be passed to another flow. Similarly, just because `orderId` exists in `flowScope` **does not mean** the caller receives it. To return a value, you must declare an output for the corresponding ending branch.

## 3. Declaring input when a flow starts

In the flow XML definition file, declare `<input>` directly inside `<flow>`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="cartId" type="long" required="true" />
    <input name="couponCode" />

    <on-start>
        <evaluate expression="checkoutService.open(cartId)"
                  result="flowScope.checkout" />
    </on-start>

    <view-state id="reviewCart" />
</flow>
```

Here, `cartId` and `couponCode` are the **official input names** of the flow; `cartId` is required and converted to `long` if needed. Once the input is mapped, `cartId` can be used in expressions inside `on-start`. When no separate target is declared, the input is stored in `flowScope` under its exact name.

### 3.1. Meaning of each attribute

| Attribute | Example | Role |
| --- | --- | --- |
| `name` | `name="cartId"` | Input name that the caller must provide |
| `type` | `type="long"` | Expected type; SWF attempts conversion if the passed value is not yet the right type |
| `required` | `required="true"` | Rejects missing, `null`, or empty input according to the framework's validation rules |
| `value` | `value="flowScope.cartId"` | **Target** expression to assign the input into within the flow being started |

If `required` is omitted, the input may be absent. If `type` is omitted, the framework uses type information inferred from the target expression, or keeps the value based on the available mapping capability. You should not assume any arbitrary string can automatically be converted into a custom business type.

Example of explicitly assigning to a target:

```xml
<input name="cartId"
       type="long"
       required="true"
       value="flowScope.cartId" />
```

The two forms below serve different purposes:

```xml
<!-- At the top of a flow: value is the destination receiving the incoming value. -->
<input name="cartId" value="flowScope.cartId" />

<!-- Inside subflow-state: value is an expression reading data from the parent flow
     to pass to the subflow's input named draftId. -->
<subflow-state id="editShipping" subflow="shipping">
    <input name="draftId" value="checkout.id" />
    <transition on="cancelled" to="reviewCart" />
</subflow-state>
```

This is a very common point of confusion: the same `value` attribute is used, but **the tag context** determines the direction of mapping. Inside `<flow>`, it specifies where to **receive** the input; inside `<subflow-state>`, it specifies the expression to **read** data to **send** to the subflow.

### 3.2. `required` and `type` do not replace business validation

Declaring `<input name="cartId" type="long" required="true" />` ensures the flow receives a value of the appropriate type; it **does not prove** that the cart exists, belongs to the logged-in user, is unlocked, or is still allowed to be ordered. These conditions must be checked in the appropriate service/authorization layer before executing business operations.

In addition, `required="true"` handles input presence at flow startup; it is not a validator for all constraints of a multi-step form. Form binding and validation belong to another layer, which will be distinguished later.

## 4. Declaring output when a flow ends

Outputs are placed **inside `<end-state>`**, because each ending branch may have a different outcome and different data:

```xml
<end-state id="confirmed">
    <output name="orderId" value="flowScope.orderId" />
</end-state>

<end-state id="cancelled" />
```

When the flow reaches `confirmed`, the caller receives:

```text
outcome.name = "confirmed"
outcome.outputAttributes = { "orderId": 915 }
```

When the flow reaches `cancelled`, the caller receives the `cancelled` outcome and must not assume `orderId` is present. This makes success and cancellation branches easy to test and evolve independently.

Two common declaration styles:

```xml
<!-- Without value: reads the attribute named orderId from flowScope. -->
<output name="orderId" />

<!-- With value: evaluates the specified expression. -->
<output name="orderId" value="checkout.persistedOrderId" />
```

`name` is the **name visible to the caller**; `value` is the **internal data source** used to produce the output. This lets you keep the public contract name stable even if the flow's internal data structure changes.

Note: `output` does not automatically write to a database or commit a transaction. It only exports a value at the moment the flow ends. If creating `orderId` has not actually succeeded, you should not transition to `confirmed`.

## 5. Full example: checkout calling a shipping address subflow

Suppose a Spring MVC application has two flows:

- `checkout` handles reviewing the cart, choosing an address, and placing the order.
- `shipping` is a reusable step: it receives an order draft ID, allows editing the address, and returns the saved address ID.

Relationship between them:

```mermaid
flowchart LR
    A["Caller: cartId"] --> B["Flow checkout"]
    B -->|"draftId"| C["Subflow shipping"]
    C -->|"addressSaved + addressId"| B
    C -->|"cancelled"| B
    B -->|"confirmed + orderId"| D["Caller / Spring MVC"]
    B -->|"cancelled"| D
```

### 5.1. Parent flow: `checkout-flow.xml`

This is an illustrative flow definition; the `checkoutService` bean and views must be provided by the application.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Input contract of checkout. -->
    <input name="cartId" type="long" required="true" />

    <on-start>
        <evaluate expression="checkoutService.open(cartId)"
                  result="flowScope.checkout" />
    </on-start>

    <view-state id="reviewCart">
        <transition on="editShipping" to="editShipping" />
        <transition on="placeOrder" to="submitOrder" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <!-- Contract when calling shipping: pass checkout.id as draftId. -->
    <subflow-state id="editShipping" subflow="shipping">
        <input name="draftId" value="checkout.id" />

        <transition on="addressSaved" to="reviewCart">
            <evaluate expression="checkoutService.attachAddress(
                      checkout, currentEvent.attributes.addressId)" />
        </transition>

        <transition on="cancelled" to="reviewCart" />
    </subflow-state>

    <action-state id="submitOrder">
        <evaluate expression="checkoutService.place(checkout)"
                  result="flowScope.orderId" />
        <transition on="success" to="confirmed" />
    </action-state>

    <!-- Output contract of checkout. -->
    <end-state id="confirmed">
        <output name="orderId" value="flowScope.orderId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

The parameter passed to `shipping` is read from `checkout.id` in the parent flow, but carries the **contract name** `draftId` in the subflow. When the subflow ends with `addressSaved`, Web Flow raises an event with ID `addressSaved` so the parent flow selects `<transition on="addressSaved">`. The `addressId` output appears in `currentEvent.attributes.addressId` on that transition.

In this example, `checkoutService.place(checkout)` returns the order ID after persisting successfully. The result of `<evaluate>` is stored in `flowScope.orderId`; the `success` transition only illustrates the happy path when the action succeeds. In a real application, you must add branches for business errors, such as an expired cart or a rejected order.

### 5.2. Subflow: `shipping-flow.xml`

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Receives the exact parameter sent by the parent flow. -->
    <input name="draftId" type="long" required="true" />

    <on-start>
        <evaluate expression="shippingService.newForm(draftId)"
                  result="flowScope.addressForm" />
    </on-start>

    <view-state id="editAddress" model="addressForm">
        <transition on="save" to="saveAddress" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="saveAddress">
        <evaluate expression="shippingService.save(draftId, addressForm)"
                  result="flowScope.addressId" />
        <transition on="success" to="addressSaved" />
    </action-state>

    <end-state id="addressSaved">
        <output name="addressId" value="flowScope.addressId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

In `editAddress`, `model="addressForm"` tells Web Flow to bind form fields to `addressForm` and run validation when the user submits a matching event. When binding or validation fails, the view is re-rendered so the user can fix the data; the `saveAddress` action is not executed. The `cancel` transition explicitly disables binding/validation so the user can cancel even when the form still has errors.

At the end of `shipping`:

- `addressSaved` exports `addressId`; the parent flow reads this output.
- `cancelled` has no `addressId`; the parent flow simply returns to `reviewCart` without calling `attachAddress`.

**Do not directly access the subflow's `flowScope.addressId` from the parent flow** as an implicit shared variable. The input/output boundary lets the subflow change how it stores internal state without breaking the parent flow.

### 5.3. Tracing data across a single run

| Moment | Sender → receiver | Value/format | Result |
| --- | --- | --- | --- |
| Start checkout | HTTP/MVC → checkout | `cartId="42"` | Mapped to `long`, stored in flow scope |
| Open subflow | checkout → shipping | `draftId=checkout.id` | Shipping receives input `draftId` |
| Save address | shipping → checkout | `addressSaved` and `addressId=7` | Checkout transition receives `currentEvent.attributes.addressId` |
| Place order | checkout → caller | `confirmed` and `orderId=915` | MVC or flow handler handles the outcome |
| Cancel checkout | checkout → caller | `cancelled`, no `orderId` | Caller handles the cancellation branch |

The IDs in the table are illustrative only. The event `addressSaved` is not the same as the output name `addressId`; one is the **ending branch name**, and the other is the **associated value**.

## 6. Relationship with Spring MVC, request parameters, and form binding

### 6.1. Starting a flow from an HTTP request

When a flow is mapped to a URL via Spring MVC's `FlowHandlerMapping` / `FlowHandlerAdapter`, HTTP request parameters are supplied to the startup input map by default. For example, if the application has configured the `checkout` flow at `/checkout`, the following URL can start the journey:

```text
GET /checkout?cartId=42
```

`cartId` from the request is matched against `<input name="cartId" type="long" required="true" />`. If the application needs stricter control over input sources, you can implement a custom `FlowHandler` and override `createExecutionInputMap(HttpServletRequest)` to select/normalize the data passed into the flow.

Do not confuse `cartId` in the URL with state persisted throughout the journey: request parameters exist only for the **current request**; after being mapped as a flow input, `cartId` lives in `flowScope` for the lifetime of the flow, even across multiple submissions/resumes.

### 6.2. Ending a flow and handling output in MVC

If checkout is a top-level flow, Spring MVC can receive the outcome and output through a `FlowHandler`. Corresponding logic pattern:

```java
// Illustrative body of FlowHandler.handleExecutionOutcome(...)
if ("confirmed".equals(outcome.getId())) {
    Object orderId = outcome.getOutput().get("orderId");
    // Redirect to the order details page using the ID validated by the service.
    return "contextRelative:/orders/" + orderId;
}
return "contextRelative:/cart";
```

In a subflow, the outcome becomes an event for the parent flow to choose a transition; in a top-level flow, the outcome can be handled by `FlowHandler` to redirect to another controller/page. These are two scenarios using the same output contract, but with **different receivers**.

### 6.3. Flow input vs. form binding

| Mechanism | When triggered? | What data does it read? | Responsibility |
| --- | --- | --- | --- |
| `<input>` at flow level | When the flow starts | Input map from caller | Defines the input parameter contract |
| `<input>` in `<subflow-state>` | When parent flow calls subflow | Expression from parent flow | Transfers data across the subflow boundary |
| `model` in `<view-state>` | When user interacts and submits a view | Form fields | Binds/validates data for the current step |
| `<output>` in `<end-state>` | When an ending branch is reached | Expression or flow scope variable | Exposes results to the caller |

For example: `draftId` is the input when `shipping` starts; `addressForm.street` is a form field bound in the view; `addressId` is the output after the service saves the address successfully. These three pieces of data have distinct lifecycles and meanings.

## 7. Scopes and data boundaries

In a multi-step journey, choosing the right scope helps avoid losing data or leaking internal details:

| Scope | General lifecycle | Suitable for |
| --- | --- | --- |
| `requestScope` / `requestParameters` | A single HTTP request | Inputs/signals for the current interaction turn |
| `viewScope` | Within a single `view-state` | State needed for the currently displayed view |
| `flowScope` | From flow start until flow end | Data used across multiple states in the same flow |
| `conversationScope` | Conversation scope, potentially across multiple related flows | Data that truly needs to be shared across the whole journey |
| `flashScope` | Temporary data for the next interaction/render | Short-lived notifications or messages |

A subflow has its own flow scope. Use input/output when you want to explicitly express data crossing flow boundaries; only use `conversationScope` when you intentionally want to share data across a broader scope. Objects stored in scopes may need to be persisted/restored across requests, so prefer compact objects that can be serialized by the active persistence mechanism; avoid putting DB connections, streams, or objects that cannot be safely restored into them.

Passing a mutable object to a subflow can create shared reference coupling and hard-to-control side effects. For contracts between independent steps, passing an ID or a small DTO, then letting the service reload and check access permissions, is usually easier to manage.

## 8. Designing contracts with errors, cancellation, and recovery

A production flow should clearly specify **required inputs**, **possible outcomes**, and **which outputs exist on each outcome**:

1. **Missing or invalid-type input:** `required`/`type` help detect issues early; map errors to a user-friendly error page/HTTP error using the application's exception handling mechanism. Do not expect the flow to auto-correct bad data.
2. **Valid-type input that is invalid in business terms:** the service must verify that the ID exists, its state, and the user's permissions; never trust values from the URL.
3. **Invalid form:** keep the user on the `view-state`, display errors, and let them re-enter data; do not expose a success outcome yet.
4. **Subflow cancelled:** handle `cancelled` separately; do not read outputs that only exist on `addressSaved`.
5. **Final operation fails:** do not reach `confirmed` if the service has not persisted successfully. Define clear retry rules and prevent duplicate order creation if the request is submitted repeatedly.
6. **Session expired / flow execution no longer exists:** design an appropriate recovery point. Persist durable business state in the service/database if the journey must continue after session loss; `flowScope` is not a long-term storage solution.
7. **Contract versioning changes:** renaming `draftId` or `addressId` requires updating both callers and definitions together; you can keep the output name unchanged and change the `value` expression to reduce impact.

Example expected contract for `shipping`:

```text
Input:
  draftId: long, required

Outcomes:
  addressSaved:
    output addressId: ID of the saved address
  cancelled:
    no required output

Business rules:
  the user must be authorized to edit the address for draftId
  the address is validated before saving
```

The business rules in the contract above are the responsibility of the application/service layer; they are not automatically enforced merely by `<input>` and `<output>` tags.

## 9. Testing a flow's contract

Spring Web Flow provides `AbstractXmlFlowExecutionTests` to load XML definitions, start a flow with an input map, raise events, assert states/outcomes, and mock subflows. You can test the contract directly using the following case matrix:

| Test case | Input / action | Expectation |
| --- | --- | --- |
| Start succeeds | `cartId="42"`, service returns valid checkout | Reaches `reviewCart`; `cartId` is mapped to the right type |
| Missing required input | No `cartId` | Flow start is rejected per input constraint |
| Wrong type | `cartId="not-a-number"` | Input conversion fails; order placement is not executed |
| Call subflow | Checkout has `id=100` | Shipping receives `draftId=100` |
| Shipping saves successfully | Subflow ends `addressSaved` with `addressId=7` | Checkout reads `currentEvent.attributes.addressId` correctly |
| Shipping cancelled | Subflow ends `cancelled` | Returns to `reviewCart`; `attachAddress` is not called |
| Checkout confirmed | Service creates `orderId=915` | Ends with `confirmed`, outputs `orderId=915` |
| Checkout cancelled | Event `cancel` at `reviewCart` | Ends with `cancelled`, no order output |
| Unauthorized data | `cartId` belongs to another user | Service rejects; does not return `confirmed` outcome |

The startup test snippet below illustrates the Web Flow test API. In a real test suite, you need to supply the XML definition, mock `checkoutService`, and add state-specific assertions:

```java
// Inside a test extending AbstractXmlFlowExecutionTests.
MutableAttributeMap input = new LocalAttributeMap();
input.put("cartId", "42");  // Simulates a string value arriving from HTTP.

MockExternalContext context = new MockExternalContext();
startFlow(input, context);

assertCurrentStateEquals("reviewCart");
```

For subflows, mock the `addressSaved`/`cancelled` outcomes to test each parent flow transition. For a root flow, check both the **outcome ID** and the **output value**, because asserting only that `confirmed` was reached will miss bugs like forgetting to declare `<output>` or reading from the wrong data source.

## 10. Practice exercise

Design a `registration` flow that creates an account in three steps: enter details, verify email, and complete. Requirements:

1. Declare inputs `invitationCode` (required) and `referralSource` (optional).
2. Create a `verifyEmail` subflow that receives `email` and returns `verificationId` on success; provide a separate `cancelled` outcome.
3. When the account is created, the `registration` flow ends with `registered` and `accountId`; when cancelled, it ends with `cancelled` without `accountId`.
4. Write at least four tests: missing invitation, email verification succeeds, verification cancelled, registration succeeds with `accountId`.

**Self-check prompts:** Does any input name depend directly on an internal field name of the subflow? Does the parent flow try to read a `flowScope` variable of the subflow? Does the `cancelled` branch accidentally assume a success output exists? Does invitation code verification live in the service layer?

## 11. Key takeaways

- `<input>` declares **data entering a flow**; `name` is the contract name, `type` supports type conversion, `required` requires a value, and `value` at flow level is the **target** expression.
- `<output>` declares **data leaving an `end-state`**; outputs from one branch do not automatically appear on other branches.
- An `end-state` returns an **outcome name** to drive navigation; output attributes return **data** to the caller.
- Inside `<subflow-state>`, `<input name="x" value="..."/>` reads data from the parent flow; when the subflow ends, the parent flow reads the output via `currentEvent.attributes.x` in the matching transition.
- Input/output form the communication contract, while form binding, validation, authorization, database persistence, and session recovery belong in their respective layers.

### References

- [Spring Web Flow Reference Guide 3.0.2 — Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_inputoutput_mapping)
- [Spring Web Flow Reference Guide 3.0.2 — Calling Sub-flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_calling_sub_flows)
- [Spring Web Flow Reference Guide 3.0.2 — Spring MVC Integration and Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
