# Identifying Assumptions, Constraints, and Missing Information Before Choosing an Approach

In the `VALIDATION_TESTING_STRATEGY` module, selecting a testing approach requires sufficiently reliable understanding of the product, users, workflows, and operational environment. In practice, teams often make decisions while documentation is incomplete, stakeholders hold differing views, or certain conditions emerge only after experimentation. Treating unverified claims as facts leads to choosing the wrong scope, techniques, data, or acceptance criteria.

Before choosing an approach, separate three types of information:

- **Assumption:** something temporarily treated as true despite lacking sufficient confirming evidence.
- **Constraint (or limitation):** a condition narrowing feasible options, such as regulations, timelines, budgets, access permissions, or system characteristics.
- **Missing information:** facts needed for a decision that have not yet been gathered, remain unclear, or lack confirmation from an authorized person.

These three categories relate to one another but are not interchangeable. An assumption can mask missing information; a constraint can make an approach infeasible even when it meets technical goals. Identifying them early helps the team see what can be decided immediately, what needs verification, and what must be resolved before proceeding.

## 1. Why Clarify Before Choosing an Approach?

A test strategy is a set of decisions covering goals, scope, test levels, approaches, data, environments, tools, evidence, and completion criteria. Every decision depends on specific input information.

For example, a team might plan to test payment integration by sending requests to a sandbox environment. Yet without knowing whether that environment can simulate timeouts or duplicate payment notifications, the team cannot conclude its approach covers key risks. If the environment does not support those cases, simulation, contract testing, or another verification method must be added.

Clarifying assumptions, constraints, and missing information helps:

- Avoid choosing solutions based on misunderstandings of requirements or system behavior.
- Spot decisions relying on unverified facts.
- Prioritize fact-finding by impact on quality and schedule.
- Identify which options are feasible within real-world limits.
- Agree on who holds authority to confirm rules, risks, and acceptance levels.
- Record the rationale for chosen approaches so decisions can be revisited as information changes.

The goal is not to collect every conceivable piece of information. The goal is to gather enough evidence for critical decisions while transparently exposing uncertainties that could affect outcomes.

## 2. Distinguish Assumptions, Constraints, and Missing Information

### 2.1. Assumptions

An assumption is a statement currently used as a basis for planning or decision-making without full verification. Assumptions may stem from past experience, outdated docs, verbal exchanges, observed behavior, or team inference.

Examples:

- The team assumes each order-creation request is processed only once.
- The team assumes users always have network connectivity when confirming transactions.
- The team assumes test data shares a similar structure to live data.
- The team assumes an external service responds within a fixed timeframe.
- The team assumes operations staff can handle failures manually when integrations break.

An assumption must be written as a clear, testable statement. “Payments are stable” is too vague. “When the same request ID is resent, the payment system does not create an additional charge” is a statement with a clear verification design.

Not every assumption is dangerous. An assumption with low impact, easy reversibility, and fast detection can be accepted temporarily. Assumptions tied to money, access control, sensitive data, safety, or core outcomes require thorough verification.

### 2.2. Constraints

Constraints are conditions limiting scope or execution methods. Constraints can be external or internal; they may be strictly mandatory or open to negotiation.

| Constraint Type | Examples | Impact on Approach |
|---|---|---|
| Legal, policy, and contractual | Rules on data, retention, deadlines, or audit duties | Limits allowed data, processing locations, and required evidence |
| Technical | Legacy systems, fixed integration interfaces, load limits, or platform versions | Limits tools, environments, and testing methods |
| Operational | Deployment windows, maintenance hours, approval workflows | Affects test schedules and system accessibility |
| Resource | Limited staff, budget, devices, or time | Forces risk prioritization and scope selection |
| Data | Lacking representative data or barred from copying production data | Affects realism and test data generation methods |
| Access | Lacking access to systems, logs, or partner services | Limits observability and verification options |
| Service quality | Committed availability, response times, or load capacity | Shapes non-functional test criteria and conditions |

Identify the source and nature of each constraint. A contractual mandate differs from a negotiable internal priority. If unsure whether a condition is mandatory, log it as information needing verification rather than classifying it unilaterally.

Constraints can be grouped into:

- **Hard constraints:** cannot be changed within the current decision scope. Options violating these are infeasible.
- **Soft constraints:** targets or limits open to negotiation with valid rationale, approval, and accepted trade-offs.
- **Temporary constraints:** apply only for a phase, environment, or timeframe; record a review date.

