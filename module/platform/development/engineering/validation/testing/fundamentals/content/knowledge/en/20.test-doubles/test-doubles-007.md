# Choosing Real Dependencies or Test Doubles Based on Objectives

> **Learning Objectives:** After this lesson, learners will be able to (1) explain the difference between testing with real dependencies and testing with test doubles; (2) define the test objective before deciding whether to use a real dependency, fake, stub, mock, spy, or dummy; (3) evaluate fidelity, controllability, observability, speed, and cost of each option; (4) recognize the risks of over-mocking and false confidence; (5) design a multi-layered testing strategy combining test doubles, containers, sandboxes, and real services; (6) verify contracts to limit divergence between doubles and real dependencies; (7) choose appropriate testing approaches for databases, HTTP APIs, payment providers, clocks, and message brokers; and (8) document the rationale for dependency choices alongside evidence limitations.

This lesson belongs to the **Test Doubles** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, testing levels, and testing types to test case design, data/environment preparation, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on environment and test design decisions: **should you connect a real dependency or replace it with a controllable component, and how do you know that choice still yields appropriate evidence?**

## 1. Start From the Test Objective

A scheduling application may call a database, payment provider, message broker, email service, and system clock. When writing tests for the application, it is not always necessary to connect every real service. Yet neither can you replace every dependency with mocks and conclude the entire integration works.

The decision must start from the question: **what does the test need to verify?**

Examples:
- When testing fee calculation rules, the team wants to isolate business logic from networking and the payment provider.
- When testing writing bookings to the database, the team needs to verify SQL, transactions, constraints, and real mapping.
- When testing communication with the payment provider, the team needs to verify requests/responses, authentication, timeouts, and contracts.
- When testing the end-to-end payment journey, the team needs a sufficiently realistic integrated environment to verify components working together.

The same dependency may be replaced at one layer and must be real at another. A payment provider might be a stub in unit tests, a sandbox in integration tests, and part of an approved release verification environment. No single "always mock" or "always use real" rule applies to every test.

### 1.1. Two fundamental options

A **real dependency** is the actual service, database, library, or component that the application will use in the target environment, or a real instance of the same technology deployed for testing.

Examples:
- A PostgreSQL container running the real engine;
- A real Redis instance;
- The provider's sandbox HTTP server;
- A real message broker;
- An actual runtime library;
- The test environment's filesystem.

A **test double** is an object or service placed into a dependency's position to serve a testing objective. A double can simulate part of behavior, record calls, or provide controllable data.

Examples:
- A payment stub returning predetermined outcomes;
- A fake repository storing data in memory;
- A mock verifying the adapter calls the provider with exact arguments;
- A fake clock allowing time to be fixed;
- A dummy object passed in without being used.

A test double does not have to simulate the real dependency completely. Its value depends on the objective and known limitations.

### 1.2. Decision questions

Before choosing, answer:
1. What is the target under test: internal logic, adapter, contract, or the full journey?
2. Which defects must the test be capable of detecting?
3. Which dependency behaviors affect the outcome?
4. Do we need to check real protocols, transactions, concurrency, latency, or failure modes?
5. Can the dependency's data and state be controlled?
6. Can requests, responses, state, and side effects be adequately observed?
7. Is the real dependency stable, safe, fast, and available for tests?
8. If using a double, how can we verify the double does not drift from the contract?
9. What evidence remains unverified when replacing a real dependency with a double?

## 2. Comparing Real Dependencies and Test Doubles

| Criterion | Real Dependency | Test Double |
|---|---|---|
| Fidelity | Higher for actual behavior of the deployed dependency | Faithful only within the simulated scope |
| Speed | Can be slow due to startup, networking, or I/O | Usually fast with low overhead |
| Controllability | Limited; requires real configuration or data | Can craft specific responses, errors, and states |
| Repeatability | Can be affected by networking, time, quotas, and state | Usually easy to repeat if deterministic |
| Observability | May require logs, traces, and metrics across multiple components | Can record calls and inspect interactions directly |
| Scope of defects detected | Integration, protocol, transaction, configuration, and real-behavior defects | Component logic defects and component interaction under simulated scenarios |
| Operational cost | Requires environments, credentials, data, and cleanup | Requires maintaining doubles and controlling drift |
| Primary risk | Flakiness due to environment, shared data, side effects, or cost | Inaccurate simulation, missing real behavior, tests tightly coupled to implementation |

