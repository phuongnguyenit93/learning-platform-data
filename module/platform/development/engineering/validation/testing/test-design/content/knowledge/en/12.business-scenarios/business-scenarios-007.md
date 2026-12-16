# Selecting Observation Points for Key Milestones

A business scenario often passes through multiple steps, multiple roles, and potentially multiple systems. Users create requests, the system validates data, a manager approves, an external service processes a transaction, and then the system updates the result. If the testing team observes only the final screen, they may know whether the workflow succeeded or failed, yet cannot determine which step failed, which data was updated wrongly, or which side effects occurred.

Therefore, when designing tests based on business scenarios, it is necessary to select **observation points / checkpoints** at meaningful milestones. Each observation point defines what must be verified, where evidence can be obtained, and what outcome proves the business rule was executed properly. Selecting appropriate observation points gives tests fault detection, root-cause isolation, and traceability without inspecting every technical detail at every step.

In **VALIDATION_TESTING_TEST_DESIGN**, a good scenario must connect the business objective, initial conditions, actions, expected results, and evidence. This article presents how to identify key milestones, choose data to observe, and organize checkpoints across end-to-end flows.

## 1. Business Scenarios and Observation Points

A business scenario describes an objective a user or system needs to accomplish in a real-world context. Scenarios typically include actors, goals, preconditions, data, main flow, alternative branches, exceptions, and final outcomes.

For example, the scenario "Employee submits an expense claim and receives reimbursement" may pass through these milestones:

1. Employee creates a claim and enters expense items.
2. System validates data and accepts the claim.
3. Manager reviews and approves.
4. Accounting confirms the record is eligible for payment.
5. Payment service processes the transaction.
6. System updates the result and notifies the employee.

Each step is an action or event. Not every step needs its own checkpoint. An observation point should be placed where an important outcome needs confirmation, such as data accepted, permission applied, state transitioned, transaction recorded, or notification emitted.

### 1.1. Distinguishing execution steps from observation points

| Component | Answers the question | Example |
|---|---|---|
| Execution step (action) | What does the user or system do? | Employee clicks "Submit claim" |
| Event | What happens inside the system? | `ExpenseSubmitted` is emitted |
| Observation point (checkpoint) | What needs to be verified after this milestone? | Claim has an ID, status `Pending Approval`, and line items are saved accurately |
| Evidence | What is the conclusion based on? | API response, detail screen, business record, or event log per contract |

An action does not prove by itself that the expected outcome occurred. Clicking submit is just an operation; the checkpoint must confirm that the system accepted the claim, persisted the exact data, and transitioned to the right status. Likewise, a "Submitted" message on the UI may reflect only an immediate acknowledgement; if the workflow is asynchronous, state must be checked after processing finishes.

### 1.2. Observation points must tie to a rule

Each checkpoint should answer at least one concrete business question:

- Was data validated per requirements?
- Did the actor have the proper role and scope?
- Did the object transition to the right status?
- Were monetary values, quantities, or critical fields calculated and persisted accurately?
- Was an external effect executed exactly once?
- Did the next user or system receive the required information?
- When a step failed, were data and earlier effects retained, rolled back, or compensated per rules?

If there is no specific rule or risk explaining why observation is needed, the checkpoint may add no value. Avoid turning a scenario into a long list of UI interactions without clearly stating the outcomes to verify.

## 2. Identifying Key Milestones in a Business Flow

Key milestones typically appear when control authority, state, data, or processing responsibility changes. When reading requirements and workflow diagrams, mark the following points:

| Milestone type | When to observe? | Example |
|---|---|---|
| Input intake | Data enters the system from a user or external system | Creating a record, submitting a form, receiving a webhook |
| Validation completion | Data is accepted or rejected per rules | Checking required fields, limits, formats |
| State change | Object transitions to a new business stage | Draft → Pending Approval |
| Responsibility handoff | Next actor or department receives the work | Manager receives approval task |
| High-impact decision | Approval, rejection, cancellation, lock, or issuance | Manager approves an expense item |
| External integration | System sends or receives requests with another service | Payment gateway confirms transaction |
| Financial or critical data recording | Money, stock, debt, or permissions are updated | Recording a payment |
| Workflow completion or closure | Business goal is achieved | Claim is paid |
| Error and recovery branches | Workflow fails, retries, or compensates | Transaction times out, record is rejected |

