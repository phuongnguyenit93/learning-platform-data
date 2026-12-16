# Test Oracle: What Basis Determines Whether a Result Is Right or Wrong

> **Chapter: Evaluation Basis** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A test may run technically successfully yet still fail to answer the key question: is the result produced by the software correct? To reach a conclusion, a tester needs a **test oracle** — a basis or mechanism that determines which result is acceptable under the given conditions. An oracle can come from approved requirements, business rules, API contracts, reference models, data invariants, relationships across multiple runs, or human evaluation against clear criteria. This lesson guides you in selecting a reliable oracle, translating it into an observable expected result, and handling cases transparently when it is not yet certain what is right.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what a test oracle is and distinguish an oracle from a test basis, expected result, actual result, and assertion.
2. Identify commonly used oracle sources: requirements, acceptance criteria, business rules, contracts, standards, models, reference data, and experts.
3. Choose an oracle type suited to the testing characteristics, from deterministic outputs to invariants, metamorphic relations, and human judgment.
4. Construct concrete, conditional, and observable expected results.
5. Detect weak oracles, implementation-dependent oracles, or oracles based on unapproved assumptions.
6. Handle cases with non-deterministic, unstable, random, or time- and environment-dependent results.
7. Record sources, versions, limitations, and evidence so pass/fail conclusions are traceable.

## 2. What Is a Test Oracle?

A **test oracle** is a source of information, rule, or mechanism used to determine whether an observed result is correct or acceptable. An oracle answers the question:

> **Under these conditions and with this data, what result must the system produce, and what basis allows us to conclude so?**

For example, an approved requirement states: "Orders with a merchandise subtotal after discount of 500,000 VND or more qualify for free standard domestic shipping." When testing an order with a post-discount subtotal of 500,000 VND, this rule serves as the oracle for an expected shipping fee of 0 VND, provided the order belongs to the eligible region and delivery method within the specified scope.

An oracle does not have to be a fixed number. It can be:

- A specific value, such as a total amount that must equal 470,000 VND.
- A condition, such as unauthorized users not being allowed to view a record.
- An invariant, such as reserved quantity not exceeding sellable quantity.
- A relationship across runs, such as reordering input lines not changing the total.
- A state model, such as an order only transitioning to CONFIRMED after inventory is successfully reserved.
- A human evaluation criterion, such as a user completing a task without assistance under defined conditions.

An oracle may be executed manually or automatically. An assertion in code is merely a way to check the oracle; the assertion itself does not make the oracle correct.

### 2.1. Distinguishing Related Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Test basis** | Documentation/information serving as the foundation for test analysis and design | REQ-SHIP-01, API contract, state model |
| **Test oracle** | Basis or mechanism that decides whether a result is acceptable | Free shipping rule starting at 500,000 VND after discount |
| **Expected result** | Specific result predicted for a test case based on the oracle | For an eligible 500,000 VND order, standard shipping fee is 0 VND |
| **Actual result** | What is actually observed when running the test | API returns a shipping fee of 30,000 VND |
| **Assertion** | Condition checked to compare actual against expected/oracle | assert response.shipping_fee == 0 |
| **Evidence** | Supporting artifacts backing the conclusion | Request/response, order record, logs, traces, screenshots |

A test basis may contain many rules, but not every line in a document is clear enough to act as an oracle. An expected result is the outcome for a specific scenario; an oracle is the basis for deriving and evaluating that outcome.

### 2.2. Example of a Test Case with an Oracle

| Component | Content |
| --- | --- |
| Requirement | REQ-SHIP-01: eligible orders receive free standard domestic shipping |
| Preconditions | Address is in the domestic region; shipping method is standard; no other exceptions apply |
| Data | Merchandise total after discount: 500,000 VND |
| Action | Calculate shipping fee |
| Oracle | Approved threshold rule, including the exact threshold value |
| Expected result | Shipping fee equals 0 VND |
| Actual result | API returns shipping fee of 30,000 VND |
| Conclusion | Fail, provided the actual build, data, and conditions match the recorded preconditions |

If the requirement only states "large orders get free shipping" without defining "large," you cannot arbitrarily pick 500,000 VND as the oracle. First, the threshold, calculation basis, and applicability scope must be clarified with an authorized owner.

## 3. Why Is a Test Oracle Important?

