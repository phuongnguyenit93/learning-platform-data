# Test scope boundaries

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events connect modules through event contracts and help keep business boundaries clear. When testing, the scope needs to be broad enough to prove contracts and communication flows work, yet narrow enough to pinpoint failures quickly. A test that boots the entire application for every case is often slow and tightly coupled to infrastructure; a unit test that mocks every collaborator can miss wiring, transaction, or listener configuration errors.

**Test scope boundaries** are the decisions about which components run for real, which are replaced by test doubles, and which boundary is verified by a given test. Scope should follow from the behavior to prove and the risk to control. With Spring Modulith, you can test a class or use case, an adapter, an application module, architectural relationships between modules, or an end-to-end integration flow. Not every test needs to start the whole application or a real broker.

## 1. Start from the behavior and boundary to protect

Before picking an annotation or test framework, describe what the test needs to prove. For example:

- When an Order is confirmed, the Order module publishes OrderConfirmed with fields matching the contract.
- A listener in Inventory receives the event and requests stock reservation.
- The listener runs only after the event-publishing transaction commits.
- The Event Publication Registry records the publication and reflects its completion state.
- The Order module does not access Inventory's internal repository.
- The RabbitMQ adapter routes messages to the right destination and handles errors according to policy.
- Redelivering an event does not execute the business side effect twice.

Each behavior has a different natural boundary. Calculation rules can be tested with unit tests; Spring listener registration needs a test with a Spring context; verifying that a transaction commits before the listener runs needs an integration test; verifying broker message delivery needs a test with a broker or an environment with equivalent semantics.

Choose the smallest scope that can fully prove the behavior. If a test needs to check a domain rule, there is no need to start RabbitMQ. If a test needs to verify broker acknowledgement, a mock broker will not prove it.

## 2. Layers of test scope

Tests can be divided into the following layers:

| Scope | Real components | Purpose |
|---|---|---|
| Unit test | A single class or small group of classes | Rules, logic branches, and state transitions |
| Component test | A component with close collaborators | Local wiring, converters, serializers, or adapters |
| Module test | An application module and selected dependencies | Public contracts, services, repositories, and listeners in the module |
| Integration test | Multiple modules or external systems | Transactions, messaging, and cross-boundary coordination |
| Architecture test | Module model and dependencies | Module boundaries, dependency direction, and package access |
| End-to-end test | Whole application with required infrastructure | A few critical end-to-end business journeys |

These layers do not replace each other. Having many unit tests does not prove Spring wiring is correct; module tests do not prove production broker configuration is correct; a passing end-to-end test does not pinpoint small bugs as quickly as a narrowly scoped test.

A balanced test suite typically has many small tests, a moderate number of module/integration tests, and very few end-to-end tests. The exact ratio depends on the system; what matters is that each test has a clear reason for the scope it boots.

## 3. Unit tests: verifying pure logic in a small scope

Unit tests fit logic that can be verified without a Spring context, database, or broker. Examples include rules for choosing the next event, validating event metadata, saga state transitions, calculating reservation quantities, or making retry decisions.

~~~java
class OrderPolicyTests {

    private final OrderPolicy policy = new OrderPolicy();

    @Test
    void confirmedOrderCanPublishEvent() {
        Order order = Order.confirmed(
            new OrderId("ORD-100"),
            Money.of(250_000, "VND")
        );

        OrderConfirmed event = policy.toEvent(order);

        assertThat(event.orderId()).isEqualTo("ORD-100");
        assertThat(event.total()).isEqualTo(250_000);
        assertThat(event.currency()).isEqualTo("VND");
    }
}
~~~

This test only verifies business mapping. It does not prove the event was published by Spring, a listener was invoked, or a publication was stored in the registry. Those belong to different scopes.

Do not mock every object just to turn a unit test into an artificial interaction check. If logic can be verified through pure inputs and outputs, use real objects. Use mocks when you need to check a collaborator boundary or simulate failures that are awkward to produce otherwise.

