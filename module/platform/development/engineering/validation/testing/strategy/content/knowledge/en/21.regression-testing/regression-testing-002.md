# Impact Analysis from Code, Configuration, Data, and Dependency Changes

## Learning Objectives

After this lesson, learners can:

- Explain why impact analysis is a critical step for selecting regression tests after each change.
- Identify direct change scope and components, behaviors, data, or systems that may be indirectly affected.
- Analyze the impact of source code, configuration, schema/data, API, and dependency changes.
- Use dependency graphs, requirements traceability, defect history, data flows, and execution traces to form impact hypotheses.
- Assess risk by likelihood, impact severity, propagation, and detectability.
- Select a regression test set based on impact scope and risk level rather than running only tests near the modified files.
- Document assumptions, gaps, testing decisions, and missing evidence.
- Update the analysis when changes or test results show a different impact scope than expected.

## 1. Why Conduct Impact Analysis Before Regression Testing?

Within **VALIDATION_TESTING_STRATEGY**, regression testing verifies that a new change does not break previously working behavior or introduce defects in related areas. However, a change rarely affects only the edited lines of code. It can affect callers, read or written data, runtime configuration, API contracts, asynchronous workflows, and dependent services.

For example, changing shipping fee calculation might modify only one function in the Order service, yet the impact can propagate to order totals, payments, invoices, refunds, revenue reports, and messages sent to the warehouse system. Running only tests for the modified function may miss defects caused by other components using the result under old assumptions.

Impact analysis is the process of identifying parts that may be affected by a change, assessing the severity and propagation paths of that impact, and using the findings to select appropriate test evidence. The analysis does not need to predict every defect with certainty; it must produce grounded hypotheses, highlight areas needing verification, and clarify unknowns.

Impact analysis helps:

- Select the right tests to run and avoid missing related behaviors.
- Prioritize testing at high-risk boundaries and flows.
- Uncover hidden dependencies across code, configuration, data, and services.
- Explain why a small change may require a broad regression scope.
- Reduce full-suite execution time when a subset can be justified as sufficient.
- Document rationale for skipping or deferring a test group.
- Support reviews, release planning, and residual risk assessment.

Do not treat the number of modified files as a proxy for impact scope. A single-line fix in an authentication library can affect multiple applications; a large change in documentation or unused code may have very low runtime impact.

## 2. Distinguishing Change Scope from Impact Scope

These two scopes are related but not identical.

- **Change scope** comprises the parts directly modified: code files, configuration, schemas, migrations, dependency manifests, pipelines, or deployment resources.
- **Impact scope** comprises the parts whose behavior or results may change directly or indirectly, including unmodified parts.

For instance, a change in a date-formatting library can affect date-accepting APIs, report filters, scheduled jobs, and notifications. Those components fall within the impact scope even though none of their files changed.

### 2.1. Impact Layers

| Layer | Content | Examples |
|---|---|---|
| Direct | Modified code or configuration | Pricing function, environment variable, column schema. |
| Callers / consumers | Components using the changed interface | Service calling a function, API client reading a response, consumer receiving an event. |
| Data | Records, structures, states, and storage rules | Migrations, indexes, data types, default values. |
| Integration | Systems communicating via APIs, queues, files, or protocols | Payment provider, warehouse service, identity provider. |
| Operations | Deployment, startup, monitoring, recovery, and scaling | Health checks, autoscaling, secrets, timeouts. |
| Business | User-visible journeys, rules, and decisions | Ordering, refunds, authorization, reporting. |
| Compliance and security | Access control, sensitive data, and auditing | Access permissions, retention, encryption, audit trail. |

### 2.2. Distinguishing Intentional Changes from Unintended Side Effects

Changes may alter behavior intentionally per requirements, such as adding a new order status. Impact analysis must identify both expected changes and behaviors that must remain unchanged.

Clearly specify:

- Which behaviors are allowed to change?
- Which behaviors must continue working as before?
- Which contracts or data must remain backward compatible?
- Which components need synchronized updates?
- Does any change apply only to a specific tenant, region, version, or feature flag?

