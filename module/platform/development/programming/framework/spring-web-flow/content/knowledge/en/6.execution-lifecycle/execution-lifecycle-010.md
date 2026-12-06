# `on-end` and Flow Output Data

In the **Execution Lifecycle** chapter, `on-end` is a flow-level hook executed when a flow execution reaches an end point. This hook fits shared tasks needed when the journey completes, such as recording completion outcomes, emitting audit signals, or cleaning up flow-owned temporary data. Output data returned by the flow to its caller is declared separately on an `end-state` using `output` elements. Both mechanisms relate to completion time, yet have distinct responsibilities: `on-end` runs end-of-lifecycle actions, whereas `output` defines returned data.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys with states, events, transitions, and subflows; practicing form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery. Understanding `on-end` alongside flow outputs helps conclude a journey intentionally while passing a small, explicit result back to the parent flow or flow launcher.

## 1. `on-end` Belongs to the Flow Lifecycle

A flow can pass through many states before ending. Leaving a state to transition to another state does not end the flow. Only when the execution reaches an `end-state` does that flow execution finish along a defined terminal path.

`on-end` is declared at flow level and tied to flow completion—not to a single state or single event. Thus, if a flow has multiple end states such as `bookingConfirmed`, `bookingCancelled`, and `bookingExpired`, `on-end` is the place for actions common across those endings. If an action applies to only one outcome, place it on the corresponding transition or an action tied to that specific end state.

For example, a booking flow might end in two ways:

- `bookingConfirmed`: the booking was confirmed.
- `bookingCancelled`: the user canceled before confirming.

Both terminate the flow, yet their business outcomes differ. `on-end` can log that the execution ended, while booking confirmation itself runs only on the confirmation branch. Never put booking creation logic inside `on-end` if the cancel branch also triggers that hook.

`on-end` is also not a `finally` block guaranteed to run in every process failure. It participates in the lifecycle when the flow ends via normal execution. Abrupt JVM termination, server power loss, cleared sessions, expired executions, or unrecoverable state can prevent the hook from running. Work requiring durable guarantees needs mechanisms at the business and persistence layers.

## 2. Distinguishing `on-end`, `on-exit`, and `end-state`

These three concepts are easily confused because all appear near the moment a journey leaves its current processing step.

| Element | Scope | Purpose |
|---|---|---|
| `on-exit` | One state | Executes actions when leaving that state, regardless of which valid transition is taken |
| `end-state` | Specific flow termination point | Defines which outcome/event ends the flow; can declare a view and output data |
| `on-end` | Entire flow | Executes shared actions when the flow ends |

For example, when a flow leaves an input state for a review state, the input state's `on-exit` can record the step exit timestamp. The flow keeps running. Later, when the user confirms and the flow enters `bookingConfirmed`, the flow's `on-end` executes because the execution has ended.

Overview diagram:

```mermaid
flowchart TD
    A[Flow running] --> B[Input state]
    B --> C[Transition to review state]
    C --> D[Input state on-exit]
    D --> E[Review state]
    E --> F{Final outcome}
    F -->|Confirm| G[End-state bookingConfirmed]
    F -->|Cancel| H[End-state bookingCancelled]
    G --> I[Flow on-end]
    H --> I
    I --> J[Flow ends and returns outcome]
```

The diagram highlights that `on-exit` can run multiple times within a flow as multiple states are exited, whereas `on-end` is tied to terminating the flow execution. Transitioning from one state to the next does not trigger `on-end`.

## 3. Declaring `on-end` in a Flow Definition

`on-end` is declared at the top level inside the flow definition. Child actions can use `evaluate` to invoke beans or expressions in the flow context. The example below illustrates a hook recording completion outcomes:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.BookingDraft" />

    <on-end>
        <evaluate expression="bookingActions.recordFlowEnd(flowRequestContext)" />
    </on-end>

    <view-state id="enterDetails" view="booking/details" model="booking">
        <transition on="continue" to="review" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="back" to="enterDetails" />
    </view-state>

    <end-state id="bookingCancelled" />
    <end-state id="bookingConfirmed" />