Neither option is universally better. A test double can produce strong evidence for isolated logic yet weak evidence for integration. A real dependency can reflect an environment closer to production yet make tests hard to repeat and control.

### 2.1. Fidelity: degree of faithfulness

**Fidelity** describes how accurately a test component represents the real dependency across behaviors relevant to the objective.

A fake repository may be faithful enough to test how a service handles stored records, yet fails to simulate:
- SQL syntax;
- transaction isolation;
- unique constraints;
- locks;
- query plans;
- collation;
- driver behavior.

Therefore, do not say "repository tests passed" and infer the real database works properly if tests only used an in-memory fake.

### 2.2. Controllability and observability

- **Controllability:** the ability to put a dependency into a desired state or generate deterministic responses/errors.
- **Observability:** the ability to see enough behavior and outcomes to evaluate them.

Stubs usually increase controllability: you can instruct the provider to return a timeout, authentication error, or specific response. Spies increase observability: you can inspect sent requests and call counts.

A real dependency can offer high fidelity while making it hard to trigger rare errors or hard-to-reproduce states. Doubles enable control, but simulated scenarios must be verified against the contract.

## 3. Types of Test Doubles

The names below represent common classifications. Some frameworks use "mock" broadly to mean any replacement component; in this lesson, we distinguish them by role for clearer design.

### 3.1. Dummy

A **Dummy** is an object passed in solely to satisfy a function signature or dependency, yet is never used in the test.

Examples:
- an empty logger when testing logic unrelated to logging;
- a context unread in the branch under test;
- a collaborator required by a constructor yet uninvolved in the behavior.

A Dummy provides no meaningful behavior and should not be used to verify calls.

### 3.2. Stub

A **Stub** supplies predefined responses so tests control the execution path.

Examples of a payment gateway stub:
- returns payment success;
- returns declined;
- returns timeout;
- returns an invalid response.

~~~ts
class PaymentGatewayStub {
  constructor(private result: PaymentResult) {}

  async charge(request: ChargeRequest): Promise<PaymentResult> {
    return this.result;
  }
}

const gateway = new PaymentGatewayStub({
  status: "declined",
  reason: "insufficient_funds"
});

const service = new CheckoutService(gateway);
const result = await service.checkout(order);

expect(result.status).toBe("payment_failed");
~~~

A stub helps test how CheckoutService processes responses. It does not prove the real provider will return that exact response or that the adapter sends requests over the right protocol.

### 3.3. Spy

A **Spy** records how a dependency is called while optionally still executing real behavior or forwarding to another implementation.

A spy can be used to verify:
- which methods were called;
- call counts;
- arguments;
- call order;
- exceptions or results.

Examples:
- verifying the email service is called only once after a booking succeeds;
- verifying no email is sent when validation fails;
- recording that the event publisher was called with the exact booking ID.

Spies are useful when interactions are part of the contract. Avoid checking too many internal details meaningless to users or requirements, as tests become brittle when refactoring.

### 3.4. Mock

A **Mock** is a double configured with interaction expectations, then verifying whether those expectations were met.

Example:
~~~ts
const publisher = createMock<EventPublisher>();

publisher.expect("publish")
  .once()
  .with({ type: "BookingConfirmed", bookingId: "B-100" });

await bookingService.confirm("B-100");

publisher.verify();
~~~

Mocks fit when calling a collaborator is part of the behavior to check. However, tests can become overly coupled to how the implementation coordinates objects.

If a requirement only specifies that the user receives a confirmation, it may be better to check state and events at an appropriate boundary rather than forcing the service to call an internal method in a rigid order absent from the contract.

### 3.5. Fake

