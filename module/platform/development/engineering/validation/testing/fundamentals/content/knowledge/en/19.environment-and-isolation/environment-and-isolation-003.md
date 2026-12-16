# Choosing the Required Level of Parity Based on Test Objectives

## 1. Not Every Test Needs a Production-Like Environment

A team developing a payment service has three testing objectives:

- Verify the transaction fee calculation formula across many boundary values.
- Verify the payment API writes transactions to the database and handles callbacks.
- Evaluate the load capacity of the entire payment flow under high concurrent requests.

Using the same full staging environment for all three objectives forces the team to start multiple services, wait for data, handle credentials, and rely on networking even when only testing a pure calculation. The fee test becomes slower and harder to diagnose. Conversely, using only unit tests with fake dependencies to conclude that the integrated payment flow works well misses risks in real transactions, callbacks, networking, and configuration.

Each objective requires a different level of environment parity. A unit test typically needs the right runtime and logic without the entire system. An integration test needs real or sufficiently compatible dependencies to verify boundaries. A performance test needs data volume, distribution, networking, and resources representative of expected load. A system test needs journeys and configurations sufficiently close to how the system is used.

**Environment fidelity** describes the degree to which a test environment reproduces characteristics of the target environment that affect the behavior under test. The target environment may be production, a customer deployment platform, or a specific operational environment.

The key principle is: **choose fidelity based on the test question and risks to reduce, not from a desire to copy every production detail.** An overly simple environment can miss boundary bugs; an overly complex environment increases cost, time, and diagnostic difficulty without providing proportionate evidence.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learning how to design test cases, prepare data/environments, choose manual or automated testing, log defects, and evaluate risk-based coverage. This lesson belongs to the **Environment and Isolation** chapter and focuses on selecting which environment characteristics require parity to produce evidence suited to the test objective.

After this lesson, you can:

- Explain environment fidelity and distinguish it from duplicating all of production.
- Identify which environmental dimensions affect the behavior under test.
- Select appropriate fidelity levels for unit, component, integration, system, performance, and security testing.
- Decide when to use fakes/stubs, sandboxes, containers, staging, or dedicated environments.
- Assess risks caused by differences in configuration, data, dependencies, networking, time, and resources.
- Design isolated, reproducible, and safe environments.
- Detect environment drift and explicitly document limitations of test results.
- Build an environment matrix aligned with objectives, risk, and cost.

## 2. What Is Environment Fidelity?

Environment fidelity is the degree to which a test environment reproduces relevant factors of the target environment. Not every factor needs to match. You must identify which factors can change the outcome.

For example, when testing a fee calculation function:

- The runtime and numeric library version may matter.
- The database, payment gateway, and network may be irrelevant.
- Input data and policy version must be accurate.

When testing transactions:

- Database engine, schema, isolation level, and transaction behavior may matter greatly.
- Browser UI and screen resolution may be irrelevant.

When testing system-wide performance:

- CPU, memory, network, database size, cache, service replica count, and request distribution may all matter.
- A single container with a few dozen records cannot represent heavy production load.

### 2.1. Fidelity Depends on the Objective

Start with the question:

> If this environment characteristic differs from production, what behavior in this test could change?

If there is no impact on the objective, you may not need to reproduce that characteristic. If the impact is significant, keep parity, simulate it in a controlled manner, or add supplemental checks in another environment.

### 2.2. Fidelity Is Not a Single Number

Do not say staging has “90% fidelity” without a measurement method and a list of compared dimensions. An environment might:

- Match production in runtime and configuration.
- Differ from production in database scale.
- Use a payment sandbox instead of the real provider.
- Have lower network latency.
- Use synthetic data instead of real data.

Fidelity should be described per dimension and per objective. For example: “This environment has sufficient fidelity to test API contracts and transactions, but does not yet represent payment provider latency or production load.”

## 3. Environmental Dimensions That May Need Parity

Not every project needs all dimensions below. Select the dimensions likely to affect results.

