# KeyValueMappingContext, PersistentEntity, and PersistentProperty

Spring Data KeyValue needs to know an entity's structure before it can store, read, or query data. That information is described using Spring Data Commons mapping metadata. Three key abstractions are **MappingContext**, **PersistentEntity**, and **PersistentProperty**:

- **MappingContext** manages metadata for the entity types used by the application.
- **PersistentEntity** describes a single entity type, including its mapped properties, identifier property, and keyspace metadata.
- **PersistentProperty** describes a specific property, including its name, data type, and role within the entity.

In Spring Data KeyValue, the specialized implementations are `KeyValueMappingContext`, `KeyValuePersistentEntity`, and `KeyValuePersistentProperty`. They supply metadata to `KeyValueTemplate`, repository infrastructure, converters, and the query engine.

These abstractions do not store business data. They describe how Spring Data understands an entity. Adapters such as `MapKeyValueAdapter` are responsible for actual storage; the backend and adapter determine whether data lives in an in-JVM Map or another storage system.

## 1. Roles of the Three Abstractions

The three components relate to one another as follows:

```mermaid
flowchart TD
    A["Entity class: Customer"]
    B["KeyValueMappingContext"]
    C["KeyValuePersistentEntity<Customer>"]
    D["KeyValuePersistentProperty"]
    E["KeyValueTemplate / Repository"]
    F["Mapping and query infrastructure"]
    G["KeyValueAdapter"]
    H["Map or storage backend"]

    A --> B
    B --> C
    C --> D
    C --> E
    D --> F
    E --> F
    F --> G
    G --> H
```

| Component | Question It Answers | Example |
|---|---|---|
| `KeyValueMappingContext` | Which entities does Spring Data manage metadata for? | Metadata for Customer, Order |
| `KeyValuePersistentEntity` | What keyspace and identifier does this entity have? | Customer belongs to keyspace customers, ID is id |
| `KeyValuePersistentProperty` | What name, type, and role does this property have? | email is String, id is the identifier property |

MappingContext manages and looks up metadata by entity type. PersistentEntity is class-level metadata description. PersistentProperty is property-level metadata description. Separating these three responsibilities lets Spring Data reuse the same mapping model across many operations and adapters.

## 2. Entities Provide Input Metadata

Suppose the application has a Customer entity:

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

Annotations provide metadata:

- `@KeySpace("customers")` declares the logical keyspace for the entity.
- `@Id` marks the identifier property.
- Remaining properties describe entity data according to Spring Data mapping rules.

In this model, the pair of keyspace and ID forms the logical identifier of a record, for example `("customers", "cus-001")`. Keyspace identifies the data group; ID distinguishes entities within that group.

`@Id` here is the Spring Data Commons annotation (`org.springframework.data.annotation.Id`). Do not confuse it with JPA's `jakarta.persistence.Id` annotation when using Spring Data KeyValue.

## 3. KeyValueMappingContext Manages Entity Metadata

`KeyValueMappingContext` is the MappingContext implementation for Spring Data KeyValue. It manages metadata for entity types under the KeyValue model, including keyspaces and entity properties.

When a component requests metadata for a type, MappingContext can create or return the corresponding metadata. Metadata is managed centrally so other mapping components share it instead of each service parsing annotations on its own.

Example creating a context and requesting metadata:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

KeyValueMappingContext mappingContext =
        new KeyValueMappingContext();

KeyValuePersistentEntity<?> entity =
        mappingContext.getRequiredPersistentEntity(Customer.class);
```

`getRequiredPersistentEntity(Customer.class)` requests metadata for Customer and returns the persistent entity. If the type cannot be managed by the mapping context, the required method throws an error instead of silently returning missing metadata.

In a Spring application, MappingContext is typically managed as a bean in the Spring Data infrastructure. If Map repositories are enabled via the dedicated configuration, the repository infrastructure sets up the needed mapping components. You should not create an independent MappingContext inside individual services when the goal is simply to read metadata, as separate contexts can hold distinct metadata states and mapping configurations.

## 4. PersistentEntity Describes an Entity at the Class Level

`KeyValuePersistentEntity` is the specialized entity metadata for Spring Data KeyValue. It extends Spring Data's general persistent entity model and adds information needed for key-value storage, notably the keyspace.

From a persistent entity, the application or infrastructure can look up:

- The Java type being described.
- The entity's keyspace.
- The identifier property.
- The persistent properties.
- A property by name.
- Version metadata or other mapping metadata if the entity type supports them.

Example reading the entity type, keyspace, and ID property:

```java
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

