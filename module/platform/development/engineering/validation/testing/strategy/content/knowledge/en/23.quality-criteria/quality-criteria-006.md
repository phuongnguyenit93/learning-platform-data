# Designing Quality Gates with Clear Outcomes and Accountability

## 1. What Is a Quality Gate and What Problem Does It Solve?

A **quality gate** is a control point in the development or release lifecycle where the team evaluates evidence against defined criteria to produce an actionable outcome. A gate can decide whether a change is integrated, a build advances to the next stage, a service is deployed, or a release ships.

A good gate answers four questions:

1. **What is being evaluated?** Scope, version, risks, and required types of evidence.
2. **Which conditions determine the outcome?** Measurable criteria, thresholds, rules, and exceptions.
3. **What does the outcome mean?** Pass, fail, warning, blocked, or another status leading to what concrete action.
4. **Who is accountable?** Who maintains criteria, provides evidence, fixes failures, and holds decision authority.

In **VALIDATION_TESTING_STRATEGY**, quality gates turn quality goals into consistent decisions. Gates can govern code quality, functional testing, API contracts, security, performance, data, operability, and release readiness. A gate does not create quality by itself; it evaluates evidence and ensures critical issues are handled by the right people.

If criteria are vague like "tests must be good", outcomes depend on personal perception. If a gate only shows a green checkmark without stating scope and evidence, viewers may mistakenly assume the entire system is safe. Without an owner, a failed gate can sit idle with no one taking responsibility. Therefore, gate design must tie criteria, statuses, actions, and roles into one workflow.

## 2. Distinguishing Quality Gates from Tests, Checklists, and Approvals

These activities complement each other yet serve different purposes:

| Concept | Purpose | Example |
|---|---|---|
| Test / check | Execute a specific verification and produce a result | Run unit tests or dependency scan |
| Checklist | Remind executors to review necessary items | Check migration, rollback, and operational docs |
| Quality gate | Evaluate a set of criteria and decide whether transition is permitted | Block merge if mandatory tests fail |
| Approval | An authorized person reviews and consents to a decision | Release authority approves release |
| Quality review | Holistic assessment of quality, risk, and evidence | Pre-release readiness meeting |
| Policy | Mandate criteria or limits to comply with | Do not release with unresolved policy-critical vulnerabilities |

A gate can aggregate results from multiple tests, checklists, and approvals. However, someone clicking an approve button does not replace test evidence; likewise, all automated tests passing does not automatically mean the release meets every operational or compliance requirement.

Gates also differ from dashboards. Dashboards help observe trends and states; gates apply rules to produce outcomes and actions. A dashboard may show 85% coverage, whereas a gate must specify the scope of that 85%, what risks lie in the remaining 15%, and what conditions permit advancing.

## 3. Principles for Designing a Reliable Quality Gate

### 3.1. Tie to Risks and Quality Objectives

Include in a gate only criteria tied to risks or objectives requiring protection. A pull request gate might prioritize correctness, fast tests, critical security bugs, and code quality. A pre-release gate might add regression, performance, migrations, operational observability, rollback, and exceptions.

The same criteria set does not need to apply to every component. A shared library, a payment service, and an internal tool carry different impact levels. Criteria must match the product's risk, usage scope, and obligations.

### 3.2. Criteria Must Be Clear and Verifiable

Each criterion should specify:

- Subject under evaluation and applicable scope.
- Pass condition or concrete threshold.
- Evidence source and collection method.
- Evaluation timing and relevant version.
- Handling when data is missing or tools fail.
- Owner responsible for maintaining and explaining the criterion.

For example, "good performance" is not clear enough. A more concrete criterion could be: "Under agreed workload, p95 of the create-order endpoint does not exceed the target threshold, error rate stays within limits, and zero duplicate transactions occur." Actual thresholds must come from service requirements and approved baselines.

### 3.3. Outcomes Must Lead to Action

A gate should not output only a score. Each status must indicate the next action: proceed, fix defect, add evidence, wait for environment, request review, or request an exception. When a gate fails, notifications must help recipients identify which criterion failed and whom to contact.

