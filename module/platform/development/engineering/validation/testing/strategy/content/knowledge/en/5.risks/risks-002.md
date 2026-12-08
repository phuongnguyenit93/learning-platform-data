# Identifying Risks from Users, Business, Architecture, and Incident History

A testing strategy needs to focus on what can cause the system to fail in real-world usage contexts. Relying solely on a feature list or familiar test cases can cause the team to miss critical risks: users misunderstanding workflows, business rules being applied inconsistently, a dependent service going down, or an old defect recurring after an architectural change.

Risk identification is the process of uncovering uncertain events that can affect quality or business objectives. In a testing strategy, the outcome of this process helps the team decide what to test, the depth of testing, the data and environments to prepare, and what evidence is needed before release. Four key information sources are users, business, architecture, and incident history. Each source provides a different perspective; combining them yields a more complete risk picture.

## 1. Understanding Risk in Testing Activities

Risk is the possibility that an uncertain event or condition occurs and affects objectives. Risks can create losses, disrupt services, corrupt data, violate commitments, or degrade user experience. A problem that has already occurred and requires handling is typically called an incident or existing issue; a risk describes what may happen in the future or may recur.

Example:

- **Risk:** two customers may view each other's order data because access control checks omit the organization condition.
- **Incident:** one customer actually accessed an order belonging to another organization.
- **Control action:** add authorization checks at the API, test data isolation, and monitor denied access attempts.

Risks should be described clearly enough for others to understand the cause, event, and consequence. A useful phrasing template is:

> Due to **[cause or condition]**, **[event that may occur]**, leading to **[consequence]** for **[objective or stakeholder]**.

Example: "Due to the payment system potentially resending notifications upon timeout, an order may be recorded as paid twice, leading to balance discrepancies and refund requests." This description helps the team recognize the need to test idempotency, duplicate notification handling, and transaction reconciliation.

### Distinguishing Risk, Cause, and Consequence

These three parts need to be separated during analysis:

| Component | Question | Example in an ordering system |
|---|---|---|
| Cause/condition | Why might the event occur? | A payment request may be resent when the network is unstable |
| Risk event | What might happen? | A transaction is processed twice |
| Consequence | What is affected? | The customer is charged twice, order data is wrong, and reconciliation effort is incurred |

Do not simply write "payment has risk" or "needs security testing." Such statements do not tell anyone which behaviors need checking. Also avoid turning every technical bug into an independent risk if they share the same cause and consequence; the team can group them under a common risk scenario and list specific test cases.

### Assessing Risk Level

A common approach is to consider likelihood and impact:

\[
Risk\ Exposure \approx Likelihood \times Impact
\]

This is a model to support discussion and prioritization, not an exact absolute measurement. The team can use qualitative scales such as low, medium, high or an agreed point scale. When needed, also consider detectability before consequences occur, blast radius, exposure duration, and recoverability.

Not every low-likelihood risk gets low priority. A rare incident that can expose sensitive data, cause irreversible data loss, or violate legal obligations may still require strict controls. Consider both the reasonably worst-case consequence and existing mitigation measures.

## 2. Identifying Risks from Users

Users are the direct source of truth on how the system is used, what they expect, and what difficulties they encounter. Requirements documents may describe an ideal flow, but real users often operate under different conditions: they use older devices, unstable networks, lack experience, juggle concurrent tasks, or interpret terminology differently from the development team.

### Examining Users, Tasks, and Context

Before designing tests, identify:

- **User groups:** customers, operations staff, administrators, integration partners, or users with different permissions.
- **Goals:** what tasks do users need to complete, and what outcomes matter to them?
- **Frequency and criticality:** which tasks happen frequently, and which occur rarely but carry major consequences?
- **Usage context:** devices, browsers, networks, locations, timing, work environment, and assistive technologies.
- **Limits and expectations:** how long can users wait, which confirmation steps will they accept, and how should they be notified when errors occur?

A feature may work well for power users yet confuse newcomers. For instance, a "Cancel" button on a payment screen might be interpreted as canceling the transaction, canceling the order, or closing the dialog. If the action is unclear, users may create duplicate orders or abandon transactions.

### Leveraging User Information Sources

The team can gather information from multiple channels:

- User interviews and task observation.
- Feedback in surveys, product reviews, and support requests.
- Behavioral logs, task completion funnels, and common user drop-off points.
- Usability testing sessions and trials with representative user groups.
- Feedback from customer support, sales, deployment, and training teams.
- Requirements regarding accessibility, language, devices, and usage environments.

