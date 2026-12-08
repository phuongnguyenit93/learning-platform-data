# Integration Testing

In a system using a Domain-Specific Language (DSL), components rarely operate in isolation. The parser produces syntax for the semantic analyzer; the semantic analyzer resolves types and references; the compiler or generator emits artifacts; the runtime executes artifacts; APIs, databases, plugins, and external systems supply data or services. An individual component may pass unit tests while the overall flow still fails due to contract mismatches between two components, misconfigured environments, or generated artifacts incompatible with the runtime.

**Integration testing** verifies that multiple components work together properly when wired through real or near-real interfaces and environments. For DSLs, integration testing can span paths from source text to execution results, from API declarations to HTTP endpoints, from schemas to databases, or from plugin manifests to host-invoked extensions.

The goal is to uncover bugs at boundaries: whether data passed between layers matches expected formats, dependencies resolve accurately, transactions preserve invariants, generated code compiles and runs, events are published and processed properly, and errors from dependent systems translate into appropriate outcomes. A strong integration test suite provides evidence that components genuinely collaborate per published contracts.

## 1. What Is Integration Testing?

Unit tests typically inspect a function or small unit in isolation. Integration tests inspect interactions across two or more components sharing concrete contracts.

Example in a DSL compiler:

1. Read the DSL file.
2. Parse into a syntax tree.
3. Resolve symbols and types.
4. Build an intermediate representation.
5. Generate Java source.
6. Compile the source.
7. Load the artifact into the runtime.
8. Execute and verify results.

A test invoking only the parser and checking the AST is a unit or component test. A test running from DSL source through the generator, compiler, and runtime exercises multiple boundaries and is an integration test.

Another example: an API DSL generates an endpoint for `CreateOrder`. An integration test starts an HTTP server, sends a JSON request, validates input, invokes the service, writes to a database, and checks both the response and persisted state.

Integration tests do not necessarily connect to every production system. Their purpose is verifying key contracts with an appropriate level of realism. Some dependencies can use real databases inside containers; external services may use test servers or contract stubs.

## 2. Why Do DSLs Need Integration Testing?

DSLs typically span multiple layers and often emit code or configurations consumed by other systems. Faults may not reside inside a single function, surfacing only when layers combine.

Examples:

- The parser accepts syntax, yet the AST builder drops annotations.
- The type checker resolves symbols properly, yet the generator uses wrongly normalized names.
- The generator produces syntactically valid Java source that lacks runtime dependencies.
- The schema generator produces OpenAPI differing from HTTP handler behavior.
- A plugin registers cleanly, yet the host passes an incompatible context version.
- Migration SQL runs on an empty database yet fails when upgrading real data.
- An event publisher emits payloads whose fields differ from consumer schemas.
- Caches return stale artifacts after a DSL dependency changes.

Integration testing detects:
- Contract mismatches.
- Incorrect configuration and wiring.
- Faulty dependency resolution.
- Incompatible serialization/deserialization.
- Transaction and persistence issues.
- Lifecycle and ordering bugs.
- Discrepancies between generated artifacts and runtimes.
- Bugs in retries, timeouts, cancellations, and resource cleanup.
- Differences across local, CI, and production environments.

## 3. Integration Boundaries in a DSL System

Before writing tests, identify high-risk boundaries.

~~~mermaid
flowchart TD
    A[DSL source] --> B[Parser]
    B --> C[Semantic analyzer]
    C --> D[Intermediate representation]
    D --> E[Generator]
    E --> F[Build and package]
    F --> G[Runtime]
    G --> H[API and application services]
    H --> I[Database and external systems]
    E --> J[Generated metadata]
    J --> K[IDE and tooling]
~~~

Common boundaries:

| Boundary | What to verify |
|---|---|
| Source -> Parser | Encoding, syntax, source locations |
| Parser -> Semantic analyzer | AST shape, node identity, annotations |
| Analyzer -> Generator | Types, symbols, dependency metadata |
| Generator -> Build | Output paths, source sets, resource registration |
| Build -> Runtime | Dependencies and version compatibility |
| DSL API -> HTTP framework | Routes, binding, validation, error mapping |
| Domain model -> Database | Mapping, schemas, transactions, and constraints |
| Plugin -> Host | Extension contracts, lifecycle, and permissions |
| Event producer -> Consumer | Schemas, ordering, delivery, and idempotency |
| CLI -> Deployment provider | Credentials, targets, results, and audits |

