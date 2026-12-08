# Setting Retest and Defect Closure Criteria

**Chapter:** Defects and Incidents  
**Module scope:** `VALIDATION_TESTING_STRATEGY`

Moving a defect to fixed status does not mean the issue is resolved. The testing team must verify the fix on the right version, conditions, and data; check whether related behaviors were affected; and collect sufficient evidence to decide the defect's final status. If retest criteria are vague, defects may be closed prematurely, reopened repeatedly, or marked complete after only partial verification.

Setting retest and defect closure criteria means defining upfront the entry conditions for retesting, the verification scope, passing criteria, required evidence, and status transition rules. Criteria must align with the defect's root cause, severity, residual risk, and organizational release workflow.

This lesson covers defining retest entry conditions, designing pass/fail/blocked criteria, expanding regression checks, handling non-reproducible or partially fixed defects, and deciding when a defect can close. It also clarifies the difference between a defect's technical status and a risk-acceptance decision.

After this lesson, learners can:

- Distinguish fix status from retest results and closure decisions.
- Define entry conditions required before starting a retest.
- Translate root cause and reproduction conditions into verifiable test criteria.
- Scope retest and regression based on fix impact.
- Classify pass, fail, blocked, and inconclusive results.
- Set defect closure criteria grounded in evidence, risk, and approval workflows.
- Handle recurring defects, non-reproducible defects, duplicates, and accepted risks.
- Track history, traceability, and metrics to improve defect handling.

## 1. Distinguishing Fixing, Retesting, and Closing a Defect

A defect lifecycle spans multiple steps and roles. Collapsing these steps into a single generic state like "Done" makes it hard to tell whether a bug was fixed, tested, or approved for closure.

### 1.1. Fix

A fix is a change to source code, configuration, data, documentation, or process intended to eliminate the cause or reduce the defect's impact. Developers may mark a fix ready, but that is merely a technical claim awaiting verification.

Fix handoff information should include:

- Build, commit, or version containing the change.
- Description of root cause or confirmed cause.
- Description of the fix and affected components.
- Original reproduction conditions and required data.
- Expected behavior after the fix.
- Side risks, migrations, or configuration changes to apply.
- Checks already run by the fixer.

If the fix is not yet in the test environment or lacks version identification, retesting should not begin.

### 1.2. Retesting

Retesting verifies that the specific defect has been addressed. Testers rerun the conditions that triggered the bug and verify expected behavior. If the original bug cannot be reproduced, alternative appropriate evidence must be used, with limitations clearly noted.

Retesting answers: "Is the defect fixed under the defined conditions?" It does not itself answer whether the fix broke other features.

### 1.3. Regression Testing

Regression testing checks other behaviors that the change could affect. Scope is chosen based on impact zone, dependencies, shared data, risk level, and defect history.

For example, a total-amount bug was fixed by modifying the rounding function. Retesting verifies the originally failing order now yields the right total. Regression may also need to check multi-line orders, taxes, discounts, refunds, and payloads sent to the payment gateway.

### 1.4. Closure

Closure is the decision to transition the record to a terminal state per defect management policy. This decision rests on retest results, needed regression scope, evidence, and governance requirements such as approvals or risk acceptance.

Closing a defect does not necessarily mean zero remaining risk. For instance, a defect may close as fixed and verified, as a duplicate record, or via an accepted-risk decision. These reasons must remain distinct.

### 1.5. Decision Flow

```mermaid
flowchart TD
    A[ Fix handed off ] --> B{ Right build and retest conditions met? }
    B -- No --> C[ Keep waiting / blocked ]
    B -- Yes --> D[ Retest original defect conditions ]
    D --> E{ Retest result? }
    E -- Fail --> F[ Reopen defect or return to investigation ]
    E -- Insufficient evidence --> G[ Supplement data / checks ]
    E -- Pass --> H[ Run impact-based regression ]
    H --> I{ Closure criteria met? }
    I -- No --> J[ Log missing scope / risks ]
    I -- Yes --> K[ Close defect per workflow ]
```

The diagram shows the general flow. Defect trackers may use different status names, provided corresponding decisions and evidence are recorded.

## 2. Setting Criteria Before Retesting

Criteria should be defined before running tests to avoid shifting expectations after seeing results. Good criteria specify conditions, actions, expected outcomes, and required evidence.