Quantitative data shows where issues occur and how frequently; interviews and observation help explain why. For example, a high form abandonment rate is a signal, but observation or user interviews are needed to determine whether the cause is an overly long form, confusing error messages, or dropped connections.

When using behavioral logs or support data, respect privacy and data policies. Collect only necessary information, restrict access permissions, and avoid putting customers' personal or confidential data into test environments.

### Common User-Originating Risk Categories

| Risk category | Signs to look for | Testing direction |
|---|---|---|
| Misunderstanding actions | Users choose wrongly, repeat actions, or miss status indicators | Usability testing, checking UI copy and state displays |
| Incomplete workflows | Users frequently stop at a step or do not know how to recover | Testing main flows, alternative flows, and post-error continuation |
| Diverse devices and environments | Errors cluster on specific browsers, devices, or networks | Compatibility testing, weak network simulation, and screen sizes |
| Accessibility | Tasks are hard to perform via keyboard, screen readers, or assistive tech | Accessibility testing and evaluation with representative users |
| Abuse or unusual actions | Submitting requests too rapidly, trying multiple codes, entering unexpected data | Rate-limit testing, input validation, and security testing |
| Data expectations | Users misread amounts, times, statuses, or privacy boundaries | Testing display rules, formatting, time zones, and authorization |

Do not treat an isolated piece of feedback as representative of all users. Verify prevalence, consequences, and affected groups; at the same time, pay attention to groups appearing infrequently in data that have critical needs.

## 3. Identifying Risks from Business

Business risks arise when the system fails to properly support the organization's processes, rules, obligations, or operational objectives. A defect may not crash the application yet still cause severe consequences: miscalculating prices, applying the wrong policy, skipping an approval step, or recording invalid statuses.

### Understanding Processes and Control Points

Describe the end-to-end process, including both normal and exception cases. Identify:

- Starting points, completion criteria, and intermediate states.
- Participating roles, permissions, and approval responsibilities.
- Calculation rules, limits, deadlines, and state transition conditions.
- Input data, generated data, and downstream systems receiving results.
- Cancellations, reversals, adjustments, retries, and manual handling cases.
- Critical business timings such as end-of-day close, month-end, reporting periods, or peak hours.

For example, a refund process may require that the order is paid, the requester has appropriate authority, the refund amount does not exceed the captured amount, and each transaction is only refunded within allowed limits. If the team only tests successful refunds, they may miss duplicate refunds, over-refunding, refunds after an order has been adjusted, or requests from unauthorized roles.

### Finding High-Consequence Rules

Rules worth close attention typically include:

- Calculations of amounts, taxes, discounts, fees, interest, limits, and rounding.
- Authorization, segregation of duties, and multi-level approvals.
- Deadlines, effective dates, time zones, holidays, and reconciliation periods.
- Order, transaction, record, or request statuses.
- Uniqueness, duplicate-processing prevention, and data consistency.
- Legal conditions, data retention, deletion, and export.
- Service-level commitments, processing times, and obligations to customers or partners.

Business rules should be confirmed with business domain authorities. Do not infer rules solely from how current code behaves; the software may be enforcing a wrong assumption or an outdated regulation.

### Considering Business Impact

Assess consequences across dimensions such as revenue, cost, customer experience, operations, reputation, legal obligations, and service continuity. The same technical bug can have different levels of impact depending on timing. A fee calculation error at period close can affect far more transactions than a similar bug during internal testing.

| Business scenario | Possible consequences | Testing questions to ask |
|---|---|---|
| Incorrect discount code application | Revenue loss or customers overcharged | Have combination conditions, usage limits, and expiration times been checked? |
| Bypassed approval step | Unauthorized transactions or internal control violations | Which roles are permitted to execute each state transition? |
| Recording a transaction twice | Inaccurate figures, complaints, and reconciliation effort | Do retried requests create additional transactions? |
| Mishandling effective dates | Miscalculating periods, deadlines, or entitlements | How are time zones, boundary timestamps, and period transitions handled? |
| Failure to export data on time | Missed commitments or delayed operational processes | How are high volumes, malformed data, and dependent services handled? |

## 4. Identifying Risks from Architecture

Architecture reveals how the system is split into components, where data flows, which components depend on others, and where trust boundaries lie. Architectural risks are often hard to see when testing features in isolation because they stem from interactions, configurations, distributed state, or infrastructure limits.

### Mapping Components and Data Flows

To identify risks, examine current architecture and data flow diagrams. Record:

- Applications, services, libraries, databases, queues, and infrastructure components.
- Communication protocols, APIs, events, background schedules, and external integration points.
- Sensitive data, where it is stored, where it is transmitted, and where it may be copied.
- Network boundaries, organizational boundaries, trust zones, and authentication mechanisms.
- Shared components, bottlenecks, single points of failure, and redundancy mechanisms.
- Paths of critical business workflows spanning multiple components.

Architecture diagrams need to reflect the running system, not just the intended design. If a diagram is outdated, the analysis may miss an integration or an actual data path.

### Checking Common Architectural Failure Modes

| Area | Potential risk | Verification direction |
|---|---|---|
| Inter-service communication | Timeouts, dropped connections, delayed responses, or malformed payloads | Contract, timeout, retry, and error-handling testing |
| Asynchronous processing | Duplicate, out-of-order, or lost events | Idempotency, ordering, retry, and dead-letter queue testing |
| Database | Update contention, data loss, faulty migrations | Concurrency, transaction, migration, and recovery testing |
| Cache | Stale data, incomplete invalidation, or cross-user data leakage | Expiration, update, key isolation, and consistency testing |
| Authentication and authorization | Trust boundaries bypassed or permissions not propagated properly | Security testing at each entry point and between services |
| Deployment and configuration | Environment differences, missing secrets, or misconfiguration | Configuration, deployment, rollback, and health-check testing |
| Scaling and resource limits | Exhaustion of connections, memory, threads, or queues | Load, endurance, and resource-exhaustion behavior testing |
| Failover and recovery | Failed switchover or inconsistent data | Fault drills, failover, backup, and restore testing |

Useful questions when reviewing architecture:

- Which components are single points of failure? If that component stops, which business workflows are affected?
- What happens when responses arrive late, arrive twice, or never arrive?
- Can the system safely process the same request multiple times?
- Can data be read or modified via an unintended access path?
- Where are the resource limits, and how does the system react when hitting them?
- Is deploying the new version compatible with legacy data and services?
- Can data and services be recovered within committed timeframes?

### Using Architectural Analysis Techniques

The team can combine component diagrams, deployment diagrams, data flow diagrams, dependency analysis, architecture decision record (ADR) reviews, and threat modeling. For each architectural change, identify which quality goals are improved, what new risks emerge, and which assumptions must be verified.

For example, moving from synchronous processing to a queue may help the system handle higher load, but it requires handling duplicate events, out-of-order events, latency, and stuck messages. The test suite should verify those properties rather than merely checking that a message was sent successfully.

## 5. Leveraging Incident History and Operational Signals

Past incidents are real-world evidence of how the system can fail. Incident history helps the team uncover overlooked weaknesses, trigger conditions, how faults propagate, and the effectiveness of current detection mechanisms. Near misses are also valuable because they show the system came close to severe consequences even without causing actual damage.

### Gathering Evidence from Operations

Data sources may include:

- Incident reports, root-cause analyses, and corrective actions.
- Application logs, access logs, distributed traces, and alert notifications.
- Latency metrics, throughput, error rates, resource utilization, and queue depths.
- Support tickets, complaints, refunds, and reconciliation results.
- Deployment history, rollbacks, configuration changes, and data migrations.
- Failed test reports, flaky tests, and defects appearing only in specific environments.
- Recovery drills, penetration tests, and security assessments.

Look for recurring incidents with different symptoms. Multiple timeout alerts across different services might stem from a single overloaded database. Handling each alert individually can cause the team to miss the shared root cause.

### Learning from Incidents Without Blaming Individuals

Post-incident analysis should focus on system conditions, available information, decisions made, and defense layers that worked or failed. A blameless approach encourages participants to share fuller information and helps the team find durable remedies.

For each incident, determine:

1. Actual impact on users, data, and business operations.
2. Triggering event and conditions that allowed the event to spread.
3. Why current controls did not prevent or detect it earlier.
4. Signals that appeared before the incident was confirmed.
5. Recovery method and remaining limitations.
6. Corrective actions that must be verified to prevent recurrence.

Not every incident has a single root cause. A failure may simultaneously require high load, misconfiguration, and missing retry limits. When designing regression tests, reproduce meaningful combinations of conditions rather than only testing the line of code that was patched.

### Turning Incidents into Test Cases

