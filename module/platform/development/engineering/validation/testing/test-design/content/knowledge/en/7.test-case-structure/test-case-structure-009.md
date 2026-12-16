# Keeping Tests Executable and Independently Understandable

A good test case tells others what to prepare, which actions to perform, where to observe outcomes, and what criteria determine the verdict. Executors should not have to ask the author about data, accounts, initial state, or what a result means. At the same time, tests must be able to run independently so execution order does not alter outcomes.

Independence and executability make a test suite more reliable. When a test fails, the team can reproduce the defect using the exact data and conditions documented in the test case. When a test runs alone, reruns, or runs in parallel, outcomes remain explainable. This lesson presents how to structure test cases to achieve those goals, from preconditions through post-run cleanup.

## 1. What Makes a Test Case Executable and Independently Understandable?

A test case is **executable** when testers have sufficient information to prepare and execute the steps. A test case is **self-contained** (independently understandable) when its objective, context, and expected results do not depend on undocumented memory or external context.

A test case meets baseline expectations when it:

- Has an ID and title describing the verification objective.
- Links to the requirement, condition, or risk to verify.
- Explicitly states preconditions and initial data state.
- Has concrete input data, including units, formats, and data sources when needed.
- Has sequential steps, each with a clear action.
- Has observable and comparable expected results.
- Specifies required environment, version, and permissions.
- Defines post-run data handling so other tests are unaffected.

For example, the title "Test booking" does not tell what behavior to check. The title "Customer books when sufficient capacity remains" states the objective. Yet a title alone is still insufficient: the test also needs initial seat count, guest count, account conditions, request submission action, and expected booking state.

### Distinguishing Test Case, Test Procedure, and Test Run

These three concepts are often used together yet serve distinct roles:

| Concept | Description | Example |
|---|---|---|
| Test case | Conditions, data, steps, and expected results to verify one objective | Booking is accepted when sufficient seats remain |
| Test procedure | Organization or sequence of operations to execute one or more test cases | Guide to log in, create data, and open booking environment |
| Test run | One specific execution on a defined build and environment | TC-BOOK-004 run on build 2.8.1 in staging at 10:30 |

One test case can be executed multiple times, generating multiple test runs. Results of each run must tie to its corresponding version, environment, and evidence.

## 2. Core Information Structure of a Test Case

Test management tools may name fields differently, yet contents should suffice to answer executors' questions.

| Field | Content to Record | Reason |
|---|---|---|
| Test case ID | Unique, stable code | Traceability, communication, and linking results |
| Title | Behavior or condition to verify | Helps quickly recognize objective |
| Requirement / Condition / Risk ID | Related requirement, condition, and risk | Explains why the test exists |
| Priority | Execution priority level | Helps select testing scope |
| Preconditions | State required prior to execution | Avoids implicit assumptions |
| Test data | Concrete input values | Enables reproduction |
| Environment | Build, configuration, platform, and dependencies | Defines execution conditions |
| Steps | Sequential actions | Enables others to execute |
| Expected result | Outcomes to observe after a step or group of steps | Basis for verdict |
| Postconditions | State required after execution | Verifies effects and prepares cleanup |
| Cleanup / Reset | How to reclaim or restore data | Keeps environment clean for next run |
| Evidence | Logs, screenshots, responses, transaction IDs, or defect links | Supports verification and investigation |

Not every test case needs every field at the same level of detail. For a pure-function check, environment might just be runtime version. For a payment flow, specify sandbox, merchant account, currency, transaction data, and how effects are verified. Add fields whenever they affect executability or result interpretation.

## 3. Writing Clear Preconditions

**Preconditions** are states that must exist prior to executing the test. Preconditions should describe required business states, not just say "data prepared."

Example concrete preconditions for a booking test:

- Booking service is running on staging environment.
- Customer `CUST-TEST-021` has been created and holds booking permission.
- Room `ROOM-TEST-03` is open for booking and has exactly 2 seats left.
- No other booking occupies the remaining two seats within the test timeframe.
- Booking time falls within allowed hours in the environment's time zone.

Preconditions must be verified before execution or established by a repeatable setup step. If a condition fails, mark the test Blocked or setup failure; do not proceed and conclude the product failed.

