# ID Collision Scope Within the Same and Different Keyspaces

In Spring Data KeyValue, an ID does not necessarily need to be unique across the entire application. An entry's identification scope is defined by the **keyspace combined with the ID**. Therefore, two entries with the same ID can still exist independently if they belong to two different keyspaces; conversely, two objects using the same keyspace and the same ID target the same storage location under the KeyValue model.

Understanding this scope properly helps avoid overwriting data across entities, design keyspaces for multiple object types, and determine how to isolate data by tenant. This lesson uses `MapKeyValueAdapter` for illustration while also pointing out what needs to be verified when moving to another adapter or backend.

## 1. How Do Keyspace and ID Work Together?

A keyspace is a namespace used to group entries of the same purpose or data type. An ID identifies an entry within that namespace. The logical address of an entry can be represented by the pair:

```text
(keyspace, ID)
```

Example:

| Keyspace | ID | Located Entry |
|---|---|---|
| `products` | `42` | Product with ID 42 |
| `customers` | `42` | Customer with ID 42 |
| `products` | `43` | Another product |

The first two entries have the same ID `42`, but belong to different keyspaces, so they are two distinct logical addresses. The first and third entries share the same keyspace but have different IDs, so they are also two separate entries.

With the Map adapter, the storage structure can be conceptualized as follows:

```text
store
├── products
│   ├── 42 -> Product(...)
│   └── 43 -> Product(...)
└── customers
    └── 42 -> Customer(...)
```

This diagram illustrates partitioning by keyspace and lookup by ID. Other adapters or backends may encode the keyspace and ID pair into a physical key in their own way, but the application needs to understand that the keyspace is part of the identification scope.

## 2. Duplicate IDs in the Same Keyspace

Suppose two objects both belong to the `products` keyspace and both have ID `42`. Under the KeyValue model, they both target a single entry:

```text
(products, 42)
```

With `MapKeyValueAdapter`, the keyspace acts as a container of IDs. Within the same container, an ID is a Map key. When a write operation reuses the same keyspace and ID pair, the new value can replace the value currently bound to that key. Therefore, two objects sharing `(products, 42)` cannot be treated as two independent entries.

This remains true even if the two objects have different Java types but are mapped to the same keyspace. For example, if `Product` and `ArchivedProduct` both use the `products` keyspace and both have ID `42`, having different classes does not automatically create a second identification scope. There is a risk of overwriting, misreading types, or conversion errors depending on how the adapter and template handle objects.

Example of two entities with a conflict-prone configuration:

```java
@KeySpace("products")
class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("products")
class ArchivedProduct {
    @Id
    private String id;
    private String archivedReason;
}
```

If both entities store ID `42`, they share the same logical address. If they need to be stored independently, use different keyspaces or redesign the IDs to clearly separate namespaces.

### 2.1. Same Keyspace, Same ID, Same Entity Type

This is typically the case when updating an existing entry. For example, product `42` is first saved with `quantity = 5`, and later the application saves a new version with `quantity = 8`. Both writes target `(products, 42)`.

Exact behavior when calling `insert`, `update`, or `save` also depends on the API used and the adapter's contract. You should distinguish creation from update operations, and never expect the same ID in the same keyspace to create a second entry.

### 2.2. Same Keyspace, Same ID, Different Entity Types

This is a higher-risk situation. If two entity types share a keyspace, they must share an ID convention and compatible data model. If namespace sharing is not intentional, assign a separate keyspace for each data type.

Do not rely on class names or repository generic types to assume the adapter automatically creates separate namespaces. The namespace is determined by the actual metadata/keyspace received by the adapter.

## 3. Same ID Across Different Keyspaces

When keyspaces differ, the same ID can be used for independent data types:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("customers")
class Customer {
    @Id
    private String id;
    private String displayName;
}
```

The application can save a `Product` with ID `42` and a `Customer` with ID `42`. The two addresses are:

```text
(products, 42)
(customers, 42)
```

These are two independent entries under the keyspace model. IDs do not need to be globally unique if application rules only require uniqueness within each keyspace.

This also allows two data domains to use their own ID conventions. For instance, products can use SKUs as IDs in the `products` keyspace, while customers use customer codes in the `customers` keyspace. Even so, each keyspace still needs a consistent ID convention with a clearly defined uniqueness scope.

## 4. Keyspace Mapping in Spring Data KeyValue

Spring Data KeyValue uses metadata to determine an entity's keyspace. The `@KeySpace` annotation can explicitly declare the keyspace name on the data type. The `@Id` property marks each object's ID.

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
}
```

