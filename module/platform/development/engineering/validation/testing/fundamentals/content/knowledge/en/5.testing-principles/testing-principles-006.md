# Designing Tests Around Context and Intended Use

Imagine two applications that both feature a **"Confirm"** button. In a movie-streaming app, clicking it saves a movie to a favorites list. In a train-ticketing system, it confirms seat selection and can trigger charging the customer. Both buttons look similar in the UI, yet **the consequences of malfunctioning are completely different**: one causes minor inconvenience, while the other can cause duplicate charges, lost seats, or transaction disputes. Applying the exact same test suite and the same definition of "tested enough" to both easily directs effort to the wrong places.

That is the essence of the principle **testing is context dependent**: testing must fit **the product, its users, intended use, environment, risks, and real-world constraints**. No single testing strategy or technique is universally best for every situation.

This lesson sits in the **Testing Principles** chapter of the software testing fundamentals module. Learners practice translating contextual information into concrete decisions on **scope, test levels, test types, test cases, data, environments, manual vs. automated choices, evidence, and risk-based coverage**.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why testing strategies must adapt to context and intended use.
2. Gather contextual factors that directly influence testing decisions.
3. Distinguish **test objectives**, **requirements needing verification**, and **usage needs needing validation**.
4. Analyze risks to prioritize test conditions, test cases, and suitable testing techniques.
5. Select test levels, functional/non-functional testing, and manual/automated execution based on cost, risk, and system characteristics.
6. Prepare data and environments representative enough for conditions where failures actually arise.
7. Communicate coverage, evidence, and residual risks to support release decisions.

## 2. Principle: Testing Is Context Dependent

One foundational principle of software testing is **testing is context dependent**. Its core message is: **different types of systems are tested in different ways**, because the qualities to prove, failure probabilities, and failure impacts differ.

Examples:

| Context | What Users Value Most | Key Risks | Testing Emphasis |
|---|---|---|---|
| Entertainment app | Ease of use, accurate content, smooth experience | Lost state, confusing UI, lag/stutter | Usability, multi-device, perceived performance, exploratory testing |
| Payment system | Accurate amounts, reliable transactions, data protection | Double charges, wrong balances, data leaks | Unit/integration, transaction testing, idempotency, security, reconciliation |
| Safety-critical device control | Predictable behavior, safe fault response | Physical harm from control errors | Hazard analysis, boundary testing, real-time checks, fault injection, compliance evidence per applicable standards |
| Internal reporting tool | Accurate data, inspectability, ease of use | Flawed decisions, skewed input data | Data transformation rules, lineage tracing, reconciliation, business acceptance |
| Proof-of-concept prototype | Learning user needs and workflows | Building the wrong feature, wasted effort | Usability, user observation, exploratory testing; still test high-risk parts thoroughly even in a prototype |

These are **examples of relative emphasis**, not rules saying entertainment apps need no security or prototypes need no data checks. An entertainment app with payments still requires transaction risk testing; an internal tool handling sensitive data still requires access-control protection.

### 2.1. "Context Dependent" Does Not Mean Ad-Hoc Testing

Flexibility never means abandoning standards or evidence. The right approach is to:

- Understand **requirements and consequences of failure**.
- Set **measurable or observable test objectives**.
- Pick techniques capable of exposing critical deviations.
- Document assumptions, scope, data, environments, and outcomes.
- Adjust plans as risks, the product, or information evolve.

Mandatory legal or contractual requirements must still be met even if the team subjectively rates the risk low. Context-driven planning exists to **allocate effort wisely**, not to excuse skipping required checks.

### 2.2. Two Extremes to Avoid

**Applying the same formula to every project:** "Every feature needs 50 test cases," "100% automation," "UI tests only," or "only test before release" all ignore differences in risk and fault observability.

**Deciding purely by gut feeling:** "This feature is small so it's probably fine" or "we've tested plenty" fails to state targets, conditions, evidence, untested parts, or failure consequences. Turn intuition into verifiable assumptions and criteria.

## 3. What Factors Make Up Testing Context?

To design tests, testers must ask about **users, the system, operations, and what is at stake if something breaks**.