Never assume a limit is permanent. Ask who imposed it, where it applies, whether exceptions exist, and what conditions permit change.

### 2.3. Missing Information

Missing information consists of facts needed for decisions that are currently unavailable or insufficiently reliable. Unlike assumptions, these can be logged directly as unanswered questions.

Examples:

- Unknown which system is the source of truth when two services return conflicting statuses.
- Unclear whether an operation must finish within a specific deadline.
- No figures on concurrent transaction counts during peak hours.
- Unknown whether test data can be generated automatically or requires manual provisioning.
- Unclear which criteria define a transaction as complete.

Missing information deserves priority only if it could alter decisions, success criteria, risk levels, or feasibility. Do not stall all work over a minor unknown detail. Separate information needed immediately from details that can be filled in later.

### 2.4. Relationship Among the Three Categories

A single situation can contain all three:

- **Missing information:** unknown how the payment service handles resent requests.
- **Assumption:** the team temporarily assumes the service returns the original transaction result.
- **Constraint:** testing is restricted to accounts and data within the partner's sandbox.

Without separating them, the team might record “service safely supports retries” as a fact when it is merely an assumption. Accurate categorization clarifies the next action: gather evidence, experiment, seek confirmation, or adjust the approach.

## 3. Uncover Uncertainties Before Planning an Approach

Start from the decision the team is about to make. Then trace backward to conditions and facts capable of changing that decision.

### 3.1. Define Decisions to Make

State decisions as concrete questions, such as:

- Should we run end-to-end tests across the entire workflow or focus on high-risk integration points?
- Can synthetic data validate rules or is data close to live patterns required?
- At what load and duration must performance testing run?
- Can we rely on the partner's sandbox or do we need custom simulations?
- Which conditions must pass prior to release?

Clear decisions filter out irrelevant questions. If the team has not agreed on goals, clarify goals before debating tools.

### 3.2. Check Information Categories

| Category | Guiding Questions | Examples of Needed Information |
|---|---|---|
| Users and goals | Who uses it? What job must complete? What counts as success? | Roles, journeys, acceptance criteria |
| Business rules | Which conditions allow or deny an action? | Pricing rules, state transitions, permissions |
| Data | Where does data come from, who owns it, is it representative? | System of record, quality, volume, sensitivity |
| Architecture and integrations | How do components exchange data? | Interfaces, event order, timeouts, retry mechanisms |
| Quality | How fast, stable, secure, or available must it be? | Performance thresholds, load, recoverability |
| Environments | Which environments exist and how do they differ from production? | Configs, versions, dependent services |
| Operations | Who monitors, handles errors, and recovers? | On-call workflows, alerts, reconciliation |
| Compliance and security | Are any data items or actions restricted? | Access rights, audit trails, retention periods |
| Resources and schedule | Who can participate and when? | Staff, devices, test windows |
| Evidence | On what basis do we conclude pass or fail? | Logs, reports, records, business sign-off |

Do not answer every question with a massive document. Focus on questions tied directly to product decisions and risks.

### 3.3. Seek Undocumented Information

Formal documentation is vital, yet rarely captures every detail of how systems operate. Combine:

- Discussions with Product Owners, domain experts, and process owners.
- Interviews with users or operations staff regarding real-world cases.
- Reviews of acceptance criteria, policies, contracts, and approved decisions.
- Inspections of logs, reports, error data, and incident histories when authorized.
- Conversations with engineering, operations, security, and data governance teams.
- Controlled experiments or prototypes to clarify unknown behaviors.

When sources conflict, log each source, timestamp, and authorized decision-maker. Verbal chats surface issues quickly, yet critical rules require traceable written confirmation.

### 3.4. Ask Scenario-Based Questions

Generic questions yield generic answers. Present concrete scenarios:

- If a user submits the same request twice after seeing no response, what must the system do?
- If an external service processed a transaction while the app timed out, which state is right?
- If data differs between two systems, which holds decision authority?
- If live data cannot be used, which properties must synthetic data preserve?
- If peak-hour load cannot be tested directly, what evidence helps evaluate load capacity?
- If a quality criterion fails, who decides whether to accept risk or halt release?

Questions should target rules, expected outcomes, and accountable owners. Record answers alongside conditions or exceptions.

## 4. Assess the Importance of Uncertainties

Not every assumption or open question shares the same urgency. Weigh how likely it is to be wrong, consequences if wrong, and how strongly it shifts decisions.

### 4.1. Evaluate Assumptions

For each assumption, record:

1. **Current confidence:** backed by direct evidence, indirect evidence, or pure guesswork?
2. **Likelihood of being wrong:** what could make the assumption false?
3. **Consequences if wrong:** impact on money, data, users, compliance, or core workflows?
4. **Detectability:** will the team spot quickly if the assumption proves false?
5. **Reversibility:** can the approach change post-discovery without major damage?
6. **Decision impact:** if false, must the chosen approach change?

Qualitative scales—low, medium, high—work well for confidence and impact. To rank items, combine likelihood of failure with severity of consequences. This is a screening tool, not a precise probability measurement.

| Confidence | Consequence if Wrong | Suggested Handling |
|---|---|---|
| High | Low | Note evidence source and monitor when changes occur |
| High | High | Confirm with authorized source; maintain controls and evidence |
| Low | Low | Acceptable temporarily if easy to detect and reverse |
| Low | High | Prioritize verification before selecting or committing to an approach |

High-confidence assumptions may still merit verification if consequences are severe. Conversely, uncertain assumptions with minor impact can be logged and handled later.

### 4.2. Evaluate Missing Information

An open question merits priority when its answer could:

- Change test scope or test levels.
- Render an approach infeasible.
- Alter expected outcomes or acceptance criteria.
- Significantly raise user or organizational risk.
- Affect the ability to collect evidence.
- Delay dependent work or release decisions.

Missing info can be grouped into three buckets:

- **Needed before decision:** lacking facts could cause an incorrect or infeasible choice.
- **Needed before execution:** direction can be chosen, yet safe or meaningful testing cannot yet run.
- **Can be added along the way:** does not alter current decisions and can be clarified at a later milestone.

Specify when information is needed. Phrases like “to be determined later” fall short without an owner and completion milestone.

### 4.3. Examine Dependencies Among Uncertainties

One assumption can depend on another. For example, planning to use synthetic data depends on understanding data-generation rules and being able to observe outcomes in target systems. If an early condition fails, the entire approach loses value.

Sketch or record critical dependencies:

```
Permitted to use data source?
          |
          v
Can generate representative data?
          |
          v
Can observe results in target system?
          |
          v
Sufficient evidence to conclude?
```

Resolve upstream dependencies before investing heavy effort downstream.

## 5. Verify Assumptions and Gather Missing Information

Once ranked, pick verification methods matching risk, cost, and time. Not every question demands a major experiment.

### 5.1. Common Verification Methods

| Verification Method | Appropriate When | Evidence Obtainable |
|---|---|---|
| Confirm with business owner | Need to clarify rules, goals, or exceptions | Confirmed decisions, acceptance criteria |
| Review docs and contracts | Formal policies or commitments exist | Clauses, limits, versions, reference sources |
| Analyze operational data | Need frequency, volume, or failure patterns | Metrics, distributions, trends, outliers |
| Inspect logs and event histories | Need actual execution sequence or behavior | Timestamps, states, correlation IDs, error traces |
| Process walkthrough | Need to confirm steps and responsibilities | Workflow agreed by stakeholders |
| Small technical spike | Need to check technical capability or limits | Test outcomes, configs, observed limits |
| Prototype or simulation | Need to explore unclear behavior or interactions | User feedback, simulation results |
| Targeted exploratory testing | Actual behavior is incompletely documented | Repro scenarios, evidence, new questions |
| Controlled experiment | Need to compare two treatments or test a hypothesis | Measured outcomes under defined conditions |

A technical spike needs a specific question, execution conditions, conclusion criteria, and applicability limits. Results from one environment or run do not automatically prove behavior across all environments and loads.

### 5.2. Frame Assumptions as Testable Hypotheses

Use this structure:

- **Claim:** what is currently assumed true.
- **Current basis:** why the team believes it.
- **Verification method:** actions, data, or confirmation sources.
- **Acceptance outcome:** observations confirming or refuting the claim.
- **Conclusion scope:** environment, version, and applicable conditions.
- **Approver:** who holds authority to accept results.

Example:

| Element | Illustrative Content |
|---|---|
| Claim | Resending the same payment request ID does not create another charge |
| Current basis | Integration docs mention deduplication without describing timeout cases |
| Verification method | Send request, simulate lost response, then resend same ID in sandbox |
| Acceptance outcome | Single charge traceable with consistent returned result |
| Conclusion scope | Tested service version and environment config |
| Approver | Integration owner and payment business representative |

