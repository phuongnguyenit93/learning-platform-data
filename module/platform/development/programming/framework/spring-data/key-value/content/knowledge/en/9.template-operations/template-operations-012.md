# Accessing MappingContext and Adapter for Controlled Extension

Spring Data KeyValue provides abstractions so applications can operate on entities by keyspace and ID. When requirements go beyond ordinary CRUD commands, you may need to inspect mapping metadata, verify keyspaces, add storage rules, or connect a custom backend. The two components to understand at this layer are **MappingContext** and **KeyValueAdapter**.

- **MappingContext** manages entity and property metadata: entity type, ID property, keyspace, and related mapping information.
- **KeyValueAdapter** is the SPI (Service Provider Interface) bridging Spring Data KeyValue infrastructure with a concrete storage mechanism.
- **KeyValueTemplate** coordinates template-level operations, using mapping metadata and the adapter to carry out reads and writes.

You can reach for these two components when extension is genuinely needed. For ordinary business logic, repositories or `KeyValueTemplate` should remain the primary entry points. Accessing the adapter directly couples the application more tightly to storage details and can bypass part of the processing that the template provides.

## 1. Architecture from Entity to Storage

An overview of the operation flow:

```mermaid
flowchart TD
    A["Service / business code"]
    B["KeyValueRepository or KeyValueTemplate"]
    C["MappingContext"]
    D["KeyValuePersistentEntity / PersistentProperty"]
    E["KeyValueAdapter"]
    F["MapKeyValueAdapter"]
    G["In-memory JVM Map"]
    H["Custom adapter / other backend"]
    I["Specific storage system"]

    A --> B
    B --> C
    C --> D
    B --> E
    E --> F --> G
    E --> H --> I
```

MappingContext and the adapter fulfill two distinct responsibilities. MappingContext describes **how entities are understood**; the adapter handles **how data is stored and retrieved**. An entity can keep the same mapping metadata while the adapter is swapped for another implementation, provided that adapter honors the contract required by Spring Data KeyValue infrastructure.

For example, a `Customer` entity has keyspace `customers` and ID `cus-001`. MappingContext tells Spring Data that `Customer` is a persistent entity, which keyspace it belongs to, and which property is its ID. The adapter is responsible for storing or retrieving the object by `(keyspace, ID)` according to its implementation.

## 2. How Does MappingContext Manage Metadata?

MappingContext is a Spring Data Commons abstraction for managing mapping information of persistent entities. Spring Data KeyValue provides a specialized implementation called `KeyValueMappingContext`.

Key metadata includes:

- Entity types and corresponding persistent entity information.
- Persistent properties recognized in the entity.
- The property annotated with `@Id`.
- The keyspace declared via `@KeySpace` or related metadata.
- Information needed by converters and templates to map data.

MappingContext is not a data store and does not hold business records. It holds metadata describing entity structure so other components can work consistently.

### 2.1. Illustrative Entity

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

In this example, `@KeySpace("customers")` declares the keyspace and `@Id` marks the identifier property. This is the input metadata that MappingContext can use when building the persistent entity for `Customer`.

### 2.2. Accessing Metadata with KeyValueMappingContext

In Spring Data KeyValue configurations, the specialized mapping context type is `KeyValueMappingContext`. You can inject the `MappingContext` abstraction or the `KeyValueMappingContext` implementation depending on your needs. When reading KeyValue-specific metadata, using the specialized type is clearer.

Example accessing the persistent entity:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

public class CustomerMappingInspector {

    private final KeyValueMappingContext mappingContext;

