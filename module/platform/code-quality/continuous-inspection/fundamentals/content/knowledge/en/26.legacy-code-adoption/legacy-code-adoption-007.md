# Planning Risk-Based Remediation of Hotspots and Legacy Debt

## 1. Why Plan by Risk?

In a multi-year system, not all legacy code carries equal danger. Some modules rarely change, run reliably, and have solid tests; others are edited constantly, complex, under-tested, and have caused incidents. Trying to clean up the entire codebase at once can consume months without reducing the most critical risks.

Continuous inspection supplies evidence such as complexity, duplication, findings, coverage, and change history. These metrics highlight places worth inspecting, yet they do not automatically dictate what to fix first. A high-complexity class that barely changes can be far less urgent than a moderately complex module repeatedly causing bugs in the payment flow.

Therefore, plan legacy remediation around **actual risk and evidence**. A good plan targets code areas capable of causing severe impact, changing frequently, or slowing down current delivery. The goal is lowering defect probability and severity, reducing future change costs, and protecting product velocity.

This lesson sits within continuous inspection: pairing analysis results with change history, operational defects, and business context to pinpoint hotspots, pick remediation strategies, prioritize work, and verify improvement.

## 2. Distinguishing Legacy Code, Hotspots, and Technical Debt

These three concepts relate closely yet are not synonymous.

- **Legacy code:** existing system code carrying assumptions, architecture, dependencies, or testing approaches from earlier eras. Legacy code is not automatically low-quality code.
- **Hotspot:** a code region combining notable levels of change activity, complexity, defect history, or impact. Hotspots merit investigation because multiple risks converge there.
- **Technical debt:** technical choices or states that raise future change, operational, or maintenance costs. Debt can be taken intentionally to hit a deadline or accumulate unintentionally.

Examples:

| Code Area | Characteristics | Appropriate View |
|---|---|---|
| Old, stable module with rare edits and good tests | Stable history | Monitor; no major refactoring needed yet |
| Complex, frequently edited module with many bugs | Multiple risk signals converge | Priority hotspot needing assessment |
| Module with duplication that is no longer used | Structural debt with minimal current impact | Confirm lifecycle before investing |
| New module lacking tests and handling sensitive data | Not legacy yet high risk | Address promptly based on risk |
| Shared component with unstable API | High fan-out dependency | High propagation risk |

Never define hotspots solely by file age or code-smell counts. Freshly written code can be a hotspot; decade-old code can run reliably.

## 3. Objectives of the Remediation Plan

Before picking modules to refactor, define intended outcomes. Common objectives include:

- Reduce production bugs and recurring incidents.
- Lower security risks or errors in critical data processing.
- Shorten time required for frequent modifications.
- Improve testability and confidence in changes.
- Reduce coupling or blast radius when editing code.
- Eliminate obsolete or unsupported dependencies.
- Clarify ownership so issues do not stall unowned.
- Lower long-term operational and maintenance costs.

Objectives need clear scope and evidence. "Clean up the order module" is too vague. A better objective is "reduce regression defects in order-total calculation by adding characterization tests, decoupling pricing rules from persistence, and tracking defects over upcoming releases."

Not all technical debt needs removal. Some debt can be accepted if remediation costs outweigh expected benefits and risks remain controlled. Accepting debt still requires an owner, rationale, and review date.

## 4. Inventorying Code Areas for Evaluation

Start by listing modules, packages, or business components across the system. Avoid starting from a flat list of isolated findings, because an individual finding does not show how critical its host module is.

An inventory can capture:

- Module/service name and business capability.
- Accountable owner or team.
- Criticality to product operations.
- Downstream consumers and upstream dependencies.
- Language, framework, runtime, and support status.
- Change volume over a defined window.
- Bug, incident, and rollback history.
- Continuous inspection measures.
- Test coverage and existing test types.
- Runtime load, operational state, and exposure.
- Replacement plans or expected lifespan.

Example inventory:

| Module | Role | Recent Changes | Defect History | Analysis Signals | Owner |
|---|---|---|---|---|---|
| payment | Transaction processing | High | Frequent regressions | High complexity, weak tests | Payments |
| catalog | Catalog management | Medium | Low | Moderate duplication | Commerce |
| reporting | Report generation | Low | Periodic timeouts | Complex queries | Data Platform |
| common | Shared library | High | Bugs ripple across modules | High coupling | Platform |

This is an illustrative example. High/Medium/Low tiers must rest on organizational data and definitions.

## 5. Gathering Evidence from Multiple Sources

No single metric determines priority. Combine technical, operational, and business data.

| Evidence Source | Extractable Information | Value for Risk Assessment |
|---|---|---|
| Git history | Commit frequency, churned files/modules, contributor count | Finds rapidly shifting areas and knowledge silos |
| Issue/bug tracker | Defects per module, severity, open/close duration | Identifies recurring bugs and handling cost |
| Incident/postmortem | Outages, root causes, user impact | Reveals risks already realized in production |
| CI/test reports | Test failures, flaky tests, coverage | Assesses regression-detection capability |
| Static analysis | Complexity, duplication, code smells, findings | Surfaces hard-to-maintain structures |
| Dependency/SCA | Outdated components, vulnerabilities, licenses | Evaluates supply-chain/dependency risks |
| Runtime telemetry | Error rate, latency, saturation, retries | Shows real production behavior |
| Architecture/dependency graph | Fan-in, fan-out, coupling, critical paths | Estimates blast radius |
| Product/business context | Transaction value, sensitive data, SLA | Evaluates business consequences |

Every source has limits. High Git churn can come from formatting/refactors or generated files; high finding counts can stem from newly turned-on rules; low coverage does not automatically prove defects. Read data in context and verify key hypotheses.

### 5.1. Use Consistent Time Windows

When comparing churn or defects across modules, pick an appropriate window and state it. A module right after a big release may show temporary churn spikes; a dormant module may yield too few data points.

Do not compare raw bug counts across wildly different module sizes without considering change frequency, release count, usage volume, or criticality.

### 5.2. Anchor Data to Versions

Measures, findings, and dependency advisories shift with scanners, profiles, and time. When building inventories, log commit, analysis ID, timestamp, and policy/tool versions. Use the latest valid snapshot for current decisions while keeping history for trends.

## 6. Identifying Hotspots by Combining Signals

A hotspot typically combines multiple co-occurring signs:

- Frequent edits or repeated fixes to the same area.
- High complexity or dense branching logic.
- Notable bug, incident, or rollback history.
- Missing, flaky, or hard-to-seed tests.
- High coupling, many callers, or wide fan-in.
- Outdated or vulnerable dependencies.
- Unclear ownership or single-person knowledge silos.
- Prolonged fix or review cycles.
- Code sitting on critical business paths.

An intuitive starting view pairs churn and complexity:

| | Low Complexity | High Complexity |
|---|---|---|
| Low Churn | Likely stable; monitor | Hard to understand yet rarely touched; evaluate by impact |
| High Churn | Edited often yet structurally simple | Notable hotspot; investigate as priority |

This matrix is only a screening filter. A low-churn module sitting on a security boundary or processing sensitive data can still warrant top priority.

### 6.1. Hotspots Must Be Verified

Metrics highlight where to look; they do not prescribe refactoring automatically. Developers or owners must verify:

- Is it actually hard to change?
- Do bugs cluster in this area?
- Do tests sufficiently guard behavior?
- Do dependencies cause local edits to ripple widely?
- What is its business criticality?
- Is the module scheduled for replacement soon?

If evidence is weak, mark confidence low and gather more data before heavy investment.

## 7. Assessing Likelihood and Impact

An explainable model evaluates two dimensions:

- **Likelihood:** probability that the code area continues causing defects or change friction over the planning horizon.
- **Impact:** severity of consequences if defects occur or the area keeps slowing edits.

