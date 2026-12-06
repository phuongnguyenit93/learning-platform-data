# `FlowExecutionException` and the Flow/State Context Causing the Error

> **Chapter:** Exceptions and Recovery  
> **Goal:** Understand the role of `FlowExecutionException` in Spring Web Flow; read the flow and state context tied to an incident; trace root causes through the cause chain; design appropriate logging, exception handling, and recovery paths without confusing technical errors with business outcomes.

## 1. Why Do We Need to Know Which Flow and State an Error Occurred In?

An appointment booking journey has these steps:

~~~text
chooseSlot → contact → review → reserve → completed
~~~

A user reports that upon clicking **Confirm**, the screen only shows a generic error. The logs contain a `NullPointerException`, yet the operations team does not yet know:

- Did the error occur in the appointment flow or in a contact-verification subflow?
- Was the execution at `review`, `reserve`, or another state?
- Did the error appear during form binding, expression evaluation, action execution, or view rendering?
- Is `NullPointerException` the root cause or just an outer wrapper?
- Did any transaction commit before the error response appeared?

In a typical MVC application, a stack trace might show only the controller/service. With Spring Web Flow, a request also continues a **flow execution** stored or restored across multiple HTTP requests. Therefore, diagnostics need the state machine's context as well.

`FlowExecutionException` is Spring Web Flow's exception type used to represent errors arising during flow execution and carries identifying information about the associated flow/state. It helps developers know **which execution and which control location** were involved in the error.

This matters because the same service can be invoked from multiple flows and multiple states. Knowing the flow/state narrows down the search faster, though you still need to inspect the **cause chain** to find the actual bug.

## 2. What Is `FlowExecutionException`?

In the Spring Web Flow API, the commonly used exception class is:

~~~java
org.springframework.webflow.execution.FlowExecutionException
~~~

This is an exception at the flow execution layer. It can carry information such as:

| Information | Meaning |
| --- | --- |
| `flowId` | ID of the associated flow definition |
| `stateId` | State ID at the context where the error was recorded |
| `message` | Description of the exception at the flow layer |
| `cause` | Lower-level exception that caused or led to the error |

Commonly used API accessors are `getFlowId()` and `getStateId()`. Verify exact signatures against the Spring Web Flow version in use when writing code.

**`FlowExecutionException` is not necessarily the root cause.** It is often a wrapper providing Web Flow context around an underlying failure. For example:

~~~text
FlowExecutionException
  flowId = appointment
  stateId = reserve
  cause:
    ExpressionEvaluationException
      cause:
        DataAccessException
          cause:
            SQLTransientConnectionException
~~~

In this example, flow/state tells you where the error was detected; the cause chain reveals the ultimate failure relates to database connectivity.

### 2.1. `flowId` and `stateId` Narrow the Scope, Not the Whole Cause

If `flowId=appointment` and `stateId=reserve`, you can start checking:

- The action invoked at state `reserve`.
- The expression invoking the corresponding bean and method.
- Dependencies injected into the action/service.
- The transaction or query running in the reservation step.
- Transitions receiving outcomes from the action.

Do not immediately conclude that the XML for state `reserve` is wrong. The cause could be database configuration, input data, access permissions, or a bug inside the service.

### 2.2. `stateId` Can Be Absent in Some Situations

An error can arise while initializing a flow, before an active state is established, or during an execution-restoration failure. Consequently, diagnostic code must handle missing or unknown state metadata if the API returns null/empty values.

Do not guess the state from the URL, view name, or the last event submitted by the browser. Record only the context actually supplied by the framework.

## 3. Distinguish Flow-Layer Exceptions from Root Exceptions

A request can pass through many layers:

~~~mermaid
flowchart TD
    A["HTTP request + execution key"] --> B["FlowExecutor"]
    B --> C["FlowExecution: current state"]
    C --> D["Expression / action / binding / transition"]
    D --> E["Spring bean"]
    E --> F["Domain service"]
    F --> G[("Database / remote service")]
    G -->|"Exception"| H["Cause chain"]
    H --> I["FlowExecutionException<br/>flowId + stateId + cause"]
    I --> J["Exception handling / logging"]
    J --> K["Safe HTTP response"]
~~~

Layers have different responsibilities:

- **Domain/service exception:** describes an error at the business or infrastructure layer.
- **Expression/binding exception:** indicates an error when Web Flow evaluates an expression or binds data.
- **FlowExecutionException:** adds flow/state context to an error inside execution.
- **HTTP exception handling:** decides the appropriate response for the browser/API.

Do not erase information across these layers by catching every exception and throwing a `RuntimeException("Flow failed")` without a cause.

### 3.1. Example Cause Chain When Calling a Spring Bean

Flow with an action:

~~~xml
<action-state id="reserve">
    <evaluate expression="appointmentAction.reserve(requestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="slotUnavailable" to="chooseSlot"/>
</action-state>
~~~

Inside `reserve`, the service calls a repository. If the database disconnects, the error may be wrapped through a transaction proxy, repository, expression evaluator, and execution boundary.

When reading logs, inspect all of:

1. `flowId` and `stateId` of `FlowExecutionException`.
2. Exception type of the immediate wrapper.
3. Nested causes inside.
4. The first stack frame belonging to application code.
5. How far transactions/side effects progressed before the error was detected.

A `DataAccessException` may wrap a JDBC error; an `ExpressionEvaluationException` may wrap a method invocation error. **Seeing only the outermost exception does not tell you how to recover.**

## 4. Places in a Flow Where Errors Can Originate

Exceptions do not arise solely in `action-state`. A flow can fail at many stages:

| Location | Example | First Place to Check |
| --- | --- | --- |
| Flow initialization | Draft-creation bean throws error | `on-start`, bean factory, dependencies |
| State entry | `on-entry` action fails | Expression, scoped data, service |
| View rendering | Template or message resolution error | View resolver, model, resource bundle |
| Binding/conversion | String fails to convert to target type | Binder, converter, request parameters |
| Validation | Validator or validator dependency fails | Validator registration, rules, message context |
| Transition | Action on transition fails | Event, expression, source/target state |
| Action-state | Service throws exception | Outcome, transaction, repository |
| Decision-state | Condition expression fails | Policy bean, null values, return type |
| Subflow | Child flow fails to initialize or fails while running | Flow ID, input/output, child flow states |
| Resume execution | Execution key/snapshot cannot be restored | Repository, session, key, and storage config |
| Flow completion | Cleanup or completion action fails | `on-end`, resources, and side effects |

The `stateId` context helps locate the checkpoint, but you must distinguish the **active state** from the **last view seen by the user**. The user may still be looking at the review page in the browser while the next request already entered `action-state` `reserve` and failed there.

## 5. Reading `FlowExecutionException` in Logging

A useful logging approach logs flow/state and passes the full exception so the logging framework records the stack trace:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.webflow.execution.FlowExecutionException;

public final class FlowExceptionLogger {

    private static final Logger log =
            LoggerFactory.getLogger(FlowExceptionLogger.class);

    public void record(FlowExecutionException exception) {
        log.error(
                "Web Flow execution failed: flowId={}, stateId={}",
                exception.getFlowId(),
                exception.getStateId(),
                exception);
    }
}
~~~

This is an illustrative example of a logging component called from an appropriate exception-handling boundary. It **does not mean** you should catch exceptions manually in every action or controller. Handler integration must follow the Web Flow/MVC APIs and configuration of your application version.

### 5.1. Preserve the Cause Chain When Wrapping Exceptions

If an application layer needs to add context yet must wrap an error:

~~~java
try {
    repository.reserve(slotId);
} catch (DataAccessException ex) {
    throw new ReservationPersistenceException(
            "Unable to persist reservation", ex);
}
~~~

Passing `ex` to the constructor preserves the underlying cause. However, wrap only when justified at an abstraction boundary; do not repeatedly wrap across multiple layers with redundant info.

**Do not do this:**

~~~java
catch (Exception ex) {
    throw new RuntimeException("Something went wrong");
}
~~~

Because that code destroys the cause chain and error classification. If you must translate exception types, preserve the cause and provide clear semantics.

### 5.2. Do Not Log and Swallow Exceptions

~~~java
try {
    appointmentService.reserve(draft);
} catch (Exception ex) {
    log.error("Reserve failed", ex);
    return null; // Wrong: execution receives no valid outcome.
}
~~~

Returning null can make downstream failures even harder to understand. An action should:

- Return an outcome/event if the service determined a business result.
- Throw a specialized exception if the caller needs to handle a classified failure.
- Let unexpected exceptions reach the appropriate exception handler.

