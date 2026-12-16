# Identifying Coverage Items by Design Technique

A coverage item is a specific unit that the testing team wants to cover and can determine whether it has been tested or not. An item can be an equivalence partition, a boundary value, a rule in a decision table, a state transition, a parameter combination, a logical condition, or an execution branch. When items are properly identified, the team can explain why a test case exists, what the test is covering, and what gaps remain in the requirements.

If the team only counts the number of test cases, it will not know whether the tests check enough rules or merely repeat the same behavior. Using a single overall coverage percentage without defining the denominator is equally meaningless. Coverage design begins by identifying items according to the appropriate technique, assigning identifiers, linking items to requirements and test cases, and recording results with evidence.

This lesson presents how to identify coverage items across test design techniques. The focus is on turning requirements, business rules, data domains, decision tables, state models, and logical structures into finite, observable, and traceable items. It also guides choosing granularity, defining denominators, analyzing gaps, prioritizing by risk, and reporting coverage without confusing coverage percentage with overall quality.

## 1. What is a coverage item?

A coverage item is a predefined verification unit used to evaluate the coverage level of a scope. An item must be specific enough for testers to know what condition to create and what result to observe.

For example, the requirement "a discount code applies only to eligible orders" is too broad. Upon analysis, the following items can be identified:

- Discount code exists.
- Discount code does not exist.
- Code has expired.
- Order meets the minimum value.
- Order is below the minimum value.
- User has exhausted allowed uses.
- Code applies only to a specific product group.
- Code does not apply to excluded product groups.

Each item corresponds to a testable condition or behavior class. One test case can cover multiple items; conversely, one item may require multiple test cases if there are multiple variants or execution paths.

### 1.1. Distinguishing requirement, test condition, coverage item, and test case

| Concept | Meaning | Example |
|---|---|---|
| Requirement | What the system must satisfy | An order must reach the minimum value to use the code |
| Test condition | An aspect to verify derived from a requirement | Order value condition |
| Coverage item | A specific unit used to evaluate coverage | Order value is below the threshold |
| Test case | A set of preconditions, data, steps, and expected results | Create a 99,000 VND order when the threshold is 100,000 VND, apply the code, and verify rejection |
| Evidence | Proof that the test was executed and its outcome | Request, response, order state, and execution report |

One requirement typically generates multiple test conditions. One test condition can be broken down into multiple coverage items. A test case exercises one or more items and produces evidence of the outcome.

### 1.2. What characteristics should a good item have?

A coverage item should:

- Originate from a requirement, business rule, model, or selected coverage criterion.
- Have a clear description independent of personal interpretation.
- Have identifiable trigger conditions or data.
- Have an expected behavior or oracle for evaluation.
- Have a stable identifier.
- Be linkable to one or more test cases.
- Have a coverage status recorded with evidence.
- Have clear scope and exclusion criteria if not applicable.

Not every sentence in a requirements document needs to become a separate item. The goal is to represent differences that are meaningful to behavior or risk.

### 1.3. Coverage item is not synonymous with test case

For example, a course enrollment test case with a valid learner can simultaneously cover:

- Valid learner data partition.
- Open course state.
- Rule that the learner is not yet enrolled.
- Successful enrollment branch.
- State transition from not enrolled to enrolled.

Therefore, the number of test cases and the number of covered items do not necessarily match. One long test case can touch many items while still missing items on error branches. Conversely, many test cases may repeatedly test the same item.

## 2. Starting from scope and information sources

Before identifying items, it is necessary to know what scope of coverage is being measured. There is no single list of items that fits every project.

Common sources include:

- Functional and non-functional requirements.
- User stories and acceptance criteria.
- Business rules.
- API specifications and data schemas.
- Data domains and field constraints.
- State machines or workflows.
- Decision tables.
- Interaction models between components.
- Architectural design and integration interfaces.
- Source code when structural coverage is needed.
- Risk registers, production defects, and change history.

### 2.1. Reading requirements to find behavioral differences

Read requirements and highlight:

- Input conditions.
- Preconditions.
- Allow and deny rules.
- Thresholds and limits.
- Roles or permissions.
- Current state.
- Triggering events.
- Outcomes and side effects.
- Ordering or timing.
- Exceptions and error handling.

Each difference that can alter the outcome should be considered as a candidate coverage item.

For example, the statement "a learner can enroll when the course has available seats and is open" contains at least two independent conditions: course state and capacity. If the requirement also includes learner eligibility, the number of conditions increases further.

### 2.2. Clarifying ambiguous requirements before creating items

If a requirement uses words like "fast", "valid", "frequently", "eligible", or "within a reasonable time", seek measurable criteria or concrete rules.

Do not turn assumptions into official items without explicitly documenting them. You can create an item needing clarification, record the question, the responsible owner, and the decision status. Once the rule is confirmed, update the item and link it to that decision.

### 2.3. Defining coverage boundaries

Each report needs to specify:

- Which modules, features, or releases are in scope.
- Which type of coverage is being measured.
- The version of the requirements or model.
- Which items are included in the denominator.
- Non-applicable items and their rationale.
- Areas lacking specifications or not yet testable.

Do not mix requirement coverage, technique coverage, and code coverage into a single percentage.

## 3. General process for identifying coverage items

The following process can be applied to each requirement or rule group:

1. Identify the behavior and scope to test.
2. Separate meaningful conditions, data, states, and outcomes.
3. Select design techniques suited to the rule structure.
4. List items according to each technique.
5. Remove duplicate items or items with no testing value.
6. Record expected behavior and source requirement.
7. Assign a stable ID to each item.
8. Link items to existing test cases or test cases to be created.
9. Define sufficient evidence to mark an item as covered.
10. Review gaps and prioritize by risk.

### 3.1. Choosing techniques by requirement shape

