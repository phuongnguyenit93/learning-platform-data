# Why No Single Coverage Threshold Fits Every Project

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate continuous code quality inspection into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics such as coverage, duplication, and complexity. Coverage is frequently used as a quality gate condition, yet applying the same threshold to every project easily leads to inaccurate decisions.

No single coverage percentage fits every codebase because projects differ in business risk, architecture, language, testability, code type, and cost of change. A payment processing service, a shared library, a UI application, and a data transformation tool can require different controls. Even within the same project, new code on an authentication flow may require stricter testing than a low-risk UI component.

Coverage is a signal showing which code was executed by a test suite. It does not directly measure assertion correctness, test data quality, or defect-detection power. Therefore, teams need to choose thresholds based on risk and evidence, define measurement scope clearly, combine different test types, and calibrate using operational data.

## 1. Coverage Measures Execution Scope, Not Total Test Quality

Coverage indicates what portion of eligible code was executed during test runs. Depending on the tool, the metric may be measured by line, statement, branch, or condition.

Common forms include:

- **Line coverage:** percentage of executable lines run at least once.
- **Statement coverage:** percentage of executable statements run.
- **Branch coverage:** percentage of control branches executed, such as both true and false branches of a condition.
- **Condition coverage:** extent to which logical conditions take outcomes measured according to the tool's methodology.

Illustrative formula for line coverage:

\[
\text{Line Coverage} =
\frac{\text{Executed executable lines}}
{\text{Total executable lines}}
\times 100\%
\]

If a module has 200 executable lines and tests run through 160 lines, line coverage is 80%.

The 80% figure only describes the scope of code lines executed under that measurement method. It does not tell whether tests checked the expected results. A test can call a function and run through many lines without any meaningful assertion. Coverage rises even though the test does not protect behavior.

For example, the following test executes the function without verifying the result:

~~~javascript
test("calculates refund", () => {
  calculateRefund(100, 20);
});
~~~

A test with a clear assertion provides better evidence:

~~~javascript
test("calculates refund after previous refunds", () => {
  expect(calculateRefund(100, 20)).toBe(80);
});
~~~

This is still a simple example. For business logic, you also need to check invalid inputs, boundary values, dependency errors, and different states.

Coverage should therefore be viewed as one metric within a system of quality evidence, not a composite score for product quality.

## 2. Project Risk Determines the Needed Level of Control

An appropriate threshold must reflect the consequences if the code has a bug and the likelihood of that bug occurring in production.

Consider these factors:

- **Business impact:** could a defect cause financial loss, corrupted data, data leaks, service outages, or only minor inconvenience?
- **Exposure:** does the component accept input from users, public APIs, or external systems?
- **Flow criticality:** does the code handle authentication, authorization, payments, personal data, or critical business decisions?
- **Recoverability:** if a defect occurs, can the system easily detect, roll back, or recover?
- **Blast radius / dependency:** do many services or applications share this component?
- **Change frequency:** is the code frequently edited, extended, or integrated with other components?

A bug in a refund calculation function can directly impact financial data. A bug in an internal text formatting utility may have a smaller blast radius. Thus, the team has good reason to demand different testing evidence for the two areas.

### 2.1. Examples of differing risk levels

| Component type | Common risks | Testing focus |
|---|---|---|
| Authentication and authorization | Unauthorized access, data leaks | Valid/invalid permissions, roles, session states, and denied cases |
| Payments and refunds | Wrong amounts, duplicate transaction processing, inconsistency | Boundary values, rounding, retries, timeouts, idempotency, and reconciliation |
| Shared libraries | Bugs propagate across many services | API contracts, backward compatibility, diverse inputs, and regressions |
| Standard business APIs | Wrong status or returned data | Happy paths, validation errors, missing data, and dependency failures |
| User interfaces | Incorrect rendering, broken interactions | UI state, navigation, accessibility, and user flows |
| Low-risk internal tools | Incorrect output within limited scope | Core flows, boundary data, and essential error handling |

The table only suggests focus areas. You cannot conclude a component type is always low or high risk without knowing how it is implemented and used in practice.

### 2.2. Risk must be assessed by flow, not only by repository

A single repository can contain multiple components of varying criticality. Setting one blanket threshold for the whole repository can let a high-risk directory hide behind many lines of low-risk code with high coverage.

For example, UI code might account for most lines and have high coverage, while the permission-checking module has low coverage. The overall project percentage may still hit the target while the most critical area remains undertested.

