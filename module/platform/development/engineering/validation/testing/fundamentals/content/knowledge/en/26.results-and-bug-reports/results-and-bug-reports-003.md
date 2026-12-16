# Comparing Actual Results with Expected Results and Assumptions

A test for a ticket booking feature sends a request to hold seat A12 and receives an HTTP 200 response. Looking only at the status code, the tester might conclude the test passed. However, the response still contains the status `PENDING`, whereas the requirement states that the seat must be held successfully within the specified time limit and the booking must have a confirmation code. At the same time, a verification query shows that the seat is still marked `AVAILABLE`. The actual result partially resembles expectations, yet the overall behavior is not right.

Another case: a test checks that the total amount equals 100,000 VND, but the actual result is 100,000.0002 due to floating-point arithmetic. A tiny difference may fall within representation error and have no business impact. Comparing strictly without considering data types and rounding rules can cause false failures. Conversely, setting a tolerance that is too wide can hide a real discrepancy.

Therefore, test result analysis is not just looking at pass/fail. Testers must define a grounded **expected result**, collect the **actual result** from appropriate evidence, identify the **assumptions** being used, and evaluate discrepancies against the contract, risk, and execution context. A trustworthy conclusion must state what happened, what should have happened, what evidence supports the conclusion, and which assumptions remain unverified.

This lesson belongs to the **Results and Bug Reports** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It guides how to build expected results, observe actual results, compare across multiple dimensions, handle precision errors and unstable data, test assumptions, classify unclear results, and record evidence to support defect investigation.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish expected result, actual result, observation, assertion, and assumption.
2. Build expected results based on requirements, acceptance criteria, business rules, API contracts, or suitable oracles.
3. Collect actual results from responses, UI, logs, databases, events, and observed behavior.
4. Compare results across state, data, side effects, timing, ordering, and relevant non-functional attributes.
5. Handle differences due to rounding, precision, timezones, collection ordering, and volatile data.
6. Identify hidden assumptions and check their validity.
7. Distinguish pass, fail, blocked, skipped, inconclusive, and invalid environment.
8. Avoid changing expected results merely to match actuals or ignoring meaningful differences.
9. Store sufficient evidence to reproduce and investigate discrepancies.
10. Write clear, scoped test conclusions linked to requirements and risks.

## 2. Four Concepts to Distinguish

### 2.1. Expected Result

An **expected result** is the outcome or behavior that the system must exhibit when executing a test under defined conditions. It must be based on a reliable test basis, such as:

- Requirements and acceptance criteria.
- Approved business rules.
- API contracts or schemas.
- Security, performance, and operational policies.
- Agreed designs or specifications.
- An independent authoritative oracle.

An expected result can be a specific value, a status, a message, an exception, an event, or a measurement threshold.

Examples:

- With quantity 2 and unit price 50,000 VND, the line total must be 100,000 VND.
- An unauthorized user must receive a denial response and no transaction must be created.
- When payment is accepted, the booking transitions to CONFIRMED.
- The API must respond within the agreed time limit.
- A request with a repeated idempotency key does not create an additional logical transaction.

Expected results should not simply be what the tester thinks is reasonable. If there is no basis yet, explicitly record it as an assumption needing confirmation.

### 2.2. Actual Result

An **actual result** is the real outcome observed when running a test. It must be gathered from appropriate sources of evidence:

- Return values from functions or APIs.
- Content and state on the UI.
- Records saved in the database.
- Events emitted or received.
- Logs, traces, and metrics.
- Generated files or exported content.
- Processing time and resource usage.
- Observed behavior of integrated devices or services.

The actual result must reflect what happened, even when it is not what was predicted. Do not alter observed data to make it look like the expected result.

### 2.3. Observation and Evidence

An **observation** is what the tester observes at a point in time or during a check step. **Evidence** is the data or record supporting the observation and conclusion.

Examples:

- Observation: the screen displays "Booking successful".
- Evidence: screenshot, response ID, booking record, and timestamp.
- Observation: the API returns HTTP 409.
- Evidence: request/response with tokens removed, correlation ID, and corresponding logs.

