# Nested Subflows and State Observability

A business process is often composed of several smaller journeys. For example, an application intake flow might call an identity verification subflow, and that verification subflow might in turn call a document review subflow. When each part has its own states, events, and outcomes, the parent flow can still orchestrate the entire journey without knowing every internal step.

Within the **Subflows and Reuse** chapter, this lesson covers how to organize nested subflows and observe state as execution moves across multiple levels. This is an important technique in **SPRING_WEB_FLOW**, where multi-step journeys are modeled with states, events, transitions, and subflows, while requiring thorough testing and recovery when a nested branch fails.

## Learning Outcomes

After this lesson, you will be able to:

- Explain how a parent flow calls a subflow and how a subflow calls another subflow.
- Pass input data, receive output results, and handle outcomes at each level.
- Distinguish a flow session, a flow execution, and a conversation in a subflow tree.
- Track the current state, transitions, subflow entry/exit timestamps, and completion outcomes.
- Use a flow execution listener to emit structured traces.
- Diagnose routing errors, data mapping mistakes, and exceptions originating in nested levels.
- Test success, rejection, cancellation, and error paths across levels.

## 1. The Subflow Tree Model

Suppose an application intake system has three parts:

1. **booking** is the parent flow, managing the overall intake journey.
2. **identity-check** is a subflow verifying identity and orchestrating document inspection.
3. **document-review** is a nested subflow specialized in inspecting a single document.

The call tree looks like this:

~~~mermaid
flowchart TD
    A[booking - Parent flow] --> B[identity-check - Subflow]
    B --> C[document-review - Nested subflow]
    C --> D[approved]
    C --> E[rejected]
    D --> F[identity-check resumes]
    E --> F
    F --> G[booking resumes]
~~~

Each flow definition has its own states and transitions. When the parent flow enters a **subflow-state**, Spring Web Flow starts a flow session for the subflow. The parent flow pauses at the subflow-state until the subflow finishes. If that subflow invokes another subflow, another nested session opens. When a child flow terminates, its outcome and outputs return to the calling state; the parent flow resumes via the transition matching the child flow's outcome.

Nested subflows still belong to the same flow execution and conversation started by the root flow. They do not create a new HTTP session or require the browser to launch a separate root flow. This allows data in conversation scope to be shared by design while keeping each flow session's flow scope independent.

## 2. Parent Flow Calling the Verification Subflow

Suppose the registry has registered three flow IDs—**booking**, **identity-check**, and **document-review**—with their respective definitions. The parent flow can invoke **identity-check** with this state:

~~~xml
<subflow-state id="verifyIdentity" subflow="identity-check">
    <input name="applicantId"
           value="flowScope.application.applicantId"/>
    <input name="documentId"
           value="flowScope.application.documentId"/>

    <output name="identityStatus"
            value="flowScope.application.identityStatus"/>

    <transition on="verified" to="review"/>
    <transition on="rejected" to="correction"/>
</subflow-state>
~~~

Each mapping has a clear role:

- **input** passes data from the parent flow into the child flow when the subflow starts.
- **output** receives values emitted by the child flow and writes them into the target location in the parent flow.
- **transition** selects the next state in the parent flow according to the outcome returned by the subflow.

In this example, the parent flow passes the applicant ID and document ID. The child flow returns outcome **verified** or **rejected**, along with the **identityStatus** value. The parent flow can proceed to the review screen or ask the user for corrections.

Pass required values explicitly. A subflow should not depend on internal variable names or unpublished object structures of the parent flow. Input/output mappings define a clear boundary between two flows and make subflows easier to test independently.

## 3. Verification Subflow Calling the Document Review Subflow

The **identity-check** definition receives inputs from the parent flow, then calls **document-review** to handle a specialized part:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="applicantId"/>
    <input name="documentId"/>

    <subflow-state id="inspectDocument"
                   subflow="document-review">
        <input name="documentId" value="documentId"/>
        <output name="documentStatus"
                value="flowScope.documentStatus"/>

        <transition on="approved" to="verified"/>
        <transition on="rejected" to="rejected"/>
    </subflow-state>

    <end-state id="verified">
        <output name="identityStatus" value="'VERIFIED'"/>
    </end-state>

    <end-state id="rejected">
        <output name="identityStatus" value="'REJECTED'"/>
    </end-state>
</flow>
~~~

Here, **identity-check** does not process document contents itself. It calls the specialized subflow, receives **documentStatus**, and decides its own outcome. The parent flow only needs to know the overall verification outcome, not the internal steps of inspecting a document.

The **document-review** definition can be as simple as:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="documentId"/>

    <view-state id="inspect" view="documents/inspect">
        <transition on="approve" to="approved"/>
        <transition on="reject" to="rejected"/>
    </view-state>

    <end-state id="approved">
        <output name="documentStatus" value="'APPROVED'"/>
    </end-state>

    <end-state id="rejected">
        <output name="documentStatus" value="'REJECTED'"/>
    </end-state>
