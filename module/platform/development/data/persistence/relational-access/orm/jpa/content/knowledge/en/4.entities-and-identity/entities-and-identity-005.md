# Configuring Consistent Access in a JPA Mapping Model

In Jakarta Persistence (commonly called JPA), an **entity** is a Java object whose state is mapped to a database. When managing an entity, the persistence provider needs to know whether it will **read and write state through fields or through getters/setters**. That rule is called the **access type** of the mapping model.

Choosing an access type may look like merely deciding where to put annotations, yet it directly affects how JPA discovers persisted attributes, maps primary keys, tracks changes, loads associations, and interacts with getters/setters. An entity can compile cleanly and still map incorrectly if annotations sit in the wrong place.

The goal of this lesson is to establish consistent access across entities, mapped superclasses, embeddables, and identifiers; understand how JPA infers defaults; and intentionally use `@Access` when exceptions are needed.

## 1. What Is Access Type?

JPA supports two ways of accessing an entity's state:

- **Field access (`AccessType.FIELD`)**: the provider accesses object fields according to mapping metadata, including `private` fields. Mapping annotations are normally placed directly on fields.
- **Property access (`AccessType.PROPERTY`)**: the provider accesses attributes via JavaBeans getter/setter methods. Mapping annotations are normally placed on getters.

For example, both approaches below can map the `name` attribute to the `product_name` column, though through different access points:

~~~text
FIELD access                           PROPERTY access
-----------------------------------    -----------------------------------
@Column(name="product_name")           @Column(name="product_name")
private String name;                   public String getName() { ... }

Provider reads/writes field name       Provider reads/writes property name
via field access mechanism             via getName()/setName(...)
~~~

**Access type is not** database permissions, `public/private` visibility of the business API, or `FetchType.LAZY/EAGER`. It is the rule JPA uses to read and write **the mapped state of a Java object**.

Annotations affected by access placement include `@Id`, `@EmbeddedId`, `@Column`, `@Basic`, `@Version`, `@ManyToOne`, `@OneToMany`, `@Embedded`, `@Enumerated`, `@Convert`, and many other mapping annotations.

## 2. How Does JPA Determine the Default Access Type?

When `@Access` is not explicitly specified, JPA infers the access mode from **where mapping annotations are placed** in the model—especially the placement of `@Id` or `@EmbeddedId`:

~~~java
// @Id on field -> typically leads to FIELD access.
@Id
private Long id;
~~~

~~~java
// @Id on getter -> typically leads to PROPERTY access.
@Id
public Long getId() {
    return id;
}
~~~

In an entity hierarchy, access type inference is also influenced by mapping annotations across entities and `@MappedSuperclass` classes in the same hierarchy. **Do not think each attribute independently infers its own access mode just from where `@Column` is placed.** The default rule must remain consistent across the hierarchy if no explicit `@Access` is declared.

For a model without `@Access`, mixing mapping annotations on fields and getters within the same hierarchy can result in **undefined behavior under the specification**. A provider might ignore annotations, produce unexpected mappings, or raise an error. Do not treat a mixed setup as valid simply because one specific implementation happens to "run".

### Practical Rules

1. Decide on one uniform access type for the entity or hierarchy.
2. Place **`@Id` / `@EmbeddedId` and all other mapping annotations on the same side** matching the chosen access type.
3. When an exception is required, use `@Access` explicitly on the class or attribute.
4. Do not place duplicate mappings for the same attribute on both field and getter.
5. For mapped superclasses and embeddables, make the access type explicit so neither readers nor the provider have to guess.

## 3. Configuring FIELD Access

Example of an entity using field access:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "product_name", nullable = false, length = 150)
    private String name;

    @Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    @Transient
    private String displayLabel;

    protected Product() {
        // No-argument constructor required by JPA.
    }

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public void rename(String newName) {
        this.name = newName;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }

    public String getDisplayLabel() {
        return sku + " - " + name;
    }
}
~~~

Because `@Id` is on the `id` field, this model uses default field access. The `@Column` and `@Version` annotations are also placed on fields.

### How Does the Provider Work with State?

