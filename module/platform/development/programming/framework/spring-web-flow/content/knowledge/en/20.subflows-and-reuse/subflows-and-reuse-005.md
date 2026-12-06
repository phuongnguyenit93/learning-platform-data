# Receiving Outputs and Result Events from a Child Flow

In **Spring Web Flow**, a parent flow can delegate part of a journey to a child flow (*subflow*). The child flow handles its own screens, events, validation, and actions. When finished, the child flow returns a **result event** and can carry **output values** so the parent flow can continue its work.

For example, an order checkout flow calls a `payment` child flow. The child flow displays payment methods, validates details, calls the payment service, and terminates with one of the following outcomes: `paymentApproved`, `paymentDeclined`, `paymentCancelled`, or `paymentTemporarilyUnavailable`. The parent flow needs to know **which outcome occurred** and, if successful, receive a **payment reference code** to complete the order.

This lesson belongs to the **Subflows and Reuse** chapter of the **SPRING_WEB_FLOW** module. The focus is on the data exchange mechanism across flow boundaries: declaring inputs in the child flow, mapping inputs from the parent flow, declaring outputs on an end-state, receiving outputs in the `subflow-state` event, and selecting the next transition. The content also connects to states/events/transitions, scopes, validation, Spring MVC, transactions, security, and testing.

After this lesson, you will be able to:

1. Distinguish the **end-state ID** (result event) from an **output attribute** (result data).
2. Declare inputs for a child flow and pass data from a parent flow using `<input>`.
3. Declare outputs on `<end-state>` and read them via `currentEvent.attributes` in the parent flow.
4. Design multiple outcomes such as approved, declined, cancelled, and temporarily unavailable.
5. Preserve data properly via `flowScope` without relying on the child flow's internal scope after it ends.
6. Test event names, output values, missing-output scenarios, and safe retry handling.

## 1. A Child Flow Ends with a Meaningful Outcome

Suppose the parent flow `checkout` is processing an order. Before completing, it invokes the `payment` child flow to collect payment details.

The child flow can terminate along multiple paths:

| End-State ID in Child Flow | Business Meaning | Data That Can Be Returned |
| --- | --- | --- |
| `paymentApproved` | Payment was confirmed | Transaction reference code, approval timestamp |
| `paymentDeclined` | Provider declined the payment | Safe user message, public reason code |
| `paymentCancelled` | User actively cancelled the payment step | Usually no data needed |
| `paymentTemporarilyUnavailable` | Payment service is temporarily unable to process | Suggested retry delay or safe status code |

In Web Flow, when a child flow reaches an `end-state`, that end-state's ID becomes the **result event** received by the parent flow's `subflow-state`. The parent flow uses the event name in `<transition on="...">` to select the next branch.

In addition to the event ID, an end-state can declare one or more `<output>` elements. These outputs are attached to the **attributes of the result event**. Inside the parent flow's matching transition, you can read them via `currentEvent.attributes.<output-name>`.

The two pieces play distinct roles:

- **Event ID answers:** which outcome did the child flow finish with?
- **Output answers:** what data accompanies that outcome?

For example, `paymentApproved` is the event ID; `paymentReference` is an output attribute. Do not pack both the outcome type and data into a single string such as `"APPROVED:TX-123"`.

## 2. Exchange Diagram Between Parent Flow and Child Flow

```mermaid
sequenceDiagram
    participant P as Parent flow: checkout
    participant S as Child flow: payment
    participant U as User
    participant G as Payment Service

    P->>S: Invoke subflow, pass orderId and amount
    S->>U: Display payment method
    U->>S: Confirm
    S->>G: Request authorization
    G-->>S: Payment result
    alt Approved
        S->>S: Go to end-state paymentApproved
        S-->>P: Event paymentApproved + paymentReference
        P->>P: Save reference and continue completing order
    else Declined
        S->>S: Go to end-state paymentDeclined
        S-->>P: Event paymentDeclined + publicMessage
        P->>P: Show appropriate next action
    else User cancelled
        S->>S: Go to end-state paymentCancelled
        S-->>P: Event paymentCancelled
        P->>P: Return to appropriate step
    end
```

This flow shows that the parent flow **does not need to know any internal view-states** of the child flow. It only needs to know the completion contract published by the child flow: which end-states can occur and which outputs accompany each outcome.

That separation enables child flow reuse. A `payment` flow can be invoked from different parent flows as long as all callers agree on the same input/output/outcome contract.

## 3. Distinguishing Input, Result Event, and Output

