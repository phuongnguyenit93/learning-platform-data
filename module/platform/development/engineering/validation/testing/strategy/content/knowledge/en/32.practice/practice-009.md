# Evaluating a Strategy Over-Reliant on E2E or Manual Testing

A testing strategy can create a sense of security because many scenarios traverse the entire system or a team of testers runs manual procedures before every release. However, when most quality evidence comes only from end-to-end (E2E) testing or manual testing, teams often face slow feedback, high maintenance costs, difficult root-cause analysis, and missed small changes between test cycles. A simple change may have to wait for an entire environment to spin up; a defect in a small function may surface only after multiple services have already interacted.

Evaluating over-reliance on E2E or manual testing means examining the test portfolio, workflows, covered risks, costs, and signal quality to determine whether the team is using the right test types at the right levels. The goal is not eliminating E2E or manual testing. E2E is necessary to verify user journeys and system coordination; manual testing is necessary for exploration, usability, and situations requiring judgment. The problem arises when they become the default verification method for nearly every rule and change.

A balanced strategy places checks at the layer where defects are caught earliest, fastest, and with the clearest cause, then uses integration, contract, E2E, and manual testing to confirm risks requiring a broader view. Allocation must rest on product risks, architecture, testability, and actual evidence.

## 1. Recognizing Signs of Over-Reliance

Do not conclude a strategy is imbalanced merely because there are many E2E tests or manual activities. A system with complex business workflows, heavy third-party integrations, or strict user-journey requirements may genuinely require substantial E2E coverage. Examine the role of those checks, the defects they catch, operational cost, and whether another test layer fits better.

Common warning signs:

- Most changes must wait for a large E2E suite to finish before yielding reliable signals.
- Unit, component, API, or contract tests are scarce, weak, or unmaintained.
- Many simple logic bugs are discovered only in the UI or at the end of a journey.
- One failing E2E forces the team to investigate multiple services, data stores, and environments before finding the cause.
- The E2E suite is chronically flaky due to timing, animations, selectors, shared data, or network dependencies.
- Execution and queue times push teams to skip tests, rerun repeatedly, or delay merges.
- Testers repeat identical steps before every release, yet evidence is not stored or reused effectively.
- Manual testing mostly verifies rules that could be automated at lower layers.
- Manual testing depends on a few individuals who know the procedures, making handover and scaling hard.
- Every small change triggers manual retesting of the whole system.
- Reports state "journey failed" without identifying which component, contract, or invariant broke.
- The team has many E2E scripts yet lacks negative testing, boundary values, access-control checks, or API-level error tests.

A single sign is insufficient to conclude. Combine timing data, flaky rates, defect escapes, risk coverage, manual effort, and team feedback.

## 2. Distinguishing Test Levels and Purposes

Before evaluating the portfolio, distinguish test types by scope and goal. Names differ across frameworks, so describe real boundaries: which components run live, which are replaced, and what is being verified.

| Level/type | Typical scope | Core question | Feedback characteristics |
|---|---|---|---|
| Unit test | Function, class, or small logic unit; dependencies usually replaced | Is the internal rule or invariant right? | Usually fast, isolated, and easy to diagnose |
| Component/service test | One component or service with controlled dependencies | Does the component handle inputs, state, and errors properly? | Faster than E2E, broader scope than unit |
| API test | Communication across a service's API | Are contracts, validation, authorization, and API behavior right? | Covers many cases without needing a UI |
| Contract test | Alignment between consumer and provider per contract | Do both sides share schema, status, and semantics? | Focused on integration boundaries |
| Integration test | Two or more components talking via real or controlled dependencies | Are coordination, transactions, messages, and data right? | Catches boundary bugs, requires environment management |
| System/E2E test | Integrated system via user journeys or flows | Does a critical journey work end to end? | Broad scope, often time-consuming and hard to localize |
| Exploratory manual testing | Tester actively explores the product | Are there unexpected behaviors, UX issues, or unassumed risks? | Flexible, depends on tester skill and note-taking |
| Acceptance / guided exploratory | Users or testers evaluate criteria and usage context | Does the product meet business needs and rules? | Requires judgment, dialogue, and clear evidence |

