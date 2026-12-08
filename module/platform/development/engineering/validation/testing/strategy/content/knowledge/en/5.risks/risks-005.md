# Building a Risk Register and Assigning Tracking Owners

In a validation testing strategy (**VALIDATION_TESTING_STRATEGY**), a risk register helps the team identify uncertainties that may affect quality, schedule, and release decisions. A register is valuable only when each risk is clearly described, prioritized by impact, and assigned to someone responsible for tracking it until it is resolved or accepted.

Risks do not vanish simply because the team logs them in a table. The team must watch for warning signs of change, execute mitigation actions, prepare contingency plans, and report on time. This lesson guides how to build a practical risk register for testing activities, assign owners, and maintain the register throughout the verification lifecycle.

## 1. Understanding Risk Properly in Testing

### 1.1. Risk Is an Uncertain Future Event

A risk is an uncertain event or condition; if it occurs, it can affect objectives. In software testing, that impact could be severe bugs reaching users, unreliable test evidence, schedule delays, increased costs, or release decisions made on incomplete information.

A useful risk description usually has three parts:

**Due to cause X, event Y may occur, leading to consequence Z.**

Example: "Due to the test environment using a different configuration version than production, the authentication flow may work properly on staging yet fail after deployment, leading to users being unable to log in."

This description pinpoints the cause, the event that may occur, and the consequence. From there, the team can select concrete actions such as syncing configurations, checking differences, and verifying the authentication flow on a production-like environment.

### 1.2. Distinguishing Risk from Occurred Issues

Risk speaks to what may happen; an issue is what has already happened and requires immediate handling. The two concepts are related but should not be conflated.

| Concept | Meaning | Example |
|---|---|---|
| Risk | An uncertain event that may affect objectives. | External payment service may suffer downtime during end-to-end testing. |
| Issue | An existing incident or obstacle. | Payment sandbox is returning 503 errors and end-to-end tests cannot run. |
| Assumption | Something temporarily treated as true for planning, yet needing confirmation. | The vendor will provide sandbox accounts before the integration testing date. |
| Dependency | An external component, team, or event needed for work to proceed. | Infrastructure team must provision certificates and open network connections for staging. |

A risk can turn into an issue when the event occurs. When that happens, update the status and link the issue or remediation task so the team stops tracking it as an unrealized possibility.

### 1.3. Distinguishing Product Risks and Test Project Risks

The team should examine at least two perspectives:

- **Product risk:** the possibility that the software behaves incorrectly or fails to meet requirements, such as miscalculating money, leaking data, losing data, or failing under load.
- **Test project risk:** the possibility that testing activities fail to produce sufficiently reliable evidence or finish on time, such as unstable environments, data shortages, skill gaps, flaky test suites, or unready dependencies.

Product risks help decide which areas need deep verification. Test project risks help ensure the team can execute that verification and interpret results accurately.

## 2. Systematic Risk Identification

Do not list only concerns raised in the latest meeting. Look for risks across requirements, architecture, changes, data, environments, testing approaches, and release plans.

### 2.1. Reviewing Requirements and Business Flows

Read requirements and acceptance criteria to spot areas that:

- Carry heavy consequences if mishandled, such as payments, access rights, or personal data.
- Are ambiguous, contradictory, or lack rules for boundary cases.
- Involve multiple states, roles, conditions, or input variants.
- Are hard to observe or hard to recover when errors occur.
- Have recent changes without appropriate regression tests.

For example, a requirement stating "users can cancel orders" does not clarify when cancellation is allowed, how refunds are processed, what happens once the warehouse ships, or when duplicate cancel requests arrive. These ambiguities create business-rule and data risks.

### 2.2. Reviewing Architecture and Dependencies

Trace data flows and inter-component communication. Pay attention to external services, message brokers, databases, caches, queues, background jobs, authentication, networking, and deployment configurations.

Useful questions:

- If a dependent service slows down or stops, how does the system respond?
- Can a request be retried without creating duplicate transactions?
- Can data be updated concurrently or arrive out of order?
- Is there a way to test integration on a representative environment?
- When deploying a new version, are old and new components compatible?

The harder a dependency is to control or observe, the more explicitly the team needs to document limitations and contingency plans.

### 2.3. Reviewing Changes and Defect History