Not every scenario has all of the milestone types above. Choose milestones based on the actual flow, impact severity if an error occurs, and observability of outcomes.

### 2.1. Prioritizing checkpoints at business boundaries

A business boundary is where one step finishes and a new responsibility or rule begins. For example, after a manager approves, the claim may move to the accounting queue. This is a critical milestone because the system must simultaneously update status, store the approver, record the timestamp, and make the record appear in the next processing queue.

If a test checks only the `Approved` status, it may miss that the record was never handed off to accounting. If it checks only that the record appears in the accounting queue, it may miss that approver metadata or history was recorded wrongly. Identify all related outcomes that must be verified at handoff milestones.

### 2.2. Observing before and after risky actions

For actions that are hard to reverse or carry major impact, record states before and after the action. For example, before issuing a payment order, verify the record is approved and the amount is right. After processing, verify the transaction ID, amount, status, and transaction occurrence count.

Observing before the action confirms preconditions. Observing after the action confirms outcomes and detects unintended effects. If an action is rejected, the subsequent checkpoint must confirm data was not altered outside rules.

## 3. Selecting What to Observe at Each Checkpoint

Do not inspect every data field at every milestone. Choose information that directly proves the rule under test.

### 3.1. Business states and data

Observe the current status, previous status if relevant, and data fields meaningful to the milestone. For example, after approval, check status, approver, approval timestamp, and record version. For payments, check amount, currency, transaction ID, and the linkage between the transaction and the order.

If data is computed, check both relevant input values and the result. If data involves precision or rounding rules, define expected results in the confirmed unit and scale.

### 3.2. Permissions and actors

At handoff or decision milestones, verify the right person or system performed the action. You may need to check:

- Does the executing actor have the proper role and scope?
- Is the creator prohibited from self-approving per policy?
- Is the next assignee routed the right record?
- Are actor permissions logged for traceability?
- Is an unauthorized actor rejected without creating side effects?

When testing permissions, use one permitted case and one rejected case with identical business data, changing only the actor or scope. This clearly isolates whether the outcome stems from authorization rules.

### 3.3. Side effects and integrations

One business action may trigger multiple side effects: sending email, creating notifications, updating stock, posting to a ledger, generating a transaction, or sending messages to another system. Observing only the primary status may miss missing or duplicated side effects.

Select significant side effects per integration contracts. For example, on payment success, verify one transaction is recorded, one receipt is generated, and a notification is emitted per policy. If callbacks are redelivered, effects must not be doubled.

### 3.4. Timing and ordering

For time-bounded or asynchronous workflows, observations must include business timestamps, system intake timestamps, and event ordering if those factors affect outcomes. Use a fixed or simulated clock when testing deadlines. For late callbacks, capture event IDs, versions, or source-provided timestamps.

Do not use fixed wait durations as proof that processing completed. Wait for an observable condition within a defined timeout limit—for example, status transitioning to `Paid` or a message confirmed processed.

## 4. Selecting Where to Obtain Evidence

A rule can be observed across multiple layers: UI, API, database, event streams, logs, or integrated systems. Choose the evidence source closest to the contract the test needs to verify.

| Observation source | Suitable for verifying | Notes |
|---|---|---|
| User interface | Displayed content, interactive capability, messages, and role-based experience | Do not infer backend data was saved accurately solely from an on-screen message |
| API / response | Request-response contracts, error codes, returned payloads, and public states | Check schemas, values, and access rights per API contract |
| Business database | Persisted data, relationships, record counts, and consistency | Query only needed data; avoid coupling to volatile internal schemas if out of test scope |
| Events or message queues | Emitted events, payloads, correlation keys, and message handling | Distinguish emitted events from events processed by consumers |
| Audit logs | Actors, timestamps, actions, and outcomes for traceability | Logs may be asynchronous; do not treat as the default source of business truth |
| External systems / sandboxes | Handoff results, confirmations, or integrated transactions | Use test environments and correlation identifiers to reconcile |
| Reports or notifications | Aggregated outcomes received by users | Check update lag and report data sources |