| Element | Data Direction | Where Declared? | Example |
| --- | --- | --- | --- |
| Input | Parent flow → child flow | `<input>` in child flow and `<input>` mapping in parent's `<subflow-state>` | `orderId`, `amount` |
| Result event | Child flow → parent flow | Child's `<end-state>` ID; parent transition matches that ID | `paymentApproved` |
| Output | Child flow → parent flow | `<output>` inside child's end-state | `paymentReference` |
| Parent transition | Reaction to outcome | `<transition on="paymentApproved">` in parent's subflow-state | Go to `orderCompleted` |

Contract example:

```xml
<!-- Inside payment-flow.xml -->
<flow>
    <input name="orderId" type="java.lang.String"/>
    <input name="amount" type="java.math.BigDecimal"/>

    ...

    <end-state id="paymentApproved">
        <output name="paymentReference"
                value="flowScope.paymentResult.reference"/>
    </end-state>
</flow>
```

Parent flow passing inputs:

```xml
<!-- Inside checkout-flow.xml -->
<subflow-state id="pay" subflow="payment">
    <input name="orderId" value="flowScope.orderId"/>
    <input name="amount" value="flowScope.totalAmount"/>

    <transition on="paymentApproved" to="completeOrder">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference"/>
    </transition>
</subflow-state>
```

When the child flow terminates at `paymentApproved`, the parent flow receives the event along with the `paymentReference` attribute. The transition can copy that output into the parent's flow scope before proceeding.

**An output is not a parent flow variable automatically updated everywhere.** It arrives on the subflow's result event; the parent flow must actively read it and place it into a variable used by subsequent states.

## 4. Registering the Child Flow in FlowDefinitionRegistry

The `subflow` attribute of `<subflow-state>` references a **flow ID** recognized by the registry. Therefore, the child flow must be registered as a flow definition.

Spring XML example:

```xml
<webflow:flow-registry id="flowRegistry"
                       xmlns:webflow="http://www.springframework.org/schema/webflow-config">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout-flow.xml"/>

    <webflow:flow-location
        id="payment"
        path="/WEB-INF/flows/payment/payment-flow.xml"/>
</webflow:flow-registry>
```

In this example:

- `checkout` is the parent flow.
- `payment` is the child flow.
- `path` is the location of the flow definition file in the application.
- `subflow="payment"` in the parent flow must match the registry ID `payment`.

Actual configuration may use XML namespaces or Java configuration depending on the version. What must stay consistent is **the referenced flow ID** and **the flow definition loaded by the registry**. An XML file sitting in a project directory that has not been discovered by the registry does not automatically become a callable subflow.

Example layout:

```text
WEB-INF/
  flows/
    checkout/
      checkout-flow.xml
    payment/
      payment-flow.xml
```

Do not call the XML file URL directly from the browser. The parent flow invokes the child flow via `subflow-state`; the registry and `FlowExecutor` manage creating and resuming executions.

## 5. Declaring Inputs in the Child Flow

The child flow publishes the data it requires from callers using `<input>` at the root `<flow>` level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterPayment">

    <input name="orderId" type="java.lang.String"/>
    <input name="amount" type="java.math.BigDecimal"/>
    <input name="currency" type="java.lang.String"/>

    <var name="paymentDraft"
         class="com.example.payment.PaymentDraft"/>

    ...
</flow>
```

Inputs form the child flow's **inbound contract**. In child flow expressions, input values can be referenced by their declared names; if they need to be copied into another object or normalized, do so in an appropriate action.

For example, the child flow needs `orderId` to display the order number and `amount` so the user can confirm the total. It does not need to know whether the parent flow names its total variable `totalAmount` or `checkoutTotal`; mapping parent names to child input names is the responsibility of `<subflow-state>`.

### Choosing Minimal Inputs

Pass only the data the child flow truly needs. For example, payment only needs:

- The order ID.
- The server-calculated amount and currency.
- A logical request identifier for idempotency checks if required by the contract.

Do not pass the entire session object, the entire order graph, or unrelated sensitive data. If the child flow needs many fields, consider a cleanly structured input DTO rather than a scattered list of parameters.

### Data Types and Input Validation

`type` declares the expected type for an input. The parent flow must pass a compatible value; otherwise, launching the subflow may fail due to conversion or type mismatch. Even when an input has a declared type, the child flow must still enforce business invariants and authorization checks. Do not treat data coming from a parent flow as unconditionally trusted just because it did not come directly from a form inside the child flow.

## 6. Mapping Inputs in the Parent Flow's subflow-state

In the parent flow, `<subflow-state>` calls the child flow and maps each input:

```xml
<subflow-state id="pay" subflow="payment">
    <input name="orderId"
           value="flowScope.orderId"/>

    <input name="amount"
           value="flowScope.totalAmount"/>

    <input name="currency"
           value="flowScope.currency"/>

    <transition on="paymentApproved" to="completeOrder"/>
    <transition on="paymentDeclined" to="paymentRejected"/>
    <transition on="paymentCancelled" to="cancelled"/>
