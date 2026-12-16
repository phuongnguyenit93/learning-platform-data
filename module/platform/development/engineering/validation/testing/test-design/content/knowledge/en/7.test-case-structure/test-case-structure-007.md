# Separating Abstract Test Cases from Concrete Execution Data

A test case must describe the behavior to verify, yet test logic does not always need to be tightly coupled to a single fixed dataset. If every input value is written as a completely separate test case, the team easily creates heavy duplication and faces high maintenance costs whenever rules change. Conversely, writing only a generic description without specifying exact execution data leaves the test case irreproducible.

A practical design approach is separating **abstract test cases** from **concrete test cases**. An abstract test case describes the rule, conditions, and behavior to verify using variables or data constraints. A concrete test case replaces those variables with deterministic values, preparable preconditions, and comparable expected results for a single execution.

Within `VALIDATION_TESTING_TEST_DESIGN`, separating these two layers helps translate requirements into test cases with clear inputs, expectations, and traceability. It also supports equivalence partitioning, boundary value analysis, decision tables, and risk-based testing: logic remains stable at the rule level, while data varies to cover representative cases.

## 1. Distinguishing Test Condition, Abstract Test Case, and Concrete Test Case

These terms are related yet serve distinct purposes:

- **Test condition:** an aspect or rule to verify, e.g., "reject enrollment when the course is closed."
- **Abstract test case:** a description of how to verify the condition using general data, variables, domains, or constraints, e.g., "given an eligible learner and a closed course, enrollment must be rejected and no seat reserved."
- **Concrete test case:** one instantiation of an abstract test case with deterministic data, e.g., learner `learner-104`, course `course-closed-02`, course status `CLOSED`; expected result is rejection with seat count unchanged.
- **Test data:** data used to set up preconditions, perform actions, and verify outcomes. Data can be written inline in the concrete test case or reference fixtures, records, or prepared datasets.
- **Test execution:** one run of a concrete test case on a specific software version and environment, accompanied by actual results and evidence.

Their relationship can be visualized as follows:

```mermaid
flowchart TD
    A["Requirements and business rules"] --> B["Test condition"]
    B --> C["Abstract test case<br/>Variables, constraints, behavior"]
    C --> D["Datasets and preconditions"]
    D --> E["Concrete test case<br/>Deterministic values, steps, expectations"]
    E --> F["Execution run<br/>Environment, version, outcome"]
    F --> G["Evidence and pass/fail status"]
```

The abstract test case answers "which rule must be verified and what is the scenario structure?" The concrete test case answers "with which data do we run and what is the exact expectation?" Both layers must stay linked so any execution outcome traces back to its source rule.

## 2. What Does an Abstract Test Case Contain?

An abstract test case is neither a vague title nor an empty template. It must describe enough logic to generate multiple concrete instances while keeping the same verification objective.

Typical information includes:

1. **ID and objective:** stable identifier and behavior to verify.
2. **Source links:** related requirements, rules, acceptance criteria, or models.
3. **General preconditions:** required states, permissions, configuration, or data relationships.
4. **Parameters and constraints:** input variables, data types, valid domains, equivalence partitions, or boundary conditions.
5. **Actions:** operations or events to perform.
6. **Rule-level expected results:** required state, response, data, and side-effect rules.
7. **Coverage and risk objective:** rationale for selecting the data partition or scenario.

Abstract example:

```text
ID: ENR-AB-04
Objective: Reject enrollment when the course is closed
Source: RULE-ENR-02
Preconditions:
  - Learner has an active account.
  - Learner satisfies prerequisites.
  - Course is in CLOSED status.
Action: Learner submits a course enrollment request.
Expected result:
  - Request is rejected per business contract.
  - No new enrollment is created.
  - Remaining seat count does not change.
Data variables: learner, course, course_status, prerequisite_status
```

This description omits specific learner IDs, course IDs, or exact error codes intentionally: those values will be supplied by each concrete test case or dataset. Nevertheless, the conditions affecting behavior and the postconditions to check are clearly defined.

## 3. What Does a Concrete Test Case Contain?

A concrete test case is a scenario detailed enough for someone else to set up and rerun. It replaces abstract variables with deterministic values or reproducible data references.

Typical information includes:

- Concrete test case ID and parent abstract test case ID.
- Environment or configuration required if it affects outcomes.
- IDs of records, accounts, courses, or fixtures to prepare.
- Concrete input values, including units, formats, and statuses.
- Sequential execution steps.
- Concrete expected results, including responses and data effects.
- Evidence to collect and execution status.

