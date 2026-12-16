# Managing Test Debt with Impact Tracking and Remediation Plans

Test debt consists of shortcomings or technical trade-offs in a test suite that make software verification progressively more expensive, less trustworthy, or harder to modify. Examples include flaky tests constantly retried, slow tests, noisy shared fixtures, duplicate tests, long-skipped tests, weak assertions, and critical flows lacking suitable tests.

Test debt is not merely a list of tests needing refactoring. It is accumulating risk that erodes regression detection and inflates development, CI/CD, failure investigation, and release costs. To manage it effectively, teams must document debt with evidence, assess its impact, prioritize by risk, build owned remediation plans, and verify outcomes after fixes.

## 1. What Is Test Debt?

Test debt emerges when a test suite or its supporting test infrastructure no longer serves verification goals well. Teams may take shortcuts to ship features, add retries to keep pipelines green, copy fixtures instead of fixing old structures, or postpone deleting obsolete tests. Each choice can look reasonable short term, yet untracked accumulation drives costs up.

Test debt commonly manifests as:
- Unstable tests that pass and fail inconsistently on identical inputs.
- Overly slow tests or runtimes creeping upward release over release.
- Weak assertions checking superficial status while missing business errors.
- Duplicate tests obscuring which test serves as the authoritative check.
- Fixtures and test data tied to execution order or shared environments.
- Tests left skipped, disabled, or quarantined without a restoration plan.
- Tests coupled to internal implementation details that shatter during refactoring.
- Tests left stale after APIs, schemas, or behaviors change.
- Critical paths lacking coverage or missing requirement traceability.
- Hard-to-maintain, unsupported pipelines, plugins, runners, or test scripts.
- Incomplete evidence making failures slow to analyze.

Test debt differs from product defects. A defect is faulty product behavior; test debt is a flaw in how verification is designed, automated, or operated. The two interact: weak tests let defects slip through, while recurring defects often expose gaps in the test suite.

## 2. Why Manage Test Debt?

Test debt harms both product quality and delivery speed.

**Lowered confidence:** When tests flake or assertions are weak, green runs cease to be strong evidence that a change is safe.

**Rising CI costs:** Slow tests, duplicate suites, and heavy retries inflate worker-minutes, queue times, and feedback waits.

**Slower investigations:** Failures missing logs, seeds, test data, or correlation IDs force engineers into manual reproduction.

**Higher release risk:** Skipped tests or missing dependency coverage allow regressions through quality gates.

**Reduced velocity:** Tests coupled to internal implementation details force unrelated edits after minor refactors.

**Knowledge loss:** Tests lacking owners, docs, or clear fixtures leave new teammates struggling to understand intent and preconditions.

A large suite is not automatically a high-quality one. Test counts, line coverage, or runtime alone do not capture fault-detection power. Debt management must weigh quality signals, operational cost, and maintainability together.

## 3. Classifying Test Debt

Classification guides the right remediation. A flaky test needs timing or isolation work; an obsolete test may need deletion; a coverage gap requires designing new tests.

| Debt type | Manifestation | Typical remediation |
|---|---|---|
| Flakiness debt | Inconsistent outcomes, retries, or prolonged quarantines | Reproduce, isolate dependencies, fix synchronization and data isolation |
| Runtime debt | Slow tests, growing suite time, costly setup | Profile, remove duplicate work, adjust layers, parallelize safely |
| Assertion debt | Weak assertions checking only status or broad snapshots | Clarify behavior; add boundary and negative assertions |
| Coverage debt | Critical flows untested or missing contract checks | Analyze impact and add risk-based tests |
| Duplication debt | Multiple tests checking the same behavior with separate fixtures | Consolidate; use controlled shared abstractions |
| Obsolete-test debt | Tests checking retired behavior or outdated contracts | Update or delete after confirming no active consumers |
| Fixture/data debt | Shared fixtures, unreset data, order-dependent tests | Isolated namespaces, factories, snapshots, and clean teardowns |
| Environment debt | Reliance on fragile machines, secrets, tools, or services | Pin versions, standardize environments, add health checks |
| Architecture debt | Coupling to internals; test structure resists scaling | Separate layers, contract boundaries, and test helpers |
| Evidence debt | Missing reports, logs, seeds, traces, or run metadata | Standardize artifacts and manifests |
| Tooling debt | Outdated plugins, scripts, runners, or frameworks | Upgrade under control; retire legacy paths; standardize pipelines |
| Ownership debt | Unclear responsibility for test upkeep or failure triage | Assign owners, SLAs, and periodic reviews |

