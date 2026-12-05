# MappingContext and the Managed Type Set

## 1. What Does MappingContext Manage?

To read or write a domain object, the Spring Data infrastructure needs to know information such as:

- Which properties the domain type has.
- Which property is the identifier or version.
- Which properties are not persisted.
- Whether a property points to another domain type.
- Which store rules map Java property names.

`MappingContext` is the Spring Data Commons abstraction that provides an access point to the **mapping metadata** of domain types.

It manages type descriptions, not the list of stored records. For example:

~~~text
Metadata of CustomerDocument:
    id          -> identifier property
    displayName -> mapped property
    address     -> property of type Address

Customer data:
    customer A
    customer B
    customer C
~~~

These two parts are distinct. Having metadata for `CustomerDocument` does not prove that the store currently contains any customers. Deleting all data does not mean that the metadata for that type disappears either.

After this lesson, you will be able to:

- Explain the roles of `MappingContext`, `PersistentEntity`, and `PersistentProperty`.
- Distinguish the input type set from the metadata already registered by the context.
- Read metadata without confusing property names with storage field names.
- Understand nested type discovery and on-demand metadata initialization.
- Choose the right context for the store instead of treating every mapping context as equivalent.

## 2. How the Three Abstractions Work Together

The main abstractions reside in the following packages:

~~~java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.context.MappingContext;
~~~

| Abstraction | Description | Example |
| --- | --- | --- |
| `MappingContext` | Registry and access point for domain type metadata | Context aware of Customer and Address metadata |
| `PersistentEntity` | Metadata of a single domain type | Java type, ID property, list of properties |
| `PersistentProperty` | Metadata of a single property | Name, data type, ID role, relationship to another type |

The word "entity" in `PersistentEntity` is the name of a Spring Data metadata abstraction. It does not by default mean that a type is annotated with `jakarta.persistence.Entity` or always has a separate table/collection.

~~~mermaid
flowchart LR
    C["Store MappingContext"] --> E["PersistentEntity of Customer"]
    E --> I["PersistentProperty: id"]
    E --> N["PersistentProperty: displayName"]
    E --> A["PersistentProperty: address"]
    A --> AE["Address metadata when needed by store rules"]
~~~

### 2.1. Why Does MappingContext Have Two Type Parameters?

Structurally, the context pairs an entity metadata type with a property metadata type:

~~~java
MappingContext<E, P>
~~~

Here `E` is a matching `PersistentEntity` type, and `P` is the `PersistentProperty` type used by that entity.

This is how each module extends the Commons contract with its own metadata. For example, MongoDB property metadata can provide the field name in the document, which the Commons interface does not describe with a single API across all stores.

When reading only general information, you can work with `MappingContext<?, ?>`. When you need MongoDB, relational, or JPA details, use the metadata type corresponding to that store.

### 2.2. Metadata Does Not Replace Converters

The mapping context describes the model for other components to use. Converters, queries, auditing, or related infrastructure can rely on this metadata.

Do not assume that merely calling `getPersistentEntity` will:

- Read a record by ID.
- Convert a document into a complete object.
- Save the object to the store.
- Create tables or verify that the schema exists.

Those operations belong to other components. Metadata registration can also be tied to infrastructure lifecycle and events; do not treat every lookup call as a pure function that never alters the registry.

## 3. Distinguishing from Other Context Types

| Concept | Primarily Manages | Should Not Be Interpreted As |
| --- | --- | --- |
| Spring `ApplicationContext` | Beans, dependencies, and component lifecycle | A registry dedicated solely to domain properties |
| Spring Data `MappingContext` | Domain type and property metadata | A list of currently tracked instances |
| JPA persistence context | State of entity instances within a unit of work | The shared metadata descriptor set of Commons |
| JPA metamodel | Mapping model of the persistence unit provided by the JPA provider | A dataset queryable from the store |

A Spring Data module may connect these layers, but they are not identical.

For example, tracking changes on a `Customer` in JPA belongs to the persistence context. Knowing which property of `Customer` is the ID belongs to metadata.

"The managed type set" in this lesson refers to **types and mapping metadata**, not the managed/detached state of a JPA entity instance.

## 4. Input Type Set and Known Metadata Set

There are two sets to distinguish:

1. The types supplied to the mapping initialization process.
2. The types for which the context already holds metadata at a given point in time.

The two sets are not necessarily equal.