Concrete example derived from `ENR-AB-04`:

| Field | Value |
|---|---|
| ID | ENR-C-041 |
| Abstract test case | ENR-AB-04 |
| Environment | `test-staging-v2` |
| Learner | `learner-104`, `ACTIVE` account |
| Prerequisite | `COMPLETED` |
| Course | `course-closed-02`, `CLOSED` status |
| Seats before action | 8 |
| Action | Submit enrollment request for `course-closed-02` as `learner-104` |
| Expected result | API rejects with the contract-defined error code; no new enrollment record exists; seat count remains 8 |
| Evidence | API response, enrollment query by learner/course, pre- and post-seat counts |

Exact error codes in real projects must come from the API contract or acceptance criteria. Never invent error codes inside a test case when the source has not defined them.

## 4. Why Separate Logic from Data?

### Reducing Duplication and Keeping Logic Consistent

If 20 datasets all test the rule "reject when course is closed," copying 20 nearly identical test cases raises maintenance overhead. When the rule changes, authors may miss updating several copies.

By separating abstract and concrete layers, the rule is documented once. Multiple concrete datasets reference the same abstract test case. When expectations change, the team updates the core logic and reviews impacted concrete instances.

### Systematically Testing Multiple Data Partitions

An abstract test case can specify which valid partitions, invalid partitions, boundaries, or condition combinations need representation. Concrete test cases supply actual values for each partition.

For example, with valid enrollment quantity from 1 to 30:

| Partition or Boundary | Concrete Value | Expectation |
|---|---:|---|
| Below lower bound | 0 | Reject |
| Lower bound | 1 | Accept |
| Inside domain | 12 | Accept |
| Upper bound | 30 | Accept |
| Above upper bound | 31 | Reject |

The abstract test case can define a boundary-coverage rule; concrete test cases provide `0`, `1`, `12`, `30`, and `31` for execution.

### Supporting Data Changes Without Changing Objectives

When data varies across environments, the team still preserves the test objective. For example, account IDs in staging differ from those in integration, yet the abstract test case still verifies the same rule. Only data bindings or fixtures need updating if the behavioral contract remains unchanged.

### Clarifying Scope and Traceability

Separating the two layers distinguishes whether a rule has been tested from how many concrete datasets have run. One abstract test case may have multiple executions, each using different data or environments. Reports must maintain links across all three: source requirement, abstract test case, and concrete test case.

## 5. Complete Example: Course Enrollment

Suppose the following business rules are confirmed:

- Learner must have an active account.
- Course must be in `OPEN` status.
- Learner must have completed prerequisites.
- Course must have at least one seat remaining.
- When eligible, the system creates a `PENDING_PAYMENT` enrollment and reserves one seat.
- When ineligible, the system rejects and leaves enrollment and seat data unchanged.

### An Abstract Test Case for the Success Path

```text
ID: ENR-AB-01
Objective: Create enrollment when all conditions are valid
Source: RULE-ENR-01
Preconditions:
  learner.status = ACTIVE
  learner.prerequisite = COMPLETED
  course.status = OPEN
  course.available_seats >= 1
Action:
  learner submits enrollment request for course
Expected result:
  - Exactly one enrollment is created for the learner/course pair.
  - enrollment.status = PENDING_PAYMENT.
  - course.available_seats decreases by exactly 1.
Data constraints:
  learner_id and course_id must be existing entities.
  No active enrollment already exists for the learner/course pair.
```

### Two Concrete Test Cases for the Same Logic

| Field | ENR-C-001 | ENR-C-002 |
|---|---|---|
| Abstract test case | ENR-AB-01 | ENR-AB-01 |
| Learner | `learner-101` | `learner-205` |
| Account status | `ACTIVE` | `ACTIVE` |
| Prerequisite | `COMPLETED` | `COMPLETED` |
| Course | `course-open-01` | `course-open-07` |
| Course status | `OPEN` | `OPEN` |
| Seats before | 5 | 1 |
| Expected result | Create `PENDING_PAYMENT`; 4 seats left | Create `PENDING_PAYMENT`; 0 seats left |

Both concrete test cases test the same rule with different data. The second case simultaneously checks enrolling for the last remaining seat. If you want to isolate the "last seat" objective, create a dedicated abstract test case or clearly mark this as an additional coverage goal.

### Abstract Test Case for an Invalid Condition

```text
ID: ENR-AB-02
Objective: Reject enrollment when learner account is inactive
Source: RULE-ENR-03
Preconditions:
  learner.status belongs to an inactive partition.
  All remaining conditions are valid.
Action:
  learner submits enrollment request for course.
Expected result:
  - Request is rejected per contract.
  - No enrollment record is created.
  - Seat count remains unchanged.
```