KeyValuePersistentEntity<?> entity =
        mappingContext.getRequiredPersistentEntity(Customer.class);

String typeName = entity.getType().getName();
String keyspace = entity.getKeySpace();

PersistentProperty<?> idProperty = entity.getIdProperty();

String idPropertyName =
        idProperty == null ? null : idProperty.getName();
```

Expected semantic results:

| Value | Result |
|---|---|
| typeName | Fully qualified name of the Customer class |
| keyspace | customers |
| idPropertyName | id |

The example uses `getKeySpace()` to read the keyspace from metadata. If the project uses a Spring Data version with a different API signature, consult the Javadoc for the exact version managed by the BOM.

PersistentEntity describes how the entity is mapped; it is not a Customer record and does not contain the name or email values of a specific customer.

## 5. PersistentProperty Describes a Property at the Attribute Level

`KeyValuePersistentProperty` is KeyValue's specialized abstraction for property metadata. It is based on Spring Data's general `PersistentProperty` model.

Property metadata can tell you:

- The property name in the Java model.
- The property type.
- Whether the property is the ID.
- Whether the property is excluded from mapping.
- Whether the property belongs to an associated entity.
- Annotations and accessor information needed by the mapping infrastructure.

Example reading property metadata:

```java
import org.springframework.data.mapping.PersistentProperty;

PersistentProperty<?> emailProperty =
        entity.getPersistentProperty("email");

if (emailProperty != null) {
    String propertyName = emailProperty.getName();
    Class<?> propertyType = emailProperty.getType();
    boolean isId = emailProperty.isIdProperty();
}
```

In this example, `emailProperty` describes Customer's email property. You can use this metadata to build entity inspection tools or generate diagnostic details.

Reading property metadata is different from reading a property's value on an object. `emailProperty.getType()` returns the Java type of the property, not the email of a particular Customer. To read a value from an object, use an appropriate accessor/converter or mapping API.

## 6. Iterating Over Persistent Properties

PersistentEntity provides an API to iterate over the properties recognized by Spring Data on the entity. You can use `doWithProperties(...)` to perform an action for each property.

Example:

```java
entity.doWithProperties(property -> {
    System.out.println(
            property.getName() + " : " + property.getType().getSimpleName()
    );
});
```

For Customer, the output can list persistent properties such as id, name, and email, depending on mapping configuration and annotations on the entity.

Do not assume every Java field becomes a persistent property. Spring Data applies mapping rules, excluding transient properties and simple types according to its metadata. Therefore, results from PersistentEntity reflect Spring Data's mapping model, not necessarily the field list returned by Java Reflection.

If you need to look up a specific property, you can use `getPersistentProperty("email")`. If it might not exist, check for null before reading metadata.

## 7. Annotations That Affect Metadata

Spring Data annotations provide signals for MappingContext to build persistent entity and property metadata.

| Annotation | Scope | Main Effect |
|---|---|---|
| `@KeySpace` | Type | Declares the keyspace for the entity |
| `@Id` | Property | Marks the identifier property |
| `@Transient` | Property | Excludes the property from persistent mapping |
| `@Persistent` | Type / meta-annotation | Marks general persistent metadata |
| `@TypeAlias` | Type | Supplies an alias for the type when mapping/conversion needs to store type information |

Example of a property used only inside the application and not meant to be included in persistent mapping:

```java
import org.springframework.data.annotation.Transient;

