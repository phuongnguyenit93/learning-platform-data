# IdentifierAccessor and How to Read Identifiers

In Spring Data Commons' mapping infrastructure, `IdentifierAccessor` provides a way to read an identifier from a domain object without forcing calling code to know field names, getter names, or property access details. The accessor is obtained from entity metadata and bound to a specific object.

This abstraction is useful when building shared components such as event handlers, converters, or metadata utilities. Instead of always looking for a field named `id`, the component uses mapping metadata to ask: "What is this object's identifier?"

Reading an identifier must be distinguished from ID generation, checking whether a record exists, determining whether an entity is new, and converting an ID into its store representation. This lesson clarifies those boundaries, using MongoDB as an example of concrete metadata implementation.

## 1. The Minimal Contract of IdentifierAccessor

The interface belongs to the package:

```java
import org.springframework.data.mapping.IdentifierAccessor;
```

Two methods to know:

| Method | Result Type | When There Is No Identifier |
| --- | --- | --- |
| `getIdentifier()` | `Object`, nullable | Returns null |
| `getRequiredIdentifier()` | Non-null required `Object` | Throws `IllegalStateException` |

`IdentifierAccessor` has no generic parameter for the ID type. Therefore, the result is declared as `Object`, even though the actual value may be a `String`, `Long`, UUID, or another identifier type.

Example with a properly obtained accessor:

```java
Object nullableId = accessor.getIdentifier();
Object requiredId = accessor.getRequiredIdentifier();
```

Lacking an ID is a state that `getIdentifier()` allows representing. The required variant is used when, at that moment, the application requires the object to have an identifier.

### "Required" Only Requires Having a Value

`getRequiredIdentifier()` is not a business validator. If the accessor returns an empty string or a non-null zero, the required method does not assume that value is invalid for all business domains.

It also does not verify that the ID is unique, belongs to the right tenant, or points to an existing record. Those requirements must be handled at the appropriate application and store layers.

## 2. Obtaining an Accessor from PersistentEntity

The usual approach is to let metadata provide the accessor:

```java
import org.springframework.data.mapping.IdentifierAccessor;
import org.springframework.data.mapping.PersistentEntity;

IdentifierAccessor accessor = persistentEntity.getIdentifierAccessor(entity);
Object id = accessor.getIdentifier();
```

In this snippet, `persistentEntity` is metadata matching the domain type and `entity` is a specific object of that domain type.

The flow of responsibilities can be visualized as:

```text
Module's MappingContext
          |
          v
PersistentEntity for the domain type
          |
          +--> Which property is the ID?
          +--> Which access mechanism is used?
          +--> Is there a specialized accessor strategy?
          |
          v
IdentifierAccessor bound to an entity
          |
          v
Identifier value or missing-ID state
```

You should not instantiate an internal accessor implementation just to bypass metadata. The appropriate access method may depend on fields, properties, an immutable model, or other characteristics handled by the module.

### Distinguish Shared Metadata from Object-Bound Accessors

A `PersistentEntity` describes a domain type and can be managed and reused by the mapping context. An accessor, by contrast, is created for a specific object.

Do not store an accessor for order A in a shared field and then use it to read the ID of order B. Calling `getIdentifier()` does not take a new entity; it reads the identifier from the object the accessor is bound to.

## 3. MongoDB Example: ID Property Not Named id

### 3.1. Illustrative Model

```java
package example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("orders")
public class PurchaseOrder {

    @Id
    private String orderNumber;

    private String description;

    public PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber, String description) {
        this.orderNumber = orderNumber;
        this.description = description;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

The Java identifier property is `orderNumber`, marked with the annotation supported by MongoDB mapping. There is no field named `id`.

This example belongs to the MongoDB module. Do not apply `org.springframework.data.annotation.Id` to JPA and assume it replaces `jakarta.persistence.Id`; each module recognizes mappings using its own mechanism.

### 3.2. Retrieving Metadata and Reading the ID

Suppose the component has been provided `MongoMappingContext mappingContext` from the application's MongoDB configuration:

```java
import org.springframework.data.mapping.IdentifierAccessor;
import org.springframework.data.mongodb.core.mapping.MongoMappingContext;
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;

