# Prerequisites and Progressive Learning Path from Basics to Extensions

Spring Data KeyValue provides an abstraction layer for working with data under the key–value model in Spring applications. In the **SPRING_DATA_KEY_VALUE** module, learners explore how to map entities into keyspaces, perform operations with `KeyValueTemplate`, build repositories, query data, extend adapters, and manage data lifecycles. The module also practices `Map`-based storage so learners can directly observe how a key-value store works and recognize the durability limits of in-memory data.

This guide identifies the prerequisite knowledge before starting and proposes an incremental learning path. You can use it as a study map: each stage introduces a concept, a hands-on action to take, and signs showing you are ready to move on to the next stage.

## Expected Outcomes

After completing the learning path, you should be able to:

- Explain the keyspace, key, and value model and the role of adapters.
- Declare a domain object with an appropriate identifier and mapping metadata.
- Configure a `Map`-based data store for experimentation.
- Perform save, update, read, search, and delete operations using `KeyValueTemplate`.
- Use repositories to separate data operations from business code.
- Recognize the querying capabilities and limits of the adapter in use.
- Evaluate the lifecycle, durability, consistency, and operational characteristics of a key-value store.
- Identify what must change when migrating from an in-memory adapter to another backend.

## 1. Prerequisites

You do not need to master every storage technology before learning Spring Data KeyValue. Still, a few foundations in Java, Spring, and Spring Data will help you understand the abstraction rather than just copying examples.

| Foundation | What to Know | Why It Is Needed |
|---|---|---|
| Core Java | Classes, objects, constructors, interfaces, generic types, collections, and exceptions | Entities are Java objects; adapters and repositories use interfaces, generic types, and collections to exchange data. |
| Java Collections | Distinguishing `Map`, keys, values, `List`, and `Set`; knowing how to look up, insert, replace, and remove elements | The Map adapter lets you observe directly how data is organized by key. |
| Basic Annotations and Reflection | Knowing that annotations attach metadata to classes or fields | Spring Data reads metadata to recognize object identifiers and keyspaces. |
| Spring Framework | Dependency Injection, beans, `@Configuration`, component scanning, and application configuration | Templates, adapters, and repositories are wired together through the Spring container. |
| Spring Boot | Application configuration, dependency management, and running applications | Helps set up a lab environment quickly and keep Spring Data versions compatible. |
| Spring Data Commons | Repository abstraction, `CrudRepository`, `@Id` identifier, and query methods at a conceptual level | Spring Data KeyValue shares many conventions and abstractions with other Spring Data modules. |
| Data Design | Stable identifiers, boundaries of a data type, and how state is represented | Keyspaces and keys must be designed deliberately to avoid overwrites or hard-to-find records. |
| Operational Basics | Process lifecycle, memory, application restarts, and durable storage | Data in a `Map` lives in process memory by default and can be lost when the process terminates. |

### 1.1. Java and Collections

Make sure you understand that a `Map<K, V>` maps a key of type `K` to a value of type `V`. When inserting an element with an existing key, the previous value may be replaced depending on how it is called and implemented. This property is foundational to understanding key-value save operations.

You should also be comfortable with generic types, such as `CrudRepository<Product, String>`. The first parameter is the domain object type; the second is the identifier type. Without familiarity with generics, repository declarations can look like special syntax even though they are simply parameterized Java interfaces.

### 1.2. Spring and Spring Boot

You should know how Spring creates and manages beans, because repositories must be registered in the application context and data components must be wired properly. Understand the basic roles of `@Configuration`, `@Bean`, and package scanning.

Spring Boot helps configure the application and manage dependencies, though it does not change the core model of Spring Data KeyValue. When practicing, use dependency management aligned with your project's Spring Boot or Spring Data version; avoid mixing arbitrary Spring Data versions together.

### 1.3. Spring Data Commons

Spring Data KeyValue builds on shared abstractions in Spring Data. Understand that a repository is a data access contract, not the data store itself. For example, `CrudRepository<Product, String>` describes CRUD operations for `Product` with a `String` ID; the actual backend is supplied by the KeyValue infrastructure and adapter.

