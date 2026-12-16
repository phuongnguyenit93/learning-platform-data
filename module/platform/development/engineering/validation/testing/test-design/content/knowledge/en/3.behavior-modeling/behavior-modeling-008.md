# Identifying Assumptions, Limitations, and Unmodeled Behavior

## Objectives and Scope

A behavior model describes how a system reacts to inputs, events, and state changes under defined conditions. A model is always a selective representation: it focuses on the behaviors needed to understand requirements and design tests, while omitting details that do not affect the objective under consideration. Therefore, a model is useful only when readers understand what it assumes, the limits of its applicability, and which behaviors remain undescribed.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, identifying assumptions, limitations, and unmodeled behavior helps turn models into test conditions and test cases with clear inputs, expected results, and traceability. If these points stay hidden, teams may design tests based on unconfirmed premises, miss crucial branches, or mistakenly believe the model covers the entire product.

After this lesson, learners can:

- Distinguish assumptions, limitations, dependencies, and unmodeled behavior.
- Define model boundaries by actors, events, states, data, timing, and external systems.
- Record assumptions with rationale, confidence level, owner for confirmation, and verification approach.
- Uncover undescribed behavior through error cases, state transitions, concurrency, and external interactions.
- Assess the impact of ambiguities on risk and test coverage.
- Convert assumptions, limitations, and gaps into questions, test conditions, and traceability links.

## 1. Why Clarify What the Model Leaves Unsaid?

A behavior model is an abstraction of a system. It typically describes actors, events, conditions, states, and outcomes important to a goal. No model can represent every implementation detail, every possible input, and every way users interact.

For example, an order model might describe the basic flow:

1. Customer creates an order.
2. System moves order to awaiting payment.
3. Payment gateway confirms transaction.
4. System moves order to paid.
5. Order moves to fulfillment and shipping.

This flow helps explain the happy path, yet leaves unanswered questions such as:

- If the payment gateway does not respond, what state is the order in?
- If the payment notification is sent twice, how does the system handle it?
- If the customer cancels the order at the same time the gateway confirms success, which outcome takes precedence?
- If the amount in the notification differs from the order amount, does the system accept it?
- If a new status code arrives from the provider, how does the system handle it?

If the team tacitly assumes these situations never happen, the test suite may skip substantial risk. If the team treats every unmodeled situation as a confirmed defect, they may invent unsubstantiated expectations. The proper approach is to explicitly document what is known, what is assumed, what limits are confirmed, and what still requires a decision.

This clarification serves three goals:

- **Correctness:** test cases reflect confirmed requirements and rules.
- **Intentional completeness:** the team knows which branches were examined, which were excluded from scope, and why.
- **Traceability:** when assumptions or limits change, the team can identify affected models and test cases.

## 2. Distinguishing Assumptions, Limitations, Dependencies, and Unmodeled Behavior

These concepts often appear together yet do not carry the same meaning.

| Concept | Meaning | Question to answer | Example |
|---|---|---|---|
| Assumption | Something temporarily treated as true to build the model or continue analysis, requiring basis or confirmation. | What are we treating as true despite lacking full proof? | Assuming the payment gateway sends a final notification for every transaction. |
| Limitation / boundary | Boundaries on scope, operating conditions, data, timing, or capability within which the modeled system or model applies. | Within what scope does the model hold and where does it stop? | The model covers payment via a single provider in the current version. |
| Dependency | Component, service, data, or stakeholder with which the behavior under examination must interact. | On whom or what does the behavior depend? | Payment status depends on responses from the payment gateway. |
| Unmodeled behavior | An event, condition, state, transition, or outcome not sufficiently described in the current model. | What else could happen that the model does not yet explain? | Receiving a duplicate payment notification after order cancellation is not described. |
| Business decision | Rule chosen by an authorized stakeholder that must be reflected in the model. | How has the organization decided the system must behave? | Once an order is cancelled, late payment notices must be routed to reconciliation. |

A limitation can be an intentional scope decision. For instance, the team models only the web ordering flow and has not covered the mobile app ordering flow yet. This is a boundary of the current model, not necessarily an oversight.

