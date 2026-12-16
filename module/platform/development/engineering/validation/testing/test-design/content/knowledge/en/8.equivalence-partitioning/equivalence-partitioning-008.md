# Partitioning Ordered and Unordered Data Domains

In **VALIDATION_TESTING_TEST_DESIGN**, equivalence partitioning reduces the number of test cases while still covering input groups expected to be processed similarly. To apply it accurately, the designer must understand whether the data domain under consideration is ordered or unordered. This distinction determines how partitions are divided, how representatives are chosen, and which areas require additional checks.

Ordered data domains allow comparing position or magnitude between values, such as age, quantity, monetary amount, dates, and duration. Unordered data domains consist of categorical options such as role, payment method, account type, or file format. With ordered domains, thresholds and intervals naturally form partitions. With unordered domains, partitions are formed based on how the system handles each category or option group.

After this lesson, learners will be able to:

- Distinguish ordered and unordered data domains.
- Identify valid and invalid equivalence partitions per business rules.
- Select appropriate representative values for each partition.
- Combine equivalence partitioning with boundary value testing when domains are ordered.
- Recognize when values of the same category still must be split into multiple partitions due to differing behavior.
- Maintain links between data partitions, test cases, requirements, and expected results.

## 1. What Is Equivalence Partitioning?

Equivalence partitioning divides the input domain into groups such that values within the same group are expected to be processed in the same way for the rule under test. Each group is called an equivalence partition. The designer selects one or several representative values from each partition instead of testing every value.

For example, if order quantity must be an integer from 1 to 100, initial partitions can be:

- Integer less than 1: invalid.
- Integer from 1 to 100: valid.
- Integer greater than 100: invalid.

0, 10, and 101 can be chosen as initial representative values. This selection tests three behavioral groups without needing to try all 100 valid values.

### Condition for Values to Belong to the Same Partition

Two values should only sit in the same partition when there are grounds to believe the system processes them under the same rule and produces the same category of outcome. Grounds can come from:

- Specifications and business rules.
- Value domains and data constraints.
- Handling described in acceptance criteria.
- Behavior confirmed with the business owner.
- Test evidence or previously discovered defects.

Do not partition solely because values look alike. For example, two file formats may both be text, yet one is imported into data by the system while the other is merely stored. They do not necessarily belong to the same partition for file-processing rules.

### Valid and Invalid Partitions

For each data field, first identify accepted values and rejected values. However, do not lump all invalid inputs into a single partition if the system handles them differently.

For example, a date field may have the groups:

- Missing: report required field error.
- Malformed: report format error.
- Well-formed yet non-existent: report invalid date.
- Valid yet outside allowed range: report out-of-range.

If each group produces a different message, status, or handling, they must be separated into distinct partitions.

## 2. Ordered Data Domains

An ordered domain is one in which values can be compared under a natural relation such as less than, equal to, or greater than. Values can lie along a number line or timeline.

Common examples:

- Age, quantity, monetary amount, and percentage.
- Weight, size, score, and duration.
- Start date, end date, and expiration timestamp.
- Attempt count, record count, and capacity limits.

For this type of domain, rules typically use conditions like less than, greater than, minimum, maximum, inside range, or outside range.

### Dividing Partitions by Thresholds and Intervals

Suppose a service only permits users aged 18 to 65 inclusive to register. If age is represented as an integer in years, the domain can be divided as follows:

| Partition ID | Value domain | Type | Expected behavior |
|---|---|---|---|
| EQ-AGE-01 | Age less than 18 | Invalid | Reject registration because underage |
| EQ-AGE-02 | Age from 18 to 65, inclusive | Valid | Allow registration to proceed |
| EQ-AGE-03 | Age greater than 65 | Invalid | Reject per age limit |

Representative values could be 17, 30, and 66. They represent three partitions with different expected behaviors.

The condition "from 18 to 65" includes both 18 and 65. If a requirement merely states "over 18", do not interpret it on your own as "from 18". Comparison operators determine which partition the exact boundary value belongs to.

### Domains with Multiple Valid Intervals

Not every ordered domain has only a single valid interval. For example, a system may allow scheduling within the next 7 days or from day 30 to day 90, while disallowing booking from day 8 to day 29 because operations require preparation time.

When intervals produce different behaviors, split them separately:

| Partition ID | Days from today | Expected behavior |
|---|---:|---|
| EQ-DATE-01 | Less than 0 | Reject because date is in the past |
| EQ-DATE-02 | 0 to 7 | Accept under short-term schedule |
| EQ-DATE-03 | 8 to 29 | Reject because within blocked booking window |
| EQ-DATE-04 | 30 to 90 | Accept under advance booking schedule |
| EQ-DATE-05 | Greater than 90 | Reject because beyond booking horizon |

The intervals above are illustrative only. In a real system, clarify time zone, starting reference point, holidays, calendar days versus business days, and exact boundary-point handling.

### Discrete Ordered Domains and Continuous Domains

Ordered domains can be discrete or continuous:

- **Discrete:** integer quantities, attempt counts, headcounts. No valid value exists between two consecutive integers if the data type accepts integers only.
- **Continuous:** weight, duration, or measurements capable of taking decimal values within supported precision.

If a quantity limit is 1 to 100, near-boundary values are typically 0, 1, 2, 99, 100, and 101. If a weight limit is 0.5 kg to 20 kg and the system accepts three decimal places, near-boundary values can be 0.499, 0.500, 0.501, 19.999, 20.000, and 20.001 kg.

Do not use the notion of "immediately adjacent boundary value" without knowing the precision or smallest unit accepted by the system.

## 3. Unordered Data Domains

Unordered domains consist of categorical options or labels without a natural less-than/greater-than ordering. One cannot say a payment method is "greater than" a customer role, or PDF format "lies between" CSV and XML.

Examples:

- Roles: admin, staff, customer, guest.
- Payment methods: card, bank transfer, e-wallet, cash on delivery.
- Account types: individual, business, partner.
- File formats: PDF, CSV, JSON, XML.
- Delivery zones: inner city, suburbs, remote area.

For unordered domains, partition by option category and expected handling. Do not attempt to apply arithmetic thresholds or adjacent-value analysis.

### Example: Payment Method

Suppose the system supports only card and bank transfer for a certain order type:

| Partition ID | Value | Type | Expected behavior |
|---|---|---|---|
| EQ-PAY-01 | Card | Valid | Display and process card payment flow |
| EQ-PAY-02 | Bank transfer | Valid | Display transfer details and await confirmation |
| EQ-PAY-03 | E-wallet | Invalid for this order type | Reject selection or omit payment option |
| EQ-PAY-04 | Value outside supported list | Invalid | Reject unsupported data |
| EQ-PAY-05 | No method selected | Invalid if required field | Prompt user to select a method |

Card and bank transfer are both valid, yet they have different workflows and outcomes so they must be two separate partitions. Lumping them into a single "valid method" partition risks missing testing one of the two flows.

### Example: User Role

Suppose an approval action is restricted to managers and auditors:

| Partition ID | Role | Behavior on approval request |
|---|---|---|
| EQ-ROLE-01 | Manager | Allow if record and other conditions are valid |
| EQ-ROLE-02 | Auditor | Allow within delegated permission scope |
| EQ-ROLE-03 | Regular staff | Reject due to lacking approval permission |
| EQ-ROLE-04 | Customer | Reject due to lacking internal permission |
| EQ-ROLE-05 | No identity or invalid session | Reject authentication |

Do not lump all disallowed roles into one partition if the system distinguishes authentication errors from authorization errors or logs them differently. The same role value can also belong to a different partition when the test objective changes. Partitioning always ties to the specific rule under test.

### Missing, Empty, and Unknown Values

For categorical domains, distinguish:

- Field omitted.
- Field sent with empty value.
- Field containing whitespace.
- Field containing a value outside the allowed list.
- Field containing a valid value disallowed in the current context.

These cases may be handled differently. Merge them only when the specification confirms they are equivalent for the behavior under test.

## 4. Comparing the Two Domain Types

| Aspect | Ordered domain | Unordered domain |
|---|---|---|
| Comparison | Can compare less than, equal, greater than, or sequential order | No natural ordering between values |
| Basis for splitting | Thresholds, intervals, valid domains, and out-of-bounds domains | Categories, labels, options, and processing rules |
| Examples | Age, monetary amount, dates, weight | Role, payment method, file format |
| Representative value | One value inside each interval or behavioral partition | One value inside each behavioral group |
| Common complementary checks | Boundary values and near-boundary values | Testing each option that has distinct behavior |
| Risk if mispartitioned | Missing thresholds, gaps, or boundary operators | Merging options with different workflows or permissions |

