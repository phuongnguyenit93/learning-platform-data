# Clarifying Requirements Before Guessing Expected Results

> **Chapter: Requirements and Criteria** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> Testers often observe behavior different from what they expected. Yet **a tester's expectation is not necessarily an agreed requirement**. Guessing rules, writing assertions based on speculation, and marking software pass or fail can trigger false alarms, let real bugs slip by, or push the product toward an unapproved policy. This lesson covers how to clarify requirements, identify authoritative sources, construct grounded expected results, and handle missing information transparently.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why expected results must not be guessed when requirements are vague or incomplete.
2. Distinguish **grounded expected results**, **temporary assumptions**, **personal expectations**, and **current system behavior**.
3. Identify authoritative sources, ask neutral clarifying questions, and record traceable decisions.
4. Translate business answers into verifiable requirements and acceptance criteria.
5. Know when testing can proceed, when tests must be marked **blocked / pending clarification**, and when to report risks.
6. Update test cases, data, oracles, and regression scope when requirements are clarified or changed.

## 2. Why Shouldn't Testers Guess the Right Result?

A test case needs at least **initial conditions, data, actions, expected results, and how to observe actual results**. When expected results come from guesswork, pass/fail comparisons lose credibility.

For example, the requirement states only:

> "Apply valid promotional codes to orders."

A tester enters two promo codes and observes the system applies only the higher-discount code. They might log this as a bug because both codes are valid. Yet the business team may have intentionally specified **at most one code per order**. Conversely, the system might apply both codes even when policy allows only one. Without clarifying the rule, the tester has no basis to call either behavior right.

Guessing can cause four kinds of harm:

- **False positives (false alarms):** reporting defects against the system even when it follows an agreed policy documented elsewhere.
- **False negatives (missed defects):** accepting wrong behavior assuming "that's how the system usually works."
- **Inconsistent tests:** different testers write conflicting expected results for the same scenario.
- **Unauthorized product changes:** an assertion or code-fix request accidentally turns personal opinion into business policy.

**Principle:** when unsure what is right, clarify the **basis for deciding** before concluding pass/fail. Testers are responsible for spotting gaps and supplying concrete scenarios; business/product authorities decide which rules apply.

## 3. Distinguishing Four Commonly Confused Things

| Concept | Meaning | Example |
| --- | --- | --- |
| **Grounded expected result** | Outcome derived from approved requirements/criteria, contracts, rules, or authoritative decisions | Orders ≥ 500,000 VND after discount get free shipping per REQ-SHIP-01 |
| **Assumption** | Explicitly stated temporary understanding to continue part of the work, not an official decision | Temporarily assume codes do not stack during exploratory tests; must confirm before finalizing results |
| **Personal expectation** | What a tester thinks seems reasonable from experience or preference | "Two valid codes obviously must stack" |
| **Actual behavior** | What software actually does in a run on a specific version and environment | API returns 20,000 VND discount when sending two codes |

Actual behavior never automatically becomes an expected result. Even if the legacy system always stacked codes, that **does not prove** the new policy must stack. Likewise, a UI displaying a "Cancel" button does not prove every role may cancel in every state.

### 3.1. Example Distinguishing Expected and Actual

Suppose:

- **Approved requirement:** "Creators can cancel bookings before the start time."
- **Preconditions:** booking is confirmed, requester is the creator, current time is before start time.
- **Action:** send cancellation request.
- **Expected result:** booking transitions to CANCELLED and no longer blocks that time interval.
- **Actual result:** API returns HTTP 200 yet booking stays CONFIRMED.

Here there is a solid basis to log a failure against the requirement. Yet if the requirement only said "can cancel" without defining who, when, and which states, the tester cannot assume non-creators must also be allowed to cancel. Clarify missing pieces before drawing conclusions.

## 4. Finding the Right Sources for Expected Results

Correctness must rest on **sources recognized by the project**. Depending on the organization, sources can include:

- Approved, versioned requirements.
- Acceptance criteria attached to user stories or requirements.
- Business rules/policies confirmed by authoritative owners.
- API contracts, schemas, interface specifications, and error conventions.
- Approved designs, state models, or architectural decisions.
- Legal, security, privacy regulations, and mandatory standards.
- Requirement clarification decisions logged in the issue/work tracker.

