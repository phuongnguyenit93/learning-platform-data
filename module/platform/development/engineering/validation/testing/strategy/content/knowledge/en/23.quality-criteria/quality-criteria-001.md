# Defining Entry Criteria for Each Testing Activity

A testing activity only produces meaningful evidence when the necessary conditions are ready. If testing begins when the build is unstable, requirements are unclear, data is unsuitable, or the environment is not operational, results can become noisy. The team may waste time investigating preparation failures, miss product defects, or draw conclusions based on an invalid run.

**Entry criteria** are the set of conditions that must be met before a testing activity or testing phase is allowed to start. They define the minimum readiness level of inputs, the product, the environment, data, tools, people, and dependencies. Entry criteria help the team decide whether to proceed, prepare further, or accept a controlled exception.

In a validation testing strategy, entry criteria must be defined per specific activity. Unit testing, integration testing, system testing, acceptance testing, performance testing, and security testing have different preparation requirements. A generic checklist can provide a foundation, but an identical gate should not be applied to every activity.

## 1. Why Define Entry Criteria?

Having a build or having testers available is not enough to start an activity. For example, integration testing needs dependent services and matching communication contracts; performance testing needs representative load, data, and environment configuration; acceptance testing needs agreed acceptance criteria and authorized participants.

Clearly defined entry criteria help:

- **Ensure sufficiently reliable inputs:** The product, requirements, data, and configuration have reached a minimum readiness level.
- **Reduce noisy results:** Avoid running tests on an unsuitable environment or build.
- **Use resources effectively:** Testers do not have to wait on dependencies or repeat preparation work.
- **Detect blockers early:** Gaps in data, permissions, tools, or environments are identified before starting.
- **Make decisions transparent:** The team knows the reason for starting, deferring, or accepting risk.
- **Support traceability:** It is possible to identify the conditions under which the activity started and what limitations apply to the generated evidence.
- **Coordinate across teams:** Product owners, developers, QA, operations, and relevant specialists share a clear understanding of preparation responsibilities.

Entry criteria are not meant to add bureaucracy to every minor change. They must be proportionate to the risk and cost of the activity. For local unit testing, some conditions can be checked automatically in seconds. For pre-release acceptance testing, confirming the environment, data, criteria, and approvers may require a stricter process.

## 2. Distinguishing Entry Criteria from Other Criteria

Entry criteria are often confused with Definition of Ready, completion criteria, stop conditions, or acceptance criteria. They are related, yet answer different questions.

| Concept | Primary Question | Example |
|---|---|---|
| Entry criteria | What must be ready before the testing activity begins? | Build deployed to test environment, smoke test passing, and data loaded |
| Definition of Ready (DoR) | Is the item clear enough for the team to begin development or take into execution? | Goal, scope, acceptance criteria, and dependencies are clear |
| Acceptance criteria | What behavior must the feature exhibit to meet the need? | Users can only cancel an order in an eligible state |
| Exit criteria / completion criteria | When does the activity have enough evidence to conclude? | High-priority cases executed, critical defects addressed, or acceptance decision recorded |
| Suspension criteria | When must execution be paused because continuing is no longer useful or safe? | Prolonged environment disconnection or build fails to start |
| Resumption criteria | What must be restored before continuing? | Environment operational again, data verified, and smoke test passing |
| Quality gate | Which quality gate decides whether to transition phases or release? | No unresolved blocker defects remain and mandatory tests pass |

For example, acceptance criteria describe that an eligible order can be canceled. Entry criteria for testing the order cancellation feature might require a build containing the change, ready order accounts and data, an operational order service, and reviewed test cases. Exit criteria then evaluate whether the required scenarios were executed and whether the results pass.

## 3. Principles for Designing Entry Criteria

Entry criteria are valuable when they are specific, verifiable, and tied to the activity's objective.

### 3.1. Observable and Verifiable

Avoid vague conditions such as "stable environment", "sufficient data", or "good build". Describe concrete evidence:

- Health check endpoint returns the expected status.
- Build has an identified build ID and commit.
- Smoke test of foundational flows passes.
- Dataset has confirmed record count, structure, and states.
- Test accounts have appropriate roles and scopes.
- Priority acceptance criteria have been confirmed by an authorized person.
- Log or trace collection tools have been verified.

If a condition cannot be measured directly, state who confirms it, based on what document or evidence, and when it is confirmed.

### 3.2. Focus on Necessary Conditions