If you have used Spring Data JPA before, keep two things separate: repository syntax may feel familiar, but the storage model and backend capabilities differ. Key-value does not inherently provide relationships, joins, or relational database transaction semantics.

### 1.4. Understanding Data Durability

Before using the Map adapter, distinguish between data living in the memory of a single process and data written to a durable storage system. An application can read back data from a `Map` while the process is still running, but that does not prove the data will remain after the application stops or restarts.

This knowledge is critical for accurately assessing the purpose of Map examples: they are suitable for learning APIs, experimenting, and demonstrating behavior; simply using a repository or template does not turn data in RAM into durable data.

## 2. Understand the Key-Value Model Before Writing Code

A key-value model can be visualized through three components:

| Component | Meaning | Example |
|---|---|---|
| Keyspace | Namespace or group holding entries of the same kind | `customers` |
| Key | Identifier used to look up an entry within a keyspace | `customer-42` |
| Value | Data stored under that key | A `Customer` object with name and email |

The example above can be represented conceptually as follows:

```text
keyspace: customers
  key: customer-42
  value:
    id: customer-42
    name: An Nguyen
    email: an@example.test
```

The keyspace groups data. The key identifies an entry within that group. The value holds the content to be stored. Exact identifier rules and key uniqueness scope depend on how the adapter maps data, so do not assume every backend uses the same internal layout.

Spring Data KeyValue adds several components so the application does not have to manipulate storage structures directly:

- **Entity and mapping metadata:** describe the domain object, identifier property, and the keyspace to which the object belongs.
- **`KeyValueAdapter`:** the layer connecting the KeyValue abstraction to concrete storage. The adapter is responsible for translating abstract operations into backend operations.
- **`KeyValueTemplate`:** high-level API for the application to perform operations with objects and key-value data.
- **Repository:** domain-oriented abstraction allowing business code to call methods such as save, find by ID, or delete without manually coordinating individual adapter calls.

These components relate in this direction: business code calls a repository or template; Spring Data infrastructure uses metadata and the adapter to interact with the data store. When changing adapters, underlying storage can change while parts of the code using the upper abstraction keep a similar structure. However, query capabilities, atomicity, durability, and performance still depend on the new backend.

## 3. Progressive Learning Path from Basics to Extensions

Follow the order below. Each stage builds on the results of the previous stage, helping you pinpoint whether an issue lies in the data model, Spring configuration, template API, or adapter capabilities.

### Stage 1: Define Entity, ID, and Keyspace

Start with a simple Java class such as `Product` or `Customer`. Choose a property as a stable identifier. This identifier must exist when saving the object and be used consistently when reading or deleting the object.

In Spring Data, `@Id` marks the identifier property. `@KeySpace` can be used to specify the keyspace for the object type. Illustrative example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;

    // Constructors, getters, and setters are omitted.
}
```

At this step, make sure you can answer three questions: which object is being stored, which property identifies the object, and which keyspace holds the object. Do not generate a new random value on every save if the goal is to update the same object.

**Exercise:** create two `Product` objects with two different IDs; then try saving two objects with the same ID to observe how the adapter behaves. Record the observed rule rather than assuming all adapters handle this case identically.

### Stage 2: Configure the Map Adapter

Once you have an entity, configure the Map store to observe storage operations without setting up an external data service. For Map repository infrastructure, configuration typically starts with `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
class KeyValueConfiguration {
}
```

Replace the package in the example with the package containing your application's repositories. Exact configuration may vary depending on the version and how you bootstrap Spring Data infrastructure in your project.

The goal of this stage is to understand how the Map adapter acts as the backend for the KeyValue abstraction. While the application runs, data is held in process memory. Verify application context startup and confirm that the repository has been registered as a Spring bean.

**Exercise:** start the application with the Map configuration, inject the repository into a service or test, and perform a simple save operation.

### Stage 3: Use `KeyValueTemplate` to Understand Foundational Operations

Repositories provide an API close to the business domain. Before relying entirely on repositories, explore `KeyValueTemplate` to see clearly what operations the KeyValue abstraction provides.

When instantiated directly for a standalone example, the template can be paired with the Map adapter as follows:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());

operations.insert(product);

Product loaded = operations.findById("product-42", Product.class);

operations.update(product);

operations.delete("product-42", Product.class);
```

