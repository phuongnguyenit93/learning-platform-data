# Reducing Over-Mocking and Avoiding Unnecessary Interaction Verification

Tests with too many mocks run fast, yet can create a false sense of security. When every collaborator is replaced by a mock, the test only confirms that functions were called according to the script the author wrote. It can still pass when real components are incompatible, data is mapped incorrectly, or the business flow produces the wrong outcome.

Mocking is a useful tool for isolating boundaries, simulating errors, and controlling external operations. Problems arise when tests depend too heavily on internal structure: checking every function call, call ordering with no business meaning, invocation counts of implementation details, or mocking simple components that could run for real. Test refactoring should focus on verifying meaningful results and behaviors while keeping real interactions at boundaries that need verification.

## 1. Purpose of Reducing Mocking

A good test should answer: given defined inputs and conditions, does the system produce the behavior expected by users or callers? Tests must also pinpoint where bugs live, stay maintainable when code is refactored, and remain fast enough to run frequently.

Reducing over-mocking aims to:

- Verify real logic across related components.
- Catch wiring, serialization, mapping, validation, and configuration errors that mocks can hide.
- Reduce coupling to function names, call order, and internal class structure.
- Keep tests readable: arrange conditions, act once, assert important outcomes.
- Use test doubles at the right boundaries to control side effects, time, and hard-to-reproduce errors.
- Maintain speed and isolation without losing integration verification value.

The goal is not to eliminate all mocks. A test hitting a real payment service or sending real emails can cause external side effects, incur costs, or become hard to reproduce. Mocking at that boundary makes sense. What to avoid is turning unit tests into re-creations of the system's own internal implementation.

## 2. Distinguishing Stubs, Mocks, Spies, and Fakes

These terms are sometimes used interchangeably. Distinguishing them by purpose helps select the right tool.

| Test Double | Primary Purpose | Example |
|---|---|---|
| Stub | Return predefined data to steer control branches | Repository returning a known user |
| Mock | Set expectations on calls or side effects that must happen | Payment gateway must receive a charge call with a specific amount |
| Spy | Track calls on a function or object, typically keeping real implementation | Verify callback was invoked when an event fired |
| Fake | Simple yet working implementation used in place of a real component in tests | In-memory repository supporting saves and queries |

A mock can often both return data and record interactions, yet not every test double needs assertions on calls. If the goal is merely supplying inputs to logic, a stub is usually enough. If you need to verify whether an external action was actually requested, a mock or spy may fit. If you need to test interactions across multiple data operations without real infrastructure, a fake often gives a stronger signal than mocking every method.

### Stub Example

```ts
const userRepository = {
  findById: async () => ({ id: 'u-17', active: true }),
};
```

This stub provides a specific user to test a processing branch. If the test only needs to know whether the user is active, there is no need to assert that `findById` was called exactly once unless query count is an important requirement.

### Fake Example

```ts
type User = { id: string; name: string };

class InMemoryUserRepository {
  private users = new Map<string, User>();

  constructor(initial: User[] = []) {
    for (const user of initial) this.users.set(user.id, { ...user });
  }

  async save(user: User): Promise<void> {
    this.users.set(user.id, { ...user });
  }

  async findById(id: string): Promise<User | undefined> {
    const user = this.users.get(id);
    return user ? { ...user } : undefined;
  }
}
```

This fake repository implements basic save and read behavior. It enables testing a service across multiple operations without mocking individual methods. However, a fake is suitable only if its semantics match the real repository closely enough for what is being tested. A fake that does not simulate transactions, uniqueness, collation, or concurrency cannot replace database integration tests for those properties.

## 3. Signs of Over-Mocking

Consider refactoring when one or more signs appear:

- Tests have more lines of `jest.mock`, `vi.mock`, `sinon.stub`, or mock setup than action and assertions.
- Almost all dependencies are mocked, including mappers, validators, formatters, or pure classes with no side effects.
- Tests verify a series of internal calls without checking business outcomes.
- Merely renaming a method, moving a class, or extracting a helper breaks many tests even though behavior did not change.
- Mocks return exact data expected by production code, so mapping or wiring errors never surface.
- Tests must simulate long callback chains or call orders to mirror a specific implementation.
- Mock objects have many methods unrelated to the scenario.
- Tests pass, yet bugs appear only when running against the real database, HTTP client, or serializer.
- Every test needs heavy setup to simulate internal state unobservable to users.

