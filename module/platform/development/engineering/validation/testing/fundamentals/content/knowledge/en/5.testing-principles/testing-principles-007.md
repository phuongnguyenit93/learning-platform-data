# A Low-Defect Product That Fails to Meet Needs Still Misses the Goal

> **Testing Principles** — Within the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson clarifies a core principle of software testing: *finding few defects does not guarantee a product will be useful or successful*. Testers must connect technical outcomes to user needs, business goals, and real-world usage risks.

## Learning Objectives

After this lesson, you can:

1. State and explain the **"absence-of-errors fallacy"** using relatable examples.
2. Distinguish **few defects found**, **spec conformance**, **fitness for need**, and **achieving desired outcomes**.
3. Explain why a test suite with many passing cases can still miss a major product flaw.
4. Combine **verification** and **validation** throughout product development.
5. Propose ways to test a business flow tied to real users, usage conditions, data, and risks.
6. Report issues accurately by nature: implementation bugs, requirement gaps, UX issues, or unverified hypotheses.

## 1. Opening Scenario: Features Work Properly, Yet Customers Still Cannot Buy

Suppose a company develops a grocery-ordering app for a residential neighborhood. Version 1 requirements specify:

- Buyers register an account and log in before ordering.
- Online card payment is the sole payment method.
- Buyers pick items, confirm address, and pay to place an order.

The dev team finishes the features; QA runs all test cases designed from the specification. Cases checking card payment, total calculation, order creation, and notifications all **Pass**. Zero severe bugs remain open within tested scope.

When releasing to a group of target customers to try, the team hits a snag: **many people want cash on delivery or are unwilling to enter cards online**. They can browse items, see accurate prices, and reach the checkout screen, yet have no payment option fitting their situation. Those customers abandon the app without ordering.

Ask three separate questions:

1. **Does the system match the written document?** For the tested cases, likely yes.
2. **Did the document reflect the target customers' real needs?** Not necessarily. The requirement scope may have missed a critical need.
3. **Did the product achieve its goal of helping customers buy groceries conveniently?** For the observed users, evidence points to no.

Key takeaway: **passing test cases do not automatically prove we are building the right product**. If a needed capability is absent from the specification, spec-bound tests may never ask about it.

*Note:* This is a **hypothetical learning scenario**. One cannot immediately conclude every customer needs cash on delivery, nor that adding it guarantees product success. Evidence on user segments, needs, costs, and risks is required before choosing a solution.

## 2. What Does the "Absence-of-Errors Fallacy" Say?

Among **software testing principles**, the principle commonly named the **absence-of-errors fallacy** can be stated as:

> Software with few or no defects found during testing can still fail to deliver value if it does not meet the needs, expectations, or usage goals of users and stakeholders.

The phrase "absence-of-errors" in the name describes **a fallacy**: assuming that "since no bugs were found, the product is already good." Finite testing itself **cannot conclusively prove software is completely defect-free**. Thus, a more accurate phrasing is "no bugs were found under the tested conditions."

### 2.1. Four Statements with Distinct Meanings

| Statement | What Can Be Concluded | What Cannot Be Concluded |
| --- | --- | --- |
| **"No severe bugs were found."** | No severe failures were observed within the executed test scope. | The product has zero bugs, scope is complete, or users are satisfied. |
| **"All executed test cases Passed."** | Outputs matched expected results of those test cases on that environment and data. | Test cases represent all real-world needs and risks. |
| **"Product meets specification."** | Evidence shows documented requirements were implemented per defined criteria. | That the spec itself is complete, right, and still fits context. |
| **"Product meets target needs."** | Evidence shows target users/stakeholders achieved key goals in the studied context. | That the product is technically bug-free or guaranteed long-term business success. |

A mature team evaluates **multiple types of evidence together**. Technical test results matter, yet form only one part of the quality story.

### 2.2. This Principle Does Not Dismiss Finding Bugs

Never twist this principle into "bugs don't matter as long as users like the app." Wrong charges, data loss, privacy leaks, or safety flaws can make a product unacceptable no matter how appealing its features look.

There are **two independent risks to manage**:

- **Doing the requested thing wrong:** the product includes the required feature yet implements it defectively; functional, integration, performance, and security testing catch these failures.
- **Doing the wrong thing very well:** the product faithfully follows an incomplete or misaligned specification; this requires validating the problem, goals, usage context, and success criteria.