An item can span categories. A UI test flaking due to shared fixtures is both flakiness debt and fixture/data debt. Select one primary type for reporting while tagging secondary labels so linked causes stay visible.

## 4. Sources for Detecting Test Debt

Do not wait for broken pipelines to notice debt. Surface it proactively from multiple sources:
- Test reports and first-attempt failure histories.
- Retry counts, quarantine lists, and skipped/disabled tests.
- CI duration, queue waits, worker utilization, and timeouts.
- Escaped defects, incidents, and post-release bugs.
- Coverage trends, mutation testing, and test-to-requirement mappings.
- Pull requests dominated by test-repair edits.
- Failures in data cleanup, database resets, and fixture setup.
- Deprecation or end-of-life warnings for test frameworks and plugins.
- Developer feedback on tests that are unreadable or hard to run locally.
- Per-component maintenance costs and flaky failure logs.
- Audits of artifacts, evidence, and reproducibility.

### 4.1. Using Historical Data Instead of Gut Feel

A slow test is not automatically debt if it guards a critical end-to-end flow with stable runtime. A fast test with weak assertions can pose greater risk. Examine trends and purpose.

When comparing runtimes:
- P50 reflects typical execution duration.
- P90/P95 highlights tail latency and variance.
- Maximum reveals extreme outliers, though heavily skewed by single infrastructure hiccups.
- First-attempt failure rate shows reliability before retries.
- Retry rate shows how much extra work the pipeline performs.
- Test age or time since last review signals potentially neglected debt.

Never apply one universal threshold across all repositories. Calibrate baselines per suite, runner type, and organizational CI goals.

## 5. Building a Test Debt Inventory

Every debt item needs enough detail for others to understand the issue, gauge impact, and plan action.

Fields to store:
- Stable Debt ID.
- Related test IDs, suites, modules, or pipelines.
- Primary debt category and secondary tags.
- Description of observed symptoms.
- Evidence: run IDs, reports, logs, metrics, or defects.
- Frequency and triggering conditions.
- Impact on quality, time, and cost.
- Risk if deferred.
- Accountable owner and team.
- Estimated effort and remediation dependencies.
- Planned action, acceptance criteria, and deadline.
- Status, creation date, and last review date.

### 5.1. Example Inventory

| Debt ID | Item | Type | Primary impact | Owner | Remediation direction |
|---|---|---|---|---|---|
| TD-014 | Intermittent checkout UI timeouts | Flakiness/fixture | Retries slow PRs and erode trust | Checkout QA | Isolate browser sessions; replace sleeps with wait conditions |
| TD-021 | Order integration suite takes 18 min | Runtime | Slows feedback time | Order team | Profile setup; eliminate duplicate fixtures |
| TD-032 | Payment test asserts only HTTP 200 | Assertion | Risks missing wrong transaction state | Payment team | Assert persisted state and idempotency |
| TD-045 | Migration test does not run on current DB version | Environment | Schema deployment risk | Data platform | Standardize container images and migration fixtures |
| TD-051 | Legacy tests for removed endpoint | Obsolete | Generates maintenance noise | API owner | Confirm no consumers, then remove |

These entries are illustrative examples. Real inventories must link to observed evidence and specific accountable owners.

## 6. Assessing Impact and Risk Level

Prioritize test debt by consequences if left unresolved, not solely by difficulty or affected test count.

Evaluation dimensions:
1. **Impact severity:** if tests miss a bug, how severe are the business or operational consequences?
2. **Likelihood/frequency:** how often does the issue occur?
3. **Blast radius:** how many modules, consumers, releases, or teams are affected?
4. **Detection gap:** do other tests or controls catch the same risk?
5. **Change frequency:** how often does the component change?
6. **Evidence confidence:** how solid are the data and root cause?
7. **Cost of delay:** how fast do CI, investigation, and fix costs grow if deferred?

For example, a payment test with weak assertions may rarely fail in CI, yet its impact severity and detection gap are huge. It may outweigh a slow UI test touching a minor flow.

### 6.1. Impact and Likelihood Matrix

