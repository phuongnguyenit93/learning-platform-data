# Recording the Risk Register and Rationale for Approach Selection

A test strategy must explain where the product might fail, what the consequences of those failures are, and how the team will gather appropriate evidence. Simply listing activities such as unit tests, integration tests, or manual testing without linking them to risks turns the plan into a disconnected to-do list. The team may spend substantial time on low-impact cases while missing flows with severe consequences.

A **risk register** is a structured record of identified, assessed, prioritized, and tracked risks. In a validation testing strategy, this register links product risks to testing objectives, approach, scope, resources, evidence, and decisions to accept residual risks.

The rationale for selecting an approach must answer: why did the team choose this type of test, at what level to verify, which data and environment to use, which cases to prioritize, and what limitations remain. A good decision is based on impact, likelihood, difficulty of detection, compliance requirements, architecture, defect history, and testing cost. A risk register is not a document created once and filed away; it must be updated when the product, requirements, architecture, or usage context changes.

## 1. Role of the Risk Register in a Test Strategy

Product risk describes the possibility of the product behaving incorrectly or failing to meet requirements under specific conditions, along with potential consequences. For example, a payment service may record a transaction twice when a client retries after a timeout; the consequence is double-charging customers and requiring operations to process refunds.

A risk register helps the team:

- Focus testing on behaviors with major consequences for users, the organization, or the system.
- Explain why certain features need deep, multi-level testing or independent evaluation.
- Select testing techniques and coverage levels based on risk type.
- Allocate time, personnel, environments, and tools by priority.
- Identify risks that are untested or only partially tested.
- Track mitigation measures and post-testing residual risks.
- Provide grounds for decisions to proceed, delay, release, or accept exceptions.
- Retain decision rationale when team members or project priorities change.

The risk register does not replace the backlog, defect log, or requirements traceability matrix. The backlog describes work items; the defect log records observed faults; the traceability matrix links requirements to design and tests. The risk register focuses on what could happen and its impact, even before actual defects occur.

## 2. Distinguishing Product Risks and Project Risks

In planning, separate these two risk categories to choose appropriate responses.

| Category | Description | Example | Common Handling |
|---|---|---|---|
| Product risk | Possibility of the product having faults or failing to meet needs, causing consequences in use | Incorrect tax calculation, data exposure, lost messages, unrecoverable backups | Test design, product mitigations, monitoring, and recovery plans |
| Project risk | Possibility of affecting schedule, cost, resources, or project completion capability | Missing test environment, specialist on leave, vendor delivering sandbox late | Coordination, resource addition, schedule changes, dependency management, and contingency plans |

The two categories can relate. For example, delayed delivery of a test environment is a project risk; if it prevents testing data recovery before release, evidence coverage for product risk is reduced. Record both the project cause and its impact on controlling product risk.

In this lesson, the register focuses primarily on product risks and how they guide testing. Project risks still must be recorded when they affect coverage, timing, or result validity.

## 3. Writing Clear Risk Descriptions

A good risk description identifies the condition, potential event, and consequence. A common phrasing is:

> Because of [condition or cause], [undesired event] may occur, leading to [consequence].

Examples:

- Because the payment API can receive duplicate requests after timeouts, a repeated request could be processed twice, leading to customers being charged twice.
- Because permission checks rely only on role without checking tenant, a user could read another organization's data, leading to a privacy violation.
- Because messages are processed asynchronously and retries are not yet idempotent, an event could update inventory multiple times, leading to incorrect stock counts.
- Because migration data contains uncovered legacy formats, some records could be converted wrongly or lost, leading to mismatched reports.

Avoid overly generic descriptions such as "system may fail", "API is unstable", or "needs security testing". These statements omit the event, condition, and impact, making them hard to translate into testing objectives.

Each risk should focus on one event and one primary group of consequences. If a description contains multiple independent events, split them into separate risks so they can be assessed and addressed differently.

## 4. Sources for Risk Identification

Risks can be uncovered from many sources. Do not rely solely on personal experience or the previous version's bug list.

Common sources:

- **Requirements and acceptance criteria:** Business rules, limits, exceptions, and mandatory behaviors.
- **Architecture and design:** Service boundaries, data flows, integrations, single points of failure, and dependencies.
- **User flows:** Common journeys, sensitive actions, and steps that may cause side effects.
- **Data and permissions:** Personal data, financial data, data classification, tenants, and access rights.
- **Defect and incident history:** Defects, incidents, support tickets, root causes, and recurring faults.
- **Current changes:** New code, migrations, upgraded libraries, configs, feature flags, or platform changes.
- **Security and threat assessments:** Threat modeling, feature abuse, authentication, and authorization.
- **Operations and monitoring:** Real traffic loads, resource limits, recoverability, backups, and alerts.
- **Experts and users:** Business domain experience, user feedback, support requests, and usage context.
- **Third parties and compliance:** SLAs, contracts, standards, legal obligations, and vendor changes.

An effective identification session should involve representatives from development, QA, operations, security, and business where relevant. Different perspectives help uncover assumptions a single group might overlook.

## 5. Steps to Build a Risk Register

A risk register can be built using the following process:

1. **Define scope:** Select the product, version, feature, journey, or change to evaluate.
2. **Gather context:** Read requirements, architecture diagrams, API contracts, data, incident history, and release plans.
3. **Identify events:** Describe conditions, potential events, and consequences.
4. **Identify causes and vulnerabilities:** Note factors that could trigger the event, such as retries, race conditions, boundary data, or misconfigurations.
5. **Assess risk:** Estimate likelihood, impact, and additional factors per organizational conventions.
6. **Prioritize:** Determine which risks need handling first based on severity and mitigability.
7. **Select responses and testing approach:** Determine preventive controls, test cases, levels, data, environments, and evidence.
8. **Assign owners:** Designate who tracks the risk, who executes mitigations, and who is authorized to accept residual risk.
9. **Track status:** Update during testing, bug fixing, design changes, or as new information arrives.
10. **Review and record decisions:** Document reasons for changes to priority, test scope, or handling approach.

The risk register can start simple and be expanded gradually. Do not wait until every risk is precisely quantified before using it; clearly state assumptions and assessment confidence.

## 6. Suggested Structure for a Risk Register

Fields should be sufficient to understand the risk, priority, mitigations, and decisions. Depending on scale, use a spreadsheet, risk management tool, or requirements management system.

| Field | Content | Purpose |
|---|---|---|
| Risk ID | Unique code, e.g., `RISK-PAY-01` | Traceability and cross-document reference |
| Risk Name | Short title describing the main event | Quick identification |
| Description | Condition/cause, event, and consequence | Clarifies what could happen |
| Component / Scope | Relevant service, API, data, journey, or environment | Defines impact scope |
| Cause / Vulnerability | Factors that can trigger the risk | Supports selecting controls |
| Likelihood | Level or estimate on an agreed scale | Evaluates relative probability |
| Impact | Consequence level for users, finance, safety, data, or operations | Evaluates severity |
| Priority | Assessment outcome or handling order | Guides resource allocation |
| Current Evidence | Defect history, analysis, logs, reviews, or assumptions | Explains assessment basis |
| Preventive Controls | Design, control, or operational changes to reduce likelihood | Reduces probability of occurrence |
| Testing Approach | Objectives, levels, techniques, and verification scope | Verifies controls and detects faults |
| Test Links | Test ID, suite, requirement ID, or report | Evidence traceability |
| Owner | Person tracking the risk and person executing actions | Clarifies accountability |
| Residual Risk | Level after applying controls | Supports acceptance decision |
| Status / Review Date | New, in progress, mitigated, accepted, closed; update date | Lifecycle management |

Not every field needs a numeric value. For qualitative assessment, use low/medium/high and explain the basis. Avoid assigning an undefined or unexplainable score.

## 7. Assessing Likelihood and Impact

A common approach is two-dimensional evaluation: likelihood and impact. Teams can use a three- or five-level scale. What matters is defining each level in consistent language.

Qualitative scale example:

| Level | Likelihood | Impact |
|---|---|---|
| 1 – Low | Rare, requires multiple simultaneous conditions | Minor inconvenience, easy recovery, narrow impact |
| 2 – Medium | Possible under some commonly occurring conditions | Significant impact on a user group or process |
| 3 – High | Likely or has similar signs/history | Major impact, data loss, outage, or substantial financial loss |

