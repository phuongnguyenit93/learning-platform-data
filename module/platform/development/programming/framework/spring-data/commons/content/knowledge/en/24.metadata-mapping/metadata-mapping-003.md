# PersistentProperty, Association, and Property Relationships

In Spring Data's mapping model, a property has more than just a Java name and type. The framework also needs to know which domain type the property belongs to, whether it is an identifier or version, whether it holds one value or multiple values, and whether it represents a link recognized by the storage module.

`PersistentProperty` describes the **metadata of a property**. `Association` describes the **association metadata between property sides according to the module's model**. They do not hold data for a specific record and do not on their own determine the entire way relationships are loaded, saved, or queried.

This lesson belongs to the **Mapping Metadata** chapter of **SPRING_DATA_COMMONS**. The goal is to understand the shared abstractions for reading metadata semantically correctly, while respecting how each store maps objects, collections, maps, and references.

After this lesson, you will be able to:

- Distinguish `PersistentEntity`, `PersistentProperty`, and `Association`.
- Read metadata for names, owners, types, and special property roles.
- Distinguish composite properties, embedded objects, and module-recognized associations.
- Explain why a collection or a field named `customerId` is not enough to conclude there is an association.
- Design metadata-reading utilities that account for generic types, reference cycles, and differences between stores.

## 1. Three Metadata Layers to Keep Separate

| Abstraction | Main Question |
|---|---|
| `PersistentEntity` | How is this domain type described and mapped? |
| `PersistentProperty` | What characteristics does a property of the domain type have? |
| `Association` | How is a link described by the metadata model across properties? |

For example, an order has:

~~~text
PurchaseOrder
  id
  orderNumber
  shippingAddress
  items
  customer
~~~

At the data level, a `PurchaseOrder` object has concrete values for the fields above.

At the metadata level:

~~~text
PersistentEntity of PurchaseOrder
        |
        +--> PersistentProperty of id
        +--> PersistentProperty of orderNumber
        +--> PersistentProperty of shippingAddress
        +--> PersistentProperty of items
        +--> PersistentProperty of customer
                    |
                    +--> Association if the module recognizes
                         this as an association property
~~~

The fact that `shippingAddress` or `items` holds another domain type does not automatically prove they share the same association semantics as `customer`.

### 1.1. Metadata and Values Are Two Different Kinds of Information

| Information | Metadata or Data? |
|---|---|
| Property name is `orderNumber` | Metadata |
| Java type is `String` | Metadata |
| Value is `"ORD-2026-001"` | Data |
| Property is recognized as the identifier | Metadata |
| Referenced customer has id `"C01"` | Data |
| Module recognizes the property as an association | Metadata |

The same `PersistentProperty` can be used to describe many different order objects. It does not uniquely represent a field of a specific record.

## 2. What Does PersistentProperty Describe?

This type resides in the package:

~~~java
org.springframework.data.mapping.PersistentProperty
~~~

It uses self-referential generics of the form:

~~~java
PersistentProperty<P extends PersistentProperty<P>>
~~~

This structure allows a module to define its own property type and keep that type consistent across entity metadata, associations, and related APIs.

For example, the MongoDB module has `MongoPersistentProperty`. This is property metadata extended with MongoDB-specific information, not a different domain data class.

Some important methods:

| Group | Representative API | Meaning |
|---|---|---|
| Identification | `getName()`, `getOwner()` | Property name and the entity metadata that contains it |
| Type | `getType()`, `getTypeInformation()` | Java type and type descriptor with generic information |
| Container | `isCollectionLike()`, `isArray()`, `isMap()` | Characteristics of the data-holding type |
| Component | `getComponentType()`, `getMapValueType()` | Element type or map value type when determinable |
| Role | `isIdProperty()`, `isVersionProperty()` | Identifier or version property |
| Link | `isAssociation()`, `getAssociation()` | Whether it is a module-recognized link and its associated metadata |
| Persistence | `isTransient()`, `isWritable()` | Role in mapping and writability according to metadata |
| Annotation | `findAnnotation(...)` | Read annotations according to the property implementation's rules |

Information such as field, getter, setter, or access method may also be provided by metadata. You should not assume every property corresponds solely to a directly mutable field.

### 2.1. Owner Is the Containing Type

When examining `PurchaseOrder.customer`:

~~~text
property.getName()        -> customer
property.getOwner()       -> metadata of PurchaseOrder
property.getType()        -> Customer
~~~

