# Selecting Values Immediately Below, At, and Immediately Above the Boundary

Boundary Value Analysis (*BVA*) focuses on points where system behavior can change as an input moves from one domain to another. Rather than picking only arbitrary values inside valid or invalid partitions, testers pick values right at the border: **immediately below, right at, and immediately above the boundary**.

Defects commonly appear in limit comparisons, rounding, endpoint inclusion or exclusion conditions, capacity limits, and unit conversions. For instance, a requirement allowing 1 to 10 tickets may be misimplemented as `quantity < 10`, rejecting 10; or as `quantity >= 0`, accepting 0. Values near boundaries help catch these discrepancies.

In test design, BVA complements equivalence partitioning: partitioning identifies behavioral groups, while BVA targets transition points between those groups. This lesson guides how to determine boundaries, select data at all three positions, handle different data types, and turn selected values into test cases with clear expected results.

## 1. What Is a Boundary and Why Test It?

A *boundary* is a value or transition point where processing rules change. A boundary can be:

- Minimum or maximum limit of a field, such as quantity from 1 to 10.
- Business threshold, such as orders from 300,000 VND receiving a promotion.
- Transition point between tiers, such as shipping fees changing when weight exceeds 5 kg.
- Time boundary, such as a promo code expiring on a specific date or timestamp.
- Structural limit, such as strings up to 40 characters or lists up to 100 items.
- Resource limit, such as file size, connection count, or requests within a time window.

Boundaries matter because processing code relies on comparisons like `<`, `<=`, `>`, `>=`, type casts, and rounding. Even a slight operator difference changes the outcome right at the border.

For example, a requirement states: the number of participants in a booking must be an integer from 1 to 8, inclusive on both endpoints. The valid domain is:

\[
1 \le guest\_count \le 8
\]

With integers, the values bordering both ends of the domain are:

| Position | Value | Expected result |
|---|---:|---|
| Immediately below lower boundary | 0 | Reject |
| Right at lower boundary | 1 | Accept |
| Immediately above lower boundary | 2 | Accept |
| Immediately below upper boundary | 7 | Accept |
| Right at upper boundary | 8 | Accept |
| Immediately above upper boundary | 9 | Reject |

These six values check both sides of both domain endpoints. A middle value like 4 can be added to represent the valid partition, though it cannot substitute for boundary checks.

## 2. Identifying Exact Boundaries from Requirements

Do not select boundary values before understanding the exact rule. Determine:

1. Which field or quantity is bounded?
2. What are the lower and upper limits?
3. Are endpoints accepted?
4. What is the smallest meaningful unit?
5. Does the boundary apply to a single field or depend on other data?
6. According to which timestamp, timezone, configuration, or version is the boundary evaluated?

### Distinguishing Closed and Open Intervals

Interval notation clarifies whether endpoints are included:

| Notation | Condition | Meaning |
|---|---|---|
| `[a, b]` | `a <= x <= b` | Includes both ends |
| `(a, b)` | `a < x < b` | Excludes both ends |
| `[a, b)` | `a <= x < b` | Includes lower end, excludes upper end |
| `(a, b]` | `a < x <= b` | Excludes lower end, includes upper end |

For example, the requirement "orders from 300,000 VND upward" describes an interval with an inclusive lower bound: `amount >= 300000`. The requirement "orders greater than 300,000 VND" excludes 300,000 itself: `amount > 300000`. Two nearly identical sentences have different outcomes at the boundary.

If a requirement merely states "up to 10" or "within 30 days", confirm the endpoints and calculation method before writing expected results. Do not guess `<=` versus `<` from vague phrasing.

### Distinguishing Technical Limits from Business Thresholds

A field may have a technical limit broader than its business limit. For example, an API accepts integers from 0 to 2,147,483,647, while the booking rule allows only 1 to 8. Clarify what you are testing:

- Business limits: 0, 1, 8, 9.
- Numeric type or parser limits: negative values, type-overflow values, decimals, or invalid representations.

Do not lump both boundary types together if they belong to different validation layers. Tests may need to verify that the API rejects invalid syntax before reaching business logic, while also testing business logic within technically valid values.

