# Distinguishing View Refresh From Re-entering a State

In the **Execution Lifecycle** chapter, this lesson clarifies an important distinction when building applications with **Spring Web Flow**: a `view-state` can render multiple times during a single state entry, or the flow can exit a state and enter that same state again. Both situations look similar in the UI yet trigger different parts of the lifecycle.

Accurately distinguishing the two situations helps place actions at the right point, avoiding excessive data reloading, duplicate records, or unintended side effects. This aligns with the `SPRING_WEB_FLOW` module's goal: orchestrating multi-step journeys through states, events, transitions, and subflows while managing binding, validation, scopes, sessions, Spring MVC integration, testing, and error recovery.

## 1. A `view-state` Can Render Multiple Times

A flow is a process definition; a flow execution is a specific run of that definition. Inside an execution, the flow resides in one state at a time. For a `view-state`, the flow renders a view and pauses to wait for the user to submit the next event or request.

The key point is that **rendering a view is not the same as entering a state**. When a flow is already inside a `view-state`, the view can be re-rendered while the current state remains unchanged. Common examples:

- The user submits a form whose data fails binding or validation, so the flow re-displays the form to correct.
- A request asks the flow to re-display the current view.
- The view re-renders after an operation that updates only presentation data.

When re-rendering occurs without a transition leaving the state, the flow stays in the old state. Therefore, actions tied to state entry do not run again; actions tied to rendering run when the view is prepared for display again.

## 2. Three Hooks to Distinguish

Spring Web Flow provides three hooks commonly used to manage a state's lifecycle:

| Hook | When it runs | Appropriate usage |
| --- | --- | --- |
| `on-entry` | When the flow enters the state. Runs whenever the state is activated, including when a transition returns to the same state. | Preparing data or initializing state needed only at the start of a stay in the state. |
| `on-render` | Every time the `view-state` prepares to render the view. | Preparing display data needed on every render, such as fresh option lists or presentation details. |
| `on-exit` | When the flow leaves the state to move to another state, including a self-transition. | Releasing temporary resources or recording state exit when business rules require it. |

`on-entry` and `on-exit` belong to the state lifecycle. `on-render` is tied to rendering a `view-state`; it is not a replacement for entry actions and does not run when a flow is in an action state without rendering a view.

Typical lifecycle of a `view-state`:

```mermaid
flowchart TD
    A[Flow enters view-state] --> B[on-entry]
    B --> C[on-render]
    C --> D[Display view and wait for request]
    D --> E{Next request}
    E -->|Re-render, stay in current state| C
    E -->|Transition to another state| F[on-exit]
    F --> G[Enter target state]
    E -->|Self-transition back to same state| F
    G --> H[Target state on-entry]
```

The diagram shows the conceptual order. When entering a new `view-state`, the flow runs entry actions and prepares to render the view. When re-rendering the view without leaving the state, the flow runs the corresponding render actions. When a transition leaves the state, exit actions run before the target state becomes active.

## 3. Example: Time Slot Selection Screen

Suppose a booking flow has a `chooseSlot` screen. Upon entering the screen, the application loads available time slots. Each time the view renders, the application prepares extra display information such as timezone notes or update timestamps.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="chooseSlot" view="booking/slots">
        <on-entry>
            <evaluate expression="slotService.findAvailable(flowScope.booking.date)"
                      result="viewScope.availableSlots" />
        </on-entry>

        <on-render>
            <evaluate expression="slotService.loadDisplayHints(flowScope.booking.date)"
                      result="viewScope.displayHints" />
        </on-render>

        <on-exit>
            <evaluate expression="stateAudit.recordExit('chooseSlot')" />
        </on-exit>

        <transition on="refresh" to="chooseSlot" />
        <transition on="continue" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="chooseSlot" />
    </view-state>
