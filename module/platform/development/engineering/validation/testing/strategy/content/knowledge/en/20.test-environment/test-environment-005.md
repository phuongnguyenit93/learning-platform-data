# Choosing Real Services, Sandboxes, or Simulation Based on Objectives

**Chapter:** Test Environment  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

A software system typically depends on multiple services: databases, payment gateways, identity providers, email, shipping, routing, file storage, or partner APIs. When testing, the team must decide whether to connect to a real implementation in the test environment, use a vendor-provided sandbox, or replace the dependency with simulation.

No single choice fits every test. Real services provide evidence close to how components actually collaborate, yet can be slow, hard to isolate, and cause side effects. Sandboxes allow checking provider protocols in an environment meant for testing, yet behavior and data may differ from production. Simulation gives precise control over responses and errors, yet proves only the behavior that has been modeled.

Decisions must start from the test objective: does the team want to verify business logic, communication contracts, integration capability, failure behavior, or the entire journey? From that objective, the team selects the realism level for each dependency, identifies required evidence, and explicitly documents remaining limits.

After this lesson, learners can:

- Distinguish real services in a test environment, sandboxes, and simulations.
- Select the dependency type matching the question and risk to verify.
- Evaluate environment fidelity across protocol, data, state, and behavior.
- Combine real services, sandboxes, and simulations within one testing strategy.
- Design safe data, identities, configuration, and cleanup.
- Test contracts, errors, timeouts, rate limits, and side effects.
- Clearly document evidence scope, limits, and residual risks in reports.

## 1. Three Ways to Connect Dependencies

### 1.1. Real Services in the Test Environment

In this lesson, a **real service** is an actual implementation of the component the team wants to test, deployed or provisioned inside a controlled test environment. For example: the application connects to a dedicated test PostgreSQL instance, calls an internal identity service deployed in staging, or publishes messages to a real message broker in the integration environment.

Real services can provide evidence on:

- Actual communication between components and active configuration.
- How data, transactions, serialization, and state are handled.
- Infrastructure behaviors such as locking, queues, caches, or authentication mechanisms.
- Integration between deployed service versions.
- Issues that only emerge when multiple components operate together.

A real service does not mean using production data or production endpoints. Typically, the team should use a real implementation in a separate environment with test data and restricted permissions. Connecting directly to production is suitable only for approved, separately controlled activities; a normal test should never create transactions, send notifications, or mutate real data unintentionally.

### 1.2. Sandbox

A sandbox is a testing environment provided by a vendor or service operator. It usually simulates part of the real service's operation via dedicated testing endpoints, accounts, data, and rules.

Examples:

- A payment gateway provides test accounts and test cards to create simulated transactions.
- An identity provider supplies a test tenant to verify login and callbacks.
- A shipping service provides test tracking numbers and simulated delivery statuses.
- A partner API offers a test endpoint with sample data and separate call limits.

Sandboxes have the advantage of verifying protocols and integration with vendors without directly impacting production data or transactions. However, sandboxes may lack full features, load, data, fraud prevention mechanisms, rate limits, or production-like configuration. Thus, sandbox results do not automatically prove all production behavior.

### 1.3. Simulation

Simulation replaces part or all of a dependency's behavior with a component controlled by the team. Common forms include:

- **Stub:** returns pre-defined data or errors.
- **Fake:** a simplified working implementation, such as an in-memory repository or protocol-emulating server.
- **Mock:** records and verifies expected interactions.
- **Service virtualization:** simulates a service or API at the protocol level, configurable for multiple responses, latencies, and errors.
- **Simulator:** models a complex system or device to test behavior under deterministic scenarios.

Simulation is useful when precise control over inputs is needed, to reproduce rare errors, run fast, or avoid network and vendor state dependencies. The main limitation is that simulation reflects only what was built. If the model is wrong or oversimplified, tests may pass while real integration still fails.

### 1.4. Quick Comparison

