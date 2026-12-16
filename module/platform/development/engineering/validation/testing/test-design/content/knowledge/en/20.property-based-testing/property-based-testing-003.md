# Designing generators that cover both common data and boundary data

## Objectives

In property-based testing, generators produce many inputs according to a defined model or data domain. The quality of the test suite depends heavily on how the generator selects values: if it only generates random data around typical cases, bugs at thresholds, empty data, maximum sizes, or unusual combinations may never surface. Conversely, if it only generates extreme values, tests may miss the common paths users actually take.

Generator design must balance two goals: reflecting common data from real operations and intentionally injecting boundary values or rare high-risk cases. These two data groups complement each other. Common data checks core behaviors under realistic distributions; boundary data uncovers comparison bugs, overflows, null handling, limits, and conversions.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, generators must stay grounded in requirements and business rules to produce meaningful inputs, control validity, ensure reproducibility on failure, and yield clear evidence. This lesson presents how to model data domains, combine common distributions with boundary values, generate relational data, handle invalid data, use shrinking, measure generator distributions, and build traceable test suites.

## 1. Generators in property-based testing

Property-based testing (PBT) checks one or more properties that must hold across many automatically generated inputs. Instead of writing only a few fixed examples, the tester describes the input domain, how data is created, and the property to preserve.

The generator is the component that creates data. A good generator must answer:

- Which domain do inputs belong to?
- Which values are common in practice?
- Which boundary values must be tested intentionally?
- Which field combinations are valid per business rules?
- Which invalid cases must be generated separately?
- When a defect is found, can that exact input be reproduced?

For example, for a shipping fee calculation function, a generator can produce cart values, regions, membership tiers, and promo codes. Properties might require non-negative fees, free base shipping when reaching a threshold, and unchanged output when modifying an unrelated field.

### 1.1. Generators differ from picking random numbers

Simple random generation can produce many numbers without necessarily creating meaningful data. For instance, generating `startDate` and `endDate` independently can produce an end date before a start date; building an order object by randomly picking each field can yield an impossible state.

A generator needs to understand data structure and constraints. It can generate individual fields using suitable distributions and then combine them according to rules to build a valid object. For negative testing, the generator should intentionally violate a specific rule.

### 1.2. Separating valid generators from error generators

Clearly separate two objectives:

- **Valid generator:** creates inputs conforming to schema and business preconditions. Used to check properties of valid behavior.
- **Invalid generator:** creates inputs violating one or several chosen rules. Used to check validation, error responses, and state protection.

Do not mix both goals without labeling. If a test uses a valid generator that accidentally produces malformed structure, failures may stem from the generator rather than the SUT. If an invalid generator violates multiple rules simultaneously, it becomes hard to determine which error the validator should report.

### 1.3. Generators are part of test design

A generator is not a secondary helper to be thrown together after writing a property. It determines which slices of the data domain the test will observe. A correct property paired with a poor generator can still create a false sense of security.

Review generators just like test cases: check domains, distributions, constraints, boundary values, reproducibility, and capability to produce required scenarios.

## 2. Modeling the data domain before writing generators

Do not start by picking a library or random function. First, define the data contract and behavior under test.

### 2.1. Gather information from authoritative sources

For each field or object, determine:

- Data type and representation.
- Minimum, maximum, or allowed value set.
- Required, optional, default, and `null` rules.
- Units, precision, locale, and timezone.
- Relationships with other fields.
- Business rules and exceptions.
- Maximum size, depth, or count.
- Common values if reliable operational data exists.
- Historical defects or recently changed areas.

Do not infer limits purely from technical types. An `integer` field might be stored in a 64-bit type while business rules only permit 1 to 100. Conversely, do not restrict generators to example values from documentation if the contract allows a wider domain.

### 2.2. Equivalence partitioning

Divide the domain into classes with the same expected behavior. For example, item quantity might have:

- Positive integers within limits.
- Zero.
- Negative numbers.
- Decimals.
- Exceeding the maximum limit.
- Missing or wrong type.

Each class needs a defined condition. A generator may pick many values within a class, but you must know which classes have been generated and which have not appeared.

### 2.3. Boundary values and near-boundary neighbors

For a valid range from `min` to `max`, notable values typically include:

- `min` and `max`.
- Values immediately inside the boundary, such as `min + step` and `max - step`.
- Values immediately outside the boundary, such as `min - step` and `max + step`.
- Representative mid-domain values.

`step` depends on type and unit. For integers it can be 1; for decimals it can be the smallest permitted unit; for time it can be 1 second or 1 millisecond per the contract precision.

