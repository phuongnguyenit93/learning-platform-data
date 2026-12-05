# Processing Flow from Repository through Template to Adapter

Spring Data KeyValue organizes data access along a clear chain of layers: the application calls a **Repository**, the Repository passes the operation down to **KeyValueTemplate**, and the Template delegates to **KeyValueAdapter** to read from or write to the actual storage location. Each layer has a distinct responsibility, allowing business code to work with entities and repositories without depending directly on the structure of the key–value store.

In the `SPRING_DATA_KEY_VALUE` module, this flow is foundational to understanding how entities are bound to keyspaces and keys, how repository methods are executed, and where to extend when you want to replace an in-memory Map with another adapter. `Spring Data KeyValue` provides the infrastructure and access contract; data durability, querying capabilities, and operational characteristics ultimately depend on the configured adapter.

## 1. The Three Core Layers and Their Responsibilities

A key–value store can be visualized as a two-level structure:

```text
keyspace
  ├── key A -> value A
  ├── key B -> value B
  └── key C -> value C
```

A keyspace groups records of the same type or purpose. A key identifies a record inside a keyspace. A value is the object or data stored by the adapter. In Spring Data KeyValue, the three layers participate in mapping this structure as follows:

| Layer | Responsibility | What the caller cares about |
|---|---|---|
| Repository | Provides domain-oriented APIs such as `save`, `findById`, `deleteById`, and derived query methods | Entity, ID, and query criteria |
| `KeyValueTemplate` | Coordinates operations, using metadata and mapping to determine keyspace, ID, data type, and how to execute queries | Operation contract at the Spring Data KeyValue level |
| `KeyValueAdapter` | Executes operations against a concrete data store | How to store, find, count, and delete data in the backend |

`KeyValueOperations` is the operation contract that `KeyValueTemplate` implements. Repositories can rely on this contract instead of coupling tightly to a concrete adapter. `KeyValueAdapter` is the connection point to the backend; `MapKeyValueAdapter` is an implementation backed by an in-memory Map structure.

## 2. Repository: Entry Point from Business Code

Repositories hide most data access details. The application declares an interface parameterized by the domain type and ID type:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByTier(String tier);
}
```

The entity describes the data to be stored. `@Id` marks the property used as the key; `@KeySpace` can be used to declare the keyspace for the entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String tier;

    protected Customer() {
    }

    public Customer(String id, String email, String tier) {
        this.id = id;
        this.email = email;
        this.tier = tier;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getTier() {
        return tier;
    }
}
```

When the application calls `customerRepository.save(customer)`, it only needs to know the Repository contract. It does not need to know whether the data is stored in a Map or in another backend. Similarly, calling `findById` does not require manually constructing an operation to retrieve the value from a Map.

### How Is a Repository Created?

Spring Data uses its repository infrastructure to create a proxy for the interface. A module-specific repository configuration registers the corresponding factory; with Map configuration, `@EnableMapRepositories` is one way to enable Map repositories. The factory creates the proxy and connects basic CRUD operations to the KeyValue repository implementation, typically `SimpleKeyValueRepository`.

When the proxy receives a call, the infrastructure classifies that call:

- CRUD methods already defined in the base repository are routed to the CRUD implementation.
- Derived query methods such as `findByTier` are parsed from the method name and turned into an appropriate query object.
- Custom methods are handled according to the extension mechanism configured on the repository.

Thus, the Repository is the API layer for the application and the place where Spring Data connects declared methods to execution logic.

## 3. KeyValueTemplate: Coordinating Operations and Mapping

`KeyValueTemplate` implements `KeyValueOperations` and takes a `KeyValueAdapter` as the component that executes storage. The Template sits between the Repository and the adapter so higher layers do not have to manage backend details themselves.

During an operation, the Template works with entity metadata and Spring Data's mapping mechanism to determine the required information, such as:

- **Entity type:** the type of object being read or written by the operation.
- **Keyspace:** the data region containing records of the entity.
- **ID:** the key used to locate a record in the keyspace.
- **Result type:** the object type to return after the adapter performs the operation.
- **Query information:** conditions, pagination, or sorting if supported by the active API and adapter.

The Template then invokes the corresponding operations on `KeyValueAdapter`. For writes, the adapter receives the keyspace, key, and value according to its contract. For reads, the adapter returns data so the Template can coordinate mapping and produce a result of the type expected by the Repository.

The key point is that `KeyValueTemplate` is not a standalone data store. It is an operation coordinator. Swapping adapters can change where data is stored without forcing business code to rewrite all its Repository calls.

### When to Call the Repository vs. Using the Template Directly?