Not every API test is an integration test, and not every E2E runs through a UI. A script calling multiple services via APIs can be a system-level E2E. During inventory, record real scope instead of relying on folder names or tools.

## 3. Why Strategies Too Heavy on E2E or Manual Testing Struggle

### 3.1. Slow feedback

E2E often requires starting multiple services, seeding data, logging in, waiting for async operations, and cleaning up. As counts grow, run times and queue times stretch out. Manual testing also requires coordinating people, environments, and schedules. Late feedback makes bugs hard to link back to the change that introduced them.

### 3.2. Hard to diagnose

A failing journey could stem from UI, API gateway, service, database, queue, data, network, or third parties. If a test only reports that the final step failed, the team must investigate a broad surface. Checking the same rule closer to the logic yields specific error messages and easy reproduction.

### 3.3. Lower stability

E2E is sensitive to timing, shared resources, environment state, browsers, networks, and external dependencies. Manual testing also varies with the executor, data, timing, and interpretation. Without control, the same product can yield different outcomes.

### 3.4. Higher maintenance cost

Minor UI tweaks can break numerous selectors and E2E scripts. Manual procedure changes require updating docs, training, and coordination. When multiple high-level tests verify the same rule, the team maintains duplicate copies of the same expectation.

### 3.5. Disproportionate feedback vs. root cause

If tax calculation rules are verified only through UI journeys, rounding bugs may surface only at the end of checkout. A well-designed unit or API test can cover many boundary combinations faster, while E2E need only verify a few representative journeys.

### 3.6. Hard to scale coverage

As combinations of users, roles, data, browsers, devices, and states grow, multiplying combinations inside E2E or manual testing becomes prohibitively expensive. Many combinations can be verified effectively at API, component, or contract layers; E2E focuses on high-value representative flows.

## 4. Do Not Apply the Pyramid Model Mechanically

The testing pyramid typically suggests many unit tests, fewer integration tests, and a smaller E2E layer. It is a guiding principle about cost, speed, and scope, not a mandatory ratio for every system.

A service-oriented architecture may need many contract and integration tests. A configuration-heavy app with minimal logic may need system-level checks at key points. A hardware or physical-device product may need physical tests that unit tests cannot replace. Therefore, shape the portfolio around risks and architecture.

Principles to preserve:

- Test logic rules close to where the rules execute.
- Test contracts at boundaries between components.
- Use integration tests to verify key interactions with real dependencies or controlled environments.
- Use E2E for high-value journeys where proving components work together is required.
- Use manual testing for exploration, usability, novelty, and judgment-heavy evaluations.
- Avoid verifying the exact same detail at too many layers without clear risk justification.
- Keep select independent checks across layers when they supply complementary evidence.

Never set a target to "cut E2E down to a pretty percentage." Set a target that "each risk is tested at the layer with the best signal, with supplementary confirmation layers when needed."

## 5. Inventorying the Current Test Portfolio

Evaluation must start from actual data. You cannot conclude a strategy is E2E-heavy solely from file counts or suite names.

### 5.1. Gather details for each test group

For each suite or activity, record:

- ID, name, objective, and actual test type.
- Covered components, journeys, requirements, and risks.
- Dependencies on UI, API, database, queue, external services, and environments.
- Data, accounts, setup, and cleanup used.
- Execution frequency and triggers.
- Queue, setup, execution, and reporting times.
- Pass/fail, retry, flaky, blocked, skipped, and cancelled rates.
- Types of defects historically caught by the test.
- Creation, maintenance, and triage costs.
- Owner person or team.
- Evidence limitations and assumptions.