You do not need one monolithic test for everything. Write focused tests per boundary plus select representative end-to-end flows.

## 4. Distinguishing Unit, Component, Integration, and End-to-End Tests

Each test level has a distinct scope:

| Test type | Scope | Dependencies |
|---|---|---|
| Unit test | Small function or class | Typically fakes/mocks |
| Component test | Single component with its interface | May use real local dependencies |
| Integration test | Multiple wired components | Mix of real infrastructure or test implementations |
| End-to-end test | Business flow across a nearly complete system | Multiple real services in a test environment |
| Contract test | One side verifying contract compliance | Provider or consumer tested separately |

Examples:
- Unit test checks an expression evaluation function.
- Component test checks the parser and AST factory.
- Integration test checks the parser, analyzer, and generator.
- End-to-end test sends a request via API, writes to the database, and reads results.
- Contract test verifies OpenAPI client and server agree on requests/responses.

These test levels complement one another. Integration tests do not replace unit tests because wide tests make fault localization harder. Unit tests do not replace integration tests because mocks can hide contract mismatches.

## 5. Choosing Integration Test Scope

An integration test should have a clear objective. Examples:

- DSL source parses and resolves across module imports.
- Generated Java code compiles against the current runtime API.
- Generated endpoints handle valid requests and validation errors.
- Repositories save and reload aggregates with accurate semantics.
- Plugins are discovered, loaded, registered, and invoked.
- Events are published, serialized, consumed, and deduplicated.
- Build tasks recognize generated sources as valid inputs.

Select scope based on boundary risk, change frequency, and failure impact. A test does not need to boot the full application if it only needs to verify generator output and compiler integration.

## 6. Designing Test Fixtures for DSLs

Test fixtures are sources, models, configurations, or data prepared to set up tests.

Example layout:

~~~text
src/test/resources/integration/
  parser/
    valid-imports.dsl
    invalid-reference.dsl
  generation/
    order-model.dsl
    expected/
      Order.java
      OrderRepository.java
  api/
    create-order.dsl
    requests/
      valid-order.json
      invalid-order.json
  database/
    schema.dsl
    migrations/
      V1__initial.sql
  plugins/
    sample-plugin/
      plugin.yml
~~~

Fixtures must be:
- Small and focused on a single behavior.
- Descriptively named.
- Easy to read and update.
- Independent of local machine absolute paths.
- Free of real credentials or sensitive data.
- Paired with clear expected results or assertions.
- Versioned alongside tests so changes get reviewed.

Avoid one giant fixture covering all tests. When one fixture mixes numerous features, failures become hard to pinpoint and small edits break unrelated tests.

## 7. Test Harnesses and Integration Environments

A test harness prepares required components, runs tests, and cleans up resources. It can:
- Start the application or an embedded server.
- Provision isolated databases/schemas.
- Load DSL sources and plugins.
- Configure clocks, locales, and environments.
- Supply test credentials.
- Capture logs and artifacts on failure.
- Stop processes and clean resources post-test.

A Java harness can use JUnit extensions or fixture objects:

~~~java
final class DslIntegrationEnvironment implements AutoCloseable {
    private final TestDatabase database;
    private final DslRuntime runtime;
    private final HttpTestServer server;

    DslIntegrationEnvironment() {
        database = TestDatabase.start();
        runtime = DslRuntime.create(database.connectionInfo());
        server = HttpTestServer.start(runtime);
    }

    URI baseUri() {
        return server.baseUri();
    }

    @Override
    public void close() {
        server.close();
        runtime.close();
        database.close();
    }
}
~~~

This is a conceptual example. Implementations should ensure cleanup runs even if constructors or tests fail midway. Resources should close in reverse initialization order.

## 8. Testing the Path from DSL Source to Runtime

