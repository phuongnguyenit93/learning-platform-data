# Fake: A Simple Implementation for Testing

> **Chapter:** Test Doubles  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. What Is a Fake?

A ticketing service needs to store seat information and holds. When testing seat-reservation logic, the team could spin up a real database for every test. That approach reflects a near-realistic environment, but makes tests slower, dependent on database configuration, prone to data contention, and hard to set up for rare states.

Another option is to use an in-memory storage implementation that still performs seat lookups, hold creation, expiration checks, and duplicate-hold prevention under a simple contract. This implementation works for real within its designed scope, though it lacks the full characteristics of a production database.

That is a **Fake**: a replacement component with working behavior, usually simplified compared to the real component, used to support testing. A Fake can store state, process operations, and enforce part of the contract's rules. Common examples include an in-memory repository, fake message queue, fake file store, or fake payment ledger for test environments.

Fakes belong to the **test doubles** family — replacement components used to decouple tests from real dependencies. The goal is to control test conditions, lower setup overhead, and make results repeatable.

A Fake is not synonymous with fake data. Fake data refers to test values like customer H1 or seat A12; a Fake is a working software replacement implementation that the test interacts with.

### Learning Objectives

After this lesson, learners will be able to:
- Explain what a Fake is and distinguish it from Stub, Mock, Spy, and Dummy.
- Recognize when a stateful working replacement implementation is needed instead of a real dependency.
- Design a Fake based on the interface/contract used by the application.
- Build an in-memory Fake repository or service with simple, deterministic behavior.
- Manage state, setup, reset, cleanup, and test independence.
- Evaluate the fidelity and limitations of a Fake.
- Use contract tests and integration tests to catch divergences between a Fake and the real implementation.
- Avoid overly simplistic Fakes, duplicating bugs, or masking system defects.

## 2. What Problems Does a Fake Solve?

A real dependency can carry costs or side effects unnecessary for the current test objective.

| Real Dependency | Challenges When Used Directly in Every Test | How Can a Fake Help? |
|---|---|---|
| Database | Requires startup, migrations, seeding, and cleanup; data contention can occur. | Stores records in memory, sets up state quickly, and resets easily. |
| Message broker | Requires broker, queues/topics, consumers, and async handling. | Simulates a queue supporting enqueue/dequeue and inspecting messages. |
| File storage | Requires permissions, buckets, networking, and file cleanup. | Stores content in memory or a test-owned temporary directory. |
| Payment provider | External service calls have latency, quotas, and financial side effects. | Maintains a test ledger, simulated payment states, and idempotency within needed scope. |
| Clock/system time | Wall-clock time makes tests slow or unstable. | Controllable clock to advance/rewind time per scenario. |

Fakes are typically useful when tests need to interact with a dependency that has behavior and state, without needing every real infrastructure characteristic.

### 2.1. Key benefits

- **Speed:** no need to spin up external systems for every test.
- **Determinism:** initial data and state can be constructed cleanly.
- **Reproducibility:** reconstruct failure scenarios or rare states.
- **Isolation:** reduce influence from network, external services, and shared data.
- **Cost:** runnable in unit/component tests or lightweight pipelines.
- **Observability:** internal Fake state can be read to verify side effects relevant to the test.

Still, these benefits only hold value when the Fake models the needed contract accurately and stays controlled. A Fake with wrong semantics can cause tests to pass falsely.

## 3. Fakes in the Test Doubles Family

Test double is the umbrella term for objects replacing dependencies in testing. Common types serve different purposes.

| Type | Primary Role | Example |
|---|---|---|
| **Dummy** | Passed in to satisfy a parameter but unused. | An empty context in a call that never accesses that context. |
| **Stub** | Returns preconfigured answers to control test inputs. | A payment stub always returning APPROVED. |
| **Fake** | Working behavior implementation, simplified. | A repository backed by a Map supporting add, find, and update operations. |
| **Mock** | Allows setting and verifying expectations about interactions/calls. | Confirming a service calls payment gateway once with a specific amount. |
| **Spy** | Records calls/arguments while optionally forwarding real or wrapped behavior. | Recording email send counts while using a replacement sender. |