This helps distinguish regression bugs from accepted differences under new requirements.

## 3. Starting from the Change Description and Purpose

Good impact analysis starts by understanding what problem the change solves. Reading the diff alone may be insufficient without knowing the purpose, requirements, and expected behavior.

### 3.1. Gathering Change Information

For each change, identify:

- Business or technical purpose.
- Related requirements, defects, or incidents.
- Behavior before and after the change.
- Modified components and interfaces.
- Data or configuration requiring updates.
- Added, upgraded, replaced, or removed dependencies.
- Rollout, migration, and rollback plans.
- Known limitations and author assumptions.

Information sources may include pull requests, commit diffs, tickets, designs, API specifications, migration scripts, deployment configs, and discussions with component owners. If the change description conflicts with the code or design, clarify it before finalizing test scope.

### 3.2. Creating a Change Summary

A brief summary can follow this template:

> Modify **[component]** to **[purpose]**. The direct behavior change is **[before/after]**. Related interfaces, data, and configurations include **[list]**. Behaviors that must remain unchanged include **[list]**. Primary risks are **[risks]**.

Example:

> Modify the Payment adapter to support the provider's new API version. Requests add the `captureMode` field, and responses may return a `PENDING` status. Compatibility with legacy transactions must be maintained, and the Order service must not mark an order as paid before receiving a completed status.

### 3.3. Classifying the Change Type

A single change may belong to multiple categories:

- Logic or algorithm change.
- Structural, module, or service boundary change.
- API, event, schema, or data contract change.
- Configuration, feature flag, or secret change.
- Database, migration, or seed data change.
- Library, runtime, image, or external service change.
- Pipeline, build script, test, or deployment change.
- Security, authorization, encryption, or data processing change.

Classification helps identify the appropriate analysis method. For example, dependency changes require checking release notes and version compatibility; migration changes require checking existing data, rollback, and compatibility across multiple application versions.

## 4. Using Dependency Graphs to Trace Impact

A dependency graph describes which components use or depend on which other components. It can be built from architecture docs, import/call graphs, service maps, API contracts, schemas, event flows, or deployment configurations.

### 4.1. Types of Dependencies

- **Function or module calls**: a function, class, or package uses another component.
- **API**: a consumer sends requests to or reads responses from a provider.
- **Data**: components read/write the same table, view, cache, or object store.
- **Events**: a producer emits events and consumers process them.
- **Configuration**: multiple components share keys, secrets, feature flags, or environment variables.
- **Runtime**: components depend on runtime versions, images, drivers, or libraries.
- **Operational**: services depend on network, DNS, identity, queues, storage, or infrastructure.

A dependency graph should distinguish synchronous and asynchronous relationships. When service A calls service B directly, errors can propagate through the call chain. When A emits an event to a queue and B processes it later, the impact may surface with delay and be harder to observe.

### 4.2. Tracing Outgoing and Incoming Directions

When a component changes, examine:

- **Outgoing dependencies**: what does that component call or use; does the change alter how it interacts with its dependencies?
- **Incoming dependents**: what calls or consumes it; do consumers remain compatible?

For example, when changing a Customer API response, check both Customer service with its database and every consumer reading the response. Testing only the API provider can miss clients assuming an old field always exists.

### 4.3. Determining Blast Radius

Blast radius is the scope of components, users, data, or operations that could be affected if the change causes a failure. It can be assessed by:

- Number of related consumers and services.
- Degree of component sharing.
- Number of affected tenants, regions, or versions.
- Criticality of the business flow.
- Likelihood of failure propagation or disruption to other systems.
- Ability to isolate or roll back the change.

A library shared across many services generally has a larger blast radius than a module used in only one feature. However, behavior criticality also matters: a function in a small module might govern access control or financial recording.

### 4.4. Illustrative Dependency Flow Diagram

```mermaid
flowchart LR
    UI[Web / Mobile] --> API[API Gateway]
    API --> ORD[Order Service]
    ORD --> PRICE[Pricing Module]
    ORD --> PAY[Payment Adapter]
    ORD --> DB[(Order Database)]
    PAY --> PSP[Payment Provider]
    ORD --> Q[Event Queue]
    Q --> INV[Inventory Service]
    Q --> NOTI[Notification Service]
```

