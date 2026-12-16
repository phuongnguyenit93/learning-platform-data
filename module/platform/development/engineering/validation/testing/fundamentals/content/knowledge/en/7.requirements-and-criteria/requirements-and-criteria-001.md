# Reading Requirements from a Verifiable Behavior Perspective

A requirement such as **"The checkout page must be fast, easy to use, and process accurately"** sounds reasonable, but a tester cannot yet create a reliable test case from this sentence. How many seconds is "fast"? Measured under what load conditions? "Easy to use" for which user group and what task? "Accurately" based on which pricing calculation rules? If everyone interprets it their own way, test results and release decisions will be inconsistent.

Reading requirements from a testing perspective means identifying **observable behaviors or measurable attributes**, under **defined conditions**, based on **expected criteria with a clear source**. Testers do not only ask "what does the feature do?" but also ask "who triggers it, what is the initial state, what data is used, how must the system respond, what must not happen, and what evidence proves the result?"

This lesson belongs to the **Requirements and Criteria** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The content helps learners read functional and non-functional requirements, identify ambiguities, transform requirements into test conditions and acceptance criteria, build test oracles, design test cases, establish traceability, and evaluate changes based on risk.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why requirements serve as the basis for determining expected results and test scope.
2. Identify the actor, trigger event, preconditions, data, expected behavior, post-processing state, and exceptions in a requirement.
3. Distinguish between functional requirements, business rules, data/interface rules, and non-functional requirements.
4. Identify ambiguous wording, missing conditions, contradictions, infeasibility, or unverifiability.
5. Transform requirements into acceptance criteria, test conditions, and test cases with clear expected results.
6. Identify test oracle sources and the evidence to collect.
7. Establish requirement–risk–test traceability, analyze impact when requirements change, and prioritize untested areas.

## 2. Why Read Requirements Before Designing Tests?

A **requirement** describes a need, behavior, constraint, or attribute that a product/system must satisfy. It serves as the basis for stakeholders to agree on **what is built**, **what is accepted**, and **what evidence is required**.

If a requirement is unclear, all of the following areas can drift:

- **Analysis and design:** each person interprets business rules differently.
- **Programming:** code implements an unagreed assumption.
- **Testing:** expected results are guessed or derived from the software itself.
- **Acceptance:** users and the development team disagree on the condition of "done."
- **Operations:** limits for performance, permissions, data, or recovery behavior are not determined in advance.

A test can only conclude pass/fail when there are **expected criteria applicable to the test condition**. When a basis is missing, testers need to clarify the requirement instead of inventing business policy themselves.

### 2.1. Distinguishing Needs, Requirements, and Acceptance Criteria

| Concept | Description | Example in Checkout |
|---|---|---|
| **Need / problem** | The outcome that users or the business need | The customer wants to know the final amount before confirming a purchase |
| **Product / system requirement** | What the product must provide or constraints it must meet | The checkout page displays item subtotal, discount, shipping fee, and total amount |
| **Business rule** | A condition determining a business outcome | Code SAVE10 gives 10% off the item subtotal, up to 100,000 VND |
| **Acceptance criteria** | Specific conditions to evaluate whether an item meets expectations | With an item subtotal of 800,000 VND, shipping fee of 30,000 VND, and a valid code, the total payable is 750,000 VND |
| **Test condition** | An aspect/condition that needs to be checked | Discount is not applied to the shipping fee |
| **Test case** | A specific set of data, preconditions, actions, and expected results | Create a cart of 800,000 VND, apply SAVE10, verify total is 750,000 VND |

These concepts are related but not identical. One need may be met by multiple product options; one requirement may need multiple acceptance criteria and test cases. One test case can also help verify multiple requirements if the relationship is clearly recorded.

### 2.2. Reading Requirements for Verification and Validation

- **Verification:** checking a work product or software against specified requirements/specifications. For example, does the total returned by the API match the approved SAVE10 formula?
- **Validation:** evaluating whether the solution meets the intended usage need. For example, do customers understand the price components and feel confident completing checkout?

A product can satisfy the requirements while the requirements do not yet fully reflect the need. Therefore, reading requirements well both helps create oracles for verification and helps identify questions to bring into validation with users/business stakeholders.