Requiring all other conditions to be valid isolates the cause of rejection. If every condition is invalid at once, the outcome may still be rejected, yet it fails to prove the system handled the account rule specifically.

## 6. Relating to Equivalence Partitioning and Boundary Value Analysis

Equivalence partitioning identifies data groups handled identically; boundary value analysis identifies points near limits to verify. Abstract test cases record which partitions or boundaries to cover, while concrete test cases pick representative values.

For example, `available_seats` is a non-negative integer:

| Abstract Test Case | Concrete Data Constraint | Expected Result |
|---|---|---|
| ENR-AB-SEAT-01: More than one seat left | `available_seats = 4` | Enrollment succeeds; 3 seats left |
| ENR-AB-SEAT-02: Exactly one seat left | `available_seats = 1` | Enrollment succeeds; 0 seats left |
| ENR-AB-SEAT-03: No seats left | `available_seats = 0` | Reject; seat count remains 0 |
| ENR-AB-SEAT-04: Negative seat count | `available_seats = -1` if data can be loaded or tested at an appropriate layer | Reject or report data error per contract; no enrollment created |

Concrete values must be chosen per realistic input domains and test levels. If the API disallows passing `available_seats` directly because it is internal data, prepare that state via fixtures or baseline data. Never force a value impossible to enter via UI into a UI test case; choose the test layer capable of establishing that state.

## 7. Relating to Decision Tables and State Transitions

### From Decision Tables to Concrete Datasets

When behavior depends on multiple conditions, abstract test cases can correspond one-to-one with rules in a decision table. Each rule specifies which condition is true, false, or don't-care, along with the expected action.

| Condition | R1 | R2 | R3 | R4 |
|---|:---:|:---:|:---:|:---:|
| Active account | Yes | No | Yes | Yes |
| Course open | Yes | – | No | Yes |
| Seats available | Yes | – | – | No |
| **Action** | Create enrollment | Reject | Reject | Reject |

From this table, you can create abstract test cases `ENR-AB-R1` through `ENR-AB-R4`, then bind concrete data to each rule. The `–` symbol means the condition does not affect the rule under consideration; execution data must still carry a valid value if the system requires that field to exist.

Do not treat every binary combination as a mandatory test case if many combinations are impossible or produce no distinct behavior. Record the rationale for collapsing rules and confirm with the business owner for critical rules.

### From State Models to Concrete Execution Sequences

For stateful objects, an abstract test case can describe a transition or sequence of transitions. Concrete test cases must prepare the initial state and actual events.

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Valid enrollment
    PENDING_PAYMENT --> CONFIRMED: Payment succeeds
    PENDING_PAYMENT --> CANCELLED: Failure or expiration
    CONFIRMED --> COMPLETED: Course completed
```

For example, abstract case `ENR-AB-STATE-02` can verify "when an enrollment in `PENDING_PAYMENT` receives a valid payment confirmation, status transitions to `CONFIRMED` without creating a second enrollment." Two concrete cases may use two different enrollment IDs and two different test transactions while applying the exact same state transition logic. Testing duplicate or late events represents a distinct risk objective and should be specified separately.

## 8. Using Data Tables and Data-Driven Testing

Data-driven testing runs the same test logic across multiple datasets. This is a common execution pattern when one abstract test case has many concrete instances.

Example data table:

| Case ID | learner_status | course_status | prerequisite | seats | expected |
|---|---|---|---|---:|---|
| ENR-D-01 | ACTIVE | OPEN | COMPLETED | 5 | ACCEPT |
| ENR-D-02 | SUSPENDED | OPEN | COMPLETED | 5 | REJECT |
| ENR-D-03 | ACTIVE | CLOSED | COMPLETED | 5 | REJECT |
| ENR-D-04 | ACTIVE | OPEN | INCOMPLETE | 5 | REJECT |
| ENR-D-05 | ACTIVE | OPEN | COMPLETED | 0 | REJECT |

Each row is a concrete data case. The `expected` column represents the outcome pre-determined from the rules, not the actual outcome after running. The test harness reads each row, prepares data, executes the action, and compares outcomes.

Python illustration of organizing data-driven tests:

```python
cases = [
    {
        "case_id": "ENR-D-01",
        "learner_status": "ACTIVE",
        "course_status": "OPEN",
        "prerequisite": "COMPLETED",
        "seats": 5,
        "expected": "ACCEPT",
    },
    {
        "case_id": "ENR-D-05",
        "learner_status": "ACTIVE",
        "course_status": "OPEN",
        "prerequisite": "COMPLETED",
        "seats": 0,
        "expected": "REJECT",
    },
]