- When loading data, the provider can assign values directly to `private` fields without having to go through business getters/setters.
- Methods like `rename` or `changePrice` can still be used by the application to enforce business invariants.
- The provider can detect changes on **managed** entities via dirty checking and synchronize them at flush/commit.
- You do not have to create getters/setters for every field just so JPA works under field access.
- The `displayLabel` field is marked `@Transient`, so it does not become a persisted attribute; it is purely presentation data computed from persisted fields.

Field access does not eliminate the entity's requirement for an appropriate no-argument constructor. In the example, `protected Product()` is a suitable choice for provider instantiation. Furthermore, the fact that JPA reads/writes directly does not mean the application should freely mutate every field across all layers; controlled business methods can still be designed.

### Why Is FIELD Access Often Preferred?

Field access keeps mapping close to the actual object state. The business API can use `rename()`, `changePrice()`, or other domain methods without being forced to expose public setters for every attribute. Changes inside getter implementations are also less likely to affect mappings.

However, do not assume field access automatically enforces checks placed in setters. Since the provider may bypass setters, **rules that must always hold for data** still need to be enforced in appropriate places: constructors, business methods, validation, transactions, and database constraints.

## 4. Configuring PROPERTY Access

In property access, mapping annotations are placed on getters. Example:

~~~java
package com.example.persistence;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import java.math.BigDecimal;

@Entity
@Table(name = "subscriptions")
@Access(AccessType.PROPERTY)
public class Subscription {

    private Long id;
    private String planCode;
    private BigDecimal monthlyFee;

    protected Subscription() {
    }

    public Subscription(String planCode, BigDecimal monthlyFee) {
        this.planCode = planCode;
        this.monthlyFee = monthlyFee;
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    @Column(name = "plan_code", nullable = false, length = 40)
    public String getPlanCode() {
        return planCode;
    }

    protected void setPlanCode(String planCode) {
        this.planCode = planCode;
    }

    @Column(name = "monthly_fee", nullable = false, precision = 12, scale = 2)
    public BigDecimal getMonthlyFee() {
        return monthlyFee;
    }

    protected void setMonthlyFee(BigDecimal monthlyFee) {
        this.monthlyFee = monthlyFee;
    }

    @Transient
    public String getPlanSummary() {
        return planCode + ": " + monthlyFee;
    }

    public void changeFee(BigDecimal newFee) {
        this.monthlyFee = newFee;
    }
}
~~~

Here `@Access(AccessType.PROPERTY)` makes the choice explicit for the class. `@Id` and `@Column` annotations sit on the getters; state-holding fields carry no mapping annotations.

Following the JavaBeans model, the `planCode` property is defined by the `getPlanCode()` and `setPlanCode(...)` pair. With property access, appropriate accessors must be provided—typically `public` or `protected` getters/setters as required by JPA. Setters can be made `protected` to restrict external business code from calling them.

### Considerations When Writing Getters/Setters

Property access makes getters/setters **part of the persistence protocol**, so they must remain stable and predictable:

- Avoid network calls, file writes, event emission, or expensive work inside getters/setters of persistent attributes.
- Avoid mutating other data inside a getter (for instance, a getter incrementing a counter or updating a timestamp).
- Avoid setters that reject valid values the provider must set when hydrating state, unless that rule is carefully designed.
- Do not turn a persistent attribute's getter into a nondeterministic computation on each call.
- Mark display-only properties with `@Transient` on the **getter** when excluding them from mapping under property access.

For booleans, JavaBeans may use `isActive()` and `setActive(boolean)`; property names must remain consistent with the JavaBeans recognition supported by the provider.

## 5. Comparing FIELD and PROPERTY Access

| Aspect | `FIELD` | `PROPERTY` |
| --- | --- | --- |
| Mapping annotations | Placed on fields | Placed on getters |
| Default `@Id` placement | On field | On getter |
| How provider accesses state | Directly on fields per metadata | Through property accessors |
| Persistent getter/setter requirement | Not required solely for mapping | Requires appropriate accessors |
| Computed getters | Not automatically persistent unless tied to field mapping | May be treated as a property; use `@Transient` to exclude |
| Business API encapsulation | Easy to use domain methods instead of setters | Accessors become part of the mapping |
| Specific risk | Does not automatically execute setter logic | Getters/setters with side effects cause unpredictable behavior |
| Dirty checking | Can track managed entities | Can track managed entities |
| SQL/indexes/transactions | Not determined by access type itself | Not determined by access type itself |

There is no rule that `FIELD` is always faster than `PROPERTY` or vice versa. Actual overhead depends on the provider, bytecode enhancement, model, and query workload. Choose an access type primarily to ensure a **consistent and clear model**.

## 6. Using `@Access` for Explicit Declaration

Standard annotation:

~~~java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;

@Access(AccessType.FIELD)
// or:
@Access(AccessType.PROPERTY)
~~~

`@Access` can be placed at the entity, mapped superclass, embeddable, or attribute level where supported. It removes the ambiguity of default inference.

Direct declaration example:

~~~java
@Entity
@Access(AccessType.FIELD)
public class Invoice {
    @Id
    private Long id;

