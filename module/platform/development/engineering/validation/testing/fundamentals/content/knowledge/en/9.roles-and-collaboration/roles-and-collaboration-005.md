# Communicating Defects Based on Evidence and Product Behavior

**Chapter:** Roles and Collaboration  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why defect reports must describe product behavior and observable evidence rather than judgments about people.
2. Identify essential information in a defect report: preconditions, environment, data, reproduction steps, expected, actual, frequency, impact, and evidence.
3. Distinguish symptoms, failures, defects, suspected causes, and verified causes when communicating with different roles.
4. Classify severity and priority using justified criteria; participate in triage and agree on next actions.
5. Communicate disagreements professionally, ask clarifying questions, present evidence, and update conclusions when new information arrives.
6. Track a defect from discovery through fix, retest, regression, closure confirmation, or risk-acceptance decision.

## 1. Why Does How We Communicate Defects Matter?

Imagine a tester discovers that customers with a cart of exactly 200,000 VND do not receive a promo code discount, even though approved rules state the code applies from 200,000 VND. A message like "Discount is coded wrong, dev didn't do it carefully" does not help the team understand the issue. Recipients do not know which data triggers the bug, which environment failed, what the expected result is, how to reproduce it, or how customers are affected.

A more helpful report states:

> On the current staging build under test, with a cart subtotal of 200,000 VND and valid code GIAM10, applying the code returns a 0 VND discount. Per approved business rules, the discount must be 20,000 VND. The bug reproduces at the exact threshold value; values of 199,999 VND and 250,000 VND produced the expected results in this test run.

This message gives the developer the data and conditions to reproduce, gives the business analyst a rule to cross-check, gives the test lead scope information, and gives decision-makers a basis to assess risk.

**Defect communication is the process of sharing evidence about the discrepancy between actual behavior and required behavior, along with its impact and needed next steps.** The goal is to help the team understand the problem accurately, fix it in the right place, verify effectiveness, and reduce the chance of recurrence.

A good defect report does not need fancy prose. It needs to be accurate, reproducible, separate facts from hypotheses, and clear enough for others to act on.

## 2. Communicating Based on Product Behavior

### 2.1. Describing What Was Observed

When an issue is spotted, start with observable details:

- What did the user do?
- What data did the system receive?
- What were the preconditions and initial state?
- What did the system return, display, store, or emit?
- Which test basis supports the expected result?
- When, on which version, and in which environment did the discrepancy appear?

A description like "clicking Save returns to the previous screen, yet the profile is not updated" is more useful than "the Save feature is broken." The first identifies specific behavior and opens paths to inspect UI, API, storage, and state.

### 2.2. Separating Facts, Interpretations, and Hypotheses

| Information Type | Example | How to Present |
|---|---|---|
| **Observed fact** | API returned status 500 on build X in staging when sending payload Y. | Record directly with evidence and timestamp. |
| **Expected per basis** | Per criterion AC-12, an authorized user must be able to update a valid profile. | Cite source, version, or basis link. |
| **Interpretation** | The outcome appears not to satisfy AC-12. | State clearly that this is an assessment based on the two recorded facts. |
| **Causal hypothesis** | The API may still be using the old schema after migration. | Label as hypothesis; propose how to verify. |
| **Verified conclusion** | Build X calls schema v1 while the service deployed schema v2; control test confirmed wrong mapping. | Conclude only when sufficient supporting evidence exists. |

Do not write hypotheses as proven facts. If you only see a blank page, you cannot yet conclude whether the cause is JavaScript, API, or database. Record the symptom, relevant logs, and hypotheses to investigate.

### 2.3. Distinguishing Failure and Defect

In everyday conversation, people often call everything a "bug." Still, distinguishing concepts helps target the right fix:

- **Failure:** observable incorrect behavior when the system runs, e.g., a user is charged the wrong total.
- **Defect:** a flaw in code, requirements, design, configuration, or related artifacts that can cause a failure.
- **Error:** a human mistake in action or judgment that can contribute to creating a defect.
- **Root cause:** the deeper causal factor explaining why the issue formed and escaped control measures.

