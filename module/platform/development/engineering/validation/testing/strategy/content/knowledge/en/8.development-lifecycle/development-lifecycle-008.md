# Integrating Testing Activities into the Definition of Done

Within the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), testing must be built into how a team defines when work is complete. If teams only test after development finishes or treat writing code as the completion milestone, defects are discovered late, repair costs climb, and release decisions lack evidence.

**Definition of Done (DoD)** is a shared agreement on the quality conditions a work item must satisfy before being considered complete. When testing activities are embedded in DoD, the team agrees upfront on required evidence, risk-appropriate check depth, defect handling, and role responsibilities. As a result, quality becomes part of daily development workflows.

This lesson presents how to construct a verifiable DoD, integrate testing by stage, manage exceptions, and maintain the agreement as the product evolves.

## 1. Understanding the Definition of Done

### 1.1. DoD Is a Shared Standard for Confirming Completion

DoD describes the minimum state an item must reach before the team can call it done. It is an agreement applied consistently to items within an agreed scope, though individual items may still require extra specific criteria.

For example, a DoD might require:

- Changes satisfy agreed acceptance criteria.
- Code review is complete and mandatory comments are resolved.
- Risk-appropriate tests have executed and results are recorded.
- No unresolved critical defects remain without a handling decision.
- Related documentation, configurations, and operational notes are updated.
- Changes integrate into the target branch or build without breaking mandatory checks.

A condition in DoD must be clear enough for two independent members to evaluate the same outcome identically. "Thoroughly tested" does not specify which tests to run, with what data, or what passes. "Unit tests for new rules and boundary cases ran and passed; integration tests for schema changes ran against the test database" is far more verifiable.

### 1.2. Distinguishing DoD from Acceptance Criteria and Definition of Ready

These concepts support one another yet serve distinct purposes:

| Concept | Question Answered | Example |
|---|---|---|
| Definition of Ready (DoR) | Is the item clear enough to begin? | Requirement has clear goals, acceptance criteria, data, and identified dependencies. |
| Acceptance Criteria | Which specific behaviors must hold for the item to meet needs? | When a discount code is expired, the system rejects it and shows an appropriate message. |
| Definition of Done (DoD) | What general standards must the item meet before being considered complete? | Relevant tests pass, review is complete, docs are updated, and no unresolved critical bugs remain. |

DoR focuses on starting conditions; acceptance criteria describe item-specific outcomes; DoD defines general quality standards at completion. Never use DoD to replace specific business acceptance criteria.

### 1.3. At What Levels Does DoD Apply?

Depending on organization, DoD can apply at multiple levels:

- **Work item or user story:** confirms a small change satisfies shared standards.
- **Increment or feature:** confirms multiple items work together as a usable product slice.
- **Release:** confirms release requirements, regression tests, operations, security, and remaining risks have been reviewed.

Higher levels can carry additional standards. For instance, a story might complete unit and integration tests, whereas a release also requires load testing, security checks, rollback plans, and risk sign-off. Completing a story does not automatically mean the entire product is ready to release.

## 2. Why Embed Testing into DoD?

If testing happens only at project end, teams accumulate unverified changes. When defects appear, isolating root causes becomes difficult because many components changed together.

Integrating testing into DoD yields the following benefits:

- **Early defect detection:** code authors verify behavior while changes are small and fresh.
- **Lower fix costs:** bugs are fixed close to creation before spreading into other components.
- **Consistent evidence:** every item meets baseline expectations for test results and reviews.
- **Clear accountability:** development, testing, operations, and product align on completion work.
- **Less end-of-cycle crunch:** testing and documentation updates happen continuously rather than in a separate phase after coding.
- **Informed release decisions:** the team knows clearly what is verified and what gaps remain.

DoD also eliminates differing definitions of "done." One person may consider merged code done; another only considers an item done when tests, reviews, and docs exist. A shared agreement removes most of that ambiguity.

## 3. Principles for Building a Verifiable DoD

### 3.1. Describe Conditions Using Observable Outcomes

Each item needs a concrete verification method. Prefer phrasing describing outcomes or evidence, for example:

| Vague Phrasing | Verifiable Phrasing |
|---|---|
| Tested. | Unit tests for changed logic and boundary cases ran; CI results are linked to the pull request. |
| Good quality. | Code review completed; no unresolved mandatory comments; mandatory lint and static analysis rules pass. |
| Bug-free. | No known critical defects in scope; remaining defects have severity, owner, and handling decisions. |
| Documented. | Affected user, API, or operational guides are updated and reviewed. |
| Ready to deploy. | Artifact is versioned, deployment config verified, and a suitable rollback plan exists. |

Do not write DoD as a list of slogans. If you cannot tell what evidence proves a condition is met, rewrite that condition.

### 3.2. Match Test Depth to Risk

Not every change needs the exact same test suite. DoD should set a baseline standard for all items plus incremental requirements by change type or risk level.

Examples:

- Pure algorithm changes need unit tests for rules and boundary values.
- Query or migration changes need database integration tests.
- API changes need contract, authentication, authorization, and compatibility checks.
- UI changes need key user behavior and supported-platform checks.
- Changes affecting performance or security need specialized testing before appropriate release gates.

A risk-based approach keeps DoD practical. A minor documentation fix does not need load testing, whereas a payment-flow change cannot rely on unit tests alone.

### 3.3. Define Pass Criteria and Failure Handling Clearly

DoD should specify what counts as passing, what happens on failure, and who can grant exceptions.

For example, conditions may require:

- All mandatory checks relevant to the change pass.
- Failed checks are triaged as product defects, test defects, or environment failures.
- Critical defects block completion until fixed or formally waived per process.
- Skipped or temporarily disabled test cases have a reason, owner, and review deadline.
- Pipeline status must never be turned green by silently bypassing mandatory checks.

If a test is flaky, investigate and explicitly track its status. One passing rerun does not automatically prove the prior failure was meaningless.

### 3.4. Keep DoD Concise, Stable, and Comprehensive Enough

DoD is a shared working agreement and must stay easy to read and apply routinely. Do not cram every feature-specific test detail into the shared list. Feature-specific requirements belong in acceptance criteria, test plans, or change-type checklists.

DoD should also not grow so long that the team treats it as rubber-stamp ticking. Each condition needs a clear quality rationale and an identifiable verifier.

## 4. Integrating Testing Across Development Stages

Testing works best when executed throughout a change's lifecycle. It can be structured across the following stages.

### 4.1. Before Development: Clarifying Requirements and Testability

During refinement or planning, the team must:

- Clarify goals, users, and acceptance criteria.
- Identify success cases, failure cases, boundary values, and state transitions.
- Spot data, integration, security, and performance risks.
- Identify dependencies, environments, and data to prepare.
- Agree on required test types and evidence for completion.

For instance, the story "user changes password" requires clarifying password policies, identity verification, invalidating old sessions, failed-attempt lockouts, notifications, and behavior when the email service is unavailable. Without clarity on these points, acceptance criteria and test plans lack foundation.

### 4.2. During Development: Testing Alongside Code Changes

Developers should perform checks close to where behavior is created:

- Write or update unit tests alongside new logic.
- Test components when modifying a unit with controlled dependencies.
- Update contract tests when modifying interfaces or schemas.
- Run formatting, linting, static analysis, and automated security checks.
- Create test data and verify migrations when altering data structures.

Writing tests alongside code enables fast fixes and clear assertion intent. Teams avoid discovering at sprint end that new behavior cannot be verified.

### 4.3. During Review and Integration: Validating Changes in Shared Context

Pull requests or merge requests should attach suitable evidence:

- Clear change goal and scope.
- Relevant automated test results.
- Code review and resolved feedback.
- API, schema, and dependency compatibility checks when applicable.
- Assessment of impact on data, configuration, security, and operations.
- Manual test instructions or supplementary evidence if needed.

CI pipelines can automatically run unit tests, linters, static analysis, contract tests, and selected integration tests. Slower checks can run on a schedule, in dedicated environments, or before release milestones. What matters is defining merge-blocking conditions clearly and never bypassing them arbitrarily.

### 4.4. Before Release: Verifying the Integrated Product

Once multiple changes are integrated, the team must confirm system-level risks:

- Regression tests for critical flows.
- End-to-end tests for representative user journeys.
- Performance, load, security, or resilience testing per requirements.
- Verification of configs, feature flags, migrations, and actual artifacts.
- Confirmation of monitoring, alerts, backups, and rollback plans.
- Review of open bugs and remaining risks.

These activities may belong to a release-level DoD rather than individual story DoDs. Teams must explicitly assign which level owns what so no gap forms between "stories are done" and "the release is ready."

### 4.5. Post-Deployment: Verifying and Learning from Operations

For high-risk changes, release DoD may require post-deployment verification:

- Health checks and smoke tests in the target environment.
- Monitoring logs, metrics, traces, and alerts.
- Checking error rates, latencies, and key business metrics.
- Confirming feature flags and traffic routing behave accurately.
- Having on-call coverage and clear rollback triggers.

Production outcomes supply additional real-world evidence. When defects appear, feed lessons into regression suites and consider updating DoD if a systemic gap is exposed.

## 5. Building a DoD Checklist with Testing Included

A sample checklist for development items may include the following categories. Use this as a starting point; tailor it to product architecture and risk.

### 5.1. Requirements and Behavior

- [ ] Item meets agreed acceptance criteria.
- [ ] Key success, failure, and boundary cases have been reviewed.
- [ ] Unintended behaviors and authorization rules are verified where relevant.
- [ ] No ambiguity remains that affects verifiable outcomes.

### 5.2. Source Code and Review

- [ ] Changed code is reviewed per team process.
- [ ] Mandatory review comments are resolved or have clear decisions.
- [ ] Mandatory lint, formatting, and static analysis rules pass.
- [ ] No secrets, sensitive data, or environment-specific configs are hardcoded in source code.

### 5.3. Testing and Evidence

- [ ] Unit tests covering new or modified logic have run.
- [ ] Component, integration, or contract tests are selected per affected boundaries.
- [ ] Risk-appropriate regression tests have run.
- [ ] Manual or exploratory tests are logged if needed.
- [ ] Passed, failed, skipped, and flaky results are clearly distinguished.
- [ ] Open defects have severity, owner, and handling decisions.
- [ ] Test evidence is linked to the work item or pull request.

### 5.4. Data, Configuration, and Documentation

- [ ] Migrations and data compatibility are tested when changes exist.
- [ ] Related configs, feature flags, and environment variables are verified.
- [ ] Affected API docs, user guides, or operational runbooks are updated.
- [ ] Test data contains no unnecessary sensitive information.

### 5.5. Integration and Release Readiness

- [ ] Changes integrate cleanly into the target branch or artifact per process.
- [ ] Mandatory CI checks pass.
- [ ] Remaining risks and unverified portions are documented.
- [ ] Deployment, monitoring, and rollback conditions are updated as needed.

Not every item needs every box above. A general DoD should separate mandatory baseline rules from triggers for extra requirements by change type.

## 6. Example DoDs by Work Item Type

A core DoD must stay stable, while teams can append checklists per work type. Examples below illustrate application.

| Item Type | Required Test Evidence | Additional Completion Conditions |
|---|---|---|
| Calculation logic change | Unit tests for rules, boundary values, and error cases. | Calculated results cross-checked with business examples; no critical assertions skipped. |
| API change | Contract and integration tests for request/response, error codes, and auth. | API documentation and consumer compatibility reviewed. |
| Schema or migration change | Integration tests with representative data, verifying upgrade and rollback if supported. | Migration rollout plan and data-error handling exist. |
| UI change | Checks for core behaviors, error states, and supported platforms. | Accessibility and responsiveness checked per product standards. |
| Security change | Permission, auth, sensitive data tests, and appropriate security analysis. | Critical security flaws resolved or handled via governance workflow. |
| Performance change | Benchmarks or load tests with agreed traffic, data, and thresholds. | Measurements, environment limits, and trends recorded. |
| Deployment config change | Verification of configs, health checks, startup, and rollback capability. | Artifacts and configs properly version-identified. |

### 6.1. Concrete Example: Story Changing Discount Rules

Suppose a team adds a rule disallowing expired discount codes. Acceptance criteria may include:

1. Valid codes apply when conditions are met.
2. Expired codes are rejected.
3. Expiration time is evaluated in the specified timezone.
4. The system displays a clear message without altering the total incorrectly.

The DoD applied to this story may require:

- Unit tests for timestamps before, exactly at, and after expiration.
- Integration tests confirming the API returns the expected business result.
- One representative UI test verifying the message renders accurately.
- Completed code review and passing CI.
- No open critical defects involving calculation or timing.
- Discount rule documentation updated if behavior changed.

Detailed timezone and boundary cases live in unit tests. Integration tests check the API boundary; UI checks confirm user-facing display. Each layer has a distinct purpose so the exact same dataset need not be repeated everywhere.

## 7. Roles and Responsibilities in Executing DoD

DoD is a team agreement, not QA's exclusive duty. Each role contributes evidence within its sphere of control.

| Role | Responsibility Related to DoD |
|---|---|
| Product owner / product representative | Clarifying needs, acceptance criteria, and behavioral criticality. |
| Developer | Designing testable changes, writing appropriate tests, fixing bugs, and updating technical docs. |
| QA / test engineer | Supporting risk analysis, designing tests, evaluating evidence, and highlighting gaps. |
| Tech lead | Setting technical standards, reviewing design, and resolving cross-component issues. |
| DevOps / SRE | Supporting CI, environments, configs, observability, and deploy/rollback readiness. |
| Whole team | Agreeing on DoD, adhering to it, reviewing exceptions, and improving based on data. |

QA can advise on and verify evidence quality, yet must never become solely responsible for "getting stories to meet DoD." Developers must own tests for their changes; the entire team owns completion standards.

## 8. Managing Exceptions and Unresolved Defects

In practice, a test case may fail to run due to environments, an unready integration, or a defect that cannot be fixed immediately. Teams need a transparent process to handle these without hollowing out DoD.

### 8.1. Classifying Causes

When a condition is unmet, identify whether it is:

- A product defect.
- A bug or wrong data in the test suite.
- An unavailable environment or dependent service.
- An unexecuted test due to time or access constraints.
- A condition inapplicable to the current change type.

Each cause requires different handling. For example, environment failures may require an operations ticket and retest; product defects need fixing or risk evaluation; an inapplicable check requires an agreed rationale.

### 8.2. Never Treat Skipped Checks as Passing

If a mandatory check did not run, its status must explicitly show skipped or unverified. Never mark it passed merely because the pipeline reported no failure.

An exception record should capture:

- The unmet DoD condition and rationale.
- Affected scope, version, and risks.
- Requester and authorized approver.
- Mitigations or alternative checks.
- Owner and completion deadline.
- Conditions to re-evaluate or revoke the exception.

### 8.3. Distinguishing Exceptions from DoD Changes

An exception is a temporary decision for one specific case. Changing DoD alters the shared agreement and requires whole-team review. Never issue recurring exceptions for the same issue; if a standard no longer fits or the process has a gap, formally improve DoD.

### 8.4. Defining Risk-Acceptance Authority

Who may accept risk depends on policy and impact severity. A developer must not bypass a mandatory security check simply to merge faster. Likewise, QA must not accept business risks beyond its authority.

For severe risks, escalate to authorized owners or governance groups, document the decision basis, and ensure stakeholders understand what remains unverified.

## 9. Automating DoD in CI/CD Workflows

Machine-checkable conditions should be automated for consistent results and reduced manual work.

For example, pipelines can run:

- Formatting, linting, and static analysis.
- Unit and component tests.
- Appropriate contract and integration tests.
- Dependency, secret, and vulnerability checks.
- Artifact builds and version metadata verification.
- Smoke or end-to-end tests for critical flows.

Pipeline results should be retained and linked to corresponding commits, pull requests, or artifacts. If an artifact changes after testing, determine which evidence must be re-run.

### 9.1. Distinguishing Blocking vs. Informational Checks

Not every check needs to block merges. Classify checks as:

- **Mandatory gate:** failure blocks integration or release unless properly waived by authority.
- **Warning check:** results provide visibility for team evaluation without automatic blocking.
- **Scheduled or milestone check:** runs in dedicated environments, pre-release, or post-deployment.

Classification must follow risk and test reliability. Flaky gates must be fixed to restore trust; never keep a gate that is routinely bypassed.

### 9.2. Avoiding Ceremonial Automation

