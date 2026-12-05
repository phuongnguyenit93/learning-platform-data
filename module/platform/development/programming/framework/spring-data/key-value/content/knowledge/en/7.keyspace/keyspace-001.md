# What a Keyspace Is and How to Partition Objects

In the **SPRING_DATA_KEY_VALUE** module, Spring Data KeyValue organizes data according to a key-value model. Each object is stored in a **keyspace** and identified by its ID. A keyspace creates a namespace to group entities of the same type or data scope, helping the application distinguish groups of records even when they share the same ID value.

For example, an application can store customers in the `customers` keyspace, products in `products`, and events in `audit-events`. Within each keyspace, the ID identifies a specific object. When designing a keyspace, you need to clearly define the data group, naming conventions, uniqueness scope, and how each group's lifecycle is managed.

## 1. What is a Keyspace?

A keyspace is a logical namespace used to group key-value pairs. You can think of a record as a **keyspace + ID** pair:

```text
KeyValue store
├── keyspace "customers"
│   ├── "cus-1001" -> Customer
│   └── "cus-1002" -> Customer
├── keyspace "products"
│   ├── "prd-001" -> Product
│   └── "prd-002" -> Product
└── keyspace "audit-events"
    └── "evt-9001" -> AuditEvent
```

`customers` and `products` are two distinct data groups. Because IDs are scoped within a keyspace, `cus-1001` can exist in the `customers` keyspace simultaneously with `cus-1001` in another keyspace without causing a conflict at the keyspace–ID pair level.

A keyspace is a logical concept of the Spring Data KeyValue model. How an adapter implements it depends on the backend: the adapter may use a nested Map structure, key prefixes, namespaces, or an equivalent mechanism. You should not assume that a keyspace always corresponds to a SQL table, a physical database, or a separate Redis database.

## 2. Distinguishing Keyspace, ID, and Entity

The three components serve different roles:

| Component | Role | Example |
|---|---|---|
| Entity | Describes the business object being stored | `Customer`, `Product` |
| Keyspace | Groups objects into a namespace | `customers`, `products` |
| ID | Distinguishes an object within a keyspace | `cus-1001`, `prd-001` |

The entity provides the data structure; `@KeySpace` can specify the keyspace name for the entity; `@Id` marks the identifier property. The repository combines the entity type and the ID type to provide save, find, existence check, and delete operations.

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

In this example, `Customer` is the entity, `customers` is the keyspace, and `id` is the key for each customer. The ID type `String` in the repository must match the type of the property annotated with `@Id`.

## 3. Declaring a Keyspace with `@KeySpace`

Spring Data KeyValue provides the `@KeySpace` annotation to declare the keyspace name at the entity type level. Explicit naming helps readers recognize which group the data belongs to and avoids relying on the default rules of the mapping context.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long priceInCents;

    protected Product() {
    }

    public Product(String id, String name, long priceInCents) {
        this.id = id;
        this.name = name;
        this.priceInCents = priceInCents;
    }
}
```

The annotation is placed on the entity class and accepts the keyspace name as a string. This name should be concise, stable, and accurately represent the data group. Repositories working with `Product` use entity metadata to determine the corresponding keyspace.

If the name is not explicitly declared, the keyspace may be determined by the default strategy of the mapping context or application configuration. Therefore, when you need stable namespace control, declare it explicitly and check the mapping strategy of the Spring Data version you are using.

## 4. One Adapter Can Hold Multiple Keyspaces

Multiple entities can share the same `KeyValueAdapter` while being stored in different keyspaces. This approach is useful when they share the same backend and storage policy, yet need to distinguish object groups.

```java
@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private String name;
}

@KeySpace("products")
public class Product {
    @Id
    private String id;
    private String name;
}
```

The two entities can use separate repositories:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

When both repositories are configured with the same KeyValue store, entity metadata ensures each type operates within its own keyspace. An ID such as `1001` can be used for both a Customer and a Product because they belong to separate keyspaces.

You should not use the same keyspace for two entities with incompatible structures or semantics just to reduce the number of namespaces. If two entity types write to the same keyspace and may use colliding IDs, records risk being overwritten or read back as an unintended type depending on the adapter. Only share a keyspace when it is intentional in terms of data model, ID conventions, and read/write patterns.

## 5. Keyspace and Repository

A repository is bound to a specific entity type. When Spring Data creates a repository, the entity's metadata specifies the keyspace and identifier property to use. For example:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Basic operations are performed through the repository:

```java
customerRepository.save(new Customer("cus-1001", "Lan"));
productRepository.save(new Product("prd-001", "Keyboard", 750000));

