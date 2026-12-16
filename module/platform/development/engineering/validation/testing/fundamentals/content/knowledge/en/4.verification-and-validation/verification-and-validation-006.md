# Relationship Between Acceptance Testing and Validation Goals

## 1. A Product Passing Tests Can Still Fail User Acceptance

A team builds a motorbike maintenance booking app. Per written requirements, users can select a service, pick an available slot, enter contact details, and tap **Confirm Booking**. The team writes tests for every step and all cases pass. Yet when real customers use the app, many abandon because they do not know whether their booking is confirmed or merely awaiting a call back from the shop; others fail to spot the shop address on mobile screens.

The system may satisfy what was **specified**, yet still fail to help users finish their job the way they expect. That is why we must distinguish:

- **Verification:** does the product or a work output meet the requirements/specifications applied to it?
- **Validation:** is the product fit for its intended use, user needs, and stakeholder needs in the expected context?
- **Acceptance testing:** testing conducted to provide evidence for an authorized party to decide whether to accept a product, feature, or system part against agreed criteria.

**Acceptance testing is an important evidence source for validation, but it is not all of validation.** An acceptance test suite only confirms the conditions and criteria it actually checks. Conversely, validation can also draw on needs research, user observation, prototype trials, in-context experience evaluation, post-deployment feedback, and other methods.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners have built foundations covering error, defect, and failure; verification/validation; test levels and types; test case design; data/environment setup; manual or automated testing; and risk-based coverage. This lesson belongs to the **Verification and Validation** chapter, focusing on **turning validation goals into acceptance criteria, testing activities, and meaningful evidence for decision-making**.

After this lesson, you can:

1. Clearly distinguish verification, validation, acceptance testing, and user acceptance testing (UAT).
2. Explain when acceptance testing provides useful evidence for validation goals and when it is insufficient.
3. Write verifiable acceptance criteria while exposing assumptions about user needs and usage contexts.
4. Design a UAT plan with suitable participants, tasks, data, environments, oracles, and evaluation criteria.
5. Trace from user goals to requirements, test cases, results, and residual risks.
6. Read PASS/FAIL reports, user feedback, usability metrics, and release acceptance decisions accurately.

## 2. How Verification, Validation, and Acceptance Testing Relate

### 2.1. Three Distinct Questions

| Perspective | Core Question | Source Basis | Example in Booking App |
| --- | --- | --- | --- |
| **Verification** | Was it built right per specified requirements? | Specifications, API contracts, designs, business rules, technical criteria | API rejects an already-booked slot per system rules. |
| **Validation** | Can users achieve their goal in real context? | User needs, goals, business context, usage context, observed results | Customers understand how to book and know for sure where and when to go. |
| **Acceptance testing** | Is there evidence the solution meets conditions agreed by the accepting party? | Acceptance criteria, business journeys, realistic scenarios, operational or contractual criteria | Shop owner checks booking, rescheduling, notifications, and no double-booking before agreeing to launch. |

Executing acceptance tests **can** support both verification and validation. If tests merely walk through every condition in a requirements document, they mostly demonstrate conformance to that document. If acceptance criteria reflect real tasks, representative users join in a suitable context, and outcomes include task completion, the tests carry clear validation value.

Do not assume verification is “done only by developers” and validation is “done only by customers.” Engineering, QA, business, and users can participate at various times. The primary distinction lies in **purpose and evidence type**, not job titles.

### 2.2. Diagrammatic Relationship Structure

~~~mermaid
flowchart TD
    A["User needs and goals"] --> B["Validation goals"]
    B --> C["Success criteria in usage context"]
    C --> D["Requirements and acceptance criteria"]
    D --> E["Acceptance test design"]
    E --> F["Execution: UAT, business, ops, contractual..."]
    F --> G["Evidence: results, observations, metrics, feedback"]
    G --> H{"Sufficient basis for acceptance?"}
    H -->|No| I["Clarify needs, fix product, or add tests"]
    I --> B
    H -->|Conditional or yes| J["Acceptance decision, limits, residual risks"]
    K["Technical verification: unit, integration, system, reviews..."] --> G
~~~

Arrows depict a feedback loop, not a rigid waterfall requiring every project to step sequentially through them. Needs can be discovered and refined continuously. Most importantly, **never detach acceptance criteria from why users need the feature**.

### 2.3. Lesson from a Well-Written Yet Insufficient Criterion

Suppose an initial requirement reads:

> "After tapping the book button, the API returns a booking ID and status \`PENDING\`."

