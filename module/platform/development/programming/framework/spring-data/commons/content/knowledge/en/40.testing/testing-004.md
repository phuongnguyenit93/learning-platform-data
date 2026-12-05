# Testing CRUD Contracts, IDs, and Return Types

A repository can be injected successfully yet still save the wrong ID, read the wrong record, or cause the service layer to misinterpret an empty result. Contract testing confirms that the application and repository genuinely agree on inputs, results, and data state after each operation.

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, this lesson builds an approach to testing CRUD, identity, and repository return types. The focus is on shared Spring Data abstractions; anything depending on mapping, transactions, drivers, and stores must be stated as separate assumptions. Do not take one data store's behavior and turn it into a rule for all other stores.

## 1. What Does Contract Testing Verify?

An operation's contract consists of at least four parts:

1. Valid and invalid inputs.
2. The meaning of the return value, including when data is absent.
3. Storage state after the operation.
4. How failure is reported at the API boundary under test.

For example, testing `save` should not merely verify that the returned object is non-null. If the goal is to prove a customer was stored properly, obtain the ID from the saved result, read the data back, and compare meaningful properties.

```text
Create valid fixture
        |
        v
Call real repository
        |
        v
Observe API result
        |
        v
Read back across the appropriate persistence boundary
        |
        v
Compare ID, properties, and expected state
```

### 1.1. Mocks Do Not Prove the Store Contract

The following mock snippet merely prescribes an answer invented by the test author:

```java
when(repository.findById(id)).thenReturn(Optional.of(customer));
```

It is helpful when testing how a service handles `Optional`, but it does not prove ID mapping, query generation, generated IDs, or the save behavior of the real repository.

To integration-test a repository, use the implementation created by Spring Data and a suitable storage environment. An alternate database can be useful in some cases, but it does not automatically replicate every constraint, data type, or ID generation mechanism of the deployment environment.

## 2. Build a Matrix from the Interface in Use

Do not start with the question “how many methods need to be called?” Start with observable states.

| Group | Input state | What to confirm |
| --- | --- | --- |
| Create | Valid new entity | Returned object is usable; ID is valid per mapping; reading back returns matching data |
| Read | Existing ID | Returns the right entity for the real ID |
| Read | Valid but nonexistent ID | Absence representation matches the API type |
| Update | Modified existing entity | Preserves identity, stores new properties, does not create unintended extra records |
| Delete | Existing ID | Entity is no longer found after deletion |
| Delete | Nonexistent ID | Check against the contract of the method and version in use |
| Bulk | Multiple entities or IDs | All expected data is present; do not assume order without a guarantee |
| Empty | Empty input set or empty result | Properly empty result, not confused with `null` |
| Invalid | Invalid entity, ID, or element | Reports error properly at the chosen API boundary |

Read the API of the exact abstraction. For instance, `CrudRepository` returns `Iterable` for several operations, whereas `ListCrudRepository` declares `List` in the corresponding positions. That difference is a type contract, not an implicit license to cast the implementation.

## 3. Testing `save`: Use the Returned Result and Read Back

Basic signature:

```java
<S extends T> S save(S entity);
```

