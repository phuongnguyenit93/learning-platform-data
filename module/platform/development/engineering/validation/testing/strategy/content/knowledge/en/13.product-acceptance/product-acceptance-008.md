# Evaluating Unclear Criteria or Criteria Lacking Evidence

Acceptance criteria help the team decide whether a product, feature, or increment meets needs. Yet a criterion is only useful when all parties share the same understanding, can verify it under defined conditions, and have sufficiently reliable evidence to make a decision. Statements such as "the system must be fast," "the UI must be easy to use," "data must be accurate," or "the feature must work stably" are insufficient to conclude pass or fail without specific scope, measurement methods, and thresholds.

During acceptance, teams often face two distinct problems: either the criterion is unclear so they do not know what to check, or the criterion is clear yet lacks evidence proving the outcome. It is necessary to identify the exact type of gap, clarify with authorized personnel, determine the verification method, and record the decision. Do not invent a technical threshold in place of a business agreement, nor treat the absence of reported bugs as proof that the product passed.

## 1. Distinguishing Vague, Unverifiable, and Evidence-Lacking Criteria

First, determine whether the issue lies in the wording of the criterion, testability, or result records.

| Condition | Signs | Example | Action Needed |
|---|---|---|---|
| Vague | Multiple reasonable interpretations exist | "Page must load fast" | Clarify measurement target, conditions, and threshold |
| Missing scope | Does not state which features, users, or environments apply | "Support popular browsers" | Define environment list or policy |
| Unobservable | Describes intent or feeling without evaluation indicators | "Workflow must feel friendly" | Translate into observable tasks, behaviors, or evaluation methods |
| Unmeasurable in current conditions | Criterion looks specific yet lacks tools, data, or environment | "p95 latency below agreed threshold" but no telemetry | Prepare measurement instruments and suitable environment |
| Conflicting | Two criteria or requirement sources lead to different outcomes | One document requires saving data, another requires immediate deletion | Identify authoritative source and request a decision |
| Missing evidence | Criterion is clear yet lacks verification results | Authorization requirement exists but cross-access tests never ran | Plan checks and collect evidence |
| Unsuitable evidence | Report exists yet for wrong version, environment, or required data | Tests passed on an old build | Re-run on the actual acceptance target |
| Unreliable evidence | Results are non-reproducible, sample too small, or flaky tests | One load run unrepresentative of target load | Improve measurement quality and verification |

A single criterion can fall under multiple conditions at once. For instance, "no critical defects" requires both defining severity levels and defining test scope plus the bug list cutoff point.

Record the exact gap accurately. "Failed" means evidence shows the criterion is not met. "Not verified" means insufficient evidence to conclude. These two statuses lead to different decisions.

## 2. Identifying Criterion Sources and Authority

Acceptance criteria may come from product requirements, user stories, contracts, SLAs, regulations, design docs, internal standards, or refinement decisions. Sources may differ in scope and authority.

For each criterion, identify:

- Source document or decision creating the criterion.
- Version, effective date, and applicability scope.
- Proposer, confirmer, and who has authority to approve exceptions.
- Related product, feature, service tier, user group, or environment.
- Link to high-level requirements, risks, and contractual obligations.
- Other criteria that may be affected.

When multiple sources exist, do not pick the more convenient wording on your own. For instance, a user story allows an action while a security appendix requires a specific role. The team must escalate the conflict to the product owner and the owner of the relevant obligation to align understanding.

Distinguish mandatory requirements from wishes or improvement goals. A comment during a demo may be useful feedback, yet not necessarily an approved acceptance condition. Clearly mark each item's status to avoid expanding or shrinking acceptance scope outside stakeholder decisions.

## 3. Turning General Wording into Verifiable Criteria

A good criterion must describe conditions, action or subject, expected outcome, and verification method. Depending on requirement type, thresholds, timing, sample data, and environment may also be needed.

Examples:

| Unclear Wording | Questions to Clarify | Verifiable Criterion Form |
|---|---|---|
| System must be fast | Which flow, what load, measured where, and using which metric? | Under agreed load scenario and environment, API p95 latency measured by the chosen tool does not exceed approved threshold |
| UI is easy to use | Which users, which tasks, and what completion level? | Target-group users complete defined tasks without assistance per agreed evaluation method |
| Data must be accurate | Which fields, which calculation rules, and reconciled against what source? | Order totals match approved calculation rules on a representative dataset including edge cases |
| System is stable | Over what timeframe and under what conditions? | Error rate and downtime measured within a defined observation window meet approved thresholds |
| Good security | Which assets, trust boundaries, and threats? | Authorization, authentication, and cross-access checks per mandatory scenario list all pass |
| Multi-device support | Which devices, OSes, and versions? | Combinations in the approved environment matrix pass the corresponding test suite |

Thresholds in examples must be agreed upon by authorized parties based on needs, risks, and real conditions. Testers may propose measurement methods or supply reference data, yet must not turn a convenient number into an acceptance commitment on their own.

### 3.1. Using the Condition – Action – Expected Result Structure

For functional requirements, express via the structure:

- **Initial condition:** system state, role, data, and environment.
- **Action:** user action or system event.
- **Expected result:** response, state transition, data, and permitted or prohibited side effects.

Example:

**Condition:** user is logged in yet lacks order-management permission.

**Action:** user sends an API request to change order status.

**Expected result:** the system denies the operation, order status remains unchanged, and the denied event is logged per audit policy.

This structure makes criteria clearer and translatable into test cases. It also exposes missing pieces, such as unspecified response codes, message content, or logging requirements.

### 3.2. Defining Thresholds and Measurement Conditions

For quantitative criteria, agree on:

- Metric and unit.
- Start point, end point, and calculation method.
- Environment, configuration, devices, and data.
- Load, user count, frequency, or observation duration.
- Percentiles or aggregation method, if any.
- Number of runs and outlier handling.
- Pass threshold, warning threshold, and fail condition.

For example, "response time under 2 seconds" is still insufficient without specifying client vs. server measurement, data, load level, and average vs. p95. Averages can mask a subset of very slow requests; metric choice must reflect real user experience or operational goals.

### 3.3. Defining Evaluation Methods for Qualitative Criteria

Some requirements such as usability, understandability, or content suitability cannot be evaluated with a single automated assertion. However, they can still be verified using structured methods.

Define:

- Participant group or evaluating role.
- Tasks or situations to execute.
- Evaluation instructions and conditions.
- Observation signals, questions, or rating scales.
- How opinions are recorded and disagreements handled.
- Who has authority to confirm outcomes.

Do not record "users thought it was fine" without details on who evaluated, what tasks they executed, and how results were synthesized.

## 4. Clarifying Criteria with the Right Authority

When a criterion is vague, testers should not interpret it into a commitment themselves. Prepare contextual questions and propose interpretations for the authorized person to choose from.

A clarification discussion should include:

1. Quoting the current criterion and its source.
2. Stating the exact ambiguity or conflict.
3. Presenting situations that could lead to different interpretations.
4. Explaining impact on design, testing, timeline, and acceptance decision.
5. Proposing wording or measurement methods.
6. Asking the authorized person to confirm and record the decision.

For example, with "support large file uploads," the team can ask about max size, formats, concurrent files, connection-loss behavior, processing time, and access permissions. A configuration table can be proposed for the product owner to confirm instead of asking a generic question.

If parties have not yet agreed, record status as "needs clarification," assign an owner, and set a decision deadline. If a criterion affects safety, security, data, or contractual obligations, escalate to the appropriate specialized owner. Temporary assumptions must never be used as the basis for the final acceptance conclusion.

## 5. Distinguishing Acceptance Criteria from Test Exit Criteria

These two types of criteria are related yet answer different questions.

- **Acceptance criteria:** conditions a feature, requirement, or product must meet to be accepted by stakeholders.
- **Exit criteria:** conditions to conclude a testing activity or phase, based on agreed scope and evidence.
- **Definition of Done:** team agreement on conditions under which a work item or increment is considered complete.
- **Release conditions:** requirements and decisions needed before deploying to users.

