# State Diagrams Before Writing a Spring Web Flow Definition

In the **First Flow** chapter, the goal of this lesson is to design a multi-step web journey using a **state diagram** before writing XML or Spring Web Flow configuration. Clarifying states, events, and transitions upfront helps the application consistently handle data entry, going back to edit, confirmation, cancellation, session expiration, and error recovery. This is how you use Spring Web Flow to centralize navigation logic in one place, rather than letting each controller decide part of the path.

**Expected outcome:** from a verbal business description, learners can produce a diagram with clear state names, list valid events and transitions, pinpoint when binding/validation and data-writing operations occur, and translate the diagram into a testable flow definition skeleton.

## 1. Why draw the diagram first?

Suppose the system lets customers **reschedule a service appointment**. The user selects a new time slot, reviews the details, confirms the reschedule, and receives the result. The slot might have just been booked by someone else, the entered data might be invalid, or the write operation might fail temporarily.

If you start coding directly from URLs like `/appointment/edit`, `/appointment/preview`, and `/appointment/save`, developers easily miss key business questions:

- Can the user return from the review screen to edit their selection?
- Does clicking "Cancel" when the form is invalid have to pass validation?
- Where does the review screen read data from so it cannot be tampered with in the browser?
- If the slot is full at check time, which step does the user return to?
- How do persistence errors differ from validation errors?
- Could refreshing or resending the confirmation request apply the change twice?
- When a flow execution expires, is the user allowed to resume from the old URL?

A state diagram forces the design team to answer these questions before configuring controllers or views. The diagram also serves as input for writing path test scenarios and spotting branches without an exit.

## 2. Separating state, event, transition, guard, and action

| Concept | Question to answer | Example in rescheduling |
| --- | --- | --- |
| **State** | What is the flow waiting for the user or system to do? | `editRequest`, `review`, `checkSlot`, `reserve`, `completed` |
| **Event** | What just happened for the flow to proceed? | `next`, `edit`, `submit`, `cancel`, `retry` |
| **Transition** | Which state does an event or evaluation result lead to? | From `review`, the `submit` event leads to `checkSlot` |
| **Guard / condition** | Which condition must hold to follow a branch? | The selected time slot is still available |
| **Action** | What business or processing logic must the flow invoke? | Reserve the slot and update the appointment in a transaction |
| **Scope** | How long does the data live? | The draft in `flowScope` until the flow ends |

A **state** represents a point of control in the journey; it is not necessarily an HTML page. In Spring Web Flow, common state types are:

- `view-state`: waits for user interaction or renders a screen.
- `action-state`: runs application logic and emits a result event to transition.
- `decision-state`: chooses a branch based on a conditional expression without waiting for a button click.
- `subflow-state`: invokes a child flow and processes its returned outcome.
- `end-state`: closes a flow execution with a defined outcome.

**Note:** flow state ("reviewing", "saving data") is different from business record status ("appointment rescheduled", "request rejected"). Do not infer the number of states from the number of URLs or database tables.

For example, `checkSlot` and `reserve` are two separate states even though neither has a UI page. Conversely, a single view can display multiple fields and error messages without creating a new state for each field.

## 3. Turning business requirements into a state set

Before drawing arrows, write down three groups of information.

### 3.1. Start and end points

**Start:** an authenticated user with permission to modify the current appointment opens the reschedule journey. The flow creates a reschedule request draft.

**Successful end:** the appointment is updated once and the system presents a result page.

**Cancelled end:** the appointment is unchanged and temporary flow data is released.

These two endpoints are distinct outcomes, even though both close the flow. If the business requires keeping a trace of cancelled requests, audit logging must be designed separately and must not silently alter the appointment.

### 3.2. View-bearing states

| State ID | Purpose | Events the user can emit |
| --- | --- | --- |
| `editRequest` | Choose a new time slot, enter a reason | `next`, `cancel` |
| `review` | Review details before confirming | `edit`, `submit`, `cancel` |
| `slotUnavailable` | Inform that the time slot is no longer available | `changeSlot`, `cancel` |
| `retryView` | Explain a temporary error while saving | `retry`, `edit`, `cancel` |

Name states by their business meaning or action, such as `review` or `slotUnavailable`. Names like `page2` and `step3` easily cause confusion when new steps are added.

### 3.3. Non-view states

