# What Is Software Testing and Why Does Software Need to Be Verified?

> **The Testing Picture** — The introductory lesson of the **VALIDATION_TESTING_FUNDAMENTALS** module. Starting from a real product scenario, we explore what software testing is, what evidence testing provides, why software needs to be verified, and how to begin testing systematically.

## Learning Objectives

After this lesson, you will be able to:

1. Explain software testing using both technical terminology and relatable examples.
2. Distinguish **error (human mistake)**, **defect/bug (flaw in a work product)**, and **failure (incorrect observed behavior during operation)**.
3. Distinguish **verification** from **validation**, as well as testing from debugging.
4. State the business, technical, and safety reasons why software needs to be verified before and after release.
5. Write a basic test case, compare expected results with actual results, log a reproducible bug, and understand the limitations of test results.
6. Identify how risk levels influence test prioritization.

## 1. Starting with a Real-World Scenario

An e-commerce application specifies: **orders of 1,000,000 VND or more qualify for free shipping**. A developer finishes implementing the feature, tries an order of 1,200,000 VND, and sees the shipping fee is 0. The screen runs smoothly and the checkout button works, so the project team assumes the feature is ready.

On release day, a customer placing an order of exactly **1,000,000 VND** is charged **30,000 VND** for shipping. The feature appears to work for many orders, yet fails right at the critical threshold announced by the promotion.

Look at this scenario from three perspectives:

- **User:** “The app is charging incorrectly compared to what was promised.”
- **Development team:** “The conditional branch may have used the wrong operator at the boundary.”
- **Tester:** “The requirement says ‘1,000,000 VND or more’; we need to test values below, at, and above the threshold, and record evidence whenever the actual result differs from the expected result.”

This is the value of testing: **asking well-grounded questions about product behavior, gathering evidence, and uncovering risks before those risks cause harm**. This example will be used throughout the lesson.

## 2. What Is Software Testing?

**Software testing** is a set of activities aimed at **evaluating software and related work products**, finding defects, verifying the degree to which requirements are met, checking fitness for intended use, and providing information about quality and risk to decision-makers.

A practical way to phrase it:

> Testing is asking a verifiable question about a product, identifying the evidence to observe, and evaluating the result against a trustworthy reference.

Testing is **not just running the application and clicking around**. It can include:

- Reading requirements and discussing with users to uncover conflicting interpretations.
- Reviewing designs, source code, or business rules without running the software (**static testing**).
- Preparing data, environments, and actions to observe the software while it runs (**dynamic testing**).
- Comparing actual results against expected results and recording discrepancies.
- Assessing impact, verifying bug fixes, and reporting remaining risks.

### 2.1. From Requirements to Evidence

With the free-shipping rule, we have a simple chain of reasoning:

| Element | In the Example |
| --- | --- |
| **Test basis** | Confirmed rule: “Order subtotal of 1,000,000 VND or more qualifies for free shipping.” |
| **Test condition** | How the system determines the shipping fee at the 1,000,000 VND threshold. |
| **Input data** | Order subtotal = 1,000,000 VND. |
| **Expected result** | Shipping fee = 0 VND. |
| **Actual result** | The UI displays shipping fee = 30,000 VND. |
| **Evaluation** | **Fail**: the result differs from the specified rule; investigation is required. |

Expected results must derive from **requirements, specifications, business rules, API contracts, or behavior confirmed by stakeholders**. When a requirement is unclear, the tester must ask clarifying questions. A feeling that something “seems reasonable” should never be treated as a reliable test criterion.

### 2.2. Does Testing Always Require Running the Program?

No. For example, while reading a specification that states “orders greater than 1,000,000 VND qualify for free shipping,” a tester can immediately notice that this **differs** from the promotional rule “1,000,000 VND or more.” Detecting and resolving inconsistencies before writing code is also a valuable static testing activity.

When running the program with 1,000,000 VND as input and observing the shipping fee, we are performing dynamic testing. Both help reduce risk, though through different kinds of evidence.

## 3. How Do Error, Defect, and Failure Differ?