    public CustomerMappingInspector(KeyValueMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public String getCustomerKeyspace() {
        KeyValuePersistentEntity<?> entity =
                mappingContext.getRequiredPersistentEntity(Customer.class);

        return entity.getKeySpace();
    }
}
```

This snippet illustrates retrieving the persistent entity for `Customer` and reading its keyspace. In some Spring Data versions, the generic signature of `KeyValuePersistentEntity` or specific return types may vary; use the exact API of the release train managed by your project. The main idea is to access metadata through `MappingContext` instead of reading annotations directly via reflection.

If you only need to check whether an entity type has metadata, use the corresponding lookup methods on `MappingContext`. Distinguish methods that return `null` when metadata is not yet registered from methods requiring the entity to exist; use the "required" variant when missing metadata is a configuration error that should fail immediately.

### 2.3. Why Use MappingContext Instead of Direct Reflection?

You could use Java reflection to look for `@KeySpace` and `@Id` annotations, but doing so manually easily creates a second mapping system parallel to Spring Data. For instance, naive reflection can miss:

- Composed annotations and metadata aliasing via `@AliasFor`.
- Spring Data's persistent-property detection rules.
- Property or ID types processed through the mapping infrastructure.
- Metadata normalized and cached by `MappingContext`.

When you need to know how Spring Data actually interprets an entity, ask `MappingContext`. It is a more reliable source of metadata than parsing annotations manually in custom ways.

## 3. KeyValuePersistentEntity and KeyValuePersistentProperty

MappingContext manages persistent entities. For KeyValue, entity metadata is represented by `KeyValuePersistentEntity`; properties are represented by the corresponding persistent property abstraction.

You can use entity metadata to:

- Inspect the keyspace an entity uses.
- Identify the ID property.
- Traverse persistent properties.
- Build inspection utilities or controlled mapping helpers.

Example reading the ID property name via metadata:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public class EntityMetadataReport {

    private final KeyValueMappingContext mappingContext;

    public EntityMetadataReport(KeyValueMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public void inspectCustomer() {
        KeyValuePersistentEntity<?> entity =
                mappingContext.getRequiredPersistentEntity(Customer.class);

        System.out.println("Keyspace: " + entity.getKeySpace());

        PersistentProperty<?> idProperty = entity.getIdProperty();

        if (idProperty != null) {
            System.out.println("ID property: " + idProperty.getName());
        }
    }
}
```

This example illustrates metadata access; generic signatures of `PersistentEntity`/`PersistentProperty` and specialized types can vary across Spring Data Commons versions. When writing long-lived utilities, compile against your actual dependency and use the specialized persistent property type returned by `KeyValueMappingContext`.

Do not mutate entity or property metadata while the application is running. `MappingContext` is shared by mapping components; metadata should be treated as a stable descriptive structure once the context has initialized.

## 4. KeyValueAdapter Is the Bridge to Storage

`KeyValueAdapter` is Spring Data KeyValue's low-level storage abstraction. It decouples data operations from template and repository APIs.

The core operations handled by an adapter typically revolve around:

| Operation Group | Meaning |
|---|---|
| Put / write | Store an object by ID in a keyspace |
| Get / read | Retrieve an object by ID and target type |
| Contains / exists | Check whether an ID is present in a keyspace |
| Delete / remove | Remove an object by ID |
| Get all / list | Retrieve objects in a keyspace |
| Count | Count objects belonging to a keyspace |
| Clear / delete all | Remove data managed by the adapter, if supported by the implementation |

Exact method names and signatures must be checked against the Javadoc for the Spring Data KeyValue version in use. Do not copy signatures from another release train without verifying your actual dependency.

### 4.1. MapKeyValueAdapter

`MapKeyValueAdapter` is an adapter that stores data using an in-memory Map. It suits exercises, examples, tests, or reconstructible data scenarios.

Key characteristics:

- Data lives on the JVM heap.
- Data does not survive process termination.
- Each application instance normally has its own Map.
- Does not natively provide persistence, replication, or backups.
- Performance and querying capabilities depend on how the Map adapter organizes data and the accompanying query engine.

`MapKeyValueAdapter` is one concrete SPI implementation, not a universal definition of every key–value backend.

### 4.2. Do Not Equate the Adapter with a Database

An adapter is an integration component on the application side. The backend is the system that actually manages the data. Some adapters write to a JVM Map, while others forward operations to an external data store.

The fact that a product has a key–value model does not mean it is directly compatible with `KeyValueAdapter`. When using Redis or another backend, use the dedicated Spring Data module or implement an adapter honoring the required contract. Do not assume swapping `MapKeyValueAdapter` for any database client is sufficient.

## 5. Registering the Adapter and Template as Beans

When using the template directly, manage the adapter and `KeyValueTemplate` in the `ApplicationContext` so components can inject the same instance.

Example Map adapter configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;

@Configuration
public class KeyValueTemplateConfiguration {