One observation may not suffice for a conclusion. For example, a "Success" toast does not prove data was committed to the database. Choose evidence appropriate to the behavior being verified.

### 2.4. Assumption

An **assumption** is something temporarily taken as true to design, execute, or interpret a test, without having been fully verified yet.

Examples:

- The application clock and test runner clock both use UTC.
- A payment sandbox returns a synchronous response after receiving a request.
- Test data is not modified by another suite.
- The API returns lists in a fixed order.
- The test user has permission to access a feature.
- A monetary amount was rounded before being saved.

An assumption may be reasonable, but if it is false, the test result may be misinterpreted or the test may no longer be reliable.

## 3. Relationship Between Expected, Actual, and Assumptions

A test conclusion is formed from multiple elements:

~~~text
Requirement / contract / business rule
                 |
                 v
          Expected result
                 |
                 |       Assumptions
                 |      /     |      \
                 v     v      v       v
            Test conditions and setup
                 |
                 v
             Execute test
                 |
                 v
          Actual observations
                 |
                 v
        Compare with expected
                 |
                 v
     Pass / Fail / Inconclusive / Blocked
                 |
                 v
        Evidence and conclusion
~~~

Assumptions affect both execution conditions and how results are interpreted. Thus, when actual differs from expected, do not immediately conclude the product has a defect before checking the test basis, setup, data, and environment. At the same time, do not use unverified assumptions as an excuse to automatically dismiss a discrepancy.

## 4. Building Grounded Expected Results

The expected result is the reference point for comparison. A wrong expected result causes tests to report errors even when the product works properly.

### 4.1. Start from the Test Basis

For each test, identify the source defining the behavior:

| Test Objective | Appropriate Test Basis |
|---|---|
| Calculate order total | Business rules on price, discounts, taxes, and fees |
| API access permissions | Authorization policy and API contract |
| Payment confirmation | Payment contract and state transitions |
| Booking deadline | Requirements on deadlines and timezones |
| List sorting | API/UI contract on ordering |
| Response time | Performance requirement/SLO |
| Personal data handling | Privacy policy and security requirements |

Do not derive expected results solely from how the current code behaves. The implementation itself may contain the defect.

### 4.2. Turn Requirements into Observable Conditions

Vague requirement:

"The system must process payments fast."

A verifiable expected result needs clarification:

- Which operation is measured?
- From which start point to which end point?
- Which load and environment apply?
- What is the percentile or time limit?
- How are errors or timeouts counted?

When no threshold is agreed upon, testers should not invent a number and report fail. Note clearly that the requirement is insufficient to establish a measurable expected result and ask the requirement owner to clarify.

### 4.3. Break Expected Results into Aspects

A behavior often has multiple expected outcomes:

1. **Functional result:** business outcome.
2. **State:** persisted status.
3. **Side effects:** events, emails, payments, or notifications emitted.
4. **Error behavior:** error codes and error payloads per contract.
5. **Timing:** point in time or time limit.
6. **Security:** permissions and permitted data exposure.
7. **Non-functional behavior:** performance, stability, and resilience.

For example, "cancel booking successfully" may require status CANCELLED, the seat released, payment refunded per policy, a cancellation event emitted, and the user notified. Checking only HTTP 200 may miss critical expectations.

### 4.4. Define Expected Results for Error Cases

Expected results do not describe only the happy path. For each failure condition, define:

- Does the system reject or retry?
- Is the current state preserved?
- Are already-executed side effects rolled back?
- Is an audit record or error event created?
- Which error code does the client receive?
- Is any sensitive information leaked?

If the policy is unclear, record an assumption and request confirmation rather than choosing behavior arbitrarily.

## 5. Collecting Actual Results Properly

Actual results must come from observations aligned with expected results. One source may prove part of the behavior, but not all of it.

### 5.1. A Response Is Not Always the Final Result

For example, an API returns HTTP 202 Accepted. This may only mean the request was accepted, not that asynchronous work has finished.