If `Pricing Module` changes, areas to analyze may include the Order service, APIs returning order totals, the Payment adapter receiving the amount, order data, and events sent to Inventory/Notification if the payload contains modified values. Not every component requires the same testing level; determine actual impact paths and risk levels.

## 5. Impact Analysis from Source Code Changes

Code changes can directly affect logic, control flow, state, performance, or internal contracts.

### 5.1. Logic and Condition Changes

When modifying conditions, calculations, or processing order, identify:

- Which inputs cause the output to change?
- Which true/false branches and combined conditions are impacted?
- Which boundary values and unusual data are relevant?
- Do error, exception, and fallback behaviors change?
- Do any rules rely on execution order?
- Which components use the output?

Changing `>` to `>=` looks minor yet alters behavior right at the boundary. Test values just below, equal to, and just above the threshold, then verify that consumers use the result according to the same rule.

### 5.2. Function Signature or Module Interface Changes

When adding, removing, or changing parameter types, return types, exceptions, or visibility, check:

- All callers and implementations.
- Mocks, fakes, test fixtures, and adapters.
- Serialization or mapping at boundaries.
- Public APIs and other shared modules.
- Binary or source compatibility if it is a library.

A passing build does not guarantee external consumers still work if runtime contracts or semantics changed.

### 5.3. Refactoring and Structural Changes

Refactoring is expected to preserve behavior, yet it can alter call order, transaction boundaries, lazy loading, exception handling, concurrency, or object lifecycles. Identify invariants that must hold and run tests protecting before/after behavior.

Do not treat refactoring as zero-risk just because there are no new business requirements. Changing module boundaries or state management may require integration tests and performance checks.

### 5.4. Asynchronous and Concurrency Changes

When changing threads, executors, queue consumers, retries, or locks, examine:

- Event ordering and idempotency.
- Race conditions and lost updates.
- Timeouts, retries, backoff, and duplicate delivery.
- Deadlocks, starvation, and thread/connection limits.
- Consistency between databases and message brokers.
- State when a process stops midway.

Simple sequential tests may fail to detect concurrency bugs. Select contention tests with synchronization points and observe final state.

### 5.5. Security Changes

Changes to authentication, authorization, encryption, token handling, or auditing must evaluate both permitted and denied access paths. Check roles, tenants, scopes, expiration, permission revocation, legacy data, and client compatibility.

Do not check only that valid users can access resources; verify that unauthorized users cannot read or modify them. If policies change, clearly define accepted new behaviors and old behaviors that must be removed.

## 6. Impact Analysis from Configuration Changes

Configuration can alter behavior without changing code. Changing a single key's value can modify timeouts, endpoints, limits, permissions, algorithms, or toggle features on/off.

### 6.1. Configuration Categories

- Environment variables and runtime parameters.
- Feature flags and rollout configurations.
- Timeouts, retries, pool sizes, and resource limits.
- Endpoints, DNS, TLS, and certificates.
- Database, cache, and message broker configurations.
- Authentication, authorization, and secret configurations.
- Logging, metrics, tracing, and alerting configurations.
- Build, deploy, autoscaling, and health check configurations.

### 6.2. Impact of Value Changes

For each modified key, determine:

- Which components read that key?
- What are the default value and missing-key behavior?
- Are units of measurement and parsing unambiguous?
- What are valid, boundary, and invalid values?
- Is configuration reloaded dynamically or read only at startup?
- Which environments, tenants, or versions receive the change?
- Does it affect compatibility with old configurations?

For example, lowering an HTTP timeout from 30 seconds to 5 seconds can increase failed requests when a provider responds slowly. Increasing retries can add load to dependencies and create duplicate transactions if operations are not idempotent. Therefore, check both direct outcomes and cascading effects.

### 6.3. Feature Flags and Rollouts

Feature flags create multiple coexisting behavior configurations. Test scope should consider:

- Flag enabled and disabled.
- Flags per tenant, user group, or region.
- Default value when the flag is absent or unreadable.
- Changing flags while the system is running.
- Partial rollout and rollback.
- Interactions between new and old flags.

There is no need to test every flag combination if the count is huge. Choose combinations with likely interaction or high impact, while testing default configurations and rollback paths.

### 6.4. Secrets and Certificates

Rotating secrets, encryption keys, or certificates can affect authentication, connections, and decryption of legacy data. Check rotation procedures, key overlap windows, legacy clients, new connections, and recovery if updates fail.

Do not include secret values in test reports. Record only versions or non-sensitive identifiers needed for traceability.

## 7. Impact Analysis from Data and Schema Changes

Data changes often carry high risk because impacts can persist even after code is rolled back. Migrations can alter structures, data types, indexes, constraints, relationships, or how existing records are interpreted.

### 7.1. Schema Changes

When adding, deleting, or modifying columns, tables, indexes, constraints, or data types, check:

- Can older application versions still read/write?
- Can the new application version handle legacy data?
- Do consumers, reports, ETL pipelines, and background jobs use that schema?
- How are null, default, and existing values handled?
- Do queries, indexes, and transactions change performance?
- Does the migration lock tables or cause downtime?
- Can rollback restore structure and data?

### 7.2. Expand-and-Contract Strategy

For schema changes requiring multi-version compatibility, work can be divided into steps:

1. **Expand**: add new structures compatibly, such as adding nullable columns or new tables.
2. **Migrate**: transform or backfill data in batches while continuing to serve older applications.
3. **Switch**: deploy applications reading/writing the new structure, with data checks and monitoring.
4. **Contract**: remove old structures only after no consumers use them and verification is complete.

This is a common deployment pattern, not the only approach. At each step, verify compatibility between application versions, schemas, and data. Do not drop old columns immediately upon deploying the new version if older instances or jobs still use them.

### 7.3. Backfills and Data Transformations

Backfills need verification for:

- Completeness: all in-scope records are processed.
- Accuracy: new values are computed accurately per rules.
- Idempotency: re-running does not corrupt or duplicate data.
- Resumability: can resume after job interruption.
- Performance: does not cause excessive locking or load.
- Reconciliation: before/after counts and totals can be compared.
- Bad data: invalid records are detected and handled explicitly.

### 7.4. Seed or Fixture Data Changes

Changing standard data can affect many tests simultaneously. Identify which tests rely on fixed IDs, counts, ordering, or states. Fixtures should be versioned, and tests should prepare their own data when possible to avoid depending on shared seeds modified unintentionally.

### 7.5. Data and Privacy

Changing how data is collected, anonymized, stored, or deleted can affect tests and data-handling obligations. Identify which fields are stored, retention periods, access permissions, deletion mechanisms, and copies in caches, logs, backups, or analytics systems.

## 8. Impact Analysis from Dependency Changes

Dependencies may be libraries, runtimes, internal services, partner APIs, database drivers, container images, plugins, or cloud platforms. Upgrading dependencies can change default behaviors, protocols, performance, security, and compatibility.

### 8.1. Identifying Dependency Changes

Record:

- Added, upgraded, replaced, or removed dependencies.
- Old and new versions, and supported version ranges.
- Breaking changes, deprecations, and changed defaults.
- API, schema, protocol, or data format changes.
- Transitive dependency changes.
- License changes, security vulnerabilities, or runtime requirements.
- Impacts on builds, packages, containers, and deployment environments.

### 8.2. Checking Compatibility

Do not merely verify that the application builds. Check:

- Source and binary compatibility.
- Protocol/API compatibility between providers and consumers.
- Compatibility with legacy schemas and data.
- Runtime, OS, driver, and container compatibility.
- Default behaviors, timeouts, retries, and exception handling.
- Compatibility during rolling deployments or running multiple versions concurrently.

### 8.3. External Services

For partner APIs or SaaS, changes may come from the provider side without commits in your repository. Monitor API versions, sandboxes, rate limits, schemas, deprecation notices, and SLA changes. Contract and integration tests help detect discrepancies, but distinguish product defects from provider incidents.

