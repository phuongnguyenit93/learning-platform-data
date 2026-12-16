# Foundations of Equivalence Partitioning and the Equivalence Assumption

Equivalence partitioning (*equivalence partitioning*) is a test design technique that divides the input domain into groups of values expected to be processed according to the same rule. Instead of testing every possible value, the tester selects one or a few representative values for each group. This approach reduces the number of required tests while still providing meaningful coverage, provided the groups are properly defined.

The core of the technique is the **equivalence assumption**: values in the same partition will lead to the same kind of behavior for the test objective under consideration. This is an assumption for test design, not proof that every value in the partition is guaranteed to behave identically in every respect. If there is reason to believe that part of a partition is handled differently, that partition must be split into smaller groups.

In the test design module, equivalence partitioning helps translate requirements and business rules into testable data groups, then links each group to test cases, expected results, and corresponding risks.

## 1. Fundamental Idea of Equivalence Partitioning

A data field often has many input values. However, the system does not necessarily handle each value through a separate branch. For example, if a rule allows a guest count from 1 to 8, the values 2, 3, 4, or 7 may all be accepted under the same rule. We can treat them as one valid equivalence partition.

For the same field, the value 0 and negative numbers may be rejected because they are not valid guest counts. The value 9 or greater may be rejected because it exceeds capacity. These groups are different partitions because the business reasons and outcomes differ.

| Partition | Domain of `guest_count` | Expected behavior |
|---|---|---|
| EP-GUEST-01 | Integer from 1 to 8 | Accept if other conditions are valid |
| EP-GUEST-02 | Integer less than 1 | Reject because guest count is invalid |
| EP-GUEST-03 | Integer greater than 8 | Reject because maximum capacity is exceeded |
| EP-GUEST-04 | Non-integer value | Reject if the contract requires an integer |
| EP-GUEST-05 | Null or missing property | Handle according to the field's requiredness rule |

A representative value, such as `4`, can be selected from EP-GUEST-01. The value `0` represents EP-GUEST-02 and `9` represents EP-GUEST-03. Selecting one value per partition reduces the number of tests compared to trying every integer in the domain.

### Equivalence Partitions Are Tied to the Test Objective

A partition is not a fixed property of the data. It is defined according to the rule and objective being tested.

For example, for the `amount` field, the values 100,000 and 200,000 VND may belong to the same partition "order meets the threshold to apply a voucher". However, if the objective is to test the maximum discount cap, those two values may produce different results and need to be split into separate partitions.

Therefore, before grouping values into a partition, ask: **for this specific rule, is the system expected to process these values in the same way?** If the answer is unclear, review the requirement or split the partition for further testing.

## 2. What Is the Equivalence Assumption?

The equivalence assumption (*equivalence assumption*) states that if two values belong to the same partition, testing a representative value can provide evidence about how the system handles the remaining values in that partition.

This assumption is typically based on one or more grounds:

- Satisfying the same business condition.
- Passing through the same validation rule or processing branch.
- Producing the same type of outcome or error code.
- Having no known boundary, secondary condition, or state that distinguishes values within the partition.
- Requirements documentation or design understanding indicating that the values carry the same meaning for the test objective.

For example, if the system only checks `age >= 18` to determine whether a customer is of age, ages 18 and above can be treated as a single valid partition for the age condition. If policy later adds a group for customers aged 65 and above who receive a separate benefit, the original valid partition is no longer homogeneous for the benefit-testing objective. It must then be split into ages 18–64 and 65 and above.

### Equivalence Does Not Mean Identical Values

Values within a partition may differ numerically, lexically, or in representation. What matters is that they share the same behavior under the rule being examined.

For example, with usernames:

- `minh_an` and `lan_anh` can belong to the same valid-string partition if both satisfy the length and allowed character set.
- `a` belongs to the too-short partition.
- `user name` belongs to the partition containing whitespace if whitespace is forbidden.
- `minh@an` may belong to the partition containing the `@` character if that character is not allowed.

