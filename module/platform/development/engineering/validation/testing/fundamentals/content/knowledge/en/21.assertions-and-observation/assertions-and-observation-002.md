# Distinguishing Code Execution from Behavioral Verification

## 1. A Passing Test Does Not Necessarily Verify the Right Behavior

A team developing a Booking API adds a rule prohibiting two Confirmed bookings from overlapping in the same room. A test calls the booking creation function, execution flows through the overlap-check branch, the database receives a record, and the test finishes with no exceptions. The coverage report shows that the overlap-check line was executed.

Yet the test never checks whether an overlapping booking is actually rejected. If the function always returns success, the test can still pass because no assertion verifies the business outcome.

This is a critical distinction:

- **Code execution:** the program executed a line, branch, or path.
- **Behavior verification:** the test observed the outcome and compared it against what must happen according to authoritative requirements or rules.

Code coverage answers "which code ran?". Assertions and oracles answer "is the behavior right?". A reliable test needs both triggering the behavior under test and verification strong enough to detect when that behavior is wrong.

In the **Assertions and Observation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you design meaningful assertions, distinguish execution coverage from behavioral verification, and evaluate whether a test can actually catch defects.

After this lesson, you will be able to:

1. Explain why executing a line of code does not mean its behavior has been verified.
2. Distinguish code coverage, observation, expected result, oracle, and assertion.
3. Design assertions grounded in requirements and observable outcomes.
4. Select appropriate assertions for output, state, interaction, exception, invariant, and asynchronous behavior.
5. Identify weak assertions, tautologies, false positives, and over-specification of implementation details.
6. Use branch coverage, condition coverage, and mutation testing to assess test quality.
7. Write tests with actionable failure messages, isolated data, and stable results.
8. Evaluate the scope of claims a passing test actually supports.

**Running scenario (learning example):** a room-booking application with `BookingService`, `RoomRepository`, `NotificationGateway`, and `CalendarProvider`. Rules, IDs, and code in this lesson are teaching examples; real projects must use approved test bases and contracts.

## 2. How Do Code Execution and Behavior Verification Differ?

### 2.1. Code Execution Only Shows Where the Program Went

When a test invokes a function, the runtime executes part of the program. Coverage tools can record:

- Which lines were executed (line coverage).
- Which conditional branches were taken (branch coverage).
- Which boolean sub-expressions evaluated to true/false (condition coverage).
- Which paths in a measured path model were traversed (path coverage).
- Which functions or methods were invoked (function coverage).

This is useful information for finding untriggered code. However, it does not on its own say whether the outcome is right or wrong.

### 2.2. Behavior Verification Checks What Users or Systems Receive

Behavioral verification requires specifying:

1. Initial conditions.
2. Action or input.
3. Expected result per the test basis.
4. Trustworthy observation point.
5. Comparison or assertion.
6. Evidence and scope of conclusion.

For example, with two overlapping bookings, the expected behavior may be that the second request is rejected per the API contract, no new booking is created, and no Confirmed event is emitted. The test must verify these outcomes, not just invoke the overlap-checking function.

### 2.3. Example of a Test That Executes Code Without Verifying Behavior

~~~typescript
it("checks overlapping bookings", async () => {
  await bookingService.createBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });
});
~~~

This test executes a single call. If the framework does not require assertions, the test can pass as long as no exception is thrown. It does not verify:

- Whether the booking was created properly.
- Whether its status is correct.
- Whether the overlap rule works.
- Whether data was persisted.
- Whether an event was emitted.

The test name mentions overlap, yet the body does not test overlap. A test name does not replace assertions.

### 2.4. Example with Behavioral Assertions

~~~typescript
it("rejects a booking that overlaps an existing booking", async () => {
  await bookingService.createBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });

  await expect(
    bookingService.createBooking({
      roomId: "ROOM-A",
      start: "2026-05-10T09:30:00Z",
      end: "2026-05-10T10:30:00Z"
    })
  ).rejects.toMatchObject({
    code: "ROOM_TIME_CONFLICT"
  });

  const bookings = await repository.findConfirmed("ROOM-A");
  expect(bookings).toHaveLength(1);
});
~~~

This example verifies both the error response per contract and the final data state. In a real project, ensure the repository is an appropriate observation source, initial data is isolated, and the error code belongs to the test basis.

### 2.5. Two Questions Must Be Answered Separately