If results diverge from expectations, update the assumption as false or narrow its scope. Never tweak criteria post-test just to make an assumption look right.

### 5.3. Choose Actions After Verification

An uncertainty can lead to one of the following decisions:

- **Confirmed:** sufficiently reliable evidence within stated scope; record source and applicability conditions.
- **Refuted:** assumption is false; revise approach, scope, or criteria.
- **Scoped:** claim holds only in a specific environment, version, or condition; document boundaries.
- **Temporarily accepted:** cannot verify yet, but impact is low, detection exists, and an owner accepts it.
- **Decision deferred:** more facts needed before choosing an approach.
- **Stopped or escalated:** risk exceeds authority or lacks viable controls; escalate to accountable decision-makers.

Accepting an assumption requires an accountable owner, review deadline, and triggers requiring re-verification.

## 6. Handle Constraints When Comparing Approaches

Once limits are clear, evaluate each candidate approach against identical criteria. A technically strong approach may be impossible due to access rights, data, schedules, or compliance obligations.

### 6.1. Confirm Sources and Scope of Constraints

For each constraint, record:

- Issuing source and authorized confirmer.
- Scope: system-wide, single environment, single team, or single phase.
- Strictness: hard, soft, or temporary.
- Effective date and review date.
- Consequences of violation.
- How compliance is proven.

For constraints touching security, privacy, safety, or legal obligations, verify with appropriate specialists. Testers should not unilaterally turn unclear policies into formal decisions.

### 6.2. Separate Mandatory Conditions from Trade-off Criteria

Mandatory conditions act as elimination gates: approaches failing them cannot be picked without valid changes or approvals. Trade-off criteria compare remaining options—such as execution time, coverage, cost, and maintainability.

| Criterion | Evaluation Question |
|---|---|
| Compliance | Does the approach satisfy applicable policies and obligations? |
| Risk coverage | Does it test scenarios carrying severe consequences? |
| Evidence | Can outcomes be reliably observed and verified? |
| Feasibility | Are access, data, environments, and staff available? |
| Timing | Does it meet necessary decision milestones? |
| Repeatability | Can results be reproduced and compared across runs? |
| Maintenance | What is the update cost when the product changes? |
| Recovery | When tests cause side effects or find bugs, is safe handling available? |

Do not award points to an option that breaks a mandatory condition. Filter out infeasible options first; then weigh benefits and costs among surviving candidates.

### 6.3. Document Trade-offs and Residual Risk

If resource constraints prevent full-scope coverage, explicitly record:

- Which risks are tested first and why.
- Which risks remain untested.
- Available evidence and confidence level.
- Mitigations or post-release monitoring.
- Who holds authority to accept residual risk.
- Conditions triggering re-evaluation.

Documenting residual risk ensures stakeholders understand the exact level of assurance testing provides.

## 7. Comprehensive Example: Choosing a Test Approach for Payment Integration

Suppose a team must choose an approach to validate a payment workflow. Initial details do not clarify how the external service handles resent requests, whether notifications arrive out of order, or whether the sandbox supports timeout simulation.

### 7.1. Build the Initial List

| Item | Classification | Impact if Left Unclarified |
|---|---|---|
| Resending same request ID creates one transaction | Assumption | May miss duplicate charges |
| Unknown if notifications arrive duplicated or out of order | Missing information | Insufficient integration scenarios |
| Only sandbox accounts and data permitted | Constraint | Cannot freely run test transactions on live systems |
| Unknown if partner-side logs are accessible | Missing information | Hard to pinpoint discrepancy sources during reconciliation |
| Service enforces rate limits over time windows | Constraint needing confirmation | Could skew load tests or trigger account locks |

### 7.2. Determine Immediate Actions

The team can prioritize confirming deduplication mechanisms and delayed-notification handling because both tie directly to wrong charges and inconsistent order states. Next, confirm which scenarios the sandbox supports and which evidence sources allow reconciliation.

A short verification plan might include:

1. Request integration docs and confirm rules with the service owner.
2. Check ability to create test transactions, resend requests, and simulate timeouts.
3. Check observability of transaction IDs, order states, and received notifications.
4. Note scenarios the environment cannot simulate.
5. Select supplements such as response mocking, contract tests, or authorized log checks.

### 7.3. Compare Approaches After Gathering Evidence