| Criterion | Real Service in Test Environment | Sandbox | Simulation |
|---|---|---|---|
| Suitable objective | Verify integration and actual component behavior | Verify vendor communication in a test environment | Verify logic and scenarios needing strict control |
| Data control | Depends on environment admin permissions | According to vendor capabilities | High, if the team controls the model |
| Reproducibility | Medium to high if environment is stable | Varies by sandbox and vendor | Usually high |
| Fidelity | High for the deployed implementation | Close to test contract; may differ from production | Limited to modeled scope |
| Speed | Depends on infrastructure and component count | Depends on vendor service | Usually fast |
| Cost and limits | Compute, operations, and data | Quotas, accounts, sandbox limits | Model build and maintenance cost |
| Rare or extreme errors | Hard to trigger if environment-dependent | May be unsupported | Easy to trigger if model supports them |

The three options are not mutually exclusive. A test suite can use simulation for unit tests, real services for internal integration tests, and sandboxes for vendor contract/integration tests.

## 2. Starting from the Test Objective

Before choosing a service type, write down the question the test needs to answer. The same dependency may require multiple testing approaches depending on the objective.

Example with a payment gateway:

- Does order logic handle payment approval or decline properly? Use a stub in unit tests.
- Does the adapter build valid requests, authenticate properly, and parse responses accurately? Use contract tests and a sandbox.
- Can application configuration, network, secrets, and payment service connect in the integration environment? Use a sandbox or suitable real service.
- Does the purchase flow update orders, transactions, and notifications properly? Use a representative E2E journey with chosen components.
- How does the system behave when the vendor times out after receiving the transaction? Use controlled simulation to create the hard-to-reproduce scenario, then verify reconciliation and idempotency mechanisms at appropriate boundaries.

### 2.1. Questions to Define

1. **What behavior needs to be proven?** Business rules, request structure, transactions, integration, resilience, or user journeys?
2. **Which dependency produces that behavior?** A library, an internal service, an external vendor, or multiple coordinating systems?
3. **Which traits matter?** Protocol, data, latency, state, security, load, concurrency, or side effects?
4. **Can conditions be controlled?** Can the team create data, force errors, set time, or limit rate?
5. **What level of realism is required?** Does the test need the real implementation or only a verified contract?
6. **What is the consequence if the test misses something?** Does a defect impact money, data, access permissions, obligations, or core operations?
7. **What evidence suffices to draw a conclusion?** Logs, traces, read-back state, payloads, events, or user-visible results?

### 2.2. Choose by Question, Not Tool Convenience

An easy-to-use sandbox does not mean every test should call the sandbox. A fast mock does not mean it suffices to verify integration. Choose the level of realism based on the attribute being tested and explicitly state what the test does not prove.

## 3. Evaluating Environment Fidelity

Do not simply ask, "Is this service real or fake?" Fidelity has multiple dimensions and can vary across environments.

### 3.1. Protocol and Contract Fidelity

Check whether endpoints, methods, headers, schemas, data types, status codes, and error rules match the service the application will use.

Sandboxes are usually designed to match part of a vendor's contract. Self-built simulations must be checked against documentation or contract tests. Real services in test environments may run the exact same implementation yet still have different endpoints, certificates, or gateways from production.

### 3.2. Data and State Fidelity

A service may return well-formatted responses without simulating a realistic data lifecycle. For instance, a payment sandbox may return "approved" yet fail to fully simulate settlement, refunds, disputes, or delayed states.

Consider:

- Does the data have all required states and relationships?
- Can data be created, read, updated, and deleted following a real lifecycle?
- Is data persisted across calls or merely a static response?
- Are callbacks, duplicate events, and out-of-order events supported?
- Do reset or cleanup mechanisms alter shared state?

### 3.3. Error and Latency Fidelity

Some errors are hard to reproduce in real services: timing out at an exact moment, dropping a connection after server commit, invalid responses, exceeded quotas, or indeterminate results. Simulation can reproduce those scenarios precisely.

However, simulating latency does not prove the real system shares the same latency distribution. Use simulation to verify how the application reacts; use measurements in a real environment or suitable sandbox to understand actual performance and latency.

### 3.4. Security and Identity Fidelity

Sandboxes may use dedicated certificates, accounts, permissions, and authentication mechanisms. A mock might return "authenticated" without verifying signatures, tokens, or TLS configuration.

If the objective is verifying authentication, authorization, signatures, encryption, or key management, test the real boundary using sufficiently similar implementation and configuration. Simulation suits only controlled logic branches; it cannot replace evidence of actual security mechanisms.

### 3.5. Load and Operational Fidelity