### 2.4. Common data must be context-based

"Common" does not always mean a uniform distribution. In a commerce system, item quantity is often 1 or a few units; orders may cluster around certain monetary brackets; names may be much shorter than the max character limit.

If operational data exists, use aggregated, authorized data to understand distributions. Otherwise, start from business rules and representative examples, then explicitly document the distribution as a test assumption. Do not treat synthetic distributions as real user statistics.

## 3. Combining common data and boundary data

A useful generator must reserve space for both groups. Uniform random sampling over a huge range gives boundary values a tiny probability. Sampling only boundaries fails to reflect typical combinations users create.

### 3.1. Common data group

Common data should represent realistic usage or primary use cases. Examples:

- Product quantities are typically 1 to a few units.
- Name strings have moderate length using common characters and diacritics in supported languages.
- Orders have typical line counts and totals.
- Delivery dates fall within a reasonable window.
- Optional object fields are populated or omitted as in normal product usage.

This group checks main paths, typical data processing, and field interactions under realistic conditions.

### 3.2. Boundary data group

Boundary data is injected deliberately:

- Minimum and maximum values.
- Just below and just above thresholds.
- Empty strings, single characters, and strings at the exact length limit.
- Empty lists, single-element lists, and maximum-element lists.
- Timestamps just before, right at, and just after deadlines.
- Values at maximum allowed precision.
- Deepest supported nesting structures.
- Special values such as 0, negative numbers, combining Unicode, or duplicate items.

Some boundary values are valid and some lie outside the domain. Classify them clearly so properties expect the right response type.

### 3.3. Why pure randomness easily misses boundaries

Suppose an integer field spans 0 to 1,000,000. Under uniform selection, the probability of generating exactly 0 in one draw is tiny. Even a million runs do not guarantee producing exact 0, 1,000,000, or values right next to the boundary.

Therefore, boundary values must be built intentionally into the sampling strategy. Increasing run count is no substitute for distribution design.

### 3.4. Mixed distributions

Generation runs can be divided into groups:

- Common samples from the chosen distribution.
- Boundary samples chosen from a list or near-threshold strategy.
- Rare yet valid samples such as Unicode, large lists, or special timestamps.
- Invalid samples produced by a separate invalid generator.

For illustration, a strategy might use 70% common samples, 20% boundary samples, and 10% rare-valid samples. These ratios are only a starting illustration to explain mixing; projects must tune them based on risk, realistic data, run cost, and coverage goals.

Do not apply a single fixed ratio to every domain. For parsers, boundary and malformed inputs may require higher weight; for standard business flows, realistic data may make up most runs.

### 3.5. Guaranteeing boundaries run, not just raising probability

A weighted random distribution still does not guarantee a specific value appears in every run. For critical boundaries, use a deterministic test set or a generation pass with mandatory quotas.

For example:

1. Every suite run executes `min`, `max`, `min - step`, and `max + step`.
2. Remaining iterations generate common and varied samples.
3. Add near-boundary values like `min + 1` and `max - 1` based on risk.

This approach combines the stability of fixed examples with the exploratory reach of property-based testing.

## 4. Designing sampling strategies

Generators can use multiple sampling strategies. Choose strategies according to domain structure and coverage goals.

### 4.1. Uniform sampling

Uniform sampling selects evenly across a domain. It is useful when every value carries equal significance or when exploring broadly without a preferred distribution.

The drawback is that large domains make boundary values rare. For small enums, uniform sampling may work well; for continuous numbers or very wide ranges, pair it with boundary sampling.

### 4.2. Weighted sampling

Weighted sampling assigns weights to each class or value group. For instance, you might favor quantities 1 to 5 while still reserving weight for large quantities and boundaries.

Weights should carry rationale: usage frequency, risk, defect history, or exploration goals. Document weights so reviewers understand why the generator produces more values in one group than another.

### 4.3. Stratified sampling

Stratified sampling divides the domain into strata and samples from each stratum. This guarantees every important class is represented in a test run.

Example for item quantity:

| Stratum | Selectable Samples | Objective |
|---|---|---|
| Very small | 1, 2, 3 | Common path |
| Medium | Mid-domain values | Normal behavior |
| Near max | `max - 2`, `max - 1`, `max` | Upper limit |
| Out of domain | 0, -1, `max + 1` | Validation and rejection |

Strata must reflect the actual contract. The table is merely an example for an upper-bounded domain.

### 4.4. Boundary-focused sampling

Boundary-focused sampling picks from boundaries and their neighborhoods. It can generate `b - delta`, `b`, and `b + delta` for each threshold `b`.

