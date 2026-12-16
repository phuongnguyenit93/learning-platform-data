# Documenting test limitations and defect closure criteria

A test report stating only "tested" or "no open bugs remaining" is not enough to conclude a product is verified. Tests may have run on only one browser, one dataset, or one environment configuration; a dependency may have been unavailable; a rare flow may remain unverified. Similarly, a developer finishing code changes does not mean a defect is verified and ready to close.

**Documenting test limitations and defect closure criteria** means clearly describing what was tested, what was not tested, constraints affecting result reliability, residual risks, and the evidence required before transitioning a defect to closed. Together, these practices help readers interpret test conclusions in context and enable teams to decide consistently when to close, defer, accept risk, or reopen defects.

This lesson explains how to maintain a test limitation log, distinguish "not tested" from "tested and passed," describe limitation impacts, establish closure criteria per disposition, organize retesting and regression, store evidence, manage waivers, and report residual risks.

After this lesson, learners can:

- Distinguish test scope, test limitation, exclusion, assumption, and residual risk.
- Document what was tested, what was not tested, and why.
- Describe the impact of limitations on test conclusions and release decisions.
- Define owners, mitigations, and deadlines for risk handling.
- Distinguish fix implementation status from defect verification and closure status.
- Establish verifiable defect closure criteria.
- Prepare retests by build, environment, data, and reproduction steps.
- Select regression scope by impact area and risk level.
- Handle non-reproducible, duplicate, deferred, won't fix, and known issue defects.
- Save closure evidence and reopening conditions.
- Track defect aging, reopen rates, deferred risks, and test limitations by release.

## 1. Why document test limitations?

Every test cycle has boundaries. A team may test only certain browsers, lack large-scale data, lack third-party sandbox access, or skip performance testing under production-like load. These limitations do not automatically invalidate results, yet they must be stated clearly so decision-makers do not extrapolate beyond real evidence.

For example, the team tests the payment flow on Chrome and Firefox but not Safari. The accurate conclusion is that the flow was verified on those two browsers at the recorded versions and configurations. You cannot generalize that every browser works.

Likewise, if a defect is fixed in code yet cannot be retested because staging is down, the defect has no retest evidence. "Code fixed" and "fix verified" must be represented separately.

### 1.1. Limitations are not always bugs

Some limitations are intentional decisions:

- Pull request test scope covers only unit and component tests.
- An older browser reached end-of-support per policy.
- Performance tests are scheduled in a dedicated environment.
- Destructive data tests run only in sandboxes.
- An external dependency has not issued a sandbox account yet.

Some limitations emerge unexpectedly:

- Runners run out of capacity.
- A test service fails to start.
- Test data was not prepared.
- A tool license expires.
- Reports are lost when a job is killed.

Both categories must be recorded. The difference lies in owner, rationale, and next actions.

### 1.2. Limitations must not turn into passes

If a test did not run, its status must show unexecuted or not applicable per policy. Never turn unexecuted tests into passes merely because no failure report exists.

A reliable report distinguishes:

- Executed and passed.
- Executed and failed.
- Skipped with reason.
- Not executed due to limitation.
- Not applicable per approved scope.
- Inconclusive due to insufficient evidence.

### 1.3. Closing defects requires evidence

A defect should close only with a valid disposition whose corresponding conditions are met. For fixed defects, this typically requires passing retests and appropriate regression. For accepted or deferred defects, it requires authorized approval, rationale, impact scope, and a review date.

## 2. Terminology and boundaries to align on

The terms below are often used interchangeably yet carry distinct meanings.

| Term | Meaning | Example |
|---|---|---|
| Test scope | Product areas and behaviors committed for testing | Checkout API and order creation flow |
| Test coverage | Portion of requirements, code, risks, or scenarios covered by tests | 18/20 acceptance criteria |
| Limitation | Constraint reducing testing capability or depth | No physical iOS devices available |
| Exclusion | Area omitted from scope by formal decision | Not testing end-of-support browsers |
| Assumption | Condition temporarily assumed true to proceed with testing | Sandbox gateway reflects current contract |
| Constraint | Resource, time, tooling, or access restriction | Only one mobile runner available |
| Residual risk | Risk remaining after testing and mitigations | Potential bugs remaining on Safari |
| Waiver | Exception approved by an authorized person | Permitting release with a known issue |
| Closure criteria | Conditions required to close a defect | Retest pass, regression pass, and complete evidence |

### 2.1. Limitations vs exclusions

A limitation describes what hinders or restricts verification. An exclusion is a deliberate decision to omit an area from scope.

