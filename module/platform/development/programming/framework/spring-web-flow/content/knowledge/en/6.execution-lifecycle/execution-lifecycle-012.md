# Tracking the Lifecycle With Nested Subflows

## Context and Objectives

This lesson belongs to the **Execution Lifecycle** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys with states, events, transitions, and subflows; applications must also manage form binding, validation, scopes, sessions, Spring MVC integration, testing, and error recovery. When one flow calls a subflow, and that subflow calls yet another subflow, understanding which flow is currently active, what data crosses which boundary, and where control returns is essential for tracking and handling the flow accurately.

After this lesson, you will be able to:

- Distinguish flow definition, flow execution, flow session, and HTTP session.
- Describe the startup, pause, execution, and completion order of nested flows.
- Trace events and output data when a subflow returns results to its parent flow.
- Choose appropriate scopes for sharing data across flow levels.
- Design logging, tests, and handling for cancellations, errors, or expired executions.

## 1. Concepts to Distinguish

Spring Web Flow uses several closely named concepts with distinct meanings:

| Concept | Meaning in the lifecycle |
| --- | --- |
| **Flow definition** | Static definition describing states, transitions, actions, inputs, outputs, and subflows. It acts like a blueprint executable by many users. |
| **Flow execution** | A specific run of a flow. The execution holds runtime state and progress for a multi-step journey. |
| **Flow session** | One participation of a flow definition inside a flow execution. The parent flow and each subflow invocation have separate sessions. |
| **Flow session stack** | Stack of flow sessions inside one execution. The top session is the active flow; parent sessions wait in their subflow-calling states. |
| **HTTP session** | User session at the web container layer. It may participate in storing executions depending on configuration, but is not synonymous with a flow execution or flow session. |

One flow execution can contain multiple flow sessions. When a parent flow invokes a subflow, Spring Web Flow pushes the child flow's session onto the current execution. If that child flow invokes another subflow, another session pushes onto the top. Sessions unwind in reverse order as child flows finish: the deepest child session ends first, then control returns to its immediate parent session.

This creates a **last-in, first-out** (LIFO) relationship. Do not picture each subflow as an independent HTTP request or a completely separate flow execution. HTTP requests can continue resuming the same flow execution while the active session shifts between the parent flow and nested subflow levels.

## 2. Lifecycle From Root Flow to Nested Subflows

A journey might start at root flow `checkout`, invoke `address` to collect an address, and have `address` invoke `postal-validation` to verify the postal code.

General sequence:

1. **Launch root flow:** Spring MVC routes the request to the flow handler. The flow executor looks up the flow definition, creates a flow execution, and initializes the root flow session.
2. **Root flow reaches subflow state:** root flow states and transitions execute until the execution enters the state responsible for calling the child flow.
3. **Map inputs and start child flow:** input expressions evaluate in the parent flow context. The child flow receives input values and begins its own session lifecycle.
4. **Child flow handles states and events:** the user may step through multiple `view-state`s, `action-state`s, `decision-state`s, and transitions in the child flow. The parent flow stays waiting at the subflow state.
5. **Child flow invokes a deeper subflow:** if the child flow enters another subflow state, a new flow session pushes onto the stack. The intermediate child flow becomes a waiting parent session.
6. **Deepest subflow finishes:** an end state emits an outcome. Outputs are published as attributes of the event returned to its caller; the child session ends and pops off the stack.
7. **Immediate parent flow resumes:** the matching transition on the subflow state receives the outcome event. Actions in that transition can read outputs via `currentEvent.attributes`, store data in an appropriate scope, and move to the next state.
8. **Results bubble up through levels:** when the intermediate flow finishes, it returns an event and outputs to the root flow using the same mechanism. The root flow continues its journey.
9. **Root flow ends:** when the root flow enters an end state, the entire flow execution ends. Data tied to the execution's lifetime is released per scope and repository rules.

The diagram below traces the path of control. Browser requests may interleave between processing steps; the diagram focuses on the relationship across flow sessions.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as Flow execution
    participant P as Flow checkout
    participant C as Subflow address
    participant N as Subflow postal-validation

    B->>E: Launch checkout
    E->>P: Create root flow session
    P->>P: Run states and transitions
    P->>C: Enter subflow state, pass input
    C->>C: Run address entry states
    C->>N: Enter subflow state, pass postalCode
    N->>N: Validate and normalize postal code
    N-->>C: End state verified + output
    C->>C: Transition receives event, updates address
    C-->>P: End state addressConfirmed + output
    P->>P: Transition receives event, saves address
    P->>P: Continue to payment state
    P-->>E: Root flow ends
    E-->>B: Return journey completion response
