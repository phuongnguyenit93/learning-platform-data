# Nested Properties, Collections, and Path Access Limitations

An entity in Spring Data KeyValue can describe an object graph consisting of simple properties, nested objects, and collections. When designing queries, distinguish three things: how the Java model represents data, how Spring Data parses property names, and how far the adapter's query engine can execute that kind of access. A path that is valid in the object model does not necessarily have identical query semantics across all adapters.

For example, a customer has an address and a list of tags:

```java
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private Address address;
    private List<String> tags;
    private List<OrderLine> lines;

    // Constructors, getters, and setters omitted.
}

public class Address {
    private String city;
    private String postalCode;

    // Constructors, getters, and setters omitted.
}

public class OrderLine {
    private String sku;
    private int quantity;

    // Constructors, getters, and setters omitted.
}
```

In this model, `Customer` is an entity with an ID and a keyspace. `Address` and `OrderLine` are objects referenced by the entity; they do not automatically become independent entities merely by being declared as Java classes. `tags` and `lines` are collections belonging to the customer's object graph.

## Simple Properties and Nested Properties

Simple properties like `name` can be accessed directly by property name. With nested properties, each segment of the path represents one step from parent object to child object:

| Path | Meaning |
|---|---|
| `name` | Customer name |
| `address` | Address object |
| `address.city` | City inside the address |
| `address.postalCode` | Postal code inside the address |
| `lines` | Collection of order lines |
| `lines.sku` | The SKU property of an order-line element, if the query engine supports traversing collections this way |

The path `address.city` describes reading the `city` property on the `Address` object referenced by `Customer.address`. It does not mean Spring Data automatically creates a separate keyspace for addresses. Within an aggregate, nested objects are usually managed alongside the root entity; exact lifecycle and storage behavior depend on the adapter.

If `address` is `null`, you cannot continue reading `city` as when the object exists. When writing queries or handling results, clearly define whether missing data counts as a non-match, a default value, or a state requiring special handling. Do not assume every query engine handles path traversal through null values identically.

## Property Paths in Derived Queries

Spring Data parses repository method names into query parts. When a property name contains multiple words or could be ambiguous, an underscore can explicitly mark boundaries between segments of a property path.

