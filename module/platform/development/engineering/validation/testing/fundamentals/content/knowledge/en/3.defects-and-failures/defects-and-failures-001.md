# Distinguishing Human Error, Defect, and Failure

In an ordering system, a customer pays 747,000 VND whereas according to the agreed rules, the amount payable should be 750,000 VND. One person may call this phenomenon a “bug”, another may call it a “billing error”, while the development team needs to know precisely **what went wrong, where it went wrong, and why the discrepancy appeared**. Distinguishing **error**, **defect**, and **failure** helps the team identify root causes, design effective tests, report incidents clearly, and prevent errors from recurring.

This lesson belongs to the **Defects and Failures** chapter of the software testing fundamentals module. The focus is on the chain of error formation and manifestation. Through a running example, learners connect this chain to static/dynamic testing, test case design, data and environment, defect reporting, and risk-based test prioritization.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **error**, **defect**, and **failure**, and accurately identify the subject of each term.
2. Explain why an error can create a defect, yet a defect does not necessarily cause a failure on every execution.
3. Point out trigger conditions, propagation paths, and situations that mask erroneous behavior.
4. Analyze a business example from human error to product defect and incorrect actual result.
5. Choose how to find defects using review/static testing and how to detect failures using dynamic testing.
6. Document a failure as a reproducible defect report that supports root-cause analysis, fixing, and regression testing.

## 2. Three Concepts to Distinguish

### 2.1. Error – human mistake

An **error** is a human action, decision, or omission that leads to an incorrect result. In software development, an error can occur when someone analyzes requirements, designs a solution, writes code, configures a system, writes documentation, prepares test cases, or operates the system.

Examples:

- A Business Analyst misunderstands that the discount is calculated on shipping fees as well.
- A developer misreads **greater than or equal to** as **greater than**, breaking a boundary condition.
- A configuration engineer enters the wrong time zone or environment variable.
- A tester specifies the wrong expected result, causing a valid test case to fail or an incorrect result to be accepted.

Identifying trait: **the actor is a human and their action or judgment**. An error may stem from missing information, misunderstanding, misoperation, ambiguous requirements, time pressure, or a skipped verification step. Finding the cause aims to improve the working system; it should not stop at concluding “due to human carelessness”.

> In programming contexts, the word **error** also appears in message names such as **SyntaxError**, **HTTP 500 Internal Server Error**, or “error log”. These names do not necessarily carry the meaning of **human error** as the term error does in testing fundamentals. Always consider the context of use.

### 2.2. Defect – flaw in a work product

A **defect** is an imperfection or deficiency in a **work product** that can cause the product to fail to meet requirements or operate incorrectly under suitable conditions. In technical communication, a defect is often called a **bug** or **fault**; exact usage may vary by organization and documentation.

Defects do not reside only in source code:

- **Requirements:** a specification omits the rule for handling expired discount codes or contains two conflicting rules.
- **Design:** missing a mechanism to prevent duplicate transaction recording when a payment notification is resent.
- **Source code:** applying the discount calculation to the wrong calculation base.
- **Configuration:** using a service address or timeout value that is incorrect for the deployment environment.
- **Test artifact:** a test case contains an incorrect expected result; an automated script checks the wrong data field.

Identifying trait: **a defect exists in a specific output or artifact** (documentation, code, configuration, data, scripts, etc.). It can be detected via review/static testing before running the software, or inferred from a failure during dynamic testing.

Not every desired improvement is a defect: wanting to add a new feature that was never requested may be a change request. One must verify against the agreed requirements, contracts, quality criteria, and usage needs before concluding.

### 2.3. Failure – incorrect behavior during operation

A **failure** is an event in which a component or system **does not perform the required function, behavior, or quality level under specified operating conditions**. The sign is usually an actual result differing from the expected result, loss of functionality, failure to maintain a constraint, or failure to meet a quality threshold.

Examples:

- The system calculates a lower payable amount than the correct amount per business rules.
- An order is recorded twice after the customer clicks pay once and the network resends the request.
- The application returns an error instead of processing a valid input.
- An unauthorized user can still read protected data.
- A valid request takes 12 seconds, exceeding the 2-second response threshold under defined load conditions.

Identifying trait: **a failure is an erroneous manifestation when the system operates or is executed**; that manifestation can be observed through the UI, API, data state, logs, performance measurements, or security results. A failure **is not synonymous with a crash**: a program that keeps running and returns HTTP 200 with the wrong amount is also a failure.

