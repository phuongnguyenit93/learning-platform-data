# Designing Completed, Cancelled, and Back Outcomes

A child flow (*subflow*) typically handles a reusable portion of a journey: entering a shipping address, verifying identity, choosing a shipping method, or processing payment. When that portion finishes, the parent flow needs to know **whether the user completed the task, intentionally cancelled, or wants to go back to a previous step** in order to choose the right continuation.

In Spring Web Flow, these results should be designed as **end-states with meaningful IDs**. The end-state's ID becomes the result event received by the parent flow's `subflow-state`. If data needs to be returned, the end-state publishes additional values via `<output>`; the parent reads them via `currentEvent.attributes` in the matching transition.

This lesson belongs to the **Subflows and Reuse** chapter of the **SPRING_WEB_FLOW** module. It applies state, event, transition, and subflow modeling to manage multi-step journeys while connecting to form binding, validation, scopes, sessions, Spring MVC, transactions, testing, and recovery when a flow execution encounters errors.

After this lesson, you will be able to:

1. Distinguish **completed**, **cancelled**, and **back** outcomes at the child flow boundary.
2. Design end-state IDs as a stable outcome contract for callers.
3. Map each outcome to a distinct transition inside the parent flow's `subflow-state`.
4. Decide which data to return via `output` and which data to discard.
5. Distinguish an internal back event within the child flow from a `back` outcome that ends the child flow to return control to the parent flow.
6. Handle cancellation without accidentally deleting existing business data or causing irreversible side effects.
7. Test every outcome, output, binding, validation, retry, and expired flow execution scenario.

## 1. Three Outcomes Represent Three Different Intents

Consider a `checkout` parent flow that needs the user to enter a shipping address. It invokes the `addressCapture` child flow to enter, verify, and review the address.

The child flow can terminate with three fundamental intents:

| Outcome | Meaning | What Does the Parent Flow Usually Do? |
| --- | --- | --- |
| `completed` | User finished the work in the child flow and the result is ready for the next step | Receive verified data, save to parent draft, and continue |
| `cancelled` | User actively abandoned the current operation | Cancel the child step, go to a cancellation screen, or offer another action |
| `back` | User wants to leave the child flow to return to an earlier parent step | Return to the appropriate parent state, optionally retaining partial input |

Do not collapse all three outcomes into a single `done` event and rely on a boolean flag to infer what the user wanted. When outcomes are named explicitly, the parent flow's state machine is easier to read and test.

### Completed Does Not Mean the Entire Business Process Committed

`completed` only states that **the work owned by the child flow finished according to its contract**. For example, the child flow verified and normalized the address. The parent flow may still need to calculate shipping fees, recompute the order total, check inventory, or persist the order.

If the child flow performs an operation with side effects, define precisely when those side effects commit. An end-state named `completed` does not automatically create a transaction, nor does it guarantee external systems have finalized.

### Cancelled Does Not Mean Back

`cancelled` expresses that the user wants to abandon the operation. `back` expresses that the user wants to continue the journey from a prior step. The two behaviors can have different data-retention policies:

- On `back`, the application may keep the draft so the user can return and edit it.
- On `cancelled`, the application may discard the child flow's temporary data.
- Parent flow data such as the shopping cart or order in progress can still be preserved, unless the user chooses to cancel the entire checkout.

### Browser Back Is Not the Back Outcome

The browser's Back button may display a cached page or submit an old execution URL. It does not automatically emit a `back` event to Web Flow. The `back` outcome in this lesson is an **event explicitly ending the child flow**, produced by an application-defined transition.

## 2. Boundary Between Parent Flow and Child Flow

The child flow manages its internal states. The parent flow only needs to care about the outcomes published by the child.

```mermaid
sequenceDiagram
    participant P as Parent flow checkout
    participant C as Child flow addressCapture
    participant U as User
    participant S as Address Service

    P->>C: Launch subflow with orderId
    C->>U: Enter address
    U->>C: Continue
    C->>S: Verify and normalize
    S-->>C: Valid address
    C->>U: Review address
    alt Confirm completion
        U->>C: Confirm
        C-->>P: Event completed + output
        P->>P: Save address to order draft
    else Cancel operation
        U->>C: Cancel
        C-->>P: Event cancelled
        P->>P: Move to cancel-handling branch
    else Return to parent step
        U->>C: Back to delivery
        C-->>P: Event back + optional output
        P->>P: Return to delivery method selection
    end
```

