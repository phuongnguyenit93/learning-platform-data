# Choosing Equivalence Partitions and Boundary Values by Data Type

In the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), coverage design needs to select test cases that are representative enough to detect defects without creating excessive duplicate cases. Two foundational techniques are **equivalence partitioning** and **boundary value analysis**. Equivalence partitioning divides the input domain into groups expected to exhibit the same behavior; boundary value analysis focuses on points near where behavior shifts from valid to invalid or from one business outcome to another.

Data selection must fit the data type and business rules. Boundary values for an integer differ from boundary values for dates/times, Unicode strings, lists, or uploaded files. Choosing an arbitrary value from each group risks missing bugs at transition points; testing only min and max without understanding the rules can create many cases while still missing critical behaviors.

This lesson explains how to define partitions, find boundaries by data type, combine techniques intentionally, and document selection rationales so the test suite remains maintainable.

## 1. The Two Techniques and Their Relationship

### 1.1. Equivalence Partitioning

Equivalence partitioning divides the input domain into classes such that values in the same class are expected to be processed by the same rule. Rather than testing every value, the team selects one or a few representatives from each class.

For example, a system allows ages from 18 to 65, inclusive of both endpoints. The domain can be divided into three partitions:

- Valid: 18 to 65.
- Invalid below range: less than 18.
- Invalid above range: greater than 65.

One can select 30 as a representative for the valid partition, 17 for the lower partition, and 66 for the upper partition. However, values adjacent to the boundaries such as 17, 18, 19, 64, 65, and 66 need separate examination via boundary value analysis.

A good partition should share the same expected outcome. If two groups of values have different processing rules, they should not be merged merely because they share the same data type.

### 1.2. Valid and Invalid Partitions

For each input, identify both valid and invalid partitions.

For example, a **quantity** field must be an integer from 1 to 99:

| Partition | Condition | Expected result |
|---|---|---|
| Valid | Integer from 1 to 99 | Accepted. |
| Invalid | Less than 1 | Rejected per quantity rule. |
| Invalid | Greater than 99 | Rejected per limit. |
| Invalid | Decimal number | Rejected if the contract requires an integer. |
| Invalid | String, boolean, or unconvertible type | Rejected with appropriate data error. |
| Invalid or special case | Missing, null, or empty string | Handled per defined required/optional rules. |

Do not treat "not a number" as a single partition if the system handles strings, booleans, null, and missing fields differently. Split them when they may take different validation branches or produce different consequences.

### 1.3. Boundary Value Analysis

A boundary value is a value located at or adjacent to the point where expected behavior changes. Defects often cluster around these points due to wrong comparison operators, rounding, type conversion, off-by-one indexing, or inclusive/exclusive endpoint rules.

For an integer domain from 1 to 99, values worth examining are:

- 0: just below the lower boundary.
- 1: valid lower boundary.
- 2: just above the lower boundary.
- 98: just below the upper boundary.
- 99: valid upper boundary.
- 100: just above the upper boundary.

For continuous domains or data with varying precision, "just below" and "just above" must be determined by supported resolution, such as one cent, one millisecond, or the smallest unit of the data domain.

### 1.4. Partitioning and Boundary Values Complement Each Other

| Technique | Focuses on | Primary question |
|---|---|---|
| Equivalence partitioning | Groups of inputs with expected identical behavior. | Which types of data or states need at least one representative? |
| Boundary values | Transition points between partitions or rules. | What happens immediately before, at, and immediately after the boundary? |

Partitioning helps cover distinct behavioral groups. Boundary values help test error-prone points within each group. Combined, teams can reduce case counts compared to testing every value while focusing on where defects are likely to appear.

## 2. Process for Defining Partitions and Boundaries

The following process can be applied to each data field or parameter.

### Step 1: Read Rules and Define the Data Domain

Locate authoritative sources such as requirements, acceptance criteria, API contracts, schemas, business rules, or technical limits. Specify:

- Data type and format.
- Minimum/maximum values.
- Whether endpoints are inclusive.
- Precision or resolution.
- Required vs. optional field.
- Relationships with other fields or current state.
- Normalization, conversion, and error message rules.

If a requirement only states "valid quantity" without defining a domain, clarify before designing reliable tests.

