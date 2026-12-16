# Sharing Understanding of Risks, Scope, and Verification Limits

## 1. Why Does the Testing Team Need a Shared Understanding of Risks and Limits?

A development team prepares to release a meeting-room booking service. The tester reports: "Core functional cases Passed." The developer understands that booking logic has been verified. The product owner understands that employees can book rooms normally. Operations, meanwhile, wants to know whether the system handles peak hours and recovers when a dependent service fails. The release decision-maker needs to know which risks remain unverified and who accepts them.

The same phrase "tested" can produce very different interpretations. If the team does not align on **test scope**, **key risks**, and **evidence limits**, quality conclusions easily get overstated. When an incident occurs, stakeholders may discover they held conflicting assumptions about environments, data, behavior, or responsibilities.

In the **Roles and Collaboration** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**, this lesson focuses on sharing a common quality picture across testers, developers, product owners, operations, and stakeholders. The goal is to help everyone understand:

- Which product and version are being evaluated?
- Which features, scenarios, and quality attributes are in scope?
- Which risks could cause major consequences if undetected?
- To what extent does current evidence support conclusions?
- What has not been tested or cannot yet be verified?
- Who owns each risk, who needs to act, and who holds authority to accept residual risk?

After this lesson, you will be able to:

1. Define and communicate test scope, out-of-scope items, assumptions, and dependencies.
2. Distinguish product risks from project risks, while describing triggers, consequences, and owners.
3. Share coverage and evidence limits without creating a false sense of absolute assurance.
4. Coordinate roles and responsibilities across product, development, QA, operations, security, and business users.
5. Facilitate discussions on risks, priorities, blockers, and quality decisions.
6. Maintain shared records such as scope statements, risk registers, evidence maps, and decision logs.
7. Assess impact when scope, requirements, builds, or environments change.

**End-to-end scenario (learning assumption):** an internal meeting-room booking app consisting of a web UI, API, database, and notification service. All rules, figures, and thresholds in this lesson are illustrative examples for practicing collaboration, not commitments for a real product.

## 2. Creating a Shared Picture Before Dividing Work

### 2.1. Four Questions to Align On

Before detailed planning, the team should jointly answer:

| Question | What Must Be Agreed | Booking Example |
| --- | --- | --- |
| **Which product?** | Version, components, users, and environment under evaluation | Web booking, API v2, release candidate build on staging |
| **What matters?** | Business objectives, quality attributes, and risks | No double-booking, protect private calendars, responsive enough |
| **What evidence exists?** | Tests run, environment, data, results, and oracle sources | API tests pass for single requests; no concurrency tests yet |
| **What is still unknown?** | Gaps, assumptions, dependencies, and limits | Failover untested; peak-hour load data unavailable |

If answers are unclear, record them as questions to resolve. Never allow an implicit assumption to become a quality commitment.

### 2.2. Using Shared Terminology

Key terms need consistent meaning:

- **Scope:** the parts, behaviors, conditions, and goals included in the evaluation effort.
- **Risk:** the likelihood of an event or condition causing unwanted consequences.
- **Coverage:** requirements, conditions, states, environments, or risks linked to testing activities.
- **Evidence:** observable data supporting a claim under defined conditions.
- **Limitation:** conditions or gaps restricting what can be inferred from evidence.
- **Assumption:** something temporarily treated as true for planning, not yet fully confirmed.
- **Dependency:** components, people, data, or decisions needed for testing activities to proceed.
- **Residual risk:** risk remaining after controls and testing have been performed.

Not every team uses the exact same words. If internal tools or processes define them differently, document the applied definitions to avoid misunderstandings.

### 2.3. A Conclusion Only Means Something Within Its Stated Scope

Compare:

- "The room booking feature has been tested."
- "On build RC-4 in staging, 28 test cases covering create, view, and cancel booking flows ran; concurrency, failover, and high load have not yet been tested."

The second sentence tells readers **what was done and what was not done**. The first may lead recipients to assume every risk in the feature has been evaluated.

## 3. Defining Test Scope and Boundaries

### 3.1. What Dimensions Should a Scope Statement Describe?

A scope statement can cover:

1. **Product/components:** web, mobile, API, services, database, external integrations.
2. **Features/flows:** create, view, edit, cancel, search, notifications.
3. **User groups and permissions:** employees, administrators, coordinators, guests.
4. **Data and states:** fresh data, historical data, boundary data, permissions, and state transitions.
5. **Quality attributes:** functionality, performance, security, reliability, usability, accessibility, compatibility.
6. **Test levels/types:** unit, integration, system, acceptance, regression, load, security.
7. **Environment and versions:** build, configuration, browsers, DB schema, feature flags.
8. **Dependencies:** external services, accounts, devices, seed data, operations teams.
9. **Time and constraints:** handover milestones, execution windows, resources, unready conditions.
10. **Out of scope:** what has not been evaluated and why.

### 3.2. Example Scope Statement

**Test scope for the booking application release candidate (hypothetical):**

| Item | In Scope | Out of Scope / Limits |
| --- | --- | --- |
| Components | Web UI, Booking API, integrated database, sandbox notification service | Unreleased native app |
| Flows | Create, view, cancel bookings; owner permission checks; slot-taken handling | Recurring bookings not yet implemented |
| Roles | Employee, Room Admin | External guest accounts |
| Quality | Business correctness, basic authorization, API p95 under reference load | Full-system independent penetration test not in this cycle |
| Environment | Staging with documented production-like config | Production infrastructure and real notification provider |
| Data | Synthetic dataset with time boundaries and overlapping schedules | Anonymized real historical data not yet granted |
| Time | Testing until release candidate freeze date | Post-release operational monitoring under separate plan |

Marking an item "out of scope" does not make its risk vanish. State **impact, owner, and handling plan** if that risk matters to the release decision.

### 3.3. Distinguishing Test Scope from Product Scope

- **Product scope:** features and commitments the product offers.
- **Test scope:** parts evaluated in a specific cycle, on a specific build, with specific resources.
- **Release scope:** features/configurations actually enabled for users in that release.

For instance, the product supports Chrome and Safari, yet the current test cycle ran only on Chrome. Do not state "browser compatibility tested" if Safari was not evaluated. Instead say "Chrome tested in scope; Safari remains a gap."

### 3.4. Out-of-Scope Items Need Reasons and Risk Owners

Do not merely list "mobile not tested." Clarify:

- Why it was not tested: no build yet, insufficient devices, not in this release?
- Which risks might arise?
- Which users are affected?
- Are there workarounds or release restrictions?
- Who owns adding the missing tests?
- Who holds authority to accept the residual risk?

This turns "out of scope" from an administrative footnote into information usable for decision-making.

## 4. Identifying and Sharing Risks

### 4.1. Product Risks vs. Project Risks

| Type | Question | Example |
| --- | --- | --- |
| **Product risk** | What could go wrong in the product and harm users/business? | Two employees both receive confirmation for the same room at the same time |
| **Project risk** | What could hinder building, testing, or delivering on schedule? | Staging environment lacks production-equivalent configuration |
| **Delivery/dependency risk** | Which components or external parties might not be ready? | Notification sandbox account not yet provisioned |
| **Operational risk** | What could cause disruptions during deployment and operations? | No alert when notification queue backs up |

A project risk can heighten a product risk. For example, lacking a concurrency test environment leaves the team unsure whether double-booking is prevented.

### 4.2. Structure of a Risk Description

A risk should be described using:

- **Condition or cause:** situation that can trigger it.
- **Unwanted event:** what might happen.
- **Consequence:** impact on users, data, safety, money, operations, or schedule.
- **Likelihood/exposure:** how often or likely it may occur in context.
- **Impact level:** severity of consequences if it happens.
- **Signal/trigger:** indicator that the risk is rising or has occurred.
- **Controls:** design, tests, monitoring, fallbacks, or procedures.
- **Owner:** person/team responsible for tracking and acting.
- **Residual risk:** what remains unmitigated after controls.

Example of a good description:

> When two requests to book the same room arrive near-simultaneously, if availability check and booking write are not handled atomically, the system may confirm two overlapping schedules, causing meeting conflicts.

This states the condition, event, and consequence. Saying "there might be booking bugs" is too vague to select tests.

### 4.3. Qualitative Risk Assessment by Likelihood and Impact

A qualitative matrix can aid discussion:

| Likelihood | Low Impact | Medium Impact | High Impact |
| --- | --- | --- | --- |
| Low | Monitor | Consider extra checks | Requires owner review |
| Medium | Planned monitoring | Prioritize testing | High priority |
| High | Establish mitigations | High priority | Address before release decision |

This is a communication tool, not an exact probability calculation. Teams must define "low/medium/high" in context. A rare risk that exposes sensitive data severely may still warrant high priority.

### 4.4. Example Risk Register