With multiple thresholds, build key points per threshold and combine them under control. Avoid taking the Cartesian product of every boundary point when there are many fields; prioritize combinations tied to rules and risks.

### 4.5. Example-based seeding

Seed generators with known examples, sanitized regression data, or standard fixtures. The generator can then expand coverage by mutating parts of the data.

Seeds preserve historical defect cases and produce inputs close to real use cases. Each seed should carry an ID, source, rationale, and expected property.

### 4.6. Adaptive sampling

In some tools, generators can prioritize rarely generated regions or regions that frequently trigger errors. Adaptive strategies help in large domains, but must be monitored so the distribution does not skew away from common groups.

Do not let the generator focus exclusively around a newly discovered bug. Maintain minimum quotas or distribution floors for other important classes.

## 5. Generating numeric data and boundary values

Numbers are easy to illustrate yet easy to misgenerate if types, units, and precision are overlooked.

### 5.1. Bounded integers

Suppose valid quantities are integers from 1 to 100. A valid generator should produce:

- Common values such as 1, 2, 3, or small numbers matching business distribution.
- Mid-domain values.
- Boundaries 1 and 100.
- Near-boundary values such as 2 and 99.

An invalid generator can create 0, -1, 101, decimals, or wrong types. Do not include these values in the valid generator.

Pseudocode example:

```text
valid_quantity():
    choose one of:
        common: integer from 1 to 5
        middle: integer from 6 to 95
        near_boundary: one of [1, 2, 99, 100]

invalid_quantity():
    choose one of [0, -1, 101, 1.5, null, "two"]
```

### 5.2. Decimals and currency

For money, use decimal representations or integer smallest currency units per contract. Never use binary floats as the source of expected values when rules require monetary precision.

The generator should consider:

- 0 and minimum amount.
- Typical amounts.
- Thresholds for applying fees or promotions.
- Values just below, right at, and just above thresholds.
- Maximum decimal places.
- Over-limit values.
- Negative values if testing rejections or refunds.
- Rounding and multi-line allocation cases.

If the smallest unit is 1 VND and the system forbids fractional units, the generator must not accidentally generate `100.25` as valid data. If the product supports multiple currencies with different decimal places, the generator must pair each currency with its corresponding precision.

### 5.3. Very large numbers and overflow

Business limits can be lower than data-type limits. Generate values near business limits and technical limits separately when relevant. Identify where addition, multiplication, or accumulation might overflow.

Do not generate arbitrarily huge numbers and treat every wrong output as a defect. Expected results must clarify whether the system must reject, use a wider type, or handle them via a specific rule.

### 5.4. Realistic numeric distributions

If real data clusters in a region, use weighted or stratified sampling to generate more samples there, while still including boundaries and rare values. You can use histograms from aggregated data to pick buckets, but never copy sensitive data or assume historical samples represent all future inputs.

## 6. Generating strings, Unicode, and length limits

Strings have more dimensions than length alone: encoding, character sets, whitespace, Unicode normalization, format, and semantic content.

### 6.1. Length per contract

Before generating strings, determine whether limits are measured by:

- Encoded bytes.
- Unicode code points.
- UTF-16 code units.
- Grapheme clusters or user-perceived characters.

These measurements can differ. For instance, an accented character can be represented as one precomposed code point or a base character plus a combining mark. The generator must use the exact unit checked by the system.

### 6.2. String groups to generate

- Empty string if allowed.
- Single character.
- Common strings with letters, digits, and spaces.
- Strings near the length limit.
- Strings at the exact length limit.
- Strings exceeding the length limit.
- Leading/trailing whitespace and whitespace-only strings.
- Accented Unicode, emoji, or non-ASCII characters if supported.
- Quotes, backslashes, delimiters, and characters requiring escaping.
- Duplicate strings, differing case, or differing normalization forms.

### 6.3. Generating structured strings

If a field requires an email, order code, phone number, or postal code, do not use arbitrary random strings for the valid generator. Generate according to the field's grammar or schema, then create an invalid generator by altering one specific feature.

For example, valid emails can be built from a local part, `@`, and a domain following supported rules. An invalid generator can omit `@`, produce an empty domain, or insert a space in a forbidden position. Do not assume a simplistic regex covers every email standard if the product supports a broader set.

### 6.4. Separating invalid generators by error type

To verify validation messages and rules, build separate generators for:

- Invalid format.
- Too short or too long.
- Unsupported characters.
- Invalid escaping.
- Undecodable encoding.
- Syntactically valid content that violates business rules.

Each generator should target one primary rule violation so tests can assert the expected error.