</flow>
```

`bookingActions` is an application-provided bean. `recordFlowEnd` is invoked when the flow finishes through any of its end states. XML syntax, namespaces, bean registration, and expressions must match your application's Spring Web Flow version; the example focuses on the hook's flow-level placement.

A Java action can read needed details from the flow context:

```java
public class BookingActions {

    public void recordFlowEnd(RequestContext context) {
        BookingDraft booking =
                (BookingDraft) context.getFlowScope().get("booking");

        if (booking == null) {
            return;
        }

        auditService.recordFlowEnd(
                booking.getReference(),
                context.getActiveFlow().getId());
    }
}
```

This is a sketch showing how an action accesses the flow context. Constructor injection, return types, and flow-access APIs depend on project configuration and version. Keep methods short with descriptive names and delegate business rules to the service/domain layer. Avoid placing queries, computations, or long operation chains directly in XML expressions.

Because `on-end` is a shared hook, consider whether the action applies to every end state. If you need to know which outcome ended the flow, retrieve the outcome from the context per your version's API or record the outcome on each terminal branch. Never guess state merely from the hook being called.

## 4. Declaring Result Data With `output`

Flow output is the set of values published by an end state when the flow ends. In the flow definition, each `<output>` has a name and an expression defining its value. Outputs are declared on specific end states because different outcomes can return different data.

For example, after confirming a booking, the flow only needs to return the booking ID and status:

```xml
<end-state id="bookingConfirmed" view="booking/confirmation">
    <output name="bookingId" value="flowScope.booking.id" />
    <output name="confirmationCode"
            value="flowScope.booking.confirmationCode" />
    <output name="resultStatus" value="'CONFIRMED'" />
</end-state>

<end-state id="bookingCancelled" view="booking/cancelled">
    <output name="resultStatus" value="'CANCELLED'" />
</end-state>
```

Here, `bookingConfirmed` returns three attributes; `bookingCancelled` returns only the status. This is the result contract of each end state. `value` expressions evaluate in the flow context per the application's expression configuration. Verify variable names and syntax against your active version.

Outputs can be primitives, strings, identifiers, or small well-structured DTOs. Prefer stable, testable values sufficient for the caller's next step. Avoid returning persistence-managed entities, objects holding open resources, or large object graphs.

Returning an output does not guarantee data was durably saved. For example, returning `bookingId` only says the flow published that identifier; whether the booking record actually committed must be guaranteed by the service and transaction executing the business logic. When continuing after the flow ends, the caller should reload trustworthy data from storage by ID and check access permissions.

## 5. Receiving Subflow Outputs in a Parent Flow

An important use case for outputs is passing results from a subflow back to a parent flow. A subflow can handle a standalone sub-journey, such as booking or address verification. When the subflow finishes, its end-state ID becomes the event received by the parent flow; output attributes are attached to that event so the parent flow's transitions can use them.

Child flow `booking`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.BookingDraft" />

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="flowScope.booking.id" />
        <output name="confirmationCode"
                value="flowScope.booking.confirmationCode" />
    </end-state>

    <end-state id="bookingCancelled">
        <output name="reason" value="flowScope.booking.cancelReason" />
    </end-state>
</flow>
```

Parent flow invoking the subflow and mapping results:

```xml
<subflow-state id="booking" subflow="booking">
    <input name="customerId" value="flowScope.customerId" />

    <transition on="bookingConfirmed" to="showConfirmation">
        <set name="flowScope.bookingId"
             value="currentEvent.attributes.bookingId" />
        <set name="flowScope.confirmationCode"
             value="currentEvent.attributes.confirmationCode" />
    </transition>

    <transition on="bookingCancelled" to="showCancellation">
        <set name="flowScope.cancelReason"
             value="currentEvent.attributes.reason" />
    </transition>
</subflow-state>
```

When the child flow ends at `bookingConfirmed`, the parent receives an event with the attributes declared in `output`. The matching transition can read `currentEvent.attributes.bookingId` and store the value in the parent flow's scope. The cancel branch has its own event and output. Event names must match the child flow's end-state `id`; output names must match keys read by the parent flow.

