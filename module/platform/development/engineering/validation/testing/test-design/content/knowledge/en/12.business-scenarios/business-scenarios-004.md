# Decision Points and Steps with Side Effects

A business scenario is usually not a linear sequence of operations. During processing, the system may evaluate conditions, select a branch, update data, call external services, emit events, or send notifications. A wrong decision can route users into an inappropriate branch; a step with side effects executed at the wrong time can create duplicate transactions, make unnecessary reservations, or leave incomplete data behind.

When designing tests based on business scenarios, it is necessary to clearly identify **decision points** and **side-effect steps**. A decision point determines the next branch based on a condition or state. A side-effect step changes data, state, resources, or other systems. These two step types are closely related: decisions determine which side effects are allowed to occur, while side effects modify the state that subsequent decisions will use.

A good test scenario must verify both the path and the final outcome: which branch was chosen, which steps executed, which steps had to be skipped, which data changed, which data had to stay intact, and what happens when a step fails or is retried. This enables end-to-end verification of business behavior while still pinpointing where defects can arise.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish decision points from regular processing steps and side-effect steps.
- Draw or describe a business flow consisting of conditions, branches, actions, and outcomes.
- Identify data, states, transactions, events, and notifications affected at each step.
- Design test cases for both selected branches and unselected branches.
- Verify side effects that must occur, must be absent, or may occur only after a condition.
- Test mid-flow failures, rollbacks, compensating actions, retries, and duplicate callbacks.
- Design oracles and evidence at each decision point and side-effect boundary.
- Cover important branches by risk and trace them to business requirements.

## 1. Business Scenarios and Processing Flow Structure

A **business scenario** describes how an actor achieves a goal through a sequence of interactions with the system under specific conditions. A scenario may include a main flow, alternative branches, rejection cases, and error handling.

For example, the goal "learner enrolls in a paid course" may pass through the steps:

1. Learner submits an enrollment request.
2. System checks prerequisites.
3. System checks registration window and capacity.
4. System creates a temporary seat reservation.
5. System requests payment.
6. System processes payment outcome.
7. System confirms enrollment and grants access.
8. System emits events and sends notifications per policy.

Not every request passes through every step. A learner lacking prerequisites may be rejected at step 2; a full course may transition to a waitlist; a declined payment may cause the system to release the held seat.

### 1.1. Three step types to identify

| Step type | Role | Example |
|---|---|---|
| Decision point | Evaluates a condition and selects the next branch | Does the learner meet prerequisites? |
| Processing step without significant business side effects | Computes or reads information to prepare a decision | Calculating payable amount, reading course configuration |
| Side-effect step | Changes state or impacts other systems/resources | Reserving a seat, creating a transaction, confirming enrollment, emitting events, sending email |

A data-read step might produce technical logs or metrics, yet scenario design should focus on business impacts and contract-required effects. A computation step can also carry risk if its output determines money, access rights, or certificate eligibility.

### 1.2. Decision points

A decision point is where the processing flow branches based on one or more conditions. Each point needs to specify:

- The condition being evaluated.
- Data source and when the data is read.
- Possible outcomes.
- The branch corresponding to each outcome.
- Actions permitted or prohibited on each branch.
- Observable results proving the right branch was chosen.

Example:

| Decision point | Condition | Branch |
|---|---|---|
| D1: Eligible? | Completed all prerequisite courses? | Yes → check capacity; No → reject |
| D2: Seats available? | Remaining capacity greater than 0? | Yes → reserve seat; No → check waitlist |
| D3: Waitlist enabled? | Course allows waitlisting? | Yes → create waitlist entry; No → reject |
| D4: Payment succeeded? | Provider confirms transaction succeeded? | Yes → confirm; No → handle failure or indeterminate state |

Do not describe a decision point with only a generic label like "validate input". Specify the exact condition so test authors know which data to prepare and which result triggers each branch.

### 1.3. Side-effect steps

A side-effect step produces changes beyond in-memory result calculation. Common impacts include:

