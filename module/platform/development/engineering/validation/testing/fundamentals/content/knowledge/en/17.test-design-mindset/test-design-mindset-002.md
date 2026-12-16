# Equivalence Partitioning for Selecting Input Representatives

## 1. Why Can't We Test Every Input Value?

An account registration API accepts email, password, date of birth, and referral code. If the password field alone allows strings from 8 to 64 characters long, the number of possible values is already huge. When combined with email, date of birth, referral code, account state, and other validation rules, testing every combination by enumerating every value is impossible.

However, many different inputs are processed under the same rule. For instance, if the system accepts passwords from 8 to 64 characters long, valid strings of 12, 20, or 40 characters may traverse the exact same length-validation branch. We can select representative values to test the behavior of that group, then supplement them with boundary values and special conditions.

**Equivalence Partitioning (EP)** is a test design technique that divides an input domain into groups whose values are expected to exhibit similar behavior under the rule being examined. The tester then chooses one or more representative values from each group to reduce the number of test cases while preserving meaningful defect-detection capability.

This technique rests on an assumption that must be examined: if values within a partition are genuinely processed by the same rule, a representative value provides useful evidence for the whole group. This is not a mathematical guarantee that every value in the group works properly. If a partition is defined too broadly or hides an implicit condition, a representative test can miss a defect.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing foundations from error, defect, and failure through verification, validation, test levels, and test types; they learn to design test cases, prepare data and environments, choose manual or automated testing, log defects, and assess coverage by risk. This lesson belongs to the **Test Design Mindset** chapter and focuses on partitioning input domains and choosing representatives with justification rather than picking arbitrary data.

After this lesson, you can:

- Explain the purpose, assumptions, and limitations of equivalence partitioning.
- Identify input domains and divide them into valid/invalid partitions.
- Choose representatives for each partition based on rules, risk, and defect-detection potential.
- Handle missing, null, empty, malformed, wrong-type, and out-of-domain inputs.
- Partition multiple fields that have dependency relationships.
- Combine equivalence partitioning with boundary value analysis and decision tables.
- Evaluate partition coverage and recognize overly broad or overly narrow partitions.
- Convert partitions into test conditions, test cases, and reproducible data.

## 2. Input Domains and Equivalence Partitions

### 2.1. What Is an Input Domain?

An **input domain** is the set of values that a function, API, component, or system can receive within the scope under test. This domain can include:

- Numeric values: quantity, price, rate, score, retry count.
- Strings: name, email, identifier, search query.
- Dates and times: date of birth, expiration date, scheduled timestamp.
- Enums/states: PENDING, CONFIRMED, CANCELLED.
- Structures: JSON objects, lists, files, records.
- Context: user role, tenant, locale, configuration, feature flag.
- Combinations: multiple fields with mutual constraint rules.

An input domain is not just the data type permitted by a programming language. For example, a `quantity` field has an integer type, yet business rules permit only integers from 1 to 20. Values -1 or 0 are valid integers by type, but invalid in the business domain.

### 2.2. What Is an Equivalence Partition?

An **equivalence partition (or equivalence class)** is a group of values expected to go through the same processing rule or yield the same kind of result under the condition being examined.

For example, a product quantity field has the rule:

> Quantity must be an integer from 1 to 20.

The domain can be partitioned into:

| Partition | Value range | Valid? | Representative example |
| --- | --- | --- | --- |
| EP-QTY-01 | Integer from 1 to 20 | Yes | 7 |
| EP-QTY-02 | Integer less than 1 | No | 0 |
| EP-QTY-03 | Integer greater than 20 | No | 21 |
| EP-QTY-04 | Decimal number | No | 2.5 |
| EP-QTY-05 | String or non-numeric type | No | `"abc"` |
| EP-QTY-06 | Missing/null value | Per contract; e.g., invalid | `null` |

Representative 7 is chosen to test the valid partition. Representatives 0 and 21 represent the two invalid integer regions on either side. Wrong-type and missing-value groups should be separated because the system may handle them at different stages.

### 2.3. Partitions Must Tie to a Specific Rule

Two values can be equivalent under one rule yet differ under another rule.