MongoPersistentEntity<?> metadata =
    mappingContext.getRequiredPersistentEntity(PurchaseOrder.class);

PurchaseOrder order = new PurchaseOrder(
    "ORD-2026-0042",
    "Keyboard order"
);

IdentifierAccessor accessor = metadata.getIdentifierAccessor(order);

Object id = accessor.getIdentifier();
Object requiredId = accessor.getRequiredIdentifier();
```

Here both `id` and `requiredId` hold the Java value `"ORD-2026-0042"`. Metadata helps the code locate the exact property mapped as the identifier, rather than hunting for a field with a hardcoded name.

If you need to know the Java property name to describe the metadata, you can check:

```java
if (metadata.hasIdProperty()) {
    String propertyName = metadata.getIdProperty().getName();
}
```

In the model above, that name is `orderNumber`. Checking whether an ID property exists avoids assuming every domain type declares a standard identifier property.

### 3.3. Null ID Before Saving

```java
PurchaseOrder pending = new PurchaseOrder(null, "New order");
IdentifierAccessor pendingAccessor = metadata.getIdentifierAccessor(pending);

Object idBeforeSave = pendingAccessor.getIdentifier();
```

`idBeforeSave` is null. Reading the ID does not trigger an identifier generation mechanism, perform an insert, or invoke a repository.

If you go on to call `pendingAccessor.getRequiredIdentifier()`, the method throws an error because the requirement to have an ID is not satisfied. This differs from failing to find metadata for `PurchaseOrder`.

## 4. Do Not Confuse Java Property Name with Storage Name

In the MongoDB example, the Java property `orderNumber` serves as the identifier and is mapped by the mapping infrastructure to the document's identifier field.

Keep these layers of information clear:

| Information | Example | Responsible Layer |
| --- | --- | --- |
| Java property name | `orderNumber` | Domain model and mapping metadata |
| Java value read from object | `"ORD-2026-0042"` | IdentifierAccessor |
| Identifier field name in MongoDB | `_id` | MongoDB mapping rules |
| Physical representation of value | String, ObjectId, or mapping-appropriate form | Converter and store |

`IdentifierAccessor` reads the value in the Java model. It does not by default return a value converted by a converter into BSON or the physical type of another database.

For instance, with a mapping that converts a String Java ID into another representation when writing, reading via the accessor must still be interpreted at the object layer. Do not cast the result directly to the physical storage type just because you know the store uses that type underneath.

Similarly, do not pass `_id` into reflection code to search for a field in `PurchaseOrder`. Storage name and property name are not the same concept.

## 5. Choosing Nullable vs. Required at the Right Time

### 5.1. Nullable Read When Lacking an ID Is a Valid State

Suitable situations include:

- A new object that has not yet gone through an ID generation mechanism.
- A diagnostic component needing to report whether an identifier is present or absent.
- Data preparation logic needing to preserve the distinction between missing an ID and having an ID.

You can convert the nullable value to an Optional at a utility boundary:

```java
import java.util.Optional;

Optional<Object> id = Optional.ofNullable(accessor.getIdentifier());
```

An empty Optional here means the accessor did not provide a non-null ID. It does not mean the object does not exist in memory or that no corresponding record exists in the database.

### 5.2. Required Read When the Contract Already Expects an ID

For example, after a successful save step under the store's contract, the next component may need the ID to build reference information. In that case, the mandatory requirement is expressed more clearly with:

```java
Object id = accessor.getRequiredIdentifier();
```

If the ID is still missing, the error exposes an unmet assumption instead of producing a fake string like `"null"`.

Do not use:

```java
String id = String.valueOf(accessor.getIdentifier());
```

to handle all ID types and absence cases. For a null value, `String.valueOf(...)` produces the string `"null"`, losing the fact that no identifier exists yet. For composite IDs, `toString()` is also not guaranteed to be the format used for lookups or API transport.

## 6. Managing Data Types When the Result Is Object

Casting is safe only when the mapping and ID type are already known:

```java
Object rawId = accessor.getRequiredIdentifier();

