# Fast Feedback vs. Execution Environment Fidelity

**Chapter:** Scope Balance  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain feedback latency and environment fidelity in software testing.
2. Analyze why environments closer to production typically require more time and cost to provision, execute, and diagnose.
3. Compare unit tests, integration tests, and end-to-end tests in terms of feedback speed, scope, and fidelity.
4. Choose containerized environments or production-like environments based on the test question.
5. Use contract tests to verify agreements between services without running the entire system on every check.
6. Recognize false confidence caused by over-mocking, environment drift from production, or unrepresentative data.
7. Design multi-layered pipelines to obtain fast signals while still gathering evidence at critical boundaries.
8. Prioritize test scope by risk, impact, and defect detection capability.
9. Evaluate trade-offs using data on feedback time, stability, coverage, and maintenance cost.

## 1. Two Goals That Often Drive Two Different Choices

When a developer has just modified shipping fee logic, they want to know immediately whether the change broke the calculation. A unit test can run in milliseconds and needs only input data. Yet when the team prepares for a release, a larger question arises: do the checkout service, payment gateway, database, message broker, network configuration, and UI work together properly in a realistic environment?

Two questions require two different verification approaches:

- **Fast feedback:** the time from when a change enters the workflow until the person responsible receives a reliable enough signal to act.
- **Environment fidelity:** the degree to which the test environment reflects the critical characteristics of the target operating environment, such as topology, protocols, configuration, data, permissions, dependencies, performance, and operational behavior.

Fast-running tests typically use narrow scope, simulated dependencies, or simplified environments. Tests in production-like environments usually require more services, data, permissions, and configuration, making initialization and diagnosis slower.

No single test type is optimal for every objective. A team must choose the fidelity level suited to the risk under test while keeping early signals fast enough to catch defects during development.

## 2. What Is Feedback Latency?

Feedback latency is the delay from the moment a change or development action occurs until the responsible person receives usable test results.

For example, after modifying an order total calculation function:

- Unit tests run locally in 2 seconds.
- Integration tests require starting a database and supporting services in 40 seconds.
- The E2E suite waits for a CI worker, deploys the build to a test environment, and runs in 12 minutes.

These numbers are illustrative. Actual latency also includes queuing, building, deploying, data initialization, test execution, artifact collection, and result analysis.

### 2.1. Components of Feedback Latency

It can be broken down into:

1. **Queue time:** time waiting for a runner or environment.
2. **Build time:** time to compile, package, and produce artifacts.
3. **Provisioning time:** time to create databases, containers, namespaces, or test data.
4. **Execution time:** time the tests actually spend running.
5. **Collection time:** time to gather logs, reports, traces, and artifacts.
6. **Diagnosis time:** time for people to understand the result and determine the next action.

A pipeline with fast test execution but a 20-minute runner queue still has high feedback latency. Similarly, a test that runs in 10 seconds but produces cryptic failures lacking logs and reproducibility can create substantial diagnosis latency.

### 2.2. Why Fast Feedback Is Valuable

- The code author still clearly remembers the recent change.
- Failures are easily linked to a recent commit or line of code.
- Context-switching costs are reduced.
- Defects can be fixed before spreading across multiple components.
- Short development feedback loops are supported.
- CI catches regressions early.

### 2.3. Speed Is Not the Only Goal

If a team optimizes solely for runtime, it may drop critical integration tests or mock every dependency. The pipeline turns green quickly but fails to catch errors caused by protocols, configuration, transactions, or real integrations.

Good feedback must be both timely and meaningful. A fast signal that does not test the required risk creates a false sense of security.

## 3. What Is Environment Fidelity?

Environment fidelity is the extent to which a test environment represents critical characteristics of the target operating environment.

A test environment does not need to match production in every detail. Determine which characteristics affect the behavior under test.

Common fidelity dimensions include:

| Dimension | Question to ask |
|---|---|
| Runtime | Are runtime, framework, and library versions compatible? |
| Topology | Are services, networks, proxies, and load balancers connected similarly? |
| Protocol | Do HTTP, TLS, message formats, and serialization match the real contract? |
| Configuration | Are feature flags, timeouts, retries, pools, and limits appropriate? |
| Data | Are schema, size, distribution, and data relationships representative? |
| Identity/access | Are authentication, authorization, roles, and secrets provisioned similarly? |
| Dependency | Do databases, brokers, caches, and providers behave compatibly? |
| Concurrency | Are concurrent request counts, scheduling, and locking simulated adequately? |
| Performance | Are latency, throughput, resource limits, and load close to target conditions? |
| Operations | Are logging, tracing, health checks, rollouts, and recovery functioning? |

### 3.1. Fidelity Depends on the Test Question

If checking tax calculation rules, a unit test with fixed inputs may suffice. If checking a transaction updating orders and inventory, a database with real or equivalent transaction behavior is needed. If checking timeouts across a load balancer and multiple services, an environment with more realistic topology and networking is needed.

Do not use the same fidelity level for every test. Overly complex environments slow tests down; overly simple environments miss the risks that need detection.

### 3.2. Production-Like Does Not Automatically Mean Safe

A production-like environment still requires synthetic or protected data, dedicated credentials, restricted permissions, and side-effect controls. Never use real accounts, real transactions, or real personal data merely to make tests resemble production.

## 4. Comparing Unit, Integration, and E2E Tests

The three levels typically form distinct signal layers. Exact boundaries may vary depending on architecture and how a team defines tests.

| Criterion | Unit test | Integration test | End-to-end test |
|---|---|---|---|
| Scope | Function, class, or small unit | Several components across a real boundary | Cross-system journey |
| Dependencies | Usually uses fakes/stubs | Partially real or containerized dependencies | Multiple assembled services and infrastructure |
| Speed | Typically fastest | Moderate | Typically slower |
| Fidelity | Lower for infrastructure | Moderate to high depending on dependencies | High for the deployed journey |
| Root-cause isolation | Usually easy | Requires interaction analysis | Can be difficult due to many components |
| Defects detected | Logic, conditions, boundary values | Mapping, transactions, protocols, adapters | Wiring, configuration, workflows, cross-system integration |
| Maintenance cost | Usually low if tests are stable | Moderate | Usually higher |
| Best suited for | Pure rules, critical branches | Data and service boundaries | Core journeys and release risks |

### 4.1. Unit Test: Fast Feedback for Logic

Example: calculating shipping fees.

~~~typescript
function shippingFee(total: number, isMember: boolean): number {
  if (total >= 500000) return 0;
  if (isMember) return 10000;
  return 30000;
}

test("free shipping when order reaches threshold", () => {
  expect(shippingFee(500000, false)).toBe(0);
});
~~~

This test verifies the logic at the 500,000 boundary without needing a browser, database, or payment provider. It is well suited to run frequently as code changes.

Limitation: the test does not prove that the checkout API reads the right total, that the frontend sends the right value, or that the database stores the right shipping policy.

### 4.2. Integration Test: Checking Real Interaction at a Boundary

Example: testing a repository writing an order to PostgreSQL and reading it back.

~~~typescript
test("save and read order from test PostgreSQL", async () => {
  const repository = new PostgresOrderRepository(testDatabase);
  await repository.save(orderFixture);

  const actual = await repository.findById(orderFixture.id);
  expect(actual).toMatchObject({
    id: orderFixture.id,
    status: "PENDING_PAYMENT"
  });
});
~~~

The test database can run in a dedicated container per job. The test verifies mapping, schema, queries, and real database behavior. It is slower than a unit test, yet provides evidence a fake repository cannot supply.

### 4.3. End-to-End Test: Verifying a User Journey

Example: a buyer logs in, adds an item to the cart, confirms checkout using a payment sandbox, and sees the order in their history.

An E2E test verifies multiple layers working together:

- UI and browser.
- Authentication.
- Catalog and cart.
- Checkout API.
- Payment adapter.
- Database.
- Events or notifications if part of the journey.

E2E tests have higher fidelity for the deployed journey, but when they fail it can be hard to tell which service caused the defect. They can also be slow due to provisioning, data setup, browser execution, and dependencies.

