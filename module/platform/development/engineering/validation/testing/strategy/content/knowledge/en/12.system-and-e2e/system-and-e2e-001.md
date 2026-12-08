# Defining System-Wide and End-to-End Testing Objectives

A component may work correctly when tested in isolation, yet the entire product still fails when a user performs a complete task. Data may not transfer properly between services, state may become out of sync, access permissions may change at an intermediate step, or an external dependency may respond differently than expected. System testing and end-to-end testing help uncover issues that only emerge when multiple parts collaborate.

For these two types of testing to produce useful evidence, the team must clearly define **which system is being evaluated, which journeys must work from start to finish, which quality attributes must be demonstrated, and what results are sufficient to draw a conclusion**. If the objective is merely to "run E2E" or "test the whole system" without clear boundaries, risks, and criteria, the test suite easily becomes large, slow, and hard to diagnose.

## 1. System testing and end-to-end testing

### 1.1. System testing

System testing evaluates an integrated system as a whole against defined system requirements. The scope may include interfaces, services, databases, configuration, internal components, and integrations within the agreed test boundary.

Typical objectives include:

- Verifying that system functions work properly when components collaborate.
- Checking business rules and processing flows at the system level.
- Evaluating non-functional attributes such as performance, security, reliability, resilience, usability, and compatibility.
- Verifying error handling, access permissions, data, configuration, and behavior when dependencies are unavailable.
- Providing evidence that the system meets agreed requirements and quality criteria.

System testing is typically performed on an integrated build in a controlled test environment. It does not necessarily go through every external system or every step in an actual user journey. The specific boundary depends on the product and evaluation goals.

### 1.2. End-to-end testing

End-to-end testing verifies a complete journey or process from the starting point to the expected business outcome, across the necessary components and boundaries. A journey may span multiple internal services, user interfaces, external systems, queues, providers, or user roles.

For example, a purchasing journey may start when a customer selects a product and end when the order is confirmed, payment is recorded, inventory is updated, and shipping information is created. If the goal is to verify the customer's experience, the journey may start from the user interface. If the goal is to verify an integration process, the journey may start at an API or input event.

E2E is not synonymous with browser UI automation. An end-to-end journey can be tested via APIs, events, services, or a combination of approaches. What matters is that it verifies outcomes across boundaries that are meaningful to the objective.

### 1.3. Two complementary test types

| Criterion | System testing | End-to-end testing |
|---|---|---|
| Primary question | Does the integrated system meet system requirements? | Does a complete journey or process produce the expected business outcome? |
| Scope | The system within a defined boundary | Sequence of steps across necessary components and boundaries |
| Starting point | Integrated system build and system requirements | An action, event, or need that initiates the journey |
| Focus | System functionality and quality attributes | Journey continuity, handoffs, and final outcomes |
| Example | Testing authorization, performance, error handling, and functions of the order management system | Customer places an order, pays, receives confirmation, and tracks shipping |
| Prominent risks | Missing system requirements, misconfiguration, faulty internal interactions | Mismatches between steps, out-of-sync data, failed external integrations |

A system test suite can cover many requirements and quality attributes without walking through a long user journey. An E2E suite can verify critical journeys but cannot prove every system requirement, every error branch, or every non-functional attribute.

Therefore, the two test types should be selected based on risk and required evidence. You should not use a few E2E flows to represent all of system testing, nor assume that a system test suite has already proven every cross-system journey.

## 2. Starting from quality objectives

Before designing scenarios, identify what needs to be demonstrated. Objectives should describe meaningful outcomes, the object being evaluated, test conditions, and how to measure or observe them.

An overly broad objective like "the system is stable" makes it hard for the team to choose tests. It can be turned into more specific objectives:

- At the expected concurrent user load, search flow response time must remain within the agreed threshold.
- Unauthorized users cannot view or modify data belonging to another account.
- When the payment provider times out after accepting a transaction, the system does not create duplicate transactions and can reconcile the status.
- When an internal service is temporarily unavailable, the system responds according to the error policy and recovers when the service comes back online.
- When a customer completes an order, order, payment, and shipping details must link properly to the same transaction ID.

A useful test objective typically answers:

1. **Subject:** Which system, function, journey, role, or integration is being tested?
2. **Conditions:** What are the version, configuration, data, load, and initial state?
3. **Expected behavior:** What must the system do or which attribute must it guarantee?
4. **Evidence:** Which state, data, response, logs, metrics, or results confirm it?
5. **Acceptance level:** Which threshold or condition is used to draw a conclusion?

## 3. Defining system and journey boundaries

### 3.1. Drawing the system boundary

First, identify which components belong to the system under test and which dependencies lie outside the boundary. The boundary may include:

- Web or mobile applications.
- API gateways and business services.
- Databases, caches, and file stores.
- Message brokers and background jobs.
- Authentication, authorization, and identity management services.
- External systems such as payment, shipping, email, or SMS.
- Deployment infrastructure, configuration, monitoring, and platform services.

Not all components need to run live in every test execution. The team may replace a dependency to isolate behavior or create deterministic conditions, but must document what is simulated and supplement evidence at an appropriate level for high-risk boundaries.

### 3.2. Defining journey start and end points

For each journey, document:

- Who initiates the journey: a customer, staff member, another system, or a scheduled event?
- Preconditions before starting: what accounts, permissions, data, and states are needed?
- What is the initiating action or event?
- Which business steps and handoffs must occur?
- Are there decision branches, parallel processing, waits, or retries?
- Which business outcome marks the journey as complete?
- Are there side effects to verify, such as data updates, notifications sent, or audit logs recorded?

The end point is not necessarily a "Success" page on the UI. A payment journey that only displays success while the transaction has not yet been recorded or reconciled has not necessarily met the business objective.

### 3.3. Distinguishing primary journeys and exception journeys

A primary journey usually describes the common or high-value path. However, systems often fail on exception branches:

- The user lacks permissions or the login session expires.
- Input data is invalid or changes between steps.
- A dependency times out, rejects the request, or returns a malformed response.
- Requests are sent repeatedly or arrive out of order.
- One step succeeds, but the next step fails.
- The user cancels or abandons the process mid-way.
- Background jobs are slow, rerun, or execute concurrently.

The team should identify exception journeys based on risk and consequences, rather than testing only a single happy path.

## 4. Risk analysis for prioritizing objectives

It is impossible to test every behavioral combination in a large system. Select objectives and journeys based on failure likelihood, impact severity, detectability, and remediation cost.

Guiding questions:

- If the journey fails, what consequences do users or the business suffer?
- Does it involve money, sensitive data, access permissions, or compliance obligations?
- How many services or providers does the journey cross?
- Are there asynchronous states, retries, timeouts, or concurrent processing?
- Does a recently changed component have many dependencies or a history of defects?
- Is a failure easily detected from logs and monitoring, or does it only surface through complaints?
- Is there a recovery, rollback, or manual handling plan?

A priority matrix can be established:

| Priority level | Characteristics | Approach |
|---|---|---|
| Very high | Could cause financial loss, incorrect transactions, data exposure, regulatory violations, or widespread service outage | System tests and E2E with clear evidence for both success paths and critical failures; consider security, recovery, and reconciliation testing |
| High | Core journeys, multiple integrations, or changes with wide impact | Cover primary branches, handoffs, timeouts, retries, and intermediate states |
| Medium | Supporting features, limited impact, and available workarounds | Select representative scenarios combined with testing at lower levels |
| Low | Minor impact, low usage, or easy recovery | Selective testing with documented scope rationale |

Priority levels should be confirmed with business and technical owners. A low-frequency risk point may still require strict controls if the consequences are severe.

## 5. Translating objectives into test scope

### 5.1. Functional system coverage

Identify key functions and rules to verify at the system level:

- Primary operation flows and decision branches.
- Authentication, authorization, and resource-level permissions.
- Data validation, constraints, and transformations.
- Business states and side effects.
- Internal integrations, messaging, and background processing.
- Behavior on errors, retries, cancellations, and recovery.

Each critical requirement should link to at least one testing activity and an observable expected result. If a requirement lacks evidence or an owner, that is a gap to address.

### 5.2. Non-functional attribute coverage

System testing must consider attributes that cannot be evaluated merely by whether a function returns the correct output:

| Attribute | Definable objective | Appropriate evidence |
|---|---|---|
| Performance | Response time, throughput, resource usage under defined load | Load test results, response time percentiles, CPU, memory, slow queries |
| Scalability | System maintains objectives as load increases per the expected model | Step-load test results, limits, and saturation points |
| Security | Users and services access only permitted resources | Authorization tests, authentication tests, vulnerability scans, and audits |
| Reliability | System maintains or restores service per objectives | Error rates, recovery time, fault test results |
| Resilience | System handles incidents and returns to a consistent state | Failover, restart, retry, reconciliation, and data recovery results |
| Usability | Users complete tasks with an acceptable level of difficulty | Task observation, completion rates, user operation errors, and user feedback |
| Accessibility | Users can operate using required assistive methods | Keyboard navigation, screen reader, contrast, and content structure checks |
| Compatibility | Correct behavior across supported platforms and versions | Browser, device, OS matrix, and test results |
| Operability | Operations team detects, diagnoses, and resolves incidents | Logs, metrics, traces, alerts, and runbooks |

Not every attribute needs E2E testing. Choose the appropriate level and method: performance may need API or system load tests; security needs multi-layer checks; usability needs user observation; resilience needs fault simulation on high-risk components.

### 5.3. Journey-based coverage

For each E2E journey, define:

- Input conditions and initial data.
- Initiating role or identity.
- Participating services and systems.
- Steps, events, and handoffs.
- Expected state after each critical step.
- Final outcome and side effects.
- Error branches or stop conditions.
- Evidence and verification sources.

A good journey test not only checks that the UI renders properly, but also verifies data and state at critical boundaries.

## 6. Designing measurable objectives and acceptance criteria

Objectives should have conditions and thresholds clear enough for others to evaluate the same outcome.

Example performance objective:

> Under a load of 300 concurrent users following the agreed usage scenario, 95% of search requests complete in no more than 2 seconds over a 15-minute measurement window, with an error rate below 1% and resources within operational thresholds.

Example business consistency objective:

> When a payment transaction is confirmed successful by the provider, the order transitions to the paid state exactly once; duplicate callbacks do not create additional transactions or duplicate notifications.

Example authorization objective:

> A user belonging to account A cannot read, update, or download files belonging to account B via the UI or direct API calls.

When setting objectives, agree on:

- Load level and representative behavior distribution.
- Devices, platforms, deployment regions, and configuration.
- Timeframes, timezones, and reference data.
- Measurement methods, tools, and log sources.
- Pass thresholds, warning thresholds, and failure criteria.
- Authority responsible for accepting residual risk.

Avoid setting arbitrary thresholds just to have numbers. Objectives should derive from user needs, SLOs/SLAs, policies, standards, or operational data.

## 7. Building system test and E2E scenarios

### 7.1. System test scenarios

A system test scenario typically includes:

1. Test ID and objective.
2. Linked requirement or risk.
3. System version, configuration, and environment.
4. Starting conditions and prepared data.
5. Execution steps.
6. Expected results at critical checkpoints.
7. Observed results, logs, or evidence.
8. Pass/fail criteria and known limitations.

Example: verify the system rejects API access when the token is expired, returns no sensitive data, records an appropriate audit log, and allows the user to re-authenticate according to policy.

### 7.2. E2E scenarios

An E2E scenario should describe an end-to-end user or business goal. Typical contents include:

- Actor persona or role.
- Journey starting point.
- Preconditions and pre-run data.
- Steps across relevant components.
- Handoff points to verify.
- Final outcome and side effects.
- Data cleanup or state restoration after the test.

Example: customer logs in, selects a product, applies a discount code, pays via test payment method, receives order confirmation, and verifies shipping record creation.

Do not try to verify every internal detail through an E2E scenario. Keep assertions at the business behavior level and verify individual component details at lower levels so that when failures occur, the team can pinpoint the root cause quickly.

## 8. End-to-end example: online ordering journey

Suppose an e-commerce platform has these components: Web App, Order Service, Inventory Service, Payment Service, Shipping Service, Notification Service, and an external payment provider.

### 8.1. System objectives

- Valid orders are created with a unique identifier.
- Inventory is reserved or deducted according to rules.
- Payment amount sent matches the order total.
- Payment result updates the order state exactly once.
- Shipping information is created when the order qualifies.
- Notifications are sent based on confirmed business state.
- Users only access order data within their own permissions.

### 8.2. Successful E2E journey

