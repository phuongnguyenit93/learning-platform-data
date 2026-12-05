# PersistentEntity and Domain Type Metadata

A data access framework needs to know more than just the Java class name: which properties are persisted, which property is the identifier, which property holds the version, and how to create or access a domain object. Spring Data Commons provides `PersistentEntity` to represent the metadata of a domain type in the mapping system.

`PersistentEntity` describes a **data type**, not a specific record. Two Customer objects with different IDs can be handled using the same Customer metadata within a mapping context. How property names are translated into field, collection, or storage structure names remains specific to each module.

## 1. Objectives and Scope

After this lesson, you will be able to:

- Distinguish between a domain object, a domain type, and PersistentEntity metadata.
- Retrieve metadata from the appropriate MappingContext.
- Look up persistent properties, ID, and version.
- Understand the roles of instance creator metadata, identifier accessor, and property accessor.
- Explain why Commons metadata does not replace the entire mapping model of every store.
- Avoid equating in-memory metadata with database schemas or existence state.

The initial examples use Commons abstractions. A dedicated MongoDB illustration section shows how a module can add storage-name metadata.

This lesson does not assume every Spring Data application exposes the same MappingContext bean or shares one PersistentEntity implementation. In particular, do not equate this model with a JPA provider's own metamodel.

## 2. Three Commonly Confused Things

| Component | Example | What Does It Describe? |
| --- | --- | --- |
| Java type | Customer.class | Domain class |
| Domain instance | A Customer with ID C101 | Values of a specific object |
| Persistent metadata | Customer's PersistentEntity | Mapping rules and structure for that type |

From the ID metadata, the framework knows which property is the identifier. To know the ID value of a specific Customer, the framework still has to read that instance.

Similarly:

- Version metadata identifies the version property.
- The version value lives on each instance.
- Constructor or factory metadata describes how to create an instance.
- Creating an instance also requires input data and the appropriate instantiation mechanism.

The name PersistentEntity does not mean each record in the store has a separate metadata object.

## 3. MappingContext, PersistentEntity, and PersistentProperty

Conceptual relationship:

```text
Module's MappingContext
        |
        +--> PersistentEntity<Customer, ...>
                   |
                   +--> id property metadata
                   +--> displayName property metadata
                   +--> version property metadata
                   +--> instance creation and access information
```

Three main roles:

| Abstraction | Responsibility |
| --- | --- |
| MappingContext | Manages and provides metadata for types in a mapping system |
| PersistentEntity | Domain-type-level metadata |
| PersistentProperty | Property-level metadata |

PersistentEntity has a generic signature:

```java
public interface PersistentEntity<
        T,
        P extends PersistentProperty<P>
> extends Iterable<P> {
    // Metadata methods.
}
```

T is the domain type. P is the property metadata type used by that implementation.

The P parameter allows a module to add its own information. For example, a document store's property can provide the stored field name; another module has its own column-name or relationship model.

This is a simplified declaration to illustrate type constraints; the actual interface also provides metadata methods.

## 4. Domain Illustration Using Commons Annotations

Suppose the module being used recognizes Commons ID, version, and transient annotations according to its configuration:

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;

public class Customer {

    @Id
    private String id;

    private String displayName;

    @Version
    private Long version;

    @Transient
    private String displayLabel;

    public Customer() {
    }