| Impact | Low likelihood | Medium likelihood | High likelihood |
|---|---|---|---|
| High | High priority if no compensating control exists | Very high priority | Address urgently |
| Medium | Schedule into plan | Medium priority | High priority |
| Low | Monitor or batch | Add to backlog | Handle based on cost and CI impact |

This matrix guides judgment rather than acting as a strict probability formula. Mandatory security, data, or release-policy rules still apply independently.

### 6.2. Scoring to Sort the Backlog

Teams can score impact, likelihood, blast radius, and detection gap on a 1–5 scale. Illustrative priority score:

```text
priority_score =
    impact * likelihood * blast_radius * detection_gap
```

This ranks items relatively within one team rather than predicting defect probability. Keep effort separate so the team weighs value against cost.

Cost of delay or change frequency can be added if data supports it. Avoid piling on so many weights that scores become opaque. Define scales and level examples clearly so teams score consistently.

### 6.3. Separating Risk from Effort

A high-effort item may still demand early work if it poses severe release risk. A low-effort item can be knocked out immediately if it cuts substantial retries or CI time.

Use two axes:
- **Risk/impact:** consequences if the debt persists.
- **Remediation effort:** time, skills, and dependencies needed to fix.

Then group into quick wins, mandatory items, and dedicated projects. Never let a low-effort score push back a high-impact testing gap.

## 7. Estimating the Cost of Test Debt

Costs extend beyond test-rewriting hours. They can include:
- Worker-minutes burned by slow tests and retries.
- Developer time waiting on pipelines.
- Triage and classification time for false failures.
- Fixing tests broken by unrelated changes.
- Maintaining fragile fixtures, environments, and plugins.
- Escaped defects and hotfixes missed by weak tests.
- Onboarding friction due to opaque or unowned tests.

Simple estimate for CI retry cost:

```text
extra_worker_minutes =
    failed_attempts * average_attempt_duration
```

Team wait time can be estimated separately:

```text
team_wait_hours =
    affected_runs * average_wait_minutes * affected_people
    / 60
```

These formulas are approximations. In parallel pipelines, worker-minutes differ from wall-clock time, and multi-person waiting does not always translate linearly into additive labor cost. State units and assumptions clearly when reporting.

### 7.1. Estimation Example

Suppose a suite runs 200 times monthly, and each retry adds an average of 3 worker-minutes. Extra worker consumption is 600 worker-minutes per month. Across multiple tests with similar issues, total waste becomes substantial.

Quantification helps compare trends, not justify deleting tests blindly. Always weigh defect-detection value and the cost of building replacement controls.

## 8. Prioritizing Test Debt Remediation

A practical tiering scheme:
- **P0 — mandatory risk:** tests fail to protect critical-impact flows, mandatory policies are violated, or pipelines report false greens.
- **P1 — high impact:** frequent flakiness, coverage gaps on vital flows, or slow tests bottlenecking merges/releases.
- **P2 — medium impact:** duplication, awkward fixtures, or rising runtime not yet causing severe disruption.
- **P3 — improvement:** readability, naming, docs, or small helpers with negligible current impact.

P0/P1 items need explicit decisions and owners in release planning. P2/P3 items fit into maintenance sprints or opportunistic cleanup when touching the component.

Never assign P0 just to draw attention. Severity must reflect impact and policy rather than the reporter's frustration.

## 9. Choosing the Right Remediation Strategy

Not every debt item requires refactoring. Options include:

| Action | When suitable | What to verify |
|---|---|---|
| Fix | Clear bug in test, bad fixture, or missing synchronization | Failure reproduces beforehand and disappears post-fix |
| Refactor | Hard-to-read structure, high coupling, or duplicated helpers | Behavior and coverage remain intact |
| Split | One giant test checks too many behaviors | Each split test has clear focus and failure diagnosis |
| Merge | Duplicate tests share setup and assertions | No independent scenario is lost |
| Replace | Old tech or test approach no longer fits | New test covers needed contracts and risks |
| Delete | Behavior removed, test lacks value, or duplication is proven | No remaining consumer/requirement needs verification |
| Isolate | Shared state, resources, or data cause interference | Each test owns an isolated namespace and lifecycle |
| Temporary quarantine | Confirmed flaky test needing time to fix | Owner, expiry, observation lane, and mitigation |
| Document | Special risk/behavior not yet automated | Doc has owner, review date, and evidence |

### 9.1. When Should a Test Be Deleted?

