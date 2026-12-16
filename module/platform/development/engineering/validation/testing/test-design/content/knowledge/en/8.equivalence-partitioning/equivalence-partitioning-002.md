# Identifying Valid and Invalid Partitions

## Learning Objectives

After this lesson, you will be able to divide an input data domain into equivalence partitions based on the system's processing rules; identify valid and invalid partitions; select representative values for each partition; design test cases to verify meaningful partitions; and maintain traceability from requirements to data partitions and test results.

## 1. What Is Equivalence Partitioning?

**Equivalence Partitioning** is a test design technique that divides the input domain into groups in which values within the same group are expected to be processed in the same way. Each group is called an equivalence partition. Rather than trying every possible value, the tester selects one or several representative values from each partition to test the rule.

A partition can contain many different values that all satisfy a business condition. For example, if the system accepts product quantities from 1 to 99, the values 2, 15, and 80 can belong to the same valid partition if every value in that range is processed under the same rule.

The input domain is typically divided into:

- **Valid equivalence class:** values or states that satisfy the condition and are accepted by the system according to the rule.
- **Invalid equivalence class:** values or states that violate a condition and must be handled according to confirmed rejection or error-handling behavior.

Do not lump all bad inputs into a single invalid partition. Negative values, missing data, wrong formats, and out-of-bounds values may trigger different rules or messages. If expected behaviors differ, they must be treated as separate partitions.

This technique helps reduce the number of test cases while systematically covering behavioral groups. It is especially useful when the input domain is large, such as monetary amounts, dates, quantities, text strings, file types, or account statuses.

## 2. Basis for Defining an Equivalence Partition

An equivalence partition must be defined from requirements, business rules, API contracts, or approved behavior. Do not partition solely on an intuitive feeling that certain values "look similar."

Three questions can be used:

1. Do the values in the partition satisfy or violate the same rule?
2. Is the system expected to process them in the same way?
3. Once one representative value for the partition has been tested, do the remaining values in the partition provide another distinct behavior that needs testing?

If the answer to the second question is no, the partition may be lumping together cases with different behaviors and needs to be split.

For example, for an account status field, the values ACTIVE, LOCKED, and CLOSED may all be disallowed from executing transactions. However, the system might return different messages or apply different recovery rules for each status. In that case, each status should be treated as a separate partition to verify the exact behavior.

Conversely, if account types SUSPENDED and LOCKED are both rejected by the same rule, with the same response, and with no business differences needing verification, the team can consider a combined partition. The decision to merge must have a sound basis and be documented.

## 3. Process for Identifying Valid and Invalid Partitions

### Step 1: Identify Requirements and Data to Test

Read the requirements to determine:

- Which input fields or states affect behavior?
- What are the data types and allowed value domains?
- What are the requiredness conditions, limits, formats, and cross-field relationships?
- How must the system accept, reject, or handle each case?
- What observable outcomes can be verified?

If a requirement merely states "valid amount" without specifying unit, precision, or limits, log a clarification question. Do not invent rules to construct data partitions.

### Step 2: Identify the Data Domain

List the domain of values that can appear. This domain includes not only normal values, but also:

- Values within the allowed range.
- Values below or above the range.
- Empty, null, or omitted values.
- Wrong-type or malformed values.
- Special values such as zero, negative numbers, or whitespace-only strings.
- Disallowed states.
- Data combinations violating multi-field relationships.

Distinguish between non-existent values, null values, empty strings, and omitted fields in a request if the system processes them differently.

### Step 3: Divide the Domain into Behavioral Partitions

Identify valid conditions first, then identify the ways those conditions can be violated. For a numeric field, you can partition into positive, zero, negative, out-of-bounds, wrong precision, and wrong data type.

For a string field, you can partition by format, length, allowed characters, empty string, missing field, and duplicate value. For an enum field, each group of valid and invalid values must be based on the list supported by the system.

### Step 4: Check Completeness and Non-Overlap

