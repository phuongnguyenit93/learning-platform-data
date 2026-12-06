# States and Transitions in the Spring Web Flow Control Model

> **Chapter:** Execution Architecture  
> **Goal:** Read and design the Spring Web Flow (SWF) control model as a graph of **states** and **transitions**; understand how a **FlowExecution** executes that graph across HTTP requests, and distinguish the roles of events, actions, conditions, scopes, validation, and end points.

## 1. The Problem: A Journey Is More Than a Sequence of Pages

Suppose an appointment booking application needs to support:

1. Choosing a service.
2. Choosing a time slot.
3. Entering the booker's contact information.
4. Reviewing and confirming.

The user can click **Next**, **Back**, or **Cancel**. Upon confirmation, the system must check whether the time slot is still available. If the slot is taken, return to the slot selection screen while preserving valid entered data. If booking succeeds, end the flow.

A linear navigation diagram:

~~~text
service -> slot -> contact -> review -> completed
~~~

does not adequately express `back`, `cancel`, validation error branches, or service outcomes. Spring Web Flow's control model describes the entire process as a **directed graph**:

- **Vertices:** meaningful states in the flow lifecycle.
- **Edges:** valid transitions from a source state to a target state.
- **Edge selection signals:** events and/or conditions evaluated by the flow.
- **Data traveling with the execution:** draft, display data, business results.

~~~mermaid
flowchart TD
    S["chooseService<br/>view-state"] -->|"next"| T["chooseSlot<br/>view-state"]
    T -->|"back"| S
    T -->|"next"| C["contact<br/>view-state"]
    C -->|"back"| T
    C -->|"next"| R["review<br/>view-state"]
    R -->|"edit"| T
    R -->|"confirm"| B["reserve<br/>action-state"]
    B -->|"booked"| E(("completed<br/>end-state"))
    B -->|"slotUnavailable"| T
    S -->|"cancel"| X(("cancelled"))
    T -->|"cancel"| X
    C -->|"cancel"| X
    R -->|"cancel"| X
~~~

**Key point:** A flow does not automatically "move to the next page." It changes state only when a matching **transition rule** is executed.

## 2. Four Terms to Distinguish Before Reading XML

| Concept | Modeling Unit | Question Answered |
| --- | --- | --- |
| **FlowDefinition** | Static definition, registered by flow ID | What states and transitions does the process have? |
| **State** | A position/step in the control model | Where is the execution, or what is it doing? |
| **Event** | A signal/outcome emitted in the current context | What just happened? |
| **Transition** | Rule moving from source to target | Given this event/condition, where does the flow go? |

When the flow actually runs, the framework creates a **FlowExecution**. The execution uses the flow definition while maintaining its own **current state and data**, rather than sharing a global `currentState` variable across all users.

Example:

~~~text
FlowDefinition "appointment"
  states: chooseService, chooseSlot, contact, review, reserve, completed...

Execution A -> current state: chooseSlot
Execution B -> current state: review
Execution C -> current state: contact
~~~

All of them execute the same definition yet are at different positions. This is the foundation that lets Spring Web Flow manage multi-request journeys without scattering navigation logic across controllers.

### 2.1. State Names Are Not URLs

`review` is a **state ID** in the flow definition. It does not necessarily have an independent `/review` endpoint. A single Spring MVC/Web Flow endpoint can launch and resume many states of the same flow via an execution key.

Do not conflate these three concepts:

~~~text
Flow ID        = appointment
State ID       = review
Execution key  = key issued by Web Flow for a specific execution continuation
~~~

URL assembly, execution key generation, and redirect usage depend on Web Flow/MVC configuration. Never construct an execution key from a state ID or assume an old URL always represents the latest state.

## 3. A State Is a Control Position, Not Necessarily a Screen

In Spring Web Flow, states have types with different execution semantics.

| State Type | Purpose | Usually Waits for User? | Example |
| --- | --- | --- | --- |
| `view-state` | Display UI, bind/validate form | Yes | `chooseSlot` |
| `action-state` | Invoke one or more server-side actions | No; usually proceeds immediately by outcome | `reserve` |
| `decision-state` | Branch based on a condition | No | `checkEligibility` |
| `subflow-state` | Trigger a child flow and receive outcome | Depends on child flow | `verifyContact` |
| `end-state` | End the corresponding flow session/execution | No subsequent internal transitions | `completed` |

