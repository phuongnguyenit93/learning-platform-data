# Comparing Browser Behavior Against the Designed Diagram

> **Chapter:** First Flow  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys with states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate Spring Web Flow with Spring MVC; and test and recover flows on errors. This lesson focuses on the first verification step after designing: running the flow in a browser, recording what actually happens, and comparing that state/event/transition sequence against your diagram.

Seeing the right page render is not enough to prove the flow works properly. You must verify which action emitted which event, which state the flow was in before and after the action, which transition was chosen, and whether data was retained properly across steps.

## Objectives

After this lesson, you will be able to:

- Launch a flow in a clean browser session and exercise every branch on the diagram.
- Identify states, events, and transitions across configuration, network requests, and server logs.
- Compare the normal path, back navigation, invalid data, and termination branches.
- Distinguish navigation issues from binding, validation, action, session, or flow execution key errors.
- Document discrepancies clearly enough to fix configuration or update the design diagram.

## 1. What does the diagram describe, and what does the browser show?

A flow diagram represents the server-side control structure:

| Element | Meaning during verification |
|---|---|
| **State** | A state of the flow, such as an input screen, a processing step, or an endpoint. |
| **Event** | A signal sent to ask the flow to act, usually originating from a button or form action. |
| **Transition** | A rule moving from the current state to the next state when a matching event arrives and conditions allow. |
| **Guard / condition** | A condition deciding whether a transition may be selected. |
| **Action** | Work executed during a step or transition, such as calling a service or recording a result. |
| **Subflow** | A child flow invoked from a parent flow; the parent continues based on the child's end outcome. |
| **End state** | A termination point of the flow or the outcome a child flow returns to its parent. |

The browser only observes the surface manifestation of the process: page content, buttons, URLs, requests, responses, and session cookies. State tracking and transition decisions execute inside Spring Web Flow on the server.

Therefore, do not infer the state solely from a page title or URL. One view can be reused in multiple situations; an `action-state` can run without rendering a new page; a validation error can keep the flow in the current `view-state`. URLs typically contain flow execution identifier info so the server resumes the right execution session. That value is neither a state name nor business data.

When verifying, record the sequence **prior state → event → transition → next state**. Page content and URLs serve as supporting evidence to confirm that sequence.

## 2. Using a small flow as a verification baseline

Suppose a booking flow has three steps: enter details, review, and complete. Users can go back to edit details. When entered data is invalid, the application displays errors and asks the user to fix them right at the entry step.

Expected behavior diagram:

~~~mermaid
stateDiagram-v2
    [*] --> enter
    enter --> review: next / valid data
    enter --> enter: binding or validation error
    review --> enter: back
    review --> done: confirm
    done --> [*]
~~~

The self-loop on **enter** illustrates the observable result when data is invalid: the user remains on the input screen and sees error messages. Depending on validation configuration, this may simply be a transition that did not advance, rather than necessarily an explicit self-pointing transition declared in XML.

An abbreviated flow XML might look like this:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enter">

    <view-state id="enter" view="booking/enter">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="enter"/>
        <transition on="confirm" to="done"/>
    </view-state>

    <end-state id="done"/>
</flow>
~~~

This is a skeleton for tracing paths, not a complete configuration for a booking application. Models, binding, validation, actions, and the view resolver must be added to match your real application. When verifying, test against the actual running flow XML and configuration; do not use this illustrative diagram to draw conclusions about unconfigured branches.

In Spring Web Flow views, event-emitting buttons typically use the **`_eventId_<event-name>`** parameter naming convention. For example, a button moving from the entry step to review can be written as:

~~~html
<form method="post">
    <!-- Set the form action to the current flow execution URL -->
    <!-- Input fields bind to the view-state's model -->
    <button type="submit" name="_eventId_next" value="next">
        Continue
    </button>
</form>
~~~

