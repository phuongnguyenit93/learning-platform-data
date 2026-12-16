# Identifying Inclusive Boundaries, Exclusive Boundaries, and Gaps Between Domains

Many defects occur at the point where a value transitions from valid to invalid, or from one handling rule to another. A system may accept typical values properly yet still fail at a value equal to, immediately below, or immediately above a threshold. Defects can also arise when adjacent value domains are defined inaccurately: a value is missed, accepted into two domains, or belongs to no domain at all.

**Boundary Value Analysis (BVA)** focuses on those transition points of a data domain and their adjacent values. To design tests accurately, testers need to know which boundaries are inclusive, which are exclusive, what data precision applies, and whether adjacent domains cover the entire range completely.

In test case design, do not simply write "test min and max." Express domains using explicit conditions, determine values immediately before, at, and immediately after each boundary according to the data's resolution, and specify the expected result for each value. With multiple business domains, also check for gaps and overlaps between them.

## Learning Objectives

After this lesson, learners will be able to:

- Express value domains using inclusive and exclusive boundaries.
- Distinguish closed intervals, open intervals, and half-open intervals.
- Determine adjacent values appropriate for data type and precision.
- Detect gaps or overlaps between domains.
- Design test cases immediately below, at, and immediately above important boundaries.
- Handle boundaries for numbers, dates/times, lengths, counts, and multi-tier domains.
- Combine boundary value analysis with equivalence partitioning and decision tables.
- Record assumptions, oracles, and traceability for each boundary outcome.

## 1. Value Domains and Transition Points

A **domain** is the set of values that a field, parameter, or condition can take. A domain can be a numeric range, time range, set of strings, item count, file size, or discrete set of values.

Examples:

- Allowed ticket quantity is from 1 to 4.
- Evaluation score is from 0 to 100.
- Password length is from 8 to 64 characters.
- Refund requests are submitted within 168 hours after payment.
- File size does not exceed the configured limit.

A **boundary** is a point that defines where a rule or handling changes. For a numeric domain from 1 to 4, the boundary points are 1 and 4. The value 0 lies immediately outside the lower boundary; 5 lies immediately outside the upper boundary if the domain accepts only integers.

A boundary defect can occur due to:

- Using greater-than instead of greater-than-or-equal, or vice versa.
- Confusing an inclusive upper limit with an exclusive upper limit.
- Rounding before comparing.
- Using the wrong unit or precision.
- Computing the value immediately before or immediately after a mark incorrectly.
- Defining adjacent domains with gaps or overlaps.

### 1.1. Inclusive and Exclusive Boundaries

An interval can include or exclude each endpoint:

| Notation | Meaning | Example with real numbers |
|---|---|---|
| [a, b] | Includes both a and b | 1 ≤ x ≤ 4 |
| (a, b) | Excludes both a and b | 1 < x < 4 |
| [a, b) | Includes a, excludes b | 1 ≤ x < 4 |
| (a, b] | Excludes a, includes b | 1 < x ≤ 4 |

Square brackets denote inclusive boundaries; parentheses denote exclusive boundaries. This notation avoids ambiguous phrasing such as "from 1 to 4" when it is unclear whether 1 and 4 are accepted.

For example, if ticket quantity is an integer from 1 to 4 and both endpoints are valid, the domain is written as [1, 4]. If the rule requires the evaluation score to be greater than 0 and not exceed 100, the domain is (0, 100].

Do not infer whether a boundary is inclusive or exclusive from natural phrasing alone. Base it on requirements, specifications, or decisions confirmed by the business owner.

### 1.2. Closed, Open, and Half-Open Intervals

A closed interval [a, b] includes both endpoints. An open interval (a, b) excludes both endpoints. A half-open interval [a, b) or (a, b] includes one endpoint and excludes the other.

Half-open intervals are especially useful when dividing a domain into adjacent tiers. For example:

- Tier A: [0, 10)
- Tier B: [10, 20)
- Tier C: [20, 30]