Include in entry criteria only conditions that affect the validity or value of the activity. For instance, testing an isolated calculation function does not require an operational staging environment. Forcing a wait on staging can slow down feedback without increasing confidence.

Conversely, end-to-end payment testing should not start without verifying that the endpoint is sandbox, credentials are valid, and a mechanism to clean up test transactions is in place.

### 3.3. Proportionate to Risk and Test Level

Activities with high impact or that are hard to reverse require stricter conditions. Testing data migration, authorization, financial transactions, or disaster recovery demands thorough control of environment and data. A local UI check can use lighter conditions.

### 3.4. Have an Owner

Each condition needs an owner responsible for providing or verifying it. For example, the development team is responsible for delivering the build; operations confirms the environment; QA confirms test data and test cases; the product owner confirms business criteria.

### 3.5. Define Handling When Unmet

Entry criteria are not merely a checklist to tick off. For each unmet condition, it must be clear whether the activity will be deferred, narrowed in scope, redirected to other tests, or started under an exception. The decision must explicitly document limitations and residual risks.

### 3.6. Do Not Turn Entry Criteria into an Absolute Guarantee

Entry criteria confirm that minimum conditions are ready at the time of checking. They do not prove the product is defect-free or that the environment will remain unchanged throughout the activity. The team still needs to monitor conditions during execution and apply suspension criteria when needed.

## 4. Common Condition Groups to Consider

Depending on the activity, entry criteria can be divided into the following groups.

### 4.1. Requirements and Scope

- Testing objective and the decision to be supported are clear.
- In-scope and out-of-scope boundaries for the activity are defined.
- Related requirements, acceptance criteria, or contracts have clear versions.
- Key business questions have been answered or have an assigned owner.
- Main risks and testing priorities have been identified.

### 4.2. Product and Build

- Build or product version has been identified.
- Required build, deployment, or installation steps are complete.
- Changes within the activity scope have been integrated.
- No known blocker defect prevents the activity from achieving its objective.
- Required prior checks, such as compile, lint, or smoke test, have passed.

### 4.3. Test Design and Evidence

- Required test cases, checklists, charters, or scripts are ready.
- Expected results or test oracles are clear enough for the objective to be confirmed.
- Input data and preconditions are described.
- Pass/fail criteria and how results are recorded have been agreed upon.
- Measurement, log, trace, or reporting tools have been configured.

### 4.4. Environment, Data, and Dependencies

- Environment is of the right type and version.
- Required dependent services, endpoints, DNS, and network are operational.
- Database, schema, queue, cache, and storage are in an appropriate state.
- Test data is accessible and eligible for use.
- Configuration, feature flags, timezone, and locale are defined.
- Setup, reset, and cleanup mechanisms have been tested.

### 4.5. People, Permissions, and Tools

- Executors have the necessary skills and time.
- Accounts, roles, tokens, or certificates have appropriate permissions.
- Required testing tools and licenses are ready.
- Necessary approvers or specialists have been identified.
- Defect reporting and incident handling channels are operational.

### 4.6. Safety and Impact Control

- Verified that the environment is not production if the activity is not permitted to run on production.
- Sensitive data is protected or replaced with synthetic/anonymized data.
- A recovery or cleanup plan exists for operations with side effects.
- Network scope and access permissions cover only necessary resources.
- Stakeholders are aware of activities that may generate load or mutate data.

Not every condition group needs to appear in every activity. Select based on actual objectives and impact.

## 5. Defining Entry Criteria by Test Level

### 5.1. Unit Testing

Unit testing typically has a small scope with external dependencies replaced or controlled. Entry criteria may include:

- Source code and test code compile.
- Relevant unit tests have been updated for the requirement or change.
- Fixtures, factories, mocks, and test data can be initialized.
- Test oracles and assertions are sufficiently clear.
- Clock, random seed, or dependencies are controlled if they affect results.
- The test suite can run independently in a development environment or CI.

There is no need to wait for a full system deployment to run unit tests. If unit tests require a real database or service, review the test boundary or explicitly classify it as integration testing.

### 5.2. Component Testing

Component testing validates a module or service within a controlled scope. Entry criteria may include:

- The component is built and configured to the version under test.
- Dependencies are replaced or started as planned.
- Relevant APIs, interfaces, or internal contracts are defined.
- Baseline data and initial state are reproducible.
- Logs or observability mechanisms are sufficient to identify defects within the component.
- Necessary foundational unit checks have been completed.

If the component is tested against a real database or broker, prepare a dedicated namespace, accounts, and appropriate reset mechanism.

### 5.3. API and Contract Testing