For example, two emails `a@example.com` and `b@example.com` may both belong to the "valid email format" partition. But if the system checks uniqueness, one email might already be registered while the other does not yet exist. Therefore:

- Under the format rule, they belong to the same partition.
- Under the existence/uniqueness rule, they belong to different partitions.

There is no single set of partitions valid for every objective. State clearly whether you are partitioning by validation rule, business rule, state, authorization, dependency, or another condition.

## 3. Valid and Invalid Partitions

Usually both groups must be examined:

- **Valid partitions:** inputs accepted per contract or policy.
- **Invalid partitions:** inputs rejected, normalized, or handled according to a specific error rule.

Do not test only valid data. Many defects surface when data is missing, mistyped, out of range, or contradictory.

### 3.1. Email Field Example

Suppose the application requirements specify:

- Email is a required field.
- Must follow an email format supported by the system.
- Uniqueness checks are case-insensitive.
- An already-registered email cannot be used to create a new account.

Partitions:

| ID | Partition | Representative example | Expected per rules |
| --- | --- | --- | --- |
| EP-EMAIL-01 | Supported format and does not exist yet | `linh@example.com` | Can proceed with registration |
| EP-EMAIL-02 | Supported format but already exists | `used@example.com` | Reject as duplicate |
| EP-EMAIL-03 | Missing email field | Omit `email` key | Reject as missing field |
| EP-EMAIL-04 | Null value | `email: null` | Reject per contract |
| EP-EMAIL-05 | Empty string or whitespace only | `""`, `"   "` | Reject or normalize per policy |
| EP-EMAIL-06 | Invalid format | `"linh-at-example"` | Reject format |
| EP-EMAIL-07 | Wrong data type | `email: 123` | Reject type |

Email formatting in real systems may be more complex than in examples. The test oracle must be based on validation rules supported by the product, not on inventing a custom regular expression and treating it as universal.

### 3.2. Distinguishing Missing, Null, Empty, and Whitespace

These values are often mistakenly merged into one partition:

| Input form | JSON example | Possible meaning |
| --- | --- | --- |
| Missing field | `{}` | Client did not send the property |
| Null | `{"email": null}` | Client explicitly sent null |
| Empty string | `{"email": ""}` | Field present with zero characters |
| Whitespace only | `{"email": "   "}` | Whitespace characters present, no useful content |
| Non-empty string | `{"email": "a@example.com"}` | Value present to validate |

An API may treat these differently—for instance, PATCH may interpret a missing field as "keep unchanged" while null means "clear value." Thus, merge them only if the contract confirms equivalent behavior.

### 3.3. Valid Partitions Can Also Have Multiple Groups

Not all valid inputs share the same behavior. For instance, promo codes might include:

- Percentage voucher.
- Fixed-amount voucher.
- Free-shipping voucher.

All three are valid, yet their formulas and effects differ. Do not lump them all into one "valid voucher" partition if the goal is to verify each benefit type.

## 4. Input Partitioning Process

An applicable workflow:

1. **Identify test object and objective:** which feature, API, or rule needs testing?
2. **Gather test basis:** requirements, acceptance criteria, contracts, policies, schemas, and risks.
3. **List inputs and context:** fields, types, value domains, states, permissions, and dependencies.
4. **Identify processing rules:** which conditions alter the outcome?
5. **Divide domains into partitions:** each group must have reason to believe its values are processed similarly.
6. **Classify valid/invalid:** per contract and business rules.
7. **Select representatives:** prioritize typical values, risks, and defect-revealing values.
8. **Review boundaries and interactions:** add tests at boundaries or key combinations.
9. **Record expected results:** every representative must have an oracle.
10. **Review partitions:** check for missed domains, bad merges, or excessive splitting.

### 4.1. What Should a Partition Table Contain?

| Field | Purpose |
| --- | --- |
| Partition ID | Stable identifier for traceability |
| Input/condition | Field or condition being partitioned |
| Partition definition | Clearly described value range |
| Validity | Valid, invalid, or conditional |
| Representative | Value chosen for testing |
| Expected behavior | Expected outcome |
| Source/oracle | Requirement, policy, or contract |
| Risk/priority | Priority level |
| Notes | Assumptions, limits, or dependent conditions |

