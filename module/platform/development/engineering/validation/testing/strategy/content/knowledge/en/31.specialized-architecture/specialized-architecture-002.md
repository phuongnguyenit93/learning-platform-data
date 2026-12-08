# Designing a Strategy for a Monolithic Spring Boot Application

## 1. Architectural characteristics and testing goals

A monolithic Spring Boot application is typically packaged and deployed as a single unit, running in a single application process or a group of identical instances. Business capabilities may be organized into packages, layers, or modules within the same codebase. They usually call one another directly in-process and may share the same database, transaction manager, configuration, and deployment lifecycle.

These characteristics directly shape the testing strategy:

- A change in one module can affect another module through Java calls, internal events, transactions, or shared data.
- Multiple components can be tested in a single process without spinning up a network of distributed services.
- Boundaries between modules still need verification, even though they are not independent services.
- An error in configuration, dependency injection, migration, or application startup can affect the entire artifact.
- Testing against a real database and external systems remains necessary to catch differences between test and production environments.

The testing strategy for a monolithic application must therefore cover both internal module behavior, cross-module collaboration, and the operability of the entire application. The goal is not to run every test at the full-application level. Choose the right test level for each risk to get fast feedback, reliable results, and reasonable maintenance costs.

Within the scope of **VALIDATION_TESTING_STRATEGY**, this lesson focuses on translating the characteristics of a monolithic Spring Boot application into test selections, quality criteria, and release gates.

## 2. Starting from structure and dependency flows

Before selecting tests, understand how the application is partitioned and how data flows through the system. A common structure might look like:

~~~text
com.example.shop
  customer
    api
    application
    domain
    infrastructure
  order
    api
    application
    domain
    infrastructure
  payment
    api
    application
    domain
    infrastructure
  shared
  configuration
~~~

Package names are illustrative only. A project may use a shared layered structure or feature-based packages. What matters is identifying:

1. **Business boundaries:** which module owns the rules and data for each business capability.
2. **Entry points:** REST controllers, MVC controllers, scheduled jobs, message listeners, command line runners, or other interfaces.
3. **Processing flows:** which application services a controller calls, what domain logic executes, and which repositories read/write data.
4. **Integration boundaries:** calls to other modules, email, payments, storage, message brokers, or external APIs.
5. **Transaction boundaries:** which operations must be atomic, where transactions start, and which events are published after commit.
6. **Shared resources:** database tables, caches, thread pools, configurations, and beans used by multiple modules.

You can map module-level dependencies before planning:

~~~mermaid
flowchart TD
    API["REST / MVC / Job / Listener"] --> APP["Application services"]
    APP --> DOMAIN["Domain model and rules"]
    APP --> REPO["Repository interfaces"]
    REPO --> DB["Database"]
    APP --> PORT["Integration ports"]
    PORT --> EXT["External systems"]
    DOMAIN --> SHARED["Shared value types and policies"]
~~~

This diagram helps identify where components should be tested independently and which paths require integration testing. For instance, domain discount calculation rules can be tested quickly with unit tests; saving orders requires repository tests with a database; the order creation flow from HTTP to database needs a few integration tests or end-to-end tests.

If the application has clear module boundaries, document the dependency rules between them. For example, the `order` module may call the public API of `customer` but must not directly access `customer`'s internal repository package. These rules can be verified automatically through architecture tests.

## 3. Building a monolith-specific risk profile

Do not assume a monolithic application carries low risk simply because components run in the same process. Risk often concentrates around transactions, shared data, global configuration, dependency injection, migrations, and modules with dense cross-calling flows.

Analyze changes across the following areas:

| Area | Typical risks | Testing questions |
|---|---|---|
| Domain rules | Calculation errors, invariant violations, or mishandled boundaries | Are results correct for boundary data and condition combinations? |
| Inter-module communication | Module calls wrong internal API or passes inconsistent data | Are contracts and coordination flows preserved accurately? |
| Transactions | Partial writes, unexpected rollbacks, events emitted at wrong times | When a step fails, are data and side effects consistent? |
| Persistence | Incorrect queries, mappings, or migrations | Is behavior correct against the real database and new schema? |
| Spring configuration | Missing beans, conflicting beans, wrong profiles or properties | Does the context start up with the target environment configuration? |
| External integrations | Timeouts, authentication errors, invalid responses | Does the app handle errors and retries according to policy? |
| Background processing | Duplicate job runs, lost events, or wrong processing order | Are tasks retry-safe and observable? |
| Performance | N+1 queries, lock contention, pool exhaustion | Do critical flows meet load targets? |
| Security | Missing authorization, data leaks, or misconfiguration | Can users only access data they are permitted to see? |

