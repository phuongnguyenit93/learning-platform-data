# Designing from External Behavior, Code Structure, and Experience

When testing a course registration feature, you can start from the questions visible to users: can an eligible learner register for a class with open seats, is an ineligible learner rejected, and how does the system handle two people competing for the last seat? However, looking only at external behavior may not uncover every path in the code. A database error-handling branch might never be triggered; an authorization check might be bypassed in an internal call path. Conversely, reading code alone does not reveal whether learners understand the messages or can complete the task in practice. Experience from past incidents and common user mistakes can suggest scenarios that neither requirements nor code reviews mention.

Therefore, testers can design test cases from three complementary perspectives:

1. **External behavior (specification-based / black-box):** based on requirements, contracts, and how the system is expected to respond to inputs, states, and actions.
2. **Code structure (structure-based / white-box):** based on internal structure such as statements, branches, conditions, data flow, and exception handling.
3. **Experience (experience-based):** based on the tester's knowledge, previously encountered defects, user characteristics, checklists, heuristics, and purposeful exploration.

The three perspectives answer different questions. They are not three tiers of quality, nor do they replace one another. A sound strategy combines them according to risk, objectives, and the types of evidence needed.

This lesson belongs to the **Test Design Mindset** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds the foundation from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose between manual and automated testing, log defects, and evaluate coverage by risk. This lesson focuses on the mindset for choosing design perspectives and techniques so that a test suite has a clear basis rather than being a randomly invented list of actions.

## Learning Objectives

After this lesson, you can:

1. Explain the differences among designing from external behavior, code structure, and experience.
2. Choose appropriate black-box techniques such as equivalence partitioning, boundary value analysis, decision tables, state transitions, and use cases.
3. Read code structure at the necessary level to design white-box tests for statements, branches, conditions, data flow, and exceptions.
4. Use exploratory testing, error guessing, checklists, and incident experience to identify high-risk scenarios.
5. Combine all three perspectives on the same feature without confusing requirement coverage with code coverage.
6. Construct test conditions, data, expected results, and oracles from each perspective.
7. Prioritize test cases by risk, defect-detection capability, cost, and scope.
8. Recognize the limitations of each technique and avoid treating test counts or coverage percentages as absolute proof of quality.

## 1. What Is Test Design?

**Test design** is the process of transforming a test basis, risks, and test objectives into test conditions, test cases, test data, and expected results. A test basis can be requirements, user stories, acceptance criteria, API contracts, business models, architecture, code, incident reports, or applicable regulations.

A good design answers:

- What is being tested and why?
- What source serves as the basis for the expected behavior?
- What are the initial state, inputs, and actions?
- Which representative, boundary, and error scenarios need to be tried?
- Where are results observed and with which oracle are they compared?
- Which risks are covered and which are not?
- Can this test case be reproduced and automated?

Test design is not merely writing steps to click buttons. Before writing procedures, a tester needs to build a model of behavior, states, data, structure, and the ways the system can fail.

### 1.1. Test Basis and Design Perspectives

| Test basis | Typical perspective | Example question |
| --- | --- | --- |
| Requirements, user stories, acceptance criteria | External behavior | Can an eligible user register? |
| API contract, schema, business rules | External behavior | Do responses, statuses, and errors follow the contract? |
| State diagrams, business flows | External behavior | Which state transitions are allowed? |
| Source code, control flow, data flow | Code structure | Which error branches, conditions, and data paths have not been executed? |
| Incidents, historical defects, support feedback | Experience | Which defects have occurred before and under what conditions could they recur? |
| Domain heuristics and checklists | Experience | Which common assumptions might be wrong? |

A single test basis can support multiple perspectives. For example, acceptance criteria specify capacity limits; code reveals a race-condition handling branch; a past incident suggests testing retry after timeout. Combining sources clarifies why a test case is needed and what evidence will prove it.

### 1.2. Do Not Equate Perspective with Test Level

Black-box, white-box, and experience-based are **design approaches or techniques**. Unit, component, integration, system, and acceptance are **test levels**. You can use black-box at the unit level when only the function contract is known; you can use white-box at the integration level when adapter branches need coverage; you can use exploratory testing at the system level.

Similarly, manual and automated are **execution approaches**. A black-box test case can be executed manually or automatically; a white-box test can use a unit test framework or analysis tools.

## 2. Designing from External Behavior: Specification-Based / Black-Box

Black-box test design builds cases from what the system must do, without needing to know how the code is implemented. The tester treats the system as a box that receives inputs, holds state, and produces outputs or side effects.

This perspective is especially useful when verifying:

- Correctness against requirements and contracts.
- User behavior and business flows.
- Public APIs and integration between components.
- Data rules, limits, and states.
- Valid and invalid scenarios.

