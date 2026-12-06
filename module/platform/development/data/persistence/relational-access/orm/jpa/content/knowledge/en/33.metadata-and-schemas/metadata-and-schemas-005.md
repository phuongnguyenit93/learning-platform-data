# Overriding Mappings with XML and Managing Configuration Sources in JPA

In the Java Persistence API (JPA), developers commonly map entities using annotations such as `@Entity`, `@Table`, `@Column`, `@ManyToOne`, and `@JoinColumn`. This approach is intuitive because the metadata sits right next to the Java class. However, JPA also supports **XML mapping metadata**: configuring mappings in an XML file external to the entity source code.

A project may use XML to:

- Override table or column names when integrating with a legacy database.
- Adjust fetch mappings or relationship mappings without placing all information in annotations.
- Use entity classes without directly depending on certain JPA annotations where appropriate.
- Declare named queries, converters, and other mapping metadata.
- Standardize certain defaults across the entire persistence unit.
- Separately manage the **mapping source**, **connection configuration source**, **schema migration source**, and **environment configuration**.

Example of a Java entity:

```java
package com.example.catalog.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    @Column(name = "product_name", length = 100)
    private String name;

    protected Product() {
    }

    public Product(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

An XML mapping file can override the table name and column name:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.0">

    <entity class="com.example.catalog.domain.Product">
        <table name="catalog_item"/>

        <attributes>
            <basic name="name">
                <column name="display_name" length="200"/>
            </basic>
        </attributes>
    </entity>
</entity-mappings>
```

In a persistence unit where this file is properly loaded and there is no other excluding/overriding configuration, the XML metadata for the declared elements can replace the corresponding annotation metadata: `product` becomes `catalog_item`, and `product_name` becomes `display_name`.

**Important:** XML is not an SQL migration file. XML changes **how JPA interprets the mapping**; it does not guarantee that the physical schema of the database has been updated accordingly.

This lesson belongs to the **Metadata and Schemas** chapter, module *Data Persistence Relational Access ORM JPA*. The focus is on **how to use XML to override JPA mappings and how to manage configuration sources consistently and verifiably, avoiding drift between code, mapping, and database**.

> **Core principle:** Identify a single authoritative source for each type of information: **entity mapping**, **persistence-unit setup**, **runtime environment**, and **schema evolution**. Only use XML overrides when there is a specific reason, control the override scope clearly, and verify that the provider has loaded the right file.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between `persistence.xml`, `orm.xml`, and custom-named XML mapping files.
2. Explain the role of annotations compared to XML mapping metadata.
3. Understand the meaning of **XML override** and the **metadata-complete** case.
4. Configure JPA to load one or more XML mapping files.
5. Override table, column, ID, generated value, version, and association mappings using XML.
6. Recognize the difference between **field access** and **property access** when writing XML.
7. Use defaults, listeners, named queries, and attribute overrides intentionally.
8. Avoid misconceptions about **precedence order** when annotations, XML, and runtime settings are all involved.
9. Manage development, testing, and production configurations without embedding secrets in the repository.
10. Distinguish XML mapping changes from physical database schema changes.
11. Verify effective metadata using the JPA Metamodel, SQL logging, and integration tests.
12. Troubleshoot common errors: file not loaded, wrong namespace, wrong Java member name, missing ID, duplicate metadata, and schema drift.
13. Establish conventions so every developer knows which configuration is the source of truth.

## 2. Two Different XML Layers in JPA

JPA has two important kinds of XML that are often lumped together as "JPA XML":

| File | Primary Purpose | Typical Contents |
|---|---|---|
| `META-INF/persistence.xml` | **Defines the persistence unit** | Provider, transaction type, data source, entity classes, mapping files, properties, caching, validation |
| `META-INF/orm.xml` or another mapping file | **Defines or overrides mapping metadata** | Entity, table, column, ID, relationship, embedded mapping, named query, listeners |

Diagram:

```text
Application startup
       |
       v
persistence.xml / container or framework configuration
       |
       +-- Persistence unit name
       +-- Provider
       +-- Data source / transaction mode
       +-- Entity discovery
       +-- References to XML mapping files
       |
       v
Mapping metadata resolution
       |
       +-- Java annotations
       +-- orm.xml / other JPA XML mapping files
       +-- Mapping defaults / metadata-complete rules
       |
       v
EntityManagerFactory
       |
       +-- Effective entity model
       +-- Mappings, converters, queries, relationships
       |
       v
SQL generated and executed against real database schema
```

### 2.1. persistence.xml does not replace orm.xml

`persistence.xml` is not where you write most `<entity>` and `<attributes>` mapping metadata. It directs how to initialize the persistence unit and can reference mapping files.

### 2.2. orm.xml does not replace database migrations

`orm.xml` describes how classes/properties correspond to tables/columns. If you set `<table name="catalog_item"/>`, the database must still have the `catalog_item` table or an appropriate schema creation mechanism; an XML file does not automatically rename an active table in production.

### 2.3. Annotations and XML can coexist

A class with `@Entity`, `@Id`, and `@Column` can still be partially remapped via XML. You are not forced to delete all annotations every time you add XML mapping.

### 2.4. But you must know who has the final say

If a table name is declared in both an annotation and XML, you need to know **whether the XML is loaded**, **whether the entity has metadata-complete**, **whether the provider has proprietary extensions**, and **whether another XML mapping file declares a conflict**. Do not rely on "the filename sounds right."

---

## 3. Structure of a Persistence Unit

A Jakarta Persistence example with resource-local transactions:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.0">

    <persistence-unit
        name="catalogPU"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <mapping-file>META-INF/catalog-mapping.xml</mapping-file>

        <class>com.example.catalog.domain.Product</class>
        <class>com.example.catalog.domain.Category</class>

        <properties>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="none"/>
        </properties>
    </persistence-unit>
</persistence>
```

Elements and attributes:

- `name="catalogPU"`: the persistence unit name used when creating the `EntityManagerFactory`.
- `transaction-type="RESOURCE_LOCAL"`: transaction management via JPA `EntityTransaction` in a plain Java SE example.
- `provider`: the selected JPA implementation.
- `mapping-file`: the resource path of the XML mapping file to load.
- `class`: declares classes in the unit (an explicit approach when explicit registration is desired).
- `properties`: JPA/provider configuration as needed.

This is an **illustrative** configuration and does not yet include a datasource or JDBC driver. JTA or Spring container-managed transaction projects manage these differently; do not call `em.getTransaction()` on a JTA-managed `EntityManager`.

### 3.1. Where is persistence.xml placed?

Typical layout:

```text
src/main/resources/
└── META-INF/
    ├── persistence.xml
    └── catalog-mapping.xml
```

When built:

```text
target/classes/ or build/resources/main/
└── META-INF/
    ├── persistence.xml
    └── catalog-mapping.xml
```

Inside a JAR, they are typically resources structured on the classpath.

### 3.2. The mapping-file path is a resource path

```xml
<mapping-file>META-INF/catalog-mapping.xml</mapping-file>
```

does not mean JPA will read an absolute path like:

```text
C:\projects\catalog\src\main\resources\META-INF\catalog-mapping.xml
```

During deployment, the provider locates resources according to persistence unit/classpath rules. If the file exists in the source tree but is not packaged onto the classpath, startup may report mapping file not found.

### 3.3. Persistence unit name is a configuration identifier

Java SE example:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalogPU");

try {
    EntityManager em = emf.createEntityManager();
    try {
        // ...
    } finally {
        em.close();
    }
} finally {
    emf.close();
}
```

The name `catalogPU` must match the initialized configuration. If the application has multiple persistence units, you must identify which unit owns each entity and which unit loads each mapping file.

---

## 4. Standard orm.xml and Custom-Named Mapping Files

The common default name is:

```text
META-INF/orm.xml
```

JPA has discovery rules for this default mapping resource inside a persistence unit under the appropriate packaging structure. However, to simplify operations and avoid implicit dependencies in complex projects, you can **declare mapping-file explicitly**, especially for files not using the default name.

### 4.1. Declaring custom-named files

```xml
<mapping-file>META-INF/catalog-mapping.xml</mapping-file>
<mapping-file>META-INF/order-mapping.xml</mapping-file>
```

Splitting files by bounded context or domain module can make reviewing mappings easier.

### 4.2. Do not declare the same mapping file twice via two paths

If `META-INF/orm.xml` is automatically loaded by the provider and you also declare it explicitly, check how the provider handles it to avoid duplicate resources/metadata. Do not rely on duplicate loading to produce a useful ordering override.

### 4.3. Do not confuse the mapping filename with the entity name

The file `catalog-mapping.xml` is just a resource; the default entity name is still tied to the Java class or configured mapping `name`, not derived from the filename.

### 4.4. Multiple persistence units

```text
catalogPU -> catalog-mapping.xml
billingPU -> billing-mapping.xml
```

A mapping file loaded in `catalogPU` does not automatically affect `billingPU`. At the same time, if the same class is managed in multiple persistence units with different mappings, do not arbitrarily mix `EntityManager` instances from the two units within the same transaction or business operation.

---

## 5. How Does XML Override Annotations?

An annotated mapping:

```java
@Entity
@Table(name = "products_v1")
public class Product {

    @Id
    private Long id;

    @Column(name = "display_name", length = 120)
    private String name;
}
```

XML:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.0">

    <entity class="com.example.catalog.domain.Product">
        <table name="catalog_product"/>

        <attributes>
            <basic name="name">
                <column name="product_label" length="200"/>
            </basic>
        </attributes>
    </entity>
</entity-mappings>
```

If the XML is applied properly, the explicit XML metadata takes precedence for those corresponding mapping elements. The Java property remains `name`, while the mapped column becomes `product_label`.

### 5.1. Partial override does not discard all annotations

If the XML only declares:

```xml
<entity class="com.example.catalog.domain.Product">
    <table name="catalog_product"/>
</entity>
```

then the intent is to override the table mapping, while other metadata not replaced by corresponding XML declarations can still come from annotations according to the merge rules.

### 5.2. Distinguish override levels

"XML overrides annotations" does not mean a blanket rule that "every declaration in every XML file always has absolute precedence, in file order." In practice you must consider:

- The specific metadata fragment declared in XML.
- The presence of `metadata-complete`.
- Persistence unit-level default metadata.
- Differences between entity-level and attribute-level metadata.
- Duplicate XML mapping declarations.
- The JPA specification version and vendor-specific extensions.

### 5.3. When overriding, specify the exact Java member name

```xml
<basic name="name">
    <column name="product_label"/>
</basic>
```

`name="name"` is the **persistent Java attribute name**, not `display_name` or the current SQL column name. Writing `<basic name="product_label">` when the class has no such attribute can make the metadata invalid.

### 5.4. XML does not directly alter the Java API

Even if the database column changes, the method `product.getName()` is still `getName()`; JPQL still accesses `p.name` rather than `p.product_label`.

---

## 6. When to Use metadata-complete?

JPA provides a way to specify that an entity or mapping scope uses **XML as the complete mapping source**, rather than merging XML with mapping annotations.

Example:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.0">

    <entity
        class="com.example.catalog.domain.Product"
        access="FIELD"
        metadata-complete="true">

        <table name="catalog_product"/>

        <attributes>
            <id name="id"/>

            <basic name="name">
                <column name="product_label" length="200"/>
            </basic>
        </attributes>
    </entity>
</entity-mappings>
```

Intent: this entity's mapping is defined by XML and does not fall back on the corresponding JPA mapping annotations to fill in parts you forgot to declare.

### 6.1. Why is enabling it hastily dangerous?

When `metadata-complete="true"`, mapping elements that exist only in annotations may no longer be used. For example:

```java
@Version
private Long version;
```

If the XML complete mapping forgets to declare `<version name="version"/>`, optimistic version mapping may not be configured as you expected.

