# Designing Event Names That Reflect User Intent

In the **Events and Transitions** chapter, this lesson focuses on naming events to describe what the user wants to accomplish in a Spring Web Flow journey. In the **SPRING_WEB_FLOW** module, flows are modeled with states, events, transitions, and subflows; therefore, event names form part of the contract between the UI and the flow definition. Clear names make transitions easier to read, behaviors easier to test accurately, and UI changes possible without losing the workflow's business meaning.

An event in Spring Web Flow is a signal sent to the current flow execution. When the flow is in a state, the engine searches for a transition matching that event, then runs actions and switches states per the definition. If an event is named after a button or a destination page, readers struggle to tell what the real business intent is.

## What Does an Event Express?

Consider a shipping address entry screen. The user may save the address, edit details, cancel the workflow, or continue to the review step. The UI might show a "Continue" button, yet the flow needs to understand the concrete action is saving the shipping address before moving to the review screen.

| Concept | Role | Example |
|---|---|---|
| State | Current position in the journey | **shippingDetails** |
| Event | Intent or signal sent to the flow | **saveShippingAddress** |
| Transition | Rule reacting to the event in the current state | Upon receiving **saveShippingAddress**, move to **reviewOrder** |
| Action | Work performed while handling the transition or state | Validate data, calculate shipping fee, persist selection |
| View | UI rendered for the state | **checkout/shipping** |

Events and transitions are related but not the same thing. An event is an input; a transition is the rule declared by the flow to process that input. An event only has meaning when evaluated in the context of the current state and flow rules.

~~~mermaid
flowchart TD
    A["User acts on form"] --> B["Send event ID"]
    B --> C["Current flow execution"]
    C --> D{"Current state"}
    D --> E["Find transition with matching on"]
    E --> F["Run action / check conditions"]
    F --> G["Switch state or enter subflow"]
    G --> H["Render next view"]
~~~

An event name should answer the question: **What is the user asking the flow to do?** It does not need to answer where the button sits on screen, whether the user clicked a mouse, or which page the flow will render afterward.

## Why Should Event Names Reflect Intent?

Event names are part of the interface between views and the flow definition. A view fires an event; the flow receives that exact event ID and finds a transition with the matching **on** attribute. When names carry business meaning, readers can understand behavior from the flow definition without opening UI templates to guess.

For example, **saveShippingAddress** makes it obvious that the user wants to save the shipping address. Even if the transition takes the flow to a review screen, the meaning remains accurate: switching screens is the result of saving, not the essence of the event itself.

Clear event names deliver several benefits:

- **Readable flows:** transitions show which business action leads to the next step.
- **Maintainable UIs:** you can change button text, swap JSP for Thymeleaf, or redesign layouts while keeping the event ID intact.
- **Easier testing:** test scenarios can fire intent-based events like **confirmOrder** or **cancelCheckout**.
- **Less confusion:** actions with different consequences—such as saving a draft, submitting an application, and cancelling an application—are not lumped under one generic event.
- **Shared language across roles:** flow authors, UI developers, and QA engineers can speak the same domain vocabulary.

Event names do not need to be long enough to describe an entire process. They just need to be specific enough to distinguish intents with different behavior.

## Practical Naming Conventions

A solid convention for user-emitted events is **verb + business object + distinguishing detail when needed**. Lower camelCase keeps formatting consistent with IDs commonly used in flow definitions.

| Intent | Suggested Event ID | Why It Is Clear |
|---|---|---|
| Save shipping address | **saveShippingAddress** | Names both the action and the target object being saved |
| Edit shipping address | **editShippingAddress** | Distinguishes editing from saving or cancelling |
| Confirm order | **confirmOrder** | Explicitly states the confirmation decision |
| Cancel checkout workflow | **cancelCheckout** | Indicates the scope being cancelled |
| Retry payment | **retryPayment** | States both the retry action and the object |
| Submit registration | **submitRegistration** | Distinguishes formal submission from saving a draft |
| Save draft | **saveDraft** | Clarifies that data is not yet formally submitted |

Guidelines for maintaining this convention:

1. **Start with a verb.** Use **saveProfile**, **submitApplication**, and **cancelBooking** to express action.
2. **Name the exact object.** If a flow handles multiple address types, **saveAddress** may be too broad; **saveBillingAddress** and **saveShippingAddress** distinguish the two intents.
3. **Keep meanings stable.** One event ID should not mean save in one place and confirm in another.
4. **Do not tie names to presentation details.** Event names must not depend on button position, page filename, view framework, or mouse clicks.
5. **Use consistent casing.** Pick lower camelCase and keep exact capitalization everywhere the event is declared and fired.
6. **Add qualifiers only when valuable.** Overly long names are hard to read; overly short names force maintainers to guess.

