# Representing Relationships via Identifiers or Nested Data

## Context

In a Spring Data KeyValue application, an entity is typically stored in a keyspace and located by an identifier key. When a domain model has multiple related objects, such as customers and orders, you need to decide how to represent the relationships between them within the stored values.

Spring Data KeyValue provides entity mapping infrastructure, keyspaces, `KeyValueTemplate`, and repositories for working with key–value data. The key–value model itself does not provide foreign-key constraints or joins like a relational database. Therefore, the application must design relationship storage to match how data is read, updated, and managed over its lifecycle.

Two common representations are storing the identifier of the related object or embedding that object's data inside the current value. Both can be combined when you need a reference to the latest data while still retaining a snapshot from the time a business event occurred.

## Relationships in the Key–Value Model

Suppose a sales application has two types of data:

- `Customer` represents a customer and is stored in the `customers` keyspace.
- `PurchaseOrder` represents an order and is stored in the `orders` keyspace.

An order belongs to one customer, has multiple order lines, and has a shipping address. The domain model can be illustrated with a diagram:

```mermaid
flowchart TD
    C[Customer<br/>customers / customer-42]
    O[PurchaseOrder<br/>orders / order-9001]
    A[AddressSnapshot<br/>shipping address]
    L1[OrderLine<br/>order line 1]
    L2[OrderLine<br/>order line 2]
    O -. customerId = customer-42 .-> C
    O --> A
    O --> L1
    O --> L2
```

The diagram shows two different link styles. The dashed line is an ID-based reference between two independently stored entities. The solid lines represent data embedded inside the order's value.

A keyspace groups values by type or purpose. It does not automatically create referential constraints between two keyspaces. If `PurchaseOrder` stores `customerId = "customer-42"`, the application must look up the corresponding customer itself and decide how to handle cases where that key does not exist.

## Approach 1: Storing the Related Object's Identifier

With this approach, each entity is stored independently. An entity holds the ID of the related entity instead of embedding the entire object inside its value.

For example, `Customer` has its own keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    // Constructors, getters, and setters omitted.
}
```

The order only stores the customer ID:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class PurchaseOrder {

    @Id
    private String id;

    private String customerId;
    private List<String> productIds;
    private String status;

    // Constructors, getters, and setters omitted.
}
```

The example above uses `customerId` and `productIds` as reference data. `Customer` and `PurchaseOrder` are two independent entities; the ID property tells the application to look up the value in the corresponding keyspace.

### Reading Data Across References

When displaying an order alongside customer information, the application performs two lookups. A single `KeyValueOperations` can operate on different entity types via each type's metadata:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class OrderReader {

    private final KeyValueOperations operations;

    public OrderReader(KeyValueOperations operations) {
        this.operations = operations;
    }

    public OrderView getOrder(String orderId) {
        PurchaseOrder order = operations
                .findById(orderId, PurchaseOrder.class)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        Customer customer = operations
                .findById(order.getCustomerId(), Customer.class)
                .orElseThrow(() -> new IllegalStateException("Customer reference is invalid"));

        return new OrderView(order, customer);
    }
}
```

`OrderView` in the example is an application-defined result type. The snippet assumes the entities have corresponding getters and the order ID has been provided. When the customer is not found, the application must choose an appropriate policy: report a data error, display a missing-link state, or invoke another recovery flow.

### Advantages and Costs

ID-based referencing fits when the related object has an independent lifecycle, is shared by many entities, or can change frequently. Customer information is stored only once; when a customer changes their email, orders still point to the same ID and can read the latest details.

In return, building a view that needs data from multiple sources requires additional read operations. If a list contains many orders and each order triggers a separate customer read, the number of accesses can grow rapidly. Design batch reading if the adapter offers an appropriate API, or build a pre-aggregated read model for high-load views.

References can also break. Deleting a customer while orders still hold `customerId` creates orphaned references. Spring Data KeyValue does not automatically enforce foreign keys or cascading deletes across all adapters; the application must define deletion rules and validation checks.

## Approach 2: Embedding Related Data Inside the Value

With embedding, child data is stored as a property of the parent entity. When reading the parent entity, the application receives the nested data as well without looking up another key.

An order can store its shipping address and order lines directly inside:

```java
import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class PurchaseOrder {

    @Id
    private String id;

    private String customerId;
    private AddressSnapshot shippingAddress;
    private List<OrderLine> lines;

    // Constructors, getters, and setters omitted.
}

public class AddressSnapshot {

    private String recipient;
    private String street;
    private String city;
    private String postalCode;

    // Constructors, getters, and setters omitted.
}

public class OrderLine {

    private String productId;
    private String productName;
    private int quantity;
    private BigDecimal unitPrice;

