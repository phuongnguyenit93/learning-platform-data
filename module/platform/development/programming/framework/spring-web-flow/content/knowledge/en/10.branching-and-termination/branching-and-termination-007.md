# Using `end-state` IDs as Outcomes Returned to Parent Flows

When a parent flow invokes a child flow (*subflow*), the child flow can manage multiple screens, events, and actions on its own. The parent flow does not need to know which `view-state`s the user passed through inside the child. What the parent needs to know is **which outcome the child flow ended with** so it can decide the next step.

Spring Web Flow uses the **`end-state` ID** to represent that outcome. When the child reaches an `end-state`, the `end-state` ID becomes the outcome event returned to the parent's `subflow-state`. The parent declares transitions whose `on` attribute matches that ID to pick a handling branch. If additional data needs to be sent back, the child declares `<output>` inside the `end-state`, and the parent reads it via `currentEvent.attributes` inside the corresponding transition.

This lesson belongs to the **Branching and Termination** chapter of the **SPRING_WEB_FLOW** module. It focuses on naming `end-state`s as a contract between child and parent flows, distinguishing outcomes from outputs, handling multiple termination branches, testing returned events, and diagnosing when the parent does not receive the right result. This is foundational for designing reusable multi-step journeys combining states, events, transitions, subflows, form binding, validation, scopes, and flow execution recovery.

After this lesson, you will be able to:

1. Explain why an `end-state` ID is used as the result returned from a child flow.
2. Distinguish `end-state` IDs from `view-state` IDs, `action-state` IDs, and internal events.
3. Declare multiple `end-state`s with clear business meanings.
4. Map each `end-state` ID to a corresponding transition in the parent flow's `subflow-state`.
5. Distinguish outcome IDs from data-carrying output attributes.
6. Design outcomes for completion, rejection, cancellation, going back, and classified business errors.
7. Test the parent/child contract and troubleshoot mismatched outcome names.

## 1. `end-state` Is the Termination Point of a Flow Execution

In a flow, states describe where an execution is currently active. A `view-state` typically renders a UI; an `action-state` runs an action; a `decision-state` picks a branch based on a condition; and an `end-state` terminates the flow execution.

For example, an address-verification child flow might contain these states:

- `enterAddress`: the user enters an address.
- `reviewAddress`: the user reviews it.
- `verifyAddress`: an action calls a verification service.
- `completed`: the address is verified and the child finishes.
- `rejected`: the address cannot be used.
- `cancelled`: the user aborts the operation.

The last three states are end-states. When the child reaches an end-state, the child's flow execution ends and returns the outcome to the caller waiting at `subflow-state`.

```mermaid
stateDiagram-v2
    [*] --> enterAddress
    enterAddress --> reviewAddress: continue
    reviewAddress --> enterAddress: edit
    reviewAddress --> verifyAddress: confirm
    verifyAddress --> completed: verified
    verifyAddress --> rejected: unsupported
    enterAddress --> cancelled: cancel
    reviewAddress --> cancelled: cancel
    completed --> [*]
    rejected --> [*]
    cancelled --> [*]
```

An `end-state` ID is not a button label. It is an identifier in the flow definition used to represent an outcome. Names can follow project conventions, but they should be stable, concise, and descriptive of the result.

## 2. The `end-state` ID Becomes the Subflow's Outcome Event

Suppose the child declares:

```xml
<end-state id="completed"/>
<end-state id="rejected"/>
<end-state id="cancelled"/>
```

The parent calls the child using:

```xml
<subflow-state id="verifyAddress"
               subflow="addressVerification">
    <transition on="completed" to="reviewOrder"/>
    <transition on="rejected" to="editAddress"/>
    <transition on="cancelled" to="checkoutCancelled"/>
</subflow-state>
```

How to read this:

1. The parent enters `subflow-state` `verifyAddress`.
2. Spring Web Flow launches the flow with ID `addressVerification`.
3. The child executes its internal states.
4. The child terminates at an `end-state`.
5. The `end-state` ID is returned as an outcome event to the parent.
6. The parent finds the transition whose `on` matches the outcome ID and transitions to the target state.

Therefore, `on="completed"` must exactly match `id="completed"` on the child's `end-state`. If the child changes the ID to `verified` while the parent still waits for `completed`, the contract is broken.

