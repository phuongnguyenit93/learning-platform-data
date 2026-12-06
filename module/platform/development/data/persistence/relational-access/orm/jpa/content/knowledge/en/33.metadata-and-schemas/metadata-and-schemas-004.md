# Choosing Annotations or orm.xml in JPA

**Jakarta Persistence (JPA)** requires **mapping metadata** to know which table a Java class corresponds to, which attribute is the primary key, how columns are read/written, which foreign keys represent relationships between entities, and how ID generation or versioning works.

There are two standard ways to declare most of that metadata:

- **Annotations** directly on the Java class/field/getter, such as `@Entity`, `@Table`, `@Id`, `@Column`, `@ManyToOne`, `@JoinColumn`, and `@Version`.
- **XML mapping**, usually in **`META-INF/orm.xml`**, with elements such as `<entity>`, `<table>`, `<id>`, `<basic>`, `<many-to-one>`, and `<version>`.

These are not two different ORM engines. Both supply metadata to the **same JPA provider** and the same `EntityManager`, persistence context, JPQL, Criteria API, and transaction mechanisms. Applications can also **combine annotations with XML** when there is a clear reason.

> **Selection principle:** For most applications that own the source code of their entities and have relatively stable mappings, **annotations are the easiest starting point to read, refactor, and test**. Choose **`orm.xml`** when you need to map classes that are inconvenient to modify, separate mappings from source code, manage metadata centrally, or override specific annotation declarations. Use **hybrid** intentionally when most mappings live in Java but a subset must be overridden in XML.

At the same time, distinguish three types of configuration:

1. **`persistence.xml`**: defines the persistence unit and how JPA bootstraps, and may list mapping files.
2. **`orm.xml`**: describes mapping metadata for entities/mapped superclasses/embeddables and certain defaults/listeners.
3. **SQL schema/migration**: defines the actual tables, columns, foreign keys, indexes, and constraints in the database. JPA mapping **is not automatically a safe migration**.

This lesson sits in the **Metadata and Schemas** chapter of module **Data Persistence Relational Access ORM JPA**. It covers annotation/XML comparison, equivalent mapping examples, XML-only entities, override rules and `metadata-complete`, relationship ownership, naming/schemas, inheritance, lifecycle listeners, differences between metadata and DDL, migrations, testing, common pitfalls, and exercises.

---

## 1. What is JPA metadata used for?

Suppose we have a Java class:

```java
public class Product {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private Category category;
    private Long version;
}
```

Looking at the Java class alone, the provider does not yet know for sure:

- Is `Product` an entity or just a plain POJO?
- Will the table be `products`, `PRODUCT`, or another name?
- Is `id` the primary key or just a regular field?
- Must `sku` be unique/not-null?
- What precision and scale does `price` use?
- Is `category` a `@ManyToOne` relationship or a value object?
- Is the foreign key column named `category_id` or something else?
- Is `version` an optimistic locking field?
- Does the provider read/write fields directly or via getters?
- Where is the entity scanned from and which persistence unit does it belong to?

Metadata answers these mapping questions so the JPA provider can build internal mappings.

### 1.1. From Java to database

```text
                    Java domain classes
                    Product, Category
                           |
                  Mapping metadata
             +-------------+-------------+
             |                           |
         Annotations                   orm.xml
             |                           |
             +-------------+-------------+
                           |
                           v
                     JPA provider
                 (Hibernate/EclipseLink/...)
                           |
                 Runtime entity mapping
                           |
              EntityManager / JPQL / SQL
                           |
                           v
                    Database schema
                 (products, categories)
```

**How metadata is declared does not alter application responsibilities:** you still must manage transactions, entity lifecycles, concurrency, validation, migrations, and database constraints.

### 1.2. Annotations are not a SQL schema

Example:

```java
@Column(name = "sku", nullable = false, length = 50)
private String sku;
```

This is JPA metadata. It can be used during schema generation, yet **it does not mean the production database already has the matching column and constraints**.

If the database is managed via migrations, an annotation change still requires an appropriate SQL migration.

### 1.3. orm.xml is not persistence.xml

The two files have distinct responsibilities:

```text
src/main/resources/
└── META-INF/
    ├── persistence.xml   # Bootstrap persistence unit
    └── orm.xml           # Entity mapping metadata
```

`persistence.xml` can use `<mapping-file>` pointing to `META-INF/orm.xml`. Conversely, `orm.xml` does not replace configuring connections, datasources, or transaction strategies.

## 2. Common mapping annotations

| Group | Annotations | Role |
| --- | --- | --- |
| Entity | `@Entity`, `@Table` | Define entity and table |
| Identity | `@Id`, `@EmbeddedId`, `@IdClass` | Define primary key |
| ID generation | `@GeneratedValue`, `@SequenceGenerator`, `@TableGenerator` | Generate ID by strategy |
| Scalar | `@Basic`, `@Column`, `@Enumerated`, `@Lob` | Map single attributes |
| Versioning | `@Version` | Control optimistic version |
| Relationship | `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany` | Map relationships |
| Join | `@JoinColumn`, `@JoinTable` | FK and join table |
| Embedded | `@Embeddable`, `@Embedded`, `@AttributeOverride` | Value objects |
| Inheritance | `@Inheritance`, `@DiscriminatorColumn` | Entity hierarchy |
| Mapping base | `@MappedSuperclass` | Share metadata for subclasses |
| Callbacks | `@EntityListeners`, `@PrePersist`, `@PreUpdate` | Lifecycle events |
| Index/constraint hints | `@Index`, `@UniqueConstraint` | Info used for schema generation |
| Cache | `@Cacheable` | Shared cache eligibility |

Annotations are normally placed **near the Java member they describe**, letting readers see the field and corresponding column in the same file.

### 2.1. Not every annotation is JPA mapping

An entity class may also contain:

```java
@NotBlank
@Size(max = 50)
private String sku;
```

Those annotations belong to **Jakarta Bean Validation**, serving a different function from `@Column`. Complete XML metadata in JPA does not automatically disable every Bean Validation rule.

Similarly, Jackson JSON annotations, Lombok, OpenAPI annotations, or Spring annotations are separate metadata layers. Do not lump them all into "JPA mapping annotations."

## 3. Comparison table: annotations and orm.xml

| Criterion | Annotations | `orm.xml` |
| --- | --- | --- |
| Location | Directly in entity source | Separate XML file |
| Readability when viewing Java | Very clear | Must open external metadata |
| Field/class refactoring | Usually well supported by IDEs | Must synchronize names declared in XML |
| XML verbosity | None | More configuration, lengthier syntax |
| Decoupling persistence from domain POJOs | Less | Better if choosing XML-only |
| Without editing source classes | Hard/impossible to add annotations | Can map suitable classes via XML |
| Centralizing persistence-unit defaults | Partially via base classes/config | Can declare certain defaults via XML |
| Overriding specific mappings | Edit source/rebuild | Can scope XML overrides cleanly |
| Misspelled member names | Compiler/IDE partially assists | Often surfaces at bootstrap |
| Portability | Standard JPA annotations are quite portable | Standard JPA XML is also portable if schema/features supported |
| Provider-specific features | Dedicated annotations | Dedicated XML/provider config if supported |
| Multi-environment | Usually same mapping, swap properties | Can package mapping variants if controlled |
| Diff reviewability | Java diff right next to fields | XML diff centralized in one place, separated from code |
| Impact on schema | Metadata is not a migration | Likewise, not a migration |

**There is no universal answer that "XML is always better than annotations" or vice versa.** You must evaluate who owns the source code, how often mappings change, the maintenance team, and deployment requirements.

## 4. Quick decision tree

```text
Do you have permission to edit entity source code?
     |
     +-- Yes
     |    |
     |    +-- Mappings simple/stable?
     |    |       |
     |    |       +-- Yes -> Prefer annotations
     |    |       |
     |    |       +-- No  -> Consider XML/hybrid to manage
     |    |                  overrides and complex metadata
     |    |
     |    +-- Only need to change a few mappings?
     |            |
     |            +-- Yes -> Annotations + targeted XML override
     |
     +-- No
          |
          +-- Does the Java class meet JPA entity requirements?
                 |
                 +-- Yes -> Consider XML-only mapping
                 |
                 +-- No  -> Need an adapter/separate model or
                              modify the class; cannot just
                              "add XML and be done"
```

Questions to ask before choosing:

1. Are domain classes owned by the current team or from another library?
2. Are mappings identical across all deployments?
3. Is the team more comfortable reading Java annotations or XML metadata?
4. Do mappings need to change without editing Java sources?
5. Are there complex entity inheritance hierarchies/overrides/converter lists?
6. How many persistence units and mapping variants exist?
7. Are provider-specific features used that cannot be expressed in standard JPA?
8. Who is responsible for keeping DDL migrations in sync?
9. Are there integration tests for metadata bootstrap and mappings?
10. When a SQL incident occurs, can developers easily trace the effective mapping?

## 5. Sample model to compare both approaches

We build a simple catalog:

```text
Category
  id
  code
  name
       ^
       |
       | Product.category
       | ManyToOne
       |
Product
  id
  sku
  name
  price
  category
  version
```

Assumptions:

- `Category` has an application-assigned primary key.
- `Product` has an application-assigned primary key.
- `Category.code` and `Product.sku` are unique.
- `Product.price` is `BigDecimal`, precision 14, scale 2.
- Product requires a Category.
- Product has a version for optimistic locking.
- The reverse collection `Category.products` is not needed yet in the basic example.

Illustrative PostgreSQL-style DDL:

```sql
CREATE TABLE categories (
    id BIGINT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    category_id BIGINT NOT NULL,
    version BIGINT NOT NULL,

    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id)
        REFERENCES categories(id)
);

CREATE INDEX idx_products_category
    ON products(category_id);
```

