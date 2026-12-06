# Querying Basic, Singular, and Collection Attributes in the JPA Metamodel

In the Java Persistence API (JPA), an entity is not just a Java class annotated with `@Entity`. To the persistence provider, an entity also has a **metadata model**: which attributes are managed by persistence, what their Java types are, whether an attribute is a basic value, an embedded object, a one-to-one relationship, a many-to-one relationship, or a collection, and structural details that can be used to build a Criteria Query.

Jakarta Persistence provides the **Metamodel API** in the `jakarta.persistence.metamodel` package so applications can look up this model in a standardized way. For example, from `PurchaseOrder.class`, we can determine:

- `id` is a singular attribute, also a primary key, with persistent kind `BASIC`.
- `version` is a singular attribute, a versioned field.
- `customer` is a singular attribute, yet a `MANY_TO_ONE` relationship, **not** a basic attribute.
- `shippingAddress` is a singular attribute with `EMBEDDED` mapping.
- `lines` is a `List<OrderLine>` and is described by `ListAttribute`.
- `labels` is a `Set<String>` of `@ElementCollection`, described by `SetAttribute`.
- `notes` is a `Map<String, String>` of `@ElementCollection`, described by `MapAttribute`.

This distinction matters when writing dynamic query builders, generic repositories, mapping inspection tools, form builders, search APIs, or entity statistics tools without manually scanning annotations via reflection.

This lesson focuses on **querying basic, singular, and collection attributes** in the context of the *Metadata and Schemas* chapter. It covers the runtime metamodel structure, the `Attribute`, `SingularAttribute`, and `PluralAttribute` interfaces, the subtypes `CollectionAttribute`, `SetAttribute`, `ListAttribute`, and `MapAttribute`, calling `getAttribute`/`getSingularAttribute`/`getPluralAttribute`/`getList`/`getSet`/`getMap`, Criteria API examples, the static metamodel, and limitations when using metadata to infer the database schema.

---

## 1. What is the Metamodel, and why is it needed?

Suppose we have a class:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    private String displayName;

    @OneToMany(mappedBy = "customer")
    private Set<PurchaseOrder> orders;
}
```

We can use Java reflection to see three fields. However, plain reflection does not automatically tell you that `orders` is mapped by the provider as a `ONE_TO_MANY`, that `displayName` is a basic persistent field, or which Java member is actually chosen according to the JPA field/property access strategy.

The JPA Metamodel describes **the persistent model recognized by the provider** after processing annotations, XML mappings, and related mapping rules.

```java
Metamodel metamodel = em.getMetamodel();

EntityType<Customer> customerType =
    metamodel.entity(Customer.class);
```

From `customerType`, the application can list or look up the attributes managed by the provider.

### 1.1. Runtime metamodel differs from Java reflection

- **Reflection** looks at the Java class: fields, methods, generic declarations, and annotations.
- **JPA Metamodel** looks at the actual persistent attributes according to the JPA provider's model.
- **JDBC DatabaseMetaData** looks at the connected database: tables, columns, keys, indexes, and physical structures.

These three sources answer different questions and do not replace each other.

### 1.2. Metamodel is not synonymous with the database schema

`Attribute.getName()` provides the name of the **persistent attribute** in the Java model, not the SQL column name after applying `@Column`, naming strategies, XML overrides, or inheritance mappings.

For example:

```java
@Column(name = "display_name")
private String displayName;
```

The metamodel attribute name is `"displayName"`, while the physical column may be `display_name`. Never assume `getName()` is the SQL column name.

### 1.3. Metamodel does not create or alter schemas itself

The Metamodel serves introspection and type-safe query construction. It is not a migration tool replacing Flyway, Liquibase, database DDL, or provider schema management features.

---

## 2. Key interfaces in the Metamodel API

Overview diagram:

```text
jakarta.persistence.metamodel.Metamodel
    |
    +-- EntityType<X>
    +-- EmbeddableType<X>
    +-- MappedSuperclassType<X>
    |
    +-- Queried ManagedType<X> instances
            |
            +-- Attribute<X,Y>
                 |
                 +-- SingularAttribute<X,T>
                 |
                 +-- PluralAttribute<X,C,E>
                       |
                       +-- CollectionAttribute<X,E>
                       +-- SetAttribute<X,E>
                       +-- ListAttribute<X,E>
                       +-- MapAttribute<X,K,V>
```

The diagram shows conceptual relationships; in the API, `EntityType`, `EmbeddableType`, and `MappedSuperclassType` extend the `ManagedType` branch, while the attribute interfaces have their own generic parameters.

### 2.1. Metamodel

Entry point:

```java
Metamodel mm = em.getMetamodel();
```

Or:

```java
Metamodel mm = emf.getMetamodel();
```

Commonly used methods:

```java
mm.getEntities();
mm.getEmbeddables();
mm.getManagedTypes();

mm.entity(PurchaseOrder.class);
mm.embeddable(Address.class);
mm.managedType(PurchaseOrder.class);
```

`entity()` is used when the class is mapped as an entity. `embeddable()` is used for `@Embeddable`. `managedType()` covers supported JPA managed types.

### 2.2. Type<X>

`Type<X>` represents JPA type information:

```java
Class<?> javaType = type.getJavaType();

Type.PersistenceType kind =
    type.getPersistenceType();
```

`PersistenceType` has kinds such as `BASIC`, `ENTITY`, `EMBEDDABLE`, and `MAPPED_SUPERCLASS`.

This is the **kind of a JPA type**, distinct from `Attribute.PersistentAttributeType`, which describes how an **attribute** is mapped.

### 2.3. ManagedType<X>

`ManagedType` provides methods to list and retrieve persistent attributes, including inherited attributes or only directly declared attributes.

### 2.4. Attribute<X,Y>

`Attribute` describes a persistent attribute of managed type `X`, with Java value type `Y`.

### 2.5. SingularAttribute and PluralAttribute

- `SingularAttribute<X,T>`: a **single-valued** attribute, with value type `T`.
- `PluralAttribute<X,C,E>`: a **collection-valued** attribute, with Java container type `C` and element type `E`.

There is no rule that "singular = basic." A `@ManyToOne` relationship is still a `SingularAttribute`, whereas an `@ElementCollection` can contain **basic elements** yet is a `PluralAttribute`.

---

## 3. Sample entity model for practice

To illustrate the metadata kinds, we use a simple order model with customers, order lines, shipping address, and collection values.

### 3.1. Mapped superclass: Auditable

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
public abstract class Auditable {

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

`createdAt` and `updatedAt` are persistent attributes inherited by child entities. This helps distinguish `getAttributes()` from `getDeclaredAttributes()` later on.

### 3.2. Embeddable: Address

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Embeddable
public class Address {

    @Column(name = "street")
    private String street;

    @Column(name = "city")
    private String city;

    @Column(name = "postal_code")
    private String postalCode;

    protected Address() {}

    public String getCity() { return city; }
}
```

When an entity uses `@Embedded Address`, the Address attribute is **singular**, but its persistent attribute type is `EMBEDDED`, not `BASIC`.

### 3.3. Customer

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String displayName;

    @OneToMany(mappedBy = "customer")
    private Set<PurchaseOrder> orders = new HashSet<>();

    protected Customer() {}

    public Long getId() { return id; }
}
```

`displayName` is basic singular. `orders` is a plural one-to-many association.

### 3.4. PurchaseOrder

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.*;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder extends Auditable {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Embedded
    private Address shippingAddress;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    @ElementCollection
    @CollectionTable(
        name = "order_label",
        joinColumns = @JoinColumn(name = "order_id")
    )
    @Column(name = "label")
    private Set<String> labels = new HashSet<>();

    @ElementCollection
    @CollectionTable(
        name = "order_note",
        joinColumns = @JoinColumn(name = "order_id")
    )
    @MapKeyColumn(name = "note_key")
    @Column(name = "note_value")
    private Map<String, String> notes = new HashMap<>();

    @Transient
    private String viewOnlySummary;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
}
```

### 3.5. OrderLine

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}
}
```

This model provides enough examples of basic attributes, embedded objects, to-one, to-many, Set, List, Map, and inherited attributes.

---

## 4. Expected metadata table for PurchaseOrder

| Attribute name | Java type | Singular or Plural? | Persistent attribute type |
|---|---|---|---|
| `id` | `Long` | Singular | `BASIC` |
| `version` | `long` | Singular | `BASIC` |
| `orderNumber` | `String` | Singular | `BASIC` |
| `shippingAddress` | `Address` | Singular | `EMBEDDED` |
| `customer` | `Customer` | Singular | `MANY_TO_ONE` |
| `lines` | `List<OrderLine>` | Plural/List | `ONE_TO_MANY` |
| `labels` | `Set<String>` | Plural/Set | `ELEMENT_COLLECTION` |
| `notes` | `Map<String,String>` | Plural/Map | `ELEMENT_COLLECTION` |
| `createdAt` | `Instant` | Singular, inherited | `BASIC` |
| `updatedAt` | `Instant` | Singular, inherited | `BASIC` |
| `viewOnlySummary` | `String` | Not in persistent metamodel | `@Transient` |

A point worth emphasizing: `@Transient` is not a persistent `BASIC` or `SingularAttribute` merely because it is a String field. The Metamodel lists **persistent attributes**, not all Java fields.

---

## 5. Obtaining the Metamodel from EntityManager and EntityManagerFactory

Inside a service:

```java
@PersistenceContext
private EntityManager em;