When needed, split measurement scope by module, package, service, or ownership area. Each scope should have an accountable owner, calculation method, and suitable criteria. Splitting should have a clear rationale to avoid creating too many hard-to-manage gates.

## 3. Architecture and Language Change Coverage Measurability

Not all code can be measured or tested the same way.

A project may include:

- Backend services with business logic and data access.
- Frontend with components, state, and browser interactions.
- Mobile apps with application lifecycles and device dependencies.
- Data pipelines with batch, stream, and large-scale data processing.
- Infrastructure as Code or deployment configurations.
- Code auto-generated from schemas, compilers, or build tools.
- Native libraries, hardware-integration code, or environment-dependent components.

Languages and coverage tools may support different metric types. Some projects measure line and branch coverage well; others can only measure part of the code or require specialized tools. Some configuration files have no concept of executable lines like application code.

Therefore, before setting thresholds, determine which metrics are actually supported and meaningful for each part of the system.

### 3.1. Generated code and out-of-scope code

Auto-generated code can span many lines while rarely being edited directly by developers. Third-party libraries are also outside the project's testing control. Teams can exclude these parts from coverage scope if there is a rationale and consistent configuration.

However, overly broad exclusions can artificially inflate coverage percentages while skipping important code. For instance, excluding an entire service directory just because it contains some generated code renders the metric meaningless.

Each exclusion should specify:

- Specific file paths or patterns.
- Reason for exclusion.
- Owner of the configuration.
- Scope of impact.
- Review date or condition if needed.

Do not use exclusions as a way to hit thresholds when tests are insufficient.

### 3.2. Hard-to-test code

Some code depends on time, network, filesystem, devices, external systems, or global state. Testing it may require test doubles, fakes, mocks, integration environments, or specialized hardware.

If coverage is low because the design is hard to test, this may signal coupling or unclear component boundaries. Rather than simply lowering the threshold, consider:

- Can business logic be separated from I/O?
- Can dependencies be injected via interfaces or parameters?
- Can fakes or test containers be used for stable testing?
- Can contracts be tested at service boundaries?
- Can errors and timeouts be simulated repeatably?

Not every piece of code needs an isolated unit test. Some parts are better suited for integration tests, contract tests, or testing in realistic environments.

## 4. Coverage Type and Test Type Must Match Risk

High line coverage does not guarantee all important branches were tested. A function can execute every line while only following the happy path.

Example:

~~~typescript
function authorize(user: User, resource: Resource): boolean {
  if (!user.active) return false;
  if (!user.roles.includes("admin") && resource.ownerId !== user.id) {
    return false;
  }
  return true;
}
~~~

A test checking only a valid user might execute the branch returning true. Cases where the user is inactive, lacks the role, or is not the owner still need testing.

For multi-condition logic, branch coverage or condition coverage can add visibility. Still, even when every branch executes, tests need assertions to verify behavior.

### 4.1. Combining testing levels

| Test type | Goal | Best suited for |
|---|---|---|
| Unit test | Test small logic and input cases | Calculation functions, business rules, conditions |
| Integration test | Test interactions between components | Databases, queues, caches, service adapters |
| Contract test | Test agreements between systems | APIs, event schemas, service consumers/providers |
| End-to-end test | Test user or business flows across systems | Login, checkout, payment flows |
| Property-based test | Test wide inputs against invariant properties | Parsers, math operations, data structure processing |
| Mutation testing | Evaluate whether tests catch injected faults in code | Critical logic needing assessment of assertion strength |

Not every test type contributes directly to the same coverage report. Understand which tests feed into recorded coverage and whether data is merged properly.

### 4.2. Coverage does not replace assertion quality

Two test suites can have identical coverage yet vastly different strength. One might only check that a function throws no exception; the other verifies return values, persisted data, and proper side effects. Coverage percentages do not capture that difference.

You can additionally assess:

- Do tests have assertions verifying business outcomes?
- Are boundary cases and invalid inputs tested?
- Are dependency errors tested?
- Do tests actually fail when behavior is broken deliberately?
- Are there flaky or order-dependent tests?
- Are there many duplicate tests adding little extra evidence?

Mutation testing can help evaluate whether tests catch deliberate faulty mutations in code. It adds evidence of test quality, though it carries execution cost and is not mandatory for every project.

## 5. Codebase Scale and Quality History Affect Thresholds

A greenfield project may not have much code yet and can easily build strong coverage from the start. A long-lived system may hold old components, tight coupling, and missing tests. Forcing the entire codebase to hit a high threshold immediately can create massive work and slow changes without targeting real risk.

Teams should distinguish:

- **Overall coverage:** coverage across all code in the measured scope.
- **New Code coverage:** coverage of code identified as new relative to the baseline.
- **Module coverage:** coverage of a specific component or area.
- **Critical flow coverage:** testing evidence for key business behaviors that must be protected.

A commonly useful approach is to preserve the current baseline and raise quality incrementally while requiring new changes to meet clear criteria. This avoids adding technical debt and gives the team measurable progress.

### 5.1. Using New Code to control new changes

New Code is the scope of code treated as new according to a reference point configured by the platform or team. The reference point can be a target branch, release version, commit, or time window, depending on the tool.

A quality gate can set coverage conditions for New Code. Then:

- PRs are accountable for testing new or modified logic.
- Overall codebase quality continues to be tracked as a baseline.
- Legacy technical debt is addressed through a separate plan.
- The team must keep the New Code definition consistent for comparisons.

If the baseline is changed arbitrarily, New Code coverage can fluctuate even without test changes. When comparing across PRs, verify the measurement scope and reference point.

### 5.2. Improving the baseline in phases

For legacy codebases, a data-driven roadmap can be set:

1. Measure current coverage and verify report quality.
2. Identify high-risk or frequently changed modules.
3. Add tests for critical flows first.
4. Require New Code to meet agreed-upon criteria.
5. Gradually raise coverage in existing modules per plan.
6. Review exclusions and unmeasurable areas.
7. Monitor both coverage and test stability.

The roadmap does not have to raise percentages at the same pace for every module. A critical component may warrant priority over a low-risk one.

## 6. Coverage Thresholds Must Reflect Scope and Denominator

A percentage without a clear scope is easily misinterpreted. 85% coverage on 20 lines of code differs from 85% on 20,000 lines. The same percentage can also conceal untested areas.

When reading or setting thresholds, know:

- Is the numerator executed lines, statements, branches, or conditions?
- Which elements make up the denominator?
- Are generated code or out-of-scope files excluded?
- Is coverage computed over the whole project, module, PR, or New Code?
- Was the report generated from the exact commit?
- Can the tool measure the languages and file types in use?

### 6.1. Do not use a simple arithmetic average for project-wide coverage

Suppose there are two modules:

| Module | Executed lines | Eligible lines | Coverage |
|---|---:|---:|---:|
| A | 90 | 100 | 90% |
| B | 100 | 1,000 | 10% |

The simple average of the two percentages is 50%. Yet the line-weighted overall coverage is:

\[
\frac{90 + 100}{100 + 1000} \times 100\%
\approx 17.27\%
\]

The two calculations answer two different questions. Simple average weights each module equally; aggregated line coverage weights each eligible line equally. For risk assessment, neither alone is enough: you need to know which module matters more and where the unexecuted code lies.

Do not use a single aggregated number to hide high-risk modules. Inspect metrics by module or critical area when needed.

### 6.2. A high percentage does not mean low risk

95% coverage can still miss the 5% of code inside refund handling, permission checks, or error recovery branches. 70% coverage might focus well on critical logic while leaving low-risk mappers or adapters unexecuted.

That does not mean 70% is always better than 95%. It shows that percentages must be read alongside uncovered locations, business impact, and the types of tests run.

## 7. Why Applying One Threshold to Every Project Backfires

A uniform threshold looks easy to manage but can create several problems:

### 7.1. Threshold too high relative to baseline

If a codebase has low coverage and a hard-to-test design, demanding that the entire project immediately hit a very high level can lead to:

- Large volumes of catch-up tests without risk prioritization.
- Rushed refactoring just to boost percentages.
- Weak tests written merely to execute lines of code.
- Developers trying to exclude code from scope.
- PRs blocked by legacy technical debt unrelated to new changes.

The solution is to establish a baseline, focus on New Code, and plan improvements in high-risk areas.

### 7.2. Threshold too low for critical flows

If every module uses a low threshold just to be easy to reach, critical components may lack sufficient testing evidence. An authentication or financial calculation module needs tests for error branches, boundary data, and access permissions, even if overall project coverage meets the threshold.

Teams need separate conditions for high-impact flows and verification of critical branches.

### 7.3. Chasing percentages

When coverage becomes the sole target, teams may optimize the metric instead of quality:

- Adding tests with no assertions.
- Testing easy-to-reach lines while skipping risky logic.
- Excluding low-coverage files.
- Splitting functions just to alter tool calculation.
- Skipping flaky tests or running only part of the suite.

To curb this behavior, combine coverage with test quality, review, regressions, defect trends, and other quality conditions.

### 7.4. Hard to compare across projects