The parent flow does not need to know whether the child has states named `editAddress`, `reviewAddress`, or `verifyAddress`. It only needs to know that the child can return `completed`, `cancelled`, or `back`, and which outputs may accompany each outcome.

This contract enables reuse: the same child flow can be invoked from checkout, an address management page, or an internal order creation workflow as long as callers adhere to the same input/outcome/output contract.

## 3. Result Events Are Produced from End-State IDs

In Spring Web Flow, when a child flow reaches an `end-state`, that end-state's ID becomes the result event returned to the parent flow's `subflow-state`.

Example:

```xml
<end-state id="completed"/>
<end-state id="cancelled"/>
<end-state id="back"/>
```

The parent flow can declare:

```xml
<subflow-state id="captureAddress" subflow="addressCapture">
    <transition on="completed" to="reviewOrder"/>
    <transition on="cancelled" to="addressCancelled"/>
    <transition on="back" to="chooseDeliveryMethod"/>
</subflow-state>
```

Names must match exactly:

| Child End-State ID | Parent Transition `on` |
| --- | --- |
| `completed` | `on="completed"` |
| `cancelled` | `on="cancelled"` |
| `back` | `on="back"` |

If the child terminates at `cancelled` while the parent only declares `on="cancel"`, the two names do not match. The parent flow will have no branch for the outcome the child just returned. Treat end-state IDs as part of the API, not arbitrary display labels.

**Result events differ from internal events.** Events such as `continue`, `edit`, and `confirm` inside the child's view-states are handled solely by the child. The parent never receives them directly. The parent only receives an event when the child reaches an end-state.

## 4. Designing the Outcome Contract Before Writing XML

Before implementing, create an outcome table for the child flow. For example, `addressCapture`:

| Outcome | When Is It Emitted? | Published Output | Parent Continues To |
| --- | --- | --- | --- |
| `completed` | Address is verified and user confirmed | `normalizedAddress`, `verificationId` | `reviewOrder` |
| `cancelled` | User chose to cancel address entry | None required | `addressCancelled` |
| `back` | User wants to return to shipping method selection | `partialAddress` if keeping draft is needed | `chooseDeliveryMethod` |
| `serviceUnavailable` | Verification service is temporarily unable to process | `retryAfterSeconds` if available | `addressRetry` |

A strong contract answers:

- Which outcomes can occur?
- Which conditions cause the child to emit each outcome?
- Which outputs are required per outcome?
- Which data is a draft and which data is confirmed?
- What will the parent do with each outcome?
- How are missing or wrong-typed outputs handled?
- Can retries repeat side effects?

You do not need to force every outcome to return the same set of outputs. `cancelled` may need no data; `completed` needs the normalized address; `back` only returns a draft if the parent asks to retain it.

## 5. Distinguishing Going Back Inside the Child from Returning `back` to the Parent

This is the easiest point to confuse when designing multi-screen flows.

Suppose the child has states:

- `editAddress`: enter address.
- `reviewAddress`: review address.
- `verifyAddress`: verify.
- End-states `completed`, `cancelled`, `back`.

There are two kinds of "going back":

**Going back inside the child:** the user is at `reviewAddress` and clicks Edit. The child transitions back to `editAddress` while remaining active. This is an internal transition:

```xml
<view-state id="reviewAddress" view="address/review">
    <transition on="edit" to="editAddress"/>
</view-state>
```

**Going back to the parent flow:** the user selects "Back to shipping method". The child ends at end-state `back`, and the parent receives the event and transitions to its previous state:

```xml
<view-state id="reviewAddress" view="address/review">
    <transition on="edit" to="editAddress"/>
    <transition on="backToDelivery" to="back"
                bind="false" validate="false"/>
</view-state>

<end-state id="back"/>
```

Do not use end-state `back` for an Edit button if the user should remain inside the child to update the address. Conversely, do not just transition to `editAddress` if the requirement is genuinely to close the child and return control to the parent.

## 6. Deciding Which Data Is Retained When Going Back

The `back` outcome does not have to return outputs. Choose the data policy based on the desired experience.

