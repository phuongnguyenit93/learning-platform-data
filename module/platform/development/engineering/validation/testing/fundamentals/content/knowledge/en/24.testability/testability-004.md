# Explicit Dependencies Define Test Boundaries

**Chapter:** Testability  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a dependency is and why hidden dependencies make a component hard to test.
2. Identify databases, networks, filesystems, time, random numbers, environment variables, and global state as sources of dependency.
3. Distinguish explicit dependencies from hidden dependencies in function signatures, constructors, and initialization flows.
4. Use dependency injection to supply appropriate collaborators for production and tests.
5. Define test boundaries via interfaces, ports, adapters, and composition roots.
6. Separate pure business logic from I/O operations and side effects.
7. Use stubs, fakes, mocks, or real implementations at the exact scope requiring verification.
8. Control clocks, randomness, networks, and filesystems so tests are repeatable.
9. Identify service locators, global singletons, and constructors with too many responsibilities.
10. Incrementally improve testability while preserving system behavior.

## 1. What Is a Dependency?

A software component rarely operates in complete isolation. An order total calculation function may need a price list; a checkout service needs inventory and a payment gateway; a file processor needs a filesystem; an expiration task needs to know the current time.

The components or resources that a component needs to use are called **dependencies**. A dependency can be:

- Another object or module.
- An external API or service.
- A database, cache, message broker, or filesystem.
- The system clock or a random number generator.
- Configuration, environment variables, or secrets.
- Shared in-memory state.
- A library or runtime providing capabilities.

For example, `OrderService` needs to save orders and request payments. If those two capabilities are invoked directly inside the service, the service depends on the concrete implementations of the database and payment SDK.

Dependencies are not inherently bad. Real-world software always requires collaboration between components. Problems arise when dependencies are not made explicit, are hard to substitute, are hard to observe, or force tests to start up too much of the system outside the target under test.

## 2. Explicit Dependencies vs. Hidden Dependencies

### 2.1. Explicit Dependencies

An explicit dependency is declared where the component needs it. Readers can look at a function signature, constructor, or initialization config to see what the component requires.

Example:

~~~typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway
  ) {}
}
~~~

Looking at the constructor, we know `CheckoutService` needs a place to save orders and a payment gateway. Tests can supply a fake repository and a stub gateway. The real application can supply adapters connecting to the database and provider.

### 2.2. Hidden Dependencies

A hidden dependency is fetched from somewhere else without being reflected in the component's signature. Example:

~~~typescript
class CheckoutService {
  async checkout(order: Order) {
    const db = GlobalDatabase.instance();
    const payment = await PaymentSdk.charge(order.total);
    const now = new Date();
    await db.orders.insert({ ...order, createdAt: now });
    return payment;
  }
}
~~~

The snippet above has several dependencies:

- Global database singleton.
- Static Payment SDK.
- System clock.
- Configuration and connections used by those singletons.

Yet the constructor exposes none of those dependencies. When writing tests, testers must figure out how to replace global state, SDK configuration, or real connections.

### 2.3. Comparison

| Aspect | Explicit Dependency | Hidden Dependency |
|---|---|---|
| Readability | Shows what the component needs | Must read deep into the implementation |
| Substitution in tests | Can pass stubs/fakes | Often requires monkey patching or global resets |
| Isolation | Easy to define boundaries | Easily pulls in many other components |
| Repeatability | Can control clocks, data, clients | Easily depends on machine and environment |
| Maintainability | Changing adapters barely affects logic | Infrastructure details leak into business logic |
| Initialization | Composition root is responsible | Component looks up or creates dependencies itself |

### 2.4. Not Every Value Needs Injection

There is no need to turn every constant or local value into a dependency. Only extract a boundary when a component collaborates with external resources, has its own lifecycle, produces side effects, or needs substitution/control in tests.

For example, adding two numbers does not need a service or dependency injection. A small pure function can be tested directly.

## 3. How Do Dependencies Affect Testability?

Testability is the ease of setting up conditions, triggering behavior, observing results, and isolating the cause when a test fails.

An easily testable component usually has:

- Identifiable inputs and dependencies.
- Behavior triggerable without starting the entire system.
- Observable results and side effects.
- Dependencies replaceable by test doubles when appropriate.
- Before/after state that can be set up and cleaned up.
- Failures reproducible under the same conditions.

When dependencies are hidden or overly tightly coupled, tests can run into problems:

1. **Starting too much:** unit tests must open a database or call the Internet.
2. **Unstable results:** dependence on real time, shared data, or external services.
3. **Hard to create rare scenarios:** not easy to simulate timeouts, network errors, or special responses.
4. **Hard to observe:** cannot tell whether a call happened or which side effects were produced.
5. **Hard to diagnose:** tests fail across many components simultaneously.
6. **Hard to maintain:** changing an SDK or storage forces edits to business logic.

Explicit dependencies help define boundaries: what must be tested for real, what can be substituted, and what must be observed separately.

## 4. What Is Dependency Injection?

**Dependency Injection (DI)** is providing dependencies to a component from the outside rather than having the component locate or construct all of its dependencies itself.

DI is not a specific framework. It is a design principle. It can be implemented via constructors, function parameters, properties, or dependency configuration containers.

### 4.1. Constructor Injection

Constructor injection passes dependencies when creating an object:

~~~typescript
interface Clock {
  now(): Date;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

class CreateOrderService {
  constructor(
    private readonly repository: OrderRepository,
    private readonly clock: Clock
  ) {}

  async create(input: CreateOrderInput): Promise<Order> {
    const order = buildOrder(input, this.clock.now());
    await this.repository.save(order);
    return order;
  }
}
~~~

Advantages:

- Required dependencies are shown immediately upon instantiation.
- The object is never in a state missing dependencies after the constructor finishes.
- Tests can provide a fake clock and fake repository.
- Readers see the service's main collaborators.

Constructor injection is usually the right choice for dependencies that are required and stable throughout the object's lifecycle.

### 4.2. Function Parameter Injection

For small functions, passing dependencies via parameters can be simpler:

~~~typescript
type ExchangeRateProvider = {
  getRate(from: string, to: string): Promise<number>;
};

async function convertMoney(
  amount: number,
  from: string,
  to: string,
  rates: ExchangeRateProvider
): Promise<number> {
  const rate = await rates.getRate(from, to);
  return amount * rate;
}
~~~

Tests pass a fake provider returning a known rate. There is no need to create a container or service object if a function suffices.

### 4.3. Property Injection

Property injection assigns dependencies after an object is created. This can be helpful with frameworks or optional dependencies, but easily leaves objects in an unready state.

If a dependency is required, constructor injection is generally safer and clearer. If a property can remain unassigned, tests must verify both the missing-dependency state and its corresponding behavior.

### 4.4. Method Injection

Method injection passes a dependency needed only for one specific operation:

~~~typescript
class ReportService {
  async export(report: Report, storage: FileStorage): Promise<string> {
    const content = renderReport(report);
    return storage.write(content);
  }
}
~~~

This fits when a dependency does not need to be retained for the entire object lifecycle. However, if many methods need the same dependency, constructor injection can make the API cleaner.

## 5. Defining Boundaries with Interfaces, Ports, and Adapters

An interface describes what a component needs, without necessarily describing how the outside implements it.

### 5.1. Ports

In the ports and adapters architecture (also known as hexagonal architecture), a **port** is a contract that application logic uses to communicate with an external capability or use case.

Example:

~~~typescript
interface InventoryPort {
  reserve(productId: string, quantity: number): Promise<ReservationResult>;
}

interface PaymentPort {
  authorize(input: PaymentInput): Promise<PaymentResult>;
}
~~~

`CheckoutService` only needs to know how to call `reserve` and `authorize`. It does not need to know whether the provider uses HTTP, a message queue, or an SDK.

### 5.2. Adapters

Adapters implement ports using specific technologies:

- `PostgresOrderRepository` stores orders in PostgreSQL.
- `HttpPaymentGateway` calls the provider's API.
- `InMemoryInventoryFake` holds inventory in memory for tests.
- `FixedClock` returns a fixed point in time.

Adapters can be swapped without altering business rules, as long as they uphold the contract.

### 5.3. Boundary Diagram

~~~mermaid
flowchart LR
    A["CheckoutService"] --> P1["InventoryPort"]
    A --> P2["PaymentPort"]
    A --> P3["OrderRepository"]
    P1 --> I1["Inventory API Adapter"]
    P1 --> F1["Inventory Fake"]
    P2 --> I2["HTTP Payment Adapter"]
    P2 --> F2["Payment Stub"]
    P3 --> I3["Database Adapter"]
    P3 --> F3["In-memory Repository"]
~~~

In tests, we can verify `CheckoutService` logic with fakes/stubs. In integration tests, we use real adapters pointing to a database or sandbox. Each approach answers a different question.

### 5.4. Contracts Need to Be Explicit

An interface is more than a list of methods. You must understand:

- Valid and invalid inputs.
- Success and error results.
- Possible timeouts or exceptions.
- Idempotency if applicable.
- Data and state rules.
- Thread-safety or concurrency if relevant.

If fakes and real adapters behave differently, tests using fakes can create a false sense of security. Verify contracts where appropriate and keep integration tests for real adapters.

## 6. Composition Root: Where Dependencies Are Assembled

If every component creates its own dependencies, configuration and lifecycles scatter everywhere. The **composition root** is the central place that initializes the application and wires interfaces to concrete implementations.

Example:

~~~typescript
const database = new PostgresDatabase(config.databaseUrl);
const orderRepository = new PostgresOrderRepository(database);
const paymentGateway = new HttpPaymentGateway(config.paymentBaseUrl, paymentClient);
const clock = new SystemClock();

const checkoutService = new CheckoutService(
  orderRepository,
  inventoryAdapter,
  paymentGateway,
  clock
);
~~~

In a test environment, the composition root can assemble:

~~~typescript
const checkoutService = new CheckoutService(
  new InMemoryOrderRepository(),
  new InventoryFake({ "product-1": 5 }),
  new PaymentStub({ outcome: "APPROVED" }),
  new FixedClock("2026-12-14T09:00:00Z")
);
~~~

### 6.1. Responsibilities of the Composition Root

- Read environment-specific configuration.
- Instantiate appropriate implementations.
- Supply dependencies to components.
- Manage lifecycles and resource shutdown.
- Keep business logic out of the initialization step.

### 6.2. Do Not Turn the Composition Root into a Service Locator

A composition root knows concrete implementations and wires them together. A service locator lets any component arbitrarily query a global registry to pull dependencies. These two are different.

A composition root centralizes wiring; a service locator usually hides dependencies at the usage site.

## 7. Dependencies Commonly Needing Control in Tests

Databases and external APIs are not the only dependencies. Less obvious sources can also make tests unstable.

### 7.1. Time and Timezones

Code calling the system clock directly depends on when the machine runs. Tests verifying expired tokens, promotion dates, or SLAs can vary over time.

Extract the clock as a dependency:

~~~typescript
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}

  now(): Date {
    return new Date(this.instant);
  }
}
~~~