| Question | Appropriate Evidence | What Cannot Be Inferred Automatically |
| --- | --- | --- |
| Was the code executed? | Coverage report, trace, instrumentation | That behavior is correct |
| Is the behavior right? | Assertions against oracle, state/evidence | That every code branch ran |
| Is the test sensitive to faults? | Mutation testing, negative controls | That zero defects remain |
| Has the scope been covered? | Traceability, condition/risk coverage | Absolute quality |

High coverage with weak assertions creates a false sense of security. Good assertions on one branch also do not prove other branches were tested.

## 3. Assertion, Observation, Expected Result, and Oracle

### 3.1. Observation — What Is Observed

An observation is a value or event recorded after execution:

- The API returns status 201.
- The booking has status `Confirmed`.
- The database contains booking ID `BK-1001`.
- `NotificationGateway` receives a send command.
- The duration calculation function returns 90.
- A worker processes an event.

Observations must include source and context: build, test data, timestamp, environment, and collection method.

### 3.2. Expected Result — What Should Happen

The expected result describes what must happen according to requirements, acceptance criteria, business rules, or contracts.

For example: if two time intervals for the same room overlap, the new request must be rejected and no `Confirmed` booking created.

Expected results should not be derived from actual results after the test runs. Taking actual output as the expected value removes independence from the comparison.

### 3.3. Test Oracle — Basis for Determining Correctness

An oracle is a source or mechanism used to evaluate actual outcomes. It can be:

- A concrete value in a specification.
- A business formula.
- A state model.
- An invariant.
- An API contract.
- An approved example.
- An independent reference implementation.
- An approved metamorphic relation.

For example: a half-open interval rule `[start, end)` specifies that two bookings touching at a boundary do not overlap. An oracle can compute the overlap condition from the two intervals and compare against the final state.

### 3.4. Assertion — Checkable Claim

An assertion is a check in a test confirming that an observation satisfies the expected result or a required property.

Example:

~~~typescript
expect(response.status).toBe(201);
expect(response.body.status).toBe("Confirmed");
expect(savedBooking.id).toBe(response.body.bookingId);
~~~

Each assertion should be meaningful for the test's claim. More assertions are not automatically better; what matters is checking the right conditions with enough sensitivity to catch the target faults.

### 3.5. Relationships Among Concepts

~~~mermaid
flowchart LR
    A["Test basis / requirement"] --> B["Expected result / oracle"]
    C["Action / code execution"] --> D["Observation"]
    B --> E["Assertion: compare"]
    D --> E
    E --> F["Pass / Fail / Inconclusive"]
~~~

Without a test basis, expected results may be mere guesses. Without observations, assertions have no data to check. Without assertions, a test may execute without producing a behavioral verdict.

## 4. Structure of a Test with Clear Assertions

### 4.1. Arrange — Setup

Set up initial state, data, dependencies, and environment:

- Create room `ROOM-A`.
- Create a `Confirmed` booking from 09:00 to 10:00.
- Use an authorized Employee account.
- Specify build and timezone.
- Prepare real repositories/services or appropriate test doubles.

Arrange must establish the exact conditions of the test so it does not inadvertently test a different state.

### 4.2. Act — Execute the Action

Perform the primary action the test aims to verify:

- Create an overlapping booking.
- Cancel a booking.
- Modify an occurrence.
- Call an API.
- Run a calculation function.

A test may contain multiple actions if they form a deliberate scenario, but avoid combining unrelated behaviors that make failures hard to localize.

### 4.3. Assert — Verify

Compare actual results against expected results:

- Response code and body.
- Final state.
- Data created or not created.
- Events or interactions.
- Exceptions and error codes.
- Invariants that must hold.

### 4.4. Teardown — Cleanup

Clean up data and resources according to policy:

- Delete test records if permitted.
- Close connections.
- Stop simulated workers.
- Revoke test tokens.
- Delete temporary files.

Do not clean up before assertions complete or before saving evidence needed for investigation.

### 4.5. Structural Example

~~~typescript
it("creates a confirmed booking for an available room", async () => {
  // Arrange
  const room = await fixtures.createAvailableRoom("ROOM-A");
  const request = {
    roomId: room.id,
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  };

  // Act
  const response = await api.createBooking(request);

  // Assert
  expect(response.status).toBe(201);
  expect(response.body.status).toBe("Confirmed");

  const saved = await repository.findById(response.body.bookingId);
  expect(saved).toMatchObject({
    roomId: room.id,
    status: "Confirmed"
  });
});
~~~