</subflow-state>
```

How to read this:

- `name` must match the input name declared by the child flow.
- `value` is an expression pulling data from the parent flow's context.
- Each `<input>` passes one value into the child flow.
- Transitions in `subflow-state` wait for **child flow completion events**, not every internal event in child view-states.

Do not write:

```xml
<!-- Contract mismatch: input name does not match child flow declaration. -->
<input name="total" value="flowScope.totalAmount"/>
```

if the child flow only declares `<input name="amount" .../>`. When names do not match, required inputs may not be supplied properly and the child flow may fail on startup or miss expected values.

### Is Input a Reference or a Copy?

When passing a mutable object as an input, do not assume Web Flow always deep-copies the object. Depending on the expression, data type, and mapping configuration, the child flow may receive the same object reference. If the child flow mutates that object, the parent flow may observe the changes. To avoid unpredictable side effects:

- Prefer passing IDs or immutable input DTOs.
- If edits are needed, create a separate draft inside the child flow.
- Return only necessary results via outputs.
- Write tests to verify object-sharing behavior if sharing a reference intentionally.

## 7. Declaring Outputs in the Child Flow's end-state

An `end-state` can publish returned data through `<output>` elements:

```xml
<end-state id="paymentApproved">
    <output name="paymentReference"
            value="flowScope.paymentResult.reference"/>
    <output name="approvedAt"
            value="flowScope.paymentResult.approvedAt"/>
</end-state>
```

When the child flow ends at this state:

- The event ID is `paymentApproved`.
- Event attribute `paymentReference` holds the value from the declared expression.
- Event attribute `approvedAt` holds the approval timestamp.
- The parent flow can read these values in the transition handling the `paymentApproved` event.

Another end-state can return different outputs:

```xml
<end-state id="paymentDeclined">
    <output name="publicMessage"
            value="flowScope.paymentResult.publicMessage"/>
    <output name="publicReasonCode"
            value="flowScope.paymentResult.publicReasonCode"/>
</end-state>

<end-state id="paymentCancelled"/>
```

`paymentCancelled` declares no outputs because the caller only needs to know the user cancelled. There is no need to return an empty string as a placeholder for an absent output.

**Choose outputs intentionally:** publish only the data the parent flow needs. Do not return card numbers, CVVs, access tokens, stack traces, internal provider details, or the entire payment object if only a reference code is needed.

## 8. Receiving Outputs as Event Attributes in the Parent Flow

Suppose the child flow terminates with:

```xml
<end-state id="paymentApproved">
    <output name="paymentReference"
            value="flowScope.paymentResult.reference"/>
</end-state>
```

The parent flow declares the matching transition:

```xml
<subflow-state id="pay" subflow="payment">
    <input name="orderId" value="flowScope.orderId"/>
    <input name="amount" value="flowScope.totalAmount"/>

    <transition on="paymentApproved" to="completeOrder">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference"/>
    </transition>
</subflow-state>
```

Here:

- `on="paymentApproved"` matches the child flow's end-state ID.
- `currentEvent` is the result event currently being handled by the parent flow.
- `currentEvent.attributes.paymentReference` retrieves the output named `paymentReference`.
- `<set>` stores the output in the parent flow's flow scope for subsequent states to use.

You can read multiple outputs in the same transition:

```xml
<transition on="paymentApproved" to="completeOrder">
    <set name="flowScope.paymentReference"
         value="currentEvent.attributes.paymentReference"/>
    <set name="flowScope.paymentApprovedAt"
         value="currentEvent.attributes.approvedAt"/>
</transition>
```

Or use `<evaluate>` when transformation logic is needed:

```xml
<transition on="paymentApproved" to="completeOrder">
    <evaluate expression="paymentMapper.toReceipt(currentEvent.attributes)"
              result="flowScope.paymentReceipt"/>
