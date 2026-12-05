# Stored Object Model and Aggregate Root Boundaries

Spring Data KeyValue provides a data-access model built around key–value pairs. When designing an application, you need to clearly determine which objects are stored, which keys identify them, and which related objects belong within the same business boundary. These decisions directly shape how keyspaces are organized, how `KeyValueTemplate` or repositories are used, and the cost of reading and updating data.

In this lesson, **aggregate root** follows the Domain-Driven Design (DDD) concept: an object that has identity and is responsible for enforcing consistency rules inside an aggregate. This is a domain-design boundary. Spring Data KeyValue handles mapping and storing objects, while deciding which aggregate forms a business unit remains part of the application's domain model.

## 1. From Domain Object to Key–Value Pair

A key-value store can be envisioned through three components:

- **Keyspace** is the logical region containing data items of the same type or purpose.
- **Key** is the identifier used to locate an item within a keyspace.
- **Value** is the data stored under that key. Depending on the adapter, the value may be kept as an object, converted, or serialized into another representation.

For example, an order can be addressed by the pair `(orders, ord-104)`:

```text
Keyspace: orders
Key:      ord-104
Value:    Order {
            id: "ord-104",
            customerId: "cus-17",
            status: "PAID",
            lines: [...]
          }
```

The keyspace-and-key pair is a logical description. The physical key format, value encoding, and index organization depend on the adapter and storage configuration; do not assume every backend concatenates them into a string such as `orders:ord-104`.

In the Spring Data KeyValue model, the mapping context reads domain class metadata to identify persistent entities and persistent properties. The adapter executes operations against the data store. `KeyValueTemplate` provides a template-level API, while repositories provide a more domain-oriented API for each object type.

## 2. Mapping Keyspace and Identifier

Two essential pieces of information when mapping an object are the keyspace and the ID:

| Component | Role | Typical representation |
|---|---|---|
| Keyspace | Logical group containing objects | `@KeySpace` on the class |
| ID | Identifies an object within the keyspace | `@Id` on the identifier property |
| Remaining properties | Contents of the value | Properties of the persistent entity |

The example below models an order as an independently stored object:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

import java.util.List;

@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
    private OrderStatus status;
    private List<OrderLine> lines;

    // Constructors, getters, and domain behaviors omitted.
}
```

`@KeySpace("orders")` places the `Order` class in the `orders` logical keyspace. `@Id` marks the order's identifier property. When the application looks up an order by ID, the object type together with mapping metadata allows Spring Data to identify the exact data region to access.

An ID must remain stable throughout the object's lifecycle. If an ID is only unique within a single keyspace, the full identity of the data item is the pair `(keyspace, id)`. For example, `ord-104` in `orders` is not necessarily the same item as `ord-104` in another keyspace. How IDs are generated — UUID, business code, or a dedicated allocator — should be decided at the application level based on domain requirements and backend capabilities.

Avoid using a mutable property such as a display name or status as the ID. Changing those properties should update the contents of the value rather than altering the object's identity.

## 3. Aggregates and Aggregate Roots

An aggregate is a group of objects modified under the control of an aggregate root. The aggregate root has its own identity and serves as the entry point for external components to request state changes on the aggregate. Child objects can be internal entities or value objects; they do not necessarily have their own keyspace or repository.

Consider an order model:

```mermaid
flowchart TB
    subgraph ORD["Order aggregate — orders keyspace"]
        O["Order — aggregate root"]
        L1["OrderLine — order line"]
        L2["OrderLine — order line"]
        O -->|"contains and manages"| L1
        O -->|"contains and manages"| L2
    end
    C["Customer — separate aggregate"]
    O -->|"references by customerId"| C
```

In this example:

- `Order` is the aggregate root. It controls order status and rules related to order lines.
- `OrderLine` belongs to the lifecycle of `Order`. An order line only has meaning within its enclosing order, so the application modifies order lines through `Order`'s behavior.
- `Customer` is a separate aggregate because customers have an independent lifecycle and business rules. `Order` stores `customerId` to reference the customer instead of embedding the entire `Customer` object inside the order's value.

Aggregate boundaries cannot be inferred purely from Java nesting relationships. Two classes having a reference relationship does not mean they must be stored together. Conversely, a child class without its own repository can still have rich internal structure and behavior.

### Rules for Choosing Boundaries

When deciding whether an object belongs inside an aggregate, consider the following questions:

1. Which rules must always hold true after a business operation? Objects that must change together to preserve those invariants usually belong to the same aggregate.
2. Can the child object exist independently or be managed by a separate process? If so, it may need to become its own aggregate root.
3. Are the components frequently read and updated together? If so, storing them in the same value can simplify access flows.
4. Is the aggregate at risk of unbounded growth? History lists, logs, or large collections should usually not be embedded indefinitely inside an aggregate root.

An aggregate should be small enough to keep updates predictable, yet large enough to protect the business invariants that must be maintained together. There is no single fixed size suitable for every application.

## 4. Organizing Domain Classes and Repositories

A simple model can represent an order line as a value object inside `Order`:

```java
public class OrderLine {

    private String productId;
    private int quantity;

    // Constructors, getters, and necessary behaviors.
}
```

`OrderLine` does not need `@KeySpace` or its own repository if it is only managed within the order aggregate. The aggregate root can expose behavior to enforce invariants:

```java
public void addLine(String productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be greater than 0");
    }

    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException("Orders can only be modified in DRAFT status");
    }

    lines.add(new OrderLine(productId, quantity));
}
```

Repositories should be declared for aggregate roots:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface OrderRepository extends KeyValueRepository<Order, String> {
}
```