| ID | Risk | Likelihood | Impact | Current Evidence / Controls | Gaps and Owner |
| --- | --- | --- | --- | --- | --- |
| PR-01 | Two bookings for same room/time get Confirmed | Medium | High | Unit overlap tests; two sequential requests test | No concurrency test yet; Booking team |
| PR-02 | Non-owner cancels booking | Low | High | API authorization test for one role | Haven't tested all roles and endpoints; Security/QA |
| PR-03 | Calendar displays shifted timezone | Medium | High | One UTC+07 case | Haven't tested DST and device/server timezones if supported; Frontend/API |
| PR-04 | API slows down during peak hours | Medium | Medium | Load test at 20 virtual users | Haven't reached 50 VU reference load; Performance/Operations |
| PR-05 | Notifications delayed or lost | Medium | Low/Medium | Basic sandbox test | Haven't tested queue backlog and retries; Integration owner |

Levels in the table are illustrative. The risk register must be updated when new tests, defects, scope changes, or operational data emerge.

### 4.5. Risk Owner Differs from Test Executor

- **Risk owner:** responsible for tracking the risk and ensuring appropriate decisions/measures occur.
- **Test owner/executor:** designs and executes tests and collects evidence.
- **Fix owner:** responsible for investigating and fixing technical issues.
- **Decision owner:** holds authority to accept, mitigate, or delay release per governance.

A tester may execute test PR-01 without necessarily holding authority to accept double-booking risk. Naming roles prevents risks from becoming "ownerless."

## 5. Sharing Coverage and Verification Limits

### 5.1. Coverage Has Multiple Dimensions

Never use a single percentage to represent total quality. Coverage can be viewed across:

- **Requirement coverage:** which requirements are linked to tests or evidence?
- **Risk coverage:** which critical risks have controls and results?
- **Condition coverage:** which data, boundaries, states, and combinations were tested?
- **Environment coverage:** which builds, browsers, devices, and configs were verified?
- **Workflow coverage:** which main, alternate, error, and recovery flows ran?
- **Quality-attribute coverage:** which of performance, security, reliability, usability, accessibility were evaluated?

For example, 100% of requirement IDs may link to at least one test case, yet many tests have not run, boundaries remain untested, or production-like environments are unready. Here **requirement linking is complete** while **execution evidence is incomplete**.

### 5.2. Distinguishing Evidence States

| Status | Meaning to Communicate |
| --- | --- |
| **Designed** | Test condition/case designed, not yet run |
| **Executed — Pass** | Executed and expected met under recorded conditions |
| **Executed — Fail** | Executed and actual deviated from expected |
| **Blocked** | Cannot execute/evaluate because a dependency is unready |
| **Not Run** | Not executed within report scope |
| **Not Applicable** | Determined non-applicable with documented rationale |
| **Pending clarification** | Oracle/spec not clear enough to conclude |

Never lump **Designed**, **Blocked**, or **Not Run** cases into Pass counts. Having a test case for a risk does not mean the risk has been verified.

### 5.3. Limits of a Passing Result

A passing test only supports claims under the tested conditions. Common limits:

1. **Data domain:** not all values, boundaries, or historical data were tried.
2. **State and ordering:** not all action sequences, retries, and concurrency were tried.
3. **Environment:** tested only on staging, not production config or other devices.
4. **Dependencies:** used mocks/sandboxes, so real external service behavior is uncovered.
5. **Oracle:** expected may be incomplete or wrong if the basis was unconfirmed.
6. **Observability:** UI Pass does not prove database, queues, or side effects are all right.
7. **Duration and load:** short measurements do not prove long-term stability or overload behavior.
8. **Test stability:** flaky tests can yield untrustworthy results.
9. **Requirement scope:** matching specifications does not guarantee meeting full usage needs.

Therefore, reports should state **what was verified and under what conditions**, never "the system has no bugs left."

### 5.4. Confidence Is Not an Arbitrary Number

Teams can describe confidence using grounded tiers:

- **Strong evidence within scope:** clear oracle, repeatable tests, suitable data and environment, right-layer observations, key risks checked.
- **Limited evidence:** tests ran, but only in one environment or on a small dataset.
- **Insufficient evidence:** tests Blocked, ambiguous requirements, unready dependencies, or missing observation points.

If using High/Medium/Low labels, define the team's criteria. Avoid writing "95% confidence" when no statistical method or probabilistic model backs that figure.

## 6. Coordinating Roles in Testing Activities

