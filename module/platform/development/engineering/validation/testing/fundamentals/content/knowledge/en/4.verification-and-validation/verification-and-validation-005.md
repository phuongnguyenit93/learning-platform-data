# Stakeholder Roles in Validation

> **Learning Objectives:** After this lesson, learners can (1) explain why *validation* requires multi-stakeholder participation; (2) distinguish those who provide requirements, those who verify evidence, and those authorized to accept results; (3) identify responsibilities of users, product owners, domain experts, QA/testers, developers, operations, and specialists; (4) construct a suitable responsibility matrix for a business flow; (5) organize acceptance testing with clear criteria, data, and evidence; and (6) record release decisions grounded in fitness for needs and residual risk.

This lesson belongs to the **Verification and Validation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing *error – defect – failure* and *verification – validation*, through test levels and types, to test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage assessment. Once we know how to check a behavior, we must answer the next question: **Who determines that the behavior actually meets the need, and based on what evidence is the result accepted?**

## 1. Why Can Passing Tests Still Miss the Goal?

Consider a bus-ticket booking app. The dev team receives a specification:

- Buyers select a trip, select a seat, and pay.
- The order-creation API returns HTTP 200 on success.
- The interface displays “Ticket booked successfully”.

Unit tests, integration tests, and end-to-end tests all **pass**. Yet when given to passengers to try, the team discovers:

- Passengers cannot distinguish a **temporary seat hold** from a **confirmed ticket**.
- Call center agents cannot locate info to help when payment succeeds but connectivity drops.
- Finance reconciliation has no way to match collected funds to specific tickets.
- Keyboard users cannot complete seat selection on supported browsers.

The system may be built **right according to the existing spec**, yet that spec **fails to cover usage and operational needs**. Simply asking developers or testers “did the tests pass?” is not enough to know whether the product can be accepted.

**Validation is a multi-stakeholder activity**, in which each party contributes part of the picture: goals, rules, experience, constraints, feasibility, operability, evidence, and decision authority. Any single party rarely sees the entire picture.

## 2. Asking the Right Question: Verification vs. Validation

| Aspect | Verification | Validation |
|---|---|---|
| Core question | **Did we build what was specified right?** | **Did we build something fit for real needs and usage context?** |
| Reference point | Agreed specs, designs, contracts, technical standards. | User goals, business workflows, expected outcomes, and real usage conditions. |
| Common evidence | Reviews, static analysis, unit/integration/system tests, contract checks. | Needs validation, prototypes, user trials, UAT, pilots, real outcome measurements. |
| Participants | Developers, QA/testers, architects, reviewers, component owners. | Representative users, product owners, domain experts, QA, developers, operations, and relevant specialists. |
| Risk if focusing only here | May match spec while spec misses or misstates needs. | May understand needs right while implementation is unstable or poorly designed. |

The two concepts **complement each other**; do not rigidly split them as “developers only do verification, business only does validation” or “finish verification before starting validation”. They can occur across many points and levels: when clarifying requirements, reviewing prototypes, running tests, during UAT, and even post-release.

### 2.1. Distinguishing “Test Result” from “Acceptance Decision”

A test can return:

- **Pass:** Observed result matches expected within test conditions and scope.
- **Fail:** Result differs from expected; requires root-cause analysis.
- **Blocked / Not run:** Prerequisites missing or not executed.
- **Inconclusive:** Evidence insufficient or oracle unclear to conclude.

Whereas a feature acceptance decision can be:

- **Accepted:** Agreed criteria satisfied; residual risk judged acceptable.
- **Accepted with conditions:** Conditionally accepted, stating scope conditions, limits, owner, and resolution timeline.
- **Rejected / Needs rework:** Critical requirements unmet; requires fix and re-checking.
- **Deferred:** Insufficient evidence to reach a decision.

Status names may vary by organization. **Passing tests do not automatically produce an accepted decision.** Authorized owners must weigh tested scope, representativeness of environments/data, severity of open issues, and real needs.

## 3. Who Counts as a Stakeholder?

A **stakeholder** is any individual or group with needs, responsibilities, decision authority, or impact from a product/system. One person can hold multiple roles; one role can be represented by multiple people.

Not every stakeholder needs to sign off on every feature. What matters is identifying the **right people supplying truth about needs**, the **right people supplying evidence**, and the **right people accountable for decisions**.

