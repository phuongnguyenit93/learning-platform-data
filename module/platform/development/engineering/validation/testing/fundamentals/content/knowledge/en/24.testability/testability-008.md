# Using Friction from Hard-to-Write Tests to Revisit Design

> **Learning Objectives:** After this lesson, learners will be able to (1) explain testability as the ability to create, control, and observe evidence about software behavior; (2) recognize signs that a hard-to-write test may stem from design, requirements, data, or environment; (3) analyze difficulties across controllability, observability, isolation, determinism, and diagnosability; (4) translate a test symptom into a verifiable design-review question; (5) apply dependency injection, seams, pure functions, adapters, and explicit state transitions when they solve real problems; (6) improve observability with logs, metrics, traces, correlation IDs, and structured errors; (7) avoid using tests as an excuse to expose internals or create unnecessary abstractions; and (8) plan testability improvements based on risk, cost, and obtained evidence.

This lesson belongs to the **Testability** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**. The module builds the software testing foundation from distinguishing *error – defect – failure*, *verification – validation*, testing levels, and testing types to test case design, data/environment preparation, choosing manual or automated testing, defect reporting, and risk-based coverage evaluation. This lesson focuses on an important feedback source in testing work: **when a test is persistently hard to design, set up, or diagnose, treat that as data to re-evaluate the system's design and boundaries**.

## 1. What Is Testability?

**Testability** is the degree of ease with which a system or component can be tested to determine whether it satisfies requirements. A system with good testability allows the team to:
- put the system into the state needed for testing;
- supply controlled inputs and dependencies;
- trigger behavior;
- observe outputs and side effects;
- determine pass/fail results;
- reproduce failures;
- isolate causes when a test fails.

Testability is not just being able to call a function in a unit test. It relates to software design, architecture, interfaces, data, environments, telemetry, and how the team understands requirements.

A feature can work properly in production yet be hard to verify if:
- it only starts when connected to dozens of services;
- it depends directly on system time;
- it creates unobservable side effects;
- state is held in singletons or global variables;
- errors are caught and ignored;
- there is no way to recreate data;
- requests from one test cannot be distinguished from another.

Conversely, a component with clear boundaries, injected dependencies, transparent state transitions, and observable results is usually easier to verify.

### 1.1. Testability Is Not Equal to Test Count

A project can have thousands of tests and still be hard to test if:
- tests depend on one another;
- tests only verify implementation details;
- assertions are weak;
- data and environments are unstable;
- failures cannot be diagnosed;
- critical flows lack independent oracles.

Good testability produces trustworthy evidence at reasonable cost. Test count is only a measure of size, not standalone proof of testability.

### 1.2. Testability Is a Property of the Whole Working System

When a test cannot run, the root cause can lie in many places:

| Area | Example Obstacle | First Question |
|---|---|---|
| Requirement | Vague expected result | Which rule defines the right outcome? |
| Software design | Logic and I/O mixed together | Can logic be tested without calling external systems? |
| API/interface | Cannot put system into required state | Is there a valid way to establish preconditions? |
| Data | Cannot recreate fixtures | Which data belongs to the test? |
| Environment | Unstable dependencies | Can dependencies be isolated or substituted? |
| Observation | Cannot tell what the system did | Are outputs, events, logs, or traces clear enough? |
| Test harness | Unreliable setup/cleanup | Can tests run independently and repeatably? |

Do not rush to conclude every difficulty is an architectural flaw. Identify the right layer of root cause before altering design.

## 2. Five Key Dimensions of Testability

The following five dimensions can serve as a review framework. They are interrelated yet help analyze specific issues.

### 2.1. Controllability

Can testers set inputs, states, and dependencies to required conditions?

Signs of low controllability:
- cannot create an account in a locked state;
- cannot simulate a payment timeout;
- must wait for a specific date to test expiration;
- cannot set a random seed;
- state only changes via a lengthy workflow;
- dependencies are instantiated directly inside components.

Improvements may include:
- passing dependencies via constructors or function parameters;
- using controlled factories or fixtures;
- providing admin/test-data APIs in test environments;
- abstracting clocks and random sources;
- performing state transitions via valid commands or fixtures.