public void inspect() {
    Metamodel metamodel = em.getMetamodel();

    EntityType<PurchaseOrder> orderType =
        metamodel.entity(PurchaseOrder.class);
}
```

If the application has an `EntityManagerFactory`:

```java
EntityManagerFactory emf = ...;

Metamodel metamodel = emf.getMetamodel();
```

### 5.1. Lifecycle differences

`EntityManager` is tied to a persistence context and is not thread-safe. `EntityManagerFactory` is used to create EntityManagers and provides the metadata model for the persistence unit; introspection can be performed at startup rather than opening a transaction just to read attribute names.

### 5.2. No need to query a DB row to inspect metadata

Looking up the metamodel does not require executing a `SELECT` on the PurchaseOrder table. The provider has already resolved mappings during bootstrap.

### 5.3. Providers may construct metadata in their own way

Some providers build metadata when EntityManagerFactory initializes; others may have lazy initialization or generated-model integration. However, code using the JPA metamodel API should not depend on vendor-specific internal descriptor classes.

### 5.4. Metamodel per persistence unit

If an application has multiple persistence units, each `EntityManagerFactory` has its own model. Do not assume an entity with the same Java class in two persistence units has identical mappings/cache/attributes.

---

## 6. Listing all managed types

```java
Metamodel mm = emf.getMetamodel();

for (ManagedType<?> type : mm.getManagedTypes()) {
    System.out.println(
        type.getJavaType().getName()
    );
}
```

You can narrow by category:

```java
for (EntityType<?> entity : mm.getEntities()) {
    System.out.println(
        entity.getName() + " -> " +
        entity.getJavaType().getName()
    );
}
```

For embeddables:

```java
for (EmbeddableType<?> type : mm.getEmbeddables()) {
    System.out.println(
        type.getJavaType().getSimpleName()
    );
}
```

### 6.1. Entity name differs from class name

`EntityType.getName()` returns the entity name in the JPA model, which may be the name declared via `@Entity(name = "...")`, not necessarily equal to the Java simple class name or the SQL table name.

### 6.2. Mapped superclasses are also managed types

`Auditable` has no standalone table like an entity in the sample model, yet `@MappedSuperclass` carries inherited persistent attributes. It can be retrieved via `managedType()` and yields `MappedSuperclassType` in the JPA metamodel.

### 6.3. Do not treat metadata iteration order as business ordering

`getEntities()` and `getAttributes()` return sets; you should not assume iteration order reflects DB column order or field declaration order in source code.

---

## 7. General Attribute lookup by name

```java
EntityType<PurchaseOrder> orderType =
    emf.getMetamodel().entity(PurchaseOrder.class);

Attribute<? super PurchaseOrder, ?> attribute =
    orderType.getAttribute("orderNumber");
```

The `Attribute<X,Y>` interface provides essential information:

```java
String name = attribute.getName();

Class<?> javaType = attribute.getJavaType();

Attribute.PersistentAttributeType kind =
    attribute.getPersistentAttributeType();

boolean association = attribute.isAssociation();

boolean collection = attribute.isCollection();

ManagedType<?> declaringType =
    attribute.getDeclaringType();

java.lang.reflect.Member member =
    attribute.getJavaMember();
```

### 7.1. Attribute.getName()

This is the **persistent attribute name** in the JPA model, such as `"orderNumber"`, not the SQL column `"order_number"`.

### 7.2. getJavaType()

This is the Java type of the value/attribute. For `String orderNumber`, the result is `String.class`. For `List<OrderLine> lines`, the result is the raw Java container class/interface such as `List.class`, not `OrderLine.class`.

### 7.3. getPersistentAttributeType()

Indicates the mapping kind: `BASIC`, `EMBEDDED`, `MANY_TO_ONE`, `ONE_TO_ONE`, `ONE_TO_MANY`, `MANY_TO_MANY`, `ELEMENT_COLLECTION`.

### 7.4. isAssociation()

Helps distinguish associations with other entities. A `@ManyToOne` or `@OneToMany` is an association. `@ElementCollection` is typically not an entity association even though it is a collection mapping.

### 7.5. isCollection()

Helps identify plural-valued persistent attributes; it is not simply equivalent to "Java type has Collection in its name" if the actual mapping uses basic/vendor-specific types.

### 7.6. getJavaMember()

Returns the `Member` representing the field or property accessor used according to the JPA access strategy. This bridges metadata and reflection; it is not an API to retrieve the final column name in the DB directly.

---

## 8. PersistentAttributeType: How is an attribute mapped?

Enum:

```java
Attribute.PersistentAttributeType
```

has the values:

| Value | Common meaning | Example |
|---|---|---|
| `BASIC` | Persistent basic value | `String`, `Long`, `BigDecimal`, enum |
| `EMBEDDED` | Embedded value object | `@Embedded Address` |
| `ONE_TO_ONE` | One-to-one relationship | `@OneToOne Profile` |
| `MANY_TO_ONE` | Many-to-one relationship | `@ManyToOne Customer` |
| `ONE_TO_MANY` | One-to-many relationship | `@OneToMany List<OrderLine>` |
| `MANY_TO_MANY` | Many-to-many relationship | `@ManyToMany Set<Tag>` |
| `ELEMENT_COLLECTION` | Collection of basic/embeddable values | `@ElementCollection Set<String>` |

### 8.1. Do not confuse with Type.PersistenceType

Two different methods:

```java
attribute.getPersistentAttributeType();

singularAttribute.getType().getPersistenceType();
```

The first expresses the **mapping kind of the attribute**. The second expresses the **JPA kind of the referenced type**.

For example:

```text
PurchaseOrder.customer:
  PersistentAttributeType = MANY_TO_ONE
  Attribute value type    = Customer
  Type.PersistenceType    = ENTITY

PurchaseOrder.shippingAddress:
  PersistentAttributeType = EMBEDDED
  Attribute value type    = Address
  Type.PersistenceType    = EMBEDDABLE

PurchaseOrder.orderNumber:
  PersistentAttributeType = BASIC
  Attribute value type    = String
  Type.PersistenceType    = BASIC
```

### 8.2. Singular can be basic, embedded, or association

`@ManyToOne Customer` holds a single reference so it is a `SingularAttribute`, yet not a basic scalar.

### 8.3. Plural can hold basic elements

`Set<String> labels` is mapped with `@ElementCollection`. `labels` is plural, while each `String` element has JPA type BASIC.

---

## 9. Looking up SingularAttribute by name

```java
EntityType<PurchaseOrder> orderType =
    emf.getMetamodel().entity(PurchaseOrder.class);

SingularAttribute<? super PurchaseOrder, String>
    orderNumber = orderType.getSingularAttribute(
        "orderNumber",
        String.class
    );
```

You can omit the Java type parameter when only introspection is needed:

```java
SingularAttribute<? super PurchaseOrder, ?>
    attr = orderType.getSingularAttribute(
        "orderNumber"
    );
```

The typed overload is useful when verifying that metadata actually has the expected type.

### 9.1. SingularAttribute<X,T>

`X` is the owning entity/managed type. `T` is the Java value type.

Useful methods:

```java
Class<?> valueClass = attr.getJavaType();

Type<?> jpaType = attr.getType();

boolean id = attr.isId();

boolean version = attr.isVersion();

boolean optional = attr.isOptional();
```

### 9.2. isId()

Indicates whether the attribute serves as an identifier in the JPA mapping. Do not assume a field named `id` is necessarily the identifier if the mapping uses another name or a composite key.

### 9.3. isVersion()

Indicates whether the attribute is the version attribute used for optimistic locking. Do not search merely by field name `"version"`; use metadata.

### 9.4. isOptional()

Indicates optionality of a singular attribute according to metadata. Do not treat this as a complete mirror of the DB `NOT NULL` constraint: the schema may have additional constraints, XML overrides, or other validation rules.

### 9.5. getType()

Returns the `Type<T>` corresponding to the singular value. For `Customer` it is ENTITY, for `Address` it is EMBEDDABLE, and for `String` it is BASIC.

---

## 10. What is a basic attribute?

"Basic" is a **persistent attribute mapping kind**. Common types:

- Primitive and wrapper types: `int`, `long`, `boolean`, `Integer`, `Long`.
- `String`, `BigDecimal`, `BigInteger`.
- Enums mapped via `@Enumerated`.
- Date/time types supported by JPA.
- `byte[]`, binary data, `@Lob` per mapping.
- Certain custom value types mapped via converters or provider extensions.

Example:

```java
@Column(name = "order_number")
private String orderNumber;

@Version
private long version;

@Enumerated(EnumType.STRING)
private OrderStatus status;

@Lob
private byte[] documentBytes;
```

Normally all of these are singular basic attributes.

### 10.1. Basic is not a standalone attribute interface

You do not use `BasicAttribute<X,T>` as an interface parallel to `SingularAttribute`. Instead, look up `SingularAttribute` and inspect:

```java
Attribute.PersistentAttributeType kind =
    attr.getPersistentAttributeType();

boolean basic =
    kind == Attribute.PersistentAttributeType.BASIC;
```

In addition, `attr.getType()` may be `BasicType<T>` when the type is described as basic by the API/provider.

### 10.2. @Basic does not have to be written explicitly

Fields default to basic mapping when an entity uses field/property access and has no other association/embedded annotation. The Metamodel reflects the **final effective mapping**, not merely whether `@Basic` appears in the source.

### 10.3. @Enumerated and @Convert

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;

@Convert(converter = MoneyConverter.class)
private Money amount;
```

A basic-mapped value can still be a `SingularAttribute` with Java type `OrderStatus` or `Money`; the JPA metamodel does not automatically turn `getJavaType()` into a JDBC column type like `VARCHAR` or `DECIMAL`.

