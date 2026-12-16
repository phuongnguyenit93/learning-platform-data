# Boundary Values and Error-Prone Points at Borders

## Learning Objectives

Many software defects do not appear at a typical value, but cluster where rules change: right at the minimum, right at the maximum, when validity begins, at the transition point between two states, or at the exact item count where the system switches how it behaves. A condition using greater-than instead of greater-than-or-equal-to can let every ordinary case pass while failing at the exact threshold.

Boundary value analysis helps select data near borders to detect this class of bugs. The technique applies beyond numbers; it is also valuable for string lengths, dates and times, item counts, storage limits, pagination, states, and business rules.

After this lesson, learners can:

- Explain boundary values, value domains, and transition points between domains.
- Identify lower boundaries, upper boundaries, inclusive boundaries, and exclusive boundaries from requirements.
- Design test cases at the boundary, just below the boundary, and just above the boundary.
- Distinguish boundary value analysis from equivalence partitioning and special-case testing.
- Apply boundary analysis to numbers, strings, dates/times, collections, pagination, limits, and states.
- Recognize defects caused by comparisons, rounding, data types, units, timezones, and empty-value handling.
- Select boundary test scope by risk, define expected results, and record evidence.

## 1. What Is a Boundary Value?

A **boundary value** is a value lying on or near the border between domains where the system applies different rules. **Boundary Value Analysis (BVA)** is a test design technique focused on those values.

For example, a form accepts ages from 18 to 60, inclusive of both endpoints. The valid domain is:

    18 <= age <= 60

The important points are:

- 17: just below the lower boundary, invalid.
- 18: right at the lower boundary, valid.
- 19: just above the lower boundary, valid.
- 59: just below the upper boundary, valid.
- 60: right at the upper boundary, valid.
- 61: just above the upper boundary, invalid.

If a developer writes `age > 18` instead of `age >= 18`, 19 and typical values may still be accepted, while age 18 is wrongly rejected. If the upper condition is written `< 60` instead of `<= 60`, age 60 is rejected. Testing a few values in the middle of the domain will not catch these bugs.

### 1.1. Borders Create Changes in Behavior

A border can separate:

- Valid and invalid.
- Allowed and rejected.
- Free and paid.
- One tax tier and another tax tier.
- State before and after an event.
- Current page of data and the next page of data.
- Accepted file and oversized file.
- Remaining quota and exhausted quota.

What needs checking is not only the number on the boundary. Verify how the system behaves immediately before and immediately after the boundary, because comparison operators, type conversions, rounding, or processing order can introduce discrepancies.

### 1.2. A Boundary Is Not Necessarily an Integer

A boundary can be:

- A monetary amount with decimals.
- A timestamp precise to the millisecond.
- String length measured in characters, bytes, or graphemes.
- File size measured in bytes.
- Number of records on a page.
- A state such as Pending Payment transitioning to Paid.
- A business condition such as remaining attempts dropping from 1 to 0.

Before choosing data, confirm the exact unit and representation of the domain.

## 2. Identifying Value Domains and Boundary Types

Before writing test cases, convert the requirement into an explicit expression or rule.

### 2.1. Inclusive and Exclusive Boundaries

These two rules differ:

| Rule | Expression | Exact boundary value |
| --- | --- | --- |
| Both endpoints inclusive | min <= x and x <= max | min and max are valid |
| Both endpoints exclusive | min < x and x < max | min and max are invalid |

Mixed rules are also common:

- `min <= x < max`: lower boundary inclusive, upper boundary exclusive.
- `min < x <= max`: lower boundary exclusive, upper boundary inclusive.

Do not guess comparison operators from natural-language phrasing like "above," "from," "to," or "no more than" when policy does not define them clearly. For example, "from age 18" usually implies inclusive 18, yet if legal or business rules calculate age from date of birth, confirm the exact age-determination rule.

### 2.2. Lower, Upper, and Internal Boundaries