### 2.2. Observability

Can testers determine which inputs a component received, which actions it performed, and which outputs it produced?

Signs of low observability:
- API returns only a generic error message;
- events lack correlation IDs;
- background jobs do not expose status;
- cannot tell whether a request failed at validation or authorization;
- no way to read final state;
- logs lack context or cannot be linked across services.

Improvements may include:
- structured outputs and error codes;
- clear event/state queries;
- logs with correlation IDs;
- appropriate metrics and traces;
- read-only diagnostic endpoints in controlled environments;
- failure reports containing actual, expected, and resource IDs.

### 2.3. Isolation

Can a behavior be verified without interference from other tests' state or external dependencies?

Signs of low isolation:
- tests share accounts or database records;
- one test must run after another;
- global configuration is mutated;
- side effects send real emails;
- caches and queues lack namespaces;
- cleanup can delete another worker's data.

Improvements:
- dedicated data per test/run;
- dependency injection and test doubles at right boundaries;
- transactions or dedicated containers when appropriate;
- cleanup by owner;
- avoiding global mutable state;
- keeping concurrency in dedicated tests when that is the behavior under test.

### 2.4. Determinism

Do equivalent inputs and conditions yield consistent results?

Signs of low determinism:
- relying on wall clocks;
- uncontrolled randomness;
- unguaranteed message ordering;
- timing-based tests;
- multiple workers contending over resources;
- external data changing over time.

Improvements:
- fake clocks for time-based logic;
- recordable random seeds;
- condition-based waits with deadlines;
- defining ordering contracts;
- dedicated namespaces and data;
- intentional error simulation.

### 2.5. Diagnosability

When a test fails, can the team quickly pinpoint the cause and reproduce the failure?

Signs of low diagnosability:
- only seeing test timeout;
- missing request/trace IDs;
- swallowed exceptions;
- logs omit before/after state;
- tests do not save seeds or input data;
- failures disappear on rerun without retaining artifacts.

Improvements:
- errors with types, codes, and context;
- linked logs/traces across services;
- saving secret-free test inputs and seeds;
- recording timestamps, workers, and resource IDs;
- retaining screenshots, responses, and traces on failure;
- classifying product, test, data, and environment failures.

## 3. When Tests Are Hard to Write, Treat Symptoms as Signals

Difficulty writing tests can point to an unclear design boundary. For example, if verifying a fee calculation rule requires launching a browser, database, payment provider, and email service, business logic may be too tightly coupled to I/O.

However, a hard-to-write test alone is not enough to conclude the design is wrong. Requirements may remain undecided, expected results may lack an independent source, the test framework may lack tooling, or the environment may not be ready.

### 3.1. Table Translating Symptoms into Review Questions

| Symptom When Writing/Running Tests | Possible Cause | Design Review Question |
|---|---|---|
| Must call real service to check a simple rule | Logic coupled to I/O | Can domain logic be separated from adapters? |
| Cannot set testing time | Hard-coded clock | Can a clock be passed to time-sensitive boundaries? |
| Test must create many unrelated records | Coupling or overly broad fixtures | Does the component carry too many responsibilities? |
| Must mock dozens of methods | Object has too many collaborators or overly chatty API | Are boundaries clear and dependencies at the right granularity? |
| Cannot tell why a request was rejected | Unstructured error handling | Can validation, authorization, and conflicts be distinguished? |
| Tests fail depending on order | Shared mutable state | Who owns state and who has cleanup authority? |
| Cannot reproduce random failures | Unobserved randomness/timing | Are seeds, clocks, and traces available to reproduce? |
| End-to-end tests are too slow | Testing every rule at high layers | Which rules can be tested at unit/API layers? |
| Cannot test a failure mode | Missing seam or fault injection | Can failures be simulated safely at boundaries? |
| Tests need to call private methods | Public behavior unobservable or logic encapsulated wrongly | Can it be verified through behavior or by extracting a domain function? |

This table generates hypotheses to investigate, not a list of automatic refactoring orders.