Risk assessment should weigh both likelihood and impact. Prioritize deep testing for payment flows, authorization, financial data, migrations, and irreversible operations. A change in a shared package or Spring configuration may require broader verification than an isolated change inside one module.

The output of this step is a risk register with owners, priorities, controls, and required evidence. This list serves as the basis for selecting test suites and release criteria.

## 4. Layering tests for a Spring Boot application

A balanced strategy typically combines multiple test levels. Levels are not rigid silos; pick the lowest level that still verifies the risk under control.

| Test level | Scope | When to use | Characteristics |
|---|---|---|---|
| Unit test | A single class or small logic group | Domain rules, validation, calculations, business decisions | Fast execution, minimal Spring or infrastructure dependencies |
| Module/service test | An application service flow and controlled collaborators | Business orchestration within a module | Verifies invocations, transaction intent, and coordination outcomes |
| Spring slice test | A single slice such as MVC, JPA, JSON, or client | HTTP mapping, repositories, serialization, single-layer config | Loads a partial ApplicationContext |
| Integration test | Multiple real components working together | Repositories with DB, transactions, events, internal integrations | May use Spring context and real dependencies |
| End-to-end test | Flow from entry point to business outcome | Critical journeys, cross-module risks | Realistic but slower and requires data management |
| Architecture test | Dependency rules and module structure | Preventing invalid package dependencies or cycles | Fast execution, protects long-term structure |
| Operational/performance test | Full application under operational conditions | Startup, load, observability, recovery, and deployment | Typically run in dedicated pipelines or environments |

There is no fixed ratio that fits every project. Usually, most cases should be verified at the unit and module levels; enough slice/integration tests should verify framework wiring and infrastructure; and only a small set of end-to-end tests should protect high-value journeys. Exact proportions must be based on cost, risk, and product defect history.

### 4.1. Unit tests for business rules

Unit tests suit pure Java logic that does not need Spring startup. Examples include fee calculation, order status determination, limit checks, policy selection, or deciding whether a state transition is allowed.

~~~java
class ShippingFeePolicyTest {

    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void appliesFreeShippingAtConfiguredThreshold() {
        Money orderTotal = Money.of("500000", "VND");

        Money fee = policy.calculate(orderTotal, Zone.CENTRAL);

        assertThat(fee).isEqualTo(Money.zero("VND"));
    }
}
~~~

This example only illustrates test structure; actual data types and policies depend on the application domain. Tests should describe conditions, actions, and expected outcomes. Cover boundary values, invalid data, disallowed state transitions, and critical error cases. Avoid Mockito if the logic has no external collaborators.

### 4.2. Testing services and module collaboration

Application services typically coordinate repositories, domain services, and integration ports. They can be tested using unit tests with mocked collaborators when the goal is verifying orchestration branches, call order, or error responses.

However, do not mock all neighboring modules in every test. When every interaction is replaced by mocks, tests only verify the test author's assumptions without detecting broken contracts between modules. Select a number of integration tests to verify modules collaborating genuinely through their public APIs.

### 4.3. Spring slice tests

Spring Boot provides test slices to load only the necessary parts of `ApplicationContext`:

- `@WebMvcTest` focuses on the MVC layer, controllers, binding, validation, serialization, and security filters configured in the slice.
- `@DataJpaTest` focuses on entity mapping, repositories, queries, and JPA configuration.
- `@JsonTest` focuses on serialization/deserialization.
- Other slices can be used for clients or specific components depending on the Spring Boot version and project architecture.

Slice tests are generally faster and easier to diagnose than booting the entire application. Nevertheless, they do not prove that all beans or global configurations work together. Supplement them with integration tests for risks tied to overall configuration.

### 4.4. Integration tests with Spring context

Use `@SpringBootTest` when you need to verify multiple beans wired as in the real application, transactions, configuration, or flows crossing multiple layers. Select only high-value cases; if every test boots the full context, build times and maintenance overhead will escalate quickly.

For HTTP testing through a real server, you can use `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` paired with an appropriate HTTP client. For checking controllers without real sockets, `@WebMvcTest` and MockMvc are usually sufficient.

## 5. Testing persistence, transactions, and migrations