This is an illustrative example. Assertions on persistence are only appropriate if database reads are a permitted observation point and the test objective includes saving the booking.

## 5. Common Types of Assertions

### 5.1. Output Value Assertions

Check function output or response values:

~~~typescript
expect(calculateDuration(540, 630)).toBe(90);
expect(response.status).toBe(201);
expect(response.body.bookingId).toEqual(expect.any(String));
~~~

Verify meaningful values. Checking only data type may be insufficient if requirements mandate specific content.

### 5.2. State Assertions

Verify the final state of an object:

~~~typescript
expect(booking.status).toBe("Cancelled");
expect(booking.cancelledAt).not.toBeNull();
~~~

If state spans multiple related fields, check invariants across them. For example, a `Cancelled` booking must no longer count as occupying a room slot under business rules.

### 5.3. Interaction Assertions

Check that a collaborator was called or not called, with the appropriate call count and arguments:

~~~typescript
expect(notificationGateway.send).toHaveBeenCalledTimes(1);
expect(notificationGateway.send).toHaveBeenCalledWith(
  expect.objectContaining({ bookingId: "BK-TEST-01" })
);
~~~

Interaction assertions fit when the call is part of a contract or a required side effect. Do not assert every internal call if they are merely implementation details that can change without affecting external behavior.

### 5.4. Exception Assertions

Verify that an invalid operation is rejected with the right type and information:

~~~typescript
await expect(
  bookingService.createBooking(overlappingRequest)
).rejects.toMatchObject({
  code: "ROOM_TIME_CONFLICT"
});
~~~

Checking only "some exception occurred" is usually weak. A database failure or null reference could also make the test pass when the expected outcome is a business validation error.

### 5.5. Invariant Assertions

An invariant is a property that must always remain true within a defined scope.

Examples:

- No two `Confirmed` bookings overlap for the same room.
- Each occurrence belongs to exactly one series.
- A `Cancelled` booking does not occupy a slot.
- Total occurrences do not exceed the limit.
- A booking's tenant must match the room's tenant.

~~~typescript
const confirmed = await repository.findConfirmedByRoom(roomId);

for (let i = 0; i < confirmed.length; i++) {
  for (let j = i + 1; j < confirmed.length; j++) {
    expect(overlaps(confirmed[i], confirmed[j])).toBe(false);
  }
}
~~~

Invariants must be derived from the test basis. Do not invent a plausible-looking rule and treat it as an expected result.

### 5.6. Contract/Schema Assertions

Verify that a response or message conforms to a schema:

- Required fields exist.
- Data types are right.
- Enum values belong to allowed sets.
- Forbidden fields are not leaked.
- Version/contract matches.
- Error responses follow a consistent structure.

Schema validation does not replace business assertions. A schema-valid response can still contain the wrong status or amount.

### 5.7. Timing and Ordering Assertions

Verify:

- Events are emitted after commit.
- Timestamps fall within allowed bounds.
- Retries do not create duplicates.
- Operations do not complete before prerequisites.
- Event ordering matches the contract when ordering is required.

Check ordering only when the system guarantees it. If event processing uses eventual consistency without ordering guarantees, expectations must reflect the actual contract.

### 5.8. Log/Audit Assertions

When auditing is a requirement:

- Correct actor.
- Correct resource ID.
- Correct action.
- Traceable timestamp.
- No secrets or prohibited data logged.
- Denied actions logged according to policy.

Do not assert arbitrary internal log wording if the format is not a stable contract.

## 6. Strong Assertions and Weak Assertions

### 6.1. Strong Assertions Tie to Specific Expectations

Weak example:

~~~typescript
expect(response).toBeTruthy();
~~~

A response exists, yet it could be 400, 500, or carry the wrong body.

Stronger example:

~~~typescript
expect(response.status).toBe(201);
expect(response.body.status).toBe("Confirmed");
expect(response.body.roomId).toBe("ROOM-A");
~~~

These concrete assertions verify the contract and relevant data. You still need to assess whether the test must verify persistence or side effects.

### 6.2. Common Forms of Weak Assertions

- Checking only that an object is non-null.
- Checking only that an array has elements.
- Checking only that status is in the 2xx range.
- Checking only for any exception.
- Checking only that call count is greater than zero when exactly one call is required.
- Checking only an overall snapshot without knowing which fields matter.
- Assertions unrelated to requirements.
- Expected values derived from actual results.