**The parent does not receive the child's internal events.** Events like `continue` in `enterAddress` or `confirm` in `reviewAddress` are handled inside the child. The parent only receives an outcome when the child ends at an `end-state`.

## 3. Distinguishing ID Types in a Flow

ID attributes appear on many XML elements, but they do not carry the same meaning.

| Element | Example ID | Meaning | Becomes Subflow Outcome? |
| --- | --- | --- | --- |
| `view-state` | `enterAddress` | Identifies a screen inside the child | No |
| `action-state` | `verifyAddress` | Identifies an action execution step | No |
| `decision-state` | `classifyResult` | Identifies a branching point | No |
| `end-state` | `completed` | Identifies the termination result of the child | Yes |
| `subflow-state` | `verifyAddress` in parent | Point where the parent calls and waits for the child | No; this is a parent state |
| `transition on` | `on="completed"` | Event the transition listens for | Must match the outcome if handling child results |

A common mistake is seeing a child `view-state` ID `completed` and assuming the parent will receive outcome `completed`. The parent only receives outcomes from an **`end-state`**. Regular state names do not automatically become returned events.

A flow definition can have multiple termination points by design. For contracts called from a parent, define clear IDs for every result that callers need to distinguish.

## 4. Designing Outcome Names by Business Meaning

`end-state` names should describe the outcome clearly, without exposing internal details of the child.

Example for an address-verification flow:

| End-state ID | Meaning | What Does the Parent Typically Do? |
| --- | --- | --- |
| `verified` | Address has been verified | Save normalized address and continue |
| `unsupported` | Address is outside the service area | Let user edit or choose another delivery method |
| `cancelled` | User cancelled the action inside the child | Return to the step-cancellation branch |
| `back` | User wants to return to the parent's previous step | Return to the delivery method selection screen |
| `temporarilyUnavailable` | Verification service is temporarily unable to process | Display a bounded retry option |

Some naming guidelines:

- Use words describing the result that occurred, such as `verified`, `declined`, `cancelled`.
- Avoid generic names like `done` or `result` if callers need to distinguish multiple branches.
- Do not name outcomes after internal views like `reviewPageClosed` when the real meaning is `verified`.
- Use consistent casing between child and parent.
- Renaming an outcome must be treated as a contract change, updating all callers together.

If a child flow is reused in multiple places, its outcome IDs form part of the flow's API. Good naming keeps parents decoupled from screen layouts and child implementation details.

## 5. Outcome and Output Are Two Different Concepts

The `end-state` ID answers **which outcome the child ended with**. Outputs answer **what additional data the child sends back to the parent**.

Example:

```xml
<end-state id="verified">
    <output name="normalizedAddress"
            value="flowScope.addressDraft.normalizedAddress"/>
    <output name="verificationId"
            value="flowScope.addressDraft.verificationId"/>
</end-state>
```

In this example:

- The outcome ID is `verified`.
- The first output is named `normalizedAddress`.
- The second output is named `verificationId`.

The parent receives event `verified` and reads the outputs:

```xml
<subflow-state id="verifyAddress"
               subflow="addressVerification">
    <transition on="verified" to="reviewOrder">
        <set name="flowScope.order.deliveryAddress"
             value="currentEvent.attributes.normalizedAddress"/>
        <set name="flowScope.order.addressVerificationId"
             value="currentEvent.attributes.verificationId"/>
    </transition>
</subflow-state>
```

Never stuff data into the ID such as `verified:ADDRESS-123`. The ID is a stable outcome identifier; data should be published via named outputs with explicit values.

### An Outcome Can Have No Outputs

If the user cancels, the parent may only need to know event `cancelled`:

```xml
<end-state id="cancelled"/>
```

The parent does not need to read any attributes. There is no need to declare empty outputs just to make every `end-state` look identical.

## 6. One `end-state` per Outcome the Parent Needs to Distinguish

Suppose an identity-verification child flow can succeed, fail business checks, or be cancelled. If the parent needs different handling, use three separate `end-state`s:

```xml
<end-state id="identityVerified">
    <output name="verificationReference"
            value="flowScope.verification.reference"/>
</end-state>

<end-state id="identityRejected">
    <output name="publicReason"
            value="flowScope.verification.publicReason"/>
</end-state>

<end-state id="cancelled"/>
```

Parent:

```xml
<subflow-state id="verifyIdentity"
               subflow="identityVerification">
    <transition on="identityVerified" to="continueCheckout">
        <set name="flowScope.identityReference"
             value="currentEvent.attributes.verificationReference"/>
    </transition>

    <transition on="identityRejected" to="identityHelp">
        <set name="flowScope.identityMessage"
             value="currentEvent.attributes.publicReason"/>
    </transition>

    <transition on="cancelled" to="checkoutCancelled"/>
</subflow-state>
```

If all cases ended in a single `end-state` `finished`, the parent would have to infer the result from an output like `status`. That approach can work when a contract genuinely wants a single outcome, but it usually complicates the parent flow whenever each branch behaves differently.

**Design decision:** if the parent needs to transition to different states, multiple `end-state` IDs are usually easier to read than a single generic `end-state` paired with a status string.

## 7. The Child Decides the Outcome After Business Processing

A child flow should not terminate successfully just because the user clicked a button. The child needs to determine the outcome based on validation and services.

Example:

```xml
<action-state id="verifyAddress">
    <evaluate expression="addressService.verify(addressDraft)"
              result="flowScope.verification"/>
    <transition on="verified" to="addressVerified"/>
    <transition on="unsupported" to="addressUnsupported"/>
    <transition on="temporarilyUnavailable" to="serviceUnavailable"/>
</action-state>

<end-state id="addressVerified">
    <output name="normalizedAddress"
            value="flowScope.verification.normalizedAddress"/>
    <output name="verificationId"
            value="flowScope.verification.id"/>
</end-state>

<end-state id="addressUnsupported">
    <output name="publicReason"
            value="flowScope.verification.publicReason"/>
</end-state>

<end-state id="serviceUnavailable">
    <output name="retryAfterSeconds"
            value="flowScope.verification.retryAfterSeconds"/>
</end-state>
```

This example assumes the action/service emits the corresponding classified outcomes. Ensure your application's bean and action contract actually return those events; not every service method returning a DTO automatically creates a transition event of the same name.

If the service returns a DTO, the child can store the DTO and then use a `decision-state` to select the `end-state`:

```xml
<action-state id="verifyAddress">
    <evaluate expression="addressService.verify(addressDraft)"
              result="flowScope.verification"/>
    <transition on="success" to="classifyVerification"/>
</action-state>

<decision-state id="classifyVerification">
    <if test="flowScope.verification.verified"
        then="addressVerified"
        else="checkRetryable"/>
</decision-state>

<decision-state id="checkRetryable">
    <if test="flowScope.verification.retryable"
        then="serviceUnavailable"
        else="addressUnsupported"/>
</decision-state>
```

Both approaches are design choices. Pick a clear action contract and test every path to its `end-state`.

## 8. The Parent Declares Transitions by `end-state` ID

In the parent flow, `subflow-state` is where it waits for an outcome. Example:

```xml
<subflow-state id="captureAddress"
               subflow="addressCapture">
    <input name="orderId" value="flowScope.order.id"/>

    <transition on="completed" to="reviewOrder"/>
    <transition on="unsupported" to="changeDelivery"/>
    <transition on="cancelled" to="deliveryCancelled"/>
    <transition on="back" to="chooseDeliveryMethod"/>
</subflow-state>
```

Each transition corresponds to an `end-state` ID that the child can return.

Do not write transitions for internal events of the child:

```xml
<!-- Not a child outcome if confirm is merely an event inside a view-state. -->
<transition on="confirm" to="reviewOrder"/>
```

If the child has an `end-state` ID of `completed`, the parent needs `on="completed"`. Event `confirm` would only be valid if the child itself terminated at an `end-state` with ID `confirm`—which is usually discouraged because it describes a user action rather than an outcome.

### The Parent Should Cover Every Published Outcome

If the child publishes `completed`, `unsupported`, `cancelled`, and `back`, the parent needs a policy for each outcome. Some outcomes may share a target state, but it is still worth declaring explicit transitions when their business meanings differ.

This lets reviewers look at the parent XML and know what the child can return. Whenever a new `end-state` is added to the child, review all callers to determine how they handle the new outcome.

## 9. Complete Child Flow: Address Verification