A strong indicator is when tests fail after an internal refactoring despite unchanged inputs, outputs, and observable behavior. In that case, assertions may be locked onto implementation details. Conversely, if a change breaks an important side effect or inter-component contract, failing interaction tests may be protecting valid behavior.

## 4. Distinguishing State, Output, and Interaction Verification

Three common assertion types exist:

- **State assertion:** verifies resulting state after an action, e.g., a record persisted with expected values.
- **Output assertion:** verifies return values or observable responses, e.g., an API returning `201` and the new resource.
- **Interaction assertion:** verifies a call or side effect, e.g., a gateway receiving a charge request for the right amount.

Prefer state/output assertions when they directly express requirements. Use interaction assertions when the interaction itself is the behavior to protect or cannot be reliably observed through another output.

| Test Question | Appropriate Assertion |
|---|---|
| Did the user receive the updated profile? | State/output |
| Did the system send a confirmation email to the right address? | Can check queued message or mail adapter receiving the command |
| Was internal function `normalizeName` called once? | Usually unnecessary unless call count affects behavior or resources |
| Did the system charge the right amount via the payment provider? | Interaction at the payment boundary, combined with business result verification |
| Was cache invalidated when data changed? | Can check cache state or post-update read behavior; check invalidation call only if that is the protected contract |

Do not use interaction assertions merely because a mock framework makes them easy. Ask whether a user, caller, or external system could observe a difference if that interaction went wrong.

## 5. Example: A Test Coupled to Implementation Details

Suppose a service renames a profile by reading the user, normalizing the name, saving to the repository, and recording an audit event.

An overly interaction-coupled test might look like:

```ts
it('updates a profile', async () => {
  const repository = {
    findById: jest.fn().mockResolvedValue({ id: 'u-17', name: 'Old' }),
    save: jest.fn().mockResolvedValue(undefined),
  };
  const normalizer = {
    normalize: jest.fn().mockReturnValue('Lan Nguyen'),
  };
  const audit = { record: jest.fn() };
  const service = new ProfileService(repository, normalizer, audit);

  await service.rename('u-17', '  Lan Nguyen  ');

  expect(repository.findById).toHaveBeenCalledTimes(1);
  expect(normalizer.normalize).toHaveBeenCalledWith('  Lan Nguyen  ');
  expect(repository.save).toHaveBeenCalledTimes(1);
  expect(audit.record).toHaveBeenCalledWith({
    type: 'profile.renamed',
    userId: 'u-17',
  });
});
```

This test verifies a specific sequence of calls yet fails to confirm the user was actually saved with the right name. `repository.save` being called once could still receive the wrong object; the fake normalizer always returns the expected string, so normalization logic is untested. Switching the service to a different repository method or emitting audit via an event publisher would break the test even when external behavior stays right.

## 6. Refactoring to Verify Business Outcomes

If the goal is testing rename logic, use a fake repository that persists real state in memory, and use the real normalizer if it is pure logic.

```ts
it('stores the normalized profile name', async () => {
  const repository = new InMemoryUserRepository([
    { id: 'u-17', name: 'Old' },
  ]);
  const audit = { record: () => undefined };
  const service = new ProfileService(
    repository,
    new NameNormalizer(),
    audit,
  );

  await service.rename('u-17', '  Lan Nguyen  ');

  await expect(repository.findById('u-17')).resolves.toEqual({
    id: 'u-17',
    name: 'Lan Nguyen',
  });
});
```

The new test checks the important outcome: the name was normalized and stored. It does not depend on how many times the service calls a particular repository method. Audit is replaced by a no-op adapter because this example focuses on profile state; if audit events are a critical requirement, write a dedicated test verifying event emission or integrate with the event adapter.

If `NameNormalizer` is a pure function, it can be tested independently for Unicode, whitespace, and invalid inputs. There is no need to mock simple logic just to check that the service calls it.

## 7. When Should You Verify Interactions?

Interaction assertions are valuable when a call or side effect is part of the contract. Typical cases include:

- Sending charge, refund, or void commands to a payment provider.
- Publishing messages, events, or jobs to be processed by another system.
- Sending emails, SMS, or notifications under business conditions.
- Recording mandatory audit events or security events.
- Calling external APIs with the right method, endpoint, or idempotency key.
- Not calling a dependency when validation fails or permission is denied.
- Limiting call counts to avoid duplicate charges, orders, or notifications.
- Ensuring side effects occur after data commits, if that ordering is required.