## 7. Generating dates, times, and time-dependent data

Dates and times must be anchored to a reference point. If a generator chooses dates based on real current wall-clock time, the same seed can yield different outcomes on different days.

### 7.1. Using a reference clock

Define `referenceNow` or a fake clock for tests. From there, generate timestamps:

- One time unit before expiration.
- Exactly at expiration.
- One time unit after expiration.
- Far from expiration in the typical region.
- Start of day or end of day by timezone.

For example, if a promo code expires at `2026-12-31T23:59:59Z`, generate instants before, at, and after that mark according to supported precision. The contract must clarify whether the expiration boundary is inclusive or exclusive.

### 7.2. Leap years and month-end dates

Generate cases such as February 29 in leap years, month-end dates, month rollovers, and year rollovers. For local calendars or time zones with daylight saving rules, account for skipped or repeated instants.

Do not generate non-existent dates in the valid generator. An invalid generator can be used to verify parsers or validators reject invalid calendar dates.

### 7.3. Offsets and time zones

If the contract accepts offsets, generate UTC, positive offsets, negative offsets, and timezone-less timestamps in separate generators if allowed. Compare by instant when semantics require the same point in time; compare strings when representation format is part of the contract.

### 7.4. Avoiding dependence on the test runner's clock

Tests should control the clock or pass a reference timestamp into the logic. Avoid letting generators read the system clock in multiple places, as inputs can cross thresholds while the test is running.

## 8. Generating collections and nested structures

Lists, sets, and nested objects can trigger bugs in counts, ordering, duplicates, and nesting depth.

### 8.1. Collection sizes

Select strata:

- Empty.
- Single element.
- A few typical elements.
- Medium size.
- Near limit.
- Exact limit.
- Over limit for invalid generators.

For ordered lists, verify ordering is preserved. For sets or unordered collections, assertions should compare by membership rules rather than index positions.

### 8.2. Duplicate and special elements

Generators can produce duplicates, `null`, empty elements, or boundary-valued elements if schema allows. If elements must be unique, the valid generator must guarantee uniqueness; the invalid generator intentionally injects a duplicate element.

### 8.3. Nesting depth

For JSON, trees, or recursive objects, set depth limits so generators do not produce infinite data or exhaust test resources. Distributions can favor typical shallow structures while reserving a portion for near-limit depth.

### 8.4. Shrinking collections

When an error is found with a large list, shrinking should attempt dropping elements, reducing depth, and simplifying values to find the smallest failing example. If element order or relationships matter, the shrinker must preserve necessary conditions.

## 9. Generating data with cross-field relationships

This is the most critical aspect of creating business objects. Generating each field independently often creates nonsense data or violates constraints outside the test goal.

### 9.1. Using dependent generators

For example, a time interval has `startDate` and `endDate` with the rule `startDate <= endDate`. A valid generator can:

1. Generate `startDate` in the allowed range.
2. Generate a non-negative `duration` in a suitable range.
3. Compute `endDate = startDate + duration`.

This builds structurally valid data instead of generating two dates and discarding most samples.

### 9.2. Generating data from a domain model

For an order:

- Each line has a valid SKU and positive quantity.
- Total amount is calculated from line items by formula.
- Discount code is selected to match applicability conditions.
- Delivery address belongs to a supported area.
- Payment status matches order status.

Building objects from these relationships ensures the valid generator produces meaningful orders. If testing the total invariant, generate components independently and calculate expected total using a separate reference formula.

### 9.3. Avoiding overly broad filters

A simple approach is to randomly generate all fields and use `assume` or a filter to discard invalid data. This can be wasteful because most samples are rejected, slowing the generator or failing to produce enough samples.

Prefer generating directly from valid domains and constraints. Use filters only for rare conditions hard to express directly, or when the rejection rate is small and monitored.

### 9.4. Separating valid and near-valid generators

Near-valid data is almost valid except that it intentionally violates one condition. For instance, an order with all valid fields whose stored total does not match the sum of line items. This input is valuable for testing validation and data integrity.

Design a near-valid generator by:

1. Generating a valid object.
2. Selecting one invariant to violate.
3. Altering only the relevant field or relation.
4. Keeping all other conditions valid.

That way, if the SUT accepts bad data, the test pinpoints which invariant failed.

## 10. Controlled multi-field combination generation

When an object has many fields, the combinatorial product can be huge. Generating the full Cartesian product is rarely necessary.

### 10.1. Identify meaningful interactions

List relationships capable of changing behavior. For example, shipping fee depends on `cartTotal` and `region`; cancel permission depends on `role` and `orderStatus`; refund depends on `paymentStatus` and `refundAmount`.