    @Column(name = "invoice_number", nullable = false)
    private String number;

    protected Invoice() {
    }
}
~~~

Once `@Access(AccessType.FIELD)` is written, readers do not have to infer from `@Id` placement how the provider accesses state. Even so, persistent field annotations must still be placed in the right spot; declaring `@Access` **does not fix annotations mistakenly placed on getters**.

### When Should You Put `@Access` on the Class?

- When the system has entities inheriting from a mapped superclass and you want the rule clear right on the class declaration.
- When a model has multiple contributors or code generation and needs conventions less reliant on inference.
- When an embeddable is reused across multiple entities with different access types.
- When attribute-level exceptions are needed and you want the default for the rest to be explicit.
- When migrating legacy models and wanting step-by-step control over mapping changes.

Explicit declaration does not remove the need to put annotations on the right target according to `FIELD` or `PROPERTY`.

## 7. Do Not Mix Field/Getter Annotations Arbitrarily

Consider a confusing entity:

~~~java
@Entity
public class WrongProduct {

    @Id
    private Long id;                // Suggests FIELD access.

    private String name;

    @Column(name = "product_name") // Wrong location for FIELD choice.
    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    protected WrongProduct() {
    }
}
~~~

With field-based default access, `name` is the field considered for mapping. Yet `@Column(name = "product_name")` was placed on the getter. As a result, the `product_name` column may **not be applied as intended**; mixing annotations this way is neither portable nor reliable.

Consistent fix using field access:

~~~java
@Entity
@Access(AccessType.FIELD)
public class Product {

    @Id
    private Long id;

    @Column(name = "product_name")
    private String name;

    protected Product() {
    }

    public String getName() {
        return name;
    }
}
~~~

Alternatively, if choosing property access, move `@Id` and mapping annotations uniformly onto the getters while providing matching getters/setters.

Specifically avoid two errors:

1. **Placing `@Id` on a field while placing `@ManyToOne` or `@Column` on a getter** without properly declaring an exception.
2. **Marking the same persistent attribute on both the field and the getter**, causing duplicate mapping or unpredictable behavior.

Exact error messages vary across Hibernate, EclipseLink, and other providers; do not design mappings relying on one provider happening to ignore misplaced annotations.

## 8. Intentional Exceptions: Overriding Access for a Single Attribute

Sometimes most of an entity is mapped via fields, yet one attribute needs to be accessed via property. In that case, use `@Access` on that specific attribute and exclude the backing state's default mapping path so it is not mapped twice.

Example of an entity defaulting to field access, while `normalizedCode` is read/written via getter/setter:

~~~java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Transient;

@Entity
@Access(AccessType.FIELD)
public class CatalogItem {

    @Id
    private Long id;

    @Column(name = "raw_code")
    private String rawCode;

    // Backing field only; avoid default FIELD mapping.
    @Transient
    private String normalizedCode;

    protected CatalogItem() {
    }

    @Access(AccessType.PROPERTY)
    @Column(name = "normalized_code")
    public String getNormalizedCode() {
        return normalizedCode;
    }