This is a contract between two flows. The child flow should expose strictly what the parent needs, rather than coupling the parent directly to the child's internal structure. Whenever changing an output name or end-state ID, update callers and related integration tests.

## 6. Root Flow Outputs and Terminal Views

A subflow has a parent flow that receives events and outputs directly. For a flow launched as a root web journey, an end state can attach a view to display a result page to the user. A flow execution's result can also be represented as an outcome in the flow-launching integration. How the caller accesses that outcome depends on how the application integrates Spring Web Flow.

Do not confuse these three things:

- **End-state ID:** name of the terminal outcome, such as `bookingConfirmed`.
- **Flow output:** attributes published by the end state, such as `bookingId`.
- **End-state view:** view displayed to the user at the end, such as `booking/confirmation`.

Declaring `view="booking/confirmation"` does not automatically turn outputs into a JSON response or save them in the user's session. If the application needs to return data over a REST API, design an explicit controller/API adapter, translate outcomes to responses per the API contract, and enforce proper authorization and validation. Spring Web Flow primarily models interactive web journeys; do not treat flow outputs as an arbitrary serialization mechanism.

## 7. Choosing Which Data to Return

Outputs form a public boundary between a flow and its caller. A small, stable contract allows a subflow to be reused and refactored internally without breaking callers.

| Data type | Recommendation | Reason |
|---|---|---|
| ID of a persisted record | Appropriate | Caller can reload fresh data and verify permissions |
| Result code or status | Appropriate | Lightweight, testable, low internal coupling |
| Small DTO with only needed fields | May be appropriate | Useful when the caller needs a structured snapshot |
| Full entity or large object graph | Avoid | Increases coupling; may include proxies or unneeded data |
| Passwords, tokens, secrets, or payment data | Never return via normal output | Easy to leak in logs, callers, or unintended storage |
| Request-bound objects, streams, or open resources | Avoid | Lifetime mismatch once the flow ends |

Treat outputs like an internal API: use meaningful names, define types and semantics of every value, document when a value may be absent, and keep compatibility if callers are deployed separately. If an output can be null, the caller must handle it explicitly rather than assuming it is always present.

Never use outputs to replace business storage. If results must remain accessible after the web session ends, persist needed state to a database or durable store before the flow finishes, then return an ID or reference code.

## 8. `on-end` Does Not Replace Business Processing or Transactions

The flow-end hook is part of the navigation lifecycle. It does not create distributed transactions, does not guarantee once-only execution, and does not replace the service layer.

For example, when a user confirms a booking, the `confirm` transition should call a service that performs the confirmation inside a transaction with duplicate-prevention rules. Once the result is saved, `bookingConfirmed` can publish the ID and confirmation code. `on-end` can record a general audit entry or clean up temporary data. If the user cancels, `bookingCancelled` returns the cancellation outcome and the hook can still record that the flow ended.

Guiding principles:

- Put confirmation rules, pricing, availability checks, and database writes in the service/domain layer.
- Use transactions around business boundaries needing atomicity; never infer data committed merely because the flow reached an end state.
- For replayable operations, use idempotency keys, unique constraints, or reconciliation.
- Keep `on-end` short; avoid synchronous external calls in the hook if they prolong the terminal request.
- Clean up only flow-owned data no longer needed for outputs or the caller's next step.
- Never write sensitive data to audit logs; log only necessary IDs, event types, timestamps, and correlation IDs.

If you need to send notifications or run long-lived jobs, consider publishing a domain event after transaction commit and delegating to a worker or background system. A flow should not hold a user's request open waiting on slow tasks.

## 9. Handling Errors During the End Phase

Actions inside `on-end` can fail just like any other action: unavailable databases, audit service timeouts, or unexpected state in flow scope. Such failures can affect finishing the execution. Distinguish mandatory actions from auxiliary ones.

| Action category | Handling to consider |
|---|---|
| Saving mandatory business results | Perform in service/transaction before entering end state; report error if unable to complete |
| Compliance-mandated auditing | Design durable persistence and explicit failure policy; never silently ignore |
| Auxiliary metrics or telemetry | May tolerate controlled failure if system policy permits |
| Temporary data cleanup | Pair with TTL expiration or periodic cleanup in case the hook never runs |
| Notifications or background tasks | Use outbox/events or post-commit queues when retries and tracking are required |