Even in these cases, verify the minimal interaction needed. Do not assert the order of every internal method if the contract only requires publishing a message with the right payload.

### Example: Payment Gateway as an External Boundary

```ts
it('requests one charge for the order total', async () => {
  const paymentGateway = {
    charge: jest.fn().mockResolvedValue({ id: 'ch-91', status: 'accepted' }),
  };
  const service = new CheckoutService(paymentGateway);

  const result = await service.pay({
    orderId: 'order-42',
    amount: 259000,
    currency: 'VND',
  });

  expect(paymentGateway.charge).toHaveBeenCalledWith({
    orderId: 'order-42',
    amount: 259000,
    currency: 'VND',
  });
  expect(result.status).toBe('payment_pending');
});
```

The payment gateway is mocked because tests should not trigger real charges. The charge call is a side effect requiring verification. The service's return value is also verified to avoid cases where the request is sent properly yet the returned business state is wrong.

Add tests for the real gateway adapter using an HTTP mock server or contract test to verify URLs, headers, serialization, status mapping, and idempotency keys. Mocks in service unit tests cannot prove real HTTP requests are compatible with the provider.

## 8. Mock at Boundaries, Run Internal Logic for Real

A practical rule is to mock what lies outside the test's control or has hard-to-reproduce side effects; keep pure logic and internal collaborators running for real when cost is reasonable.

Usually appropriate to mock or fake:

- HTTP clients to third-party services.
- Email/SMS/payment providers.
- Clocks when logic depends on time.
- Random sources when data reproducibility is needed.
- Queue publishers or object storage at boundaries.
- Slow or unstable dependencies when the test focuses on caller logic.

Usually better kept real in unit/component tests if lightweight and deterministic:

- Validators, mappers, formatters, and pure algorithms.
- Domain objects, value objects, and business rules.
- Internal coordination logic without side effects.
- Internal serialization when real format checks are needed.
- Fake repositories whose behavior matches the tested scope closely enough.

For databases, the choice depends on the goal. In-memory fakes are fast yet do not check SQL, constraints, transactions, or isolation. Integration tests with real databases or dedicated containers fit when those properties matter. Do not assume a simple fake can replace every kind of integration test.

## 9. Use Fake Repositories Instead of Mocking Individual Methods

When a service executes multiple read/write steps, mocking individual methods can force tests to mirror exact call ordering and return values. Fake repositories let tests interact with data state more naturally.

Example:

```ts
class InMemoryOrderRepository {
  private orders = new Map<string, Order>();

  constructor(initial: Order[] = []) {
    for (const order of initial) this.orders.set(order.id, structuredClone(order));
  }

  async findById(id: string): Promise<Order | undefined> {
    const order = this.orders.get(id);
    return order ? structuredClone(order) : undefined;
  }

  async save(order: Order): Promise<void> {
    this.orders.set(order.id, structuredClone(order));
  }
}
```

This fake implements save/read behavior and clones objects so tests do not accidentally mutate internal state by reference. It does not guarantee database parity on transactions, constraints, queries, collation, or concurrency. Keep a set of integration tests confirming the real repository implementation satisfies the same contract.

If fakes are shared across suites, create shared contract tests running against both the fake and real implementation. That detects divergence between the two implementations earlier.

## 10. Avoid Deep Mocking Across Multiple Layers

Deep mocking happens when testing one service while replacing repository, mapper, domain service, event bus, and internal helpers. The test then only checks a pre-scripted scenario; it does not verify that components integrate properly.

An approach to improve:

1. Identify the public behavior the test must protect.
2. Keep pure and cheap components real.
3. Choose one or a few side-effecting boundaries to replace with fakes/mocks.
4. Verify outcomes via public APIs or fake state.
5. Write separate integration/contract tests for critical boundaries.

You do not need to mock a class just because it is injected via constructor. Dependency injection enables swapping dependencies, yet does not force tests to mock every dependency.

## 11. Avoid Asserting Unmeaningful Call Ordering

Ordering assertions can make tests fragile. If two operations are independent and order does not affect outcomes, tests should not enforce a specific sequence.

Example of a fragile assertion:

```ts
expect(mockFn.mock.invocationCallOrder[0])
  .toBeLessThan(mockFn.mock.invocationCallOrder[1]);
```

Keep ordering assertions only when order is a requirement: writing data before publishing events, verifying permissions before calling a payment provider, or committing before emitting messages if the system guarantees it. In those cases, check at observable boundaries and add integration tests for transactions/outbox if needed.