### 2.1. Start from the Original Defect Description

Read the defect record and identify:

- Observed symptoms.
- Expected behavior per requirements or business rules.
- Preconditions, data, and state.
- Steps or events triggering the defect.
- Version and environment where it appeared.
- Impact and affected scope.
- Confirmed root cause or open hypotheses.

Do not rely solely on the bug title. Titles usually summarize symptoms, while reproduction conditions and root causes live in descriptions, logs, or investigation notes.

### 2.2. Turn the Defect into Verifiable Criteria

Use a template such as:

> Given **[preconditions and data]**, when **[action or event]**, the system must **[expected result]**; verified via **[state, data, or evidence]**.

Example:

> Given an order with multiple lines and a percentage discount, when computing totals and saving the order, the stored total must match the approved rounding rules; verified by re-reading stored data and inspecting the amount sent to the payment gateway.

Criteria must not merely say "no more errors" or "feature works." Such phrases omit the data, states, and evidence proving success.

### 2.3. Identify the Oracle and Source of Truth

An oracle is the basis for judging whether actual results are right. Depending on the defect, the source of truth may be:

- Approved business rules or acceptance criteria.
- Independently verified calculations.
- Data state read back from the database.
- API contracts or event schemas.
- Authorization decisions and security policies.
- Evidence from integrated systems or external providers.
- User-visible behavior across the end-to-end flow.

Never use the output of the suspected buggy implementation as your sole oracle. For instance, if the bug lives in the total-calculation function, do not call that same function to generate expected values.

### 2.4. Define Separate Pass/Fail Criteria

Criteria should specify:

- What must pass to confirm the defect is fixed.
- What deviation causes the retest to fail.
- What conditions render the test inconclusive.
- What evidence must be stored.
- Whether additional configurations, roles, or platforms require checks.

For instance, "order confirmed" is insufficient if the original bug recorded duplicate transactions. Criteria must check valid transaction count, final state, and related side effects.

## 3. Entry Conditions Before Retesting

Do not start retesting simply because the fixer clicked "Resolved." Confirm minimum entry conditions so retest results are meaningful.

### 3.1. Fix Properly Deployed

Verify:

- Build or commit containing the fix.
- Version running in the test environment.
- All related components fully deployed.
- Migrations or config changes applied if required.
- No stale builds or caches skewing results.

If the fix is not yet in the environment, the proper status is awaiting build/deployment or blocked—not retest failed.

### 3.2. Reproduction Conditions and Data Ready

Prepare data sufficient to recreate the defect:

- Required accounts, roles, and permissions.
- Records, states, or data relationships.
- Input parameters, files, or requests.
- Timestamps, timezones, or seeds if relevant.
- Dependent service states and environment configs.

Handle data per information protection policies. Use synthetic or anonymized data when appropriate; keep unnecessary secrets and personal data out of defect records.

### 3.3. Environment Meets Conditions

Check health, access permissions, dependency versions, and observability. If the environment is unstable or a needed dependency is down, the outcome may be `BLOCKED` or `INCONCLUSIVE` depending on the situation.

### 3.4. Sufficient Handoff Information

Testers must understand which root cause the fix addresses, which areas changed, and any known limitations. If critical details are missing, request clarification before expanding testing. This cuts down random probing and focuses effort on real risk.

### 3.5. Define Retest and Regression Scope

Before executing, document:

- Original defect reproduction case.
- Data or state variants to test.
- Components and flows affected by the fix.
- Mandatory regression tests.
- Configurations or platforms to check.
- Stop or scope-expansion conditions if new bugs emerge.

## 4. Building the Retest Scope

Retesting should verify the exact conditions that caused the defect plus variants needed to validate the fix mechanism.

### 4.1. Reproducing Original Conditions

Whenever possible, use the same data, state, actions, and configuration that triggered the defect. This directly verifies the problem is fixed.

If old conditions no longer exist due to data or architecture changes, describe the substitute condition and explain why it still tests the same rule.

### 4.2. Testing Boundary Values and Near Variants

Not every bug needs many variants, but consider them when the root cause involves boundaries or data combinations:

- Just below, right at, and just above thresholds.
- Empty, missing, null, or default values.
- Minimum and maximum counts.
- Relevant roles or states.
- Event ordering or repeated actions.
- Expiration instants or near-boundary timestamps.
- Relevant configs, locales, or platforms.

