# Why Defects Often Appear Near Data Domain Limits

Software defects often cluster at points where system handling changes: the minimum or maximum allowed value, a threshold that triggers a rule, an expiration time, a limit on the number of elements, or the transition point from one data class to another. These points are collectively called **boundary values** or boundaries of the data domain.

Across most of a data domain, a system can apply the same rule. As an input approaches a boundary, a comparison condition, conversion, index calculation, or accept/reject decision must distinguish between the two sides. Even a small discrepancy—such as using `>` instead of `>=`, counting one element too many, or rounding before comparing—can produce an incorrect result.

Boundary value analysis is a test design technique focused on those transition points. It helps find defects with a reasonable number of tests, though it does not guarantee that all defects lie at boundaries. Testers still need to combine equivalence partitioning, decision tables, state models, and risk assessment to cover important behaviors.

After this lesson, learners will be able to:

- Explain why limits and transition points are prone to defects.
- Identify lower boundaries, upper boundaries, internal boundaries, and boundaries of non-numeric domains.
- Select values immediately below, at, and immediately above a boundary according to the data's precision.
- Distinguish off-by-one errors, comparison operator mistakes, indexing errors, and representation errors.
- Design test cases with clear preconditions, data, expected results, and evidence.
- Combine boundary testing with other techniques when multiple conditions or data dimensions exist.

## 1. Data Domains and Boundary Values

A data domain is the set of values that a field, parameter, or state can take. This domain can be defined by data type, business requirements, API contracts, configuration, or platform limits.

Examples:

- Accepted age is from 18 to 65.
- Product quantity in an order is from 1 to 99.
- Uploaded files must not exceed 10 MB.
- A verification code is valid for only 5 minutes.
- A page displays at most 50 records.
- An API allows 100 requests within a time window.

A **boundary value** is a value located at or near where the processing rule changes. For an integer domain from 1 to 10, the two outer boundaries are 1 and 10. Adjacent values of interest include 0, 1, 2, 9, 10, and 11.

### 1.1. Domain Boundaries and Rule Thresholds

Not every boundary is a valid limit of a data field. A system may accept amounts from 0 to 10,000,000 VND, yet apply a discount when the amount reaches 1,000,000 VND. In that case:

- 0 and 10,000,000 are data domain boundaries.
- 1,000,000 is an internal threshold that changes business behavior.

Both types need testing. Checking only data-type limits while skipping business thresholds may cause the team to miss policy-application defects.

### 1.2. Inclusive and Exclusive Boundaries

A value range can include or exclude its boundary points:

| Rule | Mathematical notation | Meaning at the boundary |
|---|---|---|
| From 1 to 10, inclusive on both ends | \([1,10]\) | 1 and 10 are valid |
| Greater than 1 and less than 10 | \((1,10)\) | 1 and 10 are invalid |
| From 1 to under 10 | \([1,10)\) | 1 is valid, 10 is invalid |
| Greater than 1 up to 10 | \((1,10]\) | 1 is invalid, 10 is valid |

Notation is only helpful once the requirement clearly specifies inclusivity. If wording only says "over 18 years old" or "at most 10 times", clarify whether a value equal to the threshold is accepted before finalizing the expected result.

### 1.3. Lower, Upper, and Internal Boundaries

- **Lower boundary:** the minimum accepted value, such as a minimum quantity of 1.
- **Upper boundary:** the maximum accepted value, such as a maximum of 50 records.
- **Internal boundary:** a threshold inside the valid domain where behavior branches, such as a discount starting at 1,000,000 VND.
- **State transition boundary:** a point in time or an event that moves an object from one state to another, such as when a verification code expires.
- **Capacity boundary:** the point at which the system no longer has enough resources or stops accepting additional work, such as maximum connections.

A single field can have multiple boundaries. For example, product quantity may have a minimum limit, a maximum limit, a wholesale pricing threshold, and a special-shipping threshold.

## 2. Why Do Defects Frequently Appear Near Boundaries?

Boundaries are where a system must distinguish closely similar cases that may have different outcomes. This is a concentration point for error-prone decisions and calculations.

### 2.1. Branching Conditions Easily Use the Wrong Comparison Operator

Suppose the rule is "orders from 1,000,000 VND receive a discount." The correct condition must also accept the value equal to the threshold, for example `total >= 1000000`.

If a developer writes `total > 1000000`, an order of exactly 1,000,000 VND is handled incorrectly. Values significantly lower or higher still produce the right result, so tests using only typical data easily miss the defect.