```

As long as a subflow has not ended, subsequent requests keep routing to the active flow execution. When the top session is `postal-validation`, user events are handled inside that flow; parent flow `address` and root flow `checkout` do not receive those events yet.

## 3. Boundaries Between Parent Flow and Child Flow

### Starting a Subflow

A state calling a subflow is typically declared with `subflow-state`. The `subflow` attribute identifies the flow definition to run. Each `input` element maps a value from the caller's context to an input declared by the child flow.

For example, the root flow needs to collect a shipping address:

```xml
<subflow-state id="collectAddress" subflow="address">
    <input name="customerId" value="flowScope.customerId"/>
    <transition on="addressConfirmed" to="payment">
        <evaluate expression="currentEvent.attributes.address"
                  result="flowScope.shippingAddress"/>
    </transition>
    <transition on="cancelled" to="review"/>
</subflow-state>
```

The `address` flow declares the matching input:

```xml
<flow>
    <input name="customerId" type="long" required="true"/>

    <on-start>
        <evaluate expression="customerService.load(customerId)"
                  result="flowScope.customer"/>
    </on-start>

    <!-- Address entry and confirmation states declared here. -->
</flow>
```

Input names on both sides must match. Expressions in the parent flow determine which values are passed in; input declarations in the child flow specify the expected name, type, and required constraint. If a required input is missing, has the wrong type, or an expression fails to evaluate, the flow may fail to launch as expected.

Inputs provide initial call data to the child flow. They do not turn the parent's flow scope into a shared flow scope. The child flow has its own context and lifecycle; to share data after startup, explicitly use outputs or an intentional shared scope.

### Ending a Subflow

An end state in the child flow defines the returned outcome. The end state's ID becomes the event received by the calling flow. `output` elements publish values for the caller to read from event attributes.

Example at the end of the `address` flow:

```xml
<end-state id="addressConfirmed">
    <output name="address" value="flowScope.address"/>
</end-state>

<end-state id="cancelled"/>
```

When `addressConfirmed` triggers, the parent flow receives event `addressConfirmed`. The matching transition in `subflow-state` can read the output value via `currentEvent.attributes.address` and write it into the parent's `flowScope.shippingAddress`. For `cancelled`, the parent receives event `cancelled` and follows the cancel transition.

Keep these three names consistent:

- The end state's ID in the child flow.
- The `on` value on the `subflow-state` transition in the parent flow.
- The output name published by the child flow and the attribute name read by the parent flow.

If a child flow finishes with an event for which the parent flow has no matching transition, the journey cannot proceed down the intended path. Explicitly handle success, cancel, and any other business outcomes.

### Nesting One More Subflow Level

Inside the `address` flow, postal-code verification can be extracted into its own flow:

```xml
<subflow-state id="verifyPostalCode" subflow="postal-validation">
    <input name="postalCode" value="flowScope.address.postalCode"/>
    <transition on="verified" to="addressConfirmed">
        <evaluate expression="currentEvent.attributes.normalizedPostalCode"
                  result="flowScope.address.postalCode"/>
    </transition>
    <transition on="invalid" to="editAddress"/>
</subflow-state>
```

The `postal-validation` flow can end like this:

```xml
<end-state id="verified">
    <output name="normalizedPostalCode"
            value="postalService.normalize(postalCode)"/>
</end-state>