### 4.4. Do Not Treat One Level as a Complete Replacement for Another

Unit tests do not prove integration works. E2E tests do not replace hundreds of unit tests for detailed logic. An E2E test can confirm a primary journey, but is not an efficient way to test every boundary value of every function.

## 5. Containerized Environments: Controlled Fidelity Gains

Containers allow packaging dependencies such as PostgreSQL, Redis, RabbitMQ, or a mock service with deterministic versions and configuration. Tests can spin up an ephemeral environment, execute checks, and clean up.

### 5.1. Which Tests Suit Containers?

- Integration tests with real databases.
- Migration and schema tests.
- Cache, broker, or search engine tests.
- Tests for adapters communicating with dependencies over real protocols.
- Service version compatibility tests.

### 5.2. Example Containerized Test Environment

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: test_user
      POSTGRES_PASSWORD: test_password
    ports:
      - "55432:5432"
~~~

This is an illustrative configuration for a local machine or dedicated runner. In CI, use securely managed test secrets/credentials rather than hardcoding real passwords.

An integration test can:

1. Start the container.
2. Wait for the health check.
3. Run migrations.
4. Create fixtures.
5. Execute tests.
6. Collect logs on failure.
7. Remove temporary containers and volumes.

### 5.3. Containers Do Not Automatically Create Production Fidelity

A containerized database may match the production engine yet differ in:

- Memory configuration and connection pooling.
- Storage class and disk latency.
- Replication, failover, and backup.
- Network policies and TLS.
- Extension versions.
- Concurrent load and data volume.

Containers are very useful for reproducible checks, but do not by themselves prove the performance or behavior of a production cluster.

### 5.4. Isolating Containers

To avoid tests interfering with each other:

- Create separate databases/schemas per job or worker.
- Use non-conflicting ports and networks.
- Seed deterministic data.
- Set reasonable resource limits.
- Clean up containers and volumes after execution.
- Preserve logs on failure before cleanup.

## 6. Production-Like Environments

A production-like environment is configured to reflect critical characteristics of production while using safe data, permissions, and dependencies for testing.

It may include:

- The same runtime versions and service images.
- The same deployment topology or an equivalent model.
- Reverse proxy, TLS, and network policies close to production.
- Compatible database engine and schema.
- Equivalent message broker, cache, and identity provider.
- Controlled feature flags and timeouts.
- Synthetic data with representative size and distribution.
- Operational logging, metrics, and tracing.

### 6.1. When Is a Production-Like Environment Needed?

- Verifying deployment configuration and wiring.
- Verifying authentication/authorization across multiple components.
- Testing timeouts, retries, circuit breakers, and failovers.
- Testing migrations or version compatibility.
- Evaluating performance under representative load.
- Testing rollouts, health checks, and recoverability.
- Verifying logging, tracing, and alerting.

### 6.2. Why Production-Like Environments Are Usually Slower

- Multiple services must be deployed.
- Resources and namespaces must be provisioned.
- Large datasets or identity setups must be seeded.
- Multiple synchronization and health-check steps occur.
- Tests execute across real networks and dependencies.
- Investigating failures requires correlating multiple logs and traces.

### 6.3. Preventing Drift Between Test and Production

Production-like environments can still drift over time. Manage this via:

- Infrastructure as Code.
- Pinned images and versions.
- Versioned configuration.
- Contract and schema validation.
- Periodic drift checks.
- Release rehearsals or deployment verification.

Never manually tweak a staging environment and assume it permanently represents production.

## 7. Contract Tests: Verifying Agreements Between Services

Contract tests verify that two communicating sides adhere to an agreed contract. They help detect discrepancies in requests, responses, event schemas, or semantics without running the entire system on every check.

### 7.1. Consumer and Provider

- **Consumer:** the service or client consuming an API/event.
- **Provider:** the service providing an API/event.
- **Contract:** the structure and behavior to which both parties commit.

For example, the Checkout service calls the Inventory service:

~~~json
{
  "productId": "P-100",
  "quantity": 2
}
~~~

The consumer expects the response:

~~~json
{
  "available": true,
  "remaining": 8
}
~~~

Contract tests can verify:

- Field names and data types.
- Required vs. optional fields.
- Status codes and error schemas.
- Compatibility rules when adding fields.
- Semantics of quantity, availability, and errors.

### 7.2. Consumer-Driven Contracts

In consumer-driven contract testing, the consumer describes the interactions it requires and the provider verifies that its implementation satisfies them.

General workflow:

1. The consumer generates a contract from the requests/responses it uses.
2. The contract is stored or published.
3. The provider runs verification against its implementation.
4. The pipeline alerts if provider changes break the contract.
5. Both teams agree on versioning or migration when needed.

### 7.3. Contract Tests Do Not Replace Integration Tests

Contract tests can prove both sides agree on the described schemas and interactions. They do not by themselves prove:

- Production networking, DNS, and TLS work.
- Deployment wiring is correct.
- Database transactions behave properly.
- Performance meets requirements.
- The entire business workflow succeeds.

Thus, contract tests typically sit between unit tests and integration/E2E tests in scope, though exact placement depends on the architecture.

### 7.4. Event/Message Contracts

For message brokers, a contract may include:

- Event type and version.
- Schema and required fields.
- Partition/key or ordering assumptions.
- Idempotency and duplicate handling.
- Retry/dead-letter semantics.
- Compatibility when consumer and producer deploy at different times.

A valid JSON schema does not guarantee event semantics are right. Processing rules and version compatibility must also be tested.

## 8. Comparing Execution Environments

| Environment / execution mode | Feedback latency | Typical fidelity | Excels at detecting | Main limitation |
|---|---|---|---|---|
| Unit test with fake dependencies | Very low | Low for infrastructure | Logic, conditions, boundary values | Can miss integration bugs |
| Component test | Low to moderate | Moderate within component boundary | Internal mapping, orchestration | Does not represent the whole system |
| Integration test with containers | Moderate | High for containerized dependencies | Queries, transactions, protocols, adapters | Differs from production topology/resources |
| Contract test | Low to moderate | High for communication contracts | Schema and compatibility | Does not prove deployment/networking |
| E2E on test environment | Higher | High for assembled journeys | Cross-service workflows and UI | Slow, harder to diagnose, potentially flaky |
| Production-like / staging | High | High for simulated config and topology | Config, deploy, security boundaries, performance rehearsal | Costly in resources, data, and governance |
| Production verification / canary | Not pre-release feedback | Highest for real operating conditions | Behavior under controlled real traffic | Carries risk; requires guardrails and rollback |

Production verification does not replace pre-release testing. It is a controlled confirmation layer during or after deployment that requires blast-radius limits, monitoring, and rollback capability.

## 9. False Confidence: When Tests Are Green Yet Risk Remains

False confidence is a sense of safety exceeding actual evidence. A test suite can pass without representing the conditions software will face.

### 9.1. Over-Mocking

A unit test mocks the payment gateway to always return `APPROVED`. The test verifies checkout transitions the order to `PAID`. However, the real provider can return `PENDING`, `DECLINED`, `429`, or a new response schema.

How to reduce risk:

- Test critical dependency outcomes using stubs.
- Maintain contract tests for schemas and semantics.
- Maintain integration tests against a sandbox or real adapter.
- Maintain E2E checks for primary payment journeys.

### 9.2. Environment Drift from Production

Tests run against a lightweight in-memory database, whereas production uses PostgreSQL with different transaction and isolation behavior. Green tests do not prove queries, locking, or migrations will behave identically in production.

How to reduce risk:

- Run integration tests with the same or a compatible engine.
- Test critical migrations and transactions.
- Use production-like rehearsals for high-risk changes.

### 9.3. Unrepresentative Data

Tests use only 3 small records while production holds millions of records with complex relationships. Queries may be logically correct yet slow or exhaust resources under real load.

How to reduce risk:

- Generate synthetic data with representative distributions.
- Inspect indexes and query plans.
- Run performance tests at appropriate scale.
- Protect real data and comply with privacy rules.

### 9.4. Missing Configuration and Permission Checks