A test needs both an action and an evaluation method. Merely performing an operation and recording "no error seen" is not enough to draw a conclusion.

A weak or incorrect oracle can lead to:

- **False positives:** reporting a defect even though the system follows the policy correctly.
- **False negatives:** missing a defect because the expected result is written too loosely or only checks surface-level responses.
- **Inconsistent testing:** testers apply different rules to the same scenario.
- **Self-validating implementation tests:** code and expected results use the same flawed algorithm.
- **Misleading coverage:** many tests pass without checking critical rules.
- **Unfounded debates:** the team disagrees on right vs. wrong without knowing who has decision authority or which document is in effect.

For example, an API returns HTTP 200 after creating an order. If the test only asserts status 200, it can pass even if the order is not persisted, the total is wrong, or inventory is not reserved. An oracle must include postconditions meaningful to the requirement, not just a technical signal.

## 4. Common Sources of Test Oracles

### 4.1. Approved Requirements and Acceptance Criteria

This is typically the primary source for product behavior:

- Requirements or user stories with an ID and version.
- Acceptance criteria with clear conditions, actions, and outcomes.
- Business rules confirmed by the owner.
- Requirement clarification decisions recorded in the work management system.

When using them, verify that the source is still in effect, at the right version, within scope, and properly approved. An old ticket or an unapproved comment does not automatically replace the current requirement.

### 4.2. Interface Contracts and Technical Specifications

For APIs, events, or integrations, an oracle may come from:

- OpenAPI/JSON Schema or equivalent schemas.
- Request/response rules, status codes, and error formats.
- Event schemas, ordering, retries, idempotency, and contract versions.
- Applicable protocols, standards, or technical specifications.

For example, a contract specifies that a request missing a required field must return a schema validation error. A test can verify the error code, response structure, and that no business record is created.

A technical contract does not necessarily define the entire business policy. An API returning the right error code per contract can still violate product rules if data is processed incorrectly.

### 4.3. Regulations, Standards, and External Requirements

Some oracles come from:

- Applicable laws, regulations, and compliance requirements.
- Industry or technical standards the project has committed to.
- Contractual terms with customers or partners.
- Organizational security, privacy, and data retention policies.

For these sources, verify the exact version, scope of application, and the authority authorized to interpret them. Testers can verify technical evidence, but must not substitute for legal, security, or compliance experts to make decisions outside their competence and authority.

### 4.4. Models, Reference Algorithms, and Golden Datasets

An independent model or validated reference data may be used:

- Decision tables.
- State models.
- Formulas confirmed by business or domain experts.
- Reference/golden datasets.
- An independently verified implementation.

For example, a tax calculation system can be cross-checked against a reference spreadsheet verified by finance experts. Record how the data was generated, rounding rules, version, and approval source of the reference table.

### 4.5. Subject-Matter Experts and Representative Users

Some outcomes are hard to evaluate purely by formula:

- Comprehensibility of a message.
- Task completion capability.
- Visual or content quality.
- Suitability of a business workflow.

When using human judgment as an oracle, consistent criteria, instructions, context, and recording methods are required. For example, "nice UI" is a vague criterion; "participants locate the confirm button and complete the task unassisted in the defined scenario" can be observed and evaluated more clearly.

### 4.6. Current Behavior or Legacy Versions

A legacy system can provide reference data, but it is not automatically a correct oracle:

- Current behavior may already contain defects.
- Policies may have changed.
- Historical data may have been created by a different version.
- Backward compatibility may apply only to part of the API or a subset of customers.

Only use legacy behavior as a basis when approved requirements or decisions confirm that the behavior must be preserved. If unclear, record it as actual behavior or as a clue to raise a question.

## 5. Types of Oracles and When to Use Them

A single predetermined output is not always known in advance. Choose the oracle type according to the nature of the problem.

| Oracle Type | Evaluation Method | Suitable Situations |
| --- | --- | --- |
| **Exact-value oracle** | Compare against a specific value | Formulas, status codes, deterministic calculations |
| **Rule/condition oracle** | Check conditions or rules | Authorization, validity conditions, thresholds |
| **Invariant oracle** | Check invariants that must always hold | Non-negative balance, reserved stock within limits, no duplicate orders |
| **Model-based oracle** | Compare against states/behavior of a reference model | Workflows, state machines, protocols |
| **Metamorphic oracle** | Check relationships across multiple runs when exact outputs are unknown | Complex algorithms, big data processing, ML, or transformations |
| **Differential oracle** | Compare multiple independent implementations | Compilers, parsers, libraries, or multi-version engines |
| **Statistical oracle** | Check distributions, error margins, or statistical thresholds | Performance, simulations, stochastic systems |
| **Human/heuristic oracle** | Evaluate using a rubric and expertise | Usability, content, visuals, workflows |

