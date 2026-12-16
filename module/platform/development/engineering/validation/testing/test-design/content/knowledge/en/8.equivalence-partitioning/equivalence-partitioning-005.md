# Checking for Empty, Overlapping, or Omitted Partitions

Equivalence partitioning reduces the amount of data needing testing by grouping inputs expected to be handled similarly. However, a list of partitions is only useful when the partitions are properly defined. If a partition contains no actual values, two partitions both contain an input yet lead to different expectations, or part of the input domain belongs to no partition, the design can produce unexecutable test cases, ambiguous results, or missed defects.

When reviewing an equivalence partitioning, check three core properties: **each partition can contain at least one value in the domain under consideration, partitions do not overlap in contradictory ways, and the union of the partitions covers the entire input domain needing testing**. Next, verify that values within the same partition are genuinely processed equivalently according to business rules.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, checking for empty, overlapping, and omitted partitions helps select meaningful representative data, clearly distinguish valid and invalid cases, and preserve traceability from requirements to test cases and expected results.

## 1. What Is a True Equivalence Partitioning?

Given an input domain \(D\), equivalence partitioning divides that domain into subsets. Each subset is an equivalence partition (*equivalence partition*). Values within the same partition are expected to exhibit identical behavior for the test objective under consideration.

A complete partitioning has three properties:

1. **Non-empty:** each partition contains at least one value belonging to domain \(D\).
2. **Pairwise disjoint:** any value in \(D\) belongs to exactly one partition.
3. **Complete coverage:** the union of all partitions equals the entire domain \(D\).

Written in set notation:

\[
E_i \ne \varnothing, \qquad E_i \cap E_j = \varnothing \; (i \ne j),
\qquad \bigcup_i E_i = D
\]

These three conditions describe the mathematical structure of a partitioning. In testing, a practical condition is also needed: values in the same partition must truly be handled equivalently with respect to the behavior being verified. If two values in the same partition result in one being accepted and the other rejected, the partition is too broad and must be subdivided.

Equivalence partitioning can be applied to:

- An input field, such as age, quantity, email, or postal code.
- A group of related fields, such as start date and end date.
- The state of an entity, such as active, locked, or closed account.
- A combination of business conditions, if those combinations yield different handling.

Domain \(D\) must be defined beforehand. It can be all values accepted by the API, all values the UI permits entering, or the data domain after normalization. Without specifying which domain is being partitioned, evaluating empty and omitted partitions will easily cause confusion.

## 2. Defining the Input Domain Before Partitioning

A common mistake is starting with a few "valid" and "invalid" groups without defining the domain to cover. When doing so, data types, special values, or input states are easily forgotten.

Before partitioning, identify:

- **Input source:** user entry via UI, API, file import, queue message, or internally generated data?
- **Raw data type:** string, number, datetime, boolean, array, object, or possibly `null`?
- **Normalization step:** is there whitespace trimming, case conversion, format parsing, time zone conversion, or Unicode normalization?
- **Business domain:** what are the minimum/maximum values, allowed lists, states, or relationships that must be satisfied?
- **Cross-field conditions:** do values depend on one another, such as end date having to be after start date?
- **Observable outcomes:** what acceptance, rejection, error message, stored state, or side effects are expected?

For example, an `age` field may be described as "an integer from 18 to 65". Clarify whether the system accepts JSON numbers, numeric strings, or both; whether `18.0` is accepted; and how `null`, empty strings, and whitespace are handled. These decisions alter the input domain and how partitions are divided.

Distinguish between the **raw input domain** and the **post-normalization domain**. If the system trims strings before checking, `"  A123  "` and `"A123"` may both become the same normalized value. If normalization is unspecified or inconsistent across components, that is a risk requiring a separate test case.

## 3. Detecting Empty Partitions

### What Is an Empty Partition?

A candidate partition is empty if no value in domain \(D\) satisfies the condition describing that partition. For example, if a confirmed rule states quantity must be an integer from 1 to 30, the partition "integer from 31 to 30" is empty because no integer satisfies that condition.

An empty partition has no representative data to execute. Do not fabricate a dummy test case for that partition or pick a value outside its definition just to make it look tested. Determine why the partition was proposed yet has no elements.

### Distinguishing Empty Partitions from Partitions Lacking Sample Data

These two situations are different:

- **Empty partition by definition:** the partition's condition cannot be satisfied within the input domain. No valid representative can be chosen.
- **Partition that can exist yet lacks samples:** the domain permits that value, but the team lacks test data or does not yet know how to set up the state. Continue finding data, fixtures, or setup steps.

For example, the partition "verified account that is currently locked" can exist even if the current dataset lacks such an account. This is not an empty partition. The team needs to create a suitable fixture or locate a test data source.

### Why Does a Candidate Partition Become Empty?

- Contradictory conditions, such as `age > 65` and simultaneously `age < 18`.
- The valid domain is restricted by another rule, leaving no values in the described interval.
- Two fields have a constraint, such as end date cannot precede start date, yet a partition describes end before start while analyzing a domain containing only valid pairs.
- The partition is derived from an unreachable business branch due to prerequisite conditions.
- The rule or assumption used to partition does not match the actual data type.

### Example of Checking Empty Partitions

Suppose the `quantity` field accepts integers from 1 to 30. An initial partitioning might be:

| Candidate partition | Condition | Has value in domain? | Comment |
|---|---|---|---|
| Q1 | Integer less than 1 | Yes, e.g., 0 if raw domain allows negative integers and 0 | Invalid low partition |
| Q2 | Integer from 1 to 30 | Yes, e.g., 12 | Valid partition |
| Q3 | Integer greater than 30 | Yes, e.g., 31 | Invalid high partition |
| Q4 | Integer greater than 30 and less than 1 | No | Empty partition due to contradictory conditions |

Q4 is not an input category needing testing. Remove this partition from the execution partitioning and document the reason if it appears in design docs or automated generation. If an empty partition came from a business requirement, ask whether the condition was written incorrectly.

### How to Handle Empty Partitions

1. Write the partition condition as a clear expression.
2. Intersect that condition with the actual input domain.
3. Check whether any value satisfies all conditions.
4. If none, identify the cause: contradiction, another constraint, wrong domain, or false assumption.
5. Document the infeasible partition and reason; retain it only if needed to clarify design decisions or prove a branch is unreachable.
6. If the partition is supposed to exist according to requirements, escalate the contradiction to the business owner for confirmation.

For simple arithmetic rules, you can check using inequalities or try finding a value satisfying the conditions. With many fields and constraints, constraint solvers or data generation tools can help. Tools assist in finding evidence; the designer still must confirm the domain and conditions are modeled accurately.

## 4. Detecting Overlapping Partitions

### What Is Overlap?

Two partitions overlap when there exists at least one value belonging to both partitions:

\[
E_i \cap E_j \ne \varnothing
\]

Within a partitioning of the same domain and same objective, partitions should be pairwise disjoint. If a value belongs to two partitions with different expectations, the tester does not know which result to apply.

For example, with `age`:

- Partition A: age from 18 to 65.
- Partition B: age greater than or equal to 60.

Values from 60 to 65 belong to both A and B. If A is considered valid while B is considered invalid, the partitioning is contradictory.

### Overlap Is Not Always a Business Error

Business rules can have multiple conditions true simultaneously. The issue lies in using them as mutually exclusive equivalence partitions.

For example, a transaction can be both a "high-value transaction" and an "international transaction". These are two independent attributes, not two mutually exclusive partitions of a single field. If outcomes depend on the combination of both attributes, use a decision table or combinatorial model instead of forcing them into a single partitioning.

Therefore, before concluding there is an overlap error, ask: are these partitions defined as disjoint parts of the same domain, or are they independent condition dimensions?

### Example of Re-splitting Overlapping Partitions

Suppose a fee-discount policy applies to customers aged 18 to 65, inclusive. A flawed design might write:

| Partition | Condition |
|---|---|
| A | `age >= 18` |
| B | `age <= 65` |
| C | `age < 18` |
| D | `age > 65` |

Values from 18 to 65 belong to both A and B. A and B also do not describe two separate treatments; they are merely the two halves of the condition forming the valid domain. This can be fixed as:

| Partition | Condition | Representative | Expectation |
|---|---|---:|---|
| A | `age < 18` | 17 | Ineligible |
| B | `18 <= age <= 65` | 40 | Eligible |
| C | `age > 65` | 66 | Ineligible |

The three partitions above are disjoint and cover the entire integer domain if the domain under consideration is all integers. If the raw domain also includes `null`, strings, decimals, or non-finite values, add corresponding partitions for those types.

### Overlap Due to Normalization Order or Rule Precedence

