# Product Risk: Likelihood and Impact

No software project has enough time to test every input, every device, every timestamp, and every state combination. Therefore, the crucial question is not only **"What remains untested?"** but also **"If incorrect behavior occurs, how likely is it to happen and how severe are the consequences for users, the business, or the system?"** Asking this leads to **risk-based testing**: prioritizing testing effort and depth according to failures that can cause the greatest impact.

This lesson belongs to the **Quality and Risk** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Within software testing fundamentals, understanding product risk helps learners choose test cases, data, environments, test levels, and how to blend manual and automated testing; it also supports logging defects, explaining coverage scope, and making evidence-based decisions. The goal is not to turn every risk into an "exact absolute number," but to **describe what can go wrong, estimate with justification, and decide where to verify first**.

## Learning Objectives

After this lesson, you will be able to:

1. Define **product risk** and distinguish it from project risk, defect, failure, and bug severity.
2. Write a **risk scenario** stating cause/condition, unwanted event, affected target, and consequence.
3. Separately estimate **likelihood** and **impact** using scales with explicit criteria, evidence, and timeframe.
4. Use a risk matrix or priority score with clear awareness of its limits; recognize when catastrophic impact requires special review despite low probability.
5. Translate prioritized risks into a test plan, test cases, observation points, and completion criteria.
6. Read the difference between initial risk and residual risk after controls; honestly report unverified risks.

## 1. What Actually Is Product Risk?

**Product risk** is the possibility that a software product fails to meet expectations for functionality or quality attributes, thereby causing unwanted consequences. Risk describes **what might happen in the future or under untested conditions**. It combines two questions:

- **Likelihood:** How likely is the deviation scenario to arise or be triggered within the assessment scope?
- **Impact:** If that scenario actually occurs, what consequences will users, data, operations, the business, or stakeholders suffer?

Example in an e-commerce application:

> When users click "Pay" multiple times due to slow network, the system **may create two charge requests** for a single order. If that happens, customers may be double-charged and operations must reconcile and refund.

This is an assessable risk scenario. Conversely, "the payment feature has high risk" is too vague: it specifies neither the trigger condition, failure manifestation, nor consequence.

### 1.1. Distinguishing Risk from Related Concepts

| Concept | Nature | Payment Feature Example |
| --- | --- | --- |
| **Product risk** | A failure scenario that **might** occur and cause harm | Possible double charge when duplicate requests are sent |
| **Error / human error** | Human mistake in analysis, design, coding, or operation | A developer assumes payment requests are only ever sent once |
| **Defect / fault** | A flaw existing in the product or related documents | API lacks duplicate-transaction prevention |
| **Failure** | Incorrect behavior observed when the system runs | One order generates two successful charge transactions |
| **Project risk** | Threat to schedule, budget, resources, or project execution | Testing team lacks a sandbox environment before release |

A defect can produce a failure under suitable conditions, yet not every defect manifests on every run. Conversely, when a test case FAILS, we only have an **observed deviation**; we must not jump straight to specific root causes or real-world frequency without evidence. Risk helps us test proactively **before** losses occur.

Project risk can **increase product risk**: lacking a payment sandbox causes the team to miss testing duplicate requests, even though the missing environment itself is a project management issue.

### 1.2. Writing the Right Unit of Assessment: A Risk Scenario

A consistent format:

> **In [context/condition], [unwanted event or wrong behavior] may occur due to [suspected factor or mechanism], leading to [consequence for specific target].**

The cause may still be unknown. When evidence is lacking, write **"cause to be verified"** rather than asserting the software already has a defect.

Examples:

| Vague Description | Assessable Scenario |
| --- | --- |
| "Security is dangerous" | When an unauthorized user guesses an order ID, the API may return another customer's order data; resulting in personal data leakage |
| "Discounts break easily" | For a cart right at the 500,000 VND threshold, the system may reject a valid code due to boundary comparison error; customer loses promo benefit |
| "Poor performance" | During peak hours at expected load, checkout may respond slower than agreed threshold; customers abandon carts |
| "Sync issues" | When inventory service responds slowly, the system may confirm stock that is no longer available; operations must cancel orders |

A sufficiently concrete scenario helps design **test conditions**, **triggers**, **observation points**, and **oracles** (sources defining correct behavior). This bridges risk analysis to executable test cases.

## 2. Likelihood: On What Basis Do We Assess It?

**Likelihood** answers: *Within a defined timeframe and usage context, how likely is this risk scenario to occur?* If the team lacks a reliable statistical probability model, use a **qualitative scale anchored with criteria** (e.g., low, medium, high) and record supporting evidence.