These three terms are related, but they are **not synonymous**:

| Term | Nature | Free-Shipping Example |
| --- | --- | --- |
| **Error (human error/mistake)** | A human mistake in understanding, designing, coding, or configuring. | The developer misinterprets “1,000,000 VND or more” as “greater than 1,000,000 VND.” |
| **Defect (bug/fault)** | A flaw residing in a work product such as requirements, design, source code, or configuration. | The code uses `>` instead of `>=`. |
| **Failure** | Observable behavior of the system that does not meet the required function or result under specific conditions. | An order of exactly 1,000,000 VND is charged an extra 30,000 VND shipping fee. |

A code snippet illustrating the defect:

~~~javascript
function tinhPhiVanChuyen(tongTienHang) {
  // Bug: the exact 1,000,000 case is charged a fee.
  return tongTienHang > 1_000_000 ? 0 : 30_000;
}
~~~

The confirmed rule requires using `>=`:

~~~javascript
function tinhPhiVanChuyen(tongTienHang) {
  return tongTienHang >= 1_000_000 ? 0 : 30_000;
}
~~~

The causal chain typically follows this pattern:

~~~mermaid
flowchart LR
    A["Human misunderstands / designs wrongly<br/>(error)"] --> B["Rule or code is wrong<br/>(defect)"]
    B --> C["Triggering data and conditions occur"]
    C --> D["System behaves wrongly<br/>(failure)"]
    D --> E["Consequences for users / business"]
~~~

Several nuances are worth keeping in mind:

- **Not every defect causes a failure on every execution.** For instance, code that is wrong at the 1,000,000 VND threshold still produces the right result when 1,200,000 VND is entered. If the triggering condition does not occur, the defect may remain hidden.
- **Defects do not reside only in source code.** An incorrect requirement, incomplete design, misconfiguration, or improperly prepared dataset can all be defects in work products.
- **Observing a failure is not enough to pinpoint the exact root cause.** The observed symptom may involve code, configuration, data, environment, or a combination of factors. Investigation is needed before assigning responsibility.
- In everyday conversation, people often use the word “bug” or “error” for all three. In technical reports, distinguishing them makes the problem description much clearer.

### Testing and Debugging Have Different Roles

**Testing** designs checks, executes or reviews, and finds and reports evidence of issues. **Debugging** investigates the root cause, locates what is wrong, and fixes it. After a fix, **retesting** is needed to confirm the specific issue has been resolved; afterward, **regression testing** may be required to verify that the change has not broken previously working behavior.

These activities are connected, but discovering a failure should not be equated with having found the root cause or having fixed the defect.

## 4. Why Does Software Need to Be Verified?

Software affects business operations and daily life through small rules: calculating fees, transferring money, enforcing permissions, storing records, sending notifications, or controlling devices. A small deviation can cause major consequences when it happens frequently or in a critical function.

### 4.1. Reducing the Risk of Harm

A system can cause harm across several areas:

- **Financial:** miscalculating prices, issuing duplicate refunds, charging incorrect amounts.
- **Data and privacy:** leaking information, losing records, allowing accounts to view unauthorized data.
- **Operations:** login failures preventing staff from working, integration errors causing orders to get stuck.
- **Safety:** software in medical devices, transportation, or control systems reacting improperly in hazardous situations.
- **Reputation and compliance:** customers losing trust, processes failing to meet legal or contractual obligations.

Not all bugs carry the same severity. An icon rendered in the wrong color is usually far different from miscalculating a checkout total. Therefore, testing is most valuable when focused on **potential impact and likelihood of occurrence**.

### 4.2. Uncovering Gaps Between Interpretation and Real Needs

A program can run **exactly as coded** and still solve **the wrong need**. For example, a system offering free shipping for orders over 1,000,000 VND is completely consistent with a specification stating “greater than 1,000,000 VND”; however, the actual business campaign intended to include orders right at the threshold.

If the team only compares outputs against a flawed specification, they may miss the problem. Testers need to check both **conformance to documentation** and **fitness for actual use**.

