# Partitioning by Input, Output, or State

Equivalence partitioning is a test design technique that divides a data domain or system scenarios into groups in which elements within the same group are expected to be processed similarly. The tester selects one or several representatives from each group to test, rather than trying every possible value.

This technique helps reduce the number of test cases while maintaining meaningful coverage. To apply it properly, clearly establish the basis of partitioning: whether you are grouping **inputs**, **outputs**, or **states**. These three perspectives are related, yet answer different questions:

- Input partitioning: which input values are processed according to the same rule?
- Output partitioning: which observable outcomes represent the same category of behavior or decision?
- State partitioning: which states share the same rules for allowing, rejecting, or handling subsequent operations?

An equivalence partition is only valid when elements within the partition are genuinely expected to have equivalent behavior for the test objective under consideration. Do not group values merely because they share the same data type or look alike.

## 1. Principle of Equivalence Partitioning

An input domain can contain a vast number of values. For example, a payment amount can take millions of different values. However, if the business rule only distinguishes orders below 500,000 VND from orders of 500,000 VND and above, values within each region can be grouped into partitions for representative selection.

Suppose the discount code application rule is as follows:

- The cart must have a merchandise value of 500,000 VND or more to qualify.
- The account must be active.
- The discount code must be valid and unused.

For the cart value condition alone, we can identify two partitions:

| Partition | Value domain | Representative example | Result for this condition |
|---|---|---:|---|
| EP-PRICE-01 | Less than 500,000 VND | 300,000 | Ineligible |
| EP-PRICE-02 | 500,000 VND and above | 700,000 | Eligible |

Instead of testing 300,000, 320,000, 450,000, 499,000, 500,000, 600,000, and many other values, the tester can start with one representative from each partition. Boundary value analysis will then add near-boundary values such as 499,999, 500,000, and 500,001 VND.

Equivalence partitioning relies on a controlled assumption: if values in the same partition do not change the processing rule, testing one representative can provide evidence for that partition. This is an assumption for designing the test set, not a guarantee that every value in the partition is defect-free. If there are signs that part of a partition is handled differently, split the partition or add cases.

### 1.1. Valid and Invalid Partitions

For an input data domain, it is usually necessary to identify both:

- **Valid equivalence partition:** values that satisfy the rule and are accepted by the system under the corresponding conditions.
- **Invalid equivalence partition:** values that do not satisfy the rule and must be rejected or handled according to error rules.

For example, a registration count field allows integers from 1 to 5:

| Partition | Value | Valid? | Expected behavior |
|---|---|---|---|
| EP-QTY-01 | Less than 1 | No | Show error, do not create registration |
| EP-QTY-02 | From 1 to 5 | Yes | Accept if other conditions are met |
| EP-QTY-03 | Greater than 5 | No | Show error, do not create registration |
| EP-QTY-04 | Not an integer | No | Reject or prompt for re-entry |
| EP-QTY-05 | Blank / omitted | No | Report required field |

A value can belong to an invalid partition for multiple reasons. For example, the string **abc** is both non-numeric and outside the quantity domain. When designing tests, identify the objective: testing a data type error in isolation or testing the message when multiple errors occur simultaneously. Do not assume the system will prioritize a specific message if the requirement has not specified it.

### 1.2. A Partition Must Have Consistent Processing Rules

Not every value of the same type belongs to the same partition. For example, both strings **student@example.com** and **abc** are string types, yet one may be a valid email while the other fails format validation. Similarly, two integers may lie on opposite sides of a business threshold.

When defining partitions, rely on validation rules, business decisions, data transformations, or observable behaviors. If a group contains values that yield different outcomes, that group is not yet a good equivalence partition.

## 2. Input Partitioning

Input partitioning divides the values received by the system into groups according to processing rules. This is the most common way to apply equivalence partitioning.

Inputs can be:

- Form field values: name, email, quantity, date, discount code.
- API parameters: query parameters, path parameters, request body, headers.
- File uploads: file type, size, format, content.
- Events or messages: event type, identifier, timestamp.
- Multi-field combinations: role, account status, and transaction type.

### 2.1. Example: Partitioning a Score Field