- **Lower boundary:** the lowest point where a domain begins.
- **Upper boundary:** the highest point where a domain ends.
- **Internal boundary:** a transition point between two sub-domains or rules inside the overall data domain.

Example shipping fee schedule:

| Order value | Shipping fee |
| --- | ---: |
| Under 500,000 VND | 30,000 VND |
| From 500,000 to under 1,000,000 VND | 15,000 VND |
| 1,000,000 VND and above | 0 VND |

Here there are two internal boundaries: 500,000 and 1,000,000 VND. Both must be tested from both sides, not just the minimum and maximum of the entire domain.

### 2.3. Continuous and Discrete Domains

For discrete domains like integer product quantities, adjacent values are typically `n-1`, `n`, and `n+1`. For continuous domains like monetary amounts with decimals or time, "just below" and "just above" depend on the precision accepted by the system.

Examples:

- Integer quantity: 0, 1, 2.
- Money accurate to 0.01: 99.99; 100.00; 100.01.
- Time accurate to the second: 09:59:59; 10:00:00; 10:00:01.

If the system stores money in whole VND units, do not invent 99.99 VND if that value cannot be represented or is invalid under the contract.

## 3. Selecting Values to Test

A common approach picks the value just below the boundary, right on the boundary, and just above the boundary. For a boundary at `B` and smallest valid resolution `delta`:

    B - delta, B, B + delta

`delta` is not always 1. It depends on data type, unit, and rounding rules.

### 3.1. Two-Value BVA

Some basic approaches pick two values on either side of a boundary:

- One value just inside the valid domain.
- One value just outside the valid domain.

Example valid domain from 1 to 100:

| Boundary | Inside domain | Outside domain |
| --- | ---: | ---: |
| Lower boundary | 1 | 0 |
| Upper boundary | 100 | 101 |

This selection is useful when focusing on valid/invalid borders with fewer test cases.

### 3.2. Three-Value BVA

For each boundary, test both sides and the boundary point itself:

| Boundary | Just below | At boundary | Just above |
| --- | ---: | ---: | ---: |
| Lower boundary 1 | 0 | 1 | 2 |
| Upper boundary 100 | 99 | 100 | 101 |

This approach catches off-by-one errors and special handling at the exact transition point. When risk is high, data is non-integer, or multiple conditions interact, three values usually provide stronger evidence.

### 3.3. Example: Display Name Length

Requirement: display name must be from 2 to 30 characters long, inclusive of both endpoints.

| Data | Length | Purpose | Expectation |
| --- | ---: | --- | --- |
| A | 1 | Just below lower boundary | Reject |
| AB | 2 | Exact lower boundary | Accept |
| ABC | 3 | Just above lower boundary | Accept |
| 29 characters | 29 | Just below upper boundary | Accept |
| 30 characters | 30 | Exact upper boundary | Accept |
| 31 characters | 31 | Just above upper boundary | Reject |

With Unicode, clarify how "character" is counted. An accented letter may consist of multiple code points; an emoji may consist of multiple code points or a zwj sequence. If the product counts bytes, code points, or grapheme clusters differently, expected results must reflect the confirmed definition.

### 3.4. Do Not Pick Only Round Numbers

Values like 10, 20, or 50 are easy to test but do not necessarily sit near borders. If a requirement has a threshold of 10,000, test around 10,000 rather than only trying 1,000 and 20,000. Data must be chosen to distinguish the two sides of the rule.

## 4. Boundary Value Test Design Process

You can apply this process to each requirement:

1. **Read the basis:** identify the requirement, rule, or contract defining the domain.
2. **Clarify units:** integer, decimal, byte, character, day, timestamp, or element count.
3. **Identify domains:** valid, invalid, and domains with differing behavior.
4. **List borders:** lower boundary, upper boundary, and every internal transition point.
5. **Determine delta:** smallest legally representable increment on either side.
6. **Choose value sets:** below boundary, at boundary, above boundary; add far-from-boundary cases if risk demands.
7. **Define oracle:** independent expected result for each value.
8. **Prepare data and state:** ensure exact boundary values can be set up.
9. **Execute and record evidence:** save inputs, version, result, state, and observed data.
10. **Assess gaps:** check whether any boundary, domain, or interaction remains untested.