You do not need a large document for every field. You can record this directly in a test design or test management tool, provided reviewers understand the selection logic.

## 5. Choosing Representative Values for Each Partition

The goal is to pick a value that represents the partition's rule well. You do not necessarily pick the arithmetic midpoint; consider the partition's shape and conditions.

### 5.1. Choosing Typical Values

For the quantity partition 1 to 20, the value 7 is a typical representative. Values 1 or 20 lie on boundaries and may carry higher defect-detection value; thus boundary tests may also be needed.

For valid emails, pick a simple address matching a supported format. If the product supports Unicode, plus signs in local parts, or subdomains, those cases may warrant separate partitions based on risk.

### 5.2. Do Not Pick Representatives Arbitrarily

For example, picking `1` as the sole representative for all valid quantities might miss defects for larger quantities or when multiplying by unit price. Selecting a typical value checks the basic rule, yet you must consider:

- Domain boundaries.
- Data types.
- Overflow/technical limits.
- Business rules that shift by value.
- Interactions with other fields.

### 5.3. One Partition May Need Multiple Representatives

The assumption "one representative suffices for the whole partition" holds only when values genuinely follow the same logic. Multiple representatives may be needed when:

- Multiple sub-branches exist inside the same partition.
- Arithmetic/overflow risks exist.
- Data has differing formats or encodings.
- Rules vary by tenant, locale, or role.
- Defect history shows bugs clustered in a specific data form.
- Environments or dependencies process values non-uniformly.

For instance, a "valid string" partition may contain ASCII, Unicode, emoji, and combining characters. If the system stores, normalizes, or counts length differently, split by encoding/normalization or pick additional representatives.

### 5.4. Risk-Based Prioritization

When resources are limited, prioritize:

1. Partitions with high consequences if mishandled.
2. Partitions with defect history.
3. Partitions lightly tested or containing many branches.
4. Partitions at external system interfaces.
5. Partitions easily affected by recent changes.

A rare partition tied to authorization or payments may still need dedicated testing even if its probability of occurrence is low.

## 6. Partitioning Numeric Domains

Numeric domains are typically defined by min/max, business limits, sign, numeric type, precision, or relations to other values.

### 6.1. Example Quantity from 1 to 20

| Partition ID | Definition | Basic representative |
| --- | --- | ---: |
| Q-VALID | Integer, 1 ≤ q ≤ 20 | 7 |
| Q-LOW | Integer, q < 1 | 0 |
| Q-HIGH | Integer, q > 20 | 21 |
| Q-FRACTION | Value with fractional part | 2.5 |
| Q-STRING | String | `"5"` |
| Q-NULL | Null | `null` |
| Q-MISSING | Field absent | Omit `quantity` |

If the API automatically coerces the string `"5"` to the number 5, that behavior must be confirmed from the contract. Do not assume wrong types are always rejected.

### 6.2. Partitioning by Sign and Limits

For a non-negative monetary amount with a maximum limit:

- Negative.
- Equal to 0.
- Positive within normal domain.
- Exactly at limit.
- Over limit.
- Wrong type or unrepresentable.

These groups can be subdivided further if rules permit 0 but disallow values below a minimum fee, or have a separate free tier.

### 6.3. Do Not Confuse Partitioning with Boundary Value Analysis

Equivalence partitioning selects representatives from groups. Boundary Value Analysis (BVA) focuses on values at or near the borders between groups.

For the domain 1–20:

- EP might select 7 for the valid partition, 0 for the low partition, and 21 for the high partition.
- BVA adds 1, 2, 19, 20, or values adjacent to boundaries per the chosen technique/strategy.

The two techniques complement each other. Never claim EP automatically covers boundaries sufficiently merely because every partition has a representative.

## 7. Partitioning Strings and Structured Data

Strings are not split solely into "valid" and "invalid." Examine formatting rules, length, encoding, characters, normalization, and context.

### 7.1. Display Name Example

Suppose a display name:

- Is required.
- After trimming whitespace, has 2 to 50 characters.
- Allows letters, spaces, hyphens, and Vietnamese characters.
- Disallows whitespace-only strings.