Select variants based on cause and risk. Do not expand indefinitely into an unrelated test suite.

### 4.3. Testing Error Paths and Alternative Branches

If the fix altered exception handling, timeouts, retries, or fallbacks, verify both success and relevant error branches. A fix can make the happy path pass while breaking behavior when an external dependency rejects or responds slowly.

### 4.4. Checking Side Effects and Integrity

For data or transaction defects, check more than displayed messages. Verify:

- Correct count of created or updated records.
- No duplicate records or orphaned states.
- Proper transactions and rollbacks.
- Events, emails, or notifications are not emitted repeatedly.
- Re-read data matches what users see.

### 4.5. Choosing the Right Test Layer

| Cause Type | Appropriate Retest Check | Evidence |
|---|---|---|
| Wrong condition or formula | Unit tests and boundary cases | Output values, branches, and independent expected value |
| Wrong API mapping | API/contract tests | Request, response, schema, and error codes |
| Wrong transaction or data | Integration tests | Committed data, rollback, and re-read state |
| Wrong access control | Role-based API/system tests | Allowed/denied actions and zero data leakage |
| Async event bug | Integration/system tests | Event order, final state, and side effects |
| Multi-component journey bug | Representative E2E | End-to-end outcome and component states |

No need to push every retest to E2E. Pick the layer that reliably verifies the cause; add end-to-end checks when the fix impacts integration flows.

## 5. Building Post-Fix Regression Criteria

A fix can affect components beyond where the defect surfaced. Regression scope should reflect the actual impact of the change.

### 5.1. Analyzing the Change Area

Identify:

- Changed files, modules, services, or configs.
- Affected APIs, events, schemas, or data.
- Callers or callees of the modified code.
- Business flows sharing logic or data.
- Historical defects with similar root causes.

### 5.2. Selecting Cases by Risk

Prioritize:

- Behaviors with severe consequences if wrong.
- Shared components or those with many consumers.
- Cases that previously caught similar bugs.
- Compatibility or migration checks.
- Checks mandated by release policy.

### 5.3. Defining Stop Conditions

If regression uncovers a serious new defect, halt or expand investigation per policy. Never mark the original defect closed while a related bug alters the release decision.

New defects can be logged separately and linked to the original defect. This keeps root causes, scope, and accountability clear.

### 5.4. Documenting Unexecuted Scope

If time or environments do not allow full regression, the report must state:

- Which cases ran and their results.
- Which cases were skipped or blocked.
- Rationale for narrowing scope.
- Residual risk.
- Authorized role approving risk acceptance.

Never infer regression is complete simply because the original defect retest passed.

## 6. Classifying Retest Outcomes

Results must reflect actual evidence. Do not force every run into "pass" or "fail" if the test could not execute or lacked sufficient basis to conclude.

### 6.1. PASS

Mark retest passed when:

- Fix was tested on the exact version.
- Failure conditions were recreated or substituted with justification.
- Expected behavior was observed.
- All assertions and post-condition data passed.
- No related deviations appeared in retest scope.
- Evidence allows others to audit the conclusion.

PASS applies only to executed scope. It does not automatically prove every config or full regression passed.

### 6.2. FAIL

Retest fails when the original bug still reproduces, outputs remain wrong, or the fix introduces related deviations. Save:

- Failing steps and data.
- Actual vs. expected results.
- Build, environment, and timestamp.
- Logs, traces, screenshots, or post-condition data.
- Reproduction rate and impact scope.

If the same defect persists, usually reopen the original record to preserve history. If a different issue emerges, file a new defect and link it if related.

### 6.3. BLOCKED

Use when testing cannot execute because external prerequisites are unready, e.g.:

- Fix not yet deployed.
- Environment or dependent service unavailable.
- Missing accounts, permissions, or data.
- Build fails to install or start.
- Infrastructure incident prevents test execution.

BLOCKED is neither PASS nor automatically a product bug. Record the blocker, the person or team responsible for unblocking, and expected retest time.

### 6.4. INCONCLUSIVE

Use when tests ran but evidence is insufficient to determine pass or fail—for instance, the defect fails to reproduce across attempts without original data, logs are missing, dependency state is unclear, or the oracle is unagreed.