~~~mermaid
flowchart TD
    R[Requirement / rule] --> U[Clarify unit and precision]
    U --> P[Split domains and identify boundaries]
    P --> D[Select below, at, and above boundary]
    D --> O[Define expected result]
    O --> T[Prepare data and environment]
    T --> E[Execute and collect evidence]
    E --> A[Evaluate results and gaps]
    A -->|Missing boundary or risk found| P
    A -->|Sufficient within scope| C[Bounded conclusion]
~~~

## 5. End-to-End Example: Free-Shipping Threshold

Suppose the confirmed requirements are:

- Standard-zone orders with merchandise value under 500,000 VND pay a 30,000 VND fee.
- Orders with merchandise value of 500,000 VND or more receive free shipping.
- The threshold value is merchandise total after product discounts, before shipping fee.
- Cancelled orders incur no shipping fee.

### 5.1. Identify Domains and Boundary

First domain: merchandise value less than 500,000 VND.

Second domain: merchandise value greater than or equal to 500,000 VND.

The transition boundary is 500,000 VND. If the smallest accepted unit is 1 VND, the values to test are 499,999, 500,000, and 500,001 VND.

### 5.2. Concrete Test Cases

| Test ID | Merchandise value | Condition | Expected fee |
| --- | ---: | --- | ---: |
| SHIP-BVA-01 | 499,999 VND | Standard zone, valid order | 30,000 VND |
| SHIP-BVA-02 | 500,000 VND | Standard zone, valid order | 0 VND |
| SHIP-BVA-03 | 500,001 VND | Standard zone, valid order | 0 VND |

Cases should use isolated data or be reset so results do not depend on prior runs. Verify the displayed fee, the fee in persisted order data, and the final total.

### 5.3. Check Assumptions That Could Skew Results

Before running, clarify:

- Does the threshold amount include tax?
- Are product discounts deducted before checking the threshold?
- Do order-wide promo codes affect the threshold?
- Do other delivery zones have separate rules?
- Is the fee recalculated when quantity or promo codes change?
- Must cancelled or refunded orders reverse the fee?

These questions can reveal extra business borders. BVA is only effective when domains and rules are identified accurately.

## 6. Multiple Boundaries and Multiple Domains

A feature may have more than one border. Testing only the global minimum and maximum can miss internal transition points.

### 6.1. Multiple Price Tiers

Suppose service fees follow three tiers:

| Value range | Fee |
| --- | ---: |
| 0 to under 1,000,000 VND | 20,000 VND |
| 1,000,000 to under 5,000,000 VND | 10,000 VND |
| 5,000,000 VND and above | 0 VND |

Important boundaries are 1,000,000 and 5,000,000 VND. With 1 VND resolution, test:

- 999,999; 1,000,000; 1,000,001.
- 4,999,999; 5,000,000; 5,000,001.

If there are global minimum or maximum order limits, test those boundaries as well.

### 6.2. Non-Contiguous Intervals

Some rules have excluded gaps. For example, booking hours are accepted from 08:00 to 11:30 and 13:00 to 17:00, not during break hours. Transition points include:

- 07:59:59 / 08:00:00.
- 11:30:00 / 11:30:01.
- 12:59:59 / 13:00:00.
- 17:00:00 / 17:00:01.

You cannot model this rule with a single continuous interval. List every domain and each of its boundaries.

### 6.3. Intersecting Boundaries Across Rules

An order might simultaneously cross a free-shipping threshold and a discount threshold. For example, a discount drops merchandise total from 510,000 to 499,999 VND. In that case, the order of applying the discount and calculating the fee can alter the outcome. Test design must clarify which rule applies first and test values on both sides of both thresholds.

When two conditions can interact, beyond separate BVA per variable, consider decision tables or combinatorial testing to examine intersections.