A critical flow verifies that DSL source yields expected runtime behavior.

DSL example:

~~~text
entity Order {
    id: UUID
    quantity: Integer
    unitPrice: Decimal
}

rule "order.total" {
    when order.quantity > 0
    then order.total = order.quantity * order.unitPrice
}
~~~

An integration test can:
1. Load the source fixture.
2. Parse and inspect diagnostics.
3. Resolve entities and rules.
4. Compile or generate runtime representations.
5. Load artifacts into the runtime.
6. Construct input models.
7. Execute the rule.
8. Assert `total` and execution trace.

Java example:

~~~java
@Test
void generatedRuleCalculatesOrderTotal() {
    DslProgram program = compiler.compile(
        readFixture("order-total.dsl")
    );

    Order order = new Order(
        UUID.randomUUID(),
        3,
        new BigDecimal("12.50")
    );

    DecisionResult result = runtime.evaluate(
        program,
        "order.total",
        order
    );

    assertEquals(
        new BigDecimal("37.50"),
        order.total()
    );
    assertTrue(result.success());
}
~~~

This test verifies contracts across the parser, compiler, runtime, and domain objects. On failure, log the phase and diagnostics to pinpoint where it broke.

## 9. Testing Parser and Semantic Analyzer Together

The parser may construct a structurally sound AST while the semantic analyzer misinterprets imports, scopes, or types.

An integration test can span multiple files:

~~~text
module catalog {
    entity Product {
        id: UUID
        price: Money
    }
}

module order {
    import catalog.Product

    entity OrderLine {
        product: Product
        quantity: Integer
    }
}
~~~

Tests must verify:
- Imports resolve to the exact target module.
- `Product` references use the right symbol identity.
- Types of `product` fields are resolved accurately.
- Source locations of errors are preserved.
- Circular imports are detected per policy.
- Caches/indexes do not serve symbols from older revisions.

Include tests for both success and failure paths. For example, point an import to a non-existent module and confirm diagnostics carry appropriate codes, source spans, and messages.

## 10. Testing Generators and Build Integration

Generators must do more than emit text. Outputs must be recognized by the build system and consumable by compilers/runtimes.

A flow:
1. Load the DSL model.
2. Run the generator into a temporary output directory.
3. Inspect the artifact manifest.
4. Register generated sources/resources with the build model.
5. Compile generated sources.
6. Run tests or runtime smoke tests.
7. Verify checksums/provenance if required by contract.

Example:

~~~java
@Test
void generatedJavaCompilesAgainstRuntimeApi() {
    GenerationResult generated =
        generator.generate(loadModel("customer.dsl"));

    assertTrue(generated.success());
    assertTrue(Files.exists(generated.source("Customer.java")));

    CompilationResult compilation =
        javaCompiler.compile(
            generated.sourceFiles(),
            runtimeClasspath()
        );

    assertTrue(compilation.success(), compilation.diagnostics());
}
~~~

This test catches errors that pure text snapshots miss, such as missing imports, incompatible types, or wrong method signatures.

## 11. Golden Files and Snapshot Tests

Golden tests compare current outputs against expected files. They are useful for generated sources, schemas, manifests, and documentation.

Example:
- Input: DSL model.
- Actual: OpenAPI document.
- Expected: `openapi.expected.yml`.

On mismatch, tests report diffs. Golden files should be updated deliberately after reviewing changes.

Avoid asserting raw file strings when outputs include unstable metadata such as timestamps or absolute paths. Normalize non-essential metadata or parse outputs into structures for semantic comparison.

Golden tests show when outputs change; they do not prove outputs work. Combine with compile tests, schema validation, or runtime tests.

## 12. Testing APIs Generated from DSLs

An API DSL may generate routes, request models, response models, and validation logic. Integration tests should boot a real HTTP server inside the test process and send requests over transport.

Example:

~~~java
@Test
void createOrderEndpointPersistsOrder() {
    HttpResponse<String> response = client.send(
        HttpRequest.newBuilder(baseUri.resolve("/orders"))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString("""
                {
                  "customerId": "00000000-0000-0000-0000-000000000001",
                  "items": [
                    {"productId": "00000000-0000-0000-0000-000000000002",
                     "quantity": 2}
                  ]
                }
                """))
            .build(),
        HttpResponse.BodyHandlers.ofString()
    );

    assertEquals(201, response.statusCode());
    assertEquals(1, orderRepository.count());
}
~~~

This test verifies route mapping, JSON binding, validation, service wiring, persistence, and response mapping. It should use an isolated test database and never call production services.

Also test invalid requests:
- Missing required fields.
- Wrong types.
- Unknown fields per policy.
- Collections exceeding `maxItems`.
- Non-existent resources.
- Callers lacking permissions.
- Database conflicts.

## 13. Testing Serialization and Schema Compatibility

DSLs may emit JSON Schema, OpenAPI, or message schemas. Verify serializers and deserializers share the same semantics.

Important cases:
- Required vs. optional.
- Nullable.
- Default values.
- Enum values.
- Decimal precision.
- Date/time and timezones.
- Nested objects.
- Unknown fields.
- Version discriminators.
- Polymorphic payloads.

A test can:
1. Generate the schema from DSL.
2. Validate valid fixtures against the schema.
3. Validate invalid fixtures and check errors.
4. Serialize runtime objects.
5. Deserialize back.
6. Compare object semantics.

Do not merely check that the schema file exists. The schema must be accepted by independent parsers/validators and match the runtime contract.

## 14. Testing Database Integration

If the DSL describes entities, queries, migrations, or repositories, database integration tests verify real mappings and semantics.

Common concerns:
- Column type mapping.
- Nullability.
- Primary/foreign keys.
- Unique/check constraints.
- Decimal precision.
- Date/time timezones.
- Indexes and query plans.
- Transaction rollbacks.
- Locking and concurrent updates.
- Migrations from older schemas.

Use real databases in containers to avoid discrepancies between embedded databases and production engines. If using in-memory databases, understand unsupported features clearly.

Tests should create isolated databases/schemas or namespaces. Never share developer or production databases.

## 15. Migration Integration Tests

Migrations must test both fresh databases and databases containing existing data.

Two fundamental flows:

**Fresh install**
1. Create an empty database.
2. Run all migrations.
3. Inspect the resulting schema.
4. Seed data.
5. Run repository or query tests.

**Upgrade**
1. Create the schema at an older version.
2. Seed representative data.
3. Run subsequent migrations.
4. Inspect post-migration schema and data.
5. Test rollback or recovery if supported by the system.

Example verification:

~~~sql
SELECT version
FROM schema_migrations
ORDER BY version;
~~~

Migration tests must confirm existing data is neither lost nor mis-transformed. Checking only that migration commands exit with code 0 is insufficient.

## 16. Transactions and Concurrency

Integration tests may need to verify multiple operations within transactions:

- Creating parent and child records in the same transaction.
- Rollback when one step fails.
- Unique constraints under two concurrent requests.
- Optimistic locking when two clients update the same resource.
- Isolation levels and visibility.
- Command idempotency.

For instance, two requests attempt to create the same username. Both may pass "username does not exist yet" validation if checks happen before insert. Database unique constraints must guarantee only one request succeeds.

Concurrency tests should synchronize via thread barriers rather than relying on sleeps to guess timing. Outcomes should be checked via invariants regardless of which thread wins.

## 17. Testing Plugin Integration

Plugin systems span multiple boundaries: manifests, discovery, dependency resolvers, classloader/module layers, lifecycles, and extension registries.

An integration test can:
1. Place plugin packages into a test repository.
2. Initialize the host plugin manager.
3. Discover manifests.
4. Resolve dependencies and compatibility.
5. Load plugins.
6. Invoke extension points.
7. Verify results.
8. Disable plugins.
9. Confirm extensions unregister and resources are released.

Include both valid and faulty plugin fixtures:
- Manifest missing fields.
- Incompatible versions.
- Dependency conflicts.
- Duplicate extension IDs.
- `Initialize` throwing exceptions.
- Stop timeouts.
- Extensions returning invalid outputs.