| Policy | What Does the Child Return? | What Does the Parent Do? |
| --- | --- | --- |
| Go back and discard unconfirmed edits | No output | Keep parent data from before opening the child |
| Go back and keep entered draft | Output `partialAddress` | Copy draft into parent's flow scope |
| Go back while keeping only selected fields | Output chosen values, e.g., `postalCode` | Update only the needed fields |
| Go back and reload from canonical source | Return only outcome `back` | Parent or next child invocation reloads from service |

If the child receives a mutable object from the parent and mutates it directly, data may already have changed even if the child ends with `back` or `cancelled`. When clear control is needed, have the child create its own draft, or pass an ID/input DTO and publish selected data via outputs.

## 7. Declaring Child Flow Inputs and Internal Variables

For example, the child receives `orderId` from the parent, then loads the order's address draft. The child owns the `addressDraft` object in its own flow scope.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="editAddress">

    <input name="orderId" type="java.lang.String"/>

    <var name="addressDraft"
         class="com.example.shipping.AddressDraft"/>

    <on-start>
        <evaluate expression="addressService.loadDraft(orderId)"
                  result="flowScope.addressDraft"/>
    </on-start>

    ...
</flow>
```

`orderId` is the child's input contract. `addressDraft` is the internal model managed by the child. Loading the draft is placed in `on-start`, so the object is not recreated on every view render.

When the parent calls the child, it maps the input:

```xml
<subflow-state id="captureAddress" subflow="addressCapture">
    <input name="orderId" value="flowScope.order.id"/>
    ...
</subflow-state>
```

The name `orderId` in the parent must match the input published by the child. The child still needs to verify access permission for the order; an input passed by the parent does not replace service-layer authorization.

## 8. Building a Child Flow with Three Outcomes

The following example shows a child with an entry screen, a review screen, and termination outcomes. The `AddressDraft`, `AddressService`, `AddressAction` classes and corresponding views are provided by the application.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="editAddress">

    <input name="orderId" type="java.lang.String"/>

    <var name="addressDraft"
         class="com.example.shipping.AddressDraft"/>

    <on-start>
        <evaluate expression="addressService.loadDraft(orderId)"
                  result="flowScope.addressDraft"/>
    </on-start>

    <view-state id="editAddress"
                view="address/edit"
                model="addressDraft">
        <binder>
            <binding property="recipientName"/>
            <binding property="phone"/>
            <binding property="street"/>
            <binding property="wardCode"/>
            <binding property="postalCode"/>
        </binder>

        <transition on="continue"
                    to="reviewAddress"
                    bind="true"
                    validate="true"/>

        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    validate="false"/>

        <transition on="backToDelivery"
                    to="back"
                    bind="true"
                    validate="false"/>
    </view-state>

    <view-state id="reviewAddress" view="address/review">
        <transition on="edit" to="editAddress"/>

        <transition on="confirm"
                    to="prepareAddress"
                    bind="false"
                    validate="false"/>

        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    validate="false"/>

        <transition on="backToDelivery"
                    to="back"
                    bind="false"
                    validate="false"/>
    </view-state>

    <action-state id="prepareAddress">
        <evaluate expression="addressAction.prepare(addressDraft)"/>
        <transition on="success" to="completed"/>
        <transition on="invalid" to="editAddress"/>
        <transition on="unavailable" to="serviceUnavailable"/>
    </action-state>

    <end-state id="completed">
        <output name="normalizedAddress"
                value="flowScope.addressDraft.normalizedAddress"/>
        <output name="verificationId"
                value="flowScope.addressDraft.verificationId"/>
    </end-state>

    <end-state id="cancelled"/>

    <end-state id="back">
        <output name="partialAddress"
                value="flowScope.addressDraft"/>
    </end-state>

    <end-state id="serviceUnavailable">
        <output name="retryAfterSeconds"
                value="flowScope.addressDraft.retryAfterSeconds"/>
    </end-state>
</flow>
```

How to read this:

- `continue` is an internal event moving from entry to review.
- `edit` is an internal event returning to the entry screen.
- `confirm` calls the action that prepares the final result.
- `completed`, `cancelled`, `back`, and `serviceUnavailable` are end-states; their IDs become the outcomes returned to the parent.
- `completed` publishes the normalized data.
- `cancelled` publishes no outputs.
- `back` publishes the draft if the parent wants to retain partial entries.
- `serviceUnavailable` returns a suggested retry delay, never a stack trace or internal error details.