Partitions:

| ID | Partition | Representative |
| --- | --- | --- |
| NAME-01 | Valid, typical length and allowed characters | `Nguyễn An` |
| NAME-02 | Missing field | Omit key |
| NAME-03 | Null | `null` |
| NAME-04 | Empty/whitespace after trim | `"   "` |
| NAME-05 | Below minimum length | `"A"` |
| NAME-06 | Above maximum length | 51-character string |
| NAME-07 | Contains forbidden characters | `"An@123"` |
| NAME-08 | Unicode/combining marks needing verification | Name using combining characters via supported input method |

What "character" means could be byte, code point, or grapheme cluster. If requirements do not specify, clarify with the owner; do not treat one programming language's string length as the product rule.

### 7.2. File Upload

For document upload functionality, you can partition along:

- Supported MIME types/extensions.
- Size within limit, 0 bytes, over limit.
- Valid file, corrupted file, file whose content mismatches declared type.
- Filenames with special characters or invalid paths.
- Contents with macros/scripts if security rules apply.
- Duplicate filenames or duplicate checksums.

A `.pdf` file with the right extension whose content is not actually PDF may fall into a different partition from a valid PDF. Do not rely solely on filename.

## 8. Partitioning Dates, Times, and Durations

Date/time domains often have borders around effective dates, timezones, holidays, deadlines, and business calendars.

Example voucher valid from 00:00 on Dec 1 until before 00:00 on Jan 1 in a defined timezone:

| Partition | Representative | Behavior |
| --- | --- | --- |
| Before start date | Nov 30 23:59:59 | Not yet active |
| Within validity period | Dec 15 12:00 | Active |
| Exact start instant | Dec 01 00:00 | Per confirmed inclusive rule |
| Exact end instant | Jan 01 00:00 | Expired if end is exclusive |
| After validity period | Jan 01 00:00:01 | Expired |
| Invalid format/unparseable | `"31/13/2026"` | Reject per contract |
| Missing/null | Omit date or send null | Per required/optional field rules |

For dates and times, record timezone and precision (seconds, milliseconds). Two seemingly identical timestamps may represent different instants if one side uses UTC and the other uses local timezone.

## 9. Partitioning Enums, States, and Roles

For an enum field, values can be divided by supported states, unsupported values, missing, and wrong types. Yet valid states also depend on the action and current state.

### 9.1. Order State Example

Suppose an endpoint allows viewing details of orders in any business state:

| Partition | State | Expected |
| --- | --- | --- |
| ORDER-01 | PENDING_PAYMENT | Return details per contract |
| ORDER-02 | PAID | Return details per contract |
| ORDER-03 | CANCELLED | Return details per contract |
| ORDER-04 | REFUNDED | Return details per contract |
| ORDER-05 | Unsupported enum | Reject or handle legacy data per policy |
| ORDER-06 | Null/missing | Reject or use default per contract |

If the endpoint is "cancel order," the states are no longer equivalent: PENDING_PAYMENT, PAID, CANCELLED, and SHIPPED may have different cancellation rules. In that case, partition by **action + state**, not just enum value.

### 9.2. Role Partitioning

Example report-viewing feature:

- Admin has permission to view the entire tenant.
- Manager views only assigned branches.
- Staff views only granted reports.
- Guest has no permission.

Do not lump all "authorized" roles into one partition if data scopes differ. Consider role, resource ownership, tenant, and policy.

## 10. Partitioning Multiple Dependent Fields

A common mistake is partitioning each field independently while ignoring inter-field constraints.

For example, a booking-creation API takes:

- `customer_type`: MEMBER or GUEST.
- `membership_id`: member ID.
- `slot_status`: OPEN or CLOSED.
- `quantity`: number of booked slots.

If MEMBER requires a `membership_id` while GUEST must not send `membership_id`, then the validity of `membership_id` depends on `customer_type`.

### 10.1. Relationship Table

