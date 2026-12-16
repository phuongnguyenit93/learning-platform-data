# Updating Examples When Requirements or Business Understanding Change

Specification by Example helps teams express business rules through concrete situations with inputs, actions, and expected outcomes. Good examples clarify shared understanding among business users, analysts, developers, and testers. When requirements change or the team discovers that its initial understanding was inaccurate, examples must also be reviewed and updated in a controlled manner.

Updating requirement prose without reviewing examples leaves specifications containing conflicting rules. Fixing failing automated tests just to make them pass without confirming business changes risks legitimizing defects. Maintaining Specifications by Example requires preserving links among business decisions, illustrative examples, test cases, evidence, and implementation versions.

After this lesson, learners will be able to:

- Recognize when examples need updating due to requirement changes or clarified business understanding.
- Analyze the impact scope of a change across rules, examples, data, test cases, and related artifacts.
- Rewrite examples using Given/When/Then or example tables with clear expected outcomes.
- Handle old examples, new examples, boundary cases, and potentially conflicting rules.
- Coordinate change confirmation with business owners and development teams.
- Maintain traceable specifications with change history and test automation where appropriate.

## 1. Why Must Examples Be Updated?

Specification by Example uses concrete situations to describe rules and clarify what counts as correct behavior. Examples are commonly written as tables, scenarios, or input-output pairs. Once agreed upon, they become acceptance criteria, test data, and living documentation.

Examples are not optional illustrations sitting outside requirements. Every example embodies a specific interpretation of a rule. If that interpretation changes, old examples may become wrong, incomplete, or misleading.

Two common situations arise:

- **Requirements change:** the business owner decides on a new policy—for instance, raising the free-shipping threshold from 500,000 VND to 600,000 VND.
- **Business understanding changes or gets clarified:** the original phrasing remains intact, yet the team discovers differing interpretations—for instance, whether "order total" includes shipping fees, taxes, or gift-card items.

Both situations can alter expected outcomes. Record the origin of the change so readers know whether it reflects a new business decision or a correction to a prior interpretation.

### 1.1. Examples Keep the Team Aligned on One Rule

Suppose an initial rule states: "Orders from 500,000 VND receive free shipping." That sentence leaves open:

- Does the 500,000 VND threshold include the exact boundary value?
- Is the total evaluated before or after applying discount codes?
- Are shipping fees and taxes counted toward the threshold?
- Are purchased gift cards counted like physical merchandise?
- Do canceled or payment-failed orders retain free-shipping status?

Concrete examples expose those questions. If one person assumes a 500,000 VND order gets free shipping while another assumes it must exceed 500,000 VND, the discrepancy must be resolved before tests can serve as reliable acceptance criteria.

### 1.2. Signs That Examples Need Review

- Business users provide a real-world scenario whose outcome current examples cannot determine.
- Two roles interpret the same requirement wording in two different ways.
- Automated tests and business documentation specify conflicting expected outcomes.
- A defect reveals a missing condition, exception, or boundary.
- Policies, regulations, integration contracts, or operational workflows change.
- New data or products introduce an undocumented input partition.
- An old example no longer reflects how users actually interact with the system.

Not every code change requires updating examples. If the team performs internal refactoring without changing committed behavior, business examples normally stay untouched. Update examples when rules or behavioral understanding change.

## 2. Distinguishing Requirement Changes from Clarified Understanding

Before editing examples, identify exactly what changed. This prevents confusing a new product decision with correcting an earlier misunderstanding.

| Change Type | Description | How to Record |
|---|---|---|
| Policy change | Business owner decides on new behavior | Record decision, effective date, approver, and scope |
| Ambiguity clarification | Old requirement left conditions or outcomes under-specified | Record question, agreed interpretation, and rationale |
| Specification fix | Previous example or description failed to match approved rules | Record incorrect example, correction basis, and impacted tests |
| New case added | Product supports new data types, roles, or usage flows | Record new partition and relationship to existing rules |
| Non-behavioral technical change | Code, architecture, or libraries change while behavioral contract holds | Update structural tests if needed; do not alter business rules unilaterally |