The DDL and metadata are aligned to teach mapping; in practice, migrations and dialect verification are required. Version initialization and updates follow the JPA provider's strategy.

## 6. Approach A: mapping entirely with annotations

### 6.1. Category

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @Column(name = "id")
    private Long id;

    @Column(
        name = "code",
        nullable = false,
        unique = true,
        length = 40
    )
    private String code;

    @Column(
        name = "name",
        nullable = false,
        length = 160
    )
    private String name;

    protected Category() {
        // JPA constructor.
    }

    public Category(Long id, String code, String name) {
        this.id = id;
        this.code = code;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
}
```

### 6.2. Product

```java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @Column(name = "id")
    private Long id;

    @Column(
        name = "sku",
        nullable = false,
        unique = true,
        length = 50
    )
    private String sku;

    @Column(
        name = "name",
        nullable = false,
        length = 160
    )
    private String name;

    @Column(
        name = "price",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal price;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(
        name = "category_id",
        nullable = false
    )
    private Category category;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Product() {
    }

    public Product(
            Long id,
            String sku,
            String name,
            BigDecimal price,
            Category category) {

        this.id = id;
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.category = category;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Category getCategory() { return category; }
    public Long getVersion() { return version; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid product price"
            );
        }
        price = newPrice;
    }
}
```

### 6.3. Key annotations

- `@Entity`: registers the class as an entity if managed by the persistence unit.
- `@Table(name="products")`: corresponding table.
- `@Id`: primary key.
- `@Column`: basic column name and metadata.
- `@ManyToOne`: Product-to-Category relationship.
- `@JoinColumn`: foreign key residing in the products table.
- `@Version`: optimistic version checking when updating a managed entity.
- `FetchType.LAZY`: requests lazy loading; proxy/enhancement behavior depends on provider.

### 6.4. Access strategy in the example

`@Id` is placed **on the field**, so under JPA's default access rules, the entity's mapped attributes use **field access** unless appropriately overridden.

```java
@Id
private Long id;
```

The provider accesses mapped fields per field access semantics, needing no public setters solely for persistence. Conversely, if `@Id` is on a getter, the entity typically uses **property access**.

Do not scatter annotations across fields and getters without explicit `@Access`; it easily produces unexpected mappings.

## 7. Using annotations in a persistence unit

A minimal Java SE configuration snippet might be:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="catalogPU"
        transaction-type="RESOURCE_LOCAL">

        <class>com.example.catalog.Category</class>
        <class>com.example.catalog.Product</class>

        <!-- Provider, JDBC/datasource properties, and
             schema management configured separately by runtime. -->

    </persistence-unit>
</persistence>
```

The file above is a minimal example showing **two managed entity classes**. It lacks datasource/properties, so it will not necessarily bootstrap standalone when running an application.

### 7.1. Must classes be listed in persistence.xml?

Not in every environment. Frameworks, classpath scanning, containers, and persistence unit settings can discover entities through their own mechanisms.

However, when wanting a predictable example or using simple Java SE bootstrap, listing classes explicitly avoids relying on scanning assumptions.

### 7.2. Usage code is independent of how metadata is declared

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    Category category =
        em.find(Category.class, 10L);

    Product product = new Product(
        101L,
        "KB-101",
        "Mechanical Keyboard",
        new BigDecimal("120.00"),
        category
    );

    em.persist(product);
    tx.commit();
} finally {
    em.close();
}
```

This example assumes `Category#10` already exists in the database and the persistence unit uses resource-local transactions. In production code, add rollback on failure.

**The exact same Java code using `EntityManager` works with XML-only mapping**, provided the provider receives equivalent metadata.

## 8. Approach B: plain Java classes, mapped with orm.xml

If you want to keep JPA annotations out of the domain model, Java classes can be POJOs:

```java
package com.example.catalog;

public class Category {

    private Long id;
    private String code;
    private String name;

    protected Category() {
    }

    public Category(Long id, String code, String name) {
        this.id = id;
        this.code = code;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
}
```

```java
package com.example.catalog;

import java.math.BigDecimal;

public class Product {

    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private Category category;
    private Long version;

    protected Product() {
    }

    public Product(
            Long id,
            String sku,
            String name,
            BigDecimal price,
            Category category) {

        this.id = id;
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.category = category;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Category getCategory() { return category; }
    public Long getVersion() { return version; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid product price"
            );
        }
        price = newPrice;
    }
}
```

The two classes **have no `@Entity`, `@Id`, or `@Column`**. The JPA provider only manages them as entities when given the corresponding XML metadata.

### 8.1. Not every POJO can be arbitrarily mapped

XML avoids modifying source classes to add JPA annotations, yet the class must still satisfy JPA entity requirements and related bytecode/provider constraints:

- Have a no-arg constructor per JPA rules.
- Class shape must not violate JPA entity constraints, such as finality of the class and persistent methods per specification.
- Mapped fields/properties must have appropriate accessibility.
- Identity and lifecycle semantics must be properly declared.
- Library classes not designed for persistence may require an adapter.

**Never conclude "any final class in a dependency can be turned into an entity using XML alone."**

## 9. META-INF/orm.xml: equivalent mapping

An illustrative XML mapping in Jakarta Persistence 3.1:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <entity
        class="com.example.catalog.Category"
        access="FIELD"
        metadata-complete="true">

        <table name="categories"/>

        <attributes>
            <id name="id">
                <column name="id"/>
            </id>

            <basic name="code" optional="false">
                <column
                    name="code"
                    nullable="false"
                    unique="true"
                    length="40"/>
            </basic>

            <basic name="name" optional="false">
                <column
                    name="name"
                    nullable="false"
                    length="160"/>
            </basic>
        </attributes>
    </entity>

    <entity
        class="com.example.catalog.Product"
        access="FIELD"
        metadata-complete="true">

        <table name="products"/>

        <attributes>
            <id name="id">
                <column name="id"/>
            </id>

            <basic name="sku" optional="false">
                <column
                    name="sku"
                    nullable="false"
                    unique="true"
                    length="50"/>
            </basic>

            <basic name="name" optional="false">
                <column
                    name="name"
                    nullable="false"
                    length="160"/>
            </basic>

            <basic name="price" optional="false">
                <column
                    name="price"
                    nullable="false"
                    precision="14"
                    scale="2"/>
            </basic>

            <many-to-one
                name="category"
                fetch="LAZY"
                optional="false">

                <join-column
                    name="category_id"
                    nullable="false"/>
            </many-to-one>

            <version name="version">
                <column
                    name="version"
                    nullable="false"/>
            </version>
        </attributes>
    </entity>
</entity-mappings>
```

In the example:

- `<entity class="...">` specifies the mapped Java class.
- `access="FIELD"` selects field access.
- `metadata-complete="true"` instructs that mapping metadata for that entity comes from XML rather than mixing with JPA annotations on the class.
- `<table>` maps the table.
- `<id>` maps the primary key.
- `<basic>` maps basic columns.
- `<many-to-one>` and `<join-column>` map the relationship.
- `<version>` maps the optimistic version field.

**Note on the example:** This is an XML-only style for POJOs without JPA mapping annotations. Member names in XML must match Java fields exactly. Use an XML schema/namespace/version compatible with the Jakarta Persistence version the application runs on.

### 9.1. Mapping metadata is equivalent in intent

With the same Java model, schema, and appropriate provider settings, both approaches express the same mapping:

| Intent | Annotation | XML |
| --- | --- | --- |
| Entity class | `@Entity` | `<entity class="...">` |
| Table | `@Table(name="products")` | `<table name="products"/>` |
| Primary key | `@Id` | `<id name="id">` |
| Basic field | `@Column(...)` | `<basic ...><column .../></basic>` |
| Many-to-one | `@ManyToOne` | `<many-to-one name="...">` |
| Foreign key | `@JoinColumn` | `<join-column .../>` |
| Version | `@Version` | `<version name="version">` |
| Field access | `@Access(FIELD)` or placement | `access="FIELD"` |

**Do not use both versions simultaneously** just to follow an example. In a real project, choose one primary mapping source or define intentional overrides.

## 10. Loading orm.xml via persistence.xml

To specify the mapping file, add `<mapping-file>` in the persistence unit:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="catalogPU"
        transaction-type="RESOURCE_LOCAL">

        <mapping-file>META-INF/orm.xml</mapping-file>

        <!-- Datasource/provider/JDBC properties
             supplied per environment. -->

    </persistence-unit>
</persistence>
```

Because `orm.xml` declares the corresponding `<entity class="...">` entries, the JPA provider has metadata to manage `Category` and `Product` when bootstrapping the persistence unit.

### 10.1. Why is a proper classpath resource path required?

`<mapping-file>` is not an arbitrary filesystem path relative to the Java process's current working directory. It references **a resource discoverable on the deployment/classpath** of the persistence unit.

Common structure:

```text
project/
├── src/main/java/com/example/catalog/
│   ├── Category.java
│   └── Product.java
└── src/main/resources/META-INF/
    ├── persistence.xml
    └── orm.xml
```

After building, the two XML files usually reside in `classes/META-INF` or the corresponding resource location inside the JAR/WAR.

### 10.2. META-INF/orm.xml can be recognized by default

Under JPA's bootstrap mechanism, `META-INF/orm.xml` is the default mapping file name recognized under appropriate conditions. However, when wanting **explicit ownership and avoiding classpath packaging confusion**, declaring `<mapping-file>META-INF/orm.xml</mapping-file>` is a clear choice.

Avoid accidentally **registering the same XML mapping file twice** via the default mechanism and additional declarations without knowing how the provider handles it. In multi-module/multi-persistence-unit apps, verify the list of mapping resources actually bootstrapped.

