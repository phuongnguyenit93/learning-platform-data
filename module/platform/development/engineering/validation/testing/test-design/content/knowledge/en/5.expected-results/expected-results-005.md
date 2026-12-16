# Verifying the Absence of Unintended Side Effects

A test case must not only confirm that the system performed what was requested. It must also confirm that the system did not cause unauthorized changes. A rejected request might return the right error code yet silently create an order, reserve inventory, send a notification, or record a charge. A data read operation might return the right content to an authorized user while simultaneously exposing another account's data. If only the primary response is checked, these defects slip right through.

A **side effect** is a change or behavior arising outside the direct result returned by an operation—such as updating data, emitting events, sending notifications, calling external services, creating resources, or altering a related object's state. Side effects can be a mandatory part of the business flow. The testing question is which side effects are intentionally permitted and which side effects must be absent.

In test design, expected results need to describe both what must happen and what must not happen. Deliberate absence testing helps verify data integrity, atomicity, authorization, safe retryability, and reliability of error paths. Evidence must be clear enough to distinguish "no side effect occurred" from "side effect has not been observed yet".

## Learning Objectives

After this lesson, learners can:

- Identify direct, indirect, synchronous, and asynchronous side effects.
- Distinguish mandatory side effects from unintended side effects.
- Identify invariants and states that must remain unchanged when an operation fails or is rejected.
- Write expected results containing both positive assertions and negative assertions.
- Select appropriate observation sources to prove a side effect did not occur.
- Design tests for transactions, messages, notifications, integrations, retries, and unauthorized access.
- Control observation timing, background data, and isolation to avoid false conclusions.
- Link test cases with requirements, contracts, and execution evidence.

## 1. Side Effects and Expected Results

When an operation is executed, testers typically observe the primary outcome through an API response, screen content, or returned status. However, that operation can affect many other components.

For example, when a learner enrolls in a course, the system may:

- Create an enrollment record.
- Decrement remaining seat count.
- Emit an enrollment succeeded event.
- Send a confirmation email.
- Update activity history.
- Call a payment service if the course is paid.

These changes are not automatically unintended side effects. If requirements specify they must occur, they are part of the expected result. Conversely, if the learner is ineligible and the request is rejected, creating an enrollment record or decrementing seat count is an unintended change.

### 1.1. Classifying Side Effects

| Side Effect Type | Examples | Typical Observation Method |
|---|---|---|
| Data change | Creating, editing, deleting records; updating balance or seat count | Data queries, before/after snapshots, state-reading APIs |
| State change | Transitioning order to Confirmed or account to Locked | Status API, state transition history, domain events |
| Financial impact | Creating charges, refunds, holds, or incurring fees | Transaction ledger, transaction ID, payment gateway reconciliation |
| Event or message emission | Pushing messages to queue, writing events to outbox, firing webhooks | Event log, message broker, outbox, or test consumer |
| External communication | Calling email, SMS, payment, storage, or analytics services | Mocks/spies, request logs, integration logs |
| User notifications | Sending email, SMS, push notifications, or in-app notifications | Test mailbox, notification store, mock gateway |
| Resource usage | Creating files, sessions, locks, background jobs, or temporary resources | Resource lists, job logs, cleanup status |
| Audit logging | Creating audit logs, access history, or change trails | Audit store, security logs |

Audit logging is technically a side effect, yet it is often mandatory behavior. A rejected request may be required to create an audit record for security while prohibited from creating an order or transaction. Therefore, a blanket assertion like "no records created" cannot be used; you must specify precisely which record types are allowed and which are forbidden.

### 1.2. Synchronous vs. Asynchronous Side Effects

**Synchronous side effects** occur during request processing and can usually be observed immediately after the response, such as a record updated within the same database transaction.

**Asynchronous side effects** occur after the primary request has completed, such as a worker reading a message and then sending an email, updating reports, or syncing data to another system. A successful or failed API response does not necessarily indicate that all background impacts have finished.

For asynchronous side effects, it is necessary to determine:

- Which event triggers background processing.
- Which component receives and processes the event.
- Maximum time limit or completion condition per contract.
- How to determine whether an effect has occurred, has not occurred, or is pending.
- How duplicate, delayed, or retried messages are handled.

Do not conclude a side effect is absent merely by checking right after the response before its designed processing time.

## 2. Defining What Must Happen and What Must Be Absent

Before writing a test case, translate requirements into two result groups:

1. **Positive assertion:** what the system must execute or return.
2. **Negative assertion:** what the system must not execute or must not alter.

