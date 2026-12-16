# Selecting Representatives for Each Partition and Justifying the Choice

## Objective

An input domain can contain a huge number of values, yet many of those values are processed by the system according to the same rule. Testing every single value is infeasible and typically does not yield proportional coverage gains. Equivalence Partitioning (EP) divides the input domain into groups in which values within the same group are expected to lead to similar behavior. The designer chooses one or several representative values for each partition, then explains why those values are sufficient to test the rule.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, equivalence partitioning turns requirements and business rules into test cases with clear inputs, expected results, and traceability. This technique reduces the amount of test data needed while maintaining meaningful coverage. Its quality depends on how partitions are defined, assumptions about equivalent behavior, and the rationale for selecting representatives; arbitrarily splitting data into a few groups by intuition will not yield a reliable design.

This lesson presents how to identify valid and invalid partitions, verify whether partitions cover the data domain and separate properly, select representative values, handle multiple interrelated inputs, combine with boundary value testing and risk-based prioritization, and document the justification so others can review and reproduce it.

## 1. What Is an Equivalence Partition?

An equivalence partition is a set of values or conditions that, according to a defined rule, the system is expected to process in the same way. Values within the same partition may differ in raw data yet do not alter the business branch or outcome being tested.

For example, if a rule allows users aged 18 to 65 to register, the age domain can be divided into three partitions:

| Partition | Value domain | Expected behavior |
|---|---|---|
| EQ-AGE-01 | Less than 18 | Reject registration because underage |
| EQ-AGE-02 | From 18 to 65, inclusive | Accept if other conditions are met |
| EQ-AGE-03 | Greater than 65 | Reject registration for exceeding age limit |

Instead of trying every age, 17, 35, and 66 can be selected as initial representatives for the three partitions. The value 35 lies inside the valid partition; 17 and 66 represent the two invalid partitions. Values right next to thresholds such as 18, 19, 64, and 65 will be examined further when designing boundary value tests.

### 1.1. Why Are Values in a Partition Considered Equivalent?

Equivalence does not mean the values are identical. It means the values are expected to traverse the same processing rule relevant to the test objective.

For example, if all valid postal codes are accepted under the same format rule, valid codes can belong to one partition. However, if some valid codes only apply to a special delivery zone, they may need to be split into another partition because the business outcome changes.

A partition is only sound when grounded in requirements, rules, contracts, or a business model. Do not group values solely because they share the same data type or format.

### 1.2. Valid and Invalid Partitions

For each input, it is normally necessary to identify both groups:

- **Valid partition:** values that satisfy the condition and can proceed with processing.
- **Invalid partition:** values that violate a rule or are disallowed in that context.

Invalid partitions can stem from different causes. For example, missing required field, wrong format, and exceeding length limit may all be rejected, yet the messages, error codes, or handling differ. When outcomes differ, split them into separate partitions.

## 2. Conditions for a High-Quality Set of Partitions

A good partitioning must satisfy two basic properties:

1. **Domain completeness (complete):** every value within the scope under consideration belongs to at least one partition.
2. **Non-overlap (disjoint):** a value does not simultaneously belong to multiple partitions within the same partitioning, unless the model permits independent classification dimensions and explicitly states so.

Beyond these two properties, each partition must have consistent expected behavior. A partitioning table can cover all data yet still be of poor quality if it lumps together cases with different outcomes.

### 2.1. Checking Completeness

Ask the question: "Is there any value in the input domain that has not been assigned to a partition?"

For an integer field, account for negative numbers, 0, the allowed range, values greater than the limit, and non-numeric data if the input can receive strings. For an optional field, distinguish between omitting the field, passing `null`, and passing an empty string if the contract handles them differently.

### 2.2. Checking Non-Overlap

Partition conditions must be written precisely. For example:

- Partition A: age less than 18.
- Partition B: age from 18 to 65, inclusive.
- Partition C: age greater than 65.

These three partitions do not overlap and cover integer values of age. If Partition A were written as "age not exceeding 18" and Partition B as "age 18 and above", the value 18 would belong to both partitions. In that case, the conditions must be corrected before selecting data.

