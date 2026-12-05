# Relationships Between Keys, Values, Keyspaces, Entities, and Repositories

Spring Data KeyValue provides an abstraction layer for applications to work with data using the key–value model. Instead of describing data with tables, rows, and relationships as in a relational database, this model organizes data into named groups, each containing key–value pairs.

In a Spring application, these concepts are connected through entity mapping, `KeyValueTemplate`, `KeyValueAdapter`, and repositories. Entities describe business objects; metadata identifies the keyspace and identifier property; the template coordinates operations; and the adapter translates those operations into concrete storage. Repositories provide a domain-level interface so application code does not have to manage individual key–value pairs manually.

## The Key–Value Model

The logical structure of a key-value store can be visualized as follows:

| Component | Role | Example |
|---|---|---|
| Keyspace | Namespace grouping values of the same group | `products` |
| Key | Identifies a value within a keyspace | `p-100` |
| Value | Content stored under that key | A `Product` object |

In the example above, the logical address of the product is the pair `(products, p-100)`. The keyspace separates data groups; the key identifies an element within the group; and the value holds that element's data.

The key is typically taken from the entity's identifier property. Therefore, the same key can appear in two different keyspaces while still representing two distinct elements. For example, `(products, 100)` and `(customers, 100)` belong to two separate namespaces. Conversely, if two entities share the same keyspace and generate the same key, they may contend for the same storage slot. Keyspace selection and ID generation rules must be designed consistently.

Keyspace is a logical concept in Spring Data KeyValue. Depending on the adapter, it may be mapped to a map, a collection, a prefix in a physical key, or another storage structure. You should not assume a keyspace always corresponds to a table or a specific physical structure.

## How Entities Connect to Keyspaces and Keys

An entity is a Java class representing the business data the application wants to store. Spring Data reads entity metadata to learn which property is the ID and which keyspace the entity belongs to.

- `@Id` marks the identifier property. The value of this property is used as the key when storing the entity.
- `@KeySpace` can explicitly declare the keyspace at the class level.
- If no keyspace is declared explicitly, the keyspace is determined by the configured metadata/resolver mechanism.
- The remaining business properties form the content of the value. How the object is converted into a specific storage representation depends on mapping and the adapter.

Example of a product entity:

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    // Constructors, getters, and setters are omitted.
}
```

With this metadata, a `Product` object with ID `p-100` is located in the `products` keyspace under key `p-100`. The `name` and `price` fields form the value data. The `@KeySpace` annotation does not create a separate data store; it supplies information so Spring Data can determine the namespace for the entity.

When changing a keyspace name, the application may start looking up data in a different namespace. Old data may still remain in the previous namespace. Therefore, changing a keyspace in a system that already holds data should be treated as a change in how data is addressed and requires an appropriate migration plan.

## From Entity to Storage

The components participating in the storage flow each have distinct responsibilities:

| Component | Responsibility |
|---|---|
| Entity | Describes business data and provides the ID property |
| Mapping context and persistent metadata | Reads metadata, determines ID, entity type, and keyspace |
| `KeyValueRepository` | Provides domain-level operations such as saving, finding, and deleting entities |
| `KeyValueTemplate` | Coordinates key-value operations via the `KeyValueOperations` API |
| `KeyValueAdapter` | Translates logical operations into operations on a concrete data store |
| Data store | Holds keyspaces, keys, and values according to the adapter's implementation |

When the application saves a product through a repository, the high-level processing flow proceeds as follows:

1. The repository receives the `Product` object.
2. Mapping metadata determines the entity type, ID property, and the `products` keyspace.
3. `KeyValueTemplate` coordinates the save operation with the corresponding key and value.
4. `KeyValueAdapter` writes the value to the location identified by the keyspace and key.

When reading data, the flow runs in reverse: the adapter retrieves the value by keyspace and key; the template together with mapping converts the result into the entity requested by the application.

```mermaid
flowchart TD
    A["Product entity"] --> B["Mapping context"]
    B --> C["Resolve keyspace and ID"]
    D["ProductRepository"] --> E["KeyValueTemplate"]
    C --> E
    E --> F["KeyValueAdapter"]
    F --> G["Data store"]
    G --> H["keyspace: products"]
    H --> I["key: p-100"]
    I --> J["value: Product data"]