| Category | Example | Usable evidence |
|---|---|---|
| Business data | Creating enrollment, updating status, recording learning outcomes | Query or state-read API |
| Resources and quotas | Holding a seat, deducting inventory, consuming quota | Before/after counts, reservation record |
| Financial | Creating a charge request, recording a transaction, refunding | Transaction ID, ledger, reconciliation |
| Events and messages | Writing outbox, publishing events, sending webhooks | Event store, outbox, broker, or consumer logs |
| Notifications | Sending email, SMS, push, or in-app notifications | Notification store, test inbox, mock gateway |
| Access rights | Granting course access, revoking download rights | Permissions API, entitlement list, access attempt |
| Auditing | Recording audit entry for action or rejection | Audit log with actor and correlation ID |

Not every side effect should occur on every branch. When a request is rejected, an audit log might still need to be created while enrollment, payment, and access grant must be absent. Therefore, list allowed and prohibited side effects for each outcome.

## 2. Mapping Decision Points and Side Effects

Before writing test cases, turn the scenario into a flow map. The map does not need architectural detail; it needs to clarify conditions, branches, impacts, and states.

A simple template:

| Order | Step type | Condition or action | Prior state | Impact or next branch |
|---:|---|---|---|---|
| 1 | Input | Submit enrollment request | No request yet | Start processing |
| 2 | Decision D1 | Learner meets prerequisites? | Current academic record | No → reject; Yes → continue |
| 3 | Decision D2 | Seats available? | Current capacity | Yes → reserve; No → D3 |
| 4 | Decision D3 | Waitlist enabled? | Course config | Yes → create waitlist entry; No → reject |
| 5 | Side effect S1 | Temporary seat reservation | Seats available | Reservation created, available count temporarily decreased |
| 6 | Side effect S2 | Request payment | Active reservation | Provider receives request with idempotency key |
| 7 | Decision D4 | Payment outcome? | Pending transaction | Succeeded → confirm; Failed → release seat; Indeterminate → reconcile |
| 8 | Side effect S3 | Confirm enrollment and grant access | Confirmed payment | Active enrollment, access rights granted |
| 9 | Side effect S4 | Emit events and notifications | Confirmed enrollment | Appropriate events and notifications created |

The order in the table is illustrative. Real systems may use transactions, outboxes, or other distributed workflows. Model according to the confirmed contract, especially at steps that can fail mid-way.

### 2.1. Example flow diagram

~~~mermaid
flowchart TD
    A[Receive enrollment request] --> B{Meets prerequisites?}
    B -- No --> C[Reject and log audit]
    B -- Yes --> D{Seats available?}
    D -- No --> E{Waitlist enabled?}
    E -- Yes --> F[Create waitlist entry]
    E -- No --> G[Reject due to full capacity]
    D -- Yes --> H[Reserve seat temporarily]
    H --> I[Request payment]
    I --> J{Payment outcome?}
    J -- Succeeded --> K[Confirm enrollment and grant access]
    J -- Failed --> L[Release seat and record failure]
    J -- Indeterminate --> M[Reconcile transaction status]
    M --> J
    K --> N[Emit event and send notification]
~~~

The diagram helps visualize branches, but it is not enough on its own as an oracle. Each node requires concrete conditions, and each action must specify data, states, side effects, and evidence.

### 2.2. Defining the boundary between decisions and side effects

Some systems may perform a side effect right during a check. For instance, checking capacity may simultaneously reserve a seat. In that case, do not describe it vaguely as "check availability" if the operation actually mutates data.

Separate the concepts:

- **Read and evaluate:** determine the condition based on current state.
- **Acquire resource usage:** perform an atomic operation to reserve or lock a resource.
- **Confirm:** transition a temporary resource into an official business state.
- **Release:** cancel a reservation or return resources when a branch does not complete.

For concurrent operations, merely reading "one seat left" before reserving can lead two requests to see the same last seat. Tests must verify that seat reservation is atomic or has suitable concurrency control.

## 3. Specifying Side Effects per Branch

A side-effect matrix helps designers avoid missing required or prohibited behaviors:

| Business outcome | Enrollment | Reservation | Payment | Waitlist | Access rights | Notification |
|---|---|---|---|---|---|---|
| Missing prerequisites | No | No | No | No | No | Rejection notice if required |
| Full capacity, waitlist on | No | No | No | Yes | No | Waitlist notice if required |
| Full capacity, waitlist off | No | No | No | No | No | Rejection notice if required |
| Seats available, payment succeeded | Yes | Transition temporary to confirmed | One successful transaction | No | Yes | Enrollment confirmation |
| Payment declined | No active enrollment | Release | Record failed attempt; no successful charge | No | No | Payment-failed notice if required |
| Payment outcome indeterminate | Unconfirmed | Continue holding or handle per expiration policy | Await reconciliation; do not blindly send new charge | No | Not yet granted | Processing notice if applicable |