## 3. What Components Make Up Verifiable Behavior?

A requirement that is easy to convert into tests usually provides or allows clarifying the following components:

| Component | Question | Example |
|---|---|---|
| **Actor** | Who or which system performs the action? | Logged-in customer |
| **Trigger** | What event starts the behavior? | Customer clicks "Apply code" |
| **Precondition** | What state must exist beforehand? | Valid cart, active code |
| **Input** | What data and format are provided? | Code SAVE10, item subtotal, shipping fee |
| **Behavior / processing** | What rule must the system execute? | Calculate discount on item subtotal, apply cap |
| **Observable outcome** | What do the user/API/system see? | Discount amount and payable total are returned |
| **Post-processing state** | How is data saved or how does state transition? | Quote is created, order is not yet paid |
| **Exceptions and boundaries** | What happens when data is wrong, expired, duplicated, or missing? | Expired code gives no discount |
| **Quality constraints** | What thresholds must performance, security, and usability meet? | p95 response within the agreed limit |

Not every requirement needs to list all nine items in a form. However, if an item affects the expected result and is unclear, it is a question that must be resolved before concluding tests.

### 3.1. A Single Requirement Sentence May Contain Multiple Behaviors

Example: "Customers can pay quickly and securely by card or e-wallet."

This sentence contains at least these aspects:

- Customers are authorized to initiate payment.
- There are multiple payment methods.
- Each method has its own processing rules and responses.
- Transactions must protect data and access rights.
- There are response time or completion limits.
- Timeouts, retries, cancellations, and indeterminate states must be handled.

It should be split into smaller, independently testable requirements or clearly linked ones. If one overly broad sentence is kept, the team can easily test only the happy path and miss important states.

## 4. Types of Requirements and How to Read Them from a Testing Perspective

### 4.1. Functional Requirements

Describe **what the system must do**, under which conditions, and how it responds.

Example: "When a customer applies an active SAVE10 code to a valid cart, the system calculates a discount equal to 10% of the item subtotal, up to 100,000 VND, rounded down to the nearest whole VND."

Points to ask:

- What is a valid cart?
- Which time zone determines whether the code is active?
- Is the discount applied before or after taxes or fees?
- Can it be combined with other codes?
- If the code is invalid, does the system reject or ignore it, and what message is displayed?
- Do the total amounts saved, displayed, and sent to the payment gateway follow the same rule?

### 4.2. Business Rules and Data Rules

Business rules determine permissible outcomes according to policy: who has permission, when operations are allowed, and what limits apply. Data rules specify types, formats, domains, lengths, uniqueness, or referential relationships.

Examples:

- An account can only use a promo code once per campaign.
- Product quantity must be a positive integer.
- End date must be after start date.
- Each transaction must reference an existing order.

Do not confuse **valid input** with **permitted business action**. A syntactically valid customer ID may still lack permission to access that order. A properly formatted date may still fall outside the service schedule.

### 4.3. Interface and Integration Requirements

For UI/API, read for:

- Field names, data types, required/optional status, default values.
- Measurement units, rounding rules, encoding, and time zones.
- HTTP status or business status per contract.
- Error structure and how errors from dependent services are mapped.
- Version compatibility, retries, timeouts, ordering, and message idempotency/duplication.

Example: "The API returns the total amount" is not enough. It is necessary to specify **which field**, numeric or string type, currency unit, decimal representation, data source, status when the code expires, and which contract version applies.

### 4.4. Non-Functional Requirements

Describe **how well the product performs** or which quality attributes must be achieved. Examples:

| Attribute | Clarifying Questions | Example Testable Criteria |
|---|---|---|
| Performance | Which operation is measured, under what load, at which percentile, in which environment? | 95% of quote requests complete within 2 seconds at 100 requests/second in the agreed environment |
| Availability | Calculated over what window, which error types, is maintenance counted? | Monthly availability target is defined with a specific downtime calculation method |
| Security | Which assets, roles, permissions, and threats? | Unauthorized users cannot access order data of another account |
| Usability | Which users, which tasks, how is success measured? | Task completion rate and error levels are evaluated with a sample of target users |
| Compatibility | Which devices, browsers, OS, and versions? | Core flows work across the agreed environment matrix |
| Recoverability | When a component fails, what happens to state and data? | Retries do not create duplicate transactions; final state is determined per contract |
| Maintainability | Which standards/limits must be complied with? | Static analysis rules and mandatory reviews are met |