Sandboxes typically have resource limits and quotas different from production. Simulation does not fully reflect CPU, memory, network contention, or vendor throttling. Load, capacity, and resilience testing require an environment with traits close to evaluation goals, specifically designed to avoid unintended impact.

### 3.6. Fidelity Assessment Matrix

| Dimension to Verify | Question | Potentially Required Evidence |
|---|---|---|
| Protocol | Do requests/responses match the contract? | Contract tests, sanitized payloads, schema validation |
| Data | Do state and relationships match real flows? | Data read-backs, reconciliation, and lifecycle checks |
| Errors | Are timeouts, retries, and auth errors accurately modeled? | Fault scenarios, logs, and final state |
| Security | Are tokens, signatures, and permissions really checked? | Integration tests with proper config and identities |
| Performance | Are latency and throughput representative? | Measurements in an environment with equivalent capacity |
| Operations | Do monitoring, quotas, resets, and cleanup work? | Operational logs, alerts, and cleanup results |

## 4. When to Use Real Services?

Real services in a test environment fit when the objective requires verifying the behavior of the deployed implementation or infrastructure traits that cannot be proven via simulation.

### 4.1. Verifying Internal Integration

Examples:

- Application with a real database to check SQL, migrations, constraints, and transactions.
- Order service with a real message broker to check publishing, consuming, and acknowledgements.
- API with an internal identity service to check tokens, roles, and authentication config.
- Application with object storage to check uploads, downloads, permissions, and metadata.

These are behaviors that fakes or mocks are typically insufficient to prove.

### 4.2. Checking Implementation-Dependent Traits

Choose real services when the attribute under test depends on how the implementation works: data locking, transaction isolation, broker retries, serialization, cache invalidation, or security configuration.

### 4.3. Verifying Deployment and Environment Configuration

An integration test against real services can catch wrong endpoints, missing secrets, expired certificates, network settings, or service permissions. These issues rarely appear in unit tests using stubs.

### 4.4. Prerequisites

Before using real services, verify:

- The environment is separate and managed.
- Test data can be created and cleaned up.
- Least-privilege access and separate identities exist.
- Resource limits and safeguards prevent unwanted side effects.
- Logs, traces, and state queryability exist.
- Service versions and configuration are recorded.
- Procedures exist for handling service unavailability.

### 4.5. Limitations

Real services can be slow or hard to control. Seeding data, waiting on background tasks, and cleaning up can make tests time-consuming. Some rare errors or destructive scenarios are hard to trigger safely. Use real services for tests requiring real evidence, not necessarily for every data permutation.

## 5. When to Use Sandboxes?

Sandboxes fit when verifying integration with a vendor is needed, yet calling production is impossible or undesirable.

### 5.1. Verifying Partner Communication Flows

Sandboxes can verify:

- Endpoints and protocols are configured properly.
- Test authentication credentials work.
- Requests are accepted by the vendor per contract.
- Responses map accurately to internal models.
- Callbacks or webhooks can be received.
- Certain success, decline, and error states are simulated per vendor conventions.

### 5.2. Testing Supported Business Lifecycles

If a sandbox supports creating test transactions, querying, canceling, or refunding, the team can verify interaction sequences between the application and vendor. Read limitations carefully: which states are unsupported, is data periodically reset, and are callbacks sent automatically or triggered manually?

### 5.3. Do Not Assume Sandbox Equals Production

Common differences:

- Deployed API versions or features may differ.
- Sample data and business states are limited.
- Authentication mechanisms or certificates differ.
- Full fraud detection, settlement, or load limits are absent.
- Latency and availability do not represent production.
- Webhooks or background tasks are only partially simulated.

Teams should maintain contract tests and periodic sandbox checks to catch changes, while identifying traits that must be verified in another environment.

### 5.4. Managing Accounts and Quotas

Sandboxes often limit request counts, accounts, transaction counts, or rate. You should:

- Use dedicated test accounts per team or environment.
- Never share credentials in source code or logs.
- Monitor quotas and rate limits.
- Use tagged data to avoid collisions.
- Maintain cleanup mechanisms or reset workflows.
- Distinguish quota errors from product defects.

### 5.5. When a Sandbox Is Not Enough

