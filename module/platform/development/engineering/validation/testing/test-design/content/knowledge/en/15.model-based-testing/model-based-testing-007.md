# Cross-Checking Models Against Requirements Instead of Assuming Models Are Always Right

## Objectives and Scope

Model-Based Testing (MBT) uses a behavioral model to describe how a system is expected to respond to inputs, events, states, or conditions. From the model, teams can systematically derive scenarios, data, and test cases. However, a model is also a human-created artifact. It may omit rules, misinterpret requirements, skip exceptions, rely on unconfirmed assumptions, or become outdated after business changes.

Consequently, a test suite generated from a model does not automatically prove the system is right. If the model is flawed, tests may run cleanly against the model while confirming buggy behavior. For MBT to yield meaningful coverage, teams must check both directions: whether the model is structurally and logically consistent, and whether it accurately reflects approved requirements and business rules.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on cross-checking models against authoritative requirement sources. Testers need to spot omitted requirements, misinterpreted rules, unsupported transitions, incomplete guards, unnecessary states, and unconfirmed assumptions. Cross-checking must produce evidence, resolution decisions, and traceability links to test cases.

After this lesson, learners can:

- Explain why a model must be checked before being used as an oracle or test generator.
- Distinguish model verification from model validation.
- Identify authoritative requirement sources and active versions.
- Trace requirements to states, transitions, guards, actions, and test cases.
- Trace backward from each model element to supporting requirements.
- Detect missing rules, extra transitions, flawed guards, and ambiguous conditions.
- Cross-check main flows, exception flows, bounds, permissions, timeouts, and side effects.
- Use walkthroughs, state-transition tables, simulation, and graph analysis to detect discrepancies.
- Classify, log, and resolve disagreements among requirements, models, and actual behavior.
- Determine impact when requirements or models change.
- Use only reviewed and approved models as the basis for test generation within appropriate scope.

## 1. Why Must You Never Assume a Model Is Always Right?

Models simplify complex systems. While simplifying, designers must choose states, events, conditions, actions, and detail levels. Those choices can lose information or introduce interpretations unconfirmed by the business.

For example, a requirement states:

"Customers can cancel an order before it is handed over to the carrier."

A model might interpret this as:

- Orders in `CREATED` can be cancelled.
- Orders in `PAID` can be cancelled.
- Orders in `PACKING` can be cancelled.
- Orders in `SHIPPED` cannot be cancelled.

Yet the model might overlook questions like:

- Can a paid but not-yet-packed order be cancelled?
- If a shipping label has been created yet the carrier has not picked up the package, can it be cancelled?
- If a customer requests cancellation simultaneously with handover, which condition wins?
- When cancelling a paid order, does the system auto-refund or create a refund request?
- If there are multiple items and only part has shipped, what rule applies?

A model can look plausible without sufficient justification. States or transitions added by designer inference must be flagged as assumptions and confirmed.

### 1.1. A Model Is a Testable Hypothesis

A model can be viewed as a structured expression of the current understanding of requirements. It must be grounded in:

- Approved requirements.
- Acceptance criteria.
- Business rules and policies.
- API or UI contracts.
- Regulatory or internal control rules where applicable.
- Decisions confirmed by the business owner.
- Current behavior confirmed as baseline if requirements permit using it as reference.

A model does not become a source of truth merely because it has been drawn, run through tooling, or used to generate many test cases.

### 1.2. Tests Can Pass per the Model Yet Fail per Requirements

Suppose requirements state that a cancelled order must never transition to `PAID`. Yet the model has the transition:

`PENDING_PAYMENT + payment_success → PAID`

and omits the case where the order is cancelled while a payment callback arrives late. Tests generated from the model can verify normal payment success, reach 100% coverage over declared transitions, and still miss the bug where a post-cancel callback arrives.

This is a defect in the model or model scope. Generating more tests from the same model will not fix that gap.

### 1.3. Two Questions Must Be Answered Separately

When reviewing a model, always ask:

1. **Is the model internally consistent and well-formed?** E.g., no unintended unreachable states, no conflicting transitions, guards and actions clearly defined.
2. **Does the model match requirements?** Every critical rule is represented, no ungrounded behavior was invented, and all assumptions are confirmed.

The first question checks the model's internal quality. The second checks alignment with requirement sources.

## 2. Distinguishing Model Verification and Model Validation

These two activities are related but have different goals.

- **Model verification:** checks whether the model is constructed properly per selected conventions, structure, and logic.
- **Model validation:** checks whether the model accurately reflects business needs and system rules.

A model can pass verification yet fail validation. For instance, a diagram has no syntax errors, all states are reachable, and all transitions have complete fields, yet the model allows Guest users to perform an Admin-only action.

### 2.1. Comparing the Two Activities

