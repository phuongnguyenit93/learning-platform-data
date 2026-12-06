# Organizing Multiple Actions and Controlling Execution Order

In the **Action-state** chapter, an `action-state` is a point in a flow used to run actions and decide the next state based on the action outcome. When a business step needs to perform multiple tasks, Spring Web Flow allows declaring multiple actions in sequence. The engine processes them as a chain: after each action, it checks whether the outcome matches a transition leaving the state. If it matches, the flow transitions immediately and the remaining actions in the chain do not run. If it does not match, the next action executes.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys using states, events, transitions, and subflows; practicing form binding, validation, scope and session management; integrating Spring MVC; and testing and recovering flows on errors. Thus, well-organized `action-state`s make orchestrating validation, calculation, persistence, and outcome handling easy to read. The key is defining clearly which action must run first, which outcome is allowed to terminate the chain, and which errors must route to a dedicated handling branch.

## 1. Action-state executes an ordered chain

When execution enters an `action-state`, the actions configured in that state execute in declaration order. After each action, Spring Web Flow obtains the result event and looks for a transition applicable to that event.

- If a matching transition exists, that transition fires and the action chain stops there.
- If no transition matches the current result, the engine continues to the next action in the chain.
- If all actions finish without a matching transition, the flow has no valid exit path for that outcome and may throw `NoMatchingTransitionException`.

This follows the Chain of Responsibility pattern. The first action gets the chance to handle the result; if the result does not trigger a branch, control passes to the next action. Therefore, multiple `<evaluate>` tags inside one `action-state` do not mean every one of them always runs. An early matching transition terminates the chain.

For example, a registration application needs to be validated, have fees calculated, and be saved as a draft. If validation fails, the flow must immediately return to the form without calculating fees or saving. If validation succeeds, the fee calculation action runs; if fee calculation succeeds, the draft-saving action runs. Only once saving succeeds does the flow proceed to the review screen.

## 2. Declaring multiple actions in one action-state

The following example illustrates a three-action chain. Each action is named so its outcomes can be distinguished clearly in transitions:

```xml
<action-state id="prepareApplication">
    <evaluate expression="applicationActions.validate(application)">
        <attribute name="name" value="validate" />
    </evaluate>

    <evaluate expression="applicationActions.calculateFees(application)">
        <attribute name="name" value="calculateFees" />
    </evaluate>

    <evaluate expression="applicationActions.saveDraft(application)">
        <attribute name="name" value="saveDraft" />
    </evaluate>

    <transition on="validate.error" to="editApplication" />
    <transition on="calculateFees.error" to="feeError" />
    <transition on="saveDraft.error" to="saveError" />
    <transition on="saveDraft.success" to="reviewApplication" />
</action-state>
```

The `name` attribute names the action and becomes the qualifying prefix in the result event. For example, the `validate` action returning `error` produces the `validate.error` result; `saveDraft` returning `success` produces `saveDraft.success`.

In this chain:

1. `validate` runs first. If it returns `validate.error`, the transition to `editApplication` matches and the two subsequent actions do not run. If it returns `validate.success`, no transition matches yet, so the chain continues.
2. `calculateFees` runs next. If it returns `calculateFees.error`, the flow moves to `feeError`. If it returns `calculateFees.success`, the chain continues.
3. `saveDraft` runs last. The `saveDraft.success` outcome transitions to `reviewApplication`; `saveDraft.error` transitions to `saveError`.

For this pattern to work as expected, the invoked methods must return outcome events with matching names. When using POJO methods, you can return an `Event` with an ID like `success` or `error`; return types and event creation must match your application's Spring Web Flow version API. If an action returns `Boolean`, Spring Web Flow maps `true` to `yes` and `false` to `no`; if it returns an `Enum`, the enum name becomes the event ID; other return types typically map to `success`. Write transitions according to those exact mapping rules.

## 3. Naming actions and designing result events