A field can be viewed from multiple angles. For example, a postal code has a character format, yet business rules may divide by delivery zone. The code string itself does not necessarily carry ordered meaning; partitioning must follow the rule the test is verifying.

## 5. Process for Partitioning Data Domains

### Step 1: Identify Rules and Scope

Read requirements, acceptance criteria, and relevant constraints. Identify which data field is under test, which rules apply, and which outcomes are expected. Do not partition a field in isolation from context if behavior depends on role, state, or transaction type.

### Step 2: Determine Domain Type

Ask whether values have a natural ordering relation or are simply categorical options:

- If there are thresholds, intervals, min/max, or before/after, the domain is usually ordered.
- If values are labels, enums, roles, or option categories, the domain is usually unordered.
- If a field has a composite structure, separate needed attributes or partition according to concrete rules.

### Step 3: List the Entire Receivable Domain

Record data type, valid values, invalid values, missing values, formats, limits, and exceptions. For categorical domains, list known options and how the system handles unrecognized values. For ordered domains, explicitly state intervals and operators at both ends.

### Step 4: Split Partitions by Behavior

Separate values with different outcomes or processing rules into distinct partitions. If a partition is overly broad and evidence shows part of it is handled differently, split the partition. If two partitions produce identical behavior and identical expected results within scope, consider merging.

### Step 5: Verify Completeness and Non-Overlap

Within the defined domain, every value must map to at least one partition. Partitions are designed not to overlap, unless rules specify precedence or classification relations are clearly defined.

For ordered domains, inspect gaps and overlaps at boundaries. For unordered domains, inspect unlisted options and handling of unknown values.

### Step 6: Select Representative Values

Pick a concrete value inside each partition to test representative behavior. For high-risk or complex-behavior partitions, pick multiple values to test key variants. Document selection rationale and corresponding data.

### Step 7: Add Boundary Values or Necessary Combinations

For ordered domains, combine boundary value testing to check just below, right at, and just above thresholds. For unordered domains, verify each option with distinct behavior and critical interactions with roles, states, or configuration.

### Step 8: Link to Test Cases and Review

Attach partition IDs to test cases, storing source requirements and expected results. Review whether any partition lacks tests, whether any test lacks linkage to a partition or risk, and whether any assumptions require confirmation.

## 6. Example Combining Ordered and Unordered Domains

Suppose a shipping system has illustrative rules:

- Package weight must be greater than 0 and not exceed 20 kg.
- Delivery zones are categorized into inner city, suburbs, and remote area.
- Express shipping is only available in inner city; standard shipping is available in all three zones.
- The system rejects unsupported zones.

### Ordered Weight Partitioning

| Partition ID | Weight | Behavior |
|---|---|---|
| EQ-WGT-01 | Less than or equal to 0 kg | Reject invalid weight |
| EQ-WGT-02 | Greater than 0 and less than or equal to 20 kg | Accept |
| EQ-WGT-03 | Greater than 20 kg | Reject for exceeding limit |

If the system accepts precision up to 0.001 kg, 0.000, 0.001, 10.000, 20.000, and 20.001 kg can be chosen to test partitions and boundaries. If data type or precision differs, pick near-boundary values in the actual unit.

### Unordered Zone Partitioning

| Partition ID | Zone | Behavior |
|---|---|---|
| EQ-AREA-01 | Inner city | Allow standard and express shipping |
| EQ-AREA-02 | Suburbs | Allow standard shipping only |
| EQ-AREA-03 | Remote area | Allow standard shipping only |
| EQ-AREA-04 | Unsupported zone | Reject shipping request |

Suburbs and remote area both disallow express shipping, yet they may differ in fees, transit times, or handling workflows. If outcomes differ, keep them as two separate partitions. If the objective is purely checking express shipping availability, both zones can belong to one disallowed group within that rule's scope; still retain the source and scope limits of that grouping.

### Selecting Representative Test Cases