For strings, a value can be classified differently depending on the processing step. For example, `" "` is both a non-empty string in raw form and becomes an empty string after trimming. If rules specify trimming before validation, it should belong to the "empty after normalization" partition. If the system validates before trimming, behavior may differ.

For multiple invalid conditions, an input can violate multiple rules simultaneously. For instance, a request has a locked account and a closed course. That does not necessarily mean the field-level partitions overlap; it is a combination of conditions. Determine which error the system must return, whether multiple errors are returned, or whether a priority order exists. If no rule exists yet, log a business question instead of picking a result yourself.

### How to Handle Overlapping Partitions

1. Pick a specific value in the intersection to prove the overlap.
2. Determine whether the partitions are dividing the same domain or representing independent dimensions.
3. Compare expectations of the partitions at the overlapping value.
4. If expectations differ, split the partitions at an appropriate boundary or clarify precedence conditions.
5. If they are independent dimensions, keep each dimension separate and use a decision table, combinatorial data, or another model to test combinations.
6. Regenerate representative data and test values at the new boundaries.

Do not resolve an overlap merely by saying "Partition A takes precedence". Precedence order is only valid if it is part of an approved rule and reflected in test expectations.

## 5. Detecting Omitted Partitions or Values

### What Is Omission?

Part of the input domain is omitted when a value in the domain needing testing belongs to no partition:

\[
D \setminus \bigcup_i E_i \ne \varnothing
\]

In that case, the partitioning is incomplete. Test cases selected from existing partitions cannot demonstrate behavior for the unmodeled part of the domain.

For example, the `rating` field accepts integers from 1 to 5. The design only has:

- Valid partition: 1 to 5.
- Low invalid partition: less than 1.

This design omits values greater than 5. If the system receives `6`, no partition defines an expectation for it. A high invalid partition must be added.

### Common Sources of Omission

- Describing only the valid domain, forgetting out-of-domain values.
- Checking only numbers below the boundary, forgetting numbers above the boundary.
- Forgetting `null`, absent field, empty string, whitespace-only string, or default values.
- Failing to consider wrong data types, invalid formats, or nested structures.
- Ignoring special values such as 0, negative numbers, very large numbers, `NaN`, infinity, or Unicode characters when they fall within the accepted input domain.
- Ignoring rare states, terminal states, or late-arriving events.
- Examining only individual fields while ignoring cross-field constraints.
- Using option lists while forgetting newly added values or legacy values retained for compatibility.
- Failing to consider differences between raw data and post-normalization data.

### Checking Coverage via Domain and Complement

Explicitly write down the input domain and the union of defined partitions. Then inspect the remaining complement. For numeric domains, divide into intervals and check adjacent intervals; for state lists, cross-check every state in the contract; for strings, check type, length, format, and normalization rules.

For example, with `rating` as an integer from 1 to 5, the raw domain is defined as all integers:

| Partition | Condition | Representative | Expectation |
|---|---|---:|---|
| R1 | Integer less than 1 | 0 | Reject |
| R2 | Integer from 1 to 5 | 3 | Accept |
| R3 | Integer greater than 5 | 6 | Reject |

These three partitions cover all integers. If the API also accepts JSON `null`, strings, or decimals, the input domain is broader and corresponding data-type partitions must be added. The phrase "all inputs" must be understood according to the data-receiving contract, not solely according to the desired business domain.

## 6. Complete Example: Partitioning an Age Field

Suppose a program only accepts people aged 18 to 65, inclusive. The API receives the `age` value as a JSON integer; the field may be omitted or have the value `null`. Other types and out-of-range integers are rejected.

### Proposed Partitioning

| Partition ID | Condition on raw input | Representative | Expectation |
|---|---|---|---|
| AGE-01 | Field missing | Omit `age` | Reject for missing field |
| AGE-02 | `age = null` | `null` | Reject for null value |
| AGE-03 | Non-integer type | `"20"`, `20.5`, `true` | Reject invalid data type per contract |
| AGE-04 | Integer less than 18 | 17 | Reject for below minimum age |
| AGE-05 | Integer from 18 to 65 | 40 | Accept |
| AGE-06 | Integer greater than 65 | 66 | Reject for exceeding maximum age |

These partitions are disjoint by raw input definition and cover the types stated in the contract. If the system accepts numeric strings after normalization, AGE-03 must be re-partitioned. If decimals are rounded before validation, that rule must be identified and corresponding partitions designed. If strings, decimals, and booleans produce different error codes or observable outcomes, split AGE-03 into separate partitions to preserve equivalence.

