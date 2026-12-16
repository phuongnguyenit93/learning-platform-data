# Replacing Stateful Complex Mocks with Small Fakes

## Learning Objectives

In Java unit tests, Mockito is well suited for **isolating dependencies** and observing interactions: `when(repository.find(...)).thenReturn(...)`, `verify(publisher).publish(...)`, or `ArgumentCaptor` to inspect outbound data. However, when a business scenario requires **multiple sequential stateful calls**, tests sometimes turn a Mockito mock into a miniature data store using `thenAnswer`, `doAnswer`, a `Map`, counters, and ordered return rules. At that point, mock configuration can become longer and harder to read than the logic under test.

In the **Refactoring and Maintenance** chapter of this module practicing test doubles, Mockito, stubbing, argument matchers, and verification, this lesson helps you:

- Spot signs of a **stateful complex mock**: `Answer` mutating data, `thenReturn` chains, invocation counters, `reset`, and shared fixtures.
- Distinguish **stub**, **mock**, **fake**, and **spy** by role, not merely by the library name in use.
- Design a **small in-memory fake** implementing the same interface as the real dependency, keeping only the rules needed for unit tests.
- Migrate from `when(...).thenAnswer(...)` and `doAnswer(...)` to a `Map`-backed fake while still using Mockito mocks for other side effects.
- Test flows for **first submission, replayed requests, conflicting data, independent requests, invalid input, and downstream failures**.
- Write JUnit 5 tests using the **real SUT** and combining state assertions with meaningful `verify(...)`.
- Avoid turning the fake into **a replica of a database or SDK** with queries, transactions, locks, and unnecessary behavior.
- Recognize the limits of a fake: it **does not prove transactions, concurrency, persistence across restarts, or external systems**.
- Use mutation checks and a review checklist to protect business rules without creating tests brittle under refactoring.

Examples use **Java 17+, JUnit Jupiter 5, and Mockito**; `record` types represent immutable data. Storage contracts are explicitly defined so every example can be read standalone within this lesson.

## 1. When Does a Mockito Mock Start "Holding Too Much State"?

A simple mock only needs to return a fixed result for a single call:

```java
when(repository.findByRequestId("REQ-7"))
    .thenReturn(Optional.empty());
```

That is useful if the SUT only reads once and returns a result. Yet in a realistic scenario, the SUT may:

1. Check whether the request has already been processed.
2. Persist a new record if the request does not exist yet.
3. Look up the same request again when the caller retries.
4. Reject retries carrying a different payload.
5. Ensure side effects are not duplicated.

To simulate those steps, a test author might configure:

- `when(find(...)).thenAnswer(...)` reading a `Map` inside the test.
- `doAnswer(...).when(repository).insert(...)` writing into the `Map`.
- A counter to distinguish the first call from subsequent calls.
- A list recording inserted payloads.
- Multiple `verify(..., times(n))` or `InOrder` checks measuring the call sequence.
- `reset(repository)` between phases and re-stubbing based on prior state.

`thenAnswer` is not inherently bad. The problem arises when **the test is implementing a state store using Mockito syntax**, instead of having a small fake object with readable behavior.

### Code Review Signals

| Signal | Risk | Question to Ask |
|---|---|---|
| Multiple `Answer` lambdas reading/writing a shared `Map` | Storage rules are scattered inside the fixture | Can this be consolidated into `InMemoryRepository`? |
| `AtomicInteger` just to sequence responses | Test is coupled to internal call counts | Isn't final business state what needs protection? |
| `thenReturn(empty, existing, existing)` | Test assumes an exact number of reads | If the SUT adds another read check, does the test break? |
| `reset(mock)` mid-scenario | Loses interaction history and can hide bugs | Is reset being used to simulate state transitions? |
| `verifyNoMoreInteractions` on every dependency | Tests fail easily when metrics/caching are added | Which interactions truly belong to the contract? |
| Test fixture contains duplicate/insert logic | Hidden implementation, hard to verify | Should we create an explicit fake with a clear contract? |
| Tests mutate a global `Map` across `@Test` methods | Results depend on test execution order | Would a fresh fake per test solve this? |

**Refactoring goal:** move the "state-holding dependency" into a named fake with an explicit contract, letting tests focus on **the SUT's business behavior**.

## 2. Choosing a Test Double by the Question You Need to Answer

| Type | Behavior | Best Suited When |
|---|---|---|
| **Stub** | Returns prearranged responses | Only one or a few independent answers are needed |
| **Mock** | Can stub and record calls for `verify` | The key contract is **which port was called, with what data** |
| **Fake** | A simplified implementation with real behavior/state | Testing **write → read → retry → state change** sequences |
| **Spy** | Observes/intercepts an object with real methods | Clear reason to keep call-through; aware of risks when real methods run |

These are **testing roles**, not absolute categories dictated by a library. A Mockito mock using `doAnswer` to maintain a `Map` has essentially been turned into **fake-like behavior**; moving that behavior into a small class does not change the test's objective, it clarifies its structure.

**Practical principle:** mock what you want to **observe calls on**, fake what you need to **observe state on**. Both can be combined in the **same test**.

## 3. Sample Contract: Holding Seats by Request ID and Preventing Duplicate Processing

Consider an event seat-hold workflow. Callers may resend the same request if the network times out; the service must handle **safe replay**:

- A new request with a valid `requestId` creates exactly one `SeatHold`.
- An existing request ID with the **same event and seat count** returns the existing record without re-allocating or re-publishing.
- The same request ID with a **different payload** must be rejected.
- Two different request IDs can create two distinct records.
- Invalid input must be rejected **before touching any dependency**.

### Data and Ports