### 4.1. Where Does the Input Type Set Come From?

Depending on the module and configuration, input can be determined from:

- Domain scanning in configured packages.
- Annotations identifying persistent types of the store.
- An explicitly supplied list of types.
- Configuration and metadata from the provider integrated by the module.

Spring Data Commons provides the `ManagedTypes` abstraction to represent a set of types supplied to the infrastructure:

~~~java
import org.springframework.data.domain.ManagedTypes;

ManagedTypes types = ManagedTypes.from(
        CustomerDocument.class);
~~~

This snippet only creates the Java type input; it does not read data or create a mapping context on its own.

Specific configuration APIs depend on the module and version in use. In the MongoDB example later, this input is passed to `MongoMappingContext` via `setManagedTypes`.

### 4.2. Related Types May Be Discovered Further

Suppose `CustomerDocument` has an `Address address` property. The store may need metadata for `Address` to map the nested value.

Therefore:

~~~text
Initial input:
    CustomerDocument

During metadata construction:
    CustomerDocument
    Address if required by the model and store rules
~~~

`Address` does not have to be an aggregate root or have its own collection. It can simply be an embedded object.

Conversely, simple types such as strings or numbers do not necessarily get registered as a separate `PersistentEntity`. The simple-type classifier and custom conversions affect how this analysis works.

### 4.3. The Metadata Set Can Change on Lookup

With many implementations based on `AbstractMappingContext`, looking up an unknown type can lead to creating and registering metadata if that type qualifies.

Therefore, the sequence:

~~~text
list metadata
look up a new type
list metadata again
~~~

can yield two different lists.

Do not use a list observed at the start to conclude that the context will never know additional types. Nor should you treat the initial input as an absolute whitelist in every mode.

Some implementations have a strict mode or rules restricting the acceptance of unknown types. Determine behavior according to the specific context used, rather than assigning one universal rule to all of Spring Data.

## 5. Key Operations on MappingContext

| Operation | Meaning |
| --- | --- |
| `getPersistentEntities()` | Retrieve entity metadata provided by the context at the time of calling |
| `getManagedTypes()` | Retrieve the type information set managed by the context according to its contract |
| `getPersistentEntity(type)` | Request metadata for a type; may return no result |
| `getRequiredPersistentEntity(type)` | Require metadata; fails if absent |
| `getPersistentPropertyPath(path, type)` | Resolve a property path according to the metadata model |

### 5.1. Regular Lookup vs. Required Lookup

~~~java
PersistentEntity<?, ?> entity =
        context.getPersistentEntity(CustomerDocument.class);

if (entity != null) {
    System.out.println(entity.getType().getName());
}
~~~

Here `context` has type `MappingContext<?, ?>`. You must handle the case where no metadata exists, for instance when the type is not considered a persistent entity by the context.

If the component's design requires metadata to be guaranteed present:

~~~java
PersistentEntity<?, ?> entity =
        context.getRequiredPersistentEntity(
                CustomerDocument.class);
~~~

The `getRequiredPersistentEntity` contract throws a `MappingException` when the required metadata cannot be found. It is not a check for whether a customer exists in the database.

Do not use required lookup to "try just any type," catch all errors, and treat that as having no business data.

### 5.2. ManagedTypes and getManagedTypes Are Not the Same Object

| Component | Role |
| --- | --- |
| `ManagedTypes` | Input abstraction holding Java classes for configuration |
| `MappingContext.getManagedTypes()` | Type information managed by the context, represented using `TypeInformation` |

Do not infer that two components with suggestive names share the same return type or lifecycle.

The list managed by the context is also not the list of Spring beans, repositories, or physical tables/collections.

### 5.3. Do Not Rely on the Registry's Return Order

The metadata registry is not a ranking table of types. If you need deterministic reporting, sort the type names yourself when displaying them.

Do not pick "the first element in the context" to select a domain type for a generic component. The domain should be determined from an explicit contract or configuration.

## 6. Domain Example with MongoDB

This section uses MongoDB for illustration because store metadata clearly shows the difference between Java property names and document field names.

Each `public` type below should be placed in its own Java file when applied to an application. The example assumes compatible Spring Data MongoDB/Commons libraries for the APIs used.

### 6.1. Nested Type Address

~~~java
import org.springframework.data.mongodb.core.mapping.Field;

public class Address {

    @Field("city_name")
    private String city;

