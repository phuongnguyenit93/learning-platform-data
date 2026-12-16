# Analyzing Changes to Identify Potentially Affected Areas

> **Chapter:** Run Purposes  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels and types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating coverage by risk.

## 1. Why Analyze Impact Before Selecting Test Runs?

A team developing a movie ticketing platform receives a change request: reduce seat hold duration from 10 minutes to 8 minutes. A developer updates the constant in the booking service and updates the countdown timer in the UI. Unit tests for the timeout function all pass.

Can the team just re-run the two updated unit tests and release?

Not enough. This change can affect:
- Server rules determining expiration time.
- The background job releasing seats.
- APIs returning hold expiration time.
- UI countdowns and notifications.
- Payment flows started close to expiration.
- Late-arriving payment callbacks.
- Customer support reports and stuck-order handling procedures.
- Test data, fixtures, documentation, and acceptance criteria.

If only the directly modified code is tested, the team can miss failures in dependent components. If the entire test suite is run for every minor change, time and cost increase, feedback slows down, and many minimally relevant tests are executed repeatedly.

**Change impact analysis** is the activity of identifying artifacts, functions, data, components, interfaces, processes, and risks that may be affected by a change. Analysis results help select an appropriate testing scope: confirming what was changed, regression testing related areas, and expanding when required by risk.

The goal is not to predict every impact with 100% precision. The goal is to build an evidence-based rationale regarding:
1. What changed?
2. What depends on it directly or indirectly?
3. What failures could occur?
4. What evidence needs to be collected?
5. Which test runs need to execute, where, and in what order?
6. What remains unverified?

### Learning Objectives

After this lesson, learners can:

- Explain the purpose and outputs of change impact analysis.
- Classify changes across requirements, code, configuration, data, dependencies, and infrastructure.
- Trace from a change to related components, APIs, data, user journeys, and test cases.
- Distinguish direct impact, indirect impact, and areas with risk despite lacking explicit links.
- Select confirmation tests, targeted regression, broader regression, or smoke tests according to purpose.
- Prioritize tests by impact, likelihood, uncertainty, and evidence quality.
- Document assumptions, untested areas, test selection rationale, and residual risks.

## 2. What Change Impact Analysis Is and Is Not

Impact analysis starts with a sufficiently clear description of the change, then traces relationships that could alter product behavior or quality.

| Activity | Question | Example |
|---|---|---|
| Change analysis | What specifically changed and why? | Seat hold duration changed from 10 to 8 minutes by business decision. |
| Impact analysis | Which artifacts and behaviors may be affected? | Booking service, scheduler, API, UI, payment callback, reports. |
| Risk assessment | If that area fails, what are the consequences and likelihood? | Seats released early, customers lose seats during payment, callbacks create inconsistent state. |
| Test selection | What evidence can detect related failures? | Boundary unit tests, expiry integration tests, near-expiry payment system tests. |
| Test execution | Do selected tests meet expected results? | Record pass/fail/blocked/not run by build and environment. |

Change impact analysis is **not**:
- Merely reading the modified lines of code.
- Running every test without reason or prioritization.
- Relying solely on the list of files in a commit.
- Claiming that unlisted areas are guaranteed to be unaffected.
- Replacing requirements review, risk analysis, or release assessment.
- A one-time task ignored when new changes arrive on the same development branch.

Good analysis is an iterative process: as code reviews, tests, defects, or new changes surface more information, the team updates the impact map and test scope.

## 3. Identifying the Exact Change

Before looking for impacted areas, you must understand the change. A description like "improve seat holding process" is insufficient for test selection.

### 3.1. Information to Gather

| Information | Question to Answer |
|---|---|
| Change ID | Which request, ticket, pull request, or release note ID? |
| Reason | User need, defect, security, performance, or technical change? |
| Before/after behavior | What did the system do before, and what must it do after? |
| Scope | Which modules, APIs, platforms, tenants, or user groups? |
| Conditions | When does the new behavior apply? Are there feature flags or configs? |
| Compatibility | Do old consumers, data, or clients continue working? |
| Dependencies | Which services, libraries, providers, or environments are involved? |
| Constraints | Which deadlines, policies, standards, SLAs, or legal requirements apply? |
| Approver | Who owns the requirements, design, and risk acceptance decisions? |

### 3.2. Comparing Before and After States

Example change request:

**CR-HOLD-08 — change seat hold duration from 10 minutes to 8 minutes.**