Event names are IDs matched by exact string equality. Therefore **saveProfile** and **saveprofile** must not be treated as interchangeable variants. Standardize spelling across flow definitions, forms, and tests.

## Avoid Naming After Buttons or Destination Pages

A name can work technically yet still create poor design clarity. The table below shows how to shift from UI-centric names to intent-based names:

| Weak or Ambiguous Name | Intent-Reflecting Name | Problem Solved |
|---|---|---|
| **clickNext** | **saveShippingAddress** | Decoupled from mouse clicks or a "Next" button |
| **button2** | **confirmOrder** | Decoupled from element order on the page |
| **goToReview** | **saveShippingAddress** | States the action without locking the event to a target screen |
| **submit** | **submitRegistration** | Clarifies which type of record is being submitted |
| **success** | **confirmPayment** | Avoids confusing display outcomes with user intent |
| **back** | **editShippingAddress** | Clarifies what the user wants to return and edit |

Words like **next**, **back**, or **submit** are not wrong in every application. They work fine when their meaning is unambiguous within the flow and causes no confusion with other actions. When workflows involve many business steps, more specific names typically lower cognitive overhead.

Also separate **UI labels** from **event IDs**. A label like "Next" can be translated into another language or changed to "Review Order"; the event ID **saveShippingAddress** remains unchanged because the intent sent to the flow did not change. Never use the exact UI button text as the event ID.

## Example: Naming Events for an Order Flow

Suppose an order flow has two main screens. The user enters a shipping address, then reviews the order. On the review screen, they can go back to edit the address, confirm the order, or cancel the workflow.

Start by listing intents per state:

| Current State | User Intent | Event ID | Expected Result |
|---|---|---|---|
| **shippingDetails** | Save address to review the order | **saveShippingAddress** | Move to **reviewOrder** |
| **shippingDetails** | Cancel the checkout workflow | **cancelCheckout** | End with cancelled outcome |
| **reviewOrder** | Edit the shipping address | **editShippingAddress** | Return to **shippingDetails** |
| **reviewOrder** | Confirm the order | **confirmOrder** | Advance to order processing |
| **reviewOrder** | Cancel the checkout workflow | **cancelCheckout** | End with cancelled outcome |

Reusing **cancelCheckout** across both states makes sense as long as it always means the same thing: the user wants to cancel the entire checkout workflow. If a button merely goes back to the previous screen to fix data, use **editShippingAddress** rather than overloading **cancelCheckout**.

The flow definition can express the primary transitions like this:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="shippingDetails"
                view="checkout/shipping"
                model="checkout">
        <transition on="saveShippingAddress" to="reviewOrder" />
        <transition on="cancelCheckout" to="cancelled" />
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="editShippingAddress" to="shippingDetails" />
        <transition on="confirmOrder" to="processing" />
        <transition on="cancelCheckout" to="cancelled" />
    </view-state>

    <action-state id="processing">
        <evaluate expression="orderService.placeOrder(checkout)"
                  result="flowScope.order" />
        <transition to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
~~~

This definition shows event names tied to intent, while the **to** attribute describes the target state. If the review screen is later renamed or replaced by a subflow, the **saveShippingAddress** event can remain unchanged as long as the action's meaning stays the same.

In the JSP view, the event buttons can be declared as follows:

~~~jsp
<form:form modelAttribute="checkout"
           action="${flowExecutionUrl}"
           method="post">
    <form:label path="street">Address</form:label>
    <form:input path="street" />

    <button type="submit" name="_eventId_saveShippingAddress">
        Next
    </button>
    <button type="submit" name="_eventId_cancelCheckout">
        Cancel Order
    </button>
</form:form>
~~~

The parameter name **_eventId_saveShippingAddress** fires the **saveShippingAddress** event ID, matching **on="saveShippingAddress"** in the flow definition. The execution URL supplied by Web Flow lets the next request resume the right flow execution. When multiple buttons submit from the same form, each button should fire the event matching its intent.

## Distinguishing Intents, Outcomes, and Technical Signals

Not every signal entering a flow is a direct user intent. When naming events, identify both the source and the meaning of the signal:

| Signal Type | Example | How to Interpret |
|---|---|---|
| User intent | **confirmOrder**, **cancelCheckout** | User requests an action to be performed |
| External service outcome | **paymentAuthorized**, **paymentDeclined** | Another system reports an outcome that occurred |
| Technical signal | **timeout**, **connectionLost** | Infrastructure or execution runtime detects a condition |