| Stakeholder | What Do They Care About? | Contribution to Validation | Booking Example |
|---|---|---|---|
| **End users** | Completing jobs clearly, safely, reliably. | Try journeys, give context and usability feedback. | Passengers try booking on weak signal and confirm whether they understand order status. |
| **Customer / buyer** | Delivered value, service levels, and contract terms. | Confirm outcomes against commercial/client commitments. | Transport operator confirms feature meets deployment contract. |
| **Product Owner (PO) / PM** | Product value, scope, priorities, and business outcomes. | Synthesize needs, coordinate acceptance criteria, typically own feature acceptance within delegated scope. | Lock down which booking journeys are mandatory for the release. |
| **Business Analyst (BA) / domain expert** | Rules, exceptions, workflows, reconciliation, and data. | Clarify business oracles, boundary examples, exception cases; confirm tests mirror real workflows. | Define when seats are held, released, or converted to paid tickets. |
| **QA / tester** | Testability, risks, evidence reliability. | Design tests, prepare data, execute, explore, log defects, report coverage and evidence quality. | Run timeout, retry, and two-passengers-one-seat scenarios. |
| **Developer / architect** | Technical behavior, implementation constraints, integrations, modifiability. | Assess feasibility, explain real behavior, support environments/testability, verify fixes and technical risks. | Clarify atomicity when reserving seats and payment gateway contracts. |
| **Operations / SRE / DevOps** | Availability, observability, alerting, recovery, deployment. | Check live operability, fault handling, rollback, and operational readiness. | Confirm transactions can be traced and recovered if seat service fails. |
| **Customer support / frontline staff** | Explainability, handling requests and complaints. | Flag real-world exceptions, test lookup tools and support workflows. | Find order by payment ID when a customer receives no ticket. |
| **Security, privacy, compliance / legal (where relevant)** | Access control, personal data, mandatory obligations. | Define specialized criteria and controls; advise or approve per policy. | Check passenger data access rights and audit logging. |
| **Sponsor / risk owner** | Program goals, budget, organizational risk appetite. | Decide issues exceeding team authority or delegated risk thresholds. | Approve or halt rollout if business risks remain unaddressed. |
| **Integration partners** | Communication contracts, data, and cross-system responsibilities. | Confirm cross-boundary behavior via contracts and integration trials. | Payment partner confirms transaction outcomes and reconciliation mechanics. |

This table is a **reference map**, not a mandate that every project carry all titles. In small teams, PO and BA may be one person; developers may handle operations too. What counts is that **tasks and authority are clearly assigned**, regardless of job titles.

### 3.1. Real Users Differ from User Proxies

A PO or buyer may understand business goals yet **not fully represent** everyday users. New users, power users, support staff, users on older devices, and users with different accessibility needs can face distinct issues.

Select participants based on:

1. **Task:** Who directly performs the critical work under evaluation?
2. **Context:** Used on which devices, networks, environments, and times?
3. **Impact:** Who suffers consequences if the product fails?
4. **Under-represented groups:** Which groups have real needs yet are often absent from design meetings?
5. **Authority:** Who can comment on experience and who holds final decision power?

A UAT session with three managers on office desktops does not prove a booking app serves passengers using smartphones on cellular networks.

### 3.2. Separating Decision Makers from Subject-Matter Contributors

A user rep can remark “I don't know if I bought the ticket yet,” though they do not necessarily set release dates. QA can recommend **rejecting acceptance criteria**, though QA does not automatically own the business decision. A tech lead can declare “operational conditions met,” which does not mean all business goals are met.

When stating conclusions, make clear **who observed what, on what basis, and who makes the final decision per delegated authority**.

## 4. Each Party Brings Different Evidence

Quality evidence must match the question being answered.

| Validation Question | Who Understands the Requirement Best | Who Collects / Proposes Evidence | Typically Suitable Evidence |
|---|---|---|---|
| Do passengers understand ticket status? | Users, UX, support | UX researcher, QA, PO | Task observation, interaction errors, comments, help requests. |
| Are fares, discounts, fees, and refunds accurate? | Business, finance | BA, QA, developer | Decision tables, boundary tests, amount and order-state checks. |
| No double-sold seats under concurrent booking? | Business, engineering | QA, developer | Integration/concurrency tests, DB invariant checks, logs. |
| Can unauthorized users view passenger data? | Data owner, security | Security, QA, developer | Permission tests, data-flow review, access-limit evidence. |
| Can the system recover when a service fails? | Operations, engineering, business | SRE, developer, QA | Controlled fault injection, metrics, runbooks, rollback results. |
| Can agents support unclear payment states? | Support, business | Support, QA, operations | Intake scenarios, transaction lookup, reconciliation, handling drills. |
| Should we release with known open issues? | Authorized product/risk owner | PO with QA, engineering, ops, and specialists | Acceptance report, open defects, untested scope, mitigation plans. |

**No single evidence type replaces all others.** For example: 100% tool-defined code coverage does not show whether passengers understand the UI; watching a user finish one task does not prove the system is safe against abuse.

## 5. Responsibilities from Needs Discovery to Post-Release