For example, when a learner is ineligible to enroll in a course:

| Group | Expected Result |
|---|---|
| Must occur | API returns an appropriate error explaining the unmet condition |
| Must occur | Record an audit event for the rejected enrollment attempt if required by policy |
| Must be absent | Do not create an enrollment record |
| Must be absent | Do not decrement remaining seats |
| Must be absent | Do not emit an EnrollmentCreated event |
| Must be absent | Do not send an enrollment confirmation email |
| Must be absent | Do not create a charge or payment request |

A complete expected result needs to specify object, scope, timing, and condition. "Do not send email" is still ambiguous if the system could send email from a worker a few seconds later. It can be stated more clearly as: "Within the processing window defined for rejected requests, no enrollment confirmation message carrying the request's correlation ID exists in the notification store or test mailbox."

### 2.1. Identifying Invariants to Preserve

An **invariant** is a condition that must always hold within a defined scope, even when an operation fails. Example:

- Total confirmed enrollments do not exceed capacity.
- Balance remains unchanged when a payment transaction is rejected prior to charging.
- A transaction ID creates at most one recorded charge.
- Users cannot alter data outside their ownership.
- A rejected order does not enter Confirmed status.
- A failed request leaves no unreleased temporary resources if cleanup is required by contract.

Invariants need clear scope. For instance, "balance remains unchanged" must indicate which account, which balance type, comparison timing, and whether processing fees are permitted. If the business requires writing an audit log or incrementing an attempt counter, those changes may be allowed even though primary business data must remain unchanged.

### 2.2. Separating Permitted Changes from Prohibited Changes

An inventory table helps avoid omissions:

| Object or Channel | When Operation Succeeds | When Operation Is Rejected or Fails |
|---|---|---|
| Primary business record | Created or updated per request | Not created or unchanged per contract |
| Related data | Consistently updated if specified | Preserved or rolled back if required |
| Domain events | Emit appropriate success event | Do not emit success event; may emit rejection event if specified |
| User notifications | Send appropriate notification type | Do not send confirmation notification; may send error notice if required |
| Financial transactions | Record exact amount and status | Do not charge or refund outside rules |
| Audit log | Record action and actor | May record rejection or blocked access |
| Temporary resources | Held or released per lifecycle | Cleaned up if operation fails to complete |

Do not assume all systems share the same policy. Use requirements, specifications, API contracts, event contracts, and data rules as the basis. If sources do not yet specify which changes are allowed, log confirmation questions before using them as an oracle.

## 3. Process for Designing Absence Verification

Follow these steps to turn a rule into a provable test case:

1. **Identify the action under test.** Clearly state operation, actor, target object, and trigger conditions.
2. **Read contracts and business rules.** Determine direct results, mandatory side effects, and prohibited side effects.
3. **List potentially affected objects.** Review primary data, related data, state, transactions, events, messages, notifications, external services, and resources.
4. **Select invariants.** Explicitly write which values or states must stay unchanged, along with scope and comparison timing.
5. **Establish initial state.** Create clean data, capture snapshots or baseline values, and use a dedicated correlation ID for the execution.
6. **Trigger the scenario.** Execute success, rejection, timeout, retry, or failure per scenario.
7. **Observe all relevant channels.** Check responses, data, events, messages, notifications, external calls, and audit logs per policy.
8. **Wait for the right observation condition.** For asynchronous processing, wait until completion or the defined time limit; do not use an arbitrary wait duration to conclude.
9. **Compare against expected results.** Confirm required side effects occurred, prohibited side effects remained absent, and invariants still hold.
10. **Save evidence and clean up test data.** Record correlation ID, timestamps, snapshots, logs, and results; cleanup must not erase needed evidence.

A good test case includes both setup steps and observation methods. If access to required data sources or integration channels is unavailable, document the verification limitation rather than asserting no side effect occurred.

## 4. End-to-End Example: Rejecting Enrollment When a Course Is Full

Suppose a course has a maximum capacity of 30 people. Once 30 people are enrolled, new requests must be rejected. The illustrative contract specifies:

- **ENR-01:** API returns error code `CAPACITY_REACHED` when no seats remain.
- **ENR-02:** Rejected requests create no enrollment record and do not decrement seat count.
- **ENR-03:** Only successful enrollment requests emit `EnrollmentCreated` and send confirmation email.
- **ENR-04:** Every enrollment attempt, including rejected ones, creates an audit record containing actor, course, timestamp, and outcome.

### 4.1. Establishing Initial State