Tests can freeze time right before, at, or after the expiration mark.

### 7.2. Random Numbers and IDs

If code directly calls a random number generator or UUID generator, tests may be hard to reproduce or unable to predict IDs.

An `IdGenerator` or `RandomSource` can be passed in:

~~~typescript
interface IdGenerator {
  next(): string;
}

class FixedIdGenerator implements IdGenerator {
  private index = 0;
  next(): string {
    this.index += 1;
    return "test-id-" + this.index;
  }
}
~~~

Production uses a real generator; tests use a deterministic generator. For property-based testing or fuzzing, seeds can reproduce input sequences.

### 7.3. Filesystem

A function reading files directly from disk depends on paths, permissions, encoding, and existing contents on the test runner machine. Define `FileStorage` or `FileReader` to pass read/write sources.

Test logic with fake storage; separate integration tests verify the filesystem adapter using temporary directories.

### 7.4. Network and HTTP Clients

Wrap HTTP clients behind an interface or adapter. Test logic with stub responses; test adapters with contract and sandbox tests. Never let unit tests make unintended calls to the Internet.

### 7.5. Environment Variables and Configuration

Code reading environment variables in many places creates hidden dependencies and forces tests to mutate global state. Read configuration once at the composition root, validate it, and pass an immutable configuration object to components that need it.

### 7.6. Locale and Timezone

Number, currency, date, and string formatting can vary with machine locale/timezone. Put locales or formatters at boundaries when they affect business outcomes or rendered content.

### 7.7. Caches, Queues, and Shared State

Caches, queues, static collections, or singletons can retain data from prior tests. Define lifecycles, reset procedures, and isolation levels. If the goal is to test a real cache or broker, use dedicated integration tests rather than accidentally pulling them into every unit test.

## 8. Separating Pure Logic from Side Effects

A pure function always returns the same output for the same inputs and mutates no external state. Pure functions are easy to test because they require no database, network, or clock setup.

### 8.1. Example of Logic Mixed with I/O