### 6.2. Do not switch to metadata-complete just to rename one column

If the requirement is merely renaming `products_v1` to `catalog_product`, a partial override is usually lower-risk and duplicates less metadata.

### 6.3. Appropriate situations

- Legacy entity classes where adding JPA annotations is undesirable or impossible.
- A codebase with a policy of keeping all mapping metadata in XML.
- A bounded context whose mappings need to be managed by a database integration team.
- A set of mappings generated/controlled by a separate pipeline with clear tests.

### 6.4. Entity identification and ID must still be valid

JPA must still know which Java type is an entity, which attribute is the primary key, and how relationship ownership works. With complete mapping, the XML file must describe all required elements.

---

## 7. xml-mapping-metadata-complete at the Persistence Unit Level

In addition to entity-level metadata-complete, XML allows declaring mapping metadata to be completely in XML at the persistence unit scope according to specification rules.

Conceptual structure example:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.0">

    <persistence-unit-metadata>
        <xml-mapping-metadata-complete/>
    </persistence-unit-metadata>

    <entity class="com.example.catalog.domain.Product"
            access="FIELD">

        <table name="catalog_product"/>

        <attributes>
            <id name="id"/>
            <basic name="name">
                <column name="product_label"/>
            </basic>
        </attributes>
    </entity>
</entity-mappings>
```

### 7.1. Broader scope than entity-level complete

This is a major architectural choice: **mapping annotations can be ignored across the entire persistence unit**. A class not fully declared in XML may become unmanaged or lack essential mapping information.

### 7.2. Do not use it to "silence warnings"

A warning about a column name or access type should not be handled by enabling unit-wide complete metadata. Doing so can alter the metadata of dozens of other entities.

### 7.3. Must test startup and every entity

If adopting a global XML-complete strategy, ensure that:

- All required entities have XML metadata.
- IDs/embedded IDs, associations, and inheritance are described.
- Versions/converters/listeners are not lost.
- Named queries, filters, and vendor extensions are handled from the appropriate source.
- No class expected to be managed purely via annotations is silently omitted.

### 7.4. Do not treat complete mapping as a way to "switch databases at runtime"

XML-complete is a **metadata consolidation mechanism when the EntityManagerFactory is built**, not a runtime switch allowing the same EMF to map a class to different schemas per request.

---

## 8. Field Access and Property Access in XML

JPA has two persistent state access models:

- **FIELD**: maps directly to Java fields.
- **PROPERTY**: maps to JavaBean properties (getter/setter contract).

### 8.1. Field access

Java:

```java
public class Product {

    private Long id;

    private String name;

    protected Product() {
    }
}
```

XML:

```xml
<entity class="com.example.catalog.domain.Product"
        access="FIELD"
        metadata-complete="true">

    <attributes>
        <id name="id"/>
        <basic name="name"/>
    </attributes>
</entity>
```

`name="name"` refers to the field `name`.

### 8.2. Property access

Java:

```java
public class Product {

    private Long id;
    private String name;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    protected void setName(String name) {
        this.name = name;
    }
}
```

XML:

```xml
<entity class="com.example.catalog.domain.Product"
        access="PROPERTY"
        metadata-complete="true">

    <attributes>
        <id name="id"/>
        <basic name="name"/>
    </attributes>
</entity>
```

### 8.3. Avoid unintended mixing of access types

If annotations place `@Id` on a field while XML specifies `access="PROPERTY"`, unexpected mapping behavior can occur if precedence/metadata-complete rules are misunderstood. Choose a clear access convention and test it with the metamodel and SQL.

### 8.4. Java attribute name is not the getter method name

With property access, XML uses `name="name"`, not `name="getName"`.

### 8.5. @Transient and transient fields

When using XML-complete mapping, if a Java field is non-persistent, ensure the scope of default field/property discovery and appropriate transient declarations are set. Do not skip defining persistent attributes just because a field lacks `@Column`.

---

## 9. Overriding Table, Schema, and Catalog

Mapping elements can specify:

```xml
<entity class="com.example.catalog.domain.Product"
        access="FIELD">

    <table name="catalog_product"
           schema="catalog"
           catalog="shop_data"/>

    <attributes>
        <id name="id"/>
    </attributes>
</entity>
```

Depending on the database, `schema` and `catalog` can have different meanings:

- PostgreSQL typically organizes table names under schemas.
- MySQL uses database names in ways close to catalog/schema depending on the driver.
- SQL Server and Oracle have their own conventions.

### 9.1. Do not hard-code environment schemas unnecessarily

If the same artifact runs across dev/staging/prod with different schema names, hard-coding `schema="dev_catalog"` in XML can cause production deployments to access the wrong location.

### 9.2. Consider persistence-unit defaults

Schema/catalog defaults can be set for a group of entities via XML metadata rules; however, defaults should only be used when truly consistent and must not alter data source or tenant routing semantics.

### 9.3. Schema name is not a connection target

`<table schema="catalog">` does not determine the JDBC URL or database server. Which database the data source connects to is configured elsewhere and cannot be solved simply by changing the schema in entity mappings.

### 9.4. Mapping renames must be paired with migrations

`catalog_product` must exist in the DB; `@Table`/XML only controls the emitted SQL and does not safely transform a legacy table into a new table.

---

## 10. Overriding Columns and Basic Attributes

An entity with fields:

```java
private String sku;
private String title;
private BigDecimal price;
private boolean active;
```

XML:

```xml
<entity class="com.example.catalog.domain.Product"
        access="FIELD"
        metadata-complete="true">

    <table name="catalog_product"/>

    <attributes>
        <id name="id">
            <column name="product_id"/>
        </id>

        <basic name="sku" optional="false">
            <column name="product_code"
                    nullable="false"
                    length="64"/>
        </basic>

        <basic name="title" optional="false">
            <column name="display_title"
                    nullable="false"
                    length="200"/>
        </basic>

        <basic name="price" optional="false">
            <column name="unit_price"
                    nullable="false"
                    precision="14"
                    scale="2"/>
        </basic>

        <basic name="active">
            <column name="is_active" nullable="false"/>
        </basic>
    </attributes>
</entity>
```

Elements:

- `<basic name="title">`: persistent Java attribute.
- `<column name="display_title">`: database column name.
- `nullable="false"`: mapping/schema metadata, not a Bean Validation `@NotNull` runtime validator.
- `length`: commonly used for strings.
- `precision`/`scale`: commonly used for decimals.
- `optional`: JPA mapping metadata for the nullability of a basic attribute.

### 10.1. Having different Java and SQL names is normal

JPQL uses:

```jpql
select p from Product p where p.title = :title
```

not:

```jpql
select p from Product p where p.display_title = :title
```

### 10.2. Changing nullable does not automatically add a DB constraint

If you update XML `nullable="false"` without adding `NOT NULL` in a migration, runtime behavior depends on the schema/tooling. Production should use migrations and verify actual database constraints.

### 10.3. XML column precision must align with domain numeric rules

A `BigDecimal` with precision/scale mapping does not automatically validate every business currency rule or rounding strategy. Bean Validation, domain methods, and appropriate DB CHECK constraints may also be needed.

### 10.4. Omitting an attribute in XML-complete mapping

When using `metadata-complete="true"`, verify every attribute intended to be persisted. If a mapping is missing or the access convention is wrong, unexpected columns may be generated or necessary annotation metadata may be dropped. Do not infer effective mapping from Java source alone.

---

## 11. Overriding @Id and @GeneratedValue with XML

Java entity has:

```java
private Long id;
private String name;
```

Complete XML:

```xml
<entity class="com.example.catalog.domain.Product"
        access="FIELD"
        metadata-complete="true">

    <table name="catalog_product"/>

    <attributes>
        <id name="id">
            <column name="product_id"/>

            <generated-value
                strategy="SEQUENCE"
                generator="catalog_product_seq"/>
        </id>

        <basic name="name"/>
    </attributes>
</entity>
```

The referenced sequence generator must be declared in an appropriate place in the XML mapping, for example:

```xml
<sequence-generator
    name="catalog_product_seq"
    sequence-name="catalog_product_id_seq"
    allocation-size="50"/>
```

The placement of `<sequence-generator>` in XML must comply with the XSD version: it can be declared at the entity scope or at the appropriate level in mapping metadata. Do not place XML elements arbitrarily outside the order/parent permitted by the schema.

### 11.1. SEQUENCE is not always available on every database

Databases may not support sequences in the same way. The JPA provider/dialect determines the corresponding SQL and strategy. If the target DB is better suited to IDENTITY, choose the right mapping/generator.

### 11.2. allocation-size must match the generator design

A mismatched allocation size or database sequence increment can cause unexpected ID generation behavior depending on the provider. Switching from IDENTITY to SEQUENCE is not just an XML change; it requires migration and testing.

### 11.3. Do not use XML to arbitrarily switch the PK column on a DB with existing data

Changing the `id` mapping from `product_id` to `legacy_key` can cause JPA to query the wrong column, break FK joins, or misidentify rows. Verify PK uniqueness, FK references, and migrations.

### 11.4. @IdClass and @EmbeddedId

Composite keys require accurate metadata. With XML-complete, declare `id-class` or `embedded-id` according to the model. Do not simply write `<id name="id"/>` if the class actually uses embedded or composite identity.

---

## 12. Overriding @Version and Optimistic Locking Metadata

Java:

```java
private Long version;
```

XML:

```xml
<attributes>
    <id name="id"/>

    <version name="version">
        <column name="row_version"
                nullable="false"/>
    </version>
</attributes>
```

### 12.1. Why does version matter?

`@Version`/`<version>` enables JPA to detect stale entity updates under optimistic locking semantics.

```text
A: load Product#42 version=7
B: load Product#42 version=7
A: update -> version=8, COMMIT
B: update based on version=7 -> conflict
```

### 12.2. metadata-complete can drop the version mapping

If the Java source has `@Version` but the XML complete mapping does not declare `<version>`, optimistic locking may not operate as designed. This is one of the major risks when migrating annotation mappings to XML.

### 12.3. Do not assign version manually

Application code should not arbitrarily assign `version` to "match" XML. Version is managed by the JPA provider for entity-level writes.

### 12.4. Bulk JPQL/native SQL must handle version explicitly

Even when an entity has a version mapping from XML, bulk JPQL/native UPDATEs do not automatically perform full entity-level optimistic version handling. Manual version predicates/increments and persistence context/cache synchronization are required when executing DML directly.

---

## 13. Overriding @ManyToOne and Join Columns

Suppose:

```java
public class Order {

    private Long id;
    private Customer customer;
}
```

XML:

```xml
<entity class="com.example.order.domain.Order"
        access="FIELD"
        metadata-complete="true">

    <table name="sales_order"/>

    <attributes>
        <id name="id">
            <column name="order_id"/>
        </id>

        <many-to-one
            name="customer"
            target-entity="com.example.customer.domain.Customer"
            fetch="LAZY"
            optional="false">

            <join-column
                name="customer_id"
                referenced-column-name="customer_id"
                nullable="false"/>
        </many-to-one>
    </attributes>
</entity>
```

### 13.1. name is the Java property

`name="customer"` corresponds to the `customer` field/property in the `Order` class.

### 13.2. join-column is the owning side's FK

`name="customer_id"` specifies the FK column in the owning entity `Order`'s table. `referenced-column-name="customer_id"` must match the actual target column in the `Customer` mapping.

### 13.3. LAZY is a fetch intention, not an absolute SQL guarantee

For to-one relationships, lazy proxying/bytecode enhancement and query timing may depend on the provider. Changing from EAGER to LAZY requires testing runtime behavior and API serialization, not merely editing XML and assuming N+1 queries disappear.

### 13.4. Do not confuse JPA cascade with foreign-key ON DELETE

XML cascade metadata controls JPA persistence operations, not database FK cascade actions. If the schema FK specifies `ON DELETE CASCADE`, that is a separate database-level behavior.

---

## 14. Overriding @OneToMany and mapped-by

Suppose `Order` has `OrderLine`s; `OrderLine` is the owning side because it holds the `order_id` FK.

Java:

```java
public class Order {

