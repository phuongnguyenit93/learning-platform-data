# Testing Interruptions, Resumption, and Repeated Operations

Business scenarios often span multiple steps, multiple screens, or multiple services. Along the way, users may lose connectivity, close the application, have their login session expire, encounter a payment error, or need to retry an operation. Backend services may also restart, process slowly, or redeliver an already received message. Testing only an uninterrupted happy flow from start to finish makes it easy to miss data loss, duplicate records, double execution of effects, or incorrect state recovery.

Test scenario design must examine what happens when a workflow is interrupted, the user returns and resumes, or an operation is sent multiple times. The objective is to verify that the system preserves business consistency, recovers according to defined rules, and produces no unintended side effects.

Three related situations must be distinguished:

- **Interruption:** the workflow stops before completion—for example, network loss, closing the browser, temporary service outage, or session expiration.
- **Resume / recovery:** the user or system continues the workflow from saved state, or restarts according to a defined rule.
- **Repeated action / retry:** the same request or event is sent again due to repeated user clicks, timeouts, retry mechanisms, or message redelivery.

A good scenario must describe the pre-interruption state, interruption point, how far data was persisted, recovery method, possible repeated operations, and the final outcome to verify.

## 1. Why Test Interruptions and Recovery?

In reality, workflows rarely run under ideal conditions. Users may switch networks, refresh the page, or return hours later. A request may have been processed by the server while the response never reached the browser. A service may persist data successfully and then fail before emitting an event to the next service.

Without testing these situations, the system can suffer from defects such as:

- A user enters lengthy data and loses everything when the session expires.
- An order was created while the UI showed an error; the user retries and creates a second order.
- Payment succeeded, yet order status remains Awaiting Payment.
- A registration is recorded twice because the user clicked the button repeatedly.
- The workflow resumes at the wrong step and skips a mandatory check.
- A task already completed, yet a redelivered message deducts inventory again.
- Data displayed after returning differs from the persisted data.
- The system allows resuming an already expired or cancelled workflow.

Testing interruption situations verifies three critical properties:

1. **Data durability:** data confirmed as saved must survive interruption per retention policy.
2. **Business consistency:** statuses, transactions, and related effects must reflect one coherent outcome.
3. **Retry safety:** repeated operations do not produce additional business effects outside rules.

This is not merely checking whether the app can reopen. Both pre-recovery and post-recovery business conditions must be verified.

## 2. Distinguishing Interruption, Cancellation, Failure, and Retry

These situations may look similar in the UI yet carry different meanings for data.

| Situation | Meaning | Testing question |
|---|---|---|
| Temporary interruption | Workflow stops unexpectedly but can continue | Is saved data still intact? |
| User-initiated cancellation | User requests to stop the workflow | How are resources released and states updated? |
| Business error | Conditions do not permit continuing | Does the system reject properly and keep data valid? |
| Technical error | A processing component fails | Is there rollback, retry, or pending state? |
| Retry | Resending operation after receiving no clear outcome | Does it create duplicate side effects? |
| Resume | Continuing from saved progress | Does the system restore the right step and data? |
| Restart | Creating a new workflow attempt | How is the old attempt handled and could they be confused? |

Do not treat closing a page as business cancellation unless requirements state so. Conversely, a "Cancel" button may have to release held seats, restore quotas, or record cancellation history. Use the exact definitions from requirements to design expected results.

## 3. Identifying Interruption Points in a Workflow

To design meaningful scenarios, first describe the business flow and identify points where the system can be interrupted. Each point can leave a different data state.

For example, a course registration workflow has steps:

~~~text
Select course
    |
    v
Enter learner info
    |
    v
Check eligibility and reserve seat
    |
    v
Confirm payment
    |
    v
Create official enrollment
    |
    v
Send confirmation
~~~

Interruption points to examine:

- After selecting a course but before entering info.
- After entering info but before saving a draft.
- After the system reserves a seat but before payment.
- After the payment gateway processes but before the browser receives a response.
- After enrollment is created but before sending notification.
- While the user returns and reloads enrollment status.

A critical interruption point is the boundary between two systems. For example, the payment gateway has charged the card while the application has not recorded the result. From the user's side, this is an uncertain outcome: the operation may have succeeded even though the UI received no response.

### 3.1. Mapping save points and commit points

Not all data entered in the UI is durably persisted. Identify:

- Data residing only in memory or UI state.
- Data saved as a draft.
- Temporarily reserved resources.
- Transactions confirmed at external systems.
- Official business records created.
- Side effects queued or completed.

A simple table helps the team choose test points:

| Step | Data or effect | Save/commit point | Risk upon interruption |
|---|---|---|---|
| Enter info | Learner details | May not be saved yet | Loss of entered data |
| Save draft | Registration draft | After save confirmation | Restoring wrong version |
| Reserve seat | Class capacity | Upon reservation success | Seat held too long or lost |
| Payment | Transaction | Upon gateway confirmation | Charged without being recorded |
| Create enrollment | Enrollment record | When business transaction commits | Duplicate or missing enrollment |
| Send notification | Email or in-app notice | Per queue/send status | Missed or duplicate send |

Terms such as "saved", "confirmed", and "completed" must be defined per the actual system. A request returning success does not necessarily mean all asynchronous effects have finished.

## 4. Designing Scenarios When a Workflow Is Interrupted

For each interruption point, identify the cause, timing, data state, and expected behavior when the user or system returns.

### 4.1. Network connection interruption

Common situations:

- Network drops before the request is sent.
- Network drops while the request is in transit.
- Server processed the request, but the response was lost.
- Connection recovers after an interval.
- User switches from Wi-Fi to cellular network.

The first three cases have different outcomes. If the request never reached the server, there may be no effect. If the server processed it while the response was lost, the effect may have already occurred. If the request was in flight, the client cannot infer the outcome solely from a connection error.

Test cases must verify that the system shows an appropriate status, allows querying outcomes before resending when needed, and prevents duplicate transactions.

### 4.2. Closing the application or browser

Test closing the application at these points:

- Before data is saved.
- After saving a draft.
- While sending a request.
- After the server commits but before the UI updates.
- While a workflow awaits an external service.

Upon reopening, the system must recover per policy: show the draft, resume the workflow, require re-login, or notify that the workflow expired. Do not assume all data must be auto-saved if requirements commit to saving only after the user clicks Save.

### 4.3. Login session expiration

A session may expire while the user is entering data or performing a transaction.

Verify:

- The system detects session expiration and prompts for re-authentication properly.
- Previously saved data is preserved per policy.
- Unsaved data is handled per published requirements.
- After logging back in, the user can resume if still authorized and the workflow has not expired.
- Permissions are rechecked upon resuming, avoiding using a stale session to execute a revoked permission.
- Requests sent while the session is expired produce no unintended business effects.

If the user was locked or permissions changed during the interruption, logging back in does not mean they are still allowed to continue the old operation.

### 4.4. Temporary outage of dependent services

A workflow may depend on payment, email, identity verification, shipping, or file storage services. When a service goes down, the system needs clear behavior:

- Reject immediately and preserve source state.
- Place the request in a pending-processing state.
- Retry automatically per policy.
- Allow the user to retry later.
- Execute a compensating action if an earlier effect already occurred.

Test cases must distinguish errors before an effect is recorded from errors after an effect was confirmed. For example, a timeout calling the payment gateway is insufficient to conclude payment failed.

## 5. Testing Resumption and Continuing Workflows

Recovery means bringing a workflow back to a state where it can safely resume or terminate after interruption. Resumption means allowing the user or system to continue from the saved point according to rules.

A resumption scenario must verify:

1. The right user and right workflow are restored.
2. Current state is loaded from the authoritative data source.
3. Saved data is displayed completely and accurately.
4. The system identifies the right next step.
5. Guards and permissions are re-evaluated.
6. Temporary resources remain valid or are released properly.
7. Completed actions are not repeated.
8. History and notifications accurately reflect what happened.

### 5.1. Recovering from a draft

Suppose a learner fills in personal and contact details, saves a draft, and closes the browser. Upon returning:

- The draft is matched accurately by account and workflow ID.
- Saved fields display properly.
- Unsaved fields are not assumed to exist.
- The draft is not turned into an official enrollment.
- The user can edit and save further if the workflow is still open.

Check empty fields, Unicode characters, file attachments, and interdependent fields. A restored screen where some fields are lost or reflect an older version is still a defect.

### 5.2. Recovering from an intermediate step

A workflow may have states like Awaiting Payment, Awaiting Approval, or Processing. Upon returning, the system must restore the proper business state rather than just remembering the last UI page.