Not every attribute reduces to a single simple number. For security or usability, criteria may require scenarios, permission matrices, task observations, and expert evaluation. What matters is that criteria are **specific enough to make consistent decisions**.

## 5. Identifying Hard-to-Verify Requirements

A requirement can contain defects in wording, scope, or logic. Testers must detect them early and request clarification.

### 5.1. Ambiguous and Qualitative Terms

Words such as **fast, easy to use, friendly, secure, stable, optimal, appropriate, frequently, as soon as possible** do not by themselves produce measurable criteria.

| Weak Wording | Problem | More Verifiable Wording |
|---|---|---|
| System responds fast | No threshold, load, or measured operation | 95% of search requests respond in ≤ 2 seconds at 100 requests/second on environment X |
| User-friendly interface | Does not identify user/task | For the target user group, at least X/Y users complete task A without assistance in a defined test session |
| Promo code applies accurately | No formula or conditions | SAVE10 gives 10% off the item subtotal, up to 100,000 VND; fractional amounts rounded down; shipping fee is not discounted |
| System is secure | Does not state assets, behaviors, or permissions | Unauthorized users cannot read/modify orders of other accounts; access scenarios are verified against a permission matrix |
| Data is saved promptly | Unclear how long "promptly" is | After the API confirms success, the order status must be readable within at most 2 seconds under the defined load |

The numbers in the last column are **examples that must be confirmed by the requirement owner**, not automatically turned into policy. Testers should not decide on their own that "2 seconds" is the right threshold just because it is easy to write a test for.

### 5.2. Missing Conditions and Exceptions

"Customers can reschedule" is missing information:

- How long before the appointment can they reschedule?
- How many times can they reschedule?
- Is there a fee?
- What if the specialist has no available slots?
- If two people select the last remaining slot simultaneously, how does the system handle it?
- If a request times out even though the rescheduling succeeded, will a retry reschedule it again?

These cases can produce different expected results. Missing conditions, states, and expected responses must be added.

### 5.3. Contradictions Between Requirements

Example:

- Requirement A: customers can cancel an order anytime before delivery.
- Requirement B: once an order transitions to "in delivery," it cannot be cancelled.
- Another document allows cancellation within 15 minutes after entering "in delivery."

Do not pick whichever document seems more reasonable to you. Identify the authoritative source, current version, and business decision. After alignment, update related requirements and tests.

### 5.4. Non-Atomic or Multi-Meaning Requirements

"The system must allow fast, secure login, preserve sessions, and support all devices" contains multiple criteria. Split it into:

1. Login behavior and success/failure outcomes.
2. Authentication rules and data protection.
3. Session expiration and management.
4. Supported device/browser matrix.
5. Performance thresholds and measurement conditions.

Each smaller requirement must retain a link to the parent need so context is not lost.

### 5.5. Infeasible or Unobservable Requirements

"The system never has errors" is an absolute goal that cannot be proven by a finite set of tests. Ask which property needs to be guaranteed, operating conditions, acceptance level, and observation method.

For example, this can become: "Under load and environment condition X, the request failure rate does not exceed threshold Y over measurement window Z," or "When the payment service does not respond, the order is not marked as paid; its status is recorded as pending and can be reconciled." Thresholds must be confirmed by the owner.

## 6. Reading a Requirement Step by Step

A simple technique is to read every requirement through eight questions:

1. **Who?** Which actor or system performs it?
2. **When?** What are the trigger event and preconditions?
3. **With what data?** Type, domain, source, unit, permissions, and state?
4. **What does it do?** What is the specific behavior or processing rule?
5. **What outcome?** What output, state, message, or effect is observable?
6. **Within what limits?** Boundaries, timing, load, environment, permissions, exceptions?
7. **On what basis?** Specification, rule, contract, or decision-maker?
8. **With what evidence?** Review, measurement, logs, response, persisted state, or user observation?

