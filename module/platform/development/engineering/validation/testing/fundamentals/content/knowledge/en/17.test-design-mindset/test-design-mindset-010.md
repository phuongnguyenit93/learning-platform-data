# Checklists and Risk-Area Guiding Questions

> **Chapter: Test Design Mindset** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> When designing tests, the useful question is not "how many more cases should we write?" but "what could go wrong, what would the impact be, and what evidence will expose it?" Risk-area checklists help testers, developers, and business stakeholders systematically review defect-prone spots: requirements, data, rules, state, permissions, integrations, timing, UI, performance, and environments. Checklists do not replace context-driven analysis; they are prompting question sets to avoid missing key assumptions and to prioritize tests by risk.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how to use risk-area checklists to broaden test design thinking.
2. Distinguish guiding checklists from test cases, test bases, test oracles, and test execution checklists.
3. Ask useful questions across areas: requirements, data, logic, state, authorization, integrations, timing, UI, performance, security, and operations.
4. Turn a risk question into a claim, test condition, test case, and observable expected result.
5. Prioritize questions by likelihood, impact, detectability, and blast radius.
6. Avoid applying checklists mechanically, creating redundant tests, or treating checked boxes as proof of quality.
7. Apply checklists in refinement, test design reviews, exploratory testing, and pre-release assessments.

## 2. What Is a Risk-Area Checklist?

A **risk-area checklist** is a collection of guiding questions grouped by dimensions that can make a product wrong, unsafe, hard to use, or hard to operate. It helps test designers:

- Surface unclarified assumptions.
- Examine problems from multiple angles instead of testing only the happy path.
- Find boundary scenarios, exceptions, and side effects.
- Identify where evidence is needed at unit, integration, system, or acceptance levels.
- Collaborate with business analysts, developers, operations, and user representatives using concrete questions.

A checklist is a **prompting and review tool**, not a complete list of test cases. A question like "what happens if the request is sent twice?" must be analyzed against requirements, data, state, and oracles before becoming a test case.

### 2.1. Distinguishing Types of Checklists

| Type | Question it answers | Example |
| --- | --- | --- |
| **Risk-area checklist** | Which areas might harbor risks needing attention? | Permissions, data, integrations, state, performance |
| **Test design checklist** | Have enough conditions and design techniques been considered? | Boundaries, equivalence classes, negative cases, state transitions |
| **Test execution checklist** | What must be verified before/during/after running? | Build, environment, data, logs, cleanup |
| **Release checklist** | Which evidence and criteria are needed before handover? | Defects, risk-based coverage, security, readiness |
| **Test case** | Given concrete preconditions and data, what steps run and what is expected? | TC-LOGIN-04: locked account receives no session |

Checklists link together naturally. For instance, "can an unauthorized user view the data?" belongs to the risk-area checklist; it then becomes a test condition and one or more test cases; at run time, the execution checklist verifies accounts, roles, and data are ready.

### 2.2. Do Not Use Checklists as Absolute Coverage Formulas

Checking every item in a checklist does not prove testing is complete. An item may not apply to the product; a product-specific risk might not appear on a generic checklist; a written test lacking a sound oracle still yields untrustworthy evidence.

Record explicitly:

- Which items apply and why.
- Which items do not apply and why.
- Which items need further clarification.
- Which risks are tested, by which tests, and at which levels.
- Which risks lack evidence and who decided to accept them.

## 3. Process for Using Checklists in Test Design

A straightforward six-step process:

1. **Understand objectives:** who does the feature serve, what problem does it solve, and which outcomes matter?
2. **Define boundaries:** which components, APIs, data, roles, dependencies, and environments are involved?
3. **Review risk areas:** use the question groups below to uncover assumptions, exceptions, and failure points.
4. **Prioritize:** weigh likelihood, impact, and detection difficulty.
5. **Convert to tests:** specify conditions, data, actions, oracles, expected results, and observation points.
6. **Review and update:** discuss with relevant peers; when requirements or architectures change, update questions and tests together.