## 3. Selecting Three Values: Immediately Below, At, and Immediately Above

For a boundary `b`, the three basic positions are:

- **Immediately below boundary:** the closest valid/representable value smaller than `b` at the domain's resolution.
- **Right at boundary:** the value `b` itself.
- **Immediately above boundary:** the closest valid/representable value larger than `b` at the domain's resolution.

In general form:

\[
b-\Delta,\quad b,\quad b+\Delta
\]

Where `Δ` is the smallest meaningful step for the data domain. It is not always `Δ = 1`.

### Integer Example

If quantity must be 1 to 10, `Δ = 1`:

| Boundary | Immediately below | Right at boundary | Immediately above |
|---|---:|---:|---:|
| Lower limit 1 | 0 | 1 | 2 |
| Upper limit 10 | 9 | 10 | 11 |

### Two-Decimal Currency Example

If the threshold is 300,000.00 VND and the system accepts exact values to 0.01 VND, `Δ = 0.01`:

| Position | Value |
|---|---:|
| Immediately below threshold | 299,999.99 VND |
| Right at threshold | 300,000.00 VND |
| Immediately above threshold | 300,000.01 VND |

Choosing 299,999 and 300,001 misses the two values closest to the threshold when the smallest unit is one hundredth. Representative values must match the precision the system actually accepts.

### Decimal Step Example

If a sensor records temperature to 0.1 degrees Celsius and the alert threshold is 38.0 degrees Celsius, adjacent boundary values can be 37.9, 38.0, and 38.1. If the system accepts more decimal places, use actual resolution rather than assuming 0.1.

## 4. Testing Both Lower and Upper Domain Boundaries

For a finite valid interval `[min, max]`, inspect both endpoints. Testing only the lower boundary risks missing defects at the upper limit.

For example, field `file_count` allows 1 to 5 files:

| Test ID | Value | Position | Expected result |
|---|---:|---|---|
| BVA-FILE-01 | 0 | Below lower boundary | Reject because no files |
| BVA-FILE-02 | 1 | Right at lower boundary | Accept |
| BVA-FILE-03 | 2 | Above lower boundary | Accept |
| BVA-FILE-04 | 4 | Below upper boundary | Accept |
| BVA-FILE-05 | 5 | Right at upper boundary | Accept |
| BVA-FILE-06 | 6 | Above upper boundary | Reject |

If the requirement allows 0 files, the lower boundary and outcomes must adjust accordingly. What matters is following the confirmed rule rather than applying a fixed template across all fields.

### Single-Value or Unbounded Domains

If the valid domain contains only one value—for example, `retry_count` must equal 0—test that value and adjacent values in the representation domain, such as -1 and 1 if the input can supply them.

If the domain has no finite upper limit, look for meaningful business thresholds or technical limits instead of inventing an arbitrary "upper boundary." You can check resource thresholds, numeric type limits, storage limits, or limits imposed by external services.

## 5. Distinguishing Values Immediately Inside and Immediately Outside the Domain

When a rule specifies a closed interval `[min, max]`, the triplet at each end plays distinct roles:

| Value | Relation to domain | Role |
|---|---|---|
| `min - Δ` | Outside domain | Tests lower-side rejection |
| `min` | Inside domain, at endpoint | Tests lower-end inclusion |
| `min + Δ` | Inside domain | Tests valid region near lower end |
| `max - Δ` | Inside domain | Tests valid region near upper end |
| `max` | Inside domain, at endpoint | Tests upper-end inclusion |
| `max + Δ` | Outside domain | Tests upper-side rejection |

For an open interval `(min, max)`, results right at `min` and `max` must be rejection. Only values immediately inside are accepted. Thus, you cannot copy expected results from a closed interval to an open interval.

### A Condition's Boundary Is Not Always the System-Wide Valid Boundary

Suppose `quantity` is allowed from 1 to 10, but current inventory has only 3 units. Value 10 is within the `quantity` field's own domain yet violates the inventory rule. Distinguish:

- Field domain boundary: `1 <= quantity <= 10`.
- Relational boundary: `quantity <= available_stock`.