Deleting tests cuts maintenance cost but lowers detection potential. Before deleting, confirm:
- Tested behavior was removed or moved to a new contract.
- The test is not a mandatory control.
- No unique scenario is covered solely by this test.
- An adequate replacement exists if the behavior still matters.
- Failure/defect history shows no unique bugs guarded solely by this test.
- Component owner signs off.

Never delete a test just because it fails often. If a flaky test guards an important flow, fix it or replace it with verified coverage.

### 9.2. When Should a Test Be Refactored?

Refactoring fits when:
- Tests repeat verbose, confusing setup.
- Helpers obscure key behavior.
- Assertions depend on nondeterministic order or fragile snapshots.
- Tests traverse too many layers, muddying failure triage.
- Fixtures carry side effects or unclear lifecycles.
- Tests break on internal implementation changes despite unchanged contracts.

After refactoring, compare test selection, assertions, and coverage before vs. after. A refactor that sharply drops test counts must document which tests consolidated and how scenarios stay verified.

## 10. Planning Remediation with Owners and Completion Criteria

Every debt item must translate into actionable work:
- Current state and evidence.
- Chosen remediation action.
- Accountable owner.
- Effort and dependencies.
- Target deadline or sprint.
- Acceptance criteria.
- Verification method and artifacts to save.
- Conditions for closing or transitioning status.

Acceptance criteria must be measurable. Examples:
- Test passes a defined repeated-run protocol with zero first-attempt failures under selected conditions.
- Test no longer uses shared accounts; each worker runs in an isolated namespace.
- P95 suite duration drops from baseline without dropping key tests.
- Assertions verify persisted transaction state, not just HTTP status.
- Quarantine is lifted and standard gates pass consistently.
- Legacy test is removed after mappings confirm no active requirements or consumers.

Avoid vague criteria like "more stable tests" or "refactoring complete."

### 10.1. Example Remediation Plan

| Debt ID | Action | Owner | Effort | Target | Completion criteria |
|---|---|---|---|---|---|
| TD-014 | Isolate browser sessions and fixtures | Checkout QA | 3 days | Sprint 12 | Repeated runs at target concurrency show zero failures |
| TD-021 | Profile and split shared setup | Order team | 5 days | Sprint 13 | P95 duration drops; test selection unchanged |
| TD-032 | Add transaction state assertions | Payment team | 2 days | Sprint 12 | Test catches invalid states in negative scenarios |
| TD-045 | Standardize DB container version | Data platform | 4 days | Sprint 14 | Migration suite passes on supported versions |
| TD-051 | Verify consumers and delete legacy test | API owner | 1 day | Sprint 12 | Requirement mapping updated; zero coverage loss |

Owners, efforts, and targets above are illustrative. Real plans must be agreed with the team and tracked in standard work items.

## 11. Integrating Test Debt into Backlogs and Sprint Planning

Manage test debt as engineering work with clear value, never a "nice to have" list that never gets touched.

Organization practices:
1. Use a consistent issue type or label for test debt.
2. Link debt items to defects, CI runs, test IDs, and modules.
3. Review and rank by risk/impact.
4. Allocate recurring maintenance capacity.
5. Bundle remediation into sprints alongside feature work touching the same component.
6. Spin up dedicated projects for large cross-team debt.
7. Track debt age, overdue items, and inflow rate.
8. Verify acceptance criteria before closing.

Reserve maintenance capacity per team policy. Base the exact share on debt volume, inflow rate, and delivery goals rather than forcing a fixed percentage across every org.

### 11.1. Attaching Debt to Ongoing Changes

When a team modifies a component, it is often the ideal moment to clean up that component's fixtures or test coupling. This lowers context switching and stops cloning outdated patterns.

Still, avoid bloating a PR into an unrelated mega-refactor that raises review risk. Split out an independent debt item linked to the current PR to preserve momentum and clean ownership.

## 12. Managing Flaky Test Debt

Flaky tests are a prime debt source because they undermine trust in quality gates. Management must rely on first-attempt outcomes and per-attempt evidence.

Record:
- Test ID and failure signature.
- Run, failure, and pass counts.
- Retry counts and quarantine age.
- Seeds, execution order, workers, runners, and dependencies.
- Reproduction conditions.
- Confirmed or hypothesized root cause.
- Owner, fix ticket, expiry, and mitigation.

Never treat a fail-then-pass test as a clean pass. Retries may keep pipelines moving, yet first-attempt failure data must never be erased.

