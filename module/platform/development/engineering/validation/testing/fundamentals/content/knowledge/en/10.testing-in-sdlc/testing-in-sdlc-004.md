# Testing in Agile and the Role of Short Feedback Loops

> **Learning Objectives:** After this lesson, learners will be able to (1) explain testing in Agile as a continuous activity woven throughout development rather than a separate gate at the end; (2) describe feedback loops ranging from seconds to multiple sprints and choose suitable evidence; (3) delineate quality responsibilities across Product Owners, developers, testers, UX, operations, and stakeholders; (4) integrate testing activities into refinement, planning, development, review, and retrospective; (5) structure test automation and CI for fast, trustworthy signals; (6) apply vertical slicing, Definition of Done, and risk-based testing; and (7) evaluate feedback effectiveness using contextual metrics instead of chasing raw test counts or speed alone.

This lesson belongs to the **Testing in the SDLC** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing fundamentals—from distinguishing *error – defect – failure* and *verification – validation*, to test levels and types, test case design, data/environment preparation, choosing manual or automated testing, defect reporting, and risk-based coverage assessment. In Agile contexts, these skills apply continuously within every development cycle. The central question of this lesson is: **How does a team recognize deviations early enough, understand root causes accurately, and adjust the product while changes are still inexpensive?**

## 1. Opening Scenario: Discovering Issues at Sprint End

A team develops a coupon code feature for an online store. During a two-week sprint:

- The Product Owner (PO) writes a user story: "Customers can apply a discount code to eligible orders."
- Developers implement the UI and API.
- Testers wait until the feature is complete before starting to test.
- On the last day of the sprint, testers find the system fails to apply the code to orders right at the minimum threshold.
- The PO states the rule "orders of 500,000 VND and above" includes orders of exactly 500,000 VND.
- The developer interpreted it as "over 500,000 VND" and coded a strict greater-than condition.
- The team also discovers unresolved ambiguity around coupon expiration, usage limits, and retry handling.

The bug might be a single operator in code, yet the team must clarify requirements, fix logic, add tests, run regression, check integration, and assess release impact. Had the team discussed boundary examples during refinement, the differing interpretations could have been caught before coding finished.

This is why **short feedback loops** matter: information about a deviation returns to someone who can act while the scope of change is still small. Feedback can come as a failing test, review comment, prototype, user response, CI alert, operational metric, or UAT result.

## 2. Testing in Agile Is a Continuous Activity

Agile organizes work into short iterations, frequently producing product slices that can be evaluated and adapted. Testing therefore runs throughout the process:

- When refining the backlog: uncovering ambiguous requirements, missing examples, and risks.
- When designing: reviewing flows, states, data, contracts, and testability.
- During development: unit tests, component tests, code reviews, and static analysis.
- During integration: contract, API, integration, and regression tests.
- Once functional slices run: exploratory, usability, system, and acceptance tests.
- During release and operations: monitoring, verifying live behavior, handling incidents, and learning from production data.

**Agile testing does not mean discarding process, documentation, or thorough testing.** It shifts collaboration patterns and feedback timing: testing activities are embedded into daily work, tied to small changes and each increment's goals.

### 2.1. Contrasting "Test at the End" With Continuous Testing

| Aspect | Isolated End-Stage Testing | Continuous Testing in Agile |
|---|---|---|
| Timing of involvement | After most development work finishes | From requirement clarification through post-release |
| Accountability | Testers/QA typically receive the product to inspect | Whole team shares quality responsibility; QA leads testing expertise |
| Ambiguity detection | Often during test execution or UAT | Often caught in refinement, business examples, and reviews |
| Change size | Tends to batch many changes together | Encourages small changes and frequent integration |
| Feedback | Bunched at the end, hard to isolate | Arrives via reviews, tests, CI, users, and operations at many points |
| Defect handling | Easily builds a late-sprint bug queue | Prevented, detected, fixed, and verified within the workflow |
| Risks | Late bugs, insufficient regression time, release pressure | Still carries risks if automation is weak, environments unstable, or quality skipped |

Not every project can release to production every sprint. Some systems require formal approvals, audits, partner integrations, or longer specialized testing. Even so, teams can integrate frequently, test incrementally, and build early evidence in appropriate environments.

### 2.2. Agile Does Not Mean "No Documentation"

Documentation should be just enough for collaboration and traceability:

- Agreed acceptance criteria and examples.
- Test cases/charters for critical risks.
- Needed test data and environments.
- Evidence-backed bug reports.
- Test results, limitations, and residual risks.
- Authorized acceptance or release decisions.

Teams can store this information in backlogs, pull requests, test management tools, pipelines, and dashboards. Value lies in information being **accurate, current, and used**, not in page counts.