A green pipeline does not prove every quality goal is met. Check whether tests verify actual behavior or just execute code lines; whether assertions are meaningful or merely check that a response exists; and whether environments represent real usage conditions.

Manual checks, exploratory testing, UX evaluation, risk-acceptance decisions, and business reviews may still be essential. Record their evidence within the same workflow.

## 10. Monitoring DoD Effectiveness

After adopting DoD, teams must evaluate whether standards improve quality and curb end-of-cycle crunch.

Signals to track:

- Percentage of completed items with complete test evidence.
- Defects caught before versus after integration.
- Production bugs linked to DoD gaps.
- Time from start to meeting DoD.
- Rate of flaky tests or bypassed gates.
- Number and age of open exceptions.
- Reopen rate due to missing tests or documentation.
- Pipeline duration and environment stability.

Never use these metrics to push test counts or mechanical checkbox ticking. The goal is spotting bottlenecks and gaps. For example, if many stories reopen due to missing integration tests, strengthen integration guidance and environments in the workflow.

## 11. Maintaining and Improving DoD

DoD must be reviewed as architecture, risk levels, tools, or product requirements evolve. Teams can inspect it in retrospectives, after incidents, or before major release phases.

When proposing changes:

1. State the observed problem or gap.
2. Provide evidence such as escaped defects, recurring exceptions, or wait times.
3. Define the new condition and how to verify it.
4. Evaluate implementation cost and velocity impact.
5. Agree on owners and adoption timing.
6. Update team documentation, pipelines, and related guides.
7. Monitor outcomes after applying the change.

Do not add a DoD rule for an isolated bug if it fails to meaningfully reduce risk. Conversely, a severe defect exposing a recurring gap justifies adding a mandatory gate or test.

## 12. Sample Definition of Done Integrating Testing

The template below can be adapted per project. Teams should agree on which items apply universally and which trigger only when change type or risk demands.

~~~text
DEFINITION OF DONE - WORK ITEM

Requirements and Behavior
- Acceptance criteria are met.
- Key failure cases and boundary values are reviewed.

Source Code and Review
- Code review is complete.
- Mandatory formatting, lint, and static analysis checks pass.

Testing
- Unit tests matching changes have run.
- Integration / contract / component tests ran where boundaries are affected.
- Risk-based regression testing is complete.
- Manual or exploratory testing is logged when needed.
- Failed, skipped, and flaky results are clearly triaged.
- Evidence is linked to the work item or pull request.

Data, Configuration, and Documentation
- Migrations and data are verified when modified.
- Related configurations and feature flags are verified.
- Affected documentation is updated.

Defects and Risks
- No unresolved critical defects remain without a handling decision.
- Exceptions have approver, scope, and expiration date.
- Remaining risks are logged and assigned to appropriate owners.

Integration / Release
- Mandatory CI passes.
- Target artifact or version is identified.
- Deployment, monitoring, and rollback conditions are updated as needed.
~~~

A shorter checklist can serve stories while an expanded one serves releases. What matters is that authors know what evidence to produce and reviewers can verify completion conditions.

## 13. Pre-Adoption Review Checklist for DoD

- [ ] DoD is agreed upon by the whole team and applied consistently.
- [ ] DoD is clearly distinguished from acceptance criteria and Definition of Ready.
- [ ] Every condition has an observable outcome or verifying evidence.
- [ ] Testing is selected based on change scope and risk.
- [ ] Testing responsibilities are shared across development, QA, and relevant roles.
- [ ] Automated checks integrate into CI/CD with clear gates.
- [ ] Manual and exploratory checks have a recording mechanism.
- [ ] Defects, skipped checks, and flaky tests are triaged transparently.
- [ ] Exceptions record approver, rationale, deadline, and remaining risk.
- [ ] Story-level DoD is separated from release-level completion conditions.
- [ ] Effectiveness metrics and a review cadence exist to improve DoD.

## Conclusion

Integrating testing into the Definition of Done lets teams clearly establish required quality evidence before calling work complete. An effective DoD expresses verifiable conditions, scales testing to risk, assigns clear responsibilities, defines failure and exception handling, and links results to CI/CD and release decisions. When the whole team owns this agreement and refines it using evidence, testing becomes a continuous part of development rather than work piled up at the end of the lifecycle.