```

The diagram illustrates logical relationships. The concrete adapter determines how data is represented and stored on the backend.

## Repository and KeyValueTemplate

Repositories and templates both operate on the key-value model, but they serve two different levels of usage.

A repository lets the application work with entities through a domain-oriented interface. For example:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByName(String name);
}
```

The `Product` type parameter specifies which entity the repository manages; `String` specifies the ID type. Spring Data uses `Product`'s metadata to derive the keyspace and map the ID to a key. The `findByName` method illustrates declaring a property-based query by method name convention when the active configuration's query mechanism supports that condition.

`KeyValueTemplate` provides a direct manipulation API through `KeyValueOperations`. This component is suitable when you need finer control over key-value operations or when building a processing flow that a repository interface does not express conveniently. Repositories typically build on top of the underlying key-value abstractions, so both usage patterns can share the same mapping context and adapter.

| Criterion | Repository | `KeyValueTemplate` |
|---|---|---|
| Abstraction level | Entity and domain | Key-value operations |
| How it is called | Via a repository interface | Via the operations/template API |
| Best suited when | You need CRUD and entity-oriented queries | You need direct operations or customized access flows |
| Storage dependencies | Metadata, query mechanism, and adapter | Mapping, operations, and adapter |

The template is not a standalone data store. It is a coordination layer. The adapter is the component that connects the abstraction to actual storage. If a repository and a template need to see the same data, they must be configured to share the same adapter and corresponding mapping configuration.

## The Adapter Decides How Data Is Stored

`KeyValueAdapter` is the boundary between the Spring Data KeyValue API and the backend. The adapter receives operations such as write, read, check existence, or delete by keyspace and key, and executes them using the mechanisms provided by the backend.

With `MapKeyValueAdapter`, data is held in process memory. Its logical structure can be imagined as a map of keyspaces, where each keyspace contains key–value pairs. This is a mental model to understand how it works; the concrete internal structure belongs to the adapter implementation.

An adapter for another backend can map the same entity and keyspace to a different physical structure. Thanks to this abstraction, repositories and most domain code can remain unchanged when swapping adapters, though query capabilities, performance, consistency, and durability still depend on the new backend.

## Data Lifecycle with the Map Adapter

The Map adapter is useful for learning examples, testing, and scenarios where data only needs to exist while the process is running. However, data in a map does not automatically become durable data:

- Data resides in process memory; when the process stops or restarts and the map is recreated, previous data is gone.
- Each application instance has its own memory space. Multiple replicas do not automatically share the same map.
- Continuously growing data consumes more memory. Applications must have appropriate strategies to bound, delete, or recreate data.
- You should not assume transactions, distributed locks, TTL, indexes, or query guarantees like in a database management system. Such characteristics must be verified against the active adapter and backend.

Deleting an entity targets the corresponding key–value pair according to the entity's metadata. Deleting an entire keyspace, cleaning up expired data, or recovering from failures depends on the API and capabilities of the concrete adapter. With the Map adapter, the lifecycle of data is tied to the lifecycle of the in-memory map.

## How to Think About Design

When modeling an entity for Spring Data KeyValue, answer these questions in order:

1. Which data group does the entity belong to? Choose a keyspace reflecting that group and keep its name stable throughout the data lifecycle.
2. Which property uniquely identifies an entity within the keyspace? Mark that property with `@Id` and ensure ID generation rules do not cause collisions.
3. Which fields make up the value? Choose data types and mapping rules compatible with the adapter.
4. At what level does the application need to operate? Use a repository for entity-oriented operations; use `KeyValueTemplate` when you need the direct key-value API.
5. How long does the data need to exist and across how many instances should it be shared? Choose an adapter whose durability and sharing scope meet those requirements.

A common design mistake is treating a key as a global identifier while ignoring the keyspace. Always consider the `(keyspace, key)` pair when analyzing where data lives. Another mistake is assuming the repository determines data durability; in reality, the repository only provides the access interface, while the adapter and backend decide where data is stored and how long it persists.

Once you understand the relationships among entities, keyspaces, keys, values, repositories, templates, and adapters, you can trace the data flow from the domain layer to the backend. This also lays the foundation for practicing Map-based storage, writing queries, swapping adapters, and evaluating in-memory storage limits in subsequent lessons.
