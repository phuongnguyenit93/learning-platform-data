# Given–When–Then and Expressing Behavior-Driven Scenarios

## 1. A Good Scenario Describes Behavior, Not a Recount of Interactions

An employee books meeting room ROOM-A from 09:00 to 10:00. Afterwards, another employee requests to book the same room from 09:30 to 10:30. The system must reject the second request because the two time intervals overlap. When describing this scenario, the team needs to agree on three things: the initial state of the room, the user's action, and the observable business outcome.

If a test only writes "open screen, click button, enter data, click Save," the reader knows what the tester operated on, but not what behavior is being protected. If it only writes "system handles overlap properly," the description is too vague to execute and evaluate.

**Given–When–Then (GWT)** is a way of structuring a test scenario into three parts:

- **Given:** relevant initial context and preconditions.
- **When:** the action or event that triggers the behavior.
- **Then:** the observable outcome the system must produce.

GWT is commonly used to express acceptance criteria, scenarios, and test examples in language close to the business domain. It helps the Product Owner, developer, tester, and stakeholders discuss the same behavior without starting from implementation details.

GWT does not automatically create correct requirements, nor does it replace a test oracle. Scenario quality still depends on the test basis, clear conditions, observable expected results, and suitable data.

In the **Test Structure** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you translate requirements into behavior-based scenarios, write clear Given–When–Then specifications, and use scenarios to support manual or automated testing.

After this lesson, you can:

1. Explain the role of Given, When, and Then in a scenario.
2. Convert business requirements into scenarios with observable conditions, actions, and outcomes.
3. Distinguish behavior-based scenarios from scripts that merely list UI interactions.
4. Write Given with sufficient context without stuffing unrelated details.
5. Write When focused on the main action or trigger.
6. Write Then that is concrete, observable, and comparable against an oracle.
7. Use Scenario Outline and Examples for cases sharing the same structure.
8. Identify scenarios that are vague, duplicated, mutually dependent, or contain too many behaviors.
9. Organize Background, data tables, and multiple assertions purposefully.
10. Link scenarios with requirements, risks, test data, and evidence.

**Running scenario (learning assumption):** a meeting room booking system with a web UI, Booking API, database, and Notification Service. Rules and data in this lesson are teaching examples; real projects must use approved requirements and acceptance criteria.

## 2. GWT as a Structure for Expressing Behavior

### 2.1. Given — Initial Context

Given describes what is already true before the main action occurs. It may include:

- The user and their permissions.
- Current state of entities.
- Existing data.
- Relevant configuration or environment conditions.
- Point in time or time condition.
- State of dependencies if within the scenario scope.

Example:

> Given room ROOM-A has a Confirmed booking from 09:00 to 10:00

This context is enough to understand why a subsequent booking may conflict. There is no need to put into Given details that do not affect the behavior, such as page background color or browser version, if the scenario is not testing the UI.

### 2.2. When — Triggering Action or Event

When describes the main action that transitions the system from its initial state to the state under test.

Example:

> When an Employee submits a request to book ROOM-A from 09:30 to 10:30

When should focus on one meaningful trigger. If a scenario contains multiple independent actions, readers find it hard to tell which action produced the outcome in Then.

A When can be:

- A user performing an action.
- A client sending a request.
- An event being received.
- A point in time or time condition occurring.
- A job or worker processing data.
- A state change from an external system.

### 2.3. Then — Observable Outcome

Then describes what must be true after the action:

> Then the system rejects the request with code ROOM_TIME_CONFLICT and creates no new Confirmed booking.

Then should describe important outcomes, states, or side effects. Avoid writing "system works properly," "displays reasonably," or "processes successfully" without concrete criteria.

Outcomes may include:

- Response per API contract.
- Final state of an entity.
- Data created, updated, or unchanged.
- Events emitted or not emitted.
- Messages visible to the user.
- Access granted or denied.
- Metrics or quality thresholds.
- An invariant that must be preserved.