If a question cannot be answered yet and it affects the expected result, record it as an **open question**. Questions can be categorized by impact level: blocker for test design, confirmation needed before release, or low-risk controllable assumption.

### 6.1. Example of Analyzing a Requirement

Original requirement:

> When a customer applies code SAVE10, the system reduces by 10% and displays the total amount.

Analysis:

| Question | Information Available | Missing Points |
|---|---|---|
| Who applies? | Customer | Must they be logged in? |
| When? | When applying the code | Code active? Cart state? |
| What data? | Code SAVE10, total amount | Which components make up the total amount? |
| Rule? | 10% off | Is there a cap? How is rounding done? |
| Outcome? | Display total amount | Are discount amount and fee displayed? Where is it saved? |
| Exceptions? | Not stated | Invalid/expired code, empty cart, duplicate requests? |
| Basis? | No specific source | Who approves the rule? |
| Evidence? | None | Independent calculation, API, or UI? |

Do not finalize test cases from the original sentence by filling in missing values yourself. First confirm the rules with the business owner.

## 7. Turning Requirements into Acceptance Criteria and Test Conditions

### 7.1. Rewriting as a Verifiable Requirement

After owner confirmation, suppose the rule is:

**REQ-PRICE-01:** Given a valid cart and an active SAVE10 code, the system calculates a discount equal to 10% of the item subtotal before shipping fees, up to a maximum of 100,000 VND. Fractional amounts of the discount are rounded down to the nearest whole VND. Shipping fees are added after the discount. When the code is invalid or expired, the discount equals 0.

This requirement specifies:

- Objects: cart and code SAVE10.
- Conditions: valid cart, active code or invalid/expired code.
- Rules: 10% on item subtotal, cap, rounding, fee addition order.
- Outcomes: discount amount and total amount.
- Exceptions: invalid/expired code gives 0 discount.

Clarification may still be needed on how to define a "valid cart," taxes, multiple codes, negative amounts, and expiration time zone. Do not assume rules outside the approved scope.

### 7.2. Acceptance Criteria in Given–When–Then

~~~gherkin
Feature: Apply code SAVE10

  Scenario: 10% discount on item subtotal, not on shipping fee
    Given a cart with an item subtotal of 800000 VND
    And a shipping fee of 30000 VND
    And code SAVE10 is active
    When the customer applies code SAVE10
    Then the discount amount is 80000 VND
    And the total payable is 750000 VND

  Scenario: Discount does not exceed maximum cap
    Given a cart with an item subtotal of 1500000 VND
    And a shipping fee of 30000 VND
    And code SAVE10 is active
    When the customer applies code SAVE10
    Then the discount amount is 100000 VND
    And the total payable is 1430000 VND

  Scenario: Expired code
    Given a cart with an item subtotal of 800000 VND
    And a shipping fee of 30000 VND
    And code SAVE10 is expired
    When the customer applies code SAVE10
    Then the discount amount is 0 VND
    And the total payable is 830000 VND
~~~

Given–When–Then helps describe **context – action – outcome** in business language. Not every project must use Gherkin; tables or prose can be used as long as preconditions, actions, and expected results remain clear.

### 7.3. From Acceptance Criteria to Test Conditions

From REQ-PRICE-01, the following conditions can be separated:

- **TC-A:** accurately calculate 10% of item subtotal when the code is valid.
- **TC-B:** do not apply discount to shipping fee.
- **TC-C:** do not exceed the cap.
- **TC-D:** round down when the result has a fractional part.
- **TC-E:** invalid/expired code gives no discount.
- **TC-F:** total amount is summed in the right order.

Each condition may require multiple test cases to verify normal flows, boundary values, states, and exceptions. Do not confuse **one acceptance criterion** with **a single test case**.

## 8. Building Expected Results and Test Oracles

A **test oracle** is the source or method used to determine the expected result. An oracle can be:

- Approved requirements or acceptance criteria.
- API/schema contracts and state rules.
- Independent calculations, reference tables, or validated standard data.
- Results from a subject-matter expert / authoritative decision-maker.
- Domain laws or invariants, e.g., total allocated does not exceed total source.
- Output from a trusted reference system, after verifying version and scope.

Do not use the output of the function under test itself as the expected result. Doing so can repeat the same defect in both the product and the test.

