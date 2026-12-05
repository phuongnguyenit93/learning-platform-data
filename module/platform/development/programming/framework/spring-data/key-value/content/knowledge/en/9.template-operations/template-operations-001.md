# Role of the KeyValueOperations Contract and KeyValueTemplate Class

Spring Data KeyValue separates the **operation contract** from the **operation execution class**. `KeyValueOperations` describes read, write, count, and delete operations on data by keyspace; `KeyValueTemplate` is the class that implements that contract and coordinates work with entity metadata and `KeyValueAdapter`. Thanks to this boundary, application code can depend on the operations API without needing to work directly with the adapter's storage structure.

In the `SPRING_DATA_KEY_VALUE` module, Repository is usually the convenient API for business logic. When dynamic keyspace access or generic operations at the infrastructure layer are needed, the application can use `KeyValueOperations` directly. Whether using Repository or Template, query capabilities, durability, and consistency ultimately depend on the configured adapter and backend.

## 1. `KeyValueOperations` as the Access Contract

`KeyValueOperations` is an interface describing the operations that a component accessing a key–value store can request. Common operation groups include:

| Operation Group | Purpose | Example Need |
|---|---|---|
| Insert | Put a new entity into the keyspace | Add a new customer |
| Update | Write changes for an already-identified entity | Update a customer's name |
| Read by ID | Retrieve one entity by key | Find customer `C-100` |
| Read list/query | Retrieve entities by type and query criteria | Find orders by status |
| Count | Count the number of values in the keyspace | Count the number of customers |
| Delete | Delete by ID, object, or entity scope supported by the API | Delete a customer by ID |

Operations accept keyspace information and entity type when needed to determine where to read/write and how to construct results. For example, a find-by-ID call needs to know the ID, the desired domain type, and the corresponding keyspace.

This contract allows calling code to express storage intent at the Spring Data KeyValue level. It does not guarantee that every adapter has the same indexing, performance, or advanced querying capabilities.

## 2. `KeyValueTemplate` Implements the Contract

`KeyValueTemplate` is an implementation of `KeyValueOperations`. The template coordinates operations and delegates requests down to `KeyValueAdapter`, the component that performs backend access.

```mermaid
flowchart TD
    A[Application service] --> B[KeyValueOperations interface]
    B -. implementation .-> C[KeyValueTemplate]
    C --> D[Entity metadata and keyspace resolution]
    D --> E[KeyValueAdapter]
    E --> F[Backend: Map or another store]
```

At a conceptual level, a read or write operation goes through the following steps:

1. The calling component requests an operation through `KeyValueOperations`.
2. `KeyValueTemplate` receives the required entity, ID, keyspace, or query information.
3. The template coordinates metadata and keyspace rules to locate the data.
4. The template invokes the corresponding operation on `KeyValueAdapter`.
5. The adapter performs the work on the backend and returns the result.
6. The template finishes mapping the result back to the type requested by the caller.

The template is not the data store itself. It is the coordinating layer, while the adapter connects to the specific storage location.

## 3. Why Need Both an Interface and an Implementation?

Separating `KeyValueOperations` from `KeyValueTemplate` creates a clear dependency boundary:

- **Calling code depends on the contract:** services only need to know the operations they use.
- **Implementation can be replaced:** another implementation can fulfill the same contract with a suitable adapter or strategy.
- **Testing is easier to isolate:** services can be tested with a mock/fake of `KeyValueOperations`, without needing to initialize a real backend for every unit test.
- **Reduced coupling to framework details:** business code does not have to call the adapter or manipulate a Map directly.

In a simple configuration, Spring can register a `KeyValueTemplate` bean and inject that same bean through the `KeyValueOperations` interface. The interface and template are not two objects forced to run sequentially; the template is the object that executes the contract. If the application has multiple templates, qualifiers or appropriate bean configuration must be used to select the right implementation.

Map configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