@Transient
private String temporaryDisplayLabel;
```

Spring Data's `@Transient` differs from Java's `transient` keyword in its mapping metadata purpose. When you need Spring Data to ignore a property, use the appropriate annotation in the Spring Data model and inspect metadata after MappingContext has analyzed the entity.

`@TypeAlias` is only useful when the mapping/conversion mechanism stores or reads type information. It does not replace the keyspace and is not the entity's ID.

## 8. Metadata Used by Template and Repository

When a service calls a repository or KeyValueTemplate, mapping metadata is used to understand the entity type, keyspace, and identifier property. A conceptual read/write flow:

```mermaid
sequenceDiagram
    participant S as Service
    participant T as KeyValueTemplate
    participant M as MappingContext
    participant A as KeyValueAdapter
    participant B as Backend

    S->>T: save / findById
    T->>M: get Customer metadata
    M-->>T: keyspace, ID property, property metadata
    T->>A: operate by keyspace + ID
    A->>B: store or read data
    B-->>A: result
    A-->>T: entity/data
    T-->>S: operation result
```

Repository provides an entity-level API. KeyValueTemplate executes operations at the template level. Both use the mapping infrastructure to resolve metadata and work with the adapter.

Repository example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Template read operation example:

```java
Customer customer =
        operations.findById("cus-001", Customer.class);
```

The template takes the entity type so it can look up metadata. The repository already knows the entity and ID type from its generics, so the caller does not have to pass the class on every operation.

## 9. MappingContext Is Neither an Adapter Nor a Database

Keep the boundary between metadata and storage clear:

| Component | Holds Metadata? | Stores Business Data? | Role |
|---|---:|---:|---|
| KeyValueMappingContext | Yes | No | Manages mapping metadata |
| KeyValuePersistentEntity | Yes | No | Describes an entity |
| KeyValuePersistentProperty | Yes | No | Describes a property |
| KeyValueTemplate | Uses metadata | Not directly | Coordinates operations |
| KeyValueAdapter | Not a mapping context | Yes, via backend | Performs storage operations |
| MapKeyValueAdapter | Uses metadata via infrastructure | Yes, in JVM Map | In-memory adapter |
| Key-value database | Not Spring mapping metadata | Yes | Actual storage system |

When using `MapKeyValueAdapter`, data resides in JVM memory and is lost when the process terminates. MappingContext can still describe Customer after the Map is empty; entity metadata does not vanish just because business data is no longer in the adapter.

If you replace the adapter with a durable backend, mapping metadata still describes the entity while the backend determines physical storage and recovery policies. Do not infer data durability from the fact that the application has MappingContext or PersistentEntity.

## 10. Metadata Lifecycle and Performance

MappingContext is usually managed along the ApplicationContext lifecycle. Once Spring builds and uses metadata, it can retain that metadata for reuse in subsequent operations. Therefore, you should not create a new MappingContext per request.

A few guidelines:

- Use the MappingContext bean managed by the repository/template infrastructure when available.
- If a custom component needs access to metadata, inject the existing MappingContext.
- Do not alter entity structures or annotations while the application is running.
- Avoid repeated metadata scanning via reflection on every read/write.
- Only pre-register entities in startup configuration if the module version and setup support that mechanism.
- Measure startup time when an application has a very large number of entities.

Reused metadata reduces type and annotation analysis overhead. However, MappingContext is not a substitute for entity caching or query result caching.

## 11. Controlled Extension of MappingContext

Normally, an application does not need to subclass MappingContext. Use the public metadata API before considering changes to the mapping infrastructure.

Some scenarios may call for extensions:

- Entity validation tools to detect missing IDs or keyspaces.
- Generating metadata documentation for entities in the application.
- Enforcing naming conventions for keyspaces and properties.
- Integrating specialized converters or mapping behaviors.
- Supporting a new adapter that needs to read entity metadata.

Example of an entity inspection component:

```java
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;
import org.springframework.stereotype.Component;

@Component
public class EntityMetadataValidator {

    private final KeyValueMappingContext mappingContext;