- Before: server sets `expiresAt = heldAt + 10 minutes`.
- After: server sets `expiresAt = heldAt + 8 minutes`.
- UI displays remaining time based on the expiration timestamp returned by the server.
- Upon expiration, the seat can be reclaimed according to business rules.
- Payments started before expiration must be handled according to approved policy.
- Payment callbacks arriving after expiration must have clear rules.

Open question: if a customer starts paying at 7:59 but the success callback arrives at 8:05, how is the order handled? Do not assume the result yourself. This is a point the business owner must decide before writing expected results.

### 3.3. Distinguishing Behavioral Changes from Internal Changes

- **Behavioral change:** users or consumers observe different results than before.
- **Internal change:** refactoring, optimization, or structural change aiming to preserve external behavior.
- **Configuration change:** behavior may vary by environment, tenant, feature flag, or deployment value.
- **Dependency change:** library, runtime, partner API, or service version changes.
- **Data change:** schema, migration, default data, or transformation rules.
- **Infrastructure change:** network, queue, storage, database, container, or access permissions.

A refactoring that does not alter requirements still carries regression risk. A configuration change that touches no application code can still have wide runtime impact.

## 4. Artifact Layers to Trace

A change can propagate across multiple layers. Trace both top-down from user need to deployment and bottom-up from component to user journey.

~~~mermaid
flowchart TD
    A["Change request / defect / requirement"] --> B["Requirements and acceptance criteria"]
    B --> C["Design, architecture, state model"]
    C --> D["Code, module, service, API"]
    D --> E["Configuration, dependency, data"]
    E --> F["Build, deployment, environment"]
    F --> G["User journeys and operations"]
    G --> H["Test cases, suites, evidence"]
    H --> I["Risk assessment and test run decisions"]
~~~

The diagram shows a general traceability path. In real projects, layers can depend on one another bidirectionally and change in parallel.

### 4.1. Requirements and Acceptance Criteria

Check:
- Which requirements were added, modified, removed, or clarified?
- Which acceptance criteria changed expected results?
- Are there new use cases, exception rules, or states?
- Do other requirements rely on the old behavior?
- Do user guides, contracts, and UI copy need updates?

For example, reducing seat hold duration to 8 minutes can change the criterion "customer has 10 minutes to complete payment," notification text, support workflows, and partner expectations.

### 4.2. Architecture, Components, and Interfaces

Check:
- Modules calling the modified component directly.
- Consumers/providers of APIs or events.
- Interfaces, schemas, payloads, error codes, and versions.
- Transactions, retries, timeouts, caches, and concurrency.
- Synchronous/asynchronous flows and background tasks.

For example, changing expiration in the booking service can affect the seat-release scheduler, payment service checking status, ticket service receiving events, and clients consuming the API.

### 4.3. Source Code and Deployment Structure

Do not look only at modified files. Check:
- Directly modified functions/classes/modules.
- Callers, callees, and shared libraries.
- Feature flags, config keys, and default values.
- Upgraded dependencies.
- Build scripts, container images, migrations, and deployment manifests.
- Error-handling or fallback branches.

A shared function may be called by many other features. Changing a shared library can affect consumers outside the current ticket.

### 4.4. Data and Persisted State

Check:
- Schemas, data types, constraints, indexes, and migrations.
- Does historical data need conversion?
- Did default values change?
- Could caches, search indexes, event stores, or materialized views become stale?
- Is there new/missing/null/boundary data to handle?
- Does rollback preserve data?

For example, if changing stored duration from minutes to an absolute timestamp, you need to check old records, timezones, migrations, caches, and reports. You cannot test only newly created values.

### 4.5. User Interface and Operational Processes

Check:
- Screens, notifications, emails, SMS, and support documentation.
- Can users understand the new state?
- Do support staff need new guides or lookup tools?
- Do monitoring/alerts still use old thresholds?
- Do runbooks, dashboards, and incident response procedures need updates?
- Are rollback or feature-disable actions still appropriate?

### 4.6. Test Assets and Evidence

Check:
- Which test cases use old constants or expected results?
- Do fixtures, mocks, stubs, and contracts have old durations?
- Does test data have time-dependent timestamps or states?
- Does the automated suite have UI-related selectors or assertions?
- Does the test environment have different configs/flags?
- Do reports, checklists, and sign-off documents have outdated content?

A test might still pass while no longer verifying the new requirement. Therefore, examine test content as well, not just its previous run status.