### 10.3. XML only changes when EntityManagerFactory is re-bootstrapped

Editing `orm.xml` on disk **does not mean an already running EntityManagerFactory will automatically rebuild mapping metadata**.

Typically, metadata changes require:

1. Building/packaging the XML file properly.
2. Deploying/restarting or creating a new EntityManagerFactory.
3. Running corresponding DB migrations if the schema changed.
4. Confirming the application loaded the new metadata.

Do not treat `orm.xml` as a "hot-reload configuration file" by default.

## 11. Using EntityManager with XML-only entities

Once equivalent XML mapping has been loaded, persistence operations remain:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalogPU");

EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Category category =
            em.find(Category.class, 10L);

        Product product = new Product(
            101L,
            "KB-101",
            "Mechanical Keyboard",
            new BigDecimal("120.00"),
            category
        );

        em.persist(product);
        em.flush();
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
    emf.close();
}
```

This code uses `jakarta.persistence.*` and `java.math.BigDecimal`, assuming Category#10 exists, the database connection/provider is configured, and resource-local transactions are used.

**There is no separate `EntityManager.persistWithXml(...)`.** Mapping is resolved at bootstrap; the runtime API is identical.

### 11.1. JPQL also does not change

```jpql
SELECT p
FROM Product p
JOIN p.category c
WHERE c.code = :categoryCode
```

JPQL works with **entity names and Java persistent attributes**, regardless of whether they were defined with Java annotations or XML metadata.

`Product` in `FROM Product` must match the entity name known to the provider; `p.category` is the persistent attribute name, not the `category_id` column name.

## 12. When are annotations the right choice?

Annotations are usually beneficial when:

- The team owns the Java source of entity classes.
- Mappings and models evolve together.
- The project is small or medium-sized with little customization.
- Developers routinely refactor field/class names with an IDE.
- Reviewers want to see relationships, columns, fetching, and cascades right next to fields.
- There is no need to switch mapping metadata between deployments.
- You want to avoid verbose XML and string-based class/attribute typos.
- Entity classes are considered part of the persistence model.

### 12.1. When source and mapping sit together

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "category_id", nullable = false)
private Category category;
```

Readers see the relationship immediately when opening `Product.java`.

If `category` is renamed to `productCategory`, IDEs can usually update Java references automatically. Conversely, XML:

```xml
<many-to-one name="category">
```

must be updated manually or by specialized tooling to avoid bootstrap failures.

### 12.2. Annotation clutter cost

An entity can become lengthy if it contains:

- Multiple secondary tables.
- Composite keys.
- Complex associations.
- Attribute overrides.
- Named queries.
- Listener/cache metadata.
- Index/constraint declarations.

With dense mappings, hard-to-read Java sources are a valid signal to consider moving some metadata to XML.

### 12.3. "Pure domain" is not an absolute requirement

Some teams follow Domain-Driven Design and want domain classes free of `jakarta.persistence` imports. XML-only can help. Yet if those classes still must obey JPA constructor, identity, and lifecycle requirements, they are not completely "untouched by persistence."

Another option is separating the **domain model** from **persistence entities/adapters**, accepting mapping between the two layers. Not every project needs that level of separation.

## 13. When is orm.xml the right choice?

XML can be suitable if:

- Classes come from a module/library that cannot conveniently be edited to add JPA annotations.
- You want to keep POJOs free of direct JPA annotation dependencies.
- You need to override mappings of certain entities without modifying source code.
- Multiple persistence units require different metadata.
- A legacy database has peculiar naming/mappings needing centralized management.
- Metadata descriptors are generated automatically by tooling.
- You want to manage a set of default entity listeners or persistence-unit-level metadata.
- The team already has solid XML mapping governance and tests.

### 13.1. Example with a shared module class

Module `domain-core` defines:

```java
public class Product {
    private Long id;
    private String sku;
    // getters, constructor...
}
```

Module `persistence-jpa` owns `orm.xml`, declaring `Product` as an entity. Thus `domain-core` needs no `jakarta.persistence` imports.

### 13.2. Scope can vary per persistence unit

If two applications share the same Java class yet use different database tables, each persistence unit can bootstrap with its own mapping.

However, **changing mappings across deployments is not merely editing XML inside the same process**. Packaging, schemas, and transaction boundaries must be controlled; also avoid accidentally managing one class with two conflicting mappings inside a single persistence unit.

### 13.3. XML increases naming responsibility

If the Java field is `productCategory` while XML still says:

```xml
<many-to-one name="category">
```

metadata can fail at bootstrap or map unexpectedly. The Java compiler normally does not know `name="category"` is a member name that must stay synchronized.

Therefore, XML-heavy projects should have **mandatory bootstrap/integration tests in CI**.

## 14. Combining annotations and XML (hybrid)

JPA supports the model:

```text
Java annotations
  @Entity
  @Id
  @Column
  @ManyToOne
         |
         +-- orm.xml overrides for selected mapping metadata
                        |
                        v
                  Effective mapping
                        |
                        v
                 EntityManagerFactory
```

For instance, a team keeps `@Entity`, `@Id`, and `@ManyToOne` in source, yet needs to change the table name in one deployment.

### 14.1. Java source

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "sku", length = 50)
    private String sku;

    // Other attributes...
}
```

### 14.2. XML overriding the table name

```xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <entity class="com.example.catalog.Product">
        <table name="catalog_products"/>
    </entity>

</entity-mappings>
```

With spec-supported XML/annotation combination, XML mappings **override the corresponding metadata** from annotations; here, the table name.

Do not set `metadata-complete="true"` when you only want a partial override while still using other annotations.

### 14.3. Hybrid should not always be used

Hybrid creates two places that can hold part of the truth:

```text
Product.java says: @Table(name="products")
orm.xml says:      <table name="catalog_products"/>
```

If developers do not realize an XML override is active, they can debug the wrong table. Documentation defining **effective mapping**, bootstrap tests, and clear review rules are necessary.

### 14.4. Choose one dominant source of truth

A maintainable governance model:

- Java annotations are the primary source.
- XML contains only overrides that are truly needed.
- Every XML override has a documented reason.
- Do not duplicate all `@Column` metadata in XML if only changing the table name.
- Tests verify effective runtime table/column names.

Do not copy all annotation metadata into XML "just to be safe" and let the two copies drift apart.

## 15. Override rules: not simply "annotations win" or "XML wins"

For JPA metadata in the same persistence unit, XML mapping is designed to **override corresponding metadata declared via annotations**, following specification merging rules.

However, distinguish:

1. XML **has a specific declaration**: overrides that corresponding part.
2. XML **does not declare** a piece of metadata: annotations and other defaults may continue to apply.
3. XML enables **metadata-complete**: JPA mapping annotations in that scope are ignored for determining metadata.
4. The same class/attribute is declared inconsistently across multiple XML resources: verify the contract and bootstrap behavior rather than guessing precedence from arbitrary file order.

### 15.1. Simple example

Java:

```java
@Column(name = "sku", nullable = false, length = 50)
private String sku;
```

XML wants to rename the column:

```xml
<basic name="sku" optional="false">
    <column
        name="product_sku"
        nullable="false"
        length="50"/>
</basic>
```

Confirm the **final effective set of properties** for the field in the combined configuration per the spec/provider in use; do not assume every omitted XML attribute automatically inherits the exact value from the corresponding annotation.

For example, if changing `name` while omitting `length` in XML, understand the defaults and override rules of that XML mapping element instead of assuming `50` is retained just because the Java annotation had it.

### 15.2. XML overrides should not be trial-and-error

A mapping change can affect:

- Table/column names.
- Nullability.
- Length/precision/scale.
- Fetch/optional.
- Relationship ownership.
- Cascade.
- Generation strategy.
- Version field.
- DDL schema generation.

Therefore, hybrid mappings require testing **effective metadata and round-trip persistence**, not just Java compilation.

## 16. metadata-complete on a single entity

To instruct JPA to use XML metadata instead of an entity's JPA annotations:

```xml
<entity
    class="com.example.catalog.Product"
    access="FIELD"
    metadata-complete="true">

    <table name="products"/>

    <attributes>
        <id name="id">
            <column name="id"/>
        </id>

        <basic name="sku" optional="false">
            <column
                name="sku"
                nullable="false"
                length="50"/>
        </basic>

        <!-- Other required persistent attributes
             must be mapped consistently. -->
    </attributes>
</entity>
```

### 16.1. Meaning of metadata-complete

When `metadata-complete` is configured for an entity, JPA mapping annotations within that entity's scope are **no longer used as an additional source** under the XML-complete metadata mechanism.

This is useful when:

- An entity class has old annotations that must be ignored.
- XML-only mapping is the authoritative source.
- A persistence unit needs completely different mappings from the annotations.

### 16.2. Common risks

If `metadata-complete` is enabled **without providing complete appropriate metadata**, the class can:

- Lose its primary key mapping.
- Lose intended relationships.
- Lose its original version mapping.
- Map fields/columns inaccurately via defaults.
- Omit association/cascade declarations.

Hence, **do not enable metadata-complete just to override a column name**. When wanting a partial override, use non-complete XML mapping with a targeted scope.

### 16.3. Metadata-complete does not disable every Java annotation in the universe

It applies to JPA mapping metadata within the specification's scope, not as a kill switch for all other annotations like Jakarta Validation, Jackson, or framework annotations.

An entity can still be subject to Bean Validation or domain rules if the runtime uses those mechanisms.

## 17. xml-mapping-metadata-complete at the persistence unit level

XML also provides a mechanism to declare broader metadata completeness.

Example:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <persistence-unit-metadata>
        <xml-mapping-metadata-complete/>
    </persistence-unit-metadata>

    <entity class="com.example.catalog.Product">
        <!-- Full XML mapping per project policy -->
    </entity>

    <entity class="com.example.catalog.Category">
        <!-- Full XML mapping per project policy -->
    </entity>
</entity-mappings>
```