Compare current changes against the previous version: source code, schemas, APIs, configurations, libraries, access permissions, and deployment artifacts. A small change in a shared component can affect multiple flows.

Defect history is also a strong identification source. Recurring bugs, hard-to-reproduce bugs, production-only bugs, or bugs whose root causes were never eliminated should be treated as risk indicators. Do not treat a fixed bug as proof that all related causes have been addressed.

### 2.4. Reviewing Test Execution Capability

Examine factors that can degrade evidence quality:

- Unstable environments or significant differences from production.
- Lack of representative data, boundary data, or historical state data.
- Automated test suites running unstably or depending on execution order.
- Missing access permissions, accounts, certificates, or required tools.
- Lack of people with the right skills or single-person knowledge silos.
- Insufficient time for regression, performance, or security testing.
- Inability to observe logs, metrics, traces, or outputs from dependent systems.

### 2.5. Combining Multiple Identification Methods

| Method | How to execute | When useful |
|---|---|---|
| Team workshop | Invite dev, test, ops, product, and security to surface risks together. | When changes span multiple teams or multiple services. |
| Architecture analysis | Map data flows, communications, and dependencies; locate single points of failure. | When the system is distributed or has complex integrations. |
| Change analysis | Compare commits, schemas, configs, and versions against prior scope. | When assessing a specific release. |
| Past bug review | Classify production bugs, test bugs, and prior release incidents. | When sufficient operational or testing history exists. |
| Assumption analysis | Log assumptions about environments, data, staffing, and vendors; define verification ways. | When plans rely on unguaranteed conditions. |
| "What could go wrong?" scenarios | Walk through a flow and ask what happens if each step fails. | When hunting for boundary, recovery, or operational defects. |

A good identification session should conclude with actionable descriptions, not just a list of keywords like "performance", "integration", or "staffing".

## 3. Building the Risk Register

A risk register is the central place storing consistent information for the team to assess, assign, track, and report. It can be managed in a spreadsheet, a task-tracking tool, or an existing risk management system. The tool matters less than keeping data clear, updated by someone, and reviewed on schedule.

### 3.1. Recommended Fields

A risk record should contain the following fields:

| Field | Content to record |
|---|---|
| ID | Unique code, e.g., RISK-012, for referencing in meetings and reports. |
| Logged date and source | Discovery time and source such as requirements, workshop, past bugs, or architecture analysis. |
| Risk description | Cause, event that may occur, and consequence. |
| Category | Product, integration, data, environment, security, schedule, staffing, or operations. |
| Affected scope | Related feature, service, version, user group, or release milestone. |
| Likelihood | Assessed likelihood of the event occurring within the defined timeframe. |
| Impact level | Consequence if the event occurs on users, data, operations, cost, or schedule. |
| Priority level | Overall assessment outcome along with urgency and plausible timing. |
| Risk owner | An individual or role responsible for tracking and coordinating responses. |
| Actions and action owners | Mitigations, contingencies, deadlines, and the person directly executing each task. |
| Warning signs | Signals or thresholds indicating risk is increasing or the event is approaching. |
| Status and review date | Current status, last update, and next review date. |
| Residual risk | Risk level after mitigation actions; specify if acceptance is required. |

Not every field is mandatory in a small table, but at minimum one must know what the risk is, why it matters, who is responsible, and when action is required.

### 3.2. Writing Specific Risk Descriptions

Avoid descriptions consisting only of a topic such as "lack of data" or "unstable API". Use the cause – event – consequence structure.

| Unclear description | Actionable description |
|---|---|
| Lack of test data. | Due to the staging dataset containing only new accounts, renewal flows with historical data may go untested, leading to renewal defects reaching existing users. |
| Payment integration has risk. | Due to the vendor sandbox not simulating delayed callbacks, the system may update order statuses inconsistently when real callbacks arrive after timeout. |
| Automated tests are unstable. | Due to test cases sharing data and depending on execution order, the pipeline may fail randomly, causing the team to ignore real failure signals or delay releases. |

A specific description tells the owner what signals to watch and tells the team which cause to mitigate.

### 3.3. Avoiding Duplicate or Overly Broad Records

If two descriptions share the same cause, event, and consequence, consider merging them and linking multiple affected components. If a record contains multiple distinct events requiring different handling, split them into separate risks.

For instance, "external service unavailable" may need splitting into a test environment risk of failing to provision the sandbox and a production service outage risk. The two events have different owners, warning signs, and treatments.