Whenever possible, collect data across multiple development cycles and releases to avoid drawing conclusions from an anomalous snapshot. Separate test groups with different environments and goals.

### 5.2. Classify by purpose rather than tool alone

A browser-automation test is not automatically E2E; it might verify a single UI component. An API-calling script might test one service or an end-to-end multi-service flow. Classify by actual scope and required dependencies.

Tag tests with one or more objectives:

- Business rules.
- Validation and boundary cases.
- Contracts/schemas.
- Inter-service interactions.
- Critical user journeys.
- Authorization and security.
- Performance and reliability.
- Compatibility or user experience.

This reveals rules tested only at one high layer, journeys with excessive duplicate tests, and risks lacking evidence.

### 5.3. Map test distribution

Summarize by count, runtime, and risk level. Example:

| Group | Test count | Share of count | Share of runtime | Primary risks |
|---|---:|---:|---:|---|
| Unit/component | 180 | 36% | 8% | Logic, validation, and invariants |
| API/contract | 90 | 18% | 14% | Contracts, authorization, and service behavior |
| Integration | 75 | 15% | 23% | Databases, queues, and service interactions |
| Automated E2E | 105 | 21% | 42% | Critical cross-system journeys |
| Manual testing | 50 scenarios | 10% | 13% human effort | Exploration, UX, and acceptance |

These figures illustrate inventory structure, not target ratios. Note that manual human effort and machine runtime use different units; do not sum them directly into one total percentage without explaining conversions.

## 6. Evaluating Reliance with Multiple Metrics

Do not rely on a single number to judge imbalance. Examine at least these metric groups.

### 6.1. Portfolio distribution

- Count and share of tests by level.
- Execution duration by level.
- Manual effort per week or release.
- Percentage of risks whose only evidence comes from E2E or manual testing.
- Percentage of rules testable at lower layers that are currently checked only at higher layers.

### 6.2. Feedback speed

- P50/P90/P95 feedback times per suite.
- Queue time and setup time.
- Time from change to first actionable signal.
- Wait time for testers and manual coordination overhead.
- Time to triage from test failure to identifying the root-cause layer.

### 6.3. Reliability

- Flaky failure rate and retry recovery rate.
- Percentage of failure alerts confirmed as real product bugs.
- Reproducibility rate under equivalent builds and data.
- Count of quarantined, skipped, or unowned tests.
- Escaped defects discovered in staging, production, or by users.

### 6.4. Defect detection effectiveness

- Types and severities of defects caught at each level.
- Detection timing relative to when defects were introduced.
- Cost to fix by detection stage.
- Bugs caught by E2E with no corresponding lower-level test.
- Bugs caught redundantly across layers without adding new information.

Defect counts caught per level are not standalone measures of effectiveness. A layer with few bugs might reflect stable code or insensitive tests. Combine with risk analysis, test reviews, and escaped-defect data.

## 7. Analyzing Individual E2E Tests for Shift-Down Opportunities

For each E2E test, inspect what it actually verifies and what genuinely requires full-system execution.

Questions:

1. Is the primary goal verifying a business rule, contract, integration, or full journey?
2. Which components must run live to produce meaningful evidence?
3. Can the core logic be checked in unit or component tests?
4. Can request/response, validation, and permissions be verified in API tests?
5. Do contract tests catch consumer/provider incompatibilities?
6. Are real dependencies needed for transactions, messages, or persistence?
7. Which parts of the E2E merely repeat assertions already verified elsewhere?
8. Does this test catch unique defect classes that lower layers cannot catch?
9. What are the test's setup, data, flakiness, and triage costs?
10. If part moves to a lower layer, what evidence would be lost?

### 7.1. Example: decomposing a payment E2E

An existing E2E scenario:

1. Open browser and log in.
2. Search for a product and add to cart.
3. Enter shipping address.
4. Select payment method.
5. Submit sandbox transaction.
6. Wait for callback and order status.
7. Open history page and verify order is paid.