| Test ID | Partition or combination | Input | Expected result |
|---|---|---|---|
| TC-EP-01 | EQ-WGT-01 | Weight 0 kg, inner city, standard shipping | Reject due to invalid weight |
| TC-EP-02 | EQ-WGT-02 | Weight 10 kg, inner city, standard shipping | Accept shipping request |
| TC-EP-03 | EQ-WGT-03 | Weight 20.001 kg, inner city, standard shipping | Reject for exceeding limit |
| TC-EP-04 | EQ-AREA-01 | 10 kg, inner city, express shipping | Accept express shipping method |
| TC-EP-05 | EQ-AREA-02 | 10 kg, suburbs, express shipping | Reject express shipping method |
| TC-EP-06 | EQ-AREA-03 | 10 kg, remote area, standard shipping | Accept if zone meets standard shipping rules |
| TC-EP-07 | EQ-AREA-04 | 10 kg, unsupported zone, standard shipping | Reject zone |

These test cases verify representatives of each partition and several meaningful combinations. In practice, also specify shipping fees, estimated delivery times, and remote area conditions if those outcomes are in scope.

## 7. When to Split or Merge Partitions?

Equivalence partitioning is a hypothesis that values within a partition behave identically. That hypothesis must be revisited when new information or evidence arrives.

### Split Partitions When Behavior Differs

For example, the team initially lumped all invalid promo codes into one partition. During analysis, requirements revealed:

- Non-existent code is rejected immediately.
- Expired code displays expiration reason.
- Already-used code links to a prior order and cannot be reused.
- Code inapplicable to current products is retained so the customer can choose other items.

These cases produce different outcomes, so they should be split into separate partitions. Merging them would prevent tests from covering all rules.

### Merge Partitions When Behavior Is Identical Within Test Scope

Suppose the system rejects any area code outside the delivery list with the exact same error code, status, and handling. If there are no per-code rules, one "unsupported area code" partition can be used with a few suitable representatives.

Merging partitions does not mean testing only one value under all circumstances. If there are special data risks, newly added zones, or per-region integrations, add cases based on risk.

### Signs of a Poor Partition

- The partition contains values with different expected results.
- No single common rule can be stated for all values in the partition.
- Representative test passes, yet another value in the partition repeatedly fails.
- The partition mixes format errors, business errors, and permission errors.
- It is unclear which values belong to the partition or partitions overlap.

When a defect is found on a value, consider whether the partition needs splitting or the bug is an isolated issue. Do not automatically create a new partition for every failing value without a behavioral rationale.

## 8. Partitioning Multiple Data Fields

A test case typically has multiple input fields. With 4 partitions for field A, 3 for field B, and 5 for field C, testing every combination could create 60 cases. Counts grow rapidly as fields are added.

It is unnecessary to always test the full Cartesian product of partitions. Combinations can be chosen based on business rules, decision tables, risk levels, and combinatorial coverage techniques.

### Keep Per-Field Partitions Clear

For example, when testing promotions:

- Customer tier: Gold, Silver, Guest.
- Code status: valid, expired, already used.
- Product type: eligible, excluded.

Each field is partitioned separately first. Then determine which combinations genuinely affect the code-application decision. Do not create tests for every combination if some combinations are forbidden or impossible in business workflows.

### Use Decision Tables When Conditions Interact

If outcomes depend on multiple conditions, a decision table illustrates combinations and actions:

| Gold tier | Code valid | Product eligible | Result |
|---|---|---|---|
| Yes | Yes | Yes | Apply promotion per rule |
| Yes | No | Yes | Reject code as expired |
| Yes | Yes | No | Do not apply code to product |
| No | Yes | Yes | Apply or reject per confirmed tier condition |

The last row is deliberately left open to actual policy: do not infer tier conditions if requirements have not specified them. Once the decision table is complete, pick representative test cases for each distinct rule.

### Use Selective Combinatorial Testing

When partition counts are large, pairwise or combinatorial coverage techniques help ensure key value pairs appear at least once. However, pairwise does not guarantee catching defects that emerge only in three- or multi-condition combinations. For financial, access control, or high-impact state rules, test combinations mandated by business rules and risk.

## 9. Linking Partitioning to Boundary Value Testing

Equivalence partitioning defines behavioral groups. Boundary value testing focuses on points at and around boundaries between those groups. The two techniques complement each other.