For example, if the learner already paid successfully while enrollment is awaiting reconciliation, returning should show the confirmed status from the data source. Do not send the user back to the payment step as if no transaction existed, unless the workflow and transaction state allow continuing safely.

### 5.3. Recovering after workflow expiration

A draft or temporary seat reservation may have an expiration limit. When the user returns past the deadline:

- The system detects that the workflow expired.
- Temporary resources are released per rules.
- The user cannot resume using an expired reservation state.
- Data required for history is still retained per policy.
- The user is guided to start a new workflow if allowed.

Test just before, right at, and just after expiration if time boundaries affect behavior. Also specify the time zone, time precision, and time source used for decisions.

## 6. Designing Tests for Repeated Operations and Retries

Repeated operations can originate from users or systems:

- User clicks a button twice because UI responds slowly.
- Browser automatically resends a request after a network error.
- Mobile app retries when connectivity returns.
- Gateway or message broker redelivers a message.
- Worker processes a job multiple times after restarting.
- User resubmits a form because they did not see the first outcome.

What must be verified is the **business effect** of multiple submissions. Depending on the contract, the system may return the previous result, report already processed, or reject duplicates. However, the same operation must not create extra effects outside rules, such as creating two orders or charging twice.

### 6.1. Distinguishing a retry from a new business request

Two requests with identical content are not necessarily the same operation. A user may intentionally create two identical orders, or resend an old request because they do not know whether the first succeeded.

Systems typically need an operation ID, transaction ID, or idempotency key to recognize resends. Determine:

- Which key represents one business operation?
- Is the key scoped per user, endpoint, or operation type?
- How long is the key retained?
- How are two requests with the same key but different payloads handled?
- After the key expires, can an old request be resent?
- Which new identifier must an intentional new request use?

Do not merely compare request bodies to conclude two operations are identical. Identification rules must follow the system contract.

### 6.2. Testing idempotency

An idempotent operation produces equivalent business effects when executed once or multiple times with the same operation identifier.

For example, a request confirming a payment with the same transaction ID is resent. Expected results may be:

- Only one effective payment record.
- Order transitions state only once.
- Balance or collected amount is not added twice.
- System returns the previous result or duplicate response per contract.
- History records processing or resend attempts per design.

Idempotency does not mean every call must return the exact same HTTP status or body. What matters is not creating unintended extra business effects.

### 6.3. Same key with different payload

An important case is a resent request using the same idempotency key while data changes. For example, the first request asks to pay 500,000 VND, and the next uses the same key with 600,000 VND.

The system needs a clear rule: reject because the key is already bound to another payload, return the old result, or handle per another contract. Test cases should verify:

- No unintended second transaction is created.
- Data of the already recorded request is not altered.
- The response explains the conflict per UI or API contract.
- The key is not mistakenly rebound to a new payload.

### 6.4. Retry after timeout when outcome is indeterminate

This is the most error-prone situation. The server may have committed the transaction while the client timed out before receiving the response.

Scenario to test:

1. Send request with an operation identifier.
2. Allow the server to finish committing.
3. Drop the response before the client receives it.
4. Client resends with the same operation identifier.
5. System returns an appropriate result without executing the effect a second time.
6. Reconcile final status, record counts, and related effects.

If the system does not yet support retry identification, record this as a requirement or risk needing clarification. Never assume the client can be sure an operation failed simply because no response arrived.

## 7. Testing Partial Processing and Rollback

A multi-step workflow may partially complete before encountering an error. For example, the system reserved a seat but has not created an enrollment; charged money but has not updated the order; saved a record but has not sent a notification.

Classify each step into one of these groups:

- **Rollbackable:** data can be returned to prior state within the same transaction or by a compensating action.
- **Retryable:** action can be executed again without creating duplicate effects.
- **Not directly reversible:** requires a compensating action or separate handling process.
- **Pending:** system holds an intermediate state until an outcome arrives from a dependent component.

For instance, if reservation succeeded while payment failed, the system may release the seat immediately or hold it for a window. If payment succeeded while enrollment creation failed, the system may retry creating enrollment or route the transaction to reconciliation. These decisions must come from business requirements.

### 7.1. Check table by commit point