### 17.1. Difference from entity-level metadata-complete

| Mechanism | Intent |
| --- | --- |
| `<entity ... metadata-complete="true">` | XML-complete for a specific entity |
| `<xml-mapping-metadata-complete/>` | Broad XML-complete metadata rule at persistence unit level |

When applying the global mode, ensure **every managed type in that scope** has the necessary metadata declared in XML or governed by applicable rules, rather than expecting ignored annotations to still apply.

### 17.2. Impact on multi-entity projects

With 100 entities using `@Entity` and `@Id`, switching to global XML-complete while declaring only 2 entities is a major change. It can cause the remaining entities to stop being mapped as before.

This is an **architectural migration**, not a performance optimization flag.

### 17.3. Do not use when wanting partial overrides

If the goal is renaming one entity's table, a narrow override is clearer and far less risky.

## 18. Field access and property access

A frequent source of bugs when moving from annotations → XML is an **access strategy mismatch**.

### 18.1. Field access with annotations

```java
@Entity
public class Product {

    @Id
    private Long id;

    @Column(name = "sku")
    private String sku;

    public Long getId() { return id; }
    public String getSku() { return sku; }
}
```

Because `@Id` is on a field, default metadata in the example follows field access.

### 18.2. Property access with annotations

```java
@Entity
public class Product {

    private Long id;
    private String sku;

    @Id
    public Long getId() {
        return id;
    }

    @Column(name = "sku")
    public String getSku() {
        return sku;
    }

    public void setId(Long id) { this.id = id; }
    public void setSku(String sku) { this.sku = sku; }
}
```

JPA uses properties according to the corresponding getter/setter contract.

### 18.3. In XML

Field access:

```xml
<entity
    class="com.example.catalog.Product"
    access="FIELD">
    <!-- ... -->
</entity>
```

Property access:

```xml
<entity
    class="com.example.catalog.Product"
    access="PROPERTY">
    <!-- ... -->
</entity>
```

### 18.4. Mistakes to avoid

- XML metadata specifies `PROPERTY` yet the class lacks appropriate setters.
- `@Id` annotation is on a getter, while XML defaults to field access unintentionally.
- Annotating both field and getter of the same attribute without explicit `@Access`.
- A computed business getter being unexpectedly treated by JPA as a persistent property.
- XML declaring a non-existent field name.
- Renaming a Java field and forgetting to update XML.

**When migrating mappings from annotations to XML, the access strategy must be part of the migration plan.**

## 19. Non-persistent fields: @Transient and XML transient

A class has a field used only in memory:

```java
private String displayLabel;
```

Annotation mapping:

```java
@Transient
private String displayLabel;
```

XML mapping:

```xml
<transient name="displayLabel"/>
```

### 19.1. Why pay attention under XML-complete?

When JPA mapping annotations are ignored and default access rules apply, a field/property that previously relied on `@Transient` may need to be declared transient in XML to avoid being treated as persistent.

### 19.2. Java transient differs from JPA @Transient

A Java field with modifier `transient` relates to Java serialization, whereas `@Transient` is JPA mapping metadata. They interact under persistence default rules, yet should not be treated as interchangeable synonyms in all designs.

### 19.3. Not every field needs an XML <basic>

JPA has default mapping rules for persistent attributes. When choosing XML-complete, understand which members are picked up by default access and which must be declared explicitly. For legacy schemas requiring precision, explicit mapping reduces guesswork.

## 20. Basic types, enums, and temporal mappings

### 20.1. BigDecimal

Annotation:

```java
@Column(precision = 14, scale = 2, nullable = false)
private BigDecimal price;
```

XML:

```xml
<basic name="price" optional="false">
    <column
        name="price"
        precision="14"
        scale="2"
        nullable="false"/>
</basic>
```

### 20.2. Enum

Annotation:

```java
@Enumerated(EnumType.STRING)
private ProductStatus status;
```

XML:

```xml
<basic name="status">
    <enumerated>STRING</enumerated>
    <column name="status" length="30"/>
</basic>
```

When enum values evolve over time, string storage is usually more readable than ordinal. Even so, renaming an enum constant still carries migration/data-compatibility implications.

### 20.3. LocalDateTime and Instant

`java.time` types are supported by JPA per the corresponding specification version. Do not mechanically put `@Temporal` on `LocalDateTime` as with legacy `java.util.Date`/`Calendar`.

XML must also declare properties suitable for the actual attribute type; do not mechanically write `<temporal>` for every Java time type.

### 20.4. AttributeConverter

An `AttributeConverter` converts between a domain value and a JDBC column representation. JPA supports converter metadata via standard mechanisms, though XML syntax and scope must be configured per version.

When moving from annotations to XML-only, review:

- `@Converter(autoApply = true)`.
- `@Convert` on attributes.
- XML converter declarations/convert overrides.
- Inheritance and embeddable attributes.

Do not merely copy `@Column` and omit converters, as stored values could change format.

## 21. ID generation and XML metadata

The two basic examples above used application-assigned IDs to focus on mapping. In real systems, many entities use database-generated IDs.

### 21.1. Annotation IDENTITY

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

A corresponding XML mapping:

```xml
<id name="id">
    <column name="id"/>
    <generated-value strategy="IDENTITY"/>
</id>
```

When migrating metadata, preserve the strategy and verify the actual schema.

### 21.2. SEQUENCE

Annotations might include:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_sequence"
)
@SequenceGenerator(
    name = "product_sequence",
    sequenceName = "product_seq",
    allocationSize = 20
)
private Long id;
```

XML also supports sequence generator metadata per the JPA schema; place the generator declaration in the valid location for your version.

Do not simply switch `SEQUENCE` to `IDENTITY` in XML and assume equivalent behavior. It can affect:

- JDBC batching.
- When IDs are assigned.
- Insert performance.
- Sequence allocation.
- Schema object names.
- Migration handling.

### 21.3. Generator names and namespaces

In multi-module codebases, generator names can collide if named inconsistently. When centralizing generator metadata in shared XML, clear naming conventions and bootstrap tests are even more important.

## 22. Relationship metadata: annotations and XML

A `@ManyToOne` annotation:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "category_id",
    nullable = false
)
private Category category;
```

XML:

```xml
<many-to-one
    name="category"
    fetch="LAZY"
    optional="false">

    <join-column
        name="category_id"
        nullable="false"/>
</many-to-one>
```

### 22.1. What must be preserved when migrating

- Relationship type.
- Owning side.
- Join-column/join-table names.
- Optionality/nullability.
- Fetch strategy.
- Cascade lifecycle.
- Orphan removal (if a supporting relationship).
- Map key/order column.
- Access strategy.
- Target entity when it cannot be inferred automatically.

### 22.2. Why copying just the field name is insufficient

If XML omits `fetch="LAZY"`, the relationship's default may differ from the original annotation. As a result, SQL behavior changes even though the schema did not change.

If XML omits `optional="false"` or `nullable="false"`, domain intent/schema-generation behavior can also diverge.

### 22.3. Owning side of a bidirectional relationship

Example:

```java
@OneToMany(mappedBy = "category")
private List<Product> products;
```

`mappedBy = "category"` refers to the Java attribute on the owning side in `Product`, **not the database column `category_id`**.

XML:

```xml
<one-to-many
    name="products"
    mapped-by="category"
    fetch="LAZY"/>
```

On the Product side:

```xml
<many-to-one name="category" fetch="LAZY">
    <join-column name="category_id"/>
</many-to-one>
```

Whether using annotations or XML, the application still must keep the object graph consistent. Metadata does not automatically synchronize both sides on every mutation.

## 23. Cascade and orphanRemoval must be migrated carefully

Annotation:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    },
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Roughly equivalent XML mapping:

```xml
<one-to-many
    name="lines"
    mapped-by="order"
    orphan-removal="true">

    <cascade>
        <cascade-persist/>
        <cascade-merge/>
    </cascade>
</one-to-many>
```

### 23.1. Cascade is not Fetch

`cascade-persist` and `cascade-merge` govern lifecycle operations. `fetch="LAZY"` governs loading strategy. Forgetting either during XML conversion causes different problems.

### 23.2. Do not add cascade-all for simplicity

`CascadeType.ALL` includes REMOVE. If OrderLine references a shared Product, cascading REMOVE from line to Product can accidentally delete or affect the shared entity.

Rules of **lifecycle ownership** matter more than whether metadata is written in Java or XML.

### 23.3. OrphanRemoval and merging detached graphs

If an application receives a partial payload and merges a graph missing children, orphan removal semantics can yield unexpected deletions. Annotations/XML do not eliminate this issue; clear DTOs and domain methods are required.

## 24. @Embedded and attribute overrides

A Product can contain a value object:

```java
@Embeddable
public class Dimensions {

    private BigDecimal width;
    private BigDecimal height;
    private BigDecimal depth;
}
```

In the entity:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "width",
        column = @Column(name = "box_width")
    ),
    @AttributeOverride(
        name = "height",
        column = @Column(name = "box_height")
    ),
    @AttributeOverride(
        name = "depth",
        column = @Column(name = "box_depth")
    )
})
private Dimensions box;
```

XML elements:

```xml
<embedded name="box">
    <attribute-override name="width">
        <column name="box_width"/>
    </attribute-override>
    <attribute-override name="height">
        <column name="box_height"/>
    </attribute-override>
    <attribute-override name="depth">
        <column name="box_depth"/>
    </attribute-override>