| Aspect | Verification | Validation |
|---|---|---|
| Core question | Is the model built correctly per conventions and defined logic? | Does the model describe the right requirements and business rules? |
| Comparison target | Structural rules, modeling conventions, internal consistency | Requirements, policies, acceptance criteria, business decisions |
| Example | Target state exists; guard syntax is valid | Only Admin can approve; cancelled orders cannot ship |
| Participants | Tester, modeler, developer, technical reviewer | BA, Product Owner, domain expert, tester, developer |
| Outcome | Internal structural or logic defects detected | Discrepancies between model and business needs detected |
| Evidence | Model-checking report, graph analysis, simulation output | Traceability matrix, walkthrough minutes, business decisions |

Verification and validation do not replace each other. A model must pass both before serving as the basis for test generation in its target scope.

### 2.2. Example

Approved requirements:

- Locked accounts cannot log in.
- Admins can unlock accounts.
- Members have no permission to unlock accounts.

The model has states `ACTIVE` and `LOCKED`, with transitions:

- `ACTIVE + failed_login_limit → LOCKED`.
- `LOCKED + unlock → ACTIVE`.

Verification confirms that the states exist, transitions have valid sources and targets, and no edges are malformed.

Validation checks whether the `unlock` guard restricts the caller to Admin. If the model merely says `LOCKED + unlock → ACTIVE` without a permission condition, it may be structurally consistent yet missing a critical business rule.

### 2.3. Distinguishing Model Defects from Implementation Defects

When a test finds an outcome differing from the model, do not immediately conclude the implementation is wrong. Compare all three:

- Approved requirements.
- The model used to generate tests.
- Actual system behavior.

There are three primary possibilities:

1. Model is wrong; implementation matches requirements.
2. Model is right; implementation is wrong.
3. Requirements are unclear or conflicting, so no conclusion is possible yet.

Do not edit tests to force actual outcomes to match an unconfirmed model.

## 3. Identifying Authoritative Requirement Sources

Cross-checking is trustworthy only when the authoritative source is clear. A project may have multiple documents describing the same rule at different versions or approval levels.

### 3.1. Source Precedence and Status

Do not impose one universal precedence order on every project. Follow the organization's requirement-management process to identify authoritative sources.

Information to record:

- Requirement ID or Rule ID.
- Original text or link to source.
- Version and effective date.
- Approval status.
- Responsible owner or confirmer role.
- Applicability scope.
- Superseded or deprecated requirements.
- Links to change decisions if any.

Draft documents, meeting notes, or unconfirmed discussions can spark questions, but should not be treated directly as final oracles.

### 3.2. When Sources Conflict

Example:

- Requirement A states users can cancel orders before delivery.
- Policy B states paid orders cannot be cancelled directly.
- Acceptance criterion C states users can request cancellation and the system creates a refund request.

The three statements might describe different parts of one workflow or genuinely conflict. Testers must log the conflict, identify the decision owner, and temporarily flag the affected model section.

Do not pick whichever source is easiest or invent an interpretation to finish the diagram. Until confirmed, do not use disputed transitions as pass/fail oracles.

### 3.3. Breaking Requirements into Checkable Rules

A single requirement sentence often packs multiple conditions. Split it into atomic rules so they can link to the model.

Example:

"Customers may cancel orders not yet handed over to the carrier; if already paid, the system creates a refund request."

Can be split into:

- `REQ-CAN-01`: Customers can request cancellation when the order has not yet been handed over.
- `REQ-CAN-02`: Orders already handed over cannot be cancelled via the normal cancellation flow.
- `REQ-CAN-03`: If the order is paid and cancellation is accepted, the system creates a refund request.
- `REQ-CAN-04`: The system records the requester and cancellation timestamp.
- `REQ-CAN-05`: Cancelled orders must not continue along the normal delivery flow.

These IDs are examples. In real projects, use actual IDs from the requirement management system.

## 4. Bidirectional Traceability Between Requirements and Model

Bidirectional traceability answers two questions:

- Where is each important requirement represented in the model?
- Which requirement justifies each state, transition, guard, or action in the model?

Tracing only from requirements to the model is insufficient. If the model contains a transition with no requirement source, it may be invented behavior or an unapproved assumption.

### 4.1. Model Elements Requiring Traceability

Depending on model type, traceable elements include:

- States.
- Events or operations.
- Transitions.
- Guards or conditions.
- Actions and side effects.
- Invariants.
- Deadlines, limits, and data variables.
- Error or exception branches.
- Initial and terminal states.

Not every state needs its own dedicated requirement. A state can be inferred from several rules, provided the derivation rationale is recorded.

### 4.2. Requirements-to-Model Matrix

Example for an order workflow:

| Requirement ID | Confirmed Rule | Model Element | Trace Level |
|---|---|---|---|
| `REQ-ORD-01` | New orders are created in pending-payment state | `ST-CREATED`, `TR-01` | Full |
| `REQ-PAY-02` | Valid payment moves order to `PAID` | `TR-03`, guard `G-PAY-01` | Full |
| `REQ-CAN-01` | Cancellable before handover | `TR-05`, guard `G-CAN-01` | Partial |
| `REQ-CAN-03` | Accepted cancel of paid order creates refund request | `ACT-REFUND-01` | Missing target state link |
| `REQ-DEL-04` | Handed-over order cannot be cancelled normally | None | Not represented |