| Approach | Advantages | Limits to Consider |
|---|---|---|
| Test API with success responses only | Fast, easily repeatable | Insufficient evidence for duplicate notifications, timeouts, and end-to-end outcomes |
| Integration testing in sandbox | Confirms real service interactions within sandbox limits | May fail to simulate all errors or live loads |
| Combine integration testing, fault injection, and reconciliation | Covers multiple risk branches with multi-point evidence | Requires proper data setup, simulation, and observability access |

If the sandbox cannot simulate a scenario, document the gap and add controlled verification methods. Final conclusions must clarify what was tested directly, what was simulated, and what remains residual risk.

## 8. Document Decisions and Maintain Traceability

Information shifts across versions, policies, and operating conditions. Store verification results where the team can locate and update them.

### 8.1. Register Template for Assumptions, Constraints, and Missing Information

| Field | Content |
|---|---|
| ID | Unique reference identifier |
| Statement | Concrete claim or question |
| Type | Assumption, constraint, or missing information |
| Scope | Related workflow, system, environment, or version |
| Source | Document, stakeholder discussion, data, or observation |
| Confidence | High, medium, low, or no evidence yet |
| Impact if wrong/unclear | Consequences for users, business, and testing |
| Priority | Needed before decision, before execution, or can add later |
| Verification method | Question, analysis, experiment, or approval needed |
| Owner | Person tracking and coordinating resolution |
| Due date | Milestone when results are needed |
| Status | New, verifying, confirmed, refuted, temporarily accepted |
| Linked decision | Affected approach or criterion |
| Review date | Checkpoint when context changes |

### 8.2. Decision Record Template

An approach decision should include:

- **Context:** goals and problem to solve.
- **Options:** alternatives considered.
- **Constraints:** mandatory conditions and confirmation sources.
- **Assumptions:** items temporarily accepted.
- **Evidence:** documents, data, and experiment outcomes.
- **Rationale:** key criteria and trade-offs.
- **Residual risk:** what remains untested or inconclusive.
- **Decision-maker:** role accountable for approval.
- **Re-evaluation triggers:** changes that invalidate the decision.

Link the register to requirements, risks, and test scenarios by ID. When an assumption is refuted, the team can quickly locate which decisions and tests need review.

### 8.3. Update When Context Changes

Revisit logged items when:

- Requirements or business policies change.
- Integrated service versions or environment configs change.
- New data, incidents, or behaviors contradict assumptions.
- Access permissions, resources, or test schedules change.
- A temporary constraint expires.
- Accountable owners issue new decisions.

A confirmed item is not guaranteed true forever. Save scope, timestamp, and version to avoid applying stale conclusions to new contexts.

## 9. Common Mistakes

1. **Turning assumptions into facts:** claiming “the system always…” without evidence or scope.
2. **Logging constraints without sources:** not knowing who set them, whether they are mandatory, or if exceptions are possible.
3. **Collecting excessive irrelevant details:** slowing decisions without meaningfully lowering risk.
4. **Ignoring high-consequence questions:** prioritizing easy details while core rules stay murky.
5. **Treating one trial as universal proof:** generalizing across all versions and loads from a limited run.
6. **Omitting owners:** questions linger because no one tracks or holds decision authority.
7. **Accepting risks indefinitely:** temporary assumptions quietly become permanent defaults without review.
8. **Comparing options before filtering mandatory constraints:** choosing appealing approaches that cannot be executed or permitted.
9. **Not updating decisions when evidence shifts:** continuing with scope and criteria built on outdated facts.
10. **Hiding residual risks:** misleading approvers into thinking every critical scenario was validated.

## 10. Checklist Before Choosing an Approach

- [ ] Decisions to make and goals to achieve are clearly written.
- [ ] Uncertainties are categorized into assumptions, constraints, or missing information.
- [ ] Each critical assumption has a basis, confidence level, and verification plan.
- [ ] Each constraint has a source, scope, strictness level, and confirmer.
- [ ] Open questions are prioritized by impact on decisions and risk.
- [ ] Dependencies among uncertain items have been checked.
- [ ] Suitable verification methods and target evidence have been chosen.
- [ ] Options violating mandatory conditions have been eliminated.
- [ ] Remaining options have been compared on shared criteria with trade-offs logged.
- [ ] Temporarily accepted assumptions and accountable owners are explicitly stated.
- [ ] Residual risks, remediation milestones, and review conditions are recorded.
- [ ] Decisions are linked to scope, goals, and test evidence.

Finalize an approach only when the team understands which conditions could change the decision, knows what evidence backs the choice, and transparently states residual risks. If a missing piece of information could make an approach unsafe, invalid, or infeasible, resolve it before committing to execution.