| State ID | Type | Responsibility |
| --- | --- | --- |
| `checkSlot` | `decision-state` | Check whether the slot is still available at confirmation time |
| `reserve` | `action-state` | Call the service to update the appointment and return a result event |
| `completed` | `end-state` | End successfully |
| `cancelled` | `end-state` | End due to user cancellation |

At the sketching stage, you do not need to pick specific XML syntax or Java method names yet. Agree on what each state means and who is responsible for each outcome.

## 4. Drawing the complete state diagram

The Mermaid diagram below models a flow covering the success path, back-to-edit, cancel, and recoverable error branches:

```mermaid
stateDiagram-v2
    [*] --> editRequest
    editRequest --> review: next [valid data]
    editRequest --> cancelled: cancel
    review --> editRequest: edit
    review --> checkSlot: submit
    review --> cancelled: cancel
    checkSlot --> reserve: slot available
    checkSlot --> slotUnavailable: slot full
    reserve --> completed: success
    reserve --> slotUnavailable: conflict
    reserve --> retryView: temporaryError
    slotUnavailable --> editRequest: changeSlot
    slotUnavailable --> cancelled: cancel
    retryView --> checkSlot: retry
    retryView --> editRequest: edit
    retryView --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]

    note right of editRequest
        invalid next:
        binding/validation error,
        stay on form and display errors
    end note
```

Read the diagram from left to right along a scenario:

1. Start at `editRequest` and render the form.
2. When `next` is emitted, the form is bound and validated. If invalid, the flow stays in `editRequest` to display errors.
3. When valid, transition to `review`; no appointment update occurs here yet.
4. `submit` transitions to `checkSlot` to evaluate time slot availability.
5. If seats/slots remain, the flow moves to `reserve` to invoke the write service. If full, it moves to `slotUnavailable`.
6. Action outcome `success` leads to `completed`. `conflict` leads to `slotUnavailable`; `temporaryError` leads to `retryView`.
7. From an error screen, the user can choose an appropriate recovery option; `cancel` events go to `cancelled`.

**Distinguishing validation errors from transitions:** the note "invalid `next`" on the diagram represents the *stay on form* behavior when binding/validation fails. It does not have to be an explicit `editRequest → editRequest` transition in XML. Spring Web Flow can remain in the current view-state when validation errors are detected.

## 5. Building a transition table before writing XML

A diagram gives the big picture; a transition table clarifies every condition and side effect, preventing an arrow from being confused with a business operation.

| From state | Event / outcome | Condition / handling | To state |
| --- | --- | --- | --- |
| `editRequest` | `next` | Bind and validate draft successfully | `review` |
| `editRequest` | `next` | Bind/validation failed; display errors | Stay in `editRequest` |
| `editRequest` | `cancel` | Skip bind/validation | `cancelled` |
| `review` | `edit` | Keep the draft intact | `editRequest` |
| `review` | `submit` | Start the confirmation process | `checkSlot` |
| `review` | `cancel` | Do not save the appointment | `cancelled` |
| `checkSlot` | expression true | Slot is still available at check time | `reserve` |
| `checkSlot` | expression false | Slot is no longer available | `slotUnavailable` |
| `reserve` | `success` | Service persists the data successfully | `completed` |
| `reserve` | `conflict` | Service detects contention/slot already taken | `slotUnavailable` |
| `reserve` | `temporaryError` | Recoverable error | `retryView` |
| `slotUnavailable` | `changeSlot` | Keep other data in the draft | `editRequest` |
| `retryView` | `retry` | Re-check availability before writing | `checkSlot` |
| `retryView` | `edit` | Go back to modify selection | `editRequest` |
| `slotUnavailable` / `retryView` | `cancel` | Stop the flow | `cancelled` |

This table drives important design decisions:

- Every write path must pass through `reserve`.
- `review` only displays information and emits events; it never writes to the database.
- After a temporary error, `retry` goes back to `checkSlot` because slot availability may have changed.
- Each state has its own set of valid events. For example, `completed` does not accept another `submit`.
- The `conflict` branch is still necessary despite `checkSlot`: between checking and writing, someone else may claim the slot.

**A rule for auditing the diagram:** for every arrow, verify its origin, trigger or guard, destination, and observable behavior. For every non-terminal state, make sure there is at least one valid path leading to an end-state or a clear timeout/recovery policy.