Validation is an ongoing process. The later stakeholders are invited, the easier it is to discover the team has thoroughly tested the wrong solution.

~~~mermaid
flowchart LR
  A["Understand needs and context"] --> B["Agree on acceptance criteria"]
  B --> C["Review prototypes, designs, and examples"]
  C --> D["Test and collect evidence"]
  D --> E["UAT/pilot and risk assessment"]
  E --> F["Acceptance/release decision"]
  F --> G["Monitor real outcomes and improve"]
  G --> A
~~~

### 5.1. During Problem Discovery: Confirming the Right Need

**Users** present goals and pain points; **business** explains rules and exceptions; **PO/PM** defines value and priority; **QA and developers** ask questions to expose assumptions, missing data, technical impact, and risks.

For instance, “Faster booking” is too vague. Ask:

- “Faster” for **whom**, on which flow, and how many steps do they go through today?
- Is the bottleneck entering details, picking seats, paying, or waiting for responses?
- On slow networks, do customers know the system is still processing?
- Is the goal cutting interaction time, raising completion rate, or both?
- Are there mandatory rules or risk checks that cannot be simplified away?

A product can solve the right problem when these questions are confirmed early, rather than arguing over the definition of “fast” on UAT day.

### 5.2. During Requirements Writing: Agreeing on Implementation-Independent Expecteds

**BA/PO and domain experts** lead rule clarification. **QA** turns them into verifiable test conditions and examples. **Developers** point out implementation feasibility, state consistency, and integration limits. **Users/UX** check whether wording and journeys make sense.

Creating **acceptance criteria** before building the system reduces the risk of treating current code behavior as the answer. Criteria should cover:

- Main flow and important exceptions.
- Preconditions and input data.
- Observable behavior and postconditions.
- Relevant pricing, timing, state, permission, or boundary rules.
- Non-functional requirements that truly matter in usage context.
- Who has authority to confirm criteria and the evaluation baseline.

Criteria like “booking works well, easy to use, fast enough” cannot serve as a test oracle. Clarify what done looks like, under which conditions, and using which metrics.

### 5.3. During Development: Checking Early and Updating Understanding

**Developers** write unit/integration tests and prove technical contracts. **QA** designs exploratory, boundary, invalid-state, and risk-based checks. **BA/PO** resolve emerging business questions. **UX/user reps** try prototypes or early functional builds. Stakeholders adjust requirements when missed needs surface.

When seeing a result differing from expected, never auto-edit the expected value just to turn the test green. Determine: **is the spec wrong, the test wrong, or the product wrong?** That determination must involve whoever owns criterion sign-off.

### 5.4. Before Release: Confirming Usage and Operational Readiness

**QA/testers** synthesize results and risk coverage; **business/user reps** execute or join UAT; **operations** checks monitoring, fault handling, and rollback; **security/compliance** reviews scoped constraints. **PO or authorized owner** makes the feature acceptance decision; the production release decision may sit with a separate role per organizational process.

Distinguish two decisions:

- **Business acceptance:** does the feature satisfy agreed needs/criteria?
- **Approval to deploy to live production:** beyond the feature itself, are deployment, safety, support, observability, and recovery conditions met?

A feature accepted by the PO for business value may still be barred from release if mandatory operational controls are missing.

### 5.5. Post-Release: Checking Real Impact

**Operations** tracks reliability and incidents; **support** logs customer issues; **PO/PM** reviews product outcomes; **QA/developers** analyze failures and add tests; **users** give real-world experience feedback.

For example, a feature might cut booking screens yet drive up support calls asking about payment status. Post-release evidence shows overall goals are unmet even though pre-release functional tests passed.

## 6. Using RACI to Eliminate Ambiguity Over Rights and Responsibilities

**RACI** is a way to describe assignments for an activity or decision:

- **R – Responsible:** person/team directly executing the work.
- **A – Accountable:** single person holding ultimate accountability for the output or decision; there should be one clear owner per row.
- **C – Consulted:** people providing two-way input before deciding or finalizing.
- **I – Informed:** people kept updated, not necessarily part of decision-making.

RACI is an **organizational tool**, not a rigid technical standard for every team. In this booking-feature example, each row lists **one A** so learners can follow easily:

| Activity / Output | A – Accountable | R – Responsible | C – Consulted | I – Informed |
|---|---|---|---|---|
| Define feature goals and scope | PO | PO, BA | Users, ops, developers, QA | Project team |
| Lock seat rules and exceptions | Business owner | BA | PO, support, developers, QA | Project team |
| Create acceptance criteria and business examples | PO | BA, QA | User reps, developers | Project team |
| Design and run risk-based tests | QA lead | QA, developers by test type | PO, BA, security/ops as relevant | Project team |
| Confirm business UAT results | PO | User/business reps, QA assisting | BA, developers, support | Project team |
| Assess pre-release operational readiness | Ops lead | SRE/DevOps, developers | QA, PO, relevant specialists | Project team |
| Release decision per organizational process | Designated release owner | Deployment team | PO, QA lead, eng, ops, risk owner as needed | Stakeholders |