    private String street;

    public Address() {
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }
}
~~~

### 6.2. CustomerDocument

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customers")
public class CustomerDocument {

    @Id
    private String id;

    @Field("full_name")
    private String displayName;

    private Address address;

    @Version
    private Long version;

    @Transient
    private String temporaryLabel;

    public CustomerDocument() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Address getAddress() {
        return address;
    }

    public void setAddress(Address address) {
        this.address = address;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }

    public String getTemporaryLabel() {
        return temporaryLabel;
    }

    public void setTemporaryLabel(String temporaryLabel) {
        this.temporaryLabel = temporaryLabel;
    }
}
~~~

Information to distinguish:

| Component | Meaning |
| --- | --- |
| `CustomerDocument` | Domain type marked for MongoDB |
| `customers` | Collection declared for this domain |
| `displayName` | Java property name |
| `full_name` | Storage field name declared for the property |
| `address.city` | Domain property path |
| `version` | Property carrying the version role |
| `temporaryLabel` | Property not persisted according to Spring Data's transient annotation |

Metadata describing the version role does not mean that creating metadata increments the version or performs optimistic locking. That behavior belongs to the read/write flow supported by the store.

## 7. Initializing a Standalone Context to Observe Metadata

You can use the following snippet once the domain classes from the previous section exist in your project:

~~~java
import org.springframework.data.domain.ManagedTypes;
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;

public class MappingContextDemo {

    public static void main(String[] args) throws Exception {
        ManagedTypes inputTypes =
                ManagedTypes.from(CustomerDocument.class);

        MongoMappingContext context =
                new MongoMappingContext();

        context.setManagedTypes(inputTypes);
        context.afterPropertiesSet();

        context.getPersistentEntities().stream()
                .map(entity -> entity.getType().getName())
                .sorted()
                .forEach(System.out::println);
    }
}
~~~

This snippet creates and initializes a standalone MongoDB metadata context. It does not create `MongoClient`, `MongoTemplate`, or repositories, and it performs no document read/write operations.

The input announces `CustomerDocument`. During analysis, the context can register additional related types according to mapping rules, such as `Address` in the nested model.

Do not take a fixed entity count in this example as a contract for every project. The domain, simple type rules, conversions, and lookups performed can affect the metadata set.

### 7.1. This Is an Observation Example, Not a Way to Replace the Application Context

In a configured Spring Data application, the context typically already has:

- The input type set determined by the infrastructure.
- Store naming rules.
- Simple type information and related conversions.
- Annotation configuration and lifecycle components.

Creating a new context with `new` does not guarantee reproducing all of that configuration. If an application component needs to know the actual mapping used by converters or repositories, obtain the context bean configured for that store.

### 7.2. Configure Before Metadata Initialization

Settings that affect how types are analyzed should be prepared before the context builds metadata. Do not assume that changing configuration after a type has been registered will automatically rebuild all old metadata.

In particular, when a custom conversion causes a value object to be treated as a simple value, the infrastructure needs to receive the corresponding configuration. A test context missing that configuration may analyze the type differently from the application context.

## 8. Reading Metadata Using the Commons Contract

If you only need type names and general property information, you do not necessarily depend on MongoDB.

~~~java
import java.util.Objects;
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.context.MappingContext;

public final class MappingMetadataPrinter {

    private MappingMetadataPrinter() {
    }

    public static void printTypes(
            MappingContext<?, ?> context) {

        Objects.requireNonNull(context, "context");

        context.getPersistentEntities().stream()
                .map(entity -> entity.getType().getName())
                .sorted()
                .forEach(System.out::println);
    }

    public static void printProperties(
            MappingContext<?, ?> context,
            Class<?> domainType) {

        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(domainType, "domainType");

        PersistentEntity<?, ?> entity =
                context.getRequiredPersistentEntity(domainType);

        for (PersistentProperty<?> property : entity) {
            System.out.printf(
                    "%s: type=%s, id=%s%n",
                    property.getName(),
                    property.getType().getName(),
                    property.isIdProperty());
        }
    }
}
~~~

It can be called as:

~~~java
MappingMetadataPrinter.printTypes(context);

MappingMetadataPrinter.printProperties(
        context,
        CustomerDocument.class);
~~~

This utility only reads the Commons metadata portion. It does not assume every property has an SQL column name or MongoDB field name via the same method.

### 8.1. Property Metadata Is Not Just Raw Reflection

