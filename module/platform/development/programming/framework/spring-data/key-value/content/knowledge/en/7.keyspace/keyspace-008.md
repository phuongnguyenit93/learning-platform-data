# Resolving Keyspaces with KeySpaceResolver

In Spring Data KeyValue, a **keyspace** is a namespace containing values of the same group. Each entity is located by its keyspace and ID; therefore, choosing the right keyspace is a critical step before the adapter reads or writes data. `KeySpaceResolver` is responsible for determining the keyspace for an entity type according to mapping rules or a configured strategy.

With the `SPRING_DATA_KEY_VALUE` module, keyspaces help separate data across entity types and organize how the adapter stores entries. `@KeySpace` can provide an explicit keyspace name on an entity. When custom naming rules are required, a custom resolver can apply conventions based on the entity type or application context. The resolver only resolves the namespace; it does not generate IDs, convert values, or serialize objects.

## 1. Which Part of the Data Address Is the Keyspace?

In a key-value model, a key usually has meaning only within a keyspace. You can visualize an entity's logical address as a `(keyspace, id)` pair:

```text
customers
  C-100 -> Customer(id=C-100, name=Linh)
  C-101 -> Customer(id=C-101, name=Minh)

orders
  O-900 -> Order(id=O-900, customerId=C-100)
```

ID `C-100` in the `customers` keyspace and ID `C-100` in the `orders` keyspace are two different addresses. Conversely, two entities sharing the `customers` keyspace and ID `C-100` point to the same logical location in the store.

Keyspaces help group data by entity type or storage purpose. It is not a repository name, Java package name, SQL table name, or ID property name. A keyspace can contain many values, each located by its own key.

## 2. Role of `KeySpaceResolver`

`KeySpaceResolver` is the component that resolves a keyspace name from an entity type. The template uses this result to send operations to the adapter in the right namespace. The resolver contract focuses on one question: "For an entity of this type, which keyspace should operations target?"

Conceptual process:

1. The repository receives an entity operation, such as `save(customer)` or `findById(id)`.
2. The KeyValue infrastructure determines the involved entity type.
3. The resolver returns the keyspace name based on metadata or the configured strategy.
4. The template combines the keyspace with the ID and forwards the operation to the adapter.
5. The adapter reads or writes the value in the specified keyspace.

```mermaid
sequenceDiagram
    participant App as Application
    participant Repo as Repository
    participant Template as KeyValueTemplate
    participant Resolver as KeySpaceResolver
    participant Adapter as KeyValueAdapter
    participant Store as Key-value store

    App->>Repo: save(customer)
    Repo->>Template: request to save entity
    Template->>Resolver: resolve keyspace from Customer type
    Resolver-->>Template: customers
    Template->>Template: extract ID from entity metadata
    Template->>Adapter: write(keyspace, ID, value)
    Adapter->>Store: store in customers/C-100
    Store-->>Adapter: result
    Adapter-->>Template: save result
    Template-->>Repo: saved entity
    Repo-->>App: result
```

The diagram shows that the resolver and ID metadata have two separate responsibilities. The resolver determines the namespace; entity metadata identifies the ID property. The adapter uses both to locate the value.

## 3. Declaring Keyspaces Explicitly with `@KeySpace`