### 2.3. Checking Behavioral Consistency

For each partition, specify:

- Does the system accept the input?
- Is there a dedicated processing branch or error code?
- Are messages different?
- Does data state change?
- Are there side effects or dependency calls?

If any point differs among values within the partition, consider splitting the partition. If the difference falls outside the current objective, record the scope and the reason it is not tested yet.

## 3. Process for Building Equivalence Partitions

### Step 1: Identify Inputs and Source Rules

Read acceptance criteria, business rules, and the feature contract. List inputs that can alter decisions or outcomes: data types, values, states, roles, timestamps, configuration, or data from dependencies.

Record the requirement ID and applicable version. Do not infer valid domains from the UI or existing data if the specification states otherwise.

### Step 2: Identify the Data Domain

For each input, describe the entire domain it can receive within testing scope. This domain may be:

- A numeric range or set of integers.
- An enum or state value set.
- Strings by format and length limits.
- Dates, times, or durations.
- Files by type, size, and content.
- Roles, permissions, or account statuses.
- Combinations of multiple fields or objects.

Do not ignore wrong-type data if the interface layer allows sending it. For example, an API expecting an integer may receive a string, decimal, or `null` value; these inputs must be partitioned according to the contract.

### Step 3: Divide by Rules That Change Behavior

Find the conditions that cause the system to switch between acceptance, rejection, warning, additional prompts, or alternate branches. Each region with the same projected behavior is a partition candidate.

Example for an order quantity field:

- Not an integer.
- Integer less than or equal to 0.
- Positive integer not exceeding available quantity.
- Positive integer exceeding available quantity.

Do not merge the last two partitions just because both are positive integers. One partition is accepted, while the other is rejected.

### Step 4: Separate Causes That Produce Different Outcomes

Two inputs that are both rejected may still need two separate partitions if the error code, message, state, or next action differs.

For example, `LOCKED` and `DELETED` accounts both cannot log in, yet the system may need to report account locked versus account not found according to policy. If expectations differ, keep them as separate partitions.

### Step 5: Assign Partition IDs and Describe Expectations

Assign a unique ID to each partition, stating exact conditions and expected behavior. Partition IDs help link representative values to test cases, outcomes, and source requirements.

### Step 6: Review the Partitioning

Cross-check partitions against the input domain to detect gaps, overlaps, and meaningless partitions. Ask someone with business knowledge to confirm edge cases with exceptions or dependent rules.

## 4. Selecting Representative Values for Each Partition

A representative value is concrete data chosen to test the expected behavior of a partition. A good representative must lie properly inside the partition, be easy to reproduce, and be capable of exposing defects in the rule under test.

### 4.1. Prefer Typical Values Inside the Partition

For a wide range partition, pick a value sufficiently far from the boundaries to represent normal behavior. For example, with ages 18 to 65, age 35 is a typical value. Choosing 18 as the sole representative may cause the test case to effectively test the boundary point as well, whereas the goal of EP is to verify the valid partition in general.

A typical value need not be the mathematical midpoint. Choose data that has business meaning and depends minimally on unrelated assumptions. For an enum partition, pick a representative state per the rule. For a valid string partition, pick a common string that still conforms to format and limits.

### 4.2. Pick Representatives Capable of Distinguishing Partitions

The value needs to make clear which partition is being tested. If a string is both malformed and exceeds length, when the test fails it is unclear which rule triggered. To test each partition individually, select data that violates only one condition at a time.

Example:

| Partition | Representative data | Rationale |
|---|---|---|
| Valid string | `user@example.com` | Valid format and within limits |
| Missing local part before `@` | `@example.com` | Isolates missing local-part error |
| Missing domain | `user@` | Isolates missing domain error |
| Missing `@` character | `user.example.com` | Isolates structural error |
| Exceeds maximum length | Structurally valid string longer than limit | Isolates length rule |

The examples above only illustrate how to partition. Actual email rules must follow chosen standards and product policy; do not assume every email address must follow a simple expression.

### 4.3. Use Multiple Representatives When a Partition Is Broad or High-Risk