| Dimension | Factors to Consider | Example Risk If Different |
| --- | --- | --- |
| **Application build** | Commit, artifact, feature flags, and build version | Test runs on a build different from the planned release |
| **Operating system/runtime** | OS, runtime, framework, and library versions | Differences in file handling, timezone, or runtime APIs |
| **Configuration** | Environment variables, policies, locale, tenant, feature flags | A logic branch is enabled in staging but disabled in production |
| **Database** | Engine, version, schema, indexes, collation, isolation, and data | Queries, constraints, or transactions behave differently |
| **External dependencies** | Provider, API version, sandbox, stub, service version | Sandbox fails to simulate full real-provider behavior |
| **Network** | DNS, TLS, proxies, latency, bandwidth, packet loss, and firewalls | Timeouts, retries, or connection errors appear only on slow networks |
| **Identity/security** | IAM, roles, permissions, secret scopes, and certificates | Staging permissions are broader than production, hiding auth bugs |
| **Time** | Clock, timezone, NTP, schedules, and effective dates | Tokens/vouchers expire or schedules trigger at the wrong time |
| **Data** | Volume, distribution, relationships, freshness, and sensitivity | Slow queries or rules fail to trigger |
| **Scale/resources** | CPU, memory, storage, replicas, connection pools | Unable to reproduce bottlenecks or resource limits |
| **Observability** | Logs, metrics, traces, alerts, and sampling | Insufficient evidence to detect or investigate failures |
| **Client/device** | Browser, client OS, screen size, device capabilities | UI or client behavior differs across devices |

### 3.1. Choosing Dimensions by Failure Mode

Examples:

- When testing currency rounding bugs, keep numeric types, libraries, currency scale, and policies aligned with the target.
- When testing access control, keep IAM policies, role mappings, tenants, and ownership models faithful.
- When testing retries, keep timeouts, network behavior, and relevant dependency semantics aligned.
- When testing query performance, keep engine/version, indexes, data, and distribution close to target scale.
- When testing date/time display, keep locale, timezone, browser, and format configs aligned.

Do not force all dimensions to be uniform. One test may need a real database with an email stub; another may need a real browser with an API sandbox.

## 4. Distinguishing Production-Like Environments from Isolated Environments

**Parity** helps tests represent target conditions. **Isolation** helps control impacts among tests, users, data, and systems.

The two goals can complement each other, yet sometimes require trade-offs:

- A shared database may match production schema, yet parallel tests can overwrite each other's data.
- A dedicated database per test run provides strong isolation, yet its size and configuration may not represent production.
- A provider sandbox is safe, yet it may not simulate real-provider rate limits and latency.

### 4.1. Two Questions to Answer Separately

1. **Fidelity:** Does the environment reproduce the characteristics needed to test the behavior?
2. **Isolation:** Can one test alter the conditions or outcome of another test?

A good environment needs enough fidelity in critical dimensions and enough isolation for repeatable results. Never sacrifice safety or reliability solely to make an environment more production-like.

### 4.2. Isolation Levels

| Scope | Example | Benefits | Risks to Manage |
| --- | --- | --- | --- |
| Process/test case | Dedicated objects, clock, and dependencies | Fast tests, minimal conflict | Does not prove cross-process interactions |
| Container/test worker | Dedicated app and database containers | Easy to recreate, limits side effects | Resources may differ from production |
| Namespace/tenant | Each test run has its own tenant or schema | Can share underlying infrastructure | Configs/quotas may still be shared |
| Dedicated environment | Separate staging or ephemeral environment | Broad integration scope, fewer conflicts | Cost and configuration drift |
| Sandbox system | Provider test or partner sandbox | No impact on real transactions | Sandbox behavior may differ from production |

## 5. Choosing Environments by Test Level

Each level typically needs different characteristics. These are guidelines, not mandatory rules for every architecture.