Oracle types can be combined. For example, a payment transaction may use an exact-value oracle for the amount, an invariant oracle for uniqueness, a model-based oracle for transaction state, and a human oracle for message clarity.

### 5.1. Exact-Value Oracle — Deterministic Results

This is the most intuitive form: given known inputs and conditions, the expected result is specifically determined.

Example:

```python
def test_total_after_discount():
    subtotal = 200_000
    discount = 30_000
    expected_total = 170_000

    actual_total = calculate_total(subtotal, discount)

    assert actual_total == expected_total
```

The test is reliable only when the total calculation and rounding rules are clear. If the system also involves taxes, fees, or multiple discount types, the test must specify the calculation order and units. Do not make up an expected total just because the math in the test looks reasonable.

### 5.2. Rule/Condition Oracle — Rules and Conditions

The outcome may be the truth value of a condition rather than a single value.

For example, a user who does not own an order and lacks support permissions must not view order details. The oracle may require:

- The API denies access per the contract.
- No sensitive data is returned in the response.
- No successful action is written to the audit log.
- The order status remains unchanged.

Checking only a 403 status code may be insufficient if the response still leaks data or another endpoint bypasses the permission check.

### 5.3. Invariant Oracle — Invariants

An **invariant** is a condition that must always hold within a defined state scope, even across multiple operations or runs.

Examples:

- Reserved quantity never exceeds sellable quantity.
- Total refunded amount never exceeds total captured amount per policy.
- One idempotency key produces at most one logical business effect.
- A locked account cannot be granted new permissions.
- The sum of allocated amounts equals the total to allocate, within an allowed tolerance if rules use floating-point numbers.

Invariants are especially useful for stateful testing, concurrency, property-based testing, and distributed systems. Precisely define the scope and timing of the check; for example, inventory may distinguish reserved, sold, and returning stock.

### 5.4. Model-Based Oracle — Reference Models

A model describes valid states and allowed transitions. The test executes a sequence of actions and compares system state against the model's state.

Example order state model:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: confirm order
    PENDING_PAYMENT --> PAID: payment succeeded
    PENDING_PAYMENT --> CANCELLED: valid cancellation
    PAID --> REFUND_PENDING: refund requested
    REFUND_PENDING --> REFUNDED: refund completed
    PAID --> FULFILLING: start fulfillment
    FULFILLING --> SHIPPED: handed over to carrier
