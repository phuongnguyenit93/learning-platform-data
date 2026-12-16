# Mocks, Stubs, Fakes, and Boundaries to Control During Execution

A test may depend on a payment service, an identity system, a partner API, a message broker, an email server, or another service within the same product. Calling these systems directly in every test often makes the suite slow, hard to reproduce, and prone to failure due to network, data, or external service issues. Replacing dependencies with mocks, stubs, or fakes helps control execution conditions, but if used at the wrong boundary, tests may only verify how the code was written without proving product behavior.

To choose correctly, it is necessary to understand the purpose of each test double type, identify the boundary the test aims to verify, and decide which dependencies should remain real. **Mocks, stubs, and fakes are tools to replace a dependency within the scope of a test; they do not by themselves prove that integration with the real system works properly.** Therefore, tests using doubles must be supplemented with contract tests or integration tests at critical boundaries.

## 1. External dependencies and testing boundaries

A dependency is a component that the subject under test needs to use to complete its behavior. A dependency can reside in the same process or in a different system. In this topic, the boundary of interest is where the code communicates with a component that the test does not directly control.

For example, an Order service might depend on:

- A payment gateway to create transactions and receive payment outcomes.
- An inventory service to reserve or confirm stock.
- An identity provider to authenticate identities and permissions.
- A message broker to publish order events.
- An email/SMS provider to send notifications.
- A clock, random generator, or ID provider to generate timestamps and identifiers.
- File storage or object storage to store documents.

The boundary is typically expressed through an interface, API, message contract, adapter, repository, or port. A test can replace the dependency at that boundary with a test double to control responses and side effects.

```mermaid
flowchart LR
    A[Test] --> B[Order service]
    B --> C[Payment port]
    C --> D{Implementation}
    D --> E[Real payment adapter]
    D --> F[Test double]
    E --> G[External payment provider]
    F --> H[Controlled response/state]
```

In production, the port is wired to the real adapter. In tests, dependency injection can provide a double. What needs to be verified is that the Order service reacts properly to the port's outcome and preserves business rules.

## 2. What is a test double?

A test double is an object or component that replaces a real dependency in a test. It creates a controllable environment—for example, returning predetermined responses, recording calls, simulating part of the behavior, or providing a simplified implementation.

Common types include:

| Type | Primary goal | Typical behavior |
| --- | --- | --- |
| Dummy | Fills a parameter slot but is never used | Passed in to satisfy a function signature |
| Stub | Provides predetermined answers | Returns a response or exception based on input |
| Mock | Verifies expected interactions | Records calls and allows checking call counts/arguments |
| Fake | Has a simplified working implementation | In-memory repository or lightweight simulator |
| Spy | Observes calls on a real or wrapped object | Allows checking interactions and sometimes overriding some behaviors |

Terminology may be used slightly differently across frameworks and development teams. In practice, what matters is explicitly stating whether the double is used to supply data, simulate behavior, or verify interactions.

## 3. Stub: returning predetermined results

A stub provides predetermined responses so the test can control which code branch executes. A stub typically does not care how many times the dependency was called, unless the framework or implementation adds a recording mechanism.

For example, the Order service needs to test payment outcomes:

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

