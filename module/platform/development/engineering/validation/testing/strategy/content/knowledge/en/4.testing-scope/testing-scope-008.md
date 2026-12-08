# Managing Assumptions About External Services and Shared Systems

## Learning Objectives

After this lesson, learners can:

- Identify external services, shared systems, and dependencies outside the testing team's direct control.
- Distinguish assumptions, constraints, dependencies, and risks; document assumptions in a verifiable manner.
- Define testing scope for integrations and shared systems.
- Choose among testing with real services, test environments, service virtualization, and test doubles.
- Manage data, access permissions, usage schedules, interference from multiple teams testing concurrently, and environment limits.
- Build handling plans when dependencies are slow, failing, change contracts, or become unavailable.

## 1. Why Manage Assumptions About Dependencies?

Within **VALIDATION_TESTING_STRATEGY**, defining testing scope is more than listing product features. A system often relies on many different components: payment gateways, identity services, email systems, data platforms, partner APIs, message queues, shared databases, or internal services operated by other teams. These components can directly affect test results even when the team does not own their source code, environments, or deployment schedules.

If a team implicitly assumes a service is always available, data is always clean, APIs never change, or a shared environment is used exclusively by their own team, test results can become misleading. A failing test case might be caused by the product, a dependency, configuration, or another team altering data. Conversely, tests may pass because a test double is overly simplified while real integration fails.

Therefore, testing scope must clearly answer:

- Which services and resources does the system depend on?
- What is the team assuming about the behavior, data, availability, and usage permissions of dependencies?
- Which assumptions have been verified by contracts, documentation, tests, or operational evidence?
- Which components will be tested for real, which will be simulated, and what are the limits of each approach?
- Who is responsible for providing environments, data, access permissions, and incident handling for each dependency?

The goal is not to control every external system. The goal is to clarify boundaries, manage risk, and ensure test conclusions accurately reflect what was tested.

## 2. Distinguishing Dependencies, Assumptions, Constraints, and Risks

These concepts frequently appear together but carry distinct meanings:

- **Dependency:** a service, system, data source, team, or condition needed for the product or testing to operate. Example: the authentication service must issue a token before calling the order API.
- **Assumption:** something the team temporarily treats as true for planning or test design, though not yet fully verified. Example: the payment sandbox will return simulated transaction results within a few seconds.
- **Constraint:** a boundary or limit that must be obeyed. Example: the test environment only permits 20 requests per second, or the team may not use real personal data.
- **Risk:** the possibility of an event occurring and impacting objectives. Example: a vendor changes a response format without notice, breaking the integration.

One dependency can create multiple assumptions and constraints. If an assumption is wrong, a risk can materialize. Example:

| Item | Details |
|---|---|
| Dependency | External provider's identity API |
| Assumption | Sandbox tokens share the same structure and expiration rules as production tokens |
| Constraint | Real user accounts or user data cannot be used in the sandbox |
| Risk | Token expiration behavior in production differs from sandbox, causing token refresh flows to fail after deployment |
| Verification approach | Cross-check the API contract and explicitly test token expiration, revocation, and refresh flows |

Never record an assumption as if it were a confirmed fact. Clearly document its status, verification owner, required evidence, and review timing.

## 3. Mapping External Services and Shared Systems

Before designing tests, the team must identify components lying outside its ownership boundary that can affect the behaviors to test.

### 3.1. Common Types of Dependencies

| Dependency type | Examples | What to clarify |
|---|---|---|
| Partner APIs | Payment, shipping, identity verification, exchange-rate feeds | API contracts, auth, rate limits, errors, timeouts, versions, and change policies. |
| Platform services | Email, SMS, push notifications, file storage | Delivery status, retry mechanisms, sending limits, mock data, and result observability. |
| Shared internal systems | Identity provider, centralized config, queues, data warehouses | Owners, maintenance schedules, per-environment configs, tenant and data isolation. |
| Shared infrastructure | Databases, clusters, caches, test servers, networks | Resource levels, access rights, resource contention, backups, resets, and usage schedules. |
| Reference data | Product catalogs, price tables, region codes, geographic data | Data source, version, update timing, consistency, and usage permissions. |
| Legacy systems | Inherited applications, batch jobs, legacy protocols | Actual contracts, run schedules, data formats, undocumented behaviors, and recoverability. |

### 3.2. Drawing Boundaries and Interaction Flows

A simple diagram helps the team see which systems lie within ownership scope and which are dependencies:

```mermaid
flowchart LR
    U[User or client] --> A[Application Under Test]
    A --> I[Shared Identity Service]
    A --> P[External Payment API]
    A --> Q[Shared Queue]
    Q --> N[Notification Service]
    A --> D[(Test Database)]
```

The diagram should show test-meaningful interactions: protocols, call direction, data flowing across, authentication mechanisms, points where state changes, and where results can be observed. If a flow has multiple asynchronous steps, indicate how events are correlated, such as transaction IDs or correlation IDs.

There is no need to describe the entire architecture down to implementation details. Focus on boundaries that can change test outcomes or scoping decisions.

## 4. Identifying and Managing Assumptions

Assumptions should be written as concrete, verifiable statements, avoiding vague phrasing such as "the partner service works normally" or "data will always be valid."

A useful assumption record can contain:

1. **ID and statement:** a sentence describing what is being assumed.
2. **Related dependency:** affected service, API, environment, or team.
3. **Rationale and scope:** why this assumption is needed and which scenarios rely on it.
4. **Status:** unverified, verified, refuted, provisionally accepted, or expired.
5. **Owner:** person or team accountable for checking and updating it.
6. **Verification evidence:** contracts, docs, test results, vendor confirmations, or observational data.
7. **Review deadline:** timing or event requiring the assumption to be re-checked.
8. **Fallback if false:** impact on scope, plan, environment, or release decisions.

Example assumption register:

| ID | Assumption | Verification approach | Owner | Status and handling if false |
|---|---|---|---|---|
| `ASM-01` | Payment sandbox supports success, declined, and pending transaction statuses. | Cross-check sandbox docs and run integration tests for each status. | Payment integration team | Unverified; if statuses are missing, add simulation and clearly state what wasn't tested with the real provider. |
| `ASM-02` | Identity API returns 401 when a token expires. | Test expired tokens in test environment and check against contract. | Identity integration team | Verified; revisit when the provider updates versions. |
| `ASM-03` | Catalog data in the shared environment is loaded before each test cycle. | Verify data version and load timestamp before running. | Test data owner | Unverified; halt data-dependent cases if the dataset is on the wrong version. |

An assumption should only be marked verified when evidence matches the scope. For instance, documentation stating an API supports timeouts does not prove timeouts are configured right in the application. Both the contract and actual integration behavior must be tested.

### 4.1. Prioritizing Verification by Risk

Not all assumptions carry equal weight. Prioritize assumptions whose falsity would invalidate test results or cause major consequences:

- Impact money, access permissions, personal data, or data integrity.
- Could make the system report success even when the transaction did not complete.
- Could create duplicate data, data loss, or unrecoverable states.
- Rely on external contracts that change frequently or lack reliable test environments.
- Could cause multiple teams to fail together or create interference on shared environments.

Verify high-risk assumptions before relying on them for critical conclusions. For low-risk assumptions, the team may provisionally accept them while clearly documenting limits and review triggers.

## 5. Choosing How to Test Dependencies

There are multiple ways to bring dependencies into testing scope. The choice depends on what needs to be proven, environment reliability, access permissions, cost, and risk level.

### 5.1. Testing with Real Services

Calling real services fits when verifying actual integration, protocol behavior, authentication, network settings, permissions, or multi-system interactions.

Advantages:

- Verifies the dependency's actual contract and behavior.
- Can catch differences in configuration, certificates, permissions, serialization, timeouts, and error handling.
- Produces more direct evidence of the live integration flow.

Limitations:

- Environments may be unstable, rate-limited, or subject to maintenance windows.
- Data and transactions may leave side effects, incur costs, or send real notifications.
- Results are hard to repeat if partner data, state, or responses change.
- The team may not be able to simulate rare failures or dangerous scenarios.

Use only accounts, endpoints, and data permitted for test environments. Before running, verify rate limits, data cleanup methods, ability to refund or cancel simulated transactions, and safeguards against sending notifications to real users.

### 5.2. Using Sandboxes or Provider Test Environments

Sandboxes usually allow simulated transactions without impacting production systems. This is helpful for checking integration flows, but never assume a sandbox behaves identically to production.

Verify:

- Do API versions and schemas match production?
- Are authentication, permissions, token lifetimes, and signatures identical to production?
- Which success, declined, pending, timeout, and retry states can the sandbox simulate?
- Are there differences in data, latency, rate limits, or callback mechanisms?
- Does the provider have maintenance schedules or data reset rules?

Sandbox results prove behavior in the sandbox under tested conditions. Unchecked differences must be documented as evidence limitations.

### 5.3. Using Service Virtualization or Test Doubles

When dependencies are unavailable, costly, or require tight response control, the team can simulate services. Common forms include:

- **Stub:** returns predefined responses for a call.
- **Mock:** simulates interactions and can verify expected calls, parameters, or call ordering.
- **Fake:** simplified implementation with working behavior, such as an in-memory data store.
- **Service virtualization:** simulates the contract and partial behavior of a dependent service or system, potentially including state, latency, and errors.

Terminology can vary slightly across teams or tools; what matters is clearly describing what the test double simulates and what it does not simulate.

For example, to test how the app handles timeouts from a shipping API, service virtualization can be configured to:

- Return success immediately.
- Return 429 errors when exceeding rate limits.
- Not respond for longer than the application's timeout threshold.
- Return 5xx errors for a controlled percentage of requests.
- Send duplicate or delayed callbacks.

Simulation makes scenarios repeatable and controllable. However, it is only valuable if it accurately reflects the contract under test. If a test double invents a schema different from the provider's, tests may pass while real integration fails.

### 5.4. Combining Multiple Approaches

Usually, a strong strategy combines:

| Goal | Suitable approach |
|---|---|
| Test logic handling success, rejection, and timeout responses | Unit tests with well-configured stubs or mocks. |
| Test schemas and interaction rules between two parties | Contract tests between consumer and provider. |
| Test real configuration, authentication, and communication | Integration tests with an authorized sandbox or real service. |
| Test rare errors, duplicate callbacks, and controlled latency | Service virtualization or test doubles. |
| Validate end-to-end journeys close to production | End-to-end tests in a representative integration environment within safe limits. |

No single approach proves everything. Conclusions must state which parts were tested for real, which were simulated, and which still rely on other validations.

## 6. Verifying Contracts Between Systems

When two systems are developed independently, integration contracts anchor shared understanding of requests, responses, events, and error rules.

Contracts should specify:

- Endpoints, methods, schemas, data types, required fields, and optional fields.
- Authentication, permissions, signatures, encryption, and sensitive data handling.
- Status codes, error structures, timeouts, retries, and rate limits.
- Version compatibility rules, new fields, removed fields, and semantic changes.
- Pagination, sorting, consistency, and event ordering mechanisms if applicable.
- Idempotency rules, callbacks, correlation IDs, and duplicate message handling.

**Contract testing** verifies whether the provider and consumer adhere to the agreed contract. Consumer-driven contract testing typically captures expectations needed by the consumer; the provider verifies its service version still meets those expectations.

Contract tests do not replace integration tests. They verify schemas and certain contract behaviors, yet do not prove networking, permissions, configurations, latency, or real system-wide state work properly. Combine automated contract checks with representative integration tests.

When a contract changes, the team must evaluate:

1. Is the change backward-compatible?
2. Which consumers depend on the modified field or behavior?
3. Which contract tests, integration tests, and regression tests must re-run?
4. Do multiple versions need concurrent support during a transition period?
5. What evidence confirms parties have migrated to the new version?

## 7. Managing Shared Systems and Integration Environments

Shared systems save resources and provide realistic integration environments, yet they also increase the risk of tests interfering with one another.

### 7.1. Sources of Interference

- Multiple teams updating the same record or sharing the same account.
- One test suite deleting data another suite is actively using.
- Scheduled batch jobs or sync tasks mutating data mid-test.
- Configuration, feature flags, or service versions changing during test execution.
- Resource contention from other teams running load tests or heavy jobs.
- Old callbacks, messages, or jobs arriving late and altering state after a test finishes.

These phenomena cause flaky failures or irreproducible results. Before blaming a failure on the product, check run timestamps, versions, data, environment change logs, and traces of related jobs.

### 7.2. Isolating Data and Resources

Prioritize these measures where the environment supports them:

- Use separate tenants, namespaces, schemas, or databases per team or test run.
- Generate data with unique identifiers tied to run ID, test ID, or correlation ID.
- Use dedicated accounts and credentials for test environments.
- Restrict data deletion or update permissions to the necessary scope.
- Prepare data using versioned fixtures or seeds; verify state before running.
- Clean up owned data after completion with safeguards against deleting other teams' data.
- Record configurations and versions of shared services at execution time.

If complete isolation is impossible, agree on naming conventions, run schedules, permitted data ranges, and conflict coordination. Do not run destructive or high-load tests on shared environments without the environment owner's consent.

### 7.3. Scheduling and Managing Load Levels

For load testing, migrations, data resets, or recovery tests, define execution windows, resource limits, and incident contacts in advance. A single load run can slow down a shared system and invalidate other teams' results.

Clearly document:

- Expected start and end times.
- Load level, worker count, and target endpoints or tenants.
- Which systems may be affected.
- Emergency stop thresholds, such as error rates or resource usage exceeding agreed limits.
- Monitoring owner and how to notify when stopping is necessary.

If measurements must represent maximum capacity, an isolated environment or production-equivalent environment is usually far more suitable than a system shared concurrently by multiple teams. If forced to measure on a shared system, reports must state noise and result limitations.

## 8. Handling Errors and Abnormal Dependency Behavior

External dependencies can be slow, reject requests, return malformed data, drop connections, or change state unexpectedly. Testing scope must specify how the SUT should react in each case.

### 8.1. Timeouts and Retries

Timeouts define the maximum time an application waits for a response. Values must fit the user journey, dependency characteristics, and overall time budget. If every layer waits too long, a single request can hold resources for extended periods and exhaust connections or workers.

Retries can overcome transient errors yet also generate extra load or duplicate transactions. Verify:

- Only errors deemed transient by policy are retried.
- Retry counts and wait intervals are bounded, potentially using exponential backoff and jitter.
- No infinite retries or synchronized retries causing request storms.
- Write operations include idempotency keys or mechanisms preventing duplicate side effects.
- Total retry duration stays within the journey limit or defined deadline.
- Final outcomes are clearly recorded so users or callers know whether to proceed, wait, or handle an error.

### 8.2. Circuit Breakers and Graceful Degradation

Circuit breakers prevent an application from repeatedly calling a persistently failing dependency. When open, the system may fail fast, serve valid cached data, or switch to a designed degraded behavior. Tests must verify closed, open, and half-open states, recovery timing, and ensuring no data loss or false success reporting occurs.

Not every feature is allowed to degrade. For instance, a catalog page may display stale cached data briefly; payment or authorization actions typically must fail safely if outcomes cannot be verified. This decision must rest on business requirements and risk.

### 8.3. Testing Callbacks and Asynchronous Messages

For webhooks, message queues, or event buses, verify these cases:

- Messages arriving late, duplicated, or out of order.
- Consumers pausing, restarting, or reprocessing messages.
- Providers sending callbacks multiple times after not receiving acknowledgment.
- Invalid messages routed to dead-letter queues or error-handling workflows.
- Final state converging within allowed business deadlines.

The system needs duplicate detection, event correlation, and safe reprocessing mechanisms. Evidence should include message IDs, correlation IDs, receipt timestamps, attempt counts, processing statuses, and final business outcomes.

## 9. Data, Security, and Service Usage Limits

External dependencies and shared systems often contain data or credentials requiring protection. Testing must use authorized data and abide by granted permission scopes.

Principles to apply:

- Prefer synthetic data, fake data, or properly anonymized data.
- Never write tokens, API keys, passwords, payment info, or sensitive personal data into logs and reports.
- Use environment-specific secrets; restrict credential lifetimes and permissions.
- Never call production endpoints or submit real transactions unless explicitly authorized by scope.
- Respect provider rate limits, quotas, and terms of service.
- Have procedures for revoking credentials, cleaning data, and handling incidents if access info leaks.
- Enforce least-privilege access permissions; do not use shared admin accounts merely for convenience.

If rate limits must be tested, explicitly establish it as an authorized test with defined endpoint scope, timing, load level, and stop plans. Do not turn a routine integration test into unplanned load against a partner's service.

## 10. Evidence and Conclusion Criteria When Dependencies Are Unowned

Test results must tell readers what was tested, what was simulated, and which dependencies may have influenced results.

An integration test record should store:

1. Requirement ID, test case, and related dependencies.
2. Application version, contract or API version, environment, and configuration.
3. Endpoint type called: real service, sandbox, stub, mock, or service virtualization.
4. Sanitized input data or safe identifiers.
5. Call timestamp, response time, status code, retry count, and observed outcome.
6. Logs, traces, message IDs, or correlation IDs sufficient to connect flow steps.
7. Dependency status and environmental events that may have affected the run.
8. Limitations, unverified assumptions, and untested areas.

When a dependency is unavailable, classify results accurately:

- **Product failure:** evidence shows the application violated requirements while the dependency met the contract.
- **Dependency failure:** the external service or shared system violated the contract or was unavailable under committed conditions.
- **Blocked:** unable to execute the test due to missing permissions, environment, data, or dependency.
- **Inconclusive:** results exist but root cause or conclusion cannot be determined due to noise, missing logs, or invalid measurement conditions.
- **Pass with limitations:** tested areas met criteria, but some real dependency behaviors remain unverified due to using a sandbox or simulation.