To avoid gut-feel estimates, consider these factors:

1. **Exposure:** Do users frequently hit this flow? Does it run thousands of times per hour or only a few times a month? A rare edge path may give few chances to trigger a failure, even with a latent defect.
2. **Complexity and churn:** Was logic recently heavily modified, integrated with new dependencies, handling concurrency, complex state transitions, or many conditional branches?
3. **Bug and incident history:** Has this feature had past defects, similar incidents, rollbacks, or user complaints?
4. **Data/input characteristics:** Do boundary values, invalid values, authorization cases, concurrent states, and rare formats appear often?
5. **Existing controls:** How effective are input validation, data constraints, idempotency, permission checks, monitoring, and defensive layers?
6. **Operating environment:** Do network instability, device diversity, timing, load, third-party services, feature flags, or deployment windows make the risk more likely?

### 2.1. Always Specify Scope and Timeframe

"High likelihood" means nothing without specifying **high for whom, when, and under what conditions**:

- Scope: which app build, user cohort, or feature?
- Timeframe: within a single usage, a release cycle, or a quarter?
- Environment: test or production, expected user count, which dependencies active?
- Unit: probability of at least one incident in a period, or failure rate per transaction? These two are not identical.

For instance, an auth failure happening in 1 out of 10,000 requests may sound rare, yet across 10 million requests a month, affected cases become substantial. Do not convert per-transaction rates into monthly probabilities without assumptions about request volume, independence, and sample size.

### 2.2. Sample Likelihood Scale (1–5)

| Score L | Label | Suggested Interpretation Criteria |
| ---: | --- | --- |
| **1** | Very low | Very hard to trigger under expected usage; requires rare condition combinations, evidence shows strong controls |
| **2** | Low | Few trigger opportunities; rare input conditions or relatively well controlled |
| **3** | Medium | Plausible trigger conditions; dependencies, logic branches, or data may cause deviations |
| **4** | High | Feature frequently encounters risky states, had major recent changes, or shows signals of similar bugs |
| **5** | Very high | Multiple records of recurring defects/incidents or frequent triggers with weak controls |

This is an **example scale for risk workshops**, not a universal mathematical standard. Teams must align on criteria, evaluation period, and data sources before scoring. Do not say "L = 4 means 80% probability": **level 4 on a 1–5 scale is not a 0.8 probability**.

If reliable metrics exist, quantitative estimates can be used along with sample size and uncertainty. If data is missing, record "L = 3, low confidence, need to inspect logs/incidents" instead of inventing a "scientific probability."

## 3. Impact: If It Happens, What Is Lost?

**Impact** describes the severity of **consequences once the scenario occurs**, not how often it happens. A very rare incident can carry huge consequences; conversely, a frequent defect that merely shifts a decorative element may have minor impact.

When assessing, ask which stakeholders and quality attributes are affected:

| Dimension | Practical Questions | Example Consequences |
| --- | --- | --- |
| **Functionality / business** | Does the core flow finish correctly? | Cannot place orders or receive wrong order details |
| **Financial** | Is money lost, miscalculated, refunded, or needing reconciliation? | Wrong fee charged, double charge |
| **Data, security, privacy** | Can data be leaked, lost, or altered without authorization? | Another customer's address and order history exposed |
| **Availability / recoverability** | How many users lose service, for how long, and can it recover? | Checkout down during peak hours |
| **Legal / compliance** | Could obligations or commitments be breached? | Storing or sharing data violating applicable rules |
| **Trust, UX, accessibility** | Do users understand, finish tasks, and trust the product? | Hidden total fees; keyboard users cannot confirm checkout |
| **Human safety** | In health, hardware, or safety systems, what harm could occur? | Wrong instructions leading to unsafe actions |

Do not automatically sum all dimensions into a "total loss" as that risks double counting. You can take the **highest justified severity** or an organizationally agreed aggregation rule; preserve individual impact dimensions so security or safety risks are not hidden behind a low average.

### 3.1. Sample Impact Scale (1–5)

| Score I | Label | Example Impact Criteria |
| ---: | --- | --- |
| **1** | Negligible | Minor inconvenience, little effect on task; easy workaround exists |
| **2** | Minor | Small group briefly disrupted or needs extra steps; no critical data loss |
| **3** | Moderate | Important function affected within limited scope; requires support or planned fix |
| **4** | Major | Many users or core business flows impacted; notable financial, data loss, or recovery time |
| **5** | Critical / Catastrophic | Severe harm to people, large-scale sensitive data breach, unrecoverable data loss, or critical service outage |

