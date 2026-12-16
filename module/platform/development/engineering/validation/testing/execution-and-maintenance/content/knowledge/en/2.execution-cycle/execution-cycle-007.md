# Managing Scope Changes When Requirements or Builds Change

Test scope is typically defined before a cycle starts, yet in practice requirements can be adjusted, urgent bugs need fixes, builds are regenerated, or deployment configurations change. When that happens, the original test case list may no longer cover the actual risks of the version under test. Continuing under the old plan without impact assessment can cause the team to miss newly changed functionality, run obsolete checks, or report results from one build as if they belonged to another.

**Test scope change management** is the process of logging changes, analyzing impact, deciding which tests to add, drop, replace, or rerun, and updating plans and evidence. The goal is to keep the approved scope, product version, test runs, and quality conclusions clearly linked at all times.

## 1. Test Scope and Baseline

Test scope describes what a test cycle will verify in a specific release or change context. It must state both what is in scope and what is out of scope so everyone understands the boundaries of conclusions.

A test scope baseline typically records:

- **Objectives and acceptance criteria:** requirements, risks, or release goals to verify.
- **Functional scope:** modules, business flows, APIs, platforms, or integrations tested; excluded items and reasons.
- **Test cases and test suites:** selected case list, suites used, and version or label of the test collection.
- **Test types and levels:** smoke, functional, integration, regression, performance, security, or specialized testing where relevant.
- **Execution context:** build/commit, environment, configuration, devices, browsers, dependent services, and test data.
- **Entry/exit criteria and gates:** start conditions, completion conditions, acceptance thresholds, and exception approval authority.
- **Constraints:** time, staffing, environment, data, licenses, or dependencies that may limit testing.

A baseline does not mean an unchangeable fixed list. It is a reference point so the team knows what was agreed, which changes were approved, and why the final conclusion differs from the initial plan. Every adjustment should carry a version or change history so decisions can be traced back.

Distinguishing these three concepts prevents misreporting:

| Concept | Meaning |
|---|---|
| Test scope | Content and risks that the test cycle intends to cover. |
| Test suite | Collection of test cases organized by purpose; may be part of the scope. |
| Test run | A single execution of a suite or set of cases on a specific build, environment, and configuration. |

Changing a suite does not automatically prove those tests were executed. Similarly, a successful run on an old build does not automatically prove a new build passes.

## 2. Changes That Can Invalidate Scope

Scope changes can originate from requirements, the product, builds, or operational conditions. Identifying the change source accurately matters because each type produces different impacts.

| Change source | Example | Testing impact to examine |
|---|---|---|
| New or modified requirements | Adding fee rules, changing account lockout conditions, altering acceptance criteria. | Update linked requirements, expected results, test cases, data, and coverage. |
| Dropped or deferred requirements | A feature is pushed to a later release. | Identify cases no longer part of the current gate; keep history and note untested items. |
| Defect fixes | Fix touches shared logic or related flows. | Retest defect and select impact-based regression, including dependent flows. |
| Code or dependency changes | Refactoring, library upgrades, internal API changes. | Analyze diffs, dependencies, compatibility, and regression risks. |
| Rebuilt or replaced builds | New build contains extra commits, cherry-picks, rollbacks, or repackaged artifacts. | Determine exact build contents and how far prior run results remain usable. |
| Deployment config changes | Feature flags, environment variables, schemas, permissions, endpoints, or service configs. | Check active configuration, environment, data, and impacted flows. |
| Environment or dependency changes | Database upgrade, payment sandbox swap, service disruption. | Separate product changes from environment changes; assess reproducibility and run conditions. |

Not every change requires rerunning the entire suite. However, any change capable of affecting test conclusions must be assessed and documented. A minor UI tweak can affect accessibility or automation selectors; updating a shared library can affect multiple modules even if the direct diff is short.

## 3. Process for Receiving and Assessing Changes

Use a consistent process for changes arising before or during execution. This keeps decisions grounded in impact and risk while ensuring owners know the updated scope.