A change record should answer at least: who requested it, why it changed, when it takes effect, whom it applies to, whether existing data is affected, and how legacy behavior is handled.

### 2.1. Do Not Turn Assumptions into Requirements

When spotting an unclear point, testers may propose hypotheses and examples illustrating the consequences of each interpretation. However, unconfirmed hypotheses must never be recorded as official rules.

Example:

> Question: Is the "order total" used for free-shipping eligibility evaluated before or after promo codes?

Two interpretations produce different outcomes:

| Item Value Before Discount | Promo Code | Evaluated Before Discount | Evaluated After Discount |
|---:|---:|---:|---:|
| 520,000 VND | 30,000 VND | Meets threshold | Below threshold |

This example helps the business owner see the decision's concrete impact. The tester records status "pending confirmation" until an answer arrives, rather than picking a convenient interpretation and baking it into tests as fact.

### 2.2. Record Source and Effective Timing

If a new policy takes effect on a specific date, examples should reflect policy timing or version. Orders created before the effective date may continue under the old rule, while new orders follow the new rule. This is a time-based business rule, not random test-environment variance.

When retroactive application is requested, specify explicitly whether historical records are recalculated. Do not infer recalculation of legacy data solely from "the new policy takes effect today."

## 3. Controlled Process for Updating Examples

A change should follow traceable steps from requirement to test. This process applies to a user story, business rule, or workflow.

1. **Intake the change:** log the new requirement, specification defect, or clarified question; identify source and requester.
2. **Identify affected rules:** locate related conditions, exceptions, states, thresholds, and outcomes.
3. **Analyze impact:** identify which examples, test cases, data, APIs, documents, and workflows need review.
4. **Discuss examples:** prepare main cases, boundary cases, rejection cases, and existing cases whose outcomes may flip.
5. **Confirm with business:** agree on expected outcomes, effective date, scope, and handling of legacy data.
6. **Update specifications:** update rules and related examples together in one reviewable change.
7. **Update tests:** adjust or add acceptance tests, regression tests, and matching test data.
8. **Verify against implementation:** run tests to verify whether the system enforces the new rule; distinguish code bugs from specification mistakes.
9. **Review and approve:** an authorized owner confirms examples accurately reflect the decision.
10. **Record history:** log version, rationale, approver, and links to related changes or defects.

Never edit automated tests before confirming whether new expected outcomes are agreed upon. When a test fails after a change, first determine whether it failed due to faulty implementation, a changed specification, or outdated test data.

## 4. Impact Analysis Before Editing

Even a small wording change can affect multiple examples. Impact analysis locates both directly affected cases and cases dependent on that rule.

### 4.1. Dimensions to Review

| Impact Dimension | Questions to Ask | Examples to Review |
|---|---|---|
| Inputs | Are there new data partitions or altered value ranges? | Empty values, new codes, new customer tiers |
| Conditions | Did comparison operators, check order, or combined conditions change? | Immediately below, at, and immediately above threshold |
| Outcomes | Did actions, messages, or returned values change? | Fees, discounts, error codes, statuses |
| States | Are there new states or transitions? | Pending, expired, canceled, restored |
| Timing | Did effective dates, expiration windows, or time zones change? | Before, at, and after effective cutoff |
| Roles & permissions | Did authorized user groups change? | Guest, member, administrator |
| Integrations | Did inter-system contracts or events change? | Payloads, status codes, duplicate notifications |
| Existing data | Is legacy data preserved, migrated, or recalculated? | Orders created before the new policy date |
| Exceptions | Were rejection cases added or removed? | Canceled orders, expired codes, refunded transactions |

### 4.2. Tracing from Rules to Examples

Every critical rule should have a stable ID. Examples should also have unique IDs or names so they can be located whenever rules change.