The value 10 belongs only to Tier B, and 20 belongs only to Tier C. The domains do not overlap and leave no gaps across the range from 0 to 30.

## 2. Determining Values Immediately Below, At, and Immediately Above a Boundary

To design test cases, pick values adjacent to the boundary. What "immediately below" and "immediately above" mean depends on the data type and resolution supported by the system.

### 2.1. Integer Domains

For integers, adjacent values are typically the preceding and following integers:

- Immediately below boundary b: b - 1.
- At boundary: b.
- Immediately above boundary: b + 1.

For the valid domain from 1 to 4, the value set around both boundaries is:

| Boundary | Immediately below | At boundary | Immediately above |
|---|---:|---:|---:|
| Lower boundary 1 | 0 | 1 | 2 |
| Upper boundary 4 | 3 | 4 | 5 |

The values 2 and 3 may overlap with adjacent values of the two boundaries. There is no need to repeat the same value if it tests the same condition and expected outcome.

### 2.2. Real or Decimal Domains

For real numbers, there is no single "next" value without specifying precision. If the system stores currency to two decimal places, the smallest unit may be 0.01; if it stores rates to four decimal places, the smallest unit may be 0.0001.

For example, if valid amounts lie in [10.00, 500.00] and are stored to two decimal places:

| Boundary | Immediately below | At boundary | Immediately above |
|---|---:|---:|---:|
| 10.00 | 9.99 | 10.00 | 10.01 |
| 500.00 | 499.99 | 500.00 | 500.01 |

Do not pick an arbitrary epsilon such as 0.001 if the data type only supports two decimal places. Determine whether the system compares values before or after rounding, the rounding rule, and the committed precision.

### 2.3. Date/Time Domains

For deadlines, define the reference timestamp, timezone, precision, and inclusivity rule. If requests are accepted up to and including time T, the valid domain may be timestamps less than or equal to T.

If system precision is one second, typical values around the mark are:

- T - 1 second: before deadline.
- T: right at the mark.
- T + 1 second: after deadline.

If the system stores milliseconds or microseconds, choose adjacent values at that precision. For calendar dates, clarify which timezone determines the date and at what instant a day ends. Do not assume "until end of day" automatically means 23:59:59 in the tester's local machine timezone.

### 2.4. Length and Count Domains

For strings of length 8 to 64 characters, values around boundaries are 7, 8, 9 and 63, 64, 65 characters. For lists accepting 1 to 10 items, test 0, 1, 2, 9, 10, and 11 items.

Specify how length is measured:

- Display characters or code units?
- UTF-8 bytes or Unicode characters?
- Are leading/trailing spaces counted?
- Is Unicode normalization performed before counting?

For instance, an accented character can be represented as one code point or a sequence of combining code points. If the specification merely states "64 characters" without defining the measurement method, the team must clarify to avoid inconsistent tests between the UI and API.

## 3. Identifying Inclusive and Exclusive Domains in Requirements

Before generating tests, translate prose into explicit expressions or domain tables. Examples:

| Requirement statement | Interpretation to confirm | Representation |
|---|---|---|
| Quantity from 1 to 4 | Are 1 and 4 included? | [1, 4] if both are accepted |
| Score above 60 | Does 60 pass? | (60, 100] if max score is 100 |
| No more than 168 hours | Is exactly 168 hours valid? | [0, 168 hours] from start timestamp |
| At most 10 files | Is 0 files allowed? | [0, 10] if operation can have no attachments |
| Before start date | Is the start date counted? | Less than start date if strictly exclusive |

Phrases like "at least", "minimum", "not exceeding", "less than", and "greater than" often suggest operators, yet you must still verify context, units, and handling of missing values.

A single requirement can define multiple domains:

- Valid domain.
- Invalid domain below.
- Invalid domain above.
- Invalid domain due to wrong type or format.
- Invalid domain due to missing or null.

Do not merge missing values, null, empty strings, and 0 into one partition if the contract handles them differently.

