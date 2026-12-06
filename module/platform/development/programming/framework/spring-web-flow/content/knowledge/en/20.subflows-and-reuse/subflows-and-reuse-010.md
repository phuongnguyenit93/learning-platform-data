# Avoiding Implicit Dependencies on Parent Flow Variables

## Context and Goals

This lesson belongs to the **Subflows and Reuse** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys using states, events, transitions, and subflows. Subflows extract part of a journey into a flow callable from multiple places, such as entering an address, verifying identity, or processing payment. For safe reuse, a child flow needs clear data boundaries and must not rely on internal variables that a parent flow happens to hold.

A subflow runs inside the same flow execution as its parent flow, yet each flow session has its own `flowScope`. Flow sessions in the same execution can share `conversationScope`; `HttpSession` can also be accessed by multiple flow executions within the same user session. These shared regions easily introduce implicit dependencies: a child flow reads a variable missing from its calling contract, or overwrites data used by the parent flow and other subflows.

After this lesson, you will be able to:

- Explain why a subflow needs an input/output contract independent of the parent flow's internal variables.
- Distinguish each flow session's isolated `flowScope` from shared `conversationScope`.
- Design inputs, outputs, and end events so child flows remain reusable.
- Avoid implicitly sharing mutable objects and data through `HttpSession`.
- Test a subflow from multiple parent flows without relying on execution order or leftover state.

## 1. What Is an Implicit Dependency?

A flow has an implicit dependency when it requires an external value or behavior without declaring it in its contract. With subflows, the common case is writing a child flow under the assumption that the parent flow has already placed a specifically named variable in a shared scope.

For example, the parent flow places the order ID into `conversationScope`:

```xml
<on-start>
    <evaluate expression="flowScope.order.id"
              result="conversationScope.currentOrderId"/>
</on-start>

<subflow-state id="payment" subflow="payment">
    <transition on="paid" to="confirmation"/>
</subflow-state>
```

The child flow then reads that variable directly:

```xml
<on-start>
    <evaluate expression="orderService.load(conversationScope.currentOrderId)"
              result="flowScope.order"/>
</on-start>
```

The `payment` flow appears to work, but it only succeeds when called from a parent flow that knows to populate `conversationScope.currentOrderId`. If another flow invokes `payment` and forgets to set that variable, the subflow may receive null, pick up stale leftover data, or fail at a hard-to-trace moment.

Implicit dependencies do not appear only in `conversationScope`. They can also hide in:

- `HttpSession` attributes written by another controller or flow.
- Static fields or mutable state inside a Spring singleton.
- A shared bean that the child flow assumes was initialized in a specific order.
- A request key, cookie, or URL parameter read directly by the child flow instead of via contract.
- An object passed by reference and mutated in multiple places without ownership conventions.

The common symptom is that callers cannot look at the subflow's declaration to know what data it needs, and callers cannot reliably determine what result will come back.

## 2. Scope Boundaries Between Parent Flow and Child Flow

Distinguish the scopes before designing data exchange:

| Scope | Reach | Meaning for Subflows |
| --- | --- | --- |
| `requestScope` | Current request | Temporary data for one request turn; not a channel for multi-step state |
| `viewScope` | Current view state | Data serving one screen within the corresponding flow session |
| `flowScope` | Single flow session | Parent flow and each subflow have separate `flowScope`s |
| `conversationScope` | Root flow execution | Flow sessions in the same execution can access it jointly |
| `HttpSession` | Servlet user session | Can be accessed by multiple executions and multiple tabs in the same session |

When a parent flow calls a subflow, the child flow gets its own flow session. Therefore, `flowScope.order` in the parent does not automatically become `flowScope.order` in the child. Having the same variable name does not merge the two data regions.

Conversely, `conversationScope` is shared across the same flow execution. If the parent writes `conversationScope.currentOrderId`, the child can read it. That is genuine sharing, but if reading that variable is not expressed in the subflow's inputs, the contract remains hidden. A developer reading the subflow's definition will not know the child requires `currentOrderId`.

`HttpSession` is even broader than `conversationScope`: multiple flow executions can share one session. Using a fixed key like `session.currentOrder` as an exchange channel between parent and child can cause collisions between two wizards open in two tabs.

Design rule: use scopes to manage data lifecycles within defined boundaries; use inputs/outputs to express data crossing the subflow boundary.

## 3. Declaring Explicit Inputs

Inputs form the child flow's inbound contract. Each input should have a stable name, clear data type, and appropriate required/optional rules. The parent flow is responsible for mapping its values into those inputs when calling the subflow.

For example, the payment subflow only needs the order ID:

**Parent flow:**

