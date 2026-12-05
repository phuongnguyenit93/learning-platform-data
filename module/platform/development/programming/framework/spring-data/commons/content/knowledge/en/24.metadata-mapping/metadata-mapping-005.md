# PersistentPropertyAccessor for Property Access

## 1. When Infrastructure Needs to Operate on Mapped Properties

An infrastructure component may need to read property values without knowing the concrete domain class in advance: fetching data for display, populating values after creating an object, or applying an application-approved update rule. Using only field names and hand-written reflection forces that component to handle inheritance, access strategies, data types, and immutable objects on its own.

In the **Mapping Metadata** chapter of the **SPRING_DATA_COMMONS** module, `PersistentPropertyAccessor<T>` provides a value access point based on `PersistentProperty<?>`. The accessor is typically obtained from `PersistentEntity`, bound to a specific object, and holds the current object across updates. [PersistentPropertyAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentPropertyAccessor.html).

For example, metadata indicates that `Customer` has a `displayName` property of type `String`; the accessor reads or assigns the value of that property on a specific customer. Persisting to the data store, checking permissions to edit the profile, and validating the name belong to other responsibilities in the application.

The goal of this lesson is to properly use the chain **mapping context → entity metadata → property metadata → accessor → result object**. This knowledge helps you understand Spring Data's shared infrastructure mechanism while respecting the boundaries of each storage module.

## 2. Distinguishing Metadata from the Object Being Accessed

| Component | Question the Component Answers |
| --- | --- |
| `MappingContext` | What mapping metadata does this domain type have in the current context? |
| `PersistentEntity` | How is this object type described and what properties does it have? |
| `PersistentProperty` | Which entity does this property belong to, and what are its name and type? |
| `PersistentPropertyAccessor<T>` | What is the property's value on this specific object, and by what mechanism is a value assigned? |

`MappingContext` provides `getRequiredPersistentEntity(type)` for required metadata and `getPersistentPropertyPath(...)` for property paths. You must choose the context actually used by the storage module, especially when the application connects to multiple stores. A context from another store may not carry the same mapping rules. [MappingContext API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/context/MappingContext.html).

```mermaid
flowchart TD
    A[Domain type and input object] --> B[Select appropriate MappingContext]
    B --> C[Get PersistentEntity]
    C --> D[Look up PersistentProperty]
    C --> E[Create accessor for object]
    D --> F[Read or set value via accessor]
    E --> F
    F --> G[Get current object with getBean]
    G --> H[Continue validation or application save flow]
```

Metadata describes a type; an accessor holds the state of an operation pass on an object. Given this difference, a sound design reuses metadata via the mapping context and creates an accessor when processing each object. Do not hold a single shared accessor for all customers inside a singleton.

Property metadata must also belong to the right entity. Both `Customer` and `Employee` might have a property named `displayName`, but that does not mean a property retrieved from one type's metadata can be used with an accessor for the other type.

## 3. Core Contract to Remember

An accessor has three core operations:

| Operation | Usage |
| --- | --- |
| `getProperty(property)` | Reads the current value; declared return type is `Object` and may be `null` |
| `setProperty(property, value)` | Assigns a value; the call itself does not return a new entity |
| `getBean()` | Retrieves the current object, which may differ from the original object |

`getBean()` is especially important with immutable data: the accessor may hold a new instance after an update. Therefore, the safe usage pattern is to retrieve the object back from the accessor after completing assignments. [Accessor and current bean contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentPropertyAccessor.html).

Regarding property lookup, `PersistentEntity.getPersistentProperty(name)` can return `null`, whereas `getRequiredPersistentProperty(name)` requires the property to exist and throws an error if missing. Use the required variant when the property name is part of a fixed configuration; use the nullable variant when probing metadata. [PersistentEntity API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentEntity.html).

The name used for lookup is the Java property name in metadata. If the store maps `displayName` to a field or column named `display_name`, the call is still `getRequiredPersistentProperty("displayName")`. The storage name is resolved in the store's mapping layer.