The owner is not the target type of the reference. It is the entity metadata containing the property being inspected.

This distinction is important when building path names, reading annotations, or determining where mapping rules are declared.

### 2.2. Identifier and Version Roles Are Not Inferred Generally from Names

Do not write metadata tools following the rule:

~~~text
Name equals "id" means it is definitely the identifier.
Name equals "version" means it is definitely the version.
~~~

Modules have their own conventions and annotations. Use the `isIdProperty()` or `isVersionProperty()` metadata of the configured module.

Conversely, a field named `customerId` might simply be an application-managed reference value, not the identifier of the entity itself.

## 3. Java Types, Generic Types, and Element Types

Suppose the model has:

~~~java
private Address shippingAddress;
private List<LineItem> items;
private Map<String, Address> contactsByRole;
~~~

They should be read at two levels:

| Property | Container Type | Inner Data Type of Interest |
|---|---|---|
| `shippingAddress` | `Address` | The Address type itself |
| `items` | `List` | Element LineItem |
| `contactsByRole` | `Map` | Key String and value Address |

Reading only `getType()` on `items` gives the container type, which is not enough to traverse `LineItem` metadata.

`getTypeInformation()` holds a richer type description. For collections, you can use element information; for maps, you need to inspect the value type separately rather than assuming the same rule as a list.

Example reading the description:

~~~java
import org.springframework.data.mapping.PersistentProperty;

public static void printProperty(PersistentProperty<?> property) {
    String owner = property.getOwner().getType().getSimpleName();

    System.out.println(owner + "." + property.getName());
    System.out.println("type=" + property.getType().getName());
    System.out.println(
        "typeInformation=" + property.getTypeInformation()
    );
    System.out.println("collectionLike=" + property.isCollectionLike());
    System.out.println("map=" + property.isMap());

    if (property.isMap()) {
        System.out.println(
            "mapValueType=" + property.getMapValueType()
        );
    } else if (property.isCollectionLike() || property.isArray()) {
        System.out.println(
            "componentType=" + property.getComponentType()
        );
    }

    System.out.println("id=" + property.isIdProperty());
    System.out.println("version=" + property.isVersionProperty());
    System.out.println("association=" + property.isAssociation());
}
~~~

This code only reads metadata. It does not read or modify data of any order.

### 3.1. Do Not Assume Generic Types Are Always Determinable

A raw type such as:

~~~java
private List items;
~~~

loses element information compared to `List<LineItem>`.

Generic inheritance hierarchies may also require metadata in the right owner-type context to resolve type variables.

Therefore, metadata-reading utilities must handle cases where the element type or value type cannot be determined. Do not blindly assign `Object` and infer that it is a full-fledged entity with properties to traverse.

## 4. Association Does Not Mean Every Nested Object

A property can relate to another domain type in several ways:

1. Holding an object embedded into the current record.
2. Holding a collection of values stored with the aggregate.
3. Holding an identifier used by the application for lookup.
4. Holding a reference recognized and mapped by the module via a dedicated mechanism.
5. Representing a relationship according to the store's model.

`isAssociation()` answers according to the property implementation's rules, not merely whether the Java type is an application-defined class.

### 4.1. Composite Properties Differ from Recognized Associations

In a document store:

~~~java
private Address shippingAddress;
~~~

can be stored as an embedded object. The framework may need `Address` metadata to map child properties, but that does not force the property to have `isAssociation() == true`.

Conversely, a reference property with a module annotation may be recognized as an association.

Therefore:

~~~text
Having a nested domain type
        does not automatically imply
Being a module association
~~~

Similarly, "entity" in the Commons metadata API must not be automatically understood as "a class annotated with JPA's @Entity." How persistent types and simple types are recognized depends on the mapping context, converters, and module.

## 5. Concrete Example with MongoDB Mapping Metadata

This example chooses Spring Data MongoDB to provide a concrete mapping context. It does not establish a universal rule that every module classifies properties the same way as MongoDB.

### 5.1. Illustrative Model

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.DBRef;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("purchase_orders")
public class PurchaseOrder {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("order_no")
    private String orderNumber;

    private Address shippingAddress;

    private List<LineItem> items;

    private String[] tags;

    private Map<String, Address> contactsByRole;

    @DBRef
    private Customer customer;

    private String customerId;

    @Transient
    private BigDecimal displayTotal;
}
~~~

Related types:

~~~java
public class Address {
    private String city;
    private String postalCode;
}
~~~

~~~java
import java.math.BigDecimal;