Testers typically detect failures first. Identifying the exact defect and root cause may require joint investigation. An initial report does not need to wait until the exact buggy line of code is known; a discrepancy against the test basis and enough evidence for others to verify is sufficient.

## 3. Roles and Responsibilities in Defect Communication

Quality is a shared responsibility. Each role brings a different perspective and holds distinct responsibilities in resolving issues.

| Role | Contribution During Communication | Common Responsibilities |
|---|---|---|
| **Tester / QA** | Reproduces failures, cross-checks test basis, collects evidence, evaluates test scope. | Writes clear reports, preserves reproduction data, retests, and runs regressions. |
| **Developer** | Analyzes code, logs, states, dependencies, and recent changes. | Identifies defect mechanism, proposes fixes, provides builds and necessary technical details. |
| **Business Analyst / Product Owner** | Clarifies business rules, user priorities, and acceptance criteria. | Confirms expected results, business impact, and behavioral scope decisions. |
| **Test Lead / QA Lead** | Coordinates triage, reviews risks, dependencies, and testing resources. | Keeps defect information consistent; tracks decisions and residual risks. |
| **Project Manager / Delivery Lead** | Evaluates impact on schedule, scope, and team coordination. | Coordinates resources and communicates release status. |
| **Operations / SRE** | Provides logs, metrics, traces, infrastructure status, and deployment history. | Helps isolate incidents, mitigate impact, and monitor post-deployment. |
| **Support / Customer Success** | Shares user scenarios, report frequency, and severity of customer impact. | Records real cases and guides users per agreed decisions. |
| **Security / Privacy** | Evaluates access risks, data exposure, authentication, and sensitive data handling. | Guides proper response when issues involve security or privacy. |

One person may cover multiple roles in a small team. What matters is knowing who has authority to confirm rules, who fixes the product, who verifies the fix, and who accepts residual risk.

### 3.1. Distinguishing Accountability from Blame

Defects can originate from ambiguous requirements, design, code, configuration, data, dependencies, or operational conditions. Finding the cause is not meant to judge an individual's character.

Blameless communication means:

- Focusing on behaviors, conditions, decisions, and control barriers.
- Letting stakeholders share facts without being labeled.
- Examining why the system/process allowed the defect through.
- Still clearly assigning an owner, action item, and deadline for resolution.

Blameless does not mean unaccountable. Accountability is shown through concrete actions and verifying outcomes.

## 4. Structure of an Actionable Defect Report

A report must contain enough information for others to reproduce, evaluate, and act. The following structure can be used.

### 4.1. Short Title Accurately Describing the Failure

A good title usually names the subject, condition, and wrong outcome.

| Weak Title | Better Title |
|---|---|
| Payment bug | Order transitions to PAID when gateway returns PENDING |
| Cannot log in | User with expired token can still access profile page via API |
| Promo code error | GIAM10 does not apply when cart subtotal is exactly 200,000 VND |
| App freezes | Order history screen becomes unresponsive after loading 100 records on test device X |

Avoid titles like "Bug," "Issue," "Doesn't work," or guessing unverified root causes.

### 4.2. Essential Fields

| Field | Content to Record | Purpose |
|---|---|---|
| ID and title | Unique identifier, brief summary | Traceability and discussion |
| Version/build | Build, commit, or release version | Identify product scope |
| Environment | Local, QA, staging, sandbox, production; relevant configs | Reproduce exact conditions |
| Actor and permissions | Role, account state, access rights | Distinguish permission-based behavior |
| Preconditions | Required system state and data | Establish context |
| Reproduction steps | Sequential, specific, repeatable steps | Enable others to verify |
| Input data | Key values, test identifiers, data states | Recreate the failure |
| Expected | Correct outcome per test basis | Baseline for comparison |
| Actual | Observed real outcome | Describe the discrepancy |
| Frequency | Always, intermittent, once; run counts | Assess reproducibility |
| Evidence | Screenshots, short videos, logs, responses, traces, test results | Support investigation |
| Impact | Users, data, money, security, operations | Assess severity |
| Related basis | Requirement ID, AC, API contract, design | Define expected |
| Links | Tickets, test cases, fix PR/build, incidents | Track lifecycle |