In specific organizations, the **A for business rules might be the PO**, or the Release owner might be the PO; titles here are illustrative. Where safety, security, or contractual obligations require separate sign-off, add the appropriate authority and gate.

### 6.1. Questions to Check Whether Your RACI Is Useful

1. Is someone assigned **A** for **accepting business needs**?
2. Is QA being asked to verify a rule no business stakeholder ever approved?
3. Is someone responsible for **environments, test data, access permissions, and UAT**?
4. If tests fail yet business wants to ship, who holds decision authority? Is that authority bounded by mandatory policies?
5. Is there a clear escalation path to bring objections and unresolved risks to the right person?

If these cannot be answered, workflows easily slip into “everyone assumed someone else already accepted it”.

## 7. Complete Example: Validating a Ticket Payment Flow

To see linked responsibilities clearly, consider this requirement:

> **User story:** As a passenger, I want to know for sure whether my payment succeeded and my ticket is confirmed, so I do not pay twice or lose my seat by misreading status.

This states a need. It does not yet specify technical details or how to verify them. The team collaborates to clarify as follows.

### 7.1. Listing Acceptance Criteria from Multiple Perspectives

| ID | Illustrative Acceptance Criterion | Who Confirms Meaning |
|---|---|---|
| **AC-01** | When payment succeeds and ticket is issued, customer sees **“Ticket Confirmed”**, ticket ID, and lookup steps. | User reps, PO, and business. |
| **AC-02** | When payment outcome is unknown due to timeout, app does not definitively claim “failed” or “succeeded” without evidence; customer sees status-check guidance. | PO, business, users, support. |
| **AC-03** | Retrying the same payment intent per system contract must not record two successful charges for one order. | Business, finance, developers, payment partner. |
| **AC-04** | Authorized agents can look up order status and transaction ID for support; unauthorized users see no sensitive data. | Support, business, security specialist. |
| **AC-05** | System has traceable logs/metrics, detects critical failures, and reconciliation/recovery procedures are checked in test env. | Operations, engineering, business. |
| **AC-06** | Status flow and next steps are usable across pre-defined supported input methods and devices. | User reps, UX/accessibility, PO. |

These criteria are **examples**, not complete requirements for a real payment gateway. Concepts like “payment succeeded”, “same intent”, or “timeout” require clarification against API contracts, reconciliation rules, and organizational constraints.

### 7.2. Converting Criteria into Test Conditions and Test Cases

**Test condition:** a situation or property that testing evidence must confirm. One acceptance criterion may require multiple test cases.

| Condition to Check | Test Example | Evidence | Who Reads / Interprets |
|---|---|---|---|
| Successful transaction | Create test order, pay in sandbox, confirm ticket issued exactly once. | Test transaction ID, order status, ticket ID, confirmation screen. | QA, business, PO. |
| Slow or dropped response | Simulate timeout, check message and status re-lookup ability. | Screen recording, responses/traces, trial user feedback. | QA, UX, users, support. |
| Retry with same intent | Resend per retry policy, check status and count of successful charges. | API logs, idempotency key or correlation ID, sandbox data. | Developers, QA, finance/business. |
| Access from different roles | Authorized and unauthorized accounts query the same order. | HTTP responses, shown/hidden fields, redacted audit logs. | QA, security, support. |
| Recovery on component fault | Disrupt test service, observe alerts, reconciliation, recovery. | Dashboards, drill runbook results, simulated incident tickets. | Operations, engineering, PO. |

Real test cases must specify **preconditions**, **data**, **environment**, **steps**, **expected**, **actual**, **evidence**, and **discrepancy owner**. Never use real charges or real personal data in tests when sandboxes and synthetic data can be used.

### 7.3. Given – When – Then Example Reviewed Across Stakeholders

~~~gherkin
Feature: Track ticket payment status

  Scenario: Payment succeeds and ticket is issued
    Given a passenger has a valid ticket order awaiting payment
      And the sandbox payment gateway is ready
    When the passenger pays successfully
    Then the order is updated per agreed confirmation rules
      And the passenger sees the status "Ticket Confirmed"
      And the system displays the ticket code and lookup instructions

  Scenario: Payment response is delayed
    Given the passenger has submitted a payment request
      And the transaction outcome is not yet determined
    When the client times out waiting for a response
    Then the system does not arbitrarily claim the transaction succeeded or failed
      And the passenger receives instructions to re-check status
      And the transaction can be traced for reconciliation
