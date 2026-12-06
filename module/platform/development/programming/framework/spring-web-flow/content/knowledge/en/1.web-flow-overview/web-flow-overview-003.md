# How Flow, State, Event, and Transition Relate to One Another

> **Chapter:** Web Flow Map  
> **Goal:** Read and design a multi-step web journey using Spring Web Flow's four core concepts: **flow**, **state**, **event**, and **transition**. From this map, understand form binding, validation, scopes, subflows, and how to test navigation.

## 1. From Disconnected Screens to One Process

Suppose a website needs to build **course enrollment** across four steps:

1. The user enters their name and email.
2. Selects a study plan.
3. Reviews the information.
4. Confirms enrollment.

At each step, the user may want to **Continue**, **Go Back**, or **Cancel**. Upon confirmation, the server must invoke a service to save the enrollment; if the study plan is no longer available, the user needs to be returned to the plan selection step.

If each step is represented by an independent controller and URL, the application still has to enforce rules such as "only confirm after valid data has been entered" and "do not create a new enrollment just because the user clicked Back." **Spring Web Flow** organizes those rules into a structured navigation model.

The four concepts answer four distinct questions:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Flow** | Which process is the user executing? | Course enrollment |
| **State** | Which step is the process currently at? | Select study plan |
| **Event** | What just happened that requires the process to react? | User clicked `next` |
| **Transition** | From the current state, where does that event lead? | `choosePlan --next--> review` |

Remember the enclosing relationship: **a flow contains states; a state can handle events; a transition connects a source state to a target state based on a defined event or condition**.

## 2. Relationship Map of the Four Concepts

~~~mermaid
flowchart TD
    F["Flow: courseEnrollment"] --> S1["State: profile"]
    F --> S2["State: choosePlan"]
    F --> S3["State: review"]
    F --> S4["State: save"]
    F --> S5["State: completed"]
    S1 -->|"event next / transition"| S2
    S2 -->|"event next / transition"| S3
    S2 -->|"event back / transition"| S1
    S3 -->|"event confirm / transition"| S4
    S4 -->|"event success / transition"| S5
~~~

A **state** does not arbitrarily decide every destination. It declares the **transitions** the flow permits. Nor does an **event** carry a built-in meaning of "go to the next screen": an event only has meaning when processed in the context of the current state.

For example, the same `next` event:

- In `profile`, `next` may lead to `choosePlan`.
- In `choosePlan`, `next` may lead to `review`.
- In `review`, if no `next` transition is declared, that event is not permitted to automatically send the user to `save`.

Conversely, different events can lead to the same destination: `cancel` across view-states can lead to `cancelled`. Thus **the target state of a transition is determined by the pair (current state, event) and related conditions**, not by the event name alone.

## 3. Flow as the Unit Describing the Entire Journey

A **flow definition** describes a process consisting of states, transitions, required data, and end points. That definition can be registered so Web Flow locates it by a **flow ID** such as `courseEnrollment`.

A **flow execution** is a specific running instance of that definition: user A is at `profile`, user B has reached `review`. Both can share the same definition, yet their state and data are independent.

~~~mermaid
flowchart LR
    D["Flow definition: courseEnrollment"] --> E1["Execution A"]
    D --> E2["Execution B"]
    E1 --> A["Current state: profile"]
    E2 --> B["Current state: review"]
~~~

A flow definition is not a place that holds a single global `currentState` variable for all users. A **flow execution** carries the current context of one run. In a web application, an execution can continue across multiple HTTP requests via Web Flow's state management mechanism.

### 3.1. A Flow Has a Start Point and End Points

When an execution starts, the framework selects the **start-state** (default or configured) and executes until it hits a view-state waiting for the user, or until the flow ends.

A process can have multiple end-states, such as:

- `completed`: enrollment confirmed successfully.
- `cancelled`: user actively cancelled.
- `rejected`: process rejected according to an explicitly modeled business outcome.

**An end-state terminates the flow execution**; by default it does not delete saved business records, roll back transactions, or cancel a booking already accepted by an external system.

### 3.2. Flow Scopes

A flow must manage both **control state** (which step is active) and **data state** (what the user has entered). For example, when transitioning from `profile` to `choosePlan`, Web Flow updates the current state while still keeping the entered name and email.

Data used across multiple states usually fits `flowScope`; data specific to one view can belong to `viewScope`. Choosing scopes relates to data lifecycle, whereas flow/state/event/transition express journey control.