### 6.3. Comparison Examples

| Weak Assertion | Issue | More Targeted Assertion |
| --- | --- | --- |
| Response is truthy | Does not check status/body | Status and fields per contract |
| Array is non-empty | Could return the wrong record | Verify ID, room, time, and status |
| Exception thrown | Wrong error type still passes | Error code/type and no side effects |
| Mock was called | Multiple calls still pass | Exact call count and arguments |
| Duration greater than 0 | Wrong duration still passes | Equals expected per rule |
| Full snapshot | Easy to overlook important changes | Assertions on key business fields |

### 6.4. Overly Broad and Overly Strict Assertions

- **Overly broad:** fails to catch significant discrepancies.
- **Overly strict:** verifies details outside the contract, causing tests to break on harmless refactors.

For example: asserting that a service must call three private helpers in exact order locks down the implementation. If the contract only requires sending one notification after commit, verify that behavior instead of internal helper structure.

## 7. False Positives, False Negatives, and Ineffective Assertions

### 7.1. False Positives in Testing

In testing contexts, a false positive typically means a test reports Pass even though behavior is wrong or the test did not actually check the claim.

Causes:

- Overly weak assertions.
- Test does not traverse the critical condition.
- Expected value generated from actual output.
- Mocks/stubs return results that bypass the logic under test.
- Test verifies only status code and ignores state.
- Test is skipped while the pipeline reports green unclearly.

### 7.2. False Negatives in Testing

A false negative is a test reporting Fail even though behavior is actually compliant with the contract, often caused by:

- Assertions depending on unguaranteed ordering.
- Timestamp comparisons with inappropriate tolerances.
- Unstable test data/environments.
- Snapshots changing due to unrelated metadata.
- Mock expectations locking down implementation details.
- Async assertions running before the system reaches its final state.

### 7.3. Tautological Assertions

An assertion is tautological or non-independent when the expected value is computed from the exact code under test.

~~~typescript
const actual = calculateDiscount(order);
expect(actual).toBe(calculateDiscount(order));
~~~

The same implementation is used on both sides of the comparison. If the implementation is buggy, both values remain equal.

Build expectations from an independent test basis:

~~~typescript
const actual = calculateDiscount(order);
expect(actual).toBe(15000);
~~~

The value `15000` is valid only if calculated according to approved rules and documented test inputs.

### 7.4. Vacuous Assertions

A test can pass because the checked condition is never applied or the dataset is empty:

~~~typescript
const failures = results.filter(x => x.status === "Failed");
expect(failures.every(x => x.hasEvidence)).toBe(true);
~~~

If `failures` is empty, `every` returns `true`. If the goal is to verify that failures record evidence, assert the count as well or ensure test data produces the corresponding cases.

### 7.5. Skipped or Unawaited Assertions

Some frameworks handle assertions asynchronously. If you fail to return or `await` a promise, the test may finish before the assertion runs and errors may be missed.

~~~typescript
it("checks async result", async () => {
  await expect(loadBooking()).resolves.toMatchObject({
    status: "Confirmed"
  });
});
~~~

Read the framework documentation to use async assertion APIs properly. Never leave promises rejecting after the test has ended.

## 8. Code Coverage and Its Limits

### 8.1. Line Coverage

Line coverage indicates the percentage of lines executed at least once across a test suite.

A line can execute without assertions verifying the outcome. Therefore line coverage is an execution indicator, not direct proof of correctness.

### 8.2. Branch Coverage

Branch coverage checks control-flow branches such as true/false of `if` statements or `switch` cases.

Example:

~~~typescript
if (roomAvailable) {
  confirmBooking();
} else {
  rejectBooking();
}
~~~

Running both true and false branches increases branch coverage. Yet tests still need assertions verifying that the true branch creates the booking correctly and the false branch does not create a booking or emit erroneous events.

### 8.3. Condition Coverage

Condition coverage checks that each atomic condition evaluates to true and false within a logical expression.

~~~typescript
if (isOwner && isConfirmed && isBeforeDeadline) {
  cancelBooking();
}
~~~

Inputs must be designed so conditions evaluate to both values while business outcomes are verified. Condition coverage does not automatically ensure every combination of conditions was tried.

### 8.4. Path Coverage

Path coverage considers execution paths through a program. The number of paths can grow rapidly, especially with loops, recursion, and combinations of conditions. Full path coverage is usually impractical for large programs.

Select critical paths based on risk, requirements, and control over test data.