## 6. Defining invariants before assigning logic

An *invariant* is something that must hold across every path the flow permits. Creating a list of invariants helps reviewers catch flaws even when the diagram looks reasonable.

| Invariant | Testing implication |
| --- | --- |
| Only `reserve` may modify the appointment | No changes occur on `next`, `edit`, `cancel`, or view rendering |
| Draft survives going back | Users changing the time slot do not have to re-enter other fields |
| `review` only displays valid data | Cannot reach review via `next` with invalid data |
| Server verifies permission to edit the appointment | Do not trust IDs or authorization info sent from the form |
| Slot availability is checked inside the write transaction | Two competing requests cannot reserve the same slot |
| A single confirmation request is processed at most once | Network retries or refreshes do not produce duplicate updates |
| Ending the flow ends the right to continue that execution | Events sent with an old execution key do not trigger another save |

The last invariant relates to the **flow execution** mechanism. Each flow run has its own context, typically identified by a Web Flow-managed execution key. An expired or completed execution must not be treated as an invitation to silently create a new transaction.

### Checking a condition is not enough to prevent race conditions

The `checkSlot` step is good for user experience, but its result can become stale within milliseconds. The service in `reserve` must still check and update under a transaction or suitable concurrency control. On contention, return the `conflict` outcome so the flow shows `slotUnavailable`.

If the commit succeeded but the response was lost, the `retry` event can lead the user to another service call. Use a server-generated request key and idempotency rules in the storage layer to ensure one logical request is not processed twice.

## 7. Deciding which data belongs in which scope

Do not wait until writing Java code to decide where data lives. Each state needs to know what data is read, written, and retained across transitions.

| Data | Suggested location | Reason |
| --- | --- | --- |
| `RescheduleDraft`: time slot, reason, server-generated request ID | `flowScope` | Used across states of the same execution |
| Form binding/validation errors | Message/binding mechanism for the view-state | Only needed to render errors at the input step |
| Short-lived temporary error details | `flashScope` or a view-specific model | Does not need to live for the entire flow |
| Authenticated user identity | Application security context | Never read from hidden fields sent by the browser |
| Confirmed appointment | Database/service | Must persist beyond the flow lifecycle |

Flow scope fits the draft because the user can return from `review` to `editRequest` and still see their previous selection. **Do not store a shared draft in a fixed-name session attribute**, because two tabs or two separate flow executions can overwrite each other.

If data must outlive the flow lifecycle—for example, the user leaves and returns the next day—save an identified durable draft in the database. The flow only keeps the reference key and reloads data under the user's permissions when needed. For subflows, consider whether `conversationScope` is truly necessary or whether explicit input/output passing suffices.

## 8. Translating the diagram into a flow definition skeleton

Once state names, events, guards, and error paths are settled, you can translate almost directly into Spring Web Flow XML. The example below is an **illustrative definition skeleton**, assuming the Java classes, service/action beans, view resolver, and validation are already configured in the application. This is not a standalone runnable application.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Draft isolated to the current flow execution -->
    <var name="reschedule" class="com.example.flow.RescheduleDraft"/>

    <!-- First state: data entry -->
    <view-state id="editRequest"
                view="reschedule/edit"
                model="reschedule">
        <binder>
            <binding property="slotId"/>
            <binding property="reason"/>
        </binder>

        <transition on="next" to="review"
                    bind="true" validate="true"/>

        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <!-- Review-only view: no write operation yet -->
    <view-state id="review" view="reschedule/review">
        <transition on="edit" to="editRequest"/>
        <transition on="submit" to="checkSlot"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <!-- Guard: branch based on slot availability -->
    <decision-state id="checkSlot">
        <if test="slotService.isAvailable(reschedule.slotId)"
            then="reserve"
            else="slotUnavailable"/>
    </decision-state>

    <!-- Service performs the write and returns a result event -->
    <action-state id="reserve">
        <evaluate expression="rescheduleAction.reserve(reschedule)"/>
        <transition on="success" to="completed"/>
        <transition on="conflict" to="slotUnavailable"/>
        <transition on="temporaryError" to="retryView"/>
    </action-state>

    <view-state id="slotUnavailable"
                view="reschedule/slotUnavailable">
        <transition on="changeSlot" to="editRequest"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="retryView" view="reschedule/retry">
        <transition on="retry" to="checkSlot"/>
        <transition on="edit" to="editRequest"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="reschedule/completed"/>
    <end-state id="cancelled" view="reschedule/cancelled"/>