## 5. Tracing Dependencies and Identifying Impact Areas

Effective impact analysis relies on multiple information sources, not a single tool.

### 5.1. Traceability Sources

- Requirement IDs and acceptance criteria.
- Requirement–risk–test matrices.
- Architecture and dependency diagrams.
- API/event contracts.
- Code ownership, import/call graphs, and repository search.
- Pull requests, commit diffs, and release notes.
- Schemas/migrations and deployment configurations.
- Defect/incident history.
- Monitoring, traces, and logs in representative environments.
- Feedback from developers, QA, product, operations, and partners.

Every source has limitations. Code search may miss relationships through message brokers or reflection; architecture diagrams may be outdated; traceability matrices may lag behind. Cross-check multiple sources and record confidence levels for your assessments.

### 5.2. Direct and Indirect Impact

| Impact Type | Description | Example |
|---|---|---|
| **Direct** | Component or behavior modified. | Function calculating `expiresAt`. |
| **Near dependency** | Component calling or consuming changed output. | Booking API returns expiration; UI uses it. |
| **Far dependency** | Downstream component in the flow or background task. | Scheduler, payment callback, ticket delivery. |
| **Data/state** | Data read/written or transformed. | Hold record, order status, event timestamp. |
| **Process/user** | Operational tasks, guides, or decisions changed. | Support staff handling near-expiry payment orders. |
| **Unlinked risk** | No direct relationship in diagrams, yet failures can propagate. | Late callbacks or clock skew between services. |

### 5.3. Illustrative Dependency Graph

~~~mermaid
flowchart LR
    CR["CR-HOLD-08<br/>8 minutes instead of 10"] --> SVC["Booking Service"]
    SVC --> API["Booking API"]
    SVC --> JOB["Expiry Scheduler"]
    SVC --> DB[("Hold / Order DB")]
    API --> UI["Web / Mobile"]
    DB --> PAY["Payment Callback"]
    PAY --> TICKET["Ticket Service"]
    DB --> REPORT["Support / Finance Reports"]
    UI --> E2E["Purchase Journey Tests"]
    JOB --> INT["Expiry Integration Tests"]
    PAY --> RETRY["Payment Retry Tests"]
~~~

Graphs help raise questions and locate related tests. They do not prove every relationship is listed; verify against actual architecture and implementation.

### 5.4. Assigning Confidence Levels to Impact Conclusions

You can record:
- **Confirmed:** direct link verified via code, contract, or current documentation.
- **Likely:** plausible dependency relationship, though not all paths are confirmed.
- **Possible:** grounded risk, though no specific link has been found yet.
- **Unknown:** missing information or dependency could not yet be checked.

Do not exclude "possible/unknown" areas from scope solely due to lack of immediate evidence. For severe consequences, lack of information may be a reason to expand testing or request expert confirmation.

## 6. Analysis by Change Type

### 6.1. Requirement or Business Rule Changes

Questions:
- Which criteria changed?
- Which roles and flows are impacted?
- Are any exceptions or old rules no longer valid?
- Do UI copy, notifications, and docs need updates?
- Which tests are verifying old behavior?

Example: changing discount code rule from applying to the whole order to applying only to one product category. Check totals, taxes/fees, checkout, APIs, reports, refunds, and backward compatibility tests for old orders.

### 6.2. Code Changes or Refactoring

Questions:
- Are public APIs/behaviors preserved?
- Where are shared functions called?
- Did data types, exceptions, and side effects change?
- Did processing order or concurrency change?
- Are there new error paths?

Refactoring claimed to "not change behavior" still needs regression tests on shared areas and key invariants.

### 6.3. API or Event Contract Changes

Check:
- Request/response/message schemas.
- Required/optional fields, data types, and default values.
- Error codes and semantics.
- Versioning, backward compatibility, and older consumers.
- Retries, idempotency, ordering, and duplicate delivery.
- Provider/consumer contract tests and integration tests.

Renaming a field might not break provider tests while breaking older consumers' parsing. Therefore, identify all consumers in scope.

### 6.4. Configuration or Feature Flag Changes

Check:
- Default values, per-environment/tenant overrides.
- Flag on/off states, rollout percentages, and fallback states.
- Secrets, permissions, certificates, and network policies.
- Differences between staging and production.
- Behavior when config is missing or invalid.

Config changes can create a new combination of states that code tests have never executed before.

### 6.5. Database or Data Changes