Set up a course with capacity 30 and 30 enrolled learners. Select a 31st learner with no enrollment record in the course. Record:

- Maximum capacity: 30.
- Enrollment record count before operation: 30.
- Remaining seats before operation: 0.
- Test learner's enrollment status: not enrolled.
- `EnrollmentCreated` events matching the test correlation ID: 0.
- Confirmation emails matching the test correlation ID: 0.
- Audit records matching the new attempt: 0.

Baselines help separate pre-existing data from data generated by the test. Do not merely count total emails or events in a shared environment because data from other tests can skew results.

### 4.2. Expected Results

| Observed Component | Expected Result After Operation |
|---|---|
| API response | Returns `CAPACITY_REACHED` |
| Test learner's enrollment record | Does not exist |
| Total enrollment count | Remains 30 |
| Remaining seats | Remains 0 |
| `EnrollmentCreated` event | Not emitted for rejected request |
| Enrollment confirmation email | Not sent to test learner |
| Audit record | Exactly one rejection record with details per ENR-04 |
| Course state | Remains open for enrollment or in initial state per test data |

Key point: the audit record must appear, while the success event and confirmation email must be absent. Checking only "no new records" would cause the test case to report falsely because the audit record is a required side effect.

### 4.3. Test Case Description

| Field | Content |
|---|---|
| ID | TC-ENR-NEG-001 |
| Objective | Verify rejected enrollment request creates no success side effects |
| Preconditions | Course has capacity 30; 30 enrollments already exist; test learner is not enrolled |
| Data | Dedicated `course_id` and `learner_id` for test; unique `correlation_id` |
| Execution steps | Send enrollment request for test learner; save response and `correlation_id` |
| Positive results | API returns `CAPACITY_REACHED`; audit record captures rejected attempt |
| Negative results | No new enrollment, no seat count change, no `EnrollmentCreated`, and no confirmation email |
| Evidence | API response, before/after data snapshots, event log, notification store, and audit record |
| Traceability | ENR-01, ENR-02, ENR-03, ENR-04 |

This test case can be extended by sending two concurrent requests when only one seat remains. In that case, verify that only one request is enrolled, the other is rejected, total enrollments do not exceed 30, and only one corresponding success event exists.

## 5. Choosing Oracles to Prove Absence

Verifying absence is harder than verifying presence. If a record exists, you can query and find it. If no record is found, you must still be sure you queried the right place, the right ID, the right time window, and after processing finished.

### 5.1. Observation Sources

| Observation Source | What It Can Prove | Limitations to Note |
|---|---|---|
| API response | Error code, status, and returned data | Does not prove absence of backend changes |
| Data snapshot or query | Presence or absence of records, fields, and relations | Requires right database, committed transaction, and filters |
| Event store or outbox | Whether events were recorded within observation scope | Events might go through another broker or not yet be forwarded |
| Message broker or test consumer | Whether messages were sent, received, processed, or not processed | Must account for retries, dead-letter queues, and retention |
| Mock/spy of external service | Call count, arguments, and call order in test | Only proves interactions within mock scope; does not prove real system received no other requests |
| Notification store or test mailbox | Whether notifications were created/sent | Must wait for background processing and match right recipient and type |
| Audit log | Recorded actions and actors | Audit logs may be written in a separate pipeline and arrive with delay |
| Metrics and tracing | Call counts, errors, timings, and component paths | Missing telemetry does not prove behavior did not happen |

Prioritize oracles closest to the contract and side effect being verified. If requirements forbid calling the payment gateway, inspecting a payment client mock/spy in integration tests may fit. If you need to prove no actual charge occurred, check the transaction ledger or sandbox payment gateway via supported channels.

### 5.2. Before-and-After State Comparison

For queryable data, save a baseline before the operation and compare afterward. Example:

| Property | Before | Expected After | How to Conclude |
|---|---:|---:|---|
| Enrollment count | 30 | 30 | Did not increase |
| Remaining seats | 0 | 0 | Did not decrease |
| Test learner records | 0 | 0 | None created |
| Success events by `correlation_id` | 0 | 0 | None emitted |
| Rejection audit records by `correlation_id` | 0 | 1 | Recorded exactly once |

For large datasets, compare scoped fields and records rather than dumping the entire database. Clearly identify fields that can validly change such as `updated_at`, audit timestamps, or retry counters. Comparing entire objects without excluding valid system fields can cause false test failures.

### 5.3. Observation Scope and Conclusion Timing

A negative assertion must have observation bounds. Example:

- No new transaction record for the request ID in the database after the transaction ends.
- No confirmation message in the outbox or broker after the publisher completes.
- No confirmation email in the notification store after the notification pipeline finishes processing.
- No request to the payment service throughout the execution traced by `correlation_id`.

If background processing has an SLA, use the completion point or time limit per contract. If the system uses eventual consistency, wait for a defined synchronization condition—such as consumer offset passing the message or processing status reaching a terminal state. Using only a fixed sleep duration without an observation condition can produce flaky tests.

## 6. Side Effects in Error and Retry Scenarios

Many side-effect bugs emerge when the system fails mid-way or reprocesses a request. Dedicated tests should be designed for these scenarios.

### 6.1. Operations Rejected Before Starting

If input is invalid or the user lacks permission, the system usually must reject before creating business changes. Verify:

- No business object is created or modified.
- No success event is emitted.
- No success notification is sent.
- No external service is called if the contract specifies pre-validation.
- Security or audit logs may be written per policy.

For example, a learner without permission to view another person's report might receive 403; the system must not return data, create an export file, or record a successful download. If policy requires logging rejected access audits, the audit record must still exist.

### 6.2. Failures Occurring Mid-Transaction

An operation may update multiple records. If one step fails, the system may need to roll back all changes to preserve atomicity.

For example, paid enrollment involves creating an enrollment, holding a seat, and creating a payment request. If holding the seat fails, determine whether the contract requires rolling back the enrollment and creating no charge. Test cases should deliberately inject failures at each potential failure point and verify the final state of all related objects.

Do not assume every distributed system has a single cross-service ACID transaction. A system may use sagas or compensating workflows. In that case, expected results may involve a sequence of intermediate states followed by reversal, refund, or resource release. Tests must verify the final outcome and specified compensating actions.

### 6.3. Timeouts and Retries

A timeout does not prove the operation on the receiving side did not happen. The target service may have finished processing while the response was lost. When the caller retries, the system must adhere to contracts regarding idempotency or unique request IDs.

Typical checks:

- Send the same request with the same idempotency key multiple times.
- Simulate timeout after the target service has processed the request.
- Retry after response loss.
- Resend identical callbacks or messages.
- Send two concurrent requests with the same business key if covered by contract.

Expected results may be that only one business transaction is created, subsequent calls return the previous result, no duplicate notifications occur, and no duplicate charges or reservations arise. If the system is allowed to log each retry attempt, distinguish technical logs from business transactions.

### 6.4. Cancellation or Compensation

An operation may succeed partially and then be cancelled. Testing must distinguish:

- Actions that occurred and must be retained.
- Actions that occurred and must be compensated.
- Actions that have not occurred and must remain absent.
- Audit trails that must be saved to explain the process.

For example, when enrollment has reserved a seat but payment fails, the system may transition enrollment to Payment Failed and release the seat. Historical records may still remain for auditing; what must be absent is an active enrollment state or a successful charge. Do not use a criterion like "no records remain" if the design requires retaining history.

## 7. Side Effects and Access Control

For security testing, unintended side effects can include data leaks or modifications to resources the user has no permission for. Expected results must include both rejecting the action and neither exposing nor modifying data.

Example: learner A attempts to access learner B's private document:

| Item | Expected Result |
|---|---|
| Response | 403 or 404 per resource disclosure policy |
| Returned content | Contains no content, filename, or sensitive metadata of B |
| B's data | Not modified, deleted, or altered in permissions |
| Export resources | No file or download link created for A |
| Access success event | Not emitted |
| Security audit | May record denied access per policy |

Test multiple access channels, not just the UI screen. If an API returns an error yet a file was generated in storage or a download link was issued, the system still has a bug. For resources accessible via direct URL, verify permissions at the resource download endpoint.

## 8. Avoiding False Conclusions When Verifying Absence

Negative assertions easily yield unstable results if background data, timing, or observation scope is uncontrolled.

### 8.1. Test Data Must Be Isolated

Use dedicated identifiers for users, orders, courses, transactions, and correlation IDs. If data is shared across tests, another test could create a record or message of the same type, causing negative assertions to fail. Conversely, cleaning up too early might delete traces the test needs to check.

Prioritize:

- Creating test-specific fixtures.
- Attaching `correlation_id` or `test_run_id` to requests and supported data.
- Filtering by exact user, object, action type, and time window.
- Capturing baselines right before the operation.
- Cleaning up data after saving evidence.

### 8.2. Avoid Overly Broad Negative Assertions