## 7. Boundaries with Numbers, Money, and Calculations

Common defects include wrong comparison operators, overflow, integer division, premature rounding, mismatched units, and inconsistent precision.

### 7.1. Integers and Limits

For quantity allowed from 1 to 100:

| Value | Expectation |
| ---: | --- |
| 0 | Reject |
| 1 | Accept |
| 2 | Accept |
| 99 | Accept |
| 100 | Accept |
| 101 | Reject |

Beyond business domains, check data type or storage limits. If an API accepts 32-bit integers, values outside the representable range may trigger a different error from values outside business limits. Do not conflate these two boundary types into one expected result.

### 7.2. Money and Precision

For currency, know:

- Smallest accepted unit.
- Whether fractional parts are supported.
- Rounding per line item or after summing.
- Rounding mode: half-up, half-even, or another rule.
- Minimum and maximum limits.
- Whether currency conversion or exchange rates at transaction time apply.

For example, if values store 2 decimal places and the threshold is 100.00, test 99.99; 100.00; 100.01. But if the system only accepts whole VND, choose 99; 100; 101 per valid unit.

### 7.3. Calculations Near Boundaries

A calculation can push a result across a boundary even when each input field individually lies inside the domain. Examples:

- Quantity × unit price exceeds total amount limit.
- Tax and fees push total past transaction limit.
- Summing multiple items causes overflow.
- Pro-rata division produces a result just below or above a threshold.

Check both inputs and post-calculation results. Expected results should be computed independently using the same precision rules.

## 8. Boundaries of Strings, Files, and Collections

### 8.1. String Length

If username allows 3 to 20 characters, select 2, 3, 4, 19, 20, and 21 characters. Clarify whether the system counts:

- Bytes in an encoding.
- Unicode code points.
- Grapheme clusters perceived by users as one character.
- Platform or database character units.

Strings with combining marks and emoji are useful test data if the product supports Unicode. A string of 20 visible characters can have more than 20 code points or bytes.

### 8.2. File Size

If file upload allows up to 10 MB, clarify whether MB means 10,000,000 bytes or MiB means 10,485,760 bytes. Then choose:

- One unit less than the limit.
- Exactly at the limit.
- One unit more than the limit.

Besides size, test file type, actual content, empty file, corrupted file, and extension mismatched with content. A file of valid size can still be invalid because of format.

### 8.3. Item Counts

If a list allows at most 50 items, test 49, 50, and 51 items. Observe:

- Does the API accept exactly 50 items?
- Does the UI render all of them?
- Does the system silently truncate or drop any items?
- When adding the 51st item, is there a clear message?
- Is previously saved data partially altered when the request is rejected?

For lists with a minimum limit, test empty, exact minimum, and just above minimum.

## 9. Time and Date Boundaries

Time borders are error-prone due to timezones, precision, calendars, daylight saving time in some regions, and phrasing like "until end of day."

### 9.1. Validity Start and End Instants

Suppose a promo code is valid from 00:00 on June 1 through end of day June 30 in Vietnam time. Determine whether the system stores instants in UTC or local time and how "end of day" is represented.

Points to test:

- Immediately before start time.
- Exact start time.
- Immediately after start time.
- Immediately before end time.
- Exact end time per definition.
- Immediately after end time.

If the system stores milliseconds, tests should use that resolution. If it stores dates only, do not assert second-level expectations unsupported by the system.

### 9.2. Date Ranges

For a report filter from date A to date B, determine whether endpoints are inclusive. For example, does a report from 01/06 to 30/06 include transactions throughout all of 30/06? If the backend uses a half-open interval `[start, end)`, `end` may need to map to the start of the next day.

Tests should include transactions:

- Just before range start.
- Exact range start.
- Inside range.
- Just before range end.
- Exact range end per contract.
- Just after range.

### 9.3. Timezones and Day Rollovers

An event near midnight can fall on different calendar days depending on timezone. Verify:

- User timezone and server timezone.
- How timestamps are stored.
- How dates are displayed.
- Date filters and daily aggregations.
- Expiration or quota reset instants.

Do not use a personal workstation clock as an oracle if the system specifies a different time source. Use controllable clocks or reproducible timestamp data where the architecture supports it.

## 10. Pagination, Quota, and Service Limit Boundaries

### 10.1. Pagination

If an API returns at most 20 records per page, test datasets with 0, 1, 19, 20, 21, and 40 records. Verify:

- Record count per page.
- Total pages and last page index.
- Whether first/last records are duplicated or skipped.
- Empty pages and pages past the last page.
- Stable ordering when records share identical sort keys.

### 10.2. Quota and Retry Counts

If an account allows up to 5 failed attempts:

- Before the 5th attempt, the account may still try per policy.
- The 5th attempt may be the lock transition point, depending on requirements.
- The 6th attempt must be handled under the locked state.

Clarify when the counter increments: only on authentication failure, whenever a request hits the server, or even on network errors. Verify under what conditions the counter resets.

### 10.3. Rate Limits

If an API permits 100 requests per time window, test:

- 99th request.
- 100th request.
- 101st request.
- Window reset point.
- Requests right before and right after reset.

Expected results depend on the limiting algorithm: fixed window, sliding window, token bucket, or another policy. Understand how the system defines windows and time units before designing cases.

## 11. State and State-Transition Boundaries

Not every border is a number. Business states can create transition points when an event occurs.

Example order:

| Current state | Event | Expected result |
| --- | --- | --- |
| Pending payment | Verified successful payment | Transition to Paid |
| Pending payment | Payment declined | Do not transition to Paid |
| Pending payment | Payment expired | Transition per expiration rule |
| Handed over to carrier | Cancellation request | Reject or route to return workflow |
| Cancelled | Resent cancellation request | No duplicate side effects |

Error-prone points:

- Events arriving late after state already changed.
- Two competing events updating the same record.
- Retries resending an already-processed event.
- An action valid just before a transition but forbidden right after.
- System displays new state while dependent data has not updated.

Test design should examine state just before, at, and after transition points when the system models timing or event ordering. For state transitions, check both allowed and forbidden actions.

## 12. Multi-Dimensional Boundaries and Combined Conditions

A request may have multiple inputs jointly determining a decision. For instance, shipping fee depends on order value, delivery zone, and customer tier. Each variable may have its own boundaries:

- Order value: below and above free-shipping threshold.
- Delivery zone: standard zone and special zone.
- Customer tier: regular and member.

Testing all combinations is unnecessary if counts are large. You can:

1. Test each variable's boundaries while holding other variables steady.
2. Test high-risk intersections.
3. Use a decision table to enumerate conditions and outcomes.
4. Use pairwise or suitable combinatorial techniques if multi-variable interaction is significant.
5. Add cases from defect history or recent changes.

For example, if members get free shipping regardless of order value, test both a member with an order below the threshold and a regular customer right at the threshold. Testing value boundaries with only one customer type can miss rule precedence.

## 13. Common Pitfalls When Implementing Boundary Conditions

### 13.1. Wrong Comparison Operators

Confusing `>` with `>=` or `<` with `<=` commonly creates off-by-one bugs at boundaries. Code review and boundary tests complement each other.

### 13.2. Off-by-One

Off-by-one defects often appear in loops, array indices, pagination, and item-count limits. For instance, a loop with `i < length` starting at 1 may skip the first or last item depending on indexing.

### 13.3. Rounding and Precision

Floating-point arithmetic can create representation errors. For currency, use suitable data types and rounding rules. Test values whose results land exactly on a half-unit rounding point and on both sides of it.

### 13.4. Inconsistent Units

One component expects bytes, another interprets kilobytes; one place uses seconds, another milliseconds; an API uses VND while the UI displays thousands of VND. Boundaries break when units mismatch.

### 13.5. Type Conversions and Empty Values