### 10.4. Basic arrays are not automatically PluralAttributes

A `byte[]` mapped as basic/LOB is not a JPA plural association just because the Java syntax has `[]`. You must distinguish **Java container shape** from **persistence mapping classification**.

---

## 11. Filtering all basic attributes from a ManagedType

You can call `getAttributes()` and filter by mapping kind.

```java
public static List<String> basicAttributeNames(
        ManagedType<?> type) {

    List<String> names = new ArrayList<>();

    for (Attribute<?, ?> attr : type.getAttributes()) {
        if (attr.getPersistentAttributeType()
                == Attribute.PersistentAttributeType.BASIC) {
            names.add(attr.getName());
        }
    }

    names.sort(String::compareTo);
    return names;
}
```

For `PurchaseOrder`, the result can include `id`, `version`, `orderNumber`, `createdAt`, `updatedAt`; it excludes `customer`, `shippingAddress`, `lines`, `labels`, `notes`.

### 11.1. Do not use isCollection() == false to infer BASIC

Neither `customer` nor `shippingAddress` is a collection, yet one is `MANY_TO_ONE` and the other is `EMBEDDED`.

Wrong:

```java
if (!attr.isCollection()) {
    // Concluding BASIC is wrong!
}
```

Right when classifying basic:

```java
if (attr.getPersistentAttributeType()
        == Attribute.PersistentAttributeType.BASIC) {
    // Basic mapping.
}
```

### 11.2. An identifier can also be BASIC

A `Long id` annotated with `@Id` is a basic attribute that simultaneously serves as the identifier. **Primary key role** and **attribute mapping kind** are two different dimensions of metadata.

---

## 12. SingularAttribute is not always basic

Consider three attributes:

```java
private String orderNumber;

@Embedded
private Address shippingAddress;

@ManyToOne
private Customer customer;
```

All three are **singular**. However:

| Attribute | Persistent kind | Type kind |
|---|---|---|
| `orderNumber` | `BASIC` | BASIC |
| `shippingAddress` | `EMBEDDED` | EMBEDDABLE |
| `customer` | `MANY_TO_ONE` | ENTITY |

Lookups:

```java
EntityType<PurchaseOrder> order =
    mm.entity(PurchaseOrder.class);

SingularAttribute<? super PurchaseOrder, String>
    number = order.getSingularAttribute(
        "orderNumber", String.class
    );

SingularAttribute<? super PurchaseOrder, Address>
    address = order.getSingularAttribute(
        "shippingAddress", Address.class
    );

SingularAttribute<? super PurchaseOrder, Customer>
    customer = order.getSingularAttribute(
        "customer", Customer.class
    );
```

### 12.1. Why does this distinction matter for a query builder?

A generic filter builder can allow `equal` on basic fields, whereas it needs to join Customer or navigate nested Address for the other two kinds. Treating all singular fields as basic can generate invalid queries or access data improperly.

### 12.2. SingularAttribute expresses cardinality

It states that an attribute holds **one value** in the Java model, even when that value is a reference to another entity or an embedded object.

---

## 13. Looking up embedded attributes

`PurchaseOrder.shippingAddress` is looked up as a singular attribute:

```java
SingularAttribute<? super PurchaseOrder, Address>
    shipping = orderType.getSingularAttribute(
        "shippingAddress",
        Address.class
    );
```

You can also retrieve metadata for the embeddable itself:

```java
EmbeddableType<Address> addressType =
    mm.embeddable(Address.class);

SingularAttribute<? super Address, String>
    city = addressType.getSingularAttribute(
        "city", String.class
    );
```

### 13.1. Embedded does not equate to a separate table

`@Embedded` typically contributes columns to the owning entity's table or corresponding mapping structure, while JPA metadata returns `EMBEDDED` and `EmbeddableType`, not an automatic separate "Address table."

### 13.2. AttributeOverride

If PurchaseOrder has `@AttributeOverride(name="city", column=@Column(name="shipping_city"))`, the JPA metamodel still describes the persistent attribute name as `city`. Physical column names are a separate concern.

### 13.3. Criteria path through an embeddable

```java
Path<String> cityPath = root
    .get(PurchaseOrder_.shippingAddress)
    .get(Address_.city);
```

Static metamodel classes such as `PurchaseOrder_` and `Address_` must be generated by an annotation processor or appropriate tooling.

---

## 14. Looking up singular relationships: @ManyToOne and @OneToOne

A to-one relationship is a `SingularAttribute`.

```java
SingularAttribute<? super PurchaseOrder, Customer>
    customer = orderType.getSingularAttribute(
        "customer", Customer.class
    );
```

Metadata:

```java
boolean association = customer.isAssociation();

Attribute.PersistentAttributeType kind =
    customer.getPersistentAttributeType();

Type<Customer> valueType = customer.getType();
```

Expected for the sample model:

```text
isAssociation()                 = true
getPersistentAttributeType()   = MANY_TO_ONE
getType().getPersistenceType() = ENTITY
```

### 14.1. @OneToOne is also singular

For example, `Customer.profile` with `@OneToOne` will also be a `SingularAttribute<Customer, Profile>`, with `PersistentAttributeType.ONE_TO_ONE`.

### 14.2. Do not equate isOptional solely with an FK constraint

`isOptional()` indicates model optionality; whether the FK has `NOT NULL`, `UNIQUE`, cascades, or database constraints also depends on mapping/DDL. The Metamodel does not expose the complete constraint graph.

### 14.3. A to-one association is not necessarily eager

`@ManyToOne(fetch = FetchType.LAZY)` is still a singular association. Basic metadata does not replace evaluating fetch plans and provider lazy-loading support.

---

## 15. What is PluralAttribute<X,C,E>?

`PluralAttribute` represents a persistent attribute containing multiple elements or a keyed collection.

```text
PluralAttribute<X, C, E>

X = owning entity/managed type
C = Java container type
E = element/value type
```

Example:

```java
List<OrderLine> lines;

Set<String> labels;

Map<String, String> notes;
```

Subtypes:

```text
PluralAttribute
    |
    +-- CollectionAttribute
    +-- SetAttribute
    +-- ListAttribute
    +-- MapAttribute
```

Common information:

```java
PluralAttribute<?, ?, ?> attr = ...;

PluralAttribute.CollectionType collectionKind =
    attr.getCollectionType();

Type<?> elementType =
    attr.getElementType();

Class<?> containerJavaType =
    attr.getJavaType();
```

### 15.1. CollectionType

`PluralAttribute.CollectionType` has the values:

- `COLLECTION`
- `SET`
- `LIST`
- `MAP`

This is the kind of **collection container**, distinct from `PersistentAttributeType.ONE_TO_MANY` or `ELEMENT_COLLECTION`.

### 15.2. Two independent metadata dimensions

Example `labels`:

```text
PersistentAttributeType = ELEMENT_COLLECTION
CollectionType          = SET
ElementType             = BASIC (String)
```

Example `lines`:

```text
PersistentAttributeType = ONE_TO_MANY
CollectionType          = LIST
ElementType             = ENTITY (OrderLine)
```

---

## 16. getPluralAttribute: General lookup for a collection attribute

```java
EntityType<PurchaseOrder> orderType =
    mm.entity(PurchaseOrder.class);

PluralAttribute<? super PurchaseOrder, ?, ?>
    attr = orderType.getPluralAttribute("lines");
```

Inspection:

```java
System.out.println(attr.getName());

System.out.println(
    attr.getCollectionType()
);

System.out.println(
    attr.getElementType().getJavaType()
);
```

When you do not know whether a collection is a List, Set, or Map, `getPluralAttribute(name)` is the appropriate starting point.

### 16.1. Do not use getSingularAttribute for a List

```java
orderType.getSingularAttribute("lines");
```

is not the right kind of lookup. The provider will report a metadata lookup error when the attribute is not singular.

### 16.2. Do not use getPluralAttribute for Customer

```java
orderType.getPluralAttribute("customer");
```

`customer` is a to-one singular attribute; a plural lookup is invalid.

### 16.3. When type-specific behavior is needed

After looking up the plural attribute, you can use `getCollectionType()` or `instanceof` to branch on List, Set, and Map. If the code already knows the kind, call typed lookups like `getList`, `getSet`, or `getMap`.

---

## 17. CollectionAttribute: java.util.Collection

Suppose an entity has:

```java
@ElementCollection
private Collection<String> keywords =
    new ArrayList<>();
```

Lookup:

```java
CollectionAttribute<? super PurchaseOrder, String>
    keywords = orderType.getCollection(
        "keywords", String.class
    );
```

This example assumes `keywords` has been declared on PurchaseOrder for that use case; the initial sample model does not have this field.

### 17.1. Collection is not synonymous with List

`java.util.Collection` does not guarantee ordering and indexed access like List.

### 17.2. getCollection requires a matching mapping kind

Do not use `getCollection("lines", OrderLine.class)` if the field is actually `List<OrderLine>` and the metamodel represents it with `ListAttribute`; use `getList` for the exact subtype.

### 17.3. Do not use CollectionAttribute to infer the database table

An element collection typically has a collection table, yet table/column names, foreign keys, and constraints must be obtained from the corresponding mapping/DDL, not from `CollectionAttribute.getName()`.

---

## 18. SetAttribute: Unordered distinct collection with Java Set semantics

In PurchaseOrder:

```java
@ElementCollection
private Set<String> labels =
    new HashSet<>();
```

Lookup:

```java
SetAttribute<? super PurchaseOrder, String>
    labels = orderType.getSet(
        "labels",
        String.class
    );
```