With a five-level scale, the organization can more clearly distinguish very low, low, medium, high, and very high. Provide examples and criteria so two evaluators do not assign different levels due to subjective interpretation.

### 7.1. Likelihood and impact matrix

A simple matrix can guide discussions:

| Likelihood \ Impact | Low | Medium | High |
|---|---|---|---|
| High | Medium | High | Very High |
| Medium | Low | Medium | High |
| Low | Low | Low | Medium |

This matrix is a qualitative example. Some organizations multiply `likelihood × impact`, but arithmetic products do not automatically represent exact probabilities or expected loss. Only use multiplication when scales and interpretation rules are defined. Never let a low combined score mask a rare yet catastrophic impact, such as safety hazards or severe data breaches.

### 7.2. Considering detectability and recoverability

Beyond likelihood and impact, teams can consider:

- **Detectability:** Is the fault caught before users are impacted, or only exposed in operations?
- **Recoverability:** Are there reliable rollbacks, backups, compensations, or state recovery?
- **Blast radius:** Can one fault cascade across multiple services, tenants, or transactions?
- **Escalation speed:** Do consequences grow rapidly over time before detection?

These are supplementary factors to refine priority, without necessarily folding them into a single formula. Explicitly note when a risk's priority is raised due to poor detectability or recoverability.

## 8. Distinguishing Inherent Risk and Residual Risk

**Inherent risk** is the risk level before accounting for controls. **Residual risk** is the risk remaining after preventive controls, testing, monitoring, or recovery measures are applied.

For example, before introducing an idempotency key, the payment API had the risk of processing retried requests into duplicate transactions. After implementing idempotency, testing timeout/retry scenarios, and reconciling, the likelihood may drop. However, residual risk may still remain due to integration bugs, key configuration, or provider limitations.

The register should record separately:

- Initial risk and assessment rationale.
- Implemented or planned controls.
- Evidence showing controls work.
- Residual risk level and assumptions.
- Authorized person to accept residual risk if needed.

Do not lower a risk level just because test cases were written. There must be evidence that tests ran, results were evaluated, and corresponding controls actually function. A designed but unexecuted test case does not reduce current risk.

## 9. Translating Risks into Testing Objectives and Approaches

Each priority risk must be converted into answerable testing questions. The approach should specify objectives, test types, levels, data, conditions, oracles, and evidence.

Conversion process:

1. Identify the behavior or condition causing the risk.
2. State what must be proven to know controls work.
3. Choose the test level closest to where the fault can occur, adding higher levels when integration or end-to-end confirmation is needed.
4. Choose appropriate techniques: equivalence partitioning, boundary values, decision tables, state transitions, property-based testing, negative testing, fault injection, or others.
5. Define reproducible data and initial states.
6. Choose test oracles and pass/fail criteria.
7. Identify required environments, dependencies, and permissions.
8. Record limitations, untested cases, and residual risks.

Not every risk needs its own separate test case. One invariant or test suite may cover multiple related risks. Conversely, a critical risk may require multiple layers of evidence: unit tests for logic, contract tests for communication, integration tests for transactions, and operational checks for incident detection.

## 10. Mapping Risk Types to Testing Techniques

Risk types suggest suitable techniques, though selection depends on the specific failure mechanism.

| Risk Type | Potentially Suitable Techniques | Evidence to Look For |
|---|---|---|
| Incorrect business rules | Decision tables, equivalence partitioning, boundary value analysis | Correct results across branches, limits, and exceptions |
| Invalid state transitions | State transition testing, model-based testing | Only valid transitions permitted; invalid transitions rejected |
| Unauthorized access | Negative authorization tests, role/tenant matrix, security testing | Out-of-scope requests rejected without side effects |
| Duplicate transactions | Retry testing, idempotency testing, concurrency testing | A single business effect after retries or concurrent requests |
| Lost or corrupted data | Migration testing, reconciliation, invariant checking, backup/restore tests | Records preserved or discrepancies explained |
| Incompatible integration | Contract testing, schema validation, integration testing | Provider/consumer adhere to contract and handle errors properly |
| Performance degradation | Load, stress, spike, endurance testing | Latency, throughput, error rate, and resources within thresholds |
| Poor recoverability | Failover, recovery, controlled chaos/fault injection | System recovers to targets without exceeding data loss limits |
| Platform incompatibility | Compatibility matrix, cross-browser/device testing | Correct behavior across prioritized platform combinations |
| Abnormal input data | Fuzzing, property-based, negative testing | System handles safely and preserves invariants |