    private Long id;

    private List<OrderLine> lines = new ArrayList<>();
}

public class OrderLine {

    private Long id;
    private Order order;
}
```

XML for Order:

```xml
<entity class="com.example.order.domain.Order"
        access="FIELD"
        metadata-complete="true">

    <table name="sales_order"/>

    <attributes>
        <id name="id"/>

        <one-to-many
            name="lines"
            target-entity="com.example.order.domain.OrderLine"
            mapped-by="order"
            fetch="LAZY">

            <cascade>
                <cascade-persist/>
                <cascade-merge/>
            </cascade>
        </one-to-many>
    </attributes>
</entity>
```

XML for OrderLine:

```xml
<entity class="com.example.order.domain.OrderLine"
        access="FIELD"
        metadata-complete="true">

    <table name="order_line"/>

    <attributes>
        <id name="id"/>

        <many-to-one
            name="order"
            target-entity="com.example.order.domain.Order"
            optional="false">

            <join-column name="order_id" nullable="false"/>
        </many-to-one>
    </attributes>
</entity>
```

### 14.1. mapped-by references the Java member name

`mapped-by="order"` means the `OrderLine.order` attribute, **not the SQL FK column name `order_id`**.

### 14.2. The owning side controls the FK

If in memory you only add an `OrderLine` to `order.getLines()` without setting `line.order`, the owning side may remain unsynchronized. XML does not automatically fix inconsistent object relationships on both sides.

### 14.3. Cascade must follow aggregate boundaries

`cascade-persist` or `cascade-remove` has broad impact. Do not enable cascade ALL just to save a collection, especially for reference entities shared across multiple aggregates.

### 14.4. orphanRemoval and deletion

Orphan removal helps manage entities no longer referenced by a parent collection in appropriate mappings. If XML overrides an annotation that already has `orphanRemoval=true`, check the effective metadata; careless changes can leave child rows undeleted or delete them unexpectedly.

---

## 15. Embedded Value Objects and Attribute Overrides

An `@Embeddable` value object:

```java
public class Address {

    private String street;
    private String city;
    private String postalCode;
}
```

`Customer` contains:

```java
private Address billingAddress;
private Address shippingAddress;
```

To keep the two embedded copies from mapping to the same columns, use XML attribute overrides:

```xml
<entity class="com.example.customer.domain.Customer"
        access="FIELD"
        metadata-complete="true">

    <table name="customer"/>

    <attributes>
        <id name="id"/>

        <embedded name="billingAddress">
            <attribute-override name="street">
                <column name="billing_street"/>
            </attribute-override>

            <attribute-override name="city">
                <column name="billing_city"/>
            </attribute-override>

            <attribute-override name="postalCode">
                <column name="billing_postal_code"/>
            </attribute-override>
        </embedded>

        <embedded name="shippingAddress">
            <attribute-override name="street">
                <column name="shipping_street"/>
            </attribute-override>

            <attribute-override name="city">
                <column name="shipping_city"/>
            </attribute-override>

            <attribute-override name="postalCode">
                <column name="shipping_postal_code"/>
            </attribute-override>
        </embedded>
    </attributes>
</entity>
```

### 15.1. The embedded class must also have mapping metadata

In an XML-complete strategy, `Address` must be identified as an embeddable using appropriate XML metadata, rather than relying on `@Embeddable` if mapping annotations have been disabled.

```xml
<embeddable class="com.example.customer.domain.Address"
            access="FIELD">

    <attributes>
        <basic name="street"/>
        <basic name="city"/>
        <basic name="postalCode"/>
    </attributes>
</embeddable>
```

### 15.2. Attribute override name is the embedded object's property

`street` is the Java field/property name in `Address`. The column names are `billing_street`/`shipping_street`.

### 15.3. Do not use attribute-override to change relationship ownership

`<attribute-override>` is for applicable basic/embedded attribute mappings. If a nested member is an association, you need an association override mechanism or dedicated mapping per the spec.

### 15.4. The schema must still contain the columns

XML does not create `billing_street` columns automatically on a production database unless schema generation tooling is configured and permitted to alter the DB—which should not be used as the primary migration mechanism.

---

## 16. XML Named Queries

A named JPQL query can be placed in annotations:

```java
@NamedQuery(
    name = "Product.findActive",
    query = "select p from Product p where p.active = true"
)
```

or in XML mapping:

```xml
<named-query name="Product.findActive">
    <query>
        select p
        from Product p
        where p.active = true
        order by p.id
    </query>
</named-query>
```

### 16.1. JPQL still uses entity names and attribute names

Despite the mapped table `catalog_product` and column `is_active`, JPQL uses `Product` and `active` from the JPA model.

### 16.2. Named queries are loaded alongside metadata

Many providers parse/validate named queries when creating the `EntityManagerFactory`. An invalid JPQL query can cause startup failure, which is useful for failing fast; exact validation timing depends on the provider.

### 16.3. Do not use XML named queries to "rename SQL tables"

Changing `select p from Product p` to SQL `select * from catalog_product` is not a valid named JPQL query with the same semantics. Native named queries require separate mapping/result handling.

### 16.4. Query name collisions

If both annotations and XML declare the same named query name, you must understand XML override rules and avoid creating duplicate inconsistent declarations across multiple files. Ideally each named query has one authoritative source.

---

## 17. Entity Listeners and Lifecycle Callbacks from XML

JPA entity lifecycle events include `PrePersist`, `PreUpdate`, `PostLoad`, and so on. XML can configure listeners instead of relying solely on annotations.

Java listener:

```java
package com.example.catalog.persistence;

import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import java.time.Instant;

public class ProductAuditListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        // Illustrative example:
        // In a real project, explicitly type-check and use
        // an audited interface or a dedicated listener.
    }

    @PreUpdate
    public void beforeUpdate(Object entity) {
        // Should not invoke external HTTP or database calls here.
    }
}
```

XML can reference the listener class at the appropriate scope:

```xml
<entity-listeners>
    <entity-listener
        class="com.example.catalog.persistence.ProductAuditListener"/>
</entity-listeners>
```

### 17.1. XML and annotation listeners can interact

When XML overrides or completes metadata, callbacks/listeners are applied according to persistence spec rules. Do not assume both `@EntityListeners` annotations and XML listeners run in the desired order unless the configuration has been tested.

### 17.2. Listeners are not service transaction orchestration

Do not call external APIs or execute complex business workflows inside pre-persist/pre-update. Callbacks execute within the persistence lifecycle; they may fire near flush and are subject to transaction failure/rollback.

### 17.3. Separate auditing from schema generation

A listener setting timestamps or `createdBy` does not automatically create `created_at`/`created_by` columns. Mapping and DB migrations must stay synchronized.

### 17.4. Do not use listeners to modify mapping metadata at runtime

The `EntityManagerFactory` is already built with a fixed mapping model. A callback on an entity instance is not a mechanism for dynamically changing column or table names.

---

## 18. AttributeConverter and XML

JPA supports `AttributeConverter<X,Y>` to convert a Java value to its JDBC/DB representation.

Example:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus value) {
        return value == null ? null : value.name();
    }

    @Override
    public OrderStatus convertToEntityAttribute(String value) {
        return value == null
            ? null
            : OrderStatus.valueOf(value);
    }
}
```

XML can register converters and apply them to persistent attributes via the corresponding mapping metadata.

### 18.1. When should you choose a converter?

- A value object type represented in a single column.
- Legacy code mapping into a domain enum/type.
- Encoding a well-defined format.

### 18.2. Do not confuse converters with general-purpose serialization

Converters apply to specific types/attributes and have restrictions around IDs, versions, relationships, or special mappings per the spec/provider. Do not apply a global converter to a very common type without verification.

### 18.3. When both annotations and XML declare converters

You must clearly determine the effective mapping. If XML metadata-complete drops a `@Convert` annotation, behavior can change. Provider metadata tests and SQL values must be verified.

### 18.4. Data migration is still required

Changing a converter from storing `ACTIVE` to `A` does not automatically convert existing `ACTIVE` rows in the DB to `A`. A migration or backward-compatibility strategy is needed.

---

## 19. Defaults in persistence-unit-metadata

XML can declare shared defaults for the persistence unit, for example:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.0">

    <persistence-unit-metadata>
        <persistence-unit-defaults>
            <schema>catalog</schema>
            <access>FIELD</access>
        </persistence-unit-defaults>
    </persistence-unit-metadata>

    <!-- entities ... -->
</entity-mappings>
```

### 19.1. Defaults reduce repetition

If many entities share the same schema and access convention, defaults keep the XML concise and consistent.

### 19.2. Defaults are not a replace-all policy

Explicit entity/attribute metadata can override defaults according to the rules. Structure the files so readers can tell which values are defaults and which are specific overrides.

### 19.3. Schema defaults still affect portability

A persistence unit targeting multiple database vendors may face different schema naming conventions. Do not carry a hard-coded default into production if database conventions do not match.

### 19.4. Do not place arbitrary defaults across multiple XML files

Files in the same persistence unit can introduce unit-wide defaults or declarations. Avoid multiple authors defining conflicting defaults; do not rely on implicit file load order to pick a winner.

---

## 20. XML Schema Version and Namespace

A Jakarta Persistence 3.0 `orm.xml` uses:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.0">
    <!-- mapping elements -->
</entity-mappings>
```

In the pre-Jakarta ecosystem, JPA XML could use namespaces such as:

```text
http://xmlns.jcp.org/xml/ns/persistence/orm
http://java.sun.com/xml/ns/persistence/orm
```

depending on the historical JPA version.

### 20.1. Namespace and API must match

If the code uses `jakarta.persistence.*` but the XML was copied from an older `javax.persistence.*` project, the provider may fail to parse it or semantics may differ from expectations.

### 20.2. Version must match the deployed provider

Do not change `version="3.0"` to `3.1` or `3.2` simply because a library is newer without confirming the provider supports that XML schema. Likewise, do not use newer XML elements under an older XSD expecting the parser to safely ignore them.

### 20.3. Should you declare xsi:schemaLocation?

You can declare `schemaLocation` referencing the exact XSD version so IDE/build validation recognizes the structure. Skeleton configuration example:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    version="3.0">
    <!-- You can add the exact xsi:schemaLocation
         per the documentation/XSD of the JPA version used. -->