if (!(rawId instanceof String)) {
    throw new IllegalStateException("Expected Java identifier of type String");
}

String orderNumber = (String) rawId;
```

Do not cast to `Long` just because other entities in the system use numeric IDs. Different domain types can have different IDs.

A shared utility can accept the expected type and verify explicitly:

```java
import java.util.Objects;
import java.util.Optional;

import org.springframework.data.mapping.PersistentEntity;

public final class IdentifierReaders {

    private IdentifierReaders() {
    }

    public static <ID> Optional<ID> read(
            PersistentEntity<?, ?> metadata,
            Object entity,
            Class<ID> expectedIdType) {

        Objects.requireNonNull(metadata, "metadata must not be null");
        Objects.requireNonNull(entity, "entity must not be null");
        Objects.requireNonNull(expectedIdType, "Missing expected ID type");

        if (expectedIdType.isPrimitive()) {
            throw new IllegalArgumentException(
                "Use a wrapper type when checking the type of the ID value"
            );
        }

        Object rawId = metadata.getIdentifierAccessor(entity).getIdentifier();

        if (rawId == null) {
            return Optional.empty();
        }

        if (!expectedIdType.isInstance(rawId)) {
            throw new IllegalStateException(
                "Actual ID type does not match expected Java type"
            );
        }

        return Optional.of(expectedIdType.cast(rawId));
    }
}
```

Using it with the MongoDB metadata in the example:

```java
Optional<String> orderNumber = IdentifierReaders.read(
    metadata,
    order,
    String.class
);
```

The utility distinguishes two states: missing ID value returns an empty Optional; having an ID of the wrong type is an error. Do not swallow type errors and return an empty Optional, as that turns a misconfiguration into a normal absent state.

`Long.class` is appropriate when checking a value returned as an object; `long.class` does not represent a wrapper instance for `Class.isInstance(...)`. That is why the helper rejects primitive types as the expected type.

This helper only reads and checks types. It does not convert a String to a UUID, parse numeric IDs, or replace the store's converters.

## 7. Cases: With ID Property, Persistable, or Without ID

Common metadata in Commons, such as `BasicPersistentEntity`, can provide accessors based on the domain type's characteristics. Not every case is simply reading an annotated field.

### 7.1. Domain Type with a Mapped Identifier Property

The accessor can use the mapping infrastructure's property access mechanism to read the right value. The property may be accessed via field or property according to metadata and module capabilities.

The benefit is that the caller does not have to handle every difference between private fields, getters, or optimized access mechanisms on its own. Still, incorrect mapping can cause errors; an accessor does not automatically fix a domain model that is incompatible with the store.

### 7.2. Domain Type Implementing Persistable

Commons has the `Persistable<ID>` interface with `getId()` and `isNew()`. In metadata supporting this strategy, the accessor can obtain the identifier via the object's `getId()` contract.

Therefore, merely looking for an ID field via reflection can miss the reading mechanism selected by metadata. Nor should you conclude that any type lacking a conventional ID property cannot have an identifier via a supported accessor mechanism.

`Persistable.getId()` and `Persistable.isNew()` are two different pieces of information. An entity with an application-preassigned ID can still intentionally be treated as new according to its lifecycle strategy.

### 7.3. No Identifier That the Accessor Can Provide

For a plain object with no ID mapping and no alternative identifier mechanism supported by metadata, the accessor can represent the missing-ID state. `getIdentifier()` returns null; the required variant throws an error.

Do not confuse this with the store having no physical identifier at all. For instance, a document might have an identifier field on the storage side while the domain type does not map that value back to a property. Reading an identifier from an object and inspecting document structure are two separate tasks.

## 8. Accessor Is Neither a Snapshot Nor Transferable to a New Instance

An accessor is bound to the object passed when obtaining it. Do not treat creating an accessor as a deep copy of entity state.

With a mutable object and standard property access:

```java
PurchaseOrder order = new PurchaseOrder("ORD-A", "Sample order");
IdentifierAccessor accessor = metadata.getIdentifierAccessor(order);