Entry criteria may include:

- The contract or schema version under test is published or locked for the activity.
- Provider endpoint or mock environment is ready.
- Authentication, authorization, and test credentials are valid.
- Request/response data and error cases have been prepared.
- Consumer/provider contract tests have matching version mappings.
- Compatibility policies and breaking changes have been identified.
- Request logging, correlation IDs, and sensitive data masking are configured.

For external APIs, confirm the sandbox is operational and usage limits are appropriate. Do not start tests with side effects without verifying the endpoint does not accidentally point to production.

### 5.4. Integration Testing

Integration testing validates components collaborating across real or simulated boundaries. Entry criteria typically include:

- Components to be integrated are deployed or started at compatible versions.
- Contracts, schemas, configurations, and connection details are agreed upon.
- Network, DNS, certificates, secrets, and access permissions have been verified.
- Databases, queues, caches, or dependent services are in an appropriate state.
- Data and namespaces are isolated for the activity.
- Setup, cleanup, and trace collection mechanisms are working.
- Smoke tests of each involved component pass, or remaining defects have been evaluated.

Do not start if a mandatory dependency is unavailable and no suitable simulation option exists. If stubs or fakes are used, explicitly record which real interactions remain unverified.

### 5.5. System and End-to-End Testing

Entry criteria may include:

- Integrated build is deployed to the system environment.
- Core services and required dependencies are operational.
- Environment configuration, feature flags, and endpoints have been verified.
- Representative accounts and data for the roles or journeys to test are ready.
- System smoke test passes.
- End-to-end scenarios and expected results have been reviewed.
- Logs, traces, metrics, and evidence collection mechanisms are accessible.
- Environment is free from other activities that alter data or load unexpectedly.

For UI end-to-end testing, specify browsers/devices, viewports, languages, and access permissions. For transactional journeys, ensure a sandbox, test transaction codes, and compensating mechanisms are available.

### 5.6. Product Acceptance Testing

Acceptance testing confirms the product meets user needs or acceptance conditions. Entry criteria typically include:

- Acceptance scope and acceptance criteria have been confirmed by the owner.
- Candidate build has been deployed to an appropriate acceptance environment.
- Known critical defects have been addressed or have a clear exception decision.
- Data and accounts representative of the usage context are ready.
- Representative users, domain experts, or approvers are scheduled to participate.
- Guides, scenarios, and result recording forms are ready.
- Environment conditions are sufficiently close to the usage context being evaluated.

Do not begin acceptance testing when criteria remain contradictory or authorized stakeholders have not agreed on how key cases should be handled. If acceptance scope covers only part of the product, the report must explicitly state that limitation.

### 5.7. Regression Testing

Entry criteria may include:

- Build containing the change to be tested is identified.
- Impact analysis and selected regression test set have been reviewed.
- Test suite, data, environment, and requirement/test mapping match the current version.
- Always-run mandatory checks have been added to the selection.
- Flaky or blocked tests have clear statuses and owners.
- Time budget and rules for expanding to full regression have been agreed upon.

If changes are broad, dependencies are unclear, or selection metadata is stale, expand the scope instead of starting with an overly narrow subset.

### 5.8. Performance and Load Testing

Performance testing can generate heavy load and affect the system. Entry criteria typically include:

- Objectives, workload, expected load, duration, and evaluation thresholds are defined.
- Environment is sufficiently representative for the question to be answered.
- Data and initial state match the load scale.
- Load generation tools have been verified and time-synchronized.
- Observability infrastructure for metrics, logs, traces, and resources is ready.
- Load limits, network scope, and environment owner approval have been confirmed.
- An emergency stop and post-test recovery plan is in place.
- No other activities skew results or cause unexpected resource contention.

Do not start load testing on production or third-party services without approval and agreed limits. If the environment is smaller than production, explicitly document that results only represent the measured configuration.

### 5.9. Security Testing

Entry criteria may include:

- Scope of assets, endpoints, accounts, and environments permitted for testing is defined in writing.
- Testing objectives, techniques, and limits are agreed upon.
- Dedicated test accounts and permissions are provisioned, sufficient for the scenarios to test.
- Sensitive data is protected; plans exist to avoid or recover from impact.
- Tools and tool versions have been verified.
- Person responsible for responding when critical issues are discovered is identified.
- A process for protecting evidence and reporting findings is in place.

Active security testing can generate abnormal requests or alter data. Scope and boundaries must be clearly confirmed prior to execution. Do not test assets outside the authorized scope.

### 5.10. Compatibility and Accessibility Testing