A state is a node in the **control model**. With `action-state` or `decision-state`, the user may never see a dedicated screen even though the flow passed through those states.

### 3.1. View-state: Pause Point Waiting for Interaction

When execution enters `chooseSlot`, the framework can render the form and pause to wait for an event from the next request. The form can submit `next`, `back`, or `cancel`; these events only have meaning because the current state declares matching transitions.

~~~xml
<view-state id="chooseSlot"
            view="appointment/choose-slot"
            model="draft">
    <transition on="next" to="contact"/>
    <transition on="back" to="chooseService" bind="false"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

Note: this XML snippet focuses on navigation; field bindings can be further declared via `<binder>`.

### 3.2. Action-state: State Running Server-Side Logic

~~~xml
<action-state id="reserve">
    <evaluate expression="appointmentAction.reserve(requestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

`reserve` calls Java code to execute business logic and returns an event reflecting the outcome. If the result is `booked`, execution enters `completed`; if the slot is full, it returns to `chooseSlot`.

**An `action-state` is not automatically a new HTTP request.** It can execute right after the `confirm` transition inside the current request and then continue to a `view-state` or `end-state`.

### 3.3. Decision-state: Conditional Branching State

~~~xml
<decision-state id="checkEligibility">
    <if test="appointmentPolicy.isEligible(flowScope.draft)"
        then="review"
        else="notEligible"/>
</decision-state>
~~~

This is a control branch based on a boolean check, unlike a user clicking a button to emit an event. The condition should be side-effect-free, because a flow may pass through a decision-state multiple times during edit/restart journeys.

### 3.4. Subflow-state: A State Representing a Sub-Journey

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="flowScope.draft.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="contact"/>
</subflow-state>
~~~

`verifyContact` is **a state of the parent flow**, yet when activated it opens a child flow with its own states, events, and transitions. The child flow's outcome upon completion is used to select a transition on the parent flow's `subflow-state`.

### 3.5. End-state: Stopping Flow Control

~~~xml
<end-state id="completed" view="appointment/completed"/>
<end-state id="cancelled" view="appointment/cancelled"/>
~~~

`end-state` marks completion according to the definition. It **does not mean** rolling back the database, automatically cancelling an already committed booking, or wiping all persistent data in external systems.

## 4. A Transition Is a Rule Owned by the Source State

A transition can be viewed as:

~~~text
source state + trigger/condition + optional action -> target state
~~~

Example:

~~~xml
<view-state id="contact" view="appointment/contact" model="draft">
    <transition on="back" to="chooseSlot" bind="false"/>
    <transition on="next" to="review"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

Here, the **source** is implied by the state containing `<transition>`, and the `to` attribute specifies the **target**.

| Source | Event | Target |
| --- | --- | --- |
| contact | back | chooseSlot |
| contact | next | review |
| contact | cancel | cancelled |

If the `next` event is sent while at `chooseSlot`, `contact`'s transition **is not applied**. Each state declares its own valid events and paths.

### 4.1. Same Event, Different Targets Depending on State

~~~xml
<view-state id="chooseService" view="appointment/service">
    <transition on="next" to="chooseSlot"/>
</view-state>

<view-state id="chooseSlot" view="appointment/slot">
    <transition on="next" to="contact"/>
</view-state>

<view-state id="contact" view="appointment/contact">
    <transition on="next" to="review"/>
</view-state>
~~~

The `next` event has no flow-wide fixed destination. At runtime, the flow needs to know the **current state** before selecting a transition.

### 4.2. A State Can Have Multiple Transitions

`review` can support:

~~~xml
<view-state id="review" view="appointment/review">
    <transition on="edit" to="chooseSlot" bind="false"/>
    <transition on="confirm" to="reserve" bind="false"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
~~~

This makes `review` a **valid branching point** in the graph. Without a `next` transition on this state, sending `next` will not implicitly be interpreted as `confirm`.

## 5. An Event Is a Trigger Signal, Not an Arbitrary Command

In Spring Web Flow, an **Event** has an event ID and may carry attributes per the API. Events can originate from:

1. **User's HTTP form:** `next`, `back`, `cancel`, `confirm`.
2. **Server-side action result:** `booked`, `slotUnavailable`, `statusUnknown`.
3. **Child flow outcome:** `verified` or `cancelled`.

Example of a request emitting an event:

~~~http
POST /appointment?execution=e1s2 HTTP/1.1
Content-Type: application/x-www-form-urlencoded

_eventId=next&slotId=42
~~~