final class SuccessfulPaymentStub implements PaymentGateway {
    @Override
    public PaymentResult charge(PaymentRequest request) {
        return PaymentResult.approved("pay-test-001");
    }
}
```

A test can use the stub to verify that when the gateway returns approved, the order transitions to the appropriate state. Another stub can return declined or throw a timeout to test the corresponding branches.

Stubs are suitable when the goal is to verify **how code reacts to an input outcome**. For example:

- Gateway returns approved, declined, or timeout.
- Inventory service reports out of stock.
- Identity provider returns an expired token.
- Repository does not find a record.
- Clock returns a deterministic point in time.

Do not use a stub as evidence that the actual request sent to the provider has the correct schema or that the provider will return that response. Those require contract/integration tests.

## 4. Mock: verifying interactions with a dependency

A mock is typically configured with interaction expectations: which method should be called, which arguments should be passed, and how many times it should be called. After execution, the test verifies those expectations.

Example using Mockito:

```java
@Test
void sendsOneChargeRequestForAnOrder() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    when(gateway.charge(any(PaymentRequest.class)))
        .thenReturn(PaymentResult.approved("pay-001"));

    OrderService service = new OrderService(gateway);
    service.pay(orderWithTotal(250_000));

    verify(gateway, times(1)).charge(argThat(request ->
        request.amount().equals(new Money("VND", 250_000))
    ));
}
```

This example both defines a response so the service can run and verifies the gateway receives exactly one request with the expected amount. The key point is that the verified interaction has business meaning: a single charge with the exact amount.

Mocks are useful when the interaction is part of the contract that must be protected, such as:

- Not sending a payment request if the order is invalid.
- Emitting an event only once when the order is confirmed.
- Not sending an email when the transaction is declined.
- Passing the right idempotency key on retry.
- Calling a dependency exactly once to avoid duplicate side effects.

Avoid verifying every internal call or call order that is not part of the requirements. If a test requires `save()` to be called before `map()` merely because the current code is written that way, a valid refactor can break the test even though product behavior has not changed. Only use `InOrder` or order checks when the sequence has external significance, such as reserving inventory before capturing payment.

## 5. Fake: simplified implementation with real behavior

A fake is an alternative implementation that performs part of the real dependency's functionality, simplified to suit testing. Fakes usually maintain state and handle real operations on a small scale.

Example of an in-memory repository:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

This fake can support domain/service tests without starting a database. It actually stores and reads state, unlike a stub that only returns a fixed result.

Fakes are suitable when:

- Multiple read/write operations are needed within a test or group of tests.
- The dependency's behavior can be modeled simply while remaining consistent.
- Fast execution is desired without external infrastructure.
- Complex mock configurations across many scenarios should be avoided.

A fake should not be treated as a full replica of the real system. An in-memory repository may not reproduce database transactions, isolation, collation, constraints, locking, or query behavior. A fake should have its purpose and limitations clearly documented; critical properties of the real system must be verified by integration tests.

## 6. Spy and when to use it

A spy wraps or observes an object with a real implementation. It can record interactions while allowing calls to run the original behavior or selectively overriding some of them.

A spy is useful when you need to observe an object that is hard to replace completely, or when you need to verify part of an interaction while keeping most of the real behavior. However, spies can couple tests to internal details and cause surprises if real calls have side effects.

Example with Mockito:

```java
List<String> names = new ArrayList<>();
List<String> namesSpy = spy(names);

namesSpy.add("Ada");

assertEquals(List.of("Ada"), namesSpy);
verify(namesSpy).add("Ada");
```

Do not spy on a real service that makes network calls, writes to a database, or sends transactions without clearly understanding which calls still execute for real. If the goal is to isolate a dependency, creating a port and injecting a stub/mock/fake is usually cleaner.

## 7. Choosing a double based on test objective

There is no single best double type for all cases. Start from the question the test needs to answer.

| Question to verify | Usually suitable choice | Example |
| --- | --- | --- |
| How does the service react when the dependency returns an error? | Stub | Gateway returns timeout or declined |
| Does the service send the right request/side effect? | Mock | Verify charge with right amount and idempotency key |
| Do multiple operations need a stateful dependency? | Fake | In-memory repository holding orders during the test |
| Need to observe calls while still using original behavior? | Spy | Track a specific adapter/helper |
| Need to verify real integration? | Real dependency in an integration test | Real database in a container or provider sandbox |

A single test can combine multiple types of doubles. For example, a service test uses a fake repository to store state, a stub payment gateway to control outcomes, and a mock event publisher to verify an event is emitted once. Keep the number of doubles reasonable so the test remains readable.

## 8. Identifying boundaries to replace

Replace dependencies at boundaries with clear contracts. Common suitable locations include:

- Outbound HTTP clients or vendor SDKs.
- Message producer/consumer interfaces.
- Repository or data access ports when testing domain/service layers.
- Clocks, random generators, and ID generators.
- File/object storage adapters.
- Email/SMS/notification senders.
- Payment, identity, shipping, or inventory gateways.

Avoid deeply mocking internal classes just to force a test down a specific code path. If a test has to mock dozens of collaborators to instantiate an object, module boundaries may be unclear or the test may be verifying too many implementation details.

### Ports and adapters

An architecture with ports makes it possible to swap implementations without changing business logic:

```java
interface PaymentPort {
    PaymentResult charge(PaymentRequest request);
}