### 3.2. Recording Testing Friction

When encountering obstacles, record:
- test objective;
- behavior needing verification;
- required setup;
- dependencies that must start;
- uncontrollable actions;
- unobservable outputs;
- setup and execution time;
- irreproducible failures;
- what had to be mocked;
- confirmed root cause after investigation.

A concrete note like “to test the fee policy, tests must call the payment sandbox because the service instantiates the client directly” is far more useful than a generic remark “code is hard to test”.

### 3.3. Distinguish Causes Before Fixing

Classify into:
1. **Requirement gap:** missing rule or expected result.
2. **Oracle gap:** no independent source to determine expected outcome.
3. **Design gap:** unclear responsibilities, boundaries, or dependencies.
4. **Environment gap:** missing environment, permissions, or data.
5. **Harness gap:** issues with framework, fixtures, or cleanup.
6. **Observation gap:** missing outputs, events, logs, or traces.

Only change architecture when evidence shows the issue lies in design. If the cause is requirements, clarify rules; if environment, improve setup; if harness, fix test infrastructure.

## 4. Designing Substitutable Dependencies at Boundaries

One way to improve testability is placing external dependencies behind an interface or boundary with clear responsibilities. Business components receive dependencies via constructors or function parameters rather than creating them mid-logic.

### 4.1. Hard-to-Test Design

~~~ts
class CheckoutService {
  async checkout(order: Order) {
    const client = new PaymentHttpClient(process.env.PAYMENT_URL!);
    const response = await client.charge(order.total);

    await database.orders.update(order.id, {
      status: response.approved ? "paid" : "payment_failed"
    });

    return response;
  }
}
~~~

Issues:
- service instantiates the HTTP client itself;
- reads environment variables directly;
- accesses global database;
- hard to swap provider responses;
- hard to test logic when provider is unavailable;
- orchestration, communication, and persistence responsibilities are mixed together.

### 4.2. Passing Dependencies via Constructor

~~~ts
interface PaymentGateway {
  charge(amount: Money): Promise<PaymentResult>;
}

interface OrderRepository {
  updateStatus(id: string, status: OrderStatus): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly gateway: PaymentGateway,
    private readonly orders: OrderRepository
  ) {}

  async checkout(order: Order) {
    const payment = await this.gateway.charge(order.total);

    const status = payment.approved
      ? "paid"
      : "payment_failed";

    await this.orders.updateStatus(order.id, status);

    return { payment, status };
  }
}
~~~

The service does not need to know the concrete HTTP client or database engine. Tests can supply a stub gateway and fake repository to verify orchestration rules.

In integration tests, the team passes the real adapter and real repository. The same component is verified at multiple layers.

### 4.3. Interfaces Must Represent Meaningful Contracts

Do not create interfaces solely so every class can be mocked. Interfaces are valuable when they express boundaries with clear semantics:
- `PaymentGateway`;
- `BookingRepository`;
- `Clock`;
- `MessagePublisher`;
- `IdentityProvider`.

An overly broad interface with dozens of methods may simply shift coupling to another abstraction. Design around the roles consumers actually need.

### 4.4. Dependency Injection Does Not Require a Framework

Dependency injection can be as simple as passing objects into constructors or functions. There is no need to introduce a complex container into a small project when explicit initialization suffices.

The goal is making dependencies explicit, substitutable, and lifecycle-bounded.

## 5. Separating Pure Logic from Side Effects

A **pure function** is a function whose outcome depends solely on its inputs, mutates no external state, and creates no observable side effects beyond its return value.

Pure logic is generally easy to test:
- calculating fees;
- checking age eligibility;
- determining state;
- allocating discounts;
- evaluating permissions against normalized claims;
- transforming data.

### 5.1. Logic and I/O Mixed

~~~ts
async function calculateShipping(order: Order) {
  const config = await fetchShippingConfig();
  const now = new Date();
  const zone = process.env.DEFAULT_ZONE;

  if (order.total > config.freeShippingThreshold) {
    await sendAuditEvent(order.id);
    return 0;
  }

  return order.weight * config.rate;
}
~~~