Common errors include:

- Using `>` instead of `>=`, or `<` instead of `<=`.
- Reversing a comparison sign in one processing branch.
- Checking a variable before rounding when the rule requires checking after rounding, or vice versa.
- Using an outdated threshold in one of several branches.

### 2.2. Off-by-One Errors

Off-by-one errors appear when counting, slicing strings, iterating over lists, or computing ranges. For example, a list with 10 elements is indexed from 0 to 9. A loop running up to `i <= 10` can access out of bounds; a loop running `i < 9` misses the last element.

Similar defects happen with:

- Maximum string length.
- Page numbers and page sizes.
- Retry counts.
- Date ranges that include either the start date or end date.
- Number of records fetched from a database.

Testing in the middle of the domain may fail to trigger the defective branch. Testing at the minimum, maximum, and immediately adjacent to the limit is usually much more effective at exposing it.

### 2.3. Boundaries That Change the Processing Class

A value may follow rule A below a threshold and rule B above it. If the boundary is defined incorrectly, a class of data is routed into the wrong branch.

For example, shipping fees might change when weight reaches 2 kg. Testing 1 kg and 5 kg may both pass without revealing whether the system handles 1.99 kg, 2 kg, and 2.01 kg properly.

### 2.4. Representation and Precision Can Alter Results

The value a user sees may differ from the value the program actually stores or compares. Floating-point numbers have representation error; timestamps have second or millisecond precision; monetary amounts have rounding rules; text data has multiple Unicode representations.

If the system rounds before checking a threshold when the rule requires checking the original value, the outcome can flip at the boundary. If a field stores money as a binary floating-point number, seemingly exact decimal values may be represented only approximately.

Integer types also have representation limits. If a counter is already at the maximum value of its numeric type and is incremented further, it may overflow, wrap around to a negative value, or raise an error depending on the language and implementation. For counters, IDs, or size multiplications, check both data-type limits and business limits; these two limits may differ.

### 2.5. Validation Layers May Be Inconsistent

The UI might allow a value that the API rejects; the API might accept it while the database fails to store it; one service might check limits in bytes while another checks in characters. Such discrepancies often surface only at values right near the limit.

For example, the UI allows names up to 50 characters, but a downstream service limits names to 50 UTF-8 bytes. A name containing multi-byte characters can pass the UI and then fail during persistence.

### 2.6. Resources and Capacity Have Saturation Points

A system may operate normally while connections, requests, files, or records remain below a limit. Upon hitting the limit, the system must reject, queue, paginate, or apply a fallback mechanism. If logic at the saturation point is flawed, data loss, hangs, or limit overruns can occur.

Therefore, capacity testing must observe behavior both at the threshold and immediately after reaching it, including recovery once resources are released.

## 3. Types of Boundaries to Identify

| Boundary type | Example | Potential defects |
|---|---|---|
| Integer | Quantity from 1 to 99 | Off-by-one, wrong min/max condition |
| Decimal | Score from 0 to 10, exact to 2 decimal places | Wrong rounding, unstable floating-point comparison |
| Currency | Free shipping from 500,000 VND | Wrong unit, wrong order of discount and rounding |
| Text length | Name max 50 characters | Counting bytes instead of characters, truncating final character |
| File size | Max 10 MiB | Confusing MB with MiB, miscalculating overhead |
| Date and time | Code expires at time T | Wrong timezone, wrong comparison operator, clock skew |
| Element count | Max 100 records per page | Missing or duplicate element at end of page |
| Rate | 100 requests in 60 seconds | Miscounting window, resetting counter at wrong time |
| Resource capacity | Max 20 concurrent connections | Exceeding limit, failing to release resources |
| State | Cancel allowed only before start time | Allowing invalid operation right at state transition time |

Before creating tests, determine the exact unit and measurement method. "50 characters", "10 MB", or "within 5 minutes" is not specific enough if the contract does not state how it is calculated.

## 4. Selecting Values for Boundary Testing

### 4.1. Three-Value Technique

For an integer boundary `B`, the commonly used value set is:

- `B - 1`: immediately below the boundary.
- `B`: right at the boundary.
- `B + 1`: immediately above the boundary.

For example, valid quantity from 1 to 10:

| Boundary | Value | Expectation |
|---|---:|---|
| Below lower boundary | 0 | Reject |
| Lower boundary | 1 | Accept |
| Above lower boundary | 2 | Accept |
| Below upper boundary | 9 | Accept |
| Upper boundary | 10 | Accept |
| Above upper boundary | 11 | Reject |