## 4. Gaps and Overlaps Between Domains

When a field has multiple tiers or multiple rules, the domains must be checked as a set. Two common errors are:

- **Gap:** there exists a value within the expected range that belongs to no domain.
- **Overlap:** there exists a value belonging to multiple domains simultaneously, potentially causing the system to apply multiple rules.

### 4.1. Example of a Gap

Suppose a shipping fee policy is described as:

- Orders below 100,000 VND: fee 20,000 VND.
- Orders over 100,000 VND up to 500,000 VND: fee 10,000 VND.
- Orders over 500,000 VND: free.

The value of exactly 100,000 VND belongs to neither domain because the first uses "below" and the second uses "over." Exactly 500,000 VND belongs to the second domain, though this should be confirmed if wording is inconsistent.

An explicit, gap-free formulation might be:

| Domain | Value interval | Fee |
|---|---|---:|
| D1 | [0, 100,000) | 20,000 VND |
| D2 | [100,000, 500,000] | 10,000 VND |
| D3 | (500,000, +∞) | 0 VND |

With this partitioning, 100,000 belongs to D2 and 500,000 also belongs to D2. The domains cover the non-negative domain completely without overlap. If the policy intends free shipping starting at exactly 500,000 VND, change D2 to [100,000, 500,000) and D3 to [500,000, +∞).

### 4.2. Example of an Overlap

Suppose two rules are written as:

- Basic tier: [0, 100].
- Advanced tier: [100, 200].

The value 100 belongs to both domains. If each domain applies a different fee or benefit, the system needs a precedence rule or non-overlapping domain definitions.

One possible split is:

- Basic tier: [0, 100).
- Advanced tier: [100, 200].

However, only make such a change after the business owner confirms which tier must receive the value 100. Testers must not invent business rules just to make a table look neat.

### 4.3. Checking Completeness and Mutual Exclusion

For domains intended to partition a range completely, check:

1. **No gaps:** every valid value within the range belongs to at least one domain.
2. **No overlaps:** each value belongs to at most one domain if domains must be mutually exclusive.
3. **Clear boundary ownership:** which domain owns each value right on a boundary is defined.
4. **Out-of-range values handled:** values below the first domain or above the last domain have a defined outcome.
5. **Special types and values specified:** null, missing, NaN, infinity, empty strings, or unparseable values are not overlooked when they can occur.

If domains can overlap by design—such as priority rules or multi-layered policies—clearly document the precedence order and outcome when multiple rules match.

## 5. Boundary Value Analysis for a Single Interval

For a continuous or discrete domain with lower limit L and upper limit U, test points near each boundary. Common practice is taking values immediately below, at, and immediately above each boundary according to the domain's resolution.

For example, ticket quantity must be an integer in [1, 4]:

| Value | Position | Expected result |
|---:|---|---|
| 0 | Immediately below lower boundary | Reject |
| 1 | At lower boundary | Accept |
| 2 | Inside domain | Accept |
| 3 | Inside domain | Accept |
| 4 | At upper boundary | Accept |
| 5 | Immediately above upper boundary | Reject |

This set checks both endpoint inclusion and rejection of adjacent outer values. For large domains, there is no need to try every interior value; pick interior representatives and focus on boundaries.

### 5.1. Independent Lower and Upper Boundaries

Do not test only the lower or upper boundary and assume the other is correct. Defects can reside in a separate comparison, a separate branch, or a different data conversion.

For evaluation scores from 0 to 100 inclusive on both ends:

| Value | Expectation |
|---:|---|
| -1 | Invalid |
| 0 | Valid |
| 1 | Valid |
| 99 | Valid |
| 100 | Valid |
| 101 | Invalid |

If there is a passing threshold of 60, add 59, 60, and 61 to test the decision rule. Data domain boundaries and business rule boundaries can differ.

### 5.2. Single-Value or Empty Domains