For example, valid domain from 1 to 100:

| Value | Equivalence partition | Role in testing |
|---:|---|---|
| 0 | Invalid below boundary | Just below minimum limit |
| 1 | Valid | Right at minimum limit |
| 2 | Valid | Just above minimum limit |
| 50 | Valid | Interior partition representative |
| 99 | Valid | Just below maximum limit |
| 100 | Valid | Right at maximum limit |
| 101 | Invalid above boundary | Just above maximum limit |

A representative in the middle of a partition may suffice for basic partitioning checks, yet does not replace boundary testing. Greater-than versus greater-than-or-equal comparison defects typically surface only right at the threshold.

For unordered domains, there is no arithmetic boundary concept between options. Instead, verify each option with its own rule and values outside the list.

## 10. Documenting Equivalence Partitions and Traceability

To help others understand and maintain partitioning, record the following information:

| Field | Content |
|---|---|
| Partition ID | Unique partition code within field and rule scope |
| Data field | Name of partitioned field or attribute |
| Source rule | Requirement ID, Rule ID, and version |
| Value domain | Interval, option set, or partition condition |
| Partition type | Valid or invalid |
| Expected behavior | How the system handles values in the partition |
| Representative value | Concrete value chosen for testing |
| Test ID | Test cases covering the partition and related boundaries |
| Assumptions / limits | Unclear items or uncovered scope |

Example traceability matrix:

| Partition ID | Representative value | Test ID | Coverage status |
|---|---|---|---|
| EQ-AGE-01 | 17 | TC-AGE-01 | Has test |
| EQ-AGE-02 | 30 | TC-AGE-02 | Has test; boundary checks 18 and 65 needed |
| EQ-AGE-03 | 66 | TC-AGE-03 | Has test |
| EQ-PAY-01 | Card | TC-PAY-01 | Has test |
| EQ-PAY-02 | Bank transfer | TC-PAY-02 | Has test |
| EQ-PAY-03 | E-wallet | TC-PAY-03 | Has test |

When rules change, update domains, partition conditions, representative values, and related test cases. If partitions are split or merged, preserve historical traces to understand why coverage scope changed.

## 11. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Lumping all invalid values into one partition | Misses different error handling | Split by business cause and outcome |
| Treating all valid values as one partition | Misses options with separate workflows | Split by behavior, not solely validity |
| Using mid-domain values instead of boundary checks | Misses defects at thresholds | Add values just below, right at, and just above boundaries |
| Imposing ordering on enums or labels | Creates meaningless partitions | Group by category and processing rule |
| Failing to specify boundary operators | Unknown whether exact threshold value is accepted or rejected | Clarify `<`, `<=`, `>`, or `>=` in requirements |
| Ignoring units and precision | Picks wrong near-boundary values | Record smallest unit and input precision |
| Partitioning from existing sample data | May omit valid domains not yet seen | Base on specifications and allowed value domains |
| Mechanically testing every combination | Test count grows without proportional coverage value | Use decision tables and prioritize by risk |
| Failing to link partitions to tests | Unknown which partitions remain untested | Use Partition IDs and traceability matrices |

## 12. Checklist Before Completing Partitioning

- [ ] Data fields and business rules needing verification are identified.
- [ ] Whether the domain is ordered or unordered is determined.
- [ ] Partitions reflect shared processing behavior within each partition.
- [ ] Valid and invalid partitions are clearly distinguished.
- [ ] Missing, empty, malformed, and unsupported cases are considered separately.
- [ ] Ordered domains specify intervals, operators, and units.
- [ ] Boundary values are supplemented at critical thresholds.
- [ ] Unordered domains examine each option with distinct behavior.
- [ ] Partitions do not overlap and cover the testable domain.
- [ ] Representative values have selection rationale.
- [ ] Multi-field combinations are chosen according to rules and risk.
- [ ] Each partition links to test cases and source requirements.
- [ ] Assumptions and requirement gaps are documented for confirmation.

## Conclusion

Ordered data domains are partitioned primarily by thresholds and value intervals; unordered data domains are partitioned by option categories and processing behaviors. Both must rely on confirmed rules, select justified representative values, and separate cases producing different outcomes. Combining partitioning with boundary values, decision tables, and traceability allows teams to reduce test count while preserving meaningful coverage.