Examples:

- "No physical iOS 17 device available" is a limitation.
- "iOS 17 is outside this release's support matrix" is an exclusion if approved.

A limitation may lead to a temporary exclusion, yet does not automatically become an approved exclusion.

### 2.2. Limitations vs defects

A limitation belongs to the verification capability of a test run. A defect is a product deviation from requirements, contracts, or expected behavior.

For example, inability to reach a payment sandbox is a test environment limitation; a payment API returning wrong status codes when the sandbox works is a product or integration defect.

Do not log product defects solely from an environment limitation without evidence the product is wrong. File a separate test infrastructure issue instead.

### 2.3. Resolved vs closed

Resolved typically means development applied a fix or considers the issue addressed. Closed means verification and disposition workflows are complete per policy.

In workflows with distinct statuses, move to closed only once corresponding closure criteria are satisfied.

## 3. Recording limitations starting at test planning

Do not wait until the end of testing to recall what went untested. Limitations should be identified during planning and updated whenever execution changes occur.

### 3.1. Checking across dimensions

During planning, examine:

- Requirements and business flows.
- Platforms, browsers, OSes, and devices.
- API versions and integration dependencies.
- Database engines, schemas, and migrations.
- Test data, accounts, and access permissions.
- Load, concurrency, and duration.
- Security roles and trust boundaries.
- Locales, timezones, and encodings.
- Accessibility and usability.
- Environments, networks, and feature flags.
- Time, runner capacity, and tool licenses.

Not every project requires every dimension. Pick based on risk profile and explicitly document out-of-scope dimensions.

### 3.2. Specifying reasons for limitations

Reasons should be specific:

- Missing device or browser version.
- Missing sandbox/test account.
- Synthetic data does not yet cover required volume.
- Dependency lacks fault-injection support.
- Environment is not production-like.
- Release window insufficient for full regression.
- Test automation does not yet support the scenario.
- Missing access to necessary logs or metrics.

Avoid writing "due to technical constraints" when you can state the concrete condition.

### 3.3. Classifying timing of emergence

Clearly mark limitations as:

- Planned: known and factored into the plan.
- Emergent: arose during execution.
- Accepted: formally approved by an authority.
- Resolved: mitigation removed the limitation.
- Carried forward: persists into future runs/releases.

Timing indicates whether the team had an opportunity to mitigate prior to execution.

## 4. Common categories of test limitations

### 4.1. Product scope limitations

Examples:

- Tested only one module or service.
- End-to-end cross-system flow not yet tested.
- Tested only happy paths, not edge cases.
- Migration from older versions unverified.
- Backward compatibility not yet tested.

Record affected requirements, modules, endpoints, or workflows and which behaviors remain unverified.

### 4.2. Platform and device limitations

Examples:

- Chromium only, no Firefox/WebKit.
- Desktop tested only, no mobile.
- No real devices for camera, GPS, or push notifications.
- Ran on only one OS image.

Record exact versions and configurations executed. Never write broadly "cross-browser tested" if only one browser ran.

### 4.3. Data limitations

Examples:

- Small datasets only, no high-volume dataset.
- Missing Vietnamese diacritics or Unicode edge cases.
- Insufficient historical data depth.
- Test accounts do not represent real-world roles.
- Masked datasets stripped certain characteristics.

Record dataset versions, row counts, sources, covered traits, and missing traits.

### 4.4. Environment and dependency limitations

Examples:

- Unstable third-party sandbox.
- No multi-region environment.
- Test service uses mocks instead of real dependencies.
- Unable to simulate network latency or packet loss.
- TLS, DNS, or proxy configs differ from production.

State explicitly which dependencies were mocked, stubbed, or real; conclusions hold only within those boundaries.

### 4.5. Performance and load limitations

Examples:

- Ran only 100 virtual users against a 1,000-user target.
- Measurement window too short.
- No soak testing performed.
- Load generator saturated.
- Missing database or queue metrics.

Record actual workload, target workload, duration, and reason for variance. Never call a smoke load run full performance validation.

### 4.6. Security and access limitations

Examples:

- Lacked admin or cross-tenant accounts.
- Penetration tests not executed in production environments.
- Scanners lacked access to certain image registries.
- Unable to verify certain controls due to missing audit logs.

Record which controls went unchecked, which scanners/profiles ran, and whether the limitation affects security gates.

### 4.7. Automation and evidence limitations

Examples:

- Scenarios executed manually only.
- Test framework does not capture browser traces.
- Some jobs fail to upload reports when runners are killed.
- No correlation IDs linking tests to service logs.
- Nondeterministic tests due to clocks or external dependencies.

Separate test harness limitations from product limitations.

## 5. Assessing the impact of limitations

A limitation becomes actionable only when you know which conclusion or decision it affects.

### 5.1. Risk-based evaluation

Consider:

- Likelihood a bug exists in the untested area.
- Severity of impact on users or data.
- Post-release bug detectability.
- Rollback or remediation feasibility.
- Reliability of alternative controls.
- How long the limitation persists.

Do not equate "untested" with "definitely buggy." Record it as an unverified area and evaluate risk based on plausible impact.

### 5.2. Reference impact scale

| Level | Meaning | Example |
|---|---|---|
| Critical | Could affect data, security, or core transactions | Cross-tenant authorization unverified |
| High | Could break critical flows or many users | Large-data migration untested |
| Medium | Affects a platform group or scenario subset | Firefox ESR untested |
| Low | Minor impact, clear workaround exists | Rarely used display format unverified |

This scale is a reference; use the organization's official severity/risk taxonomy if one exists.

### 5.3. Separating impact from likelihood

An untested area with high impact yet low likelihood may still require tracking. Record both factors and rationale separately. Avoid assigning a bare "medium risk" label without explaining how it was scored.

### 5.4. Evaluating post-release detectability

If monitoring, alerts, or support can catch bugs rapidly, residual risk may be partially lowered. However, monitoring never replaces testing for bugs causing data loss or hard-to-reverse security breaches.

### 5.5. Stating boundaries on conclusions

Example of clear wording:

> The order creation flow was tested on Chrome 131 and Firefox 132 with dataset checkout-v4 in staging. Safari and mobile viewports were not tested due to missing corresponding runners. Passing results verify only the two named browsers; Safari/mobile compatibility remains an unverified risk.

This phrasing conveys existing evidence alongside what cannot be concluded.

## 6. Test limitation log

Manage limitations as tracked records with owners and statuses rather than burying them in a paragraph at the bottom of a report.

### 6.1. Recommended fields

| Field | Content |
|---|---|
| Limitation ID | Unique identifier |
| Release/run | Associated test run or release |
| Area/requirement | Impacted module, feature, or requirement |
| Description | Constrained condition |
| Category | Scope, environment, data, platform, tool, time... |
| Planned/emergent | Planned or arose unexpectedly |
| Evidence available | What was verified |
| Not verified | What cannot be concluded |
| Impact/risk | Impact severity and likelihood |
| Mitigation | Risk-reduction measures |
| Owner | Accountable person |
| Due/review date | Resolution or review deadline |
| Approval | Exception approver if applicable |
| Status | Open, mitigated, accepted, resolved, carried forward |

### 6.2. Example limitation record

~~~yaml
limitation_id: LIM-042
release: checkout-4.8
area: browser-compatibility
category: platform
type: emergent
description: "No Safari runner available during release testing window"
verified:
  - "Checkout flow on Chromium 131"
  - "Checkout flow on Firefox 132"
not_verified:
  - "Checkout flow on Safari"
impact: "Potential layout or browser-specific behavior bugs remaining on Safari"
risk: high
mitigation:
  - "Run Safari smoke tests before the next rollout wave"
  - "Monitor checkout errors via browser telemetry"
owner: qa-platform
review_date: "2026-12-18"
approval: pending
status: open
~~~

This is synthetic sample data. Never place personal data or secrets into limitation records. If release policy mandates Safari, `pending` approval is insufficient to authorize release.

### 6.3. Linking to test results

Each limitation should link to:

- Test plan and test run.
- Expected scope/selection.
- Available reports or evidence.
- Unexecuted test cases.
- Related defects/issues if any.
- Release decision or waiver.

### 6.4. Updating limitation status

A limitation may transition through:

- Open: no handling measures in place yet.
- Mitigated: impact reduced but not eliminated.
- Accepted: residual risk formally accepted by authority.
- Resolved: blocking constraint removed and supplemental tests completed.
- Carried forward: persists into subsequent releases.

Accepted does not mean the limitation vanished. Keep tracking until resolved or expired per policy.

## 7. Writing clear and actionable limitations

A good note does more than say "could not test." It states conditions, impacts, scope, and next steps.

### 7.1. Sentence template

Use a pattern such as:

> Unable to test [scenario/platform/dependency] in [run/environment] due to [cause]. Verified [actual scope]. Unverified [missing areas]. This impacts [risk/requirement]. [Owner] will [mitigation/action] before [date/release]. Residual risk acceptance rests with [approver].