`execution=e1s2` is an **illustrative value**; real keys are issued by Web Flow, and how the framework handles keys depends on the repository. `_eventId=next` signals the intent to advance. `slotId=42` is request data for binding/validation.

**An event must not be treated as proof of authorization.** Clients can tamper with `_eventId` or resubmit old forms; the framework and services must independently protect navigation, data, and permissions.

### 5.1. Java Action Returning an Event

An application action bean can return `org.springframework.webflow.execution.Event`:

~~~java
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class AppointmentAction {

    private final AppointmentService service;

    public AppointmentAction(AppointmentService service) {
        this.service = service;
    }

    public Event reserve(RequestContext context) {
        AppointmentDraft draft =
                (AppointmentDraft) context.getFlowScope().get("draft");

        ReservationOutcome result = service.reserveOnce(draft);

        if (result.isBooked()) {
            context.getFlowScope().put(
                    "reservationId", result.getReservationId());
            return new Event(this, "booked");
        }
        if (result.isSlotUnavailable()) {
            return new Event(this, "slotUnavailable");
        }
        if (result.isOutcomeUnknown()) {
            return new Event(this, "statusUnknown");
        }
        throw new IllegalStateException("Unhandled reservation outcome");
    }
}
~~~

`AppointmentService`, `AppointmentDraft`, and `ReservationOutcome` are illustrative application-defined types. Outcome names are part of the **Java–flow XML contract**: if an action returns `statusUnknown`, the action-state must have a transition or suitable handling mechanism for that outcome.

## 6. Transition Selection: How Does the Engine Choose a Path?

For a `view-state` awaiting interaction, the logical processing flow is typically:

~~~mermaid
flowchart TD
    A["Receive request with execution key"] --> B["Restore FlowExecution"]
    B --> C["Determine current state"]
    C --> D["Receive event and request data"]
    D --> E["Binding / validation if applicable"]
    E --> F{"Valid?"}
    F -->|"No"| G["Stay on view-state, report errors"]
    F -->|"Yes"| H["Find matching transition"]
    H --> I{"Transition exists?"}
    I -->|"No"| J["Handle undeclared event per framework policy"]
    I -->|"Yes"| K["Execute related transition/actions"]
    K --> L["Enter target state"]
    L --> M{"Does target pause?"}
    M -->|"Yes"| N["Render view, save/pause execution"]
    M -->|"No"| O["Continue action/decision/end-state"]
~~~

This is a **conceptual** diagram and does not specify the exact callback, transition criteria, binding, and validation order for every state type across all versions. With an `action-state`, the event can be emitted by an action rather than HTTP.

### 6.1. Undeclared Events Are Not Inferred Automatically

Suppose `review` has `edit`, `confirm`, and `cancel`, but a client sends `next`. With no matching path, the engine handles the unhandled event according to Web Flow's mechanism/configuration, which may cause an execution error or appropriate response.

Never "automatically" route an unknown event to a success `end-state`. Test abnormal requests, especially around write operations.

### 6.2. Guards and Conditions Are Not the Same as Validation

A transition/decision can depend on a condition:

~~~xml
<decision-state id="checkEligibility">
    <if test="appointmentPolicy.canContinue(flowScope.draft)"
        then="review"
        else="chooseSlot"/>
</decision-state>
~~~

The `canContinue(...)` policy checks a navigation condition, whereas **validation** checks bound form data. For example:

- `slotId` is not a valid number: conversion error.
- `slotId` is empty: required/validation error.
- `slotId` is well-formed but already taken: business outcome from the service.
- User lacks permission: rejected by security/service.

Do not lump every situation into a vague `on="error"` transition.

## 7. One HTTP Request Can Traverse Multiple States

A common misconception is "one state corresponds to one HTTP request." In Spring Web Flow, states like `action-state` and `decision-state` can execute sequentially on the server before the framework returns a response.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as FlowExecutor
    participant A as AppointmentAction
    participant S as AppointmentService
    U->>B: Click Confirm at review
    B->>F: POST event=confirm, execution key
    F->>F: review --confirm--> reserve
    F->>A: reserve(requestContext)
    A->>S: reserveOnce(draft)
    S-->>A: ReservationOutcome BOOKED
    A-->>F: Event booked
    F->>F: reserve --booked--> completed
    F-->>B: HTTP response/redirect per configuration
    B-->>U: Display result
~~~