Levels you can use:

- **Full:** rule and needed conditions are clearly represented.
- **Partial:** model element exists yet lacks conditions, actions, or branches.
- **Not represented:** no corresponding model element found.
- **Pending confirmation:** requirement unclear or sources conflict.

### 4.3. Model-to-Requirements Matrix

| Model ID | Model Element | Source Requirement | Assessment |
|---|---|---|---|
| `ST-01` | `CREATED` | `REQ-ORD-01` | Supported |
| `ST-02` | `PENDING_PAYMENT` | `REQ-ORD-01` | Supported |
| `TR-03` | `PENDING_PAYMENT → PAID` | `REQ-PAY-02` | Supported |
| `TR-08` | `CANCELLED → PENDING_PAYMENT` | None found | Unsupported transition |
| `G-04` | `attempts < 5` | No limit rule found | Assumption needing confirmation |

This matrix exposes extra or weakly supported model elements. If a transition lacks a direct requirement, it may be a necessary consequence of another rule; record the rationale and approver.

### 4.4. Evaluating Traceability Coverage

You can report separately:

\[
RequirementModelCoverage =
\frac{\text{In-scope requirements fully represented by the model}}
{\text{Total in-scope requirements}}
\times 100\%
\]

\[
ModelRequirementTraceability =
\frac{\text{Model elements with approved sources or decisions}}
{\text{Total model elements requiring traceability}}
\times 100\%
\]

These two metrics measure opposite directions. A high percentage of requirements modeled does not prove the model lacks extra transitions. A high percentage of sourced model elements does not prove all requirements are represented. Do not combine them into one number.

The denominator must be clearly defined: count only in-scope requirements and model elements requiring traceability. Out-of-scope or superseded items must be classified explicitly instead of silently dropped from reports.

## 5. Cross-Checking Requirements Against State Models

For state models, cross-checking must inspect not only state names, but also events, conditions, actions, and outcomes.

### 5.1. Cross-Checking States

For each state, ask:

- Is this state supported by a requirement or rule?
- Is its definition distinct from other states?
- Are entry conditions accurate?
- Are there observable data or behaviors to identify this state?
- Can the state be reached via a valid sequence?
- Is any state missing compared to the business lifecycle?
- Are terminal states properly scoped?

Generic state names like `FAILED`, `CLOSED`, or `DONE` are often too vague. Clarify which step failed, why it closed, and which business step completed.

### 5.2. Cross-Checking Transitions

For each transition, ask:

- Do requirements permit the triggering event?
- Is the source state right?
- Is the target state right?
- Does the guard capture all required conditions?
- Are boundary conditions clearly specified?
- Is any transition missing when conditions are not met?
- Are actions and side effects right?
- Could duplicate or late events cause a wrong transition?

### 5.3. Cross-Checking Invalid Transitions

Do not check only arrows drawn in the diagram. Check events the model forbids as well.

For example, if an order is already `CANCELLED`, the model has no `payment_success` transition. That could mean the callback must be rejected, logged for reconciliation, or trigger an exception flow. A missing arrow does not automatically specify exact behavior.

Cross-checking requirements must clarify what the system must do upon receiving that event. If requirements are silent, record a gap instead of interpreting the diagram's silence as "ignore."

### 5.4. Cross-Checking Guards and Boundary Conditions

Guards must be stated precisely:

- `amount == orderAmount` or `amount >= orderAmount`?
- Current time `< deadline` or `<= deadline`?
- Attempt count `< maxAttempts` or `<= maxAttempts`?
- Role is Admin, or Admin with a specific permission?
- Order not handed over, or shipping status equals a specific value?

Operators, units, timezones, precision, and null handling can change outcomes. When requirements use vague words like "before deadline," "sufficient quantity," or "confirmed," request testable definitions.

## 6. Cross-Checking Different Model Types

Not every model is a state diagram. Cross-checking methods depend on model type.

| Model Type | Elements to Cross-Check | Core Questions |
|---|---|---|
| State transition model | State, event, guard, action, transition | Do all states and transitions match the lifecycle? |
| Decision table | Conditions, condition combinations, actions | Are any rule combinations missing or extra? |
| Activity / workflow model | Steps, branches, parallel flows, end points | Do ordering and branches match the workflow? |
| Sequence model | Actors, messages, call order, responses | Do component interactions match contracts? |
| Data model | Entities, fields, relationships, constraints | Do data and constraints reflect requirements? |
| Rule model | Conditions, expressions, outcomes | Are rule logic and precedence right? |
| Use case model | Actors, goals, main flow, alternative flows | Are goals and exception flows complete? |

For example, a decision table can cover every condition combination while still having the wrong action in one column relative to requirements. A sequence diagram may get the call order right yet omit an error response. Each model type needs its own cross-check criteria.