For user-triggered events, active verb phrases usually express intent best. For outcome signals from external systems, names like **paymentAuthorized** fit well because they describe an event that occurred. Do not force every signal type into one rigid pattern; what matters is that the name accurately reflects the source and meaning.

Specifically, a Spring Web Flow event ID is not automatically equivalent to a domain event published across the system. **confirmOrder** inside the flow is a signal asking the flow to process confirmation. A domain event such as **OrderConfirmed** typically represents the fact that an order was successfully confirmed. Publish domain events only after business processing truly completes per application rules.

## Event Names and Validation

Event names express intent, whereas validation checks whether data satisfies conditions to proceed. Avoid inventing events like **validAddress** or **invalidAddress** solely to describe form validation outcomes.

For example, the user fires **saveShippingAddress**. The flow receives the save request; validation checks postal codes, street addresses, and required fields. If invalid, the UI shows errors and the flow keeps the user on the entry step to correct them. Only when valid does the transition carry the journey to the review step per configuration.

This separation keeps event IDs stable as validation rules evolve. Adding a new required field does not require turning the **saveShippingAddress** intent into a new event.

## Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Multiple buttons with different meanings all fire **submit** | Flow cannot distinguish saving a draft from formal submission | Use distinct events like **saveDraft** and **submitRegistration** |
| Event ID does not match **on** attribute | Desired transition is never picked | Match exact strings across views and flow |
| Event name depends on button text | Changing language or UI copy breaks the contract | Keep event IDs stable; translate UI labels separately |
| Naming events after destination pages | Restructuring flow layout renders event names meaningless | Name events after user actions |
| Reusing one event for both Back and Cancel | Two actions with different business consequences merge into one | Distinguish **editShippingAddress** from **cancelCheckout** |
| Treating event IDs as authorization | Crafted requests can send inappropriate events | Verify state and permissions in flow/services before executing business logic |

Good names do not replace business validation. Users can manually craft requests with any event ID; therefore sensitive transitions—such as confirming payment, cancelling orders, or approving applications—must check permissions and preconditions on the server. Never rely on whether a button is hidden to decide whether a user is allowed to run an action.

## Workflow for Designing and Reviewing Event IDs

When starting a new flow or refining an existing one, use this sequence:

1. **List states.** Note every screen or processing step the flow can occupy.
2. **List intents in each state.** Ask what users can request at that step: save, edit, confirm, cancel, retry, or submit.
3. **Name each intent.** Use verbs and domain objects; avoid button or page names.
4. **Check for differing consequences.** If two actions lead to different business behaviors, give them separate events.
5. **Map events to transitions.** Ensure IDs fired by views match **on** values in the flow definition verbatim.
6. **Review signal sources.** Separate user intents, external service outcomes, and technical signals.
7. **Test all branches.** Exercise save, edit, cancel, confirm, invalid data, and requests carrying unsupported events.

A concise event glossary kept alongside design docs or flow comments helps teams preserve conventions as new states and subflows are added. This table should record event ID, meaning, emitting states, event source, and expected transitions.

## Testing the Contract Between View and Flow

Tests should verify both ends of the event contract:

- The view emits the right event ID when the user picks each action.
- The flow defines a matching transition in the current state.
- Events do not bypass validation or permission checks.
- Distinct intents like editing an address and cancelling an order take distinct branches.
- Changing UI labels or languages does not alter event IDs.
- Invalid or unsupported events are handled by the designed error mechanism.

For the order flow, for example, verify that **saveShippingAddress** brings the user to the review screen when data is valid; invalid data displays errors on the entry step; **editShippingAddress** returns to the address step; **cancelCheckout** ends with the cancelled outcome; and **confirmOrder** invokes the order service only after business preconditions pass.

When errors occur, compare the actual event ID in the request against the **on** attributes of the current state. If the strings differ, inspect button names or the view component firing the event. If the strings match yet behavior is wrong, inspect transitions, actions, conditions, and current state. Tracing this way pinpoints whether the defect lies in the view–flow contract or in business logic.

## Takeaways

- User-emitted event IDs should describe intent, such as **saveShippingAddress**, **confirmOrder**, or **cancelCheckout**.
- A transition is the rule handling an event in the current state; an event is not a target state name.
- Keep event IDs stable, consistent in casing, and independent of UI labels.
- Distinguish user intents from external system outcomes and technical signals.
- Validation, authorization, and business preconditions must still be checked on the server; event names simply clarify what the request means.