Within a single request, execution can traverse multiple vertices of the graph until it reaches a pausing `view-state` or an `end-state`.

**`view-state`** is usually the boundary between requests, because the user needs time to fill out a form. Never hold an HTTP thread or database transaction open across that wait time.

### 7.1. FlowExecution Is a Running State Machine

If `FlowDefinition` is a **transit map**, `FlowExecution` is a **specific trip** currently at one location, carrying its own luggage (scope data) and continuation history.

| Component | Nature |
| --- | --- |
| `FlowDefinition` | Reusable; does not store per-user current state |
| `FlowExecution` | A single run with its own current state and data |
| `FlowSession` | Execution context of an active flow inside an execution; can be nested with subflows |
| `FlowExecutionRepository` | Saves/restores executions across requests per configuration |
| `FlowExecutor` | Coordinates start/resume and executes states/transitions |

These components work together, but their names are not interchangeable. In particular, **the repository does not define paths**; it stores restorable executions so the engine can continue along the defined paths.

## 8. Start, Pause, Resume, and End

An execution has a typical lifecycle:

~~~text
START
  -> pick start state
  -> execute needed states/actions
  -> reach view-state, render and PAUSE
  -> receive next request, RESUME via execution key
  -> event + transition -> another state
  -> ... repeat ...
  -> end-state -> END
~~~

This explains why the framework must persist execution state between requests, even though HTTP is stateless at the protocol level.

### 8.1. Current State Does Not Live in a Singleton Controller Field

If an application uses a `currentStep` field on a singleton controller, multiple users will overwrite each other. Web Flow isolates state per execution and scope, allowing the same flow definition to serve many independent requests and journeys.

### 8.2. Start-state and End-state Have Architectural Significance

A flow starts at the declared `start-state` or the one selected by framework rules. Transitions from it must lead to a valid pause or end point.

A flow must not contain an infinite loop among `action-state`s that never reaches a view or `end-state`, as that can hang an HTTP request indefinitely. When building the graph, inspect cycles among synchronous states.

## 9. Sample XML: Complete Control Model

The following example focuses on describing the state and transition types of the `appointment` flow. Model classes, Java beans, validators, views, and Spring MVC integration must be provided by the application.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="chooseService">

    <var name="draft" class="com.example.appointment.AppointmentDraft"/>

    <on-start>
        <evaluate expression="appointmentDraftFactory.initialize(draft)"/>
    </on-start>

    <view-state id="chooseService"
                view="appointment/service"
                model="draft">
        <binder>
            <binding property="serviceCode" required="true"/>
        </binder>
        <transition on="next" to="chooseSlot"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="chooseSlot"
                view="appointment/slot"
                model="draft">
        <on-render>
            <evaluate expression="appointmentCatalog.listSlots(draft.serviceCode)"
                      result="viewScope.slots"/>
        </on-render>
        <binder>
            <binding property="slotId" required="true"/>
        </binder>
        <transition on="back" to="chooseService" bind="false"/>
        <transition on="next" to="contact"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="contact"
                view="appointment/contact"
                model="draft">
        <binder>
            <binding property="name" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="back" to="chooseSlot" bind="false"/>
        <transition on="next" to="checkEligibility"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <decision-state id="checkEligibility">
        <if test="appointmentPolicy.canReview(draft)"
            then="review"
            else="contact"/>
    </decision-state>

    <view-state id="review" view="appointment/review">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="confirm" to="reserve" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="appointmentAction.reserve(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
        <transition on="statusUnknown" to="pending"/>
    </action-state>

    <view-state id="pending" view="appointment/pending">
        <transition on="check" to="checkReservation" bind="false"/>
    </view-state>

    <action-state id="checkReservation">
        <evaluate expression="appointmentAction.checkStatus(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="pending" to="pending"/>
    </action-state>

    <end-state id="completed" view="appointment/completed"/>
    <end-state id="cancelled" view="appointment/cancelled"/>
</flow>
~~~

### 9.1. How to Read the XML as a Graph

1. `<flow>` describes the process and starting point.
2. `<view-state>` represents a pause/wait point for the user.
3. `<action-state>` represents a server-side execution step.
4. `<decision-state>` picks a branch based on a condition.
5. `<transition on="..." to="...">` describes an edge from its enclosing state to a target.
6. `<end-state>` defines terminal nodes.
7. `<var>`, `model`, `<binder>`, and `<evaluate>` coordinate data with control flow.