| Historical evidence | Risk to record | Additional tests or controls |
|---|---|---|
| Duplicate transaction created after client retry | Unsafe repeat handling | Resend with same identifier and verify only one business outcome occurs |
| Release corrupted data on a subset of records | Incompatible migration or missing checks | Test migration on a representative data copy, verify postconditions and rollback |
| Service exhausted connections under rising load | Inadequate resource limits and recovery | Load testing, connection exhaustion testing, and verify system recovery |
| Alerts fired after users had already hit errors | Missing signals or slow detection thresholds | Alert testing, synthetic monitoring, and response process drills |
| Bug occurred only in one time zone | Incorrect time assumptions | Boundary time testing, date changes, daylight saving time if applicable, and different time zones |

After fixing a defect, add tests at the layer where the root cause can be reproduced with a stable signal. Higher-layer tests may also be needed if the incident depended on multi-component interaction. Avoid simply duplicating the same test at every layer without clarifying the risk being controlled.

## 6. Combining the Four Sources to Build a Risk Picture

The four information sources complement one another:

- Users show what matters, how they perform tasks, and where the experience hits obstacles.
- Business shows rules, obligations, control points, and consequences of deviations.
- Architecture shows where faults can originate and propagate across components, data flows, or boundaries.
- Incident history shows how the system has failed and what current defense layers are missing.

A risk review session can be held with representatives from product, business, development, architecture, testing, operations, security, and customer support. Start from a critical business flow, trace the user journey through the architecture, review business rules, and cross-check against past incidents.

```mermaid
flowchart TD
    U[User information] --> R[List of risk scenarios]
    B[Business processes and rules] --> R
    A[Architecture diagrams and decisions] --> R
    I[Incident history and operational data] --> R
    R --> P[Assess likelihood and impact]
    P --> T[Prioritize risks]
    T --> C[Design tests and controls]
    C --> E[Collect evidence]
    E --> F[Review residual risks]
    F --> R
```

### Avoiding Blind Spots from Looking at Only One Source

A requirement confirmed by users may still carry business risks if approval rules are unclear. A well-reviewed architecture design may still overlook how users behave unexpectedly. A fixed incident may still recur when scale or operating conditions change.

Cross-check sources rather than treating one source as the complete truth. When contradictions arise, record assumptions and seek appropriate authorities or needed evidence to resolve them. For example, business documentation may state a transaction is sent only once, while logs show clients frequently retry on timeout. This signals a need to clarify whether the system must support safe retries or change the protocol.

## 7. Recording and Prioritizing Risks

After identification, the team needs to store risks in a consistent structure so they can be tracked and translated into a test plan. A risk record should include:

- Unique ID and short description.
- Discovery source: user, business, architecture, incident, or multiple sources.
- Cause, event that may occur, and consequence.
- Affected assets, users, processes, or components.
- Related quality objectives.
- Likelihood, impact level, and priority level.
- Existing controls, evidence, and uncertainties.
- Tests or mitigation actions to execute.
- Owner, deadline, and processing status.
- Residual risk after applying controls.

### Using a Matrix to Support Prioritization

A simple qualitative scale can help the team discuss consistently:

| Likelihood / Impact | Low | Medium | High |
|---|---|---|---|
| High | Medium | High | Very high |
| Medium | Low | Medium | High |
| Low | Low | Low or medium | High |

The matrix is merely a screening tool. The team needs to consider the nature of consequences, blast radius, detectability, recoverability, and mandatory obligations. Risks involving safety, security, privacy, or data loss may require immediate action even if likelihood is rated low.

When multiple risks share the same score, prioritize by irreversible consequences, number of affected users, exposure time, late detectability, and difficulty of recovery. Record the rationale for prioritization so decisions can be revisited when new data arrives.

### Distinguishing Pre-Control and Post-Control Risk

Inherent risk is the risk level before accounting for controls. Residual risk is the risk level after applying control measures. For instance, an API allowing access to customer data carries an inherent risk of unauthorized access. Authentication, organization-level authorization, security testing, and monitoring reduce the risk, though they do not necessarily eliminate the threat completely.

Do not mark a risk as "closed" merely because a test case was created. Confirm that the control has been implemented, tests have run, and evidence meets requirements. If risk remains, record the authorized person accepting it, monitoring conditions, and review timing.

## 8. Translating Risks into a Testing Strategy

Risk-based testing allocates effort according to the criticality and likelihood of risks. It does not mean testing only items rated high; foundational checks and mandatory requirements still need to be executed. The goal is to decide scope, depth, and testing order based on consequences if the system misbehaves.

### Mapping Risks to Test Types