```java
import java.util.Optional;

record SeatHold(
    String requestId,
    String eventId,
    int seats
) {}

interface HoldRepository {
    Optional<SeatHold> findByRequestId(String requestId);

    // Contract: insert new only; must not overwrite an existing requestId.
    void insert(SeatHold hold);
}

interface InventoryPort {
    // Interacts with the external seat-allocation system.
    void allocate(String eventId, int seats);
}

interface HoldPublisher {
    // Publishes a newly created hold record.
    void published(SeatHold hold);
}
```

The `insert` contract **differs** from an upsert-style `save`: inserting for an already-existing request ID must be rejected. We decide this **before creating the fake**, so the fake does not invent its own semantics.

Ports form dependency boundaries; unit tests do not need to know whether the database uses JPA, JDBC, Redis, or any SDK.

### Real SUT

```java
import java.util.Optional;
import java.util.Objects;

final class SeatHoldService {
    private final HoldRepository repository;
    private final InventoryPort inventory;
    private final HoldPublisher publisher;

    SeatHoldService(
            HoldRepository repository,
            InventoryPort inventory,
            HoldPublisher publisher) {
        this.repository = Objects.requireNonNull(repository);
        this.inventory = Objects.requireNonNull(inventory);
        this.publisher = Objects.requireNonNull(publisher);
    }

    SeatHold placeHold(
            String requestId,
            String eventId,
            int seats) {
        if (requestId == null
                || !requestId.matches("[A-Z0-9-]+")
                || eventId == null
                || eventId.isBlank()
                || seats <= 0) {
            throw new IllegalArgumentException("Invalid hold request");
        }

        Optional<SeatHold> previous =
            repository.findByRequestId(requestId);

        if (previous.isPresent()) {
            SeatHold existing = previous.get();

            if (!existing.eventId().equals(eventId)
                    || existing.seats() != seats) {
                throw new IllegalArgumentException(
                    "Request ID conflicts with existing hold"
                );
            }

            // Replay with same payload: no second side effect.
            return existing;
        }

        inventory.allocate(eventId, seats);

        SeatHold created =
            new SeatHold(requestId, eventId, seats);
        repository.insert(created);
        publisher.published(created);

        return created;
    }
}
```

**Important note on example scope:** the SUT above has idempotency logic in a **sequential** flow and does not establish distributed transactions. Two concurrent requests could still both observe `Optional.empty()` before either inserts; allocation and publishing could also hit issues on I/O failures. We will distinguish those boundaries in later sections rather than treating the fake as a guarantee of atomicity.

## 4. Old Approach: Turning a Mockito Mock into a Stateful Repository

A test can build simulated state directly using `Answer`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class StatefulMockitoRepositoryTest {
    @Test
    void replayReturnsPreviouslyInsertedHold() {
        Map<String, SeatHold> state = new HashMap<>();

        HoldRepository repository = mock(HoldRepository.class);
        InventoryPort inventory = mock(InventoryPort.class);
        HoldPublisher publisher = mock(HoldPublisher.class);

        // Answer each read based on the current Map.
        when(repository.findByRequestId(anyString()))
            .thenAnswer(call -> Optional.ofNullable(
                state.get(call.getArgument(0, String.class))
            ));

        // Each insert mutates the test's Map.
        doAnswer(call -> {
            SeatHold hold = call.getArgument(0, SeatHold.class);
            SeatHold previous =
                state.putIfAbsent(hold.requestId(), hold);

            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate request ID"
                );
            }
            return null; // insert(...) is void.
        }).when(repository).insert(any(SeatHold.class));

        SeatHoldService service =
            new SeatHoldService(repository, inventory, publisher);

        SeatHold first =
            service.placeHold("REQ-7", "EVENT-A", 2);
        SeatHold replay =
            service.placeHold("REQ-7", "EVENT-A", 2);

        assertEquals(first, replay);
        assertEquals(1, state.size());
        verify(repository).insert(first);
        verify(inventory).allocate("EVENT-A", 2);
        verify(publisher).published(first);
    }
}
```

This test **can be completely accurate** and tests the scenario. But look at the **Arrange** section:

- A `Map` has to exist in the test.
- `thenAnswer` has to know how to extract the key from `InvocationOnMock`.
- `doAnswer` has to extract `SeatHold`, check duplicates, write to the `Map`, and return `null` because the method is `void`.
- Storage logic is mixed with Mockito stubbing and verification.
- If more similar tests are added, each test risks **duplicating or diverging on repository rules**.

At this point, the test is no longer just saying "Given an empty repository". It is **programming a mini repository inside Mockito statements**.

### When Should `Answer` Still Be Kept?

`thenAnswer` or `doAnswer` remains appropriate if the faked behavior is a one-line calculation, a callback, or an argument-dependent response that **does not need to maintain complex state**. You are not required to create a fake for every small transformation.

Refactoring to a fake becomes worthwhile when **the behavior has a name, carries state, and is used across multiple scenarios**.

## 5. The Trap of Sequential Stubbing: Not the Same as Holding State

Another misleading approach:

```java
when(repository.findByRequestId("REQ-7"))
    .thenReturn(
        Optional.empty(),
        Optional.of(new SeatHold("REQ-7", "EVENT-A", 2))
    );
```

The intent is "not present the first time, present the second time". Yet this is a **scripted reply by call count**, not a repository with real state.

If the SUT refactors to read twice for consistency verification, the second answer is consumed **before insert**, making the test reflect a false world. Conversely, if the SUT removes a read, the test may receive the wrong answer at a later step.

**Core difference:**

- A `thenReturn(a, b)` chain depends on **invocation count**.
- A fake depends on **what has actually been inserted**.
- If the test's objective is "write then read back the same request", a stateful fake expresses that more directly than stubbing order.

Not every `thenReturn` chain is wrong: when testing a **retry contract with responses changing per attempt**, sequential stubbing can fit very well. Just do not use it as a vague substitute for persistence state.

## 6. Small Fake: An In-Memory Implementation of One Exact Contract

We extract storage behavior into a test-only class:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemoryHoldRepository implements HoldRepository {
    private final Map<String, SeatHold> holds = new HashMap<>();
    private int successfulInserts;

    @Override
    public Optional<SeatHold> findByRequestId(String requestId) {
        return Optional.ofNullable(holds.get(requestId));
    }

    @Override
    public void insert(SeatHold hold) {
        Objects.requireNonNull(hold, "hold");

        if (holds.containsKey(hold.requestId())) {
            throw new IllegalStateException(
                "Duplicate request ID"
            );
        }

        holds.put(hold.requestId(), hold);
        successfulInserts++;
    }

    // Test-only observations; not part of the production API.
    int size() {
        return holds.size();
    }

    int successfulInsertCount() {
        return successfulInserts;
    }
}
```