Conversely, if requirements state the system supports both web and mobile while the model covers only web, that is a gap to address. If it is not yet known whether the product supports mobile, that is an open point needing confirmation.

Assumptions do not equal facts either. An assumption can sound reasonable and still be wrong. Therefore, record its basis, confidence level, and verification method. Once an assumption is confirmed, promote it to an agreed rule, requirement, or dependency; do not leave it indefinitely as an assumption in documentation.

## 3. Defining the Boundaries of a Behavior Model

Before searching for gaps, determine which system the model describes, for which goal, and under which conditions. The clearer the boundaries, the more accurate the assessment of what lies outside the model.

### 3.1. System and actor boundaries

Determine:

- Which components belong to the system under test?
- Which components are external systems?
- Who initiates actions?
- Who or which component can send events to the system?
- Which component is responsible for deciding outcomes?

For example, when modeling payment, the sales app may be the system under examination; the payment gateway is an external system; customers and operations staff are actors. Specify boundaries clearly to know which responses are external inputs and which behaviors the system under test controls.

### 3.2. Functional boundaries

List modeled features and features outside the current target. Clearly state whether main flows, alternative flows, and exception flows are in scope.

For instance, an "order payment" model may include creating requests, receiving results, updating state, and handling duplicate notices. The refund process may be a separate model. If refunds affect the order state under study, describe at least the interface point or state explicitly that the dependency is out of scope.

### 3.3. Data and input boundaries

Identify supported data domains:

- Data types and formats.
- Minimum, maximum, and special values.
- Mandatory, optional, and auto-calculated fields.
- Precision levels, rounding rules, and measurement units.
- Missing, wrong-type, inconsistent, or stale data.
- Rules for duplicate data and identifiers.

For instance, if the model considers only integer amounts in VND, record how decimals, negative numbers, out-of-range values, and other currencies are handled. If no rule exists yet, do not invent behavior and treat it as a requirement.

### 3.4. Timing boundaries

A model may omit or simplify time, but must state explicitly when time affects outcomes.

Factors commonly needing review:

- Expiration of codes, sessions, or requests.
- Response timeouts.
- Late-arriving or out-of-order events.
- Resource reservation durations.
- Retry timing and intervals between attempts.
- Time zones, day rollovers, and scheduled clock changes.
- Eventual states of asynchronous processing.

For example, if an order awaits payment for a set duration and then auto-cancels, the model must depict the expiration event and resource-release outcome. Modeling only user-initiated cancellation misses a critical time trigger.

### 3.5. Load and concurrency boundaries

A simple model may assume operations occur sequentially. That assumption fails for features updating shared resources such as inventory, balances, limits, or reservations.

Clarify:

- How many concurrent requests can occur?
- Can two operations modify one object simultaneously?
- Does the system lock, reject, queue, or otherwise resolve conflicts?
- Do outcomes depend on event order?
- Are duplicate-processing protections guaranteed?

If these questions are unanswered, record them as gaps or assumptions needing confirmation. Do not use a sequential model to conclude that concurrent behavior has been tested.

### 3.6. Environment and operational boundaries

Behavior can vary by configuration, deployment environment, access permissions, service versions, or network conditions. Specify which environment the model applies to and which dependencies are simulated.

For example, integration tests may use a payment gateway sandbox. Results in a sandbox do not automatically prove compatibility with the real provider. Identify which contracts have been verified and what still needs checking in a live-like environment.

## 4. Identifying and Managing Assumptions

Assumptions typically arise when requirements lack detail, dependencies are unavailable, or the team simplifies the model to move forward. Recording assumptions makes the model's certainty level transparent.

### 4.1. Sources for spotting assumptions

Assumptions can be found in these sources:

- **Requirements and acceptance criteria:** words like "fast", "valid", "normal", "automatic" can hide undefined conditions.
- **Business rules:** policies with unstated exceptions, deadlines, roles, or precedence.
- **Stakeholder discussions:** users, product owners, operations, support, and developers may interpret the same workflow differently.
- **Production data:** historical data may show unusual values or rare cases absent from descriptions.
- **Integration contracts:** API docs may omit timeouts, retries, duplicate events, or unrecognized status codes.
- **Current models:** an unconditioned branch, a state with no exit, or an event without an outcome may signal implicit assumptions.