Terms are sometimes used slightly differently across frameworks and communities. What matters is understanding the component's role in the test, not relying solely on class or library names.

### 3.1. How does a Fake differ from a Stub?

A Stub normally returns predetermined outcomes. A Fake can process operations and mutate state based on calls.

Example:
- Stub repository: when findById("O-1") is called, always returns a fixed order.
- Fake repository: when save(order) is called, stores order; when findById("O-1") is called, returns the saved order; when delete is called, removes that record.

If an object both stores state and has a few configured responses, it may exhibit traits of both Fake and Stub. Describe the primary purpose and the semantics under test.

### 3.2. A Fake does not have to simulate the entire real system

A Fake repository may only support operations required by the application port within the test scope. It does not need to implement a full query planner, transaction isolation, indexes, replication, or backups like a real database.

However, these differences must be clearly understood. If a test depends on database transactions or concurrency, an in-memory Fake cannot prove those properties on its own.

## 4. When Should You Choose a Fake?

Choose a Fake when a test needs a dependency with executable behavior and controllable state, while the real dependency is too expensive or unsuitable for the test scope.

### 4.1. Suitable scenarios

- Testing domain/application services that need to save and query data.
- Testing workflow handling with queues/messages without needing a real broker.
- Testing file reads/writes requiring controlled content and errors.
- Testing retry/idempotency logic against a simulated ledger.
- Testing expiration times, schedules, or timeouts with a controllable clock.
- Testing states that are hard to construct in a real system.
- Tests running frequently in CI that must be fast and independent.

### 4.2. When should you not rely solely on a Fake?

Do not rely solely on a Fake if the goal is to verify:
- Real database SQL, transactions, locking, isolation, or constraints.
- Schema or migration compatibility.
- Real transport-layer network protocols, TLS, DNS, timeouts, or retries.
- Contracts and behavior of external providers.
- Performance, throughput, resource limits, or scalability of real dependencies.
- Security mechanisms, access permissions, or real infrastructure configurations.
- Race conditions spanning multiple processes/nodes or distributed systems.

You can use a Fake to test logic quickly, then supplement with integration/contract/performance tests at boundaries requiring real evidence.

## 5. Designing a Fake Around an Interface or Contract

A useful Fake should not be written ad hoc with the application depending directly on a test class. Define a boundary that both the real implementation and the Fake satisfy.

For example, the application needs operations to save and find seat holds. A port can be defined:

~~~typescript
type SeatHold = {
  id: string;
  showId: string;
  seatId: string;
  customerId: string;
  expiresAt: number;
};

interface SeatHoldRepository {
  findActive(showId: string, seatId: string, now: number): Promise<SeatHold | undefined>;
  createIfNoActiveHold(hold: SeatHold, now: number): Promise<boolean>;
  findById(id: string): Promise<SeatHold | undefined>;
}
~~~

The real implementation can use database transactions and unique constraints. The Fake can use an in-memory Map. The application service depends solely on the interface.

### 5.1. Why are interfaces important?

- The application does not need to know whether the dependency is a database or a Fake.
- Tests can swap implementations without editing business logic.
- Contracts can be tested across multiple implementations.
- The Fake does not need to expose internal details to the application.
- When swapping databases or providers, the blast radius is clearer.

It is unnecessary to create interfaces for every tiny class. Create abstractions when there is a meaningful dependency boundary, multiple implementations, or genuine testing/substitution needs. Aimless abstractions can add unnecessary code complexity.

### 5.2. The contract must define semantics

An interface specifying only function signatures is not enough. You must define:
- What does findActive return if no record exists?
- Is expiresAt equal to now considered active or expired?
- Does createIfNoActiveHold guarantee not creating two active holds for the same seat?
- On duplicate ID, is the behavior to reject or update?
- Does it return a copy or a reference to the internal object?
- Are errors communicated via exceptions, result types, or responses?

The Fake must obey the agreed-upon semantics. If each implementation interprets rules differently, tests using the Fake will not ensure the application behaves the same way with the real dependency.

## 6. Example: In-Memory Fake Repository