</embedded>
```

With XML-only mapping, `Dimensions` also needs to be declared as `<embeddable class="...">` or have corresponding metadata.

### 24.1. When is XML useful for embedded graphs?

If multiple embedded instances must override columns in a legacy schema, moving mappings to XML lets you see all column assignments in one place.

### 24.2. When are annotations easier?

If there is only a single simple `@Embedded`, annotations right by the field help maintainers understand the structure faster.

## 25. Inheritance and mapped superclasses

JPA inheritance has strategies such as:

- `InheritanceType.SINGLE_TABLE`.
- `InheritanceType.JOINED`.
- `InheritanceType.TABLE_PER_CLASS`.

Annotation:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    @Id
    private Long id;
}
```

XML mapping can declare:

```xml
<entity class="com.example.payments.Payment">
    <inheritance strategy="JOINED"/>
    <attributes>
        <id name="id"/>
    </attributes>
</entity>
```

### 25.1. Do not just match the strategy name

When migrating annotations → XML, also check:

- Root entity and subclasses are registered.
- Primary key join columns.
- Discriminator behavior/names.
- Nullable columns and DDL.
- Polymorphic JPQL.
- Inherited converters/listeners.
- Cache/locking behavior across the hierarchy.

### 25.2. Mapped superclass differs from entity

Annotation:

```java
@MappedSuperclass
public abstract class AuditedEntity {
    private Instant createdAt;
}
```

XML has the mapping element `<mapped-superclass class="...">`. A mapped superclass shares mappings with subclasses, yet **is not itself an entity queryable via `EntityManager.find()`**.

### 25.3. Do not accidentally turn a mapped superclass into an entity via XML

If XML metadata mistakenly declares a base type as `<entity>` instead of `<mapped-superclass>`, inheritance/query/table structures can change dramatically. During migration, preserve the exact managed type kind.

## 26. Lifecycle listeners via annotations and XML

Annotation:

```java
@Entity
@EntityListeners(AuditListener.class)
public class Product {
    // ...
}
```

Listener:

```java
public class AuditListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        // Short logic, no external side effects.
    }
}
```

XML mapping can register entity listeners:

```xml
<entity class="com.example.catalog.Product">
    <entity-listeners>
        <entity-listener
            class="com.example.audit.AuditListener">

            <pre-persist method-name="beforeInsert"/>
        </entity-listener>
    </entity-listeners>
</entity>
```

### 26.1. Default listeners

At the persistence unit level, `orm.xml` can supply default entity listeners:

```xml
<persistence-unit-metadata>
    <persistence-unit-defaults>
        <entity-listeners>
            <entity-listener
                class="com.example.audit.GlobalListener">
                <pre-persist method-name="beforeInsert"/>
            </entity-listener>
        </entity-listeners>
    </persistence-unit-defaults>
</persistence-unit-metadata>
```

This is a fragment of `entity-mappings` valid for its schema/version; not a complete file.

### 26.2. When is XML advantageous?

A listener applying to most managed entities can be registered centrally without adding `@EntityListeners` to every class. However, overly broad scope can produce unwanted side effects/overhead; use exclusions and explicit policies.

### 26.3. Callbacks are not after-commit events

Whether registered via annotation or XML:

- `@PostPersist` does not guarantee the transaction has committed.
- `@PostUpdate` is not a "permanently committed" event.
- Do not send emails, make payments, or trigger non-rollbackable notifications directly inside callbacks.
- Use after-commit handling or a transactional outbox when needed.

How metadata is declared **does not change the transaction semantics of callbacks**.

## 27. Persistence-unit-level XML defaults

`orm.xml` can declare metadata defaults via `<persistence-unit-metadata>` / `<persistence-unit-defaults>`.

Example of a default schema:

```xml
<persistence-unit-metadata>
    <persistence-unit-defaults>
        <schema>shop_core</schema>
    </persistence-unit-defaults>
</persistence-unit-metadata>
```

### 27.1. Advantages

If many entities share the same schema, defaults reduce repeating schema names on every `@Table`.

### 27.2. Limitations

A default schema in mapping does not mean:

- That schema already exists in the database.
- The connecting user has `CREATE/SELECT/INSERT` privileges on that schema.
- Migrations created tables in the right schema.
- All native SQL and stored procedures automatically use that schema.
- The database search path has been configured as intended.

### 27.3. Multiple environments

If dev/staging/prod use different schemas, you can consider mapping variants or provider/deployment configurations. Still, using **a unified DDL/migration** or clear naming rules is usually less risky than arbitrarily altering object names between environments.

### 27.4. Do not turn XML defaults into business rules

Defaults for schemas, catalogs, or listener metadata are no substitute for tenant authorization or business validation.

## 28. Annotations/XML and physical naming strategies

A common scenario in Hibernate or other providers:

Java field:

```java
private Instant createdAt;
```

SQL column is:

```sql
created_at
```

The difference may stem from:

- `@Column(name="created_at")`.
- XML `<column name="created_at"/>`.
- Implicit/physical naming strategy determined by the provider/configuration.

### 28.1. Naming strategies can be provider-specific

Some naming strategy implementations are outside the portable portions of the JPA specification. If a project depends on them, record the provider/version and test the actual SQL.

### 28.2. XML does not automatically fix naming inconsistencies

Moving from annotations to XML while still relying on naming defaults that differ across environments can still produce schema mismatches.

For legacy databases, table/column/join names should usually be declared **explicitly** to avoid shifting provider defaults.

### 28.3. Case sensitivity and quoted identifiers

Databases have differing rules for case sensitivity and identifier quoting. Names like `Order`, `User`, and `Group` can collide with reserved keywords.

Choose schema names deliberately; do not assume all DBMS quoting rules behave identically just because JPA metadata looks identical.

## 29. Metadata and schema generation are two different things

A JPA provider may support DDL generation from metadata. Example standard property configuration:

```properties
jakarta.persistence.schema-generation.database.action=none
```

Standard schema-generation options include `none`, `create`, `drop-and-create`, and `drop` depending on version/applicability.

Changing the database action solely to experiment with mappings is risky.

### 29.1. In development/testing

You can use a disposable database and schema generation to quickly test mappings. Know, however:

- The provider may generate constraint/index names different from production migrations.
- Some DDL features are non-portable.
- Changes are not tracked as migration history.
- Running `drop-and-create` against real data can wipe data.

### 29.2. In production

Many projects use:

- Flyway.
- Liquibase.
- Controlled manual SQL migrations.

Annotation/XML metadata and migrations evolve **in sync**, yet schema deployment remains under a separate controlled process.

### 29.3. Changing mapping does not rename the column automatically

If you change:

```java
@Column(name="price")
private BigDecimal price;
```

to XML:

```xml
<column name="unit_price"/>
```

while the database still has column `price`, runtime SQL can fail because `unit_price` does not exist.

A migration is needed:

```sql
ALTER TABLE products
RENAME COLUMN price TO unit_price;
```

Syntax varies by DBMS, and production rollouts may need expand/contract techniques if compatibility across multiple app versions is required.

### 29.4. Mapping is a runtime contract; migration is DB change history

Do not use an XML file to describe "when a column was added" or "whether data was migrated." Such deployment and historical details belong in the migration pipeline.

## 30. Migration process from annotations to orm.xml

A legacy project wants domain classes to stop importing `jakarta.persistence`.

### 30.1. Step 1 — Inventory existing mappings

For each entity:

- Entity name/table/schema/catalog.
- ID and generation strategy.
- Basic fields, nullable/length/precision/scale.
- Enumerated/converters.
- Version.
- Relationships and join columns/tables.
- Cascade/fetch/orphanRemoval.
- Embedded types and overrides.
- Inheritance strategy.
- Callbacks/listeners.
- Named queries.
- Cache metadata.
- Provider-specific extensions.

### 30.2. Step 2 — Pilot a low-risk entity

Do not convert all 100 entities at once. Pick a simple class like `Category`, declare equivalent XML, and verify bootstrap.

### 30.3. Step 3 — Keep the schema unchanged

The initial goal is only **relocating metadata declarations**, not simultaneously renaming tables/columns.

If both mapping and schema change together, pinpointing the source of errors becomes difficult.

### 30.4. Step 4 — Migrate each relationship

Pay special attention to:

- Owning side.
- `mappedBy`.
- Join columns.
- Collection type.
- Lazy/EAGER.
- Cascades.
- OrphanRemoval.
- Embedded IDs and maps.

### 30.5. Step 5 — Handle old annotations

You can:

- Remove annotations once XML-only mapping is verified.
- Or use `metadata-complete` at the appropriate scope to disable remaining JPA mapping annotations.

Do not leave annotations and XML **silently contradicting each other** unintentionally.

### 30.6. Step 6 — Bootstrap and round-trip tests

Verify EntityManagerFactory creation, persist, find, update, remove, lazy loading, and JPQL. Confirm actual SQL/tables/columns.

### 30.7. Step 7 — Migrate complex entities next

Only after the simple migration pattern succeeds, convert:

- Composite keys.
- Inheritance hierarchies.
- Bidirectional associations.
- Collections.
- Listeners.
- Converters.
- Optimistic versioning.

### 30.8. Step 8 — CI must catch XML errors early

XML metadata errors should fail build/integration tests, rather than waiting for production traffic on first bootstrap.

## 31. Migration process from orm.xml to annotations

The reverse direction: the team wants to consolidate metadata back into Java sources.

1. Identify effective mappings in XML, including defaults.
2. Add corresponding annotations on entity classes.
3. Choose consistent field/property access.
4. Preserve exact table, column, join, and generator names.
5. Handle listeners and converters.
6. Gradually remove or narrow XML overrides.
7. Avoid leaving old XML files still overriding new annotations unbeknownst to the team.
8. Test schema compatibility, CRUD, cascades, inheritance, and queries.
9. Deploy with migrations if the actual DB changes.