### 4.2. Asking questions to expose assumptions

For each step in the model, ask:

- What condition causes this step to execute?
- Is there any case where this step cannot complete?
- Who has permission to perform or cancel the action?
- What if data is missing, wrong, or changes midway?
- What happens if the same event occurs twice?
- What if the event arrives late or out of order?
- Are there limits on attempts, quantities, time, or capacity?
- Are there differences by role, region, configuration, or account type?
- What outcome counts as success and which source confirms it?

Not every question must be resolved immediately. Record the current answer, the person responsible for confirmation, and the impact if the answer changes.

### 4.3. Assumption register

Use a centralized table so assumptions do not stay scattered across notes or verbal discussions.

| Field | Content |
|---|---|
| Assumption ID | Unique ID, e.g., ASM-PAY-01. |
| Statement | What is temporarily treated as true, phrased as a verifiable sentence. |
| Scope | Affected feature, model, actor, or environment. |
| Basis | Document, observation, data, or discussion forming the basis. |
| Confidence | High, medium, or low, with reason. |
| Owner / confirmer | Role or team authorized to confirm. |
| Verification method | Question, experiment, document cross-check, or observation to carry out. |
| Due date | When a decision is needed if it impacts schedule. |
| Impact if false | How models, test cases, data, or risks will change. |
| Status | Unconfirmed, confirmed, refuted, superseded, or expired. |

An assumption should have a clear statement. Avoid writing "payment gateway works normally" because "normal" cannot be determined. Write more specifically: "In the happy-path model, the payment gateway returns one final outcome per request within the configured timeout." Then confirm the timeout, exceptions, and handling when no response arrives.

### 4.4. Prioritizing assumptions

Not every assumption needs immediate confirmation. Prioritize based on:

- Impact on core behavior.
- Likelihood the assumption is false.
- Difficulty detecting consequences if a defect occurs.
- Number of dependent models and test cases.
- Rework cost if discovered late.

A simple scale can be used:

\[
Risk = Likelihood \times Impact
\]

The scale must be agreed upon and applied consistently by the team. Scores aid prioritization; they do not replace expert judgment. An assumption with low failure likelihood yet very high impact—such as an assumption on payment transaction uniqueness—may still require early confirmation.

### 4.5. Handling refuted assumptions

When an assumption proves false, follow these steps:

1. Identify the assumption and new evidence.
2. Locate model parts resting on that assumption.
3. Update affected states, events, conditions, or outcomes.
4. Find related test conditions and test cases via traceability IDs.
5. Add new cases for the newly clarified behavior.
6. Review coverage and risk conclusions.
7. Record the decision and new model version.

Do not edit just a single sentence in a document. An assumption that payment events occur only once can affect duplicate handling, order state, reconciliation, and refunds.

## 5. Identifying Model Limitations

Limitations state under what conditions a model is used. Distinguish intentional limitations from constraints caused by missing information or modeling capacity.

### 5.1. Scope limitations

Examples:

- Covers individual customer flows only.
- Models online payments only.
- Excludes refund workflows.
- Covers a single integrated provider.
- Covers customer role only, excluding support agent actions.

Each limitation needs a rationale, approver, and plan if scope expands. If an excluded feature can still affect the outcome under test, model the interface point or document the dependency risk.

### 5.2. Data limitations

Examples:

- Covers amounts only within a specified value domain.
- Supports only certain address formats.
- Excludes legacy data migrated from an older system.
- Model assumes identifiers are not reused.

Document boundary values, data types, and confirmation sources. If a limit is not in requirements, do not invent a limit and turn it into a rejection criterion.

### 5.3. Timing and load limitations

Examples:

- Model shows only flows within the agreed response window.
- Excludes time zone changes or events arriving at exact expiration.
- Sequential model does not show contention across multiple requests.
- Does not describe behavior when processing queues back up.