    @Bean
    KeyValueMappingContext keyValueMappingContext() {
        return new KeyValueMappingContext();
    }

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueOperations(
            KeyValueAdapter adapter,
            KeyValueMappingContext mappingContext) {

        return new KeyValueTemplate(adapter, mappingContext);
    }
}
```

The example above illustrates wiring the adapter and mapping context beans into the template. Verify the constructor and package of `MapKeyValueAdapter` for the Spring Data Map/KeyValue version in use. In many projects, repository configuration via `@EnableMapRepositories` already registers infrastructure beans; avoid defining an extra `KeyValueMappingContext` or `KeyValueTemplate` with overlapping roles if repository configuration already provides them.

If the application only needs repositories, use `@EnableMapRepositories` and let Spring Data Map configuration manage the infrastructure. If an independent template is needed, register beans explicitly and ensure you do not create two infrastructure setups scanning the same repository package.

## 6. Injecting MappingContext and Adapter into Extension Components

When writing diagnostic utilities or integration components, you can inject the needed abstractions directly. Example:

```java
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.stereotype.Component;

@Component
public class KeyValueDiagnostics {

    private final KeyValueMappingContext mappingContext;
    private final KeyValueAdapter adapter;

    public KeyValueDiagnostics(
            KeyValueMappingContext mappingContext,
            KeyValueAdapter adapter) {
        this.mappingContext = mappingContext;
        this.adapter = adapter;
    }

    public void inspect() {
        var entity =
                mappingContext.getRequiredPersistentEntity(Customer.class);

        System.out.println("Entity: " + entity.getType().getName());
        System.out.println("Keyspace: " + entity.getKeySpace());
    }
}
```

This code only illustrates injection and reading metadata. Do not expose the adapter across the entire business layer merely for convenience. Keep diagnostic or integration components narrowly scoped, behind dedicated interfaces, and control who can invoke them.

If there are multiple adapters or multiple keyspace backends in the same application, name beans explicitly or use `@Qualifier`. Type-based injection only works when Spring finds exactly one matching bean or a clear selection rule is configured.

## 7. When Is Direct Adapter Access Needed?

Most business logic does not need to call the adapter directly. Repositories and `KeyValueTemplate` already provide clearer APIs, keep mapping logic centralized, and reduce backend coupling.

Cases where adapter access may be considered:

- Writing a new adapter for a custom backend.
- Building diagnostic tools or counting elements per keyspace.
- Creating an integration layer that needs SPI-level operations not yet exposed by the template.
- Writing contract tests verifying that an adapter satisfies minimum operations.
- Building a decorator to add metrics, auditing, or rate/size limits.

Avoid using the adapter directly in ordinary business services. Doing so forces application code to manually manage keyspaces, IDs, data types, and parts of the mapping rules already handled by the template.

## 8. Controlled Extension with Decorators

If you need to add metrics or logging around an existing adapter, a decorator is a low-intrusion extension pattern. The decorator holds a delegate adapter, forwards operations, and adds behavior where needed.

Conceptual structure:

```java
public final class MeteredKeyValueAdapter implements KeyValueAdapter {

    private final KeyValueAdapter delegate;

    public MeteredKeyValueAdapter(KeyValueAdapter delegate) {
        this.delegate = delegate;
    }

