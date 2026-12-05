# Resolving ID, Data Type, and Keyspace from Metadata

When a Spring Data KeyValue operation receives an entity or an entity type, the framework needs three pieces of information before calling the adapter: **the data type to work with**, **the identifier property and ID value**, and **the keyspace holding the entity**. This information is described in mapping metadata and supplied through `KeyValueMappingContext`, `KeyValuePersistentEntity`, and `KeyValuePersistentProperty`.

Thanks to metadata, a repository can accept `Customer` and `String` via generics, while `KeyValueTemplate` can accept `Customer.class` alongside an ID. The application does not have to pass the ID property name or keyspace on every regular operation. The template uses metadata to determine the logical address `(keyspace, ID)`, and then delegates reading or writing the value to the adapter.

## Where Does the Data Address Come From?

An entity in a key–value store is located by a pair of keyspace and key:

```text
KeyValue store
└── keyspace: customers
    ├── key: C-100  -> Customer
    └── key: C-101  -> Customer
```

In this model:

- **Entity type** specifies what kind of object the application wants to read or write.
- **ID property** is the identifier property recognized by mapping metadata.
- **ID value** is the actual value read from the entity or passed explicitly by the caller.
- **Keyspace** is the namespace resolved from metadata or a resolver.
- **Adapter** uses the keyspace, key, and value to interact with the underlying storage structure.

Two entities with the same ID can still exist independently if their keyspaces differ. If both keyspace and ID match, they point to the same logical location; whether overwriting occurs or is rejected depends on the adapter/backend.

## Entity Declaring Metadata

Example of a customer entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;

    protected Customer() {
    }

    public Customer(String id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Spring Data's `@Id` marks the identifier property. `@KeySpace("customers")` provides an explicit namespace name for the entity. The two annotations answer different questions: `@Id` identifies an entity's key; `@KeySpace` identifies the data region containing that key.

The repository expresses the domain type and ID type in its generic declaration:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Here, `Customer` is the domain type and `String` is the ID type. The ID type in the repository should match the type of the ID property in metadata. If the entity uses `UUID` while the repository declares `String`, the application needs an explicit conversion design; do not rely on implicit casting.

## KeyValueMappingContext Creates and Manages Metadata

`KeyValueMappingContext` is the Spring Data `MappingContext` implementation for the KeyValue model. It extends `AbstractMappingContext` and uses two specialized abstractions:

| Component | Role |
|---|---|
| `KeyValueMappingContext` | Manages metadata for the entity types used by the application |
| `KeyValuePersistentEntity` | Describes an entity type, including its ID property and keyspace |
| `KeyValuePersistentProperty` | Describes each entity property, including name, Java type, and annotations |
| `KeySpaceResolver` | Determines the keyspace for an entity type according to configured rules |

When metadata for a type is needed, the mapping context creates a persistent entity from `TypeInformation`. During this process, it creates corresponding persistent properties for the attributes that mapping treats as persistent properties. Once created, metadata is managed within the mapping context so subsequent operations can reuse it.

`BasicKeyValuePersistentEntity` is the implementation of `KeyValuePersistentEntity`, extending Spring Data Commons' `BasicPersistentEntity`. `KeyValuePersistentProperty` extends `AnnotationBasedPersistentProperty`, allowing property metadata to recognize annotations and provide type, accessor, and ID role details.

## What Do PersistentEntity and PersistentProperty Provide?

`KeyValuePersistentEntity` extends the `PersistentEntity` abstraction and adds keyspace information. Key metadata APIs include:

| API | Information |
|---|---|
| `getType()` | Java type of the entity |
| `getTypeInformation()` | `TypeInformation` describing the entity type |
| `getIdProperty()` | The ID property, which may be null if absent |
| `getRequiredIdProperty()` | Required ID property; throws an error if absent |
| `getIdentifierAccessor(bean)` | Accessor that reads the ID value from an object |
| `getKeySpace()` | The entity's keyspace, which may be null |
| `getRequiredKeySpace()` | Required keyspace; throws `IllegalStateException` if not resolved |

`KeyValuePersistentProperty` provides metadata for each property, such as:

- Property name and Java type.
- The property's `TypeInformation`, including generic type details when available.
- Annotations placed on the property.
- Whether the property is an ID, version, transient, or an association.
- How to read/write values via property accessors.

Distinguishing `getIdProperty()` from `getIdentifierAccessor(bean)` is important. The first returns metadata describing *which property* is the ID; the second reads the *concrete ID value* from an entity instance.

## Resolving ID and Data Type

Once the mapping context has metadata for `Customer`, the framework can determine the ID property and its type:

1. `KeyValuePersistentEntity` represents the `Customer` type.
2. `getRequiredIdProperty()` returns metadata for the property identified as the ID.
3. `KeyValuePersistentProperty.getType()` gives the Java type of the property, such as `String.class`.
4. `getIdentifierAccessor(customer).getIdentifier()` reads the actual ID value, such as `"C-100"`.

For a repository, the generic ID type is part of the API contract used by callers. For a template, the `Class<T>` parameter specifies the entity type while the ID is passed as an object. Either way, entity metadata remains the source for determining the ID property and keyspace.

If an entity does not yet have an ID and the application calls an insert overload letting the template handle it, `IdentifierGenerator` can generate a value according to the ID property's type. The generator receives the ID property's `TypeInformation`; it does not determine the keyspace. If the caller passes an explicit ID via `insert(id, entity)`, the caller-supplied value is used as the key. Keep that value consistent with the entity's `@Id` property so subsequent operations do not address two different keys.

## Resolving Keyspace with KeySpaceResolver

`KeySpaceResolver` takes an entity type and returns the keyspace name to use:

`KeySpaceResolver` has the method `resolveKeySpace(Class<?> type)`. The method takes an entity type and returns a `String` keyspace name; the contract permits a null result if no namespace can be determined.

Built-in implementations include:

| Resolver | Rule |
|---|---|
| `AnnotationBasedKeySpaceResolver` | Looks for `@KeySpace` declared directly or via meta-annotation; if not found, uses `Class.getName()` |
| `ClassNameKeySpaceResolver` | Uses `Class.getName()` as the keyspace |
| `PrefixKeyspaceResolver` | Prepends a static prefix to the result of a delegate resolver |

With the `Class.getName()` fallback, the default keyspace is the fully qualified class name including package, e.g., `com.example.customer.Customer`, not just the simple name `Customer`. Therefore, changing packages or class names can change the default namespace. When you want to keep a stable namespace across refactorings, declare `@KeySpace` explicitly.

`KeyValuePersistentEntity.getKeySpace()` returns the keyspace associated with the entity metadata. This API can return null if no keyspace is determined. Starting in Spring Data KeyValue 4.0, `getRequiredKeySpace()` provides required access and throws `IllegalStateException` if the metadata has no keyspace.

### Customizing the Resolver

`KeyValueMappingContext` allows configuring a `KeySpaceResolver` via `setKeySpaceResolver(...)`. For example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.mapping.AnnotationBasedKeySpaceResolver;
import org.springframework.data.keyvalue.core.mapping.PrefixKeyspaceResolver;
import org.springframework.data.keyvalue.core.mapping.context.KeyValueMappingContext;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        KeyValueMappingContext<?, ?> mappingContext =
                new KeyValueMappingContext<>();

        mappingContext.setKeySpaceResolver(
                new PrefixKeyspaceResolver(
                        "catalog:",
                        AnnotationBasedKeySpaceResolver.INSTANCE
                )
        );

        return new KeyValueTemplate(adapter, mappingContext);
    }
}
~~~