Not every rule along this journey needs verification solely through this script. It can be decomposed:

| Rule/evidence | Suitable layer | Rationale |
|---|---|---|
| Total, tax, and fee calculation | Unit/component | Many boundary values, fast feedback, clear oracle |
| Address and order data validation | Unit/API | Checks many inputs without needing a browser |
| Order creation API and permissions | API test | Verifies status, payload, scope, and side effects |
| Consumer/provider schemas | Contract test | Catches incompatible changes early |
| Persisting orders and updating stock | Integration test | Must verify real transactions or data interactions |
| Payment retries not double-charging | Integration/concurrency test | Focuses on idempotency and provider boundary |
| One critical purchase journey | E2E | Confirms components coordinate from user perspective |
| Form comprehension and completion | Exploratory/usability manual test | Requires human observation and judgment |

After decomposition, keep representative E2Es for happy journeys, key failure paths, and primary roles. Data combinations, rules, and boundary cases move to appropriate API, component, or unit tests.

### 7.2. Never shift down solely to cut runtime

Move checks down only when the new layer provides trustworthy evidence. If bugs arise only from gateway config, distributed transactions, or real callbacks, unit tests with mocks cannot fully replace integration/E2E. Document the exact boundary verified at each layer and retain integration checks where needed.

## 8. Evaluating Manual Testing Activities

Manual testing must be evaluated by objective, repetition, and judgment requirements.

### 8.1. Classifying manual activities

Split into:

- **Exploratory:** testers learn the product, form hypotheses, and hunt unexpected behaviors.
- **Usability evaluation:** observing users or testers interact to spot comprehension and UX problems.
- **Acceptance testing:** confirming business rules and outcomes with authorized stakeholders.
- **Repetitive checklist execution:** running known steps and expected results across multiple releases.
- **Real-device compatibility testing:** verifying behavior tied to physical hardware, sensors, or real configurations.
- **Judgment-heavy special checks:** content, visuals, complex workflows, or hard-to-quantify behaviors.

Exploration, usability, and business validation generally require humans. Repetitive steps with deterministic inputs and outputs may suit automation or lower-layer testing.

### 8.2. Identifying improvable manual activities

For each manual script, ask:

- Does it repeat on every commit, day, or release?
- Are steps stable and results deterministic?
- Can the same rule be verified via API or component tests?
- Can tools assist with data setup, result verification, or evidence capture?
- Does the activity require human observation, judgment, or user interaction?
- Are automation and maintenance costs lower than lifecycle benefits?
- If not automated, can the checklist be trimmed or sampled by risk?

Never automate a manual procedure merely because it exists. First confirm the procedure is needed, criteria are right, and inputs are sound. Automating a flawed process only repeats mistakes faster.

## 9. Matching Test Layers to Risk Categories

A practical approach is building a table of risks alongside current evidence and proposed layers.

| Risk type | Prioritized evidence | When E2E/manual is still needed |
|---|---|---|
| Calculation rules | Unit/component with boundary values and properties | When confirming values display and propagate accurately in journeys |
| Input validation | Unit and negative API tests | When behavior depends on multi-step interactions or form UX |
| Authorization | API/contract or component with role/tenant matrix | Select E2Es to confirm UI does not expose unauthorized actions across integrated flows |
| Schema and API compatibility | Contract tests and schema validation | E2E/integration for journeys with critical multi-consumer interactions |
| Transactions and persistence | Integration tests with appropriate databases | E2E to confirm end-to-end journey and user-facing outcomes |
| Messaging and async processing | Component/integration with brokers, duplicates, and retries | E2E for one critical cross-service flow |
| Performance | Benchmarks, load, and stress tests at suitable levels | Manual/observational checks when assessing perceived experience |
| Usability | User research, exploratory, and heuristic reviews | Cannot be fully replaced by automated assertions |
| Device compatibility | Automated tests across device matrix plus real devices | Manual checks for hardware-specific or visual behaviors |