### 8.4. Shared Dependencies

An authentication, serialization, or logging library used by multiple services can have a wide blast radius. When upgrading, list consumers and test critical behaviors in each consumer category. You do not necessarily have to run every test in every repository if you can group by usage patterns, but you must have evidence that critical integration patterns have been verified.

## 9. Impact Analysis Across Data and Event Boundaries

Many regression defects occur when one component changes how data is produced or interpreted while other consumers still rely on old assumptions.

### 9.1. API Contracts

When modifying requests or responses, examine:

- Does adding a required field cause older clients to omit data?
- Does removing or renaming fields break consumers?
- Have data types, units, nullability, or enums changed?
- Have error codes and response semantics changed?
- Do consumers ignore new fields or handle unknown values?
- Do two API versions need to be supported in parallel?

### 9.2. Event and Message Schemas

For event-driven systems, verify:

- Does the producer emit the correct schema and version?
- Can older consumers read new events?
- Can new consumers process older events still sitting in queues?
- Have ordering, duplicates, retries, and dead-letter handling changed?
- Do events contain sensitive fields or data no longer permitted to be shared?
- Are idempotency keys and correlation IDs preserved accurately?

### 9.3. Files, Batches, and Data Exchange

Changes to delimiters, encoding, headers, column order, filenames, compression, or delivery schedules can affect receiving systems. Test empty files, large files, malformed rows, special characters, missing data, and resend handling. Verify both record counts and reconciliation results.

## 10. Combining Multiple Sources to Find Impact Areas

No single tool or document always reveals the full scope. Combine multiple sources of evidence.

### 10.1. Diffs and Code Analysis

Diffs show changed lines and files. Reference search, call graphs, type analysis, or static analysis can identify callers, implementations, and related data. However, static analysis can miss dynamically created dependencies, reflection, configuration, or runtime interactions.

### 10.2. Requirements and Test Traceability

Link changes to requirements, acceptance criteria, defects, and test cases. From impacted requirements, locate the tests verifying them and related requirements. Bidirectional traceability helps identify both affected tests and requirements lacking evidence.

### 10.3. Defect and Change History

Defect, incident, hotfix, and rollback histories reveal areas prone to failures. If a module previously caused defects during schema or timezone changes, new changes in that area should be evaluated more carefully.

### 10.4. Code Ownership and Component Experts

Module owners often know hidden dependencies, special data cases, and operational limits. Consult owners when changes touch APIs, schemas, security boundaries, or shared components. Expert reviews supplement details that automated dependency graphs may not capture.

### 10.5. Coverage and Execution Traces

Coverage, test execution traces, or telemetry can show which tests traversed related code regions. However, the fact that a test executed a file does not prove it verified the changed behavior. Use this data to narrow candidates, then inspect the test's assertions and objectives.

### 10.6. Deployment Configuration and Operational Maps

Manifests, deployment charts, pipelines, service maps, and runtime configurations help identify co-located components affected in the environment. A config change may not appear in a call graph yet still alter a service's endpoint, quota, or permissions.

## 11. Assessing Risk of Impacted Areas

After listing potentially impacted components, prioritize by risk. Not every dependency carries equal probability and consequence.

### 11.1. Risk Factors

- **Likelihood**: change complexity, novelty, number of interactions, and defect history.
- **Impact severity**: consequences for users, money, data, security, safety, or operations.
- **Propagation**: number of consumers, tenants, services, and workflows potentially affected.
- **Detectability**: can defects be easily spotted via monitoring or tests?
- **Recoverability**: are rollback, feature flags, or data recovery easy to execute?
- **Irreversibility**: migrations, data deletions, or external actions that cannot be undone.
- **Uncertainty**: missing documentation, dynamic dependencies, or poorly understood changes.

### 11.2. Reference Priority Matrix

| Level | Characteristics | Testing direction |
|---|---|---|
| Low | Isolated scope, few consumers, minor consequence, easy to recover | Direct tests and a few related checks. |
| Medium | Internal dependencies or affects a key journey with controllable scope | Unit/component plus appropriate integration or contract tests. |
| High | Affects many consumers, critical data, transactions, permissions, or shared components | Expand boundary tests, journey regression, and operational checks. |
| Very high | May cause data loss, security flaws, widespread outage, or hard-to-reverse changes | Expert review, deep testing, controlled rollout, rollback plan, and release evidence. |