This is the three-value approach for each boundary. It tests both sides and the transition point itself. For some problems, two-value testing—checking only immediately inside and immediately outside the boundary—may be used to reduce test count, though it can miss defects that appear only on the remaining adjacent side.

### 4.2. Boundary Values for Floating-Point Numbers and Continuous Domains

For real numbers, there is not always a simple "next" value. Use the precision that the system actually accepts or stores. For example, if currency input is rounded to 1 VND, you can test `B - 1`, `B`, `B + 1` VND. If input is accepted to 2 decimal places, use `B - 0.01`, `B`, `B + 0.01`.

Do not choose an arbitrary epsilon that is too small relative to input precision. That value may be rounded to exactly `B` before processing, causing the test to fail to exercise the intended side.

### 4.3. Out-of-Domain Boundary Testing (Robustness)

In addition to valid values near the boundary, test invalid values immediately outside the domain to verify the system rejects safely.

For a valid range from 1 to 10, values 0 and 11 must be rejected. Expected results should include:

- Appropriate error response or message.
- No invalid data persisted.
- No unintended side effects created.
- Previous state preserved if the operation is rejected.

Verifying safe rejection is just as important as verifying acceptance right at the boundary. An API that returns an error yet still writes out-of-bounds data is still a defect.

### 4.4. Boundaries Across Multiple Thresholds in the Same Domain

A domain may contain multiple thresholds. For example, an evaluation score from 0 to 100 has tiers:

- Below 50: fail.
- From 50 to below 80: pass.
- 80 and above: distinction.

Test around each internal threshold: 49, 50, 51 and 79, 80, 81; also test the domain boundaries 0 and 100 along with out-of-domain values. Do not test only 0 and 100 because classification transitions lie in between.

## 5. Test Design Examples by Data Type

### 5.1. Monetary Thresholds

Illustrative rule: orders with eligible item value from 500,000 VND receive free shipping; below the threshold, a 30,000 VND fee applies.

| ID | Eligible value | Expected result | Selection rationale |
|---|---:|---|---|
| TC-SHIP-001 | 499,999 VND | Shipping fee 30,000 VND | Immediately below threshold |
| TC-SHIP-002 | 500,000 VND | Shipping fee 0 VND | Right at inclusive threshold |
| TC-SHIP-003 | 500,001 VND | Shipping fee 0 VND | Immediately above threshold |

If the system includes discounts, taxes, or other fees, clearly specify which value is used to evaluate the threshold. Do not use "invoice total" as test input if the requirement refers only to eligible item subtotal.

### 5.2. String Length

Illustrative rule: display name is 1 to 50 characters long according to the character-counting method defined by the product.

| ID | Length per rule | Expected result |
|---|---:|---|
| TC-NAME-001 | 0 | Reject as empty |
| TC-NAME-002 | 1 | Accept |
| TC-NAME-003 | 2 | Accept |
| TC-NAME-004 | 49 | Accept |
| TC-NAME-005 | 50 | Accept |
| TC-NAME-006 | 51 | Reject or show limit-exceeded message |

With Unicode text, determine whether "character" is counted by bytes, code points, or grapheme clusters (visible characters). An accented letter can be represented as a precomposed character or a base character with a combining mark. An emoji can also consist of multiple code points. Tests should use data representative of real user input and the storage contract.

### 5.3. Expiration and Date/Time

Illustrative rule: a verification code is valid when the current time is less than `expiresAt`; at or after `expiresAt`, the code expires.

| ID | Verification timestamp | Expected result |
|---|---|---|
| TC-OTP-001 | `expiresAt - 1 second` | Code still valid |
| TC-OTP-002 | `expiresAt` | Code expired |
| TC-OTP-003 | `expiresAt + 1 second` | Code expired |

If the system stores time to the millisecond, use `T - 1 ms`, `T`, and `T + 1 ms`. Fix the clock in tests, specify the timezone, and avoid depending on wall-clock execution time. Also test timezone transition dates or daylight saving time changes if the system operates in regions subject to those rules.

### 5.4. File Size

Illustrative rule: the API accepts files up to 10 MiB, where the limit applies to the file content size rather than the entire multipart request.

| ID | Content size | Expected result |
|---|---:|---|
| TC-FILE-001 | 10 MiB − 1 byte | Accept |
| TC-FILE-002 | 10 MiB | Accept |
| TC-FILE-003 | 10 MiB + 1 byte | Reject with limit-exceeded error |