### Step 2: Split Partitions by Behavior

List groups of inputs with the same expected outcome. Separate them whenever validation, permissions, states, or side effects differ.

For example, an email field might have groups: valid unregistered address, valid existing address, missing field, malformed string, string with whitespace needing normalization, and value exceeding length limit.

### Step 3: Identify Boundaries of Each Partition

Find points where rules change: min/max, expiration timestamps, max length, max item count, file size, decimal places, fee thresholds, or transition states.

### Step 4: Choose Representative and Near-Boundary Values

For each partition, select at least one suitable representative. For each critical boundary, consider values just below, at, and just above the boundary. Choose case volume based on risk and likelihood of behavioral change.

### Step 5: Define Clear Expected Results

Each case must specify input data, initial conditions, expected outcome, and permitted or prohibited side effects. "Request fails" may not be enough; you need to know the error code, message, whether data changed, and whether a transaction occurred.

### Step 6: Examine Cross-Field Interactions

One field can be valid individually yet invalid when combined with another field. For instance, start date and end date are both valid, yet end date precedes start date. Add partitions for meaningful cross-field relationships.

### Step 7: Record Rationale and Link to Requirements

Document why a value was chosen, which partition it represents, and which risk it tests. This helps the team update the test suite when limits or rules change.

## 3. Choosing Partitions and Boundary Values for Integers and Decimals

### 3.1. Bounded Integers

For an integer domain with min and max, check whether endpoints are inclusive. If the rule is \(1 \leq x \leq 99\), the typical boundary set includes 0, 1, 2, 98, 99, and 100.

If the domain is \(1 < x < 99\), then 1 and 99 are invalid; valid near-boundary values are 2 and 98. Do not assume endpoints are always inclusive.

Example testing product quantity:

| Value | Partition | Expectation |
|---:|---|---|
| -1 | Below domain | Reject. |
| 0 | Below lower boundary | Reject. |
| 1 | Valid lower boundary | Accept. |
| 2 | Just above lower boundary | Accept. |
| 50 | Valid domain representative | Accept. |
| 99 | Valid upper boundary | Accept. |
| 100 | Above boundary | Reject. |

If negative values and 0 trigger different error messages or processing branches, keep them in separate partitions.

### 3.2. Floating-Point Numbers and Precision

For decimals/floats, determine supported precision. Do not use arbitrary decimal numbers without considering how the system stores and compares them.

Aspects to test:

- Negative, zero, and positive values.
- Min/max thresholds.
- Number of digits before and after the decimal point.
- Values with excessive decimal places.
- Rounding, truncation, or rejection of excess digits.
- Very large, very small, and scientific notation values if allowed.
- Non-finite values such as NaN or Infinity if the type and protocol can represent them.

For example, a **discountRate** field accepts 0 to 1 with up to three decimal places. Cases to consider include 0, 0.001, 0.999, 1.000, -0.001, 1.001, and 0.1234. Expectations for 0.1234 must be clearly defined: reject, round, or normalize.

### 3.3. Currency and Financial Calculations

For money, distinguish numeric values from business rules. Determine:

- Supported currency units and decimal places.
- Minimum and maximum transaction values.
- Whether zero or negative amounts are allowed.
- Rounding rules at each step and at the final total.
- Handling of taxes, fees, discounts, and currency conversion.
- Behavior when totals exceed limits or overflow storage types.

For example, a payment in VND might require integer dong units, whereas another currency might support two decimal places. Do not apply the same precision rule to every currency unless business rules specify so.

With a minimum payment threshold of 10,000 and maximum of 50,000,000, test 9,999, 10,000, 10,001, 49,999,999, 50,000,000, and 50,000,001. Add cases where the total after tax or fees crosses the threshold, as outcomes may differ from checking individual line items.

### 3.4. Large Numbers, Overflow, and Technical Limits

If data is stored in bounded types, consider:

- Values at representation limits.
- Values exceeding limits.
- Overflow during multiplication, addition, or type casting.
- Negative values in fields allowing only non-negative numbers.
- Discrepancies between application, database, and API limits.

For example, quantity and unit price are individually valid, yet their product might overflow the money type. Check calculation results and rejection or overflow handling per rules.

## 4. Choosing Partitions and Boundary Values for Dates and Times