### Checking Empty Partitions

Try adding candidate partition `18 <= age <= 17`. No integer satisfies it, so this partition is empty. Do not create an executable test case for it; record the contradictory condition and remove it from the partitioning.

### Checking Overlap

If there is a partition `age >= 18` and a partition `age <= 65`, values from 18 to 65 belong to both. This is an overlap because the two conditions are not two separate partitions. Replace them with three partitions: `age < 18`, `18 <= age <= 65`, and `age > 65`.

### Checking Omission

If the partitioning only has `age < 18` and `18 <= age <= 65`, the integer domain greater than 65 is omitted. The value 66 serves as a counterexample proving the missing part. Add the partition `age > 65` to complete the partitioning for the integer domain.

## 7. Checking Overlapping or Omitted Partitions Across Multiple Fields

With multiple input fields, each field can have its own partitioning. When combined, the overall domain is the Cartesian product of component domains, which may then be restricted by business constraints.

For example, a date range has `start_date` and `end_date`. Each date individually may be valid, yet the pair must also satisfy `end_date >= start_date`.

Dimensions to distinguish:

- Individual partitioning of `start_date`.
- Individual partitioning of `end_date`.
- Relationship between the two dates.

Testing each field independently risks missing pairs where the end date precedes the start date. Trying to cram all conditions into a single flat list of partitions can make the list unreadable and prone to overlap.

A clear way to organize is to keep per-field partitions, then describe cross-field relationships using decision tables or relational partitions:

| Relational partition | Condition | Expectation |
|---|---|---|
| DATE-REL-01 | `end_date < start_date` | Reject |
| DATE-REL-02 | `end_date = start_date` | Accept if rule permits same-day range |
| DATE-REL-03 | `end_date > start_date` | Accept |

Whether a "same-day range is valid" must come from business rules. Do not infer on your own that a duration must have positive length.

With multiple independent conditions, a test case can belong to one partition of each field simultaneously. That is a combination of dimensions, not an overlap error within a single field's partitioning. If combinations produce different results, use a decision table or an appropriate combinatorial coverage strategy.

## 8. Using Systematic Techniques to Review Partitionings

### Domain and Complement Tables

For numeric or interval data, order partitions sequentially and inspect gaps, intersection points, and endpoints. Write conditions using clear symbols (`<`, `<=`, `>`, `>=`) rather than just writing "low", "medium", or "high".

### Decision Tables

When an outcome depends on multiple conditions, a decision table helps uncover unexamined combinations. Each field's partitioning still needs to be clear; the decision table combines them into rules. Impossible combinations should be marked and explained, not silently ignored.

### Constraint Checking and Data Generation

For domains with multiple conditions, express partitions as constraints and search for a representative value. If no value is found, verify whether the partition is truly empty or the tool lacks domain information. If a value belongs to two partitions, that is evidence of overlap requiring review.

### Reviewing with Business Owners

Testers can prove two conditions contradict logically, yet cannot unilaterally decide an unclear policy. Use concrete counterexample values to ask specific questions: "Which group does age 65 belong to?", "Is an end date equal to the start date accepted?", "Is a whitespace-only string considered missing or malformed?". Questions paired with concrete data typically receive clearer decisions.

## 9. Selecting Representative Data After Partitioning

Only select representative data after reviewing the partitioning. A representative value must:

- Lie inside the designated partition.
- Be constructible in the corresponding test layer.
- Not simultaneously belong to another partition of the same partitioning.
- Clarify the partition's expectation and have an observable outcome.
- Be reproducible or traceable to fixtures and configuration.

For numeric partitions, pick an interior value to represent the partition, then use boundary value analysis for points near limits. For string partitions, pick a clearly formatted value and avoid accidentally falling into another partition due to trimming, casing, or Unicode characters. For state partitions, prepare an entity with a defined state and verify the state before the operation.

One value for every element in a partition is unnecessary. The goal is to select one or several justified representatives, not to prove every value was executed. If a partition is large yet contains different processing rules, split it before selecting representatives.

## 10. Impact on Expected Results and Traceability

Each partition needs a corresponding expectation. If partitions overlap, a single input can lead to conflicting expectations. If a partition is omitted, no expectation is defined for that value. If a partition is empty, there is no executable test data to verify.