### 2.4. A Minimal Scenario

~~~gherkin
Scenario: Reject overlapping booking for the same room
  Given room "ROOM-A" has a Confirmed booking from "09:00" to "10:00"
  When an Employee requests to book "ROOM-A" from "09:30" to "10:30"
  Then the request is rejected with code "ROOM_TIME_CONFLICT"
  And no new Confirmed booking is created
~~~

The scenario above expresses a business behavior. Whether to interact via UI or API is chosen during test implementation, depending on the test level.

## 3. Starting from Behavior and the Test Basis

### 3.1. Do Not Write GWT by Guessing

Before writing scenarios, identify the basis:

- Requirement ID.
- Acceptance criteria.
- Business rules.
- API contract or event contract.
- State model.
- Approved examples.
- Relevant quality standards or security policies.

If a requirement is unclear, record clarification questions. GWT is not a way to legitimize personal assumptions as expected results.

For example, the rule "a booking must be canceled at least 120 minutes before meeting time" requires clarifying whether exactly 120 minutes is allowed or not. Do not pick less-than or less-than-or-equal yourself when the source does not state it clearly.

### 3.2. Splitting Requirements into Conditions and Outcomes

A requirement may contain multiple behaviors:

> An Owner can cancel a booking when at least 120 minutes remain; the booking transitions to Cancelled; the slot is released; the system records an audit entry.

This can be split into scenarios:

- Owner cancels booking when more than 120 minutes remain.
- Owner cancels booking at the exact 120-minute mark.
- Owner cancels booking when fewer than 120 minutes remain.
- Non-owner attempts to cancel booking.
- Booking changes state and slot is released.
- Audit records the action per policy.

Not every line in a requirement must become a separate scenario. Group by behaviors sharing conditions and test objectives.

### 3.3. Use One Scenario to Answer One Main Question

A good scenario usually answers one question expressible in a single sentence:

- Is an overlapping booking rejected?
- Is a Viewer prevented from accessing another tenant's booking?
- Does retrying with the same idempotency key create duplicates?
- Can an Owner cancel a booking at the exact boundary mark?

If a scenario tests permissions, performance, notifications, and migration all at once, split it so results are understandable and failures are easy to localize.

## 4. Writing Clear Given Without Excess

### 4.1. Include Only Conditions Affecting the Behavior

Given should contain necessary preconditions for the scenario to be meaningful:

- Existing booking and its state.
- Role/tenant of the actor.
- Room and time interval.
- Feature flag if it alters behavior.
- Dependency state if the scenario tests integration error handling.

Do not put all fixture data into a Given sentence if only a few attributes matter. Technical details can go into a data table or fixture.

### 4.2. Avoid Given Depending on Another Test

A scenario should not say:

> Given the "Create booking successfully" scenario has run

This wording makes the scenario depend on execution order and the result of another scenario. Instead, describe the required state:

> Given booking BK-TEST-01 exists in Confirmed state

Each scenario should prepare or explicitly declare its own preconditions.

### 4.3. Use Business State Instead of Setup Interactions

Instead of:

> Given the tester opens the booking page, clicks Create, types the room name, and clicks Save

Write:

> Given an Employee has booking permission and ROOM-A is available during 09:00–10:00

UI steps belong to the test implementation. GWT should focus on state and behavior, unless the primary objective is testing UI experience.

### 4.4. Given Must Not Hide the Main Action

If Given says "booking is already cancelled" and When says "user cancels booking," the scenario may have pre-established the outcome under test. Ensure precondition and trigger are distinct.

### 4.5. Examples of Good and Poor Given

| Poor | Problem | Better |
| --- | --- | --- |
| Given system is ready | Does not specify which conditions matter | Given Booking API accepts requests on build X and ROOM-A exists |
| Given valid data | Does not state valid according to which rules | Given Employee has permission and time interval is within allowed range |
| Given create booking test already ran | Depends on another scenario | Given booking BK-TEST-01 is Confirmed |
| Given tester opens Chrome and clicks menu | Interaction detail, not business precondition | Given user is logged in with role Employee |