Suppose the system accepts exam scores from 0 to 10, allowing at most one decimal place. Partitions can be divided as follows:

| Partition ID | Input | Example | Expected result |
|---|---|---|---|
| EP-SCORE-01 | Number less than 0 | -0.1 | Reject |
| EP-SCORE-02 | Number from 0 to 10, with at most one decimal place | 7.5 | Accept |
| EP-SCORE-03 | Number greater than 10 | 10.1 | Reject |
| EP-SCORE-04 | Within 0 to 10, but having more than one decimal place | 7.55 | Reject or round per confirmed rule |
| EP-SCORE-05 | Non-numeric value | ten | Reject |
| EP-SCORE-06 | Blank / omitted value | empty | Reject if field is required |

Note that partition EP-SCORE-04 only has a clear expected result when the specification defines how precision is handled. If the system is allowed to round, we must know which rounding rule applies and at what point. If the requirement is unclear, this is a clarification question to resolve before finalizing the test oracle.

### 2.2. Partitioning Across Multiple Input Attributes

An object often has multiple attributes. For course enrollment, inputs may include account status, class status, and remaining seats. Each attribute needs to be partitioned by its own rules:

| Attribute | Example partitions | Behavior to examine |
|---|---|---|
| Account status | Active / Locked / Unverified | Is enrollment allowed? |
| Class status | Open for enrollment / Closed / Ended | Are requests accepted? |
| Remaining seats | Greater than 0 / Equal to 0 / Less than 0 if corrupt data | Is seat confirmed? |
| Tuition fee | Valid / Negative / Exceeds limit | Is payment data accepted? |

Do not automatically multiply all partitions of every attribute into every possible combination. If three attributes have 3, 3, and 3 partitions respectively, the full combination already produces 27 cases. Use business rules and risk to select combinations worth testing. Decision tables or combinatorial techniques can assist when behavior depends on multiple conditions.

### 2.3. Notes on Empty, Missing, and Malformed Data

In UI and APIs, the following cases can differ:

- Field does not appear in the request.
- Field appears with a null value.
- Field has an empty string.
- Field contains only whitespace.
- Field has a value, but wrong type or malformed format.

If the system might handle these cases differently, create separate partitions. For example, an API may interpret an omitted field as "keep current value", while null means "clear value". Merging both into one partition will miss an important difference.

## 3. Output Partitioning

Output partitioning examines the results produced by the system and divides them into groups meaningful for verification. This perspective is useful when the system has multiple response types, outcome tiers, processing statuses, or computed results.

Outputs can be:

- API status codes and response payloads.
- Transaction or enrollment statuses.
- Score bands, grading tiers, or result categories.
- Computed values such as fees, taxes, discounts.
- Notifications, exported files, or created records.
- Outcomes of a multi-step workflow.

When partitioning outputs, rely on the results that the specification requires the system to produce. Do not define output partitions arbitrarily based on tester preference.

### 3.1. Example: Partitioning Grading Outcomes

Suppose the system converts a final score into a grade according to the rules:

- Below 5.0: Fail.
- From 5.0 to below 8.0: Pass.
- 8.0 and above: Good.

The output domain is divided into three partitions:

| Output Partition ID | Result | Example input score | Expected result |
|---|---|---:|---|
| EP-OUT-01 | Fail | 4.0 | Label "Fail" |
| EP-OUT-02 | Pass | 6.5 | Label "Pass" |
| EP-OUT-03 | Good | 9.0 | Label "Good" |

The objective here is to verify that the system maps input values into the right outcome partition. Test cases must check both the computed score and the returned label if both fall within requirement scope. Checking only the score without verifying the label can miss classification defects.

### 3.2. Example: Partitioning API Responses

Suppose a course enrollment API has the following specified response groups:

| Output partition | Response | Business meaning | What to verify |
|---|---|---|---|
| EP-API-OUT-01 | Success | Enrollment created | Response code, enrollment ID, persisted data |
| EP-API-OUT-02 | Data error | Invalid input | Error code, error field, and no enrollment created |
| EP-API-OUT-03 | Ineligible | Account or class does not meet rules | Rejection reason and data unchanged |
| EP-API-OUT-04 | State conflict | Seat was just taken by someone else or status changed | Appropriate response and no duplicate confirmation |
| EP-API-OUT-05 | System error | Dependent component failed | Response handling, error logging, and retry capability per spec |