Customer customer = customerRepository.findById("cus-1001")
        .orElseThrow();

Product product = productRepository.findById("prd-001")
        .orElseThrow();
```

Repositories allow business code to operate by entity type and ID. When lower-level operations are needed, the application can use `KeyValueTemplate` or `KeyValueOperations`; in that case, ensure operations are performed with the correct keyspace and adapter details according to the API of the version in use.

A keyspace is not a security filter. Having a repository work with only one entity type helps organize the codebase, but does not replace authentication, authorization, or tenant checks at the application layer.

## 6. Partitioning Data by Business Domain

Keyspace names should reflect stable data groups, typically tied to an entity or business domain. For example:

| Business Domain | Suggested Keyspace | Entity Type |
|---|---|---|
| Customers | `customers` | `Customer` |
| Product catalog | `products` | `Product` |
| Orders | `orders` | `Order` |
| Drafts | `drafts` | `Draft` |
| Audit events | `audit-events` | `AuditEvent` |
| Temporary job state | `temporary-jobs` | `TemporaryJob` |

A keyspace should have a clear purpose. Avoid overly generic names such as `data`, `items`, or `records` if the application has multiple distinct data groups. Clear names make reading logs, tracking data, and building migration processes much easier.

Do not create a new keyspace for each individual record. A keyspace represents a data group, while the ID distinguishes individual records within the group. If every object had its own keyspace, namespace management and aggregate queries would become complex without delivering commensurate benefits.

## 7. Partitioning by Tenant

Multi-tenant applications may need to isolate data by organizational customer. There are several ways to organize this, depending on backend capabilities:

- **One shared keyspace, tenant in the ID:** for example, `tenant-42:cus-1001`. This approach produces distinct keys per tenant within the same data group.
- **One shared keyspace, tenant as an entity property:** the entity has a `tenantId` field; queries and the service layer must always apply the appropriate tenant condition.
- **Backend supporting separate namespaces per tenant:** the adapter or access layer can map each tenant to a separate physical namespace if supported by the backend.

Example using a tenant-prefixed ID:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String tenantId;
    private String name;

    public static Customer create(
            String tenantId, String customerNumber, String name) {
        Customer customer = new Customer();
        customer.tenantId = tenantId;
        customer.id = tenantId + ":" + customerNumber;
        customer.name = name;
        return customer;
    }
}
```

When composing an ID from multiple parts, define rules for normalizing and escaping the separator character. If `tenantId` or `customerNumber` can contain `:`, simple string concatenation can cause collisions. You can use a reversible encoding or a clearly structured ID format.

With `@KeySpace` placed at the class level, you should not assume you can dynamically change the keyspace name per entity instance. If dynamic physical namespaces per tenant are required, implement them through the adapter or a partitioning mechanism supported by the backend, and verify how Spring Data maps the entity to that namespace.

Most importantly, keyspaces and ID prefixes do not automatically protect tenant data. The application must obtain the tenant from the authenticated context, verify permissions, and enforce the tenant condition on every read, write, update, and delete operation.

## 8. Keyspace, Queries, and Performance

A keyspace helps define the data scope of an entity group. It does not automatically create secondary indexes for every property, nor does it guarantee low complexity for all queries.

Lookup by ID is typically a direct key-based operation provided by the adapter. Querying by properties, multi-condition filtering, sorting, or pagination depends on the adapter's capabilities and the integrated query mechanism. With the Map adapter, do not assume properties have secondary indexes like in a database management system.

When a keyspace contains many records, consider:

1. The number and size of objects in the keyspace.
2. The ratio of ID-based lookups versus property-based queries.
3. Whether filtering by tenant, status, or time range is needed.
4. Whether the adapter supports the required querying and sorting or has to scan the data.
5. Whether splitting keyspaces or changing backends is needed as data grows.

Do not split a keyspace solely for performance optimization without metrics. Measure on realistic workloads and understand how the adapter implements namespaces before changing the model.

## 9. Renaming Keyspaces and Migrating Data

The keyspace name is part of the logical address used to locate data. If you rename `customers` to `client-records`, the application may begin looking for data in the new namespace while old data still resides in the previous namespace. Changing the annotation does not automatically move records.

When renaming a keyspace is necessary, plan a migration:

1. Identify the old keyspace, the new keyspace, and the adapter storing the data.
2. Determine how to read all records in the old keyspace using the API supported by the adapter.
3. Transfer each record to the new keyspace, preserving or remapping IDs according to defined rules.
4. Handle cases where the application is still writing data during migration; you may need to pause writes, perform controlled dual-writes, or use a synchronization mechanism.
5. Reconcile record counts and data contents in the target namespace.
6. Switch the application to the new keyspace and only clean up old data after confirming recoverability.

With an in-memory Map adapter, data may be lost when the process terminates. Therefore, do not treat changing an annotation or restarting the application as a guaranteed migration process. If data needs to be retained, there must be a persistent storage source or an appropriate data export process before making changes.

## 10. Keyspace with Multiple Templates and Adapters

A keyspace is scoped to the adapter/backend used by the template. Two templates sharing the same adapter can access the same namespace if their mapping and configuration correspond. Two templates creating two independent `MapKeyValueAdapter` instances have two separate data regions, even when entities use the same keyspace name.

```mermaid
flowchart TB
    CR[CustomerRepository] --> CT[customerTemplate]
    PR[ProductRepository] --> PT[productTemplate]
    CT --> A1[Shared Map Adapter]
    PT --> A1
    A1 --> C[(customers)]
    A1 --> P[(products)]
```

In the diagram, two repositories use two templates backed by the same adapter. Separating templates may serve configuration or mapping organization, while the data still resides in the same backend. If `A1` were replaced by two independent adapters, the `customers` keyspace in the first adapter would not be the `customers` keyspace in the second adapter.

| Configuration | Result |
|---|---|
| One adapter, multiple keyspaces | Logical partitioning within the same backend |
| Multiple templates, same adapter | Multiple access points to the same backend |
| Multiple templates, multiple separate adapters | Independent data regions |
| Same keyspace name on two different adapters | Two separate namespaces; data is not automatically shared |

Therefore, when investigating missing data, verify both the keyspace name and the identity of the adapter/template being used by the repository.

## 11. Keyspace with the Map Adapter and Data Lifecycle

The Map adapter stores data in the process's memory. Keyspaces help divide data into logical groups within the adapter, but do not provide durability across restarts, backups, or synchronization across instances.

When using the Map adapter:

- Each keyspace contains entries managed by the adapter in memory.
- Data lives according to the lifecycle of the adapter and the process holding it.
- Creating a new Map adapter typically means a new storage region, without automatically recovering data from an old adapter.
- Multiple application instances have separate Maps; using the same keyspace name does not cause data to synchronize automatically.
- Test data should be cleaned up according to the test lifecycle to prevent stale data from affecting results.

The Map adapter is suitable for demos, testing, and temporary data that can be regenerated. For data that must survive restarts or be shared across multiple machines, choose a backend with appropriate durability and synchronization mechanisms.

## 12. Keyspace Naming and Management Conventions

A simple convention makes keyspaces easier to maintain:

1. Use meaningful names aligned with the data domain, typically in plural form such as `customers`, `products`, `orders`.
2. Use lowercase and hyphens when word separation is needed, such as `audit-events`.
3. Avoid overly generic names or names tied to class names that might change during refactoring.
4. Keep names stable across application versions; if a rename is unavoidable, perform a controlled migration.
5. Do not put sensitive information in keyspace names or IDs.
6. Document each entity's keyspace in design documentation and test the mapping configuration.

There is no single mandatory naming rule across all adapters. What matters is that names are consistent with application conventions and compatible with the character constraints of the actual backend.

## 13. Keyspace Design Checklist

Before finalizing the entity model, answer the following questions:

| Question | What to Determine |
|---|---|
| What is this data group? | An entity domain with a clear purpose |
| What is the keyspace name? | A stable, clear name compatible with the backend |
| What is the ID uniqueness scope? | Within the keyspace, factoring in tenant if needed |
| Which entities use this keyspace? | Entity types with compatible data models |
| Which repository accesses it? | Repository bound to the right entity and template |
| Which adapter stores the data? | A shared adapter or a dedicated adapter |
| Can queries be satisfied? | Check querying, filtering, sorting, and pagination capabilities |
| What is the data lifecycle? | Creation, updates, expiration, deletion, and migration |
| Is multi-instance sharing needed? | Choose a shared backend instead of a local Map if needed |

Keyspaces help Spring Data KeyValue organize objects into clear namespaces. By combining stable keyspace names, consistent IDs, properly scoped repositories, and suitable adapters, an application can partition data in a clear and scalable way. Query capabilities, durability, and isolation levels ultimately still depend on the backend and how the application manages access control and data lifecycles.