For example, acceptance criteria for a refund feature may require accurate refund amounts and restricting execution to permitted roles. Test exit criteria may require mandatory refund scenarios executed, no unresolved critical defects, and evidence saved. Release conditions may add risk approval, monitoring plan, and rollback procedure.

A product may have clear acceptance criteria yet lack enough evidence to conclude. Conversely, a testing cycle may finish on schedule yet reveal that acceptance criteria are unmet. Report these two statuses separately.

## 6. Selecting Appropriate Evidence for Each Criterion

Evidence must directly support the conclusion. Not every related document proves a criterion passed.

| Criterion Type | Potentially Suitable Evidence | Limitations to Consider |
|---|---|---|
| Functional | Test case results, logs, data states, and transaction records | Requires exact version, data, and conditions |
| Performance | Load, latency, throughput, and resource reports | Must specify load, environment, duration, and measurement method |
| Security | Authorization test results, configuration reviews, assessment reports | A single scan does not prove the whole system is secure |
| Data integrity | Source-target reconciliation, audit queries, reconciliation reports | Requires defining source of truth, dataset, and allowable tolerance |
| Usability | Task observations, evaluation results, and user feedback | Must describe participant group and method |
| Compatibility | Results across device, browser, and version matrix | Does not represent combinations outside the matrix |
| Recoverability | Restore drill records, recovery time, and post-recovery data | Drill conditions must match real-world targets |

Good evidence must contain enough detail for others to review:

- Verified criterion or requirement ID.
- Build, commit, or release version.
- Environment and configuration.
- Execution data and conditions.
- Tools, method, and timestamp.
- Expected result and observed result.
- Executor or evidence generator.
- Links to reports, logs, screenshots, or records.
- Limitations, discrepancies, and conclusion.

A screenshot can prove a UI state at a moment in time, yet does not by itself prove data integrity, server-side authorization, or performance. Choose evidence matching the nature of the criterion.

## 7. Evaluating Quality and Sufficiency of Evidence

Having a report does not mean having sufficient evidence. Before concluding, check relevance, representativeness, integrity, and traceability.

### 7.1. Does Evidence Match the Exact Target?

Verify evidence was generated from the exact build, commit, configuration, and components within acceptance scope. Results from a build prior to bug fixes do not prove the new version passed. Reports from a staging environment differing significantly from production must clearly state limitations.

### 7.2. Does Evidence Cover Key Conditions?

One passing test case on normal data is not enough to prove edge cases, denied permissions, dependency failures, or concurrent actions. Compare evidence against each part of the criterion and the risk list.

### 7.3. Is Evidence Reliable and Repeatable?

Check whether tests are stable, tools configured properly, and data reproducible. For quantitative measurements, inspect run counts, variance, and environmental conditions. For qualitative assessments, check methodology and result synthesis.

### 7.4. Is Evidence Still Valid?

A report may become stale after changes to source code, configuration, dependencies, or data. Identify which events invalidate evidence and which checks must be re-run.

### 7.5. Can Criteria Be Traced to Results?

Each criterion must link to one or more tests, review activities, reports, or records. If a result cannot be linked to a specific criterion, decision-makers struggle to know what it proves.

## 8. Handling Clear Criteria That Lack Evidence

This is an execution gap. The team knows what needs to be proven, yet has not executed it or saved appropriate results.

A handling process:

1. Identify the exact criterion and portion lacking evidence.
2. Find the root cause: missing environment, data, permissions, tools, personnel, or time.
3. Determine an appropriate check method and required level of independence.
4. Prepare conditions, data, and accountable personnel.
5. Execute checks on the exact version and scope.
6. Save results and assess limitations.
7. Update criterion status and report remaining gaps.

Do not substitute missing evidence with a statement like "feature was demoed" if the criterion requires permission, load, or data checks. A demo can be evidence for an interaction flow, yet does not necessarily prove other attributes.