If the system normalizes letter case, two strings differing only in case may be equivalent. If the system is case-sensitive, they may require separate partitions. Normalization rules must not be inferred from how the UI displays data; they must be based on the actual contract.

### Equivalence Applies Only Within the Scope of a Rule

A value may belong to the same partition for validation, yet different partitions for fee calculation, access permissions, or reporting.

For example, two accounts both in the `ACTIVE` state may be equivalent for the "allowed to log in" condition. However, if one account is an individual customer and the other is a business customer, they may differ when checking transaction limits.

Therefore, an equivalence partition must always be tied to a field, rule, or test condition. Do not create a generic "valid data" label for an entire module and reuse it across all objectives.

## 3. Principles for Creating Good Equivalence Partitions

A useful set of equivalence partitions should satisfy several principles.

### 3.1. Cover the Relevant Input Domain

Partitions must cover the domain of values that can occur for the test objective. For a required field, the domain may include valid values, invalid values, null, and an omitted field. For an optional field, clearly define when absence is valid.

Do not omit a group merely because it is rare. If the system can receive data from an API, import, or external service, unusual values can still appear even if the UI prevents users from entering them.

### 3.2. Partitions Must Be Mutually Exclusive Within the Same Partitioning

Within a partitioning (*partition*) of the same domain and for the same objective, a value should belong to exactly one partition. If a value can fall into two partitions, the partition definition is unclear or the partitions overlap.

Bad example:

| Partition | Definition |
|---|---|
| EP-01 | Value from 1 upwards |
| EP-02 | Value from 8 upwards |

The value 10 belongs to both partitions. If the objective is a guest count from 1 to 8, a clearer partitioning is:

| Partition | Definition |
|---|---|
| EP-01 | Integer from 1 to 8 |
| EP-02 | Integer less than 1 |
| EP-03 | Integer greater than 8 |
| EP-04 | Non-integer value |

Partitions should be understood within the same data domain. Null, missing properties, and wrong-type values may need to be described separately depending on the protocol and test objective.

### 3.3. Each Partition Must Have Consistent Expected Behavior

If two parts of a partition can produce different results under known rules, split them. For example, a "valid discount code" partition might currently combine active codes, codes restricted to new customers, and codes restricted to certain products. Those conditions can lead to different outcomes when combined with an order.

### 3.4. Use an Appropriate Number of Partitions

There is no need to create a partition for every individual value without a business reason. Conversely, do not lump too many values together solely to reduce the test count. The number of partitions must reflect meaningful behavioral differences, not the goal of reaching a minimum count.

## 4. Distinguishing Valid and Invalid Partitions

A common classification is valid equivalence classes (*valid equivalence class*) and invalid equivalence classes (*invalid equivalence class*).

- **Valid partition:** values accepted under the rule being examined, when other relevant conditions are also valid.
- **Invalid partition:** values that violate the domain, format, or constraints of the rule being examined.

Example of a required `email` field with email format and a maximum of 254 characters:

| Partition ID | Characteristics | Type | Expected behavior |
|---|---|---|---|
| EP-EMAIL-01 | Well-formed address, length not exceeding 254 | Valid | Accept |
| EP-EMAIL-02 | Missing local part before `@` | Invalid | Reject |
| EP-EMAIL-03 | Missing `@` or domain part | Invalid | Reject |
| EP-EMAIL-04 | Contains whitespace disallowed by rule | Invalid | Reject or normalize per contract |
| EP-EMAIL-05 | Longer than 254 characters | Invalid | Reject |
| EP-EMAIL-06 | Null or missing property | Invalid if field is required | Reject |

This example must be adapted to the actual email rule set. Email formats involve many edge cases; do not use a simple expression and claim to cover every valid address. If the product only supports a subset of formats, that subset must be described in the contract.