Never disguise a technical failure as a success result or an unrelated business event.

## 6. `FlowExecutionException` and Cause Chains in Practice

Consider four scenarios:

### 6.1. Expression Error from Missing Bean

Flow XML:

~~~xml
<action-state id="reserve">
    <evaluate expression="appointmentAction.reserve(requestContext)"/>
    <transition on="booked" to="completed"/>
</action-state>
~~~

If bean `appointmentAction` is not registered or not visible in the context Web Flow uses, the expression can fail when the state executes.

**How to diagnose:**

1. Read `flowId` and `stateId`.
2. Check bean name and `ApplicationContext`.
3. Inspect the expression resolution exception in the cause chain.
4. Check actual wiring/flow executor configuration.

This is a configuration/deployment error, not a user error to retry.

### 6.2. Null Error in the Model

Example expression:

~~~xml
<evaluate expression="appointmentPolicy.canReview(flowScope.draft.contact.email)"/>
~~~

If `draft` or `contact` is null, the expression can fail while accessing the property.

**How to fix:**

- Initialize the model at the appropriate point.
- Verify binding and validation before reading deep properties.
- Use a policy method that explicitly handles missing data if that is a valid condition.
- Do not merely add try/catch turning every null into false without understanding why.

### 6.3. Database Error Inside an `action-state`

If `appointmentService.reserveOnce(...)` hits a database connection error, `FlowExecutionException` can provide `flowId=appointment` and `stateId=reserve`, while the cause chain reveals a data-access failure.

Before showing a **Try Again** button, determine:

- Did the error occur before sending the write command or after?
- Did the transaction commit?
- Could the result have been saved while the response was lost?
- Is there a request ID/idempotency key for lookup?

A timeout does not prove the write failed. You should not automatically retry a write command whose outcome is unknown.

### 6.4. Error Inside a Subflow

Parent flow:

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="flowScope.draft.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="contact"/>
</subflow-state>
~~~

If the child flow `verifyContact` fails, the associated flow/state context may belong to the **child flow** rather than the parent flow's last view state. Use the actual IDs from the exception and trace; do not replace them with the parent flow name when logging.

If a friendly message is needed in the parent flow, handle outcomes/exceptions intentionally across the subflow boundary. Never assume an internal child-flow error automatically turns into a `cancelled` event.

## 7. Classify Errors Before Choosing Recovery

Not every `FlowExecutionException` should render the same error page. Classify by root cause and certainty of business state.

| Group | Example | Appropriate Response |
| --- | --- | --- |
| Binding/validation | Invalid email, invalid quantity | Stay on `view-state` and show field error |
| Expected business outcome | Slot already booked | Action returns `slotUnavailable` event |
| Authentication/authorization | Session expired, missing permission | Login/access-denied flow via Spring Security |
| Configuration/programming bug | Missing bean, `NullPointerException` | General error handling, logs/traces |
| Infrastructure failure before side effects | Failed to load available slots | Allow bounded retries |
| Indeterminate write outcome | Timeout after sending reservation write | Query status; do not blindly retry |
| Unrecoverable execution | Invalid snapshot/key | Guide user to restart or contact support |

**`FlowExecutionException` is an execution context, not a business taxonomy.** Do not use this class name to treat every failure as the same kind of server error.

### 7.1. Expected Failures Should Be Modeled as Outcomes

If a full slot is a normal workflow scenario, the service can return a typed result:

~~~java
public enum ReservationStatus {
    BOOKED,
    SLOT_UNAVAILABLE,
    OUTCOME_UNKNOWN
}
~~~

The action converts outcomes into events:

~~~java
switch (result.getStatus()) {
    case BOOKED:
        return new Event(this, "booked");
    case SLOT_UNAVAILABLE:
        return new Event(this, "slotUnavailable");
    case OUTCOME_UNKNOWN:
        return new Event(this, "statusUnknown");
    default:
        throw new IllegalStateException("Unknown status");
}
~~~

These types are application-defined examples. **There is no need to throw exceptions for every business rejection branch**; meaningful events keep flow definitions readable and testable.

## 8. Exception Handling: Handle at the Right Boundary

Multiple places can handle errors, yet the same error should not be handled repeatedly across layers.

