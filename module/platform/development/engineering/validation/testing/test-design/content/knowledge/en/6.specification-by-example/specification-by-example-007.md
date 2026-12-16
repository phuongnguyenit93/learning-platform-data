# Relationship Between BDD, ATDD, and Executable Specifications

A business requirement is usually written in natural language, yet phrasing can leave room for multiple interpretations. "Apply a valid discount code" does not explain under what conditions a code is valid, how the discount is calculated, which cases are rejected, or what data must remain untouched. Specification by Example helps teams convert those rules into concrete situations with inputs, actions, and observable outcomes.

Three concepts frequently appear together: **BDD (Behavior-Driven Development)**, **ATDD (Acceptance Test-Driven Development)**, and **executable specifications**. They are closely related yet emphasize different aspects: BDD builds shared understanding of behavior, ATDD uses acceptance criteria and examples to guide development before implementation finishes, and executable specifications turn agreed examples into machine-runnable checks.

Within `VALIDATION_TESTING_TEST_DESIGN`, combining these three practices turns requirements and business rules into test cases with clear data, expected results, and traceability. The goal is for business, testing, and development to share one understanding of behavior while maintaining verifiable evidence as software evolves.

## 1. What Is Specification by Example?

*Specification by Example* uses concrete examples to clarify rules and expected system behavior. Rather than merely stating "orders get free shipping when eligible," the team describes scenarios such as:

- An order reaching the exact free-shipping threshold has a shipping fee of 0.
- An order one currency unit below the threshold still incurs shipping charges.
- If an order contains excluded items, which rule governs free-shipping eligibility?
- Does the payment method affect eligibility policy?

Each example should specify initial conditions, an action or event, and an expected outcome. Well-chosen examples uncover ambiguities, contradictions, or missing rules before the team invests in implementation.

Specification by Example does not mean listing every possible input value. Teams select examples representing key rules, equivalence partitions, boundary values, decision branches, states, and significant risks. An example is valuable when it clarifies a rule or highlights a behavioral difference.

## 2. How Do BDD, ATDD, and Executable Specifications Differ?

### BDD: Collaboratively Describing Behavior Meaningful to Users

*Behavior-Driven Development (BDD)* is a software development approach focused on behavior observable by users or stakeholders. Teams use shared language and concrete examples to agree on what the system should do in a meaningful situation.

BDD encourages ongoing conversations among people who understand the business, testers, and developers. Questions like "what must happen?", "which cases are rejected?", and "what does the user observe?" are clarified before and during development.

BDD often uses the **Given–When–Then** structure:

- **Given:** initial context, data, and preconditions.
- **When:** action or event under test.
- **Then:** observable outcomes and postconditions to satisfy.

BDD is not synonymous with writing every test in Gherkin. Gherkin is simply a popular syntax for expressing scenarios; BDD is a practice of collaboration and behavior-focused development. Teams can practice BDD using examples, tables, or shared language even without Gherkin tools.

### ATDD: Defining Acceptance Criteria Before Completing a Feature

*Acceptance Test-Driven Development (ATDD)* is an approach where the team defines acceptance criteria and acceptance tests together before finishing feature implementation. Those tests represent the conditions under which a requirement is considered complete.

In ATDD, the team typically:

1. Clarifies goals and acceptance criteria with stakeholders.
2. Writes examples or acceptance tests for key success, rejection, and boundary cases.
3. Reviews examples to spot differing interpretations.
4. Uses those tests as development targets.
5. Re-runs tests during implementation and whenever related changes occur.

ATDD centers on the question "how do we know the requirement has been satisfied?" Acceptance tests can be automated, though ATDD itself does not mandate automating every criterion immediately. Some criteria may require manual evaluation, usability review, or business sign-off.

### Executable Specifications: Turning Examples into Runnable Checks

An *executable specification* is a specification wired to an execution mechanism to verify whether the system satisfies the examples. When executed, the system is placed into the described context, receives the specified action, and compares actual outcomes against expectations.

An executable specification typically requires:

- Scenarios with unambiguous initial conditions, actions, and outcomes.
- Repeatable test data and environment setup.
- Bindings connecting descriptive steps to actual test operations.
- Verification mechanisms reporting pass or fail.
- Maintenance practices as rules or the system evolve.

A Gherkin file on its own is just specification text. Executing it requires a test runner, *step definitions*, data, and an environment. Similarly, an example table in documentation becomes an executable specification only when tooling or test code reads and evaluates those examples.