EP typically starts with one representative per partition, yet using only a single value is not mandatory. Select multiple representatives when:

- The partition contains multiple data forms or significant variants.
- There is defect history in a sub-region.
- Certain values take different code paths despite the same final business result.
- The data carries high risk or major impact.
- Differences in encoding, locale, format, or data source need testing.

If the valid partition of a name string can include Latin characters, accented characters, spaces, and Unicode characters, a single ASCII value may not suffice to represent every processing path. You can keep one business partition while picking additional technical representatives for variants needing verification.

### 4.4. Avoid Choosing Noisy Representatives

Do not pick data violating multiple rules simultaneously when the goal is to test a specific partition. For example, to test "quantity exceeds stock", do not use the string `abc` because it also violates the data type. Use a positive integer greater than the available quantity.

Similarly, to test a locked account, other conditions such as password, verification code, and request data should be set to valid values if they are not the target of the test. This ensures the rejection reason matches the partition being tested.

## 5. Detailed Example: Partitioning an Order Quantity Field

Suppose the confirmed rules are:

- Quantity must be an integer.
- Quantity must be greater than 0.
- Quantity must not exceed available quantity at confirmation time.
- When a request is rejected, reserved quantity remains unchanged.

In this example, assume the contract returns the same kind of validation result for values that cannot represent an integer, including unconvertible strings and decimals. If the API specifies different error codes or messages for those two data forms, split them into separate partitions.

Suppose inventory currently has 12 available units. Equivalence partitions can be defined as follows:

| Partition ID | Input condition | Valid? | Expected behavior |
|---|---|---|---|
| EQ-QTY-01 | Value not representable as an integer, such as unconvertible string or decimal | No | Reject due to invalid quantity data |
| EQ-QTY-02 | Integer less than or equal to 0 | No | Reject because quantity must be positive |
| EQ-QTY-03 | Integer from 1 to 12 | Yes | Accept if other conditions are met |
| EQ-QTY-04 | Integer greater than 12 | No | Reject for exceeding available quantity |

### 5.1. Selecting Representatives

| Partition ID | Representative value | Selection rationale |
|---|---:|---|
| EQ-QTY-01 | String `abc` and number `5.5` | Two different input forms triggering the assumed rejection rule; split partitions if contract distinguishes them |
| EQ-QTY-02 | `0` | An integer that violates the positive condition |
| EQ-QTY-03 | `5` | A positive integer inside the available 1–12 domain |
| EQ-QTY-04 | `15` | A positive integer greater than available stock of 12 |

Representatives are chosen so each test case triggers one primary cause. If the API can receive `null` or empty strings, determine which partition they belong to or split into separate partitions if the contract specifies different responses.

### 5.2. Turning Representatives into Test Cases

**TC-QTY-01 — Reject values not representable as an integer**

- **Traceability:** EQ-QTY-01 and quantity typing rule.
- **Preconditions:** Warehouse has 12 available units; other data valid.
- **Data:** Run separate test cases with `quantity = "abc"`, then with `quantity = 5.5`; both are two representative data sets of the same partition under the example contract assumption.
- **Action:** Submit order request with quantity passed in the `quantity` field.
- **Expected result:** Request is rejected per data contract; reserved quantity remains unchanged.

**TC-QTY-02 — Accept quantity inside valid partition**

- **Traceability:** EQ-QTY-03 and rule for positive quantity not exceeding availability.
- **Preconditions:** Warehouse has 12 available units.
- **Data:** `quantity = 5`.
- **Action:** Submit request to order 5 units.
- **Expected result:** Request is accepted; reserved quantity increases by 5; available quantity drops to 7 per rule.

**TC-QTY-03 — Reject quantity exceeding availability**

- **Traceability:** EQ-QTY-04 and do-not-exceed-stock rule.
- **Preconditions:** Warehouse has 12 available units.
- **Data:** `quantity = 15`.
- **Action:** Submit request to order 15 units.
- **Expected result:** Request is rejected for exceeding availability; reserved and available quantities remain unchanged.

Specific outcomes regarding error codes or messages must be populated from the concrete contract. Examples do not invent error code names if the source documentation has not defined them.

