# Testing a Service with a Repository and Data Mapper

## 1. The Problem: A Service That Both Queries Data and Converts Models

In a Java application, a business service typically coordinates at least two types of dependencies:

- **Repository** reads or writes persistence objects, such as `OrderEntity`.
- **Mapper** converts between input objects, entities, and output data, such as `CreateOrderCommand` → `OrderEntity` → `OrderView`.

For example, when creating an order, the service validates the input, asks the mapper to create an entity without an ID, requests the repository to save the entity, and then uses the **saved entity** to build the returned data. For the read flow, the service looks up the entity by ID, handles the not-found case, and maps the found entity into a DTO.

~~~text
                       OrderService (real object)
                                |
             +------------------+--------------------+
             |                                       |
             v                                       v
   OrderRepository (mock/fake)              OrderMapper (mock/real)
       find / save entity                    convert command/entity/DTO
             |                                       |
             +------------------+--------------------+
                                |
                       Business result
~~~

The issue is that **a test that merely sees Mockito verification pass does not necessarily prove the service is correct**. If all dependencies are mocked and stubbed responses are overly broad, the test might miss passing the wrong entity, mapping the object **before instead of after saving**, or missing the branch when the repository returns empty.

In the **Business Logic Testing** chapter, this lesson guides you through designing meaningful unit tests for a service that depends on a repository and a mapper using **JUnit Jupiter** and **Mockito**: stub only what is needed, assert output data, verify only important business interactions, use `ArgumentCaptor` when you need to inspect the actual entity passed to the repository, and distinguish testing the service from testing the mapper itself.

## 2. Defining the Contract Before Creating Mocks

Suppose the service provides two operations:

**Looking up an order (`getById`):**

1. Non-positive ID → throws `IllegalArgumentException`; does not query the repository.
2. Repository returns `Optional.empty()` → throws `OrderNotFoundException`; does not call the mapper.
3. Repository finds an entity → mapper converts **that exact entity** into an `OrderView`; returns the view to the caller.

**Creating an order (`create`):**

1. Command missing customer ID, blank ID, or non-positive total → throws `IllegalArgumentException`; does not call mapper/repository.
2. Valid data → mapper creates a new entity with an initial status.
3. Repository saves the entity and returns the **saved entity**, containing the ID assigned by the storage system.
4. Mapper maps the **saved entity**, not the initial entity, into an `OrderView`.
5. Returns a view accurately reflecting the saved result.

This is a concrete contract for writing tests, not a rigid rule imposed on every application. In a real system, a repository might assign an ID by mutating the old object, returning a different object, or involving complex transactions; adjust your tests according to your project's contract.

| What to prove | Preferred assertion type | Dependency to control |
| --- | --- | --- |
| Invalid ID is rejected before I/O | `assertThrows` and `verifyNoInteractions` | No stubbing needed. |
| Order not found → right exception | `assertThrows(OrderNotFoundException.class, ...)` | Repository returns `Optional.empty()`. |
| Order retrieved successfully → right view | `assertEquals(expectedView, actualView)` | Repository returns entity, mapper returns corresponding view. |
| Order creation → repository receives right new entity | `ArgumentCaptor<OrderEntity>` when needed | Stub mapper to create entity and repository to return saved entity. |
| Returned view contains saved ID | `assertEquals(expectedView, actualView)` | Mapper must receive **saved entity**. |
| Mapping failure before save → repository not called | `assertThrows` + `verifyNoInteractions(repository)` | Mapper simulates an exception. |
| Field mapping algorithm is actually correct | Assertions on the **real mapper**, not a mock | Use the real mapper implementation in a separate test. |

**Principle:** service tests should verify **orchestration rules and observable outcomes**. Mapper tests should verify **data conversion rules**. You can combine both layers in a suitable test, but you should not let a mock of the mapper prove itself.

## 3. Assigning Roles to Test Doubles

With `OrderService` as the unit under test:

- `OrderRepository` is usually a **mock**: unit tests do not test SQL, JPA, or a real database. We configure `findById` and `save` to return the needed data.
- `OrderMapper` can be a **mock** when you want to isolate the service's orchestration algorithm alone, or a **real implementation** when mapping is pure and you want to verify data flowing through both layers.
- `OrderService` must be the **real object**: tests do not mock `getById` or `create` themselves.