### 3.4. Distinguish Product Defects from Process or Environment Errors

Test failures can stem from product defects, unstable tests, wrong data, unavailable environments, or broken runners. Gates must preserve inconclusive/blocked statuses when evidence is insufficient to conclude. Neither automatically convert environment errors into passes, nor blame every runner failure on product defects.

### 3.5. Traceable and Auditable

Store results with build ID, commit, configuration version, environment, timestamp, data source, and artifacts. If a gate is re-evaluated, retain prior run history to explain why the outcome changed. A release decision must trace back to the criteria and evidence used.

### 3.6. Clear Ownership and Authority

The criterion owner is not necessarily the person running tests. Evidence providers, defect fixers, and exception approvers may be distinct roles. Gates must make accountability explicit so everyone does not view results while no one owns resolution.

### 3.7. Automate What Can Be Automated

Objective, repeatable criteria such as unit tests, schema validation, vulnerability scans, or appropriate coverage thresholds can be automated. Assessments requiring judgment—such as risk acceptance, business fitness, or operational readiness—may require human review. Automate evidence collection and owner reminders even when final decisions require human approval.

## 4. Components of a Gate

A gate can be modeled using the following components:

| Component | Question to Answer | Example Content |
|---|---|---|
| Gate ID / name | Which gate is being evaluated? | PR Quality Gate, Release Readiness Gate |
| Trigger | When does the gate run? | Pull request created, build complete, before rollout |
| Scope | Which subjects are in scope? | Commit, service, artifact, release candidate |
| Criteria | Which conditions must be satisfied? | Mandatory tests pass, no unresolved critical findings |
| Threshold | What are the quantitative thresholds? | Minimum coverage per defined scope |
| Evidence | Where does evidence come from? | CI report, scan report, dashboard, checklist |
| Evaluation | What is the rule for combining results? | All hard criteria pass; advisory criteria recorded |
| Outcome | What is the gate outcome? | Pass, fail, warning, blocked, inconclusive |
| Action | What action does the outcome trigger? | Allow merge, block deploy, create remediation task |
| Owner | Who maintains and resolves? | Service owner, test lead, security owner |
| Approver | Who holds authority to grant exceptions? | Release authority or delegate |
| Expiry / review | When must it be reviewed again? | Quarterly or when risk changes |

A gate can contain multiple sub-criteria. Each sub-criterion needs its own status and evidence so viewers know precisely which part passed or failed.

## 5. Designing Criteria and Pass Thresholds

### 5.1. Start from Requirements and Risks

For each quality objective, identify the risks to mitigate. For example:

- Correctness: changes might break business rules or corrupt data.
- Compatibility: changes might break consumers or API contracts.
- Security: changes might introduce vulnerabilities, leak secrets, or escalate privileges.
- Performance: changes might increase latency, errors, or resource consumption.
- Reliability: changes might cause timeouts, bad retries, or loss of recoverability.
- Operations: services might lack metrics, alerts, runbooks, or recovery plans.

Then select evidence strong enough to verify the risk. Do not use an easily measured yet unrelated metric as a proxy for the goal. For instance, high code coverage does not prove authorization is right; high test count does not prove critical journeys are verified.

### 5.2. Define Quantitative Criteria

Quantitative criteria must specify:

- Metric and measurement unit.
- Calculation scope and denominator.
- Time window or number of runs.
- Pass, warning, and fail thresholds.
- Data source and how invalid data is excluded.
- Environment conditions and versions.

For example, with coverage, state which coverage: line, branch, requirement, or risk coverage; measured on changed code or the entire module; which tests count; which tool generates the report. Do not set a blanket threshold without considering code type and risk.

For performance, specify workload, duration, sample count, percentiles, error rate, and resource configuration. A passing p95 over a few requests in an idle environment does not represent target load.

### 5.3. Define Qualitative Criteria

Some criteria cannot be expressed as a single number. Structured choice questions with mandatory evidence can be used:

- Has the migration been reviewed with a tested recovery plan?
- Does the runbook state detection signs, handling steps, and contacts?
- Have changes affecting sensitive data undergone security/privacy review?
- Do exceptions have owners, rationale, and expiration dates?