Testing's job is helping the team see both risks using methods suited to each question.

### 2.3. Distinguishing from "Testing Shows the Presence of Defects"

These two principles are easily confused:

| Principle | Core Question | Meaning |
| --- | --- | --- |
| **Testing shows the presence, not the absence, of defects** | "If no bugs are found, can we assert the program has no bugs?" | No. Finite tests provide evidence only under examined conditions. |
| **Absence-of-errors fallacy** | "If a program has few bugs, is it guaranteed useful and fit for needs?" | No. A product can execute built features properly yet lack user value. |

One principle addresses **the limits of bug-finding evidence**; the other addresses **the limits of treating low bug counts as a measure of success**. They complement each other.

## 3. Verification and Validation: Meeting Specs Is Not Enough

These two activities bridge technical quality and real-world value.

**Verification:** evaluating whether a work product or system meets **specified requirements, conditions, and specifications**.

**Validation:** evaluating whether the product meets **intended needs and usage goals** in real-world contexts.

Short mnemonic:

- *Verification:* **Are we building the product right (per spec)?**
- *Validation:* **Are we building the right product (for real use)?**

| Perspective | In the Grocery App | Appropriate Evidence |
| --- | --- | --- |
| **Verification** | Does picking items and paying by card create an order with the right total? | Functional test cases, integration tests, API checks, UI tests against acceptance criteria. |
| **Validation** | Can target customers actually complete ordering under their real conditions? | Observing users complete tasks, target feedback, funnel drop-off data, real purchase flow trials. |
| **Product decision** | Should we add cash on delivery, adjust the flow, or target a different segment? | Combining customer value, operational capacity, cost, risk, and stakeholder evidence. |

**Crucial nuance:** validation is not merely "users said they liked it" or "a few trial runs worked." A handful of opinions may not represent the target group. Combine qualitative, quantitative, and operational evidence while clearly stating unknowns.

Verification and validation **do not have to follow a rigid sequence**. Teams can verify requirements, test prototypes with users, refine design, test code, and re-validate flows continuously across the lifecycle.

## 4. Why Can a Low-Bug Product Still Fail?

### 4.1. Solving an Unimportant Problem Well

A team builds a dashboard packed with charts because the spec asked for it. Every chart renders accurately and smoothly, yet managers actually need **early alerts when orders risk running late** so they can act. Without alerts, a polished dashboard still fails to support timely action.

Here, "charts work properly" is a technical outcome; "managers can act early" is **the usage goal**.

### 4.2. Missing a Critical Need or Business Flow

For example, testing only card payments because the spec lists only cards, while a key customer segment requires another payment method. An essential need **absent from requirements** will not magically appear in test lists unless the team actively examines context.

### 4.3. Misunderstanding Users and Usage Conditions

A product runs smoothly on office desktops over fast Wi-Fi with tech-savvy users; yet target users rely on older smartphones, spotty networks, or accessibility tools. Buttons are not broken, yet the flow may be too heavy, hard to read, or unusable in real conditions.

A **representative test environment** differs from one that is merely "stable enough" to run scripts: it must be controllable enough to reproduce bugs while accounting for impactful real-world conditions.

### 4.4. Specs Were Right Initially, Then Needs Shifted

Regulations, customer habits, workflows, or external integrations evolve. Software still Passes old tests because those tests verify **outdated requirements**. Revisit test bases and acceptance criteria regularly, especially when products or contexts shift significantly.

### 4.5. Features Work Correctly, Yet Are Hard or Unsafe to Use

A signup screen demanding too many steps, slow responses, or cryptic error messages drives users away even when input validation logic is exact. **Usability, performance, accessibility, reliability, and security** all shape value in use.

Do not treat these qualities as "polish" tacked on after functional testing finishes. In many products, they determine whether users can finish their goal at all.

### 4.6. Technical Success Does Not Equal Organizational Success

Users may finish tasks while manual back-office costs soar, operations cannot keep up, or unit economics fail. Validation must therefore consider stakeholders beyond end users—such as support staff, operations, legal, and safety owners.

## 5. End-to-End Analysis of the Grocery-Ordering Example

Continuing with the opening app, let us separate **observed facts**, **interpretations**, and **decisions needing verification**.

### 5.1. The Initial Suite May Be Solid Within Its Scope

Suppose the team wrote these test cases:

| ID | Test Condition per Current Spec | Expected Result | Illustrative Result |
| --- | --- | --- | --- |
| TC-CART-01 | Add in-stock item to cart | Cart shows right item and quantity | Pass |
| TC-PRICE-02 | Update item quantity | Total calculated per published rules | Pass |
| TC-CARD-03 | Pay with valid card, gateway succeeds | One order created with proper status | Pass |
| TC-CARD-04 | Card declined | No paid order created; clear error message | Pass |
| TC-ORDER-05 | Order placed successfully | Buyer receives confirmation as required | Pass |

Within the tested context and data, these results **hold real value**. They build confidence in those specific behaviors.

Yet the table never answers: **"Can a target customer who does not use cards complete an order?"** The suite might miss nothing *relative to the spec*, while the spec itself fails to cover an observed need.

### 5.2. Gather Evidence Before Concluding Root Cause

A productive discussion with product and users should examine:

- **Who** is failing to complete orders: new buyers, returning buyers, which areas, which devices?
- **What do they want:** order now and pay on delivery, or simply an easier digital payment option?
- **Where is the real drop-off:** forced login, card entry, bank verification, delivery fees, load times, or something else?
- **What evidence exists:** usability trial observations, event telemetry, support tickets, interview notes, real-device tests?
- **What constraints exist:** cash-handling cost, fake-order risk, reconciliation, delivery zones, compliance rules?

For instance, one customer saying "I don't want to pay by card" evidences **that customer's barrier**, not proof that most churn stems from missing cash on delivery. Assess prevalence and business impact further, and avoid treating convenience feedback counts as representative ratios without sound sampling.

### 5.3. Separate Confirmed Problems from Proposed Solutions

Suppose the team observes many users in the **actual target segment** abandoning because no suitable payment option exists. Then:

- **Problem:** users cannot finish an important task under their real circumstances.
- **Cause hypothesis:** payment-step restrictions are a major driver of cart abandonment.
- **Candidate solutions:** add cash on delivery; support e-wallets; allow reserve online and pay in-store; or adjust service flow.
- **Additional evidence needed:** adoption, cost and risk of each option, operational feasibility, impact on order-completion rates.

A vital product-design rule is **never jump from one observation straight to one mandatory solution** without understanding the broader context.

### 5.4. Once Needs Are Confirmed, Turn Them into Testable Requirements

Suppose product owners and stakeholders decide to support **cash on delivery (COD)** in eligible zones. We can add an illustrative requirement:

> Customers with a delivery address inside supported zones can select "Cash on Delivery"; the order is created in "Awaiting Collection" status and **is not marked paid** at placement time.

**Agreed acceptance conditions** might include:

1. COD displays in permitted zones and is hidden/disallowed in restricted zones.
2. Placing an order with COD creates **exactly one order**.
3. Payment collection status reflects reality, avoiding marking uncollected orders as paid.
4. Buyers clearly see the payment method and exact total due upon delivery.
5. Order cancellations, edits, and cash collection follow rules confirmed with operations.

Once approved, a BDD/Gherkin test case can be written:

~~~gherkin
Feature: Order placement and cash on delivery

  Scenario: Customer in eligible zone places order successfully
    Given the customer has a valid cart worth 250000 VND
    And the delivery address is inside a COD-supported zone
    When the customer selects "Cash on Delivery"
    And the customer confirms the order
    Then the system creates exactly one order
    And the order has status "Awaiting Collection"
    And the customer sees the exact amount payable upon delivery
~~~

This is an **illustrative scenario**, not real test execution output. Writing a Scenario does not prove the feature works; tests must still be implemented, data prepared, executed on a specific build, and checked against actual results.

### 5.5. Technical Risks Must Still Be Verified

After picking the right solution, verify the implementation thoroughly:

- **Functional:** orders, totals, payment statuses, confirmations.
- **Integration:** delivery systems, order management, accounting/reconciliation, notifications.
- **Boundary cases:** unsupported zones, orders exceeding COD caps, canceled or modified orders.
- **Security and data integrity:** preventing tampering with payment method or flipping status to "paid" via unauthorized requests.
- **Reliability:** network drops or repeated button clicks do not create unintended duplicate orders.
- **Usability:** buyers clearly understand when payment happens and can finish on target devices.

Picking the right need yet implementing it badly still causes product failure. **Validation and verification must go hand in hand.**