If a sandbox does not support a rare error, use simulation to verify how the application reacts. If contract or real state verification is needed, run another test against a sandbox or real service. Never use simulation results to claim vendor compatibility has been verified.

## 6. When to Use Simulation?

Simulation fits when you need control over inputs and responses, to reproduce errors, or to isolate logic from out-of-scope dependencies.

### 6.1. Unit Tests for Business Rules

Stubs or fakes quickly verify many branches:

- Service returns success, decline, or error.
- Missing data, incomplete data, or invalid data.
- Simulated latency or timeout.
- Pinned time or random values.
- A dependency throws an exception.

The goal is verifying logic reacts properly to possible outcomes under the contract.

### 6.2. Reproducing Rare Errors and Edge Cases

Examples:

- Service processed the request, but the response was lost.
- Callbacks arrive duplicated or out of order.
- Message queue delivers slowly or pauses temporarily.
- Service returns data missing a required field.
- Clock crosses a day boundary or deadline.
- A dependent system returns authentication or rate-limit errors.

These scenarios can be difficult to trigger with real services. Simulation enables verifying retries, timeouts, idempotency, rollbacks, and recovery mechanisms.

### 6.3. Testing Logic Without Protocol Checks

If the goal is verifying an order is not confirmed when payment is declined, a `PaymentGateway` stub suffices for unit tests. The test does not need to send HTTP calls to a vendor because protocol is not the question being tested.

### 6.4. Controlling Cost and Stability

Simulation avoids API call fees, quota caps, shared data contention, and network flakiness. It is especially useful for tests running frequently in CI. Still, maintain contract and integration tests so models do not drift away from real implementations.

### 6.5. Limitations of Simulation

- Simulations may omit edge cases or model behavior inaccurately.
- Mocks may match consumer assumptions while diverging from the provider.
- In-memory fakes do not prove real database transactions or concurrency.
- Simulated servers do not prove real certificates, TLS, DNS, or networking.
- Static responses do not reflect real latency, quotas, or load.

Therefore, every simulation needs a clear contract and documented usage scope.

## 7. Combining the Three Options Across Test Layers

A balanced strategy typically uses simulation at lower layers, real services or sandboxes at integration boundaries, and several representative system journeys.

```mermaid
flowchart TB
    A[ Objectives and risks to verify ] --> B[ Unit test ]
    A --> C[ Contract / Integration test ]
    A --> D[ System / E2E test ]
    B --> B1[ Stubs, fakes, controlled clock and generators ]
    C --> C1[ Adapter + real service or sandbox ]
    C --> C2[ Service virtualization for controlled errors ]
    D --> D1[ Integrated environment with representative dependencies ]
    B1 --> E[ Evidence per objective ]
    C1 --> E
    C2 --> E
    D1 --> E
```

### 7.1. Unit Test

Use stubs/fakes for external services, pinned clocks, and controllable random sources. Test logic quickly across branches and boundary values.

### 7.2. Contract Test

Verify consumers and providers agree on schemas, requests, responses, errors, and versions. Use contract fixtures, provider verification, or tool-managed mechanisms.

### 7.3. Integration Test

Connect adapters to real services in test environments or sandboxes to verify configuration, protocols, data, and dependency behavior. Use protocol simulation when forcing errors or creating hard-to-reproduce conditions.

### 7.4. System and E2E Tests

Use real components or representative sandboxes for critical journeys. Simulate dependencies unnecessary for the objective or impossible to use stably, while clearly documenting boundaries.

### 7.5. Non-Functional Testing

Performance, load, endurance, and resilience require environments with matching traits. A low-quota sandbox or instant-response mock is insufficient evidence for real service capacity. Choose environments, load, and data according to measurement questions.

## 8. Selection Matrix by Objective

The table below serves as a starting guide. Final decisions must consider contracts, risks, and specific environment capabilities.