If requirements specify user-visible outcomes, UI or public API checks are necessary. If transaction recording must be verified, reconciling business records or sandbox responses may be needed. An end-to-end test can use multiple evidence sources, provided each source has a clear rationale.

### 4.1. Prioritizing authoritative data sources

A system may display status via cache, update reports in batches, or sync asynchronously with external services. Before choosing a checkpoint, identify which source is the authoritative data source for the rule under test. For example, order status may be governed by the order system; transaction status is confirmed by the payment service; financial reports are aggregated later.

When sources do not update simultaneously, determine acceptable lag and completion criteria. Do not conclude a defect merely because a read replica has not updated yet if requirements permit eventual consistency within a window. Conversely, do not ignore lag if the workflow requires immediate consistency before permitting the next step.

### 4.2. Avoiding over-reliance on internal details

Inspecting databases or message queues aids diagnostics, yet when the goal is verifying product behavior, prefer public observable contracts. Tests coupled to table names, column names, or internal structures may break during refactoring even when business behavior remains correct.

Internal inspection can be used in integration tests or technical tests when that is the explicit objective. Separate behavior-confirming evidence from diagnostic data, and inspect only necessary fields.

## 5. Placing Checkpoints in an End-to-End Scenario

A scenario may have many steps yet require only a selected set of checkpoints. The table below illustrates an expense-claim flow:

| Milestone | Action | Observation point | Suggested evidence source |
|---|---|---|---|
| CP-01 — Create draft | Employee creates claim and enters expenses | Claim created with unique ID; line items and total amount accurate; status is `Draft` | API response and detail page |
| CP-02 — Submit claim | Employee submits record | Required fields validated; status changes to `Pending Approval`; submission time recorded | API response and business state |
| CP-03 — Manager handoff | System assigns approver | Correct manager per org hierarchy receives record; record appears in their queue | Role-based list API and assignment data |
| CP-04 — Approval | Manager approves | Authorized actor; status changes to `Approved`; approver, timestamp, and reason recorded | API response, record details, and business history |
| CP-05 — Accounting handoff | System routes record to payment processing | Eligible record appears in accounting queue; amount and recipient details consistent | Accounting API or message contract |
| CP-06 — Payment processing | Accounting or payment service dispatches order | Request sends right amount, currency, recipient, and reference ID; single request per rules | Integration request/response and sandbox |
| CP-07 — Outcome recording | Payment service returns success | Transaction links to right claim; status is `Paid`; amount and transaction ID accurate | Business API and transaction record |
| CP-08 — Completion notification | System notifies employee | Notification targets right recipient, content, and link; no duplicates sent | Test notification channel and event log |

These checkpoints are examples. If a product has no separate accounting queue or does not send notifications, omit or replace the corresponding milestone. Observation points must reflect the real workflow rather than a mandatory template.

## 6. Observing Error and Recovery Branches

A complete business scenario must inspect potential failure points and post-error behavior. Place checkpoints where errors are detected, where the system decides to stop or retry, and where the workflow recovers.

| Situation | Required observation point | Expected outcome to verify |
|---|---|---|
| Missing required fields on submit | Validation response and record status | Appropriate error returned; record stays `Draft`; no approval task created |
| Unauthorized person approves | Rejection response and history | Status unchanged; unauthorized approver not recorded |
| Manager rejects record | Status, reason, and creator notification | Record enters proper rejection branch; reason saved and creator notified |
| Payment service timeout | Outbound request, transaction status, and reconciliation outcome | Do not assume failure without knowing if transaction was received; retry per deduplication mechanism |
| Duplicate payment callback | Status, transaction count, and side effects | Only one transaction recorded; no duplicate notification or receipt issued |
| Late callback after record cancelled | Record status, transaction, and reconciliation workflow | Status not arbitrarily overwritten; handled per late-transaction rules |
| Notification fails after payment succeeds | Payment status and notification send status | Transaction remains successful; notification can retry independently |