Metadata typically reports:

```text
labels.getCollectionType() = SET
labels.getElementType().getJavaType() = String.class
labels.getPersistentAttributeType() = ELEMENT_COLLECTION
```

### 18.1. SetAttribute does not express complete DB uniqueness

Java `Set` prevents duplicates according to Java equality semantics. Database constraints on the collection table still depend on DDL/mapping. Do not assume a Set field automatically implies a matching UNIQUE index exists.

### 18.2. If a Set contains entities

```java
@ManyToMany
private Set<Tag> tags = new HashSet<>();
```

It is still described by `SetAttribute`, yet the persistent kind is `MANY_TO_MANY`, and the element JPA type is ENTITY.

### 18.3. Do not infer fetch mode from SetAttribute

A `SetAttribute` alone does not tell you whether the collection has been initialized. Fetch strategy is a separate dimension of mapping/runtime.

---

## 19. ListAttribute: Ordered collection per Java List

In the sample model:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines =
    new ArrayList<>();
```

Lookup:

```java
ListAttribute<? super PurchaseOrder, OrderLine>
    lines = orderType.getList(
        "lines",
        OrderLine.class
    );
```

Information:

```java
PluralAttribute.CollectionType container =
    lines.getCollectionType();

Type<OrderLine> elementType =
    lines.getElementType();
```

In this model:

```text
CollectionType          = LIST
PersistentAttributeType = ONE_TO_MANY
Element JPA type        = ENTITY
```

### 19.1. ListAttribute does not guarantee physical storage order

A Java field typed as List does not automatically guarantee stable database row ordering on query. If ordering semantics need explicit mapping, `@OrderBy` or `@OrderColumn` is required depending on requirements and mapping.

### 19.2. @OrderColumn is not index metadata inside ListAttribute

The JPA runtime metamodel tells you the List container kind, yet does not provide a complete portable API to retrieve physical index column names, unique constraints, or ordering SQL.

### 19.3. Criteria List join

```java
ListJoin<PurchaseOrder, OrderLine> joinedLines =
    root.join(PurchaseOrder_.lines);
```

Here `joinedLines` is a path to OrderLine entities in a Criteria query, distinct from calling `getList()` just to inspect metadata.

---

## 20. MapAttribute: Keyed and valued collection

In PurchaseOrder:

```java
@ElementCollection
@CollectionTable(
    name = "order_note",
    joinColumns = @JoinColumn(name = "order_id")
)
@MapKeyColumn(name = "note_key")
@Column(name = "note_value")
private Map<String, String> notes =
    new HashMap<>();
```

Lookup:

```java
MapAttribute<? super PurchaseOrder, String, String>
    notes = orderType.getMap(
        "notes",
        String.class,
        String.class
    );
```

Map-specific methods:

```java
Class<String> keyClass =
    notes.getKeyJavaType();

Type<String> keyType =
    notes.getKeyType();

Type<String> valueType =
    notes.getElementType();
```

### 20.1. PluralAttribute element type for Map

For `Map<K,V>`, `getElementType()` describes the **value type V**, not `Map.Entry<K,V>` or the Map container.

### 20.2. getKeyJavaType() and getKeyType()

- `getKeyJavaType()` returns the Java class of the key.
- `getKeyType()` returns the JPA type metadata of the key.
- `getElementType()` returns the type metadata of the value.

For example, `Map<String,String>` has a BASIC key and BASIC value. For an association Map with entity/embeddable keys in supported mappings, inspect both sides.

### 20.3. PersistentAttributeType of a Map

`MapAttribute` can be `ELEMENT_COLLECTION`, `ONE_TO_MANY`, or `MANY_TO_MANY` depending on the mapping. Do not assume every Map is stored in an identical "key-value table."

### 20.4. getJavaType() of a Map

`notes.getJavaType()` describes the Java container type (`Map`), not `String`. To retrieve the value type, use `getElementType().getJavaType()`.

---

## 21. ElementCollection with basic or embeddable values

`@ElementCollection` can be used for basic values or embeddable objects.

Basic:

```java
@ElementCollection
private Set<String> labels;
```

Embeddable:

```java
@ElementCollection
private List<Address> shippingStops;
```

In the second case, `getElementType().getPersistenceType()` typically yields `EMBEDDABLE`.

### 21.1. ElementCollection is plural, not an entity association

A collection of Strings does not point to multiple entity instances. `PersistentAttributeType.ELEMENT_COLLECTION` differs from `ONE_TO_MANY`/`MANY_TO_MANY`.

### 21.2. Embedded element metadata

```java
EmbeddableType<Address> addressType =
    mm.embeddable(Address.class);
```

You can continue inspecting scalar attributes of Address, such as `city` and `postalCode`, rather than treating the whole Address as a single SQL string.

### 21.3. Map element collection

`Map<String,String>` in the sample is an element collection; key/value mappings are organized via the collection table and annotations such as `@MapKeyColumn`.

### 21.4. Do not infer collection table names from member names

The Java property name `labels` is insufficient to assume the SQL table is named `labels`. Physical schema depends on `@CollectionTable`, naming strategies, and provider configuration.

---

## 22. To-many entity associations are also PluralAttributes

Example:

```java
@OneToMany(mappedBy = "customer")
private Set<PurchaseOrder> orders;
```

or:

```java
@ManyToMany
private Set<Tag> tags;
```

Both have Java container `Set`, yet different persistent mapping kinds:

```text
Customer.orders:
  CollectionType = SET
  PersistentAttributeType = ONE_TO_MANY
  ElementType = ENTITY (PurchaseOrder)

Product.tags:
  CollectionType = SET
  PersistentAttributeType = MANY_TO_MANY
  ElementType = ENTITY (Tag)
```

### 22.1. isAssociation() helps distinguish them

`ONE_TO_MANY` and `MANY_TO_MANY` are association mappings. A plural `ELEMENT_COLLECTION` should not be grouped with entity associations merely because it is stored in a separate table.

### 22.2. Element type for to-many

```java
Type<OrderLine> lineType =
    lines.getElementType();
```

`lineType.getPersistenceType()` is ENTITY for the OrderLine mapping.

### 22.3. Do not use the metamodel to fully infer the owning side

The Metamodel has `PersistentAttributeType`, `isAssociation()`, and `getJavaMember()`, yet whether an association is the owning/inverse side, join table name, or FK column requires other mapping metadata. Reflection on annotations can help, though it does not cover every XML override or naming strategy.

---

## 23. Summary of the three classification dimensions of an attribute

Each attribute should be viewed through three questions:

1. **Cardinality/container:** Singular or Plural? If plural, Collection/Set/List/Map?
2. **Persistent mapping kind:** BASIC, EMBEDDED, MANY_TO_ONE, ONE_TO_MANY, ELEMENT_COLLECTION...?
3. **JPA value/element type:** BASIC, ENTITY, EMBEDDABLE...?

Examples:

| Attribute | Cardinality | Persistent kind | Value/element kind |
|---|---|---|---|
| `orderNumber` | Singular | BASIC | BASIC/String |
| `customer` | Singular | MANY_TO_ONE | ENTITY/Customer |
| `shippingAddress` | Singular | EMBEDDED | EMBEDDABLE/Address |
| `lines` | Plural/List | ONE_TO_MANY | ENTITY/OrderLine |
| `labels` | Plural/Set | ELEMENT_COLLECTION | BASIC/String |
| `notes` | Plural/Map | ELEMENT_COLLECTION | BASIC/String, key BASIC/String |

If a metadata-driven application mixes up these three dimensions, it can build invalid Criteria joins, infer the wrong schema, or render a collection as a single text input field.

---

## 24. getAttributes() and getDeclaredAttributes()

`ManagedType` has:

```java
Set<? extends Attribute<?, ?>> all =
    orderType.getAttributes();

Set<? extends Attribute<?, ?>> declared =
    orderType.getDeclaredAttributes();
```

For example, `PurchaseOrder extends Auditable`.

- `getAttributes()` includes persistent attributes inherited from `@MappedSuperclass` plus PurchaseOrder's own attributes.
- `getDeclaredAttributes()` contains only attributes **declared directly** on PurchaseOrder according to the JPA metamodel.

### 24.1. createdAt is an inherited attribute

In the sample model, `createdAt` is declared in Auditable, so:

```java
orderType.getAttribute("createdAt");
```

succeeds, whereas:

```java
orderType.getDeclaredAttribute("createdAt");
```

is not an appropriate call because the attribute is not declared directly in PurchaseOrder.

### 24.2. getDeclared* does not mean a separate database column

An inherited basic field in `@MappedSuperclass` can still be mapped into the PurchaseOrder table. "Declared" only describes where the attribute is declared in the JPA type hierarchy, not physical table ownership.

### 24.3. Every typed lookup has a declared variant

For the corresponding methods, ManagedType provides `getDeclaredSingularAttribute`, `getDeclaredPluralAttribute`, `getDeclaredCollection`, `getDeclaredSet`, `getDeclaredList`, and `getDeclaredMap`.

Use the declared variant when you genuinely want to distinguish attributes at each level of the class hierarchy.

---

## 25. getAttribute and getDeclaredAttribute

```java
Attribute<? super PurchaseOrder, ?> number =
    orderType.getAttribute("orderNumber");
```

When only a directly declared attribute is wanted:

```java
Attribute<PurchaseOrder, ?> declaredNumber =
    orderType.getDeclaredAttribute("orderNumber");