    protected void setNormalizedCode(String normalizedCode) {
        this.normalizedCode = normalizedCode;
    }
}
~~~

In this example:

- Other attributes use the class's field access.
- The `getNormalizedCode()` getter is marked `@Access(AccessType.PROPERTY)` and carries `@Column`.
- The `normalizedCode` backing field carries `@Transient` so it is not automatically mapped under class-level field access.
- A matching setter exists so the provider can assign the value back when loading data.

The opposite override can also occur: a class defaulting to `PROPERTY` can put `@Access(AccessType.FIELD)` on a selected field. In that case, ensure the corresponding getter is not also mapped by JPA as an independent property. **Do not apply overrides casually to every attribute**; each exception makes the model harder to read and maintain.

In practice, prefer one access type for the entire class. Attribute-level overrides should only be used when there is a clear reason, such as legacy code compatibility or an attribute with special access needs.

## 9. Access Type with `@MappedSuperclass` and Entity Inheritance

A common model has a base class holding the identifier and version control metadata:

~~~java
package com.example.persistence;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.Version;

@MappedSuperclass
@Access(AccessType.FIELD)
public abstract class BaseEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    public Long getId() {
        return id;
    }
}
~~~

Subclass:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer extends BaseEntity {

    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Customer() {
    }

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

In this model, mapping metadata on `BaseEntity` is on fields, and `Customer` also puts `@Column` on a field. Child entities inherit the identifier declared in the mapped superclass. `BaseEntity` itself does not necessarily have its own table because it is only annotated with `@MappedSuperclass`.

### Why Must You Consider the Entire Hierarchy?

In a model without explicit access declarations, default access is determined by annotation placement across the hierarchy. When a parent class puts `@Id` on a field while a child class puts `@Column` on a getter, this cannot safely be assumed to resolve as two independent default access modes.

When designing a hierarchy:

1. Determine where `@Id` or `@EmbeddedId` is defined.
2. Choose an appropriate access mode for the entity and mapped superclass.
3. Apply it uniformly to mapped attributes declared across levels.
4. If a class or attribute requires a different mode, use explicit `@Access` at the right place with matching annotation placement.

Table-inheritance strategies such as `SINGLE_TABLE`, `JOINED`, or `TABLE_PER_CLASS` answer **which tables store the data**; that is separate from **whether the provider accesses fields or properties**. Do not confuse `@Inheritance` with `@Access`.

## 10. Access Type of `@Embeddable` and `@Embedded`

An **embeddable** represents a group of values that can be embedded into an entity, such as a shipping address:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {

    @Column(name = "street")
    private String street;

    @Column(name = "city")
    private String city;

    protected Address() {
    }

    public Address(String street, String city) {
        this.street = street;
        this.city = city;
    }
}
~~~

~~~java
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class ShippingOrder {

    @Id
    private Long id;

    @Embedded
    private Address shippingAddress;

    protected ShippingOrder() {
    }
}
~~~

Under JPA's default rules, **an embeddable generally inherits the access type of the owning entity**, unless the embeddable itself has an appropriate explicit access declaration. Since `ShippingOrder` uses field access, the case above aligns with annotations placed on the fields of `Address`.

What if the same `Address` is embedded in another entity that uses property access? When reusing an embeddable with invariant mapping semantics, specify it explicitly:

~~~java
@Embeddable
@Access(AccessType.FIELD)
public class Address {
    @Column(name = "street")
    private String street;

    @Column(name = "city")
    private String city;

    protected Address() {
    }
}
~~~

As a result, `Address`'s access rule does not have to be inferred from each owning entity. If two entities need different column names for the same embeddable, use `@AttributeOverride` / `@AttributeOverrides` at the embedding site; **renaming columns** is a different concern from **choosing field/property access**.

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "billing_street")),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "billing_city"))
})
private Address billingAddress;
~~~

The snippet above requires the corresponding imports `jakarta.persistence.AttributeOverride`, `AttributeOverrides`, `Column`, `Embedded` and is placed in a field-access entity. The names `street` and `city` are attribute names of `Address`, while `billing_street` and `billing_city` are the target column names.

## 11. Access Type with `@Id`, `@EmbeddedId`, and Composite Keys

Identity is especially critical because JPA needs to identify entities and manage identity in the persistence context.

### 11.1. Single Key

With a single key:

~~~java
@Entity
@Access(AccessType.FIELD)
public class Department {
    @Id
    private Long id;

    private String name;

    protected Department() {
    }
}
~~~

`@Id` is on the field, matching the declared access type. If property access is chosen, `@Id` must be on the `getId()` getter. Do not move only `@Id` and leave other annotations on fields in the old style.

### 11.2. Composite Key with `@EmbeddedId`