To verify the final result, you may need to:

- Poll a status endpoint.
- Observe the completion event.
- Check state in a read model.
- Cross-check audit records.
- Wait for a condition with a defined timeout.

Expected results must distinguish "accepted" from "completed".

### 5.2. The UI May Not Reflect Saved State Yet

A UI notification may display before the server commits. A screen may use cached or optimistic data.

If the test objective is user experience, UI observation is necessary. If the objective is data integrity, add evidence from the API, database, or corresponding synchronization flow.

### 5.3. Logs and Traces Must Be Linked

When multiple requests run concurrently, isolated logs are hard to attribute to a specific test. Use correlation IDs, request IDs, or test run IDs to link:

- Request.
- Response.
- Service logs.
- Database operations.
- Events/messages.
- Downstream calls.

Save timestamps with timezones or a consistent UTC format. Before sharing evidence, strip tokens, secrets, and unnecessary personal data.

### 5.4. Observation Must Not Alter Behavior

A check can cause side effects if it calls an API again, updates state, or consumes messages. Prefer safe read sources, snapshots, or read-only queries. If a state-changing operation must be called, state it clearly in the test design and ensure data isolation.

## 6. Comparing Expected with Actual

Not all results are compared using strict equality. The comparison method depends on data type, semantics, and contract.

### 6.1. Exact Comparison

Use equality when the contract requires an exact value:

- Status codes.
- Fixed fixture IDs.
- Booleans.
- Integer counts.
- Error codes.
- Standardized text per specification.

Example:

~~~java
assertEquals(BookingStatus.CONFIRMED, actualStatus);
assertEquals(2, actualTicketCount);
assertEquals("PAYMENT_DECLINED", actualErrorCode);
~~~

Do not use strict equality for values whose precision or ordering is not guaranteed by the contract.

### 6.2. Comparison with Tolerance

For floating-point calculations, sensors, or computed results with allowable error, compare within a tolerance:

~~~java
assertEquals(expectedRatio, actualRatio, 0.0001);
~~~

Tolerance must have a basis:

- Algorithm precision.
- Device resolution.
- Business rules.
- Acceptable error defined in requirements.

Do not set a large tolerance just to make tests pass. Overly wide tolerances can hide defects.

### 6.3. Comparing Currency

Currency requires explicit units, scale, and rounding rules:

- VND may be represented in whole-dong units.
- Some currencies have different minor units.
- Tax or exchange-rate calculations may require rounding at each step or only on the final total.

Example using decimal:

~~~java
BigDecimal expected = new BigDecimal("750000.00");
BigDecimal actual = invoice.total();

assertEquals(0, expected.compareTo(actual));
~~~

`BigDecimal.equals` considers scale, whereas `compareTo` compares numeric value. The choice must match the contract. If scale is part of the formatting or API, check scale separately instead of ignoring it.

### 6.4. Comparing Time

Time comparisons need clarity on:

- Instant or local date/time?
- Which timezone?
- Are endpoints inclusive?
- Is precision seconds, milliseconds, or nanoseconds?
- Is clock skew allowed?

For example, two timestamps differing by 2 milliseconds may be equivalent under a contract that only guarantees second-level precision. However, if the system handles deadlines or transaction ordering, a small difference can be meaningful.

Do not strip timezones or truncate timestamps arbitrarily when requirements need to distinguish them.

### 6.5. Comparing Collections

Determine whether the collection requires:

- Same elements and same count?
- Same order?
- No duplicate elements?
- Extra elements allowed?
- Is pagination stable?

If the API does not guarantee ordering, compare element sets after normalizing by a key. If priority order is required behavior, compare exact ordering.

### 6.6. Comparing Strings and Payloads

JSON may have different property ordering yet carry the same semantics. Parse and compare structure if the contract does not mandate key order. However, for text content, digital signatures, or canonicalized payloads, byte-level equality may be required.

Do not arbitrarily strip whitespace, fields, or special characters. Normalize only when permitted by the test basis.