## 5. Writing When Focused on the Trigger

### 5.1. One Main Action

When should describe the trigger producing the behavior:

> When Employee submits a request to cancel booking BK-TEST-01

Do not stuff the entire sequence of preparation, login, opening pages, filling each field, and confirming into When. Those steps can live in automation implementation, or in Given if logged-in state is a prerequisite.

### 5.2. When There Are Multiple Actions

Some behaviors only emerge through a sequence of interactions. Multiple When or And steps may be used when they form a continuous, necessary flow.

Example:

~~~gherkin
Scenario: Confirm booking after selecting room
  Given Employee has booking permission
  When Employee selects ROOM-A
  And Employee selects interval 09:00 to 10:00
  And Employee confirms the request
  Then the booking is created in Confirmed state
~~~

If each action verifies an independent outcome, consider splitting scenarios to avoid an overly long one.

### 5.3. Events and Time Can Also Be When

Not every trigger is a human interaction:

~~~gherkin
Scenario: Mark booking expired after hold deadline
  Given booking BK-TEST-02 is in Pending state
  And hold deadline ends at 10:00
  When expiry worker processes bookings after 10:00
  Then the booking transitions to Expired state
~~~

Expected results must follow expiry rules and worker semantics. If processing is asynchronous, define observation deadline and checkpoints.

## 6. Writing Concrete and Observable Then

### 6.1. Avoid Vague Outcomes

Weak Then statements:

- Then the system processes properly.
- Then the booking is saved successfully.
- Then the user sees an appropriate message.
- Then no issues occur.
- Then the system operates stably.

Replace them with observable outcomes:

- Then the response has status 201 and a booking ID.
- Then the booking exists in Confirmed state.
- Then the message displays code ROOM_TIME_CONFLICT.
- Then no new Confirmed booking exists for the conflicting interval.
- Then the request completes within the limit defined by the requirement.

### 6.2. Then Must Specify Observation Point Across Layers

For example, "booking is saved" could mean the API returns 201 or the record actually exists in the database. If the claim includes persistence, Then should state clearly:

> Then a booking with the returned ID exists in the data store in Confirmed state.

If the claim only checks the API response, do not extend Then to persistence.

### 6.3. Check Both What Must Happen and What Must Not Happen

For rejected requests, you may need to verify:

- Correct error code.
- No new record created.
- No Confirmed event emitted.
- No success notification sent.
- Previous state unchanged.

No need to list every side effect in every scenario. Choose those belonging to the test basis and risk of the behavior.

### 6.4. Multiple Then Clauses Can Belong to One Outcome

A single behavior can produce multiple related observations:

~~~gherkin
Scenario: Cancel booking successfully
  Given booking BK-TEST-03 is Confirmed and requester is the owner
  When owner cancels the booking before the cutoff
  Then the booking transitions to Cancelled
  And the room slot is released
  And the audit record logs actor and booking ID
~~~

These three outcomes are parts of the same cancellation business operation. If notification or Calendar sync has a separate asynchronous lifecycle, a separate scenario may be needed.

## 7. Expressing in Business Language

### 7.1. Write for Business Readers

Scenarios should prefer vocabulary shared consistently by users, Product Owners, and developers:

- "Owner cancels booking" instead of "call method cancel()."
- "Room is on hold" instead of "record has flag hold=true."
- "User does not belong to tenant" instead of "tenantId mismatch in middleware."
- "Calendar is synced" instead of "consumer acks message."

Implementation details may appear in automation steps or evidence, but should not dominate the behavioral description unless that is the test objective.

### 7.2. Avoid Subjective Language

Words like "fast," "pretty," "reasonable," "easy to use," and "secure" need to be turned into concrete criteria or rubrics.

Example:

- "Fast" → p95 below approved threshold under the defined workload.
- "Understandable message" → content states cause and next action per rubric.
- "Secure" → unauthorized role cannot read resource via UI/API/export.
- "No schedule conflict" → no two Confirmed bookings overlap per time interval rules.

### 7.3. Glossary and Consistent Vocabulary

If the team uses terms Pending, Confirmed, Cancelled, Expired, define them precisely. Do not use "booked," "held," and "confirmed" interchangeably if they denote different states.

GWT is effective when the same word carries the exact same meaning across requirements, UI, API, and test reports.

## 8. Scenario, Scenario Outline, and Examples

### 8.1. Scenario for a Specific Case

Use Scenario when a single set of conditions and outcomes has standalone significance:

~~~gherkin
Scenario: Reject booking cancellation too close to meeting time
  Given booking BK-TEST-04 starts at 10:00
  And current time is 08:01
  And requester is the owner
  When owner submits cancellation request
  Then the request is rejected with code CANCELLATION_WINDOW_CLOSED
  And the booking remains in Confirmed state
~~~

### 8.2. Scenario Outline for One Rule with Multiple Data Sets

If multiple cases share the same behavioral structure and differ only in input, use Scenario Outline:

~~~gherkin
Scenario Outline: Check cancellation time limit
  Given booking starts at "10:00"
  And "<minutes_before>" minutes remain currently
  And requester is the owner
  When owner submits cancellation request
  Then the result is "<expected_result>"

  Examples:
    | minutes_before | expected_result |
    | 121            | Allowed         |
    | 120            | Allowed         |
    | 119            | Rejected        |
~~~

The example assumes the rule allows cancellation when at least 120 minutes remain. Only use this table when the test basis confirms equality at the mark is accepted.

### 8.3. When Not to Use Scenario Outline?

Do not combine cases if:

- Expected outcomes differ fundamentally in nature.
- Execution steps differ significantly.
- Each row needs complex individual setup or cleanup.
- Some cases have different risks or owners.
- The Examples table grows too large and hard to read.
- Reviewers cannot understand each row without looking up multiple places.

Scenario Outline should clarify a rule, not turn into an unmanageable data dump.

### 8.4. Choosing Meaningful Examples Sets

With a minimum limit of 120 minutes, representative values usually include:

- Just above the boundary.
- Exactly on the boundary.
- Just below the boundary.

If the rule involves timezones, holidays, or different permissions, those may warrant separate scenarios or an added data dimension if the structure remains clear.

## 9. Using And, But, and Background

### 9.1. And and But

And appends an additional condition or outcome with the same role as the previous step. But highlights an exception or unexpected/contrasting condition.

~~~gherkin
Scenario: Viewer cannot cancel booking
  Given booking BK-TEST-05 is Confirmed
  And user is logged in with role Viewer
  When Viewer submits cancellation request
  Then the request is rejected
  But the booking status remains Confirmed
~~~

Do not overuse And to turn a scenario into a long unstructured list. If a step has independent meaning, consider a separate scenario.

### 9.2. Background

Background describes shared context applied to scenarios within the same Feature or scenario group as supported by the tool syntax.

~~~gherkin
Feature: Booking management

  Background:
    Given tenant "TENANT-A" is active
    And room "ROOM-A" exists

  Scenario: Create valid booking
    Given ROOM-A is available from 09:00 to 10:00
    When Employee creates booking
    Then the booking is confirmed

  Scenario: Reject overlapping booking
    Given ROOM-A has a Confirmed booking from 09:00 to 10:00
    When Employee books ROOM-A from 09:30 to 10:30
    Then the request is rejected
~~~

Background should be short and genuinely shared. If it contains too many conditions, readers must hold a large amount of hidden context in mind before understanding each scenario.

### 9.3. Avoid Background Breaking Self-Containment

If a scenario is only intelligible after reading several paragraphs of Background, move key conditions into the scenario or link to a clearly named fixture. The goal is for readers to understand a scenario independently without tracing excessive hidden setup.