A custom resolver should return a stable, non-empty name compatible with the adapter's namespace rules. Current API documentation notes that configuring a resolver via `setKeySpaceResolver` disables the mapping context's SpEL evaluation support. If you use expressions in `@KeySpace` values, verify how the resolver is configured and check the Spring Data version in use before combining the two mechanisms.

## Metadata Flow from Repository or Template to Adapter

Repositories and templates take different inputs, but both ultimately rely on metadata to locate data:

~~~mermaid
flowchart TD
    A["Repository<Customer, String> or Customer.class"] --> B["KeyValueMappingContext"]
    B --> C["KeyValuePersistentEntity<Customer>"]
    C --> D["KeyValuePersistentProperty: ID"]
    C --> E["KeySpaceResolver / @KeySpace"]
    D --> F["IdentifierAccessor reads ID"]
    E --> G["Keyspace"]
    F --> H["Pair (keyspace, ID)"]
    G --> H
    H --> I["KeyValueTemplate / KeyValueOperations"]
    I --> J["KeyValueAdapter"]
    J --> K["Key-value store"]
~~~

The read-by-ID flow can be explained as follows:

1. The caller invokes `findById(id)` on a repository or `findById(id, Customer.class)` on a template.
2. The `Customer` type is used to fetch the persistent entity from the mapping context.
3. Metadata provides the keyspace; the caller-supplied ID is the key.
4. The template passes the keyspace/key pair to the adapter.
5. The adapter reads the value; the mapping layer returns the result as the requested entity type.

The entity write flow uses the same metadata:

1. The template retrieves persistent entity metadata from the object's type.
2. The identifier accessor reads the ID property.
3. If the insert operation needs to generate an ID and none is present, the configured generator can produce an ID matching the property type.
4. The persistent entity supplies the keyspace.
5. The template calls the adapter with the keyspace, key, and value.

Therefore, the same entity type and the same ID must resolve consistently across write, read, update, and delete operations.

## Inspecting Metadata via KeyValueOperations