These limitations often affect correctness, not just performance. An event arriving past expiration can alter business state; two concurrent requests can over-allocate resources.

### 5.4. Abstraction limitations

A model can omit details unnecessary for the question at hand. For example, an order state model shows only business states, not individual database queries or internal calls.

This is a reasonable limitation if omitted details do not affect the observable behavior under test. If a detail can change outcomes, timing, security, or resilience, include it at an appropriate level or examine it with another model.

### 5.5. Recording limitations and exclusions

A table can be used:

| Field | Content |
|---|---|
| Limitation ID | Unique ID, e.g., LIM-ORD-01. |
| Statement | What the model excludes or under what conditions alone it applies. |
| Reason | Why this limitation is accepted. |
| Affected scope | Feature, actor, data, environment, or test type. |
| Approver | Role authorized to approve the limitation. |
| Residual risk | What can still happen outside scope. |
| Revisit trigger | Event or change requiring model expansion. |

Do not mark a feature "out of scope" without authorization from an appropriate approver and impact assessment. A feature excluded from the current model may still be required for testing at another level.

## 6. Finding Unmodeled Behavior

Behavior gaps often appear where a model depicts only the main flow or assumes every component works properly. Review across the categories below.

### 6.1. Invalid inputs and abnormal data

Check whether the model describes:

- Missing required fields.
- Wrong-type, wrong-format, or out-of-domain values.
- Values right at boundaries and just outside boundaries.
- Special characters, whitespace, Unicode, or very long strings.
- Duplicate, stale, or inconsistent data.
- Data modified between read and write.

### 6.2. Business branches and permissions

Review:

- Roles lacking permission to perform the action.
- Locked or expired accounts.
- Business conditions simultaneously true or simultaneously false.
- Conflicting rules and precedence order.
- Objects owned by another user.
- Operations requested when state no longer permits them.

### 6.3. State transitions

For each state, ask:

- Are any events unlisted?
- Does any state lack an exit path?
- Are any transitions allowed without described conditions?
- Must any transitions be rejected?
- Can an entity return to a previous state?
- Once a state ends, how are late events handled?

A state table showing only success arrows is usually insufficient. Specify behavior upon receiving invalid or duplicate events as well.

### 6.4. Timing and asynchronous processing

Look for gaps related to:

- Timeouts and expirations.
- Automatic or manual retries.
- Late, out-of-order, or duplicate events.
- Processes interrupted mid-way.
- Delayed queues or dropped messages.
- System recovery after outages.
- Transient states and convergence deadlines.

### 6.5. Concurrency and resource contention

Examine two or more actors acting simultaneously on one object:

- Two people booking the last remaining resource.
- User sending two update requests simultaneously.
- Staff cancelling an order while the system receives payment confirmation.
- One process retrying while the first request is still executing.

The model should show valid outcomes when events occur close together, or at least state explicitly that such behavior is undefined.

### 6.6. Integrations and external system errors

Check:

- Invalid or unrecognized responses.
- New error codes from providers.
- Unavailable services or slow responses.
- Incomplete outgoing or incoming data.
- Invalid signatures, authentication, or message IDs.
- Successful send whose response is lost.
- One party recording success while the other has not updated.

### 6.7. Security, privacy, and usability

Look for undescribed behaviors regarding:

- Unauthorized access and object identifier tampering.
- Sensitive data in error messages, logs, or responses.
- Session expiration mid-workflow.
- Users requiring assistive technologies.
- Differences in language, date/time formats, and units.
- Recovery behavior when users enter bad data or misclick.

Not every model needs detailed coverage of all categories above. The required level depends on goals, risk, and scope. However, there must be rationale for which categories are included or excluded.

## 7. Techniques for Reviewing Model Gaps

Multiple review approaches can be combined to uncover missed behaviors.

### 7.1. Event-based review

List every event that can affect the object, including events from users, system, time, and external parties. For each event, determine:

- Which states can receive the event?
- Which conditions must be true?
- Which state is produced?
- Are there data effects or notifications?
- What if the event is invalid or repeated?

### 7.2. State-based review