| Requirement characteristic | Suitable technique | Typical items generated |
|---|---|---|
| Inputs divided into groups with similar behavior | Equivalence partitioning | Valid and invalid partitions |
| Has limits, thresholds, or domain transition points | Boundary value analysis | Values just below, at, and just above the boundary |
| Outcome depends on multiple conditions | Decision table testing | Rules or columns in a decision table |
| Behavior depends on current state and events | State transition testing | States, valid and invalid transitions |
| Multiple parameters can be combined | Pairwise or combinatorial testing | Value pairs or combinations |
| Outcome depends on logical expressions | Condition/decision coverage, MC/DC | Atomic conditions and decision outcomes |
| Workflow has main, alternate, and exception flows | Use-case/scenario testing | Flows or decision points in scenarios |
| Has an input, action, and state model | Model-based testing | States, transitions, paths, or invariants |
| Has relationships across multiple executions | Metamorphic testing | Result relationships between related inputs |
| Needs code structure verification | Structural coverage | Statement, branch, condition, or path |

A single requirement may need multiple techniques. For example, an amount field may use equivalence partitioning and boundary values; discount code application rules may need a decision table; the discount code lifecycle may need state transitions.

## 4. Identifying items with equivalence partitioning

Equivalence partitioning divides an input domain into partitions where values within the same partition are expected to behave similarly under the rule being tested. Each partition is a candidate coverage item.

### 4.1. Defining domains and partitioning rules

For each input:

1. Identify the data type and value domain.
2. Identify valid conditions.
3. Identify invalid conditions.
4. Find groups with the same outcome or same handling.
5. Split a partition if a subgroup may take a different processing branch.
6. Choose a representative value for each partition.

For example, an enrollment quantity field allows integers from 1 to 30:

| Item | Equivalence partition | Representative value | Behavior |
|---|---|---:|---|
| EP-QTY-01 | Integer in valid domain | 5 | Accept |
| EP-QTY-02 | Integer less than 1 | 0 | Reject |
| EP-QTY-03 | Integer greater than 30 | 31 | Reject |
| EP-QTY-04 | Negative number | -2 | Reject by domain |
| EP-QTY-05 | Decimal number | 2.5 | Reject if only integer accepted |
| EP-QTY-06 | Non-numeric string | abc | Reject |
| EP-QTY-07 | Null or absent | null / field omitted | Handle per schema |

If the negative number partition already falls under "less than 1" and shares the same rejection rule, they can be merged. However, if the system has a different error message or handling branch for negative numbers, separate the item to test that distinction.

### 4.2. Multi-dimensional partitioning

An entity can have multiple fields. Do not collapse all field combinations into a single partition if the fields are independent.

Course enrollment example:

- Learner status: active, suspended, archived.
- Course status: open, closed.
- Payment: paid, unpaid.
- Seats: available, full.

Each dimension has its own partitions. Decision tables or combinatorial testing can be used afterward to test interactions among them.

### 4.3. Valid and invalid partitions

An invalid partition may include multiple values that are rejected in the same way. For example, an empty string, a whitespace-only string, and a malformed string may all be rejected. However, if validation distinguishes required, format, and length, split them into distinct items.

### 4.4. When should a partition be split?

Split a partition when:

- Values traverse different code branches or business rules.
- Error codes or responses differ.
- Data side effects differ.
- Risk levels differ.
- A boundary lies inside the partition.
- Defect history indicates a special value needs separate tracking.

Do not split partitions just because many values can be imagined. Items should reflect meaningful differences.

## 5. Identifying items with boundary value analysis

Boundary values focus on the edges between equivalence partitions. Defects often occur in comparison operators, rounding, type conversion, or limit calculations.

For a valid range from `min` to `max`, typical representative values are:

- `min - 1`
- `min`
- `min + 1`
- A normal interior value
- `max - 1`
- `max`
- `max + 1`

Each position can be a coverage item if it tests a distinct boundary behavior.

### 5.1. Quantity threshold example

Suppose a class allows a maximum of 30 learners.

| Item | Value | Expected |
|---|---:|---|
| BVA-CAP-01 | 29 | Seats remaining |
| BVA-CAP-02 | 30 | Limit reached, does not exceed capacity |
| BVA-CAP-03 | 31 | Reject or prevent exceeding limit |

If the domain starts at 1, add 0 and 1 to test the lower boundary. There is no need to create multiple tests with the same value if they merely repeat the same item and oracle.

### 5.2. Boundaries are not only integers

Boundary items can be defined for:

- String length.
- File size.
- Number of elements in an array.
- Dates and times.
- Percentages.
- Monetary amounts and decimal scale.
- Retry counts.
- Concurrent connections.
- Page size and offset.
- Quota limits.

For example, for a name field with a maximum length of 100 characters, it is necessary to know whether the system counts Unicode characters, code points, grapheme clusters, or bytes. Boundary items must be based on how the system actually defines the limit.

### 5.3. Time boundaries

For a token expiring at time `E`:

- Immediately before `E`.
- Exactly at `E`.
- Immediately after `E`.

Record clock precision and comparison semantics, for example, token valid when `now < E`. If the system only stores timestamps to second precision, do not establish expectations based on nanoseconds that the platform does not support.

### 5.4. Multi-dimensional boundaries

If multiple inputs have boundaries, testing all boundary value combinations can grow test counts rapidly. You can:

- Test each dimension's boundary while holding other dimensions at normal values.
- Test high-risk boundary combinations.
- Use pairwise or combinatorial testing for interactions.
- Use risk analysis to select specific corner cases.

Do not assume that testing individual `min` and `max` values covers `min-min` or `max-max` interactions when rules depend on both fields.

## 6. Identifying items with decision tables

Decision tables suit situations where outcomes depend on combinations of multiple conditions. Each rule column represents a combination of conditions and corresponding actions.

### 6.1. Separating conditions and actions

Course enrollment rule example:

- Learner must be active.
- Course must be open.
- Learner must not have an active enrollment.
- Course must have available seats.

Actions: accept enrollment or reject with the appropriate reason.

Condition table:

| Condition | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Learner active? | Y | N | Y | Y | Y |
| Course open? | Y | Y | N | Y | Y |
| Not enrolled? | Y | Y | Y | N | Y |
| Seats available? | Y | Y | Y | Y | N |
| **Action** |  |  |  |  |  |
| Accept | Y | N | N | N | N |
| Rejection reason | — | Learner | Course | Duplicate enrollment | Full |