final class OrderService {
    private final PaymentPort payment;

    OrderService(PaymentPort payment) {
        this.payment = payment;
    }

    Order pay(Order order) {
        PaymentResult result = payment.charge(
            new PaymentRequest(order.id(), order.total())
        );
        return result.approved()
            ? order.markPaid(result.transactionId())
            : order.markPaymentFailed();
    }
}
```

Production injects the real payment adapter. Unit/component tests inject a mock, stub, or fake. Thus, tests replace the dependency at a stable boundary instead of depending on concrete SDK classes.

## 9. Do not mock what the test needs to verify

A core principle is to keep real the behavior that lies within the test's scope. If a test needs to verify that a repository saves data properly, mocking the repository and only verifying `save()` was called does not prove data was saved correctly. If a test needs to verify JSON mapping of an HTTP adapter, mocking the underlying HTTP client prevents verifying actual serialization.

Example choices:

| Objective | Keep real | Can replace with double |
| --- | --- | --- |
| Domain rule for calculating order total | Domain logic | Clock or pricing source if outside scope |
| HTTP request mapping | HTTP adapter, serializer, and request builder | Receiving server can be a stub server |
| Persisting data to database | Database engine and repository adapter | Unrelated external services |
| Handling callbacks | Callback handler and state mapping | Provider sending callback can be a simulator |
| Sending events matching contract | Event serializer/producer adapter if in scope | Broker can be a container or test broker |

Tests need at least one layer verifying each critical contract with a real implementation or compatible environment. If all tests mock a dependency, contract changes may go undetected.

## 10. Distinguishing mock objects from mock servers

A mock object replaces a collaborator within the same process. A mock server is a network protocol simulator that can receive real HTTP requests from a client and return predetermined responses. These two approaches verify different boundaries.

| Form | Boundary verified | Example |
| --- | --- | --- |
| Mock object | In-process interface/method calls | Mockito mock of `PaymentPort` |
| Stub HTTP server | Real requests over HTTP and predetermined responses | WireMock or MockWebServer |
| Fake service | A small service with state and simulated API | In-memory inventory service |
| Provider sandbox | Connection to vendor's test environment | Payment sandbox |

A mock server is suitable when you want to test an HTTP client's URL, method, headers, body, serialization, timeouts, and response mapping. It still does not prove the real provider behaves identically, but it verifies far more protocol details than a mock object.

For example, an HTTP scenario can configure the fake server to return `503 Service Unavailable`, slow responses, or malformed bodies to verify retries, timeouts, and error mapping. The test should verify both that the client sends the right request and that the service reacts properly.

## 11. Simulating errors and abnormal conditions

A major benefit of doubles is creating conditions that are difficult or unsafe to reproduce with real dependencies. However, errors must be simulated at the right boundary and have clear expected behavior.

Common scenarios to test:

- Timeouts or connection resets.
- HTTP 4xx/5xx and malformed response bodies.
- Expired tokens or insufficient permissions.
- Rate limits and `Retry-After`.
- Duplicate or out-of-order callbacks.
- Re-delivered or repeatedly processed messages.
- Dependency returning empty data, missing fields, or out-of-range values.
- File storage unavailable or out of space.
- Clock skew, expiration boundaries, or date rollovers.

Do not use mocks to simulate every error indiscriminately. For an HTTP timeout, a mocked method throwing `TimeoutException` tests the exception-handling branch in the service; a mock server delaying the response tests the actual timeout of the HTTP client. The two tests have different objectives and complement each other.

## 12. Verifying contracts when using test doubles

A test double only knows the behavior the author programmed into it. If a stub returns a response that no longer matches the real API, tests can pass while production fails. Therefore, critical boundaries need contract tests.

A contract may include:

- HTTP method, path, query, and headers.
- Request/response schemas, data types, and required fields.
- Status codes and error formats.
- Message/event schemas, versions, and semantics.
- Idempotency, retry, and timeout behaviors.
- Authentication, authorization, and correlation metadata.

Contract tests can run consumer/provider verification using the project's tools or run the real client against a mock server whose expectations are derived from a managed schema. When a provider sandbox exists, add periodic integration tests to confirm the contract is implemented in practice.

Do not treat a stub response written inline in a test as the official contract source. If a response changes, fixtures and contracts must be updated under review rather than tweaking a stub just to make a test green while ignoring an API change.

## 13. Multi-layered strategy: unit, component, contract, and integration

A balanced strategy uses test doubles at appropriate layers while keeping integration tests with real dependencies.

| Test layer | Dependencies | Objective | Relative speed/cost |
| --- | --- | --- | --- |
| Unit | Most collaborators replaced or unnecessary | Verify small logic units and business branches | Fast, low cost |
| Component/service | External dependencies selectively replaced; main component runs real | Verify behavior through the component's interface | Fast to medium |
| Contract | Client/provider contracts explicitly verified | Detect communication incompatibilities | Medium |
| Integration | Selected real dependencies or containers/sandboxes | Verify connectivity, serialization, transactions, and interactions | Slower, requires environment |
| End-to-end | Many real components in a production-like environment | Verify critical user journeys | Most expensive |

There is no need to run every error combination end-to-end. Unit/component tests with stubs can cover many rare responses; integration tests verify selected real flows; end-to-end focuses on high-risk journeys.

## 14. Designing maintainable test doubles

A good double has a role-expressive name, clear data, and minimal hidden logic. When a fake begins containing complex branching or re-implementing nearly the entire production service, consider using a real dependency in integration tests or extracting the simulator into a dedicated component.

Principles:

- Name by behavior, e.g., `DecliningPaymentStub`, `InMemoryOrderRepository`.
- Use builders/factories to create consistent responses.
- Avoid overly broad default responses that let tests accidentally pass when code makes wrong calls.
- Configure mocks closely to each test's objective.
- Only verify interactions that have business or contract meaning.
- Do not share mutable mocks/fakes across parallel tests without safe resets.
- Keep fakes simple and document differences from the real implementation.
- Reset state after each test or create fresh instances.
- Put contracts/schemas under version control if doubles simulate protocols.

### Avoiding lenient mocks hiding bugs

An overly broad or leniently configured mock may fail to warn when code stops using a stub as expected. This makes it harder for tests to catch behavioral changes. Prefer explicit configuration and let the framework warn about unused stubbing where appropriate. If leniency is needed, explain why and keep the scope small.

## 15. Managing time, randomness, and concurrency

Not every hard-to-control dependency is an external API. Clocks, random generators, UUID generators, and schedulers can also make tests hard to reproduce.

Instead of calling system time directly in many places, inject a `Clock` or equivalent abstraction. Tests can use a fixed clock to verify expirations, business dates, and schedules. For randomness, inject a seeded generator or ID provider so tests are reproducible. For concurrency, prefer explicit synchronization primitives instead of fixed `sleep()` calls.

Example:

```java
final class TokenService {
    private final Clock clock;