Techniques must tie to objectives. For instance, load tests do not by themselves prove protection against data loss; security scans do not replace role-based authorization tests; contract tests do not prove an entire business journey works.

## 11. Clearly Documenting Approach Rationale

The rationale should answer why the chosen approach fits better than other viable options. A brief yet well-grounded description may include:

- The risk or requirement to address.
- The failure mechanism or consequence of concern.
- Chosen test levels and techniques.
- Needed data, environment, oracle, and level of independence.
- Reasons for selection, such as detectability, reproducibility, feedback speed, or compliance requirements.
- Unchosen options and reasons for exclusion if significant.
- Evidence limitations and residual risks.

Example rationale:

> Risk `RISK-PAY-01` concerns retried requests potentially creating duplicate payment transactions. The team chose unit tests for idempotency rules, integration tests with the payment sandbox for timeout/retry, and concurrent testing of two requests sharing the same idempotency key. This approach verifies both internal logic and behavior across the provider boundary. Transaction data is generated per test run; the oracle is the count of recorded transactions and order status. Manual testing alone cannot reliably reproduce race conditions. Residual risks include incidents outside the sandbox and provider behavior in production.

Avoid generic justifications like "this is best practice", "QA requested it", or "needs thorough testing". Rationale must explain the relationship between the risk and the evidence to gather.

## 12. Example Risk Register for an Ordering Platform

Suppose the system includes a web app, order service, payment service, inventory service, message broker, and reporting. An illustrative portion of the register:

| ID | Risk Description | Likelihood | Impact | Priority | Approach and Rationale |
|---|---|---|---|---|---|
| R-01 | Payment request retried after timeout may create duplicate transaction, causing double charge | Medium | High | Very High | Idempotency unit tests, sandbox integration tests, retry/concurrency tests, and reconciliation; must verify both logic and service boundary |
| R-02 | Incomplete tenant checks may allow reading orders of another organization | Low to Medium | Very High | Very High | Role/tenant matrix, negative API tests, and scoped independent security review; severe privacy consequences |
| R-03 | Duplicate delivery message processing may deduct inventory multiple times | Medium | High | High | Contract/integration tests, duplicate delivery, and inventory invariant checks; fault occurs at asynchronous boundary |
| R-04 | Migration failing to handle legacy fields may corrupt totals in reports | Low to Medium | High | High | Migration tests on anonymized snapshots, reconciliation, and invariant checks; must verify pre/post data |
| R-05 | Catalog page may load slowly as product count grows | Medium | Medium | Medium | Representative workload load tests and P95 tracking; must measure at expected data scale |
| R-06 | Some older browsers may misrender the order form | Medium | Medium | Medium | Compatibility testing on prioritized browser combinations; selected based on usage data and support scope |

Levels in this table are illustrative only. Real projects must establish their own scales, historical data, and prioritization criteria. Do not use this table as a formal assessment for another product.

### 12.1. From a risk row to a test plan

For `R-01`, the team can break down the approach:

| Component | Decision |
|---|---|
| Objective | A repeated payment request creates no extra transaction or side effect |
| Levels | Unit, API/integration, and selected end-to-end flows |
| Techniques | Retry, boundary, concurrency, and negative testing |
| Data | Dedicated orders and idempotency keys per test run |
| Oracle | Transaction count, order status, and reconciliation records |
| Environment | Payment sandbox, test queue, and isolated database namespace |
| Evidence | Request ID, correlation ID, payment reference, and final state |
| Owner | Payment team tracks mitigations; QA owns test evidence |
| Limitations | Sandbox does not prove all operational scenarios of the live provider |

This breakdown turns a risk statement into an executable and evaluable plan.