```

### 25.1. Do not use declared lookup for mapped-superclass fields

`createdAt` in Auditable is inherited. If a generic metadata tool wants all effective persistent fields on PurchaseOrder, use `getAttributes()`/`getAttribute()`.

### 25.2. When is declared lookup needed?

- Printing a metadata migration report showing which class defines each field.
- Displaying only fields specific to each entity subtype.
- Checking local declarations in a class hierarchy.
- Building schema documentation around an entity inheritance model.

### 25.3. getDeclaringType()

```java
ManagedType<?> declaring =
    attribute.getDeclaringType();
```

Can be used to identify whether a property is declared on the mapped superclass or the current entity class.

---

## 26. Looking up directly declared singular attributes

```java
SingularAttribute<PurchaseOrder, String> number =
    orderType.getDeclaredSingularAttribute(
        "orderNumber",
        String.class
    );
```

Contrast:

```java
SingularAttribute<? super PurchaseOrder, Instant>
    createdAt = orderType.getSingularAttribute(
        "createdAt",
        Instant.class
    );
```

Because `createdAt` belongs to Auditable, it should not be looked up with `getDeclaredSingularAttribute` on PurchaseOrder.

### 26.1. Generic owner type

In many signatures, `getSingularAttribute()` has owner type `? super X` to allow attributes coming from a superclass. Declared lookup has owner `X` because the attribute is declared directly on `X` itself.

### 26.2. Do not cast generics arbitrarily

A metadata scanner working with `ManagedType<?>` should use wildcards and `instanceof` checks rather than casting every attribute to `SingularAttribute<PurchaseOrder, String>`.

---

## 27. Looking up primary keys and versions via metadata

`EntityType<X>` inherits identifier/version attribute discovery from `IdentifiableType<X>`.

Example:

```java
EntityType<PurchaseOrder> orderType =
    mm.entity(PurchaseOrder.class);

boolean singleId = orderType.hasSingleIdAttribute();

Type<?> idType = orderType.getIdType();

SingularAttribute<? super PurchaseOrder, Long>
    id = orderType.getId(Long.class);
```

For a version field declared as primitive `long`:

```java
SingularAttribute<? super PurchaseOrder, Long>
    version = orderType.getVersion(long.class);
```

The generic wrapper part of a primitive class literal is represented in the Java type system via the reflection API; the member's actual Java type in metadata may be `long.class`.

### 27.1. Do not look up IDs solely by name

An entity may use a name like `orderKey`, a composite key, or `@EmbeddedId`. Metadata `isId()`/IdentifiableType API is more reliable than assuming every entity has a field named `"id"`.

### 27.2. Embedded ID

When using `@EmbeddedId`, the identifier is typically a singular embeddable attribute. `hasSingleIdAttribute()` may return true, yet the ID type is not basic `Long`; look it up by the embeddable class.

### 27.3. IdClass

With `@IdClass` having multiple identifier attributes, `getIdClassAttributes()` supports retrieving the related attributes. Do not call `getId(Long.class)` assuming there is always one single ID field.

### 27.4. Version is not mandatory by default

If an entity lacks `@Version`, `hasVersionAttribute()` returns false and calling `getVersion(...)` is invalid. Generic scanners should check first.

### 27.5. Entity inheritance

`IdentifiableType.getSupertype()` lets you look up the identifiable superclass if present, helping trace the ID/version mapping hierarchy; do not confuse it with `ManagedType.getDeclaredAttributes()`.

---

## 28. Java member, field access, and property access

With an entity:

```java
@Id
private Long id;

private String code;
```

The provider normally uses field access based on the placement of `@Id`.

With property access:

```java
private Long id;
private String code;

@Id
public Long getId() {
    return id;
}

@Basic
public String getCode() {
    return code;
}
```

The provider recognizes persistent properties through getters.

### 28.1. getJavaMember()

```java
java.lang.reflect.Member member =
    attr.getJavaMember();

System.out.println(member.getName());
System.out.println(
    member.getDeclaringClass().getName()
);
```

`Member` can be a `Field` or a `Method`.

### 28.2. Do not assume member is always a Field

Wrong:

```java
Field f = (Field) attr.getJavaMember();
```

if the entity uses property access.

Right is checking the type:

```java
Member member = attr.getJavaMember();

if (member instanceof Field field) {
    // field access metadata.
} else if (member instanceof Method method) {
    // property access metadata.
}
```

### 28.3. Reflection annotations are not the resolved schema

From the member you can inspect annotations, yet the physical column name may be altered by XML overrides, naming strategies, provider conventions, or attribute overrides. Do not treat Reflection as the sole source for determining DDL.

### 28.4. @Transient is excluded from persistent attributes

A field used only for UI or transient calculations, marked `@Transient`, is not considered a persistent attribute of `ManagedType` even though reflection still sees the field.

---

## 29. Runtime metamodel and static metamodel

There are two common approaches:

**Runtime metamodel:**

```java
EntityType<PurchaseOrder> orderType =
    em.getMetamodel().entity(PurchaseOrder.class);

Attribute<?, ?> attr =
    orderType.getAttribute("orderNumber");
```

**Static metamodel:**

```java
root.get(PurchaseOrder_.orderNumber);
```

The static metamodel is generated by an annotation processor/tooling from mappings, giving the Java compiler attribute name/type checking instead of string literals.

### 29.1. Illustrative static metamodel class shape

A generated class might look similar to:

```java
@StaticMetamodel(PurchaseOrder.class)
public abstract class PurchaseOrder_ {

    public static volatile
        SingularAttribute<PurchaseOrder, Long> id;

    public static volatile
        SingularAttribute<PurchaseOrder, String> orderNumber;

    public static volatile
        SingularAttribute<PurchaseOrder, Customer> customer;

    public static volatile
        SingularAttribute<PurchaseOrder, Address> shippingAddress;

    public static volatile
        ListAttribute<PurchaseOrder, OrderLine> lines;

    public static volatile
        SetAttribute<PurchaseOrder, String> labels;

    public static volatile
        MapAttribute<PurchaseOrder, String, String> notes;
}
```

This illustrates **the shape of generated code**, not a file to hand-write and maintain. Generated metamodels may contain additional constants/imports and inherited attributes depending on the generator/version.

### 29.2. Annotation processor

Tools such as Hibernate JPA Metamodel Generator/Hibernate Processor or your stack's annotation processor can generate static metamodel classes. Exact artifact names and setup depend on version, so base them on the current project's dependency management.

### 29.3. Runtime introspection remains necessary

The static metamodel fits writing Criteria queries at compile time. The runtime metamodel is useful for iterating over **all** attributes to build dynamic forms, generic filters, or diagnostics.

### 29.4. Static metamodel does not replace database constraints

A field typed as String in `PurchaseOrder_` does not reveal unique/check constraints in the database.

---

## 30. Criteria API using singular attributes

Example: finding an Order by order number.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.select(root)
  .where(
      cb.equal(
          root.get(PurchaseOrder_.orderNumber),
          "ORD-2026-001"
      )
  );

List<PurchaseOrder> result =
    em.createQuery(cq).getResultList();
```

### 30.1. Why is it better than a string path?

```java
root.get("orderNumber");
```

can work, yet typos are only caught at runtime. The static metamodel lets the compiler/generator enforce member names and types.

### 30.2. Singular relationship join

```java
Join<PurchaseOrder, Customer> customerJoin =
    root.join(PurchaseOrder_.customer);

cq.select(root)
  .where(
      cb.equal(
          customerJoin.get(Customer_.id),
          customerId
      )
  );
```

`Customer_.id` must also be generated by the generator for Customer.

### 30.3. Embedded path

```java
Path<String> city = root
    .get(PurchaseOrder_.shippingAddress)
    .get(Address_.city);

cq.where(cb.equal(city, "Hà Nội"));
```

Path navigation for an embeddable differs from joining an entity association; it does not turn Address into an independent entity/table.

---

## 31. Criteria API with plural ListAttribute

Suppose finding Orders with an OrderLine quantity greater than a threshold:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

ListJoin<PurchaseOrder, OrderLine> line =
    root.join(PurchaseOrder_.lines);

cq.select(root)
  .distinct(true)
  .where(
      cb.greaterThan(
          line.get(OrderLine_.quantity),
          10
      )
  );

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

### 31.1. Why distinct(true)?

An Order with multiple matching Lines can produce multiple SQL joined rows. `distinct(true)` expresses the intent to eliminate duplicate results per Criteria semantics, though performance/SQL translation must be evaluated for your DB/provider.

### 31.2. Join type must fit

An inner join does not return Orders without Lines. When Orders lacking Lines or optional associations are needed, choose left join/exists appropriately; the metamodel only determines property types, not business query semantics.

### 31.3. Metadata and querying are two distinct steps

`orderType.getList("lines", OrderLine.class)` looks up metadata. `root.join(PurchaseOrder_.lines)` builds a join in a Criteria query. The two APIs are related, not the same operation.

---

## 32. Criteria API with SetAttribute

Finding Orders that have the `"priority"` label:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

SetJoin<PurchaseOrder, String> label =
    root.join(PurchaseOrder_.labels);

cq.select(root)
  .distinct(true)
  .where(
      cb.equal(label, "priority")
  );

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

`labels` is `@ElementCollection Set<String>`, so the Criteria join has element type String rather than a `Tag` entity.

### 32.1. Contrast with @ManyToMany

If labels were modeled as a `Tag` entity, the Criteria join would have element type Tag and could continue navigating Tag attributes.

### 32.2. Do not mutate collections just to query

Criteria API builds a query representation; it does not require mutating a collection inside a managed PurchaseOrder.

---

## 33. Criteria API with MapAttribute

Maps have key/value semantics. Example: finding Orders with note `"channel" = "web"`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