### 6.1. Cross-Checking Decision Tables

For decision tables, verify:

- Every condition has a requirement source.
- Yes/No values or value domains are clearly defined.
- Valid and invalid condition combinations are classified properly.
- Every important rule has an action.
- No two overlapping rules yield conflicting outcomes.
- No handleable combination is left blank.
- Precedence is defined if multiple rules can match.

### 6.2. Cross-Checking Workflow or Activity Models

Verify:

- Start and end points.
- Mandatory steps.
- Conditional branches.
- Error and recovery flows.
- Parallel steps and synchronization conditions.
- Responsible roles.
- Conditions for advancing to the next step.
- Steps that can be skipped or repeated.

### 6.3. Cross-Checking Sequence Models

Verify:

- Participating actors and components.
- Messages and API operations.
- Request/response ordering.
- Timeout or retry conditions.
- Error codes and responses.
- Transaction boundaries.
- Idempotency.
- Duplicate or out-of-order messages.

## 7. Methods for Detecting Discrepancies

Do not merely read a diagram once and approve it. Combine multiple review techniques to uncover different defect classes.

### 7.1. Requirement-by-Requirement Walkthrough

Pick a requirement, trace across related model elements, and simulate a concrete scenario.

Example:

- Requirement: paid orders can be cancelled if not yet handed over.
- Precondition: order in `PAID`, not handed over.
- Event: customer requests cancellation.
- Guard: valid customer permission, shipping state not handed over.
- Action: record cancellation and create refund request.
- Target state: per approved cancel/refund workflow.

Ask at each step whether the model expresses everything needed. If not, log the gap instead of adding ad-hoc transitions during the review.

### 7.2. Scenario-Based Walkthrough

Besides starting from requirements, choose scenarios from user or system perspectives:

- Normal happy path.
- User cancels midway.
- External service returns error.
- Timeout followed by late callback.
- Duplicate events.
- Insufficient permissions.
- Boundary-adjacent data.
- Step fails after a prior step created side effects.
- Two competing operations on the same resource.

Walking from scenarios exposes requirements not yet broken into rules.

### 7.3. Event–State Matrix

List every important state and event. In each cell, mark one of:

- Valid with transition.
- Not allowed.
- No-op or keep state.
- Not applicable.
- Needs exception handling.
- Not yet specified.

Cells marked "not yet specified" are leads for clarification. Never turn blank cells into "not allowed" automatically.

### 7.4. Reachability and Dead-End Analysis

Use graph analysis or a model checker to find:

- Unreachable states.
- States with no exits yet not defined as terminal.
- Transitions impossible due to conflicting guards.
- Loops lacking termination conditions.
- Terminal states with abnormal outgoing transitions.
- Invariants that can be violated along some event sequence.

Analysis results only tell you what holds in the encoded model. An unreachable state may be a model defect, or a reserved/external-only state. Check requirements before deciding.

### 7.5. Simulation and Sequence Generation

Run simulations or generate event sequences from the model to inspect paths. Compare each sequence with requirement scenarios:

- Can this sequence occur in business operations?
- Is any mandatory step missing?
- Are unrequired events allowed?
- Is the final state appropriate?
- Do actions fire the exact intended number of times?

Simulation tests consistency and explores paths. It does not prove alignment with requirements unless requirement sources are part of the comparison.

### 7.6. Independent Review

Model creators tend to see what they intended to express. An independent reviewer can spot:

- Unstated assumptions.
- Ambiguous terms.
- Redundant or overlapping states.
- Extra transitions.
- Omitted exception branches.
- Undescribed side effects.

For critical rules, involve business representatives to validate semantics rather than having only the modeler self-approve.

## 8. Hands-On Example: Cross-Checking an Order Cancellation Model

The following example illustrates finding discrepancies between requirements and a model. IDs, states, and rules are hypothetical data for learning the method; real projects must use approved requirements.

### 8.1. Source Requirements

Suppose the confirmed requirements are:

| Requirement ID | Content |
|---|---|
| `REQ-ORD-01` | New orders are created in `PENDING_PAYMENT`. |
| `REQ-PAY-02` | Valid payment while pending moves the order to `PAID`. |
| `REQ-CAN-03` | Customers can request cancellation when the order is not yet handed over to the carrier. |
| `REQ-CAN-04` | If the order is paid and cancellation is accepted, the system creates a refund request. |
| `REQ-DEL-05` | Orders already handed over to the carrier cannot be cancelled via normal flow. |
| `REQ-EVT-06` | Duplicate payment callbacks must not record payment multiple times. |
| `REQ-AUD-07` | The system stores requester and cancellation timestamp. |

These requirements do not specify how a payment-success callback arriving after the order was cancelled should be handled. That is an underspecified point to record for the business owner.

### 8.2. Initial Model Under Review

Suppose the current model contains:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: payment_success
    PENDING_PAYMENT --> CANCELLED: cancel_order
    PAID --> CANCELLED: cancel_order
    CANCELLED --> PENDING_PAYMENT: payment_success