### Relationship Among the Three Approaches

| Concept | Focus | Key Question | Typical Output |
|---|---|---|---|
| BDD | Understanding and developing behavior using shared language | How should the system behave in a meaningful situation? | Behavioral examples, scenarios, rule descriptions |
| ATDD | Defining acceptance conditions before implementation finishes | What proves the requirement has been met? | Acceptance criteria, acceptance tests |
| Executable specification | Checking examples through a runnable mechanism | Can a machine execute and evaluate this example? | Automated scenarios, execution reports, living documentation |

BDD and ATDD complement each other. BDD creates shared language and behavioral examples; ATDD turns critical examples into acceptance criteria guiding development. Executable specifications realize part or all of those examples as automated checks. They are not three interchangeable names for the exact same activity.

## 3. Distinguishing from TDD and Traditional Testing

*Test-Driven Development (TDD)* also writes tests before code, but usually focuses at the unit or small-component level. A developer writes a failing test, writes minimal code to pass it, and refactors the design. ATDD usually starts from feature- or business-level acceptance criteria; BDD broadens conversation about behavior and shared language across roles.

| Approach | Typical Focus Level | Typical Participants | What Is Verified? |
|---|---|---|---|
| TDD | Unit, class, function, or small component | Primarily developers | Internal code logic and technical contracts |
| ATDD | Acceptance criteria of a requirement or feature | Business, testing, development | Behavior required to accept the requirement |
| BDD | Behavior and rules in user context | Business, testing, development, stakeholders | Meaningful behavior and shared understanding |
| Scripted manual testing | Varies by scope | Testers or reviewers | Actual results vs. documented expectations |

These approaches can coexist in a single project. An ATDD acceptance criterion might be verified by an end-to-end test, while TDD drives unit tests verifying internal calculation algorithms. BDD helps roles align on behavior and can feed those exact examples into acceptance tests.

Do not turn every implementation detail into a BDD scenario. Behavioral scenarios should describe what users or stakeholders care about rather than depending on function names, database tables, UI selectors, or internal call sequences outside the behavioral contract.

## 4. The Given–When–Then Structure

A Given–When–Then scenario should separate context, action, and outcome so readers can understand it independently.

```gherkin
Feature: Apply promo code

  Scenario: Apply code when cart is eligible
    Given code SAVE10 is active
    And the code discounts 10 percent, capped at 50000 VND
    And the total value of eligible items is 400000 VND
    When the buyer applies code SAVE10
    Then the order receives a 40000 VND discount
    And the total payable decreases accordingly
```

In this example:

- `Feature` names the business capability being described.
- `Scenario` states one meaningful situation.
- `Given` establishes initial state and data.
- `When` describes a primary action or event.
- `Then` describes observable outcomes.
- `And` and `But` connect additional conditions or outcomes.

A scenario should have one primary action and one clear behavioral goal. When multiple independent actions exist, split into separate scenarios, or model them sequentially only when ordering itself is part of the rule.

### Writing Clear Given Steps

Given describes the preconditions needed to reproduce the situation. Data must be specific enough to establish system state. "Given a valid user" can be too vague; state that the account is active, authenticated, and authorized if those conditions affect behavior.

Avoid stuffing irrelevant technical data into Given. Keep only details affecting the rule under test. Shared setup steps can be consolidated, provided readers still understand each scenario without guessing.

### Writing Clear When Steps

When describes the action or event triggering behavior—for instance, the buyer applies a code, an admin approves a request, or the system receives a payment event. Avoid bundling multiple independent operations into one When, which obscures which action caused the result.

If behavior depends on time or asynchronous events, specify the timestamp or triggered event explicitly. "When the system processes" is too vague unless the actor or starting condition is identified.

### Writing Observable Then Steps

Then should state checkable outcomes such as discount amount, order status, error message, record counts, or resource effects. Avoid vague claims like "the system works properly", "processed successfully", or "displays correctly" without explicit criteria.

One action may produce multiple consequences. For example, rejecting a promo code requires verifying both the appropriate message and that the order total remains unchanged. Checking only the message could miss a bug where the system deducted money even while the UI showed a rejection.

## 5. From Business Rules to BDD Examples and Acceptance Tests

Consider a promo-code policy confirmed by the business owner:

- The code must be active and within its validity period.
- Eligible items subtotal must be 300,000 VND or more.
- Discount is 10% on eligible item value, capped at 50,000 VND.
- Products outside eligible categories are excluded from the discount base.
- When ineligible, the system rejects the code and leaves the total unchanged.