## 4. State as a Meaningful Step in the Flow

A state represents a control point that the flow is currently in or executing. Spring Web Flow provides several state types with different behaviors:

| Type | What does it do when activated? | When does it pause/advance? |
| --- | --- | --- |
| **view-state** | Prepares and renders a view to interact with the user | Waits for an event from the next request; handles binding/validation per config |
| **action-state** | Executes one or more server-side actions | Processes the action's event/outcome to pick a transition |
| **decision-state** | Evaluates a condition to branch | Follows true/false branch without waiting for a button click |
| **subflow-state** | Invokes a child flow | Receives the outcome when the child flow ends and continues |
| **end-state** | Ends the executing flow | No further steps remain in this flow |

In the course enrollment flow:

- `profile`, `choosePlan`, and `review` are **view-states**.
- `save` is an **action-state** where the enrollment-creating service is invoked.
- `completed` and `cancelled` are **end-states**.

Important distinction: **not every state corresponds to a screen**. `save` can execute and transition entirely on the server without the user ever seeing a "save" page.

### 4.1. View-State as a Pause Point Waiting for the Next Request

When the flow reaches `choosePlan`, it renders the UI, provides the continuation context, and waits for an event submitted by the user from a form. The next submit request is a new HTTP request. Web Flow restores the execution and processes valid events and transitions.

~~~text
request A -> state profile -> render form, pause
request B -> event next -> transition -> state choosePlan -> render, pause
request C -> event next -> transition -> state review -> render, pause
request D -> event confirm -> transition -> action save -> end completed
~~~

There is no need to hold an HTTP request, thread, or database transaction open while the user is thinking or filling out a form.

### 4.2. Action-State and Decision-State Can Transition Immediately

In an **action-state**, an action calling a service can produce an outcome such as `success`, `error`, or another event name depending on how the action is configured. The flow uses that outcome to continue. An unhandled exception **does not automatically** turn into an `error` event.

In a **decision-state**, the flow directly evaluates a conditional expression; the framework selects the branch and transitions without needing a user request to "click next."

That explains why a single request can pass through multiple internal states before returning a response.

## 5. An Event Is a Signal, Not a Destination

An **event** describes something that just happened in the flow context, usually consisting of an **event ID** and optionally additional information. Common event sources:

1. **User:** clicking `next`, `back`, `cancel`, or `confirm` buttons on a form.
2. **Server-side action:** a service/adapter produces a result mapped to an event like `success`, `unavailable`, etc.
3. **Subflow:** a child flow terminates with an outcome so the parent flow can continue.

With a Web Flow form, the user can send an event name via a parameter:

~~~http
POST /courseEnrollment?execution=e1s2 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId=next&planCode=STANDARD
~~~

`execution=e1s2` is merely an illustrative key issued by Web Flow to locate the execution. `_eventId=next` is the interaction's event. Another common way to submit an event is a form button name `_eventId_next`.

**Distinguish data from events:** `planCode=STANDARD` is form data; `next` is the signal requesting processing. An event does not mutate the model by itself. Binding/validation and the transition's actions determine which data is updated and whether the flow advances.

### 5.1. Event Validity Depends on the Current State

Suppose the `review` state only defines `edit`, `confirm`, and `cancel`. If a client crafts a request sending `next`, the flow must not infer that it means `confirm`.

When no matching transition exists, the framework handles it via its error/unhandled-event mechanism and related configuration; exact details depend on the version. Application design must handle this appropriately and never let unexpected requests trigger sensitive business operations.

An event name `confirm` sent by the client **is not proof that the user is authorized to confirm**. The write action must still authenticate, authorize, re-check business preconditions, and guard against duplicate submissions.

## 6. A Transition Is the Rule Moving from One State to Another

A **transition** links a source (active state), a trigger (matching event/condition), and a target (destination state). In Web Flow XML, the simple form is typically:

~~~xml
<transition on="next" to="choosePlan"/>
~~~

When this element sits inside `view-state id="profile"`, it means:

> If the flow is at `profile` and handles the `next` event successfully according to related conditions, transition to `choosePlan`.

It does **not** mean every `next` event across the entire flow goes to `choosePlan`.

### 6.1. One Source Can Have Multiple Transitions

~~~xml
<view-state id="choosePlan" view="enrollment/choose-plan" model="draft">
    <transition on="back" to="profile" bind="false"/>
    <transition on="next" to="review"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

