# Selecting a Pilot Project or Module

When introducing Continuous Inspection into a system with substantial legacy code, you should not enable the same policy across the entire repository right away. Each project differs in criticality, code age, architecture, technology, testing capability, and operations. Choosing the right pilot project or module helps the team validate how tools behave on real code, learn how to handle legacy findings, establish a baseline, and tune the Quality Profile and Quality Gate before scaling out.

A good pilot must be representative enough to expose issues that will occur in full rollout, yet have clear scope and ownership so the team can act on the results. The goal is neither to pick the "cleanest" spot just to pass the gate easily, nor to pick the highest-risk system and turn the trial into a massive refactoring program. Choose a target with high learning value, measurability, and a team ready to engage.

## 1. What Questions Should the Pilot Answer?

Before picking candidates, agree on what the pilot is meant to verify. In the context of adopting Continuous Inspection for legacy code, typical questions include:

- Can the tool analyze the project's language, framework, build, and structure?
- Can the team establish a baseline for existing findings without obscuring new issues?
- Does the New Code Definition cleanly distinguish new code from legacy code?
- Do rules, Quality Profile, and Quality Gate provide actionable feedback on pull requests?
- Are coverage, duplication, and complexity metrics properly populated and scoped?
- Can the team triage findings, identify owners, and prioritize technical debt remediation?
- Are scan duration and CI impact acceptable?
- Do developers and reviewers understand messages and act on the results?
- Does the exception process keep false positives and accepted risks under control?
- Can the operating model scale to other repositories?

A pilot should focus on a few core objectives rather than trying to validate every feature at once. For example, if the biggest hurdle is legacy findings failing the Quality Gate from day one, the pilot should focus on baseline, New Code, and legacy debt management. If the hurdle is slow CI, measure analysis duration and incremental scan capability.

## 2. Starting with a Candidate List

Build a list of candidate projects or modules from the existing system catalog. Each candidate should record minimum information:

| Information | What to Record |
|---|---|
| Project/module name | Clear identifier in repository and build system |
| Business owner | Team accountable for functionality and business impact |
| Technical owner | Team accountable for code, architecture, and operations |
| Language/framework | Primary stack, versions, and secondary technologies |
| Size | LOC or relative scale, module count, and dependencies |
| Code age | Lifespan, migration history, or major rewrites |
| Change activity | Recent commits/PRs, churn, and release frequency |
| Test status | Unit/integration tests, coverage reports, and stability |
| Current CI | Build/test pipeline, duration, and result publishing |
| Business risk | Impact when defects or outages occur |
| Quality status | Known findings, duplication, complexity, and technical debt |
| Ownership | Whether people exist to review and fix findings |

Perfect metrics are not required at the initial step. Low/medium/high tiers work for screening, followed by closer verification on promising candidates. Crucially, avoid picking a project simply because its advocate is familiar with it or because installing a scanner there is easy.

## 3. Criteria for Selecting a Pilot Project or Module

Evaluate candidates across multiple dimensions. No single criterion is enough to decide.

### Technological and Architectural Representativeness

The candidate should reflect the stack the organization wants to cover: primary language, framework, build tool, module structure, dependency management, and CI workflow. If the rollout targets multiple system types, pick a pilot representing one clear group, then test another tech group in the next phase.

### Legacy Depth and Technical Debt

A pilot needs enough existing issues to test baseline and triage workflows. Look at:

- Pre-existing findings and common issue categories.
- High-complexity functions or modules.
- Cross-component duplication.
- Missing test coverage on critical logic.
- Old dependencies or runtimes.
- Code areas that are hard to change or prone to bugs.

If the candidate has almost no legacy findings, the team will struggle to learn baseline and legacy debt management. If the candidate has overwhelming debt, zero tests, and no owner, the pilot can get derailed into firefighting instead of evaluating the methodology.

### Change Frequency and Result Observability

A module with steady development activity generates enough commits and pull requests to test the feedback loop. If a module barely changes, it is hard to measure effects on review time, new code quality, and gate usability.

However, a module changing too rapidly or in the middle of an urgent release may be unsuitable as a first pilot because the team lacks bandwidth to address new findings.

### Criticality and Risk

The candidate should carry meaningful business impact so pilot results matter, while balancing risk when testing new configurations. For mission-critical systems, the team can start with report-only, parallel analysis, or pick a less sensitive module within the same system.

### Team Readiness