If L = U and both boundaries are inclusive, the domain contains only one value. For example, a configuration field accepts only version 3. Test value 3 and adjacent values appropriate to the data type, such as 2 and 4.

If an open interval has identical endpoints, such as (3, 3), the domain is empty. This could be a configuration error or a domain with no valid values. Verify business intent and how the system handles this configuration.

### 5.3. Domains Without an Upper or Lower Bound

For a domain like [100, +∞), only a finite lower boundary exists. Test immediately below, at, and immediately above 100; also test representative large values or technical limits if applicable. Do not invent an artificial upper boundary when the source does not specify one.

## 6. Boundary Analysis Across Multiple Adjacent Domains

When a rule divides a domain into multiple tiers, each boundary between two domains must be tested from both sides. Examples:

- Bronze tier: [0, 100)
- Silver tier: [100, 500)
- Gold tier: [500, 1000]

With integer data, the key values are:

| Boundary | Left-side value | Exact boundary value | Right-side value | Expected domain |
|---:|---:|---:|---:|---|
| 100 | 99 | 100 | 101 | Bronze, Silver, Silver |
| 500 | 499 | 500 | 501 | Silver, Gold, Gold |

If the domain uses decimals, pick adjacent values by precision. If it uses dates/times, pick by time resolution.

### 6.1. Gap and Overlap Review Matrix

For each pair of adjacent domains, use a review checklist:

| Check | Question | Desired outcome |
|---|---|---|
| Immediately below boundary | Which left-side domain does the value belong to? | Belongs to exactly one domain per policy |
| Right at boundary | Is the value included? | Clear ownership by one domain |
| Immediately above boundary | Which right-side domain does the value belong to? | Belongs to exactly one domain per policy |
| Unassigned range | Does any value fall between the two domains? | No gap if the range must be fully covered |
| Multiple matching domains | Does any value satisfy both conditions? | No overlap if mutually exclusive; otherwise clear precedence |

Testing adjacent points frequently exposes comparison defects. However, for complex domains or multi-dimensional conditions, combine decision tables or logical analysis to prove the entire range is partitioned properly.

## 7. End-to-End Example: Course Completion Eligibility Threshold

Suppose an online learning platform specifies:

- Final course score lies in [0, 100].
- Learners pass if score is 60 or higher.
- Learners must complete all mandatory lessons.
- Only when both the score condition and completion condition are met does the system allow certificate issuance.

These rules create two types of boundaries:

1. Score data domain boundaries: 0 and 100.
2. Passing decision boundary: 60.

### 7.1. Identifying Domains and Conditions

| Component | Domain or condition | Boundary inclusivity |
|---|---|---|
| Valid score | [0, 100] | Includes 0 and 100 |
| Failing score | [0, 60) | Includes 0, excludes 60 |
| Passing score | [60, 100] | Includes 60 and 100 |
| Mandatory lesson completion | All mandatory lessons completed | Only completed status satisfies |
| Certificate issuance decision | Passing score AND full completion | Both conditions must be true |

The failing and passing score domains are adjacent, with no gap and no overlap. The value 60 belongs to the passing domain.

### 7.2. Generating Test Cases Around Boundaries

Suppose scores are stored to two decimal places of precision:

| Test ID | Score | Mandatory lessons | Expected result |
|---|---:|---|---|
| TC-CERT-01 | 59.99 | All completed | Insufficient score; do not issue certificate |
| TC-CERT-02 | 60.00 | All completed | Sufficient score; allow certificate issuance |
| TC-CERT-03 | 60.01 | All completed | Sufficient score; allow certificate issuance |
| TC-CERT-04 | 0.00 | All completed | Valid score but failing; do not issue certificate |
| TC-CERT-05 | 100.00 | All completed | Valid and passing score; allow certificate issuance |
| TC-CERT-06 | 100.01 | All completed | Out-of-domain score; reject data |
| TC-CERT-07 | 60.00 | One mandatory lesson incomplete | Sufficient score but ineligible; do not issue certificate |