In this state, each event selects a branch:

| Source state | Event | Selected transition | Target state |
| --- | --- | --- | --- |
| choosePlan | back | `on="back"` | profile |
| choosePlan | next | `on="next"` | review |
| choosePlan | cancel | `on="cancel"` | cancelled |
| choosePlan | confirm | Not declared | No valid `confirm` path in this state |

`bind="false"` is commonly used for navigation-only operations, such as `back`/`cancel`, to avoid unnecessary form binding before leaving the state. This means **unsubmitted values on the current form may not be saved** when the user clicks back; that is a choice that must align with UX requirements.

### 6.2. Transitions Can Have Additional Actions

In Web Flow, a transition can contain actions executed during the state change:

~~~xml
<transition on="next" to="review">
    <evaluate expression="enrollmentService.prepareSummary(draft)"/>
</transition>
~~~

This example illustrates preparing summary data at navigation time. If an action contains substantial business logic, multiple outcome branches, or error handling, extract it into a clear action-state/service for readability and testability.

**A transition only describes navigation; it does not guarantee a write operation succeeded.** If an action can fail, the design must distinguish business outcomes from exceptions rather than assuming a transition is a transaction.

## 7. XML Example: All Four Concepts Working Together

The following XML snippet is a **navigation-focused example** for the `courseEnrollment` flow. It assumes the application already has `EnrollmentDraft`, `enrollmentService`, view templates, and proper Spring MVC integration config. A production application also needs complete validation, CSRF, error handling, transactions, and security.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Model whose lifecycle spans one flow execution. -->
    <var name="draft" class="com.example.enrollment.EnrollmentDraft"/>

    <!-- First state: user enters personal details. -->
    <view-state id="profile" view="enrollment/profile" model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="choosePlan"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <!-- Same next event, but target differs from profile state. -->
    <view-state id="choosePlan" view="enrollment/choose-plan" model="draft">
        <binder>
            <binding property="planCode" required="true"/>
        </binder>
        <transition on="back" to="profile" bind="false"/>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="enrollment/review">
        <transition on="edit" to="profile" bind="false"/>
        <transition on="confirm" to="save" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <!-- Runs on the server; does not need an input screen. -->
    <action-state id="save">
        <evaluate expression="enrollmentService.save(draft)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="completed" view="enrollment/completed"/>
    <end-state id="cancelled" view="enrollment/cancelled"/>
</flow>
~~~

### 7.1. How to Read the Relationships in the Example

**Flow:** the entire set of states from `profile` to `completed`/`cancelled`.

**State:** `profile`, `choosePlan`, `review`, `save`, `completed`, `cancelled`.

**Event:** `next`, `back`, `cancel`, `edit`, `confirm`, `success`. They can come from forms or action outcomes.

**Transition:** the `<transition on="..." to="..."/>` lines connecting states. An event is interpreted within the exact state that defines the matching transition.

In the `save` action-state, the example assumes the `evaluate` call finishes normally and produces a `success` outcome. To support business branches like `planUnavailable` or `paymentRejected`, declare/configure the action to return appropriate outcomes and create matching transitions. **An unhandled exception does not automatically generate an `error` event.**

### 7.2. Why Separate `review` and `save`?

`review` is a view-state waiting for user confirmation. `save` is an action-state calling the service to write data. If you attach the write operation to rendering the `review` view, reloading the page or going back can easily trigger unintended side effects.

Separating the two states lets you test:

- `review + edit` only navigates back to `profile`.
- `review + cancel` ends without calling the save operation.
- Only `review + confirm` moves to `save`.
- Only `save + success` completes the flow.

However, an action-state **does not automatically prevent duplicate requests**. The service still needs protection via a stable request ID, unique/transaction checks, and proper idempotency.

## 8. Actual Progression: Current State + Event = Selected Transition

With valid data and a successful service save, an execution may proceed through these steps:

| Turn | State before receiving event | Event | State after processing | Data to retain |
| --- | --- | --- | --- | --- |
| 0 | Not started | start | profile | Create `draft` |
| 1 | profile | next | choosePlan | `fullName`, `email` |
| 2 | choosePlan | next | review | Add `planCode` |
| 3 | review | edit | profile | Keep draft for editing |
| 4 | profile | next | choosePlan | Update edited details |
| 5 | choosePlan | next | review | Keep latest selection |
| 6 | review | confirm | save → completed | Service saves result |