### One Test per Partition or Multiple Tests per Partition?

The basic rule is to select at least one representative value for each partition that needs coverage. However, multiple tests within the same partition may be needed when:

- There are multiple input representations, such as case sensitivity, Unicode, or separators.
- The partition is broad and spans multiple implementation regions.
- The partition carries high risk or defect history shows different values frequently trigger bugs.
- Partition boundary values also need to be tested.
- Multiple protocols or input channels pass the same value into the system.

Equivalence partitioning helps reduce tests in a principled way; it does not impose a limit that each partition may only be tested once.

## 5. Partitioning Common Data Types

### 5.1. Integers and Quantities

Suppose `quantity` is an integer from 1 to 99:

| Partition ID | Domain | Representative example | Behavior |
|---|---|---:|---|
| EP-QTY-01 | Integer 1–99 | 25 | Accept |
| EP-QTY-02 | Integer less than 1 | 0 | Reject |
| EP-QTY-03 | Integer greater than 99 | 100 | Reject |
| EP-QTY-04 | Decimal number | 2.5 | Reject if only integers are accepted |
| EP-QTY-05 | String or other type | `"two"` | Reject or type error per contract |
| EP-QTY-06 | Null or missing | `null` / field omitted | Per requiredness rule |

If the maximum quantity also depends on inventory, cross-field conditions must be added. `quantity = 5` may be valid when stock is 10 but invalid when stock is 3. A partitioning based solely on the 1–99 domain is not sufficient to test the capacity rule.

### 5.2. Amounts and Rates

Suppose an order receives a discount when the merchandise total is 300,000 VND or higher:

| Partition ID | Value domain | Representative example | Result |
|---|---|---:|---|
| EP-AMT-01 | 300,000 VND and above | 450,000 | Meets threshold |
| EP-AMT-02 | From 0 to under 300,000 VND | 150,000 | Below threshold |
| EP-AMT-03 | Negative number | -1 | Invalid if negative refunds/adjustments are disallowed |
| EP-AMT-04 | Wrong type or invalid format | `"abc"` | Reject |
| EP-AMT-05 | Null or missing | `null` / omitted | Per contract |

This partitioning does not replace boundary value testing. Values just below, exactly at, and just above 300,000 VND should be tested separately if the boundary is critical. The smallest currency unit and rounding rules must also be clear.

### 5.3. Strings and Length

Suppose display name allows 2 to 40 characters and accepts letters, spaces, and Vietnamese diacritics:

| Partition ID | Characteristics | Example |
|---|---|---|
| EP-NAME-01 | Valid string, 2–40 characters | `Nguyễn An` |
| EP-NAME-02 | String shorter than 2 characters | `A` |
| EP-NAME-03 | String longer than 40 characters | A 41-character name |
| EP-NAME-04 | Contains forbidden characters | `An_123` if underscores and digits are disallowed |
| EP-NAME-05 | Whitespace only | `   ` |
| EP-NAME-06 | Null or missing | `null` / omitted |

For Unicode, it is necessary to determine how length is counted: bytes, code points, or grapheme clusters (display characters). Two visually identical strings may have different encodings. If the product normalizes Unicode before validation, that is part of the rule and may require a separate partition to verify.

### 5.4. Dates and Times

Suppose the delivery date must fall within the next 30 days and cannot be in the past. Partitions may include:

- Date within the allowed range.
- Date before the current date.
- Date after the 30-day limit.
- Malformed date string or non-existent date.
- Null or missing value.

If the current date is calculated in a business time zone, the time zone and reference point must be documented. A calendar date and a timestamp with offset are two different domains; do not merge them if the system handles them differently.

### 5.5. Enums and States

Suppose the `account_status` field only accepts `ACTIVE`, `SUSPENDED`, and `CLOSED`:

| Partition ID | Domain | Behavior for login objective |
|---|---|---|
| EP-STATUS-01 | `ACTIVE` | Allow proceeding to authentication checks |
| EP-STATUS-02 | `SUSPENDED` | Reject login per policy |
| EP-STATUS-03 | `CLOSED` | Reject login per policy |
| EP-STATUS-04 | Unknown enum value | Reject or handle compatibly per contract |
| EP-STATUS-05 | Null or missing | Per requiredness rule |

Although `SUSPENDED` and `CLOSED` both disallow login, they may need to be split into separate partitions if messages, recovery permissions, or auditing differ. Equivalence depends on the objective: they may be in the same partition for "is login allowed?", but different partitions for "is account recovery allowed?".

## 6. Partitioning Across Multiple Conditions and Dependent Fields

Many business rules do not depend on a single field. A discount code may only apply when the code is active, the customer is eligible, and the order amount meets the threshold.

Partition each factor first:

| Factor | Partition 1 | Partition 2 |
|---|---|---|
| Code status | Active | Expired or disabled |
| Customer group | Eligible | Ineligible |
| Order value | Meets threshold | Below threshold |

Three binary factors yield up to eight combinations. The table below illustrates the combinations and outcomes under a hypothetical policy:

| ID | Code active | Customer eligible | Order meets threshold | Result |
|---|---|---|---|---|
| R1 | Yes | Yes | Yes | Accept |
| R2 | Yes | Yes | No | Reject because threshold not met |
| R3 | Yes | No | Yes | Reject because customer is ineligible |
| R4 | Yes | No | No | Reject per specified priority order |
| R5 | No | Yes | Yes | Reject because code is inactive |
| R6 | No | Yes | No | Reject because code is inactive |
| R7 | No | No | Yes | Reject because code is inactive |
| R8 | No | No | No | Reject because code is inactive |

Partitioning each factor individually does not prove that all combinations work correctly. When multiple conditions combine, combinations must be tested according to a decision table, risk, or chosen coverage criterion. If message priority order is unspecified, the outcome of R4 or combinations violating multiple conditions must be clarified.

### Dependent Conditions Altering the Valid Domain

For example, `child_count` must not be greater than `party_size`:

\[
0 \le child\_count \le party\_size
\]

The standalone domain of `child_count` might be 0–12, but the valid value within a reservation also depends on `party_size`. If `party_size = 2`, the values `child_count = 0, 1, 2` are valid; `3` is invalid even though it still falls within the standalone 0–12 domain.

To design clear tests, hold one field fixed and partition the other, then swap the fixed field to verify key dependent conditions. For example:

| `party_size` | `child_count` | Objective |
|---:|---:|---|
| 2 | 1 | Representative of valid relational partition |
| 2 | 3 | Violates relation while still inside `child_count`'s standalone domain |
| 1 | 1 | Both fields equal at the relational limit |
| 1 | 0 | Valid lower boundary |

Do not label `child_count = 13` as a specific test for the relation if that value already violates the standalone 0–12 domain. The test would fail to show which constraint the system actually checked.

## 7. Selecting a Representative Value for Each Partition

After identifying partitions, select a representative value (*representative value*) capable of demonstrating the partition's behavior. A representative value should:

- Lie clearly inside the partition, unless the objective is boundary testing.
- Be easy to understand and reproducible.
- Not accidentally violate another condition.
- Match realistic data the system can receive.
- Be verifiable through observable results.

For example, with `guest_count` from 1 to 8, the value `4` is an interior representative. The values `1` or `8` lie on the boundary and should be selected when the objective is boundary testing.

### When Is One Representative Value Not Enough?

A partition can be broad and carry different risks. For example, a valid string of 2 to 40 characters may include:

- ASCII letters.
- Vietnamese characters with diacritics.
- Non-Latin Unicode characters.
- Spaces between words.
- Unicode combining characters.

If the rule allows all of these, a single ASCII value provides no evidence for Unicode forms. Multiple representatives may be needed to test encoding, normalization, and storage capabilities, even though they belong to the same valid partition under the length rule.