The database is typically a critical boundary in a monolithic application. Using an in-memory substitute database in unit tests can be helpful, but it is not enough to prove queries, data types, constraints, isolation levels, and migrations are compatible with the production database.

The persistence strategy should include:

- Unit tests for business rules before repository access.
- Slice tests for mappings, derived queries, JPQL/native queries, and repository rules.
- Integration tests with the same database family or a production-compatible version.
- Migration tests from existing schemas to new schemas with representative data.
- Verification of constraints, indexes, locking, and transactions on high-risk flows.

Testcontainers can spin up real databases in containers for integration tests. For example, if production uses PostgreSQL, prioritize testing repositories and migrations against compatible PostgreSQL rather than relying solely on H2. Container setup and connection mechanisms depend on the Spring Boot version; newer versions support service connections, while older projects may require dynamic property configuration.

### 5.1. Key transaction checks

For a business operation writing to multiple tables, verify both success and failure cases:

1. When all steps succeed, related data is fully committed.
2. When a step inside the transaction fails, data rolls back according to the designed boundary.
3. Failures from external services do not leave internal state inconsistent.
4. Events are emitted only at a point consistent with the transaction; if using an outbox, verify outbox records and event publishing.
5. Retries do not create duplicate records or side effects when the business flow requires idempotency.

`@DataJpaTest` normally runs inside a test-managed transaction and rolls back after each test. This mechanism is convenient for data isolation, but does not fully simulate commit behavior, transaction propagation, or asynchronous processing. In tests hitting a real HTTP server, requests usually run on separate threads and transactions; the test transaction does not automatically wrap that request. Clean up data explicitly or use a dedicated test database/schema.

### 5.2. Testing migrations

Migrations must be tested on a data state close to production:

- Create the schema from the old version and load representative data.
- Execute all migrations in exact order.
- Verify legacy data is preserved, transformed, or removed as required.
- Check unique constraints, foreign keys, indexes, and default values.
- Start the application against the new schema and perform critical read/write operations.
- Assess compatibility between the previous application version and the new schema if using rolling deployments or if rollback is needed.

Do not test migrations only on an empty database. Severe failures often surface when legacy data contains nulls, duplicates, unusual formatting, or high volume.

## 6. Testing module boundaries and architecture

A monolithic application can devolve into a codebase hard to change if modules directly access one another's internal packages or form dependency cycles. Architecture tests turn design conventions into executable rules.

Common rules include:

- Controllers depend only on application services or allowed public interfaces.
- Domain does not depend on Spring MVC, persistence adapters, or web frameworks.
- Modules do not access another module's internal repositories.
- No circular dependencies exist between business modules.
- Classes in `internal` packages are not referenced from outside the module.
- Shared components do not become a dumping ground for all business logic.

ArchUnit can be used to verify packages and dependencies. Conceptual example:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class ModuleDependencyTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnWeb =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..api..");
}
~~~

Package names and rules must be adapted to the actual structure. Start with a few critical, easily understood rules. If rules are overly complex or fail to reflect the agreed architecture, the team will tend to disable them.

A good architecture test catches violations early in pull requests with error messages pointing out the invalid dependency. It does not replace design reviews, but prevents agreed boundaries from being silently eroded.

## 7. Testing external integrations and error handling

Even as a monolith, an application commonly calls payment gateways, email providers, object storage, identity providers, or message brokers. Most automated tests should not depend on live external services because latency, data, and external state are hard to control.

Choose testing approaches by goal:

| Goal | Approach |
|---|---|
| Verify logic when partner returns success or failure | Mock client/port in unit tests |
| Verify request/response mapping and timeouts | Stub HTTP via WireMock or MockWebServer |
| Verify compatible broker or database | Use containers or isolated integration environments |
| Verify API contracts | Contract tests with shared schemas or contracts |
| Confirm real interoperability | A few tests in a controlled integration/staging environment |

For every critical integration, test timeouts, bounded retries, circuit breakers if present, invalid responses, authentication errors, and partner unavailability. Retries must respect idempotency; do not blindly retry operations that could create duplicate transactions.

Tests must verify how the application translates external errors into business outcomes. For example, when the payment gateway times out, an order must not be automatically marked as paid. If transaction outcome is ambiguous, the application needs an appropriate query or reconciliation process.

## 8. Testing web, security, and asynchronous processing

### 8.1. Web flows and authorization

For REST APIs or MVC, verify:

- Valid and invalid requests, validation, and error responses.
- Authentication and authorization across each role.
- Users cannot read or modify data belonging to other users.
- Mapping between DTOs and domain models does not lose or expose sensitive fields.
- Pagination, sorting, filtering, and input limits.
- API contracts and response compatibility.

A controller test that only checks status codes can miss authorization flaws or wrong returned payloads. For sensitive endpoints, assert identity, permissions, and response content.

### 8.2. Jobs, events, and background processing

Monolithic applications may use schedulers, `@Async`, application events, or message listeners. These flows require dedicated testing because outcomes may appear after a request finishes.

- Verify jobs run only on expected schedules or conditions.
- Check idempotency when a job or message is processed multiple times.
- Test mid-flight errors, retries, and resumability.
- Confirm events are not published before required data commits.
- Verify processing order if business logic depends on ordering.
- Use synchronization mechanisms or conditional waits with timeouts; avoid fixed sleeps that make tests slow and flaky.

If using Awaitility or similar tools, set bounded timeouts and provide clear messages for unmet conditions. Tests must clean up queues, scheduler state, and data after running.

## 9. Managing Spring context, configuration, and test data

Spring TestContext can cache `ApplicationContext` across tests with compatible configurations. This reduces runtime, yet excessive configuration variations or custom contexts can fragment the cache and slow down the suite.

Principles to apply:

- Use minimal test configurations and reuse them for shared goals.
- Use `@DirtiesContext` only when a test genuinely alters the context and state cannot be restored.
- Avoid mutating singleton beans or static state that causes test order dependency.
- Separate test configuration from production configuration; never let tests accidentally use real secrets or endpoints.
- Use clear profiles and properties, testing configurations aligned with target release environments.
- Do not mock the framework or Spring container too deeply; prioritize testing behavior at the boundaries requiring verification.

### 9.1. Test data

Test data must be understandable, independent, and reproducible. Prefer small factories, builders, or fixtures instead of one massive shared dataset. Each test should create only the data needed for the behavior under test.

For database data:

- Use unique IDs or separate namespaces to prevent conflicts during parallel runs.
- Do not rely on test execution order or leftover data from prior runs.
- Clean up data after tests if transaction rollback does not apply.
- Use synthetic data; do not copy production personal data without approved protection and sanitization procedures.
- Prepare boundary data cases such as nulls, long strings, Unicode characters, timestamps, and timezones.

For parallel tests, ensure databases, files, ports, containers, and mock servers do not share contended state. If a test requires an exclusive resource, isolate that resource or disable parallel execution for that test.

## 10. Organizing test suites and CI/CD gates

An effective pipeline distributes tests across stages so the team receives feedback commensurate with cost:

~~~mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Compile, static checks, unit tests"]
    B --> C["Architecture and focused slice tests"]
    C --> D["Integration tests with isolated dependencies"]
    D --> E["Build deployable artifact"]
    E --> F["Staging: critical end-to-end and migration checks"]
    F --> G["Release gate and deployment"]
    G --> H["Post-deployment smoke and operational checks"]
~~~

Test groups can be organized as follows:

| Stage | Test suite | Gate |
|---|---|---|
| Every commit or pull request | Compile, static analysis, unit tests, architecture tests | Block merge on mandatory failures |
| Pull request or main pipeline | Slice tests and critical integration tests | Block when contracts, persistence, or wiring fail |
| Pre-release | Migration tests, critical flow end-to-end, risk-based security/performance | Release only when agreed gates pass |
| Post-deployment | Smoke tests, health/readiness, metrics, and logs | Continue rollout while signals stay within thresholds |
| Scheduled or major changes | Load, recovery, compatibility tests, and operational drills | Create remediation actions and track risks |

Do not run the full end-to-end suite on every commit if time and stability cannot support it. Keep a fast subset as default feedback, then run broader tests at appropriate milestones. Slow tests with high value must still be scheduled and have an owner.

A flaky test must be treated as a pipeline quality defect. Do not mask it with infinite retries or ignored results. Record frequency, reproduction conditions, owner, and remediation deadline; if temporarily quarantined, document the rationale and risk controls.

## 11. Quality criteria and tracking metrics

Metrics should inform improvement decisions rather than become numeric targets. You can track:

- Feedback time of test groups and pipeline wait times.
- Test stability rate, flake occurrences, and resolution time.
- Defects caught at each test level versus defects escaping to production.
- Critical risks having appropriate tests and evidence.
- Time from defect detection to root cause and fix.
- Application startup time, error rate, latency, and resource utilization post-deployment.
- Migration and deployment success rates alongside rollback counts.