Descriptions are **guidelines** and must be adapted to scale, SLAs, and real regulations. For a payment service, a small amount miscalculation across huge transaction volumes can have major impact. For a safety-critical app, even one wrong instruction can be severe.

### 3.2. Do Not Confuse Impact with Other Metrics

- **Impact ≠ likelihood:** severe damage does not automatically mean it happens easily.
- **Scenario impact ≠ fix priority of a confirmed defect:** fix priority also depends on defect scope, exploitability, workarounds, release schedule, and org policy.
- **Bug severity ≠ total risk:** severity usually describes actual or potential harm of a discovered defect; risk assessment must also weigh **occurrence likelihood**, exposure, and controls.
- **Number of affected users ≠ sole severity measure:** an incident affecting few people that leaks sensitive data or harms safety can still be severe.

**Contrast example:** an icon misaligned on every page may be L = 5, I = 1; potential payment info leakage via a rare request sequence may be L = 2, I = 5. Do not default to fixing the icon first simply because more users see it.

## 4. Combining Both Axes to Prioritize, Without Confusing Scores with Truth

During screening, teams may use a **risk priority score**:

~~~text
Risk score = Likelihood (L) × Impact (I)
~~~

With the 1–5 scale above, scores range from 1 to 25. This formula is **only a conventional ranking heuristic**. Because 1–5 are ordinal ranks rather than true probabilities and quantified monetary losses, you cannot interpret 20 as "twice as dangerous" as 10, nor conclude 5 points equals 5% loss.

### 4.1. Illustrative 5 × 5 Matrix

| L \ I | 1 | 2 | 3 | 4 | 5 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **5 — Very high** | 5 | 10 | 15 | 20 | 25 |
| **4 — High** | 4 | 8 | 12 | 16 | 20 |
| **3 — Medium** | 3 | 6 | 9 | 12 | 15 |
| **2 — Low** | 2 | 4 | 6 | 8 | 10 |
| **1 — Very low** | 1 | 2 | 3 | 4 | 5 |

Example team convention: **1–4 = low; 5–9 = medium; 10–16 = high; 17–25 = very high**. Colors or level names may differ across organizations; publish the legend so planners and decision-makers share the same understanding.

**Essential exception rule:** if **I = 5** (especially for safety, sensitive data, compliance, or irreversible harm), flag it for dedicated review/approval **regardless of a small L × I product**. For example, L = 1 and I = 5 yields 5 in the matrix, which never means a catastrophic risk can be ignored. Likewise, a "very high" result needs root-cause analysis and concrete actions; red cells on a matrix do not reduce risk by themselves.

### 4.2. Same Score Can Require Very Different Actions

| Scenario | L | I | Score | Suggested Handling |
| --- | ---: | ---: | ---: | --- |
| Promo UI frequently renders slowly | 4 | 2 | 8 | Measure performance and frequency under representative load |
| Orders occasionally miss the discount cap | 2 | 4 | 8 | Check boundaries, calculation logic, and invoice reconciliation |
| Rare scenario leaks sensitive data | 1 | 5 | 5 | Escalate for security/compliance review under critical-impact exception rule |

Two risks scoring 8 are not "equivalent" in test approach, ownership, or remediation. Reports should retain **both L, I, and consequence descriptions**, not just a "score" column.

### 4.3. Distinguishing Inherent Risk and Residual Risk

**Inherent / initial risk** is the risk level before accounting for existing controls or under a defined baseline. **Residual risk** is the remaining risk after accounting for the verified effect of controls such as authorization checks, deduplication, data constraints, alerts, and recovery plans.

For example, adding a valid **idempotency key** and enforcing key checks in the payment API can reduce double-charge likelihood. However, the team should lower L only when testing, operational data, or technical evaluation proves that control actually works under relevant conditions. A line saying "control exists" in a doc does not automatically lower risk.

~~~mermaid
flowchart TD
    A["Product risk scenario"] --> B["Estimate initial L and I"]
    B --> C["Prioritize and select actions"]
    C --> D["Design tests / preventive measures"]
    D --> E["Collect evidence"]
    E --> F["Assess residual L and I"]
    F --> G{"Within acceptable threshold?"}
    G -- "No" --> C
    G -- "Yes, approved" --> H["Monitor and re-evaluate"]
~~~