for case in cases:
    result = run_enrollment_scenario(case)
    assert result.outcome == case["expected"]
```

This is illustrative code, not a runnable program for a specific project. The `run_enrollment_scenario` function represents data setup, invoking the feature, and collecting results. In actual testing, each row must establish independent state and record `case_id` in reports to pinpoint exactly which case passed or failed.

### When to Use Scenario Outlines or Parameterization?

Use Scenario Outlines, parameter tables, or `pytest.parametrize` when:

- Multiple cases verify the same rule.
- Execution steps are nearly identical.
- Only certain input values or expected results change.
- Each dataset can run independently and report separately.

Split into separate test cases when:

- Verification objectives differ.
- Preconditions or action sequences differ significantly.
- Expected results require explanation under different rules.
- One case carries unique risk or evidence requiring independent tracking.

Never cram all data into one giant test if failures obscure which rule broke.

## 9. Managing Execution Data

Separating logic from data promotes reuse, yet execution data still requires careful management to keep tests reproducible.

### Choosing How to Store Data

Depending on scale and tooling, data can be:

- Declared inline inside concrete test cases when datasets are small and rarely change.
- Stored in CSV, JSON, or fixture tables when many variants share the same structure.
- Generated via factories or builders when data has complex relationships and needs consistent state generation.
- Referenced from pre-seeded records when the test environment maintains a stable dataset.
- Created dynamically at runtime when unique IDs or concurrency testing are required; in that case, record generated values for reproduction.

Avoid sharing mutable datasets across multiple test cases if doing so introduces execution-order dependencies. For dynamically generated data, record seeds, IDs, or details sufficient to recreate failed runs.

### Data and Environment Are Two Different Factors

Data defines the business state under test; environment defines where and with which configuration the test runs. For example, `learner-104` is data, whereas `test-staging-v2` is environment. Never merge these into a single confusing variable.

A concrete test case should record settings affecting outcomes, such as time zone, locale, currency, feature flags, or API versions. If settings change unrecorded, two runs with identical data can yield different results.

### Creating Data on Demand and Cleaning Up After Execution

When possible, create test-case-specific data immediately before execution and clean it up afterward. If testing history or long-lived states, use fixtures with clear lifecycle governance. Cleanup must be safe and avoid deleting data belonging to other test cases.

For personal or sensitive data, use only synthetic or authorized data and minimize included fields. Never put passwords, tokens, real identifiers, or environment secrets into widely shared test data files.

## 10. Assigning IDs and Tracing Across Layers

IDs provide stable identification for each entity. Distinguish among:

- **Requirement ID:** identifier of the source requirement or rule.
- **Abstract test case ID:** identifier of reusable test logic.
- **Concrete test case ID:** identifier of a specific dataset and scenario.
- **Execution ID:** identifier of one run on a specific version and environment.

Example:

| Type | Example ID | Meaning |
|---|---|---|
| Requirement | RULE-ENR-01 | Only eligible learners may enroll |
| Abstract test case | ENR-AB-01 | Verify enrollment when all conditions are valid |
| Concrete test case | ENR-C-001 | Run with learner-101 and course-open-01 |
| Execution | RUN-2026-12-10-045 | Run of ENR-C-001 on a specific build |

Do not use execution IDs as test case IDs since every run creates a new result. Neither change the test case ID merely when changing data if the logical objective stays identical; assign separate concrete IDs and retain the link to the abstract test case.

A traceability matrix can represent one-to-many relationships:

| Requirement | Abstract Test Case | Concrete Test Cases | Execution Records |
|---|---|---|---|
| RULE-ENR-01 | ENR-AB-01 | ENR-C-001, ENR-C-002 | RUN-...-045, RUN-...-046 |
| RULE-ENR-03 | ENR-AB-02 | ENR-C-041, ENR-C-042 | RUN-...-051, RUN-...-052 |

Consequently, when a rule changes, the team can identify which abstract test cases to update and all concrete datasets requiring re-evaluation. When a run fails, the team can pinpoint the exact dataset and build involved.

## 11. Controlling the Number of Data Combinations

When a test case has many variables, combinations can grow rapidly. For instance, with 4 conditions having 3 values each, testing all combinations requires `3^4 = 81` datasets. With 8 conditions, the number grows substantially.

Testing all combinations is not always necessary. Select subsets using:

- Equivalence partitioning and boundary value analysis for meaningful representatives.
- Decision tables to cover rules yielding distinct behaviors.
- Pairwise coverage when interactions between pairs of parameters are the main risk and the technique fits.
- Risk-based testing to prioritize high-impact or high-likelihood combinations.
- Full combinatorial testing for small yet critical areas where completeness is mandatory.

Pairwise does not guarantee finding bugs that surface only when three or more conditions combine. Therefore, for critical financial, authorization, or state rules, assess whether higher-order interactions need additional testing.

A good dataset is not necessarily the largest one. It must demonstrate clear rationale for chosen partitions, boundaries, branches, and risks while omitting redundant cases that add no coverage.

## 12. Common Mistakes

- **Confusing abstract test cases with vague titles.** Without preconditions, variables, constraints, and rule-level expectations, concrete instances cannot be derived consistently.
- **Confusing concrete test cases with executions.** A concrete test case describes the scenario and data; pass/fail results belong to an execution run on a specific build and environment.
- **Duplicating logic for every dataset.** Easily introduces unintended drift and raises maintenance cost.
- **Using one dataset for multiple unrelated objectives.** On failure, it is hard to tell which rule broke.
- **Failing to isolate data.** Test cases depend on execution order or leftover state from previous runs.
- **Using uncontrolled production data.** Introduces privacy risks and flaky outcomes.
- **Omitting environment and configuration.** Identical data under different time zones, feature flags, or API versions can behave differently.
- **Generating dynamic data without logging.** Failures become irreproducible because exact generated values are unknown.
- **Packing too many combinations into one test case.** Reports are hard to diagnose and obscure which dataset caused failure.
- **Equating data coverage with requirement coverage.** Having many datasets does not prove every critical rule was verified.

## 13. Design Workflow from Abstract to Concrete

1. **Identify requirements and test conditions.** Break out each rule or behavior to verify and record source links.
2. **Write the abstract test case.** Describe objective, preconditions, variables, data constraints, actions, and rule-level expected results.
3. **Select coverage targets.** Use equivalence partitioning, boundary value analysis, decision tables, state models, or risk assessment to determine needed scenarios.
4. **Create concrete test cases.** Replace variables with deterministic values or fixture references; specify IDs, environment, steps, and concrete expected results.
5. **Check independence.** Ensure data is properly prepared and cleaned up; each case can run repeatably.
6. **Establish traceability.** Link requirement, abstract test case, concrete test case, and execution run.
7. **Review volume and risk.** Eliminate duplicate data adding no coverage; add missing high-risk combinations.
8. **Execute and save evidence.** Record version, environment, actual data used, outcome, and discovered defects.
9. **Update when rules change.** Review abstract test cases, all linked concrete instances, and runs requiring re-execution.

### Abstract Test Case Template

| Field | Content |
|---|---|
| ID | Stable identifier of the test logic |
| Requirement / rule | Link to source requirement |
| Objective | Behavior or risk to verify |
| Preconditions | General state and data relationships |
| Parameters | Variable names, types, domains, and constraints |
| Actions | Operations or events to perform |
| Expected result | Output, state, and side-effect rules |
| Coverage | Partition, boundary, rule, state, or risk |

### Concrete Test Case Template

| Field | Content |
|---|---|
| ID | Unique identifier of the concrete scenario |
| Abstract test case ID | Link to abstract logic |
| Environment / config | API version, time zone, feature flags, or relevant settings |
| Data | Concrete values or reproducible fixtures |
| Preconditions | Actual state prior to execution |
| Steps | Clear sequence of operations |
| Expected result | Concrete values, status codes, states, and side effects |
| Evidence | Logs, responses, records, screenshots, or transaction IDs |

## 14. Quality Self-Review

Before moving test cases into preparation and execution, verify:

- Does the abstract test case clearly describe objective, source, variables, constraints, and expectations?
- Can every concrete test case be traced back to abstract logic and source requirements?
- Do concrete values represent the chosen partitions, boundaries, or rules?
- Can preconditions and data be prepared stably and independently?
- Are expected results specific enough to compare against actual outcomes?
- Are environment, configuration, and units recorded when they affect outcomes?
- Is dynamically generated data logged for reproduction?
- Does each execution run have its own ID and evidence?
- Does the number of test cases reflect the rules and risks needing coverage?

Separating abstract test cases from concrete execution data keeps test logic consistent, guides intentional data selection, and enables reliable reproduction. When links among requirements, logic, data, and runs are preserved, teams can expand coverage while keeping maintenance costs and traceability under control.