MapJoin<PurchaseOrder, String, String> note =
    root.join(PurchaseOrder_.notes);

cq.select(root)
  .distinct(true)
  .where(
      cb.and(
          cb.equal(note.key(), "channel"),
          cb.equal(note.value(), "web")
      )
  );

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

### 33.1. Map key and value are two distinct paths

- `note.key()` represents the key path.
- `note.value()` represents the value path.
- `MapAttribute.getKeyType()` and `getElementType()` metadata tell you the Java/JPA types of both sides.

### 33.2. Keys can be types other than String

For example, `Map<Locale, String>` or `Map<Product, BigDecimal>` where supported by mappings. A generic query builder must read actual metadata and validate key/value types before constructing predicates.

### 33.3. Do not assume Maps default to SQL JSON

A Map with `@ElementCollection` is typically mapped via a collection table. A provider mapping a Map to a JSON column is a provider/custom-type configuration; do not take Java `Map` as evidence that the SQL schema is always JSON or a join table.

---

## 34. Generic metadata inspector running on the runtime metamodel

A utility can print attributes without knowing a specific entity in advance:

```java
import jakarta.persistence.metamodel.*;
import java.lang.reflect.Member;

public final class MetamodelInspector {

    private MetamodelInspector() {}

    public static void describe(ManagedType<?> type) {

        System.out.println(
            "Managed type: " +
            type.getJavaType().getName()
        );

        for (Attribute<?, ?> attr : type.getAttributes()) {

            System.out.println(
                "name=" + attr.getName()
                + ", javaType=" + attr.getJavaType().getName()
                + ", kind=" + attr.getPersistentAttributeType()
                + ", association=" + attr.isAssociation()
                + ", collection=" + attr.isCollection()
            );

            Member member = attr.getJavaMember();

            if (member != null) {
                System.out.println(
                    "  member=" +
                    member.getDeclaringClass().getName() +
                    "." + member.getName()
                );
            }

            if (attr instanceof SingularAttribute<?, ?> s) {
                System.out.println(
                    "  singular, id=" + s.isId()
                    + ", version=" + s.isVersion()
                    + ", optional=" + s.isOptional()
                    + ", jpaType=" +
                    s.getType().getPersistenceType()
                );
            } else if (attr instanceof MapAttribute<?, ?, ?> m) {
                System.out.println(
                    "  map, key=" +
                    m.getKeyJavaType().getName()
                    + ", value=" +
                    m.getElementType().getJavaType().getName()
                );
            } else if (attr instanceof PluralAttribute<?, ?, ?> p) {
                System.out.println(
                    "  plural, collectionType=" +
                    p.getCollectionType()
                    + ", elementType=" +
                    p.getElementType().getJavaType().getName()
                );
            }
        }
    }
}
```

Usage:

```java
MetamodelInspector.describe(
    emf.getMetamodel().entity(PurchaseOrder.class)
);
```

### 34.1. Why handle Map before Plural?

`MapAttribute` is also a `PluralAttribute`. If the generic Plural branch comes first, the specific classification for the Map's key type would be skipped.

### 34.2. Java reflection import

`java.lang.reflect.Member` only identifies the mapped field/getter. Do not assume it has an API to return SQL foreign keys, collection tables, or constraints.

### 34.3. No EntityManager needed each time metadata is printed

The utility can run at startup with `EntityManagerFactory.getMetamodel()` and store an immutable description if the application needs it repeatedly.

---

## 35. Dynamic classification by attribute kind

A generic inspector can group into three buckets:

```java
public static void categorize(ManagedType<?> type) {

    for (Attribute<?, ?> a : type.getAttributes()) {

        if (a.getPersistentAttributeType()
                == Attribute.PersistentAttributeType.BASIC) {

            System.out.println(
                "BASIC: " + a.getName()
            );

        } else if (a instanceof SingularAttribute<?, ?>) {

            System.out.println(
                "OTHER SINGULAR: " + a.getName()
            );

        } else if (a instanceof PluralAttribute<?, ?, ?> p) {

            System.out.println(
                "PLURAL " + p.getCollectionType()
                + ": " + a.getName()
            );
        }
    }
}
```

### 35.1. Grouping serves the use case

The BASIC group comes first; `OTHER SINGULAR` can be EMBEDDED, MANY_TO_ONE, or ONE_TO_ONE. The PLURAL group includes both entity associations and element collections.

### 35.2. Do not treat `OTHER SINGULAR` as an error

A valid entity may have multiple to-one associations or embedded objects. A generic form/filter builder needs dedicated rules for these kinds.

### 35.3. Do not replace `getPersistentAttributeType()` with `instanceof SingularAttribute`

If the application's goal is "only retrieve scalar database values," `instanceof SingularAttribute` is too broad. Use the BASIC kind for accurate classification.

---

## 36. getCollection, getSet, getList, getMap: Which API to choose?

| Attribute description | Runtime metamodel API | Result |
|---|---|---|
| Unknown kind | `getAttribute(name)` | `Attribute` |
| Known to be singular | `getSingularAttribute(name)` | `SingularAttribute` |
| Known to be plural, unknown container | `getPluralAttribute(name)` | `PluralAttribute` |
| `Collection<E>` | `getCollection(name, E.class)` | `CollectionAttribute` |
| `Set<E>` | `getSet(name, E.class)` | `SetAttribute` |
| `List<E>` | `getList(name, E.class)` | `ListAttribute` |
| `Map<K,V>` | `getMap(name, K.class, V.class)` | `MapAttribute` |

### 36.1. Use typed overloads to catch mismatches early

For example:

```java
orderType.getList("lines", OrderLine.class);
```

communicates intent clearer than fetching a raw Attribute and casting without checking.

### 36.2. Right Java element type with wrong collection kind is still invalid

`List<OrderLine>` is not equivalent to `Set<OrderLine>` merely because both have element type OrderLine.

### 36.3. Right collection kind with wrong element type is also invalid

`getList("lines", Customer.class)` is invalid when the actual element type is OrderLine.

### 36.4. When unsure, look up generically first

An application receiving an attribute name from configuration can call `getAttribute(name)`, check `isCollection()` and `instanceof`, and then work with the corresponding subtype.

---

## 37. Common errors when looking up metadata by name

Lookups with mismatched names or types typically throw `IllegalArgumentException` per the JPA API contract.

Examples:

```java
orderType.getAttribute("notExisting");

orderType.getSingularAttribute("lines");

orderType.getList("customer", Customer.class);

orderType.getSet("lines", OrderLine.class);
```

These calls should not be expected to return `null` when metadata does not exist.

### 37.1. Handling in dynamic APIs

If a user selects a filter field, the backend can validate first:

```java
Set<String> allowedBasicFields =
    basicAttributeNames(orderType).stream()
        .collect(Collectors.toSet());

if (!allowedBasicFields.contains(requestedField)) {
    throw new IllegalArgumentException(
        "Unsupported filter field"
    );
}
```

This only checks the **field kind**, not authorization. Security checks still must be enforced separately.

### 37.2. Do not use exceptions to probe many names

When building a UI or generating documentation, iterating `getAttributes()` once and indexing by name/type is cleaner than trying hundreds of `getAttribute` calls and catching exceptions.

### 37.3. Class literals must match the actual Java type

If the attribute Java type is primitive `int`, do not assume typed lookup with `Integer.class` has identical semantics to `int.class`. Use type metadata and the corresponding actual Java type.

---

## 38. Metamodel and inheritance

Model:

```text
@MappedSuperclass Auditable
    |
    +-- createdAt : Instant
    +-- updatedAt : Instant
    |
@Entity PurchaseOrder
    +-- id : Long
    +-- version : long
    +-- orderNumber : String
```

On `PurchaseOrder`:

```java
orderType.getAttributes();
```

includes inherited attributes.

```java
orderType.getDeclaredAttributes();
```

lists only attributes declared directly on PurchaseOrder.

### 38.1. getDeclaringType is more useful than getJavaMember in some cases

An attribute can be remapped/overridden on a subclass. `getDeclaringType()` returns the JPA managed type where the attribute is declared in the model, while Java member gives reflection information.

### 38.2. Entity inheritance strategies JOINED/SINGLE_TABLE/TABLE_PER_CLASS

The Metamodel still describes entity types and attributes, without fully reflecting the physical SQL storage strategy. An inherited attribute may be stored in another table depending on inheritance mapping.

### 38.3. Do not treat every EntityType as a separate table

With SINGLE_TABLE inheritance, multiple entity types share the same SQL table. The Metamodel type hierarchy is not a one-to-one map with database tables.

---

## 39. Looking up attributes of EmbeddableType

```java
EmbeddableType<Address> address =
    mm.embeddable(Address.class);

for (Attribute<?, ?> a : address.getAttributes()) {
    System.out.println(
        a.getName() + " : " +
        a.getJavaType().getSimpleName()
    );
}
```

The output describes `street`, `city`, and `postalCode` as persistent basic attributes of Address.

### 39.1. @Embeddable also has a Metamodel

Although not a standalone entity and lacking its own primary key in ordinary models, Address is still a managed type in JPA and has attributes for introspection.

### 39.2. Nested embeddables

If Address contains another embeddable, metadata can continue being inspected via `getSingularAttribute()` and `getType()`. A dynamic schema explorer should guard against infinite loops by tracking visited types/depth limits when traversing association graphs.

### 39.3. Embeddables in collections

A `List<Address>` with `@ElementCollection` has a PluralAttribute element JPA type of EMBEDDABLE. Living in a collection table does not turn Address into an entity with an `@Id`.