Entry criteria may include:

- Matrix of platforms, versions, devices, and configurations is defined.
- Priority combinations and required coverage levels are clear.
- Real devices, virtual machines, or browser/device farm services are ready.
- Data, locale, timezone, viewport, and interaction methods are prepared.
- Compatibility or accessibility criteria are agreed upon.
- Assistive tools such as screen readers, keyboards, scanners, or UI reporters are working.

If a combination cannot be run because a device or service is unavailable, mark it as blocked and assess the impact on supported scope.

## 6. Determining Mandatory Levels for Each Condition

Not every condition carries equal importance. They can be classified as:

- **Must (mandatory):** Missing the condition renders the activity invalid, unsafe, or unable to meet its objective.
- **Should (recommended):** The condition increases confidence or efficiency; its absence may be accepted in some cases if limitations are explicitly documented.
- **May (optional):** A useful condition, but not required for every execution.

Example for performance testing:

| Condition | Level | Rationale |
|---|---|---|
| Workload and evaluation thresholds agreed | Must | Without targets, results cannot be interpreted |
| Environment has documented configuration | Must | Need to know which conditions the results represent |
| Resource dashboard ready | Must | Cannot diagnose bottlenecks without minimal observability |
| Near-realistic load data available | Should or Must depending on objective | Workload representativeness depends on data |
| Comparison against previous build available | Should | Useful for trend analysis, though a baseline is not always available |

Classification should be based on objective. If the activity aims to validate large-data processing capacity, representative data may be a Must condition. If only measuring a function's overhead in a microbenchmark, a full system environment may not be needed.

## 7. Describing Conditions in a Testable Form

A good entry criterion should be structured with condition, evidence, verifier, and handling when unmet.

Examples:

| Unclear Condition | Verifiable Condition |
|---|---|
| Build is ready | Build ID recorded in plan; deployment complete; health check endpoint passes; no known blocker defects remain |
| Sufficient data | Dataset `checkout-regression-v3` loaded; record count and verification state match manifest; accounts have required roles |
| Stable environment | Mandatory dependencies pass health checks within verification window; no ongoing maintenance; configuration and versions recorded |
| Tests prepared | Priority cases have steps, data, expected results, and review status; test oracle defined |
| Users ready | Participant list, roles, schedule, and instructions confirmed |
| Appropriate access permissions | Test identities can log in; scope and tenant are correct; out-of-permission actions are denied per test scenario |

Do not invent arbitrary thresholds just to make a condition look quantitative. For example, "health check passes three consecutive times" is only meaningful if that interval and frequency are chosen based on service characteristics. State the rationale or use operational conditions agreed across the organization.

## 8. Process for Establishing and Approving Entry Criteria

A simple process may include:

1. **Define the activity:** State the level, objective, scope, and deliverables to produce.
2. **Analyze dependencies:** Identify the product, data, environment, tools, participants, and related systems.
3. **Identify risks:** Determine what could invalidate results, introduce noise, or create unintended impact.
4. **Draft conditions:** Select mandatory, recommended, and optional conditions; describe required evidence.
5. **Assign owners:** Designate who provides, who verifies, and who has authority to approve exceptions.
6. **Check before starting:** Verify each condition against current evidence.
7. **Make a decision:** Start, defer, reduce scope, or start conditionally.
8. **Record:** Save product version, environment, condition statuses, and decision.
9. **Monitor during execution:** If baseline conditions change, evaluate the validity of collected results.

For recurring activities, condition checks can be automated. For instance, a pipeline confirms build ID, dependency health, schema version, and access permissions before running integration tests. Conditions requiring human judgment, such as sufficiency of business criteria or risk acceptance scope, still require confirmation by an authorized person.

## 9. Decisions When One or More Conditions Are Unmet

When entry criteria are not met, the team should not mark the activity as started normally without recording it. There are several options:

### 9.1. Defer the Activity

Appropriate when a missing condition is mandatory, such as an endpoint pointing to the wrong environment, unsafe data, a build failing to start, or lacking approved test permissions. The team records the unmet condition, the owner, and when to re-evaluate.

### 9.2. Reduce Scope

If part of the environment or data is not ready, independent testing that already meets conditions can proceed. For example, unit testing can continue even if a partner sandbox is down; integration tests depending on the sandbox are marked blocked.

The reduced scope must be explicitly documented to avoid interpreting results as covering the entire objective.

### 9.3. Use Controlled Substitutes