Each column is a candidate coverage item: R1 through R5. If the system has additional actions or conditions, expand the table.

### 6.2. Impossible rules

Some combinations may be invalid according to the model. For example, an archived learner cannot have an active login session if states are strictly synchronized. You can mark that combination as impossible or not applicable, but a rationale must be provided.

Never silently omit a column because it is hard to test. Record its status and rationale so reviewers know the item was analyzed.

### 6.3. Collapsing decision tables

Columns with the same action can be merged if differing conditions do not create behavior requiring separate verification. However, if rejection reasons or audit logs differ, keep the items separate.

For example, an inactive learner and a closed course are both rejected, but the system produces different error codes and messages. They require two separate items.

### 6.4. Coverage items from decision tables

You can measure:

- Rule coverage: number of rules tested / total applicable rules.
- Condition coverage: number of conditions tested with both required values / total considered conditions.
- Action coverage: number of actions triggered / total defined actions.

State clearly which criterion is being used. Covering every rule does not necessarily mean every condition was tested independently.

## 7. Identifying items with state transitions

State transition testing suits systems with states and events that trigger state changes. Items can be states, transitions, events, guards, or transition sequences.

### 7.1. Listing states

Course enrollment lifecycle example:

- Not Enrolled.
- Pending Payment.
- Enrolled.
- Cancelled.
- Completed.

Each state needs a clear definition and existence condition. Avoid creating two different names for the same state or overloading one state with multiple meanings.

### 7.2. Listing state transitions

| Current state | Event | Condition | Next state |
|---|---|---|---|
| Not Enrolled | Submit enrollment | Eligible | Pending Payment |
| Pending Payment | Payment success | Valid transaction | Enrolled |
| Pending Payment | Payment failed | Per policy | Not Enrolled or Payment Failed |
| Enrolled | Cancel | Within cancellation window | Cancelled |
| Enrolled | Finish course | Completion criteria met | Completed |
| Completed | Cancel | Not allowed | State unchanged, return error |

Rows can become transition items. If the same event has multiple guards, each guard branch should be considered separately.

### 7.3. Types of coverage

- State coverage: every state is visited.
- Transition coverage: every transition is executed.
- Transition-pair coverage: every pair of consecutive valid transitions is executed.
- Transition coverage with invalid transitions: also tests disallowed transitions.
- Path coverage: tests selected sequences of transitions.

State coverage does not guarantee transition coverage. A test may visit every state while missing another transition leading into the same state.

### 7.4. Invalid transitions

For example, the `Completed` state must not transition back to `Pending Payment`. This can be an important item because bugs could allow workflows to regress states.

Tests need to verify:

- The request is rejected per contract.
- State remains unchanged.
- No erroneous events or side effects are emitted.
- Audit logging records the attempt if required.
- Retries do not alter outcomes outside policy.

### 7.5. Timed states and asynchronous events

Some states transition via timers or late-arriving events. Define items for:

- In-order events.
- Duplicate events.
- Late-arriving events.
- Timeouts.
- Retries.
- Cancellation while in progress.
- Competing events.
- Terminal states.

## 8. Identifying items with combinatorial parameter testing

A feature may accept many parameters. Exhaustively testing all combinations can grow exponentially.

With 4 parameters of 3 values each, total combinations are $3^4 = 81$. With more parameters, the count grows rapidly.

### 8.1. Pairwise testing

Pairwise testing selects a test set such that every pair of values between any two parameters appears at least once within valid combinations.

Example:

- Browser: Chrome, Firefox.
- Role: Admin, Learner.
- Locale: vi, en.
- Payment: Paid, Unpaid.

Instead of testing all $2 \times 2 \times 2 \times 2 = 16$ combinations, pairwise can produce a smaller set while covering every pair of values. The actual number of tests depends on constraints and the generation algorithm.

Coverage items can be each pair of values, such as `Browser=Chrome` with `Role=Admin`.

### 8.2. When pairwise is insufficient

Pairwise does not guarantee finding defects that appear only when three or more conditions occur together. Use higher-order combinations or test high-risk combinations directly when:

- Rules have dependencies across three or more dimensions.
- Past defects occurred on a specific combination.
- Security or permission interactions exist.
- Parameters are tightly coupled.
- A rare combination carries high impact.

### 8.3. Constraints between parameters

Not all combinations are valid. For example, `payment method = Bank Transfer` may not support a certain `currency`.

Record:

- Valid combinations.
- Combinations excluded by constraints.
- Rationale for non-applicability.
- Combinations requiring validation error checks.

Do not include impossible combinations in the denominator without explanation.

### 8.4. Combinatorial coverage items

You can track:

- Parameter value coverage.
- Pairwise coverage.
- t-wise coverage with $t > 2$.
- Constraint coverage.
- Coverage of selected high-risk combinations.

Reports must state the strength (pairwise, 3-wise, etc.) and the valid combination set counted.

## 9. Identifying items with logical conditions

A decision can be based on a boolean expression. For example:

~~~text
canEnroll = learnerActive AND courseOpen AND hasCapacity AND NOT alreadyEnrolled
~~~

Each atomic condition can affect the outcome. Coverage items can be derived from the conditions and decision outcomes.

### 9.1. Condition coverage

Condition coverage requires every atomic condition to evaluate to both true and false at least once.

With four conditions, data must be designed so each condition is independently tested for both values while other conditions are held appropriately.

### 9.2. Decision coverage

Decision coverage requires the overall decision expression to evaluate to both true and false.

One successful enrollment test makes the decision true; one rejection test makes the decision false. However, those two tests alone do not necessarily cover each atomic condition.

### 9.3. MC/DC

Modified Condition/Decision Coverage (MC/DC) requires demonstrating that each condition can independently change the decision outcome while other conditions are appropriately controlled.

Example with an `AND` expression of A, B, C:

| Test | A | B | C | Decision |
|---|---|---|---|---|
| T1 | T | T | T | T |
| T2 | F | T | T | F |
| T3 | T | F | T | F |
| T4 | T | T | F | F |

Each pair T1-T2, T1-T3, and T1-T4 shows a single condition independently changing the outcome while the remaining conditions stay true.

MC/DC has variants and interpretations depending on the standard. Agree on the applied criteria, especially when short-circuiting, coupled conditions, or complex expressions exist.

### 9.4. Condition combination and short-circuiting

If a language stops evaluating after an `AND` condition is false, subsequent conditions may not execute in that test. Distinguish between:

- Condition assigned a value in test data.
- Condition actually evaluated.
- Condition independently flipping the decision.
- Execution branch in code.

Do not infer MC/DC merely because a data table has sufficient true and false entries.

## 10. Identifying items with use cases and business scenarios

Use cases describe user goals and system interactions. Main, alternate, and exception flows can become coverage items.

Example use case "Course Enrollment":

- Main flow: learner selects course, confirms conditions, enrolls successfully.
- Alternate flow: free course, skips payment.
- Exception flow: course is full.
- Exception flow: learner is ineligible.
- Exception flow: payment timeout.
- Alternate flow: learner already has an enrollment.
- Recovery flow: retry after payment status lookup.

Each flow or branch point can be an item. Distinguish business-goal items from UI step items; not every click needs an independent item.

### 10.1. Scenario coverage

You can track:

- Main flow coverage.
- Alternate flow coverage.
- Exception flow coverage.
- Actor/role coverage.
- Business outcome coverage.
- Recovery path coverage.

One end-to-end test case may cover multiple steps, but it must record which flows ran and which outcomes were verified.

### 10.2. Mid-flow interruptions

Often overlooked scenarios include:

- User cancels mid-workflow.
- Session expires.
- Connection drops after submission.
- User reopens the workflow.
- Request is sent twice.
- A dependent step fails.
- User lacks permission at the final step.

These items are especially important when data is built incrementally across multiple steps.

## 11. Identifying items with model-based testing

Model-based testing uses an abstract model to describe states, actions, events, and outcomes. Coverage items are generated from the model and selected coverage criteria.

Models may include:

- State machines.
- Decision models.
- Workflow graphs.
- Data flow models.
- Protocol models.
- Sequence models.

### 11.1. Types of items in a model

- States.
- Transitions.
- Guard conditions.
- Events.
- Actions.
- State invariants.
- Transition pairs.
- Paths or sequences.
- Error states.
- Recovery transitions.

### 11.2. Coverage depends on model goals

A model can have hundreds of paths. Running all of them is unnecessary if the goal is only transition coverage. Conversely, if requirements guarantee a specific event sequence, covering individual transitions alone may be insufficient.

Specify the model, version, coverage criterion, and path depth limit.

### 11.3. Models must accurately reflect contracts

An inaccurate model can yield high coverage with worthless tests. Every state, guard, and transition must trace back to a requirement or business decision.

If an unspecified behavior arises, flag it as a gap needing confirmation rather than embedding it in the model as a certainty.

## 12. Identifying items with metamorphic testing

In some problems, knowing the exact expected output for each input is difficult. Metamorphic testing verifies relationships between outputs of multiple runs using inputs with a defined relationship.

Examples:

- Sorting a list and sorting it again must preserve the same result order.
- Adding an unrelated element does not alter search results for another key.
- Normalizing data twice yields the same output as once if normalization is idempotent.
- For a filter, narrowing the input set must not increase result counts if the filter rule is monotonic.

Coverage items can be each metamorphic relation, such as "adding an out-of-criteria element does not alter query results."

Verify the preconditions of the relation. Not all operations are monotonic or idempotent; rounding, ordering, randomness, and state can alter the relation.

## 13. Identifying items with fuzzing and property-based testing

Fuzzing and property-based testing generate many inputs to test properties. Coverage items can attach to:

- Properties or invariants.
- Data partitions.
- Mutation categories.
- Parser or validator branches.
- Seed corpora.
- Size and depth bounds.
- Expected error categories.

Do not treat the count of generated inputs as coverage items. Running a million inputs says nothing about which rules were tested without categorization and oracles.

### 13.1. Property coverage

Example properties for tuition calculation:

- Total tuition is non-negative.
- Discount never exceeds pre-discount amount.
- Rounding follows currency policy.
- Invalid codes do not create transactions.
- Same input and configuration produce the same output if the function is deterministic.

Each property is an item or group of items, depending on complexity. Link properties back to source requirements.

### 13.2. Coverage of generated data

You can measure whether generators produced:

- Equivalence partitions.
- Boundary values.
- Special data types.
- Parameter combinations.
- Nested structures.
- Error states.
- Validation branches.

Generator coverage differs from code coverage. A generator may produce all partitions while having a weak oracle; code branches may execute without verifying results.

## 14. Structural coverage and code-based coverage

Structural coverage measures which parts of the program structure are executed by tests. This differs from coverage based on requirements and design techniques.

Common criteria:

| Criterion | Unit measured | Question |
|---|---|---|
| Statement coverage | Statements | Which statements ran? |
| Branch coverage | Decision branches | Was each true/false branch taken? |
| Condition coverage | Atomic conditions | Did each condition evaluate to true and false? |
| MC/DC | Independent condition effect | Can each condition independently flip the decision? |
| Function coverage | Functions or methods | Which functions were called? |
| Path coverage | Execution paths | Which paths ran? |

### 14.1. Deriving items from code

If the goal is branch coverage, each decision branch is an item. Example:

~~~text
if learner.isActive:
    allowEnrollment()
else:
    rejectEnrollment()
~~~

Items can be created:

- BR-ENR-01: active learner branch.
- BR-ENR-02: inactive learner branch.

When code changes, branch IDs may become unstable. Link items to requirements or components and let coverage tools map to lines/branches per build.

### 14.2. Structural coverage does not prove requirement correctness

A branch may execute without assertions verifying the outcome. High statement coverage does not prove business rules were verified.