### 8.1. Independent Expected Calculation

For REQ-PRICE-01:

~~~text
discount = min(floor(item_amount * 10 / 100), 100000)
total    = item_amount - discount + shipping_fee
~~~

Examples:

| Item Subtotal | Shipping Fee | Expected Discount | Total Payable | Condition |
|---:|---:|---:|---:|---|
| 800,000 VND | 30,000 VND | 80,000 VND | **750,000 VND** | Normal flow |
| 1,500,000 VND | 30,000 VND | 100,000 VND | **1,430,000 VND** | Exceeds cap |
| 999,999 VND | 1 VND | 99,999 VND | **900,001 VND** | Round down |
| 800,000 VND | 30,000 VND | 0 VND | **830,000 VND** | Expired/invalid code |

The calculation must match the approved rule and currency unit. In a real system, handling of taxes, other fees, refunds, multiple promotions, and decimal representation must be clarified; do not apply this example directly to unagreed rules.

### 8.2. Complete Test Case

| Field | Example |
|---|---|
| Test ID | TC-PRICE-001 |
| Requirement | REQ-PRICE-01 |
| Objective | Verify shipping fee is excluded from the discount base |
| Preconditions | Valid cart, SAVE10 code is active, no other code applied |
| Data | Item subtotal 800,000 VND; shipping fee 30,000 VND |
| Steps | Apply SAVE10 and request a price quote |
| Expected | Discount = 80,000 VND; total = 750,000 VND |
| Evidence | Request/response, build, timestamp, cart state |
| Priority | High if directly affecting money |
| Actual result | Fill upon execution: observed values and PASS/FAIL/BLOCKED |

Test cases should be detailed enough for someone else to re-run under equivalent conditions. Do not write "correct result" instead of concrete numbers or states.

## 9. Designing Data and Conditions from Requirements

When reading requirements, look for **input classes**, **boundaries**, and **states** that can alter behavior.

### 9.1. Equivalence Partitioning

For code SAVE10, partitions can be made:

- Valid, active, and eligible code.
- Non-existent code.
- Expired code.
- Code not yet effective.
- Code whose usage limit is exhausted.
- Code not applicable to products in the cart.

Each partition needs at least one representative case when behavior is defined identically. If partitions have different rules, do not merge them just to reduce test count.

### 9.2. Boundary Values

With a maximum discount of 100,000 VND, the item subtotal threshold where 10% equals the cap is 1,000,000 VND. Test **below, at, and above** the threshold:

| Item Subtotal | 10% Before Cap | Discount After Cap |
|---:|---:|---:|
| 999,990 VND | 99,999 VND | 99,999 VND |
| 1,000,000 VND | 100,000 VND | 100,000 VND |
| 1,000,010 VND | 100,001 VND | 100,000 VND |

If you only test an item subtotal of 1,500,000 VND, both the right formula and a formula using the wrong calculation base might hit the cap and return the same result. Choose data capable of **distinguishing a correct implementation from an incorrect one**.

### 9.3. States and Condition Combinations

For "disallow expired codes," check before, at, and after expiration; for "one use per account," check state before/after usage and duplicate requests. If multiple conditions jointly determine the outcome, a **decision table** can list important combinations.

Example:

| Valid Code | Eligible Cart | Uses Remaining | Expected |
|---|---|---|---|
| Yes | Yes | Yes | Apply code |
| No | Yes | Yes | Reject code |
| Yes | No | Yes | Not applicable to cart |
| Yes | Yes | No | Reject due to usage limit reached |

The table should include other states if required by the specification; do not assume message priority order when multiple conditions fail simultaneously unless decided.

## 10. Non-Functional Requirements Must Also Be Verified

A functional requirement usually has a clear outcome like "create an order." Non-functional requirements typically need clarification of **measurement, measurement conditions, sample, thresholds, and interpretation**.

### 10.1. Performance

"Quote API is fast" needs clarification on:

- Which endpoint and operation type are measured.
- Concurrent load / throughput and sustained duration.
- Percentile (p50/p95/p99) or average.
- Data, environment, configuration, and dependent services.
- Pass threshold and allowable error rate.