Stubs, fakes, synthetic data, or simulated environments can be used if they still answer the testing question. It must be stated which parts are verified and which parts remain unconfirmed against real dependencies.

### 9.4. Accept an Exception

In some cases, testing can start even if a recommended condition is unmet. An exception must include:

- Unmet condition and rationale.
- Impact on scope, confidence, and risk.
- Mitigation measures or alternative checks.
- Authorized approver.
- Expiration or conditions for ending the exception.
- How limitations will be reported in test results.

Exceptions should not be allowed for mandatory conditions related to safety, access permissions, data, or authorized scope if proceeding could cause unacceptable impact.

## 10. Entry Criteria and Suspension/Resumption Criteria

Entry criteria are confirmed prior to the activity, yet some conditions may change during execution. For instance, a dependent service loses connectivity, a certificate expires, data is modified by another process, or the environment is redeployed.

The team should define when to suspend:

- The build or configuration under test is no longer the identified version.
- Environment instability makes results uninterpretable.
- Shared data or resources are altered unexpectedly.
- Access permissions are no longer appropriate or risk touching out-of-scope systems.
- The activity generates load or side effects exceeding approved limits.
- Measurement or evidence collection tools fail to operate.

Before resuming, re-verify affected conditions, restore data and environment if needed, run a quick check, and explicitly note which tests must be re-executed. Not all results collected before suspension become invalid; the team should evaluate based on timing and scope of change.

## 11. Managing Entry Criteria in CI/CD

Pipelines can automatically verify many conditions before launching a test suite. For example:

```text
preflight:
  verify_build_id()
  verify_required_services_health()
  verify_database_schema_version()
  verify_test_endpoint_is_not_production()
  verify_test_data_manifest()
  verify_required_credentials_and_scopes()
  verify_test_artifacts_and_oracles()

if all_mandatory_checks_pass:
    run_test_suite()
else:
    mark_as_blocked_and_report_missing_conditions()
```

This is a conceptual model. In real implementations, pipelines must avoid printing secrets, check endpoints safely, and distinguish product defects from environment failures. Skipped or blocked jobs should not be treated as passing.

Helpful practices include:

- Tie preflight checks to build ID and commit.
- Use health checks with clear thresholds and timeouts.
- Verify schema/database migrations before integration tests.
- Confirm isolated namespaces and data before parallel runs.
- Verify secret existence and appropriate permissions without exposing values.
- Record each condition's status as pass, fail, blocked, or waived.
- Retain preflight reports alongside test reports for traceability.

## 12. Entry Criteria Template for an Activity

The following template can be used and adapted per activity:

```text
Activity name:
Objective and scope:
Product/build version:

Mandatory conditions:
  - Condition:
    Evidence:
    Verifier:
    Status:

Recommended conditions:
  - Condition:
    Evidence:
    Verifier:
    Status:

Inputs and data:
Environment and dependencies:
Tools and access permissions:
Risk if condition unmet:
Alternative or mitigation:
Exception approver:
Decision: START / DEFER / SCOPE-REDUCED / WAIVED
Confirmation timestamp:
```

This template helps prevent simply ticking checkboxes without evidence. For small activities, fields can be condensed; for high-risk activities, full verifiers and rationales should be retained.

## 13. Example: Entry Criteria for Payment Flow Testing

Suppose a team needs to run integration and end-to-end testing for a card payment flow in a sandbox environment. The goal is to confirm successful transactions, failures, timeouts, and that retries do not create duplicate transactions.

Entry criteria can be defined as follows:

| Condition | Level | Required Evidence | Owner |
|---|---|---|---|
| Build containing payment changes deployed | Must | Build ID, commit, and deployment status | Dev / Ops |
| Order API and payment service operational | Must | Health check and smoke test | Ops |
| Endpoint is provider's sandbox | Must | Verified hostname and environment config | Dev / Ops |
| Sandbox token valid with correct scope | Must | Auth check without exposing token | Integration owner |
| Certificates and TLS valid | Must | Hostname, chain, and expiry check | Ops / Security |
| Test data has defined customers, orders, and amounts | Must | Data manifest and run ID | QA |
| Reset or compensating mechanism for test transactions ready | Must | Cleanup check on sample transaction | QA / Dev |
| Scenarios and oracles reviewed | Must | Test cases, expected results, and reviewer | QA / Product owner |
| Logs and correlation IDs accessible | Must | A test request showing trace | Ops |
| Observer available during test window | Should or Must per schedule | On-call schedule and contact point | Test coordinator |