If evidence cannot be collected before the release milestone, make a controlled decision: delay release, limit scope, add mitigation measures, or request risk acceptance under proper authority. Clearly record who approved, rationale, impact, deadline, and next actions. Status must be "not verified" or "accepted exception," never "passed."

## 9. Handling Criteria Unverifiable as Currently Written

Sometimes a requirement describes a desired outcome without a direct measurement method. For example, "the product must feel trustworthy" is not a test with a clear pass/fail outcome.

Possible paths forward:

- Break broad goals into observable attributes.
- Identify representative behaviors or tasks.
- Choose suitable metrics or evaluation methods.
- Use structured expert or user evaluations.
- Define method limitations and how multiple evidence sources combine.
- Ask the requirement owner to confirm the new interpretation.

Not every criterion needs to be converted into a number. For content, usability, or design quality requirements, a rubric describing pass levels, illustrative examples, and qualified evaluators may fit better than an artificial numeric threshold.

If a criterion cannot be verified because it depends on a future event, such as peak-season load that has not yet arrived, identify proxy evidence collectable pre-release, simulation confidence levels, and post-deploy monitoring activities. Clearly note what remains unproven.

## 10. Managing Conflicting Criteria and Changes During Acceptance

Conflicts can emerge among product requirements, contracts, design, acceptance criteria, and operational policies. Requirement changes after testing starts can also render old results invalid.

When discovering a conflict:

1. Record relevant sources and wording.
2. Identify scope, affected parties, and consequences of each interpretation.
3. Locate the person with authority to resolve it.
4. Propose wording or fulfillment options.
5. Record the decision, approver, and effective date.
6. Update criteria, test cases, traceability matrix, and test plan.
7. Re-evaluate already collected evidence.

When criteria change, never assume old results still prove the new requirement. Analyze which parts remain valid, which need re-running, and which require stakeholder re-evaluation.

Maintain change history to answer which criteria applied to a specific acceptance cycle. If two parties agree on an exception, clearly note scope and duration so exceptions do not turn into default rules.

## 11. Tracking Criterion Status and Traceability Matrix

Status can be managed per criterion:

| Status | Meaning | Transition Condition |
|---|---|---|
| Draft | Criterion being drafted | Content clear enough for review |
| Needs Clarification | Unclear or conflicting | Owner confirms interpretation |
| Ready to Verify | Clear with verification method | Environment, data, and executor ready |
| In Verification | Collecting evidence | Results or issues to investigate arise |
| Passed | Appropriate evidence shows criterion met | Reviewed by accountable person |
| Failed | Evidence shows criterion unmet | Remediation action and re-test exist |
| Not Verified | No or insufficient evidence | Verification plan or exception decision exists |
| Accepted Exception | Risk accepted under authority | Approver, rationale, and review date exist |

A minimal traceability matrix may include:

| Criterion ID | Source | Approved Interpretation | Verification Method | Evidence | Status | Owner |
|---|---|---|---|---|---|---|
| AC-01 | Functional requirement | Required behavior under defined conditions | Test case or controlled demo | Test report / record | Passed / Failed / Not Verified | Accountable person |
| AC-02 | Performance requirement | Approved metric, load, and threshold | Load testing | Measurement report | Corresponding status | Accountable person |
| AC-03 | Security requirement | Permissions and assets to protect | Authorization testing | Security test results | Corresponding status | Accountable person |

Each row must link to actual evidence rather than merely stating "tested." When changes occur, the matrix helps identify which criteria, checks, and decisions need updating.

## 12. Example: Evaluating Acceptance Criteria for a Payment Feature

Suppose a payment feature has four initial criteria:

- Payment must be fast.
- Transactions must be accurate.
- Only authorized personnel may issue refunds.
- System must handle payment provider outages well.

This wording is insufficient for acceptance. The team clarifies with product owner, engineering, security, and operations.