Only fields with necessary interactions need deep combinations within the same property. Independent fields can be sampled from separate distributions.

### 10.2. Pairwise and higher-order combinations

Pairwise sampling covers every pair of parameter values without generating the full product. However, if a rule depends simultaneously on three or more conditions, add targeted combinations for that rule.

For example, a promo code applies only when the customer is a member, the cart meets the threshold, and the code is unexpired. This is a three-condition interaction; pairwise sampling alone does not guarantee testing all three true together.

### 10.3. Scenario-based distribution

Instead of generating every field independently, pick a scenario first:

- Typical order.
- Order near free-shipping threshold.
- Order with maximum line count.
- Order with discount.
- Order missing optional fields.
- Near-valid order violating one invariant.

The generator then builds fields matching the scenario. This controls combination semantics and links easily to risks.

## 11. Intentionally creating invalid data

Invalid data must be generated by error category and expected behavior. The goal is not to produce as much random garbage data as possible.

### 11.1. One primary defect per sample

For validation testing, create data violating one main rule while keeping the rest valid. Examples:

- Quantity equal to 0 with valid SKU and price.
- Malformed email with valid remaining fields.
- Total mismatched with lines while schema is valid.
- Unauthorized user with valid token and request format.

This clarifies whether the validator detected the right error and whether the response is verifiable.

### 11.2. Invalid generators by class

Maintain separate generators for:

- Wrong type.
- Missing required field.
- Out-of-range value.
- Wrong format or encoding.
- Invalid cross-field relation.
- State disallowing the action.
- Non-existent reference data.
- Invalid permissions.

### 11.3. Unstructured fuzzing vs. structured data

Random byte or character fuzzing is useful for verifying parsers do not crash, but it does not replace schema-based generators for business data. Combine both when scope requires: structured generators for valid/near-valid data and fuzzing for parser robustness.

### 11.4. Expected results for invalid data

Do not merely assert "rejected". If the contract specifies error codes, offending fields, positions, or unchanged state, assert those properties. For a rejected request, verify no unauthorized side effects occur.

## 12. Shrinking and preserving validity

When a property fails, frameworks usually try simplifying the input to find the smallest failing example. This process is called shrinking.

### 12.1. Why shrinking matters

A bug might be discovered on an object with 40 fields, 100 line items, and long strings. Large examples are hard to read and reproduce. Shrinking can reduce it to one line item and one specific value, helping pinpoint the cause.

### 12.2. Shrinking must preserve necessary constraints

With a valid generator, the shrinker must keep data valid. Reducing `startDate` and `endDate` independently could create `endDate < startDate`, making the original bug vanish or turning the test into a validation check.

With an invalid generator, the shrinker must preserve the target violation. For instance, when testing total mismatch against lines, the shrinker can reduce line count while maintaining a discrepancy.

### 12.3. Prioritizing business-meaningful shrinking

Shrinking order can include:

- Reducing element count.
- Reducing structural depth.
- Shortening strings.
- Moving numbers toward 0, 1, or the nearest boundary.
- Simplifying enums or states.
- Reducing active conditions.

The numerically smallest value is not always the best example. For a bug at threshold 200,000, the minimal useful example may sit right at the threshold; the shrinker should preserve the threshold relation instead of pulling numbers to 0.

### 12.4. Saving failing examples after shrinking

When a failure is found, save:

- Shrunk input.
- Seed or generation replay info.
- Property and generator version.
- SUT version.
- Actual and expected results.
- Error codes or necessary sanitized logs.

Add this example to the regression corpus so the defect does not return when generators or code change.

## 13. Reproducibility and complexity control

Generators must explore broad data while ensuring failures remain reproducible.

### 13.1. Seeds and replay

Record the seed or full input data when a test fails. Seed alone may be insufficient if generator algorithms, library versions, or generation order change; saving the shrunk example makes replay more resilient.

### 13.2. Controlling size

Set limits for:

- Generation iteration count.
- String length.
- Collection item count.
- Recursive object depth.
- Byte size.
- Number of requests or steps in a sequence.

Limits should reflect contracts, performance goals, and environments. Avoid letting generators build out-of-scope huge structures that slow down the suite or cause flakiness.

### 13.3. Separating execution profiles

Multiple profiles can be maintained:

- **Fast profile:** small run count focusing on common data and key boundaries; runs frequently.
- **Standard profile:** more classes and combinations; runs in the main pipeline.
- **Extended profile:** high run counts, complex data, and controlled fuzzing; runs on schedule or pre-release.