INCONCLUSIVE requires follow-up actions: add logging, recreate data, clarify expected results, or design another check. Never mark it PASS just to close the ticket.

### 6.5. Inconsistent Rerun Results

If the first run fails and the next passes, do not assume the fix worked. Determine:

- Were conditions equivalent across runs?
- Is there a flaky test, race condition, or data dependency?
- Is the product defect timing-sensitive?
- Did retries leave side effects or alter state?
- Is there enough evidence to identify the cause?

Preserve full attempt history. If undetermined, classify as suspected instability or INCONCLUSIVE per process.

## 7. Defect Closure Criteria

Close a defect when the record holds enough evidence and process conditions are satisfied. Criteria scale with risk, anchored by a consistent baseline.

### 7.1. Closure Conditions After Fix and Verification

Typically required:

1. Fix identified by build/commit/version.
2. Retest of original conditions passed or approved alternative verified.
3. Impact-scoped regression completed or unexecuted portion explicitly decided.
4. No unresolved serious related defects remain.
5. Expected results, data, and evidence recorded.
6. Status and links to tests, builds, requirements, or related defects updated.
7. Authorized role confirmed closure if required.

### 7.2. Criteria by Risk Level

| Risk Level | Typical Required Evidence | Suggested Closure Conditions |
|---|---|---|
| Low | Basic retest, screenshots/logs, or test results | Original failure condition passes with no obvious related regressions |
| Medium | Retest and nearby regression, post-condition data | Defined cases pass; unexecuted scope explicitly documented if any |
| High | Reproducible retest, impact regression, integration evidence | Critical checks pass; reviewer/owner confirms when required by process |
| Very High | Full technical evidence, independent or specialist checks, proper approvals | Close only when mandatory controls finish or risk is formally accepted |

This is a reference framework. Organizations must specify approval roles and mandatory rules for security, data, finance, safety, and compliance.

### 7.3. Never Use "Fixed" as the Sole Closure Criterion

A developer-updated status signals readiness to retest, not proof of resolution. If tools use `Resolved`, `Ready for QA`, or similar, treat them as workflow handoffs for verification.

### 7.4. Closing for Other Reasons

Not every closed record is a fixed defect. Other resolutions include:

- **Duplicate:** matches another defect; link to the primary record.
- **Not a defect/As designed:** behavior matches confirmed requirements or design.
- **Won't fix/Deferred:** decision not to fix or to postpone; requires rationale and risk acceptor.
- **Cannot reproduce:** unable to reproduce; requires investigation evidence and policy-based decision.
- **Obsolete:** related feature or version is no longer supported.

Never lump these under "Fixed." Use the proper resolution or status so readers understand the nature of the decision.

## 8. Handling Special Situations

### 8.1. Defect Still Reproduces After the Fix

If original conditions still trigger the failure:

- Preserve evidence and verify the exact build.
- Check whether the fix deployed and config took effect.
- Reopen the defect or return it to the owner per workflow.
- Describe remaining deviations and any newly observed conditions.
- Never close simply because another branch passed.

If the fix treats symptoms while the root cause persists, evaluate whether closure is justified. Never treat a mitigation as a permanent fix if recurrence risk remains unacceptable.

### 8.2. Non-Reproducible Defects

Inability to reproduce does not mean the defect vanished. Data, environment, version, or timing may no longer match the original occurrence.

Handling steps:

1. Confirm build, environment, and data closely match original conditions.
2. Inspect logs, traces, telemetry, or incident evidence.
3. Try known triggers and reasonable variants.
4. Clarify implemented changes and root-cause hypotheses.
5. Record attempt counts, conditions, and reproduction limits.
6. Set INCONCLUSIVE or monitoring status if evidence is lacking.
7. Close as `Cannot reproduce` only when permitted by process and authorized roles.

For severe bugs, exercise greater caution and consider added monitoring or testing in higher-fidelity environments.

### 8.3. Fix Only Resolves Part of the Defect

If the original defect spanned multiple conditions and the fix covers only part of them, do not close the full record if remaining gaps belong to the same bug and commitment. You can:

- Keep the defect open and note what was fixed.
- Create a separate follow-up defect if the remainder has an independent cause or scope.
- Link records to preserve traceability.
- Set priority and deadline for the remainder.

### 8.4. Duplicate Defects