If you only care that both actions occurred, verify each call independently or inspect the final state. Do not lock tests to internal execution order without a business reason.

## 12. Avoid Asserting Call Counts Unless Required

`toHaveBeenCalledTimes(1)` can catch duplicate requests or repeated side effects, yet can also make tests brittle when an implementation adds caching, internal retries, or splits processing steps.

Keep call-count assertions when:

- Calling twice could create two charges, two orders, or two notifications.
- An API has quotas or costs and call count is a requirement.
- The system must ensure idempotency or avoid duplicate events.
- Repeated queries cause an identified performance problem.

Do not necessarily keep them when:

- Call counts of pure helpers are unobservable externally.
- Caching may change query counts without changing business results.
- Refactoring merges or splits functions without altering contracts.

When asserting call counts, place assertions at meaningful boundaries and explain why in the test. For instance, "do not charge twice for the same idempotency key" is far more valuable than "method `loadConfig` must be called exactly once".

## 13. Use Spies Purposefully

Spies are useful when observing behavior while still running the real implementation. However, a spy turns into a mock if it overrides implementation or forces return values. Before using one, decide whether the test needs to observe calls or alter behavior.

Telemetry tracking example:

```ts
const publishSpy = jest.spyOn(eventBus, 'publish');

await service.renameProfile('u-17', 'Lan');

expect(publishSpy).toHaveBeenCalledWith(
  expect.objectContaining({ type: 'profile.renamed' }),
);

publishSpy.mockRestore();
```

If `publish` sends real messages to a broker, a spy can still trigger side effects. In that case, injecting a fake event bus or test adapter is safer. Always restore spies after tests with `mockRestore()` or framework teardown so subsequent tests are unaffected.

## 14. Managing Mocks in Jest

Mock state can leak across tests if not reset properly. Distinguish these operations:

- `jest.clearAllMocks()` clears call history and results while keeping mock implementations.
- `jest.resetAllMocks()` clears history and resets mock implementations back to default state.
- `jest.restoreAllMocks()` restores original implementations for spies created with `jest.spyOn` and replaced properties supported by the API.

Pick the operation matching your needs. If `clearMocks: true` is configured, mock implementations persist. If each test needs different implementations, reset or configure mocks individually in each test. Do not assume `clearAllMocks` restores real functions automatically.

Example:

```ts
afterEach(() => {
  jest.restoreAllMocks();
  jest.clearAllMocks();
});
```

The snippet above is illustrative only. `restoreAllMocks` handles spies/replaced properties managed by Jest; module mocks created with `jest.mock()` do not revert to real modules merely by calling `restoreAllMocks`. For module mocks, manage `jest.resetModules()`, `jest.unmock()`, or dedicated configuration depending on architecture and Jest version. Do not call module reset indiscriminately, as it can create multiple singleton instances and alter test behavior.

## 15. Separating Unit, Integration, and Contract Tests

Reducing mocking in unit tests does not mean turning every test into an integration test. Distribute checks across layers:

| Layer | Real Components | Usually Replaced Components | What to Verify |
|---|---|---|---|
| Unit | Pure logic, domain services, validators | Clock, random, external gateways | Business rules and branching logic |
| Component/service | Multiple internal collaborators, fake repositories | External services, real brokers | Service behavior via public API and state |
| Integration | Database, HTTP server, queue, or adapter under test | Only out-of-scope or sandbox dependencies | Wiring, schema, transactions, serialization, contracts |
| Contract | Consumer/provider contracts or schemas | Provider may be represented by a contract verifier | Compatibility between both sides |
| End-to-end | User flows and key integrated components | Certain external systems sandboxed | Cross-system behavior on realistic scenarios |

Each layer should have a clear scope. Unit tests do not need to boot the entire system; integration tests should not mock the very adapter under test; end-to-end tests do not need to verify individual internal methods.

## 16. Example: Testing an API Adapter Instead of Mocking the HTTP Client Everywhere

In service unit tests, you can mock the gateway interface to control responses. Yet separate adapter tests are needed to verify that real requests serialize and map properly.

Example adapter test with a mock server:

```ts
it('sends the expected payment request', async () => {
  const server = createTestHttpServer((request) => {
    expect(request.method).toBe('POST');
    expect(request.url).toBe('/charges');
    expect(request.headers['idempotency-key']).toBe('order-42');
    return { status: 202, body: { id: 'ch-91', state: 'accepted' } };
  });

  const gateway = new HttpPaymentGateway(server.baseUrl);
  const result = await gateway.charge({
    orderId: 'order-42',
    amount: 259000,
    currency: 'VND',
  });

  expect(result).toEqual({ id: 'ch-91', status: 'accepted' });
});
```

`createTestHttpServer` is a hypothetical helper for this example, not a built-in Node or Jest API. Replace it with MSW, Nock, WireMock, or your project's test HTTP server. The point is that the adapter executes real request/serialization over a controlled server rather than mocking `httpClient.post` and merely verifying it was called.

## 17. Refactoring Existing Tests Incrementally

You do not need to rewrite the whole suite at once. Pick a test with heavy mock setup or frequent refactoring failures and proceed:

1. Read the test and describe the behavior it actually needs to protect.
2. List mocks, stubs, spies, and fakes; note each one's purpose.
3. Mark which mocks only supply data, which simulate side effects, and which lock onto implementation details.
4. Identify outputs/states that can be verified directly.
5. Keep mocks at external boundaries; replace internal mocks with real implementations or suitable fakes.
6. Write assertions on business outcomes.
7. Keep interaction assertions for meaningful side effects, removing unnecessary call assertions.
8. Run tests before and after refactoring; confirm the same behavior is protected.
9. Run related integration/contract tests to catch gaps previously hidden by old mocks.
10. Monitor stability, runtime, and maintainability after merging.

If test refactoring uncovers a real product bug, do not edit assertions to make the test green. File a defect or update the implementation per expected behavior. If the new test cannot verify a property because the fake is too simple, add an integration test instead of making the fake increasingly complex and inaccurate.

## 18. Criteria for Choosing Mocks vs. Real Implementations

Before mocking a dependency, ask:

1. Does the dependency have external side effects such as payments, emails, network, or writing shared data?
2. Is the dependency slow, unstable, or hard to reproduce in this test?
3. Is the test verifying that exact dependency/adapter itself? If so, mocking it defeats the purpose.
4. Can a small fake with sufficiently accurate semantics be used?
5. If the real implementation runs, are time and setup costs reasonable?
6. Does mocking force the test to know too much about internal ordering or call counts?
7. Does another test layer verify the real contract between components?

Decisions should rest on boundaries and test goals, not absolutes like "mock every dependency" or "never mock".

## 19. Mistakes to Avoid

- Mocking every injected class solely because the constructor takes dependencies.
- Mocking pure mappers/validators and claiming mapping/validation works.
- Asserting only `toHaveBeenCalled()` without verifying business outcomes.
- Asserting call order even when order does not affect the contract.
- Asserting call counts of internal helpers with no performance or side-effect requirement.
- Using fake repositories to replace integration tests for transactions or constraints.
- Spying on side-effecting methods while forgetting to replace or clean up.
- Calling `clearAllMocks` expecting mock implementations to be restored.
- Mocking the HTTP adapter inside the very test meant to verify serialization and request contracts.
- Removing all interaction assertions, including critical ones like charges, audits, or event publishing.
- Refactoring tests and implementations simultaneously without a baseline, making it hard to know what made tests pass.

## 20. Test Review Checklist

- [ ] Test describes a clear behavior or contract.
- [ ] Mocks have a specific purpose and sit at appropriate boundaries.
- [ ] Pure logic and lightweight internal collaborators run for real where reasonable.
- [ ] Assertions prioritize meaningful outputs/state.
- [ ] Interaction assertions are kept only for side effects or contracts needing protection.
- [ ] Implementation detail call order or counts are not asserted unnecessarily.
- [ ] Fakes have sufficiently accurate semantics and do not mistakenly replace integration tests.
- [ ] Spies/mocks are restored/reset within the right scope, without leaking to other tests.
- [ ] Integration/contract tests exist for critical adapters and dependencies.
- [ ] Tests still catch relevant mapping, wiring, serialization, and validation bugs.
- [ ] Tests are readable, setup is concise, and failure messages pinpoint the wrong condition.
- [ ] Runtime and stability do not degrade after refactoring.

Reducing over-mocking and avoiding unnecessary interaction verification makes tests resilient to refactoring while still protecting truly important side effects. Using stubs to steer inputs, fakes to model state, mocks at external boundaries, and assertions on observable behavior keeps the test suite reflecting how the system works rather than merely how the code happens to be written.