**This is a fake, not a Mockito mock:**

- It **executes** `findByRequestId` using a `Map`.
- It **executes** `insert` and mutates real in-memory state.
- It enforces the **no-overwrite** constraint per the stated contract.
- It needs no `when`, `doAnswer`, `reset`, or `verify` to express write-then-read.
- `SeatHold` is an immutable Java `record`, so returning the same record does not expose a complex mutable entity.

The fake has only the two port operations, one `Map`, and one test-only counter. There is no SQL parser, transaction manager, background worker, retry engine, or HTTP client.

### Why Place the Counter in the Fake?

The counter is a **lightweight observation** showing how many successful inserts occurred, useful when the contract is "never create a second record". However, do not add dozens of counters like `findCount`, `insertAttemptCount`, `hashCount`, `cacheHitCount` just to mimic every SUT call.

When `size() == 1` and the right data suffice as evidence, you can drop `successfulInsertCount()` to make the fake even smaller.

## 7. Switching Tests to the Fake: Shorter Arrange, Clearer Intent

JUnit 5 + `MockitoExtension` example using a fake for the repository and mocks for side effects:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class SeatHoldServiceWithFakeTest {
    @Mock InventoryPort inventory;
    @Mock HoldPublisher publisher;

    private InMemoryHoldRepository repository;
    private SeatHoldService service;

    @BeforeEach
    void setUp() {
        // A FRESH fake for EACH test.
        repository = new InMemoryHoldRepository();
        service = new SeatHoldService(
            repository, inventory, publisher
        );
    }

    @Test
    void firstSubmissionAndReplayKeepOneHold() {
        SeatHold first =
            service.placeHold("REQ-7", "EVENT-A", 2);
        SeatHold replay =
            service.placeHold("REQ-7", "EVENT-A", 2);

        SeatHold expected =
            new SeatHold("REQ-7", "EVENT-A", 2);

        assertEquals(expected, first);
        assertEquals(first, replay);
        assertEquals(
            java.util.Optional.of(expected),
            repository.findByRequestId("REQ-7")
        );
        assertEquals(1, repository.size());
        assertEquals(1, repository.successfulInsertCount());

        // External interactions happen exactly once.
        verify(inventory, times(1)).allocate("EVENT-A", 2);
        verify(publisher, times(1)).published(expected);
    }
}
```

The test has three layers of evidence:

1. **Business output:** both calls return the same valid record.
2. **Fake state:** the repository retains one record after replay.
3. **Side effects via mocks:** inventory and publisher each receive exactly one call per the contract.

In this test, we **do not verify how many times `repository.findByRequestId` was called**. A refactor that re-reads for an internal check should not fail the test if business behavior remains intact.

There is no need to write `verifyNoMoreInteractions(inventory, publisher)` after every test. Add it only if the contract truly forbids **any** other interaction, rather than just forbidding duplicate allocation/publishing.

## 8. Same Key with Different Payload Test: Protecting Against Conflicts

Add the following method to `SeatHoldServiceWithFakeTest` declared in section 7:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

@Test
void sameRequestIdWithDifferentPayloadIsRejected() {
    SeatHold existing =
        service.placeHold("REQ-7", "EVENT-A", 2);

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.placeHold("REQ-7", "EVENT-B", 2)
    );

    assertEquals(
        "Request ID conflicts with existing hold",
        error.getMessage()
    );
    assertEquals(1, repository.size());
    assertEquals(1, repository.successfulInsertCount());
    assertEquals(
        java.util.Optional.of(existing),
        repository.findByRequestId("REQ-7")
    );

    // Side effects occurred for the valid first request, no second time.
    verify(inventory, times(1)).allocate("EVENT-A", 2);
    verify(publisher, times(1)).published(existing);
}
```

In practice, you can also add a test with the same key but **different seat count**. What matters is testing the **substance of the idempotency contract**, without needing to simulate real database transactions.

If the SUT drops the payload comparison logic, the test will stop throwing the exception and might wrongly return the old record. The exception assertion catches that bug.

## 9. Two Independent Request IDs Test: Fake Stores Two Records

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Add to SeatHoldServiceWithFakeTest.
@Test
void differentRequestsCreateTwoIndependentHolds() {
    SeatHold first =
        service.placeHold("REQ-7", "EVENT-A", 2);
    SeatHold second =
        service.placeHold("REQ-8", "EVENT-A", 2);

    assertEquals(2, repository.size());
    assertEquals(2, repository.successfulInsertCount());
    assertEquals(
        java.util.Optional.of(first),
        repository.findByRequestId("REQ-7")
    );
    assertEquals(
        java.util.Optional.of(second),
        repository.findByRequestId("REQ-8")
    );

    verify(inventory, times(2)).allocate("EVENT-A", 2);
    verify(publisher).published(first);
    verify(publisher).published(second);
}
```

**Note on verification:** in this scenario there are **two independent requests**, so the service executes `inventory.allocate("EVENT-A", 2)` **twice**. Mockito's `verify(inventory).allocate("EVENT-A", 2)` defaults to `times(1)` and would FAIL on a correct SUT. Use `verify(inventory, times(2))` as shown in the test, because the allocation count is part of the contract for two independent requests. For the publisher, the two calls carry **different payloads** by request ID, so `verify(publisher).published(first)` and `verify(publisher).published(second)` each count once.

This example is a reminder that tests themselves can be wrong due to assumptions about interaction counts; never add `times(n)` out of habit without grounding it in requirements.

## 10. Invalid Input Test: Creates No State and Emits No Side Effects

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Add to SeatHoldServiceWithFakeTest.
@Test
void invalidRequestNeverAllocatesOrPublishes() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.placeHold(" ", "EVENT-A", 2)
    );

    assertEquals(0, repository.size());
    assertEquals(0, repository.successfulInsertCount());
    verifyNoInteractions(inventory, publisher);
}
```