## 4. Example of Reading and Setting on a Mutable Object

The following snippets target an application configured with a module that has an appropriate mapping context. The variable `mappingContext` is the application's chosen context; this lesson does not create a generic context to replace store configuration. Each `public` class in the examples should be placed in its own Java file when practicing.

Illustrative domain class:

```java
import org.springframework.data.annotation.Id;

public class Customer {

    @Id
    private Long id;
    private String displayName;
    private Integer age;

    public Customer() {
    }

    public Customer(Long id, String displayName, Integer age) {
        this.id = id;
        this.displayName = displayName;
        this.age = age;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public Integer getAge() {
        return age;
    }
}
```

The example declares no setters. In an appropriate Spring Data mapping field-access configuration, the accessor can still set non-final fields. Having getters does not automatically force all mapping to go through property access.

```java
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.PersistentPropertyAccessor;

Customer original = new Customer(42L, "Lan", 28);
var entity = mappingContext.getRequiredPersistentEntity(Customer.class);

PersistentProperty<?> displayName =
        entity.getRequiredPersistentProperty("displayName");

PersistentPropertyAccessor<Customer> accessor =
        entity.getPropertyAccessor(original);

Object before = accessor.getProperty(displayName);
accessor.setProperty(displayName, "Lan Nguyen");
Object after = accessor.getProperty(displayName);

Customer updated = accessor.getBean();

System.out.println(before);                   // Lan
System.out.println(after);                    // Lan Nguyen
System.out.println(updated.getDisplayName()); // Lan Nguyen
```

`displayName` comes from the same metadata used to create the accessor. The assigned value is already a `String`, matching the property type. For a mutable object under the example's configuration, the update may happen on the original instance; calling code still always retrieves `updated` via `getBean()` so it does not rely on that assumption.

At this point, we have only changed object state in memory. No repository call, no data update statement, and no new transaction has been created merely by using the accessor.

### Field Access, Property Access, and Reflection