Not every defect requires equal detail across all fields. However, version/environment, reproduction steps, expected, actual, and minimum evidence are generally indispensable.

### 4.3. Writing Repeatable Reproduction Steps

Reproduction steps must be specific and avoid relying on the reporter's tacit knowledge.

Insufficient example:

1. Open app.
2. Try paying.
3. Got error.

Clearer example:

1. Log in with a verified test account that has no pending payment orders.
2. Create a cart with item subtotal 200,000 VND and shipping fee 20,000 VND.
3. Ensure code GIAM10 is active in staging data.
4. Open the checkout page and enter code GIAM10.
5. Select "Apply."
6. Record displayed discount, total in UI, and values returned from the order API.

**Expected:** discount 20,000 VND, total payable 200,000 VND, per confirmed rule AC-PROMO-03.

**Actual:** discount 0 VND, total payable 220,000 VND in both UI and API.

Good reproduction steps let others know exact initial state, data, and observation points. If pre-staged data is needed, state how to create it or provide the test data ID.

## 5. Collecting and Presenting Evidence

Evidence turns a report from subjective opinion into verifiable information. Pick evidence suited to the failure type.

### 5.1. Types of Evidence

| Type | When to Use | How to Use |
|---|---|---|
| Screenshot | Visual defects, messages, layout, UI state | Capture the exact state and mask sensitive info |
| Short video | Bugs depending on sequence or timing | Record only needed steps; avoid capturing out-of-scope data |
| Request/response | API, validation, mapping, status codes | Redact tokens, cookies, personal data; retain status codes and relevant fields |
| Application logs | Exceptions, code branches, dependency errors | Include timestamp, build, correlation ID; avoid logging secrets |
| Distributed trace | Flows spanning multiple services | Keep trace ID/span ID and step timings |
| Database state | Persistence mismatches, duplicate rows, inconsistent states | Use read queries in permitted environments; never alter data to tidy up evidence |
| Test execution report | Repeatable errors, automated results | Record test ID, environment, run, and artifacts |
| Metrics/dashboards | Error rates, latency, resources, blast radius | Specify time window, filters, and units |
| Sample files | Import/export, reports, batch data | Use synthetic data and keep minimal reproduction files |

### 5.2. Evidence Must Have Context

A screenshot of an error message does not show which build, account, data, or prior actions occurred. A log with a stack trace lacking timestamp and correlation ID cannot be linked to a request. Pair evidence with:

- Version and environment.
- Timestamp and timezone.
- Test case or ticket ID.
- Anonymized test data.
- Reproduction steps and observed outputs.

For one-time occurrences, record attempt counts and non-reproducing runs. Do not strip passing runs from the context, as they help assess failure stability.

### 5.3. Protecting Data and Access Credentials

Never attach passwords, access tokens, refresh tokens, session cookies, secrets, full card numbers, or unnecessary personal data to tickets or chats. Before sharing:

- Replace real data with synthetic data or mask/redact sensitive parts.
- Retain fields needed for analysis such as status, error type, synthetic transaction ID, and correlation ID.
- Use storage channels with appropriate access permissions.
- Do not publicly post logs or videos containing customer data.
- If data exposure or unauthorized access is suspected, report via information security procedures instead of sharing widely.

### 5.4. Evidence Does Not Replace the Test Basis

A screenshot proves the system displays a 220,000 VND total, but does not by itself prove expected must be 200,000 VND. Expected must come from confirmed business rules, contracts, or criteria. A report needs both sides: **an authoritative basis defining correctness** and **evidence of actual behavior**.

## 6. Severity and Priority: Evaluating Impact and Urgency