### Avoiding Vague Preconditions

| Insufficient Description | Verifiable Description |
|---|---|
| Valid user | Account `CUST-TEST-021` exists, is active, and holds `BOOKING_CREATE` permission |
| Seats available | `available_capacity = 2` before sending the request |
| Valid promo code | Execution time falls within the code's configured validity window |
| Order paid | Successful transaction exists linked to order ID with specified amount and currency |
| Data ready | Fixture `booking-capacity-2` created successfully and returns concrete ID |

Preconditions should not repeat all steps of another test. If complex state is needed, use a clearly named fixture or setup API, then state the exact state that fixture must produce.

## 4. Recording Sufficiently Concrete Test Data

Never write only "enter valid data." Record actual values or reference versioned fixtures.

A data description may include:

- Per-field values, types, units, and formats.
- Related record identifiers.
- Pre-execution state.
- Data generation rules and seeds if auto-generated.
- Data source: inline input, fixture, setup API, or mock.
- Validity windows if data is time-dependent.

Example:

| Field | Value |
|---|---|
| Customer ID | `CUST-TEST-021` |
| Room ID | `ROOM-TEST-03` |
| Available capacity before run | 2 seats |
| Requested guests | 2 |
| Booking date | `2027-02-12` |
| Time slot | 09:00–11:00, time zone `Asia/Ho_Chi_Minh` |

Values are synthetic data. Projects must use IDs, timestamps, and time zones supported by the actual environment.

### Independent Data per Test

If multiple tests update the same record, outcomes may depend on execution order. Prefer dedicated data per test or generate fresh data per test run.

For example, instead of having all tests share one booking ID `BOOK-001`, create unique IDs such as `BOOK-{run_id}-{test_id}`. ID generation must prevent collisions and exclude sensitive data.

If testing shared data or resource contention, that must be an explicit test objective. In that case, specify synchronization, launch ordering, and how final outcomes are determined.

## 5. Writing Sequential Steps with One Clear Objective

Steps should be numbered or split onto separate lines, using specific verbs and clearly naming target objects.

Example:

1. Log in using account `CUST-TEST-021`.
2. Open booking feature for room `ROOM-TEST-03`.
3. Select date `2027-02-12` and time slot 09:00–11:00.
4. Enter guest count 2.
5. Submit booking request.
6. Open booking details created via the returned ID.

Avoid steps like "perform booking workflow" or "check data." Executors need to know concrete operations and each step's completion point.

### Each Step Should Have a Corresponding Observable Outcome

Not every UI interaction needs its own assertion, yet test decision points must have expected results.

| Step | Expected Result |
|---|---|
| Select room and time slot | Room displays 2 available seats at preparation time |
| Enter guest count 2 | Form accepts value within valid domain |
| Submit request | System returns booking confirmation and identifier |
| Open details | Booking exists with matching customer, room, time, and guest count |
| Check capacity | Remaining capacity equals 0 after confirmation, per example's reservation rule |

If the system uses intermediate states, document wait conditions and deadlines. Do not treat `PENDING` status as an immediate failure if the contract allows asynchronous processing.

## 6. Writing Concrete Expected Results Tied to Steps

**Expected results** must describe observable outcomes. Avoid phrases like "works properly," "displays appropriately," or "data is accurate" without concrete criteria.

Results may include:

- Business status.
- Field values or totals.
- Response codes and payload structures.
- Message text if wording is part of requirements.
- Effects on related records or resources.
- Side effects like sending notifications, recording transactions, or updating audit logs.
- Completion time and wait limits.

Example:

| Vague Description | Observable Outcome |
|---|---|
| Booking succeeds | Booking status is `CONFIRMED`, has `booking_id`, and links to the right customer |
| System errors | Returns business error code `CAPACITY_EXCEEDED`; no new booking created |
| Pricing calculated right | `discount_amount = 40000 VND`, `shipping_fee = 20000 VND`, `payable_total = 380000 VND` |
| Permissions checked | Account without `BOOKING_APPROVE` gets rejection response and booking status stays unchanged |