Qualitative criteria still require observable conditions. "Reviewed" should specify reviewer, scope, date, and conclusion—not just ticking a checkbox without evidence.

### 5.4. Use Hard Gates and Advisory Gates

**Hard gates** are mandatory criteria; failure blocks transition unless a valid exception process is followed and approved by an authorized person. Examples: mandatory test failures or unresolved findings exceeding thresholds.

**Advisory gates** provide warnings or recommendations. Failure may not block immediately, yet impact and owner must be clearly surfaced. For instance, incomplete documentation that does not affect current operations might be advisory depending on policy.

Do not turn every criterion into a hard gate. Too many hard gates slow velocity, incentivize workarounds, and desensitize teams to warnings. Conversely, high-risk criteria should not be made merely advisory just to keep pipelines green.

### 5.5. Avoid Gaming Skewed Metrics

When a metric becomes a target, teams may optimize the number without improving quality. Examples:

- Inflating line coverage with assertions that do not verify behavior.
- Reducing finding counts by downgrading severity or excluding scans from scope.
- Meeting pipeline duration targets by dropping critical tests.
- Achieving pass rates via endless retries or quarantining failing tests.
- Closing checklists without artifacts.

To counter this, combine multiple forms of evidence, periodically review metric quality, and watch for side effects. Gate criteria must measure the true objective they represent.

## 6. Defining Statuses and Outcome Rules

A gate should use a consistent set of statuses. For example:

| Status | Meaning | Action |
|---|---|---|
| PASS | All hard criteria pass with valid evidence | Permit transition within gate scope |
| FAIL | One or more hard criteria fail | Block transition; create or link remediation work |
| WARNING | Advisory criterion unmet or risk needing attention | Allow continuation if policy permits; record owner and plan |
| BLOCKED | Unable to evaluate due to environment, permissions, data, or dependencies | Wait for condition fix; do not treat as pass |
| INCONCLUSIVE | Results exist but evidence is conflicting, missing, or unreliable | Add evidence or re-run |
| WAIVED | Authorized exception granted within defined scope and duration | Proceed under exception conditions; preserve original criterion status |
| NOT APPLICABLE | Criterion does not apply with reviewed rationale | Exclude from evaluation scope per rules |

Do not use WAIVED to overwrite a failed criterion's history into pass. Reports must preserve the original status, exception decision, approver, and applicability conditions.

### 6.1. Combination Rules

A simple rule set could be:

- If any hard criterion is FAIL, the gate is FAIL.
- If any condition cannot be evaluated, the gate is BLOCKED or INCONCLUSIVE depending on cause.
- If all hard criteria PASS but open advisory findings remain, the gate is WARNING.
- If all hard criteria PASS and no unresolved warnings exist, the gate is PASS.
- If an approved exception exists, the outcome must explicitly display WAIVED/conditional status per policy.

Precedence among statuses must be defined. For instance, do not display PASS if a mandatory criterion lacks evidence simply because all other criteria passed.

### 6.2. Outcomes Must Be Bounded by Scope

A gate only confirms its defined scope. A passing PR gate means PR gate criteria passed for that commit; it does not prove the whole release is ready. A passing release gate does not guarantee zero defects either; it indicates evidence and criteria were satisfied within the evaluated scope.

Every report must display subject, version, timestamp, and applied criteria. If the artifact changes after the gate ran, re-evaluate or run a fresh gate.

## 7. Where to Place Gates in the Development Lifecycle

### 7.1. Pull Request Gates

Objective is fast feedback before integrating changes. Typical criteria include:

- Build and required formatting/lint checks.
- Fast unit or component tests.
- Code quality checks scoped to changed code.
- Secret checks and critical vulnerabilities per policy.
- Mandatory code reviews and ownership rules.
- Schema or contract checks if interfaces change.

PR gates should prioritize speed and stability. Longer tests can run in post-integration or pre-release pipelines, provided rules ensure they execute before mandatory milestones.

### 7.2. Post-Integration Gates