Check:
- Up/down migrations.
- Coexistence of old and new data.
- Null/default values, constraints, and uniqueness.
- Transactions, locking, and isolation.
- Backup/restore and rollback.
- Reports, caches, search indexes, and data consumers.

If a change can lose or transform data, test migrations on a representative copy and have an approved recovery plan.

### 6.6. Dependency, Runtime, or Infrastructure Changes

Check:
- New library API/behavior.
- Supported runtimes, compilers, browsers, or OSes.
- Security advisories and default configurations.
- Network, DNS, TLS, storage, queues, and resource limits.
- Performance, timeouts, retries, and resilience.
- Pipelines, images, and deployments.

Upgrading a database driver can affect mapping, transactions, or connection pooling even if business code did not change.

## 7. From Impact Map to Test Run List

Not every impacted area needs the same kind of test. Choose tests based on the question, boundary, and failure to detect.

### 7.1. Test Run Categories

| Test Run | Purpose | When Appropriate |
|---|---|---|
| **Static/review checks** | Detect structural issues, suspicious logic, contract or config problems. | Immediately after changes to requirements/design/code/config. |
| **Confirmation testing / retest** | Confirm a specific defect has been fixed. | After a fix for a known failure is available. |
| **Targeted regression** | Check behaviors directly/indirectly related to the change. | When the impact map identifies affected areas. |
| **Broader regression** | Check more broadly for unexpected impacts. | Changes to shared components, contracts, data models, or high-risk areas. |
| **Smoke/sanity test** | Confirm build/environment and core flows are stable enough to proceed. | After deployment, config change, or new build. |
| **Non-functional tests** | Evaluate performance, security, resilience, compatibility. | When changes may impact corresponding quality attributes. |
| **Acceptance/validation** | Re-check user tasks and needs when behavior/flows change. | When changes impact UX, policy, or business processes. |

Categories can overlap. For instance, an API test may act as both targeted regression and contract evidence; document the primary purpose and evaluation criteria.

### 7.2. Distinguishing Retest and Regression

- **Retest/confirmation:** re-run the case that found a defect to confirm the specific bug is gone.
- **Regression:** run related tests to check that the change did not introduce new bugs elsewhere.

Example of fixing an expiry condition:
- Retest: seat expires according to the new duration.
- Regression: held seats not yet expired are not released; other customers cannot double-hold; payment and ticketing flows still work.

Passing a retest does not automatically prove there are no regressions.

### 7.3. Choosing the Appropriate Test Level

| Impact Area | Possible Test Level Needed | Example |
|---|---|---|
| Duration calculation function | Unit/component | Before, at, and after the expiration boundary. |
| Booking service + database | Integration | Transactions, concurrency, scheduler, and stored state. |
| Booking–payment–ticket | Integration/system | Late callbacks, retries, and reconciliation. |
| Customer purchase journey | System/acceptance | Users understand status and complete purchase. |
| Operations and support | Operational acceptance | Alerts, runbooks, stuck-order lookup, and rollback. |

Do not run tests at a high level simply because the change looks important. Choose the boundary where failures can be observed with reliable evidence; supplement with broader levels when integration or experience risks exist.

## 8. Prioritizing Tests by Change Risk

Impact analysis produces a list of potentially affected areas. Risk assessment helps decide which areas to test first and how deeply.

### 8.1. Prioritization Factors

- **Impact:** financial loss, data loss, permission violations, downtime, wrong business results.
- **Likelihood/exposure:** usage frequency, user count, transaction volume, trigger conditions.
- **Propagation:** number of dependent components/consumers.
- **Complexity:** concurrency, async processing, retries, distributed state.
- **Novelty:** recently changed or lightly verified code/dependencies/configs.
- **Evidence confidence:** are old tests still valid, is the environment representative, is the oracle clear?
- **Post-release detectability:** can monitoring detect issues early and recover?

A High/Medium/Low scale can be used per team convention. If using numeric scores, agree on scoring rules and do not treat scores as exact probabilities when data is lacking.

### 8.2. Illustrative Priority Matrix

| Impact Area | Impact if Wrong | Current Confidence | Priority |
|---|---|---|---|
| Server expiry and seat release | High: double booking or lost seats | No test at 8-minute mark yet | Very high |
| Near-expiry payment callback | High: inconsistent payment/order state | Rules unclear | Very high; clarify before locking expected |
| UI countdown | Medium/high: status misunderstanding | Old UI tests use 10 minutes | High |
| Support reports | Medium: difficulty handling customers | Consumers not yet identified | Medium; investigate impact |
| Rarely used icon colors | Low if recognition unaffected | Stable regression exists | Lower |