| Customer type | Membership ID | Slot status | Expected |
| --- | --- | --- | --- |
| MEMBER | Valid | OPEN | Can proceed |
| MEMBER | Missing | OPEN | Reject for missing membership |
| MEMBER | Non-existent | OPEN | Reject per contract |
| GUEST | Missing | OPEN | Can proceed |
| GUEST | Provided | OPEN | Reject or ignore per confirmed policy |
| MEMBER/GUEST | Per type | CLOSED | Reject because slot is closed |

A partition of membership ID cannot be evaluated independently without knowing customer type.

### 10.2. When to Combine with a Decision Table?

When the outcome depends on multiple conditions, a decision table is usually better than mechanically listing every partition combination.

Example refund authorization:

| Role | Payment state | Refund window | Result |
| --- | --- | --- | --- |
| Admin | CAPTURED | Within window | Allowed if policy allows |
| Staff | CAPTURED | Within window | Allowed only within authority scope |
| Guest | CAPTURED | Within window | Reject |
| Admin | REFUNDED | Within window | Do not refund twice |
| Admin | CAPTURED | Outside window | Reject or require special approval |

It is unnecessary to test every role × payment state × time window combination if some combinations are impossible or meaningless. Identify valid combinations per business rules.

### 10.3. Reducing Combinations Without Missing Key Interactions

When there are many fields, combination counts grow rapidly. You can:

- Test basic partitions first.
- Use decision tables for interacting conditions.
- Use pairwise/combinatorial testing for suitable configuration combinations.
- Prioritize high-risk or defect-prone combinations.
- Exclude impossible combinations per business model, recording the reason.

EP reduces values within each domain; it does not solve the full multi-dimensional combination problem on its own.

## 11. Choosing Number of Representatives and Partition Coverage

### 11.1. Is One Representative per Partition Enough?

Use a single representative only when:

- Values in the partition truly follow the same rule.
- There are no sub-branches by value or context.
- Risk of variation within the partition is low.
- Defect history does not indicate splitting is needed.
- Boundaries are handled with appropriate techniques.

Select multiple representatives when there are:

- Typical values and special-risk values.
- Differences in formatting/encoding.
- Arithmetic limits or large data.
- Multiple policy versions or tenants.
- External dependencies that might behave unevenly.

### 11.2. Partition Coverage

A simple metric:

\[
\text{Partition Coverage} =
\frac{\text{Number of partitions executed by at least one test}}
{\text{Total number of identified partitions}}
\times 100\%
\]

For instance, if 8 partitions exist and 6 have been tested, partition coverage is 75%.

This metric has limitations:

- It does not reflect the number of representatives in each partition.
- It does not evaluate oracle or assertion quality.
- It does not prove every value in the partition works.
- It does not fully reflect combinations across multiple fields.
- It does not distinguish risk if all partitions are weighted equally.

Therefore, also report whether high-priority partitions have been tested, which tests PASS/FAIL/BLOCKED, and remaining risks.

### 11.3. Coverage by Risk

Risk can be attached to partitions:

| Partition | Risk | Priority | Status |
| --- | --- | --- | --- |
| Existing email | Duplicate account creation, identity impact | High | PASS |
| Malformed email | Invalid data | Medium | PASS |
| Unicode email | Normalization and compatibility differences | Medium | NOT RUN |
| Missing email | Required field bypassed | High | PASS |

High overall partition coverage can still leave a High-risk partition uncovered. Do not use an aggregate percentage to mask critical risk gaps.

## 12. Combining EP with Boundary Value Analysis

EP and BVA are usually used together:

- EP divides the domain into equivalent groups.
- BVA picks values at or near borders between groups.

Example valid quantity 1–20:

| Group | EP representative | Possible BVA boundary values |
| --- | ---: | --- |
| Valid | 7 | 1, 2, 19, 20 |
| Below domain | 0 | 0, optionally -1 if negative handling needs checking |
| Above domain | 21 | 21, optionally 22 |

Specific value sets depend on the chosen BVA technique and risk. EP does not replace BVA; testing representative 7 does not prove proper handling at 1 or 20.

### 12.1. Boundaries Can Lie Between Two Valid Partitions

Not every boundary separates valid from invalid. Example tier-based discount:

- Bronze: 0%.
- Silver: 5%.
- Gold: 10%.