### 8.5. Comparison Table

| Metric | Primary Question | Limitation |
| --- | --- | --- |
| Line coverage | Which lines ran? | Does not prove assertions are correct |
| Branch coverage | Which branches ran? | Does not test all input combinations |
| Condition coverage | Did sub-conditions take true/false? | Does not prove business outcomes |
| Path coverage | Which paths were executed? | Path count can explode |
| Requirement coverage | Which requirements have linked tests? | Linked tests may not have run |
| Risk coverage | Which risks have evidence? | Depends on quality of risk model and oracles |

### 8.6. Do Not Target Coverage Without Considering Quality

A target such as 80% line coverage can help uncover untested code areas, but it should not be the sole quality criterion. A module with 95% coverage and weak assertions can still miss severe defects.

Combine:

- Code coverage.
- Requirement/test basis traceability.
- Risk coverage.
- Assertion reviews.
- Mutation testing.
- Defect history and exploratory findings.

## 9. Mutation Testing: Checking Whether Tests Catch Faulty Changes

### 9.1. What Is Mutation Testing?

**Mutation testing** creates small, deliberate variants in code—called mutants—to assess whether the test suite detects those faulty changes.

Example of changing a condition:

~~~typescript
// Original
if (duration >= minimumDuration) {
  allowCancellation();
}

// Mutant
if (duration > minimumDuration) {
  allowCancellation();
}
~~~

If a test at the exact 120-minute boundary still passes against the mutant, the test suite may be missing assertions or boundary tests.

### 9.2. Killed and Survived Mutants

- **Killed mutant:** at least one test fails because the faulty change was detected.
- **Survived mutant:** the test suite still passes; tests may lack conditions or sufficiently strong assertions.
- **Equivalent mutant:** a code change that does not alter observable behavior within the considered domain; not every surviving mutant represents a test gap.
- **Invalid/uncompilable mutant:** a variant that does not produce a valid runnable program; must be classified separately per tool rules.

Mutation score is typically calculated as killed mutants over mutants considered valid and non-equivalent. Exact formulas depend on the tool and project conventions.

### 9.3. Mutation Testing Is Not Absolute Proof

Mutation testing can uncover weak assertions, yet:

- Mutants only simulate certain fault classes.
- Equivalent mutants are hard to classify.
- Mutation operator sets have limits.
- A test might kill a mutant for unrelated reasons.
- A high mutation score does not prove requirements are complete or oracles are right.

Use the results to locate test gaps, not as an absolute certificate of quality.

### 9.4. Mutation and Assertion Example

Hypothetical rule: an owner may cancel when at least 120 minutes remain.

Tests should cover:

- 121 minutes: allowed.
- 120 minutes: allowed.
- 119 minutes: rejected.

If only 180 minutes and 60 minutes are tested, a mutant changing `>=` to `>` may go undetected. Boundary tests combined with clear assertions distinguish the two implementations.

## 10. Assertions for APIs, Data, and Side Effects

### 10.1. API Response Assertions

Check key fields per contract:

- Status code.
- Content type.
- Schema/version.
- IDs and resource references.
- Business status.
- Error codes and message keys.
- Fields that must not appear.
- Required headers such as correlation ID or cache policy if part of the contract.

Do not assert every header or internal field unless they are part of a stable contract.

### 10.2. Database State Assertions

If the claim includes persistence, check data state after the action:

- Record exists or does not exist.
- Fields hold the right values.
- Foreign-key relationships are valid.
- Final status is correct.
- No duplicates were created.
- Appropriate transaction/side effects occurred.

Avoid asserting only that a mock repository received a `save` call when the goal is to verify data is actually persisted in an integration test.

### 10.3. Side-Effect Assertions

An action can produce multiple effects:

- Booking created.
- Event published.
- Notification scheduled.
- Audit record written.
- Calendar event synchronized.

Assert only the side effects within the test's claim or risk scope. If a major side effect is not verified, document that limitation.

### 10.4. Negative Assertions

Negative assertions verify what must not happen:

- No booking created when a request is rejected.
- No notification sent when a transaction rolls back.
- No data from another tenant returned.
- No duplicate events created after retries.
- No out-of-scope occurrences modified.

Negative assertions require specifying the observation source and timing. "No event seen immediately" is insufficient if the system processes asynchronously and the event may arrive later.

### 10.5. Checking Side Effects Alongside Final State