## 6. Partitioning by Data Type

### 6.1. Numeric Fields and Value Ranges

Identify type, unit, allowed domain, and threshold conditions. Can partition into:

- Wrong type or unconvertible.
- Less than allowed domain.
- Within allowed domain.
- Greater than allowed domain.
- Special values such as 0, negative numbers, infinity, or NaN if the input format supports them.

Split partitions when causes or outcomes differ. For example, negative numbers and 0 may both be rejected yet carry different business meanings; if messages or handling differ, separate them.

### 6.2. Strings and Formats

For strings, consider:

- Missing field, `null`, empty string, and whitespace-only.
- Valid format and within allowed length.
- Invalid structure or missing required component.
- Too short or too long.
- Contains characters outside allowed set.
- Contains Unicode characters, diacritics, combining characters, or special whitespace.

Do not assume blank cases are equivalent by default. For an optional field, omitting the field may be accepted while an empty string is rejected; for a required field, both may be invalid yet still produce different responses.

### 6.3. Enums and States

For status fields, list defined values and out-of-list values. However, do not lump all known statuses into one partition if permissions or behaviors differ.

Example for login feature:

| Account status | Partition | Expected result |
|---|---|---|
| `ACTIVE` | Valid | Proceed to authenticate credentials |
| `LOCKED` | Invalid, locked | Reject per lock policy |
| `PENDING_VERIFICATION` | Unverified | Prompt to complete verification if rule specifies |
| `DELETED` | Deleted | Deny access per policy |
| Unsupported enum value | Invalid data | Reject per contract |

Each status can lead to a different result, so they should not be merged into a single "inactive" partition if the objective is to test authentication branches.

### 6.4. Dates and Times

For dates and times, partitions may include:

- Valid format and existent date.
- Malformed format.
- Non-existent date, e.g., day 31 of a 30-day month.
- Date before, during, or after the effective range.
- Timestamp right on the effective boundary.
- Timestamps with differing time zones or precisions.

If rules only allow scheduling in the future, there can be partitions for past dates, the current date in the specified time zone, and valid future dates. Determine which time zone defines "current" and which timestamp is used for the decision.

### 6.5. File Uploads

For files, partition by conditions that can affect the decision:

- Supported file type.
- Unsupported file type.
- Size within limit.
- Size exceeding limit.
- Empty file or unreadable content.
- Mismatched file extension and content type.
- Valid content or violating required structure.

Do not rely solely on filename extensions if the contract requires content inspection. A file named `.pdf` does not necessarily contain valid PDF data.

### 6.6. Roles and Access Control

Partition by role, owner, organization scope, or sharing relationship. For example, for viewing a profile:

- Owner has view permission.
- Member of the same organization granted shared permission.
- User outside scope has no permission.
- Unauthenticated account.
- Disabled account.

Do not merge "unauthenticated", "authenticated without permission", and "disabled account" if responses or handling workflows differ.

## 7. Multiple Inputs and Combinatorial Explosion Risk

A feature often has multiple input fields. Each field can be split into multiple partitions; taking the Cartesian product of all partitions can cause the number of combinations to grow very rapidly.

For example, an order request has three fields:

- Quantity: 4 partitions.
- Account status: 3 partitions.
- Shipping method: 3 partitions.

Testing every combination would produce 4 × 3 × 3 = 36 cases. Not every combination is valid or carries equal testing value.

### 7.1. Distinguish Independent and Dependent Partitions

First, check whether rules have cross-field dependencies. For example, a shipping method can only be selected when the address falls within the service area; order quantity must be compared against stock at confirmation time; account status dictates whether the user can submit a request.

If two fields are related, you cannot pick representatives independently and assume the combination is valid. Model dependent conditions or use a decision table to identify meaningful combinations.

### 7.2. Vary One Target Variable, Hold Remaining Variables Fixed

To test one partition of a specific field, it is usually best to hold other fields at valid, stable values. This helps isolate the cause.

For example, to test the "quantity exceeds availability" partition, use an active account and a valid shipping method. Do not simultaneously use a locked account because the system might reject before checking quantity.