### Why Does the Result-Preparing Action Come Before the End-State?

The review screen alone is not enough to conclude data is valid at the business level. The `addressAction.prepare` action can normalize the address, verify deliverability, and generate a verification ID. If the action returns outcome `invalid`, the child returns to the entry screen. If the service is unavailable, the child terminates with a dedicated outcome so the parent can decide how to recover.

The method invoked via `<evaluate>` must follow the action/outcome contract appropriate for your Web Flow version. In a real application, you can use a class implementing `Action` to return standardized events such as `success`, `invalid`, and `unavailable`.

## 9. Parent Flow Mapping `completed`, `cancelled`, and `back`

The parent flow calls `addressCapture` from `chooseDeliveryMethod`. Each outcome is handled with a dedicated transition.

```xml
<subflow-state id="captureAddress" subflow="addressCapture">
    <input name="orderId" value="flowScope.order.id"/>

    <transition on="completed" to="reviewOrder">
        <set name="flowScope.order.deliveryAddress"
             value="currentEvent.attributes.normalizedAddress"/>
        <set name="flowScope.order.addressVerificationId"
             value="currentEvent.attributes.verificationId"/>
    </transition>

    <transition on="cancelled" to="addressCancelled"/>

    <transition on="back" to="chooseDeliveryMethod">
        <set name="flowScope.order.addressDraft"
             value="currentEvent.attributes.partialAddress"/>
    </transition>

    <transition on="serviceUnavailable" to="addressRetry">
        <set name="flowScope.retryAfterSeconds"
             value="currentEvent.attributes.retryAfterSeconds"/>
    </transition>
</subflow-state>
```

Meaning of each branch:

- **completed:** parent receives the normalized address and verification ID, then transitions to order review.
- **cancelled:** parent moves to an explanation screen or next choice according to cancellation policy.
- **back:** parent returns to the shipping method selection state; if needed, it saves the draft returned by the child.
- **serviceUnavailable:** parent displays temporary unavailability status and enables bounded retries.

`currentEvent.attributes` only contains outputs declared by the corresponding end-state. Do not read `partialAddress` in the `completed` transition if `completed` does not declare that output. Do not read `verificationId` in the `cancelled` transition if the child does not publish it.

## 10. Complete Parent Configuration to See the Full Path

Condensed `checkout-flow.xml` example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="chooseDeliveryMethod">

    <var name="order"
         class="com.example.checkout.OrderDraft"/>

    <view-state id="chooseDeliveryMethod"
                view="checkout/delivery-method">
        <transition on="enterAddress" to="captureAddress"/>
        <transition on="cancelCheckout" to="checkoutCancelled"/>
    </view-state>

    <subflow-state id="captureAddress" subflow="addressCapture">
        <input name="orderId" value="flowScope.order.id"/>

        <transition on="completed" to="reviewOrder">
            <set name="flowScope.order.deliveryAddress"
                 value="currentEvent.attributes.normalizedAddress"/>
            <set name="flowScope.order.addressVerificationId"
                 value="currentEvent.attributes.verificationId"/>
        </transition>

        <transition on="cancelled" to="addressCancelled"/>

        <transition on="back" to="chooseDeliveryMethod">
            <set name="flowScope.order.addressDraft"
                 value="currentEvent.attributes.partialAddress"/>
        </transition>

        <transition on="serviceUnavailable" to="addressRetry">
            <set name="flowScope.retryAfterSeconds"
                 value="currentEvent.attributes.retryAfterSeconds"/>
        </transition>
    </subflow-state>

    <view-state id="addressCancelled"
                view="checkout/address-cancelled">
        <transition on="tryAgain" to="captureAddress"/>
        <transition on="leaveCheckout" to="checkoutCancelled"/>
    </view-state>

    <view-state id="addressRetry"
                view="checkout/address-retry">
        <transition on="retry" to="captureAddress"/>
        <transition on="back" to="chooseDeliveryMethod"/>
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="editAddress" to="captureAddress"/>
        <transition on="confirm" to="placeOrder"/>
        <transition on="cancelCheckout" to="checkoutCancelled"/>
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="orderService.place(order)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="checkout/completed"/>
    <end-state id="checkoutCancelled" view="checkout/cancelled"/>