```

If the system transitions directly from DRAFT to SHIPPED without an authorizing rule, the model can detect an invalid state transition. The model must reflect approved policy; an illustrative diagram does not automatically become a project standard.

### 5.5. Metamorphic Oracle — Relationships Across Runs

In some problems, it is difficult to know the exact correct output for every input. However, we know that a specific input transformation must produce a defined relationship between outputs.

Example with a sorting function:

- Sorting a list and then sorting the result again must yield the same list.
- Adding an element to the input means the output must still contain the exact original elements plus the new element.
- The result must be in non-decreasing order.

Example with cart total calculation:

- Reordering line items must not change the total if there is no order-priority rule.
- Splitting a line item of quantity 4 into two lines of the same product totaling quantity 4 does not change the total, if policy does not depend on individual lines.

Metamorphic testing does not require knowing all output values in advance, but requires knowing that the **metamorphic relation** holds for the problem. If line order affects promotions, you cannot assume permutations always preserve the result.

### 5.6. Differential Oracle — Comparing Implementations

Run the same input on two or more independent implementations and compare outputs. This is useful when no absolute oracle exists for each input:

- Comparing parsers between two libraries.
- Comparing a new version and an old version when compatibility is required.
- Comparing query results between two engines with the same semantics.

A difference does not automatically mean one implementation is wrong. You need to know which implementation is the reference, which standard applies, and whether differences are allowed. Two implementations sharing the same buggy algorithm or source can also fail in the same way.

### 5.7. Statistical Oracle — Variable Results

For stochastic systems, simulations, or performance, the expected result may be a distribution, error margin, or statistical threshold rather than a fixed number.

Examples:

- Response time p95 does not exceed the approved threshold under defined load and configuration.
- Simulation error stays within the allowed margin relative to reference data.
- A randomized algorithm produces an output distribution within statistical bounds across a sufficiently large number of runs.

Define sample size, sampling method, environment, load, confidence level, and calculation method. Do not conclude fail from a single run when criteria are defined over a distribution; likewise, do not use averages to hide latency tails or poorly served user segments.

### 5.8. Human Oracle — Human Evaluation

Some attributes require evaluation by experts or users. To keep results consistent:

- Define criteria before viewing results.
- Use a rubric or scale with descriptions for each level.
- Select evaluators with appropriate expertise/context.
- Record tasks, conditions, data, and responses.
- When needed, use multiple evaluators and a disagreement resolution process.

Example: evaluating error messages:

| Criterion | Passes When |
| --- | --- |
| States the problem | User understands which data or condition is invalid |
| Actionable guidance | Provides a feasible next step |
| Accurate | Does not claim an operation succeeded when it actually failed |
| Noticeable | Message is tied to the relevant field or action |

This rubric reduces subjectivity, though testing with real users and realistic contexts is still needed.

## 6. Building an Oracle from Requirements

A requirement can be a good source, yet still needs to be translated into concrete test rules. Follow this process:

1. **Identify the source:** requirement ID, version, approver, effective date.
2. **Extract conditions:** roles, data, states, timing, configuration, and scope.
3. **State the rule:** what the system must do and under which conditions.
4. **Identify exceptions:** invalid data, timeouts, retries, insufficient permissions, competing states.
5. **Select the oracle type:** exact value, condition, invariant, model, relation, or evaluation.
6. **Derive expected results:** describe concrete results for each test case.
7. **Determine observation points:** API, UI, DB, events, logs, traces, or task evaluation.
8. **Independent review:** have an authorized owner or domain expert review the oracle before concluding.

### 6.1. Example: Turning a Requirement into an Oracle

Requirement:

> Users can reset their password via a link sent by email. The link is single-use and expires after a duration defined by security policy.

Points needing clarification:

- Does "users" include locked accounts or unverified email accounts?
- Does the expiration period start when the token is generated or when the email is sent?
- Can an earlier token be reused after the password is changed successfully?
- If two requests use the same token nearly simultaneously, should at most one succeed?
- If the email arrives late after token expiration, what message and resend flow apply?
- What is the exact expiration duration and who approves it?

Once the policy is confirmed, an oracle can be created:

| Claim | Oracle | Observation Point |
| --- | --- | --- |
| Valid, unexpired token | Allows password reset per policy | API returns success; new password works |
| Invalid token | Rejects and does not change password | Response and account state |
| Expired token | Rejects; guides user to request a new link | Response, UI, and state |
| Already used token | Disallows reuse | Second attempt is rejected |
| Two concurrent requests with same token | At most one password reset succeeds | Audit/events and credential state |

Do not pick an expiration duration yourself if the requirement does not specify one. You may use an assumed value in prototype tests, but mark it provisional and do not use it as a release pass/fail basis without approval.

## 7. Oracles for Boundary Data, Time, and Calculations

Oracle errors often occur when data depends on units, time zones, rounding, or timing.

### 7.1. Boundary Values and Units

With a free-shipping threshold of 500,000 VND:

| Input | Expected Result per Illustrative Rule |
| ---: | --- |
| 499,999 VND | Shipping fee applies |
| 500,000 VND | Free shipping |
| 500,001 VND | Free shipping |

The oracle must specify:

- Does the threshold apply to the total before or after discount?
- Are taxes, service fees, or shipping fees included in the total?
- Does the condition include the exact threshold value?
- Is the unit VND or another currency?
- Can amounts have fractional parts, and at which step does rounding occur?

### 7.2. Number Rounding

Avoid binary floating-point numbers for money calculations when the system requires currency precision. The oracle must specify the rounding rule:

- Half-up, half-even, or another rule?
- Round per line item or on the final total?
- Store and transmit amounts in minor units or as decimals?
- Is tax calculated before or after discount?

Illustrative Python example using Decimal:

```python
from decimal import Decimal, ROUND_HALF_UP