Do not replace iterating over `PersistentEntity` with `getDeclaredFields()` and assume the results are equivalent.

Persistence rules may involve:

- Inherited properties.
- Fields or accessors.
- Transient annotations.
- ID and version.
- Associations and nested structures.
- Module-specific rules.

The context provides metadata interpreted according to the corresponding mapping rules, rather than merely listing fields declared directly in a Java class.

### 8.2. Do Not Assume Every PersistentEntity Has an ID

An aggregate root type usually needs an identifier, but a nested type like `Address` may have no dedicated ID property.

When writing shared utilities, handle the missing-ID case:

~~~java
PersistentEntity<?, ?> entity =
        context.getRequiredPersistentEntity(Address.class);

PersistentProperty<?> idProperty = entity.getIdProperty();

if (idProperty == null) {
    System.out.println("This type has no dedicated ID property");
} else {
    System.out.println(idProperty.getName());
}
~~~

This snippet assumes the context can provide metadata for `Address` under the current model. Do not turn "lacks an ID" for an embedded type into a generic error for all metadata.

Having an ID also does not prove that an object has been saved or that the corresponding record still exists. That is different information from the structural description of the type.

## 9. Explicitly Reading Store-Specific Details

With the MongoDB context in the example:

~~~java
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

MongoPersistentEntity<?> entity =
        context.getRequiredPersistentEntity(
                CustomerDocument.class);

MongoPersistentProperty displayName =
        entity.getPersistentProperty("displayName");

if (displayName == null) {
    throw new IllegalStateException(
            "Missing metadata for displayName");
}

System.out.println(displayName.getName());
System.out.println(displayName.getFieldName());
System.out.println(entity.getCollection());
~~~

Based on the declared annotations, the expected information is:

~~~text
displayName
full_name
customers
~~~

The `getFieldName()` and `getCollection()` methods here are capabilities of MongoDB metadata, not a unified storage interface for all `PersistentProperty` or `PersistentEntity` instances.

### 9.1. Property Names and Field Names Have Two Different Roles

When looking up a property using domain metadata:

~~~java
entity.getPersistentProperty("displayName");
~~~

the lookup key is the Java property name. Do not replace it with `"full_name"` and assume it is the same lookup.

When you need to work with the MongoDB storage representation, use MongoDB's metadata and mapping components. Different query APIs may accept domain names or storage syntax according to their own contracts; make sure you identify the layer you are operating on.

### 9.2. Proper Annotation Namespaces Are Part of the Model

`org.springframework.data.annotation.Transient` in the example is used according to Spring Data MongoDB rules. An annotation with the same simple name in another namespace does not automatically carry the same meaning across all modules.

Similarly, do not copy an entire set of MongoDB annotations onto a JPA entity and expect JPA metadata to interpret them identically.

Commons provides the abstraction; each module interprets the annotations and configurations it supports.

## 10. Resolving Nested Property Paths

To navigate from `CustomerDocument` through `address` to `city`:

~~~java
var path = context.getPersistentPropertyPath(
        "address.city",
        CustomerDocument.class);

System.out.println(path.toDotPath());
System.out.println(path.getLeafProperty().getName());
System.out.println(path.getLeafProperty().getFieldName());
~~~

The snippet uses `var`, which requires Java 10 or later. Based on the declared MongoDB model, the expected information is:

~~~text
address.city
city
city_name
~~~

The input path is a domain property path, not a physical path guessed from annotations.

The semantic steps:

1. Find metadata for `CustomerDocument`.
2. Resolve the `address` property.
3. Traverse into metadata for type `Address` according to mapping rules.
4. Resolve the `city` property.

### 10.1. Direct Property Lookup Differs from Path Resolution

`entity.getPersistentProperty("displayName")` finds a property directly on the entity metadata.

`context.getPersistentPropertyPath("address.city", CustomerDocument.class)` resolves a chain across multiple properties.

Do not treat passing a dotted string to direct property lookup as a default substitute for the path resolution API.

### 10.2. Do Not Deduce All Storage Paths by String Concatenation

In simple models, nested field names may look easy to concatenate. However, naming strategies, associations, document structures, or conversions can alter the representation.

If you need to translate a domain condition into an actual query, use the store's mapper/converter/query API. `PersistentPropertyPath` helps understand and validate domain paths; it does not by itself become a universal query language for every data source.