~~~

(Note: in the source Vietnamese version, the Gherkin keywords/text were written without diacritics for tool compatibility; business docs should still use clear terminology confirmed by stakeholders.)

**Each stakeholder's lens when reviewing the scenario:**

- **Users / UX:** “After timeout, could instructions still make customers tap pay again and fear double-charging?”
- **BA / business:** “When exactly is an order considered paid, and when does the ticket actually become valid?”
- **Developers / partners:** “Do APIs and technical states expose enough info to satisfy this?”
- **QA:** “What boundaries, network errors, or concurrency cases still lack scenarios?”
- **Operations / support:** “If status stays unclear, who looks it up, resolves it, and updates the customer?”
- **PO:** “Are these criteria enough to deliver the outcome users need within release scope?”

In a single scenario, each party brings complementary questions. That is the value of cross-functional validation.

## 8. Process for Running a Valuable UAT Session

**User Acceptance Testing (UAT)** evaluates a product against user/client/business acceptance criteria in a suitable context, typically before handover or release decisions. **UAT is one way to do validation, yet validation is broader than UAT:** it also includes needs discovery, prototypes, early trials, and post-release outcome evaluation.

### 8.1. Preparing Before the UAT Session

**Step 1 – Lock scope and decision authority.** PO specifies which features seek acceptance, who represents business/users, and who signs off. If production release sits with another party, make that clear.

**Step 2 – Lock acceptance criteria.** BA, QA, and PO review main journeys, exceptions, money/state/permission rules, and relevant non-functional criteria. Record rule sources and approvers.

**Step 3 – Prepare data and environment.** QA works with developers/ops to seed orders, accounts, roles, states, sandbox APIs, and boundary data. The environment must sufficiently resemble the target context for the intended conclusions, while ensuring no unintended real transactions or notifications fire.

**Step 4 – Prepare participants.** Select the right group who actually perform the work. Explain session goals, how results are logged, bug channels, and scope boundaries. Do not give step-by-step hints that prevent users from navigating the UI themselves if usability is part of what is being checked.

**Step 5 – Prepare evidence templates.** Include at least case ID, linked criterion, runner, build/environment, steps, data, expected, actual, conclusion, linked defects, and notes.

### 8.2. During Execution

- **Users / business** perform tasks, describe difficulties, and compare outcomes against goals.
- **QA** helps reproduce issues, logs evidence, and separates product bugs from bad test data or setup.
- **BA / PO** clarify disputed rules and capture newly discovered needs.
- **Developers / partners** help analyze integration or data errors, avoiding untracked live patches mid-session.
- **Operations / support** check service-fault handling, tracing, and support workflows if in scope.
- **Decision owner** reviews holistic results and separates mandatory fixes from enhancement requests.

A finding like “customer didn't know status after timeout” can be a **validation issue** even if the screen faithfully matched the mockup. Log the issue, impact, and next steps rather than dismissing it as “user error”.

### 8.3. After UAT

1. Classify results: pass, fail, not run, inconclusive; tie each to specific criteria.
2. Separate **defects**, **unclear requirements**, and **enhancement/new-scope proposals** per agreed conventions.
3. Assess risk and severity across business, engineering, support, and operations where relevant.
4. Assign fix owners, re-verification methods, and target timelines.
5. Produce an **acceptance record** with decision, basis, open items, risks, and authorized sign-off.
6. Archive evidence so decisions stay traceable when rules, data, or builds change.

## 9. UAT Table and Acceptance Record Templates

### 9.1. UAT Case Table

| ID | Criterion | Data / Conditions | Expected | Actual / Evidence | Status | Confirming Party |
|---|---|---|---|---|---|---|
| UAT-01 | AC-01: show confirmed ticket | Valid order, sandbox payment succeeds | Has ticket ID, confirmed status | Test ticket T-101, screenshot and status record | Pass | Business rep |
| UAT-02 | AC-02: clear timeout | Simulate dropped payment response | No false status claim, lookup guidance present | Displays “Payment failed” despite unknown status; video attached | Fail | User rep and PO |
| UAT-03 | AC-04: lookup permissions | Authorized support account and different customer | Only permitted data visible | Test data, API results, and access logs | Pass | Support and security specialist |
| UAT-04 | AC-05: recovery | One test payment component disconnected | Order not lost, reconcilable | Not run because test env does not yet support fault injection | Blocked | Operations |

**Values, IDs, and results in the table are illustrative**, not a report of a real UAT run. In this example, UAT-02 failed and UAT-04 is blocked, so **you cannot conclude all criteria passed**.

### 9.2. Auditable Acceptance Decision Record