These two concepts are frequently confused.

- **Severity:** the degree of impact a defect has on functionality, data, users, security, or operations.
- **Priority:** the urgency and order in which the defect should be addressed in the work plan.

A high-severity defect often warrants high priority, yet the two do not always match. For example, a severe bug in an upcoming feature may be prioritized immediately; a medium-severity bug affecting a major customer event tomorrow may also have its priority raised based on context.

### 6.1. Illustrative Severity Scale

| Level | Description | Example |
|---|---|---|
| **Critical / Blocker** | Causes severe data loss, widespread wrong transactions, sensitive data exposure, unusable system, or unacceptable risk | Many customers charged twice; regular users can view other accounts' data |
| **High / Major** | Key business function fails with no reasonable workaround, or major impact on a user group | Cannot complete payment in the main flow |
| **Medium / Moderate** | Function is impaired with limited scope or an acceptable workaround exists | One special promo code fails while other payment methods still work |
| **Low / Minor** | Small impact, mostly cosmetic or rare situations, no significant business effect | Minor label misalignment that does not impede actions |

Specific level names and criteria must follow project conventions. Do not treat this illustrative table as universal policy for every product.

### 6.2. Evaluating Priority

When setting priority, consider:

- Severity and number of affected users.
- Whether the feature sits on a critical flow or release milestone.
- Whether a safe workaround exists, and at what cost.
- Failure frequency and reproducibility.
- Data, financial, legal, security, and reputational risks.
- Dependencies on other teams and cost of delay.
- Ability to roll back, disable a feature flag, or mitigate impact.

### 6.3. Do Not Use Reproduction Count as the Sole Metric

A security bug may be hard to reproduce yet carry severe impact. A UI alignment bug may occur every time yet carry low impact. Severity must be based on impact; frequency and reproducibility are supporting inputs, not the sole determinant.

## 7. Triage: Reviewing Together and Deciding Next Steps

**Defect triage** is a collaborative activity where relevant roles review reports, confirm issues, assess levels, and agree on resolution paths.

### 7.1. Goals of a Triage Session

1. Confirm the report has enough information and genuinely deviates from the test basis.
2. Determine affected scope and risk.
3. Classify severity and priority per conventions.
4. Decide whether to fix now, add to backlog, investigate further, or conditionally accept risk.
5. Assign an owner and target timeline.
6. Define retest, regression, and defect-closure evidence requirements.

### 7.2. Practical Triage Sequence

| Step | Question | Desired Outcome |
|---|---|---|
| 1. Intake | Can the report be understood and reproduced? | Request specific missing details if incomplete |
| 2. Confirm basis | Does expected have a trusted source? | Confirm or open a business question |
| 3. Reproduce/control | Does the failure occur under described conditions? | Record result, environment, and frequency |
| 4. Assess impact | Which users, data, and flows are affected? | Scope and severity |
| 5. Prioritize | When should it be addressed and why? | Priority and related release decision |
| 6. Assign | Who investigates/fixes/verifies? | Owner, deadline, dependencies |
| 7. Follow up | Which tests are needed after fixing? | Retest, regression, and closure criteria |

### 7.3. Possible Decisions

- **Confirmed defect:** verified as a defect and assigned for fixing.
- **Need more information:** missing data or basis; specify exactly what is needed.
- **Need clarification:** requirements are unclear or conflicting; route to authorized owner to clarify.
- **Duplicate:** matches an existing ticket; link to original ticket and attach new evidence if helpful.
- **Cannot reproduce:** not yet reproduced; preserve attempted details and conditions rather than assuming the report is wrong.
- **Change request / enhancement:** current behavior matches the test basis, yet a new change is desired; route to the appropriate workflow.
- **Won't fix / accepted risk:** not fixing within current scope; record reason, approver, scope, and mitigations.

Do not use "Not a bug" to hastily dismiss an unclear report. If it is a requirement misunderstanding, cite the basis and explain the right behavior. If the requirement is undefined, open a clarification item.