### 4.3. Reducing Rework and Remediation Costs

When an ambiguous requirement is caught during analysis, the team can adjust a single sentence. If it is discovered after coding, system integration, application release, and customer complaints, fixing it typically requires further analysis, code changes, retesting, deployment, and communication.

Actual costs depend on the project; there is no fixed multiplier that applies to every piece of software. Even so, **catching mistakes early prevents them from spreading across multiple artifacts and components**.

### 4.4. Providing Reliable Information for Release Decisions

Test results help the team answer:

- Under what scenarios have essential functions been tested?
- Are there any unresolved critical defects?
- Are the test environment and test data representative of real usage?
- What risks remain, who accepts them, and why?

Testing **does not by itself decide whether to release**; people responsible for product, engineering, and operations use testing evidence alongside other factors to make that decision.

### 4.5. Controlling Risk When the Product Changes

After every bug fix, library update, pricing rule change, or partner integration, existing behavior can be affected. Testing therefore takes place **throughout the software lifecycle**, not just right before release day. An appropriate regression test suite helps detect unintended side effects of changes.

## 5. Verification and Validation: Two Complementary Questions

These two concepts are especially important when evaluating “the right software”:

| Aspect | Verification | Validation |
| --- | --- | --- |
| Core question | **Does the product meet the specified requirements/specifications?** | **Does the product meet real user needs and intended use?** |
| Checked against | Requirements, designs, interface contracts, specified criteria. | User needs, business context, expected usage scenarios. |
| Example | Checking that the shipping fee is 0 when the subtotal is 1,000,000 VND per the approved rule. | Confirming that the free-shipping policy and how it is displayed at checkout are genuinely clear and match customer and business expectations. |
| Illustrative activities | Reviewing requirements and designs; checking fee calculation logic; testing against the specification. | Talking with users; trying real purchase scenarios; acceptance testing against needs. |

A familiar mnemonic is **“Are we building the product right?”** (verification) and **“Are we building the right product?”** (validation). This is a concise memory aid, not a complete definition for every standard or organization.

**Example of divergence:** If the requirement document mistakenly says “only orders > 1,000,000 VND,” the program may *pass verification* against that document yet *fail validation* against the real promotional need. Therefore, the test basis itself must be accurate and agreed upon.

Verification and validation are not two rigidly separated phases; a project can perform these activities repeatedly at multiple points in time.

## 6. Where Does Testing Fit in Quality Assurance?

Several terms are easily confused:

- **Quality Assurance (QA):** focuses on establishing and improving work processes to prevent quality issues—such as standardizing requirements, review procedures, and definitions of done.
- **Quality Control (QC):** evaluates produced outputs to determine the degree to which they meet standards or requirements—such as inspecting the product and logging defects.
- **Testing:** the specific activity of evaluating a work product or system and uncovering issues; typically a core part of QC while also feeding back information to improve QA.
- **Debugging:** finding the root cause and fixing identified defects.

Different organizations may assign different team names and scopes of responsibility to QA/QC and testers. What matters is that **quality verification must be collaborative**, not owned by a single job title: business analysts clarify requirements; developers write and test code; testers design, execute, and report; product owners validate usage value.

## 7. Fundamental Perspectives for Choosing How to Test

A system can be tested from multiple perspectives. The following classifications **overlap** and can be combined; they are not mutually exclusive options.

### By Approach

| Approach | Description | Example |
| --- | --- | --- |
| **Static testing** | Examining documents, designs, or code without executing the software under test. | Reviewing the free-shipping threshold rule and finding that “>” and “>=” are described inconsistently. |
| **Dynamic testing** | Executing a component/system and observing the results. | Running the fee calculation with an order of exactly 1,000,000 VND. |

### By Level

| Common Level | Primary Target | Example Question |
| --- | --- | --- |
| **Component/Unit** | A function, class, or small unit. | Does the shipping fee function return 0 at the exact threshold? |
| **Integration** | Interactions between components or services. | Do the cart API and the pricing service use the same rule? |
| **System** | The complete system in a business flow. | When a customer places an order, do they see the right fee and pay the right total? |
| **Acceptance** | Conformance to acceptance criteria and user needs. | Does the business representative accept the promotion behavior across all agreed scenarios? |