Testing **provides information** about risk and uncovers defects; testing itself **does not delete** a defect or guarantee zero failures. Risk reduction comes from fixing design, fixing code, adding prevention/recovery mechanisms, reducing exposure, or changing processes—followed by verifying their effect.

## 5. Running Example: Prioritizing Risks in an Online Store

Suppose a product supports browsing carts, entering promo codes, placing orders, paying via a provider, and viewing order history. A new release modifies promo calculation and payment request handling. The team wants to decide where to test deeply before release.

The **L/I scores only illustrate** how to hold discussions, not an evaluation of a real product; real assessments require inspecting code, defect stats, users, and actual controls.

| ID | Product Risk and Consequence | L | I | Score | Initial Assessment Basis |
| --- | --- | ---: | ---: | ---: | --- |
| **R1** | Wrong discount at threshold/cap → wrong payable total | 4 | 4 | **16** | Logic recently changed; multiple threshold and amount branches |
| **R2** | API exposes another user's order → personal data leak | 2 | 5 | **10** | Auth checks exist but need verification on new API route |
| **R3** | Cart page slow at high load → cart abandonment | 4 | 2 | **8** | High traffic, growing load; straightforward recovery |
| **R4** | Retried payment request → double charge | 3 | 5 | **15** | New retry path, dependent on network and provider |
| **R5** | Promo icon slightly misaligned on one screen | 5 | 1 | **5** | Very visible, minimal impact on completing business tasks |

**Decision-making:** R1 and R4 get deep testing priority due to financial risk. R2 also enters mandatory security testing due to **impact = 5**, despite scoring lower than R1. R3 requires suitable load measurements; R5 can be checked more lightly after critical risks are handled. If evidence shows R2 is already exploitable, adjust likelihood and priority immediately; scores are not permanent labels.

### 5.1. Turning R1 into a Pricing Check

**Risk:** values near the threshold or above the cap cause miscalculation, affecting customers and revenue.

**Oracle assumptions for the example:** SALE10 deducts 10% on **item subtotal from 500,000 VND**, max 100,000 VND; 30,000 VND shipping is not discounted; no taxes or surcharges; all test values below are integer VND yielding integer discounts.

| Test Condition | Item Subtotal | Expected Discount | Expected Total Including 30,000 VND Shipping |
| --- | ---: | ---: | ---: |
| Below threshold | 400,000 | 0 | 430,000 |
| At threshold | 500,000 | 50,000 | 480,000 |
| Normal case | 600,000 | 60,000 | 570,000 |
| At discount cap | 1,000,000 | 100,000 | 930,000 |
| Above discount cap | 1,500,000 | 100,000 | 1,430,000 |

Do not invent expected outputs for subtotals producing fractional discounts if the spec has not locked down **rounding rules**. That is a gap to clarify before judging PASS/FAIL.

Five elements of the R1 check:

- **Target:** discount calculation, display, and saving of total payable when applying SALE10.
- **Conditions:** valid account; valid code; item subtotals per table; fixed shipping; staging and simulated payment; no other promos.
- **Actions:** create cart, apply code, check checkout, confirm order in sandbox.
- **Observations:** displayed discount, shipping, and total; total in API response/persisted order; build version and order ID.
- **Conclusion:** compare each observation point against an independent oracle; **FAIL** on verified discrepancy, **BLOCKED** if conditions prevent execution, **INCONCLUSIVE** if oracle or evidence is missing.

Running these at unit level catches math errors; integration and end-to-end testing add evidence on amount transmission across services, UI rendering, and order persistence. Unit PASS alone does not prove final payment data is accurate.

### 5.2. Turning R4 into a Duplicate Request Check

**Risk:** submitting the same payment action twice may create two charges for one order.

A test design scenario:

1. Prepare unpaid order **O-100**, test account, sandbox payment gateway, and transaction-count observability.
2. Predefine the oracle: per the assumed business contract, **confirming a single order payment intent must create at most one successful charge**, even if the client resends the same valid idempotency key.
3. Send two equivalent requests with the **same idempotency key** nearly concurrently; in another check, simulate the client missing the first response and retrying per supported retry policy.
4. Observe responses to both requests, order state, sandbox payment transaction count, and linked IDs.
5. Judge PASS only if data confirms **no duplicate charge** and response behavior matches the agreed contract; FAIL if two successful charges occur for the same payment intent; BLOCKED if sandbox prevents observing outcomes.

This test targets the **trigger condition** and **actual consequence**. Run it in a test environment with simulated transactions, never real money. Never assume every API supports idempotency keys; that property must belong to the actual contract. If no contract exists, lock down retry handling policy first.