For example, an order line identified by `orderId` and `lineNumber`:

~~~java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class OrderLineId implements Serializable {

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_number")
    private Integer lineNumber;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderLineId)) {
            return false;
        }
        OrderLineId that = (OrderLineId) other;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
~~~

Entity using the composite key:

~~~java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
@Access(AccessType.FIELD)
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(OrderLineId id, int quantity) {
        this.id = id;
        this.quantity = quantity;
    }

    public OrderLineId getId() {
        return id;
    }
}
~~~

`@EmbeddedId` is placed on the field because `OrderLine` uses field access. `OrderLineId` has an independent `@Access(FIELD)` so key-component mapping remains unambiguous even if reused in another context. Composite keys must meet primary-key type requirements, including `equals` / `hashCode` consistent with key values.

### 11.3. `@IdClass`

With `@IdClass`, the entity declares its key attributes with `@Id`, and a key class declares matching components by name and type per specification rules. Whether using `@IdClass` or `@EmbeddedId`, **the access type of identifier attributes on the entity must remain consistent with the chosen mapping mode**.

Example in a field-access entity:

~~~java
@Entity
@IdClass(EnrollmentId.class)
@Access(AccessType.FIELD)
public class Enrollment {
    @Id
    private Long studentId;

    @Id
    private Long courseId;

    protected Enrollment() {
    }
}
~~~

This snippet illustrates mapping only; to use it, `EnrollmentId` must be defined with matching attributes, appropriate constructors, and `equals` / `hashCode` per composite-key requirements. Choosing `@IdClass` vs. `@EmbeddedId` is an identity design decision, not a workaround for access-type rules.

## 12. Entity Associations Must Also Be Access-Consistent

Not only `@Column`, but association annotations also belong to persistence metadata. Under field access:

~~~java
@Entity
@Access(AccessType.FIELD)
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }
}
~~~

`@ManyToOne` and `@JoinColumn` are placed on the `customer` **field**. Under property access, they would be placed on the `getCustomer()` **getter** and the provider would use the corresponding accessor pair.

Choices such as `FetchType.LAZY`, cascade, owning side, and `mappedBy` belong to **association semantics**, not to whether a class uses field or property access. However, if association annotations are placed on the wrong side, the provider may not interpret the association as intended.

Two related entities **may** choose different access types if each entity is clearly and consistently configured within its own scope. There is no requirement that every entity across an entire application use a single style. Even so, a shared project convention usually reduces errors.

## 13. `@Transient`, `transient`, `static`, and Computed Attributes

An important part of configuring access is accurately identifying **which attributes JPA must persist**.

### In FIELD Access

Eligible instance fields can be persistent fields; Java `static` or `transient` fields are not handled as normal persistent state. `@Transient` can be used to exclude a field from mapping.

~~~java
@Entity
@Access(AccessType.FIELD)
public class Report {
    @Id
    private Long id;

    private String title;               // Persistent.

    @Transient
    private String displayOnlyNote;     // Not persistent.

    private transient String tempToken; // Not persistent.

    private static final String TYPE = "REPORT"; // Not an instance field.

    protected Report() {
    }
}
~~~

`transient` is a Java keyword; `@Transient` is a Jakarta Persistence annotation. They have different scopes of meaning: the keyword also relates to Java serialization, whereas the JPA annotation explicitly states the attribute is excluded from persistence mapping.

### In PROPERTY Access

Getters following JavaBeans conventions can be considered persistent properties. A getter meant solely for computation should be annotated with `@Transient` on the getter itself:

~~~java
@Transient
public String getDisplayText() {
    return getCode() + " / " + getName();
}
~~~

If `@Transient` is placed on the backing field while the entity uses property access, that annotation does not necessarily exclude the property getter as intended. Always apply annotations on the **side active under the current access type**.

## 14. Interaction with Frameworks, Reflection, and Code Generation

### 14.1. Lombok

Lombok can generate getters/setters automatically, yet JPA does not automatically switch to property access merely because a class has `@Getter` or `@Setter`.

~~~java
@Entity
@Access(AccessType.FIELD)
@Getter
public class Category {

    @Id
    private Long id;

    private String name;

    protected Category() {
    }
}
~~~