When two records describe the same issue:

- Pick the primary record with fuller details and history.
- Link the duplicate record to the primary one.
- Preserve additional evidence or reproduction conditions from the duplicate.
- Close the duplicate with a clear resolution.

Never delete history or close without linking, as that loses occurrence frequency and impact scope data.

### 8.5. Not a Defect

Use only when actual behavior matches confirmed requirements, design, or business decisions. Record confirmation source, requirement version, and rationale. If requirements are ambiguous or stakeholders disagree, clarify before closing.

### 8.6. Won't Fix or Deferred

A `Won't fix` or `Deferred` decision is a risk-management decision. The record must state:

- Reason not to fix or to defer.
- Impact if the defect persists.
- Potentially affected users or data scope.
- Mitigations or operational guidance.
- Authorized risk acceptor.
- Re-evaluation condition or date.

Never use this status to hide uninvestigated bugs or meet closure quotas.

### 8.7. Environment- or Configuration-Specific Defects

If a bug occurs only on one browser, OS, tenant, or config, retest must verify that exact environment and assess supported scope. Never conclude a defect is fixed just because tests pass elsewhere.

### 8.8. Defect Recurs After Closure

If a similar bug resurfaces after closure:

- Compare cause and conditions with the closed record.
- If same defect and cause, reopen or link per workflow.
- If different cause, file a new defect and link for trend tracking.
- Check why regression tests missed it.
- Update test conditions or regression scope.

## 9. Retest and Defect Closure Workflow

A workflow can follow these steps:

1. **Receive handoff:** accept defect in ready-for-retest status with build, fix description, and cause.
2. **Check entry criteria:** confirm right version, environment, data, and permissions.
3. **Review criteria:** confirm reproduction conditions, expected result, oracle, and evidence.
4. **Execute retest:** run original case and identified variants.
5. **Classify outcome:** PASS, FAIL, BLOCKED, or INCONCLUSIVE.
6. **Expand regression:** run cases by impact area, risk, and defect history.
7. **Review residual risk:** note skipped cases, related defects, and exceptions.
8. **Complete record:** attach logs, screenshots, traces, test runs, builds, and results.
9. **Decide status:** close, reopen, hold, monitor, or close under another resolution.
10. **Update traceability:** link defect to tests, requirements, changes, and related defects.

### 9.1. Example State Flow

```mermaid
stateDiagram-v2
    [*] --> New
    New --> InProgress: Analyze
    InProgress --> ReadyForRetest: Fix handed off
    ReadyForRetest --> Retesting: Entry criteria met
    Retesting --> Reopened: Retest failed
    Retesting --> Blocked: Missing env/data
    Retesting --> Regression: Retest passed
    Blocked --> ReadyForRetest: Conditions restored
    Regression --> Reopened: Related bug found
    Regression --> Closed: Closure criteria met
    Reopened --> InProgress: Investigate and fix
```

This is an example lifecycle. Tools may lack a dedicated `Retesting` state; teams must still log the corresponding activity and results.

## 10. Roles and Decision Authority

The process must define who delivers fixes, verifies them, approves closure, and accepts risk.

| Role | Responsibility |
|---|---|
| Developer/fix owner | Hands off build, cause, changes, and retest details |
| Tester/QA | Verifies defect conditions, runs retest/regression, stores evidence, recommends status |
| QA lead/test lead | Reviews scope, evidence sufficiency, and testing exceptions |
| Product owner/BA | Confirms business rules and expected results when needed |
| Security/data specialist | Reviews high-risk specialist defects |
| Incident/release manager | Coordinates incident response and release decisions per authority |
| Defect owner | Ensures accurate info, links, and status on the record |

Some organizations allow testers to close defects after passing retests; others require owner or QA lead confirmation. What matters is pre-defined authority so unauthorized individuals never accept severe risks.

### 10.1. Separating Technical Verification from Risk Acceptance

Testers can conclude that retesting passed within executed scope. Business or release authorities may have to decide whether to accept untested risk. Keep these two conclusions separate.

### 10.2. Avoiding Conflict of Duty

The fixer should not replace independent test verification when workflow requires QA confirmation. High-risk defects may require an independent reviewer or tester to preserve objectivity.

## 11. Evidence to Store Before Closure

Evidence helps others verify exactly what was tested and why the defect closed.