Example repository for customers:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByName(String name);

    List<Customer> findByAddress_City(String city);
}
```

`findByName` references a direct property. `findByAddress_City` expresses the path from `Customer.address` to `Address.city`. The underscore helps the parser recognize the intended boundary, especially when a property name could be segmented in more than one way.

Method names are parsed using metadata and Spring Data's naming conventions. The fact that the parser recognizes a property path does not automatically guarantee the adapter can execute every query type over that path. Query capabilities also depend on the query creator, query engine, and backend in use. Therefore, verify execution behavior with integration tests against the actual adapter.

## Collections and Query Semantics

Collections can represent multiple values of the same type or multiple child objects. With `Customer.tags`, the application might need to find customers having a specific tag. With `Customer.lines`, the application might need to find customers with at least one order line carrying a certain SKU.

Those questions have distinct semantics:

- Does the collection contain a specific element?
- Does any element satisfy the condition, or must all elements satisfy it?
- Is the collection strictly equal to a given set of values?
- Does element order matter?
- Are duplicate elements allowed?

A property name like `tags` or `lines` only identifies the collection to access. It does not by itself define the comparison operation. Keywords such as `Containing`, `In`, or other comparisons may be supported for certain property types and query engines, but do not infer that all adapters share identical behavior for nested collections.

The example below illustrates business intent:

```text
Find Customers whose tags contain "priority"
Find Customers that have at least one OrderLine with sku = "SKU-42"
```

For a collection of simple values, a query engine might offer a membership check. For a collection of objects, the query must also define how to iterate elements and apply conditions to each element. A path such as `lines.sku` might be recognized by the parser without the backend necessarily supporting the corresponding "exists an element matching condition" predicate.

When collection query requirements exceed the adapter's capabilities, consider these options:

1. Read the entity by ID and filter the collection in the application, if data volume is small and the cost of reading the full entity is acceptable.
2. Store child objects as separate entities if they have independent lifecycles, identifiers, or query needs.
3. Use a backend or query mechanism that explicitly supports querying nested collections.
4. Maintain a derived query property if business rules allow it and the application can update that property consistently.

Avoid reading everything and filtering in the application when a collection can grow without bound. This increases data transfer, memory consumption, and processing time; it can also produce inconsistent results if data changes between reading and processing.

## Aggregate Model or Separate Entities?

A nested object is usually appropriate when it belongs to the lifecycle of the root entity. For example, a current shipping address can be part of a customer profile. In that case, updating the customer can update the address within the same object graph.

Conversely, a child object should be considered for extraction into a separate entity when it:

- Has a stable identifier and is referenced by multiple other entities.
- Has an independent lifecycle, created or deleted on its own.
- Has a large data volume or is updated more frequently than the root entity.
- Needs to be queried directly by its own properties.
- Requires pagination or result limits independent of the root entity.

For example, if a customer has thousands of historical orders and the application frequently searches orders by status, keeping all orders in a nested collection can make reading and updating the customer profile expensive. Extracting `Order` into an entity with its own keyspace and ID lets you query orders independently, though the application must manage links and lifecycles between customers and orders.

Splitting entities also changes operation boundaries. Updating a customer and an order may become two separate save operations. If business rules require both changes to be atomic, an appropriate backend and transaction mechanism are needed; the key-value abstraction does not provide that guarantee on its own.

## How Does the Map Adapter Store Object Graphs?

With `MapKeyValueAdapter`, data is held in an in-process map. You can picture each keyspace containing key-value pairs where the value is the stored object. Nested properties and collections belong to the value's object graph; they do not automatically become independent keys or separate indexes just because a property path exists.

This has several consequences:

- Reading an entity by ID can return an object containing its nested properties and collections.
- The ability to find entities by nested properties depends on the configured query engine, not solely on whether Java objects have corresponding getters.
- The Map adapter does not automatically maintain durable indexes for individual collection elements.
- Data in the map is tied to the process lifecycle; object graphs are not automatically restored after the process terminates.

Do not treat the Java object graph structure as a universal physical model across all adapters. A document-oriented backend may store nested objects as a document structure; a simple key-value backend may store a blob or single serialized object; another backend may require custom serialization or mapping. The same entity does not imply the same storage representation or the same query capabilities.

## Path Access Limitations

A property path is a way of expressing navigation in the object model. It is not a universal query language guaranteed to behave identically on every backend. When working with nested paths, verify the following limitations:

| Case | Question to Verify |
|---|---|
| Path through nested objects | Does the query engine support reading properties across each level? |
| Intermediate value is `null` | Is the condition treated as a non-match, or does it throw an error? |
| Collection of simple values | Are membership, set, or size checks supported? |
| Collection of objects | Are element iteration and existential conditions on elements supported? |
| Collection nested inside collection | Are multiple traversal levels supported, or is custom handling needed? |
| Ambiguous property names | Can the parser resolve the property path unambiguously? |
| Non-existent property path | Is the error detected at repository initialization or at query execution time? |
| Values with mixed types | Does the backend compare by Java types, serialized representations, or custom rules? |

Spring Data KeyValue query APIs provide an abstraction for search operations, but they do not turn every adapter into a system with full support for joins, projections, nested array queries, aggregations, or indexes. If your application requires those capabilities, check your backend documentation and test queries against the exact adapter version.

Guidelines to avoid pitfalls:

1. Use exact Java property names and prefer explicit property paths when ambiguity exists.
2. Keep nested objects structurally stable; avoid changing property types without evaluating query impact.
3. Explicitly clarify collection semantics: membership, any, all, equality, or ordering.
4. Test null cases, empty collections, duplicate elements, and missing data.
5. For performance-critical queries, measure at a data scale close to production.

## Example of Testing Query Behavior

A test dataset should cover varied states to uncover path limitations:

| Customer | address.city | tags | lines |
|---|---|---|---|
| C-01 | Hanoi | priority, retail | SKU-42, SKU-77 |
| C-02 | Da Nang | retail | SKU-10 |
| C-03 | null | priority | Empty collection |
| C-04 | Hanoi | Empty collection | SKU-42 |

With this dataset, you can test step by step:

- Does searching by `address.city` return C-01 and C-04?
- How is the case where `address` is null handled?
- Does searching for tag `priority` return C-01 and C-03?
- Does searching by SKU work when the SKU sits inside an element of `lines`?
- Is an empty collection distinguished from a non-existent collection or a null value?

The table above illustrates input data and business expectations; exact query syntax should be adapted to your adapter's capabilities. Do not use results from one adapter to conclude that all Spring Data KeyValue adapters behave identically.

## Conclusion

Nested properties and collections allow entities to model business data close to the application's object structure. Property paths express navigation such as `address.city`, while collections require defining clear membership or element-traversal semantics. Spring Data's path-name parsing and the adapter's query execution are two separate layers. When designing your model, choose appropriate aggregate boundaries, verify the actual query engine, and test null values, empty collections, multi-level nesting, and performance limits.