public class LineItem {
    private String sku;
    private Integer quantity;
    private BigDecimal unitPrice;
}
~~~

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public class Customer {
    @Id
    private String id;

    private String displayName;
}
~~~

The code only shows fields for metadata analysis. MongoDB mapping can use field access; there is no need to add getters/setters just for the metadata-reading examples below to see the properties.

Assume no custom converter changes how Address, LineItem, or Customer is mapped in the example.

### 5.2. Classification by Storage Meaning

| Property | Meaning in Example |
|---|---|
| `id` | Identifier recognized by module metadata |
| `version` | Version property |
| `orderNumber` | String property, with a stored field name differing from the Java name |
| `shippingAddress` | Embedded object |
| `items` | Collection of values mapped inside the document |
| `tags` | Array of string values |
| `contactsByRole` | Map whose values are Address objects |
| `customer` | Reference marked with `@DBRef` |
| `customerId` | A string value; the field name does not create an association on its own |
| `displayTotal` | Property excluded from storage by `@Transient` |

With the standard mapping configuration in the example, `customer` is an association recognized by the module via `@DBRef`. Embedded objects and value collections do not automatically become associations just because they contain application-defined types.

The name `customerId` does not automatically create a foreign-key constraint, does not automatically look up Customer, and does not automatically synchronize with `customer`.

In a real model, keep both fields only if the application has an explicit contract for their roles. The lesson uses both to illustrate metadata differences.

### 5.3. Reading Properties from the Mapping Context

Assuming `mappingContext` is a configured `MongoMappingContext` in the application:

~~~java
import org.springframework.data.mongodb.core.mapping.MongoPersistentEntity;
import org.springframework.data.mongodb.core.mapping.MongoPersistentProperty;

MongoPersistentEntity<?> entity =
    mappingContext.getRequiredPersistentEntity(PurchaseOrder.class);

MongoPersistentProperty orderNumber =
    entity.getRequiredPersistentProperty("orderNumber");

MongoPersistentProperty items =
    entity.getRequiredPersistentProperty("items");

MongoPersistentProperty customer =
    entity.getRequiredPersistentProperty("customer");

printProperty(orderNumber);
printProperty(items);
printProperty(customer);
~~~

`printProperty` is the helper from section 3.

Notable observations:

- The Java property name remains `orderNumber`, even though the stored field name is `order_no`.
- `items` has a container type and holds LineItem element information.
- `customer` has type Customer and is recognized by the module as an association.
- The owner metadata of all three properties is PurchaseOrder.

`getRequiredPersistentProperty` is suitable when the property name is a strict requirement of the tool; if absent, the method fails according to contract instead of returning a hypothetical property.

When the input name might not exist, use `getPersistentProperty(...)` and handle the missing-metadata case.

### 5.4. Transient Properties May Not Be in the Registered Metadata Set

Do not expect every Java field to appear as a traversable property in `PersistentEntity`.

For example:

~~~java
MongoPersistentProperty displayTotal =
    entity.getPersistentProperty("displayTotal");
~~~

The module may exclude transient properties from the registered persistent property set, so the lookup result may be absent.

`isTransient()` is part of the property metadata contract; that does not mean iterating over persistent properties will always yield transient properties as well.

Therefore, do not write assertion logic like "displayTotal must be found and then its transient flag must be true." Also check whether the property is present in the metadata set provided by the API.

## 6. Reading Association Without Misassigning Semantics

`Association<P>` resides in the package `org.springframework.data.mapping`.

It can be obtained from a property recognized by the module as an association:

~~~java
import org.springframework.data.mapping.Association;
import org.springframework.data.mapping.PersistentProperty;

Association<?> association = customer.getAssociation();

if (association != null) {
    printAssociationSide("inverse", association.getInverse());
    printAssociationSide("obverse", association.getObverse());
}
~~~

Helper:

~~~java
public static void printAssociationSide(
        String side,
        PersistentProperty<?> property) {

    if (property == null) {
        System.out.println(side + "=no metadata on this side");
        return;
    }

    System.out.println(
        side + "="
            + property.getOwner().getType().getSimpleName()
            + "."
            + property.getName()
    );
}
~~~

The helper checks for null on each side so it does not assume reciprocal metadata always exists.

The names `getInverse()` and `getObverse()` are names in the association abstraction. Do not use them to immediately infer JPA's owning side, `mappedBy`, foreign keys, or cascade rules.

You must read the meaning that the module implementation assigns to the sides. A unidirectional link does not require a corresponding property on the target type.