A pilot needs a technical owner, developers, and reviewers with time to participate. Without people to triage findings, explain architecture, or confirm false positives, the team cannot evaluate tool accuracy.

### Integration and Measurement Capability

The candidate should support checking out exact commits, running builds/tests, and collecting artifacts. If no coverage report exists yet, setting up reporting can be placed inside pilot scope, provided it is accounted for as work and missing data is never interpreted as zero coverage.

## 4. Distinguishing Suitable Candidates from Candidates to Defer

A project with lots of technical debt is not automatically a good pilot. Consider experiment controllability as well.

| Candidate Profile | Initial Assessment | Rationale |
|---|---|---|
| Has owner, stable CI, steady changes, and manageable legacy findings | Suitable | Validates both baseline and feedback on new code |
| Representative stack, has tests, and has domain-savvy reviewers | Highly suitable | Results are easy to verify and lessons are reusable |
| No owner or team is dissolving/handing over | Should defer | Nobody is accountable for triage and maintaining config |
| Unreproducible build, unclear dependencies, and frequently failing CI | Needs preparation first | Cannot separate tool errors from environment errors |
| System in an urgent release or major migration | May defer | Constant churn makes results hard to compare |
| Almost no tests and none can be added during pilot | High risk | Hard to verify refactors and evaluate coverage |
| Very small, unrepresentative of target stack or workflow | Suitable for smoke test only | Insufficient evidence for rollout decision |
| Critical system but can run report-only and has a security owner | Conditionally selectable | Allows validation without blocking release flow prematurely |

If a strategically valuable candidate is not ready yet, create a prep checklist such as assigning an owner, stabilizing the build, or adding baseline tests. It does not need permanent exclusion; it can join a later pilot wave.

## 5. Using a Scorecard to Compare Candidates

A scorecard helps avoid gut-feel decisions. Each criterion can be scored from 1 to 5:

- 1: Does not meet criteria or poses major risk.
- 2: Weakly meets criteria, needs significant prep.
- 3: Meets basic criteria.
- 4: Good fit.
- 5: Very strong fit with supporting evidence.

Example weights:

| Criterion | Weight |
|---|---:|
| Representativeness of language/framework/architecture | 20 |
| Sufficient legacy findings to validate baseline | 15 |
| Frequent enough change activity | 15 |
| Owner and team engagement | 15 |
| Repeatable build, CI, and tests | 15 |
| Ability to measure metrics and gather evidence | 10 |
| Controllable rollout risk | 10 |
| **Total** | **100** |

Total score can be calculated by:

`Weighted score = Σ(weight × score / 5)`

Illustrative example:

| Criterion | Weight | Module A | Module B |
|---|---:|---:|---:|
| Representativeness | 20 | 5 | 3 |
| Legacy findings | 15 | 4 | 5 |
| Change activity | 15 | 4 | 2 |
| Owner/team | 15 | 5 | 3 |
| Build/CI/test | 15 | 4 | 2 |
| Metrics/evidence | 10 | 4 | 2 |
| Risk control | 10 | 4 | 2 |
| **Weighted score** | **100** | **87** | **58** |

Scores only illustrate the comparison method. Every score needs a reason and evidence source; do not award a 5 simply because the team likes the tech or knows the project owner.

### Setting Mandatory Requirements Alongside Scores

A candidate must not be selected solely for a high total score if essential conditions are missing. For example:

- No technical owner.
- Cannot check out or identify the analyzed commit.
- Not permitted to process source code under security requirements.
- No way to store or trace reports.
- Pipeline cannot run in an approved environment.
- No bandwidth to triage and verify findings.

These conditions can act as hard gates: if unmet, prepare first or pick another candidate regardless of an attractive overall score.

## 6. Project or Module?

Choosing the entire project fits when:

- The project has clear repository boundaries.
- Build and CI are relatively independent.
- The owning team can coordinate.
- The goal is evaluating end-to-end PR-to-branch-to-release flow at project level.

Choosing a single module fits when:

- The repository is large or a monorepo.
- Modules have relatively clear ownership and dependencies.
- Scan scope and metrics can be scoped per component.
- You want to experiment with lower risk and cost.
- You can expand to other modules after validation.

If picking a module in a monorepo, identify dependencies crossing module boundaries. A scanner may need to index or analyze related components even if they are excluded from reporting scope. Avoid narrowing scope so much that dataflow, API contract, or dependency findings go missing.

### Avoid Choosing a Module Simply Because It Scans Independently