| Risk | Appropriate testing | Required evidence |
|---|---|---|
| Users misunderstand payment status | Component, usability, and E2E testing | Clear statuses, messages, and next actions across success/failure scenarios |
| Inconsistent fee calculation rules | Unit, decision table, and integration testing | Correct results across boundary cases, condition combinations, and representative realistic data |
| Cross-customer access boundary breach | API testing, security testing, and authorization testing | Unauthorized requests rejected and no data leakage |
| Duplicate payment events sent | Integration, fault-tolerance, and concurrency testing | A single business outcome despite receiving multiple identical notifications |
| Dependent service outage | Controlled fault, timeout, retry, and critical E2E testing | Graceful degradation, proper recovery, and no data corruption |
| Old defect recurring after migration | Regression, migration, and recovery testing | Pre/post data satisfies business invariants and a recovery plan exists |

### Choosing the Appropriate Test Layer

Place tests at the smallest layer capable of reliably confirming the risk, while adding higher-layer tests when the risk only emerges through real interactions. Fee calculation rules can be tested deeply with unit tests; data transmission between order and payment services requires contract or integration tests; the customer journey completing a transaction needs a set of core E2E scenarios.

A high risk may require multiple layers of defense: automated tests in the pipeline, design reviews, access controls, monitoring, and operational drills. Do not assume a single test type can prove the entire objective.

### Designing Test Cases from Risk Scenarios

For each scenario, determine:

1. Normal conditions to serve as a baseline comparison.
2. Boundary inputs and condition combinations likely to expose defects.
3. Abnormal behaviors such as timeouts, retries, missing data, duplicate data, or invalid permissions.
4. System state before, during, and after the event occurs.
5. Expected outcomes and business invariants that must hold.
6. Logs, metrics, or evidence to collect for verification and investigation.

For example, with the risk of double-processing payments, testing should not just send two consecutive requests. It should test same idempotency key, different idempotency keys, delayed notifications, two workers processing concurrently, timeout after the provider has charged the funds, and system restart mid-process. Results must confirm that order status, captured amount, and reconciliation data are consistent.

### Maintaining Links Between Risks and Evidence

Each critical risk should link to requirements or quality objectives, test cases, execution results, related incidents, and residual risk acceptance decisions. When an architectural or business change occurs, the team can locate affected tests. When a test fails, the team can also identify which risk is being surfaced.

Code coverage cannot replace this linkage. A block of code can be executed while the business risk remains untested. Measure risk coverage by asking: do critical risks have appropriate controls and evidence?

## 9. Practical Workflow for Risk Identification

A workflow that can be applied to each feature, business flow, or architectural change:

1. **Define scope and objectives:** select the business flow, user group, and quality objectives to examine.
2. **Gather the four information sources:** user feedback, business rules, current architecture, and incident history.
3. **Formulate failure scenarios:** describe causes, events, environment, and possible consequences.
4. **Verify assumptions:** consult knowledgeable stakeholders, cross-check data, and clarify contradictions.
5. **Assess and prioritize:** evaluate likelihood, impact, scope, detectability, and recoverability.
6. **Select control measures:** decide on design changes, processes, monitoring, or test types to add.
7. **Define evidence:** specify which results prove the controls are effective.
8. **Track residual risk:** assign an owner, deadline, and re-review conditions.

```mermaid
flowchart TD
    A[Select feature or business flow] --> B[Gather information from four sources]
    B --> C[Describe cause, event, and consequence]
    C --> D[Cross-check and verify assumptions]
    D --> E[Assess likelihood and impact]
    E --> F[Prioritize risks]
    F --> G[Select controls and tests]
    G --> H[Collect evidence]
    H --> I[Assess residual risk]
    I --> J[Monitor and review when context changes]
```

## 10. Comprehensive Example: Identifying Risks for Order Placement and Payment

Suppose an e-commerce system allows customers to select products, apply discount codes, pay via an external provider, and track orders. The team is preparing changes to increase load capacity and add a new payment method. The review session uses all four sources:

- **Users:** customers report the payment page sometimes spins for a long time and they click the pay button multiple times because they do not know whether the request was sent.
- **Business:** an order may only be recorded as paid once; discount codes have usage limits; delivered orders cannot be canceled through the standard flow.
- **Architecture:** the order service sends requests to the payment provider over the network; results may arrive via synchronous response or webhook; webhooks can be resent.
- **Incident history:** a past timeout caused the system to mark an order as failed even though the provider had captured payment; staff had to reconcile manually.