## 10. Using Data Tables and Doc Strings

### 10.1. Data Tables

Data tables fit when a single step requires multiple records or structured attributes:

~~~gherkin
Given the following bookings exist:
  | booking_id | room_id | start | end   | status    |
  | BK-101     | ROOM-A  | 09:00 | 10:00 | Confirmed |
  | BK-102     | ROOM-B  | 09:00 | 10:00 | Confirmed |
~~~

The table needs clear column headers and enough data to understand state. Do not pack unrelated data.

### 10.2. Doc Strings

Doc strings can hold multi-line content such as payloads or text:

~~~gherkin
When client sends create booking request:
  """
  {
    "roomId": "ROOM-A",
    "start": "2026-05-10T09:00:00Z",
    "end": "2026-05-10T10:00:00Z"
  }
  """
Then response complies with API contract
~~~

If the payload is purely an implementation detail of an API test, consider separating behavioral scenarios from data fixtures. Do not let GWT turn into full API documentation if the goal is expressing business behavior.

## 11. Scenarios Across Multiple Testing Levels

### 11.1. Acceptance and System Testing

GWT is especially useful for expressing behavior from a user or business perspective:

~~~gherkin
Scenario: Employee can book an available room
  Given Employee has booking permission
  And ROOM-A is available from 09:00 to 10:00
  When Employee confirms booking ROOM-A for that interval
  Then the booking is confirmed
  And Employee's schedule displays the booking
~~~

Automation can drive the UI or API depending on the goal. Scenarios should not force a single implementation approach when multiple verification methods are valid.

### 11.2. API Testing

GWT can describe requests and responses:

~~~gherkin
Scenario: API rejects request missing roomId
  Given client has token with scope booking:create
  When client sends create booking request without roomId
  Then API returns validation error per contract
  And no booking is created
~~~

In API tests, Then typically checks status, error schema, and final state per contract.

### 11.3. Integration Testing

When testing integration, Given can set dependency state and When triggers the flow:

~~~gherkin
Scenario: Calendar Provider times out after booking is committed
  Given Booking API and database are operational
  And Calendar Provider sandbox returns timeout
  When Employee creates a valid booking
  Then internal booking remains in state per transaction contract
  And sync status is recorded for retry
~~~

Expected results must follow the integration contract. Do not assume the booking must roll back or stay Confirmed if the rule is not finalized.

### 11.4. Security Testing

~~~gherkin
Scenario: User outside tenant cannot read booking
  Given booking BK-TEST-06 belongs to TENANT-A
  And user belongs to TENANT-B
  When user requests to read BK-TEST-06
  Then API denies access per authorization contract
  And does not return booking content
~~~

Do not put real tokens or sensitive data into scenarios. Use test identities and synthetic IDs.

### 11.5. Performance Testing

GWT can express load conditions and measured outcomes:

~~~gherkin
Scenario: Room search meets latency target
  Given system uses approved workload profile with 50 virtual users
  When room search workload runs during the specified measurement window
  Then p95 latency does not exceed performance requirement threshold
  And error rate stays within approved limit
~~~

Scenarios need to reference workload, warm-up time, duration, environment, and metric calculation method. "System responds fast" is not a measurable expected result.

## 12. Expressing Asynchronous Behavior

### 12.1. Distinguish Trigger from Observation Point

With queues or workers, When may be an event published, while Then is the final state after consumer processing.

Example:

~~~gherkin
Scenario: Worker sends notification after booking is confirmed
  Given booking BK-TEST-07 has just transitioned to Confirmed
  When Notification Worker processes BookingConfirmed event
  Then a notification is created for the organizer
~~~

If the system is eventually consistent, define the observation condition and timeout from the contract. Do not use an unbounded Then such as "notification will eventually appear."

### 12.2. Bounded Polling in Automation

The implementation of Then may wait for a condition with a timeout:

~~~typescript
await waitUntil(
  () => notificationRepository.existsForBooking(bookingId),
  { timeoutMs: 5000, intervalMs: 100 }
);
expect(await notificationRepository.countForBooking(bookingId)).toBe(1);
~~~

This is an automation detail and does not necessarily belong inside GWT. The timeout must be based on an SLA or test environment convention; polling must not mask a failure that exceeded the threshold.

### 12.3. Avoid Then Saying Only "After a While"

Specify:

- Condition ending the wait.
- Maximum time limit.
- Observation point.
- Expected final state.
- Behavior upon timeout.

This helps tests distinguish valid eventual consistency from hung processing.

## 13. Scenario Quality and Anti-Patterns

### 13.1. Overly Long Scenarios

If a scenario includes login, creating a booking, editing, canceling, exporting, notification, and reporting, on Fail it is hard to tell which behavior broke.

Split by primary behavior and use reasonable fixtures/background to avoid setup duplication.

### 13.2. Scenarios Testing Implementation Instead of Behavior

Example:

> When BookingService calls repository.save() and calls mapper.toEntity()

This describes internal details. Only use when the test objective is a component contract or meaningful internal interaction. For acceptance scenarios, describe observable user or system behavior.

### 13.3. Given with Too Many Details

A long Given listing every database column obscures important conditions. Only state attributes affecting the scenario; put detailed data in tables/fixtures.

### 13.4. When Containing Unrelated Triggers

If a scenario has multiple independent actions and multiple outcomes, split into separate scenarios or use a clearly related sequence of actions.

### 13.5. Unmeasurable Then

"Then system handles successfully" does not specify what success means. Define concrete responses, states, events, or metrics.

### 13.6. Then Describing Too Many Internal Details

Checking private method call order or database table names makes scenarios brittle during refactoring. Only check such details when they belong to the contract or test objective.

### 13.7. Duplicate Scenarios

Multiple differently named scenarios with identical conditions and expected results create maintenance overhead. Use Scenario Outline when the same rule is tested across different values; if objectives differ, keep scenarios separate.

### 13.8. Self-Contradictory Expected Results

If Then requires the API to reject while also requiring a booking to be created, the scenario must clarify what is rejected and which state is allowed to change. Check consistency among response, state, and side effects.

### 13.9. Anti-Pattern Table

| Anti-pattern | Problem | How to Improve |
| --- | --- | --- |
| Given system is ready | Unclear precondition | State relevant status and permissions |
| When clicking many buttons with no aim | Recounting UI actions instead of trigger | State main business action |
| Then works properly | No oracle | State observable outcome |
| Scenario depends on previous scenario | Not independent | Declare standalone preconditions |
| Overly long scenario | Hard to localize failure | Split by behavior |
| Overly large Background | Hidden context | Keep only genuinely shared conditions |
| Outline with too many columns | Hard to review | Group by rule |
| Then checks private methods | Locks implementation | Check contract/behavior |
| Expected derived from actual | Non-independent oracle | Ground in test basis |
| GWT contains only UI details | Hard to reuse at API/component | Focus on behavior, let automation choose execution |

## 14. From GWT to Automation and Test Execution

### 14.1. GWT Is Specification, Step Definition Is Execution

In BDD frameworks, Given/When/Then sentences map to step definitions or binding code. Step definitions perform setup, actions, and assertions.

Conceptual example:

~~~typescript
Given("room {string} has Confirmed booking from {string} to {string}",
  async (roomId, start, end) => {
    await fixtures.createConfirmedBooking({ roomId, start, end });
  }
);

When("Employee requests to book {string} from {string} to {string}",
  async (roomId, start, end) => {
    response = await bookingApi.create({
      roomId, start, end, actor: employee
    });
  }
);

Then("request is rejected with code {string}",
  async (errorCode) => {
    expect(response.status).toBe(409);
    expect(response.body.code).toBe(errorCode);
  }
);
~~~

GWT describes meaning. Step definitions are implementation that can change without altering business behavior if the contract stays intact.