For example, a test calls a discount calculation function without checking the discounted amount. The code runs, yet the requirement to calculate discounts accurately lacks evidence.

### 14.3. Full path coverage may be infeasible

Path counts grow rapidly due to loops, recursion, and condition combinations. Some paths are infeasible due to constraints.

Define practical criteria: bounded paths, basis paths, or high-risk paths. Document limits instead of reporting "100% path coverage" when tools measure only a narrow scope.

## 15. Choosing coverage item granularity

Items that are too broad make coverage hard to evaluate; items that are too granular bloat lists and hinder maintenance.

### 15.1. Too broad

Example: "Course enrollment works properly."

It is unclear whether learner eligibility, course state, capacity, payment, or retries were tested. This item cannot identify gaps.

### 15.2. Too granular

For example, splitting normal values 5, 6, 7, 8 into separate items even though they belong to the same partition and behavior. The list grows without adding meaningful discrimination.

### 15.3. Rules for choosing granularity

Split an item when there is at least one meaningful difference:

- Different expected behavior.
- Different branch or rule.
- Different risk level.
- Different data side effect.
- Different response or error code.
- Distinct boundary or transition.
- Separate audit or traceability requirement.

Merge items when values are simply interchangeable representatives within the same partition, behavior, and oracle.

### 15.4. Before and after adjustment examples

| Broad or duplicate item | Evaluable item |
|---|---|
| Enrollment succeeds | Active learner, open course, seats available, not yet enrolled |
| Check quantity | Values below min, at min, inside range, at max, and above max |
| Check state | Each valid transition and critical forbidden transitions |
| Check permissions | Each role with allowed and denied actions |
| Test API | Valid request, missing required field, wrong type, and auth error |

## 16. Naming IDs and describing coverage items

IDs should be short, stable, and reflect the technique group or subject. Avoid embedding volatile details such as line numbers or test case ordering.

Examples:

| Prefix | Item group | Example |
|---|---|---|
| EP | Equivalence partition | EP-LEARNER-VALID |
| BVA | Boundary value | BVA-CAPACITY-MAX |
| DT | Decision table | DT-ENROLL-RULE-04 |
| ST | State transition | ST-PAYMENT-REFUND |
| PAIR | Pairwise combination | PAIR-ROLE-BROWSER |
| COND | Logical condition | COND-ENROLL-HAS-CAPACITY |
| UC | Use case flow | UC-ENROLL-ALTERNATE-02 |
| MBT | Model-based item | MBT-ORDER-TRANSITION-07 |
| META | Metamorphic relation | META-FILTER-MONOTONIC |
| SC | Structural coverage | SC-VALIDATOR-BRANCH-02 |

### 16.1. Item fields

An item register may include:

| Field | Content |
|---|---|
| Item ID | Stable identifier |
| Item name | Short, distinguishing name |
| Technique | EP, BVA, DT, ST, pairwise, etc. |
| Source ID | Requirement, rule, model, or code reference |
| Description | Condition or behavior covered |
| Input/condition | Triggering data or condition |
| Expected behavior | Outcome or invariant |
| Risk | Risk level |
| Applicability | Applicable, N/A, or pending clarification |
| Test case IDs | Linked test cases |
| Evidence | Run ID, report, trace, or artifact |
| Status | Planned, covered, failed, blocked, waived |
| Version | Requirement or model version |

Not every project needs all fields. Select the minimum sufficient to maintain traceability and explain results.

### 16.2. Stable IDs across changes

When a requirement's wording changes while behavior remains identical, you can keep the item ID and update the version or description. If semantics change significantly, create a new item or record a `supersedes` relationship.

Do not reuse an old ID for a different behavior, as it breaks test history and reporting.

## 17. Linking coverage items to test cases

The relationship between items and test cases is typically many-to-many:

- One test case can cover multiple items.
- One item can be tested by multiple test cases.
- One item may require positive, negative, and boundary tests.
- One test case may be invalidated if data or environment fails preconditions.

### 17.1. Coverage matrix

Example:

| Coverage item | TC-01 | TC-02 | TC-03 | TC-04 |
|---|---|---|---|---|
| EP-LEARNER-ACTIVE | X |  |  | X |
| BVA-CAPACITY-MAX |  | X |  |  |
| DT-ENROLL-RULE-01 | X |  |  |  |
| DT-ENROLL-RULE-04 |  | X |  |  |
| ST-ENROLL-PENDING |  |  | X |  |
| ST-ENROLL-CANCELLED |  |  | X |  |

The matrix reveals items without tests, test cases unlinked to items, or items verified in multiple places.

### 17.2. Links must be justified

Do not mark `X` simply because a test case name shares keywords with an item. Verify that:

- Preconditions establish the item.
- The test actually exercises the corresponding behavior.
- Assertions check the expected behavior.
- Evidence is traceable.
- The test ran on the appropriate version.

If a test merely traverses code without verifying the outcome, the item may be marked `executed` but not `covered` under verification criteria.

### 17.3. Distinguishing planned, executed, and covered

Statuses should be clearly separated:

- Planned: item identified and test planned.
- Implemented: test case created.
- Executed: test ran.
- Covered: test ran with evidence meeting coverage criteria.
- Failed: test ran and detected a violation.
- Blocked: cannot run due to dependency or environment.
- Not applicable: item does not apply with rationale.
- Waived: risk acceptance decision and approver recorded.

A `Fail` test still proves an item was executed and revealed a defect. Reports should distinguish execution coverage from passing coverage.

## 18. Calculating coverage and defining denominators

A coverage percentage is meaningful only when the numerator, denominator, and exclusion rules are defined.

General formula:

\[
Coverage = \frac{\text{Number of covered items}}{\text{Total applicable items}} \times 100\%
\]

Specify whether "covered" means the test ran, assertions passed, or simply that a test case is linked.

### 18.1. Coverage calculation example

A list has 40 items:

- 30 items have tests that ran and passed.
- 4 items have tests that ran and failed.
- 3 items are Blocked.
- 2 items lack tests.
- 1 item is confirmed Not Applicable.