### 12.1. Addressing Flakiness by Root Cause

| Root cause | Remediation approach |
|---|---|
| Fixed sleeps | Wait on conditions or events with explicit deadlines |
| Shared test data | Isolated namespaces and deterministic resets |
| Race conditions | Proper synchronization; remove shared mutable state |
| Slow dependencies | Tiered timeouts, health checks, and appropriate stubs |
| Order dependencies | Independent fixtures and thorough teardowns |
| Clocks/timezones | Fixed clocks or controlled timezones |
| Browser instability | State-based waits, session management, pinned driver versions |
| Resource leaks | Close executors, connections, browsers, and listeners |
| Retries masking bugs | Preserve first attempts and cap retries |

### 12.2. Lifting Quarantine

Never exit quarantine after a single green run. Choose iteration counts and conditions suited to prior failure frequency, criticality, and CI usage. Once lifted, restore normal quality gates and watch early failure rates closely.

Quarantines must enforce expiry dates, owners, fix tickets, and compensating checks/lanes. If an exception expires unresolved, review it and apply default gate policies.

## 13. Cutting Runtime Without Sacrificing Fault Detection

Slow tests constitute debt, yet blind speedups erode coverage. Profile first to locate where time goes:
- Build/compilation.
- Test discovery.
- Fixture setup.
- Database resets and seeding.
- External dependencies.
- Test body.
- Teardown and cleanup.
- Artifact collection.

Remediation avenues:
- Eliminate redundant setup while keeping isolation.
- Use minimal fixtures and datasets covering needed conditions.
- Shift suitable checks from end-to-end down to component/contract layers.
- Parallelize independent tests with isolated resources.
- Cache valid build artifacts/outputs when correctness holds.
- Split fast suites from broad suites matched to feedback loops.
- Remove unnecessary polling or sleeps.
- Cut extraneous requests and irrelevant data.
- Fix slow teardowns stalling entire workers.

### 13.1. Do Not Optimize Blindly via Shared Fixtures

Sharing fixtures trims setup time yet introduces coupling and races. When sharing resources, define ownership, reset policies, and concurrency safety. Measure both runtime and failure rate before and after to confirm speedups did not degrade reliability.

### 13.2. Tracking Duration Percentiles

Track P50/P90/P95 by suite and test class to catch:
- High tail-latency tests.
- Sporadically slow setups.
- Contended dependencies.
- Imbalanced workers.
- Prolonged teardowns.

Compare on equivalent runners and record sample counts. One faster run never proves lasting improvement.

## 14. Improving Assertion Quality and Fault Detection

Tests can pass consistently yet accrue debt if assertions miss important behavior.

Examples of weak assertions:
- Checking only HTTP 200.
- Checking only non-null objects.
- Checking only page titles.
- Diffing huge snapshots without clear semantics.
- Checking only event publication while ignoring consumer effects.

Stronger assertions verify:
- Persisted state and transaction outcomes.
- Business invariants and boundaries.
- Expected side effects and absence of forbidden side effects.
- Idempotency and duplicate handling.
- Positive and negative permission paths.
- Contract schemas and semantic compatibility.
- Error codes and failure behavior.

Mutation testing uncovers weak assertions by altering code intentionally to see whether tests fail. Mutation score is not a standalone metric; inspect surviving mutants to judge whether they represent realistic business faults.

## 15. Managing Obsolete and Duplicate Tests

Obsolete tests preserve dead contracts, hit removed endpoints, or check retired behavior. Duplicate tests bloat runtimes and amplify failure noise.

Before deleting or merging:
- Check current requirements and consumers.
- Inspect test selection and coverage mappings.
- Review defect history caught by the test.
- Confirm whether unique scenarios would disappear.
- Designate the surviving test as the primary check.
- Update tags, docs, and ownership.
- Run related regressions post-deletion.

Never delete two tests purely for sharing similar names. They may check distinct contracts or distinct data states.

## 16. Managing Fixture, Test Data, and Environment Debt

Fixture debt builds up when tests share mutable data, rely on leftover state, or require manual setup.

Principles:
- Every test uses deterministic input data.
- Data is namespaced per run/worker under parallel runs.
- Setup repeats deterministically per defined rules.
- Teardown deletes only data owned by that test.
- Snapshots and seed scripts are versioned.
- Tests avoid order dependencies outside explicitly declared cases.
- Environment and tool versions are pinned.
- Secrets come from secret managers, never hardcoded in fixtures.
- Dependency health is checked prior to execution.