## 3. What Is a Short Feedback Loop?

A **feedback loop** is a cycle that generates information about an action's outcome and routes it to someone able to evaluate and adjust subsequent actions.

A feedback loop typically has four steps:

1. **Act:** change a requirement, code, configuration, or product behavior.
2. **Observe:** review, test, measure, or gather feedback.
3. **Evaluate:** compare actual against expected results, goals, or risks.
4. **Adjust:** fix, clarify, revise design, add controls, or update plans.

~~~mermaid
flowchart LR
  A["Small change"] --> B["Check / observe"]
  B --> C["Evidence-based feedback"]
  C --> D["Evaluate with stakeholders"]
  D --> E["Adjust"]
  E --> A
~~~

Short feedback loops yield three benefits:

- **Lower detection latency:** issues surface close to when the change was made.
- **Smaller investigation scope:** fewer concurrent changes make root-cause isolation easier.
- **Faster learning:** the team sharpens its grasp of needs, technology, and usage with each pass.

A short feedback loop is not merely running fast tests. If tests return in seconds yet use wrong oracles, flake constantly, or go unread, the team gets no useful feedback.

### 3.1. Feedback Loops Across Multiple Timescales

| Feedback Loop | Typical Timescale | Feedback Source | Example |
|---|---|---|---|
| **While coding** | Seconds to minutes | Compiler, linter, type checker, unit tests | Catching discount miscalculation at a boundary value. |
| **In pull requests** | Minutes to hours | Code review, CI, security/static analysis | Reviewer spots a missing authorization check. |
| **During integration** | Minutes to hours | Contract, integration, component tests | Order and payment APIs disagree on status enums. |
| **Within the sprint** | Hours to days | Exploratory, demo, acceptance, daily collaboration | PO walks through a real journey and clarifies missing criteria. |
| **Across increments** | Days to sprints | Sprint review, user feedback, product analytics | Team redesigns checkout flow because users misread status. |
| **Post-release** | Hours to days | Monitoring, support, incidents, analytics | Pending transaction rate climbs after a release. |

No single fixed threshold suits every loop. A transaction-processing service needs near-real-time alerting; a UX evaluation may require recruiting participants over several days. The goal is reducing latency **commensurate with risk and decision needs**.

### 3.2. Fast Feedback and Trustworthy Feedback

A useful signal needs:

- Linkage to a specific build, version, data set, and environment.
- Clear expected results or interpretation criteria.
- Reproducibility or traceability when needed.
- Clear distinction between product defects versus test code, data, and environment issues.
- Delivery to someone authorized to act.
- Clear next action: fix, investigate, accept risk, or update requirements.

**Speed cannot compensate for unreliability.** A blazingly fast pipeline firing constant false alarms trains teams to ignore real warnings. Conversely, a deep test taking hours remains valuable if it verifies high-risk areas that fast tests cannot cover.

## 4. Quality Is a Whole-Team Responsibility

Agile emphasizes cross-functional teamwork. Quality cannot simply be handed over to a single individual or department at the end of the pipeline.

### 4.1. Roles and Contributions

| Role | Contribution to Testing and Feedback |
|---|---|
| **Product Owner/Product Manager** | Clarifies value, prioritizes backlog, finalizes acceptance criteria, and decides within authority. |
| **Business Analyst/domain expert** | Clarifies rules, exceptions, decision tables, and valid/invalid examples. |
| **Developer** | Writes unit/component tests, reviews code, designs for testability, helps triage and fix defects. |
| **Tester/QA** | Analyzes risks, designs tests, runs exploratory tests, shapes automation strategy, evaluates evidence, advises on quality. |
| **UX/Design** | Evaluates prototypes, usability, copy, accessibility, and user behavior feedback. |
| **DevOps/SRE/Operations** | Supports CI/CD, environments, observability, deployments, rollbacks, and production feedback. |
| **User/customer representative** | Validates whether tasks, context, and outcomes satisfy real-world needs. |
| **Security/compliance/domain specialist** | Supplies specialized criteria and evidence when risks or obligations require. |

A team may or may not have dedicated QA specialists. **Whole-team quality does not mean everyone performs identical tasks.** QA still contributes deep expertise in test strategy, risk analysis, testability, exploratory testing, and evidence rigor; developers remain accountable for verifying the code they write.

### 4.2. Three Responsibilities to Distinguish

- **Building quality in:** designing and implementing correctly, clarifying requirements, preventing errors.
- **Evaluating quality:** checking, reviewing, measuring, and gathering evidence.
- **Risk acceptance decisions:** authorized decision-makers reviewing evidence and deciding whether to accept outcomes.