### 6.1. Common Participating Roles

| Role | Primary Contribution | Information to Share |
| --- | --- | --- |
| **Product owner / Business owner** | Goals, business rules, scope, and acceptance decisions | User risks, unclear requirements, product limits |
| **Tester / QA** | Risk analysis, test design and execution, evidence evaluation | Coverage, Pass/Fail/Blocked, unverified conditions |
| **Developer** | Understands design/code, root-cause analysis, fixes, observation support | Changed components, impacts, logs, and technical limits |
| **Architect / Tech lead** | System boundaries, architecture, trade-offs, technical criteria | Dependencies, bottlenecks, architectural assumptions, integration risks |
| **Operations / SRE** | Environments, deployment, monitoring, backups, recovery | Operability, alerts, rollback, and incidents |
| **Security / Privacy** | Threat model, access controls, data, protection obligations | Security risks, test limits, and mitigations |
| **Support / User representative** | Real scenarios, user behavior, feedback, and workarounds | Impact, affected cohorts, understandability, and support |
| **Release manager / Decision owner** | Consolidates release conditions and decides per authority | Residual risks, dependencies, options, and accountable owners |

In small teams, one person may hold multiple roles. Even then, clarify **who is accountable for which decision**.

### 6.2. RACI Helps Prevent Responsibility Gaps

RACI typically represents:

- **R — Responsible:** person directly executing the task.
- **A — Accountable:** person ultimately accountable for the outcome/decision.
- **C — Consulted:** people consulted in two-way dialogue.
- **I — Informed:** people kept updated.

Simple example matrix:

| Activity | Product owner | QA lead | Developer | Operations | Release owner |
| --- | --- | --- | --- | --- | --- |
| Finalize acceptance criteria | A/R | C | C | I | I |
| Create testing risk register | C | A/R | C | C | I |
| Design test cases | C | A/R | C | I | I |
| Fix defects | I | C | A/R | C | I |
| Prepare staging | I | C | C | A/R | I |
| Assess residual risks | A | R | C | C | C |
| Release decision | C | C | C | C | A/R |

This matrix is only an example. Each task should have **one clear A** under the team's governance, preventing everyone from assuming someone else is responsible.

### 6.3. Testers Supply Evidence, Not Unilateral Decisions

Testers are responsible for:

- Raising discovered risks and limitations.
- Assessing coverage and evidence quality.
- Reporting blockers or failures per process.
- Proposing additional testing based on risk.
- Explaining impact if a gap is bypassed.

Testers do not implicitly hold authority to:

- Change business rules.
- Accept risks on behalf of product/security/operations owners.
- Guarantee the production environment is safe.
- Authorize releases if governance assigns that power elsewhere.

This does not diminish QA's role. It ensures test conclusions are properly applied in decision-making.

## 7. Facilitating Discussions on Risk and Scope

### 7.1. Test Kickoff

A kickoff meeting should lock down:

- Goals and release milestones.
- Builds, components, users, and flows in scope.
- Test basis and requirement versions.
- Initial risks and priority conditions.
- Environments, data, accounts, and dependencies.
- Roles, owners, and communication channels.
- Completion/exit criteria.
- Unclear points and decision deadlines.

Useful outputs are a **scope statement**, **initial risk register**, **dependency list**, and open questions list.

### 7.2. Risk Workshop

An effective workshop does not just ask "what bugs could happen?"—it walks through:

1. Key flows and assets.
2. Conditions that can trigger failures.
3. Consequences for users and the business.
4. Existing controls and gaps.
5. Ways to detect, recover, and mitigate impact.
6. Owners and decision timing.

Architecture diagrams, data flows, state models, incident history, or user journeys can prompt ideas. Record unagreed risks and assumptions too.

### 7.3. Daily Sync / Checkpoint

Do not turn short standups into reading entire test reports. Each member can share:

- Newly surfaced risks or blockers.
- Changes in builds, data, or environments.
- Important new evidence gathered.
- Blocked tests and whom they depend on.
- Decisions needing owner response.
- Scope or priorities needing adjustment.

If nothing significant changed, update asynchronously via a shared status board.

### 7.4. Triage and Risk Review

Triage should distinguish:

- **Evidenced defect:** actual deviates from expected per test basis.
- **Unrealized risk:** hazardous condition exists, though not yet observed as failure.
- **Environment issue:** blocks test execution or makes results non-representative.
- **Unclear requirement:** lacks a reliable oracle.
- **Scope gap:** a user group/device/flow remains unevaluated.