A **Fake** is a simple yet working implementation, often used to replace a real dependency in tests.

Examples:
- in-memory repository;
- fake clock;
- fake message bus;
- fake filesystem;
- fake cache.

~~~ts
class InMemoryBookingRepository {
  private records = new Map<string, Booking>();

  async save(booking: Booking): Promise<void> {
    this.records.set(booking.id, structuredClone(booking));
  }

  async findById(id: string): Promise<Booking | undefined> {
    const value = this.records.get(id);
    return value ? structuredClone(value) : undefined;
  }
}
~~~

A fake repository enables fast service tests. However, it does not simulate transactions, SQL constraints, locks, or network errors of a real database. Other tests are needed to check those behaviors.

### 3.6. Quick comparison

| Type | Primary Role | Example |
|---|---|---|
| Dummy | Satisfies dependency yet unused | Empty logger |
| Stub | Returns predefined responses | Provider returns declined |
| Spy | Records calls | Counts email sends |
| Mock | Verifies interaction expectations | Publisher must emit event once |
| Fake | Replacement implementation with simple behavior | In-memory repository |

One object can combine multiple roles. What matters is that the team knows which behavior the test relies on and what evidence is produced.

## 4. Choosing by Testing Level and Objective

A common strategy is to use doubles where logic needs isolation, real dependencies where integration needs verification, and a mix at layers requiring both.

### 4.1. Unit tests

Goal: test a small unit of logic quickly and with focus.

Usually suited to:
- stubs to supply responses;
- fakes to supply simple collaborators;
- mocks/spies when interaction is the outcome needing verification;
- fake clocks to control time.

Examples:
- cancellation fees calculated accurately per policy;
- booking service rejects full slots;
- payment timeout transitions order status to pending reconciliation.

Unit tests should not spin up a whole database and message broker if the objective is only pure rules. Yet if logic depends on real database semantics, test at another tier.

### 4.2. Component or integration tests

Goal: test boundaries across a few components.

Combinations can include:
- real service with a database container;
- real adapter with an HTTP stub server;
- real publisher/consumer with a broker container;
- real application component with a fake clock;
- real database with a stubbed payment provider.

Not every dependency needs to be real. Choose the dependencies sitting within the boundary under test.

### 4.3. Contract tests

Goal: verify both sides agree on committed requests, responses, schemas, protocols, and semantics.

Tools/approaches can include:
- consumer contracts;
- provider verification;
- schema validation;
- compatibility tests;
- protocol test vectors.

Contract tests reduce the risk of doubles or adapters drifting from the real provider. They do not replace all end-to-end tests, yet check integration boundaries at lower cost.

### 4.4. System and end-to-end tests

Goal: verify journeys across multiple components in a near-realistic environment.

Use real dependencies for parts critical to the objective:
- database engine;
- authentication provider or near-real auth config;
- message broker;
- service integration;
- cache;
- routing and network paths.

Hard-to-control external services may still be replaced with sandboxes or stubs with explicit contracts. When doing so, state clearly what is real, what is replaced, and what evidence is missing.

### 4.5. Acceptance tests

Goal: verify acceptance criteria and business value.

Can run via UI or API in a representative environment, using controlled data and dependencies scoped to acceptance. Evaluators must know if payment outcomes use a sandbox or fake, as that limits conclusions about live payments.

## 5. Matrix for Choosing Real Dependency vs. Test Double

The table below offers decision guidance. Adapt it to risk, architecture, and environment capabilities.