Do not assume testers carry sole responsibility for quality, nor that testers unilaterally decide all business risks. Roles and authorities must be agreed upon.

## 5. Embedding Testing Into Every Sprint Event

A sprint should never contain a single "testing day." Testing activities weave into every event and task.

### 5.1. Backlog Refinement – Clarifying Before Development

During refinement, PO/BA, developers, and testers inspect user stories together to surface gaps before committing.

Useful questions:

- Who is the user and what goal must be achieved?
- What are the preconditions, inputs, expected outcomes, and exceptions?
- Which boundary rules, permissions, data, states, and dependencies matter?
- Are there non-functional criteria or security obligations?
- Can the story be split smaller while still delivering value?
- Which environments, data, or specialists are required?
- What will prove the story is complete?

For example, the "Customer uses a coupon at checkout" story should clarify whether the minimum threshold includes the exact boundary value, how expired coupons behave, what message shows when usage limits are exhausted, and whether retries could apply it twice.

**Output:** a story with well-understood scope, acceptance criteria, initial risks, examples, and identified dependencies.

### 5.2. Sprint Planning – Planning With Quality Inside the Work

When selecting stories for a sprint, the team accounts for both building and verifying:

- Test design and acceptance criteria review.
- Unit/API/contract tests.
- Automation additions or updates.
- Exploratory testing and UAT if appropriate.
- Data, environment, and permission setup.
- Triage, fixes, retesting, and regression.
- Evidence required for the Definition of Done.

Never estimate a story by coding time alone. If a feature depends on a sandbox or needs security review, include those dependencies and effort in the plan.

### 5.3. During Development – Checking Close to Changes

Developers and testers can collaborate in several ways:

- Developers write unit tests alongside new logic.
- Testers analyze boundary cases and negative scenarios.
- Pairing to write tests for hard-to-reproduce behaviors.
- Reviewing test oracles and test data prior to automation.
- Running fast tests locally and in CI.
- Integrating small slices rather than waiting on a large feature branch.

When testers engage early, they can raise testability questions: which API checks final state, are correlation IDs available, can clocks be controlled in tests, and does the dependency offer a sandbox?

### 5.4. Daily Collaboration – Syncing and Unblocking

Daily Scrums or daily syncs should focus on progress toward the sprint goal, blockers, and coordination—not reciting per-test-case status reports.

Examples of high-value updates:

- "Contract tests are failing because the payment API changed schema; dev and QA will confirm the contract version."
- "Sandbox lacks callback permissions; this dependency may block retry tests tomorrow."
- "Checkout story has unit/API tests; exploratory testing for timeouts and support flows is being prepared."
- "High-severity defect found in transaction state; team needs to triage and adjust priorities."

### 5.5. Sprint Review – Feedback on the Increment

The Sprint Review is an opportunity to inspect the increment and discuss outcomes, changes, and next steps with stakeholders. A demo does not replace testing. A smooth walkthrough does not prove all exceptions, access controls, or load conditions pass.

Present:

- Which goals/stories met the Definition of Done?
- Which behaviors were verified by tests?
- What risks or limitations remain?
- Does user/business feedback reshape the backlog?
- Are further experiments needed before expanding release?

### 5.6. Retrospective – Improving How Feedback Is Created and Received

Retrospectives focus on improving team workflows, not assigning blame. Useful questions:

- Which feedback loops were too slow or unreliable?
- Which tests were frequently flaky or hard to triage?
- Which requirements were clarified too late?
- Which environments/data commonly blocked testing?
- Which defects recurred due to missing regression or reviews?
- What process adjustment will deliver earlier signals next sprint?

A good outcome is one or two improvement actions with owners and ways to verify effectiveness next sprint.

## 6. Acceptance Criteria and Definition of Done

These two concepts are often confused.

### 6.1. Acceptance Criteria – Conditions for Accepting a Story

Acceptance criteria describe conditions a feature must meet to be accepted against agreed needs and rules.

Coupon story example:

- Orders of 500,000 VND and above qualify for the discount.
- Orders below the threshold are rejected with an appropriate reason.
- Expired or exhausted coupons are not applied.
- Discounted totals follow approved rounding and cap rules.
- Retries with the same intent do not apply the discount twice or create duplicate charges.

Criteria must be confirmed with the PO/business and be translatable into test conditions and test cases.

### 6.2. Definition of Done – Shared Completion Standard

The **Definition of Done (DoD)** is the shared quality standard a team applies to an increment or work item before declaring it complete. A DoD may include:

- Code reviewed per team workflow.
- Appropriate unit tests added/updated and passing.
- Related integration/contract tests executed.
- No remaining defects exceeding defined thresholds.
- Required docs, logs, or configs updated.
- Security/accessibility/performance checks performed when in scope.
- Test evidence and statuses archived.
- No unfinished work hidden under a "done" label.

The DoD should reflect product context and team capabilities; it is not an immutable checklist identical across all teams.

### 6.3. Can a Story Meet Acceptance Criteria Yet Not Be Done?

Yes—if business behavior works, yet reviews, regression, operational docs, or mandatory DoD controls are missing. Conversely, code may satisfy technical DoD checks while story acceptance criteria fail.

| Acceptance Criteria | Definition of Done |
|---|---|
| Tied to specific outcomes of a story/feature. | Applies broadly across increments or work item types. |
| Answers "What must this feature do to be accepted?" | Answers "What quality standards must the team fulfill to call work complete?" |
| Typically confirmed with PO/business. | Agreed by the team and organization, per governance model. |
| May differ from story to story. | Usually more stable, possibly with risk-based additions. |

Never lower the DoD just to mark substandard work "Done" and keep sprint charts looking tidy.

## 7. Slicing Work Small for Early Testing and Feedback

Oversized stories force teams to integrate and test near the end of a sprint. **Vertical slicing** yields runnable slices of behavior that can be evaluated early.

### 7.1. Slicing by User Value Rather Than Technical Layer

Consider a large story: "Build full payment capability."

Slicing by technical layer might produce:
- Sprint A: build database only.
- Sprint B: build API only.
- Sprint C: build UI only.
- Sprint D: finally integrate everything.

This delays having any verifiable end-to-end journey.

Slicing vertically might look like:

1. Sandbox payment for one method, one order type, happy path.
2. Add failure states and retry instructions.
3. Add timeouts and undetermined-status lookup.
4. Add retry/idempotency and reconciliation.
5. Expand payment methods, permissions, and edge cases.

Each slice includes the UI/API/database/tests needed to deliver a complete slice of behavior on a small scale.

### 7.2. Small Slices Must Still Preserve Quality

Never slice by temporarily skipping security, logging, or critical tests and promising "we'll do it later" when those controls are essential to the slice being built.

A valuable slice should have:

- A clear user or business goal.
- Sufficient acceptance criteria.
- A test basis and expected results.
- Ways to observe outputs/states/side effects.
- Safe conditions to demo or release.
- Documented limitations if restricted to a test environment.

### 7.3. Example Slice Sequence for Coupons

| Slice | Verifiable Value | Needed Feedback |
|---|---|---|
| 1 | Customer applies a valid code to a simple order | Unit/API tests, business confirms calculation |
| 2 | Handle thresholds, expired, and exhausted coupons | Boundary/negative tests, decision table |
| 3 | Prevent duplicate application on retries or concurrent submits | Integration/concurrency tests |
| 4 | Understandable error messages and states on rejection | Exploratory/usability tests |
| 5 | Reconciliation, monitoring, and recovery when coupon service fails | Operational/reliability tests |

Each slice creates opportunities to learn and refine the backlog. Teams do not need to wait for the entire feature to finish before validating critical behaviors.

## 8. Automation and CI Create Fast Technical Feedback Loops

**Continuous Integration (CI)** is the practice of merging changes frequently into a shared branch and running automated checks to detect integration problems early. CI works well when tests are trustworthy, builds are reproducible, and teams act quickly on feedback.

### 8.1. A Reference Pipeline

~~~mermaid
flowchart TD
  A["Commit / Pull Request"] --> B["Format, lint, static analysis"]
  B --> C["Build"]
  C --> D["Unit tests"]
  D --> E["Component / contract tests"]
  E --> F["Integration tests"]
  F --> G["Deploy test environment"]
  G --> H["Smoke / API / E2E subset"]
  H --> I["Publish result and evidence"]
  I --> J["Review / merge / next action"]
~~~

Not every pipeline needs the exact same order or every test type on every pull request. A sound pipeline typically tiers checks:

- **Fast and frequent:** formatting, linting, type checks, unit tests.
- **Change/dependency-triggered:** component, contract, integration tests.
- **On main branch or pre-release:** broader system/E2E, security, performance, and wider regression.
- **Intentional manual:** exploratory, usability, UAT, and specialist reviews.

### 8.2. Test Pyramid and Distributing Feedback Costs

A common model is the test pyramid:

- Many small, fast, stable unit tests.
- A moderate number of component/integration/API tests.
- Fewer broad, slower, environment-sensitive E2E/UI tests.

~~~text
                 /\
                /  \
               / E2E\          Fewer, broad scope
              /------\
             / API /  \
            /Integration\      Moderate, checks boundaries
           /--------------\
          /   Unit tests   \    More numerous, fast feedback
         /__________________\