A traceability table can store:

| Field | Content |
|---|---|
| Requirement ID | Source requirement or rule |
| Partition ID | Equivalence partition ID |
| Partition condition | Exact expression or domain description |
| Review status | Non-empty, disjoint, covered, or needs clarification |
| Rationale / evidence | Representative value, overlap counterexample, or omitted region |
| Concrete test case | Specific test case ID using the partition |
| Expected result | Expected outcome for the partition |
| Risk | Impact if partition is mishandled |

For example, if `AGE-06` describes age over 65, it must link to the age-limit requirement, a concrete test case such as age 66, and the rejection expectation. When limits change, the team can identify which partitions and test cases need updating.

## 11. Common Mistakes

- **Failing to define the input domain:** partitioning only covers values the team thinks of, not the actual contract.
- **Using an empty partition as a test case:** there is no value to run, making the test case unexecutable.
- **Confusing a partition lacking data with an empty partition:** missing fixtures do not prove a partition does not exist.
- **Defining overlapping partitions with different expectations:** a value can be both valid and invalid depending on how it is read.
- **Using half-domain conditions as partitions:** `age >= 18` and `age <= 65` are not two disjoint partitions.
- **Forgetting the complement:** having a low partition and a valid partition while missing the high partition.
- **Lumping all bad inputs into one partition:** type errors, missing fields, out-of-bounds values, and malformed inputs may be handled differently.
- **Ignoring normalization steps:** the same string may belong to different partitions before and after trimming or case conversion.
- **Confusing independent dimensions with overlapping partitions:** account status and course status can both be true; model combinations rather than forcing mutual exclusion.
- **Failing to record assumptions:** when rules change, the team does not know why the partition was defined as it currently is.

## 12. Process for Reviewing Empty, Overlapping, and Omitted Partitions

1. **Define the domain:** specify data types, input sources, normalization steps, and business constraints.
2. **List candidate partitions:** include valid, invalid, and special values belonging to the accepted input domain.
3. **Write exact conditions:** use intervals, lists, expressions, or evaluable state conditions.
4. **Check empty partitions:** find at least one value satisfying each partition; if none exists, record the cause and verify assumptions.
5. **Check overlap:** find the intersection of each pair of partitions belonging to the same partitioning; use a concrete value as a counterexample if the intersection is non-empty.
6. **Check coverage:** inspect the complement of the union of partitions; look for values in the domain not yet classified.
7. **Check equivalence:** confirm that values within the same partition share the same behavior and expected result type.
8. **Separate independent dimensions:** use decision tables or suitable models when behavior depends on multiple fields.
9. **Select representatives and create concrete test cases:** record preconditions, data, actions, results, and evidence.
10. **Maintain traceability:** update partitioning when requirements, data types, or normalization rules change.

### Partitioning Review Table Template

| Partition ID | Partition condition | Has values? | Overlaps another partition? | Any domain left out? | Representative | Expected result |
|---|---|---|---|---|---|---|
| P-01 | Exact condition expression | Yes / No | Partition pair and overlapping value | Uncovered range or value | Concrete value | Confirmed expectation |

Once the review is complete, each retained partition must have a clear condition, a findable representative value, and an expected result. Empty partitions must be explained; overlapping partitions must be split or remodeled; omitted domain parts must be added. This forms the basis for creating test cases with meaningful coverage and traceability back to business rules.

## 13. Partitioning Quality Self-Check

Before moving partitions into test case design, confirm:

- Raw input domain and post-normalization domain are clearly distinguished.
- Each partition has at least one valid value in the domain under consideration, or is explicitly recorded as infeasible.
- Partitions belonging to the same partitioning do not overlap.
- The union of partitions covers the entire input domain needing testing.
- Each partition reflects an equivalent treatment and has an appropriate oracle.
- Missing, `null`, wrong-type, boundary, and special values are considered when part of the contract.
- Cross-field constraints are modeled separately when needed.
- Partitions lacking sample data are not confused with empty partitions.
- All assumptions and unclear points have an assigned owner or source for confirmation.
- Each partition links to concrete test cases, expected results, and execution evidence.

A good partitioning does not merely split data into easily named groups. It creates non-contradictory groups that omit no testable domain and exhibit sufficiently uniform behavior for selecting representatives. Reviewing empty, overlapping, and omitted partitions is an essential step to ensure test cases derived from partitioning are genuinely executable and deliver reliable coverage.