Include:

- Defect ID and links to requirements or incidents.
- Build/commit/version containing the fix.
- Environment, configuration, and data used.
- Executed retest and regression cases.
- Result and timestamp for each case.
- Expected result and actual result.
- Appropriate logs, traces, screenshots, videos, or post-condition data.
- Executor and confirmer if needed.
- Skipped cases, limitations, and residual risks.
- Resolution and closure rationale.

Never store unnecessary secrets, tokens, passwords, or personal data. If evidence requires sensitive data, enforce anonymization, access controls, and retention limits.

### 11.1. Evidence for Automated Checks

For automated tests, save test run ID, commit, pipeline/job, assertion report, logs, and relevant artifacts. If retried, preserve both the initial run and subsequent runs. A final green run is insufficient if the first run failed for an unexplained reason.

### 11.2. Evidence for Manual Checks

For manual tests, record steps taken, data, expected result, observed result, and screenshots/videos when helpful. Avoid writing only "tested OK" without describing scope.

### 11.3. Evidence for Non-Reproducible Defects

Record attempt counts, environment, version, data, inspected logs, and why it could not reproduce. If closing as `Cannot reproduce`, record approver and remaining limits.

## 12. Example: Closing a Total-Calculation Bug

Suppose defect `BUG-ORD-241` describes a multi-line order with a percentage discount displaying a total different from the amount sent to the payment gateway.

### 12.1. Retest Criteria

- Build with fix deployed to QA environment.
- Data includes at least three line items and discount values creating decimals.
- Rounding rules and tax/discount application order confirmed.
- On order creation, displayed total and saved total must match the independent expected value.
- Payload sent to payment gateway must carry the same amount and currency.
- No duplicate transaction or line-item records created.

### 12.2. Impact-Based Regression

- Single line item with integer values.
- Multiple line items at rounding boundaries.
- Orders with shipping fees and taxes.
- Order cancellation and refund based on saved total.
- Order preview API and order creation API.

### 12.3. Results

Retest passes when the order reproducing original conditions produces the right total, re-read data and payload match, and no duplicate side effects occur. Regression must pass within defined scope or have explicit decisions for unexecuted parts.

### 12.4. Closure Decision

If all mandatory criteria pass, evidence is saved, and no serious related bugs remain, the authorized role closes the defect as `Fixed`. If the payload is right but refund data stays wrong, do not close if that behavior lies within the fix's impact scope; expand investigation or file a linked defect.

## 13. Example: Closing an Authorization Defect

Suppose defect `BUG-AUTH-078` lets user A view user B's profile by changing the ID in the URL.

### 13.1. Retest Criteria

- User A can read their own profile and is allowed.
- User A reading B's profile must be denied per policy.
- User A cannot edit, delete, or export B's data.
- Responses disclose no sensitive info.
- Support or admin role permissions checked against the approved permission matrix.
- Tested at the API or server-side enforcement point, not merely hiding a UI button.

### 13.2. Regression and Closure Criteria

Run checks across tenants, owners, roles, and shared endpoints. For security defects, store sanitized requests/responses, test role accounts, versions, and check results. Close only when mandatory checks pass and authorized roles confirm per organizational security policy.

## 14. Metrics Tracking Defect Closure Quality

Metrics help evaluate the process, but must be read in context and never used to pressure premature closures.

- **First-pass retest pass rate:** reflects fix readiness and handoff quality, not an individual KPI.
- **Reopen rate:** reopened defects over total closed defects in the period.
- **Recurrence rate:** defects with identical or similar causes reappearing after closure.
- **Handoff-to-retest lead time:** reflects queues and testing capacity.
- **Detection-to-closure time:** analyze by severity and wait time.
- **Missing-evidence closure rate:** closed records lacking required builds, test runs, or results.
- **Blocked/inconclusive rate:** spots environment, data, or investigation issues.
- **Scoped regression completion rate:** reflects execution of committed checks.

### 14.1. Interpreting Metrics Properly

A high first-pass retest rate may indicate strong fixes, or overly narrow retest criteria. A high reopen rate may reflect incomplete fixes or poor handoffs. Short closure times mean nothing if records lack evidence or unreviewed risks remain.

Analyze trends by defect type, severity, component group, and environment. The goal is improving fix quality and verification workflows, not optimizing a single number.