</flow>
```

Overall diagram:

```mermaid
stateDiagram-v2
    [*] --> chooseDeliveryMethod
    chooseDeliveryMethod --> captureAddress: enterAddress
    captureAddress --> reviewOrder: completed
    captureAddress --> addressCancelled: cancelled
    captureAddress --> chooseDeliveryMethod: back
    captureAddress --> addressRetry: serviceUnavailable
    addressCancelled --> captureAddress: tryAgain
    addressCancelled --> checkoutCancelled: leaveCheckout
    addressRetry --> captureAddress: retry
    addressRetry --> chooseDeliveryMethod: back
    reviewOrder --> captureAddress: editAddress
    reviewOrder --> placeOrder: confirm
    placeOrder --> completed: success
    completed --> [*]
    checkoutCancelled --> [*]
```

The parent flow never touches the `editAddress` or `reviewAddress` states inside the child. It only knows `captureAddress` can end with the defined outcomes.

## 11. Distinguishing Subflow Cancellation from Overall Business Cancellation

A Cancel button inside the child may simply mean "stop entering this address." It does not necessarily mean "cancel the entire order."

| Action | Impact Scope | Example |
| --- | --- | --- |
| Cancel child operation | Closes child, discards in-progress child work | Stop changing the address |
| Back | Closes child, returns to earlier parent step | Return to choosing shipping method |
| Cancel checkout | Ends parent flow | User abandons the entire ordering process |
| Cancel an already-initiated transaction | May require compensation actions | Cancel a reservation or void a payment authorization |

Do not wire the child's `cancelled` event straight to the parent's `checkoutCancelled` end-state if business rules expect the user to still pick another shipping method. Let the parent decide what that outcome means.

### Cancellation Does Not Automatically Roll Back External Side Effects

If the child already created a reservation, hold, or payment authorization, ending the flow with `cancelled` does not automatically undo that action. A compensating service/action is required, such as releasing a reservation or voiding an authorization. Perform compensation only when the system confirms the side effect occurred and policy permits reversal.

For unsaved form input, cancellation may simply drop the internal draft. For committed data, a dedicated business workflow is required.

## 12. Distinguishing Back from the Edit Button and Browser Back

At least three distinct behaviors are casually called "back" in a UI:

1. **Editing data inside the child:** transition from `reviewAddress` to `editAddress`; the child stays active.
2. **Returning to the parent:** the child ends at end-state `back`; the parent receives the event and transitions states.
3. **Browser Back:** the browser shows a previous page or sends a request with an old URL/snapshot; it does not necessarily fire any Web Flow event.

Button labels in the UI do not define the state machine. What determines behavior is the event submitted and which transition handles that event.

If using JSF or Ajax, make sure the `backToDelivery` event is submitted to the active execution URL. Do not rely on `history.back()` to replace a subflow's `back` outcome, because that does not guarantee the parent receives any outcome or saves outputs.

## 13. Outputs per Outcome: Return Only What Callers Need

Outputs are declared on the end-state. Example:

```xml
<end-state id="completed">
    <output name="normalizedAddress"
            value="flowScope.addressDraft.normalizedAddress"/>
    <output name="verificationId"
            value="flowScope.addressDraft.verificationId"/>
</end-state>

<end-state id="back">
    <output name="partialAddress"
            value="flowScope.addressDraft"/>
</end-state>

<end-state id="cancelled"/>
```

The parent reads outputs in the matching transition:

```xml
<transition on="completed" to="reviewOrder">
    <set name="flowScope.order.deliveryAddress"
         value="currentEvent.attributes.normalizedAddress"/>
</transition>

<transition on="back" to="chooseDeliveryMethod">
    <set name="flowScope.order.addressDraft"
         value="currentEvent.attributes.partialAddress"/>
</transition>

<transition on="cancelled" to="addressCancelled"/>
```

Benefits of returning minimal outputs:

- The parent depends only on published data.
- The child can refactor its internal structure without breaking the parent.
- Required fields are easy to verify per outcome.
- Prevents accidentally sending tokens, internal data, or huge object graphs across flow boundaries.

If `partialAddress` is a mutable object, clarify ownership once the parent receives it. You can return an immutable DTO or a data copy instead of sharing a single object that both flows might mutate.

## 14. Handling Missing or Invalid Outputs

Suppose the `completed` outcome requires `normalizedAddress` and `verificationId`. If either output is null, the parent must not continue placing the order as if the address were verified.

You can check this in a parent action or decision:

```xml
<transition on="completed" to="validateAddressResult">
    <set name="flowScope.normalizedAddress"
         value="currentEvent.attributes.normalizedAddress"/>
    <set name="flowScope.verificationId"
         value="currentEvent.attributes.verificationId"/>