Dates and times often carry more business boundaries than a simple numeric domain. Distinguish calendar dates, absolute instants, time zones, and resolution.

### 4.1. Calendar Dates

For a bounded date field, such as booking dates from today through the next 90 days, determine:

- Is today valid?
- Is the final day in the range inclusive?
- How are past dates handled?
- Are leap days and month-end dates valid?
- Does the rule depend on the user's or organization's time zone?

For example, if the end date is inclusive, test today, yesterday, the last allowed day, and the day immediately after. Do not hardcode fixed dates in tests if behavior depends on the current date; freeze the clock or inject controllable time data so tests remain reproducible.

### 4.2. Instants and Resolution

For timestamps, boundaries can lie at milliseconds, seconds, or another contract-defined unit. If a deadline ends at a specific instant and equality counts as expired, clarify whether the condition is less-than or less-than-or-equal.

Values to consider may include:

- Immediately before expiration according to supported resolution.
- Exactly at expiration.
- Immediately after expiration.
- Timestamp missing time zone or having a different offset.
- Timestamp with millisecond parts or precision exceeding limits.

Do not use sleep to test time. Freeze the clock in tests or pass a controllable clock to generate the exact instants needed.

### 4.3. Time Zones and Daylight Saving Time Transitions

If the product serves multiple time zones, check:

- The same instant displays accurately across different time zones.
- Date shifts to the previous or next day when changing time zones.
- Repeated or non-existent hours in regions with daylight saving time rules.
- Which rule interprets date/time inputs lacking a time zone.
- Whether stored instants and displayed instants remain consistent.

Do not assume a local day always equals 24 hours. For booking rules, payment deadlines, or expiration times, use the time zone specified in requirements.

### 4.4. Leap Days and Calendar Edge Cases

Special cases include February 29, end of February, year-end, year transitions, and invalid dates such as April 31. If there are rules for adding months or calculating age, check how non-existent dates in the target month are handled.

For instance, adding one month to the 31st requires a clear rule: snap to the last day of the month, reject, or apply another behavior. Tests must reflect the business decision rather than assumptions.

## 5. Choosing Partitions and Boundary Values for Strings

Strings have more dimensions than length. Consider content, format, encoding, normalization, and how the system measures length.

### 5.1. String Length

For a name field allowing 1 to 80 characters, basic boundary values are 0, 1, 2, 79, 80, and 81. However, clarify whether "character" is counted by bytes, code points, or grapheme clusters.

For example, an emoji can be represented by multiple code units; an accented character can exist in precomposed or decomposed Unicode form. If the backend, database, and frontend count length differently, data may be rejected or truncated incorrectly.

Therefore, check:

- Empty strings and whitespace-only strings.
- Minimum and maximum lengths.
- One unit below and above limits.
- Accented Vietnamese characters and non-ASCII Unicode characters.
- Emoji or combining characters if supported by the product.
- Strings whose byte length differs significantly from character count.
- Leading/trailing whitespace and consecutive spaces.

### 5.2. Format and Character Sets

For emails, phone numbers, postal codes, or usernames, partition by formatting rules:

- Common valid formats.
- Missing required parts.
- Disallowed characters.
- Incorrect or repeated delimiters.
- Uppercase/lowercase letters.
- Whitespace or control characters.
- Unicode characters if permitted.
- Strings that are too long or too short.

Do not invent a simple regex and treat it as the canonical definition of an email or username. Use the product contract and actual normalization rules. Rare cases only need testing when the product commits to supporting them.

### 5.3. String Normalization and Comparison

Two strings can look identical yet have different representations. Determine whether the system:

- Trims leading/trailing whitespace?
- Normalizes Unicode?
- Performs case-insensitive comparisons?
- Normalizes diacritics or equivalent characters?
- Preserves internal whitespace?
- Properly encodes or decodes URL, HTML, and JSON?

For example, two Unicode forms of the same character may display identically yet have different byte sequences. If usernames are compared in normalized form, tests must verify two equivalent representations do not unintentionally create two accounts.

### 5.4. Business-Meaningful Strings

For discount codes, identifiers, or region codes, partitions can be based on state and rules:

- Valid and active code.
- Well-formed code that does not exist.
- Expired or already-used code.
- Disabled code.
- Valid code not applicable to the current user type or product.
- Code with uppercase/lowercase or whitespace requiring normalization.