Not every signed document or most recent timestamp is automatically authoritative for every topic. Understand the **project's requirement governance**: who approves, which document is active, which decisions supersede older ones, and applicable scope.

| Found Source | When Can It Serve as Basis? | What to Verify? |
| --- | --- | --- |
| Requirements / acceptance criteria | Approved and currently active | ID, version, scope, and approver |
| API documentation | Current contract between components | API version, schema, error codes, compatibility rules |
| Decisions in tickets / minutes | Confirmed by authority and traceable | Decision-maker, effective date, affected requirements |
| User manuals | Describes released behavior or ops workflow | Synchronized with the software version under test? |
| Legacy system | Provides clues about historical behavior | Any policy requiring preserving or changing that behavior? |
| UI / API observations | Evidence of actual behavior | Right build, data, permissions, and environment? |
| Personal experience | Prompts questions and risks to check | Never promote directly into approved policy |

**If two authoritative sources conflict**, never pick your preferred source. Document the conflict, scope, and scenario producing divergent outcomes; escalate to requirement governance owners to decide.

## 5. Clarification Workflow Before Writing Expected Results

A practical eight-step workflow:

```mermaid
flowchart TD
    A["Read requirements and identify test scenarios"] --> B["Find authoritative source, version, related criteria"]
    B --> C{"Sufficient basis to determine expected result?"}
    C -->|"Yes"| D["Write preconditions, data, actions, and oracle"]
    C -->|"No"| E["Describe gap with distinguishing example"]
    E --> F["Ask authoritative decision-maker"]
    F --> G["Record decision, scope, and effective date"]
    G --> H["Update requirements and test cases"]
    H --> D
    D --> I["Execute, compare actual, record evidence"]
```

### Step 1 — State Exactly What Needs to Be Known

Avoid generic notes like "Requirement unclear." Specify what is missing:

- Input conditions or preconditions?
- Permitted roles/actors?
- Numeric boundaries, units, timestamps, or time zones?
- Precedence rules when multiple conditions hold simultaneously?
- Behavior on errors, timeouts, retries, or missing data?
- Final state and side effects?
- Measurable performance, usability, or quality targets?

Example: "Unclear **whether two valid promotional codes can stack**; currently cannot write expected discount for orders with two codes."

### Step 2 — Check What Was Already Decided

Search related requirements, acceptance criteria, business rules, API contracts, and change decisions within accessible project artifacts. Do not re-ask something already decided clearly. When found, verify **version, effective date, and applicability conditions**.

### Step 3 — Construct a Distinguishing Scenario

A good question shows why the answer changes tests or behavior. Example:

> An order has two codes A and B, each valid and giving 10,000 VND off. Must the system apply both for 20,000 VND off, apply only one code, or reject having two codes? If only one code, is it chosen by entry order, highest discount, or a policy priority?

Concrete scenarios show decision-makers the impact instead of asking context-free yes/no questions.

### Step 4 — Ask Neutral, Non-Leading Questions

Present plausible options and consequences. Do not write "I think they should stack, please confirm?" because that leads the witness and turns tester opinion into the default.

### Step 5 — Identify the Authoritative Person

Depending on content, the responder may be product owner, business process owner, data owner, architect, security, operations, or contract owner. Testers can advise on risks and feasibility, yet should not unilaterally decide pricing policy, access rights, or compliance rules.

### Step 6 — Record the Decision

Record the answer, decision-maker, date, scope, effective version, rationale, and affected requirements/tests. Verbal agreements must be captured in a project-recognized decision log.

### Step 7 — Translate Decisions into Verifiable Requirements

Rewrite with specific conditions, behavior, outcomes, and exceptions. If the answer introduces a rule, assign an ID or link to existing requirements; avoid updating only tests without updating the test basis.

### Step 8 — Update and Execute Tests

Update test cases, data, test oracles, traceability matrix, and regression suites. Run on the build containing the change; record results by build and environment. Keep unclarified parts separate instead of calling the whole feature passing.