The key rule is to use the object returned by `save`. An implementation may return a different instance from the input object; do not write assertions requiring them to be the exact same reference. See the [`CrudRepository.save` contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html#save(S)).

### 3.1. Meaningful Assertions

With a fixture using generated IDs, you can verify:

```java
Customer saved = repository.save(Customer.newCustomer("Lan"));

assertNotNull(saved);
assertNotNull(saved.getId());

Long savedId = saved.getId();
```

Then synchronize and clear persistence context effects when the store requires it, read back by `savedId`, and verify the name and ID.

Distinguish clearly:

- “A generated ID must be non-null after a successful save” is an expectation of the chosen mapping in the example.
- “Every Spring Data entity must have a database-generated `Long` ID” is not a universal contract.

A store might use a UUID, a string, an application-assigned ID, or another identifier type. Fixtures and assertions must reflect that actual strategy.

### 3.2. Misleading Assertions

Do not assume:

```java
assertSame(input, saved);
assertEquals(1L, saved.getId());
```

The first assertion imposes a specific instance choice onto the abstraction. The second depends on generator state and the environment; rollbacks or data cleanup do not necessarily reset sequences either.

Verify that the saved entity's ID can be used to retrieve that exact entity, rather than asserting an initial value or sequence continuity.

### 3.3. `save` Is Not a Universal Name for Unconditional Upsert

How a new entity is detected can rely on ID, version, or a store-specific strategy. An entity with a non-null ID does not always mean the same thing in every module.

If the application uses assigned IDs, test the initial save and subsequent update separately. Do not assume that calling `save` with any ID always inserts if absent or always updates without considering version.

## 4. IDs Must Be Tested According to Their Identity Role

### 4.1. Storage ID Differs from Business Code

A customer might have:

```text
pk = 101                 <- persistence identifier
customerCode = KH-2026   <- business code
```

`findById` is the method for the repository identifier. If the application wants to look up by business code, it must declare an appropriate query method, such as `findByCustomerCode`, and test it as a separate contract.

This is also why you should test entities that have multiple properties easily confused with the ID. A test using fixtures where those values happen to match can miss a mistake where the wrong identifier field was used.

### 4.2. Having an ID Does Not Mean the Record Exists

An object can carry an ID yet never have been saved, have been deleted, or be a stale copy. Assertions on `getId()` cannot replace assertions on `findById` and `existsById`.

When you need an ID guaranteed not to exist in a test, you can:

1. Create a valid entity via the repository.
2. Keep the returned ID.
3. Delete that entity and synchronize changes.
4. Use the deleted ID to test the absence case.

This avoids guessing that a constant like `999999L` is definitely absent from test data.

### 4.3. ID Must Remain Stable When Updating an Existing Entity

With the entity in the example, after renaming and saving again, the ID must still be the existing customer's ID. At the same time, the entity count must not increase from one to two simply because of an update operation.

If the entity or store uses a special identity model, state that contract explicitly rather than mechanically applying the example's generated-ID fixture.

## 5. A Reusable CRUD Contract Test Suite

The example below uses JUnit Jupiter and `CrudRepository<Customer, Long>`. This is code illustrating test structure; the project must supply the `Customer` entity, the real repository, and store configuration.

The domain fixture assumes:

- `Customer.newCustomer(name)` creates a valid new entity without a generated ID yet.
- `getId()` returns `Long` and `getName()` returns the stored name.
- `rename(name)` changes the name.
- Two new customers in the example are allowed to have the corresponding names without violating other constraints.

The suite only runs against an isolated test data store. The `synchronizeAndForget` hook is implemented by each store adapter; for JPA, it can flush and clear the persistence context. For a store without a similar persistence context, the hook must reflect the real data observation mechanism rather than faking a nonexistent JPA API.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.repository.CrudRepository;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

abstract class CustomerCrudContract {

    protected abstract CrudRepository<Customer, Long> repository();

    protected abstract void synchronizeAndForget();

    @BeforeEach
    void resetStore() {
        repository().deleteAll();
        synchronizeAndForget();
    }

    @Test
    void savesAndReadsUsingReturnedId() {
        Customer saved = repository().save(
                Customer.newCustomer("Lan"));
        assertNotNull(saved);
        assertNotNull(saved.getId());
        Long id = saved.getId();

        synchronizeAndForget();

        Customer loaded = repository().findById(id).orElseThrow();
        assertEquals(id, loaded.getId());
        assertEquals("Lan", loaded.getName());
        assertTrue(repository().existsById(id));
    }

    @Test
    void updatesSameIdentityWithoutAddingAnotherCustomer() {
        Customer created = repository().save(
                Customer.newCustomer("Initial name"));
        Long id = created.getId();
        synchronizeAndForget();

        Customer detached = repository().findById(id).orElseThrow();
        synchronizeAndForget();
        detached.rename("Updated name");

        Customer updated = repository().save(detached);
        assertEquals(id, updated.getId());
        synchronizeAndForget();

        Customer reloaded = repository().findById(id).orElseThrow();
        assertEquals("Updated name", reloaded.getName());
        assertEquals(1L, repository().count());
    }

    @Test
    void deletingMakesIdAbsent() {
        Customer saved = repository().save(
                Customer.newCustomer("Customer to delete"));
        Long id = saved.getId();
        synchronizeAndForget();

        repository().deleteById(id);
        synchronizeAndForget();

        assertTrue(repository().findById(id).isEmpty());
        assertFalse(repository().existsById(id));
        assertEquals(0L, repository().count());
    }

    @Test
    void findsRequestedExistingIdsWithoutAssumingOrder() {
        List<Customer> saved = materialize(repository().saveAll(List.of(
                Customer.newCustomer("Customer A"),
                Customer.newCustomer("Customer B"))));
        assertEquals(2, saved.size());
        Long idA = saved.get(0).getId();
        Long idB = saved.get(1).getId();
        assertNotNull(idA);
        assertNotNull(idB);
        assertNotEquals(idA, idB);

        Customer removed = repository().save(
                Customer.newCustomer("Deleted customer"));
        Long missingId = removed.getId();
        synchronizeAndForget();
        repository().deleteById(missingId);
        synchronizeAndForget();

        List<Customer> found = materialize(repository().findAllById(
                List.of(idB, missingId, idA)));
        Set<Long> foundIds = found.stream()
                .map(Customer::getId)
                .collect(Collectors.toSet());

        assertEquals(2, found.size());
        assertEquals(Set.of(idA, idB), foundIds);
    }

    @Test
    void emptyStoreAndEmptyBulkInputProduceEmptyResults() {
        assertFalse(repository().findAll().iterator().hasNext());
        assertFalse(repository().findAllById(List.of())
                .iterator().hasNext());
        assertFalse(repository().saveAll(List.<Customer>of())
                .iterator().hasNext());
        assertEquals(0L, repository().count());
    }

    private static <E> List<E> materialize(Iterable<E> values) {
        List<E> result = new ArrayList<>();
        values.forEach(result::add);
        return result;
    }
}
```

### 5.1. Why Does the Update Test Drop the Persistence Context Before Modifying?

In JPA, modifying a managed entity can be persisted via dirty checking even if the test author accidentally omits the `save` call they intended to test.

In the update test, the hook runs after loading the entity and before calling `rename`. With a JPA adapter that clears the context, the object becomes detached before being modified. Reading back after the subsequent save therefore reduces the risk of merely observing state still sitting in the persistence context.

This does not mean every store has managed entities or needs the exact same hook. That is where store-specific adapters must express real differences.

### 5.2. An Illustrative JPA Adapter

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.repository.CrudRepository;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.transaction.annotation.Transactional;

@SpringJUnitConfig(JpaContractTestConfiguration.class)
@Transactional
class JpaCustomerCrudTest extends CustomerCrudContract {

    @Autowired
    private CustomerRepository customers;

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    protected CrudRepository<Customer, Long> repository() {
        return customers;
    }

    @Override
    protected void synchronizeAndForget() {
        entityManager.flush();
        entityManager.clear();
    }
}
```

Here `CustomerRepository` extends `CrudRepository<Customer, Long>`. `JpaContractTestConfiguration` is a test configuration provided by the project, including the datasource, entity manager, transaction manager, and appropriate entity and repository scanning. Having just the configuration class name is not enough for the example to run on its own.

`flush` and `clear` make persistence observation more accurate, yet the test may still run inside a single transaction rolled back after each case. It does not yet prove final commit or visibility from another transaction. If requirements demand verifying those, create separate cases with appropriate transaction boundaries and cleanup.

## 6. Test Return Types Without Locking In the Implementation

### 6.1. `Optional<T>` Represents Absence

For `CrudRepository.findById`, when the ID is valid but no entity exists, the expectation is `Optional.empty()`, not `null`.

```java
assertTrue(repository.findById(missingId).isEmpty());
```

When present, extract the entity and compare the ID and required properties. Do not compare the entire entity just as a substitute for defining what needs to be right: `equals` may depend on ID, proxies, relationship collections, or how the domain defines equality.

### 6.2. `Iterable<T>` Is Not a Promise of `ArrayList<T>`

For `CrudRepository`, iterate or materialize into a list created by the test. Do not test by casting the result's implementation:

```java
// Do not rely on a concrete collection type like this:
ArrayList<Customer> customers =
        (ArrayList<Customer>) repository.findAll();
```

If the application API needs `List`, choose `ListCrudRepository` when the stack and store support it, or convert at the appropriate layer. According to the [ListCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/ListCrudRepository.html), the corresponding methods declare `List`; that still does not guarantee a specific implementation class or a default query ordering.

### 6.3. An Empty Collection Differs from a Collection Containing `null`

A query finding no entities must be distinguished from a result containing an invalid element. Do not just assert size and ignore content, especially when mapping through projections or DTOs.

For an unordered result set, compare IDs or properties as a set while also asserting element count so duplicate records are not accidentally hidden. Comparing only a `Set` can mask a result appearing twice.

### 6.4. `List` Does Not Automatically Have Business Ordering

`findAllById` does not guarantee results follow the order of the input ID list. If you pass `[idB, missingId, idA]`, you must not assume the first element is B or that an empty slot is reserved for the missing ID.

If the application requires a specific order, establish an explicit sorting contract using an API supported by the store or reorder the results based on requirements. When testing pagination or sorted queries, add a stable tie-breaker key if primary sort values can be equal.

## 7. Bulk CRUD: Complete Results Do Not Mean One Statement or One Transaction

For `CrudRepository.saveAll`, tests can verify that the returned entity count matches valid inputs, then read back using the returned IDs. For `findAllById`, nonexistent IDs produce no result entities and order is not guaranteed; see the [bulk and ID retrieval contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

Things you should not infer solely from the name `saveAll`:

- That there is definitely only a single SQL statement.
- That a physical store bulk API is definitely used.
- That every store atomically commits the entire input set.
- That callbacks or auditing are not invoked per entity.

If the application requires atomicity when one item mid-batch fails, that is a store- and configuration-specific transaction test. If a query-count limit is required, that is a separate performance or query-count contract, not a default generic CRUD assertion.

When testing duplicate IDs in bulk inputs, determine the behavior guaranteed by the API and store. Do not generalize an observation from one ad-hoc trial into a universal rule.

## 8. Deletes, Invalid Inputs, and Version Errors

### 8.1. Deleting a Nonexistent ID

The `CrudRepository.deleteById` API referenced in this lesson states that an entity not found is silently ignored. If the application's implementation version carries that contract, you can add a test deleting an already-deleted ID again:

```java
assertDoesNotThrow(() -> {
    repository.deleteById(missingId);
    synchronizeAndForget();
});
```

The snippet above is understood in the context of a test class with the corresponding hook. Do not stretch this assertion into “no delete call can ever fail.” Deleting a versioned entity, concurrent conflicts, foreign-key constraints, or driver errors are different situations.

If using an older release or a module-specific delete API, verify the exact contract of that release rather than copying expectations from another version.

### 8.2. Do Not Let Collection Factories Throw Before the Repository

A common mistake when constructing an input case containing `null`:

```java
List<Customer> invalid = List.of(customer, null);
```

`List.of` already rejects `null`, so the test fails before calling the repository. To test how the repository behaves with a `null` element, build a fixture that allows that value, such as:

```java
List<Customer> invalid = Arrays.asList(customer, null);
```

Only then place assertions around the repository call. Distinguish the cases where the entity is `null`, the ID is `null`, the collection is `null`, and a collection has a `null` element; they are not the same input.

Javadoc may declare `IllegalArgumentException` for invalid inputs, while the module's proxy layer or exception translation can change the error type observed at the integration boundary. Identify the boundary under test and assert according to that infrastructure. Avoid overly broad assertions like “any `RuntimeException` is fine,” because a connection error does not prove validation works.

### 8.3. Version Is Part of the Contract When Mapping Uses It

With supported and configured optimistic locking, a meaningful scenario is:

1. Load the entity to keep a copy at the old version.
2. Update the entity in a separate unit of work and complete the change.
3. Attempt to save the stale copy.
4. Confirm the concurrency conflict error according to the module's error abstraction and API boundary.
5. Read back to verify the earlier successful change was not overwritten.

Do not just manually assign an arbitrary version number and claim you simulated two concurrent users. Also, the error may surface on flush or commit rather than immediately at `save`; assertion placement must cover the actual moment it occurs.

After a persistence error that renders the transaction unusable, do not continue verifying by issuing more writes in the same transaction and treating those results as reliable. Test design requires proper recovery boundaries.

## 9. Translating the Contract to a Reactive Repository

With `ReactiveCrudRepository`, the difference is not merely changing declared types. Outcomes are observed through publisher signals:

| Operation | Base type | What to observe |
| --- | --- | --- |
| `save` | `Mono<T>` | Saved entity is emitted then completes, or errors |
| `findById` | `Mono<T>` | Emits one entity, or completes empty when not found |
| `findAll`, `saveAll` | `Flux<T>` | Emitted entities and terminal signal |
| `existsById` | `Mono<Boolean>` | Boolean value is emitted |
| `count` | `Mono<Long>` | Count value is emitted |
| `deleteById` | `Mono<Void>` | Completes or errors; do not expect a `Void` value |

Compare signatures and signals against the [ReactiveCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/ReactiveCrudRepository.html).

### 9.1. Use StepVerifier to Observe Both Values and Completion

Assuming `reactiveRepository` is the real repository of the chosen reactive store, the test store is isolated, and the `Customer` fixture fits that store's mapping:

```java
Mono<String> savedName = reactiveRepository
        .save(Customer.newCustomer("Reactive customer"))
        .flatMap(saved -> {
            assertNotNull(saved.getId());
            return reactiveRepository.findById(saved.getId());
        })
        .map(Customer::getName);

StepVerifier.create(savedName)
        .expectNext("Reactive customer")
        .verifyComplete();
```

This snippet uses `reactor.core.publisher.Mono`, `reactor.test.StepVerifier`, and JUnit Jupiter assertions. `expectNext` ensures the test fails if the find-by-ID step completes empty instead of returning an entity.

Do not merely check that the publisher is non-null and conclude saving has been tested. With normal lazy pipelines, work may not execute until subscribed.

### 9.2. Test Deletion Using Completion and Re-Querying

```java
Mono<Customer> afterDelete = reactiveRepository
        .save(Customer.newCustomer("Customer to delete"))
        .switchIfEmpty(Mono.error(new AssertionError(
                "save must emit the saved entity")))
        .flatMap(saved -> {
            assertNotNull(saved.getId());
            return reactiveRepository.deleteById(saved.getId())
                    .then(reactiveRepository.findById(saved.getId()));
        });

StepVerifier.create(afterDelete)
        .verifyComplete();
```

This case expects the pipeline to emit no entity after deletion and complete successfully. If the entity still exists, `StepVerifier` receives an unexpected value and the test fails.

Do not call `.subscribe()` and run assertions immediately on the next line, as the work may not have finished. Nor should you place `expectNext(null)` on a `Mono<Void>`: reactive streams do not represent success with a `null` item.

Invalid inputs may throw immediately on API invocation or be observed upon subscription, depending on the method and implementation. When you need to test errors in a unified signal stream, defer the call with `Mono.defer` and assert the appropriate error type; avoid missing the subscription step.

## 10. Choose Assertions That Actually Catch Bugs

| Assertion or practice | Problem | Better expression |
| --- | --- | --- |
| Only verify a mock was called | Does not observe the store | Test the real repository when persistence is the goal |
| First ID must equal 1 | Depends on generator and environment state | ID is valid and reads back the right entity |
| Input and returned entity must be the same reference | Locks into an implementation | Use the returned entity and compare required properties |
| Collection must be `ArrayList` | Not part of the abstraction contract | Iterate `Iterable` or use the declared API type |
| `findAllById` must match input order | No such guarantee | Compare content independent of order |
| Only compare a `Set` of IDs | Can hide duplicate records | Also assert element count |
| Only seeing the entity in the persistence context | May not prove mapping or write statement | Synchronize, detach/clear when appropriate, then read back |
| `saveAll` must produce one SQL statement | Mixes CRUD contract with performance | Separate store-specific performance tests if required |
| Non-null publisher is enough | Has not observed execution | Subscribe with a test tool and assert terminal signal |
| Any error counts as valid validation | Masks infrastructure or mapping errors | Assert the right error type at the chosen boundary |

Auditing, projections, derived queries, and pagination can expand the test suite as needed by the application. Keep each case's goal clear: CRUD tests verify data lifecycle and IDs; query tests verify conditions and cardinality; auditing tests verify metadata; transaction tests verify commit or rollback scope.

A strong contract test suite lets you change configurations or upgrade modules while still catching changes that affect the application. It makes explicit what the repository promises to guarantee, what the project's mapping requires, and what must be verified separately per store, instead of turning incidental behaviors from a single run into universal laws.