If a test has multiple expected conditions, list each condition individually. Upon failure, executors can tell which condition failed rather than seeing only a blanket failure.

## 7. Keeping Test Cases Independent of Execution Order

An **independent test** can run alone without requiring another test to run beforehand to create state or data. Nor may a test corrupt conditions for subsequent tests.

Common implicit dependencies:

- Test B uses an ID created by Test A without preparing it or referencing a fixture.
- Prior test leaves a user logged in; next test assumes the session still exists.
- One test mutates shared configuration and fails to restore it afterward.
- A test deletes a record another test uses.
- A test relies on display order of returned items rather than stable identifiers.
- A test depends on execution time or current date without pinning the clock.

### Signs of Implicitly Dependent Tests

If a test passes only when run after a specific test, check whether it uses leftover state or data. Try running the test in isolation, running it repeatedly, and shuffling execution order to uncover hidden dependencies.

Non-independent example:

```text
TC-BOOK-001: Create booking
  - Create booking BOOK-001

TC-BOOK-002: Cancel booking
  - Open BOOK-001
  - Cancel booking
```

TC-BOOK-002 neither creates nor establishes the state of `BOOK-001`. It fails if TC-BOOK-001 has not run, has run multiple times, or if data was deleted.

Independent version:

```text
TC-BOOK-002: Customer cancels a pending booking
  Preconditions:
    - Create a new booking in PENDING status for the current test run.
    - Save returned booking_id.

  Steps:
    1. Open the booking using the newly created booking_id.
    2. Select Cancel booking.
    3. Confirm action.

  Results:
    - Booking status is CANCELLED.
    - No seat reservation remains per business rules.
```

TC-BOOK-001 can still test booking creation separately. TC-BOOK-002 prepares the state it needs to test cancellation behavior.

## 8. Separating Setup, Test Action, and Cleanup

A test typically comprises four phases:

```text
Setup → Execute → Verify → Cleanup
```

- **Setup:** create initial state and required data.
- **Execute:** perform the action under test.
- **Verify:** compare actual outcomes against expected results.
- **Cleanup:** delete temporary data, reclaim resources, or restore settings.

Separating phases clarifies where failures occur. If setup fails to create data, it is a preparation error or blocker. If execute returns a wrong error, it may be a product defect. If cleanup fails, the environment may impact subsequent tests.

### Setup Must Be Repeatable

Setup should create data deterministically, capable of running repeatedly without collisions. Common approaches:

- Create fresh records with unique IDs per test run.
- Use versioned fixtures named after the state they establish.
- Call admin APIs or setup endpoints dedicated to the test environment.
- Use test-level transactions or database resets where architecture permits.
- Generate data via scripts that verify outcomes and return generated IDs.

Avoid relying on manually pre-existing data without a verification and restoration process. Shared data can be altered by other people or other tests.

### Cleanup Must Be Safe

Cleanup must never delete data outside test scope. Use IDs created during setup and restrict operations to those resources. If cleanup cannot complete, log remaining IDs and environment state for remediation.

For data retained as evidence, do not delete it immediately after the test. Mark data expired or save required snapshots prior to cleanup. Retention policies must comply with audit and privacy requirements.

## 9. Controlling Shared State and Resources

Some tests must use shared resources such as accounts, rooms, warehouses, promo codes, devices, or sandboxes. These resources can collide when running in parallel.

Determine:

- Which resources are exclusive or quantity-limited?
- Does the test mutate resource state?
- Can resources be provisioned separately per test run?
- Is locking or sequential scheduling required?
- How is the resource restored after the test ends?

For instance, two tests booking the last two seats of the same room affect each other. If the objective is testing concurrent booking, synchronize launches and verify total capacity invariants. If the objective is testing two independent booking flows, provision separate rooms or time slots.

### Do Not Use Arbitrary Ordering as an Identifier

Never pick "the first row" or "the newest record" when multiple tests may create data simultaneously. Save the ID returned by creation and use that exact ID in subsequent steps.

## 10. Keeping Tests Small Enough to Diagnose Yet Large Enough to Be Meaningful

Overly large test cases verify many unrelated rules. When they fail, the team struggles to pinpoint root causes. Overly tiny tests may check only a technical detail without proving business behavior.