Do not lump all errors into one final checkpoint. If payment times out, observe outbound request status and transaction outcome before deciding to retry. If notification fails after payment succeeds, notification failure must not roll back the transaction to failed.

## 7. Designing Measurable and Reproducible Checkpoints

A good checkpoint specifies observable conditions, timing, evidence sources, and pass criteria. Avoid vague expected results like "system processes successfully", "data is updated", or "notification is sent".

| Component | Content to record |
|---|---|
| Checkpoint ID | Unique code, e.g., `CP-04` |
| Business milestone | Step or event the checkpoint monitors |
| Rule / requirement | Requirement, rule, or risk ID being verified |
| Observation condition | Status, value, count, actor, or event to observe |
| Timing / timeout | When waiting starts and maximum wait limit |
| Evidence source | UI, API, business data, events, audit, or sandbox |
| Expected value | Exact value, unit, status, or pass condition |
| Correlation | Record ID, transaction ID, correlation ID, or event ID |
| Actual result | Value observed when running the test |
| Verdict | Pass/fail and supporting evidence |

For example, instead of writing "wait for successful payment", write: "After the sandbox returns a success callback for the generated `transactionRef`, within 60 seconds the order system must transition to `Paid`, store the exact `transactionRef` and amount 1,250,000 VND; the count of successful payment records linked to the order must equal one." Time and amount are illustrative data and must be replaced by the actual contract.

### 7.1. Using wait conditions instead of fixed sleeps

In asynchronous workflows, processing may finish after a variable delay. Using `sleep(30 seconds)` does not prove an event was processed and can make tests slow or flaky. Wait for an observable condition—such as status transitioning to the expected value or an event with the matching correlation ID appearing—within a finite timeout.

On timeout, log the last observed status, elapsed wait time, and correlation identifiers. Do not continue resending an action with financial impact simply because the checkpoint has not yet seen the outcome; first determine whether the initial request was received.

### 7.2. Verifying counts and uniqueness

For effects that must happen exactly once, expected results should state exact counts. For example, an order has exactly one successful transaction, one receipt, and one completion notification. Checking "a transaction exists" is insufficient because the system might have created two transactions.

For aggregated data, verify both relationships and totals. For instance, the sum of expense line items must equal the claim total; total payment must match the approved amount; each transaction must link to the right record. These are observation points capable of catching errors accumulated across multiple steps.

## 8. Choosing the Right Number of Checkpoints

Too few checkpoints make faults hard to localize; too many checkpoints make scenarios brittle, slow, and coupled to irrelevant details. Prioritize checkpoints by verification value.

A checkpoint should be kept when there is at least one reason:

- Verifies an important requirement or business rule.
- Marks a state, permission, or responsibility boundary.
- Inspects financial data, sensitive data, or hard-to-recover data.
- Verifies an integration or side effect that can fail independently.
- Helps localize faults in a long or asynchronous flow.
- Proves recovery, deduplication, or consistency behavior.

Small checks at the same milestone can be merged if they jointly verify one business outcome without hurting diagnosability. Conversely, split checkpoints when one step triggers multiple independent side effects or when failure of one side effect must not invalidate the primary outcome.

## 9. Traceability from Requirements to Checkpoints and Test Cases

Observation points should not exist in isolation. Link them to requirements, business milestones, test cases, and execution evidence. A simple traceability matrix can take this form:

| Requirement | Business milestone | Checkpoint | Test case | Evidence |
|---|---|---|---|---|
| REQ-EXP-01: Only valid claims may be submitted | Submit claim | CP-02 | EXP-VALID-01, EXP-INVALID-01 | API response, record status |
| REQ-EXP-02: Only in-scope managers may approve | Approval | CP-04 | EXP-AUTH-01, EXP-AUTH-02 | Actor, response, business history |
| REQ-EXP-03: Pay exact approved amount | Payment processing | CP-06, CP-07 | EXP-PAY-01, EXP-PAY-02 | Integration request, transaction record |
| REQ-EXP-04: Duplicate callbacks do not create duplicate transactions | Outcome recording | CP-07 | EXP-IDEMP-01 | Transaction count, event ID, transaction ID |
| REQ-EXP-05: Creator is notified after completion | Completion notification | CP-08 | EXP-NOTIFY-01 | Test notification channel, recipient |

Codes in the table are examples. When applying, use real requirement and test IDs. Bidirectional traceability helps uncover untested requirements, checkpoints unattached to rules, or tests lacking clear objectives.

## 10. Common Mistakes When Selecting Observation Points

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only the final screen | Unknown which step failed or which side effect was missed | Place checkpoints at critical business and integration boundaries |
| Creating a checkpoint for every interaction | Long, fragile tests with many low-value checks | Select milestones by rules, risk, and diagnosability |
| Checking only success messages | UI may report success before data is fully persisted | Reconcile authoritative data sources per requirements |
| Checking only status, ignoring related data | Status is right while amount, actor, or linkage is wrong | Verify critical fields and relationships at the milestone |
| Not checking side-effect counts | Effects may occur repeatedly | Verify counts and uniqueness |
| Using fixed sleeps for asynchronous processing | Slow or flaky tests | Wait for observable conditions with finite timeouts |
| Using logs as the sole source of truth | Logs may lag or not be the authoritative decision source | Identify authoritative data sources and use logs as supporting evidence |
| Not recording correlation IDs | Hard to correlate data across systems | Record object, request, event, and transaction IDs end-to-end |
| Having no checkpoints for error branches | Misses half-finished data or faulty recovery | Observe error detection points, post-error state, and recovery steps |

## 11. Process for Selecting Observation Points

1. **Read the end-to-end scenario:** identify actors, goals, preconditions, main flow, alternative branches, and final outcomes.
2. **Mark key milestones:** find where data is ingested, validated, handed off, approved, integrated, recorded, and completed.
3. **Define rules at each milestone:** specify what must hold and consequences if wrong.
4. **Select data to observe:** relevant status, business fields, actors, counts, timestamps, and side effects.
5. **Select evidence sources:** prefer public UI/API contracts or authoritative data sources; use logs and internal data with specific justification.
6. **Set wait conditions:** for asynchronous processing, define completion conditions and finite timeouts.
7. **Cover error branches:** test rejections, timeouts, duplicate events, late arrivals, and recovery at relevant milestones.
8. **Link traceability:** connect requirements, milestones, checkpoints, test cases, and evidence.
9. **Review count:** merge redundant checks, split checkpoints with independent side effects, and prioritize by risk.

Before finalizing the design, check:

- Does every checkpoint have a specific rule or risk to verify?
- Is the observation point placed right after the appropriate business milestone?
- Are both preconditions and post-action outcomes checked for major actions?
- Are evidence sources authoritative and sufficient to conclude?
- Are critical data, actors, states, and side effects verified?
- Does asynchronous processing have clear wait conditions and timeouts?
- Do error and recovery branches have suitable checkpoints?
- Does every checkpoint link to requirements and test cases?

## 12. Conclusion

Observation points turn a long business scenario into verifiable milestones. Place checkpoints where rules, states, responsibilities, critical data, or integration impacts change. For each milestone, specify what to observe, authoritative evidence sources, expected values, and completion conditions.

A high-quality set of checkpoints should suffice to confirm the business flow and localize defects, while avoiding duplicate checks or unnecessary coupling to internal details. When checkpoints are linked to requirements, test cases, and evidence, the team can clearly assess how well the workflow meets objectives and pinpoint exactly where deviations arise.