| Context Group | Questions to Clarify | Impact on Test Plan |
|---|---|---|
| **Users and purpose** | Who uses it? What tasks do they want to finish? Are there accessibility needs? | Choose core journeys, acceptance tests, usability, multi-device support |
| **Function / business logic** | Which rules govern money, permissions, data, or state? | Select test oracles, boundary values, decision tables, state-transition tests |
| **Consequence severity** | Does a bug cause inconvenience, financial loss, data loss, outage, or physical harm? | Drive priority, depth, release gates, and evidence requirements |
| **Architecture and integration** | How many services, queues, databases, and external partners exist? | Balance component/integration/system tests; check retries, timeouts, concurrency |
| **Non-functional traits** | What load, latency, security, reliability, and availability are required? | Design load tests, threat scenarios, resilience, accessibility tests |
| **Usage environment** | Which devices, browsers, networks, timezones, configs, and regions? | Environment matrix, representative data, network fault injection, timezone checks |
| **Lifecycle and change type** | Prototype, greenfield build, legacy system, or emergency hotfix? | Adjust regression scope, impact checks, and execution timing |
| **Team and tooling** | What skills, access rights, data, and test infrastructure exist? | Choose manual vs. automated, design repeatable tests, curb flakiness |
| **Release constraints** | What deadlines, compliance gates, downtime budgets, and sign-off workflows apply? | Set exit criteria, gap reporting, and risk-mitigation plans |

### 3.1. Intended Use Is the Starting Point

An operation can be "spec-compliant" yet fail the user's task. For instance, a train ticketing app displays departure times accurately in UTC, yet local passengers misread the ticket time and miss their train.

- **Verification:** are the times computed and transmitted by the system compliant with the defined rule?
- **Validation:** does that presentation actually help passengers know when to arrive at the station?
- **Input validation:** are submitted date/time inputs valid in format, range, and timezone?

These three questions are related yet non-interchangeable. Context-based test design must know **what must be proven** from each perspective.

### 3.2. Who Holds Authority to Define Expectations?

Test oracles can come from **approved requirements, acceptance criteria, API contracts, business regulations, operational policies, or independent calculation sources**. To confirm fitness for real needs, add **representative users, domain experts, and real usage evidence**.

If a rule is missing or contradictory, do not guess just to mark a test pass/fail. Log the ambiguity, identify the decision-maker, finalize the requirement version, and update the test case.

## 4. Define Test Objectives Before Picking Techniques

Instead of starting with "Selenium or unit tests?", start with **the decision the test results must support**.

Examples:

| Objective | Testing Question | Required Output |
|---|---|---|
| Reduce double-charge risk | Do retries/timeouts create two transactions for one order? | Test results and post-retry transaction state evidence |
| Verify ticket pricing | Are fees, discounts, and totals accurate? | Boundary test set, independent pricing oracle, reconciliation results |
| Validate booking UX | Can new users search, pick seats, pay, and view tickets successfully? | Task observations and usability findings |
| Assess load responsiveness | At expected load, are p95 latency and error rates within thresholds? | Measurement method, config, and performance report |
| Inform release decision | Which critical risks have been checked and which remain open? | Traceability matrix, open defects, residual risks |

A good **test objective** specifies **the target, risk or requirement, evaluation conditions, and evidence type**. "Test the whole system" is too broad; "verify one seat cannot be successfully paid for by two customers under concurrent load" is concrete and guides technique selection.

## 5. Eight-Step Process for Context-Driven Test Design

### Step 1 – Understand Users, Tasks, and System Boundaries

Map primary user journeys and identify users with differing behaviors: new customers, returning customers, support staff, weak-network users, or assistive-technology users.

For ticketing: search trip → select seat → hold seat → pay → receive ticket → modify/cancel. Each step has distinct data, state, and side effects. Record which system owns each step and which services it depends on.

### Step 2 – Clarify Requirements and Acceptance Criteria

For each rule, ask:

- What are the inputs and preconditions?
- What are the expected states and outputs?
- Where are the boundaries for time, values, permissions, and applicability?
- Which requirements are legally or contractually mandatory?
- Are there real-world usage contexts not fully described in the requirements?

Use **requirements review or static testing** to catch ambiguities before coding and before writing large suites.

### Step 3 – Identify and Prioritize Risks

List potential failure events, affected parties, impact severity, likelihood, and detectability. Teams can use relative rating scales for discussion. Do not mistake priority scores for evidenced quantitative probabilities.

Higher risks generally demand **earlier checking, multiple layers of evidence, or additional mitigations**. Regulated requirements must still be verified even if the team's subjective risk score is low.

### Step 4 – Translate Risks/Requirements into Test Conditions

A **test condition** is a testable item or property, e.g., "seat hold expires at the exact 10-minute mark," "no double-selling one seat," or "no leaking another user's ticket details."

From there, write test cases containing **ID, preconditions, data, steps, expected, environment, priority, and actual results upon execution**.

### Step 5 – Select Techniques and Test Levels

Combine **equivalence partitioning**, **boundary values**, **decision tables**, **state transitions**, **experience-based/exploratory testing**, and specialized methods like concurrency, security, and performance testing. Choose appropriate levels to observe each failure mode: component, integration, system, or acceptance.