Do not lump all rejected codes into one partition if messages, permissions, or side effects differ.

## 6. Choosing Partitions and Boundary Values for Lists and Collections

For arrays, lists, or sets, boundaries typically involve item count, uniqueness, ordering, and relationships among items.

### 6.1. Item Count

If an API accepts 1 to 20 products in one request, check:

- 0 items.
- 1 item.
- 2 items.
- 19 items.
- 20 items.
- 21 items.

If an empty list is allowed, 0 is a valid boundary and the system must return the right result. If a list has pagination limits, check page size 1, maximum limit, and above limit.

### 6.2. Duplicate Items and Uniqueness

Determine whether the collection allows duplicate items. For example, a shopping cart may merge two lines with the same product ID, while a notification recipient list may deduplicate emails.

Partitions:

- All items unique.
- One repeated item.
- All items identical.
- Duplicate items differing in case or normalized format.
- Null items or items missing required attributes.

Expected results must state whether duplicates are merged, rejected, or preserved.

### 6.3. Ordering and Relationships Among Items

If order matters, test sorted lists, reversed lists, equal values, first/last items, and invalid orderings. If order does not matter, do not write assertions depending on arbitrary ordering.

For lists with relationships like time intervals, routes, or workflow steps, check non-contiguous items, missing required items, and before/after relationships.

### 6.4. Pagination and Query Limits

For pagination, consider:

- First and last pages.
- Page size equal to 1 and equal to the maximum limit.
- Page size equal to 0 or negative if the API accepts numeric types.
- Pages exceeding existing page count.
- Data changing between queries if the system supports cursors or snapshots.
- Empty result sets and result sets matching exact page boundaries.

For instance, with a maximum page size of 100, test 99, 100, and 101, alongside valid and invalid page numbers. If the API uses cursors, test empty, invalid, expired, and end-of-set cursors.

## 7. Choosing Partitions for Enums, States, and Booleans

### 7.1. Enums and Finite Value Sets

For enum fields like **orderStatus**, identify:

- Every supported value.
- Deprecated values that may still appear in legacy data.
- Unknown or misspelled values.
- Missing or null values.
- Case differences if specified by the contract.

Do not test only one valid enum and one random string. Each state may trigger different behavior, especially in a state machine.

### 7.2. State Transitions

For a state machine, test both current state and action:

| Current state | Action | Expectation |
|---|---|---|
| PENDING | Confirm | Transition to CONFIRMED. |
| PENDING | Cancel | Transition to CANCELLED if rules allow. |
| CONFIRMED | Ship | Transition to SHIPPED. |
| SHIPPED | Cancel | Reject if cancellation is no longer permitted. |
| CANCELLED | Ship | Reject with no side effects. |
| Unknown state | Any action | Reject or handle per legacy data rules. |

Here, the partition is not just each state value but the state–action pair. Test both valid and invalid transitions that carry significant consequences.

### 7.3. Booleans and Tri-State Fields

Booleans usually have two values (true/false), but input data may also include missing or null states. If an API distinguishes "field omitted," "false sent," and "null sent," test all three.

For example, the **marketingConsent** field:

- true: user consents.
- false: user declines.
- absent: not yet provided or retain current value, depending on API.
- null: may be invalid or mean clearing the value.

Do not merge absent and false if the contract distinguishes them.

## 8. Choosing Partitions and Boundary Values for Files

Uploaded files have multiple independent attributes. Select cases by file type, size, content, name, encoding, and processing behavior.

### 8.1. File Size

If the limit is 10 MB, clarify whether MB means 1,000,000 or 1,048,576 bytes. Then test:

- Empty file whether permitted or prohibited.
- One byte.
- Just below the limit.
- Exactly at the limit.
- Just above the limit.
- Much larger file to verify early limit enforcement and stable handling.

Do not only verify that the UI blocks large files. Verify that the server also enforces the limit, since the client can be bypassed.

### 8.2. File Type and Actual Content

Do not rely solely on file extensions. Consider:

- Supported extensions.
- Declared MIME type.
- Magic bytes or actual format signature.
- Mismatch between extension and content.
- Corrupted or truncated files.
- Unsafe content per product policy.
- Filenames with special characters, paths, or Unicode.