Note: in the `checkReservation` `action-state`, the `checkStatus` method should be implemented to **only look up/reconcile**, never to create a new booking. `statusUnknown` indicates that a prior write may have committed with an uncertain result; never automatically retry with a new request.

### 9.2. Why Not Use Controller `if`/`else` for Every Step?

A controller can manually branch with `if (step == 2) ...`, but once there are many back/cancel/retry branches, the logic becomes hard to read and test. With Web Flow, every transition is represented as an explicit edge right in the definition; readers can tabulate paths and verify target states.

## 10. Transition Actions and State Lifecycle Callbacks

A transition does not have to be an empty edge. It can contain actions executed during the transition:

~~~xml
<transition on="next" to="review">
    <evaluate expression="appointmentSummary.prepare(draft)"/>
</transition>
~~~

When the source state processes `next` and that transition is selected, the `prepare` action runs during the transition. However, important business write operations with multiple outcomes are usually better placed in a dedicated `action-state` to express recovery branches clearly.

States can also have lifecycle-bound actions:

~~~xml
<view-state id="chooseSlot" view="appointment/slot">
    <on-entry>
        <evaluate expression="appointmentPresenter.onChooseSlotEntered()"/>
    </on-entry>
    <transition on="next" to="contact"/>
    <on-exit>
        <evaluate expression="appointmentPresenter.onChooseSlotExited()"/>
    </on-exit>
</view-state>
~~~

This snippet illustrates the **entry/exit action** concept; the methods are application-provided. When implementing, check element placement against the XSD for your specific Web Flow version. Never place payment/booking-creation logic inside an action meant only to prepare display data, because a state may be re-entered when the user goes back.

### 10.1. Actions in Definitions vs. FlowExecutionListener Callbacks

`on-entry` and `on-exit` are behaviors **defined inside the flow**. `FlowExecutionListener` is an executor observation/extension point with its own lifecycle callbacks.

If an action needs to emit an event controlling transitions, use the action/event mechanism. Observation listeners should not arbitrarily alter the graph or create bookings when a state is entered.

## 11. How Do Binding and Validation Affect Transitions?

A `view-state` can bind request fields before letting the `next` event take a transition. Pattern:

~~~xml
<view-state id="contact"
            view="appointment/contact"
            model="draft">
    <binder>
        <binding property="name" required="true"/>
        <binding property="email" required="true"/>
    </binder>
    <transition on="next" to="review"/>
    <transition on="back" to="chooseSlot" bind="false"/>
</view-state>
~~~

If `email` is blank or malformed according to the registered validator, the user normally **stays at `contact`** to fix it. Having a `next` transition in XML does not mean every request with `_eventId=next` is allowed to proceed regardless of binding/validation errors.

### 11.1. Form Errors Are Not Business Events

| Input/Scenario | Detection Layer | Sensible Response |
| --- | --- | --- |
| Missing `email` | Binder/validator | Stay at `contact`, report field error |
| `slotId` wrong type | Converter/binding | Stay at `chooseSlot`, report field error |
| `slotId` valid format but full | Service at confirm step | `slotUnavailable` event, return to `chooseSlot` |
| Booking permission revoked | Security/service | Deny operation, do not fake a success outcome |
| Write timeout with uncertain result | Service/action | `statusUnknown` event, allow reconciliation |

The distinction is that **control events** reflect a known outcome or form intent; **validation** guards data acceptance before a transition succeeds.

### 11.2. Back with `bind="false"`

Back/Cancel buttons often need to work even when the form is currently invalid. `bind="false"` skips binding on the matching transition.

Side effect to note: changes the user just typed that have not been bound **may be discarded** when going back. If the product requires preserving that data, binding/validation behavior on Back must be designed explicitly.

## 12. Scopes Are Data; States Are Control

The state/transition model does not by itself answer **where data lives**. Typically:

| Scope | Example | High-Level Lifecycle |
| --- | --- | --- |
| `requestScope` | Temporary lookup result for one request | Brief within a single processing pass |
| `flashScope` | Short-lived notice across one navigation cycle | Follows flash/render lifecycle |
| `viewScope` | Slot list shown at `chooseSlot` | Tied to the `view-state` |
| `flowScope` | `AppointmentDraft`, business `requestId` | Across multiple states of the execution |
| `conversationScope` | Data shared across related flow sessions | Across the conversation per configuration |

`State` describes **which step we are on**, whereas data scopes answer **what was entered and how long it must be kept**.