### 7.3. When Is Combinatorial Testing Needed?

Test combinations when rules have dependent conditions, interactions across multiple fields, or risks arising from combinations. You can use:

- Decision tables for conditions leading to business branches.
- Pairwise or controlled combinatorial techniques when multiple factors interact without needing every combination.
- Risk-based testing to add high-impact combinations.
- State transition testing if results depend on prior state and event.

Combination-reduction techniques do not replace testing combinations mandated by requirements. Document which combinations were selected, which were excluded, and the rationale for the decision.

## 8. Distinguishing Equivalence Partitioning from Boundary Value Testing

EP and Boundary Value Analysis (BVA) complement each other yet have different goals.

- **EP:** selects representatives for regions with equivalent behavior.
- **BVA:** focuses on transition points between regions, where comparison or limit-handling bugs frequently appear.

For valid age domain 18 to 65:

| Technique | Example values | Purpose |
|---|---|---|
| EP lower partition | 17 | Represents partition less than 18 |
| EP valid partition | 35 | Represents partition from 18 to 65 |
| EP upper partition | 66 | Represents partition greater than 65 |
| BVA around lower boundary | 17, 18, 19 | Test transition from invalid to valid |
| BVA around upper boundary | 64, 65, 66 | Test transition from valid to invalid |

Do not call every representative value a boundary value. Choosing only 35 to represent the valid partition does not prove the system handles age 18 or 65 properly. Boundaries must be tested separately when risk or rules require.

### 8.1. Discrete Partitions and Partitions Without a Midpoint

Some partitions contain only one value or a few discrete values. For example, enums `PENDING`, `APPROVED`, `REJECTED` have no "midpoint" in a numeric sense. Selecting a representative means choosing a concrete state of the partition and verifying the exact behavior.

For narrow integer domains such as allowing only quantities 1 to 2, both valid values may need testing if each represents a different behavior or limit. Do not mechanically apply a "one partition, one test" rule.

## 9. Justifying Representative Selection

A good design not only lists data, but also records why that value was chosen. The rationale helps reviewers assess whether the partition is sound, whether the representative sits in the right domain, and what gaps remain untested.

Each representative should have the following information:

| Field | Content to record |
|---|---|
| Requirement / Rule ID | Confirmed source rule ID |
| Input field | Input field or variable |
| Equivalence class ID | Unique partition ID |
| Partition condition | Exact value domain or condition |
| Expected behavior | Expected behavior of the entire partition |
| Representative value | Concrete value selected |
| Selection rationale | Why the value lies in the partition and fits the objective |
| Other values to test | Boundaries, technical variants, or risk cases |
| Risk / priority | Severity of impact if partition is mishandled |

### 9.1. Example Representative Justification Table

| Partition | Domain | Representative | Rationale | Additional tests |
|---|---|---|---|---|
| EQ-AGE-01 | Age less than 18 | 17 | Type-valid integer belonging to the underage partition | BVA: 0, 17, 18 |
| EQ-AGE-02 | 18–65 | 35 | Lies deep within the accepted domain | BVA: 18, 19, 64, 65 |
| EQ-AGE-03 | Age greater than 65 | 66 | Type-valid integer exceeding the limit | BVA: 65, 66, 67 |

Rationales should not merely say "picked randomly" or "common value." Explain the relationship between the data and the rule being verified.

### 9.2. Document Assumptions Explicitly

If a partition relies on an assumption such as "all valid strings are processed identically", record the assumption and confirm it with the requirement owner. Until confirmed, do not consider the partition complete.

For example, a country code may have a valid format yet different support levels by region. If the system applies different rules per region, the "valid country code" partition is too broad and needs to be split.

## 10. Design Template from Partition to Test Case

A test case can use the following structure:

| Field | Content |
|---|---|
| Test Case ID | Unique ID |
| Requirement ID | Acceptance criteria or source rule |
| Class ID | Equivalence partition represented |
| Objective | Behavior to verify |
| Preconditions | Related state and data |
| Representative data | Specific value and supporting fields |
| Action | Triggering operation or event |
| Expected result | Response, state, and related effects |
| Selection rationale | Why data represents this partition |
| Evidence | Where actual results are collected |