</flow>
```

### Parts that map directly to the diagram

1. Each state box becomes a `view-state`, `decision-state`, `action-state`, or `end-state` element with the matching ID.
2. Event-labeled arrows on views become `<transition on="..." to="..."/>`.
3. The two conditional branches of `checkSlot` become `<if test="..." then="..." else="..."/>` in the decision-state.
4. Business outcomes from `reserve` become the `success`, `conflict`, and `temporaryError` events. The Java action must actually emit those events.
5. The diagram places persistence only in `reserve`; the XML likewise invokes the write method only inside that `action-state`.
6. The input screen's `cancel` transition declares `bind="false" validate="false"` so the user can cancel even if the form holds invalid data.

### Assumptions required for real integration

- `RescheduleDraft` is a JavaBean with getters/setters for `slotId` and `reason`; the idempotency key and appointment ID must be obtained or generated server-side, never bound arbitrarily from the request.
- `slotService` and `rescheduleAction` are beans accessible by flow expressions. The method and class names in the XML are illustrative examples, not built-in Spring Web Flow APIs.
- `rescheduleAction.reserve(...)` returns events with matching names; non-recoverable infrastructure failures should follow the application's general exception-handling path.
- The validation layer must be registered properly so the `next` transition can block invalid data; `validate="true"` alone cannot substitute for providing a valid validator.
- The views `reschedule/edit`, `reschedule/review`, `reschedule/slotUnavailable`, `reschedule/retry`, and the end views must be resolved by the Spring MVC configuration.
- The update service must authorize the appointment change, check slot availability within the transaction, and enforce idempotency. The `isAvailable(...)` expression in the decision-state is only an early routing check.

When integrating with Spring MVC, the flow definition is registered in `FlowDefinitionRegistry` and executed by `FlowExecutor`; `FlowHandlerMapping` and `FlowHandlerAdapter` route related requests. The browser emits events via the flow execution URL (typically exposed to views as `flowExecutionUrl`). Submit button names such as `_eventId_next` or `_eventId_submit` correspond directly to the events on the diagram.

## 9. Reading the diagram through test paths

To avoid tests that only check the first and last pages, treat **every important transition** as a test candidate. The table below uses the same state and event IDs from the diagram:

| Scenario | Path / action | Expectation |
| --- | --- | --- |
| Success | `editRequest → review → checkSlot → reserve → completed` | Appointment updated exactly once |
| Invalid input | `editRequest` + `next` with empty/invalid `slotId` | Stays on form, displays error, service not called |
| Go back | `editRequest → review → editRequest` | Draft preserves previous slot/reason |
| Cancel with invalid form | `editRequest` + `cancel` | `cancelled`; no write, no validation enforced |
| Cancel on review screen | `review` + `cancel` | `cancelled`; no write |
| Slot just filled | `review → checkSlot → slotUnavailable` | Allows choosing a new slot, no write |
| Conflict on commit | `checkSlot → reserve` returns `conflict` | `slotUnavailable`; no faulty appointment created |
| Temporary error | `reserve` returns `temporaryError` | `retryView`; draft preserved |
| Retry after error | `retryView → checkSlot → reserve` | Re-checks slot availability, uses same idempotency key |
| Invalid event submitted | From `review` send `_eventId_next` | Does not arbitrarily switch state or execute save |
| Expired flow | Send event with an expired execution key | Handle expired session per policy; do not create a new transaction |

You can write pseudocode to design tests before choosing a test framework:

```text
startFlow("reschedule")
  -> currentState == "editRequest"

submitEvent("next", slotId="SLOT_A", reason="Reschedule")
  -> currentState == "review"
  -> reserveAction.called == false

submitEvent("edit")
  -> currentState == "editRequest"
  -> draft.slotId == "SLOT_A"

submitEvent("next")
submitEvent("submit")
  -> decision checkSlot == available
  -> reserveAction returns "success"
  -> currentState == "completed"
  -> bookingStore.updatedExactlyOnce == true