This function:
- fetches config over the network;
- reads the clock;
- reads environment variables;
- emits an event;
- performs calculations.

To test the calculation, tests must deal with many unrelated dependencies.

### 5.2. Extracting Policy into a Pure Function

~~~ts
type ShippingPolicy = {
  freeShippingThreshold: Money;
  ratePerKg: Decimal;
};

function calculateShipping(
  order: Order,
  policy: ShippingPolicy
): Money {
  if (order.total.gte(policy.freeShippingThreshold)) {
    return Money.zero(order.currency);
  }

  return Money.fromDecimal(
    order.weightKg.multiply(policy.ratePerKg),
    order.currency
  );
}
~~~

The outer orchestration layer can:
1. read policy;
2. call the pure function;
3. save the result;
4. emit an event if needed.

Tests of the pure function need no database, network, or clock. Separate integration tests verify side effects and proper ordering.

### 5.3. Do Not Force Every Piece of Logic into a Pure Function

Not every behavior can or should be pure:
- updating databases;
- sending messages;
- issuing IDs;
- handling concurrency;
- reading provider status.

Separate decision logic from execution when doing so clarifies boundaries. Do not create many tiny layers merely to follow an architectural style.

## 6. Clarifying State Transitions and Invariants

An explicit state machine or state model makes tests easier to design because:
- valid states are enumerated;
- transitions have clear conditions;
- final states can be observed;
- invalid transitions can be tested;
- test data can be constructed from deterministic states.

### 6.1. Booking State Example

~~~mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Confirmed: payment approved
  Draft --> Cancelled: user cancels
  Confirmed --> Cancelled: cancellation allowed
  Confirmed --> Completed: appointment finished
  Draft --> PaymentPending: provider timeout
  PaymentPending --> Confirmed: reconciliation approved
  PaymentPending --> Cancelled: payment rejected
~~~

This is an illustrative diagram. Real rules must be confirmed from requirements.

### 6.2. Writing Tests by Transition

Examples:
- `Draft` + payment approved → `Confirmed`.
- `Draft` + user cancel → `Cancelled`.
- `Confirmed` + completion event → `Completed`.
- `Completed` + cancel request → reject or handle per policy.

Each test needs:
- initial state;
- command/event;
- conditions;
- expected state;
- side effects;
- invariants that must hold.

### 6.3. Invariants Make Oracles Clearer

Invariant examples:
- a booking must not hold two final states simultaneously;
- one slot must not have two confirmed bookings;
- one payment ID can only link to one order per contract;
- balances must not go negative;
- one idempotency key must not create two transactions.

Invariants let tests verify correctness without depending on a specific sequence of internal method calls.

## 7. Designing Controllability for Time, Randomness, and IDs

Clocks, randomness, and ID generators are common sources of nondeterminism. When hard-coded, tests often have to wait or rely on unpredictable results.

### 7.1. Passing a Clock

~~~ts
interface Clock {
  now(): Instant;
}

class SystemClock implements Clock {
  now(): Instant {
    return Instant.fromDate(new Date());
  }
}

class FakeClock implements Clock {
  constructor(private current: Instant) {}

  now(): Instant {
    return this.current;
  }

  advance(duration: Duration): void {
    this.current = this.current.plus(duration);
  }
}
~~~

Production uses `SystemClock`. Tests use `FakeClock` to check:
- before/at/after expiry;
- retry schedules;
- reminder schedules;
- state transition dates;
- grace periods.

There is no need for a fake clock in every function. Introduce it only where time is a meaningful dependency.

### 7.2. Controlling Randomness

If an algorithm uses randomness:
- pass the random source;
- allow seeding in tests;
- log seeds on failure;
- check properties or distributions rather than a single fixed output if the algorithm is nondeterministic.

Do not weaken production randomness just to make tests easy. Test seams must not degrade security or necessary randomness.

### 7.3. ID Generators

An ID generator can be passed when IDs affect expected results or need reproducibility:
- tests use deterministic IDs;
- production uses appropriate UUIDs/sequences;
- do not allow fake IDs to be accepted via public endpoints;
- integration tests still verify real constraints and uniqueness.