If the sandbox token is expired, the activity must be deferred or only parts not requiring the token executed. If logs are not ready, some local functions can be tested, but transaction traceability should not be claimed as verified. If the endpoint has not been verified, do not send requests with side effects.

After preflight passes, the team records the build, endpoint, data version, and start time. During execution, if the sandbox goes down or the environment is redeployed, pause affected cases and re-verify conditions before continuing.

## 14. Example: Entry Criteria for Performance Testing

Suppose a team needs to measure throughput of 500 requests/second over an agreed duration. Before running, it is necessary to:

- Lock measurement goals, request types, data distribution, and latency/error thresholds.
- Identify the environment and resource configuration; document differences from production.
- Prepare sufficiently large data and a reproducible initial state.
- Confirm load generation tools can produce the target load without becoming a bottleneck.
- Enable metrics for CPU, memory, connections, database, queues, and latency.
- Check load limits, execution permissions, and allowed time window.
- Define emergency stop thresholds and observers.
- Ensure no other jobs cause resource contention or skew results.

If the environment has only half the resources of the target environment, results cannot be interpreted directly as production capacity. The activity can still be useful for comparing two builds on the same configuration, but the scope of conclusions must be explicitly stated.

## 15. Evaluating and Improving Entry Criteria

Entry criteria should be reviewed after testing activities to determine whether they actually prevented invalid work or created unnecessary bureaucracy.

The team can track:

- Number of times activities were deferred due to unmet conditions.
- Common reasons preflight checks failed.
- Number of times testing started but had to stop due to unstable baseline conditions.
- Rate of environment or data failures mistaken for product defects.
- Number of exceptions accepted and subsequent risks that materialized.
- Preparation time before each activity.
- Number of reruns caused by wrong build, data, or configuration.
- Proportion of conditions verified automatically and reliability of those checks.

If a condition frequently fails, address the root cause. For example, if test data is always missing, improving the seeding and manifest-checking process may be better than asking QA to check manually every time. If a health check is overly sensitive and causes false alarms, tune the check to service characteristics rather than ignoring it completely.

Conversely, if a condition has never helped catch issues and does not affect validity, the team can simplify or remove it. All changes should be reviewed to avoid unintentionally weakening a critical gate.

## 16. Common Mistakes

- **Using the same checklist for every level:** Creates redundant conditions for small tests and misses critical conditions for integration or non-functional tests.
- **Using vague wording:** "Stable environment" or "sufficient data" cannot be verified consistently.
- **Confusing entry criteria with exit criteria:** Readiness before execution is not proof that goals have been met.
- **Requiring every condition even when irrelevant:** Slows down activities without increasing confidence.
- **Not distinguishing Must from Should:** The team does not know which conditions genuinely block starting.
- **Not assigning a verifier:** Conditions are overlooked because everyone assumes another team is responsible.
- **Accepting unrecorded exceptions:** Results are interpreted as complete despite undisclosed limitations.
- **Skipping endpoint and permission checks:** May accidentally test production or perform out-of-scope actions.
- **Not re-verifying after environment changes:** Collected evidence may no longer apply to the new configuration.
- **Treating preflight pass as a quality guarantee:** Entry criteria only confirm readiness, not that the product is correct.
- **Not distinguishing blocked from failed:** An unavailable environment does not mean the product failed, nor can it be counted as passing.

## 17. Entry Criteria Definition Checklist

Before approving entry criteria for an activity, the team can use the following checklist:

- [ ] Testing objective, scope, and level are clear.
- [ ] Related requirements, acceptance criteria, and risks have identified versions.
- [ ] Product/build and configuration under test are ready.
- [ ] Test cases, checklists, oracles, and evidence recording methods are prepared.
- [ ] Environment, dependent services, network, and endpoints have been verified.
- [ ] Data, accounts, permissions, and setup/reset mechanisms are appropriate.
- [ ] Required tools, licenses, logs, traces, and metrics are operational.
- [ ] Mandatory and recommended conditions are clearly classified.
- [ ] Each condition has evidence and a verifier.
- [ ] Options exist when conditions are unmet: defer, reduce scope, substitute, or exception.
- [ ] Exception approval authority and residual risks are defined.
- [ ] Suspension and resumption criteria exist when the environment changes.
- [ ] Preflight status and start decision are saved for traceability.

Defining entry criteria per activity helps the team test at the right time, with suitable inputs and environments. When conditions are clearly written, verifiable, assigned to owners, and proportionate to risk, the team reduces noisy results, uses resources effectively, and knows the exact limits of evidence before making quality decisions.