This is an example. Teams must prioritize based on product context and real data.

### 8.3. When Should Regression Be Broadened?

Consider broader regression when:
- Modifying shared libraries or components used across many flows.
- API/event contracts change or consumers are unknown.
- Schemas/migrations affect historical data.
- Concurrency, transactions, retries, or async states change.
- Impact map has many "possible/unknown" areas.
- Existing tests lack sufficient coverage of dependency paths.
- Earlier defects showed that impact scope had been underestimated.

## 9. Complete Example: Seat Hold Reduced from 10 to 8 Minutes

### 9.1. Change Record

**CR-HOLD-08:** change seat hold duration from 10 minutes to 8 minutes.

**Goal:** reduce the time seats are locked when customers do not proceed to payment.

**Business conditions to confirm:**
- Timer starts when the server confirms the hold succeeded.
- Exact behavior at the expiration boundary.
- Payments started before expiration whose callback arrives late.
- Behavior when server or scheduler lags.
- Information displayed to customers and support staff.

### 9.2. Impact Map

| Artifact/Area | Relation to Change | Potential Failures |
|---|---|---|
| Hold policy/config | Direct change | Value remains 10 in one environment. |
| Booking service | Calculates expiresAt | Wrong boundary or timezone calculation. |
| Expiry scheduler | Releases seats | Early/late release or duplicate processing. |
| Booking API | Returns expiration | API returns value inconsistent with server. |
| Web/mobile UI | Countdown and messages | Shows 8 minutes while server uses 10 minutes. |
| Payment callback | Late transaction confirmation | Order left in inconsistent state. |
| Database | Stores hold/order state | Expired record not updated or overwritten. |
| Support/reports | Status lookup | Staff misread why seat was reopened. |
| Test fixtures | Timestamps/expected results | Tests use old duration or depend on real wall clock. |

### 9.3. Selected Test List

| Test ID | Type/Run | Conditions | Expected Result |
|---|---|---|---|
| HOLD-UNIT-01 | Unit confirmation | Server creates hold at T0 | expiresAt equals T0 + 8 minutes per rule. |
| HOLD-UNIT-02 | Unit boundary | Check before/at/after expiration | State matches approved policy at each point. |
| HOLD-INT-03 | Integration | Scheduler processes expired hold | Seat released exactly once, state consistent. |
| HOLD-INT-04 | Integration/concurrency | Two customers request seat after hold expires | At most one valid new hold created. |
| PAY-INT-05 | Integration | Success callback arrives near or after expiry | Handled per business-approved payment rule; no duplicate transaction/ticket. |
| HOLD-API-06 | API regression | Client calls seat hold endpoint | Response and timestamp reflect new policy. |
| HOLD-UI-07 | UI regression | Customer views countdown | UI uses server expiration time, clearly shows unpaid status. |
| HOLD-E2E-08 | System regression | Customer holds, pays, and receives ticket | Journey works; seat not lost before valid deadline. |
| OPS-09 | Operational acceptance | Stuck hold order | Alerts and runbooks support lookup/reconciliation. |

If the late-callback rule has not been decided, HOLD/PAY-INT-05 lacks a reliable expected result. Mark it "pending clarification" and clarify before marking pass.

### 9.4. Recommended Execution Order

1. Review requirements, config, and code diff; clarify callback rules.
2. Run syntax/build/static checks and unit tests for duration calculation.
3. Run scheduler, database, and concurrency integration tests.
4. Run API/UI regression for displayed expiration.
5. Run purchase journey and callback system tests.
6. Run operational tests if alerts/runbooks are impacted.
7. Summarize defects, blocked/not-run tests, and residual risks before release review.

Order may be adjusted by dependencies and time. If the payment sandbox environment is unavailable, mark tests blocked and identify representative testing alternatives; do not turn blocked into pass.

## 10. Analyzing Changes Without a Complete Traceability Matrix

Not every project has an up-to-date dependency graph or traceability matrix. You can start by gathering structured information:

1. Read the change request and acceptance criteria.
2. Ask developers about modules, callers, shared components, and dependencies.
3. Inspect commit/PR diffs to identify changed files, symbols, and configs.
4. Search for usages of related APIs, events, models, or keys.
5. Review defect/incident history in that area.
6. Ask operations about dependent jobs, alerts, dashboards, and procedures.
7. Identify test cases using old behaviors/values.
8. Record confirmed links, hypotheses, and unknown areas.
9. Select tests by risk, then update the impact map as results arrive.

### 10.1. Do Not Confuse File Diffs with Impact Scope

A commit modifying one file can impact many flows if that file is a shared utility. Conversely, a pull request modifying many documentation/generated files may change only one small behavior.

Use the diff as a **starting point**, not the final conclusion. Trace:
- Who calls the modified function/API?
- Who consumes the data/events?
- Which components share the config?
- Which behaviors depend on default values?
- Which tests mock that dependency?
- Which users/processes see the outcome?

### 10.2. Recording Assumptions and Unknowns

Simple table template:

| Area | Available Evidence | Confidence | Action Needed |
|---|---|---|---|
| Booking API | Contract and code diff confirm using expiresAt | Confirmed | Run API regression. |
| Scheduler | Developer confirms reading same expiration field | Likely | Review query/job and integration tests. |
| Financial reports | No consumer found in repository yet | Unknown | Ask report owner and check data sources. |
| Older mobile app | May cache expiration on client | Possible | Check client versions and compatibility behavior. |

Never ignore unknowns just because immediate evidence is lacking. Risk level determines whether further investigation is needed or limitations can be accepted.

## 11. Emergency Changes and Hotfixes

Hotfixes usually have tight timelines, yet still require a minimally grounded impact analysis.

### 11.1. Streamlined Process

- Identify the failure or fix objective.
- Identify direct components and execution paths.
- Find related shared dependencies, data, and configs.
- Select confirmation tests for the original defect.
- Select targeted regression for adjacent behaviors.
- Run smoke tests after deployment.
- Document unexecuted tests and remaining risks.
- Arrange monitoring/rollback and decision-makers.

### 11.2. Do Not Skip Data Integrity and Security

A hotfix fixing a minor UI glitch may not need a full performance suite. However, a hotfix changing transactions, permissions, migrations, or money handling requires tests proportional to the consequences. "Urgency" is not an excuse to skip all evidence; it is a reason to prioritize accurately and explicitly disclose untested parts.

## 12. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Running only tests for the modified file | Misses callers, consumers, and dependent journeys. | Trace direct/indirect dependencies. |
| Running the full suite for every change | Wastes time, slows feedback, hard to prioritize. | Select tests by impact map and risk. |
| Relying solely on commit diffs | Misses configs, external-repo consumers, processes, and data. | Combine diffs with architecture, contracts, traceability, and stakeholders. |
| Assuming refactors need no regression | Shared behavior may change unintentionally. | Check contracts and run regression on shared areas. |
| Ignoring test data/fixtures | Tests still use old values or states. | Trace test assets and data too. |
| Not clarifying business rules | Expected results are guessed, conclusions unreliable. | Log open questions and decision owners. |
| Treating areas without found links as unaffected | Hidden dependencies or operational impacts missed. | Record unknowns and assess by consequence. |
| Running only retests | Original defect disappears while regressions remain. | Add targeted regression for impacted areas. |
| Treating blocked tests as tested | Creates evidence gaps. | Report blocked status, owner, workaround, and unblocking conditions. |
| Not updating impact map with new findings | Test plan lags behind new understanding. | Iterate analysis when new evidence or changes arise. |

## 13. Practice Exercise

### Scenario

An e-commerce application changes how shipping fees are calculated:
- Previously, a flat fee of 25,000 VND.
- After the change, the fee depends on zone, weight, and free-shipping promotions.
- Checkout API is updated; a delivery zone configuration table is added.
- UI displays the fee before customer confirmation.
- Existing orders must still preserve their finalized totals.

**Tasks:**

1. List the artifact layers that require impact analysis.
2. Distinguish direct and indirect impact areas.
3. Identify at least five potential failures/risks.
4. Select test runs: confirmation, targeted regression, broader regression, smoke, or acceptance.
5. Write an impact matrix covering area, risk, test, and priority.
6. List missing information to ask product/business before locking expected results.

### Suggested Solution

Areas to review:
- Requirements and acceptance criteria on zones, weight, and free-shipping rules.
- Pricing/checkout service and API contract.
- Zone configuration table, migrations, and historical order data.
- UI displaying fees and order totals.
- Payment amounts, invoices, reports, and refunds.
- Mobile/web clients, caches, and feature flags.
- Test fixtures, mocks, and regression suite.