```xml
<subflow-state id="makePayment" subflow="payment">
    <input name="orderId" value="flowScope.orderId"/>

    <transition on="authorized" to="confirmation">
        <evaluate expression="currentEvent.attributes.paymentResult"
                  result="flowScope.paymentResult"/>
    </transition>

    <transition on="cancelled" to="editOrder"/>

    <transition on="declined" to="paymentProblem">
        <evaluate expression="currentEvent.attributes.reasonCode"
                  result="flowScope.paymentFailureCode"/>
    </transition>
</subflow-state>
```

**Child flow `payment`:**

```xml
<flow>
    <input name="orderId" type="long" required="true"/>

    <on-start>
        <evaluate expression="orderService.load(orderId)"
                  result="flowScope.order"/>
    </on-start>

    <!-- States for entering and confirming payment method -->

    <end-state id="authorized">
        <output name="paymentResult"
                value="flowScope.paymentResult"/>
    </end-state>

    <end-state id="cancelled"/>

    <end-state id="declined">
        <output name="reasonCode"
                value="flowScope.reasonCode"/>
    </end-state>
</flow>
```

The child flow declares `orderId` right at the top of its definition. Readers immediately know what the subflow needs without hunting through the parent flow or shared variables. The parent flow also makes explicit which value is passed in.

The example above illustrates the input/output contract; corresponding models, view states, actions, and service configuration must be added in the application. The `long` type must match the project's actual ID type.

### Choosing Small and Stable Input Data

Prefer passing the minimum data the subflow needs:

- Entity IDs instead of entire large objects if the child flow can load data from a service.
- A dedicated command/DTO instead of an object holding the parent flow's internal state.
- Appropriately validated values, while still letting the child flow check invariants it owns.
- Parameters with clear business meaning; avoid generic names like `data`, `context`, or `payload` without a documented schema.

If the child flow needs many values, you can use a structured input DTO. However, the DTO needs a clear contract, must contain only data the subflow is permitted to use, and must follow compatibility rules when evolving.

## 4. Returning Results via Outputs and End-State Events

Outputs form the child flow's outcome contract. The child flow publishes data when terminating at an end state; the calling flow receives an event whose ID matches the end state and can read outputs via event attributes.

In the payment example:

- End state `authorized` emits event `authorized` and publishes `paymentResult`.
- End state `cancelled` emits event `cancelled`, needing no outputs if there is no result to return.
- End state `declined` emits event `declined` and publishes `reasonCode`.

The parent flow defines matching transitions on the `subflow-state`. As a result, success, cancellation, and rejection paths all have clear semantics. Never force the parent flow to guess the outcome by inspecting a `conversationScope` variable after the subflow finishes.

Outputs should be designed around business outcomes:

| Subflow Outcome | Event | Output That Can Be Returned |
| --- | --- | --- |
| Payment approved | `authorized` | Transaction code, payment status, or result DTO |
| User cancelled | `cancelled` | Usually no output needed |
| Payment declined | `declined` | Safe reason code so the parent picks an appropriate message |
| Service temporarily unavailable | `unavailable` | Categorized error code or info for the retry branch |

Do not return the child flow's entire internal object if the parent flow only needs a few values. The smaller and more meaningful the output, the lower the coupling between the two flows.

### Handling Outputs in the Parent Flow

The parent flow reads outputs via event attributes inside the `subflow-state` transition, then saves them into scope it owns:

```xml
<transition on="authorized" to="confirmation">
    <evaluate expression="currentEvent.attributes.paymentResult"
              result="flowScope.paymentResult"/>
</transition>
```

When transitioning states, the parent flow uses its own `flowScope.paymentResult`. The child flow does not need to know the internal variable name the parent uses to store the result. If tomorrow the parent renames its variable to `flowScope.completedPayment`, the child flow definition does not need to change.

## 5. `conversationScope`: Use Only When Sharing Is Intentional

`conversationScope` is helpful when multiple flow sessions in the same execution genuinely need access to a shared piece of data—for example, a correlation ID for end-to-end tracing or a business context explicitly defined as shared between checkout and its subflows.

However, using `conversationScope` should be treated as an explicit public design decision. You must answer:

- Which flows are allowed to read the value?
- Which flow is allowed to modify it?
- Where and when is the value initialized?
- Can the value be null?
- When a subflow is cancelled or fails, must written changes be rolled back?
- Once the root flow ends, is the data still referenced anywhere else?

If a value is required for the subflow to operate, prefer declaring it as an input. If multiple flows must share an object with a common lifecycle, it can live in `conversationScope`, provided the sharing contract and write permissions are clearly documented.

For instance, a correlation ID may be initialized in the root flow and read by many child flows. If a child flow requires it as part of its contract, passing it via an input still makes the requirement clearer. `conversationScope` can serve shared tracing info when the architecture has clearly defined that boundary.

Do not use `conversationScope` merely to avoid declaring inputs and outputs. When every flow can read and mutate every shared variable, changing one flow can break others without obvious configuration errors.