Action names distinguish outcomes when multiple actions share the same state. Without names, reading logs, defining transitions, and testing long chains becomes harder because multiple actions return common events like `success` or `error`.

Each action should return an outcome meaningful to the flow, for example:

| Action | Result event | Meaning |
|---|---|---|
| `validate` | `validate.success` | Data is valid, safe to continue |
| `validate` | `validate.error` | Data is invalid, return to form |
| `calculateFees` | `calculateFees.success` | Fee calculation completed |
| `calculateFees` | `calculateFees.error` | Cannot calculate fees with current data |
| `saveDraft` | `saveDraft.success` | Draft has been saved |
| `saveDraft` | `saveDraft.error` | Saving draft failed |

Avoid creating excessive events just to reflect technical minutiae. Events should represent decisions the flow needs to make. If the flow needs to distinguish data errors, business errors, and infrastructure failures, use separate events or store a safe error code in context so the appropriate handling branch can inspect it.

When an action returns an event with no matching transition, the engine proceeds to the next action. This is handy for intermediate `success` outcomes, yet it can also mask bugs if you forget to declare a transition for an event that ought to stop the chain. Enumerate all possible return events and decide explicitly which ones continue, which ones branch, and which represent errors unhandleable in the current state.

## 4. Storing intermediate results in flow scope

Actions often produce data needed by the next action or subsequent state. Use the `result` attribute on `<evaluate>` to store the return value in flow scope or another appropriate scope.

```xml
<action-state id="loadAndAssessApplication">
    <evaluate expression="applicationService.loadRules(application.type)"
              result="flowScope.rules" />

    <evaluate expression="applicationService.assess(application, rules)"
              result="flowScope.assessment">
        <attribute name="name" value="assess" />
    </evaluate>

    <transition on="assess.accepted" to="calculateFees" />
    <transition on="assess.rejected" to="showRejection" />
</action-state>
```

Here, the `loadRules` result is stored in `flowScope.rules` so the `assess` action can use it. The assessment result is saved in `flowScope.assessment` while also acting as the action's outcome event to select a transition. Pick the scope based on required lifespan: `viewScope` for view-specific data, `flowScope` for data needed across states, and `conversationScope` when a parent flow and subflow share data by design.

Do not dump every intermediate value into `flowScope` out of habit. Keep only data required by later states. Sensitive data, large entities, or request-dependent objects should not linger in flow scope. Form-submitted data must still be validated and authorized in the service layer before altering business state.

## 5. Splitting an action chain into multiple states

Placing multiple actions inside one `action-state` fits when they form one continuous processing step with no intervening UI and share one orchestration boundary. However, if individual steps carry independent business meaning, need separate tracking, support retries, or need dedicated recovery branches, split them into multiple `action-state`s.

Example:

```xml
<action-state id="validateApplication">
    <evaluate expression="applicationActions.validate(application)" />
    <transition on="success" to="calculateApplicationFees" />
    <transition on="error" to="editApplication" />
</action-state>

<action-state id="calculateApplicationFees">
    <evaluate expression="applicationActions.calculateFees(application)" />
    <transition on="success" to="saveApplicationDraft" />
    <transition on="error" to="feeError" />
</action-state>

<action-state id="saveApplicationDraft">
    <evaluate expression="applicationActions.saveDraft(application)" />
    <transition on="success" to="reviewApplication" />
    <transition on="error" to="saveError" />
</action-state>
```

The flow transitions in order: validate → calculate → save. This makes every step explicit in the flow definition and lets each step define specific error routes. It does add more states and transitions, so avoid fragmenting tiny operations that lack independent significance.

| Criterion | One action-state with multiple actions | Multiple sequential action-states |
|---|---|---|
| Nature of work | Single processing step with internal action chain | Multiple business steps with separate boundaries |
| Orchestration | Action outcome can short-circuit the chain early | Transitions decide the next step after each state |
| Observability | Visibility at chain or branch level | Can track exactly which state is executing |
| Error handling | Errors must map to distinct events and transitions | Each state can have its own error branch and recovery point |
| Definition complexity | Fewer states, potentially long action chains | More states, more explicit paths |