Local tests use a broad service account. Production enforces least-privilege roles, secret rotation, and network policies. Green tests can mask authorization or configuration failures.

How to reduce risk:

- Test roles and permissions under least privilege.
- Verify deployment configuration.
- Verify secrets/configs are injected properly.
- Use production-like environments for security boundaries.

### 9.5. Relying on a Single E2E Smoke Test

One green happy-path E2E test does not prove rejection branches, retries, timeouts, boundary data, and recovery are all working.

How to reduce risk:

- Unit tests for logic and branches.
- Contract/integration tests for dependencies.
- E2E tests for key journeys and cross-system risks.
- Purposeful negative and resilience tests.

## 10. Feedback Latency and Diagnosability

A slow test with good logs is sometimes more useful than a fast test whose failures are incomprehensible. Even so, diagnosis time is part of feedback cost.

### 10.1. Measure Both Execution Time and Time to Action

Track:

- Time from commit to first result.
- Runner queue wait time.
- Test suite duration.
- Rate of reproducible failures.
- Mean time to triage a failure.
- Time from failure to verified fix.
- False alarm / flaky rate.

### 10.2. Making Slow Tests Easy to Investigate

- Clearly log test ID and current step.
- Use correlation IDs across services.
- Save masked requests/responses.
- Capture screenshots, browser traces, or HAR files when appropriate.
- Save container/service logs when integration tests fail.
- Record build, environment, seed, and fixture data.
- Clean up resources only after collecting necessary artifacts.

### 10.3. Avoid Optimizing the Wrong Metric

Do not optimize only suite execution duration if most latency comes from queuing or provisioning. Identify where delay actually occurs before changing test architecture.

## 11. Choosing by Risk

Fidelity should increase with risk and the type of defect to detect, not out of habit or an arbitrary target test count.

### 11.1. Risk Factors

- Impact if behavior is wrong.
- Likelihood of occurrence.
- Difficulty of detecting before production.
- Number of services or boundaries involved.
- Change frequency.
- Dependency complexity.
- Rollback or recovery capability.
- Regulatory, security, or data requirements.

### 11.2. Selection Matrix

| Risk / scenario | Unit | Contract | Integration | E2E / production-like |
|---|---|---|---|---|
| Simple fee calculation function | Primary | Not routinely needed | Only if a boundary exists | Select a few journeys |
| API change between two services | Related logic | Primary | Adapter check | Smoke if journey is affected |
| Database migration | Transformation logic | Insufficient | Primary | Rehearsal if high risk |
| Cross-service authorization | Policy checks | Auth contract checks | Identity integration checks | Role-based E2E for critical paths |
| Payment flow | Branches and decisions | Provider contract | Sandbox/adapter | E2E for main journeys |
| Timeout / retry / circuit breaker | State logic | Error contract | Fault injection | Resilience rehearsal |
| Large query performance | Insufficient | Insufficient | Representative data | Performance / staging |

The matrix is a guideline, not a rigid rule. High-risk changes may require multiple layers of evidence.

### 11.3. Small Changes Can Carry High Risk

A one-line change altering access permissions or fee calculation can require broader testing than a large behavior-preserving refactor. Diff size is not the sole metric for test selection.

### 11.4. Increase Fidelity According to Affected Boundaries

If a change resides solely within a pure function, unit tests can be the primary signal. If an API schema changes, add contract tests. If transactions or adapters change, add integration tests. If deployment topology, permissions, networking, or end-to-end flows change, production-like verification is needed.

## 12. Designing a Multi-Layered Pipeline

A well-designed pipeline puts fast signals upfront and keeps high-fidelity checks at appropriate stages.

~~~mermaid
flowchart TD
    A["Code change"] --> B["Lint, static checks, and unit tests"]
    B --> C["Contract tests"]
    C --> D["Integration tests with containerized dependencies"]
    D --> E["Build artifact and deploy to test"]
    E --> F["E2E smoke / journey tests"]
    F --> G["Risk-based production-like rehearsal"]
    G --> H["Guarded release with monitoring"]
~~~