## 6. From Real Needs to Testing Evidence

A helpful workflow:

~~~mermaid
flowchart TD
    A["User context and goals"] --> B["Gather evidence<br/>observation / interviews / data"]
    B --> C["Identify priority problems and risks"]
    C --> D["Agree on requirements and acceptance criteria"]
    D --> E["Design test cases and usability trials"]
    E --> F["Execute, observe, compare evidence"]
    F --> G{"Meets requirements<br/>and primary needs?"}
    G -- "Not yet" --> H["Investigate: fix bugs, clarify specs<br/>or change solution"]
    H --> C
    G -- "Yes, within examined scope" --> I["Assess residual risks<br/>and release decision"]
    I --> J["Monitor in reality and keep learning"]
    J --> B
~~~

This diagram shows **a feedback learning loop**, not a claim that teams must follow a rigid linear sequence. Steps can iterate early, shrink, or run in parallel.

### 6.1. Start with the Job the User Needs to Accomplish

Do not ask merely "Does the Pay button work?" Ask:

> "What steps must someone trying to order groceries for home delivery navigate under their conditions, and what could stop them from succeeding?"

This surfaces end-to-end flows:

- Find items and know whether they are in stock.
- Understand total price, shipping fees, and estimated delivery time.
- Provide a deliverable address.
- Pick a suitable, safe payment method.
- Receive confirmation, track, and handle exceptions.

Every individual step can work while the **end-to-end flow** fails. Thus, journey-level testing is essential alongside component tests.

### 6.2. Distinguish Three Types of Criteria

| Criterion Type | Question | Example |
| --- | --- | --- |
| **Functional criteria** | Does the feature produce the specific required output? | Successful payment creates exactly one order with accurate total. |
| **Experience / fitness criteria** | Can target users finish tasks in the target context? | Study participants find a payment option and place an order without live coaching. |
| **Outcome metrics** | Does the solution create desired outcomes for users and the organization? | Order completion rate, checkout abandonment rate, payment-related support volume. |

These criteria complement one another without substituting for one another.

**Illustrative threshold example:** "In a planned usability session, at least 8/10 invited target-group users complete an order appropriately without observer guidance." This is purely a **hypothetical trial threshold**, not a universal standard. A 10-person sample cannot establish exact success rates across all customers; teams must choose criteria and sample methods suited to risk and research goals.

### 6.3. Linking Needs to Verification Checks

A compact traceability table exposes gaps between product and testing:

| Need or Goal | Requirement to Confirm | Test Condition | Evidence of Value |
| --- | --- | --- | --- |
| Buy items with a suitable payment option | Methods available by zone, eligibility, and policy | Payment success/failure, eligibility, order status | Target users complete orders in realistic situations |
| Never get mischarged | Accurate totals, fees, discounts, collections | Boundary values, promo combos, quantity edits, cancel/refund | Fewer pricing complaints; orders reconcile cleanly |
| Know when groceries arrive | Display and update ETA per rules | Address edits, delivery windows, delayed orders | Users understand status and plan accordingly |
| Usable on target phones | Agreed usability, network, and accessibility criteria | Common devices, small screens, flaky connections | Observed task completion and friction per step |

The table shows we must sometimes **clarify requirements before testing is even possible**, rather than fabricating expected results from a tester's private guesses.

## 7. Where Can "Zero Bugs" Hide Problems in Data?

### 7.1. High Pass Rates Do Not Prove the Suite Picked the Right Problems

Suppose **200/200 test cases Pass**. We know:

- 200 evaluations matched expected results under executed conditions.
- We do not yet know if cases represent **all critical user jobs**.
- We do not yet know if environments, data, boundaries, and user groups represent real usage context.
- We do not yet know if original requirements matched true needs.

So a better question is: **"Which risks do these 200 tests cover, and which major risks remain untested?"**

### 7.2. Code or Requirements Coverage Also Has Limits

**Code coverage** reports how much code structure tests traversed under a chosen metric (lines, branches, etc.). It does not directly assess user needs or expected-result quality. An executed branch is not automatically checked properly.

**Requirements coverage** shows which defined requirements link to conditions/tests and how far they ran. If a major user need **was never written as a requirement**, requirements coverage can still look high.

**Risk coverage** checks whether identified risks have suitable tests and evidence. It depends on risk-identification quality; unrecognized risks still slip through.