| Level | Typically Suitable Environment | Characteristics Needing Parity | Can Be Simplified |
| --- | --- | --- | --- |
| **Unit** | Process/local test runner | Runtime, logic, precision, policies, and inputs | DB, network, external providers can be replaced |
| **Component** | Component process/container | Component config, internal modules, and contracts | External dependencies can be faked/stubbed if out of scope |
| **Integration** | Container or environment with dependencies under test | DB engine/schema, API contracts, queues, transactions, and relevant auth | Whole-system UI or unrelated providers can be stubbed |
| **System** | Staging or integrated environment | Build, config, service wiring, identity, and business flows | Data can be synthetic; providers use sandboxes |
| **Acceptance/UAT** | Environment representing user workflows | Workflows, roles, policies, appropriate data, and clients | Scale can be limited if load is not a criterion |
| **Performance** | Dedicated performance environment | Topology, resources, network, data, concurrency, and dependency behavior | Service virtualization allowed if latency/behavior profiles are calibrated |
| **Security** | Authorized and isolated environment | IAM, trust boundaries, network controls, secrets, and relevant configs | Use test identities and synthetic data; real personal data unnecessary |

### 5.1. Unit Tests

Unit tests typically do not need a production-like environment in every respect. If the goal is checking a fee calculation function, you can use:

- The same language/runtime and critical numeric libraries.
- Defined inputs and policy versions.
- A fixed clock if time logic is involved.
- Fakes or stubs for external dependencies.

No need to spin up an entire database or payment gateway if they are not part of the behavior under test.

### 5.2. Component Tests

Component tests should keep necessary internal parts running for real to verify component behavior and contracts. Out-of-boundary dependencies can be intentionally substituted. If the goal is checking how the component connects to the DB or a provider, do not stub that exact dependency.

### 5.3. Integration Tests

Integration tests must maintain parity at the boundaries being tested:

- Database engine/version and schema when testing SQL/transactions.
- Message broker semantics when testing delivery, ordering, or acknowledgment.
- API versions, serialization, and authentication when testing contracts.
- TLS/certificates or network policies when they belong to the risk.

An in-memory fake cannot prove real-database transaction behavior.

### 5.4. System and Acceptance Tests

System tests need an environment with integrated components sufficient to test system-wide behavior. Acceptance tests need data, roles, and workflows aligned with user/business criteria.

Staging can work, provided differences from production are checked. If staging uses broader roles, sandbox providers, or smaller data, explicitly state where conclusions are bounded.

## 6. Choosing Environments by Test Type

Beyond test levels, test types also affect the required fidelity.

### 6.1. Functional Testing

Prioritize parity in:

- Build and configuration.
- Policies, feature flags, and business data.
- Contracts of relevant dependencies.
- Roles, permissions, and states.

External providers can be stubbed if the goal is purely internal logic. If the goal is contract verification, use a provider sandbox or compatible environment.

### 6.2. Performance Testing

Prioritize parity in:

- CPU, memory, storage, and replica counts.
- Network topology, latency, and bandwidth.
- Database engine, indexes, data volume, and distribution.
- Cache behavior, connection pools, and queues.
- Request rate, concurrency, payload size, and workload mix.

An environment smaller than production can be used for relative comparisons or checking performance regressions, but do not directly extrapolate absolute throughput/latency without calibrating and validating the load model.

### 6.3. Security Testing

Prioritize parity in:

- Authentication and authorization policies.
- Role mappings, tenant boundaries, and secret handling.
- Network segmentation, TLS, certificates, and gateway controls.
- Runtime, framework, and dependency versions.
- Header configurations, CORS, rate limits, and sessions.

Use test identities and synthetic data. Security testing environments must be authorized, isolated, and impact-bounded; do not send destructive payloads against systems outside approved scope.

### 6.4. Reliability/Resilience Testing

Prioritize parity in:

- Timeout, retry, circuit breaker, and failover configurations.
- Queues, database replication, and service dependencies.
- Health/readiness, restart behavior, and recovery paths.
- Simulated network delay/loss or dependency failures.

There is no need to cause outages in production to test resilience. Controlled fault injection can be used in a dedicated environment.

### 6.5. Compatibility/Usability Testing

Prioritize parity in:

- Browsers/devices/OSes and screen sizes.
- Locales, timezones, fonts, and accessibility settings.
- Network profiles and resource-constrained devices.
- Realistic user roles and workflows.

Not every backend test needs a real browser; nor can a single desktop browser prove compatibility across all mobile devices.

## 7. Choosing Fidelity Based on Risk

Fidelity cannot be decided solely by test level names. Assess the consequences if an environmental dimension differs from the target and the likelihood that the dimension alters the outcome.

### 7.1. Risk Assessment Questions

1. Which failure is being sought?
2. Which environmental dimensions could trigger or mask that failure?
3. How large is the difference between the test environment and the target?
4. Can that difference be simulated reliably?
5. Is the cost of creating a high-fidelity environment justified by the risk?
6. Do other tests or monitoring provide complementary evidence?

### 7.2. Risk and Fidelity Matrix

| Risk to Verify | Dimensions Needing High Fidelity | Dimensions That Can Be Substituted/Simplified | Supplemental Evidence |
| --- | --- | --- | --- |
| Fee formula error | Logic, precision, policy, and data | Network/external providers | Independent oracle, boundary tests |
| SQL/transaction error | DB engine/version, schema, isolation | UI, email provider | Integration test with real test DB |
| API contract error | API version, serialization, auth | Unrelated providers | Contract tests, schema validation |
| Timeout/retry error | Network latency, timeout, dependency behavior | Real production data | Fault injection, traces |
| Access control error | IAM, roles, tenants, and ownership | Real personal data | Negative tests, security review |
| Bottleneck at scale | Topology, data volume, resources, and workload | Pixel-level UI | Performance tests and profiling |
| Wrong date display | Timezone, locale, browser/device | Payment gateway | Locale/timezone test matrix |

### 7.3. Structured Assessment Without False Precision

Teams can use a qualitative scale:

- **High:** an environment difference can directly mask or trigger a severe failure.
- **Medium:** differences may affect some cases or have workarounds.
- **Low:** minimally relevant to the current objective.

Do not invent a complex numerical score without supporting data. What matters is documenting why a fidelity level was chosen and what residual risks remain.

## 8. Common Environment Models

### 8.1. Local/Developer Environment

Suited for unit tests, debugging, and rapid experimentation:

- Runtime and dev tools on a personal machine.
- Fakes/stubs or containers for needed dependencies.
- Small, easily resettable data.

Limitations: differences in OS, configuration, network, and resources across personal machines can cause inconsistent results. Standardize versions, containers, or toolchains where appropriate.

### 8.2. Containerized Test Environment

Containers help package runtimes and dependencies:

- Easy to recreate databases, brokers, or auxiliary services.
- Supports pinning image versions.
- Enables parallel tests via separate namespaces/containers.
- Suited for CI and integration tests.

Containers do not automatically guarantee production parity. Kernels, storage, networking, orchestration, resource limits, and topologies may still differ.

### 8.3. Ephemeral Environment

An ephemeral environment is provisioned for a branch, pull request, test run, or short period and then torn down:

- Reduces conflicts across testing teams.
- Simplifies data and configuration isolation.
- Reproducible via infrastructure/configuration as code.

Requires managing lifetimes, quotas, secrets, cleanup, and costs. Forgotten environments can waste resources or retain unowned data.

### 8.4. Shared Test Environment

A shared environment works when multiple people need a common integration environment, but carries risks:

- Others modifying data/configuration during tests.
- Builds deployed mid-test-run.
- Parallel tests creating conflicts.
- Unclear ownership of dependencies or state.

Requires deployment schedules, change notifications, separate namespaces, data ownership, and tracking of builds/environments.

### 8.5. Staging/Pre-Production

Staging is typically designed closer to production, serving system tests, UAT, and release rehearsals. Verify:

- Same artifact/build?
- Configs and feature flags match?
- Schemas and migrations match?
- IAM, network, certificates, and routing differ?
- Providers sandboxed or real?
- Data and scale representative?
- Observability sufficient?

The name “staging” does not guarantee production likeness. Fidelity must be verified.

### 8.6. Production