| Interruption point | State before error | Recovery behavior to verify |
|---|---|---|
| Before saving draft | Data only in UI | Per policy, unsaved data may be lost; no phantom record created |
| After saving draft | Draft already written | Reload exact data and resume if still valid |
| After reserving seat | Seat temporarily held | Hold or release on schedule, no duplicate hold |
| After payment succeeds | Payment gateway confirmed | Reconcile and record exactly one transaction |
| After creating enrollment | Official record committed | Do not create a second record on retry |
| Before sending notification | Business operation completed | Resend notification via queue mechanism without exceeding allowed retries |

### 7.2. Testing rollback and compensating actions

Rollback reverts data within a transaction scope to its prior state. A compensating action creates a new transaction to address an effect that already occurred, such as refunding after an order is cancelled.

Test cases must check:

- Which data is rolled back.
- Which external effects cannot be rolled back directly.
- Whether the compensating action is created exactly once.
- How intermediate states are displayed.
- When a compensating action fails, whether the system tracks and retries it.
- Whether history holds enough info to trace both the original action and the compensating action.

Do not require everything to revert to its initial state if business rules require preserving history or transaction evidence. Expected results must describe the correct business state after recovery.

## 8. End-to-End Scenarios: Course Registration and Payment

Suppose a learner registers for a course with limited capacity. The workflow covers choosing a class, entering info, reserving a seat, paying, and creating official enrollment. Below are illustrative scenarios to convert into test cases.

| Scenario ID | Interruption or repetition point | Preconditions | Outcome to verify |
|---|---|---|---|
| BS-01 | Closing browser after saving draft | Draft saved, workflow still valid | Return to exact draft and data |
| BS-02 | Network loss before sending reservation request | No request processed by server yet | No unintended reservation created |
| BS-03 | Lost response after successful reservation | Server reserved the seat | Queryable state, retry does not double-reserve |
| BS-04 | Session expires before payment | Seat is currently held | Re-authenticate and handle reservation TTL properly |
| BS-05 | Timeout after successful payment | Payment gateway confirmed | No double charge, enrollment reconciled |
| BS-06 | Clicking confirm enrollment twice | Enrollment created on first attempt | Only one effective enrollment |
| BS-07 | Email service temporarily down | Enrollment completed | Enrollment stays valid, notification retried per mechanism |
| BS-08 | Returning after reservation expired | Old workflow expired | Cannot continue with old reservation |
| BS-09 | Two devices continue the same workflow | Same account, same workflow ID | No silent overwrite or duplicate effects |
| BS-10 | Cancelling while payment is processing | Indeterminate transaction exists | Handled per cancellation, reconciliation, and refund rules |

These scenarios are a starting list, not default rules for every platform. Each outcome must be confirmed in the specification. For instance, a system may allow resuming on two devices with version control, or permit editing on only one device at a time.

### 8.1. Detailed test case: timeout after successful payment

**TC-REC-05 — Recovering outcome after payment timeout**

- **Related requirement:** A payment transaction already confirmed by the payment gateway must not be recorded or charged a second time when the client resends the request.
- **Scenario:** BS-05.
- **Preconditions:** Registration order is Awaiting Payment; payment operation identifier is unused; simulated payment gateway can confirm transactions.
- **Data:** Payable amount 1,200,000 VND; unique transaction ID; stable idempotency key for the operation.
- **Execution steps:**
  1. Send payment request with the prepared idempotency key.
  2. Allow the payment gateway to confirm the transaction and record success.
  3. Drop the response to the client after the transaction is confirmed.
  4. Reopen the page or restore connection.
  5. Query transaction status or resend request with the same idempotency key per contract.
  6. Reconcile enrollment status, transaction, and amount.
- **Expected result:** System recognizes the transaction already succeeded; does not charge or record money twice; enrollment updates per workflow; charged amount is 1,200,000 VND; final state and history are consistent; client receives a clear outcome.
- **Evidence:** Transaction ID, idempotency key, API responses, enrollment status, payment record, and count of recorded business effects.

This test must control when the response drops. Merely disconnecting the network randomly leaves uncertainty over how far the request progressed and makes results hard to reproduce.

### 8.2. Detailed test case: clicking confirm multiple times

**TC-REC-06 — Preventing duplicate enrollment on repeated confirmation**