A Fake repository can use a Map to store holds. The following example illustrates simple behavior: finding an active hold and creating a hold if no active hold exists for the same seat.

~~~typescript
type Hold = {
  id: string;
  showId: string;
  seatId: string;
  customerId: string;
  expiresAt: number;
};

interface HoldRepository {
  findActive(showId: string, seatId: string, now: number): Promise<Hold | undefined>;
  createIfNoActiveHold(hold: Hold, now: number): Promise<boolean>;
  findById(id: string): Promise<Hold | undefined>;
}

class InMemoryFakeHoldRepository implements HoldRepository {
  private holds = new Map<string, Hold>();

  private findActiveValue(
    showId: string,
    seatId: string,
    now: number
  ): Hold | undefined {
    for (const hold of this.holds.values()) {
      const sameSeat =
        hold.showId === showId && hold.seatId === seatId;
      if (sameSeat && hold.expiresAt > now) {
        return hold;
      }
    }
    return undefined;
  }

  async findActive(
    showId: string,
    seatId: string,
    now: number
  ): Promise<Hold | undefined> {
    const hold = this.findActiveValue(showId, seatId, now);
    return hold ? { ...hold } : undefined;
  }

  async createIfNoActiveHold(hold: Hold, now: number): Promise<boolean> {
    const existing = this.findActiveValue(hold.showId, hold.seatId, now);
    if (existing) return false;
    if (this.holds.has(hold.id)) return false;

    this.holds.set(hold.id, { ...hold });
    return true;
  }

  async findById(id: string): Promise<Hold | undefined> {
    const hold = this.holds.get(id);
    return hold ? { ...hold } : undefined;
  }

  clear(): void {
    this.holds.clear();
  }
}
~~~

This is a simple example to explain Fakes, not a complete production repository.

### 6.1. Notable details

- The Fake stores state in a Map so create/find operations behave consistently over the object's lifetime.
- Methods return shallow copies so callers cannot accidentally mutate internal objects by changing top-level properties.
- clear allows resetting between tests.
- Current time now is passed in, keeping tests independent of the real clock.
- createIfNoActiveHold demonstrates simplified semantics: do not create a new hold if an active hold already exists for the same seat.
- The check-and-write method has no interleaved await, so in a single-process example two calls cannot both pass the check before writing.

If objects have nested mutable properties, shallow copies are not enough; use immutable value objects, controlled deep copies, or prevent callers from mutating internal state.

This Fake only manages holds and prevents overlapping active holds; it does not yet verify that the seat exists, belongs to the show, or has AVAILABLE status. If those rules belong to the repository contract, add seat state and corresponding tests rather than letting method names promise more than actual behavior.

### 6.2. Limitations of the example

In a single process, the snippet does not simulate:
- Two processes writing to the same seat concurrently.
- Database transactions and locking.
- Distributed race conditions.
- Persistence across restarts.
- Replica lag or connection failures.

Therefore, do not use passing tests on this Fake to conclude the real database enforces uniqueness under concurrent requests. Integration tests with a real database/transactions are required for that risk.

## 7. Using a Fake in an Application Service

An application service can depend on a repository interface:

~~~typescript
class HoldSeatService {
  constructor(private repository: HoldRepository) {}

  async hold(
    input: Hold,
    now: number
  ): Promise<"HELD" | "UNAVAILABLE"> {
    const created = await this.repository.createIfNoActiveHold(input, now);
    return created ? "HELD" : "UNAVAILABLE";
  }
}
~~~

Tests can instantiate the Fake and the service:

~~~typescript
const repository = new InMemoryFakeHoldRepository();
const service = new HoldSeatService(repository);

const first = await service.hold(
  {
    id: "HOLD-1",
    showId: "SHOW-1",
    seatId: "A12",
    customerId: "CUSTOMER-1",
    expiresAt: 5000
  },
  1000
);

const second = await service.hold(
  {
    id: "HOLD-2",
    showId: "SHOW-1",
    seatId: "A12",
    customerId: "CUSTOMER-2",
    expiresAt: 6000
  },
  1000
);
~~~