| Dependency | When Doubles Usually Fit | When Real Dependencies Are Needed |
|---|---|---|
| Database | Testing service logic, simple business mapping | SQL, transactions, constraints, locks, migrations, query behavior |
| HTTP API | Testing scripted success/error/timeout handling | TLS, auth, protocol, contract, networking, provider compatibility |
| Payment provider | Testing checkout logic with controlled responses | Sandbox payment flow, callbacks, idempotency, reconciliation |
| Message broker | Testing event-handling logic or retry branches | Ordering, acks, redelivery, consumer groups, partitions |
| Clock | Fixing instants and checking boundaries | Testing clock synchronization or real environment timezones |
| Cache | Testing cache policy logic with a fake | TTL, eviction, serialization, invalidation, and failover |
| Filesystem | Testing file-processing logic via temp/fake | Permissions, locking, paths, encoding, and storage integration |
| Email/SMS | Checking content and sending conditions via stub | Provider sandbox, template rendering, and delivery integration |
| Identity provider | Testing role/claim logic with token fixtures | OIDC/SAML flows, signatures, key rotation, and callbacks |
| Search engine | Testing query-builder logic with a fake | Query syntax, analyzers, ranking, indexing, and refresh behavior |

### 5.1. Practical rules

- If the dependency is the **subject under test**, usually use the real implementation or an authoritative reference.
- If the dependency is merely an **input to trigger logic**, a double may fit.
- If the test needs to check **contracts at a boundary**, use contract tests or a real server/provider in a sandbox.
- If the test needs to check **rare failure modes**, doubles are usually useful for injecting errors.
- If the test needs to check **concurrent interactions or infrastructure semantics**, use real dependencies or an environment with sufficient fidelity.
- If a real dependency incurs cost or unsafe side effects, use doubles at early layers plus controlled integration tests.

## 6. Example: Testing a Payment Flow

A CheckoutService:
1. validates the order;
2. calls the payment gateway;
3. updates status;
4. emits an event;
5. sends a notification.

### 6.1. Unit tests with stubs

Goal: test logic handling provider outcomes.

Scenarios:
- payment success;
- declined;
- timeout;
- response missing transaction ID;
- transient error;
- non-retryable error.

Stubs let you produce each response without calling the provider. Expected assertions verify:
- order state;
- payment state;
- whether an event is emitted or not;
- whether retries follow policy.

### 6.2. Adapter integration test with an HTTP stub server

Goal: verify the adapter genuinely builds valid requests and parses responses properly.

Using a local HTTP server allows:
- receiving real requests from the adapter;
- checking method, path, headers, and body;
- returning specific status codes and payloads;
- simulating delays, disconnects, or malformed responses.

The adapter and HTTP client are real; the provider server is controlled. This test catches serialization, header, mapping, and timeout-configuration bugs in the adapter. It does not prove the real external provider is operating.

### 6.3. Sandbox integration test

Goal: verify communication flows with the provider in a sandbox environment.

Checks:
- credentials;
- request/response contract;
- payment intents or transactions;
- webhook callbacks;
- idempotency;
- refunds;
- reconciliation.

Use dedicated merchant/test accounts, isolated test data, and cleanup per sandbox rules. A sandbox may differ from production in load, fraud rules, settlement, and certain states. Reports must note those limits.

### 6.4. End-to-end test

Goal: verify users can pay and receive accurate outcomes across the system.

Environment may include:
- real frontend and backend;
- real database;
- real queue;
- payment sandbox;
- email capture service.

Tests should check order/payment states as well as notifications. If the provider sandbox cannot simulate certain production scenarios, add stubbed tests or appropriate operational checks.

## 7. Example: Real Database or Fake Repository?

Suppose BookingService uses BookingRepository.

### 7.1. Fake repository for service logic

Use a fake to check:
- service rejects when slot is full;
- valid bookings are saved;
- statuses transition per rules;
- service handles repository returning no record.

Advantages:
- fast;
- easily controlled data;
- independent of database engine.

Limitations:
- a fake might allow saving two bookings for the same slot;
- a fake lacks unique constraints;
- does not simulate transactions or locks;
- a fake might return results differing from real query semantics.

### 7.2. Real database for persistence behavior

Use the actual database engine to check:
- schemas and migrations;
- unique constraints for slots;
- transaction rollbacks;
- isolation levels;
- concurrent inserts/updates;
- timestamp mapping;
- indexes and query behavior;
- constraints and cascades.

An in-memory SQLite test does not necessarily represent PostgreSQL or SQL Server if production uses another engine. Choose the right engine when engine-specific behavior is a risk.

### 7.3. Combining them