~~~

This model executes and has no syntax errors. Yet when cross-checked against requirements:

- `PENDING_PAYMENT → PAID` lacks a callback-verification guard.
- `PAID → CANCELLED` lacks the not-handed-over condition.
- `PAID → CANCELLED` omits the action creating a refund request.
- `CANCELLED → PENDING_PAYMENT` has no basis and contradicts typical semantics for cancelled orders; ask rather than assume.
- No condition blocks cancellation after handover.
- Cancellation audit data is missing.
- Duplicate callback handling is missing.
- Late callback after cancellation has no rule.

### 8.3. Cross-Check Matrix

| Requirement | Current Model | Discrepancy | Action |
|---|---|---|---|
| `REQ-ORD-01` | Initial state `PENDING_PAYMENT` | None | Keep |
| `REQ-PAY-02` | Transition to `PAID` exists, lacks guard | Missing verification condition | Add guard per payment contract |
| `REQ-CAN-03` | Cancel transitions from `PENDING_PAYMENT` and `PAID` | Missing not-handed-over condition | Add shipping-status guard |
| `REQ-CAN-04` | `PAID → CANCELLED` lacks refund action | Missing side effect | Add action to create refund request |
| `REQ-DEL-05` | No handover guard | Missing blocking rule | Add rejection branch or approved behavior |
| `REQ-EVT-06` | No duplicate callback handling | Missing idempotent behavior | Add duplicate-event handling |
| `REQ-AUD-07` | No audit action | Missing business evidence | Add requester and timestamp |
| No requirement yet | `CANCELLED → PENDING_PAYMENT` | Unsupported transition | Flag assumption; confirm or remove |
| No requirement yet | Success callback arriving after cancel | Specification gap | Request business decision |

### 8.4. Confirmed Updated Model

After the business owner confirms guards and exception rules, the model can be updated. The example below assumes:

- Orders not yet handed over can be cancelled.
- If paid, accepted cancellation creates a refund request.
- Duplicate callbacks are handled idempotently.
- Handed-over orders cannot be cancelled via normal flow.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: payment_success [verified]
    PENDING_PAYMENT --> CANCELLED: cancel_order [not handed over] / record_cancellation_audit
    PAID --> CANCELLED: cancel_order [not handed over] / record_cancellation_audit + create_refund_request
    PAID --> PAID: cancel_order [handed over] / reject
    PAID --> PAID: duplicate_payment_callback [idempotent]
~~~

This model still needs to represent or link to delivery status if handover state lives in an independent state machine. The `not handed over` guard must trace to the authoritative shipping data source. Rules for late payment-success callbacks after cancellation and duplicate cancel requests are not in the source requirements yet; thus they remain open clarification points rather than standard transitions.

### 8.5. Post-Cross-Check Test Cases

| Test ID | Initial State | Event / Condition | Expected Result | Requirement |
|---|---|---|---|---|
| `TC-CAN-01` | `PENDING_PAYMENT` | Cancel before handover | Order moves to `CANCELLED`, audit saved | `REQ-CAN-03`, `REQ-AUD-07` |
| `TC-CAN-02` | `PAID` | Cancel before handover | Order moves to `CANCELLED`, one refund request created | `REQ-CAN-03`, `REQ-CAN-04` |
| `TC-CAN-03` | `PAID` | Cancel after handover | Rejected per normal cancellation flow | `REQ-DEL-05` |
| `TC-CAN-04` | `PAID` | Duplicate payment callback | Stays `PAID`, no second payment recorded | `REQ-EVT-06` |
| `TC-CAN-05` | `CANCELLED` | Late payment callback | Handled per approved reconciliation decision | Requirement to be added |
| `TC-CAN-06` | `CANCELLED` | Duplicate cancel request | No duplicate audit or refund request outside policy | Idempotency rule to confirm |

`TC-CAN-05` and `TC-CAN-06` should not yet count as official pass/fail tests without an approved oracle. Keep them pending clarification so gaps are not forgotten.

## 9. Taxonomy of Discrepancies Between Requirements and Models

Using a consistent taxonomy speeds up team communication and resolution.

| Discrepancy Type | Description | Example |
|---|---|---|
| Missing requirement mapping | Requirement lacks a corresponding model element | Timeout not modeled |
| Missing condition | Transition exists yet lacks a guard | Allows cancellation without checking handover |
| Missing action | Target state right yet lacks side effect | Cancelling paid order creates no refund |
| Incorrect transition | Wrong source or target | Cancelled order can return to pending payment |
| Extra transition | Model permits unsupported behavior | Member can approve |
| Incorrect guard | Condition has wrong operator, data, or permission | Allows retry when attempts equal limit |
| Incorrect state meaning | Ambiguous or overlapping state | `CLOSED` means both cancelled and completed |
| Missing negative behavior | Does not describe forbidden-event handling | Receiving callback after terminal state |
| Missing timing rule | Lacks timeout, deadline, or ordering | Unclear how callback right at deadline behaves |
| Missing invariant | Fails to protect always-true condition | One transaction charged twice |
| Ambiguous source | Requirement vague or conflicting | Two docs define different deadlines |
| Stale model | Model not updated for new requirements | New flow has refunds yet old model lacks it |