</transition>
```

`paymentMapper` is an application-defined bean. If you use a mapper, validate required outputs before building the receipt; never turn missing attributes into a fake success result.

### Outputs Are Not Automatically Placed in the Parent's flowScope

A common misconception is that after a subflow ends, all variables in its `flowScope` get merged into the parent flow. That is not a contract to rely on. **Only outputs declared on the end-state** are intentionally published to the caller. The parent flow reads the event attributes and explicitly saves whichever values it needs.

## 9. Complete Child Flow: Payment with Multiple Outcomes

Example `payment-flow.xml`. The `PaymentDraft`, `PaymentResult` classes and `paymentService` bean are application-supplied components.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterPayment">

    <input name="orderId" type="java.lang.String"/>
    <input name="amount" type="java.math.BigDecimal"/>
    <input name="currency" type="java.lang.String"/>

    <var name="paymentDraft"
         class="com.example.payment.PaymentDraft"/>

    <view-state id="enterPayment"
                view="payment/enter"
                model="paymentDraft">
        <binder>
            <binding property="methodToken"/>
        </binder>

        <transition on="confirm" to="authorize"
                    bind="true" validate="true"/>
        <transition on="cancel" to="paymentCancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="reviewPayment" view="payment/review">
        <transition on="back" to="enterPayment"/>
        <transition on="authorize" to="authorize"/>
        <transition on="cancel" to="paymentCancelled"/>
    </view-state>

    <action-state id="authorize">
        <evaluate
            expression="paymentService.authorize(
                orderId,
                amount,
                currency,
                paymentDraft.methodToken
            )"
            result="flowScope.paymentResult"/>
        <transition on="success" to="classifyResult"/>
    </action-state>

    <decision-state id="classifyResult">
        <if test="flowScope.paymentResult.approved"
            then="paymentApproved"
            else="checkRetryable"/>
    </decision-state>

    <decision-state id="checkRetryable">
        <if test="flowScope.paymentResult.retryable"
            then="paymentTemporarilyUnavailable"
            else="paymentDeclined"/>
    </decision-state>

    <end-state id="paymentApproved">
        <output name="paymentReference"
                value="flowScope.paymentResult.reference"/>
        <output name="approvedAt"
                value="flowScope.paymentResult.approvedAt"/>
    </end-state>

    <end-state id="paymentDeclined">
        <output name="publicMessage"
                value="flowScope.paymentResult.publicMessage"/>
    </end-state>

    <end-state id="paymentTemporarilyUnavailable">
        <output name="retryAfterSeconds"
                value="flowScope.paymentResult.retryAfterSeconds"/>
    </end-state>

    <end-state id="paymentCancelled"/>
</flow>
```

The child flow publishes four outcomes. Internally it has two view-states and an action-state, yet the parent flow does not need to know any of those states. The caller only receives an event when the child flow reaches one of its end-states.

**Note on the example:** the service call expression is wrapped across lines for readability; in a real XML file, you may write the expression on a single line if required by the parser/schema or expression language configuration of your version. The service method must return a DTO with the corresponding properties and handle errors per the contract.

### Can an action-state Be Used Directly Instead of decision-state?

Yes. If the action or service returns a pre-classified event, you can transition directly from the action-state to the corresponding end-state. For example:

```xml
<action-state id="authorize">
    <evaluate expression="paymentAction.authorize(paymentDraft)"/>
    <transition on="approved" to="paymentApproved"/>
    <transition on="declined" to="paymentDeclined"/>
</action-state>
```

This is an **alternative approach**. The main example stores `PaymentResult` and uses a `decision-state` to make result classification explicit. Pick one consistent model; there is no need to both emit outcome events from the action and re-classify the same result in a `decision-state`.

## 10. Parent Flow Receiving Events and Outputs to Continue the Order

Example `checkout-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="reviewOrder">

    <var name="order"
         class="com.example.checkout.OrderDraft"/>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="pay" to="pay"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <subflow-state id="pay" subflow="payment">
        <input name="orderId" value="flowScope.order.id"/>
        <input name="amount" value="flowScope.order.totalAmount"/>
        <input name="currency" value="flowScope.order.currency"/>

        <transition on="paymentApproved" to="completeOrder">
            <set name="flowScope.order.paymentReference"
                 value="currentEvent.attributes.paymentReference"/>
            <set name="flowScope.order.paymentApprovedAt"
                 value="currentEvent.attributes.approvedAt"/>
        </transition>

        <transition on="paymentDeclined" to="paymentRejected">
            <set name="flowScope.paymentMessage"
                 value="currentEvent.attributes.publicMessage"/>
        </transition>

        <transition on="paymentTemporarilyUnavailable"
                    to="paymentRetry">
            <set name="flowScope.retryAfterSeconds"
                 value="currentEvent.attributes.retryAfterSeconds"/>
        </transition>

        <transition on="paymentCancelled" to="cancelled"/>
    </subflow-state>

    <action-state id="completeOrder">
        <evaluate expression="orderService.complete(order)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <view-state id="paymentRejected" view="checkout/payment-rejected">
        <transition on="tryAnotherMethod" to="pay"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="paymentRetry" view="checkout/payment-retry">
        <transition on="retry" to="pay"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="checkout/completed"/>
    <end-state id="cancelled" view="checkout/cancelled"/>
</flow>
```

How it works:

1. `reviewOrder` receives the `pay` event and transitions to `subflow-state` `pay`.
2. Web Flow creates and launches the child flow with ID `payment` from the registry.
3. The `<input>` elements extract data from the parent's `flowScope.order` and supply them to the child flow's inputs.
4. The child flow handles the payment UI and business logic.
5. When the child flow reaches an end-state, that end-state's event ID is returned to `pay`.
6. The parent's transition matches the event ID and reads outputs via `currentEvent.attributes`.
7. The parent flow saves the outputs it wants to keep into `flowScope.order` or other variables, then transitions states.

If the child flow returns `paymentDeclined`, the parent moves to `paymentRejected`; if it returns `paymentCancelled`, the parent moves to `cancelled`. An event without a matching transition will not follow the expected branch; explicitly define transitions for every outcome the subflow can return.

### Why Save Outputs into `order` in the Parent Flow?

`paymentReference` is needed for the order completion step and may need to be displayed on the result page. `currentEvent.attributes` only holds the payload for the current event; saving it into the parent's model gives subsequent states a clear data location. There is no need to copy every output if the parent only uses it once.

## 11. Output Contract: Names, Types, Requiredness, and Safe Data

Outputs are an API between two flows. Therefore, design them like a versioned and tested contract.

| Output | Suggested Type | Required? | Purpose |
| --- | --- | --- | --- |
| `paymentReference` | `String` | Yes if approved | Transaction reference |
| `approvedAt` | `Instant` or suitable time type | Per contract | Approval timestamp |
| `publicMessage` | `String` | Yes if declined | Safe user message |
| `retryAfterSeconds` | `Integer` | Yes if retryable | Suggested wait duration |
| `internalProviderResponse` | Do not publish | No | Internal data unnecessary for callers |

A few rules:

- Use stable output names that describe business meaning rather than implementation details.
- Publish outputs only on the end-states that need them; do not force every end-state to return the same set of fields.
- Document which fields are required for each event outcome.
- Use DTOs/types compatible with the execution persistence/restoration mechanism if outputs are kept in scope.
- Never return secrets or internal provider data.
- If an output is a mutable object, specify who owns it and who may mutate it.
- If the contract changes, update the parent flow, child flow, and tests together.

### Outputs Without a Value

If an output expression evaluates to `null` or an output is omitted from the end-state, the parent may fail to receive essential data. Never treat null as a valid success value when the contract requires a payment reference.

You can validate outputs before calling the order-completion action:

```xml
<transition on="paymentApproved" to="validatePaymentOutput">
    <set name="flowScope.paymentReference"
         value="currentEvent.attributes.paymentReference"/>
</transition>

<decision-state id="validatePaymentOutput">
    <if test="flowScope.paymentReference != null"
        then="completeOrder"
        else="paymentIntegrationError"/>
</decision-state>
```

This is an example of defensive checking. In practice, you can validate types and validity inside a mapper or action instead of scattering conditions across XML. If a required output is missing, treat it as an integration/contract bug and log it for investigation rather than fabricating a dummy transaction code.

## 12. Result Events Are Not Internal Child Flow Events

Suppose the child flow has:

- `enterPayment` with event `confirm`.
- `reviewPayment` with event `authorize`.
- `authorize` action-state with event `success`.
- End-state `paymentApproved`.

The parent flow **does not** directly receive `confirm`, `authorize`, or `success`. Those events are handled inside the child flow. Only when the child reaches an end-state is the subflow's result event returned to the caller.

| Event or State | Where Handled | Visible to Parent Flow? |
| --- | --- | --- |
| `confirm` from payment form | View-state inside child | No |
| `authorize` from review screen | View-state inside child | No |
| `success` from child action-state | Internal to child, leads to decision | No |
| `paymentApproved` | Child end-state | Yes, as result event |
| `paymentDeclined` | Child end-state | Yes |
| `paymentCancelled` | Child end-state | Yes |

Do not write `on="confirm"` transitions in the parent expecting them to catch the child's confirm button. The parent only handles outcomes published by the child. This layering keeps the parent flow decoupled from the child's view layout or internal event names.

## 13. Distinguishing Business Outcomes from Technical Exceptions

A child flow can terminate with well-defined business outcomes:

- Payment approved.
- Payment declined.
- User cancelled.
- Service temporarily unavailable, already categorized.

These cases can be explicit end-states/outcomes. Meanwhile, unhandled exceptions such as configuration bugs or infrastructure failures should not automatically turn into `paymentDeclined`.