~~~text
Feature: Track payment status and ticket confirmation
Version / Environment: test build 0.9.4, UAT sandbox
Scope: AC-01 through AC-06; explicitly note out-of-scope cases
Participants: passenger reps, business, PO, QA, developers, support, operations
Results: 3 criteria with sufficient passing evidence; 1 failed; 1 blocked; 1 unassessed
Failure point: timeout message may mislead users on transaction outcome
Unconfirmed scope: recovery trial when integrated component fails
Risks: customers paying twice, higher support load, hard reconciliation
Decision: NOT ACCEPTED for broad release
Actions: fix timeout message and lookup flow; finish recovery test environment
Action owners: dev lead / operations lead
Evidence required next: UAT-02 and UAT-04 results after rework
Decision maker: PO (per example project authority)
Date, document version, and evidence links: record at execution time
~~~

This record is a **template**, not a claim that any single role can waive mandatory safety, security, contractual, or legal controls. If risks exceed PO authority, escalate to the proper risk owner or approval board.

### 9.3. Three Evidence Layers Before Acceptance

- **Execution evidence:** which tests ran, on which build, with what data and environment, and what happened?
- **Needs-satisfaction evidence:** did real tasks succeed, did users understand, did the business workflow hold up?
- **Decision evidence:** which risks remain, which criteria failed, who holds approval authority, and what conditions were accepted?

Just a line saying “QA pass” or “PO approved” is **insufficient** to reproduce or audit the basis for an important decision.

## 10. When Stakeholders Disagree: Evidence-Based Decision Making

Disagreement is normal because each party bears different impacts. For instance:

- **PO:** wants to open sales early due to announced dates.
- **QA:** found a timeout bug causing customers to misread payment as failed.
- **Developer:** wording change is simple, yet lookup logic also needs fixing to avoid misstating status.
- **Support:** if released, the call center will handle many double-charged customers.
- **Operations:** no alerts exist yet when payment status drifts between two services.

How to resolve:

1. **Translate opinions into concrete failures:** “Customers see failure even when outcome is unknown.”
2. **Present evidence:** videos, request IDs, sandbox states, test cases, and reproduction frequency under test conditions.
3. **Assess risk:** likelihood, financial harm, affected customer count, detectability, and recoverability.
4. **Compare options:** fix before release, narrow rollout scope, use feature flags, add lookup & guidance, or halt release.
5. **Confirm decision authority:** whoever accepts risk must hold authority; never “waive” mandatory rules via verbal agreement.
6. **Record the outcome:** rationale, conditions, verification plan, owner, and deadline.

For risks that could cause double charging, data loss, or personal data exposure, certain safeguards may be **non-negotiable gates** under contracts, policies, and regulations. Never rely solely on a simple multiplied risk score to greenlight a release.

### 10.1. When Requirements Change Mid-UAT

For example, a user suggests: “Send an SMS too after payment.” This could be:

- **Defect:** if SMS was already in agreed acceptance criteria yet failed to work.
- **Requirement gap:** if the team previously misunderstood an essential need.
- **New requirement:** if locked criteria excluded SMS and the new need just emerged.

BA/PO and users must clarify impact, cost, scope, and priority. QA updates tests once rules are locked; developers assess feasibility. **Never silently alter pass/fail conditions** after tests have run, as that destroys traceability.

## 11. Which Stakeholder Decides the Test Oracle?

A **test oracle** is the basis determining expected behavior for a test. Oracles can come from business requirements, rules, contracts, invariants, applicable standards, or independently confirmed examples.

| Example Oracle | Appropriate Confirmation Source | Who Can Build the Test |
|---|---|---|
| Full seats cannot be confirmed for two separate orders. | Business owner, BA; engineering confirms state persistence. | QA, developer. |
| A “verifying payment” status must be explained clearly. | PO, user reps, UX, support. | QA, UX, manual tester. |
| Queries for another customer's order must be blocked per access policy. | Data owner, security, and system requirements. | QA, security, developer. |
| On timeout, transactions remain traceable and reconcilable. | Business/finance, operations, payment partner, engineering. | QA, developer, SRE. |
| Response time meets agreed threshold under specific load. | PO/client, operations, engineering. | Performance tester, SRE, developer. |

If QA asks “Should the API return 202 or 200?” with no confirmed contract or rule, QA **must not guess an expected value by gut feel**. If the PO asks “Can the API handle thousands of concurrent requests?”, the PO needs measured data and technical advice, rather than guessing system capacity.

### 11.1. Keeping the Oracle Independent of Production Code

An anti-pattern is calling the function under test to generate expected values:

~~~ts
// Illustrative example: this assertion does not prove the rule is right.
const actual = calculateFare(order);
const expected = calculateFare(order);
expect(actual).toBe(expected);
~~~