When input is invalid, the test does not need to stub the repository or side-effect mocks. `SeatHoldService` rejects the request before touching any dependency.

If validation logic is removed, the service could write to the fake and call mocks; the test FAILS because it no longer throws the expected exception or state/interaction assertions fail.

## 11. An Easy-to-Miss Bug: Mock Default Values Can Create False Success

Suppose instead of a fake you only create a Mockito repository mock:

```java
HoldRepository repository = mock(HoldRepository.class);

SeatHoldService service = new SeatHoldService(
    repository, inventory, publisher
);

service.placeHold("REQ-7", "EVENT-A", 2);
service.placeHold("REQ-7", "EVENT-A", 2);
```

If `findByRequestId(...)` is not stubbed, Mockito returns a default value suitable for `Optional`, typically `Optional.empty()` in modern configurations. Then **both calls can go down the new-request branch**, resulting in duplicate allocation/publishing.

A fake works differently: after `insert`, the next `findByRequestId("REQ-7")` **actually sees the record**. Therefore, a fake fits tests describing **state progression** much better.

**Even so, a fake alone does not prove the SUT is right if a test only asserts the fake has one element without checking side effects.** Always identify what contract needs protection.

## 12. Testing the Fake Contract Directly: Avoiding a "Lying" Fake

If a fake is used across many unit tests, it should itself have a few **very small** tests ensuring it matches port semantics.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class InMemoryHoldRepositoryContractTest {
    @Test
    void insertedHoldCanBeReadByRequestId() {
        InMemoryHoldRepository repository =
            new InMemoryHoldRepository();

        assertEquals(
            Optional.empty(),
            repository.findByRequestId("REQ-7")
        );

        SeatHold hold = new SeatHold("REQ-7", "EVENT-A", 2);
        repository.insert(hold);

        assertEquals(
            Optional.of(hold),
            repository.findByRequestId("REQ-7")
        );
        assertEquals(1, repository.size());
    }

    @Test
    void duplicateInsertDoesNotOverwriteExistingHold() {
        InMemoryHoldRepository repository =
            new InMemoryHoldRepository();

        SeatHold first = new SeatHold("REQ-7", "EVENT-A", 2);
        SeatHold conflict = new SeatHold("REQ-7", "EVENT-B", 4);

        repository.insert(first);

        assertThrows(
            IllegalStateException.class,
            () -> repository.insert(conflict)
        );

        assertEquals(
            Optional.of(first),
            repository.findByRequestId("REQ-7")
        );
        assertEquals(1, repository.successfulInsertCount());
    }
}
```

If the fake drops its duplicate check and overwrites data with `put(...)`, the test catches the divergence from the chosen `insert` contract.

**Do not overstate this contract test suite, though:** it proves the fake maintains minimal semantics on **one thread in RAM**. To prove the real database adapter enforces unique constraints, tests against a real database/schema or suitable integration environment are required.

## 13. Simulating Downstream Failure: A Stateful Fake Is Still Not a Transaction

Another test highlights an important boundary. In the SUT, the order is:

```text
inventory.allocate(...)
repository.insert(...)
publisher.published(...)
```

If `publisher.published(...)` throws an exception **after repository insert**, the fake has already recorded the item in memory. A test can observe this:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Add to SeatHoldServiceWithFakeTest.
@Test
void publisherFailureDoesNotMagicallyRollBackFakeState() {
    doThrow(new IllegalStateException("broker unavailable"))
        .when(publisher).published(any(SeatHold.class));

    assertThrows(
        IllegalStateException.class,
        () -> service.placeHold("REQ-7", "EVENT-A", 2)
    );

    assertEquals(1, repository.size());
    assertEquals(
        java.util.Optional.of(
            new SeatHold("REQ-7", "EVENT-A", 2)
        ),
        repository.findByRequestId("REQ-7")
    );
    verify(inventory).allocate("EVENT-A", 2);
}
```

The test above **does not prove transaction rollback**. On the contrary, it demonstrates the limitation of the sample SUT: the publisher can fail after inventory has been allocated and the record inserted.

There are several production approaches depending on business requirements:

- Local transactions protecting changes **within the same database**.
- **Transactional outbox** to persist state and the event to publish in one transaction, with a publisher dispatching separately later.
- **Idempotent consumer/publisher** design and controlled retries.
- Compensation/saga when operations outside the transaction have already executed.
- Unique constraints or atomic inserts to prevent duplicate writes under contention.

The simple fake here does not attempt to simulate all those choices. If you need evidence of rollback, outbox, or concurrency, you must use **integration tests** at the real boundaries.

## 14. How Does a Fake Differ from a Real Database?

| Characteristic | `InMemoryHoldRepository` Here | Production Repository/DB |
|---|---|---|
| Lookup by request ID | `Map.get` | SQL/NoSQL query or key lookup |
| Unique insert | `containsKey` then `put` | Unique index/constraint or atomic write depending on DB |
| Data across restarts | Lost when object is discarded | Can be durable on disk, depending on configuration |
| Transaction rollback | **None** | Depends on transaction manager and boundaries |
| Isolation across transactions | **None** | Depends on isolation level |
| Race conditions | `HashMap` is not thread-safe | Needs DB/application synchronization mechanisms |
| Schema validation | None beyond what fake explicitly codes | Constraints, column types, migrations |
| Sort/filter queries | None unless port requires them | DB can support them |
| I/O errors, connection pools | Not simulated | Can occur |
| Test state control | **Excellent, fast, deterministic** | Requires data and infrastructure setup/cleanup |