Names and frequencies are project choices. What matters is that each profile has a clear goal and scope, without using a tiny profile to claim full domain exploration.

### 13.4. Avoiding flaky tests

Common causes include wall-clock time, shared data, execution order dependencies, unlogged randomness, unstable dependencies, and generators accidentally producing invalid objects.

Control clocks, fixtures, seeds, and environments; isolate data; wait on conditions rather than fixed sleeps; log full inputs on failure.

## 14. Measuring generator distribution quality

A generator cannot be evaluated solely by iteration count. You need to know which classes it generated and at what frequencies.

### 14.1. Labeling and counting samples

Tag each sample by class or trait:

- Common / typical.
- Boundary minimum / maximum.
- Near boundary.
- Empty / singleton / maximum size.
- Unicode / special format.
- Invalid type / invalid range / invalid relation.
- Scenario or risk ID.

After running, inspect histograms or statistics to confirm the actual distribution matches the designed strategy.

### 14.2. Generator coverage

Track:

- Percentage of samples per equivalence class.
- Occurrence count of each important boundary.
- Number of rule combinations generated.
- Number of samples discarded by constraints.
- Valid vs. invalid ratio.
- Distributions of size, depth, and length.
- Rate of skipped or non-executable tests.

These are sampling quality metrics and do not replace code coverage or requirement coverage.

### 14.3. Using quotas for critical classes

If a class must appear in every run, use quotas or deterministic tests instead of relying on probability. For instance, every suite run must include at least one sample at `min`, `max`, and exact business thresholds.

For common classes, minimum weights can be set. For rare high-impact classes, use dedicated tests or guaranteed quotas.

### 14.4. Monitoring rejection rate

If a generator creates 10,000 samples and 9,900 get filtered out, the strategy may be inefficient. Review how data is constructed and switch to generating directly from the valid domain or decomposing into conditional generators.

A high rejection rate can also signal conflicting constraints or a smaller feasible domain than expected. Investigate before raising iteration counts.

## 15. Example: designing a generator for orders

Suppose an illustrative contract specifies:

- Orders contain 1 to 20 line items.
- Each line has an identifier string SKU, quantity from 1 to 100, and non-negative unit price.
- Total equals the sum of `quantity × unitPrice` across lines under defined decimal rules.
- Address belongs to a supported area.
- Shipping fee is waived when subtotal is 500,000 VND or above.
- A promo code can be applied if unexpired and meeting its conditions.

These are illustrative example rules. Real projects must use approved schemas and business rules.

### 15.1. Identifying scenarios and data classes

| Component | Common Data | Required Boundary Data |
|---|---|---|
| Line count | 1–5 lines | 1 and 20; 0 and 21 for invalid |
| Quantity | 1–3 | 1, 100; 0, 101 for invalid |
| Unit price | Typical price levels | 0, min price, max price, precision limit |
| SKU | Common code strings | Min/max length, leading zeros, invalid chars |
| Subtotal | Below threshold and normal levels | 499,999, 500,000, 500,001 |
| Address | Common supported regions | Region boundaries, unsupported regions |
| Coupon | Valid code and no code | Expiring right at test instant, unmet conditions |

### 15.2. Structurally generating valid orders

Pseudocode:

```text
valid_order():
    line_count = weighted_choice(
        common: integer(1, 5),
        boundary: one_of(1, 20),
        other_valid: integer(6, 19)
    )

    lines = repeat line_count times:
        sku = valid_sku()
        quantity = weighted_choice(
            common: integer(1, 3),
            boundary: one_of(1, 100),
            other_valid: integer(4, 99)
        )
        unit_price = valid_decimal_price()
        create line(sku, quantity, unit_price)

    address = supported_address()
    subtotal = sum_exact_decimal(lines)
    coupon = coupon_compatible_with(subtotal)

    return order(lines, address, subtotal, coupon)
```

Crucially, the generator picks a coupon compatible with order conditions when the goal is a `valid_order`. If the goal is testing coupon rejection, use a separate generator that creates a valid order and attaches an expired or ineligible coupon.

### 15.3. Generating boundary orders around thresholds

If the smallest unit is 1 VND, build samples with subtotals of exact 499,999, 500,000, and 500,001. Because subtotal is derived from line items, the generator must find a `quantity × unitPrice` combination summing to that exact subtotal or construct a line with an appropriate in-domain value.

Do not directly overwrite the `subtotal` field if the contract requires subtotal to equal the sum of lines. Doing so creates a contradictory object and accidentally tests validation instead of the free-shipping rule.

