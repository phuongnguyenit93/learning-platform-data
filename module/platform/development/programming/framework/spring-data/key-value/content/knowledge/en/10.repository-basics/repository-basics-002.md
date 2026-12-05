# Choosing CrudRepository or KeyValueRepository Based on Your Needs

In the **SPRING_DATA_KEY_VALUE** module, repositories help an application work with entities stored in a keyspace through Spring Data. When declaring a repository, two interfaces are commonly mentioned: `CrudRepository` and `KeyValueRepository`. They have an inheritance relationship: `KeyValueRepository` is the interface dedicated to the KeyValue storage model and inherits the common CRUD contract from `CrudRepository`.

Therefore, these are not two completely separate CRUD API sets. `CrudRepository` describes create, read, update, and delete operations at the general Spring Data level; `KeyValueRepository` explicitly indicates that a repository belongs to the KeyValue ecosystem so the corresponding repository infrastructure can recognize and configure it. When creating a concrete repository for Map-backed storage, the standard choice is `KeyValueRepository`. When you want application-layer code to depend only on the common CRUD contract, you can design services or abstractions based on `CrudRepository`.

## 1. CrudRepository Provides the Common CRUD Contract

`CrudRepository<T, ID>` belongs to Spring Data Commons. It defines basic operations on an entity of type `T` with an identifier of type `ID`, without tying itself to a specific backend.

Commonly used methods include:

| Method | Purpose |
|---|---|
| `save(entity)` | Saves a single entity |
| `saveAll(entities)` | Saves multiple entities |
| `findById(id)` | Finds an entity by ID, returning `Optional<T>` |
| `existsById(id)` | Checks whether an ID exists |
| `findAll()` | Reads all entities, returning `Iterable<T>` |
| `findAllById(ids)` | Reads entities by a collection of IDs |
| `count()` | Counts the number of entities |
| `deleteById(id)` | Deletes by ID |
| `delete(entity)` | Deletes the given entity |
| `deleteAll()` | Deletes all entities within the repository scope |

Example of an interface declared directly using the common contract:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerCrudRepository
        extends CrudRepository<Customer, String> {
}
```

This declaration describes a CRUD repository for `Customer` with a `String` ID. `CrudRepository` itself does not specify whether data will be stored using Map, JPA, Redis, or another backend. Creating the implementation and registering the repository depend on the corresponding Spring Data module and store configuration.

## 2. KeyValueRepository Represents a Spring Data KeyValue Repository

`KeyValueRepository<T, ID>` belongs to Spring Data KeyValue and inherits the CRUD contract from `CrudRepository<T, ID>`. This interface explicitly expresses the intent to use the repository with a key-value data store.

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

The repository above provides CRUD operations such as `save`, `findById`, `findAll`, `count`, and `deleteById` through inheritance. The application does not need to redeclare those methods.

In Map repository configuration, Spring Data Map uses the repository infrastructure designed for KeyValue. For example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class MapRepositoryConfiguration {
}
```

`CustomerRepository` located in the scanned package will be registered with the specified template. Using `KeyValueRepository` helps declare the exact repository type expected by the Spring Data KeyValue/Map configuration.

## 3. Inheritance Relationship Between the Two Interfaces

The relationship can be visualized as follows:

```mermaid
classDiagram
    class CrudRepository~T, ID~ {
        <<interface>>
        +save(entity)
        +findById(id)
        +findAll()
        +deleteById(id)
    }
    class KeyValueRepository~T, ID~ {
        <<interface>>
    }
    KeyValueRepository --|> CrudRepository
```

`KeyValueRepository` inherits the common CRUD contract. Therefore:

- A `KeyValueRepository<Customer, String>` is also a `CrudRepository<Customer, String>`.
- Code that only needs CRUD operations can use the inherited methods without depending on Map adapter details.
- Concrete repository interfaces should still reflect the store they are registered with, especially when using specialized repository scanning such as `@EnableMapRepositories`.

The main difference lies in their role within the Spring Data infrastructure: `CrudRepository` is the common contract; `KeyValueRepository` is the KeyValue store-specific interface. Check the API of the exact Spring Data version in use if your project has custom repository configuration.

## 4. Choosing the Interface for a Concrete Repository

For applications using Spring Data KeyValue and the Map adapter, concrete repositories are typically declared using `KeyValueRepository`:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

This declaration clearly specifies all three parts:

1. `Customer` is the entity type.
2. `String` is the ID type and must match the `@Id` property.
3. `KeyValueRepository` indicates that the repository belongs to the Spring Data KeyValue infrastructure.

If you only declare a concrete interface extending `CrudRepository` directly, do not assume that a specialized KeyValue repository scanner will recognize it. `@EnableMapRepositories` is designed to register repositories for Spring Data Map; use the store-specific interface required by the extension and verify against the running version before changing the inheritance type.

## 5. When to Use CrudRepository at the Application Layer

A service may only need CRUD operations and does not need to know whether the actual backend is Map or another store. In that case, you can depend on the general `CrudRepository` contract or an application-defined interface.

For example, the concrete repository still uses `KeyValueRepository`:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

While the service only uses the common CRUD operations:

```java
@Service
public class CustomerService {

    private final CrudRepository<Customer, String> customers;

    public CustomerService(
            CrudRepository<Customer, String> customers) {
        this.customers = customers;
    }

    public Optional<Customer> findCustomer(String id) {
        return customers.findById(id);
    }

    public Customer save(Customer customer) {
        return customers.save(customer);
    }
}
```