| Rule ID | Summary | Related Examples | Related Tests |
|---|---|---|---|
| SHIP-01 | Orders meeting threshold qualify for free shipping | EX-SHIP-01 to EX-SHIP-07 | TC-SHIP-001 to TC-SHIP-007 |
| SHIP-02 | Threshold calculation base excludes shipping fee | EX-SHIP-07 | TC-SHIP-007 |
| SHIP-03 | Order promo codes are deducted before checking threshold | EX-SHIP-02, EX-SHIP-03, EX-SHIP-04 | TC-SHIP-003, TC-SHIP-005, TC-SHIP-006 |
| SHIP-04 | Purchased gift card items are excluded from eligible value | EX-SHIP-05 | TC-SHIP-006 |

When SHIP-03 changes, the team can immediately locate the examples and tests directly dependent on that rule. If an example touches multiple rules, record all links so cross-cutting impacts are not overlooked.

### 4.3. Classifying Each Example's Change Level

Each reviewed example can be classified as:

- **Keep unchanged:** outcome and meaning remain valid under the new rule.
- **Update:** inputs or expected outcomes must change.
- **Add:** current examples do not cover the new data partition or condition.
- **Retire:** example is out of scope or represents a removed policy.
- **Pending confirmation:** insufficient basis yet to decide the outcome.

This classification helps during change reviews. Do not immediately delete an old example just because it no longer reflects current behavior; it may need to stay in history or verify legacy policy versions.

## 5. Updating Examples with Given/When/Then

Given/When/Then describes initial conditions, events, and observable outcomes. This structure is especially helpful when a change affects a business flow.

- **Given:** initial state, data, and preconditions.
- **When:** action or event executed.
- **Then:** expected outcomes and resulting state.
- **And:** adds same-level conditions or outcomes to clarify the scenario.

Initial example:

```gherkin
Feature: Free shipping

Scenario: Order meeting threshold receives free shipping
  Given the order has an item total of 520000 VND
  When the system calculates the shipping fee
  Then the shipping fee is 0 VND
```

This scenario is clear only if the team already agrees on how "item total" is calculated. If promo-code handling was not settled, expand the example to make it explicit.

### 5.1. Using Scenario Outline When Multiple Datasets Test One Rule

When one behavior is verified across several datasets, Scenario Outline presents cases in a single table:

```gherkin
Feature: Free shipping by eligible value

Scenario Outline: Evaluate free-shipping threshold
  Given the order eligible value after discount is <eligible_total_after_discount> VND
  When the system calculates the shipping fee
  Then the shipping fee is <shipping_fee> VND

Examples:
  | eligible_total_after_discount | shipping_fee |
  | 499999                        | 30000        |
  | 500000                        | 0            |
  | 500001                        | 0            |
```

Scenario Outline fails to clarify rules if column names or values do not convey business meaning. Use clear names like `eligible_total_after_discount` rather than `value1` or `input`. When outcomes depend on multiple conditions, include enough columns so readers see why results change.

### 5.2. Examples Must Cover Both Allowed and Rejected Cases

When updating a rule, do not add only success examples. Consider:

- Cases satisfying the new rule.
- Cases immediately below or outside scope.
- Exact boundary cases.
- Cases previously accepted that are now rejected.
- Cases previously rejected that are now accepted.
- Exception or invalid-data cases.

Outcome-flipping examples are particularly valuable because they confirm the team understands the real impact of the change.

## 6. End-to-End Example: Updating a Free-Shipping Rule

Consider an illustrative initial policy: "Orders with an item total of 500,000 VND or more receive free shipping." After discussion, the team confirms the current calculation uses pre-discount item total. Later, the business owner decides to change it: the threshold must be evaluated on eligible item value after deducting order promo codes; shipping fees are excluded from the base; and purchased gift cards do not count toward eligible item value.

This is a deliberate business change. Old examples must be re-evaluated under the new policy.

### 6.1. Stating the New Rules Clearly

To illustrate, suppose the new policy is confirmed as follows:

1. Eligible value is the total selling price of eligible items after item-level discounts and order promo codes.
2. Purchased gift-card items and shipping fees are excluded from eligible value.
3. In these examples, the full order promo code amount is deducted from eligible item value.
4. Orders receive free shipping when eligible value is greater than or equal to 500,000 VND.
5. If eligible value is less than 500,000 VND, the shipping fee is 30,000 VND.
6. No taxes or other fees apply in these examples.