## 6. Running Example: Promo Code Stacking Policy

Suppose an online store has a promo-code entry feature on the checkout page. Initial requirement:

> **REQ-PROMO-01:** The system allows customers to apply valid promotional codes to discount orders.

This leaves unanswered whether multiple codes can be entered, eligible items, percentage math, discount order, max caps, and validity check timing.

### 6.1. Tester Encounters Behavior Without Basis to Conclude

Test data:

| Data | Hypothetical Value |
| --- | ---: |
| Item subtotal before discount | 200,000 VND |
| Code A | Fixed 10,000 VND off |
| Code B | Fixed 20,000 VND off |
| Both codes | Marked valid in test data |

Actual behavior on build under test: after entering A then B, the UI keeps only B and total discount is 20,000 VND.

There are at least three interpretations:

1. **Stacking:** both A and B apply, total discount 30,000 VND.
2. **Single code only:** system applies one code, yet needs a selection rule.
3. **Reject multiple codes:** user must pick a single code; entering a second displays stacking is unsupported.

You cannot conclude actual 20,000 VND is right or wrong solely from REQ-PROMO-01. "Valid" may mean usable individually, not necessarily combinable together.

### 6.2. Writing the Clarification Request

A good clarification request could read:

> **Scenario:** Eligible order, pre-discount subtotal 200,000 VND. Code A gives 10,000 VND off and code B gives 20,000 VND off; both are active and apply to items in the order.  
> **Decision needed:** Can the order apply both codes? If not, when entering a second code should the system keep the first, replace it with the new one, or reject? If only one applies, what is the selection rule?  
> **Impact:** This outcome determines expected total, UI messages, API responses, regression tests, and promo guide copy.

Follow-up questions to clarify:

- Are percentage codes computed before or after fixed-amount codes?
- Is there a total discount cap or minimum payable price?
- Are shipping fees/taxes included in the calculation base?
- How is a code handled if it expires between entry and order confirmation?
- If a code applies only to some items in the cart, how is discount allocated?

Not every question needs asking at once if unrelated to current test scope. Prioritize answers that **change expected results or delivery risks**.

### 6.3. Recording the Authoritative Answer

Suppose the product owner decides (illustrative):

- Each order applies **only one promotional code**.
- When the user enters a valid second code, the system **replaces the active code with the new one** after validating the new code.
- If the new code is invalid, **keep the existing applied code** and show the rejection reason for the new code.
- Discounts apply to the **subtotal of eligible items before shipping and tax**, following VND rounding rules defined separately.

These are **hypothetical decisions in a learning example**. In real projects, record real decisions from authorized owners; never copy illustrative policies into default rules.

### 6.4. Converting into Acceptance Criteria

| ID | Condition | Expected Behavior |
| --- | --- | --- |
| AC-PROMO-01 | Eligible order, enter valid code A | Apply A and show discount per policy |
| AC-PROMO-02 | A active, enter valid B | Replace A with B; do not stack |
| AC-PROMO-03 | A active, enter invalid B | Keep A, notify B cannot be applied |
| AC-PROMO-04 | A expires before order confirmation | Do not finalize order with A's discount; display reason per contract |
| AC-PROMO-05 | Two apply-code requests sent concurrently | Final outcome follows defined concurrency rules; never store invalid total discount |

AC-PROMO-05 still needs clarification on **rules when two operations race** (e.g., last-write wins by server timestamp or optimistic version check). Avoid writing detailed race expected results without an approved decision or design.

## 7. Structure of a Useful Clarification Question

Questions should be concise yet complete enough for recipients to decide. Structure:

1. **Source:** requirement/document/criterion referenced.
2. **Unclear point:** exact ambiguous wording or missing condition.
3. **Scenario:** data, roles, states, and timestamps.
4. **Options:** two or more plausible interpretations, if applicable.
5. **Impact:** which expected results, tests, code, data, or risks are affected.
6. **Decision-maker and deadline:** who approves, needed before which milestone.

### 7.1. Clarification Log Template