`KeyValueOperations` provides `getMappingContext()`, making it possible to inspect the metadata currently used by the template. For example:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public void inspect(Customer customer, KeyValueOperations operations) {

    PersistentEntity<?, ?> persistentEntity =
            operations.getMappingContext()
                    .getRequiredPersistentEntity(Customer.class);

    PersistentProperty<?> idProperty =
            persistentEntity.getRequiredIdProperty();

    Object id = persistentEntity
            .getIdentifierAccessor(customer)
            .getIdentifier();

    KeyValuePersistentEntity<?, ?> keyValueEntity =
            (KeyValuePersistentEntity<?, ?>) persistentEntity;

    String keySpace = keyValueEntity.getRequiredKeySpace();

    System.out.println("Domain type: " + persistentEntity.getType().getName());
    System.out.println("ID property: " + idProperty.getName());
    System.out.println("ID Java type: " + idProperty.getType().getName());
    System.out.println("ID value: " + id);
    System.out.println("Keyspace: " + keySpace);
}
~~~

This snippet uses the `KeyValueOperations` instance's own mapping context, so the output reflects the active template configuration. In ordinary applications, you do not need to query metadata manually for every operation; the example is mainly useful when verifying mappings, writing extensions, or diagnosing issues.

## How Do Repository and Template Metadata Usage Differ?

| Access Path | Information Supplied by Caller | Metadata Used |
|---|---|---|
| `CustomerRepository extends KeyValueRepository<Customer, String>` | Domain type and ID type via generics | Repository infrastructure uses mapping context to obtain persistent entity, ID property, and keyspace |
| `operations.findById(id, Customer.class)` | ID value and domain type | Template uses domain type to resolve metadata and keyspace |
| `operations.insert(customer)` | Entity instance | Template reads ID property, may invoke generator if needed, and gets keyspace |
| `operations.insert(id, customer)` | Explicit ID and entity | Template uses caller-provided ID as key while using entity type to get metadata/keyspace |

Repository generics let the compiler verify the ID type used by business code. The Template API is more flexible because it accepts the ID as an `Object`, so callers must ensure the ID type is compatible with the entity metadata.

## Common Errors When Resolving Metadata

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Entity not found despite right ID | Entity type or keyspace on read differs from write | Check domain type, `@KeySpace`, and resolver |
| Error reading ID | Entity lacks an ID property or accessor cannot read value | Check `@Id`, `getIdProperty()`, and property accessor |
| Repository generic mismatch | Repository ID type differs from ID property type | Compare the second generic type parameter with `PersistentProperty.getType()` |
| Keyspace changes after refactoring | Fallback resolver relies on fully qualified class name | Check `Class.getName()` and consider explicit `@KeySpace` |
| `getRequiredKeySpace()` throws | Resolver or metadata does not supply a keyspace | Check configured resolver and `getKeySpace()` result |
| Template and repository see different data | Both use different mapping contexts or adapters/stores | Check injected `KeyValueOperations` bean, template, and adapter |
| Written with explicit ID, not found by entity ID | Passed ID differs from value in `@Id` property | Keep storage key and `@Id` property in the object synchronized |

When debugging, log the domain type, ID property name, ID type, ID value, and resolved keyspace. Avoid logging the entire entity if values contain sensitive data.

## Testing Metadata

A mapping test suite should verify both static metadata and actual access results:

1. `Customer.class` is recognized by the mapping context as a persistent entity.
2. `getRequiredIdProperty()` returns the `id` property.
3. The ID property type matches the generic ID type in the repository.
4. `@KeySpace("customers")` is resolved to `customers` by the resolver.
5. An entity without `@KeySpace` uses the configured fallback resolver properly.
6. The ID read via the identifier accessor equals the expected value on the object.
7. Writing an entity and reading it back with the same domain type and ID returns the expected value.
8. If changing the resolver or keyspace, tests verify the new namespace and migration plan for old data.

Unit tests for the mapping context verify metadata; integration tests with the template and adapter confirm metadata actually drives storage addressing. Do not use results from a Map adapter to conclude that another backend has the same behavior or durability.

## Conclusion

`KeyValueMappingContext` manages metadata; `KeyValuePersistentEntity` describes the domain type, ID, and keyspace; `KeyValuePersistentProperty` describes each property and its data type; `KeySpaceResolver` determines the namespace. Repositories and templates use this information to form the logical address `(keyspace, ID)` and forward operations to the adapter. Understanding each layer helps diagnose ID, generic type, resolver, and namespace errors while avoiding keyspace changes without a migration plan.

## References

- [KeyValueMappingContext API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/context/KeyValueMappingContext.html)
- [KeyValuePersistentEntity API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeyValuePersistentEntity.html)
- [BasicKeyValuePersistentEntity API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/BasicKeyValuePersistentEntity.html)
- [KeyValuePersistentProperty API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeyValuePersistentProperty.html)
- [KeySpaceResolver API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeySpaceResolver.html)
- [AnnotationBasedKeySpaceResolver API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/AnnotationBasedKeySpaceResolver.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [PersistentEntity API - Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/mapping/PersistentEntity.html)