</entity-mappings>
```

If using `schemaLocation`, you must use the namespace and XSD URL **matching the deployed specification**; do not invent paths. A build pipeline can validate XML against pinned/versioned XSDs to avoid runtime network dependencies.

### 20.4. Well-formed XML does not mean valid mapping

An XML parser may accept a syntactically valid file even when:

- The class does not exist.
- The attribute `name` does not exist.
- ID mapping is missing.
- The join column is wrong.
- Entity or named query metadata is duplicated.
- An extension element is unsupported.

Only the JPA provider's startup metadata validation detects errors at the mapping layer; some mistakes only surface when SQL executes.

---

## 21. Configuration Source Management Rules: Classify Before Choosing a File

A system typically has multiple configuration sources:

```text
Java annotations
orm.xml files
persistence.xml
Framework configuration
Provider properties
Environment variables / Secrets Manager
Database schema migrations
Database runtime settings
```

The way to avoid conflicts is to **assign authority by information type**.

| Information Type | Recommended Authoritative Source |
|---|---|
| Java entity attributes and domain model | Java source |
| Table/column/association mappings | Annotations by default, intentional XML overrides |
| Persistence unit identity and mapping resource list | `persistence.xml` or explicit framework EMF configuration |
| JDBC URL/username/password | Environment/secret store, never hard-coded in mapping XML |
| Pool size/timeout | Environment framework/data source configuration |
| Hibernate-specific behavior | Provider configuration with pinned version |
| Creating/altering tables, columns, indexes | Flyway/Liquibase/migration scripts |
| Business constraints | Domain logic + DB constraints |
| Transaction boundaries | JTA/Spring/application service |
| Cache and fetch policy | JPA/provider config + use-case-driven tuning |
| Startup schema validation | Provider-supported validation/checks, not migration |
| Production rollout/rollback | Deployment/migration plan |

**The table above is a governance convention**, not a mandatory JPA rule. However, it reduces the chance of a single change being declared in three places without anyone knowing which source wins.

### 21.1. "One source of truth" does not mean everything sits in a single file

Different layers have different responsibilities: mapping XML and DB schemas both describe columns, yet serve different purposes. What must be avoided is **two sources sharing ownership of deciding the same property without a clear rule**.

### 21.2. Use XML overrides as a reasoned exception

If 95% of mappings are managed via annotations, keep XML only for legacy overrides rather than migrating all entity metadata to XML.

### 21.3. Never declare the same column under different names across three layers

For example:

```text
Java annotation: product_name
orm.xml:        display_label
DB migration:   title
```

Without tests, JPA-generated SQL will point to the wrong column. Every change must update the authoritative mapping source and schema migration in sync.

---

## 22. Precedence Rules: There Is No Single Universal Table for Everything

A common mistake is stating:

> "Environment variables beat XML, XML beats annotations, and YAML beats persistence.xml."

That statement is overly broad and misleading because **each metadata/property layer has its own precedence rules**.

### 22.1. Mapping metadata

When combining annotations + JPA XML mapping, XML declarations take precedence under JPA mapping rules when describing the same metadata element, subject to spec limits and `metadata-complete` semantics. This is **mapping resolution**.

### 22.2. Persistence properties

Properties in `persistence.xml` can be supplemented or overridden by properties passed when creating the `EntityManagerFactory` via the bootstrap API, depending on the property and deployment environment. These are **runtime bootstrap settings**, not XML mapping metadata overrides.

### 22.3. Framework configuration

Spring Boot has `application.yml`/`application.properties`, environment variables, command-line arguments, config servers, secrets, and Spring's property source precedence. **Those are framework rules**, and do not automatically alter JPA metadata precedence.

### 22.4. Provider-specific settings

`hibernate.*`, EclipseLink-specific settings, and framework-level properties have their own semantics and overrides, and do not belong to the same hierarchy as `@Column` vs `<column>`.

### 22.5. Migration schema

Even when XML mapping takes precedence over annotations, it does not take precedence over **database reality**. A DB table/column either exists or does not; schema migration is what modifies the actual database.

---

## 23. Runtime Property Overrides When Creating EntityManagerFactory

With Java SE `Persistence` bootstrap:

```java
Map<String, Object> overrides = new HashMap<>();

overrides.put(
    "jakarta.persistence.jdbc.url",
    jdbcUrlFromEnvironment
);
overrides.put(
    "jakarta.persistence.jdbc.user",
    jdbcUserFromSecrets
);
overrides.put(
    "jakarta.persistence.jdbc.password",
    jdbcPasswordFromSecrets
);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "catalogPU",
        overrides
    );
```

Properties passed at bootstrap can be used to override or supply configuration for the persistence unit per the JPA bootstrap contract.

### 23.1. Do not embed secrets in source control

Do not store:

```xml
<property
    name="jakarta.persistence.jdbc.password"
    value="production-password"/>
```

in the repository. Use environment/secret managers managed by infrastructure, with access controls and rotation.

### 23.2. Runtime properties are not per-entity SQL mapping overrides

Passing an arbitrary key such as `"product.table"="catalog_prod"` to `createEntityManagerFactory` will not make standard JPA alter `@Table`/XML mappings. Only properties recognized by the provider or framework take effect.

### 23.3. Datasource injection and RESOURCE_LOCAL differ from JTA

In a JTA/container environment, data sources and transaction coordination have separate configurations. Do not copy a `RESOURCE_LOCAL` JDBC credentials example and expect JTA enlistment.

### 23.4. Bootstrap-time, not per-request

Mapping/EMF configuration is generally resolved **when initializing the EntityManagerFactory**. Do not modify an environment variable mid-request expecting existing `EntityManager` instances to switch table mappings.

---

## 24. XML Across dev, test, staging, and production Environments

One codebase can run across multiple environments, yet should not maintain separate XML mapping files if the schema contract must stay unified.

### 24.1. Things that typically differ by environment

- Database URL/hostname.
- Username/password/secret.
- Connection pool size.
- Timeout/retry policy.
- Logging verbosity.
- Schema name or tenant routing when required by architecture.
- Cache backend/region sizes.
- Feature flags for application behavior.

### 24.2. Things that should generally stay the same

- Entity/table/column mapping contract (unless explicitly supporting legacy multi-schema variants).
- Constraint semantics.
- Named queries.
- Primary key mappings.
- Relationship ownership.
- Versioning.
- Compatible migration history.

### 24.3. Avoid creating uncontrolled dev-orm.xml / prod-orm.xml

If dev uses column `product_name` while prod uses `legacy_name`, code may pass locally yet fail in production. If two schema variants genuinely exist:

1. Explicitly define support in the architecture.
2. Maintain two sets of migrations and integration tests.
3. Do not rely on "swapping files silently" as a deployment hack.
4. Verify that the packaged resource artifact matches the intended profile.
5. Plan for schema convergence where possible.

### 24.4. Do not use Hibernate auto-update schema as primary production migration

A setting like `hibernate.hbm2ddl.auto=update` can generate unreviewed schema changes. Prefer versioned, code-reviewed migrations with rollback/forward plans. Startup schema validation can help detect drift, but it does not replace migrations.

---

## 25. Spring Boot and JPA Configuration Sources

In Spring Boot, many applications let the framework auto-configure the `EntityManagerFactory` from a `DataSource` and `spring.jpa.*` settings without **directly using persistence.xml in the Java SE way**.

Configuration example:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/catalog
    username: app_user
    # Read password from secret environment; never commit real values.
  jpa:
    properties:
      hibernate:
        format_sql: true
```

### 25.1. Do not confuse framework configuration with JPA XML mapping

`application.yml` typically holds runtime/environment settings. It is not a portable replacement for `orm.xml` with `<entity>`/`<attributes>` metadata.

### 25.2. When XML mapping must be loaded in Boot

You can use mapping resources mechanisms, framework-supported `EntityManagerFactory` configuration, or explicit persistence unit configuration. The exact approach depends on the Spring Boot/Spring ORM version and how the EMF is built.

Do not simply drop `META-INF/orm.xml` into a resources folder and **assume** it is loaded properly across every auto-configuration setup. Check startup logs, the effective metamodel, and SQL.

### 25.3. Do not accidentally configure two EntityManagerFactories

If you manually define a `LocalContainerEntityManagerFactoryBean` while Boot still auto-configures a second EMF, repository bindings may point to the wrong factory or mapping files may apply to an unused factory. Name beans, persistence units, and transaction managers explicitly.

### 25.4. @Transactional does not determine metadata overrides

`@Transactional` coordinates transactions. It does not override `@Table`, `orm.xml`, or the database schema.

---

## 26. ORM XML in a Multi-Module Application

Suppose a repository looks like:

```text
catalog-service/
├── catalog-domain/
│   └── src/main/java/.../Product.java
├── catalog-persistence/
│   ├── src/main/resources/META-INF/
│   │   └── catalog-mapping.xml
│   └── ...
└── catalog-app/
    ├── src/main/resources/META-INF/
    │   └── persistence.xml
    └── ...
```

### 26.1. The module containing entities can differ from the module containing mapping XML

As long as classes and resources are packaged onto the persistence unit/classpath properly and referenced, XML can live outside the entity source module. However, the build must include them in the deployed artifact.

### 26.2. Goal of splitting modules

- The domain library has minimal dependency on mapping specifics.
- The persistence adapter owns the mappings.
- Application bootstrap owns datasource/transaction setup.

### 26.3. Moving a Java package requires updating XML

If a class moves from:

```text
com.example.catalog.domain.Product
```

to:

```text
com.example.core.catalog.Product
```

then `class="..."` in XML must change accordingly, unless package defaults and short names are used per the spec. Compilers generally do not refactor XML strings automatically without IDE support.

### 26.4. Do not unintentionally package two copies at the same resource path

If two dependency JARs both provide `META-INF/orm.xml`, resource discovery/classloader behavior can become unpredictable or providers may process multiple files. Use clearly namespaced resource filenames and explicit `mapping-file` entries in large systems.

### 26.5. Classloader startup is an early detection point

A missing mapping file or nonexistent mapped class typically fails `EntityManagerFactory` bootstrapping. That is a good failure to catch at startup/integration tests rather than during order processing.

---

## 27. XML vs Annotations: Criteria for Choosing the Mapping Source

| Criterion | Annotations | XML Mapping |
|---|---|---|
| Readability when opening entity class | Very direct | Must also open XML |
| Ease of refactoring field/class names | Usually well supported by IDE | XML strings can easily be missed |
| Fits domain/persistence code in same module | Good | Adds extra configuration |
| Mapping classes you don't want to annotate | Harder | Well suited |
| Overriding a few legacy tables/columns | Can edit source directly | Useful when separating mapping |
| Centralized metadata management | Metadata scattered across classes | Can group by XML files |
| Risk of duplicate metadata | Lower if annotations-only | High if mixing both without a policy |
| JPA portable spec support | Yes | Yes |
| Sensitivity to XSD/packaging | Lower | Higher; needs valid namespace/resource |
| Tooling generation capability | Possible | Possible |
| Changes without recompiling Java class | May require rebuild | XML resource can change, still needs redeploy/rebootstrap |
| Production schema migration | Does not replace migration | Does not replace migration |

### 27.1. When annotations are usually better

- Most greenfield projects.
- Entity ownership clearly resides with the Java team.
- Mappings do not vary across environments.
- Wanting compiler/IDE refactoring support.

### 27.2. When XML has advantages

- Legacy schemas with complex mappings.
- Shared class models that should not be polluted with persistence annotations.
- Needing metadata control from an independent persistence module.
- Migrating from one JPA mapping source to another during a tested parallel transition phase.

### 27.3. When using both

Establish a convention:

> Annotations are the default mapping. XML only overrides an approved list of metadata with documented reasons. Do not enable `metadata-complete` unless performing full XML mapping.

### 27.4. Do not judge by line count of XML vs annotations

Fewer lines are not always better. Accurate, understandable mappings without drift that are verified by tests matter far more.

---

## 28. Managing Mapping Changes and Schema Migrations Together

Requirement: rename column `Product.name` from `product_name` to `display_name`.

### 28.1. If only XML is edited

JPA may generate SQL:

```sql
SELECT product_id, display_name
FROM catalog_product
WHERE product_id = ?;
```

while the DB still has `product_name`, resulting in a "column not found" error.

### 28.2. If only the database is modified

The DB renames the column to `display_name`, while JPA still queries `product_name` per old annotations/XML, also failing.

### 28.3. Versioned change workflow

1. Write the DB migration.
2. Update the authoritative mapping (annotation or XML).
3. Update native queries referencing the old column.
4. Update affected views, triggers, ETL, and reporting.
5. Write integration tests against the migrated schema.
6. Review backward compatibility for rolling deployments.
7. Execute migration and deployment in a safe order.
8. Prepare a rollback or forward-fix plan.

### 28.4. Expand-and-contract for rolling deployments