For large snapshots, store versioned references rather than copying files uncontrollably. Enforce retention and cleanup on old snapshots to prevent new operational debt.

## 17. Tracking Progress with Metrics

A test debt dashboard should combine quality, cost, and remediation velocity.

| Metric | Measurement | Meaning |
|---|---|---|
| First-attempt failure rate | First-attempt failures / total first attempts | Reliability prior to retries |
| Flaky rate | Tests with unstable outcomes / tracked tests | Scope of unstable tests |
| Retry amplification | Total attempts / first attempts | Cost overhead from retries |
| P95 suite duration | 95th percentile of suite runtime | CI tail latency |
| Quarantine age | Time elapsed since quarantine began | Lingering deferred debt |
| Skipped/disabled count | Number of unexecuted tests | Coverage bypassed from gates |
| Assertion effectiveness | Mutation score or defects caught per test | Fault-detection capability |
| Debt backlog age | Age of open debt items | Stagnation in remediation |
| Remediation throughput | Debt items closed in period | Rate of debt paydown |
| Escaped defect linkage | Post-release defects traced to test gaps | Effectiveness of test selection |

Keep metric definitions consistent. For instance, flaky rate may count test IDs with at least one divergent result pair within a window, whereas first-attempt failure rate divides executions. Those two metrics measure different things.

### 17.1. Tracking Trends Rather Than Single Snapshots

Review weekly or per release:
- Newly created debt.
- Closed debt.
- Overdue debt.
- Longest-quarantined tests.
- Runtime and retry costs.
- Related escaped defects.
- Shifts in coverage and mutation findings.

If open debt items increase, inspect reporting fidelity too. Better discovery can surface more visible debt even when the system itself did not worsen.

## 18. Governance and Ownership

Debt management needs shared rules while anchoring ownership close to real components and tests.

Suggested roles:
- **Test owner:** understands test intent, fixtures, and assertions.
- **Component owner:** owns product behavior and dependencies.
- **QA/test lead:** evaluates coverage, risk, and test strategy.
- **CI/platform owner:** handles runtime, runners, plugins, and pipelines.
- **Engineering lead:** prioritizes capacity and cross-team dependencies.
- **Release owner:** reviews residual risk when debt affects gates or releases.

Every debt item needs one accountable owner to update its status. Multiple contributors can help, yet ownership must never default to a vague group.

### 18.1. Periodic Reviews

A backlog review should answer:
1. Which items drive the most CI or triage cost?
2. Did any debt allow a defect to escape?
3. Which quarantined or skipped tests are nearing expiry?
4. Which debt can ride along with upcoming component work?
5. Which items are blocked by dependencies or missing owners?
6. Which remediations have met acceptance criteria?
7. Do new debt patterns call for guideline or tooling updates?

Reviews do more than refresh statuses—they decide order, capacity, and accountability.

## 19. Example: Paying Down Debt in an Integration Suite

An Order Service integration suite runs slowly, fails intermittently, and triggers retries. Investigation reveals:
- Significant time spent recreating database schemas per test.
- Multiple tests sharing the same customer ID.
- Several assertions checking only HTTP status.
- One test quarantined without an expiry date.
- CI archiving only the final report after retries.

### 19.1. Creating Debt Items

| Debt | Impact | Priority |
|---|---|---|
| Shared customer fixture | Races and order dependency | High |
| Repeated schema setup | Inflated runtime | Medium |
| Status-only assertions | Risks missing business bugs | High |
| Unbounded quarantine | Long-term gate coverage loss | High |
| Artifacts kept only for final attempt | Hard failure investigation | High |

### 19.2. Remediation Plan

1. Namespace customers per worker and attempt.
2. Scope schema setup to the suite where isolation holds.
3. Add assertions for persisted order states and inventory updates.
4. Set expiry, owner, and an observation lane for the quarantined test.
5. Configure CI to archive raw reports from every attempt.
6. Run baselines and repeated executions post-change.
7. Compare P95 duration, first-attempt failure rate, and retry counts.
8. Close debt items once evidence satisfies acceptance criteria.

Avoid bundling everything into one giant change that obscures which edit improved what. Split into independently reviewable and measurable items.

## 20. Record and Remediation Plan Template

A record can be stored in YAML or issue-tracker fields:

```yaml
test_debt:
  id: TD-014
  title: Checkout UI test intermittently times out
  category:
    primary: flakiness
    secondary:
      - fixture-isolation
  target:
    test_id: UI-CHK-142
    suite: checkout-ui
    component: checkout
  evidence:
    first_attempt_failure_rate: "6/40"
    failure_signature: browser-action-timeout
    runs:
      - run-1042
      - run-1051
  impact:
    severity: high
    likelihood: medium
    blast_radius: medium
    detection_gap: high
    priority: P1
  remediation:
    action: isolate-browser-session-and-fixture
    owner: team-checkout
    effort: 3d
    target_sprint: 12
    acceptance_criteria:
      - no-shared-browser-session-between-workers
      - repeated-run-protocol-passes
      - first-attempt-results-retained
  status: planned
  review_date: "2026-12-18"
```

This schema is illustrative. Use values actually observed in your system; never guess rates, severities, or owners. Link records to tickets and retain change history.

### 20.1. Criteria for Closing a Debt Item

Close an item only when:
- Remediation work is complete.
- Acceptance criteria are verified with evidence.
- Test selection and critical coverage remain preserved.
- Before/after metrics are compared when targeting runtime or flakiness.
- Related quarantines, skips, or waivers are lifted or updated.
- The owner confirms and docs/metadata are updated.
- No unowned follow-up work remains.

If resolved partially, spin out the remainder into a new debt item or explicitly mark partial status. Never close simply because code merged.

## 21. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Measuring test count only | Weak or flaky tests stay hidden | Combine failures, coverage, assertions, and runtime |
| Treating every slow test as useless | Risks deleting critical-flow safeguards | Profile and weigh detection value |
| Deleting flaky tests immediately | Loses coverage and failure history | Reproduce, fix, or replace with verified coverage |
| Retrying until green | Masks first-attempt failures | Retain every attempt and triage |
| Missing owners | Debt backlog stagnates | Assign accountable individuals or teams |
| Missing acceptance criteria | Unclear when debt is paid off | Define measurable exit criteria |
| Refactoring helpers only | Fails to improve assertions or isolation | Target root causes and quality goals |
| Pushing all debt to a final sprint | Debt piles up and threatens releases | Tie debt to components and review regularly |
| Treating scores as absolute truth | Bad data skews priorities | Document assumptions and review qualitatively |
| Closing issues on merge | Behavior remains unverified | Close only after readback/test evidence |
| Unbounded quarantines | Tests stay out of gates indefinitely | Enforce owners, deadlines, and observation lanes |

## 22. Checklist for Managing Test Debt

**Inventory and evidence**
- [ ] Every debt item has an ID, target test/component, and category.
- [ ] Reports, run IDs, metrics, or defects are linked.
- [ ] Observed symptoms and trigger conditions are described.
- [ ] Test debt is distinguished from product defects.
- [ ] Owner and review date are assigned.

**Impact and priority**
- [ ] Impact severity and likelihood are assessed.
- [ ] Blast radius and detection gap are evaluated.
- [ ] Change frequency and cost of delay are considered.
- [ ] Effort is tracked separately from risk.
- [ ] Mandatory/non-waivable policies are handled explicitly.

**Remediation plan**
- [ ] Strategy chosen: fix, refactor, split, merge, replace, delete, isolate, or quarantine.
- [ ] Owner, effort, dependencies, and target milestone are set.
- [ ] Measurable acceptance criteria are defined.
- [ ] Compensating controls and expiry exist for quarantines/waivers.
- [ ] Capacity is reserved in the backlog or sprint.

**Verification and closure**
- [ ] Before/after evidence is collected.
- [ ] First-attempt failures and retries are tracked separately.
- [ ] Runtime, flakiness, and coverage metrics are compared where relevant.
- [ ] Critical tests retain full coverage.
- [ ] Related quarantines, skips, or waivers are lifted or reviewed.
- [ ] Owner confirms closure and debt records are updated.
- [ ] Any remaining follow-up items carry dedicated owners.

Managing test debt is an ongoing discipline: detect from CI and defect data, maintain an evidence-backed inventory, weigh impact and cost, prioritize by risk, and execute owned remediation plans with clear acceptance criteria. Track reliability, runtime, retry costs, detection gaps, and backlog age together. Close debt items only after proving the suite improved while continuing to protect vital behavior.