~~~

### 8.3. Optimizing CI Feedback Time

- Run fast tests first to catch obvious defects quickly.
- Run tests in parallel when tests are isolated and infrastructure supports it.
- Selectively run change-impacted scope when reliable change-detection exists.
- Use caching/incremental builds without skewing correctness.
- Keep test data isolated with proper cleanup.
- Capture logs, traces, artifacts, and test reports immediately on failure.
- Classify failures into test code, environment, or product issues.
- Monitor pipeline queue wait time, not just execution time.

If pipelines slow down, teams can split fast feedback from scheduled deeper checks, without inadvertently dropping critical risk coverage.

### 8.4. Flaky Tests Break the Feedback Loop

A flaky test yields inconsistent outcomes across runs under supposedly equivalent conditions. Causes include timing, shared data, run order, network glitches, dependencies, or product race conditions.

How to address them:

1. Preserve failure evidence alongside build/environment details.
2. Reproduce under control, changing one variable at a time.
3. Verify test setup, clocks, data, and synchronization.
4. Check for real race conditions in the product; never assume it is merely a test bug.
5. Fix the root cause, improve observability, and rerun.
6. If quarantine is unavoidable, record an owner, reason, risk, and fix deadline.

Retrying until green is not a fix. A green pipeline achieved by ignoring unreliable tests does not make the product safe.

## 9. Continuous Testing Does Not Mean Automating Everything

Some activities require human judgment:

- **Exploratory testing:** testers learn about the product while designing and executing tests, adapting based on observed signals.
- **Usability testing:** observing real users perform tasks and spotting friction.
- **Acceptance/UAT:** business representatives confirming rules and outcomes.
- **Requirements/design reviews:** surfacing assumptions before code exists.
- **Security reviews and threat modeling:** specialists analyzing threats and designing controls.
- **Incident reviews:** humans synthesizing context, causes, and improvements.

Automation pays off when checks repeat frequently, oracles are clear, data is reproducible, and maintenance costs are reasonable. Manual/exploratory testing excels when exploring unknown spaces or evaluating user experience.

### 9.1. Where Does Automation Assist Humans?

| Activity | Automation Assists | Humans Still Needed For |
|---|---|---|
| Regression | Rerunning many cases consistently | Selecting risks, reviewing oracles and new cases |
| API/contract | Checking schemas, statuses, and conditions | Confirming business meaning and contract versions |
| Performance | Generating load, collecting metrics, comparing | Designing representative workload models, interpreting impact |
| Security scanning | Finding known vulnerability patterns | Assessing exploitability, business logic, and false positives |
| Visual/UI | Comparing screenshots and states | Judging copy, usability, and real accessibility |
| Monitoring | Alerting on anomalies | Investigating, deciding responses, and accepting risks |

## 10. Post-Release Feedback Loops: Connecting Agile to Operations

Agile does not stop when the team demos an increment. Production feedback tests assumptions and reveals real user behavior.

### 10.1. Shift-Left and Shift-Right

- **Shift-left:** bringing clarification, reviews, testing, and risk analysis earlier in the lifecycle.
- **Shift-right:** observing, verifying, and learning from system behavior in live environments post-release with proper controls.

Both complement each other. Shift-left cannot predict every production condition; shift-right should never replace pre-release testing.

Example:
- Pre-release: test timeouts, retries, permissions, and migrations in staging.
- Post-release: track pending transaction rates, callback errors, completion times, and support tickets.
- On anomaly signals: throttle rollout, rollback/disable feature flags per runbook, investigate, and add regression tests.

### 10.2. Canary, Feature Flags, and Controlled Rollouts

Techniques that limit blast radius during deployment:

- **Feature flags:** toggling features by user group or condition.
- **Canary releases:** deploying to a small slice of traffic/users and observing.
- **Progressive rollouts:** gradually expanding exposure as metrics and criteria pass.
- **Rollback/roll-forward:** reverting or patching forward per prepared procedures.

These techniques do not automatically make releases safe. Teams must define metrics, stop thresholds, on-call owners, rollback feasibility, data impact, and handling of in-flight transactions.

### 10.3. Telemetry Is Part of Receiving Feedback

An unobservable system slows feedback loops down. Based on risk, ensure:

- Structured logs with correlation IDs.
- Business-outcome metrics, not just CPU/memory.
- Distributed traces across services.
- Alerts with owners and runbooks.
- Dashboards distinguishing real errors, valid rejections, and anomalous traffic.
- Sensitive data protection and retention policies.

For example, monitoring only HTTP 5xx misses cases where an API returns 200 while orders stay pending indefinitely. Track business metrics like **time from PaymentRequested to terminal state**, unreconciled transaction rates, and duplicate transaction counts.