Stating each component explicitly avoids interpreting "total amount" as everything on the invoice.

### 6.2. Updating the Example Set

| ID | Pre-Discount Eligible Items | Item Discount | Order Promo Code | Purchased Gift Card Item | Post-Discount Eligible Value | Shipping Fee | Illustrative Invoice Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| EX-SHIP-01 | 520,000 | 0 | 0 | 0 | 520,000 | 0 | 520,000 |
| EX-SHIP-02 | 530,000 | 0 | 30,000 | 0 | 500,000 | 0 | 500,000 |
| EX-SHIP-03 | 529,999 | 0 | 30,000 | 0 | 499,999 | 30,000 | 529,999 |
| EX-SHIP-04 | 500,000 | 0 | 1 | 0 | 499,999 | 30,000 | 529,999 |
| EX-SHIP-05 | 480,000 | 0 | 0 | 50,000 | 480,000 | 30,000 | 560,000 |
| EX-SHIP-06 | 500,000 | 0 | 0 | 0 | 500,000 | 0 | 500,000 |
| EX-SHIP-07 | 480,000 | 0 | 0 | 0 | 480,000 | 30,000 | 510,000 |

Values in the table are in Vietnamese Dong. The gift card column represents a gift-card item being purchased in the order, not payment using a gift card. Illustrative invoice total equals post-discount eligible value plus purchased gift-card item value and shipping fee; it is shown only for observation, not threshold evaluation. EX-SHIP-05 shows purchased gift cards do not raise eligible value. EX-SHIP-07 shows that even when invoice total including shipping exceeds 500,000 VND, eligible value remains 480,000 VND because shipping is never added back into the threshold check. EX-SHIP-02 and EX-SHIP-03 check right at and right below the boundary. EX-SHIP-04 shows a promo code can push an order below the threshold.

### 6.3. Comparing Old and New Examples

Before the change, EX-SHIP-04 could be considered eligible because pre-code item value was 500,000 VND. Under the new rule, post-code value is 499,999 VND, so shipping is charged. This outcome-flipping case must be clearly noted in the change decision.

| Situation | Old Calculation | New Calculation | Outcome Changed? |
|---|---|---|---|
| Items 500,000 VND, 1 VND promo code | Met threshold before discount | 499,999 VND after discount | Yes |
| Items 530,000 VND, 30,000 VND promo code | Met threshold before discount | Exactly 500,000 VND after discount | Free-shipping outcome unchanged |
| Items 480,000 VND, 50,000 VND gift card | Could reach 530,000 VND if gift card counted in order total | Counts only 480,000 VND eligible items | Yes, if old interpretation included gift cards |

If old examples never specified gift-card handling, do not claim the old system definitely counted gift cards. Note it as an ambiguity clarified by the new policy.

### 6.4. Updating Given/When/Then Scenarios

```gherkin
Feature: Free shipping based on eligible item value

Scenario: Promo code lowers eligible value below threshold
  Given an order with eligible items worth 500000 VND before promo code
  And an order promo code discount of 1 VND
  And the order contains no purchased gift-card items
  When the system calculates the shipping fee
  Then the eligible value is 499999 VND
  And the shipping fee is 30000 VND

Scenario: Purchased gift card is excluded from threshold
  Given an order with eligible items worth 480000 VND
  And the order contains a purchased gift-card item worth 50000 VND
  And the order has no item discounts or promo codes
  When the system calculates the shipping fee
  Then the eligible value is 480000 VND
  And the shipping fee is 30000 VND

Scenario: Shipping fee is not added into threshold evaluation value
  Given an order with eligible items worth 480000 VND after discount
  When the system calculates the shipping fee
  Then the shipping fee is 30000 VND
  And the invoice total is 510000 VND
  And the threshold evaluation value remains 480000 VND
```

The updated scenarios record explicit data, events, and intermediate results. When a test fails, the team can pinpoint whether the bug lies in eligible-value calculation or in the shipping-fee decision.