**Principle:** a fake only needs to be faithful enough to the **port contract unit tests rely on**. It is not a general-purpose database emulator.

If the port later adds `delete` or `findAllByEvent`, add behavior to the fake only when tests genuinely need it and the contract is clear. Do not jump ahead of production by building a large persistence layer in tests.

## 15. Mockito's Rightful Place: Verifying Side Effects

Even when the repository uses a fake, Mockito remains very useful for `InventoryPort` and `HoldPublisher`.

### Why Use a Mock for the Publisher?

Suppose the business rule requires **publishing only once** when a new request is created. The publisher is a side-effect port; the test does not need a real broker, only to observe whether the SUT calls it properly:

```java
SeatHold expected =
    new SeatHold("REQ-7", "EVENT-A", 2);

SeatHold result =
    service.placeHold("REQ-7", "EVENT-A", 2);

assertEquals(expected, result);
verify(publisher).published(expected);
```

This is a meaningful verification. If the SUT omits publishing, the return-value assertion might still PASS, but `verify(publisher)` will FAIL.

### Using `ArgumentCaptor` When Outbound Data Is Constructed Fresh

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After service.placeHold("REQ-7", "EVENT-A", 2):
ArgumentCaptor<SeatHold> captor =
    ArgumentCaptor.forClass(SeatHold.class);

verify(publisher).published(captor.capture());

SeatHold sent = captor.getValue();
assertEquals("REQ-7", sent.requestId());
assertEquals("EVENT-A", sent.eventId());
assertEquals(2, sent.seats());
```

This is the **Then** section of a test that already has `service` and `publisher`. `SeatHold` is a record with value-based `equals`, so `verify(publisher).published(expected)` is usually **shorter than a captor**. A captor is helpful when a payload has many fields or needs individual condition checks.

**Do not use a captor to replace a stateful fake:** a captor only records **arguments of mock calls**; it does not create state that a subsequent `findByRequestId` call can automatically observe.

## 16. A Small Fake Should Not Verify Internal Interactions Itself

A design smell when writing fakes:

```java
class OverEngineeredFakeRepository {
    // Do not add these by default:
    int findCallCount;
    int insertCallCount;
    java.util.List<String> exactMethodOrder;
    java.util.List<String> stackTraces;
    boolean simulateTransactionRollback;
    // ... lots of state solely for verifying implementation ...
}
```

If a fake has more fields than the real repository or needs a DSL to configure expectations, you may simply have moved **complex mocks to complex fakes**.

A good fake:

- Has **one purpose**: storing seat-hold records by request ID.
- Has minimal state: `Map<String, SeatHold>`.
- Implements only the methods on `HoldRepository`.
- Does not manage schedulers, database transactions, or HTTP.
- Does not care how many times `SeatHoldService` calls `find`.
- Creates a fresh fake per test, sharing no state across the suite.

If you need to observe "the first insert occurred", `size()` or reading by key usually suffices. Keep `successfulInsertCount()` only when the count of **new creations** needs to be stated explicitly.

## 17. When Fakes Can Also Create Brittle Tests

Fakes are not the optimal choice for every situation. Risks to weigh:

1. **Overly clever fakes:** simulating rollback, retries, caches, or clocks with rules that differ from production.
2. **Contract drift:** the real port is upsert while the fake rejects duplicates, or vice versa.
3. **Shared state:** a singleton fake reused across tests makes results order-dependent.
4. **Putting assertions inside the fake:** the fake throws errors when callers invoke methods "out of order" even though the contract specifies none.
5. **Tests asserting object identity:** `assertSame` when the contract only requires equal data; a real DB may return new object instances.
6. **Faking failures beyond capability:** a `HashMap` fake does not prove deadlock/timeout/serialization handling.
7. **Accidental global state in fakes:** if there is a static `Map`, requests can leak into other tests.

In the example, `SeatHold` is an immutable record, so `assertEquals` is more appropriate than `assertSame`. A real repository can construct a new instance with equivalent data while still honoring the contract.

**Small fake ≠ license to violate the contract.** It must be simple, yet everything it claims to implement must stay consistent with the port.

## 18. Ensuring Isolation: Create a Fresh Fake for Each Test

`@BeforeEach` in `SeatHoldServiceWithFakeTest`:

```java
@BeforeEach
void setUp() {
    repository = new InMemoryHoldRepository();
    service = new SeatHoldService(
        repository, inventory, publisher
    );
}
```

ensures state starts empty in every test. With `MockitoExtension`, mock fields are also initialized per test lifecycle.

**Do not do this:**

```java
static final InMemoryHoldRepository SHARED =
    new InMemoryHoldRepository();