For instance, a file with a `.pdf` extension whose content is not PDF must be handled according to policy. Renaming a file should not fool the system into trusting its content as safe.

### 8.3. Files and Metadata

If the product uses metadata, test name, encoding, creation date, dimensions, page count, or relevant properties. Consider missing, malformed, or unexpected metadata.

For multi-file uploads, combine item-count partitions with total size limits. Individual files may fall under the limit while the combined total exceeds the request limit.

## 9. Handling Combined Cases and Data Dependencies

Single-field partitioning is insufficient when rules depend on multiple inputs. The team needs to identify meaningful combinations without generating the full Cartesian product of all values.

### 9.1. Cross-Field Rules

Examples:

- End date must follow start date.
- Quantity times unit price must not exceed the total amount limit.
- Discount codes apply only to certain products.
- Country determines postal code format.
- Order status determines which fields can be edited.
- Account type determines transaction limits.

Create partitions for the relationship: valid, equal at boundary, reversed, one side missing, or rule conflict.

### 9.2. Risk-Based and Pairwise Combinations

When many fields have many partitions, combinations grow rapidly. Testing all combinations is not always necessary. Techniques include:

- **Decision tables:** when outcomes depend on multiple combined conditions.
- **Pairwise testing:** when ensuring every pair of values across factors is combined at least once.
- **Risk-based combinations:** selecting combinations with high consequences or defect history.
- **State transition testing:** when prior state and action determine the next state.

Pairwise does not guarantee detecting defects triggered only when three or more conditions coincide. For security, payment, or critical data rules, add targeted combinations based on domain knowledge.

### 9.3. Avoiding Impossible Combinations

Some combinations are invalid from a business standpoint or cannot occur in the system. Document constraints to avoid creating meaningless test cases. If the goal is to verify the system rejects a request deliberately violating multiple rules, a dedicated test for that case may still be warranted.

## 10. Comprehensive Example: Designing Tests for a Booking Form

Suppose a booking form has the fields:

- startDate: start date, from today up to 90 days ahead.
- endDate: end date, not before startDate and max duration 14 days.
- guestCount: integer from 1 to 8.
- guestName: 1 to 80 characters after normalization.
- roomType: STANDARD, DELUXE, or SUITE.
- attachments: up to 3 files, each PDF or JPG and no larger than 5 MB.

### 10.1. Equivalence Partitions

| Field | Valid partition | Invalid or special partition |
|---|---|---|
| startDate | Today through day 90. | Past; after day 90; wrong format; missing if required. |
| endDate | From startDate to startDate + 14 days. | Before startDate; exceeds duration; wrong format. |
| guestCount | Integer 1–8. | 0; negative; over 8; decimal; string; null. |
| guestName | Non-empty string after normalization, max 80 chars. | Empty; whitespace only; too long; wrong data type. |
| roomType | One of the three supported enums. | Unknown value; missing; null if disallowed. |
| attachments | 0–3 files of valid format and size. | Over 3 files; unsupported type; mismatched content; file too large. |

### 10.2. Boundary Values to Select

| Field | Near-boundary values or special cases |
|---|---|
| startDate | Yesterday, today, tomorrow, day 90, day 91; leap day if relevant. |
| endDate | Equal to startDate; startDate + 1 day; exact 14 days; 15 days; one day before startDate. |
| guestCount | 0, 1, 2, 7, 8, 9. |
| guestName | 0, 1, 2, 79, 80, 81 characters; accented Vietnamese; whitespace; combining Unicode. |
| roomType | Each supported enum; unknown value; case differences if specified by contract. |
| attachments | 0, 1, 2, 3, 4 files; size 0 bytes, just under 5 MB, exact 5 MB, and just over; MIME/extension mismatch. |

### 10.3. Critical Cross-Field Combinations

- endDate equals startDate: verify whether single-day booking is permitted.
- endDate before startDate: must be rejected.
- endDate at exact 14 days: verify whether endpoint is inclusive.
- startDate at day 90 and endDate exceeding allowed horizon: verify overall limit.
- guestCount at 8 with a roomType not supporting that capacity: verify capacity rules.
- File valid in size but MIME mismatches content: must be rejected.
- Three individually valid files whose combined request exceeds limit: verify total size limit if present.