## 7. Handling Volatile Data and Dynamic Values

Some values change across runs even when core behavior does not:

- Auto-generated UUIDs.
- Timestamps.
- Request IDs.
- Unordered result lists.
- Masked personal data content.
- Load-dependent processing duration.

### 7.1. Distinguish Stable Parts from Variable Parts

Example response:

~~~json
{
  "bookingId": "bkg-7f3a",
  "status": "CONFIRMED",
  "createdAt": "2026-12-14T10:00:02.123Z",
  "requestId": "req-91a2"
}
~~~

If the test verifies that the booking is confirmed, the expected result can focus on status and mandatory business fields. `bookingId`, `createdAt`, and `requestId` can be checked by format, existence, or relationships rather than fixed values.

### 7.2. Do Not Ignore All Dynamic Fields

Dynamic fields sometimes carry critical information:

- IDs must be unique.
- Timestamps must fall within a reasonable range.
- Request IDs must match between logs and responses.
- Tokens must have appropriate audience and expiry.

Check properties instead of hardcoding specific values:

~~~java
assertNotNull(response.bookingId());
assertTrue(response.createdAt().isAfter(testStart.minusSeconds(1)));
assertEquals(requestId, response.requestId());
~~~

### 7.3. Snapshots and Golden Files

Snapshots are useful when output is large and structurally stable. However, automatically updating snapshots after every failing test can legitimize defects.

Before accepting snapshot changes:

1. Identify what changed.
2. Compare against requirements or contracts.
3. Distinguish valid changes from random data.
4. Review fields excluded from the snapshot.
5. Review the diff and record the reason for updating.

A snapshot is a stored expected result, not an automatic independent oracle.

## 8. Checking Assumptions Systematically

Assumptions often hide in setup, fixtures, environment, and interpretation. Write down anything that could alter the outcome.

### 8.1. Data Assumptions

Examples:

- Customer is always ACTIVE.
- Seat A12 is always AVAILABLE before the test.
- Coupon has not expired.
- No other booking holds the same seat.
- Amounts are already in VND.

How to verify:

- Check initial state via query or read API.
- Create isolated fixtures for the test.
- Use unique IDs per run.
- Check constraints and related data.

### 8.2. Environment Assumptions

Examples:

- The test is running against the right build.
- Feature flags have the expected values.
- Service timezone is configured properly.
- Dependency sandboxes use the right version.
- Credentials are valid and have the right permissions.

Record environment configuration, build/version, feature flags, and dependency endpoints. Do not record secrets in reports.

### 8.3. Timing and Synchronization Assumptions

Examples:

- Worker processes messages within 2 seconds.
- Scheduler ran before the test checked.
- System clocks are not skewed.
- Read model updated after write.

Use bounded synchronization conditions instead of arbitrary sleeps. If the SLA does not specify timing, distinguish test harness timeouts from product failures.

### 8.4. Permission and Identity Assumptions

An access-denial test is only valid if the identity actually holds the expected role and permissions. Check:

- User ID and tenant.
- Role/permissions.
- Token scopes.
- Account status.
- Resource ownership.

If a stale token or different session is used, the actual result may not reflect the condition the test intended to check.

### 8.5. Recording Assumptions in Test Records

An assumption should be recorded with:

- Description of what is assumed.
- Reason the assumption is needed.
- Impact if false.
- How to verify or who owns verification.
- Status: unverified, verified, or no longer applicable.

Do not record every obvious fact. Prioritize assumptions capable of changing the expected result or conclusion.

## 9. Distinguishing Product Discrepancies from Test Discrepancies

Actual differing from expected does not automatically prove a product defect. Investigate the source of discrepancy.

### 9.1. Common Sources of Discrepancy

1. **Product defect:** implementation does not meet requirements.
2. **Wrong expected result:** test basis was misunderstood or expected was miscalculated.
3. **Wrong test data:** data fails to meet preconditions.
4. **Wrong test setup:** incorrect configuration, dependencies, or fixtures.
5. **Environment issue:** network, external services, database, or resources unavailable.
6. **Timing/race:** test observed before processing completed or contention occurred.
7. **Wrong observation:** selected the wrong record, request, or log.
8. **False assumption:** something assumed true is actually false.