Values in the table illustrate one specific policy. Projects must confirm reservation timing, reservation TTL, notification policy, and indeterminate-transaction handling. Do not assume every system holds seats indefinitely or always releases immediately on timeout.

### 3.1. Distinguishing permitted actions from prohibited actions

For each branch, clearly record three groups:

1. **Must occur:** mandatory side effects of the branch.
2. **Permitted to occur:** optional side effects per configuration or policy.
3. **Must not occur:** side effects contradicting the business outcome.

For example, when a learner lacks prerequisites:

- Must occur: return rejection reason; write audit log if policy requires.
- Permitted to occur: record technical metrics or logs.
- Must not occur: create reservation, create payment request, create enrollment, grant access, or send success confirmation email.

Negative assertions must have a specific observation scope. "No transaction exists" needs to identify the request ID, account, transaction type, and reconciliation source inspected.

### 3.2. Conditional side effects

A side effect may only be permitted after a condition is confirmed. Examples:

- Create official enrollment only after payment is confirmed successful.
- Grant access rights only after enrollment transitions to active status.
- Send completion notification only after the certificate is issued.
- Issue refund only after the cancellation request qualifies and the original transaction is identified.

Tests must verify not only that the final side effect eventually appears, but also that it does not appear prematurely. If access rights are granted while payment is still Pending, the system may violate policy even if the transaction later fails.

## 4. Designing Test Cases at Each Decision Point

Each decision point should have tests for possible in-scope outcomes. A binary point typically needs at least one test per branch; multi-value conditions need tests for each significant outcome.

### 4.1. Decision point D1: prerequisites

| Test | Condition | Expected branch | Side-effect check |
|---|---|---|---|
| TC-D1-01 | Completed all prerequisite courses | Continue to capacity check | No enrollment or payment created yet at this step if workflow has not reached them |
| TC-D1-02 | Missing one prerequisite course | Reject | No reservation, no payment created, no enrollment created |

If the condition has multiple categories such as Not Enrolled, In Progress, Completed, and Failed, clarify which categories qualify. Equivalence partitioning or decision tables can be used to choose representative data.

### 4.2. Decision points D2 and D3: capacity and waitlist

| Test | Seats available? | Waitlist? | Expected branch | Primary side effect |
|---|---|---|---|---|
| TC-D2-01 | Yes | On | Reserve seat and continue | Create one reservation; no waitlist entry created |
| TC-D2-02 | Yes | Off | Reserve seat and continue | Create one reservation; no waitlist entry created |
| TC-D3-01 | No | On | Place on waitlist | Create one waitlist entry; no reservation or payment request |
| TC-D3-02 | No | Off | Reject | No waitlist entry, reservation, or payment request created |

The first two tests show that the waitlist setting has no effect when seats are available. That is a don't-care assertion that should be tested if it is part of the rule.

### 4.3. Decision point D4: payment outcome

| Test | Provider outcome | Expected branch | Final state and side effects |
|---|---|---|---|
| TC-D4-01 | Succeeded | Confirm enrollment | One successful transaction, one active enrollment, access granted |
| TC-D4-02 | Declined | Release seat and record failure | No active enrollment or successful charge |
| TC-D4-03 | Timeout, indeterminate | Reconcile | Transaction in indeterminate or processing status; no second charge created |
| TC-D4-04 | Duplicate success callback | Idempotent handling | Only one business outcome; no duplicate enrollment, access, or notification |

Do not merge timeout with decline. Timeout can happen after the provider processed payment while the response was lost. A safe expectation is usually querying or reconciling via transaction ID / idempotency key before deciding whether to retry or release the reservation.

## 5. End-to-End Example: Paid Course Enrollment

Suppose an online learning platform offers paid courses. Illustrative rules:

- Learner must be logged in and have completed prerequisites.
- Course must be open for registration.
- If seats are available, the system creates a temporary reservation before requesting payment.
- If full, eligible learners are placed on a waitlist when that feature is enabled.
- When payment is confirmed successful, the system confirms enrollment and grants access rights.
- When payment is declined, the system releases the held seat and records the failed attempt.
- When payment outcome is indeterminate, the system reconciles by transaction ID and does not blindly create a new charge request.

These are assumptions to illustrate test design. In a real product, the business owner and provider contracts must confirm rules, reservation TTLs, compensating actions, and notifications.

### 5.1. List of states and side effects

| Object | Example states | Transitions |
|---|---|---|
| Reservation | Unheld → Held → Confirmed | Or Held → Released / Expired |
| Payment | Not Created → Processing → Succeeded / Failed / Indeterminate | Only confirmed states determine the next step |
| Enrollment | Not Enrolled → Enrolled | Does not become active before payment condition is met |
| Access rights | Not Granted → Granted | Granted only after enrollment is confirmed |
| Waitlist | None → Waiting → Invited / Cancelled / Expired | Does not simultaneously create active enrollment if policy forbids |

States are a vital tool for designing oracles. Checking only API responses may overlook orphaned reservations or access rights granted at the wrong time.

### 5.2. Success-flow test case

| Field | Content |
|---|---|
| ID | TC-BIZ-ENR-001 |
| Objective | Verify an eligible learner is enrolled after successful payment |
| Preconditions | Learner is logged in and eligible; course is open with at least one seat available |
| Data | `learner_id`, `course_id`, amount, currency, and unique `correlation_id` |
| Step 1 | Submit enrollment request |
| Step 2 | Verify reservation is created in Held state |
| Step 3 | Simulate or execute successful payment via test environment |
| Step 4 | Wait for system to process payment result per contract |
| Outcome 1 | Exactly one successful transaction with exact amount and currency |
| Outcome 2 | Reservation transitions to Confirmed or equivalent status |
| Outcome 3 | Exactly one active enrollment |
| Outcome 4 | Course access rights are granted to the right learner |
| Outcome 5 | Confirmation event and notification are generated per policy |
| Negative assertions | No second reservation, duplicate transaction, or access granted to another account |
| Evidence | API responses, reservation record, transaction ledger, enrollment status, entitlement, event log, and notification store |
| Traceability | Eligibility, reservation, payment, and enrollment confirmation rules |

Multiple assertions in this test together verify one successful journey across components. If detailed email content, event formats, or provider contracts need inspection, dedicated integration tests can be added.

### 5.3. Pre-side-effect rejection test case

| Field | Content |
|---|---|
| ID | TC-BIZ-ENR-002 |
| Objective | Verify a learner missing a prerequisite is rejected before reserving a seat or requesting payment |
| Preconditions | Learner is logged in; missing one prerequisite course; course is open and has seats |
| Action | Submit enrollment request |
| Positive outcomes | Return appropriate rejection reason; write audit if policy requires |
| Negative outcomes | No reservation, payment request, active enrollment, access rights, or `EnrollmentConfirmed` event created |
| Evidence | API response, data snapshot, payment logs, event log, and audit record |
| Traceability | Prerequisite rule and prohibited side effects |

This test proves decision point D1 blocks downstream side effects. Checking only error codes would miss an ordering bug that still reserves a seat or calls the payment gateway before rejecting.

### 5.4. Payment-declined test case

| Field | Content |
|---|---|
| ID | TC-BIZ-ENR-003 |
| Objective | Verify the system releases the reservation when the provider confirms payment failure |
| Preconditions | Learner is eligible; seat available; reservation active; transaction processing |
| Action | Provider returns declined outcome |
| Positive outcomes | Transaction recorded as failed; reservation transitions to Released; available seat count restored |
| Negative outcomes | No active enrollment, successful charge, access rights, or `EnrollmentConfirmed` event |
| Evidence | Transaction status, reservation, capacity, enrollment, access rights, and event log |
| Traceability | Failed-payment handling and seat-release rules |

If the workflow has an asynchronous compensation step, the test must wait for completion per contract and verify final state. Do not mark PASS solely because the reservation is not yet released right after the callback.

## 6. Testing Failures Between Side-Effect Steps

A scenario can fail after one or more side effects have occurred. Tests must determine whether the system must roll back, keep a pending state, or execute a compensating action.