If old and new app versions run concurrently, a direct column rename can break old instances. One strategy:

```text
Phase 1: Expand
  Add display_name, keep product_name.
  Backfill/synchronize according to plan.

Phase 2: Deploy new app
  New app reads/writes the new format;
  compatibility window is controlled.

Phase 3: Contract
  Once all old instances are gone,
  drop old column and clean up mappings.
```

No single recipe applies verbatim to every schema; execute according to FK dependencies, triggers, locks, and practical rollback capability.

---

## 29. Do Not Use Mapping XML as a Per-Request Database Selector

A flawed idea:

```text
Tenant A -> Product maps to schema_a.product
Tenant B -> Product maps to schema_b.product
```

and swapping XML files per HTTP request.

Normally, an `EntityManagerFactory` boots with **a single effective mapping model**. Mapping XML is not meant for dynamically switching table or schema names on every request.

### 29.1. Appropriate multi-tenancy approaches

- Database-per-tenant.
- Schema-per-tenant.
- Discriminator/tenant-column model.
- Provider multi-tenancy support or datasource routing.
- Clear mapping abstraction aligned with the JPA provider and transaction boundaries.

### 29.2. When using schema-per-tenant

A provider may support switching schemas or connections based on tenant context, which is not the same as swapping `orm.xml` at runtime. Verify provider/version support, cache keying, and connection pool state.

### 29.3. Do not treat tenant column mapping as authorization

Even if XML maps `tenant_id` correctly, the application must still filter/match the authorized tenant and prevent cross-tenant writes.

### 29.4. Cache and metamodel

An EMF holds metadata and caches tied to the mappings it manages. Never blindly share cache entries or `EntityManager` instances across tenants when identities/domain keys are not properly namespaced.

---

## 30. Schema Generation: A Separate Feature, Not Migration

JPA provides schema generation configuration. For example:

```xml
<property
    name="jakarta.persistence.schema-generation.database.action"
    value="none"/>
```

### 30.1. none in production

Setting `none` explicitly states that initializing the persistence unit does not intend to auto-create or drop schemas using that standard mechanism.

### 30.2. create/drop-and-create

Useful in disposable test database environments, but highly dangerous if accidentally executed on critical data. Never enable it via an ambiguous profile that might be activated in production.

### 30.3. validate is typically provider-specific

An option like:

```text
hibernate.hbm2ddl.auto=validate
```

is a Hibernate ORM configuration, not a standard value for `jakarta.persistence.schema-generation.database.action`. If used, check version/dialect compatibility and the limits of the schema validation implementation.

### 30.4. Valid mapping does not guarantee compatible schema

The provider may start up cleanly yet only fail during query execution due to mismatched column types, precision, missing FKs/indexes, or naming strategies. Integration tests executing SQL are needed, not just XML parsing.

---

## 31. Metamodel: Checking Whether Entity Mappings Are Recognized

JPA provides a metadata API:

```java
Metamodel metamodel = em.getMetamodel();

EntityType<Product> type =
    metamodel.entity(Product.class);

System.out.println(type.getName());

for (Attribute<? super Product, ?> attribute
        : type.getAttributes()) {
    System.out.println(
        attribute.getName()
        + " : "
        + attribute.getJavaType().getSimpleName()
    );
}
```

### 31.1. What is Metamodel useful for verifying?

- Is `Product` managed as an entity?
- Do expected Java attributes appear?
- Are ID/version attributes recognized by JPA?
- Which mapping category do singular/plural associations have?
- What entity name is used in JPQL?

### 31.2. Limitation: standard metamodel does not necessarily expose SQL tables/columns

Standard JPA `EntityType<Product>` focuses on the entity model and attributes. It has no simple portable API equivalent to `getTableName()`/`getColumnName()` across all providers.

To verify physical SQL mappings, use:

- Provider-specific metadata APIs if genuinely needed.
- SQL logging with bind parameters following security policy.
- Integration tests performing queries/INSERT/UPDATE.
- JDBC `DatabaseMetaData` and schema introspection.
- Schema validation/migration assertions.

### 31.3. Do not treat the generated static metamodel as proof of table names

`Product_` with `name` provides Criteria API type safety for Java attributes. It does not prove the XML-mapped column is `display_name`.

---

## 32. Simple Test: Does the Table/Column Override Really Work?

An integration test should run against the target database or a container database with the matching dialect.

Fixture:

```sql
CREATE TABLE catalog_product (
    product_id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);
```

XML:

```xml
<entity class="com.example.catalog.domain.Product"
        access="FIELD"
        metadata-complete="true">
    <table name="catalog_product"/>
    <attributes>
        <id name="id">
            <column name="product_id"/>
        </id>
        <basic name="name">
            <column name="display_name"/>
        </basic>
    </attributes>
</entity>
```

Test:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    Product product =
        new Product(42L, "JPA XML Mapping");

    em.persist(product);
    tx.commit();

    em.clear();

    Product loaded =
        em.find(Product.class, 42L);

    assertEquals(
        "JPA XML Mapping",
        loaded.getName()
    );
} finally {
    em.close();
}
```

### 32.1. Why clear before find?

To avoid `find` simply returning the managed instance already held in the L1 cache after `persist`, letting the test "pass" without actually reading from the DB.

### 32.2. Inspect SQL/generated schema

Verify SQL actually hits `catalog_product.display_name`, not `product.product_name`. This requires observing actual SQL/DB state, since standard metamodel does not expose physical columns fully.

### 32.3. Do not rely solely on H2 for every decision

H2 or in-memory databases may differ from PostgreSQL, Oracle, or SQL Server on schema identifiers, sequences, DDL, and quoting. For critical use cases, test against the target provider, dialect, and database.

### 32.4. Re-read using a fresh context

If a test must prove data was committed, read via a new `EntityManager` or a cleared context after commit. If L2 cache is enabled and you want to verify a physical DB read, configure an appropriate cache policy.

---

## 33. Testing That metadata-complete Does Not Drop @Version

Suppose `Product` has a Java `@Version`, while XML uses `metadata-complete="true"`.

The test should confirm that effective entity metadata still contains `version`:

```java
EntityType<Product> type =
    em.getMetamodel().entity(Product.class);

SingularAttribute<? super Product, ?> version =
    type.getVersion(Long.class);

assertEquals("version", version.getName());
```

If the JPA provider lacks the expected version metadata, the XML complete mapping omitted it or is misconfigured.

### 33.1. Test optimistic conflict

Two `EntityManager`s load the same `Product` version, one updates and commits first, and the other updates and expects an optimistic conflict per JPA semantics. This is a concurrency integration test, distinct from merely querying the metamodel.

### 33.2. When ID mapping fails

`EntityManagerFactory` may fail due to a missing ID. Do not "guess-fix by adding `@Id` on the Java class" when XML-complete is ignoring annotations; add the proper XML mapping instead.

### 33.3. Do not equate compile success with mapping success

The Java compiler does not parse all JPA XML metadata. A project that compiles cleanly can still fail at EMF bootstrap or SQL query execution.

---

## 34. Testing Relationship Mappings and FKs

If XML declares:

```xml
<many-to-one name="customer">
    <join-column name="customer_id"/>
</many-to-one>
```

test both directions:

1. Persist `Customer`.
2. Persist `Order` with `order.customer=customer`.
3. Flush/commit.
4. Verify `sales_order.customer_id` is correct.
5. Load `Order` in a new context and read `order.getCustomer()`.
6. If there is a `mapped-by` collection, verify the relationship is synchronized.

### 34.1. FK and join-column must align

An XML mapping may parse successfully yet generate SQL joins on the wrong column names, causing query failures or unexpected results.

### 34.2. Relationship ownership does not change due to Java collections

If XML sets `mapped-by` incorrectly, merely adding a child to the parent collection may fail to persist the FK. Use domain helper methods to keep both sides synchronized.

### 34.3. Note on lazy loading

Test accessing associations both inside a transaction and after closing the `EntityManager` to understand the fetch plan and avoid provider-specific `LazyInitializationException` during API serialization.

### 34.4. Avoid overly trivial test data

If there is only one `Customer` and one `Order`, a broken join might appear to pass by coincidence. Test multiple customers/orders with distinct IDs and real FKs.

---

## 35. Verify Packaged Resources Instead of Only Inspecting the Source Tree

A real-world failure:

```text
src/main/resources/META-INF/catalog-mapping.xml
  -> exists

jar deployed:
  -> missing META-INF/catalog-mapping.xml
```

Causes can include build resource filters, excludes, multi-module packaging, or shadow/fat JAR configuration.

### 35.1. Diagnostic questions when XML fails to load

- Is the file actually inside the running artifact?
- Does the `mapping-file` path match the resource path?
- Is the persistence unit name correct?
- Is the EMF created from `persistence.xml` or a different Spring auto-configuration?
- Are there multiple EMFs, with the service using the wrong unit?
- Is the XML namespace/version compatible with the provider?
- Do JPA provider logs report mapping file not found or ignored?

### 35.2. Do not try fixing paths with absolute filesystem paths in code

Hard-coding `C:\...\src\main\resources\...` may work on a developer machine yet fail inside a container or JAR. Use classpath/resource conventions.

### 35.3. Fail fast at startup

A required mapping file should be verified at EMF bootstrap with startup integration tests and clear logging. Do not let production discover the mistake only when a user hits a rarely used endpoint.

---

## 36. Duplicate XML Definitions and Ordering Issues

A project contains:

```text
catalog-mapping.xml
product-legacy-overrides.xml
product-test-overrides.xml
```

All three declare `Product` with different `table` values.

### 36.1. Do not treat mapping-file order as an arbitrary override chain

Do not design:

```text
file A declares Product
file B declares Product and "definitely wins"
file C declares Product and "definitely wins even more"
```

as a general portable rule. JPA XML mapping has specific merge/override/duplicate semantics; conflicting declarations can make the provider fail or behave unexpectedly.

### 36.2. Better strategy

- Each entity has one primary mapping XML file.
- One authoritative location for table/column/ID mappings.
- Test configurations use a dedicated persistence unit if needed.
- Do not layer production mapping files implicitly on top of one another.
- Change reviews clearly call out which XML mappings are affected.

### 36.3. When multiple variants are needed

Use explicit packaging/profiles tested separately, or an appropriate provider multi-tenancy/custom mapping strategy—never assume an invariant override chain across files.

### 36.4. Inspect all sources during PR reviews

When someone edits `@Column` while an XML override is active, the annotation change may have **no effect**. Code reviews must read effective configuration, not just Java diffs.

---

## 37. Mapping Metadata vs Application Properties vs Database Schema

Example of a change:

```text
JPA entity:
  Product.price

XML:
  <column name="unit_price" precision="14" scale="2"/>

Application config:
  JDBC URL = jdbc:postgresql://.../catalog

DB migration:
  ALTER TABLE catalog_product
  ADD COLUMN unit_price NUMERIC(14,2)