Here, `products` identifies the namespace of `Product`, while `id` identifies the entry within that namespace. If `@KeySpace` is not declared, the keyspace may be determined by default rules or the mapping context's resolver configuration. When you need clear control over ID collision scope, inspect the actual metadata and declare the keyspace explicitly rather than relying on assumptions about default names.

The repository declaration's ID type must match the `@Id` property:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

`ProductRepository.findById("42")` looks up the ID within the keyspace bound to `ProductRepository` and the `Product` entity. It is not a global ID search across all keyspaces.

## 5. Operation Example via KeyValueTemplate

When using the template directly, the entity type passed to the read operation identifies the corresponding metadata/keyspace:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

void saveAndRead(KeyValueOperations operations,
                 Product product,
                 Customer customer) {

    operations.insert(product);
    operations.insert(customer);

    Product savedProduct =
            operations.findById("42", Product.class);

    Customer savedCustomer =
            operations.findById("42", Customer.class);
}
```

Assuming both objects have ID `42`, `Product` belongs to the `products` keyspace and `Customer` belongs to the `customers` keyspace. The two read calls use the metadata of each type to look up in the corresponding keyspace.

This snippet illustrates the operation flow; ensure `operations` is configured with an appropriate adapter and mapping context. If both types share one keyspace, the same ID will no longer be separated simply by passing two different classes.

## 6. Can Multiple Entities Share a Keyspace?

Yes, but you should only do so when the entities truly belong to the same data namespace and have compatible ID conventions. Sharing a keyspace means the entities share the same ID scope. Therefore, answer these questions:

- Can the entities have the same ID value?
- If they have the same ID, do they represent the same object or two different objects?
- Are the value types compatible with how the template reads and writes?
- Do you need to distinguish the entity type inside the ID or inside the value structure?
- Can repositories and query methods operate consistently on the shared namespace?

If `Product` and `ArchivedProduct` are two states of the same entity and the ID is intentionally shared, you can design a shared storage model with clear state transition rules. If they are two independent datasets, separate keyspaces are usually clearer and safer.

Do not share a keyspace merely to reduce the number of namespace names. Keyspace naming is part of data design and affects isolation, querying, migration, and operations.

## 7. ID Scope in Multi-Tenant Applications

Multi-tenant applications often require that the same code be allowed to appear across different tenants. For example, two stores both have SKU `COFFEE-250`. If both save to the `products` keyspace and use the SKU as the ID, the two entries can collide because they share the address `(products, COFFEE-250)`.

There are several common design approaches:

### Option A: Keyspace per Tenant

```text
(tenant-a:products, COFFEE-250)
(tenant-b:products, COFFEE-250)
```

IDs are unique within each tenant keyspace. This creates separate namespaces, though you must evaluate backend limits on keyspace count, naming rules, tenant lifecycle, and cross-tenant query needs.

### Option B: Composite ID with Tenant

```text
(products, tenant-a:COFFEE-250)
(products, tenant-b:COFFEE-250)
```

The keyspace remains unchanged, while the ID carries tenant partitioning information. A stable encoding rule is needed to prevent separator collisions and ensure every create, read, update, and delete operation generates the exact same ID.

### Option C: Dedicated Technical ID

Each product receives its own UUID, while the `(tenantId, sku)` pair serves as a business key for lookup. This decouples storage identity from business rules, but requires an appropriate query or index mechanism to find products by tenant and SKU.

There is no single right choice for every backend. Weigh primary query patterns, namespace limits, uniqueness requirements, data migration needs, and authorization design. A keyspace is only a way to organize data; it does not replace tenant access checks. The application must still authenticate the tenant at the business layer and protect every read/write operation.

## 8. Keyspaces Are Not Security Boundaries

Placing data into different keyspaces helps partition data and prevent namespace ID collisions. That does not mean a keyspace creates independent access permissions or automatically stops users from reading another tenant's data.

If the application allows clients to pass an ID or keyspace, do not trust those values directly to determine access scope. Derive the tenant from the authenticated identity, check permissions in the service layer, and construct keyspaces/IDs from verified data. If the backend supports ACLs or namespace-level permissions, you can combine them with application-layer checks.

## 9. Changing Keyspaces and Migrating Data

A keyspace is part of the logical address. If an entity previously used `products` and is later changed to `catalog-products`, old entries do not automatically move to the new namespace. The application may start looking in the new keyspace and no longer see old data even though IDs are unchanged.

When changing a keyspace, plan a migration:

1. Identify the source keyspace and target keyspace.
2. Read or scan the source data using APIs supported by the adapter.
3. Write each entry into the new keyspace, keeping or transforming IDs according to defined rules.
4. Verify counts, duplicate IDs, and data contents at the target.
5. Switch read/write traffic to the new keyspace following an appropriate rollout strategy.
6. Delete old data only after confirming no components still depend on it.

For large datasets or live systems, account for concurrent writes during migration, safe idempotent reruns, and data reconciliation. Do not treat editing the string in `@KeySpace` as a data migration.

## 10. Backend Factors to Verify

The KeyValue abstraction lets the application work in terms of keyspaces and IDs, yet each adapter may have its own representation and operational characteristics. When moving from Map to another backend, check:

- Does the backend actually separate namespaces by keyspace or encode the keyspace into the physical key?
- Are keyspaces and IDs case-sensitive?
- How are IDs serialized? Can two different ID types become the same string after serialization?
- Does the backend limit key length, namespace count, or allowed characters?
- Does writing a duplicate keyspace/ID pair overwrite, throw an error, or apply another policy?
- Are check-then-write operations atomic?
- How are concurrent writes from multiple instances to the same keyspace/ID pair handled?
- Do query methods search within a single keyspace or can they query a broader scope?

In particular, do not rely on Java type differences such as `42L` vs. `"42"` as a partitioning mechanism. A Map may treat these two objects as distinct keys, whereas another backend may serialize or normalize them differently. Use consistent ID types and explicit encoding rules.

## 11. Test Matrix for ID Collision Scope

With the Map adapter, build the following test cases:

| Case | Keyspace | ID | Expected Result at Model Level |
|---|---|---|---|
| A | `products` | `42` | Creates the first product entry |
| B | `products` | `43` | Different entry from A |
| C | `customers` | `42` | Independent entry from A due to different keyspace |
| D | `products` | `42` | Targets the same entry as A; verify overwrite behavior of the API |
| E | `products` | `42` with a different entity type | Namespace collision; must not be assumed to be an independent entry |

In tests, verify both read and write operations. Do not only check that the save call throws no exception; read back each keyspace/ID pair and confirm the data has the right type and values. For cases D and E, explicitly verify whether the adapter replaces, rejects, or causes a conversion error.

A useful additional test is creating two repositories for two entities with different keyspaces and the same ID `42`, confirming both read their own entry correctly. Then intentionally place both entities in the same keyspace to observe why namespaces must be designed explicitly.

## 12. Common Misconceptions

**Assuming IDs must be globally unique across the application.** In the KeyValue model, identification scope is tied to the keyspace. The same ID can appear in different keyspaces.

**Assuming different classes automatically mean different keyspaces.** Two classes can be configured with the same keyspace. Inspect actual metadata rather than relying on class names.

**Assuming the same ID in the same keyspace still creates two entries if entity types differ.** The keyspace and ID pair is the logical address; Java types do not automatically expand the namespace.

**Assuming `@Id` creates a unique constraint for every property.** `@Id` defines the entry identifier. Another business property still needs its own uniqueness safeguard if required by the domain.

**Assuming a keyspace is an authorization boundary.** Keyspaces help partition data but do not authenticate tenants or prevent unauthorized access.

**Assuming renaming a keyspace automatically moves old data.** Changing a keyspace alters the logical address; it requires a verified and reconciled migration.

## 13. Practice Exercises and Checklist

**Exercise 1 — Same ID, different keyspaces:** create `Product` in keyspace `products` and `Customer` in keyspace `customers`. Save both with ID `42`, then read them back via their respective template or repository.

**Exercise 2 — Same ID, same keyspace:** create two entity types sharing the `catalog` keyspace. Save them with ID `42`, observe the result, and explain why they are not two independent entries.

**Exercise 3 — Tenant:** model two tenants both having SKU `COFFEE-250`. Try three strategies: keyspace per tenant, tenant-prefixed ID, and technical UUID. Compare query capabilities and collision risks.

**Exercise 4 — Changing keyspace:** change an entity's keyspace, verify old entries do not automatically move to the new namespace, and outline the migration steps.

- [ ] I can explain the `(keyspace, ID)` logical address.
- [ ] I can distinguish duplicate IDs within the same keyspace vs. across different keyspaces.
- [ ] I understand that two entities of different classes can still collide if they share a keyspace and ID.
- [ ] I know how to inspect the actual keyspace from metadata or mapping configuration.
- [ ] I can design namespaces for multi-tenant data.
- [ ] I do not use keyspaces as a substitute for access control.
- [ ] I know that changing a keyspace requires data migration.
- [ ] I have tested ID collision behavior on the actual adapter.

When designing with Spring Data KeyValue, treat the keyspace and ID as two parts of a single storage address. This rule allows reusing IDs across independent namespaces, while warning that any entities sharing a keyspace also share an ID collision scope. Explicit namespace design, testing collision cases, and verifying backend behavior will keep data identification consistent as the application scales.