### 6.1. Atomic transactions

If changes reside in the same transaction, a pre-commit failure usually must roll back all changes in that transaction. For example, creating an enrollment and decrementing capacity in the same transaction:

- Success: both enrollment and capacity update are committed.
- Pre-commit failure: no new enrollment exists and capacity remains unchanged.

Tests should inject failure at the right point and verify all related changes. Do not inspect only one table when business invariants span multiple data records.

### 6.2. Distributed workflows and compensating actions

A transaction spanning multiple services usually lacks a single shared database transaction. The system may use a saga or compensating workflow. Example:

1. Reserve seat.
2. Request payment.
3. Payment succeeds.
4. Error while confirming enrollment.
5. Execute refund or transition transaction to reconciliation-needed status per policy.

You cannot assume a database rollback command will undo a charge at an external provider. Specify exact compensating actions and verify final states of each system.

| Failure point | Side effects already occurred | Behavior to verify |
|---|---|---|
| Seat reservation fails | No successful reservation yet | Do not send payment request |
| Sending payment request fails before provider receives it | Reservation is held | Release or hold per confirmed retry policy |
| Provider collected money but response timed out | Charge may have occurred | Reconcile with same transaction ID; do not charge twice |
| Payment succeeded but confirming enrollment fails | Charge and reservation exist | Retry confirmation or compensate per saga; do not grant access while unconfirmed |
| Sending notification fails after successful enrollment | Enrollment and access already granted | Retry notification without recreating transaction or enrollment |

Each row is a failure test point. Record expected states and owners of each compensating action.

### 6.3. Retries and idempotency

Retries can create duplicate side effects if each processing attempt creates a new transaction or record. For operations that can be resent, identify the idempotency key or business identifier used to recognize the same request.

Scenarios to consider:

- Sending the same request twice with the same idempotency key.
- Provider resending the same callback.
- Consumer redelivering the same message after processing before committing the offset.
- Worker retrying after a timeout when the prior attempt may have already finished.
- Two concurrent requests operating on the same resource.

Outcomes must follow the contract: the same business request does not create extra charges, enrollments, or unintended access grants. The system may log multiple technical attempts, yet business outcomes must be properly deduplicated. Never assume the system guarantees exactly-once message delivery by default.

## 7. Testing Concurrency at Decision Points

A decision point relying on rapidly changing data must be tested under concurrent load. For instance, when only one seat remains and two learners submit requests together:

- Both might simultaneously read that one seat remains.
- If reservation is non-atomic, both might be accepted.
- The system must ensure final capacity does not exceed the limit.

A concurrency test needs to:

1. Set up a course with exactly one seat remaining.
2. Prepare two eligible learners.
3. Synchronize sending both requests as closely as possible.
4. Collect responses and correlation IDs from both.
5. Inspect active reservation counts, enrollments, waitlists, and final capacity.

Outcomes depend on policy. One learner may receive the reservation while the other enters the waitlist or is rejected. The invariant to preserve is that total held and confirmed seats never exceed capacity; no two valid reservations exist for the same final seat.

Do not rely on sequential test speed to assume contention occurred. Use synchronization mechanisms or load-testing tools capable of generating reliable concurrent requests.

## 8. Oracles and Evidence at Each Point

Each decision point and side effect needs an appropriate observation source. A table can be used:

| Point / step | What to prove | Oracle or evidence |
|---|---|---|
| D1: prerequisites | Eligible or missing-prerequisite branch chosen properly | Academic record, API response, and reason code |
| D2: capacity | Decision based on current seat count and reservation does not exceed limit | Reservation, seat count, transactions, or concurrency logs |
| D3: waitlist | Waitlist entry created only when policy is on and learner qualifies | Waitlist record and course status |
| S1: reservation | One reservation created with an expiration | Reservation ID, status, and `expires_at` |
| S2: payment | Request carries correct transaction ID, amount, and idempotency key | Request log, provider sandbox, and transaction record |
| D4: payment outcome | Succeeded, failed, and indeterminate distinguished | Callback, status query, and reconciliation |
| S3: confirm enrollment | Confirmed only after payment condition | Enrollment record and reservation status |
| S4: grant access | Access belongs to the right learner and course | Entitlement API and resource access attempt |
| S5: notifications/events | Correct type, recipient, and no duplicates | Outbox, event log, and notification store |