This is a Lombok syntax example; using it requires the Lombok annotation imports and dependency. The entity still maps via fields due to `@Access(FIELD)`. Avoid generating uncontrolled `equals`, `hashCode`, or `toString` across all lazy associations; that easily causes unexpected queries or recursion.

### 14.2. Serialization Frameworks

Jackson and other object-to-JSON libraries may use getters, fields, or their own annotations. Serialization configuration **does not determine** JPA's access type. A field mapped by JPA might not be exposed in JSON; conversely, a computed getter may appear in JSON without being a database column.

This is a good reason to avoid returning entities directly as API responses when controlling exposed fields and loaded associations matters. DTOs or projections may be more suitable.

### 14.3. Proxies and Bytecode Enhancement

Some providers use proxies or bytecode enhancement for lazy loading, change tracking, and access optimization. This may introduce specific requirements or restrictions around constructors, `final` methods, `final` classes, and state access. **The standard rules for FIELD/PROPERTY remain the mapping contract**, though provider constraints should be consulted when using advanced features.

Do not assume `FIELD` means JPA "never invokes methods", or `PROPERTY` means "every getter is only called once". The provider is entitled to manage entities through mechanisms conforming to the specification and synchronization points.

### 14.4. Bean Validation

Validation annotations such as `@NotNull` and `@Size` from Jakarta Validation have their own object validation mechanism; where validation annotations sit and how validation engines read fields/properties is a related decision, not identical to JPA access. Design consistently, especially when expecting validation to apply to both input data and the persistence lifecycle.

## 15. Choosing an Access Type by Scenario

| Scenario | Often More Maintainable Choice | Reason |
| --- | --- | --- |
| Entity with rich business methods, avoiding public setters | FIELD | Metadata sits on state; no need to expose setters |
| Legacy code already designed as JavaBeans with mappings on getters | PROPERTY | Avoids rewriting the entire mapping contract just to change convention |
| Multiple entities inheriting a mapped superclass containing id | Explicit and uniform access across the hierarchy | Reduces risk of misplacing `@Id` and annotations in subclasses |
| Embeddable reused across multiple entities | Explicit `@Access` on the embeddable | Does not depend on each owner's access type |
| One attribute must go through a special getter/setter | Attribute-level `@Access` override | Explicitly maps the exception and avoids double mapping |
| Simple entity with no special requirements | Pick one shared convention and stay consistent | Fewer surprises during maintenance and onboarding |

The entire application is not forced to use a single access type. However, **within a single entity/hierarchy, every exception must be expressed clearly**. Switching from FIELD to PROPERTY is fundamentally changing the contract between the Java model and the provider, not just moving annotations around to make code "look nicer".

## 16. Migrating an Existing Model Without Skewing Mappings

Suppose a legacy project places annotations on getters, yet you want to standardize on field access. A sensible approach:

1. **Identify current access.** Find where `@Id`, `@EmbeddedId`, and mapping annotations sit across the entity, mapped superclass, and related embeddables.
2. **Identify the expected schema.** Record table/column names, associations, primary keys, `@Version`, converters, and non-persisted attributes.
3. **Choose the new access.** Declare `@Access(AccessType.FIELD)` or `PROPERTY` explicitly if there is any risk of mis-inference.
4. **Move annotations to the right side.** Align `@Id`, `@Column`, `@JoinColumn`, `@Embedded`, `@Version`, etc.; avoid missing inherited mappings.
5. **Distinguish computed getters.** Put `@Transient` on the proper side when needed to avoid adding unintended columns.
6. **Handle exceptions.** For attributes that must keep the old access mode, use attribute-level `@Access` and prevent mapping both the backing field and the getter.
7. **Verify behavior against the database.** During development, verify mapping metadata, persist/find/update results, associations, keys, and alignment with the real schema.

Example of a common mistake during migration:

~~~java
// Before: property access
@Id
public Long getId() {
    return id;
}

@Column(name = "customer_name")
public String getName() {
    return name;
}
~~~

If you move only `@Id` onto the field while leaving `@Column` on the getter, the class may no longer map as expected. To switch to field access, both `@Id` and `@Column` must be placed on the corresponding fields, along with any other association/key annotations.