An invalid path must be treated as a model or request error, not silently turned into "no records found."

## 11. Using the Configured Context in an Application

In a MongoDB application where the corresponding bean is registered, a metadata inspection component can receive the context via constructor:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;

@Component
public class CustomerMetadataInspector {

    private final MongoMappingContext mappingContext;

    public CustomerMetadataInspector(
            MongoMappingContext mappingContext) {
        this.mappingContext = mappingContext;
    }

    public String displayNameStorageField() {
        var entity = mappingContext.getRequiredPersistentEntity(
                CustomerDocument.class);

        var property = entity.getPersistentProperty("displayName");

        if (property == null) {
            throw new IllegalStateException(
                    "Missing metadata for displayName");
        }

        return property.getFieldName();
    }
}
~~~

This component deliberately depends on MongoDB metadata because it asks for the MongoDB storage field name. If you only need to print type and property names, the Commons utility from earlier is sufficient.

If the application has multiple contexts or multiple data source configurations, you must select the right bean. Do not pick the first context found and treat it as the metadata source for the entire system.

### 11.1. Do Not Use a MongoDB Context in Place of a JPA Context

Spring Data JPA integrates metadata with the JPA provider's metamodel. A JPA context is not initialized or interpreted identically to the MongoDB context in the example.

Similarly, other relational or document modules have their own metadata, naming, and conversions.

Reusing an introspection utility via the Commons contract is reasonable. Reusing store-specific configuration without checking its meaning is not guaranteed to be correct.

## 12. Understanding the Boundaries of the Managed Type Set

### 12.1. Not the Entire Classpath

The context does not automatically contain metadata for every class in every library. Input, discovery, and type acceptance rules determine what appears.

API return DTOs, services, repository interfaces, and infrastructure classes are not by default persistent entities just because they are in the same project.

### 12.2. Not Just a List of Aggregate Roots

A context may know nested types used for mapping. Conversely, a value type handled by a converter as a simple value may not need separate entity metadata.

Therefore, do not use the count of `PersistentEntity` instances to count collections, tables, or repositories.

### 12.3. Not a List of In-Memory Instances

A thousand `CustomerDocument` objects still share the corresponding type description. The registry does not create a new `PersistentEntity` metadata entry for each customer.

Do not store request-specific information in metadata or use metadata as a place to hold records being processed.

### 12.4. Not an Actual Schema Verification Mechanism

The `@Field("full_name")` annotation describes mapping intent. It does not prove that every existing document carries that field or that legacy data has been migrated.

Similarly, having JPA metadata does not guarantee that the database schema matches the new deployment.

When you need to verify physical data structures or migrations, use the appropriate tools. The mapping context provides one side of the mapping contract; it does not replace data and schema management.

### 12.5. Do Not Equate TypeInformation with Simple Class Names

`TypeInformation` retains type information for model analysis, including type contexts that a short class name alone cannot fully represent.

Even when merely reporting, use the fully qualified name instead of `getSimpleName()` as an identifier: two different packages can have classes with the same simple name.

If building a long-lived metadata tool, preserve the type information object or an explicit identifier rather than shortening too early and losing information.

## 13. Scenarios to Recognize

| Scenario | Appropriate Interpretation |
| --- | --- |
| Metadata is created but the database has no records yet | Normal; metadata and data are two separate layers |
| Context knows Address in addition to input type CustomerDocument | May be due to analyzing nested types per store rules |
| No PersistentEntity exists for a simple type | Not every type needs entity metadata |
| Lookup changes the metadata list | The implementation may initialize metadata on demand |
| Required lookup fails | Missing metadata or type not accepted by context; not a "customer not found" result |
| Property named displayName has field full_name | Domain name and storage name are mapped separately |
| Address has no ID | Can be a valid embedded type model |
| Manually created context produces different results from application context | May be missing corresponding naming, conversions, or input type set |
| More entity metadata entries than repositories | Context may contain mapping-support types that are not repository roots |
| Same Java type interpreted differently by two stores | Each module has its own annotations, metadata, and mapping rules |

The output shown in this lesson is illustrative based on the declared model, not the execution result on a specific project's store configuration.

When using `MappingContext`, clearly identify which type you are querying, which store's metadata it belongs to, and at which stage of initialization. The input type set guides model construction; the context provides known metadata or can create it according to its policy; actual data continues to be managed by separate read/write components.