Do not test the registry alone while skipping discovery and lifecycle if the goal is ensuring plugins actually install and work.

## 18. Testing Event-Driven Integration

DSLs may generate event schemas or message-handling workflows. Integration tests should verify:
- Events serialize properly.
- Producers send to the right topics/queues.
- Consumers receive and deserialize messages.
- Schema versions are compatible.
- Ordering or partition keys are accurate.
- Retry and dead-letter behaviors work.
- Duplicate deliveries are handled.
- Idempotency preserves invariants.
- Correlation IDs propagate across services.

With real brokers in containers, tests verify actual protocol and serialization. For faster tests, embedded brokers or test servers suffice when contracts under test do not depend on broker-specific quirks.

Never assume messages are delivered only once. Many systems provide at-least-once delivery; consumers must be idempotent or deduplicate by event ID.

## 19. Testing External Services and Test Doubles

Not every dependency should be called live in every test. Options:

- **Fake:** lightweight implementation with test-appropriate behavior.
- **Stub:** returns preconfigured responses.
- **Mock:** verifies interactions or specific calls.
- **Simulator:** models protocols/state machines.
- **Sandbox service:** test environment provided by a vendor.
- **Real dependency:** actual service in a controlled test environment.

Choose based on the question being answered. To verify HTTP serialization, a local test server beats mocking methods. To verify payment provider behavior, sandboxes help, though they still do not replace contract tests.

Test doubles can mask protocol mismatches. Maintain periodic contract or sandbox tests against real dependencies.

## 20. Contract Testing Between Consumers and Providers

Contract testing verifies that both sides agree on an interface. Consumers specify expected requests/responses or message schemas; providers run tests confirming compliance.

In a DSL:
- DSL API generator emits an OpenAPI contract.
- Client generator consumes that contract.
- Server implementation must satisfy the schema.
- Consumer contract tests send requests and inspect responses.
- Provider verification runs the same contract against the server.

Contracts should specify:
- Methods/paths/topics.
- Request shapes.
- Required/optional/nullability.
- Status codes or event outcomes.
- Response schemas.
- Error models.
- Headers and versioning.
- Critical behaviors such as idempotency.

Contract tests reduce cross-team integration drift, though they do not prove full business workflows are correct.

## 21. Testing Security Integration

Security typically depends on multiple layers working together. Tests must verify:
- Authentication filters propagate identities properly.
- Authorization policies are enforced per resource.
- Tenant isolation.
- Generated endpoints do not bypass validation.
- SQL queries use parameter binding.
- Secrets are fetched from providers.
- Plugins only exercise granted capabilities.
- Audit events are recorded for sensitive operations.
- File uploads block path traversal.
- Error responses do not leak internal details.

Tenant test example:
1. Create a user in tenant A and a resource in tenant B.
2. Send a request from user A referencing resource B.
3. Confirm the request is rejected per policy.
4. Confirm tenant B data is not returned.
5. Confirm no unintended side effects occurred.

Security tests should inspect both responses and post-request system state.

## 22. Testing Error Mapping and Failure Propagation

Components may throw internal exceptions. Integration layers must translate them into stable error models.

Examples:
- Parse error -> `400` with source location.
- Validation error -> `400` or `422` per API convention.
- Authorization error -> `403` or `404` per policy.
- Optimistic lock conflict -> `409`.
- Dependency unavailable -> `503` or retryable failure.
- Internal bug -> `500` with correlation ID, without exposing stack traces.

Integration tests should trigger real faults at each boundary and verify:
- Status/result.
- Error codes.
- No sensitive data leaks.
- Transaction rollbacks.
- Resource cleanup.
- Retry vs. no-retry per policy.
- Diagnostics attached to the right request/task.

Avoid asserting only exception types when API consumers receive HTTP responses or event outcomes.

## 23. Determinism: Clocks, Randomness, and External Facts

Integration tests turn flaky if tied to wall-clock time, randomness, or mutable external data.

Dependencies to inject:
- Clocks.
- Random seeds.
- Locales.
- Timezones.
- Feature flags.
- Exchange rates or reference data.
- External API responses.
- Environment configurations.