A service can accept the interface:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final KeyValueOperations operations;

    public CustomerLookupService(KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

Here, the actual bean is `KeyValueTemplate`, while the service's dependency type is `KeyValueOperations`. If there are multiple beans implementing the interface, specify which bean to inject using `@Qualifier` or an appropriate priority configuration.

## 4. Using `KeyValueOperations` Directly

When using it directly, the caller must pass the right keyspace and entity type. The example below illustrates basic operations with `Customer`:

```java
import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerStore {

    private static final String KEYSPACE = "customers";

    private final KeyValueOperations operations;

    public CustomerStore(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer create(Customer customer) {
        return operations.insert(customer, KEYSPACE);
    }

    public Customer update(Customer customer) {
        return operations.update(customer, KEYSPACE);
    }

    public Optional<Customer> find(String id) {
        return Optional.ofNullable(
                operations.findById(id, Customer.class, KEYSPACE));
    }

    public long count() {
        return operations.count(KEYSPACE);
    }

    public void delete(String id) {
        operations.delete(id, KEYSPACE);
    }
}
```

The example assumes the `Customer` entity has a valid ID and the `customers` keyspace matches the application's mapping. Entity imports and constructors/getters/setters must be added according to the project. When using the API directly, the caller is responsible for choosing the right keyspace and domain type for each operation.

### Distinguishing Insert and Update

`insert` expresses the intent to add a new entity. If the key already exists, an insert operation under the KeyValue contract may throw `DuplicateKeyException`. `update` expresses the intent to write changes for an entity that already has an identifier. Both operations have clearer semantics when the caller knows the entity's state.

Repository `save` usually chooses the insert or update branch automatically based on the new/existing entity detection mechanism. When calling `KeyValueOperations` directly, the caller chooses the appropriate operation instead of expecting the Template to infer it in the same way as a Repository.

## 5. Use Repository or `KeyValueOperations`?

Repository and `KeyValueOperations` address needs at two different levels:

| Criterion | Repository | `KeyValueOperations` |
|---|---|---|
| Goal | Domain/entity-oriented API | Generic key–value operations API |
| Invocation | `save`, `findById`, derived query methods | Pass entity type, keyspace, ID, or query |
| Keyspace | Usually taken from repository metadata/configuration | Caller usually specifies explicitly in the call |
| Querying | Can declare repository methods and custom queries | Send query along with entity type and keyspace per supported API |
| Best suited for | Business services operating on a specific aggregate/entity | Infrastructure components needing flexible keyspace access or generic operations |

For example, a customer management service should generally depend on `CustomerRepository` to express business logic using domain types. An administrative component that needs to count values in dynamic keyspaces or build generic operation utilities may be better suited for `KeyValueOperations`.

You should not switch every service to use Template just because Template has more operations. Choose the API that accurately reflects the responsibility of the calling component.

## 6. Querying Through the Operations Contract

`KeyValueOperations` supports search operations by entity type and keyspace, which can accept a query abstraction when the adapter supports it. For example, a caller may need to find `Order` instances matching a status condition:

```java
// Illustrates query intent; specific Query and Criteria types
// must be chosen according to the API of the Spring Data version in use.
Iterable<Order> orders = operations.find(
        query,
        Order.class,
        "orders"
);
```

The fact that the API can accept a query does not mean every backend executes every predicate efficiently. The adapter may translate the query down to the backend's query engine, or may have to scan data depending on implementation capabilities. Conditions such as multi-field filtering, sorting, pagination, or advanced search must be verified with the actual adapter.

When designing queries, evaluate three factors: which conditions the query abstraction can express, which conditions the adapter supports, and at what cost the backend executes them. A shared contract standardizes how calls are made, but it does not erase capability differences between backends.

## 7. Role of `KeyValueAdapter`

`KeyValueTemplate` relies on `KeyValueAdapter` to perform storage work. The adapter is the boundary between Spring Data KeyValue operations and the specific backend.

With `MapKeyValueAdapter`, data is kept in an in-memory Map. With other adapters, operations can be translated into calls to a dedicated data store. The template still provides the `KeyValueOperations` API, but backend characteristics affect:

- Querying capabilities and how predicates are executed.
- Data durability after the application stops.
- Behavior when a key is duplicated or does not exist.
- Support for transactions, atomic operations, and concurrency.
- Performance, scalability, and error handling.

`KeyValueOperations` should not be treated as a guarantee of transactions or durability. Those guarantees must come from the adapter/backend and how the application configures and uses them.

## 8. Error Handling at the Right Layer

Errors can arise when the caller passes an invalid keyspace/ID, when the Template cannot map an entity, or when the adapter/backend rejects an operation. Error groups should be distinguished to handle them properly:

| Error Group | Example | Handling Direction |
|---|---|---|
| Parameter/mapping | Wrong keyspace, missing ID, or incompatible entity type | Check metadata, ID, and keyspace passed by the caller |
| Duplicate key | Insert into an address that already exists | Determine whether business logic needs insert or update; handle duplicates explicitly |
| Not found | ID does not exist in the keyspace | Decide whether to return an empty result or raise a domain error |
| Unsupported query | Adapter cannot execute the requested condition | Adjust the query, data structure, or choose a suitable adapter |
| Backend failure | Connection, timeout, or storage error | Handle bounded retries when safe, log, and propagate an appropriate error |

Do not catch every exception and return `null`, because that hides information about the root cause. If retrying a write operation, you must know whether the operation is idempotent to avoid duplicate writes or unintended updates.

## 9. Testing Components Using the Contract

Because a service depends on `KeyValueOperations`, service logic can be tested by mocking the interface. Unit tests focus on verifying that the service passes the right keyspace, ID, and entity, and handles results/exceptions according to business rules.

Integration tests need to use `KeyValueTemplate` together with a real adapter to verify the mapping and storage flow. With the Map adapter, you can test insert, find by ID, update, count, and delete within the same adapter lifecycle. These tests do not prove that data persists after the process exits or that another backend has the same semantics.

Points to verify:

1. The service invokes the right insert or update operation.
2. Each operation uses the right keyspace and entity type.
3. Find by ID returns the right entity or no result when the key does not exist.
4. Duplicate inserts are handled according to the duplicate contract.
5. Queries only use capabilities that the adapter actually supports.
6. Backend errors are propagated to the calling layer in a way that does not obscure the root cause.

## 10. Key Takeaways

- `KeyValueOperations` is the operation contract at the Spring Data KeyValue level; `KeyValueTemplate` is the standard implementation of that contract.
- The template coordinates operations, uses metadata and keyspace, and delegates to `KeyValueAdapter`.
- Repository suits domain-oriented APIs; `KeyValueOperations` suits generic operations or dynamic keyspaces at the infrastructure layer.
- When calling operations directly, the caller must choose the right keyspace, entity type, ID, and insert/update semantics.
- A shared contract does not guarantee that every adapter has the same querying, transaction, atomicity, or data durability capabilities.
- `MapKeyValueAdapter` stores data in memory; tests with this adapter verify the in-memory flow, not the durability of other backends.