Repositories fit everyday business code because they express operations in domain language and concrete types. `KeyValueTemplate` is useful when more flexible operations are needed at the infrastructure layer, such as a component that needs dynamic keyspace access or performs generic operations that do not fit a fixed-entity repository.

If using the Template directly, the caller must clearly understand the keyspace, ID, data type, and operation contract. Therefore, direct Template usage should generally stay in layers responsible for storage coordination; most business services should still depend on a Repository.

## 4. KeyValueAdapter: Gateway to Storage

`KeyValueAdapter` defines the contract that the Template uses to interact with the backend. Operations at this layer correspond to basic storage needs such as putting a value by key, getting a value, checking existence, deleting, listing, or querying data within a keyspace.

`MapKeyValueAdapter` implements that contract using an in-memory Map. Conceptually, data is organized into keyspace groups, each containing key–value pairs. The adapter translates requests from the Template into operations on the corresponding Map structure.

For example, when saving a `Customer` with ID `C-100` in keyspace `customers`, the adapter must place the value at the location corresponding to the pair `(customers, C-100)`. When looking it up by ID, the adapter looks up that same keyspace and key. The concrete internal organization inside the adapter belongs to the implementation; the Repository does not need direct access to the Map.

Another adapter can forward the same requests to a different store. That adapter must satisfy the contract expected by the Template, including how queries are interpreted and how results are returned. This is a critical extension boundary in Spring Data KeyValue.

## 5. Tracing a Write Operation

Consider the following code:

```java
Customer customer = new Customer(
        "C-100",
        "linh@example.com",
        "VIP"
);

Customer saved = customerRepository.save(customer);
```

The processing flow can be described in the following steps:

1. The application calls `save` on `CustomerRepository`.
2. The repository proxy receives the call and delegates the operation to the KeyValue repository CRUD implementation.
3. The repository implementation uses `KeyValueOperations` to request saving the entity.
4. `KeyValueTemplate` resolves `Customer` metadata, including the `customers` keyspace and the `C-100` ID.
5. The Template invokes the corresponding write operation on `KeyValueAdapter`.
6. The adapter writes the value into the backend. With `MapKeyValueAdapter`, this happens on an in-memory Map.
7. The result is returned back through the Template and Repository to the application.

```mermaid
sequenceDiagram
    participant App as Application
    participant Repo as Repository Proxy
    participant Base as KeyValue Repository
    participant Template as KeyValueTemplate
    participant Adapter as KeyValueAdapter
    participant Store as Backend

    App->>Repo: save(customer)
    Repo->>Base: dispatch CRUD call
    Base->>Template: request to save entity
    Template->>Template: read metadata, keyspace, ID
    Template->>Adapter: write operation(keyspace, ID, value)
    Adapter->>Store: write data
    Store-->>Adapter: operation result
    Adapter-->>Template: result
    Template-->>Base: processed entity
    Base-->>Repo: save result
    Repo-->>App: saved customer
```

The diagram illustrates responsibility boundaries. Internal operation names and conversion details may vary by Spring Data version or adapter, but the dependency direction remains Repository → Template → Adapter → backend.

## 6. Tracing Read and Query Operations

### Finding by ID

When calling:

```java
import java.util.Optional;

Optional<Customer> result = customerRepository.findById("C-100");
```

The Repository forwards the lookup request down to the Template along with entity information. The Template resolves the keyspace and data type, then asks the adapter to retrieve the value for key `C-100`. If data is present, the result is mapped back to `Customer` and returned as an `Optional`; if not present, the Repository returns `Optional.empty()`.

### Derived Queries

With the method:

```java
List<Customer> findByTier(String tier);
```

Spring Data parses the method name to identify the `tier` property and corresponding search condition. The repository infrastructure builds a query object and passes that request through `KeyValueOperations`. The Template forwards the query to the adapter to find matching values in the `customers` keyspace. Results are converted to `Customer` and returned as a list.

Query execution capabilities depend on the query abstraction and the adapter's capabilities. One adapter may support many filters efficiently; a simple adapter may have to scan entries in the keyspace. Therefore, you should not assume that every derived query has the same cost or optimization capability across all backends.

### Deleting by ID

With `customerRepository.deleteById("C-100")`, the Repository passes the delete request down to the Template. The Template resolves the keyspace and ID, and the adapter deletes the corresponding value. Once finished, the call returns to the application. How missing IDs and backend errors are handled depends on the specific operation contract and adapter implementation.

## 7. Summary Table of Operation Flows