    // Constructors, getters, and setters omitted.
}
```

In this example, `AddressSnapshot` and `OrderLine` are value objects belonging to the order. They do not need their own keyspace or ID if the application always reads, updates, and deletes them together with the order. `customerId` remains a reference to the independent customer entity.

### When Should You Embed?

Embedding data works well when child data is bounded in size, is typically read together with the parent entity, and shares the parent entity's lifecycle. The shipping address at order placement time is a classic example: a customer may later change their default address, yet past orders must still preserve the address used for delivery.

Embedding also reduces lookup counts for screens that frequently display the data together. However, updating any nested portion usually entails rewriting the parent entity in the way supported by the adapter. Steadily growing values can increase read, write, and data-transfer costs.

Avoid embedding an unbounded list or data that is shared and updated independently across multiple parent entities. For example, copying an entire customer profile into every order increases duplication and makes updating current details hard to manage. If historical data at transaction time is required, embed an intentional snapshot and name it clearly, such as `shippingAddressSnapshot`.

## Approach 3: Combining References and Nested Data

Many real-world models require both approaches. An order holds `customerId` to link to the current customer profile while also embedding the recipient name and shipping address at the time of placement.

Example:

```java
@KeySpace("orders")
public class PurchaseOrder {

    @Id
    private String id;

    // Reference to the current customer profile.
    private String customerId;

    // Snapshot for order business needs at the time of placement.
    private String customerNameAtPurchase;
    private AddressSnapshot shippingAddressSnapshot;

    private List<OrderLine> lines;

    // Constructors, getters, and setters omitted.
}
```

When displaying the customer profile, the application can look it up via `customerId`. When reviewing order documents or transaction history, the application uses `customerNameAtPurchase` and `shippingAddressSnapshot` to preserve data as it stood at order placement.

A hybrid model must clearly designate the authoritative source of truth for each purpose. For example, the current contact email comes from `Customer`; the recipient name and address on the order come from the snapshot. Without this clarity, the two copies can diverge and cause confusion during updates.

## Choosing a Representation by Relationship Type

No single representation fits every relationship. Consider cardinality, access patterns, and data lifecycle.

| Relationship type | Use an identifier when | Embed data when |
| --- | --- | --- |
| One-to-one (1:1) | The two objects have independent lifecycles or update permissions | The secondary object always belongs to the primary object and they are always read together |
| One-to-many (1:N) | The list is large, grows unboundedly, or individual items must be accessed independently | The list is small, bounded, and always processed together with the parent entity |
| Many-to-many (N:N) | Both sides exist independently and links can change frequently | Only a small, stable display subset or required snapshot is embedded |

### One-to-One Relationships

A user profile can reference a separate configuration via `settingsId`. If the configuration consists of only a few values always loaded with the profile and has no separate lifecycle, a `Settings` object can be embedded inside `UserProfile`.

If each profile must be guaranteed to correspond to only one configuration, the application must enforce that rule during creation and updates. Keyspaces and keys do not automatically create uniqueness constraints across entities.

### One-to-Many Relationships

For an order with a bounded number of order lines, embedding `List<OrderLine>` is usually natural because order lines belong to the order and are processed together.

For a customer with millions of activity events, avoid embedding the entire history into a single customer value. Instead, store each event with its own ID in a `customer-events` keyspace, with each event holding `customerId`. This supports pagination, lifecycle bounds, and independent processing per event, depending on the adapter's query capabilities.

### Many-to-Many Relationships

For example, a product can belong to multiple categories and a category can contain multiple products. You can store a list of `categoryIds` on the product or `productIds` on the category, but you must establish which side is the primary source of truth. If both sides are stored, every link addition or removal must update both places; a multi-step operation can fail partway through.

When the relationship carries attributes of its own—such as join timestamp, role, or status—consider creating a link entity, such as `CategoryMembership`, with its own ID and keyspace. The relationship then has its own lifecycle and independent business data.

## Querying and Searching Across Relationships

Looking up an entity by ID is the native operation of the key–value model. Finding all orders by `customerId` is a query over a value property, handled by the query engine and adapter if supported.

For example, a repository can express the query intent:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, String> {

    List<PurchaseOrder> findByCustomerId(String customerId);
}
```

Query execution capabilities and performance depend on the query creator, query engine, and adapter in use. With an in-memory Map, filtering by `customerId` may need to scan values. Having a repository method does not imply the system automatically has an index or can join between the `orders` and `customers` keyspaces.

If a relationship query occurs frequently, consider the following options:

- Design keys or keyspaces to support the primary access pattern, if the adapter allows.
- Maintain a secondary lookup structure mapping `customerId` to the necessary `orderId`s.
- Store selected aggregated fields to serve read-heavy screens.
- Build an appropriate adapter or query engine when specialized querying capabilities are needed.