Projects with different languages, tools, and structures can measure coverage differently. Equal percentages do not necessarily mean the same thing. If a dashboard ranks projects solely by coverage, the results can encourage flawed comparisons.

When reporting at the organization level, state the metric definition, scope, tool, and target for each project group. Trends can be compared within the same project or among groups sharing compatible definitions.

## 8. How to Build Thresholds Based on Risk and Evidence

A threshold-setting process can follow these steps.

### Step 1: Define the measurement scope

Clearly choose line, statement, branch, or condition coverage; specify project, module, PR, or New Code. Verify source paths, exclusions, and report import setup.

### Step 2: Assess risk

Identify critical business flows, sensitive data, exposure levels, and defect impact. Do not use coverage percentages as a substitute for risk assessment.

### Step 3: Measure the real baseline

Run tests and collect coverage on a stable revision. Verify reports come from the right commit and the denominator reflects the right scope. If data is missing, fix the pipeline before choosing thresholds.

### Step 4: Determine required evidence

Choose suitable test types: unit, integration, contract, or end-to-end. Identify branches, conditions, and boundary cases that must be tested. For critical logic, you may require assertions, reviews, or additional testing beyond coverage.

### Step 5: Pick feasible thresholds

Pick thresholds based on baseline, risk, and test maintainability. Different thresholds can be used by module or project type if definitions and owners are clear.

### Step 6: Apply to New Code first

Set conditions on new code to prevent quality regression. Once stable, plan a roadmap to raise the baseline in legacy areas.

### Step 7: Monitor and adjust

Monitor gate failures, fix times, recurring issues, flaky tests, and post-release defects. Adjust when there is evidence of changes in architecture, risk, or measurement.

## 9. Examples of Coverage Policies by Component Type

The values below only illustrate how a team might design policies; they are not universal standards or default recommendations for every project.

| Hypothetical component | Priority scope | How conditions are set |
|---|---|---|
| Payment service | New Code and billing calculation logic | Set coverage threshold for new code; require branch tests for calculations, rounding, retries, and dependency errors |
| Authentication service | Auth and permission modules | Track branch coverage alongside tests for valid, invalid, expired session, and denied access |
| Shared library | Public APIs and core modules | Require contract tests, boundary inputs, compatibility, and regression tests |
| UI application | Components and key user flows | Combine component tests, integration tests, and end-to-end tests for core journeys |
| Internal tool | Core logic and data flows | Choose threshold matching baseline; prioritize tests for bad inputs and recoverable errors |

Do not use these examples to rank projects. The goal is to show that thresholds and evidence types should align with component responsibilities.

### 9.1. Example quality gate for New Code

A team can describe the policy conceptually:

~~~yaml
quality_gate:
  scope: new_code
  coverage:
    metric: line_coverage
    minimum: 80
    required_report: true
  additional_evidence:
    - branch_tests_for_critical_logic
    - assertions_for_expected_behavior
  exclusions:
    require_reason: true
    owner_required: true
~~~

The threshold 80 in the example is purely illustrative. Metric names, configurability, and how the gate handles missing data depend on the platform. Actual policies must be calibrated to the project's baseline and risk.

### 9.2. Missing data is not 0% coverage

A quality gate must distinguish:

- **Measured 0%:** measurement completed, valid denominator exists, and tests executed zero lines.
- **Missing:** no report exists or the scanner could not ingest the data.
- **N/A:** scope contains no eligible code or metric does not apply.
- **Pending:** analysis run has not yet completed.

If coverage is a mandatory condition, missing should not automatically be treated as passed. The team must define the policy: wait for results, require a rerun, or mark the check failed until evidence arrives. N/A may only be skipped when scope and rationale are verified per rules.

## 10. Integrating Thresholds into Commits, PRs, and CI

A useful quality gate should deliver feedback close to the moment a change is made.

Reference flow:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build and test"]
    B --> C["Generate coverage report"]
    C --> D["Validate data and revision"]
    D --> E["Analyze code and import coverage"]
    E --> F["Evaluate Quality Gate"]
    F --> G{"Valid data and conditions met?"}
    G -->|Yes| H["Show Passed on PR"]
    G -->|Not met| I["Show unmet coverage condition"]
    G -->|Missing data| J["Investigate pipeline or wait for analysis"]
    I --> K["Add tests or fix code"]
    J --> L["Restore report and rerun"]
    K --> B
    L --> B
~~~

CI must ensure:

- Build, test, coverage, and scanner use the same commit SHA.
- Coverage reports are generated from tests of the revision being analyzed.
- The scanner reads the right format and path.
- Scope and exclusions are consistent.
- The pipeline waits for analysis to finish before reading gate status.
- The PR displays test, analysis, and quality gate statuses separately.
- The gate evaluates only when the metric has valid data per policy.

If no report is generated, that is a data or pipeline error requiring investigation. Do not use coverage from a previous commit to decide the current PR.

## 11. Evaluating Thresholds via Operational Data

Thresholds need periodic review. An initial policy may make sense at first yet become unsuitable as architecture, risk levels, teams, or tools evolve.

Signals worth tracking:

| Signal | What to investigate |
|---|---|
| PR fail rate due to coverage | Is the threshold too high, baseline wrong, or tests missing? |
| Time to resolve gate failures | Can developers identify and fix conditions quickly? |
| Flaky tests | Are gate results stable across runs? |
| Post-release defects | Are tests missing important bugs even when coverage passes? |
| Coverage by module | Are high-risk areas being masked by project-wide percentages? |
| Growing exclusions | Is there a trend of excluding code from scope to pass thresholds? |
| Assertion quality | Do tests verify behavior or merely pass through code? |
| Baseline changes | Are trends still comparable across analysis runs? |

Do not adjust thresholds solely to reduce gate failures. If the gate frequently fails due to missing reports, fix the pipeline. If tests are flaky, improve stability. If thresholds do not reflect risk, change the policy after analysis and alignment.

### 11.1. When should you raise thresholds?

Consider raising thresholds when:

- The baseline is stable and the team can maintain tests.
- Critical modules already have reliable test suites.
- Gate failures are not primarily caused by data or infrastructure issues.
- Evidence shows uncovered areas still hold significant risk.
- The team agrees on the plan and implementation cost.

### 11.2. When should you review or adjust thresholds?

Review thresholds when:

- Architecture or languages change so measurement no longer fits.
- Part of the code cannot be measured with current tools.
- Thresholds foster superficial tests or unreasonable exclusions.
- New Code scope changes.
- Real data shows thresholds do not correlate with risk or defects.
- A module is split into a separate project with different responsibilities and baseline.

Adjusting thresholds requires a rationale, approver, and effective date. If scope or calculation changes, record it so historical trends are not misread.

## 12. Mistakes to Avoid

1. **Using one threshold across all languages and components:** ignores differences in architecture, tooling, and risk.
2. **Looking only at overall coverage:** conceals critical modules with low coverage.
3. **Equating line coverage with branch coverage:** misses important branches and conditions.
4. **Treating high coverage as good tests:** overlooks assertions, boundary data, and test quality.
5. **Imposing high thresholds immediately on legacy codebases:** creates unmanageable volumes of technical debt.
6. **Lowering thresholds just to make PRs green:** weakens policy without addressing root cause.
7. **Excluding code arbitrarily:** makes metrics unrepresentative.
8. **Treating missing data as 0 or Passed:** draws conclusions without evidence.
9. **Comparing percentages across different scopes:** creates misleading trends.
10. **Using coverage as an individual KPI:** encourages gaming numbers rather than verifying correct behavior.

## 13. Coverage Threshold Setup Checklist

Before bringing coverage into a quality gate, check:

- [ ] Line, statement, branch, or condition coverage is clearly selected.
- [ ] Project, module, PR, or New Code scope is defined.
- [ ] Business risk and exposure have been assessed.
- [ ] Critical flows and error cases needing tests are identified.
- [ ] Baseline is measured from data of the exact commit.
- [ ] Denominator and source scope are verified.
- [ ] Generated code and exclusions have rationale, scope, and owner.
- [ ] Test types match architecture and component boundaries.
- [ ] Tests have assertions checking expected behavior.
- [ ] Branches, boundary inputs, and dependency errors are tested where needed.
- [ ] Thresholds reflect baseline and the team's maintenance capacity.
- [ ] New Code gate is defined consistently.
- [ ] Missing, N/A, and Pending are handled under clear policy.
- [ ] PR displays test, analysis, and gate statuses separately.
- [ ] Plan exists to monitor and review thresholds using operational data.

## Conclusion

No single coverage threshold fits every project because risk, architecture, language, code scope, and testability differ. Coverage only measures executed code under a specific method; it does not prove assertions are right or every product behavior is verified. Teams should assess risk, measure a reliable baseline, select clear metrics and scopes, combine testing levels, apply appropriate conditions to New Code, and improve the codebase on a roadmap. A quality gate is valuable when thresholds reflect project evidence and accountability, and missing data is handled transparently rather than turned into a convenient number.