When you want a stable, readable keyspace name, declare `@KeySpace` on the entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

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
```

This annotation provides keyspace metadata for the entity. When the mapping context and resolver are configured to use that metadata, the `Customer` entity resolves to the `customers` keyspace.

Another entity can use its own keyspace:

```java
@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
}
```

Explicit declaration keeps the keyspace name independent of the class name. If `Customer` is renamed to `Client`, the keyspace can remain `customers`, provided the metadata and configuration continue to retain that name.

## 4. Default Rule When No Keyspace Is Declared

If an entity does not declare `@KeySpace`, the keyspace is determined by the fallback of the resolver in use. The default configuration is typically based on the entity type name, though the exact name formation should be verified against the implementation and Spring Data version running.

For example, if a resolver uses the class name as a fallback, an entity `com.example.Customer` may be placed in a keyspace derived from that class name. This is convenient when prototyping because no extra metadata declaration is needed, but it can cause storage changes when renaming or moving the class to another package.

Therefore:

- For data that must remain stable across refactorings, consider declaring the keyspace explicitly.
- Do not rely on guesses that the default keyspace is always the simple class name or always the fully qualified name.
- When upgrading Spring Data or switching resolvers, re-verify the fallback and check the actual keyspace produced.

## 5. Customizing the Resolution Strategy

An application may need a keyspace naming rule different from the default. For example, adding a business-domain prefix or normalizing names according to a convention table. In that case, you can implement a custom `KeySpaceResolver` and supply it to the `KeyValueTemplate` configuration using the mechanism supported by the version in use.

The following example illustrates logic that checks the annotation first, then falls back to the type name. This is illustrative strategy code; how to register the resolver with the template depends on the specific configuration API of your Spring Data version:

```java
public String resolveKeySpace(Class<?> entityType) {
    KeySpace keySpace = entityType.getAnnotation(KeySpace.class);

    if (keySpace != null && !keySpace.value().isBlank()) {
        return keySpace.value();
    }

    return entityType.getName();
}
```

In a real implementation, the resolver class implements the `KeySpaceResolver` contract provided by your Spring Data version. Ensure the return type and metadata lookup match the API in use.

### Common Strategies

| Strategy | Example Result | When Suitable |
|---|---|---|
| Fixed name per entity | `customers`, `orders` | Applications with stable entity types |
| Annotation-based | Uses `@KeySpace` value | When explicit declaration right on the domain model is desired |
| Class name convention | `customer`, `order` | Prototypes or systems accepting class-name coupling |
| Adding application namespace | `billing:customers` | Multiple business domains sharing one backend |
| Adding tenant namespace | `tenant-42:customers` | Data needs storage separation per tenant and the resolver can access tenant context |

A resolver should return a non-empty, stable keyspace name that does not collide across data domains that need separation.

## 6. Resolving Keyspaces by Tenant

In multi-tenant applications, the same entity type may require different namespaces for different customers. For example:

```text
tenant-42:customers
  C-100 -> Customer of tenant 42

tenant-77:customers
  C-100 -> Customer of tenant 77