For each state in the model, list accepted, rejected, and unknown events. A state without an exit path may be a valid terminal state, or an incomplete part of the model. Determine explicitly which case applies.

### 7.3. Condition-based review

Break conditions into questions answerable with true or false. If a condition combines multiple ideas like "valid user and valid data and service available", split them into independent conditions. This exposes missed combinations and supports decision tables.

### 7.4. Actor- and permission-based review

List actors, roles, and permissions on each operation. Verify behavior when an actor lacks permission, permission is revoked mid-session, or the target object falls outside accessible scope.

### 7.5. Error- and recovery-flow review

Start from every potential failure point: before writing data, after partial writes, when calling external services, when receiving responses, and when emitting events. Determine the final state and how the system resumes or compensates.

### 7.6. Adversarial and exploratory review

Use experience to ask "what happens if…?". Try repeated operations, unusual data, reordered events, connection drops, concurrent operations, and values near limits. Findings must be documented so they can be reproduced and turned into test cases.

### 7.7. Cross-checking the model against requirement sources

Check each state, event, condition, and outcome against requirements, acceptance criteria, business rules, and integration contracts. If the model contains unsourced behavior, decide whether it is an assumption, a design decision, or an item needing confirmation.

## 8. Hands-On Example: Order Payment Model

Suppose we model an order payment process with the states:

- **CREATED:** order has been created.
- **PENDING_PAYMENT:** awaiting payment.
- **PAID:** payment confirmed.
- **CANCELLED:** order cancelled.
- **PAYMENT_FAILED:** payment failed under current rules.

The states and rules below are educational examples only. Real projects must use confirmed states, policies, and integration contracts.

### 8.1. Basic flow model

| Current state | Event | Condition | Expected state |
|---|---|---|---|
| CREATED | Confirm order | Order valid | PENDING_PAYMENT |
| PENDING_PAYMENT | Payment succeeded | Amount and transaction valid | PAID |
| PENDING_PAYMENT | Payment failed | Failure result confirmed | PAYMENT_FAILED |
| PENDING_PAYMENT | Customer cancels | Policy permits cancellation | CANCELLED |

This table describes main transitions, but is not yet enough to underpin a full test suite. Assumptions and undescribed behaviors must be reviewed.

### 8.2. Assumptions to record

| ID | Initial assumption | Verification method | Impact if false |
|---|---|---|---|
| ASM-PAY-01 | Each payment request has a unique reference ID. | Cross-check API contract and provider ID rules. | Could mismatch transactions or create duplicate records. |
| ASM-PAY-02 | Provider sends a final result notification. | Confirm webhook docs, polling mechanism, and non-notification cases. | Orders could stay pending indefinitely. |
| ASM-PAY-03 | Notifications are authenticated before updating orders. | Confirm signature, token, or message-authentication mechanism. | Unauthorized actors could spoof payment outcomes. |
| ASM-PAY-04 | System may receive duplicate notifications. | Check retry contract and resend behavior. | If false in the sense of lacking deduplication support, payments could be recorded multiple times. |

The assumptions above must not be assumed true automatically. Integration or business owners need to confirm their basis before using them as test expectations.

### 8.3. Model limitations

| ID | Limitation | Residual risk / handling approach |
|---|---|---|
| LIM-PAY-01 | Models a single payment provider only. | Other providers may have different states and retry mechanisms; create dedicated models when expanding. |
| LIM-PAY-02 | Does not yet detail the refund process. | Need to define interface points with order state and a separate refund model. |
| LIM-PAY-03 | Basic flow model does not yet represent concurrency. | Add scenario where cancellation and payment confirmation occur nearly simultaneously. |
| LIM-PAY-04 | Has not examined every provider-specific error code. | Map known error codes and specify handling for unrecognized codes. |

### 8.4. Uncovered behavior gaps