## 8. Communicating During Disagreements

Disagreements can arise when testers and developers interpret expected differently, when user reports differ from specifications, or when the team disagrees on severity. Resolve them using facts and purposeful questions.

### 8.1. Communication Process

1. **State the disagreement:** "The expected result of this test differs from the API response."
2. **Present the basis:** cite the requirement/AC, version, or approved decision.
3. **Present evidence:** request/response, data, build, logs, and reproduction steps.
4. **Ask a concrete question:** "Should status PENDING count as paid or merely awaiting confirmation?"
5. **Run a control check:** test the same data on another version or environment if it helps distinguish hypotheses.
6. **Record the decision:** who confirmed, which basis applies, and which tests need updating.

### 8.2. Example of Professional Communication

**Scenario:** The developer believes the promo code works properly because orders over 200,000 VND receive discounts.

**Basis-backed communication:**

> I tested 199,999 VND, 200,000 VND, and 250,000 VND on the same build. Both 199,999 and 250,000 behaved as expected; specifically 200,000 did not receive the discount. AC-PROMO-03 states "from 200,000 VND and above." Could you check the conditional branch at the exact boundary value? If the rule changed, I need to update expected per a new decision from the Product Owner.

This message presents facts, cites the source, and proposes a specific verification step. It does not assert the cause before the developer investigates.

### 8.3. When the Developer Cannot Reproduce

Do not jump straight to arguing "my machine is broken." Check together:

- Are build, configuration, feature flags, and data identical?
- Do the accounts share the same role, permissions, and state?
- Are there differences in time, timezone, cache, or stale data?
- Does the failure depend on load, concurrency, action sequence, or timing?
- Do logs/traces share the same correlation ID?
- Does the test rely on data altered by a previous run?

If still non-reproducible, record attempted conditions, attempt counts, environments, and evidence. Controlled extra logging, canary monitoring, or waiting for operational data may be needed. "Cannot reproduce yet" is a state of knowledge, not proof that the failure did not occur.

### 8.4. When Expected Is Unclear

If sources conflict, do not ask the developer to fix it based on the tester's guess. Instead:

- Quote both sources and highlight the discrepancy.
- Explain the impact of each interpretation.
- Ask the Product Owner/Business Analyst or contract owner to decide.
- Mark status as awaiting clarification and note release risk.
- After the decision, update related test cases and reports.

## 9. Defect Lifecycle and Status Transitions

Status names vary across tools. What matters is that meanings and transition conditions are clear.

~~~mermaid
flowchart TD
    A["New: detected and logged"] --> B["Triage: review and classify"]
    B --> C{"Decision"}
    C -->|Confirm defect| D["Assigned / In Progress"]
    C -->|Missing basis| E["Need Info / Clarification"]
    C -->|Duplicate| F["Duplicate + link original ticket"]
    C -->|Not reproduced| G["Cannot Reproduce / investigate further"]
    C -->|Accept risk| H["Accepted Risk / Won't Fix"]
    E --> B
    G --> B
    D --> I["Fixed: fix/new build available"]
    I --> J["Retest"]
    J -->|PASS| K["Regression / impact assessment"]
    J -->|FAIL| D
    K -->|Meets criteria| L["Closed"]
    K -->|Other failure found| D
~~~

### 9.1. Transition Conditions

| Status | Meaning | Conditions / Notes |
|---|---|---|
| New/Open | Newly created report | Meets minimum info to review |
| Triaged | Classified with handling direction decided | Severity, priority, owner, or waiting reason is clear |
| Assigned | Owner assigned | Scope and target timeframe defined |
| In Progress | Currently investigating or fixing | Key findings updated |
| Fixed/Resolved | Fix provided | Build/commit and change description recorded |
| Ready for Retest | Ready to re-verify | Environment, data, and deployment notes ready |
| Reopened | Failure persists or recurs under related conditions | New evidence and reopen reason recorded |
| Closed | Closure criteria met | Retest/regression passed or documented acceptance decision recorded |
| Deferred | Postponed | Reason, owner, and revisit conditions recorded |