## 6. Avoiding Shared Mutable Objects Across Subflow Boundaries

An input can be a primitive value, an ID, a DTO, or a business object. When passing a mutable object, never assume the framework makes an independent copy for the child flow. Depending on execution details, the input expression may return the exact object held by the parent flow; if the child mutates that object, changes can become visible on the parent side.

Risky example:

```xml
<subflow-state id="editAddress" subflow="address">
    <input name="order" value="flowScope.order"/>
    <transition on="saved" to="review"/>
</subflow-state>
```

If the child flow receives the `order` object and mutates its address directly before user confirmation, the parent flow may observe the modification even if the user cancels the subflow. That blurs ownership boundaries and makes rollback unpredictable.

Safer alternatives:

1. Pass `orderId`; the child flow loads needed data and creates its own draft.
2. Pass a DTO containing only the editable fields, then return the confirmed DTO via output.
3. Explicitly make a copy before calling the subflow if business rules require editing a draft.
4. Share an object only when shared mutable state is intentional, with clear update rules and tests.

In particular, never pass an entity managed by a persistence context across multiple flows and let them mutate it without a clear commit point. A subflow does not replace a transaction boundary. The parent flow should decide when to save official changes or call a business service responsible for transactions.

## 7. Do Not Use `HttpSession` as a Private Subflow Exchange Channel

`HttpSession` belongs to the user's HTTP session, not a specific flow execution. Two browser tabs typically share the same session cookie. If every subflow invocation writes to a fixed key such as `currentPayment`, an execution in one tab can overwrite data from another tab.

Anti-pattern example:

```java
request.getSession().setAttribute("currentOrder", order);
```

and then having the child flow read `currentOrder` without declaring an input. The child flow becomes dependent on a value set somewhere in the same session. With concurrent executions, that value may not even belong to the active flow.

If data truly belongs at the user level, such as locale or UI preferences, `HttpSession` may fit. If data belongs to a journey, keep it in `flowScope`/`conversationScope` or pass it via inputs/outputs. If you are forced to store execution-specific data outside the flow, keys must be partitioned by execution with cleanup rules; that is a separate storage mechanism to design, not a substitute for a subflow contract.

## 8. Separating Responsibilities So Subflows Stay Reusable

A subflow is easy to reuse when it focuses on a task with clear boundaries. For example, the `address` subflow should be responsible for collecting and validating an address. It should not decide which checkout step the parent flow is on, or jump directly to a specific flow's `payment` state.

| Responsibility | Where It Belongs |
| --- | --- |
| Deciding when address collection is needed | Parent flow |
| Providing customer ID or initial address | Subflow input |
| Rendering form, binding, and validating address | Subflow |
| Deciding success/cancel/error branches | Subflow end state and parent transition |
| Saving address to the official order | Business service or parent flow per transaction design |
| Choosing the next state after address confirmation | Parent flow |

The same subflow can be invoked from registration, checkout, and profile management flows. Each parent flow can map inputs differently and handle outputs according to its own needs, while the child flow maintains a stable contract.

For example:

- Registration flow passes `accountId` and receives `verifiedAddress`.
- Checkout flow passes `orderId` and receives `shippingAddress`.
- Profile flow passes `customerId` and receives `updatedAddress`.

If all three parent flows share the same data concept, they can standardize an input/output DTO or common input name. However, never let the child flow guess its caller or read variables belonging to one specific parent flow.

## 9. Managing Contract Changes

A subflow may be used by multiple parent flows. Therefore, changing inputs/outputs must be treated like changing an internal API.

When changing a contract:

- Adding a new required input can break existing parent flows on startup.
- Renaming an input or output can break parent flow bindings.
- Changing data types can cause conversion or expression failures.
- Changing an end-state ID alters the event the parent flow must handle.
- Removing an output can cause parent transition actions to miss an event attribute.

Prefer backward-compatible changes:

1. Add optional outputs if older parent flows do not need them.
2. If adding an input, consider a default value or making it optional during a transition period.
3. If renaming is necessary, support the old contract temporarily or update all callers in lockstep.
4. Document the semantics, type, nullability, and lifecycle of each input/output.
5. Maintain tests for every parent flow calling the subflow.

Do not silently change the meaning of an input while keeping the same name. For example, `customerId` previously meant user ID and is later reinterpreted as billing account ID. Even though the flow still launches, business behavior will be wrong.

## 10. Testing to Catch Implicit Dependencies

Isolated subflow tests should launch the subflow using its exact input contract and verify outputs/end events. Next, run integration tests from multiple different parent flows to catch hidden assumptions.