```

and share it across all tests. If test A inserts `"REQ-7"` and test B also uses `"REQ-7"`, test B can enter the replay branch even though it meant to test first submission. Passing alone while failing in the suite is a classic symptom of state leak.

### Is Sharing One Fake Within the Same Test Valid?

**Yes**, if the test's goal is a sequential flow such as **insert then retry**. The fake holds state **within the scope of one test**, without spilling into another independent scenario.

That is the difference between **intentional state** within a scenario and **unintended state** across multiple tests.

## 19. Distinguishing a "Stateful Fake" from a "Stateful Mock"

A Mockito mock can also use `thenAnswer` to read a `Map`, so the boundary is not the word `Map`.

| Criterion | Mock + Stateful `Answer` | In-Memory Fake Class |
|---|---|---|
| Where behavior lives | Stubbing DSL inside the test | Methods of a class implementing the port |
| Visibility of intent | Test both describes scenario and implements storage | Test simply selects a simple implementation |
| Reuse across tests | Easy to copy/paste `Answer` logic | Can reuse same fake class, fresh instance per test |
| Unit testability of fake itself | Hard if logic sits in lambdas | Clear via fake contract tests |
| Invocation observation | Mockito records automatically | Fake does not auto-record interactions like Mockito |
| Best suited when | A short, single callback/response | Multiple calls requiring state transitions |
| Risk | Stubbing coupled to call counts and implementation | Contract drift or over-engineering |

**Recommendation:** you do not have to eliminate every `Answer`. Switch to a fake when storage behavior is substantial enough to deserve **a name, invariants, and its own checks**.

## 20. Why `reset` and `lenient` Are Not Solutions for Stateful Mocks

A test encountering stubbing or verification errors might try:

```java
reset(repository);
```

After reset, Mockito clears stubbings and interaction history on the mock. However, the external `Map` referenced by `thenAnswer` **is not automatically rolled back**. The test can end up in a confusing state: the external fake state still holds data while the mock no longer has its map-reading/writing logic.

Similarly, `lenient()` or lowering strictness can silence warnings about unused stubs, yet **it does not turn a `thenReturn` chain into a stateful repository**.

If a test needs a stateful repository, express state with a fake. If a test simply has an unused stub on one branch, **remove the unused stub** rather than changing strictness for the whole suite.

**Never use reset as "fake state transition".** State changes must come from meaningful port operations, such as `repository.insert(hold)`.

## 21. Call Ordering: When Is `InOrder` Needed?

An interaction test might write:

```java
InOrder order = inOrder(inventory, publisher);
order.verify(inventory).allocate("EVENT-A", 2);
order.verify(publisher).published(expected);
```

If the business rule requires "must allocate before publishing", checking ordering across **two side-effect ports** can make sense.

But suppose the test author tries to enforce repository access order too:

```java
// Does not work with InMemoryHoldRepository as a real fake,
// because Mockito InOrder only verifies Mockito mocks:
// order.verify(repository).findByRequestId("REQ-7");
// order.verify(repository).insert(expected);
```

That is a different test design: beyond side-effect ordering, it also couples to the ordering of **internal repository methods**. If it is not a contract needing protection, drop it to make tests more resilient.

In the example where the fake repository is not a Mockito mock, you **cannot pass it to `inOrder(...)` like a mock** and expect Mockito to record invocations. That is an intentional benefit: fakes encourage checking **final state** rather than every storage access step.

If ordering between insert and publish is a critical contract, test it appropriately against the real design or an intentional observer—do not add a full call log to the fake just to simulate `InOrder`.

## 22. Testing Concurrency: A `HashMap` Fake Does Not Guarantee Parallel Idempotency

Two requests running on two threads can both observe:

```text
Thread A: findByRequestId("REQ-7") → empty
Thread B: findByRequestId("REQ-7") → empty
Thread A: inventory.allocate(...)
Thread B: inventory.allocate(...)
Thread A: repository.insert(...)
Thread B: repository.insert(...) // May fail with duplicate or race
```

Even if the fake `insert` uses `containsKey` then `put`, these two operations are not atomic on `HashMap` under contention. Even replacing `HashMap` with `ConcurrentHashMap` and `putIfAbsent`, **the whole "check → allocate → insert → publish" workflow is still not atomic**.

Therefore, sequential fake tests do not prove that:

- Two competing requests allocate only once.
- The SUT honors unique constraints in the real database.
- There are no races when the publisher runs concurrently.
- Operations roll back inside a transaction or after a process crash.

For concurrency requirements, proper design is needed: atomic insert/constraints, reservation tokens, transaction boundaries, outbox, `PENDING/COMPLETED` states, or out-of-process idempotency mechanisms. Test at the appropriate level with real synchronization primitives and infrastructure.

**Do not expand a fake into a transaction coordinator** just to make concurrency tests PASS. Doing so can hide production problems instead of exposing them.

## 23. Protecting Fake and Real Repository Contracts at the Right Level

A sound strategy has layers:

| Test Level | Real SUT Running | What Dependencies Are Replaced With | Evidence |
|---|---|---|---|
| **Business unit tests** | Real `SeatHoldService` | Fake `HoldRepository`; mock inventory/publisher | Sequential idempotency, validation, state, and side effects |
| **Fake contract tests** | Real `InMemoryHoldRepository` | No Mockito needed | Fake preserves minimal insert/find/duplicate semantics |
| **Repository integration tests** | Real DB adapter/repository | Test database with matching schema/constraints | Real persistence, unique keys, and semantics |
| **Workflow integration** | Real service/adapter with transaction/outbox config | Appropriate infrastructure components | Atomicity, retries, message delivery per contract |

If you share a contract suite across both the fake and the adapter, reuse only **checks that both can meaningfully satisfy**. Never force a fake to prove deadlock handling or durability across restarts.

Fakes only make unit tests fast and deterministic; they **do not eliminate the responsibility** to test the real repository implementation where needed.

## 24. When Should You Keep a Mock Instead of Creating a Fake?

If the SUT only needs a single read:

```java
when(repository.findByRequestId("REQ-7"))
    .thenReturn(Optional.of(
        new SeatHold("REQ-7", "EVENT-A", 2)
    ));