### 5.3. Turning R2 into an Access Control Check

**Risk:** user A accesses user B's order without authorization by swapping the ID in an API request.

Prepare two independent test accounts, each owning separate orders. User A sends a request to user B's order ID. The **oracle** must come from authorization policy: A must not view B's data, even via direct API calls. Inspect HTTP status, response body, returned fields, and related logs; the requirement is **no order info leakage** even if exact error codes vary by API contract. Add cases for revoked permissions, expired tokens, or role-based access if applicable.

Because impact can be severe, evaluate this risk at the API/integration layer, not just by checking "the UI hides the button." A hidden UI button does not guarantee the backend denies access.

### 5.4. From Risk List to Assignable Test Table

| Risk ID | Testing Focus | Test Level / Type | Required Evidence | Stop or Escalation Criterion |
| --- | --- | --- | --- | --- |
| R1 | Threshold boundaries, cap, total consistency | Unit + integration + functional E2E | Expected/actual values across UI, API, and saved orders | No unresolved severe amount discrepancies |
| R2 | Order ownership and unauthorized API access | API/integration security, negative testing | Responses contain no data from other accounts | No unapproved data-leak vulnerabilities |
| R3 | Response times under representative load | Performance testing | Latency distribution, error rate, load config | Meets pre-agreed performance targets |
| R4 | Retries, concurrency, transaction state | Integration, E2E, recovery | Charge count, transaction IDs, order state, logs | No duplicate charges under verified conditions |
| R5 | Icon rendering on affected screens | UI / manual or visual diff | Screenshots/diff records on target devices | Accepted per UI criteria and product priority |

Each row should link to **specific test cases, owners, build versions, run results, and defects**. The table describes only a risk-based plan; it does not prove enough tests exist or stop criteria are approved.

## 6. Systematic Risk Identification Instead of Intuition Alone

### 6.1. Starting from User Journeys and Critical Assets

Map the flow end to end: user logs in, creates content, submits data, pays, receives confirmation. At each step, ask:

- If **it cannot be completed**, who is affected and what is the damage?
- If **done incorrectly**, which data, amount, permission, or state becomes wrong?
- If **executed repeatedly**, are transactions created multiple times or quantities deducted wrongly?
- If **events occur out of order**, does the system enter an invalid state?
- If **a dependency is slow or fails**, how does the system respond?
- If **an unauthorized actor** performs the same operation, are data and privileges protected?
- If **users or devices differ**, does the feature remain usable?

Scenario diagram:

~~~mermaid
flowchart LR
    A["User journey"] --> B["Critical functions and assets"]
    B --> C["Conditions that can go wrong"]
    C --> D["Observable failure"]
    D --> E["Consequence / Impact"]
    C --> F["Likelihood"]
    E --> G["Risk assessment and prioritization"]
    F --> G
    G --> H["Testing and control measures"]
~~~

### 6.2. Evidence Sources to Avoid Arbitrary Scoring

Gather inputs from multiple angles depending on access and org processes:

- **Requirements and acceptance criteria:** core flows, business policies, access permissions, performance targets, data obligations.
- **Product changes:** new code, config changes, upgraded APIs/libraries, new service integrations, feature flags, migrations.
- **Quality history:** recurring defects, incidents, operational logs, refund rates, support feedback, incident reports.
- **Technical design:** service boundaries, async processing, caches, queues, transactions, data consistency, retries.
- **Real usage profiles:** user counts, operation frequency, devices, network paths, peak periods, vulnerable user groups.
- **Relevant specialists:** product owners, engineers, QA, operations, security, customer support, compliance experts.

These sources may conflict: staging is stable while production fails under high load; code has safeguards yet ops once had a misconfiguration incident. Record **conflicting evidence and confidence level**, rather than cherry-picking data supporting an initial hunch.

### 6.3. Maintaining a Simple Risk Register

A risk row may contain:

| Field | Purpose |
| --- | --- |
| ID, version/scope | Stable identifier, avoids mixing risks across releases |
| Scenario, consequence | Describes what might go wrong and who is affected |
| Triggering condition | Helps craft realistic data and test cases |
| L, I, evidence, confidence | Explains scoring rationale and remaining uncertainties |
| Existing controls | Identifies preventive/detective/recovery safeguards |
| Priority and exceptions | Explains test order and critical-impact exception rules |
| Actions and owner | Who designs tests, fixes code, monitors, or decides |
| Test evidence and defects | Links runs, outcomes, and findings |
| Residual risk, review date | Records decision to keep accepting, mitigate, or investigate |