    TokenService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}

@Test
void treatsTokenAsExpiredAtExpiryInstant() {
    Clock fixedClock = Clock.fixed(
        Instant.parse("2026-12-11T03:00:00Z"),
        ZoneOffset.UTC
    );
    TokenService service = new TokenService(fixedClock);

    assertTrue(service.isExpired(Instant.parse("2026-12-11T03:00:00Z")));
}
```

The test does not need to wait for the real clock to reach the expiration instant. It tests the time-rule boundary directly.

## 16. Signs of mocking at the wrong boundary

Several signs indicate tests depend too heavily on implementation details:

- A test has to mock too many internal classes to exercise a simple behavior.
- Simply renaming a method or splitting a class breaks dozens of tests even though behavior has not changed.
- Tests verify internal call ordering that has no meaning for the contract.
- Stubs return the expected result without checking input requests.
- No contract/integration tests verify the real dependency.
- Fakes contain substantial logic and their own bugs, diverging far from the production implementation.
- Tests mock the database and therefore miss constraint, transaction, or query errors.
- Tests mock the HTTP client and therefore miss incorrect URLs, headers, or serialization.

When encountering these signs, review domain/adapter boundaries, extract dependencies into clear interfaces, and redistribute checks across unit, component, contract, and integration layers.

## 17. End-to-end example: testing order payment

Suppose `OrderService` must calculate the order total, send a request to the payment gateway, update status, and emit an `OrderPaid` event when the transaction succeeds.

A reasonable test suite can be organized as follows:

| Test | Replaced dependencies | What to verify |
| --- | --- | --- |
| Unit: calculate order total | No external dependencies | Prices, taxes, fees, and discounts are correct |
| Service: successful payment | Stub gateway, fake repository, mock event publisher | Order transitions to `PAID`, transaction ID saved, one event emitted |
| Service: gateway declined | Stub gateway returning declined | Order does not transition to `PAID`, `OrderPaid` not emitted |
| Service: gateway timeout | Stub throwing timeout | Status and retry policy are correct |
| Service: duplicate callback | Fake/controlled event store | Only one transaction recorded per idempotency rule |
| HTTP adapter test | Mock HTTP server | URL, headers, payload, timeout, and response mapping are correct |
| Contract test | Versioned contract/provider verification | Schema and semantics are compatible |
| Integration test | Real database/broker in containers, gateway sandbox or simulator | Transactions, events, and callbacks work together properly |
| End-to-end | Major components in staging | User completes the order/payment journey |

In service tests, there is no need to connect to the real payment provider for every declined, timeout, or duplicate-callback scenario. Stubs allow generating those responses repeatably. However, adapter tests using real HTTP against a mock server and periodic integration tests against a sandbox are needed to verify the request/response contract.

If the event publisher is mocked, a test can verify `OrderPaid` is emitted once with the right order ID. Yet that test does not prove the real broker receives the message, consumers process it successfully, or events are stored durably. Those aspects belong in integration tests with a real broker or contract tests of the message pipeline.

## 18. Checklist for choosing and using mocks, stubs, and fakes

Before replacing a dependency with a test double, confirm:

- [ ] The test objective is clear: verifying response, interaction, state, or contract?
- [ ] Dependency boundaries are defined via meaningful interfaces/APIs/ports.
- [ ] Behavior within the test's scope still executes for real.
- [ ] The double type is chosen for the right purpose: stub, mock, fake, or spy.
- [ ] Responses and test data reflect the agreed contract.
- [ ] Mocks only verify meaningful interactions, avoiding coupling to internal details.
- [ ] Fakes are kept simple and their limitations are documented.
- [ ] Tests cover errors, timeouts, retries, and abnormal data as needed.
- [ ] Contract/integration tests exist for critical boundaries.
- [ ] Double state is isolated across tests and parallel workers.
- [ ] No unintended real side effects occur when using spies or real adapters.
- [ ] Reports state which dependencies are real, mock, stub, fake, or sandbox.

Mocks, stubs, and fakes help control dependencies so tests are fast, stable, and able to cover many failure scenarios. Their effectiveness depends on replacing the right boundary and keeping the behavior under verification real. When test doubles are used intentionally, contracts are managed, and integration tests continue checking critical connections, the test suite stays reproducible while reducing the risk of false confidence about external systems.