Empty string, `null`, `0`, and an omitted field can be processed differently. Do not assume they are equivalent. If requirements distinguish them, write separate cases.

### 13.6. Data Normalization

Trimming whitespace, Unicode normalization, letter casing, or number formatting can change lengths and values. Determine whether normalization happens before or after limit validation.

### 13.7. Concurrent Conditions

Two requests both reading remaining quota as 1 and proceeding can both succeed if check-and-update is not atomic. Quota boundaries must also be tested under concurrency when risk warrants.

### 13.8. Discrepancy Between UI and Server

The UI may block out-of-bounds values while the API fails to re-validate them. Test rules at the appropriate trust boundary, especially for authorization, money, quantities, and resource limits.

## 14. Distinguishing BVA from Related Techniques

| Technique | Focus | Question |
| --- | --- | --- |
| Equivalence partitioning | Dividing data into similarly processed groups | What minimal representative does each domain need? |
| Boundary value analysis | Values at and near transition points | How does the system behave just below, at, and above thresholds? |
| Decision table | Combinations of conditions and actions | Which condition combinations yield distinct decisions? |
| State transition | States and events | Which actions are valid before and after transitions? |
| Exploratory testing | Discovering behavior via continuous learning | What unexpected situations haven't been modeled yet? |

BVA is typically paired with equivalence partitioning. Partitioning identifies valid/invalid domains; BVA picks values close to borders between them. Decision tables or state testing supplement when outcomes also depend on other conditions.

## 15. Designing Test Cases and Expected Results

A boundary test case should specify:

- ID and linked requirement.
- Boundary under test and rule defining the boundary.
- Unit and resolution.
- Specific value.
- Other conditions held constant.
- Preconditions and data.
- Action.
- Expected result.
- States or effects to observe.
- Environment, build/version, and evidence.

### 15.1. Boundary Test Case Example

~~~text
Test ID: BVA-SHIP-002
Objective: Verify shipping fee at the free-shipping threshold
Requirement: REQ-SHIP-04
Boundary: 500,000 VND, inclusive threshold
Resolution: 1 VND
Value: 500,000 VND
Preconditions:
- Valid order, standard delivery zone
- No promo code
- Merchandise subtotal before fee is 500,000 VND
Steps:
1. Open cart.
2. Select standard-zone address.
3. Inspect shipping fee and total amount.
Expected:
- Shipping fee equals 0 VND.
- Total amount does not include a 30,000 VND shipping fee.
Evidence:
- Test cart ID
- Fee-calculation response and persisted order data
~~~

### 15.2. Hold Other Variables Constant

When testing a boundary, keep other conditions stable so you know whether a discrepancy relates to that boundary. If you simultaneously change delivery zone, promo code, and customer tier, a failure becomes hard to diagnose.

After testing each variable in isolation, add intersection cases for high-risk interactions.

### 15.3. Expected Results Are Not Just Messages

For a monetary threshold test, verify:

- Calculated fee value.
- Final total amount.
- Persisted data.
- Related invoice or events if in scope.
- No unintended side effects or duplicate transactions.

A UI message might look right while persisted data is still wrong. Choose observation points aligned with the requirement's objective.

## 16. Evaluating Boundary Value Coverage

Do not just count test cases. Track which boundaries have been tested and what evidence corresponds to them.

### 16.1. Boundary Matrix

| Requirement | Boundary | Below | At | Above | Status |
| --- | --- | --- | --- | --- | --- |
| Free shipping from 500,000 VND | 500,000 | 499,999 | 500,000 | 500,001 | Executed |
| Name length 2–30 chars | 2 and 30 | 1, 29 | 2, 30 | 3, 31 | Record each case result |
| Max 50 items | 50 | 49 | 50 | 51 | 51 not run yet |

### 16.2. Covering Internal Boundaries

If there are three fee tiers, track both internal boundaries. Reporting merely "checked lower and upper boundaries" leaves readers unsure whether transition points between tiers were tested.