If measuring execution coverage, 34/39 applicable items were executed. If measuring passing coverage, only 30/39 items passed. State the definition clearly in the report.

Not Applicable items are excluded from the denominator when valid exclusion decisions are recorded. Blocked items remain in the denominator because they lack coverage evidence.

### 18.2. Do not drop difficult items from the denominator

Do not exclude an item simply because:

- Environment is unavailable.
- Automation is difficult.
- Tests take long to run.
- Dependencies are unready.
- Tests are failing.
- No owner is assigned.

Such cases should be recorded as blocked, deferred, or risk-accepted under authorized decisions, never converted to N/A.

### 18.3. Reporting multiple coverage types separately

Example:

| Coverage type | Percentage | Denominator |
|---|---:|---|
| Requirement coverage | 92% | Applicable requirements |
| Equivalence class coverage | 88% | Identified equivalence partitions |
| Boundary coverage | 75% | Boundary items |
| Decision rule coverage | 100% | Valid rules |
| State transition coverage | 90% | Applicable transitions |
| Branch coverage | 84% | Branches in build |

Do not sum or average these percentages unless an aggregation method is defined. They measure different things.

## 19. Coverage by risk

Not all items carry equal importance. Risk coverage shows how well high-risk items have been tested.

### 19.1. Assigning risk to items

You can evaluate:

- Severity: degree of consequence if a defect occurs.
- Likelihood: probability of the defect occurring.
- Exposure: number of users, transactions, or data affected.
- Detectability: ability to detect before impact spreads.
- Recovery cost: cost and time to recover.

Define a rating scale or risk matrix for the project. Do not invent false-precision scores without basis.

### 19.2. Prioritizing coverage items

Example:

| Item | Risk | Priority |
|---|---|---|
| Block enrollment exceeding capacity | High | Test across schedules and boundaries |
| Prevent archived learners from enrolling | High | Test positive/negative and permissions |
| Display course description | Lower | Check content and fallback |
| Delayed email notification | Per notification SLA | Test retry and backlog |

### 19.3. Risk-weighted coverage

A weighted ratio can be calculated if the organization agrees on weight assignments:

\[
Risk\ Coverage = \frac{\sum \text{weight of covered items}}{\sum \text{weight of applicable items}} \times 100\%
\]

Publish weight assignment rules, how `Fail` and `Blocked` are handled, and N/A exclusions. Risk-weighted coverage complements simple item ratios; it does not replace them and must not hide important untested items.

## 20. Coverage gap analysis

A coverage gap is an applicable item lacking evidence meeting coverage criteria. Gap analysis helps the team decide whether to create new tests, fix tests, clarify requirements, or address environment limits.

### 20.1. Types of gaps

- Requirement lacks test conditions.
- Test condition is not broken down into items.
- Item lacks a test case.
- Test case exists but has not run.
- Test is blocked.
- Test ran but assertions do not verify the item.
- Test failed.
- Item has tests without traceability.
- Item has tests using wrong data or version.
- Model or requirement changed without test updates.

### 20.2. Investigation approach

For each gap:

1. Verify whether the item still applies.
2. Check the source requirement and version.
3. Inspect linked test cases.
4. Verify preconditions and data.
5. Inspect environment or dependencies.
6. Determine whether a new test or test adjustment is needed.
7. Assess risk if coverage cannot yet be achieved.
8. Assign an owner and due date.
9. Update status once evidence is obtained.

### 20.3. Gap register example

| Gap ID | Coverage item | Cause | Action |
|---|---|---|---|
| GAP-01 | BVA-CAPACITY-MAX | Missing data right at threshold | Create boundary fixture |
| GAP-02 | DT-ENROLL-RULE-04 | Test checks response only, not absence of enrollment creation | Add database assertion |
| GAP-03 | ST-PAYMENT-REFUND | Sandbox lacks required refund state | Virtualize error and add contract test |
| GAP-04 | BR-AUTH-ADMIN | New branch lacks tests | Create admin and learner permission tests |

## 21. Coverage during requirement changes

Coverage is not a static list. When requirements or designs change, items may be added, modified, merged, or retired.

### 21.1. Classifying changes

- New requirement: identify new items.
- New condition: update decision tables or logic items.
- Changed threshold: update boundary items and expected values.
- New state: add states and transitions.
- New API field: examine equivalence classes, contracts, and combinations.
- Removed rule: mark items superseded or retired.
- Code refactor: update structural mappings if code coverage criteria change.

### 21.2. Impact analysis

For each change, identify:

- Affected requirements or rules.
- Related coverage items.
- Test cases to modify or add.
- Regression tests to execute.
- Whether prior evidence remains valid.
- Whether the coverage denominator changed.

Do not maintain 100% coverage by deleting old items without preserving history. Record retirement rationale and effective versions.

### 21.3. Versioning

Maintain versions or revisions for:

- Requirements.
- Decision tables.
- State models.
- Coverage item registers.
- Test cases.
- Builds or releases.
- Execution results.

This enables the team to state which rule set a release's coverage was measured against.

## 22. Coverage for data, APIs, and business domains

Some scopes require specialized items.

### 22.1. Data

Items can be identified for:

- Data types.
- Required, optional, nullable, and defaults.
- Length and value ranges.
- Uniqueness and referential integrity.
- Encoding and Unicode.
- Null, empty, and absent values.
- Historical values.
- Duplicate or malformed data.
- Relationships across records.

### 22.2. API contracts

Items can be identified for:

- HTTP methods and endpoints.
- Request schemas.
- Response schemas.
- Status codes.
- Authentication and authorization.
- Error formats.
- Pagination.
- Idempotency.
- Rate limits.
- Version compatibility.
- Unknown fields and null semantics.

One API test may cover multiple items, but it must check the proper response and side effects. Verifying status code 200 alone is insufficient.

### 22.3. Business rules

Items can be identified for:

- Allow conditions.
- Deny conditions.
- Precedence among multiple rules.
- Exceptions.
- Calculations and rounding.
- Limits and quotas.
- Event ordering.
- Final states.
- Side effects.
- Permissions and data scoping.

## 23. Avoiding duplication and optimizing the test suite

An item may be covered by multiple tests for different reasons. However, duplicate tests that add no extra value increase maintenance costs.

### 23.1. When to keep multiple tests for one item?

Keep multiple tests if they provide distinct evidence, for example:

- Unit test checking transformation logic.
- Integration test checking database constraints.
- API test checking error contracts.
- End-to-end test checking user workflow.
- Resilience test checking retry after timeout.

They relate to the same item while verifying different layers.

### 23.2. When can tests be merged?

Consider merging when:

- Input class and oracle are identical.
- There is no difference in risk.
- The test checks no additional layer or side effect.
- Merging does not overly complicate setup.
- Results remain easy to diagnose.

Do not pack too many items into one long test where failures obscure the root cause.

### 23.3. Selecting a minimal test suite

A coverage matrix can be viewed as a test selection problem: choosing an appropriate set of tests to cover all target items at reasonable cost.

However, do not optimize test count alone. Consider:

- Execution time.
- Isolation level.
- Diagnosability.
- Risk of test flakiness.
- Test level.
- Environment cost.
- Parallelizability.

One test case covering many items may seem efficient, yet if a setup error blocks that single test, the suite loses a large amount of evidence simultaneously.

## 24. Coverage reporting and interpretation

Coverage reports should inform readers of scope, denominators, statuses, and residual risks.

### 24.1. Minimum report content

- Release or build.
- Version of requirements and item register.
- Coverage type.
- Total applicable items.
- Items with tests.
- Items executed.
- Items passed.
- Items failed.
- Items blocked.
- N/A items and rationale.
- High-risk gaps.
- Measurement limitations.
- Owners and risk acceptance decisions.

### 24.2. Report example

| Status | Item count |
|---|---:|
| Total identified items | 50 |
| Applicable | 48 |
| Covered and Passed | 38 |
| Executed but Failed | 4 |
| Blocked | 3 |
| No test yet | 3 |
| Not Applicable | 2 |

From this table, you can calculate:

- Passing coverage: 38/48.
- Execution coverage: 42/48 if both the 4 Failed items and 38 Passed items were executed.
- Test implementation coverage may differ if counting items with test cases written but not yet run.

Reports must state the formulas and never refer to all these metrics by the same name.

### 24.3. Do not use coverage as the sole goal

High percentages can be achieved by defining overly small items, ignoring risks, or marking N/A arbitrarily. Coverage is an indicator of testing scope, not proof that the system is defect-free.

Combine coverage with:

- Severity of open defects.
- Risk coverage.
- Assertion quality.
- Test data and environment fidelity.
- Regression outcomes.
- Production defects and user feedback.
- Untested limitations.

## 25. End-to-end practical example: identifying coverage items for course enrollment

Suppose the requirement is:

> An active learner may enroll in an open course if not previously enrolled and if seats remain. If the course is paid, the learner's enrollment is confirmed only after successful payment. A learner may not hold two active enrollments for the same course.

### 25.1. Separating conditions

- Learner active?
- Course open?
- Already enrolled?
- Has capacity?
- Course paid?
- Payment successful?
- Existing active enrollment?

These conditions are grouped by rules and models. Not all are independent; for example, payment success applies only to paid courses.

### 25.2. Equivalence partitioning items

| Item ID | Attribute | Partition |
|---|---|---|
| EP-LEARNER-01 | Learner status | Active |
| EP-LEARNER-02 | Learner status | Inactive or suspended |
| EP-COURSE-01 | Course status | Open |
| EP-COURSE-02 | Course status | Closed |
| EP-ENROLL-01 | Current enrollment | None |
| EP-ENROLL-02 | Current enrollment | Active enrollment exists |
| EP-PAY-01 | Payment | Paid |
| EP-PAY-02 | Payment | Failed or pending |

### 25.3. Boundary value items

Suppose a course has a capacity of 30:

| Item ID | Condition | Value |
|---|---|---:|
| BVA-CAP-01 | One seat remaining | 1 |
| BVA-CAP-02 | Capacity just reached | 30 enrollments |
| BVA-CAP-03 | Exceeding capacity | 31 enrollments if data can be seeded to test guard |
| BVA-CAP-04 | No seats remaining | 0 seats remaining |

If capacity is an invariant enforced at the database level, item BVA-CAP-03 can be tested via concurrent requests or invalid seeded data depending on the test level.

### 25.4. Decision table items

| Rule | Learner active | Course open | Not enrolled | Seats available | Outcome |
|---|---|---|---|---|---|
| DT-ENR-01 | Y | Y | Y | Y | Allow enrollment step |
| DT-ENR-02 | N | Y | Y | Y | Reject |
| DT-ENR-03 | Y | N | Y | Y | Reject |
| DT-ENR-04 | Y | Y | N | Y | Reject duplicate |
| DT-ENR-05 | Y | Y | Y | N | Reject full |

After this step, payment rules apply if the course is paid.

### 25.5. State transition items

| Item ID | Current state | Event | Next state |
|---|---|---|---|
| ST-ENR-01 | Not Enrolled | Valid submit | Pending Payment or Enrolled |
| ST-ENR-02 | Pending Payment | Payment success | Enrolled |
| ST-ENR-03 | Pending Payment | Payment failed | Payment Failed or Not Enrolled per model |
| ST-ENR-04 | Enrolled | Valid cancel | Cancelled |
| ST-ENR-05 | Completed | Submit cancel | Rejected |

Confirm intermediate names and states against the actual model. Example tables do not replace business decisions.

### 25.6. Matrix linking items and test cases