### By Objective

- **Functional testing:** *what* the software does—calculating fees, logging in, applying promo codes, enforcing permissions.
- **Non-functional testing:** *how well* the software performs—performance, usability, security, reliability, accessibility.
- **Manual testing:** humans perform actions or evaluate directly; well suited for exploring user experience, reviewing content, and handling rapidly changing scenarios.
- **Automated testing:** tools run repeatable checks and compare results against programmed criteria; typically useful for stable logic and frequent regression checks.

A single test case can simultaneously be **functional testing, at the system level, and automated**. Automation saves repetitive effort, but still requires accurate design of test conditions, data, and expected results.

## 8. Carrying Out a Basic Test

Instead of testing at random, follow a purposeful workflow.

### Step 1. Identify What Needs to Be Verified

Read the requirements and clarify any unresolved points:

- Which total is compared against the threshold: before or after discounts?
- Which rate table supplies the default shipping fee?
- What are the currency unit and rounding rules?
- Does the rule apply to canceled orders, refunded orders, or certain special regions?

**Assumptions for this learning example:** order subtotal is an integer in VND, already validly computed by the system; discounts, regions, and partner-specific fees are not yet considered. The default fee is 30,000 VND. In a real project, all such assumptions must be confirmed.

### Step 2. Choose Test Conditions and Data

A good test does not use only “happy” data. Especially for numeric thresholds, test **below, at, and above the boundary**:

| ID | Order Subtotal (VND) | Expected Shipping Fee | Reason for Selection |
| --- | ---: | ---: | --- |
| TC-SHIP-001 | 999,999 | 30,000 | Just below the threshold |
| TC-SHIP-002 | 1,000,000 | 0 | Exact threshold — likely to expose off-by-one defects |
| TC-SHIP-003 | 1,000,001 | 0 | Just above the threshold |
| TC-SHIP-004 | 1,200,000 | 0 | Typical case above the threshold |
| TC-SHIP-005 | 500,000 | 30,000 | Typical case below the threshold |

Negative values, missing data, or text strings are additional cases to consider when testing the **input validation layer**. However, do not invent a shipping fee for invalid inputs if the requirement does not specify one; first align on whether the system should reject, normalize, or report an error.

### Step 3. Write a Test Case Clear Enough for Others to Re-Execute

Example for the critical case:

| Field | Content |
| --- | --- |
| **ID** | TC-SHIP-002 |
| **Objective** | Verify that an order right at the threshold receives free shipping. |
| **Test basis** | Agreed rule: “Orders of 1,000,000 VND or more receive free shipping.” |
| **Preconditions** | Application is running; cart contains valid items; delivery region is within the rule's scope. |
| **Test data** | Order subtotal = 1,000,000 VND. |
| **Steps** | 1. Open cart. 2. Set order subtotal to exactly 1,000,000 VND. 3. Proceed to checkout screen. 4. Observe the shipping fee line and order total. |
| **Expected result** | Shipping fee = 0 VND; payment total does not add 30,000 VND for shipping. |
| **Actual result** | *Filled in after execution.* |
| **Status** | *Pass/Fail/Blocked/Not run depending on outcome and team convention.* |

A useful test case must have **clear conditions, a basis, repeatability, and verifiable results**. Avoid vague descriptions like “check that free shipping works fine.”

### Step 4. Prepare the Environment and Data

Ensure the application version, promotion configuration, product data, and fee calculation service match the test objective. If two environments use different configurations, their results may not be comparable.

Prefer **test accounts and synthetic/safe data**. Avoid using real personal information or real financial transactions when unnecessary. Record the version, timestamp, and key data to support reproducing any failure.

### Step 5. Execute, Compare, and Record

Suppose when executing TC-SHIP-002, the application displays:

- Expected: **0 VND** shipping fee.
- Actual: **30,000 VND** shipping fee.
- Evaluation: **Fail** because it violates the agreed rule.

A defect report can be written as:

> **Title:** Order of exactly 1,000,000 VND is still charged 30,000 VND shipping fee.  
> **Environment:** Test build and active promotion configuration (attach actual version ID from run).  
> **Preconditions:** Free-shipping rule is enabled; valid cart.  
> **Steps to reproduce:** 1. Create a cart with subtotal 1,000,000 VND. 2. Open checkout. 3. Observe shipping fee.  
> **Expected:** 0 VND. **Actual:** 30,000 VND.  
> **Evidence:** Screenshots, logs, or API responses if available; redact sensitive data.  
> **Impact:** Customers right at the threshold may be charged contrary to policy.  
> **Severity/Priority:** Proposed based on business impact; to be aligned by the project team.

Do not immediately assert a root cause like “the developer used the wrong operator” in the report without evidence. A test report describes **what was observed**; root-cause analysis is the next investigative step.

### Step 6. Verify the Fix and Related Impact

After the development team fixes the logic:

1. Re-run **TC-SHIP-002** to confirm the threshold bug is resolved (**retest**).
2. Re-run cases below and above the threshold, as well as related order total calculation flows (**regression testing**).
3. Update bug status, results, and evidence. A test case only *Passes* on the environment, version, and data where it was run; it is not proof that every version is bug-free.

## 9. Do We Need to Test Every Single Case?

In most real-world systems, the combinations of inputs, states, devices, access permissions, load, and interactions are too large to test exhaustively. Therefore, **exhaustive testing is usually infeasible**. Testing increases confidence and uncovers defects; it **does not prove that software is completely free of bugs**.

For example, a payment system with 5 account types, 6 payment methods, 4 promo code states, and 3 network conditions already produces from these dimensions alone:

~~~text
5 × 6 × 4 × 3 = 360 combinations
~~~

That does not yet include amounts, timestamps, order statuses, operating systems, retry counts, and concurrent race conditions. Smart selection based on risk and test design techniques is needed instead of picking a few cases at random just to hit a count.

### 9.1. Risk-Based Prioritization

Risk can be viewed across two dimensions: **likelihood** and **impact**. This is a prioritization tool, not a formula guaranteeing safety.

| Scenario | Typical Impact | Prioritization Direction |
| --- | --- | --- |
| Customer is double-charged when clicking pay again | Very high | Thoroughly test retries, connection drops, and duplicate transaction handling. |
| Customer right at free-shipping threshold is charged a fee | Significant | Test price boundaries, applicable rules, and cart/checkout integration. |
| Icon on an info page is slightly misaligned | Usually lower | Still log it, but it can be checked after critical flows. |

These assessments are illustrative. A display issue can also be critical if it obscures an emergency button or mandatory information. **Context determines risk**, not the category name of the bug.

### 9.2. “Tested” Does Not Mean “Sufficiently Covered”

Counting executed test cases only reflects activity volume. For instance, 100 UI checks passing without ever testing refunds or authorization cannot justify claiming the system is safe.

Practical questions to evaluate coverage:

- Do **critical requirements** have test cases and have they been executed?
- Have **high-risk business flows** been tested under both normal and abnormal conditions?
- Have **boundary values**, access permissions, integrations, network failures, and invalid data been considered?
- Which tests were not executed, why, and what risks remain?

Depending on goals, teams may track requirement, flow, condition, branch, or risk coverage. Those metrics do not replace evaluating the quality of the tests themselves. **A high test pass rate can still hide a critical failure in a core flow.**

## 10. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| “If the program runs, it has been tested.” | Successful startup does not prove functions, data, security, or boundary cases work properly. |
| “No bugs found means there are no bugs.” | Observing no failures within the tested scope is only limited evidence for that scope. |
| “Testers must find all bugs.” | Testing scope is finite; the work must focus on risk, evidence quality, and decision-support information. |
| “Testing only happens after coding is finished.” | Requirements, designs, and acceptance criteria can be reviewed very early; testing continues through changes and operations. |
| “Automated tests are always better than manual tests.” | Automation suits repetitive checks with clear criteria; humans are still needed to explore, evaluate user experience, and analyze new situations. |
| “100% test pass means ready to release.” | We must examine whether tests represent risks, check remaining defects, environment conditions, and unverified risks. |