These rules form the test basis. The team also needs to confirm time zones, start/end boundary inclusivity, rounding rules, and message priority when multiple conditions fail. The examples below assume the validity window is inclusive of the start timestamp and exclusive of the end timestamp, with amounts computed in whole VND and no fractions in the sample data.

### Success Behavior Example

```gherkin
Feature: Apply promo code

  Rule: Code applies only when cart is eligible

    Scenario: Discount 10 percent when eligible value is 400000 VND
      Given code SAVE10 is active and within its validity period
      And the code discounts 10 percent, capped at 50000 VND
      And the cart contains 400000 VND of eligible-category items
      When the buyer applies code SAVE10
      Then the order discount is 40000 VND
      And the total payable decreases by 40000 VND
```

### Minimum-Threshold Rejection Example

```gherkin
Scenario: Reject when eligible value is below minimum threshold
  Given code SAVE10 is active and within its validity period
  And the cart contains 299999 VND of eligible-category items
  When the buyer applies code SAVE10
  Then the code is rejected for not meeting the minimum threshold
  And the total payable remains unchanged
```

### Maximum-Discount Cap Example

```gherkin
Scenario: Do not discount beyond the maximum cap
  Given code SAVE10 is active and within its validity period
  And the code discounts 10 percent, capped at 50000 VND
  And the cart contains 600000 VND of eligible-category items
  When the buyer applies code SAVE10
  Then the order discount is 50000 VND
  And the total payable decreases by 50000 VND
```

These scenarios are acceptance examples. They clarify business-level behavior and can become automated or manual test cases. Each scenario should link to its source requirement or rule ID so when policy changes, the team knows which checks need review.

## 6. Using Scenario Outline and Examples for Data Variants

When the same rule must be tested with multiple datasets, Gherkin provides `Scenario Outline` and `Examples` tables. Each row creates one execution with the corresponding values.

```gherkin
Scenario Outline: Check minimum threshold and maximum cap of promo code
  Given code SAVE10 is active and within its validity period
  And the cart contains <subtotal> VND of eligible-category items
  When the buyer applies code SAVE10
  Then the code application result is <result>
  And the discount is <discount> VND

  Examples:
    | subtotal | result | discount |
    | 299999   | REJECT | 0        |
    | 300000   | ACCEPT | 30000    |
    | 400000   | ACCEPT | 40000    |
    | 500000   | ACCEPT | 50000    |
    | 600000   | ACCEPT | 50000    |
```

This table checks immediately below the threshold, at the threshold, inside the valid range, and at/above the discount cap. When using Scenario Outline, every row must have clear meaning and expectations. Do not lump different rules into one table simply because they share a couple of data columns.

If rejection outcomes depend on cause, add a reason column or split scenarios so messages and postconditions stay unambiguous. If an Examples row cannot reproduce reliably, check setup data, clocks, and environment preparation.

## 7. Collaborative Practice: Three Amigos

A common practice in BDD and ATDD is the "Three Amigos" discussion bringing together three perspectives:

- **Business or product:** user goals, rules, exceptions, and priorities.
- **Testing:** scenarios, boundary data, risks, observability, and evidence.
- **Development:** feasibility, technical interpretation, system constraints, and integration cases.

Three perspectives do not literally mean strictly three people. The name emphasizes balancing business intent, verifiability, and implementation. Security, operations, data, or integration specialists can join whenever rules involve their domains.

An effective session typically follows this sequence:

1. Read the requirement and confirm the user outcome needed.
2. State the simplest success example.
3. State failure examples, exceptions, and boundary cases.
4. Check interacting condition combinations and relevant states.
5. Identify data, expected results, and verification sources.
6. Log unresolved questions, owners, and decision deadlines.
7. Turn agreed examples into acceptance criteria and test cases.

The goal of the session is to agree on behavior, not debate implementation details before rules are understood. If the team cannot agree on a case, record an explicit assumption or keep it as an open question. Never place an unapproved interpretation into the specification as an official rule.

## 8. Turning Examples into Executable Specifications

To make a scenario runnable, connect Given–When–Then steps to setup operations, feature invocation, and result verification. Example:

| Specification Step | Execution Layer Responsibility |
|---|---|
| Given code SAVE10 is active | Create or load promo code with defined status and validity window |
| Given the cart contains 400000 VND of eligible items | Prepare cart with matching item values and categories |
| When the buyer applies the code | Invoke code application via UI, API, or appropriate test layer |
| Then the discount is 40000 VND | Read returned result or persisted data and compare to expectation |
| And total payable decreases by 40000 VND | Verify payable total, not just displayed banner |