The flow execution URL is exposed to the view by Spring Web Flow's integration; how the `action` attribute is written varies with your view technology and Spring MVC configuration. What matters is verifying that the form posts to the current flow execution URL and carries the event expected by the transition. If your configuration uses different event names, form parameter names must match the events in the flow definition.

## 3. Preparing a repeatable test run

Before opening the browser, establish:

1. **Where the flow starts:** the Spring MVC URL or endpoint used to launch the flow.
2. **Which diagram version is being verified:** the diagram must reflect the current configuration, including error and back branches.
3. **Test data:** one valid dataset and at least one intentionally invalid dataset.
4. **Expected results:** view, event, target state, and data that must survive after each action.
5. **Test session:** start with a fresh session to avoid confusing an old flow execution with the current run.

Open a private window or clear test session state appropriately for your environment, then visit the flow launch URL. Do not start by pasting an old flow execution URL from browser history: that URL may belong to an ended or expired execution.

Open Developer Tools before interacting. On the **Network** tab, enable preserving request logs across navigations if your browser supports it. This lets you inspect requests before redirects or page reloads occur. Never share cookies, session identifiers, flow execution keys, or personal data in screenshots or logs sent to others.

## 4. Tracking each event in the browser

Perform one action at a time and wait for the response to finish. Do not click multiple buttons rapidly, as that makes it hard to tell which request produced an observed change.

For every step, record four groups of evidence:

- **Before action:** the displayed page, entered data, and the step where the diagram says the flow resides.
- **Action:** the clicked button or submitted form; the event it is expected to emit.
- **Request/response:** HTTP method, endpoint, event parameter, HTTP status code, any redirect, and returned view.
- **After action:** page content, validation messages, retained data, and the state confirmed by server logs or debugger.

In the Network tab, select the request for the action and inspect its payload or form data. In the example above, clicking Continue should emit event **next**, typically appearing as parameter **_eventId_next**. If the request lacks the expected event parameter, inspect button names, form markup, submit JavaScript handlers, and rendered HTML structure.

A single state transition can produce multiple HTTP requests depending on navigation mechanics and redirect settings. Read the entire chain of related requests rather than looking only at the last one. An HTTP 200 or 302 status alone does not prove the right transition ran; confirm the resulting view and target state.

On the server side, use logs or a debugger to match flow ID, flow execution, current state, received event, and selected transition. You can place breakpoints in relevant actions/services or use the flow execution tracing mechanisms of your Spring Web Flow version. Log only necessary technical identifiers; avoid logging sensitive form payloads, cookies, or session keys.

## 5. Comparing normal and back-navigation paths

With the sample flow, run in this order:

| Step | Browser action | Expected result per diagram |
|---|---|---|
| 1 | Open the flow launch endpoint | Flow starts in state **enter**, displaying the input view. |
| 2 | Enter valid data, click Continue | Request emits event **next**; flow transitions to **review**. |
| 3 | Click Back | Request emits event **back**; flow returns to **enter**. |
| 4 | Inspect entered fields | Data meant to persist remains intact per model and scope design. |
| 5 | Click Continue then Confirm | Flow passes through **review**, receives **confirm**, and ends at **done**. |

After each step, mark the matching transition on the diagram. If the displayed page changes as expected yet logs show the flow passed through an unexpected state, the diagram and configuration are out of sync. If logs confirm the right state while the wrong page appears, inspect view mappings, the view resolver, and data placed in the model.

On the back-navigation step, do not stop at verifying the entry page appears. Verify required data survived, stale temporary data was handled, and continuing a second time does not create an undocumented branch.

## 6. Verifying binding and validation

Use an invalid dataset, such as leaving a required field empty or entering a malformed value. Submit the form just as a real user would.

Typical expected behavior at the input step:

- Error messages appear beside fields or in the designated message area.
- Valid values already entered by the user stay intact so they can fix mistakes.
- The flow does not advance to the review step while the transition's validation condition fails.
- The user can correct the data and resubmit without starting a new flow.