## 11. Short Practice Exercise: Password Reset Feature

**Hypothetical requirement:** A user requests a password reset. The system sends a **6-digit** verification code, valid for **10 minutes**, and only a valid code allows setting a new password. Assume the expiration window starts when the system issues the code; there is no specification yet for wrong-attempt limits or code reuse.

Try answering on your own before reading the hints:

1. Which behaviors require **verification** against the requirement, and which questions help **validation** against user needs?
2. Propose at least five test conditions, including normal, boundary, and abnormal cases.
3. If the system accepts a code after 11 minutes, what is the observed failure? What information is needed before confirming the defect's root cause?
4. If testing time is limited, which conditions should be prioritized and why?

**Reference hints:**

- Verification: code has six digits, valid code accepted before expiration, expired code rejected. Validation: do users receive the code, understand the expiration message, and complete the password reset smoothly and safely?
- Tests can include: valid code within expiration; wrong code; code missing one digit; non-numeric code; expired code; testing right at or near expiration (the exact rule at **10 minutes** must be clarified); code from account A used for account B; requesting a new code while the previous code is still active.
- If a code is accepted after 11 minutes, the **failure** is accepting an expired code in violation of the requirement. The root cause could lie in time comparison, timezone/clock handling, TTL configuration, or server-side validation; investigation requires logs, issue timestamp, and verification timestamp.
- High priority goes to **rejecting invalid/expired codes**, preventing cross-account code usage, and protecting the password change itself, because failures here directly impact access security. Unspecified behaviors—such as wrong-attempt limits or invalidating old codes—need clarification rather than guessing expected results.

## 12. Self-Check

**Question 1.** When testing an order of 1,200,000 VND, the shipping fee is 0. Can we conclude the free-shipping feature has no bugs?

**Answer:** No. We only know that single case produced the expected result; a bug at the 1,000,000 VND threshold could still exist.

**Question 2.** A developer misunderstands the requirement, writes `>` instead of `>=`, and a customer is overcharged. Name the three links in the chain.

**Answer:** The misunderstanding is the **error**; the wrong operator in code is the **defect**; the incorrect fee charged when running at the threshold is the **failure**.

**Question 3.** Why does a test case need an expected result, not just steps?

**Answer:** Because without a verification criterion, the executor cannot reliably judge whether the observed behavior is right or wrong, cannot reproduce consistently, and cannot report consistently.

**Question 4.** The team has a 98% test pass rate, yet the checkout flow occasionally charges customers twice. Is the pass rate enough to decide to release?

**Answer:** No. The team must weigh the impact of the critical failure, coverage of key flows, and remaining risks; an aggregate percentage must never replace risk assessment.

## 13. Summary and Next Steps

- **Testing** is a purposeful activity to evaluate quality, uncover issues, and provide risk evidence; it can be done via both static reviews and dynamic execution.
- **Error → defect → failure** separates human mistakes, flaws in work products, and observed incorrect behavior.
- **Verification** checks conformance to defined requirements; **validation** checks whether the product fits real usage needs.
- Software must be verified because mistakes can directly affect money, data, safety, operations, and trust; testing also supports release decisions and change control.
- A good **test case** ties to a requirement, has clear conditions and data, and records expected results, actual results, and reproducible evidence.
- Testing cannot prove the absence of all bugs; prioritize **high-risk** conditions, track meaningful coverage, and state clearly what remains unverified.

From this foundation, the next lessons in the module will dive deeper into **test levels and test types; test case design; test data and environment preparation; choosing manual vs. automated testing; defect logging and tracking; and risk-based coverage assessment**. Every technique serves the same question: **do we have enough evidence to trust that the software meets its requirements and intended use in the given context?**