Every secondary lookup structure or aggregated projection introduces update responsibilities. The application must define how to synchronize changes when creating, modifying, or deleting the source entity, as well as how to repair secondary data when an operation only partially completes.

## Lifecycle, Consistency, and Data Deletion

When using ID-based references, determine who owns the data and what happens when an entity is deleted. Common policies include:

- **Restrict:** reject deleting an entity that is still referenced.
- **Application-level cascade:** find and delete dependent data following a defined workflow.
- **Soft delete:** mark the entity as inactive while keeping it so historical references can still resolve.
- **Preserve historical references:** do not delete data needed for documents or auditing; optionally store a snapshot at the time of occurrence.

With embedded data, the lifecycle generally follows the parent entity. Deleting an order removes both the captured address and the order lines when the entire order value is deleted. If a nested object is also used elsewhere, reconsider embedding because updating one copy does not update the remaining copies.

Multi-entity update operations warrant careful attention. For example, creating an order and updating a per-customer order index are two separate writes. If the second write fails, the system may have the order without the corresponding index entry. The in-memory Map adapter does not automatically provide multi-entity transactions or recovery mechanisms for this flow. With other adapters, explicitly check what transaction, atomicity, and consistency guarantees the adapter actually provides.

A multi-step write process should define operation ordering, error handling, safe retries, and ways to detect drift. Reconciliation jobs can find orphaned references or rebuild secondary indexes from source data if scale and storage capabilities allow.

## Performance and Scalability

Choosing between references and embedding directly affects read and write costs:

| Criterion | ID reference | Nested data |
| --- | --- | --- |
| Reading a single independent entity | One key-based read | Requires reading the enclosing parent entity |
| Reading a group of related data | May require multiple lookups | Usually reads in a single value |
| Updating a shared object | Updates one source entity | May require updating multiple copies |
| Value size | Smaller, split per entity | Grows with embedded data |
| Querying child items independently | Easier when they have their own keys | Depends on nested-value query capabilities |
| Risk of orphaned references | Yes | Lower for data genuinely tied to parent lifecycle |

With the Map adapter, keep in mind that data resides in process memory. Large values or many records not only increase processing cost but also consume application memory. Filtering by property may also scan multiple values instead of using a dedicated index.

Avoid optimizing by embedding or duplicating everything up front. Start from dominant read/write operations, estimate item counts and change rates, and then measure costs on the actual adapter. If the backend changes, re-evaluate assumptions around querying, value size, consistency, and durability.

## Workflow for Designing a Relationship

When modeling relationships in a Spring Data KeyValue application, you can follow these steps:

1. Identify independent entities and their stable identifiers.
2. Determine whether child data has its own lifecycle or always travels with the parent entity.
3. List common read operations: lookup by ID, reading along with related data, property filtering, or pagination.
4. Choose ID storage, embedded values, or a combination for each relationship.
5. Designate the authoritative data source if the same information appears in multiple places.
6. Design behaviors for creation, update, deletion, and invalid references.
7. Verify querying capabilities, atomicity, performance, and durability of the adapter in use.

For the order example: `Customer` is an independent entity, so orders hold `customerId`; `OrderLine` shares the order's lifecycle, so it is embedded; the shipping address is a historical snapshot, so it is also embedded; a large list of customer events should be stored as separate entities carrying `customerId`.

## Common Design Pitfalls

- **Embedding unbounded lists:** values grow continuously, making pagination and updating a single item difficult.
- **Copying shared data without defining purpose:** copies quickly drift out of sync. If history is needed, represent it explicitly as a snapshot.
- **Storing IDs without validating references:** the application can silently produce orphaned data.
- **Assuming joins or foreign keys exist:** query methods do not automatically confer relational database guarantees.
- **Updating multiple places without a recovery procedure:** failures between writes can leave primary and secondary data out of sync.
- **Treating multiple copies as authoritative:** during updates, it becomes unclear which value is right. Each attribute needs one authoritative source for its intended use.

## Conclusion

Representing relationships in Spring Data KeyValue is a design decision about how values are structured and how the application coordinates reading, updating, and deleting related objects. Storing identifiers fits entities with independent lifecycles that are shared; embedding data fits small, bounded values always used alongside the parent entity; a hybrid model is useful when you need both a link to current data and a historical snapshot.

Keyspaces, IDs, `KeyValueTemplate`, and repositories provide a unified way to organize and access data. Referential integrity, cascade policies, transactions, indexing, and join capabilities still depend on the adapter and application logic. Good design starts from access patterns and data lifecycles, and only then selects referencing or embedding structures.