Short record example:

~~~text
ID: R4
Scope: new checkout release, sandbox payment
Scenario: retries/concurrent requests may double-charge one order
Likelihood: 3/5 (race conditions not yet sufficiently verified)
Impact: 5/5 (impacts money and customer trust)
Priority: handle under Impact=5 exception
Evidence: retry mechanism changed, no stress/concurrency test results yet
Action: design duplicate/simultaneous request tests; verify idempotency
Owner: Checkout team + QA + payment representative
Residual risk: unassessed; requires test results and control evidence
~~~

These values are learning examples. In practice, each risk should have an **accountable person/team** and a scheduled review point as new information arrives; never treat initial scores as permanently accurate.

## 7. Estimating and Prioritizing Under Incomplete Information

Teams often must score risks before full production data exists. Hold a short structured discussion in order:

1. **Lock context:** release, target users, evaluation window, and in-scope features.
2. **Define failure events and consequences:** avoid debating vague labels like "unstable module."
3. **Score impact first:** determine the worst justified outcome if the event occurs; check safety, security, and hard-to-recover data.
4. **Score likelihood:** record evidence on exposure, history, churn, and current controls.
5. **Note confidence level:** distinguish low-probability risks from risks **lacking sufficient evidence**.
6. **Prioritize and act:** pick test cases, technical safeguards, owners; apply exception rules for critical consequences.
7. **Revisit after new evidence:** adjust assessments when tests find defects, fixes land, incidents occur, or architecture changes.

### 7.1. When Two People Score Differently

Suppose QA rates R4 **L = 4** due to recent retry changes, while a developer rates **L = 2** trusting existing idempotency logic. Do not immediately average to 3. Ask: which service hosts that mechanism; is uniqueness enforced under concurrent transactions; do logs or reproduction tests exist; does staging data reflect real retries?

If evidence is lacking, record **provisional L = 2–4, low confidence**, and prioritize a concurrency check capable of resolving the disagreement. Divergent estimates signal **missing information to gather**, not necessarily right versus wrong people.

### 7.2. Distinguishing Risk Level from Release Decision

**Risk acceptance** is a responsible decision by an authorized owner based on regulations, quality criteria, mitigations, and known residual risk. QA supplies data and warnings; "test cases PASSED" does not mean all related risks are accepted.

A risk may be:

- **Mitigated:** fix logic, add controls, and re-verify.
- **Avoided:** remove or alter the risky feature/flow.
- **Partially transferred:** use a vendor/service with suitable contracts, while still managing remaining user-facing risks.
- **Conditionally accepted:** record scope, rationale, owner, monitoring measures, and review conditions.

Never use score numbers to "justify" ignoring potentially severe harm; safety, legal requirements, or mandatory stop criteria must be handled properly.

## 8. From Risk Priorities to a Testing Strategy

### 8.1. Choosing Test Levels by Where Failure Originates

| Risk Source | Suitable Level | Why |
| --- | --- | --- |
| Algorithmic boundary conditions | **Unit** | Fast, tests many values precisely in isolation |
| Data transfer between two services | **Integration / API** | Catches contract, format, auth, and dependency-handling bugs |
| Wrong state across full workflow | **System / end-to-end** | Verifies user-visible behavior and final persisted state |
| Business goal suitability | **Acceptance / validation** | Evaluates against real needs and acceptance criteria |
| Slowness, high load, recovery | **Performance / reliability** | Requires load, dependency faults, and metrics in meaningful environments |
| Unauthorized access to rights/data | **Security** at relevant API, system, and architectural boundaries | Ensures enforcement at actual boundaries, not just UI |

Levels complement each other. For R4, unit checks on duplicate-key logic do not replace concurrent API tests; for R2, verifying the "View order" button is hidden in UI does not prove the API protects data.

### 8.2. Designing Data and Environments Around Trigger Scenarios

For example, **subtotal boundary miscalculation** requires values right below, at, and above thresholds; **unauthorized code usage** needs two account groups owning separate orders; **payment failures** need a sandbox returning slow responses, timeouts, or declines; **high load** needs traffic profiles and resource conditions close to real context.

This preparation clarifies:

- **Preconditions:** state existing prior to execution.
- **Triggers:** actions giving the failure a chance to surface.
- **Oracle:** expected outcomes from specs/contracts, never inferred from observed test outputs.
- **Measurement points:** UI, API, database, logs, or dependency state aligned with goals.
- **Evidence:** inputs, version, timestamp, request IDs, expected/actual, and PASS/FAIL/BLOCKED/INCONCLUSIVE verdicts.