~~~typescript
async function calculateOrderTotal(orderId: string): Promise<number> {
  const order = await database.orders.find(orderId);
  const taxRate = await http.getTaxRate(order.region);
  const total = order.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0
  );
  return total * (1 + taxRate);
}
~~~

This function reads the database, calls HTTP, and performs calculations all at once. Testing the formula requires a database and HTTP or global patching.

### 8.2. Extracting the Calculation

~~~typescript
type OrderLine = { price: number; quantity: number };

function calculateSubtotal(lines: OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.price * line.quantity,
    0
  );
}

function calculateTotal(subtotal: number, taxRate: number): number {
  return subtotal * (1 + taxRate);
}
~~~

Calculation logic can be tested with concrete inputs, including boundary values and invalid data. Fetching data and calling the tax service are tested at separate boundaries.

### 8.3. Functional Core, Imperative Shell

A common organization pattern:

- **Functional core:** pure business logic, calculations, decisions, and state transitions.
- **Imperative shell:** receiving requests, reading/writing databases, calling APIs, emitting events, and managing side effects.

This model does not force every system to be completely pure. The goal is to keep business decisions easy to test while placing I/O at boundaries that can be swapped and verified independently.

## 9. Using Test Doubles for the Right Purpose

When dependencies are declared via interfaces, tests can provide substitute implementations. Implementations used in tests are commonly called test doubles.

| Type | Role | Example |
|---|---|---|
| Dummy | Passed in but never actually used | Empty object for a required parameter |
| Stub | Returns predefined results | `PaymentStub` returning `APPROVED` |
| Fake | Has a simple working implementation | In-memory repository |
| Mock | Records/verifies interactions | Check gateway was called exactly once |
| Spy | Records calls while running real behavior | Spy logger or notifier |

### 9.1. Stubs for Outcomes

~~~typescript
const payment = new PaymentStub({
  outcome: "DECLINED"
});

const result = await checkoutService.checkout(order);

expect(result.status).toBe("PAYMENT_DECLINED");
~~~

Stubs help verify how logic handles a specific dependency outcome.

### 9.2. Fakes for State

~~~typescript
const repository = new InMemoryOrderRepository();
await repository.save(order);

const loaded = await repository.findById(order.id);
expect(loaded).toEqual(order);
~~~

Fakes are useful when multiple operations against a simple model are needed. However, an in-memory fake does not prove real database transactions or locking.

### 9.3. Mocks for Meaningful Interactions

~~~typescript
expect(paymentGateway.authorize).toHaveBeenCalledWith(
  expect.objectContaining({
    orderId: order.id,
    idempotencyKey: order.paymentKey
  })
);
~~~

Only verify interactions when making that call is an essential part of the contract. Do not assert on every internal call or business-irrelevant implementation order.

### 9.4. Do Not Mock Everything

Excessive mocking can make tests merely confirm that code was written a certain way. Tests may pass while the component fails when wired together for real.

Combine:

- Unit tests with fakes/stubs for logic.
- Contract tests for interfaces and adapters.
- Integration tests for critical boundaries.
- A few E2E tests for key journeys.

## 10. Service Locators, Global Singletons, and Hard-to-Test Coupling Patterns

### 10.1. Service Locator

Example:

~~~typescript
class InvoiceService {
  create(invoice: Invoice) {
    const repository = Container.resolve(InvoiceRepository);
    repository.save(invoice);
  }
}
~~~

The dependency does not appear in the constructor or parameters. Tests must configure the global container and ensure no other test alters the registry.

Solution: receive the repository via constructor or method parameter. Containers should only be used at the composition root for wiring.

### 10.2. Global Singletons

Singletons can make sense for certain application-scoped resources, but if business logic accesses singletons directly, tests struggle to substitute them and can leak state between tests.

Solution: wrap needed capabilities behind interfaces and pass them into components. Manage singletons at the composition root or infrastructure boundary.

### 10.3. Static Methods with Side Effects

Pure static methods such as currency calculations are easy to test. But static methods making network calls or reading global configuration create hidden dependencies.

There is no need to ban every static method. Distinguish pure computations from I/O operations.

### 10.4. Constructors That Initialize Infrastructure

If a constructor opens databases, reads secrets, and starts HTTP clients on its own, a test wanting to check one simple rule must spin up infrastructure.

Constructors should accept pre-created dependencies and focus on establishing valid object state. Opening connections, reading configuration, and managing resources belong to the composition root or adapters.

