# Limitations of @Transactional with Non-Transactional Map Adapters

`@Transactional` does not automatically turn every operation in a Java method into a transaction. This annotation marks transaction boundaries so the Spring transaction infrastructure coordinates with a `PlatformTransactionManager`. Only resources managed by or enlisted into that transaction manager receive the corresponding guarantees.

`MapKeyValueAdapter` stores data in an in-memory Map structure within the process. It does not provide a transaction manager of its own, does not enlist Map mutations into JDBC/JPA transactions, and has no undo mechanism to restore entries when a method rolls back. Therefore, adding `@Transactional` to a service using a Map repository does not make Map operations transactional.

## 1. What Does @Transactional Actually Do?

Under Spring's default proxy-based transaction configuration, Spring creates a proxy around beans having `@Transactional` methods. When a call passes through the proxy, the transaction interceptor reads the annotation's metadata, looks up the appropriate transaction manager, and asks the manager to start or join a transaction.

Conceptual flow:

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Spring proxy
    participant I as Transaction interceptor
    participant TM as PlatformTransactionManager
    participant S as Service method
    C->>P: call @Transactional method
    P->>I: read transaction metadata
    I->>TM: begin or join transaction
    TM-->>I: transaction status
    I->>S: execute method
    alt method succeeds
        S-->>I: return
        I->>TM: commit
    else method throws rollback-triggering error
        S-->>I: exception
        I->>TM: rollback
    end
    I-->>P: result or exception
    P-->>C: return result
```

`@Transactional` describes transaction boundaries and policies. `PlatformTransactionManager` is the component that actually drives transactions for a specific resource type, such as JDBC or JPA. The annotation does not provide a transaction manager by itself and does not turn an arbitrary object or collection into a rollback-capable resource.

## 2. MapKeyValueAdapter Does Not Participate in Transactions

In learning setups, Map repositories are often enabled with `@EnableMapRepositories` and backed by `MapKeyValueAdapter`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
class KeyValueConfiguration {
}
```

The Map adapter executes read/write operations on in-memory data. It is not a `PlatformTransactionManager`, does not provide a transaction resource to `DataSourceTransactionManager` or `JpaTransactionManager`, and does not record previous states to undo changes.

Consequently, if a service calls a Map repository and then throws an exception, ending the method with an error does not mean the Map entry is restored. Changes already executed by the adapter can remain in the Map.

## 3. Two Configuration Scenarios to Distinguish

### 3.1. Map Adapter Only, No Transaction Manager

If the application only adds Spring Data KeyValue/Map adapter without configuring a transaction manager, `@Transactional` has no manager to control transactions.

- If transaction annotation processing is not enabled, the annotation creates no transaction.
- If transaction management is enabled and the call passes through a proxy, Spring must look up a `PlatformTransactionManager`. When no suitable bean exists, the call may fail because no transaction manager is found.
- `@EnableTransactionManagement` only enables annotation processing; it does not create a transaction manager for the Map.

Example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ProductService {

    private final ProductRepository products;

    ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void changeQuantity(String id, int quantity) {
        Product product = products.findById(id).orElseThrow();
        product.setQuantity(quantity);
        products.save(product);
    }
}
```

The snippet above only marks transaction boundaries. It does not give a Map-backed `ProductRepository` rollback capability. Without an active transaction manager and transaction interceptor, the application may fail upon invoking the method instead of running a Map transaction.

### 3.2. A Transaction Manager Exists for Another Backend

An application may use both Map repositories and JPA/JDBC repositories. In that case, Spring may have a `JpaTransactionManager` or `DataSourceTransactionManager`. A `@Transactional` method can control the JPA/JDBC transaction, yet Map operations still happen outside that transaction.

Example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ProductRepository products; // Map adapter
    private final OrderJpaRepository orders;   // JPA backend

    OrderService(ProductRepository products, OrderJpaRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public void placeOrder(Order order, Product changedProduct) {
        products.save(changedProduct); // Writes directly to the in-memory Map.
        orders.save(order);             // Participates in the JPA transaction.

        throw new IllegalStateException("Simulated failure");
    }
}
```

If `@Transactional` uses the JPA transaction manager and the exception triggers rollback:

- JPA changes can be rolled back by the transaction manager.
- Changes written through the Map adapter are not undone by the JPA transaction manager.
- After the exception leaves the method, the Map may still contain `changedProduct` while the order is not saved.

This scenario easily creates inconsistent state across the two stores. Having a transaction manager in the application does not mean every repository bean automatically participates in the same transaction.

## 4. Rollback Rules Cannot Undo Non-Transactional Resources