## 4. Assessing and Prioritizing Risks

Not every risk requires immediate action. The team must assess risks to focus time on those that can cause major consequences or carry high likelihood.

### 4.1. Assessing Likelihood

A five-level qualitative scale can be used. The team needs to align on definitions and assessment timeframes so members score consistently.

| Level | Reference interpretation |
|---|---|
| 1 – Very low | Unlikely to occur within the scope and timeframe considered; no significant indicators. |
| 2 – Low | Possible but low likelihood; triggering conditions are rare. |
| 3 – Medium | Possible to occur; relevant factors or precedents exist. |
| 4 – High | Significant likelihood; triggering conditions are present or common. |
| 5 – Very high | Almost certain or strong indicators show the event is imminent. |

Likelihood must be tied to a timeframe, such as the current test cycle or before release date. Do not score without stating which period is being assessed.

### 4.2. Assessing Impact

Impact should reflect consequences if the event occurs. Multiple dimensions can be considered:

- Users: number of affected users, ability to continue usage, and degree of disruption.
- Data: loss, corruption, leakage, or irrecoverability.
- Security and compliance: unauthorized access, information disclosure, or breach of obligations.
- Operations: downtime, recoverability, and support load.
- Business: failed transactions, revenue, reputation, and customer commitments.
- Project: delayed testing or release milestones, or significant cost increases.

| Level | Reference interpretation |
|---|---|
| 1 – Negligible | Minor effect, easy to fix, no significant impact on users or goals. |
| 2 – Minor | Limited effect, simple workaround, minimal disruption to work. |
| 3 – Moderate | A flow or user group is affected; significant effort needed to remediate. |
| 4 – Severe | Critical feature disrupted; data or business operations heavily impacted. |
| 5 – Critical | Potential data loss, information exposure, severe violations, or widespread outage. |

When a risk impacts multiple dimensions, use the most severe substantiated consequence or record each dimension separately. Do not average scores to downplay a particularly severe security or data impact.

### 4.3. Using a Matrix to Support Prioritization

A simple approach is multiplying likelihood score by impact score:

**Risk score = Likelihood × Impact level**

With a 1–5 scale, scores fall between 1–25. The following illustrative thresholds can be used, then tuned to project risk appetite and rules:

| Score | Reference level | Handling direction |
|---|---|---|
| 1–4 | Low | Periodic monitoring; note if changes occur. |
| 5–9 | Medium | Define appropriate measures and a monitor. |
| 10–16 | High | Establish clear mitigation plan, deadline, and warning signs. |
| 17–25 | Very high | Escalate early to authorized decision-makers; requires decision to mitigate, delay, or accept risk. |

This is a ranking method to aid discussion, not mathematical probability or a universal standard for every organization. The team needs to apply the same scale consistently and document reasons when adjusting priority levels.

Scores should also not be the sole factor. A risk with critical impact may need priority even when likelihood is low. Timing, spread speed, detectability, and time needed to mitigate also affect urgency.

### 4.4. Reassessing After Actions

Distinguish:

- **Inherent risk:** risk level before applying additional control measures.
- **Residual risk:** risk level still existing after mitigation actions have been executed.

For example, adding contract tests and retry mechanisms can reduce integration failure likelihood. However, the vendor can still suffer outages, so residual risk needs monitoring and a contingency plan.

Never automatically lower scores simply because an action has been planned. Reassess only when evidence confirms the action is complete and genuinely alters likelihood or impact.

## 5. Assigning the Risk Owner

A register full of records without assigned owners quickly becomes outdated. Every critical risk should have a clear owner capable of tracking it and escalating issues to the right decision-makers.

### 5.1. What Is the Risk Owner Responsible For?

The risk owner holds overall accountability for tracking and coordinating the response. They must:

- Understand causes, events, consequences, and affected scope.
- Watch warning signs and changes in risk level.
- Ensure appropriate mitigation actions or contingency plans exist.
- Coordinate with action owners and dependent teams.
- Update status, assessment scores, and residual risk.
- Report or request decisions when exceeding their authority.
- Confirm when the risk is resolved, converted into an issue, or accepted by proper authority.

The risk owner does not necessarily execute every technical task themselves. Their responsibility is ensuring the risk is managed and never forgotten.

### 5.2. Distinguishing Risk Owner from Action Owner