A module may build in isolation yet still rely on shared libraries, schemas, configurations, or other services. The pilot must document out-of-scope dependencies and how they are verified. If full analysis is impossible, results only evaluate the inspected scope and do not represent the full business flow.

## 7. Defining a Clear Pilot Scope

After selecting a candidate, write a short, verifiable scope.

Scope should define:

- Included repositories and modules.
- Main branch and trial branches/PRs.
- Languages, frameworks, and versions.
- Included/excluded files or directories.
- Analysis types: bug, vulnerability, code smell, duplication, complexity.
- Where coverage/test reports will be collected from.
- Baseline and New Code Definition.
- Trial Quality Profile and Quality Gate.
- Integrated pipeline stages.
- Who has authority to triage and approve exceptions.
- What remains out of pilot scope.

Avoid vague scopes like "try on backend" or "scan one service." Specify repository/module names, commits or branches, finding types, and success conditions so others can reproduce the setup.

## 8. Selecting a Baseline for Legacy Code

When adopting on legacy code, a baseline separates pre-existing problems from issues introduced by new changes. A baseline does not certify legacy code as safe or accept every existing finding.

During the pilot, you should:

1. Select a representative commit and confirm the build runs.
2. Run the initial full analysis to capture a snapshot of findings and metrics.
3. Record scanner version, Quality Profile, exclusions, and build config.
4. Classify critical findings and verify a sample via reviewers.
5. Define a New Code Definition suited to the development workflow.
6. Set the initial gate to focus on new code if that is the agreed policy.
7. Place legacy findings into a backlog with owners and priorities.
8. Save baseline ID, commit SHA, and effective timestamp.

Do not create a baseline from a scan missing files, missing reports, or targeting the wrong commit. If the baseline is unreliable, all subsequent comparisons are unreliable.

### The Baseline Must Be Traceable

Store at minimum:

- Project/repository and branch.
- Commit SHA.
- Analysis ID and timestamp.
- Scanner/plugin version.
- Quality Profile and Quality Gate.
- Exclusions/inclusions.
- Test and coverage artifacts.
- New Code Definition/reference branch.
- Initial finding list and statuses.

When changing scanner or profile, evaluate impact and consider a full re-analysis. Do not interpret finding increases/decreases as code quality changes if the measurement method itself changed.

## 9. Setting Goals and Success Criteria

The pilot needs success criteria before starting. Goals should cover both technical effectiveness and adoption viability.

| Category | Example Criteria |
|---|---|
| Compatibility | Tool analyzes selected language, build, and scope |
| Findings | Reviewers verify finding samples; false positives remain within team-accepted levels |
| Legacy baseline | Existing findings are recorded, classified, and assigned to backlog/owners |
| New Code | PR analysis accurately isolates changes without gate noise from old debt |
| Metrics | Coverage, duplication, and complexity have valid definitions and reports |
| CI | Results attach to exact commits; feedback latency stays within limits |
| Developer experience | Developers understand messages and can act on findings |
| Governance | Exceptions have rationale, owner, and expiry |
| Operations | Operational owner, config docs, and error-handling runbooks exist |
| Adoption | Team uses the workflow and provides feedback |

Avoid goals like "reduce findings by 50%" without understanding sources and measurement scope. Finding counts can drop because rules were disabled or exclusions widened, rather than because code improved.

### Setting Risk-Based Thresholds

You can establish non-negotiable conditions, such as zero new critical vulnerabilities or invalid reports. Thresholds for coverage, duplication, and complexity should reflect the baseline, project type, test quality, and team capacity. During the pilot, you can start report-only to understand distributions before enforcing blocking gates.

## 10. Assigning Pilot Roles

A pilot needs decision-makers and executors. A simple matrix:

| Role | Responsibility |
|---|---|
| Sponsor | Secures goals, resources, and continue/scale decisions |
| Pilot lead | Coordinates scope, schedule, criteria, and reporting |
| Technical owner | Validates architecture, dependencies, build, and technical results |
| Developer | Reviews findings, fixes new code, and gives workflow feedback |
| Reviewer/Code Owner | Verifies findings, reviews refactors and exceptions |
| Security reviewer | Evaluates vulnerabilities/hotspots and accepted risks |
| CI/platform owner | Integrates scanner, reports, secrets, and pipeline |
| Quality maintainer | Manages rules, profiles, gates, and baseline |
| Observer/analyst | Collects metrics, feedback, and lessons learned |