An ordinal 1–5 scale works well:

| Score | Likelihood | Impact |
|---:|---|---|
| 1 | Rare; minimal edits, few defect signals | Minor effect, easily recoverable |
| 2 | Low; few notable signals | Contained within a small feature |
| 3 | Possible; recurring changes or bugs | Affects one module or user segment |
| 4 | High; frequent edits or past incidents | Affects multiple modules or core capabilities |
| 5 | Very high or recurring production outages | Severe impact on transactions, data, security, or SLAs |

Detailed definitions must be tailored to your domain. Ordinal scores are not statistical probabilities unless calibrated on historical outcomes.

### 7.1. Risk Matrix

A screening score can be calculated:

\[
R = L \times I
\]

Where \(L\) is likelihood and \(I\) is impact, each 1 to 5, yielding 1–25.

| R (Reference) | Priority Tier | Suggested Action |
|---:|---|---|
| 1–4 | Low | Monitor; handle opportunistically during edits |
| 5–9 | Medium | Queue in backlog and address opportunistically |
| 10–15 | High | Assign owner, plan, and target timeline |
| 16–25 | Very High | Evaluate promptly, reduce exposure, or prioritize remediation |

Threshold bands merely align team discussions. Never treat 15 and 16 as objectively distinct risk tiers when inputs are qualitative ratings.

### 7.2. Do Not Let Multiplication Mask Mandatory Triggers

A critical vulnerability, data-loss hazard, or compliance breach may require immediate action even if likelihood scores low. Define explicit mandatory triggers rather than letting every case hinge on a product score.

## 8. Adding Blast Radius and Detectability

Likelihood × impact offers a simple baseline, yet multi-module systems benefit from two extra lenses:

- **Blast radius:** how many modules, services, or business flows a defect can impact.
- **Detectability:** whether tests, monitoring, and alerts catch failures before users suffer.

For instance, a simple shared helper called by ten services carries wide blast radius. A high-coverage module relying on weak assertions hides regressions via poor detectability.

Qualitative checks help:

| Dimension | Question |
|---|---|
| Blast radius | How many callers, services, or workflows depend on it? |
| Detectability | Do tests, alerts, and telemetry catch failures early? |
| Recoverability | Do rollbacks, feature flags, or safe recovery exist? |
| Exposure | Does the code touch sensitive data or public endpoints? |

You do not need a complex multi-weight formula. Recording these as adjustment factors with clear prioritization rationale beats opaque composite scores.

## 9. Separating Technical Risk from Technical Debt Cost

Risk and technical debt relate yet require separate tracking:

- **Risk:** probability and consequence of an adverse event.
- **Technical debt:** extra cost imposed by current design or technical choices.
- **Interest:** recurring extra effort paid each time teams modify, test, operate, or integrate that area.

For example, a high-duplication module that never changes carries debt without significant quarterly interest. A low-duplication module inside the checkout path causing frequent regressions and difficult testing carries high risk and high interest.

Plans should balance both:

1. Mitigate active or high-consequence risks.
2. Pay down debt that repeatedly slows ongoing work.
3. Avoid refactoring solely to polish metrics without concrete benefit.

## 10. Building a Hotspot Risk Register

A risk register structures code areas, evidence, risk ratings, decisions, and progress.

Useful fields:

| Field | Content |
|---|---|
| ID | Hotspot or risk item ID |
| Component | Affected module/package/class |
| Business function | Impacted business workflow |
| Evidence | Churn, defects, incidents, metrics, dependencies |
| Likelihood/Impact | Ratings and rationale |
| Blast radius | Impact scope |
| Confidence | Evidence reliability |
| Proposed action | Planned treatment |
| Owner | Accountable person/team |
| Priority/target date | Priority and review milestone |
| Status | Open, planned, in progress, mitigated, accepted |
| Verification | How risk reduction is confirmed |

Example:

~~~yaml
risk_item:
  id: HOT-014
  component: payment-calculation
  business_function: transaction-total
  evidence:
    change_frequency: high
    defect_history: repeated_regressions
    complexity: high
    test_confidence: low
  assessment:
    likelihood: 4
    impact: 5
    score: 20
    confidence: medium
  action:
    strategy: characterize_then_refactor
    owner: payments-team
    target: next_two_iterations
  status: planned
~~~

This structure is illustrative, not a mandatory schema. Never place sensitive data or restricted incident details in public backlogs; link to access-controlled evidence stores instead.

## 11. Determining Priority Order

With multiple hotspots, do not simply sort by highest complexity. A practical order checks sequentially:

1. Safety, security, data-loss risks, or mandatory obligations.
2. Areas with recurring severe incidents or defects.
3. Frequently edited areas actively slowing delivery.
4. Shared components with wide blast radius.
5. Technical debt inflating upcoming roadmap costs.
6. Low-churn, low-impact areas safe to monitor.

After grouping, weigh effort and dependencies. A small fix can defuse a severe risk immediately; a giant rewrite can span quarters and introduce fresh transition risks.

### 11.1. Priority and Effort Matrix

| Risk | Low Effort | Medium Effort | High Effort |
|---|---|---|---|
| Very High | Execute immediately, cut exposure now | Schedule as top priority | Break into risk-reduction steps first |
| High | Slot into upcoming iteration | Assign owner and milestone | Evaluate isolation/replacement options |
| Medium | Address alongside edits | Queue in prioritized backlog | Weigh cost versus benefit |
| Low | Do not disrupt core work | Monitor | Typically defer or conditionally accept |

Never use high effort as an excuse to ignore severe risks. If full remediation is huge, apply immediate containment such as input validation, feature flags, monitoring, access restrictions, or module isolation.

## 12. Choosing the Right Remediation Strategy

Different hotspots call for different treatments.

| Strategy | When Appropriate | Notes |
|---|---|---|
| Refactor on change | Code edited frequently | Slice small, preserve behavior, add tests |
| Characterization tests | Complex legacy behavior or missing specs | Capture real behavior before editing |
| Encapsulation/wrapper | Hard-to-swap legacy dependency | Build a seam for gradual replacement |
| Modularization | Tangled coupling and overly broad responsibilities | Clarify APIs and ownership |
| Strangler pattern | Portions can be replaced incrementally | Route traffic and verify output parity |
| Replace component | End-of-life component or unacceptable risk | Plan data migration and rollback |
| Containment | Cannot refactor immediately | Restrict inputs, permissions, traffic, or blast radius |
| Accept and monitor | Low risk, high fix cost | Log owner, rationale, and review date |

Pick strategies based on goals, testability, dependencies, and timeline. Never assume a full rewrite is best. A wrapper plus contract tests often cuts risk faster than replacing the whole system.

## 13. Starting with Characterization Tests

Legacy code may embed undocumented behaviors, including quirks downstream systems depend on. Before refactoring, capture current behavior.

Characterization tests document observed behavior:

- Inputs and outputs of core flows.
- Rounding, timezone, and formatting rules.
- Side effects and external call ordering.
- Error handling, retries, and timeouts.
- Compatibility behaviors with historical data.
- Boundary cases and invalid inputs.

Do not assume every current behavior is business-correct. Classify behaviors into "must preserve compatibility," "confirmed bug to fix," or "unclear, needs owner decision."

### 13.1. Test First, Refactor Second

A safe sequence:

1. Pick a high-value, bounded flow.
2. Gather representative input/output examples from tests, logs, or approved datasets.
3. Write characterization tests.
4. Run tests against current implementation to confirm baseline.
5. Refactor in small steps.
6. Re-run characterization and related regression tests.
7. Compare outputs and telemetry.
8. Deploy under monitoring.

For production-backed systems, never place personal data or production secrets in test fixtures. Use anonymized or synthetic data per policy.

## 14. Refactoring in Small Slices

A safe plan breaks changes into reviewable, reversible slices.