Never catch and ignore all exceptions. If a mandatory action fails while the flow still reports success, the user and system see conflicting outcomes. Conversely, a secondary metric should not fail the business operation if requirements do not mandate synchronous delivery. Policies must match action criticality.

Specifically, never assume `on-end` will run when a flow aborts due to session expiration or abrupt process shutdown. Temporary data needing cleanup must have expiration or reclamation mechanisms; recoverable business work must rely on durable state and reconciliation processes.

## 10. Testing `on-end` and Flow Outputs

Tests must confirm that the hook runs at the right moment, outputs match each end state, and callers honor the contract. A test checking only that the flow reached an end state is insufficient.

For a booking flow with outcomes `bookingConfirmed` and `bookingCancelled`, verify:

| Scenario | What to verify |
|---|---|
| Flow passes through intermediate states | `on-end` has not run while the flow remains active |
| Ends via `bookingConfirmed` | `on-end` runs; outputs include expected `bookingId`, `confirmationCode`, and status |
| Ends via `bookingCancelled` | `on-end` runs; outputs reflect cancellation without inappropriate confirmation data |
| Calling subflow from parent flow | Event ID and output attribute names match contract; parent transition maps data properly |
| Missing or null output | Caller handles explicitly without unexpected crashes |
| `on-end` action throws exception | Error handled per policy; does not report a misleading success outcome |
| Terminal request re-sent | Side effects do not create duplicate records or notifications |
| Session or execution lost before ending | Do not assume hook ran; durable data can still reconcile |

Spring Web Flow provides flow execution test utilities to start flows, signal events, and inspect states/outcomes. Exact APIs depend on version. Combine flow-definition integration tests with unit tests for action beans and services. When testing subflows, verify both the terminal event and the output attributes transferred back to the parent flow.

Example assertions to include in tests (pseudocode, independent of a specific test API):

```java
// Ends with bookingConfirmed.
assertThat(outcome.getId()).isEqualTo("bookingConfirmed");
assertThat(outcome.getOutput().get("bookingId")).isEqualTo(expectedBookingId);
verify(bookingActions).recordFlowEnd(any());

// Ends with bookingCancelled.
assertThat(outcome.getId()).isEqualTo("bookingCancelled");
assertThat(outcome.getOutput().get("resultStatus")).isEqualTo("CANCELLED");
verify(bookingActions).recordFlowEnd(any());
```

This illustrates what to assert; outcome types and output-access APIs must match your project's version and integration. Beyond flow tests, test services independently to guarantee transactions, authorization, and idempotency independent of the navigation engine.

## 11. Checklist for Designing Flow Outputs

Before finalizing a flow with `on-end` and outputs, answer:

1. Which end states does the flow have? What business outcome does each represent?
2. Does the action in `on-end` hold true for every terminal path? If it applies to only one branch, should it sit on a transition or separate action?
3. Which outputs must return to the caller? Are names, types, and nullability of each output clear?
4. Is the caller a parent flow, a controller, or another component? Through which mechanism does it receive events and outputs?
5. Is data durably persisted before ending? Do outputs contain only necessary data?
6. If the hook fails, how should the flow and caller respond? Which actions can retry or reconcile?
7. If the session expires or the server stops, can the system recover business state without relying on `on-end`?
8. Are there tests for every end state, output, subflow mapping, and completion failure?

If any answer is unclear, clarify the output contract and service responsibilities before adding completion actions. A flow should publish the minimal output needed for callers to continue their work.

## Conclusion

`on-end` is a flow-level hook for executing shared actions when a flow execution ends. `end-state` defines specific terminal outcomes and can publish data through `output` elements. When using subflows, the parent flow receives an event named after the end-state ID and can read output attributes to continue the journey.

Keeping these two responsibilities separate makes flows easier to maintain: use `on-end` for genuinely shared end-of-lifecycle work, use outputs to define the result contract, and keep operations requiring transactions, authorization, or duplicate prevention in the service/domain layer. Testing each end state along with returned data confirms the flow finishes properly and callers receive trustworthy results.