### 9.2. Investigation Sequence

- Confirm the test ran the right version and right test data.
- Read the expected result and trace back to the test basis.
- Check initial state.
- Link requests, responses, logs, and records by ID.
- Check environment and dependencies.
- Perform a controlled rerun to determine repeatability.
- Try an independent test or another oracle if available.
- Conclude the source of discrepancy with evidence.

Do not rerun endlessly until the test passes. One pass after multiple fails may indicate flakiness or a race condition and must be recorded.

### 9.3. Do Not Alter Expected Results Just to Turn Tests Green

When actual differs from expected, do not update expected solely because the current output changed. Before editing:

- Confirm whether the requirement changed.
- Check approval of the change.
- Assess impact on other tests and users.
- Store the reason and source of the new expected result.

If the requirement changed legitimately, update the test basis and expected result per change management. If the implementation is wrong, fix the product or log a defect.

## 10. Concluding Test Results

Not every run is simply pass or fail.

| Result | Meaning | Example |
|---|---|---|
| PASS | Actual meets all expected results within test scope | Booking CONFIRMED, ticket issued properly |
| FAIL | Reliable evidence shows actual violates expected | Booking still AVAILABLE after confirmation |
| BLOCKED | Cannot execute or conclude due to an obstacle | Payment sandbox unreachable |
| SKIPPED | Test intentionally bypassed per condition or config | Test runs only when feature flag is enabled |
| INCONCLUSIVE | Observations exist but evidence is insufficient to decide | 202 response but final status cannot be accessed |
| INVALID TEST/RUN | Setup, expected, or test procedure is wrong enough to invalidate results | Wrong tenant or wrong build used |

### 10.1. Pass Must Be Tied to Scope

A passing test only proves the expectations checked under those run conditions. It does not prove the whole feature has no defects.

For example, a test verifying the API returns `CONFIRMED` does not yet prove an email was sent or the database transaction is right. Reports must state scope and which expectations were actually checked.

### 10.2. Fail Must Point Out the Specific Discrepancy

A good fail conclusion records:

- Expected.
- Actual.
- Evidence.
- Run conditions.
- Repeatability.
- Impact or related risk.

Avoid writing "does not work" without describing the action and observed outcome.

### 10.3. Blocked Differs from Fail

If a test cannot run because the environment is unavailable, do not conclude the product failed. Record blocked, state the obstacle, and provide evidence. If that environment is the product's responsibility or part of the requirement, there may be a separate environment/operations defect.

### 10.4. Inconclusive Differs from Pass

When evidence is insufficient, do not select pass just to complete the report. State what was observed, what remains unverified, and the steps required to conclude.

## 11. Practice Example: Comparing Ticket Booking Results

### 11.1. Test Objective and Expected

Objective: when a customer confirms a booking with an accepted payment, the system confirms the booking and holds the right seat.

Test basis:

- Booking is in PENDING status.
- Seat A12 is AVAILABLE.
- Payment provider returns APPROVED.
- A seat may be assigned to at most one active booking.

Expected:

1. Checkout result is CONFIRMED.
2. Booking is saved in CONFIRMED status.
3. Seat A12 is held for that booking.
4. No other booking holds seat A12.
5. Event BookingConfirmed is emitted exactly once per contract.

Assumptions to verify:

- Fixture has no other booking holding A12.
- Payment stub returns the right response and creates no external side effects.
- Read model updates within the wait limit.

### 11.2. Actual Observations

After execution:

| Observation | Actual |
|---|---|
| HTTP response | 200 |
| Checkout result | CONFIRMED |
| Booking record | CONFIRMED |
| Seat record | AVAILABLE |
| Event count | 1 BookingConfirmed |

### 11.3. Discrepancy Analysis

The first three observations appear to meet expectations, yet the seat record remains AVAILABLE. This is a meaningful discrepancy because the invariant "one seat cannot be granted to two bookings" could be violated.