<end-state id="invalid"/>
```

When `postal-validation` finishes with `verified`, `address` receives the event, updates the normalized postal code, and advances to `addressConfirmed`. Then `address` ends and returns the address to `checkout`. These are two separate returns: the deepest flow's output belongs first to its direct caller; the intermediate flow then decides what data to export onward to the root flow.

These XML snippets illustrate calling and returning boundaries. In a real application, declare the full `view-state`s, models, validators, transitions, and flow definitions; verify namespaces and registry setup for your active version.

## 4. Tracking Data Across Scopes

Nested subflows often produce bugs when data is created at one level and read at another. Separate data lifetime from flow call relationships.

| Scope | Lifetime and visibility | Notes with subflows |
| --- | --- | --- |
| `requestScope` | Within the current request | Not for retaining data across multiple submits or flow steps. |
| `viewScope` | Lifetime of the current `view-state` | Fits data serving a single screen; never treat as storage spanning subflows. |
| `flashScope` | Temporary data serving transitions per framework rules | Verify exact retention and clearing timing; do not substitute for long-lived business data. |
| `flowScope` | Lifetime of a single flow session | Every flow session has its own flow scope. A child flow cannot automatically read the parent flow's private flow scope variables. |
| `conversationScope` | Lifetime of the root flow execution's conversation | Can share data across flow sessions in the same execution; control ownership and update timing carefully. |

For example, `flowScope.address` in `address` is not automatically `flowScope.address` in `checkout`. To pass the address back to the parent, explicitly declare an `output` on the end state and read it in the parent's transition. If data genuinely must be shared across multiple flow sessions, consider `conversationScope`, but use it sparingly to avoid hidden coupling between flows.

A helpful design rule:

- Screen-only data goes in view scope.
- Data private to one business step or one flow session goes in flow scope.
- Data crossing flow boundaries moves via inputs/outputs.
- Only data genuinely shared across the entire conversation belongs in conversation scope.

Never dump entire business objects into conversation scope merely to avoid declaring outputs. That obscures which flow is mutating data, when the data is valid, and whether a canceled branch left unconfirmed edits behind.

## 5. Relationship With Requests, `FlowExecutor`, and Repository

In a Spring MVC application, a flow is usually launched or resumed via HTTP requests. Integration infrastructure routes requests to a flow handler; the flow executor is responsible for launching or resuming executions. When a user submits a form, the request carries the event to fire and execution identification. The flow executor restores the execution, handles the event on the active flow session, and persists the updated state through the execution repository per application config.

Distinguish three layers:

1. **HTTP request:** a single exchange between browser and server. A multi-step journey usually spans many requests.
2. **Flow execution:** a business process that can resume across requests. It holds the state of the active flow session and waiting parent sessions.
3. **HTTP session / execution repository:** the storage and lookup mechanism for executions. Repository configuration governs how executions are saved, restored, and expired.

A request arriving while the deepest subflow is active delivers its event to that session. When the subflow ends, the outcome event passes to the parent flow within the same flow execution; no new business execution is created merely because a subflow boundary was crossed.

In production tracing, record the flow ID, execution key or equivalent correlation ID, active state, received event, and subflow depth. Never log form contents, personally identifiable information, or sensitive payloads merely for debugging convenience. When an execution key is no longer valid due to session expiration, ended execution, or missing stored state, direct the user to an appropriate recovery flow, such as an expiration notice with instructions to start over.

## 6. Observing and Tracing the Lifecycle

You can observe the lifecycle at multiple points. Spring Web Flow provides a listener mechanism for flow executions; depending on version, listeners can observe events such as session start/end, state entry, transition execution, view rendering, pausing, resuming, and thrown exceptions. Verify available interfaces and callbacks in your exact version's Javadoc before implementing.

A useful trace record typically includes:

| Log field | Purpose |
| --- | --- |
| Execution key or correlation ID | Group requests belonging to the same journey |
| Flow ID and state ID | Know which flow and state are active |
| Subflow depth or flow path | Identify whether running in root, child, or grandchild flow |
| Event ID | Know which action triggered the transition |
| Transition / end state result | Identify which branch was selected |
| Processing duration and status | Detect slow steps or repeated failures |

For example, a log sequence might read:

```text
execution=E42 flow=checkout depth=0 state=collectAddress event=continue
execution=E42 flow=address depth=1 state=verifyPostalCode event=submit
execution=E42 flow=postal-validation depth=2 state=validate event=verified
execution=E42 flow=address depth=1 result=addressConfirmed
execution=E42 flow=checkout depth=0 result=payment
```

This is an illustrative log, not a mandatory framework format. What matters is keeping a consistent correlation ID across the execution, logging active flow and state, and clearly showing events and returned outcomes. When many users or browser tabs are active, never rely on flow ID alone since multiple executions can run the same flow definition.

## 7. Handling Cancellations, Errors, and Interruptions

Not every subflow termination branch is a technical error. Model business outcomes as explicit events so the parent flow can decide how to continue.

| Situation | How to track and handle |
| --- | --- |
| User confirms successfully | Subflow reaches a success end state and exports required data; parent receives the expected event and proceeds. |
| User actively cancels | Use a dedicated end state like `cancelled`; parent has a transition to return to an appropriate step or end per business rules. |
| Validation fails | Keep the user in the child flow at the appropriate view, display errors, and allow fixes; do not end the subflow if business rules allow retrying. |
| Service failure inside child flow | Catch/log the exception at an appropriate boundary, show an actionable error or route to a recovery branch; never turn a technical failure into a success outcome. |
| Flow execution expires | Check execution key and repository; guide user to restart or recover per application policy. |
| Returned event unhandled by parent flow | Cross-check end-state IDs against transitions on the `subflow-state`; add explicit outcome branches. |
| User re-sends request or opens multiple tabs | Check behavior with repository execution keys and snapshots; ensure business operations do not execute twice unintentionally. |

When a child flow throws an exception, determine whether it is handled at the state/action level, flow exception handler, or application request error handler. Handling scope depends on where the exception arises and flow configuration. Never assume an exception automatically becomes an end-state event. Verify actual behavior in your running version and write tests for error paths.

For side-effecting actions such as creating orders, reserving slots, or deducting inventory, browser refreshes or re-sent events can cause duplicate execution. Pair business-layer idempotency rules with execution-lifecycle testing; flow states do not replace transactional service safeguards.

## 8. Testing Flows With Multiple Subflow Levels

Tests must verify both state transition order and data crossing each boundary. Use the Spring Web Flow test support matching your project version to launch flows, fire events, and assert current state or final outcomes.

A minimal test matrix:

| Test case | Action | What to verify |
| --- | --- | --- |
| Full success | Root calls child, child calls grandchild; both succeed | Stack unwinds in order; root receives final output and reaches expected state. |
| Cancel in deepest subflow | User cancels postal verification | Immediate parent receives cancel event and follows defined branch; root does not mistakenly receive success output. |
| Validation failure | Enter invalid data in child flow | User stays on the right `view-state`; needed data is kept; subflow does not exit unexpectedly. |
| Missing or misnamed output | Alter output or event name in test fixture | Test catches parent failing to receive data or lacking a matching transition. |
| Service failure | Service called from deepest flow throws exception | Exception is observed and handled at the right layer; does not return a success business outcome. |
| Independent scopes | Put same-named variable in parent and child flow | Flow scopes of the two sessions remain independent; only passed or explicitly shared data is shared. |
| Conversation scope | Child writes data meant to be shared within the same execution | Parent reads data as designed; data is gone once the root flow finishes. |
| Expired execution | Resume with an invalid execution key | Application returns a clear response and sensible restart guidance. |

Beyond unit tests for actions and validators, add Spring MVC integration tests to confirm request mappings, flow execution keys, sessions, and repositories cooperate properly. Testing by calling an action method directly does not prove the full nested subflow lifecycle works.

## 9. Debugging Procedure When a Flow Fails to Return to the Parent

When a user completes a step yet the application does not return to the parent flow's screen, trace in this order:

1. Identify the execution key and active flow session on the latest request.
2. Check whether the current state is the expected `subflow-state`.
3. Verify the submitted event matches a transition ID inside the child flow.
4. Check whether that transition actually leads to an end state rather than another internal child state.
5. If an end state was reached, verify its ID matches an `on` value in the parent flow.
6. Verify outputs declared on the end state and the expressions reading them in the parent's transition.
7. Check for exceptions, expired execution keys, or execution save/restore failures.
8. Re-run a minimal test covering the exact branch found and add a regression test.

This trace separates navigation bugs, data-mapping bugs, and execution-storage bugs. For example, if the child flow finished yet the parent did not advance, inspect the returned event and parent transitions before changing Spring MVC configuration.

## 10. Design and Operations Checklist

- [ ] Each flow has a clear responsibility; subflows have understandable entry/exit boundaries.
- [ ] Parent flows declare inputs for each subflow and child flows declare matching inputs.
- [ ] Child flow end states represent clear business outcomes, including cancel branches where needed.
- [ ] End state IDs match the events handled by the parent flow's transitions.
- [ ] Outputs are declared explicitly and read by the parent via event attributes.
- [ ] Parent and child flow scopes are treated as independent; conversation scope is used only when execution-wide sharing is required.
- [ ] Logging or listeners trace execution, flow ID, state, event, and subflow depth.
- [ ] Exceptions, validation failures, cancellations, and expired executions have defined behaviors.
- [ ] Tests cover happy paths, cancel branches, deepest-subflow errors, and output payloads.
- [ ] Side-effecting business operations are protected against repeated requests or duplicate submits.

## 11. Practice Exercise

Design a three-level ordering flow:

- Root flow `checkout` gathers order info and calls subflow `address`.
- Subflow `address` captures the address and calls `postal-validation`.
- Subflow `postal-validation` validates the postal code and returns the normalized result.

Complete the tasks:

1. Draw the flow session stack at four moments: right after root launches, while inside `address`, while inside `postal-validation`, and after both subflows return.
2. Declare inputs/outputs at each boundary. Ensure the root flow receives the final address via `address` outputs, while `address` receives the normalized postal code from `postal-validation`.
3. Add a cancel event and an invalid-data event. Identify which flow receives each event and what the next state is.
4. Choose scopes for customer, address draft, postal code, and data shared throughout the entire execution. Explain each value's lifetime.
5. Write tests for the happy path, canceling during verification, validation failure, and service failure.
6. Propose log fields sufficient to identify which flow session was active when a user reports that clicking confirm did not return them to the previous screen.

**Completion criteria:** learners can explain the LIFO relationship across flow sessions; accurately describe events and outputs crossing each boundary; distinguish flow scope from conversation scope and HTTP session; and provide test cases proving the parent flow resumes properly after nested subflows end.

## Conclusion

Tracking nested subflows means tracking a single flow execution with multiple flow sessions stacked by call hierarchy. Parent flows wait at subflow states, child flows receive inputs and execute in private scopes, end states return events and outputs to callers, and control unwinds in reverse call order. With explicit mappings, deliberate scope selection, execution-correlated logging, and tests covering both happy and error paths, teams can stay in control of multi-step Spring Web Flow journeys even across deeply nested levels.