It always compares a value against itself (absent non-determinism). Instead, BA/business supplies confirmed examples; QA/developers encode the check:

~~~ts
// Illustrative example, agreed rule:
// Base fare 200,000 VND, 10% discount, no extra fees.
const order = { baseFareVnd: 200_000, discountRate: 0.10 };

const actual = calculateFare(order);
expect(actual).toBe(180_000);
~~~

If real systems include taxes, fees, rounding rules, or promo conditions, incorporate them into expected values based on business rules. **Never edit expected values just to match actuals** when tests fail.

## 12. Linking Goals – Criteria – Tests – Evidence – Decisions

One systematic way to keep stakeholders engaged is maintaining a **traceability matrix** for key risks.

| Goal | Approved Criterion | Test / Evidence | Criterion Owner | Status |
|---|---|---|---|---|
| Passengers know for sure ticket is confirmed | AC-01 | UAT-01, check ticket state after sandbox payment | PO + user reps consulted | Sufficient evidence |
| Customers avoid misreading timeouts | AC-02 | UAT-02, observation video and transaction logs | PO + business/support consulted | Not met |
| No double-charging for same intent | AC-03 | INT-PAY-RETRY-01, sandbox transaction records | Business/finance owner | Needs full data |
| Only authorized users view transactions | AC-04 | SEC-AUTH-02, permission evidence | Data/security owner | Sufficient evidence |
| Recoverable and reconcilable | AC-05 | OPS-RECOVERY-01, drill run and logs | Operations + business consulted | Not run |

Benefits of traceability:

- Every test has a **reason to exist** tied to a goal or risk.
- Every critical criterion has **evidence** or a clear note explaining why it is missing.
- When rules change, the team knows which tests, docs, and roles need updating.
- Decision makers see what remains unproven, avoiding false confidence from overall pass rates.
- Coverage is judged by **risk and journey**, not merely lines of code executed.

A report showing 95% test pass can still be unacceptable if the 5% failures hit payments, access control, or critical data.

## 13. Typical Pitfalls When Coordinating Validation

| Mistake | Consequence | Improvement |
|---|---|---|
| “QA tested it, so QA must sign off business acceptance.” | Someone lacking authority/full business context makes wrong scope calls. | QA provides evidence; product/business owners decide per delegated authority. |
| “PO approved mockups, no need to ask users.” | Misses friction in real usage contexts. | Have representative users try tasks early and monitor post-release feedback. |
| “Just run UAT at the end of the sprint/project.” | Late discovery of wrong needs; expensive rework. | Continuous validation from discovery, business examples, and prototypes. |
| “Each team keeps its own criteria list.” | Conflicting expecteds, disputed bugs, inconsistent tests. | Centralize acceptance criteria with sources and approvers. |
| “All tests green means ready to ship.” | Misses blocked tests, untested risks, recovery, and support readiness. | Evaluate results by risk and dedicated readiness checks. |
| “A demo with clean data proves fitness.” | Misses error states, exceptions, permissions, and real load. | Representative data/conditions; boundary, exception, and risk tests. |
| “Everyone agreed verbally, no record needed.” | Cannot trace criteria, exceptions, or authority. | Save decisions, evidence, versions, and owners. |
| “User feedback during UAT means developers coded it wrong.” | Confuses defects with new needs; sparks conflict. | Classify new requirements/gaps/defects; review scope. |
| “More stakeholder sign-offs means safer.” | Slows decisions, blurs accountability. | Pick right people to consult and one decision owner per scope. |

## 14. Practice: Planning Validation for a Refund Feature

### Context

A ticketing platform adds a **refund request** feature. Initial rules:

- Paid customers can request a refund before a business-defined deadline.
- When approved, the system must update ticket status and send a notification.
- Support agents can check refund status to answer customers.
- When the payment gateway is slow or failing, the UI must not falsely claim completion.

Team roles: PO, BA, passenger rep, support agent, QA, developer, SRE, and security specialist.

### 14.1. Tasks

1. Identify **who provides requirements**, **who executes checks directly**, **who is consulted**, and **who decides business acceptance**.
2. Write at least **four verifiable acceptance criteria**, including one exception case.
3. Choose **two UAT scenarios** and **two technical/integration scenarios**, explaining why each type of evidence is needed.
4. Suppose UAT passes normal refund flows yet gateway timeout has not been tested. Would you accept the release? What is needed before deciding?
5. Suppose QA and PO disagree: QA finds the screen says “Refunded” when the partner has only acknowledged receipt of the request; PO says “users want a simple message.” Show how to clarify evidence, risks, and decision authority.

### 14.2. Suggested Solution

**Role split:** BA/business owner clarifies deadlines, eligibility, states, and reconciliation; user reps and support check wording/experience; QA designs/runs tests and compiles evidence; developers check logic and partner contracts; SRE checks monitoring/recovery; security assesses refund-data access. PO owns business acceptance within **delegated organizational authority**. Release owner may need separate deployment approval.