`CustomerRepository` implements the `CrudRepository` contract through inheritance, so the service only needs to see the common CRUD type. In a real application, if there are multiple repositories with the same entity and ID types, configure appropriate bean names or qualifiers so Spring injects the right bean.

Another option is to create an application port owned by the project:

```java
public interface CustomerStore {

    Optional<Customer> findById(String id);

    Customer save(Customer customer);
}
```

The service depends on `CustomerStore`; an infrastructure-layer adapter calls `CustomerRepository` to fulfill it. This approach is useful when you want to keep the domain model independent of Spring Data and be able to swap backends without changing the service.

## 6. Selection Matrix by Need

| Need | Suitable Choice | Reason |
|---|---|---|
| Create a concrete repository for Spring Data KeyValue/Map | `KeyValueRepository<T, ID>` | Represents a store-specific repository and inherits CRUD |
| Only need a shared CRUD contract in application code | `CrudRepository<T, ID>` | Avoids coupling the calling contract to a specific store |
| Want services independent of Spring Data | Application-defined port interface | Exposes only the required business operations |
| Need template- or adapter-specific operations | Inject `KeyValueOperations`/`KeyValueTemplate` in the appropriate layer | The generic CRUD repository does not express every low-level operation |
| Need advanced querying, pagination, or sorting | Choose a repository interface and API supported by the store | `CrudRepository` focuses only on basic CRUD |

In the SPRING_DATA_KEY_VALUE module, the default choice for a Map-backed repository is `KeyValueRepository`. `CrudRepository` remains useful at application boundaries because it is the common contract inherited by `KeyValueRepository`.

## 7. Basic CRUD Through KeyValueRepository

Example of a service using a KeyValue repository:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Customer create(Customer customer) {
        return customerRepository.save(customer);
    }

    public Optional<Customer> find(String id) {
        return customerRepository.findById(id);
    }

    public boolean exists(String id) {
        return customerRepository.existsById(id);
    }

    public void delete(String id) {
        customerRepository.deleteById(id);
    }
}
```

These CRUD operations are inherited from `CrudRepository`. The KeyValue repository does not require the service to know how the underlying Map is organized internally.

## 8. Scope of CrudRepository and What It Does Not Provide

`CrudRepository` focuses on basic CRUD. Do not assume that it automatically provides every capability of a database:

- `findAll()` reads all objects and does not automatically limit the number of results.
- The basic CRUD contract does not guarantee ordered results.
- It does not automatically create secondary indexes for entity properties.
- It does not automatically guarantee pagination, complex filtering, or multi-condition querying.
- It does not automatically provide transactions or rollback for every adapter.
- It does not replace requirements for durability, backup, and synchronization across multiple instances.

If an application needs pagination or sorting, look at the corresponding extended repository interfaces and verify whether the adapter supports them. With the Map adapter, reading all data and filtering or paginating in memory can consume significant heap and time.

## 9. Common Mistakes When Choosing a Repository

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Repository is not registered | Interface is outside the package scan or does not match the repository type recognized by the extension | Check `basePackages` and use `KeyValueRepository` for Map repositories |
| Cannot inject repository | Bean was not created, wrong package scanned, or generic types mismatch | Check `@EnableMapRepositories` configuration and entity/ID types |
| Service is overly coupled to KeyValue | Service calls store-specific APIs directly when only generic CRUD is needed | Depend on `CrudRepository` or an appropriate application port |
| Confusing `CrudRepository` with the repository scanner | Assuming every interface extending `CrudRepository` is recognized by the Map registrar | Distinguish the CRUD contract from the store extension's identifying type |
| Expecting `findAll` to support pagination | Only using the basic CRUD contract | Choose an appropriate paging API and verify adapter support |
| Inconsistent ID type | Generic ID type differs from the `@Id` property type | Synchronize the ID type between the entity and the repository |

When a repository does not work, check in order: the inherited interface, package scan, `keyValueTemplateRef`, entity metadata, and ID type. Do not fix it by randomly swapping interfaces before identifying the cause of repository registration failure.

## 10. Decision Workflow

When creating a repository for an entity in Spring Data KeyValue, follow this sequence:

1. Identify the entity and the type of its `@Id` property.
2. If the repository is managed by Spring Data Map/KeyValue, declare a concrete interface extending `KeyValueRepository<Entity, IdType>`.
3. Configure `@EnableMapRepositories` to scan the correct package and reference the right `KeyValueTemplate`.
4. Use the CRUD methods inherited from `CrudRepository` for routine operations.
5. If a service needs to be store-independent, depend on the common CRUD contract or an application-defined port.
6. If advanced queries are needed, verify adapter capabilities and choose the corresponding API.
7. Test saving, finding, reading all, checking existence, and deleting with the actual adapter.

`CrudRepository` is Spring Data's shared CRUD foundation; `KeyValueRepository` inherits that foundation and explicitly marks the repository as belonging to Spring Data KeyValue. Choose `KeyValueRepository` for concrete repositories using the Map adapter, and use the common CRUD contract at the application layer when you want to reduce coupling to storage details. This structure satisfies repository registration requirements and keeps business code focused on the operations it actually needs.