In a Gherkin project, each step binds to an execution function. Simplified illustration:

```python
@given('code SAVE10 is active and within its validity period')
def active_coupon(context):
    context.coupon = create_coupon(
        code='SAVE10', active=True, discount_rate='0.10', max_discount=50000
    )

@when('the buyer applies code SAVE10')
def apply_coupon(context):
    context.result = checkout.apply_coupon('SAVE10')

@then('the order discount is 40000 VND')
def verify_discount(context):
    assert context.result.discount_amount == 40000
```

This merely illustrates how specification steps bind to test code. Function and object names here do not belong to any specific system API. In real implementations, data setup must be isolated across runs and assertions must read from trustworthy data sources.

### Layers Needed for Reliable Execution

- **Specification:** scenarios describing behavior and expectations in shared language.
- **Step definitions or glue code:** maps each step to test actions.
- **Fixtures and data:** prepares required states, accounts, products, and configuration.
- **Drivers or adapters:** interacts with APIs, UI, services, or the system under test.
- **Assertions:** compares actual outcomes against acceptance conditions.
- **Test runner and reporting:** executes checks, aggregates results, and stores evidence.

Specifications should depend on observable behavior. Adapters can evolve when architecture or UI changes without forcing the team to rewrite scenarios, provided the behavioral contract remains unchanged.

### Choosing the Right Automation Level

Not every scenario needs end-to-end UI automation. Execution can happen at multiple layers:

- **API or service:** well-suited for verifying business rules, responses, data, and integration contracts.
- **Integration:** suited when behavior spans multiple components or inter-service messages.
- **End-to-end UI:** suited for critical user journeys and genuinely visual outcomes.
- **Manual or expert review:** suited for criteria hard to automate, such as usability feel, copy quality, or business judgment requiring human sign-off.

Pick the lowest layer that still verifies the behavior of interest while retaining select end-to-end scenarios for critical journeys. Overusing UI tests makes suites slow and brittle to layout changes, whereas API-only checks can miss navigation or display defects.

## 9. Living Documentation and Traceability

When scenarios are maintained alongside the product and executed regularly, they become *living documentation*. Living documentation reflects current system behavior through agreed examples and recent execution results.

To keep living documentation trustworthy:

- Link every scenario to its source requirement, rule, or acceptance criterion.
- Name scenarios after behaviors, avoiding technical names incomprehensible to business readers.
- Keep expected results observable with clear oracles.
- Keep data and environments reproducible.
- Update scenarios whenever rules change.
- Include build version, environment, run timestamp, and outcome in reports.

A minimal traceability matrix can look like:

| Requirement | Rule | BDD Scenario | Acceptance Test | Evidence |
|---|---|---|---|---|
| DISC-01 | Only active codes may be used | Apply active code | BDD-DISC-01 | Application result and code status |
| DISC-02 | Minimum eligible total 300,000 VND | Reject below threshold; accept at threshold | BDD-DISC-02, BDD-DISC-03 | Eligible total and discount amount |
| DISC-03 | 10% off, capped at 50,000 VND | Discount within cap; cap applied | BDD-DISC-04, BDD-DISC-05 | Pre- and post-discount totals |
| DISC-04 | Out-of-category items excluded | Cart contains ineligible items | BDD-DISC-06 | Line-item details and calculation basis |

Bidirectional traceability supports impact analysis. From a requirement, you can locate scenarios to re-run; from a scenario, you can explain which rule it protects. When a test fails, these links identify impacted business scope and evidence to inspect.

## 10. Quality of Examples and Scenarios

A good scenario should be:

- **Business-meaningful:** readers understand why the behavior matters.
- **Focused:** verifies one main rule or outcome.
- **Concrete:** data, state, conditions, and outcomes leave no room for multiple interpretations.
- **Observable:** Then states verifiable system outcomes.
- **Reproducible:** Given builds stable context independent of random data or uncontrolled environments.
- **Traceable:** links to requirements or business decisions.
- **Reasonably independent:** does not depend on execution order of other scenarios without a business reason.

### Avoiding Overly Technical Scenarios

The following scenario is hard to discuss with business stakeholders because it exposes implementation details:

```gherkin
Scenario: Update coupon record
  Given the coupons table has a row with status = 1
  When calling CouponService.apply() with userId = 42
  Then column discount_value is updated to 40000
```