By default, Spring rolls back transactions on `RuntimeException` and `Error`; checked exceptions do not trigger rollback by default unless configured with an appropriate `rollbackFor`. You can declare:

```java
@Transactional(rollbackFor = Exception.class)
public void process() throws Exception {
    // Business operations.
}
```

`rollbackFor` only alters the rollback decision of the transaction interceptor/manager. It does not add an undo log for the Map and does not cause the Map adapter to start participating in transactions.

For example, if the Map is updated before a checked exception occurs, configuring `rollbackFor = Exception.class` still does not restore the Map value. It only instructs the manager to roll back resources under its transactional control.

## 5. Comparison Against ACID Properties

| Property | Meaning in transactions | Provided by default Map adapter? |
|---|---|---|
| Atomicity | Groups multiple operations into one unit: all succeed or all are undone | Does not provide transaction rollback for groups of Map operations. |
| Consistency | Preserves data invariants and constraints across transactions | The application must protect invariants itself; the Map adapter does not enforce transactional constraints. |
| Isolation | Concurrent transactions do not observe intermediate state per the chosen isolation level | No transaction isolation levels are provided by the Map adapter. |
| Durability | Committed data survives crashes/restarts per backend guarantees | In-memory Maps do not guarantee durability after process termination. |

Do not equate the ability to execute `put`, `get`, or `remove` with an ACID transaction. A Map structure can execute a single operation per its implementation semantics, but that does not create transactions for read-modify-write sequences or multi-entry updates.

## 6. @Transactional Does Not Automatically Provide Isolation or Locking for Maps

Attributes like `isolation`, `timeout`, `readOnly`, and `propagation` are interpreted by the transaction manager. They do not automatically turn Map operations into locked or isolated operations.

Example:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void transferStock(String sourceId, String targetId, int amount) {
    // Read two products, decrease stock at source, increase stock at target.
}
```

If the method only interacts with a Map adapter, `Isolation.SERIALIZABLE` does not automatically guarantee two concurrent stock transfers are serialized. There is no transactional Map resource for the transaction manager to apply that isolation level to.

Similarly, `readOnly = true` does not stop code from calling `save` on a Map repository. `timeout` does not automatically abort a Java computation or Map operation when time expires. Treat these attributes as directives for transaction managers and supporting backends.

## 7. Thread Safety Differs from Transactions

Map structure thread safety and transactions are two distinct concepts.

- A thread-safe Map can protect individual operations on the key/value structure per its implementation contract.
- Transactions provide atomic boundaries, rollback, isolation, and resource coordination per the transaction manager's contract.
- A `get`, followed by computation, then `put` involves multiple steps. Even if each Map operation is individually thread-safe, the overall sequence can still interleave with another thread.
- If the value is a mutable object, two threads can modify the referenced object simultaneously; Map thread safety does not protect fields inside objects.

Example of a race condition when incrementing quantity:

```java
Product product = products.findById(id).orElseThrow();
int current = product.getQuantity();
product.setQuantity(current + 1);
products.save(product);
```

Two threads may both read `current = 5`, and then both write `6`. The final result is `6` instead of `7`. `@Transactional` does not fix this problem if the Map does not participate in transactions.

## 8. Test Example Demonstrating That Maps Do Not Roll Back

An integration test can deliberately throw an exception after writing to the Map:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MapRollbackLimitationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private MapWriteService service;

    @Test
    void mapChangeRemainsAfterServiceThrows() {
        products.save(new Product("p-1", "Coffee", 5));

        assertThrows(IllegalStateException.class,
                () -> service.changeThenFail("p-1", 9));

        Product stored = products.findById("p-1").orElseThrow();
        assertEquals(9, stored.getQuantity());
    }
}
```