Tier thresholds can create borders between two partitions that are both valid. Test below, at, and above thresholds if tier determination involves numeric conditions.

## 13. Combining EP with State Transition Testing

When inputs include state, partitions should tie to current state and action.

Example:

~~~text
Current state: PENDING_PAYMENT
Action: confirm_payment
Result: PAID

Current state: PAID
Action: confirm_payment again
Result: no duplicate side effects; response per idempotency contract

Current state: CANCELLED
Action: confirm_payment
Result: handle late callback per policy; do not transition state unlawfully
~~~

State values cannot be partitioned solely by name. A state transition model is needed to identify valid and invalid state × action combinations.

## 14. Data Partitioning for APIs and Files

### 14.1. API Requests

For an API, examine each field:

- Is it required?
- Is there a default?
- Type and value range?
- Is it normalized?
- Does it relate to other fields?
- Does it depend on permissions or resource state?
- How does the system handle unknown fields?

Example request:

~~~json
{
  "quantity": 3,
  "coupon_code": "SAVE10",
  "delivery_method": "STANDARD"
}
~~~

Partitions can include valid/out-of-range/wrong-type quantity; valid/expired/non-existent/inapplicable coupon; supported/unsupported delivery method. However, a valid coupon might not apply to a specific delivery method. Check interactions if requirements specify them.

### 14.2. File Uploads

For uploads, partition across multiple dimensions:

| Dimension | Example partitions |
| --- | --- |
| Format | Valid PDF, supported image, unsupported MIME, spoofed extension |
| Size | 0 bytes, within limit, exact max, over max |
| Content | Valid file, corrupted file, content mismatching MIME |
| Filename | Normal name, Unicode, special characters, unusual paths |
| Security | Clean file, file with macros/scripts, content needing scanning |

A single representative test for "valid PDF" does not prove all PDF versions, encodings, or file structures are supported. Define product scope and prioritize by risk.

## 15. Common Equivalence Partitioning Mistakes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| Splitting only into valid/invalid | Merges distinct behaviors into one group | Split by processing rule and expected result |
| Choosing random representatives | Fails to check risks or typical data | Choose by policy, boundaries, defect history, and risk |
| Merging missing/null/empty | Misses contract differences | Separate if system handles them differently |
| Partitioning fields independently | Misses inter-field relationships | Use decision tables and condition combinations |
| Assuming one representative proves the whole class | Overgeneralized conclusions | State assumptions and add representatives by risk |
| Skipping boundary checks | Misses comparison operator or rounding bugs | Combine with BVA |
| Creating too many tiny partitions | Bloated, hard-to-maintain suite | Merge when justified by same rule; keep important partitions |
| Using data type instead of business domain | Accepts business-invalid values | Partition by contract and policy |
| Ignoring state | Same input yields different outcomes by state | Partition by state × action |
| Treating partition coverage as full quality | Ignores oracles, assertions, and risk | Combine with risk coverage and evidence quality |

## 16. Practice Workflow and Partition Table Template

### 16.1. Table Template

~~~text
Feature / API:
Requirement / Policy:
Test objective:

Input field / condition:
Domain:

Partition ID:
Definition:
Valid / Invalid:
Representative value:
Expected behavior:
Boundary cases:
Related partitions / dependencies:
Risk / priority:
Evidence / test case ID:
Assumption / notes:
~~~

### 16.2. Condensed Example for Quantity

| Partition ID | Definition | Representative | Expected | Test ID |
| --- | --- | ---: | --- | --- |
| QTY-01 | Integer 1–20 | 7 | Accept | TC-QTY-01 |
| QTY-02 | Integer < 1 | 0 | Reject | TC-QTY-02 |
| QTY-03 | Integer > 20 | 21 | Reject | TC-QTY-03 |
| QTY-04 | Decimal | 2.5 | Reject per contract | TC-QTY-04 |
| QTY-05 | String | `"3"` | Reject or convert per contract | TC-QTY-05 |
| QTY-06 | Null/missing | `null` / missing key | Per required field rules | TC-QTY-06 |

If requirements specify different limits by customer type or item, add conditions and interaction partitions.