## 15. Common Mistakes

### 15.1. Closing Immediately When Marked Fixed

That marks handoff for retest, not proof the defect is resolved. Verify on the right build and conditions.

### 15.2. Rerunning Only the Exact Initial Step

Reproduction conditions must be checked, yet fixes can impact adjacent branches. Select variants and regression based on cause and risk.

### 15.3. Using an Untrusted Expected Result

If expected values come from the same buggy logic, tests can falsely pass. Use requirements, business rules, or verified independent calculations.

### 15.4. Treating Non-Reproducibility as Fixed

Non-reproducibility may stem from missing data or environment differences. Preserve evidence, test appropriate conditions, and use distinct workflow resolutions.

### 15.5. Skipping Regression After Retest Passes

Retesting verifies only the original bug. If the fix touched shared logic, verify related behaviors before closing per defined criteria.

### 15.6. Closing Despite Unrecorded Blocked Tests

BLOCKED is not PASS. If closing under a risk-acceptance decision, record untested scope, mitigations, and approver.

### 15.7. Using One Closure Status for Every Reason

Fixed, Duplicate, Not a defect, Deferred, and Cannot reproduce carry distinct meanings. Use the right resolution to preserve history.

### 15.8. Omitting Evidence or Traceability Links

A note saying "tested" is insufficient to audit decisions later. Save test runs, builds, data, results, and links to related requirements/defects.

### 15.9. Closing Defects to Meet KPIs

Closed-bug quotas incentivize premature closure. Evaluation must consider evidence quality, reopen rates, recurring bugs, and post-release risk.

## 16. Retest Criteria and Closure Record Templates

### 16.1. Retest Criteria Template

| Field | Content to Fill |
|---|---|
| Defect ID | Unique identifier |
| Build/commit | Version containing fix |
| Cause | Confirmed cause or hypothesis to test |
| Entry conditions | Environment, data, state, and permissions |
| Reproduction case | Test or steps reproducing original defect |
| Expected result | Behavior and data to achieve |
| Variants | Boundary values, roles, configs, or event orders |
| Regression | Related cases to run |
| Evidence | Logs, traces, screenshots, payloads, or re-read data |
| Pass/fail criteria | Clear conclusion conditions |

### 16.2. Closure Decision Template

| Field | Content to Record |
|---|---|
| Retest outcome | PASS/FAIL/BLOCKED/INCONCLUSIVE |
| Regression | Executed set and results |
| Build/environment | Verified version and configuration |
| Evidence | Links to test runs and artifacts |
| Untested scope | Deferred cases, reasons, and limits |
| Residual risk | Impact if untested area fails |
| Resolution | Fixed/Duplicate/Not a defect/Deferred/Cannot reproduce or workflow value |
| Confirmer | Executor and approver if needed |
| Closure date | Timestamp of decision |

## 17. Pre-Closure Review Checklist

Before transitioning a defect to closed, verify:

- [ ] Fix is present in the right build and environment.
- [ ] Cause and scope of change are understood.
- [ ] Reproduction conditions or alternative verification method are described.
- [ ] Expected result has a trusted source and independent oracle when needed.
- [ ] Data, permissions, configuration, and dependencies are ready.
- [ ] Retest verified original failure behavior.
- [ ] Cause-relevant variants were checked.
- [ ] Impact- and risk-scoped regression finished or has an exception decision.
- [ ] No serious unresolved related defects remain.
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE outcomes are properly classified.
- [ ] Evidence, build, test runs, and links are saved.
- [ ] Untested scope and residual risks are explicitly recorded.
- [ ] Resolution reflects the true closure reason.
- [ ] Authorized role confirmed if required by process.

## 18. Conclusion

Defining clear retest and closure criteria ensures defect status reflects real evidence. Handing off a fix is only the start; testers must verify the exact build, recreate failure conditions, validate results against a trusted oracle, and expand regression based on change impact.

Defects should close under the right resolution only when mandatory conditions pass, evidence is saved, and residual risks are resolved or accepted by proper authority. Distinguish PASS, FAIL, BLOCKED, and INCONCLUSIVE; handle non-reproducible, duplicate, won't-fix, and recurring defects separately. A strong closure process avoids chasing closed-ticket counts and ensures every decision is traceable, explainable, and auditable.