Example file `address-capture-flow.xml`. The `AddressDraft` class, `addressService` bean, and view templates are application components to be provided.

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
            <binding property="street"/>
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
    </view-state>

    <view-state id="reviewAddress" view="address/review">
        <transition on="edit" to="editAddress"/>
        <transition on="confirm" to="verifyAddress"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="verifyAddress">
        <evaluate expression="addressService.verify(addressDraft)"
                  result="flowScope.verification"/>
        <transition on="success" to="classifyVerification"/>
    </action-state>

    <decision-state id="classifyVerification">
        <if test="flowScope.verification.verified"
            then="completed"
            else="checkRetryable"/>
    </decision-state>

    <decision-state id="checkRetryable">
        <if test="flowScope.verification.retryable"
            then="temporarilyUnavailable"
            else="unsupported"/>
    </decision-state>

    <end-state id="completed">
        <output name="normalizedAddress"
                value="flowScope.verification.normalizedAddress"/>
        <output name="verificationId"
                value="flowScope.verification.id"/>
    </end-state>

    <end-state id="unsupported">
        <output name="publicReason"
                value="flowScope.verification.publicReason"/>
    </end-state>

    <end-state id="temporarilyUnavailable">
        <output name="retryAfterSeconds"
                value="flowScope.verification.retryAfterSeconds"/>
    </end-state>

    <end-state id="cancelled"/>
</flow>
```

Inside the child:

- `continue` and `edit` are internal events.
- `confirm` calls the verification action.
- `decision-state` selects the `end-state` based on the result.
- `completed`, `unsupported`, `temporarilyUnavailable`, and `cancelled` are public outcomes.

The parent does not need to know how many `view-state`s or `decision-state`s the child uses. If the child changes its UI while preserving the outcome and output contract, the parent requires no changes.

## 10. Parent Flow Receives Outcomes and Chooses the Next Branch

Example `checkout-flow.xml`:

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
    </view-state>

    <subflow-state id="captureAddress"
                   subflow="addressCapture">
        <input name="orderId" value="flowScope.order.id"/>

        <transition on="completed" to="reviewOrder">
            <set name="flowScope.order.deliveryAddress"
                 value="currentEvent.attributes.normalizedAddress"/>
            <set name="flowScope.order.addressVerificationId"
                 value="currentEvent.attributes.verificationId"/>
        </transition>

        <transition on="unsupported" to="changeDelivery">
            <set name="flowScope.addressMessage"
                 value="currentEvent.attributes.publicReason"/>
        </transition>

        <transition on="temporarilyUnavailable"
                    to="addressRetry">
            <set name="flowScope.retryAfterSeconds"
                 value="currentEvent.attributes.retryAfterSeconds"/>
        </transition>

        <transition on="cancelled" to="deliveryCancelled"/>
    </subflow-state>

    <view-state id="changeDelivery" view="checkout/change-delivery">
        <transition on="tryAgain" to="captureAddress"/>
        <transition on="chooseAnotherMethod" to="chooseDeliveryMethod"/>
    </view-state>

    <view-state id="addressRetry" view="checkout/address-retry">
        <transition on="retry" to="captureAddress"/>
        <transition on="back" to="chooseDeliveryMethod"/>
    </view-state>

    <view-state id="deliveryCancelled" view="checkout/delivery-cancelled">
        <transition on="resume" to="chooseDeliveryMethod"/>
        <transition on="cancelCheckout" to="checkoutCancelled"/>
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="confirm" to="placeOrder"/>
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="orderService.place(order)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="checkout/completed"/>
    <end-state id="checkoutCancelled" view="checkout/cancelled"/>
</flow>
```

The parent does three key things:

1. Calls the right flow ID `addressCapture`.
2. Defines transitions matching each `end-state` ID published by the child.
3. Stores needed outputs into the parent's scope before moving to the next state.

Child outputs do not automatically become variables in the parent's `flowScope`. The parent must read the attributes from the event and explicitly store them if subsequent states need them.

## 11. Flow Registry and Invoked Flow Names

The `subflow` attribute references a flow ID managed by `FlowDefinitionRegistry`. Example:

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

In the parent, `subflow="addressCapture"` must match the registry ID. Meanwhile, an `end-state` ID like `completed` belongs to the outcome contract inside the child flow. The two IDs are not directly related:

- Flow ID `addressCapture` identifies which flow definition to launch.
- `end-state` ID `completed` identifies the outcome returned when the child terminates.