No single coverage metric proves "the product satisfies every need."

### 7.3. Which Metric Groups Should You Track?

| Evidence Group | Examples | Interpretation Limits |
| --- | --- | --- |
| **Test health** | Pass/Fail/Blocked rates, open defects, regressions, severity | Depends on test scope and quality; few bugs is not automatically good. |
| **Meaningful coverage** | Core flows, user segments, risks, devices, key requirements | May still miss unidentified needs or conditions. |
| **Task completion** | Completion rate, time on task, assistance count, friction points | Needs representative samples and contexts; sensitive to task design. |
| **Operational / business outcomes** | Completed orders, user feedback, support cost, error rates | External factors affect metrics; do not infer causality from simple correlation. |
| **User-protection risks** | Data incidents, payment bugs, security, accessibility | Rare events can carry huge impact; "hasn't happened yet" does not prove safety. |

If order completion drops post-release, missing COD is **a hypothesis**, not a proven cause. Check other factors: price shifts, stockouts, ads bringing a mismatched audience, payment outages, device updates, or delivery delays.

## 8. Prioritizing Testing by Risk and Value in Use

Testing all combinations of users, data, devices, and situations is usually infeasible. Prioritize both **risk of building wrong** and **risk of not solving the need**.

Two qualitative axes—**likelihood** and **impact**—are commonly weighed alongside context, uncertainty, and organizational risk tolerance.

| Situation | Technical Risk | Need-Fit Risk | How to Prioritize |
| --- | --- | --- | --- |
| Double-charging on payment | Critical | Users lose trust and suffer financial harm | Very high priority for retry, integration, transaction consistency, and incident tests. |
| Card-only checkout for segment needing alternatives | May be 100% spec-compliant | Users fail core task | Prioritize validating needs and testing purchase flow with target users, then update specs. |
| Low-end phones fail to load pages on typical networks | May reveal performance bugs | Users cannot access service | Prioritize measuring and testing on representative devices/networks; confirm NFRs. |
| Minor icon misaligned by a few pixels | Usually low | Usually low, depending on placement and user group | Log and prioritize per real impact; avoid judging before checking context. |

A rare "bug" that leaks private data usually outranks many minor layout glitches. Likewise, a **missing core need** can outweigh dozens of passing technical test cases.

### Questions to Ask When Preparing a Test Plan

1. **Who are the key users and stakeholders?** Which groups risk being overlooked?
2. **Which jobs must succeed?** What would render the product "unusable" even if code never crashes?
3. **Which behaviors cause severe harm if wrong?** Payments, permissions, data loss, business math?
4. **Which devices, data, and environments represent real risks?** Networks, browsers, regions, account tiers, accessibility?
5. **Which requirements remain assumptions?** Who to ask, what evidence to collect, when to finalize expected results?
6. **What remains unverified at release time?** Describe evidence gaps candidly.

These questions sit alongside unit, integration, system, and acceptance test plans; they are not a separate test level called "value testing."

## 9. Combining Static, Dynamic, Manual, and Automated Testing

Each method contributes one piece toward this principle.

| Method | What Problems Can It Spot? | Limits to Remember |
| --- | --- | --- |
| **Requirements / design review (static)** | Missing rules, ignored actors, vague acceptance criteria, undescribed flows | Reviews may still lack real user voices. |
| **Unit / integration tests** | Broken logic, bad service communication, inconsistent data | Cannot tell whether a feature meets market needs. |
| **System / end-to-end testing** | Broken business flows, misbehaving feature interactions | If flows come from incomplete specs, critical journeys stay missed. |
| **Exploratory testing** | Friction and unexpected behaviors as testers simultaneously learn, design, and execute | Outcomes depend on skill, charter scope, and logged evidence. |
| **Usability testing / user trials** | Whether users understand and finish real tasks; confusing steps | Participant samples, tasks, and setup can skew results. |
| **Automated testing** | Fast repeatable checks with clear criteria, great for regression | Scripts keep reporting Pass on a wrong assumption if expected results or test bases are wrong. |

**Key example:** An automated script verifying "only card payment is displayed" can run accurately thousands of times. That script cannot answer whether target customers need another method. When needs change, update **requirements, test bases, and expected results**, not just scripts.

Conversely, user research uncovering real needs **never replaces** testing pricing logic, security, or exception handling. Choose methods matching the evidence sought.