This snippet illustrates direct API usage; in a real Spring application, manage the template and adapter with appropriate bean configuration and use the exact library version of your project.

Learn the meaning of each group of operations:

- `insert` adds a new object to the store.
- `update` writes changes for an existing object.
- `findById` looks up an object by ID and target read type.
- `find`, `findAll`, and `count` operations support searching or counting data according to the adapter's query capabilities.
- `delete` removes objects by identifier or supported query criteria.

While practicing, inspect the outcome after each operation. In particular, distinguish insert behavior from update behavior and determine how the adapter responds when an ID does not exist or is already in use.

### Stage 4: Move from Template to Repository

Once you understand the foundational operations, create a repository for the entity. For example:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Then inject `ProductRepository` into a service to use CRUD operations. The repository helps the business layer express intent at the domain data level, while Spring Data handles implementation based on configuration and the adapter.

Understand that the ID type in `CrudRepository<Product, String>` must match the type of the `@Id` property. If the entity's ID is `Long`, the second type parameter of the repository must also be `Long`.

**Exercise:** write a service with operations to create, find by ID, update, and delete products. Keep business logic in the service; let the repository handle data access.

### Stage 5: Searching and Query Methods

After CRUD, extend the repository with query methods based on entity properties. Conceptual example:

```java
List<Product> findByName(String name);
```

Spring Data can parse method names to generate queries by convention. However, query expressiveness and execution still depend on the query engine and adapter. Do not assume all complex query expressions are supported identically across all backends.

When learning queries, increase complexity step by step: look up by a single property, combine conditions, handle empty results, and only then evaluate sorting, pagination, or custom queries if supported by the adapter.

**Exercise:** add a method to search products by name; check results when multiple records share the same name, when no matching record exists, and when data is updated.

### Stage 6: Understand Adapters and Try Extending

Once comfortable with templates and repositories, view the adapter as the boundary between the Spring Data KeyValue API and a concrete backend. The adapter decides how data is read, written, searched, and deleted in the storage system.

If you need to support another data store, study the `KeyValueAdapter` contract, mapping metadata, and the capabilities offered by the backend. Before implementing, list the required operations: storing a value, reading by key, deleting, listing or searching by criteria, and managing keyspaces. Then map each operation against the backend's actual capabilities.

A complete adapter must consistently handle data types, object conversion, keyspaces, IDs, missing data cases, and backend errors. If the backend does not support a certain query type or atomic operation, the adapter cannot create that guarantee on its own merely by exposing the same interface.

**Exercise:** sketch an adapter for a mock backend. Write a mapping table from each abstraction method to backend operations and explicitly list unsupported capabilities. Only implement once you fully understand the contract of the library version in use.

### Stage 7: Object Lifecycle and Data Conversion

When data needs processing before saving or after reading, explore the mapping context, converters, and lifecycle callbacks provided by the active Spring Data stack. For example, an application may need to normalize data, convert a domain type into a type the backend understands, or populate derived information.

Do not place all conversion rules in services or scatter them across multiple repositories. Choose the right extension point in Spring Data or the adapter so rules are applied consistently. Also verify the execution order of callbacks and converters in the actual version before relying on them for critical logic.

**Exercise:** identify a property that needs normalization before saving. Design a centralized conversion point and verify that read-back data has the shape expected by the domain layer.

### Stage 8: Evaluate Durability, Consistency, and Performance

The final stage brings learning examples closer to operational requirements. Examine:

- **Durability:** does data survive or disappear after an application restart? Does the backend write data to disk or a durable storage service?
- **Atomicity:** is a write or update operation guaranteed by the backend to execute as a single unit?
- **Concurrency:** can multiple threads or multiple instances access the same data? Does the adapter ensure thread safety and handle conflicts?
- **Querying:** do lookups use indexes or must they scan many entries? How does query cost change as data grows?
- **Errors:** how does the application detect and handle timeouts, connection failures, malformed data, or backend downtime?
- **Testing:** do tests isolate data between runs? Are duplicate IDs, missing records, and adapter errors tested as well?