~~~typescript
await expect(
  bookingService.createBooking(overlappingRequest)
).rejects.toMatchObject({ code: "ROOM_TIME_CONFLICT" });

expect(await repository.countConfirmed("ROOM-A")).toBe(1);
expect(notificationGateway.send).not.toHaveBeenCalled();
~~~

This example uses repository and gateway test doubles. In integration tests, pick appropriate real observation points. If notifications are handled asynchronously, inspect the queue or worker per contract instead of checking only synchronous calls.

## 11. Assertions for Asynchronous Behavior and Eventual Consistency

### 11.1. Why Async Assertions Easily Go Wrong

After an API returns a response, the system may still process:

- Queue messages.
- Workers.
- External providers.
- Cache invalidation.
- Search indexing.
- Notifications.

If a test checks immediately, it may fail even though the system works properly under eventual consistency. Conversely, waiting too long or retrying until the desired value appears can mask a timeout or SLA failure.

### 11.2. Using Bounded Polling

One verification approach is polling with clear time bounds and conditions:

~~~typescript
await waitUntil(
  async () => {
    const event = await calendarProvider.findByExternalReference(bookingId);
    return event?.status === "Confirmed";
  },
  { timeoutMs: 5000, intervalMs: 100 }
);

const event = await calendarProvider.findByExternalReference(bookingId);
expect(event).toMatchObject({
  externalReference: bookingId,
  status: "Confirmed"
});
~~~

This example is pseudocode. `waitUntil` must stop accurately at the timeout, report the final actual state, and not swallow unrelated errors. The 5-second limit must come from the contract or test environment, not an arbitrary guess.

### 11.3. Avoid Fixed Sleeps

Sleeping for a fixed duration can be:

- Too short on slow environments.
- Wasteful on fast environments.
- A source of flaky tests.
- Uninformative about which step the system is waiting on.

Prefer waiting on observable conditions with bounded timeouts while recording actual elapsed time.

### 11.4. Distinguishing Eventual Consistency from Failure

If an event has not appeared immediately:

1. Check whether the event was published.
2. Check whether the consumer received it.
3. Check retries/DLQ.
4. Check provider responses.
5. Compare actual elapsed time against the SLA.
6. Conclude according to the contract and defined timeout.

Do not arbitrarily extend timeouts to turn an SLA failure into a Pass.

## 12. Property-Based and Metamorphic Assertions

### 12.1. Property-Based Assertions

Instead of checking only a single concrete output, a test can check a property that must hold across many inputs.

Examples:

- Duration is non-negative when `end` is after `start`.
- Booking IDs are unique within the specified scope.
- Total occurrences do not exceed the limit.
- Creating a booking in another room does not alter the current room's state.

Properties must originate from confirmed requirements or invariants.

### 12.2. Metamorphic Assertions

When computing expected values for every input is hard, verify relationships across runs.

Examples:

- Changing timezone formatting while keeping the same instant does not change the booking time.
- Adding a booking in `ROOM-B` does not alter query results for `ROOM-A`.
- Resending a request with the same idempotency key does not increase booking count.
- Reordering inputs does not change the aggregate result if the operation is commutative.

Metamorphic relations must match product semantics. Never assume every operation is commutative or every ordering is equivalent.

### 12.3. Testing Across Multiple Inputs

~~~typescript
for (const [start, end, expected] of [
  [540, 630, 90],
  [540, 600, 60],
  [600, 660, 60]
]) {
  expect(calculateDuration(start, end)).toBe(expected);
}
~~~

With large or randomly generated datasets, store the seed to reproduce failures. When an input triggers an assertion failure, shrink the input if the framework supports it to isolate the minimal failing case.

## 13. Meaningful Assertions Must Rely on Independent Oracles

### 13.1. Do Not Use the Implementation as Its Own Expected Value

Wrong example:

~~~typescript
const actual = calculateFee(order);
const expected = calculateFee(order);
expect(actual).toBe(expected);
~~~

If the fee calculation function is wrong, both sides still match.

### 13.2. Use an Independent Test Basis

Expected values can be derived from:

- Approved formulas.
- Decision tables.
- Approved examples.
- State models.
- Independently computed values.
- Reference data.
- Business invariants.

Example:

~~~typescript
const actual = calculateFee({
  durationMinutes: 90,
  ratePerMinute: 200
});

expect(actual).toBe(18000);
~~~

Expected values must be confirmed against approved pricing rules. Never copy the implementation's output into the expected value after running the test.