### 7.2. Avoiding vague phrasing

| Weak phrasing | Better phrasing |
|---|---|
| Mobile not tested | Tested Android Chrome; no iOS Safari runner available |
| Insufficient data | Dataset has 500 records, short of the 100,000-record target |
| API tests incomplete | Rate limiting and retry behavior of endpoint not yet tested |
| Performance not great | Soak test not run; only 15-minute load test completed |
| Some tests skipped | 7 selected tests skipped because payment sandbox was unavailable |
| Environment differs from prod | Staging runs PostgreSQL 15; production is on PostgreSQL 16 |

### 7.3. Separating facts, assumptions, and assessments

- Fact: no Safari runner is available.
- Assumption: WebKit behavior may resemble Chromium for some CSS features.
- Assessment: browser-specific behavioral risk remains unverified.

Never state assumptions as if they were evidence.

### 7.4. Including mitigations

Mitigations may include:

- Adding smoke tests in the next rollout wave.
- Monitoring metrics or error rates.
- Limiting rollout scope.
- Enabling feature flags to toggle flows off.
- Retaining a rollback plan.
- Adding test data or runners.
- Requiring manual verification.

Mitigations require owners and deadlines. A statement like "will monitor" without an accountable person or alert criteria is insufficient.

## 8. From limitations to release decisions

Test reports provide evidence; release decisions weigh risks and policies.

### 8.1. Questions before accepting a limitation

1. What remains unverified?
2. Which requirements or user segments are affected?
3. Is there reliable alternative evidence?
4. Do workarounds or containment exist?
5. Who holds authority to accept residual risk?
6. Until when is the risk accepted?
7. What conditions force halting the release?

### 8.2. Do not accept risk on behalf of authorities

Testers describe and assess technical facts. Accepting release risk follows organizational governance, usually resting with the product owner, service owner, security owner, or release authority depending on risk type.

### 8.3. Conditions that cannot be arbitrarily waived

Examples:

- Legal or data-policy violations.
- Unverified critical security controls.
- Unrecoverable data-loss risks.
- Contractually mandatory release gates.
- Risky changes lacking rollback or containment.

Waivers must follow policy; never use exception sign-offs to bypass non-waivable mandatory controls.

### 8.4. Documenting the decision

Release decisions should link to limitation IDs, risk rationale, approvers, expiry dates, mitigations, and rollout-halt conditions.

## 9. Defect lifecycle and status semantics

Defect workflows vary across Jira, Azure DevOps, or internal tools. Regardless of status names, clearly separate code fixes from outcome verification.

### 9.1. Reference statuses

| Status | Meaning |
|---|---|
| New/Open | Defect logged, not yet worked on |
| Triaged | Confirmed, severity/priority and owner assigned |
| In Progress | Under investigation or repair |
| Resolved/Fixed | Change applied or disposition assigned |
| Ready for Retest | Fix available in build/environment for QA verification |
| Verified | Required retest and regression passed |
| Closed | Closure criteria per disposition fulfilled |
| Reopened | Fresh evidence shows bug persists or resurfaced |
| Deferred | Postponed to another time/release |
| Rejected/Invalid | Not a defect per requirement or evidence |
| Duplicate | Duplicates another defect |
| Cannot Reproduce | Unable to reproduce after documented investigation steps |

Not every organization uses every status. If a workflow has only Resolved and Closed, explicitly define verification steps before using them.

### 9.2. Resolved does not mean verified

Resolved may merely mean a developer modified code. QA still needs to verify on the right build and environment. If tests cannot run, hold in awaiting verification or record an exception per policy.

### 9.3. Closed is the result of a disposition

A defect can close under multiple dispositions:

- Fixed and verified.
- Duplicate linked to canonical defect.
- Invalid/not a defect with rationale.
- Cannot reproduce after documented investigation, if policy permits.
- Won't fix with approved risk acceptance.
- Deferred into a tracked future item, if workflow permits closing the current ticket.

Never apply a single blanket criterion across every disposition.

## 10. Closure criteria for fixed defects

This is the most common case. A defect should close only after the fix is verified under suitable conditions.

### 10.1. Mandatory conditions

- Defect has clear expected and actual behaviors.
- Root cause or fix scope is documented well enough to guide testing.
- Fix is present in the tested build/version.
- Environment meets preconditions.
- Reproduction steps or related test cases are re-executed.
- Retest achieves the expected result.
- Related regression reveals no side effects.
- Evidence is saved and linked to the defect.
- No unresolved related blockers or failures remain.
- Responsible reviewer confirms outcomes per workflow.