## 4. Component tests: verifying a component with limited wiring

Component tests are useful when checking a collaborating group of classes without booting an entire module. Examples include a serializer with converters, a mapper, an adapter, or a service with a repository test double.

For event payloads, you can verify that the serializer produces JSON matching the schema, handles UTF-8 encoding, processes optional fields, and rejects oversized payloads. The test does not need a broker because the target is contract serialization.

For adapters, you can verify mapping from an application event to a message envelope, routing keys, headers, and exception translation. A real broker is only needed when behavior depends on protocol semantics, acknowledgement, redelivery, or queue topology.

Keep component tests close to the implementation they protect. If a test boots too many unrelated beans, a configuration error in another module can break the test even though the component under test did not change.

## 5. Module tests with Spring Modulith

Spring Modulith provides **@ApplicationModuleTest** to boot a test context aligned with an application module boundary. This is a useful scope when verifying a module's public behavior along with Spring components within the selected scope.

Example:

~~~java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.STANDALONE
)
class InventoryModuleTests {

    @Autowired
    InventoryApplicationService inventory;

    @Test
    void reservesAvailableQuantity() {
        ReservationResult result =
            inventory.reserve(new ReserveInventoryCommand(
                "ORD-100",
                "SKU-1",
                2
            ));

        assertThat(result.isReserved()).isTrue();
    }
}
~~~

Place the test in a package where Spring Modulith can recognize the module under test. Inside the test, prefer calling the public API or sending events via module contracts. Do not call private methods or internal repositories directly simply because the test can access them.

**@ApplicationModuleTest** provides bootstrap modes to control which modules are included in the context:

| Mode | Bootstrapped scope | When appropriate |
|---|---|---|
| **STANDALONE** | The module under test | The module can run with replaced dependencies or without other modules |
| **DIRECT_DEPENDENCIES** | The module under test and direct dependencies | Testing the module in its immediate dependency context |
| **ALL_DEPENDENCIES** | The module under test along with transitive dependencies | When behavior requires deeper dependent modules |

Choose the mode explicitly so readers understand the test scope. If the module needs an out-of-scope dependency, replace the external port or collaborator with a test double. Do not expand to all dependencies just to make a test pass without understanding what the test is actually verifying.

## 6. When to choose STANDALONE, DIRECT_DEPENDENCIES, or ALL_DEPENDENCIES?

**STANDALONE** is helpful when proving a module can be initialized and tested independently. Out-of-module dependencies can be supplied via mocks or test configurations. If a module cannot run because it must access internal implementations of another module, that may be a coupling signal worth reviewing.

**DIRECT_DEPENDENCIES** fits when a module uses the public API of one or a few other modules and direct coordination must be verified. This is often the practical scope for module tests with explicit dependencies.

**ALL_DEPENDENCIES** is necessary when behavior depends on a chain of modules and replacing transitive dependencies would lose the behavior being proved. However, a larger context increases startup time and makes tests sensitive to changes across many modules.

Do not pick the broadest mode out of habit. If a test needs module C solely because module B calls C, ask whether the test is verifying module A's contract or accidentally testing the entire implementation behind B. When the A–B contract is sufficient for the test, out-of-scope dependencies can be replaced by a test double.

## 7. Test the public API instead of internal details

Module tests should observe behavior through the public API, event contracts, or published ports. This helps tests survive internal implementation changes.

For example, when testing that Order publishes OrderConfirmed, invoke the order-confirmation use case and observe the published event. There is no need to call an internal publishConfirmedEvent method directly or assert the publisher's implementation class name.

If a test has to access a package-private repository in another module, that may indicate the module is crossing ownership boundaries. Revisit the API or event contract rather than widening visibility purely for test convenience.

Tests should not turn internal structure into an implicit contract. Assertions like "service A must call repository B exactly twice" are brittle when external behavior does not require it. Prioritize checking outcomes, state, and business-meaningful message contracts.

## 8. Test architectural boundaries separately from behavior