The service under test can use a transaction manager for another backend, such as a JPA manager named `transactionManager`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class MapWriteService {

    private final ProductRepository products;

    MapWriteService(ProductRepository products) {
        this.products = products;
    }

    @Transactional("transactionManager")
    public void changeThenFail(String id, int quantity) {
        Product current = products.findById(id).orElseThrow();
        Product changed = new Product(id, current.getName(), quantity);
        products.save(changed);
        throw new IllegalStateException("Simulated failure");
    }
}
```

In this example, `transactionManager` must be a real transaction manager bean configured for another resource, such as JPA. The JPA transaction will roll back on the exception, whereas the Map adapter is not enlisted in that transaction so the Map change persists. If the application has only a Map and no transaction manager, test the no-manager scenario from Section 3.1 separately; this example cannot be used to conclude that Maps have transactions.

If the Map adapter holds object references, mutating the object returned from `findById` can even change the Map before `save` is called. Thus, when testing write boundaries, create a new object or snapshot to avoid confusing direct mutation with adapter operations.

## 9. Alternatives Based on Requirements

### 9.1. Only Learning the API or Temporary Caching

The Map adapter fits examples, prototypes, tests, or temporary recreatable data. Design services accepting that changes have no rollback and data is lost when the process stops. Do not use it for financial invariants or critical data requiring recovery.

### 9.2. Requiring ACID Transactions

Choose a backend with transaction support and the corresponding Spring Data module/transaction manager. Ensure repository operations actually use the resource managed by that manager. For instance, a JPA/JDBC transaction manager controls configured JPA/JDBC resources, not Map adapters.

### 9.3. Coordinating a Map with a Transactional Backend

If a Map is still needed as a cache alongside a database:

- Treat the database as the primary source of truth.
- Update the cache after the database transaction succeeds, using an appropriate after-commit hook.
- Have a strategy to invalidate/rebuild the cache if cache updates fail.
- Consider a transactional outbox when durable post-commit event publishing is required.

This is a cache synchronization pattern, not an atomic transaction between the Map and the database. Accept and handle the possibility that the cache temporarily diverges from the primary data source.

### 9.4. Requiring Rollback for Multi-Step Operations While Keeping a Map

The application can implement its own undo/compensation or snapshot/restore logic, but must manage old state, operation ordering, errors during undo, and concurrent access. This is application logic, not a built-in feature of `@Transactional`.

A local lock or `synchronized` can serialize a code region within one JVM, but does not provide rollback, durability, or multi-instance coordination. If business requirements demand those guarantees, use a transactional backend.

## 10. Common Misconceptions

| Misconception | Reality | How to handle |
|---|---|---|
| Adding `@Transactional` makes Maps roll back automatically | Map adapter does not enlist in transaction managers | Use a transactional backend or design custom compensation. |
| Having a JPA transaction manager makes Maps roll back too | The manager only controls JPA resources it manages | Treat the Map as a non-transactional resource. |
| `rollbackFor` undoes all operations | Rollback rules only affect transactions controlled by the manager | Do not rely on rollback rules for Maps. |
| `Isolation.SERIALIZABLE` locks the Map | Isolation is enforced by the manager/backend | Use appropriate concurrency mechanisms or a transactional backend. |
| Thread-safe Map means read-modify-write is atomic | Multi-step sequences can interleave | Use proper atomic ops/locks or a transactional backend. |
| `@EnableTransactionManagement` creates a transaction manager | This annotation enables processing transaction metadata | Declare a manager for a resource that actually supports transactions. |
| `After...Event` means commit | Lifecycle events after template operations are not commit callbacks | Use transaction synchronization when a real transaction exists. |

## 11. Practice Exercises and Checklist

**Exercise 1 — Map-only:** Create a service using `ProductRepository` with the Map adapter and annotate a method with `@Transactional`. Check which configuration enables transaction interception and what happens when no `PlatformTransactionManager` exists.

**Exercise 2 — Assumed rollback:** Update a `Product` in the Map and then throw `RuntimeException`. Read the data back and explain why the change remains.

**Exercise 3 — Two backends:** Use a Map repository alongside a JPA repository in one service with a JPA transaction manager. Write to both, then throw an exception. Verify that JPA rolls back while the Map retains the change.

**Exercise 4 — Read-modify-write:** Run two threads concurrently incrementing quantity. Observe lost updates and explain why Map thread safety does not equal transaction isolation.

**Exercise 5 — Architecture choice:** For an order placement requirement needing atomic stock deduction and order saving, propose an appropriate backend and transaction manager. If using a Map as a cache, describe the post-commit update and cache recovery strategy.

- [ ] I can explain the roles of `@Transactional`, proxies, and `PlatformTransactionManager`.
- [ ] I know `MapKeyValueAdapter` does not provide transaction resources or rollback.
- [ ] I can distinguish the no-transaction-manager case from having a manager for another backend.
- [ ] I understand `rollbackFor` does not undo Map changes.
- [ ] I can distinguish ACID transactions from Map thread safety.
- [ ] I understand isolation/timeout/readOnly do not automatically apply to Maps.
- [ ] I can test Map state after an exception.
- [ ] I know when a transactional backend, cache, or compensation logic is needed.

With the Map adapter, treat `@Transactional` as metadata that is insufficient to make Map data transactional. To get rollback and isolation, operations must pass through a resource managed by a transaction manager. Maps are suitable for learning and temporary data; if business logic requires multiple changes to succeed or fail together, use a backend with transaction support or design a custom coordination mechanism with well-understood limitations.