| Scenario | Appropriate Representation |
| --- | --- |
| Provider declines card per business rules | End-state `paymentDeclined` |
| User clicks Cancel | End-state `paymentCancelled` |
| Provider times out with a safe retry policy | Outcome `paymentTemporarilyUnavailable` if categorized by service |
| Timeout after provider may have captured funds | Indeterminate state; look up by idempotency key before retrying |
| Bean configuration error or `NullPointerException` | Exception handling/logging; do not disguise as a decline |
| Invalid input amount | Validation or input contract error before authorizing |

Do not catch every exception and route to an end-state named `paymentDeclined`. Doing so hides technical errors and causes the parent flow to display misleading messages. If the child needs to convert categorized errors into an outcome, catch only the specific exception types and ensure the service has determined transaction status.

### Indeterminate Results After Timeouts

Especially with payments, a timeout does not mean the transaction was never processed. If the provider already charged the card but the response was lost, retrying with a new idempotency key could charge the customer twice.

Safe design:

1. The parent flow passes a stable logical request ID into the child.
2. The child preserves that ID across attempts.
3. The payment service sends the same idempotency key to the provider if supported.
4. On retry, the service queries the prior result or replays the same key per contract.
5. Only return `paymentApproved` when there is verified evidence of success.
6. If still indeterminate, return an appropriate recovery state or let an exception handler handle it; do not falsely claim it was declined.

## 14. Scopes of Parent and Child Flows After the Subflow Ends

Parent and child flows have separate execution contexts. Child-internal data does not automatically become parent data.

| Data | Where Stored While Child Runs | After Child Ends |
| --- | --- | --- |
| `paymentDraft` | Child's flow scope | Not directly accessible as an active parent model |
| `paymentResult` | Child's flow scope | Only values declared as outputs are exposed via the event |
| `orderId`, `amount` | Child's inputs | Parent still retains its original data |
| `paymentReference` | Output event attribute | Parent can copy it into its own flow scope |
| `order` | Parent's flow scope | Remains available as parent continues |
| Committed payment record | Database/provider | Persists outside both flows |

If the child needs to share data with parent/child flows across a broader conversation, `conversationScope` can be considered when it fits the model. However, **explicit inputs/outputs are usually easier to test and less coupled** for a contract between two flows. Never use conversation scope as a dumping ground for variables without clear ownership.

### Are Output Objects Mutable?

If an output returns a mutable DTO, parent and child may reference the same object depending on how mapping works. An immutable DTO or a simple data copy reduces the risk of the parent accidentally mutating results produced by the child. In particular, never pass a JPA entity attached to a persistence context, a connection, or an open resource across a subflow boundary.

## 15. Nested Flows and Multi-Layer Contracts

A parent flow can call a child flow, and the child flow can in turn call another subflow. For example:

```mermaid
flowchart TD
    A["checkout"] --> B["payment"]
    B --> C["verifyIdentity"]
    C --> D["End-state verified"]
    D --> E["payment continues authorization"]
    E --> F["paymentApproved + paymentReference"]
    F --> G["checkout receives event and output"]
    G --> H["completeOrder"]
```

In this structure:

- `verifyIdentity` returns an outcome and outputs to `payment`.
- `payment` uses the verification result to decide whether to proceed with authorization.
- When `payment` finishes, `checkout` only sees the contract published by `payment`.
- Outputs from a grandchild flow do not automatically jump across two boundaries into the grandparent flow. Each layer must receive and re-publish any values needed by the next caller.

For example, if `verifyIdentity` returns `identityVerified` with output `verificationId`, the `payment` flow can store it in its own scope. If `checkout` also needs `verificationId`, `payment` must include that value in the output of the appropriate end-state. This keeps each flow's API clean.

### Avoid Letting the Parent Depend on Child Internal Details

Do not let the parent inspect `paymentDraft.methodToken` or the child's `enterPayment` state ID. If the child changes its UI or authentication mechanism, callers should not have to change. The parent should rely solely on:

- Published inputs.
- Published result events.
- Published output attributes on each event.
- Result consistency guarantees.

## 16. Handling Multiple Outputs and Multiple Branches in the Parent Flow

A subflow can have several end-states, each returning its own set of outputs. The parent must define transitions for every outcome the caller needs to handle.

```xml
<subflow-state id="pay" subflow="payment">
    <input name="orderId" value="flowScope.orderId"/>
    <input name="amount" value="flowScope.totalAmount"/>

    <transition on="paymentApproved" to="completeOrder">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference"/>
        <set name="flowScope.approvedAt"
             value="currentEvent.attributes.approvedAt"/>
    </transition>

    <transition on="paymentDeclined" to="paymentRejected">
        <set name="flowScope.paymentMessage"
             value="currentEvent.attributes.publicMessage"/>
    </transition>

    <transition on="paymentCancelled" to="cancelled"/>

    <transition on="paymentTemporarilyUnavailable"
                to="paymentRetry">
        <set name="flowScope.retryAfterSeconds"
             value="currentEvent.attributes.retryAfterSeconds"/>
    </transition>
</subflow-state>
```