</transition>

<decision-state id="validateAddressResult">
    <if test="flowScope.normalizedAddress != null
              and flowScope.verificationId != null"
        then="reviewOrder"
        else="addressIntegrationError"/>
</decision-state>
```

This is a defensive checking example. An application can consolidate output validation into a mapper or action to keep XML concise. If a required output is missing, treat it as a cross-flow contract error, log the correlation ID, and route to an integration error branch.

Never replace a missing output with an empty string or default value and proceed to commit. That hides bugs and creates inconsistent business state.

## 15. Cancelling and Going Back When the Form Has Binding/Validation Errors

A realistic scenario: a user enters a malformed phone number, then wants to cancel or go back to the delivery step. If `cancel` or `back` transitions always bind and validate the entire form, the user can get trapped on the error screen.

You can configure transitions to skip binding/validation when leaving the child:

```xml
<transition on="cancel"
            to="cancelled"
            bind="false"
            validate="false"/>

<transition on="backToDelivery"
            to="back"
            bind="false"
            validate="false"/>
```

However, this means unbound edits may not be returned to the parent. If you want to retain partial edits when going back, pick a clear policy:

- Bind the fields to keep while disabling completion validation.
- Use an action to copy valid values into a partial DTO before ending.
- Do not return partial data if the user chose Cancel.
- Check conversion errors separately; `validate="false"` does not automatically make all binding errors disappear.

`cancelled` and `back` can have different binding policies. For instance, `back` preserves the entered draft while `cancelled` discards all edits. There is no need to force both transitions to share the same configuration.

## 16. Business Outcomes and Technical Exceptions

End-states should represent outcomes understood and categorized by the application. Unexpected exceptions must be handled by appropriate exception handlers and logging.

| Scenario | Appropriate Representation |
| --- | --- |
| Valid, normalized address | End-state `completed` |
| User abandons operation | End-state `cancelled` |
| User wants to return to delivery step | End-state `back` |
| Verification service temporarily unavailable, known status | Outcome `serviceUnavailable` |
| Address outside serviceable region | Can be a view-state prompt to edit or a dedicated business outcome |
| Bean configuration bug, `NullPointerException` | Exception handling, logging, and appropriate error page |
| Timeout, unclear whether service processed request | Indeterminate state; query by request/correlation ID before retrying |

Do not catch all exceptions and end the child with `cancelled`. Doing so misleads the parent into treating a system failure as an intentional user cancellation.

If the service returns a clear business status, the child can transition to the corresponding end-state. If an exception is uncategorized, let exception handling process and log the technical failure.

## 17. Retrying After `serviceUnavailable`

A temporarily unavailable outcome needs a retry policy:

- Maximum retry attempts.
- Minimum/maximum wait interval.
- Whether the user must re-confirm.
- Whether the previous request already produced side effects.
- Whether the same logical request keeps the same idempotency key.

The parent can display a retry screen:

```xml
<view-state id="addressRetry" view="checkout/address-retry">
    <transition on="retry" to="captureAddress"/>
    <transition on="back" to="chooseDeliveryMethod"/>
    <transition on="cancelCheckout" to="checkoutCancelled"/>
</view-state>
```

When retrying by re-opening the child, the parent should pass the same order ID and the same logical request identifier if the service needs to reconcile prior attempts. Do not generate a new idempotency key on every click if those clicks represent the same business operation.

If a timeout occurs after the service may have verified or reserved resources, query status before calling again. Never assume a timeout means the server did nothing.

## 18. Registry and Child Flow Names

The parent flow references the child via the flow ID registered in `FlowDefinitionRegistry`. Example:

```xml
<webflow:flow-registry id="flowRegistry"
                       xmlns:webflow="http://www.springframework.org/schema/webflow-config">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout-flow.xml"/>

    <webflow:flow-location
        id="addressCapture"
        path="/WEB-INF/flows/address/address-capture-flow.xml"/>