After changes are integrated, verify code combinations and dependencies:

- Integration tests and contract verification.
- Risk-based regression suites.
- Migration or schema compatibility checks.
- Configuration and image checks.
- Testing of critical cross-service flows.

This gate must clearly identify service versions and environments. Results from a single isolated service do not automatically prove integrated combinations pass.

### 7.3. Pre-Release Gates

Pre-release gates aggregate technical, business, and operational evidence:

- Mandatory tests and critical defects.
- Residual risks and unrun tests.
- Security, privacy, and compliance within scope.
- Performance, scalability, and reliability.
- Migration, backup, rollback, or forward-fix.
- Monitoring, alerts, dashboards, and runbooks.
- Release notes, announcements, and on-call operational owners.
- Approved exceptions and expiration dates.

Do not let release gates rely on a single overall pass rate. Check critical conditions individually.

### 7.4. Post-Deployment Gates

Post-deploy, execute smoke tests, health checks, metric verification, and confirm critical journeys. When using canary rollouts, gates can evaluate:

- Error rate and latency.
- Successful transaction rate or key business metrics.
- Resource and dependency health.
- Incidents, alerts, and new errors.
- Conditions to continue rollout, pause, or roll back.

Post-deploy gates need clear observation windows and stop thresholds. A smoke test passing immediately after deploy does not replace observing behavior under real load.

## 8. Assigning Responsibilities and Decision Authority

### 8.1. Common Roles

| Role | Primary Responsibility in Quality Gates |
|---|---|
| Service owner | Accountable for service quality, technical risks, and remediation plans |
| Developer / change owner | Delivers changes, tests, explains failures, and fixes in-scope issues |
| Test lead / QA owner | Designs test scope, test criteria, evidence quality, and reporting |
| Platform / CI owner | Maintains runners, pipelines, environments, and gate enforcement |
| Security owner | Defines and evaluates security criteria, handles findings and authorized exceptions |
| Product / business owner | Confirms business requirements, user impact, and business acceptance |
| Operations / SRE owner | Evaluates operability, monitoring, capacity, incident response, and rollback |
| Release authority | Makes release decisions within delegated authority |
| Gate owner | Maintains gate definitions, policy versions, thresholds, and handling workflows |

One person may hold multiple roles on small teams, yet it must be clear which role is being exercised and what authority is delegated. Pipeline runners do not implicitly hold authority to waive security criteria or accept release risk.

### 8.2. Distinguishing Criterion Owner from Action Owner

For example, the security owner may own severity policies and vulnerability thresholds; developers own fixing findings in the service; the service owner is accountable for ensuring findings are resolved; the release authority decides exceptions if policy permits.

When a gate is BLOCKED by environment issues, the platform owner fixes infrastructure; the test lead identifies affected tests; the service owner assesses risk; the release authority decides if release is still needed. This separation prevents responsibility from bouncing around.

### 8.3. Illustrative RACI Matrix

RACI stands for Responsible (executes), Accountable (ultimately accountable), Consulted, and Informed.

| Activity | Service owner | Test lead | Platform/CI | Security | Product/Business | Release authority |
|---|---|---|---|---|---|---|
| Define service gate scope | A | R | C | C | C | I |
| Maintain tests and evidence | C | A/R | C | C | I | I |
| Maintain runners and pipeline execution | C | C | A/R | I | I | I |
| Define security policy | C | C | I | A/R | I | I |
| Fix product defects | A | C | C | C | I | I |
| Assess business impact | C | C | I | C | A/R | I |
| Approve release exceptions | C | C | I | C* | C* | A/R* |
| Publish gate results | A | R | R | C | I | I |

RACI must be adapted to real organizational structures and policies. The asterisk (*) reminds that security, privacy, safety, or compliance exceptions may require separate approval from specialist authorities; release authorities cannot unilaterally waive those obligations.

## 9. Handling Failed Gates

### 9.1. Notifications Must Be Informative

A gate failure notification should include:

- Gate ID, build/commit, and timestamp.
- Failed criterion along with threshold or expected result.
- Actual value and evidence source.
- Impact scope and associated risk.
- Remediation owner and contact info.
- Next actions and rerun conditions.

A notification reading "Quality gate failed" without report links or owners does not help the team remediate.

### 9.2. Triage Root Causes

Identify which category the failure belongs to:

- Product defect or regression.
- Bad test, flaky test, or unsuitable assertion.
- Invalid data or environment.
- Runner, pipeline, or tool error.
- Missing evidence or unclear criterion.
- Policy or mandatory requirement violation.

If root cause is undetermined, use INCONCLUSIVE or BLOCKED per convention. Do not blame the product based solely on a single failure alert.

### 9.3. Remediate and Re-evaluate

Owners resolve root causes, update evidence, and rerun the gate on the appropriate artifact. If code or configuration changes, old results must be checked for validity. Do not simply rerun until green without explaining the initial failure; retries can identify flaky tests yet history must be retained.

### 9.4. No Unauthorized Bypassing of Gates

Only authorized roles may approve exceptions. Editing pipeline configurations to skip checks, alter severities, or delete tests to pass a gate must be treated as a policy change requiring review. Every exception must save rationale, approver, scope, deadline, and mitigation measures.

## 10. Controlled Exceptions and Waivers

Cases arise where a gate cannot pass on time due to external dependencies, environments, or an assessed risk. If policy allows exceptions, require at minimum:

1. Specific gate and criterion waived.
2. Applicable release candidate or change.
3. Rationale and evidence for why it cannot be met.
4. Residual risk, impact, and exposure scope.
5. Mitigation measures and rollout limits.
6. Owner responsible for tracking.
7. Authorized approver.
8. Expiration date and follow-up completion work.
9. Stop, rollback, or incident-trigger conditions.

Requirements prohibited from waiving by law, contract, or mandatory policy cannot be waived. Do not use waivers to turn failed status into pass; reports must keep both original results and exception decisions.

Waivers should auto-expire or require re-review on new builds, scope changes, related incidents, or elapsed approval duration. Repeated exceptions signal that criteria, capabilities, or processes need improvement.

## 11. Examples of Quality Gate Design by Stage

### 11.1. Pull Request Gate

**Objective:** prevent changes with obvious bugs or basic policy violations from entering the main branch.

| Criterion | Type | Evidence | Failure Outcome |
|---|---|---|---|
| Build and lint succeed | Hard | CI job report | Block merge |
| Mandatory unit/component tests pass | Hard | Per-commit test report | Block merge, assign change owner |
| No secrets detected | Hard | Secret scan report | Block merge, handle secret per workflow |
| Relevant contract tests pass | Hard when API changes | Contract verification | Block merge or require compatibility |
| Code review per ownership complete | Hard | Review record | Wait for designated reviewer |
| Long tests run on schedule | Advisory on PR | Scheduled pipeline link | Record status and ensure completion before release |

This gate does not claim the release is ready; it only confirms integration conditions for the change.

### 11.2. Integration Build Gate

**Objective:** confirm components work together at selected versions.

- Critical integration tests pass.
- Contracts between providers and consumers are compatible.
- Migrations run on representative data.
- No unresolved critical regressions exist.
- Configuration and dependencies are defined.
- Evidence links to build and environment ID.

If the environment is unavailable, the outcome must be BLOCKED; the gate cannot PASS merely because no tests reported failure.

### 11.3. Pre-Release Gate

**Objective:** confirm the release candidate meets quality, risk, and operational requirements.

| Group | Example Criteria | Primary Owner |
|---|---|---|
| Functional | Mandatory tests and critical journeys pass | Test lead / service owner |
| Compatibility | Contracts and migrations pass or have approved transition plan | Service owner |
| Security | Findings above threshold resolved or under specialist exception process | Security owner |
| Performance | Target workload and SLOs confirmed | Performance / SRE owner |
| Operations | Dashboards, alerts, runbooks, and on-call ready | Operations / SRE owner |
| Recovery | Appropriate rollback/forward-fix and backups verified | Service / Operations owner |
| Residual risk | Test gaps and exceptions have owners, deadlines, and approvers | Service owner / release authority |