To test the field boundary in isolation, set inventory high enough. To test the relational boundary, keep `quantity` within its own domain and vary inventory close to the requested amount. Separating these clarifies which rule is being verified.

## 6. Determining the Smallest Step by Data Type

Selecting `Δ` is a core part of BVA. Values immediately below or above must be the immediate neighbors in the accepted domain.

| Data type | How to determine step `Δ` | Example |
|---|---|---|
| Integer | 1 unit if all integers are valid | 10 → 9 and 11 |
| Fixed-scale decimal | Smallest supported unit | 10.00 → 9.99 and 10.01 |
| Currency | Smallest monetary unit accepted by system | 300,000.00 → 299,999.99 and 300,000.01 |
| Integer percentage | 1 percentage point if only integers accepted | 20% → 19% and 21% |
| Calendar date | One day | 12/06 → 11/06 and 13/06 |
| Timestamp | Supported precision, e.g., 1 ms | 10:00:00.000 → 09:59:59.999 and 10:00:00.001 |
| String length | One length-counting unit per contract | 40 characters → 39 and 41 |
| Item count | One item | 5 items → 4 and 6 |

### Floating-Point Numbers and Representation Error

Binary floating-point numbers cannot represent decimals like 0.1 exactly. If business logic requires exact currency, clarify how the system represents and rounds it—typically via integers in minor units or an appropriate decimal type.

When testing floating-point numbers, use representable inputs per the contract and define comparison logic clearly. If expected results are approximate, use an approved tolerance. Do not let machine rounding noise obscure business boundaries.

### Strings and Unicode

For a string up to 40 characters, values immediately below, at, and above might have lengths 39, 40, and 41. However, clarify whether "character" is counted by bytes, code points, or visible characters. An accented Vietnamese letter or an emoji can take multiple bytes or multiple code points.

If the limit applies to UTF-8 bytes, construct data with byte lengths near the boundary. If it applies to code points, choose strings with exact code point counts at the boundary. These are distinct goals and may need separate tests.

## 7. Testing Boundaries of Dates and Timestamps

Dates and timestamps involve several factors that alter adjacent values: timezone, format, precision, and calendar rules.

For example, a promo code is valid from June 1 through the end of June 30 in the business timezone. Clarify:

- Does the end date include the entire day of June 30?
- Does the system store a calendar date or a timestamp?
- Which timezone determines the expiration instant?
- If the API accepts timestamps, is the smallest precision seconds or milliseconds?

If the policy ends at exactly `2027-06-30T23:59:59+07:00`, boundary-adjacent values at millisecond precision can be:

| Position | Timestamp |
|---|---|
| Immediately before end instant | `2027-06-30T23:59:58.999+07:00` |
| Right at end instant | `2027-06-30T23:59:59.000+07:00` |
| Immediately after end instant | `2027-06-30T23:59:59.001+07:00` |

The outcome right at the end instant depends on whether the policy includes the endpoint. If the rule states expiration occurs at time `T`, clarify whether the system accepts `now < T` or `now <= T`.

### Leap Days, Date Rollovers, and Timezones

For calendar dates, test month-end dates, leap days, and year transitions. For timestamps, consider offsets and timezones. Two different timestamp strings can represent the exact same instant.

Do not assume every day lasts 24 hours in every timezone. In regions observing daylight saving time, a local day can have a duration other than 24 hours. Design tests according to the timezones and calendar rules supported by the product.

## 8. Testing Boundaries of Length, Item Count, and Size

Many requirements limit the size of a structure rather than a simple scalar measurement.

### String Length

Suppose field `display_name` allows 2 to 40 characters:

| Length | Position | Result |
|---:|---|---|
| 1 | Immediately below lower boundary | Reject |
| 2 | Right at lower boundary | Accept |
| 3 | Immediately above lower boundary | Accept |
| 39 | Immediately below upper boundary | Accept |
| 40 | Right at upper boundary | Accept |
| 41 | Immediately above upper boundary | Reject |

Test empty strings, whitespace-only strings, and Unicode characters separately if they belong to partitions with specific rules.

### Number of Elements in a List

If an API allows `page_size` from 1 to 100, values 0, 1, 2, 99, 100, and 101 test both ends of the domain. Verify actual returned item count, pagination metadata, and behavior when requests exceed the limit: rejecting, clamping to 100, or falling back to a default must follow the contract.