---

## 40. Relationship to database schema and DDL

The Metamodel can return:

```text
name="orderNumber"
javaType=java.lang.String
persistentKind=BASIC
```

yet to deduce the schema:

```sql
order_number VARCHAR(40) NOT NULL
```

you also need to examine:

- `@Column(name, length, nullable, unique, precision, scale)`.
- XML mapping overrides.
- Provider physical/implicit naming strategy.
- `@AttributeOverride`, `@AssociationOverride`.
- `@JoinColumn`, `@JoinTable`, `@CollectionTable`.
- Dialect and database type mapping.
- Migrated actual database schema.
- Composite constraints/indexes not residing on a single Attribute.
- Custom converters and provider-specific mappings.

### 40.1. Metamodel does not provide full portable column metadata

There is no single standard method such as:

```java
attribute.getPhysicalColumnName();
```

in the JPA Attribute API.

### 40.2. When the actual database schema is needed

Use a migration source of truth, database catalog/JDBC `DatabaseMetaData`, or provider-specific mapping introspection when physical schema details are truly needed.

### 40.3. Do not use the Java class name as the SQL table

`@Table(name="purchase_order")` shows the SQL name differs from class `PurchaseOrder`. Moreover, entity inheritance, secondary tables, and join tables make the relationship between Java types and SQL tables more complex.

---

## 41. Portability across Hibernate, EclipseLink, and other providers

The JPA Metamodel API standardizes the interfaces and enums discussed. Hibernate/EclipseLink provide corresponding implementations.

Note however:

- Bootstrap metadata can depend on annotations/XML/config.
- Provider extensions can add mapping types that do not fit neatly into the portable JPA model.
- Static metamodel generators are separate tooling with version dependencies.
- Physical column/table names depend on naming strategies/dialects.
- Provider runtime metadata may expose richer details than standard JPA.
- Dynamic introspection must be tested if custom converters, JSON types, composite values, or provider-specific features exist.

### 41.1. Do not rely on internal provider classes when standard JPA suffices

If the task is simply classifying basic/singular/plural, prefer:

```java
jakarta.persistence.metamodel.Metamodel
jakarta.persistence.metamodel.ManagedType
jakarta.persistence.metamodel.Attribute
jakarta.persistence.metamodel.SingularAttribute
jakarta.persistence.metamodel.PluralAttribute
```

before unwrapping Hibernate-specific EntityPersister or EclipseLink Descriptor.

### 41.2. When physical mapping is needed, vendor extensions are a conditional option

If you must know SQL column names, FK mappings, or table groups that JPA Metamodel does not expose, using provider internal metadata can be reasonable—provided you pin versions, write tests, and document the dependency.

### 41.3. Provider migration

A tool using only JPA Metamodel interfaces is generally easier to migrate between providers than one tied to vendor descriptors. Still, run integration tests to confirm all mappings bootstrap and classify accurately on the new stack.

---

## 42. Practical applications of attribute introspection

### 42.1. Dynamic filter builder

An API accepts valid field names like `orderNumber`, `createdAt`, `version`. The backend uses the metamodel to confirm the field is BASIC and in the allowlist, then builds Criteria predicates.

### 42.2. Form generation

An admin UI can render String/number/date fields from singular BASIC metadata. Embedded fields expand structurally; to-one associations use lookup components; to-many are rendered with dedicated editors.

### 42.3. Entity documentation

A tool can generate tables of persistent attributes, mapping kinds, Java types, and declaring types to aid domain model reviews.

### 42.4. Generic audit field list

An auditing tool can list scalar persistent fields. However, audit policies must exclude secrets/PII and never assume every field may be logged.

### 42.5. Repository query validation

When configuring a sort/filter field name, the metamodel helps fail fast if the attribute does not exist or is an unsupported collection.

### 42.6. Cross-provider migration checks

An acceptance test can compare lists of persistent names/kinds between two providers, while not taking physical schema differences as direct bugs without checking naming strategies.

### 42.7. Query planning assistance

Metadata helps identify when to-one/to-many joins are required, though it does not provide query cost, index selectivity, or DB optimizer plans.

---

## 43. Cautions when building metadata-driven APIs

An application letting users choose sort/filter fields faces risks:

- Exposing sensitive fields such as `passwordHash` or `internalNote`.
- Allowing filter/sort on large collections causing expensive queries.
- Creating joins crossing tenant boundaries.
- Producing Cartesian products.
- Granting access to unauthorized relationships.
- Causing DoS via deeply nested paths.

### 43.1. Metamodel does not replace authorization

Even if an attribute exists in the JPA model, the caller may not be permitted to view/filter/sort by it.

### 43.2. Separate allowlist per use case

```java
Set<String> sortableFields = Set.of(
    "orderNumber",
    "createdAt"
);
```

Use the metamodel to validate names/types, while API policy enforces authorization and resource limits.

### 43.3. Cap nested join depth

If a client can request `order.customer.orders.customer...`, a dynamic query builder must limit depth and entity graph traversal rather than letting metadata expand infinitely.

### 43.4. Distinguish plural filter semantics

A filter on `lines.quantity > 10` usually involves EXISTS/ANY/join logic and can multiply rows. Do not treat `List<OrderLine>` like a simple scalar SQL column.

---

## 44. Performance and lifecycle of the Metamodel API

The Metamodel is typically built by the provider at bootstrap. Metadata introspection does not need to run in every business transaction when only entity structure is needed.

### 44.1. Normalized descriptions can be cached

An application can construct an immutable map:

```text
PurchaseOrder:
    id -> BASIC/Singular/Long
    customer -> MANY_TO_ONE/Singular/Customer
    lines -> ONE_TO_MANY/List/OrderLine
    labels -> ELEMENT_COLLECTION/Set/String
```

This cache is an **application metadata cache**, not the JPA L2 entity cache. It stores no database row values.

### 44.2. Scope metadata structures per EntityManagerFactory

Do not mix metadata across two persistence units with differing mappings; each EMF has its own metamodel.

### 44.3. Do not use introspection instead of index tuning

Knowing `orderNumber` is BASIC/String does not tell you whether the SQL column has an index, good selectivity, or a good query plan. Use EXPLAIN/DB statistics for performance.

### 44.4. Do not emit SQL per attribute in metadata UI endpoints

If the goal is merely displaying attributes, use the metamodel instead of `SELECT`-ing an entity and invoking getters/lazy associations to "probe" structure.

---

## 45. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Looking up `lines` with `getSingularAttribute` fails | `lines` is a plural List | Use `getList`/`getPluralAttribute` |
| Looking up `customer` with `getPluralAttribute` fails | To-one is singular | Use `getSingularAttribute` |
| Assuming all singular attributes are BASIC | Embedded/to-one are also singular | Check `PersistentAttributeType` |
| Assuming `Set<String>` is an association | `@ElementCollection` basic values | Check `ELEMENT_COLLECTION` and element type |
| Assuming `byte[]` is plural | Basic/LOB mapping | Rely on mapping kind |
| Using `getJavaType()` to get List element type | Result is container type | Use `getElementType()` |
| Using `Map.getElementType()` as key type | Map's element is the value | Use `getKeyType()` |
| `getDeclaredAttribute` misses `createdAt` | Inherited attribute | Use `getAttribute`/`getAttributes` |
| `getAttributes` has more fields than source class | Has a mapped superclass | Inspect `getDeclaringType` |
| `getAttribute("order_number")` not found | Name is Java property | Use `"orderNumber"` |
| `@Transient` field not listed | Not persistent | Expected by design |
| Casting JavaMember to Field fails | Entity uses property access | Check `Field`/`Method` |
| Assuming `getName()` is SQL column | JPA attribute name differs from DDL | Inspect actual schema/naming |
| Assuming List has default SQL ordering | List mapping may lack order index | Configure `@OrderBy`/`@OrderColumn` |
| Assuming `getId(Long.class)` always exists | Composite/embedded IDs | Inspect `IdentifiableType` |
| `getVersion` not found | Entity has no `@Version` | Check `hasVersionAttribute` |
| Generic join query multiplies rows | To-many relationships | Use appropriate DISTINCT/EXISTS |
| Dynamic API exposes secret field | Missing allowlist/security | Explicit authorization policy |
| Static metamodel class not generated | Annotation processor unconfigured | Check build tooling |
| Internal Hibernate API breaks after upgrade | Relied on vendor descriptors | Prefer JPA API or pin version |
| Metadata type mismatches custom mapping | Provider extensions/converters | Test at runtime and distinguish Java/JDBC types |

---

## 46. Practice exercises

### Exercise 1. Basic or singular?

An entity has a persistent `String code`.

**Answer:** Usually BASIC and simultaneously a `SingularAttribute`.

### Exercise 2. Customer many-to-one relationship

Is `@ManyToOne Customer customer` singular or plural?

**Answer:** `SingularAttribute`; `PersistentAttributeType` is `MANY_TO_ONE`, not BASIC.

### Exercise 3. Embedded Address

What persistent kind does `@Embedded Address address` have?

**Answer:** `EMBEDDED`; still singular. `Type.PersistenceType` is typically `EMBEDDABLE`.

### Exercise 4. Set<String> with @ElementCollection

**Answer:** `SetAttribute`, `CollectionType.SET`, `PersistentAttributeType.ELEMENT_COLLECTION`, element JPA type `BASIC`.

### Exercise 5. List<OrderLine>

`@OneToMany List<OrderLine> lines`.

**Answer:** `ListAttribute`, `CollectionType.LIST`, `PersistentAttributeType.ONE_TO_MANY`, element JPA type `ENTITY`.