## 10. Classifying and Reporting Issues True to Their Nature

A practical benefit of this principle is preventing every problem from being lumped together as a "developer bug."

### 10.1. Three Common Finding Types

| Finding | Description | Reasonable Handling |
| --- | --- | --- |
| **Reproducible failure / defect** | Spec requires 250,000 VND total; on a defined environment the system charges 270,000 VND. | File bug with repro steps, expected/actual, build, data, evidence; investigate and fix. |
| **Requirement gap or conflict** | A customer group needs a suitable payment method omitted from docs; no scope decision yet. | Present issue, affected users, evidence; escalate to clarify, prioritize, and update specs. |
| **Product hypothesis** | "Missing cash on delivery may be the top cause of cart abandonment." | Define data to gather and validation experiment; do not treat hypothesis as proven root cause. |

When a confirmed mandatory requirement was omitted from the spec, the team may classify it as a **requirements defect** per QA conventions. It is **not automatically a bug in code** that faithfully implemented the old spec.

### 10.2. Template for Logging a Need Gap

> **Title:** Target-segment customers fail to complete orders due to lacking a suitable payment method.  
> **Context:** Purchase-flow trial on specific devices and region; record participant count, recruitment method, date, and app build.  
> **Observation:** Several users stopped at payment selection; log their actions and actual quotes.  
> **Current requirement:** Card payment only.  
> **Gap to confirm:** Does this need belong in product target scope; which options are feasible; what are operational impacts and risks?  
> **Proposed next step:** Product verifies prevalence, clarifies solution options and acceptance criteria; engineering/QA assess impact.  
> **Status:** Validating need, not yet attributing technical root cause.

Good reports separate **facts**, **interpretations**, **hypotheses**, and **decisions needed**. That directs effort to the right problem, avoiding premature code edits before specs are clear or "closing bugs" while users still cannot complete tasks.

## 11. Practice Workflow Before, During, and After Development

### Before Coding

- Clarify the product's primary purpose and who uses or is affected by it.
- Observe/interview or analyze data to grasp **the jobs to be done**; track unverified assumptions separately.
- Review requirements with stakeholders: are core flows, edge cases, specific user groups, or business rules missing?
- Sketch user flows and test simple prototypes when risk of building the wrong thing is high.
- Turn agreed key needs into testable acceptance criteria.

### During Development

- Write test cases for valid/invalid behaviors, boundaries, invalid inputs, and risky paths.
- Test from components to integration, system, and acceptance as architecture and risk dictate.
- Combine document reviews, dynamic testing, and user observation at appropriate points.
- Track builds, data, configs, and environments; pay special attention to gaps vs. intended usage environments.
- When new needs surface, align to update test bases and plans rather than inventing expected results.

### Before Release

Answer two sets of questions:

**Evidence of doing things right:**

- Did key checks run on the candidate release build?
- Have all open severe failures been evaluated?
- Were math, authorization, data, integration, reliability, and security examined by risk?
- Is there sufficient regression evidence after recent changes?

**Evidence of doing the right things:**

- Did target users finish core jobs in a representative context?
- Does the feature fit policies, workflows, and real operational limits?
- Which major product assumptions remain unvalidated?
- What is the risk if an important user group cannot use it; who accepts that risk?

Not every product needs the same test depth, yet release decisions must reflect **residual risk** rather than just green test boards.

### After Release

- Monitor incidents, support requests, user journeys, task completion rates, and operational signals.
- Analyze drop-offs by segment, device, and condition; avoid drawing causal conclusions from one aggregate metric.
- Feed evidence back into goals, requirements, regression suites, and change plans.
- Respect privacy when collecting telemetry; never log sensitive personal data just to measure a flow step if less intrusive means exist.

A product may fit today's needs without fitting forever. **Continuous validation** catches new gaps as circumstances evolve.

## 12. Case-Study Practice Exercise

### Prompt: Employee Shift-Registration Portal

A company builds a web portal for staff to book work shifts. The spec requires logging in with a corporate account, picking an open shift, confirming, and receiving an email. The technical team tests all spec cases and all pass. However, when store staff trial it, several cannot finish because **they usually have only personal phones and cannot access corporate accounts outside the internal network**.

This assumption serves only as an exercise; do not assume every company manages permissions this way.

**Tasks:**