Do not use XML file paths instead of flow IDs, and do not invoke flow definition files directly from the browser.

## 12. Business Outcomes vs. Technical Exceptions

An `end-state` ID should represent an outcome that the application understands and has classified. Unexpected technical exceptions should not automatically be turned into a business outcome such as `rejected` or `cancelled`.

| Scenario | Appropriate Representation |
| --- | --- |
| Address verified | `end-state` `completed` |
| Address outside service area | `end-state` `unsupported` or a dedicated business branch |
| User aborts operation | `end-state` `cancelled` |
| Service temporarily unavailable, classified status | `end-state` `temporarilyUnavailable` |
| Bean configuration error or `NullPointerException` | Exception handling and logging |
| Timeout where it is unclear whether service processed request | Look up status via correlation/idempotency key before retrying |

If you catch every exception and route the child to `end-state` `rejected`, the parent will display the wrong message and potentially overlook infrastructure failures. Convert errors into outcomes only when the service has explicitly classified them as business outcomes or recoverable states published by the contract.

Especially for payments/reservations, a timeout does not prove the transaction did not occur. Before letting the parent retry, look up the status by request identifier and keep the idempotency key stable.

## 13. Reading Output Attributes in Parent Transitions

Suppose a child `end-state` declares:

```xml
<end-state id="completed">
    <output name="reference"
            value="flowScope.result.reference"/>
    <output name="completedAt"
            value="flowScope.result.completedAt"/>
</end-state>
```

The parent reads them when handling the `completed` event:

```xml
<transition on="completed" to="nextStep">
    <set name="flowScope.reference"
         value="currentEvent.attributes.reference"/>
    <set name="flowScope.completedAt"
         value="currentEvent.attributes.completedAt"/>
</transition>
```

The name after `currentEvent.attributes.` must exactly match the `name` attribute in `<output>`. It does not have to match the source property name in the child.

For example, an output named `reference` can take its value from `flowScope.result.transactionReference`. The parent reads `currentEvent.attributes.reference`, not `transactionReference` directly.

### Outputs Are Only Valid on the Outcomes That Publish Them

If `end-state` `cancelled` does not declare `reference`, the parent must not attempt to read that attribute on the `cancelled` transition. The contract should document which outputs appear on which outcomes and which outputs are guaranteed to have values.

## 14. Designing Outcomes Without Outputs

Some outcomes only need to signal intent. For instance, the user cancels the address-selection step:

Child:

```xml
<end-state id="cancelled"/>
```

Parent:

```xml
<subflow-state id="captureAddress" subflow="addressCapture">
    <transition on="cancelled" to="addressCancelled"/>
</subflow-state>
```

The parent does not need to read any output. This is a simple, easy-to-test contract.

Similarly, a `back` outcome may return no data if the parent will reload information from a canonical source. Only add outputs when the caller genuinely needs to preserve partial input data.

## 15. Nested Subflows: Each Layer Publishes Its Own Contract

A child flow can call a grandchild flow. For instance, `checkout` calls `shipping`, and `shipping` calls `addressVerification`.

```mermaid
flowchart TD
    A["checkout (parent)"] --> B["shipping (child)"]
    B --> C["addressVerification (grandchild)"]
    C --> D["End-state verified"]
    D --> E["shipping receives event and output"]
    E --> F["shipping terminates at shippingReady"]
    F --> G["checkout receives event and output"]
    G --> H["reviewOrder"]
```

A grandchild flow's result does not automatically skip directly to the grandparent flow. Each layer must receive the outcome, read the needed outputs, and re-publish them via its own `end-state` if callers above need that data.

Example:

- `addressVerification` ends at `verified` with output `verificationId`.
- `shipping` receives event `verified` and stores the ID in its scope.
- When `shipping` finishes, it ends at `shippingReady` and declares outputs `shippingQuote` and `verificationId` if required by the contract.
- `checkout` only receives `shippingReady` and the outputs published by `shipping`.

This keeps each flow's boundaries clear, making them easy to change and test independently.

## 16. Keeping Outcome Names Stable When Flows Are Reused

When multiple parents invoke the same child, renaming an `end-state` can impact multiple callers.

For example, `addressCapture` is used from both checkout and an address-management screen. Both parents expect `completed`. If the child renames the `end-state` to `verified`, all callers must be updated.