| Location | Responsibility |
| --- | --- |
| Converter/binder | Report type-conversion errors and attach to fields |
| Validator | Check form data constraints |
| Domain service | Return business outcomes and protect invariants |
| Action | Map classified outcomes/exceptions to appropriate events |
| Flow exception handling | Handle exceptions unresolvable by normal transitions per Web Flow config |
| Spring MVC/Security exception handling | Produce HTTP responses, login/access denied, or safe error pages |
| Logging/observability | Record context, cause, and correlation for investigation |

### 8.1. Do Not Treat `on="error"` Transitions as Generic Exception Handlers

Example:

~~~xml
<action-state id="reserve">
    <evaluate expression="appointmentAction.reserve(requestContext)"/>
    <transition on="booked" to="completed"/>
    <transition on="error" to="problem"/>
</action-state>
~~~

An `on="error"` transition only handles **an event with ID `error` returned by the action** per the flow contract. It does not automatically catch all Java exceptions or all `FlowExecutionException`s.

To handle execution exceptions, use the exception-handling mechanism supported by your Web Flow version or the corresponding web layer. Never assume an ordinary event transition automatically catches arbitrary throwables.

### 8.2. Handlers Should Not Re-Run Business Operations Themselves

Exception handlers should focus on:

- Classifying known errors.
- Recording logs/traces and correlation.
- Choosing a safe response or supported termination/recovery mechanism.
- Preserving enough info for the user to look up status or restart when appropriate.

Handlers must not re-invoke `reserveOnce()` merely because an error happened, issue booking IDs on their own, or turn permission errors into success.

**APIs for registering exception handlers vary by version/configuration.** Verify the integration hooks of `FlowExecutor`/`FlowExecution` and the MVC layer in your project rather than copying an XML snippet without confirming compatibility.

## 9. Log Context Without Leaking Data

A diagnostic log entry can contain:

~~~text
timestamp=2026-11-25T09:30:00Z
flowId=appointment
stateId=reserve
errorType=FlowExecutionException
causeType=DataAccessResourceFailureException
correlationId=7f...
outcome=unknown
~~~

This format is illustrative, not Spring Web Flow's default output.

Do log:

- Flow ID and state ID.
- Flow-layer exception type and relevant cause type.
- Server-generated correlation/trace ID.
- Prior event/state if available and verified.
- Business request ID masked or governed by policy.
- Transaction outcome if the service can determine it.

Do not log:

- Passwords, access tokens, refresh tokens, CSRF tokens.
- Entire HTTP sessions or `flowScope` dumps.
- Full form contents containing email, phone number, address, or payment details.
- Raw execution keys in long-retention logs unless needed.
- Stack traces inside messages returned to the browser.

### 9.1. Correlation IDs Link Log Layers Together

A flow can span multiple HTTP requests. Each request has its own trace, while a single booking request ID can relate to multiple steps. You can use:

- **Trace ID:** links spans of a single synchronous request/call chain.
- **Correlation ID:** links logs across a business journey or operation.
- **Request ID/idempotency key:** identifies a write intent to prevent duplicates.

These three values serve different purposes. Do not reuse a single Web Flow execution key for all three.

### 9.2. Avoid Excessive Cardinality in Metrics

Do not create metric labels per flow execution key, booking ID, or email. Those values produce high cardinality and may contain sensitive data. Use bounded labels such as `flowId`, `stateId`, `exceptionCategory`, and controlled `outcome`.

## 10. Return Safe Responses to Users

Users usually do not need to see exception classes, database names, or stack traces. They need to know:

- Did the action just taken succeed, fail, or remain undetermined?
- Can they continue, edit data, or must they log in again?
- Should they keep a request code for lookup?

| Situation | Suggested Content |
| --- | --- |
| Input error | "Please review the highlighted fields." |
| Slot unavailable | "This time slot is no longer available. Please select another slot." |
| Lookup service temporarily interrupted | "Unable to load data yet. Please try again later." |
| Write outcome undetermined | "We could not confirm the result yet. Please check your request status before resubmitting." |
| Session expired | "Your session has expired. Please sign in and start again." |
| Unexpected error | "An error occurred. Reference code: ..." |

The text above should live in resource bundles for i18n support. The reference code is a safely designed public correlation ID, not an execution key or stack trace.

### 10.1. Do Not Expose Internal Cause Details to the UI

Do not display:

~~~text
org.springframework.dao.DataAccessResourceFailureException:
Connection refused to jdbc:...
~~~

or class names, SQL, file paths, internal hosts, or stack frames. Those details belong in controlled logs/traces, not user-facing messages.

### 10.2. Do Not Claim Failure When the Outcome Is Unclear

If the database committed but the response was lost, a message saying "Booking failed" is wrong. Use an uncertain-status message and provide a lookup feature by request ID.

## 11. Post-Error Recovery: Return to a State or Start a New Flow?

The recovery decision depends on **whether the execution is still valid** and **whether side effects already occurred**.

~~~mermaid
flowchart TD
    A["FlowExecutionException"] --> B{"Cause classified?"}
    B -->|"No"| C["Log/trace, safe error response"]
    B -->|"Yes"| D{"Can execution continue safely?"}
    D -->|"No"| E["Terminate/restart per policy"]
    D -->|"Yes"| F{"Write side effect occurred?"}
    F -->|"No"| G["Allow bounded retry if transient"]
    F -->|"Yes, clear outcome"| H["Display confirmed outcome"]
    F -->|"Maybe committed, unclear"| I["Lookup by requestId / reconcile"]
    I --> J{"Outcome determined?"}
    J -->|"Succeeded"| H
    J -->|"Still unclear"| K["Keep pending status / support"]
    J -->|"Definitely not written"| G
~~~

### 11.1. When to Keep the Execution and Return to a `view-state`

Appropriate when:

- The error is validation/binding and the execution remains active.
- The service returns a known business outcome, e.g., `SLOT_UNAVAILABLE`.
- A read operation failed prior to any side effect and can safely be retried.
- The flow has a defined recovery state.

For instance, the action returns `slotUnavailable` and transitions back to `chooseSlot` with an appropriate message.

### 11.2. When to End or Start a New Execution

May be necessary when:

- The flow definition/version is no longer compatible with the stored execution.
- The execution key/snapshot cannot be restored.
- The session or authentication expired and policy requires starting fresh.
- The state is no longer valid or flow data is corrupted.

Do not automatically spin up a new execution and copy all old data over without checking permissions, integrity, and validity.

### 11.3. When to Reconcile Instead of Retrying

If an error occurs after sending a write command, the outcome can be uncertain. Do this:

1. Keep the operation's `request ID` stable.
2. Look up booking status by `request ID`.
3. If already committed, return the existing booking result.
4. If definitely not written, allow controlled retry.
5. If undetermined, keep a pending status or escalate to support.

Do not generate a new `request ID` simply because a `FlowExecutionException` occurred.

## 12. `FlowExecutionException` and Browser Back / Old Snapshots

Spring Web Flow can save/restore executions across multiple requests. A browser may keep old pages in history or resubmit a form from an older snapshot.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as FlowExecutor
    participant S as BookingService
    participant DB as Database
    U->>B: Confirm booking
    B->>F: POST confirm + execution key
    F->>S: reserveOnce(requestId=R123)
    S->>DB: INSERT booking
    DB-->>S: Commit
    Note over S,F: Response lost
    S--xF: Timeout / unclear outcome at caller
    F-->>B: Error response
    U->>B: Back then resubmit
    B->>F: POST old snapshot/key
    F->>S: Lookup or submitOnce(R123)
    S->>DB: Check requestId
    DB-->>S: Existing booking if present
    S-->>F: Confirmed result
~~~

An old snapshot does not roll back the database. Therefore:

- The execution key identifies how to continue the flow in Web Flow's mechanism.
- The request ID identifies the business operation.
- Transactions and unique constraints protect durable data.
- The flow must handle expired executions or invalid snapshots.

A `FlowExecutionException` during resume can reflect a repository, execution key, or flow-state error; it does not automatically mean the business service failed.

## 13. Subflows and Exception Context

Suppose the `appointment` flow calls the `verifyContact` subflow. If an error happens in state `sendCode` of the child flow, logs may reflect the **child flow and child state**. This helps locate the exact XML, action, and dependency at fault.

~~~mermaid
flowchart TD
    A["appointment: review"] --> B["appointment: verifyContact"]
    B --> C["verifyContact: sendCode"]
    C --> D["verifyContact: enterCode"]
    D -->|"verified"| E["appointment: reserve"]
    C -->|"exception"| F["FlowExecutionException context"]
    F --> G["flowId=verifyContact<br/>stateId=sendCode"]