Similarly, a large monetary amount partition may include small values, very large values, and values near storage limits. If processing layers use different numeric types or limits, split the partition along technical boundaries that affect behavior or add risk-based tests.

### Combining Equivalence Partitioning with Boundary Values

Equivalence partitioning selects behavioral groups; boundary value analysis focuses on transition points between groups. The two techniques complement each other.

For the valid range 1–8:

| Value | Role |
|---:|---|
| 4 | Interior representative of the valid partition |
| 0 | Just below lower boundary |
| 1 | At lower boundary |
| 2 | Just above lower boundary |
| 7 | Just below upper boundary |
| 8 | At upper boundary |
| 9 | Just above upper boundary |

It is not necessary to include all of these values in every test cycle. Choose the coverage level based on risk and likelihood of boundary defects. However, if only the value 4 is tested, the team has no evidence that the comparison conditions at 1 and 8 are implemented correctly.

## 8. Process for Building an Equivalence Partitioning

The following process can be applied to each requirement or business rule:

1. **Identify the objective:** state the behavior or rule needing verification.
2. **Identify relevant inputs:** list fields, events, states, or parameters that can affect the objective.
3. **Read the rules:** determine valid domains, rejection conditions, default values, and dependencies.
4. **Create initial partitions:** group values expected to share the same behavior.
5. **Check coverage:** ensure partitions cover the relevant domain without overlapping.
6. **Check assumptions:** look for boundaries, branches, states, or technical factors that could make a partition non-homogeneous.
7. **Split partitions if needed:** create separate partitions for groups with different behaviors or outcomes.
8. **Select representatives:** pick concrete data for each partition and document the rationale.
9. **Define expected results:** describe acceptance, rejection, error codes, or observable effects.
10. **Traceability:** link partitions, representative values, and test cases back to source requirements or risks.

An initial partitioning table can use the following template:

| Field / condition | Class ID | Partition definition | Validity | Representative | Expected behavior | Requirement / Risk |
|---|---|---|---|---|---|---|
| `guest_count` | EP-GUEST-01 | Integer 1–8 | Valid | 4 | Accept if sufficient capacity remains | REQ-BOOK-01 |
| `guest_count` | EP-GUEST-02 | Integer less than 1 | Invalid | 0 | Reject | REQ-BOOK-01 |
| `guest_count` | EP-GUEST-03 | Integer greater than 8 | Invalid | 9 | Reject for exceeding limit | REQ-BOOK-01 |
| `guest_count` | EP-GUEST-04 | Non-integer | Invalid | 2.5 | Reject per data type contract | API-BOOK-02 |

Partition definitions must be specific enough that someone else can determine which partition a value belongs to without guessing.

## 9. End-to-End Example: Partitioning for a Discount Code

Suppose the confirmed rules are as follows:

- Code `SAVE10` gives a 10% discount on merchandise value.
- Order must reach a minimum of 300,000 VND.
- Code must still be active.
- Customer must belong to a group allowed to use the code.
- Shipping fee is excluded from the discountable amount.

### Partitioning Each Condition

**Merchandise value:**

| Class ID | Domain | Representative value | Result |
|---|---|---:|---|
| EP-AMOUNT-01 | 300,000 VND and above | 450,000 | Meets value condition |
| EP-AMOUNT-02 | From 0 to under 300,000 VND | 150,000 | Below value condition |
| EP-AMOUNT-03 | Negative number | -1 | Invalid data if orders do not allow negative values |
| EP-AMOUNT-04 | Wrong type or format | `"abc"` | Reject |

**Code status:**

| Class ID | Domain | Representative value | Result |
|---|---|---|---|
| EP-COUPON-01 | Active code | Active `SAVE10` | Code condition met |
| EP-COUPON-02 | Expired code | Code with past `valid_to` | Reject |
| EP-COUPON-03 | Disabled code | Code with Disabled status | Reject |
| EP-COUPON-04 | Non-existent code | `UNKNOWN10` | Reject |