### 11.4. Post-Deployment Gate

**Objective:** decide whether to continue rollout or stop.

- Health checks and smoke tests pass.
- Error rate, latency, and saturation are within thresholds.
- Key business metrics show no abnormal drops.
- No incidents or alerts exceed thresholds.
- Canary window has sufficient data per plan.

If any stop criterion triggers, pause rollout or roll back per runbook. On-call operators must know who holds authority to resume rollout after handling.

## 12. Quality Gate Specification Template

The example below illustrates how gates and responsibilities are stored. Thresholds are sample values; projects must substitute agreed criteria.

~~~yaml
quality_gate:
  id: RELEASE-READINESS-01
  name: "Release readiness gate"
  trigger: "release-candidate-created"
  scope:
    artifact: "service release candidate"
    require_build_identity: true

  owners:
    gate_owner: "quality engineering"
    service_owner: "service team"
    evidence_owner: "test lead"
    platform_owner: "ci platform"
    security_owner: "security team"
    approver: "release authority"

  criteria:
    - id: REGRESSION-CORE
      description: "Core regression suite"
      type: hard
      expected: "all mandatory tests passed"
      evidence: "regression-report"
      owner: "test lead"

    - id: SECURITY-CRITICAL
      description: "Critical security findings"
      type: hard
      expected: "no unresolved critical finding"
      evidence: "security-scan-report"
      owner: "security team"

    - id: OPERATIONS-READY
      description: "Monitoring and runbook readiness"
      type: hard
      expected: "dashboard, alerts and runbook reviewed"
      evidence: "operations-readiness-record"
      owner: "operations team"

    - id: DOCUMENTATION
      description: "Release notes completeness"
      type: advisory
      expected: "release notes reviewed"
      evidence: "release-notes-review"
      owner: "product team"

  outcomes:
    pass: "all hard criteria pass"
    fail: "one or more hard criteria fail"
    blocked: "required evidence cannot be collected"
    warning: "hard criteria pass with advisory items open"

  exception:
    requires_approver: true
    requires_owner: true
    requires_expiry: true
    preserve_original_status: true
~~~

Actual formats depend on CI systems or policy management tools. Crucially, every criterion has an ID, type, expected result, evidence source, and owner; aggregated outcomes follow clear rules.

## 13. Gate Outcome Notification Template

A useful notification can follow this structure:

~~~text
QUALITY GATE: RELEASE-READINESS-01
SUBJECT: service-api / release-4.8.0-rc2
BUILD: build-1842
EVALUATED_AT: 2027-01-18T09:30:00Z
RESULT: BLOCKED

PASSED:
- REGRESSION-CORE: 184/184 mandatory tests passed
- SECURITY-CRITICAL: no unresolved critical findings

NOT READY:
- OPERATIONS-READY: runbook review evidence missing

OWNER:
- Operations owner: operations-team

NEXT ACTION:
- Attach reviewed runbook and on-call confirmation
- Re-evaluate this gate against build-1842

DECISION:
- Deployment is blocked until the hard criterion is satisfied
~~~

Notifications should point to artifacts and remediation tasks in official systems. Do not include secrets, personal data, or sensitive vulnerability details in broad notification channels.

## 14. Governing and Improving Quality Gates

### 14.1. Versioning Policies

Store gate definitions in a repository or system with change history. Every change to thresholds, scope, statuses, or approvers requires review and rationale. Reports must indicate which policy version was used for evaluation.

### 14.2. Periodic Reviews

Review when:

- Incidents occur or defects escape past a gate.
- Product changes architecture, data, or risk levels.
- Blocked, flaky, or waiver rates rise.
- Pipelines become too slow or generate many false positives.
- Security, legal, or quality policies change.
- Owners or team structures change.

### 14.3. Tracking Effectiveness

Useful metrics include:

- Gate pass/fail/blocked rates by gate type.
- Time from gate failure to owner pickup.
- Wait time and total gate duration.
- False positive and inconclusive rates.
- Count and age of waivers.
- Escaped defects and their severity.
- Rate of recurring findings or flaky tests.
- Proportion of criteria with valid evidence and owners.