Spring Modulith can analyze module structure and verify dependencies between modules. Architecture checks answer "do modules depend in the right direction and on the right API?", whereas module tests answer "does the module behave correctly?".

Example dependency check:

~~~java
class ApplicationModulesTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules modules =
            ApplicationModules.of(Application.class);

        modules.verify();
    }
}
~~~

This is an architecture test; it does not need to boot the full Spring application context to execute use cases. It can catch dependency cycles or improper access against declared module rules.

Do not use architecture tests as a substitute for business tests. A module with valid dependencies can still publish the wrong event or mishandle transactions. Conversely, a passing end-to-end test does not prove package dependencies obey architectural boundaries.

## 9. Scope boundaries for application event listeners

A listener sits at the intersection of an event contract and module behavior. Test scope depends on what needs to be verified:

- Mapping an event to a command or use case: unit/component test.
- Listener registered by Spring and receiving the right event: module test.
- Listener processing after commit: transaction integration test.
- Asynchronous listener and publication retry: module/integration test with controlled waiting.
- Broker messages and consumer acknowledgement: adapter/broker integration test.

For internal listeners, tests can publish an application event through Spring's event publisher or the appropriate Spring Modulith API, then observe results at the receiving module's public API.

Do not invoke the listener method directly if the goal is to verify event routing or transaction phase. Calling it directly only tests method logic; it does not prove Spring registered the listener or runs it at the intended time.

If you only want to test processing logic, extract that logic into an application service and unit-test the service. Keep a few module tests to verify the listener connects events to the service properly.

## 10. Testing transactions and after-commit processing

An event listener may run after the event-publishing transaction commits. When a test needs to verify these semantics, it must control a real transaction and commit timing.

A common trap is marking the test method with **@Transactional** so the framework rolls back automatically at the end. If the listener only runs after commit, the test can finish before any commit occurs, preventing the listener from running. The test then fails despite a correct implementation, or skips the very behavior it was supposed to verify.

Recommended approach:

- Create an explicit transaction and commit before waiting for listener results.
- When testing rollback, verify the listener does not perform side effects per expected semantics.
- Check database state after commit instead of only verifying a mock was called.
- Do not rely on default test transactions to infer that an async listener has completed.
- Place transaction boundaries in the real application service and avoid self-invocation that bypasses proxy semantics.

Transaction tests should have a small set of scenarios that accurately verify commit/rollback boundaries. There is no need to repeat transaction tests for every event type if listeners share a verified mechanism and individual logic already has unit/module tests.

## 11. Scope for the Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners and helps detect incomplete publications. When testing, separate two questions:

1. Does the listener perform the right behavior when receiving the event?
2. Is publication state recorded and completed accurately by the registry mechanism?

The first question usually belongs in a module test. The second question needs a test with the registry's persistence configuration, real transactions, and real listeners. A mock publisher or direct listener call cannot prove registry state updates correctly.

Scenarios worth checking include successful publication, listener failure, incomplete publications, and recovery/resubmission per configuration. You do not need to assert internal registry table details if the exposed contract is a management API or observable status. Prefer APIs supported by your Spring Modulith version.

Limit tests to the listener-owning module when verifying listener behavior. Only expand to adapters or a broader application context when proving persistence and recovery flow through the real infrastructure.

## 12. Scope for events going through a broker

Broker integration tests have a different goal from module tests. They verify serialization, routing, headers, acknowledgement, redelivery, retry topology, and broker interaction.

There is no need to run a real RabbitMQ or Kafka instance for every unit test. Instead:

- Unit tests check decisions and mappings.
- Component tests check serializers, converters, and adapters with fake clients or stubs.
- Broker integration tests check critical protocol semantics like confirms, acks, redelivery, DLQs, and message size.
- A few end-to-end tests verify key business flows across producer, broker, and consumer.

When testing a broker, use an isolated broker/container or reproducible test environment. Create dedicated queues/topics per test and clean up data afterward. Do not let tests depend on a shared broker containing messages from other environments.