```mermaid
flowchart TD
    A["Objectives / requirements"] --> B["Identify boundaries and context"]
    B --> C["Review risk-area checklist"]
    C --> D["Capture claims, assumptions, and open questions"]
    D --> E["Prioritize by risk level"]
    E --> F["Design test conditions / test cases / oracles"]
    F --> G["Review and execute"]
    G --> H["Assess evidence and residual risk"]
    H --> I["Update checklist, tests, and decisions"]
```

## 4. Risk Area 1 — Requirements, Rules, and Acceptance Criteria

Ambiguous or conflicting requirements can cause both tests and implementation to misunderstand the goal. Before designing tests, distinguish what has been decided from what remains an assumption.

### Guiding Questions

- What is the user or business objective to achieve?
- Which users, roles, or systems invoke this feature?
- What are the input rules, preconditions, and postconditions?
- Do terms like "fast," "valid," "sufficient," "best," or "successful" have measurable definitions?
- Are there exceptions, precedence policies, or rules by customer type/region?
- Do requirements conflict with contracts, regulations, or other behaviors?
- Who holds decision authority when stakeholders interpret things differently?
- Are acceptance criteria and oracle sources approved?
- Do requirements have IDs, versions, effective dates, and links to tests?

### Example

The requirement "large orders get free shipping" is not clear enough. Ask:

- Is "large order" calculated before or after discounts?
- What is the threshold, and is the exact threshold value inclusive?
- Does it apply to all regions and delivery methods?
- Are any product types or campaigns excluded?

Only after receiving approved answers can the team build reliable expected results. Never invent thresholds from personal intuition.

## 5. Risk Area 2 — Input Data and Boundary Values

Data is more than a few sample values. It can trigger logic branches, mutate state, create security bugs, or expose limit defects.

### Guiding Questions

- What are the supported minimum and maximum values?
- Are values just below, exactly at, and just above thresholds tested?
- How are empty, null, missing-field, wrong-type, or malformed inputs handled?
- Are there duplicate, non-unique, or unusually ordered values?
- Are there Unicode, Vietnamese diacritics, emoji, whitespace, special characters, or very long inputs?
- How are units, precision, rounding, and currency conversions defined?
- Can data change between read time and write time?
- Is historical data compatible with new schemas or rules?
- Is there sensitive data requiring masking, synthetic generation, or restricted access?
- Can test data be recreated and cleaned up safely?

### Turning Questions into Tests

For a 500,000 VND free-shipping threshold after discounts:

| Test condition | Data | Expected result per hypothetical policy |
| --- | ---: | --- |
| Below threshold | 499,999 | Shipping fee charged |
| Exact threshold | 500,000 | Free shipping |
| Above threshold | 500,001 | Free shipping |
| Negative subtotal or bad data | -1 or non-numeric string | Reject per contract; do not create valid order |

Values and expected results must match actual policy. For money, confirm storage units, taxes, discount order, and rounding rules.

## 6. Risk Area 3 — Logic, Conditions, and Calculations

Logic defects hide in conditions, operators, processing order, formulas, default branches, or combinations of rules.

### Guiding Questions

- Are any conditions omitted or inverted?
- Are all conditional branches, switches, and precedence rules tested?
- If two conditions both hold true, which rule takes precedence?
- Do boundary conditions use `>` vs. `>=`, `AND` vs. `OR` properly?
- Do calculations risk overflow, underflow, division by zero, or precision loss?
- Does the order of applying discounts, taxes, fees, and limits alter results?
- On what basis were default values chosen?
- Do any rules depend on state or time?
- Could a change break logic in another area?

### Example

Rule: a member may borrow books when the account is not blocked and active loans are below the loan limit.

```python
def can_borrow(active_loans: int, loan_limit: int, blocked: bool) -> bool:
    return not blocked and active_loans < loan_limit
```

Questions expanding tests:

- Can a blocked account with 0 active loans borrow?
- Active loans exactly equal to loan limit?
- Active loans exceeding limit due to legacy data?
- Loan limit equal to 0?
- Can negative loan counts ever occur?
- Does the rule vary by membership tier?

Example test:

```python
import pytest


@pytest.mark.parametrize(
    ("active_loans", "loan_limit", "blocked", "expected"),
    [
        (0, 3, False, True),
        (2, 3, False, True),
        (3, 3, False, False),
        (4, 3, False, False),
        (0, 3, True, False),
    ],
)
def test_borrow_eligibility(active_loans, loan_limit, blocked, expected):
    assert can_borrow(active_loans, loan_limit, blocked) is expected
```