### 15.4. Generating near-valid orders

To test inconsistent totals:

1. Generate a valid order.
2. Compute reference subtotal from line items.
3. Replace the stored subtotal in the payload with a value off by exactly one smallest unit.
4. Keep SKU, quantity, unit price, and address valid.
5. Send payload and verify the validator rejects it or the server recomputes it per contract.

This is a near-valid generator. It introduces an intentional violation, keeping assertions focused on the subtotal invariant.

### 15.5. Illustrative properties and assertions

For valid orders:

- Parser or API accepts valid data.
- Saved line count equals input line count.
- SKU is preserved verbatim, including leading zeros.
- Total is computed using decimals and the defined formula.
- Shipping fee follows the threshold.
- Every line has quantity in the permitted range.

For near-valid orders:

- Data violating the invariant is rejected or normalized per contract.
- No transaction or order with a wrong total is created.
- Prior state and data remain unchanged outside rules.
- Response indicates the appropriate error if specified by API.

### 15.6. Saving seeds and regression examples

When a property fails, save the seed, shrunk order, generator version, and SUT version. If the defect is a wrong subtotal at the threshold, add a concrete fixture for `499,999`, `500,000`, or `500,001` depending on the failing case. Regression fixtures ensure important scenarios remain tested even if random distributions change.

## 16. Pseudocode example for a mixed generator

A generator can combine common sampling, boundaries, and rare data as follows:

```text
generate_input():
    category = weighted_choice(
        common = 70,
        boundary = 20,
        rare_valid = 10
    )

    if category == common:
        value = generate_from_realistic_distribution()
    else if category == boundary:
        value = choose_boundary_or_neighbor()
    else:
        value = generate_rare_but_valid_value()

    record_category(value, category)
    return value
```

The 70/20/10 weights are illustrative. In real implementations, weights should be configurable and verified via statistics. If a boundary must appear on every run, place it in deterministic tests or a dedicated quota rather than relying on weights.

### 16.1. Scenario-first generation

For objects with many dependent fields, pick a scenario first and then generate data:

```text
scenario = choose_one_of(
    typical_order,
    order_at_free_shipping_threshold,
    order_with_maximum_lines,
    order_with_expired_coupon,
    order_with_inconsistent_total
)

input = build_data_for(scenario)
expected = oracle_for(scenario)
```

The advantage is that every sample has clear semantics and can link to a risk ID. The drawback is maintaining the scenario catalog and ensuring the generator does not favor only a few familiar scenarios.

### 16.2. Combining deterministic examples and random sampling

A suite can run:

1. Deterministic examples for all critical boundaries.
2. Representative scenarios for common flows.
3. Property-based cases with logged seeds.
4. Invalid/near-valid cases per error category.
5. Regression corpus from discovered defects.

This combination preserves stability for critical tests while expanding exploratory coverage.

## 17. Designing oracles for generated data

Generators create many inputs; properties define what must hold for each input. Without a strong oracle, tests simply run lots of data without proving anything.

### 17.1. Invariant-based properties

Examples:

- Total is non-negative if all components are non-negative.
- Stored quantity after creation equals submitted valid quantity.
- Sorting a list does not alter the element multiset.
- Serialize then parse back preserves semantic equivalence.
- Recalculating does not alter data if the operation is idempotent.

### 17.2. Metamorphic relations

When exact outputs are hard to know for every input, verify relationships across runs:

- Adding a line item with positive quantity and positive price does not decrease subtotal.
- Reordering lines does not change total if order has no business significance.
- Repeated normalization yields the same result.
- Adding insignificant whitespace does not change parsed structure.

Only use a relation when confirmed by requirements. For instance, reordering lines may affect processing priority or display, so it is not always invariant.

### 17.3. Oracles independent of generators

Do not use the same calculation function both to generate expected values and to verify actual results if doing so can repeat the same bug. The generator can construct data one way; the oracle should be built from an independently reviewed formula or model.

For example, the generator produces line items. The oracle computes the total in decimals using approved rules. If the SUT shares the same implementation as the oracle, shared defects can make tests pass falsely.

### 17.4. Assertions for invalid inputs

Properties for invalid inputs can include:

- Validation rejects with the matching error type.
- Bad data is not persisted.
- No side effects are created.
- Prior state remains unchanged.
- Error messages do not expose sensitive data.

Do not check only that the SUT does not crash. For a parser, controlled rejection and reporting error locations may be part of the contract.

## 18. Common mistakes in generator design