From this information, the team compiles an initial risk list:

| ID | Primary source | Risk scenario | Consequence | Illustrative priority |
|---|---|---|---|---|
| R-01 | User, architecture, incident | Customer resends request before receiving response and transaction is processed twice | Double charging, complaints, and reconciliation | Very high |
| R-02 | Business | Discount code is applied beyond its limit when multiple requests run concurrently | Revenue loss and inaccurate reports | High |
| R-03 | Architecture, incident | Delayed or duplicate webhook leaves order status out of sync with provider | Order stuck or processed incorrectly | High |
| R-04 | User | User does not know payment is processing and exits page or retries | Abandoned transaction or duplicate requests | Medium to high |
| R-05 | Business, architecture | A delivered order is still transitioned to canceled due to invalid state transition | Inventory error, refund error, or reporting error | High |

The team continues designing controls and tests:

| Risk ID | Measures and tests | Expected evidence |
|---|---|---|
| R-01 | Use idempotency keys; test duplicate sends, concurrency, and timeout after provider processing | Only one charge transaction and one valid order outcome |
| R-02 | Test limit conditions with multiple concurrent requests; ensure limit updates are atomic | Application count does not exceed policy |
| R-03 | Test duplicate, delayed, out-of-order webhooks and periodic reconciliation mechanism | Final state is consistent and recoverable |
| R-04 | Test UI in processing state, timeout notifications, and ability to continue lookup | Users understand status and do not unintentionally create new transactions |
| R-05 | Test state transitions via decision tables and role permissions | Invalid transitions are rejected, related data remains unchanged |

Priorities in the table illustrate the discussion approach. The real team needs to confirm likelihood, impact, incident data, and current control levels before deciding. After deployment, appropriate tests must be run, operational results reviewed, and the risk profile updated if load, providers, or user behavior changes.

## 11. Common Mistakes in Risk Identification

- **Reading only functional requirements:** requirements describe desired behavior but may omit usage context, exceptions, and consequences.
- **Asking only users or only developers:** each side sees part of the picture. Users, business, architecture, and operations must be combined.
- **Using vague labels:** terms like "performance", "security", or "stability" are not testable risk scenarios.
- **Looking only at severe incidents:** near misses, repeated complaints, unusual alerts, and manual reconciliation tasks can also signal weaknesses.
- **Assessing by gut feeling without recording rationale:** preserve data, assumptions, and reasoning so others can review them.
- **Treating scores as absolute truth:** risk matrices support prioritization but do not replace expert judgment or mandatory obligations.
- **Adding tests only after bugs happen:** use incidents to learn while proactively seeking risks before consequences occur.
- **Failing to update risks after changes:** old controls may no longer fit when users, processes, load, or architecture change.
- **Failing to assign owners:** risks without owners and deadlines are easily forgotten after meetings.
- **Closing risks immediately upon creating tests:** evidence that controls work and an assessment of residual risk are needed.

## 12. Quick Review Checklist

When evaluating a feature or major change, the team can use the following questions to open discussion:

**From users**

- Who uses the feature and what tasks do they need to complete?
- At which step might users misunderstand, abandon, or repeat actions?
- What devices, networks, accessibility needs, or contexts alter behavior?
- Is there feedback, usage data, or support requests indicating recurring issues?

**From business**

- Which rules carry major consequences if misapplied?
- Which roles are permitted to execute or approve each action?
- What happens when a transaction is duplicated, canceled, reversed, or delayed?
- Are there deadlines, cutoffs, commitments, or legal obligations to consider?

**From architecture**

- Which components and trust boundaries does data cross?
- What happens when a dependent service slows down, goes down, or returns invalid data?
- How does the system handle timeouts, retries, duplicate events, and concurrent updates?
- Where are single points of failure, resource limits, and recovery mechanisms?

**From incident history**

- What failures or near misses have occurred in similar flows?
- Which alerts or metrics changed before the incident?
- Have past fixes been tested and monitored?
- What conditions could cause an old defect to recur at new scale or in a new architecture?

After answering, translate meaningful findings into risk scenarios, assign priorities, and link them to controls and test evidence.

## Conclusion

Effective risk identification requires combining user perspectives, business requirements, architectural structure, and evidence from incident history. Each source helps uncover different failure modes; by cross-checking them, the team can describe risks clearly, assess consequences, and choose appropriate tests. Maintaining a risk register, linking it to tests, and reviewing it when context changes keeps the testing strategy focused on the issues that matter most to the product and its users.