Expected result:
- first is HELD.
- second is UNAVAILABLE.
- The repository has only one active hold for SHOW-1/A12.

### 7.1. Tests should verify behavior, not internal structure

Prefer checking:
- The result returned by the service.
- Business state observable through the interface.
- Record counts or invariants exposed by the contract.

Avoid letting tests depend on the Map name or how the Fake stores data. If Map is replaced with a list without changing the contract, service tests should not break.

## 8. Fakes Can Simulate State and Simple Rules

A key difference between a Fake and a Stub is that a Fake can change state based on operations.

Example fake payment ledger:
- When receiving a valid charge command, creates a payment record.
- Stores PENDING or APPROVED state.
- Preserves the idempotency key.
- When receiving the same key again, returns the prior transaction result instead of creating a second record.
- Lets tests query payments by reference.

This Fake can test application service orchestration and application-level retry handling.

However, if the Fake reimplements the payment provider's entire complex algorithm, tests may end up only proving the Fake works according to the Fake's own code. Keep Fakes simple and use contract/integration tests to verify real boundaries.

### 8.1. Example: stateful fake vs. preconfigured stub

| Need | Suitable Component |
|---|---|
| Always return APPROVED to test the success branch | Stub |
| Return DECLINED when a test configures a single rejection | Stub or scripted fake depending on scope |
| Store payment records, handle duplicate keys, and query status | Fake |
| Confirm the application calls charge exactly once | Mock/Spy |
| Required parameter unused in the test | Dummy |

Do not pick a Fake just because the name sounds "real." Pick the test double suited to the question the test needs to answer.

## 9. Rules for Designing Reliable Fakes

A Fake should be simple, have clear semantics, and create no surprises.

### 9.1. Preserve key contract rules

- Same operation names/meanings on the interface.
- Same input and output rules.
- Same representation of "not found."
- Same semantics for uniqueness, idempotency, or state if part of the contract.
- Same error categorization at the level callers care about.
- Same time/boundary rules if they affect results.

It is unnecessary to simulate every internal error code of a database/provider. Simulate the parts of the contract that the application actually relies on.

### 9.2. Intentional simplification

A Fake may:
- Use a Map instead of a database.
- Use a list instead of a message broker.
- Use memory instead of object storage.
- Use a controllable clock instead of system time.
- Use an internal ledger instead of a payment provider.

A Fake should not:
- Skip important validation defined in the contract.
- Return success for every input.
- Swallow all exceptions and return a default value.
- Create undeclared side effects.
- Use uncontrolled randomness.
- Depend on the execution order of preceding tests.

### 9.3. Fail fast on unsupported operations

If a Fake only supports part of an interface, out-of-scope operations should raise a clear error or be explicitly marked unsupported. Do not silently return an empty list or fake success, as that can cause tests to falsely pass.

If a Fake implements the full interface yet one feature is unsuitable in a Fake environment, the contract must define valid behavior—such as returning an intentional capability-not-supported error.

## 10. Managing State, Setup, and Reset

Fakes usually hold state in memory. Without proper resets, a subsequent test can inherit data from an earlier test.

### 10.1. Each test should have a clear lifecycle

1. Create a fresh Fake or reset the instance.
2. Seed necessary initial data.
3. Execute the behavior.
4. Verify results.
5. Collect evidence if needed.
6. Clean up resources.

Example:

~~~typescript
describe("HoldSeatService", () => {
  let repository: InMemoryFakeHoldRepository;
  let service: HoldSeatService;

  beforeEach(() => {
    repository = new InMemoryFakeHoldRepository();
    service = new HoldSeatService(repository);
  });

  it("does not create a second active hold for the same seat", async () => {
    // Arrange, Act, Assert
  });
});
~~~

Creating a fresh Fake per test is usually simple and safe. If creation cost is high or a suite shares setup, resets must clear all relevant state.

### 10.2. Avoid state leakage

- Do not use a single mutable Fake singleton for the entire test suite without reason.
- Do not let tests depend on execution order.
- Reset both data and ID/event counters if they affect expected results.
- Do not share the same instance across parallel tests.
- Verify setup after seeding.
- Clean up state in teardown/finally when a Fake holds external resources outside memory.