A system may experience a failure due to a defect in software, configuration, integration, interaction among multiple components, or operational factors. You must not assume that merely observing a failure means you already know the defect lies in application source code.

### 2.4. Quick Comparison

| Criterion | Error | Defect | Failure |
|---|---|---|---|
| Nature | Mistake in human action, judgment, or omission | Deficiency/non-conformity in a work product | Event where the system operates incorrectly relative to defined requirements/expectations |
| “Where?” | In the process of humans performing work | In documentation, design, code, configuration, test artifacts, etc. | In behavior, outputs, or observable attributes at runtime |
| “When?” | Can occur at any stage | Can exist from when the artifact is created and before execution | Appears when encountering trigger conditions during operation/dynamic testing |
| Payment example | Developer misunderstands the discount calculation base | Formula in code includes shipping fee in the discount | Paying 747,000 VND instead of 750,000 VND |
| Typical detection method | Discussion, decision review, root cause analysis | Review, static analysis, inspecting docs/code, or tracing from a failure | Execution, observation, measurement, monitoring actual behavior |
| Handling approach | Clarify misunderstanding and systemic causes | Fix defective artifact, review impact | Contain impact, reproduce, collect evidence, and find cause |

Remember with three questions: **Who did or misunderstood something wrong?** → Error. **What is wrong in a work product?** → Defect. **What wrong behavior appeared at runtime?** → Failure.

## 3. Causal Relationship: From Error to Failure

A common chain:

~~~text
Performer misunderstands or operates wrongly
                  |
                  v
                ERROR
                  |
       Creates/misses a flaw
                  v
                DEFECT
                  |
     Meets trigger conditions
                  v
     Incorrect state or result
                  |
  Propagates to observation point
                  v
               FAILURE
~~~

This diagram illustrates a **possible path**, not a law stating “one error always creates one defect and one defect always creates one failure”.

### 3.1. An error does not always create a defect

For example, a developer initially misunderstands a rule, but a teammate points it out during discussion and corrects their understanding before writing code or documentation. There was an **error in thought/action**, yet it did not necessarily leave a **defect in the final artifact**.

An incorrect change caught and fixed during review before merging still created a defect in the draft; that does not mean the defect escaped into the released build.

### 3.2. A defect can exist without yet causing a failure

A defect can remain **latent** because:

- No data or condition has caused execution to reach the faulty code branch.
- The feature has not yet been used by users.
- The faulty branch runs, but another control mechanism prevents the consequence from reaching an observable output.
- Two discrepancies happen to cancel each other out in the dataset under test.
- The error magnitude has not crossed the observed or measured quality threshold.

For example, the discount formula uses the wrong calculation base, but with **shipping fee equal to 0**, the result is still right. The defect **still exists**; this run simply did not reveal a failure.

### 3.3. Trigger conditions, erroneous state, and failure manifestation

In detailed analysis, one can distinguish:

1. **Trigger condition (trigger):** the input, state, timing, environment, or interaction sequence that causes the defect to activate.
2. **Erroneous internal state (erroneous state):** an intermediate value/state that already differs from what is right, e.g., variable **discount** holds 83,000 VND instead of 80,000 VND.
3. **Failure:** the discrepancy propagates to behavior or a service level that must be met, e.g., the API returns a total of 747,000 VND instead of 750,000 VND.

If the miscalculated variable is recalculated correctly before returning the result, the internal discrepancy might not become a failure at the observation boundary. A test can check intermediate state; API-level or UI-level tests often need additional conditions that make the failure surface at the tested boundary.

### 3.4. One-to-many and many-to-one

- **One error → many defects:** misunderstanding how to handle time zones can corrupt the specification, source code, and test suite.
- **Many errors → one defect:** an unclarified ambiguous requirement and an oversight during code review can jointly allow an incorrect calculation to exist.
- **One defect → many failures:** a null-handling defect can cause the checkout page to error, orders not to be created, and inappropriate error messages to be returned.
- **Many defects → one failure:** an unclear fee requirement and an incorrect data mapping can together produce an inaccurate total amount.

Therefore, a single observed failure is **not enough to conclude the root cause**. Evidence from reproduction, code/design analysis, configuration, data, and change history is needed.

## 4. Running Example: Discrepancy When Applying a Discount Code