Black-box does not mean only clicking the UI. You can test through APIs, messages, files, database read models, or user interfaces, as long as expected results are derived from the specification and observed behavior.

### 2.1. Equivalence Partitioning

Inputs are divided into groups that the system is expected to process similarly. Instead of trying every value, select a representative from each meaningful group.

Example of a class that accepts up to 30 learners:

| Partition | Representative data | Expectation |
| --- | --- | --- |
| Current count valid with seats available | 12 CONFIRMED learners | Registration can be accepted if other conditions are met |
| Full | 30 CONFIRMED learners | Reject new registration |
| Invalid data | Negative or missing capacity | Reject data/configuration per contract |
| Class state not accepting registrations | CLOSED | Reject |
| Ineligible user | SUSPENDED account | Reject |

Partitioning must be grounded in processing rules. Two values belong to the same equivalence class only when there is justification that they are processed in the same way relative to the test objective. Do not split classes based solely on intuition.

### 2.2. Valid and Invalid Partitions

For an email field, classes might include:

- Valid address per product rules.
- Missing local part or domain.
- Contains whitespace or disallowed characters per policy.
- Exceeds maximum length.
- Empty/null if the field is required.

There is no need to invent a custom email standard if the product already has a contract or chosen validation library. Expected test results must reflect the actual approved rules rather than imposing a regex made up by the tester.

### 2.3. Boundary Value Analysis

Defects often appear at boundaries between two processing regions. With a capacity of 30, important values are:

| Current learner count | Position | Expectation |
| ---: | --- | --- |
| 28 | Below boundary | Seats available |
| 29 | Just below boundary | Exactly one seat left |
| 30 | At boundary | Full |
| 31 | Above boundary | Over-limit state that must be prevented/investigated |

When testing registration quantities, also consider the requested quantity and remaining capacity. For example, if one seat remains and a request asks to register two people, it must be handled according to the atomicity rule: reject the entire request or allow partial registration? The expected result must state this explicitly.

### 2.4. Decision Table

Decision tables fit well when the outcome depends on multiple combined conditions.

Example class registration policy:

| Condition | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Account ACTIVE | Yes | Yes | No | Yes |
| Class OPEN | Yes | Yes | Yes | No |
| Seats available | Yes | No | Yes | Yes |
| Previously registered | No | No | No | No |
| Action | Allow registration | Reject | Reject | Reject |

Decision tables clarify which conditions lead to which actions and help uncover unspecified combinations. When there are many conditions, eliminate impossible combinations or merge equivalent rules with justification. Do not enumerate every combination mechanically.

### 2.5. State Transition Testing

When behavior depends on prior state, a state model helps design cases for valid and invalid transitions.

Example class registration:

~~~mermaid
stateDiagram-v2
    [*] --> NOT_REGISTERED
    NOT_REGISTERED --> PENDING: submit registration
    PENDING --> CONFIRMED: seats available and eligible
    PENDING --> REJECTED: ineligible
    CONFIRMED --> CANCELLED: valid cancellation
    REJECTED --> NOT_REGISTERED: fix eligibility / re-register per policy
    CANCELLED --> [*]
~~~

Test cases can include:

- NOT_REGISTERED → PENDING → CONFIRMED.
- PENDING → REJECTED when the class is full.
- CONFIRMED → CANCELLED when policy allows cancellation.
- Attempting CANCELLED → CONFIRMED when not permitted.
- Sending the same request multiple times to verify idempotency.

State transition testing is useful for workflows, payments, approvals, account lifecycles, and ticket handling. Check the state, the event, and the authorization to perform the transition.

### 2.6. Use-Case and End-to-End Scenarios

Use-case testing starts from an actor's goal and interaction flow. A use case typically has:

- Primary actor and secondary/dependent actors.
- Preconditions.
- Trigger.
- Main flow.
- Alternate flows.
- Exception flows.
- Postconditions.

For example, "learner registers for a class" has a main flow when seats are available, an alternate flow when approval is pending, and an exception flow when the class has just filled up. Designing from use cases ensures tests reflect user tasks rather than checking individual endpoints in isolation.

### 2.7. Combinatorial and Pairwise Testing

When many factors can combine—browser, role, device type, network state, file type—the full number of combinations can be huge. Pairwise testing selects a set of cases such that every pair of values across factors appears at least once, according to a defined model.

Pairwise is useful for reducing combinations when many defects arise from interactions between two factors. It does not guarantee finding defects that appear only in combinations of three or more factors, nor does it replace tests for known high-risk combinations.

Example factors:

| Factor | Values |
| --- | --- |
| Role | Learner, instructor |
| Browser | Browser A, Browser B |
| Network | Normal, high latency |
| File | Valid PDF, oversized file |

Tools can generate pairwise sets, but practical constraints must be reviewed—for example, an instructor does not run a learner's assignment submission flow if the use case disallows it.