### 31.1. Common trap

The team adds:

```java
@Table(name="products_v2")
```

yet `orm.xml` still has:

```xml
<table name="products"/>
```

If the XML mapping override remains active, runtime may keep using the old table.

Source annotations must not be treated as **effective metadata** without inspecting XML mappings.

## 32. Multiple persistence units and mapping files

An application may have:

```text
catalogPU -> catalog-orm.xml
billingPU -> billing-orm.xml
```

Configured as:

```xml
<persistence-unit name="catalogPU">
    <mapping-file>META-INF/catalog-orm.xml</mapping-file>
</persistence-unit>

<persistence-unit name="billingPU">
    <mapping-file>META-INF/billing-orm.xml</mapping-file>
</persistence-unit>
```

These are illustrative fragments inside `persistence.xml`.

### 32.1. Can the same class have different mappings?

A Java class can be considered across multiple persistence units with different metadata when each bootstraps separately. However, you must control:

- Which entities belong to each unit.
- Which database/datasource each factory points to.
- Whether transactions span one or multiple units.
- Which classpath resources are loaded.
- Not accidentally passing an entity belonging only to one unit to another unit's `EntityManager`.

### 32.2. Do not mix multiple XML overrides without rules

If a Product is declared in two XML mappings with different table names, do not rely on accidental classpath file load order. Structure configurations so each persistence unit has a single consistent mapping, and let bootstrap/tests catch conflicts early.

### 32.3. Do not equate multi-tenancy with multiple mapping files

Multi-tenancy has several strategies: shared schema with tenant discriminator, schema per tenant, database per tenant. Choosing annotations/XML does not solve tenant isolation; dedicated transaction/data access and security policies are required.

## 33. Annotations, orm.xml, and provider-specific mappings

The JPA specification guarantees **a portable set of metadata**. However, Hibernate, EclipseLink, and other providers have proprietary extensions.

For instance, a project may use:

- Hibernate-specific annotations for formulas, filters, soft-delete, or SQL customization.
- EclipseLink-specific annotations or descriptors.
- Provider-specific XML mappings outside the standard `orm.xml` schema.
- Proprietary configuration for second-level cache/query cache.
- SQL dialect-specific types.

### 33.1. Standard orm.xml does not replace every extension

You cannot assume every vendor-specific annotation has an equivalent element in standard `orm.xml`.

If a project uses `@Formula` or another extension, investigate the corresponding vendor XML extension (if available) or retain the provider-specific annotation/adapter; do not invent XML syntax inside the JPA namespace.

### 33.2. Relative portability of mappings

| Mapping | Relative portability |
| --- | --- |
| Standard `@Entity`, `@Id`, `@ManyToOne` | High within JPA scope |
| Standard `<entity>`, `<id>`, `<many-to-one>` | High if using matching XML schema/version |
| Hibernate-specific annotations | Depends on Hibernate |
| Hibernate-specific XML | Depends on Hibernate |
| Custom SQL `columnDefinition` or dialect | May depend on DBMS |
| Database-generated expressions/triggers | Depends on DBMS |

### 33.3. Switching annotations to XML does not automatically make an app more portable

Portability depends on **the mapping semantics used**, not merely the declaration format. An XML file containing provider extensions or proprietary column definitions still carries vendor lock-in.

## 34. What should not go into mapping metadata

JPA mappings describe **storage and relationships**. They should not become the place for all business logic.

Examples of distinct concerns:

| Need | Appropriate layer |
| --- | --- |
| `Product.price` is non-negative | Bean Validation/domain + DB CHECK |
| Is Customer allowed to buy Product | Domain/application service |
| Does Product belong to the right tenant | Authorization/transactional access |
| Price changes during checkout | Transaction/version/locking policy |
| Send email after order commits | Outbox/after-commit workflow |
| What is the Products table called | JPA annotation/XML mapping |
| SKU column is required | Mapping + DB NOT NULL |
| Create a new SKU column in production | Migration |
| Migration history | Flyway/Liquibase/SQL scripts |

### 34.1. XML is not a tool to fix transaction errors

If a transaction hits `OptimisticLockException` or a deadlock, switching from annotations to XML will not fix it. Proper rollback/retry/locking design is required.

### 34.2. Nullability in mapping is insufficient

`@Column(nullable=false)` or `<column nullable="false"/>` does not validate Java values along every code path before persistence is called. Use Bean Validation/domain checks for early feedback; DB constraints act as the final safeguard.

### 34.3. Mapping does not automatically solve identity equality

Whether using XML or annotations, `equals/hashCode` on entities with generated IDs still requires proper design. It does not change just because `@Id` is declared elsewhere.

## 35. Ease of debugging SQL errors

A database error:

```text
column "category_id" does not exist
```

may originate from:

- Wrong `@JoinColumn` annotation.
- XML override using an old name.
- Provider physical naming strategy.
- Migration not yet executed.
- Native query referencing the wrong column.
- Application connecting to the wrong schema.

### 35.1. Debugging annotation-only

Open `Product.java`, check `@JoinColumn` and `@Table`; compare generated SQL against the schema.

### 35.2. Debugging XML-only

Open `META-INF/orm.xml` and loaded mapping resources; check `<many-to-one>` and `<join-column>`.

### 35.3. Debugging hybrid

You must check **both annotations and XML**. Do not conclude from a single file alone that it represents the effective mapping.

### 35.4. Diagnostics to log in development/test

- JPA provider/version.
- Persistence unit name.
- Bootstrapped mapping files/classes.
- Generated SQL and bind parameter diagnostics where permitted.
- Selected schema/database URL (without credentials).
- Migrations/schema version.
- Runtime metamodel if needed.

**Do not enable SQL parameter logging containing sensitive data in production without strict controls.**

## 36. Using the JPA Metamodel to inspect effective mapping

The provider builds the runtime metamodel from the **final merged metadata**.

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.metamodel.EntityType;
import jakarta.persistence.metamodel.Metamodel;

Metamodel model = emf.getMetamodel();

EntityType<Product> productType =
    model.entity(Product.class);

System.out.println(productType.getName());

System.out.println(
    productType.getAttribute("category")
        .getPersistentAttributeType()
);
```

The Metamodel helps verify:

- Whether Product is registered as an entity.
- Whether expected persistent attributes are recognized by the provider.
- Whether relationship types match expectations.

### 36.1. Metamodel is not a full SQL schema inspector

The standard JPA Metamodel does not expose all physical details such as database column names, indexes/constraints, or effective SQL table names across all providers.

To confirm physical details, combine:

- DDL/schema inspection.
- Provider-generated SQL.
- Provider-specific mapping metadata when needed.
- Integration tests.

### 36.2. Checking for missing attributes

If XML still uses an old name:

```xml
<basic name="legacyPrice"/>
```

while Java only has `price`, creating EntityManagerFactory may fail or the metamodel will lack the expected attribute. CI bootstrap tests catch this earlier than production traffic.

### 36.3. Static metamodel and XML

The Criteria API can still use type-safe metamodel generation if the toolchain understands the effective JPA managed model. For XML-only entities, annotation processors inspecting only Java annotations may not suffice. Check the capabilities of your generator/build plugin or use Criteria path names with appropriate tests.

Do not assume a code-generation tool reads XML mappings merely because the JPA runtime does.

## 37. Testing and comparing two mapping configurations

A safe migration strategy runs the **same suite of business tests** against both mapping configurations whenever feasible.

### 37.1. Minimal test suite

1. EntityManagerFactory bootstraps successfully.
2. Product and Category appear in the metamodel.
3. Persist Category.
4. Persist Product referencing Category.
5. Commit and open a new EntityManager.
6. Load Product via `find()`.
7. Verify `product.getCategory().getId()` is correct.
8. Verify `price` round-trips with accurate precision/scale.
9. Update price and verify versioning.
10. Query Product via JPQL join.
11. Attempt saving Product without Category to check constraints/validation.
12. Remove Product within a transaction.
13. Verify database tables/columns/FKs/unique constraints.

### 37.2. JPA round-trip example

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    Category category = new Category(
        10L, "KEYBOARDS", "Keyboards"
    );

    Product product = new Product(
        101L,
        "KB-101",
        "Keyboard",
        new BigDecimal("120.00"),
        category
    );

    em.persist(category);
    em.persist(product);

    tx.commit();
} finally {
    em.close();
}

EntityManager verifyEm =
    emf.createEntityManager();

try {
    Product loaded =
        verifyEm.find(Product.class, 101L);

    if (loaded == null) {
        throw new AssertionError("Product not found");
    }

    if (!Long.valueOf(10L).equals(
            loaded.getCategory().getId())) {
        throw new AssertionError("Wrong category");
    }
} finally {
    verifyEm.close();
}
```

This is a test illustration requiring an empty database fixture or non-conflicting valid IDs, rollback/cleanup on error, and a configured datasource.

### 37.3. Tests must use a new EntityManager

If you persist and immediately `find` in the same persistence context, `find()` can return the managed instance from first-level cache, failing to prove database reading works.

### 37.4. Testing the real schema

If code has `@Column(unique = true)` or XML `unique="true"`, the production/test database built via migrations must still have the unique constraint. Do not check only entity metadata or schema-generation settings.

### 37.5. Do not treat an in-memory database as absolute proof

H2 or other DBs can differ from production PostgreSQL/Oracle/MySQL in naming, generated keys, and SQL dialects. For critical mappings, integration tests should use a production-like DBMS (e.g., Testcontainers) and real migrations.

## 38. Common mistakes