Suppose an e-commerce platform has a valid promo code **SAVE10** with these requirements:

1. Discount **10% of the item subtotal**, not calculated on the shipping fee.
2. Maximum discount **100,000 VND**.
3. Monetary values use **whole VND units**; any fractional part of the discount is **rounded down (floor)**.
4. With a valid code, the amount payable equals **item subtotal − discount + shipping fee**.
5. Exclude other taxes/fees in this example to keep the calculation focused.

Expected formula:

~~~text
giam_gia = min(floor(tien_hang * 10 / 100), 100000)
phai_tra = tien_hang - giam_gia + phi_van_chuyen
~~~

### 4.1. Step 1: A human makes an error

A developer skims the specification and misunderstands “10% off the order value” as discounting on **item subtotal plus shipping fee**. This person decides on the wrong discount base. That is an **error**.

A deeper cause could be that business examples only used zero shipping fee, the phrase “order value” was ambiguous, or the team did not review cases with shipping fees. One cannot pick a single cause without investigating.

### 4.2. Step 2: Source code contains a defect

Python snippet illustrating the faulty calculation:

~~~python
def tinh_tien_bi_loi(tien_hang: int, phi_van_chuyen: int) -> int:
    # WRONG: adds shipping fee into the discount calculation base.
    giam_gia = min((tien_hang + phi_van_chuyen) * 10 // 100, 100_000)
    return tien_hang - giam_gia + phi_van_chuyen
~~~

When the approved rule requires discounting **only on the item subtotal**, the expression **(tien_hang + phi_van_chuyen)** in the discount formula is a **defect**. Even without running the program, a reviewer who understands the business rules can detect that defect by reading and comparing the code against requirements.

### 4.3. Step 3: Running with data that triggers a failure

With an item subtotal of 800,000 VND and a shipping fee of 30,000 VND:

| Step | Per requirement | Per defective code |
|---|---:|---:|
| Discount calculation base | 800,000 VND | 830,000 VND |
| 10% discount | 80,000 VND | 83,000 VND |
| Shipping fee added after discount | 30,000 VND | 30,000 VND |
| **Amount payable** | **750,000 VND** | **747,000 VND** |

A **failure** occurs when the actual application returns or records 747,000 VND for this transaction. The discrepancy is **−3,000 VND** compared to the requirement (discounting more than permitted). Seeing only a screenshot of the wrong amount means the team has identified only the **symptom**; code and data must be inspected to pinpoint the specific defect.

### 4.4. Why do some test cases still pass?

The same defect can produce the right result on certain inputs:

| Test case | Item subtotal | Shipping fee | Right result | Faulty code result | Comment |
|---|---:|---:|---:|---:|---|
| T01 | 800,000 VND | 0 VND | 720,000 VND | 720,000 VND | Passes despite defect in code: shipping fee is 0 |
| T02 | 800,000 VND | 30,000 VND | 750,000 VND | 747,000 VND | **Fail**: wrong calculation base triggered |
| T03 | 1,500,000 VND | 30,000 VND | 1,430,000 VND | 1,430,000 VND | Passes despite defect in code: both hit the 100,000 VND cap |
| T04 | 999,999 VND | 1 VND | 900,001 VND | 900,000 VND | **Fail**: near-boundary and rounding case |

Calculating T04: **floor(999,999 × 10%) = 99,999 VND**, so the right total is **999,999 − 99,999 + 1 = 900,001 VND**. The faulty code calculates 10% on 1,000,000 VND, discounts 100,000 VND, and returns 900,000 VND.

**Lesson:** running many times with data that does not trigger the defect can make all tests pass. You need to understand the **failure mechanism** and select data that distinguishes the correct calculation from the incorrect one, not merely increase test count.

### 4.5. Fixing the defect and adding regression tests

An illustrative fix for the calculation:

~~~python
def tinh_tien_dung(tien_hang: int, phi_van_chuyen: int) -> int:
    # Convention: non-negative inputs, code SAVE10 has been verified as valid.
    giam_gia = min(tien_hang * 10 // 100, 100_000)
    return tien_hang - giam_gia + phi_van_chuyen


def test_phi_van_chuyen_khong_bi_giam_gia():
    assert tinh_tien_dung(800_000, 30_000) == 750_000


def test_tai_ranh_gioi_va_lam_tron():
    assert tinh_tien_dung(999_999, 1) == 900_001


def test_gioi_han_giam_toi_da():
    assert tinh_tien_dung(1_500_000, 30_000) == 1_430_000


def test_phi_van_chuyen_bang_khong():
    assert tinh_tien_dung(800_000, 0) == 720_000
~~~

These checks are **unit test examples of the formula** and do not replace testing the entire payment flow, code validity verification, data from the shipping service, rounding in other components, or persisting the amount to the database. Ensure **expected results are derived independently from requirements**, rather than copied from the output of the function under test.

After fixing, rerun the previously failing case (**confirmation testing/re-testing**) and cases that might be affected (**regression testing**). These two activities are related but not identical: confirmation testing verifies that the defect has been fixed, while regression testing checks whether the change broke previously working behavior.

## 5. Additional Examples: Same Concepts, Multiple Origins

### 5.1. Ambiguous specification about expiration time

Suppose a requirements document states “code expires on Dec 31” without specifying the time zone or whether the boundary includes 23:59:59.

- **Possible error:** the requirement author omits the time convention; the implementer assumes a time zone on their own.
- **Possible defect:** the specification lacks the condition determining code validity; configuration or implementation code uses the wrong time zone after the requirement is clarified.
- **Possible failure:** a customer with a code that is valid per business rules is rejected at a specific time.

Judging whether it is a failure **depends on the confirmed expected rule**. If the rule has not been finalized, record a **requirement clarification issue** rather than arbitrarily declaring the observed behavior a bug.

### 5.2. Duplicate payment processing

A service receives “paid” notifications over the network. Because notifications can be resent, processing must ensure the same transaction is recorded only once.

- **Error:** the design team assumes each notification is delivered only once.
- **Defect:** missing idempotency control by transaction identifier or missing concurrent update protection in design/implementation.
- **Trigger:** two notifications with the same identifier arrive nearly simultaneously, or a retry occurs when a response is lost.
- **Failure:** the order is recorded as paid twice or reward points are credited twice.

Sequential test cases may not expose a race condition; add **repeat, retry, and concurrency** test cases. The primary output to verify is **persistent state** (such as transaction record count, total points), not just the HTTP status of the two requests.

### 5.3. Error inside a test case

A tester writes an expected result of 747,000 VND instead of 750,000 VND in the discount scenario test suite.

- The mistake in calculating or copying the answer is a **tester error**.
- The wrong expected result in the test case is a **defect in a test artifact**.
- When the script runs, the test can **falsely pass** even though the product returns the wrong amount, or **falsely fail** when the product is actually right.

A failed test result does not automatically prove the product has a defect. One must investigate the **test oracle**, data, script, and environment. “Tests pass” and “the product is correct” are two different statements.

### 5.4. Failure manifests in the environment with unclear root cause

In the test environment, an API returns 503 when a downstream dependency runs out of connections. This is an **availability failure at the time of observation** if the scenario falls within conditions the service is required to handle. The cause could be configuration, resource limits, dependency outage, or recovery logic in the application. Do not look at HTTP 503 alone and conclude “the developer wrote buggy API code”.

Conversely, if the team deliberately tests the system while disconnecting a dependency, **HTTP 503 may be the designed and accepted behavior**; in that case, check requirements on fallback, retry, and messaging before labeling it a failure.

## 6. Detecting Defects Early and Making Failures Observable

### 6.1. Static testing: finding defects without running the software

**Static testing** evaluates work products without executing the program. For example:

- Specification review: missing rounding rules, contradictory requirements, missing expiration handling.
- Design review: missing handling for timeouts, retries, access permissions, or data consistency.
- Code review: wrong boundary conditions, wrong variable usage, missing null handling, or inconsistent currency units.
- Static analysis: warnings for certain structural defects, data types, code paths, or security risks.

When a reviewer finds the expression discounting shipping fees, they have found a **defect** **without needing to generate a failure** in a runtime environment. The advantage is early detection before the flaw spreads to integration, data, and users.

Reviews do not guarantee finding every defect; static analysis tools can also produce warnings that are inappropriate in a given context. Confirm using requirements and evidence.

### 6.2. Dynamic testing: choosing trigger conditions, defining the oracle

**Dynamic testing** executes the software and observes results. An effective test case typically includes:

1. **Subject and version:** which component/build or business flow is being tested.
2. **Preconditions:** data state, permissions, configuration, and related services.
3. **Inputs and actions:** specific values, order, timing, or repetition count.
4. **Test oracle:** a reliable source to determine the expected result.
5. **Actual results and evidence:** figures, logs, responses, records, or screenshots.
6. **Cleanup conditions:** which data must be restored so the test case can be rerun.

In the discount example, a valid oracle is the approved business formula calculated independently of code. A test case with a 30,000 VND shipping fee exposes the failure, whereas a test case with 0 VND shipping fee cannot distinguish the right formula from the wrong one.

### 6.3. Designing data to distinguish right from wrong implementations

| Technique | Application to example | Defect/failure likely to be exposed |
|---|---|---|
| Equivalence partitioning | Zero fee vs. positive fee; valid vs. expired code | Wrongly discounting fee, missing validity check |
| Boundary value analysis | Subtotal near max discount threshold; discount with fractional part | Wrong boundary operator, wrong rounding order |
| Decision table | Combining code validity, discount cap, and shipping fee | Missing business branches, incomplete handling of condition combinations |
| State transition | Code not applied → applied → removed/expired | Wrong total update or double application |
| Integration testing | UI/API ↔ pricing service ↔ order ↔ payment | Components interpreting discount or total differently |
| Concurrency/retry testing | Sending two apply-code / record-transaction requests | Data race bugs, unsafe idempotency |
| Non-functional testing | Applying load, simulating network faults, changing permissions | Violations of performance, reliability, and security targets |

No single method proves software is defect-free. Choose techniques based on **risk, logical structure, realistic data, and the consequences when the system fails**.

### 6.4. Distinguishing failure, test failed, and defect report

- **Failure:** incorrect behavior of the test object under specific conditions.
- **Test failed:** a test reports failure. The cause **may** be a product failure, or it may be a wrong expected result, corrupt data, broken script, or unsuitable environment.
- **Defect report:** a record documenting the issue, evidence, and details for the team to triage, reproduce, analyze, and resolve.

For example, an automated test that stops because the test script itself calls a misspelled function name may be marked **failed** in CI. That does not prove the product under test failed; inspect the test artifact and logs to classify properly.

## 7. From Observed Failure to a Useful Defect Report

When a test produces an abnormal result, the first goal is to **collect reproducible facts**:

1. **Confirm the oracle:** what rule or criterion is the expected result based on? Is there an owner confirming it?
2. **Freeze the context:** build version, environment, configuration, timestamp, data, and state before the action.
3. **Minimal reproduction:** find the shortest sequence of steps producing the same discrepancy; note the stability/consistency of the symptom.
4. **Measure the discrepancy:** describe expected and actual using concrete numbers/states; attach appropriate evidence.
5. **Assess impact:** how many users, data records, money, security, or availability are affected? Is there an immediate mitigation?
6. **Analyze the cause:** cross-check code, design, requirements, tests, and environment; if evidence is insufficient, mark as **suspected**, not confirmed.
7. **Fix, confirm, and regress:** link the change, retest the observed failure, and test potentially affected areas.

### 7.1. Defect report template: miscalculation when shipping fee is present

| Field | Example content |
|---|---|
| Title | SAVE10 also discounts shipping fee, causing checkout total to be lower than specified |
| Area | Checkout total calculation API/feature |
| Version/Environment | Exact build tag, environment, and configuration executed in the project |
| Preconditions | Code SAVE10 is valid; cart has item subtotal 800,000 VND; shipping fee 30,000 VND; no other promotions |
| Reproduction steps | 1. Create the cart above. 2. Apply SAVE10. 3. Open total breakdown or calculation API response |
| Expected | Discount 80,000 VND; amount payable 750,000 VND |
| Actual | Discount 83,000 VND; amount payable 747,000 VND |
| Frequency | Record **x/y runs** from actual measurement; do not guess |
| Evidence | Redacted response, relevant logs, test ID, and timestamp |
| Impact | Risk of revenue loss on valid orders with positive shipping fees |
| Status | Newly reported; pending verification/triage per team process |

**Do not include sensitive data** such as card numbers, tokens, passwords, or raw personal data in bug reports. Shared information must be sufficient for investigation while complying with data protection policies.

In a report, separate **what was observed** (“API returned 747,000 VND”) from **cause hypotheses** (“may have applied discount to shipping fee as well”). If you have not read the code or gathered evidence, do not state a hypothesis as a conclusion.

### 7.2. Severity, priority, and risk

**Severity** describes the **consequence of a defect/failure** on the system, data, users, or business. **Priority** describes the **order in which it needs to be addressed** given operational context, risk, deadlines, and resources.

A widespread billing calculation error usually has high severity and requires high priority. Yet the two concepts are not identical: a minor UI glitch on a page about to be showcased in an important demo might be prioritized early despite small technical impact; a very severe bug in an undeployed feature may be isolated before release with a scheduled fix per policy.

Risk assessment can consider **likelihood of trigger × impact level** (on an appropriate qualitative or quantitative scale). Low reproduction count alone cannot be used to dismiss security, data loss, or billing bugs as harmless.

## 8. Root Cause Investigation to Prevent Repeating Errors

**Fixing a defect** addresses the currently faulty artifact, whereas **prevention** requires finding the conditions that allowed the mistake to occur and slip past checkpoints. For example, with the discount case:

| Investigation question | Possibility to verify | Evidence to look for |
|---|---|---|
| Why did the code discount shipping fees too? | Developer misunderstood the rule | Implementation discussions, commits, reviews |
| Why wasn’t that misunderstanding caught? | Ambiguous spec or missing examples with shipping fees | Approved requirements and test oracle |
| Why didn’t tests expose it? | Dataset only used 0 shipping fee or capped discounts | Test matrix, test data, and execution reports |
| Why could the change be released? | Quality gate did not require evidence for billing risks | Release criteria, test reports, approval decisions |

These are **hypotheses to verify**, not default conclusions about individual blame. A root cause analysis (RCA) can use **5 Whys**, cause-and-effect diagrams, or data-flow and change analysis; the goal is to find actionable measures to reduce recurrence risk.

Post-investigation actions may include:

- **Immediate remediation:** fix the formula, audit miscalculated charges, handle affected data/transactions per process.
- **Increase detection capability:** add tests with positive shipping fees, near-cap values, and independently computed expected results.
- **Prevent recurrence:** require examples with and without shipping fees in promotion specifications; review pricing rules before coding.
- **Verify effectiveness:** monitor billing errors after the change and evaluate whether similar cases are still missed.

Avoid treating “retrained the developer” as sufficient action if requirements remain ambiguous, tests remain incomplete, and the review process stays unchanged.

## 9. Risks and Limitations of Testing Results

Several claims need proper interpretation:

| Claim | Why it can be wrong | Appropriate evaluation |
|---|---|---|
| “Every error leads to a failure” | A mistake may be corrected before creating a defect; a defect may remain untriggered | Verify each link in the chain with evidence |
| “No failure means no defect” | Insufficient data, trigger condition has not occurred, or consequences are masked | Supplement with risk-based testing, reviews, and monitoring |
| “Test pass means code is correct” | Tests may miss scenarios or use a wrong oracle | Inspect scope, data, oracle, and untested risks |
| “Test failed must be the product’s fault” | Test scripts, environment, or data can also be wrong | Analyze the failure source before assigning a defect |
| “One failure comes from just one buggy line of code” | Multiple conditions, components, or defects can combine to cause the symptom | Trace with evidence and root cause analysis |
| “Counting bugs is enough to judge quality” | Bug counts depend on testing depth, change size, and logging practices | Combine impact, risk, coverage, and escaped production incidents |
| “Only logic bugs are defects” | Missing security, timeouts, misconfiguration, or wrong docs can also be defects | Evaluate both functional and non-functional requirements |

### 9.1. Using failures and defects to prioritize test design

For a payment system, one can create a concise table:

| Key risk | Conditions to test | Desired evidence |
|---|---|---|
| Wrong discount amount | Shipping > 0, near discount cap, rounding, expired code | Total and line amounts match the approved formula |
| Duplicate transaction recording | Retries, duplicate notifications, concurrent requests | One transaction creates only one persistent record |
| Lost orders during flaky dependencies | Timeouts, disconnects, recovery | Retry/fallback behavior and order state match spec |
| Payment data exposure | Another user, expired token, missing permissions | Access properly denied, sensitive data not exposed |

**Risk coverage** asks: do high-impact threats already have reliable tests? Code coverage and test case counts are supplementary signals, not substitutes for this question.

### 9.2. Tracking key indicators

- **Defect leakage/escaped defects:** defects discovered only in late stages or after release; clearly define stages and data sources when compiling metrics.
- **Failure rate:** ratio of failure events to total requests/transactions or appropriate time window; always include denominator and observation conditions.
- **Reproduction rate:** consistency when rerunning under the same conditions; aids investigation but does not directly reflect severity.
- **Time to detect/resolve:** from introduction or reporting to detection/recovery; agree on measurement milestones and watch out for late-detected defects.

Metrics are valuable when they support concrete decisions. Do not reward or penalize staff simply based on “who caused the most bugs”, as that degrades reporting quality, hides bugs, and hinders collaborative investigation.

## 10. Practice Identifying Error, Defect, and Failure

### Exercise 1 – Classify scenarios

Read each description and identify the primary element described:

1. A designer misreads the load limit of 1,000 requests/second as 100 requests/second.
2. The design document specifies server configuration at 100 requests/second even though the requirement is 1,000.
3. The system rejects valid requests at 150 requests/second in an environment required to support 1,000.
4. A reviewer catches the erroneous design document before the server is configured.
5. The performance test suite has an expected throughput of 100 instead of 1,000.

**Suggested answers:** (1) error; (2) defect in the design document; (3) failure if the measurement conditions fall within requirement scope; (4) early defect detection activity, no failure evidence yet; (5) defect in a test artifact, possibly caused by an error when defining the oracle.

### Exercise 2 – Find trigger conditions

Consider function **tinh_tien_bi_loi** in Section 4. Explain why testing with item subtotal 1,500,000 VND and shipping fee 30,000 VND still passes; propose **two different data pairs** that reveal the discrepancy.

**Hint:** when item subtotal is large enough, both formulas are capped at the 100,000 VND maximum discount. Choose data where shipping fee is **positive** and the discount **has not hit the cap**: for example (800,000 VND, 30,000 VND) or (500,000 VND, 20,000 VND). For the second pair, right is **470,000 VND**, faulty code gives **468,000 VND**.

### Exercise 3 – Analyze an under-documented defect report

A report states only: “Checkout is broken. Cannot pay. High priority.” Add the necessary information so the team can verify the failure before locating the defect.

**Solution guide:** need version and environment, account/permissions sufficient to reproduce without leaking secrets, preconditions, cart items, reproduction steps, expected/actual, HTTP status and relevant messages, timestamp, frequency, evidence, recent changes, and confirmed impact level. Without enough evidence, state “cause undetermined” rather than prescribing which line of code to fix.

### Exercise 4 – Distinguish two conclusion statements

- Team A: “Running 200 tests all passed, so the system has no defects.”
- Team B: “In the 200 tests executed with the recorded environment and data, no failures were observed; untested risks still need evaluation.”

**Comment:** Team B’s statement is more accurate because it states the **scope of evidence and limits of inference**. If a failure or failed test occurs, the team must also check the oracle, test, and environment before concluding a product defect.

## 11. Checklist When Investigating Abnormal Behavior

- [ ] Concrete evidence exists for the **actual result**, not just a feeling that it is “wrong”.
- [ ] **Expected result** is determined from approved requirements, contracts, or criteria.
- [ ] Version, data, environment, permissions, timestamp, and potential trigger conditions are documented.
- [ ] **Product failure**, **test failed**, and **test artifact defect** are kept separate.
- [ ] Reproduction is sought, paying attention to boundaries, timing, state ordering, retries, and concurrency.
- [ ] Specific defect is pointed out only when supported by evidence; confirmed causes are separated from hypotheses.
- [ ] Impact/priority is assessed by risk, not solely by reproduction count.
- [ ] After fixing, the failed case is retested and related areas undergo regression testing.
- [ ] The error and process conditions that produced the defect are reviewed to propose recurrence prevention measures.

## 12. Summary

An **error** is a human mistake when doing or deciding something; a **defect** is a flaw in a work product; a **failure** is a manifestation where the system fails to meet requirements under operating conditions. An error **can** create a defect; a defect **can** cause a failure if trigger conditions occur and the discrepancy propagates to an observation point. This relationship is not always one-to-one or present on every run.

Good testers do not merely find a “red” test. They know **what conditions make a discrepancy appear**, verify whether the **oracle** is trustworthy, preserve evidence that helps locate the **defect**, and support the team in investigating **errors/systemic causes** to prevent recurrence. This forms the foundation for designing test cases, preparing data and environments, managing defects, and evaluating risk-based coverage.