At turn 6, Web Flow can pass through `save` and then `completed` within **the same request**. That turn does not require the browser to send a separate `success` request: the `success` outcome originates from the server-side action.

~~~mermaid
sequenceDiagram
    actor U as User
    participant Browser as Browser
    participant Flow as FlowExecutor
    participant Service as EnrollmentService
    U->>Browser: Click Confirm at review
    Browser->>Flow: POST event=confirm, execution key
    Flow->>Flow: current=review; find confirm transition
    Flow->>Flow: transition to action-state save
    Flow->>Service: save(draft)
    Service-->>Flow: finished successfully
    Flow->>Flow: receive outcome success; transition completed
    Flow-->>Browser: flow completion response
    Browser-->>U: Sees result page
~~~

The diagram depicts logical ordering. In a real application, Web Flow may use redirects when rendering views or navigating according to configuration.

### 8.1. If an Event Is Sent in the Wrong State

A `confirm` request sent while the state is still `profile` does not mean the flow skips two steps. It does not match any transition declared in `profile`. This is one reason navigation must depend on **current state** rather than just URLs or button names.

### 8.2. If Validation Fails

Suppose the user at `profile` sends `next` with an invalid email. When validation is properly configured, advancing to `choosePlan` is blocked, and the current view continues displaying error messages for the user to correct.

Therefore, the formula "state + event → target" should be understood more completely:

~~~text
Current state
    + Emitted event
    + Related binding / validation / conditions / actions
    = Accepted transition and target state (or stay in current state)
~~~

**The event expresses intent; validation and business conditions decide whether progress is allowed.**

## 9. Differences Between User Events and Internal Events

All events participate in navigation, but they differ in source and trustworthiness:

| Criterion | Form event | Action outcome | Subflow result |
| --- | --- | --- | --- |
| Source | Browser HTTP request | Java action/service or adapter | Child flow ended |
| Example | `next`, `back`, `confirm` | `success`, `unavailable` | `verified`, `cancelled` |
| Bound to which state? | Current view-state | Executing action-state/transition | `subflow-state` in parent flow |
| Note | Client can send arbitrary events | Outcomes and exceptions must be modeled | Requires clear input/output contract |

Do not name events after screen numbers like `goPage3` when you can use **business-intent** names like `confirm`, `changePlan`, `cancel`. Meaningful names make the flow map easier to read and reduce coupling to UI layout.

## 10. Decision-State: Transitioning Based on Conditions

When the path depends on a server-side condition, you can declare a `decision-state`:

~~~xml
<decision-state id="checkEligibility">
    <if test="enrollmentService.isEligible(draft)"
        then="review"
        else="notEligible"/>
</decision-state>
~~~

If the user just completed `choosePlan` and the flow transitions to `checkEligibility`, Web Flow evaluates the condition and proceeds to one of the two states. It does not need to wait for the user to click another button.

Here **`if` branches on a condition result**, whereas a transition `on="next"` branches on an event trigger. Both control state transitions, but "user emits an event" and "server evaluates a condition" should not be confused.

Checking `isEligible` during navigation improves user experience, yet **does not replace the final check in the service right before commit**: conditions such as seat availability or price can change after `review` is displayed.

## 11. Subflow-State: When One State Calls an Entirely Separate Flow

An enrollment flow might need to verify an email or phone number. If verification is reused in multiple places, consider extracting it into a **subflow**.

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="draft.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="profile"/>
</subflow-state>
~~~

Visualize the parent flow at `verifyContact` calling the child flow:

~~~mermaid
flowchart TD
    P["Parent flow: choosePlan"] --> VF["subflow-state: verifyContact"]
    VF --> A["Child flow: sendCode"]
    A --> B["Child flow: enterCode"]
    B -->|"valid code"| V["Child flow: end verified"]
    B -->|"cancel"| C["Child flow: end cancelled"]
    V -->|"outcome verified"| R["Parent flow: review"]
    C -->|"outcome cancelled"| O["Parent flow: profile"]
~~~

The **child flow** has its own states and events. When it finishes at `verified` or `cancelled`, the result is used to pick a transition in the **parent flow's subflow-state**. When data needs to be returned, declare child flow outputs and corresponding mappings instead of letting parent and child mutate shared data arbitrarily.