Example for `payment-calculation`:

- Extract tax calculation from transaction persistence.
- Name rounding rules explicitly.
- Add boundary-value tests.
- Inject clock/rate-provider dependencies behind an interface.
- Isolate persistence behind an adapter.
- Re-measure complexity and bug-fix times after several iterations.

Each slice should have:

- A concrete goal.
- Clear file/module scope.
- Behavioral tests guarding it.
- Completion criteria.
- Designated reviewer.
- Rollback plan or feature flag if runtime behavior is touched.

Avoid mixing large refactors with unrelated business feature edits. If tests fail, the team must tell refactor regressions apart from intended behavior changes.

## 15. Addressing Hotspots Through Real Changes

A cost-effective tactic is controlled "touch it, improve it": when editing legacy code for a feature or bug fix, apply directly related small cleanups when proven safe.

Examples:

- Add tests covering modified branches.
- Remove duplication inside edited blocks.
- Extract complex conditionals into well-named functions.
- Drop unnecessary dependencies in the modified module.
- Fix inaccurate comments or docs.
- Log larger debt items in the backlog rather than bloating the PR.

Never turn every PR into an unbounded cleanup. Improvements must stay proportional to PR scope and risk, split into a separate reviewable commit/PR if diff size balloons.

## 16. Using a Baseline So Legacy Debt Does Not Block Everything

A long-lived codebase often holds many findings. Turning on strict gates repo-wide at once blocks PRs over historical debt unrelated to current changes.

Apply:

- A New Code quality gate preventing fresh debt.
- A baseline or snapshot holding known legacy findings.
- A dedicated backlog for high-risk legacy hotspots.
- Rules forbidding higher severity or extra findings in controlled areas.
- Gradual targets to shrink old findings over time.

Baselines must stay transparent and traceable. Never abuse broad suppressions or exclusions merely to polish dashboards. Old findings carrying notable risk still require management and ownership.

### 16.1. Ratchet Policy

Ratcheting raises standards progressively as team capability grows:

1. Record the current baseline.
2. Block fresh debt in new code.
3. Select a hotspot batch to pay down old debt.
4. Once metrics stabilize upward, raise thresholds or broaden scope.
5. Record policy milestones for historical comparison.

For example, New Code coverage can stay above current levels and step up quarterly. Never raise thresholds abruptly if test infrastructure cannot support them.

## 17. Building a Roadmap Around Capacity and Dependencies

Technical debt backlogs must translate into executable roadmaps showing:

- Priority hotspot groups.
- Target risk reduction outcomes.
- Concrete work items and dependencies.
- Accountable owners.
- Effort ranges without false precision.
- Milestones and verification criteria.
- Related feature/maintenance work.
- Residual risk after each stage.

Organize into horizons:

| Horizon | Objective | Examples |
|---|---|---|
| Immediate | Cut high-risk exposure | Add validation, alerts, feature flags, permission limits |
| 1–2 iterations | Enable safe modification | Characterization tests, decouple dependencies, fix critical findings |
| 1–2 quarters | Improve hotspot structure | Modularize, cut coupling, controlled component replacement |
| Long-term | Reduce architectural debt | Replace services, standardize APIs or data models |

Horizons are examples only. Tailor them to release cadence, team capacity, and risk severity.

### 17.1. Do Not Build Roadmaps Out of Refactor Lists Alone

Tie every item to observable outcomes. "Refactor class A" is an activity; "cut regressions in refund flow and shorten verification time" is an objective. Activities must serve objectives and have clear verification.

## 18. Allocating Capacity for Technical Debt

If every sprint holds 100% features, technical debt keeps rising. If unprioritized refactoring absorbs too much time, delivery suffers.

Teams can reserve fixed capacity or allocate dynamically by risk. No single ratio fits every team. A team may dedicate capacity each iteration to an incident-prone hotspot, shifting capacity to the next debt item once severe risks subside.

Management practices:

- Estimate real capacity after support/on-call load.
- Put technical debt items in the same backlog alongside features.
- Explicitly document trade-offs when deferring remediation.
- Limit WIP to avoid too many concurrent open refactors.
- Pause or narrow work if evidence shows low payoff.
- Re-prioritize after incidents or roadmap shifts.

Never mandate a fixed debt percentage as a cross-team KPI. Investment should mirror actual risk, ongoing drag, and future change value.

## 19. Managing Dependencies and Replacement Risk

A hotspot may rely on an outdated library or end-of-life framework where internal refactoring is insufficient.

Assess:

- Is the version still supported?
- Are there security vulnerabilities or license concerns?
- Is the dependency invoked directly or wrapped behind layers?
- Are replacement APIs compatible?
- Do data or protocols need migration?
- Can old and new versions coexist?
- Are rollback and data-integrity checks planned?

For major replacements, adapters, strangler patterns, or dual-runs reduce risk. Watch out: dual-writes or two-system sync can introduce inconsistency; design clear idempotency, reconciliation, and ownership.

Never upgrade dependencies purely to clean up metrics while ignoring compatibility and release risk.

## 20. Verifying Outcomes After Remediation

Finishing a refactor does not prove risk dropped. Verify both technical measures and operational outcomes.

Before and after remediation, compare:

- New vs. closed findings by severity.
- Complexity of modified areas.
- Duplication within relevant scope.
- Coverage and test types added.
- Test failure/flaky rates.
- Subsequent release defects/incidents.
- Time required for changes or reviews.
- Number of modules touched per change.
- Performance, latency, and resource usage if on hot paths.

Use identical scope and metric definitions when comparing. Note any scanner version, profile, or baseline shifts so non-comparable numbers are flagged.

### 20.1. Never Rely on a Single Metric as Proof

Lower complexity without fewer defects may mean bugs live in data design or tests. Higher coverage with weak assertions does not cut risk. Lower duplication achieved by moving code elsewhere does not prove better maintainability.

Pair measures with reviews, behavioral tests, and telemetry.

## 21. Example: Prioritizing Hotspots in an E-Commerce System

Suppose a team reviews three areas:

| Area | Evidence | Risk | First Action |
|---|---|---|---|
| Payment calculation | Frequent changes, many regressions, high complexity, weak tests | Very High | Characterization tests, bound changes, slice-by-slice refactoring |
| Catalog import | Moderate duplication, few incidents, batch changes | Medium | Log in backlog, consolidate validation on next related feature |
| Reporting query | Periodic timeouts, complex queries, large-data dependency | High | Measure query telemetry, add boundary-data tests, tune queries with verification |

A resulting plan:

1. Tackle payment calculation first due to combined regression history and transaction impact.
2. Profile reporting queries via telemetry to pinpoint bottlenecks before refactoring.
3. Queue catalog import in backlog and clean up during suitable upcoming edits.
4. Monitor defects, latency, test stability, and metrics after each release.
5. Re-evaluate order if incidents arise or business priorities shift.

Crucially, priority flows from evidence and impact—not simply picking whichever module has the highest raw complexity score.

## 22. Example: Single-Iteration Plan for a Hotspot

An iteration can break into concrete work items:

| Work Item | Objective | Completion Criteria |
|---|---|---|
| Analyze payment bug history | Pinpoint branches causing regressions | Defect list and root-cause evidence documented |
| Add characterization tests | Guard current behavior | Tests reproduce key scenarios |
| Extract tax calculation | Reduce coupling | Clean interface, tests pass |
| Add reporting telemetry | Identify timeout cause | Latency/query metrics captured under workload |
| Block fresh debt | Prevent new critical findings | PR gate active on new code |

An entire refactor need not finish in one iteration. Iteration one can target observability and testability, followed by module extraction next.

## 23. Common Pitfalls