Do not infer these guarantees solely from the fact that the application uses `KeyValueTemplate` or `CrudRepository`. They come from the adapter, the backend, and the concrete deployment configuration.

## 4. Consolidated Example: Repository for Product

The following example combines entity, keyspace, ID, and repository concepts. Getters, setters, and constructors are omitted to focus on the core structure.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;
}
```

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByName(String name);
}
```

In this example, `Product` is the domain object type, `products` is the declared keyspace, and `id` is the identifier of each product. `ProductRepository` inherits CRUD operations and declares an additional method to find by name.

When running with an appropriate Map configuration, verify each step in order:

1. Spring creates the repository bean.
2. Save a product and read it back by ID.
3. Update the product and read it back to confirm the new value.
4. Search by name and handle the no-results case.
5. Delete by ID and confirm the product is no longer found.
6. Restart the application and observe whether data in the default Map remains.

The final point clearly distinguishes the data access API from the storage mechanism. The same repository interface can hide backend operation details, yet data durability remains determined by the backend.

## 5. Practice Roadmap and Completion Criteria

| Level | Practice Content | Deliverable | Self-Check Criterion |
|---|---|---|---|
| Basics | Java entity, `@Id`, `@KeySpace` | An entity with a stable ID and clear keyspace | Able to explain the role of each piece of metadata. |
| Foundation | Map adapter configuration | Application bootstraps KeyValue infrastructure | Repository or template is created by Spring and usable. |
| API Usage | `KeyValueTemplate` and CRUD | Save, read, update, delete examples | Able to predict and verify the outcome of each operation. |
| Repository | `CrudRepository` and query methods | Entity-based repository | Business code does not need to manipulate the Map directly. |
| Extension | Adapters, converters, and lifecycle | Adapter design or conversion example | Explicitly identifies extension points and backend limits. |
| Operations | Durability, concurrency, errors, and performance | Storage behavior verification suite | Distinguishes API guarantees from adapter guarantees. |

You can use the checklist below to self-assess before moving on to advanced topics:

- [ ] I can explain the differences between keyspace, key, and value.
- [ ] I can choose a stable ID for an entity and declare the matching ID type in the repository.
- [ ] I can configure and use the Map adapter.
- [ ] I can perform CRUD operations with `KeyValueTemplate`.
- [ ] I can create a repository and understand how Spring Data supplies its implementation.
- [ ] I know that query methods depend on the adapter's querying capabilities.
- [ ] I can explain why in-memory Map data is not durable after the process terminates.
- [ ] I can identify the guarantees that must be verified when swapping adapters or backends.

## 6. Pitfalls to Avoid

**Assuming Spring Data KeyValue is a specific database.** Spring Data KeyValue provides abstractions and integration mechanisms. The adapter decides where data is stored and what characteristics the backend has.

**Assuming a keyspace is a key.** A keyspace groups entries; a key identifies an entry within the store's organization. The two concepts serve different roles.

**Assuming using a repository means data is already durable.** A repository is only a data access API. If the backend is an in-memory Map, data remains subject to memory and process lifecycles.

**Assuming all query methods behave the same across all adapters.** Method name parsing and query execution depend on the integrated query infrastructure. Verify the adapter's actual capabilities.

**Assuming the same interface implies the same semantics.** Two adapters can implement the same contract while differing in atomicity, concurrency, indexing, transactions, durability, and error reporting.

**Assuming arbitrary IDs can be used.** IDs must be stable and match the type declared on both the entity and repository. Inconsistent IDs can cause the application to create duplicate entries or fail to find saved entries.

## 7. What Should You Learn Next?

Once you complete the stages above, choose your next topic based on the problem you want to solve. If you need to understand how Spring Data organizes data, dive deeper into mapping metadata, keyspaces, and IDs. If you need to build applications, practice templates, repositories, and queries. If you need to integrate a custom backend, study the adapter contract, data conversion, and error handling. If you need to evaluate production readiness, focus on durability, concurrency, atomicity, performance, and testing.

With this learning approach, you will understand both the API used by the application and the responsibilities of the adapter and backend. That is the foundation for applying Spring Data KeyValue for its intended purpose, from simple Map examples to a key-value solution integrated into a Spring application.