The matrix is only a supporting framework. Organizational policies or industry standards may mandate specific checks. Do not lower a risk rating simply because testing is time-consuming.

### 11.3. Distinguishing Change Risk from Residual Risk

Change risk is the risk introduced by the modification. Residual risk is the risk remaining after reviews, tests, and controls have been performed. Reports must clearly specify what has evidence, what could not be tested, and who is accountable for accepting residual risk.

## 12. Translating Impact Analysis into Regression Test Selection

Analysis results must lead to a concrete test plan. Each impact area should map to behaviors, risks, test types, and selection rationale.

### 12.1. Selecting Tests by Layer

- **Unit**: modified logic, conditions, boundary values, and algorithms.
- **Component**: interactions among internal classes or modules within the same component.
- **Contract**: request/response, event schemas, and consumer/provider compatibility.
- **Integration**: real databases, queues, caches, APIs, and transactions.
- **System/E2E**: affected business journeys spanning multiple components.
- **Non-functional**: performance, security, reliability, or resilience when changes affect those attributes.
- **Migration/data validation**: structure, existing data, backfills, and reconciliation.

Choose the lowest layer that reliably proves the behavior, then add boundary tests where interactions genuinely create risk. Do not turn every impact into an E2E test, as cost and diagnostic difficulty can increase unnecessarily.

### 12.2. Tiered Regression Test Sets

These can be organized into:

1. **Fast smoke/regression**: verify build, startup, health checks, and core behaviors.
2. **Directly related test set**: verify modified code, config, schemas, or dependencies.
3. **Impact-path test set**: verify callers, consumers, data flows, and related integrations.
4. **High-risk test set**: security, data, transactions, migrations, or performance when needed.
5. **Broad regression**: run the full or larger set before release, on schedule, or when blast radius cannot be reliably bounded.

### 12.3. When Must the Full Suite Run?

Consider running a broad suite when:

- Changes affect widely shared libraries or components.
- No reliable dependency map exists.
- Global or runtime configuration changes.
- Migrations or data changes have broad scope.
- Architectural boundaries or protocols change.
- Selective tests cannot adequately identify all consumers.
- Risk is high or release policies mandate it.

If running only a subset, document the rationale and assumptions. Do not use passing selective tests as evidence for untested parts.

## 13. Change–Impact–Test Traceability Matrix

A matrix turns reasoning into a reviewable plan.

| Change | Expected impact area | Risk | Appropriate test evidence |
|---|---|---|---|
| Modify fee calculation condition | Pricing, order total, payment amount, invoice | Mispricing at boundaries | Unit boundary, component, representative order E2E. |
| Change API response | Provider, consumers, SDKs, legacy clients | Consumer errors or misinterpretation | Contract compatibility, integration with consumer versions. |
| Add required column | Schema, old/new apps, ETL, reports | Migration failure or missing writes | Migration test, backward compatibility, data reconciliation. |
| Reduce timeout | HTTP client, retries, queues, user experience | Increased timeouts, retry load or duplicates | Integration fault test, timeout/retry test, observability. |
| Upgrade auth library | Multiple shared services | Broken login or authorization | Unit, contract, integration, consumer-based security regression. |
| Change default feature flag | User groups, tenants, rollout | New behavior enabled unexpectedly | Toggle on/off, default, rollout, and rollback tests. |
| Change event schema | Producers, consumers, queue backlog, replay | Old consumers fail to parse events | Schema/contract tests, consumer integration, legacy data replay. |

Each row can be expanded with test IDs, owners, environments, statuses, and evidence links. If consumers or risks are unknown, mark "unidentified" for investigation rather than assuming no impact.

## 14. End-to-End Example: Modifying the Payment Adapter

Suppose the team upgrades the Payment adapter to use a provider's new API. The new API requires a `captureMode` field, adds a `PENDING` response status, and changes timeout retry rules.