An example phrasing: "Under 100 requests/second sustained for 5 minutes in the agreed performance environment, 95% of quote requests respond in ≤ 2 seconds and the error rate is below the approved threshold." If the error rate threshold is not yet agreed, it remains an open question.

### 10.2. Security and Authorization

"Customer data must be safe" is too broad. Identify assets, roles, trust boundaries, and behaviors to deny:

- Customer A cannot read/modify customer B's orders.
- Expired tokens cannot be used to fetch protected data.
- Logs do not record secrets per policy.
- Input data must not be concatenated directly into queries in a way that creates injection risk; use parameterized queries and appropriate validation.

Test cases need two accounts/roles, token states, and actual evidence. Input validation does not replace authorization or output encoding.

### 10.3. Usability and Accessibility

"Easy to use" must be tied to a user group, tasks, and an observation method. For example:

- Target users can complete the order-creation task without assistance.
- Input errors are explained at the corresponding field with guidance on how to fix them.
- Main flows can be operated with keyboard and assistive technologies according to chosen criteria.

Specific numbers for completion rate, duration, and error rate must be determined by the product owner/researcher according to methodology and sample; do not turn an arbitrary threshold into a standard.

## 11. Logging Questions and Managing Requirement Changes

Not all unclear points have the same severity. A question log can be used:

| ID | Question | Why It Affects Testing | Who Must Confirm | Status |
|---|---|---|---|---|
| Q-01 | Is the shipping fee discounted? | Expected result changes | Product Owner / BA | Open |
| Q-02 | Is a code valid at the exact expiration timestamp? | Time boundary test cases | Promo rule owner | Open |
| Q-03 | Is p95 or average the performance criterion? | Measurement method and conclusion differ | Product / Architecture | Open |
| Q-04 | Can users cancel an order after packing? | State and inventory/payment impact | BA / Operations | Resolved when decided |

**Open/Resolved** statuses here are examples. When a question is resolved, record the decision, confirmer, date, and related requirement version. Do not erase traces of old assumptions if they already affected design/tests.

### 11.1. When Requirements Change

Changing "shipping fee is not discounted" can affect:

1. Business rules and documentation.
2. Pricing formula, API contract, and UI display.
3. Test oracles and test cases with/without fees.
4. Test data, automated scripts, and previously run reports.
5. Integrations with order, payment, and refund services.

Perform **impact analysis**: trace the requirement to related components, tests, defects, and documentation; identify tests to modify, re-run, or add. Do not simply change one expected line in a test without verifying the new rule with the authoritative owner.

### 11.2. Bidirectional Traceability

A simple traceability matrix:

| Requirement ID | Test Condition / Test ID | Result | Defect / Change |
|---|---|---|---|
| REQ-PRICE-01 | TC-PRICE-001, TC-PRICE-002 | Not run | — |
| REQ-PRICE-02 (cap) | TC-PRICE-003, TC-PRICE-004 | Not run | — |
| REQ-SEC-01 (view order permission) | TC-SEC-001, TC-SEC-002 | Not run | — |
| REQ-PERF-01 (p95) | TC-PERF-001 | Not run | — |

**Forward traceability:** from a requirement, know which tests prove it. **Backward traceability:** from a test/defect, know which requirement or risk it serves. Traceability helps detect requirements without evidence, tests without basis, or changes that leave coverage gaps.

A requirement having linked tests does not necessarily mean it has been verified: you must know whether the tests actually ran, their results, and whether conditions were appropriate.

## 12. Quality Criteria for a Verifiable Requirement

A good requirement typically has these characteristics:

| Characteristic | Meaning | Review Question |
|---|---|---|
| **Unambiguous** | Only one appropriate interpretation within scope | Are there vague terms, missing units, or multiple interpretations? |
| **Complete** | Contains necessary conditions, outcomes, and key exceptions | Are any states, errors, data, or constraints missing? |
| **Consistent** | Does not conflict with other requirements | Do any rules conflict? Which source is authoritative? |
| **Feasible** | Achievable within practical technology, resources, and constraints | Is anything impossible or conflicting with other constraints? |
| **Verifiable / testable** | Evidence can be gathered to conclude pass/fail | What is the expected result or measurement method? |
| **Traceable** | Has source, ID, owner, and link to a need | Why does this requirement exist? Who decided it? |
| **Prioritized** | Importance and handling order are known | What is the consequence if not met? |
| **Atomic** | One requirement does not mix multiple independent behaviors | Can it be split into smaller requirements without losing meaning? |