```

and the test only checks handling an existing record, a Mockito mock is a good choice. There is no need for a fake class just to return one value.

Similarly, if a test wants to verify the SUT **never calls** an email-sending port on invalid input, a mock and `verifyNoInteractions` is clearer than writing a fake publisher with its own history array.

Choose a fake when **an earlier operation changes the answer of a later operation**, not merely because you see a few `when(...)` lines in a test.

### Two-Question Rule

1. **Do I need to control responses/calls or verify evolving state?**
2. **If an SUT refactor changes the call count while preserving business behavior, should the test continue to PASS?**

If the answers are "evolving state" and "yes", a small fake can make the test easier to read and less fragile.

## 25. Migration Roadmap from Stateful Mock to Fake

You do not need to rewrite the whole test suite at once. You can migrate step by step:

1. **Find a representative test** with `thenAnswer`/`doAnswer` and a shared `Map`.
2. **Write down the port's actual contract**: find, insert, duplicates, null/empty values, and required errors.
3. **Extract a minimal implementation** into `InMemoryHoldRepository implements HoldRepository`.
4. **Do not blindly migrate verifications**: drop `verify(repository).find(...)` if read count/order is not part of the contract.
5. **Keep mocks for side effects**: publisher, HTTP client, external inventory.
6. **Keep the SUT real**; swap only the repository fixture, not business logic.
7. **Switch assertions to state and output**: `Optional.of(expected)`, `size()`, return values.
8. **Add small contract tests for the fake** when multiple tests reuse it.
9. **Check negative paths**: invalid input, same key with different payload, publisher failure.
10. **Try intentional mutations** to evaluate whether tests catch bugs or merely follow implementation.
11. **Test at the integration level** for unique constraints/transactions/outbox if the product requires those guarantees.
12. **Delete old stubbing, unnecessary resets, and leftover fixtures** once migration is complete.

Do not change public ports solely for test convenience. If tests need to observe state, prefer providing **test-only methods on the fake** such as `size()`, rather than adding `size()` to the production repository interface when business logic does not need it.

## 26. What to Avoid When Designing Reusable Fakes

**Avoid creating a "mini database" in tests:**

```java
// Too many responsibilities for seat-hold testing:
final class GiantFakeDatabase {
    // Transactions, locks, query language, indexes, retries,
    // background replication, pools, caches, schema migrations...
}
```

The more things a fake tries to simulate, the more subtly it can diverge from production. The test suite ends up maintaining **two large implementations**: one production, one simulated.

**Avoid static global state:**

```java
// Anti-pattern: data leaks across tests.
private static final Map<String, SeatHold> HOLDS =
    new HashMap<>();
```

**Avoid using object identity to prove persistence:**

```java
// Fragile if the contract only requires matching data:
assertSame(first, replay);
```

A real repository can deserialize a record into a different object. With immutable records, use `assertEquals(first, replay)` to verify semantic equality.

**Avoid letting the fake silently ignore critical errors:**

If the port specifies that `insert` must reject duplicates, the fake must also reject them. If the fake just overwrites via `holds.put(...)`, tests might PASS even when the SUT violates the contract by creating two records with the same request ID.

## 27. Diagnostic Table During Test Refactoring

| Symptom | Common Cause | Resolution |
|---|---|---|
| Test uses dozens of `doAnswer` lambdas and a `Map` | Test is implementing storage inside Mockito | Extract a small fake implementing the port |
| Test PASSES despite no insert | `thenReturn` chain fakes state independent of SUT | Fake whose state updates on `insert` |
| Test breaks when SUT reads one extra time | Stubbed by call count | Use a fake for write/read behavior |
| Fake leaks data between tests | Static/singleton `Map` or shared instance | Instantiate a fresh fake in `@BeforeEach` |
| Test verify fails despite correct state | Counting every internal read/write | Check outcome/state and contract-bound side effects |
| Fake and DB differ on duplicates | Inconsistent `insert` semantics | Define port contract, test both fake and adapter |
| Sequential test PASSES but parallel fails | Fake/SUT lack atomicity | Design concurrency explicitly, integration tests |
| Publisher fails yet fake retains record | No rollback/outbox in sample SUT | Do not call it transactional; design workflow properly |
| `reset(mock)` does not empty state | `Map` lives outside the Mockito mock | Create a fresh fake or test explicit delete if port has it |
| Too many counters inside fake | Turning fake into a mock verification engine | Keep minimal state, use Mockito for side effects |
| Test needs SQL/SDK DTO knowledge for business logic | Dependency boundary too wide | Separate port/adapter, fake at the port |
| Captor gets right payload yet retry duplicates | Captor only observes calls, holds no state | Use fake for replay and mock to count side effects |

## 28. Mutation Exercises: Do Tests Actually Catch Bugs?

### Mutation A — Remove `insert` from the SUT

```diff
  inventory.allocate(eventId, seats);
  SeatHold created = new SeatHold(requestId, eventId, seats);
- repository.insert(created);
  publisher.published(created);
  return created;
```

`firstSubmissionAndReplayKeepOneHold` must FAIL: the fake stores nothing, `repository.size() == 0`, and the second call allocates/publishes again.

A test that only asserts the first call returns the right `SeatHold` can miss this bug.

### Mutation B — Remove Payload Check on Replay

```diff
- if (!existing.eventId().equals(eventId)
-         || existing.seats() != seats) {
-     throw new IllegalArgumentException(
-         "Request ID conflicts with existing hold"
-     );
- }
  return existing;
```

`sameRequestIdWithDifferentPayloadIsRejected` must FAIL because conflicting requests are no longer rejected. This is a clear business bug.

### Mutation C — Publish Even on Replay

```diff
  if (previous.isPresent()) {
      SeatHold existing = previous.get();
      // ... payload check ...
+     publisher.published(existing);
      return existing;
  }
```

The replay test must FAIL at `verify(publisher, times(1)).published(expected)`: the repeated call creates a duplicate side effect. The fake might still have `size() == 1`, which is why **both state assertions and side-effect verification** are needed.

### Mutation D — Replace One Read with Two Reads

Suppose an SUT refactor adds a second `repository.findByRequestId(requestId)` for logging or an internal check without changing the outcome. A stateful fake test **can continue to PASS**; a test using `thenReturn(empty, existing)` risks FAILING because the second read gets the "already exists" value before insert.

When adding logging or readbacks like this, evaluate whether it is genuinely valid, safe, and free of side-effect changes. This illustrates **test resilience to refactoring**, not advice to query the DB multiple times unnecessarily.

### Mutation E — Fake Overwrites Duplicates

```diff
- if (holds.containsKey(hold.requestId())) {
-     throw new IllegalStateException("Duplicate request ID");
- }
  holds.put(hold.requestId(), hold);