### 10.5. Mutable Shared State

Static variables mutable across tests, unreset caches, or shared registries make results depend on execution order. Reduce mutable state, isolate instances, and provide clear reset mechanisms for integration tests.

## 11. Determining Appropriate Test Boundaries

Not every dependency needs replacement in every test type. Choose boundaries by objective.

| Objective | Dependencies to Use | What Is Verified |
|---|---|---|
| Pricing logic | Direct inputs | Calculation rules |
| Checkout orchestration | Fake repository, stub payment/inventory | Decision sequence and result handling |
| Repository adapter | Real test database or isolated container | Mapping, queries, transactions |
| HTTP payment adapter | HTTP stub server or sandbox | Serialization, status mapping, auth, and contracts |
| Clock-sensitive service | Fixed clock | Behavior before/at/after deadlines |
| File processor | Fake storage for logic; temp directory for adapter | Processing rules and I/O |
| Event consumer | Fake publisher or test broker | Event handling, retries, and idempotency |
| E2E journey | Integrated dependencies in test environment | Cross-system outcome |

### 11.1. Rules for Choosing Boundaries

Ask:

1. Which logic does the test need to prove?
2. Which dependencies lie outside that logic?
3. Which parts need real behavior for valid evidence?
4. Which parts can be replaced by test doubles without losing meaning?
5. Is a complementary contract/integration test needed?

### 11.2. Do Not Fake the Thing You Need to Verify

If the goal is to test SQL queries, you cannot just mock the repository. If the goal is to test HTTP serialization, do not just mock the method above the HTTP client. If the goal is to verify a real payment provider accepts the request, an internal stub is not enough.

Choose boundaries so the dependency under verification remains real in the corresponding test.

## 12. Designing Dependencies to Test Errors and Rare Scenarios

Explicit dependencies let tests proactively generate responses that are hard to trigger in real environments.

### 12.1. Timeouts and Network Errors

A stub gateway can be configured to:

- Return `APPROVED`.
- Return `DECLINED`.
- Return `PENDING`.
- Throw a timeout.
- Return `429` or `503`.
- Return a schema-invalid response.

Tests can verify checkout preserves appropriate state, retries per policy, and creates no duplicate charges.

### 12.2. Time Boundaries

With `FixedClock`, verify:

- One second before deadline.
- Exact expiration time.
- One second after deadline.
- Across midnight or date rollover.
- Points across different timezones.

No need to alter the OS clock or wait in real time for expiration.

### 12.3. Randomness and Hard-to-Reproduce Bugs

Pass `RandomSource` or a fixed seed to reproduce inputs. When using property-based testing, save the seed and shrunk input so failing cases can be rerun.

### 12.4. Filesystem Errors

Fake storage can simulate:

- File not found.
- Read permission denied.
- Out of disk space.
- Empty contents.
- Mid-write failure.

Integration tests with temporary directories verify the adapter handles real paths, encodings, and permissions.

## 13. Practical Example: Improving `CheckoutService`

### 13.1. Hard-to-Test Version

~~~typescript
class CheckoutService {
  async checkout(input: CheckoutInput) {
    const stock = await InventorySdk.getStock(input.productId);
    if (stock < input.quantity) {
      throw new Error("Out of stock");
    }

    const payment = await PaymentSdk.charge(input.total);
    await GlobalDb.orders.insert({
      ...input,
      paymentId: payment.id,
      createdAt: new Date()
    });
  }
}
~~~

Issues:

- `InventorySdk`, `PaymentSdk`, and `GlobalDb` are accessed directly.
- Time is fetched from the system.
- Dependency outcomes cannot be easily supplied.
- Logic tests must configure global SDKs and databases.
- Failures can depend on network, credentials, and environment.
- States and side-effect ordering are hard to observe without spinning up infrastructure.

### 13.2. Declaring Required Ports

~~~typescript
interface InventoryPort {
  available(productId: string): Promise<number>;
}

interface PaymentPort {
  charge(input: {
    amount: number;
    idempotencyKey: string;
  }): Promise<{ id: string; status: "APPROVED" | "DECLINED" }>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface Clock {
  now(): Date;
}
~~~

### 13.3. Logic Using Explicit Dependencies

~~~typescript
class CheckoutService {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orders: OrderRepository,
    private readonly clock: Clock
  ) {}