| ID | Unmodeled behavior | Question to confirm |
|---|---|---|
| GAP-PAY-01 | Payment notification sent twice. | By which ID does the system detect duplicates and does it prevent a second effect? |
| GAP-PAY-02 | Success notification arrives after order cancellation. | Does the system reject, reconcile, or trigger a refund flow? |
| GAP-PAY-03 | Notification amount differs from order amount. | Does the system reject, flag for review, or apply another rule? |
| GAP-PAY-04 | Provider sends no notification. | Is there a status-polling job, timeout window, and alerting mechanism? |
| GAP-PAY-05 | Unrecognized new status code received. | Does the system keep state, reject, or map to an intermediate state? |
| GAP-PAY-06 | Customer cancels right as success notification arrives. | What are event precedence rules and the final outcome? |

Once questions are answered, update the model and convert each behavior into test conditions. If no decision exists yet, retain unconfirmed status and assess risk; do not choose outcomes on behalf of the business owner.

### 8.5. Test cases derived from gaps

| Test case ID | Scenario | Expected result to be specified |
|---|---|---|
| TC-PAY-021 | Send the same payment success notification twice. | Only one payment effect recorded; related state and balance stay consistent per deduplication contract. |
| TC-PAY-022 | Success notification has an amount different from amount due. | Do not auto-confirm valid payment; outcome follows approved discrepancy handling rule. |
| TC-PAY-023 | Success notification arrives after order was cancelled. | System handles per confirmed business decision; does not silently transition state against rules. |
| TC-PAY-024 | No notification received within expected deadline. | System queries or alerts per defined mechanism; does not leave transaction orphaned. |
| TC-PAY-025 | Unrecognized status code received. | System handles safely, records evidence, and does not auto-assign success state. |
| TC-PAY-026 | Cancellation and payment success events arrive nearly simultaneously. | Final outcome obeys precedence rules and preserves defined invariants. |

Outcomes in the last column must be finalized once the requirement owner confirms policies. Explicitly noting "to be specified" prevents the test team from turning an unapproved choice into acceptance criteria.

## 9. Turning Assumptions and Gaps into a Test Plan

After review, do not simply keep a list of issues. Each item needs a disposition and a path to testing activities.

Review findings can be grouped into four categories:

| Category | Handling | Required output |
|---|---|---|
| Confirmed | Incorporate into model and test requirements. | Conditions, transitions, and test cases with clear expected results. |
| Unconfirmed but can proceed | Log in assumption register, assess risk and owner. | Assumption with status, confirmation due date, and provisional tests if appropriate. |
| Refuted | Remove assumption from model; update behavior per evidence. | New model version and affected test cases. |
| Approved out of scope | Record limitation, reason, and residual risk. | Traceable scope decision and revisit conditions. |

### 9.1. Traceability matrix

A matrix can link requirements, model elements, assumptions, gaps, and test cases:

| Source / ID | Model element | Clarification status | Test condition / test case |
|---|---|---|---|
| REQ-PAY-01: Confirm payment | Transition PENDING_PAYMENT to PAID | Confirmed | TC-PAY-001: valid notification |
| ASM-PAY-04: Notifications may repeat | Duplicate payment event | Needs confirmation of deduplication mechanism | TC-PAY-021 |
| GAP-PAY-02: Success arrives after cancel | Transition from CANCELLED on payment | No decision yet | TC-PAY-023 |
| LIM-PAY-02: Refunds outside model | Refund process | Approved exclusion in this model | Link to refund model when built |

The matrix must reflect actual status. Do not mark a test case as passing if expected behavior has not been confirmed. A test case can be marked pending decision or used to gather information, but must be distinguished from requirement-verification tests.

### 9.2. Evaluating model coverage

Do not merely count states or transitions. Evaluate across dimensions:

- **State coverage:** every state in scope has been examined.
- **Transition coverage:** every important valid and invalid transition has been examined.
- **Event coverage:** every important event source has been brought into the model.
- **Condition coverage:** conditions and combinations affecting outcomes have been analyzed.
- **Exception coverage:** errors, timeouts, retries, invalid data, and recovery have been examined by risk.
- **Assumption coverage:** important assumptions have a basis or confirmation plan.
- **Limitation coverage:** out-of-scope parts are documented and approved.

A model with every state can still miss transitions when receiving duplicate events. A model with every transition can still miss behavior when data is malformed. Thus, combine multiple criteria and use risk to determine appropriate verification depth.