Risks:
- Selecting the wrong delivery zone.
- Inconsistent weight units or rounding thresholds.
- Free-shipping promo codes applied under wrong conditions.
- UI displays one fee while API charges another.
- Old orders get recalculated under new rules.
- Payment/invoice/report totals do not match.
- Zone config caching causes inconsistent results across environments or customers.

Test runs:
- Confirmation test for the specific defect if the change was made to fix a bug.
- Targeted regression for zone segmentation, weight, promo codes, and checkout API.
- Broader regression for payment, invoicing, order history, and refunds if shared calculation logic is used across flows.
- Smoke after deploy to confirm basic checkout works.
- Acceptance tests with business/representative customers to confirm rules and clear display.

Clarifications needed: definition of chargeable weight, threshold handling, exception zones, fee lock-in timing, promotion stacking rules, and how old orders are preserved. Do not fill in expected results before these rules are approved.

## 14. Change Impact Record Template

~~~text
CHANGE IMPACT RECORD

CHANGE
- Change ID / ticket:
- Reason and owner:
- Behavior before:
- Behavior after:
- Scope / release / feature flag:

AFFECTED ITEMS
- Requirement / acceptance criteria:
- Architecture / component / service:
- API / event / dependency:
- Code / config / infrastructure:
- Data / schema / migration:
- UI / user journey / operations:
- Test case / fixture / automation:

IMPACT AND RISK
- Direct impact:
- Indirect impact:
- Possible / unknown areas:
- Failure modes:
- Severity / likelihood / exposure:
- Evidence and confidence:

TEST SELECTION
- Static review/checks:
- Confirmation test:
- Targeted regression:
- Broader regression:
- Smoke / non-functional / acceptance:
- Test data / environment:
- Expected results / oracle:

DECISION
- Tests selected and rationale:
- Tests not selected and rationale:
- Blocked / not run:
- Residual risks:
- Owner / due date:
- Approval / release condition:
~~~

This record can live inside a ticket, change request, or test plan. There is no need to create a separate file if the project process already has an appropriate place to record it.

## 15. Pre-Execution Impact Analysis Checklist

### Understand the Change
- [ ] Are change ID, reason, owner, and before/after descriptions present?
- [ ] Are new behavior and applicability conditions clear?
- [ ] Have business rules, exceptions, and compatibility been confirmed?

### Identify Impact Areas
- [ ] Have requirements, acceptance criteria, and test basis been reviewed?
- [ ] Have modules, callers, consumers, APIs/events, and shared dependencies been traced?
- [ ] Have configs, feature flags, schemas, migrations, and data been reviewed?
- [ ] Have UI, user journeys, operations, monitoring, and docs been reviewed?
- [ ] Have related test cases, fixtures, mocks, and automation been reviewed?
- [ ] Are unknown/possible areas clearly recorded?

### Select Tests
- [ ] Are confirmation tests included for specific defects/changes when needed?
- [ ] Is targeted regression included for direct and dependent areas?
- [ ] Is broader regression included when dependencies/contracts/data/risks spread widely?
- [ ] Are appropriate smoke or non-functional/acceptance tests included?
- [ ] Are tests prioritized by consequence, exposure, and evidence confidence?

### Conclude
- [ ] Do expected results have an approved oracle?
- [ ] Are build, environment, data, and dependencies recorded?
- [ ] Are pass/fail/blocked/not run clearly distinguished?
- [ ] Are reasons for excluding certain tests documented?
- [ ] Are residual risks, owners, and release conditions clear?

## 16. Key Takeaways

**Impact analysis turns a change into a map of potentially affected areas and the evidence needed.** Start from before/after behavior, trace through requirements, architecture, code, APIs, data, configuration, users, operations, and test assets. Then distinguish direct impacts, indirect impacts, and unknown areas; assess risk to choose confirmation testing, targeted regression, broader regression, smoke, or acceptance testing.

There is no fixed test list for all changes. The right scope depends on propagation, failure consequences, traceability quality, environment conditions, and evidence reliability. Explicitly record selected tests, unexecuted tests, assumptions, and residual risks so decision-makers understand the limits of the conclusion.

Before every post-change run, ask: **"Who and what could this change affect, which dependencies are confirmed, which tests yield the most valuable evidence, and what remains unverified?"**