If the page still advances to the next step, check where validation is triggered and what conditions govern the transition. If the page stays put without error messages, check binding, validator configuration, message codes, and how the view renders errors. If field values disappear, check the model bound to the view-state and the scope holding the data.

Distinguish three cases:

1. **Binding error:** request data cannot convert to the model property's type, e.g., typing letters into a numeric field.
2. **Validation error:** data bound successfully, yet violates a business rule, e.g., end date earlier than start date.
3. **Action/service error:** data passed binding and validation, yet server-side processing failed, e.g., the persistence service is unavailable.

These three cases may display similar-looking messages, but their root causes and recovery paths differ. Inspect response errors, message context, logs, and invoked actions to pinpoint which layer failed.

## 7. Verifying subflows and returned outcomes

If the diagram includes child flows, treat calling the subflow and resuming the parent flow as two separate milestones to verify. For example, a booking flow might call a payment flow:

~~~xml
<subflow-state id="payment" subflow="payment-flow">
    <transition on="paid" to="done"/>
    <transition on="cancelled" to="review"/>
</subflow-state>
~~~

Here, the parent flow pauses at state **payment** while **payment-flow** executes. When the child flow ends, its end outcome selects the matching transition in the parent flow. Event names on the parent flow's transitions must match the end-state outcomes returned by the child flow.

Run at least two scenarios: successful payment and user cancellation. For each scenario, check:

- Did the parent flow actually launch the right child flow?
- Did the user see the child flow's views in the proper sequence?
- Did the child flow's end outcome trigger the expected transition in the parent flow?
- Were inputs and outputs exchanged between the two flows mapped accurately?
- On cancel or error, did the parent flow return to a sensible state and keep required data?

If the child flow renders properly yet the parent fails to advance, check end-state names, `subflow-state` transitions, and output mappings. Never assume the parent flow finished simply because the browser left the child flow's screen.

## 8. Testing scopes, sessions, and browser history

Behavior when going back, refreshing, or opening a new tab can depend on the flow execution repository, continuation handling, and session configuration. Test against your application's actual settings.

| Data scope | Lifecycle to remember when testing |
|---|---|
| **requestScope** | Bound only to the current request; never used to retain data across steps. |
| **viewScope** | Bound to one view-state; fits data serving that view. |
| **flashScope** | Used for transient data surviving across one redirect via the flow's flash mechanism. |
| **flowScope** | Retains data throughout the current flow's lifecycle across its states. |
| **conversationScope** | Shares data across the conversation lifecycle, useful when parent and child flows share access. |

Clearly define which data must survive going back, which is needed on only one screen, and which is shared with subflows. Never store data meant for durable persistence in flow scope and treat it as a saved business record. Flow scopes coordinate a single execution; business records must be persisted through services and appropriate data stores.

Run these additional checks:

- **Refresh after submit:** see whether the browser resends the request or displays an existing response. Confirm saving or payment actions do not execute twice unintentionally.
- **Browser Back:** observe whether the application restores an earlier snapshot, asks to reload, or reports an expired execution. Exact behavior depends on repository and continuation settings.
- **Open a new tab:** confirm whether the new tab continues the same execution or begins an independent flow as designed.
- **Double click:** check whether two rapid requests can invoke an action twice; critical business operations need proper duplicate-submission protection.
- **Session timeout:** let the session expire, then continue interacting. The application should return the user to the start or show clear restart instructions.
- **Reusing an old execution URL:** try reopening the URL of an ended or expired flow. The application must handle invalid state per configuration without letting users shortcut business steps.

The flow execution key is execution-coordination metadata. Never tamper with it to try jumping to another state, and never use it as an authorization mechanism. Access rights and action validity must be enforced server-side.

## 9. Classifying discrepancies when results do not match the diagram

When you observe a mismatch, pinpoint the first request and event where reality diverged from expectation. Common causes:

| Symptom | Where to inspect |
|---|---|
| Clicking button sends no request | Whether button is inside form, form validity, or JavaScript blocking submit. |
| Request sent without event | Whether `_eventId_...` parameter name, view event name, and transition config match. |
| Event sent yet flow stays in same state | Whether a transition exists for that event; whether validation or a guard blocked it. |
| Flow moves to unexpected state | Whether another transition shares the event, or a condition/action altered the result. |
| Right state yet wrong view | Inspect `view` attribute, view resolver, template name, and model data. |
| Data disappears on going back | Inspect model, binding, and view/flow/conversation scope lifetimes. |
| Subflow ends yet parent does not advance | Inspect child flow end-states, returned outcomes, and parent transitions. |
| Request reports invalid or expired execution | Inspect session, flow execution key, browser history, and repository. |
| Action invoked multiple times | Inspect refresh, double clicks, client retries, and business idempotency. |

Analyze with a concrete example: the diagram says **enter** receiving **next** goes to **review**, yet the browser still displays the entry page. First check Network to see if the request sent **_eventId_next**. If not, the bug lies in the form or view event. If it did, inspect logs to see whether the flow received the event. If the flow received it without transitioning, inspect validation and guards. If the flow already entered **review**, inspect view mapping and the response. Tracing layer by layer prevents editing the diagram by mistake when the real cause sits in a form or view configuration.

Never update the diagram merely to match buggy behavior. Before changing the diagram, determine whether the observed behavior is an agreed business requirement or an implementation bug. When business requirements change, update both the diagram and configuration under one design decision.

## 10. Recording verification results

For each path, record states, events, and supporting evidence. You can use a template like this in your test notes:

| Prior state | Event / action | Expected state | Actual state | Evidence & conclusion |
|---|---|---|---|---|
| **enter** | **next**, valid data | **review** | … | Request, response, logs |
| **enter** | **next**, invalid data | **enter** | … | Binding/validation errors, preserved data |
| **review** | **back** | **enter** | … | Event, view, and retained data |
| **review** | **confirm** | **done** | … | Action, processing result, end-state |
| **payment** | Child flow returns **paid** or **cancelled** | Matching state in parent flow | … | Child end-state and parent transition |

Mark each row **PASS**, **FAIL**, or **NEEDS INVESTIGATION**. For FAIL rows, record the specific request, event, before/after states from logs, error messages, and reproduction steps. Omit cookies, session identifiers, flow execution keys, and personal data from reports.

A verification pass can be considered complete when:

- The happy path matches the diagram from start state to end-state.
- Back navigation and validation branches behave properly.
- Subflow branches return the right outcomes to the parent flow, if applicable.
- Data lives for the exact scope lifetimes designed.
- Refresh, Back, duplicate submits, and session timeouts have defined behavior.
- Every discrepancy has evidence and is classified as either an implementation bug or a design requirement change.

## 11. From manual checking to automated testing

Browser verification confirms real-world integration across the flow, Spring MVC, views, sessions, and the browser. To keep results stable across future edits, turn important paths into automated tests at the appropriate layers:

- **Service tests:** verify business rules and validation independently of navigation.
- **Flow execution tests:** verify events, transitions, conditions, and state outcomes against the flow definition.
- **Spring MVC integration tests:** verify form binding, responses, redirects, sessions, and view rendering.
- **End-to-end browser tests:** verify users actually see the expected pages, error messages, and navigation across interactions.

Do not merely test that a URL returns HTTP 200. A useful test asserts the submitted event, resulting state transition or state retention, preserved data, and meaningful response content for the user. Keep a targeted set of browser scenarios for critical business journeys; use lower-layer tests to cover combinations of events and conditions quickly.

## Conclusion

Verifying a flow in the browser means connecting three sources of evidence: the design diagram, requests/responses from the browser, and states/events processed by Spring Web Flow on the server. When you record the prior state, event, transition, and next state for both normal and error paths, you can pinpoint exactly which layer is failing and fix the right configuration, view, validation, or flow design.