| Test Objective | Typically Suitable Option | Rationale and Notes |
|---|---|---|
| Test business branches across multiple service outcomes | Simulation | Precise response control and fast execution |
| Test time-based calculations | Pinned clock/simulation | Independent of wall-clock date and time |
| Test retry logic on timeout | Error simulation | Reproduces exact timeout timing and indeterminate responses |
| Test request/response against partner API | Contract test and sandbox | Verifies contract with vendor |
| Test connection config and partner authentication | Sandbox | Uses test endpoints and credentials |
| Test SQL, transactions, and constraints | Real database service in test environment | Needs implementation with real behavior |
| Test message broker and acknowledgements | Real broker in integration environment | Must verify real delivery and state |
| Test duplicate or out-of-order callbacks | Simulation + integration test | Simulation creates controlled events; integration verifies real handling |
| Test representative payment journey | Sandbox and real internal services | Verifies coordination without creating real transactions |
| Measure external service performance | Approved representative environment | Mocks or capped sandboxes do not represent production load |
| Test regional outage or recovery | Dedicated drill environment | Must test real dependencies and recovery workflows |

## 9. Comprehensive Example: Payment Gateway Integration

Suppose an e-commerce application needs to create transactions, receive callbacks, and update order statuses.

### 9.1. Decomposing Test Questions

| Question | Appropriate Check Level |
|---|---|
| When payment is approved, does order logic confirm properly? | Unit test with stub |
| When payment is declined, does order retain proper state? | Unit test with stub |
| Does the request have accurate amount, currency, and idempotency key? | Contract test |
| Do test credentials and endpoint work? | Integration test with sandbox |
| Are valid callbacks verified and mapped accurately? | Sandbox/contract test and integration test |
| Do concurrent duplicate callbacks create duplicate transactions? | Concurrency simulation combined with real database in test environment |
| Can the buyer complete the checkout journey? | Representative E2E with sandbox |

### 9.2. Designing Test Groups

**Group A — Unit tests with simulation:**

- Gateway returns approved.
- Gateway returns declined.
- Gateway throws timeout.
- Gateway returns invalid response.
- Duplicate callbacks or invalid states passed into handling logic.

This group tests how the application reacts to known outcomes. It does not prove HTTP requests or callback signatures are valid.

**Group B — Contract and sandbox:**

- Send requests with required fields and valid data types.
- Verify response codes and response structure.
- Check signatures or authentication per vendor guidelines.
- Receive test callbacks and verify payloads.
- Check sandbox-supported limits and states.

This group provides evidence of vendor integration within sandbox scope.

**Group C — Integration with real internal components:**

- Write transactions and orders within proper database transactions.
- Handle duplicate callbacks via unique constraints or idempotency mechanisms.
- Verify state updates and outbox/events.
- Verify rollback or recovery state on mid-flight errors.

This group checks attributes depending on real databases and components.

**Group D — Representative E2E:**

- Customer creates an order.
- Application sends request to sandbox.
- Sandbox returns success result.
- Application receives callback or polls status.
- Order displays appropriate status and links to the transaction.

This group verifies the end-to-end journey. Running every timeout or malformed payload case in E2E is unnecessary if already tested thoroughly at lower layers.

### 9.3. Evidence and Limitations

Reports must specify which sandbox was used, API version, run timestamp, test account, supported states, and simulated branches. For example, if the sandbox does not support out-of-order callbacks, the team can simulate that callback to test logic and use integration tests to verify internal data states. Never claim the sandbox verified branches it does not support.

## 10. Managing Data and State Across Runs

Real services and sandboxes often persist state across requests. If tests share accounts or data, runs can interfere with each other.

### 10.1. Creating Identifiable Data

Each run should have a unique correlation ID or prefix for orders, transactions, users, and resources. Data should suffice for traceability without containing unnecessary sensitive information.

### 10.2. Setup and Cleanup

Define how data is created pre-test and cleaned up post-test. If a sandbox lacks deletion support, use ephemeral data or reset procedures. Avoid letting subsequent tests depend on prior tests' state.

### 10.3. Handling Asynchronous Callbacks and Tasks

If a sandbox sends asynchronous webhooks, tests must wait for completion conditions within bounded timeouts and verify correlation IDs. Avoid fixed sleep durations when observable states or events can be awaited.

### 10.4. Avoiding Duplicate Side Effects

Retrying a test can create duplicate transactions, orders, or notifications. Before rerunning, check initial run state and use idempotency keys or isolated data. For operations unsafe to repeat, never retry blindly.

## 11. Safety, Access Control, and Usage Limits

Connecting to real services or sandboxes still requires safety controls. A test environment does not imply zero risk.

### 11.1. Separating Environments and Identities

