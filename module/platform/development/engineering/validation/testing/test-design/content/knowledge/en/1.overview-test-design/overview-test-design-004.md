# How Test Basis, Behavior Models, and Expected Results Connect

Test design is the process of turning what needs to be verified into executable and evaluable situations. A good test case must answer three questions: **on what basis are we testing, how can the system behave, and what result counts as right**. These three questions correspond respectively to the test basis, the behavior model, and the expected result.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, the objective is to transform requirements and business rules into test cases with clear inputs, expectations, and traceability. Techniques such as equivalence partitioning, boundary values, decision tables, state transitions, and risk-based testing help choose cases with high defect-detection power rather than simply generating large amounts of test data.

## 1. Three Components Forming a Test Design

### Test Basis: What Needs to Be Verified?

The *test basis* is the body of information used to determine the scope and criteria for testing. It may include:

- Functional and non-functional requirements.
- Acceptance criteria, business rules, and operational policies.
- Business flows, process diagrams, API descriptions, and data contracts.
- UI designs, data models, and authorization rules.
- Past defects, user feedback, and constraints of integrated systems.

For example, the requirement "learners can enroll in a course with available seats" is not specific enough to create test cases. You need to clarify who an "eligible learner" is, what course states allow enrollment, how the enrollment window is calculated, what counts as available seats, and how the system responds upon successful enrollment.

A useful test basis must be verifiable. A statement like "the system responds quickly" must be turned into a measurable criterion, such as "95% of search requests complete within 2 seconds under a defined load". If requirements are ambiguous or contradictory, the test designer must record questions, assumptions, and the authority responsible for confirmation. Do not turn speculation into business rules on your own.

### Behavior Model: How Can the System Behave?

A *behavior model* gives a structured representation of the conditions, decisions, states, or sequences the system must follow. Models reveal branches and combinations of situations that plain prose can obscure.

Depending on the problem, a model can be:

- **Condition and decision model:** which conditions lead to which actions; typically represented by a decision table.
- **Input data model:** valid groups, invalid groups, and transition points; typically using equivalence partitioning and boundary value analysis.
- **State model:** possible states, triggering events, and permitted transitions between them.
- **Flow or sequence model:** order of operations, service calls, and responses between components.

A model does not replace requirements. It is an interpretation of requirements to clarify scope and derive test cases. If a model cannot explain a rule in the test basis, either the requirement lacks detail or the model is wrong.

### Expected Result: What Proves Behavior Is Correct?

The *expected result* describes what must be observed when executing a test case with the specified preconditions, data, and actions. It is the criterion for comparing against the *actual result* and concluding pass or fail.

Expected results can span multiple dimensions, not just on-screen messages:

- Return values, displayed content, status codes, or error messages.
- Records created, updated, or left unchanged.
- Business state after the operation.
- Effects on counts, balances, limits, or reserved resources.
- Events, notifications, or integration calls that must be emitted.
- Security conditions and access permissions that must be maintained.

"Enrollment succeeded" is too vague as an expectation. "The system creates one enrollment record in `PENDING_PAYMENT` state, reserves one seat for 15 minutes, and returns an enrollment ID" is a testable expectation, provided that matches the confirmed rule.

## 2. The Relationship Between Requirements, Models, and Test Cases

The three components connect in a traceable chain:

1. **Test basis** supplies requirements, rules, and acceptance criteria.
2. **Behavior model** translates that information into conditions, data classes, decision branches, states, and transitions.
3. **Test condition** identifies an aspect to verify, such as "reject enrollment when the course is closed".
4. **Test case** concretizes the condition with preconditions, data, execution steps, and expected results.
5. **Actual results and evidence** indicate whether the system met expectations.
6. **Traceability links** connect results back to the source requirement or rule to show which scope has been tested.

This relationship is bidirectional. From requirements, the testing team derives test cases; from a test case, a reader must be able to trace back which requirement it verifies. If an important requirement has no linked test cases, coverage may be missing. If a test case has no clear basis, review why it exists and what its expectations rely on.

