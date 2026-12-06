# Migrating Legacy Code from javax.persistence to jakarta.persistence

When upgrading a legacy Hibernate/JPA application to the Jakarta platform, the most visible change is that the Persistence API package moves from `javax.persistence` to `jakarta.persistence`. For example, the `@Entity` annotation was previously imported from `javax.persistence.Entity`; with Jakarta Persistence, it comes from `jakarta.persistence.Entity`.

This is not merely a cosmetic rename. The two packages define **two different sets of Java types**. An entity compiled against `javax.persistence.Entity` does not become a Jakarta entity just because a newer Hibernate is present at runtime. A Jakarta provider looks for the `jakarta.persistence.Entity` annotation, while old bytecode still references `javax.persistence.Entity`.

Therefore, migration requires synchronizing source imports, the dependency graph, XML descriptors, property names, and integration libraries. You must also distinguish Java packages that remain part of Java SE, such as `javax.sql` or `javax.naming`, so you do not replace everything blindly.

This lesson belongs to the **Upgrade and Compatibility** chapter of the *Data Persistence Relational Access ORM Hibernate* module. The focus is on migrating legacy code from the Java EE/JPA namespace to Jakarta Persistence when upgrading Hibernate and related frameworks.

## 1. Why Did the Namespace Change?

In earlier Java EE releases, many specification APIs used packages starting with `javax.*`. After transferring Java EE to the Eclipse Foundation, the platform was renamed Jakarta EE.

Starting with **Jakarta EE 9**, Jakarta EE APIs moved to the `jakarta.*` namespace. Jakarta Persistence is one of the specifications that made this change:

~~~text
Java EE / JPA 2.x:
  javax.persistence.Entity
  javax.persistence.EntityManager
  javax.persistence.Persistence

Jakarta EE / Jakarta Persistence 3.x:
  jakarta.persistence.Entity
  jakarta.persistence.EntityManager
  jakarta.persistence.Persistence
~~~

Class/interface names generally remained the same, while the package changed. In Java, the package is part of the binary name. Thus:

~~~text
javax.persistence.Entity
jakarta.persistence.Entity
~~~

are two distinct types, not aliases of each other.

### Impact on the Application

- Legacy source code needs updated imports.
- Legacy bytecode must be recompiled against the Jakarta API.
- Dependencies must provide the right Jakarta API version.
- The Hibernate/JPA provider must support the new namespace.
- XML descriptors must use the matching schema/namespace.
- Integration libraries and annotation processors must be compatible.
- Some JPA property names have a new prefix.

**Changing only imports while keeping Hibernate 5/JPA 2 dependencies will not produce a complete migration.**

## 2. Version Milestones to Understand

| Legacy stack | Jakarta stack |
| --- | --- |
| Java EE 8 | Jakarta EE 8 still keeps the `javax` namespace |
| JPA 2.2 | Jakarta Persistence 3.0 and later |
| `javax.persistence.*` | `jakarta.persistence.*` |
| Hibernate ORM 5.x | Hibernate ORM 6.x/7.x |
| Spring Framework 5 / Spring Boot 2 | Spring Framework 6 / Spring Boot 3 and later |
| Java EE-era integrations | Jakarta-compatible integrations |

A common point of confusion: **Jakarta EE 8 still uses the `javax` namespace**. The package move started with Jakarta EE 9. Thus, the name "Jakarta EE" does not automatically mean the application already uses `jakarta.*`.

Hibernate ORM 6 is a major step to Jakarta Persistence. Hibernate 5.6 still belongs to the JPA 2.2/`javax.persistence` generation. Minor versions of Hibernate 6/7 may support different Jakarta Persistence versions; check the compatibility matrix and BOM of the target stack.

### Do Not Upgrade Only One Library

An application typically includes all of:

- JDK.
- Spring Boot/Spring Framework or Jakarta EE application server.
- Hibernate ORM.
- Jakarta Persistence API.
- JTA/transaction manager.
- Bean Validation/Hibernate Validator.
- Servlet/JAX-RS/CDI if applicable.
- JDBC driver.
- JPA metamodel generator.
- QueryDSL, Envers, Search, auditing, and integration libraries.

These components must share the same namespace ecosystem. Upgrading Hibernate while leaving validation or transaction integration on legacy versions can cause compile errors or runtime linkage errors.

## 3. Namespace Migration Is Binary-Incompatible

Consider a legacy entity:

~~~java
import javax.persistence.Entity;
import javax.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;
}
~~~

After compilation, the bytecode contains annotation descriptors referencing:

~~~text
Ljavax/persistence/Entity;
Ljavax/persistence/Id;
~~~

Jakarta Hibernate looks for:

~~~text
Ljakarta/persistence/Entity;
Ljakarta/persistence/Id;
~~~

The class names are identical, but the descriptors differ. The provider does not automatically treat the old annotation as the new one.

This means:

1. You cannot simply swap dependencies at runtime and expect old bytecode to work.
2. Source code must be recompiled with Jakarta imports.
3. Internal modules containing entities must also be rebuilt.
4. Third-party JARs compiled only against the `javax` API need a Jakarta-compatible release or must be replaced/migrated.
5. Avoid placing both APIs in the same classloader expecting them to be compatible.

## 4. Common JPA Import Mapping Table