</webflow:flow-registry>
```

In the parent:

```xml
<subflow-state id="captureAddress"
               subflow="addressCapture">
    ...
</subflow-state>
```

The value `subflow="addressCapture"` must match the registry ID. The file path is neither the flow ID nor a public URL for the browser to invoke directly.

If the child flow is not loaded by the registry or the ID is wrong, the parent cannot launch the child; this failure happens before any `completed`, `cancelled`, or `back` outcome can occur.

## 19. Testing All Three Outcomes and Returned Data

Tests must prove both the **event ID** and the **output attributes**, plus the parent's behavior after receiving each outcome.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T1 | Parent calls child | Correct flow ID is launched |
| T2 | Parent passes `orderId` | Child receives the right input |
| T3 | Child completes verification | Ends at `completed` |
| T4 | Child `completed` has outputs | Parent receives `normalizedAddress` and `verificationId` |
| T5 | Parent receives `completed` | Transitions to `reviewOrder`, saves outputs into order draft |
| T6 | User cancels child | Ends at `cancelled` |
| T7 | Parent receives `cancelled` | Goes to `addressCancelled`, does not assume child completed |
| T8 | User returns to parent | Child ends at `back` |
| T9 | Parent receives `back` | Returns to `chooseDeliveryMethod` |
| T10 | `back` has partial output | Parent saves draft accurately if contract requires it |
| T11 | Edit address inside child | `reviewAddress` → `editAddress`, child stays active |
| T12 | Validation error then Back selected | Not blocked by required validation if policy allows |
| T13 | Service temporarily unavailable | `serviceUnavailable` outcome handled separately |
| T14 | Required output is null | Parent does not place order with incomplete result |
| T15 | Parent lacks transition for outcome | Test catches incomplete contract |
| T16 | Child throws unexpected exception | Not disguised as `cancelled` |
| T17 | Retry same request | No duplicate side effects created |
| T18 | Two independent parent executions | Inputs/outputs do not bleed across runs |
| T19 | Browser Back uses old execution | Stale/expired execution handled per policy |
| T20 | Child cancelled after side effect | Appropriate compensation action occurs if business rules require it |

### Outcome Testing Pseudocode

```text
startFlow("checkout")
  -> assertState("chooseDeliveryMethod")

submitEvent("enterAddress")
  -> assertCurrentState("captureAddress")
  -> assertSubflowId("addressCapture")

completeChildAt("completed",
  normalizedAddress = normalized,
  verificationId = "VERIFY-100"
)
  -> assertParentState("reviewOrder")
  -> assertFlowScope("order.deliveryAddress", normalized)
  -> assertFlowScope("order.addressVerificationId", "VERIFY-100")

startChildAgain()
completeChildAt("back", partialAddress = partial)
  -> assertParentState("chooseDeliveryMethod")
  -> assertFlowScope("order.addressDraft", partial)

startChildAgain()
completeChildAt("cancelled")
  -> assertParentState("addressCancelled")