### 10.3. Seed data explicitly

Provide clear seed functions or factories:
- seedSeat(...)
- seedHold(...)
- seedPayment(...)
- setAccountStatus(...)

Function names should convey setup intent. Avoid a single generic seed function with many optional parameters and hidden defaults, as it makes initial state hard to understand.

## 11. Fakes and Test Determinism

Fakes usually make tests more deterministic, yet a Fake itself can introduce nondeterminism.

Sources of risk:
- Using system time instead of a controllable clock.
- Using unseeded random IDs.
- Relying on unguaranteed iteration order.
- Sharing state across parallel tests.
- Unawaited asynchronous callbacks.
- Failing to reset counters or queues.
- Simulating retries with arbitrary sleeps.

Countermeasures:
- Pass a clock or timestamp into the behavior under test.
- Use fixed IDs or seeded factories.
- Wait on conditions/events instead of fixed sleeps.
- Create a dedicated Fake per test.
- Define message ordering and duplicate rules.
- Log Fake configuration alongside execution when investigating issues.

A Fake should clarify why a test passes or fails, not introduce a new layer of flakiness.

## 12. Fakes Can Simulate Errors and Rare Scenarios

One benefit of Fakes is constructing scenarios difficult to trigger with real dependencies.

Examples:
- Repository returns record not found.
- Message queue receives a message yet the consumer has not processed it.
- Payment ledger declines a transaction.
- File store reports out of disk space per scenario.
- Clock is pushed past an expiration timestamp.
- Dependency returns a timeout or transient error.
- One operation succeeds while the next fails.

A Fake can offer explicit configuration methods like failNextSave() or setUnavailable(true). Still, when only a fixed response is needed, a Stub may be simpler.

### 12.1. Failure simulation must be consistent

If a Fake reports a storage error:
- Was the record partially saved?
- Do retries create duplicates?
- Is pre-failure state preserved?
- Is the error propagated to the caller per contract?
- Did any side effects occur before the error?

Do not merely throw arbitrary exceptions. Simulate the exact failure point and post-failure state according to the contract under test.

## 13. Contract Tests: Ensuring Fakes Do Not Drift Too Far from Real Implementations

A Fake and the real implementation can implement the same interface yet behave differently. Contract tests help verify shared semantics.

### 13.1. How to organize

Create a test suite describing the repository contract:
- Saving a record and retrieving it again.
- Duplicate IDs handled per rules.
- findActive applies expiration timestamps accurately.
- Never creating two active holds for the same seat.
- Returning "not found" per defined semantics.
- Preventing callers from mutating internal state unintentionally.

Run the same contract suite against:
1. InMemoryFakeHoldRepository.
2. Real DatabaseHoldRepository in an integration environment.

### 13.2. What contract tests prove and do not prove

Contract tests can prove that implementations yield equivalent outcomes for the described behaviors and tested data.

They do not by themselves prove:
- Database performance under heavy load.
- Correct transaction isolation under all races.
- Working failover/replication.
- Proper handling of network timeouts.
- Safe production migrations.

Those properties require dedicated tests in corresponding environments.

### 13.3. Do not write contracts merely to match the Fake

Contracts must derive from approved requirements, APIs/interfaces, and semantics. If expected results are written from the Fake's current behavior and the real implementation is forced to match it, the team may end up legitimizing a flawed assumption.

## 14. Avoiding Common-Mode Defects Between Fakes and Code Under Test

One risk is that the Fake and production implementation share the same buggy algorithm, causing tests to pass because both contain the same defect.

For example, the production service and Fake repository both calculate expiration in local time, whereas requirements specify server UTC. A contract test using the same helper fails to catch the bug.

Ways to reduce risk:
- Derive expected results from independent requirements.
- Use hand-calculated examples or reviewed test vectors.
- Do not copy-paste production implementation into the Fake.
- Verify invariants through observable results.
- Run contract tests on the real implementation.
- Add integration tests for technology-specific properties.
- Review intentional differences between the Fake and the real dependency.

A Fake should model the minimal contract, not replicate the exact code path under test.