## 11. Measuring Feedback Loop Effectiveness

No single metric captures Agile testing quality. Combine timeliness, reliability, risk, and product outcomes.

| Metric | Meaning | Must Read Alongside |
|---|---|---|
| **Feedback latency** | Time from change to useful test signal | Test type, risk level, and triage time |
| **Build/CI duration** | Time for pipeline to deliver results | Queue time, flaky rate, test scope |
| **Change failure rate** | Share of deployments requiring rollback/hotfix/incident per team definition | Change size, detection level, measurement window |
| **Defect escape** | Defects discovered after release | Severity, usage volume, telemetry, reporting method |
| **Lead time for change** | Time from code entering development stream to deployment per definition | Approvals, dependencies, batch size |
| **Flaky test rate** | Share of tests with unstable outcomes | Causes, CI impact, product risk |
| **Risk coverage** | Critical risks backed by appropriate verification evidence | Weights, mandatory criteria, unchecked areas |
| **MTTR/restore time** | Time to restore service per operational definition | Severity, incident type, automation level |
| **Rework** | Work redone due to mismatches or missing information | Root cause types, scope changes, complexity |

### 11.1. Example Measuring Feedback Latency

Suppose a team records:
- Commit pushed at 09:10.
- CI starts at 09:12.
- Unit/contract tests finish at 09:16.
- Failure notification arrives at 09:17.
- Developer identifies root cause at 09:25.

Measurements:
- Queue time: 2 minutes.
- Execution time: 4 minutes.
- Notification delay: 1 minute.
- Time to diagnosis: 15 minutes from commit.

These figures pinpoint bottlenecks: scarce runners, slow tests, or logs lacking diagnostic detail. Do not optimize execution time if queue wait or diagnosis time is the real bottleneck.

### 11.2. Avoiding Gaming Metrics

Metrics can be gamed if used in isolation:

- **Passing test count:** can be inflated with weak assertions.
- **Bugs found:** can be inflated by splitting tickets or logging test bugs.
- **Code coverage:** does not prove assertions check critical behavior.
- **Release velocity:** can rise if risk-based testing is skipped.
- **Low defect rate:** may stem from poor telemetry or users not reporting issues.
- **Short CI duration:** may come from stripping deep tests out of the pipeline.

Use metrics to ask questions and improve the system, never as individual productivity scores or sole quality proof.

## 12. Running Example: A Sprint Building the Coupon Feature

### 12.1. Sprint Goal

The team wants customers to apply coupon codes to eligible orders, clearly understand rejection reasons, and never receive duplicate applications on retries.

Illustrative acceptance criteria:

- Orders ≥ 500,000 VND receive a 10% discount if the coupon is valid and customer has remaining uses.
- Orders below threshold are rejected with an appropriate message.
- Expired/exhausted coupons are not applied.
- Retries with the same intent do not apply duplicate discounts or transactions.
- Order totals and statuses stay consistent with approved rules.

### 12.2. Feedback Loops During the Sprint

| Timing | Activity | Feedback | Possible Adjustments |
|---|---|---|---|
| Refinement | BA/PO/QA write examples: 499,999; 500,000; 500,001 | Threshold ambiguity detected | Lock down rule before coding |
| Planning | Slice story by verifiable behaviors | Coupon service dependency spotted | Book sandbox, prepare mocks |
| Development | Unit tests for discount calculation | Boundary test fails | Fix comparison operator before PR |
| Pull request | Review + CI | Contract test detects missing error code in response | Update API contract and tests |
| Integration | Test expired coupon and retries | Late callback leaves status unclear | Add state/timeout tests |
| Sprint review | Demo and users test messages | Users misunderstand "coupon unavailable" | Adjust UI copy and behavior |
| Retrospective | Review sandbox wait times | Dependency slowed feedback | Build stubs/contract tests early, reserve sandbox slot |

The team does not wait until sprint end to discover the threshold rule was unclear. Each loop yields specific evidence with accountable owners.

### 12.3. A Key Test Case

**TC-COUPON-BOUNDARY-01 – Apply Coupon at Exact Threshold**

| Field | Content |
|---|---|
| Precondition | Coupon valid, customer has remaining uses, cart contains no excluded items. |
| Input | Eligible pre-discount subtotal = 500,000 VND; 10% discount coupon. |
| Action | Submit apply-coupon request and trigger order recalculation. |
| Expected output | Accepted result; 50,000 VND discount per illustrative rule. |
| Expected state | Coupon usage recorded per rules; order total = 450,000 VND; no duplicate state created. |
| Expected side effects | Event/notification emitted once per contract; no payment capture if flow has not reached payment. |
| Evidence | API response, order readback, coupon usage, event trace, correlation ID. |