Production is the environment with real users and real data. Certain operational checks may observe production under safe procedures, such as health checks, controlled synthetic transactions, or canary observation. That does not mean arbitrary destructive tests, data modifications, or real transactions can be run.

Prioritize testing in controlled environments first; if production evidence is needed, define scope, guardrails, rollback/compensation, and an authorized owner.

## 9. Dependency Fidelity: Real or Simulated?

One key decision is which dependencies run for real and which are substituted.

### 9.1. When to Use Stub/Fake/Mock?

Suitable when:

- The objective is internal logic.
- External dependencies are out of test scope.
- Controlling errors, timeouts, or rare responses is needed.
- Tests must be fast, stable, and repeatable.
- Calling real dependencies carries unacceptable side effects or costs.

Limitations: fakes/stubs do not prove contracts, transactions, auth, latency, or real dependency behavior.

### 9.2. When to Use a Sandbox?

A sandbox is suitable when:

- Verifying provider API contracts.
- Verifying authentication, requests/responses, and certain workflows.
- Avoiding real transactions.

However, a sandbox may:

- Lack the same data, rate limits, or latency.
- Fail to simulate rare errors and heavy load fully.
- Behave differently from production.

Document which sandbox characteristics were verified and which were not.

### 9.3. When Are Real Dependencies Needed?

When the objective depends on real semantics:

- Database SQL, transactions, and isolation.
- Broker delivery, ordering, and acknowledgment.
- TLS, certificates, or network policies.
- API compatibility among services being integrated.

Containers or dedicated test environments with pinned versions can be used.

### 9.4. Service Virtualization

Service virtualization simulates a dependency using a service with configurable behavior. It is helpful when the real provider is hard to access, costly, or cannot easily produce needed failure scenarios.

For reliable simulation:

- Base it on verified contracts.
- Simulate both error responses and key timings.
- Version scenarios and configurations.
- Maintain separate contract/integration tests with the real dependency or sandbox where appropriate.
- Document the limits of results.

## 10. Data and Environment Must Be Considered Together

A production-like environment with too little data or missing rare states may fail to trigger failures. A representative dataset on a differing schema/config can also yield wrong results.

### 10.1. Data Dimensions to Consider

- Record count and payload sizes.
- Distribution of states and object types.
- Relationships across records.
- Old, new, and migrated data.
- Rates of nulls, duplicates, or malformed data.
- Tenant, locale, and role distribution.
- Hot keys and access skew.
- Effective dates and event history.

### 10.2. Query Performance Example

Suppose production has 20 million orders, heavily concentrated in a few tenants, and queries filter by customer, status, and timestamp.

Testing with 500 evenly distributed records can verify the query returns correct results on small data. It does not prove:

- Indexes suit production cardinality.
- The query planner chooses a similar execution plan.
- Hot tenants do not cause contention.
- Pagination and sorting remain efficient at scale.

To evaluate performance, you need synthetic data whose distribution reflects key traits, proper schemas/indexes, and a defined workload.

### 10.3. Real Production Data Is Not Needed for Representativeness

Synthetic data can reproduce:

- State proportions.
- Record sizes and relationships.
- Tenant distribution.
- Boundary and error cases.
- Hot keys and workload skew.

What needs preserving are behavior-affecting traits, not real user identities.

## 11. Configuration Parity and Drift Management

Configuration differences are a frequent cause of tests PASSing in one environment and FAILing in another.

### 11.1. Configurations to Check

- Environment variables and default values.
- Feature flags.
- Timeouts, retries, circuit breakers.
- Database connection pools and isolation.
- Cache TTLs and eviction policies.
- Locale/timezone.
- Auth issuer, audience, scopes, and role mappings.
- API endpoints, provider versions, and certificates.
- Resource limits and autoscaling thresholds.

### 11.2. Configuration as Code

Managing configuration via versioned code or manifests helps:

- Review changes.
- Reproduce environments.
- Compare staging against production.
- Prevent drift from manual edits.
- Link configurations to builds and test runs.

Secrets should not be committed to repositories. Use a secret manager or per-environment credential provisioning under least privilege.