Example with quantity field:

**TC-QTY-02 — Accept quantity inside valid partition**

- **Requirement:** BR-QTY-01 — quantity is a positive integer and does not exceed availability.
- **Class:** EQ-QTY-03 — integer from 1 to available quantity.
- **Representative:** 5, with initial available quantity of 12.
- **Rationale:** 5 lies inside the valid partition, does not coincide with boundary points, and does not trigger other rejection conditions.
- **Preconditions:** Active account; SKU has 12 available units; no concurrent transactions altering stock.
- **Action:** Submit request to order 5 units.
- **Expected result:** Request is accepted; reserved quantity increases by 5; available quantity becomes 7; inventory invariant is maintained.
- **Evidence:** Request ID, response, and before/after inventory state.

If you need to separately test the "quantity exceeds availability" partition, use another test case with a positive integer greater than 12, while keeping other fields valid.

## 11. Prioritizing Representatives by Risk

One partition may carry higher impact than another. When it is not possible to test every variant, prioritize partitions with:

- Severe consequences if mishandled, such as monetary amounts, access permissions, data, or transactions.
- High probability of occurring in actual usage.
- Complex or frequently changing logic.
- Defect history or user feedback indicating issues.
- Many dependencies or dependent states.
- Difficulty detecting or recovering when an error occurs.

For example, for order quantity, both the valid partition and the over-availability partition are important. However, if the system has a history of duplicate ordering bugs during concurrent submissions, add representatives and test conditions for repeated requests or inventory contention. That is a risk-based addition, not a change to the original partition definition.

Do not use risk scores to skip mandatory requirements. If a contract or policy requires testing a specific partition, that partition must still have an appropriate test case.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Partitioning by data type instead of behavior | Values in the same partition may traverse different branches | Base on rules and expected behavior |
| Overlapping partitions or gaps | Unclear which partition a value belongs to | Write conditions using clear operators and bounds; review entire domain |
| Lumping all invalid inputs | Missing different error messages or handling | Split by distinct causes and outcomes |
| Picking a representative outside the partition | Test case does not test the labeled partition | Verify each value against partition conditions |
| Picking a boundary value as sole representative for a broad partition | Fails to test typical interior partition behavior | Use interior values for EP and add BVA separately |
| Picking data violating multiple rules simultaneously | Cannot isolate the root cause | Keep other fields valid when testing one partition |
| Assuming one representative is always enough | Misses technical variants or sub-risks | Pick more representatives when partition is broad, complex, or has defect history |
| Partitioning each field independently despite dependencies | Produces invalid combinations or misses interaction branches | Use decision tables and model dependent conditions |
| Failing to justify the choice | Hard to review and maintain test data | Record partition domain, expected behavior, and representative rationale |
| Treating EP as a replacement for BVA | Misses defects at transition points | Combine both techniques according to objective |

## 13. Checklist Before Finalizing Equivalence Partitioning

- [ ] Source requirements and applicable input domain identified.
- [ ] Partitions divided by expected behavior, not merely by data type.
- [ ] Each partition has clear conditions and an identifier.
- [ ] Partitions cover the considered domain without overlapping.
- [ ] Partitions have consistent expected behavior.
- [ ] Different rejection causes are separated when outcomes differ.
- [ ] Representative value lies inside the correct partition.
- [ ] Selected value isolates the objective and avoids violating unrelated rules.
- [ ] Rationale for selecting each representative is documented.
- [ ] Broad or high-risk partitions have additional representatives when needed.
- [ ] Dependent input fields are examined using meaningful combinations.
- [ ] Boundary values are supplemented via BVA when thresholds or transition points exist.
- [ ] Each test case links to requirements, partitions, and expected results.
- [ ] Assumptions, exceptions, and testing gaps are documented.

Equivalence partitioning is useful when each partition reflects genuinely consistent behavior and representative values are chosen on sound grounds. Recording partition domains, expected results, and selection rationale helps the team know what test cases cover, what needs extra testing, and why a data set is considered sufficient for the current objective.