## 15. Fakes for Files, Queues, and Clocks

### 15.1. Fake file store

A Fake file store can store filenames and contents in a Map:
- write(path, content)
- read(path)
- exists(path)
- delete(path)

It suits testing application file handling and naming/path rules. However, it does not prove filesystem permissions, disk space, locking, symlinks, or real OS semantics.

### 15.2. Fake message queue

A Fake queue can:
- Enqueue messages.
- Dequeue messages in order.
- Ack/nack.
- Track message IDs and delivery counts.
- Simulate duplicates or delays per scenario.

It helps test event-handling logic, but does not replace testing a real broker for persistence, ordering, partitioning, consumer groups, or network failures.

### 15.3. Fake clock

A fake clock can return test-controlled time:
- now() returns the simulated current instant.
- advanceBy(duration) moves time forward.
- set(time) sets a specific timestamp.

Used to test expiries, retry windows, schedules, and timeouts without waiting in real time. Still, verify integration with the real scheduler/runtime if the system depends on timers or distributed clocks.

## 16. Comparing Fakes with Real Dependencies and Choosing Test Levels

| Level | How Is a Fake Typically Used? | Additional Evidence to Consider |
|---|---|---|
| Unit | Fake repository/service to test coordination logic. | Unit tests of pure domain logic. |
| Component | Fake dependencies outside the component. | Component tests with necessary real configs. |
| Integration | Fake out-of-scope dependencies; use real dependencies at the boundary under test. | Contract tests, DB/provider integration. |
| System | May use sandboxes/fakes for hard-to-reach external systems. | E2E with representative or real dependencies per objective. |
| Acceptance | May use fakes in controlled demo environments. | UAT/operational tests on appropriate workflows and integrations. |

There is no rule that unit tests must use Fakes or integration tests must not use Fakes. What matters is what the test is proving and which dependencies are in scope.

## 17. Anti-Patterns When Building Fakes

| Anti-Pattern | Why It Is Dangerous | How to Improve |
|---|---|---|
| Fake always returns success | Does not simulate rejections and error conditions. | Implement needed semantics and explicit failure scenarios. |
| Fake returns defaults when unsupported | Hides tests calling wrong contracts. | Fail fast or report capabilities explicitly. |
| Fake contains too much logic | Easily becomes a second system with its own bugs. | Keep scope small, focused on used contract. |
| Fake copy-pastes production code | Can share the exact same defects. | Model contract independently with separate test vectors. |
| Fake never resets | Tests depend on execution order. | Dedicated instances or thorough resets. |
| Fake skips validation | Tests pass despite invalid inputs. | Keep validation belonging to the contract. |
| Fake simulates concurrency sequentially | Creates a false sense of testing races. | Use proper integration/concurrency tests. |
| Fake used in performance tests instead of real dependency | Results do not represent real systems. | Use infrastructure/benchmarks aligned with goals. |
| Fake never checked against contract | Behavior gradually drifts from real adapter. | Run shared contract suites. |
| Fake treated as production-ready | Lacks durability, security, and operations. | Keep Fakes in test scope; never deploy by mistake. |

## 18. Process for Building and Maintaining Fakes

A practical workflow:

1. **Define the test question:** which dependency does the test need to isolate from and why?
2. **Define the contract:** list key operations, semantics, errors, and invariants.
3. **Choose simplification scope:** decide what to simulate and what is out of scope.
4. **Implement the Fake:** use simple structures, clear state, and reset support.
5. **Write contract tests:** verify the Fake adheres to the defined contract.
6. **Use in tests:** verify application logic and necessary workflows.
7. **Add integration tests:** verify properties only the real dependency can prove.
8. **Review fidelity:** update when contracts change; do not bloat the Fake unnecessarily.
9. **Manage lifecycle:** ensure the Fake is only used in test/dev contexts and cannot be wired into production by mistake.

### 18.1. Metadata to record

- Fake name and implemented interface.
- Objective of tests using it.
- Simulated behaviors.
- Unsupported behaviors.
- How to seed/reset.
- Contract suites executed.
- Known differences from real implementation.
- Owner and maintenance location.