Choosing appropriately depending on the goal:

| Test double | When to use | Risks to control |
| --- | --- | --- |
| Repository mock | Simulate found/not found, save success/failure. | Does not prove SQL/JPA, transactions, or real DB generated IDs. |
| Mapper mock | Only need to verify the service calls the mapper with the right data. | If stub returns a wrong view and assertion uses that same pre-built view, real mapping bugs can slip through. |
| Real mapper | Pure mapping, easy to instantiate, want to check field values end-to-end in memory. | Service tests also depend on mapping logic; a mapper bug can fail multiple tests. |
| In-memory fake repository | Need multiple stateful operations and consistent data across multiple reads/writes. | Fake must adhere to real storage contract; does not prove DB behavior itself. |
| Spy on an implementation | Only when truly needed to keep part of real logic and replace another part. | Unstubbed methods might run I/O or mutate state. |

**Do not default to mocking every dependency.** If a mapper is just pure field conversion, using the real mapper in some tests helps catch bugs that a mocked mapper cannot detect.

## 4. Complete JUnit 5 and Mockito Example

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. With Maven and a test runner supporting JUnit Platform, illustrative test dependencies are:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

This is a pinned illustrative set of versions, **not claiming to be the latest versions**. The project needs Maven Surefire or Gradle configured compatibly with JUnit Jupiter. The code below does not depend on Spring, JPA, or external mapping libraries.