Clarify whether MB (1,000,000 bytes) or MiB (1,048,576 bytes) is used, whether the limit applies to content or the whole request, and whether the system decompresses files before checking. If multiple layers have different limits, test the path through all layers.

### 5.5. Pagination and Element Indexing

Illustrative rule: each page returns at most 50 records; page numbering starts at 1.

Cases to check:

- First page with exactly 1 record.
- Page with exactly 50 records.
- Datasets with 49, 50, 51, and 100 records.
- Last page with fewer than 50 records.
- Last page with exactly 50 records.
- Requesting page 0, a negative page, or a page beyond the last page.
- Page size equal to 0, 1, 50, and 51 if the API allows this parameter.

Verify there are no duplicates or missing records across pages. If data changes during pagination, determine whether the contract requires a consistent snapshot before evaluating results.

### 5.6. Request Rate Limits

Illustrative rule: a user is allowed to send at most 100 requests in a 60-second window.

- 99th request: accepted.
- 100th request: accepted.
- 101st request within the same window: rate-limited per contract.
- After the window refreshes: request count resets per policy.

Determine whether the window is sliding or fixed, the start time, the timezone or clock used for calculation, and how concurrent requests are handled. A test sending 101 requests spread over several minutes does not verify a limit of 100 requests in 60 seconds.

### 5.7. Concurrent Connections or Tasks

Illustrative rule: the service accepts at most 20 concurrently running tasks.

| Running tasks | New action | Expected result |
|---:|---|---|
| 19 | Submit 1 more task | Accept; total running tasks is 20 |
| 20 | Submit 1 more task | Reject or queue per contract; do not exceed limit |
| 21 | Check state after limit-exceeded error | No 21 tasks running concurrently if the limit is 20 |

In addition to sequential checks, test two nearly simultaneous requests when only one slot remains. The expected result is that at most one request claims the last slot. After a task finishes, verify that the slot is released and a new request can be accepted. Observe the actual number of running tasks, not just the response code, because two requests might both receive success responses while the system has exceeded the limit.

## 6. Combining Boundary Values with Equivalence Partitioning

Equivalence partitioning divides a domain into groups handled identically. Boundary value analysis focuses on transition points between those groups. The two techniques complement each other.

For example, an age classification system:

| Partition | Domain | Behavior |
|---|---|---|
| Invalid below domain | Age less than 0 | Reject |
| Underage | 0 to 17 | Disallow registration |
| Eligible age | 18 to 65 | Allow registration |
| Above upper limit | Greater than 65 | Reject per illustrative policy |

Partitioning tells us to pick at least one representative value per partition. Boundary analysis adds values 17, 18, 19 and 64, 65, 66 to test transitions. Values -1, 0, and 1 can be added if the input domain needs verification.

It is unnecessary to test every value in a partition if the processing rule is uniform and there is no special risk. However, when multiple conditions or interdependent data exist, consider decision tables or combinatorial techniques.

## 7. When Multiple Variables Have Boundaries

A feature can have multiple input fields, each with its own boundaries. Testing every combination causes test counts to grow rapidly.

For example, a ticket-booking feature has three variables:

- Age: below 18, exactly 18, above 18.
- Ticket quantity: below 1, exactly 1, maximum, above maximum.
- Booking time: before deadline, at deadline, after deadline.

It is not necessary to run the full Cartesian product of all values. You can:

1. Test each boundary independently while keeping other variables at nominal values.
2. Use decision tables if conditions jointly determine an action.
3. Use pairwise testing when multiple factors combine and two-way interaction defects are likely.
4. Add higher-order combinations for cases with severe consequences or defect history.
5. Check constraints that make certain combinations impossible.

If two boundaries can interact directly, test them together. For example, an order value just below a threshold combined with a maximum discount code may expose a calculation defect distinct from each boundary individually.

## 8. Designing Conclusive Boundary Test Cases

A boundary test case must clearly state which boundary the value is placed near, why that value was chosen, and what outcome proves correct behavior.

Recommended components:

- **ID and objective:** describes the rule or defect it can detect.
- **Boundary under test:** limit name, value, and unit.
- **Preconditions:** state, related data, and configuration.
- **Input:** specific value, including precision.
- **Execution steps:** actions that produce the test condition.
- **Expected result:** response, state, persisted data, and side effects.
- **Evidence:** API response, records, logs, or observable state.

Example:

| Attribute | Content |
|---|---|
| ID | TC-SHIP-002 |
| Objective | Verify an order right at the threshold receives free shipping |
| Boundary | 500,000 VND threshold, inclusive |
| Preconditions | Valid order, no other taxes or fees in this example |
| Input | Eligible value of exactly 500,000 VND |
| Execution steps | Send shipping fee calculation request |
| Expected result | Shipping fee equals 0 VND; eligible value recorded as 500,000 VND |
| Evidence | Fee calculation response and order record after processing |

If the operation is rejected, verify that the system does not save invalid values or perform side effects. If the operation is accepted, verify the actual outcome matches the rule rather than relying solely on a success HTTP status code.

## 9. Common Mistakes in Boundary Testing

**Testing only maximum and minimum values.** Internal thresholds can also change behavior. Look for every rule transition point, not just data-type limits.

**Testing only right at the boundary.** Defects can lie on the side immediately before or after. Use adjacent values matching the precision.

**Not specifying units.** MB and MiB, seconds and milliseconds, characters and bytes are different units. State the measurement method explicitly in requirements and tests.

**Using an arbitrary epsilon.** A value that is too small may be rounded or normalized before checking. Choose the adjacent step according to input and storage precision.

**Checking only error messages.** A rejected request might still write data or deduct funds. Check both state and side effects.

**Ignoring time boundaries.** Using a real clock can make tests flaky. Fix the time and specify precision and timezone.

**Assuming all defects are at boundaries.** Boundaries are high-risk areas, not the entire defect space. Logic, integration, security, state, and other equivalence partitions still require testing.

**Not updating tests when rules change.** Boundary values depend on the active rule. When thresholds or calculation logic change, perform impact analysis and update confirmed expected results.

## 10. Boundary Value Review Checklist

Before finalizing test design, verify:

- Have valid domains and rule sources been identified?
- Have lower boundaries, upper boundaries, and internal thresholds been distinguished?
- Is it known whether boundaries include or exclude the equality value?
- Have values immediately below, at, and immediately above boundaries been selected?
- Have data units and precision been specified?
- Have out-of-domain values and safe rejection behavior been tested?
- Have multiple processing layers such as UI, API, service, and database been considered?
- Have time, state, and concurrency boundaries been considered where relevant?
- Has boundary testing been combined with equivalence partitioning or decision tables where needed?
- Are expected results and evidence sufficient to draw conclusions?
- Have unconfirmed assumptions been documented?

## 11. Self-Check Knowledge Questions

1. An integer field allows values from 1 to 20, inclusive on both ends. Select the three-point test value set for both boundaries.
2. A discount rule applies when an order reaches 1,000,000 VND. Why is testing only 900,000 and 1,100,000 VND insufficient?
3. An API limits files to 10 MiB. What information must be clarified before creating tests near the limit?
4. A code expires at `expiresAt`. If the rule states the code is already expired at that time, which comparison condition is appropriate and which timestamps should be tested?
5. Why is verifying that the UI accepts a 50-character string insufficient to prove the data will be saved successfully?
6. When multiple fields have boundaries, how can you reduce test count while retaining high-risk cases?

**Suggested answers:**

1. For lower boundary 1, test 0, 1, 2; for upper boundary 20, test 19, 20, 21.
2. Those two values only test two partitions far from the threshold; they do not check the comparison operator or behavior at exactly 1,000,000 VND. Test 999,999, 1,000,000, and 1,000,001 VND if the unit is whole VND.
3. Clarify MiB vs. MB, whether the limit applies to file content or the entire request, measurement after decompression, and limits at intermediate layers.
4. The appropriate expiration condition is `now >= expiresAt`; test immediately before, right at, and immediately after the timestamp according to clock precision.
5. The UI and storage service may count differently, such as characters versus UTF-8 bytes; test the same data across the entire path.
6. Test each boundary independently, use decision tables or pairwise testing for interactions, and add higher-order combinations based on risk.

## 12. Key Takeaways on Boundary Values

- Defects easily emerge where rules, data classes, or states transition.
- Boundaries can be domain limits, business thresholds, timestamps, counts, or resource capacities.
- For numeric boundaries, test immediately below, right at, and immediately above according to actual precision.
- Common defects include wrong comparison operators, off-by-one errors, wrong units, rounding issues, and inconsistency across layers.
- Test both acceptance right at the boundary and safe rejection outside the boundary.
- Combine boundary value analysis with equivalence partitioning, decision tables, and risk-based testing for meaningful coverage.