```

### 37.1. Java entity: application state semantics

`price` is a `BigDecimal`, and domain rules may require it to be non-negative.

### 37.2. XML: how state is persisted

`unit_price` is the SQL column name along with precision/scale mapping.

### 37.3. Application config: where to connect and runtime operation

The JDBC URL selects the database instance; timeouts and pool sizes govern operational behavior. These are not Java attribute mappings.

### 37.4. Migration: physical state of the database

A migration adds the actual column. It does not interpret `<column name="..."/>` in Java domain terms.

### 37.5. Constraints: protection when multiple writers exist

`CHECK (unit_price >= 0)` protects the DB even when native SQL bypasses Bean Validation or the JPA lifecycle.

---

## 38. Managing Passwords and Sensitive Information

Never store in an XML repository:

```text
Production database password
JDBC URL with embedded password
Private certificates or access tokens
Service credentials
```

### 38.1. Use a secret manager or secure environment

Inject secrets at runtime via environment injection, container secrets, or cloud secret stores with explicit access policies.

### 38.2. Do not log the entire properties Map

`Persistence.createEntityManagerFactory` accepts a `Map` containing passwords. When debugging, do not call `System.out.println(overrides)` or dump the full config to logs.

### 38.3. Do not commit multiple persistence-prod.xml files with credentials

Splitting configuration per environment can help for topology, but secrets must stay outside source control.

### 38.4. Encryption alone does not solve key management

Encrypting a password and storing both the ciphertext and key in the same repository provides little security improvement. Use secret storage with proper rotation and auditing.

---

## 39. Version Control and Review for XML Mappings

Because XML does not have a compiler verifying Java field names at normal compile time, review workflows should be strict:

- Keep mapping XML under version control alongside the code using it.
- Never manually edit XML directly on a production server without committing.
- Pair every mapping change with a migration (if physical schema changes).
- Have integration tests that boot the EMF and execute SQL.
- Assign clear ownership for each mapping file.
- Document reasons for overrides on legacy cases.
- Use formatters and schema validation to reduce XML mistakes.
- Diff schema migrations and mapping sources together in the same PR.

### 39.1. Comment unusual overrides

```xml
<!-- Legacy DB uses column "P_NM".
     Do not change to "product_name" before migration V24. -->
<basic name="name">
    <column name="P_NM"/>
</basic>
```

Comments should explain the **reason and real constraint**, not just say "override."

### 39.2. Avoid environment-dependent values in XML

An untested "prod-only" mapping file can become a source of deployment failures. Prefer code artifacts with consistent mapping contracts.

### 39.3. Pin provider/version

Standard JPA XML is relatively portable, yet provider extensions, naming strategies, and SQL dialect behaviors can change across releases. Pin versions and verify upgrades with integration tests.

### 39.4. Review generated SQL

An XML change can alter join cardinality, fetch behavior, or column types. Alongside unit tests, inspect generated SQL and execution plans for critical queries.

---

## 40. Performance: XML Is Not Inherently Faster or Slower Than Annotations

Both annotations and XML compile into the effective metadata model at `EntityManagerFactory` startup. Once runtime SQL is generated from effective metadata, **the original declaration syntax is generally not the primary performance factor**.

### 40.1. XML changes that can alter performance

- Switching EAGER/LAZY fetch.
- Changing join columns or relationship cardinality.
- Changing index/schema dependencies.
- Adding association mappings.
- Enabling unintended cascades.
- Changing enum converters or type mappings.
- Changing named queries or inheritance strategies.

### 40.2. Do not judge by file size

A 20 KB `orm.xml` does not automatically slow down an application; an EAGER to-many mapping inside it might be the real culprit.

### 40.3. Metadata bootstrap cost

Very large numbers of mapping files or entities can affect EMF startup time. However, production hot-path performance usually depends far more on SQL, database indexes, fetch plans, and caching.

### 40.4. SQL logging at the right level

Enabling SQL logging and bind parameter debugging is useful in dev/test; in production, control log volume, sensitive data exposure, and overhead.

---

## 41. Troubleshooting: XML Is Ignored, SQL Still Uses Old Names

Symptom:

```text
XML: <table name="catalog_product"/>
SQL log: SELECT ... FROM product ...
```

Possible causes:

1. Mapping file was not packaged.
2. Active persistence unit does not reference that file.
3. Namespace mismatch or provider did not load the file.
4. Entity class name in XML is wrong.
5. Multiple EMFs exist and the repository uses a different factory.
6. XML override is declared under the wrong element scope.
7. Another mapping XML has a conflicting declaration.
8. App is running an older/unredeployed artifact.
9. The SQL log belongs to a different entity or query than assumed.

### 41.1. Investigate from runtime first

Verify which artifact version the service is running, which EMF was constructed, whether the mapping file is on the classpath, and which query produced the SQL log.

### 41.2. Stop repeatedly editing annotations while XML override is active

Changing `@Table(name="...")` without updating XML may not change the SQL at all; identify the effective mapping source first.

### 41.3. Use a minimal test

Persist/fetch one entity and inspect the SQL physical table/columns. Isolate metadata behavior from large business logic.

### 41.4. Do not enable schema auto-create to mask errors

If SQL fails with table not found, auto-creating tables in dev can make tests "green" while the production migration is still missing. Fix the migration and mapping source properly.

---

## 42. Troubleshooting: EntityManagerFactory Fails on Startup

Common errors:

| Error | Possible Cause | Resolution |
|---|---|---|
| Mapping file not found | Wrong resource path/packaging | Verify artifact and `mapping-file` |
| XML schema parsing error | Wrong namespace/version/element order | Validate against matching XSD version |
| Unknown managed class | Wrong package in XML `class` attribute | Update FQCN and classpath |
| Unknown persistent attribute | `<basic name>`/`mapped-by` doesn't match Java member | Check access type and attribute name |
| No identifier specified | XML-complete missing ID | Declare `<id>`/`<embedded-id>` properly |
| Duplicate entity mapping | Same class declared in multiple files | Pick one authoritative declaration |
| Missing converter class | XML converter class absent at runtime | Check dependencies/registration |
| Relationship mismatch | Wrong owning side/join column/mapped-by | Verify ownership and FK |
| Unsupported XML element | Copied newer schema onto older provider | Align spec and provider versions |
| Wrong persistence unit | App initializes a different unit | Fix EMF/repository bindings |

### 42.1. Passing XML parsing is not enough

A syntactically valid file can still map to the wrong target entity or produce wrong SQL joins; test real persistence operations.

### 42.2. Entity class renamed without updating XML

Refactoring Java packages does not update XML FQCN strings in every IDE. Add integration startup tests to catch mismatches.

### 42.3. Do not catch EMF startup errors and continue running

If core entity mappings are invalid, the application cannot guarantee accurate data access. Startup should fail clearly rather than limping along partially broken.

---

## 43. Troubleshooting: Data Written to Wrong Column or Null

Symptoms:

- `Product.name` becomes null after load.
- A column is omitted from INSERT.
- UPDATE writes to the wrong column.
- Legacy data reads back incorrectly.
- Unique constraint violation on an unexpected column.

### 43.1. Check the Java attribute name

`<basic name="name">` must point to the right Java property/field according to the access type.

### 43.2. Check the access type

XML mapping may use PROPERTY while getters/setters differ from actual field state.

### 43.3. Check optional/insertable/updatable

If an XML column is marked non-insertable or non-updatable, JPA may omit that column from write SQL. Do not mistake explicit mapping configuration for a dirty-checking bug.

### 43.4. Check converters

Converters transform values and null representations. If XML `metadata-complete` drops an earlier `@Convert`, data may be read or written differently.

### 43.5. Check physical schema and triggers

Database triggers/defaults may modify a row after INSERT; XML mapping will not automatically reflect generated values back into entity state unless provider/mapping sync is configured.

---

## 44. XML and Provider Naming Strategies

JPA mapping XML allows explicit table/column names. Yet providers also apply implicit and physical naming strategies.

### 44.1. Explicit vs implicit

If XML only writes:

```xml
<basic name="createdAt"/>
```

the provider derives the column name using defaults/naming strategies. If you write:

```xml
<column name="created_at"/>
```

you specify an explicit name at the mapping layer.

### 44.2. Physical naming strategies may still transform identifiers

In some providers, a physical naming strategy can transform even explicit logical names according to its rules. Never assume an XML name is the exact SQL identifier across every provider/configuration without checking generated SQL.

### 44.3. Identifier quoting

Database reserved words, casing, and quoting can make `Product`/`product`/`"Product"` behave differently. XML mappings must match dialect and quoting policies; avoid reserved words as column names wherever possible.

### 44.4. Do not fix case-sensitivity bugs by guessing

Inspect the generated SQL and the real catalog/schema in the DB. Different dialects handle identifier case folding differently.

---

## 45. XML and Inheritance Strategies

JPA supports inheritance mappings such as `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`. XML can define the appropriate inheritance metadata.

### 45.1. Why is this a major change?

Changing an inheritance strategy alters table counts, joins, discriminator columns, and SQL across the entire class hierarchy.

### 45.2. Do not change strategies just to fix a column name

A legacy column override does not require switching the inheritance model to XML-complete or altering the inheritance strategy.

### 45.3. Hierarchy mappings must remain consistent

Base classes, subclasses, discriminators, ID mappings, and associations must align. When XML-complete is enabled on a hierarchy, metadata living solely in a superclass's annotations may no longer apply as expected.

### 45.4. Requires migrations and integration tests

Switching from `SINGLE_TABLE` to `JOINED` requires migrating data/keys and testing polymorphic JPQL, CRUD, cascades, fetching, and optimistic locking.

---

## 46. XML and @MappedSuperclass

A base class:

```java
public abstract class AuditedEntity {

    protected Instant createdAt;