One risk may require multiple actions executed by different people. Separate overall accountability from responsibility for completing individual tasks.

| Role | Responsibility | Example |
|---|---|---|
| Risk owner | Monitors the overall risk, coordinates response, and reports. | QA lead owns the risk of lacking regression data. |
| Action owner | Completes a specific measure by the deadline. | Data engineer builds an anonymized historical dataset. |
| Decision-maker / Acceptor | Holds authority to accept residual risk or alter release decisions. | Release manager or product owner per project rules. |
| Consulted party | Provides specialist expertise or impact evaluation. | Security engineer assesses data exposure risk. |

One person can hold multiple roles when appropriate, but the name of the person holding overall accountability must be clearly identified. Avoid writing generic labels like "QA team", "Dev team", or "everyone" as owner, because nobody holds ultimate accountability to follow up and report.

### 5.3. Criteria for Selecting an Owner

Select someone based on control capability and understanding of the risk, not solely by job title. An appropriate person should:

- Have knowledge of the affected component or process.
- Have access to relevant information and teams.
- Have the ability to request or coordinate mitigation actions.
- Have availability to track the risk throughout its lifespan.
- Know which thresholds require reporting or requesting decisions.
- Have a backup or handover mechanism when absent.

If a risk lies outside the owner's direct control, they can still track it, provided the decision authority and escalation path are explicitly noted.

### 5.4. Assigning Responsibility by Risk Type

The table below suggests suitable roles; the project must assign specific individuals based on its actual structure.

| Risk type | Typically suitable owner role | Groups that can execute actions |
|---|---|---|
| Test coverage and quality | QA lead or test manager | QA engineer, developer |
| Logic bugs or architectural changes | Tech lead or engineering lead | Developer, architect |
| Environment and deployment | DevOps/SRE lead | Infrastructure, operations engineers |
| Data and migrations | Data lead or database owner | Data engineer, DBA, developer |
| Security and privacy | Security owner or delegated role | Security engineer, developer, privacy specialist |
| Third-party integration | Owner of the integrating service | Integration developer, vendor |
| Schedule and cross-team dependencies | Project manager or delivery lead | Relevant team leads |
| Release decisions and risk acceptance | Release manager or product owner per authority | QA lead, engineering lead supplying evidence |

Do not shift ownership of product risks exclusively onto the testing team. The testing team can uncover and report risks, but component owners or business authorities generally must participate in deciding treatments.

## 6. Planning Responses and Warning Signs

After prioritizing and assigning, determine how to respond. A good action clearly states what to do, expected outcome, executor, deadline, and completion evidence.

### 6.1. Common Response Strategies

| Strategy | Meaning | Example in testing |
|---|---|---|
| Avoid | Change plan or design to remove the cause or avoid exposure to the risk. | Delay enabling a new feature until mandatory security tests pass. |
| Mitigate | Reduce likelihood or impact level. | Add contract tests, retry testing, and alerting for payment integration. |
| Transfer/share | Shift part of responsibility or impact under an appropriate agreement. | Engage a specialized testing vendor under a contract with clear liability terms. |
| Accept | Intentionally retain the risk when authorized stakeholders understand and agree to consequences. | Accept leaving an end-of-life browser untested because it falls outside product commitments. |

Transferring does not make the risk disappear. For example, hiring a vendor to perform load testing shifts execution work, yet the team still needs to review result quality and remains accountable for release decisions.

### 6.2. Separating Mitigation Actions and Contingency Plans

Mitigation actions aim to reduce likelihood or impact before the event happens. A contingency plan describes what to do if the event still occurs.

Example for payment vendor unavailability risk:

- **Mitigation:** confirm maintenance windows, test sandbox early, add contract tests, and align on support contacts.
- **Warning signs:** rising timeout rates, sandbox returning continuous errors, or vendor announcing an outage.
- **Contingency plan:** switch to a validated mock test suite for internal checks, flag real integration as lacking evidence, and request a release milestone decision.
- **Escalation condition:** no real integration evidence before release freeze or critical payment flow remains unverified.

Contingency plans need a trigger person, trigger conditions, and concrete actions. Otherwise, they remain vague intentions.

### 6.3. Defining Observable Warning Signs

A risk trigger is a signal indicating risk is growing or an event may be imminent. Choose measurable or observable signals, such as:

- Error or timeout rate exceeding a threshold over a time window.
- Increasing count of flaky test cases across runs.
- Environment not ready before the committed testing milestone.
- Dataset unconfirmed before test start date.
- A new severe bug appearing in a critical business flow.
- Configuration or artifact mismatches against the tested version.
- Owner or vendor failing to respond by an agreed deadline.

Avoid vague triggers like "if things get worse". Record thresholds, signal sources, observers, and actions required when thresholds are breached.

## 7. Example Risk Register for a Test Cycle

Suppose a team is preparing to release a new payment feature. The initial register might include:

| ID | Short description | Likelihood | Impact | Score | Owner |
|---|---|---:|---:|---:|---|
| RISK-001 | Sandbox does not fully simulate delayed callbacks, potentially missing payment status update bugs. | 3 | 4 | 12 | Payment service owner |
| RISK-002 | Staging data lacks historical orders, potentially causing migration tests to miss compatibility bugs. | 3 | 4 | 12 | Data lead |
| RISK-003 | End-to-end test suite shares accounts and data, potentially failing randomly during parallel runs. | 4 | 3 | 12 | QA lead |
| RISK-004 | Staging retry configuration differs from production, potentially creating different timeout behavior post-deploy. | 2 | 5 | 10 | DevOps lead |
| RISK-005 | Load tests do not yet cover concurrent callback spikes, potentially causing bottlenecks under rising traffic. | 3 | 5 | 15 | Engineering lead |

Scores are initial assessments only. Owners need to verify assumptions, add warning signs, and adjust risk levels when new evidence emerges.

### 7.1. Detailed Example of One Record

**ID:** RISK-001

**Description:** Due to the vendor sandbox not fully simulating delayed and duplicate callbacks, the system may update payment statuses inconsistently in production, leading to paid orders still displaying as unpaid or triggering duplicate processing.

**Scope:** Payment callback handler, payment-api, order confirmation flow of the release candidate.

**Initial assessment:** Likelihood 3/5, impact 4/5, score 12/25 — high level per project reference thresholds.

**Risk owner:** Payment service owner.

**Mitigation actions:**
1. Add contract tests for callback format and signatures.
2. Create test scenarios sending delayed, duplicate, and out-of-order callbacks.
3. Verify idempotency mechanisms and order status reconciliation.
4. Collect logs and traces to detect abnormal status updates.

**Action owners:** Developer owning callback handler and QA engineer owning integration scenarios.

**Warning signs:** Rising duplicate callback or timeout rates; count of orders with mismatched payment and order statuses exceeding agreed monitoring thresholds.

**Contingency plan:** Stop enabling the feature for all users, revert to the stable flow if rollback allows, and investigate transactions with inconsistent statuses.

**Reporting condition:** Failing to complete idempotency verification or lacking a reconciliation plan before release approval time.

**Residual risk:** Vendor may still suffer outages beyond team control; production monitoring and a process for handling anomalous transactions are required.

This example shows how a single record can be tracked end-to-end: from identification, assessment, assignment, actions, and triggers to residual risk decisions.

## 8. Tracking, Updating, and Reporting the Register

The risk register must be updated when new information arrives, not just on planning day. Owners must know when to review and what needs reporting.

### 8.1. Establishing a Review Cadence

Risks can be reviewed at these milestones:

- During test planning and scope definition.
- Before starting a major testing phase.
- During progress tracking or periodic risk meetings.
- Whenever major changes occur to requirements, code, config, environments, or dependencies.
- When severe defects, incidents, or breached triggers appear.
- Before release decisions and during handover to operations.

Frequency should match risk level and rate of change. Very high risks may need daily or event-driven tracking; low risks can be reviewed on a lighter cadence.

### 8.2. Updating Statuses Consistently

The following statuses can be used:

| Status | Meaning |
|---|---|
| Newly logged | Risk just discovered, not yet fully assessed. |
| Assessing | Verifying causes, likelihood, impact, or owner. |
| Mitigating | Mitigation actions assigned and in progress. |
| Monitoring | Measures deployed or risk conditionally accepted; triggers being watched. |
| Occurred / Converted to issue | Event has happened and needs management as an issue. |
| Closed | Risk no longer applies or has been addressed with appropriate evidence. |
| Accepted | Authorized person accepted residual risk and monitoring conditions if any are recorded. |