Each item needs a decision: test further, fix, accept risk, adjust scope, or gather more info. Record owner and review date.

### 7.5. Release Readiness Review

Before releasing, stakeholders should review together:

- Mandatory criteria and high-priority risks.
- Open defects and impacts.
- Blocked/Not Run tests and reasons.
- Differences between test environments and production.
- Monitoring, alerts, backups, rollbacks, and support.
- Residual risks, owners, and acceptance decisions.
- Rollout restrictions or stop conditions, if any.

Never rely solely on Pass rate to decide. One unexecuted S1 test can outweigh 30 passing minor UI tests.

## 8. Tailoring Communication to the Audience

### 8.1. Same Risk, Different Phrasings

Suppose the risk is that two people might both receive confirmation for the same room and time.

| Audience | Recommended Phrasing |
| --- | --- |
| Product owner | "Two employees could both believe they booked the same room. This can cause meeting conflicts and needs a decision on acceptable risk." |
| Developer | "Two independent requests for ROOM-A and overlapping time range may both pass the availability check before transaction commit; we need to check atomicity/constraints and final state." |
| Operations | "Need logs/alerts for booking overlaps, tracking 201 responses and Confirmed counts per room/time; confirm rollback/restore path." |
| Release owner | "Concurrency tests haven't run on the target build because staging DB lacks production-equivalent config. This is a high-risk gap; we need a decision to delay, add testing, or accept conditionally." |
| User representative | "When multiple people book simultaneously, the system needs to clearly indicate who secured the room and who must choose another slot." |

Technical info should suffice for executors; decision info should highlight **impact and options**. No need to send raw logs to pure decision-makers, yet include links to detailed evidence.

### 8.2. Structure of a Short Risk Briefing

A risk briefing can follow this order:

1. **Risk statement:** condition, event, and consequence.
2. **Current status:** still a hypothesis, observed failure, or verified control?
3. **Evidence:** tests/builds/environments and results.
4. **Scope/limitation:** what has and has not been verified.
5. **Impact:** users, data, operations, or release schedule.
6. **Options:** extra testing, scope reduction, mitigation, rollback, or acceptance.
7. **Owner and decision date:** who acts, who decides, and by when.

### 8.3. Distinguishing Fact, Assumption, Risk, and Decision

| Label | How to Write | Example |
| --- | --- | --- |
| **Fact** | Backed by direct evidence | Two requests returned 201 in run R-14 |
| **Assumption** | Unverified, temporarily assumed for planning | Staging uses the same transaction isolation level as production |
| **Risk** | What may happen and its consequence | Two bookings may both become Confirmed |
| **Decision** | Authorized person locks a choice | Delay release until concurrency testing runs on production-like config |

Without labels, readers may mistake an assumption for a fact or a proposal for an approved decision.

## 9. Managing Assumptions, Dependencies, and Open Questions

### 9.1. Assumption Log

An assumption entry should contain:

- Specific ID and description.
- Why the assumption is needed.
- Approver or owner who must answer.
- Impact if the assumption proves false.
- Verification deadline.
- Status: Open, Confirmed, Rejected, Expired.

Example:

| ID | Assumption | What if Wrong? | Owner / Deadline |
| --- | --- | --- | --- |
| A-01 | Staging uses the same transaction isolation mode as production | Concurrency tests may not be representative | DBA/Operations confirm before performance gate |
| A-02 | Sandbox notification preserves production contract | Real integration bugs may slip through | Integration owner |
| A-03 | All bookings use Asia/Ho_Chi_Minh timezone | Time tests may have wrong expectations for users in other regions | Product/API owner |

### 9.2. Dependency Log

Dependencies should be recorded in actionable form:

| ID | Dependency | What Is Needed? | Impact If Delayed | Owner |
| --- | --- | --- | --- | --- |
| D-01 | Staging database | Schema and production-like concurrency config | Cannot run representative concurrency tests | Operations/DBA |
| D-02 | Test accounts | Employee, Admin, and Viewer | Missing authorization evidence | QA/Identity owner |
| D-03 | Notification sandbox | Credentials and callback endpoint | Notification flow untested | Integration owner |
| D-04 | Test data | Boundary schedules and sufficiently large dataset | Cannot recreate conditions | QA/Data owner |

### 9.3. Don't Let Open Questions Vanish in Chat

Unresolved questions should be logged where the whole team can track them, including:

- The question text.
- Which decision is blocked.
- Who holds authority to answer.
- Response deadline.
- Temporary workaround, if any.
- How tests will be updated once answered.

Chat is great for quick discussion, but should never be the sole repository for important decisions.

## 10. Evidence Map and Decision Log

### 10.1. Evidence Map Linking Claims to Evidence

| Claim / Risk | Current Evidence | Limits | What Can Be Stated |
| --- | --- | --- | --- |
| PR-01: no double booking | Unit overlap tests Pass; two sequential requests Pass | No concurrency test yet | Single-request logic passes; concurrent handling unproven |
| PR-02: owner authorization | Employee/Viewer API tests Pass | Admin delegation untested | Two tested roles pass; delegated permissions missing |
| PR-03: timezone | One +07 test Passes | Other device timezones and DST (if supported) untested | Evidence only for the executed configuration |
| PR-04: performance | p95 = 1.7s at 20 VU | Target is 50 VU | 20 VU result does not prove target load readiness |
| PR-05: notifications | Sandbox received one event successfully | Retries/backlog untested | Basic happy path verified |

An evidence map prevents vague "already tested" statements. It pinpoints **which claims are supported, what evidence backs them, and which limits remain**.

### 10.2. Decision Log

An important decision should capture:

| Field | Example |
| --- | --- |
| Decision ID | DEC-REL-04 |
| Date / version | Meeting date and release candidate |
| Issue | No concurrency test yet on production-equivalent environment |
| Evidence | Sequential tests pass; concurrency tests Blocked due to DB config |
| Options | Delay release; provision environment; limit rollout; accept risk |
| Decision | Example: delay until concurrency tests complete |
| Authorized person | Release owner per process |
| Action owner | Operations prepares DB; QA executes tests |
| Revisit condition | New build, test results, configuration change |

A decision log does not need to be long. It needs enough detail for others to understand **why the team chose as it did**, based on what evidence, and who is accountable.

## 11. Assessing and Communicating Residual Risk

### 11.1. Risk Mitigation Does Not Mean Zero Risk

Possible treatments:

- **Avoid:** change design/scope to eliminate the risk condition.
- **Reduce:** lower likelihood or impact via controls and testing.
- **Transfer/share:** shift part of responsibility or risk via contracts/vendors, without eliminating organizational governance responsibility.
- **Accept:** authorized person accepts residual risk with explicit rationale and conditions.

For instance, if production load testing is not yet possible, the team might restrict rollout to a small group, monitor latency/error rates, and prepare rollback triggers. That is conditional mitigation, not proof the system handles full load.

### 11.2. Recording Residual Risk

A residual risk record should include:

- Original risk and status after controls.
- Collected evidence.
- Unverified areas.
- Consequences and affected user groups.
- Monitoring/impact-reduction measures.
- Tracking owner.
- Authorized acceptor.
- Review deadline or closure condition.

Never let QA assume responsibility for accepting risk on behalf of the business owner or designated authority. QA supplies evidence and recommendations; decision authority follows organizational governance.

### 11.3. Writing Scope-Bounded Conclusions

**Overstated claim:**

> The booking system is safe and bug-free.

**Better-grounded statement:**

> On release candidate RC-4 in staging, basic create, view, cancel, and authorization tests passed under recorded conditions. No evidence exists yet for 50 concurrent users or database failover; double-booking risk under contention remains open. The team needs to finish concurrency tests and review recovery plans before the release decision.

The second conclusion does not negate what passed. It **preserves the boundary between existing evidence and unknowns**.

## 12. Scope Changes and Updating Shared Understanding

### 12.1. Requirement Changes Alter the Whole Test Plan

Suppose the product owner changes a rule: administrators are allowed to book rooms on behalf of others. This change affects:

- Role/permission matrix.
- Test data and accounts.
- API contracts and audit events.
- UI showing booker vs. owner.
- Authorization and regression tests.
- Risk of unauthorized access or permission mix-ups.

Do not merely edit one sentence in a doc. Perform a chained impact analysis:

~~~mermaid
flowchart TD
    A["Requirement / scope change"] --> B["Identify affected artifacts and components"]
    B --> C["Update risk register and assumptions"]
    C --> D["Re-evaluate test conditions and test cases"]
    D --> E["Update data, environments, and owners"]
    E --> F["Execute additional tests / reviews"]
    F --> G["Update evidence map and conclusions"]
    G --> H["Notify stakeholders and log decision"]
~~~

### 12.2. When Builds or Environments Change