The application layer loads the aggregate, invokes behavior on the root, and saves the root back:

```java
public void addLine(String orderId, String productId, int quantity) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));

    order.addLine(productId, quantity);
    orderRepository.save(order);
}
```

This flow makes it clear where business rules are protected: the service coordinates the operation, while `Order` decides whether the change is valid. The repository is responsible for saving and retrieving the aggregate. Creating an `OrderLineRepository` just to modify a line of an order would open an additional write path that could bypass `Order`'s rules.

When direct template-level operations are needed, `KeyValueTemplate` provides operations such as inserting, finding, and updating objects:

```java
keyValueTemplate.insert(order);

Order loaded = keyValueTemplate.findById(orderId, Order.class);
// Perform valid modifications on loaded.
keyValueTemplate.update(loaded);
```

This snippet assumes `KeyValueTemplate` has been configured with an appropriate adapter and mapping context. Using a template or a repository does not change the aggregate boundaries chosen in the domain model.

## 5. Referencing Between Aggregates

Independent aggregates typically reference each other by ID. For example, `Order` holds `customerId`, while `CustomerRepository` is responsible for loading `Customer` when a use case needs customer information.

This referencing approach has several benefits:

- Avoids embedding a large object graph inside another aggregate's value.
- Allows each aggregate to have its own lifecycle and update pattern.
- Clarifies which data falls under each aggregate root's control.
- Reduces the risk of a save operation accidentally overwriting the state of an independent object.

In return, when data from multiple aggregates is needed, the application must perform the appropriate reads. Key-value stores do not inherently provide joins like relational databases. If a screen requires combined data, the application layer can load each aggregate, build a DTO, or maintain a dedicated read model as needed.

Referencing by ID also does not automatically guarantee cross-aggregate consistency. For example, deleting a customer can turn `customerId` in an order into a dangling reference. Rules for handling that situation must be designed at the business level: disallow deletion, mark as inactive, store a snapshot of essential information, or use a multi-step update workflow.

## 6. Consequences of Storing an Aggregate as a Value

Storing the aggregate root together with its child objects in one value lets you read all required data in a single key-based access. This works well when the components are typically used and modified together.

However, each update may have to process the aggregate's entire value, depending on the adapter. Oversized aggregates increase the cost of reading, writing, converting, or serializing. Two threads updating the same aggregate concurrently can also overwrite each other's changes if the adapter does not provide appropriate concurrency control.

Therefore, evaluate the following characteristics of the adapter in use:

| Characteristic | Question to verify |
|---|---|
| Value representation | Does the adapter keep objects, convert, or serialize data? |
| Atomicity | Is a value write atomic per key? |
| Concurrency | How are two concurrent updates to the same key handled? |
| Querying | Can it search by non-ID properties, and which indexes are needed? |
| Transactions | Are transactions or rollbacks supported? To what scope? |
| Durability | Does data survive restarts or span multiple instances? |

These capabilities are not identical across all key-value adapters. Do not infer transaction support, concurrency locking, property-based querying, or durability simply from the fact that the application uses `KeyValueTemplate` or `KeyValueRepository`.

## 7. Notes on In-Memory Map Adapters

A `Map`-based adapter is useful for learning the KeyValue model, experimenting with mapping, or building a simple in-process data store. However, when data resides only in JVM memory:

- Data is typically lost when the process stops or restarts.
- Separate application instances have separate memory spaces unless another sharing mechanism is configured.
- You cannot assume backup, replication, crash recovery, or durable persistence.
- Concurrency and atomicity behavior depend on the specific Map structure and adapter.

Accordingly, Map-backed storage is suitable for examples, testing, or transient process-scoped data. If data is a source of truth that must persist long-term, select a backend whose durability and operational guarantees match the application's requirements.

## 8. Common Design Pitfalls

**Creating a repository for every class.** Having a Java class does not mean it needs an independent repository. Repositories for child objects can open write paths that bypass the aggregate root.

**Embedding every related object.** Embedding `Customer`, transaction history, and large datasets into `Order` causes the value to grow rapidly and makes simple updates expensive. Distinguish data belonging to the aggregate from data that is merely referenced.

**Using business attributes as keys.** Names or statuses can change and are unsuitable as long-lived identifiers. Choose stable IDs.

**Assuming repositories enforce invariants automatically.** Repositories provide storage operations. Rules such as positive quantities or disallowing edits on shipped orders must be enforced in the aggregate root's domain behavior.

**Assuming all adapters share the same guarantees.** A common API does not give different backends the same capabilities for queries, transactions, concurrency, or durability. Verify adapter characteristics before relying on them in your design.

## 9. Reviewing the Model Before Implementation

For each type of data to be stored, you should be able to answer clearly:

1. Which class is the aggregate root and why?
2. What is the root's keyspace? How is the ID generated and kept stable?
3. Which objects belong inside the root's value, and which are independent aggregates?
4. By which IDs do aggregates reference one another?
5. Which behaviors protect invariants when adding, modifying, or removing child objects?
6. What does the current adapter guarantee regarding queries, concurrent writes, transactions, and durability?

When these answers are consistent, the storage model reflects the business boundaries. Spring Data KeyValue then serves to map and execute key-value operations over a clearly designed model.