### 12.1. Local Loop

Goal: near-instant feedback:

- Lint and static analysis.
- Unit tests for the modified module.
- Small component tests.
- Relevant boundary data tests.

Do not force developers to spin up an entire staging environment for every small change when fast layers can verify the logic.

### 12.2. Pull Request

Run high-value checks before merging:

- Unit suite.
- Contract tests.
- Integration tests for databases and relevant adapters.
- Security/static checks.
- Selected critical E2E smoke tests.

Jobs can be parallelized, provided fixtures and dependencies remain isolated.

### 12.3. Main Branch, Nightly, or Pre-Release

Run broader scope:

- Multiple configuration variants.
- E2E journeys.
- Larger datasets.
- Compatibility matrices.
- Fault injection / resilience.
- Performance and production-like rehearsals based on changes.

### 12.4. Do Not Let Slow Layers Become the Only Place Catching Bugs

If simple logic defects are only caught in a 30-minute E2E suite, feedback latency increases and diagnosis suffers. Push deterministic rules down to unit, contract, or integration tests.

### 12.5. Keep Tests Representative

Pipelines do not need to run every environment combination on every commit. Risk-based selection works well, provided scheduled runs cover less frequently tested configurations to avoid persistent blind spots.

## 13. Comprehensive Example: Changing the Payment Flow

Suppose a team modifies how checkout handles payment provider results. The provider may return `APPROVED`, `DECLINED`, or `PENDING`; webhooks may arrive late or be duplicated.

### 13.1. Questions and Risks

- Can an order transition to `PAID` before the provider confirms?
- Can duplicate webhooks create duplicate charges or refunds?
- Is the new response schema compatible with the adapter?
- Can timeouts cause users to resubmit and create a second transaction?
- Do sandbox and production configurations differ?

### 13.2. Selecting Tests by Layer

| Layer | Example test | Evidence |
|---|---|---|
| Unit | `APPROVED` transitions to `PAID`; `DECLINED` remains rejected; `PENDING` remains waiting | State transitions and assertions |
| Contract | Adapter parses provider schema and error codes correctly | Contract verification |
| Integration | Writes payment/order and processes webhooks in test database | Transactions, unique keys, state |
| E2E | Buyer pays via sandbox and observes order status | UI/API journey |
| Production-like | Verifies secrets, TLS, callback routing, timeouts, and observability | Configuration, traces, health |

### 13.3. Optimizing Feedback

When fixing mapping logic, unit tests run immediately. When changing DTOs or provider schemas, contract tests run on the PR. When modifying transactions or idempotency, integration tests run with a real database. Before release, E2E and production-like rehearsals verify wiring and callbacks.

### 13.4. Avoiding False Confidence

If unit tests only use a mock provider returning `APPROVED`, the team has not tested `DECLINED`, `PENDING`, timeouts, or the real schema. If the sandbox differs from production in TLS, callback routing, or credential scopes, record those limitations and include appropriate deployment verification steps.

## 14. Environment and Data Management Practices

### 14.1. Versioning Environments

Record:

- Image/container versions.
- Runtime and framework versions.
- Database engine/version.
- Migration version.
- Service build/commit.
- Non-sensitive configuration.
- Feature flags.
- Contract/schema versions.

Never write secrets into reports or repositories. Store safe references if configuration traceability is needed.

### 14.2. Representative Yet Safe Test Data

- Use synthetic data with realistic relationships.
- Keep small datasets for unit and integration tests.
- Keep larger datasets for performance tests.
- Include varied roles and permissions.
- Include boundary values and rare states.
- Never copy real personal data without a valid basis and safeguards.

### 14.3. Reset and Isolation

Tests in shared environments easily collide when multiple jobs create orders or users simultaneously. Use run-ID namespaces, dedicated schemas, test tenants, or unique fixture IDs. Cleanup must target only data created by the test.

### 14.4. Reproducing Environments

Infrastructure as Code and container definitions reduce differences between local machines and CI. Even so, verify resource limits, networking, and storage because a laptop container can behave differently from a runner or cluster.

## 15. Common Pitfalls When Balancing Speed and Fidelity