Not every discrepancy is an implementation bug. Classify first to decide whether to fix the model, clarify requirements, or open a system defect.

## 10. Handling Assumptions and Unclear Requirements

Models often require assumptions to move design forward. The problem is not having assumptions, but leaving them hidden or treating them like approved rules.

### 10.1. Recording Assumptions

Each assumption needs:

- Assumption ID.
- Assumption content.
- Why the assumption is needed.
- Affected model elements.
- Risk if the assumption is wrong.
- Owner responsible for confirmation.
- Status: Open, Confirmed, Rejected, or Superseded.
- Decision and confirmation date.

Example:

| Assumption ID | Assumption | Impact | Status |
|---|---|---|---|
| `ASM-01` | Callbacks arriving after cancellation enter reconciliation | `TR-LATE-01` | Open |
| `ASM-02` | Cancelling a paid order creates a refund request | `ACT-REFUND-01` | Confirmed |
| `ASM-03` | Duplicate cancel requests create no new side effects | `TR-CANCEL-DUP` | Open |

Only confirmed assumptions may serve as official oracles. Open assumptions can support exploration but must be flagged in test artifacts.

### 10.2. Good Clarification Questions

Questions should state the conditions and outcomes needing a decision:

- If a success callback arrives after order cancellation, should the system reconcile, refund, or reject?
- Is handover time defined at label creation or carrier pickup confirmation?
- Does cancelling a paid order create a refund request automatically or require approval?
- When cancel and handover requests occur simultaneously, which timestamp or transaction decides?
- Is retry allowed when attempt count equals the maximum limit?

Avoid broad questions like "how does this flow work?" because they rarely yield testable decisions.

### 10.3. Pending-Clarification Status

When no decision exists yet:

- Mark affected model elements `TBD` or `Pending clarification`.
- Do not use those elements as pass/fail oracles.
- Write exploratory test cases if observing current behavior is helpful.
- Link questions to requirement and model IDs.
- Track the decision owner and response due date.
- Update the model, tests, and traceability once decided.

Do not delete a question merely because tests were generated or a behavior already appears in the implementation.

## 11. Using the Model to Generate Tests After Cross-Checking

Once the model is reviewed and confirmed, it can generate tests. Still, each test must link to an independent requirement source.

### 11.1. Controlled Test Generation Process

1. Select the approved model version.
2. Define in-scope states, transitions, guards, and actions.
3. Select coverage criteria: state, transition, transition pair, path, or guard.
4. Generate sequences and test data from the model.
5. Attach requirement IDs and model element IDs to each test.
6. Derive expected results from requirements or approved oracles.
7. Review generated tests to catch invalid assumptions or infeasible paths.
8. Add requirement-based tests for unmodeled areas.
9. Report model coverage and requirement coverage separately.
10. Execute and classify discrepancies across model, requirement, and implementation.

### 11.2. Never Use Model Output as the Sole Oracle

If tests are generated from a model and expected results come solely from that same model, a self-validating loop forms: the model says A, tests expect A, the system returns A, tests pass. Yet if requirements actually specify B, the entire process is wrong.

Therefore, expected results must be checked against authoritative requirements or independent oracles. For model-based tests, also store:

- Model version.
- Model element or transition ID.
- Requirement ID.
- Test generation rule.
- Expected result source.
- Applied assumptions or constraints.

### 11.3. Model-Based and Requirement-Based Tests Complement Each Other

| Test Design Source | Objective | Example |
|---|---|---|
| Model-based | Cover states, transitions, and sequences | All valid payment transitions |
| Requirement-based | Verify each stated rule | Right to cancel before handover |
| Risk-based | Prioritize high-impact scenarios | Late callback after cancellation |
| Exploratory | Uncover gaps or unexpected behavior | Two competing events |
| Regression | Keep evidence for past defects | Double charge from duplicate webhook |

Do not force every requirement into a model if the representation does not fit. Separate requirement-based or risk-based tests can be kept and linked to the model at the appropriate level.

## 12. Checking Model Completeness and Consistency

Beyond content cross-checking, inspect model structure.

### 12.1. Checking Completeness

- Each in-scope requirement links to a model element or has an exclusion rationale.
- Every necessary state has a definition.
- Main and exception events are considered.
- Guards include complete conditions.
- Critical side effects are described.
- Terminal states and post-terminal behavior are clear.
- Error, timeout, and retry branches are evaluated.
- Data variables have domains and bounds.
- Unclear items are recorded.

### 12.2. Checking Consistency

- The same state does not have two conflicting definitions.
- One transition does not yield two different target states under identical conditions.
- Guards do not contradict themselves or accidentally become unsatisfiable.
- Actions do not violate invariants.
- Terminal states do not accept normal transitions outside confirmed rules.
- Individual state models do not conflict with payment or shipping models.
- Diagrams, tables, and docs describe the same version.
- Element names and IDs are used consistently across tests.