| Mistake | Consequence | Proper Practice |
|---|---|---|
| Picking hotspots solely by high complexity | Wastes effort on low-impact code | Combine churn, defects, blast radius, and business criticality |
| Refactoring all legacy code at once | Huge regression risk and cost | Split by hotspot and concrete goal |
| Rewriting without characterization tests | Breaks legacy compatibility | Record behavior before modifying |
| Using coverage as proxy for test quality | Tests execute lines without verifying results | Review assertions and key scenarios |
| Closing findings purely to cut counts | Underlying risk stays untouched | Verify root cause and status |
| Suppressing old issues en masse | Hides vital hotspots | Transparent baseline, owned backlog |
| No owner for technical debt | Work items stall endlessly | Assign owners and review dates |
| Prioritizing low effort over high risk | Neglects severe hazards | Risk sets urgency; effort guides slicing |
| Mixing refactors with major feature edits | Hard to isolate regression sources | Separate changes or control tightly |
| Comparing before/after across altered scopes | False improvement claims | Keep definitions constant and note policy shifts |
| Setting closed-finding KPIs | Incentivizes cosmetic fixes | Measure risk and operational results |

## 24. Checklist for Risk-Based Hotspot and Debt Planning

### Inventory and Evidence

- [ ] Modules, business functions, and owners identified.
- [ ] Change, defect, and incident histories gathered.
- [ ] Static analysis measures and test/coverage data collected.
- [ ] Dependency graph and blast radius inspected.
- [ ] Data tied clearly to commit, analysis, and timestamp.
- [ ] Hotspot hypotheses verified by owners.

### Assessment and Prioritization

- [ ] Likelihood and impact ratings have explicit rationale.
- [ ] Mandatory security/data risks have separate triggers.
- [ ] Detectability, recoverability, and business criticality considered.
- [ ] Effort and dependencies estimated.
- [ ] Accept/mitigate/refactor/replace decisions have owners.
- [ ] Risk register records confidence and review dates.

### Remediation Plan

- [ ] Outcome goals defined rather than bare refactoring tasks.
- [ ] Work sliced into small, reviewable increments.
- [ ] Characterization/regression tests added as needed.
- [ ] Containment measures applied while awaiting deep fixes.
- [ ] Baseline and new-code gate managed transparently.
- [ ] Roadmap aligns with capacity and release cadence.
- [ ] Rollback/feature flags prepared for high-risk changes.

### Verification and Continuous Improvement

- [ ] Before/after metrics use identical scope.
- [ ] Relevant tests and analyses executed.
- [ ] Post-deployment incidents/defects monitored.
- [ ] Confirmed metric gains did not result from exclusions or baseline shifts.
- [ ] Risk register updated and re-assessed.
- [ ] Lessons fed back into rules, tests, or workflows to prevent recurrence.

## 25. Long-Term Operating Principles

Hotspots and technical debt evolve over time. A quiet module today becomes a hotspot when new features land there; an incident-prone module drops in priority once isolated and well tested.

Refresh inventories and risk registers periodically, and trigger re-reviews on incidents, architectural shifts, dependency advisories, or major roadmaps. Preserve assessment history to understand why a hotspot was prioritized and which evidence shifted its risk tier.

Pair new-code controls with legacy debt reduction. New-code gates stop debt accumulation; hotspot roadmaps retire inherited risk. Both mechanisms complement each other and require dedicated owners, capacity, and verification.

## 26. Conclusion

Planning remediation of hotspots and legacy debt by risk focuses team investment on high-impact areas rather than trying to scrub all legacy code simultaneously. Combine change history, bugs/incidents, complexity, duplication, coverage, dependency graphs, and business context to spot hotspots; evaluate likelihood, impact, blast radius, and detectability to prioritize.

Then apply the right strategy: containment, characterization tests, sliced refactoring, modularization, or controlled replacement. Use transparent baselines to prevent new debt, build owned roadmaps fitted to capacity, and verify via tests, measures, and production results. A sound plan does more than shrink dashboard numbers—it makes the system safer, easier to change, and more reliable over time.