An appropriately scoped test typically:

- Has one primary objective.
- Has one primary business action or short sequence necessary for that objective.
- Has a set of outcomes directly tied to that objective.
- Contains no steps solely testing other features.
- Can rerun and be diagnosed independently.

For instance, a test "Order paid successfully" can check order status, transaction, and amount because they are facets of one payment outcome. Checking marketing emails, profile updates, and revenue reports belong in separate tests if they are independent objectives.

### When to Split Tests?

- Test has multiple actions where each can fail independently.
- Expected results belong to different rules.
- Test requires many unrelated preconditions.
- One failure halts the test and hides remaining checks.
- Test runs too long or cannot rerun partially.

### When to Keep Together?

- Steps form an inseparable business flow.
- Outcomes are invariants or direct effects of the same action.
- Splitting would destroy context needed to verify consistency.

## 11. Using Shared Data and Helpers Without Losing Self-Containment

Reusing data or preparation steps cuts duplication, yet the test case must still describe the state it requires.

For instance, you can use fixture `customer-eligible-for-coupon` to create an eligible customer. Inside the test case, state which customer the fixture creates, what status it has, and which code permissions it holds. A fixture name never completely replaces business description.

A shared helper should:

- Have one clear responsibility.
- Accept meaningful, validated parameters.
- Return IDs or output data needed by the test.
- Fail clearly if it cannot establish the expected state.
- Avoid silently mutating data out of scope.

For example, helper `create_booking(status, capacity, customer_id)` can create a booking. The test case must state actual parameters and expected output state rather than merely saying "call booking creation helper."

## 12. Naming and Organizing Test Cases for Easy Discovery

IDs and titles should be stable, unique, and meaningful. A convention might combine domain, behavior, and sequence number:

```text
TC-BOOK-CREATE-001
TC-BOOK-CANCEL-002
TC-PAY-CALLBACK-003
TC-USER-PERMISSION-004
```

Avoid embedding volatile details like executor name, run date, or build number in IDs. Those belong to the test run. IDs should continue identifying the same objective across runs.

Titles should describe conditions and outcomes:

| Weak Title | Better Title |
|---|---|
| Test create booking | Customer creates booking when sufficient capacity remains |
| Test cancel | Customer cancels booking awaiting confirmation |
| Test permission | Staff without permission cannot confirm booking |
| Test API 400 | API rejects guest count exceeding maximum capacity |

Tests can be organized by feature, rule, risk, or test level. Regardless of organization, maintain traceability links to requirements and coverage criteria.

## 13. Complete Test Case Example

Suppose the booking service allows customers to book up to remaining seats. The test below checks booking when exactly two seats remain.

| Attribute | Value |
|---|---|
| Test case ID | TC-BOOK-CREATE-004 |
| Title | Customer books exact remaining seat capacity |
| Links | REQ-BOOK-01, COND-CAPACITY-02, RISK-BOOK-01 |
| Technique | Equivalence partitioning and boundary value analysis |
| Priority | High |
| Environment | Staging, build specified in test run |
| Preconditions | Customer active; room open for booking; exactly 2 seats left; valid time slot |
| Data | Customer `CUST-TEST-021`; room `ROOM-TEST-03`; date `2027-02-12`; guests `2` |
| Step 1 | Log in as `CUST-TEST-021` |
| Step 1 result | Valid session and account holds booking creation permission |
| Step 2 | Open room `ROOM-TEST-03` and select prepared date and time slot |
| Step 2 result | System displays room has exactly 2 seats remaining |
| Step 3 | Enter guest count 2 and submit request |
| Step 3 result | Request accepted; response contains `booking_id` |
| Step 4 | Open details using received `booking_id` |
| Step 4 result | Booking belongs to right customer, room, date, time, and has 2 guests |
| Final result | Status is `CONFIRMED` under immediate-confirmation policy; remaining capacity equals 0 |
| Cleanup | Cancel test-created booking or restore fixture per environment procedure |
| Evidence | Request/response, `booking_id`, booking status, and pre/post capacity |