A Pass on a previous build does not automatically carry over to a new build. Determine:

- Which components changed?
- Which tests are directly or indirectly affected?
- Did configs or feature flags change?
- Did data migrations change?
- Are environments equivalent?
- Are retests, regressions, or new tests needed?

Re-evaluation does not require re-running every test. Select based on **change impact and risk**, yet record the rationale for why a subset was included or excluded.

### 12.3. Updating Information in a Single Source of Truth

To prevent conflicting spreadsheets and messages, designate primary sources for:

- Scope and requirement baseline.
- Risk register and owners.
- Test plans/cases/results.
- Evidence and defects.
- Assumption/dependency log.
- Decision log and release status.

Tools may be an issue tracker, wiki, test management tool, or shared table. What matters is **clear owners, versioning, access rights, and update rules**, not the tool name.

## 13. Handovers and Collaboration on Dependencies or Blockers

### 13.1. What Information Does a Blocker Need?

A good blocker description covers:

1. **What is blocked:** which test condition, decision, or milestone?
2. **Known cause:** missing environment, permissions, data, contract, or decision?
3. **Evidence:** connection error, permission request ticket, missing config.
4. **Impact:** which tests cannot run, which risks lack evidence?
5. **Dependency owner:** who can unblock it?
6. **Needed by:** which milestone is impacted?
7. **Workaround:** can independent parts run or mocks be used within what scope?

Example:

> TC-BOOK-CONCURRENT-01 is Blocked because staging DB does not yet have the transaction configuration needed for concurrency tests. Consequently, PR-01 lacks evidence in a representative environment. DBA/Operations needs to confirm configuration before retest day; meanwhile, QA can finish unit tests and logic reviews, though those results do not substitute for concurrency integration tests.

### 13.2. Handover Between QA and Developers

A good handover includes:

- Test ID, requirement/risk ID, and build.
- Initial conditions and data.
- Steps and expected/actual results.
- Evidence, request IDs, and sanitized logs.
- Reproduction frequency and control conditions.
- What is confirmed vs. what remains hypothesis.
- Specific questions needing developer help.
- Conditions for tester retest after fixing.

Never just send a screenshot saying "please check." Developers need enough facts to start analyzing without rebuilding the entire context.

### 13.3. Handover to Operations/Release

Operations needs to understand:

- Evaluated components and configurations.
- Risks needing monitoring.
- Alert thresholds and failure signals.
- Whether rollback/recovery procedures were tested.
- External dependencies and sandbox limits.
- Owners handling alerts.

The release owner needs to understand **go/no-go conditions**, open issues, risk acceptances, rollout scope, and authorized decision-makers.

## 14. Practice: Sharing Risks and Limits Before Release

### 14.1. Scenario

A release candidate of the booking service has hypothetical results:

- 42/45 tests have outcomes: 39 Pass, 3 Fail.
- 5 tests Blocked by integration environment.
- 4 tests Not Run due to time constraints.
- Unit tests for time-slot logic Pass.
- Two sequential requests booking the same room: second request properly rejected.
- No two-concurrent-requests test yet.
- API authorization tests for Employee and Viewer Pass; Admin delegate role untested.
- Load test at 20 virtual users achieves 1.7s p95; reference target is 50 virtual users.
- Staging lacks the same DB configuration as production.

**Tasks:**

1. Write a brief scope statement clearly listing in-scope and out-of-scope items.
2. Create at least three product risks and one project/dependency risk.
3. State what evidence currently supports each risk and what gaps remain.
4. Identify appropriate owners for each risk.
5. Write one risk briefing for the product owner and one technical message for developers.
6. List what cannot be concluded from the 39 passing tests.
7. Propose pre-release options and identify the authorized decision-maker.
8. Draft a residual risk record if the organization opts for a limited rollout.
9. Identify what must be updated once staging is replaced with a production-like environment.

### 14.2. Analysis Hints

| Risk | Current Evidence | Gaps | Suggested Owner |
| --- | --- | --- | --- |
| PR-01: double booking under concurrency | Unit overlap and sequential requests Pass | No concurrency integration test; staging DB differs from production | Booking team + QA + DBA |
| PR-02: Admin delegate authorization | Employee/Viewer tests Pass | Delegated role untested | Product/Security/QA |
| PR-03: performance at target load | 1.7s p95 at 20 VU | 50 VU target unmeasured | Performance/Operations |
| Project risk: staging differs from production | Known non-equivalent DB config | Integration results may not be representative | Operations/DBA |