### Step 6 – Prepare Representative Data and Environments

Check build version, config, seed data, accounts/permissions, clock sources, dependency states, and measurement tools. Concurrency bugs need an environment capable of simultaneous requests; timezone bugs need controllable clocks/timestamps; performance needs representative load and infrastructure.

### Step 7 – Decide Automated vs. Manual Execution

Automate checks that are **repeatable, have clear oracles, are stable, and carry high regression impact**. Use manual/exploratory testing when **observation, forming new hypotheses, judging UX, or evaluating hard-to-assert behaviors** is required. Both work together.

### Step 8 – Execute, Record Evidence, and Adapt Strategy

Record pass/fail/blocked/not run outcomes, defects, covered requirements, and residual risks. When new defects arise, specs shift, or target users differ from expectations, **update the plan** rather than blindly finishing an obsolete test checklist.

## 6. Running Scenario: Designing Tests for a Train-Ticketing Platform

Suppose a new product lets customers choose seats, hold seats, pay, and receive e-tickets. The project includes **web/mobile apps**, a **seat inventory service**, a **payment service**, and a **ticket-delivery service**. The parameters below are **lesson assumptions** to establish concrete oracles; a real project must confirm them with authorized stakeholders.

### 6.1. Illustrative Specification

| ID | Hypothetical Requirement | Meaning for Users and Risk |
|---|---|---|
| **R-01** | After a successful hold, the seat belongs to one booking for **10 minutes**; when current time ≥ hold expiration, an unpaid booking loses confirmation rights | Gives customers time to pay; prevents indefinite seat hoarding |
| **R-02** | The same seat on the same train trip cannot be confirmed sold to more than one booking | Prevents double-booking and disputes |
| **R-03** | Retrying the same payment operation with the same idempotency key creates no extra charge or extra ticket; response rules follow contract | Prevents double-charging users on weak networks |
| **R-04** | Ticket price 450,000 VND; service fee 20,000 VND; valid promo SAVE10 takes 10% off **ticket price**, capped at 30,000 VND; total = ticket − discount + fee | Ensures displayed, charged, and persisted prices match |
| **R-05** | Users may view only tickets belonging to their own account, except explicitly defined authorized roles | Protects passenger privacy |
| **R-06** | At 100 trip-search requests/sec for 10 minutes on the agreed performance environment, **p95 response latency ≤ 2 seconds**, error rate within approved limits | Users get fast enough search results |
| **R-07** | Departure timestamps must carry an explicit timezone and display in the local timezone agreed with the user | Reduces risk of missed trains |
| **PV-01** | New customers, including mobile users on weak connections within target scope, can complete ticket purchase and understand price, seat, and departure time | Real-world usage need: product validation goal |

R-01 through R-07 are requirements for **verification**. PV-01 is a **product validation** goal requiring user observation and task outcomes. Values here are illustrative only and should not be assumed as standard across all rail operators.

### 6.2. Seat Hold State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Held: Hold succeeds
    Held --> Confirmed: Valid payment before expiration
    Held --> Expired: Reached expiration without confirmation
    Held --> Released: Customer cancels hold
    Expired --> Available: Return to inventory
    Released --> Available: Return to inventory
    Confirmed --> [*]
~~~

To test this properly, clarify **when the system considers payment complete**, how it coordinates with the payment provider, and how callbacks arriving after hold expiration are handled. This diagram is a simplified model; a real system may require **PaymentPending**, **RefundPending**, and compensating transactions. When the model cannot determine an outcome, clarify before locking expected results.

### 6.3. Illustrative Risk Analysis

Using scales for **Impact (I)** and **Likelihood (L)** from 1 (low) to 5 (high), **Score = I × L** serves purely for discussion and relative ranking, **not exact probability or prediction**.

| Risk | I | L | Score | Priority Testing Direction |
|---|---|---:|---:|---|
| Double-booking a seat when two customers book concurrently | 5 | 4 | **20** | Integration and concurrency tests, data constraint checks |
| Hold fails to expire or expires at wrong time | 4 | 4 | **16** | Time boundary values, state-transition testing |
| Duplicate charge after timeout/retry | 5 | 3 | **15** | Idempotency, network fault injection, verify actual transaction counts |
| Ticket info leaked due to missing authorization check | 5 | 3 | **15** | Authorization tests, negative tests, contract checks |
| Miscomputed total price with promotion | 5 | 3 | **15** | Unit/integration, partitioning, boundary values, reconciliation |
| Slow trip search at peak hours | 3 | 3 | **9** | Performance testing under defined load and environment |
| Misaligned decorative label | 2 | 2 | **4** | Visual/usability check within appropriate scope |