Before concluding:

1. Confirm the query reads the right seat ID, trip ID, and tenant.
2. Check which table/aggregate holds updated seat status per design.
3. Verify whether the read model has eventual consistency and whether the wait limit elapsed.
4. Check the transaction or event handler updating the seat.
5. Check whether another booking or fixture affected the data.

If after verifying the right data source and synchronization conditions the seat remains AVAILABLE, there is basis to log a defect. If the query read the wrong read model or did not wait for synchronization, the test may be inconclusive or setup/observation needs fixing.

### 11.4. Conclusion That Can Be Written

"Test FAIL: API returned CONFIRMED and booking record was saved as CONFIRMED, but seat A12 remained AVAILABLE past the contract synchronization deadline. Verified query used the right trip/seat/tenant and no other booking intervened. Evidence includes request ID, booking ID, seat ID, timestamp, and record snapshot. Investigate inventory update transaction or event handler."

This conclusion clearly separates parts that were right, the part that was wrong, and supporting evidence.

## 12. Recording Reproducible Evidence

Evidence should be sufficient for others to understand and verify the conclusion.

### 12.1. Minimum Information

- Test case ID and test name.
- Build/version/commit tested.
- Environment and relevant configuration.
- Test data ID and initial state.
- Steps or requests executed.
- Expected result.
- Actual result.
- Timestamp and timezone.
- Correlation/request ID.
- Necessary logs, responses, screenshots, or snapshots.
- Conclusion and remaining limitations.

### 12.2. Evidence Must Have Source and Timestamp

A screenshot without a timestamp or ID may be hard to link to a request. A log without a correlation ID may belong to a different run. Record the data source and collection time clearly.

### 12.3. Data Protection

- Mask tokens, passwords, API keys, and secrets.
- Keep only necessary personal information.
- Use synthetic or masked data when appropriate.
- Restrict access to evidence.
- Comply with organizational retention periods and policies.

Useful evidence does not need to contain the entire system dataset. Collect only enough to reproduce and prove the discrepancy.

## 13. Common Mistakes When Comparing Results

| Mistake | Consequence | Improvement |
|---|---|---|
| Deriving expected from current implementation | Tests can legitimize defects | Base on requirements or an independent oracle |
| Checking only HTTP status | Misses state and side effects | Check all outcomes belonging to the contract |
| Treating 202 as completed | Concludes before async processing finishes | Track final state |
| Exact floating-point comparison | False failures due to precision | Use grounded tolerance |
| Overly wide tolerance | Hides discrepancies | Tie tolerance to requirements/precision |
| Ignoring timezones | Incorrect time comparison | Specify instant, zone, and precision |
| Ignoring collection ordering | Misses ordering defects | Check per contract |
| Treating all dynamic fields as unimportant | Misses meaningful IDs/timestamps | Check properties and relationships |
| Editing expected to make tests pass | Hides changes or defects | Verify test basis and change process |
| Ignoring assumptions | Conclusions based on false premises | Record and verify critical assumptions |
| Rerunning until passing | Hides flakiness/races | Save every run and investigate cause |
| Choosing pass when evidence is missing | Overstates quality | Use inconclusive/blocked properly |
| Evidence lacks IDs or timestamps | Hard to correlate and reproduce | Store correlation ID, timestamp, and version |

## 14. Practice Exercises

### Exercise 1 – Distinguishing Expected and Actual

An API is required to return status `CONFIRMED` when payment is approved. The test receives `PENDING`. Identify expected, actual, and what to check next.

**Suggested answer:** Expected is CONFIRMED per contract; actual is PENDING. Check payment response, state transitions, request ID, initial data, and whether the response represents a transient state.

### Exercise 2 – Is the Expected Result Grounded?

A requirement says only "responds quickly"; the tester sets a 100 ms threshold and reports fail at 150 ms. What is the problem?

**Answer:** The expected result lacks an approved basis. Clarify threshold, load, percentile, environment, and measurement method before concluding.