If at `contact` the user clicks Back to `chooseSlot`, the transition updates control state; the draft in `flowScope` may retain previously bound fields like email, while unbound edits are not automatically saved.

### 12.1. A Flow Can Have Multiple Concurrent Executions

Two different tabs can create two independent executions, or share an execution key if the user duplicates a tab. Never store a draft in a static field or a generic HTTP session attribute named `draft`, as that can mix data between journeys.

### 12.2. Do Not Store Attached Entities in `flowScope`

Flow executions may be snapshotted/serialized depending on the repository. Keep compact DTOs, IDs, and data needed for interaction. Attached JPA entities, connections, streams, or large query results are unsuitable for long-lived flow state.

## 13. Subflow Transitions: Outcomes from Another Graph

A parent flow may need to verify a phone number before `review`:

~~~mermaid
flowchart TD
    A["Parent flow: contact"] --> B["Parent flow: subflow-state verifyPhone"]
    B --> C["Child flow: sendCode"]
    C --> D["Child flow: enterCode"]
    D -->|"valid code"| E(("Child flow: verified"))
    D -->|"cancel"| F(("Child flow: cancelled"))
    E -->|"outcome verified"| G["Parent flow: review"]
    F -->|"outcome cancelled"| A
~~~

The child flow has an independent state/transition graph. When it finishes, its **`end-state` outcome** is used as the result event at the parent flow's `subflow-state`.

Example:

~~~xml
<subflow-state id="verifyPhone" subflow="verifyPhone">
    <input name="phone" value="flowScope.draft.phone"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="contact"/>
</subflow-state>
~~~

If the child flow needs to return additional data, declare output/input mappings with a clear contract. Do not assume the child flow's `flowScope` is the same scope as the parent's, and do not use singleton beans to hold user data.

**A child flow's `end-state` does not automatically end the parent flow**; the parent continues along the transition declared on `subflow-state`.

## 14. Browser Back and Snapshots: Do Not Confuse with the Back Transition

The **browser Back button** controls HTTP navigation history. The **flow Back button** sends a `back` event to select a transition:

~~~xml
<transition on="back" to="chooseSlot" bind="false"/>
~~~

The two behaviors are not synonymous:

- Browser Back may display an old page from cache without sending a request to the server.
- An old page may carry an old execution key/snapshot.
- The repository may still hold that snapshot or may have evicted it.
- If the snapshot is restored, execution may resume from an older state depending on configuration.
- If the snapshot is gone, the request cannot continue as expected and needs a recovery path.

**A flow snapshot is not a transaction rollback.** A committed booking is not undone because the user navigated back to an older HTML page.

### 14.1. Protect Transitions After Completion

If a user resubmits `confirm` from an old snapshot, never rely solely on the flow having reached `completed` to guarantee a second booking is not created. The service needs **idempotency** keyed by business request ID, unique constraints, and proper transaction checks.

## 15. Designing Readable Graphs Without Infinite Loops

A flow can contain valid cycles:

~~~text
chooseSlot --next--> review --edit--> chooseSlot
~~~

The user is actively editing, so looping through a `view-state` makes sense. However, a chain of `action-state`/`decision-state` like this can be dangerous:

~~~text
actionA --success--> actionB --success--> actionA
~~~

Without a pause point or exit condition, the engine can keep running within the same request until hitting time/resource limits.

### 15.1. Graph Design Rules

1. Every state has a **purpose-revealing name**: `review`, `reserve`, `checkEligibility`.
2. Every event has **consistent meaning within its state context**: `confirm`, `cancel`, `slotUnavailable`.
3. Write actions live in states with clear outcomes and recovery paths.
4. Every important state has error, Back, or Cancel paths where business rules allow.
5. Conditional branches must have suitable fallbacks when false.
6. Synchronous cycles must never be infinite.
7. Do not hide critical logic in controllers/listeners outside the graph.
8. After an `end-state`, any durable task that succeeded must be confirmed by the service/database, not merely by the screen.

### 15.2. An Event Can Be Misnamed From a Business Perspective

For instance, `on="success"` from `reserve` is understandable yet lacks semantic clarity if the service has multiple results. `booked` clearly states what succeeded; `slotUnavailable` explains why it went back.

Still, an event name is only helpful when the implementation truly **guarantees the corresponding outcome**. Never emit `booked` before the transaction is durably confirmed.

## 16. Security and Transactions Live Outside the Control Graph