```

The contract test `duplicateInsertDoesNotOverwriteExistingHold` must FAIL. That protects **the fake's behavior against the port contract**, not just the SUT tests.

**After each mutation, restore the correct code.** Do not leave intentionally failing tests in the regular suite.

## 29. Review Checklist Before Completing a Test Refactor

1. **Define the business contract**: replay with same key/payload, conflicts, and which side effects must not repeat.
2. **Keep the SUT real**: never mock `SeatHoldService` to return expected results itself.
3. **Make port semantics clear**: `findByRequestId` and `insert` differ from upsert; duplicate behavior must be defined.
4. **Extract a small fake for state**, without copying a database/SDK or transaction manager.
5. **Use Mockito for external side effects**, such as inventory/publisher; verify counts that hold business value.
6. **Remove ordered stubbing** when call order is not what is being tested.
7. **Do not use `reset` as state transition**, and do not call `lenient` merely to silence fixture errors.
8. **Create a fresh fake per test**, keeping state only within multi-step scenarios.
9. **Use real records/value objects**, asserting equality by content rather than identity.
10. **Test missing/conflicting/different IDs and validation**, not just the happy path.
11. **Test reused fakes separately**, at least for insert/find and duplicate semantics.
12. **Do not over-verify the repository**: when outputs/state already protect behavior, do not lock down exact read counts.
13. **Do not infer transactions/concurrency** from a `HashMap` fake or Mockito mock.
14. **Add integration tests in the right place** for DB unique constraints, rollback, and broker/outbox.
15. **Try mutations**: tests must FAIL when insert is missing, publish repeats, or conflict checks are dropped.
16. **Check refactoring resilience**: changing implementation while preserving the contract should keep tests PASSING.

## 30. Self-Check Questions

**Question 1.** Why does `when(repository.find(...)).thenReturn(empty, existing)` not necessarily simulate a stateful repository?

**Answer:** Because it replies by **call count**, not based on whether an `insert` actually happened. One extra read can cause the test to receive data at the wrong time.

**Question 2.** When should `thenAnswer/doAnswer` be migrated to a fake?

**Answer:** When multiple expectations share state, calls need to write then read, and tests are re-implementing dependency behavior across lambdas. If only a small callback is needed, `Answer` can still fit.

**Question 3.** Why is a Mockito mock still needed for `HoldPublisher` when the repository already uses a fake?

**Answer:** The fake repository lets you observe **storage state**, while the mock publisher checks **side effects**: publishing the exact payload and not repeating on retries.

**Question 4.** Should you check `assertSame(first, replay)` or `assertEquals(first, replay)`?

**Answer:** Usually `assertEquals`, because the contract is **matching data**, not the same Java instance. A real repository may construct a different instance when reading back.

**Question 5.** Why should the fake's `insert` reject duplicates instead of always calling `put`?

**Answer:** Because the port specifies insert-only by request ID. The fake must maintain those minimal semantics so it does not mask duplicate-write or overwrite bugs.

**Question 6.** Is `verify(repository).findByRequestId(...)` required in every test using a fake?

**Answer:** No. A fake is not a Mockito mock; what matters more is **output/state**. Verify calls only when the call itself belongs to the contract, using an appropriate observer if truly needed.

**Question 7.** Does a `HashMap` fake prove concurrent requests allocate only once?

**Answer:** No. `HashMap` is not thread-safe, and the check/allocate/insert/publish sequence is not atomic. Concurrency/transaction design and testing must happen at the appropriate level.

**Question 8.** What does a test where the publisher throws yet the fake retains the record prove?

**Answer:** It proves **the fake's in-memory state preserves the insert** under the sample SUT's execution order. It does not prove whether the production DB commits or rolls back; real transaction behavior needs integration tests.

**Question 9.** Why shouldn't you add dozens of counters and call logs to a fake?

**Answer:** Because the fake turns into a complex verification engine, pulling tests back toward testing implementation details. Keep minimal state in the fake and use Mockito for side-effect interactions.

**Question 10.** Does `reset(repositoryMock)` clear the external `Map` used by `doAnswer`?

**Answer:** No. It only resets stubbing/invocations on the Mockito mock; the separate `Map` persists, easily leaving the fixture inconsistent. Creating a fresh fake per test is clearer.

**Question 11.** When a refactor adds one more repository read without changing the outcome, which kind of test tends to be more resilient?

**Answer:** Tests grounded in **fake state and outcome contracts** are typically more resilient than tests using ordered `thenReturn` and verifying every read, provided the refactor truly preserves behavior.

**Question 12.** What is the ultimate goal of replacing a stateful mock with a small fake?

**Answer:** To make **stateful test-double behavior transparent**, focusing tests on real SUT logic and contract-bound side effects—not to replace every mock with a fake or eliminate Mockito from the project.

### Takeaways

- When `thenAnswer/doAnswer`, `Map`, counters, and `reset` complicate fixtures, consider **extracting a small in-memory fake** implementing the port.
- **Mocks for interactions; fakes for state; stubs for simple responses; spies when call-through is genuinely needed** — choose based on the question the test must answer.
- A good fake maintains **minimal contracts**, such as `findByRequestId` and `insert` with unique keys, without simulating an entire database.
- Quality replay tests **assert state, outputs, and critical side effects**, not just how many times the SUT read from the repository.
- **Create a fresh fake per test**, avoiding state leaks across scenarios; never use `reset` to fake persistence.
- **Fakes do not prove transactions, thread safety, or external delivery**; those guarantees require corresponding design and integration tests.
- Test refactoring succeeds when **tests catch real business bugs without breaking under valid internal refactoring**.