### 12.3. Checking Reachability

An unreachable state can indicate:

- A missing transition.
- An overly strict guard.
- A wrong initial state.
- An unmodeled event.
- A reserved state outside scope.
- A misinterpreted requirement.

Do not automatically delete an unreachable state. Determine whether that state is required or merely a model assumption.

### 12.4. Checking States Without Exits

A state with no outgoing transitions may be a valid terminal state. If not terminal, ask:

- Is a continuation event missing?
- Is a timeout or recovery missing?
- Could an object get stuck permanently?
- Is that state only an internal intermediate state?
- Does an external process handle continuation?

Graph analysis results must be interpreted in business terms, not solely by edge counts.

## 13. Managing Discrepancies and Model Changes

When discrepancies emerge, follow a process to update the right artifact and preserve decision history.

### 13.1. Classifying Where to Fix

| Finding | Appropriate Action |
|---|---|
| Clear requirements, model missing or wrong | Fix model and update traceability |
| Model matches requirements, implementation wrong | Open defect against implementation |
| Requirements ambiguous or conflicting | Create clarification item, hold off on oracle |
| Model has unsupported element | Confirm assumption, add source, or remove |
| New requirement changes behavior | Assess impact, update model and tests |
| Generated test mismatches model version | Inspect generator, config, and test artifacts |

Do not change the model just to make current tests pass. Do not change expected results merely to match implementation without a requirement decision.

### 13.2. Impact Assessment When Requirements Change

When a requirement changes, trace links to:

- Affected states or transitions.
- Related guards and actions.
- Other dependent models.
- Generated test cases.
- Regression tests.
- Data setup and automation.
- Coverage reports.
- Related documents or decisions.

For instance, if retry limit changes from 3 to 5, update guards, tests just below/at/above the limit, retry sequences, coverage reports, and all dependent tests.

### 13.3. Versioning

Version separately or maintain version links among:

- Requirement baseline.
- Model artifact.
- Test design.
- Test data.
- Test generation configuration.
- Execution results.

Each test run must know which model version and requirement baseline produced it. Otherwise, passing results from an older version may be mistaken for evidence supporting a new requirement.

### 13.4. Recording Decisions

A model-update decision should record:

- Discrepancy found.
- Source requirement.
- Affected model elements.
- Model before and after.
- Confirmer.
- Rationale for change.
- Test cases to add, edit, or retire.
- Coverage before and after.
- Effective version.

This history helps reviewers understand why a path was added or removed and prevents rehashing old debates.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating the model as source of truth | Generated tests may validate buggy behavior | Cross-check model against approved requirements |
| Checking only syntax and structure | Model is formally valid yet business-wrong | Perform both verification and validation |
| Tracing only requirements to model | Misses invented transitions or guards | Use bidirectional traceability |
| Using draft docs as oracles | Unstable test conclusions | Identify authoritative sources and versions |
| Ignoring invalid transitions | Misses forbidden behaviors | Review disallowed events in every state |
| Not checking guards | Model accepts wrong permissions, limits, or conditions | Split and verify each guard condition |
| Checking only target states | Misses side effects or violated invariants | Verify actions, data, and side effects |
| Treating blank cells as Not Allowed | Turns missing specs into implicit rules | Distinguish Not Allowed, N/A, No-op, and TBD |
| Keeping assumptions unmarked | Assumptions get treated as requirements | Track assumptions and confirmers |
| Using model output as sole oracle | Creates self-validating loop | Cross-check expected results against independent sources |
| Deleting unreachable states immediately | May delete reserved or out-of-scope states | Investigate source and scope before editing |
| Failing to update tests after model changes | Tests and model drift out of sync | Perform impact analysis and versioning |
| Reporting a single coverage figure | Hides gaps in one trace direction | Report requirement-to-model and model-to-requirement separately |

## 15. Practical Process from Requirements to Confirmed Model

Apply the following sequence:

1. **Lock sources:** identify requirement baseline, version, and authoritative owners.
2. **Split rules:** turn requirement statements into atomic rules with IDs.
3. **Define model scope:** objects, flows, exceptions, and out-of-scope parts.
4. **Read current model:** list states, transitions, guards, actions, and data variables.
5. **Build bidirectional traceability:** requirement-to-model and model-to-requirement.
6. **Requirement walkthrough:** trace every rule through the model.
7. **Scenario walkthrough:** check happy paths, errors, timeouts, retries, and duplicates.
8. **Review negative transitions:** identify forbidden and unclear behaviors.
9. **Check structure:** consistency, reachability, terminal states, and invariants.
10. **Log discrepancies:** classify as missing, extra, incorrect, ambiguous, or stale.
11. **Confirm assumptions:** route questions to the right business owners.
12. **Update model:** modify only based on justified decisions.
13. **Re-review:** check both directions and cross-check related views.
14. **Approve version:** declare the model version ready for test generation.
15. **Generate and trace tests:** link model elements, requirements, and expected results.
16. **Evaluate coverage:** report model coverage, requirement coverage, and execution outcomes separately.