def round_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def test_round_money_half_up():
    assert round_money(Decimal("10.5")) == Decimal("11")
    assert round_money(Decimal("10.4")) == Decimal("10")
```

This is an example of a hypothetical rounding rule. Only use ROUND_HALF_UP as an oracle if the system's financial policy confirms that rounding method.

### 7.3. Time, Time Zones, and Expiration Dates

For expiring tokens or booking schedules, specify:

- Are timestamps stored in UTC or local time zone?
- Does "expires at 10:00" include the exact instant 10:00?
- Where is the system clock sourced from, and what clock skew is allowed?
- Is daylight saving time relevant?
- Can tests control the clock or use fixed timestamps?

A good test should use a simulated clock or deterministic time data rather than depending on the real clock, unless the goal is to test clock synchronization.

## 8. Oracles in Non-Deterministic or Asynchronous Systems

Some systems do not return results immediately or do not guarantee the same processing order. The oracle must account for those characteristics.

### 8.1. Asynchronous Processing

For example, after an order is created, the system emits an event for the notification service to send an email. Tests should not assume the email appears within the same millisecond if the contract allows asynchronous processing.

The oracle may specify:

- The order is created in the appropriate state immediately after the API response.
- The event is emitted with the matching order ID.
- Within the agreed time window, the notification is created or has an observable retry/failure status.
- Retries do not create duplicate notifications outside policy.

Deadlines and retry mechanisms must come from approved requirements or SLAs. Tests need bounded polling with a timeout rather than arbitrarily short fixed sleeps or infinite waits.

### 8.2. Random Outputs

For random code generation algorithms, do not assert a fixed string if the algorithm does not guarantee a specific value. You can check:

- Format and length.
- Entropy level or security criteria per specification.
- Uniqueness within a defined scope and sample size.
- Proper verification of the code by the corresponding system.

Checking "never collides" with a finite sample is too strong a conclusion. Define probability/risk, sample size, and appropriate evaluation methods.

### 8.3. Eventual Consistency Systems

If a change is synchronized across multiple services, states in different places may legitimately differ for a valid window. The oracle must state:

- Which state is the authoritative source for the transaction?
- What is the maximum acceptable synchronization delay?
- When is it considered a failure?
- Are intermediate states valid?
- How are sync failures detected and handled?

Do not assert that all data replicas update instantaneously when the architecture specifies eventual consistency. However, also do not use "eventual" to ignore a committed time bound or invariant.

## 9. Oracles for Non-Functional Testing

Non-functional test oracles typically include thresholds, measurement conditions, and evaluation methods.

| Type | Example Oracle | Conditions to Record |
| --- | --- | --- |
| Performance | p95 response time does not exceed approved threshold | Load, data, environment, duration, concurrent users |
| Scalability | Throughput increases per target when resources increase | Configuration, load level, and measurement method |
| Security | Unauthorized users cannot access resources; no sensitive data leaked | Roles, tokens, endpoints, data, and threat model |
| Resilience | Service recovers within defined RTO/RPO | Failure scenario, data, timing, and measurement |
| Usability | Users complete tasks meeting defined criteria | Tasks, user cohort, instructions, and rubric |
| Accessibility | Interface meets selected criteria/standard | Standard version, tools, and appropriate manual review |

For example, "the page must be fast" is not a sufficient oracle. An oracle may state "p95 of the search endpoint does not exceed 800 ms under 200 concurrent requests on the designated staging configuration with the documented reference dataset." Numbers in examples are illustrative only; actual thresholds must be approved by product/operations.

## 10. Evaluating the Quality of an Oracle

A good oracle must satisfy multiple properties:

| Property | Review Question |
| --- | --- |
| **Accurate and authoritative** | Is the source approved, in effect, and within scope? |
| **Unambiguous** | Can others derive the same result without guessing? |
| **Observable** | Are there points to verify outcomes, postconditions, or side effects? |
| **Appropriately independent** | Does the oracle avoid relying on the same code/logic under test? |
| **Repeatable** | Do identical conditions produce consistent conclusions? |
| **Sufficiently sensitive** | Does the oracle catch meaningful deviations or only check surface signals? |
| **Maintainable** | When requirements change, can affected tests and oracles be identified? |
| **Explicitly bounded** | Are unproven aspects clearly stated? |

### 10.1. Avoiding Implementation-Dependent Oracles

A common mistake is using the production function itself to compute the expected result:

```python
# Anti-pattern: expected is computed using the same logic under test
expected = production_calculate_total(order)
actual = production_calculate_total(order)
assert actual == expected
```

This test almost only proves the function returns the same value as itself. If the function is wrong, expected is equally wrong.

Instead, use independent reference data or reviewed rules:

```python
def test_total_for_known_order():
    # Data and result are independently calculated from approved rules.
    order = [
        {"unit_price": 100_000, "quantity": 2},
        {"unit_price": 50_000, "quantity": 1},
    ]

    expected = 250_000
    actual = calculate_subtotal(order)

    assert actual == expected