### Mistake 1 — Confusing orm.xml with persistence.xml

`persistence.xml` bootstraps the persistence unit; `orm.xml` supplies mapping metadata. They do not fully replace each other.

### Mistake 2 — Thinking you must pick one and cannot combine them

JPA supports annotation-only, XML-only, and hybrid. What must be managed are effective metadata and override rules.

### Mistake 3 — Creating orm.xml that never gets loaded

Wrong classpath path, packaging, or persistence unit prevents mappings from taking effect. Bootstrap tests are needed.

### Mistake 4 — Believing Java annotations always beat XML

When XML overrides are active, effective mapping can differ from source annotations. Inspect both.

### Mistake 5 — Enabling metadata-complete just to rename a column

Other JPA annotations in that scope may stop being applied, leaving desired mappings missing.

### Mistake 6 — Leaving conflicting mapping declarations in two sources

`@Table("products")` and XML `<table name="catalog_products"/>` should not silently coexist if the team is unaware of the override.

### Mistake 7 — Renaming a Java field and forgetting XML

The compiler may not catch string `name="legacyField"`; runtime bootstrap will fail later.

### Mistake 8 — Accidentally switching field access to property access

The provider may map differently or fail to find matching getters/setters.

### Mistake 9 — Forgetting relationship owning side

`mappedBy` points to the persistent attribute on the owning entity, not a column name.

### Mistake 10 — Forgetting fetch, cascade, or orphanRemoval during mapping conversion

Load/persist/remove behavior on children can change even though the schema looks identical.

### Mistake 11 — Assuming XML mapping can turn any class into an entity

The class still must satisfy JPA entity requirements; final classes/constructors/accessors may be incompatible.

### Mistake 12 — Thinking @Column annotations automatically run migrations

Mapping metadata does not alter the production database when a migration pipeline is in use.

### Mistake 13 — Using drop-and-create in production to test XML

Can destroy data. Use controlled migrations and a separate test database.

### Mistake 14 — Forgetting @Version or XML <version> during migration

Optimistic locking behavior can disappear, risking lost updates.

### Mistake 15 — Forgetting converters/enum storage

Persisted data may become unreadable or lose compatibility.

### Mistake 16 — Registering the same listeners repeatedly across layers

Can cause duplicate callbacks/confusing behavior. Keep default/entity/superclass listeners clear.

### Mistake 17 — Using XML metadata as transaction after-commit hooks

Lifecycle callbacks are not post-commit events, even when declared in XML.

### Mistake 18 — Assuming XML mapping replaces database constraints

FK/UNIQUE/CHECK constraints in the database remain necessary when invariants require them.

### Mistake 19 — Treating provider-specific XML as portable JPA orm.xml

Not every XML format belongs to the Jakarta Persistence standard.

### Mistake 20 — Assuming switching to XML eliminates vendor lock-in

If proprietary SQL/types/features remain in use, portability does not magically increase.

### Mistake 21 — Treating XML as hot-reload configuration

EntityManagerFactory normally does not rebuild metadata when an XML file changes on disk.

### Mistake 22 — Only unit-testing POJOs without bootstrapping EntityManagerFactory

XML mapping bugs often surface only at bootstrap or during actual queries/flushes.

### Mistake 23 — Using the same EntityManager to verify a DB round-trip

First-level cache can mask SQL mapping errors during the read.

### Mistake 24 — Assuming Hibernate ddl-auto replaces migration history

Runtime schema synchronization does not constitute a safe versioned migration process.

### Mistake 25 — Failing to document persistence unit names and mapping files

In multi-module apps, developers may edit an XML file never used by the running unit.

## 39. Practice exercises

### Exercise 1 — Choosing a mapping style

A project has 8 entities, the team owns all Java classes, and mappings are stable.

**Hint:** Prefer annotations for readability and refactoring, while keeping schema migrations separate.

### Exercise 2 — Class inconvenient to edit

A shared library contains a POJO `Product` meeting JPA entity requirements, yet must not depend on `jakarta.persistence`.

**Hint:** Consider XML-only mapping in the persistence module. Verify constructor/class/access requirements.

### Exercise 3 — Changing one table name

`@Entity` and field annotations are already correct; Product just needs to map to table `catalog_products`.

**Hint:** Narrow XML override; do not enable `metadata-complete` if other annotations are still used.

### Exercise 4 — Why error after metadata-complete?

XML only declares `id` and `sku`, the Java class still has `@ManyToOne`/`@Version` annotations, and `metadata-complete="true"` is set.

**Answer:** JPA annotations are excluded from mapping within that scope; XML must supply the required metadata or omit `metadata-complete` for a partial override.

### Exercise 5 — orm.xml path

The file is at `src/main/resources/META-INF/orm.xml`.

**Question:** What name does `<mapping-file>` use?

**Illustrative answer:** `META-INF/orm.xml`, provided the resource is packaged at the corresponding classpath location.

### Exercise 6 — Attribute name

Java renames `category` to `productCategory`, yet XML still has:

```xml
<many-to-one name="category"/>
```

**Answer:** XML must be updated to match the persistent member name, then bootstrapped/tested.

### Exercise 7 — mappedBy

Product has attribute `category`; `Category.products` uses one-to-many.

**Question:** Is `mapped-by` `category` or `category_id`?

**Answer:** `category` — the Java persistent attribute name on the owning side.

### Exercise 8 — Forgetting LAZY

Annotation used `@ManyToOne(fetch=LAZY)`, XML converted to `<many-to-one name="category"/>`.

**Answer:** Fetch default may change, producing different SQL/lazy behavior. Explicitly specify `fetch="LAZY"` if intended.

### Exercise 9 — Nullability and uniqueness

XML maps SKU, wanting non-null, unique, and max 50 chars.

**Answer:** `<basic name="sku" optional="false"><column name="sku" nullable="false" unique="true" length="50"/></basic>`.

### Exercise 10 — ID generation

The entity previously used `GenerationType.SEQUENCE` with allocationSize 20; after XML migration it uses IDENTITY.

**Answer:** This is not just a syntax change; generation behavior, schema, batching, and performance can change. Preserve the matching metadata or actively perform a migration.

### Exercise 11 — Schema generation

XML `<column name="price"/>` is changed to `<column name="unit_price"/>`, while production DB still has `price`.

**Answer:** Schema migration and an appropriate rollout are needed; XML does not rename columns automatically.

### Exercise 12 — Default listener

A listener should apply to most entities without annotating every class.

**Hint:** XML `persistence-unit-defaults/entity-listeners`; specify exclusions and callback timing.

### Exercise 13 — Multiple persistence units

`catalogPU` and `billingPU` need different mapping files.

**Hint:** Declare separate mapping-files per unit and avoid mixing up EntityManagerFactories.

### Exercise 14 — XML-only static metamodel

The JPA runtime loads the XML-only entity successfully, yet the annotation processor does not generate `Product_`.

**Answer:** Runtime metadata and the code-generation toolchain are not the same; use a generator supporting XML or an alternative Criteria strategy.

### Exercise 15 — Migration complete?

A unit test instantiates Product and calls getters successfully.

**Answer:** Not yet. Persistence unit bootstrap, persist/find/update/JPQL/constraint tests against a real DB are required.

### Exercise 16 — Hibernate extension

Product uses provider-specific `@Formula`. The team wants standard JPA XML-only.

**Answer:** Do not assume every extension has a portable XML equivalent. Retain the extension or use the corresponding model/provider API and document the vendor dependency.

### Exercise 17 — Access strategy

JPA annotations are on getters, yet XML chooses `access="FIELD"`.

**Answer:** Mapping semantics may change; choose field/property access deliberately and verify all attributes.

### Exercise 18 — Named queries and entity names

JPQL `SELECT p FROM Product p` used to work; new XML declares a different entity name.

**Answer:** Queries may need updating. JPQL uses JPA entity names, not SQL table names.

### Exercise 19 — Multi-environment project

The team wants one XML for development and one XML for production to use different table names.

**Hint:** Do this only if truly needed and covered by separate packaging/configuration tests. Usually keeping uniform schema naming and swapping datasources/connections is more maintainable.

### Exercise 20 — Choosing hybrid or XML-only

A project has 60 entities with stable annotations; only 2 entities need table/column overrides for legacy integration.

**Hint:** A scoped hybrid override is easier to manage than migrating all 60 entities to XML-only.

## 40. Self-check questions

**1. In what standard forms can JPA mapping metadata be declared?**

Java annotations and `orm.xml` XML mapping metadata; they can be combined following proper rules.

**2. Is `persistence.xml` the same as `orm.xml`?**

No. One bootstraps the persistence unit; the other defines entity mapping metadata.

**3. What annotation corresponds to `<entity>`?**

`@Entity`.

**4. What annotation corresponds to `<id>`?**

`@Id`.

**5. Which annotation corresponds to `<many-to-one>`?**

`@ManyToOne`.

**6. What is `<join-column>` used to declare?**

Join/foreign key column details for a relationship.

**7. Can a class without `@Entity` be mapped via XML?**

Yes, if the class meets JPA requirements and is declared in the appropriate XML metadata/persistence unit.

**8. Do annotations vs XML change the EntityManager API?**

No. The same provider/API operates on the effective mapping.

**9. When are annotations usually more suitable?**

When owning source classes, mappings are stable, and you want code and metadata close together.

**10. When is XML advantageous?**

When separating metadata from sources, mapping classes inconvenient to edit, or intentionally overriding mappings.

**11. What is hybrid mapping?**

Combining annotations as the primary source with XML supplementing/overriding selected metadata.

**12. Can an XML override make the effective table differ from `@Table`?**

Yes, per the corresponding XML/annotation metadata rules.

**13. Should `metadata-complete` be enabled just to rename one column?**