If an adapter has a clear interface, module tests can replace the adapter with a fake to verify the module produces the right commands/events. Separate broker integration tests take responsibility for verifying the adapter against the transport. This split reduces runtime while keeping tests where real bugs can be caught.

## 13. Choosing mocks, stubs, fakes, or real systems

Test doubles should be chosen by purpose, not out of habit.

| Test double | Use when | Limitation |
|---|---|---|
| Mock | Verifying collaborator interaction or simulating errors | Easily couples tests to implementation |
| Stub | Providing fixed outputs for a call | Does not prove the real system behaves similarly |
| Fake | Providing a simple implementation close to real behavior | May diverge from the real database/broker |
| Real dependency | Verifying semantics of the actual system | Slower and requires an isolated environment |

For example, mocking PaymentGateway works well when testing that a process manager issues the right command. A fake repository can work when testing a state machine. A real database is required when testing unique constraints, transaction isolation, or locking. A real broker is required when testing redelivery or routing semantics.

Avoid mocking every class inside the module under test. If a module test only wires mocks together, it no longer verifies module wiring or behavior; it only verifies a script staged inside the test.

## 14. Controlling out-of-scope dependencies

A module may depend on a database, broker, HTTP service, clock, filesystem, or identity provider. Identify which dependencies are part of the behavior under test and which are out-of-scope infrastructure.

Examples:

- Testing retry deadline calculation: use a fixed Clock.
- Testing HTTP adapter mapping: use an HTTP stub server.
- Testing repository queries: use a test database.
- Testing broker acknowledgement: use a test broker.
- Testing module orchestration: replace the external gateway with a fake or mock.
- Testing security boundaries: use an explicitly constructed identity context or a test identity provider as needed.

Do not spin up every external dependency just because the Spring context can auto-connect. Tests must control endpoints, credentials, queues/topics, and data themselves. Never use production environments or shared resources for automated tests.

If a dependency cannot be substituted because a module depends directly on a concrete implementation, review the port/adapter boundary. A module may need a stable contract with external dependencies, without letting implementation details of that dependency pull the entire test scope wider.

## 15. Test data, databases, and isolation

Test scope also covers shared data and state. A test may pass in isolation yet fail in parallel runs if it reuses the same orderId, queue, schema, or file.

Principles:

- Use unique test identifiers and minimal data.
- Create isolated databases/schemas or namespaces when needed.
- Clean up data according to test ownership.
- Do not depend on execution order between tests.
- Do not assume transaction rollback cleans up data written by async threads or separate connections.
- Clean up queue/topic messages and registry/inbox/outbox state after tests.
- Use a fixed clock for business time and timeouts.
- Set timeouts on all asynchronous waits.

Tests can use transaction rollback to isolate synchronous data within the same transaction. However, listeners running on another thread or after commit may use separate transactions/connections. In that case, rolling back the test thread does not undo the listener's side effects. Perform explicit cleanup or use isolated databases/namespaces.

## 16. Testing asynchronously without over-expanding scope

Asynchronous listeners must be awaited until they reach the desired state. Do not use Thread.sleep() with fixed durations as synchronization because tests become both slow and flaky.

Use Awaitility or an appropriate waiting API to wait for an observable condition:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(inventoryRepository.findByOrderId(orderId))
            .isPresent()
    );
~~~

The condition should reflect a business outcome, not merely that a thread ran or a method was called. Set reasonable timeouts so failures report quickly with diagnostic information.

If the goal is to test listener logic, the application service can be called synchronously in a unit test. Test asynchronous behavior only in the smaller set of module/integration tests that need to verify the executor, transaction phase, or publication lifecycle. There is no need to turn every business test into an async test.

## 17. Avoiding overly broad and overly narrow test scopes

Signs a test is too broad:

- Booting the full application just to check a domain function.
- Depending on a broker, database, and HTTP service even when the behavior does not need them.
- Breaking when unrelated modules change.
- Long runtimes that discourage developers from running tests.
- One test asserting too many outcomes, making failures hard to localize.