Do not use high pass rate as the sole target. If gates always pass yet critical incidents still happen, review criteria, scope, and evidence quality. If gates fail frequently due to environments, improve infrastructure rather than arbitrarily lowering criteria.

### 14.4. Retiring Outdated Criteria

A gate can accumulate old, duplicate, or irrelevant checks. Each criterion should have a clear owner and objective. Before removing one, assess the risk it protected against and confirm whether replacement controls exist.

### 14.5. Testing the Gate Itself

Gates are also components that need testing. Confirm:

- Hard failures genuinely block actions.
- Warnings display without wrongly blocking per policy.
- Missing evidence yields BLOCKED/INCONCLUSIVE instead of PASS.
- Waivers work only for authorized people within exact scope.
- Waivers expire or invalidate under proper conditions.
- Outcomes link to the exact build, commit, and policy version.
- Artifacts and histories remain retrievable.
- Notifications reach the right owners without exposing sensitive data.

## 15. Common Mistakes

- **Vague criteria:** everyone interprets "good enough" differently.
- **No evidence source:** gates rely on untraceable checkboxes or verbal confirmations.
- **No owner:** findings go unfixed and criteria go unmaintained.
- **One gate for all phases:** PRs blocked by unneeded long tests, or releases lacking operational checks.
- **All criteria are hard:** rigid pipelines push teams to bypass them and ignore warnings.
- **All criteria are advisory:** serious risks go uncontrolled.
- **Using one metric as a proxy for quality:** coverage or pass rate does not prove all critical behaviors.
- **Lacking blocked/inconclusive statuses:** broken environments get mistaken for passing or failing products.
- **Retrying until pass:** masks flaky tests and erases failure history.
- **Indefinite waivers:** exceptions become the default state.
- **Not enforcing waiver permissions:** unauthorized people can bypass policies.
- **Not versioning gates:** unable to explain which criteria applied to older releases.
- **Not testing the gate itself:** misconfiguration can allow deploys despite hard check failures.
- **Ignoring side effects:** gates increase wait time without improving risk detection.

## 16. Quality Gate Design and Operations Checklist

### During Design

- [ ] Quality objectives and risks are clearly stated.
- [ ] Trigger, scope, and artifacts are defined.
- [ ] Each criterion has pass conditions, thresholds, and evidence sources.
- [ ] Hard criteria and advisory criteria are separated.
- [ ] PASS, FAIL, WARNING, BLOCKED, INCONCLUSIVE, WAIVED, and NOT APPLICABLE have clear meanings.
- [ ] Outcome combination rules forbid missing evidence from becoming PASS.
- [ ] Gate has an owner and an exception approval authority.
- [ ] Criteria match the phase and risk level.

### During Implementation

- [ ] Gate ties to exact commit, build, environment, and policy version.
- [ ] Evidence is saved and retrievable.
- [ ] Notifications state failed criterion, actual value, owner, and action.
- [ ] Hard failures block the intended controlled actions.
- [ ] Warnings and blocked statuses are handled per policy.
- [ ] Waiver permissions are restricted and audited.
- [ ] Sensitive data is protected in reports and notifications.

### During Operations and Improvement

- [ ] Findings have owners and clear deadlines.
- [ ] Waivers have rationale, approver, and expiration date.
- [ ] Gates are reviewed when risks or architecture change.
- [ ] False positives, flakiness, blocks, duration, and escaped defects are tracked.
- [ ] Old criteria are reviewed before removal.
- [ ] Gates are tested to confirm blocking and exception behaviors.

## Conclusion

Effective quality gates combine measurable criteria, traceable evidence, actionable statuses, and clear accountability. Designing gates by risk and lifecycle stage enables fast feedback at pull requests, verifies integration post-build, assesses readiness pre-release, and controls rollouts post-deployment. When hard gates, advisories, blocked statuses, and waivers are distinguished; owners and decision authorities are published; policies are versioned; and gates themselves are tested, quality decisions become consistent and explainable.