Subflows help reuse a journey with clear inputs and outputs. Do not extract subflows per screen if doing so makes the model harder to understand.

## 12. How Do Binding, Validation, and Scope Relate to the Four Concepts?

**Flow/state/event/transition** control **the path**. **Binding/validation/scope** determine **which data is accepted, whether it qualifies to advance, and how long it lives**.

An example:

~~~xml
<view-state id="profile" view="enrollment/profile" model="draft">
    <binder>
        <binding property="fullName" required="true"/>
        <binding property="email" required="true"/>
    </binder>
    <transition on="next" to="choosePlan"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

When the form at `profile` sends the `next` event, Web Flow can bind `fullName` and `email` onto `draft` and validate the data per configuration before leaving the state. If data is invalid, the flow typically stays on the view-state and returns errors for correction.

When the form sends `cancel`, a transition with `bind="false"` avoids processing unnecessary form data. Some step transitions may need to skip validation while still binding data; choose according to specific requirements rather than putting `bind="false"` on every back button.

### 12.1. Data Scopes

| Scope | Purpose | Example |
| --- | --- | --- |
| `requestScope` | Short-lived data within a single request processing cycle | Temporary lookup result |
| `flashScope` | Temporary messages for an appropriate navigation/render cycle | Update warning |
| `viewScope` | Data for the currently active view-state | Option list used only on the plan selection screen |
| `flowScope` | Data retained across states of a single execution | Enrollment `draft` |
| `conversationScope` | Shared context across a conversation with flows/subflows | Shared data between parent/child flows when needed |

Do not use a shared HTTP session attribute named `draft` across all flow executions: two tabs can overwrite each other's data. Business data that must live across days must be saved durably via a service/database rather than relying on an unfinished flow execution.

### 12.2. Transitions Do Not Replace Service-Layer Checks

Even though the `save` state can only be reached via the `confirm` event, the service must still:

1. Authenticate and verify authorization for the data.
2. Re-validate the entire draft and the latest business conditions.
3. Execute an appropriate transaction.
4. Guard against creating duplicate records if the request is retried.

A client can forge an event; a previously valid process can also become stale when underlying resources change. **The flow map organizes navigation, while the service protects business invariants.**

## 13. Common Misconceptions When Drawing Flows

**Confusing state with URL.** A flow can pass through many view-states using the same flow endpoint and an execution key to continue. The URL is not the state name and does not decide instead of transitions.

**Confusing event with transition.** `next` is just a signal. `<transition on="next" to="review"/>` is the concrete navigation rule in the state containing it.

**Confusing event with form data.** `confirm` is intent; `planCode` is data. Both appear in the request but are handled differently.

**Confusing action-state with view-state.** An action-state runs server logic and can transition immediately; it does not implicitly render a page.

**Confusing exceptions with business outcomes.** A service throwing an exception does not automatically mean an `error` event. Choose a strategy for turning business failures into outcomes, handling exceptions, and giving appropriate feedback.

**Assuming a `back` event always keeps unsubmitted form data.** If `bind="false"` is used, values the user just typed into the form that have not yet been saved to the model may be discarded. Align behavior with product requirements.

**Treating end-state like a rollback.** Ending at `cancelled` does not automatically reverse committed transactions or undo work in external systems.

**Relying on transitions to prevent duplicate submissions.** A validly handled event can still be resent due to network retries. Services must guarantee idempotency and data constraints.

## 14. How to Design a Flow Before Writing XML

When given a requirement for "multi-step course enrollment," you can structure modeling in order:

1. **Identify one primary flow.** Give it a name expressing the business process, e.g., `courseEnrollment`.
2. **List the states.** Distinguish user screens (`profile`, `choosePlan`, `review`), server actions (`save`), and endpoints (`completed`, `cancelled`).
3. **List events for each state.** For instance, `profile` has `next`, `cancel`; `review` has `edit`, `confirm`, `cancel`.
4. **Draw transitions for every valid event.** Especially back, cancel, and error cases.
5. **Define data and scopes.** Choose where to hold the draft, which fields are bound, per-step validation, and final validation.
6. **Mark business operations.** Which service is called upon confirm, failure handling, transactions, idempotency, and authorization.
7. **Define recovery behavior.** Behavior on validation error, expired execution, stale tab, and repeated submit.
8. **Translate the diagram into XML and write tests.** Every important path must have a test scenario.