Java example:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2027-01-10T10:00:00Z"),
    ZoneOffset.UTC
);

ApplicationContext context =
    TestApplication.create(fixedClock);
~~~

For DSLs featuring `now()`, provide a way to pass evaluation time so exact moments can be tested. Testing boundaries right before, at, and after effective dates helps catch timezone and daylight saving bugs.

## 24. Test Data and Data Isolation

Test data must remain isolated across tests and reproducible.

Strategies:
- Create dedicated test databases/schemas.
- Roll back transactions after each test when appropriate.
- Seed fixtures via builders or factories.
- Use controlled randomized IDs.
- Isolate namespaces per test run.
- Clean up resources in `finally`/`close`.
- Avoid execution-order dependencies.
- Never use shared mutable singletons for test data.

Transaction rollbacks are convenient yet do not cover external side effects like message publishing, external HTTP calls, or sequences. Those require explicit cleanup or dedicated test resources.

Parallel tests need separate databases/schemas or tenants to avoid overwriting each other's data.

## 25. Testing Asynchronous Workflows

A DSL workflow may trigger background jobs or async events. Tests should not sleep for fixed durations and assume completion.

Alternatives:
- Awaitility or bounded polling.
- Completion futures.
- Test event listeners.
- Queue inspection.
- Correlation IDs.
- Barriers/latches.
- Deterministic test schedulers.

Example:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertEquals(
            WorkflowState.COMPLETED,
            workflowRepository.state(workflowId)
        )
    );
~~~

Timeouts must be short enough for fast failure yet long enough for CI environments. On timeout, logs should include the workflow ID, current state, and last event for diagnosis.

## 26. Testing Build and Deployment Integration

Build/deployment DSLs may generate tasks, artifacts, and rollout plans. Integration tests should verify:
- Task graphs have accurate dependencies.
- Generated sources/resources are picked up by the build system.
- Artifacts are packaged properly.
- Manifests include versions and checksums.
- Deployment providers receive the right targets.
- Dry-runs produce no side effects.
- Approval gates are enforced.
- Post-deploy health checks run.
- Failures trigger rollback/compensation per policy.

Tests do not have to deploy to production. Local containers, mock deployment endpoints, or staging sandboxes work—provided tests use the same artifact formats and provider contracts as production.

## 27. Testcontainers and Ephemeral Infrastructure

Testcontainers is a common way to run dependencies like PostgreSQL, Redis, Kafka, or other services in containers during tests. The benefit is behavior far closer to production than in-memory substitutes.

Conceptual example:

~~~java
@Testcontainers
class OrderRepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @Test
    void storesOrderWithDatabaseConstraints() {
        // Configure datasource using container connection details.
        // Apply migrations and exercise repository.
    }
}
~~~

Pin image versions rather than using floating tags to ensure reproducible results. Tests must wait for readiness, run migrations, and tear down containers after the suite.

Containers are not always suitable: startup adds overhead, CI might restrict Docker, and spinning up too many containers slows pipelines. Shared test services can serve some suites if data and versions remain isolated.

## 28. Running Integration Tests in CI

A CI pipeline can be layered as:

1. Compilation and static checks.
2. Unit tests.
3. Component tests.
4. Module-level integration tests.
5. Contract tests.
6. End-to-end smoke tests.
7. Security or migration tests.
8. Artifact packaging and test report publishing.

Integration tests should run in controlled environments:
- Pinned toolchain versions.
- Pinned dependency images/versions.
- Fixed locales/timezones.
- Explicitly declared environment variables.
- Test secrets separated from production.
- Restricted network access.
- Retained test reports and logs.
- Cleanup always executed even when jobs fail.

Heavy integration suites can run nightly or pre-release, while tests covering critical boundaries should run in pull request pipelines within reasonable time limits.

## 29. Parallel Test Execution

Running tests in parallel cuts execution time but can introduce conflicts:
- Port collisions.
- Shared database/schema.
- Shared output files.
- Shared plugin registry.
- Mutated shared caches.
- Static singletons.
- External service rate limits.