### Step 1: Log the Change

Record change details as soon as information arrives, never relying on verbal chats or vague build names. A minimum record should include:

- Change ID, timestamp logged, and proposer.
- Change source: requirement, defect, commit, build, configuration, or environment.
- Before-and-after description; links to related requirements, issues, pull requests, or pipelines.
- Reason, urgency, and affected release version.
- Effective timestamp and approval status.

If a requested change is unclear, log the open points and who is responsible for clarifying. Never guess new expected results from commit messages or brief defect summaries.

### Step 2: Identify the Active Baseline

Confirm which scope, build, and test suite version the team is currently running against. Gather created runs, executed cases, results, open defects, and remaining blocked or unrun items. This separates what was completed on the prior build from what must be verified on the new build.

If the active build or configuration cannot be identified, pause drawing conclusions about impacted scope until clarified. Contextless results must not be attributed to a release version.

### Step 3: Impact Analysis

Evaluate the change across multiple dimensions, not just the count of modified files or lines of code:

1. **Requirements and acceptance criteria:** which requirements were added, modified, dropped, or reprioritized? Which criteria need updating?
2. **Components and business flows:** which modules, APIs, data, UIs, integrations, or user flows are directly or indirectly impacted?
3. **Dependencies:** which components call, share, or consume data from the changed part? Is backward compatibility preserved?
4. **Test coverage:** which existing cases cover affected behavior, and which need edits, additions, or removal from scope?
5. **Environment and data:** are new migrations, seed data, accounts, permissions, feature flags, or mock services needed?
6. **Existing results:** which results belong to an old build or config and cannot serve as evidence for the new build?
7. **Remaining risks:** if a part is not tested, what are the likelihood and impact of a bug escaping?

Trace along the chain: requirement → component → test case → test run → test result → defect. This chain shows which changes already have coverage and where evidence is missing. If the repository maintains dependency graphs or defect history, use them to expand analysis scope.

### Step 4: Propose Scope Adjustments

From analysis findings, classify each item as:

- **Add:** new requirements, new flows, or risks lacking test cases.
- **Update:** expected results, preconditions, data, steps, or automation that are no longer accurate.
- **Keep:** unaffected items that can still run under current conditions.
- **Rerun:** cases already run whose evidence belongs to an old build/config or needs re-verification.
- **Drop from current scope:** deferred requirements, features removed from the release, or invalid cases; document reason and coverage impact.
- **Defer or accept risk:** cannot currently test due to practical constraints; requires authorized approval, clearly stated risk, and follow-up plan.

Never delete test result or defect history just because a case was dropped from the new scope. History is evidence of earlier runs and may be needed for investigation or auditing.

### Step 5: Approve and Update the Plan

The test owner coordinates with requirement owners, development engineers, and release decision makers to confirm adjusted scope. Approval levels depend on organizational process, yet it must be clear who approves changes affecting gates or release risk.

Once approved, update the baseline or change log, test suite, test cases, schedule, environment, data, and completion criteria. Communicate changes to executors and report readers. If a change expands scope without adding time, re-evaluate resources or risk level; never silently cut quality by dropping cases unrecorded.

### Step 6: Execute and Store Evidence

Create a new test run when the target build or configuration changed in ways affecting results. Clearly record executed cases, skipped cases, blocked conditions, and link to the change ID. After execution, update results, analyze failures, log or link defects, and report remaining coverage gaps.

```mermaid
flowchart TD
    A[Receive requirement, build, or environment change] --> B[Log change ID and identify baseline]
    B --> C[Analyze requirements, components, dependencies, and coverage]
    C --> D{Impacts scope or conclusions?}
    D -->|No| E[Log assessment and reason for keeping scope]
    D -->|Yes| F[Propose add, update, keep, rerun, drop, or defer]
    F --> G[Approve and update baseline / plan]
    G --> H[Create run for target build and config]
    H --> I[Collect results, evidence, and defects]
    E --> J[Update report and decision history]
    I --> J
```