| Poor practice | Consequence | How to improve |
|---|---|---|
| Running only unit tests | Misses contracts and wiring | Add contract/integration/E2E tests by risk |
| Relying solely on E2E | Slow feedback, hard-to-diagnose failures | Push logic down to unit and boundary tests |
| Mocking every dependency | False confidence | Retain tests with real adapters/dependencies |
| Assuming containers equal full production | Misses topology, load, and config drift | Verify missing fidelity dimensions |
| Manually configuring staging | Environment drift | Version and automate provisioning |
| Running the full suite on every change | Slow CI and wasted resources | Select test layers by scope/risk; run broad suites periodically |
| Running only fast tests | Critical integration bugs go unchecked | Ensure the pipeline has a high-fidelity layer |
| Using tiny test datasets | Misses scale and distribution issues | Use representative data at the right layer |
| E2E covers only happy paths | Misses timeouts, retries, and rejections | Add selective negative/resilience tests |
| Unisolated tests in shared environments | Flakiness and data collisions | Dedicated namespaces and fixtures |
| Retrying failures to turn the pipeline green | Masks flakiness or defects | Preserve failed runs, save evidence, and investigate |
| Measuring only execution time | Ignores queue and diagnosis delays | Measure end-to-end feedback latency |

## 16. Process for Choosing Fidelity for a Change

When receiving a change, follow these steps:

1. Identify affected behaviors and requirements.
2. List involved dependencies and boundaries.
3. Assess the impact if behavior is wrong.
4. Identify potential failure types: logic, contract, transaction, configuration, network, concurrency, or workflow.
5. Pick the fastest test that provides reliable evidence for each failure type.
6. Add high-fidelity environments where test doubles fall short.
7. Place fast tests in local/PR loops and broader tests in suitable pipeline stages.
8. Document untested residual risks.
9. Track feedback latency, flake rates, and diagnosis time to improve.

### 16.1. Decision Questions

- If only unit tests run, which risks remain untested?
- If integration tests run with containers, which dependencies still differ from production?
- Do contract tests exist to detect breaking changes?
- Is E2E testing critical journeys or merely duplicating logic already unit-tested?
- Does the production-like environment have representative configuration and data?
- Can slow tests run on a schedule or only on relevant changes?
- When a failure occurs, can the team pinpoint the cause within an acceptable time?

## 17. Checklist for Balancing Feedback and Fidelity

### Feedback

- [ ] Unit tests for critical logic and branches run quickly.
- [ ] Queue, build, provisioning, and diagnosis times are tracked.
- [ ] Failures include sufficient information to reproduce.
- [ ] Slow tests are placed in appropriate pipeline stages.

### Fidelity

- [ ] Critical dependencies are tested with real implementations at least at one suitable layer.
- [ ] API/event contracts are verified.
- [ ] Databases, transactions, and migrations have necessary integration tests.
- [ ] Configuration, permissions, networking, and TLS are tested according to risk.
- [ ] Test data is representative without exposing sensitive data.
- [ ] Production-like environments are versioned and checked for drift.

### Conclusion Quality

- [ ] 100% unit pass is not treated as proof of correct integration.
- [ ] A green E2E smoke test is not treated as coverage of all branches.
- [ ] The exact dependency under verification is not mocked away.
- [ ] Residual risks are explicitly documented.
- [ ] A strategy exists for replaying and resolving flaky tests.

## 18. Practice Exercises

### Exercise 1 — Choosing Test Layers for Fee Calculation

**Scenario:** A team updates free-shipping rules based on order total, membership tier, and region. Propose tests across layers and explain why.

**Suggested Answer:**

- Unit tests for combinations of thresholds, membership tiers, and regions since logic can be checked rapidly with deterministic data.
- Integration tests if fees come from configuration tables or a database to verify mapping and data.
- Contract tests if another service supplies shipping zones or membership tiers.
- E2E tests for a few key journeys to verify displayed fees and checkout totals.

### Exercise 2 — Are Containers Enough Fidelity?