    // Each KeyValueAdapter method should:
    // 1. Record metrics/logs if appropriate.
    // 2. Forward all parameters to the delegate.
    // 3. Return the result or propagate exceptions.
}
```

This is a structural skeleton, not a complete compilable class: you must implement every method of `KeyValueAdapter` matching the signatures in your dependency version. Do not omit methods or alter return types. In particular, the decorator must preserve the delegate's semantics: read results, write/delete return values, exceptions, and behavior when a keyspace does not exist.

You can register the decorator as a bean:

```java
@Bean
KeyValueAdapter meteredAdapter(KeyValueAdapter mapDelegate) {
    return new MeteredKeyValueAdapter(mapDelegate);
}
```

In a real application, prevent the decorator bean from injecting itself. Name the delegate bean explicitly and use `@Qualifier`:

```java
@Bean("mapKeyValueDelegate")
KeyValueAdapter mapKeyValueDelegate() {
    return new MapKeyValueAdapter();
}

@Bean
KeyValueAdapter meteredKeyValueAdapter(
        @Qualifier("mapKeyValueDelegate") KeyValueAdapter delegate) {
    return new MeteredKeyValueAdapter(delegate);
}
```

The template then receives the decorated `KeyValueAdapter` bean. If Spring Data repository infrastructure creates its own adapter internally, integrate the decorator at the infrastructure's supported configuration point rather than registering a bean that repositories never use.

Metrics should use bounded-cardinality labels. Do not place user IDs or arbitrary keys into metric labels because label cardinality can grow unbounded. Logs must also avoid recording sensitive payloads.

## 9. Implementing a New Adapter: Responsibilities to Satisfy

When a backend lacks an existing Spring Data KeyValue integration, you may need to implement `KeyValueAdapter`. This requires understanding the storage contract and how the template uses the adapter.

A custom adapter must clarify:

1. **Keyspace scope:** which namespace, collection, or key group on the backend does each keyspace map to?
2. **ID format:** does the backend accept Strings, UUIDs, numbers, or require conversion to strings/bytes?
3. **Value conversion:** is the entity stored directly, serialized to JSON, bytes, or a custom format?
4. **Target-type reads:** `get` operations must convert data back into the exact entity type requested by the template.
5. **Uniqueness:** are keys unique within a keyspace or globally across the backend?
6. **Overwrite and update:** does `put` replace old data, and are semantics consistent with the template?
7. **Delete and return values:** what does `delete` return when the ID does not exist?
8. **Listing and counting:** do `getAllOf`/`getCount` have resource limits or pagination?
9. **Concurrency:** what is the behavior when multiple requests write the same ID simultaneously?
10. **Errors:** timeouts, serialization failures, and backend errors must be propagated or translated intentionally.

Do not implement only basic read/write operations and assume all query features automatically work. The query engine, converter, and adapter/backend query capabilities must be evaluated separately. Some backends may not support property queries or cannot execute certain `Criteria` types.

## 10. Why Should KeyValueTemplate Not Be Bypassed?

The template is typically responsible for coordinating infrastructure layers: resolving entity metadata, deriving keyspaces, converting data, invoking the adapter, and executing supported query operations.

If calling the adapter directly, the application may have to handle several tasks itself:

- Resolving the keyspace manually instead of using mapping metadata.
- Converting IDs and data types manually.
- Ensuring read data is converted back to the right entity.
- Handling differences between the backend and business contracts manually.
- Organizing query execution manually if the adapter lacks a matching API.

Therefore, keep `KeyValueTemplate` as the primary gateway. Drop down to the adapter only for clear technical reasons, and encapsulate that low-level access in a dedicated component to prevent dependency sprawl.

## 11. Testing MappingContext and Adapters

Metadata and adapter behavior should be tested separately.

### 11.1. Testing Keyspace Metadata

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

class CustomerMappingContextTest {

    @Test
    void resolvesCustomerKeyspace() {
        KeyValueMappingContext context = new KeyValueMappingContext();

        KeyValuePersistentEntity<?> entity =
                context.getRequiredPersistentEntity(Customer.class);

        assertEquals("customers", entity.getKeySpace());
    }
}
```

This test verifies that keyspace metadata is read from the entity. If the project uses composed annotations, add tests confirming merged metadata is recognized properly.

### 11.2. Testing Operations Through the Template

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.MapKeyValueAdapter;

class KeyValueTemplateTest {