Never close a defect merely because a developer moved it to Fixed. Testers must verify the fix on the proper build and inspect impacts on related flows.

## 10. Retest, Regression, and Closure Confirmation

### 10.1. Retest to Verify the Fix

Retesting re-runs the exact conditions that previously triggered the failure, using corresponding data and test basis. Record:

- Build/commit containing the fix.
- Environment and configuration.
- Test case and data.
- New expected/actual results.
- Post-fix evidence.

If the failure no longer appears, retest PASSES within the executed scope. Do not phrase this as "proven bug-free."

### 10.2. Regression to Check Unintended Impacts

A fix can alter other branches. For the promo code, beyond checking the exact 200,000 VND threshold, test 199,999 VND, 200,001 VND, maximum discount cap, expired codes, stacked promotions, and totals passed to payment.

Regression scope is selected via impact analysis:

- Modified components and functions.
- Shared components or related dependencies.
- Business flows sharing the same rules.
- Affected APIs, schemas, or data.
- Historical risk areas or regions with similar past defects.

### 10.3. When Can It Be Closed?

It can be closed when:

1. The fix's version is identified and deployed to the appropriate test environment.
2. The original test case passes against a justified expected result.
3. Risk-scoped regression is complete, or unexecuted parts are explicitly documented and decided.
4. Evidence is saved and linked to the defect.
5. No major unresolved questions remain about impact or data state.

If the team accepts risk instead of fixing, record the authorized approver, reason, scope, review deadline, and mitigations. Do not equate that decision with the defect being fixed.

## 11. Complete Defect Report Template

Illustrative scenario: promo-code feature fails to apply at the exact threshold.

~~~text
ID: PROMO-142
TITLE:
  GIAM10 does not apply when cart subtotal is exactly 200,000 VND

ENVIRONMENT:
  Staging, Web build 2.8.14, API build 2.8.14
  Code GIAM10 active in test data

PRECONDITIONS:
  Test account with purchasing permission
  Cart item subtotal 200,000 VND
  Shipping fee 20,000 VND
  No other promotions applied

STEPS:
  1. Open checkout page
  2. Enter code GIAM10
  3. Select Apply
  4. Record discount and total on UI/API

EXPECTED:
  Per AC-PROMO-03 v1.2, 10% discount on item subtotal
  Discount 20,000 VND; total payable 200,000 VND

ACTUAL:
  Discount 0 VND; total payable 220,000 VND

FREQUENCY:
  Reproduced 5/5 times under identical conditions
  199,999 VND and 250,000 VND gave expected results in this check

EVIDENCE:
  Screenshot with account info masked
  Request/response with tokens and personal data removed
  Correlation ID: test-promo-142
  Test execution: ENR/PROMO boundary suite

IMPACT:
  Eligible customers may miss promotions
  Affected production order scope: undetermined

SEVERITY / PRIORITY:
  Proposed Medium / High; pending triage per project convention

HYPOTHESIS:
  Comparison condition may exclude exact threshold value
  Root cause unverified at report time

REQUESTED ACTION:
  Verify boundary condition, assess scope, provide fix build,
  and guide retest/regression
~~~

This template intentionally separates **proposed severity/priority** from the triage decision and **hypotheses** from verified root causes. As new data arrives, update the ticket rather than keeping outdated conclusions.

## 12. Communicating Defects Across Work Channels

Choose channels suited to urgency, sensitivity, and traceability needs.

| Channel | Best When | How to Use |
|---|---|---|
| Issue/bug tracker | Tracking lifecycle and decisions | Store standard report, owner, severity, priority, build, and evidence |
| Team chat | Fast coordination or flagging a new ticket | Send ID, brief impact, questions/needed actions; link back to ticket |
| Triage meeting | Multiple roles needed to decide or resolve disagreement | Prepare data, timebox, record decisions and owners |
| Incident channel | Production incident needing rapid response | Prioritize impact mitigation, timeline, coordinator, and status updates |
| Pull request/review | Discussing specific technical changes | Link defect, describe fix and proving tests |
| Release report | Summarizing risks and release conditions | List open defects, impacts, workarounds, and acceptance decisions |