## 10. Practical Model Review Workflow

The following workflow can be applied to a feature:

1. **Define objective and boundaries:** specify modeled system, actors, features, environment, and business flows.
2. **List events and states:** include user, system, timing, and external service events.
3. **Record assumptions:** separate unproven premises from confirmed requirements; add basis, confidence, and owner.
4. **Record limitations:** specify data, timing, load, functional scope, and abstracted details.
5. **Review for gaps:** check invalid inputs, permissions, state transitions, timeouts, retries, concurrency, integrations, and recovery.
6. **Assess risk:** prioritize high-impact ambiguities or items altering many test cases.
7. **Clarify with authorized stakeholders:** convert ambiguities into contextual questions with concrete examples and decision options.
8. **Update the model:** add or adjust states, events, conditions, and outcomes.
9. **Create test conditions and test cases:** link to corresponding requirements, assumptions, limitations, and risks.
10. **Re-check traceability:** ensure every critical item has a handling status and either test cases or an exclusion decision.

### 10.1. Writing effective clarification questions

A good question describes the scenario, ambiguity, and impact on outcomes. Example:

- Unclear: "What if payment fails?"
- Clearer: "When the payment gateway has recorded the transaction but our system receives no response due to timeout, should the order stay in pending state for status polling or move to failed state? This rule determines timeout and retry test cases."

The second question helps the stakeholder grasp the exact situation and provide a decision translatable into models and expected results.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating assumptions as confirmed requirements. | Test cases may enforce unapproved behavior. | Assign ID, basis, status, and confirmer to each assumption. |
| Recording limitations as one line "out of scope". | Unclear rationale, residual risk, or approver. | State scope, reason, risk, and revisit triggers clearly. |
| Modeling only the happy path. | Misses errors, timeouts, retries, and recovery. | Review by events, states, and failure points. |
| Treating unmodeled parts as impossible. | Creates false sense of coverage and misses risk. | Log gaps, assess impact, and decide disposition. |
| Inferring outcomes for ambiguous requirements. | Test cases hold unsourced expectations. | Ask clarification questions or log provisional assumptions. |
| Counting only states to assess coverage. | Misses transitions, conditions, and abnormal events. | Also evaluate transition, event, condition, and exception coverage. |
| Failing to update test cases when assumptions change. | Model and test suite diverge into inconsistency. | Use traceability IDs to locate affected test conditions and test cases. |
| Omitting who is responsible for confirmation. | Ambiguities linger without a decision-maker. | Assign owner, due date, and status to every issue. |

## 12. Review Checklist Before Model Handoff

Before using the model as a basis for test design, confirm that:

- [ ] Objectives, scope, and system boundaries are clearly described.
- [ ] Key actors and event sources are identified.
- [ ] Assumptions are separated from confirmed requirements.
- [ ] Every key assumption has a basis, confidence level, and confirmer.
- [ ] Model limitations have rationales and residual risks.
- [ ] Key states, events, conditions, and outcomes have been reviewed.
- [ ] Invalid inputs, integration failures, and invalid transitions have been examined.
- [ ] Timing, timeouts, retries, and asynchronous handling have been considered where relevant.
- [ ] Duplicate, out-of-order, and concurrent operations have been examined per risk level.
- [ ] Unmodeled behaviors have IDs, handling status, and owners.
- [ ] All out-of-scope decisions have rationale and approvers.
- [ ] Test conditions and test cases link to source requirements or risks.
- [ ] Coverage is evaluated across multiple dimensions, not solely state counts.

## Conclusion

A behavior model can only be used reliably when readers know which assumptions it rests on, within what limits it applies, and which behaviors remain open. Assumptions need verification; limitations need rationale and approval; unmodeled behaviors need logging, risk assessment, and clarification before becoming test expectations.

When these items are managed alongside a traceability matrix, the team can pinpoint which test cases rely on confirmed requirements, which await decisions, and which risks remain outside scope. That keeps the behavior model a transparent, updatable foundation with risk-appropriate coverage.