- **Related requirement:** One registration workflow creates only one effective enrollment record for the same learner and same class per uniqueness rule.
- **Scenario:** BS-06.
- **Preconditions:** Learner is eligible; class has seats; no corresponding enrollment exists yet; form data is valid.
- **Data:** Valid learner ID and class ID; same operation identifier across resends if the API supports it.
- **Execution steps:** Send two confirmation requests nearly concurrently or perform controlled repeated clicks; then reload enrollment status.
- **Expected result:** Only one effective enrollment exists; capacity decrements by exactly one; no duplicate payment or notification outside rules; responses reflect already-processed or conflict outcomes per contract.
- **Evidence:** Enrollment record count, remaining seats, transaction IDs, history, and each request's response.

If business rules allow a learner to register for multiple classes or re-register after cancelling, the uniqueness key must include the proper scope. Do not apply "one learner has only one enrollment" unless requirements specify so.

## 9. Testing Recovery Across Multiple Devices and Sessions

Users may open the same workflow on desktop browsers, mobile phones, or multiple tabs. This creates risks of data overwrites and competing operations.

Situations to consider:

- Opening the same draft in two tabs, editing in both, and saving.
- Logging into the same account on two devices and continuing a workflow.
- One device completes an operation while the other holds stale data.
- One session is revoked while another session is operating.
- Two devices send the same confirmation request.
- One device cancels the workflow while the other continues.

Systems may use version control, edit locks, conflict detection, or update-precedence rules. Test cases must verify the actual mechanism:

- Is a warning shown when data changed in another session?
- Is stale data silently overwritten?
- Is state reloaded accurately from the server?
- Are business actions executed at most per rules?
- Can users resolve conflicts and proceed safely?

Do not assume the system must merge all changes automatically. If requirements grant exclusive edit rights to one session, tests must verify the other session is rejected or switched to read-only mode.

## 10. Designing Data and Environments to Reproduce Interruptions

Interruption scenarios are hard to test without controlling state and timing. Prepare suitable data and tools so tests are reproducible.

### 10.1. Data to record

- Workflow, order, or enrollment ID.
- User ID and required roles.
- Initial state and saved data.
- Transaction ID or idempotency key.
- Creation time, duration, and expiration timestamp.
- Count of sent requests or events.
- Outcomes from dependent services.
- Resource states such as held seats, quotas, or inventory.

Use separate data per run so an earlier test does not affect the next. For retry tests, reuse the exact operation identifier within the same scenario; for new business operations, generate new identifiers per rules.

### 10.2. Creating controlled interruptions

Depending on the environment, you can use:

- Test proxies to drop or delay requests/responses.
- Stubs or mocks of dependent services to return timeouts, errors, or slow responses.
- Configuration toggles to disable/enable a test service.
- Browser automation tools to close tabs or reload pages at deterministic points.
- Simulated clocks or controllable timestamps to test expiration.
- Event emitters to send duplicates, out-of-order events, or concurrent events.
- Test hooks at commit boundaries to simulate process crashes.

Do not rely on random disruptions if the goal is testing a specific boundary. Record how the fault was injected, when it occurred, and evidence showing how far the request had been processed.

### 10.3. Cleaning up data after testing

After each scenario, identify which data must be preserved for inspection and which can be cleaned up. Do not delete evidence before verifying:

- Whether duplicate orders or enrollments were created.
- Whether payment was recorded multiple times.
- Whether held seats or quotas were released.
- Whether pending messages finished processing.
- Whether history is fully traceable.

Test data should be labeled or placed in isolated namespaces to avoid impacting other people's data.

## 11. Tracing Interruption and Recovery Scenarios

A scenario should link to requirements, interruption points, recovery mechanisms, and specific test cases. A matrix can take this form:

| Requirement ID | Interruption point | Recovery behavior | Scenario | Test case |
|---|---|---|---|---|
| REQ-REG-01 | After saving draft | Reload saved data | BS-01 | TC-REC-01 |
| REQ-REG-02 | Lost response during reservation | Query and avoid double-reserving | BS-03 | TC-REC-02 |
| REQ-PAY-01 | Timeout after payment commit | Recognize prior transaction | BS-05 | TC-REC-05 |
| REQ-REG-03 | Duplicate enrollment confirmation | Single enrollment effect | BS-06 | TC-REC-06 |
| REQ-REG-04 | Return after expiration | Cannot continue with old hold | BS-08 | TC-REC-08 |
| REQ-NOTIFY-01 | Notification service outage | Resend via queue mechanism | BS-07 | TC-REC-07 |