### 10.2. Checking the right build

Record commit, build ID, package/image digest, or deployed version. If QA tests a build older than the build containing the fix, passing results do not verify the fix.

### 10.3. Checking the right environment

Record environment, config, feature flags, browser/runtime, and dependency versions. If a defect occurs only under one configuration, retesting must use that configuration or explain clearly why it could not.

### 10.4. Reproduction steps must be verified

If the defect was originally reproducible, re-run the exact steps and confirm the bug is gone. If non-reproducible on the new build, record inputs, conditions, and evidence proving it.

### 10.5. Appropriately scoped regression

Not every defect demands full regression. Still, run tests covering affected code areas, dependencies, data contracts, and workflows. Rationale for regression scope must be traceable.

### 10.6. Do not close merely because a developer says fixed

Developers may supply commits and unit test evidence. QA still verifies behavior against acceptance criteria or independent test cases. In workflows permitting developer self-verification, state the policy and supplemental controls clearly.

## 11. Preparing for retesting

Quality retesting starts by preparing proper conditions.

### 11.1. Confirming the fix is ready

Check:

- Fix commit is merged or built.
- Build pipeline succeeded.
- Right artifact version is deployed to the environment.
- Feature flags/configs are right.
- Migrations or cache invalidations completed.
- Related dependencies are healthy.

If any condition is unmet, do not mark retest pass; mark blocked or unable to execute with a reason.

### 11.2. Recreating initial conditions

Use identical:

- Test data or data references.
- User roles/permissions.
- Browsers/devices/runtimes.
- Locales/timezones.
- Feature flags.
- API versions.
- Network/dependency conditions if relevant.

If conditions changed, document differences and their impact on retest confidence.

### 11.3. Controlled state cleanup

Some defects rely on pre-existing data or caches. Reset test data by namespace/owner without wiping shared data. Record fixture version and cleanup outcomes.

### 11.4. Lock expected results before running

Never change expected results after seeing actual results just to pass tests. If requirements changed, update requirements/test cases under change control before evaluating the defect.

## 12. Executing retests and saving evidence

### 12.1. Direct retesting

Run the exact original reproduction steps or test case. Record:

- Defect ID.
- Test ID.
- Build/commit.
- Environment/config.
- Data reference.
- Start/end time.
- Expected and actual.
- Outcome.
- Evidence links.

### 12.2. Retest passes

When expected behavior is met:

- Save reports or execution outcomes.
- Save screenshots/logs/API evidence as appropriate.
- Record build and environment.
- Attach test run ID.
- Transition status to Verified or equivalent workflow step.

### 12.3. Retest fails

If the bug persists:

- Do not close the defect.
- Retain failing status and new evidence.
- Note differences compared to prior runs.
- Link logs, requests, screenshots, or traces.
- Return to assignee or mark Reopened per workflow.

### 12.4. Retest blocked

If unable to run due to environment/data/dependencies:

- Do not record product pass or fail.
- Set status to blocked.
- Create/update a limitation record.
- Specify conditions required to recover.
- Keep defect awaiting retest.

### 12.5. Retest does not reproduce

Do not auto-close. Check build, data, environment, feature flags, timing, and reproduction frequency. If policy allows a `Cannot Reproduce` disposition, record attempt count, conditions, observation window, and approver.

## 13. Selecting regression scope after fixing a defect

Regression catches change-induced side effects. Scope must reflect impact rather than just re-running the defect's own test case.

### 13.1. Identifying impact areas

Examine:

- Modified files/modules.
- Changed public APIs or contracts.
- Shared libraries or common components.
- Database schemas/queries/indexes.
- Caches, queues, and async flows.
- Authorization/permissions.
- Feature flags and configurations.
- Related consumers/providers.
- Build/package/deployment behavior.

### 13.2. Regression tiers

| Tier | When appropriate | Example |
|---|---|---|
| Local/targeted | Small change, narrow impact | Related test methods and classes |
| Component | Logic within one module/service | Service tests and repository tests |
| Integration | Impacted contracts or dependencies | API/database/message integration |
| Workflow/E2E | User journeys or multiple services involved | Checkout end-to-end |
| Full regression | Broad changes or release gate requirement | Entire mandatory suite |

### 13.3. Risk-based selection

Select tests based on:

- Original defect severity.
- Likelihood of recurrence.
- Change complexity.
- Consumer/dependency count.
- Defect history in the code area.
- Workflow criticality.
- Post-release detectability.