Do not use code coverage alone to judge quality. High coverage does not prove assertions are meaningful, boundary data was tested, or external integrations work properly. Combine coverage with risk analysis, mutation testing where appropriate, test reviews, and real defect data.

Release criteria should state required tests, severity of open defects, migration status, operational metrics, and who holds authority to accept risk. If evidence is missing for a critical flow, the status should be insufficient to evaluate rather than automatically treated as passing.

## 12. Example strategy for an order management application

Suppose a monolithic Spring Boot application contains `customer`, `order`, `inventory`, and `payment` modules. Customers place orders; the system checks inventory, calculates totals, records the order, and initiates payment.

**Key risks:** wrong order total, inventory deducted twice, order marked paid when gateway times out, or partial data writes.

**Test selections:**

1. Unit tests for pricing rules, discounts, order states, and reservation conditions.
2. Service tests for order creation orchestration, verifying error handling from `inventory` and `payment`.
3. Slice tests for controllers, validation, JSON mapping, and repositories.
4. Integration tests with a production-compatible database verifying transactions, unique constraints, locking, and migrations.
5. Stubbed payment gateway integration tests for success, decline, timeout, and invalid responses.
6. A few end-to-end tests through the real API verifying order creation, state retrieval, and access permissions.
7. Architecture tests preventing the `order` module from directly accessing internal repositories of `payment` or `inventory`.
8. Load tests on the order creation flow checking connection pool, query, and latency metrics.

**Release gates:** unit and architecture tests must pass on pull requests; critical integration tests must pass on the main pipeline; migration and end-to-end tests run pre-release; smoke tests and metrics are verified post-deployment. If a payment timeout yields an indeterminate state, the team must verify reconciliation and idempotency mechanisms before continuing rollout.

This example shows the strategy does not need to test every path through a massive end-to-end test. Each risk is verified at the appropriate level, while a small set of integrated flows confirm the modules still collaborate properly as a complete application.

## 13. Common pitfalls

- **Using `@SpringBootTest` for every test:** slows the suite down and obscures root causes. Select unit, slice, or integration tests based on risk.
- **Mocking all neighboring modules:** hides contract breaks between modules. Add integration tests for key public interfaces.
- **Using only H2 when production uses another database:** misses SQL dialects, data types, locking, and migration differences. Test against a production-compatible database.
- **Assuming test rollback covers all transactions:** HTTP, async, or real commit tests may run outside the test transaction. Design cleanup and assertions at the true boundary.
- **Testing migrations on an empty schema:** misses legacy data defects. Use representative data and the previous schema version.
- **Skipping dependency rule checks:** internal packages get cross-accessed and modules gradually become tightly coupled. Use architecture tests for core rules.
- **Sharing mutable data or static state:** causes order-dependent tests that fail in parallel runs. Isolate data and state.
- **Checking only HTTP status:** misses wrong data, authorization flaws, and side effects. Assert both business outcomes and persisted state.
- **Ignoring background processing:** requests return success while subsequent jobs or events fail. Verify asynchronous outcomes with timeouts and evidence.
- **Using coverage as the sole metric:** executed lines do not reflect risk protection. Evaluate assertions and gaps against business flows.

## 14. Strategy design checklist

- Mapped modules, entry points, dependencies, transactions, and external integrations.
- Identified critical risks by business flow and change scope.
- Each risk type has an appropriate test level and required evidence.
- Domain rules are verified quickly via unit tests.
- Key module boundaries and dependency rules are protected by architecture tests.
- Persistence, transactions, and migrations are tested against a production-compatible database.
- Spring context and environment configuration are verified to the necessary degree.
- External integrations have tests for success, timeout, errors, and safe retries.
- Jobs, events, and asynchronous processing are tested for safe repeatability and final state.
- Data, containers, profiles, and test state are isolated for repeatable execution.
- CI/CD includes fast tests for pull requests and broader tests at release milestones.
- Go/no-go criteria, operational metrics, and risk acceptors are clearly defined.

The testing strategy for a monolithic Spring Boot application should reflect its module structure, transactions, and single-unit deployment model. When each risk is verified at the appropriate level, architectural boundaries are protected, and evidence is tied to release decisions, teams can sustain development velocity while maintaining control over whole-application quality.