Mitigations:
- Dynamic ports.
- Isolated databases/schemas.
- Dedicated temporary directories.
- Test-specific namespaces.
- Immutable fixtures.
- Zero shared mutable state.
- Resource locks for exclusive tests.
- Bounded concurrency for fragile dependencies.

If tests pass only sequentially, that signals state leakage or missing isolation.

## 30. The Test Pyramid and Test Portfolio

A balanced strategy distributes tests across layers:

~~~mermaid
flowchart TD
    A[Many unit tests] --> B[Component tests]
    B --> C[Focused integration tests]
    C --> D[Few end-to-end tests]
~~~

Unit tests are fast and cheap, so they form the largest share. Integration tests are fewer yet cover critical contracts and boundaries. End-to-end tests are fewest because broad environments are slower, flakier, and harder to diagnose.

Never apply rigid ratios blindly across projects. A DSL generator may need heavy compile integration testing; an API service may need heavy database integration testing. The portfolio should match architectural risk.

## 31. Avoiding Flaky Integration Tests

Flaky tests give inconsistent outcomes without code changes. Common causes:
- Relying on fixed sleeps.
- Race conditions.
- Test ordering dependencies.
- Shared state.
- Hardcoded ports.
- System clocks/timezones.
- Unstable networks.
- Mutating external data.
- Retries hiding real bugs.
- Incomplete cleanup.

Remedies:
- Use synchronization primitives.
- Inject clocks and random seeds.
- Provision isolated data.
- Poll conditions with timeouts.
- Pin dependencies.
- Collect logs on failure.
- Never blindly retry failing tests.
- Run tests standalone and in parallel to expose shared state.
- Distinguish infrastructure failures from product failures.

A flaky test must not be marked green simply because a retry passed. Find the root cause and preserve first-failure diagnostics.

## 32. Observability and Diagnostics on Test Failure

When integration tests fail, capture enough context to locate the failing boundary:

- Test name and scenario.
- Correlation/request ID.
- DSL file and source span.
- Plugin ID/version.
- Generated artifact paths.
- Database migration version.
- Event/message IDs.
- Service endpoints and response statuses.
- Component logs.
- Timings and retry counts.
- Environment/tool versions.

Never log credentials, access tokens, or sensitive personal data. Log hashes or synthetic IDs to correlate events.

Test harnesses should archive failure artifacts—such as generated source, compiler diagnostics, server logs, and database schema snapshots—to aid post-CI debugging.

## 33. Testing Cross-Version Compatibility

DSL compilers, generators, runtimes, plugins, and schemas may be released independently. Integration tests should verify supported version combinations.

Example matrix:

| DSL compiler | Runtime | Plugin | Expected outcome |
|---|---|---|---|
| 3.2 | 5.1 | 2.4 | Supported |
| 3.2 | 5.0 | 2.4 | Supported if allowed by contract |
| 3.2 | 4.0 | 2.4 | Rejected if runtime API is too old |
| 4.0 | 5.1 | 2.4 | Rejected if plugin lacks DSL 4 support |

You do not need to test every conceivable permutation. Choose version boundaries, latest supported versions, and key incompatible combinations.

Tests must confirm the resolver rejects incompatible combinations early with clear diagnostics instead of failing late with class-loading or runtime errors.

## 34. Testing Backward Compatibility and Migration

When DSL schemas or generated artifacts change, verify:
- Old sources still parse.
- Migrations preserve semantics.
- Existing consumers can use generated APIs.
- Database migrations preserve existing data.
- Adapters support legacy plugin APIs.
- Event consumers can read legacy schemas.

Migration tests should preserve fixtures from prior versions, run migrations, and compare semantic outcomes. Do not compare text verbatim when formatters or canonicalization alter formatting without changing meaning.

If a construct cannot migrate automatically, tests must confirm clear guiding diagnostics instead of silently skipping it.

## 35. Testing Performance at Integration Boundaries

Integration tests verify more than functional behavior. Certain boundaries require performance checks:
- Parsing and resolving large workspaces.
- Generators handling many entities.
- API endpoints querying deep relationships.
- Batch event processing.
- Plugin initialization.
- Large payload serialization.
- Database migrations over populated tables.