  async checkout(input: CheckoutInput): Promise<Order> {
    const available = await this.inventory.available(input.productId);
    if (available < input.quantity) {
      throw new OutOfStockError(input.productId);
    }

    const payment = await this.payments.charge({
      amount: input.total,
      idempotencyKey: input.idempotencyKey
    });

    if (payment.status !== "APPROVED") {
      throw new PaymentDeclinedError();
    }

    const order = {
      ...input,
      paymentId: payment.id,
      status: "PAID" as const,
      createdAt: this.clock.now()
    };

    await this.orders.save(order);
    return order;
  }
}
~~~

This is a simplified example to illustrate boundaries. Real systems also need transactions, reservations, indeterminate payment states, compensation, and idempotency per contract.

### 13.4. Testing with Substituted Dependencies

~~~typescript
const inventory = {
  available: async () => 5
};

const payments = {
  charge: async () => ({ id: "pay-test-1", status: "APPROVED" as const })
};

const orders = new InMemoryOrderRepository();
const clock = new FixedClock(new Date("2026-12-14T09:00:00Z"));

const service = new CheckoutService(inventory, payments, orders, clock);
const result = await service.checkout({
  productId: "product-test-1",
  quantity: 2,
  total: 200000,
  idempotencyKey: "checkout-test-1"
});

expect(result.status).toBe("PAID");
expect(result.createdAt.toISOString()).toBe("2026-12-14T09:00:00.000Z");
expect(await orders.findById(result.id)).toEqual(result);
~~~

### 13.5. Additional Tests

| Condition | Substituted Dependency | Expected |
|---|---|---|
| Insufficient stock | Inventory returns quantity below requested | Throws `OutOfStockError`, does not call payment |
| Payment `DECLINED` | Payment returns `DECLINED` | Does not save order as `PAID` |
| Payment timeout | Payment rejects Promise due to timeout | State handled per policy, no arbitrary new transaction created |
| Order save fails | Repository throws error | Compensation/reconciliation handled per design |
| Fixed point in time | `FixedClock` | `createdAt` matches provided timestamp |

Each test verifies one main objective. Separate integration tests must verify repository and payment adapters against a real test environment.

## 14. Common Mistakes When Designing Dependencies

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Calling SDKs directly in business logic | Hard to swap and hard to test | Put adapters behind interfaces |
| Reading environment variables everywhere | Hidden config and machine-dependent tests | Load config at composition root |
| Calling system clock directly | Time tests hard to reproduce | Pass `Clock` |
| Generating random IDs inside logic | Hard to control and reproduce | Pass `IdGenerator` |
| Stateful global singletons | Tests leak state | Pass dependencies and manage lifecycles |
| Using service locators in every class | Dependencies are hidden | Constructor/function injection |
| Mocking the whole system | Tests only check configured mocks | Keep integration/contract tests for key boundaries |
| Fake differs from real contract | False-positive test passes | Verify contracts and real adapters |
| Constructor opens connections | Expensive test setup and side effects | Move wiring to composition root |
| Overly broad interfaces | Fakes must implement many unrelated methods | Split interfaces by needed roles |
| Passing too many scattered dependencies | Hard-to-read constructors, high coupling | Group sensibly by capability or context |
| Global default dependencies | Hard for tests to know which implementation is used | Configure explicitly at composition root |

## 15. Steps to Improve a Hard-to-Test Component

Rewriting the whole architecture is unnecessary. Improve incrementally:

1. **Observe current state:** list network, database, filesystem, clock, random, and global state calls.
2. **Identify test objective:** choose a rule or behavior that is currently hard to verify.
3. **Extract pure logic:** move independent calculations and decisions away from I/O.
4. **Declare small ports/interfaces:** describe only capabilities the component truly needs.
5. **Pass dependencies:** use constructors or function parameters.
6. **Create minimal test doubles:** stubs for outcomes, fakes for state, mocks when interactions must be checked.
7. **Write branch tests:** success, rejection, timeout, and boundary scenarios.
8. **Keep real adapter tests:** verify mappings and contracts at boundaries.
9. **Assemble at the composition root:** select implementations per environment.
10. **Remove old access paths:** avoid keeping global access alongside injection without reason.

After each step, run existing tests and compare behavior. The goal is to change structure to increase testability without accidentally changing business rules.

## 16. Checklist for Assessing Explicit and Testable Dependencies

### Identifying Dependencies