Do not close a risk merely because an action ticket is marked done. Verify whether the measure is effective, assess residual risk, and log the closure or acceptance rationale.

### 8.3. Reporting What Decision-Makers Need to Know

Reports should not merely count risks. State:

- Existing very high or high risks and upward/downward trends.
- Risks with triggers that have fired or are nearing thresholds.
- Overdue actions and people needing support.
- Residual risks that may affect release decisions.
- Decisions required from management or product owners.
- Changes in scope, assumptions, or ratings since the last report.

If risk acceptance is required, the record must specify the authorized person, rationale, acceptance scope, validity period, and re-review conditions. The risk owner may propose acceptance, but cannot unilaterally accept beyond granted authority.

### 8.4. Handing Over Responsibility During Staff Changes

When an owner changes teams, takes extended leave, or loses control authority, designate a replacement. Handover includes risk description, status, triggers, open actions, deadlines, past decisions, and relevant contacts.

Never leave a critical risk unowned. If a replacement cannot yet be assigned, report it as a governance gap needing resolution.

## 9. Register Template and Review Template

The template below can be used to create a project register. Fields can be adjusted to internal processes, while preserving the link between description, priority, owner, actions, and tracking.

~~~text
ID:
Logged date:
Discovery source:
Risk category:

Description (cause - event - consequence):
Affected scope / version:
Likelihood (1-5):
Impact level (1-5):
Score and priority level:
Assessment rationale:

Risk owner:
Action owner(s):
Mitigation actions:
Deadline:
Completion evidence:

Warning signs / trigger thresholds:
Monitoring source:
Contingency plan:
Reporting / escalation condition:

Inherent risk:
Residual risk:
Status:
Acceptor (if applicable):
Last review date:
Next review date:
~~~

In each review session, the owner can briefly answer:

1. What has changed since the last update?
2. Have likelihood or impact increased? What is the evidence?
3. Which triggers have fired or are approaching thresholds?
4. Which actions are complete, and which are overdue?
5. Does residual risk require a decision or support?
6. Who is responsible for the next step and what is the deadline?

## 10. Common Mistakes

- **Writing overly generic risks:** "poor performance" specifies neither cause nor consequence. Describe a concrete event in a flow and its triggering conditions.
- **Failing to separate risks from issues:** incidents that have happened need issue handling; remaining risks need ongoing monitoring.
- **Scoring by gut feel:** agree on scales, assessment timeframes, and rationales to avoid arbitrary scores.
- **Logging scores without actions:** high risks need an owner, measures, deadlines, and triggers.
- **Assigning ownership to an entire group:** designate one individual with overall accountability, then assign action owners per task.
- **Conflating risk owner with task executor:** someone executing one ticket is not necessarily accountable for tracking the whole risk.
- **Lowering scores before actions finish:** reassess only once evidence of measure effectiveness exists.
- **Accepting risks without proper authority:** record the decision-maker, scope, and validity period of acceptance.
- **Failing to update triggers:** warning signs must tie to data sources and observers.
- **Failing to hand over:** unowned risks are easily forgotten during staffing or project phase transitions.

## 11. Pre-Finalization Register Review Checklist

- [ ] Risks are identified from requirements, architecture, changes, data, environments, and test plans.
- [ ] Each description contains concrete cause, event, and consequence.
- [ ] Risks are separated from occurred issues, assumptions, and dependencies.
- [ ] Affected scope and versions are clearly noted.
- [ ] Likelihood, impact scales, and priority thresholds are agreed upon.
- [ ] Severe risks are prioritized based on consequences and timing, not scores alone.
- [ ] Every critical risk has a specific owner.
- [ ] Action owners, actions, and deadlines are defined.
- [ ] Warning signs, monitoring sources, and escalation conditions are observable.
- [ ] Contingency plans are recorded for necessary risks.
- [ ] Residual risks and acceptance decisions have solid bases and proper authority.
- [ ] Review cadence, status updates, and handover mechanisms exist.

## Conclusion

A risk register helps the team turn uncertainty into trackable, actionable information. Each risk needs to be described by cause, event, and consequence; prioritized by likelihood and impact; assigned to an owner coordinating the response; and backed by clear actions, warning signs, contingency plans, and review schedules. When maintained with transparent evidence and decisions, the register lets the team focus testing on critical risks and make better-grounded release decisions.