## 4. Managing Scope When Requirements Change

When requirements change, the key is identifying the updated meaning of behavior to verify. A test case written for an old requirement may still pass technically while its expected result is obsolete. Therefore, never treat a passing case as proof that the new requirement is satisfied.

Perform the following:

1. Identify requirement version and acceptance criteria before and after the change.
2. Update traceability links to know which cases verify the new criteria.
3. Update existing cases if the same behavior has changed expected results or preconditions.
4. Create new cases for uncovered business branches, boundary conditions, permissions, or behaviors.
5. Review test data, fixtures, mocks, contracts, and stored test datasets.
6. Identify cases that are no longer applicable; mark appropriate status and keep history.
7. Rerun affected cases and required regression on the target version.

For example, the original requirement offered free shipping on orders from 500,000 VND. The new requirement lowers the threshold to 400,000 VND. A case testing a 500,000 VND order passes under both rules, so it cannot distinguish the old rule from the new one. You must add discriminating values such as 399,999, 400,000, and 400,001 VND, while checking fee calculation, total display, and order data. If the new threshold varies by region or customer tier, add the corresponding combinations.

When a requirement is deferred or dropped, confirm which parts are genuinely absent from the release. A deferred requirement may still be a dependency of another flow; do not drop all linked test cases if they still verify behavior being released.

## 5. Managing Scope When the Build Changes

A build is the concrete artifact deployed and tested. An identical display version number does not prove two artifacts are identical. For traceable results, runs must identify the build via immutable or verifiable info such as build ID, commit SHA, artifact digest, pipeline tag, and deployment configuration.

Upon receiving a new build, verify:

- Build ID, commit, or changelog compared to the previous build.
- Included pull requests, defect fixes, cherry-picks, rollbacks, and dependencies.
- Whether the deployed artifact matches the artifact produced by the pipeline.
- Whether configuration, feature flags, migrations, or environment variables changed.
- Whether dependent services, schemas, and data are compatible with the new build.
- Whether the new build fully replaces the old build or serves only a separate test environment.

Then select execution scope based on impact:

| Situation | Testing approach |
|---|---|
| New build only fixes an isolated bug, minimal dependencies, clear evidence | Retest defect-reproducing case, run neighboring cases, and risk-based regression. |
| Build changes a shared component or API | Test changed component, contracts/integration, and dependent consuming flows. |
| Build changes schema or migrations | Check upgrades, existing data, new data, rollback if operationally required, and related read/write flows. |
| Build contains many changes or lacks a reliable diff | Expand regression scope; consider rerunning broad suites or full required gates. |
| Build was only repackaged with proven identical contents | Document artifact verification evidence and evaluate whether smoke/deployment checks on the new environment suffice. |
| Build was rolled back to a previous version | Verify actual artifact, configuration, and data post-rollback; never assume data state reverted automatically. |

Prior build results retain historical value for that build. Evidence can be reused across two builds only when the team proves affected areas did not change, environment and configuration are equivalent, data remains valid, and the process permits reuse. If these conditions are not met, rerun the required checks. Never relabel the build on an old run to make reports look as if the new build was tested.

If the build changes mid-run, record the timestamp and affected scope. Stop the run if artifacts or configurations are no longer consistent; if independent portions can continue, separate runs and corresponding builds clearly. Never blend results from two builds into a single conclusion without distinguishing sources.

## 6. Risk-Based Regression Selection

When scope changes, rerunning the full test suite can consume excessive time and resources. Risk-based regression selection focuses effort on behaviors likely to be impacted and carrying severe consequences if bugs escape.

A practical selection combines these groups:

- **Direct impact:** test cases directly covering changed code, requirements, APIs, configs, or data.
- **Dependency impact:** cases testing components that call or depend on the changed part.
- **Critical user journeys:** key business flows passing through affected components even if flow code itself is unchanged.
- **Boundary and negative cases:** boundary values, invalid data, access permissions, network errors, timeouts, and related failure handling.
- **Smoke/sanity:** quick checks that the deployed app starts and core functions work before deeper testing.
- **Broader regression:** expand to full suites or gates when changes are wide, dependencies are hard to isolate, bug history is high, or evidence is insufficient to narrow scope.

When prioritizing, weigh impact severity, failure likelihood, change complexity, current coverage, defect history, detection capability, and execution cost. A simple matrix can help:

| Risk level | Signals | Suggested scope |
|---|---|---|
| High | Changes core logic, critical data, auth/authz, payments, wide dependencies, or impacts many customers. | Direct retest, integration and critical flow tests, broad regression; add deep risk-focused testing. |
| Medium | Change bounded to one module with some dependencies or business branches. | Direct retest, boundary cases, near dependencies, and related smoke/regression. |
| Low | Isolated change, clear impact, no contract or shared data impact, supported by evidence. | Targeted testing, appropriate smoke, and verification of identified affected parts. |

Risk levels are inputs to decisions, not replacements for release criteria. If time prevents running all needed checks, reports must disclose unrun portions, reasons, remaining risks, and the approver. Never translate "ran selected cases" into "tested the entire scope."

## 7. Adjusting Scope During Execution

Changes emerging after a run begins need prompt handling while preserving evidence consistency.

- **If a case has not run yet:** update or replace the case prior to execution; ensure executors use the updated version.
- **If a case is currently running:** assess whether the change invalidates preconditions, data, or expected results. If so, stop or flag the impacted run and rerun against the new baseline.
- **If a case already passed on the old build:** keep the old result; decide whether to rerun on the new build based on impact analysis.
- **If a case already failed:** preserve original logs and results; check whether the bug still reproduces on the new build and link runs to the same defect when appropriate.
- **If the environment changed:** log before/after configs, identify affected runs, and avoid merging results from non-equivalent conditions.
- **If unable to complete:** mark cases blocked, skipped, or not run per team definitions; state causes and gate impact.

A run may finish with part of its cases unexecuted. Reports must separate completed results from unexecuted scope. When the baseline shifts significantly, creating a new run for the new scope keeps history clear and prevents overwriting old results.

## 8. Maintaining a Change Log and Traceability

Every scope change should have a brief record sufficient for others to understand what changed and which evidence grounded the decision. The following template can be used in issues, test management tools, or release records:

```yaml
change_id: SCOPE-024
recorded_at: "2026-12-11T09:00:00+07:00"
source: requirement-change
related_items:
  - REQ-SHIPPING-012
  - PR-481
baseline_before: scope-v1.2
baseline_after: scope-v1.3
build_before: build-rc1-104
build_target: build-rc1-109
impact:
  components:
    - checkout
    - pricing
  test_cases:
    - TC-SHIP-014
    - TC-SHIP-018
decision:
  add: [TC-SHIP-021]
  update: [TC-SHIP-014]
  rerun: [TC-SHIP-014, TC-SHIP-018]
  defer: []
approval: "QA lead and release owner"
residual_risk: "None identified after planned regression"
```

This is a structural example, not a mandatory schema. Use identifiers, statuses, and timestamp formats matching your organization's tools. Never place tokens, passwords, real personal data, or deployment secrets into change logs.

To ensure traceability, maintain bidirectional links where tools support them:

- Change records link to requirements, issues, pull requests, commits, and builds.
- Requirements link to test cases verifying acceptance criteria.
- Test runs record build, configuration, environment, suite/baseline, and change ID.
- Test results link to test case, run, attempt, and evidence.
- Defects link to original result, reproduction build, and fix-verification run.
- Release reports state the baseline, approved changes, and remaining risks.

For automated tests in CI/CD, store pipeline run ID, commit SHA, artifact digest, deployment configuration, and machine-readable reports. If the pipeline retries jobs, retain every attempt or at least state aggregation rules; never keep only the final outcome if it hides the initial failure.