## 8. Improving Observability and Diagnosability

A system can run properly yet be hard to verify without suitable observation mechanisms. Observability must be designed around critical behaviors and operational boundaries.

### 8.1. Structured Outputs

APIs should distinguish errors by contract, for example:
- `VALIDATION_ERROR`;
- `AUTHORIZATION_DENIED`;
- `RESOURCE_NOT_FOUND`;
- `STATE_CONFLICT`;
- `DEPENDENCY_TIMEOUT`.

Exposing stack traces or sensitive information is unnecessary. Clients/tests need stable error codes and enough information to identify the outcome category.

### 8.2. Correlation IDs and Traces

In multi-service flows, a correlation ID links:
- initial request;
- published event;
- consumer processing;
- database update;
- notification;
- errors or retries.

Tests can use dedicated IDs and inspect the entire trace by that ID. This reduces triage time when events are asynchronous.

### 8.3. Meaningful Metrics and States

Metrics can help verify:
- counts of pending/completed/failed jobs;
- retry counts;
- queue lag;
- booking conflict counts;
- payment reconciliation counts;
- processing duration.

Metrics do not replace functional assertions. They supplement evidence of system state and operation.

### 8.4. Diagnostic Interfaces Must Be Safe

Read-only endpoints or queries can be provided for test/operations environments to inspect:
- job status;
- resource IDs;
- event correlation;
- dependency health;
- running version/config.

Do not create backdoors allowing arbitrary state changes in production. Every diagnostic surface needs authentication, authorization, auditing, and data limits.

## 9. Designing Observable and Reproducible Errors

Structured errors help tests verify the right failure category and help operators understand root causes.

Instead of:
~~~ts
throw new Error("Something went wrong");
~~~

Use a domain error:
~~~ts
class BookingConflictError extends Error {
  readonly code = "BOOKING_SLOT_UNAVAILABLE";

  constructor(
    readonly slotId: string,
    readonly bookingId?: string
  ) {
    super("The selected slot is unavailable");
  }
}
~~~

Tests can verify:
- error code;
- HTTP mapping;
- no new booking created;
- no confirmed event emitted;
- logs contain correlation ID;
- no sensitive information leaked.

Do not put secrets, tokens, or personal information into exceptions/logs. Observability must accompany data minimization and access control.

## 10. When Are Seams, Adapters, or Test Hooks Needed?

A **seam** is a boundary where behavior or dependencies can be altered without editing the rest of the system. Adapters translate between internal contracts and external technologies.

Commonly useful seams:
- network clients;
- filesystems;
- database repositories;
- clocks;
- random sources;
- message publishers;
- identity/payment providers;
- external command runners.

### 10.1. Adapters Shield the Domain from Specific Technologies

For example, the domain only needs operations:
- `charge`;
- `refund`;
- `get transaction status`.

The payment adapter handles:
- HTTP method/path;
- credentials;
- serialization;
- provider responses;
- retry policies;
- error mapping.

Domain tests can use fake interfaces. Adapter tests use an HTTP stub server. Sandbox integration tests verify the provider.

### 10.2. Bounded Test Hooks

A test hook can assist with:
- seeding data;
- advancing a fake clock;
- triggering workers;
- reading job status;
- injecting dependency errors.

Use only in test environments or protected by proper operational controls. Never allow a test-only endpoint to bypass business rules in production.

### 10.3. Do Not Add Seams to Every Line of Code

An abstraction only has value if it solves real coupling, control, or observation issues. If a pure function just needs to be called directly, adding interfaces and factories can complicate code without increasing testability.

## 11. Distinguishing Untestable Design from Testing at the Wrong Layer

Sometimes a test is hard because behavior is being tested at too high a layer.

For example, wanting to verify 30 fee variants by launching a browser, logging in, building a cart, and calling a payment sandbox for every single case. If the goal is solely the fee formula, those tests likely belong at the unit or API/component layer.

### 11.1. Choosing the Right Layer