| Request from Application | Repository Handling | Template Coordination | Adapter Execution |
|---|---|---|---|
| `save(entity)` | Receives entity and calls storage API | Resolves metadata, keyspace, and ID; coordinates write | Stores value under key in keyspace |
| `findById(id)` | Receives ID and entity type | Resolves keyspace, requests read, and maps result | Retrieves value by key |
| `findByTier(value)` | Parses derived query method | Passes query with keyspace and result type | Finds values matching conditions according to adapter capability |
| `deleteById(id)` | Receives delete request | Resolves keyspace and ID, coordinates delete | Deletes value by key |

The overall flow can be summarized as follows:

```text
Business code
    |
    v
Repository proxy
    |
    v
Repository implementation / query execution
    |
    v
KeyValueOperations
    |
    v
KeyValueTemplate
    |
    v
KeyValueAdapter
    |
    v
Backend (Map or other data store)
```

Read results flow back from the backend through the Adapter and Template, and are then returned by the Repository to the application.

## 8. Extending with Another Adapter

When you want to replace the in-memory Map with another backend, the extension point lies in `KeyValueAdapter` and the configuration that creates the corresponding `KeyValueTemplate`/repositories. A custom adapter needs to address the following responsibilities:

1. Map Spring Data's keyspace and key to identifiers in the backend.
2. Implement read, write, existence check, delete, and count operations according to the adapter contract.
3. Interpret or forward queries sent down by the Template; clearly define which condition types the backend supports.
4. Translate backend errors into errors appropriate for the data access layer and maintain consistent error reporting.
5. Handle results so the Template can map them back to the requested entity type.

Once you have an adapter, infrastructure configuration must supply that adapter to the Template and wire the repository factory to the corresponding Template. Exact configuration class names and bean registration styles depend on the integration module and Spring Data version in use.

Implementing just a few `put` and `get` operations should not be considered sufficient for a complete adapter. You must also account for queries, deletes, counts, keyspace enumeration, behavior when a key does not exist, and error handling. If the backend does not support a given query capability, that limitation must be reflected clearly in the adapter and repository design.

## 9. How to Identify Which Layer Has an Error

When a repository operation does not produce the expected result, you can trace down the dependency chain:

| Symptom | Layer to Check First | What to Verify |
|---|---|---|
| Repository is not created | Repository configuration/factory | Repository enabling config, package scanning, and registered adapter/Template |
| Reading does not find a recently saved record | Entity metadata and Template | Actual ID, keyspace, entity metadata, and whether values passed on save/read match |
| Derived query returns no results | Query execution and adapter | Property name, parsed condition, how the adapter interprets queries, and data in the keyspace |
| Backend reports an error on read or write | Adapter | Connection, data types, backend operations, and exception mapping |
| Result has the wrong entity type | Template and mapping | Requested domain type, metadata, and result conversion |

Checking layer by layer helps isolate the root cause. For instance, if `findById` does not find a record, verify the keyspace and ID before concluding that the adapter lost data. If CRUD works but derived queries fail, inspect how the query is passed down to the adapter.

## 10. Limitations to Understand When Using MapKeyValueAdapter

`MapKeyValueAdapter` is useful for learning, testing, and temporary in-memory data scenarios. Data in the Map does not automatically become durable after the process stops. Restarting the application typically means the Map state from the previous process is gone.

Data lifecycle is tied to the lifecycle of the adapter and the Map it uses. When the application initializes the KeyValue infrastructure, the adapter is ready to receive operations from the Template; while the application runs, save, read, update, and delete operations modify the Map state. When the process terminates, in-memory state is not automatically written out as durable data. A fresh startup creates a fresh in-memory state unless the application has its own data-loading mechanism.

Beyond durability, characteristics such as sharing data across multiple instances, concurrent synchronization, indexing, optimized querying, transactions, and scalability all depend on the adapter/backend. Do not generalize the behavior of the Map adapter into a universal guarantee of all of Spring Data KeyValue.

The Repository → Template → Adapter architecture allows swapping backends while preserving most of the application-layer API, but it does not make backends equivalent. When changing adapters, re-evaluate query semantics, performance, durability, consistency, and error handling.

## 11. Takeaways

- Repositories are the domain-oriented API used by the application; Spring Data creates proxies to connect calls to the corresponding execution logic.
- `KeyValueTemplate` implements `KeyValueOperations`, coordinates operations, and uses metadata to work with keyspaces, IDs, and entity types.
- `KeyValueAdapter` is the communication boundary with the backend. `MapKeyValueAdapter` is an implementation that stores data in an in-memory Map.
- Write, read, query, and delete operations all flow through the chain Repository → Template → Adapter.
- The adapter determines actual storage characteristics. The Map adapter is suitable for learning and testing, but does not provide data durability after the process exits.