**Scenario:** Integration tests run PostgreSQL in a container and PASS. Production uses a PostgreSQL cluster with replication, connection pooling, and different storage.

What risks remain?

**Suggested Answer:**

- Failover/replication.
- Locking and concurrency under load.
- Pool exhaustion.
- Storage/latency differences.
- TLS/network configuration.
- Version/extension drift.

Select production-like or performance/resilience tests for these risks without pulling all of them into every unit test.

### Exercise 3 — Contract Test or E2E?

**Scenario:** A provider renames a response field from `remaining` to `availableQuantity`. The consumer still reads `remaining`.

Which test catches this early and which verifies the journey?

**Suggested Answer:**

A contract test detects early that the provider no longer satisfies the consumer's contract. An integration test can verify adapter mapping. An E2E test verifies the cross-system checkout journey once the contract and adapter are updated.

### Exercise 4 — Pipeline Design

**Scenario:** A repository has 2,000 unit tests running in 20 seconds, 80 integration tests in 4 minutes, and 25 E2E tests in 18 minutes. Developers complain that PR feedback is too slow.

Propose a structure that preserves fidelity.

**Suggested Answer:**

- Run fast unit and contract tests first.
- Run integration tests in parallel with isolated containers/services.
- Select representative E2E smoke tests for PRs; run full E2E on `main`/nightly or pre-release.
- Run production-like rehearsals for high-risk changes.
- Measure queue/provisioning/diagnosis times rather than blindly cutting tests based on runtime.
- Track E2E tests omitted from PRs to ensure they still execute regularly.

### Exercise 5 — Spotting False Confidence

**Scenario:** A payment service has 100% unit coverage. All tests mock the provider to return `APPROVED`. The team wants to release an adapter change.

List at least five additional pieces of evidence needed.

**Suggested Answer:**

- Tests for `DECLINED`, `PENDING`, timeouts, and error responses.
- Contract tests for schema/provider version.
- Integration tests with the HTTP adapter and sandbox.
- Idempotency and duplicate webhook checks.
- Sandbox checkout E2E test.
- Verification of credentials, TLS, callback routing, and timeouts in a production-like environment.
- Verification that logs/traces do not leak sensitive data.

## 19. Self-Check Questions

**Question 1.** What is feedback latency?  
**Answer:** The time from when a change or development action occurs until the developer receives test results reliable enough to act upon.

**Question 2.** What is environment fidelity?  
**Answer:** The degree to which a test environment reflects critical characteristics of the target operating environment.

**Question 3.** Why are unit tests usually fast yet low in infrastructure fidelity?  
**Answer:** They typically isolate logic and replace dependencies with fakes/stubs, so they do not exercise real database, network, or deployment characteristics.

**Question 4.** Do containers guarantee a production-identical environment?  
**Answer:** No. Containers fix dependency versions but can differ from production in topology, resources, storage, networking, replication, and load.

**Question 5.** What do contract tests check?  
**Answer:** They verify that consumer and provider adhere to an agreed contract for requests, responses, events, and semantics.

**Question 6.** When should a production-like environment be used?  
**Answer:** When risks involve configuration, topology, permissions, networking, deployment, performance, or operational behavior that cannot be fully verified at narrower layers.

**Question 7.** When can false confidence occur?  
**Answer:** When tests pass yet fail to represent real dependencies, data, configuration, load, or workflows—for instance, due to over-mocking or environment drift from production.

## Key Takeaways

Fast feedback helps catch and fix defects while changes are still fresh; environment fidelity catches defects that only surface when components, configuration, and infrastructure operate under realistic conditions. These two goals are not mutually exclusive. Unit tests suit logic and branches; contract tests check inter-service agreements; integration tests verify adapters, data, and real dependencies; E2E and production-like tests verify journeys, configuration, and cross-system risks.

Choose fidelity based on the question and risk, use containers for reproducible dependencies, maintain production-like environments for critical boundaries, and measure full feedback latency including queuing and diagnosis. Never let over-mocking, oversimplified data, or staging drift create false confidence. A strong strategy surfaces fast signals early, keeps high-fidelity checks where they belong, and documents residual risks prior to release.