| Objective | Typical Appropriate Layer | Evidence |
|---|---|---|
| Fee formula | Unit/domain | Outputs for deterministic inputs |
| Request/response mapping | Adapter/contract | Schema, headers, error mapping |
| Transactions and constraints | Repository integration | Database state and invariants |
| API permissions | API/security | Status, data visibility, side effects |
| Booking journey | System/UI | End-to-end workflow |
| Discoverability and usability | Exploratory/manual | User observation and feedback |

Do not use unit tests to conclude full integration works. Nor should you use end-to-end tests for every logic variant when cost and brittleness are too high.

### 11.2. Tests Can Be Hard Because the Oracle Is Unclear

If two people read a requirement and produce different expected results, the issue may be the specification rather than the architecture. You need to:
- clarify rules;
- build decision tables;
- identify boundaries;
- confirm expected outcomes independently;
- write acceptance criteria.

Changing code just to make tests easy to write while expected outcomes are unclear can corrupt the design.

## 12. Process for Turning Testing Friction into Design Improvements

A review process can follow these steps:

1. **State the test objective:** behaviors and risks to verify.
2. **Record friction:** setup, dependencies, state, outputs, timing, failures.
3. **Classify root cause:** requirement, oracle, design, data, environment, or harness.
4. **Form a design hypothesis:** e.g., logic is coupled to network or clock.
5. **Propose the smallest change:** extract function, inject dependency, add state query, or add correlation ID.
6. **Check impact:** behavior, security, performance, complexity, and backward compatibility.
7. **Write tests at the right layers:** unit, component, contract, or integration.
8. **Verify real dependencies:** keep necessary tests to protect integration.
9. **Measure before/after:** setup time, run time, triage time, flake rate, and dependency count.
10. **Review again:** did the change actually increase evidence and reduce friction?

### 12.1. Format for Recording Testability Issues

~~~text
Test objective:
Verify booking expiry at the exact boundary.

Observed friction:
The service reads the system clock directly.
The test must wait until the actual expiry time.

Evidence:
The test is timing-dependent and cannot reliably reproduce
the before / at / after boundary.

Likely cause:
Time is an implicit dependency inside the domain service.

Proposed design review:
Introduce a Clock dependency at the service boundary.

Expected benefit:
Use a fake clock in unit tests and keep a smaller integration
test for runtime clock configuration.

Risks to review:
Ensure production still uses the approved system clock.
Do not expose a public endpoint that changes production time.
~~~

This record is concrete enough for the team to discuss without assuming a single forced implementation approach.

## 13. Running Example: A Hard-to-Test Booking Service

### 13.1. Initial Design

`BookingService`:
- reads the clock directly;
- instantiates the database client internally;
- calls the payment provider;
- emits events directly;
- updates state;
- catches all exceptions and returns `false`.

A test wanting to verify slot expiration must:
1. create a database;
2. create a user and booking;
3. wait until expiration time;
4. call the payment sandbox;
5. read the queue;
6. inspect the database;
7. guess why the result was `false`.

Problems:
- low controllability because the clock cannot be set;
- low isolation because of many real dependencies;
- low observability because exceptions are turned into `false`;
- low diagnosability because it is unclear which step failed;
- low determinism because time and providers fluctuate.

### 13.2. Review and Boundary Separation

Can be split into:
- `BookingPolicy`: logic determining whether a booking remains valid;
- `BookingService`: orchestrating commands and state transitions;
- `BookingRepository`: persistence;
- `PaymentGateway`: payment integration;
- `EventPublisher`: emitting events;
- `Clock`: time source.

There is no need to create an interface for every small class. Create boundaries only where dependencies or side effects genuinely need control.

### 13.3. Test Suite After Redesign

| Test | Dependencies | Objective |
|---|---|---|
| `BookingPolicy` unit | No I/O | Before/at/after expiry |
| `BookingService` unit | Fake repository, stub gateway, fake clock, spy publisher | State transitions and side effects |
| Repository integration | Real database in container | Transactions, constraints, and mappings |
| Payment adapter integration | Real HTTP client, stub server | Requests, responses, and timeouts |
| Event integration | Real broker | Serialization, ack, and retries |
| System test | Application and needed dependencies | Booking journey |