Do not use a single catch-all transition for every outcome when branches require different behavior. For example, `paymentDeclined` may allow choosing another method, `paymentCancelled` may cancel checkout, and `paymentTemporarilyUnavailable` needs a wait message and controlled retry.

If an outcome requires no outputs, the transition does not need to read any attributes. If a required output is missing, route execution to an integration error branch or handler with clear logging.

## 17. Security, Transactions, and Sensitive Data

Outputs from a child flow are server-side data, yet they must still follow security principles:

- **Inputs:** do not trust data merely because the parent flow passed it. The child/service must validate amount, order ownership, currency, and payment authorization.
- **Outputs:** return only reference codes, statuses, and data the caller needs. Never put payment tokens, full card numbers, CVVs, or raw provider responses into event attributes.
- **Authorization:** services verify the user has permission to operate on the passed order.
- **Transactions:** transaction boundaries for child/services must be designed explicitly; a child ending does not automatically guarantee external side effects committed in the same transaction as the parent.
- **Idempotency:** retrying or re-entering a subflow must not create duplicate charges. Keep request IDs stable for the same logical request.
- **Logging:** log event IDs, correlation IDs, and error categories; avoid logging sensitive payment details.
- **Output rendering:** escape displayed data in JSP/Facelets and never inject untrusted provider content directly into HTML.

In particular, the parent should never mark an order complete solely because it received an event named `paymentApproved` if a required output like `paymentReference` is missing or the order completion service has not succeeded. Verify the contract at the receiving point.

## 18. Testing the Input/Output/Outcome Contract

Tests must verify both the **event ID** and the **attributes**. Simply asserting that the parent reached `completeOrder` does not prove the reference code was passed properly.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T1 | Registry loads parent and child | IDs `checkout` and `payment` exist |
| T2 | Parent invokes `pay` | Child receives accurate `orderId`, `amount`, `currency` |
| T3 | Child reaches `paymentApproved` | Parent receives the right event ID |
| T4 | Approved includes output | `currentEvent.attributes.paymentReference` has value |
| T5 | Parent saves output | `flowScope.order.paymentReference` is accurate |
| T6 | Child reaches `paymentDeclined` | Parent transitions to `paymentRejected` |
| T7 | Declined includes public message | Parent receives the right safe message |
| T8 | User cancels child | Parent handles `paymentCancelled` |
| T9 | Child returns retryable | Parent shows retry instructions |
| T10 | End-state missing required output | Does not falsely complete order; contract error caught |
| T11 | Wrong output name in parent | Test catches missing attribute |
| T12 | Child has not finished | Parent stays at subflow-state, receives no premature outcome |
| T13 | Unexpected exception in child | Follows exception handling, not disguised as decline |
| T14 | Invalid/negative input amount | Rejected by validation/service |
| T15 | Retrying same payment request | Does not charge or record transaction twice |
| T16 | Two distinct parent executions | Inputs/outputs do not leak across runs |
| T17 | Output contains sensitive data | Fields outside contract are not published |
| T18 | Child nests grandchild flow | Outputs propagate only through explicitly declared layers |

### Parent Flow Testing Pseudocode

```text
startFlow("checkout")
  -> currentState == "reviewOrder"

mockPaymentApproved(
  paymentReference = "PAY-REF-1001",
  approvedAt = fixedInstant
)

submitEvent("pay")
  -> childFlowId == "payment"
  -> childInput.orderId == parentFlow.order.id
  -> childInput.amount == parentFlow.order.totalAmount

completeChildAt("paymentApproved")
  -> parentCurrentState == "completeOrder"
  -> parentFlowScope.paymentReference == "PAY-REF-1001"
  -> parentFlowScope.approvedAt == fixedInstant
```

This is pseudocode describing assertions, not a runnable test API. You can use Spring Web Flow's test support to launch the parent flow, drive subflows/events, and inspect scopes. For payment services, write dedicated unit/integration tests for transactions, idempotency, and ensuring sensitive data is not exposed.

### Directly Testing End-State Outputs

A child flow test should verify:

1. Inputs are received with the right names and types.
2. Actions produce a result with an approved status.
3. The child flow reaches `paymentApproved`.
4. The end-state publishes `paymentReference` and `approvedAt`.
5. The parent transition reads the exact output names.
6. When declined, other end-states do not accidentally emit approved outputs.
7. When a required value is missing, the test fails rather than accepting null.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing event ID with output name | Parent transition fails to match outcome | Event ID comes from the `end-state` ID |
| Declaring output on view-state instead of end-state | Caller never receives expected contract output | Declare `<output>` on the `end-state` |
| Parent omits transition for an end-state | Outcome has no handling branch | List all public end-states and define transitions |
| Input name does not match child name | Child lacks data or fails on startup | Reconcile `<input>` on both sides |
| Reading `paymentReference` directly as a parent variable | Value does not exist in parent scope | Read `currentEvent.attributes.paymentReference` |
| Assuming child's `flowScope` merges into parent | Parent couples to child internals | Use only end-state outputs |
| Output is null yet parent still completes | Transaction data is missing | Validate required outputs before completing |
| Passing mutable object and modifying it in child | Unexpected side effects in parent | Use DTOs/IDs and explicit outputs |
| Handling internal child events in parent | Parent never receives those events | Transition only on end-state outcomes |
| Catching all exceptions as `paymentDeclined` | Hides infrastructure bugs, shows wrong message | Separate exception handling from outcomes |
| Retries generate new request IDs | Risk of duplicate charges | Keep idempotency key stable |
| Outputs contain raw provider responses | Leaks internal/sensitive data | Use minimal public DTOs |

### Diagnostic Checklist in Order

When the parent does not receive the expected result, check:

1. Is the child flow registered in the registry under the right ID?
2. Does `subflow="..."` match that ID?
3. Do input names and types match on both sides?
4. Did the child flow actually reach an end-state?
5. Does the end-state ID match the parent's `transition on`?
6. On which end-state was the output declared?
7. Does the attribute name read by the parent match `<output name>`?
8. Did the transition action save the value into the parent's scope?
9. Is the output null or the wrong type?
10. Is the failure a technical exception rather than a business outcome?

## 20. Practice Exercise: Shipping Address Verification Child Flow

Build a `checkout` parent flow that calls an `addressVerification` child flow before creating a shipment.

**Child flow inputs:**

- `orderId`: order identifier.
- `postalCode`: postal code entered by the user.
- `addressDraft`: address DTO to verify, if required by the contract.

**Child flow end-states:**

| End-State | Meaning | Output |
| --- | --- | --- |
| `addressVerified` | Address verified | `normalizedAddress`, `verificationId` |
| `addressRejected` | Address invalid / unserviceable | `publicMessage` |
| `addressCancelled` | User cancelled | None required |
| `verificationUnavailable` | Verification service temporarily unavailable | `retryAfterSeconds` |

The parent flow needs to:

1. Pass inputs via `<subflow-state>`.
2. Wait for the result event ID from the child flow.
3. On `addressVerified`, read `currentEvent.attributes.normalizedAddress` and `verificationId` and store them in the parent's flow scope.
4. On `addressRejected`, display a safe reason and allow editing the address.
5. On `addressCancelled`, return to the appropriate step.
6. On `verificationUnavailable`, show bounded retry instructions.
7. Only create the shipment after the service re-validates the address and access permissions.
8. Test missing output, mismatched input name, expired execution, and two concurrent checkouts.

Expected deliverables include a parent/child diagram, flow XML for both sides, an input/output/outcome table, DTO/action code, and tests verifying both events and attributes.

## 21. Pre-Completion Checklist

- [ ] Child flow is registered in the registry with a stable ID.
- [ ] `subflow-state` references the exact child flow ID.
- [ ] Inputs are declared at the root of the child flow.
- [ ] Parent `<input>` mappings have matching names and source expressions.
- [ ] Child flow validates inputs and permissions at the appropriate layer.
- [ ] Each public result has its own end-state with a meaningful ID.
- [ ] Outputs are declared in the appropriate end-state.
- [ ] Parent `transition on` matches the end-state ID.
- [ ] Parent reads outputs via `currentEvent.attributes`.
- [ ] Outputs needed beyond the transition are saved into the parent's scope.
- [ ] No assumption that child internal scope automatically merges into parent.
- [ ] Declined/cancelled/retryable branches are handled separately.
- [ ] Unexpected exceptions are not disguised as business outcomes.
- [ ] Outputs contain no sensitive information or unnecessary internal data.
- [ ] Retries use the same idempotency key for the same logical request.
- [ ] Tests cover input mapping, event IDs, output attributes, null outputs, and exceptions.

**Conclusion:** communication between a parent flow and a child flow in Spring Web Flow should be designed as an explicit contract. **Inputs** state what the child needs; **end-state IDs** state which outcome the child finished with; **end-state outputs** carry result data back as event attributes; and **parent transitions** decide how to continue. When these parts are consistently named and tested on both sides, subflows can be reused without coupling parent flows to the child's internal states or variables.