- Use separate endpoints and credentials for testing.
- Grant least privilege sufficient for scenarios.
- Never use personal or production accounts in fixtures.
- Verify configuration before executing side-effect operations.
- Use allowlists or endpoint checks to prevent accidentally calling production.

### 11.2. Protecting Data

Do not place personal data, card details, tokens, or secrets into source code, logs, or reports. Use synthetic or policy-processed data. When saving requests/responses for diagnostics, strip sensitive fields and restrict artifact access.

### 11.3. Respecting Quotas and Rate Limits

Sandboxes may cap request counts, transactions, or rates. Track quotas, apply backoff where appropriate, and avoid parallel runs exceeding limits. If quota is exceeded, classify it as an environment/vendor issue rather than automatically concluding a business defect.

### 11.4. Controlling Side Effects

Even sandboxes can send test emails, trigger webhooks, emit messages, or consume quotas. Identify side effects and how to prevent them from reaching real users. For internal real services, use separate namespaces, tenants, or databases whenever possible.

### 11.5. Cost Management

Track API call charges, cloud resources, runner time, and sandbox fees if applicable. Never run load testing against a vendor's sandbox unless terms and limits permit. Load tests must be coordinated and run in approved environments.

## 12. Classifying Failures by Dependency Source

When a test fails, determine whether the failure came from the application, adapter, real service, sandbox, simulation, or execution environment.

### 12.1. Collecting Required Information

- Run ID, application version, and test ID.
- Dependency type used: real, sandbox, or simulated.
- Sanitized endpoint, API version, and non-sensitive configuration.
- Requests/responses stripped of secrets.
- Correlation ID, trace, and timestamp.
- Data state before and after the operation.
- Quota, timeout, latency, and service status details.
- Version of the simulation model or fixture used.

### 12.2. Distinguishing Failure Categories

| Failure Category | Example | Investigation Direction |
|---|---|---|
| Application logic | Wrong callback status mapping | Check rules, unit tests, and input data |
| Adapter | Wrong header generated or response parsed poorly | Check requests/responses and contract tests |
| Internal real service | Wrong transaction or broker config | Check service logs, data, and infrastructure |
| Sandbox/vendor | Quota, sandbox outage, or changed sample data | Check vendor status and documentation |
| Simulation | Stub or fake mismatches contract | Compare model against contract and implementation |
| Test environment | DNS, credential, runner, or network failure | Check configuration and connectivity |

Do not automatically retry every failure. If a product defect is reproducible, keep the failing result. If a test service is unavailable, mark as blocked or infrastructure failure per process. If a simulation is wrong, fix the model and re-evaluate results built upon it.

## 13. Managing Changes to Sandboxes and Simulations

Sandboxes, contracts, and simulation models can change over time. Without version management, tests can fail or pass because the environment changed unnoticed.

### 13.1. Tracking Versions and Configuration

Record API versions, documentation update dates, endpoint configuration, image versions, or simulation fixtures. When a vendor alters a sandbox, run contract tests and assess impact on test suites.

### 13.2. Synchronizing Simulations with Contracts

Models must be reviewed when:

- Request/response schemas change.
- New error codes or statuses are introduced.
- Required fields or validation rules change.
- Retry, timeout, or callback behavior changes.
- Vendors update API versions.

Have tests verify that models reflect approved contracts. Never let mocks become the sole source of truth for provider behavior.

### 13.3. Managing Simulation Data

Fixtures must have clear names, purposes, and states—e.g., `payment-approved`, `payment-declined`, `payment-timeout-after-accept`. Avoid vague fixtures or silent edits. When a historical bug is simulated, retain a regression case linked to the root cause.

### 13.4. Periodic Checks Against Real Systems

Even when most tests use simulation, maintain periodic contract or integration checks against sandboxes/real services to detect drift. Frequency depends on change rate and mismatch severity.

## 14. Decision and Implementation Workflow

Teams can follow this workflow for each critical dependency:

1. **Describe objective:** write down the test question and what needs to be proven.
2. **Analyze risk:** identify consequences if missed, associated data, and side effects.
3. **List traits requiring realism:** protocol, state, security, performance, concurrency, or operations.
4. **Evaluate options:** which traits do real services, sandboxes, and simulations support?
5. **Select level per layer:** a single dependency need not use the same option in every test.
6. **Design data and permissions:** prepare accounts, credentials, namespaces, quotas, and cleanup.
7. **Write tests and oracles:** define observable results, evidence, and failure criteria.
8. **Verify contract:** reconcile sandboxes/simulations with documentation and providers as needed.
9. **Dry-run and classify failures:** ensure product, dependency, and environment failures are distinguishable.
10. **Document limits:** explicitly state real components, sandboxes, simulations, and untested risks.
11. **Review periodically:** update when contracts, vendors, data, or architectures change.

### 14.1. Dependency Decision Template

| Field | Content to Record |
|---|---|
| Dependency name | Service or component under test |
| Objective | Behavior or attribute to prove |
| Test layer | Unit, contract, integration, system, or E2E |
| Choice | Real, sandbox, or simulated |
| Rationale | Why this option gives sufficient evidence at appropriate cost |
| Data/permissions | Data source, accounts, permissions, and quotas |
| Evidence | Logs, traces, payloads, state, or business outcome |
| Limitations | Behaviors not yet verified |
| Owner | Team or individual maintaining configuration and models |
| Review trigger | API, vendor, architecture, or risk level changes |

## 15. Common Mistakes

### 15.1. Using Real Services for Every Test

This can make tests slow, resource-heavy, network-dependent, and unable to easily trigger rare errors. Use real services where integration evidence is needed; test detailed logic with simulation where appropriate.

### 15.2. Using Mocks for Every Boundary

Tests may pass despite malformed requests, broken certificates, or changed provider contracts. Maintain contract tests and integration tests against sandboxes or real services for critical boundaries.

### 15.3. Treating Sandboxes as Equivalent to Production

Sandboxes may lack features, data, quotas, or security mechanisms. Reports must state limits and avoid extrapolating results beyond scope.

### 15.4. Oversimplified Simulations

A stub returning only `success` does not reflect states, errors, callbacks, retries, or side effects. Models must suffice for the objective and align with contracts.

### 15.5. Failing to Manage Data and State

Shared accounts or data cause tests to interfere with one another. Create isolated data tagged by run and perform controlled cleanup.

### 15.6. Retrying Without Checking Side Effects

Reruns can create duplicate transactions, send duplicate emails, or emit duplicate messages. Verify idempotency and state before retrying.

### 15.7. Failing to State Tested Scope

If a report simply reads "payment integration passed," readers do not know whether tests used a sandbox or mock, which states were supported, or which branches went untested. Clearly record dependency type, version, and limitations.

### 15.8. Failing to Update Simulations When Contracts Change

Stale mocks can let tests pass while the provider rejects real requests. Link simulations to contract tests and review whenever changes occur.

## 16. Service Selection Review Checklist

Before deciding to use a real service, sandbox, or simulation, check:

- [ ] Test objective and behavior to prove are clearly described.
- [ ] Dependencies and system boundaries are identified.
- [ ] Traits requiring realism are listed: protocol, data, errors, security, load, or operations.
- [ ] Choice of real/sandbox/simulated aligns with the question and risk.
- [ ] Environment fidelity and limitations are clearly understood.
- [ ] Data, accounts, credentials, and quotas are managed.
- [ ] Safeguards prevent accidentally calling production or causing real side effects.
- [ ] Tests are reproducible and clean up state.
- [ ] Contract/integration tests protect critical boundaries.
- [ ] Simulations have contracts and are updated when providers change.
- [ ] Product defects are distinguished from sandbox, simulation, and environment errors.
- [ ] Results include evidence and explicitly documented limitations.
- [ ] Owners and review cycles exist for each critical dependency.

## 17. Conclusion

Choosing real services, sandboxes, or simulations must be grounded in test objectives and risks to verify. Real services in a test environment provide evidence on implementation, configuration, and integration behavior; sandboxes verify vendor communication within test boundaries; simulations enable precise control over logic, data, and error scenarios for fast, repeatable tests.

No single option covers every aspect alone. An effective strategy combines simulation where control is needed, sandboxes at partner boundaries, and real services where implementation or infrastructure verification is required. Teams must manage data, permissions, quotas, and side effects; maintain contract tests; and report accurately what was tested alongside remaining limits. This ensures test results are both repeatable and true reflections of the confidence the environment actually provides.