The example assumes immediate confirmation when seats suffice. If the product uses a pending status or temporary hold, adjust final outcomes per the actual state model. Tests must never invent confirmation policies in place of requirements.

### Independent Negative Test for Exceeded Capacity

| Attribute | Value |
|---|---|
| Test case ID | TC-BOOK-CREATE-005 |
| Title | System rejects booking more seats than remaining capacity |
| Preconditions | Dedicated data for test run; room has exactly 2 seats left |
| Data | Requested guest count is 3 |
| Step 1 | Submit request to book 3 seats for prepared room |
| Step 1 result | System returns `CAPACITY_EXCEEDED` error per contract |
| Step 2 | Query booking status and capacity |
| Step 2 result | No new booking confirmed; capacity remains 2 |
| Cleanup | Delete fixture or test-created data if any |

Both tests use separate data and can run in any order. The second test does not depend on whether the first has run.

## 14. Recording Execution Results and Evidence

Test cases describe expected results; test runs record actual results. Never overwrite shared test case definitions with actual execution outcomes.

A test run record should contain:

- Test case ID and test case version.
- Build, environment, configuration, and execution timestamp.
- Executing person or system.
- Actual data used and created record IDs.
- Actual outcomes per verification point.
- Status: Pass, Fail, Blocked, or Not run.
- Evidence and related defects.
- Cleanup status and any leftover resources.

If the test fails, evidence must suffice for reproduction: inputs, prior state, actions, responses, correlation logs, and post-state. Never include passwords, tokens, or unnecessary personal data in test reports.

## 15. Reviewing Independence and Executability

Before promoting a test case into the official suite, review against these questions:

| Criterion | Review Question |
|---|---|
| Objective | Can readers understand what the test verifies? |
| Traceability | Is there a source requirement, condition, or risk? |
| Preconditions | Can initial state be verified? |
| Data | Are values and IDs concrete, valid, and recreatable? |
| Steps | Can others follow them without guessing? |
| Results | Is every critical outcome observable and conclusive? |
| Independence | Can the test run alone and in different orders? |
| Isolation | Does the test use dedicated data or resources when needed? |
| Cleanup | Are data and configuration safely restored? |
| Diagnostics | On failure, can the failing step and condition be pinpointed? |
| Reproducibility | Are build, environment, data, and evidence sufficient to rerun? |

A useful practical check is running the test alone on a clean environment, rerunning it multiple times, and shuffling execution order with related tests. If outcomes change unexpectedly, check for shared state, stale data, system clock, or undocumented dependencies.

## 16. Common Structural Mistakes

- **Vague preconditions:** writing "valid account" without stating required status or permissions.
- **Unconcrete data:** using "a valid value" without specifying an actual value.
- **Steps bundling too many actions:** executors cannot tell which step failed.
- **Generic outcomes:** lacking clear values, states, or observation points.
- **Order dependency:** later test uses data created by an earlier test without preparing it itself.
- **Sharing resources:** multiple tests update the same account or record, yielding flaky results.
- **No cleanup:** leftover data alters conditions for subsequent runs.
- **Unstable IDs:** IDs change across runs or lack uniqueness.
- **Mixing test case with test run:** writing build, actual outcomes, and run status into shared test case definitions.
- **Oversized tests:** multiple independent objectives in one scenario hinder diagnosis.

## 17. Practice Workflow

When creating or editing a test case, follow this sequence:

1. Identify the objective and link requirement, condition, or risk.
2. Assign a stable ID and behavior-describing title.
3. Determine preconditions and how initial state is verified.
4. Prepare concrete data, preferring test-run-dedicated data.
5. Record required environment, version, configuration, and dependencies.
6. Write sequential steps with clear verbs and targets.
7. Attach expected results to each key verification point.
8. Define post-test state, cleanup procedure, and cleanup failure handling.
9. Review for implicit dependencies, resource contention, and independent execution capability.
10. Dry-run alone, save evidence, and update the test run without altering the test case definition.

A test case can be handed to someone else to execute while retaining its exact meaning even if that person did not attend the authoring session. When objectives, initial state, data, steps, outcomes, and restoration are all clear, the test becomes a repeatable, diagnosable, and maintainable unit of verification.