### 8.1. Using correlation IDs end-to-end

In a multi-service scenario, use a `correlation_id` or dedicated business ID to link:

- Enrollment request.
- Reservation.
- Payment request and outcome.
- Enrollment.
- Events.
- Notifications.

This allows filtering exact test effects in environments containing other data. If a system does not support end-to-end correlation IDs, record the linking identifiers across responses and logs.

### 8.2. When to conclude on asynchronous side effects

An event or email may be processed after the API returns its response. Tests must wait for completion conditions per contract, such as:

- Message processed by consumer.
- Reservation transitioned to final state.
- Outbox published.
- Notification store recorded the notification.

Do not use a fixed sleep if you can wait on conditions or states. If timeout expires before an outcome is determined, report the test as timed out or blocked per convention; do not treat not yet seeing a side effect as proof that it did not occur.

## 9. Determining Coverage for Business Scenarios

Do not merely count executed steps. Assess which branches and side effects have been verified.

| Coverage dimension | Question |
|---|---|
| Decision coverage | Has every possible outcome of decision points been tested? |
| Path coverage | Do main paths and high-risk paths have tests? |
| Side-effect coverage | Have all mandatory and prohibited side effects per branch been verified? |
| State coverage | Are initial, intermediate, and final states accurate? |
| Failure coverage | Are failures at each side-effect boundary handled properly? |
| Retry coverage | Do repeated requests, callbacks, and messages avoid duplicate business results? |
| Concurrency coverage | Do decisions over shared resources preserve invariants? |
| Traceability coverage | Is every test linked to a source rule or risk? |

### 9.1. Decision-branch coverage

For a decision point with two outcomes, you can measure the percentage of executed branches:

\[
\text{Branch coverage} =
\frac{\text{Number of executed branches}}{\text{Total number of in-scope branches}}
\times 100\%
\]

This metric indicates which branches ran, not that outcomes were correct. Report passed, failed, blocked, and unexecuted branches separately.

### 9.2. Side-effect coverage

A matrix between branches and side effects can be built. Example:

| Branch | Reservation | Payment | Enrollment | Access rights | Waitlist |
|---|---|---|---|---|---|
| Missing prerequisites | No | No | No | No | No |
| Full capacity, waitlist on | No | No | No | No | Yes |
| Seats available, payment succeeded | Yes then confirmed | Yes | Yes | Yes | No |
| Payment failed | Yes then released | Failed, no successful charge | Inactive | No | No |
| Payment outcome indeterminate | Held or handled per policy | Await reconciliation | Unconfirmed | Not granted | No |

Each cell must link to a test case or evidence. For "No" cells, include a negative assertion and observation source; do not leave cells blank, as it becomes unclear whether they were checked.

### 9.3. Prioritizing paths by risk

When the number of paths grows rapidly, prioritize:

- Branches with financial impact or access grants.
- Branches that could duplicate or lose data.
- Branches involving limited resources such as seats or inventory.
- Branches with third-party dependencies and timeouts.
- Branches with compensating actions or indeterminate states.
- Rarely executed branches where failure carries severe consequences.

Do not test every combination of every condition across every path if there is no interaction. Use decision tables, equivalence partitioning, boundary values, and risk assessment to choose meaningful combinations.

## 10. Splitting Overall Scenarios into Diagnosable Test Cases

One business scenario can form the basis for multiple test cases:

- Branch tests: verify a decision point selects the right branch.
- Side-effect tests: verify an action creates or avoids changes per contract.
- Integration tests: verify interactions between services at a boundary.
- Failure tests: inject errors at a step and verify rollback or compensation.
- End-to-end tests: verify critical business journeys across systems.

For instance, the paid enrollment scenario can be split into:

| ID | Objective | Appropriate test level |
|---|---|---|
| TC-BIZ-01 | Reject when missing prerequisites | API or integration |
| TC-BIZ-02 | Select waitlist when full and enabled | API or integration |
| TC-BIZ-03 | Atomically reserve seat when one seat remains | Integration or concurrency test |
| TC-BIZ-04 | Confirm enrollment after successful payment | Integration |
| TC-BIZ-05 | Release seat when payment is declined | Integration |
| TC-BIZ-06 | Reconcile on timeout when provider may have collected funds | Integration with sandbox or controlled simulation |
| TC-BIZ-07 | Handle duplicate callbacks without creating duplicate transactions or enrollments | API/integration |
| TC-BIZ-08 | Complete enrollment journey and access course | End-to-end |