- Unit test: service + fake repository.
- Repository integration: real repository + database container.
- Concurrency test: real database + multiple concurrent requests.
- System test: real application + real database + necessary dependencies.

This keeps unit tests fast while preserving real persistence evidence.

## 8. Example: Fake Clock or Real Time?

System time makes tests hard to repeat:
- tests run on different dates;
- different machine timezones;
- daylight saving time;
- long wait times;
- races around expiration instants.

### 8.1. Fake clock

A fake clock lets you fix or advance time:
- set now right before expiry;
- advance past expiration;
- test reminder schedules;
- verify retry delays;
- test token expiration.

~~~ts
const clock = new FakeClock("2030-06-30T23:59:59Z");
const service = new CouponService(repository, clock);

const beforeExpiry = await service.isValid("C-100");
expect(beforeExpiry).toBe(true);

clock.advanceBy(2000);

const afterExpiry = await service.isValid("C-100");
expect(afterExpiry).toBe(false);
~~~

This is an illustrative example. Define inclusive/exclusive expiry boundaries explicitly per policy.

### 8.2. When real time is still required

Check:
- clock sync across nodes;
- runtime timezone configuration;
- real schedulers;
- clock skew;
- queue delays;
- OS behavior.

A fake clock does not prove NTP, timezones, or production schedulers work properly. Use fakes for time logic and real-environment tests for infrastructure risks.

## 9. Example: Real Message Broker or Fake Event Bus?

A fake event bus fits testing:
- service emits the right event type;
- payload contains required IDs;
- events emit only after transaction success;
- error handling when publisher returns failure.

A real broker is required to test:
- serialization;
- partitions/keys;
- consumer groups;
- acks;
- retries and redelivery;
- ordering guarantees;
- dead-letter queues;
- offsets/commits;
- reconnects and broker outages.

A fake event bus normally executes publishing synchronously in memory, whereas a real broker involves networking, persistence, and delivery semantics. Passing fake tests cannot prove consumers will receive messages properly in distributed environments.

## 10. Risks of Over-Mocking and False Confidence

**Over-mocking** is replacing too many dependencies or asserting internal interactions so strictly that tests no longer represent meaningful component behavior.

Signs:
- tests must mock nearly every method;
- renaming methods or internal refactors break suites of tests despite unchanged behavior;
- tests verify call sequences absent from contracts;
- tests pass while integration bugs appear in staging;
- fakes/mocks carry logic nearly as complex as production code;
- no contract or integration tests verify doubles against real dependencies.

### 10.1. False confidence

Tests can pass because:
- mocks return responses the real provider never returns;
- fake repositories ignore constraints;
- stubs skip checking headers or schemas;
- fake queues do not simulate redelivery;
- mock clocks mask timezone defects;
- tests skip verifying real transactions or side effects.

The team then sees high test pass counts yet lacks evidence for critical boundaries.

### 10.2. Reducing over-mocking

- Mock at external boundaries or collaborators requiring control.
- Use real objects for pure logic and simple value objects.
- Prefer state/behavior assertions over verifying every internal call.
- Create integration tests for critical contracts.
- Keep doubles small, simple, and owned.
- Do not build a complex fake engine to replace a database when database semantics are the goal.
- Review tests after refactoring to distinguish behavior-protecting tests from implementation-locking tests.

## 11. Contract Tests Keep Doubles in Sync with Real Dependencies

When a component uses stubs/fakes in many tests, doubles risk modeling the contract inaccurately. **Contract testing** verifies both sides agree on committed interfaces and semantics.

### 11.1. Consumer contracts

The consumer describes how it uses the provider:
- endpoint;
- method;
- request fields;
- headers;
- authentication;
- response fields;
- status codes;
- error behavior.

Contracts are verified against the provider or a provider verification environment.

### 11.2. Provider verification

The provider verifies its implementation satisfies published contracts:
- schema;
- status;
- required fields;
- semantics;
- backward compatibility;
- error mapping.

Contract tests do not prove every performance, security, or failure mode. They focus on communication commitments.