When these internals are not the contract under test, describe behavior instead:

```gherkin
Scenario: Buyer receives valid discount
  Given an active promo code and an eligible cart
  When the buyer applies the code
  Then the order is discounted according to the code policy
```

Technical checks are still necessary, but belong at the appropriate test layer with titles reflecting technical goals. Business-level BDD scenarios should stay resilient to internal refactors that preserve behavior.

### Avoiding Overly Long or Overly Generic Scenarios

A long scenario with multiple actions and independent Then blocks is hard to diagnose upon failure. Split independent outcomes into separate scenarios, keeping long scenarios only when a multi-step sequence is an end-to-end business journey needing continuous verification.

Scenario Outline can also be overused. If each row tests a different rule or requires different setup, split them to preserve clarity. Conversely, when multiple datasets differ only in values under one rule, Examples tables prevent duplication.

## 11. Limitations and Risks in Practice

- **Specifications alone do not guarantee right requirements.** Examples are accurate only if stakeholders agree on valid business rules and data sources.
- **Automation alone does not create shared understanding.** A green Gherkin suite can still verify a misunderstanding if business collaboration was skipped.
- **UI scenarios can be fragile.** Layout or selector changes can break tests even when business behavior stays intact.
- **Duplicated step definitions hurt maintainability.** Keep steps meaningful and reuse them sensibly.
- **Shared test data causes coupling.** Scenarios may fail flakily if they mutate the same account, promo code, or order.
- **Stale specifications erode trust.** When requirements change without updating examples, living documentation misleads readers.
- **Frequent runs without environment control.** Unstable results may come from dirty data, external services, or environments rather than product bugs.
- **Equating BDD with Given–When–Then syntax.** Syntax is just representation; the core value lies in collaboration, examples, and behavioral alignment.

## 12. Practical Workflow from Requirements to Executable Specifications

Apply this workflow per feature:

1. **Identify user goals and scope.** State who needs which behavior and why.
2. **Gather business rules.** Identify conditions, exceptions, states, limits, and side effects.
3. **Hold a Three Amigos discussion.** Align understanding across business, testing, and development.
4. **Create concrete examples.** Start with success cases, then add rejections, boundaries, combinations, and risk cases.
5. **Define acceptance criteria.** Write observable expected results and specify oracles.
6. **Express in Given–When–Then or a suitable format.** Keep scenarios short, focused, and written in business language.
7. **Review completeness and consistency.** Cross-check examples against decision tables, state models, or source rules as needed.
8. **Choose execution layer.** Decide whether to verify via API, integration, UI, or manually based on the target behavior.
9. **Automate and execute checks.** Bind descriptive steps to repeatable data, actions, and assertions.
10. **Maintain traceability and living documentation.** Update scenarios, criteria, and links when requirements change; review reports at release time.

### Template for Recording a Specification by Example

| Field | Content to Record |
|---|---|
| Requirement ID | ID or link to source requirement |
| Business goal | Outcome the user needs to achieve |
| Rules | Conditions, limits, exceptions, and relevant policies |
| Actor | User, administrator, service, or event |
| Given | Initial state and required data |
| When | Triggering action or event |
| Then | Observable outcomes and side effects to confirm |
| Oracle | Authoritative source verifying expected results |
| Execution level | Manual, API, integration, or end-to-end UI |
| Automation link | Test ID, feature name, or scenario path |
| Risks & assumptions | Unclear points, impact of wrong behavior, and approver |

## 13. Self-Review Before Accepting a Specification

Before handing a specification to development or automation, check:

- Have stakeholders agreed on business goals and rules?
- Do examples cover success, rejection, boundary, and key risk cases?
- Does Given provide enough conditions to reproduce the situation?
- Does When identify one clear main action or event?
- Does Then describe observable outcomes, including critical data impacts?
- Do expected results have a clear oracle or acceptance criterion?
- Are scenarios readable by business stakeholders and resilient to internal changes?
- If automated, are descriptive steps wired properly to data, actions, and assertions?
- Can scenarios run independently, repeatably, and produce trustworthy evidence?
- Does traceability link requirements to scenarios and execution results?

BDD helps teams speak a shared language about behavior; ATDD turns acceptance criteria into testable development targets; executable specifications bring agreed examples into repeatable verification pipelines. Combined properly, they reduce misunderstandings, keep test cases tightly aligned with business rules, and preserve clear evidence of system behavior.