~~~mermaid
flowchart TD
    A["Customer logs in"] --> B["Selects product and confirms cart"]
    B --> C["Checks price and inventory"]
    C --> D["Creates order awaiting payment"]
    D --> E["Sends payment request"]
    E --> F["Receives valid payment result"]
    F --> G["Confirms order and updates inventory"]
    G --> H["Creates shipping information"]
    H --> I["Sends confirmation notification"]
    I --> J["Customer views order status"]
~~~

The team must verify at critical checkpoints:

| Checkpoint | Data or state to verify |
|---|---|
| Order creation | Unique order ID, products, quantities, prices, and owner |
| Inventory reservation | Available quantity changes according to policy |
| Payment creation | Amount, currency, order ID, and idempotency key are correct |
| Result receipt | Valid signature or callback source; transaction links to the right order |
| Order confirmation | State transitions only once without duplicate records |
| Shipping creation | Address, items, order ID, and handoff state are accurate |
| Notification sent | Correct recipient, content, and business event |
| Order viewing | User sees latest state within permitted scope |

### 8.3. Critical failure journeys

Beyond the happy path, select scenarios based on risk:

- Payment declined: order does not transition to paid; inventory is handled per policy.
- Provider times out after receiving request: system does not create a second transaction on retry.
- Payment callback arrives twice: state and amount are recorded only once.
- Inventory changes before order confirmation: order is rejected or handled per approved rules.
- Notification Service unavailable: order state remains consistent and notification can be retried.
- Another user calls API to view order: system denies access and leaks no data.
- Shipping Service fails after payment succeeds: order remains in a processable state without losing track of the transaction.

These scenarios test end-to-end consistency and resilience when a step does not complete.

## 9. Test data and environments

System tests and E2E depend heavily on data, configuration, and environments. A sound scenario can still yield unreliable results if data is stale, dependencies are unstable, or configuration differs from the objective.

### 9.1. Data preparation

Each scenario must define:

- Input data and reference data.
- Users, roles, and permissions.
- Initial state of orders, payments, or resources.
- Dependent data such as inventory, pricing, promotions, and addresses.
- Unique identifiers for traceability and avoiding collisions across runs.
- Cleanup or restoration approach after testing.

Prefer synthetic data or test accounts. Do not use production personal data or secrets without authorization and proper protection.

### 9.2. Environment selection

The test environment must match the objective:

- Integration environment to test internal services.
- Sandbox to verify communication with external providers.
- Staging or pre-production environment to verify near-real configuration and deployment.
- Dedicated load environment to evaluate performance and resource limits.

Document differences between the test environment and production: versions, configuration, data, permissions, quotas, networking, deployment regions, and dependencies. A passing E2E result in sandbox does not automatically prove production behaves the same way.

### 9.3. Avoiding tests with real-world side effects

For journeys that can create transactions, send notifications, or modify data, use test accounts and test services, or approved isolation mechanisms. Ensure cleanup operations do not alter real data. When using simulated data, document the limitations of the evidence.

## 10. Choosing checkpoints and automation levels

An oversized E2E suite can become slow, brittle due to environment issues, and hard to diagnose. Place checkpoints where they provide the clearest evidence.

- Use unit/component tests for internal logic and boundary conditions.
- Use contract tests for communication between providers and consumers.
- Use integration tests for boundaries between services, databases, brokers, or providers.
- Use system tests to evaluate requirements and attributes of the integrated system.
- Use E2E for high-value business journeys and handoffs requiring end-to-end verification.

E2E automation is suitable when journeys are stable, data is manageable, results are observable, and maintenance cost is reasonable. Exploratory testing remains necessary to uncover issues not captured in scripted scenarios. Some evaluations such as usability, experience, or manual workflows require human observation.

## 11. Entry and exit criteria

### 11.1. Example entry criteria

- Target build version is deployed and identified.
- Essential services and dependencies are ready.
- Environment configuration is verified.
- Test data and accounts are prepared.
- Requirements, oracles, and expected outcomes are sufficiently clear.
- Necessary lower-level tests have passed or remaining defects have been evaluated.
- Required logs, metrics, traces, and evidence can be collected.

### 11.2. Example exit criteria

- High-priority objectives have passing evidence.
- Critical journeys and selected error branches have been executed.
- No critical defects remain unresolved or unaccepted per process.
- Non-functional results have been compared against thresholds.
- Data, states, and side effects have been verified.
- Remaining defects, environment limitations, and uncovered risks are documented.
- Authorized owners have reviewed the evidence and decided next steps.