### 6.1. Association Links Metadata, Not a Customer Object

An `Association` is not:

- A Customer already loaded from the database.
- A cursor used to fetch Customer.
- A SQL join executed immediately when calling the metadata getter.
- A universal cascade rule for all stores.

Reading the association only helps understand the mapping model. How references are resolved into data and when they are fetched depends on converters, reference resolvers, repositories, or module mechanisms.

### 6.2. Having an Association Does Not Auto-Generate a Bidirectional Relationship

If PurchaseOrder references Customer, do not infer that Customer automatically has a collection of orders.

To have the reverse traversal direction, the model or queries must be designed accordingly. Even when properties exist on both sides, data is not automatically synchronized just because metadata describes the link.

### 6.3. Association Does Not Automatically Guarantee Referential Integrity

In the `@DBRef` example, metadata does not create a relational foreign-key constraint in the SQL sense. If target data does not exist, how it is handled belongs to the module and application design.

Do not infer from the association flag that the framework will automatically save a new Customer when saving PurchaseOrder, automatically delete related orders, or automatically maintain the entire object graph.

## 7. Three Null Cases to Distinguish

| Case | Meaning |
|---|---|
| Property lookup yields no result | No matching property metadata in the entity metadata in use |
| `property.getAssociation()` yields no result | No association metadata for that property according to the implementation |
| Value of `order.customer` is null | A specific data object has no Customer value |

A property with association metadata can still hold a null value in a specific object.

Conversely, a non-association property can still hold an Address object with multiple child values.

Do not use the presence of data to alter metadata classification per record.

## 8. Metadata Is Not an API for Reading Values from an Instance

To read a value, you need a data object and the corresponding access mechanism.

The relevant abstraction is `PersistentPropertyAccessor`. Generic helper example:

~~~java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public static <T, P extends PersistentProperty<P>> Object readValue(
        PersistentEntity<T, P> entity,
        P property,
        T instance) {

    return entity.getPropertyAccessor(instance)
        .getProperty(property);
}
~~~

Here:

- `entity` and `property` describe the model.
- `instance` is the concrete data object.
- The accessor reads the value via the supported access mechanism.

Do not turn `property.getName()` into manual reflection into a private field when the framework already provides a suitable accessor.

With immutable models, modifying a property may require a constructor or object reconstruction mechanism. The `isWritable()` flag should not be understood as "any object can be mutated arbitrarily via reflection."

You must also separate changing a value in an object from saving that value back to the store. Metadata and accessors do not replace a persistence operation.

## 9. Collection, Map, and Link Multiplicity Are Independent Axes

A property should be classified along multiple independent questions:

| Question | Example Information |
|---|---|
| What is the container type? | Single value, array, collection, or map |
| What is the inner value type? | String, LineItem, Address, or Customer |
| Does the module recognize an association? | Yes/No per mapping rules |
| In what structure is the data stored? | Embedded, reference, or other structure |
| Who manages the data lifecycle? | Aggregate, separate entity, or application rules |

Compare:

~~~java
private List<LineItem> items;
~~~

with:

~~~java
@DBRef
private List<Customer> reviewers;
~~~

Both hold multiple elements. Yet in the MongoDB example, one side can be an embedded value list, while the other is a list of references recognized by the module.

The `isCollectionLike()` flag does not replace `isAssociation()`. Neither one by itself tells you:

- Whether data is loaded lazily.
- Whether related elements are automatically saved or deleted.
- Whether uniqueness or required constraints exist.
- Whether a join or separate query is needed on read.

With maps, there is also a distinction between map keys and map values. Do not treat every dynamic key as a statically declared Java property.

## 10. From a Single Property to a Property Path

A path such as:

~~~text
shippingAddress.city
~~~

consists of multiple properties:

~~~text
PurchaseOrder.shippingAddress
Address.city
~~~

To understand it completely, you need to:

1. Find metadata for `shippingAddress` in owner PurchaseOrder.
2. Determine the value type described by the property.
3. Obtain the appropriate metadata for Address if the context supports it.
4. Find property `city` in Address.

A single property does not by itself hold the full meaning of every path passing through it.

### 10.1. Java Path Names Differ from Storage Paths

In the example:

~~~text
Java name: orderNumber
Storage name: order_no
~~~

Shared metadata utilities should keep these two roles distinct. Module metadata can supplement field names, column names, or corresponding storage information.