## 7. Handling Old Examples After a Change

Old examples should not always be deleted. Handling depends on whether the example represents an active policy, historical record, or retired behavior.

### 7.1. Keep Examples When Outcomes Do Not Change

If the new rule does not affect a case, keep the example unchanged. A 530,000 VND order without promo codes still receives free shipping under both old and new rules. This case continues providing regression value.

### 7.2. Update Examples When Expected Outcomes Change

When new policy changes an outcome, update the active example and record the reason. To preserve history, use version control or record prior decisions in a change log. Avoid leaving two conflicting active examples without specifying applicable versions.

### 7.3. Add Examples When New Partitions Appear

If policy introduces rules for gift cards, corporate buyers, or a new product category, add representative examples for that partition. Also verify interactions with existing rules.

### 7.4. Retire Obsolete Examples

When a promotion ends or a product type is discontinued, mark those examples as no longer applicable in the active specification suite. Keep historical links if those examples are needed to test older releases or investigate historical records.

### 7.5. Do Not Rewrite History to Make the Past Look Like the Present

If a new policy applies only from July 1, June transactions may still have to obey the old policy. Maintain examples for both periods when the system supports data or workflows across two policy versions. State record creation timestamps and corresponding rule versions explicitly.

## 8. Updating Automated Tests and Living Documentation

When examples are automated, they run in acceptance suites or CI pipelines. This catches discrepancies early whenever code drifts from agreed examples.

However, test updates must follow business decisions:

1. Confirm new examples and expected outcomes with an authorized owner.
2. Update Scenario/Scenario Outline specifications and data.
3. Update automation steps if the UI or API changed.
4. Run tests to distinguish implementation defects from broken test glue code.
5. Verify related regression checks and still-valid legacy examples.
6. Store links across examples, automated checks, and pipeline runs.

Never overwrite snapshots or expected values just to turn a pipeline green. A new snapshot requires the same review and verification as a new example. Without a supporting business decision, changing expected values can mask regressions.

### 8.1. Examples Are Living Documentation Only When Maintained

An example suite serves as living documentation only when:

- Someone owns the rules and reviews examples.
- Links connect examples to requirements, decisions, and tests.
- Examples are updated when behavior changes or gets clarified.
- Obsolete examples are flagged or archived cleanly.
- Examples remain readable without tracing source code.
- When automated, execution runs are stored and traceable.

If outdated examples stay mixed into primary docs, readers may mistake them for active policy. Status and version must always be explicit.

## 9. Versioning and Change History

Change history helps teams understand why examples changed and which behavior applied at any given point in time. Version control or requirements tools can manage this, provided essential metadata is preserved.

A change record should capture:

- Change or requirement ID.
- Affected rules and examples.
- Before/after content or diff link.
- Rationale and decision source.
- Requester, approver, and effective date.
- Related test cases and docs needing updates.
- Handling of data or transactions created under legacy policy.

### 9.1. Sample Change Record

| Field | Illustrative Content |
|---|---|
| Change ID | CHG-SHIP-014 |
| Rules | SHIP-02, SHIP-03, SHIP-04 |
| Rationale | Clarify post-discount threshold basis and excluded items |
| Decision | Count only eligible items after discounts; exclude shipping fees and purchased gift-card items |
| Effective date | 01/07/2027 |
| Updated examples | EX-SHIP-02, EX-SHIP-03, EX-SHIP-04, EX-SHIP-05 |
| Added examples | EX-SHIP-07 |
| Unchanged examples | EX-SHIP-01, EX-SHIP-06 |
| Related tests | TC-SHIP-002 to TC-SHIP-007 |
| Approver | Business owner of shipping policy |

The approver field here shows the required role rather than an individual's name. In real projects, record the actual person or group granting approval.

### 9.2. Maintaining Compatibility with Legacy Data

When rules change, clarify whether the system applies policy based on transaction creation time, processing time, or event time. For example, an order created before the effective date but paid afterward may require its own transition rule.