## 3. Designing from Code Structure: Structure-Based / White-Box

White-box test design uses knowledge of internal structure to select inputs and execution paths. The goal is to test statements, branches, conditions, data flow, and error handling that black-box tests might not cover.

This perspective is typically useful at the unit, component, and integration levels, though it can be applied at higher levels when call flows or architecture need to be understood.

### 3.1. Statement Coverage

Statement coverage measures the proportion of executable statements executed by the test suite:

\[
Statement\ coverage =
\frac{\text{number of executed statements}}{\text{total measurable statements}}
\times 100\%
\]

For example, a function has statements that check state, check capacity, and create a registration. A test that only exercises the successful registration branch may execute many statements while missing statements that handle rejection.

Statement coverage shows that code was executed, not that expected results are correct. A test can run an incorrect statement and still PASS if it lacks proper assertions.

### 3.2. Branch Coverage

Branch coverage checks whether decision branches (true/false or possible outcomes) have been executed. For example:

~~~python
def can_register(account_active, class_open, seats_left):
    if not account_active:
        return False
    if not class_open:
        return False
    if seats_left <= 0:
        return False
    return True
~~~

To cover the branches, test:

- account_active = False.
- account_active = True, class_open = False.
- account_active = True, class_open = True, seats_left = 0.
- account_active = True, class_open = True, seats_left = 1.

Because of short-circuit evaluation, one run may not evaluate subsequent conditions. Therefore, test data must be chosen so that each decision outcome is executed.

### 3.3. Condition Coverage and Multiple-Condition Thinking

Condition coverage checks whether each component boolean condition has taken both true and false values. Given the expression:

~~~python
eligible = account_active and class_open and seats_left > 0
~~~

The component conditions are `account_active`, `class_open`, and `seats_left > 0`. A test set that only changes the first value might prevent later conditions from being evaluated due to short-circuiting.

Condition coverage and branch coverage measure different things. It is possible to achieve condition coverage without achieving every decision outcome in certain complex structures. For systems requiring high assurance, stronger criteria such as Modified Condition/Decision Coverage (MC/DC) may be needed, depending on applicable standards and policies.

MC/DC requires demonstrating that each component condition can independently change the decision outcome while other conditions are held appropriately. This is a stricter technique, typically found in high-assurance domains; it does not need to be applied mechanically to every project.

### 3.4. Path Coverage and Combinatorial Path Limits

Path coverage examines paths through control flow. With loops, recursion, or many conditions, the number of paths can be very large or infinite. Consequently, full path coverage is usually impractical for complex programs.

Instead of claiming to cover every path, select:

- Main path.
- Rejection paths.
- Exception paths.
- Retry/timeout paths.
- Loop boundary paths (0 iterations, 1 iteration, multiple iterations, or limit).
- High-risk paths or paths that previously caused incidents.

Document the scope of selected paths and the rationale.

### 3.5. Data-Flow Testing

Data-flow testing focuses on where variables are defined, used, and modified. It can uncover:

- Variables used before initialization.
- Values overwritten before use.
- Branches using stale values.
- Sensitive data flowing into inappropriate logs or outputs.
- State updated in one branch but forgotten in another.

For example, `seats_left` is read before a transaction locks the row; a concurrent request can make that stale value wrong by the time of the write. White-box review helps spot where concurrency tests are needed, though reading code alone does not prove a race condition occurs; controlled dynamic testing or appropriate concurrency analysis is needed.

### 3.6. Exceptions, Error Handling, and Resource Cleanup

Designing from code structure requires examining:

- Which exceptions can be raised?
- Are the right error types caught?
- Are exceptions swallowed and turned into a success return?
- Does the transaction roll back when a later step fails?
- Are locks, file handles, connections, or temporary files released?
- Does retry duplicate side effects?

For example, in class registration: if writing the registration succeeds but emitting an event fails, does the system have an outbox/retry mechanism? If the transaction rolls back, is the seat count decremented erroneously? Such questions suggest test conditions for dependency failures.

### 3.7. Code Coverage Is Not the Sole Measure of Quality

High coverage can still accompany weak tests:

- Statements execute without proper assertions.
- Expected results are computed using the same implementation logic.
- Only happy paths with a single role are tested.
- Side effects or final data are not verified.
- Concurrency and failures are not simulated.

Low coverage can also reflect out-of-scope or generated code, so context matters. Use coverage to find unexecuted regions and guide tests, not as a single percentage to certify quality.

## 4. Designing from Experience: Experience-Based

Experience-based test design uses the tester's knowledge, defect history, user behavior, and heuristics to find worthwhile scenarios to try. This technique is useful when specifications are incomplete, systems are complex, or real-world risks are hard to enumerate exhaustively.

### 4.1. Error Guessing

Error guessing means predicting failure-prone areas based on experience. For example:

- Clicking the register button twice.
- Refreshing the page right after submission.
- Losing network after the server processes the request but before the client receives the response.
- Using two tabs to operate on the same resource.
- Changing roles or memberships while a session is still active.
- Entering data with leading/trailing whitespace, Unicode, or very long values.
- Performing an action at the exact deadline timestamp.
- Reopening an old link after access has been revoked.

Error guessing is not arbitrary guessing. Each hypothesis should tie to an explainable failure mechanism, such as non-idempotent retry, stale cache, or UI-only authorization checks.

### 4.2. Checklist-Based Testing

Checklists record points to verify based on team experience and standards.

Example checklist for class registration:

- Register when seats are available.
- Register when the class has just filled up.
- Duplicate registration.
- Suspended learner.
- Closed or cancelled class.
- Two concurrent requests competing for the last seat.
- Timeouts and retries.
- Cancel registration and release seat.
- Permission to view class roster.
- Notifications and audit logs.

Checklists help reduce omissions, but they do not replace detailed expected results. Marking "checked retry" without noting conditions and oracles leaves others unaware of which retry scenario was actually tested.

### 4.3. Exploratory Testing

Exploratory testing combines learning, test design, and execution within the same session. The tester observes the system, forms hypotheses, experiments, updates understanding, and adjusts next steps.

A good exploratory session has:

- **Charter:** session objective and scope.
- **Timebox:** planned duration.
- **Test ideas:** initial exploration directions.
- **Notes:** actions, data, states, and observations.
- **Evidence:** screenshots, logs, request IDs, or necessary records.
- **Debrief:** findings, open questions, and test cases to keep.

Example charter:

> In 45 minutes, explore the class registration flow under unstable network conditions and multiple open tabs. Focus on duplicate registration, inconsistent displayed states, and the risk of overbooking past capacity. Use two test accounts and a sandbox class with exactly one seat remaining.

Exploratory does not mean unplanned testing. The charter sets boundaries and goals; notes enable reproduction; the debrief turns important findings into test cases or defects.

### 4.4. Heuristics and Tours

A heuristic is a thinking aid, not a rule guaranteed to find defects. Useful tours include:

- **User tour:** walk through journeys as a new user, frequent user, or users with different permissions.
- **Data tour:** try empty, small, large, duplicate, Unicode, malformed, and accumulated data.
- **State tour:** traverse main states, intermediate states, error states, and unusual transitions.
- **Interface tour:** inspect messages, navigation, keyboard use, responsiveness, and accessibility.
- **Dependency tour:** observe behavior when APIs, databases, storage, email, or queues are slow or failing.
- **Time tour:** check deadlines, session expiration, day boundaries, and scheduled jobs.

Tours broaden perspectives systematically, especially when requirements do not spell out every scenario.

### 4.5. Learning from Historical Defects and Incidents

Past defects are a valuable source of test ideas. When a defect is fixed, ask:

- Which condition triggered the defect?
- Why didn't existing tests catch it?
- Were any input classes, states, or roles missed?
- Can a stable regression test be created?
- Should a checklist item or static rule be added?
- Does the same failure mechanism appear in other features?

Do not merely copy old reproduction steps. Identify the underlying mechanism and variants likely to cause similar failures.

## 5. Comparing the Three Perspectives

| Criterion | External behavior (black-box) | Code structure (white-box) | Experience (experience-based) |
| --- | --- | --- | --- |
| Primary basis | Requirements, contracts, business models | Source, control/data flow, architecture | Experience, incidents, heuristics, exploratory |
| Question | Does the system do what was requested? | Which code paths/conditions need to execute? | What is easily missed or likely to break in practice? |
| Techniques | Equivalence, boundary, decision table, state transition, use case, pairwise | Statement, branch, condition, path, data-flow, exception | Error guessing, checklist, exploratory, tours |
| Typical timing | From requirements through system/acceptance | When code or structure is available to analyze | Throughout, especially under uncertainty |
| Strengths | Aligned with behavior and needs; implementation-independent | Uncovers unexecuted branches/paths and structural bugs | Flexible; leverages tacit knowledge and defect history |
| Limitations | May miss undocumented code paths; requirements can be incomplete | May check code while missing business intent; coverage does not prove correctness | Hard to repeat if poorly documented; skill-dependent |
| Evidence | Expected from specification vs. observed actual | Coverage, assertions, data-flow, and execution results | Notes, evidence, defects, verified test ideas |

No single perspective is complete on its own. Black-box clarifies required behavior; white-box reveals which code structures were traversed; experience asks questions neither specifications nor code coverage suggest.

## 6. End-to-End Example: Designing Tests for Class Registration

### 6.1. Business Context

An online learning platform has a class registration feature. The product owner has confirmed these rules:

1. Only ACTIVE accounts eligible to study in the current term may register.
2. The class must be OPEN and have seats available.
3. A learner cannot have two CONFIRMED registrations for the same class.
4. When exactly one seat remains, at most one concurrent request may be confirmed.
5. If a request times out after server processing, retrying with the same idempotency key does not create a duplicate registration.
6. Learners only view their own registrations; instructors only view rosters for assigned classes.
7. Final results must be clearly displayed and queryable later.

Suppose class L-101 has capacity 30 and currently has 29 CONFIRMED learners. Learners A and B are both ACTIVE and not yet registered for this class. This is a high-risk scenario because two requests may compete for the last seat.

### 6.2. External Behavior Perspective

From the specification, the team designs classes and conditions:

| Technique | Test idea | Expected |
| --- | --- | --- |
| Equivalence partitioning | ACTIVE learner, OPEN class, seats available | Registration can be confirmed |
| Equivalence partitioning | SUSPENDED account | Reject, do not create registration |
| Boundary value | 1 seat remaining | One new registration can succeed |
| Boundary value | 0 seats remaining | Reject |
| Decision table | CLOSED class with seats available | Reject due to class state |
| State transition | NOT_REGISTERED → PENDING → CONFIRMED | Valid state transition |
| State transition | CONFIRMED → CONFIRMED via repeated request | No duplicate record created |
| Use case | Learner registers and views result again | Consistent result and state |

Black-box cases do not need to know whether the system uses SQL locks, optimistic concurrency, or queues. Expected results are determined from contracts and business rules.

### 6.3. Code Structure Perspective

Suppose the code has the following high-level logic:

~~~python
def register(student, course, idempotency_key):
    if not student.active:
        return "REJECTED"
    if course.status != "OPEN":
        return "REJECTED"
    if course.confirmed_count >= course.capacity:
        return "FULL"
    if already_registered(student.id, course.id):
        return "DUPLICATE"
    create_registration(student.id, course.id, idempotency_key)
    return "CONFIRMED"
~~~

From this structure, the tester identifies branches:

- Account not active.
- Class not OPEN.
- Class full.
- Learner already registered.
- Registration created successfully.

Unit/component tests can be designed so each branch executes and assertions verify outcomes. However, the code raises a crucial question: are checking `confirmed_count` and creating the registration inside an atomic operation? Two requests might both read 29 and then both create the 30th and 31st records.

White-box review therefore suggests a concurrency test and checking locking/constraint mechanisms. A test that only achieves branch coverage can still miss a race condition if all runs execute sequentially.

### 6.4. Experience Perspective

From incidents in similar systems, the tester can propose:

- User clicks the button twice due to slow UI response.
- User opens two tabs and submits simultaneously.
- First request persists data but the response is lost; client retries.
- Two learners compete for the last seat.
- Instructor changes class state while the learner is submitting a request.
- Session expires mid-action.
- Cache shows seats available even though the database is full.
- Notification job runs late or sends duplicates.

These ideas must be turned into conditions with preconditions, steps, and expected results. Do not write vaguely "try abnormal scenarios."

### 6.5. Combining into a Targeted Test Set

| ID | Primary perspective | Condition | Evidence objective |
| --- | --- | --- | --- |
| TC-REG-01 | Black-box | A registers for OPEN class with seats | Correct business behavior |
| TC-REG-02 | Black-box | Class has just filled up | Correct boundary and rejection |
| TC-REG-03 | White-box | Every condition-check branch executes | Branch coverage and assertions |
| TC-REG-04 | Experience-based | Click register twice | Detect duplicates from repeated action |
| TC-REG-05 | Experience-based + black-box | Two learners compete for last seat | Capacity is not exceeded |
| TC-REG-06 | Experience-based + white-box | Response lost after commit, then retry | Idempotency and recovery |
| TC-REG-07 | Black-box | Learner views another's registration | Proper authorization |
| TC-REG-08 | White-box + black-box | Database insert fails after seat check | Proper rollback/consistency |

One case can involve multiple perspectives. The "Primary perspective" column identifies the prominent test basis without forbidding combinations.

### 6.6. Designing the Last-Seat Contention Case

**Objective:** verify that two concurrent requests do not push CONFIRMED registrations past capacity.

**Preconditions:**

- Class L-101 has capacity 30 and 29 CONFIRMED registrations.
- A and B are ACTIVE and not registered for L-101.
- Both accounts have separate sessions.
- The test environment allows controlling request submission timing.

**Execution:**

1. Prepare two registration requests with different idempotency keys.
2. Send nearly simultaneously via two test clients.
3. Capture responses, request IDs, traces, and timestamps.
4. Wait for final state within the defined timeout.
5. Read the CONFIRMED registration count and learner/class links from an authoritative test data source.

**Expected:**