Then add tests for 499,999 VND and 500,001 VND to verify both sides of the boundary. A single boundary test alone does not verify the full partition.

## 13. When Feedback Loops Get Bottlenecked

### 13.1. Common Symptoms

- Testers receive stories only after developers declare coding complete.
- PRs sit idle awaiting reviewers.
- CI frequently turns red due to flaky tests or unstable environments.
- Shared sandboxes lack scheduling or suffer data collisions.
- Bugs are logged without triage owners.
- UAT runs right before release with no time left for fixes and retests.
- Test reports list only pass/fail without logs or traces.
- Production incidents occur without corresponding regression tests added.

### 13.2. Find the Bottleneck Before Buying Tools

Measure elapsed time per segment:

1. Wait time before review begins.
2. Time from commit to CI start.
3. Pipeline execution duration.
4. Time from failure to triage.
5. Wait time for environments/data/partners.
6. Time from fix to retest/regression.
7. Wait time for business or release decisions.

If the biggest delay is **waiting for a sandbox**, adding test runners will not help. If the root cause is **tests lacking oracles**, speeding up the pipeline will not make expectations accurate. If **nobody owns decisions**, clarify authority and accountability.

### 13.3. Step-by-Step Improvements

- Standardize acceptance criteria and examples before development.
- Slice stories small and integrate often.
- Automate fast, trustworthy checks at appropriate layers.
- Isolate data; improve setup and cleanup.
- Improve observability to speed up triage.
- Schedule and assign owners for external dependencies.
- Reserve sprint capacity for defect fixes and regression.
- Feed production incidents and feedback back into the backlog and test basis.
- Re-evaluate the DoD when defects recur or risks shift.

Do not try changing everything at once. Target the highest-impact bottleneck, experiment for one or two sprints, and measure whether feedback genuinely improved.

## 14. Common Misconceptions About Agile Testing

| Misconception | Better Understanding |
|---|---|
| "Agile doesn't need test plans." | Needs right-sized planning covering scope, risks, resources, and decisions. |
| "Testers must test after developers finish." | Testers can contribute from refinement, design, and during development. |
| "Whole-team quality means no specialized QA is needed." | QA contributes deep testing skills; quality accountability is shared. |
| "Short sprints mean shallow testing." | Deep risk-based testing is achieved through slicing and multi-layered feedback. |
| "Green CI means ready to release." | CI only proves configured checks pass within scope; UAT, security, ops, and other risks remain. |
| "Every test must be automated." | Choose automation by repeatability, oracle clarity, cost, and value; exploratory testing needs humans. |
| "Never log defects at the end of a sprint." | Defects must be logged and prioritized transparently; the team decides whether to fix in-sprint or backlog by risk. |
| "Not releasing every sprint means we aren't Agile." | Continuous integration and testing work even when releases require separate control gates. |
| "Faster feedback is always better in every case." | Balance speed, reliability, and risk; deep testing may require time. |
| "Definition of Done is just a QA checklist." | DoD is a shared team/org standard spanning many quality and operational dimensions. |

## 15. Practice Exercise: Shortening Feedback Loops for an Appointment Booking Team

### Context

A team develops a medical appointment booking app in two-week sprints. Currently:

- PO writes stories at the start of the sprint.
- Developers finish coding on day 8.
- Testers start testing on day 9.
- Payment sandbox is prepared only on day 10.
- UAT takes place on day 11.
- A callback bug is discovered on day 12; no time remains for regression.
- CI runs only builds and unit tests; integration tests are manual.
- The team regularly carries unfinished stories into the next sprint.

### 15.1. Tasks

1. Identify at least five causes of delayed feedback.
2. Redesign refinement and planning to clarify the test basis, risks, and dependencies.
3. Propose feedback loops at commit, PR, integration, sprint, and post-release levels.
4. Define responsibilities for PO/BA, developers, QA, SRE, and user representatives.
5. Propose a minimum suitable Definition of Done for booking/payment stories.
6. State how to handle flaky tests or a blocked sandbox.
7. Select three metrics to evaluate improvements over the next two sprints.
8. Explain why adding more E2E tests on day 9 will not necessarily solve the bottleneck.

### 15.2. Suggested Answers

**Causes of late feedback:**

- Testers join too late.
- Acceptance criteria omit callback/timeout cases.
- Sandbox and data are prepared near sprint end.
- CI lacks integration/contract tests.
- Stories are too large, integrating only near completion.
- No capacity reserved for fixes/retesting/regression.
- UAT and dependencies are not scheduled early.