    protected Instant updatedAt;
}
```

In a full XML metadata strategy, you must declare the mapped superclass and its persistent fields using appropriate JPA XML metadata, rather than declaring only concrete entities.

### 46.1. Why does this matter?

If superclass mapping is missing, inherited attributes may not be persisted or may be mapped incorrectly.

### 46.2. Attribute overrides in subclasses

A subclass can override inherited column names via mapping rules. Use the exact Java attribute name and avoid breaking inheritance mapping.

### 46.3. @Transient differs from mapped superclass

An abstract Java superclass with fields is not automatically treated as a JPA mapped superclass when `metadata-complete` suppresses annotations. Specify the mapping classification explicitly.

---

## 47. XML, Validation, and Lifecycle: What Is Controlled by Which Source?

A `Product` has:

```java
@NotBlank
private String name;
```

this is a Jakarta Validation constraint, not JPA mapping metadata equivalent to `@Column`.

### 47.1. XML mapping-complete mainly governs JPA metadata

Do not infer that enabling JPA `metadata-complete` automatically disables annotations from every other framework such as Bean Validation, Jackson, or Spring Security. Those libraries perform their own introspection.

### 47.2. JPA lifecycle validation has separate settings

`persistence.xml` has `validation-mode` and validation group properties, which configure **JPA–Bean Validation integration**, separate from `orm.xml` column/table mappings.

### 47.3. @PrePersist/@PreUpdate from annotations can be affected by XML metadata overrides

Entity lifecycle callbacks are part of JPA metadata; when switching to XML-complete, verify whether listeners/callbacks remain registered. Do not let audit timestamps silently vanish.

### 47.4. Database constraints remain independent

`NOT NULL`, `UNIQUE`, `CHECK`, and foreign keys are enforced by the database. XML does not replace constraint enforcement for JDBC, native SQL, or bulk writers.

---

## 48. Step-by-Step Migration from Annotations to XML

Do not migrate a large system to XML-complete in a single unverified commit.

### 48.1. Phase 1 — Inventory metadata

Catalog existing entity annotations:

- Entity name/table/schema.
- IDs, generators, versions.
- Basic columns/converters/enums.
- Embedded objects.
- Associations, cascades, orphan removal.
- Inheritance, listeners.
- Named queries.
- Vendor-specific mapping extensions.

### 48.2. Phase 2 — Choose a pilot entity

For example, `Product` with few associations and clear tests.

### 48.3. Phase 3 — Partial override first

Override one column in `orm.xml` while keeping other annotations. Verify generated SQL and DB outcome.

### 48.4. Phase 4 — Full XML only if truly needed

Enable `metadata-complete="true"` for the pilot entity and transfer all needed mappings into XML. Test versions, IDs, associations, and callbacks.

### 48.5. Phase 5 — Split modules and ownership

If XML becomes the primary source, place files in a persistence adapter module and define contribution rules.

### 48.6. Phase 6 — Protect with integration tests

Verify EMF bootstrap, CRUD, associations, optimistic locking, generated IDs, and schema migration compatibility.

### 48.7. Phase 7 — Roll out via planned releases

Ensure rollback and backward compatibility with the current database schema.

### 48.8. Do not strip annotations until XML is complete

Deleting batches of annotations while relying on XML defaults can silently change mappings without any compilation errors.

---

## 49. Migrating from XML to Annotations

The reverse direction is also common when modernizing systems.

### 49.1. Read effective XML mappings

Do not copy blindly, because XML may hold overrides for IDs, columns, inheritance, query names, and listeners.

### 49.2. Migrate incrementally to annotations

Pick one entity, annotate mappings completely, and remove the corresponding XML declaration under controlled verification.

### 49.3. Avoid prolonged periods of duplicate authoritative metadata

Keeping both XML and annotations with conflicting values leads reviewers to think new annotations are active while XML still overrides them.

### 49.4. Test equivalent generated SQL

The goal is preserving identical table, column, and relationship semantics; changing the metadata source does not mean changing the schema.

### 49.5. Clean up obsolete resources

Once XML is no longer used, intentionally remove `mapping-file` entries and resource files so no "zombie configuration" misleads future engineers.

---

## 50. Governing Configuration with an Ownership Table

A team can maintain a table like:

| Configuration | Owner | File / Source | Change Rule |
|---|---|---|---|
| Product table/column | Persistence team | `catalog-mapping.xml` | PR + SQL integration test |
| Product business constraints | Domain team | Java domain/validation | Unit tests + DB constraints |
| Persistence unit list | Platform/persistence | `persistence.xml` or EMF config | Startup test |
| JDBC credentials | Infrastructure | Secret store | Never commit to repo |
| Hibernate version/dialect | Platform team | Build + runtime config | Upgrade compatibility test |
| Schema migration | DB/app team | Versioned migrations | Review + deploy plan |
| Production DB schema state | Database operations | Actual DB + migration history | Audited changes |
| Connection pool | Platform | Environment settings | Load test |
| Mapping regression | CI | Integration tests | Blocking checks |

### 50.1. It does not have to be a literal standalone file

This is a process pattern that can live in an engineering handbook or ADR. What matters is that every developer knows where edits belong.

### 50.2. Document override reasons near the declaration

When XML acts as an exception, comments or mapping tests can explain why annotations were not edited directly.

### 50.3. Delete dead configuration

If an XML mapping file is no longer loaded yet remains in the repository, future maintainers will edit the wrong place. Use integration tests and reviews to remove dead configuration.

### 50.4. Run checks against the deployable artifact

Do not test only against loose class directories that differ from the actual fat JAR; resource packaging is part of correctness.

---

## 51. Practical Scenarios and How to Handle Them

### 51.1. Legacy database uses cryptic column names

**Problem:** Java entity uses `customerName` while DB column is `C_NM`.

**Approach:** Partial XML override `<basic name="customerName"><column name="C_NM"/></basic>`; add persist/load test; no migration needed if the legacy schema stays unchanged.

### 51.2. Different dev/prod schemas

**Problem:** Dev schema is `catalog_dev`, prod schema is `catalog`.

**Approach:** Configure schema routing/defaults at the datasource or provider level if appropriate; avoid maintaining two divergent XML mapping files without tests. Never swap `orm.xml` per request.

### 51.3. Refactoring a Java field

**Problem:** Rename `name` to `displayName` on the entity.

**Approach:** Update the XML `name` attribute, JPQL, Criteria usages, and tests. If the physical column does not change, a migration is not strictly required.

### 51.4. Full XML drops @Version

**Problem:** After switching to `metadata-complete=true`, optimistic locking stops working.

**Approach:** Declare `<version name="version">` properly in XML, verify DB `row_version`, and add concurrency integration tests.

### 51.5. Many-to-one association changes FK

**Problem:** DB moves `customer_id` to `buyer_id`.

**Approach:** Migrate FK/data/indexes + XML `<join-column name="buyer_id"/>` + tests across multiple entities. Do not just change annotations.

### 51.6. Spring Boot does not load orm.xml

**Problem:** File looks correct yet SQL still uses annotation names.

**Approach:** Check the active factory bean, mapping resources, classpath, startup logs, and SQL. Never assume `persistence.xml` is automatically read by Boot in all setups.

### 51.7. XML error happens only in production

**Problem:** Works locally, production throws file not found.

**Approach:** Compare deployed artifacts, classpaths, and build profiles rather than only comparing source trees.

### 51.8. Editing @Column has no runtime effect

**Problem:** Developer updates annotation yet SQL remains unchanged.

**Approach:** Check active XML overrides and whether `metadata-complete` is set.

### 51.9. Query runs yet returns wrong data

**Problem:** A join column mapping points to the wrong ID.

**Approach:** Check owning side, referenced column, schema FK, generated SQL, and test with multiple data records.

### 51.10. EntityManagerFactory starts up yet indexes are missing

**Problem:** Queries run slowly despite accurate mappings.

**Approach:** XML does not automatically optimize DB indexes; handle index migrations and query execution plans with dedicated workload tests.

---

## 52. Common Anti-Patterns

### 52.1. Editing XML expecting the database to rename tables automatically

Mapping files are not schema migrations.

### 52.2. Editing @Column while an XML override remains active

Annotation edits may have no effect.

### 52.3. Using metadata-complete just to rename one column

May drop IDs, versions, associations, and listeners from annotations.

### 52.4. Putting SQL column name in XML name instead of Java property

`<basic name="display_name">` is wrong if the Java field is `name`.

### 52.5. Putting FK name in mapped-by

`mapped-by="customer_id"` is wrong if the Java owning property is `customer`.

### 52.6. Enabling global xml-mapping-metadata-complete without an inventory

Can leave numerous entities missing mappings.

### 52.7. Relying on multiple XML files overriding each other in arbitrary order

Conflicting declarations can cause failures or non-portable behavior.

### 52.8. Placing mapping files outside the classpath

File exists locally but is missing from the artifact.

### 52.9. Hard-coding absolute Windows/Linux paths in mapping-file

Not portable across JAR/container deployments.

### 52.10. Mixing legacy javax namespaces with a modern Jakarta stack

Can fail parser/provider validation or select the wrong XML version.

### 52.11. Bumping XML version without checking provider support

Unsupported tags/schema versions can break EMF startup.

### 52.12. Creating multiple EMFs without knowing which factory repositories use

Mapping changes end up applied to an unused factory.

### 52.13. Putting production passwords into persistence.xml

Risks exposing secrets.

### 52.14. Trying to change mappings via provider-unrecognized environment variables

There is no arbitrary standard JPA property like `product.table` to rename tables.

### 52.15. Using Hibernate auto-update as production migration

Leads to schema drift and hard-to-control deployments.

### 52.16. Skipping tests when XML changes a join column

A trivial query might not expose an incorrect FK.

### 52.17. Assuming @Cacheable or caches auto-invalidate when mappings change

Caches and EMF are built from boot-time metadata; updating files requires restart/redeploy/invalidation.

### 52.18. Reusing an open persistence context after config edits expecting new metadata

Mappings do not update dynamically inside an open `EntityManager`.

### 52.19. Accidentally dropping @Version during full XML conversion

Can cause lost updates.

### 52.20. Forgetting the ID generator when converting to XML

New entities can fail INSERT or ID generation.

### 52.21. Mixing field and property access inconsistently

Entity state may be mapped differently from expectations.

### 52.22. Treating JPA cascade like database ON DELETE CASCADE

They are two independent mechanisms.

### 52.23. Enabling cascade remove on a shared reference entity

Can delete unexpected rows.

### 52.24. Thinking JOIN FETCH is a relationship lock

Fetch plans are not row-locking strategies.

### 52.25. Mapping @Embedded twice without overriding columns

Can trigger duplicate column mappings.

### 52.26. Forgetting to update named queries after field refactoring

JPQL uses Java attribute names.

### 52.27. Enabling XML-complete and assuming Bean Validation annotations also turn off

JPA `metadata-complete` is not a master switch for all annotation frameworks.

### 52.28. Testing only em.find in the same EntityManager right after persist

L1 identity caching can mask SQL reload bugs.

### 52.29. Relying only on H2 to certify production SQL dialect correctness

Different DBs differ in identifiers, sequences, and joins.

### 52.30. Ignoring SQL logs and provider startup errors

Mapping bugs may surface only when runtime SQL runs.

### 52.31. Hard-coding dev schema names in mappings deployed to production

Can access the wrong namespace.

### 52.32. Changing a converter without migrating existing rows

The new converter may fail to read old data.

### 52.33. Changing nullable mapping without adding DB NOT NULL

External SQL can still insert nulls.

### 52.34. Using XML overrides to bypass authorization/tenant filters

Mappings do not authenticate users or block cross-tenant access.

### 52.35. Editing mappings directly on servers without committing to Git

Hard to reproduce and roll back.

### 52.36. Lacking ownership between annotations, XML, and migrations

Changes end up applied to an inactive layer.

### 52.37. Forgetting provider-specific extensions when migrating to XML

Portable JPA XML may not capture every vendor-specific feature.

### 52.38. Leaving dead orm.xml files in the repository

Developers keep editing an unloaded file.

---

## 53. Practice Exercises with Hints

### Exercise 1 — Distinguish the two XML files

How do `persistence.xml` and `orm.xml` differ?

**Hint:** Persistence unit/bootstrap vs mapping metadata.

### Exercise 2 — Create a persistence unit

Write `persistence.xml` declaring `catalogPU` and `mapping-file=META-INF/catalog-mapping.xml`.

**Hint:** Use the matching Jakarta namespace, `persistence-unit name`, and place `mapping-file` before `class` per XML structure.

### Exercise 3 — Where is the mapping file?

Why can `src/main/resources/META-INF/catalog-mapping.xml` exist yet startup reports file not found?

**Hint:** Inspect artifact/classpath resource packaging.

### Exercise 4 — Override table

Java has `@Table(name="product")`, while the legacy DB uses `catalog_item`.

**Hint:**

```xml
<entity class="com.example.catalog.domain.Product">
    <table name="catalog_item"/>
</entity>
```

### Exercise 5 — Override column

Java attribute `name`, DB column `display_name`.

**Hint:**

```xml
<basic name="name">
    <column name="display_name"/>