| Test Case | How to Execute | What to Verify |
| --- | --- | --- |
| Missing required input | Invoke subflow without providing `orderId` | Flow does not silently fall back to `conversationScope` or `HttpSession` |
| Wrong-typed input | Pass a value not convertible to declared type | Error is caught at the input boundary |
| Two different callers | Call subflow from checkout and profile | Subflow runs on the shared contract without reading caller-private variables |
| Success output | Terminate at success end state | Parent receives exact event and outputs |
| Cancel branch | Terminate at cancel end state | Parent receives cancel event and does not process success outputs |
| Business error branch | Terminate at defined error end state | Parent takes the proper recovery branch |
| Isolated `flowScope` | Set same-named variable in parent and child | Both `flowScope`s remain independent, no overwrites |
| Intentional conversation | Read shared value within same execution | Only flow sessions in that execution see the data |
| Two executions in one `HttpSession` | Open two wizards in two tabs | Data of one execution is not overwritten by the other |
| Cancel after editing draft | Subflow edits DTO then cancels | Parent's official data is not unexpectedly modified |
| Contract change | Rename an input/output in test fixture | Incompatible callers are flagged |

A useful check is running the subflow from a minimal parent flow that supplies only the declared inputs. If the subflow only works when a specific parent flow pre-populates extra `conversationScope` or session attributes, that is a clear sign of an implicit dependency.

Add tests with an empty `conversationScope`, a fresh session, and two concurrent executions. Do not test only the happy path in a single execution, as data-sharing bugs often surface only with multiple callers or multiple tabs.

## 11. Workflow for Finding Implicit Dependencies in an Existing Subflow

When you need to reuse a subflow currently tightly coupled to a parent flow, audit it in order:

1. List every variable the child flow reads in expressions, actions, validators, and views.
2. Classify each variable as input, isolated `flowScope`, `conversationScope`, request, `HttpSession`, or service.
3. For conversation/session variables, find where they are initialized and every place they can be mutated.
4. Identify which data is a genuine input requirement; turn those into named, typed inputs.
5. Identify which results callers need; turn those into outputs on appropriate end states.
6. Replace direct reads of caller variables with inputs; replace caller polling of shared variables with outputs/events.
7. For mutable objects, define ownership and decide whether to pass IDs, DTOs, or copies.
8. Run standalone subflow tests and tests from at least two parent flows.
9. Test cancel, decline, service failure, and interrupted execution branches.

Once finished, anyone reading the subflow definition can understand its required inputs and returned outputs without opening a parent flow to see which variables were pre-populated.

## 12. Subflow Design Checklist

- [ ] All required data from callers is declared via inputs.
- [ ] Every input has a clear name, type, and required/optional rule.
- [ ] Child flow does not read private `flowScope` variables of the parent flow.
- [ ] `conversationScope` is not used as an uncontracted global variable bag.
- [ ] All data shared in `conversationScope` has a clear owner and update rules.
- [ ] Results are published via outputs on the appropriate end states.
- [ ] End-state IDs match parent flow transition events.
- [ ] Appropriate success, cancel, and business error branches exist.
- [ ] Mutable objects crossing the boundary have clear ownership/copying rules.
- [ ] `HttpSession` is not used as per-execution storage via fixed keys.
- [ ] Child flow does not depend on specific caller state names or private variables.
- [ ] Standalone tests, multi-caller tests, and two-concurrent-execution tests exist.
- [ ] Contract changes are evaluated for impact on every calling parent flow.

## 13. Practice Exercise

An `address` subflow was originally written specifically for the `checkout` flow. The child flow reads `conversationScope.currentCustomerId`, mutates `conversationScope.currentOrder.address`, and terminates with a `done` event. Refactor it so the subflow can be invoked from both the registration flow and the profile management flow.

1. Identify the minimal input data the subflow needs in each case.
2. Design the input contract with appropriate IDs or DTOs; do not let the child flow read caller variables directly.
3. Design outputs for the confirmed address and the cancel/invalid branches.
4. Decide whether any data genuinely needs to be shared in `conversationScope`; document read/write permissions.
5. Ensure cancelling the subflow does not alter official data in the parent flow.
6. Write tests invoking the subflow from checkout and profile, testing missing inputs, cancellation, and two concurrent executions within the same `HttpSession`.
7. Try renaming one output and observe which tests catch callers that have not been updated.

**Completion criteria:** the subflow no longer relies on checkout-specific variables; all required data is expressed through inputs; results are returned via outputs and events; both parent flows can invoke the subflow with the same contract; and tests prove execution data does not bleed across runs.

## Conclusion

A subflow is truly reusable only when it explicitly declares the data it requires and the results it returns. `flowScope` belongs to each flow session; `conversationScope` can be shared within an execution but must be used intentionally; `HttpSession` is broader and unsuitable as a private channel between caller and subflow. Using explicit inputs/outputs, clear end events, clear data ownership, and multi-caller tests eliminates implicit dependencies, keeps flows decoupled, and makes future changes easier to control.