**Refinement/planning improvements:**

- Write booking and payment state examples covering timeouts, retries, and cancellations.
- BA/PO confirm oracles and criteria; QA spots risks and test conditions.
- Developers clarify APIs/contracts and observability.
- SRE prepares sandbox, callbacks, logs, and permissions upfront.
- Slice stories vertically so each slice is demoable/testable.
- Include automation, exploratory testing, UAT, and regression in estimates.

**Feedback loops:**

- Commit: linting, unit tests, and static analysis.
- PR: code review, contract tests, appropriate security checks.
- Integration: integration tests with controlled sandbox/stubs.
- Sprint: exploratory testing, demos, UAT, and daily triage.
- Post-release: tracking callback delays, pending appointments, duplicate errors, and support tickets.

**Sample DoD:** code review passed; relevant unit tests passing; key contract/integration tests passing; acceptance criteria backed by evidence; no unresolved severe defects lacking authorized disposition; sufficient logs/traces; support docs and rollback updated as needed.

**Blocked sandbox:** keep status `blocked`, log dependency and owner; use contract tests/mocks to check what can be tested; never claim real integration is verified; schedule sandbox access and evaluate residual risk before decisions.

**Three suggested metrics:** feedback latency from commit to CI result; environment/sandbox wait time; defect escape or post-release callback failure rate. Flaky rate and triage time can also help. Compare using consistent definitions across two sprints and note traffic/scope shifts.

**Why adding E2E on day 9 fails to fix the bottleneck:** E2E still runs only after coding ends, still lacks the sandbox, expecteds, or fix time. The bottleneck lies in late refinement, dependencies, and late integration; feedback needs shortening across multiple layers.

### Self-Check Questions

1. How does testing in Agile differ from end-stage testing?
2. What steps make up a feedback loop?
3. Why can fast yet flaky feedback degrade decision quality?
4. Does whole-team quality mean everyone holds identical specialist responsibilities?
5. How do Acceptance Criteria differ from Definition of Done?
6. Why does slicing stories vertically enable earlier testing?
7. What does a green CI build prove and not prove?
8. When does exploratory/manual testing offer more value than automation?
9. How do shift-left and shift-right complement each other?
10. Why should passing test count never be the sole quality metric?
11. If a sandbox is blocked, how should the team report and adapt?
12. How do Sprint Review and Retrospective generate two distinct types of feedback?

**Answer guidelines:** (1) Testing activities embed throughout development for early, continuous feedback. (2) Act, observe, evaluate, adjust. (3) Unreliable signals waste triage time or train teams to ignore real failures. (4) Quality is shared, yet roles retain distinct expertise and accountabilities. (5) Acceptance criteria belong to a story; DoD is the shared completion standard. (6) Each slice yields runnable, testable behavior for feedback. (7) Only configured checks passed on that build/environment; does not prove all needs/risks are met. (8) When exploring, assessing UX, or oracles are hard to automate. (9) Shift-left detects early; shift-right learns from live usage and controls post-release. (10) Assertions may be weak, tests duplicated, or risks missed. (11) Log blocked, use bounded substitute evidence, set owner/deadline, and assess risk. (12) Review gathers feedback on the increment/product; retrospective improves how the team works.

## 16. Checklist for Organizing Testing in a Sprint

- [ ] Sprint goals and product risks are shared and understood?
- [ ] Tester/QA participates in refinement before stories are committed?
- [ ] Acceptance criteria include examples, boundary conditions, and exceptions?
- [ ] Stories are sliced small enough for early integration and testing?
- [ ] Test design, automation, exploratory testing, and regression are planned?
- [ ] Developers write appropriate unit/component tests and conduct reviews?
- [ ] CI delivers fast, trustworthy feedback with evidence?
- [ ] Test data, sandboxes, permissions, environments, and owners are ready?
- [ ] Flaky tests, blocked tests, and defects follow clear handling workflows?
- [ ] Definition of Done includes appropriate quality standards?
- [ ] Sprint Review gathers feedback from relevant stakeholders/users?
- [ ] Production feedback/monitoring feeds back into the backlog?
- [ ] Retrospective yields feedback-loop improvement actions with owners?
- [ ] Reporting distinguishes tested scope, untested scope, and residual risks?

---

**Key takeaway:** In Agile, testing is a continuous whole-team activity starting from clarifying needs and extending through learning from post-release product behavior. **Short feedback loops** detect deviations close to changes, isolate root causes, and enable adjustments while fix costs remain low. For feedback loops to deliver value, teams need clear criteria, trustworthy tests, ready environments/data, clear role collaboration, and actionable evidence. Speed only matters when paired with reliability and focus on critical risks.