### 11.3. Environment Drift

**Environment drift** is when an environment deviates from its defined configuration or baseline. Examples:

- Staging runs a newer database version without documentation.
- A feature flag is toggled manually.
- A certificate is nearing expiration.
- One service was not deployed on the matching version.
- Old seed data no longer aligns with policies.

When tests fail or differ across environments, compare build, config, schema, dependency, and data versions before concluding the root cause.

## 12. Time, Network, and Resource Environments

### 12.1. Clock and Timezone

Tests involving expiration, schedules, retries, and SLAs must define:

- Clock source.
- Timezone.
- Timestamp precision.
- Clock skew across services.
- How time is injected/frozen.
- Daylight saving rules if applicable.

A test using a local timezone different from production can yield incorrect results around day boundaries.

### 12.2. Network Fidelity

When testing timeouts/retries or latency, examine:

- DNS resolution.
- TLS handshake and certificates.
- Proxies/gateways.
- Round-trip latency.
- Bandwidth and packet loss.
- Connection reuse and keep-alive.
- Firewalls and routing.

A service calling a dependency over localhost may mask DNS, TLS, or network hop failures present in production.

### 12.3. Resource Fidelity

CPU, memory, storage IOPS, connection pools, replica counts, and autoscaling can alter outcomes. If the test environment has vastly more resources, production bottlenecks may be hidden. If vastly smaller, tests may report unrepresentative failures.

Record resource limits and topology per test run. When forecasting capacity, calibrate environment and workload rather than merely comparing request counts.

## 13. Safety, Security, and Environment Access Control

The closer an environment is to production, the tighter permission and data controls must be.

### 13.1. Apply the Principle of Least Privilege

- Test accounts receive only permissions needed for the objective.
- Separate secrets per environment, with expiration and rotation.
- Do not share production credentials with test runners.
- Restrict database and log access.
- Audit actions capable of producing side effects.

### 13.2. Sensitive Data

Prefer synthetic data or data sanitized per policy. Masking does not automatically eliminate re-identification risk. Control access, retention, and exports.

### 13.3. External Side Effects

When tests call email, SMS, payment, shipping, or partner APIs:

- Use sandboxes or test sinks if available.
- Block sending to real recipients.
- Use identifiable test accounts/transactions.
- Have cleanup/compensation mechanisms.
- Set quotas and call limits.

Do not create real transactions or send real notifications just to raise fidelity without approvals and guardrails.

## 14. Matrix for Selecting Environments by Objective

The following example illustrates how to select fidelity levels for a checkout system. Choices must be adapted to actual architecture.

| Objective | Environment | Components Run for Real | Components Allowed to Simulate | Must Explicitly Record |
| --- | --- | --- | --- | --- |
| Discount formula | Local/unit | Pricing function | No external dependencies needed | Runtime, policy, precision |
| Pricing component | Container | Internal pricing modules | Customer/promotion provider | Component boundary and contract |
| API + database | Integration container | API, DB engine, repository | Payment provider | DB version, schema, transaction |
| Checkout workflow | Staging | UI, gateway, relevant services and DB | Payment sandbox, email sink | Build, config, data, and feature flags |
| UAT | UAT environment | Representative workflows and roles | Partner sandbox | Acceptance criteria and data |
| Load checkout | Performance environment | Topology, DB, and services to measure | Providers per latency profile | Workload, scale, resources, distribution |
| Authorization review | Security test environment | IAM, gateway, API, and policies | Synthetic user data | Role matrix, tenant boundaries, scope |

### 14.1. Objective-Driven Decision Example

If verifying only a 30,000 VND discount cap, a unit test with an independent oracle may suffice for logic. If verifying the API returns the right breakdown, a component/API test fits. If verifying a transaction writes both order and voucher usage together, a real database in an integration test is required. If verifying end-to-end checkout across services, use a system test. If measuring latency at expected load, use a performance environment and representative workload.

Do not use results from one row in the table to draw conclusions for another row's objective.

## 15. Assessing Limitations and Representativeness of Results