This table is a learning assumption. Different incident histories, real frequencies, contracts, or regulations can shift priorities. Security and monetary loss risks always warrant impact scrutiny even if hard to trigger.

## 7. From Risks to Test Conditions and Test Cases

### 7.1. Boundary Cases: 10-Minute Seat Hold

To test R-01, define the clock standard as **UTC**, the hold start timestamp, and behavior at **the exact expiration instant**. For example:

- Seat held successfully at **2027-06-01T10:00:00Z**.
- Hold expires at **2027-06-01T10:10:00Z**.
- System permits confirmation when current time is **strictly less than** expiration; at exact expiration, confirmation is rejected.

| Test ID | Confirmation Attempt Time | Expected Result | Purpose |
|---|---|---|---|
| **TC-01** | 10:09:59Z | Allow confirmation if all other conditions hold | Before boundary |
| **TC-02** | **10:10:00Z** | Reject expired hold confirmation | Exact boundary |
| **TC-03** | 10:10:01Z | Reject confirmation | After boundary |
| **TC-04** | Customer cancels hold before 10:10:00Z | Seat returns to available state per spec | State transition |
| **TC-05** | No payment attempted; wait until expiration | Seat is released per agreed operational rules | Prevent indefinite hold |

These cases need **clock control or time simulation** to prevent flakiness. If payment is asynchronous, TC-01 alone cannot determine final outcome; add completion/callback timing and mid-payment expiration rules.

### 7.2. Unit Test Code Example for Time and Pricing Rules

~~~python
from datetime import datetime, timedelta, timezone


def con_hieu_luc(now: datetime, held_at: datetime) -> bool:
    """Accepts timezone-aware timestamps only; expires at exact 10-minute mark."""
    if now.tzinfo is None or held_at.tzinfo is None:
        raise ValueError("Timezone-aware timestamp required")
    if now.utcoffset() is None or held_at.utcoffset() is None:
        raise ValueError("Timezone must have a defined offset")
    return now < held_at + timedelta(minutes=10)