Create examples for transition cases:

- Transactions created and completed before the effective date.
- Transactions created before and completed after the effective date.
- Transactions created after the effective date.
- Legacy transactions modified or refunded after the effective date.

Outcomes must follow confirmed business decisions and persistence rules, never an assumption that all records migrate automatically to the new policy.

## 10. Reviewing Example Quality After Updates

Before accepting an update, check:

- **Authoritative source:** have new outcomes been confirmed by an authorized owner?
- **Clarity:** do examples state complete conditions, units, timing, and states?
- **Discrimination:** do examples highlight differences between old and new rules?
- **Boundaries:** have immediately below, exact, and immediately above thresholds been checked?
- **Exceptions:** have invalid, canceled, expired, and duplicate-action cases been reviewed?
- **No contradictions:** do any unarchived examples still depict old rules?
- **Traceability:** does each example link to related rules, changes, and tests?
- **Executability:** if automated, can steps and data run repeatably?
- **History:** have rationale, version, effective date, and approver been recorded?
- **Regression review:** have unchanged examples been re-run or re-evaluated appropriately?

### 10.1. Detecting Duplicate or Conflicting Examples

As examples accumulate over time, near-identical cases with different outcomes can appear. Some differences are valid because conditions differ; others signal specification conflicts.

To distinguish them:

1. Compare preconditions, data, timing, and initial states.
2. Check whether a rule explains the difference.
3. If yes, make the distinguishing condition explicit in the example's title or steps.
4. If no, raise a question for the business owner to decide.
5. Once decided, update all affected examples and tests.

Never delete an example merely because it resembles another. Two examples may represent opposite sides of a boundary or two distinct policy versions.

## 11. Common Misconceptions

**"Just edit the requirement sentence; old examples stay valid automatically."** Examples capture concrete interpretations. Whenever rules change, every impacted example must be re-checked.

**"An automated test failure means edit the expected result."** Failures can stem from buggy code, broken automation steps, or changed specifications. Find the root cause before editing.

**"Old examples should be deleted completely."** Old examples may still be needed for audit history, legacy-policy transactions, or older release testing. Mark status and applicability scope instead.

**"One success example is enough."** You also need boundaries, rejections, exceptions, and cases whose outcomes flipped after the change.

**"Testers can decide interpretations themselves."** Testers can surface interpretations and impacts, but business decisions require authorized confirmation.

**"Technical changes always require changing examples."** If committed behavior remains unchanged, business examples usually remain valid. Update only when example meaning or representation is truly affected.

## 12. Self-Check Questions

1. A free-shipping requirement switches from pre-discount order total to post-discount value. Which examples should be added or updated?
2. When business users and developers disagree on what "order total" means, what should testers do before locking expected results?
3. Why should old examples not all be deleted when a new policy takes effect?
4. An automated test fails after a requirement change. What must be verified before modifying expected results?
5. Why should effective dates and legacy data be reflected in examples?

**Suggested Answers:**

1. Add cases where promo codes push the value below, right onto, and above the threshold; check gift cards, shipping fees, or excluded items if specified by policy.
2. Express each interpretation as contrasting examples, log the question and impacts, and request business-owner confirmation before locking outcomes.
3. Old examples may still govern historical records or older releases; archive and tag their applicability scope rather than erasing history.
4. Verify the business decision, agreed examples, data and preconditions, automation glue steps, and actual implementation behavior.
5. Transactions before and after the effective cutoff may follow different policy versions; never assume legacy records automatically switch rules.

## 13. Key Takeaways for Maintaining Specifications by Example

- Treat every example as a concrete expression of a business rule.
- Separate policy changes from clarifying or correcting past misunderstandings.
- Analyze impacts across inputs, conditions, outcomes, states, timing, integrations, and legacy data.
- Update success, boundary, rejection, and outcome-flipping examples.
- Confirm expected results with an authorized owner before modifying automated tests.
- Retain old examples when needed for history or compatibility; state versions and effective dates clearly.
- Maintain traceability across requirements, decisions, examples, tests, and execution evidence.