Every test report should clearly state what the environment represented and what it did not.

### 15.1. Examples of Bounded Conclusions

Good conclusion:

> Integration tests PASSed on pinned PostgreSQL version, current migration schema, and isolated test data. Tests verified queries, unique constraints, and transactions in the stated scenarios. The environment has not yet tested production load, replication lag, or network latency to external services.

Overly broad conclusion:

> Database works fine in production.

Good conclusion:

> API contract tests PASSed against payment sandbox version X; requests, responses, and authentication errors were verified. No evidence yet on latency, rate limits, or behavior when the production provider loses connectivity.

### 15.2. Environment Assumptions

Explicitly state assumptions:

- Dependency stubs return responses per configured scenarios.
- Clock is fixed at UTC.
- Feature flags are enabled per the test profile.
- Database has no competing workloads.
- Synthetic data reflects necessary distributions.

If assumptions do not hold, results may no longer apply.

### 15.3. Supplemental Evidence

When full fidelity cannot be achieved, combine:

- Unit/component tests to verify logic.
- Contract tests to verify dependency interfaces.
- Integration tests with real services/DBs.
- System tests on staging.
- Performance tests in dedicated environments.
- Production observability and canary metrics under safe procedures.

No single testing layer proves all production characteristics.

## 16. Process for Selecting and Preparing an Environment

1. **Define the objective:** state clearly the behavior/risk to verify.
2. **Choose test level/type:** unit, component, integration, system, acceptance, performance, security, etc.
3. **Identify failure modes:** what could go wrong and which factors influence it?
4. **Select fidelity dimensions:** runtime, config, data, DB, network, identity, time, scale, client, etc.
5. **Select dependency mode:** real, sandbox, stub, fake, or service virtualization.
6. **Choose environment:** local, container, ephemeral, shared, staging, or dedicated.
7. **Set up isolation:** namespace, database, tenant, credentials, and cleanup.
8. **Check parity/drift:** build, config, schema, dependencies, and resources.
9. **Prepare data and oracles:** versions, states, distributions, and expected results.
10. **Run tests and store evidence:** environment ID, build, config, test ID, and traces.
11. **Document limitations:** remaining differences and impact on conclusions.
12. **Tear down environment:** clean up data, secrets, and resources at end of lifecycle.

### 16.1. Environment Description Template for a Test Run

~~~text
Test run ID:
Test objective / risk:
Test level / type:

Target environment:
  - Environment to represent:
  - Decision to support:

Test environment:
  - Environment ID / URL:
  - Build / commit:
  - Runtime / OS:
  - Database / schema:
  - Service versions:

Fidelity dimensions:
  - Configuration / feature flags:
  - Network / TLS / latency:
  - Identity / permissions:
  - Time / timezone:
  - Data volume / distribution:
  - Resource limits / topology:
  - Client / browser / device:

Dependencies:
  - Real / sandbox / stub / fake:
  - Version / scenario:

Isolation:
  - Namespace / tenant / database:
  - Data owner / cleanup:

Assumptions and known differences:
Evidence:
Result:
Limitations:
~~~

## 17. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Using staging for all test types | Small tests become slow and hard to diagnose | Choose environments by objective |
| Using local/fakes to conclude integration works | Misses contracts, transactions, and networking | Add integration tests at key boundaries |
| Assuming staging always matches production | Overlooks drift and config differences | Compare each fidelity dimension |
| Copying production data arbitrarily | Privacy and security risks | Use controlled synthetic/masked data |
| Matching runtime only while differing in config | Different code paths execute | Version and compare configurations |
| Using sandbox to conclude production provider load capacity | Sandbox lacks production latency/rate limits/load | State limits and gather appropriate evidence |
| Using a small DB to conclude production performance | Fails to reflect query plans and distributions | Generate representative data and workloads |
| Using shared environments with no owner | Tests interfere with each other | Namespaces, deploy schedules, and ownership |
| Not recording build/environment | Unable to reproduce or compare | Attach environment ID, artifact, and config version |
| Treating fidelity as an overall percentage | Creates false precision | Describe dimensions and limitations individually |
| Spinning up production-like environments without cleanup | Leaks data, secrets, and costs | Maintain lifecycle, owner, and teardown |