### 16.3. Risk-Based Coverage

Prioritize boundaries with major consequences:

- Money, taxes, fees, transaction limits.
- Access rights and authentication attempt counts.
- Data limits, storage, and quotas.
- Expiration dates, contract deadlines, and processing windows.
- Payment, order, and refund states.

Explicitly record which boundaries are untested, why, and potential impact. Do not declare "full coverage" while critical boundaries lack evidence.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Testing only mid-domain values | Misses comparison operator bugs | Test below, at, and above boundaries |
| Failing to clarify inclusive vs. exclusive | Expected result may be wrong | Confirm policy and domain expression |
| Using inappropriate delta | Selected values are not valid neighbors | Identify unit and resolution |
| Testing only outer boundaries | Misses internal transition points | Enumerate all domains and borders |
| Ignoring units | Confuses bytes/MB, seconds/ms, or currencies | Record units in requirements, data, and oracles |
| Uncontrolled floating-point numbers | Precision or rounding causes flaky results | Confirm data type and rounding rules |
| Testing only UI | API or server component still accepts bad data | Test appropriate trust boundaries |
| Changing multiple conditions at once | Hard to isolate failure cause | Isolate variables per boundary, then test interactions |
| Checking only inputs | Misses wrong totals or persisted state | Verify outputs and business effects |
| Treating null, empty, and 0 as one | Misses differing handling paths | Create separate cases per data contract |

## 18. Checklist Before Completing BVA Design

1. **Basis:** Are the domain-defining requirements or rules clear?
2. **Units:** Are units and smallest resolution identified?
3. **Boundaries:** Are lower, upper, and internal boundaries listed?
4. **Inclusivity:** Are endpoint inclusivity/exclusivity rules confirmed?
5. **Data:** Are values just below, at, and above each key boundary selected?
6. **Domains:** Are discrete, continuous, or non-contiguous intervals considered?
7. **Interactions:** Do other conditions change outcomes at the boundary?
8. **Oracle:** Are expected results justified and independent?
9. **State:** Are post-action effects and persisted states checked?
10. **Environment:** Are data, timezone, configuration, and version reproducible?
11. **Evidence:** Are outcomes recorded individually per value?
12. **Risk:** Which boundaries were not run and what are the conclusion limits?

## 19. Self-Check Exercise

An appointment booking system has hypothetical rules:

- Users may book only at least 2 hours in advance.
- Appointments can be booked during working hours from 08:00 to 17:00, inclusive of start and end times.
- Each doctor accepts at most 20 appointments per day.
- Booker's full name must be 2 to 60 characters long.

Identify the boundaries and design a minimal valuable set of test cases for each rule. Specify units and conditions to hold constant.

<details>
<summary>Suggested Answer</summary>

- **Advance booking time:** clarify system resolution. If checked to the minute, pick current time + 1 hour 59 minutes, exact 2 hours, and 2 hours 1 minute. Verify timezone and server clock.
- **Working hours:** test 07:59, 08:00, 08:01, 16:59, 17:00, and 17:01 if resolution is minutes. Verify both working days and holidays/non-working days.
- **Max appointments:** test when doctor has 19, 20, and 21 appointments; creating the 20th appointment must succeed, and the 21st rejected if limit includes 20.
- **Name length:** test 1, 2, 3, 59, 60, and 61 characters. Clarify Unicode counting, leading/trailing spaces, and normalization prior to counting.

For each case, use isolated doctor, date, account, and data, or reset state. Do not let parallel tests consume the same doctor's quota without isolation.

</details>

## Takeaway

Boundary values are where behavior or rules shift from one domain to another, making them hotspots for comparison operator bugs, off-by-one errors, rounding issues, type conversions, and time handling defects. Identify exact domains, units, resolutions, and endpoint inclusivity; select data just below, at, and just above important boundaries; and examine internal transition points and risky interactions. A strong BVA set links each boundary to requirements, concrete data, expected results, test runs, and evidence, while stating clearly which borders remain untested.