**Customer condition:**

| Class ID | Domain | Representative value | Result |
|---|---|---|---|
| EP-CUSTOMER-01 | Eligible customer | Account in allowed group | Customer condition met |
| EP-CUSTOMER-02 | Ineligible customer | Account outside allowed group | Reject |
| EP-CUSTOMER-03 | Inactive account | Locked account | Per confirmed account rules and error priority |

### Selecting Representative Tests

A basic test set may include:

| Test ID | Representative values | Objective |
|---|---|---|
| TC-EP-001 | 450,000 VND, active code, eligible customer | Test valid partition and 10% discount calculation |
| TC-EP-002 | 150,000 VND, active code, eligible customer | Test below-threshold partition |
| TC-EP-003 | 450,000 VND, expired code, eligible customer | Test expired-code partition |
| TC-EP-004 | 450,000 VND, active code, ineligible customer | Test invalid-customer partition |
| TC-EP-005 | Wrong-type merchandise value | Test invalid-type data partition if API accepts this input |

This is a representative set for each primary partition, not all combinations. Add a decision table if testing interactions across multiple conditions is required, and add boundary value tests around 300,000 VND if the boundary carries risk.

### A Sample Test Case

| Attribute | Value |
|---|---|
| Test case ID | TC-EP-001 |
| Objective | Verify order-meets-threshold partition with active code and eligible customer |
| Requirement | REQ-COUPON-01 |
| Equivalence classes | EP-AMOUNT-01, EP-COUPON-01, EP-CUSTOMER-01 |
| Preconditions | Code `SAVE10` is active; customer is in allowed group; all products are eligible |
| Data | Merchandise value 450,000 VND; shipping fee 20,000 VND |
| Step 1 | Create order with the data above |
| Step 2 | Apply code `SAVE10` |
| Expected result | Code is accepted; discount is 45,000 VND; shipping fee remains 20,000 VND; total payable is 425,000 VND |
| Evidence | Order details, code application response, and order ID |

The result assumes no maximum discount cap, no taxes or other fees, and discount applied to the entire merchandise value. If actual rules differ, adjust the data and expected result.

## 10. Re-evaluating Assumptions and Splitting Partitions When Differences Are Found

After selecting representatives, look for evidence that a partition might contain multiple behaviors. Signals that require splitting a partition include:

- A new business condition applies to part of the partition.
- There is a hidden boundary such as storage limits, precision, effective dates, or account types.
- Different values produce different error codes or messages per the contract.
- Data traverses different implementation branches.
- Defect history shows a subgroup frequently causes failures.
- Part of the partition is processed by a different service or configuration.

For example, initially all `ACTIVE` accounts were placed in one partition for the login objective. Later it was discovered that `ACTIVE` accounts with a pending password-change requirement must go through an additional verification flow. The partition must be split:

| New partition | Condition | Behavior |
|---|---|---|
| EP-LOGIN-01 | ACTIVE and no password change required | Log in via normal flow |
| EP-LOGIN-02 | ACTIVE and password change required | Redirect to password change step |
| EP-LOGIN-03 | SUSPENDED | Reject login |

Splitting a partition does not mean the original partition was poorly designed if the new rule did not exist at the time. It reflects updated understanding of product behavior.

### Do Not Split Partitions Merely Because Values Look Different

Conversely, do not split a partition when differences do not affect the objective. For example, two different customer IDs that share the same status, permissions, and promotional eligibility can belong to the same partition for the voucher-application rule. Splitting every individual ID into its own partition does not add meaningful coverage.

Base splits on behavioral differences, not on whether values look different.

## 11. Limitations of Equivalence Partitioning

Equivalence partitioning reduces test count, but does not prove every value in a partition is defect-free. The technique has several limitations:

- It may miss defects at boundaries between partitions.
- It may miss interactions across multiple fields.
- Partitioning quality depends on the quality and completeness of requirements.
- An overly broad partition can mask processing branches or data differences.
- A single representative value may not reveal bugs related to formatting, encoding, or special states.
- Individual valid partitions do not guarantee that their combination is valid.

Therefore, combine it with appropriate techniques:

| Issue | Complementary technique |
|---|---|
| Defects at or near thresholds | Boundary Value Analysis |
| Multiple interacting conditions | Decision Table Testing |
| State-dependent workflows | State Transition Testing |
| Many parameters and pairwise interactions | Pairwise / Combinatorial Testing when assumptions fit |
| Areas with high defect impact | Risk-based Testing |
| Outcomes without a single fixed answer | Property-based or valid-result-set oracle |

Do not claim full coverage simply because each partition has one test. Reports should state which partitions have representatives, which remain untested, and which boundaries and combinations are handled by other techniques.

## 12. Common Mistakes

- **Overly broad grouping:** values with different outcomes are placed into a single partition.
- **Overlapping partitions:** one value belongs to multiple partitions in the same partitioning.
- **Missing domain parts:** failing to consider null, missing properties, wrong types, or unexpected data.
- **Creating only valid partitions:** failing to test rejected input groups.
- **Confusing partitions with boundary values:** having below-threshold and above-threshold partitions without testing right at the threshold.
- **Goal-independent partitioning:** reusing a "valid" partition across rules with different behaviors.
- **Ignoring cross-field relations:** each field is valid individually, yet the combination violates business rules.
- **Choosing unsuitable representatives:** selected value accidentally violates another condition, skewing the result.
- **Unconfirmed assumptions:** arbitrarily deciding normalization, null handling, or error priority order.
- **Stopping at one test per partition:** ignoring risks, encoding, defect history, and sub-branches.

## 13. Partitioning Review Checklist

Before turning partitions into test cases, verify:

| Criterion | Question |
|---|---|
| Objective | Is each partitioning tied to a specific rule or test objective? |
| Data domain | Have all values that may occur been considered? |
| Coverage | Do the partitions cover the entire relevant domain? |
| Mutual exclusion | Can any value belong to multiple partitions? |
| Equivalence | Do values in a partition share the same expected behavior for the objective? |
| Valid partitions | Are accepted input groups included? |
| Invalid partitions | Are wrong types, out-of-range values, null, and missing properties considered? |
| Dependencies | Are there cross-field or state conditions that change the partition? |
| Representatives | Does the chosen value lie clearly inside the partition without interference from other conditions? |
| Boundaries | Are boundary tests or combination tests needed as additions? |
| Traceability | Is each partition linked to requirements, test cases, and risks? |

If a question cannot yet be answered, document the assumption or open issue for confirmation. Do not treat a partitioning table as complete merely because all rows and class IDs are filled in.

## 14. Practical Workflow

When applying equivalence partitioning to a new requirement, follow these steps:

1. Read the requirement and identify the exact rule to be tested.
2. List the fields, parameters, and states that have an impact.
3. Describe the valid domain and invalid groups for each field.
4. Divide the domain into non-overlapping partitions covering the relevant domain.
5. Verify the assumption that values in the same partition share the same behavior for the objective.
6. Split partitions if branches, boundaries, secondary conditions, or risks create different behaviors.
7. Select one or more appropriate representative values for each partition.
8. Define expected results and evidence for each representative.
9. Supplement with boundary value analysis, decision tables, or other techniques as needed.
10. Link partitions to test cases, requirements, and risks; update the partitioning when rules change.

Equivalence partitioning is effective when the team clearly understands why values are grouped together and the limits of that assumption. A good partitioning not only reduces test count; it explains which domain is tested, which behavior is represented, and which differences require additional tests. As a result, the test suite is leaner while still providing a sound basis for evaluating coverage.