## 16. Practical Templates

### 16.1. Requirement-to-Model Matrix Template

| Requirement ID | Requirement Summary | Model Element ID | Coverage | Evidence / Comment |
|---|---|---|---|---|
| `REQ-001` | Business rule 1 | `ST-01`, `TR-01` | Full / Partial / Missing | Evidence or gap |
| `REQ-002` | Business rule 2 | `G-02`, `ACT-02` | Full / Partial / Missing | Evidence or gap |

### 16.2. Model-to-Requirement Matrix Template

| Model Element ID | Element Type | Requirement / Decision ID | Rationale | Approval |
|---|---|---|---|---|
| `ST-01` | State | `REQ-001` | Required state | Approved |
| `TR-02` | Transition | `DEC-004` | Consequence of confirmed rule | Approved |
| `G-03` | Guard | `ASM-002` | Assumption awaiting confirmation | Pending |

### 16.3. Discrepancy Log Template

| Field | Content |
|---|---|
| Discrepancy ID | `MD-001` |
| Requirement ID | `REQ-001` |
| Model element ID | `TR-03` |
| Type | Missing condition / Extra transition / Incorrect action |
| Description | Reproducible description of discrepancy |
| Impact | Effect on behavior or coverage |
| Decision owner | Role responsible for confirmation |
| Resolution | Fix model / fix requirement / open defect / pending clarification |
| Status | Open / Confirmed / Resolved / Deferred |
| Evidence | Links to requirements, diagrams, tables, and related tests |

### 16.4. Test Case Template with Independent Oracle Source

| Field | Content |
|---|---|
| Test Case ID | `TC-MBT-001` |
| Requirement ID | `REQ-001` |
| Model version | `MODEL-v1.2` |
| Model element ID | `TR-01` |
| Initial state | `STATE_A` |
| Event / Input | `EVENT_X` |
| Guard data | Data testing the condition |
| Expected result | Outcome taken from approved requirement |
| Oracle source | Requirement ID, version, acceptance criterion |
| Generated by | Generator / Manual |
| Assumption | Assumption ID or None |
| Evidence | Response, state, records, and side effects |

### 16.5. Model Review Record Template

| Item | Result | Notes |
|---|---|---|
| Requirement baseline | Approved / Pending | Source version |
| Requirement-to-model trace | Full / Partial / Gap | Missing requirements |
| Model-to-requirement trace | Full / Partial / Unjustified | Unsupported elements |
| Internal consistency | Pass / Fail | Structural and logic errors |
| Scenario walkthrough | Pass / Gap | Unrepresented scenarios |
| Negative behavior | Pass / Gap / TBD | Forbidden events or exceptions |
| Assumptions | Closed / Open | Unconfirmed assumptions |
| Model version | Version ID | Reviewed version |
| Approval | Approved / Rework / Conditional | Approver and scope |

## 17. Checklist Before Using a Model to Generate Tests

- [ ] Requirement sources and active versions are identified.
- [ ] Key rules are broken into requirements or rules with IDs.
- [ ] Model scope and out-of-scope parts are clearly stated.
- [ ] Every key state has a definition and justification.
- [ ] Every transition has a requirement source or approved decision.
- [ ] Guards, operators, units, and boundary conditions are clearly expressed.
- [ ] Actions and side effects are cross-checked against source rules.
- [ ] Traceability exists from requirements to model.
- [ ] Reverse traceability exists from model to requirements or decisions.
- [ ] Extra transitions or unconfirmed assumptions are flagged.
- [ ] Behavior for invalid, duplicate, late, and timeout events is considered.
- [ ] Model has no unresolved internal conflicts.
- [ ] Unreachable or exit-less states are investigated.
- [ ] Requirement and scenario walkthroughs have been conducted.
- [ ] Requirement-to-model and model-to-requirement ratios are reported separately if used.
- [ ] Test expected results have oracles from requirements or independent sources.
- [ ] Generated tests link to model version and requirement IDs.
- [ ] Open assumptions are not used as official oracles.
- [ ] Discrepancies and model-update decisions have history.
- [ ] Model version is approved before serving as the basis for test generation.

## Conclusion

A model is a tool for representing an understanding of a system, not self-sufficient proof that that understanding is right. Verification checks the model's consistency and structure; validation cross-checks the model against authoritative requirements and business rules. Both are necessary before using a model as the basis for test generation.

Bidirectional traceability reveals both omitted requirements and unsupported model elements. Requirement walkthroughs, scenario walkthroughs, negative transition analysis, simulation, and invariant checks expose gaps that model-only coverage metrics cannot see. When discrepancies or unclear assumptions arise, log and confirm them before finalizing oracles. Final test cases must trace to requirements, model versions, and independent expected-result sources.