## 9. Roles and Decisions

Decision authority varies by organization, yet accountability must be clear so changes are not overlooked:

| Role | Typical responsibilities |
|---|---|
| Product owner / requirement owner | Clarifies meaning of changes, acceptance criteria, and business priority. |
| Developer / technical owner | Explains code scope, dependencies, migrations, configs, and technical risks of the build. |
| QA / test lead | Analyzes coverage, proposes cases and regression, updates baseline, evaluates evidence, and reports risks. |
| Release manager | Confirms target build, release schedule, gates, and risk acceptance decisions within authority. |
| Tester / automation owner | Updates cases, data, scripts, executes runs, and stores results/evidence. |

A change that shrinks gate scope or defers high-risk testing requires explicit approval from an authorized person. QA is responsible for describing testing consequences and missing evidence; accepting release risk follows organizational governance.

## 10. End-to-End Example: Requirement and Build Change During Regression

Suppose a team is testing build `rc1-104`. Baseline `scope-v1.2` includes the checkout regression suite plus payment and shipping-fee cases. While the run is underway, the product owner lowers the free shipping threshold from 500,000 to 400,000 VND; simultaneously, a new build `rc1-109` arrives containing a fix for total price calculation.

1. **Log:** QA creates `SCOPE-024`, linking the new requirement, pricing-fix pull request, and before/after builds. The current baseline and finished runs are preserved.
2. **Analyze requirement:** the 500,000 threshold case is reviewed since its old expected result is no longer valid. QA adds cases for 399,999, 400,000, and 400,001 VND, verifying both total amount and shipping fee.
3. **Analyze build:** developers confirm the new build alters pricing and checkout modules. The team further identifies that flows sharing order totals and payment could be affected.
4. **Decide scope:** update old cases, add new cases, retest the total-calculation defect, and run checkout regression and related payment flows. Unaffected cases are kept as-is only if impact analysis and environment conditions support that conclusion.
5. **Approve and prepare:** QA lead and release owner approve baseline `scope-v1.3`; order datasets are regenerated for the new thresholds. The pipeline deploys exact artifact `rc1-109` and logs its digest.
6. **Execute:** create a new run tied to `rc1-109`, `scope-v1.3`, and `SCOPE-024`. Results from `rc1-104` remain as historical records; new results are recorded separately for the target build.
7. **Report:** if target cases pass, the defect is verified, and regression finishes, the report specifies the tested build. If a dependent flow did not run because the payment sandbox was unavailable, the report marks that portion blocked and logs remaining risk.

This example shows how requirement changes and build changes can happen concurrently. Teams must assess both updated expected results and actual artifact contents to draw conclusions about the right release version.

## 11. Common Mistakes

- **Continuing on the old baseline without assessment:** test cases may verify outdated expected results or miss newly altered behavior.
- **Treating all builds with the same version number as identical:** artifacts may differ in commits, dependencies, or configs; runs must identify exact builds.
- **Overwriting old results with new build outcomes:** erases history and prevents before/after comparison.
- **Reflexively rerunning the entire suite:** wastes time and resources; use impact analysis to pick an appropriate scope while expanding when risk cannot be bounded.
- **Running only direct cases:** overlooking dependencies and related business flows lets regression bugs slip through.
- **Dropping cases without recording reasons:** creates an illusion of complete coverage when items were actually removed or deferred.
- **Using retries to mask fails:** loses signals of flakiness or intermittent bugs; preserve attempts and investigate causes.
- **Not communicating the new baseline:** executors and report readers may use mismatched cases, builds, or acceptance criteria.
- **Accepting risks without an owner:** untested portions lack decision makers or follow-up plans.

Before ending a test cycle, reconcile the final baseline against the actual build, list of executed test cases, results, and related defects. Reports must state what was tested, what was not tested, approved changes, corresponding runs, and remaining risks. When every change has a reason, decision maker, and traceable evidence, the team can accurately explain quality conclusions even when requirements or builds shift mid-cycle.