Not every requirement needs a number. An access permission requirement can be verified via a role matrix and access scenarios; an experience requirement may need user research and observation criteria. **Verifiable** means there is a reliable way to evaluate it, not necessarily a single number.

### 12.1. Review Checklist Before Moving Requirements to Testing

- [ ] Has ID, source, owner, version, and priority.
- [ ] Actor, trigger, and preconditions are identified.
- [ ] Inputs, units, types, value domains, and business rules are clear.
- [ ] Behavior and observable outcomes are described specifically.
- [ ] Post-processing state and key exceptions are clarified.
- [ ] Has appropriate acceptance criteria or test oracle.
- [ ] Non-functional constraints have approved measurement conditions and thresholds.
- [ ] No conflicts with other requirements; assumptions and open questions are recorded.
- [ ] Traceable to needs/risks and related design/tests.

## 13. From Requirements to Test Plan and Coverage Decisions

Quality should not be measured by test case count alone. A plan needs to show **which requirements, risks, conditions, and evidence** have been covered.

### 13.1. Requirement Coverage

A reference metric:

~~~text
Requirement coverage =
  number of in-scope requirements with at least one valid test evidence
  / total number of in-scope requirements * 100%
~~~

You must define what "valid evidence" includes. Creating a test case or linking a test ID alone is not enough; tests might not have run, may be blocked, or may use a wrong oracle.

### 13.2. Condition and Risk Coverage

For REQ-PRICE-01, one happy-path test does not prove the branches: expired code, discount cap, rounding, shipping fee, duplicate requests. A matrix can be built:

| Risk / Condition | Has Test? | Has Execution Evidence? | Priority |
|---|---|---|---|
| Calculating 10% on wrong base | Yes | Not yet | High |
| Applying cap wrongly | Yes | Not yet | High |
| Rounding wrongly | Yes | Not yet | Medium/High depending on business |
| Expired code still applied | Add if missing | Not yet | High |
| Double discount on retry | Add if risk applies | Not yet | Per risk assessment |

The team should prioritize conditions with severe consequences, high likelihood, or low detectability in production. There is no single coverage percentage applicable to all systems; contractual/legal requirements and mandatory criteria must always be met.

### 13.3. Distinguishing Result Statuses

- **Pass:** actual result matches expected under recorded conditions.
- **Fail:** confirmed deviation from the applicable expected result.
- **Blocked:** cannot be executed/concluded due to environment, data, permissions, or dependencies.
- **Not run:** not yet executed.
- **Not applicable:** requirement/condition does not apply within defined scope, requiring justification and confirmation where appropriate.

Do not count blocked/not run as pass. A good report explicitly states which tests have not run and the associated consequences/risks.

## 14. Common Mistakes When Reading Requirements

| Mistake | Consequence | Improvement |
|---|---|---|
| Starting to write tests right after reading the first descriptive sentence | Misses assumptions and business questions | Analyze actor, trigger, data, outcomes, and exceptions first |
| Filling in expected results from personal opinion | Tests may seem logical yet violate policy | Confirm oracle with an authoritative source |
| Testing only the happy path | Misses boundaries, states, permissions, and dependency errors | Design equivalence partitions, boundaries, decision tables, and state transitions |
| Reading only functional requirements | Misses performance, security, usability, and recovery | Read non-functional requirements and constraints too |
| One test case for an entire large requirement | Unclear which branches were actually verified | Split into specific test conditions and test cases |
| Treating passing tests as product fit for users | May match spec yet miss the user need | Combine verification with product validation |
| Treating a testable requirement as an already-tested one | Confuses testability with execution evidence | Track test run status and results |
| Failing to update tests after spec changes | Outdated expecteds cause false failures or missed real defects | Bidirectional traceability and impact analysis |
| Using a single coverage number to conclude quality | Hides untested risks | Report requirements, conditions, risks, and evidence |

## 15. Practice Exercises

### Exercise 1 – Finding Ambiguous Terms