### 11.3. Using contracts to check stubs

A workflow:
1. Consumer defines the contract.
2. Stub servers are built from the contract or versioned fixtures.
3. Unit/adapter tests run against the stub.
4. Provider verification confirms the real implementation meets the contract.
5. When contracts change, tests and doubles are updated under review.

Thus, test doubles are not ad-hoc models, but bound to a shared contract source.

## 12. Containers, Sandboxes, and Real Services in Test Environments

### 12.1. Container dependencies

Containers can provide real dependencies with reproducible configurations:
- databases;
- Redis;
- message brokers;
- search engines;
- local object storage emulators where appropriate.

Advantages:
- runs the real engine;
- easy to isolate environments;
- can pin versions;
- cleans up per test run.

Limitations:
- containers do not guarantee production-identical config;
- network and resource limits may differ;
- seed data needs management;
- startup/readiness checks are required;
- tests may still share volumes or ports unintentionally.

### 12.2. Provider sandboxes

Sandboxes are useful when verifying external communication:
- payment APIs;
- identity providers;
- email/SMS providers;
- shipping providers.

Check:
- whether sandbox data resets;
- whether credentials have quotas;
- whether webhooks can be configured separately;
- whether the sandbox simulates enough states;
- whether latency and availability represent production;
- whether side effects can leak externally.

### 12.3. Limited production verification

Some properties are only observable in production, yet checks must obey release procedures and operational permissions:
- non-side-effecting smoke tests;
- canaries;
- approved synthetic transactions;
- read-only verification;
- monitoring and tracing.

Do not use production as an ad-hoc sandbox. If tests create transactions or send notifications, approved control and cleanup/reconciliation procedures are required.

## 13. Choosing Based on Defects to Detect

A useful decision method is to ask: if a dependency fails or has defects, what kind of failure must the test detect?

| Failure to Detect | Usually Suitable Choice | Evidence |
|---|---|---|
| Logic handling declined/timeout | Stub | Service transitions state properly |
| Adapter builds invalid request | HTTP stub server or contract test | Method/path/header/body are right |
| Provider changes schema | Contract/provider verification | Consumer and provider are compatible |
| Missing SQL constraint | Real database | Violating insert is rejected |
| Non-atomic transaction | Real database | Rollback/state consistency |
| Broker redelivery | Real broker or environment with equivalent semantics | Duplicates handled idempotently |
| Clock boundary | Fake clock | Outcomes before/after fixed instant |
| Clock skew across nodes | Multi-node/real environment | Timestamps and behavior under skew |
| Network disconnect | Fault injection or controlled proxy | Retries, timeouts, and recovery |
| End-to-end workflow | Multiple real dependencies or sandbox | Cross-system state and side effects |

One test can use a double to inject a failure while another uses a real dependency to check recovery mechanisms. The two tests complement each other.

## 14. Decision Process and Recording Choices

### 14.1. Steps

1. **Define objective:** what does the test aim to prove?
2. **Define boundary:** which dependencies lie inside the scope to verify?
3. **List failure modes:** protocol, state, timing, concurrency, data, availability?
4. **Evaluate options:** real, container, sandbox, stub, fake, mock, or combination.
5. **Assess fidelity:** does the double simulate relevant behaviors accurately?
6. **Assess controllability/observability:** can scenarios be triggered and observed?
7. **Identify missing evidence:** what must be tested at another tier?
8. **Design contract/integration checks:** when doubles are reused across many tests.
9. **Document rationale and limits:** owner, version, environment, cleanup, and review.
10. **Revisit on change:** when dependencies, contracts, risks, or architecture evolve.

### 14.2. Dependency strategy documentation template

~~~yaml
test_scope: checkout-service-unit
objective: Verify order state handling for payment outcomes
dependency:
  name: PaymentGateway
  production_kind: External HTTP provider
  test_strategy: Stub
  double_kind: Stub
  controlled_scenarios:
    - approved
    - declined
    - timeout
  contract_reference: payment-provider-contract-v3
  fidelity_limit:
    - Does not verify provider availability
    - Does not verify real TLS or credential configuration
  complementary_tests:
    - payment-adapter-contract
    - provider-sandbox-integration