| Mistake | Consequence | Fix |
|---|---|---|
| Using only uniform random | Boundaries and rare classes rarely appear | Combine stratified, weighted, and boundary sampling |
| Generating only boundary values | Misses typical usage distributions | Reserve weight for realistic data and common scenarios |
| Choosing weights without rationale | Skewed, hard-to-explain generator | Document rationale from risk, business rules, or aggregated data |
| Generating fields independently | Inconsistent objects | Use relational, constraint-aware generators |
| Using overly broad filters | Wasted samples and slow tests | Generate directly from the valid domain |
| Mixing valid and invalid data | Unclear which property applies | Separate generators and label them |
| Violating multiple rules in one sample | Hard to tell which validator failed | Create near-valid samples violating one primary rule |
| Failing to guarantee key boundaries appear | Threshold bugs may be missed | Use quotas or deterministic tests |
| Not recording seeds or inputs on failure | Bugs hard to reproduce | Save seeds, shrunk inputs, and generator versions |
| Shrinker breaks constraints | Shrunk examples no longer reproduce the bug | Preserve valid/invalid generator invariants |
| Not measuring distributions | Unknown which classes the generator produced | Tag samples, collect histograms, and track rejection rates |
| Generating overly large structures | Slow or unstable suite | Cap sizes per contract and profile |
| Using unsuitable production data | Data exposure risk | Use synthetic or de-identified data |
| Overly weak properties | Many samples run without catching discrepancies | Write discriminating invariants and oracles |

## 19. Workflow for building and reviewing generators

A practical workflow per data domain:

1. **Define the contract:** obtain types, domains, limits, relations, and rules from approved sources.
2. **Partition data:** identify common, boundary, rare, and invalid classes.
3. **Select distributions:** apply uniform, weighted, stratified, or scenario-based sampling per objective.
4. **Build valid generator:** produce structurally sound data preserving invariants.
5. **Build boundary generator:** deliberately include thresholds and neighbors.
6. **Build invalid/near-valid generators:** violate each rule individually.
7. **Design shrinker:** preserve conditions necessary to reproduce failures.
8. **Write properties and oracles:** specify results, invariants, or relations to uphold.
9. **Verify generator:** check distributions, classes, quotas, and rejection rates.
10. **Run and save evidence:** record seeds, inputs, actual, expected, and versions.
11. **Add regressions:** store shrunk failing examples in the corpus.
12. **Review periodically:** update as schemas, rules, and operational data evolve.

### 19.1. Generator review questions

- Does the generator create every important class?
- Does common data reflect reasonable use cases and distributions?
- Are boundaries guaranteed to run rather than left to chance?
- Are dependent fields always consistent in the valid generator?
- Do invalid generators isolate the primary cause?
- Does shrinking preserve necessary conditions?
- Can test failures be reproduced from logs or fixtures?
- Are metrics available showing which classes were generated and which are missing?
- Are properties strong enough to catch bugs in that domain?
- Are all distribution or limit assumptions explicitly documented?

## 20. Pre-finalization generator checklist

- [ ] Contracts, schemas, and data limit sources are identified.
- [ ] Equivalence classes and business rules are listed.
- [ ] Common data is grounded or documented as an explicit assumption.
- [ ] Minimum, maximum, just below, right at, and just above thresholds are covered.
- [ ] Rare high-risk classes such as Unicode, large collections, and special timestamps are considered.
- [ ] Valid generator always produces data satisfying required constraints.
- [ ] Invalid generators are separated by violation type and not mixed with valid generators.
- [ ] Cross-attribute data is generated from a model rather than independent random picks.
- [ ] Weights and quotas have rationale and are observable and tunable.
- [ ] Key boundaries have deterministic tests or guaranteed appearance quotas.
- [ ] Filters and rejection rates are controlled.
- [ ] Shrinker preserves validity or target violations.
- [ ] Seeds, shrunk inputs, and generator versions are saved on failure.
- [ ] Properties and oracles verify meaningful outcomes, invariants, or relations.
- [ ] Actual generator distributions are tracked by class.
- [ ] Sizes and complexity are appropriately bounded.
- [ ] Regression corpus holds cases that previously uncovered defects.
- [ ] Test data complies with data protection policies.
- [ ] Generators trace back to requirements, risks, or test conditions.

A good generator does more than generate lots of data. It must generate the right kinds of data, preserve valid relationships, deliberately inject critical boundaries into the suite, and reproduce failures reliably. Combining common distributions with boundary sampling, scenario-based generation, and controlled invalid data lets property-based testing both mirror real system usage and probe points prone to discrepancies. Ultimate value still depends on properties and oracles strong enough to distinguish right behavior from wrong behavior.