1. State what has been verified and what still needs validation.
2. Is there enough evidence to conclude a bug exists in the login code? Why or why not?
3. Propose three clarification questions for shift managers, identity/account teams, and employees.
4. Write two new test conditions once personal-device usage rules are agreed.
5. Propose how to document the risk if the team cannot fix it immediately.

### Suggested Answers and Analysis

**1. Verification / Validation**

Passing tests provide evidence that login, shift selection, booking persistence, and email delivery **conform to the spec in the tested environment**. Validation must confirm real staff can **book shifts on time, using devices and connections they are permitted to use**. If they cannot, the core task misses its usage goal for that employee group.

**2. Insufficient Evidence to Conclude Code Is Buggy**

The login system may be functioning strictly as designed for internal-network-only access. The issue may lie in **deployment requirements, access policies, environments, processes, or solution design**. Security policy and real goals must be clarified before naming root causes or fixes. Only if policy already required external access and login failed unexpectedly would there be grounds to investigate a technical failure.

**3. Clarification Questions**

- Where, when, and on what devices are staff permitted to book shifts? Do some lack company laptops or accounts?
- What are security and identity requirements for personal devices? Is there an approved, sufficiently secure auth method?
- If staff cannot reach the web portal, how do they currently book shifts, and what happens if they miss booking deadlines?

**4. Proposed Test Conditions — Once Requirements Are Approved**

- An employee authorized to use a personal device **logs in via the approved mechanism**, books a valid shift, and receives confirmation in a representative environment.
- An account **without permission** to book shifts for another store or department is rejected, leaves booking data unchanged, and receives an appropriate notice.

Do not assume public access must be opened or network controls bypassed. **Both usability and security are necessary conditions.**

**5. Risk Assessment**

Record the number/group of affected staff (if evidenced), shift-booking windows, uncompletable tasks, approved temporary workarounds, owners, and review deadlines. If shift scheduling is directly impacted, management needs visibility to choose a solution or delay rollout for the affected scope.

## 13. Quick Self-Check

**Question 1.** A product has 100% passing test cases. Can we conclude it meets all user needs?

**Answer:** No. Passing tests prove only the checked conditions, expected results, and tested environments. Needs may be missing from specs, or test scope/audiences may be incomplete.

**Question 2.** Are "absence-of-errors fallacy" and "testing cannot prove the absence of defects" the exact same idea?

**Answer:** No. The first warns that having few bugs does not guarantee **value in use**; the second states the limit of testing when claiming **zero remaining defects**.

**Question 3.** A user cannot pay because a needed payment option is absent, yet the spec never asked for it. Should we log a bug saying "payment function is broken"?

**Answer:** Not justified. Log the need gap with observed evidence, and clarify scope and requirements first. Once a requirement is confirmed and actual behavior diverges, log a specific failure/defect.

**Question 4.** A trial found five users failed to order and all mentioned payment methods. Is that enough to conclude the missing method is the main reason all users abandon orders?

**Answer:** Not yet. Check how those five were recruited, which segment they represent, other failure causes, and supporting data. It is a strong investigation signal, not causal proof across the entire product.

**Question 5.** Why still run regression tests after adding a user-requested feature?

**Answer:** A change meeting user needs can still break existing features—like totals, order state, accounting reports, or permissions. Fitness for need and technical correctness must be maintained together.

## 14. Summary

**A low-defect product that fails to meet needs still misses the goal** reminds us that **quality cannot be measured by bug counts or Pass rates alone**:

- Observing few failures does not prove zero defects remain.
- Spec conformance does not prove the spec captures real needs and usage contexts.
- Verification ensures we build according to spec; validation checks whether that meets intended real-world use.
- Track both **technical evidence** and **task completion, user needs, and business outcomes**, understanding the limits of every metric.
- From a need gap, **confirm the problem first**, decide on a solution, update requirements, and design test cases with clear expected results. Never attribute every mismatch to source-code bugs.
- Select tests around **risk and value in use**, prepare representative data and environments, and report honestly what was tested, what is missing, and levels of uncertainty.

This principle underpins the skills of **VALIDATION_TESTING_FUNDAMENTALS**: test case design, data and environment prep, combining manual and automated testing, analyzing error/defect/failure, multi-level verification, issue reporting, and risk-based coverage assessment. Before declaring a product "well tested," ask one more question: **"Do we have evidence that it helps the right users accomplish what they actually need?"**