Do not collapse these cases into a single generic Pass status. If a dependency fails, record evidence of the dependency state and re-run when conditions allow. If the application handles dependency failures poorly, that remains an application defect to track.

## 11. End-to-End Example: Testing a Payment Flow via a Provider

Suppose an ordering app calls an external payment API and receives outcomes via webhook. The test team does not own the provider's system, yet must confirm orders move to paid status only upon valid outcomes.

### 11.1. Recording Dependencies and Assumptions

| Item | Details |
|---|---|
| Dependency | Provider's payment API and webhook |
| Required contract | Request/response structure, webhook signature, transaction ID, statuses, and retry rules |
| Assumption | Sandbox can simulate success, declined, and pending statuses |
| Constraint | Use sandbox accounts only; do not send requests to real transaction endpoints |
| Risk | Delayed or duplicate webhooks could transition orders wrongly or process payments multiple times |
| Risk mitigation | Contract tests, sandbox tests, delayed/duplicate callback simulation, and idempotency verification |

### 11.2. Designing Test Layers

1. **Unit tests:** check mapping from provider statuses to internal statuses; verify invalid statuses are not treated as successful payment.
2. **Contract tests:** verify request/response schemas and webhook structure per agreed contract.
3. **Integration tests with sandbox:** submit simulated transactions, verify authentication, responses, and callbacks.
4. **Service virtualization:** generate delayed callbacks, duplicate callbacks, timeouts, 429s, and 5xx errors to test error handling repeatably.
5. **End-to-end tests:** run the ordering journey in the integration environment, then reconcile order state, payment state, and event history.

### 11.3. Illustrative Acceptance Criteria

```gherkin
Given an order is in the pending payment state
And the provider sends a validly signed webhook with a success outcome
When the application receives and processes the webhook
Then the transaction is recorded as paid
And the order transitions to the corresponding state per rules
And resending the same webhook does not create extra transactions or duplicate side effects
```

Additional cases must verify webhooks with invalid signatures are rejected, callbacks arriving before synchronous responses are handled consistently, late callbacks do not overwrite newer states, and transient errors are retried per policy.

### 11.4. Qualified Conclusion

If all sandbox and simulation tests pass, the team has evidence of application behavior in simulated scenarios and interactions with the sandbox. Without testing in an authorized real integration environment, do not conclude that full production integration is verified. Reports must explicitly state untested areas, known sandbox-to-production differences, and post-deployment monitoring measures.

## 12. Process for Managing Dependencies in a Test Cycle

Teams can apply the following sequence:

1. **List dependencies:** identify external services, shared systems, data, and external teams that could affect scope.
2. **Draw boundaries and data flows:** record call points, protocols, states, authentication, and asynchronous mechanisms.
3. **Maintain an assumption and constraint register:** describe unverified items, owners, risks, review deadlines, and fallbacks if false.
4. **Verify contracts:** obtain schema versions, error rules, limits, change policies, and provider evidence.
5. **Choose testing approaches:** decide which parts use real services, sandboxes, contract tests, service virtualization, or test doubles.
6. **Prepare environments and data:** confirm permissions, quotas, shared schedules, isolated data, configurations, and cleanup capabilities.
7. **Design failure scenarios:** include timeouts, retries, auth errors, duplicate callbacks, delayed events, and unavailable dependencies.
8. **Execute and store evidence:** record dependency types used, versions, timestamps, results, and limits.
9. **Evaluate and update:** classify causes, update assumption statuses, report residual risks, and re-run once dependencies stabilize.

## 13. Self-Check

Before finalizing a testing scope with dependencies, ask yourself:

- Have external services and shared systems affecting the journey been identified?
- Are assumptions clearly documented with owners and verification methods?
- Have API contracts, versions, rate limits, and error policies been confirmed?
- Is it clearly decided which parts use real services, sandboxes, or simulations?
- Do test doubles accurately reflect contracts, and are any limits disclosed?
- Are data, accounts, secrets, and shared resources isolated or coordinated?
- Have timeouts, retries, duplicate callbacks, delayed events, and dependency outages been tested?
- Does evidence indicate environment, version, dependency type, and conclusion limits?
- Are unverified high-risk assumptions addressed before release decisions?

## Conclusion

Managing assumptions about external services and shared systems is an essential part of defining testing scope. Teams must identify dependencies, separate known facts from assumptions, verify contracts, and choose testing approaches aligned with risk. Isolating data, coordinating shared environments, testing failure behaviors, and saving contextual evidence prevent misleading quality conclusions. When unverified parts are openly disclosed, test results become more trustworthy and better support release decisions.