### 16.3. Review Before Finalizing

Ask:

- Does each partition have a non-overlapping definition or an explanation when overlapping?
- Do partitions cover the relevant domain?
- Are valid and invalid distinguished?
- Does any group contain multiple different processing branches?
- Does the representative actually lie inside the partition?
- Do boundaries need separate tests?
- Are interactions between fields considered?
- Do expected results have a source?
- Are any High-risk partitions missing tests?

## 17. Practice Exercises

### Exercise 1 — Partitioning Quantity

An ordering API requires `quantity` to be an integer from 1 to 20. Identify at least six partitions and choose representatives.

**Hint:** Valid integer; integer below 1; integer above 20; decimal; string; null; missing. Pick values such as 7, 0, 21, 2.5, `"3"`, null, and omitting the field. Confirm contract handling for strings.

### Exercise 2 — Partitioning Email

A registration form requires email to be mandatory, in a supported format, and not yet existing. Create valid and invalid partitions.

**Hint:** New email in valid format; existing email; missing; null; empty; whitespace; invalid format; wrong type. If Unicode or case normalization needs testing, consider separate partitions per contract.

### Exercise 3 — Spotting Overly Broad Partitions

A tester records only two partitions: "valid voucher" and "invalid voucher." The system has percentage vouchers, fixed-amount vouchers, free-shipping vouchers, expired vouchers, and already-used vouchers.

Propose how to re-partition.

**Hint:** Split valid voucher types because calculation behaviors differ; split expired, used, non-existent, and inapplicable due to product/customer conditions. Optionally add combinations with order value.

### Exercise 4 — Multi-Field Partitioning

An API accepts `customer_type` and `membership_id`. MEMBER requires an existing ID; GUEST has no ID.

Design a partition table and expected results.

**Hint:** MEMBER + valid ID; MEMBER + missing/null; MEMBER + non-existent ID; GUEST + missing; GUEST + ID provided (confirm reject/ignore per policy); unsupported customer_type.

### Exercise 5 — Combining EP and BVA

A fee is waived if the subtotal is 400,000 VND or higher. State the equivalence partitions and boundary values.

**Hint:** Below 400,000; 400,000 and above; add 399,999, 400,000, and 400,001. Confirm currency units and rounding rules if inputs can have decimals.

### Exercise 6 — Assessing Coverage by Risk

An API has 10 partitions, 3 of which are High risk. The test suite ran 8 partitions, but 1 High-risk partition has not run yet.

Calculate partition coverage and explain why it is not yet safe to conclude scope is covered.

**Hint:** Coverage = 8/10 = 80%. However, one High-risk partition lacks evidence; state its status, reason, and next decision explicitly. Overall percentage does not replace risk coverage.

## 18. Checklist for Applying Equivalence Partitioning

- [ ] Test object, objective, and test basis are identified.
- [ ] Input domain and relevant conditions/context are listed.
- [ ] Partitions are split by behavior/processing rule, not solely by data type.
- [ ] Valid and invalid partitions are considered.
- [ ] Missing, null, empty, whitespace, and wrong type are distinguished where needed.
- [ ] Dependent fields or interacting conditions are modeled.
- [ ] Each partition has a representative within the defined domain.
- [ ] Representatives are chosen based on typical values, risk, and defect history.
- [ ] Partitions with multiple branches are split or given additional representatives.
- [ ] Boundary Value Analysis is combined at key borders.
- [ ] Expected results have clear oracles and sources.
- [ ] Partition coverage and risk coverage are reported separately.
- [ ] Limitations of the equivalence assumption are documented.

## 19. Takeaway

**Equivalence partitioning reduces test counts by grouping inputs expected to share similar behavior and picking representatives for each group.** This technique works when partitions are grounded in requirements, contracts, and actual processing rules—not when grouping data solely because they share a type.

Examine both valid and invalid partitions, distinguish missing/null/empty values, analyze relationships across multiple fields, and combine with BVA at key boundaries. A single representative only provides evidence for the partition assumption; choose additional representatives when there are multiple branches, high risk, or differing data forms. **Good partitioning makes a test suite leaner while keeping focus on the behavior and risks that must be verified.**