| Field | Content to Record |
| --- | --- |
| Clarification ID | Unique code, e.g., CLARIFY-PROMO-04 |
| Requirement ID / version | Related requirement and version |
| Issue type | Ambiguous / missing condition / conflict / missing oracle / unconfirmed need |
| Gap description | What cannot yet be determined? |
| Distinguishing scenario | Specific inputs, states, roles, timestamps |
| Interpretations | Options A/B/C and their distinct outcomes |
| Impact | Blocked tests, affected components, risks |
| Decision-maker | Role/owner of the business rule |
| Decision | Exact approved wording |
| Effective scope | Date, version, applicability |
| Artifacts to update | Requirements, acceptance criteria, API, UI copy, test cases, docs |
| Status | Open / Answered / Rejected / Superseded / Verified |

Not every minor question needs a long record. Yet decisions altering business outcomes, security, payments, or data must leave **enough trail for others to understand why tests expect that result**.

### 7.2. Asking Without Leading

| Poor Question | Why Poor? | Clearer, Neutral Question |
| --- | --- | --- |
| "Promo codes probably stack, right?" | Imposes tester opinion | "When an order has two valid codes, does policy allow stacking, replacing, or rejecting the second code?" |
| "System feels slow, needs to be under 1s, right?" | Suggests unapproved threshold | "What is the response-time target, measured at API or UI, under what load and data?" |
| "Unauthorized users surely get 403?" | Assumes error code that may differ from contract | "What status code and payload does the contract require for insufficient permissions?" |
| "Orders of exactly 500,000 get free shipping, yes?" | Closed question may hide calculation base | "Does the threshold apply before or after discount/tax, and is exactly 500,000 inclusive?" |
| "Can we skip this scenario?" | Omits impact/risk | "When does this scenario happen, what is the impact if unhandled, and who accepts the risk?" |

## 8. Turning Answers into Test Oracles

A **test oracle** is the basis deciding which outcomes are acceptable. An oracle can be concrete values, rules, invariants, interface contracts, or expert evaluations. To be usable, it must tie to requirements and test conditions.

A complete test case typically includes:

| Component | Question |
| --- | --- |
| **Test ID / Requirement ID** | Which requirement does this test prove? |
| **Objective** | Which risk or behavior is checked? |
| **Preconditions** | Account, state, config, and initial data? |
| **Data** | Concrete values, units, format, validity state? |
| **Execution steps** | Actions in what sequence? |
| **Expected result / oracle** | Per approved requirements, what must the system do? |
| **Actual result** | What did the actual run observe? |
| **Evidence** | Logs, responses, records, screenshots, traces, timestamp, build? |

### 8.1. Given–When–Then Example

After the promo code policy in section 6 is approved:

```gherkin
Feature: Apply only one promotional code per order

  Scenario: New valid code replaces active code
    Given an order with eligible item subtotal of 200000 VND
    And valid code A is active with 10000 VND discount
    And valid code B offers 20000 VND discount
    When customer enters code B and confirms applying
    Then the active code is B
    And the order discount is 20000 VND
    And code A's discount is no longer applied

  Scenario: Invalid new code does not remove active code
    Given valid code A is currently applied
    And code B is expired
    When customer enters code B
    Then system rejects B and shows appropriate reason
    And code A remains applied with its prior discount
```

Expiration timestamps, currency units, and rounding rules must be defined in test fixtures. Without a rounding decision, never invent an expected total for fractional amounts.

### 8.2. Assertions Must Verify Proper Postconditions

Suppose the API returns HTTP 200 after replacing the code:

```python
# Too weak assertion: proves only that the request received a response
assert response.status_code == 200

# Business assertion: must verify per API contract and order data
assert response.json()["applied_promo_code"] == "B"
assert response.json()["discount_vnd"] == 20_000
assert order_record.applied_promo_code == "B"
assert order_record.discount_vnd == 20_000
```

This snippet is conceptual; field names and data access must match the real contract. A success response does not automatically prove data persisted accurately. Conversely, if the API is asynchronous, clarify when to inspect data rather than asserting prematurely.

## 9. When Are Tests Blocked and When Can Testing Continue?

Not every unanswered question halts all testing. Examine **which scope is impacted** and whether an independent, grounded expected result exists for the rest.