A good set of partitions must cover the relevant input domain and enable clear classification of any value. Along one data dimension, ensure:

- **Completeness:** the partitions cover all values that can occur within the testing scope.
- **Non-overlap:** a value does not simultaneously belong to two mutually exclusive partitions, unless the team intentionally models independent condition dimensions.
- **Behavioral relevance:** each partition represents a processing path or rule that needs verification.
- **Traceable justification:** the partitioning criteria can be traced back to requirements or confirmed decisions.

If an input can violate multiple rules at once, clearly define how to classify it for testing purposes. You can design individual cases, each varying only one invalid factor, and then add combined cases when verifying error priority order.

### Step 5: Select Representative Values and Create Test Cases

Select one representative value for each partition. That value should be easy to understand, stable, and sufficiently far from boundaries if the objective is purely to test general partition behavior. Near-boundary values will be selected additionally using boundary value analysis.

Each test case needs preconditions, specific input data, actions, expected results, and links to the equivalence partition and source requirement.

### Step 6: Review and Update

Cross-check partitions with the business owner or development team when rules remain ambiguous. When requirements change, review affected partitions, representative values, and related test cases. Do not keep old partitions if new rules change behavior.

## 4. End-to-End Example: Testing a Money Transfer Transaction

Suppose the illustrative requirements for an internal money transfer system are confirmed as follows:

- Only an active account may initiate a transfer order.
- The transfer amount must be greater than 0.
- The amount is entered in currency units with at most two decimal places.
- The amount must not exceed the available balance of the source account.
- The destination account must exist and differ from the source account.
- The request must include the source account, destination account, and amount fields.

The rules and values below are for instructional illustration only. In real application, use the confirmed limits, formats, and responses of the specific system.

To analyze the amount field, suppose the active source account has an available balance of 1,000,000 currency units. We keep the account status and destination account valid in the amount-testing cases to isolate the factor under test.

To keep the partitions in the table below non-overlapping, use the following classification order for constructing the matrix: missing/null field; non-numeric value; number with more than two decimal places; number less than or equal to 0; number greater than available balance; and finally, valid number. This order only serves to assign each input to a single partition in the example. It does not assert that the system must return errors in that order. To test actual error priority order, design separate combined cases according to the confirmed contract.

### 4.1. Identifying Partitions for the Amount Field

| Partition ID | Value domain | Classification | Rationale |
|---|---|---|---|
| AMT-VALID | Greater than 0, not exceeding 1,000,000 currency units, and having at most two decimal places | Valid | Meets amount condition and available balance. |
| AMT-ZERO | Equal to 0 | Invalid | Violates the condition that amount must be greater than 0. |
| AMT-NEGATIVE | Less than 0 | Invalid | Negative amount. |
| AMT-OVER-BALANCE | Greater than 1,000,000 currency units and having at most two decimal places | Invalid | Exceeds available balance in the fixed context. |
| AMT-PRECISION | Has more than two decimal places, regardless of whether it exceeds balance | Invalid | Violates specified precision; classified prior to balance check in this matrix. |
| AMT-NON-NUMERIC | Cannot be interpreted as a number under accepted format | Invalid | Wrong type or format. |
| AMT-MISSING | Amount field is missing or null (if contract treats both identically) | Invalid | Missing required data; split into two partitions if responses differ. |

The partitions above are defined within the context of an available balance of 1,000,000 currency units. If the balance changes, the boundary of AMT-OVER-BALANCE also changes. Therefore, the test case must explicitly record the initial balance or reference a fixture ensuring that balance.

If a value both exceeds the balance and has too many decimal places, it violates two conditions. To verify each partition independently, design separate cases: one exceeding the balance with valid formatting; one with invalid precision while still within the balance. If the business specifies a message priority order when multiple errors occur simultaneously, add a combined case to verify that order.

### 4.2. Selecting Representative Values

The following values can be selected:

| Partition ID | Representative value | Expected result |
|---|---:|---|
| AMT-VALID | 250,000.50 currency units | Accepted at the amount validation step. |
| AMT-ZERO | 0 | Rejected because amount is not greater than 0. |
| AMT-NEGATIVE | -100 | Rejected because amount is negative. |
| AMT-OVER-BALANCE | 1,000,001 | Rejected because it exceeds available balance. |
| AMT-PRECISION | 100.123 | Rejected because it exceeds allowed precision. |
| AMT-NON-NUMERIC | "abc" | Rejected due to invalid amount format. |
| AMT-MISSING | Amount field omitted | Rejected due to missing required field. |

The representative values demonstrate that each partition has a testing purpose. Case AMT-VALID verifies that the system accepts data belonging to the valid partition; the remaining cases verify distinct rejection reasons. Specific outcomes such as error codes or messages must be obtained from the API contract or approved requirements.

### 4.3. Partitioning for Source Account Status

Account status is a separate data dimension. Do not merge it into the amount partitions because a valid amount can still be rejected due to account status.

| Partition ID | Account status | Classification | Behavior to verify |
|---|---|---|---|
| ACC-VALID | ACTIVE | Valid | Can proceed to check other transfer conditions. |
| ACC-LOCKED | LOCKED | Invalid | Reject transaction per account-lock rule. |
| ACC-CLOSED | CLOSED | Invalid | Reject transaction because account is closed. |
| ACC-PENDING | PENDING_VERIFICATION | Invalid in example | Reject if rules require completed verification. |

The LOCKED, CLOSED, and PENDING_VERIFICATION statuses are kept separate because business causes and behaviors may differ. If the actual system returns the exact same response and there are no differences needing verification, the team can document the rationale for merging them into one partition.

### 4.4. Partitioning for Destination Account

| Partition ID | Destination account data | Classification | Behavior to verify |
|---|---|---|---|
| DST-VALID | Account exists, is eligible to receive, and differs from source account | Valid | Transaction can continue processing. |
| DST-NOT-FOUND | Valid identifier format, but account does not exist | Invalid | Reject because destination account is not found. |
| DST-SAME | Destination account is the same as source account | Invalid | Reject self-transfer per example rule. |
| DST-FORMAT | Malformed identifier | Invalid | Reject input data. |
| DST-MISSING | Missing destination account identifier | Invalid | Reject due to missing required field. |

Per-field partitioning helps identify causes of invalid inputs. Afterward, the team needs to test cross-field relationships, such as requiring source and destination accounts to be different.

## 5. Designing Test Cases from Partitions

A basic test suite can use the same valid fixture for the source and destination accounts, then vary one data partition per case.

Suppose:

- Source account is ACC-SRC-01, ACTIVE status, available balance 1,000,000 currency units.
- Destination account is ACC-DST-01, existing and different from the source account.
- The request contains all required fields, except in the missing-field test case.

| Test case | Partition tested | Varied data | Expected result |
|---|---|---|---|
| TC-AMT-01 | AMT-VALID | Amount 250,000.50 currency units | Amount is accepted; transaction proceeds along the business flow. |
| TC-AMT-02 | AMT-ZERO | Amount 0 | Request is rejected because amount must be greater than 0. |
| TC-AMT-03 | AMT-NEGATIVE | Amount -100 | Request is rejected because amount is negative. |
| TC-AMT-04 | AMT-OVER-BALANCE | Amount 1,000,001 currency units | Request is rejected for exceeding available balance. |
| TC-AMT-05 | AMT-PRECISION | Amount 100.123 currency units | Request is rejected for having more than two decimal places. |
| TC-AMT-06 | AMT-NON-NUMERIC | Amount "abc" | Request is rejected due to invalid format. |
| TC-AMT-07 | AMT-MISSING | Omit amount field | Request is rejected due to missing required field. |
| TC-ACC-01 | ACC-LOCKED | Source account in LOCKED status; valid amount | Transaction is rejected per account status rule. |
| TC-ACC-02 | ACC-CLOSED | Source account in CLOSED status; valid amount | Transaction is rejected because account is closed. |
| TC-ACC-03 | ACC-PENDING | Source account in PENDING_VERIFICATION status; valid amount | Transaction is rejected because verification is incomplete. |
| TC-DST-01 | DST-NOT-FOUND | Destination account does not exist; valid amount and source | Transaction is rejected because destination account is not found. |
| TC-DST-02 | DST-SAME | Destination account matches source account | Transaction is rejected because transfer to same source account is disallowed. |
| TC-DST-03 | DST-FORMAT | Malformed destination account identifier; other fields valid | Transaction is rejected due to malformed identifier. |
| TC-DST-04 | DST-MISSING | Omit destination account field; other fields valid | Transaction is rejected due to missing required field. |