Spring Data mapping selects the access strategy based on metadata: via fields, getters/setters, or an appropriate mechanism for immutable values. In the mapping flow described by Commons, field access is the default; property access can be configured when you want to go through accessor methods. [Property population mechanism](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

If a setter contains normalization or business checks, do not assume the accessor always invokes that setter. Configure the access strategy to match your intent, or execute business behavior through domain/application service methods. The accessor serves the mapping infrastructure; its name does not guarantee all business invariants are enforced.

| Access Approach | Basis for Property Selection |
| --- | --- |
| Hand-written Java reflection | Fields or methods found manually by code |
| `org.springframework.beans.BeanWrapper` | Spring Framework's JavaBean access model |
| `PersistentPropertyAccessor` | Spring Data property metadata and entity-provided accessor mechanism |

## 5. Immutable Objects and the Role of getBean()

An accessor can represent an update by replacing the object it holds. The following example provides a wither to create a new customer when changing the name:

```java
import java.beans.ConstructorProperties;
import org.springframework.data.annotation.Id;

public final class ImmutableCustomer {

    @Id
    private final Long id;
    private final String displayName;

    @ConstructorProperties({"id", "displayName"})
    public ImmutableCustomer(Long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public ImmutableCustomer withDisplayName(String displayName) {
        return new ImmutableCustomer(id, displayName);
    }
}
```

A wither attached to a property accepts the new value and returns a new instance of the object. Metadata can describe this method via `getWither()`. [PersistentProperty API for wither](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentProperty.html).

```java
ImmutableCustomer original = new ImmutableCustomer(42L, "Lan");
var entity = mappingContext.getRequiredPersistentEntity(ImmutableCustomer.class);
var displayName = entity.getRequiredPersistentProperty("displayName");
var accessor = entity.getPropertyAccessor(original);

accessor.setProperty(displayName, "Lan Nguyen");
ImmutableCustomer updated = accessor.getBean();

System.out.println(original.getDisplayName()); // Lan
System.out.println(updated.getDisplayName());  // Lan Nguyen
System.out.println(original == updated);       // false
```

The expected result relies on the example's wither and the context recognizing the metadata properly. If after `setProperty(...)` the code continues returning `original`, the name change will not be reflected in the returned result. This is a subtle bug when the program previously only handled directly mutable classes.

For suitable immutable types, the infrastructure can also recreate instances via a persistence creator. `InstantiationAwarePropertyAccessor` is the component that supports this mechanism. It requires a creator and metadata that meet its requirements; you cannot assume every `final` field of every class can be updated successfully. [InstantiationAwarePropertyAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/model/InstantiationAwarePropertyAccessor.html).

When performing multiple assignments, keep using the same accessor within that operation pass, and call `getBean()` at the end. If you recreate the accessor from `original` after each assignment, an update flow on an immutable object can lose values changed in earlier steps.

## 6. Type Conversion with ConvertingPropertyAccessor

Form data is often strings, whereas domain properties may be `Integer`, `UUID`, or a value object. When conversion is needed, wrap the original accessor with `ConvertingPropertyAccessor<T>` and pass an explicit `ConversionService`.

This wrapper converts the input value to the property type when setting, and provides the `getProperty(property, targetType)` overload to read in a convertible target type. [ConvertingPropertyAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/model/ConvertingPropertyAccessor.html).

```java
import org.springframework.core.convert.support.DefaultConversionService;
import org.springframework.data.mapping.model.ConvertingPropertyAccessor;

Customer customer = new Customer(42L, "Lan", 28);
var entity = mappingContext.getRequiredPersistentEntity(Customer.class);
var age = entity.getRequiredPersistentProperty("age");

var conversions = new DefaultConversionService();
var accessor = new ConvertingPropertyAccessor<Customer>(
        entity.getPropertyAccessor(customer), conversions);

accessor.setProperty(age, "29");

Object domainValue = accessor.getProperty(age);       // Integer with value 29
String textValue = accessor.getProperty(age, String.class); // "29"
Customer updated = accessor.getBean();
```

Here, `DefaultConversionService` provides string-and-number conversions suited for the example. For custom value objects such as `CustomerCode`, register the converters your application needs in the exact conversion service passed to the wrapper. Having registered converters in a store's configuration or in Spring MVC does not automatically alter the newly created `conversions` instance.

Converting to `String` on read only changes the representation of the read result; it does not change the `age` property's type in the object to a string. Conversely, when assigning `"abc"` to an `Integer`, conversion must report an error rather than silently ignoring it.

The wrapper's source code shows conversion based on property type, preserving already-compatible values, and forwarding `null`. This also means it is not a full JSON-to-domain-graph converter or a complete store mapper. [ConvertingPropertyAccessor source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/mapping/model/ConvertingPropertyAccessor.java).

### Distinguishing Null, Missing Property, and Missing Update Data

| Situation | Meaning |
| --- | --- |
| Property metadata not found | The property name does not belong to the model being queried |
| Property exists, `getProperty(...)` returns `null` | The property currently has no value on the object |
| Request does not contain key `age` | May mean keep age unchanged, depending on update contract |
| Request contains key `age` with value `null` | May mean clear age, if the application allows it |

For primitive-typed properties such as `int`, there is no Java `null` value to assign. For `Integer`, being able to hold `null` at the Java type level does not mean business rules or data constraints accept it.

If processing partial updates via a map, use `containsKey` to distinguish an absent key from a key with value `null`. Do not call `get(...)` and assume every `null` result means "leave unchanged."

## 7. Nested Properties Require a Property Path

The basic `PersistentPropertyAccessor` accepts a `PersistentProperty`, not an arbitrary expression string. `getRequiredPersistentProperty("address.city")` is not how you traverse two object levels.

If a domain type has an `address.city` structure, the proper access flow is:

1. Use `mappingContext.getPersistentPropertyPath("address.city", DomainType.class)` to obtain a path consisting of property metadata.
2. Obtain the extended accessor via `entity.getPropertyPathAccessor(bean)`.
3. Read or assign via the overload accepting `PersistentPropertyPath`.
4. Retrieve the current root object via `getBean()` after the update.

`PersistentPropertyPathAccessor<T>` extends the basic accessor to support paths. With standard assignment overloads, intermediate objects must be non-`null`; there is no guarantee that `address` will be auto-created just because you want to set `address.city`. Overloads accepting `AccessOptions` allow configuring behavior per the corresponding API. [PersistentPropertyPathAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentPropertyPathAccessor.html).

For example, if a customer does not yet have an address, an application service may require creating a valid `Address` first before updating the city. Auto-creating an empty object could violate rules requiring a country code or postal code.

For collections or maps, do not assume a string like `addresses[0].city` is supported like binding syntax in another framework. Choose an explicit API and traversal policy, and define which elements the application permits modifying.

## 8. A Controlled Access Helper

The example below illustrates keeping metadata, object, and conversion in a single flow. `allowedProperties` is a list configured by the application for the current operation; it is not an arbitrary list taken from the request.

```java
import java.util.Objects;
import java.util.Set;
import org.springframework.core.convert.ConversionService;
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.model.ConvertingPropertyAccessor;

public final class MetadataPropertyEditor {

    private final ConversionService conversions;

    public MetadataPropertyEditor(ConversionService conversions) {
        this.conversions = Objects.requireNonNull(conversions);
    }

    public <T> T assign(
            PersistentEntity<?, ?> entity,
            T bean,
            String propertyName,
            Object rawValue,
            Set<String> allowedProperties) {

        Objects.requireNonNull(entity, "entity");
        Objects.requireNonNull(bean, "bean");
        Objects.requireNonNull(propertyName, "propertyName");
        Objects.requireNonNull(allowedProperties, "allowedProperties");

        if (!entity.getType().isInstance(bean)) {
            throw new IllegalArgumentException("Metadata does not match object type");
        }

        if (!allowedProperties.contains(propertyName)) {
            throw new IllegalArgumentException("Property is not allowed to be modified");
        }

        PersistentProperty<?> property =
                entity.getRequiredPersistentProperty(propertyName);

        if (entity.isIdProperty(property) || entity.isVersionProperty(property)) {
            throw new IllegalArgumentException("Do not modify ID or version here");
        }

        if (rawValue == null && property.getType().isPrimitive()) {
            throw new IllegalArgumentException("Primitive cannot accept null value");
        }

        var accessor = new ConvertingPropertyAccessor<T>(
                entity.getPropertyAccessor(bean), conversions);

        accessor.setProperty(property, rawValue);
        return accessor.getBean();
    }
}
```

Usage example with `Customer` and a configured context:

```java
var editor = new MetadataPropertyEditor(new DefaultConversionService());
var entity = mappingContext.getRequiredPersistentEntity(Customer.class);
var editable = Set.of("displayName", "age");

Customer updated = editor.assign(entity, customer, "age", "29", editable);
```

The helper handles one direct property and returns the current object. It does not replace validating the age value, authorization to edit the specific customer, or tenant checks. The rule against modifying ID/version in the helper is an illustrative policy for a profile-update flow; specialized mapping components may have different responsibilities regarding those properties.

Also do not use `PersistentProperty.isWritable()` alone as the condition for "the user is allowed to edit." In the metadata contract, that method refers to whether the value is written to the datastore. Application edit permissions require their own policy. [Meaning of isWritable in PersistentProperty](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentProperty.html).

If combining multiple assignments into one operation, account for partial failure. A mutable object may have already received the first change before the second change fails. The accessor does not provide in-memory rollback. The application can prepare and validate data beforehand, or apply updates to a copy or new object fitting the domain model.

## 9. Boundaries with Storage, Auditing, and Access Optimization

### 9.1. Property Access Is Not Yet a Save Operation

After `setProperty`, the application only has a modified object state. The subsequent save flow must follow the module in use: repository, converter, transaction, and change tracking if applicable.

There is no general guarantee that simply mutating an arbitrary bean updates data in the store. Within a specific object-managed context, the framework may detect changes when a transaction completes; that behavior comes from the corresponding persistence context, not from the accessor contract.

The object mapping principles in the Commons documentation apply to modules that implement mapping themselves, such as MongoDB, Redis, Cassandra, and Relational. Spring Data JPA delegates mapping to the JPA provider. Therefore, do not use a Commons field-access example to deduce the exact way a JPA provider loads and updates entities. [Commons object mapping scope](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

### 9.2. Metadata Does Not Automatically Trigger Other Features

| Related Module Feature | What Must Be Configured or Executed Separately |
| --- | --- |
| Auditing | Auditing infrastructure, write timing, and the store's auditor source |
| Validation | Value rules and validation invocation point fitting the update flow |
| Optimistic locking | The data module's save and version-checking mechanism |
| Projection | Query result contract or output conversion layer |
| Derived query, QBE | Appropriate repository and query executor; accessor does not execute queries |

For example, being able to read `lastModifiedDate` via metadata does not automatically update the modification date when calling a setter. Similarly, setting a value on `version` is not equivalent to the data store checking for write conflicts.

### 9.3. Do Not Depend on Accessor Implementations

Spring Data has a bytecode-generating factory to speed up property access. This mechanism can use method handles or field/getter/setter access depending on metadata and runtime support conditions. [ClassGeneratingPropertyAccessorFactory API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/model/ClassGeneratingPropertyAccessorFactory.html).

Normal integration code should call `entity.getPropertyAccessor(bean)` and work against the interface. Do not cast the accessor to a generated class or assume every call uses reflection. When evaluating performance, benchmark on your actual domain classes, JDK, and deployment configuration.

Regarding lifecycle, an accessor holds a reference to the current object and can replace that reference. Create an accessor per operation pass; do not assume it can be safely shared across requests or threads. Besides potential overwrites, retaining an accessor for too long also keeps domain objects alive unnecessarily.

## 10. Common Errors and Observation Exercises

| Symptom | What to Check |
| --- | --- |
| Property not found | Java property name, domain type, and selected mapping context |
| Reading property returns `null` | Distinguish absent value from non-existent metadata |
| Assigning string to number fails | Whether the converting wrapper and right converter are used |
| Changes disappear with immutable entity | Whether `getBean()` is retrieved and used after updating |
| Second change loses first change | Whether the accessor is recreated from the old instance on each pass |
| Setter is not called | Whether mapping is using field access or property access |
| Assigned in memory but store unchanged | Corresponding save flow, transaction, and persistence context |
| Error assigning nested path | Correct path accessor used, or whether intermediate object is `null` |

In a demo application with a configured store and mapping context, run through the following scenarios:

1. Use `Customer` to read `displayName`, assign a new name, and call `getBean()`. Observe both the values and the reference relationship between input and output.
2. Repeat with `ImmutableCustomer`. Confirm the name on `original` stays unchanged while the name on the object returned from the accessor has changed.
3. Use the converting wrapper to assign `"29"`, then assign `"abc"` to `age`. Distinguish successful conversion from format errors rather than swallowing errors as the old value.
4. Compare a non-existent property with an existing property holding `null`. Then compare an update omitting the `age` key with an update containing the key set to `null`.
5. Use the helper with an allowed property, an unlisted property, and ID/version if declared by the domain. Explain what belongs to metadata and what belongs to application policy.
6. Extend a demo domain with `address.city`. Try accessing when `address` exists and when `address` is `null`, then design how to create a valid address before updating.
7. After modifying the object, execute the store's save flow and read it back to verify the data. Clearly distinguish in-memory access results from persisted results.

When explaining each result, state which context the metadata comes from, which entity the property belongs to, where the value is type-converted, and which object must proceed down the processing pipeline. Those details ensure `PersistentPropertyAccessor` is used in its proper role within Spring Data infrastructure.