</flow>
```

`slotService`, `stateAudit`, and `flowScope.booking` are application components that must be registered or initialized in the appropriate Spring context/flow.

Two distinct behaviors appear here:

- If `chooseSlot` merely re-renders while the flow stays in this state, `on-render` runs again. `on-entry` does not re-run, so `availableSlots` stays in `viewScope` from the current state entry.
- If the user fires `refresh` and the transition targets `chooseSlot`, that is a **self-transition**. The flow leaves `chooseSlot`, runs `on-exit`, then re-enters `chooseSlot`, runs `on-entry`, and prepares to render the view. The time slot list is reloaded.

If the user chooses `continue`, the flow leaves `chooseSlot` to enter `review`. `chooseSlot`'s `on-exit` runs; `review`'s entry and render run per that state's configuration. If the user returns via `back`, the flow enters `chooseSlot` once more and its `on-entry` executes again.

In JSP, the view can read view-scoped data such as `${viewScope.availableSlots}` and `${viewScope.displayHints}`. Business data needed across multiple states belongs in `flowScope` or persisted via a service; data serving only the current screen fits `viewScope`.

## 4. Comparing Scenarios by Execution Order

| Scenario | Current state `on-exit` | Current state `on-entry` | Current `view-state` `on-render` |
| --- | --- | --- | --- |
| First entry into `view-state` | No | Yes | Yes when view renders |
| Re-render view without leaving state | No | No | Yes |
| Validation fails and re-displays same view | No | No | Yes |
| Transition to another state | Yes | No longer old state's entry; target state runs its entry | Old state view does not re-render; target view-state renders separately |
| Self-transition back to same state | Yes | Yes | Yes after state re-entry and view render |

A concrete example prevents confusion: a user opens the slot selection screen, enters invalid data, and submits the form. When validation blocks the transition, the flow stays in `chooseSlot`; re-rendering the form does not trigger `on-entry` again. Conversely, if the user clicks a **Reload Time Slots** button mapped to event `refresh` with a transition pointing back to `chooseSlot`, the flow leaves and re-enters the state. Both `on-exit` and `on-entry` execute.

## 5. Choosing Where to Place Logic

Pick the hook based on execution timing requirements:

**Place in `on-entry` when data must be prepared once at the start of a stay in the state.** For example, loading the slot list when the user first reaches the screen or returns from the review step. If the user only views the same form again due to a validation error, there is no need to reload everything this way.

**Place in `on-render` when data must be prepared every time the view is displayed.** This hook fits presentation data that may change between renders. Because it can run multiple times within a state, keep actions short, repeatable, and read-focused. Never send emails, charge money, create orders, or reserve slots in `on-render`.

**Place in `on-exit` when reacting to leaving the state.** It can release temporary resources or record technical milestones. If cleanup can be called again, make it safe to repeat. Never rely on `on-exit` as the sole mechanism guaranteeing a critical business operation completed.

**Place side-effecting business logic in services/actions tied to transitions.** Operations like confirming an appointment, creating a transaction, charging payment, or sending notifications should be invoked at intentional business steps. Services must check current conditions and support idempotency when requests may be re-sent. Lifecycle hooks do not guarantee an operation runs once across every error or session-recovery scenario.

## 6. Impact of Scopes When Re-entering a State

Distinguishing render from entry also matters because data across scopes has different lifetimes:

| Scope | When the view only re-renders | When the flow leaves and re-enters the `view-state` |
| --- | --- | --- |
| `requestScope` | New request data created for that request. | New request also gets a fresh request scope. |
| `viewScope` | Still belongs to the current stay in the `view-state`. | A new `view-state` instance starts; do not rely on old view scope to retain business state. |
| `flowScope` | Continues to exist in the flow execution. | Continues to exist in the same flow execution, unless the application explicitly modifies it or ends the flow. |
| `conversationScope` | Continues to exist in the flow's conversation. | Remains shared for the conversation lifetime, including related subflows. |

For example, `availableSlots` is reloadable display data, so `viewScope` fits. The user's chosen date and booking draft ID must survive moving from `chooseSlot` to `review`, so keep them in `flowScope` or persist via a service. Never use `viewScope` as the sole store for data that must outlive leaving the `view-state`.

## 7. Refreshing in the Browser Is Not a Self-Transition

The browser's reload button, the browser's back button, and form-submitted events operate at different layers. A browser request only causes the flow to re-render, resume an execution, or fire an event when the URL, execution key, and request type are handled accordingly by Spring Web Flow.

Therefore, never assume pressing F5 automatically re-runs `on-entry`. The browser may reload a display URL, prompt to re-submit a POST, or send a stale execution key. Exact behavior depends on the sent request and the application's continuation/redirect mechanism. Inspect actual requests and flow state when debugging.

Forms must submit the execution key issued by Spring Web Flow for the current run, for example:

```jsp
<form method="post">
    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />

    <button type="submit" name="_eventId_refresh" value="true">
        Reload time slots
    </button>

    <button type="submit" name="_eventId_continue" value="true">
        Continue
    </button>