The suite is smaller at higher layers yet provides clear evidence at each boundary. Separating layers does not eliminate integration tests; it places each piece of evidence where it belongs.

### 13.4. Measuring Improvements

Compare before and after:
- setup time;
- number of dependencies needing startup;
- ability to run tests independently;
- ability to create expiry boundaries;
- ability to pinpoint failures;
- triage time;
- flaky rate;
- complexity of production code;
- number of tests per layer.

If tests become easier yet production code gains unnecessary abstractions, re-evaluate the trade-off. The goal is improving verifiability while keeping the design understandable.

## 14. Risks of Improving Testability Incorrectly

### 14.1. Exposing Implementation Details

Do not add public methods solely so tests can read private fields or call internal steps. Doing so locks the design to its current structure and unnecessarily widens the product API.

Prefer testing behavior via public contracts or extracting domain-meaningful pure logic.

### 14.2. Creating Too Many Abstractions

If every dependency has three layers of interfaces, factories, and wrappers even without substitution needs, code becomes harder to understand. Only create seams at boundaries with side effects, independent change, or control needs.

### 14.3. Mocks Masking Integration Bugs

If every test uses fake repositories, unique constraints or transaction bugs can slip through. Keep integration tests with real technologies wherever those semantics carry risk.

### 14.4. Test Hooks Becoming Backdoors

An endpoint capable of seeding admin accounts or bypassing payment is risky if misdeployed or unprotected. Separate test environments, verify build/deploy configs, enforce authorization, and audit.

### 14.5. Observability Leaking Data

Logs and traces can contain tokens, emails, phone numbers, or payment details. Observability design needs:
- masking/redaction;
- access control;
- retention;
- never logging secrets;
- keeping only diagnostic fields.

### 14.6. Optimizing Testability at the Expense of Performance or Security

Examples:
- adding endpoints dumping the entire database;
- turning off authentication in tests and accidentally reusing that config in production;
- opening debug ports;
- allowing global clock overrides;
- disabling rate limits without distinguishing environments.

Every seam or diagnostic surface must be evaluated against the threat model and deployment boundaries.

## 15. Hands-On Exercise: Reviewing Testability of a Fee Service

### Context

A `FeeService`:
- reads prices from a database;
- fetches current time;
- calls `DiscountProvider`;
- calculates tax;
- updates the order;
- emits an event;
- returns a boolean on error.

Current tests must start the database and provider sandbox for every case. Tests occasionally fail in parallel runs and cannot tell whether failures stem from discount, database, or event broker.

### 15.1. Tasks

1. Identify the weak testability dimensions.
2. Classify which parts are pure logic and which parts are I/O.
3. Point out which dependencies should be passed in.
4. Propose structured errors instead of a boolean.
5. Select test doubles and real dependencies by layer.
6. Identify invariants to verify.
7. Propose telemetry and correlation IDs.
8. List risks of the design changes.

### 15.2. Suggested Answers

**Controllability:** clock and `DiscountProvider` cannot be controlled. `Clock` and `DiscountGateway` can be passed into the service.

**Observability:** booleans do not indicate what failed. Return a result type or domain errors with stable codes, while logging correlation IDs.

**Isolation:** tests share database/provider. Use isolated data and stub providers for service logic; database containers for persistence; sandboxes for selected integration tests.

**Determinism:** fake clock, deterministic test data, and no unseeded randomness.

**Diagnosability:** log processing steps, order ID, request ID, dependency outcomes, and final state; omit secrets or sensitive data.

**Logic separation:**
- `FeePolicy` calculates discounts, taxes, and totals from inputs/policies;
- `FeeService` orchestrates;
- `FeeRepository` persists;
- `DiscountGateway` fetches discounts;
- `EventPublisher` emits events;
- `Clock` provides timestamps.

**Invariants:**
- total is non-negative;
- discount does not exceed limits;
- order is updated only when policy is valid;
- events emit only after commit per contract;
- retries create no duplicate events or charges.