An `action-state` executes during flow request processing; it does not create a queue or background job on its own. If a step takes several minutes, awaits human approval, or must resume after a web session expires, persist business state durably and use a proper background processing/workflow engine.

## 6. Distinguishing action-state from transition actions and decision-state

Not every group of actions belongs inside an `action-state`. Choose placement based on timing and intent.

| Placement | When to use | Characteristics |
|---|---|---|
| `action-state` | Need to run actions upon entering a processing state, then route by outcome | Can declare an ordered action chain and stop when a result matches a transition |
| Action in `transition` | Behavior belongs solely to one specific event of the current state | Runs only when that transition is selected |
| `on-entry` | Prepare data or resources upon entering a state | Can declare multiple actions running in declaration order |
| `on-exit` | Clean up or record when leaving a state | Applies across exit paths of that state |
| `decision-state` | Only need to choose a path by condition | Uses if/else expressions; not for executing chains of side effects |

For instance, after the user submits a form, an action recording answers can sit inside the `submit` transition; the subsequent `action-state` checks whether an extra step is needed. If you only need to branch on a boolean condition, `decision-state` usually expresses it more directly:

```xml
<decision-state id="checkEligibility">
    <if test="eligibilityService.isEligible(application)"
        then="collectAdditionalDetails"
        else="showIneligible" />
</decision-state>
```

If the condition check has side effects, calls an external system, or needs action-style error handling, use an `action-state` or appropriate service. `decision-state` should stay focused on routing decisions.

## 7. Keeping action ordering safe and maintainable

Declaration order is part of business logic. Before ordering actions, identify data dependencies and side effects for each step.

A common sequence:

1. Validate input data and access permissions.
2. Read trusted reference data from the system.
3. Compute or evaluate business rules.
4. Write changes to the data store within proper transaction boundaries.
5. Return an outcome or transition to the next state.

Key principles:

- Never write data before completing mandatory checks.
- Never rely on client-sent sensitive values to decide permissions, prices, or resource ownership.
- Keep transactions in the service/domain layer; `action-state` only coordinates calls.
- For operations that may be resubmitted, use idempotency keys, unique constraints, or duplicate-processing protection.
- Keep actions short with a single clear responsibility; extract Java methods so they can be unit tested.
- Avoid calling multiple external systems synchronously in a long request chain if work can be offloaded to background processing.
- Name actions, events, and states in domain language so readers understand why that order exists.

An `action-state` does not run actions in parallel. Actions in a chain run sequentially in declaration order, and an earlier action's outcome can determine whether later actions run at all. If the business process truly requires parallel execution, coordinate it inside a service or proper asynchronous mechanism, then bring the aggregated result back to the flow.

## 8. Error handling and recovering action chains

Every action needs a clear outcome contract. An action can return success, return another business event, or throw an exception. These are three distinct situations:

- **Success result:** the chain continues if no transition matches, or transitions if a transition is declared for that event.
- **Intentional error result:** the action returns an event like `error`, `invalid`, or `unavailable`; the flow transitions to a state that shows errors, lets the user edit data, or allows retrying.
- **Exception:** execution errors such as timeouts, database failures, or bugs. Handle via the flow/application exception-handling mechanism; never assume it automatically becomes an `error` event.

For instance, if `calculateFees` cannot reach the pricing service, it can return an `unavailable` event to route to a notice state or let the user retry. If an action throws an unexpected exception, log it with a correlation ID, protect sensitive data, and define an application-level error policy.

Never catch all exceptions and return `success`. Doing so lets the chain proceed with uncreated or unsaved data, causing inconsistent state between the flow and business data. Conversely, non-critical failures like secondary metrics can be handled separately if business rules permit continuing.