- [ ] Databases, networks, filesystems, clocks, randomness, config, and shared state are listed.
- [ ] Required vs. optional dependencies are known.
- [ ] Who creates, owns, and closes resources is known.
- [ ] Potential side effects are known.

### Boundary Design

- [ ] Important dependencies appear in constructors or appropriate parameters.
- [ ] Interfaces/ports reflect component needs.
- [ ] Business logic does not depend on specific SDKs or storage unnecessarily.
- [ ] I/O and side effects reside in adapters or appropriate boundaries.
- [ ] Composition root is responsible for assembling implementations.

### Testability

- [ ] Stubs/fakes can be provided for logic tests.
- [ ] Clocks and randomness can be controlled when needed.
- [ ] Tests can observe state and side effects.
- [ ] Contract/integration tests exist for key adapters.
- [ ] No unintended Internet or production calls occur.
- [ ] Tests are independent, repeatable, and properly clean up state.

## 17. Applied Exercises

### Exercise 1 — Find Hidden Dependencies

**Scenario:** A `generateInvoice` function reads environment variables, fetches current time, queries the database, and writes a PDF file.

List the dependencies and propose boundaries.

**Answer hint:**

- Config: pass a validated configuration object.
- Clock: pass a `Clock`.
- Database: pass an `InvoiceRepository`.
- File output: pass `FileStorage` or `PdfWriter`.
- Invoice content construction logic: extract into a pure function receiving data and returning content.
- Test logic with fixed inputs; test database and file adapters separately.

### Exercise 2 — Choose Injection Style

**Scenario:** A service always needs a repository and a clock across all operations. An export function only needs storage for that single call.

Choose how to pass dependencies.

**Answer hint:**

Constructor injection suits the repository and clock because they are required dependencies of the service. Method parameter injection suits storage if only one operation needs it and it does not need to be retained for the object's lifecycle.

### Exercise 3 — Fake or Integration Test?

**Scenario:** A team uses an in-memory repository to test order-saving logic, then claims the system guarantees transactions when two requests update concurrently.

Is this claim justified?

**Answer hint:**

No. An in-memory fake only proves the behavior of the fake and the logic using it. Transactions, isolation, and locking must be verified via integration tests with a real database or equivalent environment.

### Exercise 4 — Controlling Time

**Scenario:** Tests for a coupon expiring at 00:00 sometimes pass and sometimes fail depending on when they run.

Propose a solution.

**Answer hint:**

Make the clock a dependency and use `FixedClock`. Write tests for before, exactly at, and after the expiration mark. Define timezone and boundary rules in requirements; do not wait for the real clock or modify the test machine's clock.

## 18. Self-Check Questions

**Question 1.** What is an explicit dependency?  
**Answer:** A dependency declared where the component needs it, usually via constructor or function parameters, so it can be recognized and supplied intentionally.

**Question 2.** Is dependency injection a framework?  
**Answer:** No. It is a principle of supplying dependencies from outside; frameworks are just one way to assist wiring.

**Question 3.** What is the role of the composition root?  
**Answer:** Creating and assembling concrete implementations into components, managing configuration, and managing dependency lifecycles.

**Question 4.** Why should a clock be passed in when testing deadlines?  
**Answer:** To fix points in time and reproduce cases before, at, or after thresholds.

**Question 5.** Does a fake repository prove real database transactions?  
**Answer:** No. Integration tests with an appropriate database are required to verify transactions, locking, and isolation.

**Question 6.** Why shouldn't every dependency be mocked?  
**Answer:** Tests might only test simulations and miss mapping, contract, or wiring bugs among real components.

**Question 7.** When does a service locator become a problem?  
**Answer:** When components arbitrarily query a registry to fetch dependencies, hiding dependencies and making them hard to swap or isolate in tests.

## Key Takeaways

Dependencies are the components and resources a piece of software needs to perform its work. When dependencies are declared explicitly, readers know what a component needs, tests can supply appropriate implementations, and the team can identify boundaries needing verification.

Use constructors or function parameters to provide required dependencies; use ports/interfaces to decouple business logic from specific technologies; wire implementations at the composition root. Control clocks, randomness, filesystems, networks, and configurations when they affect outcomes. Separate pure logic from side effects, use test doubles purposefully, and keep integration tests for adapters requiring real verification.

You do not need to mock everything or create interfaces for every function. Choose boundaries based on testing objectives and required evidence. A well-testable design makes tests isolated, repeatable, easy to observe, and easy to diagnose while preserving the system's business behavior.