Each risk may need multiple evidence types. For example, authorization needs API tests across roles and tenants, while one representative E2E confirms the UI does not accidentally render forbidden actions.

## 10. Determining Reasonable E2E Coverage and Count

No single E2E percentage fits every product. Counts depend on the number of critical journeys, their independence, integration count, and risks to confirm.

An E2E suite can focus on:

- The highest-priority business journeys.
- Integrations that isolated service tests cannot adequately prove.
- A few representative happy flows.
- High-consequence failures requiring cross-system confirmation.
- Roles or configurations creating genuinely distinct paths.
- Post-deploy smoke tests confirming environment health.

Avoid creating E2Es for every data combination when variations only test rules in a single service. Move data matrices to API or component tests when appropriate. Avoid duplicate E2Es repeating the same journey with different usernames while verifying no additional risk.

### 10.1. Characteristics of a lean, high-value E2E suite

A valuable E2E suite typically has:

- Clear objectives tied to journeys or risks.
- Independent per-run data with verifiable cleanup.
- No order dependencies or leftover state from prior tests.
- Condition-based waits instead of fixed sleeps.
- Stable, meaningful selectors.
- Correlation IDs, logs, and screenshots/videos where helpful.
- Limited external dependencies or controlled sandboxes.
- Clear classification of product, environment, data, and framework failures.
- Tracked duration, flaky rate, and owners.
- Periodic reviews to prune obsolete tests or update when journeys change.

E2E can run in tiers: small smoke suites per pull request or post-deploy, expanded journey suites post-integration, and comprehensive suites on schedule. Grouping should follow when evidence is needed and available resources.

## 11. Planning the Shift from Heavy E2E/Manual to a Balanced Portfolio

Never mass-delete E2E tests or stop manual testing before substitute evidence exists. Transition risk by risk and group by group.

### Step 1: Establish a baseline

Collect runtimes, flaky rates, retries, manual effort, caught defects, and risk coverage. Document measurement definitions so post-change comparisons stay valid.

### Step 2: Pick high-cost or high-risk groups

Target slow, chronically flaky, heavily duplicated E2E suites or ones testing simple logic. For manual work, pick frequently repeated checklists with deterministic outcomes.

### Step 3: Analyze each test's goal

Determine whether the test checks a rule, contract, integration, journey, or experience. Separate assertions verifiable independently from parts needing the live system.

### Step 4: Build evidence at the appropriate layer

Add unit/component/API/contract/integration tests with clear oracles and data. If needed, add seams or testability support in the product to verify behavior without driving the UI.

### Step 5: Run in parallel during transition

Keep old tests while confirming new tests catch critical cases. Compare results across identical builds and data. Never remove old tests just because new ones passed once.

### Step 6: Trim under control

Once equivalent or stronger evidence exists for a target objective, prune redundant E2E combinations or manual steps. Keep unique E2Es and document why removed cases were retired.

### Step 7: Re-measure and update strategy

Compare feedback times, flaky rates, defect detection, maintenance cost, and risk coverage. Update plans, ownership, and quality gates.

## 12. Example: Transitioning a Large E2E Suite to a Balanced Portfolio

Suppose a team has 120 UI E2E scenarios for an ordering system. The suite takes 95 minutes, with P95 at 150 minutes due to queues and retries. Around 18% of runs exhibit at least one failure classified as flaky. Many tests differ only in quantity, coupon code, or address data.

Inventory reveals:

- 35 scenarios check pricing and coupon rules.
- 25 scenarios check order API validation.
- 20 scenarios check permissions and tenant isolation.
- 15 scenarios check payment, inventory, and messaging interactions.
- 15 scenarios check critical UI journeys.
- 10 scenarios check failure states or cross-system recovery.

This is a hypothetical breakdown illustrating analysis. The team does not push every test down to unit. They execute:

1. Move pricing, coupon, and boundary matrices to unit/component tests.
2. Move validation and role/tenant matrices to API tests.
3. Add consumer/provider contract tests for order and payment services.
4. Keep integration tests for transactions, messaging, retries, and stock updates.
5. Keep E2E for select critical purchase, payment, and cancellation journeys.
6. Keep exploratory sessions for usability, content, and new behaviors.
7. Replace repetitive manual checklists with API or UI automation where outcomes are deterministic.

Post-transition, suppose pull request checks have 180 unit/component, 55 API/contract, and 35 integration tests, while UI E2E drops to 25 representative journeys. E2E time drops while total test count rises because lower layers test more input combinations. Evaluate total feedback time, stability, maintenance cost, and risk coverage—not raw test count.

The team runs old and new suites in parallel for several cycles, confirming key historical bugs still get caught. They then retire redundant E2Es, preserve manual exploratory testing, and document risks still needing human verification.

## 13. Measuring Post-Transition Effectiveness

Measure before and after using identical definitions, job groups, and representative windows.

| Perspective | Suggested metrics | What to check |
|---|---|---|
| Speed | P50/P95 feedback time, queue/setup/execution time | Do developers get earlier signals? |
| Stability | Flaky rate, retry recovery, quarantined tests | Are results more consistent? |
| Diagnosis | Time to triage, failure reproducibility rate | Are root-cause layers identified faster? |
| Defect detection | Defects by severity and detection layer, escaped defects | Did critical risk detection drop? |
| Coverage | Risk-to-test mapping, critical requirements with evidence | Are risks tested thoroughly at the right layers? |
| Cost | Maintenance effort, manual hours, runner/env cost | Did total lifecycle cost decrease? |
| Team experience | Skipped test rate, wait times, process user feedback | Does the team trust and act on results? |

Do not declare victory just because E2E runs faster. If authorization or transaction bugs begin leaking through, the portfolio lost critical evidence. Conversely, rising unit test counts without proper oracles—or tests coupled to implementation details—do not guarantee quality either.

## 14. Managing Risk During Transition

Transitioning changes where and how evidence is gathered, so manage interim risks:

- Keep critical E2Es until replacement layers are verified.
- Distinguish mandatory merge/release-blocking tests from informational ones.
- Never remove manual testing needed for usability, acceptance, or exploration.
- Document what shifted, what lacks evidence, and who accepts the risk.
- Test new suites against the same builds, data, and conditions as old suites where possible.
- Maintain a fallback if new layers miss known bugs.
- Monitor production defects and incidents for regressions after transitioning.
- Never replace E2E entirely with mocks when the goal requires real dependencies.

If legacy tests are too flaky to serve as a benchmark, use alternative benchmarks like historical defects, controlled manual tests, logs, or targeted fault injection. Record comparison limits explicitly.

## 15. Structuring Manual Testing for High Value

After trimming repetitive manual steps, protect time for work humans do best.

An exploratory session should have:

- A charter or goal naming the area and risks to explore.
- Clear timebox and scope.
- Context: build, environment, data, and role.
- Notes on actions, observations, questions, and findings.
- Evidence such as screenshots, videos, logs, or reproduction data when appropriate.
- Summary of what was checked, what wasn't, and follow-up suggestions.

Structured manual testing preserves exploratory value without turning into an unwieldy checklist. Recurring findings should be evaluated for regression automation at the appropriate layer once oracles and reproduction conditions are clear.

## 16. Criteria for Choosing Between Automation and Manual Testing

Not every operation should be automated. Use a decision table:

| Factor | Favors automation | Favors manual/human |
|---|---|---|
| Frequency | Repeats frequently | Rare or needed only at special milestones |
| Outcome | Clear, deterministic oracle | Requires evaluating perceived quality or context |
| Inputs | Programmatically creatable and controllable | Requires live human interaction or specialized hardware |
| Stability | Behavior and UI sufficiently stable | Exploring new designs or behaviors |
| Lifecycle cost | Repeated effort savings exceed build/maintenance cost | High automation cost with low reuse |
| Risk | Needs fast, consistent feedback | Needs expert judgment or business acceptance |