You need not test every state of every attribute. Increase depth at **boundaries, combinations, permissions, concurrent states, and recovery paths** with high likelihood or consequences.

### 8.3. Manual and Automated Testing Contribute Differently

**Manual testing** excels at uncovering unanticipated risks, observing interaction and usability, testing new behaviors, and judging scenarios requiring human evaluation. **Automated testing** excels at stable rules, boundary data, regression, API access controls, and highly repetitive scenarios.

There is no rule saying "high risk = automate everything." High risk needs **reliable verification**; choose automation when repeatability, stability, and observability justify it. Concurrency and performance tests need suitable tools/environments; running a simple UI test 100 times sequentially does not prove race-condition safety.

### 8.4. When Is a Risk Considered Adequately Tested?

The answer depends on impact, oracle reliability, covered conditions, control evidence, and release criteria. For R1, pricing tests may cover thresholds, caps, and order persistence; R4 requires retry and concurrency evidence; R2 requires proving the backend blocks unauthorized reads.

A risk that has been **assessed and tested with evidence** may still exist. Distinguish statuses clearly:

| Risk Status | Interpretation |
| --- | --- |
| Unassessed | Newly identified, lacking clear L/I or consequences |
| Assessed, untested | Prioritized yet lacking execution evidence |
| Under test | Test cases exist, executing or analyzing results |
| Failure / defect found | Deviation detected requiring remediation or acceptance review |
| Controls verified | Appropriate evidence exists for defined scope and conditions |
| Residual risk accepted | Recorded decision by authorized owner, with constraints and monitoring |

Never mark "zero risk" just because every test PASSED: testing always samples from a vast state space and may still carry oracle or environment limitations.

## 9. Measuring Risk Coverage and Reporting Honestly

A dashboard saying only "90% test cases PASS" can mislead: 90 easy tests pass while **data exposure** and **double charging** remain untested. Also track:

1. **Are high-impact risks identified with clear owners?**
2. **Does every key risk have linked test cases with IDs, conditions, oracles, and results?**
3. **Were boundary data, negative cases, authorization, concurrency, and recovery considered in context?**
4. **Which open defects/incidents elevate residual risk?** Are actions and target dates set?
5. **What could not be tested due to environment or missing requirements?** Are explicit acceptance decisions recorded?

You can calculate **percentage of high-priority risks with valid test results**:

~~~text
High-priority risks with sufficient evidence per agreed criteria
---------------------------------------------------------------- × 100%
           Total identified high-priority risks
~~~

For example, if 6 critical risks are identified and 4 have sufficient evidence, the result is **4/6 ≈ 66.7% by team criteria**. This figure **does not mean the system is 66.7% safe**, nor does it speak to completeness of the risk list or oracle quality. Explicitly list the two unverified risks, especially if I = 5.

If calculating **risk-weighted coverage**, publish the weighting scheme and "sufficient evidence" criteria. For instance, total L × I score across R1–R5 is **16 + 10 + 8 + 15 + 5 = 54**. If only R1, R3, and R5 have evidence, covered weight is **16 + 8 + 5 = 29**, or **29/54 ≈ 53.7%** on this illustrative scale. Yet the two critical-impact risks R2 and R4 lack evidence; 53.7% must never be interpreted as "more than half of real danger is handled."

When reporting release decisions, state **key risk names, consequences, evidence, open defects, residual risk, and approver**. Percentages only aid conversation; they never replace describing high-consequence scenarios.

## 10. Pitfalls to Avoid

| Misconception | Why Wrong? | Correction |
| --- | --- | --- |
| "Likelihood = 5 means 100% guaranteed to happen" | 1–5 is qualitative/ordinal | Record criteria and evidence; use % only with reliable probability models |
| "Low score is safe to ignore" | Very high impact can be masked by low likelihood | Apply exception rules for critical impact and mandatory obligations |
| "Severe bugs must happen frequently" | Severity/impact differs from likelihood | Score consequences and trigger conditions separately |
| "Many closed bugs means risk is zero" | Untested states and unverified controls remain | Assess residual risk and monitor real operations |
| "100% code coverage is enough" | Executing code does not guarantee right oracles or assertions | Combine requirement, data, risk coverage, and observations |
| "Test ran on broken environment, count as PASS" | No valid observation occurred | Mark BLOCKED, rerun once conditions are met |
| "Risk score = probability × exact financial loss" | Ordinal 1–5 lacks such arithmetic meaning | Use for ranking; true quantification needs units, data, and dedicated models |
| "Only QA owns risk" | Risk spans requirements, architecture, operations, and product choices | Share evaluation across QA, engineering, product, ops, and security |