Do not leave the entire resolution history inside chat. Decisions, evidence, and statuses must live where the team can trace them later.

### 12.1. Example Short Chat Message Linking to a Ticket

~~~text
I just filed PROMO-142: GIAM10 is not applied at exactly 200,000 VND subtotal on staging build 2.8.14.

Reproduces 5/5 times; expected per AC-PROMO-03 v1.2 is 20,000 VND discount, actual is 0 VND. Ticket includes repro steps, redacted request/response, and correlation ID.

Could Order/Promotion team check the boundary condition and let us know which build will have the fix for retesting? Severity/priority pending triage.
~~~

### 12.2. Example Update When Not Yet Reproducible

~~~text
Update PROMO-142:
  On staging build 2.8.15, the team has not reproduced with current data.
  Tried 10 runs on test account A; all returned expected results.
  No anonymized production data available yet for comparison.

Proposal:
  Check config differences and promo code data change history.
  Keep ticket in investigating state; do not close until original conditions are reproduced.
~~~

## 13. Monitoring Communication Quality and Continuous Improvement

Tester quality should not be judged solely by the number of defects filed or rejected by developers. Metrics must be interpreted in context.

| Metric | Meaning | Limits to Remember |
|---|---|---|
| Rate of defects with minimum info | Report quality and reproducibility | Does not measure all aspects of accuracy |
| Time from discovery to triage | Speed of review and decision-making | Must factor in urgency and work schedules |
| Reopened rate | May indicate incomplete fixes or flawed retests | May also stem from changing requirements or different environments |
| Defect leakage | Issues found after expected testing phase | Depends on how scope and discovery sources are defined |
| Resolution time by severity | Responsiveness by impact level | Do not optimize time by closing tickets prematurely |
| Duplicate/invalid rate | Clarity of process and test basis | Analyze reasons; do not use to discourage filing reports |

A mature team uses metrics to spot areas to improve: missing bases, unstable environments, slow triage, lacking observability, or unclear retest rules. Metrics must not become targets that make people avoid reporting issues or downgrade severity to look good.

### 13.1. Learning from Recurring Defects

When a failure class appears repeatedly:

1. Group tickets by feature, cause, trigger condition, and touchpoint.
2. Identify common patterns: missing boundary tests, unclear contracts, flawed retries, migrations, or configurations.
3. Choose improvement actions: checklists, automated tests, updating the test basis, monitoring, or design changes.
4. Assign an owner and deadline.
5. Measure effectiveness via recurring defects, early detection, and operational impact.

## 14. Common Pitfalls in Reporting and Communication

| Mistake | Consequence | How to Improve |
|---|---|---|
| Vague title | Hard to search, hard to triage | Name subject, condition, and wrong result |
| Attaching only a screenshot | Unknown steps and triggering data | Add environment, repro steps, expected/actual |
| Expected lacks a basis | Triggers subjective arguments | Link exact requirement, AC, or contract version |
| Asserting root cause before investigating | Misdirects fixing effort | Separate facts and hypotheses |
| Using personal-blame phrasing | Hurts collaboration and masks systemic causes | Describe behavior, conditions, and evidence |
| Omitting frequency | Hard for others to gauge stability | Record attempts, passes, and failures |
| Attaching sensitive data | Creates security/privacy risk | Use synthetic data, mask fields, use access-controlled channels |
| Closing immediately upon a fix commit | May miss lingering failures or regressions | Retest on fix build and check related scope |
| Treating "Cannot Reproduce" as "no bug" | Overlooks environment/timing-dependent flaws | Save tried conditions and continue targeted investigation |
| Failing to update ticket after decisions | Stale info causes misunderstandings | Record decision-maker, rationale, build, and next steps |