| Situation | Appropriate Test Status | Handling |
| --- | --- | --- |
| Rules and oracles approved, data/env ready | **Ready / Executed / Pass / Fail** | Execute and record evidence |
| Stacking policy unclear, test checks total discount with two codes | **Blocked / Pending clarification** | Ask policy owner; do not conclude pass/fail |
| Stacking unclear, yet unrelated login test has clear oracle | **Independent scope can proceed** | Run login tests; keep promo-stacking tests blocked |
| Performance requirement lacks threshold, yet functional tests are independent | **Separate scope** | Run functional checks; do not conclude performance pass/fail |
| Requirement sources conflict on data access rights | **Blocked and escalated** | Request decision from policy owner; do not choose broader access |
| Decision made, yet tests not updated | **Awaiting test-basis update** | Update expected results, review, then re-run |
| Decision-maker accepts temporary assumption for a test round | **Provisional / Assumption-based** per project rules | Label scope, expiry, and approver; do not treat as permanent requirement |

**Blocked does not mean the tester failed.** It is an honest status indicating the check lacks conditions to draw a conclusion. Never mark pass to meet schedule, nor file defects merely because actual differs from an unapproved expectation.

### 9.1. When Can Temporary Assumptions Be Used?

Assumptions can help with:

- Preparing data or prototypes for discussion.
- Exploratory testing to discover more risks.
- Verifying an independent slice of a feature.
- Estimating or evaluating options before design freeze.

Only use assumptions as basis for test conclusions when the project permits and an **authorized owner explicitly approved**. Record:

1. Exact assumption content.
2. Who approved and why.
3. Scope, version, and expiry window.
4. Risk if the assumption is wrong.
5. How tests and data will change once an official decision arrives.

Example: "To test the UI in the prototype, temporarily assume entering a second code replaces the first. This is not release policy; product owner approval is required before finalizing acceptance criteria." Writing this way keeps assumptions from being forgotten and hardening into implicit requirements.

## 10. Prioritizing Questions by Risk

Treating every question as a critical blocker wastes time on minor details while major risks wait. Conversely, ignoring a question about money or access control risks severe consequences.

Do an initial triage by:

- **Impact:** if misunderstood, does it risk losing money, leaking data, losing data, outages, wrong business outcomes, or just layout differences?
- **Likelihood:** is the scenario common, easy to trigger, or on the main flow?
- **Detectability / recoverability:** if an error happens, can the system or operations spot and fix it?
- **Blast radius:** how many users, roles, services, versions, or transactions are affected?

Example prioritization:

| Unclear Question | Potential Impact | Illustrative Clarification Priority |
| --- | --- | --- |
| Can unauthenticated users view order data? | Personal data leak | Very High |
| Do two promo codes stack? | Wrong amounts, billing disputes | High |
| Does an order at exact 500,000 threshold get free shipping? | Wrong fees for boundary orders | High |
| Button label "Save" or "Confirm"? | Action confusion or usability loss, context-dependent | Medium, needs validation |
| Spacing between two icons 12 or 16 px? | Display/accessibility impact per design | Per impact and UI standards |

These are qualitative examples, not a standard scoring scale. If a UI detail violates accessibility or blocks users from completing tasks, priority can be higher.

## 11. Roles and Responsibilities in Clarifying Requirements

Testers frequently discover cases requirements leave unanswered. However, **the person spotting a question is not necessarily the person authorized to decide**.

| Role | Typical Responsibilities |
| --- | --- |
| **Tester / QA** | Create distinguishing scenarios, state impact on tests/oracles, log questions, update tests after decisions, and report risks |
| **Product owner** | Prioritize needs, scope, acceptance criteria, and decide product behavior |
| **Business process owner** | Confirm policies, exceptions, data, and business handling |
| **Developer / architect** | Analyze feasibility, technical impact, component boundaries, and propose solutions |
| **Security / privacy / compliance** | Confirm permission, data-protection, and compliance constraints when relevant |
| **UX / user researcher** | Supply evidence on context, comprehension, and task completion |