A flow state graph organizes the journey, not security guarantees by itself. A client can:

- Send an event other than the rendered button.
- Tamper with hidden form fields.
- Resubmit a POST from an old snapshot.
- Try to invoke an expired execution or one belonging to another user.

Therefore, beyond transitions, the application needs:

- Spring Security protecting HTTP requests, sessions, and CSRF.
- Flow/state authorization checks if using Web Flow's security integration.
- Service checks for ownership, resource status, and principal permissions.
- Transactions and idempotency to avoid creating duplicate records.
- Safe responses on exceptions, timeouts, or uncertain commit outcomes.

**A valid path in the graph is not proof that the user is authorized to perform the business action.**

### 16.1. Do Not Treat `cancelled` as a Rollback

When the user chooses Cancel, the flow can reach `end-state cancelled`, with no guarantee that prior side effects are undone. If a booking was created earlier, an explicit cancellation operation with clear permissions and policies is required.

## 17. From State Diagram to Test Matrix

Flow testing should start from a **state transition table**. For the `appointment` flow:

| Previous State | Event/Result | Next State or Expected Response |
| --- | --- | --- |
| Not started | Start | `chooseService` |
| `chooseService` | valid `next` | `chooseSlot` |
| `chooseService` | `cancel` | `cancelled` |
| `chooseSlot` | `back` | `chooseService` |
| `chooseSlot` | `next`, valid `slotId` | `contact` |
| `chooseSlot` | `next`, invalid `slotId` format | Stay on `chooseSlot` and report error |
| `contact` | `next`, invalid `email` | Stay on `contact` and report field error |
| `contact` | `next`, valid data, policy `true` | `checkEligibility` → `review` |
| `contact` | `next`, policy `false` | `checkEligibility` → `contact` |
| `review` | `edit` | `chooseSlot` |
| `review` | `confirm` | `reserve` |
| `reserve` | `booked` | `completed` |
| `reserve` | `slotUnavailable` | `chooseSlot` |
| `reserve` | `statusUnknown` | `pending` |
| `pending` | `check` | `checkReservation` |
| `checkReservation` | `booked` | `completed` |
| `checkReservation` | `pending` | `pending` |

A test that only checks whether the review screen renders **does not prove** that the save action runs only once, or that only authorized users can create bookings.

### 17.1. Flow-Level Test (Pseudocode)

~~~text
execution = startFlow("appointment")
assertCurrentState(execution, "chooseService")

execution = sendEvent(execution, "next", {
    serviceCode: "GENERAL"
})
assertCurrentState(execution, "chooseSlot")

execution = sendEvent(execution, "next", {
    slotId: "SLOT-42"
})
assertCurrentState(execution, "contact")

execution = sendEvent(execution, "next", {
    name: "Nguyen An",
    email: "an@example.com"
})
assertCurrentState(execution, "review")
~~~

This is **pseudocode**, not runnable Java API code verbatim. When implementing, use the test utilities appropriate for your SWF version, configure mocks/stubs for service beans, and ensure validation is actually registered.

### 17.2. Testing Each State Type

| Type | What to Test |
| --- | --- |
| `view-state` | Accepts right events, binder targets right fields, validation keeps state on error |
| `action-state` | Service results map to the right `Event`, exceptions are not swallowed |
| `decision-state` | `true`/`false` branches lead to right states, policy has no side effects |
| `subflow-state` | Subflow inputs/outputs and outcomes map correctly |
| `end-state` | Flow ends with defined outcome; do not infer automatic rollback |

### 17.3. Integration Tests for Things the Graph Alone Does Not Guarantee

Test separately:

- Two `confirm` POSTs with the same request ID do not create duplicate bookings.
- An unauthorized user cannot create a booking even by sending a valid event.
- Browser Back/Forward with old execution keys behaves properly per the repository.
- Session expiration returns an appropriate recovery response.
- Service returning an uncertain outcome leads to the lookup step rather than auto-retrying writes.
- Different flows maintain drafts without mixing data.

## 18. Diagnosing When a Flow Lands on the Wrong State

When users report "clicking Next doesn't go to the expected screen," check in order:

1. **Which flow definition is running?** Is the flow ID right?
2. **Which execution is being resumed?** Is the execution key valid and restored by the repository?
3. **What is the current state?** Does it match the view the browser is showing?
4. **Which event was actually sent?** Are `_eventId` or `_eventId_next` button names spelled correctly?
5. **Did binding succeed?** Do allowed fields have valid types and converters?
6. **Did validation block the transition?** Are there messages attached to source fields?
7. **Does that state have a transition for the event?** Does the target ID exist?
8. **Is there an action/decision before the target?** What outcome or branch did it return?
9. **Was there an unhandled exception?** Technical errors differ from business outcomes.
10. **After the transition, is there a subflow or redirect?** Do not guess the current state from the URL alone.

For sensitive data, logs should include only **flow ID, state ID, event ID, categorized outcome, and a safe correlation ID**—never log entire forms/sessions or tokens.

### 18.1. Test Invalid Events Too

If a client at `chooseSlot` tries sending `confirm`, it must not skip `review` and execute `reserve`. The state transition map must explicitly define supported events per state, and tests must confirm write operations do not run from invalid requests.

### 18.2. When an Action Returns an Event With No Transition

Suppose Java adds `statusUnknown`, yet the `reserve` XML still declares only `booked` and `slotUnavailable`. The flow has no path for the new outcome. That is a contract bug between code and definition; add the transition and a test.

## 19. Practice Exercise: Drawing a State Machine for Checkout

Design a `checkout` flow consisting of:

~~~text
cart → shipping → paymentReview → submitOrder → completed
  ^                                 |
  +----------- outOfStock ----------+
~~~

**Requirements:**

1. Define the flow ID, start-state, view-states, an action-state, and two end-states (`completed`, `cancelled`).
2. Add `next`, `back`, `cancel`, and `confirm` events in the proper states.
3. Add a decision-state checking whether the shipping address is valid before `paymentReview`.
4. Write a `<binder>` for address and delivery method fields; invalid data must keep the user on the form.
5. Use `action-state` `submitOrder` with outcomes `placed`, `outOfStock`, `statusUnknown` and matching transitions.
6. Extract a `verifyPhone` subflow with outcomes `verified` and `cancelled`; specify the parent flow branches.
7. Specify which data lives in `flowScope` and which belongs in `viewScope`.
8. Analyze browser Back after an order has been saved: why is service-level idempotency needed?
9. Build a state–event–target table for at least 12 cases, including valid and error branches.
10. Write test pseudocode for `confirm` sent from the wrong state, validation failure, and duplicate submission.

**Graph Hint:**

~~~mermaid
flowchart TD
    C["cart"] -->|"next"| S["shipping"]
    S -->|"next"| V{"validateDelivery"}
    V -->|"true"| R["paymentReview"]
    V -->|"false"| S
    R -->|"confirm"| A["submitOrder"]
    A -->|"placed"| E(("completed"))
    A -->|"outOfStock"| C
    A -->|"statusUnknown"| P["pendingStatus"]
    P -->|"check"| Q["checkOrderStatus"]
    Q -->|"placed"| E
    Q -->|"pending"| P
~~~

**Acceptance Criteria:** the diagram clearly describes state and transition responsibilities; the write action only runs after the right event; conditions and validation are not confused with exceptions; every outcome has a recovery path; services still enforce transactions and authorization independently of the flow.

## 20. Summary and Review Questions

In Spring Web Flow's architecture, **states** represent positions/steps of a journey, and **transitions** are rules moving from a source state to a target state when a corresponding event or condition is processed. **`FlowDefinition`** is the shared control graph, **`FlowExecution`** is a single run with its own current state and data. **`FlowExecutor`** drives that graph, while the **repository** saves/restores executions across multiple HTTP requests.

Each state type plays a distinct role: `view-state` waits for the user, `action-state` invokes server-side logic, `decision-state` branches conditionally, `subflow-state` invokes a child flow, and `end-state` completes. Binding/validation, scopes, security, and transactions work alongside the graph, though they are not synonymous with navigation.

**Self-Check Questions:**

1. Why is calling a `view-state` "a page" insufficient to describe all states in Web Flow?
2. Why can the same `next` event at `chooseService` and `chooseSlot` go to two different targets?
3. Can one HTTP request pass through `review → reserve → completed` without needing three requests?
4. How do `FlowDefinition` and `FlowExecution` differ when there are two users?
5. Why should malformed form data not be treated as a `slotUnavailable` event?
6. At which state type does a parent flow handle a subflow's outcome?
7. Why is Browser Back not equivalent to a `on="back"` transition by default?
8. If the graph takes the right path yet the service creates two bookings on retry, whose responsibility is the bug?