**Appropriate conclusion:** positive evidence exists for tested flows and roles; insufficient evidence for concurrency, delegated roles, target load, and production-like config. One cannot infer the service is "safe in all cases" from 39 passing tests.

### 14.3. Example Risk Briefing

> The release candidate currently has 39/42 executed tests passing; 3 tests Fail, 5 Blocked, and 4 Not Run. Single-booking and sequential overlap flows have passing evidence. However, PR-01 regarding two concurrent requests has not been verified in a representative DB environment; load testing reached only 20 VU against a 50 VU target; Admin delegate permissions also remain untested. We recommend holding the release decision until respective owners evaluate these gaps, or defining a limited rollout plan with approved monitoring/rollback. QA supplies evidence and recommendations; the release owner and risk owners decide per authority.

### 14.4. Self-Assessment Criteria

A strong solution:

- States both **in-scope** and **out-of-scope** in the scope statement.
- Includes condition, consequence, owner, and controls for every risk.
- Does not confuse designed test cases with executed tests.
- Does not substitute Pass rate for risk assessment.
- Tailors messages for product and developers to each recipient's purpose.
- Places risk-acceptance decisions with the right authorized person.
- Includes an update plan when environments or requirements change.

## 15. Short Shared Templates for Teams

### 15.1. Scope Statement

~~~text
Product / release / build:
Testing objective:
In-scope components and flows:
Roles / user groups:
Quality attributes:
Test levels / types:
Environment / data:
Dependencies:
Out of scope:
Limits / assumptions:
Exit criteria:
Approver / effective date:
~~~

### 15.2. Risk Register

~~~text
Risk ID:
Risk type (product / project / operational / dependency):
Condition or cause:
Potential event:
Consequence:
Likelihood / exposure:
Impact level:
Signal / trigger:
Control measures:
Current evidence:
Gaps:
Risk owner:
Residual risk:
Revisit date:
~~~

### 15.3. Evidence Map

~~~text
Claim / Requirement / Risk ID:
Build / environment / config:
Test IDs / method:
Tested data and conditions:
Result (Pass / Fail / Blocked / Not Run):
Evidence and storage location:
Verification limits:
Permitted conclusion:
Residual risk:
~~~

### 15.4. Decision Log

~~~text
Decision ID:
Issue / question:
Related scope and risks:
Evidence reviewed:
Options:
Decision:
Rationale:
Authorized person:
Action owner:
Revisit condition / deadline:
Date and version:
~~~

## 16. Common Collaboration Pitfalls

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Reporting only "testing done" | Each party assumes a different scope | State build, flows, risks, and unexecuted tests |
| Omitting out-of-scope items | Readers assume they were verified | Record reasons, impacts, owners, and plans |
| Risk register lacks owners | Risks are forgotten | Assign trackers and review dates |
| Counting only passing tests | Masks Blocked, Not Run, and high risks | Use evidence maps and risk coverage |
| Leaving assumptions in chat | Decisions get lost or misread | Maintain an assumption log and confirm |
| Testers assuming risk-acceptance authority | Misaligned governance responsibility | Separate evidence providers from decision owners |
| Using purely technical jargon with business | Decision-makers miss the impact | Express user consequences and options |
| Using vague phrasing with developers | Hard to reproduce and fix | Record conditions, request IDs, builds, and states |
| Failing to update when scope shifts | Conclusions rest on outdated bases | Perform impact analysis and notify stakeholders |
| Hiding limits to give false reassurance | Release decisions lack grounding | Clearly state knowns, unknowns, and residual risks |

## 17. Summary: Sharing Risk Understanding to Make Sound Decisions Together

Effective testing collaboration requires all parties to share a common understanding of **scope, risks, evidence, and limits**. Scope shows what is being evaluated; the risk register highlights what could cause harm; the evidence map shows which claims have backing; the decision log records who chose what option and why.

Maintain four principles:

1. **State scope clearly:** product, build, environment, users, flows, and untested areas.
2. **Tie risks to owners:** every critical risk needs a tracker, mitigations, and review timing.
3. **Keep conclusions within evidence limits:** distinguish designed tests, executed tests, outcomes, and assumptions.
4. **Route decisions to proper authority:** QA supplies evidence and recommendations; authorized owners decide risk acceptance and releases.

When everyone shares the same view of what has been verified and what remains unknown, the team can prioritize the right work, hand over cleanly, and make responsible quality decisions.