An effective discussion often involves multiple roles. For example, "allow staff to look up orders by phone number" needs business confirming purpose, security confirming access constraints, and engineering assessing implementation. Testers record decisions and convert them into tests; never conclude "convenient for support" suffices to permit data access.

## 12. When Requirements Are Clarified or Changed, What Must Be Updated?

One answer in a meeting can change multiple artifacts. Editing only expected results in one test leaves other documents describing old rules.

Update checks should review:

1. **Requirements:** revise content, ID/version, scope, and effective date.
2. **Acceptance criteria:** add or change criteria, including boundaries and exceptions.
3. **Test cases / oracles:** update data, steps, expected results, assertions, and requirement links.
4. **Test data / environment:** prepare data and config reflecting the new rule.
5. **Code / design / API:** assess implementation, schema, responses, and integrations.
6. **Regression scope:** find tests and features affected by the new rule.
7. **User docs / operations:** update guides, messages, and support procedures.
8. **Release evidence:** tie test results to the build with the change and log residual risks.

### 12.1. Example Policy Change

Initially the product owner approved "one code per order." One version later, policy changes to "one product-discount code and one free-shipping code may apply together."

This is more than flipping an assertion:

- Define **code categories** and combination conditions.
- Clarify calculation order, base amounts, and discount caps.
- Update requirements, criteria, API/UI, and messages.
- Add tests for two valid categories, two codes in the same category, incompatible codes, and expired codes.
- Check persisted order data, refunds/cancellations, and related integration flows.
- Run regression on the right build and retain evidence.

If old tests keep expecting "never stack" after policy changed, those tests become stale. If a tester alters tests before the decision is approved, the tests may legitimize an unauthorized policy.

### 12.2. Bidirectional Impact Analysis

- **From changed requirement:** which tests, APIs, screens, data, and docs are affected?
- **From affected test:** which rule is it proving; do other tests co-protect the risk?
- **From defect:** is the cause faulty code, faulty/missing requirement, bad data, or wrong oracle?

Good traceability keeps changes controlled and limits regressions from partial edits.

## 13. Reporting Requirement Issues So Others Can Act

Instead of writing "Unclear, ask BA," provide enough detail for recipients to act:

**Report example:**

> **CLARIFY-PROMO-04 — Rule undefined when an order has two valid codes**  
> **Requirement:** REQ-PROMO-01, version under test.  
> **Scenario:** Eligible order 200,000 VND; code A gives 10,000 VND off and code B gives 20,000 VND off; both individually valid.  
> **Gap:** Requirement does not state whether codes stack, and if not, which rule picks the code.  
> **Interpretations:** (A) stack; (B) single code, replace with newest; (C) reject second code.  
> **Impact:** Cannot determine expected discount, order total, API assertions, or UI copy for two-code cases.  
> **Decision needed:** Product/business owner confirm policy; involve promo rule owner if legal/campaign limits apply.  
> **Test status:** Single-code tests can still run; two-code tests remain blocked/pending clarification.  
> **Current evidence:** Actual behavior on test build logged for reference only, not used as expected result.

Such reports show decision-makers the exact **question, impact, options, and blocked scope**. They also help progress tracking separate executed, unexecuted, and inconclusive tests.

## 14. Practice Exercises and Reference Answers

### Exercise 1 — Do Not Infer from UI

An order management page displays a "Cancel" button. The requirement states only: "Staff can cancel orders."

**Question:** Can we conclude all staff can cancel all orders? What needs clarifying?

**Suggested answer:** No. Must clarify which roles, which order scope, which statuses, cancellation deadline, impacts on refunds/stock/notifications, repeated request handling, and API permissions. A visible button is not evidence that the server permits every role.

### Exercise 2 — Writing a Clarifying Question

Requirement: "Large orders get free shipping."

**Task:** List at least four details to confirm and write one question with a distinguishing scenario.

**Suggested answer:** Confirm amount threshold, currency unit, boundary equality inclusive or not, subtotal before/after discount, shipping types, regions, taxes/fees, and calculation timing. Question: "A domestic order has pre-discount item subtotal 520,000 VND, promo discount 20,001 VND bringing it to 499,999 VND—does it get free shipping? Which total does the threshold apply to, and is the exact threshold included?"