### 14.1. Direct Change Scope

- Request mapping from Order service to Payment provider.
- Response parsing and status enums.
- Timeout and retry configuration.
- Test fixtures, mocks, and sandbox scenarios.
- Possible migration if additional statuses or reference codes must be persisted.

### 14.2. Impact Areas

- Order service uses payment results to update order status.
- Web/mobile displays status to buyers.
- Webhook handler receives completion or rejection callbacks.
- Reconciliation job reconciles `PENDING` transactions.
- Notification service sends status-based notifications.
- Revenue reports and operations dashboards aggregate transactions.
- Customer support looks up reference codes.

### 14.3. Primary Risks

- Orders marked paid when the provider only returned `PENDING`.
- Retries after timeouts create duplicate payment transactions.
- Callbacks arriving before or after responses overwrite state incorrectly.
- Legacy consumers do not understand the new status.
- Revenue reports count pending transactions as completed.
- New timeout settings increase errors or backlog.

### 14.4. Test Selection

| Objective | Tests |
|---|---|
| Accurate request/response mapping | Unit tests for mappers and parsers with old/new responses. |
| Compatible provider contract | Contract tests or sandbox verification against the new API version. |
| `PENDING` not treated as `PAID` | Component/integration tests for state transitions and order data. |
| Retries do not duplicate transactions | Integration tests with simulated timeouts and idempotency keys. |
| Out-of-order callbacks remain consistent | Delayed/duplicate event tests verifying final state and audit. |
| Consumers display status accurately | API/UI regression for pending payment journeys. |
| Reconciliation handles pending transactions | Job tests with old, new, succeeded, and failed data. |
| Appropriate timeout configuration | Timeout/fault tests and metric monitoring under representative load. |

### 14.5. Conclusion Criteria

The team concludes the change is safe within the tested scope only when requests match the contract, `PENDING` status is not confused with completion, retries do not duplicate transactions, callbacks do not corrupt final state, and critical consumers still work. If production provider behavior could not be tested, the report must explicitly note that sandboxes or fakes were used along with residual risks.

## 15. Impact Analysis in CI/CD and Review Workflows

Impact analysis should happen early and be updated as diffs evolve.

### 15.1. Before Merging

- Authors describe the purpose and scope of changes.
- Identify affected APIs, schemas, configs, and dependencies.
- Link existing tests and propose new ones.
- Run fast tests and impact-area tests.
- Review dependencies, migrations, and rollback risks.

### 15.2. In CI

Pipelines may use change metadata, dependency graphs, or test tags to select relevant sets. However, automated test selection must be verified for accuracy. If file-to-test mappings are unreliable, pipelines can miss critical tests.

Record:

- Analyzed commits and diffs.
- Selection rules or dependency map versions.
- Executed tests and skipped tests.
- Rationale for inclusion or exclusion.
- Results and artifacts for each test.
- Impacted areas lacking corresponding tests.

### 15.3. Before Release

For high-risk changes, verify:

- Regression results in representative environments.
- Version compatibility and multi-stage rollouts.
- Migrations, backfills, and data reconciliation.
- Monitoring, alerts, and post-deploy error detection.
- Feature flags, rollbacks, and recovery procedures.
- Residual risks documented with accountable owners.

### 15.4. Post-Deployment

Production monitoring provides signals about impacts that test environments may not reproduce. Track error rates, latency, business states, queues, reconciliation data, and user feedback. If unexpected discrepancies occur, update the impact analysis and add regression tests to prevent recurrence.

## 16. Limitations and Common Mistakes