### File Size

If maximum file size is 10 MiB, define MiB as 1,048,576 bytes and test actual byte size:

| Size | Position |
|---:|---|
| 10 MiB - 1 byte | Immediately below limit |
| 10 MiB | Right at limit |
| 10 MiB + 1 byte | Immediately above limit |

Looking only at filenames or rounded display sizes is insufficient to verify boundaries. Use exact byte sizes and check upload, storage, and API response outcomes.

## 9. Internal Boundaries and Multiple Thresholds Within One Domain

Minimum and maximum limits are not the only boundaries. A rule can have multiple internal thresholds that alter results.

Example of weight-based shipping fees:

| Weight | Fee |
|---|---:|
| From 0 to 5 kg | 20,000 VND |
| Over 5 to 10 kg | 35,000 VND |
| Over 10 kg | 50,000 VND |

The transition points are 5 kg and 10 kg. If the system accepts precision to 0.1 kg, select:

| Boundary | Immediately below | Right at boundary | Immediately above |
|---|---:|---:|---:|
| 5 kg | 4.9 kg | 5.0 kg | 5.1 kg |
| 10 kg | 9.9 kg | 10.0 kg | 10.1 kg |

Expected results must match the exact phrasing of the intervals. "Over 5 to 10 kg" means 5.0 belongs to the prior tier while 5.1 belongs to the next tier; 10.0 stays in the second tier and 10.1 moves to the third tier.

### Tiered / Marginal Thresholds

If fees or taxes are calculated progressively across bands rather than applying a flat tier to the entire value, understand the formula before choosing expected results. For instance, progressive tiered fees differ from picking a single flat fee based on total weight. BVA still picks around transition points, but expected results must follow the confirmed business formula.

## 10. Selecting Boundaries for Multi-Field Dependent Conditions

One field can be bounded by another field. In that case, the boundary is not a constant but varies with related data.

For example, number of children must not exceed total guests:

\[
0 \le child\_count \le party\_size
\]

If `party_size = 4`, the upper boundary of `child_count` is 4. The three values around this boundary are 3, 4, and 5, where 3 and 4 are valid and 5 is invalid.

| `party_size` | `child_count` | Position relative to relational boundary | Result |
|---:|---:|---|---|
| 4 | 3 | Immediately below upper boundary | Accept |
| 4 | 4 | Right at upper boundary | Accept |
| 4 | 5 | Immediately above upper boundary | Reject |

To test the lower boundary, use `child_count` of -1, 0, and 1 if the representation domain permits those inputs. Keep `party_size` valid so no unrelated errors are triggered.

### Conditional Boundaries

For example, order quantity must not exceed inventory:

\[
1 \le quantity \le available\_stock
\]

With inventory at 3, the triplet around the relational boundary is 2, 3, and 4. When inventory changes, the boundary shifts too. Tests should set up specific inventory and verify state before sending requests.

If inventory can change concurrently, a sequential test with a fixed quantity cannot test race conditions. Add a dedicated concurrency test that synchronizes requests and verifies the non-negative inventory invariant.

## 11. Selecting Boundaries for Multiple Inputs Without Excessive Combinations

A feature may have many bounded fields. If each field has six values around its two endpoints, full combinations grow rapidly.

For example, a form has `age`, `income`, and `loan_term`, each with two boundaries. Testing every combination can require many tests and obscure root causes if several fields fail together.

A practical approach:

1. Test each field's boundaries individually while holding other fields at stable valid values.
2. Test cross-field boundaries when dependent constraints exist.
3. Use decision tables for combinations of key business conditions.
4. Use pairwise or combinatorial techniques when multiple factors interact and assumptions hold.
5. Prioritize combinations with high risk or past defects.

Do not use pairwise testing to replace known mandatory combinations. If a defect occurs only when three conditions simultaneously hit boundaries, create a test for that combination.

### Varying One Factor at a Time

When testing a specific boundary, hold other inputs at valid fixed values. This isolates causes:

| Test | `quantity` | `available_stock` | Objective |
|---|---:|---:|---|
| BVA-STOCK-01 | 2 | 3 | Immediately below relational boundary |
| BVA-STOCK-02 | 3 | 3 | Right at relational boundary |
| BVA-STOCK-03 | 4 | 3 | Immediately above relational boundary |

After verifying individual boundaries, add combined tests where risk shows multiple fields interact.

## 12. Choosing Test Point Count: Two Values vs. Three Values

Testing literature uses terms like 2-value BVA and 3-value BVA. Specific conventions can vary across textbooks or projects, so explicitly list the chosen value set instead of only naming the technique.

- **2-value selection:** picks two adjacent values on opposite sides of a boundary to verify the behavior transition point. For a closed interval boundary, you can pick the boundary value and the nearest value on the opposite side.
- **3-value selection:** picks values immediately below, right at, and immediately above the boundary to test both sides and exact handling at the endpoint.

Example with minimum threshold 300,000 VND, unit 1 VND:

| Selection method | Values | Objective |
|---|---|---|
| Two points | 299,999 and 300,000 | Test transition from ineligible to eligible at threshold |
| Three points | 299,999, 300,000, and 300,001 | Test below, right at threshold, and above |

With high risk or error-prone comparison logic, three points usually provide clearer evidence. With many boundaries and limited time, a team may choose two points for certain boundaries under an agreed strategy. Document the rationale and avoid claiming three-sided testing if only two values were executed.

## 13. Creating Traceable Test Cases from Boundary Values

Each selected value should link to its boundary, requirement, and expected result. An initial design table can include:

| Requirement ID | Field / rule | Boundary ID | Position | Test data | Expected result | Test case ID |
|---|---|---|---|---:|---|---|
| REQ-BOOK-01 | `guest_count` from 1 to 8 | BND-GUEST-MIN | Below | 0 | Reject | TC-BVA-001 |
| REQ-BOOK-01 | `guest_count` from 1 to 8 | BND-GUEST-MIN | At | 1 | Accept | TC-BVA-002 |
| REQ-BOOK-01 | `guest_count` from 1 to 8 | BND-GUEST-MIN | Above | 2 | Accept | TC-BVA-003 |
| REQ-BOOK-01 | `guest_count` from 1 to 8 | BND-GUEST-MAX | Below | 7 | Accept | TC-BVA-004 |
| REQ-BOOK-01 | `guest_count` from 1 to 8 | BND-GUEST-MAX | At | 8 | Accept | TC-BVA-005 |
| REQ-BOOK-01 | `guest_count` from 1 to 8 | BND-GUEST-MAX | Above | 9 | Reject | TC-BVA-006 |

### Complete Test Case Example

| Attribute | Value |
|---|---|
| Test case ID | TC-BVA-002 |
| Title | System accepts guest count right at lower limit |
| Requirement | REQ-BOOK-01 |
| Boundary ID | BND-GUEST-MIN |
| Position | Right at lower boundary |
| Technique | Boundary Value Analysis, three-value |
| Preconditions | Room has sufficient capacity; customer has booking permission; valid time slot |
| Data | `guest_count = 1`; allowed domain 1 to 8 |
| Step 1 | Submit booking request with one guest |
| Step 1 result | System accepts request through the valid flow |
| Final result | Booking is created or moves to valid status per workflow; stored guest count is 1 |
| Evidence | Request/response, booking ID, and detail record |

The final outcome must match the confirmed workflow. If the system requires manual confirmation, do not expect `CONFIRMED` status immediately after submission.

## 14. Using Boundary Values to Inspect Multiple Observation Layers

An input at a boundary may pass through multiple layers. For example, a 10 MiB max file upload may pass through browser, API gateway, upload service, and storage repository.

When designing tests, specify where to observe:

- Does the UI allow selecting a file right at the limit?
- Does the API accept or reject the exact size properly?
- Does the service store the exact byte count?
- Does metadata reflect the actual size?
- Is an over-limit file partially stored or left as an orphan record?
- Are errors returned consistently across layers?

Checking only the UI message may miss that the API still accepts oversized files. Conversely, testing only the API may miss the UI truncating or rounding size before sending.