### 13.3. Avoid Oracles That Share the Same Bug

If tests reuse the same production helper to produce both expected and actual values, both can fail in the same way. When possible, use independent calculations, benchmark example tables, or invariants.

You do not necessarily need to duplicate the entire implementation in tests. The goal is to avoid depending on the exact logic under test.

## 14. Designing Stable, Readable, and Diagnosable Assertions

### 14.1. A Test Should Have a Clear Objective

A test may have multiple assertions if they jointly support one behavior. For example, creating a booking requires checking the response and the final record. Avoid mixing in unrelated email, analytics, and UI checks if doing so obscures where failures occurred.

### 14.2. Helpful Assertion Messages

When supported by the framework, include clear messages or descriptions:

~~~typescript
expect(
  savedBooking.status,
  "booking should be Confirmed after a successful create request"
).toBe("Confirmed");
~~~

Messages should indicate expected, actual, IDs, and relevant conditions without printing sensitive data.

### 14.3. Selective Object Comparisons

Snapshots or whole-object deep equality can break tests over timestamps, generated IDs, or technical fields outside the contract.

You can check a subset of business fields:

~~~typescript
expect(savedBooking).toMatchObject({
  roomId: "ROOM-A",
  status: "Confirmed",
  organizerId: "EMP-TEST-01"
});
~~~

If omitted fields also matter, add separate assertions for them. Do not use partial matching to hide a required condition.

### 14.4. Check Ordering Only When the Contract Requires It

Do not assert array or event ordering unless the contract guarantees it. When ordering matters, document the basis and check it explicitly.

### 14.5. Test Isolation

Stable assertions require:

- Dedicated data per test.
- No shared mutable global state.
- Proper reset or cleanup.
- No dependency on previously run tests.
- Control over clocks/randomness when they affect results.
- Clear async synchronization.

Even a correct assertion yields unreliable results if another test mutates its data.

## 15. Reading and Investigating Assertion Failures

### 15.1. Failure Reports Should Aid Root-Cause Analysis

A good assertion failure should indicate:

- Test ID and scenario name.
- Expected and actual values.
- Build/environment.
- Input and initial state.
- Entity/correlation ID.
- Violated assertion or invariant.
- Relevant evidence and logs.

Avoid generic messages like "expected true to be false" whenever specific context can be provided.

### 15.2. Distinguishing Test Failures from Test Infrastructure Failures

An assertion failure can stem from:

- A product defect.
- Wrong test data.
- Unavailable environment.
- An outdated oracle.
- Misconfigured test doubles.
- A test-harness race condition.
- Async timeout.
- An unstable external dependency.

Do not automatically file a product defect before checking preconditions, build, data, and oracle.

### 15.3. When an Assertion Fails

1. Preserve evidence and run metadata.
2. Read expected and actual values.
3. Verify the test basis/version.
4. Confirm initial data.
5. Reproduce under equivalent conditions if safe.
6. Distinguish product, test, environment, and oracle issues.
7. Log findings or defects per process.
8. Update assertions only when the test basis changed or the assertion was wrong—not merely to make the pipeline green.

### 15.4. Do Not Retry to Mask Failures

Retries can help analyze flaky behavior, but you must preserve the initial failure. A test that only passes on its third attempt still needs evaluation for stability and the claim it supports.

## 16. Combining Assertions with Coverage and Risk

### 16.1. Coverage Reveals Execution Scope

Use coverage to identify:

- Untested modules.
- Unexecuted error branches.
- Unchecked conditions.
- New code without tests.
- Areas where the suite is concentrated or sparse.

### 16.2. Assertion Reviews Reveal Whether Tests Verify Behavior

Review each test:

- What is the claim?
- Where does the expected value come from?
- Which fields or states do the assertions verify?
- If the implementation broke in a plausible way, would the test fail?
- Are assertions independent of the implementation?
- Are important side effects or negative behaviors missed?

### 16.3. Mutation Testing Checks Sensitivity

If a mutation tool alters a condition, operator, or value and tests still pass, inspect whether tests lack boundaries, assertions, or inputs.

### 16.4. Risk-Based Prioritization

Prioritize assertions and tests for:

- Financial rules or critical calculations.
- Authorization and tenant isolation.
- Irreversible data changes.
- Concurrency and duplicates.
- Critical state transitions.
- Side effects to external systems.
- Behaviors with defect history.