When retrying is needed, distinguish transient failures from unrecoverable errors. Limit retry attempts, set timeouts, ensure actions are safe to re-run, or implement reconciliation. Never automatically retry a non-idempotent payment or order-creation call merely because the prior request timed out; the backend may have completed the operation even though the client never received the response.

## 9. Testing ordering and branching of multiple actions

Testing an `action-state` must verify invocation order, chain termination conditions, data passed between actions, and the final state. Testing individual service methods in isolation will not catch transition misconfigurations that cause actions to execute out of order.

For the `validate` → `calculateFees` → `saveDraft` chain, cover:

| Scenario | What to verify |
|---|---|
| All three actions succeed | Call order is `validate`, `calculateFees`, `saveDraft`; flow reaches `review` |
| Validation returns error | Flow returns to form; `calculateFees` and `saveDraft` do not run |
| Fee calculation returns error | `validate` ran; `saveDraft` did not run; flow reaches `feeError` |
| Draft save returns error | First two steps ran; flow reaches `saveError` |
| Action returns event without transition | Chain continues per rule; if actions end with no valid exit, error is detected |
| Action throws exception | Exception handled per policy; not turned into a false success |
| Request resubmitted | Side effects do not create unintended duplicate data |
| Flow scope holds intermediate data | Values needed by later actions/states are stored and read properly |

Spring Web Flow provides test support to launch flows, fire events, and inspect the current state. Exact APIs vary by version. Use mocks/spies on action beans to verify call order and invocation counts alongside integration tests for the flow definition.

Example assertions to include in tests (pseudocode):

```java
// When validation fails, subsequent actions must not be called.
assertThat(flow.currentState()).isEqualTo("editApplication");
verify(applicationActions).validate(any());
verify(applicationActions, never()).calculateFees(any());
verify(applicationActions, never()).saveDraft(any());

// When the entire chain succeeds, order must be preserved.
InOrder order = inOrder(applicationActions);
order.verify(applicationActions).validate(any());
order.verify(applicationActions).calculateFees(any());
order.verify(applicationActions).saveDraft(any());
assertThat(flow.currentState()).isEqualTo("reviewApplication");
```

This illustrates what to assert; creating executions, signaling events, and reading states must use the test support API for your project's library version. Also test the service layer to ensure business rules and transactions hold even when services are invoked outside the flow.

## 10. Checklist for designing a multi-action action-state

Before finalizing an action chain, answer:

1. What single task does each action perform, and what data does it depend on from earlier actions?
2. Does the declaration order accurately reflect the business sequence?
3. What is each action's result event? Are transitions present for every outcome that must stop the chain?
4. Which events are allowed to continue to the next action? Is there a risk of an unmatched error event accidentally falling through?
5. Which actions have side effects? Where are transactions and idempotency guaranteed?
6. Should actions be grouped in one state or split into multiple states for independent observability and recovery?
7. Which scope stores intermediate data, and is it still needed after the flow transitions?
8. Are call order, error branches, exceptions, duplicate requests, and scoped data tested?

If a chain develops too many branches or confusing side effects, extract actions into clearly named methods and consider splitting states along business boundaries. The flow definition should let readers see sequence and decisions clearly, rather than becoming the home for the entire algorithm.

## Conclusion

`action-state` organizes actions into a sequential chain. After each action, Spring Web Flow inspects the result event; if a matching transition exists, the flow changes state and stops the chain, otherwise the next action executes. This mechanism combines validation, calculation, and persistence steps alongside error-handling branches.

To control order safely, name actions and events clearly, declare transitions for key outcomes, store intermediate data in the right scope, and keep transactions in the service/domain layer. Use a single `action-state` for a cohesive internal chain; split into multiple states when individual steps require independent observability, recovery, or testing. Testing both invocation order and short-circuit behavior ensures the flow faithfully reflects the business sequence.