These cases vary one invalid factor at a time while keeping other conditions valid. That design helps pinpoint which partition triggers the rejection behavior. The valid case must be run to confirm the system handles standard data before evaluating rejection cases.

For a test case checking an invalid partition, the expected result should specify at least:

- Which rule caused the request or action to be rejected.
- Required error code, message, or response status if applicable.
- No unintended business side effects, such as balance not being deducted and no successful transfer record created.
- Traceability to the data partition and source requirement.

Do not invent specific error codes if the API contract has not specified them. When responses are unclear, log a clarification question and keep the expected result pending confirmation.

## 6. Partitioning by Data Type

Not all data is numeric. How partitions are identified varies by field type and rules.

### 6.1. Numbers and Value Ranges

For numeric fields, identify:

- Valid domain, e.g., greater than 0 and not exceeding a limit.
- Zero or negative values if they can occur.
- Below-limit and above-limit values.
- Precision, digit count, unit, and rounding rules.
- Non-numeric data, null, or omitted values.

For example, product quantity from 1 to 99 can be split into a valid partition 1–99, a below-range partition less than 1, and an above-range partition greater than 99. If the quantity must be an integer, decimal values should be treated as a separate data-type or precision violation partition.

### 6.2. Text Strings

For name or identifier fields, partitions can be based on:

- Valid string conforming to the allowed character set.
- Empty or whitespace-only string.
- String shorter than minimum length.
- String longer than maximum length.
- String containing disallowed characters.
- Malformed string.
- Missing or null field.
- Duplicate value if uniqueness is a rule.

If the system normalizes whitespace, letter case, or Unicode, determine which input forms are equivalent after normalization and which must be rejected.

### 6.3. Enums and Categories

For fields with a supported list of values, divide into:

- Defined value that is currently permitted for use.
- Defined value that is disallowed in the current state.
- Value not in the list.
- Missing or null field.

A value present in a technical enum is not necessarily business-valid in every state. For example, a shipping method may exist yet be unavailable in a specific delivery region. In that case, a separate partition is needed for the relationship between method and region.

### 6.4. Dates and Times

For dates, partitions can be based on:

- Valid date within the allowed range.
- Date before the start timestamp.
- Date after the end timestamp.
- Non-existent or malformed date.
- Past/future timestamp if the rule distinguishes them.
- Timestamp right on the effective boundary.
- Missing or null value.

Clarify time zone, format, whether endpoints are inclusive or exclusive, and daylight saving time handling if the system uses local time zones. A syntactically valid date string can still be business-invalid.

### 6.5. File Uploads

Common partitions include:

- Supported file type and size within limits.
- Unsupported format.
- File exceeding maximum size.
- Empty or unreadable file.
- File with mismatched extension and actual content.
- Missing file or request without an attached file.

If rules distinguish MIME type, extension, actual content, or size, design partitions for each condition. Do not treat simply renaming an extension as sufficient to represent all invalid file forms.

### 6.6. States and State Transitions

For objects with a lifecycle, valid states may depend on the action. An order in PENDING status may allow cancellation; a SHIPPED order may no longer allow cancellation under the same rule. Therefore, partitions should be defined by the **initial state and action** pair, not by state name alone.