| Initial Criterion | Details to Confirm | Verification Method After Clarification |
|---|---|---|
| Payment must be fast | Measured from when to when, what load and percentile, what threshold? | Load testing on representative environment, saving latency and error rate |
| Transactions must be accurate | Reconcile amounts, statuses, and transaction IDs against which source? | Testing calculation rules, retries, and provider reconciliation |
| Only authorized personnel may issue refunds | Which roles allowed, order-level or tenant-wide permission? | API testing with valid, invalid, and cross-tenant roles |
| Handle provider outages well | What status does system hold, how does it retry, and what do users see? | Fault injection, timeouts, delayed/duplicate callbacks, and recovery testing |

After clarifying, the team must record approved thresholds and conditions. For example, performance criteria must state test load, environment, metric, and agreed threshold. Do not unilaterally use a sample threshold without a decision from the requirement owner.

During acceptance, suppose functional and authorization tests pass, yet load testing was not run because the measurement environment is unready. The performance criterion's status is "Not Verified," even though other criteria passed. Decision-makers must examine risk level, supplementary test plans, and release conditions. Results must not be merged into one blanket conclusion that the entire feature passed.

If stakeholders accept a conditional release, records must clearly state limitations, approver, monitoring measures, deadline to run load tests, and actions if results fail. This decision must be traced to the specific release version.

## 13. Transparent Acceptance Result Reporting

Reports should let readers know what was confirmed, what failed, and what remains unknown.

A report may include:

- Scope, product version, and acceptance environment.
- Criteria list with sources and versions.
- Confirmed interpretations.
- Method and evidence for each criterion.
- Passed, failed, or not verified outcomes.
- Open defects, limitations, assumptions, and exceptions.
- Residual risks and impact on users.
- Reviewers, approvers, and decision date.
- Next actions, owners, and deadlines.

Do not use an overall pass rate to hide an unverified critical criterion. If 19 criteria passed and one security criterion never ran, the report must clearly show that gap. Percentages are only summary info; acceptance decisions depend on the nature and criticality of each criterion.

When evidence is tool-generated, save tool version and key configurations. When evidence is human evaluation, save participants, methodology, execution date, and agreed conclusion.

## 14. Checklist for Evaluating Criteria and Evidence

Before reaching an acceptance conclusion, check:

- Does each criterion have a source, version, and confirmer?
- Does the wording have one clear interpretation or recorded approved interpretations?
- Are scope, conditions, data, environment, and thresholds defined?
- Do qualitative criteria have suitable evaluation methods and rubrics?
- Do functional criteria have conditions, actions, and expected results?
- Do quantitative criteria have metrics, units, measurement methods, and thresholds?
- Does evidence match the exact build, configuration, and acceptance target?
- Does evidence adequately cover edge cases, errors, and critical risks?
- Are results reproducible, traceable, and independently reviewable?
- Have conflicts or changes been decided by authorized personnel?
- Are unverified criteria separated from failed criteria?
- Do exceptions have approvers, rationale, mitigations, and deadlines?
- Does the report clearly reflect limitations and residual risks?

The diagram below summarizes the criteria-handling workflow from identification to decision:

~~~mermaid
flowchart TD
    A["Receive criterion and source"] --> B["Assess clarity and verifiability"]
    B --> C{"Is criterion clear?"}
    C -->|No| D["Clarify with owner and record decision"]
    D --> B
    C -->|Yes| E["Define verification method and required evidence"]
    E --> F{"Is suitable evidence available?"}
    F -->|No| G["Prepare and execute verification"]
    G --> F
    F -->|Yes| H["Evaluate results and limitations"]
    H --> I{"Criterion met?"}
    I -->|Yes| J["Record Passed"]
    I -->|No| K["Record Failed and remediation action"]
    I -->|Insufficient| L["Record Not Verified or request exception decision"]
    K --> E
    J --> M["Compile acceptance report"]
    L --> M
~~~

Evaluating unclear criteria or criteria lacking evidence ensures acceptance decisions rest on shared understanding and verifiable data. When each criterion has a source, scope, method, evidence, status, and owner, the team can clearly distinguish whether the product passed, failed, or lacks sufficient basis to conclude. This transparency helps parties address gaps before release and manage residual risks responsibly.