TC-CERT-07 verifies that a score right at the boundary cannot bypass the remaining condition. These tests check not only the score comparison but also the combined decision.

### 7.3. Checking Gaps and Overlaps

From the two score domains:

- Fail: [0, 60)
- Pass: [60, 100]

We observe:

- 59.99 belongs to the fail domain.
- 60.00 belongs to the pass domain.
- 60.01 belongs to the pass domain.
- No value lies between the two domains unclassified.
- No value belongs to both domains.

If the team changes the fail domain to [0, 60] while keeping the pass domain as [60, 100], the value 60 belongs to both. If changed to [0, 60) and (60, 100], the value 60 belongs to neither. These are two classic partitioning errors.

## 8. Combining Boundary Values with Equivalence Partitioning

Equivalence partitioning divides inputs into groups expected to be handled similarly. Boundary value analysis selects values at and adjacent to the boundaries of those groups.

Example with ticket quantity [1, 4]:

| Equivalence partition | Domain | Representative or boundary values |
|---|---|---|
| Valid | [1, 4] | 1, 2, 3, 4 |
| Invalid below | (-∞, 1) | 0 if integer |
| Invalid above | (4, +∞) | 5 if integer |
| Wrong type | Non-integer | 1.5; string; boolean if API accepts |
| Missing data | Field omitted | Omit field from request |
| Null | Field has null value | Send null if schema permits |

BVA does not replace checking wrong-type or missing-data partitions. A value can be out of domain by exceeding a boundary, or invalid due to wrong type or format. These causes can yield different error codes and require separate partitions.

## 9. Boundary Values Across Common Data Types

### 9.1. Monetary Amounts and Units

For money, specify the smallest unit, currency, and rounding rule. For example, free shipping from 500,000 VND can be defined as subtotal greater than or equal to 500000. Boundary tests are 499,999, 500,000, and 500,001 VND if the smallest unit is one dong.

If values are stored in the smallest currency unit or as decimals, test the exact precision and conversions. Avoid binary floating-point numbers for monetary comparisons if the system specifies decimal types or integers in minor units.

### 9.2. Dates, Deadlines, and Timezones

For registration deadlines, determine:

- Whether start and end timestamps are inclusive.
- Whether server time, user time, or business event time is used.
- Which timezone applies.
- Whether precision is days, seconds, or milliseconds.
- How clock skew or late-arriving events are handled.

For example, if registration opens from 2026-06-01T00:00:00+07:00 to 2026-06-30T23:59:59+07:00, test before open, at open, immediately after open, before close, at close, and immediately after close at system precision. This format illustrates a specific time window; projects must use actual timestamps and timezones from their specifications.

### 9.3. String Lengths and File Sizes

For a name field up to 100 characters, test 99, 100, and 101 per the confirmed counting method. For files up to 10 MB, clarify whether MB is 10^6 bytes or MiB is 2^20 bytes. Test sizes immediately below, equal to, and immediately above the limit in the actual unit.

Beyond size, examine other conditions such as extension, MIME type, actual content, filename, and permissions. A file of valid size but wrong format belongs to a different partition.

### 9.4. Item Counts and Pagination Limits

For a paginated API with page size from 1 to 100:

- page_size = 0: below boundary.
- page_size = 1: at lower boundary.
- page_size = 100: at upper boundary.
- page_size = 101: above boundary.

If `page_size` is omitted, determine the default value. If null, string, or decimal is sent, check the schema and error contract. When total records equal the page size, check the next page and total-pages metadata.

## 10. Boundaries in Multiple Conditions and Combined Decisions

A feature may have multiple fields that all have boundaries. Do not automatically generate every combination of all boundary values, because test counts explode and many combinations add little value.

Instead:

1. Identify which boundaries change the decision.
2. Test each boundary independently when possible to isolate defects.
3. Combine boundaries that have business interactions or high risk.
4. Use decision tables to list conditions and actions.
5. Use risk-based testing to select combinations for deep testing.