| Old namespace | New namespace |
| --- | --- |
| `javax.persistence.Entity` | `jakarta.persistence.Entity` |
| `javax.persistence.Table` | `jakarta.persistence.Table` |
| `javax.persistence.Id` | `jakarta.persistence.Id` |
| `javax.persistence.GeneratedValue` | `jakarta.persistence.GeneratedValue` |
| `javax.persistence.GenerationType` | `jakarta.persistence.GenerationType` |
| `javax.persistence.Column` | `jakarta.persistence.Column` |
| `javax.persistence.ManyToOne` | `jakarta.persistence.ManyToOne` |
| `javax.persistence.OneToMany` | `jakarta.persistence.OneToMany` |
| `javax.persistence.ManyToMany` | `jakarta.persistence.ManyToMany` |
| `javax.persistence.OneToOne` | `jakarta.persistence.OneToOne` |
| `javax.persistence.JoinColumn` | `jakarta.persistence.JoinColumn` |
| `javax.persistence.JoinTable` | `jakarta.persistence.JoinTable` |
| `javax.persistence.Embedded` | `jakarta.persistence.Embedded` |
| `javax.persistence.Embeddable` | `jakarta.persistence.Embeddable` |
| `javax.persistence.EmbeddedId` | `jakarta.persistence.EmbeddedId` |
| `javax.persistence.Version` | `jakarta.persistence.Version` |
| `javax.persistence.Transient` | `jakarta.persistence.Transient` |
| `javax.persistence.Enumerated` | `jakarta.persistence.Enumerated` |
| `javax.persistence.EnumType` | `jakarta.persistence.EnumType` |
| `javax.persistence.Temporal` | `jakarta.persistence.Temporal` |
| `javax.persistence.TemporalType` | `jakarta.persistence.TemporalType` |
| `javax.persistence.AttributeConverter` | `jakarta.persistence.AttributeConverter` |
| `javax.persistence.Converter` | `jakarta.persistence.Converter` |
| `javax.persistence.PrePersist` | `jakarta.persistence.PrePersist` |
| `javax.persistence.PostLoad` | `jakarta.persistence.PostLoad` |
| `javax.persistence.EntityManager` | `jakarta.persistence.EntityManager` |
| `javax.persistence.EntityManagerFactory` | `jakarta.persistence.EntityManagerFactory` |
| `javax.persistence.Persistence` | `jakarta.persistence.Persistence` |
| `javax.persistence.TypedQuery` | `jakarta.persistence.TypedQuery` |
| `javax.persistence.Query` | `jakarta.persistence.Query` |
| `javax.persistence.criteria.CriteriaBuilder` | `jakarta.persistence.criteria.CriteriaBuilder` |
| `javax.persistence.metamodel.SingularAttribute` | `jakarta.persistence.metamodel.SingularAttribute` |
| `javax.persistence.PersistenceException` | `jakarta.persistence.PersistenceException` |
| `javax.persistence.LockModeType` | `jakarta.persistence.LockModeType` |
| `javax.persistence.PersistenceContext` | `jakarta.persistence.PersistenceContext` |
| `javax.persistence.PersistenceUnit` | `jakarta.persistence.PersistenceUnit` |

Most type names and method names stay unchanged. The change is primarily the package; however, behavioral differences between JPA 2.2 and Jakarta Persistence 3.x still need to be checked against the specification/version.

## 5. Entity Example Before and After Migration

### Before: JPA 2.2

~~~java
package com.example.store.domain;

import javax.persistence.Column;
import javax.persistence.Entity;
import javax.persistence.GeneratedValue;
import javax.persistence.GenerationType;
import javax.persistence.Id;
import javax.persistence.Table;
import javax.persistence.Version;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Version
    private long version;

    protected Product() {
    }
}
~~~

### After: Jakarta Persistence

~~~java
package com.example.store.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Version
    private long version;

    protected Product() {
    }
}
~~~

Entity names, tables, columns, identifier strategies, and fields do not need to change solely because of the namespace. The database schema does not automatically change due to package import changes.

### Entity Inheritance and Embedded Types

Imports must be migrated across all entity types, not only root entities:

~~~java
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
~~~

An embedded object or mapped superclass can still be ignored by the provider if its annotations come from the legacy namespace.

## 6. Updating Maven Dependencies

With JPA 2.2 and Hibernate 5.x, legacy projects often have dependencies like:

~~~xml
<dependency>
    <groupId>javax.persistence</groupId>
    <artifactId>javax.persistence-api</artifactId>
    <version>2.2</version>
</dependency>

<dependency>
    <groupId>org.hibernate</groupId>
    <artifactId>hibernate-core</artifactId>
    <version>5.6.x</version>
</dependency>
~~~

When moving to Hibernate ORM 6.x, coordinates are typically:

~~~xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-core</artifactId>
    <version>6.6.x.Final</version>
</dependency>

<dependency>
    <groupId>jakarta.persistence</groupId>
    <artifactId>jakarta.persistence-api</artifactId>
    <version>3.1.x</version>
</dependency>
~~~

The versions here illustrate the artifact generation, not a recommendation to pin a specific patch. With Spring Boot, let the BOM manage versions rather than manually specifying an incompatible set of versions.

### When Using Spring Boot

Typically keep the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
~~~

Update the parent/BOM to a suitable Spring Boot 3 version so the framework manages Hibernate/Jakarta dependencies.

**Do not add an arbitrary Jakarta Persistence version to override the BOM** unless you have verified the compatibility matrix.

### Remove the Legacy API

After migration, there should be no compile/runtime dependency on:

~~~xml
<dependency>
    <groupId>javax.persistence</groupId>
    <artifactId>javax.persistence-api</artifactId>
</dependency>
~~~

If another library pulls this API transitively, find the offending dependency and upgrade/replace it. Do not simply exclude it blindly if the library is still compiled against `javax` types.

## 7. Not All Dependency Coordinates Change by the Same Rule

| Purpose | Old | New |
| --- | --- | --- |
| JPA API | `javax.persistence:javax.persistence-api` | `jakarta.persistence:jakarta.persistence-api` |
| Hibernate ORM core | `org.hibernate:hibernate-core` in Hibernate 5.x | `org.hibernate.orm:hibernate-core` in Hibernate 6+ |
| Bean Validation API | `javax.validation:validation-api` | `jakarta.validation:jakarta.validation-api` |
| Hibernate Validator | 6.x generation uses javax | 7+ generation uses Jakarta |
| JTA API | `javax.transaction:javax.transaction-api` | `jakarta.transaction:jakarta.transaction-api` |
| Servlet API | `javax.servlet:javax.servlet-api` | `jakarta.servlet:jakarta.servlet-api` |