```

Here, the same ID `C-100` does not cause a conflict because the keyspaces differ. A custom resolver can combine the entity's domain name with the current tenant to form the namespace. However, the resolver contract may only accept `Class<?>`; if tenant context is required, the application must provide that context via an explicit mechanism and ensure it is available across all execution threads.

Conceptual logic example:

```java
String resolveTenantKeySpace(Class<?> entityType) {
    String tenantId = TenantContext.requireCurrentTenant();
    String entityKeySpace = resolveBaseKeySpace(entityType);

    return tenantId + ":" + entityKeySpace;
}
```

`TenantContext` and `resolveBaseKeySpace` in the example are application-defined components. When applying this pattern, pay attention to:

- Tenant context must be established before any repository operation and properly propagated across async execution.
- Never reuse the previous request's context for the next request; clean up context after processing.
- Every read, write, delete, and query operation for a tenant must follow the same namespace rule.
- Validate the tenant from a trusted source; never take an arbitrary tenant ID from input data and concatenate it directly into the keyspace.
- Account for the number of keyspaces growing with tenant count and how data management and cleanup will scale.

If the backend provides its own partitioning or tenant isolation mechanism, evaluate that mechanism before embedding tenants into keyspace names. Logical namespace separation via keyspaces does not replace access control or data security.

## 7. `KeySpaceResolver` Does Not Generate IDs or Convert Values

The following components have distinct responsibilities:

| Component | Responsibility |
|---|---|
| `KeySpaceResolver` | Determines the namespace/keyspace from entity type and configured strategy |
| `@Id` and entity metadata | Identifies the ID property used as the key inside the keyspace |
| ID generator (if configured by app) | Generates new ID values |
| Converter | Converts data types or property representations |
| Serializer/codec | Encodes values into JSON, byte arrays, or backend-required formats |
| `KeyValueAdapter` | Executes backend operations within the resolved keyspace and key |

For example, when saving a `Customer` with ID `C-100`, the resolver returns `customers`; metadata extracts `C-100` from the `@Id` property; the adapter writes the value to the logical address `(customers, C-100)`. The resolver does not generate `C-100`, convert the object to JSON, or inspect properties inside the value.

## 8. Impact of Changing Keyspaces

Renaming a keyspace changes the logical address of the data. Suppose an entity was previously stored in `customer`, and later the resolver changes to `customers`. Old data remains in the `customer` keyspace; reads under the new rule will search in `customers` and may fail to find old records.

Changing a keyspace should be treated as a storage structure change. Typical steps include:

1. Identify the old keyspace and new keyspace for each entity type.
2. Determine how to read existing data from the old namespace.
3. Move or copy values to the new namespace, preserving IDs and necessary data.
4. Handle data written during the migration window to avoid missed updates.
5. Switch the application to the new resolver and verify reads/writes on the target namespace.
6. Clean up the old keyspace only after confirming data and references have been handled.

With the Map adapter, a keyspace is typically just an in-memory data region inside the adapter; restarting the process can lose all state if there is no separate persistence mechanism. With a durable backend, perform migration using that backend's tools and guarantees.

## 9. Common Errors and How to Verify

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Save succeeds but lookup by ID finds nothing | Resolver returns different keyspaces between write and read | Log the resolved keyspace for the same entity type on both operations |
| Two entity types overwrite each other's data | Resolver returns the same keyspace and both entities have the same ID | Check the `(keyspace, id)` pair and namespace rules |
| Renaming a class makes old data disappear | Fallback keyspace depends on class name | Check resolver fallback and consider explicit `@KeySpace` |
| Tenant data appears for the wrong tenant | Tenant context is missing, stale, or not propagated across async calls | Verify context setup/cleanup and the tenant authentication source |
| Some entities lack a valid keyspace | Resolver returns null or empty string | Inspect fallback branches and validate resolver output |
| Switching resolver makes prior data unreadable | New namespace differs from old namespace | Plan a migration and inspect data in both keyspaces |

When debugging, log the entity type, resolved keyspace, and ID together in the same diagnostic message. Do not log full sensitive values just to trace the resolver. In multi-tenant systems, logs must avoid exposing unnecessary tenant-identifying details.

## 10. Testing the Resolver

Test the following cases:

1. An entity with `@KeySpace` returns the exact declared namespace name.
2. An entity without the annotation follows the chosen fallback.
3. Two entities that must remain separated do not accidentally receive the same keyspace if their IDs can overlap.
4. The resolver never returns null, an empty string, or a name invalid under backend rules.
5. If using tenant context, each tenant produces the expected namespace and context is cleared after the request.
6. The same entity in the same context resolves consistently between write and read operations.
7. Integration tests confirm Repository/Template actually uses the configured resolver.

A unit test for the resolver only verifies naming logic. Add integration tests with the adapter to confirm the resolver result actually controls the storage location. With `MapKeyValueAdapter`, these tests verify in-memory namespaces and do not prove durability after process termination.

## 11. Takeaways

- A keyspace is a namespace; an entity's logical address is formed by the `(keyspace, id)` pair.
- `KeySpaceResolver` determines the keyspace for an entity type based on metadata or a configured strategy.
- `@KeySpace` provides an explicit name; without it, the resolver applies its implementation fallback, typically based on the entity type name.
- The resolver does not generate IDs, serialize values, or replace `KeyValueAdapter`.
- Keyspace rules should stay stable across refactorings; renaming a namespace can prevent the application from reading old data without migration.
- Tenant-based keyspaces require reliable tenant context, proper propagation across execution flows, and independent security checks.
- Test both resolver logic and the Repository/Template/Adapter flow to confirm data is stored in the right namespace.