## 13. Linking Risks to Requirements, Test Cases, and Defects

A risk register delivers value when bidirectional traceability exists. One risk may relate to multiple requirements and test cases; one test case may provide evidence for multiple risks.

Useful links:

- Risk ID ↔ requirement or business rule.
- Risk ID ↔ component, API, data flow, or user journey.
- Risk ID ↔ test objective and test case ID.
- Test case ↔ test run, build, and results.
- Risk ID ↔ discovered defect/incident.
- Risk ID ↔ mitigation control, decision, and acceptor.

Example:

```text
R-01: Duplicate payment transaction
  -> REQ-PAY-12: Handle repeated payment requests
  -> API-PAY-07: Idempotency key
  -> TC-PAY-031: Retry after timeout
  -> TC-PAY-032: Two concurrent requests with same key
  -> RUN-2026-041: Integration test result
  -> DEF-882: Duplicate transaction on worker retry
```

Identifiers must be stable and used consistently across management tools. If an ID changes, preserve aliases or history so older reports remain traceable.

## 14. Prioritizing and Allocating Resources

When time or resources are limited, teams must prioritize testing by risk rather than distributing test counts evenly across all features.

One way to do this:

1. Sort risks by priority and consequence.
2. Identify risks needing evidence before the current milestone.
3. Prioritize early-detection, fast-feedback techniques for common faults.
4. Allocate time for rare but severe risks via analysis, simulation, or deep reviews.
5. Identify which risks cannot be tested yet and who is authorized to accept them.
6. Revisit priorities when new defects, design changes, or operational insights arise.

Do not rely on scores alone to decide. A very high-impact, low-likelihood risk may still need dedicated testing because the consequence is unacceptable. Legal, safety, or contractual obligations may mandate controls regardless of a low overall score.

Resources must also fit the test type. Performance testing requires staff who understand workloads and metric analysis; security testing requires appropriate expertise; business testing requires people who understand the rules. Assigning a critical risk to someone lacking the skills or an unsuitable environment fails to yield reliable evidence.

## 15. Tracking Risk Status and Control Effectiveness

Statuses in the risk register must reflect reality. Possible statuses include:

- **Newly identified:** Recorded but not yet fully assessed.
- **Under assessment:** Gathering information or verifying severity.
- **Planned:** Has controls and an owner, not yet completed.
- **Mitigating:** Controls are being implemented or tested.
- **Mitigated:** Evidence shows risk level decreased; residual risk still needs monitoring.
- **Accepted:** Authorized person accepted residual risk within a defined scope and period.
- **Closed:** Risk no longer applies or was eliminated with clear grounds.

Do not transition to "mitigated" simply because a task was completed. Verify that controls operate and have corresponding evidence. A passing test does not prove the entire risk has vanished; it only provides evidence within the executed scope, data, and environment.

When accepting a risk, explicitly record:

- Residual risk level and potential consequences.
- Reason for not addressing or addressing further.
- Monitoring, detection, and recovery measures.
- Authorized decision maker and approval timestamp.
- Expiration date or review trigger event.

## 16. Reviewing and Updating the Register

The risk register must be reviewed at points that could alter risk:

- At the start of a project or a new validation phase.
- When requirements, architecture, APIs, or data flows change.
- When new dependencies, vendors, or platforms are introduced.
- When severe defects or real incidents occur.
- When testing reveals an initial assumption was wrong.
- Before key release or acceptance decisions.
- When mitigation controls are deployed or retired.
- On an agreed cadence for operating products.

During review meetings, ask:

1. Are there new risks from recent changes?
2. Have likelihood or impact levels shifted based on new evidence?
3. Are controls actually working?
4. Do test cases still match current requirements and architecture?
5. Are there untested risks, unexecuted tests, or unreliable results?
6. Has residual risk been accepted by an authorized person?
7. Which risks can be closed and on what grounds?

All significant changes must log the updater, date, reason, and evidence. History explains why priorities or the test strategy changed.

## 17. Roles and Responsibilities in Risk Management

Risk management is a collaborative responsibility. Do not leave QA to unilaterally decide all product risk acceptance levels.