~~~

The IDs in the diagram are illustrative examples. When diagnosing:

- Record the actual flow/state from the exception.
- Check input mappings from parent flow to child flow.
- Check dependencies and expressions in the child state.
- Read the cause chain to distinguish service failures, data errors, and config bugs.
- Decide whether the parent flow should receive an outcome, display an error, or let an exception handler take over.

Never assume a child-flow error automatically becomes a `cancelled` outcome. If the parent flow should handle an expected failure, design explicit subflow outcomes.

## 14. Errors You Should Not Catch and Turn into Business Events

A poorly written action might look like:

~~~java
public Event reserve(RequestContext context) {
    try {
        service.reserveOnce(getDraft(context));
        return new Event(this, "booked");
    } catch (Exception ex) {
        return new Event(this, "slotUnavailable");
    }
}
~~~

This is an anti-pattern because:

- Database timeouts are interpreted as slot full.
- Access denied is interpreted as slot full.
- Programming bugs are interpreted as business outcomes.
- A timeout after commit can lead the user to retry and create duplicates.

Instead, the service returns a typed outcome for expected results and throws specialized exceptions for classified technical errors. The action catches only the exceptions it knows how to handle properly.

### 14.1. Never Catch `Throwable`

`Throwable` includes severe JVM errors such as `OutOfMemoryError`. You should not catch it inside an action to try rendering an error page as if the app were still healthy.

Catch only specific exceptions with a recovery policy. Unexpected errors should follow the handling mechanism at the appropriate layer.

## 15. Security When Recording Exceptions

`FlowExecutionException` and its causes can contain request info, input data, or infrastructure config. Full stack traces help operations, but must be protected:

- Only authorized operations staff may view detailed logs/traces.
- Do not log passwords, tokens, CSRF tokens, cookies, or full sessions.
- Avoid logging raw form values, emails, phone numbers, or payment data.
- Never return `exception.getMessage()` directly to the browser.
- Mask business IDs or log only correlation IDs per policy.
- Establish appropriate log retention and access controls.

If a user needs a reference code, generate a server-side random ID linked to logs; never expose stack traces or execution keys as public codes.

## 16. Testing `FlowExecutionException` and State Context

A good test suite verifies more than "an error occurred." It must verify **flow/state context, cause chain, user response, and side effects**.

| Scenario | Expected Context | What to Verify |
| --- | --- | --- |
| Expression bean not found | Flow/state containing expression | Cause reflects bean resolution failure |
| Null in policy expression | State evaluating policy | Cause shows property/null failure |
| Database error during `reserve` | State `reserve` | Cause chain includes persistence error |
| Error inside subflow | Subflow's flow/state | Not mislogged as parent flow's final state |
| Invalid execution key | Resume context | Safe response, write action not called |
| Validation failure | Form `view-state` | Stays in state, field error shown; not turned into system error |
| Slot unavailable | Action-state `reserve` | `slotUnavailable` event, no system exception needed |
| Timeout after commit | State `reserve`, unclear write outcome | Reconciles by request ID, no duplicate booking |
| Unexpected programming bug | Flow/state recorded by framework | Handler logs, user receives safe error page |

### 16.1. Unit Test for Logging/Diagnostics

Pseudocode:

~~~text
exception = FlowExecutionException(
    flowId="appointment",
    stateId="reserve",
    cause=DataAccessException(...)
)

logger.record(exception)

assert log contains flowId="appointment"
assert log contains stateId="reserve"
assert log preserves cause type
assert log does not contain raw email or session token
~~~

This is **pseudocode**, not a verbatim Java constructor to execute. When writing real tests, use constructors and APIs matching your Web Flow version; or trigger exceptions through an actual flow test to verify how the framework wraps context.

### 16.2. Flow Integration Test

~~~text
start appointment flow
move to review
configure reserve action to throw a known test exception
send confirm

assert:
  exception reaches configured handling boundary
  FlowExecutionException identifies relevant flow/state
  cause chain retains original test exception
  no success event is emitted
  no duplicate reservation is created
~~~

Do not assert a hardcoded `stateId` if your actual version/configuration records state at a different checkpoint than assumed. Rely on the API contract and real integration test results.

### 16.3. Dedicated Transaction and Idempotency Tests