</flow>
~~~

Outcomes **approved** and **rejected** are end-state IDs in the child flow. When an end-state is reached, the child flow finishes and the outcome becomes the event received by the calling `subflow-state`. Output **documentStatus** is mapped into **flowScope.documentStatus** of the **identity-check** flow.

The parent flow receives a higher-level business result: **verified** or **rejected**. Layering outcomes this way prevents the parent flow from having to understand fine-grained events such as **approve** or **reject** on the document inspection screen.

## 4. Data and State Across Multiple Levels

Each flow session has its own **flowScope**. Therefore, **flowScope.documentStatus** inside **identity-check** belongs to that flow; it does not automatically become a variable of the same name in the parent flow. To pass results outward, declare outputs on the end-state and map outputs in the calling level's `subflow-state`.

| Scope | Who Uses It | Example |
|---|---|---|
| **flowScope** of booking | Parent flow | Overall application, current business state, final verification result. |
| **flowScope** of identity-check | Verification subflow | Step-by-step check results, intermediate verification data. |
| **flowScope** of document-review | Document subflow | Approve/reject choice and metadata specific to the inspection. |
| **conversationScope** | Root flow and subflows in the same conversation | Business correlation ID or context shared across levels. |
| **viewScope** | Active view-state | Selected tab, filters, and temporary display data. |

When data only needs to move in one direction, input/output mapping is usually the clearest option. When multiple levels truly need access to the same context throughout the conversation, consider **conversationScope**. Do not use conversation scope as a dumping ground for every variable of every subflow, as that blurs responsibility boundaries and makes testing harder.

Likewise, do not store unbounded trace history inside flow scope. Flow scope serves business state scoped to a flow's lifecycle; logs and observability history belong in external logging, tracing, or metrics systems.

## 5. Observing State in a Subflow Tree

When a flow has only one level, reading the current state in logs is usually straightforward. With nested subflows, logging only a state name such as **inspect** is insufficient, because multiple flows might declare that same state ID.

Every trace record should identify at least:

- Root flow and currently active flow.
- Current state.
- Call depth or nesting path.
- Transition/event just executed.
- Outcome when a subflow terminates.
- Correlation ID linking requests belonging to the same journey.
- Timestamp and step duration if measuring performance.

An execution path can be represented as:

~~~text
booking
  └── verifyIdentity [identity-check]
        └── inspectDocument [document-review]
              └── approved
        └── verified
  └── review
  └── completed
~~~

When logging, distinguish **flow execution** from the **flow sessions** on the stack. The execution is the overall run unit; sessions identify which flow definition is active at each level. When a subflow starts, a child session opens; when it ends, that session closes and the parent session resumes.

### Using FlowExecutionListener

Spring Web Flow provides **FlowExecutionListener** to observe the lifecycle of a flow execution. A listener can receive callbacks when sessions start/end, states are entered/exited, transitions execute, requests are processed, executions pause/resume, or exceptions are thrown.

You can build a listener to emit structured events instead of hard-to-parse log strings. Pseudocode illustrating the observation points:

~~~text
onSessionStarted:
    record(flowId, sessionStarted, parentFlowPath)

onStateEntered:
    record(activeFlowId, stateId, entered)

onTransitionExecuted:
    record(activeFlowId, sourceState, eventId, targetState)

onSessionEnded:
    record(activeFlowId, outcome, outputsSummary)

onExceptionThrown:
    record(activeFlowId, currentState, exceptionType, failure)
~~~

Register the listener with **FlowExecutor** in the application's Web Flow configuration. In Java configuration, add the listener to the flow executor builder/config; in XML configuration, declare the listener in the corresponding executor config. Exact callback names and registration syntax must match the Spring Web Flow version in use.

Do not use a listener to alter business flow control or mutate scopes arbitrarily. A listener's responsibility is observing, timing, and recording events. Decisions such as rejecting an application, requesting additional documents, or transitioning states belong in flow definitions and business actions.

### Example Trace Record

A structured record might look like:

~~~json
{
  "correlationId": "req-8f31",
  "rootFlowId": "booking",
  "activeFlowId": "document-review",
  "flowPath": [
    "booking",
    "identity-check",
    "document-review"
  ],
  "stateId": "inspect",
  "eventId": "approve",
  "targetState": "approved",
  "eventType": "transition-executed",
  "durationMs": 42
}
~~~

These values are illustrative. In a real system, the correlation ID should be generated or accepted at the request layer and propagated across requests of the same flow execution. If linking to an execution key is needed, log it safely per application security policy; never write full URLs containing tokens or sensitive input data into public logs.