</form>
```

The `refresh` event in this example is defined as a self-transition, so it intentionally triggers a fresh entry into the state. Event `continue` moves to another state. Never forge, edit, or store execution keys in JavaScript manually; let Spring Web Flow manage execution identity and resumption.

## 8. Testing to Verify the Lifecycle

Do not check only the HTML output after each request. Also verify the execution counts and ordering of hooks. You can create a test probe bean with three counters—`entries`, `renders`, and `exits`—where `recordEntry()`, `recordRender()`, and `recordExit()` increment each counter. Invoke them from the state's hooks:

```xml
<view-state id="chooseSlot" view="booking/slots">
    <on-entry>
        <evaluate expression="lifecycleProbe.recordEntry()" />
    </on-entry>
    <on-render>
        <evaluate expression="lifecycleProbe.recordRender()" />
    </on-render>
    <on-exit>
        <evaluate expression="lifecycleProbe.recordExit()" />
    </on-exit>

    <transition on="refresh" to="chooseSlot" />
    <transition on="continue" to="review" />
</view-state>
```

For a new execution, expected counts can be checked against this table:

| Action | `chooseSlot` `entries` | `chooseSlot` `renders` | `chooseSlot` `exits` |
| --- | ---: | ---: | ---: |
| Launch flow and initial display | 1 | 1 | 0 |
| Re-render same view due to failed validation | 1 | 2 | 0 |
| Send `refresh` event back to same state | 2 | 3 | 1 |
| Send `continue` event to `review` | 2 | 3 | 2 |

This is an illustrative sequence; each additional render in a test increments `renders` accordingly. You can test XML flows with Spring Web Flow's test support, launching flows and firing events via `MockExternalContext` or the test mechanism matching your library version. Each test should create a fresh probe or reset counters so previous tests do not pollute results.

Cases to include in the test suite:

1. Launch flow: verify entry and render occur in the expected order.
2. Submit invalid form: verify the view re-renders while `entries` and `exits` do not increment.
3. Fire self-transition event: verify `exits`, `entries`, and `renders` all increment.
4. Transition to another state and return: verify the old state exits and is re-entered.
5. Submit a request with a stale execution key: verify the application returns a clear expired or invalid response rather than relying on lifecycle hooks to recover data automatically.

## 9. Common Pitfalls

- Placing expensive queries in `on-render`, causing them to re-run every time the view displays.
- Placing order creation, reservations, or notifications in `on-render`, causing duplicate side effects when forms re-render.
- Assuming a self-transition merely repaints HTML, when in fact it exits and re-enters the state.
- Storing data needed in the next state inside `viewScope`, losing it upon leaving the `view-state`.
- Using `on-exit` to complete critical business work without retries, idempotency, or durable state persistence.
- Confusing browser reload/back actions with flow transition events.
- Asserting only the final state without verifying hook invocation counts across validation failures, self-transitions, and backward navigation.

## 10. Completion Criteria

You have mastered the distinction when you can explain and verify the following points:

- Re-rendering a view while remaining in the same state runs `on-render`; it does not automatically trigger `on-entry` or `on-exit`.
- Transitioning to another state runs `on-exit` of the current state and `on-entry` of the target state.
- A self-transition leaves the current state and re-enters that same state, so exit and entry run again before the next render.
- Display data and business data are placed in scopes with matching lifetimes.
- Repeatable hooks are designed safely; critical side effects are protected in the service layer.
- Test suites distinguish re-rendering, validation failures, self-transitions, and state transitions.

Once you understand this lifecycle, you can decide precisely when to refresh a screen's data versus when to restart a visit to a state. That makes Spring Web Flow journeys far more predictable as users edit forms, go back, reload data, or resume an execution across many requests.