These groups do not necessarily map to fixed HTTP codes; specific codes must follow the API contract. For example, 400, 409, or 500 should only be used in test cases when specified. Beyond status codes, verify content, data structure, stored state, and side effects.

### 3.3. When Should Output Partitioning Be Used?

Output partitioning is useful when:

- A calculation produces different result ranges.
- A workflow has multiple terminal outcomes: success, rejection, pending, cancellation, or error.
- An API has response groups with distinct structures and effects.
- A report or classifier maps data onto labels.
- The team needs to verify that every significant outcome category is properly handled and displayed.

Note that an output partition does not replace testing the causes that produce it. If two different inputs both lead to the same error message, they may belong to the same output partition for a display objective, yet still require separate test cases if input rules or data effects differ.

## 4. State Partitioning

State partitioning divides the states an object or workflow can occupy into groups based on how the system reacts to the next operation. This technique suits accounts, orders, enrollments, support tickets, transactions, and approval workflows.

For example, a course enrollment has the following states:

- Pending confirmation.
- Confirmed.
- In progress.
- Completed.
- Cancelled.

For the "cancel enrollment" operation, the system may allow cancellation in Pending confirmation or Confirmed states, yet reject cancellation once Completed. States sharing the same behavior for the cancel operation can be grouped into partitions:

| State Partition ID | State | Behavior for cancel operation |
|---|---|---|
| EP-STATE-01 | Pending confirmation, Confirmed | Allow cancellation if other conditions are met |
| EP-STATE-02 | In progress | Allow only if course withdrawal rules permit |
| EP-STATE-03 | Completed | Reject cancellation |
| EP-STATE-04 | Cancelled | Reject duplicate cancellation or return idempotent result per spec |

Putting the In progress state in a separate partition is necessary if course withdrawal rules differ from cancellation rules before starting. If the business specifies that certain states behave identically, they can be grouped into the same partition for the test objective under consideration.

### 4.1. Distinguishing State Partitioning from State Transition Testing

State partitioning answers: "In this current state, how does the system handle the operation?"

State transition testing answers: "From the current state, which event can move the object to the next state?"

The two techniques complement each other. For example:

| Current state | Event | Post-processing state | Result |
|---|---|---|---|
| Pending confirmation | Confirm payment | Confirmed | Allowed |
| Pending confirmation | Cancel enrollment | Cancelled | Allowed |
| Confirmed | Start course | In progress | Allowed |
| In progress | Complete course | Completed | Allowed when conditions met |
| Completed | Cancel enrollment | Completed | Rejected, state unchanged |

State partitioning helps select representatives for behavioral groups. State transition testing checks paths between states and triggering events. For systems with many states or significant side effects, combine both.

### 4.2. Initial States and Invalid States

Some systems may encounter invalid state data due to integration bugs, legacy data, or inconsistent updates. If the specification defines how to handle them, create separate partitions for:

- Valid state that disallows the operation.
- Valid state that allows the operation.
- Unknown or unsupported state.
- Missing or uninitialized state.

Do not invent a requirement that the system must support a specific invalid state. If an invalid state lies outside the data contract, determine whether the system must reject safely, log, or route to a recovery workflow.

## 5. How to Select a Representative from Each Partition

After listing the partitions, the tester needs to select an appropriate representative value. A good representative is typical enough to test the partition's rule and easy to reproduce.

Principles for selecting representatives:

1. Select a value clearly inside the partition, avoiding accidentally picking right on a boundary when the goal is to test typical behavior.
2. Select data that is reproducible and controllable.
3. For invalid partitions, select a value that demonstrates the exact cause of invalidity.
4. If a partition has multiple data forms that could lead to different behaviors, split the partition or pick additional representatives.
5. For output results, select inputs capable of producing an output in the exact partition needing verification.
6. For states, establish the initial state using clear preconditions or a repeatable transition sequence.