Some contract management practices:

- Document the list of public `end-state`s in the child flow's documentation.
- Document the outputs corresponding to each `end-state`.
- Never reuse the same ID for two different meanings.
- If a breaking change is needed, consider introducing a new flow ID/version or updating all callers in lockstep.
- Test the parent for every outcome the child can return.
- Do not let internal `view-state`s become implicit dependencies of the parent.

`end-state` IDs are an internal API between flows. Treating them as a contract allows refactoring the child without breaking parent flows.

## 17. Testing `end-state` IDs and Parent Transitions

A proper test must verify **which `end-state` the child ended at**, **which outcome the parent received**, and **which state the parent transitioned to**.

| ID | Scenario | Expectation |
| --- | --- | --- |
| T1 | Parent calls child | Correct flow ID found by registry |
| T2 | Child moves through internal `view-state`s | Parent has not received an outcome yet |
| T3 | Child ends at `completed` | Parent receives `completed` event |
| T4 | Child ends at `unsupported` | Parent receives `unsupported` event |
| T5 | Child ends at `cancelled` | Parent receives `cancelled` event |
| T6 | `end-state` publishes outputs | Parent reads the right attributes |
| T7 | Output missing or null | Parent does not assume success |
| T8 | Parent lacks transition for an outcome | Test detects uncovered contract branch |
| T9 | Child changes `end-state` ID | Parent contract test fails until synchronized |
| T10 | Child has a `view-state` named like an outcome | Parent still receives only the `end-state` ID |
| T11 | Child throws unexpected exception | Exception handling runs, not faked as a business outcome |
| T12 | Child nests a grandchild flow | Each layer receives and publishes outcomes clearly |
| T13 | Two parent executions run concurrently | Outputs do not bleed across executions |
| T14 | Child is retried after timeout | No duplicate side effects created |
| T15 | Registry missing flow ID | Launch failure detected before waiting for outcome |

Pseudocode:

```text
startFlow("checkout")
  -> assertState("chooseDeliveryMethod")

submitEvent("enterAddress")
  -> assertState("captureAddress")
  -> assertSubflow("addressCapture")

submitChildEvent("continue")
  -> assertChildState("reviewAddress")
  -> assertParentStillWaiting()

submitChildEvent("confirm")
  -> childEndsAt("completed")
  -> assertParentState("reviewOrder")
  -> assertFlowScope("order.deliveryAddress", expectedAddress)
  -> assertFlowScope("order.addressVerificationId", "VERIFY-100")
```

This is pseudocode describing assertions, not a verbatim runnable test framework API. When implementing, use the test support of your Spring Web Flow version to start flows, send events, and inspect states/scopes; use mock services to drive each outcome.

### Dedicated Tests for Outcome Names

Write child tests proving the path to each `end-state`. Write parent tests with a controlled child/service to verify each `on` transition. Whenever adding or renaming an `end-state` ID, run all callers' contract tests.

## 18. Diagnosing When the Parent Receives the Wrong Result

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Parent stays on `subflow-state` | Child has not reached an `end-state` | Check the child's current state and transitions |
| Parent cannot find branch | `on` does not match `end-state` ID | Compare exact spelling and casing |
| Parent handles wrong outcome | Child uses generic or misleading ID | Review the outcome contract |
| Parent enters right state but misses data | `end-state` omits `<output>` or wrong attribute name | Cross-check `<output>` name with `currentEvent.attributes` |
| Output is null | Wrong source expression or service didn't populate value | Inspect object before `end-state` |
| Parent reads child's internal event | Confusing view event with `end-state` outcome | Only `end-state` IDs act as returned outcome events |
| Cannot launch child | Flow ID missing from registry | Check `subflow` and registry ID |
| Grandchild returns result but outer parent misses it | Middle layer did not re-publish output | Check each layer's contract |
| Technical error treated as `rejected` | Exception caught too broadly | Separate exceptions from business outcomes |

Verification checklist:

1. Confirm the child flow is registered in the registry under the right flow ID.
2. Confirm the parent is at the right `subflow-state`.
3. Note the child's state just before termination.
4. Check whether the child actually reached an `end-state`.
5. Match the `end-state` ID against the parent's `on` attribute.
6. Check that `<output>` is declared on the right `end-state`.
7. Match the output name with the `currentEvent.attributes` expression.
8. Confirm the parent transition saves the output into scope if subsequent states need it.
9. Separate business outcomes from technical exceptions.
10. Check retries, timeouts, and expired executions if the issue only appears over time.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking a `view-state` ID becomes the returned event | Parent waits for an outcome the child never emits | Use the `end-state` ID |
| `end-state` ID and transition `on` differ | Parent has no matching branch | Synchronize contract on both sides |
| Using one `done` outcome for everything | Parent must inspect many flags/statuses | Create separate `end-state`s when callers need different branches |
| Confusing outcome with output | Trying to pack data into event names | Use `<output>` for data |
| Parent reads output by source property name | Attribute does not exist | Read by `<output>` name |
| Thinking child `flowScope` merges into parent automatically | Parent lacks data after child ends | Copy outputs from `currentEvent.attributes` |
| Declaring `<output>` on a `view-state` | Caller does not receive output per `end-state` contract | Declare `<output>` inside `end-state` |
| Not handling a new `end-state` | Parent misses branch when child expands | Update contract tests and transitions |
| Catching exceptions into `cancelled` | Hides technical failures | Use dedicated exception handling |
| Renaming `end-state` without updating callers | Existing parent flows break | Version or update in lockstep |
| Grandchild returns output but child doesn't re-export | Grandparent receives no data | Each layer publishes needed outputs |

## 20. Hands-on Exercise: Coupon Verification Subflow

Build a parent flow `checkout` calling a child flow `couponVerification`.

The child flow takes inputs `orderId` and `couponCode`, lets the user review the code, and then invokes a verification service. Design these `end-state`s:

| End-state ID | Meaning | Outputs |
| --- | --- | --- |
| `accepted` | Code valid and applicable | `discountAmount`, `couponReference` |
| `invalid` | Code invalid or expired | `publicMessage` |
| `cancelled` | User aborts operation | Optional (none required) |
| `temporarilyUnavailable` | Check service unavailable | `retryAfterSeconds` |

Requirements:

1. Register flow ID `couponVerification` in `FlowDefinitionRegistry`.
2. Declare inputs at the child flow root.
3. Use internal `view-state`s for entering and reviewing the code.
4. Call the verification action/service before the child terminates.
5. `end-state` `accepted` publishes two outputs.
6. Parent maps `accepted` to `reviewOrder`, `invalid` to a code-edit screen, `cancelled` to a step-cancellation branch, and `temporarilyUnavailable` to a retry screen.
7. Parent reads outputs via `currentEvent.attributes` and saves them into the order draft.
8. Do not apply a discount if required outputs are missing or invalid.
9. Write tests for each `end-state`, transition `on` names, null outputs, exceptions, and retries.
10. Explain why an internal `confirm` event is not an outcome returned to the parent.

Expected deliverables: parent/child diagram, XML for both flows, outcome/output table, test matrix, and an explanation of the ID contract.

## 21. Pre-Completion Checklist

- [ ] Distinguished `end-state` from `view-state`, `action-state`, and `decision-state`.
- [ ] Every outcome the parent needs to distinguish has a clear `end-state` ID.
- [ ] Parent has `transition on` matching the child's `end-state` ID exactly.
- [ ] Internal child events are not confused with outcomes returned to the parent.
- [ ] Flow ID in `subflow` matches the ID in `FlowDefinitionRegistry`.
- [ ] Outputs are declared on their corresponding `end-state`s.
- [ ] Parent reads outputs via `currentEvent.attributes.<outputName>`.
- [ ] Parent saves outputs into its own scope if subsequent states need them.
- [ ] Did not assume child `flowScope` merges automatically into the parent.
- [ ] Business outcomes are separated from technical exceptions.
- [ ] New/renamed outcomes are updated across all callers.
- [ ] Tests exist for every `end-state`, transition, output, and missing-output case.
- [ ] Nested subflows pass contracts explicitly across each layer.
- [ ] Retries and timeouts do not create duplicate side effects.

**Conclusion:** An `end-state` ID is the outcome that a child flow returns to its parent flow. The parent uses `transition on` to recognize the outcome and select the next branch; if data is needed, the child publishes `<output>` and the parent reads it via `currentEvent.attributes`. When outcome names are stable, carry clear business meaning, and are tested on both sides, the parent flow depends only on the child's termination contract rather than its internal states.