### 10.4. Defining Expected Results

Each case must define not only acceptance or rejection, but also:

- Error code or message per contract.
- Which fields are flagged with errors.
- Whether a booking is created.
- Whether files or temporary resources are saved.
- Whether valid data is normalized consistently.
- No side effects occur when a request is rejected.

## 11. Organizing the Test Suite and Recording Coverage

### 11.1. Linking Test Cases to Partitions

Each test case should trace back to the data field, partition, boundary, and requirement. IDs such as DATE-LOW-01, COUNT-MAX-01, or test framework tags can be used.

No specific test naming convention is mandatory, but names and descriptions should state which condition is being verified.

### 11.2. Documenting Boundary Values and Assumptions

Test documentation should clearly record:

- Which requirement or configuration provides the limit.
- Units and precision.
- Inclusive or exclusive endpoints.
- Clock, time zone, and locale used.
- How string length or file size is counted.
- Data normalization rules.
- Selected combinations and rationale.

If a limit changes, the team can pinpoint which cases need updating instead of searching manually through the entire suite.

### 11.3. Evaluating Coverage by Partition and Boundary

A report can record:

| Metric | Meaning |
|---|---|
| Partitions tested / total identified partitions | Shows whether behavioral groups have representatives. |
| Boundaries tested / total critical boundaries | Shows whether transition points have evidence. |
| Cross-field combinations tested | Shows how thoroughly multi-field rules are verified. |
| Invalid cases tested | Shows whether the system properly rejects bad data. |
| Untested high-risk partitions | Highlights gaps requiring decisions. |

Do not report a single coverage percentage if it hides omitted partition types or boundaries. Having 100% of partitions represented does not mean every value or every combination has been tested.

## 12. Common Mistakes

- **Picking arbitrary values without understanding partitions:** two values of the same type may take different rule branches.
- **Testing only min and max:** missing values just below, just above, or exclusive endpoints.
- **Assuming endpoints are always inclusive:** read exact conditions for less-than, less-than-or-equal, greater-than, or greater-than-or-equal.
- **Ignoring wrong data types:** strings, booleans, null, missing fields, and decimals may be processed differently.
- **Overlooking precision:** floats, money, and timestamps need a clear smallest unit.
- **Counting strings in only one way:** bytes, code points, and graphemes may differ.
- **Ignoring time zones and calendars:** expiration times, leap days, and DST shifts can alter outcomes.
- **Checking only item counts:** lists also involve duplicates, ordering, null items, and total size.
- **Checking only file extensions:** actual content and MIME may not match.
- **Ignoring cross-field relationships:** individually valid fields can still form invalid combinations.
- **Generating all combinations without risk judgment:** case counts explode without necessarily adding useful evidence.
- **Failing to update when rules change:** tests may keep verifying outdated limits.

## 13. Pre-Finalization Checklist for Coverage Design

- [ ] Rules and data domains come from authoritative sources.
- [ ] Data types, units, precision, and required conditions are specified.
- [ ] Valid and invalid partitions are defined by behavior.
- [ ] Each critical partition has at least one representative value.
- [ ] Critical boundaries include values just below, at, and just above.
- [ ] Inclusive or exclusive endpoints are properly tested.
- [ ] Dates and times test time zones, resolution, and relevant calendar edge cases.
- [ ] Strings test length, Unicode, whitespace, and normalization.
- [ ] Lists test count, duplicates, ordering, and pagination where relevant.
- [ ] Enums, booleans, null, and missing fields are handled per contract.
- [ ] Files test size, declared format, and actual content.
- [ ] Cross-field relationships and high-risk combinations are tested.
- [ ] Each case has clear expected results and permitted side effects.
- [ ] Links exist between partitions, boundaries, requirements, and test cases.
- [ ] Coverage gaps are documented and prioritized by risk.

## Conclusion

Equivalence partitioning helps select representatives for groups of inputs sharing behavior; boundary value analysis focuses on points where rules change. When applying them by data type, teams must account for types, units, precision, formats, normalization, states, and cross-field relationships. Combining these techniques with risk assessment and clear expected results ensures test suites achieve purposeful coverage, catch boundary defects, and adapt easily when requirements change.