## 19. Practice Exercise

### Scenario

A ticket booking application service needs to:
- Find seats.
- Create holds.
- Send payment commands.
- Receive payment status.
- Issue tickets after payment succeeds.

The team wants fast service tests without spinning up a database or calling the real payment provider.

**Requirements:**
1. Propose interfaces/ports for the repository and payment gateway.
2. Decide which parts should use Fake, Stub, Mock, or Spy.
3. Design an in-memory Fake repository storing holds.
4. Design a Fake payment ledger with idempotency keys.
5. Describe setup/reset so every test is independent.
6. Write at least three shared contract tests for both the Fake and real implementation.
7. List risks requiring integration tests with a real database/provider.

### Solution hints

One option:
- Fake repository for creating/finding holds and querying state.
- Fake payment ledger if testing multi-step flows, states, and idempotency.
- Stub if only forcing the provider to return APPROVED or DECLINED.
- Mock/Spy if the question is whether the application calls gateway once with the right amount/reference.

Contract tests could include:
- Creating a hold and querying it back yields the same record.
- Expired holds are no longer returned as active at the given timestamp.
- Never creating two active holds for the same seat.
- Payment with the same idempotency key does not create a second logical transaction.

Integration tests to add:
- Unique constraints/transactions under concurrency.
- Persistence and migrations.
- Timeouts/retries over the network.
- Provider contracts and callbacks.
- Security, credentials, and real side effects in a sandbox.

## 20. Fake Specification Template and Checklist

### 20.1. Fake specification template

~~~text
FAKE NAME:
INTERFACE / PORT:
PURPOSE:
TESTS USING THIS FAKE:

SUPPORTED BEHAVIOR:
- Operations:
- State transitions:
- Validation:
- Error scenarios:
- Idempotency / uniqueness:

SIMPLIFICATIONS:
- Behavior intentionally not modeled:
- Technology characteristics not represented:

STATE MANAGEMENT:
- Seed/setup:
- Reset/cleanup:
- Isolation per test/run:

CONTRACT VALIDATION:
- Shared contract tests:
- Last verified version:
- Known differences from real implementation:

OWNERSHIP:
- Maintainer:
- Test environment only:
~~~

### 20.2. Checklist

**Selection**
- [ ] Does the test need stateful behavior or only fixed responses?
- [ ] Does the real dependency have cost/side effects unsuitable for the test?
- [ ] Does the Fake match the right boundary and objective?

**Design**
- [ ] Does the Fake implement the same interface/contract?
- [ ] Are input, output, state, and error semantics clear?
- [ ] Is the simplification scope documented?
- [ ] Does it avoid copy-pasting production algorithms?
- [ ] Do out-of-scope operations fail clearly?

**Usage**
- [ ] Is setup/seed/reset independent?
- [ ] Is mutable state never shared across parallel tests?
- [ ] Do expected results have an independent oracle?
- [ ] Do tests avoid depending on internal Fake structure?

**Evidence and limits**
- [ ] Have shared contract tests been run?
- [ ] Do real integration tests cover transactions, concurrency, networking, and providers?
- [ ] Are differences from the real dependency documented?
- [ ] Can the Fake never be misconfigured in production?
- [ ] Are owner and lifecycle defined?

## 21. Remember

**A Fake is a working replacement implementation, simplified for testing purposes.** Fakes typically hold state and implement part of a dependency's semantics, such as an in-memory repository or a test payment ledger. It differs from a Stub that only returns predetermined answers, a Mock that verifies interaction expectations, and a Spy that records calls.

Design Fakes around interfaces/contracts, keep scope small, manage state and resets explicitly, keep outcomes deterministic, and document limitations. Use shared contract tests to lower the risk of Fakes drifting from real implementations, and supplement with integration/performance/security tests at boundaries a Fake cannot represent.

A passing test with a Fake proves the application behaves correctly within the tested replacement model; it does not by itself prove the real database, network, provider, or infrastructure works properly. Before choosing a Fake, ask: **"Which behavior do I need to test, what can be simplified, which contract rules must hold, and what evidence is still needed from the real dependency?"**