Document the rationale if skipping full regression.

### 13.4. Passing regression does not replace retesting

Retesting proves the specific defect was handled. Regression checks that neighboring areas stayed intact. One passing side never automatically replaces the other.

### 13.5. Regression failures distinct from original defect

If regression uncovers a new bug, file a separate defect or link it to the original defect by root cause. Never lump every failure into the original fix ticket if behaviors, owners, or release impacts differ.

## 14. Closure criteria matrix by disposition

Closure criteria depend on why a defect is ending.

| Disposition | Minimum closure criteria | Evidence/approval |
|---|---|---|
| Fixed and verified | Retest passes on fix build; required regression passes | Test run, build ID, evidence |
| Duplicate | Active canonical defect identified; overlap explained | Canonical ticket link, affected version mapping |
| Invalid/not a defect | Requirements/contracts and actual reconciled; rationale exists | Evidence and triage decision |
| Cannot reproduce | Attempted per documented procedure; clear conditions and limits; policy permits | Attempt history, environment/data, approver if needed |
| Won't fix | Approved product decision and residual risk accepted | Approver, rationale, impact, workaround |
| Deferred | Owner, target release/date, and tracking issue exist; risk accepted | Linked backlog item, review date, approver |
| Not applicable | Requirement or scenario excluded per approved scope | Scope reference and approval |

### 14.1. Fixed and verified

This disposition demands the clearest technical evidence. Never close if retest is blocked, reports are missing, or tests ran on a build lacking the fix.

### 14.2. Duplicate

A duplicate ticket can close when linked to an active canonical ticket covering the same root cause, affected versions, and behavior. If the original ticket is already closed yet the defect resurfaces in another version, consider opening a new defect or reopening per policy.

### 14.3. Invalid/not a defect

Cite which requirement or expected behavior served as the standard. "Could not reproduce" does not mean "not a defect." Supply proper rationale and evidence.

### 14.4. Cannot reproduce

Use only after sufficient reproduction effort per policy. Record attempt counts, time span, environment, data, build, and logs. For high-impact or intermittent bugs, monitoring may be required rather than immediate closure.

### 14.5. Won't fix and deferred

Neither status means the bug was fixed. Tickets close or enter terminal states only if workflow permits and authorized risk acceptance exists. Must specify owner, workaround, expiry/review date, and linked follow-up item.

## 15. Defining defect reopening criteria

Closing a bug is not permanent if fresh evidence invalidates prior conclusions.

### 15.1. Cases requiring reopen

- Retest on fix build still reproduces the bug.
- Regression uncovers the same faulty behavior in a related flow.
- Bug recurs in a new release/version.
- Fix addresses only one branch while acceptance criteria require multiple.
- Evidence shows the defect closed erroneously or the canonical ticket does not cover it.
- Waiver expires while the risk remains unaddressed.
- Workaround stops working after environment changes.

### 15.2. Cases calling for a new defect

Open a new ticket when behavior or root cause differs, affected components differ, or the issue sits outside the old ticket's scope. Link the new ticket to the old defect to preserve history.

### 15.3. Reopens require evidence

Record build, environment, steps, expected/actual, and fresh evidence. Never flip status to Reopened without explaining the trigger.

### 15.4. Monitoring reopen rates

High reopen rates can signal:

- Vague closure criteria.
- Retests run on wrong environments.
- Overly narrow regression scope.
- Fixes not addressing root causes.
- Non-reproducible test data.
- Defects closed under schedule pressure.

Use metrics to improve processes, not solely to evaluate individuals.

## 16. Exceptions, waivers, and known issues

Some defects cannot be fixed before release. When that happens, document the decision and risk acceptance terms.

### 16.1. Required waiver contents

- Defect/limitation ID.
- Description of behavior and affected users/flows.
- Severity and residual risk.
- Reason left unresolved.
- Workaround/containment.
- Monitoring/alerts.
- Accountable owner.
- Approver.
- Applicable release/version scope.
- Expiry or review date.
- Conditions forcing rollback or rollout halt.

### 16.2. Waivers are not fix evidence

If a defect receives a waiver, clearly mark status as accepted risk or deferred per workflow. Never assign a fixed/verified disposition.

### 16.3. Known issues in release notes

Known issues should describe:

- Affected behavior.
- Triggering conditions.
- User impact.
- Workaround.
- Applicable version/area.
- Remediation status or tracking link.

Never disclose sensitive information or security details that could introduce risk.