**Test layers:** unit for policy; service tests with doubles; repository integration with real database; adapter contract/integration for provider; system tests for workflow.

**Risks:** over-abstraction, fake drifting from contract, test hooks leaking into production, logs exposing data, and unguaranteed transaction/event ordering.

### Self-Check Questions

1. What is testability and how does it differ from test count?
2. How does controllability differ from observability?
3. How do isolation and determinism affect reliability?
4. Which costs does diagnosability help reduce?
5. Why is a hard-to-write test alone not enough to conclude the design is wrong?
6. When does dependency injection increase testability?
7. Why is separating pure functions from I/O often helpful?
8. How do state machines and invariants support test design?
9. Why should clocks and randomness be dependencies where appropriate?
10. How do correlation IDs aid investigating asynchronous failures?
11. When are real dependencies needed instead of fakes?
12. Why shouldn't private methods be exposed for testing?
13. How should test hooks be protected?
14. How do you prove a design change truly improved testability?
15. When should you stop adding abstractions?

**Answer guidelines:** (1) It is the ability to control, observe, and evaluate behavior; not synonymous with test count. (2) Controllability puts the system into testable conditions; observability sees behavior/results. (3) Isolation prevents interference, determinism enables repeating identical conditions. (4) Time to triage, reproduce, and fix failures. (5) Requirements, oracles, data, environments, or harnesses can also be root causes. (6) When components instantiate dependencies internally, making boundary control or substitution impossible. (7) Pure logic can be tested fast with clear inputs/expected results. (8) Enumerating states, transitions, and invariants yields structured oracles. (9) To test time and randomness reproducibly without compromising production security. (10) Connects requests, events, workers, and side effects along one flow. (11) When verifying SQL, transactions, protocols, broker semantics, or real integration. (12) Because tests lock implementation and widen APIs unnecessarily. (13) Restrict environments, enforce authentication, authorization, auditing, and never deploy as backdoors. (14) Measure setup, runtime, triage, flake rate, dependencies, and evidence quality before/after. (15) When abstractions solve no real coupling or friction and make code harder to understand.

## 16. Checklist for Reviewing Design from Testing Feedback

**Understanding the Problem**
- [ ] Test objective and expected result are clear?
- [ ] Does difficulty stem from requirements, oracle, design, data, environment, or harness?
- [ ] Are symptoms and evidence documented concretely?
- [ ] Was the issue reproduced under deterministic conditions?

**Design and Controllability**
- [ ] Do external dependencies have clear boundaries?
- [ ] Can dependencies be replaced at the boundary under test?
- [ ] Can clocks/randomness/IDs be controlled when they affect behavior?
- [ ] Can state transitions and invariants be determined?
- [ ] Can data and cleanup be isolated?
- [ ] Is pure logic separated from side effects when genuinely beneficial?

**Observability and Diagnosability**
- [ ] Are outputs/error codes clear enough?
- [ ] Do requests/events carry correlation IDs?
- [ ] Do logs/traces carry context without leaking secrets?
- [ ] Is there a way to observe final state?
- [ ] Do failures save seeds, inputs, and needed artifacts?

**Evaluating Changes**
- [ ] Are tests placed at the right layers?
- [ ] Do integration tests with real dependencies still protect critical semantics?
- [ ] Were no uncontrolled public APIs or test hooks added?
- [ ] Were no abstractions created solely for mocking?
- [ ] Were setup, runtime, triage, and flaky rates measured before/after?
- [ ] Do evidence gains outweigh the added complexity?

---

**Key takeaway:** A hard-to-write test is a signal to question requirements, oracles, data, environments, and design. Identify the root cause before refactoring. When design is the bottleneck, revisit dependency boundaries, state, side effects, clocks/randomness, outputs, and telemetry. Increase controllability to establish test conditions, observability to see outcomes, isolation and determinism to repeat tests, and diagnosability to find root causes. Use dependency injection, pure functions, adapters, and state machines when they resolve real coupling; retain integration tests with real dependencies where practical evidence is required. **Good design makes important behavior easy to control, easy to observe, and easy to explain on failure, without complicating production code just to accommodate tests.**