## 11. Practice Exercise: Prioritizing in an Online Learning Platform

Suppose an online learning platform updated its assignment submission, grading, and report export flows. The team proposes four risks:

| ID | Scenario | L (1–5) | I (1–5) |
| --- | --- | ---: | ---: |
| **A** | After clicking submit on flaky network, submission may be lost while UI reports success | 3 | 5 |
| **B** | Logo in confirmation email shifts slightly in some email clients | 4 | 1 |
| **C** | Learners can view detailed grades of another class by changing an API ID | 2 | 5 |
| **D** | Exporting term grade reports may run slower than target during peak hours | 4 | 3 |

**Tasks:**

1. Compute L × I scores and propose an initial reference order.
2. Identify which scenarios need special review for critical impact even if not ranked first by score.
3. Write the five elements of **one test case** for risk A or C.
4. Pick one additional type of evidence to refine likelihood for two risks you consider uncertain.
5. If one test run PASSES, can you declare risk A or C eliminated? Explain.

### Guided Solution

| ID | Calculation | Score | Priority Notes |
| --- | --- | ---: | --- |
| A | 3 × 5 | **15** | Losing student work is very severe; test retries, network loss, and persisted data reconciliation |
| B | 4 × 1 | **4** | Common yet low impact; check UI at appropriate priority |
| C | 2 × 5 | **10** | Privacy violation risk; apply impact = 5 exception, mandatory API security testing |
| D | 4 × 3 | **12** | Measure load during peak conditions with suitable thresholds and data |

By **raw score**: A (15), D (12), C (10), B (4). Applying the **critical-impact rule**, both A and C require pre-release review; C must not be deprioritized behind D simply because 10 is less than 12 while ignoring authorization requirements.

Example five elements for **C**:

- **Target:** API returning assignment results by ID, including ownership/class permission checks.
- **Conditions:** test accounts H1 in class 1, H2 in class 2; H2 has existing results; authorization rules state H1 cannot view H2's results.
- **Actions:** log in as H1, call results API with H2's ID.
- **Observations:** response status and body, returned fields, access audit trail if needed; avoid leaking sensitive data in reports.
- **Conclusion:** PASS when access is blocked without leaking H2's data per oracle; FAIL if H2's data returns unauthorized; BLOCKED if accounts/conditions are missing; INCONCLUSIVE if rules or evidence are missing.

To refine A's likelihood, gather **network drop frequency** from operational telemetry and failure rates of retry-simulated submission tests. For C, inspect **API permission reviews**, auth design, and anomalous access logs within permitted scope. If data lacks representativeness, keep confidence marked low.

One PASS run only confirms behavior in **that exact build, conditions, and observation points**. A could still trigger under concurrency, disconnect at another step, or backend data loss; C could leak via other endpoints or roles. Evaluate scenario coverage, controls, and residual risk before accepting.

## 12. Checklist When Analyzing Risk for a New Feature

- [ ] **Scope** clear: version, users, timeframe, and assessment environment?
- [ ] **Scenario** states trigger condition, plausible failure, and concrete consequence?
- [ ] **Likelihood** grounded in exposure, churn, history, dependencies, controls, and factual evidence?
- [ ] **Impact** considers functionality, finance, data, privacy, operations, accessibility, and safety where relevant?
- [ ] **Scales** aligned across the team; ordinal ranks not mistaken for percentages?
- [ ] **Critical-impact exceptions** reviewed even when L × I score is low?
- [ ] **Uncertainty** and assumptions logged with actions to gather evidence?
- [ ] **Prioritized tests** define concrete data, conditions, actions, oracles, observation points, levels, and owners?
- [ ] **Results and defects** traced to risk IDs with evidence from specific builds and environments?
- [ ] **Residual risk** re-evaluated after controls, with accountable owners to accept or mitigate further?
- [ ] **Coverage reports** call out critical risks lacking evidence instead of just counting PASS tests?

**Takeaway:** whenever calling a risk "high," always explain **which conditions and evidence support its likelihood**, **how severe the concrete consequences are**, and **which tests or controls are needed to reduce uncertainty**. Numbers guide the conversation; decision quality lies in clear scenarios, appropriate verification, and transparency about residual risk.