Note: changing access type **does not necessarily require changing the schema**, provided the resulting metadata still points to the same tables and columns. However, changing how the provider reads/writes state can affect getters/setters, computed values, business validations, and behavior of existing instances. Do not treat access refactoring as a purely syntactic change.

## 17. Illustrative Scenarios and Troubleshooting

### Scenario A: `@Id` on Field, `@Version` on Getter

~~~java
@Id
private Long id;

private long version;

@Version
public long getVersion() {
    return version;
}
~~~

Under default field access, placing `@Version` on the getter is inconsistent. Move `@Version` down to the field, or configure explicit access if an exception is genuinely desired. This case is particularly sensitive because `@Version` drives optimistic locking; a wrong mapping can break concurrency control.

### Scenario B: Field-Access Entity with Getter Returning Uppercase Value

~~~java
private String code;

public String getCode() {
    return code == null ? null : code.toUpperCase();
}
~~~

If the entity uses `FIELD`, the provider stores the state of the `code` field rather than automatically taking the uppercased string from the getter. If stored data must always be normalized, place the normalization rule in an appropriate place—such as constructors/update methods, converters, or validation—rather than assuming the provider calls the getter to transform data.

### Scenario C: Property-Access Entity with Getter Generating a New Value Every Call

~~~java
public String getRequestToken() {
    return java.util.UUID.randomUUID().toString();
}
~~~

If this getter is treated as a persistent property, the provider may read unstable values and produce confusing write behavior. If it is purely runtime data, place `@Transient` on the getter or design it as a business method that does not follow persistent-property getter conventions.

### Scenario D: Two Entities Using the Same `Address`, One FIELD and One PROPERTY

If the embeddable does not declare access explicitly, inheriting access type from the owner can make annotation placement inside `Address` inconsistent. The clear solution is to define `@Access(AccessType.FIELD)` or `PROPERTY` directly on the embeddable and keep all metadata on the same side.

### Scenario E: Placing `@Transient` in the Wrong Spot

A class uses `PROPERTY` and puts `@Transient` on a backing field, yet `getDisplayText()` is not explicitly excluded. Do not expect `@Transient` on the field to reliably suppress a property accessed via its getter. Put the annotation on the getter according to the active access type.

## 18. Self-Check Questions

**1.** An entity has `@Id` on a field and `@Column` on a getter. Where is the inconsistency?

**Answer:** Default access is field access, yet the other attribute's metadata is attached to the getter side. Unify annotation placement or declare an explicit exception properly using `@Access`.

**2.** An entity uses `@Access(FIELD)` and has only a getter, with no setter, for the `name` attribute. Does JPA strictly have to call a setter to load `name`?

**Answer:** No. Field access allows the provider to manipulate the field according to metadata; however, the entity must still meet other JPA and provider requirements.

**3.** Why must a mapped superclass containing `@Id` be checked before a subclass places `@Column`?

**Answer:** Default access is tied to the mapping hierarchy. If the parent class uses field access, the child class should not arbitrarily place persistent annotations on getters without explicit `@Access`.

**4.** When should you write `@Access(AccessType.FIELD)` on an embeddable?

**Answer:** When you want to state the access mode explicitly, especially if the embeddable may be used inside multiple entities with different access types.

**5.** A class uses `PROPERTY` and has a `getFormattedPrice()` method for UI display. How do you ensure JPA does not treat it as a persisted attribute?

**Answer:** Put `@Transient` on the getter (or design the method not to be a persistent getter) consistent with the chosen access model.

**6.** Is moving `@Id` from a getter to a field always a harmless change?

**Answer:** No. It can change the default access type; you must review all mapping annotations across the hierarchy, including associations, keys, and inherited attributes.

## Conclusion

**Configuring consistent access is a foundational requirement for JPA to map entities and identity accurately.** With `FIELD`, the provider works through fields and metadata sits on fields. With `PROPERTY`, the provider works through getters/setters and metadata sits on getters. The placement of `@Id`/`@EmbeddedId` is a key signal of the default access type, yet consistency must be evaluated across the entire hierarchy.

Choose one clear access type for each mapping model; apply it uniformly to IDs, basic attributes, and associations; use attribute-level `@Access` only when exceptions are genuinely needed; and make access explicit on reused embeddables. Only when JPA operates on the right entity state do downstream mechanisms like dirty checking, optimistic locking, and association management work as designed.