def tong_tien(gia_ve: int, phi_dich_vu: int, ma_hop_le: bool) -> int:
    """Amounts are non-negative integer VND per preconditions."""
    giam = min(gia_ve * 10 // 100, 30_000) if ma_hop_le else 0
    return gia_ve - giam + phi_dich_vu


HELD_AT = datetime(2027, 6, 1, 10, 0, 0, tzinfo=timezone.utc)


def test_giu_ghe_truoc_han():
    assert con_hieu_luc(HELD_AT + timedelta(minutes=9, seconds=59),
                        HELD_AT)


def test_giu_ghe_tai_dung_han():
    assert not con_hieu_luc(HELD_AT + timedelta(minutes=10), HELD_AT)


def test_giu_ghe_sau_han():
    assert not con_hieu_luc(HELD_AT + timedelta(minutes=10, seconds=1),
                           HELD_AT)


def test_gia_ve_ma_hop_le():
    assert tong_tien(450_000, 20_000, True) == 440_000


def test_gia_ve_khong_ma():
    assert tong_tien(450_000, 20_000, False) == 470_000
~~~

Pricing explanation: 10% of 450,000 VND is 45,000 VND, but the discount cap is 30,000 VND, so **450,000 − 30,000 + 20,000 = 440,000 VND**.

The code illustrates **pure logic** per spec. It **does not test** databases, concurrent seat holds, permissions, promo validation, payment callbacks, or timeout behavior. Those must be checked at their proper levels.

### 7.3. Concurrency Testing: Preventing Double-Booking

Testing R-02 requires **at least two independent accounts**, choosing the same seat on the same trip, sending requests nearly simultaneously. Unit testing an "is seat available" function is insufficient because two requests can both read "available" before either writes.

An integration test scenario can read:

~~~gherkin
Feature: Prevent double-booking a seat

  Scenario: Two customers confirm the same seat nearly simultaneously
    Given seat A12 on trip T100 is not confirmed sold
    And two customers have valid sessions
    When both customers send seat confirmation requests concurrently
    Then at most one booking is recorded successfully for seat A12
    And there are never two valid tickets for the same seat and trip
    And the remaining request receives a response conforming to the agreed contract
~~~

Verify not just HTTP status codes, but **persistent state in the system**: confirmed booking count, issued tickets, and related transactions. Controlled concurrent load, synchronized start barriers, and repeated runs may be needed to surface race conditions. **Finding no errors in a few runs does not prove the system has no race conditions.**

### 7.4. Retry Testing: Preventing Double Charges

A test for R-03 can follow:

1. Create a valid booking and idempotency key **K-123**.
2. Send payment command for the booking, simulating a lost response or client timeout.
3. Resend **the exact same business request and key K-123**.
4. Verify order status, successful charge count, and issued tickets match contract; **never charge or issue tickets twice**.
5. Retry with a different key per policy to ensure the system does not collapse distinct transactions into one.

For strong evidence, inspect both the payment service (or controlled sandbox with clear transaction records) and final business state. A test can fail if the design returns a valid response while writing duplicate transactions in the database.

### 7.5. Security, Time, and Performance Testing in Context

| Test Condition | Method | Contextual Specifics |
|---|---|---|
| User B cannot view User A's ticket | Dual-account API authorization test | Do not use two tokens sharing an admin/permitted role; verify no private data leaks |
| Departure time displays properly | Timestamp and UI testing | Agree on display timezone; test users across regions |
| P95 latency ≤ 2 seconds | Load testing | 100 search requests/sec for 10 min, measurement env and dataset logged; conclude only with enough samples and error data |
| Weak-network user completes purchase | UX trial and network fault testing | Throttle bandwidth, drop/jitter connections, retry, confirm user understands payment status |

For any load run, report **actual throughput, latency distribution, error rate, machine resources, environment, data source, and load-generation method**. Measuring p95 in a small staging setup does not automatically prove production peak capacity.

## 8. Selecting Techniques by the Question to Answer

| Technique | When to Use | Ticketing Example | Limitation |
|---|---|---|---|
| **Equivalence partitioning** | Inputs group into similar-behavior classes | Valid/invalid promo code, available/unavailable seat | Easy to miss values right on boundaries |
| **Boundary values** | Rules have time, money, length, or count thresholds | 9:59, 10:00, 10:01 at hold expiration | Boundaries alone do not cover multi-factor interactions |
| **Decision tables** | Multiple combined conditions drive outcomes | Valid code × seat available × payment state | Combinations grow large; select by risk |
| **State transitions** | Behavior depends on history/state | Available → Held → Confirmed/Expired/Released | Requires accurate, complete state model |
| **Static testing / reviews** | Want early detection in requirements/design/code | Review idempotency, atomic transactions, expiration rules | Does not prove full runtime behavior |
| **Exploratory testing** | Need to uncover anomalies outside scripted cases | Abandon mid-payment, back/refresh, switch devices | Hard to repeat without notes/session charters |
| **Concurrency / fault tolerance** | Contention, retries, timeouts, queues exist | Two users grab one seat, duplicate payment callbacks | Hard to reproduce; must check final state |
| **Non-functional testing** | Need performance, security, usability evidence | Load test, authorization, weak-network UX | Simulated environments may not match full reality |

Do not pick a technique just because it is "trending" or convenient in a tool. Pick based on **the failure mechanism to detect** and the evidence needed.

## 9. Test Levels and How They Coordinate

No single test level can replace all others.

| Level | Target | Example Purpose | Strengths | What Is Missing |
|---|---|---|---|---|
| **Component/Unit** | Functions, classes, small modules | Pricing math, expiration conditions | Fast, pinpoint fault isolation | Misses real cross-component interactions |
| **Integration** | Inter-component communication and state | Inventory ↔ booking ↔ payment; retries and transactions | Exposes contract, sync, and data bugs | Does not prove end-to-end UX |
| **System** | Complete product in a defined environment | Choose seat → pay → receive ticket | Verifies integrated journeys | Slower, harder to isolate, env-dependent |
| **Acceptance** | Conformance to acceptance criteria and business purpose | Ops staff/representative users walk through booking | Evidence of fitness for intended use | Does not replace deep technical, security, and load tests |

Many teams use the **test pyramid** to illustrate having many fast, stable tests at lower levels and fewer UI end-to-end tests. This is a **reference guideline**, not a rigid percentage mandate. In systems with heavy dependencies and concurrency, integration tests may take substantial effort; in UX-driven products, sufficient capacity must go to usability and acceptance.

### 9.1. Static Testing Complements Dynamic Testing

Before running code, teams can review:

- Does R-01 clearly define behavior **at the exact expiration second**?
- Does R-03 specify idempotency keys, TTL, and duplicate-request return values?
- Does the design enforce seat uniqueness at the database/transaction layer?
- Are timezone display rules clear for multi-region users?

Catching gaps early prevents human **errors** from becoming **defects** in code or configuration. At runtime, defects surface as **failures** when triggered. Both static and dynamic testing illuminate risk, providing distinct types of evidence.

## 10. Manual vs. Automated Testing

The core question is not "which is better," but **what needs observing, how often it repeats, how clearly expectations can be specified, and maintenance cost**.

| Characteristic | Usually Fits Automation | Usually Needs Direct Human Involvement |
|---|---|---|
| Expected outcome | Clear, stable assertions | Subjective judgment, usability, clarity |
| Frequency | Every commit, build, or regression cycle | Exploring new features, moderated user sessions |
| Reproducibility | Controllable data, time, and state | Novel, unmodeled abnormal situations |
| Cost | High return across repeats, reasonable upkeep | Automated tests too brittle or oracle unclear |
| Example | Ticket price, hold expiry, API contract, rule-based auth | Do new users understand departure times and payment errors? |

**Automation does not equal thorough testing.** Scripts can stay green while checking the wrong thing; UI tests can fail from dirty data; exploratory testing finds failure classes never previously imagined.

Suggested strategy for the ticketing example:

- Automate unit tests for pricing formulas and time boundaries.
- Automate integration tests for seat state and idempotency using isolated data.
- Maintain representative system/end-to-end journeys to catch integration faults.
- Run risk-focused exploratory sessions for scenarios like network loss mid-payment or session changes.
- Run task trials with target users to validate they grasp pricing, seats, times, and ticket status.

This typically requires developers, testers, product, operations, and security collaborating; quality responsibility does not belong solely to a "QA" title.

## 11. Data and Environments: Where Context Becomes Concrete Tests

### 11.1. Designing Purposeful Datasets

| Data Group | Example | What It Aims to Catch |
|---|---|---|
| Typical valid | Available seat, valid code, authorized user | Main booking flow |
| Boundary values | Hold expiration before/at/after 10 minutes | Wrong time comparison operators |
| Invalid | Non-existent seat, expired code, wrong types | Input validation and error responses |
| Stateful | Held/confirmed/expired seats; pending/paid/failed payment | Illegal state transitions |
| Concurrent | Two customers selecting same seat simultaneously | Race conditions and data constraints |
| Integration faults | Payment timeout, duplicate callback, slow ticket service | Retries, idempotency, recovery |
| Authorization | Customer A's token accessing Customer B's ticket | Information leakage and missing auth checks |
| Localization | Multiple timezones, DST transitions if applicable | Misinterpreted/misdisplayed times |

**Test data needs provenance and lifecycle management:** creation, pre-test state, reset rules, run isolation, and lifespan. Do not copy real payment data or passenger PII into test environments without proper safeguards and authorization. Prefer compliant synthetic or anonymized data.

### 11.2. When Is an Environment Representative Enough?

Component tests can use fake clocks and stubs for speed and clear diagnosis. Yet real idempotency tests must traverse service boundaries and transaction states; performance tests need infrastructure, configuration, data, and load profiles matching the measurement target.

For each result, record:

1. Code/build version, feature flags, and key configurations.
2. Environment type: local, CI, integration, staging, or production monitoring.
3. Test data, record volume, setup/reset method.
4. Dependent service versions, stub/sandbox vs. real services.
5. Time, timezone, device, OS, browser, and network conditions where relevant.
6. Tools/versions and how logs, metrics, and traces were collected.

A bug appearing only in production may stem from load, permissions, devices, data, or configs differing from staging. Never assume "passed locally means it must pass everywhere."

### 11.3. Independent Oracles and Faults in the Test Itself

Expected results **must not be derived from the product function under test**. For pricing, the oracle is the calculation from approved rules. For expiration, the oracle is the defined time relation. For access control, the oracle is the approved role/permission matrix.

When an automated test reports **failed**, distinguish:

- **Product failure:** actual fails to meet requirements under test conditions.
- **Test artifact defect:** wrong expected value, bad data, buggy script, or improper assertion.
- **Environment incident:** unavailable dependency, expired test credentials, or unexpectedly altered shared data.

Investigate before assigning cause; log **expected, actual, environment, and reproducible evidence**.

## 12. Traceability Matrix and Risk-Based Coverage Assessment

A team can keep a simple template:

| Requirement/Risk | Verification or Validation Activity | Level / Method | Example Status |
|---|---|---|---|
| R-01: 10-minute seat hold | TC-01…TC-05 and time-rule review | Unit, integration, state transition | Not executed |
| R-02: no double-booking | TC-06: two customers race for same seat, check final state | Integration/concurrency | Not executed |
| R-03: no double-charge on retry | TC-07: timeout then resend same key | Integration/system | Not executed |
| R-04: accurate pricing | Pricing-oracle unit tests, quote API tests | Component/integration | Not executed |
| R-05: protect other users' tickets | Dual-account authorization test | API/security | Not executed |
| R-06: trip-search performance | 100 req/sec for 10 min, measure p95 | Performance | Not executed |
| R-07: departure times | Check timestamps, UI, notifications across timezones | Integration/system | Not executed |
| PV-01: users complete purchase | Task observation with target users, weak network | Validation/usability | Not executed |

**The statuses above illustrate a plan**, not actual test execution results. For real reporting, add test run ID, build, date, expected, actual, defects, and reviewer.

### 12.1. Why No Single Metric Suffices

| Metric | What It Shows | What It Does Not Show |
|---|---|---|
| **Test case count** | Suite size | Whether key risks are tested properly |
| **Test pass rate** | Share of run cases that passed in a defined set | Does not prove defects are absent in untested areas |
| **Code coverage** | Portion of code executed per tool measurement | Does not prove assertions are right or real scenarios are sufficient |
| **Requirement coverage** | Linkage between requirements and tests/reviews | Does not prove every branch/risk inside each requirement was checked |
| **Risk coverage** | Which high-priority risks have tests and evidence | Still depends on data, environment, and oracle reliability |
| **Defect leakage** | Issues caught late or post-release per team definition | Influenced by logging practices and actual usage |

For example, **200 passing tests** without payment retry or concurrent booking tests is weak evidence for a high-transaction-risk ticketing system. Conversely, an incomplete cosmetic label test does not carry the same weight as duplicate charges. Report **the significance of untested areas**.

### 12.2. Release Decision Gates

A release criteria checklist might include:

- Requirements involving money, seats, and access control are verified with appropriate evidence.
- No high-priority cases remain failed/blocked without mitigation or risk acceptance by an authorized owner.
- Test/review outcomes tie directly to the target build and environment used for the decision.
- Monitoring, rollback, and incident-response plans exist at release.
- Untested limitations are documented with consequences, owners, and disposition decisions.

These are **illustrative criteria**, tailored to project reality and obligations. "Zero bugs" is an absolute overstatement; testing reduces uncertainty and informs decisions rather than proving all cases are bug-free.

## 13. When Context Changes, the Plan Must Change

Compare three situations on **the same ticketing system**:

### 13.1. Proof-of-Concept Prototype with 15 Customers

The primary goal is verifying whether customers understand searching trips, choosing seats, and reading ticket info. Prioritize prototypes, usability sessions, journey exploratory testing, and essential technical tests to avoid data hazards. If the prototype connects to real payments, core transaction controls remain mandatory despite small trial scale.

### 13.2. Peak-Season Ticket Launch

Load spikes and many customers compete for the same seats. Increase concurrency testing, performance testing, timeout recovery, queuing, rate limiting, and transaction monitoring; data must mirror peak scale. Pricing accuracy tests still run, yet alone cannot authorize release.

### 13.3. Urgent Hotfix for Time-Display Bug

Focus on change impact: timezone conversion in API/UI, notifications, already-issued tickets, other areas sharing the time utility, and key regression. Lengthy exploratory suites may be unnecessary if release criteria allow targeted scoping, yet never ignore missed-train risk or mandatory requirements.

**Invariants around safety, authorization, money, and compliance** remain active across strategy shifts. Context-driven design adjusts depth and order to match new risks without silently dropping requirements.

## 14. Mistakes When Applying This Principle

| Misconception | Problem | Correction |
|---|---|---|
| "Every project needs strictly 70% unit, 20% integration, 10% UI tests" | Fixed ratios ignore architecture and risk | Choose evidence layers by where bugs happen and diagnosis cost |
| "MVPs don't need security or billing checks" | Small scale does not make bug impact zero | Identify high-risk data/flows and apply mandatory controls |
| "Once we have specs, just test specs—no need to understand users" | Can match specs perfectly while failing real needs | Combine verification with real-task validation |
| "Running lots of tests means good coverage" | May repeat low-value data | Align with risks, states, boundaries, and failure observability |
| "Automation beats everything" | Bad oracles and brittle tests still produce false greens/reds | Automate repeatable checks; use exploratory for unknowns |
| "Staging passed means production is definitely fine" | Data, load, and configs may differ | State environment limits and monitor post-release |
| "Hard to reproduce means low impact" | A rare bug can still lose money or leak data | Evaluate impact, trigger conditions, and controllability |
| "Context-dependent means test whatever you feel like" | Lacks traceability and decision evidence | Document goals, assumptions, priorities, results, and limits |

## 15. Practice Exercises

### Exercise 1 – Comparing Two Contexts

A team builds (A) a button saving personal search filters and (B) a button confirming a bank transfer. Either button could be clicked twice within 1 second.

**Task:** For each product, state one high risk, one suitable technique, and one piece of evidence to preserve.

**Hint:** For (A), verify saving the right config without unintended duplicates and clear UI feedback; unit/UI tests and exploratory testing work well. For (B), duplicate-transfer risk demands testing idempotency, transaction state, and reconciliation via integration/system tests with retries and concurrency. Both contexts share the same physical click yet carry vastly different risks.

### Exercise 2 – Finding Hold-Expiration Boundaries

A seat is held at **10:00:00Z** and expires after exactly 10 minutes. The spec states confirmation is disallowed **at exact expiration**.

**Determine expected outcomes** for confirmation attempts at 10:09:59Z, 10:10:00Z, and 10:10:01Z.

**Answer:** Before expiration is valid if other conditions hold; at and after expiration are both rejected. In dynamic testing, control the clock so outcomes do not depend on execution speed.

### Exercise 3 – From Risk to Test

Suppose users sometimes lose network connectivity right after clicking "Pay." Write a test case for retry handling.

**Suggested Solution:**

| Component | Description |
|---|---|
| Goal | One booking is not charged or issued duplicate tickets when client retries |
| Preconditions | Valid booking; idempotency key K; payment service has verifiable transaction records |
| Action | Send payment with K, simulate lost response, resend exact request with K |
| Expected | At most one valid charge and one ticket per contract; duplicate request gets valid rule-compliant result |
| Evidence | Request/response, masked transaction ID, order status, and ticket count |
| Type / Level | Integration/system, fault-injection and idempotency testing |

### Exercise 4 – Distinguishing Verification and Validation

The specification states tickets show date/time in UTC, and the software displays it accurately. However, many passengers in Vietnam misread departure times and arrive late at the station.

**Question:** How can verification and validation results diverge?

**Hint:** Verification of UTC conversion/display per spec can pass, while validation of passengers understanding and using the information fails. Evaluate real users and adjust requirements, timezone presentation, or notices to fit intended use.

### Exercise 5 – Allocating Limited Testing Time

You have one day before release. Remaining tasks: (1) retest duplicate-charge fix after payment changes; (2) test decorative UI label; (3) test two users racing for one seat; (4) check permission to view another user's ticket; (5) run exploratory booking on weak network.

**Order by risk** and explain what could change that order.

**Sample Answer:** prioritize (1), (3), (4) because they impact money, seats, and privacy; next (5) for UX/payment failure risks; (2) last if purely cosmetic. Ordering among (1)/(3)/(4) depends on change size, existing evidence, and incident data. If a regulation mandates a specific check, compliance dictates priority.

### Exercise 6 – Identifying Missing Report Details

A report reads: "500 test cases passed, 85% coverage, system ready."

**What must be asked before accepting this?**

**Hint:** What does coverage measure? Are any transaction/concurrency/security risks untested? Which build, data, and environment were tested? How many tests were skipped/blocked? Are oracles trustworthy? Are severe defects open? Did target users test realistic journeys? Who accepts residual risks?

## 16. Checklist for a New Feature

- [ ] Described **who uses it**, **what for**, plus device, network, environment, and permission conditions.
- [ ] Identified business rules, system dependencies, sensitive data, and failure impacts.
- [ ] Confirmed sources for key requirements, acceptance criteria, and test oracles.
- [ ] Built a risk table, priorities, and scope-selection rationale.
- [ ] Translated requirements/risks into test conditions, data, and clear-expected test cases.
- [ ] Picked techniques matching failure modes: boundaries, equivalence classes, state, concurrency, security, load, etc.
- [ ] Balanced component, integration, system, and acceptance without relying on one level.
- [ ] Automated repeatable checks with stable oracles; left room for exploratory and user validation.
- [ ] Environments and data are representative; clocks, configs, dependencies, permissions, and reset mechanisms are controlled.
- [ ] Reported actual/expected, evidence, defects, and coverage per key risk.
- [ ] Clearly recorded **pass/fail/blocked/not run**, untested gaps, and inference limits.
- [ ] Authorized stakeholder owns decisions on residual risks, mitigations, and post-release monitoring.

## 17. Key Takeaways

**Testing depends on context and intended use** because product value, failure hazards, and operating conditions differ. Both a favorites button and a payment button can be "clicked," yet the quality evidence required is completely different.

To design useful tests, start with **users and goals**, identify **requirements and risks**, then pick **techniques, levels, data, environments, and manual/automated methods** that prove what matters most. Link every test to **evidence and risk reduction**; when context shifts, adapt the strategy accordingly.

A valuable testing conclusion answers: **"What did we test, under what conditions, by what methods, with what results, and which risks still remain?"** That is the foundation of purposeful, traceable testing that serves real software use.