Exact coordinates and versions depend on the target platform. An application server may provide APIs at runtime; scope/dependency declarations should follow server guidance.

Do not assume every artifact with `javax` in its name must change, or that every `jakarta` artifact is compatible with every Hibernate version.

## 8. Gradle Dependencies

A legacy Gradle project might declare:

~~~groovy
dependencies {
    implementation "javax.persistence:javax.persistence-api:2.2"
    implementation "org.hibernate:hibernate-core:5.6.15.Final"
}
~~~

Example Jakarta setup with Hibernate 6.x, if managing versions manually:

~~~groovy
dependencies {
    implementation "jakarta.persistence:jakarta.persistence-api:3.1.0"
    implementation "org.hibernate.orm:hibernate-core:6.6.0.Final"
}
~~~

These illustrate coordinates; use release versions confirmed to be compatible. With the Spring Boot Gradle plugin/BOM, prefer:

~~~groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-data-jpa"
}
~~~

### Inspect the Dependency Graph

Maven:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=javax.persistence:javax.persistence-api
mvn dependency:tree -Dincludes=jakarta.persistence:jakarta.persistence-api
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency javax.persistence-api --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.persistence-api --configuration runtimeClasspath
~~~

The goal is to understand **what is pulling in the old API**, rather than only looking at the direct build file. An old dependency can transitively pull JPA 2.2 onto the classpath even after source code imports have changed.

## 9. Do Not Blindly Replace All javax References

This is one of the most common migration mistakes.

Jakarta EE moved its specification packages to `jakarta.*`, but many `javax.*` packages remain Java SE APIs or APIs outside that namespace migration.

| Package | Action |
| --- | --- |
| `javax.persistence` | Change to `jakarta.persistence` |
| `javax.transaction` (JTA) | Change to `jakarta.transaction` when migrating JTA API |
| `javax.validation` | Change to `jakarta.validation` |
| `javax.servlet` | Change to `jakarta.servlet` when migrating Servlet API |
| `javax.inject` | Use `jakarta.inject` if migrating to Jakarta Inject |
| `javax.enterprise` | Use `jakarta.enterprise` if migrating CDI |
| `javax.ws.rs` | Use `jakarta.ws.rs` if migrating Jakarta REST |
| `javax.xml.bind` | Use `jakarta.xml.bind` when migrating JAXB |
| `javax.annotation` (Common Annotations) | Check the corresponding API; usually moves to `jakarta.annotation` |
| `javax.sql` | Keep; Java SE |
| `javax.naming` | Keep; Java SE |
| `javax.crypto` | Keep; Java SE |
| `javax.net.ssl` | Keep; Java SE |
| `javax.xml.parsers` | Keep; Java SE |
| `javax.annotation.processing` | Keep; Java compiler API |
| `javax.transaction.xa` | Keep; Java SE XA API |

This list covers common cases and does not replace checking individual types. For example, `javax.transaction` (JTA) and `javax.transaction.xa` do not migrate the same way: the XA package belongs to Java SE and retains the `javax` namespace.

### Important Example: DataSource

This code remains valid after migration:

~~~java
import javax.sql.DataSource;
~~~

Do not change it to `jakarta.sql.DataSource` because that package is not part of the Jakarta Persistence API.

Similarly:

~~~java
import javax.naming.InitialContext;
import javax.crypto.Cipher;
import javax.net.ssl.SSLContext;
~~~

remain Java SE packages.

### Safe Rule

Do not run repository-wide search-and-replace for the string `javax.`. Replace according to the identified package/specification list, then compile and review imports.

## 10. JTA Transaction API

If legacy code uses JTA:

~~~java
import javax.transaction.Transactional;
import javax.transaction.UserTransaction;
import javax.transaction.TransactionManager;
~~~

In a Jakarta stack, the corresponding API is typically:

~~~java
import jakarta.transaction.Transactional;
import jakarta.transaction.UserTransaction;
import jakarta.transaction.TransactionManager;
~~~

However, if using the Spring transaction annotation:

~~~java
import org.springframework.transaction.annotation.Transactional;
~~~

then **keep** this import. This is a Spring annotation, not a JTA annotation.

| Annotation | Belongs to |
| --- | --- |
| `jakarta.transaction.Transactional` | Jakarta Transactions |
| `org.springframework.transaction.annotation.Transactional` | Spring transaction abstraction |

A method may run under a Spring transaction manager or a JTA transaction manager depending on configuration. Choose the right annotation and transaction integration; changing the namespace does not configure the transaction manager by itself.

## 11. Bean Validation API Related to Entities

JPA applications often place validation annotations on entities:

~~~java
import javax.validation.constraints.NotBlank;
import javax.validation.constraints.Size;
~~~

When migrating to Jakarta Validation:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
~~~

Example:

~~~java
@Entity
public class Customer {

    @Id
    private Long id;

    @NotBlank
    @Size(max = 120)
    private String name;
}
~~~

You must upgrade to a Jakarta-compatible Bean Validation provider, such as Hibernate Validator from the appropriate Jakarta generation. If you keep an old Validator using `javax.validation`, the new provider may not recognize the constraints.

Also check whether the validation dependency is managed by the Spring Boot BOM or the application server.

## 12. Common Annotations and Lifecycle Hooks

Legacy code may use:

~~~java
import javax.annotation.PostConstruct;
import javax.annotation.PreDestroy;
~~~

In Jakarta Common Annotations, the corresponding package is:

~~~java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
~~~

These are not JPA lifecycle callbacks. JPA callbacks remain in:

~~~java
import jakarta.persistence.PrePersist;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PreUpdate;
~~~

| Annotation | Meaning |
| --- | --- |
| `jakarta.annotation.PostConstruct` | Container/framework lifecycle callback |
| `jakarta.persistence.PostLoad` | Entity lifecycle callback after load |
| `jakarta.persistence.PrePersist` | Entity callback before persist |
| `jakarta.persistence.PreUpdate` | Entity callback before update |