One activity can combine both. For example, run automated baseline accessibility checks in CI, followed by manual screen-reader and usability checks on critical journeys.

## 17. Managing the Quality of the Remaining E2E Suite

Once trimmed, remaining E2E tests must be rigorously maintained because they represent high-value journeys.

- Each test links to a clear risk ID or journey objective.
- Per-run isolated data and verifiable cleanup.
- No order dependencies or reliance on state from preceding tests.
- Wait on real conditions instead of fixed sleeps.
- Use stable, meaningful selectors.
- Capture correlation IDs, logs, and screenshots/videos where helpful.
- Limit external dependencies or use controlled sandboxes.
- Classify product, environment, data, and framework failures cleanly.
- Track runtime, flaky rates, and owners.
- Review periodically to prune stale tests or update as journeys evolve.

E2E can run in tiers: tiny smoke on PRs or post-deploy, broader journeys post-integration, and full suites on schedule. Partitioning follows when evidence is needed and resource limits.

## 18. Common Mistakes When Evaluating and Transitioning

- **Counting E2Es and jumping to conclusions:** ignoring risk, runtime, detection value, and evidence uniqueness.
- **Enforcing rigid pyramid ratios:** forcing counts without considering architecture or product requirements.
- **Deleting E2Es before substitutes exist:** weakening detection of integration or journey bugs.
- **Moving everything to unit tests:** unit tests cannot prove transactions, contracts, or real system behavior.
- **Mocking real dependencies everywhere:** misses integration and configuration bugs.
- **Automating the whole manual checklist:** preserves unnecessary steps and raises maintenance costs.
- **Cutting exploratory testing:** loses detection of unexpected behaviors and UX issues.
- **Measuring execution time alone:** ignores queue, setup, triage, and human effort.
- **Not classifying flakiness:** retries mask failures and corrupt reliability metrics.
- **Judging tests by count:** many weak tests cannot match a focused suite with solid oracles and risk scope.
- **Not tying tests to risks:** hides which layer provides evidence for which decisions.
- **Not keeping transition history:** makes it impossible to explain why checks moved or retired.

## 19. Testing Strategy Evaluation Checklist

Teams can use this checklist during strategy review:

- [ ] Inventoried unit, component, API, contract, integration, E2E, and manual activities by actual scope.
- [ ] Each suite has an objective, owner, and link to requirements or risks.
- [ ] Measured counts, runtimes, manual effort, queue times, and flaky rates.
- [ ] Identified rules verified only via E2E or manual testing.
- [ ] Spotted redundant E2E tests or ones verifying logic testable at lower layers.
- [ ] Retained E2Es needed to verify cross-system interactions and journeys.
- [ ] Identified manual activities needing exploration, usability, or business judgment.
- [ ] Defined proper oracles and data for tests shifted to new layers.
- [ ] Ran new tests alongside old ones before retiring legacy tests.
- [ ] Built risk and exception management plans for the transition window.
- [ ] Remaining E2E tests have isolated data, cleanup, logs, and diagnostics.
- [ ] Tracked before/after metrics for speed, stability, defect detection, cost, and risk coverage.
- [ ] Did not treat automation percentages or pyramid ratios as substitutes for evidence quality.
- [ ] Scheduled portfolio reviews whenever architecture, requirements, or risks change.

Evaluating a strategy over-reliant on E2E or manual testing helps teams locate slow feedback, high costs, and misplaced evidence. When each risk is tested at its suited layer, E2E is reserved for journeys genuinely requiring cross-system confirmation, and manual testing focuses on exploration and judgment, strategies deliver faster feedback while protecting critical evidence for quality decisions.