Create `src/test/java/demo/OrderServiceRepositoryMapperTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderServiceRepositoryMapperTest {

    enum Status {
        NEW, PAID
    }

    record CreateOrderCommand(String customerId, long totalCents) {}

    record OrderEntity(
        long id, String customerId, long totalCents, Status status) {}

    record OrderView(
        long id, String customerId, long totalCents, String status) {}

    interface OrderRepository {
        Optional<OrderEntity> findById(long id);
        OrderEntity save(OrderEntity entity);
    }

    interface OrderMapper {
        OrderEntity toNewEntity(CreateOrderCommand command);
        OrderView toView(OrderEntity entity);
    }

    static final class DefaultOrderMapper implements OrderMapper {
        @Override
        public OrderEntity toNewEntity(CreateOrderCommand command) {
            return new OrderEntity(
                0L, command.customerId(), command.totalCents(),
                Status.NEW);
        }

        @Override
        public OrderView toView(OrderEntity entity) {
            return new OrderView(
                entity.id(), entity.customerId(),
                entity.totalCents(), entity.status().name());
        }
    }

    static final class OrderNotFoundException
            extends RuntimeException {
        OrderNotFoundException(long id) {
            super("Order not found: " + id);
        }
    }

    // This is the real object under test.
    static final class OrderService {
        private final OrderRepository repository;
        private final OrderMapper mapper;

        OrderService(OrderRepository repository, OrderMapper mapper) {
            this.repository = repository;
            this.mapper = mapper;
        }

        OrderView getById(long id) {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Order ID must be positive");
            }

            OrderEntity entity = repository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

            return mapper.toView(entity);
        }

        OrderView create(CreateOrderCommand command) {
            if (command == null
                    || command.customerId() == null
                    || command.customerId().isBlank()
                    || command.totalCents() <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order creation data");
            }

            OrderEntity newEntity = mapper.toNewEntity(command);
            OrderEntity savedEntity = repository.save(newEntity);

            // Use the entity AFTER saving, not newEntity.
            return mapper.toView(savedEntity);
        }
    }

    @Mock
    OrderRepository repository;

    @Mock
    OrderMapper mapper;

    OrderService service;

    @BeforeEach
    void setUp() {
        // Only create the service; do not add shared stubs for all branches.
        service = new OrderService(repository, mapper);
    }

    @Test
    void findsExistingOrderAndMapsTheLoadedEntity() {
        OrderEntity found =
            new OrderEntity(31L, "CUSTOMER-1", 125_000L, Status.PAID);
        OrderView expected =
            new OrderView(31L, "CUSTOMER-1", 125_000L, "PAID");

        when(repository.findById(31L))
            .thenReturn(Optional.of(found));
        when(mapper.toView(found)).thenReturn(expected);

        OrderView actual = service.getById(31L);

        assertEquals(expected, actual);
        verify(repository).findById(31L);
        verify(mapper).toView(found);
    }

    @Test
    void missingOrderDoesNotReachMapper() {
        when(repository.findById(404L))
            .thenReturn(Optional.empty());

        OrderNotFoundException error = assertThrows(
            OrderNotFoundException.class,
            () -> service.getById(404L));

        assertEquals("Order not found: 404",
                     error.getMessage());
        verify(repository).findById(404L);
        verifyNoInteractions(mapper);
    }

    @Test
    void invalidIdDoesNotCallAnyDependency() {
        assertThrows(IllegalArgumentException.class,
            () -> service.getById(0L));

        verifyNoInteractions(repository, mapper);
    }

    @Test
    void createPersistsMappedEntityAndMapsSavedEntity() {
        CreateOrderCommand command =
            new CreateOrderCommand("CUSTOMER-2", 240_000L);
        OrderEntity transientEntity =
            new OrderEntity(0L, "CUSTOMER-2", 240_000L, Status.NEW);
        OrderEntity savedEntity =
            new OrderEntity(52L, "CUSTOMER-2", 240_000L, Status.NEW);
        OrderView expected =
            new OrderView(52L, "CUSTOMER-2", 240_000L, "NEW");

        when(mapper.toNewEntity(command))
            .thenReturn(transientEntity);
        when(repository.save(transientEntity))
            .thenReturn(savedEntity);
        when(mapper.toView(savedEntity))
            .thenReturn(expected);

        OrderView actual = service.create(command);

        assertEquals(expected, actual);
        assertEquals(52L, actual.id()); // ID assigned by repository.

        ArgumentCaptor<OrderEntity> captured =
            ArgumentCaptor.forClass(OrderEntity.class);

        verify(repository).save(captured.capture());
        assertEquals(transientEntity, captured.getValue());

        verify(mapper).toNewEntity(command);
        verify(mapper).toView(savedEntity);
    }

    @Test
    void blankCustomerIsRejectedBeforeMappingAndSaving() {
        assertThrows(IllegalArgumentException.class,
            () -> service.create(
                new CreateOrderCommand("  ", 50_000L)));

        verifyNoInteractions(mapper, repository);
    }

    @Test
    void nonPositiveTotalIsRejectedBeforeMappingAndSaving() {
        assertThrows(IllegalArgumentException.class,
            () -> service.create(
                new CreateOrderCommand("CUSTOMER-3", 0L)));

        verifyNoInteractions(mapper, repository);
    }

    @Test
    void mapperFailureDoesNotSaveOrder() {
        CreateOrderCommand command =
            new CreateOrderCommand("CUSTOMER-4", 75_000L);

        when(mapper.toNewEntity(command))
            .thenThrow(new IllegalStateException("Mapping failed"));

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.create(command));

        assertEquals("Mapping failed", error.getMessage());
        verifyNoInteractions(repository);
    }

    @Test
    void realMapperConvertsFieldsByItsOwnRules() {
        // DO NOT use @Mock mapper: test the real implementation.
        OrderMapper realMapper = new DefaultOrderMapper();
        CreateOrderCommand command =
            new CreateOrderCommand("CUSTOMER-5", 88_000L);

        OrderEntity mapped = realMapper.toNewEntity(command);

        assertEquals(
            new OrderEntity(0L, "CUSTOMER-5", 88_000L, Status.NEW),
            mapped);

        OrderView view = realMapper.toView(
            new OrderEntity(
                99L, "CUSTOMER-5", 88_000L, Status.PAID));

        assertEquals(
            new OrderView(99L, "CUSTOMER-5", 88_000L, "PAID"),
            view);
    }

    @Test
    void serviceCanUseRealMapperAndMockedRepository() {
        // Small in-memory collaboration test: real mapper,
        // yet still does not touch the database.
        OrderService withRealMapper =
            new OrderService(repository, new DefaultOrderMapper());

        when(repository.save(any(OrderEntity.class)))
            .thenAnswer(invocation -> {
                OrderEntity unsaved = invocation.getArgument(
                    0, OrderEntity.class);
                return new OrderEntity(
                    77L, unsaved.customerId(),
                    unsaved.totalCents(), unsaved.status());
            });

        OrderView result = withRealMapper.create(
            new CreateOrderCommand("CUSTOMER-6", 60_000L));

        assertEquals(
            new OrderView(77L, "CUSTOMER-6", 60_000L, "NEW"),
            result);

        ArgumentCaptor<OrderEntity> captured =
            ArgumentCaptor.forClass(OrderEntity.class);
        verify(repository).save(captured.capture());

        assertEquals(
            new OrderEntity(0L, "CUSTOMER-6", 60_000L, Status.NEW),
            captured.getValue());
    }
}
~~~

The example consists of **nine independent tests**: lookup success/not found/invalid ID; create success/invalid customer/invalid total/mapper error; real mapper; and service with real mapper and mocked repository. `MockitoExtension` initializes fresh mocks for each test; `@BeforeEach` only constructs the service, avoiding unnecessary stubbing.

In a Maven project with Surefire supporting JUnit Jupiter, you can run:

~~~powershell
mvn -Dtest=OrderServiceRepositoryMapperTest test
~~~

The **expected** result with the sample code is `9 tests, 0 failures, 0 errors`. This is not a claim that an actual build was run while writing the article.

## 5. Reading the Lookup Flow: Repository First, Mapper Second

The test `findsExistingOrderAndMapsTheLoadedEntity` demonstrates the *Arrange – Act – Assert* pattern:

~~~java
OrderEntity found =
    new OrderEntity(31L, "CUSTOMER-1", 125_000L, Status.PAID);
OrderView expected =
    new OrderView(31L, "CUSTOMER-1", 125_000L, "PAID");

when(repository.findById(31L)).thenReturn(Optional.of(found));
when(mapper.toView(found)).thenReturn(expected);

OrderView actual = service.getById(31L);

assertEquals(expected, actual);
verify(mapper).toView(found);
~~~

Two stubbings are actually used:

1. The service calls `repository.findById(31L)` and receives the staged entity.
2. The service calls `mapper.toView(found)` and receives the staged view.

`assertEquals(expected, actual)` checks the outcome observed by the caller. `verify(mapper).toView(found)` is useful in this example because the contract requires the mapper to receive **the found entity**. However, you should not automatically verify every getter or internal helper inside the mapper.

### When the repository returns empty

In the not-found branch:

~~~java
when(repository.findById(404L))
    .thenReturn(Optional.empty());

assertThrows(OrderNotFoundException.class,
    () -> service.getById(404L));

verifyNoInteractions(mapper);
~~~

The service must stop before the mapping step. **Do not stub the mapper "just in case"** because this branch does not use it. If `MockitoExtension` enforces strict stubbing, an unused stub can cause an `UnnecessaryStubbingException` even when `assertThrows` passes.

### When the input ID is invalid

There is no reason to call the repository only to discover later that ID `0` is invalid. Therefore:

~~~java
assertThrows(IllegalArgumentException.class,
    () -> service.getById(0L));
verifyNoInteractions(repository, mapper);
~~~

This is an interaction that **must not occur**, and verifying no interactions genuinely protects the validation contract. Not every test needs `verifyNoInteractions`; use it only when **validation before I/O** is a requirement to protect.

## 6. Creation Flow: Why Must the Saved Entity Be Mapped?

The most important part of the `create` flow:

~~~java
OrderEntity newEntity = mapper.toNewEntity(command);
OrderEntity savedEntity = repository.save(newEntity);
return mapper.toView(savedEntity);
~~~

We intentionally use **two distinct entities** in the test:

| Object | ID | Meaning |
| --- | ---: | --- |
| `transientEntity` | `0` | Created by the mapper from the command, no persistence ID yet. |
| `savedEntity` | `52` | Returned by the repository after saving, with an actual ID assigned. |
| `expected OrderView` | `52` | Data the client must receive, reflecting the saved result. |

If the service mistakenly wrote:

~~~java
// BUG under the example's contract:
OrderEntity newEntity = mapper.toNewEntity(command);
repository.save(newEntity);
return mapper.toView(newEntity);
~~~

then the test `createPersistsMappedEntityAndMapsSavedEntity` will **not use the stub `mapper.toView(savedEntity)`**, and the mapper result may be `null`. `assertEquals(expected, actual)` fails, and strict stubbing can also detect the unused configuration. Crucially, the test models the ID difference between before and after saving.

**Do not simply stub** `mapper.toView(any(OrderEntity.class))` to return a fixed DTO in all cases. That can allow the test to stay green even if the service passes the **unsaved entity** or a different entity to the mapper. Match the specific `savedEntity` in scenarios where using the right object matters.

### `record` and value-based equality

The example uses Java `record` types for command, entity, and view. A `record` generates `equals(...)` based on its component fields, enabling Mockito stubbing:

~~~java
when(repository.save(transientEntity)).thenReturn(savedEntity);
~~~

to match an instance with **equal field values**, without requiring the exact same reference. In projects using standard JPA entities, `equals/hashCode` may differ or be tied to identity; in that case, stubbing should reflect the project's contract, such as explicit argument matchers or an `Answer` inspecting the argument.

## 7. Using `ArgumentCaptor` When You Need to Inspect the Saved Entity

In the order creation test, `ArgumentCaptor<OrderEntity>` retrieves the **actual argument the service passed to the repository**:

~~~java
ArgumentCaptor<OrderEntity> captured =
    ArgumentCaptor.forClass(OrderEntity.class);

verify(repository).save(captured.capture());

OrderEntity actualSavedArgument = captured.getValue();
assertEquals("CUSTOMER-2", actualSavedArgument.customerId());
assertEquals(240_000L, actualSavedArgument.totalCents());
assertEquals(Status.NEW, actualSavedArgument.status());
~~~

`capture()` does not create an entity and does not invoke `save(...)`. It merely captures the argument from the **call that occurred** during the Act step. Only read `getValue()` after verification succeeds.

**When is a captor valuable?**

- You need to inspect multiple fields of the saved entity rather than comparing a single simple value.
- The service builds or transforms a complex object before saving.
- Important fields lack an appropriate `equals(...)` for direct comparison.

**When is it unnecessary?** If you only want to know that `save(expectedEntity)` was called once and the entity has a clear `equals(...)`, the following is shorter:

~~~java
verify(repository).save(transientEntity);
~~~

Do not use a captor just to count getters or inspect every implementation step. The goal is to verify **data crossing the persistence boundary**.

### A flexible stubbing form using `thenAnswer`

If the repository is modeled by the rule "accept a new entity, assign an ID, and return the saved copy," instead of returning only a fixed entity, you can write:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(invocation -> {
        OrderEntity input = invocation.getArgument(
            0, OrderEntity.class);
        return new OrderEntity(
            77L, input.customerId(),
            input.totalCents(), input.status());
    });
~~~

This `Answer` simulates **part of the post-save return contract** and supports testing with a real mapper. However, do not stuff entire database logic, constraints, and transactions into `thenAnswer`; when simulated state becomes complex, a clearly designed fake repository may be better.

## 8. Why Mocking the Mapper Does Not Prove Mapping Logic

Consider this snippet:

~~~java
when(mapper.toView(found)).thenReturn(expected);
assertEquals(expected, service.getById(31L));
~~~

The test above proves **the service passes data to the mapper and uses the result the mapper returns**. It **does not** execute the implementation converting `Status.PAID` to `"PAID"`, does not catch a mapper omitting the `totalCents` field, and does not prove that a real library's mapping annotations are configured correctly.

Therefore, distinguish at least two testing layers:

| Goal | How to test |
| --- | --- |
| Does the service look up the right entity and call the mapper? | Service unit test with mocked repository and mocked mapper. |
| Does the mapper convert every field and default value correctly? | Unit test the **real mapper implementation** with plain data. |
| Does the service work with the real mapper and a fake/mock repository? | Small collaboration test with real mapper + mocked/fake repository. |
| Are JPA mappings, SQL, lazy loading, or transactions correct? | Integration test with real persistence and a test environment. |

### Testing the real mapper

In the sample code:

~~~java
OrderMapper realMapper = new DefaultOrderMapper();

OrderEntity entity = realMapper.toNewEntity(
    new CreateOrderCommand("CUSTOMER-5", 88_000L));

assertEquals(0L, entity.id());
assertEquals(Status.NEW, entity.status());
assertEquals("CUSTOMER-5", entity.customerId());
~~~

Here there is no mocked mapper; the assertions genuinely test `DefaultOrderMapper`'s mapping rules.

If the application uses **MapStruct**, the mapper may be generated at build time. Test the **generated implementation or real mapper bean** according to how the project configures it, rather than stubbing the `OrderMapper` interface and concluding mapping annotations are right. For mappers requiring collaborators or injection, construct/initialize the mapper appropriately instead of assuming every mapper has a no-arg constructor.

### Combining a real mapper and a mocked repository

The test `serviceCanUseRealMapperAndMockedRepository` passes `new DefaultOrderMapper()` into the service, while `repository.save(...)` remains stubbed with `thenAnswer`. The result:

- Does not touch the database.
- Executes mapping logic from command → entity and saved entity → view.
- Can assert the saved ID, total, customer, and status on the output data.

This is an **in-memory collaboration test** with a broader scope than a service test isolating the mapper, yet still not a real persistence integration test. Choose the test type based on your goal rather than trying to call every test with mocks a "perfect" unit test.

## 9. Mistakes That Cause False Passes or Brittle Tests

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Mocking `OrderService` too and stubbing `getById` | Does not test service logic; only checks that Mockito returns fabricated data. | Instantiate the real service with mocked repository/mapper or real mapper. |
| Only asserting the view returned by a mocked mapper | Does not check real mapping; can miss field bugs. | Add real mapper tests and/or small collaboration tests. |
| Using `any()` for every mapper/repository argument | Can mask passing the wrong entity or wrong ID. | Use specific objects, `eq(...)`, `argThat(...)`, or a captor when needed. |
| Returning the same object from `save(...)` and mapping a view without an ID | Fails to catch the bug where the service maps the entity before saving. | Have the repository return a saved entity with a different ID; assert output ID. |
| Stubbing repository and mapper in `@BeforeEach` for every test | Validation branches do not use stubs; strict stubbing may throw errors. | Place stubs close to the test that needs them. |
| Repository returns `Optional.empty()` yet mapper is still stubbed | Redundant stub; harder-to-read test. | Only stub find; assert no mapper calls. |
| Verifying `toString`, getters, or internal helper order | Tests break during refactoring even when the contract is unchanged. | Assert outcomes and interactions at meaningful boundaries. |
| Spying a mapper that may cause uncontrolled side effects | Real code may run during setup or in unstubbed branches. | Prefer a pure real mapper or an explicit mock; spy only with good reason. |
| Assuming `save(...)` always returns the same reference | Test diverges from real repository semantics, especially with post-save ID generation. | Simulate the project's actual save semantics. |
| Testing a service with a mocked repository and claiming JPA works | SQL, mappings, and transactions do not actually run. | Separate persistence verification into integration tests. |

### Strict stubbing and argument mismatch errors

When using `MockitoExtension`, declaring a stubbing that the service never uses can trigger `UnnecessaryStubbingException`; a call with different arguments can in some cases trigger `PotentialStubbingProblem`. Do not rush to switch everything to `lenient()` or `any()`.

For example, if a test stubs:

~~~java
when(repository.findById(31L)).thenReturn(Optional.of(found));
~~~

but the service actually calls `findById(32L)`, check whether **the test passed the wrong ID**, **the service has a bug**, or **the stubbing used the wrong value**. Broad matchers should only be used when the specific ID truly does not belong to the scenario's contract.

You do not need to add `verifyNoMoreInteractions(repository, mapper)` to every test. A valid implementation change might introduce an unimportant extra call and make the test brittle. Selective verification keeps business intent clearer.

## 10. Organizing Tests by Scenario Rather Than by Mock Method

A good test suite reads like a specification:

| Context | Behavior to protect | Minimal stubbing |
| --- | --- | --- |
| Invalid lookup ID | Stop before querying data. | None. |
| Order does not exist | Throw `OrderNotFoundException`, do not map. | `repository.findById(id) = Optional.empty()`. |
| Order exists | Return the right view. | Repository returns entity; mapper returns view if isolating mapper. |
| Create order with invalid data | Do not create entity, do not save. | None. |
| Create valid order | Save right entity, return view from saved entity. | Mapper creates entity; repository returns saved entity; mapper converts saved entity. |
| Mapper fails before save | Do not send invalid entity to repository. | Mapper throws exception. |

You can use `@Nested` to group scenarios like **"When looking up an order"** and **"When creating an order"**, though deep nesting is unnecessary if tests are already concise. A `@BeforeEach` that only instantiates the service is usually more stable than setting up many shared stubs.

Name tests after user- or business-observable outcomes, such as `missingOrderDoesNotReachMapper` or `createPersistsMappedEntityAndMapsSavedEntity`. Avoid tool-centric names like `testMockitoCaptorWorks`, which obscure the real contract.

## 11. Checklist for Writing Tests for Services with Repositories and Mappers

1. **Is the real service running?** Only mock repositories/mappers or collaborators with a clear reason.
2. **Does each dependency have the right role?** Repository simulates persistence; mapper simulates or executes conversion rules.
3. **Is the `Optional.empty()` case simulated?** The service must not map nonexistent data.
4. **Is validation before dependency access checked?** Do not call the repository on invalid data if that is the contract.
5. **For `save`, does the test distinguish before-save and after-save entities?** Especially DB-assigned IDs or changed state.
6. **Do assertions inspect the returned data?** Do not rely solely on verifying call counts.
7. **Does the captor genuinely help inspect data sent to the repository?** If not, checking a concrete object may be cleaner.
8. **Who tests the real mapper?** Do not use a mocked mapper to prove mapping annotations or conversion algorithms.
9. **Are there redundant stubbings?** Do not create stubs in setup if a test branch does not use them.
10. **Are there separate persistence tests?** Mocked repositories do not verify the database or transactions.

## 12. Practice Exercises

Perform each experiment independently on `OrderServiceRepositoryMapperTest`:

1. **Detect a map-before-save bug:** temporarily modify `OrderService.create` to return `mapper.toView(newEntity)` instead of `mapper.toView(savedEntity)`. Run the successful creation scenario and explain why the result mismatches or the stub goes unused. Restore after observing.
2. **Check invalid inputs:** add tests for `create(null)` and a `null` customer ID. Verify neither mapper nor repository is called; no stubbing is needed.
3. **Change repository result:** change `repository.findById(31L)` to return `Optional.empty()` in the lookup test. Update the expectation to `OrderNotFoundException` and explain why `toView` is not called.
4. **Try captor:** in the creation test, use `ArgumentCaptor` to verify the initial ID equals `0`, customer ID, total, and `NEW` status; then compare with `verify(repository).save(transientEntity)`.
5. **Evaluate mapper mock:** change `when(mapper.toView(savedEntity))` to an overly broad stubbing `when(mapper.toView(any(OrderEntity.class)))`. Reason about which bug could be masked; restore matching the specific saved entity.
6. **Separate mapper test:** alter `DefaultOrderMapper.toView` to drop the total field in an experiment branch and observe the real mapper test fail. Why wouldn't a service test with a mocked mapper catch this bug?
7. **Try a fake repository:** write an in-memory implementation storing entities and assigning IDs via a simple rule. Run the service with the fake repository + real mapper, then compare with the test using Mockito's `thenAnswer`. Explain the limitations of the fake compared to real JPA.
8. **Save failure:** configure `repository.save(transientEntity)` to throw an exception; verify the service does not build a view from an unsaved entity. Only verify interactions serving the failure contract.

**Completion criteria:** the learner can write unit tests for a service using both a repository and a mapper, stub read/save paths appropriately, assert not-found and validation errors, inspect saved entities with a captor when needed, and prove the final view is produced from the **entity returned after saving**.

**Remember:** when testing a service, a mocked repository isolates persistence, while a mocked mapper only isolates *mapping rules*—it does not prove the mapping is correct. Run the real service, use distinct data before and after `save`, assert observable outcomes, and verify only interactions that belong to the contract. Combine real mapper tests and persistence integration tests when needed to avoid green tests with broken business logic.