Entry/exit criteria must be proportional to risk. Do not rely solely on overall pass rate, because one severe defect in the payment flow can be masked by hundreds of passing low-priority tests.

## 12. Result tracking and diagnosability

System test and E2E results need enough information to reproduce issues and identify the boundary where failure occurred. Collect:

- Journey ID, test ID, application version, and environment.
- Test user, data, and pre-run state.
- Timestamp, timezone, and action sequence.
- Requests/responses or events at relevant boundaries, with secrets stripped.
- Logs, metrics, traces, and correlation IDs.
- Before/after data states and side effects.
- Expected result, actual result, and impact level.

For asynchronous journeys, do not merely wait a fixed duration before checking. Use bounded wait conditions, controlled polling, or appropriate completion signals; on timeout, capture state and traces for investigation.

## 13. Measuring coverage and effectiveness

Metrics that can help the team evaluate:

- Percentage of critical system requirements with tests and evidence.
- Percentage of high-priority journeys verified.
- Number of error branches and critical handoffs tested.
- Defects found in system/E2E vs. defects escaped to production.
- Flaky E2E test rate and rerun count.
- Suite execution time and failure investigation time.
- Failure breakdown by product, environment, data, or external dependency.
- Number of residual risks lacking controls or owners.

Do not treat E2E count or automation percentage as the sole measure of quality. A small set of high-risk, stable journeys with strong evidence can be far more useful than a large, hard-to-maintain suite.

## 14. Common mistakes

- **Confusing system tests with E2E:** system tests evaluate the system within defined boundaries; E2E focuses on end-to-end journeys. Define clear objectives for each activity.
- **Testing only the happy path:** ignoring timeouts, rejections, retries, cancellations, permissions, and intermediate states.
- **Treating UI success as proof of completion:** state and business effects must be verified at critical boundaries.
- **Putting every check into E2E:** makes the suite slow, brittle, and hard to diagnose. Distribute checks to the appropriate levels.
- **Not defining the end point:** a journey may stop at an intermediate step yet still be counted as passed.
- **Using shared data:** runs can interfere with each other, causing random failures.
- **Ignoring environment differences:** sandbox and staging do not necessarily match production.
- **Failing to collect traces and state:** cross-service failures are hard to reproduce without correlation IDs and evidence.
- **Using arbitrary thresholds:** criteria should tie to needs, SLOs/SLAs, or confirmed risks.
- **Ignoring residual risks:** a passing result does not mean all risks have been eliminated.

## 15. Checklist for defining system test and E2E objectives

- [ ] System and test boundaries are clearly described.
- [ ] Quality objectives link to specific requirements, users, or risks.
- [ ] Journeys have clear starting points, preconditions, and final outcomes.
- [ ] Participating components, services, and providers are identified.
- [ ] Critical error branches, retries, timeouts, cancellations, and permissions are considered.
- [ ] Expected outcomes and authoritative verification sources are defined.
- [ ] Measurable criteria and pass/fail thresholds are agreed upon.
- [ ] Data, environments, and configurations match the objective.
- [ ] Logs, metrics, traces, and journey traceability are available.
- [ ] Tests are distributed at appropriate levels, avoiding dumping everything into E2E.
- [ ] Entry/exit criteria and decision-makers are defined.
- [ ] Risks, limitations, and uncovered areas are documented.

## 16. Flow for building objectives and evidence

~~~mermaid
flowchart TD
    A["Requirements, users, and quality objectives"]
    B["Define system boundaries"]
    C["Map journeys and handoff points"]
    D["Assess risk and prioritize"]
    E["Select system tests, E2E, and supporting test levels"]
    F["Define data, environment, oracles, and thresholds"]
    G["Execute and collect evidence"]
    H["Evaluate passes, defects, and residual risks"]
    I["Release decision or next action"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    H -. "Gaps or changes" .-> C
    I -. "Operational feedback" .-> A
~~~

System and end-to-end testing deliver value when objectives, boundaries, and evidence are defined upfront. System testing tells whether the integrated system meets requirements and quality attributes; E2E tells whether critical journeys cross components and produce complete business outcomes. By selecting based on risk, testing error branches, and collecting traceable evidence, the team gains a much more reliable basis for evaluating quality before release.