A test can PASS when the API returns HTTP 201 and \`PENDING\`. Yet customers do not know whether their slot is reserved. The validation question is: **“After this action, does the customer have enough info to head to the shop or decide to wait for confirmation?”**

Without defining what \`PENDING\` means, notification wording, confirmation timing, and contact channels, the API response fails to solve the need. The fix is not merely adding assertions: the team must clarify **business and experience requirements**, then design matching acceptance tests.

## 3. What Is Acceptance Testing, Who Participates, and Where Does It Fit?

**Acceptance testing** is a test level aimed at providing information to assess system readiness and acceptability against defined criteria. It often focuses on behaviors and outcomes users or organizations care about, though it can cover operational and compliance conditions too.

### 3.1. Common Forms

| Form | Primary Interested Party | Question to Prove | Example |
| --- | --- | --- | --- |
| **User Acceptance Testing (UAT)** | Representative users or their business proxies | Can real tasks be completed accurately, clearly, and usefully? | Customers book/reschedule/cancel on mobile; staff view and process bookings. |
| **Business acceptance testing** | Product owner, business unit, process owners | Does the business flow meet agreed policies, goals, and exceptions? | Never overbook service capacity; collect booking deposits accurately. |
| **Operational acceptance testing (OAT)** | Operations, SRE, support, security where relevant | Can the system be operated, monitored, recovered, handed over, and supported as required? | SMS failure alerts, backups, recovery, monitoring unsynced bookings. |
| **Contractual / regulatory acceptance testing** | Client, compliance control, authorized bodies | Are contractual conditions or applicable mandatory requirements met? | Verify handover clauses and defined data-protection obligations. |
| **Alpha / beta testing** | Selected user groups, near or external to dev team | Used in near-real conditions, what shortcomings surface? | Real customers try beta; capture confusion and unforeseen bugs. |

Names and boundaries vary across organizations. **UAT is not synonymous with all acceptance testing**, and **beta testing alone is not automatically sufficient to sign off handover**. Define targets, responsibilities, criteria, and decisions explicitly.

### 3.2. Acceptance Testing Need Not Wait Until Project End

In phased delivery, acceptance tests can run before each release. In iterative development, teams can craft acceptance criteria during user story refinement, write behavioral examples before coding, and confirm incrementally as parts are built. Acceptance tests can be automated at API or UI level, run manually in UAT sessions, or combined.

For example, an automated \`Given–When–Then\` scenario can be an acceptance test if it validates an agreed business rule. However, it **cannot fully replace** observing real users finish tasks when validation goals involve usability, trust, and UI clarity.

## 4. Validation Goals Must Describe Value in Usage Context

To steer acceptance tests rightly, first answer three sets of questions:

1. **Who uses it?** New customers, repeat customers, shop staff, administrators, support agents; each group has different permissions, skills, and goals.
2. **What do they need to finish?** Reliable booking, rescheduling when busy, knowing when the shop takes the bike, managing shift workloads.
3. **Under what conditions does it count as success?** Small phone screens, unstable cellular data, last remaining slot, customers booking at night, staff handling peak hours.

A validation goal is often written as:

> **[User group]** can **[complete a meaningful task]** in **[usage context]** meeting **[observable success criteria]**.

Illustrative example:

> “First-time customers booking motorbike service on a phone can pick a service and slot, submit a request, and understand confirmation status plus shop address without needing staff explanation.”

This is a goal with real usage meaning. It must be made concrete via measurable criteria such as task completion rate, help requests, ability to recall time/address, completion duration, or confusion levels. Exact thresholds are **grounded product decisions**, not universal “standard” numbers.

### 4.1. Separating Technical Outputs from User Value

| Observed Technical Result | What Validation Must Still Ask |
| --- | --- |
| Booking API returns 201 | Does the customer know whether booking is confirmed or pending? |
| SMS notification sends successfully | Is the message clear, timely, reaching the right person, and actionable? |
| Form passes schema validation | Do newcomers understand what to enter and how to fix input errors? |
| No two bookings collide on a slot | Can the shop actually coordinate real capacity and timing? |
| Page loads in 2 seconds on reference env | On target users' typical devices and networks, is the experience acceptable? |

A product can **meet written requirements yet fail on value** if initial requirements poorly reflected needs. When discovered, changes may be needed at the goal, design, or process level—not necessarily “fixing a bug” against current specs.

### 4.2. Defining Test Oracles for Validation

A **test oracle** is the basis for judging outcomes. For “never double-book a slot”, the oracle can be a data invariant and business policy. For “users understand booking status”, the oracle must translate into a **behavioral measure**: participants state the time, address, and status afterward in their own words without hints.

For experience metrics, define measurement upfront before UAT: tasks, start/stop points, completion definitions, allowed assistance, and quantitative/qualitative data. Asking solely “Did you find it easy to use?” yields weak evidence without observing real tasks.

## 5. End-to-End Example: Motorbike Maintenance Booking App

Suppose a product has two roles:

- **Customer:** find shops, pick services and times, book, view status, reschedule or cancel per policy.
- **Shop staff:** view daily schedules, confirm or suggest other times, manage open slots.

The rules and numbers below are **illustrative learning specs**, not standards for every app:

1. Each slot holds **2 motorbikes**. No more than 2 bookings may be confirmed for the same shop and slot.
2. When a customer submits, the system returns \`PENDING\`; only after staff confirmation does it become \`CONFIRMED\`.
3. Customers must see current status, shop address, and chosen time; while unconfirmed, the UI must explicitly state the booking is **not yet guaranteed**.
4. Bookings can be canceled at least **2 hours** prior; at exactly 2 hours remaining, cancellation is still allowed. Later requires contacting the shop.
5. The system sends confirmation notifications; notification failure must not corrupt booking state in the DB.
6. Unauthenticated users cannot view private booking details of other customers.
7. An illustrative UAT session uses representative users, smartphones, and defined accessibility settings; the team targets at least **9 of 10** newcomers completing booking independently and stating status accurately afterward.

The 9/10 criterion merely illustrates threshold setting. With a 10-person sample, results serve as an initial evaluation and **cannot reliably extrapolate success rates across all customers**. Estimating population rates or comparing versions requires stronger sampling and statistical design.

### 5.1. From Validation Goals to Acceptance Criteria

| ID | Validation Goal / Need | Testable Acceptance Criteria | Evidence Type |
| --- | --- | --- | --- |
| V-01 | Customers book convenient times without double-booking worries | When a slot has 2 CONFIRMED bookings, the system confirms no third booking | Business rules, system/integration tests |
| V-02 | Customers know whether they must wait for shop confirmation | After submitting PENDING, UI clearly states “not yet confirmed”, shows address, time, and next step | Task-based UAT; observe status explanation |
| V-03 | Customers self-cancel per policy | At 2 hours left, cancellation succeeds; under 2 hours, UI guides contacting shop | Boundary value testing and UAT |
| V-04 | Staff manage schedules without duplicates or lost bookings | On two near-concurrent confirmations for 1 remaining spot, at most one new booking confirms | Concurrent integration tests, DB checks |
| V-05 | Booking state stays consistent when notifications fail | When SMS service temporarily fails, DB keeps accurate status; app shows lookable status | Fault recovery tests, system tests |
| V-06 | Customer data stays protected when viewing bookings | Another account cannot read private bookings by altering IDs | Security/authorization tests |
| V-07 | Newcomers navigate mobile journey independently | In illustrative UAT, at least 9/10 newcomers self-complete and describe status accurately unguided | User observation, behavior checklists, completion metrics |

Note: V-01, V-04, V-05, V-06 are foundational conditions making the product **trustworthy and usable**; V-02, V-03, V-07 more directly measure whether users **understand and achieve goals**. Validation typically needs both groups.

### 5.2. From Acceptance Criteria to Test Cases

| Test ID | Link | Preconditions and Actions | Expected Result |
| --- | --- | --- | --- |
| AT-01 | V-01 | Slot has 0 confirmed; customer books and staff confirms | 1 CONFIRMED booking exists; 1 open spot left |
| AT-02 | V-01 | Slot has 2 CONFIRMED; third customer tries booking/getting confirmed | No third CONFIRMED booking created; appropriate business response |
| AT-03 | V-04 | Slot has 1 spot left; two staff/flows confirm two pending bookings nearly simultaneously | Only 1 new booking CONFIRMED; DB consistent |
| AT-04 | V-02 | New customer submits valid request; system returns PENDING | Shows unconfirmed status, time, address, and next instructions |
| AT-05 | V-03 | Valid booking exactly 2 hours before appointment; customer requests cancel | Canceled per spec; accurate status and notice |
| AT-06 | V-03 | Booking 1 hour 59 minutes before appointment | Direct cancel blocked; guidance to contact shop shown; no unauthorized DB change |
| AT-07 | V-05 | Staff confirms booking while SMS service returns transient error | DB CONFIRMED status remains accurate; notification failure logged/handled per spec |
| AT-08 | V-06 | Log in as account A, request API details for B's booking | Returns none of B's data; response matches authorization contract |
| AT-09 | V-07 | Representative newcomer uses mobile to book end-to-end with no hints | Record completion/non-completion, time, assistance, and status comprehension |
| AT-10 | V-02, V-07 | User is asked “Is your booking guaranteed yet, and what will you do next?” after seeing PENDING | User accurately explains status and next step without relying on facilitator keywords |

Cases AT-01…AT-08 fit partial or full automation given stable oracles. AT-09…AT-10 require user observation/research to verify message comprehension and task completion. There is no reason to run all acceptance tests manually, nor to turn UAT into purely robotic scripts when usability must be measured.

### 5.3. Given–When–Then Behavioral Spec Example

A business criterion can be written in BDD/Gherkin style:

~~~gherkin
Feature: Prevent confirming beyond slot capacity
  As a shop staff member
  I need the system to block confirmations exceeding service capacity
  So customers do not arrive when the shop cannot take more bikes

  Scenario: Reject confirming a third booking when slot has two confirmed
    Given shop A has a 09:00 slot with capacity 2 bikes
    And there are already 2 CONFIRMED bookings in that slot
    And there is 1 new booking in PENDING status
    When staff attempts to confirm the PENDING booking
    Then the system does not confirm the third booking
    And the count of CONFIRMED bookings for the slot remains 2
    And staff sees why confirmation cannot proceed
~~~

This example aligns stakeholders **before coding and testing**. If background conditions like time zones, counting canceled slots, hold durations, or concurrency rules remain unclear, clarify further. A clean scenario does not automatically capture all business rules.

### 5.4. Validation Checks Things Beyond API Data

Suppose AT-04 passes: the UI displays the word **PENDING** per technical spec. Yet 6/10 UAT participants thought PENDING meant “guaranteed spot reserved.” In this case:

- The test matching UI text against spec can PASS.
- The validation goal “customers understand booking status” has evidence of **not being met** in the illustrative study.
- The team must refine messaging, layout, feedback timing, and confirmation flow, then re-test with users.

Never “fix” this by flipping the UAT report label to PASS. This is valuable product insight even if no single line of code violates current specs.

## 6. Designing UAT for Validation Rather Than Feature Demos

UAT can be structured into sessions with tasks drawn from real usage goals. To avoid gathering mere impressions from a demo, prepare carefully:

### Step 1 — Pick Participants Matching the Goal

To validate newcomer self-booking, invite participants resembling target customers, including less tech-savvy users if that segment matters. Internal staff familiar with the app can check business rules well, yet rarely represent first-time customers.

Record recruitment criteria, counts, roles, and sampling limits. Do not automatically generalize from a small convenience sample to everyone.

### Step 2 — Give Realistic Tasks Without Hinting Answers

Example:

> “You want to bring your bike in for an oil change Saturday morning at a nearby shop. Use the app to book a suitable time. When done, tell us where you'll go, when, and if anything else is needed.”

Facilitators must not prompt ahead: “Remember to look at PENDING and wait for confirmation,” as that destroys observing whether the UI communicates on its own.

### Step 3 — Prepare Representative Environment and Data

Define app version, device models, expected network, slot lists, mock accounts, sandbox notifications, and resettable data. For business checks, include low-capacity slots, full slots, canceled bookings, and pending requests. Avoid using real personal info unnecessarily.

### Step 4 — Pre-Set Observation Criteria

Example for booking task:

| Metric / Observation | Recording Method | Meaning |
| --- | --- | --- |
| Task completion | Yes/No; completion defined pre-session | Measures goal achievement |
| Assistance level | Unassisted / minor prompt / direct guidance | Separates independent vs. facilitator-assisted completion |
| Status comprehension | Participant explains in own words if booking is guaranteed | Measures message clarity |
| Execution time | From task start until completion/abandonment | Spots interaction friction; do not blindly equate “fast” with good |
| Errors / backtracks | Record screen and stuck points with proper consent | Pinpoints improvement areas |
| Post-task feedback | Open questions on confusing or untrustworthy points | Adds qualitative reasons; never replaces observation |

**Assisted success** differs from **independent success**. If the target is “9/10 self-complete”, someone needing the facilitator to point out a button does not count as independent.

### Step 5 — Facilitate Consistently and Log Evidence

Keep task order and assistance rules uniform across participants; note network drops, test-env glitches, or unexpected data issues. You can use think-aloud, short post-task interviews, and behavioral observation; provide proper recording/data notices when applicable.

### Step 6 — Analyze Findings by Issue Category

Distinguish **defects against locked requirements**, **requirement gaps**, **usability issues**, **environment conditions**, and **insufficient evidence**. For example, if Confirm fails due to an API error, that is likely a functional defect. If the button works yet users misunderstand “Send Request”, that is a design and validation issue needing work even when functional tests pass.

### Step 7 — Iterate After Changes

When updating copywriting, flows, permissions, statuses, or alerts, retest previously failing cases, run regressions on related behaviors, and gather fresh validation evidence if the goal was improving experience. Never treat UAT as a one-shot “end-of-phase ritual” with no feedback loop.

## 7. How Should Acceptance Criteria Be Written to Aid Validation?

Useful acceptance criteria are **context-aware, observable, verifiable, and linked to needs**. Avoid words like “fast”, “friendly”, “easy to use”, or “safe” without concrete evaluation rules.

| Too-Vague Criterion | How to Make Testable | Link to Validation Goal |
| --- | --- | --- |
| “Booking is easy.” | Booking task for newcomers; define unassisted completion, measure help needed and status comprehension; set research-backed threshold | Newcomers proactively book appointments |
| “System never double-books.” | In same shop/slot with capacity 2, never > 2 CONFIRMED bookings even under two concurrent confirmations | Shop avoids overload; customers avoid wasted trips |
| “Clear notifications.” | Users distinguish PENDING vs. CONFIRMED; state right next step after reading alert | Customers do not arrive at wrong time or assume confirmed |
| “App is fast.” | Define device/network/load and p95 thresholds for key actions; measure error rate | Users do not abandon due to waiting |
| “Data is secure.” | Concrete permission matrix; customer A cannot view/edit B's booking; verify API and responses | Customers trust giving info to the shop |
| “Shop handles SMS outages.” | On SMS timeout, booking state stays consistent; logs/retry workflow available | Staff do not lose track of bookings; customers get informed properly |

Acceptance criteria can be **functional rules**, **non-functional constraints**, or **usage-outcome criteria**. They should be verified with accountable owners. A single criterion rarely suffices to conclude an entire validation goal passed.

### 7.1. Distinguishing Acceptance Criteria, Definition of Done, and Exit Criteria

| Term | Applies To | Example |
| --- | --- | --- |
| **Acceptance criteria** | Behavior/conditions a requirement, story, or capability must satisfy | When a slot is full, no further bookings can be confirmed. |
| **Definition of Done (DoD)** | Shared quality and work standard for an item to count as finished | Code review, relevant tests, documentation, and mandatory checks complete. |
| **Test exit criteria** | Conditions to conclude a test phase/cycle | No open release-blocking defects; untested risks logged and addressed. |
| **Acceptance decision** | Authorized decision on accepting handover / approving deployment | Accepting party approves releasing version X with documented conditions. |

A story meeting acceptance criteria may still fail DoD if reviews or docs are missing. A UAT round meeting exit criteria does not automatically prove the product meets every market need. And acceptance decisions may carry conditions or pre-release fixes.

## 8. Designing a Traceability Matrix: From Validation Goals to Evidence

To prevent “passing” test cases that fail to answer user questions, teams can use a traceability table:

| Goal | Requirement / Criterion | Test / Activity | Example Evidence | Limits to Note |
| --- | --- | --- | --- | --- |
| V-01: no slot overbooking | Max 2 CONFIRMED per slot | AT-01, AT-02, AT-03 | API + DB results, concurrency check on staging | Not tested across all production load patterns, DBs, or real schedules |
| V-02: understand status | PENDING must not be misread as guaranteed spot | AT-04, AT-10; UAT observation | User verbal explanations of status | Small user sample; comprehension may vary in other contexts |
| V-03: policy-compliant self-cancel | Cancel allowed with ≥ 2 hours left | AT-05, AT-06 | Boundary PASS/FAIL, DB state | Clock skew or multi-timezone edge cases not measured |
| V-04: ops manage capacity | Never confirm past capacity under race | AT-03; staff workflow trial | Consistent slot inventory, staff feedback | Not tested across all parallel edit operations |
| V-05: resilient state on SMS fail | Notification fail leaves status intact | AT-07; logging/monitoring checks | DB, responses, failed-send logs | Sandbox does not reflect every provider outage |
| V-06: privacy | Other accounts cannot view B's booking | AT-08; extended permission matrix | 403/404 per contract, no leaked payload | Does not replace deep security testing |
| V-07: newcomer journey | Book and understand status unassisted on phone | AT-09, AT-10; UAT sessions | Completion rate, assistance count, consented quotes | Conclusions bounded to participant group |

**Coverage is not just counting tests:** V-07 may be linked to AT-09, yet if UAT has not run, you only have **design coverage**, not execution evidence. If 10 automated tests PASS while users still misunderstand status, you cannot report “validation passed”.

### 8.1. Illustrative Results Example

Suppose the team executed:

- AT-01, AT-02, AT-03, AT-05, AT-06, AT-07, AT-08: **PASS** in defined environment.
- AT-04: **PASS** per UI content check.
- AT-09: **8/10** newcomers self-completed the task, below the illustrative **9/10** threshold.
- AT-10: **6/10** accurately explained PENDING, suggesting wording may mislead.

Appropriate conclusion: **tested functional criteria passed**, yet **validation goals for self-completion and status comprehension missed agreed thresholds in this UAT sample**. Review design, messaging, and context, then re-verify; do not collapse results into “8/8 tests passed, ready to ship”.

Conversely, even if 9/10 participants finish, do not claim “90% of all customers will finish” unless sampling and statistics justify it. Reports must state **sample size, recruitment method, tasks, context, and measurement conditions**.

### 8.2. When Can You Not Conclude PASS/FAIL?

| Status | Meaning | Example |
| --- | --- | --- |
| **PASS** | Met oracle and defined conditions | API blocked third confirmation in tested scenario. |
| **FAIL** | Evidenced deviation from agreed criteria | Third booking still confirmed in capacity-2 slot. |
| **BLOCKED** | Could not run due to dependency or environment | Cannot run SMS timeout test because sandbox is down. |
| **NOT RUN** | Not executed yet | UAT session with representative users not yet held. |
| **INCONCLUSIVE** | Observed data/oracle insufficient to decide | Unclear per rules whether PENDING holds capacity. |

Never count BLOCKED, NOT RUN, or INCONCLUSIVE as PASS. Nor equate **test pass rate** with **validation goal attainment**.

## 9. Risks and Limits of Acceptance Testing for Validation

### 9.1. Sticking Only to Current Specs Can Miss Needs

If a requirement only says “return \`PENDING\`”, automated acceptance tests can flawlessly verify a rule that lacks meaning for customers. Mitigate this by tracing back from usage goals to requirements and observing users in real contexts.

### 9.2. Approvers May Not Represent Target Users

A product owner familiar with every screen flies through in seconds, while newcomers stall. Separate **people authorized to sign off acceptance** from **people who supply usage-experience evidence**. The groups can overlap, though not always.

### 9.3. UAT Environments May Not Mirror Usage Environments

Stable office Wi-Fi, latest phones, clean data, and low concurrency hide latency, timing, sync, and compatibility defects. If users book over 4G on budget phones, pick matching devices/networks and state tested limits clearly.

### 9.4. “Happy Path” Only Misses Critical Realities

PENDING, CONFIRMED, CANCELLED, TIMEOUT, double-booking, last-minute cancellations, and delayed alerts each shape user experience. Acceptance testing should blend happy paths, boundaries, exceptions, permissions, and adverse conditions per risk.

### 9.5. Behavioral and Sentiment Evidence Carries Uncertainty

Usability varies by sampling, facilitator, tasks, environment, and habits. Document methodology, report both quantitative metrics and observed causes, and avoid cherry-picking praise. A user saying “I love the app” while failing to book still demands attention.

### 9.6. Acceptance at One Point Does Not Guarantee Forever

Rising traffic, policy shifts, new builds, data growth, or SMS provider changes can alter behavior. Combine pre-release acceptance testing with regression suites, monitoring, feedback loops, and post-release remediation where risk warrants.

## 10. Blending Manual and Automated Checks for Validation Goals

| Evidence Needed For | Usually Suitable Method | Why |
| --- | --- | --- |
| Slot capacity rules | Automated unit/integration/API acceptance tests | Clear oracle; many combinations and frequent regression |
| Exact 2-hour cancellation limit | Automated boundary tests with controlled clock | Exact boundary precision, stable repeatability |
| Personal schedule permissions | API security tests and role matrices | Observable responses and data leak/block proof |
| Understandability of PENDING message | Observed UAT, post-task questions | Machines cannot tell whether humans understand meaning |
| Usability on small screens | Representative-device trials, usability & accessibility reviews | Requires blending behavior, layout, and interaction |
| Resuming booking on weak networks | Integration tests, fault injection, live UAT where needed | Both technical correctness and recovery experience matter |
| Responding to SMS outages | OAT, operational drills, dashboard/runbook checks | Operational acceptance covers both systems and people |

Automation volume is not a validation target. Good automated tests protect business behavior and stop regressions; **whether that behavior solves the need** still demands human context awareness and evidence from realistic use.

## 11. Who Decides Acceptance and Based on What?

An **acceptance decision** is an authoritative determination on whether a product, feature, or build is accepted for handover/deployment under defined conditions. Decision makers may be the product owner, client, business rep, or acceptance board, depending on the project.

| Role | Contribution to Validation and Acceptance |
| --- | --- |
| **User representatives** | Supply evidence on tasks, friction, comprehension, and real needs. |
| **Product owner / business rep** | Define goals, acceptance criteria, impact, and priorities; co-drive acceptance decisions. |
| **QA / tester** | Design and run acceptance tests, manage data/env/oracles, synthesize evidence and limits. |
| **Developer / architect** | Explain technical mechanics, fix defects, ensure correctness and reliability across layers. |
| **Operations / support** | Assess monitoring, backups, recovery, user supportability, and incident handling. |
| **Accepting authority** | Weigh evidence, residual risks, and handover conditions; decide per governing policy. |

**QA does not automatically hold release approval authority**, nor does a business decision accepting risk erase unfixed defects. Authority, accountability, and criteria should be agreed upfront.

### 11.1. Reporting for the Acceptance Decision

A UAT/acceptance report should state:

1. **Target:** build/version, features, and evaluated conditions.
2. **Validation goal:** which users, which tasks, which desired outcomes.
3. **Acceptance criteria:** concrete rules and thresholds, criterion approvers.
4. **Method:** test cases, UAT participants, data, environment, devices, timeframe, and scope.
5. **Results:** PASS, FAIL, NOT RUN, BLOCKED, INCONCLUSIVE; task stats and evidence-backed notes.
6. **Defects and gaps:** impact levels, UX issues, missing oracles, unrepresentative environment.
7. **Residual risks:** untested items, projected impact, mitigations, owners.
8. **Decision and conditions:** accept, accept with conditions, reject, or need more evidence.

### 11.2. Illustrative Report Example

~~~text
Version: Booking App build X, controlled UAT environment
Goal: New customers book appointments, understand status and shop info clearly

Business logic:
  AT-01/02/03/05/06/07/08: PASS on staging
  Concurrency checks limited to described test configuration

Experience:
  AT-04: PASS per requirement to show text PENDING
  UAT: 8/10 newcomers self-completed, below illustrative 9/10 threshold
  6/10 accurately explained PENDING status

Evidence conclusion:
  - Tested technical rules passed within trial scope
  - Validation goal on self-usability/status comprehension not met
  - Cannot extrapolate UAT rates to all customers

Recommendations:
  - Revise booking status display and wording
  - Re-run UAT with defined tasks and criteria
  - Log unrepresentative device/network risks if any remain

Decision: Acceptance NOT CONCLUDED for goal V-07;
          authorized owner to review after supplemental evidence
~~~

AT-04 passing while V-07 fails **is not a contradiction**: they measure different goals. That contrast explains why teams need both functional acceptance tests and context-aware validation.

## 12. Common Pitfalls to Avoid

| Misleading Statement | What Is Wrong | Accurate Understanding |
| --- | --- | --- |
| “Acceptance testing is all of validation.” | Many ways to assess needs and experience exist beyond one test suite. | Acceptance testing is one source of evidence for validation. |
| “UAT is QA re-running system tests.” | Missing user/approver roles, real tasks, and usage perspective. | UAT targets fitness for user needs, journeys, and criteria. |
| “If the API responds right, customers will find it easy.” | Technical accuracy does not prove comprehension or task completion. | Observe users in suitable contexts. |
| “It says PENDING per spec, so users know what to do.” | Wording may confuse or set wrong expectations. | Test whether users accurately interpret status and next steps. |
| “9/10 passed UAT means 90% of the market passes.” | Samples may be small, skewed, and non-representative. | State sample size, method, and generalization limits. |
| “Just run all test cases and we can sign off.” | May lack validation goals, have FAILs, or leave high risks out of scope. | Synthesize evidence, user value, and residual risks. |
| “Always run acceptance tests manually.” | Stable business rules can be automated effectively. | Match method to oracle stability and evaluation goal. |
| “Acceptance criteria and Definition of Done are the same.” | One defines accepted behavior; the other defines work-completion standards. | Maintain and apply both properly. |
| “Once signed off, the software has zero defects.” | Sign-off can accept risks and evidence is always finite. | Record conditions, limits, owners, and post-release monitoring. |

## 13. Practice Exercises

### Exercise 1 — Classify Verification, Acceptance, and Validation

Consider the motorbike booking app. For each statement, indicate whether it primarily supports **verification**, **acceptance testing**, or **validation**, and explain when they overlap:

1. A unit test verifies the remaining-spots function always returns 0 when a slot is full.
2. The shop owner runs a booking flow and confirms the app applies shop policies correctly.
3. New users do not know how to cancel even though the “Cancel” button matches design.
4. Operations staff run a recovery drill for when the SMS service goes down.
5. An automated API test checks the “do not confirm third booking” rule.

**Hint:** (1) primarily verification; (2) business acceptance, also giving verification/validation evidence when reflecting real goals; (3) usability validation issue; (4) operational acceptance; (5) functional acceptance test if derived from acceptance criteria, while also verifying the rule. Labels are not strictly mutually exclusive.

### Exercise 2 — Rewrite an Ambiguous Goal

Received requirement: **“The booking app must be convenient on mobile.”**

Identify user group, task, context, two observable criteria, and one collection method. Also name one risk that could still exist even if criteria pass.

**Hint:** “New customers on supported Android phones can select a service, slot, and submit a request unassisted”; track completion, duration, and status comprehension. Testing on stable Wi-Fi does not prove weak-network experience or other devices.

### Exercise 3 — Analyze UAT Results

A trial has 10 customers: 9 successfully tap submit, yet only 5 accurately understand PENDING means unconfirmed. Goal: “customers can self-book and clearly know if a spot is held.”

**Question:** Should you conclude validation PASSed because 9/10 submitted? How would you adjust criteria, UI, or observation?

**Hint:** Insufficient. Submitting a request differs from achieving the goal of understanding status. Track both criteria, improve wording and visual display, then re-observe representative users. Report small-sample results without generalizing percentages.

### Exercise 4 — Design Boundary Acceptance Tests

Hypothetical rule: customers can cancel when time until appointment is **at least 2 hours**, per normalized server time. Propose at least three test cases, data, and expected results.

**Hint:** Cancel with 2 hours 1 minute left → allowed; exactly 2 hours left → allowed; 1 hour 59 minutes left → direct cancel denied with contact guidance. Control clock, time zone, and booking state for reproducibility. Add checks on DB cancel state and alerts if in scope.

### Exercise 5 — Resolving Conflict Between PASS and Real Needs

All automated acceptance tests PASS, yet in UAT shop staff cannot quickly find pending bookings when the schedule gets busy. Propose:

1. The affected validation goal statement.
2. One realistic task to observe staff.
3. Metrics or evidence to gather.
4. Change types to consider and tests to re-run.

**Hint:** Goal might be “Staff locate and process pending bookings under realistic workload”; task: filter/process 20 bookings by priority during a busy shift. Collect duration, missed items, wrong actions, and feedback. If layout/filters change, update criteria and regression-test related booking flows.

## 14. Checklist for Building a Validation-Oriented Acceptance Testing Plan

- [ ] **Needs and user groups** clearly described, including real goals and usage context.
- [ ] **Validation goals** have measurable or observable criteria.
- [ ] **Acceptance criteria** confirmed with accountable owners, unambiguous, and linked to needs.
- [ ] Scope includes **main flows, exceptions, states, boundaries, and key risks**, not just happy paths.
- [ ] Distinguished acceptance testing types: UAT, business, operational, contractual, or other fitting forms.
- [ ] Participants represent the **exact goal under evaluation**, with sample limits noted.
- [ ] Each test or task specifies preconditions, data, actions, oracle, environment, and evidence capture.
- [ ] Combined **automated and manual** methods by nature of what is measured; did not collapse everything into technical pass rate.
- [ ] Built traceability table: **validation goal → criteria → test/activity → results → residual risks**.
- [ ] Reports separate PASS, FAIL, NOT RUN, BLOCKED, INCONCLUSIVE and environment/participant gaps.
- [ ] When tests pass yet users still fail, team investigates **requirement or design gaps** instead of ignoring signals.
- [ ] Acceptance decisions are made by **authorized owners** based on evidence and residual risks.

## 15. Key Takeaways

**Validation** addresses whether the product truly fits needs and intended use. **Acceptance testing** is one way to produce evidence for that question when criteria, participants, tasks, and test conditions are well designed. **Verification** adds evidence that specified requirements and constraints were implemented right.

To give acceptance testing real validation value, start from **what users must achieve**, translate goals into **observable criteria**, pick **representative trials and contexts**, and report **results, limits, and residual risks**. A product can satisfy every written requirement yet still need adjustments so users reach real goals; catching that gap early is the core value of validation.