### Exercise 3 — Grounded Expected Results

An approved requirement specifies "expired promo codes cannot be applied." A tester enters an expired code; the UI still shows the discount, yet the API rejects it at order confirmation.

**Question:** Can this be called pass because the API protected the transaction?

**Suggested answer:** Cannot conclude the full flow passes. If criteria require expired codes not to apply and the UI to reflect status, UI displaying a discount can be a failure even if the API blocks finalizing the order. Check criteria for UI, draft calculations, and confirmation behavior. Never verify only the final layer.

### Exercise 4 — When Are Tests Blocked?

The requirement omits whether two promo codes stack. The test suite has cases:

- Apply one valid code.
- Apply one expired code.
- Apply two valid codes.

**Question:** Which tests can run, and which need clarification?

**Suggested answer:** Both single-code tests can run if policies for valid and expired codes are clear. The two-code test must be blocked/pending clarification because its expected result has no basis. Do not halt the whole suite if independent tests have clear oracles.

### Exercise 5 — Distinguishing Actual and Expected

In the current build, entering a second code automatically replaces the first. The tester believes they must stack because both are valid.

**Question:** Which info is actual, and which is expectation? What to do before logging a defect?

**Suggested answer:** Actual is the system replacing the first code with the second on the tested build/environment. Stacking is a personal expectation until confirmed by a requirement or decision. Locate policy sources, ask the owner, and record the decision. Only then compare actual against expected and log a defect if they diverge.

### Exercise 6 — Handling Two Conflicting Sources

The requirements doc says "creators can cancel bookings before start time." Current operations manual says "support staff can cancel bookings on behalf of creators."

**Question:** Do the two sources definitely conflict? What needs clarifying?

**Suggested answer:** Not necessarily. The manual may describe separate delegation rights. Confirm support roles, delegation conditions, booking scope, statuses, deadlines, and logs/audits. If both rules apply to the same case with opposing outcomes, escalate to policy owners to decide and update the authoritative source.

### Exercise 7 — Rewriting Acceptance Criteria

Requirement: "The system sends notifications quickly when schedules change."

**Task:** List questions and one verifiable criterion after a decision is made.

**Suggested answer:** Clarify recipients, change types, channels, from which event "quickly" is measured, deadline, success rate, retries, and deduplication. Illustrative criterion after approval: "When a CONFIRMED booking changes time, the system creates one notification for registered attendees within 60 seconds after the update commits; the notification carries a unique event ID to prevent duplicates on retry." The 60-second threshold and deduplication mechanism must be agreed by the project, not imposed unilaterally.

## 15. Checklist Before Concluding Pass/Fail

- [ ] Identified the exact **requirement, version, and authoritative source**?
- [ ] Understood **actors, permissions, preconditions, data, timing, and scope**?
- [ ] Expected results come from **approved requirements/criteria/decisions**, not personal preference?
- [ ] Distinguished **actual behavior** from **expected result**?
- [ ] Provided concrete scenarios explaining ambiguities or missing conditions?
- [ ] Where multiple interpretations existed, documented impact and asked authoritative owners?
- [ ] Where sources conflicted, identified shared scope and decision-maker?
- [ ] Test oracles verify both required **outputs and postconditions**?
- [ ] Independent runnable tests are separated from blocked tests?
- [ ] Temporary assumptions have approver, scope, expiry, and explicit risks?
- [ ] Clarification decisions updated requirements, acceptance criteria, and tests?
- [ ] Test results tie to **build, environment, data, and evidence**?

---

## Takeaways

Testers must never turn **personal expectations** or **current behavior** into the right rule without solid basis. When requirements are not clear enough, pinpoint gaps, create distinguishing scenarios, locate authoritative sources, ask neutral questions, and record authoritative decisions. Then translate answers into **verifiable requirements and acceptance criteria**, updating oracles and test cases. Undecided parts must be shown transparently as **blocked/pending clarification** or approved temporary assumptions. This practice keeps pass/fail reporting trustworthy, reduces misinterpretation defects, and protects product delivery quality.