A diagram is valuable when looking at it immediately shows which states cause side effects, which wait for the user, and which events are valid at each point.

## 15. Testing State–Event–Transition Relationships

An effective approach is to build a **state transition table** before writing tests:

| Initial state | Event/condition | Expected state/result |
| --- | --- | --- |
| Flow start | start | profile |
| profile | next + valid data | choosePlan |
| profile | next + invalid email | Stay in `profile`, show errors |
| profile | cancel | cancelled |
| choosePlan | back | profile |
| choosePlan | next + valid `planCode` | review |
| choosePlan | confirm | `save` must not be triggered |
| review | edit | profile |
| review | cancel | cancelled |
| review | confirm | `save` then `completed` on success |
| save | Modeled business failure outcome | Declared error-handling state |
| completed | Resend old `confirm` | No second enrollment created |

Pseudocode for a flow test:

~~~text
execution = startFlow("courseEnrollment")
assertCurrentState(execution, "profile")

execution = sendEvent(execution, "next", {
    fullName: "Nguyen An",
    email: "an@example.com"
})
assertCurrentState(execution, "choosePlan")

execution = sendEvent(execution, "back")
assertCurrentState(execution, "profile")
assertFlowValue(execution, "draft.email", "an@example.com")
~~~

The snippet above is **scenario pseudocode**, not a runnable test API verbatim. When implementing, use the testing tools matching your Web Flow version and also test Spring MVC request binding, validators, exceptions, sessions, timeouts, concurrency, and service idempotency.

### 15.1. Path Testing Differs from Business Logic Testing

A test asserting `review + confirm → save` proves the flow picks the right transition. It **does not** prove the database writes only one record when two concurrent requests arrive. Service/repository business and transaction tests are needed for those invariants.

### 15.2. Diagnosing When an Event Does Not Reach the Expected State

Check in order:

1. Is the current flow execution the run the user intended to resume?
2. What is the current state, and does the sent event have the exact expected name?
3. Does that state declare a matching transition?
4. Did binding or validation block leaving the state?
5. Did the action/decision return the expected outcome or branch?
6. Did the service throw an exception or did the session state expire?

Clarifying these six questions locates the fault in **flow**, **state**, **event**, or **transition**, rather than patching controllers by guesswork.

## 16. Practice Exercise: Draw a Consultation Booking Flow Yourself

Model a **consultation booking** process consisting of: selecting date and time, entering contact info, verifying phone number, reviewing the appointment, and confirming.

Requirements:

1. Name the main flow and draw at least four view-states, one action-state, and two end-states.
2. Attach `next`, `back`, `cancel`, `confirm` events to the appropriate states, without using events to reference page numbers directly.
3. Extract verification into a subflow with two outcomes `verified` and `cancelled`. Specify the parent flow's target state for each outcome.
4. Identify which data belongs in `flowScope` and which only needs `viewScope`.
5. Draw the branch when the selected time slot is no longer available upon confirmation; explain why the condition must still be checked inside the service transaction.
6. Write a test table for three situations: `confirm` sent in the wrong state, validation error on the contact page, and the user submitting `confirm` twice.

**Self-check hints:** If you remove an event from a state, do you know clearly what will happen? If the user clicks Back while preserving the draft, can you explain why the data remains? If the service fails, do you have a testable path and an appropriate message?

## 17. Summary

A **flow** is the entire journey; a **state** is a position/step in the journey; an **event** is a signal occurring in the current context; a **transition** is the rule moving the flow from a source state to a target state when the signal and conditions permit. One flow definition can be executed many times; each flow execution holds the state and data of a separate run.

Web Flow uses these elements to coordinate view-states, action-states, decision-states, subflow-states, and end-states across multiple HTTP requests. Binding, validation, and scopes handle data at each step; Spring MVC integrates request handling and view rendering; services handle authorization, transactions, final validity, and duplicate-write protection.

**Review Questions**

1. Why can the same `next` event in two different states lead to two different destinations?
2. Distinguish between a flow definition and a flow execution using a scenario with two registering users.
3. If a request sends the `confirm` event from the `profile` state, which component must the flow rely on so it does not jump straight to `save`?
4. How does a `success` event from an action-state differ from a `next` event from a form?
5. When a child flow finishes, in which state of the parent flow is that result used?
6. How are a validation error and a missing transition similar or different?
7. Why does a correct transition alone not guarantee that a data-saving operation is safe under retries?