Do not check "no emails were sent in the system" when the environment has other tests and users. Check "no email of type `EnrollmentConfirmation` for the `learner_id` and `correlation_id` of this attempt".

Do not check "database unchanged" if the system is permitted to write audit logs, update access timestamps, or increment retry counters. List the fields and tables that must stay unchanged alongside permitted changes.

### 8.3. Distinguish "Did Not Happen" from "Has Not Happened Yet"

For asynchronous side effects, a "not yet seen" state can mean:

- The event has not been emitted yet.
- The event was emitted but not yet processed by the consumer.
- The consumer is retrying.
- Data was written but is not yet visible due to eventual consistency.
- The test is querying the wrong place or wrong key.

Only conclude "did not happen" after checking the right source and completion conditions per contract. If the observation timeout expires without being able to determine, the result should be blocked or inconclusive—with evidence and limitations—rather than automatically PASS.

### 8.4. Do Not Over-Depend on Internal Details

Side-effect checks must be deep enough to prove behavior, yet should not tie tests to uncommitted implementation details. If the contract only requires not creating a transaction, the test can check the transaction ledger or state-reading API; it need not depend on internal table names if storage structure might change.

Mocks and spies are helpful for checking interactions, but do not replace evidence in real systems when the goal is verifying the full integration flow. Choose observation levels aligned with risk and contracts.

## 9. Template for Expected Results Containing Negative Assertions

The following template can be used when writing test cases:

**After [actor] performs [action] under [preconditions], the system must [direct result]. The system must create/update [permitted side effects]. The system must not create/update/emit/send [prohibited side effects]. Invariants [list] must remain true. Verify via [observation sources] within [observation condition or deadline].**

Example:

"After a learner submits an enrollment request for a full course, the API must return `CAPACITY_REACHED`. The system must record an audit record for the rejected attempt. The system must not create an enrollment, emit `EnrollmentCreated`, send a confirmation email, or create a payment request. Total enrollments and remaining seats must remain unchanged. Verify using API response, data snapshot, event log, notification store, and audit record by `correlation_id` after processing completes."

### 9.1. Checklist for a Test Case

- [ ] Action and trigger conditions are identified.
- [ ] Permitted side effects are listed.
- [ ] Prohibited side effects are listed.
- [ ] Invariants and scope of data to remain unchanged are specified.
- [ ] Baseline and dedicated run identifier are established.
- [ ] Oracles are chosen for each potentially affected channel.
- [ ] Completion conditions or observation window are defined for asynchronous processing.
- [ ] Retries, timeouts, or duplicate handling are checked where relevant.
- [ ] Valid audit/logging is distinguished from unauthorized business changes.
- [ ] Sufficient evidence is saved for others to re-verify the conclusion.

## 10. Traceability and Result Reporting

Negative assertions need traceability just like other expected results. A matrix can link requirements, side effects, and evidence:

| Source ID | Rule | Side Effects That Must Be Absent | Permitted Side Effects | Test Case / Evidence |
|---|---|---|---|---|
| ENR-02 | Reject when full | No enrollment created, no seat decrement | No business changes | TC-ENR-NEG-001; before/after snapshots |
| ENR-03 | Emit event only on success | No `EnrollmentCreated`, no confirmation email sent | No success notification | TC-ENR-NEG-001; event log and notification store |
| ENR-04 | Record every attempt | Not applicable | Rejection audit record present | TC-ENR-NEG-001; audit record by `correlation_id` |

When a requirement changes—for example, specifying that a notification email be sent even when enrollment is rejected—update the permitted side-effects list, expected results, test cases, and traceability matrix. Do not keep old negative assertions once new policy permits that behavior.

In execution reports, record separately:

- Positive assertions passed or failed.
- Negative assertions passed or failed.
- Observation channels checked.
- Observation start/end time and completion conditions.
- Evidence, correlation IDs, and data scope.
- Observation limits or unavailable dependencies.

A test case passes only when all mandatory assertions pass. If the API returns the right error code yet still creates a transaction, the test case must FAIL. If a queue cannot be observed because the environment lacks permissions, the result cannot be counted as PASS for message assertions.

## Conclusion

Verifying the absence of unintended side effects helps detect defects invisible from an operation's primary response alone. To reach reliable conclusions, designers must separate permitted and prohibited side effects, define invariants, establish baselines, choose oracles for each channel, and observe until processing completes. When expected results include both what must occur and what must remain absent, test cases better protect data, transactions, access permissions, and user experience.