Additionally, `javax.annotation.processing` belongs to the Java compiler API and keeps its namespace. Do not change all imports starting with `javax.annotation` without checking the specific type.

## 13. Updating persistence.xml

Legacy applications may have `META-INF/persistence.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="http://xmlns.jcp.org/xml/ns/persistence"
    version="2.2">
    <persistence-unit name="storePU">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    </persistence-unit>
</persistence>
~~~

With Jakarta Persistence 3.0, the namespace/schema moves to the Jakarta XML namespace:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
    version="3.0">

    <persistence-unit name="storePU">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    </persistence-unit>
</persistence>
~~~

If targeting Jakarta Persistence 3.1/3.2, use the corresponding version/schema supported by the specification and provider. Do not copy version 3.0 blindly for every target stack.

### What Usually Stays the Same?

- Persistence unit name, e.g., `storePU`.
- Hibernate provider class name, if that version still uses that class.
- Entity class names.
- Table/column mappings.
- JDBC URL/user/password values.
- Hibernate-specific properties, unless there are separate breaking changes.

Still, inspect the entire descriptor and schema version; an old XML namespace can cause incorrect validation/bootstrap.

## 14. Updating orm.xml

If using XML mapping instead of annotations, the descriptor also needs the matching Jakarta namespace/schema.

Example Jakarta ORM XML skeleton:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence/orm
        https://jakarta.ee/xml/ns/persistence/orm/orm_3_0.xsd"
    version="3.0">

    <entity class="com.example.store.Product">
        <table name="products"/>
    </entity>
</entity-mappings>
~~~

This example is for ORM XML 3.0; use the schema version matching your Jakarta Persistence target.

If the project uses `hibernate.cfg.xml` or Hibernate-specific `hbm.xml`, those are Hibernate configuration/mapping formats, not all of which use the persistence XML namespace. Do not change the schema/DOCTYPE of Hibernate-specific files using JPA XML rules.

## 15. JPA Property Names and Prefixes

Some legacy standard JPA property names began with `javax.persistence.*`. In Jakarta Persistence, the corresponding prefix moves to `jakarta.persistence.*`.

| Old | Jakarta |
| --- | --- |
| `javax.persistence.jdbc.driver` | `jakarta.persistence.jdbc.driver` |
| `javax.persistence.jdbc.url` | `jakarta.persistence.jdbc.url` |
| `javax.persistence.jdbc.user` | `jakarta.persistence.jdbc.user` |
| `javax.persistence.jdbc.password` | `jakarta.persistence.jdbc.password` |
| `javax.persistence.schema-generation.database.action` | `jakarta.persistence.schema-generation.database.action` |
| `javax.persistence.validation.mode` | `jakarta.persistence.validation.mode` |

Example property map:

~~~java
Map<String, Object> properties = new HashMap<>();

properties.put(
    "jakarta.persistence.jdbc.url",
    jdbcUrl
);

properties.put(
    "jakarta.persistence.jdbc.user",
    username
);
~~~

Hibernate properties such as `hibernate.show_sql`, `hibernate.format_sql`, or `hibernate.jdbc.batch_size` still carry the `hibernate.*` prefix. Do not mechanically replace every string starting with `javax.`.

If Spring Boot configures the datasource via `spring.datasource.*`, those keys belong to Spring Boot and do not change to `jakarta.persistence.*`.

## 16. Do JPQL, HQL, and Database Schema Have to Change?

Namespace migration alone **does not require** changing JPQL entity names or table/column names.

~~~java
List<Product> products = entityManager.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getResultList();
~~~

The JPQL query does not contain the `javax.persistence` package, so it does not need to change solely for the namespace.

Similarly:

- `@Table(name = "products")` stays the same.
- `@Column(name = "created_at")` stays the same.
- Persistence unit names stay the same.
- SQL table/column names do not change automatically.
- Database data is not automatically converted.

However, if upgrading Hibernate 5 to 6/7 at the same time, there may be changes in the HQL parser, type system, SQL generation, dialect, identifier handling, and schema tooling. Separate the namespace migration from the provider upgrade so you can pinpoint the cause when tests fail.

## 17. JPA Criteria API and Metamodel

Criteria imports also change packages:

~~~java
import javax.persistence.criteria.CriteriaBuilder;
import javax.persistence.criteria.CriteriaQuery;
import javax.persistence.criteria.Root;
~~~

becomes:

~~~java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
~~~

Static metamodel types also move:

~~~java
import jakarta.persistence.metamodel.SingularAttribute;
~~~

If using a generated metamodel:

~~~java
criteria.where(
    builder.equal(root.get(Product_.sku), sku)
);
~~~

the annotation processor must be compatible with Jakarta Persistence. If an old processor generates source based on `javax.persistence.metamodel`, the build may fail or generate incompatible sources.

Check:

- Hibernate metamodel generator version.
- Jakarta-compatible QueryDSL JPA artifacts/classifiers.
- Annotation processor path.
- Generated source directories.
- Incremental build cache.
- IDE annotation processing settings.

After replacing the processor, run the project's standard clean build so no stale generated sources remain. Do not edit generated classes manually.

## 18. QueryDSL and Integration Libraries

Not only entity sources need migrating. Libraries whose APIs accept/return JPA types also need Jakarta-compatible releases.

Examples to audit:

- QueryDSL JPA.
- Hibernate Envers.
- Hibernate Search.
- Spring Data JPA.
- Auditing libraries.
- Repository extensions.
- JPA metamodel generators.
- Migration/test libraries that use `EntityManager`.
- Custom framework modules containing annotations or metamodel types.

A library might compile because both APIs are on the classpath yet still fail to interoperate with the Jakarta provider if it uses `javax.persistence.EntityManager`.

Check the release notes and artifact variant of each integration. Do not rely solely on the library's package name.

## 19. Spring Boot 2 to Spring Boot 3

If the application uses Spring Boot 2, migrating the JPA namespace typically accompanies a major upgrade:

| Spring Boot 2.x | Spring Boot 3.x |
| --- | --- |
| Java 8/11 depending on release | Java 17 baseline |
| Spring Framework 5 | Spring Framework 6 |
| Hibernate 5.x typically managed | Hibernate 6.x per BOM |
| JPA 2.2 / `javax` | Jakarta Persistence |
| Servlet `javax` in legacy stack | Jakarta Servlet |
| Bean Validation `javax` | Jakarta Validation |

The table provides general guidance; check the Java requirements and dependency versions of the exact Spring Boot release.

In Spring Boot, you typically keep the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
~~~

Change the parent/BOM to the appropriate Spring Boot 3 version so the framework manages Hibernate/Jakarta dependencies. Do not keep Spring Framework 5 with a new Hibernate/Jakarta stack without a compatibility plan. Spring Data JPA and transaction integration must belong to the matching release train.

## 20. Java Version Is Part of the Migration Plan

The Jakarta namespace and the JDK baseline are two related but distinct changes.

For example, Spring Boot 3 requires Java 17. A project may need to upgrade:

- Compiler source/target or `--release`.
- Maven/Gradle toolchain.
- CI JDK image.
- Runtime container image.
- Test JDK.
- Application server/Jakarta runtime.
- Build plugins and annotation processors.

Maven compiler:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Gradle toolchain:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

These examples only apply if the target stack requires Java 17; other Hibernate/Spring releases may have a different baseline. Use the framework's release documentation as the authoritative source.

## 21. Application Servers and Provided APIs

If deploying to a Jakarta EE application server, the server may provide the Persistence API, transaction manager, validation provider, and other services.

In that case:

- Use the namespace/version supported by the server.
- Avoid bundling extra API JARs that conflict with the server.
- Mark dependencies according to deployment guidance (e.g., `provided` scope where appropriate).
- Do not bring an incompatible Hibernate version if the server manages Hibernate.
- Check classloader isolation and server module policy.

An application running on a Java EE 8/Jakarta EE 8 server may still require `javax.persistence`. Do not change packages solely because the server is named Jakarta EE 8.

## 22. Why Not Leave Both javax and jakarta APIs Together?

During a transition, the classpath can accidentally contain:

~~~text
javax.persistence-api-2.2.jar
jakarta.persistence-api-3.x.jar
hibernate-core-5.x.jar
hibernate-core-6.x.jar
~~~

This is a sign that the dependency graph is not yet unified.

Consequences:

- Source imports compile against the wrong API.
- An old library returns `javax.persistence.EntityManager` while new code expects `jakarta.persistence.EntityManager`.
- The provider does not recognize annotations from the other namespace.
- `ClassCastException` or `NoClassDefFoundError` at runtime.
- The container classloader picks a different class than expected.
- Multiple providers compete during bootstrap.

The two APIs may coexist in certain deliberately designed bridge scenarios, but they are **not automatically compatible**. Do not keep both just to silence compile errors.

## 23. Finding Old Imports in Source

Search the entire repository for packages needing migration:

~~~bash
rg -n "javax\\.persistence" src
rg -n "javax\\.transaction" src
rg -n "javax\\.validation" src
rg -n "javax\\.annotation" src
~~~

In a multi-module project, search submodules, test sources, generated sources, and shared libraries as well. Adjust paths to match the repository layout.

Do not replace every `javax.annotation` match: distinguish Common Annotations from Java compiler APIs such as `javax.annotation.processing`.

Selective repository-wide search:

~~~bash
rg -n "javax\\.(persistence|transaction|validation|servlet|inject|enterprise|ws\\.rs|xml\\.bind)" .
~~~

The output is a list of candidates for review. Do not run automated replacement before classifying each package.

## 24. Recommended Migration Order

~~~text
1. Capture baseline and confirm existing tests
          |
          v
2. Inventory JDK, framework, provider, and integrations
          |
          v
3. Choose target Jakarta/Hibernate/Spring versions
          |
          v
4. Update BOM and dependency graph
          |
          v
5. Migrate imports and related APIs
          |
          v
6. Update XML descriptors / property keys
          |
          v
7. Upgrade annotation processors and integrations
          |
          v
8. Clean compile and unit tests
          |
          v
9. Integration tests with real DB / test container
          |
          v
10. Smoke test deployment, transactions, and runtime
~~~

Keep each group of changes in its own commit or logical patch so that if an error occurs, you can identify which layer caused it.

## 25. Step 1: Inventory Before Editing

Create a table:

| Component | Current version | Target version | Management source |
| --- | --- | --- | --- |
| JDK | | | Toolchain/CI |
| Spring Boot | | | Parent/BOM |
| Hibernate ORM | | | BOM/dependency |
| Persistence API | | | Provider/platform |
| JTA | | | Framework/server |
| Bean Validation | | | BOM |
| Servlet | | | Server/framework |
| Metamodel generator | | | Annotation processor |
| QueryDSL/Envers | | | BOM/integration |
| JDBC driver | | | App/platform |

Identify who manages each version: Spring Boot BOM, Hibernate BOM, Jakarta EE platform BOM, or app-pinned. Avoid having multiple BOMs override each other without knowing the precedence order.

## 26. Step 2: Upgrade the Dependency Graph

After selecting the target stack:

- Replace Hibernate 5 coordinates with Hibernate 6/7 coordinates if managing the provider directly.
- Use the appropriate Jakarta Persistence API.
- Remove `javax.persistence-api`.
- Update JTA/Validation/Servlet dependencies if required by the framework.
- Update integration libraries.
- Check test scope and annotation processor path.
- Check which APIs the runtime container provides.
- Inspect the dependency tree for `javax` transitive dependencies.

If using Spring Boot, prefer the starter/BOM to keep a compatible dependency set.

## 27. Step 3: Replace Imports by Package

Example:

~~~diff
-import javax.persistence.Entity;
-import javax.persistence.Id;
-import javax.persistence.Table;
+import jakarta.persistence.Entity;
+import jakarta.persistence.Id;
+import jakarta.persistence.Table;
~~~

Do the same for:

- Main sources.
- Test sources.
- Shared domain modules.
- Custom converters.
- Entity listeners.
- Repositories/DAO interfaces.
- Criteria/metamodel code.
- Test fixtures.
- Integration modules.

Do not modify Java SE packages that keep their namespace.

### Annotations Do Not Need Renaming

`@Entity` is still `@Entity`, `@Id` is still `@Id`, and `@ManyToOne` is still `@ManyToOne`. What changes is the package containing the annotation.

## 28. Step 4: Update JPA XML and Property Keys

Review:

- `META-INF/persistence.xml`.
- `META-INF/orm.xml`.
- XML mapping files.
- JPA schema-generation property names.
- JPA JDBC property names.
- Configuration Maps built with string keys.
- Environment variables/properties mapped to JPA keys.

Hibernate-specific `hibernate.*` settings usually keep their names; read the migration guide for settings/provider behaviors that changed independently.

## 29. Step 5: Annotation Processors and Generated Code

If using static metamodels, ensure the processor is Jakarta-compatible. After updating the version:

1. Check the annotation processor dependency.
2. Check the Gradle/Maven processor path.
3. Clean generated source outputs.
4. Rebuild all modules.
5. Confirm generated types import `jakarta.persistence.metamodel`.
6. Run tests using Criteria API/metamodel.

Do not hand-edit generated source files; update the generator or configuration so sources are generated properly.

## 30. Step 6: Check Supporting Transaction/Validation Integrations

A JPA application may compile entities cleanly yet fail on transactions/validation because an integration still uses `javax`.

Review:

- `javax.transaction.*` (JTA) vs `jakarta.transaction.*`.
- `javax.validation.*` vs `jakarta.validation.*`.
- `javax.annotation.PostConstruct` vs `jakarta.annotation.PostConstruct`.
- `javax.inject.*` vs `jakarta.inject.*`.
- Servlet APIs if the web layer is also upgraded.
- Container-provided transaction/validation services.

If using Spring annotations, keep `org.springframework.transaction.annotation.Transactional` and the corresponding Spring APIs.

## 31. Step 7: Clean Build and Layered Testing

Maven:

~~~bash
mvn clean test
mvn verify
~~~

Gradle:

~~~bash
./gradlew clean test
./gradlew check
~~~

Use the task appropriate for your project; run after dependencies and configuration are updated.

Layer failures:

1. Compile imports: are there remaining `javax` types or missing Jakarta artifacts?
2. Annotation processing: do metamodels/generated sources have the right namespace?
3. Unit tests: has business code/DTO logic changed?
4. JPA bootstrap: are the persistence unit/provider/descriptor recognized properly?
5. Mapping: are entities/associations/converters/listeners detected?
6. Transactions: does JTA/Spring transaction integration work?
7. Database integration: did SQL/schema behavior change due to the Hibernate upgrade?
8. Deployment: are there runtime server/classloader conflicts?

## 32. Verify Entities Are Recognized by Hibernate

A common post-migration error is entities no longer being detected. Symptoms may include:

- `Not a managed type`.
- Unknown entity.
- Missing entity mapping.
- Persistence unit bootstrap failure.

Check:

- Entity imports are `jakarta.persistence.*`.
- The right `EntityManagerFactory`/`SessionFactory` is being used.
- Entity packages are included in the scan configuration.
- XML mapping references the right classes.
- No entity module was left compiled against `javax`.
- The runtime provider is the right version.
- There is a consistent API/provider stack in the classloader.

An entity annotated with `javax.persistence.Entity` is not treated as having `jakarta.persistence.Entity`.

## 33. Common Compile Errors

| Error | Possible cause | Resolution |
| --- | --- | --- |
| `package javax.persistence does not exist` | Old API removed, source not updated | Migrate imports to Jakarta |
| `package jakarta.persistence does not exist` | Missing Jakarta API or old BOM | Update dependencies |
| `cannot access javax.persistence.EntityManager` | Old library compiled against JPA 2.2 | Upgrade/replace with Jakarta-compatible library |
| `incompatible types: jakarta... cannot be converted to javax...` | Both namespaces coexist at API boundary | Standardize method signatures/dependencies |
| Metamodel generated source compile fail | Old processor | Upgrade to Jakarta-compatible processor |
| `NoClassDefFoundError: javax/persistence/...` | Runtime library still references `javax` | Find legacy dependency and upgrade |
| `ClassNotFoundException: jakarta.persistence...` | Runtime lacks Jakarta API | Fix runtime packaging/server |
| Annotation not recognized | Entity bytecode still has `javax` annotation | Recompile all entity modules |

Do not solve errors by adding both APIs if the goal is a unified Jakarta runtime.

## 34. Common Runtime/Bootstrap Errors

| Symptom | Check |
| --- | --- |
| No Persistence provider for persistence unit | Provider dependency, `persistence.xml`, classloader |
| Not a managed type | Entity scan, namespace imports, EMF |
| Unknown entity | Mapping/registration and module JARs |
| Persistence unit schema invalid | XML namespace/schema version |
| JTA transaction integration error | `javax`/`jakarta` JTA mismatch and transaction manager |
| Validation annotations not running | Jakarta Validation provider/dependencies |
| `LinkageError`/`NoSuchMethodError` | Version conflict or binary-incompatible library |
| Multiple persistence providers | Dependency graph/service loader |
| App server deployment error | API version and server-provided modules |

Read the root cause in the stack trace. The first error line is often only a symptom; a deeper `Caused by` may pinpoint the missing API class or incompatible method.

## 35. Does the Database Schema Need Migration?

**Changing the namespace from `javax` to `jakarta` does not by itself change the database schema.**

If you only update imports and API artifacts while keeping equivalent mapping/provider behavior:

- Table names stay the same.
- Column names stay the same.
- Foreign keys stay the same.
- Data stays the same.
- Sequence names stay the same unless configuration changes.
- SQL migrations are not needed solely for the namespace.

However, if upgrading Hibernate 5 to 6/7 at the same time, schema generation, type mappings, dialects, identifier handling, or SQL generation may change. That is a provider migration effect, not a direct consequence of the package rename.

You should:

1. Use version-controlled schema migrations.
2. Compare generated DDL before/after on the same mappings.
3. Check numeric/temporal/enum/UUID types.
4. Check sequences/identity columns.
5. Do not run auto schema updates directly in production just to test an upgrade.
6. Test migrations on a database copy or staging.

## 36. JPQL/HQL and Native SQL

Namespace migration does not require editing JPQL:

~~~java
entityManager.createQuery(
    "select p from Product p where p.sku = :sku",
    Product.class
);
~~~

However, Hibernate 5 -> 6/7 can change HQL parsing, query type inference, SQL rendering, and APIs. If a query fails after upgrading, separate:

- Compile errors due to namespace.
- JPA specification behavior errors.
- Hibernate-specific HQL/SQL behavior errors.
- Dialect/database errors.

Native SQL usually does not contain JPA package names, though the code constructing queries and result mappings may depend on API types.

## 37. Entity Listeners, Converters, and Callbacks

Legacy converter example:

~~~java
import javax.persistence.AttributeConverter;
import javax.persistence.Converter;

@Converter
public class CurrencyConverter
        implements AttributeConverter<Money, BigDecimal> {
    // ...
}
~~~

After migration:

~~~java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class CurrencyConverter
        implements AttributeConverter<Money, BigDecimal> {
    // ...
}
~~~

Also check `@EntityListeners`, `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PostLoad`, `@Embeddable`, `@Embedded`, `@Converter`, and custom repository interfaces accepting `EntityManager`.

Listener/converter classes in shared modules must also be compiled against the same API namespace.

## 38. Envers and Hibernate Extensions

Hibernate Envers is a Hibernate extension, not a Jakarta Persistence annotation. Even so, the Envers version must be compatible with Hibernate ORM core on the same release line.

- Changing Hibernate core while keeping an old Envers version can cause linkage errors.
- Custom Envers listeners may use JPA types and need import updates.
- Audit entities must also use Jakarta annotations.
- Audit table schemas must be checked if changing the Hibernate version at the same time.

The same principle applies to Hibernate Search, Spatial, and other extensions: pick a version compatible with Hibernate ORM and the Jakarta stack.

## 39. Pre-Deployment Test Strategy

A migration test suite should cover these layers:

### Compile and Dependency Checks

- No remaining `javax` imports belonging to migrated Jakarta APIs.
- No unexpected transitive JPA 2.2 APIs.
- No multiple Hibernate core major versions on the same classpath.
- Annotation processor generates Jakarta metamodels.
- Domain/shared modules are rebuilt.

### Persistence Integration

- Persistence unit/`EntityManagerFactory` boots.
- Persisting and loading an entity works.
- Entity relationships and cascades work.
- Attribute converters work.
- Entity listeners/callbacks work.
- JPQL, Criteria, and native queries work.
- Optimistic/pessimistic locks behave as expected.
- Transaction commit/rollback works.

### Schema/Deployment

- DDL diff is reviewed.
- Flyway/Liquibase migrations run on the test database.
- Connection pool works.
- App server/container loads the right provider/API.
- No duplicate provider/service-loader issues.

## 40. Simple Integration Test Example

With a Spring Boot test:

~~~java
@DataJpaTest
class ProductRepositoryTest {

    @Autowired
    ProductRepository repository;

    @Test
    void persistsAndLoadsProduct() {
        Product saved = repository.save(
            new Product("SKU-100", "Keyboard")
        );

        Product loaded = repository.findById(saved.getId())
            .orElseThrow();

        assertEquals("SKU-100", loaded.getSku());
    }
}
~~~

JPA imports in the entity/repository and test configuration must use the matching namespace. `@DataJpaTest` is a Spring Boot annotation, so it does not move to a Jakarta package.

This test is only a smoke test. Add tests for mappings, converters, transactions, native SQL, schema migrations, and real application query behavior.

## 41. Checking for Remaining Packages with Build Tools

Maven:

~~~bash
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=javax.persistence:javax.persistence-api
mvn dependency:tree -Dincludes=org.hibernate:hibernate-core
~~~

Gradle:

~~~bash
./gradlew dependencyInsight --dependency javax.persistence-api --configuration runtimeClasspath
./gradlew dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
~~~

Source scan:

~~~bash
rg -n "javax\\.persistence" .
rg -n "javax\\.transaction" .
rg -n "javax\\.validation" .
~~~

After migration, search results must be reviewed by specific package. Matches may remain in documentation, compatibility modules, or inactive code; do not conclude there is a bug solely from a match in a README.

## 42. Do Not Automatically Rewrite Third-Party Library Dependencies

If a vendor library only releases a `javax` build:

- Look for a Jakarta-compatible release.
- Check the vendor support matrix.
- Replace with an equivalent library if needed.
- Isolate the legacy integration in a separate service/module if architecture allows.
- Only use a bytecode transformation tool when recommended by the platform and vendor, with tests and a clear operational plan.

A transformer can rewrite class references in bytecode, but it does not guarantee semantics, reflection strings, XML resources, service descriptors, and external APIs are all correct.

Do not use a transformer as the default way to mix a `javax` ecosystem and a Jakarta ecosystem inside the same persistence unit.

## 43. Should You Migrate Module by Module?

In a multi-module monolith, migration can be staged along dependency boundaries, but a single persistence unit should not receive entities from both namespaces expecting the provider to understand both.

~~~text
legacy-domain.jar
  javax.persistence annotations

new-api.jar
  jakarta.persistence annotations

Hibernate 6 SessionFactory
  -> does not treat javax entities as Jakarta entities
~~~

You can maintain an old release branch and a Jakarta release branch during the transition, or separate deployments/services with clear boundaries. However, do not mix `javax` and `jakarta` entity classes within the same Hibernate 6 persistence unit.

Shared DTOs without persistence annotations are easier to move; domain/entity modules must be migrated synchronously.

## 44. Rollback and Phased Deployment

Before production:

- Keep the old build/artifact ready to redeploy.
- Save dependency lock/BOM versions.
- Run migration scripts on a staging copy.
- Check schema compatibility and backward/forward deployment requirements.
- Determine whether the app can be rolled back without rolling back the database.
- If schema DDL changes, prepare migrations compatible with both app versions when necessary.
- Monitor bootstrap errors, transaction failures, query latency, and connection pool metrics after deploy.

Pure namespace migration usually does not require data migration, whereas a Hibernate major upgrade may introduce schema/query behavior changes. Do not bundle both decisions without a rollback plan.

## 45. Mistakes from Overly Broad Search-and-Replace

| Wrong replacement | Why it is wrong | Right approach |
| --- | --- | --- |
| `javax.sql.DataSource` → `jakarta.sql.DataSource` | Java SE package, no Jakarta replacement | Keep `javax.sql.DataSource` |
| `javax.naming.InitialContext` → `jakarta.naming.InitialContext` | Java SE JNDI | Keep `javax.naming` |
| `javax.crypto.Cipher` → `jakarta.crypto.Cipher` | Java SE cryptography | Keep `javax.crypto` |
| `javax.annotation.processing.Processor` → `jakarta` | Java compiler API | Keep `javax.annotation.processing` |
| `javax.transaction.xa.XAResource` → `jakarta` | Java SE XA package | Keep `javax.transaction.xa` |
| `org.springframework.transaction.annotation.Transactional` → `jakarta` | Spring package, not JTA | Keep Spring import |
| All strings starting with `javax.` → `jakarta.` | Many Java SE packages exist | Migrate per specific specification/package |

## 46. Practical Migration Checklist

**Platform and dependencies**

- Identify the target Jakarta EE/Jakarta Persistence version.
- Choose a compatible Hibernate ORM release.
- Choose a compatible Spring Boot/Spring Framework release if using Spring.
- Confirm JDK baseline and CI/runtime toolchains.
- Use a consistent BOM.
- Remove the JPA 2.2 API from the Jakarta runtime.
- Update Validator, JTA, Servlet, and integration libraries if needed.
- Do not bundle APIs already provided by the application server per its guidelines.

**Source code**

- Change `javax.persistence` to `jakarta.persistence`.
- Change related Jakarta packages after classification.
- Keep Java SE `javax.*` packages.
- Update entities, converters, listeners, repositories, Criteria, and tests.
- Update generated metamodels/annotation processors.
- Recompile all modules containing entities.

**Configuration**

- Update `persistence.xml` namespace/schema/version.
- Update `orm.xml` namespace/schema/version.
- Update JPA property prefixes.
- Keep Hibernate `hibernate.*` properties except for specific breaking changes.
- Verify provider/persistence unit registration.
- Check server classloader and service provider discovery.

**Validation**

- Dependency tree has no unexpected legacy APIs/providers.
- Clean compile and tests succeed.
- `EntityManagerFactory` bootstraps.
- Persist/load/relationship/converter/callback tests pass.
- JPQL/Criteria/native query tests pass.
- Transaction/locking tests pass.
- Schema migration diff reviewed.
- Deployment smoke test and rollback plan verified.

## 47. Summary

Migrating from `javax.persistence` to `jakarta.persistence` is a **binary-incompatible namespace migration**, not a simple alias.

Key principles:

1. Jakarta EE 9 started migrating API namespaces from `javax.*` to `jakarta.*`; Jakarta EE 8 still uses `javax`.
2. Hibernate ORM 6 moves to Jakarta Persistence; Hibernate 5.6 belongs to the JPA 2.2/legacy namespace generation.
3. `javax.persistence.Entity` and `jakarta.persistence.Entity` are two distinct types; entity modules must be recompiled.
4. Update imports, dependencies, BOM, XML descriptors, and JPA property keys together.
5. Update JTA, Bean Validation, Common Annotations, and integration libraries when they belong to Jakarta APIs.
6. Do not replace all `javax.`: `javax.sql`, `javax.naming`, `javax.crypto`, `javax.annotation.processing`, and `javax.transaction.xa` are packages to keep.
7. Use the Spring Boot BOM or Jakarta platform BOM to prevent version drift.
8. Annotation processors, metamodel generators, and third-party libraries must also support Jakarta.
9. Namespace migration by itself does not alter tables/columns/data; a Hibernate major upgrade may have separate schema/query changes.
10. Test bootstrap, mappings, transactions, queries, schema, and deployment classloaders before production.

A good migration keeps the entire persistence stack on **a single unified API ecosystem**, ensuring Hibernate recognizes annotations properly, the application calls the right contracts, and the runtime does not mix incompatible `javax`/`jakarta` types.

## References

- [Jakarta EE 9 — Release and namespace changes](https://jakarta.ee/specifications/platform/9/)
- [Jakarta Persistence 3.0 Specification](https://jakarta.ee/specifications/persistence/3.0/)
- [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/)
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/)
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 7.2 User Guide](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
- [Hibernate ORM migration guides](https://docs.hibernate.org/orm/6.6/migration-guide/)
- [Spring Boot 3.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)
- [Spring Boot Reference — Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html)
- [Jakarta Transactions Specification](https://jakarta.ee/specifications/transactions/)
- [Jakarta Validation Specification](https://jakarta.ee/specifications/bean-validation/)
- [Jakarta Common Annotations Specification](https://jakarta.ee/specifications/annotations/)