## 15. Prioritizing Boundary Values by Risk

Not all boundaries carry equal risk. When time is limited, prioritize boundaries with severe defect consequences or high defect likelihood.

Indicators to prioritize:

- Boundaries affecting money, balances, limits, or financial data.
- Boundaries controlling permissions, access limits, or safety conditions.
- Boundaries recently changed in the current release.
- Boundaries with a history of defects from comparison operators or rounding.
- Boundaries at the border between two services or two data types.
- Boundaries that can cause data loss, duplicate transactions, or resource exhaustion.

Example:

| Boundary | Consequence if wrong | Suggested priority |
|---|---|---|
| Minimum payment amount | Incorrect transactions or lost revenue | Very high |
| Login attempt limit | False lockouts or brute-force exposure | Very high |
| Secondary description char count | Truncated display text | Lower |
| Maximum connections | Denial of service or overload | High |

Priority should be grounded in product risk, not solely data type. A small numeric field can matter more than a large file if it governs permissions or monetary amounts.

## 16. Common Mistakes When Selecting Boundary Values

- **Wrong step size:** using `b - 1` for monetary fields with 0.01 precision or timestamps with millisecond precision.
- **Skipping right at the boundary:** testing only below and above without verifying whether the endpoint is inclusive.
- **Testing only one end of the domain:** missing the remaining upper or lower limit.
- **Confusing closed and open intervals:** expected result at the boundary disagrees with the rule.
- **Using mid-domain representatives instead of boundary-adjacent values:** fails to expose comparison operator errors.
- **Ignoring internal boundaries:** checking only min/max even though multiple classification or pricing thresholds exist.
- **Not fixing dependent fields:** boundary tests are skewed by inventory, permissions, state, or other configuration.
- **Confusing units:** bytes vs. KiB/MiB, percentages vs. ratios, calendar dates vs. timestamps.
- **Ignoring timezones and precision:** expiration results change across environments.
- **Picking too many combinations:** test count swells without risk prioritization or clear goals.
- **Ignoring post-rejection side effects:** out-of-bounds input is rejected yet the system still writes records or holds resources.

## 17. Boundary Value Review Checklist

Before finalizing design, verify:

| Criterion | Question |
|---|---|
| Boundary source | Is the boundary derived from confirmed requirements or contracts? |
| Endpoints | Is the boundary inclusive or exclusive? |
| Both sides | Have values immediately below, at, and immediately above been selected? |
| Step `Δ` | Has the smallest meaningful unit been determined? |
| Both ends | Have both lower and upper boundaries been considered? |
| Internal boundaries | Are there tier transitions or other branches inside the domain? |
| Data type | Are there precision, rounding, Unicode, or timezone issues? |
| Dependencies | Have other fields been held fixed or chosen intentionally? |
| Expected result | Is the outcome at each position clear and consistent with the rule? |
| Side effects | Do rejected cases avoid creating data or holding resources? |
| Traceability | Is each test linked to requirement, boundary, and risk? |
| Priority | Have high-risk boundaries been selected first? |

If endpoints or resolution have not been determined yet, log items needing clarification. Do not invent boundary-adjacent values and assign expected results while rules remain ambiguous.

## 18. Practical Workflow

When designing boundary value tests for a requirement, follow this sequence:

1. Identify the bounded field, quantity, or rule.
2. Confirm lower limit, upper limit, internal thresholds, and endpoint inclusivity.
3. Determine the smallest unit or resolution `Δ` per the data contract.
4. Select values immediately below, right at, and immediately above each boundary to test.
5. For finite domains, consider both lower and upper boundaries; for multi-tier rules, inspect every transition point.
6. Hold other fields in valid states to isolate the boundary under test.
7. Add tests for cross-field relationships and high-risk combinations.
8. Document test cases with data, preconditions, steps, expected results, and evidence.
9. Prioritize high-impact boundaries and link tests to requirements and risks.
10. Review again whenever limits, units, precision, or policies change.

A strong boundary value test suite clearly shows each border checked below, right at the transition point, and above at the proper resolution. When expected results tie to confirmed rules and other conditions are controlled, BVA catches limit defects with a moderate number of tests and produces traceable evidence.