| Role | Typical Responsibilities |
|---|---|
| Product / Business Owner | Explains consequences, business priorities, and accepts risks within authority |
| Architect / Engineer | Identifies technical failure points, dependencies, and design controls |
| QA / Test Lead | Facilitates risk identification, proposes testing approaches, and evaluates test evidence |
| Development Team | Implements controls, unit tests, fixes defects, and provides change details |
| Operations / SRE | Assesses recoverability, monitoring, capacity, and operational impact |
| Security / Privacy | Assesses threats, access permissions, and sensitive data handling |
| Release Manager | Consolidates evidence, residual risks, and release conditions |

One person may hold multiple roles in a small team, but distinguish who proposes, who implements, who verifies, and who accepts risk. For high risks, acceptance decisions should go to authorized roles rather than relying solely on the person who built the component.

## 18. Template for Recording a Risk and Rationale

The following template can be used in a strategy document or management tool:

```text
Risk ID:
Risk Name:
Scope / Component:

Description:
  Because of [condition/cause], [event] may occur,
  leading to [consequence].

Causes and Evidence:
Likelihood:
Impact Level:
Additional Factors (detectability / recoverability):
Priority:

Preventive / Mitigation Controls:
Testing Objective:
Approach and Selection Rationale:
  - Test levels:
  - Techniques:
  - Data and environment:
  - Test oracle / evidence:
  - Required independence level:

Test IDs / Requirement Links:
Risk Owner:
Control Implementer:
Residual Risk:
Acceptance Decision (if any):
Status / Next Review Date:
```

Adapt the template to organizational processes. For low risks, it can be trimmed; for critical safety, financial, or security risks, add supporting grounds, approvers, and detailed evidence.

## 19. Common Mistakes

- **Writing overly vague risks:** Unable to identify suitable test cases or controls.
- **Only recording past defects:** Overlooks events that can happen even if they haven't occurred yet.
- **Assessing by gut feeling:** Lacks scale definitions or supporting evidence.
- **Relying solely on score multiplication:** Masks very high impacts or mandatory obligations.
- **Confusing project risks with product risks:** Fails to see how resource gaps reduce quality evidence.
- **Attaching test cases without stating objectives:** Unclear which risk the case reduces or detects.
- **Treating passing tests as zero risk:** Ignores environment, data, and scope limits.
- **Omitting residual risks:** Decision makers do not know what could still go wrong.
- **No owner:** Risks sit in documents with nobody tracking them.
- **Failing to update after changes:** Register grows stale and drives wrong test selections.
- **Choosing techniques out of habit:** Using one test type for every risk without examining failure mechanisms.
- **Accepting risk without authority:** Test executors decide on behalf of impacted owners.
- **Not keeping decision history:** Cannot explain why scope or priorities shifted.

## 20. Checklist for Building and Maintaining a Risk Register

Before approving the risk register in a test strategy, the team can review:

- [ ] Product scope, version, and usage context are clear.
- [ ] Risks are described by condition/cause, event, and consequence.
- [ ] Product risks are distinguished from project risks.
- [ ] Identification sources cover requirements, architecture, data, defect history, operations, and relevant experts.
- [ ] Every risk has a unique ID, component, and owner.
- [ ] Likelihood, impact, and rating scales have clear definitions.
- [ ] Severe-impact risks are reviewed individually, not masked by total scores.
- [ ] Priority levels have justification and are revisited when new information arrives.
- [ ] Mitigation controls are distinguished from verification testing activities.
- [ ] Approach specifies objectives, levels, techniques, data, oracles, and evidence.
- [ ] Approach rationale explains the link to the risk mechanism.
- [ ] Risk IDs are linked to relevant requirements, test cases, results, and defects.
- [ ] Residual risks and testing limitations are clearly recorded.
- [ ] Risk acceptance decisions are made by properly authorized individuals.
- [ ] The register has statuses, change history, and next review dates.
- [ ] Untested risks or those lacking evidence are reported transparently.

Recording the risk register and rationale for approach selection grounds the test strategy, prioritizes the right issues, and explains evidence limits. When risks are clearly described, consistently assessed, linked to tests, and updated with changes, the team can focus resources on the consequences most needing prevention or early detection while providing a transparent basis for quality decisions.