    @Test
    void storesAndReadsCustomer() {
        KeyValueOperations operations =
                new KeyValueTemplate(new MapKeyValueAdapter());

        Customer customer =
                new Customer("cus-001", "An", "an@example.com");

        operations.insert(customer);

        Customer loaded =
                operations.findById("cus-001", Customer.class);

        assertNotNull(loaded);
        assertEquals("An", loaded.getName());
    }
}
```

This is an illustrative test for the Map adapter. If the adapter constructor or package differs in the module version you use, adjust to match your actual dependency. In a test suite, instantiate a fresh adapter per test or clear data with explicit scope to avoid test-order dependencies.

### 11.3. Contract Tests for Custom Adapters

A new adapter should have tests verifying at least:

- Writing then reading back with the same ID and keyspace.
- Writing two different IDs in the same keyspace.
- The same ID in two different keyspaces does not unintentionally overwrite.
- `exists`/`contains` behave accurately when data is present and absent.
- Deleting one ID does not affect other records.
- Counting and listing reflect actual stored data.
- Type conversion and serialization errors are handled cleanly.
- Concurrent behavior meets backend requirements.

Do not test only that the bean initializes successfully. An adapter can instantiate cleanly while still having broken semantics for writes, reads, deletes, or entity conversion.

## 12. Lifecycle Limits of MappingContext and Adapters

`MappingContext` is primarily metadata; the adapter is what manages storage operations. Both have Spring-managed bean lifecycles when registered in an `ApplicationContext`.

With `MapKeyValueAdapter`:

- Data resides in process memory.
- Restarting the JVM loses the data.
- Application instances do not automatically share the same Map.
- There are no automatic backups or durable replication.
- `MappingContext` can still describe entities even after data in the Map is gone.

With adapters connecting to external backends, durability depends on the backend and operational configuration. An adapter does not create persistence merely by implementing `KeyValueAdapter`. Verify durable writes, backups, replication, TTLs, transactions, and recovery capabilities of the actual system.

`MappingContext` should also not be treated as a place to store business state. Do not cache customer data or continuously changing values in entity metadata. Use the adapter/backend or a dedicated cache for data; reserve `MappingContext` for describing entity structure.

## 13. Common Extension Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `MappingContext` bean not found | Mapping infrastructure not registered or repository config did not create the bean in the current context | Check Spring Data configuration and bean registration |
| Unable to resolve keyspace | Entity not recognized or annotation/meta-annotation misconfigured | Check `@KeySpace`, `@Persistent`, and merged metadata |
| Template uses a different adapter from the injected one | Multiple beans exist or repository infrastructure creates its own adapter | Use qualifiers and inspect the actual bean received by the template |
| Decorator injects itself | Same bean type without distinguishing the delegate | Name the delegate and use `@Qualifier` |
| Read data returns the wrong type | Inconsistent adapter serialization/deserialization | Check converters, serializers, and target types |
| Repository ignores custom adapter | Adapter registered but not wired into repository infrastructure | Use the module's supported configuration extension point |
| Queries return incomplete data | Backend/adapter lacks full query semantics | Determine supported `Criteria` subset and write contract tests |
| Map data lost after restart | Map adapter only stores in JVM heap | Use a persistent backend when durable data is required |

When debugging, explicitly verify which template, mapping context, and adapter beans are actually in use. Simply seeing a `KeyValueAdapter` bean in the `ApplicationContext` is not enough to conclude repositories are using that bean.

## 14. Safe Extension Workflow

1. Identify the specific requirement not yet satisfied by current repositories or `KeyValueTemplate`.
2. Check whether `MappingContext` already provides the required metadata.
3. If metadata inspection is needed, inject `MappingContext` and use the persistent entity/property API.
4. If metrics or logging are needed, consider a decorator that preserves adapter semantics.
5. If a new backend is needed, define the `KeyValueAdapter` contract and required query/conversion capabilities.
6. Register beans with explicit qualifiers and confirm template/repository infrastructure uses the right adapter.
7. Write metadata tests, template tests, and adapter contract tests.
8. Verify lifecycle, concurrency, backend errors, and data durability.
9. Confine direct adapter access to infrastructure components without letting it spread across business services.

With Spring Data KeyValue, `MappingContext` defines how entities are described, while `KeyValueAdapter` determines how operations are translated to storage. Using these two extension points appropriately enables controlled extensibility, consistent mapping, and prevents business code from becoming overly coupled to the backend.