Example:

| Initial state | Action | Partition per illustrative rule |
|---|---|---|
| PENDING | Cancel order | Valid if policy allows cancellation before processing. |
| CONFIRMED | Cancel order | Apply confirmed cancellation rule for this state. |
| SHIPPED | Cancel order | Invalid if order has been handed to shipping and can no longer be cancelled. |
| CANCELLED | Cancel order again | May be an accepted repeat operation or rejected depending on idempotency rules. |

This table illustrates how to analyze; not every system shares the same states or rules. When behavior depends on history or prior events, combine equivalence partitioning with state transition testing.

## 7. Partitioning for Multiple Fields and Dependent Conditions

In real systems, validity often depends on multiple fields. Partitioning each field in isolation without considering their relationships can cause the team to miss important partitions.

For example, a transfer amount that is individually valid may still be invalid when it exceeds available balance. A destination account that exists is invalid if it matches the source account. A shipping method is valid yet may not be supported for a specific address.

This can be handled in steps:

1. Partition each field independently to cover field format and value domain.
2. Identify cross-field constraints and dependent conditions.
3. Create partitions for relationships that alter behavior.
4. Select representative combinations, especially at high-risk intersections.
5. Add combined cases to check priority order when multiple invalid conditions occur together.

Do not generate the full Cartesian product of every partition if the number of combinations is huge and many combinations hold no testing value. Select combinations based on business rules, decision table techniques, or risk assessment.

### 7.1. Avoid Breaking Multiple Conditions in a Single Basic Case

If the objective is to verify the zero-amount partition, use an active source account, a valid destination account, and a complete request. If a locked source account and non-existent destination account are used at the same time, the system may return the first error according to its validation order; the test case then fails to prove how zero amount is handled.

### 7.2. Testing Multiple Concurrent Invalid Conditions

After each partition has been tested individually, combined cases can be created if needed to verify:

- The priority rule governing which error is returned first.
- Whether the system returns a list of errors for multiple fields or just a single error.
- That no data side effects occur when a request contains multiple errors.
- That error messages and codes are consistent with the confirmed contract.

This is a separate test objective. Do not use combined cases in place of cases testing each partition independently.

## 8. Distinguishing Equivalence Partitioning from Boundary Value Analysis

The two techniques are often used together but have different focuses.

| Technique | Focus | Example with quantity from 1 to 99 |
|---|---|---|
| Equivalence Partitioning | Divide domain into groups with shared behavior and pick representatives. | Valid partition 1–99; invalid partition < 1; invalid partition > 99. |
| Boundary Value Analysis | Test right around boundaries where defects frequently occur. | 0, 1, 2 and 98, 99, 100. |

Equivalence partitioning answers "which input groups need representation?". Boundary value analysis answers "which values near limits need extra testing?".

A valid partition can contain both boundary values and interior values. Choosing only 50 to represent the 1–99 partition leaves defects at the lower or upper limits untested. Therefore, after identifying partitions, inspect risky boundaries and supplement with corresponding boundary test cases.

For non-continuous partitions, such as allowed region codes A, C, and F, do not assume every value between them is valid. Partition according to the confirmed list and treat values outside the list as an invalid partition.

## 9. Choosing the Number of Representative Values

One representative value per partition is a common starting point, not a rigid rule. Additional values are needed when:

- The partition has multiple format variants that could fail differently.
- Values lie in different technical regions, such as integers, decimals, or very large numbers.
- Rounding, normalization, or encoding rules may produce different behaviors.
- Risk for a data region is significantly higher.
- The outcome depends on another condition not yet covered.
- Test evidence shows the assumption that all values in the partition are processed alike does not hold.

For example, a name field accepting Unicode may need representatives for Latin characters, accented characters, combining characters, and strings with spaces if those forms go through different processing steps. Do not merge them just because all are conceptually valid strings.