- At most one request is confirmed successfully.
- Final CONFIRMED registration count does not exceed 30.
- No duplicate CONFIRMED registration exists for the same learner/class.
- The other request receives rejection or waitlist status per contract.
- No extra side effects such as two confirmation notifications for one registration.

**Contributing perspectives:**

- Black-box: capacity and business expected results.
- White-box: transaction, lock, unique constraint, conflict-handling branch.
- Experience-based: last-seat contention and timing races that historically caused defects.

## 7. From Idea to Executable Test Case

A test idea is not yet a test case. It must be turned into a structure clear enough for others to run and evaluate.

### 7.1. Test Case Template

~~~text
Test Case ID:
Title:
Risk / Requirement:
Design perspective: Black-box / White-box / Experience-based / Combined
Technique:
Preconditions:
Test data:
Steps:
Expected result:
Oracle / source:
Evidence to collect:
Postconditions / cleanup:
Priority:
Automation candidate:
Limitations:
~~~

### 7.2. Complete Example

| Field | Content |
| --- | --- |
| ID | TC-REG-06 |
| Title | Retry after lost response does not create a second registration |
| Risk/requirement | R-REG-05: one registration intent produces only one outcome |
| Design perspective | Combined black-box, white-box, and experience-based |
| Technique | State transition, error guessing, data-flow/transaction review |
| Preconditions | A ACTIVE; L-101 OPEN with seats; no registration for A |
| Data | Idempotency key K-TEST-01; fixed request payload |
| Steps | Send request; simulate lost response after server commit; retry with same key; query final state |
| Expected | One registration; retry response returns consistent result; no duplicate side effects |
| Oracle | Idempotency rule and registration data source |
| Evidence | Request ID, trace, registration ID, record count, event/outbox record |
| Cleanup | Revoke session and delete fixtures |
| Priority | High due to risk of duplicate data and wrong capacity |
| Automation | Automatable in integration tests with controlled fault injection |
| Limitations | Requires simulating response loss at the right point; does not cover all network errors |

### 7.3. Expected Results Must Be Independent

Do not use the `register()` function under test to determine the expected registration count. Expected results must come from capacity/idempotency rules and independent fixture data. When checking record counts, use an authoritative source and read-only queries or approved verification APIs.

## 8. Choosing Perspectives by Question and Risk

You do not need to apply all three perspectives equally to every feature. Start from risks and the questions that need answers.

| Situation | Primary perspective | Supplement |
| --- | --- | --- |
| New requirement with many rules and boundaries | Black-box | Experience-based to uncover ambiguity |
| Code change in critical calculation function | White-box | Black-box with independent business examples |
| Incident caused by retry or timeout | Experience-based | White-box to inspect error flow; black-box for regression |
| Tenant-scoped authorization API | Black-box | White-box enforcement point review and experience-based IDOR/BOLA ideas |
| Internal structure refactor with unchanged contract | White-box | Black-box regression to protect behavior |
| New UI unfamiliar to users | Experience-based | Black-box per acceptance criteria and usability observation |
| Concurrent update handling | White-box | Experience-based timing ideas; black-box invariant checks |
| External service integration | Black-box contract | White-box adapter review; experience-based timeout, retry, rate limit tests |

### 8.1. Risk-Based Prioritization

Risk can be assessed by examining:

- **Impact:** consequences if the defect occurs.
- **Likelihood:** probability that the condition occurs.
- **Exposure:** extent to which users or systems can hit it.
- **Detectability:** ability to detect before impact occurs.
- **Change risk:** degree of change and stability history of the component.

These are factors for discussion and classification; if the organization uses a risk matrix or scoring model, follow the agreed model. Do not invent pseudo-precise scores lacking data.

Example:

| Risk | Impact | Recommended design perspectives |
| --- | --- | --- |
| Exceeding capacity during concurrent registration | High | Black-box invariants + white-box concurrency paths + race experience |
| Wrong button label displayed | Low/medium depending on impact | Black-box UI + exploratory/user observation |
| Learner views another's submission | Very high | Black-box authorization matrix + white-box policy enforcement + experience-based ID manipulation ideas |
| Date formatting function uses wrong locale | Medium | Black-box locale/boundary + experience-based timezone cases |

### 8.2. Cost and Reusability

A test case has high value when it covers an important risk, has a clear oracle, is stable, and has reasonable maintenance cost. Do not choose tests merely because they are easy to automate or achieve coverage easily. An exploratory session can find a critical defect; a small unit test can guard a billing branch; an E2E test can confirm core journeys. Each has its place.

## 9. Coverage: What It Measures and What It Does Not

Across the three perspectives, different forms of coverage exist:

| Coverage | Question | Source |
| --- | --- | --- |
| Requirement coverage | Which requirements/acceptance criteria have tests? | Requirement traceability |
| Risk coverage | Which risks have conditions and evidence? | Risk register, test plan |
| Input/partition coverage | Which partitions and boundary values were tried? | Black-box design |
| State/transition coverage | Which states and transitions were traversed? | State model |
| Decision/condition coverage | Which code branches and conditions executed? | White-box coverage tool |
| Data-flow coverage | Which data definitions/uses were checked? | Data-flow analysis/tests |
| Experience coverage | Which tours, charters, heuristics, and defect histories were examined? | Exploratory notes/checklists |

These coverage metrics cannot be added into a single percentage without a clear model. 100% branch coverage does not mean every requirement was checked. 100% requirement mapping does not mean code paths and error handling executed. A fully checked checklist does not prove all predictable experience-based defects were found.

### 9.1. Traceability Matrix

| Risk/requirement | Black-box condition | White-box focus | Experience idea | Evidence/status |
| --- | --- | --- | --- | --- |
| Capacity does not exceed 30 | Boundaries 29/30/31; last-seat contention | Transaction/lock/unique constraint | Two concurrent requests | Test run + DB state |
| No duplicate registration | Duplicate request | Idempotency branch | Double-click, refresh, retry | Registration count |
| No cross-class access | Role/tenant matrix | Authorization enforcement path | Swap resource ID | API response + state |
| Closed class rejects registration | State transition | `class.status` branch | Close class mid-session | State/audit evidence |
| Database error does not corrupt state | Error response and invariants | Exception/rollback path | DB timeout after seat check | Trace + DB state |

The matrix does more than list test names. It connects why we test with design approach, observation points, and actual evidence. When risks change, the team can identify which conditions to add or rerun.

## 10. Organizing the Test Suite and Avoiding Duplication

### 10.1. Group by Purpose, Not Only by Screen

A suite can be organized by:

- Business capability: class registration, submission, grading.
- Risk: access control, integrity, retry, concurrency.
- Level: unit, component, integration, system, acceptance.
- Technique: boundary, state transition, branch, exploratory.
- Environment conditions: browser, device, load, or dependencies.

A test case can carry multiple tags, but it needs one clear identifier and management source. Do not create copies just to appear in multiple suites when references work.

### 10.2. Avoiding Duplicate Tests

Two tests are not duplicates merely because they hit the same endpoint. Compare:

- Are the condition and risk the same?
- Do data and state differ meaningfully?
- Does the oracle check the same property?
- Do they differ in test level or evidence source?
- Does one test guard a specific regression that the other does not?

If two tests truly check the same condition, same oracle, and same scope, consider merging them or keeping one at a more appropriate level. If one test checks the API contract and another checks the UI journey, they can complement each other.

### 10.3. Test Pyramid and Perspective Placement

Unit/component tests run fast and suit many white-box conditions. Integration/API tests suit contracts, transactions, and backend authorization. System/E2E tests check external journeys but are slower and environment-dependent. Exploratory and usability testing provide insights automation struggles to replace.

There is no fixed pyramid ratio for every project. Choose test levels based on risk, oracle isolation, feedback speed, and maintenance cost.

## 11. Combining Manual and Automated Testing in Design

### 11.1. When to Automate?

Appropriate when:

- Expected results are clear and mechanically checkable.
- Tests need to run frequently or across many builds.
- Data/fixtures can be created and cleaned up safely.
- Results are stable and reproducible.
- Maintenance cost is lower than repeated value.

Examples: capacity boundary tests, API state checks, branch assertions, retry/idempotency in integration tests.

### 11.2. When to Test Manually or Exploratory?

Appropriate when:

- Requirements are still ambiguous or behavior needs to be learned.
- Messaging, comprehensibility, and usability must be evaluated.
- The tester needs to adapt hypotheses while exploring.
- Complex scenarios lack stable fixtures or automated oracles.
- User task execution needs direct observation.

Examples: exploratory tour for new learners, evaluating messages when a class just fills, checking experience on assistive devices.

### 11.3. Automation Does Not Replace Design Thinking

Scripts run fast, yet they can:

- Use unrepresentative data.
- Check only status codes.
- Copy expected results from implementation.
- Fail to verify side effects.
- Ignore known risks.
- Produce false positives due to timing.

Before automating, define the test basis, condition, oracle, evidence, and cleanup. Otherwise, the team merely automates a sequence of actions without knowing what it proves.