For example, certificate eligibility requires a score of 60 or above and completion of all mandatory lessons. Test scores 59.99, 60, and 60.01 with completed status; also test score 60 when one lesson remains incomplete. There is no need to try every score from 0 to 100 with every lesson combination if partitions and risk do not demand it.

If two thresholds are close or interdependent—such as order-total discount and membership tier—test both individual boundaries and select intersections where both rules can jointly alter the result.

## 11. Common Mistakes in Boundary Testing

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only mid-domain values | Fails to detect boundary comparison defects | Test immediately below, at, and immediately above boundaries |
| Failing to specify boundary inclusivity | Divergent expectations between testers and developers | Express domains with precise notation or conditions |
| Using an arbitrary epsilon | Test values do not match system precision | Use the smallest unit or actual representation step |
| Testing only the lower boundary | Defects at the upper boundary are missed | Evaluate each boundary independently |
| Not checking adjacent domains | Gaps or overlaps may go unnoticed | Test values on both sides and right on the boundary |
| Merging null, empty, and missing fields | Misses distinct validation behaviors | Separate partitions if the contract handles them differently |
| Ignoring rounding or unit conversion | Incorrect outcomes at thresholds | Define precision, units, and conversion order |
| Mechanically generating all boundary combinations | Large test suite with low value | Combine partitioning, decision tables, and risk |
| Assuming out-of-domain values are always rejected identically | Misses clamping, defaults, or conversion behavior | Derive expected results from confirmed contracts |

Some systems have clamping rules—for example, requesting page 500 is clamped to the maximum page. If that is the specified behavior, tests must verify clamping rather than expecting rejection. Do not impose a single uniform handling rule across all domains.

## 12. Documenting Test Cases and Boundary Traceability

Each boundary test case should record:

- Requirement ID or rule defining the domain.
- Domain representation and inclusive/exclusive status of each endpoint.
- Data type, unit, and precision.
- Test value and its position relative to the boundary.
- Preconditions and actions.
- Specific expected result.
- Oracle, evidence, and execution status.

Example traceability matrix:

| Source ID | Domain / boundary | Test cases | Objective |
|---|---|---|---|
| REQ-TICKET-01 | Ticket count [1, 4] | TC-TICKET-01 to TC-TICKET-06 | Test both boundaries and out-of-domain values |
| REQ-CERT-02 | Passing score [60, 100] | TC-CERT-01 to TC-CERT-07 | Verify passing boundary and combined condition |
| REQ-SHIP-03 | Adjacent fee tiers | TC-SHIP-01 to TC-SHIP-06 | Detect gaps or overlaps at thresholds |

When a threshold changes—for example, passing score from 60 to 65—re-identify domains, update adjacent values, decision examples, and related test cases. Do not simply swap a number in one test, because adjacent domains or other rules may also be affected.

## 13. Checklist Before Finalizing Boundary Value Design

- [ ] Value domains are clearly described by conditions or intervals.
- [ ] Lower and upper boundaries are confirmed as inclusive or exclusive.
- [ ] Data type, unit, and precision are known.
- [ ] Values immediately below, at, and immediately above each key boundary are selected.
- [ ] Adjacent domains have no unintended gaps.
- [ ] Domains have no unintended overlaps.
- [ ] Missing, null, wrong-type, and malformed values are considered separately.
- [ ] Decision thresholds inside the data domain are checked if present.
- [ ] Interacting boundaries are combined according to rules and risk.
- [ ] Each test case has a specific expected result and oracle.
- [ ] Test cases trace to sources and can be updated when thresholds change.

## Conclusion

Boundary value analysis focuses testing on places where behavior can switch from valid to invalid or from one rule to another. To test accurately, clearly express inclusive and exclusive boundaries, choose adjacent values according to data type and precision, and check adjacent domains for gaps or overlaps. Combining boundary values with equivalence partitioning, decision tables, and risk assessment yields a test suite capable of uncovering conditional and partitioning defects that typical values rarely expose.