owner: checkout-team
review_trigger:
  - Provider contract changes
  - Retry policy changes
~~~

This is an example documentation structure, not a mandatory format. Record enough so reviewers understand what the test proves and what remains unproven.

## 15. End-to-End Example: Choosing Strategy for a Scheduling System

### 15.1. Abbreviated architecture

A scheduling application consists of:
- Booking API;
- BookingService;
- BookingRepository;
- database;
- PaymentAdapter;
- payment provider;
- event publisher;
- message broker;
- notification worker;
- email provider.

### 15.2. Strategy by tier

| Test Tier | Real Components | Replacement Components | Objective |
|---|---|---|---|
| Unit BookingService | Domain objects | Fake repository, fake clock | Booking/cancellation rules |
| Unit Payment handling | CheckoutService | Stub gateway, spy publisher | Success/failure/timeout handling |
| Repository integration | Repository and database container | Uninvolved external services | SQL, mapping, constraints, transactions |
| Adapter integration | HTTP client and PaymentAdapter | Local stub server | Request/response, timeouts, error mapping |
| Broker integration | Publisher, consumer, and broker container | Email provider stub | Serialization, acks, retries, duplicates |
| System test | Booking API, database, broker, worker | Payment sandbox, email capture | Cross-component journeys |
| Release verification | Components per release environment | Doubles only for approved parts | Readiness, monitoring, and business outcomes |

### 15.3. Evidence must not be overgeneralized

- Passing unit tests do not prove the real database enforces constraints.
- Passing repository integration does not prove the payment provider works.
- Adapter tests with a stub server do not prove production credentials are valid.
- Passing sandbox payments does not prove production settlement completes.
- System tests using email capture do not prove emails reach real user inboxes.

Every test supports conclusions strictly within the scope of dependencies and conditions actually used.

## 16. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Mocking every dependency | Cannot verify integration and real semantics | Choose doubles by objective, add integration tests |
| Using real dependencies for all unit tests | Slow, flaky, and hard to isolate | Use doubles for pure logic, keep real tests at suitable tiers |
| Overly simplistic fake database | Misses SQL, transactions, and constraints | Run real database engines in integration tests |
| Mocking too many internal details | Brittle tests breaking on refactors | Verify meaningful behavior and contracts |
| Stub responses violating contracts | Tests pass on impossible scenarios | Generate fixtures from contracts and verify providers |
| Never verifying doubles against providers | Doubles drift over time | Contract/provider verification |
| Treating sandbox like production | Overreaching claims on load and availability | Document sandbox limits, add other tests |
| Failing to note missing evidence | Readers misunderstand pass scope | Explicitly report real/double usage and complementary tests |
| Using fake clock without real-time checks | Misses timezones/skew/schedulers | Add environments checking real time |
| Mocking event bus and concluding broker works | Misses acks, ordering, and redelivery | Broker integration tests |
| Doubles with complex logic | Creates another system needing testing | Keep doubles small and focused |
| Not versioning doubles/contracts | Results hard to reproduce | Version contracts, fixtures, and test configs |

## 17. Practice Exercise: Choosing Dependencies for a Payment Service

### Context

CheckoutService calls:
- OrderRepository;
- PaymentGateway;
- EventPublisher;
- Clock.

The team needs to verify four objectives:
1. Order rule forbidding payment when the order is canceled.
2. PaymentAdapter sends valid requests and handles timeouts.
3. Database enforces one payment record per idempotency key.
4. Full checkout journey updates order, payment, and events properly.

### 17.1. Tasks

1. Choose real dependencies or doubles for each objective.
2. Specify the suitable double type and rationale.
3. List failure modes each choice can detect.
4. Document the missing evidence.
5. Propose complementary contract/integration tests.
6. State conditions for using a sandbox rather than the production provider.

### 17.2. Answer hints