    public Customer(
            String id,
            String displayName,
            Long version) {
        this.id = id;
        this.displayName = displayName;
        this.version = version;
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

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
```

With the stated mapping rules, the expected metadata includes:

- The domain type is Customer.
- The ID property is id.
- The version property is version.
- displayName is a regular persistent property.
- displayLabel is not part of the persisted property set because it is marked transient.

This is the interpretation of the mapping system under discussion. Do not mechanically replace JPA's ID annotation with the Commons annotation: modules and providers have their own recognition rules.

## 5. Obtaining Metadata from the Right MappingContext

An infrastructure component can receive MappingContext from the module's configuration:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.context.MappingContext;

public final class EntityMetadataLookup {

    private final MappingContext<?, ?> mappingContext;

    public EntityMetadataLookup(
            MappingContext<?, ?> mappingContext) {
        this.mappingContext = mappingContext;
    }

    public PersistentEntity<?, ?> requiredEntity(
            Class<?> domainType) {
        return mappingContext.getRequiredPersistentEntity(
            domainType
        );
    }
}
```

MappingContext<?, ?> is suitable when you only need general capabilities and do not yet need property-metadata-specific APIs.

Invocation:

```java
PersistentEntity<?, ?> entity =
    metadataLookup.requiredEntity(Customer.class);
```

This assumes metadataLookup was constructed with the right mapping context. An application with multiple modules or multiple contexts needs explicit dependency selection; merely autowiring by a generic type may not pinpoint the desired context.

### 5.1. Regular Variant vs. Required Variant

The two API groups have different contracts:

| API | Meaning |
| --- | --- |
| getPersistentEntity(...) | Looks up metadata; may not yield a matching entity |
| getRequiredPersistentEntity(...) | Requires metadata to exist; fails when it cannot be provided |

Some contexts can create or register metadata upon lookup. Do not conclude from a type not yet appearing in the known metadata set that it definitely cannot be mapped.

If missing metadata is a valid situation, handle the regular lookup result according to the API contract. If the component only operates on mapped domains, the required variant helps express that precondition.

### 5.2. Do Not Build Standalone Metadata to Replace Real Configuration

Creating a basic metadata object directly from a Class does not guarantee that the module's naming strategy, converters, simple-type configuration, or annotation rules have been applied.

When analyzing how the application actually maps a domain, use the mapping context tied to the active mapping system. Metadata from another context may describe the same Java class under different rules.

## 6. Reading Entity-Level Information

Commonly used APIs:

| API | Information Provided |
| --- | --- |
| getType() | The domain Class |
| getName() | Entity name according to metadata |
| getTypeInformation() | Type information used in the mapping system |
| hasIdProperty() | Whether an ID-recognized property exists |
| getIdProperty() | ID metadata, or null if absent |
| getRequiredIdProperty() | ID metadata; fails if absent |
| hasVersionProperty() | Whether a version property exists |
| getVersionProperty() | Version metadata, or null if absent |
| getPersistentProperty(name) | Metadata of a persistent property by domain name |
| getRequiredPersistentProperty(name) | Requires that property to exist |

getName is not a universal contract returning a table or collection name. Storage names are typically provided by module-specific metadata.

### 6.1. Iterating Over Properties

PersistentEntity can be iterated as a collection of property metadata:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public final class EntityMetadataPrinter {

    private EntityMetadataPrinter() {
    }

    public static void print(PersistentEntity<?, ?> entity) {
        System.out.println(
            "Domain type: " + entity.getType().getName()
        );

        PersistentProperty<?> id =
            entity.getIdProperty();

        PersistentProperty<?> version =
            entity.getVersionProperty();

        System.out.println(
            "ID property: "
                + (id == null ? "(none)" : id.getName())
        );

        System.out.println(
            "Version property: "
                + (version == null
                    ? "(none)"
                    : version.getName())
        );

        for (PersistentProperty<?> property : entity) {
            System.out.println(
                property.getName()
                    + " : "
                    + property.getType().getName()
            );
        }
    }
}
```

With the illustrative domain and stated mapping rules, you can observe metadata for id, displayName, and version. Do not rely on iteration order to infer column order, constructor order, or JSON property order.

Transient properties do not belong to the persistent property set in the example. Special kinds such as associations also have their own metadata APIs; do not treat a simple loop as the complete relationship model of every module.

### 6.2. Lookup by Domain Property Name

```java
PersistentProperty<?> nameProperty =
    entity.getRequiredPersistentProperty("displayName");

System.out.println(nameProperty.getType());
```

The string displayName is the Java property name in the mapping system. It does not automatically change to display_name just because the store uses such a naming strategy.

Similarly, the ID's name does not have to be id. If another property is recognized by the module as the identifier, getIdProperty returns metadata for that property.

Do not search for an ID by hardcoding a scan for a field named id if the goal is to follow the application's mapping.

## 7. From ID Metadata to Instance ID Value

Suppose you have already retrieved Customer's metadata:

```java
Customer customer = new Customer(
    "C101",
    "An",
    0L
);

PersistentEntity<?, ?> entity =
    mappingContext.getRequiredPersistentEntity(
        Customer.class
    );

if (!entity.hasIdProperty()) {
    throw new IllegalStateException(
        "Domain type does not have ID metadata"
    );
}

String idPropertyName =
    entity.getRequiredIdProperty().getName();

Object idValue = entity
    .getIdentifierAccessor(customer)
    .getIdentifier();
```

In the example:

```text
idPropertyName = "id"
idValue        = "C101"
```

The two values have different roles:

- idPropertyName describes the property.
- idValue is the value on the customer object.

If the metadata has an ID but the instance has not been assigned an ID yet, the identifier accessor can return null. Having identifier metadata does not guarantee every instance already carries an identifier value.

The object passed to the accessor must match the metadata type. Do not take metadata of one domain and use it to read a DTO or a different domain just because both have a field named id.

## 8. Version Metadata and New-State Detection

### 8.1. Version Is Information for Infrastructure Interpretation

getVersionProperty indicates which property is recognized as the version. It does not by itself perform:

- Reading the version from the store.
- Comparing versions during updates.
- Incrementing the version.
- Locking the record.

Those behaviors belong to the module's implementation and the corresponding save execution path. Annotating a field with a version annotation is not enough to conclude every store type shares the same optimistic locking mechanism.

### 8.2. isNew Is Not an Existence Query

PersistentEntity can evaluate the new state of an instance:

```java
boolean newState = entity.isNew(customer);
```

This is an evaluation according to the metadata's state strategy, not a command checking whether a corresponding record exists in the database.

A strategy can rely on ID, version, or a state contract provided by the domain. In implementations using Commons' version-preferring strategy, a nullable version that has no value yet can indicate a new object even when the ID has already been assigned.

Therefore:

```text
Non-null ID
    does not by itself prove the record exists.

isNew returning false
    does not by itself prove the store currently has the record.

Having version metadata
    does not by itself prove the instance has been saved.
```

A repository or module may also use the entity information abstraction and its own strategy for save decisions. Cross-check the actual execution path rather than treating one ID rule as a universal contract across all repositories.

## 9. Instance Creation Metadata

The mapping system needs to know which constructor or factory can create the domain object. API versions provide creator metadata, such as via getInstanceCreatorMetadata, to describe this role.

Distinguish between:

| Component | Role |
| --- | --- |
| Creator metadata | Describes how to create and the associated parameters |
| Values read from store | Provide data to populate parameters |
| Instantiation mechanism | Performs the constructor or factory call |
| Property population | Populates remaining properties if required by the model |

Creator metadata is not a pre-created Customer and contains no data from any record.

When a domain has multiple constructors or uses a factory, follow the rules of the module and version. Annotations like PersistenceCreator may participate in selection in mapping systems that support them.

Do not mechanically apply a document module's instance creation rules to entities managed by a JPA provider. These mechanisms must be kept distinct even when they coexist in the same Spring application.

## 10. Property Accessor: Using Metadata to Read or Write Properties

In addition to describing properties, PersistentEntity can provide a PersistentPropertyAccessor for an instance.

Generic utility example:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.PersistentPropertyAccessor;

public final class MetadataPropertyAccess {

    private MetadataPropertyAccess() {
    }

    public static <
            T,
            P extends PersistentProperty<P>
    > T setDisplayName(
            PersistentEntity<T, P> entity,
            T bean,
            String value) {

        P property = entity.getRequiredPersistentProperty(
            "displayName"
        );

        PersistentPropertyAccessor<T> accessor =
            entity.getPropertyAccessor(bean);

        accessor.setProperty(property, value);

        return accessor.getBean();
    }
}
```

The example is suitable only for a domain with a displayName property writable via the implementation's accessor mechanism.

There are three important points:

1. The property metadata must belong to the same entity as the accessor.
2. The new value must match the property's type and write mechanism.
3. Writing through an accessor does not mean repository.save has been called or the data store has been updated.

Returning accessor.getBean helps the caller obtain the current instance managed by the accessor. With some immutable models and supporting copy/with mechanisms, updating may return a replacement instance; you should not always assume the original bean is mutated in place.

If an immutable domain lacks a suitable write or reconstruction mechanism, you cannot infer from having metadata that every field is editable. An accessor is also not a shared object for holding the state of multiple instances across requests.

## 11. MongoDB-Specific Metadata Example

This section illustrates the MongoDB module only, not a mandatory Commons API.

Domain:

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customer_profiles")
public class CustomerDocument {

    @Id
    private String customerCode;

    @Field("display_name")
    private String displayName;
}
```

In this metadata example, the fields are recognized by MongoDB's mapping system; you do not need to add getters just to read their metadata.

Reading metadata from the MongoMappingContext the application is using:

```java
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

public final class MongoMetadataPrinter {

    private MongoMetadataPrinter() {
    }

    public static void print(
            MongoMappingContext mappingContext) {

        MongoPersistentEntity<?> entity =
            mappingContext.getRequiredPersistentEntity(
                CustomerDocument.class
            );

        MongoPersistentProperty name =
            entity.getRequiredPersistentProperty(
                "displayName"
            );

        MongoPersistentProperty id =
            entity.getRequiredIdProperty();

        System.out.println(entity.getCollection());
        System.out.println(name.getName());
        System.out.println(name.getFieldName());
        System.out.println(id.getName());
        System.out.println(id.getFieldName());
    }
}
```

With the illustrative configuration, the corresponding values are:

```text
customer_profiles
displayName
display_name
customerCode
_id
```

Key takeaways:

| Concept | Value in Example |
| --- | --- |
| Collection name | customer_profiles |
| Java property name | displayName |
| Stored field name of that property | display_name |
| ID property name in Java | customerCode |
| ID field name in MongoDB | _id |

Commons helps look up properties and the ID role. MongoDB metadata adds how those names are represented in the store.

Do not cast metadata from another module to MongoPersistentEntity just because both describe a Java class. To use specialized APIs, the caller must know it is working with the appropriate context and implementation.

## 12. How Does Mapping Metadata Differ from Pure Reflection?

Reflection answers questions about Java structure. Mapping metadata adds how the persistence system interprets that structure.

| Question | Pure Reflection | Mapping Metadata |
| --- | --- | --- |
| Which fields does the class have? | Can list fields via reflection API | Lists properties recognized by mapping |
| Which property is the ID? | Must write custom rules to read annotations/conventions | Uses ID metadata determined by the mapping system |
| Which fields are not persisted? | Must apply rules manually | Follows transient decisions and module rules |
| What is the field name in the store? | Does not inherently know naming strategy | Can be retrieved via module-specific metadata |
| How to create and populate an instance? | Must handle constructors, fields, and methods manually | Has creator and accessor models serving the infrastructure |

Do not equate a persistent property with a field retrieved via getDeclaredFields. The mapping system may consider accessors, inheritance, annotations, and other rules.

Reflection remains a tool that implementations may use internally. The value of metadata lies in centralizing mapping decisions instead of letting each component re-infer them on its own.

## 13. Metadata Is Neither Schema Nor Data in the Store

Metadata for a domain can be created or looked up before any records exist.

From metadata alone, you cannot conclude:

- That the table or collection already exists.
- That the actual schema matches the configuration.
- That indexes have been created.
- That a specific ID exists.
- How many records the domain currently has.
- That an object change has been saved successfully.

That information requires store mechanisms, migrations, schema management, or actual queries.

Similarly, a property being recognized as persistent does not mean it is allowed to be displayed or modified via every API. If using metadata to build forms, filters, or admin tools, apply the property contract that the application intentionally exposes.

## 14. Choosing the Right Context and Managing Metadata

### 14.1. Same Java Type, Different Mapping Systems

A Java type can be observed in different contexts. Naming strategies, simple-type rules, converters, and module annotations can make the metadata differ.

Therefore, caching metadata solely by Class in a global component may be insufficient if the application uses multiple contexts. The context source and mapping configuration are also part of the metadata's meaning.

Using metadata from the right context matters more than simply having a non-null PersistentEntity object.

### 14.2. Reuse Context Instead of Rebuilding per Request

A mapping context typically manages and reuses metadata. There is no need to create a new mapping system for each ID-name lookup.

However, shared metadata is not a place to hold the current domain bean, query results, or request parameters. An accessor bound to an instance also needs a lifecycle suited to the operation being performed.

Do not cast to internal implementations and modify already-initialized metadata structures just to serve a single request. Mapping rules should be configured according to the infrastructure's lifecycle.

### 14.3. Use the Repository's Actual Domain Type

The runtime type of an object may be a proxy or generated class. When the domain type is already known from the repository or configuration, prefer using that information to obtain the appropriate metadata.

Do not assume bean.getClass is always the domain type the mapping context needs. Identifying the user class or handling proxies must follow the capabilities of the infrastructure in use.

### 14.4. Distinguish Direct Properties from Property Paths

getPersistentProperty with a direct property name is not a resolver for every nested path string.

If you need to handle a path like address.city, use the mapping system's appropriate property path API. Do not assume that adding a dot to a name always looks up like a direct property.

## 15. Diagnosing Common Confusions

| Symptom | What to Check |
| --- | --- |
| Unable to obtain domain metadata | Is it the right context; is the type supported by the context |
| No ID metadata despite Java having an id field | The module's ID recognition rules and annotations |
| Metadata has ID but reading value returns null | Whether the ID value on the instance has been assigned |
| Looking up display_name finds no property | Whether storage name is being used instead of domain name |
| A field does not appear in persistent properties | Transient status, property type, and mapping rules |
| isNew does not match inference based solely on ID | Version, ID, or domain state strategy |
| Casting metadata fails | Whether an implementation from another module is being used |
| Modifying via accessor leaves store unchanged | Accessor is not a save operation |
| Original object unchanged after accessor update | Immutability mechanism may return a replacement instance; read getBean |
| Error when using metadata with a bean | Whether the bean type matches domain metadata and proxies |

For each situation, separate three questions:

1. Which type's and which context's metadata is being used?
2. How does that metadata recognize properties?
3. What values does the current instance hold, and was any save operation actually executed?

These three questions help avoid fixing the wrong layer, such as changing annotations when the ID simply hasn't been assigned yet, or calling manual reflection when the issue is choosing the wrong mapping context.

## 16. Self-Check Exercises

1. Do one thousand Customers need one thousand separate PersistentEntity instances in the same context?
2. Does getIdProperty return the value C101 or the metadata of the ID property?
3. Why shouldn't PersistentEntity's getName be used as a table name in general?
4. Does having version metadata mean the version has already been read from the database?
5. Does isNew returning false prove the record exists?
6. In the MongoDB example, why is the property looked up using displayName while the stored name is display_name?
7. After calling accessor.setProperty, can you conclude the store has been updated?
8. Why might the same Class under different MappingContexts not share metadata arbitrarily?

Suggested answers:

1. No. Metadata describes the type, not individual records.
2. Property metadata. To get C101, you need to read the instance.
3. Storage names belong to module-specific rules and APIs.
4. No. Metadata and values are two different layers of information.
5. No. That is a strategy-based state evaluation, not an existence query.
6. One name is the domain property, while the other is determined by the module's mapping annotation.
7. No. An appropriate persistence operation is needed to write data.
8. Because naming configuration, converters, property rules, and modules can differ.

The guiding principle is to use PersistentEntity to understand a domain's persistent structure within the right mapping system, and then use accessors or module mechanisms to work with instances. Always keep metadata, object values, and actual data store state separate.