## 12. Common Mistakes When Choosing Perspectives

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only black-box | May miss error branches and untriggered code paths | Add white-box and error-path review |
| Using only white-box | High code coverage but wrong requirements or UX | Start from requirements and user behavior |
| Relying only on experience | Tests depend on individuals, hard to repeat | Write charters, evidence, and convert findings into cases |
| Treating branch coverage as quality | Branches run but assertions may be weak | Check oracles, expected results, and post-states |
| Treating exploratory as random | Hard to reproduce and unclear goals | Use charters, timeboxes, notes, and debriefs |
| Creating too many combinations | Slow suite, hard to maintain | Use equivalence, pairwise, and risk-based selection |
| Ignoring incident history | Old defects easily recur | Feed defects/incidents into test ideas and regression |
| Testing only happy path | Misses rejections, timeouts, retries, and error states | Design negative, boundary, and exception paths |
| Writing tests before knowing the oracle | PASS/FAIL lacks grounding | Clarify requirements, contracts, and data sources |
| Running everything at E2E | Slow and hard to pinpoint failures | Push conditions down to unit/component/API where suitable |
| Measuring coverage without scope | Misleading percentages | Record tool, coverage type, excluded code, and build |

## 13. Hands-On Exercise: Designing Tests for Class Registration

A class has capacity 20. Currently 19 learners are CONFIRMED. Learners A and B are both ACTIVE and not registered. The system supports registration via web and API. Rules:

- Only ACTIVE accounts may register.
- The class must be OPEN.
- Capacity must not be exceeded.
- A learner cannot have two CONFIRMED registrations for the same class.
- Retries with the same idempotency key do not create a second record.
- Learners cannot view another person's registrations.

### Questions

1. Name three test ideas from external behavior.
2. Name three test ideas from code structure or processing flow.
3. Name three test ideas from experience or common incidents.
4. Design a test case for two learners competing for the last seat.
5. Identify evidence to collect and suitable oracles.
6. Explain why 100% branch coverage is not enough to prove correctness.

### Guided Solution

**1. External behavior:**

- ACTIVE learner registers when one seat remains.
- SUSPENDED account is rejected.
- CLOSED class does not accept registrations.

**2. Code structure:**

- Execute the inactive account branch.
- Execute the non-OPEN class status branch.
- Execute the capacity-full and registration-creation branches; review transaction/unique constraint.

**3. Experience:**

- Double-click the register button.
- Lose response after server commit, then retry.
- Two tabs or two clients submit concurrently when one seat remains.

**4. Last-seat contention test case:**

- Precondition: class OPEN, 19/20 CONFIRMED; A and B ACTIVE, not registered.
- Action: send two nearly simultaneous requests via separate sessions.
- Expected: only one request confirmed; final CONFIRMED count equals 20; no duplicate registration; other request receives rejection/waitlist per contract.
- Cleanup: delete fixtures or reset the class to initial state.

**5. Evidence and oracle:**

- Oracle: capacity 20 and rule of one valid registration per learner/class.
- Evidence: request IDs, responses, traces, registration ID, record count, and final state from an authoritative test data source.
- Optionally add audit/events if business rules require them.

**6. Branch coverage is insufficient:** branches may have run sequentially while race conditions appear only when two requests arrive concurrently. Coverage also does not prove expected results are right, cross-user access is blocked, or side effects are not duplicated. Concurrency tests, black-box invariants, and retry experience are needed.

## 14. Checklist for Designing Cases from Three Perspectives

### External Behavior

- [ ] Does the test basis have approved requirements, contracts, or rules?
- [ ] Are valid/invalid inputs partitioned?
- [ ] Are boundary values and combined conditions considered?
- [ ] Are state transitions and alternate flows modeled?
- [ ] Are expected results and oracles verifiable?

### Code Structure

- [ ] Have high-risk branches, conditions, and error paths been examined?
- [ ] Are there tests for exceptions, rollback, retry, and cleanup?
- [ ] Are coverage metrics understood properly with scope recorded?
- [ ] Do assertions verify results rather than merely executing code?
- [ ] Have data flows and key authorization enforcement points been reviewed?

### Experience

- [ ] Have historical defects/incidents and user feedback been reviewed?
- [ ] Is error guessing grounded in explainable failure mechanisms?
- [ ] Do exploratory sessions have charters, timeboxes, notes, and debriefs?
- [ ] Do checklists/tours reflect product risks?
- [ ] Are important findings converted into test cases or regressions?

### Combining and Managing Coverage

- [ ] Do the three perspectives complement one another by risk?
- [ ] Are design perspectives kept distinct from test levels or execution methods?
- [ ] Do test cases have ID, condition, data, expected result, oracle, and evidence?
- [ ] Are requirements/risks traced to tests and verdicts?
- [ ] Are test counts or single coverage percentages avoided as sole proof?
- [ ] Are untested risks and scopes explicitly documented?

**Takeaway:** designing from external behavior establishes what the system must do; designing from code structure uncovers branches, conditions, and data paths to test; designing from experience raises questions about real-world failures and easily overlooked scenarios. Combine all three perspectives by risk, turn test ideas into conditions with clear oracles and evidence, and trace outcomes back to requirements and defects. A test suite is valuable when it explains **why each case was chosen, what it proves, and what remains uncovered**.