Conversely, there is no need to pick dozens of random values if they share the same partition, same conditions, and produce no behavioral difference. The goal is meaningful partition coverage, not inflating data volume.

## 10. Documenting Partitions and Traceability

Each partition should have an identifier, classification condition, validity status, representative example, source rule, and covering test cases.

A management table can include:

| Field | Meaning |
|---|---|
| Class ID | Unique code of the equivalence partition. |
| Input / condition | Field or condition being partitioned. |
| Partition rule | Condition determining whether a value belongs to the partition. |
| Validity | Valid or invalid. |
| Expected behavior | How the system must handle the partition. |
| Representative value | Concrete value chosen for testing. |
| Requirement reference | Source requirement or rule. |
| Test case IDs | Test cases covering the partition. |
| Risk / notes | Risks, assumptions, or items needing clarification. |

A traceability chain can be organized as follows:

**Requirement → Business rule → Equivalence class → Representative value → Test case → Execution result / Defect**

If a partition has no linked test case, it signals a coverage gap. If a test case cannot be traced back to any requirement or partition, review that case's purpose or add justification.

When requirements change, update partition conditions and identify affected test cases. For example, if the quantity limit changes from 99 to 199, both the valid partition and the over-limit partition change; representative values and boundary cases must be reviewed.

## 11. Common Errors

- **Lumping all bad data into one partition:** missing fields, wrong formats, out-of-range values, and invalid states may have different behaviors. Split partitions by the rule and outcome to be verified.
- **Partitioning solely by data type:** all strings are treated as one partition despite differing length, format, and uniqueness rules. Analyze by individual business conditions.
- **Ignoring null and missing fields:** the two cases may be handled differently. Clarify the request contract and create separate partitions when behavior differs.
- **Ignoring cross-field relationships:** each field is valid individually, yet the combination is invalid. Add partitions for cross-field constraints.
- **Unintentionally picking near-boundary representatives:** the case may inadvertently test a boundary instead of general partition behavior. Pick suitable representatives and design boundary cases separately.
- **Putting multiple errors into a single basic case:** the system returns the first error, failing to prove the remaining partitions. Test each partition individually before testing combinations.
- **Merging states with different behaviors:** states are all rejected yet differ in permissions, messages, or transition capability. Split partitions if behavior differs.
- **Failing to record partition rationale:** others cannot tell why a value is considered valid. Link back to requirements or confirmed decisions.
- **Treating one representative as proof for every case:** a passing test does not absolutely prove the whole partition if the equivalence assumption fails. Review partitions and add samples when risk or behavioral differences arise.

## 12. Pre-Handoff Checklist

Before moving the test suite into execution, check:

- Data domains and valid conditions are extracted from confirmed requirements.
- Valid and invalid partitions are clearly defined.
- Partitions cover the input domain to be tested and do not overlap unintentionally.
- Separate partitions reflect distinct behaviors or rejection reasons.
- Null, missing fields, empty values, wrong types, malformed formats, and special values have been considered.
- Multi-field relationships and dependent conditions have been reviewed.
- Each partition has at least one representative value or a clear reason if not yet tested.
- Critical boundaries are supplemented by boundary value analysis.
- Basic test cases isolate the partition under test.
- Expected results are justified and observable or measurable.
- Each partition and test case has a traceability link to the source requirement.
- Assumptions and unconfirmed questions are recorded separately, not treated as official criteria.

## 13. Practical Principles

Start from confirmed rules, define the data domain, divide into partitions with shared processing, and then select representative values for each partition. Test each partition individually to know precisely which condition causes the system to accept or reject the data. Afterward, add boundary values, cross-field combinations, and risk-based cases to increase coverage.

A good partitioning set gives the testing team clear justification for every test case: which partition is being verified, which rule determines behavior, which data represents it, and which outcomes must be observed. When partitions are traced and updated alongside requirements, test case design, execution, and maintenance become much more consistent.