## 18. Practice Exercises

### Exercise 1 — Choosing an Environment for Unit Testing

You need to test a shipping fee calculation function based on membership tier and order threshold. The function does not access a database or network.

**Question:** Which environment dimensions need parity? Is staging needed?

**Hint:** Keep runtime/numeric libraries, policy version, inputs, and clock if time logic exists. Staging or a real database is unnecessary if outside the objective.

### Exercise 2 — Choosing an Environment for Transactions

The order creation API must save both order and payment records inside one transaction. Tests currently use a fake repository.

**Question:** Is a fake enough? Which traits need preserving?

**Hint:** Fakes suit component logic but do not prove real transactions. Use a test DB matching the engine/version, schema, constraints, and isolation level to test the persistence boundary.

### Exercise 3 — Evaluating Staging Parity

Staging runs the same application build, yet its database is 1,000 times smaller, payment uses a sandbox, and IAM grants broader roles than production.

List three test objectives that can still be pursued and three conclusions that cannot yet be drawn.

**Hint:** Can test certain functional workflows, sandbox API contracts, and component integration. Cannot yet conclude production DB performance, real payment provider behavior, or authorization parity where roles/configs differ.

### Exercise 4 — Choosing Dependency Modes

You need to verify:

1. Internal retry logic.
2. Shipping provider request/response contract.
3. Timeout under slow network.
4. Real payment transaction.

Choose real, sandbox, stub/fake, or appropriate simulation and state limitations.

**Hint:** (1) unit with fake clock/dependency; (2) provider sandbox/contract test; (3) service virtualization or network fault injection in a controlled environment; (4) prefer sandbox, execute real transactions only with approved procedures and guardrails.

### Exercise 5 — Detecting Environment Drift

Tests used to PASS, yet after a week staging starts FAILing. The build did not change; database version, feature flags, and certificates were edited.

Establish an investigation order and list information to record.

**Hint:** Compare DB version/schema, flags, certificates, service versions, config, secrets, timestamps, and dependency health; save environment snapshot and test run ID. Do not conclude code defects solely from matching builds.

### Exercise 6 — Writing a Fidelity Matrix

Pick a feature in a product you know. Create a table containing:

- Objective and risk.
- Test level/type.
- Environment dimensions needing parity.
- Real vs. simulated dependencies.
- Isolation level.
- Remaining differences and supplemental evidence.

**Hint:** Never default to “100% identical to production.” Every dimension needs a reason tied to failure modes.

## 19. Environment Fidelity Selection Checklist

- [ ] Test objective and risk clearly stated.
- [ ] Test level/type identified.
- [ ] Relevant fidelity dimensions chosen with rationale.
- [ ] Build, runtime, config, and feature flags recorded.
- [ ] Database/schema/dependencies aligned with objective.
- [ ] Network, identity, time, data, and resources considered when needed.
- [ ] Real/sandbox/stub/fake chosen based on needed evidence.
- [ ] Environment has isolation, owner, and cleanup.
- [ ] Data is safe, representative enough, and reproducible.
- [ ] Environment drift checked or documented.
- [ ] Assumptions and known differences reported.
- [ ] Conclusions do not exceed the fidelity achieved.

## 20. Key Takeaways

**The required level of environment fidelity depends on the objective and risk of the test.** Unit tests generally need appropriate runtime, logic, and data; integration tests need real dependencies/contracts at the boundaries under test; system tests need integrated components and representative workflows; performance/security tests need corresponding resources, networking, and controls.

Select fidelity per dimension, balancing against isolation, cost, and reproducibility. Explicitly document builds, configurations, data, dependency modes, and remaining differences. A passing test provides evidence only within the documented environment and conditions. **A well-chosen environment is one with enough fidelity to answer the test question accurately, enough isolation for reliable results, and enough transparency for readers to understand the limits of the conclusion.**