```mermaid
flowchart TD
    A["Test Basis<br/>Requirements, rules, criteria"] --> B["Behavior Model<br/>Conditions, classes, states, flows"]
    B --> C["Test Conditions and Test Cases<br/>Data, execution steps"]
    C --> D["Expected Results<br/>Oracle and pass criteria"]
    D --> E["Execution and Evidence<br/>Actual results"]
    E --> F["Traceability and Feedback<br/>Coverage, defects, unclear points"]
    F -.-> A
```

Not every project needs a separate diagram for every requirement. What matters is that the team can explain the origin of each test case, how data was chosen, and why pass or fail was concluded.

## 3. Using Models to Select Test Cases

### Equivalence Partitioning

*Equivalence partitioning* divides the input domain into groups where values in the same group are expected to be processed similarly. Instead of trying every value, the tester selects one or a few representatives from each meaningful partition.

For example, the field `student_count` must be an integer from 1 to 30:

| Partition | Value Range | Expectation |
|---|---:|---|
| Valid | 1 to 30 | Accept |
| Invalid low | Less than 1 | Reject |
| Invalid high | Greater than 30 | Reject |
| Wrong type | Text, decimal, non-numeric value | Reject or return validation error per contract |

A representative like `12` can stand for the valid partition; `0` for the low partition; `31` for the high partition. This selection reduces the number of test cases while still testing distinct handling paths.

Partitioning must be grounded in actual rules. If the system handles negative numbers differently from 0, those two ranges must be split into separate partitions. If the input format has multiple valid representations, such as integers and numeric strings accepted at an API, note that instead of merging them arbitrarily.

### Boundary Value Analysis

Defects often appear at the transition between two partitions due to wrong comparison operators (`<` instead of `<=`), rounding, string truncation, or unit mismatches. *Boundary value analysis* focuses on testing right at boundaries and values adjacent to boundaries.

For a valid range from 1 to 30, notable values are `0`, `1`, `2`, `29`, `30`, `31`. If the rule is "from 1 to 30, inclusive", then `1` and `30` must be accepted; `0` and `31` must be rejected.

Boundaries apply to more than numbers. They can be string lengths, start and end dates, file sizes, attempt counts, quotas, or expiration timestamps. When testing time, clarify timezone, precision, and inclusive/exclusive boundary rules. For instance, an enrollment window `[start_time, end_time)` includes the start time and excludes the end time.

Equivalence partitioning tells you which groups to pick representatives from; boundary value analysis points out the exact points inside and between groups to test closely. The two techniques are commonly used together.

### Decision Tables

*Decision tables* fit when outcomes depend on multiple combined conditions. Each rule column describes a combination of conditions and the corresponding action. Tables help detect missed cases or two rules producing conflicting results.

Suppose the course enrollment policy states that creating an enrollment is permitted only when the account is active, the course is open for enrollment, seats remain, the learner has completed prerequisites, and there is no active enrollment for that course:

| Condition / Rule | R1 | R2 | R3 | R4 | R5 | R6 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Account active | Yes | No | Yes | Yes | Yes | Yes |
| Course open for enrollment | Yes | – | No | Yes | Yes | Yes |
| Seats available | Yes | – | – | No | Yes | Yes |
| Prerequisites met | Yes | – | – | – | No | Yes |
| Already has active enrollment | No | – | – | – | – | Yes |
| **Action** | Create enrollment | Reject | Reject | Reject | Reject | Reject |

The `–` mark means that condition does not affect the outcome of the rule under consideration. The table above shows representative situations where each rejection rule highlights a single failing condition. If business rules require different error messages when multiple conditions fail together, message priority order must be specified and added as separate rules. Do not assume that order on your own.

As the number of conditions increases, combinations can grow very rapidly. Designers may use a collapsed decision table when some combinations cannot occur or produce no distinct behavior, provided the basis for collapsing is documented. For critical decisions, check combination completeness and confirm with the business owner.

### State Transition Testing

*State transition testing* is used when behavior depends on current state and occurring events. A model needs to clearly specify:

- Valid states.
- Triggering events or conditions.
- Permitted next states.
- Actions or side effects accompanying transitions.
- Invalid transitions and how the system handles them.

For example, the course enrollment lifecycle can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Valid enrollment / reserve seat
    PENDING_PAYMENT --> CONFIRMED: Payment succeeded
    PENDING_PAYMENT --> CANCELLED: Payment failed or expired
    CONFIRMED --> COMPLETED: Course completed
    CANCELLED --> [*]
    COMPLETED --> [*]
```

From this model, cases can be derived: payment succeeds while enrollment is pending; payment fails; reservation expires; resending a payment-succeeded event after cancellation; or attempting to transition from `CANCELLED` to `COMPLETED`. The latter transitions must be rejected or handled per confirmed rules.

State transition testing checks more than the final state. Verify the event, pre-transition conditions, updated data, and side effects. For example, when an enrollment expires, the state transitions to `CANCELLED` and the reserved seat must be released exactly once. Checking only the status label on the UI could miss a seat-reservation bug.

## 4. Defining Observable Expected Results

Expected results must be specific enough that two independent testers reach the same conclusion when observing the same actual outcome. A good expectation clearly specifies target objects, values, states, timing, and scope of effects.

Examples of how to write them:

| Vague Expectation | Verifiable Expectation |
|---|---|
| Enrollment succeeded | Creates exactly one enrollment for the learner and course in `PENDING_PAYMENT` state; returns a valid enrollment ID. |
| Out of seats shows error | When remaining seats equal 0, the API returns an error per contract; no enrollment is created and seat count is unchanged. |
| Cancel enrollment | State transitions to `CANCELLED`; the reserved seat is released exactly once; repeating the action does not increment seat count again. |

To define expectations, inspect the following observation layers:

1. **Direct output:** API responses, UI content, error codes, messages.
2. **Stored data:** records, fields, relationships, and uniqueness.
3. **Business state:** states before and after the action, validity of the transition.
4. **Side effects:** seat counts, balances, limits, notifications, or integration events.
5. **Failure safety:** whether data is partially modified, or whether retries cause duplicates.

Expected results need an authoritative source, often called a *test oracle*. An oracle can be acceptance criteria, approved business rules, an API contract, an independent calculation, reference data, or a trusted reference system. Do not treat the system's current output as the standard if the goal is to verify whether that system is correct.

In some problems, every specific output cannot be known in advance. In such cases, use required properties (*metamorphic relations*), data invariants, or comparison with a reference implementation. Whatever approach is used, evaluation criteria must be described before drawing conclusions.

## 5. Example Connecting Requirements to Test Cases

Consider the course enrollment feature. Suppose the business team confirms the following rules:

- The learner must have an active account.
- The course must be open for enrollment; the valid window runs from the start time up to before the end time.
- The course must have at least one seat remaining.
- The learner must have completed prerequisites.
- The learner must not already have a pending-payment or confirmed enrollment for the same course.
- When eligible, the system creates a `PENDING_PAYMENT` enrollment and reserves one seat for 15 minutes. Successful payment transitions the enrollment to `CONFIRMED`; failed payment or reservation expiration transitions it to `CANCELLED` and releases the seat.

This is the test basis for the example. In a real project, each rule must link to an approved requirement or business decision.

### From Rules to Test Conditions

| ID | Test Condition | Suitable Technique |
|---|---|---|
| TCND-01 | Accounts in different states | Equivalence partitioning |
| TCND-02 | Enrollment timestamp at start, inside, and end of window | Equivalence partitioning and boundary values |
| TCND-03 | Remaining seats equal to 1, 0, or greater than 1 | Boundary values |
| TCND-04 | Eligible and ineligible condition combinations | Decision table |
| TCND-05 | Learner already has an active enrollment | Equivalence partitioning and decision table |
| TCND-06 | Payment succeeded, failed, or expired | State transition |
| TCND-07 | Repeated payment events or enrollment requests | State transition, consistency, and risk-based testing |

### Illustrative Test Cases

| ID | Preconditions and Data | Action | Expected Result |
|---|---|---|---|
| TD-001 | Active account; course open; 2 seats remaining; prerequisites met; no existing enrollment; current time within enrollment window | Submit enrollment request | Creates exactly one `PENDING_PAYMENT` enrollment; returns enrollment ID; available seats decrease to 1; hold duration is 15 minutes. |
| TD-002 | Only the account condition fails; all other conditions valid | Submit enrollment request | Rejected per account rule; no enrollment created and no seat reserved. |
| TD-003 | Current time equals start time; all other conditions valid | Submit enrollment request | Accepted because start time is included in the valid window. |
| TD-004 | Current time equals end time; all other conditions valid | Submit enrollment request | Rejected because end time is excluded from the valid window; no enrollment created and no seat reserved. |
| TD-005 | Exactly 1 seat remaining; learner meets all conditions | Submit enrollment request | Accepted and reserves the last seat; remaining seats equal 0, non-negative. |
| TD-006 | Remaining seats equal 0; learner meets other conditions | Submit enrollment request | Rejected; no enrollment created and remaining seats stay 0. |
| TD-007 | Enrollment is in `PENDING_PAYMENT` and within hold window | Send valid payment-succeeded event | Transitions to `CONFIRMED`; no second enrollment created; seat remains marked as used. |
| TD-008 | `PENDING_PAYMENT` enrollment has exceeded hold window | Run expiration job | Transitions to `CANCELLED`; releases exactly one seat; repeated job runs do not release extra seats. |
| TD-009 | Learner already has a `PENDING_PAYMENT` or `CONFIRMED` enrollment for the same course; other conditions valid | Submit another enrollment request | Rejects duplicate enrollment; keeps existing enrollment and seat count unchanged; no second record created. |
| TD-010 | Only 1 seat remaining; two different learners meet all conditions and submit nearly simultaneously | Submit two concurrent enrollment requests | Only one request is accepted; the other is rejected as out of seats; seat count is non-negative and only one seat is reserved. |

The test cases above illustrate structure and linkage. Specific error codes, seat calculation mechanics, when the 15-minute timer starts, and late-event handling must be confirmed in the actual contract before using them as acceptance criteria.

### Building a Traceability Matrix

A traceability matrix links requirements, models, test conditions, test cases, and evidence. A minimal format:

| Requirement / Rule | Model Element | Test Condition / Test Case | Evidence to Store |
|---|---|---|---|
| Account must be active | Decision condition | TCND-01, TD-002 | Rejection response, no enrollment record |
| Enrollment window is `[start, end)` | Time boundary | TCND-02, TD-003, TD-004 | Submission timestamp, response, data state |
| No enrollment when full | Seat boundary and decision condition | TCND-03, TD-005, TD-006 | Seats before/after, enrollment record |
| No duplicate active enrollment for same course | Decision condition and data class | TCND-05, TD-009 | Existing enrollment, response, record count |
| Payment determines enrollment state | State model | TCND-06, TD-007, TD-008 | State history, seat count, processed events |
| Do not oversell seats on concurrent requests | Seat boundary and concurrency risk | TCND-03, TCND-07, TD-010 | Outcomes of both requests, seat count, created enrollments |

Traceability helps answer three questions: which requirements have not been tested, which test cases are no longer suitable after requirements change, and which evidence supports a conclusion on a requirement. When requirements change, the team can follow the links to identify test cases to update or re-run.

## 6. Risk-Based Test Prioritization

Not every test case carries the same weight. *Risk-based testing* prioritizes situations where defects are likely to cause severe consequences or occur frequently. A practical evaluation looks at:

- **Impact:** how much does a defect affect finances, data, access permissions, learning progress, or reputation?
- **Likelihood:** is the logic complex, frequently modified, heavily integrated, or historically prone to similar defects?
- **Detectability:** would the defect be easily noticed by users or monitoring systems, or could it silently corrupt data?

The team can score each factor on an agreed scale and use the result to rank order. There is no single scoring formula fitting every project; what matters is applying criteria consistently and documenting the rationale for priorities.

In the course enrollment example, scenarios such as two people claiming the last seat, reserved seats failing to release after expiration, or duplicate payment events can corrupt data and affect many users. These usually need higher priority than checking a minor notification text. However, risk-based testing does not mean skipping low-risk requirements; it guides ordering, depth, and resource allocation when time is limited.

Risk also guides coverage depth. For sensitive features, you may need to verify all valid and invalid state transitions, critical condition combinations, retries, concurrency, and error recovery. For simpler features, equivalence partitioning and a few boundary values may suffice to reach the desired confidence level.

## 7. Practical Test Case Design Workflow

A workflow that can be applied per requirement or rule group:

1. **Read and clarify the test basis.** Extract requirements, rules, exceptions, acceptance criteria, and constraints. Log ambiguities instead of guessing.
2. **Identify test conditions.** Break requirements into verifiable aspects, covering success, rejection, error, and side-effect cases.
3. **Select suitable models.** Use partitions for data domains, boundary values for transition points, decision tables for condition combinations, state models for lifecycles, and flows for interaction sequences.
4. **Derive data and situations.** Pick representatives of each partition, values near boundaries, decision rules, and transitions to test. Consider valid, invalid, and combined data.
5. **Write expected results.** Describe outputs, states, stored data, and side effects. Ensure every expectation has an oracle or authoritative source.
6. **Assess risks and prioritize.** Prioritize cases with high impact, high likelihood, or low detectability.
7. **Establish traceability and review.** Link test cases to requirements and models; check for coverage gaps, duplicates, and unconfirmed assumptions.
8. **Update when requirements change.** Identify affected models, data, test cases, and expected results; re-run related tests.

### Minimal Test Case Field Template

| Field | Content to Record |
|---|---|
| ID and name | Unique ID, brief situation description |
| Source link | Related requirement, rule, acceptance criterion, or model |
| Objective | Behavior or risk to verify |
| Preconditions | System state, account, data, and permissions needed before running |
| Input data | Specific values, equivalence partition, boundary value, or condition combination |
| Execution steps | Ordered actions sufficient for reproduction |
| Expected result | Observable outputs, states, data, and side effects |
| Priority | Risk level and rationale |
| Evidence | Logs, responses, screenshots, data queries, or transaction IDs to save |

A test case should have a clear scope and be reproducible. If one test case checks too many independent behaviors, pinpointing the cause on failure becomes hard. If a test case merely repeats the same data without testing another condition or risk, it adds cost without adding meaningful coverage.

## 8. Common Mistakes

- **Writing test cases directly from prose without analyzing rules.** Easily misses condition combinations, exceptions, and states.
- **Testing only the happy path.** Rejection branches, integration errors, retries, and invalid state transitions often harbor high risks.
- **Choosing data arbitrarily.** A mid-range value cannot substitute for boundary testing or representatives of other partitions.
- **Vague expectations.** "Displays correctly" or "processes successfully" does not specify what to observe.
- **Checking the UI while ignoring data and side effects.** The screen can look right while records, balances, or states are already wrong.
- **Modeling based on unconfirmed assumptions.** A decision table or state diagram may look complete yet still violate business rules.
- **Failing to maintain traceability.** When requirements change, the team does not know which test cases need editing or re-running.
- **Counting test cases as the sole quality metric.** Meaningful coverage depends on the requirements, branches, boundaries, states, and risks actually tested.

## 9. Design Quality Self-Check

Before moving test cases to preparation and execution, ask yourself:

- Does every test case have a clear source requirement or rule?
- Have critical conditions, data classes, boundaries, and states been modeled?
- Are success, rejection, error, and invalid-transition cases included as appropriate for scope?
- Does input data represent the intended partition or boundary point under test?
- Are expected results observable and verifiable against an authoritative source?
- Are side effects such as records, counts, states, and events verified?
- Does priority reflect defect impact and likelihood?
- Can you trace from test cases back to requirements and from requirements to test evidence?

Once the answers are clear, the test design can be reviewed and handed off for data setup, environment preparation, and execution. Throughout the product lifecycle, requirements, models, test cases, and expected results must be updated in sync so test conclusions always rest on current rules.