## 6. Tracking Outcomes and Measuring Performance

Beyond per-transition traces, measure metrics at the subflow level:

| Metric | Meaning |
|---|---|
| Subflow invocation count | Shows which subflows are used frequently. |
| Completion count by outcome | Distinguishes approvals, rejections, and cancellations. |
| Exception rate | Surfaces subflows that fail frequently. |
| Subflow duration | Identifies which level slows down the journey. |
| Retry or loop-back count | Detects stuck user journeys or data quality issues. |

Metrics should use bounded-cardinality labels such as flow ID, subflow ID, outcome, and error category. Do not use applicant ID, document ID, email, or execution key as metric labels because cardinality can grow unboundedly and may expose sensitive data. Specific identifiers belong in access-controlled logs.

When measuring duration, start the timer when the subflow session opens and stop it when that session closes. If a subflow calls another subflow, decide clearly whether the parent subflow's metric includes time spent waiting for the child subflow. You can measure both total time for the outer subflow and isolated time per inner subflow to pinpoint bottlenecks accurately.

## 7. Handling Errors in Nested Subflows

Errors can occur at any level: the parent flow passes missing inputs, the registry cannot find a child flow, an action inside a subflow throws an exception, or a view-state receives an unexpected event.

| Symptom | Cause to Check |
|---|---|
| Subflow not found | Flow ID in **subflow** attribute does not match any ID registered in `FlowDefinitionRegistry`. |
| Child flow missing data | Wrong input name or mapping expression; input not declared in child flow. |
| Parent flow receives no result | End-state did not emit output or output mapping in `subflow-state` has wrong name. |
| Parent transition does not run | End-state outcome ID does not match the event declared in `subflow-state` transition. |
| State logs are ambiguous | Logged only state ID without active flow ID or flow path. |
| Flow stalls at child level | Action failed, unhandled exception occurred, or subflow has not reached an end-state. |
| Parent-level data mutated unexpectedly | Shared mutable object in conversation scope without controlled write ownership. |

Do not catch every exception and return a fake success outcome. If an error is recoverable, transition to an error-handling state or prompt for retry with a clear message. If an error is unrecoverable, record the exception, release temporary resources, and terminate the flow per designed policy.

For operations with side effects such as payments or record creation, ensure actions are idempotent. A request may be re-sent on flaky networks or when a user retries after an error. Flow traces help spot duplicates, but idempotency must be guaranteed at the business and persistence layers.

## 8. Testing Nested Flows and Traces

Tests must verify both business outcomes and session/state ordering. Do not assert only that the parent flow reached an end-state, since a subflow could have returned the wrong result while the parent still moved on.

| Scenario | What to Verify |
|---|---|
| Document approved | `document-review` ends with **approved**, `identity-check` receives it and returns **verified**, `booking` goes to `review`. |
| Document rejected | `document-review` returns **rejected**, `identity-check` returns **rejected**, `booking` goes to `correction`. |
| Subflow cancelled | Cancellation outcome handled explicitly at calling level; temporary data cleaned up per policy. |
| Missing input mapping | Child flow does not run with bad data; failure caught at calling boundary. |
| Missing output mapping | Test detects parent flow did not receive the expected value. |
| Exception in nested subflow | Listener records failing flow and state; parent flow applies error policy. |
| Multiple concurrent executions | Traces and data of each flow never mix. |
| Root flow terminates | Child sessions have ended; temporary resources and data are released. |

In integration tests, drive a parent flow end-to-end while preserving the same session/cookies and execution URL across requests. Collect traces from the listener and assert the order of session opens/closes, states entered/exited, and outcomes of each subflow. Include assertions for approval, rejection, cancellation, and exception branches.

You can test the listener in isolation by providing an implementation that records events into an in-memory collector. Once the test finishes, compare the expected event sequence against the actual trace. This catches mapping bugs and state ordering errors that assertions checking only the final view would miss.

## 9. Principles for Long-Term Organization and Observability

Split flows along reusable business boundaries. The parent flow orchestrates the overall journey and decides next steps based on outcomes; subflows handle a specific responsibility and publish clear inputs/outputs. When nesting subflows, keep each level's goal and outcomes easy to understand.

Track state with `FlowExecutionListener` and structured logs. Always log the active flow ID alongside the state ID to avoid confusion when state names overlap across levels. Use correlation IDs to link requests, measure duration at each level, and record outcomes/exceptions. Avoid storing long-lived traces in flow scope or writing personal data into logs.

With well-designed boundaries, a parent flow can invoke multiple nested subflows while still keeping every level's path, outcomes, and errors observable. This makes multi-step web journeys easier to test, easier to operate, and extensible by reusing sub-processes without making the main flow unreadable.