Signs a test is too narrow:

- Mocking the listener itself when the goal is to verify listener registration.
- Mocking a repository when verifying unique constraints or transactions.
- Calling a method directly when verifying event dispatch.
- Skipping commit/rollback checks even though behavior depends on transaction phase.
- Checking only that a publisher was called without verifying the event contract.
- Using a fake broker when verifying real redelivery or acknowledgement.

When a test fails, an appropriate scope points directly to the faulty layer. If a unit test requires too many mocks, the logic may hold too many responsibilities. If a module test requires all other modules and many external systems, module boundaries or ports may be unclear.

## 18. Scope selection matrix for Spring Modulith behaviors

| Behavior to prove | Preferred scope | Real system required |
|---|---|---|
| Domain rules upon receiving an event | Unit test | No |
| Event DTO and schema mapping | Component/contract test | Real serializer |
| Listener registered in module | Module test | Scoped Spring context |
| Module publishes event via public API | Module test | Spring context and event mechanism |
| Valid module dependencies | Architecture test | Module model |
| Listener runs only after commit | Module/integration test | Transaction manager and persistence |
| Publication registry updates state | Integration test | Registry persistence |
| Consumer handles duplicates idempotently | Module/integration test | Required store/constraint |
| RabbitMQ routing and ACK/NACK | Broker integration test | RabbitMQ |
| Kafka serialization and offset semantics | Broker integration test | Kafka |
| Order–Inventory–Payment workflow | A few end-to-end tests | Relevant modules and dependencies |

This matrix is a starting point. If a test only needs to verify a contract, use fakes for out-of-scope collaborators. If the risk lies in transactions or transport, use the real system right at that boundary.

## 19. Organizing the test suite and CI

A CI strategy can split tests by cost and purpose:

1. **Fast:** unit tests, mapper/serializer tests, and architecture verification.
2. **Module-level:** @ApplicationModuleTest for changed modules and critical contracts.
3. **Integration:** database, registry, broker, or HTTP stubs/containers for required semantics.
4. **End-to-end:** a few critical business journeys running at an appropriate pipeline stage.

Fast tests should run frequently locally and on every pull request. Integration tests can run in parallel if each test has an isolated namespace and data. End-to-end tests are usually fewer and can run in pipeline or staging environments.

Do not split tests into groups solely by annotation. Name them by behavior and boundary, such as InventoryModuleTests, OrderEventContractTests, PublicationAfterCommitTests, or RabbitMqAdapterIntegrationTests. Readers should understand what a test checks without reading the entire implementation.

When a change in one module breaks another module's tests, check whether those tests verify a public contract or depend on internal details. Contract changes may require updating consumers; internal implementation changes should not break other modules' tests if boundaries are respected.

## 20. Decision process for scoping a new test

Before writing a test, answer in order:

1. Which behavior or invariant needs protection?
2. Which module owns the behavior and data?
3. Is the boundary under test a class, adapter, module, architecture, or full system?
4. Which dependencies must run for real to prove the behavior?
5. Which out-of-scope dependencies can be replaced by mocks, stubs, or fakes?
6. Does the test need to verify Spring wiring, transactions, async listeners, or broker semantics?
7. How are data, queues/topics, and registry state isolated?
8. Can the test observe business outcomes through the public API?
9. Is the test stable when run in parallel and independent of execution order?
10. If the test fails, is there enough information to locate the faulty boundary?

If you cannot answer the boundary questions, review the module design before adding more mocks or expanding the context. A clean test scope is usually a sign that module contracts and responsibilities are clear.

Test scope boundaries are how you place the right level of verification at each seam. Unit tests protect small logic, module tests verify behavior within Spring Modulith boundaries, architecture tests guard dependency direction, and integration and end-to-end tests focus on transactions, the registry, brokers, and critical flows. When each test starts only what it needs, uses real dependencies where risk lies, and observes outcomes through public contracts, the test suite becomes faster, more reliable, and sharper at pinpointing failures.