In small teams, one person may hold multiple roles. However, high-risk decisions or policy changes should receive independent review per organizational rules.

## 11. Preparation Before Starting the Pilot

Preparation checklist:

- Confirm repository/module and owners.
- Record commit SHA used as initial snapshot.
- Confirm build/tests run repeatably.
- Check dependencies and access permissions.
- Choose scanner and trial version.
- Lock Quality Profile, rules, and exclusions.
- Prepare test reports and coverage reports.
- Choose New Code Definition and baseline.
- Configure PR check in the appropriate mode.
- Define report storage location and retention.
- Designate people to triage findings.
- Agree on the exception workflow.
- Communicate pilot goals and timeline to the team.
- Prepare a rollback or integration-disable plan in case of issues.

If no test report exists yet, explicitly document that coverage cannot be evaluated yet and plan data generation. Never treat a missing metric as 0% or Passed.

## 12. Executing the Pilot in Small Steps

A rollout cycle can proceed as follows:

1. **Inventory:** confirm structure, languages, modules, dependencies, and ownership.
2. **Baseline scan:** run full analysis on a fixed commit.
3. **Triage:** classify a sample of findings, assess false positives and priority.
4. **Configure New Code:** define baseline and new code scope.
5. **PR integration:** run analysis on several representative PRs.
6. **Developer feedback:** collect input on locations, evidence, messages, and actions.
7. **Gate evaluation:** test thresholds in report-only mode before blocking.
8. **Remediation trial:** pick a few valuable legacy findings to fix and re-measure.
9. **Performance review:** measure scan time, resources, stability, and retries.
10. **Pilot review:** compare against success criteria and decide next steps.

There is no need to clear the entire backlog during the pilot. The aim is to demonstrate the team can see, prioritize, and address findings in a controlled manner.

## 13. Example of Selecting a Pilot Module

Suppose a system has three candidates:

| Candidate | Characteristics | Strengths | Risks |
|---|---|---|---|
| Module A – Order Pricing | Java, has unit tests, changes frequently, has legacy duplication | Business-representative with enough data to measure | Depends on a shared tax library |
| Module B – Batch Import | Rarely changes, low coverage, build depends on legacy environment | Clear legacy risk | Hard to run repeatably and few PRs to observe |
| Module C – Shared Platform | Used by many services, changes have broad blast radius | High learning value on dependencies and architecture | Large risk scope, requires coordinating many owners |

If the first goal is validating baseline, PR feedback, and a gate for new code, Module A may be the best candidate. The team should record the shared tax library as an out-of-scope dependency and define how to verify impact.

Module B can be prepared further by stabilizing the build and confirming ownership. Module C can be the next stage once the team proves the workflow at a smaller scale.

This is an illustrative decision example, not a recommendation for a specific system.

## 14. Evaluating Results and Post-Pilot Decisions

At the end of the pilot, examine both quantitative results and participant feedback.

### Technical Outcomes

- Percentage of findings verified by reviewers.
- Precision/false-positive feedback on reference samples.
- Whether known critical cases were detected.
- Whether coverage, duplication, and complexity have valid data.
- Full scan and PR analysis duration.
- Scanner error, retry, and stale-result rates.
- Accuracy of updating commit status and Quality Gate.
- Impact of exclusions and baseline.

### Usage Outcomes

- Do developers understand messages?
- Do reviewers have enough evidence to triage?
- Is time from finding to first action reasonable?
- Number of legacy findings classified and assigned to owners.
- Are there excessive exceptions or bypass requests?
- Does the team want to keep using the workflow?
- Is configuration easy to maintain as repositories are added?

### Three Possible Decisions

| Decision | When Appropriate | Next Steps |
|---|---|---|
| Proceed | Mandatory requirements met, risks controlled, and success criteria satisfied | Pilot additional teams/repositories and roll out in phases |
| Extend / Adjust | Shows value but open questions remain unverified | Extend pilot purposefully, fix config, or add samples |
| Stop / Reconsider | Fails essential conditions or cost/risk is unacceptable | Document reasons, preserve evidence, and evaluate alternatives |

Do not extend a pilot indefinitely without new questions. Every extension must state the hypothesis to verify and exit conditions.

## 15. From Pilot to Broader Adoption

After a satisfactory pilot:

1. Standardize the validated profile and gate.
2. Create shared configuration templates while allowing language- or project-specific profiles.
3. Define how each repository establishes its baseline.
4. Keep the gate focused on New Code initially if the legacy backlog remains large.
5. Plan remediation of old findings by risk and change frequency.
6. Train owners and reviewers.
7. Expand across groups of repositories with similar characteristics.
8. Monitor runtime, false positives, exceptions, and adoption.
9. Periodically review rules, thresholds, and exclusions.
10. Maintain a rollback procedure if a policy causes unexpected disruption.

Pilot lessons must be turned into operational documentation: how to onboard a repository, triage, request exceptions, read reports, handle scanner errors, and update baselines.

## 16. Common Pitfalls When Selecting a Pilot

| Pitfall | Consequence | How to Avoid |
|---|---|---|
| Picking the easiest project | Fails to represent real legacy and risk | Pick a sample with legacy findings and realistic workflows |
| Picking the largest/riskiest system first | Scope too broad and hard to control | Partition by modules with clear owners and dependencies |
| No owner | Findings go untriaged or unaddressed | Make technical/business ownership mandatory |
| Not pinning commit and baseline | Results across runs are incomparable | Record SHA, config, and analysis metadata |
| Turning on blocking gate immediately | PRs get blocked by old debt or uncalibrated rules | Start report-only and phase in new-code gating |
| Judging by total finding count | Confuses noisy output with good tooling | Use a reference set and manual verification |
| Ignoring developer feedback | Tool may be accurate yet unused | Observe workflows and measure actionability |
| Ignoring operational cost | Pilot succeeds but rollout is unsustainable | Assess owners, licensing, infrastructure, and maintenance |
| No exit conditions | Pilot drags on without a decision | Lock criteria and timeline upfront |
| Scaling before fixing pilot issues | Repeats bad configs across many repos | Capture lessons and fix workflows before rollout |

## 17. Pilot Project/Module Charter Template

The following brief template can record the decision:

~~~text
PILOT NAME:
Repository / Module:
Business Owner:
Technical Owner:
Pilot Lead:

Purpose:
Questions to validate:

Representative characteristics:
- Language/framework:
- Architecture/dependencies:
- Legacy profile:
- Change frequency:
- Tests/coverage:
- CI environment:

Scope:
- Branches / PRs:
- Included modules/files:
- Exclusions and reasons:
- Analysis types:
- Baseline / New Code Definition:

Configuration:
- Scanner/version:
- Quality Profile:
- Quality Gate:
- Report destinations:

Success criteria:
- Compatibility:
- Finding quality:
- CI duration/reliability:
- Developer feedback:
- Governance/security:
- Operational cost:

Risks and mitigations:
Timeline and review dates:
Decision owners:
Exit decision: Proceed / Extend / Stop
~~~

This template helps others understand scope and reproduce the pilot. Values must be populated from real candidate data rather than guessed from a module name.

## 18. Pilot Selection Checklist

- [ ] Pilot goals and validation questions are clear.
- [ ] Candidate list exists with technical and ownership info.
- [ ] Candidate represents target languages, frameworks, and workflows.
- [ ] Sufficient legacy findings exist to test baseline and triage.
- [ ] Change frequency produces enough commits/PRs to observe.
- [ ] Business owner and technical owner are confirmed.
- [ ] Build, tests, and CI run repeatably or have a prep plan.
- [ ] Out-of-scope dependencies are documented.
- [ ] Business and security risks are controllable during the trial.
- [ ] Scorecard and hard requirements are agreed upfront.
- [ ] Baseline, commit SHA, scanner, and profile are recorded.
- [ ] Include/exclude scope and analysis types are defined.
- [ ] Success criteria are measurable and time-bound.
- [ ] Developers, reviewers, security, and platform owners know their responsibilities.
- [ ] Exception and finding-handling workflows exist.
- [ ] Plans exist for report-only, trial gating, and rollback.
- [ ] Decision path exists for Proceed, Extend, or Stop after the pilot.

## Conclusion

Selecting a pilot project or module is a critical first step when introducing Continuous Inspection into legacy code. The candidate must represent real technology and development practices, hold enough existing issues to test the baseline, change often enough to observe feedback, and have accountable owners to verify results.

Decisions should rest on criteria and evidence: representativeness, legacy state, change activity, build/test capability, ownership, risk, and operational cost. Once scope, baseline, goals, and roles are locked, the team can execute the pilot incrementally, measure both finding quality and developer experience, and decide whether to proceed, adjust, or stop. A well-chosen, well-run pilot builds a repeatable practice before expanding to other legacy projects.