No; a partial override is usually more appropriate.

**14. What is entity-level `metadata-complete` for?**

Specifies XML-complete metadata for that entity within JPA's scope.

**15. What is the scope of `xml-mapping-metadata-complete`?**

Broader: persistence-unit level for XML mapping metadata.

**16. Are non-mapping JPA/framework annotations automatically disabled by `metadata-complete`?**

No. It is not a switch disabling all annotations/frameworks.

**17. What does `access="FIELD"` in XML mean?**

Persistent state is mapped using field access.

**18. Why can switching between FIELD and PROPERTY cause errors?**

The provider reads/writes different members and may require different getters/setters.

**19. Do `mappedBy` and `mapped-by` point to a DB column or a Java attribute?**

The Java persistent attribute on the owning side of the relationship.

**20. When converting annotations to XML, must cascade and fetch be preserved?**

Yes, to keep semantics unchanged.

**21. Does `@Version` have an XML equivalent?**

Yes, `<version name="...">`.

**22. What must be done when using XML-only with IDENTITY?**

Declare `<generated-value strategy="IDENTITY"/>` appropriately on the ID mapping and verify schema/database.

**23. Does `@Column(nullable=false)` automatically run a production migration?**

No.

**24. Does editing `orm.xml` automatically update a running EntityManagerFactory?**

Do not assume so; usually requires rebuild/restart/rebootstrap.

**25. Should `drop-and-create` be used on a production DB to test mappings?**

No, as it can cause data loss.

**26. Does portability depend on annotation/XML syntax or feature semantics?**

Depends on whether standard or provider-specific features are used, not merely the syntax form.

**27. Does every Hibernate annotation have a standard JPA `orm.xml` tag equivalent?**

No.

**28. When is mapping testing truly meaningful?**

Bootstrapping EntityManagerFactory, CRUD round-trips, and schema/relationship/transaction tests against an appropriate DB.

**29. What does the JPA metamodel help verify?**

Which managed entities and attribute/type mappings the provider recognized after bootstrap.

**30. When using XML, what is the biggest refactoring risk?**

Class/field names in XML are strings and can drift out of sync when Java code is renamed.

**31. Do JPQL queries use table names or entity names?**

JPA entity and persistent attribute names, not SQL table/column names directly.

**32. Does XML replace database constraints?**

No.

**33. Does an XML default schema create that schema automatically?**

No; proper schema/migrations and database privileges are needed.

**34. Why inspect both annotations and `orm.xml` when debugging hybrid mappings?**

Because XML overrides can make effective mapping differ from source annotations.

**35. What is the practical choice for most new projects that own their entities?**

Start with annotations; add XML only when there is a concrete benefit and sufficient tests.

## 41. Real-world scenario: migrating metadata of a legacy catalog

A company has a long-standing catalog database:

```text
Database:
  LEGACY_PRODUCT_ITEM
    PROD_ID
    PROD_CODE
    UNIT_PRICE
    CAT_REF
    ROW_VERSION

Java:
  Product
    id
    sku
    price
    category
    version
```

The team wants to adopt JPA without domain code importing Jakarta Persistence. Meanwhile, two applications share the same Java module:

- `catalog-read-service`: read-only.
- `catalog-admin-service`: read and update.

### 41.1. Proposed mapping module

```text
catalog-domain/
  Product.java
  Category.java

catalog-persistence/
  src/main/resources/META-INF/
    persistence.xml
    orm.xml
  repository + integration tests

catalog-app/
  application service + HTTP API
```

XML maps existing table/column names, for example:

```xml
<entity class="com.example.catalog.Product" access="FIELD">
    <table name="LEGACY_PRODUCT_ITEM"/>

    <attributes>
        <id name="id">
            <column name="PROD_ID"/>
        </id>

        <basic name="sku">
            <column name="PROD_CODE" length="50"/>
        </basic>

        <basic name="price">
            <column name="UNIT_PRICE"
                    precision="14" scale="2"/>
        </basic>

        <many-to-one name="category" fetch="LAZY">
            <join-column name="CAT_REF"/>
        </many-to-one>

        <version name="version">
            <column name="ROW_VERSION"/>
        </version>
    </attributes>
</entity>
```

### 41.2. Why is XML beneficial in this case?

- Java domain classes remain largely decoupled from persistence-specific naming.
- Legacy DDL has cryptic column names isolated inside the mapping.
- A database column rename does not force adding annotations to the domain.
- Admin and read services can share the model and mapping contract if the schema is shared.

### 41.3. What to safeguard

- Legacy schemas often have many constraints/triggers.
- Some relationships may lack actual FKs.
- ID generation may be controlled by the legacy system.
- Native SQL writers may still modify data outside JPA.
- Optimistic versioning is only effective if all update paths cooperate.
- Read and admin services must agree on entity name/field semantics.
- Mapping XML must be packaged properly for each persistence unit.
- Migrations must have their own process.

### 41.4. When is hybrid better than XML-only in the same scenario?

If the domain module already has `@Entity`/`@Id` and stable relationships, differing only in legacy database table/column naming, keeping annotations and overriding selected metadata in XML can lower conversion cost.

### 41.5. When should domain and persistence entities be completely separated?

If the domain model needs records/immutable types or lifecycles incompatible with JPA entity requirements, trying to use `orm.xml` to "map directly" adds complexity. A JPA-mapped persistence adapter class converted to/from domain objects can be cleaner.

## 42. Scenario recommendation table

| Scenario | Usually suitable choice | What to watch |
| --- | --- | --- |
| New CRUD app, 10–50 entities | **Annotations** | Easy refactoring, separate SQL migrations |
| Team owns all entity classes | **Annotations** | Avoid redundant XML metadata |
| A few columns/tables need overriding | **Hybrid** | Test effective mapping; avoid unnecessary `metadata-complete` |
| Domain POJOs must not add JPA annotations | **XML-only** | Verify JPA entity requirements |
| Legacy DB with awkward table/column names, heavy mapping | **XML or hybrid** | Explicit names, schema tests |
| Multiple deploy environments with identical schema | **Annotations or fixed XML** | Typically only swap datasource/properties |
| Multiple persistence units with differing mappings | **Structured XML/hybrid** | Mapping files per unit, avoid wrong EMF |
| Complex entity inheritance/relations | **Depends on team** | Mapping tests especially critical |
| Provider-specific features | **Provider-supported approach** | Do not assume portable JPA |
| Gradual annotation-to-XML migration | **Temporary hybrid** | Track ownership and `metadata-complete` |
| Need to change production schema | **Migration** | Annotations/XML do not replace DDL deployment |
| Need runtime metadata swap without restart | **Not a default option** | EMF requires rebootstrap |

## 43. Project organization principles

### 43.1. One entity, one primary mapping source

When annotation-first, keep most metadata in Java and use XML only for specific overrides. When XML-first, define XML-complete boundaries clearly and avoid unnecessary JPA annotations.

### 43.2. Mapping files have clear ownership

Each XML mapping file should have a defined maintainer, module, and persistence unit. Avoid one shared file holding catalog, billing, and HR entities without reason.

### 43.3. Metadata changes always require integration tests

POJO unit tests cannot verify SQL mappings. CI builds must bootstrap runtime mappings and operate against an appropriate schema.

### 43.4. Migrations are reviewed alongside metadata

A PR changing `@Column` or `<column>` should answer:

- Does the DB schema change?
- Which migration creates/alters the column?
- Will multiple app versions run concurrently during deployment?
- Does old data need migrating?
- Do indexes/FKs/constraints need updating?

### 43.5. Do not hide provider defaults

When behavior matters for correctness, declare it explicitly instead of relying on obscure defaults. For example: fetch strategy, `mappedBy`, optimistic version, generated ID sequence, nullable constraints, and join columns.

### 43.6. Keep XML readable

Split files by module/aggregate when appropriate, keep class names consistent, avoid copy-pasting verbose metadata blocks, and do not embed business workflows into mapping files.

## 44. Conclusion

**Annotations and `orm.xml` are two standard ways to supply JPA mapping metadata at runtime.** They share the same entity lifecycle, `EntityManager`, JPQL, Criteria API, and transaction semantics. The core difference lies in **where information lives, how it is organized, and override capability**, not in "JPA interacting with the database via two different engines."

Key takeaways:

1. **Annotation-first** is a sensible default for apps owning their Java entity classes that value co-located mappings and frequent refactoring.
2. **XML-only** fits when decoupling JPA metadata from classes or mapping POJOs inconvenient to edit, provided they meet JPA entity requirements.
3. **Hybrid** helps for targeted overrides, yet requires understanding precedence and avoiding conflicting "two sources of truth."
4. **`metadata-complete` is not a harmless flag.** It excludes JPA annotations within its scope; use it only when XML is truly meant to be the complete metadata source.
5. **`persistence.xml` and `orm.xml` have separate roles.** Place files on the right classpath and verify the persistence unit loaded the resource.
6. **Field/property access, IDs, relationships, fetch, cascade, version, and converters** must preserve semantics if only changing declaration format.
7. **Metadata is not a migration.** Actual table/column/FK names must be managed by an appropriate schema/DDL pipeline.
8. **Provider-specific features do not become portable** merely by moving them into XML.
9. **Runtime metamodel and integration tests** are practical ways to verify effective mappings, especially when annotations and XML coexist.
10. **Pick the most maintainable solution for your real context**: minimal duplication, clear ownership, testable, and without hiding rules that affect data.

A mature JPA project does not choose annotations or XML out of dogma. What matters is establishing **a mapping contract consistent with the Java model, database schema, and transaction requirements**, then using annotations, `orm.xml`, or a controlled combination to uphold that contract across releases and deployments.