```

In real projects, expected data may be stored in fixtures or version-controlled reference sets. Reviewers must verify how the golden values were generated; hard-coding a number does not automatically make it trustworthy.

### 10.2. Overly Weak Oracles

Example:

```python
# Too weak: only confirms a response exists
assert response is not None

# Stronger: checks contract and meaningful postconditions
assert response.status_code == 201
assert response.json()["order_id"]
assert order_repository.exists(response.json()["order_id"])
```

The second check is appropriate only if the contract specifies status 201 and the test is authorized to inspect the repository. If the API is asynchronous, use an appropriate wait/status polling mechanism rather than reading immediately. Assertions must match the real contract, not a template applied blindly to every API.

### 10.3. Overly Strict Oracles

An oracle can also check details not covered by the contract:

- Comparing full JSON key order even when the contract does not specify ordering.
- Comparing exact message strings including punctuation when requirements only specify meaning.
- Asserting internal event ordering that is not guaranteed.
- Comparing timestamps to the millisecond when the system only guarantees second-level precision.

Overly strict oracles create brittle tests: valid implementation changes cause tests to fail. Only check attributes that are required or necessary to mitigate risk.

## 11. The Test Oracle Problem — When the Right Result Is Unknown

The **test oracle problem** is the difficulty of determining the correct outcome for a test. It arises when:

- Specifications are not clear enough.
- Outputs are too complex to compute independently.
- Outcomes depend on data, timing, network, or randomness.
- No trustworthy reference implementation exists.
- Evaluation requires human judgment.
- The system has multiple valid outcomes depending on context.

Not having a direct oracle does not mean testing is useless. You can shift to checking invariants, metamorphic relations, differential testing, models, rubrics, or gathering additional decisions. However, the level of certainty must be stated clearly.

### 11.1. When Requirements Are Ambiguous

Example requirement: "The system selects the best shipping option."

"Best" could mean cheapest, fastest, most reliable, or preferred partner by contract. The tester must not pick one interpretation unilaterally.

How to handle:

1. Record the ambiguity and concrete scenario.
2. Present interpretations that yield different outcomes.
3. State the impact on expected results and risk.
4. Ask the product/business owner to decide priority criteria.
5. Record the decision, scope, and effective date.
6. Translate the decision into an oracle and update tests.

### 11.2. When a Complete Oracle Is Not Yet Available

Several activities can be performed:

- **Exploratory testing:** explore and record actual behavior, uncover new questions/risks.
- **Characterization testing:** record current behavior of legacy systems to aid understanding and change, clearly marking it as an observed baseline rather than guaranteed correct behavior.
- **Metamorphic testing:** verify known relations across multiple runs.
- **Invariant checking:** verify conditions that must not be violated.
- **Expert review:** engage domain experts to define a rubric or model.

These activities can generate useful evidence, but must not automatically turn observed actual behavior into an official expected result.

### 11.3. Test Statuses When the Oracle Is Unclear

| Status | When to Use |
| --- | --- |
| **Ready** | Oracle and conditions are clear enough to execute |
| **Pass** | Actual satisfies the oracle under recorded conditions |
| **Fail** | Actual violates a substantiated oracle |
| **Blocked / Pending clarification** | Expected result cannot yet be determined or required decisions are missing |
| **Provisional** | Using a temporarily approved assumption with clear scope/expiration |
| **Not run** | Test has not been executed |

Do not file a defect solely because actual differs from personal expectation. You may file a clarification issue if policy is unclear; only file a defect when there is evidence actual violates an active requirement or contract.

## 12. Organizing and Managing Test Oracles

Oracles are part of the test basis and must be managed when requirements change.

### 12.1. Information to Record

| Field | Purpose |
| --- | --- |
| Oracle ID | Identifies the evaluation rule or mechanism |
| Requirement/claim ID | Links to what needs to be proven |
| Source/type | Requirement, contract, invariant, model, expert rubric, etc. |
| Source version | Version of document, API, or standard |
| Rule/expected behavior | Exact content used as the basis |
| Preconditions | Roles, data, state, time, and configuration |
| Observation point | API, UI, DB, event, log, trace, or evaluator |
| Owner/approver | Authorized person confirming validity |
| Effective date | Date when rule takes effect |
| Limitations | What the oracle does not prove, or exceptions |
| Related tests | Test cases and assertions using the oracle |

You do not need a complex record for every minor assertion. However, critical rules covering money, permissions, data, state, and compliance need sufficient metadata for others to understand the basis of conclusions.

### 12.2. When Requirements Change

When a policy changes, you need to:

1. Identify the old oracle and version in use.
2. Identify related test cases/assertions.
3. Update the test basis and oracle per the new decision.
4. Assess which tests need modification, addition, removal, or retention for compatibility checks.
5. Run risk-based regression.
6. Tie results to the build and effective date.

Do not simply edit expected results in a test script without updating the authoritative source. Otherwise, future reviewers will not know why expected behavior changed.

### 12.3. Reviewing Oracles Before Execution

Review against a checklist:

- Is the source accurate and authoritative?
- Does it conflict with other requirements or contracts?
- Are conditions and exceptions complete?
- Is the expected result observable?
- Do assertions check critical postconditions?
- Is the oracle dependent on the implementation?
- Does it allow for variability or eventual consistency?
- Are any limitations documented for reporting?

## 13. Integrated Example: Oracle for Order Placement and Payment

Suppose the approved requirement is:

> When a buyer confirms a valid order, the system creates an order in pending payment status. After receiving a valid payment confirmation from the payment gateway, the order transitions to PAID. Duplicate callbacks for the same transaction must not create additional orders or logical payments.

### 13.1. Oracle Breakdown

| Claim | Oracle Type | Rule |
| --- | --- | --- |
| Create order | Exact/rule | New order has a unique ID and status PENDING_PAYMENT |
| Payment succeeded | Model/state | Transitions to PAID only after valid confirmation |
| Duplicate callback | Invariant | One logical transaction creates no multiple payment effects |
| Invalid signature callback | Security/condition | Rejected; order status unchanged |
| Buyer views status | Human/acceptance + system | UI reflects accurate and understandable status |

### 13.2. Illustrative Test Cases

| Test ID | Conditions | Action | Expected Result |
| --- | --- | --- | --- |
| TC-PAY-01 | Valid cart, authorized user | Confirm order | One PENDING_PAYMENT order is created |
| TC-PAY-02 | Order pending payment, valid callback | Send success callback | Order transitions to PAID, transaction recorded accurately |
| TC-PAY-03 | Transaction already processed | Resend same callback | No second logical payment created |
| TC-PAY-04 | Callback with invalid signature | Send callback | Rejected; order status unchanged |
| TC-PAY-05 | Buyer opens details page after payment | View order | UI displays PAID status and required information |

### 13.3. Oracle Verification Levels

- **Unit:** verify state transition functions and idempotency key recognition.
- **Component integration:** verify Payment Service persists transactions and updates orders consistently.
- **System integration:** send callbacks from a sandbox or simulator per contract; check signatures, retries, and data.
- **System:** execute full order placement and payment flow, observing DB/API/UI.
- **Acceptance:** buyer or representative user confirms payment status and information are understandable.

No single test above proves every claim. For example, a unit test for idempotency does not prove real callbacks have valid signatures; an acceptance test showing PAID in UI does not prove the database lacks duplicate records without an appropriate observation point.

## 14. Practice Exercises and Reference Answers

### Exercise 1 — Distinguishing Oracle and Expected Result

Approved requirement: "Domestic orders with a post-discount subtotal of 500,000 VND or more receive free standard shipping."

**Question:** For an order with a post-discount subtotal of 520,000 VND, what is the oracle and what is the expected result?

**Suggested answer:** The oracle is the free standard shipping rule for domestic orders with post-discount subtotal at or above the 500,000 VND threshold. The expected result of the specific test is a standard shipping fee of 0 VND, under matching delivery type and region conditions.

### Exercise 2 — Finding a Weak Oracle

An order creation test only checks that the response is non-null.

**Question:** Why is this oracle weak? What should be added?

**Suggested answer:** A response may exist even with the wrong status code, an unpersisted order, or an incorrect total. Check contract compliance, order ID, status, data postconditions, and related side effects per requirements.

### Exercise 3 — Avoiding Implementation as Oracle

A developer uses the production function itself to compute expected total, then compares against that function's output.

**Question:** What value does the test provide? How to improve it?

**Suggested answer:** The test essentially compares against itself and will not detect logic defects. Use expected data calculated independently from approved rules, a reference model, or a reviewed golden dataset.

### Exercise 4 — Choosing Invariants

An e-wallet system handles many concurrent debit requests.

**Question:** Name two invariants usable as oracles.

**Suggested answer:** Non-negative balance if policy prohibits overdrafts; each transaction has a unique identifier and is not debited twice on retry. Confirm overdraft rules, pending states, and reconciliation handling before applying the invariant.

### Exercise 5 — Metamorphic Testing

A function sorting a list of numbers lacks precomputed expected outputs for all large lists.

**Question:** State three relations that can be checked.

**Suggested answer:** Output is in non-decreasing order; element count is unchanged; output multiset equals input multiset; sorting the result again leaves it unchanged. These relations help detect defects without enumerating expected outputs for every input.

### Exercise 6 — When the Oracle Is Unclear

A requirement states "choose the best option" without defining criteria for best.

**Question:** What should the tester do?

**Suggested answer:** Record the ambiguity, present scenarios distinguishing cheapest/fastest/preferred partner, state the impact on expected results, and ask the business owner. Meanwhile, you may run exploratory tests to log actual behavior and risks, without reporting pass/fail based on personal assumptions.

### Exercise 7 — Oracle for Asynchronous Timing

After order creation, a confirmation email is sent via a queue. Emails sometimes arrive after a few seconds.

**Question:** Why should you not assert the email appears immediately? What oracle is needed?

**Suggested answer:** Asynchronous workflows have legitimate latency. Define the SLA/deadline, emitted event, delivery status, retries, and no-duplicate conditions. The test should use bounded polling with the agreed timeout and record trace/correlation IDs.

### Exercise 8 — Evaluating Differences Between Two Implementations

Two libraries compute the same fee but return different results at a boundary value.

**Question:** Can you conclude the first library is wrong?

**Suggested answer:** Not yet. Identify the official rule, units, rounding mode, and which implementation is validated. Differential testing only detects discrepancies; it does not automatically tell which side is right.

## 15. Checklist Before Concluding Pass/Fail

- [ ] Test basis has a clear source, version, and scope.
- [ ] Oracle is defined and has appropriate authority.
- [ ] Preconditions, data, roles, timing, and configuration are recorded.
- [ ] Expected result is derived from the oracle, not personal expectation.
- [ ] Assertions verify the required behavior and postconditions.
- [ ] Oracle does not inadvertently reuse the implementation under test.
- [ ] Boundary values, exceptions, states, and side effects are considered.
- [ ] If outcomes are stochastic/asynchronous, relations, thresholds, or deadlines are defined.
- [ ] If mocks/sandboxes/reference data are used, limitations are explicitly stated.
- [ ] If the oracle is unclear, the test is marked blocked/pending clarification or provisional per convention.
- [ ] Actual result and evidence are tied to build, environment, and timestamp.
- [ ] Pass/fail conclusions do not exceed what the oracle and test actually proved.

---

## Key Takeaways

**A test oracle is the basis for deciding whether an observed result is correct.** An oracle can come from approved requirements, acceptance criteria, contracts, standards, models, reference data, invariants, relationships across runs, or human evaluation against a rubric. Expected result is the concrete outcome derived for a test case; actual result is what the system actually does; assertion is the check for conformance. An oracle must be accurate, unambiguous, observable, sufficiently independent, and have documented limitations. When the right result is unknown, clarify requirements or apply appropriate invariant/metamorphic/model-based/human evaluation while keeping status blocked if sufficient basis is lacking. A trustworthy test does not merely run — it must have a **clear reason to believe the expected result is genuinely right**.