    public EntityMetadataValidator(KeyValueMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public void validate(Class<?> type) {
        KeyValuePersistentEntity<?> entity =
                mappingContext.getRequiredPersistentEntity(type);

        if (entity.getKeySpace() == null
                || entity.getKeySpace().isBlank()) {
            throw new IllegalStateException(
                    "Missing keyspace for " + type.getName()
            );
        }

        if (entity.getIdProperty() == null) {
            throw new IllegalStateException(
                    "Missing @Id property for " + type.getName()
            );
        }
    }
}
```

This is an example of application-level convention validation. Not every store or version requires the keyspace to be declared explicitly in this manner; if the project has a default resolver, the validator should reflect that rule. Avoid forcing custom conventions onto all entities if the backend has another valid mechanism.

You should not directly mutate PersistentEntity or PersistentProperty to force metadata changes after the context has been built. If different mapping rules are needed, consider annotations, converters, custom resolvers, or extension points supported by your Spring Data version.

## 12. Testing Metadata

Metadata can be tested independently of the adapter. This helps catch annotation and entity structure errors before running storage tests.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.keyvalue.core.mapping.KeyValueMappingContext;
import org.springframework.data.keyvalue.core.mapping.KeyValuePersistentEntity;

class CustomerMappingMetadataTest {

    @Test
    void exposesKeyspaceAndIdProperty() {
        KeyValueMappingContext context = new KeyValueMappingContext();

        KeyValuePersistentEntity<?> entity =
                context.getRequiredPersistentEntity(Customer.class);

        assertEquals("customers", entity.getKeySpace());

        PersistentProperty<?> id = entity.getIdProperty();

        assertNotNull(id);
        assertEquals("id", id.getName());
    }

    @Test
    void exposesEmailProperty() {
        KeyValueMappingContext context = new KeyValueMappingContext();

        KeyValuePersistentEntity<?> entity =
                context.getRequiredPersistentEntity(Customer.class);

        PersistentProperty<?> email =
                entity.getPersistentProperty("email");

        assertNotNull(email);
        assertEquals(String.class, email.getType());
    }
}
```

These tests verify keyspace metadata, the ID property, and the email property. They do not confirm that the adapter stores data successfully. Separate integration tests are needed to verify that the repository or template uses that metadata when writing and reading entities.

If the context is configured with a custom converter, custom type holder, or custom resolver, tests should initialize the context with the same configuration so results reflect the real application.

## 13. Common Errors When Reading Metadata

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Cannot retrieve PersistentEntity | Type not yet recognized by MappingContext or not a persistent entity | Check class, annotations, and mapping configuration |
| Keyspace is empty or unexpected | Missing `@KeySpace`, different resolver, or unrecognized metadata annotation | Check keyspace metadata and the context's resolver |
| ID property not found | Missing `@Id` or wrong JPA annotation used | Use `org.springframework.data.annotation.Id` |
| Property does not appear | Property excluded from mapping or type/visibility not recognized as expected | Check `@Transient`, accessors, and mapping rules |
| Property value cannot be read | Confusing metadata with values on an object | Use an accessor/converter to read entity data |
| Multiple MappingContexts created | Manually instantiating contexts across services | Inject the existing infrastructure bean |
| Metadata differs between tests and runtime | Tests construct context with different config from application | Use the same mapping configuration |
| Metadata is right but data is not saved | Fault in adapter/backend or converter | Inspect adapter, query, and conversion separately |

When debugging, identify whether the failure occurs at the metadata, conversion, or adapter layer. Correct metadata does not guarantee the backend writes successfully; conversely, the adapter may store data yet queries still fail if keyspace or ID metadata is wrong.

## 14. Process for Inspecting an Entity in Spring Data KeyValue

1. Identify the entity class and Spring Data annotations in use.
2. Obtain the application-managed KeyValueMappingContext.
3. Request the KeyValuePersistentEntity for the entity type.
4. Check the keyspace and ID property.
5. Iterate through PersistentProperties to confirm persisted properties are recognized.
6. Check transient properties and special data types.
7. Verify that the repository or template uses the same mapping infrastructure.
8. Run standalone metadata tests.
9. Run integration tests with the actual adapter.
10. Evaluate backend lifecycle and durability separately.

KeyValueMappingContext manages metadata, PersistentEntity describes the entity, and PersistentProperty describes each property. Understanding this boundary lets you inspect mappings, build tooling, and extend Spring Data KeyValue without mixing metadata with business data or adapter storage details.