### 16.4. Expiry and review

Waivers should not exist indefinitely. By the review date, the owner must re-evaluate risk, mitigations, and fix plans. Expired waivers lacking valid renewal must return to the release gate.

## 17. Severity, priority, and closure policy

Severity and priority aid triage; they do not replace closure criteria.

### 17.1. Severity

Severity describes defect impact:

- Critical: data loss, severe security breach, core transactions broken.
- High: major feature broken with no viable workaround.
- Medium: partial behavior impacted, workaround exists.
- Low: minor impact or low-impact visual glitch.

Use the organization's official taxonomy when available.

### 17.2. Priority

Priority describes remediation order based on business urgency, release timing, dependencies, and resources. A low-severity defect can still be high priority if it blocks release or affects key customers.

### 17.3. Closure criteria by severity

High severity may require:

- Independent retest by another person.
- Broader regression.
- Supplemental evidence.
- Approval from service/security owner.
- Post-release monitoring.
- Rollback plan.

Never auto-close Critical defects based on a single passing test case.

### 17.4. Severity does not change with status

A defect does not become Low simply because it was fixed. Keep severity reflecting original issue impact; update only if triage determines the initial impact assessment was wrong and record rationale.

## 18. Roles and responsibilities in defect closure

A clear workflow prevents the same person from fixing and self-certifying when policy mandates independent verification.

| Role | Responsibility |
|---|---|
| Reporter/tester | Document defect, steps, expected/actual, and evidence |
| Triage owner | Confirm, classify, scope, and prioritize |
| Developer/fix owner | Investigate root cause, fix, and record build/commit |
| QA verifier | Retest, run regression, and update evidence |
| Product/service owner | Decide disposition or accept residual risk within authority |
| Release manager | Verify release gates and valid waivers |
| Security owner | Evaluate risks/security exceptions when applicable |

One person may wear multiple hats in small teams, yet keep clear who built the fix, who verified it, and who approved the risk.

## 19. Templates for limitations and closure

### 19.1. Limitation template

~~~markdown
## Limitation: LIM-___

- Release/run:
- Area/requirement:
- Category:
- Planned or emergent:
- Description:
- Verified scope:
- Not verified:
- Reason:
- Impact and residual risk:
- Mitigation:
- Owner:
- Review/due date:
- Approval:
- Status:
- Evidence links:
~~~

### 19.2. Defect closure template

~~~markdown
## Defect closure: DEF-___

- Disposition:
- Original expected behavior:
- Original actual behavior:
- Fix commit/build:
- Environment/configuration:
- Reproduction steps:
- Retest result:
- Regression scope and result:
- Evidence links:
- Remaining limitations:
- Residual risk:
- Approver (if required):
- Verified by:
- Closed at:
~~~

### 19.3. Example closure for a fixed defect

~~~yaml
defect_id: DEF-284
disposition: fixed_and_verified
fix:
  commit: 7f3a2c1
  build: checkout-4.8.12
verification:
  environment: staging
  test_id: checkout.apply-coupon.invalid-expiry
  retest: passed
  regression:
    - checkout.apply-coupon.valid
    - checkout.total.recalculate
  result: passed
evidence:
  - "CI run CI-1842"
  - "test report: reports/checkout-regression.xml"
  - "trace: artifacts/DEF-284/trace.zip"
remaining_risk: none_identified_within_tested_scope
verified_by: qa-owner
status: closed
~~~

This is a synthetic example. Build, commit, test run, and evidence values in real records must point to real artifacts. The phrase `none_identified_within_tested_scope` only means no risk was found within tested boundaries—it does not assert zero absolute risk.

## 20. Example lifecycle of a defect from discovery to closure

Suppose checkout allows applying an expired coupon in a specific timezone.

### 20.1. Initial defect logging

- Expected: coupons expired under the campaign's timezone must be rejected.
- Actual: coupon was accepted at certain timestamps.
- Environment: staging, build 4.8.10.
- Data: campaign fixture with recorded expiry timestamp and timezone.
- Evidence: request/response, order summary, application logs, and test run ID.

### 20.2. Triage

Triage confirms faulty behavior, severity High since out-of-window discounts could apply. Owner is checkout team. Tests are added covering UTC, campaign timezone, and timestamps right before/after expiry.

### 20.3. Fixing and preparing retest

Developer fixes timestamp comparison logic, adds unit tests, and records commit. New build deploys to staging. QA confirms timezone config and fixture version match reproduction.

### 20.4. Retesting and regression

Original reproduction scenario passes. Regression runs:

- Active valid coupon.
- Newly expired coupon.
- Coupon expired in another timezone.
- Coupon with no expiry.
- Totals and discount calculations.
- Checkout API contract.

If regression uncovers another bug, file a separate defect and link root cause.

### 20.5. Closing the defect

Transition to Closed only after:

- Build containing fix is verified.
- Reproduction test passes.
- Approved regression scope passes.
- Evidence is saved and linked.
- No undisclosed limitations affect conclusions.
- QA verifier finishes and required approvers sign off.

If no timezone test runner exists, explicitly log the limitation; the team cannot claim every timezone was verified.

## 21. Metrics for tracking limitation and defect closure quality

| Metric | Meaning | Usage |
|---|---|---|
| Limitation count by risk | Number of limitations by risk level | Visualize unverified areas |
| Open limitation aging | Duration limitations stay open | Spot prolonged risks |
| Accepted risk expiry overdue | Waivers past review date | Return to release gate |
| Test scope completion | Portion of expected scope with outcomes | Assess test cycle completeness |
| Retest pass rate | Proportion of retests passing among executed retests | Track fix quality |
| First retest failure rate | Proportion of defects failing first retest | Spot bad fixes or environment mismatches |
| Defect reopen rate | Rate of reopened defects | Evaluate closure criteria |
| Time to verify | Time from ready-for-retest to verified | Track verification capacity |
| Time to close | Time from open to closed | Evaluate workflow efficiency |
| Deferred defect aging | Age of deferred defects | Spot defect debt |
| Closure evidence completeness | Rate of closed defects holding mandatory evidence | Control auditability |
| Regression escape rate | Related defects resurfacing post-release | Assess regression scope |

Define denominators and measurement windows consistently. Do not compare teams solely on closed defect counts without weighing severity, complexity, and evidence quality.

## 22. Checklist for documenting limitations and closing defects

### Test limitations

- [ ] Test scope, requirements, and environment defined.
- [ ] Tested and untested areas separated clearly.
- [ ] Limitations have causes and timing of emergence.
- [ ] Impact/residual risk evaluated.
- [ ] Mitigations, owners, and review dates exist.
- [ ] Exclusions or waivers have proper authority approval.
- [ ] Test conclusions stay within evidence boundaries.

### Fixed defects

- [ ] Fix has identified commit/build/version.
- [ ] Retest environment and configs match.
- [ ] Original reproduction steps re-executed.
- [ ] Expected and actual recorded.
- [ ] Passing retest backed by evidence.
- [ ] Regression scope has rationale and results.
- [ ] No unresolved related blockers remain.
- [ ] QA verifier and approver complete per workflow.

### Defects closed under other dispositions

- [ ] Duplicates point to an actively tracked canonical ticket.
- [ ] Invalid has requirements/evidence and rationale.
- [ ] Cannot Reproduce has attempt history and test conditions.
- [ ] Won't fix has risk acceptance.
- [ ] Deferred has owner, target date/release, and follow-up.
- [ ] Waivers have expiry/review dates and mitigations.
- [ ] Known issues documented in release communication when needed.

### Traceability and tracking

- [ ] Defects link test IDs, run IDs, builds, and evidence.
- [ ] Limitations link test plans/reports.
- [ ] Closure records note disposition and verifier.
- [ ] Reopening criteria defined.
- [ ] Evidence retained per retention policy.
- [ ] Metrics reflect both residual risk and closure quality.

## 23. Operational principles to remember

- Document limitations immediately upon discovery, not at the end of testing.
- Distinguish scope, limitations, exclusions, assumptions, and residual risk.
- Clearly state what was tested, what was not tested, and why.
- Never treat unexecuted tests or missing reports as passes.
- Every significant limitation needs impact, mitigation, owner, and review date.
- Authorized individuals must accept risk per governance.
- Resolved does not mean verified or closed.
- Fixed defects require retesting on the right build and environment.
- Regression scope rests on impact area and risk.
- Each disposition has distinct closure criteria and evidence.
- Cannot Reproduce does not automatically mean Invalid.
- Waivers/deferred items require expiry, owner, and follow-up.
- Retain attempt histories, evidence, and decisions for auditability.
- Reopen when fresh evidence invalidates prior closure conditions.

A trustworthy test conclusion states the boundaries of its evidence. A reliably closed defect holds a valid disposition backed by evidence proving corresponding criteria were satisfied. When both are recorded consistently, teams can make transparent release decisions, manage residual risks, and improve testing quality across every release cycle.