This illustrates simple logic. If policy leaves negative counts or zero limits undefined, clarify before asserting expected outcomes.

## 7. Risk Area 4 — State and Business Flows

State defects typically arise from out-of-order operations, forbidden transitions, repeated processing, or skipped mandatory steps.

### Guiding Questions

- What are the object's valid states?
- Which states can transition to which states?
- Are there forbidden transitions?
- Which conditions must hold before transitioning?
- If an intermediate step fails, does state roll back or compensate?
- Do repeated requests create repeated effects?
- Can users operate concurrently on the same object?
- Does displayed state stay in sync with persisted state?
- Are there intermediate states such as PENDING, PROCESSING, or UNKNOWN?
- On timeout, how does the system know whether the operation succeeded?

### Example: Order States

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: confirm order
    PENDING_PAYMENT --> PAID: valid payment
    PENDING_PAYMENT --> CANCELLED: cancel per policy
    PAID --> FULFILLING: start processing
    FULFILLING --> SHIPPED: hand off to carrier
```

The checklist can lead to tests:

- Disallow moving DRAFT straight to SHIPPED if workflow forbids it.
- Duplicate payment callbacks create no extra logical transactions.
- Timeouts do not jump to concluding payment failed while state remains undetermined.
- PAID orders cannot revert to PENDING_PAYMENT without an explicit rule.
- Order cancellation handles reservations and refunds per policy.

## 8. Risk Area 5 — Authorization, Security, and Privacy

A flow can work smoothly for legitimate users yet harbor a critical defect if unauthorized users can access data or actions.

### Guiding Questions

- Who may view, create, edit, delete, or approve data?
- Do permissions depend on role, owner, tenant, organization, or object attributes?
- Can a user access another user's data by swapping IDs?
- Does the API enforce permissions server-side, or merely hide UI buttons?
- How are expired, invalid-signature, revoked, or under-scoped tokens handled?
- Does sensitive data leak in responses, logs, URLs, or messages?
- Can validation be bypassed via direct API calls?
- Do critical actions produce audit logs capturing who acted?
- Are rate limits, brute force, and feature abuse controlled?
- Under what policies is data stored, transmitted, and deleted?

### Example

User A has no permission to view user B's orders. Tests should not stop at verifying the UI hides links. Call the API directly with B's order ID, verify responses leak no data, and confirm state remains unchanged. In multi-tenant systems, check tenant boundaries in both APIs and queries.

Specialized security testing must follow organizational policies and authorized procedures. This checklist surfaces questions rather than replacing dedicated security reviews.

## 9. Risk Area 6 — Integrations, Contracts, and Dependencies

Defects emerge at boundaries even when individual components pass isolated checks.

### Guiding Questions

- Do components send the right fields, types, units, and identifiers?
- Do contract/API/event schemas match versions?
- Are status codes and error structures handled accurately?
- Do timeouts, retries, circuit breakers, and fallbacks follow policy?
- Can events arrive duplicated, delayed, or out of order?
- How does the system handle unavailable dependencies?
- How are data mappings and timezone/currency conversions handled?
- Are there distributed transactions, eventual consistency, or compensation mechanisms?
- How do sandboxes/mocks differ from real production systems?
- Are correlation IDs present to trace logs across services?

### Example

Order Service calls Payment Gateway:

- What happens if the gateway times out after receiving the request?
- Do retries use an idempotency key?
- If a success callback arrives before the synchronous response, what is the final state?
- Do duplicate callbacks double-charge?
- Are callbacks with bad signatures rejected and logged?
- Do amount and currency match the order?

A unit test with mocks does not prove real integration works. Document what is real, what is simulated, and what evidence remains missing.

## 10. Risk Area 7 — Timing, Concurrency, and Asynchronous Processing

Timing and event ordering can alter results even for identical business inputs.

### Guiding Questions

- Does behavior depend on deadlines, timezones, calendars, or holidays?
- What happens right at the expiration instant?
- Can application and dependency clocks skew?
- What happens when two users update the same resource concurrently?
- Do retries after timeouts create duplicate effects?
- Can events arrive early, late, or multiple times?
- What is the SLA for asynchronous processing?
- Are tests relying on fixed sleeps prone to flakiness?
- Is data immediately consistent or eventually consistent?
- Can behaviors be reproduced via simulated clocks, barriers, or concurrency tests?

### Example

Two users simultaneously reserve 4 units when stock is 5. Tests must verify total reserved never exceeds 5, only valid requests succeed, and failing orders leave no unauthorized side effects. A sequential unit test cannot prove safety under concurrent access.

## 11. Risk Area 8 — UI, Usability, and Accessibility

A feature can be logically accurate while leaving users unable to tell what state they are in, find actions, or operate it with required devices or interaction methods.

### Guiding Questions

- Can users tell where they are and what step comes next?
- Are labels, buttons, messages, and units unambiguous?
- Are loading, success, empty, and error states represented?
- Could users submit twice because buttons stay unlocked or feedback lags?
- Is content clipped, obscured, or overflowing at target screen sizes?
- Is it usable via keyboard and assistive technologies per applicable standards?
- Is color the sole cue conveying state?
- Are focus management, tab order, labels, and error messages appropriate?
- Do language, dates, numbers, and currency formats match locale?
- Is confirmation requested before destructive or hard-to-undo actions?

### Example

After adding an item to cart, the API succeeds yet the UI fails to update the count or message. Technical tests pass at the API level while system/acceptance tests reveal users do not realize the action finished. Verify both actual state and perceivable state.

## 12. Risk Area 9 — Performance, Load, and Resources

A feature that works for one user can slow down or fail under many concurrent users, large datasets, or constrained resources.

### Guiding Questions

- What target response times and percentiles are committed?
- What throughput must be sustained under expected load?
- How does the system behave when load exceeds limits?
- Are memory, CPU, DB connections, threads, or queues at risk of exhaustion?
- Does a query degrade sharply as data grows?
- Are there limits on file sizes, payloads, or batch sizes?
- Are backpressure, rate limiting, or graceful degradation implemented?
- Does the service recover after load spikes?
- How does external dependency latency impact behavior?
- Under what environment and configuration were thresholds defined?

### Example

If requirements specify search API p95 must not exceed 800 ms under 200 concurrent requests on a defined configuration, tests must record dataset, warm-up duration, measurement window, environment, and percentile calculation. Numbers here are illustrative; real thresholds must be approved. Never judge performance from a single API call.

## 13. Risk Area 10 — Compatibility, Configuration, and Deployment

Defects can stem from browsers, devices, runtime versions, feature flags, schemas, or deployment mechanics.

### Guiding Questions

- Which browsers, OSes, devices, and resolutions are supported?
- Must older APIs or client versions stay compatible?
- Can toggling feature flags create broken states?
- Where do dev, test, staging, and production configurations diverge?
- Do migrations run in order with rollback/forward recovery?
- Can rolling deploys running two versions simultaneously break contracts?
- Are secrets, certificates, endpoints, and permissions configured properly?
- Can stale caches or old-version data cause errors?
- Is recovery possible after a bad deploy?
- Which smoke tests confirm a build is ready for deeper testing?

### Example

An API renames a response field. The new web client works while older mobile clients still depend on it. Verify contract/version compatibility, rollout safety, and mixed-version coexistence. Testing only the latest client does not prove compatibility.

## 14. Risk Area 11 — Resilience, Observability, and Operations

Software must handle failures gracefully and emit enough telemetry for operations teams to understand system health.

### Guiding Questions

- When a dependency goes down, does the system fail fast or hang forever?
- Are retries bounded without causing duplicate effects?
- Are fallbacks or degraded modes defined?
- Do logs give sufficient context without exposing sensitive data?
- Are appropriate metrics, traces, alerts, and correlation IDs present?
- Can backups restore data meeting RPO/RTO?
- Are rollback/roll-forward procedures and owners defined?
- How are queue backlogs or dead-letter messages detected?
- After incidents, does the system return to a consistent state?
- Are runbooks and incident procedures updated?

### Example

If an email provider goes down, the system may keep events in a queue and retry per policy. Tests should verify orders remain valid, duplicate notifications do not go out after recovery, and failures surface in metrics/alerts. Checking only that the create-order API returned success is insufficient.

## 15. Risk Area 12 — Observation, Oracles, and Evidence

Tests are useful only when the team knows what grounds the verdict.

### Guiding Questions

- Which requirement/contract/decision supplies the expected result?
- Does the oracle match the right version and approver?
- Are there trustworthy observation points for postconditions?
- Does the test check only HTTP status or UI messages while ignoring data?
- Are assertions overly coupled to uncommitted implementation details?
- Can timing or unstable data trigger false positives?
- Can untriggered error branches cause false negatives?
- Are logs/traces/screenshots linked to the test run and build?
- Are mocked tests being interpreted beyond their scope?
- When outcomes are ambiguous, should status be blocked/pending clarification instead of fail?

### Example

An API returns HTTP 201 on order creation. The oracle may further require: valid order ID, persisted order, accurate total, created reservation, and proper initial state. Not every test needs direct DB reads, yet observation points must reliably substantiate the claim under test.

## 16. Risk Area 13 — Maintenance, Change, and Regression

Tests can go stale or stop catching defects as the product evolves.

### Guiding Questions

- Which tests are impacted when requirements, schemas, APIs, or dependencies change?
- Do expected results still match current policy?
- Are legacy tests asserting internal details that changed legitimately?
- Do fixed defects have regression tests reproducing their root cause?
- Do flaky or skipped tests have owners and resolution deadlines?
- Do redundant tests slow suites down without adding evidence?
- Are test data and fixtures version-controlled?
- Is requirement–risk–test–defect–build traceability maintained?
- If a test is removed, which risk loses coverage?
- Is the suite reviewed periodically against real risks and defect escapes?

## 17. Synthesizing Checklists into a Risk-Based Test Plan

Do not turn every question into a separate test case. Pick questions capable of changing decisions, then link them to risks and evidence.

### 17.1. Example: Ordering Feature

Suppose the feature lets buyers order items, apply discounts, and pay via an external gateway.

| Risk area | Priority question | Test condition / evidence | Suggested level |
| --- | --- | --- | --- |
| Requirements | In what order is total calculated? | Confirm discount, tax, fee rules, and oracle | Review / acceptance criteria |
| Data | Quantity 0, negative, or exceeding stock? | Validation and boundary cases | Unit / API |
| Logic | Subtotal right at discount threshold? | Below / at / above threshold | Unit / component |
| State | Can an order mark PAID without payment confirmation? | Allowed / forbidden transitions | Unit / integration |
| Authorization | Can another user view the order? | Cross-owner / cross-tenant access | API / system security |
| Integration | Gateway times out after receiving request? | Retries, idempotency, and state reconciliation | System integration |
| Concurrency | Two requests buy the last unit? | Inventory invariant and confirmed order count | Integration / system |
| UX | Does buyer know order awaits payment? | Task observation and status messaging | System / acceptance |
| Performance | Does checkout meet SLA? | Approved load profile and percentiles | Performance / system |
| Operations | Is gateway outage observable? | Alerts, queues, retries, and recovery | Operational / system |
| Oracle | Does every expected result have a basis? | Requirement ID, version, decision, and evidence | Test review |
| Regression | What flows break when fee rules change? | Impact analysis and regression suite | Multiple levels |

### 17.2. Risk-Based Prioritization

A simple scoring aid helps rank questions:

\[
\text{Risk Priority} = \text{Likelihood} \times \text{Impact}
\]

Where:

- **Likelihood:** probability the defect occurs in the current context.
- **Impact:** consequences if it occurs across users, business, data, security, and operations.

Illustrative 1–5 scale:

| Score | Likelihood | Impact |
| ---: | --- | --- |
| 1 | Rare | Minor effect, workaround exists |
| 2 | Unlikely | Limited impact |
| 3 | Possible | Disrupts one workflow or user group |
| 4 | Likely | Major impact, data or transaction loss |
| 5 | Very likely | Severe financial, security, safety, or core-operation impact |

Example:

| Risk | Likelihood | Impact | Score | Illustrative priority |
| --- | ---: | ---: | ---: | --- |
| Duplicate payment on repeated callback | 3 | 5 | 15 | High |
| Alignment off on seldom-used page | 2 | 1 | 2 | Low |
| Users unable to place orders | 3 | 5 | 15 | High |
| Internal report loads slower than target | 3 | 2 | 6 | Medium |

Scores assist discussion rather than replacing judgment. Low-likelihood risks with catastrophic impact may still mandate testing. Teams should agree on scales, priority thresholds, and who holds risk-acceptance authority.

### 17.3. From Question to Test Case

Example question: "Do duplicate payment callbacks create duplicate transactions?"

| Element | Content |
| --- | --- |
| Risk ID | R-PAY-07 |
| Claim | One logical transaction is recorded at most once |
| Test condition | Same payment reference and callback payload sent twice |
| Preconditions | Order in PENDING_PAYMENT; first callback valid |
| Actions | Send callback once, then resend identical callback |
| Oracle | Approved idempotency rule and callback contract |
| Expected result | One logical transaction; order state not processed twice |
| Observation points | Payment record, order state, event/audit logs |
| Level | System integration; supplement with unit/component tests for idempotency logic |

## 18. Using Checklists in Team Activities

### 18.1. In Refinement

Testers and developers use checklists to ask questions before coding:

- Which rules remain unclear?
- Which states and exceptions need confirmation?
- Are there external dependencies or security risks?
- From which sources can expected results be determined?
- Which data and environments need advance preparation?

Desired outputs are clearer requirements, acceptance criteria, and owner-assigned questions—not writing all test cases upfront.

### 18.2. In Test Design Reviews

Reviews focus on:

- Do tests protect critical risks?
- Are there duplicate tests or missing assertions?
- Are boundary data, negative cases, and states included?
- Do test levels match where defects can occur?
- Are oracles independent and trustworthy?
- Which parts are mocked or out of scope?

### 18.3. In Exploratory Testing

Checklists serve as maps to broaden exploration. When an unexpected answer surfaces:

1. Record action, data, and state.
2. Describe actual behavior.
3. Locate relevant requirement/oracle.
4. Form hypotheses about defects or spec gaps.
5. Reproduce and gauge impact.
6. Log outcomes and open questions.

Do not immediately log every odd observation as a defect; verify against active requirements and confirm conditions.

### 18.4. Before Release

Use checklists to check:

- Do high risks have evidence?
- Which severe defects remain open?
- Do blocked/not-run tests affect the decision?
- Which areas were verified only via mocks or sandboxes?
- Do security, performance, operational readiness, and acceptance have adequate evidence?
- Who has authority to accept residual risks?

## 19. Mistakes When Using Checklists

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Checking every box without evidence | Creates false sense of thoroughness | Link each key item to risk/test/evidence |
| Turning every question into a test case | Bloated, redundant, hard-to-maintain suite | Select questions capable of shifting decisions by risk |
| Using one generic checklist for all products | Misses domain-specific risks or adds noise | Tailor to domain, architecture, users, and environment |
| Checking only successful paths | Misses bad data, permissions, retries, and exceptions | Probe negative, boundary, state, and failure paths |
| Omitting N/A markings | Reviewers cannot tell if skipped deliberately or forgotten | Mark N/A with justification |
| Treating risk scores as absolute truth | Masks rare yet catastrophic risks | Pair quantitative scores with expert review |
| Failing to update checklists | Outdated questions miss emerging risks | Review after incidents, changes, and defect escapes |
| Using checklists instead of oracles | Expected results remain vague | Locate authoritative sources and get rules approved |

## 20. Practice Exercises and Reference Answers

### Exercise 1 — Selecting Risk Areas

A login feature supports email, password, and multi-factor authentication.

**Question:** Name at least six risk areas and one question for each.

**Suggested Answer:**

- Requirements: can locked accounts recover login access?
- Data: how are uppercase emails, whitespace, or bad formats handled?
- Logic: how many failed attempts trigger lockout?
- State: can a previously used OTP be reused?
- Security: can unauthorized actors enumerate existing accounts?
- Timing: at what exact timestamp does an OTP expire?
- Integration: what happens to session state if the identity provider times out?
- UX: do messages guide users without leaking sensitive info?

### Exercise 2 — Turning a Question into a Test

Question: "Can a non-owner view an order by swapping the order ID?"

**Task:** Write preconditions, actions, oracle, expected result, and observation points.

**Suggested Answer:**

- Preconditions: users A and B own separate orders; A has no support privileges.
- Actions: log in as A, call the detail API using B's order ID.
- Oracle: ownership policy and API authorization rules.
- Expected: rejected per contract, returns no order data, and leaves state unaltered.
- Observation points: response, audit log, and unmodified records.

### Exercise 3 — Distinguishing Checklists from Test Cases

Checklist item: "Tested duplicate requests?"

**Question:** Why is this not a complete test case yet?

**Suggested Answer:** It lacks preconditions, data, concrete actions, expected results, and oracles. Clarify which request repeats, within what timing/state window, which side effects must not duplicate, and where to observe them.

### Exercise 4 — Prioritizing Risks

Two risks:

- A: color glitch on a rarely used page, likelihood 4, impact 1.
- B: double payment on duplicate callback, likelihood 2, impact 5.

**Question:** By likelihood × impact, how should they rank? What else should be considered?

**Suggested Answer:** A = 4, B = 10, so B scores higher. Despite lower likelihood, high financial impact prioritizes B. Teams must also weigh compliance rules, detectability, and severity—never rely solely on multiplication.

### Exercise 5 — Finding Missing Risk Areas

A checkout test suite has unit tests for total calculation and a UI test for order creation. It lacks tests for callbacks, retries, authorization, or timeouts.

**Question:** Which areas need considering?

**Suggested Answer:** Payment integration, order states, idempotency, duplicate/late callbacks, authorization, timeouts, data integrity, and payment postconditions. Select tests by contract and risk rather than creating arbitrary variants without basis.

### Exercise 6 — Handling N/A Items

A checklist includes "multi-tenant support," yet the application serves only one isolated organization.

**Question:** Should you delete the item silently?

**Suggested Answer:** Mark it N/A with justification grounded in confirmed architecture/scope. If multi-tenancy could emerge later, document it as a current scope assumption and revisit if architecture changes.

### Exercise 7 — From Checklist to Regression

A defect occurred where an order was confirmed even though inventory reservation failed.

**Question:** How should checklists and test suites be updated?

**Suggested Answer:** Add questions on transition ordering, rollback/compensation, timeouts, and reservation postconditions. Add regression tests at component integration and system levels verifying orders do not mark CONFIRMED when reservation fails; add unit tests for state-transition logic if isolatable.

## 21. Practical Checklist for Test Designers

- [ ] User goals, business rules, and scope are understood.
- [ ] Requirement sources, versions, and decision owners are verified.
- [ ] Valid, boundary, wrong-type, duplicate, and sensitive data are considered.
- [ ] Logic, rule precedence, defaults, and exceptions are reviewed.
- [ ] Valid states, forbidden transitions, and side effects are identified.
- [ ] Roles, ownership, tenants, and data leakage are examined.
- [ ] Contracts, dependencies, timeouts, retries, and integrations are mapped.
- [ ] Timing, concurrency, idempotency, and asynchronous processing are considered.
- [ ] UI, usability, accessibility, and locale are examined.
- [ ] Performance thresholds and measurement conditions are defined where applicable.
- [ ] Configuration, compatibility, deployment, and recovery are considered.
- [ ] Every key risk has test conditions, oracles, and observation points.
- [ ] Prioritized by risk with N/A and blocked reasons recorded.
- [ ] Reviewed for duplicate tests, missing assertions, and mock-only assumptions.
- [ ] Evidence and residual risks are documented for upcoming decisions.

---

## Takeaway

Risk-area checklists are question sets that expand a test designer's view beyond the happy path. Review requirements, data, logic, state, authorization, integrations, timing, UI, performance, configuration, operations, and oracles. Turn key questions into grounded claims, test conditions, test cases, and expected results; prioritize by likelihood and impact. Checklists never replace test bases, oracles, context-driven analysis, or execution evidence. Checking off an item does not mean the risk is controlled. A valuable checklist helps teams **ask the right questions, pick the right tests, and see clearly which risks remain unproven**.