Performance integration tests need stable workloads, warm-up, and sensible thresholds. Avoid tight thresholds on shared CI where hardware noise triggers false failures.

Track p50/p95 trends, throughput, memory, and cache hit rates rather than relying on a single raw timing number.

## 36. Java Example: End-to-End DSL Integration Test

A test can compile a DSL fixture, boot the runtime, and verify the API:

~~~java
@Test
void dslDefinitionProducesWorkingHttpEndpoint() throws Exception {
    DslProgram program = compiler.compile(
        readFixture("orders-api.dsl")
    );

    try (ApplicationRuntime runtime =
             ApplicationRuntime.start(program, testConfiguration())) {

        HttpResponse<String> response = httpClient.send(
            HttpRequest.newBuilder(
                runtime.baseUri().resolve("/orders")
            )
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(validOrderJson()))
            .build(),
            HttpResponse.BodyHandlers.ofString()
        );

        assertEquals(201, response.statusCode());

        JsonObject body = JsonParser.parseString(
            response.body()
        ).getAsJsonObject();

        String orderId = body.get("id").getAsString();

        assertTrue(runtime.orderRepository().exists(orderId));
    }
}
~~~

This test traverses the compiler, generated endpoint, HTTP server, request binding, application service, and persistence. Supplement with invalid request tests to verify validation errors and confirm the database remains unchanged.

## 37. Workflow for Building Integration Tests

A practical workflow:

1. **Identify boundaries:** choose components and contracts to verify.
2. **Specify scenarios:** describe inputs, actions, and observable outcomes.
3. **Choose realism level:** real dependencies, containers, sandboxes, or test doubles.
4. **Create fixtures:** small DSL sources, configs, data, and expected outputs.
5. **Build harnesses:** start services, databases, plugins, or runtimes.
6. **Isolate state:** dedicated workspaces, databases, ports, and resources.
7. **Exercise public boundaries:** invoke APIs/interfaces like real consumers.
8. **Assert outputs and side effects:** responses, database state, events, artifacts, and diagnostics.
9. **Test failure paths:** timeouts, conflicts, invalid inputs, and dependency outages.
10. **Clean up:** release processes, containers, listeners, files, and data.
11. **Collect diagnostics:** retain logs and artifacts on failure.
12. **Integrate into CI:** run appropriate suites on PRs, nightlies, or release gates.
13. **Monitor flakiness and duration:** diagnose unstable tests.
14. **Maintain versioned contract fixtures:** protect long-term compatibility.

## 38. Design Principles

- **Test risky boundaries:** prioritize where data or control flow crosses components.
- **Use public interfaces:** tests should interact like real consumers.
- **Keep fixtures small:** one scenario should clarify one primary behavior.
- **Choose realistic-enough dependencies:** real databases or brokers when behavior relies on implementation specifics.
- **Avoid over-mocking:** mocks do not prove real protocols or wiring work.
- **Test generated artifacts with compilers/runtimes:** well-formatted text alone is not enough.
- **Verify both responses and side effects:** especially for databases, events, and deployments.
- **Isolate data and resources:** tests must run safely standalone and in parallel.
- **Inject clocks and external facts:** minimize timing and environment dependencies.
- **Test failure paths:** dependency errors, transactions, retries, and cleanup are part of the contract.
- **Keep tests deterministic:** avoid sleeps, shared state, and unpinned external data.
- **Use cross-team contract tests:** catch consumer/provider drift.
- **Test version boundaries:** verify combinations of compiler, runtime, plugins, and schemas.
- **Capture failure diagnostics:** pinpoint the exact failing boundary.
- **Schedule CI integration suites selectively:** balance confidence against feedback time.
- **Combine test levels:** unit, component, integration, and end-to-end tests complement each other.

Integration testing proves that DSL components cooperate accurately across the contracts actually relied upon by users and dependent systems. When tests cross real boundaries, use controlled fixtures, isolate databases and external resources, validate generated artifacts inside the runtime, test both success and failure paths, and capture clear diagnostics, teams catch wiring, compatibility, persistence, and lifecycle bugs before they reach production.