</basic>
```

### Exercise 6 — Java name or DB name?

Is `<basic name="display_name">` correct if the class only has field `name`?

**Answer:** No. `name` is the Java persistent member name.

### Exercise 7 — Partial override

If you only want to change the table name, is XML-complete mandatory?

**Answer:** No. You can override only the relevant portion.

### Exercise 8 — metadata-complete

What happens if XML-complete forgets to declare `<id>`?

**Hint:** The entity mapping may become invalid and EMF startup may fail.

### Exercise 9 — Missing @Version

Java has `@Version`, while XML-complete omits `version`.

**Hint:** Declare `<version name="version">` and test optimistic concurrency.

### Exercise 10 — Global complete

Should you enable `<xml-mapping-metadata-complete/>` for the whole persistence unit just to fix one relation?

**Hint:** No; its scope is broad and risky.

### Exercise 11 — Field vs property

If XML sets `access="PROPERTY"`, what does `<basic name="name">` reference?

**Answer:** JavaBean property `name`, typically via `getName`/`setName`.

### Exercise 12 — Generated @Id

What does a `SEQUENCE` mapping require besides `<generated-value>`?

**Hint:** An appropriate sequence generator declaration and database sequence/schema migration.

### Exercise 13 — Changing generators

Is editing XML alone enough when switching from IDENTITY to SEQUENCE?

**Hint:** No. Check DB support, sequence existence, allocation, migration, and provider behavior.

### Exercise 14 — ManyToOne FK

`Order.customer` mapped to `customer_id`.

**Hint:** Use `<many-to-one name="customer">` and `<join-column name="customer_id"/>`.

### Exercise 15 — mapped-by

`Order.lines` is the inverse side of `OrderLine.order`.

**Hint:** `mapped-by="order"`, not `mapped-by="order_id"`.

### Exercise 16 — Bidirectional ownership

Adding a `Line` only to `Order.lines` while forgetting to set `Line.order`.

**Hint:** XML mapping does not automatically sync the owning side; use domain helper methods.

### Exercise 17 — Embedded Address

`Customer` has `billingAddress` and `shippingAddress` of the same type.

**Hint:** Override `street`/`city` columns to prevent collisions.

### Exercise 18 — Named JPQL

If the Java property is `active` and the table column is `is_active`, what does JPQL use?

**Answer:** `p.active`.

### Exercise 19 — XML namespace

XML copied from an old `javax` JPA project onto a modern Jakarta provider throws a schema parsing error.

**Hint:** Use the namespace/version matching the API/provider.

### Exercise 20 — L2 and metadata

Does editing XML at runtime change the table mapping of an already open `EntityManager`?

**Answer:** No; mappings are resolved when the EMF is built.

### Exercise 21 — Source of truth

Annotations and XML declare different table names.

**Hint:** Check whether XML is loaded and understand override semantics, then designate one authoritative source.

### Exercise 22 — Two mapping files declaring the same class

Files A and B both declare `Product`'s table name.

**Hint:** Do not rely on `mapping-file` ordering as an override chain; remove conflicting declarations.

### Exercise 23 — Schema drift

XML changed the column to `display_name`, while the DB only has `product_name`.

**Hint:** Requires DB migration and integration tests.

### Exercise 24 — Rolling deployment

Old app uses `product_name`, new app uses `display_name`.

**Hint:** Consider an expand-and-contract migration to provide a compatibility window.

### Exercise 25 — Runtime secrets

Should passwords be committed into `persistence.xml`?

**Answer:** No; use a secret store or runtime injection.

### Exercise 26 — Runtime properties

What can `Persistence.createEntityManagerFactory("catalogPU", properties)` be used for?

**Hint:** Bootstrap property overrides, not arbitrarily altering every table mapping.

### Exercise 27 — Spring Boot

`persistence.xml` exists, yet the service actually uses a different auto-configured EMF.

**Hint:** Identify active EMF/repository bindings and loaded mapping resources.

### Exercise 28 — Metamodel

How do you check whether `Product` is recognized as an entity?

**Hint:** `em.getMetamodel().entity(Product.class)`.

### Exercise 29 — Physical columns

Does JPA `Metamodel` offer a portable `getColumnName()` API for every attribute?

**Answer:** No; use SQL logging, provider metadata, or DB introspection to verify.

### Exercise 30 — L1 masking test bugs

A test persists then calls `find` in the same EM and asserts fields match.

**Hint:** It may only read from L1 cache; clear or use a fresh context and inspect SQL/DB.

### Exercise 31 — Relationship integration

How do you verify an XML-mapped FK is right?

**Hint:** Persist parent/child, commit, query FK in DB, and reload the relationship in a new EM.

### Exercise 32 — Unique constraints

Does specifying the exact column name in mapping XML prevent duplicate SKUs?

**Hint:** Requires a DB `UNIQUE` constraint and concurrency handling.

### Exercise 33 — Nullable

Does changing XML `nullable="false"` immediately make the production column `NOT NULL`?

**Answer:** Not without a corresponding migration/schema change.

### Exercise 34 — Converter

Changing how a converter writes an enum from a full name to a short code.

**Hint:** Migrate existing values and ensure backward compatibility.

### Exercise 35 — Multi-node cache

Two nodes share the same EMF metadata version while one node runs an older artifact.

**Hint:** Use versioned deployments, consistency tests, and rollback plans; never assume all JVMs update together when a file changes.

### Exercise 36 — Tenant schema

Should `orm.xml` be swapped per tenant request?

**Hint:** No; use multi-tenancy routing strategies or provider mechanisms.

### Exercise 37 — Hibernate validate

Is `hibernate.hbm2ddl.auto=validate` a standard `jakarta.persistence.schema-generation.database.action` value?

**Answer:** No. It is a provider-specific setting.

### Exercise 38 — Metadata-complete and callbacks

After switching to full XML, an annotated audit listener stops working as expected.

**Hint:** Review JPA lifecycle metadata overrides, declare the listener/callback properly in XML, and test.

### Exercise 39 — SQL performance

XML switches a relation to EAGER and a list endpoint slows down.

**Hint:** Inspect fetch plans, N+1 queries, and row multiplication rather than concluding "XML is slow."

### Exercise 40 — Managing ownership

The Java team edits annotations, the DB team edits `orm.xml`, and migrations are left outdated.

**Hint:** Establish one authoritative mapping source, a PR checklist covering mapping + schema, and integration tests.

---

## 54. XML Mapping Change Checklist

Before merging an `orm.xml` change:

- [ ] Identified the specific `menuLevel2`/use case requiring an override instead of editing annotations.
- [ ] Distinguished `persistence.xml` from mapping XML.
- [ ] Confirmed the mapping resource resides on the actual artifact classpath.
- [ ] Verified `mapping-file` path is accurate with no unintended duplicates.
- [ ] Identified the persistence unit and EMF actually used by the service.
- [ ] Verified XML namespace/version matches the JPA provider.
- [ ] Validated schema/XSD elements are structurally valid.
- [ ] Confirmed Java fully qualified class names are still accurate.
- [ ] Verified `name` in `<basic>`/`<id>`/`mapped-by` is the proper Java member name.
- [ ] Explicitly chose `FIELD` vs `PROPERTY` access.
- [ ] Confirmed partial XML overrides only touch intended elements.
- [ ] If `metadata-complete`, described every required ID, version, association, converter, and callback.
- [ ] If globally complete, checked the entire persistence unit.
- [ ] Verified no conflicting mapping declarations exist across files.
- [ ] Confirmed table/column/schema/catalog naming matches the database.
- [ ] Verified `generated-value` strategy matches DB and migrations.
- [ ] Clearly understood FK, association ownership, and cascade rules.
- [ ] Verified embedded attribute overrides do not collide.
- [ ] Confirmed named JPQL queries still use Java property names.
- [ ] Documented provider extensions and pinned versions.
- [ ] Verified XML is not used for secrets or authorization logic.
- [ ] Paired physical DB mapping changes with versioned migrations.
- [ ] Evaluated rolling deployment compatibility.
- [ ] Confirmed schema auto-update is not used as production migration.
- [ ] Verified integration tests bootstrap the EMF cleanly.
- [ ] Tested INSERT/UPDATE/SELECT against a real schema, re-reading in a fresh context.
- [ ] Tested relationships, ID generation, and version conflicts if affected.
- [ ] Reviewed generated SQL, indexes, and hot queries.
- [ ] Verified multi-tenant schema/connection routing and cache scope.
- [ ] Assigned owners/reviewers for both XML and migrations.
- [ ] Prepared a deployment rollback or forward-fix plan.

## 55. Quick Reference Table

| Need | Mechanism or File |
|---|---|
| Define persistence unit | `META-INF/persistence.xml` |
| Define entity mappings in XML | `META-INF/orm.xml` or custom mapping resource |
| Reference a mapping file | `<mapping-file>resource-path</mapping-file>` |
| Select JPA provider | `<provider>...` or bootstrap/framework config |
| Register entity class | `<class>...` or entity discovery/XML mapping |
| Set entity table in XML | `<entity><table name="..."/></entity>` |
| Set basic column in XML | `<basic name="x"><column name="..."/></basic>` |
| Set ID in XML | `<id name="id"/>` |
| Generated ID | `<generated-value>` and matching generator metadata |
| Version field | `<version name="version">` |
| Many-to-one FK | `<many-to-one>` + `<join-column>` |
| One-to-many inverse side | `<one-to-many mapped-by="...">` |
| Embedded mapping | `<embedded>` + `<attribute-override>` |
| XML named query | `<named-query>` |
| Entity callbacks/listeners | XML `<entity-listeners>` or Java annotations |
| Partially override annotations | XML declarations for specific metadata |
| Full entity mapping | `metadata-complete="true"` |
| Full persistence unit mapping | `<xml-mapping-metadata-complete/>` |
| Shared defaults | `<persistence-unit-defaults>` |
| Field mapping | `access="FIELD"` |
| Property mapping | `access="PROPERTY"` |
| Runtime override properties | `Persistence.createEntityManagerFactory(name, map)` |
| DB connection | DataSource/JDBC properties/runtime secrets |
| Alter physical tables/columns | Versioned DB migration |
| Change XML while app runs | Usually requires rebuild/redeploy/EMF rebootstrap |
| Verify Java attributes | `em.getMetamodel()` |
| Verify SQL tables/columns | SQL logging/provider metadata/DB queries |
| Hibernate schema validation | Provider-specific `hibernate.hbm2ddl.auto=validate` |
| JPA schema generation action | `jakarta.persistence.schema-generation.database.action` |
| Prevent duplicate SKUs | Database `UNIQUE` constraint |
| Prevent lost updates | `@Version`/XML `<version>` + concurrency strategy |
| Multi-tenancy | Provider/architecture strategy, not swapping XML per request |

## 56. Summary

Key principles to remember:

1. **`persistence.xml` and `orm.xml` serve different responsibilities**: the first defines the persistence unit, while the second defines or overrides mapping metadata.
2. **XML can override mapping annotations** for properly declared metadata, subject to `metadata-complete` and persistence unit rules.
3. **Partial overrides are generally safer than full XML mapping** when only changing tables or columns on a legacy entity.
4. **`metadata-complete="true"` changes the metadata source**; omitting IDs, versions, listeners, or relationships in XML can silently drop behavior from source annotations.
5. **`<xml-mapping-metadata-complete/>` has broad scope** and should never be enabled just to handle a single field.
6. **XML attribute names are Java persistent member names**, whereas `<column name="...">` and `<table name="...">` are database identifiers.
7. **Association mappings require correct owning side, join columns, and `mapped-by`**; XML does not automatically keep both sides of object relationships in sync.
8. **XML mapping resources must be packaged and loaded into the active `EntityManagerFactory`**, not merely exist in the source tree.
9. **There is no universal precedence rule across every configuration layer**. Annotation/XML mappings, persistence properties, framework config, and DB schemas belong to distinct layers.
10. **Connection URLs, secrets, and pool configurations belong in runtime environment/secret management**, never embedded in mapping XML sources.
11. **Changing XML does not automatically migrate production schemas**. Database migrations must be versioned, reviewed, and backed by compatibility and rollback plans.
12. **Do not swap mapping XML per request**; an `EntityManagerFactory` manages an effective metadata model fixed at bootstrap.
13. **Verify effective mappings with startup tests, Metamodel, and SQL/database integration tests**; clean Java compilation does not prove XML correctness.
14. **Designating one authoritative source per metadata category** prevents drift across annotations, XML, runtime settings, and migrations.
15. **Provider-, dialect-, and version-specific behavior must be verified**, especially regarding schemas, ID generators, fetch plans, caches, and query naming.

**Conclusion:** Overriding mappings with XML in JPA is a valuable tool when separating mappings from Java source code or integrating with legacy schemas. Success comes not from simply adding an `orm.xml`, but from **governing the effective configuration sources**: knowing which files are loaded, which metadata is overridden, which transactions and data sources are active, and how the real database schema is structured. When applying scoped XML overrides, keeping secrets where they belong, using versioned migrations, and verifying with integration tests, your application maintains consistency among the domain model, JPA metadata, and relational database without producing tangled, unmaintainable configurations.