Not every test needs to run through the UI. Direct data setup or API calls test individual branches faster, while end-to-end tests verify key user journeys and integrations.

## 11. Describing Test Cases by Decision Points and Side Effects

A business-scenario test case should explicitly record:

| Field | Content |
|---|---|
| ID and title | Identifier with main behavior or branch |
| Objective | Decision or side effect to verify |
| Source rule | Requirement, rule, or risk ID |
| Preconditions | User, object, configuration, and resource state |
| Data | Input values, isolated IDs, and correlation ID |
| Decision point | Evaluated condition and expected branch |
| Side-effect steps | Actions allowed to occur in order |
| Positive assertions | States, data, or events that must exist |
| Negative assertions | States or side effects that must be absent |
| Wait condition | Synchronous/asynchronous completion criteria |
| Evidence | Observation sources and linking identifiers |
| Postconditions | Final state and cleanup |

Example phrasing:

"Given a learner is logged in, meets prerequisites, and the course has exactly one seat remaining; when two learners submit enrollment requests concurrently, the system must reserve the seat for only one learner. The other is placed on the waitlist or rejected per policy. Total active reservations and confirmed enrollments must not exceed capacity. Only the accepted request may proceed to payment."

This phrasing defines conditions, actions, decision points, and invariants. Technical steps to synchronize the two requests and query data belong in the execution section of the test case.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only the final result | Unknown whether a wrong branch or wrong side effect caused the defect | Record states and evidence at key points |
| Treating every step as read-only | Misses data mutations or external service calls | Mark every side-effect step explicitly |
| Checking only the selected branch | Fails to catch actions from another branch still executing | Verify prohibited side effects as well |
| Executing side effects before checking conditions | May wrongly reserve seats, collect money, or grant access | Define decision and side-effect ordering per contract |
| Treating timeout as definite failure | Retries may create duplicate transactions | Distinguish failure, success, and indeterminate; reconcile before retrying |
| Ignoring duplicate callbacks or messages | Creates duplicate transactions, enrollments, or notifications | Test idempotency and deduplication |
| Assuming rollback covers external services | Internal data is undone while money remains charged | Verify sagas and compensating actions |
| Waiting an arbitrary fixed time | Flaky tests or false conclusions on asynchronous side effects | Wait on observable completion conditions per contract |
| Packing all paths into one huge test | Hard to diagnose and prone to state dependencies | Build focused branch, integration, and end-to-end tests |
| Not tracing decisions | Hard to update when policies change | Link each point and test to source rules |

## 13. Pre-Execution Scenario Review Checklist

- [ ] Business objective and scenario scope are clear.
- [ ] Every decision point has concrete conditions and branch outcomes.
- [ ] Out-of-scope assumptions are documented.
- [ ] Every side-effect step is marked.
- [ ] Timing and ordering of side effects are defined.
- [ ] Each branch has lists of side effects that must occur and must be absent.
- [ ] States before, during, and after each major impact are defined.
- [ ] Failures between steps have clear rollbacks or compensating actions.
- [ ] Timeouts are distinguished from failures and have reconciliation handling.
- [ ] Retries, duplicate callbacks, and duplicate messages are considered.
- [ ] Concurrent operations on limited resources are tested if relevant.
- [ ] Oracles and evidence are chosen for each decision point/side effect.
- [ ] Asynchronous processing completion criteria are defined.
- [ ] Test cases trace back to requirements, rules, and risks.
- [ ] Branch coverage and side-effect coverage are reported separately.

## Conclusion

Test design based on business scenarios requires seeing clearly where the system makes decisions and where the system creates changes. Decision points determine branches; side-effect steps alter data, resources, or related systems. By mapping flows, listing side effects per branch, testing both required and prohibited actions, and probing failures, retries, and concurrency at critical boundaries, the team can verify end-to-end behavior with clear evidence. Tracing every decision and side effect back to source rules keeps the test suite reliable as business requirements evolve.