Object firstRead = accessor.getIdentifier();

order.setOrderNumber("ORD-B");

Object laterRead = accessor.getIdentifier();
```

This example shows why an accessor should not be treated as an immutable ID snapshot. Deliberately changing the ID of an already-saved entity also carries distinct persistence implications and is not a recommended operation in business flows.

If you need to retain a value at a point in time for comparison, retain the read value according to the ID type's contract, rather than holding the accessor and assuming subsequent reads will reflect the old state.

### Immutable Objects or Save Returning a Different Instance

Some save or update flows return a different instance from the input. The old instance's accessor does not automatically switch to the new instance.

For example, a MongoDB repository might declare:

```java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface PurchaseOrderRepository
        extends MongoRepository<PurchaseOrder, String> {
}
```

After saving, read from the returned result:

```java
PurchaseOrder saved = repository.save(pending);

Object savedId = metadata
    .getIdentifierAccessor(saved)
    .getRequiredIdentifier();
```

`repository` is the `PurchaseOrderRepository` provided by the application. This snippet assumes a successful save created or preserved a mapping-compliant ID. Using `saved` adheres to the repository contract rather than relying on the assumption that the input instance is always mutated in place.

The accessor only has the responsibility of reading the ID. When a property needs to be written in the mapping infrastructure, that is a separate responsibility, potentially involving `PersistentPropertyAccessor` and the module's object-update mechanism. Do not look for an ID setter on `IdentifierAccessor`, as that interface does not define one.

## 9. Do Not Use IdentifierAccessor to Infer isNew

An overly simplistic inference is:

```java
boolean isNew = accessor.getIdentifier() == null;
```

This line only expresses a rule invented by the author. It is not guaranteed to match the newness strategy of the repository in use.

New state can be determined from:

- ID according to module rules.
- Version property with corresponding primitive or wrapper handling.
- `Persistable.isNew()`.
- A custom metadata strategy used by the infrastructure.

Therefore, if you need the exact decision used by the repository, use the appropriate new-state abstraction such as `EntityInformation.isNew(...)` or the module's corresponding mapping mechanism, instead of inferring it from a single ID read.

There is also no reverse implication that a non-null ID guarantees the record exists. An assigned ID may have been set before the first write; another object may carry the ID of a deleted record.

`IdentifierAccessor` does not provide a contract to check existence in the database. If a use case requires an existence check, that is a separate store-access operation and still must account for data changing between reads and writes.

## 10. Distinguishing from EntityInformation and PersistentPropertyAccessor

| Abstraction | Primary Scope | What Not to Infer |
| --- | --- | --- |
| `IdentifierAccessor` | Reads ID from an object bound to the accessor | Does not decide new-entity state or generate IDs |
| `EntityInformation<T, ID>` | Domain type info, ID type, ID extraction, and new state | Not the entity object itself |
| `PersistentEntity` | Mapping metadata of a domain type and how to obtain accessors | Does not guarantee every passed object is compatible |
| `PersistentPropertyAccessor` | Accesses properties per mapping, including capabilities beyond ID reading | Does not grant data modification permissions |
| Store converter | Converts between Java representation and storage representation | Not equivalent to reading the raw ID value from an object |

Required methods should also not be conflated into a single API. `IdentifierAccessor.getRequiredIdentifier()` and `EntityInformation.getRequiredId(entity)` have different names, declared types, and error contracts. When writing an integration layer, handle the exact abstraction in use instead of catching errors based on similar-sounding names.

In a JPA application, JPA-specific metadata may be a more suitable entry point for some needs. Do not assume every JPA entity is managed by `MongoMappingContext` or uses the same metadata-retrieval mechanism as the document example in this lesson.

## 11. Selecting the Domain Type and Handling Proxies Properly

Obtaining metadata using an object's runtime class can cause errors when the object is a proxy or a framework-generated class. The runtime class name is not necessarily the domain type that the mapping context is configured to manage.

If the component already knows the repository or domain type, use that information to find the appropriate metadata:

```java
MongoPersistentEntity<?> metadata =
    mappingContext.getRequiredPersistentEntity(PurchaseOrder.class);