An action test does not prove data committed properly. Integration tests with the service/database are needed:

1. Submit `reserveOnce(R123)`, simulate commit then drop the response.
2. Call again with the same `R123`.
3. Verify the service returns the existing booking.
4. Verify the database contains only one booking for that request ID.
5. Verify flow state recovers/reconciles without emitting a false failure notice.

## 17. Step-by-Step Diagnostic Procedure

When receiving a production error:

1. Obtain the correlation ID and request timestamp.
2. Locate the matching `FlowExecutionException` log.
3. Note `flowId` and `stateId` from the exception.
4. Open the corresponding flow definition and inspect actions/transitions/entry/exit at that state.
5. Follow the cause chain down to the specific exception.
6. Determine whether the error stems from binding, expression, service, database, security, or execution repository.
7. Check whether transactions and side effects already happened.
8. Determine whether the execution can still continue.
9. Choose recovery: fix input, return to state, safe retry, reconcile, or terminate execution.
10. Verify the user receives a message in the right language with no internal info leaked.
11. Add regression tests for the flow/state and service.

~~~text
Flow ID + State ID
        |
        v
Find action / expression / view
        |
        v
Read cause chain
        |
        v
Classify error + check side effects
        |
        v
Choose recovery event or exception handling
        |
        v
Retest transition + transaction + UX
~~~

## 18. Practice Exercise: Investigate an Error in the Appointment Flow

An application has this flow:

~~~text
chooseSlot → contact → review → reserve → completed
~~~

Logs record:

~~~text
FlowExecutionException
  flowId = appointment
  stateId = reserve
  cause = ExpressionEvaluationException
    cause = ReservationPersistenceException
      cause = SQLTransientConnectionException
~~~

**Requirements:**

1. Explain why `flowId` and `stateId` narrow the investigation yet do not replace the cause chain.
2. Identify the expression/action to inspect in state `reserve`.
3. Explain how to preserve the cause when the service translates a JDBC exception into an application exception.
4. Analyze both possibilities: failure before sending the write command versus timeout after database commit.
5. Design distinct responses for `slotUnavailable`, `lookupUnavailable`, and `statusUnknown`.
6. Write logging pseudocode containing flow ID, state ID, cause type, and correlation ID; log no PII.
7. Design exception handling suited to your Web Flow version without using `on="error"` to catch every Java exception.
8. Write a test proving errors in a subflow are recorded with the correct flow/state.
9. Write an integration test for commit-then-lost-response, followed by a retry with the same request ID without creating a second booking.
10. Write a test for expired browser/session and verify the user is guided to restart safely.

**Acceptance criteria:** the reader identifies the involved flow/state, traces the root cause, determines whether side effects occurred, and chooses the appropriate response. Logs suffice for investigation without leaking sensitive data; retries do not create duplicate transactions.

## 19. Summary and Self-Check Questions

`FlowExecutionException` adds Web Flow context to execution errors, especially the relevant **flow ID** and **state ID**. It helps locate where the error was detected; the cause chain reveals the underlying reason. An error can arise during binding, expressions, actions, transitions, rendering, subflows, or resuming execution.

Handle errors at the right layer: binding/validation for form data, outcomes/events for expected business results, exception handlers for errors unresolvable via normal transitions, and logging/observability for investigation. When a write may have committed but the response was lost, **reconcile by request ID and idempotency**, rather than concluding failure or retrying blindly. User responses must be safe, clear about status, and never expose stack traces.

**Self-check questions:**

1. How does `FlowExecutionException` differ from the root exception?
2. How do `flowId` and `stateId` assist diagnosis, and when can `stateId` be unknown?
3. Why can you not rely on the last state name seen by the user in the browser to conclude where an error happened?
4. When an `action-state` invokes a bean and the database throws an error, which parts of the cause chain should you inspect?
5. Does an `on="error"` transition automatically catch every `FlowExecutionException`?
6. Why should a slot-full error be a business outcome rather than a generic technical exception?
7. If a timeout happens after a transaction commits, why must you reconcile rather than retry with a new request ID?
8. When an error occurs inside a subflow, why must logs preserve the actual child flow/state IDs?
9. What data should never be written to logs or placed in messages sent to the browser?
10. What kinds of tests are needed to verify flow context, cause chains, transactions, and idempotency?