## 15. Practice Exercises

### Exercise 1 — Rewriting an Evidence-Lacking Report

**Original report:** "Payment doesn't work. Dev please check."

List missing details and rewrite it into a short actionable report. Assumed scenario: on staging, test account has a 350,000 VND cart; clicking Pay leaves the UI stuck on "Processing"; initiation API returns 202 with transaction state PENDING; after 60 seconds the order still has not changed state. Per requirements, orders transition to PAID only upon final transaction confirmation.

**Suggested Answer:**

- Missing: build, browser/device, timestamp, data, preconditions, request ID, logs/traces, attempt count, expected result, and requirement source.
- Title: "Order remains pending after payment initiation returns PENDING on staging."
- Expected: order remains pending until final confirmation arrives; do not transition to PAID solely on HTTP 202.
- Actual: UI stays on "Processing" past 60 seconds; no callback/reconciliation info yet.
- Hypotheses: callback did not arrive, callback was rejected, or state-sync job has not run. Check trace/webhook; do not conclude root cause yet.

### Exercise 2 — Severity or Priority?

**Scenario A:** A secondary button on an admin page is slightly misaligned without blocking actions.  
**Scenario B:** Some customers can view invoices of other accounts via API if they know the ID.  
**Scenario C:** A logo display bug on tomorrow's major launch event page, without affecting functionality.

Propose relative severity and priority and explain your reasoning.

**Suggested Answer:**

- A: Low severity; usually low priority unless special accessibility or branding rules apply.
- B: Very high severity due to privacy risk; urgent priority, requiring immediate handling and incident assessment per security procedures.
- C: Low functional severity; priority may be higher due to event timing and communications impact. Exact levels follow project conventions.

### Exercise 3 — Handling Disagreement in Triage

**Scenario:** Tester reports a bug when a PENDING order does not display as PAID. Developer argues the API returned HTTP 200 so processing succeeded. Business docs state it moves to PAID only after final gateway confirmation.

Draft three points to raise in triage and identify evidence to collect.

**Suggested Answer:**

1. Cite basis: HTTP 200 is a transport outcome; business state PENDING differs from PAID per approved docs.
2. Present evidence: response body, DB state, webhook/transaction query, timeline, and correlation ID.
3. Propose verification: state-transition rules, callbacks, and reconciliation flow; update expected only if the business owner approves a change.

## 16. Self-Check Questions

**Question 1.** What must a good defect report include besides a screenshot?  
**Answer:** Environment/version, preconditions, data, reproduction steps, expected, actual, frequency, test basis, and relevant evidence.

**Question 2.** Does a tester need to know the root cause before creating a defect report?  
**Answer:** No. They can report the reproducible failure and evidence; root cause is the subject of follow-up investigation.

**Question 3.** How do severity and priority differ?  
**Answer:** Severity reflects degree of impact; priority reflects urgency and processing order based on context.

**Question 4.** If a developer cannot reproduce, does that prove the report is definitely wrong?  
**Answer:** No. Compare builds, environments, data, permissions, time, load, and state; explicitly record attempted conditions.

**Question 5.** Can a defect be closed as soon as a fix commit exists?  
**Answer:** No. Identify the build containing the fix, retest, run risk-based regression, and store evidence or a risk-acceptance decision.

**Question 6.** Why must hypotheses be separated from conclusions?  
**Answer:** To avoid misdirecting fixes and ensure the team acts only on verified facts.

## Key Takeaways

Effective defect communication starts with **observable product behavior**, compares it against an **authoritative test basis**, and supplies **contextualized evidence** so the team can verify together. A good report helps others reproduce the issue, understand its impact, and know the next step.

Testers, developers, product, operations, and related roles must collaborate with clear responsibilities. Severity and priority are assessed by impact and context; triage aligns on resolution paths; retesting and regression confirm outcomes. Separating facts from hypotheses, communicating respectfully, and documenting decisions help teams resolve defects faster, reduce recurrence, and make evidence-based release decisions.