Read the requirement: **"The system sends notifications quickly when an order changes status."**

List at least five questions to clarify before writing test cases.

**Hint:** Which statuses? Sent via which channels? Who receives them? How long is "quickly" from what baseline? If the notification service is unavailable, how are retries handled? Can duplicates be sent? What if the user turns off notifications? How is sent/received/read status determined?

### Exercise 2 – Writing Acceptance Criteria

Original requirement: **"Users can change their password."**

Write criteria for successful password change, wrong current password, and new password violating policy. Specify preconditions, actions, and outcomes.

**Hint:** Given an account is logged in and the session is valid; When the user enters the correct current password and a new password complying with policy; Then the new password is saved and subsequent logins use the new password. For wrong current password or non-compliant new password, the system rejects the change, does not update credentials, and returns a message per contract. Specific password policy must be confirmed by the security/business owner.

### Exercise 3 – Boundary Value Analysis

A rule specifies a 10% discount code capped at 100,000 VND. Choose three item subtotal values to test below, at, and above the threshold; calculate expected total when the shipping fee is 30,000 VND.

**Reference answer:**

| Item Subtotal | Discount | Total |
|---:|---:|---:|
| 999,990 VND | 99,999 VND | 929,991 VND |
| 1,000,000 VND | 100,000 VND | 930,000 VND |
| 1,000,010 VND | 100,000 VND | 930,010 VND |

### Exercise 4 – Reading Non-Functional Requirements

Requirement: **"The API must have high availability."** Propose information to finalize to turn this into an evaluable criterion.

**Hint:** percentage target, measurement interval, endpoint scope, downtime definition, counted error types, maintenance windows, monitoring source, deployment regions, external dependencies, and reporting method. Numbers must be confirmed by the owner.

### Exercise 5 – Change Traceability

Initially, the shipping fee was calculated after discount. After development, the product owner changes the rule: the promo code applies to the shipping fee as well.

List the components that must be reviewed for impact.

**Hint:** business requirements/rules, acceptance criteria, test oracles, test data and expected results, pricing code, API/UI, payment/order integration, previously run reports, support documentation, and refunds. Confirm the new policy before editing expected results.

### Exercise 6 – Distinguishing Evidence

The team reports: "All test cases passed, so the feature meets user needs."

State why the conclusion is insufficient and suggest additional evidence.

**Hint:** tests may only verify against specifications; check whether specifications reflect user needs. Add task-based testing/research with target users, realistic context, completion criteria, and feedback analysis. Explicitly note sample scope and inference limits.

## 16. Checklist for Reading Requirements Before Testing

- [ ] I know which **need or risk** the requirement serves, who owns it, and which version is in effect.
- [ ] I have identified the actor, trigger, preconditions, and related states.
- [ ] I understand the inputs: types, units, domains, sources, permissions, and boundary data.
- [ ] I can describe behavior and observable outcomes with concrete expected results.
- [ ] I have looked for exception conditions, errors, retries, concurrency, timing, and key state transitions.
- [ ] Non-functional requirements have confirmed measurement methods, conditions, and thresholds.
- [ ] I know where the test oracle comes from and who has authority to confirm ambiguities.
- [ ] Acceptance criteria are clear enough to convert into test conditions and test cases.
- [ ] Each test case has data, preconditions, actions, expected results, environment, and evidence.
- [ ] Bidirectional traceability exists among requirements, risks, tests, defects, and changes.
- [ ] I distinguish a testable requirement from actual test results and user validation results.

## 17. Takeaways

Reading requirements from a testing perspective means **identifying observable or measurable conditions and behaviors**, while establishing a **reliable source for expected results**. A good requirement must be clear, complete, consistent, feasible, traceable, and evaluable; words like "fast," "secure," or "easy to use" must be turned into criteria tailored to purpose and context.

Move from **need → requirement → acceptance criteria → test condition → test case → evidence**, and maintain links when requirements change. Test cases do not replace clarifying policy; passing tests do not by themselves prove all risks are covered or that the product fits users.

A valuable test suite can answer: **which requirement is being proved, under what conditions, with what data and oracle, what the result is, what has not been tested, and what residual risks remain**. That is the foundation for purposeful, traceable testing that supports reliable quality decisions.