```

This is pseudocode illustrating assertions, not a runnable test API. You can use Spring Web Flow test support to start flows, fire events, and inspect states/scopes; use mocked services to control results. HTTP or browser tests should verify forms, execution URLs, and actual button behavior.

### Testing Events and Outputs Separately

A test that only checks whether the parent reached `reviewOrder` can miss that `verificationId` was never passed. Assert:

1. The child ends at the right end-state.
2. The parent receives the exact event ID.
3. Attributes have the right names and values.
4. The transition action stores outputs into the right parent scope.
5. The next state can read that data.

Do the same for `back` and `partialAddress`. For `cancelled`, verify that the parent does not attempt to read unpublished outputs.

## 20. Diagnosing When the Parent Fails to Handle Outcomes Properly

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Parent never leaves `subflow-state` | Child has not reached an end-state | Check child's final state and transitions |
| Parent has no matching transition | End-state ID and `on` do not match | Compare outcome names verbatim |
| Parent enters right state but lacks address | Child omitted output or parent read wrong attribute | Check `<output name>` and `currentEvent.attributes` |
| `completed` yet output is null | Output expression points to wrong property or service didn't set value | Inspect object right before end-state |
| `back` loses draft | `back` end-state returns no output or parent doesn't store it | Check partial output contract |
| `cancelled` wipes entire order | Parent wired child cancel outcome to full checkout cancel | Separate cancellation states and policies |
| Edit button closes child | Used `back` end-state instead of internal transition | Point `edit` event to edit state inside child |
| Browser Back emits no outcome | Browser history is not a flow event | Submit event through current execution URL |
| Retry creates duplicate transactions | Each attempt creates a new request ID or lacks idempotency | Check service/provider contract |
| Technical error shown as Cancelled | Exception caught too broadly | Separate outcomes and exceptions |

Diagnostic procedure:

1. Verify the registry has the exact flow ID.
2. Verify the parent launched the right child.
3. Log the child state right before termination.
4. Check the transition leading to the end-state.
5. Compare the end-state ID against the parent's `transition on`.
6. Verify outputs are declared on the right end-state.
7. Verify output expressions and attribute names read by the parent.
8. Verify `<set>` actions store data into parent scope.
9. Verify handling branches distinguish `completed`, `cancelled`, `back`, and exceptions.
10. Check stale executions, timeouts, and retries if failures appear only after some delay.

## 21. Practice Exercise: Shipping Method Selection Child Flow

Create a `checkout` parent flow that calls a `shippingMethod` child flow.

The child flow includes steps to select a carrier, view the fee, and confirm. Design the outcomes:

| Outcome | Condition | Output |
| --- | --- | --- |
| `completed` | User confirms shipping method and fee is calculated | `methodId`, `shippingQuoteId`, `shippingFee` |
| `cancelled` | User cancels method selection | None required |
| `back` | User wants to return to address selection | `partialSelection` if keeping partial choice is needed |
| `quoteUnavailable` | Quote service is temporarily unavailable | `retryAfterSeconds` |

Practice requirements:

1. Register `shippingMethod` in `FlowDefinitionRegistry`.
2. Declare inputs `orderId` and the required verified address.
3. Use internal view-states for method selection and fee preview.
4. The Edit button returns to the previous state inside the child; the Back to Address button ends the child with outcome `back`.
5. The Cancel button ends with `cancelled`.
6. When finished, end-state `completed` publishes all three outputs.
7. Parent maps `completed` to `reviewOrder`, `back` to the address selection state, `cancelled` to the shipping-step cancellation screen, and `quoteUnavailable` to the retry screen.
8. Save the shipping method into the order draft only after validating the outputs.
9. Verify the quoted fee is still valid before placing the order; do not trust a stale quote past its expiration time.
10. Write tests for each outcome, missing outputs, browser Back, timeouts, retries, and two concurrent checkouts.

Expected deliverables: parent/child diagram, XML for both flows, outcome/output table, cancellation/back policy description, test matrix, and an explanation of side-effect boundaries.

## 22. Subflow Outcome Design Checklist

- [ ] Clear outcome contract defined before writing XML.
- [ ] `completed`, `cancelled`, and `back` represent three distinct intents.
- [ ] Each outcome is published via a stable end-state ID.
- [ ] Parent defines `transition on` matching each end-state ID.
- [ ] Internal child events are not confused with result events returned to parent.
- [ ] Edit button inside child uses an internal transition.
- [ ] Returning to parent ends the child with a dedicated outcome.
- [ ] Data retention/discard policy on Back is clearly defined.
- [ ] Outputs contain only data callers need and are declared on the appropriate end-states.
- [ ] Parent reads outputs via `currentEvent.attributes` and stores them in parent scope if needed.
- [ ] No assumption that child flow scope automatically merges into parent.
- [ ] Cancelling child does not automatically cancel the whole business process or roll back external side effects.
- [ ] Technical exceptions are not arbitrarily converted into a cancel outcome.
- [ ] Retries use a stable idempotency key and check state before repeating side effects.
- [ ] Tests cover every outcome, output, validation, timeout, and stale execution case.

**Conclusion:** designing `completed`, `cancelled`, and `back` outcomes lets a child flow return control to the parent flow through an easy-to-understand contract. `completed` signals the child's task is ready for the next step; `cancelled` signals the user abandoned the operation; `back` asks the parent to return to an earlier step. End-state IDs define the event, outputs carry required data, and parent transitions decide the next path. When internal navigation, business cancellation, and returning to the caller are cleanly separated, subflows become reusable without coupling parent flows to child internals.