### Exercise 3 – Comparing Currency

Expected is `100.00`, actual is `100.0`. Are the two values necessarily different?

**Answer:** Not necessarily. Determine whether the contract requires scale/format or only numeric value. For BigDecimal, `equals` and `compareTo` have different semantics.

### Exercise 4 – Handling Timestamps

Expected is `10:00 UTC`, actual displays `17:00` in timezone UTC+7. Can we conclude it is wrong?

**Answer:** Not yet. Convert to the same instant/timezone and verify the contract on display formatting.

### Exercise 5 – Checking Assumptions

A test assumes the seat list is always returned in ascending order, but the API does not guarantee ordering. What needs fixing?

**Answer:** Ungrounded assumption. If ordering is not part of the contract, compare by element set/key; if ordering is needed, the requirement must be specified.

### Exercise 6 – Classifying Results

A test sends a request successfully, but the payment sandbox is experiencing downtime, so the final result cannot be verified. Should we report pass, fail, or blocked?

**Answer:** Blocked if dependency downtime prevents execution; inconclusive if partial observations exist but evidence is insufficient. State the reason and scope clearly.

### Exercise 7 – Investigating Discrepancies

The UI displays booking CONFIRMED, but the database still shows PENDING. List hypotheses to check.

**Hints:** UI cache/optimistic update, reading wrong database/tenant, uncommitted transaction, eventual consistency, failed event handler, or UI showing stale data.

### Exercise 8 – Changing Expected Results

A requirement changes the shipping fee rule after tests were written. Should expected results be changed immediately so the suite passes?

**Answer:** Update only after confirming the requirement change is approved, assessing impact, and updating the test basis. Do not change expected solely based on new actuals.

### Exercise 9 – Writing an Evidence-Backed Conclusion

A test receives HTTP 200 and booking record CONFIRMED, yet event count is 0 while the contract requires emitting one event. Write the conclusion.

**Hints:** State expected event count 1, actual 0; attach booking/request/correlation ID, timestamp, and event inspection source. Verify event broker/read model and sync time before concluding a defect.

## 15. Result Comparison Checklist

- [ ] Expected derives from a valid requirement, business rule, contract, or reliable oracle.
- [ ] Test objective and expected scope are defined.
- [ ] Actual is collected from sources appropriate to the behavior under test.
- [ ] Observation and evidence are clearly distinguished.
- [ ] Initial state and test data have been verified.
- [ ] Critical assumptions are recorded and verified.
- [ ] Functional result, state, and required side effects have been compared.
- [ ] Precision, rounding, timezone, and ordering are handled per contract.
- [ ] Dynamic values are checked by appropriate properties, not arbitrarily hardcoded.
- [ ] Expected is not edited merely to match actual.
- [ ] Environment, build, feature flags, and dependencies have been considered.
- [ ] Results are accurately classified as pass/fail/blocked/skipped/inconclusive/invalid.
- [ ] Failures include expected, actual, evidence, and reproduction conditions.
- [ ] Evidence has appropriate timestamps, versions, and correlation IDs.
- [ ] Secrets and personal data are protected.
- [ ] Conclusions explicitly state limitations and unverified parts.

## 16. Takeaways

**Comparing test results means comparing actual results against grounded expected results, under defined conditions and assumptions.** Expected results must come from requirements, business rules, contracts, or reliable oracles. Actual results must be observed from appropriate sources. Logs, screenshots, or responses are evidence for part of a behavior; they do not automatically prove the entire flow completed.

When comparing, consider data semantics: equality, tolerance, rounding, timezone, ordering, and variable values. Verify assumptions about data, environment, timing, permissions, and dependencies; distinguish product defects from test, setup, or observation errors. Do not edit expected results to turn tests green and do not conclude pass when evidence is insufficient.

A good conclusion states expected, actual, discrepancy, evidence, run conditions, and limitations. When unable to conclude, use blocked or inconclusive properly. Test results are trustworthy only when others can understand the basis, verify the evidence, and reproduce the conditions that produced those results.