### 14.2. Avoid Overly Generic Step Definitions

A step like `When user does action` can take dozens of parameters and contain many branches. It is hard to read and maintain.

Create steps aligned with stable business meaning rather than creating a step for every tiny click.

### 14.3. Avoid Duplicate-Meaning Step Definitions

Two differently worded steps performing the exact same action make suites inconsistent. Build a glossary and step library with naming conventions.

### 14.4. A Scenario Is Not a Full Automation Script

Scenarios do not need selectors, endpoint URLs, SQL, or wait implementations unless those details are necessary to understand the test objective. Those details belong in code, fixtures, or test configuration.

## 15. Reviewing Scenarios Before Adding to the Suite

### 15.1. Review Checklist

- [ ] Scenario links to a requirement, rule, or risk with an ID.
- [ ] Has one clear behavioral objective.
- [ ] Given describes necessary initial state.
- [ ] When describes the main trigger.
- [ ] Then describes observable outcomes.
- [ ] Expected has an independent oracle.
- [ ] Data can be prepared and reproduced.
- [ ] Independent of other scenarios' execution order.
- [ ] No unnecessary implementation details.
- [ ] Negative behavior and key side effects are considered.
- [ ] Scenario has clear scope and boundaries.
- [ ] Executable manually or mappable to suitable automation.

### 15.2. Reviewing with Business Stakeholders

Read the scenario with the Product Owner or domain expert:

- Is the terminology accurate?
- Are any conditions or exceptions missing?
- Does expected match policy?
- Are boundary marks clear?
- Does the outcome reflect user needs?
- Does any outcome accidentally introduce a new assumption?

A readable scenario is not automatically business-correct. Review is an opportunity to catch ambiguous requirements before turning them into tests.

### 15.3. Reviewing with Developers

Work with developers to determine:

- Where can outcomes be observed?
- Is setup data feasible?
- Which contract needs verification?
- What timeouts or event conditions apply to async behavior?
- Which dependencies should be stubbed/mocked at the right test level?
- Does the test depend excessively on implementation details?

The goal is making scenarios feasible while keeping the behavioral focus.

## 16. Traceability and Scenario Change Management

### 16.1. Linking Scenarios to Sources

Every important scenario should link to:

- Requirement/acceptance criteria.
- Business rule.
- Risk ID.
- Test data/fixture.
- Automated test or manual session.
- Result/evidence.
- Defect if any.

Example:

| Scenario ID | Test basis | Risk | Test data | Automation | Evidence |
| --- | --- | --- | --- | --- | --- |
| SC-BOOK-OVERLAP-01 | BR-BOOK-01 | R-BOOK-02 | ROOM-A overlapping | API test | Run R-101 |
| SC-CANCEL-BOUNDARY-01 | AC-CANCEL-04 | R-CANCEL-01 | 119/120/121 minutes | API test | Run R-102 |
| SC-TENANT-ACCESS-01 | SEC-TENANT-03 | R-SEC-04 | Tenant A/B | API/security test | Run R-103 |

### 16.2. When Requirements Change

If a business rule changes:

1. Identify the new requirement version.
2. Find linked scenarios.
3. Review Given, When, Then, and Examples.
4. Update test basis and expected results.
5. Assess whether automation step definitions need updates.
6. Re-run appropriate tests.
7. Record change history and results.

Do not silently alter expected results just to make scenarios Pass on a new build.

### 16.3. Obsolete Scenarios

A scenario may need retirement when:

- The requirement is removed.
- The behavior is replaced.
- The test basis is no longer valid.
- The scenario is redundant.
- The test no longer provides valuable evidence.

When retiring, record the reason and replacement link if applicable. Do not delete historical traceability needed for audits or explaining old releases.

## 17. Practice Exercise: Turning Room Booking Requirements into GWT

### 17.1. Situation

Assumed requirements:

- Employees have permission to book rooms.
- A room cannot have two overlapping Confirmed bookings.
- Intervals use `[start, end)` convention, meaning back-to-back boundary-touching bookings are allowed.
- An Owner can cancel a booking when at least 120 minutes remain before start time.
- Viewers cannot create or cancel bookings.
- When a booking is rejected, the system creates no new Confirmed record.

**Tasks:**

1. Write a GWT scenario for a valid booking.
2. Write a GWT scenario for an overlapping booking.
3. Write a scenario for two boundary-touching bookings.
4. Write a Scenario Outline for 121, 120, and 119 minutes before start time.
5. Write a scenario where a Viewer lacks permission to create a booking.
6. Write a scenario verifying a rejected request creates no record.
7. Separate which scenarios should be tested at API, UI, database, or interaction level.
8. State the test basis and oracle for each scenario.
9. Identify one unclear condition to ask the Product Owner before writing expected results.

### 17.2. Suggested Scenarios

~~~gherkin
Scenario: Allow two boundary-touching bookings
  Given ROOM-A has a Confirmed booking from 09:00 to 10:00
  When Employee books ROOM-A from 10:00 to 11:00
  Then the new booking is confirmed
  And both bookings have distinct IDs
  And there is no overlapping time interval
~~~

~~~gherkin
Scenario Outline: Cancellation decision by remaining time
  Given booking starts at 10:00
  And "<minutes>" minutes remain currently
  And requester is the owner
  When owner submits cancellation request
  Then cancellation result is "<result>"

  Examples:
    | minutes | result   |
    | 121     | Allowed  |
    | 120     | Allowed  |
    | 119     | Rejected |
~~~

### 17.3. Self-Evaluation Criteria

Good work when:

- Given describes relevant preconditions.
- When specifies the trigger clearly.
- Then has observable outcomes.
- Expected results rest on given rules.
- Boundary and negative behaviors are covered.
- Scenarios do not depend on one another.
- Data and observation points are identified.
- Unclear questions are logged instead of guessed.

## 18. Record Templates Used in Projects

### 18.1. Behavior Scenario Record

~~~text
Scenario ID:
Title:
Requirement / acceptance criteria:
Business rule / risk:
Given (initial context):
When (trigger):
Then (observable outcome):
Oracle / expected source:
Test data / fixture:
Observation points:
Automation / manual method:
Known limitations:
Owner / review date:
~~~

### 18.2. Scenario Outline Record

~~~text
Outline ID:
Behavior / rule:
Shared Given:
Shared When:
Shared Then:
Parameters:
Examples:
Boundary values:
Expected for each row:
Data setup / cleanup:
Review status:
~~~

### 18.3. Scenario Review Checklist

~~~text
Is the behavior clear to a business reader?
Is Given limited to relevant initial conditions?
Does When express the main trigger?
Are Then outcomes observable and testable?
Is the oracle independent and approved?
Are important negative outcomes included?
Is the scenario independent from execution order?
Are data and environment reproducible?
Are UI/implementation details necessary?
Can the scenario be mapped to manual or automated execution?
Does it trace to requirement and risk?
~~~

## 19. Summary: GWT Turns Requirements into Verifiable Scenarios

Given–When–Then expresses a behavior through three discussable components: initial state, triggering action, and expected outcome. This structure clarifies conditions and outcomes, supporting requirement review, test design, and communication between business and engineering.

Keep six principles in mind:

1. **Start from the test basis:** do not turn assumptions into expected results.
2. **Given states necessary context:** relevant state, role, data, and conditions.
3. **When states the main trigger:** the action or event producing the behavior.
4. **Then states observable outcomes:** response, state, event, invariant, or metric.
5. **Keep scenarios focused:** one main objective, clear data, and independent of other scenarios.
6. **Maintain traceability:** link scenarios to requirements, risks, test data, execution, and evidence.

A good GWT scenario does not just tell what the tester will do. It tells **under what conditions the behavior is triggered, how the system must respond, and what evidence suffices to conclude**.