```

The pseudocode above expresses test criteria; during implementation you can use Spring Web Flow's flow testing support, mock services, and assert the current state, scope, events, and action invocation counts. For data contention, add transaction/idempotency integration tests at the service layer because flow mocks do not prove concurrency safety.

### Reading the diagram to find missing branches

A practical technique is to start at each non-terminal state and ask "What if this operation fails?". For example:

- `checkSlot`: if the availability service encounters a system error, does the flow have an appropriate exception-handling mechanism?
- `reserve`: if the write succeeded but the response was lost, how does retry handle it?
- `retryView`: if the user leaves the page for hours and comes back, does the execution still exist?
- `slotUnavailable`: if the customer wants to cancel, is there a direct path to `cancelled`?

You do not need to draw every infrastructure error as a separate state. Off-path failures can be handled by an exception handler layer or a generic error page, as long as unhandled exceptions are not confused with `temporaryError` or `conflict` events.

## 10. When should you extract a subflow?

The initial diagram should be small enough to grasp all at once. Only extract a **subflow** when part of the journey has independent business meaning, clear inputs/outputs, or is reused.

For example, multiple flows—"new booking", "reschedule appointment", "schedule consultation"—all need a time slot selection step. You can model that capability as a `chooseSlot` subflow:

```mermaid
flowchart LR
    A["Reschedule flow"] --> B["Choose slot subflow"]
    B --> C{"Outcome"}
    C -->|selected(slotId)| D["Review request"]
    C -->|cancelled| E["Return to parent flow"]
```

When designing a subflow, you must decide what data goes **in** (e.g., list of services and desired date), what data comes **out** (e.g., `slotId`), and the cancel outcome. The parent flow manages the meaning of output events. Avoid dumping variables into session so parent and child flows "implicitly see" each other's data.

For a simple rescheduling task, the entire process can live in a single flow. Introducing a subflow just to rename one screen increases configuration overhead and complicates testing.

## 11. Common mistakes when skipping the design step

**Confusing URLs with states.** A state can invoke an action or make a decision without rendering a page; a single URL can participate in multiple parts of the flow execution mechanism. Deducing a diagram from existing URLs often misses action-states and decision-states.

**Putting side effects in views or the "Review" button.** Re-rendering a page or going back to edit can trigger unintended mutations. Designate one state responsible for writing data and force every confirmation path through it.

**Forgetting error branches.** Drawing only `input → review → done` leaves the system without back paths, cancellation, and concurrency handling. Whenever a diagram has an error event, specify the handling state.

**Using the same event everywhere without control.** The `submit` event should only have defined meaning from the appropriate state. Users must not be able to bypass the review step by sending an arbitrary event parameter.

**Relying on a guard as the sole protection.** A single "slot available" check before writing does not guarantee consistency under concurrent requests. The service layer must enforce authorization and proper transactions.

**Misusing session scope.** An execution's data should be scoped accordingly; a fixed session key lets tabs or parallel requests interfere with one another.

**Lacking flow termination criteria.** Long-lived flows or unreachable end-states complicate recovery, cleanup, and expired-session handling.

## 12. Exercise: from verbal description to diagram

Try designing a **refund request** flow with the following requirements:

1. The user enters an order code and a reason.
2. The system validates the form data, then lets the user review it.
3. Upon confirmation, the system decides whether the order is eligible for a refund.
4. If eligible, record the request; if not, show the reason and allow going back to edit.
5. On a temporary persistence failure, allow retrying without creating duplicate requests.
6. The user can cancel from both the input screen and the review screen.

Expected deliverables: a Mermaid diagram, a transition table containing events/guards, a list of invariants, scope choices for the draft, and at least six test scenarios including error paths.

Before moving to XML, check the diagram against these review questions:

- Are the start state and all end outcomes clearly defined?
- Does every event have a valid transition from the state that emits it?
- Have form validation, business guards, and data-writing actions been separated?
- Is there a single designated place responsible for side effects?
- Can the user go back, cancel, and recover from handleable errors?
- Does the chosen scope preserve data properly across steps, even across multiple tabs?
- Do retry/concurrency branches have matching idempotency and transaction mechanisms?
- Can every important branch be turned into a test without re-deriving business rules?

Once you can answer these questions, the diagram is precise enough to translate into a Spring Web Flow definition. Writing XML then becomes implementing an agreed-upon design, rather than making ad-hoc decisions about where users are allowed to go while coding.