Not every display field requires the same assertion depth. Verification depth should match the consequence of failure.

## 17. Practice Exercise: A Test That Executed Without Proving Behavior

### 17.1. Scenario

A test for creating a booking:

~~~typescript
it("creates a booking", async () => {
  const response = await api.createBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });

  expect(response).toBeTruthy();
});
~~~

The coverage report shows that `createBooking` and the `roomAvailable` branch executed. However, the test does not check response status, booking record, events, or side effects.

**Tasks:**

1. List claims the current test can and cannot support.
2. Write expected results from the API contract and business rules.
3. Add assertions for the response and final state.
4. Design a separate test for an overlapping request.
5. Add negative assertions ensuring a rejected request creates no records or notifications.
6. Identify which assertions need a Mock/Spy and which require database observation.
7. Propose branch/boundary tests for the `roomAvailable` condition.
8. Name mutations that could test this test's sensitivity.
9. Note remaining limitations if `CalendarProvider` has not been verified.

### 17.2. Suggested Improved Tests

~~~typescript
it("creates one confirmed booking for an available room", async () => {
  const response = await api.createBooking(validRequest);

  expect(response.status).toBe(201);
  expect(response.body.status).toBe("Confirmed");

  const saved = await repository.findById(response.body.bookingId);
  expect(saved).toMatchObject({
    roomId: "ROOM-A",
    status: "Confirmed"
  });
});

it("rejects an overlapping booking without side effects", async () => {
  await fixtures.createConfirmedBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });

  await expect(api.createBooking(overlappingRequest))
    .rejects.toMatchObject({ code: "ROOM_TIME_CONFLICT" });

  expect(await repository.countConfirmed("ROOM-A")).toBe(1);
  expect(notificationGateway.send).not.toHaveBeenCalled();
});
~~~

This is a skeleton example. In a real project, API clients, repositories, test doubles, and async behavior must be configured according to architecture and test level. For integration tests, use real observation points instead of mocking what you intend to verify.

### 17.3. Self-Evaluation Criteria

A good solution:

- Distinguishes execution from verification.
- Uses an independent source for expected results.
- Uses assertions that verify behavior, not merely object existence.
- Verifies important negative behaviors and side effects.
- Does not assert implementation details outside the contract.
- Uses coverage and mutations as complementary signals.
- States the true scope of the test's conclusions.

## 18. Assertion Review Record Templates

### 18.1. Assertion Design Record

~~~text
Test ID:
Claim / behavior:
Test basis / requirement:
Precondition / test data:
Action:
Expected result:
Observation source:
Assertion(s):
Negative behavior / side effects:
Known limitations:
Build / environment:
~~~

### 18.2. Assertion Quality Review

~~~text
Review ID:
Is the expected result independent from implementation?
Does each assertion support the test objective?
Are important state changes checked?
Are negative outcomes checked?
Are interactions asserted only when part of the contract?
Can the test pass when behavior is wrong?
Can the test fail when behavior is correct?
Are async assertions awaited and bounded?
Are test data and environment isolated?
Are failure messages actionable?
~~~

### 18.3. Coverage and Mutation Review

~~~text
Module / component:
Build / commit:
Line coverage:
Branch coverage:
Condition coverage:
Requirement / risk coverage:
Important uncovered branches:
Mutants killed:
Mutants survived:
Equivalent / invalid mutants excluded:
Tests to add or strengthen:
Residual risks:
Reviewer / date:
~~~

## 19. Summary: Execution Creates an Opportunity to Test; Assertions Create the Evidence

Code coverage shows which lines or branches a test passed through. It helps identify untriggered areas, but does not prove behavior is right. Assertions compare observations against expected results grounded in oracles; assertion quality determines whether a test can detect the discrepancies it was designed to find.

Keep six principles in mind:

1. **Define the claim:** know precisely which behavior is being verified.
2. **Use an independent oracle:** expected results come from authoritative requirements, contracts, rules, or invariants.
3. **Observe in the right places:** response, state, persistence, interactions, and side effects within scope.
4. **Write strong enough assertions:** check values, states, errors, and what must not happen.
5. **Assess sensitivity:** use reviews and mutation testing to find tests that can pass when code is wrong.
6. **Bound conclusions:** a passing test supports claims only under the defined conditions and observation points.

Executed code only tells you the program followed a path. A behavior is verified only when the test has trustworthy expectations, appropriate observations, and assertions capable of distinguishing right outcomes from wrong ones.