- **Looking only at modified files**: misses consumers and related data. Trace dependencies in both directions.
- **Running only tests near edited code**: misses cross-service impacts. Link changes to journeys and integration boundaries.
- **Assuming dependency graphs are complete**: reflection, dynamic configs, or events may not appear in graphs. Combine documentation, runtime traces, and owner reviews.
- **Ignoring configuration changes**: runtime behavior changes even when code does not. Check values, defaults, environments, and rollouts.
- **Testing migrations only on empty databases**: misses legacy data, table locks, and multi-version compatibility. Use representative data and test realistic upgrades.
- **Testing only new consumers**: old consumers may still run during rollouts. Check version compatibility and event backlogs.
- **Treating a passing build as sufficient**: runtime, data, and business behavior bugs can still exist. Select tests by impact area.
- **Running the whole suite without checking assertions**: an executed test does not necessarily verify the risk. Review objectives and expected results.
- **Ignoring skipped tests**: overgeneralizing conclusions from selective evidence. Clearly state scope and limitations.
- **Failing to update when diffs change**: initial analysis becomes stale. Recalculate impact areas on new commits.
- **Failing to retain tests for discovered defects**: regressions may reappear. Add tests at appropriate layers and link them to defects.

## 17. Impact Analysis Record

A record can be used to review and trace testing decisions:

| Field | Content to record |
|---|---|
| Change ID | Commit, pull request, ticket, or release. |
| Purpose | Problem and expected behavior change. |
| Direct components | Modified files, modules, configs, schemas, or dependencies. |
| Impact areas | Related callers, consumers, data, services, journeys, and environments. |
| Dependency paths | Call/API/event/data/config/runtime relationships. |
| Preserved behaviors | Compatibility and invariants that must not break. |
| Risks | Likelihood, impact, blast radius, detectability, and rollback. |
| Selected tests | Test IDs, test levels, environments, and selection rationale. |
| Tests not run | Scope, rationale, limitations, and risk acceptor. |
| Evidence | Results, logs, traces, reports, migration reconciliation. |
| Rollout plan | Feature flags, canary, monitoring, and rollback. |
| Owners | Analyst, reviewers, and component owners. |

The record does not need to be long if the change is small and isolated. For high-risk changes, migrations, or shared dependencies, include enough detail for reviewers to understand the testing scope and rationale.

## 18. Impact Analysis and Regression Planning Workflow

Teams can apply the following sequence:

1. **Understand change purpose**: read requirements, defects, designs, and before/after descriptions.
2. **List direct changes**: code, configuration, schemas, data, dependencies, and pipelines.
3. **Trace dependencies**: find related callers, consumers, services, tables, events, and environments in both directions.
4. **Identify behaviors and invariants**: specify what may change and what must stay unchanged.
5. **Assess blast radius and risk**: examine impact, likelihood, propagation, rollback, and uncertainty.
6. **Select test evidence**: map each risk to unit, component, contract, integration, system, non-functional, or migration tests.
7. **Determine run scope**: choose fast, relevant, high-risk, or broad regression; document rationale.
8. **Execute and observe**: save test results, logs, traces, reconciliation data, and environment versions.
9. **Update analysis**: adjust when diffs, dependencies, or test results change hypotheses.
10. **Report residual risk**: state untested parts, limitations, and the person accountable for acceptance.

## 19. Self-Check

Before finalizing a regression plan for a change, ask yourself:

- Are the purpose and before/after behaviors clear?
- Have direct change scope and impact scope been distinguished?
- Have callers, consumers, data, events, configs, and runtime dependencies been traced?
- Are there behaviors or invariants that must stay intact even though they are not in the diff?
- Does the change affect old versions, rollouts, migrations, or rollbacks?
- Have blast radius and failure consequences been evaluated?
- Does every significant risk have appropriate tests or evidence?
- Does the selective test set miss unmapped dependency areas?
- Are skipped tests and unverified assumptions clearly recorded?
- Are results tied to the tested commit, configuration, data, and environment?
- Is there a plan for post-deployment observation and adding regression tests if defects are found?

## Conclusion

Impact analysis translates a diff into a well-founded regression testing scope. Teams need to understand the change's purpose and distinguish direct edits from callers, consumers, data, configurations, and dependencies that could be affected. Dependency graphs, requirements traceability, defect histories, deployment configs, and execution traces provide complementary perspectives to determine blast radius and risk. When each risk is paired with appropriate tests, run/skip decisions are documented, and unproven areas are made transparent, regression testing can focus where changes are most likely to cause defects while maintaining accurate conclusion boundaries.