```

This is not a requirement to always hardcode the class in every shared component. A generic utility can accept the domain type or metadata from a caller that already knows the context, rather than always inferring via `object.getClass()`.

If an incompatible object is passed to metadata, treat it as a contract error. Do not catch the error and return null as if the entity merely lacked an ID.

At minimum, distinguish these situations:

| Situation | Interpretation |
| --- | --- |
| Unable to obtain metadata for target domain type | Lookup issue or mapping configuration issue |
| Metadata and object are incompatible | Type selection or object passing error |
| Accessor exists but ID is unassigned | Missing-value state may be valid |
| ID exists but type differs from expected | Wrong type assumption or mapping needs verification |
| Required read while ID is still missing | Mandatory ID requirement is not satisfied |

Separating these situations prevents configuration errors from being masked as a normal empty Optional.

## 12. Common Pitfalls

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Cannot read ID when field is not named id | Searching for a field by hardcoded name | Use metadata and IdentifierAccessor |
| Cast causes ClassCastException | Assuming all entities use the same ID type | Check expected Java type before casting |
| ID turns into string `"null"` | Using String.valueOf to handle absence | Preserve null, Optional, or required contract |
| ID still missing after creating accessor | Assuming accessor auto-generates identifiers | Identify the store's proper ID assignment timing and mechanism |
| Reading old ID after operation returning new instance | Keeping the input object's accessor | Obtain an accessor for the returned result |
| One request reads another request's ID | Sharing an object-bound accessor via shared state | Create accessor per object for the current operation |
| Java ID cast to BSON or SQL type | Confusing value reading with storage conversion | Let the converter perform mapping |
| Entity misclassified as new | Treating null ID as the entire isNew strategy | Use the module's new-state determination mechanism |
| Metadata lookup fails with proxy | Inferring domain type from inappropriate runtime class | Use domain type or metadata from the managing context |
| Mapping error reported as missing ID | Catching all exceptions and returning null | Separate configuration errors, type errors, and absent values |

Reading an ID also does not verify read or write permissions. An entity with a valid identifier may still fall outside what the caller is authorized to modify; such checks belong in the appropriate business flow.

## 13. Self-Practice to Compare Identifier Reading

Use a module with properly configured mapping and observe each case in turn:

| Scenario | What to Confirm |
| --- | --- |
| ID property named `orderNumber` | Accessor retrieves the right value despite having no field named id |
| Object with null ID | getIdentifier returns null; does not auto-generate ID |
| Same object read via required variant | Missing-ID state is clearly reported via contract error |
| ID has a value but not the type helper expects | Not turned into an empty Optional |
| Java property name differs from storage field name | Value read at Java layer is not confused with physical name or type |
| Entity uses assigned ID before saving | Having an ID does not prove existence in the store |
| Object replaced by save result | New accessor binds to the actual instance to read |
| Metadata receives object of another domain type | Type error is separated from missing-ID case |
| Domain type implements Persistable | Understand metadata-supported getId reading and independence from isNew |

`IdentifierAccessor` keeps identifier reading small and clear: obtain the appropriate accessor from metadata, read the value on the right object, and handle present or absent ID states according to the current step's contract. Decisions about ID generation, storage conversion, newness state, and data-operation permissions belong to the appropriate components of Spring Data and the application.