### Exercise 6. Map<String,String>

**Question:** Where is metadata for the key and value retrieved from?

**Answer:** `MapAttribute.getKeyType()`/`getKeyJavaType()` for the key; `getElementType()` for the value.

### Exercise 7. getJavaType() of a List

**Question:** Does `lines.getJavaType()` return `OrderLine.class`?

**Answer:** No; it expresses the Java container type (`List`). Use `getElementType().getJavaType()` for OrderLine.

### Exercise 8. getSingularAttribute on a Set

**Answer:** Invalid; use `getSet`/`getPluralAttribute`.

### Exercise 9. Basic attribute interface

Is there a JPA `BasicAttribute` interface parallel to `SingularAttribute`?

**Answer:** Not in this classification model; basic is `PersistentAttributeType.BASIC`, normally represented by `SingularAttribute`.

### Exercise 10. @Transient

Does a String field with `@Transient` appear in `getAttributes`?

**Answer:** No, because it is not persistent.

### Exercise 11. Mapped superclass

`createdAt` is declared in `Auditable`, Order extends Auditable.

**Answer:** Order's `getAttributes`/`getAttribute` include the inherited field; Order's `getDeclaredAttributes`/`getDeclaredAttribute` do not treat it as a local declaration.

### Exercise 12. Attribute.getName

Java field `orderNumber` maps to SQL column `order_number`.

**Answer:** `getName` returns `orderNumber`, not `order_number`.

### Exercise 13. getJavaMember

The entity uses property access.

**Answer:** Member can be a getter `Method`; do not force-cast to `Field`.

### Exercise 14. @Version

How do you identify a versioned attribute without relying on field names?

**Answer:** `SingularAttribute.isVersion()` or `IdentifiableType` metadata.

### Exercise 15. Composite ID

An entity uses `@IdClass` with two keys.

**Answer:** Do not call `getId(Long.class)` as if it were a single ID; inspect `hasSingleIdAttribute` and `getIdClassAttributes`.

### Exercise 16. EmbeddedId

**Answer:** Single identifier attribute with an embeddable Java type; do not assume basic `Long`.

### Exercise 17. Query Criteria basic field

**Answer:** `root.get(PurchaseOrder_.orderNumber)` then build the corresponding predicate.

### Exercise 18. Query Criteria to-many

**Answer:** `root.join(PurchaseOrder_.lines)`, using `ListJoin` and accounting for duplicate rows/EXISTS.

### Exercise 19. Dynamic filter field

A user requests filtering by `internalCost`.

**Answer:** The Metamodel can confirm the field exists, yet separate authorization/allowlists are required.

### Exercise 20. DDL columns

Can you call `attribute.getPhysicalColumnName()` in the standard JPA metamodel?

**Answer:** No. The Metamodel is not a full portable API for physical schemas.

### Exercise 21. Static metamodel generation

The project cannot find `PurchaseOrder_`.

**Answer:** Check annotation processor/module/build configuration, generated sources, and version compatibility.

### Exercise 22. @ManyToMany Set<Tag>

**Answer:** `SetAttribute`, `PersistentAttributeType.MANY_TO_MANY`, element type `ENTITY`.

### Exercise 23. Collection<Address>

What element JPA kind does `@ElementCollection List<Address>` have?

**Answer:** `EMBEDDABLE`, even though the attribute is a plural element collection.

### Exercise 24. Non-existent getAttribute

**Answer:** JPA lookups typically throw `IllegalArgumentException`; do not assume `null` is returned.

### Exercise 25. Provider migration

**Question:** When should provider internal descriptors be used?

**Answer:** Only when required information such as physical schema details is absent from the JPA API, the vendor dependency is accepted, and version-specific tests exist.

---

## 47. Checklist for looking up persistent attributes

1. Does metadata come from the right `EntityManagerFactory`/persistence unit?
2. Have Java reflection, JPA metamodel, and JDBC schema metadata been distinguished?
3. Are `EntityType`/`EmbeddableType`/`ManagedType` looked up with the right kind?
4. Do you understand `getAttributes` includes inherited attributes?
5. Do you understand `getDeclaredAttributes` includes only local declarations?
6. Is `getDeclaringType` used when distinguishing class hierarchy levels?
7. Are persistent names used rather than SQL column names?
8. Is attribute existence/type verified before casting?
9. Are `BASIC` and `SingularAttribute` distinguished?
10. Do you recognize `EMBEDDED` is singular yet not `BASIC`?
11. Do you recognize `MANY_TO_ONE`/`ONE_TO_ONE` are singular associations?
12. Do you recognize `ONE_TO_MANY`/`MANY_TO_MANY` are plural associations?
13. Do you recognize `ELEMENT_COLLECTION` is plural while elements may be `BASIC`/`EMBEDDABLE`?
14. Are `getJavaType` used for the attribute and `getElementType` for collection elements?
15. Are keys/values handled separately for `MapAttribute`?
16. Are `CollectionType` and `PersistentAttributeType` distinguished?
17. Are typed `getList`/`getSet`/`getMap` called with exact Java types?
18. Do you understand `@Transient` does not appear in the persistent model?
19. Are `Field`/`Method` checked when using `getJavaMember`?
20. Are ID/version recognized via metadata rather than field names?
21. Are `EmbeddedId`/`IdClass` handled instead of assuming every ID is `Long`?
22. Is a static metamodel generator used when Criteria compile-time safety is wanted?
23. Are to-many joins constrained to prevent duplicate rows or heavy SQL?
24. Do you remember the JPA metamodel does not provide complete physical table/column/constraint details?
25. Are allowlists/authorization in place for metadata-driven APIs?
26. Are nested paths/joins/filters from user input bounded?
27. Are custom converters/provider extensions tested on the target runtime?
28. Are vendor internals avoided when standard JPA metadata suffices?
29. Are migrations/JDBC metadata combined when analyzing the actual schema?
30. Is metadata stored as an immutable snapshot instead of rescanning on every request if optimization is needed?

---

## 48. Decision diagram for looking up an attribute

```text
          Need metadata for entity/embeddable
                           |
                           v
                    Obtain Metamodel
                           |
                           v
               entity()/managedType()
                           |
                           v
                  Know attribute name?
                      /          \
                    No           Yes
                     |            |
                     v            v
              getAttributes()  getAttribute(name)
                     |            |
                     +------+-----+
                            |
                            v
                    Mapping kind is?
                     /      |       \
                  BASIC   EMBEDDED  RELATIONSHIP/
                     |      |       ELEMENT_COLLECTION
                     v      v          |
                 Singular Singular     v
                                   isCollection()?
                                    /         \
                                   No         Yes
                                   |           |
                                   v           v
                               Singular     Plural
                               to-one       CollectionType
                                             |
                                        +----+----+----+
                                        |    |    |    |
                                   Collection Set List Map
                                        |    |    |    |
                                        +----+----+----+
                                             |
                                             v
                                  getElementType()
                                   + Map.getKeyType()
                                             |
                                             v
                                Build Criteria/query/report
                                 with security allowlist
```

Point to remember: "BASIC", "SINGULAR", and "PLURAL" are not three mutually exclusive categories. BASIC is a **mapping kind**, whereas singular/plural describe the **value structure of the attribute**.

---

## 49. Summary

Most important principles:

1. **The JPA Metamodel describes the persistent model recognized by the provider**, not simply Java reflection.
2. **Basic attribute is a mapping kind**, usually singular, yet not every singular attribute is basic.
3. **SingularAttribute** covers basic fields, embedded objects, and to-one associations.
4. **PluralAttribute** covers Collection, Set, List, and Map, for both element collections and to-many entity associations.
5. **Attribute.getPersistentAttributeType()** reports BASIC, EMBEDDED, MANY_TO_ONE, ONE_TO_MANY, ELEMENT_COLLECTION, etc.
6. **Type.getPersistenceType()** reports the JPA kind of the value/element type such as BASIC, ENTITY, or EMBEDDABLE; do not equate the two enums.
7. **getJavaType()** describes the Java type of the attribute/container; **getElementType()** describes the element/value of a plural attribute.
8. **MapAttribute.getKeyType()/getKeyJavaType()** must be used separately for map keys.
9. **getAttributes()** includes inherited persistent attributes; **getDeclaredAttributes()** includes only declarations on that managed type.
10. **getAttribute/getSingularAttribute/getPluralAttribute/getList/getSet/getMap** must be chosen appropriately; mismatched names/types can throw `IllegalArgumentException`.
11. **@Id/@Version** should be looked up via `isId`/`isVersion` and `IdentifiableType`, not inferred from field names.
12. **@Transient fields do not belong to the persistent metamodel**, even though reflection still sees those Java fields.
13. **Static metamodel** improves type safety for the Criteria API; the runtime metamodel suits introspection and dynamic tools.
14. **Entity relationship joins differ from scalar filters**; to-many joins can multiply rows and require careful query design.
15. **The JPA metamodel is not a physical schema API**, and does not provide complete portable table names, column names, indexes, FKs, or DDL constraints.
16. **Metadata-driven APIs still need allowlists, tenant scoping, and authorization**, rather than exposing the entire entity model to callers.
17. **Prefer standard JPA metadata before provider internals**, unless there is a concrete need and you accept the dependency/version testing.

When querying metadata in JPA, ask the right questions: **is the persistent attribute single-valued or collection-valued, how is it mapped, and what is the Java/JPA type of its value or element?** These three classification dimensions help construct safer Criteria Queries, prevent confusing basic fields with entity associations, and clearly establish the boundaries of the JPA Metamodel when analyzing relational models.