For example, when testing the "quantity greater than 5" partition, the value 8 is a typical representative. The value 6 is also valid but does not necessarily yield different information. If there is a risk of data type maximum limit or numeric overflow, that is a separate objective and requires adding an appropriate partition or test case.

### 5.1. One or Multiple Representatives?

One representative is usually sufficient when a partition has simple rules and there is no reason to suspect sub-regions are processed differently. Select multiple representatives when:

- Multiple formats or data representations exist within the same domain.
- Data is processed by multiple different components.
- There is defect history in a sub-region of the partition.
- The partition is broad and carries varying risk factors.
- Compatibility across platforms or data sources needs verification.

Equivalence partitioning helps reduce the number of cases, yet sets no hard limit of one test case per partition. The number of representatives should be based on risk, complexity, and empirical evidence.

## 6. Combining Input, Output, and State Partitioning

Within one feature, all three perspectives often appear together. A course enrollment request may take account and class code as inputs, check the class state, and return an output of enrollment success or rejection.

Condensed example:

| Perspective | Attribute | Illustrative partitions |
|---|---|---|
| Input | Account | Active / Locked / Unverified |
| Input | Class code | Exists / Non-existent / Malformed |
| Input | Seats | Seats available / Full |
| State | Course class | Open / Closed / Ended |
| Output | Enrollment result | Success / Ineligible / Data error / Conflict |

A test case can test a combination of multiple partitions and observe the output partition. For example: active account, existing class code, open class, and seats available -> expected result is successful enrollment creation. If the account is locked, the system rejects under the permission rule.

It is unnecessary to test every combination across all partitions. Identify which conditions are independent, which are dependent, and which combinations change behavior. If one condition can mask another, test them separately. For instance, when a class code is malformed, the system might reject before checking account status; test cases must separate causes to verify each rule.

### 6.1. Example Representative Test Suite

Suppose the simple rules are:

- Account must be active.
- Class must be open and have seats available.
- Class code must exist and be well-formed.

A representative test suite may include:

| Test case | Account | Class code | Class state | Expected result |
|---|---|---|---|---|
| TC-EP-01 | Active | Valid, exists | Open, seats available | Create enrollment |
| TC-EP-02 | Locked | Valid, exists | Open, seats available | Reject due to account |
| TC-EP-03 | Active | Malformed | Open, seats available | Reject data |
| TC-EP-04 | Active | Non-existent | Open, seats available | Reject class code |
| TC-EP-05 | Active | Valid, exists | Closed | Reject enrollment |
| TC-EP-06 | Active | Valid, exists | Open, full | Reject or waitlist per requirement |

TC-EP-06 has two possible outcomes. When writing official test cases, use the confirmed rule to pick a single concrete expected result. The illustrative table shows why the requirement must specify behavior when seats are full.

## 7. Relationship Between Equivalence Partitioning and Boundary Values

Equivalence partitioning and boundary value analysis are often used together:

- Equivalence partitioning identifies domains expected to share identical behavior.
- Boundary value analysis selects values near the boundaries between domains.

With enrollment quantity from 1 to 5, partitions may be less than 1, 1 to 5, and greater than 5. Typical representatives may be 0, 3, and 7. Afterward, test near-boundary points such as 0, 1, 5, and 6 to catch comparison or limit defects.

| Objective | Value | Rationale |
|---|---:|---|
| Representative of below-valid-domain partition | 0 | Test invalid partition |
| Right at lower boundary | 1 | Test minimum valid value |
| Inside valid partition | 3 | Test typical behavior |
| Right at upper boundary | 5 | Test maximum valid value |
| Just outside upper boundary | 6 | Test invalid partition |

Do not assume equivalence partitioning already provides full boundary testing. A representative deep inside a partition will not catch wrong-operator defects at a boundary.

## 8. Process for Performing Equivalence Partitioning

The following process can be applied to each requirement or feature:

1. **Identify test objective:** clearly state the rule or behavior needing verification.
2. **Gather data and state domains:** list relevant inputs, outputs, states, and conditions from confirmed requirements.
3. **Find rules that create differences:** identify thresholds, data types, formats, permissions, states, or processing branches.
4. **Divide into partitions:** separate valid and invalid partitions; split further when elements exhibit different behaviors.
5. **Check coverage:** ensure the relevant domain is classified without gaps or confusing overlaps across partitions.
6. **Select representatives:** pick reproducible values or states from each partition, adding extra representatives when risk requires.
7. **Combine with other techniques:** add boundary values, decision tables, or state transitions where appropriate.
8. **Write test cases and trace:** record partition ID, data, preconditions, execution steps, expected results, and source requirements.
9. **Review when rules change:** update affected partitions, representatives, and test cases.

### 8.1. Partitioning Table Template

Use the following table to record analysis results:

| Field | Content |
|---|---|
| Requirement ID | Source requirement ID |
| Test condition | Condition to verify |
| Attribute / perspective | Input, output, or state |
| Partition ID | Unique code of the partition |
| Domain or condition | Values, states, or outcomes belonging to the partition |
| Partition type | Valid / Invalid / Output / State |
| Expected behavior | How the system must handle it |
| Representative value | Selected data or state |
| Related test cases | Test case IDs |
| Notes / assumptions | Items needing confirmation or risks |

Example row:

| Field | Value |
|---|---|
| Requirement ID | REQ-COURSE-08 |
| Test condition | Check remaining seats |
| Attribute / perspective | Input |
| Partition ID | EP-SEAT-02 |
| Domain or condition | Remaining seats greater than 0 |
| Partition type | Valid |
| Expected behavior | Allow proceeding to check other enrollment conditions |
| Representative value | 3 seats |
| Related test cases | TC-COURSE-11 |
| Notes / assumptions | Need to verify seat reservation under concurrent enrollments |

## 9. Evaluating the Quality of Equivalence Partitions

After partitioning, check the following points:

- **Grounded in requirements:** partition boundaries and behaviors stem from confirmed rules.
- **Covers the domain to test:** in-scope values or states are all accounted for.
- **Consistent behavior within the partition:** elements in the same partition are expected to be processed similarly for the test objective.
- **Clear boundaries:** it is clear which value belongs to which partition, including values right at thresholds.
- **No arbitrary merging of distinct causes:** wrong types, missing data, and threshold violations may need separate partitions.
- **Reproducible representatives:** data and initial states can be recreated during execution.
- **Traceable:** partitions link to test conditions, requirements, and test cases.
- **Risk-reviewed:** high-impact partitions or those with high defect history may need more than one representative.

A common mistake is partitioning from the tester's viewpoint rather than from how the system processes data. For instance, dividing amounts into "small", "medium", and "large" without business thresholds will not yield verifiable partitions. Another error is creating overly broad partitions containing values that lead to different outcomes.

## 10. Common Pitfalls

**Partitioning inputs only:** Testers check the submitted data without verifying the outcome categories returned by the system or the states allowing subsequent operations. Identify the perspective matching the requirement's objective.

**Grouping partitions by data type:** Two values that are both strings or numbers may belong to different partitions due to format, limit, or permission rules. Partition by expected behavior.

**Ignoring invalid partitions:** Testing only valid data leaves input, permission, and abnormal state errors uncovered. Identify rejected partitions and required rejection behaviors.

**Unintentionally picking near-boundary representatives:** If the goal is to test typical partition behavior, choose a value inside the partition. Reserve near-threshold values for boundary value analysis.

**Assuming every combination needs testing:** Multiplying every partition across all attributes can produce a massive number of test cases. Select combinations based on business dependencies, decision branches, and risk.

**Failing to split partitions when differing behavior is found:** If part of a partition is handled differently, the current partition is no longer suitable. Update the partitioning and related test cases.

**Failing to update when requirements change:** Changes to thresholds, states, or output rules can alter entire partitions. Review the partitioning table and traceability when changes occur.

## Conclusion

Equivalence partitioning reduces the number of cases needing verification by grouping inputs, outputs, or states expected to share similar behavior. Testers should rely on business rules to identify valid and invalid partitions, select reproducible representatives, test boundaries with complementary techniques, and link each partition to test cases and source requirements. When partitioned properly, the test suite focuses on real differences in system behavior and produces meaningful coverage.