**Objective 1 – business rule:**
- Use real CheckoutService, fake repository, stub gateway, and fake clock if time conditions apply.
- Verify canceled orders are rejected, not charged, and no events are published.
- No real provider needed since the target is a service rule.
- Missing evidence: database transactions and provider integration.

**Objective 2 – adapter request/timeout:**
- Use real PaymentAdapter and HTTP client with a local stub server.
- Verify method, path, headers, body, timeouts, and error mapping.
- Missing evidence: real provider, credentials, TLS, and sandbox semantics.
- Add contract tests.

**Objective 3 – unique payment record:**
- Use a real database engine and real repository.
- Send concurrent operations with the same idempotency key.
- Verify unique constraint and final state.
- A fake repository cannot prove database constraints.

**Objective 4 – end-to-end:**
- Use real application, database, and broker in a test environment; payment sandbox; email capture.
- Verify order/payment states, events, and notifications.
- Document sandbox and email-capture limits.
- Never run real production transactions without an approved procedure.

### Self-check questions

1. How does a real dependency differ from a test double?
2. Why must the decision to use a mock begin from the test objective?
3. How do dummy, stub, spy, mock, and fake differ?
4. What do fidelity, controllability, and observability mean?
5. When is a real database mandatory?
6. Why does stubbing a payment provider not prove the real provider works?
7. How can over-mocking make tests hard to maintain?
8. How does contract testing keep doubles in sync?
9. When are containers or sandboxes needed?
10. Why should fake clocks be supplemented by real-time tests?
11. How do you document missing evidence?
12. Is a passing unit test suite enough to declare release readiness?

**Answer guide:** (1) A real dependency is the actual implementation/service; a double is a replacement component with controlled behavior. (2) Because the objective defines which failure modes to detect and what fidelity is required. (3) Dummy is unused; stub returns predefined results; spy records calls; mock verifies interaction expectations; fake is a simple working implementation. (4) Degree of faithfulness, ability to control scenarios, and ability to observe behavior. (5) When testing SQL, constraints, transactions, locks, migrations, or engine semantics. (6) A stub only simulates responses; it does not verify the provider, credentials, TLS, or availability. (7) It locks tests to internal details and breaks on behavior-preserving refactors. (8) Contracts are verified by consumer/provider and serve as sources for stubs/fixtures. (9) When real technology or controlled sandbox communication is needed. (10) Fake clocks test logic; real clocks must test timezones, schedulers, and synchronization. (11) Explicitly record real/double dependencies, limitations, and complementary tests. (12) No; evidence is required across relevant layers and risk attributes.

## 18. Dependency Selection Checklist

**Objective and scope**
- [ ] Test objective clearly described?
- [ ] Dependencies inside the boundary under test identified?
- [ ] Failure modes to detect listed?
- [ ] Required fidelity level defined?

**Selection and execution**
- [ ] Choice of real dependency, container, sandbox, or double justified?
- [ ] Double type and simulated behavior documented?
- [ ] Double simple enough and controllable?
- [ ] Test observes required outputs, state, and side effects?
- [ ] Contracts or fixtures versioned and owned?
- [ ] Cleanup, data, quotas, and credentials managed?

**Evidence and maintenance**
- [ ] Limitations of doubles/sandboxes stated?
- [ ] Complementary tests with real dependencies identified?
- [ ] Contract/provider verification used where needed?
- [ ] No over-mocking of implementation details outside contracts?
- [ ] Outcomes not overgeneralized beyond tested scope?
- [ ] Strategy reviewed when dependencies, contracts, or risks change?

---

**Remember:** Choose dependencies based on what the test needs to prove. Test doubles help isolate, control, and reproduce scenarios; real dependencies help verify protocols, transactions, constraints, concurrency, and real integration behavior. Dummy, stub, spy, mock, and fake play different roles; never use labels as a substitute for describing evidence. Combine fast unit tests, integration/contract tests, and selective system tests. When using doubles or sandboxes, explicitly record fidelity and limits, verify contracts, and add real-dependency checks where risk demands them. **A passing test only proves behavior within the scope of dependencies and conditions the test actually exercised.**