Do not replace Java names with storage names and use them arbitrarily across all repository APIs. Derived queries, projections, sorts, or matchers have their own path acceptance rules.

### 10.2. Traversing a Collection Requires Query Semantics

A conceptual path:

~~~text
items.sku
~~~

is not just reading a field on a single object. It traverses multiple LineItems.

A query must specify what is required:

- Does at least one element have a matching sku?
- Must all elements match?
- Must two conditions both hold on the same element, or can they hold on two different elements?

Metadata helps reveal that a collection is being traversed; it does not choose query quantifiers on behalf of the application.

For example:

~~~text
items with sku = A
AND items with quantity > 10
~~~

may need the requirement "same LineItem." Merely resolving two metadata paths does not prove a query API has expressed that constraint accurately.

### 10.3. Traversing a Map Requires Handling Dynamic Keys

With:

~~~java
Map<String, Address> contactsByRole;
~~~

metadata knows the map value is Address, but does not inherently know which keys exist in the data, such as `billing` or `shipping`.

How a specific key is accessed in a query depends on the store. Do not blindly concatenate with dots and assume every backend interprets it identically.

## 11. Traversing the Metadata Graph Without Cycles

A metadata reporting tool might want to traverse all related types.

However, the model can contain cycles:

~~~text
PurchaseOrder -> Customer -> PurchaseOrder -> ...
~~~

If the tool keeps recursing whenever it encounters a complex type, it can loop infinitely.

A design must decide:

- Traverse embedded structures only, or references too?
- Follow associations to target types or not?
- Stop at simple types under which configuration?
- What is the depth limit?
- How is an already-encountered type or path identified?

### 11.1. Reporting Purpose Determines How Visited Nodes Are Marked

There are two different purposes:

| Purpose | Handling to Consider |
|---|---|
| List all types in the graph | Can globally mark encountered types |
| Enumerate all paths from a root | Must maintain path context and break cycles along the current branch |

If PurchaseOrder has both `shippingAddress` and `billingAddress`, marking Address globally visited right after the first branch can cause paths in the second branch to be missed.

Conversely, if you only need a list of types, repeating every property of Address for each path may be unnecessary.

With generic models, an identification key using only `Class<?>` sometimes fails to preserve type distinctions. When you need to distinguish generic contexts, use appropriate type information from metadata.

### 11.2. Identify Storage Structure Before Recursing

Not every complex Java type should be expanded into a property tree.

A value type like Money may be stored by a converter as a simple representation. In that case, the tool must follow the actual mapping/conversion configuration instead of merely seeing a class with multiple fields.

Similarly, following an association to another entity is a choice made by the tool; it does not carry the same meaning as expanding an embedded object inside the same document or aggregate.

### 11.3. Algorithm Outline

~~~text
describe(property, path, ancestors):
    output name, owner, type, and metadata flags

    if property is an association:
        output association metadata
        decide whether to follow to the related type

    determine value type:
        map -> inspect map value type
        collection/array -> inspect element type
        otherwise -> inspect property type

    if type is undetermined, is a simple type, or reaches limit:
        stop

    if type creates a cycle on the current path:
        record cycle and stop branch

    get persistent entity from configured context
    iterate properties per that entity's API contract
~~~

This is an illustrative algorithm, not a guarantee that a single Commons API can infer all storage types and lifecycles of every store.

When using property-traversal and association-traversal callbacks, read the contract of the corresponding API. Do not mechanically sum both results and assume they are always two disjoint sets across every metadata access pattern.

## 12. Mapping Context Must Match the Real Environment

Metadata has meaning within the context that created it.

An application-configured context can know:

- Types recognized as persistent types.
- Types considered simple types.
- Module naming rules and annotations.
- Generic information and related mapping characteristics.
- Configuration coordinated with the module's conversions.

If a tool creates another context on its own and omits those configurations, the results may diverge from how the application actually reads and writes data.

For example, the application has a special converter for Address, yet the tool recurses into Address's fields under default assumptions. The report could then describe a structure that does not match the stored data.

Reading metadata in the right context is usually much more reliable than scanning `getDeclaredFields()` yourself and guessing all rules.

## 13. Do Not Apply One Store's Model Intact to Another Store

| Context | Point to Distinguish |
|---|---|
| MongoDB | Embedded objects and references such as DBRef have their own mapping |
| JDBC/R2DBC | Aggregate structures, child tables, and identifier references follow module rules |
| JPA | Relationships and entity metadata are tied to JPA metamodel, mapping, and provider |
| Tools using Commons | Can rely only on the shared contract actually provided by the implementation |