IDs in the table are illustrative examples. In projects, use real requirement and test case IDs. One requirement can link to multiple scenarios; one scenario can have multiple test cases for different interruption points.

Traceability helps answer:

- Which requirements need resumption guarantees?
- Which commit points already have recovery tests?
- Which cases test retries and idempotency?
- Which scenarios still lack reproducible fault-injection methods?
- Which requirements, workflows, and test cases are affected by a found defect?

## 12. Evaluating Scenario Coverage

Do not simply count scenarios. Check whether the test suite covers critical interruption types, commit boundaries, and recovery outcomes.

The following dimensions can be tracked:

- **Interruption-point coverage:** points before/after saving, holding resources, committing, and external effects have been examined.
- **Cause coverage:** network loss, timeouts, app closure, session expiration, service failures, and restarts.
- **Recovery coverage:** resumption, restarting, expiration, rollback, retries, and compensating actions.
- **Repeated-operation coverage:** sequential resends, concurrent sends, same key with different payload, and redelivered messages.
- **Consistency coverage:** record counts, amounts, seat counts, statuses, and post-recovery history.
- **Device/session coverage:** multiple tabs, multiple devices, or revoked sessions if in scope.

A tracking sheet can use statuses Not Analyzed, Designed, Executed, Passed, Failed, or Blocked. Distinguish written test cases from executed test cases. A scenario is marked "Covered" only when suitable test cases exist along with confirming evidence.

## 13. Test Case Template for Interruptions, Resumption, and Repeated Operations

| Component | Content to record |
|---|---|
| Test case ID | Unique code |
| Requirement ID | Source requirement or business rule |
| Business scenario ID | Related end-to-end scenario |
| Interruption point | Step or commit boundary where failure occurs |
| Cause | Network loss, timeout, app closure, session expiration, service error... |
| Pre-interruption state | Saved state and data |
| Recovery action | Return, resume, query, retry, rollback, or compensate |
| Operation identifier | Request ID, transaction ID, or idempotency key if applicable |
| Execution steps | Steps to inject and handle interruption |
| Expected result | Final state, data, responses, and effects |
| Evidence | Logs, APIs, records, events, and execution counts |
| Cleanup | Data to preserve and data safe to delete after verification |

A test case should clearly state the timing of the interruption relative to the commit operation. Saying "disconnect network during payment" is insufficient because it does not clarify whether the gateway received the request, charged funds, or sent the outcome.

## 14. Common Mistakes

**Checking only whether the app reopens:** Seeing the UI open does not prove saved data is accurate or the workflow can resume safely. Verify business state and authoritative data.

**Not distinguishing unprocessed requests from committed requests with lost responses:** The two cases require different recovery outcomes. Control the interruption point and capture commit evidence.

**Retrying with a new identifier:** This can turn a retry into a new business operation and create duplicate transactions. Use the exact identifier required by the retry contract.

**Checking only responses without checking effects:** A request may return an error yet still create a record or charge money. Reconcile data and post-processing effects.

**Treating page closure as workflow cancellation:** Closing the UI may just be an interruption. Distinguish it from an explicitly confirmed business cancellation.

**Ignoring TTLs on temporary resources:** Reservations or sessions can expire while the user is away. Test before, at, and after expiration timestamps.

**Not testing duplicate messages or events:** The system may receive the same event multiple times after restarts. Verify business effects are not doubled.

**Not testing compensating actions:** If an effect cannot roll back, the system may need to refund or release resources. Test both the compensation outcome and its retryability.

**Relying on random faults:** Uncontrolled network disconnects leave uncertainty on which step stopped. Inject interruptions at deterministic points and preserve evidence.

**Not cleaning up or isolating data:** One run can alter seat counts, quotas, or history for the next run. Use isolated data and verify before cleaning up.

## Conclusion

Testing interruptions, resumption, and repeated operations verifies that a business workflow remains consistent when users or services cannot complete a flow uninterruptedly. Testers must identify save and commit points, inject controlled interruptions, check recovery behavior, evaluate retries and idempotency, and reconcile states, data, and external effects. When each scenario links to requirements and has reproducible evidence, the team can clearly detect risks of data loss, duplicate transactions, and faulty state recovery.