| Test case | EP | BVA | DT | ST |
|---|---|---|---|---|
| TC-ENR-01: valid learner, course has seats | EP-LEARNER-01, EP-COURSE-01, EP-ENROLL-01 | BVA-CAP-01 | DT-ENR-01 | ST-ENR-01 |
| TC-ENR-02: suspended learner | EP-LEARNER-02 |  | DT-ENR-02 |  |
| TC-ENR-03: closed course | EP-COURSE-02 |  | DT-ENR-03 |  |
| TC-ENR-04: already enrolled | EP-ENROLL-02 |  | DT-ENR-04 |  |
| TC-ENR-05: course full |  | BVA-CAP-04 | DT-ENR-05 |  |
| TC-ENR-06: payment succeeds | EP-PAY-01 |  |  | ST-ENR-02 |
| TC-ENR-07: payment fails | EP-PAY-02 |  |  | ST-ENR-03 |
| TC-ENR-08: cancel after enrollment |  |  |  | ST-ENR-04 |

A single test case can cover multiple items. When the test runs, verify each assertion and store corresponding evidence. If TC-ENR-01 only checks HTTP 201 without verifying the enrollment record was created properly, do not mark all related items as covered.

### 25.7. Identifying gaps

After building the matrix, you might spot:

- Missing test for forbidden transition from `Completed` to `Cancelled`.
- Missing test for payment timeout with unknown status.
- Missing test for two concurrent requests competing for the last seat.
- Missing check for duplicate requests or idempotency.
- Missing assertion verifying no enrollment is created when payment fails.

These are gaps that can be prioritized by risk, rather than merely adding tests to inflate counts.

## 26. Common mistakes when identifying coverage items

**Counting test cases instead of items:** Test count does not show which rules are covered. Create an item register and coverage matrix.

**Defining items too broadly:** Items like "enrollment works" cannot be evaluated. Split conditions, outcomes, and states.

**Splitting items too finely:** Making every normal value its own item makes lists unmaintainable. Use equivalence partitioning to group values sharing behavior.

**Using only one technique:** A requirement can involve data domains, boundaries, rules, and states. Combine appropriate techniques.

**Confusing condition coverage with decision coverage:** Covering true/false of a decision does not guarantee each condition was checked independently.

**Confusing state coverage with transition coverage:** Visiting every state does not ensure every transition was tested.

**Using pairwise for all interactions:** Defects can emerge only in combinations of three or more factors. Add t-wise or risk-based combinations.

**Failing to document impossible combinations:** Skipping items without rationale reduces report transparency. Record constraints and justification.

**Marking covered merely because a test exists:** Tests must run and have assertions and evidence meeting criteria.

**Dropping Blocked items from the denominator:** Lacking an environment does not make an item disappear. Keep the `Blocked` status.

**Marking N/A arbitrarily:** Exclude items only with confirmed scope rationale or constraints.

**Using structural coverage instead of requirement coverage:** Executed code does not prove business rules are correct.

**Not updating after changes:** Requirements changing while items and tests stay static creates phantom coverage. Run impact analysis.

**Reporting only one aggregate percentage:** Different coverage types have different denominators. Report separately by criterion.

**Over-optimizing test counts:** One giant test can be hard to diagnose and easily blocked as a whole. Balance test count, maintainability, and evidence value.

## 27. Process for maintaining coverage items

Once items are identified, maintain them across development cycles and releases.

1. Manage items in a register or test management tool.
2. Store requirement and model versions.
3. Link test cases to items.
4. Record outcomes for each run.
5. Automatically update execution evidence where tooling supports it.
6. Review `Fail` and `Blocked` items.
7. Analyze gaps by risk.
8. Evaluate requirement and code changes.
9. Retire non-applicable items with rationale.
10. Save coverage snapshots per release.

### 27.1. Who is responsible?

Depending on the organization, responsibilities may be divided as follows:

- Business analyst or product owner clarifies requirements and rules.
- Test designer identifies items and design techniques.
- Developer supports structural coverage and code-level tests.
- QA engineer creates test cases, executes them, and records evidence.
- Test lead manages scope, denominators, and gaps.
- Risk owner or authorized stakeholder decides on accepting residual risk.

An item needs an owner or responsible team so gaps are not forgotten.

### 27.2. Management tools

Coverage items can be managed using:

- Spreadsheets with IDs and links.
- Test management systems.
- Issue trackers.
- Requirement management tools.
- CI coverage reports.
- Repositories storing models and test metadata.

Tools do not replace item definition rules. Before automating reports, agree on IDs, statuses, denominators, and covered criteria.

## 28. Checklist for identifying coverage items

- Are coverage scope and requirement version clear?
- Are sources for deriving items identified?
- Have test conditions been split by behavioral differences?
- Does each input domain have appropriate valid and invalid equivalence partitions?
- Do boundaries include just-below, at, and just-above values where needed?
- Does the decision table include all important rules and actions?
- Are impossible combinations documented with rationale?
- Does the state model include states, events, guards, and transitions?
- Have invalid transitions been considered by risk?
- Do pairwise or t-wise sets have clear constraints?
- Are condition, decision, and MC/DC distinguished for logical conditions?
- Have main, alternate, and exception flows been identified?
- Do model-based items trace back to requirements?
- Is structural coverage reported separately from requirement coverage?
- Do items have appropriate granularity and stable IDs?
- Does each item have an expected behavior or oracle?
- Do linked test cases have appropriate preconditions and assertions?
- Is there execution evidence for items marked covered?
- Does the denominator exclude justified N/A items while keeping Blocked items?
- Are different coverage types reported separately by criterion?
- Are gaps prioritized by risk and assigned owners?
- Do requirement changes trigger impact analysis?
- Are coverage snapshots tied to releases and versions?

## Conclusion

Identifying coverage items is the step of translating requirements and rules into countable, traceable, and evaluable verification units. Designers choose techniques matching the problem shape: partitioning for data domains, boundary values for thresholds, decision tables for condition combinations, state transitions for workflows, combinatorial testing for parameters, and logical or structural coverage for corresponding criteria. Each item needs an ID, source, expected behavior, test case link, and evidence. When denominators, statuses, and exclusion rules are clearly defined, coverage reports reveal what has been tested, what remains missing, and which risks require action rather than presenting a single hard-to-interpret percentage.