For example, JPA has concepts like `@ManyToOne`, `@OneToMany`, owning side, and `mappedBy`. Do not take the `Association` result from a MongoDB context to explain those concepts instead.

Nor should you assume every JPA module provides the exact same mapping context with a MongoDB-like property model. Some JPA metadata needs go through the metamodel and module/provider-specific abstractions.

What can be shared is how to ask questions: who is the owner, what type does the property have, what does the container hold, which role does the module recognize, and which store mechanism is responsible for execution.

## 14. Practical Applications of Property Metadata

Several tools can leverage `PersistentProperty` and `Association`:

| Tool | Value of Metadata | Boundary to Keep Clear |
|---|---|---|
| Model structure reporting | Lists owner, name, type, and roles | Not a complete replica of the database schema |
| Mapping diagnostic tools | Compares Java names, annotations, and module metadata | Must use the real context |
| Building property paths | Knows type and container traversal steps | Does not prove a query API supports that path |
| Supporting generic rule checks | Identifies id, version, and property traits | Does not replace business validation |
| Object read/write tools | Combines metadata with property accessors | Does not persist data to the store on its own |
| Generating data representations | Knows types and links to choose presentation | Needs its own serialization and cycle-handling contract |

You should not auto-generate an API that updates every property just because metadata says they exist. Which properties are editable belongs to the application contract; identifiers, versions, and computed values have different roles.

## 15. Common Confusions

| Confusion | Correct Understanding |
|---|---|
| `PersistentProperty` holds a record's value | It describes the property; reading values requires an instance and accessor |
| Owner of `PurchaseOrder.customer` is Customer | Owner is PurchaseOrder metadata |
| Every nested class is an association | Embedded objects and associations are different classifications |
| Every collection is a link to a separate entity | A collection can hold simple values or embedded values |
| A field named `customerId` creates a reference on its own | Requires appropriate rules/annotations/module support or application logic |
| `getType()` is sufficient for all generic types | Container and element types must be distinguished |
| Null property lookup means null data | It means no metadata exists in the current lookup |
| Having an association means target data always exists | Metadata does not automatically enforce referential integrity |
| Having both metadata sides means data auto-syncs | Lifecycle and synchronization depend on the store and application |
| Association side names mean JPA owning/inverse | That semantics must not be assigned generically |
| Transient fields always appear during iteration | The module may exclude them from the persistent properties set |
| Traversable metadata means queries support it | Query capability also depends on the API and module |

## 16. Practice Exercises

### 16.1. Build a Property Table

With the MongoDB model in section 5, inspect metadata and fill in:

| Property | Owner | Container Type | Element/Value Type | Special Role | Association? |
|---|---|---|---|---|---|
| id |  |  |  |  |  |
| orderNumber |  |  |  |  |  |
| shippingAddress |  |  |  |  |  |
| items |  |  |  |  |  |
| contactsByRole |  |  |  |  |  |
| customer |  |  |  |  |  |
| customerId |  |  |  |  |  |

Use only metadata from the context to draw conclusions; do not label associations based on field names.

### 16.2. Observe Differences Between Metadata and Data

Create two PurchaseOrder objects in a learning application:

- One object with a customer.
- One object with customer set to null.

Verify that the property metadata of `customer` still describes the exact same mapping rule. Then use the appropriate accessor to observe the two different values.

Reading metadata itself does not require calling a repository to load a customer.

### 16.3. Controlled Model Changes

In a practice environment:

1. Compare a Customer property with `@DBRef` against an embedded Customer property.
2. Compare `List<LineItem>` against raw `List` and observe element type information.
3. Add a second Address property to verify the path-listing algorithm does not drop branches.
4. Create a type reference cycle and verify the tool has a stopping condition.
5. Check lookup of the `@Transient` property instead of assuming it must appear.
6. Observe `orderNumber` compared to stored name `order_no`.

### 16.4. Explain Results Yourself

For each observation, answer:

- Does this information belong to metadata or an object's value?
- Is the conclusion based on the Commons contract or MongoDB rules?
- Is generic information needed to understand the property properly?
- Are you inferring too much about fetching, cascading, or querying from a single metadata flag?

A reliable way to read metadata always separates the layers: property describes the property, association describes links recognized by the module, accessor works with instance values, and the store decides how persistence executes. Keeping these layers clear helps use Spring Data Commons abstractions accurately with the model and capabilities of each data store.