**Example criteria:**

| ID | Acceptance Criterion | Who Confirms Meaning |
|---|---|---|
| RF-01 | Eligible users can submit a refund request and receive a tracking ID. | PO, BA, user rep. |
| RF-02 | Ineligible users get a rule-based explanation without creating an invalid refund request. | BA/business, support, PO. |
| RF-03 | When the partner only confirms **receipt** of the request, the system does not display it as **payout completed**. | Business/finance, PO, users, partner. |
| RF-04 | Upon receiving completion evidence, ticket and refund statuses update consistently per approved workflow. | Business/finance, engineering, support. |
| RF-05 | Unauthorized users cannot query another person's refund info. | Data/security owner. |
| RF-06 | On timeout, the system preserves a reconcilable state with clear lookup/support guidance. | Business, support, operations, PO. |

**Proposed UAT:** (1) eligible customer submits refund, tracks it, and understands each status; (2) ineligible customer or timeout case understands the reason and next step. Observe real users and support agents, not just HTTP status codes.

**Proposed integration tests:** (1) partner returns “received” prior to completion, app preserves intermediate status properly; (2) timeout retries do not create two invalid refund requests or two payouts for the same transaction per contract. Evidence needs API states, test data, correlation IDs, and sandbox reconciliation results.

**Decision when missing timeout tests:** Insufficient evidence to conclude the whole feature is safe. Assess risk, request a test environment or suitable alternative evidence; owner decides per authority and mandatory policies. You may propose limiting release scope, but only if mitigations and risk-acceptance authority are clearly confirmed.

**When PO and QA disagree:** Gather the partner contract proving “received” differs from “completed”; use test transactions to verify actuals; have users/support evaluate comprehension; analyze the risk of customers acting wrongly believing money arrived. Align wording with actual states, update acceptance criteria and tests; escalate unresolved risks to the right authority rather than merely arguing phrasing.

### 14.3. Self-Check Questions

1. Why might QA report passing tests yet the PO not accept the result?
2. Does UAT equal all of validation? Why or why not?
3. In RACI, what is the difference between **R** and **A**?
4. When someone says “the UI is confusing”, what additional data turns that comment into usable evidence?
5. For a refund-rule test, who helps define the oracle and who helps automate the check?
6. How should conflicting expecteds from two stakeholders be handled?
7. Can business feature acceptance and release approval sit with two different people?
8. Why does successful sandbox evidence not automatically prove the system runs fine at production traffic?

**Guided Answers:** (1) Tests only verify within executed scope; needs, exceptions, operational conditions, and risks remain. (2) No; validation spans from needs discovery to post-release measurement. (3) R executes the work; A holds ultimate accountability for output/decision. (4) Task, representative users, usage conditions, observations, impact level, and evaluation criteria. (5) BA/business/rule owners confirm the oracle; QA/developers implement the test. (6) Turn conflict into concrete examples, verify rule source and authority, record versioned changes, then update tests. (7) Yes, depending on organizational delegation. (8) Environments, data, load, dependencies, and operational behavior differ; evidence must match the conclusion's scope.

## 15. Checklist When Inviting Stakeholders to Validate Results

- [ ] Clearly stated **which users**, **which tasks**, and **which real outcomes** must be achieved?
- [ ] Separated validation goals from technical verification checks?
- [ ] Included **suitable user and business representatives**, not just managers?
- [ ] Identified requirement owners, test oracle owners, and acceptance decision authority?
- [ ] Consulted relevant specialists (operations, support, security, partners...) based on risk?
- [ ] Acceptance criteria cover conditions, exceptions, and observable expected results?
- [ ] Every key risk has test conditions, an owner, and matching evidence?
- [ ] UAT data, accounts, devices, configurations, and environments are sufficiently representative?
- [ ] Distinguished pass/fail/blocked results from accepted/rejected/deferred decisions?
- [ ] Records capture scope, version, results, unresolved bugs, and untested areas?
- [ ] Where disagreements arise, recorded rule sources, risk analysis, and decision level?
- [ ] Post-release feedback mechanisms exist to verify whether the product truly achieved its goal?

---

**Key Takeaway:** **Validation is neither one person's signature nor a total count of passing tests.** Users clarify experience; business defines rules and value; the PO coordinates goals and decisions within delegated scope; QA supplies testing evidence; developers and operations explain technical feasibility, deployment readiness, and recovery; security, support, or partners contribute relevant constraints. When **goals → acceptance criteria → tests → evidence → decisions** are tied to the right people, the team has grounds to confirm that the product not only runs right, but also serves the right needs.
